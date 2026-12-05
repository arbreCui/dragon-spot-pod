#!/usr/bin/env python3
"""CE 33-group assembly-homogenized cross sections per 2.5 cm layer for the single-assembly IRENA axial case
(2026-12-06), to find why every deterministic solution puts too little power in the lower fissile zone (FI).

Same model as irena_axial_ce.py (155 cm, LF/FI/IFP/FS/PL, white radial wall, vacuum ends), plus layer tallies
on the 33-group compo33 structure: flux, total, nu-fission (in x out), nu-scatter P0-P3 (in x out), absorption.

  python3 ce_mgxs.py OUTDIR --particles N --inactive I --batches B     (run + extract)
  python3 ce_mgxs.py OUTDIR --extract --batches B
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import numpy as np
import openmc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "irena_axial"))
sys.path.insert(0, str(HERE.parent / "irena_core3d"))
sys.path.insert(0, str(HERE.parent / "d4_reference"))
import irena_axial_ce as ce  # noqa: E402
import build_d4a_ce_reference as d4  # noqa: E402
from core3d_xs import E33  # noqa: E402

DZ = 2.5
NL = int(round(ce.HEIGHT / DZ))
EDGES = np.sort(E33)            # ascending eV


def add_tallies(model):
    R = d4.ASSEMBLY_OUTER_SIDE_CM
    m = openmc.RegularMesh(name="mg_layers")
    m.lower_left, m.upper_right, m.dimension = (-2 * R, -2 * R, 0.0), (2 * R, 2 * R, ce.HEIGHT), (1, 1, NL)
    mf, ef, eo = openmc.MeshFilter(m), openmc.EnergyFilter(EDGES), openmc.EnergyoutFilter(EDGES)
    t = openmc.Tally(name="mg_rr"); t.filters = [mf, ef]; t.scores = ["flux", "total", "absorption", "nu-fission"]
    t2 = openmc.Tally(name="mg_nufis_mat"); t2.filters = [mf, ef, eo]; t2.scores = ["nu-fission"]
    t3 = openmc.Tally(name="mg_scat"); t3.filters = [mf, openmc.LegendreFilter(3), ef, eo]; t3.scores = ["nu-scatter"]
    t3.estimator = "analog"
    model.tallies.extend([t, t2, t3])


def extract(out, batches):
    with openmc.StatePoint(out / f"statepoint.{batches}.h5") as sp:
        k = (float(sp.keff.nominal_value), float(sp.keff.std_dev))
        rr = sp.get_tally(name="mg_rr")
        g = len(EDGES) - 1
        get = lambda t, s, v="mean": t.get_values(scores=[s], value=v)
        flux = get(rr, "flux").reshape(NL, g)[:, ::-1]                 # (layer, group fast->thermal)
        tot = get(rr, "total").reshape(NL, g)[:, ::-1]
        ab = get(rr, "absorption").reshape(NL, g)[:, ::-1]
        nf = get(rr, "nu-fission").reshape(NL, g)[:, ::-1]
        nfsd = get(rr, "nu-fission", "std_dev").reshape(NL, g)[:, ::-1]
        nfm = get(sp.get_tally(name="mg_nufis_mat"), "nu-fission").reshape(NL, g, g)[:, ::-1, ::-1]
        sc = get(sp.get_tally(name="mg_scat"), "nu-scatter").reshape(NL, 4, g, g)[:, :, ::-1, ::-1]
    np.savez(out / "mg_layers.npz", flux=flux, total=tot, absorption=ab, nufission=nf, nufission_sd=nfsd,
             nufission_matrix=nfm, scatter=sc, dz=DZ, k=np.array(k))
    print(json.dumps(dict(k=k)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--particles", type=int, default=1000)
    ap.add_argument("--inactive", type=int, default=5)
    ap.add_argument("--batches", type=int, default=10)
    ap.add_argument("--seed", type=int, default=2026120601)
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--extract", action="store_true")
    ap.add_argument("--reflective", action="store_true", help="radial wall reflective instead of white")
    a = ap.parse_args()
    out = a.out.resolve()
    if a.extract:
        return extract(out, a.batches)
    out.mkdir(parents=True, exist_ok=False)
    base = d4.load_audited_base(d4.DEFAULT_BASE.resolve())
    ex = dict(particles=a.particles, inactive=a.inactive, batches=a.batches, seed=a.seed, threads=a.threads)
    model, pins, contract = ce.build(base, ex)
    if a.reflective:
        n = 0
        for srf in model.geometry.get_all_surfaces().values():
            if srf.boundary_type == "white":
                srf.boundary_type = "reflective"; n += 1
        assert n >= 6, n
        contract["radial_boundary"] = "reflective"
    add_tallies(model)
    model.export_to_xml(directory=out)
    (out / "contract.json").write_text(json.dumps(dict(contract, mg_dz=DZ, mg_edges_ev=EDGES.tolist()), indent=1) + "\n")
    t0 = time.time()
    openmc.run(cwd=str(out), threads=a.threads, output=True)
    (out / "timing.json").write_text(json.dumps(dict(seconds=time.time() - t0)) + "\n")
    extract(out, a.batches)


if __name__ == "__main__":
    main()
