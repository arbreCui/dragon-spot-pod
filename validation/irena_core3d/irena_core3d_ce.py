#!/usr/bin/env python3
"""IRENA-30 91-position core with the IGE-407 axial layout: continuous-energy OpenMC reference (2026-12-05).

Radial model: the group's accepted 2-D CE model (mc2027_core_ce_independent_20260925, k = 1.14616 +- 14 pcm,
10 cm slab, reflective ends), read from its XML unchanged: same 91 positions, pin lattices, wrappers,
materials and temperatures (fuel 750 C, clad 620 C, Na/EM10 475 C), ENDF/B-VIII.1.

Axial model (IGE-407 Fig. 50, z from the bottom of the expansion bellow, vacuum at z = 0 and 245 cm):

  INT   0-90 bellow | 90-120 LF | 120-145 FI | 145-165 IFP | 165-200 FS | 200-245 bellow+plenum
  EXT   0-90 bellow | 90-120 LF | 120-210 fissile EXT        | 210-245 bellow+plenum
  CSD   all rods out: follower (the model's DSDF universe) 0-217.5, B4C rod (CSD universe) 217.5-245
        (IGE-407 p.18: all-rods-out = 17.5 cm above the internal fissile top)
  DSDF  follower full height (as in the 2-D model, where these positions already hold the follower)
  PNL   full height

  bellow / plenum: sodium inside the EM10 wrapper (pins removed), as in the single-assembly SPOT case
  LF / IFP: fertile UO2 of rnr_cc.c2m (irena_axial_ce.fertile_numbers) in the INT / EXT pin lattice

Tallies: fission and nu-fission per position on a 2.5 cm axial mesh (91 x 98), flux in 1 group on the same
bins, axial end currents.

  python3 irena_core3d_ce.py OUTDIR --particles N --inactive I --batches B [--threads T] [--no-run]
  python3 irena_core3d_ce.py OUTDIR --extract
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import openmc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "d4_reference"))
sys.path.insert(0, str(HERE.parent / "irena_axial"))
import build_d4a_ce_reference as d4  # noqa: E402
from irena_axial_ce import fertile_numbers, FUEL_C  # noqa: E402

PROJECTS = HERE.parents[2]
SRC2D = PROJECTS / "dragon-5.1/experiment_archives/research_lines/independent-ce/work/mc2027_core_ce_independent_20260925"
HEIGHT = 245.0
DZ = 2.5
NLAYER = int(round(HEIGHT / DZ))
ROD_BOTTOM = 217.5
STACKS = {
    "INT": [(0.0, "PLEN"), (90.0, "INT_FERT"), (120.0, "INT"), (145.0, "INT_FERT"), (165.0, "INT"), (200.0, "PLEN")],
    "EXT": [(0.0, "PLEN"), (90.0, "EXT_FERT"), (120.0, "EXT"), (210.0, "PLEN")],
    "CSD": [(0.0, "DSDF"), (ROD_BOTTOM, "CSD")],
    "DSDF": [(0.0, "DSDF")],
    "PNL": [(0.0, "PNL")],
}
ASSEMBLY_UNIVERSE = {4: "INT", 8: "EXT", 16: "DSDF", 21: "CSD", 20: "PNL"}   # ids in the 2-D model


def clone_with(universe, replace):
    """Deep clone (cells, lattices, sub-universes; regions shared) and swap materials by id."""
    u = universe.clone(clone_materials=False, clone_regions=False)
    for cell in u.get_all_cells().values():
        if isinstance(cell.fill, openmc.Material) and cell.fill.id in replace:
            cell.fill = replace[cell.fill.id]
    return u


def build(execution, mode="3d", mgxs=False):
    mats = openmc.Materials.from_xml(SRC2D / "materials.xml")
    byname = {m.name: m for m in mats}
    geom = openmc.Geometry.from_xml(SRC2D / "geometry.xml", mats)
    univ = geom.get_all_universes()
    surf = geom.get_all_surfaces()
    lo, hi = surf[507], surf[508]
    two_d = mode in ("2d-aro", "2d-ari")
    height = 10.0 if two_d else HEIGHT
    nlayer = 1 if two_d else NLAYER
    lo.z0, hi.z0 = 0.0, height
    lo.boundary_type = hi.boundary_type = "reflective" if two_d else "vacuum"
    stacks = ({"INT": [(0.0, "INT")], "EXT": [(0.0, "EXT")], "CSD": [(0.0, "CSD" if mode == "2d-ari" else "DSDF")],
               "DSDF": [(0.0, "DSDF")], "PNL": [(0.0, "PNL")]} if two_d else STACKS)

    base = d4.load_audited_base(d4.DEFAULT_BASE)
    fert = fertile_numbers(base)
    fuel_fert = openmc.Material(name="FUEL_FERTILE_UO2")
    for nuc, key in (("U235", "N_U5_f"), ("U238", "N_U8_f"), ("O16", "N_O_f")):
        fuel_fert.add_nuclide(nuc, fert[key])
    fuel_fert.set_density("sum")
    fuel_fert.temperature = FUEL_C + 273.15
    mats.append(fuel_fert)
    na = byname["COOLANT_Na"]

    radial = {"INT": univ[4], "EXT": univ[8], "DSDF": univ[16], "CSD": univ[21], "PNL": univ[20]}
    radial["INT_FERT"] = clone_with(univ[4], {byname["FUEL_INT"].id: fuel_fert})
    radial["EXT_FERT"] = clone_with(univ[8], {byname["FUEL_EXT"].id: fuel_fert})
    # plenum / bellow: INT assembly with every pin material replaced by sodium (wrapper kept)
    radial["PLEN"] = clone_with(univ[4], {byname[n].id: na for n in ("FUEL_INT", "He_HOLE", "He_GAP", "CLAD_AIM1")})

    planes = {}
    stack_u = {}
    for kind, segs in stacks.items():
        cells = []
        for i, (z0, rad) in enumerate(segs):
            z1 = segs[i + 1][0] if i + 1 < len(segs) else None
            region = None
            if i > 0:
                region = +planes.setdefault(z0, openmc.ZPlane(z0=z0))
            if z1 is not None:
                up = -planes.setdefault(z1, openmc.ZPlane(z0=z1))
                region = up if region is None else region & up
            c = openmc.Cell(name=f"{kind}_ax{i}_{rad}", fill=radial[rad])
            if region is not None:
                c.region = region
            cells.append(c)
        stack_u[kind] = openmc.Universe(name=f"{kind}_axial_stack", cells=cells)

    # orbit universes (one cell each, filled with an assembly universe) -> axial stacks
    swapped = 0
    for u in univ.values():
        for c in u.cells.values():
            if c.name and c.name.startswith("irena_d3_orbit_") and isinstance(c.fill, openmc.Universe):
                c.fill = stack_u[ASSEMBLY_UNIVERSE[c.fill.id]]
                c.volume = None
                swapped += 1
    assert swapped == 21, swapped
    mats.cross_sections = os.environ.get("OPENMC_CROSS_SECTIONS")

    positions = sorted((c for c in geom.get_all_cells().values() if c.name and c.name.startswith("irena_position_")),
                       key=lambda c: c.id)
    assert len(positions) == 91

    s = openmc.Settings()
    s.run_mode = "eigenvalue"
    s.temperature = {"method": "interpolation", "tolerance": 1000}
    s.particles, s.batches, s.inactive, s.seed = (execution[k] for k in ("particles", "batches", "inactive", "seed"))
    s.source = openmc.IndependentSource(space=openmc.stats.Box((-60.0, -60.0, 0.0 if two_d else 90.0),
                                                                     (60.0, 60.0, height if two_d else 210.0)),
                                        constraints={"fissionable": True})
    ent = openmc.RegularMesh()
    ent.lower_left, ent.upper_right = (-80.0, -80.0, 0.0 if two_d else 90.0), (80.0, 80.0, height if two_d else 210.0)
    ent.dimension = (16, 16, 1 if two_d else 24)
    s.entropy_mesh = ent
    s.output = {"tallies": False}

    zmesh = openmc.RegularMesh(name="axial")
    zmesh.lower_left, zmesh.upper_right, zmesh.dimension = (-200.0, -200.0, 0.0), (200.0, 200.0, height), (1, 1, nlayer)
    pf, zf = openmc.CellFilter(positions), openmc.MeshFilter(zmesh)
    t1 = openmc.Tally(name="position_layer")
    t1.filters = [pf, zf]
    t1.scores = ["fission", "nu-fission", "kappa-fission", "flux"]
    t2 = openmc.Tally(name="end_leakage")
    t2.filters = [openmc.SurfaceFilter([lo, hi])]
    t2.scores = ["current"]
    tallies = [t1, t2]
    if mgxs:      # 2026-12-06: 33-group XS of every position (non-fuel rod / follower / PNL check)
        sys.path.insert(0, str(HERE))
        from core3d_xs import E33
        ef, eo = openmc.EnergyFilter(np.sort(E33)), openmc.EnergyoutFilter(np.sort(E33))
        t3 = openmc.Tally(name="pos_rr"); t3.filters = [pf, ef]; t3.scores = ["flux", "total", "absorption"]
        t4 = openmc.Tally(name="pos_scat"); t4.filters = [pf, openmc.LegendreFilter(1), ef, eo]
        t4.scores = ["nu-scatter"]; t4.estimator = "analog"
        tallies += [t3, t4]
    model = openmc.Model(geom, mats, s, openmc.Tallies(tallies))
    contract = dict(schema="IRENA_CORE3D_CE_V1", mode=mode, source_2d=str(SRC2D), height_cm=height, layers=nlayer,
                    stacks={k: [list(x) for x in v] for k, v in stacks.items()}, rod_bottom_cm=stacks["CSD"][-1][0],
                    positions=[c.name for c in positions], fertile=fert, execution=execution,
                    library=str(mats.cross_sections))
    return model, contract


def extract(out):
    sps = sorted(out.glob("statepoint.*.h5"), key=lambda p: int(p.stem.split(".")[1]))
    with openmc.StatePoint(sps[-1]) as sp:
        k = sp.keff
        t = sp.get_tally(name="position_layer")
        shape = (91, -1)
        res = {sc: (t.get_values(scores=[sc]).reshape(shape), t.get_values(scores=[sc], value="std_dev").reshape(shape))
               for sc in ("fission", "nu-fission", "kappa-fission", "flux")}
        leak = sp.get_tally(name="end_leakage").get_values(scores=["current"]).ravel()
        batches = int(sp.current_batch)
    np.savez(out / "position_layer.npz", **{f"{sc}_mean": v[0] for sc, v in res.items()},
             **{f"{sc}_std": v[1] for sc, v in res.items()})
    kf = res["kappa-fission"][0]
    r = dict(k=float(k.nominal_value), k_std=float(k.std_dev), batches=batches,
             end_current_bottom_top=[float(x) for x in leak],
             position_power_share=(kf.sum(axis=1) / kf.sum()).tolist())
    (out / "result.json").write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(dict(k=r["k"], k_std=r["k_std"], batches=batches)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--particles", type=int, default=200000)
    ap.add_argument("--inactive", type=int, default=150)
    ap.add_argument("--batches", type=int, default=550)
    ap.add_argument("--seed", type=int, default=2026120501)
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--extract", action="store_true")
    ap.add_argument("--mode", choices=("3d", "2d-aro", "2d-ari"), default="3d")
    ap.add_argument("--mgxs", action="store_true", help="33-group XS tallies per position")
    ap.add_argument("--rod-bottom", type=float, default=ROD_BOTTOM,
                    help="CSD absorber bottom (cm); 217.5 = all rods out, 160 = half inserted (2026-12-06)")
    a = ap.parse_args()
    if a.rod_bottom != ROD_BOTTOM:
        STACKS["CSD"] = [(0.0, "DSDF"), (a.rod_bottom, "CSD")]
    a.out.mkdir(parents=True, exist_ok=True)
    if a.extract:
        extract(a.out)
        return
    execution = dict(particles=a.particles, inactive=a.inactive, batches=a.batches, seed=a.seed)
    model, contract = build(execution, a.mode, a.mgxs)
    model.settings.statepoint = {"batches": sorted(set(range(a.inactive + 50, a.batches + 1, 50)) | {a.batches})}
    model.export_to_model_xml(a.out / "model.xml")
    (a.out / "contract.json").write_text(json.dumps(contract, indent=1) + "\n")
    if a.no_run:
        return
    t0 = time.time()
    subprocess.run(["openmc", "-s", str(a.threads), "model.xml"], cwd=a.out, check=True)
    print(f"elapsed {time.time() - t0:.0f} s")
    extract(a.out)


if __name__ == "__main__":
    main()
