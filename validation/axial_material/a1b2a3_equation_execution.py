"""One authorized bounded equation diagnostic; frozen admission stays read-only.

Pure prepare/check commands may install the historical process prohibition.
The execution parent never imports those modules: its checker is a separate
bounded process, and its native launcher is claimed once before Popen.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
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
PYTHON='${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12'
FORMAL_SHA='3935b0512c0556546af806c4b69267205a1b232cec98157a4ec6f131235a4a4f'
LIMITS=dict(native_seconds=20,rss_bytes=512*2**20,host_seconds=300,threads=1,attempts=1,retries=0,output_bytes=128*2**20,log_bytes=32*2**20)
REQUEST='Next, based on the new formal PLAN, complete execution admission and resource checks, reuse the initialization results for one full 370-group diagnostic short test, keeping 20 s, 512 MiB RSS, 300 s Host, single thread and no retries; analyze the 1-278 source-feeding region and the 279-370 cyclic block with the fixed decision criteria, update the conclusions in the same document, and do not start a long transport calculation.'
SCHEMA='A1B2A3_EQUATION_EXECUTION_PLAN_V1'
need=identity.need


def exact(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


def pin(path,check=lambda:None):
    return identity.stable_current_pin(str(path),checkpoint=check,
        allow_tool_hardlink=str(path) in identity.APPROVED_SYSTEM_TOOLS)


def verify(expected,check=lambda:None):
    need(exact(pin(expected['path'],check),expected),'current identity or content changed: '+expected['path'])
    return expected


def unique_pairs(items):
    result={}
    for key,value in items:
        need(key not in result,'duplicate JSON key');result[key]=value
    return result


def load(expected,check=lambda:None):
    verify(expected,check)
    opener=gzip.open if expected['path'].endswith('.gz') else open
    with opener(expected['path'],'rb') as stream:
        raw=stream.read(16*2**20+1)
    need(len(raw)<=16*2**20,'bounded document exceeded')
    value=json.loads(raw,object_pairs_hook=unique_pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
    verify(expected,check)
    return value


def publish(path,value,check=lambda:None):
    path=Path(path)
    need(path.is_absolute() and str(path)==os.path.normpath(str(path)), 'absolute normalized publication path required')
    identity._no_links(path);check()
    raw=json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    need(len(raw)<=16*2**20,'bounded publication exceeded')
    data=gzip.compress(raw,mtime=0) if str(path).endswith('.gz') else raw
    if path.is_relative_to(CONTROL):
        need(tree_bytes(CONTROL)+len(data)<2*2**20,'complete control publication exceeds 2 MiB')
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    if path.is_relative_to(CONTROL):
        need(tree_bytes(CONTROL)<2*2**20,'complete control directory exceeds 2 MiB')
    return pin(path,check)


def env():
    keys=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
    return dict(**{k:'1' for k in keys},PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',
                PATH='/usr/bin:/bin',HOME=str(Path.home()),LANG='C',LC_ALL='C')


class Budget:
    def __init__(self):
        self.started=time.monotonic();self.resource_report=None;self.last_live=None
        self.peak_unlinked=0;self.live_samples=0;self.observed_pids=set()
    def host_only(self):
        need(time.monotonic()-self.started<300,'Host 300 second cap')
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<512*2**20,'Host 512 MiB RSS cap')
    def __call__(self):
        self.host_only()
        if self.resource_report is not None:
            import a1b2a3_equation_execution_resources as accounting
            self.last_live=accounting.light_usage(self.resource_report,output_bytes=tree_bytes(OUT),
                control_bytes=tree_bytes(CONTROL),filesystem_free_bytes=shutil.disk_usage(ROOT).free,
                open_unlinked_bytes=self.peak_unlinked,log_bytes=(OUT/'axial.log').stat().st_size if (OUT/'axial.log').exists() else 0)
            need(all(self.last_live['gates'].values()),'live resource gate refused')
    def observe_processes(self,snapshot):
        import a1b2a3_equation_execution_resources as accounting
        pids=[r['pid'] for r in snapshot['processes'] if r['pid']!=snapshot.get('ps_pid')]
        # The sampler's ps has exited. Only owner and direct living payload /
        # watcher belong here; process module removes that observation helper.
        report=accounting.owned_open_unlinked(pids,self.host_only)
        self.peak_unlinked=max(self.peak_unlinked,report['bytes'])
        self.live_samples+=1;self.observed_pids.update(pids);self()


def tree_bytes(root):
    total=0
    if not root.exists():return 0
    for base,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            item=Path(base)/name;s=item.lstat()
            need(not stat.S_ISLNK(s.st_mode),'linked execution artifact')
            if name in files:
                need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'ordinary execution artifact required')
                total+=s.st_size
    return total


def required_paths(plan):
    need(plan['schema']==SCHEMA and exact(plan['limits'],LIMITS),'execution schema or limits changed')
    need(exact(plan['execution_authorization'],dict(user_statement=REQUEST,constraints=LIMITS,
        bounded_transport_authorized=True,long_transport_authorized=False)),'exact current one-shot authorization required')
    for key,path in dict(context_path=CONTEXT,output_path=OUT,control_path=C,claim_path=C/'EXECUTION_CLAIM.json',
                        fd_receipt_path=C/'FD_BEFORE_EXEC.json').items():
        need(plan[key]==str(path),'fixed execution path changed: '+key)
    need(plan['formal_plan_pin']['path']==str(CONTROL/'PLAN.json.gz') and
         plan['formal_plan_pin']['sha256']==FORMAL_SHA,'frozen formal PLAN required')
    need(plan['python_pin']['path']==PYTHON and plan['ps_pin']['path']=='/bin/ps','fixed tools required')
    names={prefix+suffix+'.py' for prefix in ('a1b2a3_equation_execution','test_a1b2a3_equation_execution')
           for suffix in ('','_fd','_process','_resources','_analysis')}
    need(set(plan['source_pins'])=={str(FOLDER/n) for n in names} and
         {p.name for p in FOLDER.glob('*a1b2a3_equation_execution*.py')}==names,'all execution source and test pins required')
    need(len(plan['input_pins'])==10 and len(plan['staged_input_pins'])==10,'all saved initialization files required')
    for name,p in plan['staged_input_pins'].items():
        need(Path(name).name==name and p['path']==str(CONTEXT/name),'staged file path mismatch')
    need(plan['deck_pin']['path']==str(CONTEXT/'axial.deck'),'fixed corrected deck required')


def verify_sources(plan,check):
    for path,p in plan['source_pins'].items():
        need(path==p['path'],'source key differs');verify(p,check)
    for key in ('formal_plan_pin','baseline_pin','test_evidence','test_tool_pin','baseline_tool_pin','python_pin','ps_pin'):
        verify(plan[key],check)


def closed_tool(tool_pin,report_pin,check):
    calls=load(tool_pin,check)['calls']
    need(type(calls) is list and len(calls)>0,'actual terminal calls required')
    end=calls[-1]
    need(type(end['exit_code']) is int and end['exit_code']==0 and 'session_id' not in end,
         'closed successful terminal return required')
    summary=json.loads(end['output'].strip().splitlines()[-1],object_pairs_hook=unique_pairs,
                       parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
    need(exact(summary['report_pin'],report_pin),'terminal return and saved report differ')


def recheck_formal(plan,check):
    # Pure checker ONLY: this imports a permanent process prohibition.
    import a1b2a3_equation_admission as admission
    formal=load(plan['formal_plan_pin'],check);admission.validate_shape(formal)
    admission.resource_caps(formal['authorization_pin'],check,draft=False)
    value=formal['evidence']
    admission.checks.recheck_required_pins(value['candidate_and_inputs'],check)
    pins=dict(value['admission_source_pins'])
    pins.update(value['current_tests']['tested_source_pins'])
    for p in (value['current_tests']['report_pin'],value['current_tests']['tool_pin'],
              value['environment']['python_pin'],value['criteria_pin'],formal['authorization_pin']): pins[p['path']]=p
    for p in pins.values():verify(p,check)
    need(exact(plan['input_pins'],value['candidate_and_inputs']['input_pins']),'original initialization binding changed')
    runtime=value['candidate_and_inputs']['candidate']['runtime_pins']
    need(exact(plan['runtime_pin'],runtime['Dragon']),'runtime binding changed')
    need(exact(plan['runtime_library_pins'],{k:p for k,p in runtime.items() if k.startswith('lib/')}),'runtime libraries changed')
    deck=value['candidate_and_inputs']['alias_contract']['corrected_deck_ascii'].encode('ascii')
    need(hashlib.sha256(deck).hexdigest()==plan['deck_pin']['sha256'],'alias-corrected deck changed')
    return formal


def verify_stage(plan,check):
    expected={p['path'] for p in plan['staged_input_pins'].values()}|{plan['deck_pin']['path']}
    need(CONTEXT.is_dir() and {str(p) for p in CONTEXT.iterdir()}==expected,'prepared context has missing or unexpected files')
    for p in (*plan['staged_input_pins'].values(),plan['deck_pin']):verify(p,check)
    for name,p in plan['staged_input_pins'].items():
        original=next(x for x in plan['input_pins'].values() if Path(x['path']).name==name)
        need((p['sha256'],p['size_bytes'])==(original['sha256'],original['size_bytes']),'staged initialization bytes differ')


def resource_check(check,phase):
    import a1b2a3_equation_execution_resources as accounting
    live=check.resource_report if isinstance(check,Budget) else None
    if isinstance(check,Budget):check.resource_report=None
    try:report=accounting.collect_evidence(check,phase=phase)
    finally:
        if isinstance(check,Budget):check.resource_report=live
    need(report['implementation_source_inventory_complete'] and not report['budget_blocks'],'full resource budget refused')
    return report


def prepare(check):
    need(not os.path.lexists(OUT) and not (C/'EXECUTION_PLAN.json.gz').exists(),'exclusive new preparation required')
    formal_pin=pin(CONTROL/'PLAN.json.gz',check);formal=load(formal_pin,check)
    tests_pin=pin(C/'EXECUTION_TESTS.json.gz',check);tests=load(tests_pin,check)
    need(tests['status']=='PASS' and type(tests['tests_run']) is int and tests['tests_run']>=90 and
         type(tests['failures']) is int and type(tests['errors']) is int and
         tests['failures']==tests['errors']==0,'complete passing execution tests required')
    sources={str(FOLDER/name):pin(FOLDER/name,check) for name in __import__('a1b2a3_equation_execution_resources').EXPECTED_NAMES}
    need(exact(sources,tests['source_pins']),'tested execution sources changed')
    baseline_pin=pin(CONTROL/'EXECUTION_BASELINE.json.gz',check);baseline=load(baseline_pin,check)
    need(baseline['status']=='PASS_READONLY_HOST_ADMISSION' and exact(baseline['plan_pin'],formal_pin),'current frozen read-only baseline required')
    baseline_tool=pin(C/'BASELINE_TOOL_RETURN.json',check)
    test_tool=pin(C/'EXECUTION_TESTS_TOOL_RETURN.json',check)
    closed_tool(baseline_tool,baseline_pin,check);closed_tool(test_tool,tests_pin,check)
    ev=formal['evidence']['candidate_and_inputs'];runtime=ev['candidate']['runtime_pins']
    plan=dict(schema=SCHEMA,formal_plan_pin=formal_pin,execution_authorization=dict(user_statement=REQUEST,constraints=LIMITS,
        bounded_transport_authorized=True,long_transport_authorized=False),limits=LIMITS,source_pins=sources,
        python_pin=pin(PYTHON,check),ps_pin=pin('/bin/ps',check),runtime_pin=runtime['Dragon'],
        runtime_library_pins={k:p for k,p in runtime.items() if k.startswith('lib/')},input_pins=ev['input_pins'],
        staged_input_pins={},deck_pin=dict(path=str(CONTEXT/'axial.deck'),sha256=hashlib.sha256(ev['alias_contract']['corrected_deck_ascii'].encode('ascii')).hexdigest()),
        context_path=str(CONTEXT),output_path=str(OUT),control_path=str(C),claim_path=str(C/'EXECUTION_CLAIM.json'),
        fd_receipt_path=str(C/'FD_BEFORE_EXEC.json'),test_evidence=tests_pin,baseline_pin=baseline_pin,
        test_tool_pin=test_tool,baseline_tool_pin=baseline_tool)
    recheck_formal(plan,check);before=resource_check(check,'before-output')
    OUT.mkdir(mode=0o700);CONTEXT.mkdir(mode=0o700)
    for original in plan['input_pins'].values():
        verify(original,check);target=CONTEXT/Path(original['path']).name
        with open(original['path'],'rb') as source,os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as dest:
            while data:=source.read(2**20):check();dest.write(data)
        verify(original,check);plan['staged_input_pins'][target.name]=pin(target,check)
    with os.fdopen(os.open(CONTEXT/'axial.deck',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as dest:
        dest.write(ev['alias_contract']['corrected_deck_ascii'].encode('ascii'))
    plan['deck_pin']=pin(CONTEXT/'axial.deck',check)
    required_paths(plan);verify_sources(plan,check);verify_stage(plan,check)
    after=resource_check(check,'output-present')
    plan_pin=publish(C/'EXECUTION_PLAN.json.gz',plan,check)
    return dict(status='PASS_PREPARED_NO_TRANSPORT',plan_pin=plan_pin,before_resources=before,
                resources=after,native_started=False,execution_claim_created=False)


def check_plan(plan_pin,check):
    plan=load(plan_pin,check);required_paths(plan)
    need(plan_pin['path']==str(C/'EXECUTION_PLAN.json.gz'),'fixed execution PLAN path')
    need(not os.path.lexists(plan['claim_path']) and not os.path.lexists(plan['fd_receipt_path']), 'one-shot already claimed')
    verify_sources(plan,check);recheck_formal(plan,check);verify_stage(plan,check)
    need({p.name for p in OUT.iterdir()}=={'context'},'output must contain only prepared inputs before execution')
    report=resource_check(check,'output-present');verify_sources(plan,check);verify_stage(plan,check)
    return dict(status='PASS_EXECUTION_ADMISSION',plan_pin=plan_pin,resources=report,
                execution_admitted=True,one_short_trial_authorized=True,native_started=False)


def claim_once(plan_pin,plan,check):
    return publish(plan['claim_path'],dict(schema='A1B2A3_EQUATION_EXECUTION_CLAIM_V1',plan_pin=plan_pin,
        owner_pid=os.getpid(),created_monotonic=time.monotonic(),native_attempts_allowed=1,retries=0),check)


def verify_fd_receipt(plan,plan_pin,claim_pin,monitor,check):
    need(type(monitor['pid']) is int and monitor['pid']>1 and monitor['native_launcher_attempted'] is True,
         'actual native launcher PID required')
    receipt_pin=pin(plan['fd_receipt_path'],check)
    receipt=load(receipt_pin,check)
    need(receipt['schema']=='A1B2A3_EQUATION_FD_BEFORE_EXEC_V1' and
         exact(receipt['plan_pin'],plan_pin) and exact(receipt['claim_pin'],claim_pin) and
         receipt['PID']==monitor['pid'] and receipt['process_group']==monitor['pid'] and
         exact(receipt['runtime_pin'],plan['runtime_pin']) and exact(receipt['stdin_pin'],plan['deck_pin']) and
         exact(receipt['limits'],LIMITS) and exact(receipt['rlimit_cpu'],[20,20]) and
         exact(receipt['rlimit_core'],[0,0]) and receipt['native_exec_success_claimed'] is False,
         'same PID/PLAN/claim runtime and CPU-limited FD receipt required')
    return receipt_pin


def run(plan_pin,check):
    import a1b2a3_equation_execution_process as process
    need(plan_pin['path']==str(C/'EXECUTION_PLAN.json.gz'),'fixed execution PLAN path')
    plan=load(plan_pin,check);required_paths(plan);verify_sources(plan,check)
    publish(C/'RUN_INVOCATION.json',dict(plan_pin=plan_pin,owner_pid=os.getpid(),request=REQUEST,
        created_monotonic=time.monotonic(),no_retry=True),check)
    report=dict(status='STOPPED_BEFORE_NATIVE_NO_RETRY',plan_pin=plan_pin,claim_created=False,native_attempted=False)
    try:
        # First prove ps/libproc/process-group cleanup in this actual Host.
        report['permission_probe']=process.preflight_probe(plan['python_pin'],plan['ps_pin'],C,check.started,check,env())
        args=[PYTHON,'-B','-s','-S',str(Path(__file__).absolute()),'check','--plan-pin',json.dumps(plan_pin),
              '--report',str(C/'LIVE_ADMISSION.json.gz')]
        monitor=process.monitor_bounded(args,C,None,C/'LIVE_ADMISSION.log',check.started,120,check,env(),
                    python_pin=plan['python_pin'],ps_pin=plan['ps_pin'],role='readonly_check')
        report['admission_monitor']=monitor
        need(monitor['status']=='PASS_EXIT_ZERO' and not monitor['cleanup_errors'],'execution admission checker did not exit zero')
        admission_pin=pin(C/'LIVE_ADMISSION.json.gz',check);admitted=load(admission_pin,check)
        need(admitted['status']=='PASS_EXECUTION_ADMISSION' and exact(admitted['plan_pin'],plan_pin),'closed current execution admission required')
        check.resource_report=admitted['resources'];check();verify_sources(plan,check);verify_stage(plan,check)
        report['live_admission_pin']=admission_pin
        claim_path=Path(plan['claim_path']);need(not claim_path.exists(),'one-shot already consumed')
        # Pure request validation precedes the irreversible once claim.
        args=[PYTHON,'-B','-s','-S',str(FOLDER/'a1b2a3_equation_execution_fd.py'),
              '--plan-pin',json.dumps(plan_pin),'--claim-pin','{}']
        process.validate_request(args,CONTEXT,None,OUT/'axial.log',check.started,20,check,env(),plan['python_pin'],plan['ps_pin'],'native_once')
        claim_pin=claim_once(plan_pin,plan,check);report.update(claim_created=True,claim_pin=claim_pin)
        args[-1]=json.dumps(claim_pin)
        monitor=process.monitor_bounded(args,CONTEXT,None,OUT/'axial.log',check.started,20,check,env(),
                    python_pin=plan['python_pin'],ps_pin=plan['ps_pin'],role='native_once')
        report.update(native_monitor=monitor,native_attempted=monitor['native_launcher_attempted'],
            status='BOUNDED_TRIAL_CLOSED_NO_RETRY' if monitor['group_absent'] and not monitor['cleanup_errors'] and
            monitor['reason'] in ('WALL_CAP','CPU_CAP','EXITED') else 'STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY')
        report['fd_before_exec_pin']=verify_fd_receipt(plan,plan_pin,claim_pin,monitor,check)
        if (OUT/'axial.log').exists():report['log_pin']=pin(OUT/'axial.log',check)
        for p in plan['input_pins'].values():verify(p,check)
        report['original_initialization_unchanged']=True
        report['final_resources']=resource_check(check,'output-present')
    except BaseException as error:
        report['error']=type(error).__name__+': '+str(error)
        if report['claim_created']:report['status']='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY'
        if isinstance(error,process.ProbeRefusal):report['permission_probe']=error.report
    report.update(elapsed_seconds=time.monotonic()-check.started,
        host_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        owned_fd_observation_samples=check.live_samples,observed_owned_pids=sorted(check.observed_pids),
        peak_owned_open_unlinked_bytes=check.peak_unlinked,live_fd_budget_uses_observed_peak=True,last_live_resources=check.last_live,
        transport_retried=False,long_transport_started=False)
    return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=('prepare','check','probe','run'))
    parser.add_argument('--plan-pin');parser.add_argument('--report',required=True);args=parser.parse_args()
    check=Budget()
    def alarm(*unused):raise TimeoutError('Host 300 second deadline')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,300)
    try:
        if args.mode=='prepare':result=prepare(check)
        elif args.mode=='check':result=check_plan(json.loads(args.plan_pin),check)
        elif args.mode=='probe':
            import a1b2a3_equation_execution_process as process
            result=process.preflight_probe(pin(PYTHON,check),pin('/bin/ps',check),C,check.started,check,env())
            result.update(owned_fd_observation_samples=check.live_samples,observed_owned_pids=sorted(check.observed_pids))
        else:result=run(json.loads(args.plan_pin),check)
        result.update(host_elapsed_seconds=time.monotonic()-check.started,
                      host_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        saved=publish(Path(args.report).absolute(),result,check)
        print(json.dumps(dict(status=result['status'],report_pin=saved,elapsed_seconds=result['host_elapsed_seconds'],
            peak_rss_bytes=result['host_peak_rss_bytes']),sort_keys=True),flush=True)
        return 0 if result['status'].startswith(('PASS','BOUNDED_TRIAL_CLOSED')) and not result.get('error') else 1
    except BaseException as error:
        print(json.dumps(dict(status='REFUSED_NO_RETRY',error=repr(error),native_retry=False)),flush=True);return 1
    finally:signal.setitimer(signal.ITIMER_REAL,0)

if __name__=='__main__':raise SystemExit(main())
