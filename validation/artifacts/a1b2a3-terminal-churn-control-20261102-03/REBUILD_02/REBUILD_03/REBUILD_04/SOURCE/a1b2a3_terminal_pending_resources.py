"""A fresh execution child within the same complete 228-root resource scope.

All 380 consumed sources and all outside bytes remain immutable. Ten new
files form an explicit 390-source union. No old import-sensitive collector is
called with that union. The thin bridge references original evidence in place.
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
C=HERE.parent;PRIOR_C=C.parent;PARENT_C=PRIOR_C.parent.parent;ROOT=PARENT_C.parents[2]
PRIOR_SOURCE=PRIOR_C/'SOURCE';PENDING=PRIOR_SOURCE/'PENDING_CANDIDATE'
sys.path[:0]=[str(HERE),str(PENDING),str(PRIOR_SOURCE),str(PARENT_C/'SOURCE'),str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_terminal_churn_resources as old
import a1b2a3_terminal_frontier_resources as retained

previous=old.previous
need,exact,pin,read,verify,digest,integer=old.need,old.exact,old.pin,old.read,old.verify,old.digest,old.integer
identity,validate_snapshot=old.identity,old.validate_snapshot
verify_pin_tree=old.verify_pin_tree
MIB,GIB=2**20,2**30
DOC=old.DOC;CAPS=dict(fresh_bytes=77*2**27,source_bytes=684*MIB);LIMITS=dict(old.LIMITS)
PHYSICAL,SOURCE=dict(retained.PHYSICAL),dict(retained.SOURCE)
PHYSICAL.update(control=22*MIB,backup=6*MIB)
SOURCE.update(control=22*MIB,build=64*MIB,backup=6*MIB)
ADDED_PHYSICAL_BYTES=7*MIB
ADDED_SOURCE_BYTES=23*MIB
SOURCE_CAP_DELTA_BYTES=CAPS['source_bytes']-retained.CAPS['source_bytes']
MUTABLE_RELATIVE='REBUILD_02/REBUILD_03/REBUILD_04'
STABLE_ANCESTORS=('.', 'REBUILD_02', 'REBUILD_02/REBUILD_03')
ACCOUNTING_PATHS=RESOURCE_PATHS=PARENT_ACCOUNTING_PATHS=dict(old.ACCOUNTING_PATHS)
PATHS=dict(old.PATHS,build=str(Path(old.PATHS['build'])/MUTABLE_RELATIVE),control=str(C))
EXECUTION_PATHS=dict(PATHS)
BACKUP=old.BACKUP/MUTABLE_RELATIVE
CHILD_PATHS=dict(build=PATHS['build'],control=str(C),backup=str(BACKUP))
NEW_RESOURCE_PATHS={}
EXTERNAL=old.EXTERNAL
EXPORT_MANIFEST=old.EXPORT_MANIFEST
SOURCE_COUNT,OLD_SOURCE_COUNT,ROOT_COUNT=390,380,228
RETAINED_SOURCE_COUNT=376
FINAL_RECEIPT_RESERVE_BYTES=256*1024
IMPLEMENTATION_BOUND=464*1024
NEW_SOURCE_NAMES=('a1b2a3_terminal_pending_resources.py','a1b2a3_terminal_pending_preparation.py',
 'prefix_forward_terminal_pending_supervisor.py','prefix_forward_terminal_pending_worker.py',
 'a1b2a3_terminal_pending_binding.py','a1b2a3_terminal_pending_binding_resources.py',
 'process_pending_native_validation.py','test_prefix_forward_terminal_pending_entry.py',
 'test_a1b2a3_terminal_pending_preparation.py','test_a1b2a3_terminal_pending_binding.py')
PENDING_NAMES=('process_pending_observer.py','process_pending_evidence.py',
 'test_process_pending_observer.py','test_process_pending_evidence.py')
CLEAN_REPORT=C/'CLEAN_380_BASE.json.gz';CLEAN_TOOL=C/'CLEAN_380_BASE_TOOL_RETURN.json.gz'
CLEAN_SHA='6f60e4d9302a2c3b59d4a04e7f15e33088a7cf3015748c63b13bcc65f059c478'
CLEAN_SCHEMA='SPOT_TERMINAL_PENDING_CLEAN380_BASE_V1'
CLEAN_STATUS='PASS_CLEAN380_RETAINED_228_NO_BUILD'
BASELINE=C/'RETRY_BASELINE_002.json.gz';BASELINE_TOOL=C/'RETRY_BASELINE_002_TOOL_RETURN.json'
BASELINE_SCHEMA='SPOT_TERMINAL_PENDING_RETAINED_228_BASELINE_V1'
BASELINE_STATUS='PASS_RETAINED_228_PENDING_BASELINE_NO_BUILD'
SCHEMA='SPOT_TERMINAL_PENDING_COMPLETE_RESOURCE_AUDIT_V1'
STATUS='PASS_PENDING_RESOURCES_READONLY_NOT_AUTHORIZATION'
NOT_ADMITTED=old.NOT_ADMITTED
FIXED_VALUES=dict(projected_fresh_bytes=10272997594,projected_source_bytes=692059786,projected_history_bytes=59218780929)


def new_source_paths():return {str(HERE/name) for name in NEW_SOURCE_NAMES}


def validate_source_union(original,sources,*,modules=None):
    need(type(original) is dict and len(original)==OLD_SOURCE_COUNT,'exact frozen380 sources')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and set(sources)==set(original)|new_source_paths() and
         all(exact(sources[n],p) for n,p in original.items()) and all(n==p.get('path') for n,p in sources.items()),
         'unchanged mixed380 plus ten explicit implementation files')
    need(sum(integer(sources[n]['size_bytes']) for n in new_source_paths())<IMPLEMENTATION_BOUND,'complete ten-source464KiB internal control allocation')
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
    need(exact(sources,base['source_pins']),'new390 source identity changed')
    for item in sources.values():verify(item,check)
    return validate_source_union(base['original_source_pins'],sources)


def complete_roots(base):
    roots=old.old.root_paths(base['clean_report']['old_resources']['root_paths'],ROOT_COUNT)
    need(set(ACCOUNTING_PATHS.values())<=set(roots) and not set(CHILD_PATHS.values())&set(roots),
         'execution children never create or replace billing roots')
    return roots


def validate_roles(rows,paths=ACCOUNTING_PATHS,physical=PHYSICAL,source=SOURCE):
    return old.validate_roles(rows,paths,physical,source)


def header_is_binary(head):
    return head.startswith(b'!<arch>\n') or head[:4] in (b'\xcf\xfa\xed\xfe',b'\xce\xfa\xed\xfe',
        b'\xfe\xed\xfa\xcf',b'\xfe\xed\xfa\xce',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca')


def snapshot(root,check=lambda:None,*,mutable_children=(MUTABLE_RELATIVE,),append_only=False):
    need(tuple(mutable_children)==(MUTABLE_RELATIVE,) and append_only is False,'only the exact nested execution child may grow')
    root=Path(root);need(root.resolve()==root and root.is_dir() and not root.is_symlink(),'canonical preserved parent')
    files={};directories={};children=[]
    def onerror(error):raise error
    for folder,dirs,leaves in os.walk(root,followlinks=False,onerror=onerror):
        check();folder=Path(folder);relative=str(folder.relative_to(root));info=folder.lstat()
        need(stat.S_ISDIR(info.st_mode) and not folder.is_symlink(),'ordinary preserved directory')
        directories[relative]=[info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid] if relative in STABLE_ANCESTORS else list(identity(info))
        if relative=='.':children=sorted(dirs+leaves)
        for name in tuple(dirs):
            path=folder/name;need(stat.S_ISDIR(path.lstat().st_mode) and not path.is_symlink(),'no directory aliases')
            if str(path.relative_to(root))==MUTABLE_RELATIVE:dirs.remove(name)
        for name in leaves:
            path=folder/name;relative_file=str(path.relative_to(root))
            need(relative_file!=MUTABLE_RELATIVE,'mutable child cannot be a file')
            files[relative_file]=pin(path,check)
    return dict(root=str(root),files=files,directories=directories,children=children,
        mutable_children=[MUTABLE_RELATIVE],append_only=False)


def validate_snapshots_shape(rows):
    need(type(rows) is dict and set(rows)==set(CHILD_PATHS),'three immutable outside boundaries')
    for role,row in rows.items():
        need(set(row)=={'root','mutable_children','append_only','files','directories','children'} and
             row['root']==ACCOUNTING_PATHS[role] and row['mutable_children']==[MUTABLE_RELATIVE] and row['append_only'] is False and
             type(row['files']) is dict and type(row['directories']) is dict and set(STABLE_ANCESTORS)<=set(row['directories']),
             'all earlier files frozen; only exact nested execution child may grow')
        for name in (*row['files'],*row['directories']):
            relative=Path(name)
            need(not relative.is_absolute() and '..' not in relative.parts and str(relative)==name and
                 not relative.is_relative_to(MUTABLE_RELATIVE),'outside member escapes frozen boundary')
        for name,ident in row['directories'].items():
            need(type(ident) is list and len(ident)==(5 if name in STABLE_ANCESTORS else 7) and
                 all(type(v) is int and v>=0 for v in ident) and stat.S_ISDIR(ident[2]),'exact stable ancestors and full other directory identities')
        need(type(row['children']) is list and row['children']==sorted(set(row['children'])) and
             all(type(n) is str and n and Path(n).name==n and n not in ('.','..') for n in row['children']), 'complete root children')
        for name,p in row['files'].items():
            need(p['path']==str(Path(row['root'])/name),'outside pin path')
    return rows


def validate_outside_shape(rows,binaries):
    validate_snapshots_shape(rows);need(type(binaries) is dict,'explicit original binary evidence map')
    all_files={};usage={}
    for role,row in rows.items():
        all_files.update({p['path']:(role,p) for p in row['files'].values()})
        total=sum(integer(p['size_bytes']) for p in row['files'].values())
        usage[role]=dict(bytes=total,source_bytes=total,files=len(row['files']))
    for name,item in binaries.items():
        need(type(item) is dict and set(item)=={'pin','header8_hex'} and name in all_files,'known original binary evidence')
        role,p=all_files[name];relative=str(Path(name).relative_to(Path(ACCOUNTING_PATHS[role])))
        need(role=='build' and retained.binary_eligible(role,relative) and exact(item['pin'],p),'only exact previously classified original build binaries')
        encoded=item['header8_hex'];need(type(encoded) is str and len(encoded)==16 and
             all(c in '0123456789abcdef' for c in encoded),'exact original binary header')
        need(header_is_binary(bytes.fromhex(encoded)),'original admitted Mach-O/archive header')
        usage[role]['source_bytes']-=p['size_bytes']
    for role,row in usage.items():
        need(0<=row['source_bytes']<=row['bytes']<PHYSICAL[role] and row['source_bytes']<SOURCE[role],'outside debt fits unchanged parent')
    return usage


def verify_outside(rows,binaries,check=lambda:None):
    usage=validate_outside_shape(rows,binaries)
    for role,expected in rows.items():
        validate_snapshot(expected,snapshot(ACCOUNTING_PATHS[role],check,mutable_children=(MUTABLE_RELATIVE,)))
    for name,row in binaries.items():
        verify(row['pin'],check)
        with Path(name).open('rb') as stream:head=stream.read(8)
        need(head.hex()==row['header8_hex'],'frozen binary header changed')
    return usage


def execution_budget_from_usage(debt):
    need(type(debt) is dict and set(debt)==set(CHILD_PATHS),'three explicit outside debts')
    for role,row in debt.items():
        need(type(row) is dict and set(row)=={'bytes','source_bytes','files'} and
             0<=integer(row['source_bytes'])<=integer(row['bytes'])<PHYSICAL[role] and
             row['source_bytes']<SOURCE[role] and integer(row['files'])>=0,'bounded full physical/source outside debt')
        if role!='build':need(row['bytes']==row['source_bytes'],'outside control and backup are entirely source')
    execution=dict(export=0,build=PHYSICAL['build']-debt['build']['bytes'],
        candidate=PHYSICAL['candidate'],control=PHYSICAL['control']-debt['control']['bytes'])
    source=dict(export=SOURCE['export'],build=SOURCE['build']-debt['build']['source_bytes'],
        candidate=SOURCE['candidate'],control=SOURCE['control']-debt['control']['source_bytes'])
    need(execution['control']>FINAL_RECEIPT_RESERVE_BYTES,'parent retains final256KiB inside positive child allowance')
    envelopes=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=execution['build'],
        candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=execution['control'])
    return dict(execution_outside_usage=deepcopy(debt),execution_envelopes=execution,source_envelopes=source,envelopes=envelopes)


def execution_budget(outside):
    need(type(outside) is dict and set(outside)=={'retained_roots','outside_binary_pins','new_scope','execution_outside_usage'} and
         exact(outside['new_scope'],PATHS),'complete explicit child/outside boundary')
    usage=validate_outside_shape(outside['retained_roots'],outside['outside_binary_pins'])
    need(exact(usage,outside['execution_outside_usage']),'outside source credits independently recomputed')
    return execution_budget_from_usage(usage)


def capture_execution_outside(check=lambda:None):
    base,_=frozen_basis(check);clean=base['clean_report']
    return dict(retained_roots=clean['retained_snapshots'],outside_binary_pins=clean['outside_binary_pins'],
        new_scope=dict(PATHS),execution_outside_usage=clean['outside_usage'])


def verify_execution_outside(value,check=lambda:None):
    execution_budget(value);verify_outside(value['retained_roots'],value['outside_binary_pins'],check);return value


def validate_document_archive(value,check=lambda:None):
    need(type(value) is dict and set(value)=={'document_pin','archive_pin','all_original_bytes_verified'} and
         value['all_original_bytes_verified'] is True,'original document archive proof')
    doc,archive=value['document_pin'],value['archive_pin']
    need(set(doc)=={'path','sha256','size_bytes','identity'} and doc['path']==str(DOC) and
         0<=integer(doc['size_bytes'])<2*MIB and len(doc['identity'])==7 and doc['identity'][3]==1 and
         doc['identity'][4]==doc['size_bytes'] and stat.S_ISREG(doc['identity'][2]),'historical document ordinary identity')
    need(archive['path']==str(BACKUP/'INHERITED_DOCUMENT.md.gz') and 0<integer(archive['size_bytes'])<2*MIB,'fixed bounded archived document')
    verify(archive,check)
    with gzip.open(archive['path'],'rb') as stream:raw=stream.read(2*MIB)
    need(len(raw)==doc['size_bytes'] and hashlib.sha256(raw).hexdigest()==doc['sha256'],'exact original document bytes; no live DOC dependency')
    verify(archive,check);return value


def recorded_original_resources(report,basis):
    """Recompute the sealed 376-source ledger without its loaded-module guard."""
    need(report['schema']==retained.SCHEMA and report['status']==retained.STATUS and report['source_count']==RETAINED_SOURCE_COUNT and
         report['root_count']==ROOT_COUNT and exact(report['source_pins'],basis['source_pins']) and
         report['source_closure_sha256']==digest(report['source_pins']) and exact(report['root_paths'],retained.complete_roots(basis)) and
         exact(report['roots'],report['root_paths']),'sealed original376/228 scope')
    need(exact(report['accounting_paths'],ACCOUNTING_PATHS) and exact(report['execution_paths'],retained.PATHS) and
         exact(report['physical_envelopes'],retained.PHYSICAL) and exact(report['source_envelopes'],retained.SOURCE) and
         report['external_envelope_bytes']==EXTERNAL and all(report.get(k) is False for k in (*NOT_ADMITTED,'complete_build_admitted')),
         'complete original envelopes and non-admission')
    roles=validate_roles(report['role_usage'],retained.ACCOUNTING_PATHS,retained.PHYSICAL,retained.SOURCE)
    past=validate_roles(report['retained_role_usage'],old.inherited.ACCOUNTING_PATHS,old.inherited.PHYSICAL,old.inherited.SOURCE)
    ancestor=validate_roles(report['ancestor_role_usage'],old.old.old.PATHS,old.old.old.PHYSICAL,old.old.old.SOURCE)
    need(exact(roles['candidate'],past['candidate']) and exact(roles['candidate'],ancestor['candidate']) and exact(roles['export'],past['export']),'shared roots charged once')
    fd=integer(report['fd_observation']['bytes']);pool=old.validate_pool(report['native_pool'],fd)
    delta=materialized_bytes(pool,ancestor,past,roles)-retained.baseline_materialized_bytes(basis)
    need(type(report['materialized_delta_bytes']) is int and report['materialized_delta_bytes']==delta and
         report['uncredited_initial_new_bytes']==sum(r['bytes'] for r in basis['initial_execution_role_usage'].values()),'sealed conservative materialization')
    clean=basis['clean_report'];original=clean['old_resources'];kept=report['retained']
    outside=retained.validate_outside_shape(clean['retained_snapshots'],clean['outside_binary_pins'])
    need(exact(report['execution_outside_usage'],outside) and exact(report['backup_child_envelope'],dict(
         bytes=retained.PHYSICAL['backup']-outside['backup']['bytes'],source_bytes=retained.SOURCE['backup']-outside['backup']['source_bytes'])), 'sealed exact old child debts')
    need(exact(report['tool_pins'],original['tool_pins']) and exact(report['tool_aliases'],original['tool_aliases']) and
         set(kept)=={'original_retained','retained_snapshots_sha256','old_root_count','all_original_roots_and_reserves_retained','readonly_export_unchanged'} and
         exact(kept['original_retained'],original['retained']) and kept['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and
         kept['old_root_count']==ROOT_COUNT and kept['all_original_roots_and_reserves_retained'] is True and kept['readonly_export_unchanged'] is True,
         'sealed entire historical boundary')
    anchors=report['anchors'];need(exact(anchors['clean_report_pin'],basis['clean_report_pin']) and exact(anchors['clean_tool_pin'],basis['clean_tool_pin']) and
         anchors['bridge_pin']['path']==str(retained.BASELINE) and anchors['bridge_tool_pin']['path']==str(retained.BASELINE_TOOL),'sealed exact bridge anchors')
    ledger=retained.forecast(original,current_free=report['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(ledger,report['forecast']) and all(v is True for v in ledger['gates'].values()),'independent original full ledger')
    previous.validate_budget(report['budget']);return report


def load_original_basis(clean,check=lambda:None):
    value,bp=read(clean['old_bridge_pin']['path'],check);tool,tp=read(clean['old_bridge_tool_pin']['path'],check)
    need(exact(bp,clean['old_bridge_pin']) and exact(tp,clean['old_bridge_tool_pin']) and bp['path']==str(retained.BASELINE) and tp['path']==str(retained.BASELINE_TOOL) and
         value['schema']==retained.BASELINE_SCHEMA and value['status']==retained.BASELINE_STATUS and
         value['compiler_started'] is False and value['transport_started'] is False,'fixed actual prior376 bridge')
    end=previous.strict_terminal(tool,bp,retained.BASELINE_STATUS);previous.validate_budget(end['budget'])
    prior,rp,tp,original=retained.load_clean(check)
    need(exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and
         exact(value['old_bridge_pin'],prior['old_bridge_pin']) and exact(value['old_bridge_tool_pin'],prior['old_bridge_tool_pin']) and
         value['original_source_closure_sha256']==digest(prior['source_pins']) and exact(value['root_paths'],prior['old_resources']['root_paths']) and
         value['retained_snapshots_sha256']==digest(prior['retained_snapshots']) and value['outside_binary_pins_sha256']==digest(prior['outside_binary_pins']), 'prior thin references intact')
    sources=value['source_pins'];need(len(sources)==RETAINED_SOURCE_COUNT and exact(sources,clean['old_source_pins']) and
         set(sources)==set(prior['source_pins'])|retained.new_source_paths() and all(exact(sources[n],p) for n,p in prior['source_pins'].items()) and
         all(n==p['path'] for n,p in sources.items()) and value['source_closure_sha256']==digest(sources), 'prior mixed366 plus exact10 remain unchanged')
    for p in sources.values():verify(p,check)
    initial=value['initial_execution_role_usage'];need(set(initial)==set(CHILD_PATHS),'all three original child records')
    for role,row in initial.items():
        need(set(row)=={'bytes','source_bytes','files'} and 0<=integer(row['source_bytes'])<=integer(row['bytes']) and integer(row['files'])>=0 and
             row['bytes']+prior['outside_usage'][role]['bytes']<retained.PHYSICAL[role] and row['source_bytes']+prior['outside_usage'][role]['source_bytes']<retained.SOURCE[role], 'original child caps')
    need(initial['build']==dict(bytes=0,source_bytes=0,files=0),'prior bridge had no work')
    previous.validate_budget(value['budget']);need(end['source_count']==RETAINED_SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'original actual bridge terminal covers publication')
    return dict(value,clean_report=prior,original_basis=original,original_source_pins=prior['source_pins'],old_source_pins=prior['source_pins'],boundaries=prior['retained_snapshots'])


def validate_retained_pending_pure(record,sources,added):
    snapshots=record['new_source_snapshots']
    need(exact(record['source_pins'],sources) and record['source_count']==OLD_SOURCE_COUNT and
         record['source_closure_sha256']==digest(sources) and type(snapshots) is dict and set(snapshots)==set(added) and
         record['retained_count']==794 and record['new_count']==44 and record['count']==838 and record['source_pins_unchanged'] is True and
         all(record[k]==0 for k in ('errors','failures','skipped')),'complete inherited pending pure coverage')
    for name,text in snapshots.items():
        need(type(text) is str,'preserved original pending source text')
        raw=text.encode('utf-8');p=added[name]
        need(p['path']==name and len(raw)==p['size_bytes'] and hashlib.sha256(raw).hexdigest()==p['sha256'],
             'actual pending pure source snapshot reproduces exact original bytes')
    return record


def validate_clean(value,check=lambda:None):
    need(value.get('schema')==CLEAN_SCHEMA and value.get('status')==CLEAN_STATUS and value['source_count']==OLD_SOURCE_COUNT and
         all(value.get(k) is False for k in ('compiler_started','initialization_started','transport_started')),'actual preserved380 clean boundary')
    basis=load_original_basis(value,check);report=recorded_original_resources(value['old_resources'],basis)
    original,added,sources=value['old_source_pins'],value['pending_source_pins'],value['source_pins']
    need(exact(original,report['source_pins']) and set(added)=={str(PENDING/n) for n in PENDING_NAMES} and
         len(sources)==OLD_SOURCE_COUNT and exact(sources,dict(original,**added)) and value['source_closure_sha256']==digest(sources) and
         exact(value['old_anchors'],report['anchors']) and exact(value['old_bridge_pin'],value['old_anchors']['bridge_pin']) and
         exact(value['old_bridge_tool_pin'],value['old_anchors']['bridge_tool_pin']),'original376 and frozen pending4')
    for name,p in sources.items():need(name==p['path'],'source name');verify(p,check)
    for p in value['old_anchors'].values():verify(p,check)
    usage=validate_outside_shape(value['retained_snapshots'],value['outside_binary_pins']);need(exact(usage,value['outside_usage']),'independent frozen debts')
    validate_document_archive(value['document_archive'],check)
    need(exact(value['approved_caps'],CAPS) and exact(value['limits'],LIMITS) and value['user_statement']=='approved 9.625 GiB/684 MiB, continue native validation, build and read-only admission' and
         type(value['authorization_context']) is str and '9.625 GiB/684 MiB' in value['authorization_context'],'actual continued concrete authorized scope')
    proposal,pp=read(value['proposal_pin']['path'],check);actual,ap=read(value['proposal_tool_pin']['path'],check)
    previous.strict_terminal(actual,pp,proposal['status'])
    need(exact(pp,value['proposal_pin']) and exact(ap,value['proposal_tool_pin']) and exact(proposal,value['proposal']) and
         exact(value['proposal']['proposed_resource_caps'],CAPS) and exact(value['proposal']['proposed_physical_envelopes'],PHYSICAL) and
         exact(value['proposal']['proposed_source_envelopes'],SOURCE),'actual exact superseding proposal')
    prep,prepp=read(value['old_preparation_pin']['path'],check)
    need(exact(prepp,value['old_preparation_pin']) and prepp['path']==str(PRIOR_C/'PREPARATION_BUILD.json.gz') and
         exact(prep['source_pins'],original) and exact(prep['readonly_export_pin'],value['readonly_export_pin']) and
         value['readonly_export_pin']['path']==str(EXPORT_MANIFEST),'persistent sealed readonly export role')
    gate,gp=read(value['failed_build_pin']['path'],check);actual,ap=read(value['failed_build_tool_pin']['path'],check)
    need(exact(gp,value['failed_build_pin']) and exact(ap,value['failed_build_tool_pin']) and gp['path']==str(PRIOR_C/'BUILD_GATE.json.gz') and
         ap['path']==str(PRIOR_C/'BUILD_TOOL_RETURN.json') and exact(gate['source_pins'],original),'consumed build failure remains evidence')
    end=old.inherited.failed_terminal(actual,gp,gate);need(exact(end,value['failed_terminal']),'exact original failed terminal')
    for key in ('pending_pure','pending_readback','final_closeout'):
        record,rp=read(value[key+'_pin']['path'],check);actual,tp=read(value[key+'_tool_pin']['path'],check)
        need(exact(rp,value[key+'_pin']) and exact(tp,value[key+'_tool_pin']),'actual immutable qualification record')
        previous.strict_terminal(actual,rp,record['status'])
        if key=='pending_pure':validate_retained_pending_pure(record,sources,added)
        if key=='pending_readback':need(exact(record['pure_pin'],value['pending_pure_pin']),'independent exact pure readback')
    for row in value['complete_backup_pins']:verify(row['archive_pin'],check)
    for key in ('final_retention_pin','final_receipt_retention_pin'):verify(value[key],check)
    need(type(value['inherited_qualification']) is dict and value['inherited_qualification'],'preserved original qualification')
    previous.validate_budget(value['budget']);return basis


def load_clean(check=lambda:None):
    value,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check);need(rp['sha256']==CLEAN_SHA and rp['size_bytes']+tp['size_bytes']<MIB,'fixed actual clean380 bytes within1MiB')
    basis=validate_clean(value,check);end=previous.strict_terminal(tool,rp,CLEAN_STATUS);previous.validate_budget(end['budget'])
    need(end['source_count']==OLD_SOURCE_COUNT and end['root_count']==ROOT_COUNT and exact(end['outside_usage'],value['outside_usage']) and
         end['binary_count']==len(value['outside_binary_pins']) and exact(end['old_budget'],value['old_resources']['forecast']['values']) and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],
         'actual clean380 terminal covers publication and complete old budget')
    return value,rp,tp,basis


def binary_eligible(role,relative):
    if retained.binary_eligible(role,relative):return True
    io=old.old.old.historical.historical.old.previous
    return role=='build' and relative in {MUTABLE_RELATIVE+'/runtime/'+n for n in io.frozen.RUNTIME_NAMES}


def scan_accounting_roles(check=lambda:None):
    rows={}
    for role,name in ACCOUNTING_PATHS.items():
        root=Path(name);total=source=count=0
        if os.path.lexists(root):
            need(root.resolve()==root and root.is_dir() and not root.is_symlink(),'canonical whole parent accounting root')
            def onerror(error):raise error
            for folder,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
                check()
                for n in dirs:need(stat.S_ISDIR((Path(folder)/n).lstat().st_mode),'parent directory alias')
                for n in files:
                    path=Path(folder)/n;info=path.lstat();need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'exclusive ordinary parent file')
                    total+=info.st_size;source+=info.st_size;count+=1
                    if binary_eligible(role,str(path.relative_to(root))):
                        with path.open('rb') as stream:head=stream.read(8)
                        if header_is_binary(head):source-=info.st_size
                    need(identity(path.lstat())==identity(info),'parent file changed while classified')
        rows[role]=dict(path=name,bytes=total,source_bytes=source,files=count)
    return validate_roles(rows)


scan_roles=scan_accounting_roles


def capture_failure_boundary(check=lambda:None,*,owner_started):
    clean,rp,tp,original=load_clean(check)
    need(not os.path.lexists(PATHS['build']) and not os.path.lexists(PATHS['candidate']),'fresh nested work and unused candidate required')
    sources=dict(clean['source_pins']);sources.update(candidate_sources(check));validate_source_union(clean['source_pins'],sources)
    outside=verify_outside(clean['retained_snapshots'],clean['outside_binary_pins'],check);roles=scan_accounting_roles(check)
    initial={k:dict(bytes=roles[k]['bytes']-outside[k]['bytes'],source_bytes=roles[k]['source_bytes']-outside[k]['source_bytes'],
        files=roles[k]['files']-outside[k]['files']) for k in CHILD_PATHS}
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report_pin=rp,clean_tool_pin=tp,
        old_bridge_pin=clean['old_bridge_pin'],old_bridge_tool_pin=clean['old_bridge_tool_pin'],
        original_source_closure_sha256=digest(clean['source_pins']),source_pins=sources,source_closure_sha256=digest(sources),
        root_paths=clean['old_resources']['root_paths'],retained_snapshots_sha256=digest(clean['retained_snapshots']),
        outside_binary_pins_sha256=digest(clean['outside_binary_pins']),initial_execution_role_usage=initial,
        owner_started=owner_started,budget=previous.Budget(owner_started).facts(),compiler_started=False,transport_started=False)
    hydrated=validate_baseline(value,check,loaded=(clean,rp,tp,original));verify_retained(hydrated,check)
    return publish(BASELINE,value,check),value


capture_retained_baseline=capture_failure_boundary


def validate_baseline(value,check=lambda:None,*,loaded=None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False and
         not any(k in value for k in ('clean_report','original_basis','original_source_pins','boundaries')),'thin immutable pointer bridge')
    clean,rp,tp,original=load_clean(check) if loaded is None else loaded
    need(exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and exact(value['old_bridge_pin'],clean['old_bridge_pin']) and
         exact(value['old_bridge_tool_pin'],clean['old_bridge_tool_pin']) and value['original_source_closure_sha256']==digest(clean['source_pins']) and
         exact(value['root_paths'],clean['old_resources']['root_paths']) and value['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and
         value['outside_binary_pins_sha256']==digest(clean['outside_binary_pins']),'exact referenced baseline and failure inventory')
    validate_source_union(clean['source_pins'],value['source_pins']);need(value['source_closure_sha256']==digest(value['source_pins']),'complete390 digest')
    for p in value['source_pins'].values():verify(p,check)
    initial=value['initial_execution_role_usage'];need(set(initial)==set(CHILD_PATHS),'all initial execution children')
    for role,row in initial.items():
        need(set(row)=={'bytes','source_bytes','files'} and 0<=integer(row['source_bytes'])<=integer(row['bytes']) and integer(row['files'])>=0 and
             row['bytes']+clean['outside_usage'][role]['bytes']<PHYSICAL[role] and row['source_bytes']+clean['outside_usage'][role]['source_bytes']<SOURCE[role],
             'initial child bytes retain complete unchanged parent caps')
    need(initial['build']==dict(bytes=0,source_bytes=0,files=0),'fresh execution work absent at bridge')
    previous.validate_budget(value['budget'])
    base=dict(value,clean_report=clean,original_basis=original,original_source_pins=clean['source_pins'],old_source_pins=clean['source_pins'],
        boundaries=clean['retained_snapshots']);complete_roots(base);return base


def frozen_basis(check=lambda:None):
    value,bp=read(BASELINE,check);base=validate_baseline(value,check)
    actual,ap=read(BASELINE_TOOL,check);end=previous.strict_terminal(actual,bp,BASELINE_STATUS);previous.validate_budget(end['budget'])
    need(end['source_count']==SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],
         'actual thin390 bridge publication')
    return base,dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=value['clean_report_pin'],clean_tool_pin=value['clean_tool_pin'])


def verify_retained(base,check=lambda:None):
    clean=base['clean_report'];kept=retained.verify_retained(base['original_basis'],check)
    need(exact(kept,clean['old_resources']['retained']),'all original228 roots and full reserves preserved')
    verify_outside(clean['retained_snapshots'],clean['outside_binary_pins'],check)
    return dict(original_retained=kept,retained_snapshots_sha256=digest(clean['retained_snapshots']),old_root_count=ROOT_COUNT,
        all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True)


def forecast(clean,*,current_free,materialized_delta,open_unlinked_bytes):
    need(type(materialized_delta) is int,'signed independently measured materialization')
    ledger=clean['forecast'];need(set(ledger['gates'])=={'fresh','source','history','free','output','control','log'} and
         all(v is True for v in ledger['gates'].values()),'all inherited gates remain required')
    values=deepcopy(ledger['values']);old_fd=integer(clean['fd_observation']['bytes']);fd=integer(open_unlinked_bytes)
    need(values['projected_fresh_bytes']-old_fd==FIXED_VALUES['projected_fresh_bytes'] and
         all(values[k]==v for k,v in FIXED_VALUES.items() if k!='projected_fresh_bytes'),'original228 ledger must match exactly before current envelope allocation')
    values['projected_fresh_bytes']+=fd-old_fd+ADDED_PHYSICAL_BYTES+SOURCE_CAP_DELTA_BYTES
    values['projected_source_bytes']+=ADDED_SOURCE_BYTES
    values['projected_history_bytes']+=ADDED_PHYSICAL_BYTES+SOURCE_CAP_DELTA_BYTES
    values['projected_free_after_reserves_bytes']+=integer(current_free)-integer(clean['filesystem_free_bytes'])+materialized_delta-ADDED_PHYSICAL_BYTES-SOURCE_CAP_DELTA_BYTES
    passed=old.old.gates(values,CAPS);passed.update({k:ledger['gates'][k] for k in ('output','control','log')})
    return dict(values=values,gates=passed,budget_blocks=sorted(k for k,v in passed.items() if not v),root_count=ROOT_COUNT,resource_caps=dict(CAPS),
        added_physical_bytes=ADDED_PHYSICAL_BYTES,added_source_bytes=ADDED_SOURCE_BYTES,added_history_bytes=ADDED_PHYSICAL_BYTES+SOURCE_CAP_DELTA_BYTES,source_cap_delta_bytes=SOURCE_CAP_DELTA_BYTES,fresh_cap_delta_bytes=0,
        added_output_reserve_bytes=0,added_native_reserve_bytes=0,all_old_roots_and_reserves_retained=True,**dict.fromkeys(NOT_ADMITTED,False))


def materialized_bytes(pool,ancestor,retained,roles):return old.materialized_bytes(pool,ancestor,retained,roles)


def baseline_materialized_bytes(base):
    r=base['clean_report']['old_resources']
    return materialized_bytes(r['native_pool'],r['ancestor_role_usage'],r['retained_role_usage'],r['role_usage'])+sum(v['bytes'] for v in base['initial_execution_role_usage'].values())


def collect(check=lambda:None,*,owner_started=None,finalization_only=False):
    need(type(finalization_only) is bool,'explicit audit phase');started=time.monotonic() if owner_started is None else owner_started
    base,anchors=frozen_basis(check);sources=current_sources(base,check);retained=verify_retained(base,check)
    bridge,_=old.old.frozen_basis(check);original,_=old.old.old.frozen_basis(check)
    tools,aliases=old.old.old.tools_now(original,check);clean=base['clean_report']['old_resources']
    need(exact(tools,clean['tool_pins']) and exact(aliases,clean['tool_aliases']),'same actual eleven tools and aliases')
    fd=old.old.old.previous.previous.owned_open_unlinked([os.getpid()],check)
    pool=old.old.old.pool_check(check=check,open_unlinked_bytes=fd['bytes'],binary_registry=bridge['native_binary_registry'])
    ancestor=old.old.old.scan_roles(check);past=old.inherited.scan_accounting_roles(check);roles=scan_accounting_roles(check);free=shutil.disk_usage(ROOT).free
    delta=materialized_bytes(pool,ancestor,past,roles)-baseline_materialized_bytes(base)
    ledger=forecast(clean,current_free=free,materialized_delta=delta,open_unlinked_bytes=fd['bytes']);need(all(ledger['gates'].values()),'complete unchanged228 gates')
    outside=base['clean_report']['outside_usage']
    value=dict(schema=SCHEMA,status=STATUS,source_pins=sources,source_count=SOURCE_COUNT,source_closure_sha256=digest(sources),root_count=ROOT_COUNT,
        root_paths=complete_roots(base),roots=complete_roots(base),anchors=anchors,retained=retained,accounting_paths=dict(ACCOUNTING_PATHS),execution_paths=dict(PATHS),
        role_usage=roles,retained_role_usage=past,ancestor_role_usage=ancestor,native_pool=pool,physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),
        external_envelope_bytes=EXTERNAL,forecast=ledger,filesystem_free_bytes=free,fd_observation=fd,materialized_delta_bytes=delta,
        uncredited_initial_new_bytes=sum(v['bytes'] for v in base['initial_execution_role_usage'].values()),execution_outside_usage=outside,
        backup_child_envelope=dict(bytes=PHYSICAL['backup']-outside['backup']['bytes'],source_bytes=SOURCE['backup']-outside['backup']['source_bytes']),
        tool_pins=tools,tool_aliases=aliases,document_pin=pin(DOC,check),owner_started=started,
        budget=previous.Budget(started,worker=finalization_only,finalization_only=finalization_only).facts(),complete_build_admitted=False,**dict.fromkeys(NOT_ADMITTED,False))
    return validate_collected(value,base)


def validate_collected(value,base=None):
    expected_anchors=None
    if base is None:base,expected_anchors=frozen_basis()
    need(value.get('schema')==SCHEMA and value.get('status')==STATUS and value.get('source_count')==SOURCE_COUNT and value.get('root_count')==ROOT_COUNT and
         all(value.get(k) is False for k in (*NOT_ADMITTED,'complete_build_admitted')),'non-authorizing complete390/228 ledger')
    validate_source_union(base['original_source_pins'],value['source_pins'])
    need(exact(value['source_pins'],base['source_pins']) and value['source_closure_sha256']==digest(value['source_pins']) and
         exact(value['root_paths'],complete_roots(base)) and exact(value['roots'],value['root_paths']) and exact(value['accounting_paths'],ACCOUNTING_PATHS) and
         exact(value['execution_paths'],PATHS) and exact(value['physical_envelopes'],PHYSICAL) and exact(value['source_envelopes'],SOURCE) and value['external_envelope_bytes']==EXTERNAL,
         'explicit full parents and exact source/root union')
    anchors=value['anchors'];need(set(anchors)=={'bridge_pin','bridge_tool_pin','clean_report_pin','clean_tool_pin'} and
        anchors['bridge_pin']['path']==str(BASELINE) and anchors['bridge_tool_pin']['path']==str(BASELINE_TOOL) and
        exact(anchors['clean_report_pin'],base['clean_report_pin']) and exact(anchors['clean_tool_pin'],base['clean_tool_pin']) and
        (expected_anchors is None or exact(anchors,expected_anchors)),'actual thin bridge anchors')
    roles=validate_roles(value['role_usage']);past=validate_roles(value['retained_role_usage'],old.inherited.ACCOUNTING_PATHS,old.inherited.PHYSICAL,old.inherited.SOURCE)
    ancestor=validate_roles(value['ancestor_role_usage'],old.old.old.PATHS,old.old.old.PHYSICAL,old.old.old.SOURCE)
    need(exact(roles['candidate'],past['candidate']) and exact(roles['candidate'],ancestor['candidate']) and exact(roles['export'],past['export']),'shared export/candidate charged once')
    fd=integer(value['fd_observation']['bytes']);pool=old.validate_pool(value['native_pool'],fd)
    delta=materialized_bytes(pool,ancestor,past,roles)-baseline_materialized_bytes(base)
    need(type(value['materialized_delta_bytes']) is int and value['materialized_delta_bytes']==delta and
         value['uncredited_initial_new_bytes']==sum(v['bytes'] for v in base['initial_execution_role_usage'].values()),'independent conservative credit')
    clean=base['clean_report'];outside=validate_outside_shape(clean['retained_snapshots'],clean['outside_binary_pins'])
    need(exact(value['execution_outside_usage'],outside) and exact(value['backup_child_envelope'],dict(bytes=PHYSICAL['backup']-outside['backup']['bytes'],
         source_bytes=SOURCE['backup']-outside['backup']['source_bytes'])),'full backup parent and exact residual child')
    for role,row in outside.items():need(roles[role]['bytes']>=row['bytes'] and roles[role]['source_bytes']>=row['source_bytes'] and roles[role]['files']>=row['files'], 'outside files cannot be removed or refunded')
    kept=value['retained'];original=clean['old_resources']
    need(exact(value['tool_pins'],original['tool_pins']) and exact(value['tool_aliases'],original['tool_aliases']) and
         set(kept)=={'original_retained','retained_snapshots_sha256','old_root_count','all_original_roots_and_reserves_retained','readonly_export_unchanged'} and
         exact(kept['original_retained'],original['retained']) and kept['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and
         kept['old_root_count']==ROOT_COUNT and kept['all_original_roots_and_reserves_retained'] is True and kept['readonly_export_unchanged'] is True,'all original failure bytes and full historical reservations')
    ledger=forecast(original,current_free=value['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(ledger,value['forecast']) and all(v is True for v in ledger['gates'].values()),'independent unchanged228 arithmetic')
    finishing=value['budget'].get('finalization_only');need(type(finishing) is bool,'explicit finalization phase')
    previous.validate_budget(value['budget'],worker=finishing,finalization_only=finishing);return value


validate_resources=validate_collected
full_resources=collect


def publish(path,value,check=lambda:None):
    path=Path(path);need(path.parent in (HERE,C) and path.parent.is_dir() and not os.path.lexists(path),'exclusive new child evidence publication')
    raw=previous.raw_json(value);data=gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw
    usage=scan_accounting_roles(check)['control']['bytes'];need(usage+len(data)<PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES,'entire parent22MiB retains final256KiB')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return pin(path,check)
