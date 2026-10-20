"""Synthetic only: original own-child guard positive, wall, and RSS controls."""
import argparse
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time

ROOT = Path(__file__).absolute().parents[4]
BASE = Path(__file__).absolute().parent
parser = argparse.ArgumentParser(allow_abbrev=False)
parser.add_argument("--new-work-name")
args = parser.parse_args()
WORK = BASE
if args.new_work_name is not None:
    if Path(args.new_work_name).name != args.new_work_name or args.new_work_name in (".", ".."):
        raise ValueError("plain exclusive new work name required")
    WORK = BASE / args.new_work_name
    WORK.mkdir(exist_ok=False)
sys.path.insert(0, str(ROOT / "validation/axial_material"))
import a1b2a3_local_guard as guard

START = time.monotonic()


class SnapshotResources:
    """Small synthetic-work scope only; not the production resource contract."""
    def check(self):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != "darwin":
            peak *= 1024
        size = sum(p.lstat().st_size for p in WORK.rglob("*") if p.is_file() and not p.is_symlink())
        free = shutil.disk_usage(WORK).free
        if peak >= 512 * 2**20 or size >= 8 * 2**20 or free < 8 * 2**30 or time.monotonic() - START >= 90:
            raise RuntimeError("synthetic own work resource limit reached")
        return dict(own_host_peak_bytes=peak, own_work_bytes=size, disk_free_bytes=free,
                    elapsed_seconds=time.monotonic() - START, production_contract=False)


resources = SnapshotResources()
cases = [
    ("positive", "print('GUARD-POSITIVE-COMPLETE',flush=True)", 10, None),
    ("timeout", "import time; print('TIMEOUT-CONTROL-STARTED',flush=True); time.sleep(60)", .7,
     "own-child wall cap reached"),
    ("rss", "import time; x=bytearray(560*1024*1024); x[::4096]=b'1'*len(x[::4096]); print('RSS-CONTROL-ALLOCATED',flush=True); time.sleep(8)", 10,
     "own-child 512 MiB RSS cap reached"),
]
results = []
proof = None
for label, code, cap, expected in cases:
    runner = guard.create_runner(WORK, label, resources, total_seconds=20)
    proof = guard.runner_proof(runner)
    command = [sys.executable, "-B", "-c", code]
    failure = None
    try:
        guard.execute_short(runner, WORK / label, label, command, cap,
                            marker="GUARD-POSITIVE-COMPLETE" if expected is None else None)
    except Exception as error:
        failure = str(error)
    path = WORK / label / (label + ".watchdog.json")
    watch = json.loads(path.read_text())
    group_gone = not runner.bounded.process_group_exists(watch["pid"])
    status_matches = (failure is None and watch["returncode"] == 0 and watch["limit_failure"] is None
                      if expected is None else failure is not None and expected in failure
                      and expected in watch["limit_failure"] and watch["returncode"] != 0)
    passed = bool(status_matches and group_gone and watch["rss_cap_mib"] == 512
                  and watch["own_child_only"] and watch["liveness_group_cleanup"])
    results.append(dict(label=label, expected_failure=expected, observed_failure=failure,
        status="PASS" if passed else "FAIL", group_absent_after_original_cleanup=group_gone,
        watch=watch, watch_pin=guard.pin(path), stage_record=runner.records[-1],
        log_pin=guard.pin(WORK / label / (label + ".log"))))
    if not passed:
        break
result = dict(schema="A1B2A3_ORIGINAL_GUARD_NEW_MACHINE_SYNTHETIC_CONTROLS_V1",
    status="PASS" if len(results) == 3 and all(r["status"] == "PASS" for r in results) else "FAIL",
    scope="Synthetic own-child controls only; no native program, scientific input, or transport stage was invoked.",
    elapsed_seconds=time.monotonic() - START, controls=results, guard_binding=proof,
    resource_scope="Only synthetic WORK metadata, host peak RSS, elapsed time, and global disk free; complete production resource admission is separate.",
    original_guard_class_and_MRO_unchanged=True, own_child_rss_cap_mib=512,
    single_supervised_workload_at_once=True, guard_watchdog_and_ps_helpers=True,
    original_termination_grace_seconds=5, production_execution_authorized=False,
    original_host_full_admission_replayed=False, native_transport_started=False)
path = WORK / "guard_controls_result.json"
with path.open("x") as stream:
    json.dump(result, stream, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps(dict(status=result["status"], elapsed_seconds=result["elapsed_seconds"],
    controls=[dict(label=r["label"], status=r["status"], peak_rss_mib=r["watch"]["sampled_peak_rss_mib"],
        elapsed_seconds=r["watch"]["elapsed_seconds"], group_gone=r["group_absent_after_original_cleanup"])
        for r in results], result_pin=guard.pin(path))))
raise SystemExit(0 if result["status"] == "PASS" else 1)
