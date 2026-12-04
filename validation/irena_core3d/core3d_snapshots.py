#!/usr/bin/env python3
"""Fissile snapshots with the IRENA-30 core fuels (FUEL_INT, FUEL_EXT of the group's CE model), 2026-12-05.

Same DRAGON procedure as irena_snapshots.py "fissile" (D4-A SpotD4Snap.c2m: SAL 132 regions, DLIB 370 groups,
TONE + MOC TYPE K, 750/620/475 C), with the MOX number densities replaced after rnr_cc by those of the CE model
(materials.xml of mc2027_core_ce_independent_20260925), so lattice and CE use the same fuel.  The fertile and
plenum snapshots do not depend on the fuel and are reused from irena-axial-20261202.

  python3 core3d_snapshots.py prepare FUEL     (FUEL = int | ext) -> irena-axial-20261202/snap_fissile_FUEL/
  python3 core3d_snapshots.py run FUEL
  python3 core3d_snapshots.py combine FUEL     -> irena-axial-20261202/snapshots_padded_c3FUEL.xsm
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import openmc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "irena_axial"))
import irena_snapshots as isn  # noqa: E402
from irena_core3d_ce import SRC2D  # noqa: E402

KEYS = (("N_U5", "U235"), ("N_U8", "U238"), ("N_Pu38", "Pu238"), ("N_Pu39", "Pu239"), ("N_Pu40", "Pu240"),
        ("N_Pu41", "Pu241"), ("N_Pu42", "Pu242"), ("N_Am", "Am241"), ("N_O", "O16"))


def override(fuel):
    m = {x.name: x for x in openmc.Materials.from_xml(SRC2D / "materials.xml")}[f"FUEL_{fuel.upper()}"]
    d = m.get_nuclide_atom_densities()
    assert set(d) == {n for _, n in KEYS}, sorted(d)
    lines = [f"* IRENA-30 core fuel FUEL_{fuel.upper()} from the CE model (overrides rnr_cc MOX numbers)"]
    lines += [f"EVALUATE {k} := {d[n]:.10E} ;" for k, n in KEYS]
    lines.append(f'ECHO "CORE3D-FUEL" "{fuel}" N_Pu39 ;')
    return "\n".join(lines) + "\n"


def procedure(fuel):
    text = isn.procedure("fissile")
    anchor = "REAL T_comb_K T_clad_K T_Na_K ;"
    assert text.count(anchor) == 1
    return text.replace(anchor, override(fuel) + "\n" + anchor)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step", choices=("prepare", "run", "combine"))
    ap.add_argument("fuel", choices=("int", "ext"))
    a = ap.parse_args()
    w = isn.OUT / f"snap_fissile_{a.fuel}"
    if a.step == "prepare":
        w.mkdir(parents=True, exist_ok=False)
        (w / "IrenaSnap.c2m").write_text(procedure(a.fuel))
        (w / "snap.x2m").write_text(isn.DECK.format(kind=f"fissile_{a.fuel}"))
        for name in ("geometry.dat", "rnr_cc.c2m", "rnr_interpol.c2m"):
            (w / name).write_bytes((isn.SRC / name).read_bytes())
        os.symlink((isn.SRC / "DLIB8R1_370").resolve(strict=True), w / "DLIB8R1_370")
    elif a.step == "run":
        env = dict(os.environ, OMP_NUM_THREADS="1", GFORTRAN_UNBUFFERED_ALL="y")
        with (w / "snap.x2m").open("rb") as stdin, (w / "snap.log").open("xb") as log:
            code = subprocess.run([str(isn.DRAGON)], cwd=w, stdin=stdin, stdout=log, stderr=subprocess.STDOUT,
                                  env=env).returncode
        print(a.fuel, "exit", code)
    else:
        deck = (isn.OUT / "combine_padded.x2m").read_text()
        deck = deck.replace("'./snap_fissile/snapshot.xsm'", f"'./snap_fissile_{a.fuel}/snapshot.xsm'")
        deck = deck.replace("'./snapshots_padded.xsm'", f"'./snapshots_padded_c3{a.fuel}.xsm'")
        assert f"snap_fissile_{a.fuel}/" in deck and f"_c3{a.fuel}.xsm" in deck
        path = isn.OUT / f"combine_c3{a.fuel}.x2m"
        path.write_text(deck)
        with path.open("rb") as stdin, (isn.OUT / f"combine_c3{a.fuel}.log").open("wb") as log:
            code = subprocess.run([str(isn.DRAGON)], cwd=isn.OUT, stdin=stdin, stdout=log,
                                  stderr=subprocess.STDOUT).returncode
        print("combine exit", code)


if __name__ == "__main__":
    main()
