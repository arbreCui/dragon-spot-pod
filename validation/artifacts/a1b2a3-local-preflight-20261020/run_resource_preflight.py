#!/usr/bin/env python3
"""Read-only storage metadata snapshot; does not replay or authorize a Host run."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import time

START = time.monotonic()
ROOT = Path(__file__).absolute().parents[3]
BUNDLE = Path(__file__).absolute().parent
ART = ROOT / "validation/artifacts"
OUT = ART / "a1b2a3-engineering-next-local"
REPORT = BUNDLE / "resource_preflight.json"
PLAN = ROOT / "validation/axial_material/root64_epoch_recovery_20261011/current_full370_real_operator_control_source_v1_20261015/current_A1_B2_A3_small_axial_engineering_context_source_v1_UNREADY/PLAN.json"
SUMMARY = ART / "axial-material-current-A1-B2-A3-small-axial-engineering-context-20261016-v1/Root_actual_current_B_small_axial_engineering_context_summary.json"
CAPS = dict(whole_seconds=1800, stage_seconds=600, rss_mib=512,
            fresh_bytes=2147483648, history_bytes=103079215104,
            cold_reserve_bytes=20971764748, metadata_reserve_bytes=67108864,
            free_floor_bytes=8589934592, threads=1, children_at_once=1, retries=0)
OWN_OUTPUT = 134217728
OWN_SOURCE = 8388608
# This additional reservation covers this report and a small subsequent receipt.
# It is added to usage, never subtracted from or substituted for historical caps.
RECEIPT_RESERVE = 1048576
errors = []


def control(path):
    raw = path.read_bytes()
    return json.loads(raw), dict(path=str(path), size_bytes=len(raw),
                                sha256=hashlib.sha256(raw).hexdigest())


def remap(path):
    old = "${SPOT_ROOT}"
    if path == old or path.startswith(old + "/"):
        return Path(str(ROOT) + path[len(old):])
    return Path(path)


def within(path, roots):
    return any(path == root or root in path.parents for root in roots)


checked_parents = set()


def no_symlink_parent(path):
    for parent in path.parents:
        if parent in checked_parents:
            break
        if stat.S_ISLNK(parent.lstat().st_mode):
            raise ValueError("symlink ancestor: " + str(parent))
        checked_parents.add(parent)


def scan(roots, exclude=()):
    result = dict(apparent_bytes=0, regular_files=0, directories=0,
                  ignored_symlinks=0, other_entries=0, missing=[])
    pending = list(roots)
    for root in pending:
        no_symlink_parent(root)
    while pending:
        path = pending.pop()
        if within(path, exclude):
            continue
        try:
            info = path.lstat()
            if stat.S_ISREG(info.st_mode):
                result["apparent_bytes"] += info.st_size
                result["regular_files"] += 1
            elif stat.S_ISDIR(info.st_mode):
                result["directories"] += 1
                fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                try:
                    with os.scandir(fd) as entries:
                        pending.extend(path / entry.name for entry in entries)
                finally:
                    os.close(fd)
            elif stat.S_ISLNK(info.st_mode):
                result["ignored_symlinks"] += 1
            else:
                result["other_entries"] += 1
        except FileNotFoundError:
            result["missing"].append(str(path))
        except OSError as exc:
            errors.append(dict(path=str(path), error=str(exc)))
    return result


def history_roots():
    return sorted(set(ART.glob("axial-material-*")) | {BUNDLE})


plan, plan_pin = control(PLAN)
summary, summary_pin = control(SUMMARY)
bindings, bindings_pin = control(BUNDLE / "local_bindings.json")
assert plan["original_caps"] == CAPS == bindings["original_caps"]
assert plan["bounded_new_output_reservation_bytes"] == OWN_OUTPUT
assert plan["bounded_own_Source_metadata_receipts_bytes"] == OWN_SOURCE
assert bindings["future_output_root"] == str(OUT)
roots = [remap(path) for path in plan["complete_joint_roots"]]
assert len(roots) == len(set(roots)) == 87
assert not any(a != b and a in b.parents for a in roots for b in roots)
assert not within(BUNDLE, roots)
joint = scan(roots)
bundle = scan([BUNDLE], exclude=[REPORT])
history_before = history_roots()
history = scan(history_before, exclude=[REPORT])
history_stable = history_before == history_roots()
history_binding = {row["historical_path"]: row for row in bindings["history"]}
pins = plan["explicit_cumulative_metadata_file_pins"] + [summary[key] for key in
        ("source_pin", "plan_pin", "independent_Source_review_pin", "independent_Source_review_tools_pin")]
unique_pins = {pin["path"]: pin for pin in pins}
external_paths = set()
expected_absent = []
binding_changes = []
for old, pin in unique_pins.items():
    binding = history_binding.get(old)
    if binding and binding["binding_kind"] == "historically_absent_not_recreated":
        current = Path(binding["current_path"])
        if os.path.lexists(current):
            errors.append(dict(path=str(current), error="expected historical absence is now present"))
        expected_absent.append(dict(historical_path=old, current_path=str(current),
                                    apparent_bytes=0))
        continue
    current = Path(binding["current_path"]) if binding else remap(old)
    if not within(current, roots):
        external_paths.add(current)
        if current != remap(old):
            binding_changes.append(dict(historical_path=old, current_path=str(current),
                                        binding_kind=binding["binding_kind"]))
external = scan(sorted(external_paths))
new_source_paths = {Path(pin["path"]) for pin in bindings["successor_source"].values()}
new_external_paths = {path for path in new_source_paths
                      if not within(path, roots + [BUNDLE]) and path not in external_paths}
new_external = scan(sorted(new_external_paths))
own_source = scan([BUNDLE], exclude=[REPORT, BUNDLE / "runtime", BUNDLE / "prepared_inputs"])
own_source_external = scan(sorted(path for path in new_source_paths if not within(path, [BUNDLE])))
future_output_absent = not os.path.lexists(OUT)
free = shutil.disk_usage(ROOT).free
open_unlinked = 0
fd_seen = set()
for entry in Path("/dev/fd").iterdir():
    try:
        info = os.fstat(int(entry.name))
    except (ValueError, OSError):
        continue
    key = (info.st_dev, info.st_ino)
    if stat.S_ISREG(info.st_mode) and info.st_nlink == 0 and key not in fd_seen:
        fd_seen.add(key)
        open_unlinked += info.st_size
J, B, E, N, H = (item["apparent_bytes"] for item in
                  (joint, bundle, external, new_external, history))
fresh_reserved = J + B + E + N + open_unlinked + RECEIPT_RESERVE + OWN_OUTPUT + OWN_SOURCE
history_reserved = H + RECEIPT_RESERVE + CAPS["cold_reserve_bytes"] + CAPS["metadata_reserve_bytes"] + CAPS["fresh_bytes"]
source_reserved = own_source["apparent_bytes"] + own_source_external["apparent_bytes"] + RECEIPT_RESERVE
free_after = free - CAPS["cold_reserve_bytes"] - CAPS["fresh_bytes"] - RECEIPT_RESERVE
checks = dict(fresh_bytes=fresh_reserved < CAPS["fresh_bytes"],
              history_bytes=history_reserved < CAPS["history_bytes"],
              free_bytes=free_after >= CAPS["free_floor_bytes"],
              own_source_bytes=source_reserved < OWN_SOURCE,
              own_future_output_bytes=future_output_absent,
              dynamic_history_rootset_stable=history_stable,
              scan_complete=not errors and not any(item["missing"] for item in
                 (joint, bundle, history, external, new_external, own_source, own_source_external)))
report = dict(schema="spot-independent-resource-metadata-snapshot-v1",
    status="PASS" if all(checks.values()) else "FAIL",
    old_host_guard_replayed=False, original_host_admission_replayed=False,
    execution_authorized=False, production_execution_admitted=False, physics_qualified=False,
    scope="Metadata-only storage snapshot; no solver, transport, PACK training, Host stages, or original guard execution.",
    observed_at_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    scan_seconds=round(time.monotonic() - START, 3),
    historical_caps_unchanged=CAPS,
    time_and_rss_caps="Preserved declarations only; future stage/whole elapsed time and Host RSS were not tested.",
    method="lstat regular-file apparent bytes, no symlink following; directories opened O_NOFOLLOW. Symlinks count but contribute zero bytes. File path occurrences are counted, including separate hardlink names. No payload content was read. Only small control JSONs were read and hashed.",
    snapshot_limitations="Non-atomic metadata snapshot. Only this scanner's open-unlinked file descriptors were measured, not a future Host process. Re-run before any separately authorized execution; this result does not grant it.",
    control_inputs=dict(plan=plan_pin, historical_summary=summary_pin, local_bindings=bindings_pin),
    complete_joint_roots=dict(count=len(roots), mapped_roots=[str(x) for x in roots], **joint),
    successor_bundle=dict(path=str(BUNDLE), excludes=[str(REPORT)], **bundle),
    dynamic_history=dict(root_count=len(history_before), roots=[str(x) for x in history_before], **history),
    explicit_external_metadata=dict(original_pin_rows=len(pins), unique_historical_paths=len(unique_pins),
        current_paths=[str(x) for x in sorted(external_paths)], expected_historical_absences=expected_absent,
        additional_relocations=binding_changes, **external),
    successor_source_outside_joint_bundle_and_external=dict(paths=[str(x) for x in sorted(new_external_paths)], **new_external),
    own_source_accounting=dict(bundle_metadata_and_scripts=own_source,
        source_files_outside_bundle=own_source_external,
        excluded_input_directories=[str(BUNDLE / "runtime"), str(BUNDLE / "prepared_inputs")],
        rationale="Runtime and prepared inputs are new inputs, counted fully in B and H. Own source is bundle metadata/scripts plus explicitly bound successor_source files outside the bundle."),
    future_output=dict(path=str(OUT), absent=future_output_absent, apparent_bytes=0 if future_output_absent else None,
        reservation_bytes=OWN_OUTPUT),
    own_source_reservation_bytes=OWN_SOURCE, report_and_followup_receipt_reserve_bytes=RECEIPT_RESERVE,
    measured_symbols=dict(J=J, B=B, E=E, N=N, U_scanner_only=open_unlinked, H=H,
        F_free=free, S=own_source["apparent_bytes"] + own_source_external["apparent_bytes"], R=RECEIPT_RESERVE),
    formulas=dict(fresh="J + B + E + N + U_scanner_only + R + 134217728 + 8388608 < 2147483648",
        history="H + R + 20971764748 + 67108864 + 2147483648 < 103079215104",
        free="F_free - 20971764748 - 2147483648 - R >= 8589934592",
        own_source="S + R < 8388608", own_output="Future output must be absent; 0 < 134217728; reserve included in fresh."),
    values=dict(fresh_reserved_bytes=fresh_reserved, fresh_headroom_bytes=CAPS["fresh_bytes"]-fresh_reserved,
        history_reserved_bytes=history_reserved, history_headroom_bytes=CAPS["history_bytes"]-history_reserved,
        free_after_reserves_bytes=free_after, own_source_with_receipt_reserve_bytes=source_reserved),
    checks=checks, errors=errors)
raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
assert len(raw) <= RECEIPT_RESERVE
REPORT.write_bytes(raw)
print(json.dumps(dict(status=report["status"], report=str(REPORT), report_bytes=len(raw),
                     sha256=hashlib.sha256(raw).hexdigest(), values=report["values"], checks=checks)))
raise SystemExit(0 if report["status"] == "PASS" else 1)
