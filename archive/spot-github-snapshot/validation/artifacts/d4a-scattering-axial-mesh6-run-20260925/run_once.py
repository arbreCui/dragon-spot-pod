"""One explicitly approved fresh six-cell solve, 300 s cap, no retry."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ART = OUT.parent
OLD = ART / "d4a-scattering-axial-mesh-run-20260925"
PARENT = ART / "d4a-scattering-picard-map1-20260924"
RUNTIME = ART / "d4a-scattering-picard-runtime-20260924"
CHECK = ART / "d4a-scattering-export-fixed-20260924/check_mesh"
PINS = {
    OLD / "result.sha256": "0650a62a20075a073fa199cff3f1678e1c476e425c4782f26bc7683ea3f174c9",
    PARENT / "result.sha256": "d45a0ff43100b0f9ec9ce5be693650bcf771e30eb9577d56cb7fa309d943f7ed",
    RUNTIME / "runtime.sha256": "8888d5772c39472fe4d4895120737370fd471200c4ace9e7bf41ed8c7e74db1b",
    RUNTIME / "Dragon": "873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef",
    CHECK: "384c79e4fb2ae1fbcc08b0d3798162b7b34a2008fea522d9b1b177edfe17f276",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def command(args, cwd, log):
    with log.open("xb") as stream:
        subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=20)


def verify_manifests(suffix):
    for name, directory, manifest in (("baseline", OLD, "result.sha256"),
                                      ("parent", PARENT, "result.sha256"),
                                      ("runtime", RUNTIME, "runtime.sha256")):
        command(["shasum", "-a", "256", "-c", manifest], directory,
                OUT / f"{name}_{suffix}.log")


def main():
    if any((OUT / name).exists() for name in ("run_status.json", "case6", "result.sha256")):
        raise SystemExit("existing attempt; no overwrite or retry")
    started = time.monotonic()
    status = {"classification": "INCOMPLETE", "started_utc": datetime.now(timezone.utc).isoformat(),
              "authorized_solve_cap_seconds": 300, "automatic_retries": 0,
              "authorization": "User approved the proposed single fresh 300-second six-cell cold start on 2026-09-25.",
              "scope": "frozen repaired map-1 radial response; diagnostic only",
              "new_picard_map": False, "new_radial_solve": False, "new_ce_run": False}
    identities = dict(PINS)
    (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")
    try:
        for path, expected in PINS.items():
            if sha(path) != expected:
                raise RuntimeError("pin mismatch: " + str(path))
        verify_manifests("before")
        baseline = json.loads((OLD / "run_status.json").read_text())["cases"]
        if len(baseline) != 1 or baseline[0]["cells"] != 3:
            raise RuntimeError("verified three-cell baseline missing")
        k3 = baseline[0]["k64"]
        case = OUT / "case6"
        case.mkdir()
        for name in ("radial.xsm", "basis.xsm", "macro.xsm", "reference.xsm", "probe.x2m"):
            source = OLD / "case6" / name
            identities[source] = sha(source)
            shutil.copyfile(source, case / name)
            identities[case / name] = identities[source]
        (OUT / "input_identity.json").write_text(json.dumps({str(p): v for p, v in identities.items()}, indent=2) + "\n")
        # Import only after verifying the immutable runtime manifest.
        sys.path.insert(0, str(RUNTIME))
        from run_bounded_dragon import run
        os.environ["OMP_NUM_THREADS"] = "1"
        os.environ["GFORTRAN_UNBUFFERED_ALL"] = "y"
        began = time.monotonic()
        status["solve_started_utc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")
        try:
            run(RUNTIME / "Dragon", case / "probe.x2m", case / "solve.log", 300)
        finally:
            status["solve_seconds_including_cleanup"] = time.monotonic() - began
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
        expected_eps = struct.unpack("f", struct.pack("f", 2e-6))[0]
        for defect, bound in (("EEXT", "EPSOUT"), ("EUNK", "EPSUNK"), ("EINR", "EPSINR")):
            if fields[bound] != f"{expected_eps:.8E}" or not 0 <= float(fields[defect]) <= float(fields[bound]):
                raise RuntimeError("unchanged solver gate not met: " + defect)
        command([str(CHECK), "reference.xsm", "system.xsm", "track.xsm", "axial.xsm"],
                case, case / "mesh_check.log")
        check = (case / "mesh_check.log").read_text()
        k6 = float(re.search(r"K64=\s*(\S+)", check).group(1))
        if not math.isfinite(k6) or k6 <= 0 or k6 != float(fields["KEFF"]) or "PASS NFLOOR=6 " not in check:
            raise RuntimeError("saved-state k or mesh mismatch")
        status.update({"k3_baseline": k3, "k6": k6,
                       "delta_rho_pcm_6_minus_3": 1e5 * (1 / k3 - 1 / k6),
                       "outer_terminal": outer, "inner_terminal": inner,
                       "classification": "DIAGNOSTIC_ONLY_FROZEN_RADIAL_MESH_COMPARISON_COMPLETE"})
    except BaseException as exc:
        status["classification"] = "FAILED_OR_INCOMPLETE_NO_RETRY"
        status["failure"] = str(exc)
        raise
    finally:
        try:
            verify_manifests("after")
            status["source_manifests_after"] = "PASS"
        except BaseException as exc:
            status["classification"] = "FAILED_POSTCHECK"
            status["postcheck_failure"] = str(exc)
        status["all_input_identities_unchanged"] = all(sha(p) == v for p, v in identities.items())
        if not status["all_input_identities_unchanged"]:
            status["classification"] = "FAILED_INPUT_CHANGED"
        status["elapsed_seconds"] = time.monotonic() - started
        status["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")
        with (OUT / "result.sha256").open("x") as stream:
            for path in sorted(OUT.rglob("*")):
                if path.is_file() and path.name != "result.sha256":
                    stream.write(f"{sha(path)}  {path.relative_to(OUT)}\n")
        print(json.dumps(status), flush=True)
        if status["classification"].startswith("FAILED"):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
