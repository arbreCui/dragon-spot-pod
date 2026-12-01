"""One-group heterogeneous D4-A check of the white-wall factor (2026-11-29).

Collapse the middle-zone 370-group cross sections to one group per material (flux-volume weighted with the
CLOSED/20 field; total and total P0 scattering, isotropic), use them in all three zones, put a uniform
isotropic fixed source in the fuel, white side walls and vacuum ends (150 cm), and compare:
  * the directional 2D/1D chain (actual SAL tracks, closed-white action, wall-P1 term x C) at 384 layers,
    C = 0, 1 and the chain-matched C of this case (d4a_wall_chain_match + the first-order track sweep);
  * the archived 3-D continuous-geometry Monte Carlo kernel (d4a_3d_histories.cpp, action mode) with a
    one-group physics pack built from the same collapsed data (raw leakage tallies; no control variates).
  python3 d4a_wall_onegroup_het.py chain|mc|both [--histories N --replicas R]
Output: validation/artifacts/d4a-wall-gradient-20261128/onegroup_het/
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
from d4a_homogeneous_check import kernel_response, leakage, trace_for  # noqa: E402
from d4a_reference_diagnosis import exponential_weights, solve_with_weights, split_layers  # noqa: E402
from probe_directional_tracks_timing import setup  # noqa: E402

OUT = wgm.OUT / "onegroup_het"
NR, NG = 132, 370
from d4a_3d_pack import PACK as SCR  # noqa: E402  (2026-12-01: durable 3-D physics pack, scratch path only as fallback)


def collapsed():
    from d4a_multigroup_directional import Multigroup
    mg = Multigroup(load_all_tracks=False)
    phi = mg.saved_moments[:, 0]                       # (g, r, z)
    vol = mg.volume
    sig, sca, sp1 = {}, {}, {}
    for typ in range(6):
        cells = (mg.materials % 6) == typ
        mixes = np.unique(mg.materials[cells])
        w = np.zeros(NG); st = 0.0; ss = 0.0; s1 = 0.0
        for mix in mixes:
            c = mg.materials == mix
            wm = (phi[:, c] * vol[c]).sum(axis=1)
            w += wm
            st += (mg.total[mix] * wm).sum()
            ss += (mg.scatter[mix, :, :, 0].sum(axis=1) * wm).sum()
            s1 += (mg.scatter[mix, :, :, 1].sum(axis=1) * wm).sum()
        sig[typ], sca[typ], sp1[typ] = st / w.sum(), ss / w.sum(), s1 / w.sum()
    mat_type = mg.materials[:, 5] % 6                  # region material type (same in every zone here)
    return mg, sig, sca, sp1, mat_type


def chain(args, mg, sig, sca, mat_type, sp1=None):
    """sp1 given: D4-A treatment of linear anisotropy, i.e. radial action and first-order sweep with the
    transport-corrected total sigma - Sigma_s1 (P0 only), axial solve with the original total and P0 + P1."""
    base = mg.base
    st = np.array([sig[t] for t in mat_type]); ss = np.array([sca[t] for t in mat_type])
    s1 = np.zeros_like(st) if sp1 is None else np.array([sp1[t] for t in mat_type])
    st_tr, ss_tr = st - s1, ss - s1
    fuel = (mat_type == 3).astype(float)
    shape = base.total.shape
    data = replace(base, total=np.repeat(st[:, None], shape[1], 1),
                   self_scatter=np.stack([np.repeat(ss[:, None], shape[1], 1), np.repeat(s1[:, None], shape[1], 1), np.zeros(shape)]),
                   source=np.stack([np.repeat(fuel[:, None], shape[1], 1), np.zeros(shape), np.zeros(shape)]))
    geo, _ = setup()
    mu_pos = data.mu[data.mu > 0]; w_pos = data.angle_weight[data.mu > 0]
    with TemporaryDirectory() as d:
        b = Path(d) / "r"
        subprocess.run(["c++", "-O3", "-std=c++17", "-ffp-contract=off", str(TRACE_KERNEL), "-o", str(b)], check=True)
        raw, sin = kernel_response(b, geo, Path(d), mu_pos, st_tr)
    tr = trace_for(raw, sin, w_pos, geo["data"].area, geo["surface"], "native"); tr.mu_abs = mu_pos
    action = close_white(data, tr).action
    res = {}
    fine0 = split_layers(data, 32)

    def solve(c):
        dc = replace(fine0, wall_angles=fine0.wall_angles * c) if c > 0 else replace(fine0, wall_perimeter_cm=0.0)
        faces, cells = solve_with_weights(dc, action, exponential_weights(dc))
        return leakage(dc, faces, cells), cells
    for c in (0.0, 1.0):
        r, cells = solve(c)
        res[f"C{c}"] = r["leakage_fraction"]
        print("chain C", c, r["leakage_fraction"], flush=True)
        if c == 1.0:
            phi_mid = np.einsum("a,ar->r", data.angle_weight, cells[cells.shape[0] // 2])
    # chain-matched factor for this case: true first-order sweep with q = fuel + scattering of phi_mid
    q = fuel + ss_tr * phi_mid
    _, skip, count, _ = __import__("d4a_native_radial_table").rays(wgm.TRACK, None, False)
    from d4a_3d_reference_xs import directories, vector
    from d4a_map9_leakage import _open_xsm
    with _open_xsm(wgm.SERIES / "map20" / "closed_snapshots.xsm") as x:
        t = directories(x, x.root, "TRACK", 3)[0]
        mu = -vector(x, t, "XMU$MCCG").astype(float); sec = vector(x, t, "ZMU$MCCG").astype(float)
    with TemporaryDirectory() as d:
        d = Path(d); exe = d / "s"
        subprocess.run(["c++", "-O3", "-std=c++17", "-pthread", str(wgm.KERNEL), "-o", str(exe)], check=True)
        with (d / "in").open("wb") as f:
            np.array([1, 4], "<i4").tofile(f); sec.astype("<f8").tofile(f); mu.astype("<f8").tofile(f)
            np.r_[st_tr, q].astype("<f8").tofile(f)
        subprocess.run([str(exe), str(wgm.TRACK), str(d / "in"), str(d / "o"), str(skip), str(count), str(wgm.WALL)], check=True)
        o = np.fromfile(d / "o", wgm.DT).reshape(4)
    W = w_pos * np.sqrt(1 - mu**2)
    F = np.einsum("p,pf->f", W, o["exit_measure"])
    pin = np.linalg.solve(np.eye(12) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None], np.einsum("p,pf->f", W, o["Jsrc"]) / F)
    jt = np.array([(o["A1src"][p] + o["A1face"][p] @ pin) / sec[p] / o["all_measure"][p] for p in range(4)])
    a0 = np.array([(o["A0src"][p] + o["A0face"][p] @ pin) / sec[p] / o["all_measure"][p] for p in range(4)])
    node = np.array([int(np.argmin(abs(mu - abs(v)))) for v in data.mu])
    j_true = float(np.sum(data.angle_weight * np.abs(data.mu) * jt[node]))
    area = data.area
    psi0 = phi_mid * (a0.mean() / (area @ phi_mid / area.sum()))
    kappa = data.wall_perimeter_cm / area[data.wall_region]
    cm, j0, j1 = match(action[0], st_tr, psi0, data.mu, data.angle_weight, area, data.wall_region, kappa, data.wall_angles, j_true)
    res["chain_matched_C"] = cm
    res["J_chain_C0_over_true"] = j0 / j_true; res["J_chain_C1_over_true"] = j1 / j_true
    print("chain-matched C", cm, flush=True)
    for c in (cm, 0.5 * (1 + cm)):
        r, _ = solve(c)
        res[f"C{c:.4f}"] = r["leakage_fraction"]
        print("chain C", c, r["leakage_fraction"], flush=True)
    return res


def mc(args, sig, sca, sp1=None, transport_corrected=False, label="physics"):
    from d4a_3d_iterations import action, parse_grid, source_law
    from d4a_3d_prepare import OUT as OUT3
    phys = OUT / label
    phys.mkdir(parents=True, exist_ok=True)
    nm = 18
    total = np.ones((nm, NG)); s0 = np.zeros((nm, NG, NG)); s1 = np.zeros((nm, NG, NG))
    for mix in range(nm):
        t1, c1 = sig[mix % 6], sca[mix % 6]
        if sp1 is not None and transport_corrected:
            t1, c1 = t1 - sp1[mix % 6], c1 - sp1[mix % 6]
        elif sp1 is not None:
            s1[mix, 0, 0] = sp1[mix % 6]
        total[mix, 0] = t1; s0[mix, 0, 0] = c1
    q = np.zeros((3, NG)); q[:, 0] = 1.0
    with (phys / "physics.bin").open("wb") as f:
        for a in (total, s0, s1, np.zeros((nm, NG)), np.zeros((nm, NG)), q):
            np.ascontiguousarray(a, "<f8").tofile(f)
    np.savez_compressed(phys / "physics.npz", q=q, fspectrum=np.zeros((3, NG, NG)))
    shutil.copy(SCR / "adjoint.bin", phys / "adjoint.bin")
    mesh = parse_grid("96:25:4:2")
    law = source_law(mesh, q, json.loads((OUT3 / "geometry.json").read_text())["pin_orbit_multiplicities"])
    seeds = [int(np.random.SeedSequence([20261129, 7, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(args.replicas)]
    work = OUT / "mc_work"; work.mkdir(exist_ok=True)

    def one(seed):
        (inc, t), = action(SCR / "histories_action", phys, [mesh], [law], [law], seed, args.histories, work)
        return t
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as pool:
        tl = np.array(list(pool.map(one, seeds)))
    leak = tl[:, 0] + tl[:, 1]
    return dict(histories=args.histories * args.replicas, replicas=args.replicas, seconds=time.time() - t0,
                leakage_fraction=float(leak.mean()), leakage_se=float(leak.std(ddof=1) / np.sqrt(len(leak))),
                bottom=float(tl[:, 0].mean()), top=float(tl[:, 1].mean()), removal=float(tl[:, 5].mean()))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["chain", "mc", "both", "p1"])
    ap.add_argument("--histories", type=int, default=500000)
    ap.add_argument("--replicas", type=int, default=6)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    mg, sig, sca, sp1, mat_type = collapsed()
    out = dict(collapsed_total={int(k): v for k, v in sig.items()}, collapsed_scatter={int(k): v for k, v in sca.items()},
               collapsed_p1={int(k): v for k, v in sp1.items()})
    if args.mode == "p1":
        out["mc_3d_p1"] = mc(args, sig, sca, sp1, False, "physics_p1")
        out["mc_3d_transport_corrected"] = mc(args, sig, sca, sp1, True, "physics_tc")
        out["chain_384_p1"] = chain(args, mg, sig, sca, mat_type, sp1)
    if args.mode in ("chain", "both"):
        out["chain_384"] = chain(args, mg, sig, sca, mat_type)
    if args.mode in ("mc", "both"):
        out["mc_3d"] = mc(args, sig, sca)
    path = OUT / f"result_{args.mode}_{time.strftime('%H%M%S')}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
