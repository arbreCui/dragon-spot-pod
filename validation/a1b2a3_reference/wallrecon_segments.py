"""Segmented warm-start continuation of the A1-B2-A3 native axial solve (FLU only).

Each segment runs FLU with at most --outers outer iterations from AX_START and always writes
the resulting flux object to ax_current.xsm (converged or not), so the next segment can
continue from it.  When FLU reports OUTER-GATE=PASS the segment also runs SPOGBAL and
SPOSTATE (as the production deck) and plane shares are recorded.

  python3 wallrecon_segments.py RUNTIME LABEL --start AX_CURRENT [--outers 20] [--cap 3600]
      [--rss-cap-gib 3.5] [--wall-trace reconstructed|unset]
Inputs (macrolib, white-marked axial track, TC initial system) are taken from the converged
white-trace run validation/artifacts/a1b2a3-native-whitetrace-20261126/warm60_TC and linked.
Output: validation/artifacts/a1b2a3-wallrecon-20261126/<LABEL>/ and <LABEL>.json.
"""
import argparse
import hashlib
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
BASE = ART / "a1b2a3-native-whitetrace-20261126/warm60_TC"
OUT = ART / "a1b2a3-wallrecon-20261126"
DECK = """XSM_FILE {track} :: FILE './axial_track.xsm' ;
XSM_FILE {macro} :: FILE './axial_macro.xsm' ;
XSM_FILE SYSTEM_NEXT :: FILE './initial_system.xsm' ;
XSM_FILE AX_START :: FILE './ax_start.xsm' ;
XSM_FILE AX_OUT :: FILE './ax_current.xsm' ;
LINKED_LIST AX_CURRENT ;
MODULE FLU: END: ;
AX_CURRENT := AX_START ;
AX_CURRENT := FLU: AX_CURRENT {macro} {track} SYSTEM_NEXT ::
  EDIT 1 TYPE K B1 SIGS EXTE {outers} 5.00000000E-08 REBA OFF
  ACCE 3 0
  UNKT 5.00000000E-08 THER 740 5.00000000E-08 ;
AX_OUT := AX_CURRENT ;
ECHO "WALLRECON-SEGMENT-COMPLETE" ;
END: ; QUIT "LIST" .
"""
POST = """XSM_FILE {track} :: FILE './axial_track.xsm' ;
XSM_FILE {macro} :: FILE './axial_macro.xsm' ;
XSM_FILE SYSTEM_NEXT :: FILE './initial_system.xsm' ;
XSM_FILE AX_IN :: FILE './ax_current.xsm' ;
XSM_FILE AX_OUT :: FILE './ax_final.xsm' ;
LINKED_LIST AX_CURRENT ;
MODULE SPOGBAL: SPOSTATE: END: ;
AX_CURRENT := AX_IN ;
AX_CURRENT := SPOGBAL: AX_CURRENT {track} SYSTEM_NEXT {macro} :: ;
AX_CURRENT := SPOSTATE: AX_CURRENT {track} SYSTEM_NEXT {macro} :: ;
AX_OUT := AX_CURRENT ;
ECHO "WALLRECON-POST-COMPLETE" ;
END: ; QUIT "LIST" .
"""


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(runtime, work, name, text, env, cap, rss_cap):
    (work / f"{name}.x2m").write_text(text)
    t0, peak = time.monotonic(), 0
    with (work / f"{name}.x2m").open("rb") as stdin, (work / f"{name}.log").open("xb") as out:
        proc = subprocess.Popen([str(runtime)], cwd=work, stdin=stdin, stdout=out, stderr=subprocess.STDOUT,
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
                    raise RuntimeError(f"{name}: stopped after {time.monotonic() - t0:.0f} s, peak RSS "
                                       f"{peak / 2**20:.0f} MiB ({'wall' if peak <= rss_cap else 'RSS'} limit)")
    text = (work / f"{name}.log").read_text(errors="replace")
    if code or "normal end of execution" not in text.lower():
        raise RuntimeError(f"{name}: exit {code}")
    return dict(seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20), text


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runtime", type=Path)
    ap.add_argument("label")
    ap.add_argument("--start", type=Path, required=True)
    ap.add_argument("--outers", type=int, default=20)
    ap.add_argument("--cap", type=float, default=3600)
    ap.add_argument("--rss-cap-gib", type=float, default=3.5)
    ap.add_argument("--wall-trace", choices=["reconstructed", "unset"], default="reconstructed")
    ap.add_argument("--inputs", nargs=3, type=Path, metavar=("TRACK", "MACRO", "SYSTEM"),
                    help="other case inputs (default: the A1-B2-A3 warm60_TC inputs)")
    ap.add_argument("--out-root", type=Path, default=None)
    ap.add_argument("--names", default="MACRO,AXTRACK", help="deck object names of the macrolib and the track")
    a = ap.parse_args()
    runtime = a.runtime.resolve(strict=True)
    root = (a.out_root or OUT).resolve()
    work = root / a.label
    work.mkdir(parents=True, exist_ok=False)
    track, macro, system = a.inputs if a.inputs else (BASE / "axial_track.xsm", BASE / "axial_macro.xsm",
                                                     BASE / "initial_system.xsm")
    os.symlink(Path(track).resolve(strict=True), work / "axial_track.xsm")
    os.symlink(Path(macro).resolve(strict=True), work / "axial_macro.xsm")
    shutil.copy2(system, work / "initial_system.xsm")
    shutil.copy2(a.start, work / "ax_start.xsm")
    env = dict(os.environ, OMP_NUM_THREADS="1", SPOT_AXIAL_XS="TC", GFORTRAN_UNBUFFERED_ALL="y",
               SPOT_AXIAL_CHECKPOINT="1")                    # outer-cap iterate saved, labelled not converged
    env.pop("SPOT_AAA_WALL_TRACE", None)
    env.pop("SPOT_FACE_DIAG", None)
    if a.wall_trace != "unset":
        env["SPOT_AAA_WALL_TRACE"] = a.wall_trace
    res = dict(runtime=str(runtime), runtime_sha256=sha(runtime), start=str(a.start), start_sha256=sha(a.start),
               outers_cap=a.outers, wall_trace=a.wall_trace,
               label="wall direction weights from AAA MC calibration, B plane borrowed; end-layer face fluxes "
                     "have small diamond-difference negatives, as in the base model")
    try:
        res["flu"], text = run(runtime, work, "segment", DECK.format(outers=a.outers, macro=a.names.split(",")[0], track=a.names.split(",")[1]), env, a.cap,
                               a.rss_cap_gib * 2**30)
        res["outer_k"] = [float(x) for x in re.findall(r"FLU2DR: BUCKLING=.*?K-EFFECTIVE\s*=\s*([0-9.Ee+-]+)", text)]
        m = re.findall(r"FLU2DR-TERM OUTER-GATE=(\w+) IEXTF=\s*(\d+).*?KEFF=\s*([0-9.Ee+-]+).*?EEXT=\s*([0-9.Ee+-]+)", text)
        if m:
            res.update(outer_gate=m[-1][0], outers=int(m[-1][1]), keff=float(m[-1][2]), eext=float(m[-1][3]))
        res["checkpoint_not_converged"] = "FLU2DR-CHECKPOINT OUTER CAP REACHED" in text
        res["reconstruction_active"] = "AAA-WALL-RECONSTRUCTED ACTIVE" in text
        res["face_warnings"] = text.count("AAA-WALL-FACE-WARNING")
        res["face_tightened_group_calls"] = text.count("AAA-WALL-FACE-TIGHTEN")
        res["end_layer_note_groups"] = text.count("AAA-WALL-FACE-END-LAYER-NOTE")
        res["ax_current_sha256"] = sha(work / "ax_current.xsm")
        if res.get("outer_gate") == "PASS":
            res["post"], _ = run(runtime, work, "post", POST.format(macro=a.names.split(",")[0], track=a.names.split(",")[1]), env, 900, a.rss_cap_gib * 2**30)
            sys.path.append(str(ROOT / "validation/a1b2a3_reference"))
            from native_whitetrace_rerun import plane_shares
            res["plane_shares_percent"], res["min_scalar_flux"] = plane_shares(work)
        res["status"] = "PASS"
    except Exception as exc:
        res["status"] = "FAIL"
        res["error"] = str(exc)
    (root / f"{a.label}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "outer_k"}, indent=1))


if __name__ == "__main__":
    main()
