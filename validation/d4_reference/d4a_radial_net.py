"""Net radial exchange of a SPOT axial solution: sum over regions and layers of V_i c_{g,i,zone} phi_{g,i,layer},
with c = RADIAL-OP64 of the system actually used and phi the saved region scalar flux (SPOT reconstruction).
White sides make the true net exchange zero; the result is the non-conservation of the local closure.

  python3 d4a_radial_net.py RUN_DIR  [expects track.xsm, system.xsm, axial.xsm, macro.xsm from d4a_map20_axial_mesh_probe]
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path += [str(ROOT / "validation/axial_material"), str(ROOT / "validation/d4_reference")]
from d4a_3d_reference_xs import directories, vector  # noqa: E402
from qualified_snapshot_ingestion import list_handles  # noqa: E402
from snapshot_control_preflight import _open_xsm  # noqa: E402

NG = 370


def main(run, lambda_out=None):
    run = Path(run)
    with _open_xsm(run / "track.xsm") as t:
        key = vector(t, t.root, "KEYFLX", 1) - 1
        vol = vector(t, t.root, "VOLUME").astype(float)
        mat1d = vector(t, t.root, "MAT1D", 1) - 1
        mat = vector(t, t.root, "MATCOD", 1)
    nz = len(mat1d)
    nr = len(vol) // nz
    with _open_xsm(run / "system.xsm") as s:
        groups = directories(s, s.root, "GROUP", NG)
        def f8(d, k):
            off, n, typ = d[k]
            if typ != 4:
                raise ValueError(k)
            return np.frombuffer(s.read(off, 2 * n), "<f8")
        radial = np.array([f8(g, "RADIAL-OP64").reshape(-1, nr) for g in groups])   # (g, zone, region)
        rank = vector(s, s.root, "POD-RANK-G", 1)
    with _open_xsm(run / "axial.xsm") as x:
        phi = np.array([np.frombuffer(x.read(a, w), "<f8")[key] for a, w, _ in list_handles(x, x.root, "FLUX64", NG)])
    with _open_xsm(run / "macro.xsm") as m:
        nmix = vector(m, m.root, "STATE-VECTOR", 1)[1]
        nus = np.array([vector(m, g, "NUSIGF").reshape(-1, nmix).sum(0) for g in directories(m, m.root, "GROUP", NG)])
    # layout: try region-major (region, layer) and layer-major (layer, region); pick the one whose MATCOD is
    # constant per region across layers within a zone
    v_rl = vol.reshape(nr, nz)
    v_lr = vol.reshape(nz, nr).T
    m_rl, m_lr = mat.reshape(nr, nz), mat.reshape(nz, nr).T
    region_major = np.all(v_rl == v_rl[:, :1]) and not np.all(v_lr == v_lr[:, :1])
    if region_major:
        V, P, M = v_rl, phi.reshape(NG, nr, nz), m_rl
    else:
        V, P, M = v_lr, phi.reshape(NG, nz, nr).transpose(0, 2, 1), m_lr
    c = radial[:, mat1d, :].transpose(0, 2, 1)            # (g, region, layer)
    mask = (M > 0)
    net = np.einsum("gil,il,gil->gl", c, V * mask, P)
    prod = float(np.einsum("gil,il,gil->", nus[:, np.maximum(M - 1, 0)], V * mask, P))
    res = dict(run=str(run), nz=nz, nr=nr, layout="region-major" if region_major else "layer-major",
               rank_min=int(rank.min()), rank_max=int(rank.max()),
               net_over_production=float(net.sum() / prod),
               net_by_zone_over_production=[float(net[:, mat1d == z].sum() / prod) for z in range(3)],
               net_band_1_100=float(net[:100].sum() / prod), first_order_pcm=float(-1e5 * net.sum() / prod))
    (run / "radial_net.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res))
    if lambda_out:
        # per-group, per-zone uniform coefficient shift that zeroes this field's net exchange
        lam = np.zeros((NG, 3))
        for z in range(3):
            sel = mat1d == z
            num = np.einsum("gil,il,gil->g", c[:, :, sel], (V * mask)[:, sel], P[:, :, sel])
            den = np.einsum("il,gil->g", (V * mask)[:, sel], P[:, :, sel])
            lam[:, z] = np.where(den > 0, num / np.where(den > 0, den, 1.0), 0.0)
        Path(lambda_out).write_text("\n".join(" ".join(f"{v:.17e}" for v in row) for row in lam) + "\n")
        print("lambda file", lambda_out, "max |lambda|", float(np.abs(lam).max()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
