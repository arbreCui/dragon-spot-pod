#!/usr/bin/env python3
"""Local A1/B2/A3 Host: explicit admission, bounded smoke, separate engineering run.

No execution occurs on import or after preparation/admission. A complete
engineering run requires the distinct run-engineering command and a current
admission receipt. Smoke never invokes train, rank, initial, or axial.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import time

import a1b2a3_rebuilt_preflight as pf
import a1b2a3_local_guard as guard
from a1b2a3_local_resources import HostResources
from a1b2a3_local_admission import validate_evidence

ROOT = pf.ROOT
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-rebuilt-host-admission-20261021'
BINDING_PIN_SHA = 'c0075e482b0f9d12bda566b797167aecbd0fe60c1ac284710b6ea86d5e608e58'
PLAN_PATH = BUNDLE / 'PLAN.json'
OUT = ROOT / 'validation/artifacts/a1b2a3-engineering-rebuilt-next-local'
SOURCE_FILES = {k: ROOT / ('validation/axial_material/a1b2a3_' +
    ('rebuilt' if k in ('host', 'fd', 'review') else 'local') + '_' + k + '.py')
    for k in ('host', 'guard', 'fd', 'resources', 'admission', 'review')}
ENV = dict(pf.THREAD_ENV, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
STAGES = ['train', 'rank', 'white_tracking', 'make_route_contract', 'initial', 'axial']
MARKERS = {'train': 'CURRENT-B-CONTEXT-COMMON-BASIS-COMPLETE',
           'rank': 'AXMAT-RANK-RECORD-CHECK-COMPLETE',
           'white_tracking': 'AXMAT-WHITE-TRACKING-COMPLETE',
           'make_route_contract': 'ROUTE CONTRACT SEALED: global_rcon.xsm',
           'initial': 'CURRENT-B-CONTEXT-INITIAL-SYSTEM-COMPLETE',
           'axial': 'CURRENT-B-CONTEXT-AXIAL-ENGINEERING-COMPLETE'}
FALSE = dict(physics_qualified=False, AAA_qualified=False, ABA_admitted=False,
             online_BOOT_qualified=False, GLOBAL_or_PROJECT_produced=False,
             all_transitive_inputs_recertified=False)
PROBE_DECK = '''* Read-only FD probe: no ASM, SPOT, FLU or transport stage.
XSM_FILE PACK :: FILE '/dev/fd/101' ;
XSM_FILE RCON1 :: FILE '/dev/fd/102' ;
XSM_FILE RCON2 :: FILE '/dev/fd/103' ;
MODULE GREP: ABORT: END: ;
INTEGER nsnap maxone maxtwo ;
GREP: PACK :: GETVAL 'LISTDIM' 1 >>nsnap<< ;
GREP: RCON1 :: GETVAL 'FLU-CAPS' 1 >>maxone<< ;
GREP: RCON2 :: GETVAL 'FLU-CAPS' 1 >>maxtwo<< ;
IF nsnap 3 <> THEN ABORT: ; ENDIF ;
IF maxone 0 <= THEN ABORT: ; ENDIF ;
IF maxtwo 0 <= THEN ABORT: ; ENDIF ;
ECHO "LOCAL-HOST-READONLY-PACK-RCON-PASS" ;
END: ; QUIT "LIST" .
'''


def resource_contract(plan, bindings, historical_plan, **kwargs):
    """Reuse the original checks, also charging both immutable predecessor roots."""
    resource_plan = dict(plan, support_pins=dict(plan['support_pins']))
    resource_plan['support_pins'].update({f'rebuilt_evidence_{i}': pin
        for i, pin in enumerate(bindings['provenance_pins'])})
    result = HostResources(resource_plan, bindings, historical_plan, **kwargs)
    result.extra_roots.extend([pf.legacy.BUNDLE, pf.PREDECESSOR_HOST])
    result.all_roots = result.roots + result.extra_roots
    pf.need(len(result.roots) == 87 and len(result.all_roots) == len(set(result.all_roots)) and
        not any(a != b and a in b.parents for a in result.all_roots for b in result.all_roots),
        'original and successor resource roots must be distinct/nonoverlapping')
    result.external = {p for p in result.external
        if not any(p == r or r in p.parents for r in result.all_roots)}
    return result


def pin_json(path):
    return pf.read_json(pf.stable_pin(path))


def source_module(pin, name):
    pf.stable_pin(pin['path'], expected=pin)
    spec = importlib.util.spec_from_file_location(name, pin['path'])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    pf.stable_pin(pin['path'], expected=pin)
    return module


def validate_plan(plan):
    pf.need(plan['schema'] == 'A1B2A3_REBUILT_HOST_PLAN_V1' and plan['bundle'] == str(BUNDLE), 'Host plan schema/path')
    pf.need(plan['binding_manifest_pin']['path'] == str(pf.BUNDLE / 'local_bindings.json') and
            plan['binding_manifest_pin']['sha256'] == BINDING_PIN_SHA, 'sealed binding manifest required')
    pf.need(set(plan['source_pins']) == set(SOURCE_FILES), 'exact six Host sources required')
    for role, path in SOURCE_FILES.items():
        pf.need(plan['source_pins'][role]['path'] == str(path), 'Host source path substituted')
    pf.need(pf.same_json(plan['caps'], pf.CAPS) and pf.same_json(plan['production_config'], pf.CONFIG),
            'original mathematical/resource declarations required')
    pf.need(plan['engineering_stages'] == STAGES and plan['expected_engineering_exit_codes'] == [None] * 6,
            'engineering order/results changed')
    pf.need(plan['short_cap_seconds'] == 20 and type(plan['short_cap_seconds']) is int and
            type(plan['whole_smoke_seconds']) is int and plan['whole_smoke_seconds'] == 300 and
            plan['engineering_output'] == str(OUT), 'short scope/output changed')
    pf.need(plan['run_engineering_after_admission_automatically'] is False and
            pf.same_json(plan['qualification'], FALSE), 'automatic execution or qualification forbidden')
    binding = pf.read_json(plan['binding_manifest_pin'])
    expected_labels = {'readonly_probe', 'train', 'rank', 'initial', 'axial'}
    pf.need(set(plan['fd_stages']) == expected_labels, 'FD stage inventory changed')
    for label in expected_labels:
        probe = label == 'readonly_probe'
        context = BUNDLE / 'smoke/context' if probe else OUT / 'context'
        deck = (pf.stable_pin(BUNDLE / 'decks/readonly_probe.x2m') if probe else
                binding['prepared_inputs'][label + '.x2m']['prepared'])
        expected = dict(purpose='readonly_probe' if probe else 'engineering', cwd=str(context),
            deck_pin=deck, runtime_pin=binding['runtime']['executable_roles']['Dragon'],
            readonly_fd_inputs=binding['inputs']['readonly_fd_inputs'], exact_environment=ENV,
            receipt_path=str(context / (label + '.FD_before_exec.json')), cpu_seconds=20 if probe else 600)
        pf.need(pf.same_json(plan['fd_stages'][label], expected), 'FD stage roles changed')
    pf.need(pf.read_pinned_bytes(plan['fd_stages']['readonly_probe']['deck_pin']).decode() == PROBE_DECK,
            'readonly probe may not contain a numerical solve')
    return binding


def prepare_plan(controls_path):
    pf.need(not PLAN_PATH.exists() and not OUT.exists() and not pf.OLD_OUT.exists() and not (BUNDLE / 'smoke').exists(), 'fresh Host plan/output required')
    result = pf.check_manifest(pf.BUNDLE / 'local_bindings.json', BINDING_PIN_SHA)
    bindings = pf.read_json(result['manifest_pin'])
    (BUNDLE / 'decks').mkdir(exist_ok=True)
    with (BUNDLE / 'decks/readonly_probe.x2m').open('x') as stream:
        stream.write(PROBE_DECK)
    _, _, proof = guard.load_guards()
    sources = {role: pf.stable_pin(path) for role, path in SOURCE_FILES.items()}
    support = dict(preflight=pf.stable_pin(Path(pf.__file__).resolve()),
        legacy_preflight=pf.stable_pin(ROOT / 'validation/axial_material/preflight_a1b2a3_local.py'),
        comparison=pf.stable_pin(pf.COMPARISON_SOURCE),
        comparison_fd=pf.stable_pin(ROOT / 'validation/axial_material/a1b2a3_local_fd.py'),
        parser=pf.stable_pin(ROOT / 'validation/axial_material/snapshot_control_preflight.py'),
        readback=bindings['successor_source']['complete_B_engineering_context_readback.UNREADY.py'],
        deck_builder=bindings['successor_source']['small_B_engineering_decks.UNREADY.py'])
    plan = dict(schema='A1B2A3_REBUILT_HOST_PLAN_V1', bundle=str(BUNDLE),
        binding_manifest_pin=result['manifest_pin'], source_pins=sources, support_pins=support,
        guard_dependency_pins=proof['local_import_dependencies'],
        guard_evidence_pins=proof['historical_live_guard_evidence'],
        guard_controls_pin=pf.stable_pin(controls_path),
        white_fixture_pin=pf.stable_pin(BUNDLE / 'fixtures/white_input.xsm'),
        caps=pf.CAPS, production_config=pf.CONFIG, engineering_output=str(OUT),
        engineering_stages=STAGES, expected_engineering_exit_codes=[None] * 6,
        short_cap_seconds=20, whole_smoke_seconds=300, qualification=FALSE,
        run_engineering_after_admission_automatically=False, fd_stages={})
    for label in ('readonly_probe', 'train', 'rank', 'initial', 'axial'):
        probe = label == 'readonly_probe'
        context = BUNDLE / 'smoke/context' if probe else OUT / 'context'
        plan['fd_stages'][label] = dict(purpose='readonly_probe' if probe else 'engineering',
            cwd=str(context), deck_pin=pf.stable_pin(BUNDLE / 'decks/readonly_probe.x2m') if probe else
                bindings['prepared_inputs'][label + '.x2m']['prepared'],
            runtime_pin=bindings['runtime']['executable_roles']['Dragon'],
            readonly_fd_inputs=bindings['inputs']['readonly_fd_inputs'], exact_environment=ENV,
            receipt_path=str(context / (label + '.FD_before_exec.json')), cpu_seconds=20 if probe else 600)
    validate_plan(plan)
    pf.write_new_json(PLAN_PATH, plan)
    return pf.stable_pin(PLAN_PATH)


def source_check(plan_pin, review_pin, review_tools_pin):
    pf.need(Path(plan_pin['path']) == PLAN_PATH, 'fixed Host plan required')
    pf.stable_pin(plan_pin['path'], expected=plan_pin)
    plan = pf.read_json(plan_pin)
    bindings = validate_plan(plan)
    for pin in [*plan['source_pins'].values(), *plan['support_pins'].values(),
                *plan['guard_dependency_pins'], *plan['guard_evidence_pins'], plan['white_fixture_pin']]:
        pf.stable_pin(pin['path'], expected=pin)
    preflight = pf.check_manifest(Path(plan['binding_manifest_pin']['path']), BINDING_PIN_SHA)
    pf.need(pf.same_json(preflight['manifest_pin'], plan['binding_manifest_pin']), 'binding current7 changed')
    historical_plan = pf.read_json(bindings['historical_plan'])
    evidence = validate_evidence(pf.predecessor_bindings(bindings), historical_plan)
    for pin in (review_pin, review_tools_pin):
        pf.stable_pin(pin['path'], expected=pin)
        pf.need(Path(pin['path']).parent == BUNDLE, 'source review must belong to new Host')
    review, tools = pf.read_json(review_pin), pf.read_json(review_tools_pin)
    actual = tools['actual_review_return']
    pf.need(tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
            tools['original_integer_exit_code'] == 0 and type(actual['exit_code']) is int and
            actual['exit_code'] == 0 and actual.get('session_id') is None, 'source review tool not genuinely closed')
    pf.need(pf.same_json(json.loads(actual['output'].strip().splitlines()[-1])['review_pin'], review_pin),
            'review CLI returned a different artifact')
    pf.need(review['schema'] == 'A1B2A3_REBUILT_HOST_SOURCE_REVIEW_V1' and
            review['status'] == 'PASS_SOURCE_REVIEW_LOCAL_ENGINEERING_HOST' and review['failure'] is None and
            review['source_only'] is True and review['engineering_run_started'] is False and
            pf.same_json(review['plan_pin'], plan_pin) and pf.same_json(review['source_pins'], plan['source_pins']),
            'source review not bound to current Host')
    _, _, guards = guard.load_guards()
    declared = {p['path']: p for p in [*plan['source_pins'].values(), *plan['support_pins'].values(), *plan['guard_dependency_pins']]}
    for pin in guards['local_import_dependencies']:
        pf.need(pin['path'] in declared and pf.same_json(pin, declared[pin['path']]), 'undeclared local import dependency')
    resources = resource_contract(plan, bindings, historical_plan, work=OUT)
    snapshot = resources.check()
    for pin in (plan_pin, review_pin, review_tools_pin):
        pf.need(pf.identity(Path(pin['path']).lstat()) == pin['identity'], 'admission metadata changed before closure')
    return dict(schema='A1B2A3_REBUILT_HOST_SOURCE_ADMISSION_V1',
        status='PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY', plan_pin=plan_pin,
        source_pins=plan['source_pins'], review_pin=review_pin, review_tools_pin=review_tools_pin,
        evidence=evidence, guard_proof=guards, resource_snapshot=snapshot,
        engineering_run_started=False, short_tests_completed=False, **FALSE)


def copy_small(pin, destination):
    pf.stable_pin(pin['path'], expected=pin)
    pf.need(pin['size_bytes'] < 3 * 2**20, 'large scientific copies prohibited')
    pf.no_symlinks(destination)
    with Path(pin['path']).open('rb') as src, destination.open('xb') as dst:
        shutil.copyfileobj(src, dst, 2**20)
    actual = pf.stable_pin(destination)
    pf.need(actual['sha256'] == pin['sha256'] and actual['size_bytes'] == pin['size_bytes'], 'small copy mismatch')
    pf.stable_pin(pin['path'], expected=pin)
    return actual


def guarded_fd_stage(runner, plan, plan_pin, admission_pin, label, *, short):
    stage = plan['fd_stages'][label]
    cwd = Path(stage['cwd'])
    copy_small(stage['deck_pin'], cwd / (label + '.x2m'))
    manifest = dict(schema='A1B2A3_REBUILT_FD_STAGE_V1', stage_label=label,
        host_plan_pin=plan_pin, host_admission_pin=admission_pin, stage=stage)
    dest = cwd / (label + '.FD_manifest.json')
    pf.write_new_json(dest, manifest)
    manifest_pin = pf.stable_pin(dest)
    command = [str(Path(sys.executable).resolve()), '-B', plan['source_pins']['fd']['path'],
               '--manifest-pin', json.dumps(manifest_pin, sort_keys=True, separators=(',', ':'))]
    marker = 'LOCAL-HOST-READONLY-PACK-RCON-PASS' if short else MARKERS[label]
    if short:
        text = guard.execute_short(runner, cwd, label, command, cap=20, marker=marker, deck=label + '.x2m')
    else:
        text = runner.execute(cwd, label, command, 600, marker=marker, deck=label + '.x2m')
    watch = pin_json(cwd / (label + '.watchdog.json'))
    receipt = pin_json(Path(stage['receipt_path']))
    pf.need(type(watch['returncode']) is int and watch['returncode'] == 0 and
        watch['limit_failure'] is None and watch['sampled_peak_rss_mib'] < 512 and
        0 < watch['elapsed_seconds'] < watch['wall_cap_seconds'] <= (20 if short else 600) and
        watch['rss_cap_mib'] == 512 and watch['own_child_only'] is True and
        watch['command'] == command == runner.records[-1]['command'] and
        watch['pid'] == receipt['PID'] == receipt['process_group'] and
        receipt['new_child_spawned'] is False and pf.same_json(receipt['manifest_pin'], manifest_pin) and
        pf.same_json([r['pin'] for r in receipt['fixed_fd_proofs']], [r['pin'] for r in stage['readonly_fd_inputs']]),
        'parent watchdog / same-PID readonly FD proof mismatch')
    pf.need([p['fd'] for p in receipt['fixed_fd_proofs']] == [101, 102, 103] and
        all(p['readonly'] is True and p['complete_SHA_verified'] is True and p['observed_identity'] == p['pin']['identity']
            for p in receipt['fixed_fd_proofs']), 'fixed readonly descriptors changed')
    pf.need(not runner.bounded.process_group_exists(watch['pid']), 'child group remains after stage')
    return text


def readback_module(plan):
    source_module(plan['support_pins']['parser'], 'snapshot_control_preflight')
    return source_module(plan['support_pins']['readback'], 'local_engineering_readback')


def route_arguments(bindings):
    c = bindings['production_config']
    return ['global_rcon.xsm', 'PIN-ABA', *(f'{c[k]:.8E}' for k in ('eps_radial', 'eps_axial', 'eps_mccg')),
            str(c['maxout']), str(c['maxinr']), str(c['radial_acce_free']), str(c['radial_acce_accel']), 'B0']


def run_smoke(plan_pin, review_pin, review_tools_pin):
    started = time.monotonic()
    source = source_check(plan_pin, review_pin, review_tools_pin)
    source_path = BUNDLE / 'source_admission.json'
    pf.write_new_json(source_path, source)
    admission_pin = pf.stable_pin(source_path)
    plan = pf.read_json(plan_pin)
    bindings = pf.read_json(plan['binding_manifest_pin'])
    work, context = BUNDLE / 'smoke', BUNDLE / 'smoke/context'
    work.mkdir()
    context.mkdir()
    resources = resource_contract(plan, bindings, pf.read_json(bindings['historical_plan']),
                              work=work, started=started, whole_seconds=300)
    runner = guard.create_runner(work, 'SHORT_ONLY', resources, total_seconds=300 - (time.monotonic() - started))
    error = None
    try:
        guarded_fd_stage(runner, plan, plan_pin, admission_pin, 'readonly_probe', short=True)
        copy_small(plan['white_fixture_pin'], context / 'white_input.xsm')
        guard.execute_short(runner, context, 'white_tracking',
            [bindings['runtime']['executable_roles']['white_tracking']['path'], 'white_input.xsm', 'white_output.xsm'],
            cap=20, marker=MARKERS['white_tracking'])
        guard.execute_short(runner, context, 'make_route_contract',
            [bindings['runtime']['executable_roles']['make_route_contract']['path'], *route_arguments(bindings)],
            cap=20, marker=MARKERS['make_route_contract'])
        rb = readback_module(plan)
        rb.READ_CHECK = lambda: pf.need(time.monotonic() - started < 300, 'short readback deadline')
        white = rb.verify_white_tracking_copy(context / 'white_input.xsm', context / 'white_output.xsm')
        with rb._open_xsm(context / 'global_rcon.xsm') as route:
            rb.chars(route, route.root, 'SIGNATURE', 'L_RCONTRACT')
            rb.chars(route, route.root, 'CASE-NAME', 'PIN-ABA')
            rb.chars(route, route.root, 'FLU-OPTION', 'B0')
            for name, expected in [('EPS-TERMINAL', struct.pack('<3f', 2.5e-7, 5e-8, 2.5e-8)),
                ('FLU-CAPS', struct.pack('<2i', 500, 740)), ('FLU-ACCE', struct.pack('<2i', 3, 3))]:
                pf.need(rb.read_record(route, route.root, name) == expected, 'route readback differs from frozen config')
        pf.need([r['label'] for r in runner.records] == ['context/readonly_probe', 'context/white_tracking', 'context/make_route_contract'],
                'short test scope changed')
        after = resources.check()
    except BaseException as exc:
        error = exc
    report = dict(schema='A1B2A3_REBUILT_HOST_SMOKE_V1', status='PASS' if error is None else 'FAILED_NO_RETRY',
        failure=None if error is None else repr(error), plan_pin=plan_pin, source_admission_pin=admission_pin,
        actual_stages=runner.records, guard_binding=guard.runner_proof(runner),
        output_pins=[pf.stable_pin(p) for p in sorted(work.rglob('*')) if p.is_file()],
        resource_after=resources.latest, elapsed_seconds=time.monotonic() - started,
        white_readback=white if error is None else None, route_readback_passed=error is None,
        engineering_run_started=False, new_basis_computed=False, transport_started=False, **FALSE)
    pf.write_new_json(BUNDLE / 'SMOKE_RESULT.json', report)
    if error:
        raise error
    return pf.stable_pin(BUNDLE / 'SMOKE_RESULT.json')


def final_admit(plan_pin, review_pin, review_tools_pin, smoke_pin):
    source = source_check(plan_pin, review_pin, review_tools_pin)
    plan = pf.read_json(plan_pin)
    pf.need(smoke_pin['path'] == str(BUNDLE / 'SMOKE_RESULT.json'), 'fixed smoke result required')
    pf.stable_pin(smoke_pin['path'], expected=smoke_pin)
    smoke = pf.read_json(smoke_pin)
    pf.need(smoke.get('schema') == 'A1B2A3_REBUILT_HOST_SMOKE_V1' and smoke['status'] == 'PASS' and smoke['failure'] is None and
            pf.same_json(smoke['plan_pin'], plan_pin) and smoke['transport_started'] is False and
            smoke['engineering_run_started'] is False and smoke['new_basis_computed'] is False and
            smoke['route_readback_passed'] is True and smoke['white_readback'] is not None and
            0 < smoke['elapsed_seconds'] < 300, 'actual short tests required')
    pf.need(all(smoke[k] is False for k in FALSE), 'short tests cannot grant physics qualification')
    pf.stable_pin(smoke['source_admission_pin']['path'], expected=smoke['source_admission_pin'])
    short_admission = pf.read_json(smoke['source_admission_pin'])
    pf.need(short_admission.get('schema') == 'A1B2A3_REBUILT_HOST_SOURCE_ADMISSION_V1' and
        short_admission['status'] == 'PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY' and
        all(pf.same_json(short_admission[k], v) for k, v in dict(plan_pin=plan_pin,
            source_pins=plan['source_pins'], review_pin=review_pin, review_tools_pin=review_tools_pin).items()),
        'short admission source/plan/review mismatch')
    for pin in smoke['output_pins']:
        pf.stable_pin(pin['path'], expected=pin)
    outputs = {p['path']: p for p in smoke['output_pins']}
    context = BUNDLE / 'smoke/context'
    bindings = pf.read_json(plan['binding_manifest_pin'])
    pf.need([r['label'] for r in smoke['actual_stages']] ==
        ['context/readonly_probe', 'context/white_tracking', 'context/make_route_contract'], 'short stages changed')
    _, production, _ = guard.load_guards()
    for label, row in zip(('readonly_probe', 'white_tracking', 'make_route_contract'), smoke['actual_stages']):
        watch_pin = outputs[str(context / (label + '.watchdog.json'))]
        log_pin = outputs[str(context / (label + '.log'))]
        watch = pf.read_json(watch_pin)
        pf.need(row['status'] == 'PASS' and row['log_sha256'] == log_pin['sha256'] and
            row['command'] == watch['command'] and type(watch['returncode']) is int and watch['returncode'] == 0 and
            watch['limit_failure'] is None and 0 < watch['elapsed_seconds'] < watch['wall_cap_seconds'] <= 20 and
            watch['rss_cap_mib'] == 512 and watch['sampled_peak_rss_mib'] < 512 and
            watch['own_child_only'] is True and watch['liveness_group_cleanup'] is True, 'short watchdog/stage failure')
        text = pf.read_pinned_bytes(log_pin).decode(errors='replace')
        if label == 'readonly_probe':
            production.check_dragon_log(text, 'LOCAL-HOST-READONLY-PACK-RCON-PASS')
            fd_receipt = pf.read_json(outputs[str(context / 'readonly_probe.FD_before_exec.json')])
            fd_manifest_pin = outputs[str(context / 'readonly_probe.FD_manifest.json')]
            fd_manifest = pf.read_json(fd_manifest_pin)
            expected_manifest = dict(schema='A1B2A3_REBUILT_FD_STAGE_V1', stage_label='readonly_probe',
                host_plan_pin=plan_pin, host_admission_pin=smoke['source_admission_pin'], stage=plan['fd_stages']['readonly_probe'])
            expected_command = [bindings['environment']['python']['path'], '-B', plan['source_pins']['fd']['path'],
                '--manifest-pin', json.dumps(fd_manifest_pin, sort_keys=True, separators=(',', ':'))]
            pf.need(pf.same_json(fd_manifest, expected_manifest) and watch['command'] == expected_command,
                    'short probe command/manifest differs from declared stage')
            pf.need(fd_receipt['PID'] == fd_receipt['process_group'] == watch['pid'] and
                fd_receipt['schema'] == 'A1B2A3_REBUILT_FD_BEFORE_EXEC_V1' and
                fd_receipt['stage_label'] == 'readonly_probe' and fd_receipt['purpose'] == 'readonly_probe' and
                fd_receipt['cwd'] == str(context) and
                pf.same_json(fd_receipt['host_plan_pin'], plan_pin) and
                pf.same_json(fd_receipt['manifest_pin'], fd_manifest_pin) and
                pf.same_json(fd_receipt['host_admission_pin'], smoke['source_admission_pin']) and
                pf.same_json(fd_receipt['runtime_pin'], plan['fd_stages']['readonly_probe']['runtime_pin']) and
                pf.same_json(fd_receipt['stdin_deck_pin'], plan['fd_stages']['readonly_probe']['deck_pin']) and
                type(fd_receipt['stdin_readonly_fd']) is int and fd_receipt['stdin_readonly_fd'] == 0 and
                pf.same_json(fd_receipt['stdin_observed_identity'], plan['fd_stages']['readonly_probe']['deck_pin']['identity']) and
                fd_receipt['new_child_spawned'] is False and
                fd_receipt['exact_native_exec_argv'] == [plan['fd_stages']['readonly_probe']['runtime_pin']['path']] and
                [r['fd'] for r in fd_receipt['fixed_fd_proofs']] == [101, 102, 103] and
                [r['role'] for r in fd_receipt['fixed_fd_proofs']] ==
                    ['current_complete_PACK', 'original_plane1_RCON', 'original_plane2_RCON'] and
                pf.same_json([r['pin'] for r in fd_receipt['fixed_fd_proofs']],
                             [r['pin'] for r in bindings['inputs']['readonly_fd_inputs']]) and
                all(r['readonly'] is True and r['inheritable'] is True and r['complete_SHA_verified'] is True and r['observed_identity'] == r['pin']['identity']
                    for r in fd_receipt['fixed_fd_proofs']), 'short FD same-PID/readonly input proof')
        else:
            pf.need(MARKERS[label] in text.splitlines(), 'short exact marker absent')
            args = ['white_input.xsm', 'white_output.xsm'] if label == 'white_tracking' else route_arguments(bindings)
            pf.need(watch['command'] == [bindings['runtime']['executable_roles'][label]['path'], *args],
                    'short tool command not bound to plan')
    pf.stable_pin(plan['guard_controls_pin']['path'], expected=plan['guard_controls_pin'])
    controls = pf.read_json(plan['guard_controls_pin'])
    pf.need(controls['status'] == 'PASS' and controls['original_guard_class_and_MRO_unchanged'] is True and
        [row['label'] for row in controls['controls']] == ['positive', 'timeout', 'rss'] and
        all(row['status'] == 'PASS' and row['group_absent_after_original_cleanup'] is True for row in controls['controls']),
        'real guard positive/timeout/RSS controls required')
    for row in controls['controls']:
        pf.stable_pin(row['watch_pin']['path'], expected=row['watch_pin'])
        pf.need(pf.same_json(pf.read_json(row['watch_pin']), row['watch']), 'control watchdog changed')
        pf.need(row['watch']['rss_cap_mib'] == 512 and row['watch']['own_child_only'] is True and
                row['watch']['liveness_group_cleanup'] is True, 'original guard limits changed')
    positive, timeout, rss = [r['watch'] for r in controls['controls']]
    pf.need(type(positive['returncode']) is int and positive['returncode'] == 0 and positive['limit_failure'] is None and
        'wall cap' in timeout['limit_failure'] and timeout['returncode'] != 0 and
        '512 MiB' in rss['limit_failure'] and rss['returncode'] != 0 and rss['sampled_peak_rss_mib'] >= 512,
        'guard negative control was not exercised')
    source.update(schema='A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1',
        status='PASS_LOCAL_ENGINEERING_HOST_ADMISSION', host_admission_complete=True,
        short_tests_completed=True, smoke_pin=smoke_pin, guard_controls_pin=plan['guard_controls_pin'],
        engineering_execution_authorized_by_this_task=False,
        scope='Current source, input, runtime, resource and original-guard admission for the six-stage engineering Host. Execution remains a separate command.')
    return source


def run_engineering(plan_pin, review_pin, review_tools_pin, admission_pin):
    """Explicit future entry; not invoked by prepare, smoke or admit."""
    started = time.monotonic()
    pf.stable_pin(admission_pin['path'], expected=admission_pin)
    admitted = pf.read_json(admission_pin)
    refreshed = final_admit(plan_pin, review_pin, review_tools_pin, admitted['smoke_pin'])
    pf.need(admitted.get('schema') == refreshed.get('schema') == 'A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1' and
            admitted['status'] == refreshed['status'] == 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION' and
            pf.same_json(admitted['plan_pin'], plan_pin), 'current final Host admission required')
    plan = pf.read_json(plan_pin)
    bindings = pf.read_json(plan['binding_manifest_pin'])
    OUT.mkdir()
    pf.write_new_json(OUT / 'EXECUTION_CLAIM.json', dict(plan_pin=plan_pin, admission_pin=admission_pin,
                      PID=os.getpid(), no_retry=True, started_unix=time.time()))
    context = OUT / 'context'
    context.mkdir()
    resources = resource_contract(plan, bindings, pf.read_json(bindings['historical_plan']), work=OUT, started=started)
    runner = guard.create_runner(OUT, 'ENGINEERING_ONLY', resources, total_seconds=1800 - (time.monotonic() - started))
    error, scientific = None, None
    try:
        for name in ('plane3_rcon.xsm', 'radial1.bin', 'radial2.bin', 'radial3.bin'):
            copy_small(bindings['prepared_inputs'][name]['prepared'], context / name)
        builder = source_module(plan['support_pins']['deck_builder'], 'local_original_decks')
        for label in STAGES:
            resources.check()
            if label in ('train', 'rank', 'initial', 'axial'):
                text = guarded_fd_stage(runner, plan, plan_pin, admission_pin, label, short=False)
                if label == 'rank':
                    pf.need(builder.parse_rank_admission(text, 1)['classification'] == 'VALID_RANK_INPUT_PRECISION', 'rank admission failed')
            else:
                args = ['axial_track_unmarked.xsm', 'axial_track.xsm'] if label == 'white_tracking' else route_arguments(bindings)
                runner.execute(context, label, [bindings['runtime']['executable_roles'][label]['path'], *args], 600, marker=MARKERS[label])
        rb = readback_module(plan)
        read_started, last_scan = time.monotonic(), [0.0]
        def checkpoint():
            pf.need(time.monotonic() - read_started < 600, 'scientific readback stage cap')
            if time.monotonic() - last_scan[0] >= 5:
                resources.check()
                last_scan[0] = time.monotonic()
        rb.READ_CHECK = checkpoint
        scientific = rb.verify_engineering_outputs(context, {'PACK_full_pin': bindings['inputs']['readonly_fd_inputs'][0]['pin']})
        resources.check()
    except BaseException as exc:
        error = exc
    report = dict(schema='A1B2A3_REBUILT_ENGINEERING_RESULT_V1',
        status='PASS_ENGINEERING_SIX_STAGES_READBACK' if error is None else 'FAILED_ENGINEERING_NO_RETRY',
        failure=None if error is None else repr(error), plan_pin=plan_pin, admission_pin=admission_pin,
        actual_stages=runner.records, scientific_readback=scientific, resources=resources.latest, **FALSE)
    pf.write_new_json(OUT / 'RESULT.json', report)
    if error:
        raise error
    return pf.stable_pin(OUT / 'RESULT.json')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare', allow_abbrev=False)
    prepare.add_argument('--controls', type=Path, required=True)
    for name in ('source-check', 'smoke', 'admit', 'run-engineering'):
        command = commands.add_parser(name, allow_abbrev=False)
        for field in ('plan-pin', 'review-pin', 'review-tools-pin'):
            command.add_argument('--' + field, required=True)
        if name in ('source-check', 'admit'):
            command.add_argument('--report', type=Path, required=True)
        if name == 'admit':
            command.add_argument('--smoke-pin', required=True)
        if name == 'run-engineering':
            command.add_argument('--admission-pin', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            result = prepare_plan(args.controls)
        else:
            common = [json.loads(getattr(args, key)) for key in ('plan_pin', 'review_pin', 'review_tools_pin')]
            if args.command == 'source-check':
                pf.write_new_json(args.report, source_check(*common))
                result = pf.stable_pin(args.report)
            elif args.command == 'smoke':
                result = run_smoke(*common)
            elif args.command == 'admit':
                pf.write_new_json(args.report, final_admit(*common, json.loads(args.smoke_pin)))
                result = pf.stable_pin(args.report)
            else:
                result = run_engineering(*common, json.loads(args.admission_pin))
        print(json.dumps(dict(status='PASS', result_pin=result)))
    except (pf.Refusal, OSError, ValueError, KeyError, RuntimeError) as exc:
        print(json.dumps(dict(status='REFUSED', error=str(exc))), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
