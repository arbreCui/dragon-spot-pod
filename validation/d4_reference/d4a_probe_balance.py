"""Particle balance and axial profile of frozen-radial D4-A probe solutions vs the 3-D multigroup reference (2026-11-29).

For a probe directory (track.xsm, axial.xsm from d4a_map20_axial_mesh_probe.py, any NZ): per group and total
production (nu-fission), absorption, bottom/top leakage, the net radial exchange, and per-layer production.
Leakage is reported as a share of losses (absorption + end leakage), the 3-D reference convention.
The 3-D reference per-layer production comes from its terminal fission source (reference_source.npz,
96 layers x 200 cells x 370 groups; one-group sums only).
  python3 d4a_probe_balance.py PROBE_DIR [PROBE_DIR ...]
"""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_3d_reference_xs import original_xs  # noqa: E402
from d4a_map9_leakage import ART, NG, NR, _open_xsm, list_handles, read_array  # noqa: E402

NMOM = 3
REF3D = ART / "d4a-independent-3d-20261121"


def probe_balance(work):
    work = Path(work)
    with _open_xsm(work / "track.xsm") as x:
        state = read_array(x, x.root, "STATE-VECTOR", 40, 1)
        nz = int(state[6])
        keyflat = read_array(x, x.root, "KEYFLX$ANIS", NMOM * NR * nz, 1) - 1
        vol = read_array(x, x.root, "VOLUME", NR * nz, 2).astype(float)
        mat = read_array(x, x.root, "MATCOD", NR * nz, 1) - 1
        area = read_array(x, x.root, "AREA2D", NR, 2).astype(float)
        count = int(state[1])
    total, scatter, fission, _ = original_xs()
    # same C-order layout as d4a_multigroup_directional (moment, region, layer)
    key = keyflat.reshape(NMOM, NR, nz)
    vol = vol.reshape(NR, nz)
    mat = mat.reshape(NR, nz)
    rows = []
    prod_layer = np.zeros(nz)
    with _open_xsm(work / "axial.xsm") as x:
        for g, (addr, words, kind) in enumerate(list_handles(x, x.root, "FLUX64", NG)):
            f = np.frombuffer(x.read(addr, words), "<f8")
            phi = f[key[0]]
            cur = f[NMOM * NR * nz:NMOM * NR * nz + NR * (nz + 1)].reshape(NR, nz + 1)
            nuf = fission[mat, g, :].sum(axis=-1)
            absr = total[mat, g] - scatter[mat, g, :, 0].sum(axis=-1)
            pl = (vol * nuf * phi).sum(axis=0)
            prod_layer += pl
            rows.append(dict(production=float(pl.sum()), absorption=float((vol * absr * phi).sum()),
                             leak_bottom=float(-area @ cur[:, 0]), leak_top=float(area @ cur[:, -1])))
    tot = {k: sum(r[k] for r in rows) for k in rows[0]}
    loss = tot["absorption"] + tot["leak_bottom"] + tot["leak_top"]
    k_balance = tot["production"] / loss
    return dict(work=str(work), nz=nz, leakage_percent_of_losses=100 * (tot["leak_bottom"] + tot["leak_top"]) / loss,
                bottom_percent=100 * tot["leak_bottom"] / loss, top_percent=100 * tot["leak_top"] / loss,
                k_from_balance=k_balance,
                production_layer_share=(prod_layer / prod_layer.sum()).tolist(),
                group_leak_share_percent=[100 * (r["leak_bottom"] + r["leak_top"]) / loss for r in rows])


def reference_profile():
    d = np.load(REF3D / "reference_source.npz")["source_2"]
    s = d.sum(axis=1)
    a, b = s.reshape(96, 200).sum(axis=1), s.reshape(200, 96).sum(axis=0)
    return a / a.sum(), b / b.sum()


if __name__ == "__main__":
    out = {}
    ref_a, ref_b = reference_profile()
    for w in sys.argv[1:]:
        r = probe_balance(w)
        out[Path(w).name] = r
        print(Path(w).name, f"nz={r['nz']} leak%={r['leakage_percent_of_losses']:.4f} (b {r['bottom_percent']:.4f}, t {r['top_percent']:.4f}) k_bal={r['k_from_balance']:.7f}")
    out["ref3d_profile_layer_major"] = ref_a.tolist()
    out["ref3d_profile_cell_major"] = ref_b.tolist()
    dst = ART / "d4a-wall-gradient-20261128" / "probe_balance.json"
    dst.write_text(json.dumps(out, indent=1) + "\n")
    print("ref profile end layers (layer-major)", ref_a[:3], ref_a[-3:], " (cell-major)", ref_b[:3], ref_b[-3:])
