"""D4-A multigroup directional eigenvalue solve on the original SAL tracks, full rank 132 or rank 2.

Generalizes the group-1 directional reference (d4a_group1_fixed_source.load_group1,
d4a_group1_directional_exchange.close_white, d4a_group1_directional_axial.solve_directional)
to all 370 groups under one operator:

- load_group(g): per-group total, within-group P0-P2 scattering, rank-2 basis[g],
  saved CLOSED/20 moments and current, and a source made of fission (from the
  fission iterate, divided by k) plus all off-group P0-P2 transfers evaluated on
  the latest moments. Within-group scattering stays on the left, as for group 1.
- One outer iteration is a Gauss-Seidel sweep in group order 1..370: downscatter
  uses groups already updated in this sweep; upscatter (groups 275-369 receive
  it) uses the previous outer iterate, i.e. it is lagged one outer iteration.
- Power iteration on fission/k. solve_directional and audit_directional are
  called unchanged; the radial action is rebuilt per group with close_white
  from the 370-group track cache of d4a_multigroup_tracks.py.

All outputs go to validation/artifacts/d4a-multigroup-20261124/ under new names.
"""
import os
import sys

if __name__ == "__main__":
    _threads = os.environ.get("D4A_BLAS_THREADS", "8")
    for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_name] = _threads

import argparse
from dataclasses import replace
import json
import time
from types import SimpleNamespace

import numpy as np

from d4a_3d_reference_xs import original_xs
from d4a_frozen_sn_scores import track_arrays
from d4a_group1_directional_axial import audit_directional, solve_directional
from d4a_group1_directional_exchange import close_white
from d4a_group1_fixed_source import load_group1
from d4a_map9_leakage import NG, NR, NZ, _open_xsm, digest, list_handles, read_array
from d4a_multigroup_tracks import OUT, group_path, load_tracks
from d4a_white_radial_response import SERIES

WORK = SERIES / "map20"


class Multigroup:
    """Shared geometry, cross sections, saved CLOSED/20 field and the 370 track responses."""

    def __init__(self, work=WORK, load_all_tracks=True):
        self.base = load_group1(work)          # all CLOSED/20 identity and geometry checks
        geom, _, _, _, count = track_arrays(work / "initial_axial_track.xsm", expected_sn=8)
        key = geom["KEYFLX$ANIS"] - 1
        self.materials = geom["MATCOD"] - 1
        self.volume = geom["VOLUME"].astype(float)
        self.total, self.scatter, self.fission, _ = original_xs()
        with _open_xsm(work / "closed_axial.xsm") as x:
            self.basis = read_array(x, x.root, "SPOT-X-BASIS", (NG, 2, NR), 2).transpose(0, 2, 1).astype(float)
            self.saved_moments = np.empty((NG, *key.shape))
            self.saved_current = np.empty((NG, NR, NZ + 1))
            for g, (address, words, kind) in enumerate(list_handles(x, x.root, "FLUX64", NG)):
                if (words, kind) != (2 * count, 4):
                    raise ValueError("Invalid saved field")
                field = np.frombuffer(x.read(address, words), "<f8")
                self.saved_moments[g] = field[key]
                self.saved_current[g] = field[key.size:key.size + NR * (NZ + 1)].reshape(NR, NZ + 1)
        np.testing.assert_array_equal(self.basis[0], self.base.basis)
        np.testing.assert_array_equal(self.saved_moments[0], self.base.seed_moments)
        np.testing.assert_array_equal(self.saved_current[0], self.base.seed_current)
        self.k_saved = self.base.k
        self.mixes = [(mix, self.materials == mix) for mix in np.unique(self.materials)]
        self.tracks = {}
        if load_all_tracks:
            missing = [g for g in range(1, NG + 1) if not group_path(g).exists()]
            if missing:
                raise FileNotFoundError(f"Track cache incomplete; first missing group {missing[0]}")
            for g in range(1, NG + 1):
                self.tracks[g] = load_tracks(g)

    def action(self, g):
        """Closed-white physical angular radial action for zero-based group g."""
        t = self.tracks.get(g + 1) or load_tracks(g + 1)
        trace = SimpleNamespace(response=t["response"], internal_in=t["internal_in"], internal_out=t["internal_out"],
                                mu_abs=t["mu_abs"], wall_weight=t["wall_weight"])
        return close_white(self.base, trace).action

    def source(self, g, scatter_moments, fission_moments, k):
        """Fission/k from fission_moments plus off-group P0-P2 transfers from scatter_moments."""
        source = np.zeros_like(self.base.source)
        scalar = fission_moments[:, 0]
        for mix, cells in self.mixes:
            source[0, cells] = (self.fission[mix, :, g] @ scalar[:, cells]) / k
            transfer = self.scatter[mix, :, g, :].copy()
            transfer[g] = 0
            if np.any(transfer):
                source[:, cells] += np.einsum("gl,glc->lc", transfer, scatter_moments[:, :, cells])
        return source

    def load_group(self, g, scatter_moments=None, fission_moments=None, k=None):
        """Group-g input in the Group1Input layout; defaults to the saved CLOSED/20 field and k."""
        scatter_moments = self.saved_moments if scatter_moments is None else scatter_moments
        fission_moments = self.saved_moments if fission_moments is None else fission_moments
        k = self.k_saved if k is None else k
        return replace(self.base, source=self.source(g, scatter_moments, fission_moments, k),
                       total=self.total[self.materials, g],
                       self_scatter=self.scatter[self.materials, g, g, :].transpose(2, 0, 1),
                       basis=self.basis[g], seed_moments=self.saved_moments[g],
                       seed_current=self.saved_current[g], k=k)

    def production(self, moments):
        """Fission emission density per (region, layer), summed over groups."""
        out = np.zeros(self.materials.shape)
        scalar = moments[:, 0]
        for mix, cells in self.mixes:
            out[cells] = self.fission[mix].sum(axis=1) @ scalar[:, cells]
        return out

    def moments_of(self, cells):
        return np.einsum("la,zar->lrz", self.base.dn, cells)


def sweep(mg, moments, fission_moments, k, rank2, keep_fields=False):
    """One Gauss-Seidel group sweep. Returns updated moments (and fields if requested)."""
    new = moments.copy()
    fields = []
    for g in range(NG):
        data = mg.load_group(g, new, fission_moments, k)
        action = mg.action(g)
        faces, cells = solve_directional(data, action, data.basis if rank2 else None)
        new[g] = mg.moments_of(cells)
        if keep_fields:
            fields.append((faces, cells))
    return new, fields


def change(mg, new, old):
    w = mg.volume
    l2 = np.sqrt(np.sum(w * (new[:, 0] - old[:, 0]) ** 2) / np.sum(w * old[:, 0] ** 2))
    pn, po = mg.production(new), mg.production(old)
    fuel = po > 0
    return float(l2), float(np.max(abs(pn[fuel] / po[fuel] - 1)))


def eigen(mg, rank2, moments, k, k_tol=5e-7, flux_tol=5e-6, max_outer=200, budget_s=3600, label="", log=None):
    history = []
    t0 = time.perf_counter()
    production = np.sum(mg.volume * mg.production(moments))
    for it in range(1, max_outer + 1):
        ts = time.perf_counter()
        new, _ = sweep(mg, moments, moments, k, rank2)
        new_production = np.sum(mg.volume * mg.production(new))
        k_new = k * new_production / production
        flux_l2, fission_max = change(mg, new, moments)
        entry = dict(outer=it, k=float(k_new), dk=float(k_new - k), flux_rel_l2=flux_l2,
                     fission_rel_max=fission_max, sweep_s=time.perf_counter() - ts)
        history.append(entry)
        print(label, json.dumps(entry), flush=True)
        if log is not None:
            log.write(json.dumps(dict(label=label, **entry)) + "\n")
            log.flush()
        moments, k, production = new, k_new, new_production
        if abs(entry["dk"]) < k_tol and flux_l2 < flux_tol:
            return moments, k, history, True
        if time.perf_counter() - t0 > budget_s:
            break
    return moments, k, history, False


def audits(mg, moments, k, rank2):
    """Final consistent sweep fields and unchanged audit_directional per group."""
    worst = dict(layer_balance=0.0, projected_residual=0.0, negative_cell_angles=0, negative_interior_face_angles=0,
                 nonpositive_scalar_cells=0, negative_outgoing=0, failed_groups=[])
    fields = []
    for g in range(NG):
        data = mg.load_group(g, moments, moments, k)
        action = mg.action(g)
        faces, cells = solve_directional(data, action, data.basis if rank2 else None)
        fields.append(cells)
        try:
            a = audit_directional(data, action, faces, cells, data.basis if rank2 else None)
        except ValueError as exc:
            worst["failed_groups"].append([g + 1, str(exc)])
            continue
        worst["layer_balance"] = max(worst["layer_balance"], max(abs(v) for v in a["layer_balance_over_external"]))
        worst["projected_residual"] = max(worst["projected_residual"], a["projected_angular_max_residual_over_peak_scale"])
        for key in ("negative_cell_angles", "negative_interior_face_angles", "nonpositive_scalar_cells"):
            worst[key] += a[key]
        worst["negative_outgoing"] += sum(e["negative_outgoing_count"] for e in a["ends"])
    return worst, np.stack(fields)


def shares(mg, moments):
    p = mg.volume * mg.production(moments)
    total = p.sum()
    zones = np.array([p[:, mg.base.zones == z].sum() for z in range(3)]) / total
    return dict(zone=zones, region=p.sum(axis=1) / total, cell=p / total)


def validate_group1(mg):
    """Check 1: group 1 with the source frozen at CLOSED/20 reproduces group1_directional_fields.npz."""
    data = mg.load_group(0)
    np.testing.assert_array_equal(data.source, mg.base.source)
    action = mg.action(0)
    saved = np.load(WORK / "group1_directional_fields.npz")
    out = {}
    for name, basis in (("full132", None), ("rank2", data.basis)):
        faces, cells = solve_directional(data, action, basis)
        ref_f, ref_c = saved[f"{name}_faces"], saved[f"{name}_cell_mean"]
        out[name] = dict(identical=bool(np.array_equal(faces, ref_f) and np.array_equal(cells, ref_c)),
                         faces_max_rel=float(abs(faces - ref_f).max() / abs(ref_f).max()),
                         cells_max_rel=float(abs(cells - ref_c).max() / abs(ref_c).max()))
    return out


def compare_to_saved(mg, moments):
    """Differences of a directional field from the saved CLOSED/20 SPOT field."""
    s, r = mg.saved_moments[:, 0], moments[:, 0]
    w = mg.volume
    rel_l2 = np.sqrt(np.sum(w * (r - s) ** 2, axis=(1, 2)) / np.sum(w * s ** 2, axis=(1, 2)))
    sh_s, sh_r = shares(mg, mg.saved_moments), shares(mg, moments)
    return dict(scalar_rel_l2_all_groups=float(np.sqrt(np.sum(w * (r - s) ** 2) / np.sum(w * s ** 2))),
                scalar_rel_l2_by_group_max=float(rel_l2.max()), worst_group=int(np.argmax(rel_l2) + 1),
                scalar_rel_l2_by_group_median=float(np.median(rel_l2)),
                zone_share_saved=sh_s["zone"].tolist(), zone_share_directional=sh_r["zone"].tolist(),
                region_share_max_abs_diff=float(abs(sh_r["region"] - sh_s["region"]).max()),
                region_share_max_rel_diff=float(np.max(abs(sh_r["region"] / sh_s["region"] - 1)[sh_s["region"] > 0])),
                production_ratio=float(np.sum(w * mg.production(moments)) / np.sum(w * mg.production(mg.saved_moments))))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["check1", "check2", "rank2", "full", "all"], default="all")
    ap.add_argument("--budget-min", type=float, default=60)
    ap.add_argument("--flux-tol", type=float, default=5e-6)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t_load = time.perf_counter()
    mg = Multigroup(load_all_tracks=args.stage != "check1")
    report_path = OUT / f"eigen_{args.stage}_{time.strftime('%Y%m%dT%H%M%S')}.json"
    report = dict(load_s=time.perf_counter() - t_load, blas_threads=os.environ.get("OPENBLAS_NUM_THREADS"),
                  k_saved=mg.k_saved, inputs=dict(map20_flux=digest(WORK / "closed_axial.xsm")))
    log = (OUT / "eigen_history.jsonl").open("a")
    if args.stage in ("check1", "all"):
        report["check1_group1_frozen"] = validate_group1(mg)
        print(json.dumps(report["check1_group1_frozen"]), flush=True)
    if args.stage in ("check2", "all"):
        t0 = time.perf_counter()
        first, _ = sweep(mg, mg.saved_moments, mg.saved_moments, mg.k_saved, rank2=True)
        p0 = np.sum(mg.volume * mg.production(mg.saved_moments))
        report["check2_first_rank2_sweep"] = dict(
            wall_s=time.perf_counter() - t0,
            k_estimate=float(mg.k_saved * np.sum(mg.volume * mg.production(first)) / p0),
            vs_saved=compare_to_saved(mg, first))
        print(json.dumps(report["check2_first_rank2_sweep"]), flush=True)
    results = {}
    if args.stage in ("rank2", "full", "all"):
        start, k0 = mg.saved_moments, mg.k_saved
        if args.stage == "full":
            prior = OUT / "rank2_converged.npz"
            with np.load(prior) as saved:
                start, k0 = saved["moments"], float(saved["k"])
        stages = ["rank2", "full"] if args.stage == "all" else [args.stage]
        for name in stages:
            t0 = time.perf_counter()
            moments, k, history, converged = eigen(mg, name == "rank2", start, k0, flux_tol=args.flux_tol,
                                                   budget_s=args.budget_min * 60, label=name, log=log)
            solve_s = time.perf_counter() - t0
            t1 = time.perf_counter()
            checks, cells = audits(mg, moments, k, name == "rank2")
            path = OUT / f"{name}_converged.npz" if converged else OUT / f"{name}_partial_{int(time.time())}.npz"
            if path.exists():
                path = path.with_name(path.stem + f"_{int(time.time())}.npz")
            np.savez(path, moments=moments, k=k, cell_mean=cells)
            sh = shares(mg, moments)
            results[name] = dict(k=k, converged=converged, outers=len(history), solve_wall_s=solve_s,
                                 audit_wall_s=time.perf_counter() - t1, history=history, checks=checks,
                                 zone_nufission_share=sh["zone"].tolist(), saved_file=path.name,
                                 vs_saved_map20=compare_to_saved(mg, moments))
            results[name]["_shares"] = sh
            start, k0 = moments, k
        if args.stage == "full" and (OUT / "rank2_converged.npz").exists():
            with np.load(OUT / "rank2_converged.npz") as saved:
                results["rank2"] = dict(k=float(saved["k"]), _shares=shares(mg, saved["moments"]))
        report.update({n: {k: v for k, v in r.items() if k != "_shares"} for n, r in results.items() if n in stages})
        if {"rank2", "full"} <= results.keys():
            a, b = results["rank2"], results["full"]
            report["rank2_minus_full"] = dict(
                k_pcm=1e5 * (a["k"] - b["k"]), reactivity_pcm=1e5 * (1 / b["k"] - 1 / a["k"]),
                zone_share_diff=(a["_shares"]["zone"] - b["_shares"]["zone"]).tolist(),
                region_share_max_abs_diff=float(abs(a["_shares"]["region"] - b["_shares"]["region"]).max()),
                region_share_max_rel_diff=float(np.max(abs(a["_shares"]["region"] / b["_shares"]["region"] - 1)
                                                       [b["_shares"]["region"] > 0])),
                cell_share_max_rel_diff=float(np.max(abs(a["_shares"]["cell"] / b["_shares"]["cell"] - 1)
                                                     [b["_shares"]["cell"] > 0])))
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print("report", report_path)


if __name__ == "__main__":
    main()
