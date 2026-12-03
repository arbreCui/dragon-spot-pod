#!/usr/bin/env python3
"""IRENA internal fuel assembly with the axial structures outside the fuel column: CE OpenMC (2026-12-03).

Extends irena_axial_ce.py (same assembly, materials, temperatures, white radial boundary, vacuum ends) with the
non-fuel axial sections of IGE-407 Fig. 1-3, from the bottom: foot, lower plug, lower expansion vessel (gas
plenum of the pins), spacer, lower fertile, fissile, inner fertile plate, fissile, upper shim, upper expansion
vessel, upper plug, sodium plenum, upper neutron shield (PNS), head.

Section models (volume fractions of IGE-407 Fig. 3, per assembly lattice mesh):
  pins with gas (VEI, VES)         clad AIM1 as in the fuel pins, interior (hole + pellet + gap) He at gap density
  pins with steel (spacer, shim)   interior AIM1 at 45.52/48.63 of its density (AIM1 57.99 % incl. 12.47 % clad)
  plugs                            interior full-density AIM1 (AIM1 61.11 %)
  plenum                           Na inside the EM10 wrapper
  PNS                              inside the wrapper (trunc: and the outer gap): B4C (90 at% B10, 2.394 g/cc x 0.96) / EM10 / Na mixed to
                                   reproduce Na 40.21 / EM10 18.52 / B4C 41.27 % with the wrapper and outer Na kept
  head, foot                       whole cross-section homogeneous Na + 316 (72.16/27.84, 74.49/25.51 %)
Non-fuel structures take the sodium temperature (475 C), AIM1 the clad temperature (620 C).

Layouts:
  full   all sections at their Fig. 1/2 lengths (445 cm; 5 cm of the 450 cm assembly are not itemized)
  trunc  the deterministic model: 30 cm lower structure (spacer 2 + VEI 28, smeared axially into one pin
         interior), core, 7.5 cm upper structure (shim + VES + plug smeared), plenum 40, PNS 30 cm (217.5 cm)

  python3 irena_full_ce.py full|trunc OUTDIR --particles N --inactive I --batches B [--threads T]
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
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "d4_reference"))
import build_d4a_ce_reference as d4  # noqa: E402
import irena_axial_ce as ic  # noqa: E402

DZ = 1.25
TNA = d4.SODIUM_TEMPERATURE_C + 273.15
TCLAD = d4.CLAD_TEMPERATURE_C + 273.15
STEEL_SLUG = 45.52 / 48.63          # interior AIM1 fraction of spacer/shim pins

# (name, length cm, kind)
FULL = [("FOOT", 85.5, "foot"), ("PLUG_L", 2.8, "plug"), ("VEI", 91.3, "gas"), ("SPACER", 2.0, "slug"),
        ("LF", 30.0, "fertile"), ("FI", 25.0, "fissile"), ("IFP", 20.0, "fertile"), ("FS", 35.0, "fissile"),
        ("SHIM", 1.0, "slug"), ("VES", 5.1, "gas"), ("PLUG_U", 1.4, "plug"), ("PL", 40.0, "plenum"),
        ("PNS", 89.9, "pns"), ("HEAD", 16.5, "head")]
LS_STEEL = STEEL_SLUG * 2.0 / 30.0                        # spacer 2 cm smeared over 30 cm
US_STEEL = (STEEL_SLUG * 1.0 + 1.0 * 1.4) / 7.5          # shim 1 + plug 1.4 smeared over 7.5 cm (rest VES gas)
TRUNC = [("LS", 30.0, ("mixpin", LS_STEEL)), ("LF", 30.0, "fertile"), ("FI", 25.0, "fissile"),
         ("IFP", 20.0, "fertile"), ("FS", 35.0, "fissile"), ("US", 7.5, ("mixpin", US_STEEL)),
         ("PL", 40.0, "plenum"), ("PNS", 30.0, "pns")]


def hex_area(side):
    return 1.5 * math.sqrt(3.0) * side ** 2


def b4c(base):
    """B4C, 90 at% B10, 2.394 g/cc at 20 C x 0.96 compaction, dilated to the sodium temperature."""
    a = 4.57209e-6 + (4.86222e-6 - 4.57209e-6) * (d4.SODIUM_TEMPERATURE_C - 500.0) / 200.0
    rho = 2.394 * 0.96 / (1.0 + a * (d4.SODIUM_TEMPERATURE_C - 20.0)) ** 3
    m = openmc.Material(name="B4C_90")
    m.add_nuclide("B10", 0.9 * 4, "ao"); m.add_nuclide("B11", 0.1 * 4, "ao"); m.add_nuclide("C12", 1.0, "ao")
    m.set_density("g/cm3", rho)
    m.temperature = TNA
    return m


def ss316():
    """316 at its default (bracketed) mass fractions, Fe as balance; 7.93 g/cc dilated to 475 C."""
    a = 1.83e-5 - (1.83e-5 - 1.78e-5) * (500.0 - d4.SODIUM_TEMPERATURE_C) / 100.0
    rho = 7.93 / (1.0 + a * (d4.SODIUM_TEMPERATURE_C - 20.0)) ** 3
    w = dict(Cr=18.0, Ni=12.115, Mo=2.4, Mn=1.8, Cu=1.0, N=0.07, C=0.03, P=0.03, S=0.015, Si=0.5)
    w["Fe"] = 100.0 - sum(w.values())
    m = openmc.Material(name="SS316")
    for el, f in w.items():
        if el == "C":
            m.add_nuclide("C12", f / 100.0, "wo")
        else:
            m.add_element(el, f / 100.0, "wo")
    m.set_density("g/cm3", rho)
    m.temperature = TNA
    return m


def build(base, layout, execution):
    zones = FULL if layout == "full" else TRUNC
    wrap_in = openmc.model.HexagonalPrism(edge_length=d4.WRAPPER_INNER_SIDE_CM, orientation="y")
    wrap_out = openmc.model.HexagonalPrism(edge_length=d4.WRAPPER_OUTER_SIDE_CM, orientation="y")
    outer = openmc.model.HexagonalPrism(edge_length=d4.ASSEMBLY_OUTER_SIDE_CM, orientation="y", boundary_type="white")
    a_in, a_wr = hex_area(d4.WRAPPER_INNER_SIDE_CM), hex_area(d4.WRAPPER_OUTER_SIDE_CM)
    a_tot = hex_area(d4.ASSEMBLY_OUTER_SIDE_CM)
    f_in, f_wrap, f_out = a_in / a_tot, (a_wr - a_in) / a_tot, (a_tot - a_wr) / a_tot
    edges = np.concatenate([[0.0], np.cumsum([z[1] for z in zones])])
    planes = [openmc.ZPlane(z0=float(v), boundary_type="vacuum" if i in (0, len(edges) - 1) else "transmission")
              for i, v in enumerate(edges)]
    fert = ic.fertile_numbers(base)
    mats, cells_fuel, pins, root, info = [], [], [], [], []
    shared = {}
    for i, (name, length, kind) in enumerate(zones):
        floor = i + 1
        materials, mapping, _ = d4.make_floor_materials(base, floor, ic.FUEL_C)
        for m in materials:
            m.name = m.name.replace(f"F{floor}_", f"{name}_")
        em10, na, clad = mapping["em10"], mapping["coolant"], mapping["clad"]
        used = [em10, na]
        axial = +planes[i] & -planes[i + 1]
        wrap_fill, out_fill = em10, na
        if kind in ("fissile", "fertile"):
            if kind == "fertile":
                fuel = openmc.Material(name=f"{name}_FUEL_UO2")
                for nuc, key in (("U235", "N_U5_f"), ("U238", "N_U8_f"), ("O16", "N_O_f")):
                    fuel.add_nuclide(nuc, fert[key])
                fuel.set_density("sum"); fuel.temperature = ic.FUEL_C + 273.15
                mapping["fuel"] = fuel
            used = [mapping[k] for k in ("fuel", "he_hole", "he_gap", "clad", "em10", "coolant")]
            lattice, fcells, recs = d4.build_floor_lattice(mapping, floor, ic.FUEL_C)
            for r in recs:
                r["zone"] = name
            cells_fuel.extend(fcells); pins.extend(recs)
            inside = lattice
        elif kind in ("gas", "slug", "plug") or isinstance(kind, tuple):
            steel = {"gas": 0.0, "slug": STEEL_SLUG, "plug": 1.0}.get(kind) if not isinstance(kind, tuple) else kind[1]
            he = mapping["he_gap"]
            if steel <= 0.0:
                interior = he
            elif steel >= 1.0:
                interior = clad
            else:
                interior = openmc.Material.mix_materials([clad, he], [steel, 1.0 - steel], "vo", name=f"{name}_PIN_INTERIOR")
                interior.temperature = TCLAD
            pin_map = dict(fuel=interior, he_hole=interior, he_gap=interior, clad=clad, coolant=na)
            used = [interior, clad, em10, na] if interior is not clad else [clad, em10, na]
            if interior is he:
                used = [he, clad, em10, na]
            lattice, _, _ = d4.build_floor_lattice(pin_map, floor, ic.FUEL_C)
            inside = lattice
        elif kind == "plenum":
            inside = na
        elif kind == "pns":
            b = shared.setdefault("b4c", b4c(base))
            # full: mixture inside the wrapper only; trunc: inside + outer sodium gap share one mixture, since the
            # deterministic SAL geometry has one sodium mixture for both (assembly-average composition unchanged)
            f_mix = f_in if layout == "full" else f_in + f_out
            fb, fe = 41.27 / 100.0 / f_mix, (18.52 / 100.0 - f_wrap) / f_mix
            fn = 1.0 - fb - fe
            mix = openmc.Material.mix_materials([b, em10, na], [fb, fe, fn], "vo", name=f"{name}_PNS_INSIDE")
            mix.temperature = TNA
            used = [mix, em10, na]
            inside = mix
            if layout != "full":
                out_fill = mix
            info.append(dict(zone=name, inside_vol_fractions=dict(B4C=fb, EM10=fe, Na=fn)))
        elif kind in ("head", "foot"):
            s = shared.setdefault("ss316", ss316())
            f316 = 27.84 if kind == "head" else 25.51
            mix = openmc.Material.mix_materials([s, na], [f316 / 100.0, 1.0 - f316 / 100.0], "vo", name=f"{name}_NA_316")
            mix.temperature = TNA
            used = [mix]
            inside = wrap_fill = out_fill = mix
        else:
            raise ValueError(kind)
        mats.extend(m for m in used if m not in mats)
        root += [openmc.Cell(fill=inside, region=-wrap_in & axial, name=f"{name}_inside"),
                 openmc.Cell(fill=wrap_fill, region=+wrap_in & -wrap_out & axial, name=f"{name}_wrapper"),
                 openmc.Cell(fill=out_fill, region=+wrap_out & -outer & axial, name=f"{name}_outer")]
    for m in shared.values():
        if m not in mats:
            mats.append(m)
    mx = openmc.Materials(mats)
    mx.cross_sections = str(ic.LIBRARY)
    height = float(edges[-1])
    s = openmc.Settings()
    s.run_mode = "eigenvalue"
    s.temperature = {"method": "interpolation"}
    s.particles, s.batches, s.inactive, s.seed = (execution[k] for k in ("particles", "batches", "inactive", "seed"))
    R = d4.ASSEMBLY_OUTER_SIDE_CM
    s.source = openmc.IndependentSource(space=openmc.stats.Box((-R, -R, 0.0), (R, R, height)),
                                        constraints={"fissionable": True})
    ent = openmc.RegularMesh()
    ent.lower_left, ent.upper_right, ent.dimension = (-R, -R, 0.0), (R, R, height), (4, 4, 40)
    s.entropy_mesh = ent
    fuel = [i for i, z in enumerate(zones) if z[2] in ("fissile", "fertile")]
    zlo, zhi = float(edges[fuel[0]]), float(edges[fuel[-1] + 1])     # tally mesh: the fuel column, 1.25 cm
    nlayer = int(round((zhi - zlo) / DZ))
    zmesh = openmc.RegularMesh(name="axial")
    zmesh.lower_left, zmesh.upper_right, zmesh.dimension = (-2 * R, -2 * R, zlo), (2 * R, 2 * R, zhi), (1, 1, nlayer)
    zf = openmc.MeshFilter(zmesh)
    t1 = openmc.Tally(name="pin_layer_nu_fission"); t1.filters = [openmc.CellFilter(cells_fuel), zf]
    t1.scores = ["nu-fission", "fission"]
    t2 = openmc.Tally(name="layer_flux_6g"); t2.filters = [zf, openmc.EnergyFilter(ic.COARSE_EV)]
    t2.scores = ["flux", "nu-fission", "absorption"]
    t3 = openmc.Tally(name="end_leakage"); t3.filters = [openmc.SurfaceFilter([planes[0], planes[-1]])]
    t3.scores = ["current"]
    model = openmc.Model(openmc.Geometry(root), mx, s, openmc.Tallies([t1, t2, t3]))
    contract = dict(schema="IRENA_FULL_AXIAL_CE_V1", layout=layout, zones=[[n, l, str(k)] for n, l, k in zones],
                    z_edges=edges.tolist(), mesh_z=[zlo, zhi], dz_cm=DZ, layers=nlayer, info=info,
                    area_fractions=dict(inside=f_in, wrapper=f_wrap, outer=f_out), execution=execution,
                    library=str(ic.LIBRARY))
    return model, pins, contract, edges, nlayer


def extract(out):
    c = json.loads((out / "contract.json").read_text())
    nlayer, edges = c["layers"], np.array(c["z_edges"])
    with openmc.StatePoint(out / f"statepoint.{c['execution']['batches']}.h5") as sp:
        k, ks = float(sp.keff.nominal_value), float(sp.keff.std_dev)
        t = sp.get_tally(name="pin_layer_nu_fission")
        nf = t.get_values(scores=["nu-fission"], value="mean").reshape(-1, nlayer)
        nfs = t.get_values(scores=["nu-fission"], value="std_dev").reshape(-1, nlayer)
        flux = sp.get_tally(name="layer_flux_6g").get_values(scores=["flux"], value="mean").reshape(nlayer, 6)
        leak = sp.get_tally(name="end_leakage").get_values(scores=["current"], value="mean").reshape(-1)
        entropy = [float(x) for x in sp.entropy]
    pins = json.loads((out / "pin_map.json").read_text())
    tot = nf.sum()
    layer = nf.sum(axis=0) / tot
    zc = c["mesh_z"][0] + (np.arange(nlayer) + 0.5) * DZ
    zone_share = {n: float(layer[(zc > edges[i]) & (zc < edges[i + 1])].sum()) for i, (n, _l, _k) in enumerate(c["zones"])}
    ring = np.array([p["ring_from_center"] for p in pins])
    ring_layer = np.stack([nf[ring == r].mean(axis=0) for r in range(d4.PIN_RINGS + 1)])
    res = dict(k=k, k_sd=ks, zone_nufission_share=zone_share, layer_nufission_share=layer.tolist(),
               layer_share_sd=(np.sqrt((nfs ** 2).sum(axis=0)) / tot).tolist(), ring_layer_pin_nufission=(ring_layer / tot).tolist(),
               layer_flux_6g=flux.tolist(), end_leakage_per_source=leak.tolist(), entropy=entropy, z_edges=edges.tolist())
    (out / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(dict(k=k, k_sd=ks, zone_share={n: round(v, 5) for n, v in zone_share.items() if v > 0}, leak=leak.tolist())))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("layout", choices=("full", "trunc"))
    ap.add_argument("out", type=Path)
    ap.add_argument("--particles", type=int, default=1000)
    ap.add_argument("--inactive", type=int, default=5)
    ap.add_argument("--batches", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--extract-only", action="store_true")
    a = ap.parse_args()
    out = a.out.resolve()
    if a.extract_only:
        return extract(out)
    out.mkdir(parents=True, exist_ok=False)
    base = d4.load_audited_base(d4.DEFAULT_BASE.resolve())
    execution = dict(particles=a.particles, inactive=a.inactive, batches=a.batches, seed=a.seed, threads=a.threads)
    model, pins, contract, _, _ = build(base, a.layout, execution)
    model.export_to_xml(directory=out)
    (out / "pin_map.json").write_text(json.dumps(pins) + "\n")
    (out / "contract.json").write_text(json.dumps(contract, indent=1) + "\n")
    if a.no_run:
        return
    t0 = time.time()
    openmc.run(cwd=str(out), threads=a.threads, output=False)
    (out / "timing.json").write_text(json.dumps(dict(seconds=time.time() - t0)) + "\n")
    extract(out)


if __name__ == "__main__":
    main()
