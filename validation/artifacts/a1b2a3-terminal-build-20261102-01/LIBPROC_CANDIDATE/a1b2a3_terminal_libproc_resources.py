"""Explicit 296-source libproc candidate and conserved 225-root build proposal.

Candidate code and evidence stay inside the already charged old control root.
Four future roots are never created by this module. A passing forecast is not
build authorization. Original native evidence, failed build and 287 sources stay
immutable; the unused candidate reservation is carried forward exactly once.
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
sys.path[:0]=[str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_terminal_preparation_resources as old
import a1b2a3_terminal_build_preparation as original

need,exact,integer,pin,read,verify,digest=old.need,old.exact,old.integer,old.pin,old.read,old.verify,old.digest
identity,root_paths,gates=old.identity,old.root_paths,old.gates
MIB,GIB=2**20,2**30
EXTERNAL=old.EXTERNAL
OLD_C=original.C; OLD_BACKUP=original.BACKUP; DOC=old.DOC
C=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02'
BACKUP=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-backup-20261102-02'
PATHS=dict(export='/private/tmp/a1b2a3-terminal-libproc-export-20261102-02',
 build='/private/tmp/a1b2a3-terminal-libproc-build-20261102-02',
 candidate=old.PATHS['candidate'],control=str(C))
NEW_RESOURCE_PATHS={k:v for k,v in PATHS.items() if k!='candidate'}|dict(backup=str(BACKUP))
RESOURCE_PATHS=dict(PATHS,backup=str(BACKUP))
PHYSICAL=dict(export=32*MIB,build=512*MIB,candidate=96*MIB,control=5*MIB,backup=4*MIB)
SOURCE=dict(export=32*MIB,build=32*MIB,candidate=2*MIB,control=5*MIB,backup=4*MIB)
CAPS=PROPOSED=dict(fresh_bytes=9*GIB,source_bytes=591*MIB)
LIMITS=dict(original.LIMITS)
SOURCE_COUNT,OLD_SOURCE_COUNT,ROOT_COUNT=296,287,225
FINAL_RECEIPT_RESERVE_BYTES=128*1024
BASELINE=HERE/'CLEAN_287_BASELINE.json.gz'
BASELINE_TOOL=HERE/'CLEAN_287_BASELINE_TOOL_RETURN.json'
CLEAN_REPORT=HERE/'INHERITED_282_RESOURCES_002.json.gz'
CLEAN_TOOL=HERE/'INHERITED_282_RESOURCES_002_TOOL_RETURN.json'
BASELINE_SCHEMA='SPOT_TERMINAL_LIBPROC_RETAINED_287_BRIDGE_V1'
BASELINE_STATUS='PASS_RETAINED_287_BRIDGE_NO_BUILD'
CLEAN_STATUS='PASS_CLEAN_282_LIBPROC_BASELINE'
SCHEMA='SPOT_TERMINAL_LIBPROC_COMPLETE_RESOURCE_AUDIT_V1'
STATUS='PASS_LIBPROC_RESOURCES_READONLY_NOT_AUTHORIZATION'
NEW_SOURCE_NAMES=(
 'a1b2a3_terminal_libproc_resources.py','a1b2a3_terminal_libproc_preparation.py',
 'prefix_forward_terminal_libproc_supervisor.py','prefix_forward_terminal_libproc_worker.py',
 'a1b2a3_terminal_libproc_binding.py','a1b2a3_terminal_libproc_binding_resources.py',
 'test_prefix_forward_terminal_libproc_entry.py','test_a1b2a3_terminal_libproc_preparation.py',
 'test_a1b2a3_terminal_libproc_binding.py')
OBSERVER=OLD_C/'MONITOR_PROCESS_CANDIDATE.py'
OBSERVER_REPORT=OLD_C/'MONITOR_STUDY_V2_RESULT.json.gz'
OBSERVER_TOOL=OLD_C/'MONITOR_V2_STUDY_TOOL.json.gz'
OBSERVER_PLAN=OLD_C/'MONITOR_STUDY_V2_PLAN.json.gz'
OBSERVER_READBACK=OLD_C/'MONITOR_INDEPENDENT_READBACK.json.gz'
OBSERVER_SHAS={str(OBSERVER):'4e763c0d3e2e668d75e59482a235992de3f0ba9dbe3d33e5c6028d17dba80102',
 str(OBSERVER_REPORT):'0bcc70b81831e2252f68b38f5bef083a9b7dd5d1db9fe084ecaede113b8ba72d',
 str(OBSERVER_TOOL):'a6d89400c4135fb13ad6123565c1554facb757e597e038a3ad34b6c099f48028',
 str(OBSERVER_READBACK):'345e30d443eaa917771884f7b2d759ecfb5fec8865a3c22b875e70089bb91837'}
OLD_VALUES=dict(projected_fresh_bytes=8982200538,projected_source_bytes=541064842,
 projected_history_bytes=56591049473)
NOT_ADMITTED=('execution_admitted','transport_authorized','transport_started')


def complete_roots(base):
    inherited=root_paths(base['root_paths'],221)
    need(PATHS['candidate'] in inherited,'original candidate reservation retained')
    return root_paths([*inherited,*NEW_RESOURCE_PATHS.values()],ROOT_COUNT)


def forecast(old_values,*,inherited_gates,current_free=None,baseline_free=None,materialized_delta=0,
             open_unlinked_delta=0):
    """553 MiB physical + 73 MiB source; no second candidate/native/output reserve."""
    need(type(materialized_delta) is int and type(open_unlinked_delta) is int,'exact signed byte deltas')
    need(type(inherited_gates) is dict and set(inherited_gates)=={'fresh','source','history','free','output','control','log'} and
         all(v is True for v in inherited_gates.values()),'all actual inherited resource gates passed')
    values=deepcopy(old_values)
    for key,wanted in OLD_VALUES.items():need(values[key]==wanted,'complete inherited ledger '+key)
    added_physical=sum(PHYSICAL[k] for k in NEW_RESOURCE_PATHS)
    added_source=sum(SOURCE[k] for k in NEW_RESOURCE_PATHS)
    sr=CAPS['source_bytes']-old.CAPS['source_bytes']
    fr=CAPS['fresh_bytes']-old.CAPS['fresh_bytes']
    values['projected_fresh_bytes']+=added_physical+sr+open_unlinked_delta
    values['projected_source_bytes']+=added_source
    values['projected_history_bytes']+=added_physical+sr+fr
    values['projected_free_after_reserves_bytes']-=added_physical+sr+fr
    if current_free is not None:
        need(baseline_free is not None,'actual baseline free observation required')
        values['projected_free_after_reserves_bytes']+=integer(current_free)-integer(baseline_free)+materialized_delta
    passed=gates(values,CAPS)
    passed.update({k:inherited_gates[k] for k in ('output','control','log')})
    return dict(values=values,gates=passed,budget_blocks=sorted(k for k,v in passed.items() if not v),
        root_count=ROOT_COUNT,resource_caps=dict(CAPS),added_physical_bytes=added_physical,
        added_source_bytes=added_source,source_cap_delta_bytes=sr,fresh_cap_delta_bytes=fr,
        reused_candidate_reserve_bytes=PHYSICAL['candidate'],added_native_reserve_bytes=0,
        added_output_reserve_bytes=0,all_old_roots_and_reserves_retained=True,
        **dict.fromkeys(NOT_ADMITTED,False))


def validate_source_union(old_sources,sources,*,modules=None):
    new={str(HERE/name) for name in NEW_SOURCE_NAMES}
    need(type(old_sources) is dict and len(old_sources)==OLD_SOURCE_COUNT,'exact frozen287 sources')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and set(sources)==set(old_sources)|new and
         all(exact(sources[n],p) for n,p in old_sources.items()) and
         all(n==p.get('path') for n,p in sources.items()),'unchanged mixed287 plus explicit nine Python files')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        path=getattr(module,'__file__',None)
        if path:
            path=Path(path).absolute()
            if path.is_relative_to(ROOT) and path.suffix=='.py':
                need(str(path) in sources,'undeclared project import: '+str(path))
    return sources


def candidate_sources(check=lambda:None):
    rows={str(HERE/name):pin(HERE/name,check) for name in NEW_SOURCE_NAMES}
    need(sum(p['size_bytes'] for p in rows.values())<MIB,'bounded nine-source implementation')
    return rows


def tree(root,check=lambda:None,*,exclude=None):
    """Metadata freeze includes empty directories and never follows aliases."""
    root=Path(root)
    if not os.path.lexists(root):return dict(state='ABSENT')
    need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'canonical retained role')
    rows=[];total=count=0
    def onerror(error):raise error
    for folder,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
        check()
        folder=Path(folder)
        for name in tuple(dirs):
            path=folder/name
            need(stat.S_ISDIR(path.lstat().st_mode),'retained role directory alias')
            if path==exclude:dirs.remove(name)
        info=folder.lstat();rows.append([str(folder.relative_to(root)),*identity(info)])
        for name in sorted(files):
            path=folder/name;info=path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'retained role ordinary single-link file')
            count+=1;total+=info.st_size;rows.append([str(path.relative_to(root)),*identity(info)])
    for row in rows:
        need(list(identity((root/row[0]).lstat()))==list(row[1:]),'retained metadata changed during scan')
    return dict(state='PRESENT',files=count,bytes=total,metadata_sha256=digest(sorted(rows)))


def control_files(check=lambda:None):
    rows={};directories={}
    def onerror(error):raise error
    for folder,dirs,files in os.walk(OLD_C,followlinks=False,onerror=onerror):
        check();folder=Path(folder);directories[str(folder)]=identity(folder.lstat())
        for name in tuple(dirs):
            path=folder/name;need(stat.S_ISDIR(path.lstat().st_mode),'control directory alias')
            if path==HERE:dirs.remove(name)
        for name in files:rows[str(folder/name)]=pin(folder/name,check)
    return rows,directories


def observer_evidence(check=lambda:None):
    plan,pp=read(OBSERVER_PLAN,check);report,rp=read(OBSERVER_REPORT,check)
    tool,tp=read(OBSERVER_TOOL,check);independent,ip=read(OBSERVER_READBACK,check)
    op=pin(OBSERVER,check)
    for p in (rp,tp,ip,op):need(p['sha256']==OBSERVER_SHAS[p['path']],'fixed actual observer evidence')
    end=original.strict_terminal(tool,rp,'PASS_MONITOR_AND_OBJECT_ABBA')
    need(report['status']=='PASS_MONITOR_AND_OBJECT_ABBA' and report['failure'] is None and
         report['all_children_reaped'] is True and report['source_count']==plan['source_count']==287 and
         report['source_pins_unchanged'] is True and report['retained_failure_trees_unchanged'] is True and
         report['full_build_started'] is False and report['transport_started'] is False,
         'actual bounded observer study is not a complete build')
    need(exact(report['plan_pin'],pp) and len(plan['source_pins'])==287 and
         digest(plan['source_pins'])==plan['source_closure_sha256'],'frozen actual287 study closure')
    objects=report['objects']
    need(len(objects)==4 and len({p['path'] for p in objects})==4 and
         len({(p['size_bytes'],p['sha256']) for p in objects})==1,'four exact ABBA object bytes')
    for p in objects:verify(p,check)
    commands=report['commands'];need(len(commands)==5,'stable-tree plus four compiler commands')
    for row in commands:
        need(type(row['raw_status']) is int and row['raw_status']==0 and row['returncode']==0 and
             row['exit_status_observed'] is True and row['cleanup']['cleanup_complete'] is True and
             row.get('error') is None and 0<=row['seconds']<20,'actual successful raw wait and independent cleanup')
    need(report['peak_process_tree_bytes']<512*MIB and 0<report['elapsed_seconds']<300 and
         report['peak_open_unlinked_bytes']>=0 and report['stable_comparisons'],'bounded actual study with stable tree comparisons')
    return dict(source_pins=plan['source_pins'],observer_source_pin=op,observer_qualification_pin=rp,
        observer_qualification_tool_pin=tp,observer_plan_pin=pp,observer_readback_pin=ip,
        object_pins=objects,actual_terminal=end)


def validate_bridge(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False,'actual no-build bridge')
    report=value['clean_report'];need(report['source_count']==282 and report['root_count']==221 and
         report['status']=='PASS_COMPLETE_RESOURCES_READONLY' and all(report['forecast']['gates'].values()),'original clean282 collector scope')
    for key,wanted in OLD_VALUES.items():need(report['forecast']['values'][key]==wanted,'unchanged full old budget')
    need(exact(report['root_paths'],value['root_paths']) and len(value['source_pins'])==287 and
         all(exact(value['source_pins'][n],p) for n,p in report['source_pins'].items()) and
         value['source_closure_sha256']==digest(value['source_pins']),'old282 plus actual five retained study sources')
    study_names={'MONITOR_PROCESS_CANDIDATE.py','TEST_MONITOR_PROCESS_CANDIDATE.py','MONITOR_STUDY_RUNNER.py',
        'MONITOR_STUDY_RUNNER_V2.py','TEST_MONITOR_STUDY_V2.py'}
    need(set(value['source_pins'])-set(report['source_pins'])=={str(OLD_C/n) for n in study_names},
         'exact retained five study sources')
    need(value['clean_report_pin']['path']==str(CLEAN_REPORT) and value['clean_tool_pin']['path']==str(CLEAN_TOOL),
         'fixed actual clean report and terminal paths')
    complete_roots(value)
    need(set(value['candidate_source_pins'])=={str(HERE/n) for n in NEW_SOURCE_NAMES},'all nine explicit candidate source paths')
    for p in (*value['source_pins'].values(),*value['candidate_source_pins'].values()):verify(p,check)
    original.validate_budget(value['budget'])
    return value


def publish(path,value,check=lambda:None):
    path=Path(path)
    need(path.parent==HERE and not os.path.lexists(path),'exclusive candidate-only publication')
    data=gzip.compress(original.raw_json(value),mtime=0) if path.suffix=='.gz' else original.raw_json(value)
    usage=old.scan_roles(check)['control']['bytes']
    need(usage+len(data)<5*MIB-FINAL_RECEIPT_RESERVE_BYTES,'original control source/physical full envelope')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return pin(path,check)


def capture_bridge(check=lambda:None,*,owner_started):
    """Root first captures clean old282 report/actual tool, then imports this module."""
    report,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    end=original.strict_terminal(tool,rp,CLEAN_STATUS)
    need(end['source_count']==282 and end['root_count']==221,'actual clean282/221 terminal')
    original.validate_budget(end['budget'])
    need(end['budget']['elapsed_seconds']>=report['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=report['budget']['peak_rss_bytes'],'terminal includes publication budget')
    study=observer_evidence(check);native,np=read(original.BASELINE,check)
    control,dirs=control_files(check)
    fixed={name:tree(name,check) for name in (str(old.C),old.PATHS['export'],old.PATHS['build'])}
    backup_inventory=old.previous.inventory(OLD_BACKUP,check)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report=report,clean_report_pin=rp,clean_tool_pin=tp,
        source_pins=study['source_pins'],source_closure_sha256=digest(study['source_pins']),candidate_source_pins=candidate_sources(check),
        root_paths=report['root_paths'],retained=report['retained'],retained_roots=fixed,backup_inventory=backup_inventory,
        native_inventory=native['native_inventory'],native_directory_identity=native['native_directory_identity'],
        native_binary_registry=native['native_binary_registry'],original_baseline_pin=np,
        control_inventory=control,control_directories=dirs,document_pin=pin(DOC,check),
        tool_pins=report['tool_pins'],tool_aliases=report['tool_aliases'],observer_evidence=study,
        compiler_started=False,transport_started=False,owner_started=owner_started,budget=original.Budget(owner_started).facts())
    validate_bridge(value,check)
    return publish(BASELINE,value,check),value


def frozen_basis(check=lambda:None):
    base,bp=read(BASELINE,check);validate_bridge(base,check)
    report,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    need(exact(report,base['clean_report']) and exact(rp,base['clean_report_pin']) and
         exact(tp,base['clean_tool_pin']),'original clean report and actual terminal unchanged')
    end=original.strict_terminal(tool,rp,CLEAN_STATUS)
    need(end['source_count']==282 and end['root_count']==221,'actual original scope')
    actual,ap=read(BASELINE_TOOL,check)
    terminal=original.strict_terminal(actual,bp,BASELINE_STATUS)
    need(terminal['source_count']==SOURCE_COUNT and terminal['root_count']==221 and
         terminal['complete_root_count']==ROOT_COUNT,'actual complete bridge publication')
    original.validate_budget(terminal['budget'])
    need(terminal['budget']['elapsed_seconds']>=base['budget']['elapsed_seconds'] and
         terminal['budget']['peak_rss_bytes']>=base['budget']['peak_rss_bytes'],'bridge terminal includes publication')
    return base,dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=rp,clean_tool_pin=tp)


def current_sources(base=None,check=lambda:None):
    if base is None:base,_=frozen_basis(check)
    rows=dict(base['source_pins']);rows.update(candidate_sources(check))
    need(exact({str(HERE/n):rows[str(HERE/n)] for n in NEW_SOURCE_NAMES},base['candidate_source_pins']),
         'candidate source changed since explicit bridge')
    for p in rows.values():verify(p,check)
    return validate_source_union(base['source_pins'],rows)


def verify_retained(base,check=lambda:None):
    original_base,_=old.frozen_basis(check)
    retained=old.verify_retained(original_base,check)
    need(exact(retained,base['retained']),'all original215 roots and source evidence unchanged')
    for name,expected in base['retained_roots'].items():need(exact(tree(name,check),expected),'retained native/failed tree changed: '+name)
    for expected in base['backup_inventory'].values():verify(expected,check)
    control,dirs=control_files(check)
    need(exact(control,base['control_inventory']) and exact(dirs,base['control_directories']),
         'old control outside sole candidate directory remains frozen')
    old.binary_exemptions(base['native_inventory'],base['native_binary_registry'],check)
    return dict(old_root_count=221,old215=retained,retained_metadata_sha256=digest(base['retained_roots']),
        old_control_inventory_sha256=digest(control),all_original_roots_and_reserves_retained=True)


def scan_roles(check=lambda:None):
    io=old.historical.historical.old.previous;result={}
    for role,name in RESOURCE_PATHS.items():
        root=Path(name);total=source=count=0
        if os.path.lexists(root):
            need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'canonical new build role')
            def onerror(error):raise error
            for folder,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
                check()
                for d in dirs:need(stat.S_ISDIR((Path(folder)/d).lstat().st_mode),'new role directory alias')
                for n in files:
                    path=Path(folder)/n;info=path.lstat()
                    need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'ordinary new role file')
                    size=info.st_size;total+=size;source+=size;count+=1;rel=str(path.relative_to(root))
                    eligible=(role=='candidate' and rel in io.frozen.RUNTIME_NAMES) or (role=='build' and
                        (path.suffix in ('.o','.a') or rel.startswith('runtime/') and rel[8:] in io.frozen.RUNTIME_NAMES))
                    if eligible and io.binary_content(path):source-=size
                    need(identity(path.lstat())==identity(info),'new role changed during classification')
        need(total<PHYSICAL[role] and source<SOURCE[role],'complete new role envelope: '+role)
        result[role]=dict(path=name,bytes=total,source_bytes=source,files=count)
    return result


def collect(check=lambda:None,*,owner_started=None,finalization_only=False):
    need(type(finalization_only) is bool,'explicit resource finalization phase')
    started=time.monotonic() if owner_started is None else owner_started
    base,anchors=frozen_basis(check);sources=current_sources(base,check);retained=verify_retained(base,check)
    original_base,_=old.frozen_basis(check);tools,aliases=old.tools_now(original_base,check)
    need(exact(tools,base['tool_pins']) and exact(aliases,base['tool_aliases']),'original eleven tools and aliases')
    fd=old.previous.previous.owned_open_unlinked([os.getpid()],check)
    pool=old.pool_check(check=check,open_unlinked_bytes=fd['bytes'],binary_registry=base['native_binary_registry'])
    old_roles=old.scan_roles(check);roles=scan_roles(check);free=shutil.disk_usage(ROOT).free
    clean=base['clean_report']
    origin=clean['native_pool']['current_bytes']+sum(r['bytes'] for r in clean['role_usage'].values())
    actual=pool['current_bytes']+sum(r['bytes'] for r in old_roles.values())+sum(roles[k]['bytes'] for k in NEW_RESOURCE_PATHS)
    ledger=forecast(clean['forecast']['values'],inherited_gates=clean['forecast']['gates'],current_free=free,baseline_free=clean['filesystem_free_bytes'],
        materialized_delta=actual-origin,open_unlinked_delta=fd['bytes']-clean['fd_observation']['bytes'])
    need(all(ledger['gates'].values()),'complete conservative new proposal gates')
    return dict(schema=SCHEMA,status=STATUS,source_pins=sources,source_count=SOURCE_COUNT,source_closure_sha256=digest(sources),
        roots=complete_roots(base),root_paths=complete_roots(base),root_count=ROOT_COUNT,anchors=anchors,
        retained=retained,native_pool=pool,retained_role_usage=old_roles,role_usage=roles,
        physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),new_resource_paths=dict(NEW_RESOURCE_PATHS),
        candidate_implementation_charged_to_old_control=True,external_envelope_bytes=old.EXTERNAL,
        forecast=ledger,filesystem_free_bytes=free,fd_observation=fd,materialized_delta_bytes=actual-origin,
        tool_pins=tools,tool_aliases=aliases,document_pin=pin(DOC,check),owner_started=started,
        budget=original.Budget(started,worker=finalization_only,finalization_only=finalization_only).facts(),
        complete_build_admitted=False,**dict.fromkeys(NOT_ADMITTED,False))


full_resources=collect


def validate_resources(value,base=None):
    expected_anchors=None
    if base is None:base,expected_anchors=frozen_basis()
    need(value.get('schema')==SCHEMA and value.get('status')==STATUS and value.get('source_count')==SOURCE_COUNT and
         value.get('root_count')==ROOT_COUNT and all(value.get(k) is False for k in NOT_ADMITTED), 'complete non-authorizing read-only report')
    validate_source_union(base['source_pins'],value['source_pins'])
    need(value['source_closure_sha256']==digest(value['source_pins']) and exact(value['root_paths'],complete_roots(base)) and
         exact(value['roots'],value['root_paths']) and exact(value['physical_envelopes'],PHYSICAL) and
         exact(value['source_envelopes'],SOURCE) and exact(value['new_resource_paths'],NEW_RESOURCE_PATHS) and
         value['external_envelope_bytes']==old.EXTERNAL and value['candidate_implementation_charged_to_old_control'] is True,
         'explicit complete root/source/envelope scope')
    need(exact({str(HERE/n):value['source_pins'][str(HERE/n)] for n in NEW_SOURCE_NAMES},base['candidate_source_pins']),
         'source union uses exact bridged nine source identities')
    anchors=value['anchors']
    need(set(anchors)=={'bridge_pin','bridge_tool_pin','clean_report_pin','clean_tool_pin'} and
         anchors['bridge_pin']['path']==str(BASELINE) and anchors['bridge_tool_pin']['path']==str(BASELINE_TOOL) and
         exact(anchors['clean_report_pin'],base['clean_report_pin']) and exact(anchors['clean_tool_pin'],base['clean_tool_pin']) and
         (expected_anchors is None or exact(anchors,expected_anchors)),'complete current actual bridge anchors')
    roles,retained_roles=value['role_usage'],value['retained_role_usage']
    for rows,paths,physical,source in ((roles,RESOURCE_PATHS,PHYSICAL,SOURCE),(retained_roles,old.PATHS,old.PHYSICAL,old.SOURCE)):
        need(type(rows) is dict and set(rows)==set(paths),'complete exact role accounting')
        for role,row in rows.items():
            need(row['path']==paths[role] and 0<=integer(row['source_bytes'])<=integer(row['bytes'])<physical[role] and
                 row['source_bytes']<source[role] and integer(row['files'])>=0,'complete ordinary role bound: '+role)
    need(exact(roles['candidate'],retained_roles['candidate']),'one shared original candidate inventory')
    pool=value['native_pool']
    need(0<=integer(pool['current_source_bytes'])<=integer(pool['current_bytes'])<old.PHYSICAL_POOL_BYTES and
         pool['current_source_bytes']<old.SOURCE_POOL_BYTES and 0<=integer(pool['external_bytes'])<old.EXTERNAL and
         pool['full_pool_bytes']==old.PHYSICAL_POOL_BYTES and pool['full_source_pool_bytes']==old.SOURCE_POOL_BYTES and
         pool['external_full_bytes']==old.EXTERNAL and pool['old_pool_reused_bytes']==0,'complete retained native and external source envelopes')
    need(exact(value['tool_pins'],base['tool_pins']) and exact(value['tool_aliases'],base['tool_aliases']) and
         value['retained']['old_root_count']==221 and value['retained']['all_original_roots_and_reserves_retained'] is True,
         'retained boundary and all pinned tool identities')
    clean=base['clean_report']
    origin=clean['native_pool']['current_bytes']+sum(r['bytes'] for r in clean['role_usage'].values())
    actual=pool['current_bytes']+sum(r['bytes'] for r in retained_roles.values())+sum(roles[k]['bytes'] for k in NEW_RESOURCE_PATHS)
    need(type(value['materialized_delta_bytes']) is int and value['materialized_delta_bytes']==actual-origin,
         'free credit independently reconstructed; candidate never credited twice')
    fd=integer(value['fd_observation']['bytes'])
    need(pool['open_unlinked_bytes']==fd,'complete currently owned unlinked files charged once')
    expected=forecast(clean['forecast']['values'],inherited_gates=clean['forecast']['gates'],current_free=value['filesystem_free_bytes'],baseline_free=clean['filesystem_free_bytes'],
        materialized_delta=actual-origin,open_unlinked_delta=fd-clean['fd_observation']['bytes'])
    need(exact(expected,value['forecast']) and all(expected['gates'].values()),'independently reproduced complete forecast')
    finishing=value['budget'].get('finalization_only')
    need(type(finishing) is bool,'exact resource finalization flag')
    original.validate_budget(value['budget'],worker=finishing,finalization_only=finishing);return value


validate_collected=validate_resources
