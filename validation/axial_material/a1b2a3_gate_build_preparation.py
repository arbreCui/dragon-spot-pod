"""Future gate60 build preparation and childless complete resource audits.

This candidate does not authorize a build. A future exact scoped authorization,
closed clean-226 audit, passing 243-source pure/native qualification and verified
backup must exist before it can publish formal preparation. Old 205 roots are
frozen in a persistent baseline and independently rescanned at every boundary.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import threading

ROOT = Path(__file__).resolve().parents[2]
FOLDER, RUNTIME = ROOT/'validation/axial_material', ROOT/'runtime/a1b2a3'
sys.path[:0] = [str(FOLDER), str(RUNTIME)]
import a1b2a3_active_build_preparation as historical
import a1b2a3_active_execution_resources as execution
import a1b2a3_gate_preparation_resources as proposal
import a1b2a3_prefix_plan as legacy
import prefix_forward_gate_recipe as recipe
import prefix_forward_gate_native as fixture

need, exact = historical.need, historical.exact
pin, read, verify = historical.pin, historical.read, historical.verify
raw_json, digest = historical.raw_json, historical.digest
MIB = 2**20
MODE = recipe.ON
RESOURCE_PATHS = dict(proposal.PATHS)
PATHS = {key: value for key, value in RESOURCE_PATHS.items() if key != 'backup'}
C = CONTROL_ROOT = Path(PATHS['control'])
BACKUP = Path(RESOURCE_PATHS['backup'])
CAPS = dict(proposal.PROPOSED)
LIMITS = dict(historical.LIMITS)
PHYSICAL_ALL, SOURCE_ALL = dict(proposal.previous.PHYSICAL), dict(proposal.previous.SOURCE)
PHYSICAL = {key: PHYSICAL_ALL[key] for key in PATHS}
SOURCE_ENVELOPES = {key: SOURCE_ALL[key] for key in PATHS}
ENVELOPES = dict(export_bytes=PHYSICAL['export'], build_tree_bytes=PHYSICAL['build'],
                 candidate_bytes=PHYSICAL['candidate'], control_evidence_bytes=PHYSICAL['control'])
FINAL_RECEIPT_RESERVE_BYTES = 128*1024
NORMAL_CONTROL_LIMIT_BYTES = PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES
THREADS, TOOL_ROLES = historical.THREADS, historical.TOOL_ROLES
NEW_SOURCE_NAMES = proposal.NEW_SOURCE_NAMES
SOURCE_COUNT = 243
BASELINE = C/'RETAINED_BASELINE.json.gz'
BASELINE_SCHEMA = 'SPOT_GATE_RETAINED_205_ROOT_BASELINE_V1'
BASELINE_STATUS = 'PASS_FROZEN_205_ROOT_BOUNDARY'
CLEAN_STATUS = 'PASS_CLEAN_205_ROOT_RESOURCE_AUDIT'
PREPARATION_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_PREPARATION_V1'
RESOURCE_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_PREPARATION_RESOURCES_V1'
AUTHORIZATION_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_PREPARATION_AUTHORIZATION_V1'
AUDIT_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_PREPARATION_RESOURCE_WORKER_V1'
LAUNCH_SCHEMA = 'SPOT_PREFIX_FORWARD_GATE_BUILD_LAUNCH_V1'
QUALIFICATION_SCHEMA = 'SPOT_GATE_BUILD_QUALIFICATIONS_V1'
ALLOWED_OPERATIONS = ['gate60-full-build-only-no-transport']
PHASES = ('prepare', 'before', 'after')
HISTORICAL_SCOPE = historical.HISTORICAL_SCOPE


def integer(value, label='byte count'):
    return proposal.integer(value, label)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


environment = historical.environment
owner_clock = historical.owner_clock
validate_budget = historical.validate_budget


class Budget(historical.Budget):
    def __init__(self, started, *, worker=False, finalization_only=False):
        super().__init__(started, worker=worker, finalization_only=finalization_only)
        self.worker_started = STARTED


def no_process(event, args):
    historical.no_process(event, args)


def common_fields():
    return dict(scope=str(C), control=MODE, paths=dict(PATHS), limits=dict(LIMITS),
                resource_paths=dict(RESOURCE_PATHS), resource_envelopes=dict(PHYSICAL_ALL),
                source_resource_envelopes=dict(SOURCE_ALL), resource_caps=dict(CAPS),
                envelopes=dict(ENVELOPES), source_envelopes=dict(SOURCE_ENVELOPES),
                environment=environment(), transport_authorized=False,
                initialization_authorized=False, execution_admitted=False)


def authorization_template(user_statement):
    """Create a value only; the caller must have actual future user authorization."""
    return validate_authorization(dict(schema=AUTHORIZATION_SCHEMA,
        status='APPROVED_PREPARATION_ONLY', user_statement=user_statement,
        allowed_operations=list(ALLOWED_OPERATIONS), **common_fields()))


def validate_authorization(auth):
    fields = {'schema', 'status', 'user_statement', 'allowed_operations', *common_fields()}
    need(type(auth) is dict and set(auth) == fields and
         auth['schema'] == AUTHORIZATION_SCHEMA and auth['status'] == 'APPROVED_PREPARATION_ONLY',
         'future exact 7.5 GiB / 424 MiB scope authorization required')
    for key, value in common_fields().items():
        need(exact(auth[key], value), 'authorization scope differs: '+key)
    need(auth['allowed_operations'] == ALLOWED_OPERATIONS and
         type(auth['user_statement']) is str and bool(auth['user_statement'].strip()) and
         os.getuid() == os.geteuid(), 'explicit same-scope user statement required')
    return auth


def operation_path(stem, operation):
    need(operation == 'build' and stem in ('PREPARATION', 'RESOURCES'), 'known build evidence')
    return C/(stem+'_BUILD.json.gz')


def launch_path(operation='build'):
    need(operation == 'build', 'known operation')
    return C/'BUILD_LAUNCH.json.gz'


def audit_report_path(operation, phase):
    need(operation == 'build' and phase in ('before', 'after'), 'known audit phase')
    return C/('RESOURCE_AUDIT_BUILD_'+phase.upper()+'.json.gz')


def publish(path, value, check=lambda: None):
    path = historical.old.previous.safe(path)
    need(path.parent == C and C.is_dir() and not os.path.lexists(path),
         'exclusive existing current control publication required')
    data = raw_json(value)
    if path.suffix == '.gz':
        data = gzip.compress(data, mtime=0)
    need(historical.old.previous.bytes_in(C)+len(data) < NORMAL_CONTROL_LIMIT_BYTES,
         'control envelope with final receipt reserve')
    check()
    with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600), 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    check()
    need(historical.old.previous.bytes_in(C) < NORMAL_CONTROL_LIMIT_BYTES, 'published control bound')
    return pin(path, check)


def strict_terminal(tool, report_pin, status):
    end = legacy.terminal(tool)
    # Reject extra JSON and trailing text; the actual final payload is one object.
    decoded = legacy.frozen.old.decode(tool['calls'][-1]['output'].strip().encode())
    need(exact(end, decoded) and end.get('status') == status and
         exact(end.get('report_pin'), report_pin), 'actual closed terminal/report binding differs')
    return end


def complete_roots(inherited):
    proposal.previous.root_paths(inherited, 205)
    return proposal.previous.root_paths([*inherited, *(RESOURCE_PATHS[k] for k in PHYSICAL_ALL)], 210)


def scan_retained_roots(roots, check=lambda: None):
    """Complete metadata scan; retained aliases never receive payload twice."""
    complete_roots(roots)
    identity = historical.old.previous.identity._identity
    charged, rows = [Path(value) for value in roots], {}
    for name in roots:
        root = historical.old.previous.safe(name)
        if not os.path.lexists(root):
            rows[name] = dict(state='ABSENT')
            continue
        need(root.is_dir(), 'retained root must be a directory')
        h, count, total, links = hashlib.sha256(), 0, 0, {}
        for path in [root, *sorted(root.rglob('*'))]:
            check()
            info, alias = path.lstat(), None
            relative = str(path.relative_to(root))
            if stat.S_ISLNK(info.st_mode):
                need(info.st_nlink == 1, 'retained multiple-link alias refused')
                text, target = os.readlink(path), path.resolve(strict=True)
                target_info = target.lstat()
                need(any(target.is_relative_to(parent) for parent in charged) and
                     stat.S_ISREG(target_info.st_mode) and target_info.st_nlink == 1,
                     'retained alias must resolve to a charged ordinary file')
                alias = dict(link_identity=list(identity(info)), readlink=text,
                             target_path=str(target), target_identity=list(identity(target_info)))
                need(os.readlink(path) == text and path.resolve(strict=True) == target and
                     identity(target.lstat()) == identity(target_info), 'retained alias changed')
                links[relative] = alias
            elif stat.S_ISREG(info.st_mode):
                need(info.st_nlink == 1, 'retained hardlink refused')
                count += 1
                total += info.st_size
            else:
                need(stat.S_ISDIR(info.st_mode), 'retained special file refused')
            h.update(raw_json([relative, *identity(info), alias]))
            h.update(b'\n')
            need(identity(path.lstat()) == identity(info), 'retained entry changed during scan')
        rows[name] = dict(state='PRESENT', files=count, bytes=total,
                          symlinks=links, metadata_sha256=h.hexdigest())
    return rows


def tools_now(check=lambda: None):
    # Pure retained tool/GC/copy pins; this never runs the old source collector.
    return historical.tools_now(check)


def manifest_sha():
    manifest, _, _ = recipe.source_plan(MODE)
    return hashlib.sha256(recipe.canonical(manifest)).hexdigest()


def current_sources(check=lambda: None):
    baseline, bp = read(BASELINE, check)
    sources = proposal.current_sources(baseline['full_report'], check)
    need(exact(sources, baseline['source_pins']), 'current 243-source baseline drift')
    return sources, dict(baseline_pin=bp, frozen_candidate_retention_pin=pin(proposal.RETENTION, check))


def validate_clean_audit(full_report, report_pin, tool, owner_started):
    proposal.previous.validate_base(full_report)
    need(full_report.get('owner_started') == owner_started and
         type(report_pin) is dict and report_pin['path'] == str(C/'CLEAN_205_RESOURCES.json.gz'),
         'same-clock explicit clean audit source required')
    end = strict_terminal(tool, report_pin, CLEAN_STATUS)
    need(end.get('owner_started') == owner_started and end.get('source_count') == 226 and
         end.get('root_count') == 205 and all(end.get(k) is False for k in
         ('compiler_started', 'transport_started', 'execution_admitted')),
         'closed clean-226/205-root audit required')
    validate_budget(full_report['budget'])
    validate_budget(end['budget'])
    need(end['budget']['elapsed_seconds'] >= full_report['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes'] >= full_report['budget']['peak_rss_bytes'],
         'actual terminal budget must cover full audit and publication')
    return end


def validate_baseline(value, check=lambda: None):
    need(value.get('schema') == BASELINE_SCHEMA and value.get('status') == BASELINE_STATUS and
         value.get('transport_started') is False and value.get('compiler_started') is False,
         'complete future baseline required')
    full = value['full_report']
    proposal.previous.validate_base(full)
    sources = value['source_pins']
    proposal.validate_source_union(full, sources)
    need(len(sources) == SOURCE_COUNT and value['source_closure_sha256'] == digest(sources) and
         value['full_report_sha256'] == digest(full) and
         exact(value['root_paths'], full['root_paths']) and
         set(value['root_snapshot']) == set(full['root_paths']) and
         len(value['root_snapshot']) == 205, 'full root/source baseline identities')
    complete_roots(value['root_paths'])
    clean, cp = read(C/'CLEAN_205_RESOURCES.json.gz', check)
    tool, tp = read(C/'CLEAN_205_RESOURCES_TOOL_RETURN.json', check)
    need(exact(cp, value['clean_report_pin']) and exact(tp, value['clean_tool_pin']) and
         exact(clean, full), 'actual full clean audit preserved byte-for-byte')
    validate_clean_audit(full, cp, tool, value['owner_started'])
    auth, ap = read(C/'RESOURCE_AUTHORIZATION.json.gz', check)
    validate_authorization(auth)
    need(exact(ap, value['authorization_pin']) and exact(value['environment'], environment()),
         'baseline authorization or Host changed')
    tools, aliases = tools_now(check)
    need(exact(tools, value['tool_pins']) and exact(aliases, value['tool_aliases']),
         'baseline complete tool identities changed')
    verify(value['document_pin'], check)
    for expected in sources.values():
        verify(expected, check)
    return value


def capture_retained_baseline(full_report, check=lambda: None, *, owner_started):
    """Future-only: clean audit + real tool return must precede this import."""
    owner_clock(owner_started)
    auth, ap = read(C/'RESOURCE_AUTHORIZATION.json.gz', check)
    validate_authorization(auth)
    clean, cp = read(C/'CLEAN_205_RESOURCES.json.gz', check)
    tool, tp = read(C/'CLEAN_205_RESOURCES_TOOL_RETURN.json', check)
    need(exact(clean, full_report), 'capture must use the actual saved clean audit')
    validate_clean_audit(full_report, cp, tool, owner_started)
    sources = proposal.current_sources(full_report, check)
    need(len(sources) == SOURCE_COUNT, 'all 243 sources required')
    for role in ('export', 'build', 'candidate'):
        need(not os.path.lexists(PATHS[role]), 'new build root already used')
    snapshot = scan_retained_roots(full_report['root_paths'], check)
    tools, aliases = tools_now(check)
    value = dict(schema=BASELINE_SCHEMA, status=BASELINE_STATUS, full_report=full_report,
                 full_report_sha256=digest(full_report), clean_report_pin=cp, clean_tool_pin=tp,
                 root_paths=full_report['root_paths'], root_snapshot=snapshot,
                 source_pins=sources, source_closure_sha256=digest(sources),
                 environment=environment(), tool_pins=tools, tool_aliases=aliases,
                 document_pin=pin(proposal.DOC, check), authorization_pin=ap,
                 owner_started=owner_started, compiler_started=False, transport_started=False)
    validate_baseline(value, check)
    need(exact(snapshot, scan_retained_roots(value['root_paths'], check)), 'capture root boundary changed')
    owner_clock(owner_started)
    return publish(BASELINE, value, check), value


def zero_usage():
    return {role: dict(bytes=0, source_bytes=0, files=0) for role in RESOURCE_PATHS}


def validate_usage(usage):
    need(type(usage) is dict and set(usage) == set(RESOURCE_PATHS), 'complete five-role usage')
    for role, row in usage.items():
        need(type(row) is dict and set(row) == {'bytes', 'source_bytes', 'files'}, 'exact usage fields')
        for key, value in row.items():
            integer(value, role+'.'+key)
        need(row['source_bytes'] <= row['bytes'] <= PHYSICAL_ALL[role] and
             row['source_bytes'] <= SOURCE_ALL[role], 'role envelope exceeded: '+role)
    return usage


def scan_roles(check=lambda: None):
    rows = zero_usage()
    io = historical.old.previous
    for role, name in RESOURCE_PATHS.items():
        root = io.safe(name)
        if not os.path.lexists(root):
            continue
        need(root.is_dir(), 'ordinary current role directory')
        for path in sorted(root.rglob('*')):
            check()
            info = path.lstat()
            need(not stat.S_ISLNK(info.st_mode), 'new role symlink refused')
            if stat.S_ISDIR(info.st_mode):
                continue
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'ordinary single-link role file')
            row = rows[role]
            row['files'] += 1
            row['bytes'] += info.st_size
            rel = str(path.relative_to(root))
            eligible = (role == 'candidate' and rel in io.frozen.RUNTIME_NAMES) or (
                role == 'build' and (path.suffix in ('.o', '.a') or (
                    rel.startswith('runtime/') and rel[8:] in io.frozen.RUNTIME_NAMES)))
            if not (eligible and io.binary_content(path)):
                row['source_bytes'] += info.st_size
            need(io.identity._identity(path.lstat()) == io.identity._identity(info), 'role scan raced a write')
    return validate_usage(rows)


def project_budget(base, usage):
    """Keep all old pools plus complete new envelopes and both cap deltas."""
    validate_usage(usage)
    full = base['full_report']
    forecast = proposal.future_build(full)
    values = dict(forecast['values'])
    free, fd = integer(base['current_free_bytes']), integer(base['current_open_unlinked_bytes'])
    actual = sum(row['bytes'] for row in usage.values())
    values[proposal.FIELDS[0]] += fd-full['baseline_open_unlinked_bytes']
    values[proposal.FIELDS[3]] += free-full['filesystem_free_bytes']+actual
    gates = proposal.previous.gates(values, CAPS)
    gates.update(old_output=full['gates']['output'] is True,
                 old_control=full['gates']['control'] is True)
    return dict(values, gates=gates, root_count=210,
                complete_directory_reserve_bytes=sum(PHYSICAL_ALL.values()),
                directory_actual_bytes=actual,
                directory_remaining_bytes=sum(PHYSICAL_ALL.values())-actual,
                source_envelope_bytes=sum(SOURCE_ALL.values()),
                future_external_implementation_full_bytes=proposal.previous.EXTERNAL,
                future_external_implementation_actual_credited_bytes=0,
                inherited_offline_pool_bytes=proposal.OLD_POOL_BYTES,
                inherited_preparation_physical_bytes=proposal.PHYSICAL_POOL_BYTES,
                inherited_preparation_source_bytes=proposal.SOURCE_POOL_BYTES,
                additional_source_disk_reserve_bytes=CAPS['source_bytes']-proposal.CAPS['source_bytes'],
                additional_fresh_cap_history_free_reserve_bytes=CAPS['fresh_bytes']-proposal.CAPS['fresh_bytes'],
                all_205_roots_rescanned=True, all_existing_reserves_retained=True,
                old_output_reserves_reused=False, old_build_slots_reused=False)


def full_resources(check=lambda: None, *, operation, phase, owner_started):
    need(operation == 'build' and phase in PHASES, 'known resource context')
    owner_clock(owner_started, finalization_only=phase == 'after')
    baseline, bp = read(BASELINE, check)
    validate_baseline(baseline, check)
    sources, anchors = current_sources(check)
    snapshot = scan_retained_roots(baseline['root_paths'], check)
    need(exact(snapshot, baseline['root_snapshot']), 'any old205 root change is refused')
    free = shutil.disk_usage(ROOT).free
    observed = execution.owned_open_unlinked([os.getpid()], check)
    need(type(observed) is dict and type(observed.get('bytes')) is int, 'actual own FD measurement')
    usage = scan_roles(check)
    current = dict(baseline, current_free_bytes=free, current_open_unlinked_bytes=observed['bytes'])
    forecast = project_budget(current, usage)
    for expected in sources.values():
        verify(expected, check)
    proposal.validate_source_union(baseline['full_report'], sources)
    need(exact(usage, scan_roles(check)), 'current role boundary changed')
    check()
    facts = dict(elapsed_seconds=time.monotonic()-owner_started,
                 peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 wall_cap_seconds=300, work_cap_seconds=290, rss_cap_bytes=512*MIB,
                 threads=1, finalization_only=phase == 'after')
    validate_budget(facts, finalization_only=phase == 'after')
    return dict(schema=RESOURCE_SCHEMA, status='MEASURED_NOT_ADMITTED',
                operation=operation, phase=phase, owner_started=owner_started,
                **common_fields(), source_pins=sources, source_closure_sha256=digest(sources),
                anchors=anchors, baseline_pin=bp, retained_root_snapshot_sha256=digest(snapshot),
                inherited_root_paths=baseline['root_paths'], root_paths=complete_roots(baseline['root_paths']),
                current_free_bytes=free, current_open_unlinked_bytes=observed['bytes'],
                inherited_resource_audit=dict(filesystem_free_bytes=free,
                                             baseline_open_unlinked_bytes=observed['bytes']),
                role_usage=usage, forecast=forecast, read_only=True, native_children_started=0,
                read_only_host_binding_pending=True, budget=facts)


def validate_resources(report, *, operation, phase, owner_started, source_pins):
    need(report.get('schema') == RESOURCE_SCHEMA and report.get('status') in
         ('MEASURED_NOT_ADMITTED', 'PASS_PREPARATION_RESOURCES') and
         report.get('operation') == operation == 'build' and report.get('phase') == phase
         and phase in PHASES and report.get('owner_started') == owner_started, 'exact resource context')
    for key, value in common_fields().items():
        need(exact(report.get(key), value), 'resource scope differs: '+key)
    baseline, bp = read(BASELINE)
    validate_baseline(baseline)
    need(exact(report['baseline_pin'], bp) and exact(source_pins, baseline['source_pins']) and
         exact(report['source_pins'], source_pins) and report['source_closure_sha256'] == digest(source_pins),
         'resource baseline/source identity differs')
    need(exact(report['inherited_root_paths'], baseline['root_paths']) and
         exact(report['root_paths'], complete_roots(baseline['root_paths'])) and
         report['retained_root_snapshot_sha256'] == digest(baseline['root_snapshot']), 'complete210 roots')
    current = dict(baseline, current_free_bytes=report['current_free_bytes'],
                   current_open_unlinked_bytes=report['current_open_unlinked_bytes'])
    expected = project_budget(current, report['role_usage'])
    need(exact(expected, report['forecast']) and all(expected['gates'].values()), 'complete build gates')
    need(report['read_only'] is True and type(report['native_children_started']) is int and
         report['native_children_started'] == 0 and report['read_only_host_binding_pending'] is True,
         'childless audit cannot certify the future Host binding')
    validate_budget(report['budget'], finalization_only=phase == 'after')
    return report


def expected_pure_ids():
    owner = importlib.import_module('a1b2a3_gate_native_validation')
    return owner.native.previous.suite_ids(owner.pure_suite())


def verify_command_output(command, check=lambda: None):
    expected = command['saved_stdout_pin']
    need(type(expected) is dict and set(expected) in (
         {'path', 'size_bytes', 'sha256'}, {'path', 'size_bytes', 'sha256', 'identity'}) and
         Path(expected['path']).is_relative_to(proposal.C), 'owned exact stdout pin required')
    observed = pin(expected['path'], check)
    need(all(exact(observed[key], value) for key, value in expected.items()), 'saved stdout bytes changed')
    h, size = hashlib.sha256(), 0
    with gzip.open(expected['path'], 'rb') as stream:
        while chunk := stream.read(65536):
            check()
            size += len(chunk)
            need(size <= 8*MIB, 'bounded original stdout bytes')
            h.update(chunk)
    need(size == command['stdout_bytes'] and h.hexdigest() == command['stdout_sha256'] and
         exact(pin(expected['path'], check), observed), 'streamed raw stdout digest/identity differs')
    return observed


def validate_native_cleanup(command):
    need(type(command.get('raw_status')) is int and os.WIFEXITED(command['raw_status']) and
         os.waitstatus_to_exitcode(command['raw_status']) == command['returncode'],
         'independent ordinary raw wait status must match returncode')
    cleanup = command['cleanup']
    child = cleanup.get('native', {})
    need(cleanup.get('schema') == 'A1B2A3_HOST_REAPING_V1' and cleanup.get('cleanup_complete') is True and
         cleanup.get('exit_status_observed') is True and cleanup.get('deadline_exceeded') is False and
         type(cleanup.get('events_dropped')) is int and cleanup['events_dropped'] == 0 and cleanup.get('watcher') is None and
         cleanup.get('group_observations', {}).get('native', {}).get('state') == 'ABSENT' and
         type(command.get('pid')) is int and command['pid'] > 0 and child.get('pid') == command['pid']
         and type(child.get('owner_pid')) is int and
         child['owner_pid'] > 0 and child.get('reaped') is True and
         child.get('state') == 'REAPED' and child.get('exit_status_observed') is True and
         child.get('ownership_valid') is False and type(child.get('raw_status')) is int and
         child['raw_status'] == command['raw_status'] and type(child.get('returncode')) is int and
         child['returncode'] == command['returncode'] and type(child.get('events_dropped')) is int and
         child['events_dropped'] == 0, 'complete independently reaped native/group evidence required')
    return child['owner_pid']


def validate_bound_tools(value, check=lambda: None):
    binding, bp = read(execution.formal.BINDING, check)
    need(bp['sha256'] == execution.formal.BINDING_SHA, 'original active Host binding changed')
    saved = value['bound_tools']
    need(set(saved) == {'binding_pin', 'aliases', 'resolved_paths', 'tool_pins'} and
         exact(saved['binding_pin'], bp), 'exact bound-tool origin required')
    for field in ('aliases', 'resolved_paths', 'tool_pins'):
        need(set(saved[field]) == {'fc', 'ps'}, 'both bound native tools required')
    for role, field in (('fc', 'compiler_pin'), ('ps', 'ps_pin')):
        expected = binding['tool_pins'][role]
        need(exact(saved['tool_pins'][role], expected) and
             saved['aliases'][role] == binding['tool_aliases'][role] and
             saved['resolved_paths'][role] == expected['path'] ==
             str(Path(saved['aliases'][role]).resolve(strict=True)) and
             exact(value[field], {key: expected[key] for key in ('path', 'size_bytes', 'sha256')}),
             'actual compiler/process tool differs from bound Host')
        verify(expected, check, tool=True)
    need(saved['aliases']['ps'] == saved['resolved_paths']['ps'] == '/bin/ps', 'fixed system ps')
    return saved


def validate_reader_boundaries(value, owner_pid):
    rows = value.get('reader_boundary_evidence')
    expected = [(tag, scenario, phase) for tag, scenario, _, _ in fixture.CASES
                for phase in ('before', 'after')]
    need(type(rows) is list and len(rows) == len(expected) == 14,
         'all seven reader cases need both full resource boundaries')
    need(type(value.get('owner_pid')) is int and value['owner_pid'] == owner_pid and
         finite(value.get('owner_started')) and value['owner_started'] >= 0,
         'same actual native reader owner required')
    gates = dict.fromkeys(('control', 'free', 'fresh', 'history', 'log', 'output', 'source'), True)
    elapsed, descriptors = -1., -1
    for row, identity in zip(rows, expected):
        need(type(row) is dict and (row.get('tag'), row.get('scenario'), row.get('phase')) == identity and
             row.get('status') == 'PASS_DETACHED_READER_BOUNDARY' and not row.get('failure') and
             row.get('owner_pid') == owner_pid and row.get('owner_started') == value['owner_started'] and
             row.get('active_child') is False and row.get('pending_child') is False,
             'ordered same-owner childless reader boundary required')
        need(finite(row.get('elapsed_seconds')) and elapsed <= row['elapsed_seconds'] < 290 and
             row['elapsed_seconds'] <= value['elapsed_seconds'] and
             0 <= integer(row['sampled_tree_peak_bytes']) <= integer(row['conservative_tree_peak_bytes']) <=
             value['conservative_tree_peak_bytes'] < 512*MIB,
             'reader boundary must retain original work clock and full-tree RSS')
        before, after = integer(row['fd_samples_before']), integer(row['fd_samples'])
        need(descriptors <= before < after <= integer(value['fd_samples']) and
             integer(row['open_unlinked_bytes']) < 16*MIB and
             integer(row['source_pool_peak_bytes']) < proposal.SOURCE_POOL_BYTES and
             integer(row['physical_pool_peak_bytes']) < proposal.PHYSICAL_POOL_BYTES and
             exact(row.get('resource_gates'), gates),
             'actual refreshed descriptor accounting and complete passing resource gates required')
        elapsed, descriptors = row['elapsed_seconds'], after
    return rows


def validate_validation_report(value, tool, rp, sources, mode, check=lambda: None):
    status = 'PASS_GATE_PREPARATION_'+mode.upper()
    end = strict_terminal(tool, rp, status)
    need(value.get('schema') == 'SPOT_GATE_PREPARATION_VALIDATION_V1' and
         value.get('status') == status and value.get('mode') == mode and value.get('failure') is None
         and exact(value.get('source_pins'), sources) and
         value.get('source_closure_sha256') == digest(sources), 'actual same-source qualification required')
    need(finite(value.get('elapsed_seconds')) and 0 <= value['elapsed_seconds'] < 300 and
         exact(value.get('limits'), proposal.LIMITS) and
         0 <= integer(value['sampled_tree_peak_bytes']) <= integer(value['conservative_tree_peak_bytes']) < 512*MIB,
         'qualification original full-tree time/memory limits')
    legacy.validate_budget(end['budget'])
    need(end['budget']['elapsed_seconds'] >= value['elapsed_seconds'] and
         end['budget']['peak_rss_bytes'] >= value['conservative_tree_peak_bytes'] and
         end.get('source_count') == SOURCE_COUNT and end.get('root_count') == 205 and
         all(end.get(key) is value[key] for key in ('compiler_started', 'native_fixture_started', 'transport_started')),
         'actual terminal must cover complete qualified report publication')
    validate_bound_tools(value, check)
    for key in ('production_build_started', 'transport_started', 'initialization_started', 'execution_admitted'):
        need(value.get(key) is False, 'manufactured qualification scope differs')
    rows = value['tests']
    need(type(rows) is list and len(rows) == 1, 'one complete declared suite')
    row = rows[0]
    ids = row.get('declared')
    need(type(ids) is list and type(row.get('count')) is int and
         ids == row.get('executed') and len(ids) == len(set(ids)) == row['count']
         and bool(ids) and all(type(row.get(k)) is int and row[k] == 0 for k in ('failures', 'errors', 'skipped')),
         'all declared cases must execute once without skip')
    if mode == 'native':
        observation = value['observations']
        need(value['compiler_started'] is True and value['native_fixture_started'] is True and
             observation['schema'] == fixture.SCHEMA and observation['status'] == fixture.STATUS and
             ids == list(fixture.CHECKS) and observation['tests'] == row and
             observation['comparisons'] == dict(first_30_physical_bit_patterns_equal=True,
                 first_30_original_streams_byte_equal=True, all_1800_by_370_field_elements_checked=True)
             and observation['physics_qualified'] is False and
             observation['native_transport_equivalence_verified'] is False, 'complete manufactured native qualification')
        need(len(observation['cases']) == len(fixture.CASES) and
             [(row['tag'], row['scenario']) for row in observation['cases']] ==
             [(tag, case) for tag, case, _, _ in fixture.CASES], 'all seven actual native scenarios')
        commands = value['commands']
        need(type(commands) is list and len(commands) == 23 and
             [row['kind'] for row in commands] == ['compiler']*16+['manufactured-group-kernel']*7,
             'all fourteen compiles, two links and seven native runs')
        owners = set()
        for index, command in enumerate(commands):
            need(command.get('launch_attempts') == 1 and command.get('exit_status_observed') is True and
                 type(command.get('returncode')) is int and command.get('cleanup', {}).get('cleanup_complete') is True
                 and not command.get('failure') and finite(command.get('elapsed_seconds')) and
                 0 <= command['elapsed_seconds'] < 20 and command.get('wall_cap_seconds') == 20 and
                 command.get('cpu_cap_seconds') == 20 and command.get('stdout_eof_observed') is True and
                 command.get('saved_stdout_exact_readback') is True and
                 not command.get('stream_finalization_errors') and not command.get('stdout_evidence_error') and
                 command.get('raw_stdout_disk_bytes') == 0, 'independent bounded native exit and stdout cleanup required')
            expected = 17 if index == 22 else 0
            need(command['returncode'] == expected, 'native command/case raw exit differs')
            if index >= 16:
                need(observation['cases'][index-16]['returncode'] == expected, 'actual scenario raw returncode differs')
            owners.add(validate_native_cleanup(command))
            verify_command_output(command, check)
        need(len(owners) == 1, 'one native qualification owner required')
        validate_reader_boundaries(value, next(iter(owners)))
    else:
        need(value['compiler_started'] is False and value['native_fixture_started'] is False,
             'pure regression cannot start native children')
        need(ids == expected_pure_ids() and value['commands'] == [] and
             value.get('reader_boundary_evidence') == [], 'entire declared pure suite without native readers required')
    return value


def qualification_evidence(sources, check=lambda: None):
    value, qp = read(C/'QUALIFICATIONS.json.gz', check)
    required = {'schema', 'source_closure_sha256', 'pure_report_pin', 'pure_tool_pin',
                'native_report_pin', 'native_tool_pin', 'implementation_retention_pin'}
    need(set(value) == required and value['schema'] == QUALIFICATION_SCHEMA and
         value['source_closure_sha256'] == digest(sources), 'explicit same-source qualification pointers')
    for mode in ('pure', 'native'):
        rp, tp = value[mode+'_report_pin'], value[mode+'_tool_pin']
        need(Path(rp['path']).is_relative_to(proposal.C) and Path(tp['path']).is_relative_to(proposal.C),
             'qualification belongs to the frozen native preparation scope')
        report, actual = read(rp['path'], check)
        tool, actual_tool = read(tp['path'], check)
        need(exact(actual, rp) and exact(actual_tool, tp), 'qualification original byte pins changed')
        validate_validation_report(report, tool, rp, sources, mode, check)
    rp = value['implementation_retention_pin']
    need(Path(rp['path']).parent == BACKUP, 'independent future backup root required')
    retained, actual = read(rp['path'], check)
    need(exact(actual, rp) and retained.get('schema') == 'SPOT_GATE_BUILD_IMPLEMENTATION_RETENTION_V1'
         and retained.get('status') == 'PASS_ALL_ORIGINAL_BYTES_RESTORED' and
         exact(retained.get('source_pins'), {str(ROOT/name): sources[str(ROOT/name)] for name in NEW_SOURCE_NAMES})
         and retained.get('restore', {}).get('all_original_bytes_verified') is True and
         retained['restore'].get('files') == len(NEW_SOURCE_NAMES), 'all eleven source bytes restored')
    archive = retained['archive_pin']
    need(Path(archive['path']).parent == BACKUP and archive['size_bytes'] < PHYSICAL_ALL['backup'],
         'bounded independent raw source archive')
    verify(archive, check)
    return dict(qualification_manifest_pin=qp, qualification_pins=value,
                implementation_backup=dict(retention_pin=rp, archive_pin=archive))


def prepare(check=lambda: None, *, operation, owner_started):
    need(operation == 'build', 'known preparation operation')
    owner_clock(owner_started)
    for role in ('export', 'build', 'candidate'):
        need(not os.path.lexists(PATHS[role]), 'new role already used: '+role)
    auth, ap = read(C/'RESOURCE_AUTHORIZATION.json.gz', check)
    validate_authorization(auth)
    sources, _ = current_sources(check)
    qualified = qualification_evidence(sources, check)
    retained = historical.historical_qualifications(check)
    tools, aliases = tools_now(check)
    resources = full_resources(check, operation=operation, phase='prepare', owner_started=owner_started)
    validate_resources(resources, operation=operation, phase='prepare', owner_started=owner_started, source_pins=sources)
    manifest = manifest_sha()
    resources.update(status='PASS_PREPARATION_RESOURCES', authorization_checked=True,
        authorization_pin=ap, tool_pins=tools, tool_aliases=aliases,
        source_manifest_sha256=manifest, **qualified, **retained)
    rp = publish(operation_path('RESOURCES', operation), resources, check)
    receipt = dict(schema=PREPARATION_SCHEMA, status='PASS_PREPARATION_ONLY', operation=operation,
        **common_fields(), source_pins=sources, source_closure_sha256=digest(sources),
        source_manifest_sha256=manifest, tool_pins=tools, tool_aliases=aliases,
        resource_report_pin=rp, authorization_pin=ap, owner_started=owner_started,
        measured=resources['forecast'], read_only_host_binding_pending=True, **qualified, **retained)
    validate_preparation_evidence(receipt, check)
    return publish(operation_path('PREPARATION', operation), receipt, check), receipt


def validate_preparation_shape(receipt):
    fields = {'schema', 'status', 'operation', *common_fields(), 'source_pins',
              'source_closure_sha256', 'source_manifest_sha256', 'tool_pins', 'tool_aliases',
              'resource_report_pin', 'authorization_pin', 'owner_started', 'measured',
              'read_only_host_binding_pending', 'qualification_manifest_pin', 'qualification_pins',
              'implementation_backup', 'gc_qualification_pin', 'copy_qualification_pin',
              'installed_libraries_pin', 'historical_references', 'historical_qualifications_reused',
              'no_new_cross_path_object_equivalence_claim'}
    need(type(receipt) is dict and set(receipt) == fields and receipt.get('schema') == PREPARATION_SCHEMA and
         receipt.get('status') == 'PASS_PREPARATION_ONLY' and receipt.get('operation') == 'build',
         'complete future gate preparation receipt')
    for key, value in common_fields().items():
        need(exact(receipt.get(key), value), 'preparation scope differs: '+key)
    need(type(receipt.get('source_pins')) is dict and len(receipt['source_pins']) == SOURCE_COUNT and
         receipt['source_closure_sha256'] == digest(receipt['source_pins']) and
         all(name == row.get('path') for name, row in receipt['source_pins'].items()),
         'explicit complete 243-source preparation')
    need(set(receipt['tool_pins']) == set(receipt['tool_aliases']) == TOOL_ROLES and
         finite(receipt['owner_started']) and receipt['owner_started'] >= 0 and
         receipt['read_only_host_binding_pending'] is True, 'tool/clock/qualification scope')
    return receipt


def validate_preparation_evidence(receipt, check=lambda: None):
    validate_preparation_shape(receipt)
    auth, ap = read(C/'RESOURCE_AUTHORIZATION.json.gz', check)
    validate_authorization(auth)
    report, rp = read(operation_path('RESOURCES', 'build'), check)
    need(exact(receipt['authorization_pin'], ap) and exact(receipt['resource_report_pin'], rp) and
         report.get('authorization_checked') is True and exact(report.get('authorization_pin'), ap),
         'actual formal authorization and resource pins required')
    validate_resources(report, operation='build', phase='prepare', owner_started=receipt['owner_started'],
                       source_pins=receipt['source_pins'])
    need(report['status'] == 'PASS_PREPARATION_RESOURCES' and exact(report['forecast'], receipt['measured']),
         'prepared full forecast differs')
    qualified = qualification_evidence(receipt['source_pins'], check)
    retained = historical.historical_qualifications(check)
    tools, aliases = tools_now(check)
    for key, value in dict(**qualified, **retained, tool_pins=tools, tool_aliases=aliases).items():
        need(exact(receipt.get(key), value) and exact(report.get(key), value), 'preparation evidence differs: '+key)
    need(receipt['source_manifest_sha256'] == report['source_manifest_sha256'] == manifest_sha(),
         'current derived source manifest differs')
    return receipt


def validate_launch(launch, *, operation, owner_started, owner_pid=None, preparation_pin=None):
    fields = {'schema', 'operation', 'owner_started', 'owner_pid', 'preparation_pin',
              'limits', 'paths', 'transport_started', 'environment', 'source_closure_sha256'}
    need(type(launch) is dict and set(launch) == fields and launch['schema'] == LAUNCH_SCHEMA and
         launch['operation'] == operation == 'build' and finite(owner_started) and owner_started >= 0 and
         type(launch['owner_started']) in (int, float) and launch['owner_started'] == owner_started,
         'exact same-clock new launch required')
    need(type(launch['owner_pid']) is int and launch['owner_pid'] > 0 and
         (owner_pid is None or launch['owner_pid'] == owner_pid), 'direct supervisor owner PID')
    need(exact(launch['limits'], LIMITS) and exact(launch['paths'], PATHS) and
         exact(launch['environment'], environment()) and launch['transport_started'] is False,
         'launch Host/path/time/no-transport limits')
    need(launch['preparation_pin']['path'] == str(operation_path('PREPARATION', 'build')) and
         (preparation_pin is None or exact(launch['preparation_pin'], preparation_pin)) and
         type(launch['source_closure_sha256']) is str and len(launch['source_closure_sha256']) == 64,
         'same complete preparation/source binding')
    return launch


def audit_worker(operation, phase, budget):
    need(operation == 'build' and phase in ('before', 'after') and
         budget.finalization_only is (phase == 'after'), 'bounded read-only audit operation')
    sys.addaudithook(no_process)
    launch, lp = read(launch_path(operation), budget.check)
    prep, pp = read(operation_path('PREPARATION', operation), budget.check)
    validate_launch(launch, operation=operation, owner_started=budget.started,
                    owner_pid=os.getppid(), preparation_pin=pp)
    validate_preparation_evidence(prep, budget.check)
    need(launch['source_closure_sha256'] == prep['source_closure_sha256'], 'launch source closure differs')
    resources = full_resources(budget.check, operation=operation, phase=phase, owner_started=budget.started)
    validate_resources(resources, operation=operation, phase=phase, owner_started=budget.started,
                       source_pins=prep['source_pins'])
    report = dict(schema=AUDIT_SCHEMA, status='PASS_READONLY_RESOURCE_AUDIT',
        operation=operation, phase=phase, owner_started=budget.started, owner_pid=launch['owner_pid'],
        launch_pin=lp, resources=resources, budget=budget.facts(), transport_started=False,
        initialization_started=False, execution_admitted=False)
    rp = publish(audit_report_path(operation, phase), report, budget.check)
    print(json.dumps(dict(status=report['status'], operation=operation, phase=phase,
        owner_started=budget.started, owner_pid=launch['owner_pid'], launch_pin=lp, report_pin=rp,
        source_closure_sha256=resources['source_closure_sha256'], forecast=resources['forecast'],
        filesystem_free_bytes=resources['current_free_bytes'],
        active_owned_bytes=sum(resources['role_usage'][role]['bytes'] for role in PATHS),
        baseline_open_unlinked_bytes=resources['current_open_unlinked_bytes'],
        budget=budget.facts(), transport_started=False)))
    return 0


def validate_audit_report(value, phase, started, sources, *, operation='build'):
    need(value.get('schema') == AUDIT_SCHEMA and value.get('status') == 'PASS_READONLY_RESOURCE_AUDIT' and
         value.get('operation') == operation and value.get('phase') == phase and
         value.get('owner_started') == started and type(value.get('owner_pid')) is int and
         value['owner_pid'] > 0 and value['launch_pin']['path'] == str(launch_path(operation)),
         'closed same-owner audit required')
    need(all(value.get(key) is False for key in ('transport_started', 'initialization_started', 'execution_admitted')),
         'audit cannot authorize transport')
    validate_budget(value['budget'], worker=True, finalization_only=phase == 'after')
    return validate_resources(value['resources'], operation=operation, phase=phase,
                              owner_started=started, source_pins=sources)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('audit', 'prepare'))
    parser.add_argument('--phase', choices=('before', 'after'))
    parser.add_argument('--operation', choices=('build',), required=True)
    parser.add_argument('--owner-start', type=float, required=True)
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'fixed Python -B -s -S required')
    need(all(os.environ.get(name) == '1' for name in THREADS), 'one numerical thread required')
    worker = args.command == 'audit'
    need(not worker or args.phase is not None, 'audit phase required')
    budget = Budget(args.owner_start, worker=worker, finalization_only=worker and args.phase == 'after')
    sys.addaudithook(no_process)
    if worker:
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('20s resource worker cap')))
        signal.setitimer(signal.ITIMER_REAL, max(.001, STARTED+20-time.monotonic()))
        return audit_worker(args.operation, args.phase, budget)
    rp, receipt = prepare(budget.check, operation=args.operation, owner_started=budget.started)
    print(json.dumps(dict(status=receipt['status'], report_pin=rp, budget=budget.facts(), transport_started=False)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
