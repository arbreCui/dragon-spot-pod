"""Complete retained225 plus fresh W/C/B accounting; no execution authority.

Old334 was measured in its own interpreter. Its four later offline sources and
these ten implementation files form an explicit348 closure, including imports.
No old dynamic collector is called with a different source population.
"""
from __future__ import annotations
from copy import deepcopy
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import stat
import sys
import time

HERE=Path(__file__).resolve().parent
C=HERE.parent;ROOT=C.parents[2]
INHERITED_C=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02'
R3=INHERITED_C/'REBUILD_CANDIDATE_V3'
Q=INHERITED_C/'REBUILD_02/CHURN_CANDIDATE'
sys.path[:0]=[str(HERE),str(R3),str(Q),str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_terminal_retry_resources as inherited

old,previous=inherited.old,inherited.previous
need,exact,pin,read,verify,digest,integer=inherited.need,inherited.exact,inherited.pin,inherited.read,inherited.verify,inherited.digest,inherited.integer
identity=old.identity
snapshot,validate_snapshot=inherited.snapshot,inherited.validate_snapshot
verify_pin_tree=inherited.verify_pin_tree
MIB,GIB=2**20,2**30
DOC=inherited.DOC
BACKUP=ROOT/'validation/artifacts/a1b2a3-terminal-churn-backup-20261102-03'
PATHS=dict(export=inherited.PATHS['export'],build='/private/tmp/a1b2a3-terminal-churn-build-20261102-03',
           candidate=inherited.PATHS['candidate'],control=str(C))
EXECUTION_PATHS=dict(PATHS)
RESOURCE_PATHS=ACCOUNTING_PATHS=dict(PATHS,backup=str(BACKUP))
NEW_RESOURCE_PATHS={role:RESOURCE_PATHS[role] for role in ('build','control','backup')}
EXPORT_MANIFEST=Path(PATHS['export'])/'runtime/a1b2a3/source_manifest.json'
PHYSICAL=dict(export=32*MIB,build=512*MIB,candidate=96*MIB,control=7*MIB,backup=4*MIB)
SOURCE=dict(export=32*MIB,build=32*MIB,candidate=2*MIB,control=7*MIB,backup=4*MIB)
CAPS=dict(fresh_bytes=77*2**27,source_bytes=640*MIB)
REFERENCE_CAPS=dict(inherited.CAPS)
LIMITS=dict(inherited.LIMITS)
EXTERNAL=inherited.EXTERNAL
SOURCE_COUNT,OLD_SOURCE_COUNT,LEGACY_SOURCE_COUNT=348,338,334
ROOT_COUNT,OLD_ROOT_COUNT=228,225
FINAL_RECEIPT_RESERVE_BYTES=256*1024
NEW_SOURCE_NAMES=('a1b2a3_terminal_churn_resources.py','a1b2a3_terminal_churn_preparation.py',
 'prefix_forward_terminal_churn_supervisor.py','prefix_forward_terminal_churn_worker.py',
 'a1b2a3_terminal_churn_binding.py','a1b2a3_terminal_churn_binding_resources.py',
 'process_churn_native_validation.py','test_prefix_forward_terminal_churn_entry.py',
 'test_a1b2a3_terminal_churn_preparation.py','test_a1b2a3_terminal_churn_binding.py')
CHURN_SOURCE_NAMES=('process_churn_observer.py','test_process_churn_observer.py',
                    'process_churn_evidence.py','test_process_churn_evidence.py')
CLEAN_REPORT=C/'CLEAN_338_BASE.json.gz'
CLEAN_TOOL=C/'CLEAN_338_BASE_TOOL_RETURN.json'
CLEAN_SHA='fcdd9f12377e898e6fa777a961a420ea14948662e450fd28b01ee5adc6217d96'
CLEAN_SCHEMA='SPOT_TERMINAL_CHURN_CLEAN338_BASE_V1'
CLEAN_STATUS='PASS_CLEAN338_INHERITED_225_NO_BUILD'
BASELINE=C/'RETRY_BASELINE.json.gz'
BASELINE_TOOL=C/'RETRY_BASELINE_TOOL_RETURN.json'
BASELINE_SCHEMA='SPOT_TERMINAL_CHURN_RETAINED_228_BASELINE_V1'
BASELINE_STATUS='PASS_RETAINED_228_CHURN_BASELINE_NO_BUILD'
SCHEMA='SPOT_TERMINAL_CHURN_COMPLETE_RESOURCE_AUDIT_V1'
STATUS='PASS_CHURN_RESOURCES_READONLY_NOT_AUTHORIZATION'
NOT_ADMITTED=('execution_admitted','transport_authorized','transport_started')
INHERITED_VALUES=dict(projected_fresh_bytes=9640706266,projected_source_bytes=619708042,
                      projected_history_bytes=57920643841)
FIXED_VALUES=dict(projected_fresh_bytes=10240491738,projected_source_bytes=664796810,
                  projected_history_bytes=59191517953)


def new_source_paths():return {str(HERE/name) for name in NEW_SOURCE_NAMES}


def validate_source_union(original,sources,*,modules=None):
    need(type(original) is dict and len(original)==OLD_SOURCE_COUNT,'exact frozen338 sources')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and set(sources)==set(original)|new_source_paths() and
         all(exact(sources[n],p) for n,p in original.items()) and all(n==p.get('path') for n,p in sources.items()),
         'unchanged mixed338 plus ten explicitly declared implementation files')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name=getattr(module,'__file__',None)
        if name:
            path=Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix=='.py':need(str(path) in sources,'undeclared project import: '+str(path))
    return sources


def candidate_sources(check=lambda:None):return {name:pin(name,check) for name in sorted(new_source_paths())}


def current_sources(base=None,check=lambda:None):
    if base is None:base,_=frozen_basis(check)
    sources=dict(base['original_source_pins']);sources.update(candidate_sources(check))
    need(exact(sources,base['source_pins']),'new348 source identity changed')
    for item in sources.values():verify(item,check)
    return validate_source_union(base['original_source_pins'],sources)


def complete_roots(base):
    roots=old.root_paths(base['clean_report']['old_resources']['root_paths'],OLD_ROOT_COUNT)
    need(PATHS['export'] in roots and PATHS['candidate'] in roots,'read-only export and candidate already reserved')
    need(not set(NEW_RESOURCE_PATHS.values())&set(roots),'new W/C/B must not replace old roots')
    return old.root_paths([*roots,*NEW_RESOURCE_PATHS.values()],ROOT_COUNT)


def validate_roles(rows,paths=ACCOUNTING_PATHS,physical=PHYSICAL,source=SOURCE):
    return inherited.validate_roles(rows,paths,physical,source)


def validate_document_archive(value,check=lambda:None):
    need(type(value) is dict and set(value)=={'document_pin','archive_pin','all_original_bytes_verified'} and
         value['all_original_bytes_verified'] is True,'complete original document archival proof')
    doc=value['document_pin'];archive=value['archive_pin']
    need(type(doc) is dict and set(doc)=={'path','sha256','size_bytes','identity'} and doc['path']==str(DOC) and
         0<=integer(doc['size_bytes'])<2*MIB and len(doc['sha256'])==64 and
         all(c in '0123456789abcdef' for c in doc['sha256']) and len(doc['identity'])==7 and
         doc['identity'][3]==1 and doc['identity'][4]==doc['size_bytes'] and stat.S_ISREG(doc['identity'][2]),
         'historical document ordinary identity; no live document dependency')
    need(archive['path']==str(BACKUP/'INHERITED_DOCUMENT.md.gz') and 0<integer(archive['size_bytes'])<2*MIB,
         'fixed bounded inherited document archive')
    verify(archive,check);check()
    with gzip.open(archive['path'],'rb') as stream:raw=stream.read(2*MIB)
    need(len(raw)==doc['size_bytes'] and hashlib.sha256(raw).hexdigest()==doc['sha256'],'exact inherited document bytes')
    verify(archive,check);return value


def validate_recorded_old_resources(report,basis):
    """Pure old334 arithmetic, without invoking its import-sensitive gate."""
    need(report['schema']==inherited.SCHEMA and report['status']==inherited.STATUS and
         report['source_count']==LEGACY_SOURCE_COUNT and report['root_count']==OLD_ROOT_COUNT and
         len(report['source_pins'])==LEGACY_SOURCE_COUNT and exact(report['source_pins'],basis['source_pins']) and
         report['source_closure_sha256']==digest(report['source_pins']) and
         exact(report['root_paths'],inherited.complete_roots(basis)) and exact(report['roots'],report['root_paths']),
         'complete saved old334/225 scope')
    need(exact(report['accounting_paths'],inherited.ACCOUNTING_PATHS) and exact(report['execution_paths'],inherited.PATHS) and
         exact(report['physical_envelopes'],inherited.PHYSICAL) and exact(report['source_envelopes'],inherited.SOURCE) and
         report['external_envelope_bytes']==EXTERNAL and all(report.get(k) is False for k in (*NOT_ADMITTED,'complete_build_admitted')),
         'all original role allocations and non-admission flags')
    roles=validate_roles(report['role_usage'],inherited.ACCOUNTING_PATHS,inherited.PHYSICAL,inherited.SOURCE)
    ancestor=validate_roles(report['retained_role_usage'],old.old.PATHS,old.old.PHYSICAL,old.old.SOURCE)
    need(exact(roles['candidate'],ancestor['candidate']),'old candidate counted once')
    clean=basis['clean_report']['resources'];pool=report['native_pool'];fd=integer(report['fd_observation']['bytes'])
    validate_pool(pool,fd)
    delta=inherited.materialized_bytes(pool,ancestor,roles)-inherited.materialized_bytes(clean['native_pool'],clean['retained_role_usage'],clean['role_usage'])
    need(type(report['materialized_delta_bytes']) is int and report['materialized_delta_bytes']==delta,'saved original materialization')
    ledger=inherited.forecast(clean,current_free=report['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(report['forecast'],ledger) and all(v is True for v in ledger['gates'].values()) and
         exact(report['tool_pins'],clean['tool_pins']) and exact(report['tool_aliases'],clean['tool_aliases']) and
         exact(report['retained']['original_retained'],clean['retained']) and
         report['retained']['failed_boundary_sha256']==digest(basis['boundaries']) and
         report['retained']['old_root_count']==OLD_ROOT_COUNT and
         report['retained']['all_original_roots_and_reserves_retained'] is True and report['retained']['readonly_export_unchanged'] is True,
         'saved independent original ledger, tools and preservation boundary')
    previous.validate_budget(report['budget']);return report


def validate_pool(pool,fd):
    need(0<=integer(pool['current_source_bytes'])<=integer(pool['current_bytes'])<old.old.PHYSICAL_POOL_BYTES and
         pool['current_source_bytes']<old.old.SOURCE_POOL_BYTES and 0<=integer(pool['external_bytes'])<EXTERNAL and
         pool['full_pool_bytes']==old.old.PHYSICAL_POOL_BYTES and pool['full_source_pool_bytes']==old.old.SOURCE_POOL_BYTES and
         pool['external_full_bytes']==EXTERNAL and pool['old_pool_reused_bytes']==0 and pool['open_unlinked_bytes']==fd,
         'full existing native16/4 and external1 reserves, including owned unlinked bytes')
    return pool


def validate_clean(value,check=lambda:None):
    need(value.get('schema')==CLEAN_SCHEMA and value.get('status')==CLEAN_STATUS and value['source_count']==OLD_SOURCE_COUNT and
         all(value.get(k) is False for k in ('compiler_started','transport_started','initialization_started')),
         'actual clean338 retained225 without starting work')
    report=validate_recorded_old_resources(value['old_resources'],value['old_frozen_basis'])
    sources=value['source_pins'];prior=value['old_source_pins'];churn=value['churn_source_pins']
    need(exact(prior,report['source_pins']) and set(churn)=={str(Q/n) for n in CHURN_SOURCE_NAMES} and
         len(sources)==OLD_SOURCE_COUNT and exact(sources,dict(prior,**churn)) and
         value['source_closure_sha256']==digest(sources),'explicit old334 plus four frozen churn sources')
    for name,item in sources.items():need(name==item['path'],'source pin name');verify(item,check)
    for name,item in value['old_anchors'].items():verify(item,check)
    need(exact(value['old_anchors'],report['anchors']),'original actual bridge anchors')
    old_basis,bp=read(value['old_anchors']['bridge_pin']['path'],check)
    need(exact(old_basis,value['old_frozen_basis']) and exact(bp,value['old_anchors']['bridge_pin']),'old334 bridge remains byte exact')
    validate_snapshots_shape(value['retained_snapshots'])
    validate_document_archive(value['document_archive'],check)
    need(exact(value['approved_caps'],CAPS) and exact(value['limits'],LIMITS) and
         value['user_statement']=='approved 9.625 GiB/640 MiB, continue build and read-only admission','exact user scope and unchanged limits')
    for key in ('proposal_pin','failed_build_pin','failed_build_tool_pin','closeout_pin','closeout_tool_pin','pure338_pin'):
        verify(value[key],check)
    gate,gp=read(value['failed_build_pin']['path'],check);tool,tp=read(value['failed_build_tool_pin']['path'],check)
    need(exact(gp,value['failed_build_pin']) and exact(tp,value['failed_build_tool_pin']) and
         gp['path']==str(inherited.C/'BUILD_GATE.json.gz') and tp['path']==str(inherited.C/'BUILD_TOOL_RETURN.json') and
         exact(gate['source_pins'],prior),'actual consumed failed334 build')
    inherited.failed_terminal(tool,gp,gate)
    need(type(value['inherited_qualification']) is dict and value['inherited_qualification'] and
         type(value['historical_qualifications']) is dict and value['historical_qualifications'],'original actual qualifications retained')
    previous.validate_budget(value['budget']);return value


def load_clean(check=lambda:None):
    value,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    need(rp['sha256']==CLEAN_SHA,'fixed actual clean338 report')
    validate_clean(value,check);end=previous.strict_terminal(tool,rp,CLEAN_STATUS);previous.validate_budget(end['budget'])
    need(end['source_count']==OLD_SOURCE_COUNT and end['old_root_count']==OLD_ROOT_COUNT and
         exact(end['old_budget'],value['old_resources']['forecast']['values']) and exact(end['document_archive'],value['document_archive']) and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'actual clean publication and resource budget')
    return value,rp,tp


def validate_snapshots_shape(rows):
    need(type(rows) is dict and set(rows)=={'export','build','control','backup'},'four original immutable role snapshots')
    for role,row in rows.items():
        need(row['root']==inherited.ACCOUNTING_PATHS[role] and row['mutable_children']==[] and row['append_only'] is False and
             type(row['files']) is dict and type(row['directories']) is dict and '.' in row['directories'],
             'no mutable holes or historical substitutions in '+role)
        for name,item in row['files'].items():need(item['path']==str(Path(row['root'])/name),'snapshot member path')
    return rows


def capture_failure_boundary(check=lambda:None,*,owner_started):
    clean,rp,tp=load_clean(check)
    need(not os.path.lexists(PATHS['build']) and not os.path.lexists(PATHS['candidate']),'fresh work and candidate required')
    sources=dict(clean['source_pins']);sources.update(candidate_sources(check));validate_source_union(clean['source_pins'],sources)
    roles=scan_accounting_roles(check)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report=clean,clean_report_pin=rp,clean_tool_pin=tp,
        original_source_pins=clean['source_pins'],old_source_pins=clean['old_source_pins'],source_pins=sources,
        source_closure_sha256=digest(sources),root_paths=clean['old_resources']['root_paths'],boundaries=clean['retained_snapshots'],
        initial_new_role_usage={k:roles[k] for k in NEW_RESOURCE_PATHS},owner_started=owner_started,
        budget=previous.Budget(owner_started).facts(),compiler_started=False,transport_started=False)
    validate_baseline(value,check)
    verify_retained(value,check)
    return publish(BASELINE,value,check),value


capture_retained_baseline=capture_failure_boundary


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False,'non-executing fresh-scope bridge')
    clean,rp,tp=load_clean(check)
    need(exact(value['clean_report'],clean) and exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and
         exact(value['original_source_pins'],clean['source_pins']) and exact(value['old_source_pins'],clean['old_source_pins']) and
         exact(value['boundaries'],clean['retained_snapshots']) and exact(value['root_paths'],clean['old_resources']['root_paths']),
         'exact inherited clean338 evidence')
    validate_source_union(value['original_source_pins'],value['source_pins'])
    need(value['source_closure_sha256']==digest(value['source_pins']),'complete348 digest')
    for item in value['source_pins'].values():verify(item,check)
    initial=value['initial_new_role_usage'];validate_roles(initial,NEW_RESOURCE_PATHS,
        {k:PHYSICAL[k] for k in NEW_RESOURCE_PATHS},{k:SOURCE[k] for k in NEW_RESOURCE_PATHS})
    need(initial['build']['bytes']==initial['build']['source_bytes']==initial['build']['files']==0,
         'new build absent at retained bridge')
    complete_roots(value);previous.validate_budget(value['budget']);return value


def frozen_basis(check=lambda:None):
    value,bp=read(BASELINE,check);validate_baseline(value,check)
    actual,ap=read(BASELINE_TOOL,check);end=previous.strict_terminal(actual,bp,BASELINE_STATUS);previous.validate_budget(end['budget'])
    need(end['source_count']==SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],
         'actual348/228 retained bridge publication')
    return value,dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=value['clean_report_pin'],clean_tool_pin=value['clean_tool_pin'])


def verify_retained(base,check=lambda:None):
    clean=base['clean_report'];kept=inherited.verify_retained(clean['old_frozen_basis'],check)
    need(exact(kept,clean['old_resources']['retained']),'all historical225 roots remain preserved')
    for expected in validate_snapshots_shape(clean['retained_snapshots']).values():
        validate_snapshot(expected,snapshot(expected['root'],check))
    return dict(original_retained=kept,retained_snapshots_sha256=digest(clean['retained_snapshots']),old_root_count=OLD_ROOT_COUNT,
        all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True)


def binary_eligible(role,relative):
    io=old.old.historical.historical.old.previous;names=set(io.frozen.RUNTIME_NAMES)
    if role=='candidate':return relative in names
    return role=='build' and (Path(relative).suffix in ('.o','.a') or relative in {'runtime/'+n for n in names})


def scan_accounting_roles(check=lambda:None):
    io=old.old.historical.historical.old.previous;rows={}
    for role,name in ACCOUNTING_PATHS.items():
        root=Path(name);total=source=count=0
        if os.path.lexists(root):
            need(root.resolve()==root and root.is_dir() and not root.is_symlink(),'canonical scope role')
            def onerror(error):raise error
            for folder,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
                check()
                for n in dirs:need(stat.S_ISDIR((Path(folder)/n).lstat().st_mode),'scope directory alias')
                for n in files:
                    path=Path(folder)/n;info=path.lstat();need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'ordinary exclusive scope file')
                    total+=info.st_size;source+=info.st_size;count+=1
                    if binary_eligible(role,str(path.relative_to(root))) and io.binary_content(path):source-=info.st_size
                    need(identity(path.lstat())==identity(info),'scope file changed during classification')
        rows[role]=dict(path=name,bytes=total,source_bytes=source,files=count)
    return validate_roles(rows)


scan_roles=scan_accounting_roles


def capture_execution_outside(check=lambda:None):
    base,_=frozen_basis(check)
    return dict(retained_roots=base['clean_report']['retained_snapshots'],new_scope=dict(PATHS),execution_outside_usage=dict(build=0,control=0))


def execution_budget_from_usage(debt):
    need(type(debt) is dict and set(debt)=={'build','control'} and all(type(v) is int and v==0 for v in debt.values()),
         'new work/control have no old execution debt')
    return dict(execution_outside_usage=dict(debt),execution_envelopes=dict(export=0,build=PHYSICAL['build'],candidate=PHYSICAL['candidate'],control=PHYSICAL['control']),
        source_envelopes={k:SOURCE[k] for k in PATHS},envelopes=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=PHYSICAL['build'],
            candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=PHYSICAL['control']))


def execution_budget(value):
    need(type(value) is dict and set(value)=={'retained_roots','new_scope','execution_outside_usage'} and exact(value['new_scope'],PATHS),
         'explicit preserved old roots and fresh execution paths')
    validate_snapshots_shape(value['retained_roots']);return execution_budget_from_usage(value['execution_outside_usage'])


def verify_execution_outside(value,check=lambda:None):
    execution_budget(value)
    for expected in value['retained_roots'].values():validate_snapshot(expected,snapshot(expected['root'],check))
    return value


def forecast(clean,*,current_free,materialized_delta,open_unlinked_bytes):
    need(type(materialized_delta) is int,'signed actual materialization delta')
    inherited_ledger=clean['forecast'];need(set(inherited_ledger['gates'])=={'fresh','source','history','free','output','control','log'} and
         all(v is True for v in inherited_ledger['gates'].values()),'all inherited complete resource gates')
    values=deepcopy(inherited_ledger['values']);old_fd=integer(clean['fd_observation']['bytes']);fd=integer(open_unlinked_bytes)
    need(values['projected_fresh_bytes']-old_fd==INHERITED_VALUES['projected_fresh_bytes'] and
         all(values[k]==v for k,v in INHERITED_VALUES.items() if k!='projected_fresh_bytes'),'all full inherited reserves')
    physical=sum(PHYSICAL[k] for k in NEW_RESOURCE_PATHS);source=sum(SOURCE[k] for k in NEW_RESOURCE_PATHS)
    sd=CAPS['source_bytes']-REFERENCE_CAPS['source_bytes'];fr=CAPS['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
    values['projected_fresh_bytes']+=physical+sd+fd-old_fd
    values['projected_source_bytes']+=source
    values['projected_history_bytes']+=physical+sd+fr
    values['projected_free_after_reserves_bytes']+=integer(current_free)-integer(clean['filesystem_free_bytes'])+materialized_delta-physical-sd-fr
    passed=old.gates(values,CAPS);passed.update({k:inherited_ledger['gates'][k] for k in ('output','control','log')})
    return dict(values=values,gates=passed,budget_blocks=sorted(k for k,v in passed.items() if not v),root_count=ROOT_COUNT,resource_caps=dict(CAPS),
        added_physical_bytes=physical,added_source_bytes=source,added_history_bytes=physical+sd+fr,source_cap_delta_bytes=sd,fresh_cap_delta_bytes=fr,
        added_output_reserve_bytes=0,added_native_reserve_bytes=0,reused_candidate_reserve_bytes=PHYSICAL['candidate'],reused_export_reserve_bytes=PHYSICAL['export'],
        all_old_roots_and_reserves_retained=True,**dict.fromkeys(NOT_ADMITTED,False))


def materialized_bytes(pool,ancestor,retained,roles):
    return inherited.materialized_bytes(pool,ancestor,retained)+sum(roles[k]['bytes'] for k in NEW_RESOURCE_PATHS)


def baseline_materialized_bytes(base):
    clean=base['clean_report']['old_resources']
    return inherited.materialized_bytes(clean['native_pool'],clean['retained_role_usage'],clean['role_usage'])+sum(row['bytes'] for row in base['initial_new_role_usage'].values())


def collect(check=lambda:None,*,owner_started=None,finalization_only=False):
    need(type(finalization_only) is bool,'explicit audit phase');started=time.monotonic() if owner_started is None else owner_started
    base,anchors=frozen_basis(check);sources=current_sources(base,check);retained=verify_retained(base,check)
    bridge,_=old.frozen_basis(check);original,_=old.old.frozen_basis(check)
    tools,aliases=old.old.tools_now(original,check);clean=base['clean_report']['old_resources']
    need(exact(tools,clean['tool_pins']) and exact(aliases,clean['tool_aliases']),'same eleven actual tools and invocation aliases')
    fd=old.old.previous.previous.owned_open_unlinked([os.getpid()],check)
    pool=old.old.pool_check(check=check,open_unlinked_bytes=fd['bytes'],binary_registry=bridge['native_binary_registry'])
    ancestor=old.old.scan_roles(check);past=inherited.scan_accounting_roles(check);roles=scan_accounting_roles(check);free=shutil.disk_usage(ROOT).free
    delta=materialized_bytes(pool,ancestor,past,roles)-baseline_materialized_bytes(base)
    ledger=forecast(clean,current_free=free,materialized_delta=delta,open_unlinked_bytes=fd['bytes'])
    need(all(ledger['gates'].values()),'complete228 resource gates')
    value=dict(schema=SCHEMA,status=STATUS,source_pins=sources,source_count=SOURCE_COUNT,source_closure_sha256=digest(sources),root_count=ROOT_COUNT,
        root_paths=complete_roots(base),roots=complete_roots(base),anchors=anchors,retained=retained,accounting_paths=dict(ACCOUNTING_PATHS),execution_paths=dict(PATHS),
        role_usage=roles,retained_role_usage=past,ancestor_role_usage=ancestor,native_pool=pool,physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),
        external_envelope_bytes=EXTERNAL,forecast=ledger,filesystem_free_bytes=free,fd_observation=fd,materialized_delta_bytes=delta,
        uncredited_initial_new_bytes=sum(row['bytes'] for row in base['initial_new_role_usage'].values()),
        tool_pins=tools,tool_aliases=aliases,document_pin=pin(DOC,check),owner_started=started,
        budget=previous.Budget(started,worker=finalization_only,finalization_only=finalization_only).facts(),complete_build_admitted=False,**dict.fromkeys(NOT_ADMITTED,False))
    return validate_collected(value,base)


def validate_collected(value,base=None):
    expected_anchors=None
    if base is None:base,expected_anchors=frozen_basis()
    need(value.get('schema')==SCHEMA and value.get('status')==STATUS and value.get('source_count')==SOURCE_COUNT and value.get('root_count')==ROOT_COUNT and
         all(value.get(k) is False for k in (*NOT_ADMITTED,'complete_build_admitted')),'complete nonauthorizing348/228 ledger')
    validate_source_union(base['original_source_pins'],value['source_pins'])
    need(exact(value['source_pins'],base['source_pins']) and value['source_closure_sha256']==digest(value['source_pins']) and
         exact(value['root_paths'],complete_roots(base)) and exact(value['roots'],value['root_paths']) and exact(value['accounting_paths'],ACCOUNTING_PATHS) and
         exact(value['execution_paths'],PATHS) and exact(value['physical_envelopes'],PHYSICAL) and exact(value['source_envelopes'],SOURCE) and value['external_envelope_bytes']==EXTERNAL,
         'all explicit roots, source identities and full envelopes')
    anchors=value['anchors'];need(type(anchors) is dict and set(anchors)=={'bridge_pin','bridge_tool_pin','clean_report_pin','clean_tool_pin'} and
        anchors['bridge_pin']['path']==str(BASELINE) and anchors['bridge_tool_pin']['path']==str(BASELINE_TOOL) and
        exact(anchors['clean_report_pin'],base['clean_report_pin']) and exact(anchors['clean_tool_pin'],base['clean_tool_pin']) and
        (expected_anchors is None or exact(anchors,expected_anchors)),'actual immutable new bridge anchors')
    roles=validate_roles(value['role_usage']);past=validate_roles(value['retained_role_usage'],inherited.ACCOUNTING_PATHS,inherited.PHYSICAL,inherited.SOURCE)
    ancestor=validate_roles(value['ancestor_role_usage'],old.old.PATHS,old.old.PHYSICAL,old.old.SOURCE)
    need(exact(roles['candidate'],past['candidate']) and exact(roles['candidate'],ancestor['candidate']) and exact(roles['export'],past['export']),
         'shared original export and candidate charged once')
    fd=integer(value['fd_observation']['bytes']);pool=validate_pool(value['native_pool'],fd)
    delta=materialized_bytes(pool,ancestor,past,roles)-baseline_materialized_bytes(base)
    need(type(value['materialized_delta_bytes']) is int and value['materialized_delta_bytes']==delta and
         value['uncredited_initial_new_bytes']==sum(row['bytes'] for row in base['initial_new_role_usage'].values()),'independent conservative materialization credit')
    clean=base['clean_report']['old_resources'];kept=value['retained']
    need(exact(value['tool_pins'],clean['tool_pins']) and exact(value['tool_aliases'],clean['tool_aliases']) and
         set(kept)=={'original_retained','retained_snapshots_sha256','old_root_count','all_original_roots_and_reserves_retained','readonly_export_unchanged'} and
         exact(kept['original_retained'],clean['retained']) and kept['retained_snapshots_sha256']==digest(base['clean_report']['retained_snapshots']) and
         kept['old_root_count']==OLD_ROOT_COUNT and kept['all_original_roots_and_reserves_retained'] is True and kept['readonly_export_unchanged'] is True,
         'all historical225 roles, tools and snapshots preserved')
    ledger=forecast(clean,current_free=value['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(ledger,value['forecast']) and all(v is True for v in ledger['gates'].values()),'independent complete228 arithmetic')
    finishing=value['budget'].get('finalization_only');need(type(finishing) is bool,'explicit finalization phase')
    previous.validate_budget(value['budget'],worker=finishing,finalization_only=finishing);return value


validate_resources=validate_collected
full_resources=collect


def publish(path,value,check=lambda:None):
    path=Path(path);need(path.parent in (HERE,C) and path.parent.is_dir() and not os.path.lexists(path),'exclusive new control or source evidence publication')
    raw=previous.raw_json(value);data=gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw
    used=scan_accounting_roles(check)['control']['bytes'];need(used+len(data)<PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES,'full7MiB control retains final256KiB')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return pin(path,check)
