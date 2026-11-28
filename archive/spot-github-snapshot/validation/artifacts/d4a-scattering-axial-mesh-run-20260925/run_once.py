"""Authorized once: frozen repaired map-1 radial response, 3/6 cells, 180 s total."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ART = OUT.parent
SOURCE = ART / "d4a-scattering-picard-map1-20260924"
RUNTIME = ART / "d4a-scattering-picard-runtime-20260924"
PREP = ART / "d4a-scattering-axial-mesh-prepared-20260925"
CHECK = ART / "d4a-scattering-export-fixed-20260924/check_mesh"
sys.path.insert(0, str(RUNTIME))
from run_bounded_dragon import run

PINS = {
    SOURCE / "result.sha256": "d45a0ff43100b0f9ec9ce5be693650bcf771e30eb9577d56cb7fa309d943f7ed",
    RUNTIME / "runtime.sha256": "8888d5772c39472fe4d4895120737370fd471200c4ace9e7bf41ed8c7e74db1b",
    RUNTIME / "Dragon": "873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef",
    CHECK: "384c79e4fb2ae1fbcc08b0d3798162b7b34a2008fea522d9b1b177edfe17f276",
}
INPUTS = {"radial.xsm": "candidate_radial.xsm", "basis.xsm": "basis_reference.xsm",
          "macro.xsm": "initial_axial_macrolib.xsm", "reference.xsm": "candidate_system.xsm"}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    if any((OUT / name).exists() for name in ("run_status.json", "case3", "case6", "result.sha256")):
        raise SystemExit("existing attempt; no overwrite or retry")
    start = time.monotonic()
    status = {"classification": "INCOMPLETE", "started_utc": datetime.now(timezone.utc).isoformat(),
              "authorized_total_seconds": 180, "per_solve_cap_seconds": 90,
              "automatic_retries": 0, "new_picard_map": False,
              "authorization": "User approved the explicitly proposed 180-second paired experiment on 2026-09-25.",
              "scope": "fixed repaired map-1 radial response; not coupled or mesh-converged", "cases": []}
    identities = dict(PINS)
    def remaining():
        value = 180 - (time.monotonic() - start)
        if value <= 0:
            raise RuntimeError("total 180-second budget exhausted; no retry")
        return value
    def command(args, cwd, log):
        with log.open("xb") as stream:
            subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                           check=True, timeout=min(10, remaining()))
    (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["GFORTRAN_UNBUFFERED_ALL"] = "y"
    try:
        for path, expected in PINS.items():
            if sha(path) != expected:
                raise RuntimeError("pin mismatch: " + str(path))
        command(["shasum", "-a", "256", "-c", "result.sha256"], SOURCE, OUT / "parent_before.log")
        command(["shasum", "-a", "256", "-c", "runtime.sha256"], RUNTIME, OUT / "runtime_before.log")
        def common_deck(path):
            return [line for line in path.read_text().splitlines()
                    if not line.startswith("*") and not any(token in line for token in ("CAR1D", "MESHX", "MIX "))]
        if common_deck(PREP / "cells3.x2m") != common_deck(PREP / "cells6.x2m"):
            raise RuntimeError("non-mesh deck difference")
        for name, origin in INPUTS.items():
            identities[SOURCE / origin] = sha(SOURCE / origin)
        for nf in (3, 6):
            case = OUT / f"case{nf}"
            case.mkdir()
            for name, origin in INPUTS.items():
                shutil.copyfile(SOURCE / origin, case / name)
                identities[case / name] = identities[SOURCE / origin]
            shutil.copyfile(PREP / f"cells{nf}.x2m", case / "probe.x2m")
            identities[PREP / f"cells{nf}.x2m"] = sha(PREP / f"cells{nf}.x2m")
            identities[case / "probe.x2m"] = identities[PREP / f"cells{nf}.x2m"]
        (OUT / "input_identity.json").write_text(json.dumps({str(p): v for p, v in identities.items()}, indent=2) + "\n")
        for nf in (3, 6):
            case = OUT / f"case{nf}"
            # Reserve time for bounded child cleanup and independent readback.
            cap = min(90, remaining() - 5)
            if cap <= 0:
                raise RuntimeError("insufficient remaining budget; no next solve")
            began = time.monotonic()
            run(RUNTIME / "Dragon", case / "probe.x2m", case / "solve.log", cap)
            elapsed = time.monotonic() - began
            log = (case / "solve.log").read_text(errors="replace")
            for marker in ("FLU2DR-TERM OUTER-GATE=PASS", "FLU2DR-TERM INNER-TERMINAL",
                           "SPOSTATE NCOEF/RHO/NORM/PERP/GERR", ">|D4A-AXIAL-MESH-DIAGNOSTIC-COMPLETE",
                           "normal end of execution for dragon"):
                if log.count(marker) != 1:
                    raise RuntimeError("missing/duplicate terminal: " + marker)
            outer = next(line.strip() for line in log.splitlines() if line.strip().startswith("FLU2DR-TERM OUTER-GATE"))
            inner = next(line.strip() for line in log.splitlines() if line.strip().startswith("FLU2DR-TERM INNER-TERMINAL"))
            fields = dict(re.findall(r"([A-Z][A-Z0-9-]*)=\s*(\S+)", outer + " " + inner))
            if fields["EUNK-VALID"] != "1" or fields["STATE"] != "1":
                raise RuntimeError("invalid terminal state")
            for defect, bound in (("EEXT", "EPSOUT"), ("EUNK", "EPSUNK"), ("EINR", "EPSINR")):
                if not 0 <= float(fields[defect]) <= float(fields[bound]):
                    raise RuntimeError("original solver threshold not met: " + defect)
            command([str(CHECK), "reference.xsm", "system.xsm", "track.xsm", "axial.xsm"], case, case / "mesh_check.log")
            check = (case / "mesh_check.log").read_text()
            k = float(re.search(r"K64=\s*(\S+)", check).group(1))
            if k != float(fields["KEFF"]) or f"PASS NFLOOR={nf} " not in check:
                raise RuntimeError("saved-state k or mesh mismatch")
            status["cases"].append({"cells": nf, "k64": k, "solve_seconds": elapsed,
                                    "outer_terminal": outer, "inner_terminal": inner,
                                    "radial_package_and_zone_mapping": "PASS"})
            print(json.dumps(status["cases"][-1]), flush=True)
        command(["shasum", "-a", "256", "-c", "result.sha256"], SOURCE, OUT / "parent_after.log")
        command(["shasum", "-a", "256", "-c", "runtime.sha256"], RUNTIME, OUT / "runtime_after.log")
        k3, k6 = [row["k64"] for row in status["cases"]]
        status["delta_rho_pcm_6_minus_3"] = 1e5 * (1 / k3 - 1 / k6)
        remaining()
        status["classification"] = "DIAGNOSTIC_ONLY_PAIRED_COMPARISON_COMPLETE"
    except BaseException as exc:
        status["classification"] = "FAILED_OR_INCOMPLETE_NO_RETRY"
        status["failure"] = str(exc)
        raise
    finally:
        status["all_input_identities_unchanged"] = all(sha(p) == v for p, v in identities.items())
        if not status["all_input_identities_unchanged"]:
            status["classification"] = "FAILED_INPUT_CHANGED"
        status["elapsed_seconds"] = time.monotonic() - start
        status["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")
        with (OUT / "result.sha256").open("x") as stream:
            for path in sorted(OUT.rglob("*")):
                if path.is_file() and path.name != "result.sha256":
                    stream.write(f"{sha(path)}  {path.relative_to(OUT)}\n")
        print(json.dumps(status), flush=True)
        if not status["all_input_identities_unchanged"]:
            raise RuntimeError("input identity changed")


if __name__ == "__main__":
    main()
