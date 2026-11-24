"""Conserved 213-root PLAN accounting, following a clean 247-source audit.

The six new files are explicitly added to the source closure. No former dynamic
import guard is hidden or patched. All 210 historical roots and reservations
remain charged; the current document grows only in the new 512 KiB envelope.
This module grants no execution authority and never creates artifact directories.
"""
from __future__ import annotations
import gzip
import hashlib
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import tarfile
import threading
import time

import a1b2a3_gate_binding_resources as previous

build, legacy = previous.build, previous.build.legacy
ROOT, DOC = previous.ROOT, previous.DOC
need, exact, pin, read, verify = previous.need, previous.exact, previous.pin, previous.read, previous.verify
integer, digest = previous.integer, previous.digest
MIB = 2**20
C = CONTROL_ROOT = ROOT/'validation/artifacts/a1b2a3-gate-plan-20261101'
OUT = ROOT/'validation/artifacts/a1b2a3-gate-test-20261101'
BACKUP = BACKUP_ROOT = ROOT/'validation/artifacts/a1b2a3-gate-plan-backup-20261101'
PATHS = dict(control=str(C), output=str(OUT), backup=str(BACKUP))
CAPS = dict(fresh_bytes=61*2**27, source_bytes=430*MIB)
REFERENCE_CAPS = dict(previous.CAPS)
CONTROL_BOUND, OUTPUT_BOUND, BACKUP_BOUND = 3*MIB, 128*MIB, 2*MIB
EXTERNAL_SOURCE_BOUND = MIB//2
FINAL_RECEIPT_RESERVE_BYTES = 128*1024
NORMAL_CONTROL_LIMIT_BYTES = CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS = dict(native_seconds=20, host_seconds=300, rss_bytes=512*MIB, threads=1,
    attempts=1, retries=0, output_bytes=OUTPUT_BOUND, log_bytes=32*MIB, control_bytes=CONTROL_BOUND)
NEW_SOURCE_NAMES = tuple('validation/axial_material/'+prefix+name+'.py'
    for name in ('a1b2a3_gate_plan_resources','a1b2a3_gate_plan','a1b2a3_gate_plan_checks')
    for prefix in ('','test_'))
SCHEMA = 'SPOT_GATE_PLAN_RESOURCES_V1'
BASELINE_SCHEMA = 'SPOT_GATE_PLAN_RETAINED_RESOURCE_BASELINE_V1'
BASELINE_STATUS = 'PASS_FROZEN_210_ROOT_BASELINE'
BASELINE = C/'BUILD_RESOURCE_BASELINE.json.gz'
BASELINE_TOOL = C/'BUILD_RESOURCE_BASELINE_TOOL_RETURN.json'
CLEAN_REPORT = C/'INHERITED_210_RESOURCES.json.gz'
CLEAN_TOOL = C/'INHERITED_210_RESOURCES_TOOL_RETURN.json'
CLEAN_STATUS = 'PASS_CLEAN_210_GATE_BINDING_RESOURCES'
BINDING_SHA = '036a9cf2c72454daaa10bc0277ed3d5df8d7328f644c6713c2c23e13034d6955'
SOURCE_SHA = '7457bb65596e1b21029b83b7b4eb3a6d8f40bf4f8fe1d6023774de0b23eb1af9'
FINAL_SHA = 'd747fea428718378c1f14a9489208b50e09ee8c5a458e3233614c3724f02d3ec'
RETENTION_SHA = 'ff100e9ac04997e1b128894712a69790eb787cbd72c0997c86fc1456fe306c43'
DOC_BASE_BYTES = 581024
DOC_BASE_SHA = 'ebabae494faa530bef895e67e6dc7043d00f8fcdc8e131079ec132f542143d78'
FIELDS = build.proposal.FIELDS


def strict_terminal(tool, report_pin, status):
    return build.strict_terminal(tool, report_pin, status)


def restore_document(delta, check=lambda: None):
    """Reconstruct the last frozen document from its original archive and delta."""
    archive_pin = delta['base_archive_pin']; verify(archive_pin, check)
    data = None
    with tarfile.open(archive_pin['path'], mode='r|xz') as archive:
        total = 0
        for member in archive:
            check(); total += member.size
            need(total < 128*MIB, 'bounded document base archive')
            if member.name != delta['base_archive_member']: continue
            need(data is None and member.isfile() and member.size < MIB,
                 'unique ordinary bounded historical document')
            data = archive.extractfile(member).read(MIB)
    old = delta['old_document_pin']
    need(data is not None and len(data) == old['size_bytes'] and
         hashlib.sha256(data).hexdigest() == old['sha256'], 'original base document bytes')
    text = data.decode('utf-8')
    need(delta['algorithm'] == 'UTF8 replace old_paragraph exactly once; strip terminal LF only; append LF and append_text; encode UTF8'
         and text.count(delta['old_paragraph']) == 1, 'exact retained document delta')
    restored = (text.replace(delta['old_paragraph'], delta['new_paragraph'], 1).rstrip('\n')+
                '\n'+delta['append_text']).encode('utf-8')
    target = delta['new_document_pin']
    need(len(restored) == target['size_bytes'] == DOC_BASE_BYTES and
         hashlib.sha256(restored).hexdigest() == target['sha256'] == DOC_BASE_SHA,
         'complete reconstructed document bytes')
    verify(archive_pin, check)
    return target


def frozen_basis(check=lambda: None):
    binding, bp = read(previous.C/'HOST_BINDING.json.gz', check)
    final, fp = read(previous.C/'HOST_BINDING_NEXT_PLAN_FINAL_READONLY.json.gz', check)
    retained, rp = read(previous.BACKUP/'NEXT_PLAN_PROPOSAL_RETENTION.json.gz', check)
    need([p['sha256'] for p in (bp,fp,rp)] == [BINDING_SHA,FINAL_SHA,RETENTION_SHA],
         'fixed admitted Host, proposal closeout and retained document')
    need(binding['status'] == 'PASS_CURRENT_GATE_HOST_BINDING_NO_TRANSPORT' and
         binding['execution_admitted'] is False and binding['transport_authorized'] is False,
         'existing read-only Host binding only')
    sources = binding['source_pins']
    need(len(sources) == 247 and digest(sources) == SOURCE_SHA and
         binding['implementation_source_closure_sha256'] == SOURCE_SHA,
         'exact frozen 247 sources')
    for name, row in sources.items():
        need(name == row['path'], 'frozen source path'); verify(row, check)
    need(final['status'] == 'PASS_NEXT_PLAN_DESIGN_RESOURCE_AND_DOCUMENT_READONLY' and
         exact(final['binding_pin'], bp) and retained['all_original_bytes_verified'] is True and
         exact(retained['closeout_pin'], fp), 'original restored read-only proposal')
    reconstruction = final['document_reconstruction']
    need(exact(reconstruction, retained['document_reconstruction']) and
         reconstruction['all_original_bytes_verified'] is True, 'document restoration chain')
    delta, dp = read(final['document_delta_pin']['path'], check)
    need(exact(dp, final['document_delta_pin']) and
         exact(restore_document(delta, check), final['current_document_pin']), 'fixed document revision')
    verify(retained['archive_pin'], check)
    anchors = dict(binding_pin=bp, closeout_pin=fp, retention_pin=rp, archive_pin=retained['archive_pin'],
                   document_delta_pin=dp, document_base_archive_pin=delta['base_archive_pin'])
    return dict(source_pins=sources, binding=binding, document_pin=final['current_document_pin']), anchors


def validate_sources(sources, inherited):
    added = {str(ROOT/n) for n in NEW_SOURCE_NAMES}
    need(len(inherited) == 247 and digest(inherited) == SOURCE_SHA and len(added) == 6 and
         not added.intersection(inherited) and type(sources) is dict and len(sources) == 253 and
         set(sources) == set(inherited)|added and all(exact(sources[n],p) for n,p in inherited.items()) and
         all(n == p.get('path') for n,p in sources.items()), 'exact frozen247 plus new6 union')
    size = sum(integer(sources[n]['size_bytes']) for n in added)
    need(size < EXTERNAL_SOURCE_BOUND and all(Path(n).suffix == '.py' for n in added),
         'six Python files inside complete external envelope')
    return size


def dynamic_sources(sources, modules=None):
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name = getattr(module, '__file__', None)
        if name:
            path = Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in sources, 'undeclared project import: '+str(path))


def current_sources(check=lambda: None):
    basis, anchors = frozen_basis(check); sources = dict(basis['source_pins'])
    for name in NEW_SOURCE_NAMES: sources[str(ROOT/name)] = pin(ROOT/name, check)
    validate_sources(sources, basis['source_pins']); dynamic_sources(sources)
    return sources, anchors


def roots(inherited):
    need(type(inherited) is list and len(inherited) == len(set(inherited)) == 210,
         'complete 210 inherited roots')
    result = [*inherited, *(PATHS[k] for k in ('control','output','backup'))]
    need(len(set(result)) == 213, 'three distinct new roots')
    parts = []
    for name in result:
        path = Path(name)
        need(type(name) is str and path.is_absolute() and str(path) == name and
             '..' not in path.parts and not name.startswith('//'), 'canonical charged root')
        parts.append(path.parts)
    parts.sort()
    need(all(b[:len(a)] != a for a,b in zip(parts,parts[1:])), 'overlapping charged roots')
    return result


def inventory(path, bound, check=lambda: None, *, require_absent=False):
    path = build.historical.old.previous.safe(path)
    if require_absent: need(not os.path.lexists(path), 'new output must remain absent')
    if not os.path.lexists(path): return {}
    need(path.is_dir(), 'ordinary new scope directory')
    rows, size = {}, 0
    for child in sorted(path.rglob('*')):
        check(); info = child.lstat()
        need(not stat.S_ISLNK(info.st_mode), 'new scope link refused')
        if stat.S_ISDIR(info.st_mode): continue
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'ordinary single-link scope file')
        row = pin(child, check); rows[str(child)] = row; size += row['size_bytes']
        need(size < bound, 'new scope envelope reached')
    return rows


def retained_snapshot(clean_report, check=lambda: None):
    """The old205 aliases follow frozen rules; five completed build roles are flat-accounted."""
    old = build.scan_retained_roots(clean_report['historical_root_paths'], check)
    need(digest(old) == clean_report['historical_root_snapshot_sha256'], 'original205 boundary changed')
    identity = build.historical.old.previous.identity._identity
    role_rows = {}
    for role, name in build.RESOURCE_PATHS.items():
        root = build.historical.old.previous.safe(name)
        need(root.is_dir(), 'completed build role remains present')
        h, count, size = hashlib.sha256(), 0, 0
        for child in [root, *sorted(root.rglob('*'))]:
            check(); info = child.lstat()
            need(not stat.S_ISLNK(info.st_mode), 'completed role symlink refused')
            if stat.S_ISREG(info.st_mode):
                need(info.st_nlink == 1, 'completed role hardlink refused'); count += 1; size += info.st_size
            else: need(stat.S_ISDIR(info.st_mode), 'completed role special file refused')
            h.update(build.raw_json([str(child.relative_to(root)), *identity(info)])); h.update(b'\n')
            need(identity(child.lstat()) == identity(info), 'retained role scan raced a write')
        role_rows[role] = dict(path=name, files=count, bytes=size, metadata_sha256=h.hexdigest())
    usage = build.scan_roles(check)
    need(exact(usage, clean_report['role_usage']), 'all completed role bytes remain unchanged')
    return dict(old205=old, build5=role_rows, build_role_usage=usage)


def validate_clean_audit(report, report_pin, tool, basis):
    # This saved-state validator has no dynamic import gate. Never call the old collector here.
    previous.validate_resources(report, source_pins=basis['source_pins'])
    end = strict_terminal(tool, report_pin, CLEAN_STATUS)
    bp = report['clean_binding_pin']; observed = report['clean_binding_check']
    need(bp['sha256'] == BINDING_SHA and exact(end.get('binding_pin'),bp) and
         exact(end.get('check'),observed) and observed.get('status') == 'PASS_GATE_HOST_BINDING_RECHECK' and
         type(end.get('source_count')) is int and end['source_count'] == 247 and
         type(end.get('root_count')) is int and end['root_count'] == 210 and
         observed.get('source_files') == 247 and observed.get('compiled_source_files') == 243 and
         all(observed.get(k) is False for k in ('transport_started','execution_admitted','new_plan_created')),
         'actual clean247 Host and complete210 audit')
    build.validate_budget(end['budget']); build.validate_budget(report['budget'])
    legacy.terminal_covers_report(report['budget'], end['budget'])
    roots(report['root_paths'])
    need(exact(report['current_document_pin'], basis['document_pin']), 'clean audit document baseline')
    return end


def document_accounting(check=lambda: None):
    current = pin(DOC, check)
    need(current['size_bytes'] >= DOC_BASE_BYTES, 'old complete document allocation cannot shrink')
    return dict(baseline_size_bytes=DOC_BASE_BYTES, baseline_sha256=DOC_BASE_SHA,
                current_pin=current, growth_bytes=current['size_bytes']-DOC_BASE_BYTES,
                charged_in_external_implementation_envelope=True,
                old_revision_retained_in_pinned_archive=True)


def usage_now(check=lambda: None):
    rows = {role:inventory(Path(PATHS[role]), bound, check, require_absent=role == 'output')
            for role,bound in (('control',CONTROL_BOUND),('backup',BACKUP_BOUND),('output',OUTPUT_BOUND))}
    usage = {role+'_bytes':sum(p['size_bytes'] for p in files.values()) for role,files in rows.items()}
    return rows, usage


def validate_usage(usage):
    need(type(usage) is dict and set(usage) == {'control_bytes','backup_bytes','output_bytes'}, 'three role usage fields')
    for n,v in usage.items(): integer(v,n)
    need(usage['control_bytes'] < CONTROL_BOUND and usage['backup_bytes'] < BACKUP_BOUND and
         usage['output_bytes'] == 0, 'bounded readonly roots and absent output')
    return usage


def draft_pool_check(additional_bytes=0, check=lambda: None, *, unlinked_bytes=None):
    """Current scope already has exact authorization; retain the entire output reservation."""
    integer(additional_bytes)
    _, usage = usage_now(check); validate_usage(usage)
    implementation = sum(pin(ROOT/n, check)['size_bytes'] for n in NEW_SOURCE_NAMES)
    document = document_accounting(check); implementation += document['growth_bytes']
    if unlinked_bytes is None:
        unlinked_bytes = build.execution.owned_open_unlinked([os.getpid()],check)['bytes']
    need(implementation+integer(unlinked_bytes) < EXTERNAL_SOURCE_BOUND, 'complete external source/DOC/FD envelope')
    need(usage['control_bytes']+additional_bytes < NORMAL_CONTROL_LIMIT_BYTES,
         'control publication leaves complete final reserve')
    return dict(current_bytes=sum(usage.values())+implementation+unlinked_bytes,
        prospective_bytes=additional_bytes, control_bytes=usage['control_bytes'], backup_bytes=usage['backup_bytes'],
        implementation_bytes=implementation, document_growth_bytes=document['growth_bytes'],
        open_unlinked_bytes=unlinked_bytes, future_output_reserve_bytes=OUTPUT_BOUND,
        full_pool_bytes=CONTROL_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND,
        all_existing_reserves_retained=True, old_reservations_reused=False)


def publish(path, value, check=lambda: None):
    path = Path(path)
    if not path.is_absolute(): path = C/path
    need(path.parent == C and C.is_dir() and not C.is_symlink() and not os.path.lexists(path),
         'exclusive flat publication in existing new control root')
    data = build.raw_json(value)
    if path.suffix == '.gz': data = gzip.compress(data,mtime=0)
    draft_pool_check(len(data),check)
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    check(); draft_pool_check(0,check)
    return pin(path,check)


def capture_baseline(clean_report, clean_report_pin, clean_tool, clean_tool_pin,
                     check=lambda: None, *, owner_started):
    build.owner_clock(owner_started)
    basis, anchors = frozen_basis(check); validate_clean_audit(clean_report,clean_report_pin,clean_tool,basis)
    need(clean_report_pin['path'] == str(CLEAN_REPORT) and clean_tool_pin['path'] == str(CLEAN_TOOL),
         'fixed actual clean report and terminal paths')
    verify(clean_report_pin,check); verify(clean_tool_pin,check)
    need(exact(read(CLEAN_REPORT,check)[0],clean_report) and exact(read(CLEAN_TOOL,check)[0],clean_tool),
         'actual retained clean report/tool bytes')
    sources,_ = current_sources(check); snapshot = retained_snapshot(clean_report,check)
    value = dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS, clean_report=clean_report,
        clean_report_sha256=digest(clean_report),clean_report_pin=clean_report_pin,clean_tool_pin=clean_tool_pin,
        source_pins=basis['source_pins'],root_paths=clean_report['root_paths'],anchors=anchors,snapshot=snapshot,
        capture_source_pins={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},
        environment=build.environment(),owner_started=owner_started,transport_started=False,
        budget=build.Budget(owner_started).facts())
    validate_baseline(value,check)
    need(exact(snapshot,retained_snapshot(clean_report,check)), '210-root capture boundary changed')
    return publish(BASELINE,value,check),value


def validate_baseline(value, check=lambda: None):
    need(value.get('schema') == BASELINE_SCHEMA and value.get('status') == BASELINE_STATUS and
         value.get('transport_started') is False, 'fixed complete readonly210 baseline')
    basis, anchors = frozen_basis(check)
    need(exact(value['anchors'],anchors) and exact(value['source_pins'],basis['source_pins']) and
         exact(value['root_paths'],value['clean_report']['root_paths']) and
         value['clean_report_sha256'] == digest(value['clean_report']), 'baseline source/roots/clean audit identity')
    clean,cp = read(CLEAN_REPORT,check); tool,tp = read(CLEAN_TOOL,check)
    need(exact(cp,value['clean_report_pin']) and exact(tp,value['clean_tool_pin']) and
         exact(clean,value['clean_report']), 'actual complete clean audit remains retained')
    validate_clean_audit(clean,cp,tool,basis)
    snapshot = value['snapshot']
    need(digest(snapshot['old205']) == clean['historical_root_snapshot_sha256'] and
         set(snapshot['old205']) == set(clean['historical_root_paths']) and
         set(snapshot['build5']) == set(build.RESOURCE_PATHS) and
         exact(snapshot['build_role_usage'],clean['role_usage']), 'complete captured210 snapshot')
    captured = value['capture_source_pins']
    need(set(captured) == {str(ROOT/n) for n in NEW_SOURCE_NAMES}, 'six captured implementation files')
    for name,row in captured.items(): need(name == row['path'],'captured path'); verify(row,check)
    need(exact(value['environment'],build.environment()), 'baseline execution Host changed')
    build.validate_budget(value['budget'])
    return value


def load_baseline(check=lambda: None):
    value,bp = read(BASELINE,check); validate_baseline(value,check)
    tool,tp = read(BASELINE_TOOL,check)
    end = strict_terminal(tool,bp,BASELINE_STATUS)
    need(type(end.get('owner_started')) in (int,float) and end['owner_started'] == value['owner_started'],
         'actual baseline owner clock')
    build.validate_budget(end['budget']); legacy.terminal_covers_report(value['budget'],end['budget'])
    return value,bp,tp


def forecast(base, usage, implementation_bytes, *, proposed_caps=None, include_future_output=True):
    """Both preparation and eventual execution retain the complete 128 MiB output."""
    caps = dict(CAPS if proposed_caps is None else proposed_caps)
    need(exact(caps,CAPS) and type(include_future_output) is bool, 'exact approved current PLAN scope')
    validate_usage(usage); roots(base['root_paths']); integer(implementation_bytes)
    need(implementation_bytes+integer(base['current_open_unlinked_bytes']) < EXTERNAL_SOURCE_BOUND,
         'source/document/FD complete envelope')
    need(base['all_existing_reserves_retained'] is True and base['old_output_reserves_reused'] is False,
         'old complete reservations retained')
    values = {k:integer(base['values'][k],k) for k in FIELDS}
    physical = CONTROL_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND+OUTPUT_BOUND
    source = CONTROL_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND
    sr = caps['source_bytes']-REFERENCE_CAPS['source_bytes']
    fr = caps['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
    actual = usage['control_bytes']+usage['backup_bytes']+implementation_bytes
    values[FIELDS[0]] += physical+sr; values[FIELDS[1]] += source
    values[FIELDS[2]] += physical+sr+fr
    need(values[FIELDS[3]] >= physical+sr+fr-actual, 'available free reserve exhausted')
    values[FIELDS[3]] -= physical+sr+fr-actual
    gates = build.proposal.previous.gates(values,caps)
    gates.update(output=usage['output_bytes'] == 0, control=usage['control_bytes'] < CONTROL_BOUND,
                 backup=usage['backup_bytes'] < BACKUP_BOUND)
    return dict(values=values,gates=gates,blocks=sorted(k for k,v in gates.items() if not v),root_count=213,
        stage='complete-future-execution' if include_future_output else 'readonly-preparation-complete-reserves',
        proposed_caps=caps,gate_caps=caps,role_physical_reserve_bytes=physical,role_source_reserve_bytes=source,
        additional_source_disk_reserve_bytes=sr,additional_fresh_cap_history_free_reserve_bytes=fr,
        implementation_actual_bytes=implementation_bytes,implementation_full_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        directory_actual_bytes=usage['control_bytes']+usage['backup_bytes'],future_output_reserve_bytes=OUTPUT_BOUND,
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False,
        proposed_caps_authorized=False,execution_admitted=False,transport_authorized=False)


def retained_ledger(sources, check=lambda: None):
    value,bp,tp = load_baseline(check); validate_sources(sources,value['source_pins'])
    need(all(exact(sources[n],p) for n,p in value['capture_source_pins'].items()), 'captured new6 source identity')
    snapshot = retained_snapshot(value['clean_report'],check)
    need(exact(snapshot,value['snapshot']), 'any retained210 metadata mutation refused')
    free = shutil.disk_usage(ROOT).free
    fd = build.execution.owned_open_unlinked([os.getpid()],check)
    need(type(fd) is dict and type(fd.get('bytes')) is int, 'actual complete own FD observation')
    clean = value['clean_report']; values = {k:clean['forecast'][k] for k in FIELDS}
    values[FIELDS[0]] += fd['bytes']-clean['current_open_unlinked_bytes']
    values[FIELDS[3]] += free-clean['current_free_bytes']
    return dict(root_paths=value['root_paths'],source_pins=sources,values=values,root_snapshot=snapshot,
        baseline_pin=bp,baseline_tool_pin=tp,baseline_forecast={k:clean['forecast'][k] for k in FIELDS},
        baseline_free_bytes=clean['current_free_bytes'],baseline_open_unlinked_bytes=clean['current_open_unlinked_bytes'],
        current_free_bytes=free,current_open_unlinked_bytes=fd['bytes'],fd_observation=fd,
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False)


def validate_report(report, *, source_pins=None):
    need(report.get('schema') == SCHEMA and report.get('status') == 'MEASURED_GATE_PLAN_RESOURCES_READONLY' and
         exact(report['paths'],PATHS) and exact(report['limits'],LIMITS) and
         exact(report['reference_caps'],REFERENCE_CAPS) and exact(report['proposed_caps'],CAPS), 'current complete resource scope')
    basis,anchors = frozen_basis(); sources = report['source_pins']
    count = validate_sources(sources,basis['source_pins'])
    need(exact(report['anchors'],anchors) and exact(report['inherited_source_pins'],basis['source_pins']) and
         report['source_closure_sha256'] == digest(sources) and
         (source_pins is None or exact(sources,source_pins)), 'exact declared253 sources')
    baseline,bp,tp = load_baseline(); base = report['retained_resources']; clean = baseline['clean_report']
    need(exact(base['baseline_pin'],bp) and exact(base['baseline_tool_pin'],tp) and
         exact(base['root_snapshot'],baseline['snapshot']) and exact(base['root_paths'],baseline['root_paths']) and
         exact(base['source_pins'],sources) and all(exact(sources[n],p) for n,p in baseline['capture_source_pins'].items()),
         'saved full210 boundary and six captured sources')
    values = {k:clean['forecast'][k] for k in FIELDS}
    values[FIELDS[0]] += integer(base['current_open_unlinked_bytes'])-clean['current_open_unlinked_bytes']
    values[FIELDS[3]] += integer(base['current_free_bytes'])-clean['current_free_bytes']
    need(exact(values,base['values']) and base['fd_observation']['bytes'] == base['current_open_unlinked_bytes'] and
         exact(report['root_paths'],roots(base['root_paths'])) and exact(report['inherited_root_paths'],base['root_paths']),
         'current free/FD and complete roots')
    usage = {}
    for role in ('control','backup','output'):
        rows = report[role+'_inventory']
        need(all(n == p['path'] and Path(n).is_relative_to(PATHS[role]) for n,p in rows.items()), 'new role inventory')
        usage[role+'_bytes'] = sum(integer(p['size_bytes']) for p in rows.values())
    need(exact(usage,report['usage']) and report['output_inventory'] == {}, 'new usage and absent output')
    document = document_accounting()
    need(exact(document,report['document_accounting']), 'current document growth')
    count += document['growth_bytes']
    for name, future in (('prepared_forecast',False),('execution_forecast',True)):
        expected = forecast(base,usage,count,include_future_output=future)
        need(exact(report[name],expected) and all(expected['gates'].values()), 'complete current forecast')
    need(all(report.get(k) is True for k in ('all_existing_reserves_retained','dynamic_source_inventory_not_hidden','read_only')) and
         all(report.get(k) is False for k in ('proposed_caps_authorized','execution_admitted','transport_authorized',
             'transport_started','initialization_started')) and type(report.get('native_children_started')) is int and
         report['native_children_started'] == 0, 'resource audit grants no execution')
    build.validate_budget(report['budget'])
    return report


def collect(check=lambda: None, *, owner_started, proposed_caps=None):
    build.owner_clock(owner_started); check()
    need(proposed_caps is None or exact(proposed_caps,CAPS), 'exact current PLAN caps')
    sources,anchors = current_sources(check); base = retained_ledger(sources,check)
    rows,usage = usage_now(check); document = document_accounting(check)
    count = sum(sources[str(ROOT/n)]['size_bytes'] for n in NEW_SOURCE_NAMES)+document['growth_bytes']
    prepared = forecast(base,usage,count,include_future_output=False)
    complete = forecast(base,usage,count,include_future_output=True)
    draft_pool_check(0,check,unlinked_bytes=base['current_open_unlinked_bytes'])
    for row in sources.values(): verify(row,check)
    baseline,_,_ = load_baseline(check)
    need(exact(base['root_snapshot'],retained_snapshot(baseline['clean_report'],check)) and
         exact((rows,usage),usage_now(check)) and exact(document,document_accounting(check)), 'complete audit boundary changed')
    dynamic_sources(sources); check(); build.owner_clock(owner_started)
    need(threading.active_count() == 1, 'single readonly thread')
    factor = 1 if sys.platform == 'darwin' else 1024
    budget = dict(elapsed_seconds=time.monotonic()-owner_started,
        peak_rss_bytes=factor*(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
        wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=False)
    report = dict(schema=SCHEMA,status='MEASURED_GATE_PLAN_RESOURCES_READONLY',paths=PATHS,limits=LIMITS,
        reference_caps=REFERENCE_CAPS,proposed_caps=CAPS,proposed_caps_authorized=False,source_pins=sources,
        inherited_source_pins=baseline['source_pins'],source_closure_sha256=digest(sources),anchors=anchors,
        root_paths=roots(base['root_paths']),inherited_root_paths=base['root_paths'],retained_resources=base,
        control_inventory=rows['control'],backup_inventory=rows['backup'],output_inventory=rows['output'],usage=usage,
        document_accounting=document,prepared_forecast=prepared,execution_forecast=complete,
        all_existing_reserves_retained=True,dynamic_source_inventory_not_hidden=True,read_only=True,
        owner_started=owner_started,native_children_started=0,initialization_started=False,transport_started=False,
        execution_admitted=False,transport_authorized=False,budget=budget)
    return validate_report(report,source_pins=sources)
