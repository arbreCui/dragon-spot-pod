"""Authenticated same-PID first-forward-prefix exec. No action occurs on import.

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
import sys
import time

import a1b2a3_equation_execution_fd as shared

ROOT=shared.ROOT
FOLDER=shared.FOLDER
FORMAL_C=ROOT/'validation/artifacts/a1b2a3-prefix-forward-plan-20261031'
C=ROOT/'validation/artifacts/a1b2a3-prefix-forward-execution-20261031'
OUT=ROOT/'validation/artifacts/a1b2a3-prefix-forward-test-20261031'
CONTEXT=OUT/'context'
SELF=Path(__file__).absolute()
PYTHON=shared.PYTHON
MODE='first-forward-prefix'
FORMAL_SHA='8d1c7f2fa9a9f6ef136c411af8b1d559812431d7512b15e2435c568895f3d23e'
CRITERIA_SHA='4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
LIMITS=dict(native_seconds=20,host_seconds=300,rss_bytes=512*2**20,threads=1,
    attempts=1,retries=0,output_bytes=128*2**20,log_bytes=32*2**20,control_bytes=4*2**20)
CAPS=dict(fresh_bytes=6*2**30,source_bytes=256*2**20)
FORMAL_CAPS=dict(fresh_bytes=6*2**30,source_bytes=248*2**20)
SOURCE_NAMES=tuple(prefix+suffix+'.py' for prefix in ('a1b2a3_prefix_forward_execution','test_a1b2a3_prefix_forward_execution')
    for suffix in ('','_fd','_process','_resources','_analysis'))
SCHEMA='SPOT_PREFIX_FORWARD_EXECUTION_PREPARATION_PLAN_V1'
AUTH_SCHEMA='SPOT_PREFIX_FORWARD_ONCE_EXECUTION_AUTHORIZATION_V1'
CLAIM_SCHEMA='SPOT_PREFIX_FORWARD_EXECUTION_CLAIM_V1'
RESOURCE_AUTH_SCHEMA='SPOT_PREFIX_FORWARD_EXECUTION_RESOURCE_AUTHORIZATION_V1'
RESOURCE_AUTH_KEYS={'schema','scope','approved_caps','unchanged_limits','user_statement','transport_authorized'}
PLAN_KEYS={'schema','mode','resource_authorization_pin','formal_plan_pin','limits','caps','source_pins','python_pin','ps_pin',
    'runtime_pin','runtime_library_pins','input_pins','staged_input_pins','deck_pin',
    'context_path','output_path','control_path','claim_path','fd_receipt_path','run_invocation_path',
    'authorization_path','criteria_sha256','baseline_log_pin','evidence',
    'transport_authorized_by_plan','execution_authorization_separate'}
AUTH_KEYS={'schema','scope','plan_pin','limits','caps','user_statement','bounded_transport_authorized','long_transport_authorized'}
CLAIM_KEYS={'schema','plan_pin','authorization_pin','live_admission_pin','owner_pid','owner_started','created_monotonic','native_attempts_allowed','retries'}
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
    shared.closed_tool(tool,report_pin)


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
    need(plan['criteria_sha256']==CRITERIA_SHA,'frozen first-forward residual contract required')
    need(type(plan['source_pins']) is dict and {str(FOLDER/n) for n in SOURCE_NAMES}<=set(plan['source_pins']),
         'all ten new source/test files required')
    need(type(plan['evidence']) is dict and set(plan['evidence'])==EVIDENCE_KEYS,'complete actual preflight evidence required')
    need(type(plan['resource_authorization_pin']) is dict and
         plan['resource_authorization_pin'].get('path')==str(C/'RESOURCE_AUTHORIZATION.json.gz'),
         'separate current preparation resource authorization required')
    need(plan['evidence']['formal_host_pin'].get('path')==str(C/'CURRENT_HOST_CHECK.json.gz') and
         plan['evidence']['formal_host_tool_pin'].get('path')==str(C/'CURRENT_HOST_CHECK_TOOL_RETURN.json'),
         'new-source current Host evidence required')


def validate_resource_authorization(auth):
    need(type(auth) is dict and set(auth)==RESOURCE_AUTH_KEYS and auth['schema']==RESOURCE_AUTH_SCHEMA and
         auth['scope']==str(C) and exact(auth['approved_caps'],CAPS) and
         exact(auth['unchanged_limits'],LIMITS) and auth['transport_authorized'] is False and
         type(auth['user_statement']) is str and bool(auth['user_statement'].strip()),
         'exact separate preparation resource authorization required')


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
         admission['resources']['schema']=='A1B2A3_PREFIX_FORWARD_EXECUTION_RESOURCE_AUDIT_V1' and
         admission['resources']['phase']=='staged-inputs' and
         exact(admission['resources']['proposed_caps'],CAPS) and
         type(admission['resources']['root_paths']) is list and
         len(admission['resources']['root_paths'])==len(set(admission['resources']['root_paths']))==193 and
         admission['resources']['policy']['charged_root_count']==193 and
         admission['resources']['policy']['inherited_root_count']==192 and
         admission['resources']['policy']['fresh_cap_bytes']==CAPS['fresh_bytes'] and
         admission['resources']['policy']['source_cap_bytes']==CAPS['source_bytes'] and
         admission['resources']['policy']['execution_added_output_reserve_bytes']==0 and
         exact(admission['resources']['new_source_pins'],plan['source_pins']) and
         set(admission['resources']['gates'])=={'fresh','source','history','free','output','control'} and
         all(x is True for x in admission['resources']['gates'].values()) and
         not admission['resources']['budget_blocks'],'current same-Host authorized full admission required')
    need(os.getpgrp()==os.getpid()>1 and not os.path.lexists(plan['fd_receipt_path']),'isolated once-only FD launcher required')
    shared.interpreter(plan)
    need(exact(dict(os.environ),environment()) and os.getcwd()==str(CONTEXT),'clean exact environment/context required')
    for path in (C,OUT,CONTEXT):shared.directory(path)
    resource_auth=load(plan['resource_authorization_pin'],check,cap=32*2**10)
    validate_resource_authorization(resource_auth)
    checked=[plan_pin,claim_pin,auth_pin,claim['live_admission_pin'],plan['resource_authorization_pin']]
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
    need(type(inherited) is dict and len(inherited)==179 and len(added)==10 and
         not added.intersection(inherited) and len(plan['source_pins'])==189 and
         set(plan['source_pins'])==set(inherited)|added and
         all(exact(plan['source_pins'][name],value) for name,value in inherited.items()),
         'exact frozen 179 plus ten new execution sources required')
    need(exact(plan['runtime_pin'],runtime['Dragon']) and exact(plan['runtime_library_pins'],
         {k:p for k,p in runtime.items() if k.startswith('lib/')}),'same dedicated runtime required')
    need(exact(plan['input_pins'],ev['original_input_pins']) and exact(plan['baseline_log_pin'],ev['baseline_log_pin']) and
         (plan['deck_pin']['sha256'],plan['deck_pin']['size_bytes'])==(ev['deck_pin']['sha256'],ev['deck_pin']['size_bytes']) and
         ev['criteria_sha256']==CRITERIA_SHA,'same inputs, deck, baseline and residual policy required')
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
    need(host['status']=='PASS_CURRENT_FORWARD_READONLY_HOST' and exact(host['formal_plan_pin'],plan['formal_plan_pin']) and
         exact(host['source_pins'],plan['source_pins']) and host['mode']==MODE and
         host['read_only_host_admitted'] is True and host['readonly'] is True and
         host['runtime_dependency_files']==2424 and host['original_sources']==179 and host['current_sources']==189 and
         host['initialization_started'] is False and host['compiler_started'] is False and
         host['transport_started'] is False and
         host['transport_authorized'] is False and host['execution_admitted'] is False,
         'current first-forward 189-source read-only Host receipt required')
    helper=str(Path(shared.identity.__file__).absolute())
    need(helper in plan['source_pins'] and str(Path(shared.__file__).absolute()) in plan['source_pins'] and str(SELF) in plan['source_pins'],
         'complete actual FD helper source closure required')
    verify_stage(plan,check)
    for p in (plan['formal_plan_pin'],plan['baseline_log_pin'],plan['runtime_pin'],*plan['runtime_library_pins'].values()):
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
    receipt=dict(schema='SPOT_PREFIX_FORWARD_FD_BEFORE_EXEC_V1',mode=MODE,plan_pin=plan_pin,claim_pin=claim_pin,authorization_pin=auth_pin,
        PID=os.getpid(),process_group=os.getpgrp(),owner_pid=claim['owner_pid'],owner_started=claim['owner_started'],
        runtime_pin=plan['runtime_pin'],stdin_pin=plan['deck_pin'],limits=LIMITS,caps=CAPS,
        resource_authorization_pin=plan['resource_authorization_pin'],
        exact_native_exec_argv=[plan['runtime_pin']['path']],rlimit_cpu=[20,20],rlimit_core=[0,0],
        environment=environment(),same_pid_exec=True,additional_child_spawned=False,retry_performed=False,
        native_exec_success_claimed=False,scientific_acceptance=False)
    # The independent 4 MiB control envelope covers this exclusive receipt.
    control_bytes=0
    for path in C.iterdir():
        need(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1,'ordinary flat control evidence required')
        control_bytes+=path.stat().st_size
    need(control_bytes+64*2**10<LIMITS['control_bytes'],'final FD receipt reserve required')
    shared.publish_receipt(plan['fd_receipt_path'],receipt)
    for pin in checked:
        shared.identity._no_links(Path(pin['path']))
        need(shared.identity._identity(Path(pin['path']).lstat())==pin['identity'],'pin changed before exec')
    validate_claim(claim,plan_pin,auth_pin,owner_pid=os.getppid(),now=time.monotonic())
    need(exact(dict(os.environ),environment()) and os.getpgrp()==os.getpid(),'last environment/group check')
    check();os.execve(plan['runtime_pin']['path'],[plan['runtime_pin']['path']],environment())
    raise shared.Refusal('execve unexpectedly returned')


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--plan-pin',required=True);parser.add_argument('--claim-pin',required=True)
    args=parser.parse_args();need(max(len(args.plan_pin),len(args.claim_pin))<16*2**10,'CLI pin cap')
    launch(decode(args.plan_pin),decode(args.claim_pin));return 0


if __name__=='__main__':raise SystemExit(main())
