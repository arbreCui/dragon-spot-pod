"""Group-coupled matching of the white-wall P1 factor (2026-11-30).

The per-group matching (d4a_wall_chain_factor.py) solves each group's first-order odd flux with in-group
transport only.  With many groups a growing share of a group's axial current arrives by P1 transfer from other
groups, with a different radial shape near the wall.  Here both sides carry the inter-group coupling:

  true (2-D tracks, white walls, psi1 enters with zero odd part):
      sin(theta) dpsi1_g/dt + sigma_g psi1_g = -mu psi0_g + mu b_g,r,
      b_g,r = (3/2) sum_h S1_r(h->g) J_h,r,   J_h,r = sum_b w_b mu_b <psi1_h,b>_r       (all h, including g)
      iterated with the P1 kernel d4a_wall_gradient_tracks_p1.cpp (region-wise psi1 means).
  chain (in-plane operator of the 2D/1D solver):
      (sigma_g + A_g - P1self_g + C_g kappa W) X_g = -mu psi0_g + (3/2) sum_{h != g} S1(h->g) mu (w mu . X_h)
      Gauss-Seidel over groups; after every sweep C_g <- C_g * (J_chain,g / J_true,g) so that every group's
      axial section current matches the true coupled one.  Full rank, or Galerkin rank 2 on the SPOT basis.
Totals are the original (not transport-corrected) ones in both problems, with explicit P1 (as in the P1 variant).
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np
from scipy.linalg import lu_factor, lu_solve

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d4a_wall_gradient_model as wgm  # noqa: E402
from d4a_wall_chain_factor_p1 import DT as DT_P1  # noqa: E402

KERNEL_P1 = Path(__file__).with_name("d4a_wall_gradient_tracks_p1.cpp")
NF = 12


def track_geometry():
    from d4a_3d_reference_xs import directories, vector
    from d4a_map9_leakage import _open_xsm
    from d4a_native_radial_table import rays
    _, skip, count, _ = rays(wgm.TRACK, None, False)
    with _open_xsm(wgm.SERIES / "map20" / "closed_snapshots.xsm") as x:
        t = directories(x, x.root, "TRACK", 3)[0]
        mu = -vector(x, t, "XMU$MCCG").astype(float)
        secant = vector(x, t, "ZMU$MCCG").astype(float)
    return skip, count, mu, secant


def true_coupled(sig, q, s1, w_pos, iterations=40, tol=2e-4, log=print):
    """sig, q: (G, R) original totals and isotropic psi0 sources; s1: (R, H, G) P1 transfers h->g.
    Returns per group: jt (np) section-mean psi1 per |mu| node, a0 (np) section-mean psi0, X (G, np, R)."""
    G, R = sig.shape
    skip, count, mu, secant = track_geometry()
    W = w_pos * np.sqrt(1 - mu**2)
    b = np.zeros((G, R))
    with TemporaryDirectory() as d:
        d = Path(d); exe = d / "sweep"
        subprocess.run(["c++", "-O3", "-std=c++17", "-pthread", str(KERNEL_P1), "-o", str(exe)], check=True)
        for it in range(iterations):
            with (d / "in.bin").open("wb") as f:
                np.array([G, len(mu)], "<i4").tofile(f)
                secant.astype("<f8").tofile(f); mu.astype("<f8").tofile(f)
                np.stack([sig, q, b], axis=1).astype("<f8").tofile(f)
            subprocess.run([str(exe), str(wgm.TRACK), str(d / "in.bin"), str(d / "out.bin"), str(skip), str(count), str(wgm.WALL)], check=True)
            res = np.fromfile(d / "out.bin", DT_P1).reshape(G, len(mu))
            X = np.empty((G, len(mu), R)); jt = np.empty((G, len(mu))); a0 = np.empty((G, len(mu)))
            for g in range(G):
                o = res[g]
                F = np.einsum("p,pf->f", W, o["exit_measure"])
                pin = np.linalg.solve(np.eye(NF) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None], np.einsum("p,pf->f", W, o["Jsrc"]) / F)
                X[g] = np.stack([(o["G1src"][p] + o["G1face"][p] @ pin) / secant[p] / np.maximum(o["Gmeasure"][p], 1e-300) for p in range(len(mu))])
                jt[g] = [(o["A1src"][p] + o["A1face"][p] @ pin) / secant[p] / o["all_measure"][p] for p in range(len(mu))]
                a0[g] = [(o["A0src"][p] + o["A0face"][p] @ pin) / secant[p] / o["all_measure"][p] for p in range(len(mu))]
            J = 2 * np.einsum("p,gpr->gr", w_pos * mu, X)              # (G, R) odd current moment per region
            bnew = 1.5 * np.einsum("rhg,hr->gr", s1, J)
            change = float(np.abs(bnew - b).max() / max(np.abs(bnew).max(), 1e-300))
            b = bnew
            log(f"  true coupled iteration {it + 1}: P1 source change {change:.2e}")
            if change < tol:
                break
    return jt, a0, X, mu


def _bisect(f, target, lo=0.0, hi=20.0):
    flo, fhi = f(lo) - target, f(hi) - target
    if flo * fhi > 0:
        return float("nan")
    for _ in range(50):
        mid = 0.5 * (lo + hi); fm = f(mid) - target
        if fm * flo > 0:
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def chain_coupled(actions, sig, psi0, s1, j_true, data, basis=None, sweeps=40, tol=1e-5, log=print, test_basis=None):
    """actions: callable g -> (na*R, na*R) closed-white action of this zone; sig, psi0: (G, R); s1: (R, H, G);
    j_true: (G,) true section axial current; basis: (G, R, m) for rank-m Galerkin or None (full rank).
    Block Gauss-Seidel: in every sweep each group's C_g is matched exactly (bisection) with the P1 in-scatter of
    the other groups' current odd fluxes held fixed; sweeps repeat until C stops changing.
    Returns C (G,) (NaN where no root in [0, 20]; that group then keeps C = 1 in the field) and the last max |dC|."""
    G, R = sig.shape
    mu, w = data.mu, data.angle_weight
    na = len(mu); wall = data.wall_region
    kappa = data.wall_perimeter_cm / data.area[wall]
    KW = kappa * data.wall_angles
    area = data.area; wj = (w * mu)[:, None] * area[None, :] / area.sum()
    p1 = 1.5 * np.outer(mu, w * mu)                                     # (na, na) = mn[:,1] dn[1]
    rows = np.arange(na) * R + wall
    C = np.full(G, np.nan); X = np.zeros((G, na, R))
    active = np.abs(j_true) > 1e-9 * np.abs(j_true).max()
    dC = float("inf")
    for sw in range(sweeps):
        Cold = C.copy()
        for g in range(G):
            h = np.array(actions(g), dtype=float, copy=True)
            h[np.diag_indices(na * R)] += np.tile(sig[g], na)
            h4 = h.reshape(na, R, na, R)
            for r in range(R):
                h4[:, r, :, r] -= s1[r, g, g] * p1
            Jh = np.einsum("b,hbr->hr", w * mu, X)                      # (G, R) odd moments of the current fields
            Jh[g] = 0.0
            ins = 1.5 * np.einsum("rh,hr->r", s1[:, :, g], Jh)
            rhs = (-mu[:, None] * psi0[g][None, :] + mu[:, None] * ins[None, :]).ravel()
            if basis is None:
                lu = lu_factor(h)
                y0 = lu_solve(lu, rhs)
                U = np.zeros((na * R, na)); U[rows, np.arange(na)] = 1.0
                Z = lu_solve(lu, U)

                def field(c):
                    return y0 if c == 0 else y0 - Z @ np.linalg.solve(np.eye(na) / c + KW @ Z[rows], KW @ y0[rows])
            else:
                bb = basis[g]; wr = area / area.sum()
                tb = bb if test_basis is None else test_basis[g]       # 2026-12-01: optional Petrov-Galerkin test space
                trial = np.kron(np.eye(na), bb); test = np.kron(np.eye(na), tb.T * wr)
                Wf = np.zeros_like(h); Wf.reshape(na, R, na, R)[:, wall, :, wall] = KW
                Hp, Wp, rp = test @ h @ trial, test @ Wf @ trial, test @ rhs

                def field(c):
                    return trial @ np.linalg.solve(Hp + c * Wp, rp)
            cur = lambda c: float(np.sum(wj * field(c).reshape(na, R)))
            c = _bisect(cur, j_true[g]) if active[g] else float("nan")
            C[g] = c
            X[g] = field(1.0 if np.isnan(c) else c).reshape(na, R)
        both = ~np.isnan(C) & ~np.isnan(Cold)
        dC = float(np.abs(C[both] - Cold[both]).max()) if both.any() else float("inf")
        log(f"  chain coupled sweep {sw + 1}: max |dC| = {dC:.2e}, no root {int(np.isnan(C[active]).sum())}")
        if dC < tol:
            break
    return C, dC
