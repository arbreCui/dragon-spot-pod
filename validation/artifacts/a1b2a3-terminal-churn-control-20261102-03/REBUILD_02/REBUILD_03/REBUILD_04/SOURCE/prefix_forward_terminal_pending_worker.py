#!/usr/bin/env python3
"""Childless terminal80 worker with audited authority and current identity checks."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
OBSERVER_FOLDER = ROOT/'validation/artifacts/a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/SOURCE/PENDING_CANDIDATE'
sys.path[:0] = [str(HERE), str(ROOT/'runtime/a1b2a3'), str(ROOT/'validation/axial_material'), str(OBSERVER_FOLDER)]
import prefix_forward_active_worker as shared
import process_pending_observer as observer
import prefix_forward_terminal_recipe as recipe

source = recipe
SOURCE_COUNT = 390
FINAL_RECEIPT_RESERVE = 256*1024
historical, old, io = shared.historical, shared.old, shared.io
need, pin, exact = old.need, old.pin, old.exact
REQUEST_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_PENDING_BUILD_WORKER_REQUEST_V1'
BUNDLE_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_PENDING_BUILD_JOB_BUNDLE_V1'
STATE_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_PENDING_BUILD_WORKER_STATE_V1'
LAUNCH_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_PENDING_BUILD_LAUNCH_V1'
STATUS = shared.STATUS
CANDIDATE_SCHEMA = 'SPOT_A1B2A3_PREFIX_FORWARD_TERMINAL_PENDING_COMPILED_CANDIDATE_V1'
CANDIDATE_STATUS = shared.CANDIDATE_STATUS
ACCOUNTING_CONTROL = ROOT/'validation/artifacts/a1b2a3-terminal-churn-control-20261102-03'
C = ACCOUNTING_CONTROL/'REBUILD_02/REBUILD_03/REBUILD_04'
PATHS = dict(export='/private/tmp/a1b2a3-terminal-libproc-export-20261102-02',
    build='/private/tmp/a1b2a3-terminal-churn-build-20261102-03/REBUILD_02/REBUILD_03/REBUILD_04',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-terminal-runtime-20261102-01'), control=str(C))
REQUEST_FIELDS = set(shared.REQUEST_FIELDS)
STATE_FIELDS = set(shared.STATE_FIELDS)
STAGES, RUNTIME_ORDER = shared.STAGES, shared.RUNTIME_ORDER
RUNTIME_NAMES, LIBRARIES = shared.RUNTIME_NAMES, shared.LIBRARIES
GC_POLICY = dict(shared.GC_POLICY)
QUALIFICATION = dict(recipe.QUALIFICATION, compilation_executed=True,
                     real_inner_gate_witness_compiled=True, terminal_snapshot_compiled=True)
verify_source = shared.verify_source
verify_loaded_sources = shared.verify_loaded_sources
lineage = shared.lineage

OBSERVER_POLICY = dict(observer.POLICY)

OBSERVER_PIN_KEYS = ('observer_source_pin', 'observer_qualification_pin',
                     'observer_qualification_tool_pin')
OBSERVER_SOURCE = OBSERVER_FOLDER/'process_pending_observer.py'
LAUNCH_ADDITIONAL_FIELDS = ('accounting_paths','failure_boundary_pin','readonly_export_pin',
    'source_envelopes','execution_envelopes')
ATTESTATION_SCHEMA = 'SPOT_TERMINAL_PENDING_EXECUTION_ATTESTATION_V1'
ATTESTATION_STATUS = 'PASS_SAME_OWNER_FULL_PREBUILD_AUDIT'
ATTESTATION_PATH = C/'EXECUTION_ATTESTATION.json.gz'
ACCOUNTING_PATHS = dict(PATHS,build='/private/tmp/a1b2a3-terminal-churn-build-20261102-03',control=str(ACCOUNTING_CONTROL),
    backup=str(ROOT/'validation/artifacts/a1b2a3-terminal-churn-backup-20261102-03'))
MUTABLE_RELATIVE = 'REBUILD_02/REBUILD_03/REBUILD_04'
ATTESTATION_FIELDS = set('schema status owner_pid owner_started created_monotonic preparation_pin launch_pin '
    'source_count source_closure_sha256 source_manifest_sha256 tool_pins_sha256 tool_aliases_sha256 '
    'environment before_audit_row full_historical_audit_verified transport_started execution_admitted'.split())


def digest(value):
    return hashlib.sha256(old.encode(value)).hexdigest()


def validate_preparation_shape(receipt):
    # Pure scope code only: no recursive historical collectors.
    import prefix_forward_terminal_pending_supervisor as owner_entry
    common=set('scope control paths accounting_paths limits resource_paths new_resource_paths resource_envelopes '
        'source_resource_envelopes resource_caps environment observer_policy readonly_export transport_authorized '
        'initialization_authorized execution_admitted'.split())
    qualifications=set('qualification_manifest_pin qualification_pins implementation_backup monitor_qualification '
        'inherited_qualification new_implementation_backup candidate_test_qualification exit_boundary_qualification'.split())
    fields={'schema','status','operation',*common,'envelopes','source_envelopes','execution_envelopes',
        'execution_outside_usage','source_pins','source_closure_sha256','source_manifest_sha256','tool_pins',
        'tool_aliases','resource_report_pin','authorization_pin','retained_baseline_pin','failure_boundary_pin',
        'readonly_export_pin','owner_started','measured','read_only_host_binding_pending',*qualifications,*OBSERVER_PIN_KEYS,
        'gc_qualification_pin','copy_qualification_pin','installed_libraries_pin','historical_references',
        'historical_qualifications_reused','no_new_cross_path_object_equivalence_claim'}
    need(type(receipt) is dict and set(receipt)==fields,'exact fully audited preparation shape')
    owner_entry.validate_scope(receipt)
    need(receipt['scope']==str(C) and receipt['control']=='first-forward-prefix-active-terminal80' and
         receipt['readonly_export'] is True and receipt['read_only_host_binding_pending'] is True and
         exact(receipt['resource_paths'],ACCOUNTING_PATHS) and
         exact(receipt['new_resource_paths'],{}) and
         exact(receipt['resource_envelopes'],owner_entry.MONITOR_ENVELOPES) and
         exact(receipt['source_resource_envelopes'],owner_entry.MONITOR_SOURCE_ENVELOPES),
         'full parent reserves and declared isolated write children')
    for key,name in (('retained_baseline_pin','RETAINED_BASELINE.json.gz'),
                     ('authorization_pin','RESOURCE_AUTHORIZATION.json.gz'),
                     ('resource_report_pin','RESOURCES_BUILD.json.gz')):
        need(receipt[key]['path']==str(C/name),'fixed prebuild evidence '+key)
    return receipt


def validate_execution_attestation(value,request,receipt,launch,audit,*,parent_pid,now):
    need(type(value) is dict and set(value)==ATTESTATION_FIELDS and
         value['schema']==ATTESTATION_SCHEMA and value['status']==ATTESTATION_STATUS,
         'exact current execution attestation')
    start=request['owner_start'];created=value['created_monotonic']
    need(type(parent_pid) is int and parent_pid>0 and value['owner_pid']==launch['owner_pid']==parent_pid and
         value['owner_started']==launch['owner_started']==start and
         all(type(x) in (int,float) and math.isfinite(x) for x in (start,created,now)) and
         start<=created<=now<start+300,'same living parent and original owner clock')
    need(exact(value['preparation_pin'],request['preparation_pin']) and
         exact(value['launch_pin'],request['build_claim_pin']) and value['source_count']==SOURCE_COUNT and
         value['source_closure_sha256']==receipt['source_closure_sha256']==digest(receipt['source_pins']) and
         value['source_manifest_sha256']==receipt['source_manifest_sha256'] and
         value['tool_pins_sha256']==digest(receipt['tool_pins']) and
         value['tool_aliases_sha256']==digest(receipt['tool_aliases']) and
         exact(value['environment'],receipt['environment']) and value['full_historical_audit_verified'] is True and
         value['transport_started'] is False and value['execution_admitted'] is False,
         'unchanged exact preparation, source, tool and no-transport authority')
    row=value['before_audit_row'];pid=row.get('pid')
    need(type(pid) is int and pid>0 and pid!=parent_pid and row.get('owner_pid')==parent_pid and
         row.get('owner_started')==start and row.get('label')=='resource-before' and
         row.get('role')=='resource-audit' and row.get('stage')=='before' and
         type(row.get('launch_attempts')) is int and row['launch_attempts']==1 and
         type(row.get('raw_status')) is int and type(row.get('returncode')) is int and
         row['raw_status']==row['returncode']==0 and row.get('exit_status_observed') is True and
         row.get('error') is None and row.get('timed_out') is False and not row.get('cleanup_error') and
         not row.get('cleanup_helper_error'),'one successfully completed full audit child')
    a,b=row.get('start_monotonic'),row.get('end_monotonic')
    need(all(type(x) in (int,float) and math.isfinite(x) for x in (a,b,row.get('seconds'))) and
         start<=a<=b<=created and row['seconds']==b-a and row['seconds']<=20 and
         0<row['timeout_seconds']<=20,'full audit and raw cleanup within original child limit')
    cleanup=row['cleanup'];native=cleanup.get('native',{})
    need(cleanup.get('cleanup_complete') is True and cleanup.get('exit_status_observed') is True and
         cleanup.get('deadline_exceeded') is False and cleanup.get('issues')==[] and
         cleanup.get('events_dropped')==0 and native.get('pid')==pid and native.get('owner_pid')==parent_pid and
         native.get('state')=='REAPED' and native.get('reaped') is True and
         native.get('ownership_valid') is False and native.get('exit_status_observed') is True and
         type(native.get('raw_status')) is int and type(native.get('returncode')) is int and
         native['raw_status']==native['returncode']==0 and native.get('events_dropped')==0 and
         cleanup.get('group_observations',{}).get('native')=={'state':'ABSENT','members':[]},
         'independently reaped successful child and empty original process group')
    need(a<=cleanup['started_monotonic']<=cleanup['started_monotonic']+cleanup['elapsed_seconds']<=b and
         any(e.get('operation')=='waitpid' and e.get('result')=='REAPED' and e.get('pid')==pid and
             type(e.get('raw_status')) is int and e['raw_status']==0 and e.get('returncode')==0
             for e in native.get('events',[])),'original raw wait evidence retained')
    expected=[receipt['tool_aliases']['python'],'-B','-s','-S',str(HERE/'a1b2a3_terminal_pending_preparation.py'),
              'audit','--phase','before','--operation','build','--owner-start',repr(start)]
    need(row['argv']==row['original_recipe_argv']==expected and row['cwd']==str(C) and
         row['report_pin']['path']==str(C/'RESOURCE_AUDIT_BUILD_BEFORE.json.gz') and
         row['plan_pin']['path']==row['request_pin']['path']==str(C/'RESOURCE_BUILD_BEFORE_JOB.json.gz') and
         row['log']['path']==str(C/'worker-logs/resource-before.log'),'fixed audit command and evidence roles')
    need(audit.get('schema')=='SPOT_PREFIX_FORWARD_TERMINAL_PENDING_PREPARATION_RESOURCE_WORKER_V1' and
         audit.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and audit.get('phase')=='before' and
         audit.get('operation')=='build' and audit.get('owner_started')==start and
         audit.get('owner_pid')==parent_pid and exact(audit.get('launch_pin'),request['build_claim_pin']) and
         all(audit.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
         'actual same-owner complete prebuild resource audit')
    r=audit['resources']
    need(r['source_count']==SOURCE_COUNT and exact(r['source_pins'],receipt['source_pins']) and
         r['source_closure_sha256']==receipt['source_closure_sha256'] and r['owner_started']==start and
         exact(r['accounting_paths'],ACCOUNTING_PATHS) and exact(r['execution_paths'],PATHS) and
         r['phase']=='before' and r['operation']=='build' and
         set(r['forecast']['gates'])=={'fresh','source','history','free','output','control','log'} and
         all(x is True for x in r['forecast']['gates'].values()),
         'completed full audit covers every current source and original parent reserve')
    return value


def verify_outside_snapshot(snapshot,check):
    need(type(snapshot) is dict and set(snapshot)=={'retained_roots','outside_binary_pins','new_scope','execution_outside_usage'}
         and exact(snapshot['new_scope'],PATHS),'explicit isolated outside snapshot')
    retained=snapshot['retained_roots'];need(set(retained)=={'build','control','backup'},'three parent boundaries')
    def failed_walk(error):raise error
    for role,expected in retained.items():
        root=Path(ACCOUNTING_PATHS[role]);check()
        need(set(expected)=={'root','files','directories','children','mutable_children','append_only'} and
             expected['root']==str(root) and expected['mutable_children']==[MUTABLE_RELATIVE] and
             expected['append_only'] is False,'only this declared child may grow')
        files={};directories={};children=None
        for folder,dirs,names in os.walk(root,followlinks=False,onerror=failed_walk):
            check();folder=Path(folder);info=folder.lstat();rel=str(folder.relative_to(root))
            need(stat.S_ISDIR(info.st_mode) and not folder.is_symlink(),'ordinary outside directory')
            directories[rel]=([info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid]
                              if rel in ('.','REBUILD_02','REBUILD_02/REBUILD_03') else list(historical.identity(info)))
            if folder==root:children=sorted(set(dirs)|set(names))
            for name in tuple(dirs):
                path=folder/name;need(not path.is_symlink(),'no redirected outside directory')
                if str(path.relative_to(root))==MUTABLE_RELATIVE:dirs.remove(name)
            for name in names:
                need(str((folder/name).relative_to(root))!=MUTABLE_RELATIVE,'declared child remains a directory')
                path=folder/name;key=str(path.relative_to(root))
                need(key in expected['files'] and expected['files'][key]['path']==str(path),
                     'no new or redirected undeclared outside file')
                verify_source(expected['files'][key],check);files[key]=expected['files'][key]
        need(exact(files,expected['files']) and exact(directories,expected['directories']) and
             children==expected['children'],'all frozen outside identities and members retained')
    return snapshot


def verify_execution_attestation(request,receipt,launch,check):
    for key in ('preparation_pin','build_claim_pin'):verify_source(request[key],check)
    expected=historical.installed_pin(ATTESTATION_PATH,check,single_link=True)
    value=old.read_pin(expected);row=value['before_audit_row'];audit=old.read_pin(row['report_pin'])
    for key in ('report_pin','plan_pin'):verify_source(row[key],check)
    validate_execution_attestation(value,request,receipt,launch,audit,parent_pid=os.getppid(),now=time.monotonic())
    job=old.read_pin(row['plan_pin']);need(exact(row['plan_pin'],row['request_pin']) and
        job==dict(label='resource-before',argv=row['argv'],cwd=str(C),timeout_seconds=20),'actual fixed audit job')
    terminal=old.decode(old.tool_output(row).encode())
    need(terminal['status']==audit['status'] and exact(terminal['report_pin'],row['report_pin']) and
         terminal['owner_pid']==launch['owner_pid'] and terminal['owner_started']==request['owner_start'] and
         terminal['source_closure_sha256']==receipt['source_closure_sha256'] and
         terminal['operation']=='build' and terminal['phase']=='before' and terminal['transport_started'] is False and
         exact(terminal['forecast'],audit['resources']['forecast']) and
         exact(terminal['launch_pin'],request['build_claim_pin']),'actual successful audit stdout')
    sources=receipt['source_pins'];need(type(sources) is dict and len(sources)==SOURCE_COUNT,'complete390 current sources')
    for name,item in sources.items():need(name==item['path'],'declared source path');verify_source(item,check)
    need(set(receipt['tool_pins'])==set(receipt['tool_aliases'])==
         {'fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python'},'eleven actual tools')
    for role,item in receipt['tool_pins'].items():
        need(exact(io.tool_pin(receipt['tool_aliases'][role]),item),'unchanged current tool identity');check()
    env=dict(python_executable=str(Path(sys.executable).resolve()),python_version=sys.version,
        uid=os.getuid(),euid=os.geteuid(),uname=list(os.uname()),
        threads={k:os.environ.get(k) for k in old.frozen.legacy().base().THREADS})
    need(exact(env,receipt['environment']) and all(x=='1' for x in env['threads'].values()),'same actual single-thread Host')
    baseline=old.read_pin(receipt['retained_baseline_pin'])
    need(exact(baseline['source_pins'],sources) and exact(baseline['execution_outside_usage'],receipt['execution_outside_usage']),
         'same full source and outside residual baseline')
    need(exact(baseline['execution_outside_snapshot']['execution_outside_usage'],receipt['execution_outside_usage']),
         'snapshot and authorization charge the same outside bytes')
    verify_outside_snapshot(baseline['execution_outside_snapshot'],check)
    verify_source(expected,check);return expected

def observer_fields(receipt):
    return dict(observer_policy=dict(OBSERVER_POLICY),
                **{key:receipt[key] for key in OBSERVER_PIN_KEYS})


def validate_observer(receipt):
    need(exact(receipt.get('observer_policy'),OBSERVER_POLICY),'exact libproc observation policy')
    sources=receipt.get('source_pins',receipt.get('provenance_pins'))
    need(type(sources) is dict and len(sources)==SOURCE_COUNT,'complete churn implementation closure')
    for key in OBSERVER_PIN_KEYS:
        p=receipt.get(key)
        need(type(p) is dict and {'path','size_bytes','sha256','identity'} <= set(p),'complete observer qualification pin')
    p=receipt['observer_source_pin']
    need(p['path']==str(OBSERVER_SOURCE) and exact(sources.get(str(OBSERVER_SOURCE)),p),
         'frozen observer source in complete source closure')
    need(receipt['observer_qualification_pin']['path']==str(HERE/'EXIT_NATIVE_RESULT.json.gz')
         and receipt['observer_qualification_tool_pin']['path']==str(HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
         'persistent successful observer qualification')


def validate_launch(request, receipt):
    expected = request['build_claim_pin']
    need(expected['path'] == str(C/'BUILD_LAUNCH.json.gz'), 'fixed current build claim required')
    launch = old.read_pin(expected)
    need(type(launch) is dict and set(launch) == {'schema', 'operation', 'owner_started', 'owner_pid',
        'preparation_pin', 'limits', 'paths', 'transport_started', 'environment',
        'source_closure_sha256','observer_policy',*OBSERVER_PIN_KEYS,*LAUNCH_ADDITIONAL_FIELDS}, 'exact build claim fields')
    need(launch['schema'] == LAUNCH_SCHEMA and launch['operation'] == 'build'
        and launch['owner_started'] == request['owner_start']
        and type(launch['owner_pid']) is int and launch['owner_pid'] == os.getppid() and launch['owner_pid'] > 0
        and exact(launch['preparation_pin'], request['preparation_pin'])
        and exact(launch['limits'], receipt['limits']) and exact(launch['paths'], PATHS)
        and exact(launch['environment'], receipt['environment'])
        and launch['source_closure_sha256'] == receipt['source_closure_sha256']
        and launch['transport_started'] is False, 'claim owner, clock, limits or scope differs')
    validate_observer(receipt)
    for key in LAUNCH_ADDITIONAL_FIELDS:
        need(exact(launch[key],receipt[key]),'claim retained scope differs: '+key)
    for key,value in observer_fields(receipt).items():
        need(exact(launch.get(key),value),'claim observer qualification differs: '+key)
    return launch



class ReadonlyExportWriteGate(old.WriteGate):
    def checkpoint(self):
        super().checkpoint()
        need(self.usage['control'][0] < self.physical['control']-FINAL_RECEIPT_RESERVE,
             'worker preserves complete 256 KiB owner terminal slot')

    def before_write(self,path,max_growth,category):
        target=io.clean_path(path)
        need(not (target==self.paths['export'] or target.is_relative_to(self.paths['export'])),
             'retained export is immutable and cannot receive writes')
        return super().before_write(target,max_growth,category)


def prepare_state(request, receipt, gate, owner_pid):
    paths = {k: Path(v) for k, v in PATHS.items()}
    manifest, changed, _ = source.source_plan('first-forward-prefix-active-terminal80')
    need(source.sha_bytes(recipe.canonical(manifest)) == receipt['source_manifest_sha256'], 'authorized forward manifest differs')
    need(len(manifest['sources']) == 1487 and len({r['path'] for r in manifest['sources']}) == 1478,
         'complete forward source closure')
    graph = recipe.topology(manifest, changed, 'first-forward-prefix-active-terminal80')
    builder = paths['export']/'runtime/a1b2a3/build.py'
    old.frozen.legacy().base().check_sources(paths['export'], paths['export']/'runtime/a1b2a3/source_manifest.json')
    need((paths['export']/'runtime/a1b2a3/source_manifest.json').read_bytes() == io.json_bytes(manifest), 'exact retained readonly terminal export manifest')
    base = old.frozen.load(builder, 'prefix_forward_terminal_pending_exported_recipe_v1')
    base.fresh_output(paths['build'])
    io.checked_mkdir(gate, paths['build'], 'build')
    for name in ('logs', 'tmp', 'source', 'runtime', 'runtime/lib'):
        io.checked_mkdir(gate, paths['build']/name, 'build', parents=True, exist_ok=True)
    for row in manifest['sources']:
        destination = paths['build']/'source'/row['destination']
        io.checked_mkdir(gate, destination.parent, 'build_source', parents=True, exist_ok=True)
        data = (paths['export']/row['path']).read_bytes()
        need(len(data) == row['size_bytes'] and source.sha_bytes(data) == row['sha256'], 'staged source changed')
        io.checked_write(gate, destination, data, 'build_source')
    order = [str(paths['build']/'source'/p) for p in graph['overlay_order']]
    env = base.clean_environment(paths['build'])
    tools = receipt['tool_aliases']
    env['PATH'] = str(Path(tools['fc']).parent)+os.pathsep+env.get('PATH', '')
    need(str(base.executable('ar', env['PATH'])) == tools['ar'], 'archive tool lookup differs')
    report = dict(schema='SPOT_A1B2A3_SOURCE_BUILD_RESULT_V1', status='BUILDING',
        mode='first-forward-prefix-active-terminal80', protocol=source.protocol('first-forward-prefix-active-terminal80'),
        source_manifest=pin(paths['export']/'runtime/a1b2a3/source_manifest.json'),
        source_summary=manifest['summary'], builder=pin(builder), invocation=list(sys.argv),
        output=str(paths['build']), transport_executed=False, host_binding_changed=False,
        historical_binary_byte_identical_claim=False, no_new_cross_path_object_equivalence_claim=True,
        toolchain=old._toolchain(tools, env), compiler_runtime_libraries={}, runtime_files={},
        **observer_fields(receipt))
    state = dict(schema=STATE_SCHEMA, owner_start=request['owner_start'], owner_pid=owner_pid,
        paths=dict(PATHS), preparation_pin=request['preparation_pin'],
        source_manifest_sha256=receipt['source_manifest_sha256'], build_claim_pin=request['build_claim_pin'],
        env=env, report=report, order=order, issued_jobs=[], next_stage='metadata',
        runtime_index=0, runtime_phase='dependencies', stage_history=[])
    return state, historical.metadata_jobs(tools, paths['build'])


def copy_installed_library(gate, name, row, target, check):
    before = historical.check_library_input(name, row, check)
    source_path, target = io.clean_path(before['path']), io.clean_path(target)
    need(target == Path(PATHS['build'])/'runtime/lib'/name and not os.path.lexists(target), 'fresh current library output')
    gate.before_write(target, before['size_bytes'], 'build')
    digest = hashlib.sha256()
    with source_path.open('rb') as incoming:
        need(historical.identity(os.fstat(incoming.fileno())) == before['identity'], 'input open identity changed')
        with target.open('xb') as outgoing:
            opened = os.fstat(outgoing.fileno())
            need(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1, 'single-link new output required')
            count = 0
            for block in iter(lambda: incoming.read(128*1024), b''):
                count += len(block)
                need(count <= before['size_bytes'], 'input grew past reservation')
                outgoing.write(block); digest.update(block); check(); gate.checkpoint()
            outgoing.flush(); os.fsync(outgoing.fileno())
            need(historical.identity(os.fstat(incoming.fileno())) == before['identity'], 'input descriptor changed')
            need(count == before['size_bytes'] and digest.hexdigest() == before['sha256'], 'copied bytes differ')
    need(exact(historical.check_library_input(name, row, check), before), 'installed input changed during copy')
    current = target.stat()
    need(stat.S_ISREG(current.st_mode) and current.st_nlink == 1
         and (current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino), 'output identity changed')
    gate.before_write(target, 0, 'build'); target.chmod(0o755)
    after = historical.installed_pin(target, check, single_link=True)
    need(after['size_bytes'] == before['size_bytes'] and after['sha256'] == before['sha256']
         and after['identity'][:2] == [opened.st_dev, opened.st_ino], 'output replaced before publication')
    gate.checkpoint()
    return dict(name=name, source_pin=before, target_pin=after,
                locate_output=row['locate_output'], bytes_equal=True)


def libraries_state(state, receipt, completed, gate, installed):
    report = state['report']
    report.update(compiler_runtime_libraries={}, compiler_runtime_library_aliases={})
    for name in LIBRARIES:
        row = installed['libraries'][name]
        need(old.tool_output(completed['locate-'+name]).strip() == row['locate_output'], 'new locate result differs')
        result = copy_installed_library(gate, name, row, Path(PATHS['build'])/'runtime/lib'/name, gate.checkpoint)
        report['compiler_runtime_libraries'][name] = result['source_pin']
        report['compiler_runtime_library_aliases'][name] = result['locate_output']
    state['next_stage'] = 'next'
    return [historical.dependency_job(receipt['tool_aliases'], PATHS['build'], 0)]


def next_state(state, receipt, completed):
    index = state['runtime_index']
    need(type(index) is int and 0 <= index < 7, 'runtime cursor')
    path = Path(PATHS['build'])/'runtime'/RUNTIME_ORDER[index]
    if state['runtime_phase'] == 'dependencies':
        out = old.tool_output(completed['dependencies-'+path.name])
        jobs = recipe.closure_jobs(receipt['tool_aliases'], PATHS['build'], index, out)
        state['runtime_phase'] = 'verified'
        return jobs
    need(state['runtime_phase'] == 'verified' and 'verify-'+path.name in completed, 'completed runtime closure required')
    state['report']['runtime_files'][RUNTIME_ORDER[index]] = pin(path)
    state['runtime_index'] += 1
    state['runtime_phase'] = 'dependencies'
    if state['runtime_index'] == 7:
        state['next_stage'] = 'final'
        return []
    return [historical.dependency_job(receipt['tool_aliases'], PATHS['build'], state['runtime_index'])]


def expected_jobs(manifest, changed, tools, completed):
    graph = recipe.topology(manifest, changed, 'first-forward-prefix-active-terminal80')
    order = [str(Path(PATHS['build'])/'source'/p) for p in graph['overlay_order']]
    jobs = historical.metadata_jobs(tools, PATHS['build'])
    jobs += historical.compilation_jobs(manifest, tools, PATHS['build'], order, tools['python'])
    for index, name in enumerate(RUNTIME_ORDER):
        jobs.append(historical.dependency_job(tools, PATHS['build'], index))
        jobs.extend(recipe.closure_jobs(tools, PATHS['build'], index,
            old.tool_output(completed['dependencies-'+Path(name).name])))
    need(110 <= len(jobs) <= 117 and len({r['label'] for r in jobs}) == len(jobs), 'complete unique dynamic recipe')
    return jobs



COMMAND_OBSERVATION_STORAGE = 'full-control-evidence-with-per-command-canonical-sha256'


def permanent_command(row):
    need(type(row) is dict and type(row.get('process_observation')) is dict
         and 'process_observation_sha256' not in row, 'one original complete command observation')
    return dict({key:value for key,value in row.items() if key!='process_observation'},
                process_observation_sha256=source.sha_bytes(recipe.canonical(row['process_observation'])))


def permanent_report(report):
    need(type(report) is dict and type(report.get('commands')) is list and
         'command_observation_storage' not in report, 'original full build report required')
    return dict(report,commands=[permanent_command(row) for row in report['commands']],
                command_observation_storage=COMMAND_OBSERVATION_STORAGE)



def permanent_report_bytes(report):
    value=permanent_report(report)
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,
                    separators=(',',':'))+'\n').encode('utf-8')
    need(exact(old.decode(raw),value),'permanent compact report round trip differs')
    return raw


def validate_permanent_report(report):
    need(report.get('command_observation_storage')==COMMAND_OBSERVATION_STORAGE and
         type(report.get('commands')) is list, 'persistent observation digest storage declaration')
    for row in report['commands']:
        value=row.get('process_observation_sha256')
        need('process_observation' not in row and type(value) is str and len(value)==64 and
             all(c in '0123456789abcdef' for c in value), 'exact archived command observation SHA256')
    return report


def validate_candidate(directory, manifest=None, changed=None, proof=None, check=lambda: None):
    directory = io.clean_path(directory)
    candidate = old.decode((directory/'candidate_manifest.json').read_bytes())
    need(candidate.get('schema') == CANDIDATE_SCHEMA and candidate.get('status') == CANDIDATE_STATUS,
         'forward compiled candidate schema/status')
    need(exact(candidate['protocol'], source.protocol('first-forward-prefix-active-terminal80')) and
         exact(candidate['qualification'], QUALIFICATION), 'compile-only forward qualification')
    validate_observer(candidate)
    for key in OBSERVER_PIN_KEYS:verify_source(candidate[key],check)
    attestation=candidate.get('execution_attestation_pin')
    need(type(attestation) is dict and attestation.get('path')==str(ATTESTATION_PATH) and
         {'path','size_bytes','sha256','identity'}<=set(attestation),'permanent completed-audit identity')
    verify_source(attestation,check)
    need(candidate['temporary_build_tree_required'] is False and
         candidate['build_report_temporary_paths_are_historical_only'] is True, 'persistent evidence required')
    inventory = candidate['inventory']
    actual = set()
    for path in directory.rglob('*'):
        info = path.lstat(); need(not stat.S_ISLNK(info.st_mode), 'linked candidate member')
        if stat.S_ISDIR(info.st_mode): continue
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'regular exclusive candidate member')
        actual.add(str(path.relative_to(directory)))
    need(actual == set(inventory)|{'candidate_manifest.json'} and set(RUNTIME_NAMES) <= set(inventory), 'complete candidate inventory')
    for name, expected in inventory.items():
        need(not Path(name).is_absolute() and '..' not in Path(name).parts, 'safe inventory name')
        need(pin(directory/name) == expected, 'candidate content changed'); check()
    for key, expected in candidate['provenance_pins'].items():
        need(key == expected['path'], 'source provenance path differs'); verify_source(expected, check)
    if manifest is None:
        manifest, changed, proof = source.source_plan('first-forward-prefix-active-terminal80')
    need((directory/'derived_manifest.json').read_bytes() == recipe.canonical(manifest), 'derived manifest differs')
    need(exact(candidate['source_derivation'], proof), 'forward inverse proof differs')
    for name, raw in changed.items():
        need((directory/'derived_sources'/Path(name).name).read_bytes() == raw, 'derived source differs')
    report = old.decode((directory/'build_report.json').read_bytes())
    validate_permanent_report(report)
    need(exact(report.get('execution_attestation_pin'),attestation),'candidate/report same execution authority')
    need(report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False
         and report['mode'] == 'first-forward-prefix-active-terminal80' and exact(report['protocol'], candidate['protocol']), 'compile-only report')
    for key,value in observer_fields(candidate).items():
        need(exact(report.get(key),value),'permanent report observer qualification differs')
    need(report['source_manifest']['sha256'] == source.sha_bytes(recipe.canonical(manifest)), 'built source identity')
    need(report['builder']['sha256'] == pin(old.frozen.BASE_BUILDER)['sha256'], 'base builder identity')
    need(set(report['runtime_files']) == set(RUNTIME_NAMES), 'seven runtime files required')
    for name, expected in report['runtime_files'].items():
        need(all(inventory[name][k] == expected[k] for k in ('size_bytes', 'sha256')), 'runtime copy differs')
    for row in report['commands']:
        need(row['returncode'] == row['raw_status'] == 0 and row['exit_status_observed'] is True
             and row['timed_out'] is False and row['error'] is None and row['cleanup']['cleanup_complete'], 'failed native record')
        saved = inventory['logs/'+Path(row['log']['path']).name]
        need(all(saved[k] == row['log'][k] for k in ('size_bytes', 'sha256')), 'retained native log differs')
    return candidate


def stage(state, receipt, manifest, changed, proof, gate):
    build, destination = Path(PATHS['build']), Path(PATHS['candidate'])
    need(not os.path.lexists(destination), 'fresh permanent candidate required')
    report = state['report']
    io.checked_mkdir(gate, destination, 'candidate')
    for name, expected in report['runtime_files'].items():
        original, target = build/'runtime'/name, destination/name
        need(pin(original) == expected, 'runtime changed after signing')
        io.checked_mkdir(gate, target.parent, 'candidate', parents=True, exist_ok=True)
        io.checked_copy(gate, original, target, 'candidate')
        gate.before_write(target, 0, 'candidate'); target.chmod(0o755)
    io.checked_write(gate, destination/'build_report.json', permanent_report_bytes(report), 'candidate')
    io.checked_write(gate, destination/'derived_manifest.json', recipe.canonical(manifest), 'candidate_source')
    need(len({Path(n).name for n in changed}) == len(changed), 'derived basename collision')
    for name, raw in changed.items():
        target = destination/'derived_sources'/Path(name).name
        io.checked_mkdir(gate, target.parent, 'candidate', exist_ok=True)
        io.checked_write(gate, target, raw, 'candidate_source')
    for row in report['commands']:
        original = Path(row['log']['path']); need(pin(original) == row['log'], 'native log changed')
        target = destination/'logs'/original.name
        io.checked_mkdir(gate, target.parent, 'candidate', exist_ok=True)
        need(not os.path.lexists(target), 'duplicate retained log')
        io.checked_copy(gate, original, target, 'candidate')
    inventory = {str(p.relative_to(destination)): pin(p) for p in sorted(destination.rglob('*')) if p.is_file()}
    candidate = dict(schema=CANDIDATE_SCHEMA, status=CANDIDATE_STATUS,
        protocol=source.protocol('first-forward-prefix-active-terminal80'), qualification=QUALIFICATION,
        inventory=inventory, source_derivation=proof, provenance_pins=receipt['source_pins'],
        build_report_temporary_paths_are_historical_only=True, temporary_build_tree_required=False,
        execution_attestation_pin=report['execution_attestation_pin'],
        **observer_fields(receipt))
    io.checked_write(gate, destination/'candidate_manifest.json', recipe.canonical(candidate), 'candidate')
    validate_candidate(destination, manifest, changed, proof, gate.checkpoint)
    return pin(destination/'candidate_manifest.json')


def finalize_state(state, receipt, rows, gate, installed):
    need(state['runtime_index'] == 7 and set(state['report']['runtime_files']) == set(RUNTIME_NAMES), 'complete signed runtime')
    manifest, changed, proof = source.source_plan('first-forward-prefix-active-terminal80')
    need(source.sha_bytes(recipe.canonical(manifest)) == receipt['source_manifest_sha256'], 'source drift after compilation')
    completed = old.validate_completed(rows, state)
    need(exact(state['issued_jobs'], expected_jobs(manifest, changed, receipt['tool_aliases'], completed)), 'full dynamic recipe differs')
    old.frozen.legacy().base().check_sources(Path(PATHS['export']), Path(PATHS['export'])/'runtime/a1b2a3/source_manifest.json')
    for expected in receipt['source_pins'].values(): verify_source(expected, gate.checkpoint)
    for role, expected in receipt['tool_pins'].items():
        need(exact(io.tool_pin(receipt['tool_aliases'][role]), expected), 'authorized tool drift')
    historical.recheck_library_inputs(state, installed, gate.checkpoint)
    for expected in state['report']['runtime_files'].values(): need(pin(expected['path']) == expected, 'signed runtime drift')
    for expected in state['report']['toolchain'].values():
        if type(expected) is dict and {'path', 'size_bytes', 'sha256'} <= set(expected):
            path = Path(expected.get('resolved_path', expected['path']))
            observed = old.frozen.legacy().base().pin(path)
            need(all(observed[k] == expected[k] for k in ('size_bytes', 'sha256')), 'compiler component drift')
    state['report'].update(status='PASS_SOURCE_BUILD_NO_TRANSPORT', commands=rows,
        elapsed_seconds=round(time.monotonic()-state['owner_start'], 4))
    io.checked_write(gate, Path(PATHS['build'])/'build_report.json', recipe.canonical(state['report']), 'build')
    candidate = stage(state, receipt, manifest, changed, proof, gate)
    state['next_stage'] = None
    return candidate


def validate_state(state, request, receipt, launch, installed_pin):
    need(type(state) is dict and set(state) == STATE_FIELDS and state['schema'] == STATE_SCHEMA
         and state['next_stage'] == request['stage'] and state['owner_start'] == request['owner_start']
         and state['owner_pid'] == launch['owner_pid'] and exact(state['paths'], PATHS)
         and state['source_manifest_sha256'] == receipt['source_manifest_sha256'], 'state scope/phase/identity differs')
    for key in ('preparation_pin', 'build_claim_pin', 'gc_qualification_pin', 'copy_qualification_pin'):
        need(exact(state[key], request[key]), 'state lineage differs: '+key)
    need(exact(state['installed_libraries_pin'], installed_pin) and exact(state['gc_policy'], GC_POLICY), 'state library/GC lineage')
    for key,value in observer_fields(receipt).items():
        need(exact(state['report'].get(key),value),'state observer qualification differs')
    for key in ('gc_qualification_pin', 'copy_qualification_pin', 'installed_libraries_pin', 'gc_policy'):
        need(exact(state['report'].get(key), state[key]), 'report lineage differs')
    need(type(state['issued_jobs']) is list and type(state['stage_history']) is list
         and all(state['env'].get(k) == '1' for k in old.frozen.legacy().base().THREADS)
         and state['env'].get('TMPDIR') == str(Path(PATHS['build'])/'tmp'), 'single-thread owned environment')


def run_worker(request, request_pin, *, validate_receipt=None):
    need(type(request) is dict and set(request) == REQUEST_FIELDS and request['schema'] == REQUEST_SCHEMA
         and request['stage'] in STAGES, 'exact forward request')
    started = request['owner_start']
    need(type(started) in (int, float) and started <= time.monotonic() < started+300, 'original 300s owner clock')
    need(exact(request['paths'], PATHS) and request['preparation_pin']['path'] == str(C/'PREPARATION_BUILD.json.gz'), 'fixed forward paths')
    receipt = old.read_pin(request['preparation_pin'])
    validate_preparation_shape(receipt)
    launch = validate_launch(request, receipt)
    need(exact(request['tools'], dict(aliases=receipt['tool_aliases'], pins=receipt['tool_pins'])), 'tool authorization differs')
    gate = ReadonlyExportWriteGate(receipt, started)
    # Authenticate the full audit, then recheck current inputs and boundaries.
    attestation_pin=verify_execution_attestation(request,receipt,launch,gate.checkpoint)
    if validate_receipt is not None:validate_receipt(receipt,gate.checkpoint)
    installed_pin, installed = lineage(request, receipt, gate.checkpoint)
    verify_loaded_sources(receipt, gate.checkpoint)
    for key in ('bundle_path', 'state_path'):
        output = io.clean_path(request[key])
        need(output.parent == C and output.suffix == '.gz' and not os.path.lexists(output), 'exclusive current control publication')
    need(request['bundle_path'] != request['state_path'], 'distinct state and bundle files')
    need(Path(request_pin['path']).parent == C and exact(old.read_pin(request_pin), request), 'exact owner request receipt')
    need(Path(request['completed_commands_pin']['path']).parent == C, 'current completed-command evidence')
    rows = old.read_pin(request['completed_commands_pin']); candidate = None
    if request['stage'] == 'prepare':
        need(request['state_pin'] is None and rows == [], 'fresh build requires empty state and commands')
        state, jobs = prepare_state(request, receipt, gate, launch['owner_pid'])
        lineage_fields = dict(gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY),
            copy_qualification_pin=request['copy_qualification_pin'], installed_libraries_pin=installed_pin)
        state.update(lineage_fields); state['report'].update(lineage_fields)
        state['report']['execution_attestation_pin']=attestation_pin
    else:
        need(Path(request['state_pin']['path']).parent == C, 'current worker state required')
        state = old.read_pin(request['state_pin'])
        validate_state(state, request, receipt, launch, installed_pin)
        need(exact(state['report'].get('execution_attestation_pin'),attestation_pin),
             'same immutable actual prebuild audit across all stages')
        completed = old.validate_completed(rows, state)
        need(all(row['owner_pid'] == launch['owner_pid'] for row in rows), 'native command owner differs')
        if request['stage'] == 'metadata':
            jobs = [historical.qualified_job(row) for row in old.metadata_state(state, receipt, completed)]
        elif request['stage'] == 'libraries':
            jobs = libraries_state(state, receipt, completed, gate, installed)
        elif request['stage'] == 'next':
            jobs = next_state(state, receipt, completed)
        else:
            candidate = finalize_state(state, receipt, rows, gate, installed); jobs = []
    state['issued_jobs'].extend(jobs)
    need(len({row['label'] for row in state['issued_jobs']}) == len(state['issued_jobs']), 'duplicate job issuance')
    state['stage_history'].append(dict(stage=request['stage'], request_pin=request_pin,
        completed_commands_pin=request['completed_commands_pin'], previous_state_pin=request['state_pin']))
    state_pin = old._write_json(gate, Path(request['state_path']), state)
    bundle = dict(schema=BUNDLE_SCHEMA, status=STATUS, request_pin=request_pin, owner_start=started,
        stage=request['stage'], source_manifest_sha256=state['source_manifest_sha256'], gc_policy=dict(GC_POLICY),
        gc_qualification_pin=request['gc_qualification_pin'], copy_qualification_pin=request['copy_qualification_pin'],
        installed_libraries_pin=installed_pin, jobs=jobs, env=state['env'], next_stage=state['next_stage'], state_pin=state_pin)
    if candidate is not None: bundle['candidate_manifest_pin'] = candidate
    bundle_pin = old._write_json(gate, Path(request['bundle_path']), bundle)
    gate.checkpoint()
    return dict(status=STATUS, stage=request['stage'], bundle_pin=bundle_pin, next_stage=state['next_stage'],
        gc_qualification_pin=request['gc_qualification_pin'], copy_qualification_pin=request['copy_qualification_pin'],
        installed_libraries_pin=installed_pin, gc_policy=dict(GC_POLICY), transport_executed=False, initialization_executed=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--request-pin', required=True)
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'worker Python -B -s -S required')
    sys.addaudithook(old.deny_child_processes)
    request_pin = old.decode(args.request_pin.encode())
    print(json.dumps(run_worker(old.read_pin(request_pin), request_pin), sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == '__main__': raise SystemExit(main())
