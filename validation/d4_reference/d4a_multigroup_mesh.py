"""Axial-mesh study of the D4-A multigroup directional eigenvalue (rank 2 by default), no solver change.

Each of the 12 material layers is split into `parts` equal sub-layers with the same
cross sections; solve_directional, close_white and the 370-group track cache are
reused unchanged. Unlike the frozen-source test, fission and all off-group
scattering sources are re-converged on the refined mesh, so the axial shape of the
downscatter source can change with the mesh. Results go to
validation/artifacts/d4a-reference-diagnosis-20261124/mesh/.
"""
import os

if __name__ == "__main__":
    for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_name] = "8"

import argparse
import json
import time

import numpy as np

from d4a_multigroup_directional import Multigroup, eigen, shares
from d4a_multigroup_directional import OUT as MG_OUT
from d4a_reference_diagnosis import OUT as DIAG, split_layers

OUT = DIAG / "mesh"


class FineMultigroup(Multigroup):
    def __init__(self, parts, wall_factor=None, lazy_tracks=False, basis=None):
        # lazy_tracks (2026-11-29): load each group's track cache on demand (keeps memory under ~3 GB)
        super().__init__(load_all_tracks=not lazy_tracks)
        if basis is not None:                     # 2026-12-01: optional replacement Galerkin basis (G, R, m); None: SPOT-X-BASIS
            self.basis = np.load(basis).astype(float)
        self.parts = parts
        # 2026-11-29 optional per-group wall-P1 factor (zone average of a (3, 370) array); None: unchanged
        self.wall_factor = None if wall_factor is None else np.nan_to_num(np.load(wall_factor), nan=1.0).mean(axis=0)
        rep = lambda a, axis: np.repeat(a, parts, axis=axis)  # noqa: E731
        self.materials = rep(self.materials, 1)
        self.volume = rep(self.volume, 1) / parts
        self.mixes = [(mix, self.materials == mix) for mix in np.unique(self.materials)]
        self.base = split_layers(self.base, parts)
        self.saved_moments = rep(self.saved_moments, -1)


def _scaled(load_group):
    def wrapper(self, g, *a, **kw):
        nb = getattr(self, "fission_bin", 1)
        if nb > 1 and len(a) >= 2 and a[1] is not None:
            # 2026-12-01: fission emission averaged over bins of nb sub-layers (as the 3-D reference's binned source)
            key = (id(a[1]), float(np.sum(a[1][:, 0])))
            cache = getattr(self, "_fission_bin_cache", None)
            if cache is None or cache[0] != key:          # one binned copy per fission field (per outer)
                fm = np.array(a[1], copy=True)
                sh = fm[:, 0].shape
                fm[:, 0] = np.repeat(fm[:, 0].reshape(*sh[:-1], sh[-1] // nb, nb).mean(axis=-1), nb, axis=-1)
                self._fission_bin_cache = cache = (key, fm)
            a = (a[0], cache[1], *a[2:])
        data = load_group(self, g, *a, **kw)
        if getattr(self, "wall_factor", None) is not None:
            from dataclasses import replace
            data = replace(data, wall_angles=data.wall_angles * float(self.wall_factor[g]))
        return data
    return wrapper


FineMultigroup.load_group = _scaled(Multigroup.load_group)


def end_leakage(mg, moments, k, rank2):
    from d4a_group1_directional_axial import solve_directional
    production = float(np.sum(mg.volume * mg.production(moments)))
    leak = absorption = 0.0
    negative = 0
    for g in range(370):
        data = mg.load_group(g, moments, moments, k)
        faces, cells = solve_directional(data, mg.action(g), data.basis if rank2 else None)
        current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
        leak += float(-data.area @ current[0] + data.area @ current[-1])
        out_total = mg.scatter[mg.materials, g, :, 0].sum(axis=-1)
        phi = np.einsum("a,zar->rz", data.angle_weight, cells)
        absorption += float(np.sum(mg.volume * (mg.total[mg.materials, g] - out_total) * phi))
        negative += int((np.r_[faces[0, data.mu < 0].ravel(), faces[-1, data.mu > 0].ravel()] < 0).sum())
    return dict(leakage_over_production=leak / production, absorption_over_production=absorption / production,
                leakage_percent_of_losses=100 * leak / (leak + absorption), negative_outgoing=negative)


def final_pass(mg, moments, k, rank2):
    """One consistent sweep at the converged field: unchanged audit_directional plus end leakage and absorption."""
    from d4a_group1_directional_axial import audit_directional, solve_directional
    production = float(np.sum(mg.volume * mg.production(moments)))
    checks = dict(layer_balance=0.0, projected_residual=0.0, negative_cell_angles=0, negative_interior_face_angles=0,
                  nonpositive_scalar_cells=0, negative_outgoing=0, worst_outgoing_over_max=1.0, failed_groups=[])
    leak = absorption = 0.0
    fields = []
    for g in range(370):
        data = mg.load_group(g, moments, moments, k)
        action = mg.action(g)
        basis = data.basis if rank2 else None
        faces, cells = solve_directional(data, action, basis)
        fields.append(cells)
        current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
        leak += float(-data.area @ current[0] + data.area @ current[-1])
        out_total = mg.scatter[mg.materials, g, :, 0].sum(axis=-1)
        phi = np.einsum("a,zar->rz", data.angle_weight, cells)
        absorption += float(np.sum(mg.volume * (mg.total[mg.materials, g] - out_total) * phi))
        ends = np.r_[faces[0, data.mu < 0].ravel(), faces[-1, data.mu > 0].ravel()]
        checks["worst_outgoing_over_max"] = min(checks["worst_outgoing_over_max"], float(ends.min() / ends.max()))
        try:
            a = audit_directional(data, action, faces, cells, basis)
        except ValueError as exc:
            checks["failed_groups"].append([g + 1, str(exc)])
            continue
        checks["layer_balance"] = max(checks["layer_balance"], max(abs(v) for v in a["layer_balance_over_external"]))
        checks["projected_residual"] = max(checks["projected_residual"], a["projected_angular_max_residual_over_peak_scale"])
        for key in ("negative_cell_angles", "negative_interior_face_angles", "nonpositive_scalar_cells"):
            checks[key] += a[key]
        checks["negative_outgoing"] += sum(e["negative_outgoing_count"] for e in a["ends"])
    leakage = dict(leakage_over_production=leak / production, absorption_over_production=absorption / production,
                   leakage_percent_of_losses=100 * leak / (leak + absorption))
    return checks, np.stack(fields), leakage


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parts", type=int, required=True)
    ap.add_argument("--rank", choices=["rank2", "full"], default="rank2")
    ap.add_argument("--budget-min", type=float, default=30)
    ap.add_argument("--start", default=None, help="npz with moments on the refined mesh (or a coarser one, see --start-repeat) and k")
    ap.add_argument("--start-repeat", type=int, default=1, help="repeat each start sub-layer this many times")
    ap.add_argument("--wall-factor", default=None, help="npy (3, 370) wall-P1 factor; zone-averaged per group")
    ap.add_argument("--label", default="")
    ap.add_argument("--lazy-tracks", action="store_true")
    ap.add_argument("--fission-bin", type=int, default=1, help="average the fission emission over bins of this many sub-layers (default 1: off)")
    ap.add_argument("--test-basis-npy", default=None, help="Petrov-Galerkin test basis (G, R, m) for --rank rank2; default Bubnov-Galerkin")
    ap.add_argument("--basis-npy", default=None, help="replacement Galerkin basis (G, R, m) for --rank rank2 (any m); default SPOT-X-BASIS")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    mg = FineMultigroup(args.parts, args.wall_factor, args.lazy_tracks, args.basis_npy)
    if args.fission_bin > 1:
        mg.fission_bin = args.fission_bin
    if args.test_basis_npy:                       # 2026-12-01: Petrov-Galerkin test space per group (default: none)
        import d4a_group1_directional_axial as ax
        tb = np.load(args.test_basis_npy).astype(float)
        for g in range(370):
            ax.TEST_BASES[np.ascontiguousarray(mg.basis[g], dtype=float).tobytes()] = tb[g]
    rank2 = args.rank == "rank2"
    if args.start:
        with np.load(args.start) as z:
            start, k0 = np.repeat(z["moments"], args.start_repeat, axis=-1), float(z["k"])
        if start.shape[-1] != 12 * args.parts:
            raise ValueError("Start field is not on the requested mesh")
    else:
        with np.load(MG_OUT / f"{args.rank}_converged.npz") as z:      # 12-layer converged start, repeated
            start, k0 = np.repeat(z["moments"], args.parts, axis=-1), float(z["k"])
    with (OUT / f"history_{args.rank}_{12 * args.parts}{args.label}.jsonl").open("a") as log:
        moments, k, history, converged = eigen(mg, rank2, start, k0, budget_s=args.budget_min * 60,
                                               label=f"{args.rank}_{12 * args.parts}", log=log)
    solve_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    if args.start and converged:
        checks, cells, leak = final_pass(mg, moments, k, rank2)
        balance = dict(leak, **checks)
    elif args.start:
        balance, cells = dict(note="not converged in this segment; no final pass"), None
    else:
        balance, cells = end_leakage(mg, moments, k, rank2), None
    sh = shares(mg, moments)
    report = dict(layers=12 * args.parts, rank=args.rank, k=k, converged=converged, outers=len(history),
                  start=args.start, wall_factor=args.wall_factor, history=history, zone_nufission_share=sh["zone"].tolist(),
                  region_nufission_share=sh["region"].tolist(), balance=balance,
                  solve_wall_s=solve_s, final_pass_wall_s=time.perf_counter() - t1,
                  mean_outer_s=float(np.mean([h["sweep_s"] for h in history])), wall_s=time.perf_counter() - t0)
    path = OUT / f"eigen_{args.rank}_{12 * args.parts}{args.label}_{time.strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    np.savez(path.with_suffix(".npz"), moments=moments, k=k, **({} if cells is None else dict(cell_mean=cells)))
    print(json.dumps({k: v for k, v in report.items() if k != "history"}))


if __name__ == "__main__" and not os.environ.get("D4A_MESH_ITEM2"):
    main()


def frozen_combined(parts=2):
    """Item 2: all groups, sources frozen at the 12-layer full-rank field; parts-way split AND exponential everywhere."""
    from d4a_group1_directional_axial import solve_directional
    from d4a_reference_diagnosis import exponential_weights, outflow_stats, removal_split, solve_with_weights
    mg = Multigroup(load_all_tracks=False)
    with np.load(MG_OUT / "full_converged.npz") as z:
        moments, k = z["moments"], float(z["k"])
    production = float(np.sum(mg.volume * mg.production(moments)))
    out = {}
    for name in ("baseline_12_diamond", f"layers_{12 * parts}_exponential"):
        t0 = time.perf_counter()
        acc = dict(axial_leakage=0.0, absorption=0.0, negative_outgoing=0, negative_interior_faces=0,
                   negative_cell_angles=0, nonpositive_scalar_cells=0, worst_outgoing_over_max=1.0)
        for g in range(370):
            data = mg.load_group(g, moments, moments, k)
            action = mg.action(g)
            if name.startswith("baseline"):
                d, (faces, cells) = data, solve_directional(data, action, None)
            else:
                d = split_layers(data, parts)
                faces, cells = solve_with_weights(d, action, exponential_weights(d))
            s = outflow_stats(d, faces, cells)
            acc["axial_leakage"] += s["end_leakage"] / production
            phi = np.einsum("a,zar->rz", d.angle_weight, cells)
            absorption = np.repeat(removal_split(mg, g)[0], len(d.height) // 12, axis=1)
            acc["absorption"] += float(np.sum(d.area[:, None] * d.height[None, :] * absorption * phi)) / production
            acc["nonpositive_scalar_cells"] += int((phi <= 0).sum())
            for key in ("negative_outgoing", "negative_interior_faces", "negative_cell_angles"):
                acc[key] += s[key]
            acc["worst_outgoing_over_max"] = min(acc["worst_outgoing_over_max"], s["worst_outgoing_over_max"])
        acc["wall_s"] = time.perf_counter() - t0
        out[name] = acc
        print(name, json.dumps(acc), flush=True)
    b = out["baseline_12_diamond"]
    for v in out.values():
        v["first_order_k_effect_pcm"] = -1e5 * ((v["axial_leakage"] - b["axial_leakage"]) + (v["absorption"] - b["absorption"]))
    path = OUT / f"frozen_layers{12 * parts}_exponential_{time.strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    return out


if __name__ == "__main__" and os.environ.get("D4A_MESH_ITEM2"):
    frozen_combined()
