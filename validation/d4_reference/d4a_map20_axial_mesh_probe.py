"""Frozen-radial axial mesh probe on the converged D4-A production state (wall-P1 series, CLOSED/20).

Radial input: the candidate radial state of one further cached radial step from CLOSED/20
(d4a-wall-p1-20261121/map21_mesh_probe_radial; CLOSED snapshots carry no QFISS).  Same construction as validation/iterative/d4a_axial_mesh_probe.x2m (and the 2026-09-28 map-6 12/24
comparison): GEO CAR1D NZ over 150 cm with three 50 cm physical zones, SPOT tracking SN8 SCAT3, ASM
SPOD 2 FIXB on the CLOSED/20 snapshots and basis, FLU TYPE K with the production tolerances, using the
map-20 runtime and its white-wall P1 input (SPOT_D4A_WALL_P1).  Only the axial mesh changes; the radial
state is frozen, so this is a mesh sensitivity of the axial half, not a coupled mesh convergence.

  python3 d4a_map20_axial_mesh_probe.py NZ [--cap 3600] [--eps 2e-6]
Output: validation/artifacts/d4a-map20-axial-mesh-20261127/nz<NZ>/ and nz<NZ>.json
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
SERIES = ROOT / "validation/artifacts/d4a-wall-p1-20261121"
MAP = SERIES / "map20"
OUT = ROOT / "validation/artifacts/d4a-map20-axial-mesh-20261127"
CE_K = 1.303084888393
RANK3 = ROOT / "validation/artifacts/d4a-wall-gradient-20261128"   # rank-3 main-line inputs and runtime_rank3

DECK = """XSM_FILE SNAP :: FILE './radial.xsm' ;
XSM_FILE BASIS :: FILE './basis.xsm' ;
XSM_FILE MAC :: FILE './macro.xsm' ;
XSM_FILE AX_OUT :: FILE './axial.xsm' ;
XSM_FILE SYS_OUT :: FILE './system.xsm' ;
XSM_FILE TRK_OUT :: FILE './track.xsm' ;
LINKED_LIST GEOM TRK SYS AX ;
MODULE GEO: SPOT: ASM: FLU: SPOGBAL: SPOSTATE: SPORATE: GREP: END: ;
DOUBLE keff ;
REAL solver_eps := {eps} ;
GEOM := GEO: :: CAR1D {nz}
  X- VOID X+ VOID
  MESHX
{mesh}
  MIX
{mix}
;
TRK := SPOT: GEOM SNAP ::
  EDIT 1 MAXR 2500 TITL 'D4-A map20 frozen-radial axial mesh probe'
  ALLG DIAM 0 SN 8 SCAT 3 ;
{asm}
AX := FLU: MAC TRK SYS ::
  EDIT 1 TYPE K EXTE 500 <<solver_eps>> REBA OFF ACCE 3 3
  UNKT <<solver_eps>> THER <<solver_eps>> ;
AX := SPOGBAL: AX TRK SYS MAC :: ;
AX := SPOSTATE: AX TRK SYS MAC :: ;
GREP: AX :: GETVAL 'SPOT-X-KEFF' 1 >>keff<< ;
ECHO "D4A-MAP20-MESH-K" keff ;
SPORATE: AX TRK MAC ;
AX_OUT := AX ;
SYS_OUT := SYS ;
TRK_OUT := TRK ;
ECHO "D4A-MAP20-MESH-PROBE-COMPLETE" ;
END: ;
QUIT "LIST" .
"""


def rows(values, per):
    return "\n".join("  " + " ".join(values[i:i + per]) for i in range(0, len(values), per))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("nz", type=int)
    ap.add_argument("--cap", type=float, default=3600)
    ap.add_argument("--rss-cap-gib", type=float, default=3.5)
    ap.add_argument("--eps", default="2.0E-6")
    ap.add_argument("--label", default="")
    ap.add_argument("--basis", default="rank3",
                    help="rank3 (main line since 2026-12-02: SPOD 3 with the {b1, odd shape, constant} basis, rank-3 projected radial "
                         "action and rank-3 coupled wall factor, runtime_rank3), fixb2 (previous production: SPOD 2 FIXB on the "
                         "reference basis) or spodN (rank N from the radial snapshots, no FIXB)")
    ap.add_argument("--runtime", type=Path, default=None, help="default: runtime_rank3 for rank3, the map-20 runtime otherwise")
    a = ap.parse_args()
    rank3_env = {}
    if a.basis == "rank3fixb":
        # 2026-12-02 test: the same rank-3 trial space through the standard FIXB path (basis object = the ASM system
        # written by a rank3 run), as needed by the coupled Picard chain; no SPOT_POD_BASIS_FILE
        for name, fname in (("SPOT_D4A_RADIAL_ACTION", "projected_action_rank3_b1_odd_const.txt"),
                            ("SPOT_D4A_WALL_FACTOR", "wall_factor_chain_rank3_b1_odd_const_coupled.txt")):
            rank3_env[name] = str((RANK3 / fname).resolve(strict=True))
    if a.basis == "rank3":
        # 2026-12-02 D4-A main line: the three opt-in inputs built by d4a_rank3_build.py
        for name, fname in (("SPOT_POD_BASIS_FILE", "basis_rank3_b1_odd_const.txt"),
                            ("SPOT_D4A_RADIAL_ACTION", "projected_action_rank3_b1_odd_const.txt"),
                            ("SPOT_D4A_WALL_FACTOR", "wall_factor_chain_rank3_b1_odd_const_coupled.txt")):
            rank3_env[name] = str((RANK3 / fname).resolve(strict=True))
    if a.runtime is None:
        a.runtime = RANK3 / "runtime_rank3/Dragon" if a.basis.startswith("rank3") else SERIES / "runtime/Dragon"
    if a.nz % 3:
        raise SystemExit("NZ must be a multiple of 3")
    work = OUT / f"nz{a.nz}{a.label}"
    work.mkdir(parents=True, exist_ok=False)
    basis_obj = RANK3 / "basis_rank3_object.xsm" if a.basis == "rank3fixb" else MAP / "basis_reference.xsm"
    for name, src in (("radial.xsm", SERIES / "map21_mesh_probe_radial/candidate_radial.xsm"), ("basis.xsm", basis_obj),
                      ("macro.xsm", MAP / "initial_axial_macrolib.xsm")):
        os.symlink(src.resolve(strict=True), work / name)
    dz = 150.0 / a.nz
    mesh = [f"{i * dz:.8E}" for i in range(a.nz + 1)]
    mix = [str(1 + (3 * i) // a.nz) for i in range(a.nz)]
    asm = ("SYS := ASM: MAC TRK SNAP BASIS :: EDIT 1 SPOD 2 FIXB ;" if a.basis == "fixb2"
           else "SYS := ASM: MAC TRK SNAP :: EDIT 1 SPOD 3 ;" if a.basis == "rank3"
           else "SYS := ASM: MAC TRK SNAP BASIS :: EDIT 1 SPOD 3 FIXB ;" if a.basis == "rank3fixb"
           else f"SYS := ASM: MAC TRK SNAP :: EDIT 1 SPOD {int(a.basis[4:])} ;")
    (work / "probe.x2m").write_text(DECK.format(eps=a.eps, nz=a.nz, mesh=rows(mesh, 5), mix=rows(mix, 12), asm=asm))
    env = dict(os.environ, OMP_NUM_THREADS="1", GFORTRAN_UNBUFFERED_ALL="y",
               SPOT_D4A_WALL_P1=str((SERIES / "wall_p1.dat").resolve()), **rank3_env)
    t0, peak, code = time.monotonic(), 0, None
    with (work / "probe.x2m").open("rb") as stdin, (work / "probe.log").open("xb") as out:
        proc = subprocess.Popen([str(a.runtime.resolve(strict=True))], cwd=work, stdin=stdin, stdout=out,
                                stderr=subprocess.STDOUT, env=env, start_new_session=True)
        while True:
            try:
                code = proc.wait(timeout=3)
                break
            except subprocess.TimeoutExpired:
                rss = subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)], capture_output=True, text=True).stdout
                peak = max(peak, 1024 * int(rss.strip() or 0))
                if time.monotonic() - t0 > a.cap or peak > a.rss_cap_gib * 2**30:
                    os.killpg(proc.pid, 15)
                    proc.wait()
                    code = "killed"
                    break
    text = (work / "probe.log").read_text(errors="replace")
    res = dict(runtime=str(a.runtime), basis=a.basis, rank3_inputs=rank3_env, nz=a.nz, dz_cm=dz, eps=a.eps, exit=code, seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20,
               normal_end="normal end of execution" in text.lower())
    m = re.findall(r"D4A-MAP20-MESH-K\s+([0-9.Ee+-]+)", text)
    if m:
        k = float(m[-1])
        res.update(keff=k, pcm_vs_ce=1e5 * (1 / CE_K - 1 / k))
    t = re.findall(r"FLU2DR-TERM OUTER-GATE=(\w+) IEXTF=\s*(\d+)", text)
    if t:
        res.update(outer_gate=t[-1][0], outers=int(t[-1][1]))
    res["wall_p1_confirmed"] = "WALL" in text and "P1" in text
    fr = re.findall(r"SPORATE.*?FRACTION.*", text)
    res["sporate_lines"] = fr[:6]
    (OUT / f"nz{a.nz}{a.label}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
