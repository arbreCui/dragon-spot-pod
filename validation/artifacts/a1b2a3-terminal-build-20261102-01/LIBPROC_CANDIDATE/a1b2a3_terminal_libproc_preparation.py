"""Unapproved libproc full-build candidate: explicit authority before publication.

The original terminal80 numerical/native qualification is retained under its
original 282-source identity. The observer study and this nine-file candidate
are separate qualifications. No command here compiles or starts transport.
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
import sys
import tarfile
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path[:0]=[str(HERE),str(HERE.parent),str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_terminal_libproc_resources as proposal
import a1b2a3_terminal_build_preparation as old
import prefix_forward_terminal_recipe as recipe

need,exact,pin,read,verify,digest,integer,finite=old.need,old.exact,old.pin,old.read,old.verify,old.digest,old.integer,old.finite
raw_json,strict_terminal,validate_budget=old.raw_json,old.strict_terminal,old.validate_budget
historical=old.historical
MODE=recipe.ON; C=proposal.C; BACKUP=proposal.BACKUP
PATHS=dict(proposal.PATHS); RESOURCE_PATHS=dict(proposal.RESOURCE_PATHS)
NEW_RESOURCE_PATHS=dict(proposal.NEW_RESOURCE_PATHS)
CAPS=dict(proposal.CAPS); LIMITS=dict(old.LIMITS); SOURCE_COUNT=proposal.SOURCE_COUNT
NEW_SOURCE_NAMES=proposal.NEW_SOURCE_NAMES
PHYSICAL_ALL=PHYSICAL=dict(proposal.PHYSICAL); SOURCE_ALL=dict(proposal.SOURCE)
SOURCE_ENVELOPES={k:SOURCE_ALL[k] for k in PATHS}
ENVELOPES=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=PHYSICAL['build'],
 candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=PHYSICAL['control'])
FINAL_RECEIPT_RESERVE_BYTES=128*1024
NORMAL_CONTROL_LIMIT_BYTES=PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES
THREADS,TOOL_ROLES=old.THREADS,old.TOOL_ROLES
environment,owner_clock,no_process=old.environment,old.owner_clock,old.no_process
BASELINE=C/'RETAINED_BASELINE.json.gz'
BASELINE_SCHEMA='SPOT_TERMINAL_LIBPROC_RETAINED_221_ROOT_BASELINE_V1'
BASELINE_STATUS='PASS_FROZEN_221_ROOT_BOUNDARY'
PREPARATION_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_V1'
RESOURCE_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_RESOURCES_V1'
AUTHORIZATION_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_AUTHORIZATION_V1'
AUDIT_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_RESOURCE_WORKER_V1'
LAUNCH_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_BUILD_LAUNCH_V1'
QUALIFICATION_SCHEMA='SPOT_TERMINAL_LIBPROC_CANDIDATE_QUALIFICATIONS_V1'
ALLOWED_OPERATIONS=['terminal80-libproc-complete-build-readonly-no-transport']
PHASES=('prepare','before','after')
OBSERVER_POLICY=dict(backend='darwin-libproc-owned-closure-v1',
 membership='fresh-ppid-and-active-pgid-two-closure-final-identity',maximum_batches=3,
 rss='per-pid-max-across-batches-ceil-kib-conservative-union',current_rows_for_fd=True,
 poll_seconds=.05,fd_interval_seconds=.25,tree_interval_seconds=.25,
 independent_closeout='original-ps-and-raw-wait',
 snapshot_retention='per-command-summary-and-charged-rss-peak-only',all_samples_retained=False)
OBSERVER_FIELDS=('observer_source_pin','observer_qualification_pin','observer_qualification_tool_pin')
PURE_MODULES=(
 'test_prefix_forward_terminal_libproc_entry','test_a1b2a3_terminal_libproc_preparation','test_a1b2a3_terminal_libproc_binding',
 'TEST_MONITOR_PROCESS_CANDIDATE','TEST_MONITOR_STUDY_V2','test_prefix_forward_terminal_entry',
 'test_prefix_forward_active_supervisor','test_a1b2a3_host_reaping','test_a1b2a3_terminal_build_preparation',
 'test_a1b2a3_terminal_binding','test_a1b2a3_terminal_binding_resources')


class Budget(old.Budget):
    def __init__(self,started,*,worker=False,finalization_only=False):
        super().__init__(started,worker=worker,finalization_only=finalization_only)
        self.worker_started=STARTED


def common_fields():
    return dict(scope=str(C),control=MODE,paths=dict(PATHS),limits=dict(LIMITS),resource_paths=dict(RESOURCE_PATHS),
        new_resource_paths=dict(NEW_RESOURCE_PATHS),resource_envelopes=dict(PHYSICAL_ALL),
        source_resource_envelopes=dict(SOURCE_ALL),resource_caps=dict(CAPS),envelopes=dict(ENVELOPES),
        source_envelopes=dict(SOURCE_ENVELOPES),environment=environment(),observer_policy=dict(OBSERVER_POLICY),
        transport_authorized=False,initialization_authorized=False,execution_admitted=False)


def authorization_template(user_statement,sources):
    need(type(user_statement) is str and user_statement.strip(),'actual human authorization statement')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT,'exact actual296 authorization sources')
    return dict(schema=AUTHORIZATION_SCHEMA,scope=str(C),allowed_operations=list(ALLOWED_OPERATIONS),
        approved_caps=dict(CAPS),limits=dict(LIMITS),source_pins=sources,source_closure_sha256=digest(sources),
        user_statement=user_statement,transport_authorized=False,initialization_authorized=False,
        execution_admitted=False)


def validate_authorization(value,sources=None):
    fields={'schema','scope','allowed_operations','approved_caps','limits','source_pins','source_closure_sha256',
        'user_statement','transport_authorized','initialization_authorized','execution_admitted'}
    need(type(value) is dict and set(value)==fields and value['schema']==AUTHORIZATION_SCHEMA and
         value['scope']==str(C) and exact(value['allowed_operations'],ALLOWED_OPERATIONS) and
         exact(value['approved_caps'],CAPS) and exact(value['limits'],LIMITS),'exact new-scope resource authorization')
    pins=value['source_pins']
    need(type(pins) is dict and len(pins)==SOURCE_COUNT and all(n==p.get('path') for n,p in pins.items()) and
         value['source_closure_sha256']==digest(pins) and (sources is None or exact(pins,sources)),
         'authorization bound to exact complete current source identity')
    need(type(value['user_statement']) is str and value['user_statement'].strip() and
         all(value[k] is False for k in ('transport_authorized','initialization_authorized','execution_admitted')),
         'actual user statement without transport or initialization authority')
    return value


def control_bytes():
    if not C.exists():return 0
    total=0
    for path in C.rglob('*'):
        info=path.lstat()
        need(not path.is_symlink(),'control alias refused')
        if path.is_file():need(info.st_nlink==1,'control hardlink refused');total+=info.st_size
        else:need(path.is_dir(),'control special entry refused')
    return total


def publish(path,value,check=lambda:None):
    path=Path(path)
    need(path.parent==C and C.is_dir() and not os.path.lexists(path),'exclusive already-authorized control publication')
    auth,_=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    data=gzip.compress(raw_json(value),mtime=0) if path.suffix=='.gz' else raw_json(value)
    need(control_bytes()+len(data)<NORMAL_CONTROL_LIMIT_BYTES,'complete control plus final receipt reserve')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return pin(path,check)


def operation_path(kind,operation='build'):
    need(operation=='build' and kind in ('PREPARATION','RESOURCES'),'known immutable preparation evidence')
    return C/(kind+'_BUILD.json.gz')


def launch_path():return C/'BUILD_LAUNCH.json.gz'
def audit_report_path(operation,phase):
    need(operation=='build' and phase in ('before','after'),'known audit boundary')
    return C/('RESOURCE_AUDIT_BUILD_'+phase.upper()+'.json.gz')


def manifest_sha():return old.manifest_sha()


def current_sources(check=lambda:None):
    base,anchors=proposal.frozen_basis(check)
    return proposal.current_sources(base,check),anchors


def tools_now(check=lambda:None):
    base,_=proposal.frozen_basis(check);original_base,_=proposal.old.frozen_basis(check)
    tools,aliases=proposal.old.tools_now(original_base,check)
    need(exact(tools,base['tool_pins']) and exact(aliases,base['tool_aliases']),'exact original eleven tools')
    return tools,aliases


def capture_retained_baseline(full_report=None,check=lambda:None,*,owner_started):
    owner_clock(owner_started)
    base,anchors=proposal.frozen_basis(check);sources=proposal.current_sources(base,check)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,sources)
    for role in ('export','build','candidate'):need(not os.path.lexists(PATHS[role]),'unused intended build output')
    retained=proposal.verify_retained(base,check);tools,aliases=tools_now(check)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,bridge_pins=anchors,
        source_pins=sources,source_closure_sha256=digest(sources),root_paths=base['root_paths'],retained=retained,
        native_inventory=base['native_inventory'],native_directory_identity=base['native_directory_identity'],
        native_binary_registry=base['native_binary_registry'],authorization_pin=ap,tool_pins=tools,tool_aliases=aliases,
        environment=environment(),owner_started=owner_started,document_pin=pin(proposal.DOC,check),
        compiler_started=False,transport_started=False,budget=Budget(owner_started).facts())
    validate_baseline(value,check)
    return publish(BASELINE,value,check),value


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('compiler_started') is False and value.get('transport_started') is False,'actual new authorized retained221 boundary')
    base,anchors=proposal.frozen_basis(check);sources=proposal.current_sources(base,check)
    need(exact(value['bridge_pins'],anchors) and exact(value['source_pins'],sources) and
         value['source_closure_sha256']==digest(sources) and exact(value['root_paths'],base['root_paths']),
         'complete authorized296 source and retained221 root identity')
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,sources)
    need(exact(ap,value['authorization_pin']) and exact(value['environment'],environment()),'actual authorization and Host environment')
    tools,aliases=tools_now(check)
    need(exact(value['tool_pins'],tools) and exact(value['tool_aliases'],aliases) and
         exact(value['native_inventory'],base['native_inventory']) and
         exact(value['native_directory_identity'],base['native_directory_identity']) and
         exact(value['native_binary_registry'],base['native_binary_registry']), 'original native evidence and current tools')
    need(exact(value['retained'],proposal.verify_retained(base,check)),'all retained scopes unchanged')
    validate_budget(value['budget']);return value


def full_resources(check=lambda:None,*,operation,phase,owner_started):
    need(operation=='build' and phase in PHASES,'known new resource phase')
    owner_clock(owner_started,finalization_only=phase=='after')
    baseline,bp=read(BASELINE,check);validate_baseline(baseline,check)
    value=proposal.collect(check,owner_started=owner_started,finalization_only=phase=='after')
    need(exact(value['retained'],baseline['retained']),'same complete retained boundary')
    ledger=value.pop('forecast')
    value.update(schema=RESOURCE_SCHEMA,status='MEASURED_COMPLETE_RESOURCES_READONLY',operation=operation,phase=phase,
        baseline_pin=bp,current_free_bytes=value['filesystem_free_bytes'],current_open_unlinked_bytes=value['fd_observation']['bytes'],
        ledger=ledger,forecast=dict(ledger['values'],gates=ledger['gates'],root_count=225),
        budget=Budget(owner_started,worker=phase in ('before','after'),finalization_only=phase=='after').facts())
    return validate_resources(value,operation=operation,phase=phase,owner_started=owner_started,source_pins=baseline['source_pins'])


def validate_resources(value,*,operation,phase,owner_started,source_pins):
    need(value.get('schema')==RESOURCE_SCHEMA and value.get('status') in
         ('MEASURED_COMPLETE_RESOURCES_READONLY','PASS_PREPARATION_RESOURCES') and value.get('operation')==operation=='build' and
         value.get('phase')==phase in PHASES and value.get('owner_started')==owner_started and
         exact(value['source_pins'],source_pins),'same-owner exact new phase/resources')
    raw=dict(value,schema=proposal.SCHEMA,status=proposal.STATUS,forecast=value['ledger'])
    proposal.validate_collected(raw)
    need(value['current_free_bytes']==value['filesystem_free_bytes'] and
         value['current_open_unlinked_bytes']==value['fd_observation']['bytes'] and
         exact(value['forecast'],dict(value['ledger']['values'],gates=value['ledger']['gates'],root_count=225)),
         'supervisor flattened forecast agrees with full independent ledger')
    validate_budget(value['budget'],worker=phase in ('before','after'),finalization_only=phase=='after');return value


def suite_ids(suite):
    out=[]
    for item in suite:
        if isinstance(item,unittest.TestSuite):out.extend(suite_ids(item))
        else:out.append(item.id())
    return sorted(out)


def expected_pure_ids():
    suite=unittest.TestSuite()
    for name in PURE_MODULES:suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    return suite_ids(suite)


def implementation_backup(sources,check=lambda:None):
    manifest,mp=read(HERE/'QUALIFICATIONS_V2.json.gz',check)
    need(manifest.get('schema')==QUALIFICATION_SCHEMA and manifest['source_closure_sha256']==digest(sources),
         'candidate qualification belongs to exact new sources')
    rp=manifest['implementation_retention_pin'];retained,actual=read(rp['path'],check)
    expected={str(HERE/n):sources[str(HERE/n)] for n in NEW_SOURCE_NAMES}
    need(Path(rp['path']).parent==proposal.OLD_BACKUP and exact(rp,actual) and
         retained.get('status')=='PASS_ALL_ORIGINAL_BYTES_RESTORED' and exact(retained['source_pins'],expected),
         'all nine candidate source bytes backed up in already charged old backup')
    archive=retained['archive_pin'];need(Path(archive['path']).parent==proposal.OLD_BACKUP,'same retained backup archive')
    verify(archive,check);wanted={str(Path(n).relative_to(ROOT)):p for n,p in expected.items()};seen=set();total=0
    with tarfile.open(archive['path'],mode='r|xz') as stream:
        for member in stream:
            check();need(member.name in wanted and member.name not in seen and member.isfile(),'unique exact implementation member')
            row=wanted[member.name];need(member.size==row['size_bytes'],'original source member size')
            h=hashlib.sha256();size=0
            with stream.extractfile(member) as original:
                while chunk:=original.read(65536):
                    check();size+=len(chunk);total+=len(chunk);need(total<2**20,'bounded candidate source archive');h.update(chunk)
            need(size==row['size_bytes'] and h.hexdigest()==row['sha256'],'exact source byte recovery');seen.add(member.name)
    need(seen==set(wanted),'all nine original sources recovered');verify(archive,check)
    return manifest,mp,dict(retention_pin=rp,archive_pin=archive,files=9,bytes=total,all_original_bytes_verified=True)


def qualification_evidence(sources,check=lambda:None):
    base,_=proposal.frozen_basis(check)
    proposal.validate_source_union(base['source_pins'],sources)
    original_sources=base['clean_report']['source_pins']
    qualified=old.qualification_evidence(original_sources,check)
    # Numerical recipe bytes and original native qualification remain unchanged.
    original_prep,op=read(old.operation_path('PREPARATION','build'),check)
    need(original_prep['source_manifest_sha256']==manifest_sha() and exact(original_prep['source_pins'],original_sources),
         'native qualification reused only for unchanged terminal80 numerical recipe')
    study=proposal.observer_evidence(check)
    need(exact(study,base['observer_evidence']),'fixed actual observer study retained')
    manifest,mp,backup=implementation_backup(sources,check)
    pure,rp=read(manifest['pure_report_pin']['path'],check);tool,tp=read(manifest['pure_tool_pin']['path'],check)
    need(exact(rp,manifest['pure_report_pin']) and exact(tp,manifest['pure_tool_pin']) and
         Path(rp['path']).parent==HERE and Path(tp['path']).parent==HERE,'candidate pure evidence in old control')
    end=strict_terminal(tool,rp,'PASS_TERMINAL_LIBPROC_CANDIDATE_PURE')
    ids=expected_pure_ids()
    need(pure.get('status')=='PASS_TERMINAL_LIBPROC_CANDIDATE_PURE' and pure.get('source_count')==SOURCE_COUNT and
         exact(pure.get('source_pins'),sources) and pure.get('source_closure_sha256')==digest(sources) and
         pure.get('declared')==pure.get('executed')==ids and pure.get('count')==len(ids)>0 and
         all(pure.get(k)==0 for k in ('failures','errors','skipped')) and
         pure.get('compiler_started') is False and pure.get('transport_started') is False,'complete actual pure candidate coverage')
    validate_budget(pure['budget']);validate_budget(end['budget'])
    need(end['budget']['elapsed_seconds']>=pure['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=pure['budget']['peak_rss_bytes'],'pure terminal includes publication')
    return dict(**qualified,monitor_qualification=dict(study),new_implementation_backup=backup,
        candidate_test_qualification=dict(manifest_pin=mp,report_pin=rp,tool_pin=tp,count=len(ids)),
        **{k:study[k] for k in OBSERVER_FIELDS})


def prepare(check=lambda:None,*,operation,owner_started):
    need(operation=='build','known new complete-build operation')
    sources,_=current_sources(check)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,sources)
    for role in ('export','build','candidate'):need(not os.path.lexists(PATHS[role]),'unused new build role required')
    qualified=qualification_evidence(sources,check);retained=historical.historical_qualifications(check);tools,aliases=tools_now(check)
    resources=full_resources(check,operation=operation,phase='prepare',owner_started=owner_started)
    resources.update(status='PASS_PREPARATION_RESOURCES',authorization_checked=True,authorization_pin=ap,
        tool_pins=tools,tool_aliases=aliases,source_manifest_sha256=manifest_sha(),**qualified,**retained)
    rp=publish(operation_path('RESOURCES'),resources,check)
    receipt=dict(schema=PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation=operation,**common_fields(),
        source_pins=sources,source_closure_sha256=digest(sources),source_manifest_sha256=manifest_sha(),
        tool_pins=tools,tool_aliases=aliases,resource_report_pin=rp,authorization_pin=ap,owner_started=owner_started,
        measured=resources['forecast'],read_only_host_binding_pending=True,**qualified,**retained)
    validate_preparation_evidence(receipt,check)
    return publish(operation_path('PREPARATION'),receipt,check),receipt


def validate_preparation_shape(receipt):
    fields={'schema','status','operation',*common_fields(),'source_pins','source_closure_sha256','source_manifest_sha256',
        'tool_pins','tool_aliases','resource_report_pin','authorization_pin','owner_started','measured','read_only_host_binding_pending',
        'qualification_manifest_pin','qualification_pins','implementation_backup','monitor_qualification','new_implementation_backup',
        'candidate_test_qualification',*OBSERVER_FIELDS,'gc_qualification_pin','copy_qualification_pin','installed_libraries_pin',
        'historical_references','historical_qualifications_reused','no_new_cross_path_object_equivalence_claim'}
    need(type(receipt) is dict and set(receipt)==fields and receipt.get('schema')==PREPARATION_SCHEMA and
         receipt.get('status')=='PASS_PREPARATION_ONLY' and receipt.get('operation')=='build','exact new formal preparation kind')
    for key,wanted in common_fields().items():need(exact(receipt.get(key),wanted),'new preparation scope '+key)
    sources=receipt.get('source_pins')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and all(n==p.get('path') for n,p in sources.items()) and
         receipt.get('source_closure_sha256')==digest(sources) and receipt.get('read_only_host_binding_pending') is True and
         finite(receipt.get('owner_started')) and receipt['owner_started']>=0 and
         set(receipt['tool_pins'])==set(receipt['tool_aliases'])==TOOL_ROLES,'complete source/tool/original clock')
    for key in OBSERVER_FIELDS:need(type(receipt.get(key)) is dict,'actual persistent observer qualification '+key)
    return receipt


def validate_preparation_evidence(receipt,check=lambda:None):
    validate_preparation_shape(receipt)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth,receipt['source_pins'])
    report,rp=read(operation_path('RESOURCES'),check)
    need(exact(ap,receipt['authorization_pin']) and exact(rp,receipt['resource_report_pin']) and
         report.get('authorization_checked') is True and exact(report['authorization_pin'],ap),'actual exact preparation authority')
    validate_resources(report,operation='build',phase='prepare',owner_started=receipt['owner_started'],source_pins=receipt['source_pins'])
    need(report['status']=='PASS_PREPARATION_RESOURCES' and exact(report['forecast'],receipt['measured']),'prepared conserved ledger')
    qualified=qualification_evidence(receipt['source_pins'],check)
    retained=historical.historical_qualifications(check);tools,aliases=tools_now(check)
    for key,wanted in dict(**qualified,**retained,tool_pins=tools,tool_aliases=aliases).items():
        need(exact(receipt.get(key),wanted) and exact(report.get(key),wanted),'persistent qualification '+key)
    need(receipt['source_manifest_sha256']==report['source_manifest_sha256']==manifest_sha(),'unchanged numerical manifest')
    return receipt


def validate_launch(launch,*,operation,owner_started,owner_pid=None,preparation_pin=None):
    fields={'schema','operation','owner_started','owner_pid','preparation_pin','limits','paths','transport_started',
        'environment','source_closure_sha256','observer_policy',*OBSERVER_FIELDS}
    need(set(launch)==fields and launch['schema']==LAUNCH_SCHEMA and launch['operation']==operation=='build' and
         launch['owner_started']==owner_started and type(launch['owner_pid']) is int and launch['owner_pid']>0 and
         (owner_pid is None or launch['owner_pid']==owner_pid) and
         (preparation_pin is None or exact(launch['preparation_pin'],preparation_pin)) and
         exact(launch['limits'],LIMITS) and exact(launch['paths'],PATHS) and exact(launch['environment'],environment()) and
         exact(launch['observer_policy'],OBSERVER_POLICY) and launch['transport_started'] is False,'one actual scoped same-owner launch')
    for key in OBSERVER_FIELDS:need(type(launch[key]) is dict,'explicit launch observer pin')
    return launch


def audit_worker(operation,phase,budget):
    need(operation=='build' and phase in ('before','after') and budget.finalization_only is (phase=='after'),'bounded resource boundary')
    sys.addaudithook(no_process)
    launch,lp=read(launch_path(),budget.check);prep,pp=read(operation_path('PREPARATION'),budget.check)
    validate_launch(launch,operation=operation,owner_started=budget.started,owner_pid=os.getppid(),preparation_pin=pp)
    validate_preparation_evidence(prep,budget.check)
    need(launch['source_closure_sha256']==prep['source_closure_sha256'] and
         all(exact(launch[k],prep[k]) for k in OBSERVER_FIELDS),'same prepared source/observer launch')
    resources=full_resources(budget.check,operation=operation,phase=phase,owner_started=budget.started)
    report=dict(schema=AUDIT_SCHEMA,status='PASS_READONLY_RESOURCE_AUDIT',operation=operation,phase=phase,
        owner_started=budget.started,owner_pid=launch['owner_pid'],launch_pin=lp,resources=resources,
        budget=budget.facts(),transport_started=False,initialization_started=False,execution_admitted=False)
    rp=publish(audit_report_path(operation,phase),report,budget.check)
    print(json.dumps(dict(status=report['status'],operation=operation,phase=phase,owner_started=budget.started,
        owner_pid=launch['owner_pid'],launch_pin=lp,report_pin=rp,source_closure_sha256=resources['source_closure_sha256'],
        forecast=resources['forecast'],filesystem_free_bytes=resources['current_free_bytes'],
        active_owned_bytes=sum(resources['role_usage'][role]['bytes'] for role in PATHS),
        baseline_open_unlinked_bytes=resources['current_open_unlinked_bytes'],budget=budget.facts(),transport_started=False)))
    return 0


def validate_audit_report(value,phase,started,sources,*,operation='build'):
    need(value.get('schema')==AUDIT_SCHEMA and value.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and
         value.get('operation')==operation and value.get('phase')==phase and value.get('owner_started')==started and
         type(value.get('owner_pid')) is int and value['owner_pid']>0 and value['launch_pin']['path']==str(launch_path()) and
         all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),'same-owner raw resource boundary')
    validate_budget(value['budget'],worker=True,finalization_only=phase=='after')
    return validate_resources(value['resources'],operation=operation,phase=phase,owner_started=started,source_pins=sources)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('proposal','capture','prepare','audit'))
    parser.add_argument('--phase',choices=('before','after'));parser.add_argument('--operation',choices=('build',),default='build')
    parser.add_argument('--owner-start',type=float,required=True);args=parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S')
    need(all(os.environ.get(k)=='1' for k in THREADS),'single numerical thread')
    worker=args.command=='audit';need(not worker or args.phase is not None,'audit phase required')
    budget=Budget(args.owner_start,worker=worker,finalization_only=worker and args.phase=='after')
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('absolute shared Host deadline')))
    remaining=args.owner_start+300-time.monotonic();need(remaining>0,'original Host deadline remains')
    signal.setitimer(signal.ITIMER_REAL,min(20,remaining) if worker else remaining)
    sys.addaudithook(no_process)
    if worker:return audit_worker(args.operation,args.phase,budget)
    if args.command=='proposal':
        value=proposal.collect(budget.check,owner_started=budget.started)
        print(json.dumps(value));return 0
    if args.command=='capture':p,value=capture_retained_baseline(check=budget.check,owner_started=budget.started)
    else:p,value=prepare(check=budget.check,operation='build',owner_started=budget.started)
    print(json.dumps(dict(status=value['status'],report_pin=p,source_count=SOURCE_COUNT,root_count=225,
        budget=budget.facts(),compiler_started=False,transport_started=False)));return 0


if __name__=='__main__':raise SystemExit(main())
