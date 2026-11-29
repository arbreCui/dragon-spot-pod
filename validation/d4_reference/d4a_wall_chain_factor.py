"""Chain-matched D4-A wall factor, deterministic (2026-11-29).

For each plane z and group g: the true first-order white-wall axial section current comes from the track sweep
(d4a_wall_gradient_tracks.cpp, psi1 enters the wall with zero odd part); the chain's own in-plane problem
(sigma + A_closed_white + C kappa W) X = -mu psi0 (d4a_wall_chain_match.py) gives C such that the two currents agree.
psi0 per region is the archived CLOSED/20 plane flux scaled to the sweep's section-mean psi0.
Output: validation/artifacts/d4a-wall-gradient-20261128/wall_factor_chain.{npy,txt,json}.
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


def main():
    t0 = time.time()
    mg = Multigroup(load_all_tracks=False)
    data = mg.base
    _, skip, count, _ = rays(m.TRACK, None, False)
    with _open_xsm(m.SERIES / "map20" / "closed_snapshots.xsm") as x:
        t = directories(x, x.root, "TRACK", 3)[0]
        mu = -vector(x, t, "XMU$MCCG").astype(float)
        secant = vector(x, t, "ZMU$MCCG").astype(float)
    sig = np.empty((3, NG, NR)); src = np.empty((3, NG, NR)); flux = np.empty((3, NG, NR))
    for z in range(3):
        for g in range(NG):
            r = read_white_response(z + 1, g + 1)
            sig[z, g], src[z, g], flux[z, g] = r.total_xs, r.saved_source, r.saved_flux
            if os.environ.get("D4A_FACTOR_NO_LEAK"):      # 2026-11-29 variant: in-plane source without the axial-leakage term
                src[z, g] = src[z, g] + np.asarray(r.leak) * r.saved_flux
    with TemporaryDirectory() as d:
        d = Path(d)
        exe = d / "sweep"
        subprocess.run(["c++", "-O3", "-std=c++17", "-pthread", str(m.KERNEL), "-o", str(exe)], check=True)
        with (d / "in.bin").open("wb") as f:
            np.array([3 * NG, len(mu)], "<i4").tofile(f)
            secant.astype("<f8").tofile(f); mu.astype("<f8").tofile(f)
            np.stack([sig, src], axis=2).reshape(3 * NG, 2 * NR).astype("<f8").tofile(f)
        subprocess.run([str(exe), str(m.TRACK), str(d / "in.bin"), str(d / "out.bin"), str(skip), str(count), str(m.WALL)], check=True)
        res = np.fromfile(d / "out.bin", m.DT).reshape(3, NG, len(mu))
    t_sweep = time.time() - t0
    wpos = data.angle_weight[data.mu > 0]
    W = wpos * np.sqrt(1 - mu**2)
    node = np.array([int(np.argmin(abs(mu - abs(v)))) for v in data.mu])
    na, wall = len(data.mu), m.WALL
    kappa = data.wall_perimeter_cm / data.area[wall]
    area = data.area
    rows = np.arange(na) * NR + wall
    C = np.full((3, NG), np.nan)
    C2 = np.full((3, NG), np.nan)
    J2_1 = np.empty((3, NG))
    J0 = np.empty((3, NG)); J1 = np.empty((3, NG)); JT = np.empty((3, NG))
    for g in range(NG):
        action = mg.action(g)
        for z in range(3):
            o = res[z, g]
            F = np.einsum("p,pf->f", W, o["exit_measure"])
            psi_in = np.linalg.solve(np.eye(NF) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None],
                                     np.einsum("p,pf->f", W, o["Jsrc"]) / F)
            jt = np.array([(o["A1src"][p] + o["A1face"][p] @ psi_in) / secant[p] / o["all_measure"][p] for p in range(len(mu))])
            a0 = np.array([(o["A0src"][p] + o["A0face"][p] @ psi_in) / secant[p] / o["all_measure"][p] for p in range(len(mu))])
            j_true = float(np.sum(data.angle_weight * np.abs(data.mu) * jt[node]))
            psi0 = flux[z, g] * (a0.mean() / (area @ flux[z, g] / area.sum()))
            h = action[z].copy()
            h[np.diag_indices(na * NR)] += np.tile(sig[z, g], na)
            lu = lu_factor(h)
            rhs = (-data.mu[:, None] * psi0[None, :]).ravel()
            y0 = lu_solve(lu, rhs)
            U = np.zeros((na * NR, na)); U[rows, np.arange(na)] = 1.0
            Z = lu_solve(lu, U)
            KW = kappa * data.wall_angles          # (na, na), acts on X[:, wall]
            weight_j = (data.angle_weight * data.mu)[:, None] * area[None, :] / area.sum()

            def current(c):
                if c == 0:
                    X = y0
                else:
                    small = np.eye(na) / c + KW @ Z[rows]
                    X = y0 - Z @ np.linalg.solve(small, KW @ y0[rows])
                return float(np.sum(weight_j * X.reshape(na, NR)))
            J0[z, g], J1[z, g], JT[z, g] = current(0.0), current(1.0), j_true
            # the same problem in SPOT's own rank-2 representation (Galerkin projection on the POD basis)
            b = mg.basis[g]
            wr = area / area.sum()
            trial = np.kron(np.eye(na), b)
            test = np.kron(np.eye(na), b.T * wr)
            Hp = test @ h @ trial
            Wfull = np.zeros_like(h)
            Wfull.reshape(na, NR, na, NR)[:, wall, :, wall] = KW
            Wp = test @ Wfull @ trial
            rp = test @ rhs

            def current2(c):
                X = trial @ np.linalg.solve(Hp + c * Wp, rp)
                return float(np.sum(weight_j * X.reshape(na, NR)))
            J2_1[z, g] = current2(1.0)
            lo2, hi2 = 0.0, 20.0
            f0, f1 = current2(lo2) - j_true, current2(hi2) - j_true
            if f0 * f1 < 0:
                for _ in range(60):
                    mid = 0.5 * (lo2 + hi2)
                    fm = current2(mid) - j_true
                    if fm * f0 > 0:
                        lo2, f0 = mid, fm
                    else:
                        hi2 = mid
                C2[z, g] = 0.5 * (lo2 + hi2)
            lo, hi = 0.0, 20.0
            flo, fhi = current(lo) - j_true, current(hi) - j_true
            if flo * fhi > 0:
                continue
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                fm = current(mid) - j_true
                if fm * flo > 0:
                    lo, flo = mid, fm
                else:
                    hi = mid
            C[z, g] = 0.5 * (lo + hi)
        if (g + 1) % 37 == 0:
            print("group", g + 1, f"{time.time() - t0:.0f}s", flush=True)
    phi127 = flux[:, :, wall]
    ok = ~np.isnan(C)
    summary = dict(groups=NG, planes=3, no_root=int((~ok).sum()), sweep_s=t_sweep, total_s=time.time() - t0,
                   chain_factor_flux_weighted_by_plane=[float(np.sum(phi127[z][ok[z]] * C[z][ok[z]]) / phi127[z][ok[z]].sum()) for z in range(3)],
                   chain_factor_median=float(np.nanmedian(C)), chain_factor_range=[float(np.nanmin(C)), float(np.nanmax(C))],
                   current_C0_over_true_flux_weighted=[float(np.sum(phi127[z] * J0[z] / JT[z]) / phi127[z].sum()) for z in range(3)],
                   rank2_chain_factor_flux_weighted_by_plane=[float(np.nansum(phi127[z] * C2[z]) / phi127[z][~np.isnan(C2[z])].sum()) for z in range(3)],
                   rank2_chain_factor_median=float(np.nanmedian(C2)), rank2_chain_factor_range=[float(np.nanmin(C2)), float(np.nanmax(C2))],
                   rank2_no_root=int(np.isnan(C2).sum()),
                   rank2_current_C1_over_true_flux_weighted=[float(np.sum(phi127[z] * J2_1[z] / JT[z]) / phi127[z].sum()) for z in range(3)],
                   current_C1_over_true_flux_weighted=[float(np.sum(phi127[z] * J1[z] / JT[z]) / phi127[z].sum()) for z in range(3)])
    sfx = "_noleak" if os.environ.get("D4A_FACTOR_NO_LEAK") else ""
    if sfx:
        np.save(m.OUT / "wall_factor_chain_noleak.npy", C); np.save(m.OUT / "wall_factor_chain_rank2_noleak.npy", C2)
        (m.OUT / "wall_factor_chain_noleak.json").write_text(json.dumps(summary, indent=1) + "\n")
        print(json.dumps(summary, indent=1)); return
    np.save(m.OUT / "wall_factor_chain.npy", C)
    Cf = np.where(ok, C, 1.0)
    m.write_factor(np.repeat(Cf[:, :, None], len(mu), axis=2), mu, m.OUT / "wall_factor_chain.txt")
    np.save(m.OUT / "wall_factor_chain_rank2.npy", C2)
    C2f = np.where(np.isnan(C2), 1.0, C2)
    m.write_factor(np.repeat(C2f[:, :, None], len(mu), axis=2), mu, m.OUT / "wall_factor_chain_rank2.txt")
    (m.OUT / "wall_factor_chain.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
