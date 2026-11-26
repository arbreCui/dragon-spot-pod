"""A1-B2-A3 (ABA) axial-mesh control on the factory route: same case_setup / white_tracking / FLU as
validation/artifacts/aba-picard-unqualified-20261126/bootstrap, but with NZ uniform axial cells.

  setup  NZ   case_setup (CAR1D NZ, 150/NZ cm) with the factory Dragon, then the factory
              white_tracking host marks the track.  Seconds.
  solve  NZ   cold FLU (same options as bootstrap_axial, without SPOLEAK), wall/RSS capped.
Output: validation/artifacts/a1b2a3-residual-20261126/factory_nz<NZ>/ and factory_nz<NZ>.json.
Factory inputs are linked or copied, never written.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "validation/artifacts"
FACTORY = ART / "axial-material-production-qualified-AB-source-factor-20261006"
ABA = ART / "aba-picard-unqualified-20261126"
OUT = ART / "a1b2a3-residual-20261126"
DRAGON = FACTORY / "runtime/Dragon"
WHITE = ABA / "host/white_tracking"
# same library binding as validation/axial_material/aba_picard_unqualified.py
LIBS = Path(os.environ.get("SPOT_TOOLS_ROOT", ROOT.parent / "_tools")) / "envs/fortran-build/lib"

SOLVE = """XSM_FILE TRACK_AX :: FILE './initial_axial_track.xsm' ;
XSM_FILE MACROLIB3 :: FILE './initial_axial_macrolib.xsm' ;
XSM_FILE SYSTEM_NEXT :: FILE './initial_system.xsm' ;
XSM_FILE AX_OUT :: FILE './ax_current.xsm' ;
LINKED_LIST AX_CURRENT ;
MODULE FLU: SPOGBAL: END: ;
AX_CURRENT := FLU: MACROLIB3 TRACK_AX SYSTEM_NEXT ::
  EDIT 1 TYPE K B1 SIGS EXTE 500 5.00000000E-08 REBA OFF
  ACCE 3 0
  UNKT 5.00000000E-08 THER 740 5.00000000E-08 ;
AX_CURRENT := SPOGBAL: AX_CURRENT TRACK_AX SYSTEM_NEXT MACROLIB3 :: ;
AX_OUT := AX_CURRENT ;
ECHO "AXMAT-MESH-CONTROL-AXIAL-COMPLETE" ;
END: ;
QUIT "LIST" .
"""


def case_setup(nz, fresh_basis=False):
    text = (FACTORY / "decks/case_setup.x2m").read_text()
    start, end = text.index("GEOM_AX := GEO: :: CAR1D 48"), text.index("TRACK_AX := SPOT:")
    dz = 150.0 / nz
    mesh = [f"{i * dz:.8E}" for i in range(nz + 1)]
    mix = [str(1 + (3 * i) // nz) for i in range(nz)]
    rows = lambda v: "\n".join("  " + " ".join(v[i:i + 5 if v is mesh else i + 12]) for i in range(0, len(v), 5 if v is mesh else 12))
    geo = f"GEOM_AX := GEO: :: CAR1D {nz}\n  X- VOID X+ VOID\n  MESHX\n{rows(mesh)}\n  MIX\n{rows(mix)}\n;\n"
    text = text[:start] + geo + text[end:]
    if nz != 48 or fresh_basis:
        # The October factory SPOASM requires the FIXB basis object to match the axial
        # extent, so off-48 meshes recompute the rank-1 basis from the same snapshots:
        # case_snapshots (aba_snapshots.xsm) is byte-identical to the training archive
        # that produced common_basis.xsm, and the basis is radial.
        old = "SYSTEM_NEXT := ASM: MACROLIB3 TRACK_AX SNAP BASIS_REF ::\n  EDIT 1 SPOD 1 FIXB ;"
        assert text.count(old) == 1
        text = text.replace(old, "SYSTEM_NEXT := ASM: MACROLIB3 TRACK_AX SNAP ::\n  EDIT 1 SPOD 1 ;")
    return text


def run(cmd, work, log, cap, rss_cap, stdin=None, env=None):
    t0, peak = time.monotonic(), 0
    with (work / log).open("xb") as out:
        proc = subprocess.Popen(cmd, cwd=work, stdin=stdin, stdout=out, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
        while True:
            try:
                code = proc.wait(timeout=3)
                break
            except subprocess.TimeoutExpired:
                rss = subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)], capture_output=True, text=True).stdout
                peak = max(peak, 1024 * int(rss.strip() or 0))
                if time.monotonic() - t0 > cap or peak > rss_cap:
                    os.killpg(proc.pid, 15)
                    proc.wait()
                    raise RuntimeError(f"{log}: stopped after {time.monotonic() - t0:.0f} s, peak RSS "
                                       f"{peak / 2**20:.0f} MiB ({'wall' if peak <= rss_cap else 'RSS'} limit)")
    if code:
        raise RuntimeError(f"{log}: exit {code}")
    return dict(seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["setup", "solve"])
    ap.add_argument("nz", type=int, choices=[12, 24, 48])
    ap.add_argument("--cap", type=float, default=1800)
    ap.add_argument("--rss-cap-gib", type=float, default=2.0)
    ap.add_argument("--fresh-basis", action="store_true", help="recompute the basis also for NZ=48 (equivalence check)")
    ap.add_argument("--label", default="", help="suffix of the run directory and json")
    a = ap.parse_args()
    work = OUT / f"factory_nz{a.nz}{a.label}"
    env = dict(os.environ, OMP_NUM_THREADS="1", DYLD_LIBRARY_PATH=str(LIBS))
    rss_cap = a.rss_cap_gib * 2**30
    summary_path = OUT / f"factory_nz{a.nz}{a.label}.json"
    res = json.loads(summary_path.read_text()) if summary_path.exists() else dict(nz=a.nz, dz_cm=150.0 / a.nz)
    try:
        if a.stage == "setup":
            work.mkdir(parents=False, exist_ok=False)
            os.symlink(FACTORY / "archives/aba_snapshots.xsm", work / "case_snapshots.xsm")
            shutil.copy2(FACTORY / "training/common_basis.xsm", work / "basis_reference.xsm")
            (work / "case_setup.x2m").write_text(case_setup(a.nz, a.fresh_basis))
            with (work / "case_setup.x2m").open("rb") as f:
                res["setup"] = run([str(DRAGON)], work, "case_setup.log", 600, rss_cap, stdin=f, env=env)
            if "AXMAT-CASE-SETUP-COMPLETE" not in (work / "case_setup.log").read_text(errors="replace"):
                raise RuntimeError("case_setup did not complete")
            (work / "initial_axial_track.xsm").rename(work / "initial_axial_track_unmarked.xsm")
            res["white_tracking"] = run([str(WHITE), "initial_axial_track_unmarked.xsm", "initial_axial_track.xsm"],
                                        work, "white_tracking.log", 600, rss_cap, env=env)
            res["status_setup"] = "PASS"
        else:
            (work / "solve.x2m").write_text(SOLVE)
            with (work / "solve.x2m").open("rb") as f:
                res["solve"] = run([str(DRAGON)], work, "solve.log", a.cap, rss_cap, stdin=f,
                                   env=dict(env, GFORTRAN_UNBUFFERED_ALL="y"))
            text = (work / "solve.log").read_text(errors="replace")
            m = re.findall(r"FLU2DR-TERM OUTER-GATE=(\w+) IEXTF=\s*(\d+).*?KEFF=\s*([0-9.Ee+-]+)", text)
            res.update(outer_gate=m[-1][0], outers=int(m[-1][1]), keff=float(m[-1][2]),
                       white_trace_lines=len(re.findall(r"AXMAT-WHITE-APPLY", text)))
            sys.path.append(str(ROOT / "validation/a1b2a3_reference"))
            from native_whitetrace_rerun import plane_shares
            for src, dst in (("initial_axial_track.xsm", "axial_track.xsm"), ("initial_axial_macrolib.xsm", "axial_macro.xsm")):
                if not (work / dst).exists():
                    os.symlink(work / src, work / dst)
            res["plane_shares_percent"], res["min_scalar_flux"] = plane_shares(work)
            res["status_solve"] = "PASS"
    except Exception as exc:
        res[f"status_{a.stage}"] = "FAIL"
        res[f"error_{a.stage}"] = str(exc)
    summary_path.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
