#!/usr/bin/env python3
"""Versioned rebuilt-runtime binding; original evidence remains immutable.

Preparation and verification are read-only with respect to scientific inputs.
They never launch a child. A bounded interface comparison is required and does
not establish transport or complete physics equivalence.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import importlib.util
import json
import os
import resource
import time
from pathlib import Path
import sys

import preflight_a1b2a3_local as legacy

ROOT = legacy.ROOT
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-rebuilt-preflight-20261021'
HOST_BUNDLE = ROOT / 'validation/artifacts/a1b2a3-rebuilt-host-admission-20261021'
PREDECESSOR_HOST = ROOT / 'validation/artifacts/a1b2a3-local-host-admission-20261020'
OUT = ROOT / 'validation/artifacts/a1b2a3-engineering-rebuilt-next-local'
OLD_OUT = ROOT / 'validation/artifacts/a1b2a3-engineering-next-local'
SCHEMA = 'A1_B2_A3_REBUILT_BINDINGS_PREFLIGHT_ONLY_V1'
OLD_BINDING_SHA = '892900410f7d2661e2aecbcc5d123945ceb5ca3729bc66ffe8e95b9516d47c0c'
PREDECESSOR_SHA = {
    'PLAN.json': '8d9af6bca1cffd708a7678183e463e058c3b6e0666bda71aa15f26d222563b1b',
    'HOST_ADMISSION.json': '4613f896f1315461e601909e3c4b68acb35d1e07bc3c5cca87b0354a25308dae',
    'HOST_ADMISSION_TOOLS.json': '5306eab4d989efe3fdbe06ebc39502debe4f90a17c61e363854e59c9999b08ce',
}
COMPARISON_SOURCE = ROOT / 'runtime/a1b2a3/compare_runtime.py'
COMPARISON_REPORT = HOST_BUNDLE / 'runtime_comparison/COMPARISON.json'
COMPARISON_SOURCE_SHA = '3f63051a65c11921a725e9c4459bfa4fe22f1de7da435c65eb49196213b99bfd'
COMPARISON_SHA = '59557997583d9c60ae3109acff3e7f4a27b37f0b6a1867c29f2478bfe4358b96'
RUNTIME_SEAL_SHA = '028e628a2958c49f6215931ea21079e23c94c5a0a51448427611ee8c0c6e10e8'
CONFIG, CAPS, THREAD_ENV, NO_EXECUTION = legacy.CONFIG, legacy.CAPS, legacy.THREAD_ENV, legacy.NO_EXECUTION
Refusal, need, same_json = legacy.Refusal, legacy.need, legacy.same_json
identity, no_symlinks, stable_pin = legacy.identity, legacy.no_symlinks, legacy.stable_pin
read_json, read_pinned_bytes, write_new_json = legacy.read_json, legacy.read_pinned_bytes, legacy.write_new_json
PRESERVED_FIELDS = ('historical_plan', 'history', 'inputs', 'environment', 'semantic_preflight',
    'semantic_support', 'prepared_inputs', 'production_config', 'original_caps', 'stages',
    'expected_stage_exit_codes', 'route_success_marker', 'execution', 'historical_reports_rewritten')
RUNTIME_NAMES = {'Dragon', 'white_tracking', 'make_route_contract', 'white_fixture',
    'lib/libgfortran.5.dylib', 'lib/libquadmath.0.dylib', 'lib/libgcc_s.1.1.dylib'}


def full_pins(value):
    """Collect current full pins only; historical abbreviated references are not pins."""
    result = {}
    def walk(item):
        if isinstance(item, dict):
            if set(item) == {'path', 'sha256', 'size_bytes', 'identity'}:
                need(item['path'] not in result or same_json(result[item['path']], item), 'conflicting full pins')
                result[item['path']] = item
            else:
                for child in item.values():
                    walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)
    walk(value)
    return [result[key] for key in sorted(result)]


def verify_pins(pins):
    allowed_tools = {'/Library/Developer/CommandLineTools/usr/bin/llvm-nm',
        '/Library/Developer/CommandLineTools/usr/bin/llvm-otool', '/bin/ps',
        str((ROOT.parent / '_tools/envs/openmc-dev/bin/python3.12').resolve())}
    for pin in pins:
        stable_pin(pin['path'], expected=pin, allow_tool_hardlink=pin['path'] in allowed_tools)


def predecessor_bindings(bindings=None):
    pin = stable_pin(legacy.BUNDLE / 'local_bindings.json')
    need(pin['sha256'] == OLD_BINDING_SHA, 'original binding changed')
    old = read_json(pin)
    if bindings is not None:
        need(same_json(bindings['predecessor_binding_pin'], pin), 'predecessor binding role changed')
        for key in PRESERVED_FIELDS:
            need(same_json(bindings[key], old[key]), 'original scientific/policy field changed: ' + key)
        for name, value in old['successor_source'].items():
            need(same_json(bindings['successor_source'][name], value), 'original marker-fix source changed')
        need(set(bindings['successor_source']) == set(old['successor_source']) | {'a1b2a3_rebuilt_preflight.py'},
             'unexpected successor support source')
    return old


def predecessor_evidence(old):
    pins = {name: stable_pin(PREDECESSOR_HOST / name) for name in PREDECESSOR_SHA}
    need(all(pin['sha256'] == PREDECESSOR_SHA[name] for name, pin in pins.items()), 'original Host receipt changed')
    plan, admission, tools = (read_json(pins[name]) for name in PREDECESSOR_SHA)
    need(admission['status'] == 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION' and
         admission['host_admission_complete'] is True and admission['short_tests_completed'] is True and
         admission['engineering_run_started'] is False and admission['physics_qualified'] is False and
         admission['engineering_execution_authorized_by_this_task'] is False,
         'original Host admission scope changed')
    need(same_json(admission['plan_pin'], pins['PLAN.json']) and
         same_json(plan['binding_manifest_pin'], stable_pin(legacy.BUNDLE / 'local_bindings.json')),
         'original admission is not bound to original PLAN/inputs')
    actual = tools['actual_terminal_return']
    need(tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
         tools['original_integer_exit_code'] == 0 and type(actual['exit_code']) is int and
         actual['exit_code'] == 0 and actual.get('session_id') is None,
         'original Host tool did not close')
    need(same_json(json.loads(actual['output'].strip().splitlines()[-1])['result_pin'],
                   pins['HOST_ADMISSION.json']), 'original tool returned another admission')
    # Close all concrete receipt references, including actual smoke/FD/watchdog outputs.
    evidence = full_pins([pins, plan, admission])
    for label in ('smoke_pin', 'review_pin', 'review_tools_pin', 'guard_controls_pin'):
        report = read_json(admission[label])
        evidence += full_pins(report)
    evidence += full_pins([old['runtime'], old['prepared_inputs'], old['successor_source'],
                          old['semantic_preflight'], old['semantic_support']])
    evidence = full_pins(evidence)
    verify_pins(evidence)
    return evidence


def runtime_bindings():
    folder = BUNDLE / 'runtime'
    seal = stable_pin(folder / 'runtime.sha256')
    need(seal['sha256'] == RUNTIME_SEAL_SHA, 'unreviewed rebuilt runtime seal')
    files = {}
    for line in read_pinned_bytes(seal).decode().splitlines():
        digest, name = line.split('  ', 1)
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and name not in files and len(digest) == 64,
             'unsafe/duplicate rebuilt runtime entry')
        files[name] = stable_pin(folder / name)
        need(files[name]['sha256'] == digest, 'rebuilt runtime changed: ' + name)
    need(set(files) == RUNTIME_NAMES | {'build_report.json', 'candidate_manifest.json'}, 'rebuilt runtime inventory changed')
    candidate = read_json(files['candidate_manifest.json'])
    need(candidate['schema'] == 'A1B2A3_REBUILT_RUNTIME_CANDIDATE_V1' and
         candidate['status'] == 'PASS_SOURCE_BUILD_CANDIDATE' and
         candidate['historical_runtime_replaced'] is False and candidate['host_admitted'] is False and
         candidate['transport_executed'] is False and
         candidate['physics_equivalence_claimed'] is False, 'wrong source-build candidate provenance')
    need(same_json(candidate['runtime_files'], {name: files[name] for name in RUNTIME_NAMES}) and
         same_json(candidate['build_report_pin'], files['build_report.json']), 'candidate runtime/build report changed')
    need(candidate['old_binding_manifest_pin']['sha256'] == OLD_BINDING_SHA and
         candidate['old_binding_manifest_pin']['path'] == str(legacy.BUNDLE / 'local_bindings.json'),
         'candidate predecessor binding changed')
    verify_pins(full_pins(candidate))
    return dict(seal=seal, files=files,
        executable_roles={name: files[name] for name in ('Dragon', 'white_tracking', 'make_route_contract')})


def comparison(runtime):
    source_pin, report_pin = stable_pin(COMPARISON_SOURCE), stable_pin(COMPARISON_REPORT)
    need(source_pin['sha256'] == COMPARISON_SOURCE_SHA and report_pin['sha256'] == COMPARISON_SHA,
         'unreviewed runtime comparison source/report')
    name = 'a1b2a3_rebuilt_comparison'
    if name in sys.modules:
        module = sys.modules[name]
        need(Path(module.__file__).resolve() == COMPARISON_SOURCE, 'conflicting comparison module')
    else:
        spec = importlib.util.spec_from_file_location(name, COMPARISON_SOURCE)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    report = module.verify_report(COMPARISON_REPORT,
        expected_new_files={name: runtime['files'][name] for name in RUNTIME_NAMES})
    need(report['schema'] == 'A1B2A3_RUNTIME_COMPARISON_V1' and
         report['status'] == 'PASS_BOUNDED_INTERFACE_COMPATIBILITY' and
         all(report['qualification'][key] is False for key in
             ('complete_physics_equivalence', 'physics_qualified', 'engineering_run_started', 'transport_started')),
         'comparison scope changed')
    stable_pin(COMPARISON_SOURCE, expected=source_pin)
    stable_pin(COMPARISON_REPORT, expected=report_pin)
    return dict(source_pin=source_pin, report_pin=report_pin,
                evidence_pins=full_pins(report), complete_physics_equivalence=False,
                historical_runtime_replaced=False)


def build_bindings(expected=None):
    started = time.monotonic()
    for path in (OLD_OUT, OUT):
        no_symlinks(path)
        need(not os.path.lexists(path), 'both predecessor and successor engineering outputs must remain absent')
    checked = legacy.check_manifest(legacy.BUNDLE / 'local_bindings.json', OLD_BINDING_SHA)
    old = predecessor_bindings()
    predecessors = predecessor_evidence(old)
    runtime = runtime_bindings()
    comparison_proof = comparison(runtime)
    result = deepcopy(old)
    result.update(schema=SCHEMA, scope='Source-built successor runtime with bounded interface comparison only',
        runtime=runtime, future_output_root=str(OUT), predecessor_binding_pin=checked['manifest_pin'],
        runtime_rebinding={key: value for key, value in comparison_proof.items() if key != 'evidence_pins'},
        execution_note='No transport or engineering execution is admitted by this preflight. Original receipts and their runtime/source pins are unchanged.')
    result['successor_source']['a1b2a3_rebuilt_preflight.py'] = stable_pin(Path(__file__).resolve())
    result['provenance_pins'] = full_pins([predecessors, checked['manifest_pin'], comparison_proof,
        runtime['files']['build_report.json'], runtime['files']['candidate_manifest.json'],
        read_json(runtime['files']['candidate_manifest.json'])])
    predecessor_bindings(result)
    verify_pins(result['provenance_pins'])
    legacy.revalidate_current_graph(result)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    need(peak < CAPS['rss_mib'] * 2**20 and time.monotonic() - started < CAPS['stage_seconds'],
         'rebuilt preflight whole resource limit exceeded')
    if expected is not None:
        need(same_json(result, expected), 'rebuilt bindings/policy/provenance changed')
    return result


def check_manifest(path, expected_sha256):
    need(Path(path) == BUNDLE / 'local_bindings.json', 'fixed rebuilt binding path required')
    pin = stable_pin(path)
    need(pin['sha256'] == expected_sha256, 'rebuilt binding SHA changed')
    bindings = read_json(pin)
    need(bindings['schema'] == SCHEMA, 'rebuilt binding schema')
    build_bindings(expected=bindings)
    stable_pin(path, expected=pin)
    return dict(schema='A1B2A3_REBUILT_PREFLIGHT_RESULT_V1',
        status='PASS_REBUILT_BINDINGS_NO_EXECUTION', manifest_pin=pin,
        historical_reports_rewritten=False, execution=NO_EXECUTION)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('prepare', allow_abbrev=False)
    check = sub.add_parser('check', allow_abbrev=False)
    check.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            path = BUNDLE / 'local_bindings.json'
            need(not os.path.lexists(path), 'successor binding already exists')
            write_new_json(path, build_bindings())
            value = dict(status='PASS', manifest_pin=stable_pin(path))
        else:
            value = check_manifest(BUNDLE / 'local_bindings.json', args.manifest_sha256)
        print(json.dumps(value, sort_keys=True))
        return 0
    except (Refusal, OSError, ValueError, KeyError, RuntimeError) as error:
        print(json.dumps(dict(status='REFUSED', error=str(error))), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
