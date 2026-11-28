"""One explicitly approved fresh twelve-cell solve, 600 s cap, no retry."""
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
OLD = ART / "d4a-scattering-axial-mesh6-run-20260925"
BASELINE3 = ART / "d4a-scattering-axial-mesh-run-20260925"
DECK12 = ART / "d4a-scattering-axial-mesh12-prepared-20260925/cells12.x2m"
PARENT = ART / "d4a-scattering-picard-map1-20260924"
RUNTIME = ART / "d4a-scattering-picard-runtime-20260924"
CHECK = ART / "d4a-scattering-export-fixed-20260924/check_mesh"
PINS = {
    OLD / "result.sha256": "8abb49c26110f56b59349d21aa19c8aba916c9ed835c6e94557c51bafedddd89",
    BASELINE3 / "result.sha256": "0650a62a20075a073fa199cff3f1678e1c476e425c4782f26bc7683ea3f174c9",
    DECK12: "8f5b13c8b4d6daae1e9aa4e3f0192c29d8fa1fe9e84aba0339e53618faa479ef",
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
    for name, directory, manifest in (("baseline6", OLD, "result.sha256"),
                                      ("baseline3", BASELINE3, "result.sha256"),
                                      ("parent", PARENT, "result.sha256"),
                                      ("runtime", RUNTIME, "runtime.sha256")):
        command(["shasum", "-a", "256", "-c", manifest], directory,
                OUT / f"{name}_{suffix}.log")


def main():
    if any((OUT / name).exists() for name in ("run_status.json", "case12", "result.sha256")):
        raise SystemExit("existing attempt; no overwrite or retry")
    started = time.monotonic()
    status = {"classification": "INCOMPLETE", "started_utc": datetime.now(timezone.utc).isoformat(),
              "authorized_solve_cap_seconds": 600, "automatic_retries": 0,
              "authorization": "User approved the proposed single fresh 600-second twelve-cell cold start on 2026-09-25.",
              "scope": "frozen repaired map-1 radial response; diagnostic only",
              "new_picard_map": False, "new_radial_solve": False, "new_ce_run": False}
    identities = dict(PINS)
    (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")
    try:
        for path, expected in PINS.items():
            if sha(path) != expected:
                raise RuntimeError("pin mismatch: " + str(path))
        verify_manifests("before")
        baseline = json.loads((OLD / "run_status.json").read_text())
        if baseline["classification"] != "DIAGNOSTIC_ONLY_FROZEN_RADIAL_MESH_COMPARISON_COMPLETE":
            raise RuntimeError("verified six-cell baseline missing")
        k3, k6 = baseline["k3_baseline"], baseline["k6"]
        if k3 != json.loads((BASELINE3 / "run_status.json").read_text())["cases"][0]["k64"]:
            raise RuntimeError("three-cell baseline mismatch")
        case = OUT / "case12"
        case.mkdir()
        for name in ("radial.xsm", "basis.xsm", "macro.xsm", "reference.xsm"):
            source = OLD / "case6" / name
            identities[source] = sha(source)
            shutil.copyfile(source, case / name)
            identities[case / name] = identities[source]
        shutil.copyfile(DECK12, case / "probe.x2m")
        identities[case / "probe.x2m"] = PINS[DECK12]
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
            run(RUNTIME / "Dragon", case / "probe.x2m", case / "solve.log", 600)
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
        k12 = float(re.search(r"K64=\s*(\S+)", check).group(1))
        if not math.isfinite(k12) or k12 <= 0 or k12 != float(fields["KEFF"]) or "PASS NFLOOR=12 " not in check:
            raise RuntimeError("saved-state k or mesh mismatch")
        status.update({"k3_baseline": k3, "k6_baseline": k6, "k12": k12,
                       "delta_reactivity_pcm_12_minus_6": 1e5 * (1 / k6 - 1 / k12),
                       "delta_reactivity_pcm_6_minus_3": 1e5 * (1 / k3 - 1 / k6),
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
