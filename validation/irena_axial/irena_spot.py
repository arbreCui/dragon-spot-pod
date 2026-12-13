#!/usr/bin/env python3
"""SPOT (Fortran, D4-A rank-3 main-line runtime) on the IRENA axial case (2026-12-02).

  macro   build macro.xsm (SPOLIB on the IRENA snapshot archive)
  run LABEL --dz DZ --basis-txt B --action A --wall W [--eps 2e-6]
          SPOT frozen-radial axial eigenvalue: GEO CAR1D over 155 cm, MIX = snapshot index per layer
          (1 fissile, 2 fertile, 3 plenum), SPOT SN8 SCAT3, ASM SPOD <rank> with the opt-in basis file, projected
          radial action, wall factor and the D4-A wall-P1 geometry; FLU TYPE K; SPOGBAL/SPOSTATE/SPORATE.
Work: validation/artifacts/irena-axial-20261202/spot_<LABEL>/
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import irena_mg as im  # noqa: E402

OUT = im.OUT
RUNTIME = im.OUT / "runtime_irena_nz/Dragon/Dragon"   # main-line rank-3 runtime, any height, any zone count (built from SPOT1P64_irena.f90, now src/SPOT1P64.f90)
WALL_P1 = im.ROOT / "validation/artifacts/d4a-wall-p1-20261121/wall_p1.dat"

MACRO_DECK = """XSM_FILE SNAP :: FILE './snapshots.xsm' ;
XSM_FILE MAC_OUT :: FILE './macro.xsm' ;
LINKED_LIST MAC ;
MODULE SPOLIB: END: ;
MAC := SPOLIB: SNAP :: ;
MAC_OUT := MAC ;
ECHO "IRENA-MACRO-COMPLETE" ;
END: ;
QUIT "LIST" .
"""

DECK = """XSM_FILE SNAP :: FILE './snapshots.xsm' ;
XSM_FILE MAC :: FILE './macro.xsm' ;
XSM_FILE AX_OUT :: FILE './axial.xsm' ;
XSM_FILE TRK_OUT :: FILE './track.xsm' ;
LINKED_LIST GEOM TRK SYS AX ;
MODULE GEO: SPOT: ASM: FLU: SPOGBAL: SPOSTATE: SPORATE: GREP: END: ;
REAL solver_eps := {eps} ;
GEOM := GEO: :: CAR1D {nz}
  X- VOID X+ VOID
  MESHX
{mesh}
  MIX
{mix}
;
TRK := SPOT: GEOM SNAP ::
  EDIT 1 MAXR 2500 TITL 'IRENA axial case'
  ALLG DIAM 0 SN 8 SCAT 3 ;
SYS := ASM: MAC TRK SNAP :: EDIT 1 SPOD {rank} ;
AX := FLU: MAC TRK SYS ::
  EDIT 1 TYPE K EXTE 2000 <<solver_eps>> REBA OFF ACCE 3 3
  UNKT <<solver_eps>> THER <<solver_eps>> ;
REAL kflu ;
GREP: AX :: GETVAL 'K-EFFECTIVE' 1 >>kflu<< ;
ECHO "IRENA-SPOT-K" kflu ;
AX_OUT := AX ;
TRK_OUT := TRK ;
* SPOSTATE refuses small negative rank-3 reconstructions (plenum, fast groups); the FLU state is kept as is.
AX := SPOGBAL: AX TRK SYS MAC :: ;
ECHO "IRENA-SPOT-COMPLETE" ;
END: ;
QUIT "LIST" .
"""


def rows(values, per):
    return "\n".join("  " + " ".join(values[i:i + per]) for i in range(0, len(values), per))


def dragon(work, deck, env=None, log="run.log"):
    (work / "deck.x2m").write_text(deck)
    t0 = time.time()
    with (work / "deck.x2m").open("rb") as stdin, (work / log).open("xb") as out:
        code = subprocess.run([str(RUNTIME)], cwd=work, stdin=stdin, stdout=out, stderr=subprocess.STDOUT,
                              env=dict(os.environ, OMP_NUM_THREADS="1", GFORTRAN_UNBUFFERED_ALL="y", **(env or {}))).returncode
    return code, time.time() - t0


def fields(label):
    """Region-layer nu-fission production of a SPOT solution (FLUX64 of SPOSTATE, KEYFLX$ANIS of the axial track)."""
    import numpy as np
    from d4a_map9_leakage import _open_xsm, list_handles, read_array
    work = OUT / f"spot{im.SUFFIX}_{label}"
    res = json.loads((work / "result.json").read_text())
    height, snap, axial, _ = im.layering(res["dz"])
    nz = len(height)
    with _open_xsm(work / "track.xsm") as x:
        key = read_array(x, x.root, "KEYFLX$ANIS", (3, im.NR, nz), 1) - 1
    with _open_xsm(work / "axial.xsm") as x:
        k = res["k"]
        phi = np.stack([np.frombuffer(x.read(o, n), "<f4" if kd == 2 else "<f8")[key[0]].astype(float)
                        for o, n, kd in list_handles(x, x.root, "FLUX", im.NG)])
    total, scatter, fission, _ = im.read_macro(OUT / f"macro{im.SUFFIX}/macro.xsm")
    mats = 6 * snap[None, :] + im.d4a_mix2d()[:, None]
    nusig = fission.sum(axis=2)                                       # (M, G) total emission per incident group
    area = None
    from d4a_group1_fixed_source import load_group1
    from d4a_white_radial_response import SERIES
    area = load_group1(SERIES / "map20").area
    prod = np.einsum("grz,rzg->rz", phi, nusig[mats]) * area[:, None] * height[None, :]
    tot = prod.sum()
    out = dict(label=label, k=k, dz=res["dz"], layer_nufission_share=(prod.sum(axis=0) / tot).tolist(),
               negative_flux_fraction=float((phi < 0).mean()), min_over_max=float(phi.min() / phi.max()))
    (work / "fields.json").write_text(json.dumps(out, indent=1) + "\n")
    np.savez(work / "fields.npz", region_layer=prod / tot, phi=phi)
    print(json.dumps(dict(k=k, zone={n: float((prod.sum(axis=0) / tot)[axial == i].sum()) for i, (n, *_r) in enumerate(im.ZONES)})))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step", choices=("macro", "run", "fields"))
    ap.add_argument("label", nargs="?")
    ap.add_argument("--dz", type=float, default=2.5)
    ap.add_argument("--basis-txt")
    ap.add_argument("--rank", type=int, default=3)
    ap.add_argument("--action")
    ap.add_argument("--wall")
    ap.add_argument("--eps", default="2.0E-6")
    a = ap.parse_args()
    if a.step == "macro":
        work = OUT / f"macro{im.SUFFIX}"
        work.mkdir()
        os.symlink(OUT / f"snapshots_padded{im.SUFFIX}.xsm", work / "snapshots.xsm")
        print(dragon(work, MACRO_DECK))
        return
    if a.step == "fields":
        return fields(a.label)
    work = OUT / f"spot{im.SUFFIX}_{a.label}"
    work.mkdir()
    for name, src in (("snapshots.xsm", OUT / f"snapshots_padded{im.SUFFIX}.xsm"), ("macro.xsm", OUT / f"macro{im.SUFFIX}/macro.xsm")):
        os.symlink(src.resolve(strict=True), work / name)
    height, snap, _, _ = im.layering(a.dz)
    mesh = [f"{i * a.dz:.8E}" for i in range(len(height) + 1)]
    mix = [str(s + 1) for s in snap]
    env = dict(SPOT_D4A_WALL_P1=str(WALL_P1.resolve(strict=True)))
    for name, value in (("SPOT_POD_BASIS_FILE", a.basis_txt), ("SPOT_D4A_RADIAL_ACTION", a.action),
                        ("SPOT_D4A_WALL_FACTOR", a.wall)):
        if value:
            env[name] = str(Path(value).resolve(strict=True))
    code, sec = dragon(work, DECK.format(eps=a.eps, nz=len(height), mesh=rows(mesh, 5), mix=rows(mix, 20), rank=a.rank), env)
    text = (work / "run.log").read_text(errors="replace")
    m = re.findall(r"IRENA-SPOT-K\s+([0-9.Ee+-]+)", text)
    res = dict(label=a.label, exit=code, seconds=sec, k=float(m[-1]) if m else None, env=env, dz=a.dz, rank=a.rank)
    (work / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res))


if __name__ == "__main__":
    main()
