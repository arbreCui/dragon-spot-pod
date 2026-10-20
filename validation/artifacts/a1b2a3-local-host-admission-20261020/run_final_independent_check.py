#!/usr/bin/env python3
"""Read-only independent closure check; never imports the Host or runs native code."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
BUNDLE = Path(__file__).resolve().parent
OUT = ROOT / 'validation/artifacts/a1b2a3-engineering-next-local'
REVIEW_SOURCE = ROOT / 'validation/axial_material/a1b2a3_local_review.py'
if hashlib.sha256(REVIEW_SOURCE.read_bytes()).hexdigest() != '47df34a4c78068467626533805e0eac81e108bdfcbb799a94c9d083bd0221aa4':
    raise RuntimeError('frozen independent review source changed')
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('independent_frozen_source_review', REVIEW_SOURCE)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
need, same = review.need, review.same
START = time.monotonic()
OBSERVED = {}


def pin(path, expected_sha=None):
    value = review.pin_new(Path(path))
    if expected_sha:
        need(value['sha256'] == expected_sha, 'independently observed report SHA changed')
    OBSERVED[value['path']] = value
    return value


def read(pin_value):
    raw = review.pinned_bytes(pin_value)
    OBSERVED[pin_value['path']] = pin_value
    return review.decode(raw)


def file_json(name, sha=None):
    value = pin(BUNDLE / name, sha)
    return value, read(value)


def genuine(path, field, artifact, output_key):
    tool_pin = pin(path)
    receipt = read(tool_pin)
    actual = receipt[field]
    need(receipt['observed_closed'] is True and type(receipt['original_integer_exit_code']) is int
         and receipt['original_integer_exit_code'] == 0 and type(actual['exit_code']) is int
         and actual['exit_code'] == 0 and actual.get('session_id') is None, 'tool is not actually closed integer zero')
    terminal = review.decode(actual['output'].strip().splitlines()[-1])
    need(same(terminal[output_key], artifact), 'actual tool returned another artifact pin')
    return tool_pin


def load_pure_source(value, name):
    review.pinned_bytes(value)
    spec = importlib.util.spec_from_file_location(name, value['path'])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    review.current(value)
    return module


def identity_only(value):
    path = review.clean(value['path'])
    need(same(review.identity(path.lstat()), value['identity']), 'bound current7 changed')


def absent_group(pid):
    need(type(pid) is int and pid > 0, 'positive typed process-group ID required')
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def main():
    target = BUNDLE / 'FINAL_INDEPENDENT_CHECK.json'
    need(not os.path.lexists(target), 'exclusive fresh final report required')
    plan_pin, plan = file_json('PLAN.json', '8d9af6bca1cffd708a7678183e463e058c3b6e0666bda71aa15f26d222563b1b')
    review_pin, source_review = file_json('SOURCE_REVIEW.json', '0832ad2dc823b51bfba669ddf7bb4994c29451a0df75370b0fa8d20a10434709')
    smoke_pin, smoke = file_json('SMOKE_RESULT.json', 'a1f431a79a7bc24d00c384b63edbd542c4d263f5d766f98c0f23f2b24bc9c47d')
    admission_pin, admission = file_json('HOST_ADMISSION.json', '4613f896f1315461e601909e3c4b68acb35d1e07bc3c5cca87b0354a25308dae')
    review_tools = genuine(BUNDLE / 'SOURCE_REVIEW_TOOLS.json', 'actual_review_return', review_pin, 'review_pin')
    smoke_tools = genuine(BUNDLE / 'SMOKE_TOOLS.json', 'actual_terminal_return', smoke_pin, 'result_pin')
    admission_tools = genuine(BUNDLE / 'HOST_ADMISSION_TOOLS.json', 'actual_terminal_return', admission_pin, 'result_pin')
    source_recheck = review.validate(plan_pin)
    need(same(source_recheck, source_review), 'source review is no longer independently reproducible')
    bindings = read(plan['binding_manifest_pin'])
    need(admission['schema'] == 'A1B2A3_LOCAL_ENGINEERING_HOST_ADMISSION_V1'
         and admission['status'] == 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION'
         and admission['host_admission_complete'] is True and admission['short_tests_completed'] is True
         and admission['engineering_execution_authorized_by_this_task'] is False
         and admission['engineering_run_started'] is False, 'current Host admission scope/status changed')
    for name, expected in [('plan_pin', plan_pin), ('source_pins', plan['source_pins']),
                           ('review_pin', review_pin), ('review_tools_pin', review_tools),
                           ('smoke_pin', smoke_pin), ('guard_controls_pin', plan['guard_controls_pin'])]:
        need(same(admission[name], expected), 'Host admission evidence chain changed: ' + name)
    need(smoke['schema'] == 'A1B2A3_LOCAL_HOST_SMOKE_V1' and smoke['status'] == 'PASS'
         and smoke['failure'] is None and same(smoke['plan_pin'], plan_pin)
         and smoke['new_basis_computed'] is False and smoke['transport_started'] is False
         and smoke['engineering_run_started'] is False and 0 < smoke['elapsed_seconds'] < 300,
         'actual smoke did not close in its short scope')
    for value in (smoke, admission):
        need(all(value[key] is False for key in review.FALSE), 'short admission promoted physical qualification')
    short = read(smoke['source_admission_pin'])
    need(short['status'] == 'PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY', 'short-only admission missing')
    for name in ('plan_pin', 'source_pins', 'review_pin', 'review_tools_pin'):
        need(same(short[name], admission[name]), 'short and full source admissions disagree')
    for name in ('resource_snapshot',):
        need(all(admission[name]['checks'].values()) and admission[name]['retained_joint_roots'] == 87
             and admission[name]['new_engineering_root_additional'] is True, 'final resource gate failed')
    need(all(smoke['resource_after']['checks'].values()), 'post-smoke resource gate failed')

    context = BUNDLE / 'smoke/context'
    outputs = {value['path']: value for value in smoke['output_pins']}
    need(len(outputs) == len(smoke['output_pins']) == 14, 'short output inventory changed')
    need(set(outputs) == {str(path) for path in (BUNDLE / 'smoke').rglob('*') if path.is_file()},
         'actual short output namespace differs from recorded outputs')
    for value in outputs.values():
        review.pinned_bytes(value)
        OBSERVED[value['path']] = value
    labels = ['readonly_probe', 'white_tracking', 'make_route_contract']
    need([row['label'] for row in smoke['actual_stages']] == ['context/' + name for name in labels],
         'short stage allowlist changed')
    need(same(read(outputs[str(BUNDLE / 'smoke/SHORT_ONLY/stages.json')])['stages'], smoke['actual_stages']),
         'actual original runner stage ledger differs from smoke report')
    stage_facts = []
    for label, stage in zip(labels, smoke['actual_stages']):
        watch_pin, log_pin = outputs[str(context / (label + '.watchdog.json'))], outputs[str(context / (label + '.log'))]
        watch = read(watch_pin)
        need(stage['status'] == 'PASS' and stage['log_sha256'] == log_pin['sha256']
             and same(stage['command'], watch['command']) and type(watch['returncode']) is int
             and watch['returncode'] == 0 and watch['limit_failure'] is None
             and 0 < watch['elapsed_seconds'] < watch['wall_cap_seconds'] <= 20
             and watch['rss_cap_mib'] == 512 and 0 <= watch['sampled_peak_rss_mib'] < 512
             and watch['own_child_only'] is True and watch['liveness_group_cleanup'] is True
             and absent_group(watch['pid']), 'short actual watchdog/exit/group evidence failed')
        log = review.pinned_bytes(log_pin).decode()
        if label == 'readonly_probe':
            need(re.search(r'^>\|LOCAL-HOST-READONLY-PACK-RCON-PASS(?:\s|$)', log, re.M) is not None,
                 'executed readonly completion marker missing')
            fd_manifest_pin = outputs[str(context / 'readonly_probe.FD_manifest.json')]
            fd_manifest = read(fd_manifest_pin)
            expected = dict(schema='A1B2A3_LOCAL_FD_STAGE_V1', stage_label=label,
                host_plan_pin=plan_pin, host_admission_pin=smoke['source_admission_pin'], stage=plan['fd_stages'][label])
            need(same(fd_manifest, expected), 'readonly FD manifest differs from declared stage')
            command = [bindings['environment']['python']['path'], '-B', plan['source_pins']['fd']['path'],
                '--manifest-pin', json.dumps(fd_manifest_pin, sort_keys=True, separators=(',', ':'))]
            fd = read(outputs[str(context / 'readonly_probe.FD_before_exec.json')])
            need(fd['schema'] == 'A1B2A3_LOCAL_FD_BEFORE_EXEC_V1' and fd['stage_label'] == label
                 and fd['purpose'] == label and fd['cwd'] == str(context)
                 and type(fd['PID']) is int and fd['PID'] == fd['process_group'] == watch['pid']
                 and fd['new_child_spawned'] is False and fd['native_exec_observed'] is False,
                 'FD pre-exec evidence has wrong same-PID/scope')
            for key, value in [('host_plan_pin', plan_pin), ('host_admission_pin', smoke['source_admission_pin']),
                               ('manifest_pin', fd_manifest_pin), ('runtime_pin', plan['fd_stages'][label]['runtime_pin']),
                               ('stdin_deck_pin', plan['fd_stages'][label]['deck_pin'])]:
                need(same(fd[key], value), 'FD binding differs: ' + key)
            need(type(fd['stdin_readonly_fd']) is int and fd['stdin_readonly_fd'] == 0
                 and same(fd['stdin_observed_identity'], fd['stdin_deck_pin']['identity'])
                 and fd['exact_native_exec_argv'] == [fd['runtime_pin']['path']]
                 and same(fd['cpu_soft_hard_seconds'], [20, 20]), 'stdin/runtime/CPU binding differs')
            need(same([(x['fd'], x['role']) for x in fd['fixed_fd_proofs']],
                 [(101, 'current_complete_PACK'), (102, 'original_plane1_RCON'), (103, 'original_plane2_RCON')]),
                 'fixed readonly FD roles changed')
            need(same([x['pin'] for x in fd['fixed_fd_proofs']], [x['pin'] for x in bindings['inputs']['readonly_fd_inputs']])
                 and all(x['readonly'] is True and x['complete_SHA_verified'] is True and x['inheritable'] is True
                     and same(x['observed_identity'], x['pin']['identity']) for x in fd['fixed_fd_proofs']),
                 'complete-SHA readonly FD input evidence failed')
        else:
            marker = 'AXMAT-WHITE-TRACKING-COMPLETE' if label == 'white_tracking' else 'ROUTE CONTRACT SEALED: global_rcon.xsm'
            need(marker in log.splitlines(), 'full standalone small-tool success marker missing')
            args = ['white_input.xsm', 'white_output.xsm'] if label == 'white_tracking' else [
                'global_rcon.xsm', 'PIN-ABA', '2.50000000E-07', '5.00000000E-08', '2.50000000E-08', '500', '740', '3', '3', 'B0']
            command = [bindings['runtime']['executable_roles'][label]['path'], *args]
        need(same(command, watch['command']), 'actual child command differs from reviewed scope')
        stage_facts.append(dict(label=label, integer_exit_code=0, pid=watch['pid'],
            actual_group_absent_now=True, sampled_peak_rss_mib=watch['sampled_peak_rss_mib'],
            elapsed_seconds=watch['elapsed_seconds'], wall_cap_seconds=watch['wall_cap_seconds'],
            watchdog_pin=watch_pin, log_pin=log_pin))

    load_pure_source(plan['support_pins']['parser'], 'snapshot_control_preflight')
    rb = load_pure_source(plan['support_pins']['readback'], 'final_independent_xsm_readback')
    rb.READ_CHECK = lambda: need(time.monotonic() - START < 60, 'independent readback bounded deadline')
    white = rb.verify_white_tracking_copy(context / 'white_input.xsm', context / 'white_output.xsm')
    need(same(white, smoke['white_readback']) and white['status'] == 'PASS_ONLY_TWO_WHITE_MARKERS_ADDED',
         'independent white-output readback differs')
    with rb._open_xsm(context / 'global_rcon.xsm') as route:
        for name, value in [('SIGNATURE', 'L_RCONTRACT'), ('CASE-NAME', 'PIN-ABA'), ('FLU-OPTION', 'B0')]:
            rb.chars(route, route.root, name, value)
        for name, value in [('EPS-TERMINAL', struct.pack('<3f', 2.5e-7, 5e-8, 2.5e-8)),
                            ('FLU-CAPS', struct.pack('<2i', 500, 740)), ('FLU-ACCE', struct.pack('<2i', 3, 3))]:
            need(rb.read_record(route, route.root, name) == value, 'independent RCON mathematical bytes differ')
    need(smoke['route_readback_passed'] is True, 'Host route readback not closed')

    controls = read(plan['guard_controls_pin'])
    need(controls['status'] == 'PASS' and [x['label'] for x in controls['controls']] == ['positive', 'timeout', 'rss'],
         'real original-guard controls missing')
    for control in controls['controls']:
        watch = read(control['watch_pin'])
        review.pinned_bytes(control['log_pin'])
        need(control['status'] == 'PASS' and control['group_absent_after_original_cleanup'] is True
             and same(watch, control['watch']) and absent_group(watch['pid']), 'guard control watch/group evidence differs')
    positive, timeout, rss = [x['watch'] for x in controls['controls']]
    need(type(positive['returncode']) is int and positive['returncode'] == 0 and positive['limit_failure'] is None
         and timeout['returncode'] != 0 and 'wall cap' in timeout['limit_failure']
         and rss['returncode'] != 0 and '512 MiB' in rss['limit_failure'] and rss['sampled_peak_rss_mib'] >= 512,
         'guard negative controls were not actually exercised')
    regression_pin, regression = file_json('REGRESSION_RESULTS.json')
    need(regression['status'] == 'PASS' and regression['total_tests'] == 59
         and regression['engineering_run_started'] is False and regression['transport_started'] is False
         and [x['count'] for x in regression['suites']] == [29, 17, 4, 9], 'regression scope changed')
    for suite in regression['suites']:
        result = suite['actual_tool_return']
        need(suite['observed_closed'] is True and type(result['exit_code']) is int and result['exit_code'] == 0
             and result.get('session_id') is None and re.search(r'^Ran ' + str(suite['count']) + r' tests in ', result['output'], re.M)
             and result['output'].rstrip().endswith('OK'), 'regression did not actually close successfully')

    failed = admission['evidence']['original_failed_engineering_report_pin']
    need(failed['sha256'] == '47cd609b836be7903bd23384f04e78cd6b5e4d9242380de5ae210bcf79ed39d7', 'old failure SHA changed')
    old = read(failed)
    need(old['status'] == 'FAILED_CURRENT_B_SMALL_AXIAL_ENGINEERING_CONTEXT_NO_RETRY'
         and old['failure'] == "Refusal('host marker missing: ROUTE CONTRACT SEALED:')"
         and same(old['actual_child_integer_exit_codes'], [0, 0, 0, 0])
         and [x['status'] for x in old['original_stage_records']] == ['PASS', 'PASS', 'PASS', 'FAILED'],
         'historical failed Host was altered or promoted')
    need(admission['evidence']['production_execution_admitted'] is False
         and admission['evidence']['native_executed'] is False, 'historical admission scope changed')
    runtime_pins = [*bindings['runtime']['files'].values(), bindings['runtime']['seal']]
    for value in runtime_pins:
        review.pinned_bytes(value)
        OBSERVED[value['path']] = value
    history_count = absent_count = 0
    for row in bindings['history']:
        if row['current'] is None:
            need(not os.path.lexists(row['current_path']), 'historical absent role reappeared')
            absent_count += 1
        else:
            identity_only(row['current'])
            history_count += 1
    for value in [row['pin'] for row in bindings['inputs']['readonly_fd_inputs']] + [bindings['inputs']['plane3_rcon']]:
        identity_only(value)
    need(history_count == 1931 and absent_count == 59, 'final historical current7 inventory changed')
    for value in OBSERVED.values():
        review.current(value)
    need(not os.path.lexists(OUT), 'engineering output exists: engineering scope was entered')
    result = dict(schema='A1B2A3_FINAL_INDEPENDENT_LOCAL_HOST_CHECK_V1',
        status='PASS_INDEPENDENT_HOST_ADMISSION_AND_SHORT_NATIVE_CLOSURE_ONLY', failure=None,
        verifier_source_pin=pin(Path(__file__)), plan_pin=plan_pin, source_review_pin=review_pin,
        source_review_tools_pin=review_tools, smoke_pin=smoke_pin, smoke_tools_pin=smoke_tools,
        host_admission_pin=admission_pin, host_admission_tools_pin=admission_tools,
        regression_report_pin=regression_pin, actual_regression_tests=59,
        source_review_reproduced_exactly=True, actual_stages=stage_facts,
        readonly_same_PID_exec_bound_to_real_child_exit=True,
        independent_white_readback=white, independent_RCON_readback_passed=True,
        original_guard_positive_timeout_RSS_controls_verified=True,
        runtime_files_fully_rehashed=39, runtime_seal_rehashed=True,
        original_failed_report_pin=failed, original_failed_status_preserved=old['status'],
        historical_roles_current7_rechecked=history_count, historical_absent_roles_still_absent=absent_count,
        historical_input_graph_rehashed_by_this_check=False,
        scientific_input_scope='Recorded same-FD full SHA at actual readonly probe; current7 rechecked now. The 3.2 GB historical input graph was not rehashed again. No new training, initial solve, axial transport or physics proof.',
        future_engineering_output=str(OUT), future_engineering_output_absent=True,
        native_process_started_by_this_check=False, engineering_run_started=False,
        production_execution_authorized=False, elapsed_seconds=time.monotonic() - START,
        checked_small_evidence_pins=list(OBSERVED.values()), **review.FALSE)
    with target.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(status=result['status'], report_pin=review.pin_new(target)), allow_nan=False))


if __name__ == '__main__':
    main()
