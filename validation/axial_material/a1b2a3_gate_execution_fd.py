"""Authenticated same-PID first-forward-prefix gate60 V1 exec with reserved complete closeout. No action occurs on import.

The preparation PLAN grants no execution authority. A distinct user-approved
authorization and an exclusive owner claim are mandatory immediately before exec.
"""
from __future__ import annotations
import argparse
import hashlib
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time

import a1b2a3_equation_execution_fd as shared
import a1b2a3_prefix_execution_process as retained

ROOT=shared.ROOT
FOLDER=shared.FOLDER
FORMAL_C=ROOT/'validation/artifacts/a1b2a3-gate-plan-20261101'
C=ROOT/'validation/artifacts/a1b2a3-gate-execution-20261101-01'
BACKUP_ROOT=ROOT/'validation/artifacts/a1b2a3-gate-execution-backup-20261101-01'
OUT=ROOT/'validation/artifacts/a1b2a3-gate-test-20261101'
CONTEXT=OUT/'context'
SELF=Path(__file__).absolute()
PYTHON=shared.PYTHON
MODE='first-forward-prefix-active-gate60'
FORMAL_SHA='a892cf30bc4ae42374dbc1d77d7b8bb59da97b4ce7bcddfad0123ad72c35c78b'
CRITERIA_SHA='4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
GATE_CRITERIA_SHA='618141857a3fe319ded5d47dd8326374edc34038864b01ed88e6d032ee2d1155'
LIMITS=dict(native_seconds=20,host_seconds=300,rss_bytes=512*2**20,threads=1,
    attempts=1,retries=0,output_bytes=128*2**20,log_bytes=32*2**20,control_bytes=3*2**20)
CAPS=dict(fresh_bytes=8204058624,source_bytes=457179136)
FORMAL_CAPS=dict(fresh_bytes=61*2**27,source_bytes=430*2**20)
SOURCE_NAMES=tuple(prefix+suffix+'.py' for prefix in ('a1b2a3_gate_execution','test_a1b2a3_gate_execution')
    for suffix in ('','_fd','_resources','_analysis'))
FINAL_RECEIPT_RESERVE_BYTES=512*2**10
CONTROL_CAPACITY_CONTRACT=dict(schema='SPOT_GATE_CONTROL_CAPACITY_V1',control_bytes=3*2**20,
    admission_bytes=320*2**10,ancillary_bytes=64*2**10,final_receipt_bytes=FINAL_RECEIPT_RESERVE_BYTES,backup_bytes=2*2**20,process_evidence_bytes=8*2**20)
CONTROL_RESERVATION_SCHEMA='SPOT_GATE_CONTROL_RESERVATION_V1'
RESERVATION_SCHEMA=CONTROL_RESERVATION_SCHEMA
CONTROL_RESERVATION_KEYS={'schema','plan_pin','source_pins','capacity_contract','phase','control_bytes','remaining_bytes','required_remaining_bytes'}
SCHEMA='SPOT_GATE_EXECUTION_PREPARATION_PLAN_V1'
AUTH_SCHEMA='SPOT_GATE_ONCE_EXECUTION_AUTHORIZATION_V1'
CLAIM_SCHEMA='SPOT_GATE_EXECUTION_CLAIM_V1'
RESOURCE_AUTH_SCHEMA='SPOT_GATE_EXECUTION_RESOURCE_AUTHORIZATION_V1'
RESOURCE_AUTH_KEYS={'schema','scope','approved_caps','unchanged_limits','user_statement','transport_authorized'}
PLAN_KEYS={'schema','mode','preparation_preflight_pin','control_capacity_contract','resource_authorization_pin','formal_plan_pin','limits','caps','source_pins','python_pin','ps_pin',
    'runtime_pin','runtime_library_pins','input_pins','staged_input_pins','deck_pin',
    'context_path','output_path','control_path','claim_path','fd_receipt_path','run_invocation_path',
    'authorization_path','criteria_sha256','gate_criteria_sha256','baseline_log_pin','parent_log_pin','evidence',
    'transport_authorized_by_plan','execution_authorization_separate'}
AUTH_KEYS={'schema','scope','plan_pin','limits','caps','user_statement','bounded_transport_authorized','long_transport_authorized'}
CLAIM_KEYS={'schema','plan_pin','control_capacity_pin','authorization_pin','live_admission_pin','owner_pid','owner_started','created_monotonic','native_attempts_allowed','retries'}
EVIDENCE_KEYS={'tests_pin','tests_tool_pin','live_pin','live_tool_pin','formal_host_pin','formal_host_tool_pin'}
need,exact,verify,load,decode=shared.need,shared.exact,shared.verify,shared.load,shared.decode
environment=shared.environment
ATTEMPTED=False


def closed_tool(tool,report_pin):
    calls=tool.get('calls') if type(tool) is dict else None
    need(type(calls) is list and bool(calls),'actual terminal call chain required')
    for row in calls[:-1]:
        need(type(row) is dict and 'exit_code' not in row and type(row.get('session_id')) is int,
             'prior failed/completed invocation cannot be hidden in terminal chain')
    last=calls[-1]
    need(type(last) is dict and type(last.get('exit_code')) is int and last['exit_code']==0 and
         'session_id' not in last and type(last.get('output')) is str,'actual closed zero terminal required')
    try:final=decode(last['output'].strip())
    except (ValueError,TypeError,UnicodeError) as error:
        raise shared.Refusal('one complete terminal JSON object required') from error
    need(type(final) is dict and exact(final.get('report_pin'),report_pin),'terminal report pin differs')
    return final


def validate_shape(plan):
    need(type(plan) is dict and set(plan)==PLAN_KEYS and plan['schema']==SCHEMA and plan['mode']==MODE,'exact first-forward execution PLAN required')
    need(exact(plan['limits'],LIMITS) and exact(plan['caps'],CAPS),'unchanged complete resource limits required')
    need(plan['transport_authorized_by_plan'] is False and plan['execution_authorization_separate'] is True,
         'preparation PLAN cannot grant transport authority')
    paths=dict(context_path=CONTEXT,output_path=OUT,control_path=C,
        claim_path=C/'EXECUTION_CLAIM.json',fd_receipt_path=C/'EXECUTION_FD_BEFORE_EXEC.json',
        run_invocation_path=C/'EXECUTION_RUN_INVOCATION.json',authorization_path=C/'EXECUTION_AUTHORIZATION.json.gz')
    need(all(plan[k]==str(v) for k,v in paths.items()),'fixed fresh execution paths required')
    need(plan['formal_plan_pin']['path']==str(FORMAL_C/'PLAN.json.gz') and plan['formal_plan_pin']['sha256']==FORMAL_SHA,
         'fixed formal PLAN required')
    need(type(plan['preparation_preflight_pin']) is dict and
         plan['preparation_preflight_pin'].get('path')==str(C/'PREPARATION_PREFLIGHT.json.gz'),
         'persistent same-owner preparation preflight required')
    need(exact(plan['control_capacity_contract'],CONTROL_CAPACITY_CONTRACT),'complete control lifecycle slots required')
    need(plan['criteria_sha256']==CRITERIA_SHA and plan['gate_criteria_sha256']==GATE_CRITERIA_SHA,
         'frozen original residual and true-gate contracts required')
    need(type(plan['source_pins']) is dict and len(plan['source_pins'])==261 and
         {str(FOLDER/n) for n in SOURCE_NAMES}<=set(plan['source_pins']),
         'all eight new source/test files required')
    need(type(plan['evidence']) is dict and set(plan['evidence'])==EVIDENCE_KEYS,'complete actual preflight evidence required')
    need(type(plan['resource_authorization_pin']) is dict and
         plan['resource_authorization_pin'].get('path')==str(C/'RESOURCE_AUTHORIZATION.json.gz'),
         'separate current preparation resource authorization required')
    need(plan['evidence']['formal_host_pin'].get('path')==str(C/'CURRENT_HOST_CHECK_01.json.gz') and
         plan['evidence']['formal_host_tool_pin'].get('path')==str(C/'CURRENT_HOST_CHECK_01_TOOL_RETURN.json'),
         'new-source current Host evidence required')


def validate_resource_authorization(auth):
    need(type(auth) is dict and set(auth)==RESOURCE_AUTH_KEYS and auth['schema']==RESOURCE_AUTH_SCHEMA and
         auth['scope']==str(C) and exact(auth['approved_caps'],CAPS) and
         exact(auth['unchanged_limits'],LIMITS) and auth['transport_authorized'] is False and
         type(auth['user_statement']) is str and bool(auth['user_statement'].strip()),
         'exact separate preparation resource authorization required')


def validate_preflight(report,*,host_started):
    """Recheck the two independent raw recovery observations without processes."""
    need(type(report) is dict and
         report.get('schema')=='SPOT_PREFIX_COMPOUND_PERMISSION_PREFLIGHT_V1' and
         report.get('status')=='PASS_COMPOUND_SAME_HOST_PERMISSION_PREFLIGHT' and
         retained._finite(host_started) and host_started>0 and
         exact(report.get('shared_host_started_monotonic'),host_started),
         'complete successful same-owner preparation permission proof required')
    need(all(report.get(k) is False for k in ('native_started','transport_started',
         'execution_claim_created','native_role_consumed','retry_performed',
         'historical_refusal_reclassified')) and not report.get('reason') and
         retained._finite(report.get('elapsed_seconds')) and
         0<=report['elapsed_seconds']<20,'permission proof cannot execute or retry transport')
    parent=report['parent_recovery_probe'];watcher=report['watcher_permission_probe']
    parent_result=retained._validate_recovery(parent,'readonly_check')
    watcher_result=retained._validate_watcher_probe(watcher)
    need(exact(parent_result,report['parent_recovery_qualification']) and
         exact(watcher_result,report['watcher_permission_qualification']),
         'raw permission observations and their qualifications differ')
    owner=report.get('owner_pid')
    need(type(owner) is int and owner>1 and
         parent['owner_pid']==watcher['owner_pid']==owner,
         'parent and watcher probes must share the preparation owner')
    need(parent['reason']=='WALL_CAP' and parent['wall_cap_seconds']==.35 and
         parent_result['returncode']==-int(signal.SIGKILL) and
         parent['samples']>0 and parent['elapsed_seconds']>=.35 and
         any(e.get('stage')=='cleanup.native_signal' and e.get('operation') in ('killpg','kill') and
             e.get('result')=='SENT' for e in parent['cleanup']['events']),
         'actual parent signal and raw recovery are mandatory')
    need(parent.get('argv')==[PYTHON,'-B','-s','-S','-c',retained.LIVE_PREFIX+'import time; time.sleep(10)'] and
         parent.get('cwd')==str(C) and
         parent.get('log_path')==str(C/('EXECUTION_PROBE_PARENT_KILL_'+str(owner)+'.log')),
         'fixed Python-only preparation probe and current control path required')
    for observed in (parent,watcher):
        start=observed.get('started_monotonic');elapsed=observed.get('elapsed_seconds')
        host_elapsed=observed.get('host_elapsed_seconds')
        need(all(retained._finite(x) for x in (start,elapsed,host_elapsed)) and
             host_started<=start and 0<=elapsed<=host_elapsed<LIMITS['host_seconds'] and
             start-host_started+elapsed<=host_elapsed+.01,
             'each probe must use the original shared Host clock')
    need(watcher['started_monotonic']>=parent['started_monotonic']+parent['elapsed_seconds'],
         'independent watcher probe must follow parent cleanup')
    return dict(parent=parent_result,watcher=watcher_result,owner_pid=owner,
        shared_host_started_monotonic=host_started,transport_started=False)


def verify_preparation_preflight(plan,check=lambda:None):
    """Authenticate the saved permission proof from the original preparation."""
    preflight=plan['preparation_preflight_pin']
    need(type(preflight) is dict and preflight.get('path')==str(C/'PREPARATION_PREFLIGHT.json.gz'),
         'fixed persistent preparation permission evidence required')
    value=load(preflight,check,cap=2*2**20)
    keys={'status','mode','owner_started','formal_plan_pin','source_pins',
          'permission_probe','transport_started','budget'}
    need(type(value) is dict and set(value)==keys and
         value['status']=='PASS_GATE_PREPARATION_PREFLIGHT' and value['mode']==MODE and
         value['transport_started'] is False and
         exact(value['formal_plan_pin'],plan['formal_plan_pin']) and
         exact(value['source_pins'],plan['source_pins']),
         'same-source active preparation identity and nontransport proof required')
    start=value['owner_started'];budget=value['budget']
    need(type(start) in (int,float) and math.isfinite(start) and start>0 and
         type(budget) is dict and exact(budget.get('shared_owner_started'),start) and
         exact({k:budget.get(k) for k in ('host_seconds','work_seconds','rss_bytes','threads')},
               dict(host_seconds=300,work_seconds=290,rss_bytes=LIMITS['rss_bytes'],threads=1)) and
         type(budget.get('elapsed_seconds')) in (int,float) and math.isfinite(budget['elapsed_seconds']) and
         0<=budget['elapsed_seconds']<290 and type(budget.get('peak_rss_bytes')) is int and
         0<budget['peak_rss_bytes']<LIMITS['rss_bytes'],
         'original preparation shared clock and unchanged time/RSS limits required')
    try:
        validate_preflight(value['permission_probe'],host_started=start)
    except retained.Refusal as error:
        # Keep the FD boundary's refusal type while retaining the original
        # process-validation cause and the unmodified persisted evidence.
        raise shared.Refusal(str(error)) from error
    need(all(p['host_elapsed_seconds']<=budget['elapsed_seconds'] for p in
         (value['permission_probe']['parent_recovery_probe'],value['permission_probe']['watcher_permission_probe'])),
         'preparation budget must include both complete permission probes')
    return value


def validate_authorization(auth,plan_pin):
    need(type(auth) is dict and set(auth)==AUTH_KEYS and auth['schema']==AUTH_SCHEMA and
         auth['scope']==str(C) and exact(auth['plan_pin'],plan_pin) and exact(auth['limits'],LIMITS) and
         exact(auth['caps'],CAPS) and auth['bounded_transport_authorized'] is True and
         auth['long_transport_authorized'] is False and type(auth['user_statement']) is str and
         bool(auth['user_statement'].strip()),'explicit same-PLAN one-shot transport authorization required')


def validate_claim(claim,plan_pin,auth_pin,*,owner_pid,now):
    need(type(claim) is dict and set(claim)==CLAIM_KEYS and claim['schema']==CLAIM_SCHEMA and
         exact(claim['plan_pin'],plan_pin) and exact(claim['authorization_pin'],auth_pin), 'claim plan/authorization differs')
    need(type(claim['owner_pid']) is int and claim['owner_pid']==owner_pid and owner_pid>1,
         'direct owning Host required')
    start,created=claim['owner_started'],claim['created_monotonic']
    need(all(type(x) in (int,float) and math.isfinite(x) for x in (start,created,now)) and
         0<start<=created<=now and now-start<278,'shared original Host clock and full native reserve required')
    need(type(claim['native_attempts_allowed']) is int and claim['native_attempts_allowed']==1 and
         type(claim['retries']) is int and claim['retries']==0,'one attempt without retry required')
    need(type(claim['live_admission_pin']) is dict and
         claim['live_admission_pin'].get('path')==str(C/'EXECUTION_LIVE_ADMISSION.json.gz'),'same-Host live admission path required')
    need(type(claim['control_capacity_pin']) is dict and
         claim['control_capacity_pin'].get('path')==str(C/'EXECUTION_CONTROL_RESERVATION.json.gz'),
         'same-scope preclaim lifecycle reservation required')



def control_tree_bytes(path,check=lambda:None):
    """Measure ordinary flat evidence without forgiving links or hidden growth."""
    shared.directory(path);total=0
    for item in Path(path).iterdir():
        check();info=item.lstat()
        need(item.is_file() and not item.is_symlink() and info.st_nlink==1,
             'ordinary flat control evidence required')
        total+=info.st_size
    check();return total


def output_tree_bytes(path,check=lambda:None):
    """Count staged/output logical bytes while refusing linked evidence."""
    shared.directory(path);total=0
    for item in Path(path).rglob('*'):
        check();info=item.lstat()
        need(not item.is_symlink(),'linked output evidence refused')
        if item.is_dir():continue
        need(item.is_file() and info.st_nlink==1,'ordinary output evidence required')
        total+=info.st_size
    check();return total


def validate_process_evidence_reserve(check=lambda:None):
    current=output_tree_bytes(OUT,check)
    need(type(current) is int and current>=0 and
         current+CONTROL_CAPACITY_CONTRACT['process_evidence_bytes']<LIMITS['output_bytes'],
         'complete raw process evidence requires its original output-envelope reserve')
    return current


def validate_control_reservation(value,plan,plan_pin,check=lambda:None):
    need(type(value) is dict and set(value)==CONTROL_RESERVATION_KEYS and
         value['schema']==CONTROL_RESERVATION_SCHEMA and value['phase']=='before-claim' and
         exact(value['plan_pin'],plan_pin) and exact(value['source_pins'],plan['source_pins']) and
         exact(value['capacity_contract'],CONTROL_CAPACITY_CONTRACT) and
         exact(plan['control_capacity_contract'],CONTROL_CAPACITY_CONTRACT),
         'same-PLAN complete-source preclaim capacity reservation required')
    used,remaining,required=(value[k] for k in ('control_bytes','remaining_bytes','required_remaining_bytes'))
    minimum=CONTROL_CAPACITY_CONTRACT['ancillary_bytes']+FINAL_RECEIPT_RESERVE_BYTES
    need(all(type(x) is int and x>=0 for x in (used,remaining,required)) and
         used+remaining==LIMITS['control_bytes'] and required==minimum and remaining>=required,
         'full ancillary and final receipt capacity must be reserved before claim')
    current=control_tree_bytes(C,check)
    need(type(current) is int and current>=used and LIMITS['control_bytes']-current>=required,
         'actual post-reservation control capacity cannot consume complete closeout slots')
    return current


def verify_stage(plan,check):
    need(len(plan['input_pins'])==len(plan['staged_input_pins'])==10,'ten initialization files required')
    originals={Path(p['path']).name:p for p in plan['input_pins'].values()}
    need(len(originals)==10 and set(originals)==set(plan['staged_input_pins']),'unique initialization basenames required')
    for name,pin in plan['staged_input_pins'].items():
        need(pin['path']==str(CONTEXT/name) and (pin['sha256'],pin['size_bytes'])==
             (originals[name]['sha256'],originals[name]['size_bytes']),'staged initialization differs')
    need(plan['deck_pin']['path']==str(CONTEXT/'axial.deck'),'fixed deck path')
    need({str(p) for p in CONTEXT.iterdir()}=={p['path'] for p in plan['staged_input_pins'].values()}|{plan['deck_pin']['path']},
         'context contains missing or unexpected files')
    for pin in (*plan['input_pins'].values(),*plan['staged_input_pins'].values(),plan['deck_pin']):verify(pin,check)


def validate(plan_pin,claim_pin,check=lambda:None):
    need(plan_pin.get('path')==str(C/'EXECUTION_PLAN.json.gz') and
         claim_pin.get('path')==str(C/'EXECUTION_CLAIM.json'),'fixed PLAN and claim files required')
    plan=load(plan_pin,check,cap=2*2**20);validate_shape(plan)
    claim=load(claim_pin,check,cap=32*2**10)
    auth_pin=claim['authorization_pin']
    need(auth_pin['path']==plan['authorization_path'],'fixed authorization path')
    auth=load(auth_pin,check,cap=32*2**10);validate_authorization(auth,plan_pin)
    validate_claim(claim,plan_pin,auth_pin,owner_pid=os.getppid(),now=time.monotonic())
    admission=load(claim['live_admission_pin'],check,cap=16*2**20)
    need(admission['status']=='PASS_EXECUTION_ADMISSION' and admission['execution_admitted'] is True and
         admission['transport_authorized'] is True and admission['transport_started'] is False and
         admission['owner_started']==claim['owner_started'] and exact(admission['plan_pin'],plan_pin) and
         exact(admission['authorization_pin'],auth_pin) and exact(admission['source_pins'],plan['source_pins']) and
         admission['resources']['schema']=='A1B2A3_GATE_EXECUTION_RESOURCE_AUDIT_V1' and
         admission['resources']['phase']=='staged-inputs' and
         exact(admission['resources']['proposed_caps'],CAPS) and
         type(admission['resources']['root_paths']) is list and
         len(admission['resources']['root_paths'])==len(set(admission['resources']['root_paths']))==215 and
         admission['resources']['policy']['charged_root_count']==215 and
         admission['resources']['policy']['inherited_root_count']==213 and
         admission['resources']['policy']['fresh_cap_bytes']==CAPS['fresh_bytes'] and
         admission['resources']['policy']['source_cap_bytes']==CAPS['source_bytes'] and
         admission['resources']['policy']['execution_added_output_reserve_bytes']==0 and
         admission['resources']['policy']['control_bytes']==LIMITS['control_bytes'] and
         admission['resources']['policy']['final_receipt_reserve_bytes']==FINAL_RECEIPT_RESERVE_BYTES and
         admission['resources']['policy']['backup_reserve_bytes']==CONTROL_CAPACITY_CONTRACT['backup_bytes'] and
         exact(admission['resources']['new_source_pins'],plan['source_pins']) and
         set(admission['resources']['gates'])=={'fresh','source','history','free','output','control'} and
         all(x is True for x in admission['resources']['gates'].values()) and
         not admission['resources']['budget_blocks'],'current same-Host authorized full admission required')
    reservation=load(claim['control_capacity_pin'],check,cap=256*2**10)
    validate_control_reservation(reservation,plan,plan_pin,check)
    validate_process_evidence_reserve(check)
    need(os.getpgrp()==os.getpid()>1 and not os.path.lexists(plan['fd_receipt_path']),'isolated once-only FD launcher required')
    shared.interpreter(plan)
    need(exact(dict(os.environ),environment()) and os.getcwd()==str(CONTEXT),'clean exact environment/context required')
    for path in (C,OUT,CONTEXT):shared.directory(path)
    resource_auth=load(plan['resource_authorization_pin'],check,cap=32*2**10)
    validate_resource_authorization(resource_auth)
    checked=[plan_pin,claim_pin,auth_pin,claim['live_admission_pin'],claim['control_capacity_pin'],plan['resource_authorization_pin']]
    for path,pin in plan['source_pins'].items():
        need(path==pin['path'],'source-map mismatch');verify(pin,check);checked.append(pin)
    for key,role in (('python_pin','python'),('ps_pin','ps')):
        verify(plan[key],check,tool=True);shared.tool_contract(plan[key],role);checked.append(plan[key])
    formal=load(plan['formal_plan_pin'],check,cap=2*2**20)
    need(formal['kind']=='READONLY_HOST' and formal['qualification']['transport_authorized'] is False and
         exact(formal['proposed_caps'],FORMAL_CAPS) and formal['intervention']['mode']==MODE,
         'frozen formal read-only resource scope and compiled mode required')
    ev=formal['evidence'];runtime=ev['runtime_pins']
    inherited=ev['source_pins'];added={str(FOLDER/name) for name in SOURCE_NAMES}
    need(type(inherited) is dict and len(inherited)==253 and len(added)==8 and
         not added.intersection(inherited) and len(plan['source_pins'])==261 and
         set(plan['source_pins'])==set(inherited)|added and
         all(exact(plan['source_pins'][name],value) for name,value in inherited.items()),
         'exact frozen formal 253 plus eight new execution sources required')
    preparation=verify_preparation_preflight(plan,check)
    need(preparation['owner_started']+preparation['budget']['elapsed_seconds']<=claim['owner_started'],
         'completed preparation must precede the separate execution owner')
    checked.append(plan['preparation_preflight_pin'])
    need(exact(plan['runtime_pin'],runtime['Dragon']) and exact(plan['runtime_library_pins'],
         {k:p for k,p in runtime.items() if k.startswith('lib/')}),'same dedicated runtime required')
    need(exact(plan['input_pins'],ev['original_input_pins']) and exact(plan['baseline_log_pin'],ev['baseline_log_pin']) and
         (plan['deck_pin']['sha256'],plan['deck_pin']['size_bytes'])==(ev['deck_pin']['sha256'],ev['deck_pin']['size_bytes']) and
         ev['criteria_sha256']==CRITERIA_SHA and ev['gate_criteria_sha256']==GATE_CRITERIA_SHA and
         exact(plan['parent_log_pin'],ev['active_parent_basis']['log_pin']),
         'same inputs, deck, original baseline, active parent and both scientific policies required')
    for k in EVIDENCE_KEYS:checked.append(plan['evidence'][k]);verify(plan['evidence'][k],check)
    for tool_key,report_key in (('tests_tool_pin','tests_pin'),('live_tool_pin','live_pin'),('formal_host_tool_pin','formal_host_pin')):
        closed_tool(load(plan['evidence'][tool_key],check,cap=2*2**20),plan['evidence'][report_key])
    tests=load(plan['evidence']['tests_pin'],check,cap=2*2**20)
    need(tests['status']=='PASS' and exact(tests['source_pins'],plan['source_pins']) and
         all(type(tests[k]) is int and tests[k]==0 for k in ('failures','errors','skipped')) and
         type(tests['tests']) is int and tests['tests']>0,'same-source complete regression required')
    live=load(plan['evidence']['live_pin'],check,cap=2*2**20)
    need(live['status']=='PASS_LIVE_NONTRANSPORT_PREFLIGHT' and exact(live['source_pins'],plan['source_pins']) and
         live['transport_started'] is False,'same-source nontransport process qualification required')
    host=load(plan['evidence']['formal_host_pin'],check,cap=16*2**20)
    need(host['status']=='PASS_CURRENT_GATE_READONLY_HOST_V1' and exact(host['formal_plan_pin'],plan['formal_plan_pin']) and
         exact(host['source_pins'],plan['source_pins']) and host['mode']==MODE and
         host['read_only_host_admitted'] is True and host['readonly'] is True and
         host['runtime_dependency_files']==2199 and host['original_sources']==253 and host['current_sources']==261 and
         host['formal_original_sources']==253 and
         host['initialization_started'] is False and host['compiler_started'] is False and
         host['transport_started'] is False and
         host['transport_authorized'] is False and host['execution_admitted'] is False,
         'current active-loop 261-source read-only Host receipt required')
    helper=str(Path(shared.identity.__file__).absolute())
    need(helper in plan['source_pins'] and str(Path(shared.__file__).absolute()) in plan['source_pins'] and str(SELF) in plan['source_pins'],
         'complete actual FD helper source closure required')
    verify_stage(plan,check)
    for p in (plan['formal_plan_pin'],plan['baseline_log_pin'],plan['parent_log_pin'],plan['runtime_pin'],*plan['runtime_library_pins'].values()):
        verify(p,check);checked.append(p)
    checked.extend((*plan['input_pins'].values(),*plan['staged_input_pins'].values(),plan['deck_pin']))
    need(Path(plan['runtime_pin']['path']).stat().st_mode&0o111,'runtime executable required')
    return plan,claim,auth_pin,checked


def launch(plan_pin,claim_pin):
    global ATTEMPTED
    need(not ATTEMPTED,'FD attempt already consumed');ATTEMPTED=True
    started=time.monotonic()
    def check():
        need(time.monotonic()-started<20 and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<LIMITS['rss_bytes'],
             'bounded FD validation required')
    plan,claim,auth_pin,checked=validate(plan_pin,claim_pin,check)
    shared.connect_stdin(plan['deck_pin'],check)
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    need(hard==resource.RLIM_INFINITY or hard>=20,'inherited CPU limit too small')
    resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    need(resource.getrlimit(resource.RLIMIT_CPU)==(20,20) and resource.getrlimit(resource.RLIMIT_CORE)==(0,0),'CPU/core limits required')
    receipt=dict(schema='SPOT_GATE_FD_BEFORE_EXEC_V1',mode=MODE,plan_pin=plan_pin,claim_pin=claim_pin,authorization_pin=auth_pin,
        PID=os.getpid(),process_group=os.getpgrp(),owner_pid=claim['owner_pid'],owner_started=claim['owner_started'],
        runtime_pin=plan['runtime_pin'],stdin_pin=plan['deck_pin'],limits=LIMITS,caps=CAPS,
        resource_authorization_pin=plan['resource_authorization_pin'],control_capacity_pin=claim['control_capacity_pin'],
        control_capacity_contract=CONTROL_CAPACITY_CONTRACT,preparation_preflight_pin=plan['preparation_preflight_pin'],
        exact_native_exec_argv=[plan['runtime_pin']['path']],rlimit_cpu=[20,20],rlimit_core=[0,0],
        environment=environment(),same_pid_exec=True,additional_child_spawned=False,retry_performed=False,
        native_exec_success_claimed=False,scientific_acceptance=False)
    # Before adding our small FD receipt, preserve the complete ancillary and
    # final-result slots, not merely free space for this immediate write.
    control_bytes=control_tree_bytes(C,check)
    need(control_bytes+CONTROL_CAPACITY_CONTRACT['ancillary_bytes']+FINAL_RECEIPT_RESERVE_BYTES<=LIMITS['control_bytes'],
         'complete final FD receipt reserve required')
    shared.publish_receipt(plan['fd_receipt_path'],receipt)
    need(control_tree_bytes(C,check)+FINAL_RECEIPT_RESERVE_BYTES<=LIMITS['control_bytes'],
         'complete final result reserve consumed by FD publication')
    for pin in checked:
        shared.identity._no_links(Path(pin['path']))
        need(shared.identity._identity(Path(pin['path']).lstat())==pin['identity'],'pin changed before exec')
    validate_claim(claim,plan_pin,auth_pin,owner_pid=os.getppid(),now=time.monotonic())
    need(exact(dict(os.environ),environment()) and os.getpgrp()==os.getpid(),'last environment/group check')
    validate_process_evidence_reserve(check)
    check();os.execve(plan['runtime_pin']['path'],[plan['runtime_pin']['path']],environment())
    raise shared.Refusal('execve unexpectedly returned')


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--plan-pin',required=True);parser.add_argument('--claim-pin',required=True)
    args=parser.parse_args();need(max(len(args.plan_pin),len(args.claim_pin))<16*2**10,'CLI pin cap')
    launch(decode(args.plan_pin),decode(args.claim_pin));return 0


if __name__=='__main__':raise SystemExit(main())
