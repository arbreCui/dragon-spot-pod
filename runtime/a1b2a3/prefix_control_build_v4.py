#!/usr/bin/env python3
"""Childless GC-qualified build workers, derived without changing frozen V3.

Only the fixed GC 5/4096 policy can be emitted. Each stage requires the same
persisted qualification and preparation evidence; the qualification's paired
compile evidence is validated before any build job is issued. The supervisor
alone executes jobs, under one new complete-build clock.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT/'validation/axial_material')]
import prefix_control_build_v3 as frozen_worker

previous = frozen_worker.previous
frozen = frozen_worker.frozen
need, pin, exact = frozen_worker.need, frozen_worker.pin, frozen_worker.exact
REQUEST_SCHEMA = 'SPOT_PREFIX_BUILD_WORKER_REQUEST_V4'
BUNDLE_SCHEMA = 'SPOT_PREFIX_BUILD_JOB_BUNDLE_V4'
STATE_SCHEMA = 'SPOT_PREFIX_BUILD_WORKER_STATE_V4'
QUALIFICATION_SCHEMA = 'SPOT_PREFIX_GC_QUALIFICATION_V1'
QUALIFICATION_STATUS = 'PASS_GC5_OBJECT_EQUIVALENCE_NO_TRANSPORT'
PROBE_REQUEST_SCHEMA = 'SPOT_PREFIX_GC_PROBE_SETUP_V1'
PROBE_BUNDLE_SCHEMA = 'SPOT_PREFIX_GC_PROBE_SETUP_BUNDLE_V1'
STATUS = frozen_worker.STATUS
LIBRARIES = frozen_worker.LIBRARIES
RUNTIME_ORDER = frozen_worker.RUNTIME_ORDER
C = ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-gc'
PATHS = dict(export='/private/tmp/a1b2a3-prefix-export-20261029-09',
    build='/private/tmp/a1b2a3-prefix-build-20261029-09',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-gc'), control=str(C))
GC_POLICY = dict(ggc_min_expand=5, ggc_min_heapsize=4096)
BASELINE_POLICY = dict(ggc_min_expand=0, ggc_min_heapsize=1024)
BASELINE_GC = ('--param=ggc-min-expand=0', '--param=ggc-min-heapsize=1024')
QUALIFIED_GC = ('--param=ggc-min-expand=5', '--param=ggc-min-heapsize=4096')
JOB_FIELDS = {'label', 'argv', 'original_recipe_argv', 'cwd', 'timeout_seconds'}
REQUEST_FIELDS = {'schema', 'stage', 'owner_start', 'paths', 'tools', 'preparation_pin',
    'build_claim_pin', 'gc_qualification_pin', 'completed_commands_pin', 'state_pin', 'bundle_path', 'state_path'}
PROBE_REQUEST_FIELDS = {'schema', 'owner_start', 'paths', 'preparation_pin', 'probe_claim_pin', 'bundle_path'}


def require_policy(policy):
    need(type(policy) is dict and set(policy) == set(GC_POLICY)
         and all(type(policy[key]) is int for key in GC_POLICY) and exact(policy, GC_POLICY),
         'only qualified compiler GC 5/4096 policy is permitted')


def gc5_argv(label, argv, original_recipe_argv):
    """Change only V3's exact GC pair; verify the frozen GC5 recipe independently."""
    need(type(label) is str and type(argv) is list and type(original_recipe_argv) is list
         and all(type(value) is str for value in argv+original_recipe_argv), 'literal complete recipe argv required')
    has_gc = lambda value: '--param' in value or 'ggc-' in value
    need(not any(has_gc(value) for value in original_recipe_argv), 'original recipe cannot contain arbitrary GC parameters')
    need(argv == previous.tighter_compiler_argv(label, original_recipe_argv), 'input must be the exact frozen V3 GC0 job')
    result = list(argv)
    if label.startswith('base-'):
        positions = []
        before, after = ' '+' '.join(BASELINE_GC), ' '+' '.join(QUALIFIED_GC)
        for field in ('FFLAGS=', 'FFLAG77='):
            selected = [index for index, value in enumerate(result) if value.startswith(field)]
            need(len(selected) == 1, 'unique base compiler field required: '+field)
            index = selected[0]
            need(result[index].endswith(before) and not has_gc(result[index][:-len(before)]),
                 'exact single GC0 pair required in '+field)
            positions.append(index)
        need([index for index, value in enumerate(result) if has_gc(value)] == sorted(positions),
             'unknown or misplaced GC parameter')
        for index in positions:
            result[index] = result[index][:-len(before)]+after
    elif label.startswith(('overlay-', 'compile-')):
        need(result[-2:] == list(BASELINE_GC) and not any(has_gc(value) for value in result[:-2]),
             'exact single trailing GC0 pair required')
        result[-2:] = QUALIFIED_GC
    else:
        need(not any(has_gc(value) for value in result), 'non-compilation job cannot carry GC parameters')
    need(result == frozen.legacy().bounded_compiler_argv(label, original_recipe_argv),
         'qualified argv differs from the frozen GC5 recipe')
    return result


def qualified_job(row):
    need(type(row) is dict and set(row) == JOB_FIELDS, 'exact generated job fields required')
    return dict(row, argv=gc5_argv(row['label'], row['argv'], row['original_recipe_argv']))


def metadata_jobs(tools, build):
    return [qualified_job(row) for row in frozen_worker.metadata_jobs(tools, build)]


def compilation_jobs(manifest, tools, build, order, python):
    return [qualified_job(row) for row in frozen_worker.compilation_jobs(manifest, tools, build, order, python)]


def dependency_job(tools, build, index):
    return qualified_job(frozen_worker.dependency_job(tools, build, index))


def closure_jobs(tools, build, index, dependencies):
    return [qualified_job(row) for row in frozen_worker.closure_jobs(tools, build, index, dependencies)]


def validate_qualification(request, receipt, check, validator=None):
    expected = receipt.get('gc_qualification_pin')
    need(type(expected) is dict and expected.get('path') == str(C/'GC_QUALIFICATION.json.gz')
         and exact(request.get('gc_qualification_pin'), expected), 'same fixed preparation GC qualification required')
    report = frozen_worker.read_pin(expected)
    need(report.get('schema') == QUALIFICATION_SCHEMA and report.get('status') == QUALIFICATION_STATUS,
         'actual successful paired GC qualification required')
    require_policy(report.get('gc_policy'))
    need(exact(report.get('baseline_gc_policy'), BASELINE_POLICY), 'fixed GC0 baseline required')
    need(report.get('scope') == str(C), 'GC qualification belongs to a different candidate scope')
    check()
    # The resource validator checks actual paired command/tool receipts,
    # objects, identities, shared probe clock and complete resource gates.
    if validator is not None:
        validator(report, check)
    check()
    return report


def _verify_loaded_sources(receipt, check):
    sources = receipt['source_pins']
    need(type(sources) is dict and len(sources) == 103, 'complete frozen95 plus eight new sources required')
    authorized = {row['path']: row for row in sources.values()}
    for module in tuple(sys.modules.values()):
        value = getattr(module, '__file__', None)
        if value and Path(value).suffix == '.py' and Path(value).is_absolute() and Path(value).is_relative_to(ROOT):
            path = str(Path(value).resolve())
            need(path in authorized, 'loaded worker source is outside authorized closure: '+path)
            expected = authorized[path]
            need(pin(path) == {key: expected[key] for key in ('path', 'size_bytes', 'sha256')},
                 'loaded worker source changed: '+path)
            check()


def run_worker(request, request_pin, *, validate_receipt=None, validate_gc=None):
    need(type(request) is dict and set(request) == REQUEST_FIELDS and request.get('schema') == REQUEST_SCHEMA
         and request.get('stage') in ('prepare', 'metadata', 'libraries', 'next', 'final'), 'exact V4 worker request required')
    started = request['owner_start']
    need(type(started) in (int, float) and started <= time.monotonic() < started+300, 'original complete-build owner clock required')
    need(exact(request['paths'], PATHS), 'fixed GC-qualified candidate paths required')
    receipt = frozen_worker.read_pin(request['preparation_pin'])
    need(request['preparation_pin']['path'] == str(C/'PREPARATION_BUILD.json.gz')
         and receipt.get('operation') == 'build', 'fixed formal build preparation required')
    need(exact(receipt['paths'], PATHS), 'worker differs from qualified preparation scope')
    launch = frozen_worker.validate_launch(request, receipt)
    need(type(launch) is dict and set(launch) == {'schema', 'operation', 'owner_started', 'owner_pid',
         'preparation_pin', 'limits', 'paths', 'transport_started'}
         and launch.get('operation') == 'build', 'exact formal build launch fields required')
    need(exact(request['tools'], dict(aliases=receipt['tool_aliases'], pins=receipt['tool_pins'])),
         'worker tool authorization differs')
    gate = frozen_worker.WriteGate(receipt, started)
    if validate_receipt is None:
        import a1b2a3_prefix_gc_resources as resources
        # This immutable-evidence validator already delegates the complete
        # paired-evidence qualification to its independent binding owner.
        validate_receipt = resources.validate_preparation_evidence
    validate_receipt(receipt, gate.checkpoint)
    validate_qualification(request, receipt, gate.checkpoint, validate_gc)
    _verify_loaded_sources(receipt, gate.checkpoint)
    for key in ('bundle_path', 'state_path'):
        output = previous.clean_path(request[key])
        need(output.parent == C and not output.exists(), 'exclusive current control publication required')
    rows = frozen_worker.read_pin(request['completed_commands_pin'])
    candidate = None
    if request['stage'] == 'prepare':
        need(request['state_pin'] is None and rows == [], 'fresh qualified worker preparation required')
        state, jobs = frozen_worker.prepare_state(request, receipt, gate)
        state.update(schema=STATE_SCHEMA, gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY))
        state['report'].update(gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY))
    else:
        state = frozen_worker.read_pin(request['state_pin'])
        need(state.get('schema') == STATE_SCHEMA and state['next_stage'] == request['stage']
             and state['owner_start'] == started and exact(state['paths'], PATHS)
             and exact(state['preparation_pin'], request['preparation_pin'])
             and exact(state['build_claim_pin'], request['build_claim_pin'])
             and exact(state['gc_qualification_pin'], request['gc_qualification_pin']), 'qualified worker state scope/phase differs')
        require_policy(state.get('gc_policy'))
        need(exact(state['report'].get('gc_qualification_pin'), request['gc_qualification_pin'])
             and exact(state['report'].get('gc_policy'), GC_POLICY), 'qualified build-report lineage differs')
        completed = frozen_worker.validate_completed(rows, state)
        need(all(row['owner_pid'] == launch['owner_pid'] for row in rows), 'commands belong to a different complete-build owner')
        if request['stage'] == 'metadata':
            jobs = frozen_worker.metadata_state(state, receipt, completed)
        elif request['stage'] == 'libraries':
            jobs = frozen_worker.libraries_state(state, receipt, completed, gate)
        elif request['stage'] == 'next':
            jobs = frozen_worker.next_state(state, receipt, completed, gate)
        else:
            candidate = frozen_worker.finalize_state(state, receipt, rows, gate)
            jobs = []
    jobs = [qualified_job(row) for row in jobs]
    state['issued_jobs'].extend(jobs)
    need(len({row['label'] for row in state['issued_jobs']}) == len(state['issued_jobs']), 'duplicate qualified job')
    state['stage_history'].append(dict(stage=request['stage'], request_pin=request_pin,
        completed_commands_pin=request['completed_commands_pin'], previous_state_pin=request['state_pin']))
    state_pin = frozen_worker._write_json(gate, Path(request['state_path']), state)
    bundle = dict(schema=BUNDLE_SCHEMA, status=STATUS, request_pin=request_pin, owner_start=started,
        stage=request['stage'], source_manifest_sha256=state['source_manifest_sha256'],
        gc_policy=dict(GC_POLICY), gc_qualification_pin=request['gc_qualification_pin'],
        jobs=jobs, env=state['env'], next_stage=state['next_stage'], state_pin=state_pin)
    if candidate is not None:
        bundle['candidate_manifest_pin'] = candidate
    bundle_pin = frozen_worker._write_json(gate, Path(request['bundle_path']), bundle)
    gate.checkpoint()
    return dict(status=STATUS, stage=request['stage'], bundle_pin=bundle_pin, next_stage=state['next_stage'],
                gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY),
                transport_executed=False, initialization_executed=False)


def run_probe_setup(request, request_pin, *, validate_receipt=None):
    """Prepare the same fresh complete source tree, without issuing native jobs."""
    need(type(request) is dict and set(request) == PROBE_REQUEST_FIELDS
         and request.get('schema') == PROBE_REQUEST_SCHEMA, 'exact probe setup request required')
    started = request['owner_start']
    need(type(started) in (int, float) and started <= time.monotonic() < started+300,
         'original bounded probe owner clock required')
    need(exact(request['paths'], PATHS), 'fixed probe source paths required')
    need(request['preparation_pin']['path'] == str(C/'PREPARATION_PROBE.json.gz'),
         'fixed probe preparation required')
    receipt = frozen_worker.read_pin(request['preparation_pin'])
    need(receipt.get('operation') == 'probe' and exact(receipt['paths'], PATHS)
         and 'gc_qualification_pin' not in receipt, 'unqualified probe preparation scope required')
    need(request['probe_claim_pin']['path'] == str(C/'PROBE_LAUNCH.json.gz'), 'fixed probe launch required')
    launch = frozen_worker.read_pin(request['probe_claim_pin'])
    need(type(launch) is dict and set(launch) == {'schema', 'operation', 'owner_started', 'owner_pid',
         'preparation_pin', 'limits', 'paths', 'transport_started'}
         and launch['schema'] == 'SPOT_PREFIX_GC_PROBE_LAUNCH_V1' and launch['operation'] == 'probe'
         and launch['owner_started'] == started and type(launch['owner_pid']) is int
         and launch['owner_pid'] == os.getppid() and launch['owner_pid'] > 0
         and exact(launch['preparation_pin'], request['preparation_pin'])
         and exact(launch['limits'], receipt['limits']) and exact(launch['paths'], PATHS)
         and launch['transport_started'] is False, 'probe launch owner/scope/clock differs')
    gate = frozen_worker.WriteGate(receipt, started)
    if validate_receipt is None:
        import a1b2a3_prefix_gc_resources as resources
        validate_receipt = resources.validate_probe_preparation_receipt
    validate_receipt(receipt, gate.checkpoint)
    _verify_loaded_sources(receipt, gate.checkpoint)
    output = previous.clean_path(request['bundle_path'])
    need(output == C/'PROBE_SETUP_BUNDLE.json.gz' and not output.exists(), 'exclusive fixed probe bundle required')
    state, unused_jobs = frozen_worker.prepare_state(dict(request, build_claim_pin=request['probe_claim_pin']), receipt, gate)
    need(len(unused_jobs) == 9 and not state['issued_jobs'], 'source setup cannot execute or issue native jobs')
    bundle = dict(schema=PROBE_BUNDLE_SCHEMA, status='PASS_PROBE_SETUP', request_pin=request_pin,
        owner_start=started, source_manifest_sha256=state['source_manifest_sha256'], env=state['env'],
        source_manifest_pin=state['report']['source_manifest'], source_summary=state['report']['source_summary'])
    bundle_pin = frozen_worker._write_json(gate, output, bundle)
    gate.checkpoint()
    return dict(status='PASS_PROBE_SETUP', bundle_pin=bundle_pin, transport_executed=False,
                initialization_executed=False, native_commands_executed=0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--request-pin')
    inputs.add_argument('--probe-request-pin')
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'worker Python -B -s -S required')
    sys.addaudithook(frozen_worker.deny_child_processes)
    request_pin = frozen_worker.decode((args.request_pin or args.probe_request_pin).encode())
    request = frozen_worker.read_pin(request_pin)
    run = run_worker if args.request_pin else run_probe_setup
    print(json.dumps(run(request, request_pin), sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
