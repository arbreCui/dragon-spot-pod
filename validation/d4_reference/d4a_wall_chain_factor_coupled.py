"""Group-coupled chain-matched D4-A wall factor (2026-12-01).

As d4a_wall_chain_factor_p1.py (original totals, explicit P1, white walls, zero odd return), but the P1 transfers
between groups are kept on both sides (d4a_wall_coupled.py):
  true:   per zone, all 370 groups swept together, b_g,r = (3/2) sum_h S1_r(h->g) J_h,r iterated to convergence;
  chain:  (sigma + A_g - P1self + C_g kappa W) X_g = -mu psi0_g + (3/2) sum_{h!=g} S1(h->g) mu (w mu . X_h),
          C_g matched per group inside a Gauss-Seidel sweep over groups until C is stationary.
Full rank and Galerkin rank 2 (SPOT basis).  Outputs (artifacts/d4a-wall-gradient-20261128):
  wall_factor_chain_coupled.npy (3, 370), wall_factor_chain_rank2_coupled.npy/.txt (SPOT_D4A_WALL_FACTOR file).
The 4- and 370-group fixed-source tests (d4a_wall_fewgroup_het.py --coupled-factors) reproduce 3-D MC
within 0.006 pp with this matching, against -0.014/-0.040 pp for per-group matching.
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d4a_wall_coupled as wc  # noqa: E402
import d4a_wall_gradient_model as m  # noqa: E402
from d4a_multigroup_directional import Multigroup  # noqa: E402
from d4a_white_radial_response import NG, NR, read_white_response  # noqa: E402


def log(msg):
    print(msg, flush=True)


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--basis", default=None, help="Galerkin basis npy (G, R, m): match only this projected chain (no full rank)")
    ap.add_argument("--tag", default="", help="output suffix with --basis")
    ap.add_argument("--out-dir", default=None, help="2026-12-01: output directory for the --basis factor (default the wall-gradient artifacts)")
    ap.add_argument("--test-basis", default=None, help="Petrov-Galerkin test basis npy (G, R, m) for the projected chain")
    args = ap.parse_args()
    t0 = time.time()
    mg = Multigroup(load_all_tracks=False)
    if args.basis:
        mg.basis = np.load(args.basis).astype(float)
    data = mg.base
    wpos = data.angle_weight[data.mu > 0]
    area = data.area
    layer = [4 * z + 1 for z in range(3)]
    mats = np.stack([mg.materials[:, layer[z]] for z in range(3)])
    C = np.full((3, NG), np.nan); C2 = np.full((3, NG), np.nan); info = {}
    for z in range(3):
        sig_tr = np.empty((NG, NR)); src = np.empty((NG, NR)); flux = np.empty((NG, NR))
        for g in range(NG):
            r = read_white_response(z + 1, g + 1)
            sig_tr[g], src[g], flux[g] = r.total_xs, r.saved_source, r.saved_flux
        sig = mg.total[mats[z]].T                                            # (G, R)
        q = src + (sig - sig_tr) * flux
        s1 = mg.scatter[mats[z], :, :, 1]                                    # (R, from, to)
        log(f"zone {z + 1}: true coupled sweep")
        jt, a0, _, mu = wc.true_coupled(sig, q, s1, wpos, log=log)
        node = np.array([int(np.argmin(abs(mu - abs(v)))) for v in data.mu])
        j_true = np.array([float(np.sum(data.angle_weight * np.abs(data.mu) * jt[g][node])) for g in range(NG)])
        psi0 = np.stack([flux[g] * (a0[g].mean() / (area @ flux[g] / area.sum())) for g in range(NG)])
        act = lambda g: mg.action(g)[z]
        if args.basis:
            d1 = float("nan")
        else:
            log(f"zone {z + 1}: chain coupled, full rank")
            C[z], d1 = wc.chain_coupled(act, sig, psi0, s1, j_true, data, log=log)
        log(f"zone {z + 1}: chain coupled, rank 2")
        C2[z], d2 = wc.chain_coupled(act, sig, psi0, s1, j_true, data, basis=mg.basis, log=log,
                                     test_basis=None if not args.test_basis else np.load(args.test_basis))
        info[z] = dict(full_last_dC=d1, rank2_last_dC=d2, seconds=time.time() - t0)
        log(f"zone {z + 1} done {time.time() - t0:.0f}s")
    if args.basis:
        np.save(Path(args.out_dir or m.OUT) / f"wall_factor_chain_basis{args.tag}_coupled.npy", C2)
        log(json.dumps(dict(basis=args.basis, no_root=int(np.isnan(C2).sum()), zones=info, seconds=time.time() - t0)))
        return
    phi127 = np.stack([np.stack([read_white_response(z + 1, g + 1).saved_flux[m.WALL] for g in range(NG)]) for z in range(3)])

    def fw(A):
        ok = ~np.isnan(A)
        return [float(np.sum(phi127[z][ok[z]] * A[z][ok[z]]) / phi127[z][ok[z]].sum()) for z in range(3)]
    old = np.load(m.OUT / "wall_factor_chain.npy"); old2 = np.load(m.OUT / "wall_factor_chain_rank2.npy")
    summary = dict(full_rank_flux_weighted=fw(C), rank2_flux_weighted=fw(C2),
                   per_group_full_flux_weighted=fw(old), per_group_rank2_flux_weighted=fw(old2),
                   no_root_full=int(np.isnan(C).sum()), no_root_rank2=int(np.isnan(C2).sum()), zones=info,
                   seconds=time.time() - t0)
    np.save(m.OUT / "wall_factor_chain_coupled.npy", C); np.save(m.OUT / "wall_factor_chain_rank2_coupled.npy", C2)
    m.write_factor(np.repeat(np.where(np.isnan(C2), 1.0, C2)[:, :, None], 4, axis=2), mu, m.OUT / "wall_factor_chain_rank2_coupled.txt")
    (m.OUT / "wall_factor_chain_coupled.json").write_text(json.dumps(summary, indent=1) + "\n")
    log(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
