"""Build the D4-A rank-3 main-line inputs in one command (2026-12-02).

Rank-3 basis per group = {b1, first-order odd shape, constant}, W-orthonormal with the area weights (Gram-Schmidt
applied twice), b1 = first mode of the CLOSED/20 SPOT basis (SPOT-X-BASIS); odd shape = current-weighted
region-wise psi1 of the group-coupled first-order white-wall problem of zone 2 (d4a_wall_coupled.true_coupled),
shared by the three zones (SPOT has one basis per group).  Steps, each skipped when its output exists:
  1. odd_shapes_zone2.npy
  2. basis_rank3_b1_odd_const.npy and .txt (SPOT_POD_BASIS_FILE format: "370 132 3", then basis(i, a, g), i fastest)
  3. projected_action_rank3_b1_odd_const.txt (SPOT_D4A_RADIAL_ACTION, via d4a_projected_action.py --basis)
  4. wall_factor_chain_basis_rank3_b1_odd_const_coupled.npy and wall_factor_chain_rank3_b1_odd_const_coupled.txt
     (SPOT_D4A_WALL_FACTOR, group-coupled match on the same projection, via d4a_wall_chain_factor_coupled.py)
--verify compares every output byte for byte with the files of the same name in the reference directory.
  python3 d4a_rank3_build.py [--out DIR] [--verify]       (default DIR: the wall-gradient artifacts; ~25 min)
"""
import argparse
import filecmp
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d4a_wall_gradient_model as m  # noqa: E402

NAMES = ["odd_shapes_zone2.npy", "basis_rank3_b1_odd_const.npy", "basis_rank3_b1_odd_const.txt",
         "projected_action_rank3_b1_odd_const.txt", "wall_factor_chain_basis_rank3_b1_odd_const_coupled.npy",
         "wall_factor_chain_rank3_b1_odd_const_coupled.txt"]
MU_ASC = np.array([0.18343464, 0.52553242, 0.7966665, 0.96028984])          # |mu| nodes (only their order matters)


def odd_shapes(path):
    from d4a_multigroup_directional import Multigroup
    from d4a_white_radial_response import NG, read_white_response
    import d4a_wall_coupled as wc
    mg = Multigroup(load_all_tracks=False)
    snaps = np.stack([np.stack([read_white_response(z + 1, g + 1).saved_flux for z in range(3)], axis=1) for g in range(NG)])
    layer = 4 * 1 + 1
    mats = mg.materials[:, layer]
    sig_tr = np.stack([read_white_response(2, g + 1).total_xs for g in range(NG)])
    src = np.stack([read_white_response(2, g + 1).saved_source for g in range(NG)])
    sig = mg.total[mats].T
    q = src + (sig - sig_tr) * snaps[:, :, 1]
    s1 = mg.scatter[mats, :, :, 1]
    wpos = mg.base.angle_weight[mg.base.mu > 0]
    _, _, X, mu = wc.true_coupled(sig, q, s1, wpos, log=lambda t: print(t, flush=True))
    np.save(path, np.einsum("p,gpr->gr", wpos * mu, X))


def basis(odd_path, npy, txt):
    from d4a_multigroup_directional import Multigroup
    mg = Multigroup(load_all_tracks=False)
    odd = np.load(odd_path); w = mg.base.area / mg.base.area.sum()
    B = np.empty((370, 132, 3))
    for g in range(370):
        cols = [mg.basis[g][:, 0], odd[g] if np.abs(odd[g]).max() > 0 else np.linspace(0, 1, 132), np.ones(132)]
        Q = []
        for v in cols:
            v = v.astype(float).copy()
            for q in Q:
                v -= q * (w @ (q * v))
            for q in Q:
                v -= q * (w @ (q * v))
            Q.append(v / np.sqrt(w @ v**2))
        B[g] = np.stack(Q, 1)
    np.save(npy, B)
    with open(txt, "w") as f:
        f.write("370 132 3\n"); np.savetxt(f, B.transpose(0, 2, 1).ravel(), fmt="%.9e")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=m.OUT)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--reference", type=Path, default=m.OUT)
    a = ap.parse_args()
    out = a.out.resolve(); out.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    p = {n: out / n for n in NAMES}
    if not p[NAMES[0]].exists():
        print("step 1: first-order odd shapes (zone 2, group-coupled)", flush=True); odd_shapes(p[NAMES[0]])
    if not (p[NAMES[1]].exists() and p[NAMES[2]].exists()):
        print("step 2: rank-3 basis", flush=True); basis(p[NAMES[0]], p[NAMES[1]], p[NAMES[2]])
    if not p[NAMES[3]].exists():
        print("step 3: projected radial action", flush=True)
        subprocess.run([py, str(HERE / "d4a_projected_action.py"), "--basis", str(p[NAMES[1]]), "--out", str(p[NAMES[3]])], check=True)
    if not p[NAMES[4]].exists():
        print("step 4: group-coupled wall factor on the rank-3 projection (~20 min)", flush=True)
        subprocess.run([py, str(HERE / "d4a_wall_chain_factor_coupled.py"), "--basis", str(p[NAMES[1]]),
                        "--tag", "_rank3_b1_odd_const", "--out-dir", str(out)], check=True, cwd=HERE)
    if not p[NAMES[5]].exists():
        C = np.load(p[NAMES[4]])
        m.write_factor(np.repeat(np.where(np.isnan(C), 1.0, C)[:, :, None], 4, axis=2), MU_ASC, p[NAMES[5]])
    if a.verify:
        bad = [n for n in NAMES if not filecmp.cmp(p[n], a.reference / n, shallow=False)]
        print("verify:", "all byte-identical" if not bad else f"DIFFER: {bad}", flush=True)
        if bad:
            sys.exit(1)


if __name__ == "__main__":
    main()
