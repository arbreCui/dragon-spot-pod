#!/usr/bin/env python3
"""IRENA internal fuel assembly with its real axial layout: continuous-energy OpenMC reference (2026-12-02).

Same 217-pin assembly, materials and conventions as the D4-A CE reference (build_d4a_ce_reference.py, whose
material and lattice functions are reused unchanged), white radial boundary, vacuum ends.  Axial layout from
IGE-407 Fig. 3 / Fig. 50 (internal core, 90-245 cm), shifted to z = 0:

  zone  z (cm)       material  IGE-407 name
  LF    0 - 30       fertile   CAI (lower fertile, UO2)
  FI    30 - 55      fissile   fissile inf. (MOX)
  IFP   55 - 75      fertile   fertile interne (inner fertile plate, UO2)
  FS    75 - 110     fissile   fissile sup. (MOX)
  PL    110 - 155    plenum    plenum (sodium, EM10 wrapper only: Na 90.24 / EM10 9.76 vol%);
                               the 5 cm upper-plug/VES steel section is merged into the plenum

One temperature set everywhere: fuel 750 C, clad 620 C, sodium/EM10 475 C (D4-A plane 2).  Fertile UO2 follows
rnr_cc.c2m exactly (O/M 2.0, rho0 10.95 x 0.955, same dilation coefficient as the fuel, N_U5 = p_U5 N).

Tallies: nu-fission of every fuel cell on a 1.25 cm axial mesh (124 layers), so zone shares, the axial
profile and the radial (pin) shape near every interface are available; flux in 6 coarse energy groups on the
same axial mesh.

  python3 irena_axial_ce.py OUTDIR --particles N --inactive I --batches B [--threads T] [--no-run]
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys
import time

import numpy as np
import openmc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "d4_reference"))
import build_d4a_ce_reference as d4  # noqa: E402

ZONES = (("LF", 0.0, 30.0, "fertile"), ("FI", 30.0, 55.0, "fissile"), ("IFP", 55.0, 75.0, "fertile"),
         ("FS", 75.0, 110.0, "fissile"), ("PL", 110.0, 155.0, "plenum"))
HEIGHT = ZONES[-1][2]
DZ = 1.25
NLAYER = int(round(HEIGHT / DZ))
FUEL_C = 750.0
COARSE_EV = (1e-5, 1.0e3, 1.0e4, 1.0e5, 5.0e5, 1.0e6, 2.0e7)
LIBRARY = Path(os.environ.get("OPENMC_CROSS_SECTIONS",
                              HERE.parents[2].parent / "openmc-workspace/data/endfb-viii.1-hdf5/cross_sections.xml"))


def fertile_numbers(base):
    """rnr_cc.c2m fertile fuel (N_U5_f, N_U8_f, N_O_f) at the common fuel temperature."""
    a_comb = base._interp(FUEL_C, base._TABLE_comb)
    coeff_1 = 1.0 + a_comb * (FUEL_C - 20.0)
    rho = 10.95 * 0.955 / coeff_1 ** 3
    m_fert = base.M_U_HM + 2.0 * 15.9949
    n = rho * base.A_AVOGADRO / m_fert
    return dict(N_U5_f=base.p_U5 * n, N_U8_f=base.p_U8 * n, N_O_f=2.0 * n, rho_fertile=rho)


def build(base, execution):
    mats_all, cells_fuel, pins = [], [], []
    root = []
    wrap_in = openmc.model.HexagonalPrism(edge_length=d4.WRAPPER_INNER_SIDE_CM, orientation="y")
    wrap_out = openmc.model.HexagonalPrism(edge_length=d4.WRAPPER_OUTER_SIDE_CM, orientation="y")
    outer = openmc.model.HexagonalPrism(edge_length=d4.ASSEMBLY_OUTER_SIDE_CM, orientation="y", boundary_type="white")
    edges = [ZONES[0][1]] + [z[2] for z in ZONES]
    planes = [openmc.ZPlane(z0=v, boundary_type="vacuum" if i in (0, len(edges) - 1) else "transmission")
              for i, v in enumerate(edges)]
    fert = fertile_numbers(base)
    anchors = {}
    for i, (name, z0, z1, kind) in enumerate(ZONES):
        floor = i + 1
        materials, mapping, anch = d4.make_floor_materials(base, floor, FUEL_C)
        for m in materials:
            m.name = m.name.replace(f"F{floor}_", f"{name}_")
        if kind == "fertile":
            fuel = openmc.Material(name=f"{name}_FUEL_UO2")
            for nuc, key in (("U235", "N_U5_f"), ("U238", "N_U8_f"), ("O16", "N_O_f")):
                fuel.add_nuclide(nuc, fert[key])
            fuel.set_density("sum")
            fuel.temperature = FUEL_C + 273.15
            materials = [fuel if m is mapping["fuel"] else m for m in materials]
            mapping["fuel"] = fuel
        anchors[name] = dict(kind=kind, **{k: v for k, v in anch.items()},
                             **({k: v for k, v in fert.items()} if kind == "fertile" else {}))
        axial = +planes[i] & -planes[i + 1]
        if kind == "plenum":
            materials = [mapping["em10"], mapping["coolant"]]
            inside = openmc.Cell(fill=mapping["coolant"], region=-wrap_in & axial, name=f"{name}_inside_Na")
        else:
            lattice, fcells, recs = d4.build_floor_lattice(mapping, floor, FUEL_C)
            for r in recs:
                r["zone"] = name
            cells_fuel.extend(fcells)
            pins.extend(recs)
            inside = openmc.Cell(fill=lattice, region=-wrap_in & axial, name=f"{name}_lattice")
        mats_all.extend(materials)
        root += [inside,
                 openmc.Cell(fill=mapping["em10"], region=+wrap_in & -wrap_out & axial, name=f"{name}_wrapper"),
                 openmc.Cell(fill=mapping["coolant"], region=+wrap_out & -outer & axial, name=f"{name}_outer_Na")]
    materials_xml = openmc.Materials(mats_all)
    materials_xml.cross_sections = str(LIBRARY)
    geometry = openmc.Geometry(root)

    s = openmc.Settings()
    s.run_mode = "eigenvalue"
    s.temperature = {"method": "interpolation"}
    s.particles, s.batches, s.inactive, s.seed = (execution[k] for k in ("particles", "batches", "inactive", "seed"))
    R = d4.ASSEMBLY_OUTER_SIDE_CM
    s.source = openmc.IndependentSource(space=openmc.stats.Box((-R, -R, 0.0), (R, R, HEIGHT)),
                                        constraints={"fissionable": True})
    ent = openmc.RegularMesh()
    ent.lower_left, ent.upper_right, ent.dimension = (-R, -R, 0.0), (R, R, HEIGHT), (4, 4, 31)
    s.entropy_mesh = ent

    zmesh = openmc.RegularMesh(name="axial")
    zmesh.lower_left, zmesh.upper_right, zmesh.dimension = (-2 * R, -2 * R, 0.0), (2 * R, 2 * R, HEIGHT), (1, 1, NLAYER)
    zf = openmc.MeshFilter(zmesh)
    t1 = openmc.Tally(name="pin_layer_nu_fission")
    t1.filters = [openmc.CellFilter(cells_fuel), zf]
    t1.scores = ["nu-fission", "fission"]
    t2 = openmc.Tally(name="layer_flux_6g")
    t2.filters = [zf, openmc.EnergyFilter(COARSE_EV)]
    t2.scores = ["flux", "nu-fission", "absorption"]
    t3 = openmc.Tally(name="end_leakage")
    t3.filters = [openmc.SurfaceFilter([planes[0], planes[-1]])]
    t3.scores = ["current"]
    model = openmc.Model(geometry, materials_xml, s, openmc.Tallies([t1, t2, t3]))
    contract = dict(schema="IRENA_AXIAL_CE_V1", zones=[list(z) for z in ZONES], dz_cm=DZ, layers=NLAYER,
                    temperatures_c=dict(fuel=FUEL_C, clad=d4.CLAD_TEMPERATURE_C, sodium=d4.SODIUM_TEMPERATURE_C),
                    radial_boundary="white", axial_ends="vacuum", coarse_group_edges_ev=list(COARSE_EV),
                    library=str(LIBRARY), execution=execution, anchors=anchors, fuel_cells=len(cells_fuel))
    return model, pins, contract


def extract(out, batches):
    with openmc.StatePoint(out / f"statepoint.{batches}.h5") as sp:
        k, ks = float(sp.keff.nominal_value), float(sp.keff.std_dev)
        t = sp.get_tally(name="pin_layer_nu_fission")
        nf = t.get_values(scores=["nu-fission"], value="mean").reshape(-1, NLAYER)
        nfs = t.get_values(scores=["nu-fission"], value="std_dev").reshape(-1, NLAYER)
        t2 = sp.get_tally(name="layer_flux_6g")
        flux = t2.get_values(scores=["flux"], value="mean").reshape(NLAYER, 6)
        leak = sp.get_tally(name="end_leakage").get_values(scores=["current"], value="mean").reshape(-1)
        entropy = [float(x) for x in sp.entropy]
    pins = json.loads((out / "pin_map.json").read_text())
    tot = nf.sum()
    layer = nf.sum(axis=0) / tot
    layer_sd = np.sqrt((nfs ** 2).sum(axis=0)) / tot
    zc = (np.arange(NLAYER) + 0.5) * DZ
    zone_share = {z[0]: float(layer[(zc > z[1]) & (zc < z[2])].sum()) for z in ZONES}
    ring = np.array([p["ring_from_center"] for p in pins])
    ring_layer = np.stack([nf[ring == r].mean(axis=0) for r in range(d4.PIN_RINGS + 1)])   # per-pin mean by ring
    res = dict(k=k, k_sd=ks, zone_nufission_share=zone_share,
               layer_nufission_share=layer.tolist(), layer_share_sd=layer_sd.tolist(),
               ring_layer_pin_nufission=(ring_layer / tot).tolist(), layer_flux_6g=flux.tolist(),
               end_leakage_per_source=leak.tolist(), entropy=entropy)
    (out / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(dict(k=k, k_sd=ks, zone_share=zone_share)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--particles", type=int, default=1000)
    ap.add_argument("--inactive", type=int, default=5)
    ap.add_argument("--batches", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--extract-only", action="store_true")
    a = ap.parse_args()
    out = a.out.resolve()
    if a.extract_only:
        return extract(out, a.batches)
    out.mkdir(parents=True, exist_ok=False)
    base = d4.load_audited_base(d4.DEFAULT_BASE.resolve())
    execution = dict(particles=a.particles, inactive=a.inactive, batches=a.batches, seed=a.seed, threads=a.threads)
    model, pins, contract = build(base, execution)
    model.export_to_xml(directory=out)
    (out / "pin_map.json").write_text(json.dumps(pins) + "\n")
    (out / "contract.json").write_text(json.dumps(contract, indent=1) + "\n")
    if a.no_run:
        return
    t0 = time.time()
    openmc.run(cwd=str(out), threads=a.threads, output=True)
    (out / "timing.json").write_text(json.dumps(dict(seconds=time.time() - t0)) + "\n")
    extract(out, a.batches)


if __name__ == "__main__":
    main()
