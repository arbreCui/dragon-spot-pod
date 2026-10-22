"""Saved-only compatibility verifier for one sealed upstream303 RESULT.

No native execution, source monkeypatching, PLAN mutation, or retry is provided.
The canonical copy is retained in CONTROL; an identical /private/tmp copy is
the explicit audit entry point so the original repository import gate remains
unchanged. Both copies are pinned and the external copy is additionally charged.
"""
from __future__ import annotations
import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time

AUDIT_STARTED = time.monotonic()
# The unmodified preflight also reads platform.platform(). Resolve its real
# read-only OS probe before the process ban; no value or cache is fabricated.
PLATFORM_PROBE = platform.platform()
PLATFORM_PROBE_SECONDS = time.monotonic() - AUDIT_STARTED

ROOT = Path('${SPOT_ROOT}')
CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream303-plan-20261022'
OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream303-test-20261022'
CANONICAL = CONTROL / 'VERIFY_SAVED_METADATA_RECOVERY.py'
HOST_PATH = ROOT / 'validation/axial_material/a1b2a3_axial_upstream303.py'
HOST_SHA = 'cf65abd2e5c40af18584e2fd309e0cb323d1d0b7ccc13e9f044cf6dc0c4f4aa9'
PLAN_SHA = 'c488b03a2cf1237d04ba41dcd6e5602044c6c44fe17178773a8846430c83d3fc'
RESULT_SHA = 'dbd9cc1cbb05439faecbb12e7bf27648fa7139f18c81474b49f7ccfe0e732c58'
RESULT_BYTES = 20752975
RESULT_LIMIT = 32 * 2**20


def ban_process(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.system')) or event in {
        'os.fork', 'os.forkpty', 'os.posix_spawn'
    }:
        raise AssertionError('saved-only verifier forbids process execution')


sys.addaudithook(ban_process)
sys.path.insert(0, str(ROOT / 'validation/axial_material'))
import a1b2a3_axial_upstream303 as host
pf = host.pf


def bounded_exact_json(pin, *, expected_path, expected_sha, expected_bytes, limit):
    """Same ownership/current7/open-FD/SHA rules, bounded to one specified file."""
    pf.need(type(pin.get('size_bytes')) is int and pin['size_bytes'] == expected_bytes,
            'exact recovery metadata length')
    pf.need(pin.get('path') == str(expected_path) and pin.get('sha256') == expected_sha,
            'exact recovery metadata path/digest')
    pf.need(type(limit) is int and 0 < expected_bytes < limit,
            'bounded recovery metadata size')
    pf.stable_pin(expected_path, expected=pin)
    pf.no_symlinks(expected_path)
    with os.fdopen(os.open(expected_path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        pf.need(pf.identity(os.fstat(stream.fileno())) == pin['identity'], 'recovery open changed')
        raw = stream.read(expected_bytes + 1)
        pf.need(pf.identity(os.fstat(stream.fileno())) == pin['identity'], 'recovery EOF changed')
    pf.need(len(raw) == expected_bytes and hashlib.sha256(raw).hexdigest() == expected_sha and
            pf.identity(Path(expected_path).lstat()) == pin['identity'], 'recovery bytes changed')
    value = json.loads(raw)
    del raw
    return value


def exact_result_json(pin):
    return bounded_exact_json(pin, expected_path=OUTPUT / 'RESULT.json',
        expected_sha=RESULT_SHA, expected_bytes=RESULT_BYTES, limit=RESULT_LIMIT)


def compact_diagnostic_fields(diagnostic):
    return {key: diagnostic[key] for key in (
        'status', 'event_count', 'completed_upstream303_blocks',
        'upstream303_trace_limit_observed', 'truncated_final_record')}


def derive_saved_verifier():
    """Compile exactly the original verify body with one RESULT read replaced."""
    source_pin = pf.stable_pin(HOST_PATH)
    pf.need(source_pin['sha256'] == HOST_SHA, 'sealed Host source identity')
    source = HOST_PATH.read_text()
    tree = ast.parse(source, filename=str(HOST_PATH))
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'verify']
    pf.need(len(found) == 1, 'unique original verify function')
    original, derived = found[0], copy.deepcopy(found[0])
    target = ast.parse('result = pf.read_json(result_pin)').body[0]
    matches = [n for n in ast.walk(derived) if isinstance(n, ast.Assign) and
               ast.dump(n, include_attributes=False) == ast.dump(target, include_attributes=False)]
    pf.need(len(matches) == 1, 'one exact RESULT metadata read')
    matches[0].value = ast.copy_location(ast.parse('_exact_result_json(result_pin)', mode='eval').body,
                                        matches[0].value)
    restored = copy.deepcopy(derived)
    replacement = ast.parse('result = _exact_result_json(result_pin)').body[0]
    changed = [n for n in ast.walk(restored) if isinstance(n, ast.Assign) and
               ast.dump(n, include_attributes=False) == ast.dump(replacement, include_attributes=False)]
    pf.need(len(changed) == 1, 'one replacement only')
    changed[0].value = copy.deepcopy(target.value)
    pf.need(ast.dump(restored, include_attributes=False) == ast.dump(original, include_attributes=False),
            'all original verifier checks retained exactly')
    environment = dict(host.__dict__)
    environment['_exact_result_json'] = exact_result_json
    before_verify, before_read = host.verify, pf.read_json
    exec(compile(ast.fix_missing_locations(ast.Module(body=[derived], type_ignores=[])),
                 str(HOST_PATH) + ':saved-only-result-loader', 'exec'), environment)
    pf.need(host.verify is before_verify and pf.read_json is before_read and
            environment['verify'] is not host.verify and environment['pf'] is pf,
            'original Host and metadata functions remain unmodified')
    pf.stable_pin(HOST_PATH, expected=source_pin)
    return environment['verify'], dict(host_pin=source_pin,
        original_verify_ast_sha256=hashlib.sha256(ast.dump(original, include_attributes=False).encode()).hexdigest(),
        replacement_count=1, reverse_replacement_restores_original_AST=True,
        original_globals_copied_not_mutated=True)


def charged_snapshot(plan, bindings, started, extra_bytes):
    """Original full check plus the explicit outside-repository audit copy."""
    resources = host.make_resources(plan, bindings, started)
    original = resources.full('saved_metadata_recovery')['snapshot']
    values = original['values']
    charged = dict(fresh_reserved_bytes=values['fresh_reserved_bytes'] + extra_bytes,
        history_reserved_bytes=values['history_reserved_bytes'] + extra_bytes,
        own_source_reserved_bytes=values['own_source_reserved_bytes'] + extra_bytes,
        free_after_reserves_bytes=values['free_after_reserves_bytes'] - extra_bytes)
    checks = dict(fresh=charged['fresh_reserved_bytes'] < host.FRESH_BUDGET_BYTES,
        history=charged['history_reserved_bytes'] < pf.CAPS['history_bytes'],
        source=charged['own_source_reserved_bytes'] < host.SOURCE_BOUND,
        free=charged['free_after_reserves_bytes'] >= pf.CAPS['free_floor_bytes'])
    pf.need(all(checks.values()), 'recovery source copy resource charge')
    return dict(original_values=values, additional_external_audit_copy_bytes=extra_bytes,
                charged_values=charged, checks=checks)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--plan-pin', required=True)
    parser.add_argument('--result-pin', required=True)
    parser.add_argument('--recovery-source-pin', required=True)
    args = parser.parse_args(argv)
    started = AUDIT_STARTED
    pp, rp, cp = map(json.loads, (args.plan_pin, args.result_pin, args.recovery_source_pin))
    pf.need(pp['path'] == str(CONTROL / 'PLAN.json') and pp['sha256'] == PLAN_SHA,
            'exact original PLAN')
    pf.need(cp['path'] == str(CANONICAL), 'fixed canonical recovery source')
    pf.stable_pin(CANONICAL, expected=cp)
    own = pf.stable_pin(Path(__file__).resolve())
    pf.need(Path(own['path']).is_relative_to('/private/tmp') and
            own['sha256'] == cp['sha256'] and own['size_bytes'] == cp['size_bytes'],
            'explicit identical external audit entry point')
    pf.stable_pin(pp['path'], expected=pp)
    pf.need(rp['path'] == str(OUTPUT / 'RESULT.json') and rp['sha256'] == RESULT_SHA and
            type(rp['size_bytes']) is int and rp['size_bytes'] == RESULT_BYTES,
            'one exact saved RESULT')
    pf.stable_pin(rp['path'], expected=rp)
    plan = pf.read_json(pp)
    bindings = pf.read_json(plan['binding_manifest_pin'])
    before = charged_snapshot(plan, bindings, started, own['size_bytes'])
    fn, derivation = derive_saved_verifier()
    original_verify, original_read = host.verify, pf.read_json
    value = fn(pp, rp)
    pf.need(value['status'] == 'PASS_SAVED_UPSTREAM303_EVIDENCE' and
            value['execution_status'] == 'STOPPED_NO_RETRY' and value['completed_stages'] == [] and
            value['native_started'] is False and value['diagnostic_error'] is None,
            'stopped saved evidence remains stopped')
    diagnostic = value['upstream303_diagnostic']
    compact_diagnostic = compact_diagnostic_fields(diagnostic)
    del diagnostic, value
    after = charged_snapshot(plan, bindings, started, own['size_bytes'])
    elapsed, peak = host.owner_budget(started)
    pf.need(host.verify is original_verify and pf.read_json is original_read,
            'no source or global replacement')
    for q in (pp, rp, cp, own, derivation['host_pin']):
        pf.stable_pin(q['path'], expected=q)
    print(json.dumps(dict(schema='A1B2A3_UPSTREAM303_SAVED_METADATA_RECOVERY_VERIFICATION_V1',
        status='PASS_SAVED_UPSTREAM303_EVIDENCE_RECOVERY', execution_status='STOPPED_NO_RETRY',
        plan_pin=pp, result_pin=rp, recovery_source_pin=cp, execution_copy_pin=own,
        original_host_cli_exit_code=1, original_cli_refusal='metadata too large after RESULT was saved',
        original_generic_metadata_bound_bytes=16*2**20, exact_result_only_bound_bytes=RESULT_LIMIT,
        platform_probe_before_process_ban=True, actual_platform=PLATFORM_PROBE,
        platform_probe_seconds=PLATFORM_PROBE_SECONDS,
        all_other_metadata_uses_original_loader=True, original_verifier_derivation=derivation,
        full_saved_verification_performed=True, compact_diagnostic=compact_diagnostic,
        resource_before=before, resource_after=after, elapsed_seconds=elapsed,
        host_sampled_peak_rss_bytes=peak, hard_memory_ceiling_proven=False,
        native_started=False, retry_performed=False, completed_stages=[],
        scientific_acceptance=False), allow_nan=False, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(dict(status='REFUSED_SAVED_METADATA_RECOVERY', reason=repr(error),
                              native_started=False)), file=sys.stderr)
        raise SystemExit(1)
