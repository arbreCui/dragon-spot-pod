#!/usr/bin/env python3
"""DRAGON 2-D radial snapshots of the IRENA axial case: fissile, fertile, plenum (2026-12-02).

Each kind is one copy of the D4-A snapshot procedure SpotD4Snap.c2m (same SAL geometry, 132 regions, six
mixtures, DLIB 370 groups, TONE + MOC TYPE K, solver_eps 2e-6) with only the LIB block changed:

  fissile  unchanged MOX (750 C) -- reproduces D4-A snapshot 2
  fertile  mixture 4 = UO2 of rnr_cc.c2m (N_U5_f, N_U8_f, N_O_f)
  plenum   mixtures 2-5 = sodium (no pin), mixture 6 = EM10 wrapper.  A plenum has no fission, so the
           radial FLUX/SYSTEM/TRACK of this snapshot come from the same lattice with a 1e-6 trace of the MOX
           actinides in mixture 4 (only to give a positive radial flux shape for the archive); the archived
           MICROLIB2 is the pure (trace-free) one.

  python3 irena_snapshots.py prepare|run KIND|combine
Work: validation/artifacts/irena-axial-20261202/snap_<kind>/, archive snapshots.xsm (items 1 fissile, 2 fertile,
3 plenum).
"""
import argparse
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "validation/artifacts/d4a-corrected-material-three-snapshots-detached-20260904"
OUT = ROOT / "validation/artifacts/irena-axial-20261202"
DRAGON = ROOT / "validation/artifacts/d4a-wall-gradient-20261128/runtime_rank3/Dragon"
KINDS = ("fissile", "fertile", "plenum")

FERTILE_ACTINIDES = """    MIX 4 (*COMBUSTIBLE FERTILE UO2*) <<T_comb_K>>
    U5 = U235 <<N_U5_f>> 1
    U8 = U238 <<N_U8_f>> 1
"""
FERTILE_OXYGEN = """    MIX 4 (*COMBUSTIBLE FERTILE UO2*) <<T_comb_K>>
    O = O16 <<N_O_f>> NOEV
"""


def plenum_block(em10, trace):
    lines = ["MICROLIB := LIB: ::", "    EDIT 0", "    NMIX 6", "    CTRA APOL", "    ANIS 3",
             "    MIXS LIB: DRAGON FIL: <<Library>>",
             "    MIX 1 (*SODIUM*) <<T_Na_K>> NOEV", "    Na = Na23 <<N_Na>>"]
    for m in (2, 3, 5):
        lines += [f"    MIX {m} (*SODIUM PLENUM*) <<T_Na_K>> NOEV", f"    Na{m} = Na23 <<N_Na>>"]
    lines += ["    MIX 4 (*SODIUM PLENUM*) <<T_Na_K>> NOEV", "    Na4 = Na23 <<N_Na>>"]
    if trace:
        lines += ["    Pu39 = Pu239 <<N_Pu39_t>>", "    U8 = U238 <<N_U8_t>>"]
    return "\n".join(lines) + "\n" + em10 + ";\n"


def procedure(kind):
    text = (SRC / "SpotD4Snap.c2m").read_text()
    start = text.index("MICROLIB := LIB: ::")
    end = text.index(";\n", text.index("MIX 3 (*GAZ INERTE ENTRE PASTILLE ET GAINE*)")) + 2
    block = text[start:end]
    if kind == "fertile":
        block = re.sub(r"    MIX 4 \(\*COMBUSTIBLE MOX - SINGLE RING\*\).*?(?=\n\n)", FERTILE_ACTINIDES.rstrip("\n"),
                       block, flags=re.S)
        block = block.replace("    MIX 4 (*COMBUSTIBLE MOX*) <<T_comb_K>>\n    O = O16 <<N_O>> NOEV\n", FERTILE_OXYGEN)
        if "N_U5_f" not in block or "N_Pu39" in block or "<<N_O>>" in block:
            raise SystemExit("fertile substitution failed")
    elif kind == "plenum":
        em10 = block[block.index("    MIX 6 (*ACIER EM10 BOITIER*)"):block.index("    MIX 5 (*GAZ INERTE")]
        # TONE numbers resonant groups from 1: with no fuel and no clad, the wrapper steel becomes group 1
        em10 = re.sub(r"(>>|>) 3$", r"\1 1", em10, flags=re.M)
        trace = plenum_block(em10, True)
        pure = plenum_block(em10, False).replace("MICROLIB := LIB:", "MICROLIBP := LIB:")
        block = ("REAL N_Pu39_t := N_Pu39 1.0E-6 * ;\nREAL N_U8_t := N_U8 1.0E-6 * ;\n" + trace + "\n" + pure)
    text = text[:start] + block + text[end:]
    text = text.replace("SpotD4Snap", f"IrenaSnap ({kind})", 1)
    if kind == "plenum":
        text = text.replace("LINKED_LIST MICROLIB TRACK_T ;", "LINKED_LIST MICROLIB MICROLIBP MICROLIB2T TRACK_T ;")
        text = text.replace(
            "MICROLIB2 := TONE: MICROLIB TRACK_T TRACK_T_f ::\n    EDIT 1 MXIT 20 EPS 1.0E-5 TRAN PIJ ;",
            "MICROLIB2T := TONE: MICROLIB TRACK_T TRACK_T_f ::\n    EDIT 1 MXIT 20 EPS 1.0E-5 TRAN PIJ ;\n"
            "MICROLIB2 := TONE: MICROLIBP TRACK_T TRACK_T_f ::\n    EDIT 1 MXIT 20 EPS 1.0E-5 TRAN PIJ ;")
        text = text.replace("SYSTEM := ASM: MICROLIB2 TRACK TRACK_f", "SYSTEM := ASM: MICROLIB2T TRACK TRACK_f")
        text = text.replace("FLUX := FLU: SYSTEM MICROLIB2 TRACK TRACK_f", "FLUX := FLU: SYSTEM MICROLIB2T TRACK TRACK_f")
        text = text.replace("MICROLIB := DELETE: MICROLIB ;", "MICROLIB MICROLIBP MICROLIB2T := DELETE: MICROLIB MICROLIBP MICROLIB2T ;")
        if text.count("MICROLIB2T") < 4:
            raise SystemExit("plenum substitution failed")
    return text


DECK = """SEQ_ASCII glow_rnr :: FILE './geometry.dat' ;
SEQ_BINARY TRACK_f ;
XSM_FILE SNAP_ARCH :: FILE './snapshot.xsm' ;
LINKED_LIST TRACK MICROLIB2 SYSTEM FLUX SNAP ;
MODULE BACKUP: DELETE: END: ;
PROCEDURE IrenaSnap rnr_cc rnr_interpol ;
REAL solver_eps := 2.0E-6 ;
ECHO "IRENA-SNAPSHOT-STATE" "{kind}" ;
MICROLIB2 SYSTEM FLUX TRACK TRACK_f := IrenaSnap glow_rnr ::
  750.0 620.0 475.0 <<solver_eps>> ;
SNAP := BACKUP: TRACK :: LIST 1 ITEM 1 ;
SNAP := BACKUP: SNAP MICROLIB2 :: ITEM 1 ;
SNAP := BACKUP: SNAP SYSTEM :: ITEM 1 ;
SNAP := BACKUP: SNAP FLUX :: ITEM 1 ;
SNAP_ARCH := SNAP ;
ECHO "IRENA-SNAPSHOT-COMPLETE" "{kind}" ;
END: ;
QUIT "LIST" .
"""

COMBINE = """XSM_FILE A1 :: FILE './snap_fissile/snapshot.xsm' ;
XSM_FILE A2 :: FILE './snap_fertile/snapshot.xsm' ;
XSM_FILE A3 :: FILE './snap_plenum/snapshot.xsm' ;
XSM_FILE P2 :: FILE './pad_fertile/microlib2.xsm' ;
XSM_FILE P3 :: FILE './pad_plenum/microlib2.xsm' ;
XSM_FILE ARCH :: FILE './snapshots_padded.xsm' ;
LINKED_LIST SNAP TRACK MICROLIB2 SYSTEM FLUX ;
MODULE BACKUP: RECOVER: DELETE: END: ;
{body}
ARCH := SNAP ;
ECHO "IRENA-SNAPSHOT-ARCHIVE-COMPLETE" ;
END: ;
QUIT "LIST" .
"""


PAD = ["Pu38 = Pu238", "Pu39 = Pu239", "Pu40 = Pu240", "Pu41 = Pu241", "Pu42 = Pu242", "Am = Am241"]


def padded_libonly(kind):
    """LIB + TONE only, with the missing MOX actinides at zero density so that every snapshot carries the same
    eight fission components (SPOLIB requires it).  Self-shielded cross sections are unchanged; FLUX, SYSTEM and
    TRACK of the archive stay those of the full snapshot run."""
    text = procedure(kind)
    if kind == "fertile":
        text = text.replace("    U8 = U238 <<N_U8_f>> 1\n", "    U8 = U238 <<N_U8_f>> 1\n" + "".join(f"    {p} 1.0E-12\n" for p in PAD))
    else:
        pure = text.index("MICROLIBP := LIB:")
        head, tail = text[:pure], text[pure:]
        # 1e-12 /(b cm), not 0: SPOLIB needs the same records in every snapshot (NFTOT, N4N, N2A from O16);
        # macroscopic effect ~1e-11
        tail = tail.replace("    Na4 = Na23 <<N_Na>>\n", "    Na4 = Na23 <<N_Na>>\n    O = O16 1.0E-12\n    U5 = U235 1.0E-12\n    U8 = U238 1.0E-12\n"
                            + "".join(f"    {p} 1.0E-12\n" for p in PAD), 1)
        text = head + tail
    text = re.sub(r"PARAMETER  MICROLIB2 SYSTEM FLUX TRACK TRACK_f glow ::.*?; ;\n",
                  "PARAMETER  MICROLIB2 glow ::\n  ::: LINKED_LIST MICROLIB2 ;\n  ::: SEQ_ASCII   glow ; ;\n", text, flags=re.S)
    cut0 = text.index("* Step 2:")
    cut1 = text.index("MICROLIB := DELETE:") if kind == "fertile" else text.index("MICROLIB MICROLIBP MICROLIB2T := DELETE:")
    text = text[:cut0] + text[cut1:]
    if text.count(" 0.0\n") + text.count(" 1.0E-12\n") < 6:
        raise SystemExit("padding failed")
    return text


PAD_DECK = """SEQ_ASCII glow_rnr :: FILE './geometry.dat' ;
XSM_FILE LIB_ARCH :: FILE './microlib2.xsm' ;
LINKED_LIST MICROLIB2 ;
MODULE END: ;
PROCEDURE IrenaSnap rnr_cc rnr_interpol ;
MICROLIB2 := IrenaSnap glow_rnr :: 750.0 620.0 475.0 2.0E-6 ;
LIB_ARCH := MICROLIB2 ;
ECHO "IRENA-PADDED-LIB-COMPLETE" ;
END: ;
QUIT "LIST" .
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step", choices=("prepare", "run", "combine", "pad"))
    ap.add_argument("kind", nargs="?")
    a = ap.parse_args()
    if a.step == "prepare":
        for kind in KINDS:
            w = OUT / f"snap_{kind}"
            w.mkdir(parents=True, exist_ok=False)
            (w / "IrenaSnap.c2m").write_text(procedure(kind))
            (w / "snap.x2m").write_text(DECK.format(kind=kind))
            for name in ("geometry.dat", "rnr_cc.c2m", "rnr_interpol.c2m"):
                (w / name).write_bytes((SRC / name).read_bytes())
            os.symlink((SRC / "DLIB8R1_370").resolve(strict=True), w / "DLIB8R1_370")
    elif a.step == "pad":
        w = OUT / f"pad_{a.kind}"
        w.mkdir(parents=True, exist_ok=False)
        (w / "IrenaSnap.c2m").write_text(padded_libonly(a.kind))
        (w / "pad.x2m").write_text(PAD_DECK)
        for name in ("geometry.dat", "rnr_cc.c2m", "rnr_interpol.c2m"):
            (w / name).write_bytes((SRC / name).read_bytes())
        os.symlink((SRC / "DLIB8R1_370").resolve(strict=True), w / "DLIB8R1_370")
        with (w / "pad.x2m").open("rb") as stdin, (w / "pad.log").open("xb") as log:
            code = subprocess.run([str(DRAGON)], cwd=w, stdin=stdin, stdout=log, stderr=subprocess.STDOUT,
                                  env=dict(os.environ, OMP_NUM_THREADS="1")).returncode
        print(a.kind, "pad exit", code)
    elif a.step == "run":
        w = OUT / f"snap_{a.kind}"
        env = dict(os.environ, OMP_NUM_THREADS="1", GFORTRAN_UNBUFFERED_ALL="y")
        with (w / "snap.x2m").open("rb") as stdin, (w / "snap.log").open("xb") as log:
            code = subprocess.run([str(DRAGON)], cwd=w, stdin=stdin, stdout=log, stderr=subprocess.STDOUT, env=env).returncode
        print(a.kind, "exit", code)
    else:
        body = []
        for i in (1, 2, 3):
            for obj in ("TRACK", "MICROLIB2", "SYSTEM", "FLUX"):
                body.append(f"{obj} := RECOVER: A{i} :: ITEM 1 ;")
            if i > 1:
                body.append(f"MICROLIB2 := DELETE: MICROLIB2 ;")
                body.append(f"MICROLIB2 := P{i} ;")
            for obj in ("TRACK", "MICROLIB2", "SYSTEM", "FLUX"):
                body.append(f"SNAP := BACKUP: TRACK :: LIST 3 ITEM 1 ;" if (i, obj) == (1, "TRACK")
                            else f"SNAP := BACKUP: SNAP {obj} :: ITEM {i} ;")
            body.append("TRACK MICROLIB2 SYSTEM FLUX := DELETE: TRACK MICROLIB2 SYSTEM FLUX ;")
        (OUT / "combine_padded.x2m").write_text(COMBINE.format(body="\n".join(body)))
        with (OUT / "combine_padded.x2m").open("rb") as stdin, (OUT / "combine_padded.log").open("wb") as log:
            code = subprocess.run([str(DRAGON)], cwd=OUT, stdin=stdin, stdout=log, stderr=subprocess.STDOUT).returncode
        print("combine exit", code)


if __name__ == "__main__":
    main()
