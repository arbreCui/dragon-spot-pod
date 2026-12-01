"""D4-A POD basis diagnostic (2026-12-01): what the rank-2 basis spans and what it misses in the full-rank field.

1. Per group, the SPOT basis (SPOT-X-BASIS, 2 modes) against the three zone radial snapshots (white radial responses
   of CLOSED/20, one per 50 cm temperature zone): volume-weighted singular values of the snapshot matrix, and the
   share of each snapshot outside span(basis).
2. Against the converged full-rank 96-layer eigen field (scalar flux = moment 0, axial current = moment 1, per layer):
   relative volume-weighted projection residual onto
     rank 2 (SPOT basis), rank 3 (all three snapshots), and rank 3 = SPOT basis + the group's first-order odd-flux
     shape (region-wise psi1 of the coupled first-order wall problem, d4a_wall_coupled.true_coupled, zone 2),
   by 12.5 cm segment and broad energy range, weighted by production (moment 0) or by |current| (moment 1).
  python3 d4a_pod_basis_diagnostic.py --state NPZ --out JSON
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_multigroup_directional import Multigroup  # noqa: E402
from d4a_white_radial_response import NG, NR, read_white_response  # noqa: E402

RANGES = [(0, 50), (50, 100), (100, 150), (150, 200), (200, 290), (290, 370)]


def orth(B, w):
    """W-orthonormal basis of span(B) (columns), dropping directions below 1e-10 relative."""
    sw = np.sqrt(w)[:, None]
    u, s, _ = np.linalg.svd(sw * B, full_matrices=False)
    keep = s > 1e-10 * s[0]
    return u[:, keep] / sw, s


def residual(Q, w, f):
    """Relative W-norm residual of f (R, ...) after W-orthogonal projection onto span(Q)."""
    c = Q.T @ (w[:, None] * f.reshape(len(w), -1))
    r = f.reshape(len(w), -1) - Q @ c
    return np.sqrt((w[:, None] * r**2).sum(0)) / np.maximum(np.sqrt((w[:, None] * f.reshape(len(w), -1)**2).sum(0)), 1e-300)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", required=True)
    ap.add_argument("--odd-shapes", default=None, help="npy (G, R) first-order odd-flux radial shapes; computed if absent")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    mg = Multigroup(load_all_tracks=False)
    w = mg.base.area / mg.base.area.sum()
    snaps = np.stack([np.stack([read_white_response(z + 1, g + 1).saved_flux for z in range(3)], axis=1) for g in range(NG)])  # (G, R, 3)
    if a.odd_shapes and Path(a.odd_shapes).exists():
        odd = np.load(a.odd_shapes)
    else:
        import d4a_wall_coupled as wc
        layer = 4 * 1 + 1
        mats = mg.materials[:, layer]
        sig_tr = np.stack([read_white_response(2, g + 1).total_xs for g in range(NG)])
        src = np.stack([read_white_response(2, g + 1).saved_source for g in range(NG)])
        sig = mg.total[mats].T
        q = src + (sig - sig_tr) * snaps[:, :, 1]
        s1 = mg.scatter[mats, :, :, 1]
        wpos = mg.base.angle_weight[mg.base.mu > 0]
        _, _, X, mu = wc.true_coupled(sig, q, s1, wpos, log=lambda m: print(m, flush=True))
        odd = np.einsum("p,gpr->gr", wpos * mu, X)                      # current-weighted psi1 radial shape
        if a.odd_shapes:
            np.save(a.odd_shapes, odd)
    with np.load(a.state) as z:
        mom = z["moments"]                                               # (G, 3, R, nz)
    nz = mom.shape[-1]; seg = np.arange(nz) * 12 // nz
    out = dict(state=a.state, groups={}, by_segment={}, by_range={})
    sv = np.zeros((NG, 3)); outside = np.zeros((NG, 3))
    res = {name: np.zeros((NG, 2, nz)) for name in ("rank2", "rank3_snap", "rank3_odd")}
    for g in range(NG):
        B2, _ = orth(mg.basis[g], w)
        _, s = orth(snaps[g], w); sv[g, :len(s)] = s / s[0]
        outside[g] = residual(B2, w, snaps[g])
        Q3s, _ = orth(snaps[g], w)
        Q3o, _ = orth(np.column_stack([mg.basis[g], odd[g]]), w)
        for name, Q in (("rank2", B2), ("rank3_snap", Q3s), ("rank3_odd", Q3o)):
            for l in (0, 1):
                res[name][g, l] = residual(Q, w, mom[g, l])
    rep = nz // mg.materials.shape[1]                                                                                # 12 material layers -> nz sub-layers
    nusig = mg.fission.sum(axis=2)[np.repeat(mg.materials, rep, axis=1)]                                             # (R, nz, G) nu-fission by incident group
    vol = np.repeat(mg.volume, rep, axis=1) / rep
    prod = np.stack([(nusig[..., g] * mom[g, 0] * vol).sum(0) for g in range(NG)])                                     # (G, nz)
    cur = np.abs(mom[:, 1] * mg.base.area[None, :, None]).sum(1)                                                      # (G, nz)
    for name, r in res.items():
        out["by_segment"][name] = dict(
            flux_prod_weighted=[float((r[:, 0][:, seg == s] * prod[:, seg == s]).sum() / prod[:, seg == s].sum()) for s in range(12)],
            current_weighted=[float((r[:, 1][:, seg == s] * cur[:, seg == s]).sum() / cur[:, seg == s].sum()) for s in range(12)])
        out["by_range"][name] = dict(
            flux_prod_weighted=[float((r[a_:b_, 0] * prod[a_:b_]).sum() / max(prod[a_:b_].sum(), 1e-300)) for a_, b_ in RANGES],
            current_weighted=[float((r[a_:b_, 1] * cur[a_:b_]).sum() / max(cur[a_:b_].sum(), 1e-300)) for a_, b_ in RANGES])
    out["ranges"] = RANGES
    out["snapshot_singular_values_rel_median"] = np.median(sv, axis=0).tolist()
    out["snapshot_third_sv_rel_quantiles"] = np.quantile(sv[:, 2], [0.1, 0.5, 0.9]).tolist()
    out["snapshot_outside_rank2_median_by_zone"] = np.median(outside, axis=0).tolist()
    out["snapshot_outside_rank2_max_by_zone"] = outside.max(axis=0).tolist()
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("groups",)}, indent=1))


if __name__ == "__main__":
    main()
