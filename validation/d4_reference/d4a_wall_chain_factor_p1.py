"""Chain-matched D4-A wall factor, P1 variant (2026-11-29).

Same as d4a_wall_chain_factor.py but the first-order problem uses the original total cross section with an
explicit within-group P1 self-scattering of psi1, instead of the transport-corrected total:
  true:   sweep with sigma_orig, q_orig = q + (sigma_orig - sigma_tr) phi, psi1 source -mu psi0 + mu b_r,
          b_r = (3/2) Sigma_s1 sum_b w_b mu_b <psi1_b>_r iterated to convergence (white walls, zero odd return)
  chain:  (sigma_orig + A - P1 + C kappa W) X = -mu psi0, P1 = (3/2) Sigma_s1 mu_a w_b mu_b within each region
(the closed-white action A itself is the cached transport-corrected one).  Full-rank and rank-2 matches.
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "8")
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np
from scipy.linalg import lu_factor, lu_solve

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d4a_wall_gradient_model as m  # noqa: E402
from d4a_3d_reference_xs import directories, vector  # noqa: E402
from d4a_map9_leakage import _open_xsm  # noqa: E402
from d4a_multigroup_directional import Multigroup  # noqa: E402
from d4a_native_radial_table import rays  # noqa: E402
from d4a_white_radial_response import NF, NG, NR, read_white_response  # noqa: E402

KERNEL = Path(__file__).with_name("d4a_wall_gradient_tracks_p1.cpp")
base = [("Jsrc", "<f8", NF), ("M", "<f8", (NF, NF)), ("E1src", "<f8", NF), ("E1face", "<f8", (NF, NF)),
        ("R1src", "<f8"), ("R1face", "<f8", NF), ("R0src", "<f8"), ("R0face", "<f8", NF),
        ("exit_measure", "<f8", NF), ("region_measure", "<f8"),
        ("A1src", "<f8"), ("A1face", "<f8", NF), ("A0src", "<f8"), ("A0face", "<f8", NF), ("all_measure", "<f8"),
        ("G1src", "<f8", NR), ("G1face", "<f8", (NR, NF)), ("Gmeasure", "<f8", NR)]
DT = np.dtype(base)


def main(iterations=8):
    t0 = time.time()
    mg = Multigroup(load_all_tracks=False)
    data = mg.base
    _, skip, count, _ = rays(m.TRACK, None, False)
    with _open_xsm(m.SERIES / "map20" / "closed_snapshots.xsm") as x:
        t = directories(x, x.root, "TRACK", 3)[0]
        mu = -vector(x, t, "XMU$MCCG").astype(float)
        secant = vector(x, t, "ZMU$MCCG").astype(float)
    np_ = len(mu)
    wpos = data.angle_weight[data.mu > 0]
    node = np.array([int(np.argmin(abs(mu - abs(v)))) for v in data.mu])
    sig_tr = np.empty((3, NG, NR)); src = np.empty((3, NG, NR)); flux = np.empty((3, NG, NR))
    for z in range(3):
        for g in range(NG):
            r = read_white_response(z + 1, g + 1)
            sig_tr[z, g], src[z, g], flux[z, g] = r.total_xs, r.saved_source, r.saved_flux
    layer = [4 * z + 1 for z in range(3)]
    mats = np.stack([mg.materials[:, layer[z]] for z in range(3)])              # (3, NR)
    sig = np.stack([mg.total[mats[z]].T for z in range(3)])                     # (3, NG, NR)
    s1 = np.stack([np.stack([mg.scatter[mats[z], g, g, 1] for g in range(NG)]) for z in range(3)])
    q = src + (sig - sig_tr) * flux
    b = np.zeros_like(q)
    W = wpos * np.sqrt(1 - mu**2)
    hist = []
    with TemporaryDirectory() as d:
        d = Path(d)
        exe = d / "sweep"
        subprocess.run(["c++", "-O3", "-std=c++17", "-pthread", str(KERNEL), "-o", str(exe)], check=True)
        for it in range(iterations):
            with (d / "in.bin").open("wb") as f:
                np.array([3 * NG, np_], "<i4").tofile(f)
                secant.astype("<f8").tofile(f); mu.astype("<f8").tofile(f)
                np.stack([sig, q, b], axis=2).reshape(3 * NG, 3 * NR).astype("<f8").tofile(f)
            subprocess.run([str(exe), str(m.TRACK), str(d / "in.bin"), str(d / "out.bin"), str(skip), str(count), str(m.WALL)], check=True)
            res = np.fromfile(d / "out.bin", DT).reshape(3, NG, np_)
            bnew = np.empty_like(b)
            for z in range(3):
                for g in range(NG):
                    o = res[z, g]
                    F = np.einsum("p,pf->f", W, o["exit_measure"])
                    psi_in = np.linalg.solve(np.eye(NF) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None],
                                             np.einsum("p,pf->f", W, o["Jsrc"]) / F)
                    X = np.stack([(o["G1src"][p] + o["G1face"][p] @ psi_in) / secant[p] / o["Gmeasure"][p] for p in range(np_)])
                    bnew[z, g] = 1.5 * s1[z, g] * 2 * np.einsum("p,pr->r", wpos * mu, X)
            change = float(np.abs(bnew - b).max() / max(np.abs(bnew).max(), 1e-300))
            b = bnew
            hist.append(change)
            print("iteration", it + 1, "relative change of P1 source", change, f"{time.time() - t0:.0f}s", flush=True)
            if change < 1e-4:
                break
    na, wall = len(data.mu), m.WALL
    kappa = data.wall_perimeter_cm / data.area[wall]
    area = data.area
    rows = np.arange(na) * NR + wall
    C = np.full((3, NG), np.nan); C2 = np.full((3, NG), np.nan)
    weight_j = (data.angle_weight * data.mu)[:, None] * area[None, :] / area.sum()
    KW = kappa * data.wall_angles
    for g in range(NG):
        action = mg.action(g)
        for z in range(3):
            o = res[z, g]
            F = np.einsum("p,pf->f", W, o["exit_measure"])
            psi_in = np.linalg.solve(np.eye(NF) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None],
                                     np.einsum("p,pf->f", W, o["Jsrc"]) / F)
            jt = np.array([(o["A1src"][p] + o["A1face"][p] @ psi_in) / secant[p] / o["all_measure"][p] for p in range(np_)])
            a0 = np.array([(o["A0src"][p] + o["A0face"][p] @ psi_in) / secant[p] / o["all_measure"][p] for p in range(np_)])
            j_true = float(np.sum(data.angle_weight * np.abs(data.mu) * jt[node]))
            psi0 = flux[z, g] * (a0.mean() / (area @ flux[z, g] / area.sum()))
            h = action[z].copy()
            h[np.diag_indices(na * NR)] += np.tile(sig[z, g], na)
            h4 = h.reshape(na, NR, na, NR)
            p1 = 1.5 * np.outer(data.mu, data.angle_weight * data.mu)          # (na, na)
            for r in range(NR):
                h4[:, r, :, r] -= s1[z, g, r] * p1
            rhs = (-data.mu[:, None] * psi0[None, :]).ravel()
            lu = lu_factor(h)
            y0 = lu_solve(lu, rhs)
            U = np.zeros((na * NR, na)); U[rows, np.arange(na)] = 1.0
            Z = lu_solve(lu, U)

            def current(c):
                X = y0 if c == 0 else y0 - Z @ np.linalg.solve(np.eye(na) / c + KW @ Z[rows], KW @ y0[rows])
                return float(np.sum(weight_j * X.reshape(na, NR)))
            C[z, g] = bisect(current, j_true)
            bb = mg.basis[g]; wr = area / area.sum()
            trial = np.kron(np.eye(na), bb); test = np.kron(np.eye(na), bb.T * wr)
            Hp = test @ h @ trial
            Wf = np.zeros_like(h); Wf.reshape(na, NR, na, NR)[:, wall, :, wall] = KW
            Wp = test @ Wf @ trial; rp = test @ rhs
            C2[z, g] = bisect(lambda c: float(np.sum(weight_j * (trial @ np.linalg.solve(Hp + c * Wp, rp)).reshape(na, NR))), j_true)
    phi127 = flux[:, :, wall]

    def fw(A):
        ok = ~np.isnan(A)
        return [float(np.sum(phi127[z][ok[z]] * A[z][ok[z]]) / phi127[z][ok[z]].sum()) for z in range(3)]
    old = np.load(m.OUT / "wall_factor_chain.npy"); old2 = np.load(m.OUT / "wall_factor_chain_rank2.npy")
    summary = dict(p1_iterations=hist, full_rank_flux_weighted=fw(C), full_rank_median=float(np.nanmedian(C)),
                   rank2_flux_weighted=fw(C2), rank2_median=float(np.nanmedian(C2)),
                   no_root_full=int(np.isnan(C).sum()), no_root_rank2=int(np.isnan(C2).sum()),
                   transport_corrected_full_flux_weighted=fw(old), transport_corrected_rank2_flux_weighted=fw(old2),
                   ratio_full_median=float(np.nanmedian(C / old)), ratio_rank2_median=float(np.nanmedian(C2 / old2)),
                   seconds=time.time() - t0)
    np.save(m.OUT / "wall_factor_chain_p1.npy", C); np.save(m.OUT / "wall_factor_chain_rank2_p1.npy", C2)
    m.write_factor(np.repeat(np.where(np.isnan(C2), 1.0, C2)[:, :, None], np_, axis=2), mu, m.OUT / "wall_factor_chain_rank2_p1.txt")
    (m.OUT / "wall_factor_chain_p1.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


def bisect(f, target, lo=0.0, hi=20.0):
    flo, fhi = f(lo) - target, f(hi) - target
    if flo * fhi > 0:
        return float("nan")
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        fm = f(mid) - target
        if fm * flo > 0:
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


if __name__ == "__main__":
    main()
