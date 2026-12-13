"""A fresh execution child within the same complete 228-root resource scope.

All 392 consumed sources and all outside bytes remain immutable. Ten implementation
files and three history readers form an explicit405-source union. No old import-sensitive collector is
called with that union. The thin bridge references original evidence in place.
"""
from __future__ import annotations
from copy import deepcopy
import gzip
import importlib
import json
import tarfile
import hashlib
import os
from pathlib import Path
import shutil
import stat
import sys
import time

HERE=Path(__file__).resolve().parent
C=HERE.parent;PRIOR_C=C.parent;PARENT_C=PRIOR_C.parents[2];ROOT=PARENT_C.parents[2]
PRIOR_SOURCE=PRIOR_C/'SOURCE';AUDIT_OFFLINE=PRIOR_SOURCE/'AUDIT_CANDIDATE'
sys.path[:0]=[str(HERE),str(AUDIT_OFFLINE),str(PRIOR_SOURCE),str(PARENT_C/'SOURCE'),str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_terminal_churn_resources as old
import a1b2a3_terminal_pending_resources as retained

previous=old.previous
need,exact,pin,read,verify,digest,integer=old.need,old.exact,old.pin,old.read,old.verify,old.digest,old.integer
identity,validate_snapshot=old.identity,old.validate_snapshot
verify_pin_tree=old.verify_pin_tree
MIB,GIB=2**20,2**30
DOC=old.DOC;CAPS=dict(fresh_bytes=77*2**27,source_bytes=688*MIB);LIMITS=dict(old.LIMITS)
PHYSICAL,SOURCE=dict(retained.PHYSICAL),dict(retained.SOURCE)
PHYSICAL.update(control=103*MIB//4,backup=29*MIB//4)
SOURCE.update(control=103*MIB//4,build=64*MIB,backup=29*MIB//4)
ADDED_PHYSICAL_BYTES=5*MIB
ADDED_SOURCE_BYTES=5*MIB
SOURCE_CAP_DELTA_BYTES=CAPS['source_bytes']-retained.CAPS['source_bytes']
MUTABLE_RELATIVE='REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05'
STABLE_ANCESTORS=('.', 'REBUILD_02', 'REBUILD_02/REBUILD_03','REBUILD_02/REBUILD_03/REBUILD_04')
ACCOUNTING_PATHS=RESOURCE_PATHS=PARENT_ACCOUNTING_PATHS=dict(old.ACCOUNTING_PATHS)
PATHS=dict(old.PATHS,build=str(Path(old.PATHS['build'])/MUTABLE_RELATIVE),control=str(C))
EXECUTION_PATHS=dict(PATHS)
BACKUP=old.BACKUP/MUTABLE_RELATIVE
CHILD_PATHS=dict(build=PATHS['build'],control=str(C),backup=str(BACKUP))
NEW_RESOURCE_PATHS={}
EXTERNAL=old.EXTERNAL
EXPORT_MANIFEST=old.EXPORT_MANIFEST
SOURCE_COUNT,OLD_SOURCE_COUNT,ROOT_COUNT=405,392,228
RETAINED_SOURCE_COUNT=390
FINAL_RECEIPT_RESERVE_BYTES=256*1024
IMPLEMENTATION_BOUND=532*1024
HISTORY=C/'HISTORY_BRIDGE'
HISTORY_SOURCE_BOUND=84*1024
HISTORY_SCOPE_BOUND=320*1024
HISTORY_DOCUMENT_BASE_BYTES=696379
HISTORY_LOSS_BYTES=282408127
HISTORY_RETAINED_SCHEMA='SPOT_TERMINAL_AUDIT_HISTORY_DISPOSITION_V2'
NEW_SOURCE_NAMES=('a1b2a3_terminal_audit_resources.py','a1b2a3_terminal_audit_preparation.py',
 'prefix_forward_terminal_audit_supervisor.py','prefix_forward_terminal_audit_worker.py',
 'a1b2a3_terminal_audit_binding.py','a1b2a3_terminal_audit_binding_resources.py',
 'process_audit_native_validation.py','test_prefix_forward_terminal_audit_entry.py',
 'test_a1b2a3_terminal_audit_preparation.py','test_a1b2a3_terminal_audit_binding.py')
AUDIT_NAMES=('audit_context.py','test_audit_context.py')
CLEAN_REPORT=C/'CLEAN_392_BASE.json.gz';CLEAN_TOOL=C/'CLEAN_392_BASE_TOOL_RETURN.json.gz'
CLEAN_SHA='bf1fa774b1d4d0ec81aee583bdc11718fcf31484fba0d0313b419a598d1dda67'
CLEAN_SCHEMA='SPOT_TERMINAL_AUDIT_CLEAN392_BASE_V1'
CLEAN_STATUS='PASS_CLEAN392_RETAINED_228_NO_BUILD'
DIRECTORY_ANCHOR=C/'BUILD_PARENT_DIRECTORY_ANCHOR_001.json.gz'
DIRECTORY_ANCHOR_TOOL=C/'BUILD_PARENT_DIRECTORY_ANCHOR_001_TOOL_RETURN.json.gz'
DIRECTORY_ANCHOR_SHA='3297afec42241f5722a2a7be0fad3d1e29507e81dd62374cdc360fe6778c0b6b'
DIRECTORY_ANCHOR_TOOL_SHA='660222db959ac0acdd93e66609a7d112df472db77394f5dced01578323cfc0fc'
DIRECTORY_ANCHOR_SCHEMA='SPOT_TERMINAL_AUDIT_BUILD_PARENT_ANCHOR_V1'
DIRECTORY_ANCHOR_STATUS='PASS_EMPTY_BUILD_PARENT_ANCHOR_NO_BUILD'
BASELINE=C/'RETRY_BASELINE_002.json.gz';BASELINE_TOOL=C/'RETRY_BASELINE_002_TOOL_RETURN.json'
BASELINE_SCHEMA='SPOT_TERMINAL_AUDIT_RETAINED_228_BASELINE_V2'
BASELINE_STATUS='PASS_RETAINED_228_AUDIT_BASELINE_NO_BUILD'
SCHEMA='SPOT_TERMINAL_AUDIT_COMPLETE_RESOURCE_AUDIT_V2'
STATUS='PASS_AUDIT_RESOURCES_READONLY_NOT_AUTHORIZATION'
NOT_ADMITTED=old.NOT_ADMITTED
FIXED_VALUES=dict(projected_fresh_bytes=10304454874,projected_source_bytes=716177034,projected_history_bytes=59250238209)


def implementation_source_paths():return {str(HERE/name) for name in NEW_SOURCE_NAMES}


def history_source_paths():
    return {str(HISTORY/'historical_evidence_bridge.py'),str(HISTORY/'test_historical_evidence_bridge.py'),
            str(C/'HISTORICAL_205_FORENSIC_READER_001.py')}


def new_source_paths():return implementation_source_paths()|history_source_paths()


def validate_source_union(original,sources,*,modules=None):
    need(type(original) is dict and len(original)==OLD_SOURCE_COUNT,'exact frozen392 sources')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and set(sources)==set(original)|new_source_paths() and
         all(exact(sources[n],p) for n,p in original.items()) and all(n==p.get('path') for n,p in sources.items()),
         'unchanged mixed392 plus ten implementations and three explicit history readers')
    need(sum(integer(sources[n]['size_bytes']) for n in implementation_source_paths())<IMPLEMENTATION_BOUND,'ten-source532KiB internal allocation')
    need(sum(integer(sources[n]['size_bytes']) for n in history_source_paths())<HISTORY_SOURCE_BOUND,'three history sources84KiB internal allocation')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name=getattr(module,'__file__',None)
        if name:
            for path in {Path(name).absolute(),Path(name).resolve()}:
                if path.is_relative_to(ROOT) and path.suffix=='.py':need(str(path) in sources,'undeclared project import: '+str(path))
    return sources


def candidate_sources(check=lambda:None):return {name:pin(name,check) for name in sorted(new_source_paths())}


def current_sources(base=None,check=lambda:None):
    if base is None:base,_=frozen_basis(check)
    sources=dict(base['original_source_pins']);sources.update(candidate_sources(check))
    need(exact(sources,base['source_pins']),'new405 source identity changed')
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
    """Recompute the sealed 390-source ledger without its loaded-module guard."""
    need(report['schema']==retained.SCHEMA and report['status']==retained.STATUS and report['source_count']==RETAINED_SOURCE_COUNT and
         report['root_count']==ROOT_COUNT and exact(report['source_pins'],basis['source_pins']) and
         report['source_closure_sha256']==digest(report['source_pins']) and exact(report['root_paths'],retained.complete_roots(basis)) and
         exact(report['roots'],report['root_paths']),'sealed original390/228 scope')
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
         value['compiler_started'] is False and value['transport_started'] is False,'fixed actual prior390 bridge')
    end=previous.strict_terminal(tool,bp,retained.BASELINE_STATUS);previous.validate_budget(end['budget'])
    prior,rp,tp,original=retained.load_clean(check)
    need(exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and
         exact(value['old_bridge_pin'],prior['old_bridge_pin']) and exact(value['old_bridge_tool_pin'],prior['old_bridge_tool_pin']) and
         value['original_source_closure_sha256']==digest(prior['source_pins']) and exact(value['root_paths'],prior['old_resources']['root_paths']) and
         value['retained_snapshots_sha256']==digest(prior['retained_snapshots']) and value['outside_binary_pins_sha256']==digest(prior['outside_binary_pins']), 'prior thin references intact')
    sources=value['source_pins'];need(len(sources)==RETAINED_SOURCE_COUNT and exact(sources,clean['old_source_pins']) and
         set(sources)==set(prior['source_pins'])|retained.new_source_paths() and all(exact(sources[n],p) for n,p in prior['source_pins'].items()) and
         all(n==p['path'] for n,p in sources.items()) and value['source_closure_sha256']==digest(sources), 'prior mixed380 plus exact10 remain unchanged')
    for p in sources.values():verify(p,check)
    initial=value['initial_execution_role_usage'];need(set(initial)==set(CHILD_PATHS),'all three original child records')
    for role,row in initial.items():
        need(set(row)=={'bytes','source_bytes','files'} and 0<=integer(row['source_bytes'])<=integer(row['bytes']) and integer(row['files'])>=0 and
             row['bytes']+prior['outside_usage'][role]['bytes']<retained.PHYSICAL[role] and row['source_bytes']+prior['outside_usage'][role]['source_bytes']<retained.SOURCE[role], 'original child caps')
    need(initial['build']==dict(bytes=0,source_bytes=0,files=0),'prior bridge had no work')
    previous.validate_budget(value['budget']);need(end['source_count']==RETAINED_SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'original actual bridge terminal covers publication')
    return dict(value,clean_report=prior,original_basis=original,original_source_pins=prior['source_pins'],old_source_pins=prior['source_pins'],boundaries=prior['retained_snapshots'])


def validate_retained_audit_pure(record,sources,added):
    snapshots=record['new_source_snapshots']
    need(exact(record['source_pins'],sources) and record['source_count']==OLD_SOURCE_COUNT and
         record['source_closure_sha256']==digest(sources) and type(snapshots) is dict and set(snapshots)==set(added) and
         record['retained_count']==946 and record['new_count']==21 and record['count']==967 and record['source_pins_unchanged'] is True and
         record['declared']==record['executed'] and len(record['declared'])==967 and len(set(record['declared']))==967 and
         all(record[k]==0 for k in ('errors','failures','skipped')) and
         all(record[k] is False for k in ('build_qualified','compiler_started','execution_admitted','native_started','transport_started')),
         'complete inherited offline392 pure coverage without build authority')
    for name,text in snapshots.items():
        need(type(text) is str,'preserved original audit source text')
        raw=text.encode('utf-8');p=added[name]
        need(p['path']==name and len(raw)==p['size_bytes'] and hashlib.sha256(raw).hexdigest()==p['sha256'],
             'actual audit pure source snapshot reproduces exact original bytes')
    return record


def validate_clean(value,check=lambda:None):
    need(value.get('schema')==CLEAN_SCHEMA and value.get('status')==CLEAN_STATUS and value['source_count']==OLD_SOURCE_COUNT and
         all(value.get(k) is False for k in ('compiler_started','initialization_started','transport_started')),'actual preserved392 clean boundary')
    basis=load_original_basis(value,check);report=recorded_original_resources(value['old_resources'],basis)
    original,added,sources=value['old_source_pins'],value['audit_source_pins'],value['source_pins']
    need(exact(original,report['source_pins']) and set(added)=={str(AUDIT_OFFLINE/n) for n in AUDIT_NAMES} and
         len(sources)==OLD_SOURCE_COUNT and exact(sources,dict(original,**added)) and value['source_closure_sha256']==digest(sources) and
         exact(value['old_anchors'],report['anchors']) and exact(value['old_bridge_pin'],value['old_anchors']['bridge_pin']) and
         exact(value['old_bridge_tool_pin'],value['old_anchors']['bridge_tool_pin']),'original390 and frozen offline audit2')
    for name,p in sources.items():need(name==p['path'],'source name');verify(p,check)
    for p in value['old_anchors'].values():verify(p,check)
    usage=validate_outside_shape(value['retained_snapshots'],value['outside_binary_pins']);need(exact(usage,value['outside_usage']),'independent frozen debts')
    validate_document_archive(value['document_archive'],check)
    need(exact(value['approved_caps'],CAPS) and exact(value['limits'],LIMITS) and value['user_statement']=='continue' and
         type(value['authorization_context']) is str and '9.625 GiB/688 MiB' in value['authorization_context'] and
         'no initialization or transport is started' in value['authorization_context'],'actual user words plus concrete prior proposal context')
    proposal,pp=read(value['proposal_pin']['path'],check);actual,ap=read(value['proposal_tool_pin']['path'],check)
    previous.strict_terminal(actual,pp,proposal['status'])
    need(exact(pp,value['proposal_pin']) and exact(ap,value['proposal_tool_pin']) and exact(proposal,value['proposal']) and
         exact(proposal['proposed_caps'],CAPS) and exact(proposal['proposed_mib'],dict(
             control_physical_and_source=25,backup_physical_and_source=7,build_physical=512,build_source=64,
             export_physical_and_source=32,candidate_physical=96,candidate_source=2)) and
         proposal['status']=='PROPOSED_ONLY_NOT_ADMITTED' and proposal['build_admitted'] is False and
         proposal['transport_authorized'] is False and proposal['initialization_authorized'] is False,
         'actual exact proposal precedes this explicit authorization')
    first,fp=read(value['proposal_base_pin']['path'],check);first_tool,ftp=read(value['proposal_base_tool_pin']['path'],check)
    previous.strict_terminal(first_tool,fp,first['status'])
    need(exact(fp,value['proposal_base_pin']) and exact(ftp,value['proposal_base_tool_pin']) and
         exact(proposal['base_proposal_pin'],fp) and exact(proposal['base_tool_pin'],ftp) and
         exact(first['proposed_caps'],CAPS),'both immutable proposal versions retained')
    prep,prepp=read(value['old_preparation_pin']['path'],check)
    need(exact(prepp,value['old_preparation_pin']) and prepp['path']==str(PRIOR_C/'PREPARATION_BUILD.json.gz') and
         exact(prep['source_pins'],original) and exact(prep['readonly_export_pin'],value['readonly_export_pin']) and
         value['readonly_export_pin']['path']==str(EXPORT_MANIFEST),'persistent sealed readonly export role')
    gate,gp=read(value['failed_build_pin']['path'],check);actual,ap=read(value['failed_build_tool_pin']['path'],check)
    need(exact(gp,value['failed_build_pin']) and exact(ap,value['failed_build_tool_pin']) and gp['path']==str(PRIOR_C/'BUILD_GATE.json.gz') and
         ap['path']==str(PRIOR_C/'BUILD_TOOL_RETURN.json') and exact(gate['source_pins'],original),'consumed build failure remains evidence')
    end=old.inherited.failed_terminal(actual,gp,gate);need(exact(end,value['failed_terminal']),'exact original failed terminal')
    for key in ('audit_pure','audit_actual','audit_readback','final_closeout'):
        record,rp=read(value[key+'_pin']['path'],check);actual,tp=read(value[key+'_tool_pin']['path'],check)
        need(exact(rp,value[key+'_pin']) and exact(tp,value[key+'_tool_pin']),'actual immutable qualification record')
        previous.strict_terminal(actual,rp,record['status'])
        if key=='audit_pure':validate_retained_audit_pure(record,sources,added)
        if key in ('audit_actual','audit_readback'):
            need(record['source_count']==392 and exact(record['source_pins'],sources) and
                 record['source_closure_sha256']==digest(sources) and exact(record['pure_pin'],value['audit_pure_pin']) and
                 exact(record['pure_tool_pin'],value['audit_pure_tool_pin']) and
                 record['compiler_started'] is False and record['transport_started'] is False and record['host_admitted'] is False,
                 'offline392 proof never upgrades historical390 or admits402')
        if key=='audit_actual':
            result=record['result'];need(record['failure'] is None and record['build_retried'] is False and
                 0<record['elapsed_seconds']<20 and 0<record['peak_rss_bytes']<512*MIB and
                 result['original_qualification_source_count']==390 and result['audit_source_count']==392 and
                 result['resource_root_count']==228 and result['context_closed'] is True and
                 result['audit_published'] is False and result['build_authorized'] is False and
                 all(result['validation_counts'][k]==1 for k in ('basis','baseline','retained','qualification','live_accounting')),
                 'actual single-phase20second392 read-only result')
            rr=result['resources'];need(exact(rr['source_pins'],sources) and exact(rr['original_source_pins'],original),
                 'audit implementation and original qualification are distinct')
            recorded_original_resources(dict(rr,schema=retained.SCHEMA,status=retained.STATUS,source_pins=original,
                source_count=390,source_closure_sha256=digest(original)),basis)
        if key=='audit_readback':
            need(exact(record['actual_pin'],value['audit_actual_pin']) and exact(record['actual_tool_pin'],value['audit_actual_tool_pin']) and
                 record['old_390_qualifications_unchanged'] is True and record['old_build_failure_preserved'] is True and
                 record['new_runtime_exists'] is False,'independent frozen failure and historical qualification readback')
    for row in value['complete_backup_pins']:verify(row['archive_pin'],check)
    for key in ('final_retention_pin','final_receipt_retention_pin'):verify(value[key],check)
    need(type(value['inherited_qualification']) is dict and value['inherited_qualification'],'preserved original qualification')
    previous.validate_budget(value['budget']);return basis


def derive_clean(raw,rp,tp,anchor,ap,atp):
    """Authenticate one zero-file parent addition without rewriting the raw audit."""
    relative=str(Path(MUTABLE_RELATIVE).parent);parent=str(Path(PATHS['build']).parent)
    need(rp['path']==str(CLEAN_REPORT) and rp['sha256']==CLEAN_SHA and tp['path']==str(CLEAN_TOOL) and
         ap['path']==str(DIRECTORY_ANCHOR) and ap['sha256']==DIRECTORY_ANCHOR_SHA and
         atp['path']==str(DIRECTORY_ANCHOR_TOOL) and atp['sha256']==DIRECTORY_ANCHOR_TOOL_SHA,
         'fixed original audit and explicit directory supplement identities')
    need('derived_boundary' not in raw and anchor['schema']==DIRECTORY_ANCHOR_SCHEMA and anchor['status']==DIRECTORY_ANCHOR_STATUS and
         exact(anchor['raw_clean_pin'],rp) and exact(anchor['raw_clean_tool_pin'],tp) and
         anchor['parent_path']==parent and anchor['parent_relative']==relative and anchor['before_absent'] is True and
         anchor['children_at_creation']==[] and anchor['new_build_path']==PATHS['build'] and anchor['new_build_absent'] is True and
         anchor['candidate_path']==PATHS['candidate'] and anchor['current_candidate_absent'] is True and
         anchor['all_old_files_verified'] is True and anchor['all_other_snapshot_entries_unchanged'] is True,
         'only the previously absent empty build parent was materialized')
    rows=raw['retained_snapshots'];build=rows['build'];stable=anchor['created_parent_identity'];full=anchor['created_parent_full_identity']
    need(anchor['raw_snapshot_sha256']==digest(rows) and anchor['raw_source_sha256']==digest(raw['source_pins']) and
         exact(anchor['old_file_counts'],{role:len(row['files']) for role,row in rows.items()}) and
         type(stable) is list and len(stable)==5 and type(full) is list and len(full)==7 and
         all(type(v) is int and v>=0 for v in stable+full) and stable[:3]==full[:3] and stat.S_ISDIR(stable[2]) and full[3]>0 and
         stable[3:]==build['directories']['.'][3:] and relative not in build['directories'] and
         all(not Path(name).is_relative_to(relative) for name in (*build['files'],*build['directories'])),
         'unchanged original files and precise newly created ordinary parent identity')
    value=deepcopy(raw);value['retained_snapshots']['build']['directories'][relative]=deepcopy(stable)
    validate_snapshots_shape(value['retained_snapshots'])
    need(anchor['effective_snapshot_sha256']==digest(value['retained_snapshots']),'actual post-mkdir snapshot is exactly the derived boundary')
    value['derived_boundary']=dict(raw_clean_pin=deepcopy(rp),raw_clean_tool_pin=deepcopy(tp),anchor_pin=deepcopy(ap),anchor_tool_pin=deepcopy(atp),
        raw_snapshot_sha256=digest(rows),effective_snapshot_sha256=digest(value['retained_snapshots']),
        added_directory=dict(role='build',relative=relative,identity=deepcopy(stable)),derivation='one-empty-build-parent-directory',
        previous_attempt_pins=deepcopy(anchor['previous_attempt_pins']))
    return value


def load_clean(check=lambda:None):
    raw,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    anchor,ap=read(DIRECTORY_ANCHOR,check);actual,atp=read(DIRECTORY_ANCHOR_TOOL,check)
    need(sum(p['size_bytes'] for p in (ap,atp))<16*1024 and sum(p['size_bytes'] for p in (rp,tp,ap,atp))<MIB,
         'raw audit plus independent small supplement remain within1MiB')
    value=derive_clean(raw,rp,tp,anchor,ap,atp)
    end=previous.strict_terminal(actual,ap,DIRECTORY_ANCHOR_STATUS);previous.validate_budget(anchor['budget']);previous.validate_budget(end['budget'])
    need(exact(anchor['limits'],LIMITS) and exact(anchor['approved_caps'],CAPS) and anchor['source_count']==OLD_SOURCE_COUNT and anchor['root_count']==ROOT_COUNT and
         all(anchor[k] is False for k in ('compiler_started','native_started','initialization_started','transport_started','execution_admitted')) and
         end['source_count']==OLD_SOURCE_COUNT and end['root_count']==ROOT_COUNT and exact(end['created_parent_identity'],anchor['created_parent_identity']) and
         end['budget']['elapsed_seconds']>=anchor['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=anchor['budget']['peak_rss_bytes'],
         'actual empty-parent publication preserves every time, memory and no-execution limit')
    mkdir=anchor['mkdir_operation'];need(mkdir['path']==str(Path(PATHS['build']).parent) and mkdir['mode']==0o700 and
         mkdir['returned_successfully'] is True and type(mkdir['started_monotonic']) in (int,float) and
         type(mkdir['finished_monotonic']) in (int,float) and 0<mkdir['started_monotonic']<=mkdir['finished_monotonic'],
         'actual single mkdir syscall succeeded before the sealed snapshot')
    attempts=anchor['previous_attempt_pins'];names=('BUILD_PARENT_DIRECTORY_ANCHOR_PREWRITE_FAILED_001_TOOL_RETURN.json.gz',
        'BUILD_PARENT_DIRECTORY_RESET_001.json.gz','BUILD_PARENT_DIRECTORY_RESET_001_TOOL_RETURN.json.gz')
    need(type(attempts) is list and [row['path'] for row in attempts]==[str(C/name) for name in names],'original failed publication and empty reset retained')
    for row in attempts:verify(row,check)
    basis=validate_clean(value,check);end=previous.strict_terminal(tool,rp,CLEAN_STATUS);previous.validate_budget(end['budget'])
    need(end['source_count']==OLD_SOURCE_COUNT and end['root_count']==ROOT_COUNT and exact(end['outside_usage'],value['outside_usage']) and
         end['binary_count']==len(value['outside_binary_pins']) and exact(end['old_budget'],value['old_resources']['forecast']['values']) and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],
         'actual clean392 terminal covers publication and complete old budget')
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
    history_origin=load_history_origin(clean,check)
    need(not os.path.lexists(PATHS['build']) and not os.path.lexists(PATHS['candidate']),'fresh nested work and unused candidate required')
    sources=dict(clean['source_pins']);sources.update(candidate_sources(check));validate_source_union(clean['source_pins'],sources)
    outside=verify_outside(clean['retained_snapshots'],clean['outside_binary_pins'],check);roles=scan_accounting_roles(check)
    initial={k:dict(bytes=roles[k]['bytes']-outside[k]['bytes'],source_bytes=roles[k]['source_bytes']-outside[k]['source_bytes'],
        files=roles[k]['files']-outside[k]['files']) for k in CHILD_PATHS}
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report_pin=rp,clean_tool_pin=tp,
        directory_anchor=clean['derived_boundary'],history_evidence_pins=history_origin['evidence_pins'],
        old_bridge_pin=clean['old_bridge_pin'],old_bridge_tool_pin=clean['old_bridge_tool_pin'],
        original_source_closure_sha256=digest(clean['source_pins']),source_pins=sources,source_closure_sha256=digest(sources),
        root_paths=clean['old_resources']['root_paths'],retained_snapshots_sha256=digest(clean['retained_snapshots']),
        outside_binary_pins_sha256=digest(clean['outside_binary_pins']),initial_execution_role_usage=initial,
        owner_started=owner_started,budget=previous.Budget(owner_started).facts(),compiler_started=False,transport_started=False)
    hydrated=validate_baseline(value,check,loaded=(clean,rp,tp,original),history_origin=history_origin);verify_retained(hydrated,check)
    return publish(BASELINE,value,check),value


capture_retained_baseline=capture_failure_boundary


def validate_baseline(value,check=lambda:None,*,loaded=None,history_origin=None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False and
         not any(k in value for k in ('clean_report','original_basis','original_source_pins','boundaries')),'thin immutable pointer bridge')
    clean,rp,tp,original=load_clean(check) if loaded is None else loaded
    if history_origin is None:history_origin=load_history_origin(clean,check)
    need(exact(value['history_evidence_pins'],history_origin['evidence_pins']),'fixed retained402 archive and six-root evidence')
    need(exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and exact(value['directory_anchor'],clean['derived_boundary']) and exact(value['old_bridge_pin'],clean['old_bridge_pin']) and
         exact(value['old_bridge_tool_pin'],clean['old_bridge_tool_pin']) and value['original_source_closure_sha256']==digest(clean['source_pins']) and
         exact(value['root_paths'],clean['old_resources']['root_paths']) and value['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and
         value['outside_binary_pins_sha256']==digest(clean['outside_binary_pins']),'exact referenced baseline and failure inventory')
    validate_source_union(clean['source_pins'],value['source_pins']);need(value['source_closure_sha256']==digest(value['source_pins']),'complete405 digest')
    for p in value['source_pins'].values():verify(p,check)
    initial=value['initial_execution_role_usage'];need(set(initial)==set(CHILD_PATHS),'all initial execution children')
    for role,row in initial.items():
        need(set(row)=={'bytes','source_bytes','files'} and 0<=integer(row['source_bytes'])<=integer(row['bytes']) and integer(row['files'])>=0 and
             row['bytes']+clean['outside_usage'][role]['bytes']<PHYSICAL[role] and row['source_bytes']+clean['outside_usage'][role]['source_bytes']<SOURCE[role],
             'initial child bytes retain complete unchanged parent caps')
    need(initial['build']==dict(bytes=0,source_bytes=0,files=0),'fresh execution work absent at bridge')
    previous.validate_budget(value['budget'])
    base=dict(value,clean_report=clean,original_basis=original,original_source_pins=clean['source_pins'],old_source_pins=clean['source_pins'],
        boundaries=clean['retained_snapshots'],history_origin=history_origin);complete_roots(base);return base


def frozen_basis(check=lambda:None):
    value,bp=read(BASELINE,check);base=validate_baseline(value,check)
    actual,ap=read(BASELINE_TOOL,check);end=previous.strict_terminal(actual,bp,BASELINE_STATUS);previous.validate_budget(end['budget'])
    need(end['source_count']==SOURCE_COUNT and end['root_count']==ROOT_COUNT and
         end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],
         'actual thin405 bridge publication')
    return base,dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=value['clean_report_pin'],clean_tool_pin=value['clean_tool_pin'])


HISTORY_FIXED = {
 'forensic':('HISTORICAL_205_DRIFT_001.json.gz','ff65e061a55aa117e066bd771653b2c098c0308618116e284fcc2e96d154e3a6'),
 'forensic_tool':('HISTORICAL_205_DRIFT_001_TOOL_RETURN.json.gz','b48754532ad2e49040dcdb19410c7a851d0be99493f4c62b0f28aeeb67e8c23c'),
 'old402_pure':('SOURCE/PURE_002.json.gz','1c9504ea2d6f017f8c580e846374e0c9ab50a8c22b29cd197f6f1ad5ef5d1724'),
 'old402_pure_tool':('SOURCE/PURE_002_TOOL_RETURN.json.gz','cbbfc20d7c92a372c3a2ee535fd8bda83c4620422dd460ca52199500fe005e89'),
 'history_pure':('HISTORY_BRIDGE/PURE_004.json.gz','0ac861000e2b9834777c09b199ddd8be147de7db38e47fb67b0599a4de5d2a27'),
 'history_pure_tool':('HISTORY_BRIDGE/PURE_004_TOOL_RETURN.json.gz','43e89c2fa5fa992b8ec9a5f968e7e24bb2e4faf27d6fafbafdd973212deb8e59'),
 'history_readonly':('HISTORY_BRIDGE/READONLY_004.json.gz','2de2f887c02eed059e37e36fc1bdb8658d6ff2f257550eff656da37002de1d3e'),
 'history_readonly_tool':('HISTORY_BRIDGE/READONLY_004_TOOL_RETURN.json.gz','bad1180c8e08ade8e10fb0ed5fe4ff33d47591fef7da35957d1328a1f86499ef'),
}
LATER23_FIELDS=('schema','status','later_root_count','later_root_paths','root_count','anchors','rules',
 'original205_record_sha256','original205_record_is_historical_only','old205_gate_evaluated_here',
 'old205_acceptance_recreated','historical_charges_and_reserves_refunded_bytes',
 'full_global_budget_recertified','production_admitted','all_current_files_retained')


def history_module():
    if str(HISTORY) not in sys.path:sys.path.insert(0,str(HISTORY))
    module=importlib.import_module('historical_evidence_bridge')
    need(Path(module.__file__).resolve()==HISTORY/'historical_evidence_bridge.py','exact declared history implementation')
    return module


def later23_projection(value):
    need(value.get('schema')=='SPOT_LATER23_ORIGINAL_RULES_READONLY_V1' and
         value.get('status')=='PASS_LATER23_COMPONENT_RULES_NOT_PRODUCTION_ADMISSION' and
         value.get('later_root_count')==23 and value.get('root_count')==228 and
         len(value.get('later_root_paths',()))==23 and len(set(value['later_root_paths']))==23 and
         len(value.get('rules',()))==25 and all(row.get('passed') is True for row in value['rules']) and
         value.get('original205_record_is_historical_only') is True and
         value.get('historical_charges_and_reserves_refunded_bytes')==0 and
         all(value.get(k) is False for k in ('old205_gate_evaluated_here','old205_acceptance_recreated',
              'full_global_budget_recertified','production_admitted','all_current_files_retained')),
         'exact25 later rules; no old205 acceptance')
    return {k:deepcopy(value[k]) for k in LATER23_FIELDS}


def load_history_origin(clean,check=lambda:None):
    h=history_module();values={};pins={}
    for role,(relative,sha) in HISTORY_FIXED.items():
        value,p=read(C/relative,check);need(p['sha256']==sha,'fixed history origin: '+role)
        values[role]=value;pins[role]=p
    forensic=values['forensic'];pure=values['old402_pure'];proof=values['history_readonly']
    h.strict_terminal(values['forensic_tool'],pins['forensic'],'PASS_FORENSIC_READBACK_GLOBAL_ADMISSION_FAILED')
    pend=h.strict_terminal(values['old402_pure_tool'],pins['old402_pure'],'PASS_TERMINAL_AUDIT_CANDIDATE_PURE')
    h.strict_terminal(values['history_readonly_tool'],pins['history_readonly'],h.STATUS)
    previous.validate_budget(pure['budget']);previous.validate_budget(pend['budget'])
    need(pend['budget']['elapsed_seconds']>=pure['budget']['elapsed_seconds'] and
         pend['budget']['peak_rss_bytes']>=pure['budget']['peak_rss_bytes'] and
         pure['source_count']==402 and pure['count']==1097 and pure['declared']==pure['executed'] and
         len(pure['declared'])==len(set(pure['declared']))==1097 and
         all(pure[k]==0 for k in ('failures','errors','skipped')) and pure['source_pins_unchanged'] is True and
         pure['compiler_started'] is False and pure['transport_started'] is False,
         '1097 tests only qualify old402')
    original=pure['source_pins'];names=implementation_source_paths()
    need(set(original)==set(clean['source_pins'])|names and len(original)==402 and
         all(exact(original[n],row) for n,row in clean['source_pins'].items()) and
         digest(original)==pure['source_closure_sha256']==forensic['sources']['source_closure_sha256'] and
         exact(forensic['sources']['pure402_pin'],pins['old402_pure']), 'old392 live; ten archive subjects')
    retention,rp=read(BACKUP/'AUDIT_IMPLEMENTATION_002_RETENTION.json.gz',check)
    need(rp['sha256']=='7c8337d7bfa3f81145ba3b3e49edaf9b362b017f58a6d0fcf133442359660ec4' and
         retention['status']=='PASS_ALL_ORIGINAL_BYTES_RESTORED' and
         exact(retention['source_pins'],{n:original[n] for n in names}) and retention['files']==10,
         'original ten-source archive')
    saved_archive=retention['archive_pin'];archive=pin(saved_archive['path'],check)
    need(exact(archive,saved_archive),'old archive retains its full original identity')
    need(archive['path']==str(BACKUP/'AUDIT_IMPLEMENTATION_002.tar.xz') and
         archive['sha256']=='2904001eb8815cbe3aada633412baa0690b91771bdf43f407c18f4d338d8a9bb','fixed archived402 implementation')
    wanted={str(Path(n).relative_to(ROOT)):original[n] for n in names};seen=set();total=0
    with tarfile.open(archive['path'],mode='r|xz') as stream:
        for member in stream:
            check();need(member.isfile() and member.name in wanted and member.name not in seen,'old archive member')
            row=wanted[member.name];need(member.size==row['size_bytes'],'archived old source size')
            sha=hashlib.sha256();size=0
            with stream.extractfile(member) as inp:
                while chunk:=inp.read(65536):check();sha.update(chunk);size+=len(chunk);total+=len(chunk)
            need(size==row['size_bytes'] and sha.hexdigest()==row['sha256'],'old ten original bytes recovered');seen.add(member.name)
    need(seen==set(wanted) and total==retention['bytes']==521593,'complete historical402 source archive')
    verify(archive,check);pins.update(old402_retention=rp,old402_archive=archive)
    hp=values['history_pure'];h.strict_terminal(values['history_pure_tool'],pins['history_pure'],'PASS_READONLY_BRIDGE_PURE_NOT_ADMISSION')
    need(hp['tests']==27 and hp['declared']==hp['executed'] and len(set(hp['declared']))==27 and
         all(hp[k]==0 for k in ('failures','errors','skipped')) and hp['new_source_original_bytes_restored'] is True,
         'historical27 reader tests, never current405 qualification')
    ha=hp['source_archive_pin'];verify(ha,check)
    need(ha['path']==str(HISTORY/'SOURCE_SNAPSHOT_004.tar.xz') and
         ha['sha256']=='fc6b8affeb6668f8649a82a864b8317cab6a7e7b0da13c3cbee708ae28656d65','fixed original reader archive')
    with tarfile.open(ha['path'],mode='r:xz') as stream:
        members=stream.getmembers();need(len(members)==3 and {x.name for x in members}=={'MANIFEST.json',*h.NEW_NAMES} and
            all(x.isfile() for x in members),'exact historical reader archive')
        manifest=json.load(stream.extractfile('MANIFEST.json'));need(exact(manifest,hp['source_identity']),'original reader manifest')
        hs=manifest['new_source_pins'];need(set(hs)==history_source_paths() and
            exact(hs,proof['source_identity']['reader_entry_source_pins']) and
            exact(manifest['frozen402_pure_pin'],pins['old402_pure']) and
            digest(dict(original,**hs))==manifest['source_closure_sha256']==proof['source_identity']['declared_execution_union_sha256'],
            'original reader405 is distinct from current production405')
        for name in h.NEW_NAMES:
            check();data=stream.extractfile(name).read();row=hs[str(HISTORY/name)]
            need(len(data)==row['size_bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],'old reader source bytes')
    verify(ha,check);pins['history_source_archive']=ha
    baseline,bp=read(forensic['baseline_pin']['path'],check)
    need(exact(bp,forensic['baseline_pin']),'old205 pin');pins['old205_baseline']=bp
    expected=baseline['snapshot']['old205'];observed={}
    for name,row in expected.items():
        item=forensic['root_comparison'][name]['current']
        observed[name]=dict({k:v for k,v in item.items() if k not in ('symlink_count','symlinks_sha256')},symlinks={}) if name in h.LOST else row
    reference=h.validate_history(expected,observed,forensic)
    need(exact(proof['history'],reference) and proof['root_count']==228 and
         proof['global_admission']=='FAIL_OLD205_BOUNDARY' and proof['production_gate_migrated'] is False and
         proof['full_global_budget_recertified'] is False and proof['later23_original_rules_independently_rechecked'] is True and
         exact(proof['forensic_pin'],pins['forensic']) and exact(proof['baseline_pin'],bp), 'history-only readback')
    for role in ('forensic_reader_pin','failed_bridge_tool_pin'):
        verify(forensic[role],check);pins[role]=forensic[role]
    need(pins['forensic_reader_pin']['path']==str(C/'HISTORICAL_205_FORENSIC_READER_001.py') and
         pins['forensic_reader_pin']['sha256']==h.READER_SHA and exact(pins['forensic_reader_pin'],hs[str(h.READER)]),'unchanged forensic reader role')
    return dict(evidence_pins=pins,expected205=expected,forensic=forensic,history_reference=reference,
        later23_reference=later23_projection(proof['later23_component_rules']),
        old402_pure_count=1097,old402_source_sha256=digest(original),old402_is_current_qualification=False)


def history_bridge_pins(base):
    origin=base['history_origin'];pins=origin['evidence_pins']
    need(exact(pins,base['history_evidence_pins']) and origin['old402_pure_count']==1097 and
         origin['old402_is_current_qualification'] is False,'sealed historical pointers')
    return dict(pins)


def validate_retained(value,base):
    origin=base['history_origin'];clean=base['clean_report'];d=value['current_disposition']
    need(set(value)=={'schema','historical_record','current_disposition','history_evidence_pins',
         'retained_snapshots_sha256','old_root_count','all_original_roots_and_reserves_retained','readonly_export_unchanged'} and
         value['schema']==HISTORY_RETAINED_SCHEMA and exact(value['historical_record'],clean['old_resources']['retained']) and
         exact(value['history_evidence_pins'],history_bridge_pins(base)) and value['old_root_count']==228 and
         value['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and
         value['all_original_roots_and_reserves_retained'] is True and value['readonly_export_unchanged'] is True,
         'history/current split and retained charges')
    need(set(d)=={'schema','history','later23','all_current_files_retained','loss_debt_bytes','refund_bytes'} and
         d['schema']=='SPOT_EXACT_SIX_CURRENT_DISPOSITION_V1' and d['all_current_files_retained'] is False and
         type(d['loss_debt_bytes']) is int and d['loss_debt_bytes']==HISTORY_LOSS_BYTES and
         type(d['refund_bytes']) is int and d['refund_bytes']==0 and exact(d['history'],origin['history_reference']) and
         d['history']['unchanged_roots']==199 and len(d['history']['historical_only_roots'])==6 and
         d['history']['lost_payload_bytes']==HISTORY_LOSS_BYTES and d['history']['lost_files']==14152 and
         d['history']['refund_bytes']==0 and d['history']['original_metadata_restored'] is False and
         exact(later23_projection(d['later23']),origin['later23_reference']), 'six lost roots stay lost; all later rules required')
    return value


def history_scope_bytes(check=lambda:None):
    paths=[C/'HISTORICAL_205_FORENSIC_READER_001.py',*BACKUP.glob('HISTORY*')];total=0
    for item in C.glob('HISTORY*'):paths.extend(item.rglob('*') if item.is_dir() else [item])
    for path in paths:
        check();s=path.lstat();need(not stat.S_ISLNK(s.st_mode),'history scope alias')
        if stat.S_ISDIR(s.st_mode):continue
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'history scope ordinary file');total+=s.st_size
    total+=max(0,DOC.lstat().st_size-HISTORY_DOCUMENT_BASE_BYTES)
    need(total<HISTORY_SCOPE_BOUND,'complete320KiB history suballocation');return total


def verify_retained(base,check=lambda:None):
    history_scope_bytes(check)
    h=history_module();origin=base['history_origin'];clean=base['clean_report']
    for row in history_bridge_pins(base).values():verify(row,check)
    plan=old.old.old.previous.previous.previous
    now=plan.build.scan_retained_roots(sorted(origin['expected205']),check)
    disposition=h.validate_history(origin['expected205'],now,origin['forensic'])
    binding=importlib.import_module('a1b2a3_terminal_audit_binding')
    later=h.verify_later23(binding,sys.modules[__name__],clean,check,
        original_basis=base['original_basis'],execution_state='live-build')
    value=dict(schema=HISTORY_RETAINED_SCHEMA,historical_record=clean['old_resources']['retained'],
        current_disposition=dict(schema='SPOT_EXACT_SIX_CURRENT_DISPOSITION_V1',history=disposition,
            later23=later23_projection(later),all_current_files_retained=False,loss_debt_bytes=HISTORY_LOSS_BYTES,refund_bytes=0),
        history_evidence_pins=history_bridge_pins(base),old_root_count=228,
        retained_snapshots_sha256=digest(clean['retained_snapshots']),
        all_original_roots_and_reserves_retained=True,readonly_export_unchanged=True)
    return validate_retained(value,base)


def forecast(clean,*,current_free,materialized_delta,open_unlinked_bytes):
    need(type(materialized_delta) is int,'signed independently measured materialization')
    ledger=clean['forecast'];need(set(ledger['gates'])=={'fresh','source','history','free','output','control','log'} and
         all(v is True for v in ledger['gates'].values()),'all inherited gates remain required')
    values=deepcopy(ledger['values']);old_fd=integer(clean['fd_observation']['bytes']);fd=integer(open_unlinked_bytes)
    need(values['projected_fresh_bytes']-old_fd==FIXED_VALUES['projected_fresh_bytes'] and
         all(values[k]==v for k,v in FIXED_VALUES.items() if k!='projected_fresh_bytes'),'original684MiB ledger must match exactly before current envelope allocation')
    values['projected_fresh_bytes']+=fd-old_fd+ADDED_PHYSICAL_BYTES+SOURCE_CAP_DELTA_BYTES
    values['projected_source_bytes']+=ADDED_SOURCE_BYTES
    values['projected_history_bytes']+=ADDED_PHYSICAL_BYTES+SOURCE_CAP_DELTA_BYTES
    values['projected_free_after_reserves_bytes']+=integer(current_free)-integer(clean['filesystem_free_bytes'])+materialized_delta-ADDED_PHYSICAL_BYTES-SOURCE_CAP_DELTA_BYTES-HISTORY_LOSS_BYTES
    passed=old.old.gates(values,CAPS);passed.update({k:ledger['gates'][k] for k in ('output','control','log')})
    return dict(values=values,gates=passed,budget_blocks=sorted(k for k,v in passed.items() if not v),root_count=ROOT_COUNT,resource_caps=dict(CAPS),
        added_physical_bytes=ADDED_PHYSICAL_BYTES,added_source_bytes=ADDED_SOURCE_BYTES,added_history_bytes=ADDED_PHYSICAL_BYTES+SOURCE_CAP_DELTA_BYTES,source_cap_delta_bytes=SOURCE_CAP_DELTA_BYTES,fresh_cap_delta_bytes=0,
        missing_old205_payload_reserve_bytes=HISTORY_LOSS_BYTES,missing_payload_in_materialized_delta_bytes=0,
        added_output_reserve_bytes=0,added_native_reserve_bytes=0,all_old_roots_and_reserves_retained=True,**dict.fromkeys(NOT_ADMITTED,False))


def materialized_bytes(pool,ancestor,retained,roles):return old.materialized_bytes(pool,ancestor,retained,roles)


def baseline_materialized_bytes(base):
    r=base['clean_report']['old_resources']
    return materialized_bytes(r['native_pool'],r['ancestor_role_usage'],r['retained_role_usage'],r['role_usage'])+sum(v['bytes'] for v in base['initial_execution_role_usage'].values())


def collect(check=lambda:None,*,owner_started=None,finalization_only=False,base=None,anchors=None):
    need(type(finalization_only) is bool,'explicit audit phase');started=time.monotonic() if owner_started is None else owner_started
    if base is None:base,anchors=frozen_basis(check)
    if anchors is None:
        thin,bp=read(BASELINE,check);_,ap=read(BASELINE_TOOL,check)
        need(all(exact(base[k],v) for k,v in thin.items()),'same supplied immutable thin basis')
        anchors=dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=base['clean_report_pin'],clean_tool_pin=base['clean_tool_pin'])
    sources=current_sources(base,check);retained=verify_retained(base,check)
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
         all(value.get(k) is False for k in (*NOT_ADMITTED,'complete_build_admitted')),'non-authorizing complete405/228 ledger')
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
    original=clean['old_resources'];validate_retained(value['retained'],base)
    need(exact(value['tool_pins'],original['tool_pins']) and exact(value['tool_aliases'],original['tool_aliases']),
         'exact installed tool roles with no history exception')
    ledger=forecast(original,current_free=value['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(ledger,value['forecast']) and all(v is True for v in ledger['gates'].values()),'independent unchanged228 arithmetic')
    finishing=value['budget'].get('finalization_only');need(type(finishing) is bool,'explicit finalization phase')
    previous.validate_budget(value['budget'],worker=finishing,finalization_only=finishing);return value


validate_resources=validate_collected
full_resources=collect


def publish(path,value,check=lambda:None):
    path=Path(path);need(path.parent in (HERE,C) and path.parent.is_dir() and not os.path.lexists(path),'exclusive new child evidence publication')
    raw=previous.raw_json(value);data=gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw
    usage=scan_accounting_roles(check)['control']['bytes'];need(usage+len(data)<PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES,'entire parent retains final256KiB')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return pin(path,check)
