#!/usr/bin/env python3
"""Freeze/check 274--276 read-only Host admission. There is no execution command.

Historical receipts retain their original identities. New admission binds the
current files and durable recovery independently. A passing check authorizes
only this read-only Host; future transport needs a new execution admission.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import sys
import threading
import time

STARTED = time.monotonic()


def ban_process(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.posix_spawn', 'os.fork')) or event == 'os.system':
        raise RuntimeError('read-only admission prohibits all child processes and transport')


sys.addaudithook(ban_process)  # Before any project import.
if not sys.dont_write_bytecode or not sys.flags.no_user_site:
    raise RuntimeError('Python -B -S/-s is required before importing project sources')
import a1b2a3_identity_recertification as r
import rebind_a1b2a3_saved as rebinding

ROOT = Path('${SPOT_ROOT}')
A = ROOT / 'validation/artifacts'
C = A / 'a1b2a3-upstream276-admission-20261026'
OUT = A / 'a1b2a3-axial-upstream276-test-20261024'
OLD_PLAN = A / 'a1b2a3-axial-upstream276-plan-20261024/PLAN.json'
SCHEMA = 'A1B2A3_UPSTREAM276_READONLY_ADMISSION_PLAN_V1'
BINDINGS_PIN = {
    'identity': [16777234, 9405619, 33152, 1, 319517, 1792956354783482916, 1792956354783829833],
    'path': str(A / 'a1b2a3-identity-recovery-20261026/bindings/BINDINGS.json.gz'),
    'sha256': '1a9ac09ed0a1a42468967c5fc80cca5327bdfd2af488915c8d980574ea1e12fe',
    'size_bytes': 319517,
}
PRESERVATION_SHA = '6a6c8bfc4924542bb5bad01721911b098786e586c7802a03a0a6bae8dc8b6a44'
LIMITS = dict(axial_wall_cpu_seconds=20, host_seconds=300, rss_bytes=512 * 2**20,
              threads=1, attempts=1, retries=0, output_bytes=128 * 2**20,
              log_bytes=32 * 2**20, control_bytes=2 * 2**20)
QUALIFICATION = dict(transport_authorized=False, transport_started=False,
    execution_admitted=False, old_host_verified=False, old_full_history_reproduced=False,
    scientific_acceptance=False, historical_integrity='PARTIAL: 6 recovered, 9 unresolved',
    future_execution_requires_new_admission=True,
    same_host_child_rss_probe_performed=False, execution_claim_created=False)
OWN_SOURCE_NAMES = tuple(name + '.py' for name in (
    'a1b2a3_upstream276_admission', 'a1b2a3_upstream276_admission_checks',
    'a1b2a3_upstream276_admission_history', 'a1b2a3_upstream276_admission_resources',
    'test_a1b2a3_upstream276_admission', 'test_a1b2a3_upstream276_admission_checks',
    'test_a1b2a3_upstream276_admission_history', 'test_a1b2a3_upstream276_admission_resources',
    'a1b2a3_identity_recertification', 'rebind_a1b2a3_saved'))


def absent_outputs():
    for path in (OUT, OLD_PLAN):
        r._no_links(path)
        r.need(not path.exists(), 'old execution path unexpectedly exists: ' + str(path))


def environment(check):
    check()
    r.need(sys.dont_write_bytecode and sys.flags.no_user_site, 'Python -B -S/-s required')
    expected = '${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12'
    r.need(Path(sys.executable).resolve() == Path(expected).resolve(), 'unexpected Python runtime')
    names = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
    r.need(all(os.environ.get(k) == '1' for k in names), 'single-thread environment required')
    pin = r.stable_current_pin(Path(sys.executable).resolve(), checkpoint=check,
                              allow_tool_hardlink=True)
    uname = os.uname()  # A direct system call; platform.platform() can spawn helpers.
    return dict(python_pin=pin, python_version=sys.version, sys_platform=sys.platform,
                os_uname=list(uname), machine=uname.machine, uid=os.getuid(), euid=os.geteuid(),
                no_bytecode=True, no_user_site=True, threads={k: '1' for k in names})


def preservation(check):
    p = C / 'PRESERVATION_START.json.gz'
    pin = r.stable_current_pin(p, checkpoint=check)
    r.need(pin['sha256'] == PRESERVATION_SHA, 'preservation anchor changed')
    saved = rebinding.read_pin(pin, check, compressed=True)
    r.need(saved['schema'] == 'A1B2A3_276_ADMISSION_PRESERVATION_START_V1' and
           saved['count'] == 63 and saved['bytes'] == 259137195, 'preservation scope changed')
    rebinding.check_trees({saved['root']: saved['entries']}, check)
    for expected in saved['files']:
        got = r.stable_current_pin(expected['path'], checkpoint=check)
        r.need(rebinding.exact(got, expected), 'previous recovery/backup changed')
    return pin


def current_sources(check):
    paths = {ROOT / 'validation/axial_material' / name for name in OWN_SOURCE_NAMES}
    for module in tuple(sys.modules.values()):
        value = getattr(module, '__file__', None)
        if value:
            p = Path(value).absolute()
            if p.is_relative_to(ROOT) and p.suffix == '.py':
                paths.add(p)
    return {str(p): r.stable_current_pin(p, checkpoint=check) for p in sorted(paths)}


def resource_caps(authorization_pin, check):
    caps = dict(fresh_cap_bytes=2**31, source_cap_bytes=8 * 2**20)
    if authorization_pin is None:
        return caps
    r.need(authorization_pin['path'] == str(C / 'RESOURCE_AUTHORIZATION.json'),
           'authorization belongs to another round')
    current = r.stable_current_pin(authorization_pin['path'], checkpoint=check)
    r.need(rebinding.exact(current, authorization_pin), 'authorization pin differs')
    approval = rebinding.read_pin(current, check)
    r.need(approval['schema'] == 'A1B2A3_UPSTREAM276_ADMISSION_RESOURCE_AUTHORIZATION_V1' and
           approval['scope'] == str(C) and approval['transport_authorized'] is False and
           rebinding.exact(approval['unchanged_limits'], LIMITS) and
           type(approval['user_statement']) is str and len(approval['user_statement']) > 0,
           'authorization scope or unchanged limits differ')
    requested = approval['approved_caps']
    r.need(set(requested) == set(caps), 'unexpected cap exception')
    for key in caps:
        r.need(type(requested[key]) is int and requested[key] >= caps[key], 'invalid cap exception')
    return requested


def collect(check):
    absent_outputs()
    identity = rebinding.check_saved(BINDINGS_PIN, check)
    preserve = preservation(check)
    import a1b2a3_upstream276_admission_checks as core
    import a1b2a3_upstream276_admission_history as history
    import a1b2a3_upstream276_admission_resources as resources
    before = current_sources(check)
    value = dict(identity=identity, environment=environment(check), preservation_pin=preserve,
                 candidate_and_inputs=core.collect_evidence(check),
                 historical_evidence=history.collect_evidence(check))
    after = current_sources(check)
    for path, pin in before.items():
        r.need(rebinding.exact(after[path], pin), 'admission module changed during validation')
    value['admission_source_pins'] = after
    preservation(check)
    absent_outputs()
    return value


def validate_shape(plan):
    r.need(set(plan) == {'schema', 'qualification', 'limits', 'bindings_pin', 'evidence',
        'resource_caps', 'authorization_pin', 'future_output', 'admission_kind'}, 'PLAN shape differs')
    r.need(plan['schema'] == SCHEMA and rebinding.exact(plan['qualification'], QUALIFICATION) and
           rebinding.exact(plan['limits'], LIMITS) and rebinding.exact(plan['bindings_pin'], BINDINGS_PIN),
           'PLAN qualification, limits or binding changed')
    r.need(plan['future_output'] == str(OUT) and
           plan['admission_kind'] in ('DRAFT', 'READONLY_HOST'), 'PLAN role differs')


def current_evidence_pins(plan):
    """Merge only current references; never reinterpret nested historical pins."""
    evidence = plan['evidence']
    scopes = [evidence['candidate_and_inputs']['required_pins'],
              evidence['historical_evidence']['required_pins'],
              evidence['admission_source_pins']]
    pins = {}
    def add(pin):
        r._pin(pin, allow_tool_hardlink=pin['path'] in r.APPROVED_SYSTEM_TOOLS)
        old = pins.setdefault(pin['path'], pin)
        r.need(rebinding.exact(old, pin), 'conflicting current reference: ' + pin['path'])
    for scope in scopes:
        r.need(type(scope) is dict and scope, 'current evidence scope absent')
        for name, pin in scope.items():
            r.need(name == pin['path'], 'current evidence pathname differs')
            add(pin)
    for pin in (plan['bindings_pin'], evidence['environment']['python_pin'],
                evidence['preservation_pin']):
        add(pin)
    if plan['authorization_pin'] is not None:
        add(plan['authorization_pin'])
    return pins


def recheck_current_evidence(plan, check):
    for path, pin in sorted(current_evidence_pins(plan).items()):
        got = r.stable_current_pin(path, checkpoint=check,
                                  allow_tool_hardlink=path in r.APPROVED_SYSTEM_TOOLS)
        r.need(rebinding.exact(got, pin), 'current evidence changed at final gate: ' + path)
    absent_outputs()


def resource_report(plan, check):
    import a1b2a3_upstream276_admission_resources as resources
    sources = [ROOT / 'validation/axial_material' / name for name in OWN_SOURCE_NAMES]
    return resources.collect_evidence(check, extra_sources=sources, **plan['resource_caps'])


def budget_failures(report):
    gates = report['gates']
    r.need(report['implementation_source_inventory_complete'] is True and
           report['pending_expected_source_paths'] == [], 'resource source inventory incomplete')
    r.need(type(gates) is dict and set(gates) == {'fresh', 'source', 'history', 'free', 'output'} and
           all(type(v) is bool for v in gates.values()),
           'resource gates absent or non-boolean')
    return sorted(k for k, value in gates.items() if not value)


def publish(path, plan, check):
    validate_shape(plan)
    return publish_document(path, plan, check)


def publish_document(path, value, check):
    r.need(path.parent == C, 'new control directory required')
    packed = gzip.compress((json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False) + '\n').encode(), compresslevel=6, mtime=0)
    r.need(control_bytes(check) + len(packed) < LIMITS['control_bytes'],
           '2 MiB control cap before publication')
    pin = rebinding.atomic_json_gzip(path, value, check)
    r.need(pin['size_bytes'] == len(packed) and pin['sha256'] == hashlib.sha256(packed).hexdigest(),
           'published encoding differs from budgeted bytes')
    r.need(control_bytes(check) < LIMITS['control_bytes'], '2 MiB control cap after publication')
    return pin


def control_bytes(check):
    current_bytes = 0
    for p in C.rglob('*'):
        check(); r._no_links(p)
        if p.is_file():
            current_bytes += p.stat().st_size
    return current_bytes


def prepare(check, *, draft, authorization_pin=None):
    target = C / ('DRAFT_PLAN.json.gz' if draft else 'PLAN.json.gz')
    r.need(not target.exists(), 'PLAN publication is exclusive')
    caps = resource_caps(authorization_pin, check)
    evidence = collect(check)
    plan = dict(schema=SCHEMA, qualification=QUALIFICATION, limits=LIMITS,
        bindings_pin=BINDINGS_PIN, evidence=evidence, resource_caps=caps,
        authorization_pin=authorization_pin, future_output=str(OUT),
        admission_kind='DRAFT' if draft else 'READONLY_HOST')
    report = resource_report(plan, check)
    failed = budget_failures(report)
    r.need(draft or not failed, 'resource admission refused: ' + ','.join(failed))
    recheck_current_evidence(plan, check)
    pin = publish(target, plan, check)
    return dict(status='DRAFT_WITH_RESOURCE_BLOCKS' if failed else
                ('PASS_DRAFT_CHECKS' if draft else 'PASS_READONLY_HOST_ADMISSION'),
                plan_pin=pin, resource_report=report, blocked_gates=failed,
                read_only_host_admitted=not draft and not failed, **QUALIFICATION)


def check_plan(pin, check):
    r.need(pin['path'] in (str(C / 'PLAN.json.gz'), str(C / 'DRAFT_PLAN.json.gz')),
           'fixed new PLAN path required')
    actual = r.stable_current_pin(pin['path'], checkpoint=check)
    r.need(rebinding.exact(actual, pin), 'PLAN full pin changed')
    plan = rebinding.read_pin(pin, check, compressed=True)
    validate_shape(plan)
    expected_kind = 'DRAFT' if Path(pin['path']).name == 'DRAFT_PLAN.json.gz' else 'READONLY_HOST'
    r.need(plan['admission_kind'] == expected_kind, 'PLAN filename and admission kind differ')
    r.need(rebinding.exact(plan['resource_caps'], resource_caps(plan['authorization_pin'], check)),
           'resource authorization differs')
    r.need(rebinding.exact(plan['evidence'], collect(check)), 'current admission evidence changed')
    report = resource_report(plan, check)
    failed = budget_failures(report)
    r.need(plan['admission_kind'] == 'DRAFT' or not failed, 'resource admission refused: ' + ','.join(failed))
    recheck_current_evidence(plan, check)
    r.need(rebinding.exact(r.stable_current_pin(pin['path'], checkpoint=check), pin), 'PLAN changed at EOF')
    return dict(status='DRAFT_WITH_RESOURCE_BLOCKS' if failed else
                ('PASS_DRAFT_CHECKS' if plan['admission_kind'] == 'DRAFT' else 'PASS_READONLY_HOST_ADMISSION'),
                plan_pin=pin, resource_report=report, blocked_gates=failed,
                read_only_host_admitted=plan['admission_kind'] == 'READONLY_HOST' and not failed,
                **QUALIFICATION)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('draft', 'prepare'):
        command = sub.add_parser(name)
        command.add_argument('--authorization-pin')
        command.add_argument('--report')
    command = sub.add_parser('check')
    command.add_argument('--plan-pin', required=True)
    command.add_argument('--report')
    args = parser.parse_args()
    budget = r.Budget(); budget.started = STARTED
    def checkpoint():
        budget.checkpoint()
        r.need(threading.active_count() == 1, 'single thread required')
    def expired(*_):
        raise r.Refusal('300 second deadline')
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 300 - (time.monotonic() - STARTED)))
    try:
        checkpoint()
        if args.command == 'check':
            result = check_plan(rebinding.decode_json(args.plan_pin.encode()), checkpoint)
        else:
            auth = rebinding.decode_json(args.authorization_pin.encode()) if args.authorization_pin else None
            result = prepare(checkpoint, draft=args.command == 'draft', authorization_pin=auth)
        checkpoint()
        result['elapsed_seconds'] = time.monotonic() - STARTED
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['peak_rss_bytes'] = int(peak if sys.platform == 'darwin' else peak * 1024)
        result['acceptance_requires_real_terminal_exit_zero'] = True
        report_pin = None
        if args.report:
            r.need(re.fullmatch(r'[A-Z][A-Z0-9_]*\.json\.gz', args.report) is not None,
                   'report must be a new control filename')
            report_pin = publish_document(C / args.report, result, checkpoint)
        summary = {k: v for k, v in result.items() if k != 'resource_report'}
        summary['resource_values'] = result['resource_report']['values']
        summary['resource_gates'] = result['resource_report']['gates']
        summary['report_pin'] = report_pin
        summary['elapsed_seconds'] = time.monotonic() - STARTED
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        summary['peak_rss_bytes'] = int(peak if sys.platform == 'darwin' else peak * 1024)
        print(json.dumps(summary, sort_keys=True, allow_nan=False))
        checkpoint()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps(dict(status='REFUSED_READONLY_HOST_ADMISSION',
            error=type(error).__name__, detail=str(error), **QUALIFICATION), sort_keys=True))
        raise SystemExit(1)
