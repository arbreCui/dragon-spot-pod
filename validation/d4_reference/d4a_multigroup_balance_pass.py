"""Standalone balance pass of a saved D4-A directional eigen state (2026-12-01).

Same per-group sweep, leakage/absorption tally and audit as d4a_multigroup_mesh.final_pass, but run in a fresh
process from a saved moment field and without keeping the 370 cell fields (memory: the in-process final pass
after a full-rank 96-layer eigen solve exceeded the 3.38 GB cap).  Also reports bottom/top leakage and the
next-generation production per 12.5 cm segment.
  python3 d4a_multigroup_balance_pass.py --state NPZ --k K --parts 8 --rank full --wall-factor NPY --out JSON
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_multigroup_mesh import FineMultigroup  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", required=True)
    ap.add_argument("--k", type=float, default=None, help="eigenvalue for the fission source (default: the state's k)")
    ap.add_argument("--parts", type=int, default=8)
    ap.add_argument("--rank", choices=["full", "rank2"], default="full")
    ap.add_argument("--wall-factor", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--basis-npy", default=None, help="replacement Galerkin basis (G, R, m) for --rank rank2")
    ap.add_argument("--test-basis-npy", default=None, help="Petrov-Galerkin test basis (G, R, m) for --rank rank2")
    a = ap.parse_args()
    from d4a_group1_directional_axial import audit_directional, solve_directional
    t0 = time.time()
    mg = FineMultigroup(a.parts, a.wall_factor, lazy_tracks=True, basis=a.basis_npy)
    if a.test_basis_npy:
        import d4a_group1_directional_axial as ax
        tb = np.load(a.test_basis_npy).astype(float)
        for g in range(370):
            ax.TEST_BASES[np.ascontiguousarray(mg.basis[g], dtype=float).tobytes()] = tb[g]
    with np.load(a.state) as z:
        moments = z["moments"].copy()
        k = float(z["k"]) if a.k is None else a.k
    prod_layer = (mg.volume * mg.production(moments)).sum(axis=0)
    production = float(prod_layer.sum())
    checks = dict(layer_balance=0.0, projected_residual=0.0, negative_cell_angles=0, negative_interior_face_angles=0,
                  nonpositive_scalar_cells=0, negative_outgoing=0, failed_groups=[])
    leak_b = leak_t = absorption = 0.0
    nz = moments.shape[-1]; nseg = 12
    zone_of = np.asarray(mg.base.zones)[np.arange(nz) * len(mg.base.zones) // nz] if len(mg.base.zones) != nz else np.asarray(mg.base.zones)
    gl_b = np.zeros(370); gl_t = np.zeros(370); g_abs_seg = np.zeros((370, nseg)); g_abs_zone = np.zeros((370, 3))
    g_prod_seg = np.zeros((370, nseg)); g_flux_seg = np.zeros((370, nseg))
    for g in range(370):
        data = mg.load_group(g, moments, moments, k)
        action = mg.action(g)
        basis = data.basis if a.rank == "rank2" else None
        faces, cells = solve_directional(data, action, basis)
        current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
        lb, lt = float(-data.area @ current[0]), float(data.area @ current[-1])
        leak_b += lb; leak_t += lt; gl_b[g], gl_t[g] = lb, lt
        out_total = mg.scatter[mg.materials, g, :, 0].sum(axis=-1)
        phi = np.einsum("a,zar->rz", data.angle_weight, cells)
        ab = mg.volume * (mg.total[mg.materials, g] - out_total) * phi           # (r, z)
        absorption += float(np.sum(ab))
        g_abs_seg[g] = ab.sum(axis=0).reshape(nseg, -1).sum(axis=1)
        g_flux_seg[g] = (mg.volume * phi).sum(axis=0).reshape(nseg, -1).sum(axis=1)
        nuf = mg.fission[mg.materials, g, :].sum(axis=-1)                         # nu-fission of incident group g, (r, z)
        g_prod_seg[g] = (mg.volume * nuf * phi).sum(axis=0).reshape(nseg, -1).sum(axis=1)
        for zz in range(3):
            g_abs_zone[g, zz] = ab[:, zone_of == zz].sum()
        try:
            r = audit_directional(data, action, faces, cells, basis)
        except ValueError as exc:
            checks["failed_groups"].append([g + 1, str(exc)])
            continue
        checks["layer_balance"] = max(checks["layer_balance"], max(abs(v) for v in r["layer_balance_over_external"]))
        checks["projected_residual"] = max(checks["projected_residual"], r["projected_angular_max_residual_over_peak_scale"])
        for key in ("negative_cell_angles", "negative_interior_face_angles", "nonpositive_scalar_cells"):
            checks[key] += r[key]
        checks["negative_outgoing"] += sum(e["negative_outgoing_count"] for e in r["ends"])
        del faces, cells, action, data
    leak = leak_b + leak_t; losses = leak + absorption
    seg = prod_layer.reshape(12, -1).sum(axis=1)
    res = dict(state=a.state, k=k, rank=a.rank, layers=int(moments.shape[-1]), wall_factor=a.wall_factor,
               leakage_percent_of_losses=100 * leak / losses, leak_bottom_percent=100 * leak_b / losses,
               leak_top_percent=100 * leak_t / losses, leakage_over_production=leak / production,
               absorption_over_production=absorption / production, k_balance=production / losses,
               segment_production_share=(seg / seg.sum()).tolist(), checks=checks, seconds=time.time() - t0)
    Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    np.savez(Path(a.out).with_suffix(".npz"), leak_bottom=gl_b, leak_top=gl_t, absorption_seg=g_abs_seg, absorption_zone=g_abs_zone,
             production_seg=g_prod_seg, flux_seg=g_flux_seg, production=production, losses=losses, k=k)
    print(json.dumps({x: v for x, v in res.items() if not isinstance(v, (list, dict))}, indent=1))


if __name__ == "__main__":
    main()
