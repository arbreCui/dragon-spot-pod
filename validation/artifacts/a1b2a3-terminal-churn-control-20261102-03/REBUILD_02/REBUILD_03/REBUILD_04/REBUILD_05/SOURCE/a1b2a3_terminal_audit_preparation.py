"""Fresh terminal80 build with conserved old roots and a qualified churn observer.

The complete 228-root scope uses the approved 9.625 GiB / 688 MiB caps.
All old 392 sources remain explicit; ten implementation and three history-reader files form the 405-source union.
The original export is read-only. No initialization or transport is authorized.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import tarfile
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[7]
LIBPROC=ROOT/'validation/artifacts/a1b2a3-terminal-build-20261102-01/LIBPROC_CANDIDATE'
sys.path[:0]=[str(HERE),str(LIBPROC),str(LIBPROC.parent),str(ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02/EXIT_DIAGNOSTIC'),
 str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
R3=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02/REBUILD_CANDIDATE_V3'
PARENT_SOURCE=HERE.parent.parent/'SOURCE'
CHURN=PARENT_SOURCE.parent.parent/'SOURCE/PENDING_CANDIDATE'
AUDIT_OFFLINE=PARENT_SOURCE/'AUDIT_CANDIDATE'
sys.path.insert(0,str(HERE.parent/'HISTORY_BRIDGE'))
sys.path[:0]=[str(HERE),str(CHURN),str(AUDIT_OFFLINE),str(PARENT_SOURCE),str(R3)]
import a1b2a3_terminal_audit_resources as proposal
import a1b2a3_terminal_pending_preparation as retained_preparation
import a1b2a3_terminal_libproc_preparation as old
import prefix_forward_terminal_recipe as recipe
from process_pending_observer import POLICY

need,exact,pin,read,verify,digest,integer,finite=old.need,old.exact,old.pin,old.read,old.verify,old.digest,old.integer,old.finite
raw_json,strict_terminal,validate_budget=old.raw_json,old.strict_terminal,old.validate_budget
historical=old.historical
MODE=recipe.ON;C=proposal.C;BACKUP=proposal.BACKUP
PATHS=dict(proposal.PATHS);ACCOUNTING_PATHS=dict(proposal.ACCOUNTING_PATHS)
RESOURCE_PATHS=dict(ACCOUNTING_PATHS);NEW_RESOURCE_PATHS=dict(proposal.NEW_RESOURCE_PATHS)
CAPS=dict(proposal.CAPS);LIMITS=dict(proposal.LIMITS);SOURCE_COUNT=proposal.SOURCE_COUNT
PHYSICAL_ALL=PHYSICAL=dict(proposal.PHYSICAL);SOURCE_ALL=dict(proposal.SOURCE)
SOURCE_ENVELOPES={k:SOURCE_ALL[k] for k in PATHS}
ENVELOPES=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=PHYSICAL['build'],
 candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=PHYSICAL['control'])
FINAL_RECEIPT_RESERVE_BYTES=proposal.FINAL_RECEIPT_RESERVE_BYTES
NORMAL_CONTROL_LIMIT_BYTES=PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES
THREADS,TOOL_ROLES=old.THREADS,old.TOOL_ROLES
environment,owner_clock,no_process=old.environment,old.owner_clock,old.no_process
BASELINE=C/'RETAINED_BASELINE.json.gz'
BASELINE_SCHEMA='SPOT_TERMINAL_AUDIT_RETAINED_228_ROOT_BASELINE_V2'
BASELINE_STATUS='PASS_FROZEN_228_AUDIT_ROOT_BOUNDARY'
PREPARATION_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_V1'
RESOURCE_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_RESOURCES_V2'
AUTHORIZATION_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_AUTHORIZATION_V1'
AUDIT_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_RESOURCE_WORKER_V1'
LAUNCH_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_BUILD_LAUNCH_V1'
QUALIFICATION_SCHEMA='SPOT_TERMINAL_AUDIT_QUALIFICATIONS_V2'
PURE_STATUS='PASS_TERMINAL_AUDIT_CANDIDATE_PURE'
NATIVE_STATUS='PASS_AUDIT_BOUNDARY_NATIVE_QUALIFICATION_NO_BUILD'
ALLOWED_OPERATIONS=['terminal80-single-phase-audit-rebuild-readonly-no-transport']
PHASES=('prepare','before','after')
OBSERVER_POLICY=dict(POLICY)
OBSERVER_FIELDS=('observer_source_pin','observer_qualification_pin','observer_qualification_tool_pin')
QUALIFICATION_FIELDS=('qualification_manifest_pin','qualification_pins','implementation_backup','monitor_qualification',
 'inherited_qualification','new_implementation_backup','candidate_test_qualification','exit_boundary_qualification',*OBSERVER_FIELDS)
PURE_MODULES=tuple(retained_preparation.PURE_MODULES)+(
 'test_audit_context',
 'test_prefix_forward_terminal_audit_entry','test_a1b2a3_terminal_audit_preparation',
 'test_a1b2a3_terminal_audit_binding','test_historical_evidence_bridge')


class Budget(old.Budget):
    def __init__(self,started,*,worker=False,finalization_only=False):
        super().__init__(started,worker=worker,finalization_only=finalization_only)
        self.worker_started=STARTED


def common_fields():
    return dict(scope=str(C),control=MODE,paths=dict(PATHS),accounting_paths=dict(ACCOUNTING_PATHS),
        limits=dict(LIMITS),resource_paths=dict(RESOURCE_PATHS),new_resource_paths=dict(NEW_RESOURCE_PATHS),
        resource_envelopes=dict(PHYSICAL_ALL),source_resource_envelopes=dict(SOURCE_ALL),resource_caps=dict(CAPS),
        environment=environment(),observer_policy=dict(OBSERVER_POLICY),readonly_export=True,
        transport_authorized=False,initialization_authorized=False,execution_admitted=False)


def authorization_template(user_statement,sources):
    need(type(user_statement) is str and user_statement.strip(),'actual human authorization')
    value=dict(schema=AUTHORIZATION_SCHEMA,scope=str(C),allowed_operations=list(ALLOWED_OPERATIONS),
        approved_caps=dict(CAPS),limits=dict(LIMITS),accounting_paths=dict(ACCOUNTING_PATHS),paths=dict(PATHS),
        source_pins=sources,source_closure_sha256=digest(sources),user_statement=user_statement,
        transport_authorized=False,initialization_authorized=False,execution_admitted=False)
    return validate_authorization(value,sources)


def validate_authorization(value,sources=None):
    fields={'schema','scope','allowed_operations','approved_caps','limits','accounting_paths','paths','source_pins',
        'source_closure_sha256','user_statement','transport_authorized','initialization_authorized','execution_admitted'}
    need(type(value) is dict and set(value)==fields and value['schema']==AUTHORIZATION_SCHEMA and value['scope']==str(C) and
         exact(value['allowed_operations'],ALLOWED_OPERATIONS) and exact(value['approved_caps'],CAPS) and
         exact(value['limits'],LIMITS) and exact(value['accounting_paths'],ACCOUNTING_PATHS) and exact(value['paths'],PATHS),
         'same authorized complete parent caps and explicit independent child scope')
    pins=value['source_pins']
    need(type(pins) is dict and len(pins)==SOURCE_COUNT and all(n==p.get('path') for n,p in pins.items()) and
         value['source_closure_sha256']==digest(pins) and (sources is None or exact(pins,sources)),
         'authority bound to complete explicit405 identity')
    need(type(value['user_statement']) is str and value['user_statement'].strip() and
         all(value[k] is False for k in ('transport_authorized','initialization_authorized','execution_admitted')),
         'human build authority does not authorize transport')
    return value


def publish(path,value,check=lambda:None):
    path=Path(path);need(path.parent==C,'formal evidence belongs to independent child control')
    auth,_=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    return proposal.publish(path,value,check)


def operation_path(kind,operation='build'):
    need(operation=='build' and kind in ('RESOURCES','PREPARATION'),'known independent build record')
    return C/(kind+'_BUILD.json.gz')


def launch_path():return C/'BUILD_LAUNCH.json.gz'


def audit_report_path(operation,phase):
    need(operation=='build' and phase in ('before','after'),'known resource audit boundary')
    return C/('RESOURCE_AUDIT_BUILD_'+phase.upper()+'.json.gz')


def manifest_sha():return old.manifest_sha()


def current_sources(check=lambda:None):
    base,anchors=proposal.frozen_basis(check)
    return proposal.current_sources(base,check),anchors


def tools_now(check=lambda:None,*,base=None):
    if base is None:base,_=proposal.frozen_basis(check)
    old_resources=base['clean_report']['old_resources']
    tools,aliases=old_resources['tool_pins'],old_resources['tool_aliases']
    need(set(tools)==set(aliases)==TOOL_ROLES,'all eleven inherited tools')
    for role,pinned in tools.items():
        verify(pinned,check,tool=True)
        need(str(Path(aliases[role]).resolve())==pinned['path'],'unchanged tool alias '+role)
    return tools,aliases


def capture_retained_baseline(full_report=None,check=lambda:None,*,owner_started):
    owner_clock(owner_started);base,anchors=proposal.frozen_basis(check);sources=proposal.current_sources(base,check)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,sources)
    for role in ('build','candidate'):need(not os.path.lexists(PATHS[role]),'unused independent execution output')
    retained=proposal.verify_retained(base,check);tools,aliases=tools_now(check,base=base)
    outside=proposal.capture_execution_outside(check);effective=proposal.execution_budget(outside)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,bridge_pins=anchors,source_pins=sources,
        source_closure_sha256=digest(sources),root_paths=proposal.complete_roots(base),retained=retained,
        authorization_pin=ap,tool_pins=tools,tool_aliases=aliases,environment=environment(),
        execution_outside_snapshot=outside,**effective,accounting_paths=dict(ACCOUNTING_PATHS),paths=dict(PATHS),
        failure_boundary_pin=anchors['bridge_pin'],readonly_export_pin=pin(proposal.EXPORT_MANIFEST,check),
        owner_started=owner_started,document_pin=pin(proposal.DOC,check),budget=Budget(owner_started).facts(),
        compiler_started=False,transport_started=False)
    validate_baseline(value,check,base=base,anchors=anchors);return publish(BASELINE,value,check),value


def validate_baseline(value,check=lambda:None,*,base=None,anchors=None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False,'actual no-build independent baseline')
    if base is None:base,anchors=proposal.frozen_basis(check)
    if anchors is None:
        _,bp=read(proposal.BASELINE,check);_,ap=read(proposal.BASELINE_TOOL,check)
        anchors=dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=base['clean_report_pin'],clean_tool_pin=base['clean_tool_pin'])
    sources=proposal.current_sources(base,check)
    need(exact(value['bridge_pins'],anchors) and exact(value['source_pins'],sources) and value['source_closure_sha256']==digest(sources) and
         exact(value['root_paths'],proposal.complete_roots(base)) and exact(value['failure_boundary_pin'],anchors['bridge_pin']) and
         exact(value['accounting_paths'],ACCOUNTING_PATHS) and exact(value['paths'],PATHS),'complete explicit retained228 scope')
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,sources)
    need(exact(ap,value['authorization_pin']) and exact(value['environment'],environment()),'same authority and Host environment')
    tools,aliases=tools_now(check,base=base);need(exact(value['tool_pins'],tools) and exact(value['tool_aliases'],aliases),'same pinned tools')
    need(exact(value['retained'],proposal.verify_retained(base,check)),'all failure bytes and inherited reservations retained')
    outside=proposal.verify_execution_outside(value['execution_outside_snapshot'],check)
    for key,wanted in proposal.execution_budget(outside).items():need(exact(value[key],wanted),'residual execution envelope '+key)
    need(value['readonly_export_pin']['path']==str(proposal.EXPORT_MANIFEST) and
         exact(value['readonly_export_pin'],base['clean_report']['readonly_export_pin']),'fixed preserved read-only export manifest')
    verify(value['readonly_export_pin'],check);validate_budget(value['budget']);return value


def full_resources(check=lambda:None,*,operation,phase,owner_started,base=None,anchors=None):
    need(operation=='build' and phase in PHASES,'known independent resource phase')
    owner_clock(owner_started,finalization_only=phase=='after')
    if base is None:base,anchors=proposal.frozen_basis(check)
    baseline,bp=read(BASELINE,check);validate_baseline(baseline,check,base=base,anchors=anchors)
    value=proposal.collect(check,owner_started=owner_started,finalization_only=phase=='after',base=base,anchors=anchors);ledger=value.pop('forecast')
    need(exact(value['retained'],baseline['retained']),'same failure boundary during full audit')
    value.update(schema=RESOURCE_SCHEMA,status='MEASURED_COMPLETE_RESOURCES_READONLY',operation=operation,phase=phase,
        baseline_pin=bp,current_free_bytes=value['filesystem_free_bytes'],current_open_unlinked_bytes=value['fd_observation']['bytes'],
        ledger=ledger,forecast=dict(ledger['values'],gates=ledger['gates'],root_count=proposal.ROOT_COUNT),
        execution_outside_usage=baseline['execution_outside_usage'],execution_envelopes=baseline['execution_envelopes'],
        budget=Budget(owner_started,worker=phase in ('before','after'),finalization_only=phase=='after').facts())
    return validate_resources(value,operation=operation,phase=phase,owner_started=owner_started,source_pins=baseline['source_pins'],base=base)


def validate_resources(value,*,operation,phase,owner_started,source_pins,base=None):
    need(value.get('schema')==RESOURCE_SCHEMA and value.get('status') in ('MEASURED_COMPLETE_RESOURCES_READONLY','PASS_PREPARATION_RESOURCES') and
         value.get('operation')==operation=='build' and value.get('phase')==phase in PHASES and
         value.get('owner_started')==owner_started and exact(value['source_pins'],source_pins),'same-owner independent audit')
    proposal.validate_collected(dict(value,schema=proposal.SCHEMA,status=proposal.STATUS,forecast=value['ledger']),base)
    effective=proposal.execution_budget_from_usage(value['execution_outside_usage'])
    need(exact(effective['execution_envelopes'],value['execution_envelopes']) and
         value['current_free_bytes']==value['filesystem_free_bytes'] and value['current_open_unlinked_bytes']==value['fd_observation']['bytes'] and
         exact(value['forecast'],dict(value['ledger']['values'],gates=value['ledger']['gates'],root_count=proposal.ROOT_COUNT)),
         'full parent ledger and explicit residual child envelopes')
    validate_budget(value['budget'],worker=phase in ('before','after'),finalization_only=phase=='after');return value


def suite_ids(suite):
    rows=[]
    for item in suite:
        rows.extend(suite_ids(item)) if isinstance(item,unittest.TestSuite) else rows.append(item.id())
    return sorted(rows)


def expected_pure_ids():
    suite=unittest.TestSuite()
    for name in PURE_MODULES:suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    ids=suite_ids(suite);need(len(set(ids))==len(ids),'each pure regression executes once');return ids


def implementation_backup(sources,check=lambda:None):
    manifest,mp=read(HERE/'QUALIFICATIONS.json.gz',check)
    need(manifest.get('schema')==QUALIFICATION_SCHEMA and manifest['source_closure_sha256']==digest(sources),'exact new405 qualification manifest')
    retained,rp=read(manifest['implementation_retention_pin']['path'],check)
    expected={n:sources[n] for n in proposal.new_source_paths()}
    need(Path(rp['path']).parent==BACKUP and exact(rp,manifest['implementation_retention_pin']) and
         retained.get('status')=='PASS_ALL_ORIGINAL_BYTES_RESTORED' and exact(retained['source_pins'],expected),
         'all13 retained/current source bytes restored in the existing backup envelope')
    archive=retained['archive_pin'];need(Path(archive['path']).parent==BACKUP,'archive remains in charged backup')
    verify(archive,check);wanted={str(Path(n).relative_to(ROOT)):p for n,p in expected.items()};seen=set();total=0
    with tarfile.open(archive['path'],mode='r|xz') as stream:
        for member in stream:
            check();need(member.name in wanted and member.name not in seen and member.isfile(),'exact unique implementation member')
            row=wanted[member.name];need(member.size==row['size_bytes'],'archived source byte size')
            h=hashlib.sha256();size=0
            with stream.extractfile(member) as original:
                while chunk:=original.read(65536):
                    check();size+=len(chunk);total+=len(chunk);need(total<PHYSICAL['control'],'bounded new implementation archive');h.update(chunk)
            need(size==row['size_bytes'] and h.hexdigest()==row['sha256'],'every original source byte recovered');seen.add(member.name)
    need(seen==set(wanted),'all13 retained/current sources recovered');verify(archive,check)
    return manifest,mp,dict(retention_pin=rp,archive_pin=archive,files=len(wanted),bytes=total,all_original_bytes_verified=True)


def validate_qualified_report(value,end,sources,*,native=False):
    status=NATIVE_STATUS if native else PURE_STATUS
    need(value.get('status')==end.get('status')==status and value.get('source_count')==SOURCE_COUNT and
         exact(value.get('source_pins'),sources) and value.get('source_closure_sha256')==digest(sources) and
         value.get('transport_started') is False,'qualified actual405 evidence without transport')
    validate_budget(value['budget']);validate_budget(end['budget'])
    need(end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'actual terminal includes publication')
    if native:
        need(value.get('all_children_reaped') is True and value.get('full_build_started') is False and
             0<value['elapsed_seconds']<=value['budget']['elapsed_seconds'] and
             0<value['peak_process_tree_bytes']<=value['budget']['peak_rss_bytes'],'bounded closed native exit qualification')
    else:
        ids=expected_pure_ids()
        need(value.get('declared')==value.get('executed')==ids and value.get('count')==len(ids)>0 and
             all(value.get(k)==0 for k in ('failures','errors','skipped')) and value.get('compiler_started') is False,
             'complete actual pure test coverage')
    return value


NATIVE_DOCUMENT_ARCHIVE=HERE/'EXIT_NATIVE_DOCUMENT.md.gz'
NATIVE_DOCUMENT_RETENTION=HERE/'EXIT_NATIVE_DOCUMENT_RETENTION.json.gz'
NATIVE_DOCUMENT_SCHEMA='SPOT_EXIT_NATIVE_DOCUMENT_RETENTION_V1'
NATIVE_DOCUMENT_STATUS='PASS_EXACT_NATIVE_DOCUMENT_BACKUP'
NATIVE_DOCUMENT_MAX_BYTES=2*proposal.MIB
ARCHIVED_DOCUMENT_KEYS={'document_pin','retention_pin','archive_pin','base_archive_pin','all_original_bytes_verified'}


def validate_document_pin(document):
    need(type(document) is dict and set(document)=={'path','sha256','size_bytes','identity'} and
         document['path']==str(proposal.DOC) and type(document['size_bytes']) is int and
         0<=document['size_bytes']<NATIVE_DOCUMENT_MAX_BYTES and type(document['sha256']) is str and
         len(document['sha256'])==64 and all(c in '0123456789abcdef' for c in document['sha256']),
         'exact historical document content identity')
    identity=document['identity']
    need(type(identity) is list and len(identity)==7 and all(type(v) is int and v>=0 for v in identity) and
         identity[3]==1 and identity[4]==document['size_bytes'] and stat.S_ISREG(identity[2]),
         'historical document original ordinary-file identity')
    return document


def validate_document_archive_record(record,document):
    validate_document_pin(document)
    need(type(record) is dict and set(record)=={'schema','status','compression','document_pin','archive_pin',
         'original_bytes','original_sha256'} and record['schema']==NATIVE_DOCUMENT_SCHEMA and
         record['status']==NATIVE_DOCUMENT_STATUS and record['compression']=='gzip' and
         exact(record['document_pin'],document) and type(record['original_bytes']) is int and
         record['original_bytes']==document['size_bytes'] and record['original_sha256']==document['sha256'] and
         type(record['archive_pin']) is dict and record['archive_pin'].get('path')==str(NATIVE_DOCUMENT_ARCHIVE),
         'fixed native document archive role and sealed original identity')
    return record


def validate_document_archive_bytes(record,raw):
    need(type(raw) is bytes and len(raw)==record['original_bytes']<NATIVE_DOCUMENT_MAX_BYTES and
         hashlib.sha256(raw).hexdigest()==record['original_sha256'],'exact original native document bytes')
    return raw


def validate_native_document_archive(document,check=lambda:None):
    record,rp=read(NATIVE_DOCUMENT_RETENTION,check)
    need(rp['path']==str(NATIVE_DOCUMENT_RETENTION),'fixed native document retention path')
    validate_document_archive_record(record,document)
    archive=record['archive_pin'];verify(archive,check)
    need(type(archive['size_bytes']) is int and 0<archive['size_bytes']<NATIVE_DOCUMENT_MAX_BYTES,
         'bounded native document compressed archive')
    check()
    with gzip.open(archive['path'],'rb') as stream:raw=stream.read(NATIVE_DOCUMENT_MAX_BYTES)
    validate_document_archive_bytes(record,raw);verify(archive,check);verify(rp,check)
    return dict(document_pin=document,retention_pin=rp,archive_pin=archive)


def capture_native_document(check=lambda:None):
    need(not os.path.lexists(NATIVE_DOCUMENT_ARCHIVE) and not os.path.lexists(NATIVE_DOCUMENT_RETENTION),
         'exclusive native document archival evidence')
    document=validate_document_pin(pin(proposal.DOC,check))
    with Path(proposal.DOC).open('rb') as stream:raw=stream.read(NATIVE_DOCUMENT_MAX_BYTES)
    need(len(raw)==document['size_bytes'] and hashlib.sha256(raw).hexdigest()==document['sha256'],
         'native document original read')
    verify(document,check);data=gzip.compress(raw,mtime=0)
    usage=proposal.scan_accounting_roles(check)['control']['bytes']
    need(usage+len(data)<proposal.PHYSICAL['control']-proposal.FINAL_RECEIPT_RESERVE_BYTES,
         'native document archive retains full parent final slot')
    check()
    with NATIVE_DOCUMENT_ARCHIVE.open('xb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    archive=pin(NATIVE_DOCUMENT_ARCHIVE,check);verify(document,check)
    record=dict(schema=NATIVE_DOCUMENT_SCHEMA,status=NATIVE_DOCUMENT_STATUS,compression='gzip',
        document_pin=document,archive_pin=archive,original_bytes=len(raw),original_sha256=document['sha256'])
    proposal.publish(NATIVE_DOCUMENT_RETENTION,record,check)
    evidence=validate_native_document_archive(document,check);verify(document,check)
    return evidence


def validate_archived_document_record(record,expected,check=lambda:None):
    need(exact(record,expected),'same explicitly inherited document archive')
    document=validate_document_pin(record['document_pin']);archive=record['archive_pin']
    verify(archive,check)
    with gzip.open(archive['path'],'rb') as stream:raw=stream.read(NATIVE_DOCUMENT_MAX_BYTES)
    need(len(raw)==document['size_bytes'] and hashlib.sha256(raw).hexdigest()==document['sha256'],
         'inherited document reconstructed from exact saved bytes')
    return document


def verify_actual_frontier_markers(command,native,check=lambda:None):
    proof=command['frontier_driver'];files=native.paths('controlled-frontier-chain')
    need(len(proof['steps'])==len(proof['reaped'])==2,'both actual frontier births and independent helper reaps')
    for kind,items in (('born',[step['born'] for step in proof['steps']]),('reaped',proof['reaped'])):
        for index,item in enumerate(items):
            expected=files[kind+str(index)];saved,sp=read(expected,check)
            need(item['pin']['path']==str(expected) and exact(sp,item['pin']) and exact(saved,item['value']),
                 'original frontier marker/raw-wait bytes at the exact fixed path')
    return proof


def verify_actual_pending_markers(command,native,check=lambda:None):
    files=native.paths('post-yield-indirect-exit');proof=command['pending_driver']
    for role,item,expected_pin in (('held',command['held'],command['held_pin']),
            ('reaped0',proof['raw_wait'],proof['raw_wait_pin'])):
        expected=files[role];saved,sp=read(expected,check)
        need(expected_pin['path']==str(expected) and exact(sp,expected_pin) and exact(saved,item),
             'actual pending held/raw-wait bytes at the fixed role')
    release=proof['release_pin'];path=files['release_reap']
    need(release['path']==str(path) and release['size_bytes']==2 and
         release['sha256']==hashlib.sha256(b'1\n').hexdigest(),'exact two-byte pending reap release')
    verify(release,check)
    with path.open('rb') as stream:raw=stream.read(3)
    need(raw==b'1\n','original reap-release marker bytes')
    verify(release,check);return proof


def verify_native_qualification_pins(value,check=lambda:None,*,clean_report=None,base=None):
    if base is None:base,_=proposal.frozen_basis(check)
    if clean_report is None:clean_report=base['clean_report']
    need(exact(clean_report,base['clean_report']),'same clean392 basis')
    after=value['resource_after'];proposal.validate_collected(after,base)
    before,bp=read(value['resource_before_pin']['path'],check)
    need(exact(bp,value['resource_before_pin']),'native original before-resource bytes')
    proposal.validate_collected(before,base)
    document=validate_document_pin(after['document_pin'])
    need(exact(before['document_pin'],document),'same native before/after document')
    validate_native_document_archive(document,check)
    tools,aliases=tools_now(check,base=base)
    for container in (value,before,after):
        need(exact(container['tool_pins'],tools) and exact(container['tool_aliases'],aliases),
             'original eleven tools and aliases, no broad hardlink exception')
    for source in value['source_pins'].values():verify(source,check)
    for field in ('plan_pin','claim_pin','observer_source_pin','resource_before_pin'):
        verify(value[field],check)
    plan,plan_pin=read(HERE/'EXIT_NATIVE_PLAN.json.gz',check)
    need(exact(plan_pin,value['plan_pin']),'fixed native plan identity')
    claim,claim_pin=read(HERE/'EXIT_NATIVE_CLAIM.json.gz',check)
    need(exact(claim_pin,value['claim_pin']) and exact(claim['plan_pin'],plan_pin) and
         claim['owner_pid']==value['owner_pid'] and claim['owner_started']==value['owner_started'] and
         claim['attempts']==1 and claim['retries']==0,'same original native claim')
    native=importlib.import_module('process_audit_native_validation')
    native.verify_sources(plan,check)
    need(exact(plan['source_pins'],value['source_pins']) and
         plan['source_closure_sha256']==value['source_closure_sha256'] and
         exact(plan['observer_policy'],value['observer_policy']) and
         exact(value['observer_source_pin'],value['source_pins'][str(CHURN/'process_pending_observer.py')]),
         'native plan, actual result and observer identities are equal')
    for command in value['commands']:
        verify(command['log_pin'],check)
        expected_paths=native.paths(command['case'])
        ready,rp=read(expected_paths['ready'],check)
        need(exact(rp,command['ready_pin']) and exact(ready,command['ready']),
             'actual native ready identity and bytes')
        if command['case']=='indirect-held-zombie':
            held,hp=read(expected_paths['held'],check)
            need(exact(hp,command['held_pin']) and exact(held,command['held']),
                 'actual held-pipe marker identity and bytes')
        if command['case']=='rapid-normal-exit':
            releases=command['timing_driver']['releases']
            need(len(releases)==2,'two actual helper-owned exit receipts')
            for index,release in enumerate(releases):
                expected=native.paths('rapid-normal-exit')['reaped'+str(index)]
                saved,sp=read(expected,check)
                need(release['raw_wait_pin']['path']==str(expected) and
                     exact(sp,release['raw_wait_pin']) and exact(saved,release['raw_wait']),
                     'original helper raw-wait bytes, fixed exit index')
        if command['case']=='controlled-birth-chain':
            for kind in ('born','reaped'):
                for index,item in enumerate(command['birth_driver'][kind]):
                    expected=native.paths(command['case'])[kind+str(index)]
                    saved,sp=read(expected,check)
                    need(exact(sp,item['pin']) and exact(saved,item['value']),
                         'original real birth and raw-wait bytes at fixed paths')
        if command['case']=='controlled-frontier-chain':verify_actual_frontier_markers(command,native,check)
        if command['case']=='post-yield-indirect-exit':verify_actual_pending_markers(command,native,check)
    # Nested historical state is authenticated by the new resource collector,
    # which verifies the explicit clean392 archive and all retained boundaries.
    # No historical DOC path receives a blanket live-file exemption.
    return document


def qualification_evidence(sources,check=lambda:None,*,base=None):
    if base is None:base,_=proposal.frozen_basis(check)
    proposal.validate_source_union(base['original_source_pins'],sources)
    original=base['clean_report']['inherited_qualification'];proposal.verify_pin_tree(original,check)
    manifest,mp,backup=implementation_backup(sources,check)
    pure,rp=read(manifest['pure_report_pin']['path'],check);tool,tp=read(manifest['pure_tool_pin']['path'],check)
    need(exact(rp,manifest['pure_report_pin']) and exact(tp,manifest['pure_tool_pin']) and
         Path(rp['path']).parent==HERE and Path(tp['path']).parent==HERE,'fixed pure report and actual terminal')
    end=strict_terminal(tool,rp,PURE_STATUS);validate_qualified_report(pure,end,sources)
    native,np=read(manifest['observer_report_pin']['path'],check);actual,ntp=read(manifest['observer_tool_pin']['path'],check)
    need(exact(np,manifest['observer_report_pin']) and exact(ntp,manifest['observer_tool_pin']) and
         np['path']==str(HERE/'EXIT_NATIVE_RESULT.json.gz') and ntp['path']==str(HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
         'fixed observer native qualification and actual tool')
    finish=strict_terminal(actual,np,NATIVE_STATUS);validate_qualified_report(native,finish,sources,native=True)
    module=importlib.import_module('process_audit_native_validation')
    need(Path(module.__file__).resolve()==HERE/'process_audit_native_validation.py','explicit native qualification reader')
    module.validate_qualification(native,check)
    document=verify_native_qualification_pins(native,check,clean_report=base['clean_report'],base=base)
    document_evidence=validate_native_document_archive(document,check)
    observer=pin(CHURN/'process_pending_observer.py',check)
    need(exact(observer,sources[observer['path']]),'qualified observer is a declared source')
    fields=('qualification_manifest_pin','qualification_pins','implementation_backup','monitor_qualification')
    need(all(k in original for k in fields),'complete retained original296 native/scientific qualification')
    return dict(**{k:original[k] for k in fields},inherited_qualification=dict(original),new_implementation_backup=backup,
        candidate_test_qualification=dict(manifest_pin=mp,report_pin=rp,tool_pin=tp,count=pure['count']),
        exit_boundary_qualification=dict(report_pin=np,tool_pin=ntp,status=native['status'],
            document_retention_pin=document_evidence['retention_pin'],document_archive_pin=document_evidence['archive_pin']),
        observer_source_pin=observer,observer_qualification_pin=np,observer_qualification_tool_pin=ntp)


def prepare(check=lambda:None,*,operation,owner_started):
    need(operation=='build','independent full build only')
    base,anchors=proposal.frozen_basis(check);sources=proposal.current_sources(base,check)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,sources)
    for role in ('build','candidate'):need(not os.path.lexists(PATHS[role]),'fresh independent work, never resumed state')
    baseline,bp=read(BASELINE,check);validate_baseline(baseline,check,base=base,anchors=anchors)
    qualified=qualification_evidence(sources,check,base=base);retained=historical.historical_qualifications(check);tools,aliases=tools_now(check,base=base)
    resources=full_resources(check,operation=operation,phase='prepare',owner_started=owner_started,base=base,anchors=anchors)
    resources.update(status='PASS_PREPARATION_RESOURCES',authorization_checked=True,authorization_pin=ap,
        tool_pins=tools,tool_aliases=aliases,source_manifest_sha256=manifest_sha(),**qualified,**retained)
    rp=publish(operation_path('RESOURCES'),resources,check)
    effective=proposal.execution_budget(baseline['execution_outside_snapshot'])
    receipt=dict(schema=PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation=operation,**common_fields(),**effective,
        source_pins=sources,source_closure_sha256=digest(sources),source_manifest_sha256=manifest_sha(),
        tool_pins=tools,tool_aliases=aliases,resource_report_pin=rp,authorization_pin=ap,retained_baseline_pin=bp,
        failure_boundary_pin=baseline['failure_boundary_pin'],readonly_export_pin=baseline['readonly_export_pin'],owner_started=owner_started,
        measured=resources['forecast'],read_only_host_binding_pending=True,**qualified,**retained)
    validate_preparation_evidence(receipt,check,base=base,anchors=anchors);return publish(operation_path('PREPARATION'),receipt,check),receipt


def validate_preparation_shape(receipt):
    fields={'schema','status','operation',*common_fields(),'envelopes','source_envelopes','execution_envelopes','execution_outside_usage',
        'source_pins','source_closure_sha256','source_manifest_sha256','tool_pins','tool_aliases','resource_report_pin','authorization_pin',
        'retained_baseline_pin','failure_boundary_pin','readonly_export_pin','owner_started','measured','read_only_host_binding_pending',
        *QUALIFICATION_FIELDS,'gc_qualification_pin','copy_qualification_pin','installed_libraries_pin','historical_references',
        'historical_qualifications_reused','no_new_cross_path_object_equivalence_claim'}
    need(type(receipt) is dict and set(receipt)==fields and receipt.get('schema')==PREPARATION_SCHEMA and
         receipt.get('status')=='PASS_PREPARATION_ONLY' and receipt.get('operation')=='build','exact independent formal preparation')
    for key,wanted in common_fields().items():need(exact(receipt.get(key),wanted),'independent-root scope '+key)
    for key,wanted in proposal.execution_budget_from_usage(receipt['execution_outside_usage']).items():
        need(exact(receipt.get(key),wanted),'effective child envelope '+key)
    sources=receipt['source_pins']
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and all(n==p.get('path') for n,p in sources.items()) and
         receipt['source_closure_sha256']==digest(sources) and receipt['read_only_host_binding_pending'] is True and
         finite(receipt['owner_started']) and receipt['owner_started']>=0 and set(receipt['tool_pins'])==set(receipt['tool_aliases'])==TOOL_ROLES,
         'complete sources, tools and original owner clock')
    for key in (*OBSERVER_FIELDS,'retained_baseline_pin','failure_boundary_pin','readonly_export_pin'):
        need(type(receipt[key]) is dict,'persistent preparation pin '+key)
    return receipt


def validate_preparation_evidence(receipt,check=lambda:None,*,base=None,anchors=None):
    validate_preparation_shape(receipt)
    if base is None:base,anchors=proposal.frozen_basis(check)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,receipt['source_pins'])
    baseline,bp=read(BASELINE,check);validate_baseline(baseline,check,base=base,anchors=anchors)
    need(exact(bp,receipt['retained_baseline_pin']) and exact(ap,receipt['authorization_pin']) and
         exact(baseline['failure_boundary_pin'],receipt['failure_boundary_pin']) and
         exact(baseline['readonly_export_pin'],receipt['readonly_export_pin']),'actual immutable baseline and export')
    for key,wanted in proposal.execution_budget(baseline['execution_outside_snapshot']).items():
        need(exact(receipt[key],wanted),'actual remaining child envelope '+key)
    report,rp=read(operation_path('RESOURCES'),check)
    need(exact(rp,receipt['resource_report_pin']) and report.get('authorization_checked') is True and
         exact(report['authorization_pin'],ap),'actual complete resource authority')
    validate_resources(report,operation='build',phase='prepare',owner_started=receipt['owner_started'],source_pins=receipt['source_pins'],base=base)
    need(report['status']=='PASS_PREPARATION_RESOURCES' and exact(report['forecast'],receipt['measured']),'prepared conserved ledger')
    qualified=qualification_evidence(receipt['source_pins'],check,base=base);retained=historical.historical_qualifications(check);tools,aliases=tools_now(check,base=base)
    for key,wanted in dict(**qualified,**retained,tool_pins=tools,tool_aliases=aliases).items():
        need(exact(receipt.get(key),wanted) and exact(report.get(key),wanted),'preserved qualification '+key)
    need(receipt['source_manifest_sha256']==report['source_manifest_sha256']==manifest_sha(),'unchanged complete numerical manifest')
    return receipt


def validate_launch(launch,*,operation,owner_started,owner_pid=None,preparation_pin=None):
    fields={'schema','operation','owner_started','owner_pid','preparation_pin','limits','paths','transport_started','environment',
        'source_closure_sha256','observer_policy',*OBSERVER_FIELDS,'accounting_paths','failure_boundary_pin','readonly_export_pin',
        'source_envelopes','execution_envelopes'}
    need(type(launch) is dict and set(launch)==fields and launch['schema']==LAUNCH_SCHEMA and launch['operation']==operation=='build' and
         launch['owner_started']==owner_started and type(launch['owner_pid']) is int and launch['owner_pid']>0 and
         (owner_pid is None or launch['owner_pid']==owner_pid) and (preparation_pin is None or exact(launch['preparation_pin'],preparation_pin)) and
         exact(launch['limits'],LIMITS) and exact(launch['paths'],PATHS) and exact(launch['accounting_paths'],ACCOUNTING_PATHS) and
         exact(launch['environment'],environment()) and exact(launch['observer_policy'],OBSERVER_POLICY) and
         launch['transport_started'] is False,'exact independent same-owner launch')
    need(set(launch['source_envelopes'])==set(PATHS) and set(launch['execution_envelopes'])==set(PATHS) and
         launch['execution_envelopes']['export']==0 and launch['source_envelopes']['export']==SOURCE_ALL['export'],
         'read-only export has storage but no write allowance')
    for key in (*OBSERVER_FIELDS,'failure_boundary_pin','readonly_export_pin'):need(type(launch[key]) is dict,'explicit launch evidence '+key)
    return launch


def audit_worker(operation,phase,budget):
    need(operation=='build' and phase in ('before','after') and budget.finalization_only is (phase=='after'),'bounded childless resource audit')
    sys.addaudithook(no_process)
    launch,lp=read(launch_path(),budget.check);prep,pp=read(operation_path('PREPARATION'),budget.check)
    validate_launch(launch,operation=operation,owner_started=budget.started,owner_pid=os.getppid(),preparation_pin=pp)
    validate_preparation_shape(prep)
    for key in ('source_closure_sha256',*OBSERVER_FIELDS,'failure_boundary_pin','readonly_export_pin','source_envelopes','execution_envelopes'):
        need(exact(launch[key],prep[key]),'launch prepared identity '+key)
    worker=importlib.import_module('prefix_forward_terminal_audit_worker')
    need(Path(worker.__file__).resolve()==HERE/'prefix_forward_terminal_audit_worker.py','explicit new single-phase audit implementation')
    resources,context=worker.audit_resources(prep,budget.check,budget.started,phase)
    worker.validate_audit_context_summary(context,resources,owner_pid=launch['owner_pid'])
    report=dict(schema=AUDIT_SCHEMA,status='PASS_READONLY_RESOURCE_AUDIT',operation=operation,phase=phase,
        owner_started=budget.started,owner_pid=launch['owner_pid'],launch_pin=lp,resources=resources,budget=budget.facts(),
        audit_context_summary=context,transport_started=False,initialization_started=False,execution_admitted=False)
    rp=publish(audit_report_path(operation,phase),report,budget.check)
    print(json.dumps(dict(status=report['status'],operation=operation,phase=phase,owner_started=budget.started,
        owner_pid=launch['owner_pid'],launch_pin=lp,report_pin=rp,source_closure_sha256=resources['source_closure_sha256'],
        context_summary_sha256=digest(context),
        forecast=resources['forecast'],filesystem_free_bytes=resources['current_free_bytes'],
        active_owned_bytes=sum(resources['role_usage'][k]['bytes'] for k in ACCOUNTING_PATHS),
        baseline_open_unlinked_bytes=resources['current_open_unlinked_bytes'],budget=budget.facts(),transport_started=False)),flush=True)
    budget.check()
    return 0


def validate_audit_report(value,phase,started,sources,*,operation='build',base=None):
    need(value.get('schema')==AUDIT_SCHEMA and value.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and value.get('operation')==operation and
         value.get('phase')==phase and value.get('owner_started')==started and type(value.get('owner_pid')) is int and value['owner_pid']>0 and
         value['launch_pin']['path']==str(launch_path()) and all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
         'same-owner raw resource evidence')
    validate_budget(value['budget'],worker=True,finalization_only=phase=='after')
    worker=importlib.import_module('prefix_forward_terminal_audit_worker')
    worker.validate_audit_context_summary(value['audit_context_summary'],value['resources'],owner_pid=value['owner_pid'])
    return validate_resources(value['resources'],operation=operation,phase=phase,owner_started=started,source_pins=sources,base=base)


def audit_alarm_seconds(owner_started,started,now,phase):
    need(phase in ('before','after'),'explicit worker deadline phase')
    remaining=min(started+20-now,owner_started+(300 if phase=='after' else 290)-now)
    need(remaining>0,'original entry and owner deadlines remain')
    return remaining


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('command',choices=('proposal','capture','prepare','audit'));parser.add_argument('--phase',choices=('before','after'))
    parser.add_argument('--operation',choices=('build',),default='build');parser.add_argument('--owner-start',type=float,required=True)
    args=parser.parse_args(argv);need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S')
    need(all(os.environ.get(k)=='1' for k in THREADS),'single numerical thread')
    worker=args.command=='audit';need(not worker or args.phase is not None,'explicit audit phase')
    budget=Budget(args.owner_start,worker=worker,finalization_only=worker and args.phase=='after')
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('absolute original Host deadline')))
    remaining=args.owner_start+300-time.monotonic();need(remaining>0,'original Host time remains')
    signal.setitimer(signal.ITIMER_REAL,audit_alarm_seconds(args.owner_start,STARTED,time.monotonic(),args.phase) if worker else remaining)
    sys.addaudithook(no_process)
    if worker:return audit_worker(args.operation,args.phase,budget)
    if args.command=='proposal':print(json.dumps(proposal.collect(budget.check,owner_started=budget.started)));return 0
    if args.command=='capture':p,value=capture_retained_baseline(check=budget.check,owner_started=budget.started)
    else:p,value=prepare(check=budget.check,operation='build',owner_started=budget.started)
    print(json.dumps(dict(status=value['status'],report_pin=p,source_count=SOURCE_COUNT,root_count=proposal.ROOT_COUNT,
        budget=budget.facts(),compiler_started=False,transport_started=False)),flush=True);budget.check();return 0


if __name__=='__main__':raise SystemExit(main())
