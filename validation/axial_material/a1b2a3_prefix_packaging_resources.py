"""Complete retained ledger for the installed-library packaging continuation.

Only the three preparation roles share their previous attempt's envelopes.
All 162 historical roots/reserves and all six complete evidence envelopes
survive. The packaging subdirectory is charged within its full parent control
root; it is never counted as another root. All nine retired roles stay absent.
This worker never starts
a process, changes scientific inputs, or admits transport.
"""
from __future__ import annotations

import time
STARTED = time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT/'validation/axial_material'
RUNTIME = ROOT/'runtime/a1b2a3'
sys.path[:0] = [str(FOLDER), str(RUNTIME)]
import a1b2a3_prefix_build_gate as previous
import a1b2a3_prefix_gc_resources as inherited
import a1b2a3_equation_execution_resources as accounting

need = previous.need
exact = previous.exact
pin = previous.pin
read = previous.read
verify = previous.verify
MIB = 2**20
FINAL_RECEIPT_RESERVE_BYTES = 128*1024
CONTROL_LIMIT_BYTES = 5*MIB
NORMAL_CONTROL_LIMIT_BYTES = CONTROL_LIMIT_BYTES-FINAL_RECEIPT_RESERVE_BYTES
ART = ROOT/'validation/artifacts'
CONTROL_ROOT = ART/'a1b2a3-prefix-build-20261029-gc'
C = CONTROL_ROOT/'packaging'
CAPS = dict(fresh_bytes=17*2**28, source_bytes=96*MIB)
LIMITS = dict(host_seconds=300, rss_bytes=512*MIB, threads=1, compilation_jobs=1,
              future_transport_wall_cpu_seconds=20, future_attempts_authorized=0)
PATHS = dict(export='/private/tmp/a1b2a3-prefix-export-20261029-10',
             build='/private/tmp/a1b2a3-prefix-build-20261029-10',
             candidate=str(ART/'a1b2a3-prefix-runtime-20261029-installed-copy'), control=str(CONTROL_ROOT))
ROLES = ('export', 'build', 'candidate')
OLD_PATHS = {**inherited.OLD_PATHS, **{f'09.{role}':inherited.PATHS[role] for role in ROLES}}
CONTROLS = inherited.CONTROLS
CONTROL_ENVELOPES = {path:(CONTROL_LIMIT_BYTES if path == str(CONTROL_ROOT) else 2*MIB) for path in CONTROLS}
ENVELOPES = dict(export_bytes=32*MIB, build_tree_bytes=512*MIB,
                 candidate_bytes=96*MIB, control_evidence_bytes=CONTROL_LIMIT_BYTES)
SOURCE_ENVELOPES = dict(export=121*MIB//4, build=32*MIB, candidate=2*MIB, control=CONTROL_LIMIT_BYTES)
ROLE_BYTES = dict(export=32*MIB, build=512*MIB, candidate=96*MIB)
SLOT_POLICY = dict(schema='SPOT_SERIAL_PREPARATION_ROLES_V1',
    retired_paths=OLD_PATHS, active_paths={k:PATHS[k] for k in ROLES},
    retired_paths_must_remain_absent=True, shared_role_bytes=ROLE_BYTES,
    shared_role_source_bytes={k:SOURCE_ENVELOPES[k] for k in ROLES},
    inherited_177_roots_retained=True, original_162_reserves_retained=True,
    scientific_output_reserves_reused=False, independent_concurrent_builds_authorized=False)
OLD_REPORT = inherited.C/'RESOURCES_BUILD.json.gz'
OLD_REPORT_SHA = '5e4b6fe8d6886d0558ae5b04d15120df868c901d9cf309bdcbc0b6a574f9b5c5'
NEW_SOURCE_NAMES = (
    'validation/axial_material/a1b2a3_prefix_packaging_resources.py',
    'validation/axial_material/test_a1b2a3_prefix_packaging_resources.py',
    'runtime/a1b2a3/prefix_control_build_v5.py',
    'runtime/a1b2a3/test_prefix_control_build_v5.py',
    'runtime/a1b2a3/prefix_control_supervisor_v5.py',
    'runtime/a1b2a3/test_prefix_control_supervisor_v5.py',
    'validation/axial_material/a1b2a3_prefix_control_binding_v5.py',
    'validation/axial_material/test_a1b2a3_prefix_control_binding_v5.py')
TEST_MODULES = ('test_a1b2a3_prefix_packaging_resources', 'test_prefix_control_build_v5',
                'test_prefix_control_supervisor_v5', 'test_a1b2a3_prefix_control_binding_v5',
                *inherited.TEST_MODULES)
RESOURCE_SCHEMA = 'SPOT_PREFIX_PACKAGING_RESOURCES_V1'
PREPARATION_SCHEMA = 'SPOT_PREFIX_PACKAGING_PREPARATION_V1'
AUTHORIZATION_SCHEMA = 'SPOT_PREFIX_PACKAGING_AUTHORIZATION_V1'
TEST_SCHEMA = 'SPOT_PREFIX_PACKAGING_PURE_TESTS_V1'
AUDIT_SCHEMA = 'SPOT_PREFIX_PACKAGING_RESOURCE_WORKER_V1'
LAUNCH_SCHEMAS = dict(build='SPOT_PREFIX_PACKAGING_BUILD_LAUNCH_V1')
PHASES = ('prepare', 'before', 'after')
OPERATIONS = ('build',)
ALLOWED_OPERATIONS = ['qualified-installed-copy-build']


def integer(value, name):
    need(type(value) is int and value >= 0, 'nonnegative integer required: '+name)
    return value


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def owner_clock(started, *, finalization_only=False):
    need(type(finalization_only) is bool, 'explicit finalization flag required')
    ceiling = 300 if finalization_only else 290
    need(finite(started) and 0 <= started <= time.monotonic() and
         time.monotonic()-started < ceiling, 'live original owner clock within phase deadline required')
    return started


class Budget:
    def __init__(self, started, *, worker=False, finalization_only=False):
        need(type(worker) is bool and type(finalization_only) is bool and
             (not finalization_only or worker), 'finalization allowance belongs only to read-only audit worker')
        self.finalization_only = finalization_only
        self.started = owner_clock(started, finalization_only=finalization_only)
        self.worker_started = STARTED
        self.worker = worker

    def check(self):
        owner_clock(self.started, finalization_only=self.finalization_only)
        if self.worker:
            need(time.monotonic()-self.worker_started < 20, '20s audit worker cap')
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss < 512*MIB, '512MiB resource worker RSS cap')
        need(threading.active_count() == 1, 'single-thread resource worker required')

    def facts(self):
        self.check()
        return dict(elapsed_seconds=time.monotonic()-self.started,
            worker_elapsed_seconds=time.monotonic()-self.worker_started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_cap_seconds=300, work_cap_seconds=290, rss_cap_bytes=512*MIB,
            worker_cap_seconds=20 if self.worker else None, threads=1,
            finalization_only=self.finalization_only)


def assert_retired_paths_absent(check=lambda:None):
    rows = {}
    for kind, value in OLD_PATHS.items():
        check()
        previous.safe(value)
        # lexists refuses even a dangling link, including a link at a retired root.
        need(not os.path.lexists(value), 'retired preparation role reappeared: '+value)
        rows[kind] = dict(path=value, state='ABSENT')
    return rows


def inherited_roots(base):
    return inherited.complete_roots(base)


def complete_roots(base):
    roots = [*inherited_roots(base), *(PATHS[k] for k in ROLES)]
    need(len(roots) == len(set(roots)) == 180, '180 unique retained resource roots required')
    parts = []
    for value in roots:
        p = Path(value)
        need(type(value) is str and p.is_absolute() and '..' not in p.parts and str(p) == value,
             'canonical absolute resource root required')
        parts.append(p.parts)
    # Component ordering puts any ancestor immediately before its first child;
    # path-text ordering alone would mishandle siblings such as /a-b and /a/b.
    parts.sort()
    need(all(child[:len(parent)] != parent for parent, child in zip(parts, parts[1:])),
         'nested resource roots cannot be charged independently')
    return roots


def current_sources(check=lambda:None):
    old, old_pin = read(OLD_REPORT, check)
    need(old_pin['sha256'] == OLD_REPORT_SHA and old['status'] == 'PASS_PREPARATION_RESOURCES',
         'frozen previous retained resource report required')
    sources, prior_anchors = inherited.current_sources(check)
    need(len(sources) == 103 and exact(sources, old['source_pins']), 'all 103 retained source identities required')
    sources = dict(sources)
    for name in NEW_SOURCE_NAMES:
        path = ROOT/name
        need(str(path) not in sources, 'new source overlaps frozen source')
        sources[str(path)] = pin(path, check)
    need(len(sources) == 111, 'exact complete 111-source inventory required')
    return sources, dict(prior_retention_resource_pin=old_pin, inherited_source_anchors=prior_anchors)


def zero_usage():
    return {k:dict(bytes=0, source_bytes=0, files=0) for k in ROLES}


def validate_usage(usage):
    need(type(usage) is dict and set(usage) == set(ROLES), 'complete three-role usage required')
    for kind, row in usage.items():
        need(type(row) is dict and set(row) == {'bytes', 'source_bytes', 'files'}, 'exact role usage fields required')
        for key, value in row.items(): integer(value, kind+'.'+key)
        need(row['source_bytes'] <= row['bytes'] and row['bytes'] <= ROLE_BYTES[kind] and
             row['source_bytes'] <= SOURCE_ENVELOPES[kind], 'complete physical/source role envelope exceeded')
    return usage


def project_budget(base, control_bytes, *, role_usage=None, caps=CAPS):
    """Keep five old 2MiB controls and the 5MiB parent; roles are serial slots."""
    need(exact(caps, CAPS), 'exact approved 4.25GiB/96MiB caps required')
    need(type(control_bytes) is dict and set(control_bytes) == set(CONTROLS), 'all six control roots required')
    for path, value in control_bytes.items():
        integer(value, path)
        need(value < CONTROL_ENVELOPES[path], 'complete per-root control envelope exceeded: '+path)
    need(len(base['root_paths']) == len(set(base['root_paths'])) == 162 and
         base['implementation_source_inventory_complete'] is True,
         'complete original 162 roots and implementation sources required')
    complete_roots(base)
    usage = validate_usage(zero_usage() if role_usage is None else role_usage)
    values = base['values']
    for key in ('projected_fresh_bytes', 'projected_source_bytes', 'projected_history_bytes',
                'projected_free_after_reserves_bytes'):
        integer(values[key], key)
    controls = sum(CONTROL_ENVELOPES.values())
    directory = sum(ROLE_BYTES.values())
    remaining = controls-sum(control_bytes.values())
    directory_remaining = directory-sum(v['bytes'] for v in usage.values())
    source_policy = 80*MIB
    fresh_policy = 768*MIB
    result = dict(projected_fresh_bytes=values['projected_fresh_bytes']+controls+directory+source_policy,
        projected_source_bytes=values['projected_source_bytes']+controls+sum(SOURCE_ENVELOPES[k] for k in ROLES),
        projected_history_bytes=values['projected_history_bytes']+controls+directory+source_policy+fresh_policy,
        projected_free_after_reserves_bytes=values['projected_free_after_reserves_bytes']-remaining-directory_remaining-source_policy-fresh_policy,
        complete_directory_reserve_bytes=directory, complete_six_control_reserve_bytes=controls,
        directory_actual_bytes=sum(v['bytes'] for v in usage.values()), directory_remaining_bytes=directory_remaining,
        control_actual_bytes=sum(control_bytes.values()), control_remaining_bytes=remaining,
        additional_source_disk_reserve_bytes=source_policy,
        additional_fresh_cap_history_free_reserve_bytes=fresh_policy,
        original_unconditional_reserves_retained=True, inherited_root_count=162,
        retained_previous_root_count=177, total_root_count=180,
        source_subsets_are_within_physical_trees=True, old_future_outputs_not_reused=True,
        preparation_roles_shared_serially=True)
    result['gates'] = dict(fresh=result['projected_fresh_bytes'] < CAPS['fresh_bytes'],
        source=result['projected_source_bytes'] < CAPS['source_bytes'],
        history=result['projected_history_bytes'] < accounting.prior.original.HISTORY_BOUND,
        free=result['projected_free_after_reserves_bytes'] >= accounting.prior.original.FREE_FLOOR)
    return result


def scan_roles(check=lambda:None):
    """Boundary-only scan. Unknown text/binary and compiler scratch count as source."""
    rows = zero_usage()
    for kind in ROLES:
        root = previous.safe(PATHS[kind])
        if not root.exists(): continue
        need(root.is_dir(), 'owned role root must be a directory')
        for path in root.rglob('*'):
            check(); info = path.lstat()
            need(not stat.S_ISLNK(info.st_mode), 'linked object in role root')
            if stat.S_ISDIR(info.st_mode): continue
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'ordinary single-link role file required')
            row = rows[kind]; row['files'] += 1; row['bytes'] += info.st_size
            rel = str(path.relative_to(root))
            eligible = (kind == 'candidate' and rel in previous.frozen.RUNTIME_NAMES) or (
                kind == 'build' and (path.suffix in ('.o', '.a') or (
                    rel.startswith('runtime/') and rel[8:] in previous.frozen.RUNTIME_NAMES)))
            binary = eligible and previous.binary_content(path)
            if not binary: row['source_bytes'] += info.st_size
            # No compiler is active during a boundary audit: mutation is a refusal.
            need(previous.identity._identity(path.lstat()) == previous.identity._identity(info),
                 'boundary role file changed')
    return validate_usage(rows)


def common_fields():
    return dict(scope=str(C), control='hold-prefix', paths=PATHS, limits=LIMITS,
        resource_caps=CAPS, envelopes=ENVELOPES, source_envelopes=SOURCE_ENVELOPES,
        control_envelopes=CONTROL_ENVELOPES,
        user_identity=dict(uid=os.getuid(),euid=os.geteuid()),
        slot_policy=SLOT_POLICY, transport_authorized=False,
        initialization_authorized=False, execution_admitted=False)


def operation_path(stem, operation):
    need(operation in OPERATIONS, 'known operation required')
    need(stem in ('PREPARATION','RESOURCES'), 'known operation evidence required')
    return C/(stem+'_'+operation.upper()+'.json.gz')


def launch_path(operation):
    need(operation in OPERATIONS, 'known operation required')
    return C/(operation.upper()+'_LAUNCH.json.gz')


def full_resources(check=lambda:None, *, operation, phase, owner_started):
    need(operation in OPERATIONS, 'known resource operation required')
    need(phase in PHASES, 'known resource phase required')
    finalization_only = phase == 'after'
    owner_clock(owner_started,finalization_only=finalization_only); check()
    retired = assert_retired_paths_absent(check)
    sources, anchors = current_sources(check)
    base = accounting.collect_evidence(check, extra_sources=map(Path, sources), phase='output-present')
    need(exact(base['new_source_pins'], sources) and not base['pending_expected_source_paths'],
         'complete fixed 111-source resource inventory required')
    controls = {path:previous.bytes_in(Path(path)) for path in CONTROLS}
    usage = scan_roles(check)
    forecast = project_budget(base, controls, role_usage=usage)
    roots = complete_roots(base)
    old, _ = read(OLD_REPORT, check)
    need(exact(inherited_roots(base), old['root_paths']), 'all original 177 root paths must survive')
    for value in sources.values(): verify(value, check)
    need(exact(retired, assert_retired_paths_absent(check)), 'retired root state changed')
    check(); owner_clock(owner_started,finalization_only=finalization_only)
    measured_budget = dict(elapsed_seconds=time.monotonic()-owner_started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,
        finalization_only=finalization_only)
    validate_budget(measured_budget,finalization_only=finalization_only)
    return dict(schema=RESOURCE_SCHEMA, status='MEASURED_NOT_ADMITTED', operation=operation, phase=phase,
        owner_started=owner_started, **common_fields(), source_pins=sources,
        anchors=anchors, inherited_resource_audit=base, root_paths=roots,
        inherited_root_paths=inherited_roots(base), control_actual_bytes=controls,
        role_usage=usage, retired_path_observations=retired, forecast=forecast,
        native_children_started=0, read_only=True,budget=measured_budget)


def validate_resources(report, *, operation, phase, owner_started, source_pins):
    need(operation in OPERATIONS, 'known resource operation required')
    need(phase in PHASES and finite(owner_started) and owner_started >= 0, 'valid resource phase/owner clock required')
    need(type(report) is dict and report.get('schema') == RESOURCE_SCHEMA and report.get('operation') == operation and report.get('phase') == phase and
         finite(report.get('owner_started')) and report['owner_started'] == owner_started,
         'same-clock resource report required')
    need(report.get('status') in ('MEASURED_NOT_ADMITTED', 'PASS_PREPARATION_RESOURCES'), 'known resource status required')
    for key, value in common_fields().items(): need(exact(report.get(key), value), 'resource scope mismatch: '+key)
    need(type(source_pins) is dict and len(source_pins) == 111 and exact(report.get('source_pins'), source_pins),
         'exact 111-source closure required')
    need(report.get('read_only') is True and type(report.get('native_children_started')) is int and
         report['native_children_started'] == 0, 'audit must not start processes')
    validate_budget(report['budget'],finalization_only=phase == 'after')
    need(exact(report.get('retired_path_observations'), {k:dict(path=p,state='ABSENT') for k,p in OLD_PATHS.items()}),
         'all nine retired role paths must be absent')
    base = report['inherited_resource_audit']
    need(exact(base.get('new_source_pins'), source_pins) and not base.get('pending_expected_source_paths'),
         'collector source inventory differs')
    need(exact(report['root_paths'], complete_roots(base)) and
         exact(report['inherited_root_paths'], inherited_roots(base)), 'complete retained root paths required')
    expected = project_budget(base, report['control_actual_bytes'], role_usage=report['role_usage'])
    need(exact(report['forecast'], expected) and all(expected['gates'].values()), 'recomputed complete resource budget refused')
    return report


def validate_authorization(auth):
    expected = {'schema', 'status', 'user_statement', 'allowed_operations', *common_fields()}
    need(type(auth) is dict and set(auth) == expected and auth['schema'] == AUTHORIZATION_SCHEMA and
         auth['status'] == 'APPROVED_PREPARATION_ONLY', 'exact new continuation authorization required')
    for key, value in common_fields().items(): need(exact(auth[key], value), 'authorization mismatch: '+key)
    need(os.getuid()==os.geteuid(),'same real/effective user required')
    need(exact(auth['allowed_operations'],ALLOWED_OPERATIONS), 'qualified installed-copy build authorization required')
    need(type(auth['user_statement']) is str and bool(auth['user_statement'].strip()), 'explicit user statement required')
    return auth


def publish(path, value, check=lambda:None):
    path = previous.safe(path)
    need(path.parent == C and not os.path.lexists(path), 'exclusive gc control publication required')
    raw = previous.raw_json(value)
    if path.suffix == '.gz': raw = gzip.compress(raw, mtime=0)
    need(previous.bytes_in(CONTROL_ROOT)+len(raw) < NORMAL_CONTROL_LIMIT_BYTES,
         'normal publication must retain 128KiB terminal receipt space within 5MiB')
    check()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    check()
    return pin(path, check)


def validate_budget(value, *, worker=False, finalization_only=False):
    need(type(finalization_only) is bool and type(value) is dict and
         value.get('finalization_only') is finalization_only, 'exact phase finalization flag required')
    ceiling = 300 if finalization_only else 290
    need(finite(value.get('elapsed_seconds')) and 0 <= value['elapsed_seconds'] < ceiling and
         type(value.get('peak_rss_bytes')) is int and 0 <= value['peak_rss_bytes'] < 512*MIB and
         exact(value.get('threads'), 1) and exact(value.get('wall_cap_seconds'), 300) and
         exact(value.get('work_cap_seconds'), 290) and
         exact(value.get('rss_cap_bytes'), 512*MIB), 'original complete resource/time limits required')
    if worker:
        need(finite(value.get('worker_elapsed_seconds')) and 0 <= value['worker_elapsed_seconds'] < 20 and
             exact(value.get('worker_cap_seconds'), 20), '20s read-only audit worker bound required')
    return value


def validated_tests(check=lambda:None):
    from a1b2a3_prefix_control_binding import closed_tool
    report, rp = read(C/'TESTS.json.gz', check)
    tool, tp = read(C/'TESTS_TOOL_RETURN.json', check)
    sources, _ = current_sources(check)
    validate_test_evidence(report, tool, rp, sources)
    return dict(report_pin=rp, tool_return_pin=tp, tests=report['tests'])


def validate_test_evidence(report, tool, rp, sources):
    from a1b2a3_prefix_control_binding import closed_tool
    closed_tool(tool, rp, 'PASS')
    need(report.get('schema') == TEST_SCHEMA and report.get('status') == 'PASS' and
         type(report.get('tests')) is int and report['tests'] > 0 and
         all(type(report.get(k)) is int and report[k] == 0 for k in ('failures','errors','skipped')),
         'complete successful pure regression required')
    need(exact(report.get('modules'), list(TEST_MODULES)), 'all eighteen regression modules required')
    need(report.get('compiler_started') is False and report.get('transport_started') is False,
         'preparation regressions must be pure')
    need(exact(report.get('source_pins'), sources), 'regression source identities changed')
    validate_budget(report['budget'])
    return report


def validate_gc_qualification(report, check=lambda:None):
    # Qualification has one independent owner; do not duplicate its scientific
    # and actual-terminal assertions in the resource accounting implementation.
    import a1b2a3_prefix_control_binding_v4 as binding
    return binding.validate_gc_qualification(report,check)


def qualified_gc(check=lambda:None):
    report, qp = read(CONTROL_ROOT/'GC_QUALIFICATION.json.gz',check)
    validate_gc_qualification(report,check)
    return report,qp


def validate_gc_reuse(receipt,check=lambda:None):
    import a1b2a3_prefix_control_binding_v5 as binding
    return binding.validate_gc_reuse(receipt,check)


def validate_copy_qualification(report,check=lambda:None):
    import a1b2a3_prefix_control_binding_v5 as binding
    return binding.validate_copy_qualification(report,check)


def qualified_copy(check=lambda:None):
    report,qp=read(C/'COPY_QUALIFICATION.json.gz',check)
    validate_copy_qualification(report,check)
    return report,qp


def prepare(check=lambda:None, *, operation, owner_started):
    need(operation in OPERATIONS, 'known preparation operation required')
    owner_clock(owner_started)
    for kind in ROLES: need(not os.path.lexists(PATHS[kind]), 'new preparation path already used')
    auth, ap = read(C/'RESOURCE_AUTHORIZATION.json.gz', check); validate_authorization(auth)
    regression = validated_tests(check)
    qualification,copy_pin = qualified_copy(check)
    qualification_pin = qualification.get('gc_qualification_pin')
    need(type(qualification_pin) is dict and qualification_pin.get('path')==str(CONTROL_ROOT/'GC_QUALIFICATION.json.gz'),
         'copy qualification must retain the original fixed GC qualification')
    verify(qualification_pin,check)
    resources = full_resources(check, operation=operation,phase='prepare', owner_started=owner_started)
    validate_resources(resources, operation=operation,phase='prepare', owner_started=owner_started, source_pins=resources['source_pins'])
    tools, aliases = previous.tools_now(check)
    resources.update(status='PASS_PREPARATION_RESOURCES', authorization_checked=True,
                     authorization_pin=ap, regression=regression, tool_pins=tools, tool_aliases=aliases)
    resources.update(gc_qualification_pin=qualification_pin,copy_qualification_pin=copy_pin)
    rp = publish(operation_path('RESOURCES',operation), resources, check)
    manifest, _, _ = previous.frozen.source_plan('hold-prefix')
    receipt = dict(schema=PREPARATION_SCHEMA, status='PASS_PREPARATION_ONLY', operation=operation,**common_fields(),
        source_manifest_sha256=hashlib.sha256(previous.frozen.json_bytes(manifest)).hexdigest(),
        source_pins=resources['source_pins'], tool_pins=tools, tool_aliases=aliases,
        resource_report_pin=rp, authorization_pin=ap, regression=regression,
        owner_started=owner_started, measured=resources['forecast'])
    receipt.update(gc_qualification_pin=qualification_pin,copy_qualification_pin=copy_pin)
    validate_preparation_receipt(receipt, check)
    return publish(operation_path('PREPARATION',operation), receipt, check), receipt


def validate_preparation_shape(receipt):
    need(type(receipt) is dict and receipt.get('operation') in OPERATIONS, 'explicit preparation operation required')
    required = {'schema','status','operation',*common_fields(),'source_manifest_sha256','source_pins',
                'tool_pins','tool_aliases','resource_report_pin','authorization_pin','regression','owner_started','measured'}
    required.update(('gc_qualification_pin','copy_qualification_pin'))
    need(type(receipt) is dict and set(receipt) == required and receipt.get('schema') == PREPARATION_SCHEMA and
         receipt.get('status') == 'PASS_PREPARATION_ONLY', 'complete gc preparation receipt required')
    for key, value in common_fields().items(): need(exact(receipt[key], value), 'preparation mismatch: '+key)
    need(type(receipt['source_pins']) is dict and len(receipt['source_pins']) == 111,
         'all 111 preparation source pins required')
    roles = {'fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python'}
    need(type(receipt['tool_pins']) is dict and set(receipt['tool_pins']) == roles and
         type(receipt['tool_aliases']) is dict and set(receipt['tool_aliases']) == roles,
         'all 11 tool roles and aliases required')
    need(finite(receipt['owner_started']) and receipt['owner_started'] >= 0, 'preparation owner clock required')
    return receipt


def validate_preparation_evidence(receipt, check=lambda:None):
    """Light immutable evidence check; does not assert current source/tool identity.

    A serial worker verifies its used inputs independently; the complete source
    and tool closure is checked at full preparation and final binding boundaries.
    """
    validate_preparation_shape(receipt)
    operation = receipt['operation']
    sources = receipt['source_pins']
    for key, path in (('authorization_pin', C/'RESOURCE_AUTHORIZATION.json.gz'),
                      ('resource_report_pin', operation_path('RESOURCES',operation))):
        need(receipt[key]['path'] == str(path), 'same-round preparation evidence path required')
        verify(receipt[key], check)
    auth, ap = read(C/'RESOURCE_AUTHORIZATION.json.gz', check); validate_authorization(auth)
    report, rp = read(operation_path('RESOURCES',operation), check)
    need(exact(ap, receipt['authorization_pin']) and exact(rp, receipt['resource_report_pin']) and
         report.get('authorization_checked') is True and exact(report.get('authorization_pin'), ap),
         'actual complete resource authorization binding required')
    validate_resources(report, operation=operation,phase='prepare', owner_started=receipt['owner_started'], source_pins=sources)
    need(report['status'] == 'PASS_PREPARATION_RESOURCES' and exact(report['forecast'], receipt['measured']),
         'measured preparation forecast differs')
    tests, trp = read(C/'TESTS.json.gz', check)
    tool, ttp = read(C/'TESTS_TOOL_RETURN.json', check)
    validate_test_evidence(tests, tool, trp, sources)
    regression = dict(report_pin=trp, tool_return_pin=ttp, tests=tests['tests'])
    need(exact(report.get('regression'), regression) and exact(receipt['regression'], regression),
         'same actual closed regression required')
    need(exact(report.get('tool_pins'), receipt['tool_pins']) and
         exact(report.get('tool_aliases'), receipt['tool_aliases']), 'resource/preparation tool binding differs')
    need(receipt['gc_qualification_pin']['path']==str(CONTROL_ROOT/'GC_QUALIFICATION.json.gz') and
         exact(report.get('gc_qualification_pin'),receipt['gc_qualification_pin']),
         'original unchanged GC qualification must bind resources and preparation')
    qualification,qp=qualified_copy(check)
    need(exact(receipt['copy_qualification_pin'],qp) and exact(report.get('copy_qualification_pin'),qp),
         'fixed actual copy qualification must bind resources and preparation')
    # The independent copy authority already replays the old GC qualification
    # and proves the exact 103+8 source extension. Bind those verified facts
    # here without replaying that same complete closure a second time.
    for field in ('gc_qualification_pin','source_pins','tool_pins','tool_aliases',
                  'source_manifest_sha256','paths','limits','resource_caps'):
        need(exact(qualification.get(field),receipt[field]),'copy-qualified preparation differs: '+field)
    assert_retired_paths_absent(check)
    return receipt


def validate_preparation_receipt(receipt, check=lambda:None):
    validate_preparation_evidence(receipt, check)
    sources, _ = current_sources(check)
    need(exact(receipt['source_pins'], sources), 'current 111-source closure changed')
    tools, aliases = previous.tools_now(check)
    need(exact(receipt['tool_pins'], tools) and exact(receipt['tool_aliases'], aliases), 'all tool roles/aliases changed')
    manifest, _, _ = previous.frozen.source_plan('hold-prefix')
    need(receipt['source_manifest_sha256'] == hashlib.sha256(previous.frozen.json_bytes(manifest)).hexdigest(),
         'scientific build manifest changed')
    return receipt


def audit_report_path(operation,phase):
    need(operation in OPERATIONS, 'known audit operation required')
    need(phase in ('before','after'), 'exact audit phase required')
    return C/('RESOURCE_AUDIT_'+operation.upper()+'_'+phase.upper()+'.json.gz')


def audit_workspace(operation,phase):
    need(operation in OPERATIONS, 'known audit operation required')
    need(phase in ('before','after'), 'exact audit phase required')
    return C/('resource-audit-'+operation+'-'+phase)


def validate_launch(launch, *, operation, owner_started, owner_pid=None, preparation_pin=None):
    need(operation in OPERATIONS, 'known launch operation required')
    fields = {'schema','operation','owner_started','owner_pid','preparation_pin','limits','paths','transport_started'}
    need(type(launch) is dict and set(launch) == fields and launch.get('schema') == LAUNCH_SCHEMAS[operation] and
         launch.get('operation') == operation and
         finite(owner_started) and owner_started >= 0 and finite(launch.get('owner_started')) and
         launch['owner_started'] == owner_started, 'exact actual build launch clock required')
    need(type(launch.get('owner_pid')) is int and launch['owner_pid'] > 0 and
         (owner_pid is None or (type(owner_pid) is int and launch['owner_pid'] == owner_pid)),
         'exact direct owning build process required')
    need(exact(launch['limits'],LIMITS) and exact(launch['paths'],PATHS) and launch['transport_started'] is False,
         'build launch limits/paths/transport scope differs')
    value = launch['preparation_pin']
    need(type(value) is dict and value.get('path') == str(operation_path('PREPARATION',operation)) and
         (preparation_pin is None or exact(value,preparation_pin)), 'launch must bind same-round preparation')
    return launch


def read_launch(check, *, operation, owner_started):
    launch, lp = read(launch_path(operation),check)
    prep, pp = read(operation_path('PREPARATION',operation),check)
    need(prep.get('operation') == operation, 'preparation operation differs')
    validate_launch(launch,operation=operation,owner_started=owner_started,owner_pid=os.getppid(),preparation_pin=pp)
    validate_preparation_evidence(prep,check)
    return launch,lp,prep


def validate_audit_report(value, phase, started, sources, *, operation='build'):
    need(operation in OPERATIONS, 'known audit operation required')
    need(phase in ('before','after') and finite(started) and started >= 0, 'known audit clock/phase required')
    need(type(value) is dict and value.get('schema') == AUDIT_SCHEMA and
         value.get('status') == 'PASS_READONLY_RESOURCE_AUDIT' and value.get('operation') == operation and value.get('phase') == phase and
         finite(value.get('owner_started')) and value['owner_started'] == started, 'same-owner audit required')
    need(all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
         'audit cannot execute or admit runtime')
    need(type(value.get('launch_pin')) is dict and value['launch_pin'].get('path') == str(launch_path(operation)) and
         type(value.get('owner_pid')) is int and value['owner_pid'] > 0, 'audit launch identity required')
    validate_budget(value['budget'], worker=True,finalization_only=phase == 'after')
    return validate_resources(value['resources'], operation=operation,phase=phase, owner_started=started, source_pins=sources)


def no_process(event, args):
    if event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.posix_spawn','os.exec','os.kill','os.killpg'):
        raise ValueError('resource worker cannot execute or signal a process')


def audit_worker(operation,phase, budget):
    need(operation in OPERATIONS, 'known audit operation required')
    need(phase in ('before','after') and budget.finalization_only is (phase == 'after'),
         'only after-build read-only audit may use finalization time')
    sys.addaudithook(no_process)
    launch, lp, prep = read_launch(budget.check,operation=operation,owner_started=budget.started)
    resources = full_resources(budget.check, operation=operation,phase=phase, owner_started=budget.started)
    validate_resources(resources, operation=operation,phase=phase, owner_started=budget.started, source_pins=prep['source_pins'])
    report = dict(schema=AUDIT_SCHEMA, status='PASS_READONLY_RESOURCE_AUDIT', operation=operation,phase=phase,
        owner_started=budget.started, owner_pid=launch['owner_pid'],launch_pin=lp,
        resources=resources, budget=budget.facts(),
        transport_started=False, initialization_started=False, execution_admitted=False)
    rp = publish(audit_report_path(operation,phase), report, budget.check)
    print(json.dumps(dict(status=report['status'], operation=operation,phase=phase, report_pin=rp,
        owner_started=budget.started,owner_pid=launch['owner_pid'],launch_pin=lp,
        source_closure_sha256=hashlib.sha256(previous.raw_json(resources['source_pins'])).hexdigest(),
        forecast=resources['forecast'], filesystem_free_bytes=resources['inherited_resource_audit']['filesystem_free_bytes'],
        active_owned_bytes=resources['control_actual_bytes'][str(CONTROL_ROOT)]+sum(v['bytes'] for v in resources['role_usage'].values()),
        baseline_open_unlinked_bytes=resources['inherited_resource_audit']['baseline_open_unlinked_bytes'],
        budget=budget.facts(), transport_started=False)))
    return 0


def run_tests(budget):
    sources, _ = current_sources(budget.check)
    stream = io.StringIO()
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(n)) for n in TEST_MODULES)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    for value in sources.values(): verify(value, budget.check)
    report = dict(schema=TEST_SCHEMA, status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',
        tests=result.testsRun, failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped),
        modules=list(TEST_MODULES), source_pins=sources, output=stream.getvalue(), budget=budget.facts(),
        compiler_started=False, transport_started=False)
    rp = publish(C/'TESTS.json.gz', report, budget.check)
    print(json.dumps(dict(status=report['status'], report_pin=rp, tests=result.testsRun, budget=budget.facts(), transport_started=False)))
    if report['status'] != 'PASS': print(stream.getvalue()[-16000:], file=sys.stderr)
    return int(report['status'] != 'PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('audit','prepare-build','test'))
    parser.add_argument('--operation', choices=OPERATIONS)
    parser.add_argument('--phase', choices=('before','after'))
    parser.add_argument('--owner-start', type=float, required=True)
    args = parser.parse_args()
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'Python -B -s -S required')
    need(all(os.environ.get(k) == '1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                                             'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')), 'single-thread environment required')
    finalization_only = args.command == 'audit' and args.phase == 'after'
    budget = Budget(args.owner_start, worker=args.command == 'audit',finalization_only=finalization_only)
    previous.safe(C); C.mkdir(exist_ok=True)
    phase_deadline = args.owner_start+(300 if finalization_only else 290)
    deadline = min(phase_deadline, STARTED+20) if args.command == 'audit' else phase_deadline
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('original resource worker deadline')))
    signal.setitimer(signal.ITIMER_REAL, max(.001, deadline-time.monotonic()))
    if args.command == 'audit':
        need(args.phase is not None and args.operation is not None, 'audit operation and phase required')
        return audit_worker(args.operation,args.phase, budget)
    sys.addaudithook(no_process)
    if args.command == 'test': return run_tests(budget)
    rp, report = prepare(budget.check, operation=args.command.removeprefix('prepare-'),owner_started=budget.started)
    print(json.dumps(dict(status=report['status'], report_pin=rp, budget=budget.facts(), transport_started=False)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
