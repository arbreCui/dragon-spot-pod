"""Four-group heterogeneous D4-A check with zone-dependent cross sections (2026-11-29).

As d4a_wall_fewgroup_het.py (fixed source in the fuel, white side walls, vacuum ends, 384 layers, D4-A treatment
of P1), but every one of the 18 mixtures keeps its own collapsed 4-group data, so the three 50 cm temperature
zones differ (zone-specific radial actions in the chain).  Wall factors: C = 1 and the per-group chain-matched
values of the identical-zone case (matched_factors.json).
  python3 d4a_wall_fewgroup_zones.py mc | chain --factor one|matched
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import d4a_wall_fewgroup_het as fg  # noqa: E402
from d4a_group1_directional_exchange import close_white  # noqa: E402
from d4a_group1_directional_tracks import KERNEL as TRACE_KERNEL  # noqa: E402
from d4a_homogeneous_check import kernel_response, trace_for  # noqa: E402
from d4a_reference_diagnosis import exponential_weights, solve_with_weights, split_layers  # noqa: E402
from probe_directional_tracks_timing import setup  # noqa: E402

OUT = fg.OUT.parent / "fewgroup_zones"
NR, NG, EDGES = fg.NR, fg.NG, fg.EDGES


def collapsed():
    from d4a_multigroup_directional import Multigroup
    mg = Multigroup(load_all_tracks=False)
    phi = mg.saved_moments[:, 0]; vol = mg.volume
    nG = len(EDGES) - 1
    tot = np.zeros((18, nG)); S = np.zeros((18, 2, nG, nG))
    for mix in range(18):
        c = mg.materials == mix
        if not c.any():
            continue
        wm = (phi[:, c] * vol[c]).sum(axis=1)
        for G in range(nG):
            a, b = EDGES[G], EDGES[G + 1]
            tot[mix, G] = (mg.total[mix] * wm)[a:b].sum() / wm[a:b].sum()
            for H in range(nG):
                c_, d_ = EDGES[H], EDGES[H + 1]
                for l in (0, 1):
                    S[mix, l, G, H] = (mg.scatter[mix, a:b, c_:d_, l] * wm[a:b, None]).sum() / wm[a:b].sum()
    with np.load(fg.SCR / "physics.npz") as f:
        q370 = f["q"][1]
    chi = np.array([q370[EDGES[G]:EDGES[G + 1]].sum() for G in range(nG)]); chi /= chi.sum()
    mats = np.stack([mg.materials[:, 4 * z + 1] for z in range(3)])          # (zone, r)
    return mg, tot, S, chi, mats


def chain(args, mg, tot, S, chi, mats):
    base = mg.base; nG = tot.shape[1]
    sig = np.stack([tot[mats[z]].T for z in range(3)])                         # (z, G, r)
    Sr = np.stack([S[mats[z]] for z in range(3)])                              # (z, r, l, G, H)
    sig_tr = sig - np.stack([Sr[z][:, 1].sum(axis=2).T for z in range(3)])
    fuel = ((mats[1] % 6) == 3).astype(float)
    geo, _ = setup()
    mu_pos = base.mu[base.mu > 0]; w_pos = base.angle_weight[base.mu > 0]
    actions = []
    with TemporaryDirectory() as d:
        b = Path(d) / "r"
        subprocess.run(["c++", "-O3", "-std=c++17", "-ffp-contract=off", str(TRACE_KERNEL), "-o", str(b)], check=True)
        for G in range(nG):
            parts = []
            for z in range(3):
                raw, sin = kernel_response(b, geo, Path(d), mu_pos, sig_tr[z, G])
                parts.append(trace_for(raw, sin, w_pos, geo["data"].area, geo["surface"], "native"))
            tr = SimpleNamespace(response=np.stack([parts[z].response[z] for z in range(3)]),
                                 internal_in=np.stack([parts[z].internal_in[z] for z in range(3)]),
                                 internal_out=np.stack([parts[z].internal_out[z] for z in range(3)]),
                                 mu_abs=mu_pos, wall_weight=parts[0].wall_weight)
            actions.append(close_white(base, tr).action)
    fine = split_layers(base, 32)
    nz = len(fine.height); zl = fine.zones                                      # zone of each fine layer
    scale = np.ones(nG) if args.factor == "one" else np.array(json.loads((fg.OUT / "matched_factors.json").read_text())["C"])
    mom = np.zeros((nG, 3, NR, nz))
    vol = fine.area[:, None] * fine.height[None, :]
    t0 = time.time()
    for it in range(args.iterations):
        old = mom.copy(); leak = np.zeros(nG)
        for G in range(nG):
            src = np.zeros((3, NR, nz))
            src[0] += chi[G] * fuel[:, None]
            for H in range(nG):
                if H == G:
                    continue
                for l in (0, 1):
                    src[l] += np.stack([Sr[zl[k], :, l, H, G] for k in range(nz)], axis=1) * mom[H, l]
            total = np.stack([sig[zl[k], G] for k in range(nz)], axis=1)
            self_s = np.stack([np.stack([Sr[zl[k], :, l, G, G] for k in range(nz)], axis=1) for l in (0, 1)] + [np.zeros((NR, nz))])
            dG = replace(fine, total=total, self_scatter=self_s, source=src, wall_angles=fine.wall_angles * scale[G])
            faces, cells = solve_with_weights(dG, actions[G], exponential_weights(dG))
            mom[G] = np.einsum("la,zar->lrz", dG.dn, cells)
            cur = np.einsum("a,far->fr", dG.angle_weight * dG.mu, faces)
            leak[G] = -dG.area @ cur[0] + dG.area @ cur[-1]
        q_total = float(np.sum(vol * fuel[:, None]))
        change = float(np.abs(mom - old).max() / np.abs(mom).max())
        print(f"iteration {it + 1} leakage {leak.sum() / q_total:.6f} change {change:.2e} {time.time() - t0:.0f}s", flush=True)
        if change < 1e-6:
            break
    return dict(factor=args.factor, scale=scale.tolist(), leakage=float(leak.sum() / q_total), iterations=it + 1)


def mc(args, tot, S, chi):
    from d4a_3d_iterations import action, parse_grid, source_law
    from d4a_3d_prepare import OUT as OUT3
    phys = OUT / "physics"; phys.mkdir(parents=True, exist_ok=True)
    nm, nG = 18, tot.shape[1]
    total = np.ones((nm, NG)); s0 = np.zeros((nm, NG, NG)); s1 = np.zeros((nm, NG, NG))
    for mix in range(nm):
        total[mix, :nG] = tot[mix]; s0[mix, :nG, :nG] = S[mix, 0]; s1[mix, :nG, :nG] = S[mix, 1]
    q = np.zeros((3, NG)); q[:, :nG] = chi
    with (phys / "physics.bin").open("wb") as f:
        for a in (total, s0, s1, np.zeros((nm, NG)), np.zeros((nm, NG)), q):
            np.ascontiguousarray(a, "<f8").tofile(f)
    np.savez_compressed(phys / "physics.npz", q=q, fspectrum=np.zeros((3, NG, NG)))
    shutil.copy(fg.SCR / "adjoint.bin", phys / "adjoint.bin")
    mesh = parse_grid("96:25:4:2")
    law = source_law(mesh, q, json.loads((OUT3 / "geometry.json").read_text())["pin_orbit_multiplicities"])
    seeds = [int(np.random.SeedSequence([20261129, 17, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(args.replicas)]
    work = OUT / "mc_work"; work.mkdir(exist_ok=True)

    def one(seed):
        (_, t), = action(fg.SCR / "histories_action", phys, [mesh], [law], [law], seed, args.histories, work)
        return t
    with ThreadPoolExecutor(args.workers) as pool:
        tl = np.array(list(pool.map(one, seeds)))
    leak = tl[:, 0] + tl[:, 1]
    return dict(histories=args.histories * args.replicas, leakage=float(leak.mean()), leakage_se=float(leak.std(ddof=1) / np.sqrt(len(leak))),
                removal=float(tl[:, 5].mean()))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["chain", "mc"])
    ap.add_argument("--factor", choices=["one", "matched"], default="matched")
    ap.add_argument("--iterations", type=int, default=10)
    ap.add_argument("--histories", type=int, default=5000000)
    ap.add_argument("--replicas", type=int, default=6)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    mg, tot, S, chi, mats = collapsed()
    res = chain(args, mg, tot, S, chi, mats) if args.mode == "chain" else mc(args, tot, S, chi)
    tag = args.factor if args.mode == "chain" else "mc"
    (OUT / f"result_{args.mode}_{tag}_{time.strftime('%H%M%S')}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
