"""A1-B2-A3: axial net current, axial fission profile and radial flux shape, deterministic vs CE.

Deterministic (converged native white-trace TC solution, 48 cells x 8 radial regions):
the net axial current at every cell boundary follows from the per-cell neutron balance,
  J(z_{i+1}) - J(z_i) = sum_g [chi-weighted fission/k - absorption] in cell i,
with absorption_g = NTOT0_g - SIGS00_g (removal minus scattering production, so (n,xn)
multiplicity is included), and J(75 cm) = 0 by the A-B-A symmetry (checked against
the integral from z = 0).  All quantities are normalised by the total nu-fission rate.

CE: the production statepoint (12 layers, surface currents at the 13 layer planes,
8 regions x 12 layers flux / nu-fission) and, if present, the finer interface run
(48 cells, 8 radial bins x broad groups) written by a1b2a3_interface_ce.py.

  python3 interface_compare.py   -> validation/artifacts/a1b2a3-interface-20261126/compare.json
"""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path += [str(ROOT / "validation/d4_reference"), str(ROOT / "validation/axial_material")]
from d4a_3d_reference_xs import directories, vector  # noqa: E402
from qualified_snapshot_ingestion import list_handles  # noqa: E402
from snapshot_control_preflight import _open_xsm  # noqa: E402

ART = ROOT / "validation/artifacts"
DET = ART / "a1b2a3-native-whitetrace-20261126/warm60_TC"
CE = ART / "a1b2a3-ce-reference-20261126/production/statepoint.300.h5"
OUT = ART / "a1b2a3-interface-20261126"
BROAD = [2.0e7, 1.0e6, 1.0e5, 1.0e3, 1.0e-5]      # eV, descending: >1 MeV, 0.1-1 MeV, 1-100 keV, <1 keV
NZ, NR = 48, 8


def deterministic(DET=DET):
    with _open_xsm(DET / "axial_track.xsm") as t:
        mat = vector(t, t.root, "MATCOD", 1) - 1
        vol = vector(t, t.root, "VOLUME").astype(float)
        key = vector(t, t.root, "KEYFLX", 1) - 1
    with _open_xsm(DET / "axial_macro.xsm") as m:
        nmix = vector(m, m.root, "STATE-VECTOR", 1)[1]
        energy = vector(m, m.root, "ENERGY").astype(float)
        nus, chi, ab = [], [], []
        for g in directories(m, m.root, "GROUP", 370):
            nus.append(vector(m, g, "NUSIGF").reshape(-1, nmix).astype(float))
            chi.append(vector(m, g, "CHI").reshape(-1, nmix).astype(float))
            ab.append(vector(m, g, "NTOT0").astype(float) - vector(m, g, "SIGS00").astype(float))
    nus, chi, ab = np.array(nus), np.array(chi), np.array(ab)          # (g, nfam, mix), (g, mix)
    with _open_xsm(DET / "ax_current.xsm") as x:
        k = float(np.frombuffer(x.read(*x.root["SPOT-KEFF64"][:1], 2), "<f8")[0])
        phi = np.array([np.frombuffer(x.read(a, w), "<f8")[key] for a, w, _ in list_handles(x, x.root, "FLUX64", 370)])
    rate = phi * vol                                                  # (g, cell*region)
    fis_fam = np.einsum("gfr,gr->fr", nus[:, :, mat], rate)          # nu-fission per family and region-cell
    prod = np.einsum("gfr,fr->r", chi[:, :, mat], fis_fam) / k        # neutrons born per region-cell
    absr = (ab[:, mat] * rate).sum(0)
    nuf = fis_fam.sum(0)
    total = nuf.sum()
    cell = lambda v: v.reshape(NR, NZ).sum(0)                         # MATCOD/VOLUME order: region-major (8 x 48)
    net = cell(prod - absr) / total                                   # net outflow per cell / total nu-fission
    j_from_bottom = np.concatenate([[0.0], np.cumsum(net)])          # J(z) - J(0)
    j0 = -j_from_bottom[NZ // 2]                                      # symmetry: J(75) = 0
    current = j0 + j_from_bottom
    # radial shape in broad groups per cell, normalised to the cell's region-volume-weighted mean
    bounds = energy[:371] if len(energy) >= 371 else energy
    shape = {}
    for b in range(4):
        sel = (bounds[1:] < BROAD[b]) & (bounds[1:] >= BROAD[b + 1]) if b < 3 else (bounds[1:] < BROAD[b])
        f = phi[sel].sum(0).reshape(NR, NZ).T
        v = vol.reshape(NR, NZ).T
        shape[b] = (f / ((f * v).sum(1, keepdims=True) / v.sum(1, keepdims=True))).tolist()
    return dict(k=k, total_nufission=total, cell_nufission_share=(100 * cell(nuf) / total).tolist(),
                current_per_nufission=current.tolist(), end_leak_check=dict(
                    J0_from_symmetry=j0, J150_from_symmetry=float(current[-1]),
                    total_net_out=float(net.sum()), J150_minus_J0=float(current[-1] - current[0])),
                radial_shape_broad=shape, z_edges=np.linspace(0, 150, NZ + 1).tolist())


def ce_production():
    import openmc
    sp = openmc.StatePoint(CE)
    lay = sp.get_tally(name="layer_rates")
    nu = lay.get_values(scores=["nu-fission"]).ravel()
    cur = sp.get_tally(name="axial_plane_net_current")
    reg = sp.get_tally(name="region_layer_rates")
    fl = reg.get_values(scores=["flux"]).ravel().reshape(12, NR)
    return dict(k=float(sp.keff.nominal_value), total_nufission=float(nu.sum()),
                layer_nufission_share=(100 * nu / nu.sum()).tolist(),
                current_per_nufission=(cur.mean.ravel() / nu.sum()).tolist(),
                current_sd=(cur.std_dev.ravel() / nu.sum()).tolist(),
                region_layer_flux_total=fl.tolist(), z_planes=np.arange(0, 150.1, 12.5).tolist())


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--det", type=Path, default=DET, help="converged deterministic run directory")
    ap.add_argument("--name", default="compare", help="output json stem")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    d, c = deterministic(a.det.resolve()), ce_production()
    d["source"] = str(a.det)
    jd = np.array(d["current_per_nufission"])[::4]                    # at the 13 layer planes
    jc = np.array(c["current_per_nufission"])
    sd = np.array(c["current_sd"])
    d12 = np.array(d["cell_nufission_share"]).reshape(12, 4).sum(1)
    res = dict(det=d, ce=c, summary=dict(
        planes_cm=c["z_planes"], det_current=jd.tolist(), ce_current=jc.tolist(), ce_sd=sd.tolist(),
        det_over_ce=(jd / np.where(np.abs(jc) > 1e-4, jc, np.nan)).tolist(),
        layer_share_det=d12.tolist(), layer_share_ce=c["layer_nufission_share"],
        layer_share_det_minus_ce=(d12 - np.array(c["layer_nufission_share"])).tolist()))
    (OUT / f"{a.name}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["summary"], indent=1))
    print(json.dumps(d["end_leak_check"], indent=1), d["k"])


if __name__ == "__main__":
    main()
