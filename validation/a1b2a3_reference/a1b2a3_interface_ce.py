"""CE tallies for the A1-B2-A3 interface check, on the production CE model (vacuum ends, white sides).

Tallies (replacing the production ones):
  axial net current through all 49 planes of the 48-cell axial mesh (MeshSurfaceFilter);
  nu-fission per 48-cell axial slice;
  flux and nu-fission in 8 radial rings (the deterministic regions; the outer ring is the
  coolant out to the hexagon corners) x 48 axial cells x 4 broad energy groups.
Writes validation/artifacts/a1b2a3-interface-20261126/ce_interface/ and ce_interface.json.
  python3 a1b2a3_interface_ce.py [--particles 50000 --inactive 50 --batches 150]
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "validation/a1b2a3_reference"))
import a1b2a3_openmc_ce as base  # noqa: E402

OUT = ROOT / "validation/artifacts/a1b2a3-interface-20261126"
R_EDGES = [0.0, 0.11, 0.308712, 0.381084, 0.412536, 0.4225, 0.435, 0.485, 0.62]   # R8 ... R1 (CE surfaces 27-33)
E_EDGES = [1.0e-5, 1.0e3, 1.0e5, 1.0e6, 2.0e7]                                     # eV
NZ = 48


def tallies(work):
    import openmc
    zmesh = openmc.RegularMesh(mesh_id=101)                 # ids clear of the entropy mesh (id 2)
    zmesh.lower_left, zmesh.upper_right, zmesh.dimension = (-0.7, -0.7, 0.0), (0.7, 0.7, 150.0), (1, 1, NZ)
    cyl = openmc.CylindricalMesh(r_grid=R_EDGES, phi_grid=[0.0, 2 * np.pi], z_grid=np.linspace(0.0, 150.0, NZ + 1),
                                 mesh_id=102)
    t1 = openmc.Tally(name="axial_mesh_current")
    t1.filters = [openmc.MeshSurfaceFilter(zmesh)]
    t1.scores = ["current"]
    t2 = openmc.Tally(name="axial_mesh_nufission")
    t2.filters = [openmc.MeshFilter(zmesh)]
    t2.scores = ["nu-fission", "flux"]
    t3 = openmc.Tally(name="ring_cell_broad")
    t3.filters = [openmc.MeshFilter(cyl), openmc.EnergyFilter(E_EDGES)]
    t3.scores = ["flux", "nu-fission"]
    openmc.Tallies([t1, t2, t3]).export_to_xml(work / "tallies.xml")


def results(work, batches):
    """MeshSurfaceFilter bins per mesh cell: x-min out/in, x-max out/in, y-min out/in, y-max out/in,
    z-min out/in, z-max out/in.  Mesh bins are r fastest, then phi, then z; energy is the last filter."""
    import openmc
    sp = openmc.StatePoint(work / f"statepoint.{batches}.h5")
    t2 = sp.get_tally(name="axial_mesh_nufission")
    nu = t2.get_values(scores=["nu-fission"]).ravel()
    total = nu.sum()
    cur = sp.get_tally(name="axial_mesh_current")
    m, sd = cur.mean.reshape(NZ, 12), cur.std_dev.reshape(NZ, 12)
    up = np.concatenate([[m[0, 9] - m[0, 8]], m[:, 10] - m[:, 11]])            # upward net current, 49 planes
    up_sd = np.sqrt(np.concatenate([[sd[0, 9] ** 2 + sd[0, 8] ** 2], sd[:, 10] ** 2 + sd[:, 11] ** 2]))
    ring = sp.get_tally(name="ring_cell_broad")
    nr = len(R_EDGES) - 1
    fl = ring.get_values(scores=["flux"]).reshape(NZ, nr, 4)
    rnu = ring.get_values(scores=["nu-fission"]).reshape(NZ, nr, 4)
    assert abs(rnu.sum() / total - 1) < 1e-9, "ring and slice nu-fission totals differ"
    return dict(k=float(sp.keff.nominal_value), k_sd=float(sp.keff.std_dev), total_nufission=float(total),
                cell_nufission_share=(100 * nu / total).tolist(),
                current_per_nufission=(up / total).tolist(), current_sd=(up_sd / total).tolist(),
                ring_flux_z_r_e=fl.tolist(), ring_nufission_z_r_e=rnu.tolist(),
                ring_order="R8 (centre) ... R1 (coolant to hexagon corners)", energy_edges_eV=E_EDGES)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--particles", type=int, default=50000)
    ap.add_argument("--inactive", type=int, default=50)
    ap.add_argument("--batches", type=int, default=150)
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    work = OUT / f"ce_interface{a.label}"
    base.stage(work, a.particles, a.inactive, a.batches)
    tallies(work)
    run = base.execute(work, wall_cap=1800, rss_cap=2 * 2**30)
    res = dict(settings=vars(a), execution=run, model_source=str(base.SOURCE))
    if run["exit"] == 0:
        res["result"] = results(work, a.batches)
    (OUT / f"ce_interface{a.label}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "result"}, indent=1))


if __name__ == "__main__":
    main()
