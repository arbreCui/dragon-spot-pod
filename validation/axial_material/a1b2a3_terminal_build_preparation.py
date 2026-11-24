"""Terminal80 complete-build preparation and childless resource boundaries.

Only the approved 282-source native/build/Host scope is eligible. Every native
qualification, historical compiler qualification and original root remains
persistent. This entry cannot authorize initialization or transport.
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

ROOT=Path(__file__).resolve().parents[2]
FOLDER,RUNTIME=ROOT/'validation/axial_material',ROOT/'runtime/a1b2a3'
sys.path[:0]=[str(FOLDER),str(RUNTIME)]
import a1b2a3_gate_build_preparation as old
import a1b2a3_terminal_preparation_resources as proposal
import prefix_forward_terminal_recipe as recipe
import prefix_forward_terminal_native as fixture

historical=old.historical
need,exact,pin,read,verify=old.need,old.exact,old.pin,old.read,old.verify
raw_json,digest,integer,finite=old.raw_json,old.digest,old.integer,old.finite
legacy=old.legacy
MIB=2**20
MODE=recipe.ON
RESOURCE_PATHS=dict(proposal.RESOURCE_PATHS)
PATHS={k:v for k,v in proposal.PATHS.items() if k!='backup'}
C=CONTROL_ROOT=Path(PATHS['control'])
BACKUP=Path(proposal.PATHS['backup'])
CAPS=dict(proposal.CAPS)
LIMITS=dict(old.LIMITS)
PHYSICAL_ALL,SOURCE_ALL=dict(proposal.PHYSICAL),dict(proposal.SOURCE)
PHYSICAL={k:PHYSICAL_ALL[k] for k in PATHS}
SOURCE_ENVELOPES={k:SOURCE_ALL[k] for k in PATHS}
ENVELOPES=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=PHYSICAL['build'],
               candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=PHYSICAL['control'])
FINAL_RECEIPT_RESERVE_BYTES=128*1024
NORMAL_CONTROL_LIMIT_BYTES=PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES
THREADS,TOOL_ROLES=old.THREADS,old.TOOL_ROLES
NEW_SOURCE_NAMES=proposal.NEW_SOURCE_NAMES
SOURCE_COUNT=282
BASELINE=C/'RETAINED_BASELINE.json.gz'
BASELINE_SCHEMA='SPOT_TERMINAL_RETAINED_215_ROOT_BASELINE_V1'
BASELINE_STATUS='PASS_FROZEN_215_ROOT_BOUNDARY'
PREPARATION_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_V1'
RESOURCE_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_RESOURCES_V1'
AUTHORIZATION_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_AUTHORIZATION_V1'
AUDIT_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_RESOURCE_WORKER_V1'
LAUNCH_SCHEMA='SPOT_PREFIX_FORWARD_TERMINAL_BUILD_LAUNCH_V1'
QUALIFICATION_SCHEMA='SPOT_TERMINAL_BUILD_QUALIFICATIONS_V1'
ALLOWED_OPERATIONS=['terminal80-native-complete-build-readonly-no-transport']
PHASES=('prepare','before','after')
HISTORICAL_SCOPE=old.HISTORICAL_SCOPE
environment,owner_clock,validate_budget,no_process=old.environment,old.owner_clock,old.validate_budget,old.no_process
strict_terminal=old.strict_terminal
validate_native_cleanup=old.validate_native_cleanup
verify_command_output=proposal.verify_command_stdout


class Budget(old.Budget):
    def __init__(self,started,*,worker=False,finalization_only=False):
        super().__init__(started,worker=worker,finalization_only=finalization_only)
        self.worker_started=STARTED


def common_fields():
    return dict(scope=str(C),control=MODE,paths=dict(PATHS),limits=dict(LIMITS),
        resource_paths=dict(RESOURCE_PATHS),resource_envelopes=dict(PHYSICAL_ALL),
        source_resource_envelopes=dict(SOURCE_ALL),resource_caps=dict(CAPS),
        envelopes=dict(ENVELOPES),source_envelopes=dict(SOURCE_ENVELOPES),
        environment=environment(),transport_authorized=False,initialization_authorized=False,execution_admitted=False)


def authorization_template(user_statement):
    return validate_authorization(dict(schema=AUTHORIZATION_SCHEMA,status='APPROVED_PREPARATION_ONLY',
        user_statement=user_statement,allowed_operations=list(ALLOWED_OPERATIONS),**common_fields()))


def validate_authorization(value):
    need(type(value) is dict and set(value)=={'schema','status','user_statement','allowed_operations',*common_fields()} and
         value['schema']==AUTHORIZATION_SCHEMA and value['status']=='APPROVED_PREPARATION_ONLY',
         'exact terminal80 8.375GiB/518MiB preparation authority')
    for key,wanted in common_fields().items():need(exact(value[key],wanted),'authorization field differs: '+key)
    need(value['allowed_operations']==ALLOWED_OPERATIONS and type(value['user_statement']) is str and
         value['user_statement'].strip() and os.getuid()==os.geteuid(),'actual same-user scoped authorization')
    return value


def operation_path(stem,operation):
    need(operation=='build' and stem in ('PREPARATION','RESOURCES'),'known build receipt')
    return C/(stem+'_BUILD.json.gz')


def launch_path(operation='build'):
    need(operation=='build','known launch');return C/'BUILD_LAUNCH.json.gz'


def audit_report_path(operation,phase):
    need(operation=='build' and phase in ('before','after'),'known audit boundary')
    return C/('RESOURCE_AUDIT_BUILD_'+phase.upper()+'.json.gz')


def publish(path,value,check=lambda:None):
    path=historical.old.previous.safe(path)
    need(path.parent==C and C.is_dir() and not os.path.lexists(path),'exclusive existing new-control publication')
    data=raw_json(value)
    if path.suffix=='.gz':data=gzip.compress(data,mtime=0)
    need(historical.old.previous.bytes_in(C)+len(data)<NORMAL_CONTROL_LIMIT_BYTES,'control preserves final128KiB')
    check()
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();need(historical.old.previous.bytes_in(C)<NORMAL_CONTROL_LIMIT_BYTES,'complete control envelope')
    return pin(path,check)


def manifest_sha():
    manifest,_,_=recipe.source_plan(MODE)
    return recipe.sha_bytes(recipe.canonical(manifest))


def current_sources(check=lambda:None):
    base,anchors=proposal.frozen_basis(check)
    return proposal.current_sources(base,check),anchors


def tools_now(check=lambda:None):
    base,_=proposal.frozen_basis(check);return proposal.tools_now(base,check)


def complete_roots(inherited):
    proposal.root_paths(inherited,215)
    return proposal.root_paths([*inherited,*RESOURCE_PATHS.values()],221)


def capture_retained_baseline(full_report=None,check=lambda:None,*,owner_started):
    owner_clock(owner_started)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    base,anchors=proposal.frozen_basis(check)
    need(auth['user_statement']==base['authorization']['user_text'],'same already-approved actual statement')
    sources=proposal.current_sources(base,check);retained=proposal.verify_retained(base,check)
    registry=proposal.retained_binary_registry(check,base=base)
    rows=proposal.previous.inventory(proposal.C,check)
    tools,aliases=proposal.tools_now(base,check)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,bridge_pins=anchors,
        source_pins=sources,source_closure_sha256=digest(sources),root_paths=base['old_basis']['root_paths'],
        retained=retained,native_inventory=rows,native_directory_identity=proposal.identity(proposal.C.lstat()),
        native_binary_registry=registry,authorization_pin=ap,tool_pins=tools,tool_aliases=aliases,
        environment=environment(),owner_started=owner_started,document_pin=pin(proposal.DOC,check),
        compiler_started=False,transport_started=False,budget=Budget(owner_started).facts())
    validate_baseline(value,check)
    return publish(BASELINE,value,check),value


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('transport_started') is False and value.get('compiler_started') is False,'frozen old215/new-native build boundary')
    base,anchors=proposal.frozen_basis(check)
    need(exact(value['bridge_pins'],anchors) and exact(value['root_paths'],base['old_basis']['root_paths']) and
         value['source_closure_sha256']==digest(value['source_pins']),'baseline source/root origin')
    proposal.validate_source_union(base,value['source_pins'])
    for row in value['source_pins'].values():verify(row,check)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    need(exact(ap,value['authorization_pin']) and auth['user_statement']==base['authorization']['user_text'] and
         exact(value['environment'],environment()),'actual build authorization and Host environment')
    tools,aliases=proposal.tools_now(base,check)
    need(exact(value['tool_pins'],tools) and exact(value['tool_aliases'],aliases),'frozen eleven tools')
    need(proposal.identity(proposal.C.lstat())==value['native_directory_identity'],'native evidence directory frozen for build')
    proposal.previous.inventory(proposal.C,check,expected=value['native_inventory'])
    proposal.binary_exemptions(value['native_inventory'],value['native_binary_registry'],check)
    validate_budget(value['budget'])
    return value


def full_resources(check=lambda:None,*,operation,phase,owner_started):
    need(operation=='build' and phase in PHASES,'known full resource phase')
    owner_clock(owner_started,finalization_only=phase=='after')
    baseline,bp=read(BASELINE,check);validate_baseline(baseline,check)
    report=proposal.collect(check,owner_started=owner_started,binary_registry=baseline['native_binary_registry'])
    need(exact(report['retained'],baseline['retained']),'all old215 roots unchanged')
    ledger=report.pop('forecast')
    report.update(schema=RESOURCE_SCHEMA,status='MEASURED_COMPLETE_RESOURCES_READONLY',operation=operation,phase=phase,
        baseline_pin=bp,current_free_bytes=report['filesystem_free_bytes'],
        current_open_unlinked_bytes=report['fd_observation']['bytes'],ledger=ledger,
        forecast=dict(ledger['values'],gates=ledger['gates'],root_count=221),budget=Budget(owner_started,
            worker=phase in ('before','after'),finalization_only=phase=='after').facts())
    return validate_resources(report,operation=operation,phase=phase,owner_started=owner_started,
                              source_pins=baseline['source_pins'])


def validate_resources(report,*,operation,phase,owner_started,source_pins):
    need(report.get('schema')==RESOURCE_SCHEMA and report.get('status') in
         ('MEASURED_COMPLETE_RESOURCES_READONLY','PASS_PREPARATION_RESOURCES') and
         report.get('operation')==operation=='build' and report.get('phase')==phase in PHASES and
         report.get('owner_started')==owner_started and report['source_count']==SOURCE_COUNT and report['root_count']==221,
         'complete same-owner phase resource report')
    need(exact(report['source_pins'],source_pins) and report['source_closure_sha256']==digest(source_pins) and
         all(report[k] is False for k in ('transport_started','transport_authorized','execution_admitted')),
         'complete source closure without transport authority')
    base,anchors=proposal.frozen_basis()
    need(exact(report['anchors'],anchors) and exact(report['root_paths'],proposal.complete_roots(base)) and
         exact(report['physical_envelopes'],PHYSICAL_ALL) and exact(report['source_envelopes'],SOURCE_ALL) and
         report['external_envelope_bytes']==proposal.EXTERNAL,'six complete role envelopes')
    proposal.validate_source_union(base,source_pins)
    roles=report['role_usage'];need(set(roles)==set(proposal.PATHS),'five current build-role inventories')
    for role,row in roles.items():
        need(row['path']==proposal.PATHS[role] and 0<=integer(row['source_bytes'])<=integer(row['bytes'])<PHYSICAL_ALL[role]
             and row['source_bytes']<SOURCE_ALL[role],'full role accounting: '+role)
    pool=report['native_pool']
    need(pool['current_bytes']<proposal.PHYSICAL_POOL_BYTES and pool['current_source_bytes']<proposal.SOURCE_POOL_BYTES
         and pool['external_bytes']<proposal.EXTERNAL,'native and external complete envelopes')
    calculated=proposal.live_projected(base,pool['current_bytes'],report['current_open_unlinked_bytes'],
        report['current_free_bytes'],other_actual_bytes=sum(x['bytes'] for x in roles.values()))
    need(exact(calculated,report['ledger']) and exact(report['forecast'],dict(calculated['values'],
         gates=calculated['gates'],root_count=221)) and all(v is True for v in calculated['gates'].values()),
         'independent complete conserved forecast')
    validate_budget(report['budget'],worker=phase in ('before','after'),finalization_only=phase=='after')
    return report


def expected_pure_ids():
    owner=importlib.import_module('a1b2a3_terminal_native_validation')
    return owner.native.previous.suite_ids(owner.pure_suite())


def validate_bound_tools(value,check=lambda:None):
    base,anchors=proposal.frozen_basis(check);saved=value['bound_tools']
    need(set(saved)=={'clean_bridge_pin','aliases','resolved_paths','tool_pins'} and
         exact(saved['clean_bridge_pin'],anchors['bridge_pin']),'native tools originate in approved clean bridge')
    for field in ('aliases','resolved_paths','tool_pins'):
        need(set(saved[field])=={'fc','ps'},'both exact bound native tools')
    for role,field in (('fc','compiler_pin'),('ps','ps_pin')):
        expected=base['actual_tool_pins'][role]
        need(exact(saved['tool_pins'][role],expected) and saved['aliases'][role]==base['actual_tool_aliases'][role] and
             saved['resolved_paths'][role]==expected['path']==str(Path(saved['aliases'][role]).resolve(strict=True)) and
             exact(value[field],{k:expected[k] for k in ('path','size_bytes','sha256')}),'actual qualified compiler/ps identity')
        verify(expected,check,tool=True)
    need(saved['aliases']['ps']==saved['resolved_paths']['ps']=='/bin/ps','fixed system process observer')
    return saved


def validate_reader_boundaries(value,owner_pid):
    rows=value.get('reader_boundary_evidence')
    expected=[(tag,case,phase) for tag,case,*_ in fixture.CASES for phase in ('before','after')]
    need(type(rows) is list and len(rows)==len(expected)==18 and value['owner_pid']==owner_pid,
         'eighteen actual same-owner reader resource boundaries')
    elapsed=-1.;samples=-1
    for row,wanted in zip(rows,expected):
        need((row.get('tag'),row.get('scenario'),row.get('phase'))==wanted and
             row.get('status')=='PASS_DETACHED_READER_BOUNDARY' and not row.get('failure') and
             row.get('owner_pid')==owner_pid and row.get('owner_started')==value['owner_started'] and
             row.get('active_child') is False and row.get('pending_child') is False,'ordered childless reader boundary')
        need(finite(row.get('elapsed_seconds')) and elapsed<=row['elapsed_seconds']<=value['elapsed_seconds']<290 and
             0<=integer(row['sampled_tree_peak_bytes'])<=integer(row['conservative_tree_peak_bytes'])<=
             value['conservative_tree_peak_bytes']<512*MIB,'reader time and complete tree RSS')
        before,after=integer(row['fd_samples_before']),integer(row['fd_samples'])
        need(samples<=before<after<=value['fd_samples'] and row['open_unlinked_bytes']<proposal.PHYSICAL_POOL_BYTES and
             row['physical_pool_peak_bytes']<proposal.PHYSICAL_POOL_BYTES and row['source_pool_peak_bytes']<proposal.SOURCE_POOL_BYTES and
             exact(row['resource_gates'],dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
             'refreshed full descriptor and resource gates')
        elapsed,samples=row['elapsed_seconds'],after
    return rows


def validate_validation_report(value,tool,rp,sources,mode,check=lambda:None):
    need(mode in ('pure','native'),'known qualification mode')
    status='PASS_TERMINAL_PREPARATION_'+mode.upper();end=strict_terminal(tool,rp,status)
    need(value.get('schema')=='SPOT_TERMINAL_PREPARATION_VALIDATION_V1' and value.get('status')==status and
         value.get('mode')==mode and value.get('failure') is None and exact(value['source_pins'],sources) and
         len(sources)==SOURCE_COUNT and value['source_closure_sha256']==digest(sources),'actual complete same282 qualification')
    need(exact(value['limits'],proposal.LIMITS) and finite(value['elapsed_seconds']) and 0<=value['elapsed_seconds']<290 and
         0<=integer(value['sampled_tree_peak_bytes'])<=integer(value['conservative_tree_peak_bytes'])<512*MIB,
         'original qualification time and full tree limits')
    legacy.validate_budget(end['budget'])
    need(end['budget']['elapsed_seconds']>=value['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=value['conservative_tree_peak_bytes'] and end['source_count']==SOURCE_COUNT and
         end['root_count']==216 and end['complete_root_count']==221 and
         end['source_closure_sha256']==digest(sources) and exact(end['baseline_pin'],value['baseline_pin']) and
         end.get('failure') is None,'actual terminal includes report publication')
    validate_bound_tools(value,check)
    need(all(value.get(k) is False for k in ('production_build_started','transport_started','initialization_started','execution_admitted')) and
         end['transport_started'] is False and end['execution_admitted'] is False,'qualification never executes transport')
    tests=value['tests'];need(type(tests) is list and len(tests)==1,'one complete declared suite')
    suite=tests[0];ids=suite['declared']
    need(type(ids) is list and ids==suite['executed'] and len(ids)==len(set(ids))==suite['count'] and bool(ids) and
         all(type(suite[k]) is int and suite[k]==0 for k in ('failures','errors','skipped')),'all tests ran once without skip')
    if mode=='pure':
        need(value['compiler_started'] is end['compiler_started'] is False and
             value['native_fixture_started'] is end['native_fixture_started'] is False and
             ids==expected_pure_ids() and value['commands']==[] and value['reader_boundary_evidence']==[],
             'full pure suite without any native process')
        return value
    observation=value['observations'];commands=value['commands']
    work=proposal.C/(Path(rp['path']).parent.name+'_WORK')
    plan=fixture.expected_commands(work,value['compiler_pin']['path'])
    generated=observation['generated_sources'];registered=value['source_registrations']
    need(type(generated) is dict and type(registered) is dict and bool(generated) and
         set(registered)=={str(work/name) for name in generated} and
         all(name==row['path'] for name,row in registered.items()) and
         all(Path(name).name==name and exact(row,{k:registered[str(work/name)][k]
             for k in ('size_bytes','sha256')}) for name,row in generated.items()),
         'fixture declared generated bytes match every actual registered compiler input')
    need(value['compiler_started'] is end['compiler_started'] is True and
         value['native_fixture_started'] is end['native_fixture_started'] is True and
         observation['schema']==fixture.SCHEMA and observation['status']==fixture.STATUS and
         ids==list(fixture.CHECKS) and exact(observation['tests'],suite) and len(commands)==len(plan)==30 and
         len(observation['cases'])==len(fixture.CASES)==9,'full thirty-command native qualification')
    owners=set()
    for command,wanted in zip(commands,plan):
        need(exact(command['argv'],wanted['argv']) and command['cwd']==wanted['cwd'] and
             command['kind']==('compiler' if wanted['kind']=='compiler' else 'manufactured-group-kernel') and
             type(command['returncode']) is int and command['returncode']==wanted['returncode'] and
             command.get('launch_attempts')==1 and command.get('exit_status_observed') is True and not command.get('failure') and
             finite(command['elapsed_seconds']) and 0<=command['elapsed_seconds']<20 and
             command['wall_cap_seconds']==command['cpu_cap_seconds']==20 and command.get('stdout_eof_observed') is True and
             command.get('saved_stdout_exact_readback') is True and command.get('raw_stdout_disk_bytes')==0 and
             not command.get('stream_finalization_errors') and not command.get('stdout_evidence_error'),
             'exact bounded command order/argv/exit and saved stdout')
        owners.add(validate_native_cleanup(command));verify_command_output(command,check)
    need(len(owners)==1,'one owner across native command sequence');validate_reader_boundaries(value,next(iter(owners)))
    for case,(tag,scenario,_,_),wanted in zip(observation['cases'],fixture.CASES,plan[20:29]):
        need(case['tag']==tag and case['scenario']==scenario and exact(case['argv'],wanted['argv']) and
             case['cwd']==wanted['cwd'] and case['returncode']==wanted['returncode'],'actual ordered native scenarios')
    helper=observation['helper']
    need(exact(helper['argv'],plan[29]['argv']) and helper['cwd']==plan[29]['cwd'] and
         type(helper['returncode']) is int and helper['returncode']==0 and
         type(helper['rows']) is int and helper['rows']==8 and type(helper['rejections']) is int and helper['rejections']==2 and
         all(helper[k] is True for k in ('direct_signed_bits_verified','nonfinite_input_rejected','nonfinite_result_rejected')) and
         helper['native_transport_equivalence_verified'] is False and
         helper['stdout_bytes']==commands[29]['stdout_bytes'] and helper['stdout_sha256']==commands[29]['stdout_sha256'] and
         observation['physics_qualified'] is False and observation['native_transport_equivalence_verified'] is False and
         exact(observation['comparisons'],dict(first_30_physical_bit_patterns_equal=True,
             first_30_original_streams_byte_equal=True,all_1800_by_370_field_elements_checked=True,
             all_370_terminal_group_oracles_verified=True,all_three_terminal_block_oracles_verified=True,
             disabled_complete_diagnostic_objects_equal=True)),'fixed independent row/object checks, no physics claim')
    proposal.successful_products(value,work,check)
    return value


def verify_implementation_archive(archive,source_pins,check=lambda:None):
    """Independently stream every original implementation byte; never extract."""
    wanted={str(Path(name).relative_to(ROOT)):p for name,p in source_pins.items()}
    need(set(wanted)==set(NEW_SOURCE_NAMES),'exact fifteen implementation archive members')
    verify(archive,check);seen=set();total=0
    with tarfile.open(archive['path'],mode='r|xz') as stream:
        for member in stream:
            check()
            need(member.name in wanted and member.name not in seen and member.isfile(),
                 'unique ordinary exact implementation archive member')
            expected=wanted[member.name];need(member.size==expected['size_bytes'],'original member size')
            hashed=hashlib.sha256();size=0
            with stream.extractfile(member) as original:
                while chunk:=original.read(65536):
                    check();size+=len(chunk);total+=len(chunk)
                    need(total<proposal.EXTERNAL,'bounded complete external source archive');hashed.update(chunk)
            need(size==expected['size_bytes'] and hashed.hexdigest()==expected['sha256'],'original implementation member bytes')
            seen.add(member.name)
    need(seen==set(wanted),'all fifteen source members restored');verify(archive,check)
    return dict(files=len(seen),bytes=total,all_original_bytes_verified=True)


def qualification_evidence(sources,check=lambda:None):
    value,qp=read(C/'QUALIFICATIONS.json.gz',check)
    required={'schema','source_closure_sha256','pure_report_pin','pure_tool_pin','native_report_pin','native_tool_pin','implementation_retention_pin'}
    need(set(value)==required and value['schema']==QUALIFICATION_SCHEMA and value['source_closure_sha256']==digest(sources),
         'explicit immutable full-source qualification pointers')
    for mode in ('pure','native'):
        rp,tp=value[mode+'_report_pin'],value[mode+'_tool_pin']
        need(Path(rp['path']).is_relative_to(proposal.C) and Path(tp['path']).parent==proposal.C,'native-scope evidence')
        report,actual=read(rp['path'],check);tool,actualtool=read(tp['path'],check)
        need(exact(rp,actual) and exact(tp,actualtool),'actual original qualification pins')
        validate_validation_report(report,tool,rp,sources,mode,check)
    rp=value['implementation_retention_pin'];retained,actual=read(rp['path'],check)
    need(Path(rp['path']).parent==BACKUP and exact(rp,actual) and
         retained['schema']=='SPOT_TERMINAL_BUILD_IMPLEMENTATION_RETENTION_V1' and
         retained['status']=='PASS_ALL_ORIGINAL_BYTES_RESTORED' and
         exact(retained['source_pins'],{str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES}) and
         retained['restore']['all_original_bytes_verified'] is True and retained['restore']['files']==15,
         'all fifteen original implementation files independently restored')
    archive=retained['archive_pin'];need(Path(archive['path']).parent==BACKUP and archive['size_bytes']<PHYSICAL_ALL['backup'],
                                       'bounded separate implementation archive')
    verify_implementation_archive(archive,retained['source_pins'],check)
    return dict(qualification_manifest_pin=qp,qualification_pins=value,
                implementation_backup=dict(retention_pin=rp,archive_pin=archive))


def prepare(check=lambda:None,*,operation,owner_started):
    need(operation=='build','known preparation')
    for role in ('export','build','candidate'):need(not os.path.lexists(PATHS[role]),'unused new build role required')
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    sources,_=current_sources(check);qualified=qualification_evidence(sources,check)
    retained=historical.historical_qualifications(check);tools,aliases=tools_now(check)
    resources=full_resources(check,operation=operation,phase='prepare',owner_started=owner_started)
    manifest=manifest_sha()
    resources.update(status='PASS_PREPARATION_RESOURCES',authorization_checked=True,authorization_pin=ap,
        tool_pins=tools,tool_aliases=aliases,source_manifest_sha256=manifest,**qualified,**retained)
    rp=publish(operation_path('RESOURCES',operation),resources,check)
    receipt=dict(schema=PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation=operation,**common_fields(),
        source_pins=sources,source_closure_sha256=digest(sources),source_manifest_sha256=manifest,
        tool_pins=tools,tool_aliases=aliases,resource_report_pin=rp,authorization_pin=ap,
        owner_started=owner_started,measured=resources['forecast'],read_only_host_binding_pending=True,**qualified,**retained)
    validate_preparation_evidence(receipt,check)
    return publish(operation_path('PREPARATION',operation),receipt,check),receipt


def validate_preparation_shape(receipt):
    fields={'schema','status','operation',*common_fields(),'source_pins','source_closure_sha256','source_manifest_sha256',
        'tool_pins','tool_aliases','resource_report_pin','authorization_pin','owner_started','measured',
        'read_only_host_binding_pending','qualification_manifest_pin','qualification_pins','implementation_backup',
        'gc_qualification_pin','copy_qualification_pin','installed_libraries_pin','historical_references',
        'historical_qualifications_reused','no_new_cross_path_object_equivalence_claim'}
    need(type(receipt) is dict and set(receipt)==fields and receipt['schema']==PREPARATION_SCHEMA and
         receipt['status']=='PASS_PREPARATION_ONLY' and receipt['operation']=='build','exact terminal preparation receipt')
    for key,wanted in common_fields().items():need(exact(receipt[key],wanted),'preparation scope differs: '+key)
    need(len(receipt['source_pins'])==SOURCE_COUNT and receipt['source_closure_sha256']==digest(receipt['source_pins']) and
         all(n==p['path'] for n,p in receipt['source_pins'].items()) and
         set(receipt['tool_pins'])==set(receipt['tool_aliases'])==TOOL_ROLES and finite(receipt['owner_started']) and
         receipt['owner_started']>=0 and receipt['read_only_host_binding_pending'] is True,'source/tool/clock identity')
    return receipt


def validate_preparation_evidence(receipt,check=lambda:None):
    validate_preparation_shape(receipt)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    report,rp=read(operation_path('RESOURCES','build'),check)
    need(exact(ap,receipt['authorization_pin']) and exact(rp,receipt['resource_report_pin']) and
         report.get('authorization_checked') is True and exact(report['authorization_pin'],ap),'actual preparation authority and report')
    validate_resources(report,operation='build',phase='prepare',owner_started=receipt['owner_started'],source_pins=receipt['source_pins'])
    need(report['status']=='PASS_PREPARATION_RESOURCES' and exact(report['forecast'],receipt['measured']),'prepared conserved ledger')
    qualified=qualification_evidence(receipt['source_pins'],check)
    retained=historical.historical_qualifications(check);tools,aliases=tools_now(check)
    for key,wanted in dict(**qualified,**retained,tool_pins=tools,tool_aliases=aliases).items():
        need(exact(receipt.get(key),wanted) and exact(report.get(key),wanted),'persistent qualification: '+key)
    need(receipt['source_manifest_sha256']==report['source_manifest_sha256']==manifest_sha(),'exact derived manifest')
    return receipt


def validate_launch(launch,*,operation,owner_started,owner_pid=None,preparation_pin=None):
    fields={'schema','operation','owner_started','owner_pid','preparation_pin','limits','paths','transport_started','environment','source_closure_sha256'}
    need(set(launch)==fields and launch['schema']==LAUNCH_SCHEMA and launch['operation']==operation=='build' and
         launch['owner_started']==owner_started and type(launch['owner_pid']) is int and launch['owner_pid']>0 and
         (owner_pid is None or launch['owner_pid']==owner_pid) and
         (preparation_pin is None or exact(launch['preparation_pin'],preparation_pin)) and
         exact(launch['limits'],LIMITS) and exact(launch['paths'],PATHS) and exact(launch['environment'],environment()) and
         launch['transport_started'] is False,'one actual same-owner build launch')
    return launch


def audit_worker(operation,phase,budget):
    need(operation=='build' and phase in ('before','after') and budget.finalization_only is (phase=='after'),'bounded audit phase')
    sys.addaudithook(no_process)
    launch,lp=read(launch_path(),budget.check);prep,pp=read(operation_path('PREPARATION','build'),budget.check)
    validate_launch(launch,operation=operation,owner_started=budget.started,owner_pid=os.getppid(),preparation_pin=pp)
    validate_preparation_evidence(prep,budget.check)
    need(launch['source_closure_sha256']==prep['source_closure_sha256'],'launch source closure')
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
         all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),'same-owner closed resource audit')
    validate_budget(value['budget'],worker=True,finalization_only=phase=='after')
    return validate_resources(value['resources'],operation=operation,phase=phase,owner_started=started,source_pins=sources)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('audit','prepare'));parser.add_argument('--phase',choices=('before','after'))
    parser.add_argument('--operation',choices=('build',),required=True);parser.add_argument('--owner-start',type=float,required=True)
    args=parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S required')
    need(all(os.environ.get(n)=='1' for n in THREADS),'one numerical thread')
    worker=args.command=='audit';need(not worker or args.phase is not None,'audit phase required')
    budget=Budget(args.owner_start,worker=worker,finalization_only=worker and args.phase=='after');sys.addaudithook(no_process)
    if worker:
        signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('20s resource worker cap')))
        signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+20-time.monotonic()))
        return audit_worker(args.operation,args.phase,budget)
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('300s complete Host cap')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,budget.started+300-time.monotonic()))
    rp,receipt=prepare(budget.check,operation=args.operation,owner_started=budget.started)
    print(json.dumps(dict(status=receipt['status'],report_pin=rp,budget=budget.facts(),transport_started=False)))
    return 0


if __name__=='__main__':raise SystemExit(main())
