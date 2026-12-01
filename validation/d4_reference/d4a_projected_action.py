"""Project the conservative closed-white directional radial action of the D4-A reference onto the SPOT
rank-2 basis, for use in the SPOT axial kernel instead of the local radial coefficients.

For each group g and temperature zone z the reference builds (close_white on the 370-group track cache)
an (8 x 132) x (8 x 132) matrix A mapping region angular fluxes per axial ordinate to the net internal
radial outflow per unit area (white walls closed; the separate wall-P1 term is NOT included and stays in
the SPOT kernel).  Its Galerkin projection with the SPOT basis b (CLOSED/20 SPOT-X-BASIS) and the SPOT
radial weights w = area/sum(area) is
    P[(n,a),(m,b)] = sum_{i,j} w_i b_{i,a} A[(n,i),(m,j)] b_{j,b}.
Conservation check: sum_i w_i A[(n,i),(m,j)] summed over n (with the ordinate weights) vanishes.

Output (Fortran-readable text, one value per line, in the order A(n,a,m,b,zone,group) with n fastest):
  validation/artifacts/d4a-radial-closure-20261128/projected_action.txt (+ .json summary)
  python3 d4a_projected_action.py [--work CLOSED_MAP_DIR] [--out FILE] [--groups 1-370]
"""
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_map9_leakage import ART, NG  # noqa: E402
from d4a_multigroup_directional import Multigroup  # noqa: E402

OUT = ART / "d4a-radial-closure-20261128"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--groups", default=f"1-{NG}")
    ap.add_argument("--work", type=Path, default=None,
                    help="CLOSED map directory whose geometry and rank-2 basis are used (default: the wall-P1 map20)")
    ap.add_argument("--out", type=Path, default=OUT / "projected_action.txt")
    ap.add_argument("--basis", type=Path, default=None, help="2026-12-01: replacement basis npy (G, R, m); default the SPOT rank-2 basis")
    a = ap.parse_args()
    g0, g1 = (int(x) for x in a.groups.split("-"))
    mg = Multigroup(load_all_tracks=False) if a.work is None else Multigroup(work=a.work.resolve(), load_all_tracks=False)
    base = mg.base
    na, nr = len(base.mu), len(base.area)
    w = base.area / base.area.sum()
    nzone = len(np.unique(base.zones))
    if a.basis is not None:
        mg.basis = np.load(a.basis).astype(float)
    nm = mg.basis.shape[2]
    P = np.zeros((NG, nzone, nm, na, nm, na))         # (g, z, b, m, a, n) -> C-order flatten gives n fastest
    cons = []
    t0 = time.time()
    for g in range(g0 - 1, g1):
        A = mg.action(g)                                 # (zone, na*nr, na*nr)
        b = mg.basis[g]                                  # (nr, nm)
        trial = np.kron(np.eye(na), b)                   # (na*nr, na*nm)
        test = np.kron(np.eye(na), b.T * w)              # (na*2, na*nr)
        for z in range(nzone):
            M = test @ A[z] @ trial                      # rows (n, a) = n*nm+a ; cols (m, b)
            P[g, z] = M.reshape(na, nm, na, nm).transpose(3, 2, 1, 0)
            # conservation: P0-weighted column sums of the physical action
            col = np.einsum("n,i,nimj->mj", base.dn[0], w, A[z].reshape(na, nr, na, nr))
            cons.append(float(np.abs(col).max() / max(np.abs(A[z]).max(), 1e-300)))
        if (g + 1) % 37 == 0:
            print(f"group {g+1} done, {time.time()-t0:.0f} s", flush=True)
    path = a.out
    np.savetxt(path, P.ravel(), fmt="%.17e")
    summary = dict(groups=[g0, g1], na=na, nr=nr, zones=nzone, rank=nm, basis=str(a.basis) if a.basis else "SPOT-X-BASIS", mu=base.mu.tolist(), dn0=base.dn[0].tolist(),
                   conservation_max_relative=max(cons) if cons else None, seconds=time.time() - t0,
                   layout="A(n,a,m,b,zone,group), n fastest; rows (n,a) test, columns (m,b) trial")
    summary["work"] = str(a.work) if a.work else "d4a-wall-p1-20261121/map20"
    path.with_suffix(".json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary)[:1000])


if __name__ == "__main__":
    main()
