"""Fixed-prefix execution preparation and separately authorized one-shot owner.

Prepare/check/probe never invoke Dragon. Run requires a new, same-PLAN user
authorization; the existing resource/read-only authorization is insufficient.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import argparse
import gzip
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import threading
import unittest

import a1b2a3_prefix_execution_fd as fd
import a1b2a3_prefix_execution_resources as accounting
import a1b2a3_prefix_execution_process as process
import a1b2a3_prefix_execution_analysis as analysis

ROOT,FOLDER,C,OUT,CONTEXT=fd.ROOT,fd.FOLDER,fd.C,fd.OUT,fd.CONTEXT
LIMITS,CAPS=fd.LIMITS,fd.CAPS
need,exact,verify,load=fd.need,fd.exact,fd.verify,fd.load
TEST_MODULES=tuple('test_'+n[:-3] for n in fd.SOURCE_NAMES[:5])+(
    'test_a1b2a3_host_process_v2','test_a1b2a3_host_reaping',
    'test_a1b2a3_prefix_plan_resources','test_a1b2a3_prefix_control_criteria',
    'test_a1b2a3_prefix_plan','test_a1b2a3_prefix_control_readback',
    'test_a1b2a3_equation_criteria','test_a1b2a3_prefix_control_preflight')


def pin(path,check=lambda:None):
    return fd.shared.identity.stable_current_pin(str(path),checkpoint=check,
        allow_tool_hardlink=str(path) in fd.shared.identity.APPROVED_SYSTEM_TOOLS)


def tree_bytes(path):
    if not os.path.lexists(path):return 0
    fd.shared.directory(path);total=0
    for p in Path(path).rglob('*'):
        s=p.lstat();need(not stat.S_ISLNK(s.st_mode),'linked execution artifact')
        if stat.S_ISDIR(s.st_mode):continue
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'ordinary execution file required')
        total+=s.st_size
    return total


def publish(name,value,check=lambda:None):
    need(Path(name).name==name and name.endswith(('.json','.json.gz')),'flat control filename required')
    fd.shared.directory(C)
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    need(len(raw)<16*2**20,'bounded control document')
    data=gzip.compress(raw,mtime=0) if name.endswith('.gz') else raw
    need(tree_bytes(C)+len(data)<LIMITS['control_bytes'],'complete control envelope exceeded')
    check()
    with os.fdopen(os.open(C/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    need(tree_bytes(C)<LIMITS['control_bytes'],'published control envelope exceeded')
    return pin(C/name,check)


class Budget:
    def __init__(self,started=STARTED):
        self.started=started;self.resource_report=None;self.last_live=None
        self.peak_unlinked=0;self.live_samples=0;self.observed_pids=set();self.finalizing=False
    def host_only(self):
        need(0<=time.monotonic()-self.started<(299 if self.finalizing else 290),'290 second work / 300 second complete Host bound')
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<LIMITS['rss_bytes'],'512 MiB RSS bound')
        need(threading.active_count()==1,'single Python thread required')
    def __call__(self):
        self.host_only()
        if self.resource_report is not None:
            self.last_live=accounting.light_usage(self.resource_report,output_bytes=tree_bytes(OUT),
                control_bytes=tree_bytes(C),filesystem_free_bytes=shutil.disk_usage(ROOT).free,
                open_unlinked_bytes=self.peak_unlinked,
                log_bytes=(OUT/'axial.log').stat().st_size if (OUT/'axial.log').exists() else 0)
            need(all(self.last_live['gates'].values()),'live resource gate refused')
    def observe_processes(self,snapshot):
        pids=[r['pid'] for r in snapshot['processes'] if r['pid']!=snapshot.get('ps_pid')]
        observed=accounting.owned_open_unlinked(pids,self.host_only)
        self.peak_unlinked=max(self.peak_unlinked,observed['bytes'])
        self.live_samples+=1;self.observed_pids.update(pids);self()
    def facts(self):
        self.host_only()
        return dict(elapsed_seconds=time.monotonic()-self.started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            host_seconds=300,work_seconds=290,rss_bytes=LIMITS['rss_bytes'],threads=1,
            shared_owner_started=self.started,live_samples=self.live_samples,
            peak_open_unlinked_bytes=self.peak_unlinked)


def sources(check):
    basis=accounting.frozen_basis(check)
    result=dict(basis['sources'])
    for p in accounting.required_sources():result[str(p)]=pin(p,check)
    accounting.validate_dynamic_sources(result)
    return result


def full_resources(check,phase):
    previous=check.resource_report;check.resource_report=None
    try:report=accounting.collect_evidence(check,owner_started=check.started,phase=phase)
    finally:check.resource_report=previous
    need(not report['budget_blocks'] and all(report['gates'].values()),'complete resource budget refused')
    return report


def recheck_formal(check):
    import a1b2a3_prefix_plan as formal
    basis=accounting.frozen_basis(check);plan=basis['plan'];formal.validate_shape(plan)
    registry=formal.frozen.Registry(check)
    value,bp=registry.doc(formal.BINDING)
    need(bp['sha256']==formal.BINDING_SHA and exact(bp,plan['evidence']['binding_pin']), 'frozen binding required')
    tool,_=registry.doc(C/'BINDING_CHECK_TOOL_RETURN.json')
    formal.validate_binding_terminal(formal.terminal(tool),bp)
    for path,p in value['live_dependency_pins'].items():
        need(path==p['path'],'dependency pathname differs')
        registry.add(path,expected=p,tool=not Path(path).is_relative_to(ROOT))
    for row in value['complete_build_toolchain']['alias_resolutions']:
        need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'],'toolchain alias changed')
    env=value['environment']
    need(env['python_executable']==str(Path(sys.executable).resolve()) and env['python_version']==sys.version and
         env['uid']==os.getuid() and env['euid']==os.geteuid() and env['uname']==list(os.uname()),'same Host identity required')
    need(all(os.environ.get(k)==v=='1' for k,v in env['threads'].items()),'single-thread environment required')
    formal.inventory_check(value,check);registry.recheck()
    return basis


def evidence(check,current):
    paths=dict(tests_pin='EXECUTION_TESTS_CURRENT.json.gz',tests_tool_pin='EXECUTION_TESTS_CURRENT_TOOL_RETURN.json',
        live_pin='EXECUTION_LIVE_CURRENT.json.gz',live_tool_pin='EXECUTION_LIVE_CURRENT_TOOL_RETURN.json',
        formal_host_pin='HOST_CHECK.json.gz',formal_host_tool_pin='HOST_CHECK_TOOL_RETURN.json')
    pins={k:pin(C/n,check) for k,n in paths.items()}
    for tool,report in (('tests_tool_pin','tests_pin'),('live_tool_pin','live_pin'),('formal_host_tool_pin','formal_host_pin')):
        fd.closed_tool(load(pins[tool],check,cap=2*2**20),pins[report])
    tests=load(pins['tests_pin'],check,cap=2*2**20)
    need(tests['status']=='PASS' and exact(tests['modules'],list(TEST_MODULES)) and
        tests['tests']>0 and all(type(tests[k]) is int and tests[k]==0 for k in ('errors','failures','skipped')) and
        exact(tests['source_pins'],current),'complete current regression required')
    live=load(pins['live_pin'],check,cap=2*2**20)
    need(live['status']=='PASS_LIVE_NONTRANSPORT_PREFLIGHT' and exact(live['source_pins'],current) and
        live['transport_started'] is False,'current Python-only live qualification required')
    return pins


def copy_input(original,destination,check):
    verify(original,check);need(not os.path.lexists(destination),'exclusive staging path required')
    with open(original['path'],'rb') as source,os.fdopen(os.open(destination,
        os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as target:
        while chunk:=source.read(2**20):check();target.write(chunk)
        target.flush();os.fsync(target.fileno())
    result=pin(destination,check);verify(original,check)
    need((result['sha256'],result['size_bytes'])==(original['sha256'],original['size_bytes']),'copy bytes differ')
    return result


def publish_analysis(value,check):
    # Full 370-group arrays belong to the already reserved output envelope.
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    need(len(raw)<32*2**20,'bounded analysis document')
    data=gzip.compress(raw,mtime=0)
    need(tree_bytes(OUT)+len(data)<LIMITS['output_bytes'],'analysis exceeds complete output envelope')
    check()
    path=OUT/'ANALYSIS.json.gz'
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    need(tree_bytes(OUT)<LIMITS['output_bytes'],'published output envelope exceeded')
    return pin(path,check)


def observed_transport(interpreted):
    # BEFORE_EXEC plus an empty/partial-only log does not establish exec success.
    count=interpreted['candidate']['original']['events']
    return True if type(count) is int and count>0 else None


def prepare(check):
    need(not os.path.lexists(OUT) and not os.path.lexists(C/'EXECUTION_PLAN.json.gz'),'exclusive preparation required')
    basis=recheck_formal(check);current=sources(check);ev=evidence(check,current)
    before=full_resources(check,'before-output');check.resource_report=before
    data=basis['plan']['evidence'];runtime=data['runtime_pins']
    OUT.mkdir();CONTEXT.mkdir()
    staged={Path(p['path']).name:copy_input(p,CONTEXT/Path(p['path']).name,check) for p in data['original_input_pins'].values()}
    deck=copy_input(data['deck_pin'],CONTEXT/'axial.deck',check)
    plan=dict(schema=fd.SCHEMA,formal_plan_pin=basis['evidence_pins']['readonly_plan'],limits=LIMITS,caps=CAPS,
        source_pins=current,python_pin=pin(fd.PYTHON,check),ps_pin=pin('/bin/ps',check),
        runtime_pin=runtime['Dragon'],runtime_library_pins={k:p for k,p in runtime.items() if k.startswith('lib/')},
        input_pins=data['original_input_pins'],staged_input_pins=staged,deck_pin=deck,
        context_path=str(CONTEXT),output_path=str(OUT),control_path=str(C),
        claim_path=str(C/'EXECUTION_CLAIM.json'),fd_receipt_path=str(C/'EXECUTION_FD_BEFORE_EXEC.json'),
        run_invocation_path=str(C/'EXECUTION_RUN_INVOCATION.json'),authorization_path=str(C/'EXECUTION_AUTHORIZATION.json.gz'),
        criteria_sha256=fd.CRITERIA_SHA,baseline_log_pin=data['baseline_log_pin'],evidence=ev,
        transport_authorized_by_plan=False,execution_authorization_separate=True)
    fd.validate_shape(plan);fd.verify_stage(plan,check)
    after=full_resources(check,'output-present')
    need(exact(current,after['new_source_pins']),'complete current source closure differs')
    plan_pin=publish('EXECUTION_PLAN.json.gz',plan,check)
    return dict(status='PASS_EXECUTION_PREPARED_AUTHORIZATION_REQUIRED',plan_pin=plan_pin,
        resources=after,source_pins=current,execution_admitted=False,transport_authorized=False,transport_started=False)


def check_plan(plan_pin,check,*,require_authorization=False):
    need(plan_pin['path']==str(C/'EXECUTION_PLAN.json.gz'),'fixed preparation PLAN required')
    plan=load(plan_pin,check,cap=2*2**20);fd.validate_shape(plan)
    need(not os.path.lexists(plan['claim_path']) and not os.path.lexists(plan['fd_receipt_path']),'native claim already consumed')
    basis=recheck_formal(check);current=sources(check)
    need(exact(current,plan['source_pins']) and exact(evidence(check,current),plan['evidence']),'current implementation/evidence differs')
    data=basis['plan']['evidence'];runtime=data['runtime_pins']
    need(exact(plan['runtime_pin'],runtime['Dragon']) and exact(plan['runtime_library_pins'],
        {k:p for k,p in runtime.items() if k.startswith('lib/')}) and exact(plan['input_pins'],data['original_input_pins']) and
        exact(plan['baseline_log_pin'],data['baseline_log_pin']) and
        (plan['deck_pin']['sha256'],plan['deck_pin']['size_bytes'])==(data['deck_pin']['sha256'],data['deck_pin']['size_bytes']),
        'unchanged scientific runtime and inputs required')
    fd.verify_stage(plan,check)
    need({p.name for p in OUT.iterdir()}=={'context'},'output must contain only prepared inputs')
    for key,role in (('python_pin','python'),('ps_pin','ps')):
        verify(plan[key],check,tool=True);fd.shared.tool_contract(plan[key],role)
    auth_pin=None
    if require_authorization:
        auth_pin=pin(plan['authorization_path'],check)
        fd.validate_authorization(load(auth_pin,check,cap=32*2**10),plan_pin)
    report=full_resources(check,'output-present');fd.verify_stage(plan,check)
    need(exact(current,report['new_source_pins']),'resource/source union differs')
    return dict(status='PASS_EXECUTION_ADMISSION' if require_authorization else 'PASS_READONLY_EXECUTION_READINESS',
        plan_pin=plan_pin,resources=report,source_pins=current,authorization_pin=auth_pin,
        owner_started=check.started,execution_admitted=require_authorization,
        transport_authorized=require_authorization,transport_started=False)


def run(plan_pin,check):
    # Missing authorization stops before any probe, declaration or process.
    plan=load(plan_pin,check,cap=2*2**20);fd.validate_shape(plan)
    auth_pin=pin(plan['authorization_path'],check)
    fd.validate_authorization(load(auth_pin,check,cap=32*2**10),plan_pin)
    need(exact(sources(check),plan['source_pins']),'run source closure differs')
    publish('EXECUTION_RUN_INVOCATION.json',dict(plan_pin=plan_pin,authorization_pin=auth_pin,
        owner_pid=os.getpid(),owner_started=check.started,no_retry=True),check)
    result=dict(status='STOPPED_BEFORE_NATIVE_NO_RETRY',plan_pin=plan_pin,authorization_pin=auth_pin,
        claim_created=False,native_attempted=False,transport_started=False,retry_performed=False)
    try:
        check.resource_report=full_resources(check,'output-present')
        result['permission_probe']=process.preflight_probe(plan['python_pin'],plan['ps_pin'],C,check.started,check,fd.environment())
        args=[fd.PYTHON,'-B','-s','-S',str(Path(__file__).absolute()),'check','--authorize',
            '--owner-start',str(check.started),'--report','EXECUTION_LIVE_ADMISSION.json.gz']
        monitor=process.monitor_bounded(args,C,None,C/'EXECUTION_LIVE_ADMISSION.log',check.started,120,check,fd.environment(),
            python_pin=plan['python_pin'],ps_pin=plan['ps_pin'],role='readonly_check')
        result['admission_monitor']=monitor;process.validate_closed_monitor(monitor,'readonly_check')
        admission_pin=pin(C/'EXECUTION_LIVE_ADMISSION.json.gz',check)
        admission=load(admission_pin,check,cap=16*2**20)
        need(admission['status']=='PASS_EXECUTION_ADMISSION' and exact(admission['plan_pin'],plan_pin) and
            exact(admission['authorization_pin'],auth_pin) and admission['owner_started']==check.started,'same-Host live admission required')
        check.resource_report=admission['resources'];check();fd.verify_stage(plan,check)
        need(time.monotonic()-check.started<250,'reserve full FD/native window and bounded analysis/closeout before claim')
        args=[fd.PYTHON,'-B','-s','-S',str(fd.SELF),'--plan-pin',json.dumps(plan_pin),'--claim-pin','{}']
        process.validate_request(args,CONTEXT,None,OUT/'axial.log',check.started,20,check,fd.environment(),plan['python_pin'],plan['ps_pin'],'native_once')
        claim=dict(schema=fd.CLAIM_SCHEMA,plan_pin=plan_pin,authorization_pin=auth_pin,live_admission_pin=admission_pin,
            owner_pid=os.getpid(),owner_started=check.started,created_monotonic=time.monotonic(),native_attempts_allowed=1,retries=0)
        fd.validate_claim(claim,plan_pin,auth_pin,owner_pid=os.getpid(),now=time.monotonic())
        claim_pin=publish('EXECUTION_CLAIM.json',claim,check);result.update(claim_created=True,claim_pin=claim_pin,live_admission_pin=admission_pin)
        args[-1]=json.dumps(claim_pin)
        result.update(native_attempted=True,transport_started=None)
        monitor=process.monitor_bounded(args,CONTEXT,None,OUT/'axial.log',check.started,20,check,fd.environment(),
            python_pin=plan['python_pin'],ps_pin=plan['ps_pin'],role='native_once')
        result.update(native_monitor=monitor,native_attempted=monitor['native_launcher_attempted'],transport_started=None)
        if (OUT/'axial.log').is_file():result['log_pin']=pin(OUT/'axial.log',check)
        result['closure']=process.validate_closed_monitor(monitor,'native_once')
        receipt_pin=pin(plan['fd_receipt_path'],check);receipt=load(receipt_pin,check,cap=64*2**10)
        need(receipt['PID']==monitor['pid'] and receipt['owner_pid']==os.getpid() and
            exact(receipt['claim_pin'],claim_pin) and exact(receipt['plan_pin'],plan_pin) and
            exact(receipt['runtime_pin'],plan['runtime_pin']) and exact(receipt['stdin_pin'],plan['deck_pin']), 'same-PID FD execution receipt required')
        result['fd_before_exec_pin']=receipt_pin
        logfile=pin(OUT/'axial.log',check);result['log_pin']=logfile
        interpreted=analysis.analyze_paths(logfile['path'],plan['baseline_log_pin']['path'],
            candidate_compression='none',candidate_sha256=logfile['sha256'],baseline_compression='none',
            baseline_sha256=plan['baseline_log_pin']['sha256'],expected_contract_sha256=fd.CRITERIA_SHA,check=check)
        result['analysis_pin']=publish_analysis(interpreted,check)
        result['conditional_response']=interpreted['conditional_response']
        result.update(status='BOUNDED_TRIAL_CLOSED_NO_RETRY',transport_started=observed_transport(interpreted))
        for p in plan['input_pins'].values():verify(p,check)
        result['original_initialization_unchanged']=True
    except BaseException as error:
        result['error']=type(error).__name__+': '+str(error)
        if result['claim_created']:result['status']='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY'
        if isinstance(error,process.ProbeRefusal):result['permission_probe']=error.report
        for key,path in (('fd_before_exec_pin',Path(plan['fd_receipt_path'])),('log_pin',OUT/'axial.log')):
            try:
                if path.is_file():result[key]=pin(path,check)
            except BaseException as observation_error:result[key+'_observation_error']=repr(observation_error)
    try:
        for p in plan['input_pins'].values():verify(p,check)
        result['original_initialization_unchanged']=True
        result['final_resources']=full_resources(check,'output-present')
    except BaseException as error:
        result['final_resource_error']=repr(error);result['status']='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY'
    check.finalizing=True
    return result


def ban_process(event,args):
    if event.startswith(('subprocess.','os.exec','os.spawn','os.posix_spawn','os.fork')) or event in ('os.system','os.kill','os.killpg'):
        raise RuntimeError('pure preparation/test checker cannot start processes')


def tests(check):
    current=sources(check);suite=unittest.TestSuite()
    for name in TEST_MODULES:suite.addTests(unittest.defaultTestLoader.loadTestsFromName(name))
    sys.addaudithook(ban_process)
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=1).run(suite);check()
    need(exact(current,sources(check)),'sources changed during regression')
    return dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',modules=list(TEST_MODULES),
        tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),
        detail=stream.getvalue(),source_pins=current,transport_started=False)


def probe(check):
    current=sources(check);check.resource_report=full_resources(check,'before-output')
    result=process.run_live(pin(fd.PYTHON,check),pin('/bin/ps',check),C,check.started,check,fd.environment())
    return dict(status='PASS_LIVE_NONTRANSPORT_PREFLIGHT' if result['status']=='PASS_FIXED_PYTHON_PROCESS_PROBES_NO_TRANSPORT' else 'STOPPED_PYTHON_PROBES',
        source_pins=current,probes=result,transport_started=False,resources=check.resource_report)


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('mode',choices=('tests','resources','probe','prepare','check','run'))
    parser.add_argument('--report',required=True);parser.add_argument('--owner-start',type=float)
    parser.add_argument('--authorize',action='store_true');args=parser.parse_args()
    need(args.mode=='check' or not args.authorize,'authorization option is only for same-Host checker')
    need(args.owner_start is None or (args.mode=='check' and 0<args.owner_start<=STARTED),
         'only the internal checker may inherit an earlier owner clock')
    check=Budget(STARTED if args.owner_start is None else args.owner_start)
    def alarm(*unused):raise TimeoutError('300 second complete Host deadline')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.001,300-(time.monotonic()-check.started)))
    try:
        if args.mode in ('resources','prepare','check'):sys.addaudithook(ban_process)
        if args.mode=='tests':result=tests(check)
        elif args.mode=='resources':result=dict(status='PASS_COMPLETE_RESOURCE_PREFLIGHT',resources=full_resources(check,'output-present' if OUT.exists() else 'before-output'),transport_started=False)
        elif args.mode=='probe':result=probe(check)
        elif args.mode=='prepare':result=prepare(check)
        elif args.mode=='check':result=check_plan(pin(C/'EXECUTION_PLAN.json.gz',check),check,require_authorization=args.authorize)
        else:result=run(pin(C/'EXECUTION_PLAN.json.gz',check),check)
        result['budget']=check.facts();saved=publish(args.report,result,check)
        print(json.dumps(dict(status=result['status'],report_pin=saved,budget=check.facts(),tests=result.get('tests'))),flush=True)
        return 0 if result['status'].startswith(('PASS','BOUNDED_TRIAL_CLOSED')) else 1
    except BaseException as error:
        print(json.dumps(dict(status='REFUSED_NO_RETRY',error=repr(error),transport_retry=False)),flush=True);return 1
    finally:signal.setitimer(signal.ITIMER_REAL,0)


if __name__=='__main__':raise SystemExit(main())
