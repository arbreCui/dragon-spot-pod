"""Rerun the standalone native A1-B2-A3 axial solve (SPOOPP64 initial system + FLU) with a chosen runtime.

Same inputs as validation/artifacts/a1b2a3-full-run-20261124 (macrolib, white-marked
axial track, basis, global RCON from a1b2a3-gate-test-20261101/context; PACK and
plane RCON records from the complete18 PACK run), but the initial system is rebuilt
by SPOOPP64 so that the SPOT_AXIAL_XS convention of the runtime takes effect.
Inputs are copied once into OUT/inputs; the original artifacts are never opened by Dragon.

  python3 native_whitetrace_rerun.py RUNTIME LABEL [--axial-xs TC|PN] [--cap 1800] [--rss-cap-gib 2]
      [--warm-start AX_CURRENT] [--edit -3]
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
OUT = ART / "a1b2a3-native-whitetrace-20261126"
CONTEXT = ART / "a1b2a3-gate-test-20261101/context"
PACKDIR = ART / "axial-material-current-A1-B2-A3-complete18-PACK-readonly-FD-20261016-v1/pack"
INPUTS = {"axial_macro.xsm": CONTEXT / "axial_macro.xsm", "axial_track.xsm": CONTEXT / "axial_track.xsm",
          "basis.xsm": CONTEXT / "basis.xsm", "global_rcon.xsm": CONTEXT / "global_rcon.xsm",
          "initial_pack.xsm": PACKDIR / "initial_pack.xsm", "plane1_rcon.xsm": PACKDIR / "plane1_rcon.xsm",
          "plane2_rcon.xsm": PACKDIR / "plane2_rcon.xsm", "plane3_rcon.xsm": PACKDIR / "plane3_rcon.xsm"}
INITIAL = """XSM_FILE SYSOUT :: FILE './initial_system.xsm' ;
XSM_FILE MACRO :: FILE './axial_macro.xsm' ;
XSM_FILE AXTRACK :: FILE './axial_track.xsm' ;
XSM_FILE PACK :: FILE './initial_pack.xsm' ;
XSM_FILE BASIS :: FILE './basis.xsm' ;
XSM_FILE GRCON :: FILE './global_rcon.xsm' ;
XSM_FILE RCON1 :: FILE './plane1_rcon.xsm' ;
XSM_FILE RCON2 :: FILE './plane2_rcon.xsm' ;
XSM_FILE RCON3 :: FILE './plane3_rcon.xsm' ;
MODULE SPOOPP64: END: ;
SYSOUT := SPOOPP64: MACRO AXTRACK PACK BASIS GRCON RCON1 RCON2 RCON3 :: RANK 1 EDIT 0 ;
ECHO "CURRENT-B-CONTEXT-INITIAL-SYSTEM-COMPLETE" ;
END: ; QUIT "LIST" .
"""
# Identical to the 2026-11-24 full run deck (validation/artifacts/a1b2a3-full-run-20261124/axial.deck).
AXIAL = (CONTEXT / "axial.deck").read_text()
# Warm-start variant (new deck; the original is not modified): FLU continues from a
# converged flux object instead of the flat initial guess. Options are unchanged.
AXIAL_WARM = """XSM_FILE AXTRACK :: FILE './axial_track.xsm' ;
XSM_FILE MACRO :: FILE './axial_macro.xsm' ;
XSM_FILE SYSTEM_NEXT :: FILE './initial_system.xsm' ;
XSM_FILE AX_START :: FILE './ax_start.xsm' ;
XSM_FILE AX_OUT :: FILE './ax_current.xsm' ;
LINKED_LIST AX_CURRENT ;
MODULE FLU: SPOGBAL: SPOSTATE: END: ;
AX_CURRENT := AX_START ;
AX_CURRENT := FLU: AX_CURRENT MACRO AXTRACK SYSTEM_NEXT ::
  EDIT {edit} TYPE K B1 SIGS EXTE 500 5.00000000E-08 REBA OFF
  ACCE 3 0
  UNKT 5.00000000E-08 THER 740 5.00000000E-08 ;
AX_CURRENT := SPOGBAL: AX_CURRENT AXTRACK SYSTEM_NEXT MACRO :: ;
AX_CURRENT := SPOSTATE: AX_CURRENT AXTRACK SYSTEM_NEXT MACRO :: ;
AX_OUT := AX_CURRENT ;
ECHO "CURRENT-B-CONTEXT-AXIAL-ENGINEERING-COMPLETE" ;
END: ; QUIT "LIST" .
"""


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def stage_inputs():
    inputs = OUT / "inputs"
    if not inputs.exists():
        inputs.mkdir(parents=True)
        for name, src in INPUTS.items():
            shutil.copy2(src, inputs / name)
    receipt = {name: sha(inputs / name) for name in INPUTS}
    for name, src in INPUTS.items():
        if receipt[name] != sha(src):
            raise RuntimeError(f"staged input differs from its source: {name}")
    return inputs, receipt


def run_dragon(runtime, work, deck, label, env, cap, rss_cap=2 * 2**30):
    (work / f"{label}.x2m").write_text(deck)
    t0 = time.monotonic()
    peak = 0
    with (work / f"{label}.x2m").open("rb") as stdin, (work / f"{label}.log").open("xb") as out:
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
                    raise RuntimeError(f"{label}: stopped after {time.monotonic() - t0:.0f} s, peak RSS {peak / 2**20:.0f} MiB "
                                       f"({'wall' if peak <= rss_cap else 'RSS'} limit)")
    text = (work / f"{label}.log").read_text(errors="replace")
    if code or "normal end of execution" not in text.lower():
        raise RuntimeError(f"{label}: exit {code}; see {work / (label + '.log')}")
    return dict(seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20), text


def plane_shares(work):
    sys.path.append(str(ROOT / "validation/d4_reference"))
    sys.path.append(str(ROOT / "validation/axial_material"))
    import numpy as np
    from d4a_3d_reference_xs import directories, vector
    from qualified_snapshot_ingestion import list_handles
    from snapshot_control_preflight import _open_xsm
    with _open_xsm(work / "axial_track.xsm") as t:
        mat = vector(t, t.root, "MATCOD", 1) - 1
        vol = vector(t, t.root, "VOLUME").astype(float)
        key = vector(t, t.root, "KEYFLX", 1) - 1
    with _open_xsm(work / "axial_macro.xsm") as m:
        nmix = vector(m, m.root, "STATE-VECTOR", 1)[1]
        nus = np.array([vector(m, g, "NUSIGF").reshape(-1, nmix).sum(0) for g in directories(m, m.root, "GROUP", 370)])
    with _open_xsm(work / "ax_current.xsm") as x:
        prod = np.zeros(len(mat))
        phimin = np.inf
        for g, (a, w, k) in enumerate(list_handles(x, x.root, "FLUX64", 370)):
            f = np.frombuffer(x.read(a, w), "<f8")[key]
            phimin = min(phimin, float(f.min()))
            prod += nus[g, mat] * f
    p = vol * prod
    zone = mat // 8
    return [float(100 * p[zone == z].sum() / p.sum()) for z in range(3)], phimin


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runtime", type=Path)
    ap.add_argument("label")
    ap.add_argument("--axial-xs", choices=["TC", "PN", "unset"], default="unset")
    ap.add_argument("--cap", type=float, default=1800)
    ap.add_argument("--rss-cap-gib", type=float, default=2.0)
    ap.add_argument("--track", type=Path, default=None, help="replacement axial track (e.g. reflective ends) for this run")
    ap.add_argument("--out-root", type=Path, default=None, help="parent directory of the run (default: OUT)")
    ap.add_argument("--white-ends", choices=["VACUUM", "REFL"], default=None, help="sets SPOT_AXMAT_WHITE_ENDS")
    ap.add_argument("--edit", type=int, default=-3, help="FLU EDIT level of the warm-start deck (1 prints k per outer)")
    ap.add_argument("--warm-start", type=Path, default=None, help="converged ax_current.xsm to start FLU from")
    args = ap.parse_args()
    args.runtime = args.runtime.resolve(strict=True)
    inputs, receipt = stage_inputs()
    root = (args.out_root or OUT).resolve()
    work = root / args.label
    work.mkdir(parents=False, exist_ok=False)
    for name in INPUTS:
        if name == "axial_track.xsm" and args.track:
            os.symlink(args.track.resolve(strict=True), work / name)
        else:
            os.symlink(inputs / name, work / name)
    if args.warm_start:
        shutil.copy2(args.warm_start, work / "ax_start.xsm")     # private copy; Dragon never opens the source
    env = dict(os.environ, OMP_NUM_THREADS="1")
    env.pop("SPOT_AXIAL_XS", None)
    if args.axial_xs != "unset":
        env["SPOT_AXIAL_XS"] = args.axial_xs
    env.pop("SPOT_AXMAT_WHITE_ENDS", None)
    if args.white_ends:
        env["SPOT_AXMAT_WHITE_ENDS"] = args.white_ends
    result = dict(runtime=str(args.runtime), runtime_sha256=sha(args.runtime), axial_xs_env=args.axial_xs,
                  inputs_sha256=receipt, track=None if args.track is None else dict(path=str(args.track), sha256=sha(args.track)),
                  white_ends_env=args.white_ends)
    try:
        rss_cap = args.rss_cap_gib * 2**30
        result["initial"], text = run_dragon(args.runtime, work, INITIAL, "initial", env, args.cap, rss_cap)
        conv = re.findall(r"SPOASM-AXIAL-XS-CONVENTION=(\S+)", text)
        result["axial_xs_convention_reported"] = conv[-1] if conv else None
        result["warm_start"] = None if args.warm_start is None else dict(path=str(args.warm_start), sha256=sha(args.warm_start))
        result["axial"], text = run_dragon(args.runtime, work, AXIAL_WARM.format(edit=args.edit) if args.warm_start else AXIAL,
                                           "axial", env, args.cap, rss_cap)
        result["outer_k"] = [float(k) for k in re.findall(r"FLU2DR: BUCKLING=.*?K-EFFECTIVE\s*=\s*([0-9.Ee+-]+)", text)]
        m = re.findall(r"FLU2DR-TERM OUTER-GATE=(\w+) IEXTF=\s*(\d+).*?KEFF=\s*([0-9.Ee+-]+)", text)
        result.update(outer_gate=m[-1][0], outers=int(m[-1][1]), keff=float(m[-1][2]))
        white = re.findall(r"AXMAT-WHITE-APPLY GROUP=(\d+) TRACE-FACTOR=\s*([0-9.Ee+-]+)", text)
        result["white_trace_lines"] = len(white)
        result["white_trace_factor_range"] = [min(float(f) for _, f in white), max(float(f) for _, f in white)] if white else None
        result["transport_correction_warning"] = "TRANSPORT CORRECTION IS DISABLED" in text
        result["plane_shares_percent"], result["min_scalar_flux"] = plane_shares(work)
        result["status"] = "PASS"
    except Exception as exc:
        result["status"] = "FAIL"
        result["error"] = str(exc)
    finally:
        for name in INPUTS:
            if sha(inputs / name) != receipt[name]:
                result.setdefault("warnings", []).append(f"staged input modified by Dragon: {name}")
        (root / f"{args.label}.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
