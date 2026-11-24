"""Conserved parent-root accounting for an independent terminal80 rebuild.

The consumed build and all 296 original source identities remain immutable.
REBUILD_02 is an execution directory inside an already reserved parent, never
an additional accounting root or a reason to refund a historical reservation.
"""
from __future__ import annotations
from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
LIBPROC=ROOT/'validation/artifacts/a1b2a3-terminal-build-20261102-01/LIBPROC_CANDIDATE'
sys.path[:0]=[str(HERE),str(LIBPROC),str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_terminal_libproc_resources as old
import a1b2a3_terminal_libproc_preparation as previous

need,exact,pin,read,verify,digest,integer=old.need,old.exact,old.pin,old.read,old.verify,old.digest,old.integer
MIB=2**20
PARENT_C=old.C; BACKUP=old.BACKUP; DOC=old.DOC
D=PARENT_C/'EXIT_DIAGNOSTIC'; C=PARENT_C/'REBUILD_02'
ACCOUNTING_PATHS=dict(old.RESOURCE_PATHS)
RESOURCE_PATHS=dict(ACCOUNTING_PATHS)
PATHS=dict(old.PATHS,build=str(Path(old.PATHS['build'])/'REBUILD_02'),control=str(C))
EXECUTION_PATHS=dict(PATHS)
EXPORT_MANIFEST=Path(PATHS['export'])/'runtime/a1b2a3/source_manifest.json'
CONTROL_GROWTH_BYTES=2*MIB
PHYSICAL=dict(old.PHYSICAL); SOURCE=dict(old.SOURCE)
PHYSICAL['control']+=CONTROL_GROWTH_BYTES
SOURCE['control']+=CONTROL_GROWTH_BYTES
CAPS=dict(old.CAPS); LIMITS=dict(old.LIMITS)
EXTERNAL=old.EXTERNAL
SOURCE_COUNT,OLD_SOURCE_COUNT,ROOT_COUNT=334,296,225
FINAL_RECEIPT_RESERVE_BYTES=256*1024
NEW_SOURCE_NAMES=('process_exit_observer.py','test_process_exit_observer.py','process_exit_native_validation.py',
 'a1b2a3_terminal_retry_resources.py','a1b2a3_terminal_retry_preparation.py',
 'prefix_forward_terminal_retry_supervisor.py','prefix_forward_terminal_retry_worker.py',
 'a1b2a3_terminal_retry_binding.py','a1b2a3_terminal_retry_binding_resources.py',
 'test_prefix_forward_terminal_retry_entry.py','test_a1b2a3_terminal_retry_preparation.py',
 'test_a1b2a3_terminal_retry_binding.py')
DIAGNOSTIC_SOURCE_NAMES=('EXIT_DIAGNOSTIC_RUNNER.py','TEST_EXIT_DIAGNOSTIC.py')
PREVIOUS_CANDIDATES=(PARENT_C/'REBUILD_CANDIDATE',PARENT_C/'REBUILD_CANDIDATE_V2')
PREVIOUS_CANDIDATE=PREVIOUS_CANDIDATES[0]
CLEAN_REPORT=PREVIOUS_CANDIDATE/'CLEAN_296_BASE.json.gz'
CLEAN_TOOL=PREVIOUS_CANDIDATE/'CLEAN_296_BASE_TOOL_RETURN.json'
CLEAN_SCHEMA='SPOT_TERMINAL_RETRY_CLEAN296_V1'
CLEAN_STATUS='PASS_CLEAN296_RETRY_BASELINE'
BASELINE=HERE/'RETRY_BASELINE.json.gz'
BASELINE_TOOL=HERE/'RETRY_BASELINE_TOOL_RETURN.json'
BASELINE_SCHEMA='SPOT_TERMINAL_RETRY_RETAINED_225_BASELINE_V1'
BASELINE_STATUS='PASS_RETAINED_225_RETRY_BASELINE_NO_BUILD'
SCHEMA='SPOT_TERMINAL_RETRY_COMPLETE_RESOURCE_AUDIT_V1'
STATUS='PASS_RETRY_RESOURCES_READONLY_NOT_AUTHORIZATION'
NOT_ADMITTED=('execution_admitted','transport_authorized','transport_started')
INHERITED_VALUES=dict(projected_fresh_bytes=9638609114,projected_source_bytes=617610890,
 projected_history_bytes=57918546689)
FIXED_VALUES={key:value+CONTROL_GROWTH_BYTES for key,value in INHERITED_VALUES.items()}


def new_source_paths():
    return {str(folder/n) for folder in (*PREVIOUS_CANDIDATES,HERE) for n in NEW_SOURCE_NAMES}|{str(D/n) for n in DIAGNOSTIC_SOURCE_NAMES}


def validate_source_union(original,sources,*,modules=None):
    need(type(original) is dict and len(original)==OLD_SOURCE_COUNT,'exact original296 source closure')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and set(sources)==set(original)|new_source_paths() and
         all(exact(sources[n],p) for n,p in original.items()) and all(n==p.get('path') for n,p in sources.items()),
         'unchanged mixed original296 plus explicit38 retained/current sources')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name=getattr(module,'__file__',None)
        if name:
            path=Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix=='.py':
                need(str(path) in sources,'undeclared project import: '+str(path))
    return sources


def candidate_sources(check=lambda:None):
    return {name:pin(name,check) for name in sorted(new_source_paths())}


def original_sources(bridge):
    return dict(bridge['source_pins'],**bridge['candidate_source_pins'])


def current_sources(base=None,check=lambda:None):
    if base is None:base,_=frozen_basis(check)
    sources=dict(base['original_source_pins']);sources.update(candidate_sources(check))
    need(exact(sources,base['source_pins']),'source changed after explicit retry bridge')
    for p in sources.values():verify(p,check)
    return validate_source_union(base['original_source_pins'],sources)


def complete_roots(base):
    roots=old.root_paths(base['root_paths'],ROOT_COUNT)
    need(set(ACCOUNTING_PATHS.values())<=set(roots) and not ((set(PATHS.values())-set(ACCOUNTING_PATHS.values())) & set(roots)),
         'execution children are not additional accounting roots')
    return roots


def stable_directory(info):
    return [info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid]


def snapshot(root,check=lambda:None,*,mutable_children=(),append_only=False):
    """Freeze every old file and subdirectory; only declared parents may grow."""
    root=Path(root);allowed=set(mutable_children)
    need(root.resolve()==root and root.is_dir() and not root.is_symlink(),'canonical failure root')
    files={};directories={};names=set()
    def onerror(error):raise error
    for folder,dirs,leaves in os.walk(root,followlinks=False,onerror=onerror):
        check();folder=Path(folder);rel=str(folder.relative_to(root));info=folder.lstat()
        need(stat.S_ISDIR(info.st_mode),'ordinary retained directory')
        directories[rel]=stable_directory(info) if folder==root and (allowed or append_only) else list(old.identity(info))
        if folder==root:names=set(dirs)|set(leaves)
        for name in tuple(dirs):
            path=folder/name;need(stat.S_ISDIR(path.lstat().st_mode) and not path.is_symlink(),'failure directory alias')
            if folder==root and name in allowed:dirs.remove(name)
        for name in leaves:
            path=folder/name
            if folder==root and name in allowed:need(False,'mutable directory is a file')
            files[str(path.relative_to(root))]=pin(path,check)
    return dict(root=str(root),files=files,directories=directories,children=sorted(names-allowed),
        mutable_children=sorted(allowed),append_only=append_only)


def validate_snapshot(expected,current):
    need(expected['root']==current['root'] and expected['mutable_children']==current['mutable_children'] and
         expected['append_only'] is current['append_only'],'same explicit retained boundary')
    if expected['append_only']:
        need(set(expected['files'])<=set(current['files']) and set(expected['directories'])<=set(current['directories']) and
             set(expected['children'])<=set(current['children']),'retained append-only entries cannot disappear')
    else:
        need(set(expected['files'])==set(current['files']) and set(expected['directories'])==set(current['directories']) and
             expected['children']==current['children'],'only declared retry children may be added')
    for name,p in expected['files'].items():need(exact(p,current['files'][name]),'retained file changed: '+name)
    for name,p in expected['directories'].items():need(exact(p,current['directories'][name]),'retained directory changed: '+name)
    return current


def verify_pin_tree(value,check=lambda:None):
    if type(value) is dict:
        if {'path','sha256','size_bytes'}<=set(value):verify(value,check)
        else:
            for row in value.values():verify_pin_tree(row,check)
    elif type(value) in (list,tuple):
        for row in value:verify_pin_tree(row,check)


def failed_terminal(tool,report_pin,report):
    calls=tool.get('calls');need(type(calls) is list and calls,'actual failed tool sequence')
    for row in calls[:-1]:need(row.get('exit_code') is None and not row.get('output','').strip(),'no prior terminal or hidden output')
    last=calls[-1];need(type(last.get('exit_code')) is int and last['exit_code']==1 and not last.get('session_id'),
        'retained failure is a closed unsuccessful invocation')
    end=json.loads(last['output'])
    need(end.get('status')==report.get('status')=='FAIL_BUILD_RETAINED_NO_TRANSPORT' and
         exact(end.get('report_pin'),report_pin) and end.get('publication_complete') is True and
         end.get('finalization_error') is None and end.get('transport_started') is False and
         report.get('all_children_reaped') is True and report.get('transport_started') is False,
         'failure publication and independent recovery retained without upgrading qualification')
    need(end['owner_started']==report['owner_started'] and end['owner_pid']==report['owner_pid'] and
         0<report['elapsed_seconds']<=end['elapsed_seconds']<LIMITS['host_seconds'] and
         0<report['peak_process_tree_bytes']<=end['peak_process_tree_bytes']<LIMITS['rss_bytes'],
         'actual failed owner time and complete tree RSS')
    return end


def validate_roles(rows,paths=ACCOUNTING_PATHS,physical=PHYSICAL,source=SOURCE):
    need(type(rows) is dict and set(rows)==set(paths),'all exact parent roles accounted')
    for role,row in rows.items():
        need(row['path']==paths[role] and 0<=integer(row['source_bytes'])<=integer(row['bytes'])<physical[role] and
             row['source_bytes']<source[role] and integer(row['files'])>=0,'parent role envelope: '+role)
    return rows


def validate_failure_review(review,gate,gate_pin,tool_pin):
    need(exact(review['build_gate_pin'],gate_pin) and exact(review['build_tool_pin'],tool_pin) and
         type(review['failure_preserved']) is dict and bool(review['failure_preserved']) and
         exact(review['failure_preserved'],gate['failure']) and
         review['original_sources_unchanged'] is True and review['complete_build_succeeded'] is False and
         review['host_admitted'] is False and review['transport_started'] is False,
         'independent readback preserves the exact failed build without admission')
    return review


def validate_clean(value,check=lambda:None):
    need(value.get('schema')==CLEAN_SCHEMA and value.get('status')==CLEAN_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False,'actual clean296 readonly bridge')
    bridge,_=old.frozen_basis(check);sources=original_sources(bridge)
    need(exact(value['source_pins'],sources) and value['source_closure_sha256']==digest(sources),'unmodified actual296 sources')
    report=value['resources'];need(report['schema']==old.SCHEMA and report['status']==old.STATUS and
         report['source_count']==OLD_SOURCE_COUNT and exact(report['source_pins'],sources) and
         report['source_closure_sha256']==digest(sources) and report['root_count']==ROOT_COUNT and
         exact(report['root_paths'],old.complete_roots(bridge)) and all(report['forecast']['gates'].values()),
         'clean296 full inherited225 collector')
    # The sealed clean296 audit keeps its original 5MiB control allocation.
    # The additional 2MiB is charged only by this scope's complete forecast.
    validate_roles(report['role_usage'],old.RESOURCE_PATHS,old.PHYSICAL,old.SOURCE)
    validate_roles(report['retained_role_usage'],old.old.PATHS,old.old.PHYSICAL,old.old.SOURCE)
    clean=bridge['clean_report'];pool=report['native_pool'];roles=report['role_usage']
    origin=clean['native_pool']['current_bytes']+sum(r['bytes'] for r in clean['role_usage'].values())
    material=pool['current_bytes']+sum(r['bytes'] for r in report['retained_role_usage'].values())+sum(roles[k]['bytes'] for k in old.NEW_RESOURCE_PATHS)
    forecast=old.forecast(clean['forecast']['values'],inherited_gates=clean['forecast']['gates'],
        current_free=report['filesystem_free_bytes'],baseline_free=clean['filesystem_free_bytes'],
        materialized_delta=material-origin,open_unlinked_delta=report['fd_observation']['bytes']-clean['fd_observation']['bytes'])
    need(exact(forecast,report['forecast']) and report['materialized_delta_bytes']==material-origin,'independent clean parent ledger arithmetic')
    previous.validate_budget(value['budget']);previous.validate_budget(report['budget'])
    for p in sources.values():verify(p,check)
    for key in ('failure_gate_pin','failure_tool_pin','failure_readback_pin','failure_readback_tool_pin'):verify(value[key],check)
    gate,gp=read(value['failure_gate_pin']['path'],check);tool,tp=read(value['failure_tool_pin']['path'],check)
    need(gp['path']==str(PARENT_C/'BUILD_GATE.json.gz') and tp['path']==str(PARENT_C/'BUILD_TOOL_RETURN.json') and
         exact(gp,value['failure_gate_pin']) and exact(tp,value['failure_tool_pin']) and exact(gate['source_pins'],sources),
         'fixed consumed original build')
    failed_terminal(tool,gp,gate)
    review,review_pin=read(value['failure_readback_pin']['path'],check)
    review_tool,review_tool_pin=read(value['failure_readback_tool_pin']['path'],check)
    review_end=previous.strict_terminal(review_tool,review_pin,'PASS_FAILED_BUILD_SAVED_STATE_NO_ADMISSION')
    need(exact(review_pin,value['failure_readback_pin']) and exact(review_tool_pin,value['failure_readback_tool_pin']),
         'independent actual failure readback pins')
    validate_failure_review(review,gate,gp,tp)
    previous.validate_budget(review['budget']);previous.validate_budget(review_end['budget'])
    need(review_end['budget']['elapsed_seconds']>=review['budget']['elapsed_seconds'] and
         review_end['budget']['peak_rss_bytes']>=review['budget']['peak_rss_bytes'],'failure readback includes actual publication')
    # These qualifications were obtained in the actual original296 interpreter.
    # Reverify their permanent bytes without invoking that scope's dynamic gate.
    need(type(value['qualifications']) is dict and value['qualifications'],'actual original qualifications required')
    verify_pin_tree(value['qualifications'],check)
    return value


def load_clean(check=lambda:None):
    value,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    validate_clean(value,check);end=previous.strict_terminal(tool,rp,CLEAN_STATUS)
    previous.validate_budget(end['budget'])
    need(end['source_count']==OLD_SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'clean terminal includes publication')
    return value,rp,tp


def previous_candidate_evidence(sources,check=lambda:None):
    """Retain both actual native identities, never upgrade them to admission."""
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and new_source_paths()<=set(sources),
         'complete current334 source set for historical version chain')
    old_names=set(sources)-new_source_paths()
    need(len(old_names)==OLD_SOURCE_COUNT,'exact original296 source identities')
    old_names.update(str(D/n) for n in DIAGNOSTIC_SOURCE_NAMES)
    status='PASS_EXIT_BOUNDARY_NATIVE_QUALIFICATION_NO_BUILD'
    evidence={};verified=set()
    for folder,count in zip(PREVIOUS_CANDIDATES,(310,322)):
        old_names.update(str(folder/n) for n in NEW_SOURCE_NAMES)
        report,rp=read(folder/'EXIT_NATIVE_RESULT.json.gz',check)
        actual,tp=read(folder/'EXIT_NATIVE_RESULT_TOOL_RETURN.json',check)
        end=previous.strict_terminal(actual,rp,status)
        need(rp['path']==str(folder/'EXIT_NATIVE_RESULT.json.gz') and
             tp['path']==str(folder/'EXIT_NATIVE_RESULT_TOOL_RETURN.json') and
             len(old_names)==count and report.get('source_count')==count and
             exact(report['source_pins'],{name:sources[name] for name in old_names}) and
             report['source_closure_sha256']==digest(report['source_pins']) and
             report['status']==status and report.get('failure') is None and report['all_children_reaped'] is True and
             report['full_build_started'] is False and report['transport_started'] is False,
             'original native result and exact historical sources: '+folder.name)
        previous.validate_budget(report['budget']);previous.validate_budget(end['budget'])
        need(end['budget']['elapsed_seconds']>=report['budget']['elapsed_seconds'] and
             end['budget']['peak_rss_bytes']>=report['budget']['peak_rss_bytes'],
             'original native actual terminal covers complete publication: '+folder.name)
        for name,p in report['source_pins'].items():
            if name not in verified:verify(p,check);verified.add(name)
        evidence[folder.name]=dict(report_pin=rp,tool_pin=tp,source_count=count,
            source_closure_sha256=report['source_closure_sha256'],qualification_retained_as_history_only=True)
    return evidence


def capture_failure_boundary(check=lambda:None,*,owner_started):
    clean,rp,tp=load_clean(check)
    need(not os.path.lexists(PATHS['build']) and not os.path.lexists(PATHS['candidate']),'fresh independent work and candidate')
    sources=dict(clean['source_pins']);sources.update(candidate_sources(check));validate_source_union(clean['source_pins'],sources)
    previous_evidence=previous_candidate_evidence(sources,check)
    boundaries=dict(export=snapshot(PATHS['export'],check),
        build=snapshot(ACCOUNTING_PATHS['build'],check,mutable_children=('REBUILD_02',)),
        control=snapshot(PARENT_C,check,mutable_children=('REBUILD_CANDIDATE_V3','REBUILD_02')),
        backup=snapshot(BACKUP,check,append_only=True))
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report=clean,clean_report_pin=rp,clean_tool_pin=tp,
        original_source_pins=clean['source_pins'],source_pins=sources,source_closure_sha256=digest(sources),
        root_paths=clean['resources']['root_paths'],boundaries=boundaries,previous_candidate_evidence=previous_evidence,owner_started=owner_started,
        budget=previous.Budget(owner_started).facts(),compiler_started=False,transport_started=False)
    validate_baseline(value,check)
    return publish(BASELINE,value,check),value


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False,'readonly original failure boundary')
    clean,rp,tp=load_clean(check)
    need(exact(value['clean_report'],clean) and exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and
         exact(value['original_source_pins'],clean['source_pins']),'exact original clean evidence and source pins')
    validate_source_union(value['original_source_pins'],value['source_pins'])
    need(value['source_closure_sha256']==digest(value['source_pins']),'new complete source digest')
    for p in value['source_pins'].values():verify(p,check)
    need(exact(value['previous_candidate_evidence'],previous_candidate_evidence(value['source_pins'],check)),
         'immutable successful R1 and R2 native history')
    complete_roots(value);previous.validate_budget(value['budget']);return value


def frozen_basis(check=lambda:None):
    value,bp=read(BASELINE,check);validate_baseline(value,check)
    actual,ap=read(BASELINE_TOOL,check);end=previous.strict_terminal(actual,bp,BASELINE_STATUS)
    previous.validate_budget(end['budget'])
    need(end['source_count']==SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'actual final bridge budget')
    return value,dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=value['clean_report_pin'],clean_tool_pin=value['clean_tool_pin'])


def verify_retained(base,check=lambda:None):
    inherited,_=old.frozen_basis(check);kept=old.verify_retained(inherited,check)
    need(exact(kept,base['clean_report']['resources']['retained']),'original221 roots unchanged')
    need(set(base['boundaries'])=={'export','build','control','backup'},'all consumed role boundaries')
    for expected in base['boundaries'].values():
        validate_snapshot(expected,snapshot(expected['root'],check,mutable_children=expected['mutable_children'],append_only=expected['append_only']))
    return dict(original_retained=kept,failed_boundary_sha256=digest(base['boundaries']),old_root_count=ROOT_COUNT,
        all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True)


def binary_eligible(role,relative):
    """Only explicit runtime placements get the nested Mach-O exemption."""
    io=old.old.historical.historical.old.previous
    names=set(io.frozen.RUNTIME_NAMES)
    if role=='candidate':return relative in names
    if role!='build':return False
    path=Path(relative)
    # All consumed build bytes are conservative source debt. Only new work
    # products can receive the original verified object/archive exemption.
    return relative.startswith('REBUILD_02/') and (path.suffix in ('.o','.a') or
        relative in {'REBUILD_02/runtime/'+n for n in names})


def scan_accounting_roles(check=lambda:None):
    io=old.old.historical.historical.old.previous;rows={}
    for role,name in ACCOUNTING_PATHS.items():
        root=Path(name);total=source=count=0
        if os.path.lexists(root):
            need(root.resolve()==root and root.is_dir() and not root.is_symlink(),'canonical parent accounting root')
            def onerror(error):raise error
            for folder,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
                check()
                for name in dirs:need(stat.S_ISDIR((Path(folder)/name).lstat().st_mode),'parent directory alias')
                for name in files:
                    path=Path(folder)/name;info=path.lstat();need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'ordinary exclusive parent file')
                    total+=info.st_size;source+=info.st_size;count+=1
                    if binary_eligible(role,str(path.relative_to(root))) and io.binary_content(path):source-=info.st_size
                    need(old.identity(path.lstat())==old.identity(info),'parent file changed during classification')
        rows[role]=dict(path=ACCOUNTING_PATHS[role],bytes=total,source_bytes=source,files=count)
    return validate_roles(rows)


scan_roles=scan_accounting_roles


def capture_execution_outside(check=lambda:None):
    return {role:snapshot(ACCOUNTING_PATHS[role],check,mutable_children=('REBUILD_02',))
            for role in ('build','control')}


def verify_execution_outside(value,check=lambda:None):
    need(set(value)=={'build','control'},'exact two child-outside boundaries')
    for role,expected in value.items():
        need(expected['root']==ACCOUNTING_PATHS[role] and expected['mutable_children']==['REBUILD_02'] and
             expected['append_only'] is False,'only one independently writable execution child')
        validate_snapshot(expected,snapshot(ACCOUNTING_PATHS[role],check,mutable_children=('REBUILD_02',)))
    return value


def execution_budget(outside):
    need(set(outside)=={'build','control'},'both parent residual debts required')
    debt={role:sum(integer(p['size_bytes']) for p in row['files'].values()) for role,row in outside.items()}
    return execution_budget_from_usage(debt)


def execution_budget_from_usage(debt):
    need(type(debt) is dict and set(debt)=={'build','control'} and all(integer(v)>=0 for v in debt.values()),
         'exact conservative parent residual debts')
    execution=dict(export=0,build=PHYSICAL['build']-debt['build'],candidate=PHYSICAL['candidate'],control=PHYSICAL['control']-debt['control'])
    source=dict(export=SOURCE['export'],build=SOURCE['build']-debt['build'],candidate=SOURCE['candidate'],control=SOURCE['control']-debt['control'])
    need(all(v>0 for v in source.values()) and execution['control']>FINAL_RECEIPT_RESERVE_BYTES,
         'positive residual child budgets including final receipt reserve')
    envelopes=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=execution['build'],
        candidate_bytes=execution['candidate'],control_evidence_bytes=execution['control'])
    return dict(execution_outside_usage=debt,execution_envelopes=execution,source_envelopes=source,envelopes=envelopes)


def forecast(clean,*,current_free,materialized_delta,open_unlinked_bytes):
    need(type(materialized_delta) is int,'signed actual materialization delta')
    inherited=clean['forecast'];need(set(inherited['gates'])=={'fresh','source','history','free','output','control','log'} and
         all(v is True for v in inherited['gates'].values()),'all inherited gates remain required')
    values=deepcopy(inherited['values']);old_fd=integer(clean['fd_observation']['bytes']);fd=integer(open_unlinked_bytes)
    need(values['projected_fresh_bytes']-old_fd==INHERITED_VALUES['projected_fresh_bytes'] and
         all(values[k]==v for k,v in INHERITED_VALUES.items() if k!='projected_fresh_bytes'),'full frozen reservations unchanged')
    for key in INHERITED_VALUES:values[key]+=CONTROL_GROWTH_BYTES
    values['projected_fresh_bytes']+=fd-old_fd
    values['projected_free_after_reserves_bytes']+=integer(current_free)-integer(clean['filesystem_free_bytes'])+materialized_delta-CONTROL_GROWTH_BYTES
    passed=old.gates(values,CAPS);passed.update({k:inherited['gates'][k] for k in ('output','control','log')})
    return dict(values=values,gates=passed,budget_blocks=sorted(k for k,v in passed.items() if not v),
        root_count=ROOT_COUNT,resource_caps=dict(CAPS),added_physical_bytes=CONTROL_GROWTH_BYTES,
        added_source_bytes=CONTROL_GROWTH_BYTES,added_history_bytes=CONTROL_GROWTH_BYTES,
        added_output_reserve_bytes=0,source_cap_delta_bytes=0,fresh_cap_delta_bytes=0,
        all_old_roots_and_reserves_retained=True,**dict.fromkeys(NOT_ADMITTED,False))


def materialized_bytes(pool,retained_roles,roles):
    # Candidate appears in old and current role maps; include it exactly once.
    return pool['current_bytes']+sum(r['bytes'] for r in retained_roles.values())+sum(roles[k]['bytes'] for k in old.NEW_RESOURCE_PATHS)


def collect(check=lambda:None,*,owner_started=None,finalization_only=False):
    need(type(finalization_only) is bool,'explicit resource phase')
    started=time.monotonic() if owner_started is None else owner_started
    base,anchors=frozen_basis(check);sources=current_sources(base,check);retained=verify_retained(base,check)
    bridge,_=old.frozen_basis(check);original,_=old.old.frozen_basis(check)
    tools,aliases=old.old.tools_now(original,check)
    need(exact(tools,bridge['tool_pins']) and exact(aliases,bridge['tool_aliases']),'all eleven original tools')
    fd=old.old.previous.previous.owned_open_unlinked([os.getpid()],check)
    pool=old.old.pool_check(check=check,open_unlinked_bytes=fd['bytes'],binary_registry=bridge['native_binary_registry'])
    older=old.old.scan_roles(check);roles=scan_accounting_roles(check);free=shutil.disk_usage(ROOT).free
    clean=base['clean_report']['resources'];origin=materialized_bytes(clean['native_pool'],clean['retained_role_usage'],clean['role_usage'])
    actual=materialized_bytes(pool,older,roles)
    ledger=forecast(clean,current_free=free,materialized_delta=actual-origin,open_unlinked_bytes=fd['bytes'])
    need(all(ledger['gates'].values()),'conserved complete retry resource gates')
    value=dict(schema=SCHEMA,status=STATUS,source_pins=sources,source_count=SOURCE_COUNT,source_closure_sha256=digest(sources),
        root_paths=complete_roots(base),roots=complete_roots(base),root_count=ROOT_COUNT,anchors=anchors,retained=retained,
        accounting_paths=dict(ACCOUNTING_PATHS),execution_paths=dict(PATHS),role_usage=roles,retained_role_usage=older,native_pool=pool,
        physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),external_envelope_bytes=EXTERNAL,
        forecast=ledger,filesystem_free_bytes=free,fd_observation=fd,materialized_delta_bytes=actual-origin,
        tool_pins=tools,tool_aliases=aliases,document_pin=pin(DOC,check),owner_started=started,
        budget=previous.Budget(started,worker=finalization_only,finalization_only=finalization_only).facts(),
        complete_build_admitted=False,**dict.fromkeys(NOT_ADMITTED,False))
    return validate_collected(value,base)


def validate_collected(value,base=None):
    expected_anchors=None
    if base is None:base,expected_anchors=frozen_basis()
    need(value.get('schema')==SCHEMA and value.get('status')==STATUS and value.get('source_count')==SOURCE_COUNT and
         value.get('root_count')==ROOT_COUNT and all(value.get(k) is False for k in (*NOT_ADMITTED,'complete_build_admitted')),
         'complete nonauthorizing retry ledger')
    validate_source_union(base['original_source_pins'],value['source_pins'])
    need(exact(value['source_pins'],base['source_pins']) and value['source_closure_sha256']==digest(value['source_pins']) and
         exact(value['root_paths'],complete_roots(base)) and exact(value['roots'],value['root_paths']) and
         exact(value['accounting_paths'],ACCOUNTING_PATHS) and exact(value['execution_paths'],PATHS) and
         exact(value['physical_envelopes'],PHYSICAL) and exact(value['source_envelopes'],SOURCE) and value['external_envelope_bytes']==EXTERNAL,
         'exact parent roots, execution children and unchanged envelopes')
    anchors=value['anchors']
    need(type(anchors) is dict and set(anchors)=={'bridge_pin','bridge_tool_pin','clean_report_pin','clean_tool_pin'} and
         anchors['bridge_pin']['path']==str(BASELINE) and anchors['bridge_tool_pin']['path']==str(BASELINE_TOOL) and
         exact(anchors['clean_report_pin'],base['clean_report_pin']) and exact(anchors['clean_tool_pin'],base['clean_tool_pin']) and
         (expected_anchors is None or exact(anchors,expected_anchors)),'exact actual immutable bridge anchors')
    roles=validate_roles(value['role_usage']);older=validate_roles(value['retained_role_usage'],old.old.PATHS,old.old.PHYSICAL,old.old.SOURCE)
    need(exact(roles['candidate'],older['candidate']),'shared candidate charged exactly once')
    pool=value['native_pool'];fd=integer(value['fd_observation']['bytes'])
    need(0<=integer(pool['current_source_bytes'])<=integer(pool['current_bytes'])<old.old.PHYSICAL_POOL_BYTES and
         pool['current_source_bytes']<old.old.SOURCE_POOL_BYTES and 0<=integer(pool['external_bytes'])<EXTERNAL and
         pool['full_pool_bytes']==old.old.PHYSICAL_POOL_BYTES and pool['full_source_pool_bytes']==old.old.SOURCE_POOL_BYTES and
         pool['external_full_bytes']==EXTERNAL and pool['old_pool_reused_bytes']==0 and pool['open_unlinked_bytes']==fd,
         'original native/external envelopes and open FD charge retained')
    clean=base['clean_report']['resources'];origin=materialized_bytes(clean['native_pool'],clean['retained_role_usage'],clean['role_usage'])
    delta=materialized_bytes(pool,older,roles)-origin
    need(type(value['materialized_delta_bytes']) is int and value['materialized_delta_bytes']==delta,'independent actual materialization credit')
    need(exact(value['tool_pins'],clean['tool_pins']) and exact(value['tool_aliases'],clean['tool_aliases']) and
         exact(value['retained']['original_retained'],clean['retained']) and
         value['retained']['old_root_count']==ROOT_COUNT and value['retained']['all_original_roots_and_reserves_retained'] is True and
         value['retained']['readonly_export_unchanged'] is True and value['retained']['failed_boundary_sha256']==digest(base['boundaries']),
         'unchanged failure boundary and tools')
    ledger=forecast(clean,current_free=value['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(value['forecast'],ledger) and all(ledger['gates'].values()),'complete independent conserved ledger')
    finishing=value['budget'].get('finalization_only');need(type(finishing) is bool,'explicit finalization flag')
    previous.validate_budget(value['budget'],worker=finishing,finalization_only=finishing);return value


validate_resources=validate_collected
full_resources=collect


def publish(path,value,check=lambda:None):
    path=Path(path);need(path.parent in (HERE,C) and path.parent.is_dir() and not os.path.lexists(path),'exclusive existing retry evidence directory')
    raw=previous.raw_json(value);data=gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw
    used=scan_accounting_roles(check)['control']['bytes']
    need(used+len(data)<PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES,'whole parent control preserves final receipt reserve')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return pin(path,check)
