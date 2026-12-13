#!/usr/bin/env python3
"""One authenticated same-PID exec; stdlib plus the pinned identity helper only."""
from __future__ import annotations
import argparse
import fcntl
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import pwd
import resource
import stat
import sys
import time

import a1b2a3_identity_recertification as identity

ROOT=Path('${SPOT_ROOT}')
FOLDER=ROOT/'validation/axial_material'
CONTROL=ROOT/'validation/artifacts/a1b2a3-equation-admission-20261028'
C=CONTROL/'execution'
OUT=ROOT/'validation/artifacts/a1b2a3-equation-test-20261027'
CONTEXT=OUT/'context'
SELF=Path(__file__).absolute()
PYTHON='${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12'
FORMAL_SHA='3935b0512c0556546af806c4b69267205a1b232cec98157a4ec6f131235a4a4f'
REQUEST='Next, based on the new formal PLAN, complete execution admission and resource checks, reuse the initialization results for one full 370-group diagnostic short test, keeping 20 s, 512 MiB RSS, 300 s Host, single thread and no retries; analyze the 1-278 source-feeding region and the 279-370 cyclic block with the fixed decision criteria, update the conclusions in the same document, and do not start a long transport calculation.'
LIMITS=dict(native_seconds=20,rss_bytes=512*2**20,host_seconds=300,threads=1,attempts=1,retries=0,
            output_bytes=128*2**20,log_bytes=32*2**20)
SOURCE_NAMES=tuple(prefix+suffix+'.py' for prefix in
    ('a1b2a3_equation_execution','test_a1b2a3_equation_execution')
    for suffix in ('','_fd','_process','_resources','_analysis'))
PLAN_KEYS={'schema','formal_plan_pin','execution_authorization','limits','source_pins','python_pin','ps_pin',
    'runtime_pin','runtime_library_pins','input_pins','staged_input_pins','deck_pin','context_path',
    'output_path','control_path','claim_path','fd_receipt_path','test_evidence','baseline_pin',
    'test_tool_pin','baseline_tool_pin'}
CLAIM_KEYS={'schema','plan_pin','owner_pid','created_monotonic','native_attempts_allowed','retries'}
ATTEMPTED=False
need=identity.need
Refusal=identity.Refusal


def exact(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


def environment():
    keys=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
    return dict(**{key:'1' for key in keys},PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
        PATH='/usr/bin:/bin',HOME=pwd.getpwuid(os.getuid()).pw_dir,LANG='C',LC_ALL='C')


def verify(pin,check=lambda:None,*,tool=False):
    identity._pin(pin,allow_tool_hardlink=tool and pin.get('path') in identity.APPROVED_SYSTEM_TOOLS)
    current=identity.stable_current_pin(pin['path'],checkpoint=check,
        allow_tool_hardlink=tool and pin['path'] in identity.APPROVED_SYSTEM_TOOLS)
    need(exact(current,pin),'full current pin changed: '+pin['path'])
    return current


def pairs(items):
    value={}
    for key,item in items:
        need(key not in value,'duplicate JSON key');value[key]=item
    return value


def decode(raw):
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda value:(_ for _ in ()).throw(Refusal('nonfinite JSON value')))


def load(pin,check=lambda:None,*,cap=128*2**10):
    need(type(pin) is dict and type(pin.get('size_bytes')) is int and pin['size_bytes']<=cap,'bounded document pin required')
    verify(pin,check)
    fd=os.open(pin['path'],os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as source:
        need(identity._identity(os.fstat(source.fileno()))==pin['identity'],'document open race')
        if pin['path'].endswith('.gz'):
            with gzip.GzipFile(fileobj=source,mode='rb') as stream:raw=stream.read(cap+1)
        else:raw=source.read(cap+1)
        need(len(raw)<=cap,'decoded document byte cap')
        need(identity._identity(os.fstat(source.fileno()))==pin['identity'],'document changed during read')
    verify(pin,check)
    return decode(raw)


def directory(path):
    path=identity._path(str(path));identity._no_links(path)
    info=path.lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid==os.getuid(),'owned ordinary directory required')
    return path


def interpreter(plan):
    need(str(Path(sys.executable).resolve())==plan['python_pin']['path'],'running Python differs')
    need(sys.flags.no_site and sys.flags.no_user_site and sys.flags.dont_write_bytecode,
         'Python must use -B -s -S')


def tool_contract(pin,role):
    info=Path(pin['path']).lstat()
    need(info.st_mode&0o111 and not info.st_mode&0o022,'executable tool permissions')
    if role=='python':
        need(pin['path']==PYTHON and info.st_uid in (0,os.getuid()) and info.st_nlink in (1,2),'fixed Python contract')
    else:
        need(role=='ps' and pin['path']=='/bin/ps' and info.st_uid==0 and info.st_nlink==1,'fixed ps contract')


def closed_tool(tool,report_pin):
    calls=tool.get('calls')
    need(type(calls) is list and bool(calls) and type(calls[-1]) is dict,'actual terminal calls required')
    last=calls[-1]
    need(type(last.get('exit_code')) is int and last['exit_code']==0 and 'session_id' not in last,
         'closed successful terminal return required')
    need(type(last.get('output')) is str and bool(last['output'].strip()),'terminal final JSON required')
    final=decode(last['output'].strip().splitlines()[-1])
    need(exact(final['report_pin'],report_pin),'terminal report pin differs')


def validate(plan_pin,claim_pin,check=lambda:None):
    need(type(plan_pin) is dict and type(claim_pin) is dict,'full PLAN and claim pins required')
    need(plan_pin.get('path')==str(C/'EXECUTION_PLAN.json.gz'),'fixed execution PLAN path')
    need(claim_pin.get('path')==str(C/'EXECUTION_CLAIM.json'),'fixed execution claim path')
    plan=load(plan_pin,check);claim=load(claim_pin,check,cap=16*2**10)
    need(type(plan) is dict and set(plan)==PLAN_KEYS and plan['schema']=='A1B2A3_EQUATION_EXECUTION_PLAN_V1','execution PLAN schema')
    need(exact(plan['limits'],LIMITS),'exact resource limits required')
    need(exact(plan['execution_authorization'],dict(user_statement=REQUEST,constraints=LIMITS,
        bounded_transport_authorized=True,long_transport_authorized=False)),'exact one-shot authorization required')
    expected=dict(context_path=CONTEXT,output_path=OUT,control_path=C,
                  claim_path=C/'EXECUTION_CLAIM.json',fd_receipt_path=C/'FD_BEFORE_EXEC.json')
    need(all(plan[key]==str(path) for key,path in expected.items()),'fixed execution paths')
    need(plan['formal_plan_pin']['path']==str(CONTROL/'PLAN.json.gz') and
         plan['formal_plan_pin']['sha256']==FORMAL_SHA,'fixed formal PLAN binding')
    need(plan['test_evidence']['path']==str(C/'EXECUTION_TESTS.json.gz') and
         plan['baseline_pin']['path']==str(CONTROL/'EXECUTION_BASELINE.json.gz'),'fixed test and baseline paths')
    need(plan['test_tool_pin']['path']==str(C/'EXECUTION_TESTS_TOOL_RETURN.json') and
         plan['baseline_tool_pin']['path']==str(C/'BASELINE_TOOL_RETURN.json'),'fixed terminal evidence paths')
    sources=plan['source_pins'];wanted={str(FOLDER/name) for name in SOURCE_NAMES}
    need(type(sources) is dict and set(sources)==wanted and str(SELF) in sources,'exact ten source pins including self')
    checked=[plan_pin,claim_pin]
    for path,pin in sources.items():
        need(path==pin['path'],'source map pathname mismatch');verify(pin,check);checked.append(pin)
    for key,role in (('python_pin','python'),('ps_pin','ps')):
        verify(plan[key],check,tool=True);tool_contract(plan[key],role);checked.append(plan[key])
    interpreter(plan)
    need(exact(dict(os.environ),environment()),'clean exact single-thread environment required')
    for path in (CONTROL,C,OUT,CONTEXT):directory(path)
    need(os.getcwd()==str(CONTEXT),'working directory differs from context')
    need(type(claim) is dict and set(claim)==CLAIM_KEYS and claim['schema']=='A1B2A3_EQUATION_EXECUTION_CLAIM_V1',
         'execution claim schema')
    need(exact(claim['plan_pin'],plan_pin) and type(claim['native_attempts_allowed']) is int and
         claim['native_attempts_allowed']==1 and type(claim['retries']) is int and claim['retries']==0,'claim plan or retry contract')
    owner=claim['owner_pid'];created=claim['created_monotonic'];now=time.monotonic()
    need(type(owner) is int and owner>1 and owner==os.getppid() and owner!=os.getpid(),'direct owning Host differs')
    need(type(created) in (int,float) and math.isfinite(created) and 0<created<=now and now-created<300,'claim monotonic age')
    need(os.getpid()>1 and os.getpgrp()==os.getpid(),'isolated workload PGID must equal PID')
    need(not os.path.lexists(plan['fd_receipt_path']),'FD receipt already exists; no retry')
    formal=load(plan['formal_plan_pin'],check,cap=16*2**20)
    tests=load(plan['test_evidence'],check,cap=2*2**20)
    baseline=load(plan['baseline_pin'],check,cap=16*2**20)
    for tool_key,report_key in (('test_tool_pin','test_evidence'),('baseline_tool_pin','baseline_pin')):
        closed_tool(load(plan[tool_key],check,cap=2*2**20),plan[report_key])
    checked.extend(plan[key] for key in ('formal_plan_pin','test_evidence','baseline_pin','test_tool_pin','baseline_tool_pin'))
    need(tests['status']=='PASS' and type(tests['tests_run']) is int and tests['tests_run']>=90 and
         tests['failures']==tests['errors']==0 and exact(tests['source_pins'],sources),'complete tests of exact sources required')
    need(baseline['status']=='PASS_READONLY_HOST_ADMISSION' and exact(baseline['plan_pin'],plan['formal_plan_pin']),
         'current read-only Host baseline required')
    ev=formal['evidence'];candidate=ev['candidate_and_inputs'];runtime=candidate['candidate']['runtime_pins']
    helper=ev['admission_source_pins'][str(FOLDER/'a1b2a3_identity_recertification.py')]
    need(helper['path']==str(Path(identity.__file__).absolute()),'loaded identity helper path')
    verify(helper,check);checked.append(helper)
    need(exact(plan['runtime_pin'],runtime['Dragon']) and exact(plan['runtime_library_pins'],
         {key:pin for key,pin in runtime.items() if key.startswith('lib/')}),'frozen runtime binding differs')
    need(exact(plan['input_pins'],candidate['input_pins']),'frozen original inputs differ')
    deck=candidate['alias_contract']['corrected_deck_ascii'].encode('ascii')
    need(plan['deck_pin']['path']==str(CONTEXT/'axial.deck') and
         plan['deck_pin']['size_bytes']==len(deck) and plan['deck_pin']['sha256']==hashlib.sha256(deck).hexdigest(),
         'alias-corrected deck differs')
    originals=plan['input_pins'];staged=plan['staged_input_pins']
    need(type(originals) is dict and len(originals)==10 and type(staged) is dict and len(staged)==10,'ten original and staged inputs required')
    by_name={Path(pin['path']).name:pin for pin in originals.values()}
    need(len(by_name)==10 and set(staged)==set(by_name),'unique complete original basenames required')
    for name,pin in staged.items():
        need(pin['path']==str(CONTEXT/name) and (pin['sha256'],pin['size_bytes'])==
             (by_name[name]['sha256'],by_name[name]['size_bytes']),'staged input path or content differs')
    need({str(path) for path in CONTEXT.iterdir()}=={pin['path'] for pin in staged.values()}|{plan['deck_pin']['path']},
         'unexpected or missing context files')
    for pin in (*originals.values(),*staged.values(),plan['deck_pin'],plan['runtime_pin'],*plan['runtime_library_pins'].values()):
        verify(pin,check);checked.append(pin)
    need(Path(plan['runtime_pin']['path']).stat().st_mode&0o111,'runtime must be executable')
    check()
    return plan,claim,checked


def connect_stdin(pin,check=lambda:None):
    verify(pin,check)
    fd=os.open(pin['path'],os.O_RDONLY|os.O_NOFOLLOW)
    try:
        need(identity._identity(os.fstat(fd))==pin['identity'],'deck open race')
        need(fcntl.fcntl(fd,fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY,'deck FD must be readonly')
        need(os.lseek(fd,0,os.SEEK_CUR)==0,'deck offset must begin at zero')
        os.dup2(fd,0,inheritable=True)
        need(identity._identity(os.fstat(0))==pin['identity'] and
             fcntl.fcntl(0,fcntl.F_GETFL)&os.O_ACCMODE==os.O_RDONLY,'stdin deck identity or access differs')
    finally:
        if fd!=0:os.close(fd)


def publish_receipt(path,value):
    raw=json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    need(len(raw)<=64*2**10,'FD receipt byte cap')
    identity._no_links(Path(path))
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        need(stream.write(raw)==len(raw),'short FD receipt write');stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def launch(plan_pin,claim_pin):
    global ATTEMPTED
    need(not ATTEMPTED,'FD attempt already consumed');ATTEMPTED=True
    budget=identity.Budget();check=budget.checkpoint
    plan,claim,checked=validate(plan_pin,claim_pin,check)
    connect_stdin(plan['deck_pin'],check)
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    need(hard==resource.RLIM_INFINITY or hard>=20,'inherited CPU hard limit too small')
    resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    need(resource.getrlimit(resource.RLIMIT_CPU)==(20,20) and resource.getrlimit(resource.RLIMIT_CORE)==(0,0),
         'CPU/core limits were not installed')
    receipt=dict(schema='A1B2A3_EQUATION_FD_BEFORE_EXEC_V1',plan_pin=plan_pin,claim_pin=claim_pin,
        PID=os.getpid(),process_group=os.getpgrp(),owner_pid=claim['owner_pid'],
        runtime_pin=plan['runtime_pin'],stdin_pin=plan['deck_pin'],exact_native_exec_argv=[plan['runtime_pin']['path']],
        limits=LIMITS,rlimit_cpu=[20,20],rlimit_core=[0,0],environment=environment(),
        verified_sources=10,verified_original_inputs=10,verified_staged_inputs=10,
        same_pid_exec=True,additional_child_spawned=False,retry_performed=False,
        native_exec_success_claimed=False,scientific_acceptance=False)
    publish_receipt(plan['fd_receipt_path'],receipt)
    for pin in checked:
        identity._no_links(Path(pin['path']))
        need(identity._identity(Path(pin['path']).lstat())==pin['identity'],'pin changed before exec')
    need(os.getppid()==claim['owner_pid'] and os.getpgrp()==os.getpid(),'owner or group changed before exec')
    need(exact(dict(os.environ),environment()),'environment changed before exec');check()
    os.execve(plan['runtime_pin']['path'],[plan['runtime_pin']['path']],environment())
    raise Refusal('execve unexpectedly returned')


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--plan-pin',required=True);parser.add_argument('--claim-pin',required=True)
    args=parser.parse_args()
    need(len(args.plan_pin)<=16*2**10 and len(args.claim_pin)<=16*2**10,'CLI pin byte cap')
    launch(decode(args.plan_pin),decode(args.claim_pin))
    return 0


if __name__=='__main__':raise SystemExit(main())
