"""Deterministic wall factor that matches the 2D/1D chain to the first-order white-wall model (2026-11-29).

The chain's in-plane operator is the closed-white directional radial action (its white return pools all
eight axial directions, so it already returns no odd part) plus the wall-P1 removal kappa*C*W on region 127.
Its in-plane first-order problem for the odd (axial-gradient) flux is

    (sigma + A + C kappa W) X = -mu psi0                     (per region, per axial direction)

with psi0 the plane solution.  The true first-order problem is the track sweep with white walls
(d4a_wall_gradient_tracks.cpp).  C is chosen so that the axial section current sum_a w_a mu_a <X_a> equals
the true one: it is the wall factor that makes the chain's in-plane odd response exact in the first-order
gradient model, with no Monte Carlo input.
"""
import numpy as np


def chain_current(action, sigma, psi0_regions, mu, w, area, wall, kappa, wall_angles, C):
    """Section-averaged axial current of the chain's odd flux for one zone/group."""
    na, nr = len(mu), len(area)
    h = action.copy()
    h[np.diag_indices(na * nr)] += np.tile(sigma, na)
    h4 = h.reshape(na, nr, na, nr)
    h4[:, wall, :, wall] += C * kappa * wall_angles
    rhs = (-mu[:, None] * psi0_regions[None, :]).ravel()
    X = np.linalg.solve(h, rhs).reshape(na, nr)
    return float(np.sum(w * mu * (X @ area)) / area.sum()), X


def match(action, sigma, psi0_regions, mu, w, area, wall, kappa, wall_angles, j_true, lo=0.0, hi=20.0):
    f = lambda c: chain_current(action, sigma, psi0_regions, mu, w, area, wall, kappa, wall_angles, c)[0] - j_true
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        return float("nan"), flo + j_true, fhi + j_true
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if f(mid) * flo > 0:
            lo, flo = mid, f(mid)
        else:
            hi = mid
    return 0.5 * (lo + hi), f(0) + j_true, f(1) + j_true
