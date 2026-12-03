#!/usr/bin/env python3
"""DRAGON radial snapshots of the IRENA non-fuel axial structures (2026-12-03): LS, US, PNS.

Same procedure as the plenum snapshot of irena_snapshots.py (SAL 132 regions, TONE, MOC TYPE K, the radial flux
from a lattice with a 1e-6 MOX trace in mixture 4), with the LIB blocks written from the exact OpenMC materials of
irena_full_ce.py (trunc layout), so CE and DRAGON number densities are identical:
  LS, US   pins whose interior (mixtures 3, 4, 5) is the axially smeared AIM1 / He mixture; clad, Na, EM10 as usual
  PNS      mixtures 1-5 the B4C / EM10 / Na mixture (inside the wrapper and the outer gap), mixture 6 the wrapper
The archived MICROLIB2 carries 1e-12 MOX actinides + O16 in mixture 4 so that SPOLIB finds the same records in
every snapshot.

  python3 irena_snapshots_struct.py prepare|run KIND
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "d4_reference"))
import irena_snapshots as isn  # noqa: E402

KINDS = ("LS", "US", "PNS")
ACT = ["U235", "U238", "Pu238", "Pu239", "Pu240", "Pu241", "Pu242", "Am241"]


def materials(kind):
    """{mix: (openmc material, temperature K)} for SAL mixtures 1..6."""
    import openmc  # noqa: F401
    import build_d4a_ce_reference as d4
    import irena_full_ce as fc
    base = d4.load_audited_base(d4.DEFAULT_BASE.resolve())
    zones = {z[0]: z for z in fc.TRUNC}
    model, _, _, _, _ = fc.build(base, "trunc", dict(particles=10, inactive=1, batches=2, seed=1, threads=1))
    mats = {m.name: m for m in model.materials}
    pre = f"{kind}_"
    na, em10, clad = mats[pre + "COOLANT_Na"], mats[pre + "BOX_EM10"], mats.get(pre + "CLAD_AIM1")
    tna, tclad = fc.TNA, fc.TCLAD
    if kind == "PNS":
        mix = mats[pre + "PNS_INSIDE"]
        return {1: (mix, tna), 2: (mix, tna), 3: (mix, tna), 4: (mix, tna), 5: (mix, tna), 6: (em10, tna)}
    interior = mats[pre + "PIN_INTERIOR"]
    return {1: (na, tna), 2: (clad, tclad), 3: (interior, tclad), 4: (interior, tclad), 5: (interior, tclad), 6: (em10, tna)}


def mox_trace(scale):
    import build_d4a_ce_reference as d4
    base = d4.load_audited_base(d4.DEFAULT_BASE.resolve())
    v = d4.material_numbers(base, 750.0)
    return [(n, v[k] * scale) for n, k in zip(ACT, ("N_U5", "N_U8", "N_Pu38", "N_Pu39", "N_Pu40", "N_Pu41", "N_Pu42", "N_Am"))]


def lib_block(name, mixes, extra4):
    lines = [f"{name} := LIB: ::", "    EDIT 0", "    NMIX 6", "    CTRA APOL", "    ANIS 3",
             "    MIXS LIB: DRAGON FIL: <<Library>>"]
    for mix in range(1, 7):
        mat, temp = mixes[mix]
        lines.append(f"    MIX {mix} {temp:.2f} NOEV")
        steel_flag = 2 if mix == 6 else 1
        for nuc, dens in sorted(mat.get_nuclide_atom_densities().items()):
            flag = f" {steel_flag}" if nuc[:2] in ("Fe", "Cr", "Ni", "Mn", "Mo", "Si", "Ti") else ""
            lines.append(f"    {nuc}_{mix} = '{nuc}' {dens:.9E}{flag}")
        if mix == 4:
            for nuc, dens in extra4:
                lines.append(f"    {nuc}_t = '{nuc}' {dens:.9E}")
    return "\n".join(lines) + "\n;\n"


def procedure(kind):
    text = (isn.OUT / "snap_plenum/IrenaSnap.c2m").read_text()
    start = text.index("REAL N_Pu39_t")
    end = text.index("\n;\n", text.index("MICROLIBP := LIB:")) + 3
    mixes = materials(kind)
    trace = lib_block("MICROLIB", mixes, mox_trace(1e-6))
    pure = lib_block("MICROLIBP", mixes, [(n, 1e-12) for n in ACT] + [("O16", 1e-12)])
    out = text[:start] + trace + "\n" + pure + text[end:]
    return out.replace("IrenaSnap (plenum)", f"IrenaSnap ({kind})", 1)


def combine():
    """snapshots_padded_trunc.xsm: 1 fissile, 2 fertile, 3 plenum (as in snapshots_padded.xsm), 4 LS, 5 US, 6 PNS."""
    src = [("snap_fissile/snapshot.xsm", None), ("snap_fertile/snapshot.xsm", "pad_fertile/microlib2.xsm"),
           ("snap_plenum/snapshot.xsm", "pad_plenum/microlib2.xsm")] + [(f"snap_{k}/snapshot.xsm", None) for k in KINDS]
    lines = []
    for i, (snap, pad) in enumerate(src, start=1):
        lines.append(f"XSM_FILE A{i} :: FILE './{snap}' ;")
        if pad:
            lines.append(f"XSM_FILE P{i} :: FILE './{pad}' ;")
    lines += ["XSM_FILE ARCH :: FILE './snapshots_padded_trunc.xsm' ;", "LINKED_LIST SNAP TRACK MICROLIB2 SYSTEM FLUX ;",
              "MODULE BACKUP: RECOVER: DELETE: END: ;"]
    for i, (snap, pad) in enumerate(src, start=1):
        for obj in ("TRACK", "MICROLIB2", "SYSTEM", "FLUX"):
            lines.append(f"{obj} := RECOVER: A{i} :: ITEM 1 ;")
        if pad:
            lines += ["MICROLIB2 := DELETE: MICROLIB2 ;", f"MICROLIB2 := P{i} ;"]
        for obj in ("TRACK", "MICROLIB2", "SYSTEM", "FLUX"):
            lines.append(f"SNAP := BACKUP: TRACK :: LIST {len(src)} ITEM 1 ;" if (i, obj) == (1, "TRACK")
                         else f"SNAP := BACKUP: SNAP {obj} :: ITEM {i} ;")
        lines.append("TRACK MICROLIB2 SYSTEM FLUX := DELETE: TRACK MICROLIB2 SYSTEM FLUX ;")
    lines += ["ARCH := SNAP ;", 'ECHO "IRENA-TRUNC-ARCHIVE-COMPLETE" ;', "END: ;", 'QUIT "LIST" .', ""]
    deck = isn.OUT / "combine_trunc.x2m"
    deck.write_text("\n".join(lines))
    with deck.open("rb") as stdin, (isn.OUT / "combine_trunc.log").open("wb") as log:
        print("combine exit", subprocess.run([str(isn.DRAGON)], cwd=isn.OUT, stdin=stdin, stdout=log, stderr=subprocess.STDOUT).returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step", choices=("prepare", "run", "combine"))
    ap.add_argument("kind", nargs="?")
    a = ap.parse_args()
    if a.step == "combine":
        return combine()
    kinds = KINDS if a.step == "prepare" else (a.kind,)
    for kind in kinds:
        w = isn.OUT / f"snap_{kind}"
        if a.step == "prepare":
            w.mkdir(parents=True, exist_ok=False)
            (w / "IrenaSnap.c2m").write_text(procedure(kind))
            (w / "snap.x2m").write_text(isn.DECK.format(kind=kind))
            for name in ("geometry.dat", "rnr_cc.c2m", "rnr_interpol.c2m"):
                (w / name).write_bytes((isn.SRC / name).read_bytes())
            os.symlink((isn.SRC / "DLIB8R1_370").resolve(strict=True), w / "DLIB8R1_370")
        else:
            env = dict(os.environ, OMP_NUM_THREADS="1", GFORTRAN_UNBUFFERED_ALL="y")
            with (w / "snap.x2m").open("rb") as stdin, (w / "snap.log").open("xb") as log:
                code = subprocess.run([str(isn.DRAGON)], cwd=w, stdin=stdin, stdout=log, stderr=subprocess.STDOUT, env=env).returncode
            print(kind, "exit", code)


if __name__ == "__main__":
    main()
