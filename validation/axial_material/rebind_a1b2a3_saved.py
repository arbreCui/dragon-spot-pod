#!/usr/bin/env python3
"""Prepare/check new read-only bindings; never replay historical Host acceptance.

Only this repair's bindings directory is writable.  Historical identity fields
remain evidence.  Missing temporary records stay an explicit partial history.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import threading
import time
import zlib

STARTED = time.monotonic()


def _ban(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.posix_spawn', 'os.fork')) or event == 'os.system':
        raise RuntimeError('process/transport execution is prohibited')


sys.addaudithook(_ban)  # Before the only project import; no old Host/FD is imported.
import a1b2a3_identity_recertification as r

ROOT = Path('${SPOT_ROOT}')
A = ROOT / 'validation/artifacts'
C = A / 'a1b2a3-identity-recovery-20261026'
BINDINGS = C / 'bindings/BINDINGS.json.gz'
SCHEMA = 'A1B2A3_CURRENT_READONLY_BINDINGS_V1'
JSON_BOUND = 64 * 2**20
WIRE_BOUND = 16 * 2**20
ANCHORS = {
    'upstream279_plan': (A / 'a1b2a3-axial-upstream279-plan-20261023/PLAN.json',
        'd89a5d16268fe941253c47c2c43065f8df362344ca645714e89c0ac5816e3a46'),
    'bounded_plan': (A / 'a1b2a3-bounded-plan-20261021/PLAN.json',
        '14b4652fe673dd88d0052933b551e55796abb51c2c13cf7934fa87fbd966492b'),
    'historical_start': (C / 'HISTORICAL_START.json.gz',
        'dd063329713d8e8e3eb0f4f4a0a8c8da837f144c48e3dec4c074b06b4786d1af'),
    'baseline276': (A / 'a1b2a3-axial-upstream276-plan-20261024/BASELINE.json.gz',
        '34eaa506ae29a97d598b6ef17a5304a15f38fd2a5e98df4e04ad213292e9a522'),
    'temporary_recovery': (C / 'recovered/tmp-evidence/RECOVERY_MANIFEST.json',
        '853927b8f0914a56385ee096442bd204736028e8624d66871ec7b799710a2a3f'),
}


def exact(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False, separators=(',', ':')) == \
           json.dumps(b, sort_keys=True, allow_nan=False, separators=(',', ':'))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        r.need(key not in result, 'duplicate JSON field')
        result[key] = value
    return result


def decode_json(raw, *, compressed=False):
    r.need(len(raw) < WIRE_BOUND, 'metadata wire bound')
    if compressed:
        d = zlib.decompressobj(31)
        raw = d.decompress(raw, JSON_BOUND)
        r.need(len(raw) < JSON_BOUND and d.eof and not d.unused_data and
               not d.unconsumed_tail, 'gzip bound/member/EOF refusal')
    r.need(len(raw) < JSON_BOUND, 'metadata decoded bound')
    return json.loads(raw, object_pairs_hook=_unique,
        parse_constant=lambda _: (_ for _ in ()).throw(r.Refusal('nonfinite JSON')))


def read_pin(pin, check, *, compressed=False):
    r._pin(pin)
    r.need(pin['size_bytes'] < WIRE_BOUND, 'metadata size refused')
    path = Path(pin['path'])
    r._no_links(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        r.need(r._identity(os.fstat(stream.fileno())) == pin['identity'], 'metadata FD changed')
        raw = stream.read(pin['size_bytes'] + 1)
        check()
        r.need(r._identity(os.fstat(stream.fileno())) == pin['identity'], 'metadata EOF changed')
    r._no_links(path)
    r.need(r._identity(path.lstat()) == pin['identity'] and len(raw) == pin['size_bytes'] and
           hashlib.sha256(raw).hexdigest() == pin['sha256'], 'metadata pin changed')
    return decode_json(raw, compressed=compressed)


def merge_pin(scope, pin):
    """First source wins; conflicting content or identity other than dev refuses."""
    tool = pin.get('path') in r.APPROVED_SYSTEM_TOOLS
    r._pin(pin, allow_tool_hardlink=tool)
    prior = scope.setdefault(pin['path'], pin)
    r.need(prior['sha256'] == pin['sha256'] and prior['size_bytes'] == pin['size_bytes'] and
           prior['identity'][1:] == pin['identity'][1:], 'historical pin conflict: ' + pin['path'])


def full_pins(value):
    found = {}
    def walk(item):
        if type(item) is dict:
            if set(item) == r.PIN_KEYS:
                merge_pin(found, item)
            else:
                for child in item.values():
                    walk(child)
        elif type(item) is list:
            for child in item:
                walk(child)
    walk(value)
    return [found[k] for k in sorted(found)]


def check_trees(trees, check):
    r.need(type(trees) is dict and trees, 'tree inventory absent')
    for name, expected in sorted(trees.items()):
        check()
        root = r._path(name)
        r._no_links(root)
        r.need(stat.S_ISDIR(root.lstat().st_mode), 'historical root is not a directory')
        r.need(type(expected) is list and len(expected) == len(set(expected)), 'bad tree entries')
        actual, pending = [], [root]
        while pending:
            check()
            parent = pending.pop()
            with os.scandir(parent) as entries:
                for entry in entries:
                    p = Path(entry.path)
                    s = entry.stat(follow_symlinks=False)
                    r.need(stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode),
                           'link or special file in historical tree')
                    actual.append(str(p))
                    if stat.S_ISDIR(s.st_mode):
                        pending.append(p)
        r.need(sorted(actual) == sorted(expected), 'historical tree changed: ' + name)


def derive_scope(documents):
    """No recursive reading of old local_bindings or ${HOME} references."""
    p279 = full_pins(documents['upstream279_plan'])
    bounded = full_pins(documents['bounded_plan'])
    start, baseline, recovery = (documents[k] for k in
                                 ('historical_start', 'baseline276', 'temporary_recovery'))
    r.need(len(p279) == 3049 and len(bounded) == 56, 'PLAN scope counts changed')
    r.need(start['schema'] == 'A1B2A3_IDENTITY_REPAIR_START_V1' and
           len(start['files']) == 4261 and len(start['trees']) == 65 and start['links'] == [],
           'historical start scope changed')
    r.need(baseline['schema'] == 'UPSTREAM276_PREPARATION_BASELINE_V1' and
           len(baseline['additional_files']) == 422, '276 additional scope changed')
    r.need(recovery['schema'] == 'SPOT_TMP_EVIDENCE_EXACT_CONTENT_RECOVERY_V1' and
           recovery['status'] == 'PARTIAL_EXACT_CONTENT_RECOVERY' and
           recovery['recovered_count'] == 6 and recovery['unresolved_count'] == 9 and
           len(recovery['rows']) == 15, 'recovery scope changed')
    for field in ('native_started', 'old_paths_written', 'original_current7_restored',
                  'host_or_test_or_solver_called'):
        r.need(recovery[field] is False, 'recovery qualification changed')
    temporary, durable = {}, []
    for row in recovery['rows']:
        old = row['original_pin']
        r._pin(old)
        r.need(old['path'].startswith('/private/tmp/') and old['path'] not in temporary and
               row['old_path_remains_absent'] is True, 'invalid missing-path row')
        r._missing(old)
        new = row['recovered_pin']
        if new is None:
            r.need(row['status'] == 'NOT_FOUND_IN_CHECKED_SOURCES', 'missing recovery relabeled')
        else:
            r._pin(new)
            r.need(row['status'] == 'EXACT_BYTES_RECOVERED_NEW_IDENTITY' and
                   Path(new['path']).is_relative_to(C / 'recovered/tmp-evidence') and
                   new['sha256'] == old['sha256'] and new['size_bytes'] == old['size_bytes'],
                   'recovered bytes/path do not match history')
            durable.append(new)
        temporary[old['path']] = old
    r.need(len(durable) == 6, 'recovered count mismatch')
    scope, seen_missing, existing_additional = {}, set(), 0
    for label, pins in (('upstream279_plan', p279), ('bounded_plan', bounded),
                        ('historical_start', start['files']),
                        ('baseline276', baseline['additional_files'])):
        for pin in pins:
            if pin['path'] in temporary:
                compare = {}; merge_pin(compare, temporary[pin['path']]); merge_pin(compare, pin)
                seen_missing.add(pin['path'])
            else:
                merge_pin(scope, pin)
                if label == 'baseline276':
                    existing_additional += 1
    r.need(seen_missing == set(temporary) and existing_additional == 407,
           'missing/additional historical scope mismatch')
    for pin in durable:
        merge_pin(scope, pin)
    return scope, start['trees'], recovery['rows']


def inputs(check):
    pins, documents = {}, {}
    for label, (path, sha) in ANCHORS.items():
        pin = r.stable_current_pin(path, checkpoint=check)
        r.need(pin['sha256'] == sha, 'anchor SHA changed: ' + label)
        pins[label] = pin
        documents[label] = read_pin(pin, check, compressed=path.suffix == '.gz')
    scope, trees, missing = derive_scope(documents)
    check_trees(trees, check)
    return pins, scope, trees, missing


def source_pins(check):
    expected = [ROOT / 'validation/axial_material/rebind_a1b2a3_saved.py',
                ROOT / 'validation/axial_material/a1b2a3_identity_recertification.py']
    r.need(Path(__file__).absolute() == expected[0] and Path(r.__file__).absolute() == expected[1],
           'unexpected binding implementation path')
    return [r.stable_current_pin(p, checkpoint=check) for p in expected]


def atomic_json_gzip(path, value, check):
    """Exclusive publication of fully fsynced bytes, never overwrite prior evidence."""
    path = Path(path)
    r._path(str(path)); r._no_links(path)
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    r.need(len(raw) < JSON_BOUND, 'new bindings decoded bound')
    packed = gzip.compress(raw, compresslevel=6, mtime=0)
    r.need(len(packed) < WIRE_BOUND and exact(decode_json(packed, compressed=True), value),
           'new bindings roundtrip failed')
    check()
    temp = path.with_name('.' + path.name + '.' + os.urandom(8).hex() + '.tmp')
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(packed); stream.flush(); os.fsync(stream.fileno())
        check()
        os.link(temp, path, follow_symlinks=False)  # Atomic, EEXIST rather than replacement.
    finally:
        temp.unlink()
    directory = os.open(path.parent, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    check()
    return r.stable_current_pin(path, checkpoint=check)


def prepare(check):
    r.need(not BINDINGS.exists(), 'bindings already prepared')
    anchors, scope, trees, missing = inputs(check)
    sources = source_pins(check)
    bindings = []
    for name, old in sorted(scope.items()):
        check()
        bindings.append(r.recertify(old, checkpoint=check,
                                    allow_tool_hardlink=name in r.APPROVED_SYSTEM_TOOLS))
    check_trees(trees, check)
    r.need(not (A / 'a1b2a3-axial-upstream276-plan-20261024/PLAN.json').exists(),
           '276 PLAN unexpectedly exists; this is not continuation admission')
    result = dict(schema=SCHEMA, status='PASS_CURRENT_READONLY_BINDINGS',
        anchor_pins=anchors, source_pins=sources, bindings=bindings,
        historical_scope_count=len(scope), historical_trees=trees,
        historical_temporary_recovery=dict(status='PARTIAL', recovered_count=6,
            unresolved_count=9, historical_count=15, rows=missing),
        old_host_verified=False, old_full_history_reproduced=False,
        scientific_acceptance=False, transport_authorized=False, new_plan_required=True,
        native_started=False, original_files_written=False,
        limits=dict(axial_wall_cpu_seconds=20, host_seconds=300, rss_mib=512,
                    threads=1, no_retry=True),
        note='Current-file integrity only; the nine historical gaps remain unresolved.')
    BINDINGS.parent.mkdir(mode=0o700, exist_ok=True)
    pin = atomic_json_gzip(BINDINGS, result, check)
    return dict(schema=SCHEMA + '_PREPARE', status=result['status'], bindings_pin=pin,
        current_count=len(bindings), historical_temporary_recovery='PARTIAL: 6 recovered, 9 unresolved',
        old_host_verified=False, transport_authorized=False, native_started=False)


def check_saved(bindings_pin, check):
    r.need(bindings_pin['path'] == str(BINDINGS), 'fixed bindings path required')
    got = r.stable_current_pin(BINDINGS, checkpoint=check)
    r.need(exact(got, bindings_pin), 'bindings full pin changed')
    saved = read_pin(bindings_pin, check, compressed=True)
    r.need(saved['schema'] == SCHEMA and saved['status'] == 'PASS_CURRENT_READONLY_BINDINGS',
           'bindings schema/status changed')
    for key in ('old_host_verified', 'old_full_history_reproduced', 'scientific_acceptance',
                'transport_authorized', 'native_started', 'original_files_written'):
        r.need(saved[key] is False, 'qualification relabeled')
    r.need(saved['new_plan_required'] is True and exact(saved['limits'],
        dict(axial_wall_cpu_seconds=20, host_seconds=300, rss_mib=512, threads=1, no_retry=True)),
        'original limits changed')
    anchors, scope, trees, missing = inputs(check)
    r.need(exact(saved['anchor_pins'], anchors) and exact(saved['source_pins'], source_pins(check)),
           'current anchors/source pins changed')
    r.need(exact(saved['historical_trees'], trees) and saved['historical_scope_count'] == len(scope),
           'scope changed')
    r.need(exact(saved['historical_temporary_recovery'], dict(status='PARTIAL', recovered_count=6,
        unresolved_count=9, historical_count=15, rows=missing)), 'historical gaps changed/omitted')
    report = r.validate_bindings([scope[k] for k in sorted(scope)], saved['bindings'],
                                checkpoint=check, approved_system_tools=r.APPROVED_SYSTEM_TOOLS)
    r.need(report['complete'] is True, 'current bindings incomplete')
    check_trees(trees, check)
    r.need(exact(r.stable_current_pin(BINDINGS, checkpoint=check), bindings_pin),
           'bindings changed during check')
    return dict(schema=SCHEMA + '_CHECK', status='PASS_CURRENT_READONLY_BINDINGS',
        bindings_pin=bindings_pin, current_count=report['current_count'], tree_count=len(trees),
        historical_scope_sha256=report['historical_scope_sha256'],
        historical_temporary_recovery='PARTIAL: 6 recovered, 9 unresolved',
        old_host_verified=False, old_full_history_reproduced=False,
        scientific_acceptance=False, transport_authorized=False, new_plan_required=True,
        native_started=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('prepare')
    sub.add_parser('check').add_argument('--bindings-pin', required=True)
    args = parser.parse_args()
    budget = r.Budget(); budget.started = STARTED
    def checkpoint():
        budget.checkpoint()
        r.need(threading.active_count() == 1, 'single-thread operation required')
    def expired(*_):
        raise r.Refusal('300 second process deadline')
    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 300 - (time.monotonic() - STARTED)))
        checkpoint()
        result = prepare(checkpoint) if args.command == 'prepare' else \
            check_saved(decode_json(args.bindings_pin.encode()), checkpoint)
        checkpoint()
        result['elapsed_seconds'] = time.monotonic() - STARTED
        peak = r.resource.getrusage(r.resource.RUSAGE_SELF).ru_maxrss
        result['peak_rss_bytes'] = int(peak if sys.platform == 'darwin' else peak * 1024)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        checkpoint()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps(dict(status='REFUSED_CURRENT_BINDINGS', error=type(error).__name__,
              detail=str(error), native_started=False, old_host_verified=False,
              transport_authorized=False), sort_keys=True))
        raise SystemExit(1)
