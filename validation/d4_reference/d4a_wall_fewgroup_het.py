"""Few-group heterogeneous D4-A check of the white-wall factor with cross-group P1 coupling (2026-11-29).

Same problem as d4a_wall_onegroup_het.py (real D4-A geometry and tracks, fixed source in the fuel, white side
walls, vacuum ends, middle-zone data in all zones) but with G broad groups: totals, P0 and P1 transfer matrices
collapsed per material with the CLOSED/20 flux, source spectrum from the fission birth proposal.
  chain: D4-A treatment per group (radial action and first-order sweep with sigma_tr = sigma - sum_G' S1(G->G'),
         P0 only; axial solve with the original total and all P0 + P1 transfers), Gauss-Seidel over groups,
         384 layers; wall factor C_G = 0, 1 or chain-matched per group.
  mc:    archived 3-D kernel with the G-group physics (full P0 + P1 kernel), raw leakage tallies.
  python3 d4a_wall_fewgroup_het.py mc | chain --factor one|matched|zero [--start NPZ]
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

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d4a_wall_gradient_model as wgm  # noqa: E402
from d4a_wall_chain_match import match  # noqa: E402
from d4a_group1_directional_exchange import close_white  # noqa: E402
from d4a_group1_directional_tracks import KERNEL as TRACE_KERNEL  # noqa: E402
from d4a_homogeneous_check import kernel_response, trace_for  # noqa: E402
from d4a_reference_diagnosis import exponential_weights, solve_with_weights, split_layers  # noqa: E402
from probe_directional_tracks_timing import setup  # noqa: E402

NR, NG = 132, 370
# 2026-11-29: D4A_FG_N=<n> selects n equal-width broad groups (default: the original 4-group edges)
_N = int(os.environ.get("D4A_FG_N", "4"))
EDGES = [0, 100, 200, 300, 370] if _N == 4 else [int(round(x)) for x in np.linspace(0, NG, _N + 1)]
OUT = wgm.OUT / ("fewgroup_het" if _N == 4 else f"fewgroup_het_n{_N}")
SCR = Path("${SPOT_SCRATCH}/d4a3d")


def collapsed():
    from d4a_multigroup_directional import Multigroup
    mg = Multigroup(load_all_tracks=False)
    phi = mg.saved_moments[:, 0]
    vol = mg.volume
    nG = len(EDGES) - 1
    tot = np.zeros((6, nG)); S = np.zeros((6, 2, nG, nG)); Fm = np.zeros((6, nG, nG))
    for typ in range(6):
        cells = (mg.materials % 6) == typ
        w = np.zeros(NG); tw = np.zeros(NG); sw = np.zeros((2, NG, NG)); fw = np.zeros((NG, NG))
        for mix in np.unique(mg.materials[cells]):
            c = mg.materials == mix
            wm = (phi[:, c] * vol[c]).sum(axis=1)
            w += wm; tw += mg.total[mix] * wm
            sw += np.stack([mg.scatter[mix, :, :, l] * wm[:, None] for l in (0, 1)])
            fw += mg.fission[mix] * wm[:, None]
        for G in range(nG):
            a, b = EDGES[G], EDGES[G + 1]
            tot[typ, G] = tw[a:b].sum() / w[a:b].sum()
            for H in range(nG):
                c_, d_ = EDGES[H], EDGES[H + 1]
                S[typ, :, G, H] = sw[:, a:b, c_:d_].sum(axis=(1, 2)) / w[a:b].sum()
                Fm[typ, G, H] = fw[a:b, c_:d_].sum() / w[a:b].sum()
    with np.load(SCR / "physics.npz") as f:
        q370 = f["q"][1]
    chi = np.array([q370[EDGES[G]:EDGES[G + 1]].sum() for G in range(nG)])
    chi /= chi.sum()
    global FISSION
    FISSION = Fm
    return mg, tot, S, chi, mg.materials[:, 5] % 6


def chain(args, mg, tot, S, chi, mat_type):
    base = mg.base
    nG = tot.shape[1]
    sig = tot[mat_type].T                                   # (G, r)
    Sr = S[mat_type]                                        # (r, l, G, H)
    s1out = Sr[:, 1].sum(axis=2).T                          # (G, r) total P1 out-scatter
    sig_tr = sig - s1out
    fuel = (mat_type == 3).astype(float)
    geo, _ = setup()
    mu_pos = base.mu[base.mu > 0]; w_pos = base.angle_weight[base.mu > 0]
    actions = []
    with TemporaryDirectory() as d:
        b = Path(d) / "r"
        subprocess.run(["c++", "-O3", "-std=c++17", "-ffp-contract=off", str(TRACE_KERNEL), "-o", str(b)], check=True)
        for G in range(nG):
            raw, sin = kernel_response(b, geo, Path(d), mu_pos, sig_tr[G])
            tr = trace_for(raw, sin, w_pos, geo["data"].area, geo["surface"], "native"); tr.mu_abs = mu_pos
            act = close_white(base, tr).action
            # zones are identical here: keep one copy on disk, memory-mapped (memory for many groups)
            apath = OUT / f"action_g{G:03d}.npy"
            np.save(apath, act[0])
            actions.append(apath)      # loaded per use (keeps the resident set small)
            del act, raw, tr
    fine = split_layers(base, 32)
    nz = len(fine.height)
    if args.start:
        with np.load(args.start) as z:
            mom = z["moments"]
    else:
        mom = np.zeros((nG, 3, NR, nz))
    scale = np.ones(nG)
    if args.factor == "matched":
        scale = np.array(json.loads(Path(args.factors).read_text())["C"])
    elif args.factor == "zero":
        scale = np.zeros(nG)
    vol = fine.area[:, None] * fine.height[None, :]
    t0 = time.time()
    keff = args.k0
    if args.eigen and not args.start:
        mom[:, 0] = fuel[None, :, None]
    for it in range(args.iterations):
        old = mom.copy()
        leak = np.zeros(nG); cells_mid = []
        for G in range(nG):
            src = np.zeros((3, NR, nz))
            if args.eigen:
                src[0] += sum(FISSION[mat_type, H, G][:, None] * mom[H, 0] for H in range(nG)) / keff
            else:
                src[0] += chi[G] * fuel[:, None]
            for H in range(nG):
                if H == G:
                    continue
                for l in (0, 1):
                    src[l] += Sr[:, l, H, G][:, None] * mom[H, l]
            self_s = np.stack([np.repeat(Sr[:, l, G, G][:, None], nz, 1) for l in (0, 1)] + [np.zeros((NR, nz))])
            dG = replace(fine, total=np.repeat(sig[G][:, None], nz, 1), self_scatter=self_s, source=src)
            dG = replace(dG, wall_angles=dG.wall_angles * scale[G]) if scale[G] > 0 else replace(dG, wall_perimeter_cm=0.0)
            a0 = np.load(actions[G])
            faces, cells = solve_with_weights(dG, np.broadcast_to(a0, (3, *a0.shape)), exponential_weights(dG))
            del a0
            mom[G] = np.einsum("la,zar->lrz", dG.dn, cells)
            cur = np.einsum("a,far->fr", dG.angle_weight * dG.mu, faces)
            leak[G] = -dG.area @ cur[0] + dG.area @ cur[-1]
            cells_mid.append(np.einsum("a,ar->r", dG.angle_weight, cells[nz // 2]))
        q_total = float(np.sum(vol * fuel[:, None]))
        if args.eigen:
            prod_old = sum(np.sum(vol * FISSION[mat_type, H, :].sum(axis=1)[:, None] * old[H, 0]) for H in range(nG))
            prod_new = sum(np.sum(vol * FISSION[mat_type, H, :].sum(axis=1)[:, None] * mom[H, 0]) for H in range(nG))
            keff_new = keff * prod_new / prod_old if prod_old > 0 else keff
            q_total = prod_new / keff_new          # source per generation = production / k
            dk = keff_new - keff; keff = keff_new
            print(f"  k {keff:.7f} dk {dk:.2e}", flush=True)
        change = float(np.abs(mom - old).max() / np.abs(mom).max())
        print(f"iteration {it + 1} leakage {leak.sum() / q_total:.6f} by group {(leak / q_total).round(5).tolist()} change {change:.2e} {time.time() - t0:.0f}s", flush=True)
        np.savez(OUT / f"chain_{args.factor}{'_eigen' if args.eigen else ''}_moments.npz", moments=mom, k=keff)
        if (not args.eigen and change < 1e-6) or (args.eigen and abs(dk) < 1e-6 and change < 1e-5):
            break
    phi_mid = np.array(cells_mid)
    res = dict(eigen=bool(args.eigen), k=keff, factor=args.factor, scale=scale.tolist(), leakage=float(leak.sum() / q_total), leakage_by_group=(leak / q_total).tolist(),
               iterations=it + 1, change=change, seconds=time.time() - t0)
    if args.factor == "one" and not args.eigen:
        # chain-matched factor per group from the converged C=1 field (mid-plane flux and sources)
        _, skip, count, _ = __import__("d4a_native_radial_table").rays(wgm.TRACK, None, False)
        from d4a_3d_reference_xs import directories, vector
        from d4a_map9_leakage import _open_xsm
        with _open_xsm(wgm.SERIES / "map20" / "closed_snapshots.xsm") as x:
            t = directories(x, x.root, "TRACK", 3)[0]
            mu = -vector(x, t, "XMU$MCCG").astype(float); sec = vector(x, t, "ZMU$MCCG").astype(float)
        qs = []
        for G in range(nG):
            q = chi[G] * fuel + sum(Sr[:, 0, H, G] * phi_mid[H] for H in range(nG) if H != G) + (Sr[:, 0, G, G] - s1out[G]) * phi_mid[G]
            qs.append(q)
        with TemporaryDirectory() as d:
            d = Path(d); exe = d / "s"
            subprocess.run(["c++", "-O3", "-std=c++17", "-pthread", str(wgm.KERNEL), "-o", str(exe)], check=True)
            with (d / "in").open("wb") as f:
                np.array([nG, 4], "<i4").tofile(f); sec.astype("<f8").tofile(f); mu.astype("<f8").tofile(f)
                for G in range(nG):
                    np.r_[sig_tr[G], qs[G]].astype("<f8").tofile(f)
            subprocess.run([str(exe), str(wgm.TRACK), str(d / "in"), str(d / "o"), str(skip), str(count), str(wgm.WALL)], check=True)
            oo = np.fromfile(d / "o", wgm.DT).reshape(nG, 4)
        W = w_pos * np.sqrt(1 - mu**2)
        node = np.array([int(np.argmin(abs(mu - abs(v)))) for v in base.mu])
        area = base.area; kappa = base.wall_perimeter_cm / area[base.wall_region]
        C = []
        for G in range(nG):
            o = oo[G]
            F = np.einsum("p,pf->f", W, o["exit_measure"])
            pin = np.linalg.solve(np.eye(12) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None], np.einsum("p,pf->f", W, o["Jsrc"]) / F)
            jt = np.array([(o["A1src"][p] + o["A1face"][p] @ pin) / sec[p] / o["all_measure"][p] for p in range(4)])
            a0 = np.array([(o["A0src"][p] + o["A0face"][p] @ pin) / sec[p] / o["all_measure"][p] for p in range(4)])
            j_true = float(np.sum(base.angle_weight * np.abs(base.mu) * jt[node]))
            psi0 = phi_mid[G] * (a0.mean() / (area @ phi_mid[G] / area.sum()))
            cm, _, _ = match(np.load(actions[G]), sig_tr[G], psi0, base.mu, base.angle_weight, area, base.wall_region, kappa, base.wall_angles, j_true)
            C.append(cm)
        res["C"] = C
        (OUT / "matched_factors.json").write_text(json.dumps(dict(C=C), indent=1) + "\n")
        print("chain-matched C by group", C, flush=True)
    return res


def mc(args, tot, S, chi):
    from d4a_3d_iterations import action, parse_grid, source_law
    from d4a_3d_prepare import OUT as OUT3
    phys = OUT / "physics"; phys.mkdir(parents=True, exist_ok=True)
    nm, nG = 18, tot.shape[1]
    total = np.ones((nm, NG)); s0 = np.zeros((nm, NG, NG)); s1 = np.zeros((nm, NG, NG))
    for mix in range(nm):
        total[mix, :nG] = tot[mix % 6]
        s0[mix, :nG, :nG] = S[mix % 6, 0]; s1[mix, :nG, :nG] = S[mix % 6, 1]
    q = np.zeros((3, NG)); q[:, :nG] = chi
    with (phys / "physics.bin").open("wb") as f:
        for a in (total, s0, s1, np.zeros((nm, NG)), np.zeros((nm, NG)), q):
            np.ascontiguousarray(a, "<f8").tofile(f)
    np.savez_compressed(phys / "physics.npz", q=q, fspectrum=np.zeros((3, NG, NG)))
    shutil.copy(SCR / "adjoint.bin", phys / "adjoint.bin")
    mesh = parse_grid("96:25:4:2")
    law = source_law(mesh, q, json.loads((OUT3 / "geometry.json").read_text())["pin_orbit_multiplicities"])
    seeds = [int(np.random.SeedSequence([20261129, 11, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(args.replicas)]
    work = OUT / "mc_work"; work.mkdir(exist_ok=True)

    def one(seed):
        (_, t), = action(SCR / "histories_action", phys, [mesh], [law], [law], seed, args.histories, work)
        return t
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as pool:
        tl = np.array(list(pool.map(one, seeds)))
    leak = tl[:, 0] + tl[:, 1]
    return dict(histories=args.histories * args.replicas, seconds=time.time() - t0, leakage=float(leak.mean()),
                leakage_se=float(leak.std(ddof=1) / np.sqrt(len(leak))), removal=float(tl[:, 5].mean()))


def mc_eigen(args, tot, S, chi):
    """Power iteration with the archived kernel and update law (raw tallies, controls zeroed)."""
    from d4a_3d_iterations import action, metrics, parse_grid, source_law, update
    from d4a_3d_prepare import OUT as OUT3
    phys = OUT / "physics_eigen"; phys.mkdir(parents=True, exist_ok=True)
    nm, nG = 18, tot.shape[1]
    total = np.ones((nm, NG)); s0 = np.zeros((nm, NG, NG)); s1 = np.zeros((nm, NG, NG))
    nub = np.zeros((nm, NG)); spec = np.zeros((3, NG, NG))
    for mix in range(nm):
        total[mix, :nG] = tot[mix % 6]
        s0[mix, :nG, :nG] = S[mix % 6, 0]; s1[mix, :nG, :nG] = S[mix % 6, 1]
        nub[mix, :nG] = FISSION[mix % 6].sum(axis=1)
    for z in range(3):
        row = FISSION[3].sum(axis=1)
        spec[z, :nG, :nG] = np.divide(FISSION[3], row[:, None], out=np.zeros((nG, nG)), where=row[:, None] > 0)
    q = np.zeros((3, NG)); q[:, :nG] = chi
    with (phys / "physics.bin").open("wb") as f:
        for a in (total, s0, s1, nub, nub, q):
            np.ascontiguousarray(a, "<f8").tofile(f)
    np.savez_compressed(phys / "physics.npz", q=q, fspectrum=spec)
    shutil.copy(SCR / "adjoint.bin", phys / "adjoint.bin")
    mesh = parse_grid("96:25:4:2")
    law = source_law(mesh, q, json.loads((OUT3 / "geometry.json").read_text())["pin_orbit_multiplicities"])
    state = law.copy()
    if args.init_chain:
        # axial fission-source shape from a converged chain eigen solution (384 layers -> 96 bins)
        with np.load(args.init_chain) as z:
            mom = z["moments"]
        _, _, _, mat_type = None, None, None, None
        from d4a_multigroup_directional import Multigroup
        mt = Multigroup(load_all_tracks=False).materials[:, 5] % 6
        prod = sum((FISSION[mt, H, :].sum(axis=1)[:, None] * mom[H, 0]).sum(axis=0) for H in range(nG))
        prod = prod.reshape(96, -1).sum(axis=1)
        wz = np.repeat(prod / prod.mean(), state.shape[0] // 96)
        state = state * wz[:, None]
        state /= state.sum()
    work = OUT / "mc_work"; work.mkdir(exist_ok=True)
    log = []
    for gen in range(args.generations):
        seeds = [int(np.random.SeedSequence([20261129, 13, gen, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(args.replicas)]

        def one(seed):
            (inc, t), = action(SCR / "histories_action", phys, [mesh], [state], [law], seed, args.histories, work)
            t = t.copy(); t[6:] = 0.0
            return inc, t
        with ThreadPoolExecutor(args.workers) as pool:
            outs = list(pool.map(one, seeds))
        reps = []
        for i_, t_ in outs:
            _, r_ = update(state, i_, t_, spec, law, mesh, 1.0)
            reps.append([r_["controlled"][0], r_["controlled"][1] + r_["controlled"][2]])
        reps = np.array(reps)
        inc = np.mean([o[0] for o in outs], axis=0); tal = np.mean([o[1] for o in outs], axis=0)
        state, rec = update(state, inc, tal, spec, law, mesh, 1.0)
        entry = dict(generation=gen + 1, k=rec["controlled"][0], leakage=rec["controlled"][1] + rec["controlled"][2],
                     k_se=float(reps[:, 0].std(ddof=1) / np.sqrt(len(reps))), leak_se=float(reps[:, 1].std(ddof=1) / np.sqrt(len(reps))))
        log.append(entry)
        print(json.dumps(entry), flush=True)
    return dict(log=log)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["chain", "mc", "mc_eigen"])
    ap.add_argument("--factor", choices=["one", "matched", "zero"], default="one")
    ap.add_argument("--factors", default=str(OUT / "matched_factors.json"))
    ap.add_argument("--start", default=None)
    ap.add_argument("--iterations", type=int, default=40)
    ap.add_argument("--histories", type=int, default=5000000)
    ap.add_argument("--replicas", type=int, default=6)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--eigen", action="store_true")
    ap.add_argument("--k0", type=float, default=1.0)
    ap.add_argument("--generations", type=int, default=12)
    ap.add_argument("--init-chain", default=None)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    mg, tot, S, chi, mat_type = collapsed()
    out = dict(edges=EDGES, chi=chi.tolist(), total=tot.tolist())
    out["result"] = (chain(args, mg, tot, S, chi, mat_type) if args.mode == "chain" else
                     mc(args, tot, S, chi) if args.mode == "mc" else mc_eigen(args, tot, S, chi))
    tag = (args.factor + ("_eigen" if args.eigen else "")) if args.mode == "chain" else args.mode
    path = OUT / f"result_{args.mode}_{tag}_{time.strftime('%H%M%S')}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["result"], indent=1))


if __name__ == "__main__":
    main()
