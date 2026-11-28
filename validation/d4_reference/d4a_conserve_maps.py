"""Coupled D4-A Picard maps from CLOSED/20 with the opt-in conservative radial closure in the axial half.

Each map = the existing d4a_wall_picard_step stages: cached radial step (native response tables,
8 threads) and the axial step with the given runtime (SPOT_D4A_RADIAL_CONSERVE=1 is set here) and the
unchanged wall-P1 input, followed by the native close and convergence gate.  Work directories are
d4a-wall-p1-20261121/cons_map<N> (the cached radial tables are located relative to the series).

  python3 d4a_conserve_maps.py --runtime DRAGON --first 21 --last 30
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d4a_wall_picard_step as step  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SERIES = ROOT / "validation/artifacts/d4a-wall-p1-20261121"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runtime", type=Path, required=True)
    ap.add_argument("--first", type=int, default=21)
    ap.add_argument("--last", type=int, default=30)
    ap.add_argument("--start-parent", type=Path, default=None)
    ap.add_argument("--mode", choices=["1", "3", "action"], default="1",
                    help="1: b1-shape closure; 3: per-zone coefficient shift from the parent field")
    ap.add_argument("--axial-eps", default=None,
                    help="tighter FLU tolerance for the axial step (replaces solver_eps 2.0E-6 in axial.x2m)")
    ap.add_argument("--prefix", default=None, help="work directory prefix (default cons_map / cons3_map)")
    a = ap.parse_args()
    if a.mode == "action":
        os.environ.pop("SPOT_D4A_RADIAL_CONSERVE", None)
        os.environ["SPOT_D4A_RADIAL_ACTION"] = str((ROOT / "validation/artifacts/d4a-radial-closure-20261128/projected_action.txt").resolve())
    else:
        os.environ["SPOT_D4A_RADIAL_CONSERVE"] = a.mode
    prefix = a.prefix or {"1": "cons_map", "3": "cons3_map", "action": "act_map"}[a.mode]
    if a.start_parent is not None:
        parent = a.start_parent.resolve()
    elif a.first > 21:
        parent = (SERIES / f"{prefix}{a.first - 1}").resolve()
    else:
        parent = (SERIES / "map20").resolve()
    log = []
    for n in range(a.first, a.last + 1):
        work = SERIES / f"{prefix}{n}"
        t0 = time.monotonic()
        if not work.exists():
            step.radial(work, parent, "cached", 8)
        if not (work / "gate.log").exists():
            if a.axial_eps and not (work / "axial.log").exists():
                deck = (work / "axial.x2m").read_text()
                old = "REAL solver_eps := 2.0E-6 ;"
                if old not in deck:
                    raise SystemExit("unexpected axial deck")
                (work / "axial.x2m").write_text(deck.replace(old, f"REAL solver_eps := {a.axial_eps} ;"))
            if a.mode == "3":
                lam = work / "lambda_inputs"
                if not lam.exists():
                    lam.mkdir()
                    for dst, src in (("track.xsm", "initial_axial_track.xsm"), ("system.xsm", "candidate_system.xsm"),
                                     ("axial.xsm", "parent_axial_closed.xsm"), ("macro.xsm", "initial_axial_macrolib.xsm")):
                        os.symlink((work / src).resolve(strict=True), lam / dst)
                    import d4a_radial_net
                    d4a_radial_net.main(lam, lam / "lambda.txt")
                os.environ["SPOT_D4A_RADIAL_LAMBDA"] = str((lam / "lambda.txt").resolve())
            step.axial(work, a.runtime.resolve(strict=True), (SERIES / "wall_p1.dat").resolve())
        status = step.gate_status(work)
        text = (work / "axial.log").read_text(errors="replace")
        k = [x for x in text.split() if x.startswith("KEFF=")]
        gate = (work / "gate.log").read_text()
        entry = dict(map=n, status=status, seconds=time.monotonic() - t0,
                     conserve_active=("D4A-RADIAL-CONSERVE" in text or "D4A-RADIAL-ACTION ACTIVE" in text), gate_tail=gate.splitlines()[-6:])
        log.append(entry)
        print(json.dumps(entry), flush=True)
        (SERIES / f"{prefix}s_progress.json").write_text(json.dumps(log, indent=1) + "\n")
        if status == "VALID_MET":
            break
        parent = work.resolve()


if __name__ == "__main__":
    main()
