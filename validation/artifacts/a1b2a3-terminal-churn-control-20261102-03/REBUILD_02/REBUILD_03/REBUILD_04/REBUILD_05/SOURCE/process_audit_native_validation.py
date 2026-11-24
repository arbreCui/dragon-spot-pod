"""Fixed Python exit-boundary qualification, never a compiler/build permission."""
from __future__ import annotations
import time
STARTED = time.monotonic()
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys

R = Path(__file__).resolve().parent
C = R.parent
HISTORY_SOURCE_PATHS = frozenset(str(C/name) for name in (
    'HISTORY_BRIDGE/historical_evidence_bridge.py',
    'HISTORY_BRIDGE/test_historical_evidence_bridge.py',
    'HISTORICAL_205_FORENSIC_READER_001.py'))
ROOT = C.parents[6]
OLD_C = ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02'
D = OLD_C/'EXIT_DIAGNOSTIC'
CHURN = ROOT/'validation/artifacts/a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/SOURCE/PENDING_CANDIDATE'
AUDIT_CANDIDATE = C.parent/'SOURCE/AUDIT_CANDIDATE'
PARENT_PREPARATION = C.parent/'PREPARATION_BUILD.json.gz'
FROZEN = ROOT/'validation/artifacts/a1b2a3-terminal-build-20261102-01/LIBPROC_CANDIDATE'
sys.path[:0] = [str(D), str(FROZEN), str(FROZEN.parent), str(ROOT/'runtime/a1b2a3'),
                str(ROOT/'validation/axial_material')]
import EXIT_DIAGNOSTIC_RUNNER as diagnostic
# The historical driver prepends its own frozen directories. Restore this scope.
sys.path[:0] = [str(R),str(CHURN)]
import process_pending_observer as observer
import process_pending_evidence as evidence
import a1b2a3_terminal_audit_resources as resources
sys.path.insert(0, str(R))

shared = diagnostic.shared
need, exact, Refusal = shared.need, shared.exact, shared.Refusal
MIB = 2**20
PLAN = R/'EXIT_NATIVE_PLAN.json.gz'
CLAIM = R/'EXIT_NATIVE_CLAIM.json.gz'
RESULT = R/'EXIT_NATIVE_RESULT.json.gz'
SCHEMA = 'SPOT_AUDIT_BOUNDARY_NATIVE_QUALIFICATION_V1'
PLAN_SCHEMA = 'SPOT_AUDIT_BOUNDARY_NATIVE_PLAN_V1'
STATUS = 'PASS_AUDIT_BOUNDARY_NATIVE_QUALIFICATION_NO_BUILD'
SOURCE_COUNT = 405
CASES = ('rapid-normal-exit', 'indirect-held-zombie', 'direct-raw-reap', 'controlled-birth-chain', 'controlled-frontier-chain', 'post-yield-indirect-exit')
LIMITS = dict(host_seconds=300, work_seconds=290, rss_bytes=512*MIB, threads=1,
              child_seconds=20, output_bytes=64*1024, evidence_bytes=128*1024)
MAX_DECODED_REPORT_BYTES = 2*MIB
MAX_COMMAND_OBSERVATION_BYTES = 192*1024
CAPS = dict(fresh_bytes=77*2**27, source_bytes=688*MIB)
FALSE_FIELDS = ('full_build_started','compiler_started','transport_started',
                'initialization_started','execution_admitted')
VALUE_FIELDS = diagnostic.VALUE_FIELDS
canonical, sha = diagnostic.canonical, diagnostic.sha

CHILD = '''import json,os,signal,sys,time
case,ready,exit_now,done,held=sys.argv[1:]
signal.alarm(17)
def barrier(path):
    while not os.path.exists(path):time.sleep(.002)
target=os.getpid();targets=[]
if case in ('indirect-held-zombie','post-yield-indirect-exit'):
    read_fd,write_fd=os.pipe()
    target=os.fork()
    if target==0:
        os.close(read_fd)
        barrier(exit_now);os._exit(0)
    os.close(write_fd)
elif case=='rapid-normal-exit':
    for index in range(2):
        pid=os.fork()
        if pid==0:
            barrier(exit_now+'.'+str(index));os._exit(0)
        targets.append(pid)
elif case not in ('direct-raw-reap','controlled-birth-chain','controlled-frontier-chain'):raise SystemExit(91)
value=dict(schema='SPOT_EXIT_NATIVE_READY_V1',case=case,parent_pid=os.getpid(),target_pid=target,
    target_pids=targets,pgid=os.getpgrp())
with open(ready+'.part','x') as f:
    f.write(json.dumps(value,sort_keys=True)+'\\n');f.flush();os.fsync(f.fileno())
if os.path.exists(ready):raise SystemExit(92)
os.rename(ready+'.part',ready)
if case in ('controlled-birth-chain','controlled-frontier-chain'):
    def record(path,value):
        with open(path+'.part','x') as f:
            f.write(json.dumps(value,sort_keys=True)+'\\n');f.flush();os.fsync(f.fileno())
        if os.path.exists(path):raise SystemExit(98)
        os.rename(path+'.part',path)
    barrier(exit_now)
    born=os.fork()
    if born==0:
        record(ready+'.born.0',dict(pid=os.getpid(),ppid=os.getppid(),pgid=os.getpgrp(),index=0))
        if case=='controlled-frontier-chain':barrier(exit_now+'.frontier')
        grand=os.fork()
        if grand==0:
            record(ready+'.born.1',dict(pid=os.getpid(),ppid=os.getppid(),pgid=os.getpgrp(),index=1))
            barrier(done);os._exit(0)
        barrier(done);got,status=os.waitpid(grand,0)
        receipt=dict(pid=grand,wait_pid=got,raw_status=status,returncode=os.waitstatus_to_exitcode(status),owner_pid=os.getpid())
        record(exit_now+'.reaped.1',receipt)
        os._exit(0 if got==grand and status==0 else 99)
    barrier(done);got,status=os.waitpid(born,0)
    receipt=dict(pid=born,wait_pid=got,raw_status=status,returncode=os.waitstatus_to_exitcode(status),owner_pid=os.getpid())
    record(exit_now+'.reaped.0',receipt)
    with open(exit_now+'.reaped.1') as f:grand_receipt=json.load(f)
    print(json.dumps(dict(schema='SPOT_EXIT_NATIVE_HELPER_REAP_V1',case=case,parent_pid=os.getpid(),reaps=[receipt,grand_receipt]),sort_keys=True),flush=True)
    raise SystemExit(0 if got==born and status==0 else 100)
if case=='direct-raw-reap':
    barrier(exit_now);os._exit(0)
if case=='rapid-normal-exit':
    reaps=[]
    for index,pid in enumerate(targets):
        got,status=os.waitpid(pid,0)
        receipt=dict(pid=pid,wait_pid=got,raw_status=status,returncode=os.waitstatus_to_exitcode(status))
        reaps.append(receipt)
        if got!=pid or status!=0:raise SystemExit(93)
        name=exit_now+'.reaped.'+str(index)
        with open(name+'.part','x') as f:
            f.write(json.dumps(receipt,sort_keys=True)+'\\n');f.flush();os.fsync(f.fileno())
        if os.path.exists(name):raise SystemExit(97)
        os.rename(name+'.part',name)
    print(json.dumps(dict(schema='SPOT_EXIT_NATIVE_HELPER_REAP_V1',case=case,parent_pid=os.getpid(),reaps=reaps),sort_keys=True),flush=True)
    barrier(done)
    raise SystemExit(0)
data=os.read(read_fd,1)
os.close(read_fd)
if data!=b'':raise SystemExit(95)
with open(held+'.part','x') as f:
    f.write(json.dumps(dict(schema='SPOT_EXIT_NATIVE_HELD_V1',parent_pid=os.getpid(),target_pid=target,pipe_eof=True,waitpid_called=False),sort_keys=True)+'\\n');f.flush();os.fsync(f.fileno())
if os.path.exists(held):raise SystemExit(96)
os.rename(held+'.part',held)
barrier(exit_now+'.reap' if case=='post-yield-indirect-exit' else done)
pid,status=os.waitpid(target,0)
if case=='post-yield-indirect-exit':
    name=exit_now+'.reaped.0'
    with open(name+'.part','x') as f:
        f.write(json.dumps(dict(pid=target,wait_pid=pid,raw_status=status,returncode=os.waitstatus_to_exitcode(status)),sort_keys=True)+'\\n');f.flush();os.fsync(f.fileno())
    if os.path.exists(name):raise SystemExit(101)
    os.rename(name+'.part',name)
    barrier(done)
print(json.dumps(dict(schema='SPOT_EXIT_NATIVE_HELPER_REAP_V1',case=case,parent_pid=os.getpid(),reaps=[dict(pid=target,wait_pid=pid,raw_status=status,returncode=os.waitstatus_to_exitcode(status))]),sort_keys=True),flush=True)
raise SystemExit(0 if pid==target and status==0 else 94)
'''


def paths(case):
    need(case in CASES, 'fixed native exit case')
    value={key:R/('EXIT_NATIVE_'+case+'.'+key) for key in ('ready','exit','done','held','log')}
    if case=='rapid-normal-exit':
        for index in range(2):
            value['release'+str(index)]=Path(str(value['exit'])+'.'+str(index))
            value['reaped'+str(index)]=Path(str(value['exit'])+'.reaped.'+str(index))
    if case in ('controlled-birth-chain','controlled-frontier-chain'):
        for index in range(2):
            value['born'+str(index)]=Path(str(value['ready'])+'.born.'+str(index))
            value['reaped'+str(index)]=Path(str(value['exit'])+'.reaped.'+str(index))
    if case=='controlled-frontier-chain':value['frontier']=Path(str(value['exit'])+'.frontier')
    if case=='post-yield-indirect-exit':
        value['release_reap']=Path(str(value['exit'])+'.reap')
        value['reaped0']=Path(str(value['exit'])+'.reaped.0')
    return value


def expected_jobs(python):
    need(type(python) is str and Path(python).is_absolute(), 'fixed Python alias')
    return [dict(case=case, argv=[python,'-B','-s','-S','-c',CHILD,case,
        str(paths(case)['ready']),str(paths(case)['exit']),str(paths(case)['done']),str(paths(case)['held'])],
        cwd=str(R), timeout_seconds=20) for case in CASES]


def plan_template(*, preparation, preparation_pin, resource_pin, resource_tool_pin,
                  source_pins, resource_values, filesystem_free_bytes,
                  baseline_backup_bytes, authorization_statement):
    value = dict(schema=PLAN_SCHEMA, status='READY_EXIT_BOUNDARY_NATIVE_ONLY',scope=str(R),
        limits=dict(LIMITS), caps=dict(CAPS),source_count=SOURCE_COUNT,source_pins=source_pins,
        source_closure_sha256=resources.digest(source_pins),preparation_pin=preparation_pin,
        resource_pin=resource_pin,resource_tool_pin=resource_tool_pin,
        resource_values=resource_values,filesystem_free_bytes=filesystem_free_bytes,
        baseline_backup_bytes=baseline_backup_bytes,authorization_statement=authorization_statement,
        qualification_authorized=True,observer_policy=dict(observer.POLICY),
        cases=list(CASES),jobs=expected_jobs(preparation['tool_aliases']['python']),
        **dict.fromkeys(FALSE_FIELDS,False))
    return validate_plan(value, preparation)


def validate_plan(value, preparation):
    fields={'schema','status','scope','limits','caps','source_count','source_pins','source_closure_sha256',
        'preparation_pin','resource_pin','resource_tool_pin','resource_values','filesystem_free_bytes',
        'baseline_backup_bytes','authorization_statement','qualification_authorized','observer_policy',
        'cases','jobs',*FALSE_FIELDS}
    need(type(value) is dict and set(value)==fields and value['schema']==PLAN_SCHEMA and
         value['status']=='READY_EXIT_BOUNDARY_NATIVE_ONLY' and value['scope']==str(R), 'exact native-only plan')
    need(exact(value['limits'],LIMITS) and exact(value['caps'],CAPS) and
         exact(value['observer_policy'],observer.POLICY) and value['qualification_authorized'] is True and
         type(value['authorization_statement']) is str and value['authorization_statement'].strip() and
         all(value[k] is False for k in FALSE_FIELDS), 'native qualification without build authority')
    pins=value['source_pins']; old=preparation['source_pins']
    frozen_churn={str(AUDIT_CANDIDATE/name) for name in ('audit_context.py','test_audit_context.py')}
    implementation=resources.implementation_source_paths()
    history=resources.history_source_paths()
    need(history==HISTORY_SOURCE_PATHS and len(implementation)==10 and
         resources.new_source_paths()==implementation|history and
         not (set(old)|frozen_churn)&(implementation|history) and
         not implementation&history,'exact ten revised entries and three explicit history readers')
    need(type(pins) is dict and len(pins)==value['source_count']==SOURCE_COUNT and len(old)==390 and
         set(pins)==set(old)|frozen_churn|implementation|history and
         all(exact(pins[name],pin) for name,pin in old.items()) and
         all(name==pin.get('path') for name,pin in pins.items()) and
         value['source_closure_sha256']==resources.digest(pins),
         'unchanged390 plus frozen audit2, revised ten and declared history3; no old qualification relabeling')
    need(value['preparation_pin']['path']==str(PARENT_PREPARATION) and
         value['resource_pin']['path']==str(R/'EXIT_NATIVE_RESOURCES_001.json.gz') and
         value['resource_tool_pin']['path']==str(R/'EXIT_NATIVE_RESOURCES_001_TOOL_RETURN.json.gz'),
         'fixed original preparation and actual resource evidence')
    need(exact(value['cases'],list(CASES)) and
         exact(value['jobs'],expected_jobs(preparation['tool_aliases']['python'])), 'six literal Python jobs')
    numbers=value['resource_values']
    need(type(numbers) is dict and all(type(numbers.get(k)) is int and numbers[k]>=0 for k in VALUE_FIELDS) and
         numbers[VALUE_FIELDS[0]]<CAPS['fresh_bytes'] and numbers[VALUE_FIELDS[1]]<CAPS['source_bytes'] and
         numbers[VALUE_FIELDS[2]]<96*2**30 and numbers[VALUE_FIELDS[3]]>=8*2**30,
         'complete conserved resource gates')
    need(type(value['filesystem_free_bytes']) is int and value['filesystem_free_bytes']>=0 and
         type(value['baseline_backup_bytes']) is int and 0<=value['baseline_backup_bytes']<resources.PHYSICAL['backup'],
         'actual filesystem and backup budget')
    return value


def validate_resource_evidence(plan, recorded, end):
    """Cross-check an already authenticated actual tool terminal and its report."""
    need(type(recorded) is dict and type(end) is dict and
         recorded.get('schema')==resources.SCHEMA and
         recorded.get('status')==end.get('status')==resources.STATUS and
         exact(end.get('report_pin'),plan['resource_pin']), 'actual resource terminal and exact report identity')
    for value in (recorded,end):
        need(type(value.get('source_count')) is int and value['source_count']==SOURCE_COUNT and
             type(value.get('root_count')) is int and value['root_count']==228,
             'actual resource report and terminal retain all405 sources and228 roots')
        resources.previous.validate_budget(value['budget'])
    need(end['budget']['elapsed_seconds']>=recorded['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=recorded['budget']['peak_rss_bytes'],
         'actual resource terminal covers complete report time and RSS')
    sources=recorded.get('source_pins')
    need(type(sources) is dict and len(sources)==SOURCE_COUNT and
         exact(sources,plan['source_pins']) and recorded.get('source_closure_sha256')==
         plan['source_closure_sha256']==resources.digest(sources), 'same full405 resource/source identity')
    need(type(recorded.get('forecast')) is dict and
         exact(recorded['forecast'].get('values'),plan['resource_values']) and
         type(recorded.get('filesystem_free_bytes')) is int and
         recorded['filesystem_free_bytes']==plan['filesystem_free_bytes'],
         'plan uses the exact complete resource values and observed free bytes')
    gates=recorded['forecast'].get('gates')
    need(type(gates) is dict and gates and all(value is True for value in gates.values()) and
         all(recorded.get(key) is False for key in (*resources.NOT_ADMITTED,'complete_build_admitted')),
         'resource evidence has every gate true and grants no execution')
    return end


def verify_sources(plan, check=lambda:None):
    for value in plan['source_pins'].values(): check();shared.verify(value)
    for module in tuple(sys.modules.values()):
        name=getattr(module,'__file__',None)
        if name:
            path=Path(name).resolve()
            if path.is_relative_to(ROOT) and path.suffix=='.py':
                need(str(path) in plan['source_pins'], 'undeclared native qualification import: '+str(path))


def error_record(error):
    value=shared.error_record(error)
    evidence=getattr(error,'observation_evidence',None)
    if evidence is not None:value['observation_evidence']=evidence
    return value


def validate_helper_pin(p,record,path):
    raw=(json.dumps(record,sort_keys=True)+'\n').encode()
    need(type(p) is dict and set(p)=={'path','size_bytes','sha256','identity'} and
         p['path']==str(path) and p['size_bytes']==len(raw) and p['sha256']==hashlib.sha256(raw).hexdigest() and
         type(p['identity']) is list and len(p['identity'])==7 and p['identity'][4]==len(raw),
         'actual fixed helper JSON pin and exact saved bytes')


def validate_two_exit_driver(command):
    driver=command.get('timing_driver');ready=command['ready'];targets=ready['target_pids']
    need(type(targets) is list and len(targets)==len(set(targets))==2 and
         all(type(pid) is int and pid>1 and pid!=command['pid'] for pid in targets), 'two distinct actual descendants')
    need(type(driver) is dict and set(driver)=={'kind','kernel_results_synthesized','production_observer_source_modified','targets','releases'} and
         driver['kind']=='two-confirmed-exits-before-second-task-read' and
         driver['kernel_results_synthesized'] is False and driver['production_observer_source_modified'] is False and
         exact(driver['targets'],targets) and type(driver['releases']) is list and len(driver['releases'])==2,
         'disclosed qualification-only barriers preserve every real kernel return')
    samples=command['observer_samples'];qualified=[]
    for sample in samples:
        snap=sample['snapshot']
        if snap['metrics']['confirmed_exit_repairs']==2 and snap['metrics']['batches']==1:
            qualified.append(sample)
    need(len(qualified)==1,'one complete same-batch two-exit proof')
    sample=qualified[0];snap=sample['snapshot'];events=snap['exit_boundary_evidence']
    need([e['pid'] for e in events]==targets and all(e['decision']=='CONFIRMED_GONE' and e['batch']==1 for e in events) and
         snap['confirmed_gone']==targets and snap['retries']==0 and
         set(map(str,targets))<=set(snap['observed_identities']) and
         not set(map(str,targets))&set(snap['identities']), 'actual absences retained in full charged union')
    for index,(pid,release,event) in enumerate(zip(targets,driver['releases'],events)):
        need(type(release) is dict and set(release)=={'index','pid','task_call','started_monotonic','finished_monotonic','first_task','raw_wait','raw_wait_pin'} and
             release['index']==index and release['pid']==pid and release['task_call']==2 and
             sample['started']<=release['started_monotonic']<=release['finished_monotonic']<=event['started_monotonic']<=sample['finished'] and
             release['finished_monotonic']-release['started_monotonic']<2,
             'real helper wait precedes unmodified second task syscall failure')
        task=release['first_task'];proof=snap['observed_identities'][str(pid)]
        need(set(task)=={'pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes'} and
             task['pid']==pid and task['ppid']==command['pid'] and task['pgid']==command['pid'] and
             [task[k] for k in ('pid','uid','ruid','start_sec','start_usec')]==proof['identity'] and
             type(task['resident_bytes']) is int and task['resident_bytes']>0 and
             proof['rss_observed_bytes'][0]==task['resident_bytes'] and proof['charged_bytes']>=task['resident_bytes'],
             'each departed target was actually read and fully charged before release')
        receipt=dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0)
        need(exact(release['raw_wait'],receipt),'two real helper raw waits')
        validate_helper_pin(release['raw_wait_pin'],receipt,paths('rapid-normal-exit')['reaped'+str(index)])
    need(command['helper_reap']['reaps']==[x['raw_wait'] for x in driver['releases']],
         'per-target receipts agree exactly with complete helper raw stdout')
    return driver


def validate_qualification(report, check=lambda:None):
    """Pure stored-data qualification; actual outer tool authentication is separate."""
    need(type(report) is dict and report.get('schema')==SCHEMA and report.get('status')==STATUS and
         report.get('failure') is None and report.get('source_count')==SOURCE_COUNT and
         len(report.get('source_pins',{}))==SOURCE_COUNT and
         report.get('source_closure_sha256')==resources.digest(report['source_pins']) and
         all(report.get(k) is False for k in FALSE_FIELDS), 'complete native-only qualification identity')
    need(exact(report.get('limits'),LIMITS) and exact(report.get('caps'),CAPS) and
         exact(report.get('observer_policy'),observer.POLICY) and report.get('all_children_reaped') is True and
         report.get('zero_rss_fallback_used') is False and report.get('group_cleanup_modified') is False and
         report.get('qualification_is_not_full_build') is True, 'unchanged supervision and qualification boundary')
    resources.previous.validate_budget(report['budget'])
    need(0<report['elapsed_seconds']<=report['budget']['elapsed_seconds']<300 and
         0<report['peak_process_tree_bytes']<=report['budget']['peak_rss_bytes']<512*MIB,
         'original clock and complete-tree peak covered')
    jobs=expected_jobs(report['tool_aliases']['python']);commands=report.get('commands')
    need(type(commands) is list and len(commands)==len(CASES), 'all five native cases')
    for command,job in zip(commands,jobs):
        check();case=job['case']
        need(command['case']==case and exact(command['argv'],job['argv']) and command['cwd']==str(R) and
             command['timeout_seconds']==20 and command['launch_attempts']==1 and command['error'] is None and
             command['owner_pid']==report['owner_pid'] and command['owner_started']==report['owner_started'] and
             report['owner_started']<=command['start_monotonic']<command['end_monotonic'] and
             command['end_monotonic']-command['start_monotonic']==command['seconds'] and
             0<command['seconds']<20 and command['raw_status']==command['returncode']==0 and
             command['exit_status_observed'] is True, 'exact successful native command/raw exit')
        cleanup=command['cleanup']
        need(cleanup['cleanup_complete'] is True and cleanup['group_observations']['native']['state']=='ABSENT' and
             cleanup['group_observations']['native']['members']==[] and cleanup['native']['pid']==command['pid'] and
             cleanup['issues']==[] and cleanup['deadline_exceeded'] is False,
             'original independent process-group closure')
        observer.old.validate_reaped(cleanup['native'],command['pid'])
        need(cleanup['native'].get('ownership_valid') is False, 'raw reap revoked ownership')
        ready=command['ready'];need(ready['case']==case and ready['parent_pid']==ready['pgid']==command['pid'] and
            set(ready)=={'schema','case','parent_pid','target_pid','target_pids','pgid'} and
            ready['schema']=='SPOT_EXIT_NATIVE_READY_V1',
                                  'native helper PID/group identity')
        validate_helper_pin(command['ready_pin'],ready,paths(case)['ready'])
        need((ready['target_pid']==command['pid']) is (case not in ('indirect-held-zombie','post-yield-indirect-exit')) and
             (case=='rapid-normal-exit' or ready['target_pids']==[]),'exact target role')
        text=command['stdout_text'];payload=text.encode()
        need(len(payload)<4096 and command['log_pin']['size_bytes']==len(payload) and
             command['log_pin']['sha256']==hashlib.sha256(payload).hexdigest() and
             command['log_pin']['path']==str(paths(case)['log']), 'exact original native log bytes')
        samples=command['observer_samples'];need(type(samples) is list and samples, 'actual candidate observations')
        for sample in samples:
            check();snapshot=sample['snapshot']
            need(sample['started']<=sample['finished'] and snapshot['owner_pid']==report['owner_pid'] and
                 snapshot['active_pgid']==command['pid'] and snapshot['direct_pid']==command['pid'] and
                 snapshot['two_complete_closures_verified'] is True and
                 snapshot['final_identity_membership_verified'] is True and
                 observer.old.enforce_rss(snapshot['charged_rss_rows'])==snapshot['rss_bytes'],
                 'actual complete candidate snapshot and conservative RSS')
            evidence.validate_snapshot(snapshot,owner_pid=report['owner_pid'],direct_pid=command['pid'])
        if case=='indirect-held-zombie':
            rejected=command['expected_refusal'];need(rejected is not None and
                rejected['observation_evidence']['status']=='REFUSED', 'held unreadable zombie must be refused')
            proof=rejected['observation_evidence'];events=proof['exit_boundary_evidence']
            evidence.validate_refusal_evidence(proof,owner_pid=report['owner_pid'],direct_pid=command['pid'],pgid=command['pid'])
            target=ready['target_pid']
            need(len(events)==3 and proof['metrics']['batches']==3 and proof['pending_pids']==[target] and
                 all(e['pid']==target and e['operation'] in (dict(api='task_info',kind=None),
                     dict(api='list_ids',kind=observer.old.PPID_ONLY)) and
                     e['decision']=='PENDING_RESCAN' and e['resolution'] is None and
                     e['kill0']==[dict(state='EXISTS',errno=None)]*(2 if e['batch']<3 else 1) for e in events) and
                 len(proof['pending_rechecks'])==2 and proof['metrics']['pending_yield_requests']==2 and
                 proof['metrics']['pending_second_checks']==2 and proof['metrics']['pending_settled_exits']==0,
                 'three explicit unresolved reads, no fabricated zero RSS')
            need(command['negative_window']['raw_wait_deliberately_delayed'] is True and
                 0<=command['negative_window']['seconds']<2 and command['held']==dict(
                     schema='SPOT_EXIT_NATIVE_HELD_V1',parent_pid=command['pid'],target_pid=target,
                     pipe_eof=True,waitpid_called=False),
                 'bounded pipe-EOF and not-yet-waited negative window, no BSD zombie inference')
        else:need(command['expected_refusal'] is None, 'positive case has no swallowed refusal')
        if case=='direct-raw-reap':
            need(text=='' and any(e['pid']==command['pid'] and e['decision']=='CONFIRMED_GONE' and
                 e['raw_exit'] is not None and e['raw_exit'].get('reaped') is True
                 for sample in samples for e in sample['snapshot']['exit_boundary_evidence']),
                 'direct task absence tied to real raw callback reaping')
        else:
            helper=json.loads(text,object_pairs_hook=diagnostic._unique_pairs)
            need(helper==command['helper_reap'] and helper['schema']=='SPOT_EXIT_NATIVE_HELPER_REAP_V1' and
                 helper['case']==case and helper['parent_pid']==command['pid'] and
                 len(helper['reaps'])==(2 if case in ('rapid-normal-exit','controlled-birth-chain','controlled-frontier-chain') else 1), 'exact helper child wait count')
            ids=set()
            for child in helper['reaps']:
                need(type(child['pid']) is int and child['pid']>1 and child['pid'] not in ids and
                     child['wait_pid']==child['pid'] and child['raw_status']==child['returncode']==0,
                     'every helper-owned child independently reaped')
                ids.add(child['pid'])
            if case=='indirect-held-zombie':
                need(ids=={ready['target_pid']}, 'exact held target raw reap')
                validate_helper_pin(command['held_pin'],command['held'],paths(case)['held'])
            elif case=='rapid-normal-exit':
                need(ids==set(ready['target_pids']),'same two released descendants independently reaped')
                validate_two_exit_driver(command)
            elif case=='controlled-birth-chain':
                validate_birth_driver(command,report['owner_pid'])
            elif case=='controlled-frontier-chain':
                validate_frontier_driver(command,report['owner_pid'])
            else:
                validate_pending_driver(command,report['owner_pid'])
        need(command['live_fd_before'] is True and command['live_fd_after'] is True,
             'original full FD gate before and after every case')
    return report



class PendingTask:
    def __init__(self,api,owner,row,files,deadline):
        self.api=api;self.owner=owner;self.row=row;self.files=files;self.deadline=deadline;self.calls=0
    def list_ids(self,kind,argument):return self.api.list_ids(kind,argument)
    def task_info(self,pid):
        if pid==self.row['ready']['target_pid']:
            self.calls+=1
            if self.calls==2:
                self.owner.marker(self.files['exit']);limit=min(self.deadline,time.monotonic()+2)
                while not self.files['held'].exists():
                    need(time.monotonic()<limit,'bounded actual EOF before second TASK read')
                    self.owner.rss_only_transition();time.sleep(.001)
                held,hpin=shared.read(self.files['held'],bound=4096)
                self.row.update(held=held,held_pin=hpin)
        return self.api.task_info(pid)


class PendingKill:
    """Qualification barrier after a real EXISTS result; no kernel answer changed."""
    def __init__(self,kill,owner,row,files,deadline):
        self.kill=kill;self.owner=owner;self.row=row;self.files=files;self.deadline=deadline
        self.target=row['ready']['target_pid'];self.released=False

    def __call__(self,pid):
        started=time.monotonic()
        answer=self.kill(pid)
        finished=time.monotonic()
        if pid==self.target and not self.released:
            self.released=True
            self.owner.marker(self.files['release_reap'])
            release_pin=shared.pin(self.files['release_reap'])
            release_finished=time.monotonic();limit=min(self.deadline,finished+2)
            while not self.files['reaped0'].exists():
                need(time.monotonic()<limit,'bounded real helper reap after first actual EXISTS')
                self.owner.rss_only_transition();time.sleep(.001)
            value,pin=shared.read(self.files['reaped0'],bound=4096)
            need(value==dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0),'actual helper raw zero before post-yield check')
            self.row['pending_driver']=dict(kind='actual-exists-then-helper-reap-before-production-yield',
                kernel_results_synthesized=False,production_observer_source_modified=False,
                pid=pid,first_call_started=started,first_call_finished=finished,
                release_finished=release_finished,returned_monotonic=time.monotonic(),
                first_result=dict(state='EXISTS',errno=None),release_pin=release_pin,
                raw_wait=value,raw_wait_pin=pin)
        return answer


def validate_pending_driver(command,owner_pid):
    proof=command['pending_driver'];target=command['ready']['target_pid']
    need(type(proof) is dict and set(proof)=={'kind','kernel_results_synthesized',
         'production_observer_source_modified','pid','first_call_started','first_call_finished',
         'release_finished','returned_monotonic','first_result','release_pin','raw_wait','raw_wait_pin'},
         'exact pending native timing proof')
    need(proof['kind']=='actual-exists-then-helper-reap-before-production-yield' and
         proof['kernel_results_synthesized'] is False and proof['production_observer_source_modified'] is False and
         proof['pid']==target and target not in (owner_pid,command['pid']) and
         proof['first_result']==dict(state='EXISTS',errno=None),
         'actual first EXISTS for an indirect target, no fabricated kernel result')
    files=paths('post-yield-indirect-exit')
    need(proof['release_pin']['path']==str(files['release_reap']) and
         proof['release_pin']['size_bytes']==2 and proof['release_pin']['sha256']==hashlib.sha256(b'1\n').hexdigest(),
         'exact helper-reap release marker')
    raw=dict(pid=target,wait_pid=target,raw_status=0,returncode=0)
    need(proof['raw_wait']==raw and command['helper_reap']['reaps']==[raw],'independent helper stdout matches raw marker')
    validate_helper_pin(proof['raw_wait_pin'],raw,files['reaped0'])
    held=dict(schema='SPOT_EXIT_NATIVE_HELD_V1',parent_pid=command['pid'],target_pid=target,pipe_eof=True,waitpid_called=False)
    need(command['held']==held,'actual EOF held before first kill0')
    validate_helper_pin(command['held_pin'],held,files['held'])
    selected=[x for x in command['observer_samples'] if x['snapshot']['metrics']['pending_settled_exits']]
    need(len(selected)==1,'one actual same-batch settlement snapshot')
    sample=selected[0];snap=sample['snapshot'];events=snap['exit_boundary_evidence'];checks=snap['pending_rechecks']
    need(snap['metrics']['batches']==1 and len(checks)==1 and
         snap['metrics']['pending_yield_requests']==snap['metrics']['pending_second_checks']==snap['metrics']['pending_settled_exits']==1,
         'exact one yield, second syscall, settlement and complete same-batch closure')
    check=checks[0];event=events[check['event_seq']-1]
    need(check['pid']==event['pid']==target and event['kill0']==[
         dict(state='EXISTS',errno=None),dict(state='ABSENT',errno=3)] and
         event['decision']==check['outcome']=='CONFIRMED_GONE','actual second kernel absence tied to the original event')
    need(sample['started']<=event['started_monotonic']<=proof['first_call_started']<=
         proof['first_call_finished']<=proof['release_finished']<=proof['returned_monotonic']<=
         check['sleep_started_monotonic']<=check['sleep_finished_monotonic']<=
         check['check_started_monotonic']<=check['check_finished_monotonic']<=
         event['finished_monotonic']<=sample['finished'] and
         proof['returned_monotonic']-proof['first_call_finished']<2 and
         check['sleep_requested_seconds']==.002 and check['sleep_completed'] is True,
         'real first syscall, helper release/reap, production yield, then fresh second syscall')
    live=[s['snapshot'] for s in command['observer_samples'] if s['finished']<=sample['started']]
    need(any(str(target) in s['observed_identities'] and s['observed_identities'][str(target)]['identity']==event['prior_identity'] and any(r[0]==target and r[3]>0 for r in s['charged_rss_rows']) for s in live),
         'same target live identity and nonzero RSS observed before exit')
    need(target not in {r[0] for r in snap['rows']} and snap['two_complete_closures_verified'] is True and
         snap['final_identity_membership_verified'] is True,'settlement permits only full closure restart')
    return proof


class BoundaryAPI:
    """Qualification-only scheduling; every kernel result stays unmodified."""
    def __init__(self,api,owner,row,files,deadline):
        self.api=api;self.owner=owner;self.row=row;self.files=files;self.deadline=deadline
        self.targets=list(row['ready']['target_pids']);self.calls={pid:0 for pid in self.targets};self.first={}
        row['timing_driver']=dict(kind='two-confirmed-exits-before-second-task-read',
            kernel_results_synthesized=False,production_observer_source_modified=False,
            targets=self.targets,releases=[])

    def list_ids(self,kind,argument):return self.api.list_ids(kind,argument)

    def task_info(self,pid):
        if pid in self.calls:
            self.calls[pid]+=1
            if self.calls[pid]==2:
                index=self.targets.index(pid);started=time.monotonic()
                self.owner.marker(self.files['release'+str(index)])
                path=self.files['reaped'+str(index)];limit=min(self.deadline,started+2)
                while not path.exists():
                    need(time.monotonic()<limit,'bounded actual helper raw wait before second task read')
                    self.owner.rss_only_transition();time.sleep(.001)
                receipt,pin=shared.read(path,bound=4096)
                need(receipt==dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0),
                     'helper actually reaped the released target with raw zero')
                self.row['timing_driver']['releases'].append(dict(index=index,pid=pid,task_call=2,
                    started_monotonic=started,finished_monotonic=time.monotonic(),
                    first_task=dict(self.first[pid]),raw_wait=receipt,raw_wait_pin=pin))
        result=self.api.task_info(pid)
        if pid in self.calls and self.calls[pid]==1:self.first[pid]=dict(result)
        return result


def validate_birth_driver(command,owner_pid):
    proof=command['birth_driver']
    need(type(proof) is dict and set(proof)=={'kind','kernel_results_synthesized',
         'production_observer_source_modified','started_monotonic','finished_monotonic',
         'original_kernel_group_ids','born','reaped'},'exact real birth proof fields')
    born=proof['born'];reaped=proof['reaped'];group=proof['original_kernel_group_ids']
    need(type(group) is list and group and all(type(pid) is int and pid>1 for pid in group) and
         group==sorted(set(group)),'sorted actual earlier kernel group PIDs')
    need(proof['kind']=='actual-pgrp-read-then-real-descendant-birth' and
         proof['kernel_results_synthesized'] is False and proof['production_observer_source_modified'] is False and
         len(born)==len(reaped)==2 and 0<=proof['finished_monotonic']-proof['started_monotonic']<2,
         'bounded real birth timing, no fake kernel answers')
    pid0,pid1=born[0]['value']['pid'],born[1]['value']['pid'];direct=command['pid']
    need(all(type(pid) is int and pid>1 for pid in (pid0,pid1)) and
         pid0!=pid1 and pid0 not in (owner_pid,direct) and pid1 not in (owner_pid,direct),
         'two actual distinct descendant identities')
    for i,item in enumerate(born):
        expected=dict(pid=(pid0,pid1)[i],ppid=(direct,pid0)[i],pgid=direct,index=i)
        need(item['value']==expected,'actual parent-child-grandchild chain')
        validate_helper_pin(item['pin'],item['value'],paths('controlled-birth-chain')['born'+str(i)])
    for i,item in enumerate(reaped):
        expected=dict(pid=(pid0,pid1)[i],wait_pid=(pid0,pid1)[i],raw_status=0,returncode=0,owner_pid=(direct,pid0)[i])
        need(item['value']==expected and command['helper_reap']['reaps'][i]==expected,'exact independent helper-owned raw waits')
        validate_helper_pin(item['pin'],item['value'],paths('controlled-birth-chain')['reaped'+str(i)])
    need(pid0 not in proof['original_kernel_group_ids'] and pid1 not in proof['original_kernel_group_ids'],
         'actual earlier group enumeration predates both descendants')
    qualified=[x for x in command['observer_samples'] if x['snapshot']['metrics'].get('proven_addition_repairs',0)>0]
    need(len(qualified)==1 and qualified[0]['snapshot']['metrics']['batches']==1,'birth chain repaired inside one outer batch')
    sample=qualified[0];snap=sample['snapshot'];current={r[0] for r in snap['rows']}
    events=[e for e in snap['topology_evidence'] if e['decision']=='PROVEN_ADDITION' and e['before']['group']==group]
    need(len(events)==1,'earlier real kernel list bound to the actual addition event')
    event=events[0]
    need(sample['started']<=proof['started_monotonic']<=proof['finished_monotonic']<=
         event['started_monotonic']<=event['finished_monotonic']<=sample['finished'],
         'actual birth barrier lies inside the qualifying sample before its topology event')
    final={row[0]:row for row in snap['rows']}
    for pid,ppid in ((pid0,direct),(pid1,pid0)):
        task=event['after']['rows'].get(str(pid))
        need(type(task) is dict and task['pid']==pid and task['ppid']==ppid and task['pgid']==direct and
             pid in final and list(final[pid][1:3])==[ppid,direct],
             'birth marker parent and group match real kernel tasks and final closure')
    need({owner_pid,direct,pid0,pid1}<=current and all(str(pid) in snap['observed_identities'] for pid in (pid0,pid1)),
         'both born tasks retained in complete final closure and conservative RSS')


class BirthAPI:
    def __init__(self,api,owner,row,files,deadline):
        self.api=api;self.owner=owner;self.row=row;self.files=files;self.deadline=deadline;self.triggered=False
    def task_info(self,pid):return self.api.task_info(pid)
    def list_ids(self,kind,argument):
        result=self.api.list_ids(kind,argument)
        if not self.triggered and kind==observer.old.PGRP_ONLY and argument==self.row['pid']:
            self.triggered=True;started=time.monotonic();self.owner.marker(self.files['exit'])
            limit=min(self.deadline,started+2)
            while not all(self.files['born'+str(i)].exists() for i in range(2)):
                need(time.monotonic()<limit,'bounded real descendant fork chain')
                self.owner.rss_only_transition();time.sleep(.001)
            born=[]
            for i in range(2):
                value,pin=shared.read(self.files['born'+str(i)],bound=4096);born.append(dict(value=value,pin=pin))
            self.row['birth_driver']=dict(kind='actual-pgrp-read-then-real-descendant-birth',
                kernel_results_synthesized=False,production_observer_source_modified=False,
                started_monotonic=started,finished_monotonic=time.monotonic(),
                original_kernel_group_ids=list(result),born=born,reaped=[])
        return result


def validate_frontier_driver(command,owner_pid):
    """Cross-check real kernel lists, new-child markers, final tasks and raw waits."""
    proof=command.get('frontier_driver');direct=command['pid'];files=paths('controlled-frontier-chain')
    need(type(proof) is dict and set(proof)=={'kind','kernel_results_synthesized','production_observer_source_modified','steps','reaped'} and
         proof['kind']=='actual-pgrp-reads-interleaved-two-birth-frontier' and
         proof['kernel_results_synthesized'] is False and proof['production_observer_source_modified'] is False,
         'literal scheduling driver cannot synthesize a kernel answer')
    steps,reaped=proof['steps'],proof['reaped']
    need(type(steps) is list and type(reaped) is list and len(steps)==len(reaped)==2,'two actual birth barriers and reaps')
    pids=[step['born']['value']['pid'] for step in steps]
    need(len(set(pids))==2 and all(type(pid) is int and pid>1 and pid not in (owner_pid,direct) for pid in pids),'distinct actual descendant PIDs')
    qualified=[x for x in command['observer_samples'] if x['snapshot']['metrics'].get('proven_frontier_repairs',0)>0]
    need(len(qualified)==1,'exactly one successful frontier qualification sample')
    sample=qualified[0];snap=sample['snapshot']
    need(snap['metrics']['proven_frontier_repairs']==1 and snap['metrics']['batches']==1 and
         snap['metrics']['proven_addition_repairs']==0 and snap['metrics']['instability_retries']==0,
         'one frontier restart does not spend uncertain batches or claim closed addition')
    events=[e for e in snap['topology_evidence'] if e['decision']=='PROVEN_FRONTIER']
    need(len(events)==1,'one actual frontier event')
    event=events[0]
    for index,step in enumerate(steps):
        need(type(step) is dict and set(step)=={'index','started_monotonic','finished_monotonic','original_kernel_group_ids','born'} and
             type(step['index']) is int and step['index']==index,'exact ordered real barrier fields')
        group=step['original_kernel_group_ids']
        need(type(group) is list and group==sorted(set(group)) and all(type(pid) is int and pid>1 for pid in group) and
             direct in group and pids[index] not in group and
             (index==0 or pids[0] in group),'real group list precedes exactly its next birth')
        marker=step['born'];expected=dict(pid=pids[index],ppid=(direct,pids[0])[index],pgid=direct,index=index)
        need(marker['value']==expected,'actual marker parent-child-grandchild chain')
        validate_helper_pin(marker['pin'],marker['value'],files['born'+str(index)])
        need(sample['started']<=step['started_monotonic']<=step['finished_monotonic']<=sample['finished'] and
             step['finished_monotonic']-step['started_monotonic']<2,'bounded real fork barrier inside qualifying sample')
        observed=snap['observed_identities'].get(str(pids[index]))
        need(type(observed) is dict and observed['charged_bytes']>0,'new process memory retained')
        final={row[0]:row for row in snap['rows']}
        need(pids[index] in final and list(final[pids[index]][1:3])==[expected['ppid'],direct],'final closed task identity matches marker')
        task=event['before' if index==0 else 'after']['rows'].get(str(pids[index]))
        need(type(task) is dict and task['ppid']==expected['ppid'] and task['pgid']==direct and
             [task[k] for k in ('pid','uid','ruid','start_sec','start_usec')]==observed['identity'],
             'actual task read and identity independently link birth marker to frontier')
        wait=dict(pid=pids[index],wait_pid=pids[index],raw_status=0,returncode=0,owner_pid=expected['ppid'])
        need(reaped[index]['value']==command['helper_reap']['reaps'][index]==wait,'exact helper-owned raw wait')
        validate_helper_pin(reaped[index]['pin'],wait,files['reaped'+str(index)])
    need(event['before']['group']==steps[0]['original_kernel_group_ids'] and event['after']['group']==steps[1]['original_kernel_group_ids'],
         'unchanged actual kernel answers bound to both raw frames')
    need(steps[0]['finished_monotonic']<=event['started_monotonic']<=steps[1]['started_monotonic']<=
         steps[1]['finished_monotonic']<=event['finished_monotonic']<=sample['finished'],
         'second actual fork occurs inside the refresh event, after the earlier gap')
    checked=evidence.validate_snapshot(snap,owner_pid=owner_pid,direct_pid=direct)
    need(checked['proven_frontier_repairs']==1 and checked['complete_pass_still_required'] is True,
         'independent reader proves final closure and exactly one frontier restart')
    return proof


class FrontierAPI:
    """Two actual forks after two actual PGRP reads; returns each syscall unchanged."""
    def __init__(self,api,owner,row,files,deadline):
        self.api=api;self.owner=owner;self.row=row;self.files=files;self.deadline=deadline
        row['frontier_driver']=dict(kind='actual-pgrp-reads-interleaved-two-birth-frontier',
            kernel_results_synthesized=False,production_observer_source_modified=False,steps=[],reaped=[])
    def task_info(self,pid):return self.api.task_info(pid)
    def list_ids(self,kind,argument):
        result=self.api.list_ids(kind,argument)
        steps=self.row['frontier_driver']['steps']
        if kind==observer.old.PGRP_ONLY and argument==self.row['pid'] and len(steps)<2:
            index=len(steps);started=time.monotonic()
            self.owner.marker(self.files['exit' if index==0 else 'frontier'])
            limit=min(self.deadline,started+2);path=self.files['born'+str(index)]
            while not path.exists():
                need(time.monotonic()<limit,'bounded actual fork between real kernel enumerations')
                self.owner.rss_only_transition();time.sleep(.001)
            value,pin=shared.read(path,bound=4096)
            steps.append(dict(index=index,started_monotonic=started,finished_monotonic=time.monotonic(),
                original_kernel_group_ids=list(result),born=dict(value=value,pin=pin)))
        return result


class Owner(diagnostic.s.Supervisor):
    def __init__(self,plan,preparation,preparation_pin):
        super().__init__(preparation,preparation_pin,started=STARTED)
        self.plan=plan;self.operation='exit-boundary-native-qualification'

    def table(self,deadline=None):return shared.Supervisor.table(self,deadline)
    def sample(self):return shared.Supervisor.sample(self)

    def checkpoint(self,force=False):
        self.check();now=time.monotonic()
        if force or now-self.last_scan>=.25:
            self.usage=resources.scan_accounting_roles(self.check);self.last_scan=now
        for role,row in self.usage.items():
            extra=self.unlinked if role=='control' else 0
            reserve=resources.FINAL_RECEIPT_RESERVE_BYTES if role=='control' else 0
            need(row['bytes']+extra<resources.PHYSICAL[role]-reserve and
                 row['source_bytes']+extra<resources.SOURCE[role], 'whole retained parent resource envelope')
        free=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
        need(self.plan['resource_values'][VALUE_FIELDS[3]]+free-self.plan['filesystem_free_bytes']>=8*2**30,
             'all reserved filesystem free floor')

    def publish(self,path,value):
        need(Path(path).parent==R,'fixed qualification output directory')
        self.checkpoint(True);decoded=canonical(value)
        need(len(decoded)<MAX_DECODED_REPORT_BYTES,'saved evidence fits original 2MiB decoded reader')
        data=gzip.compress(decoded,mtime=0)
        need(len(data)<LIMITS['evidence_bytes'],'bounded compressed qualification evidence')
        need(self.usage['control']['bytes']+self.unlinked+len(data)<resources.PHYSICAL['control']-resources.FINAL_RECEIPT_RESERVE_BYTES,
             'whole parent control final reserve')
        with Path(path).open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        self.check();return shared.pin(path)

    def marker(self,path):
        need(path.parent==R and not os.path.lexists(path),'new fixed native barrier')
        self.checkpoint()
        with path.open('xb') as stream:stream.write(b'1\n');stream.flush();os.fsync(stream.fileno())

    def rss_only_transition(self):return diagnostic.Owner.rss_only_transition(self)

    def facts(self):
        self.check();elapsed=time.monotonic()-self.started
        return dict(elapsed_seconds=elapsed,worker_elapsed_seconds=elapsed,
            peak_rss_bytes=max(self.sampled_peak,self.conservative_peak),wall_cap_seconds=300,
            work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,worker_cap_seconds=None,finalization_only=False)

    def observe(self,backend,row,*,negative=False):
        started=time.monotonic()
        try:
            value=backend.snapshot(os.getpid(),self.active_pgid,self.active.pid,
                lambda pid:self.active.poll('exit_native_observer_raw_wait'))
        except Exception as error:
            evidence=getattr(error,'observation_evidence',{})
            partial=evidence.get('partial_observed',{})
            if partial.get('rss_bytes',0)>self.sampled_peak:
                self.sampled_peak=partial['rss_bytes'];self.peak_rows=partial.get('charged_rss_rows',[])
            need(self.sampled_peak<512*MIB,'failure partial sampled RSS retained')
            if not negative:raise
            row['expected_refusal']=error_record(error)
            return None
        if value['rss_bytes']>self.sampled_peak:
            self.sampled_peak=value['rss_bytes'];self.peak_rows=value['charged_rss_rows']
        need(self.sampled_peak<512*MIB,'complete candidate sampled RSS')
        need(len(row['observer_samples'])<256,'bounded full native observation evidence')
        sample=dict(started=started,finished=time.monotonic(),snapshot=value)
        need(len(canonical(row['observer_samples']+[sample]))<MAX_COMMAND_OBSERVATION_BYTES,
             'complete native samples exceed bounded evidence; refuse without admitting omitted history')
        row['observer_samples'].append(sample)
        need(not negative,'held zombie was incorrectly accepted')
        return value

    def run_case(self,job):
        case=job['case'];need(exact(job,expected_jobs(self.tool_aliases['python'])[CASES.index(case)]),
                              'literal once-only native job')
        files=paths(case);need(all(not os.path.lexists(p) for p in files.values()),'fresh fixed case outputs')
        need(self.active is None and self.pending_process is None,'prior native child fully closed')
        self.verify_tool('python');self.verify_tool('ps');self.sample()
        env=dict(os.environ,TMPDIR=str(R),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
        env.update({name:'1' for name in shared.THREADS})
        row=dict(case=case,argv=job['argv'],cwd=str(R),owner_pid=os.getpid(),owner_started=self.started,
            start_monotonic=time.monotonic(),timeout_seconds=20,launch_attempts=0,pid=None,
            returncode=None,raw_status=None,exit_status_observed=False,cleanup=None,error=None,
            ready=None,observer_samples=[],expected_refusal=None,live_fd_before=False,live_fd_after=False)
        self.commands.append(row);self.active_row=row;self.cleanup_deadline=None;failure=None;mask=None
        backend=observer.Backend(self.check)
        def child_limits():
            if mask is not None:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
            resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024,64*1024))
        try:
            with files['log'].open('xb') as stream:
                with shared.blocked_alarm() as mask:
                    row['launch_attempts']=1
                    child=subprocess.Popen(job['argv'],cwd=R,env=env,stdin=subprocess.DEVNULL,
                        stdout=stream,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limits)
                    self.pending_process=child;row['pid']=child.pid;self.active_pgid=child.pid
                    self.active=shared.reaping.OwnedChild(child,'exit-native-qualification')
                need(self.active.ownership_valid,'actual owned fixed Python child')
                deadline=min(self.deadline-10,row['start_monotonic']+18)
                while not files['ready'].exists():
                    need(time.monotonic()<deadline,'bounded native readiness')
                    self.sample();time.sleep(.01)
                ready,rpin=shared.read(files['ready'],bound=4096);row.update(ready=ready,ready_pin=rpin)
                need(set(ready)=={'schema','case','parent_pid','target_pid','target_pids','pgid'} and
                     ready['schema']=='SPOT_EXIT_NATIVE_READY_V1' and ready['case']==case and
                     ready['parent_pid']==ready['pgid']==child.pid and type(ready['target_pid']) is int,
                     'actual literal helper identity')
                need((ready['target_pid']==child.pid) is (case not in ('indirect-held-zombie','post-yield-indirect-exit')),'case PID relation')
                need(type(ready['target_pids']) is list and
                     (len(ready['target_pids'])==len(set(ready['target_pids']))==2 and
                      all(type(pid) is int and pid>0 and pid!=child.pid for pid in ready['target_pids'])
                      if case=='rapid-normal-exit' else ready['target_pids']==[]),'exact controlled descendant set')
                self.last_fd=0;self.sample();row['live_fd_before']=True
                self.observe(backend,row)
                if case=='rapid-normal-exit':
                    backend.api=BoundaryAPI(backend.api,self,row,files,deadline)
                    observed=self.observe(backend,row)
                    need(observed['metrics']['confirmed_exit_repairs']==2 and observed['metrics']['batches']==1,
                         'two actual confirmed exits repaired inside one complete outer batch')
                    self.marker(files['done'])
                    while not self.active.poll('exit_native_rapid_wait')['reaped']:
                        need(time.monotonic()<deadline,'rapid normal exit deadline')
                        self.rss_only_transition();time.sleep(.002)
                elif case in ('controlled-birth-chain','controlled-frontier-chain'):
                    driver=BirthAPI if case=='controlled-birth-chain' else FrontierAPI
                    backend.api=driver(backend.api,self,row,files,deadline)
                    observed=self.observe(backend,row)
                    metric='proven_addition_repairs' if case=='controlled-birth-chain' else 'proven_frontier_repairs'
                    need(observed['metrics'][metric]>=1 and observed['metrics']['batches']==1,
                         'actual birth evidence only permits a complete same-batch restart')
                    self.marker(files['done'])
                    while not self.active.poll('topology_birth_raw_wait')['reaped']:
                        need(time.monotonic()<deadline,'birth chain fully reaped within fixed window')
                        self.rss_only_transition();time.sleep(.002)
                    for i in range(2):
                        value,pin=shared.read(files['reaped'+str(i)],bound=4096)
                        key='birth_driver' if case=='controlled-birth-chain' else 'frontier_driver'
                        row[key]['reaped'].append(dict(value=value,pin=pin))
                elif case=='post-yield-indirect-exit':
                    backend.api=PendingTask(backend.api,self,row,files,deadline)
                    backend.kill0=PendingKill(backend.kill0,self,row,files,deadline)
                    observed=self.observe(backend,row)
                    need(observed['metrics']['pending_settled_exits']==1 and observed['metrics']['batches']==1,
                         'one real post-yield absence and complete same-batch restart')
                    self.marker(files['done'])
                    while not self.active.poll('pending_native_raw_wait')['reaped']:
                        need(time.monotonic()<deadline,'pending helper raw wait before fixed deadline')
                        self.rss_only_transition();time.sleep(.002)
                else:
                    self.marker(files['exit'])
                    transition=time.monotonic();limit=min(deadline,transition+2)
                    if case=='indirect-held-zombie':
                        while not files['held'].exists():
                            need(time.monotonic()<limit,'bounded held pipe-EOF transition')
                            self.rss_only_transition();time.sleep(.002)
                        held,hpin=shared.read(files['held'],bound=4096)
                        need(held==dict(schema='SPOT_EXIT_NATIVE_HELD_V1',parent_pid=child.pid,
                             target_pid=ready['target_pid'],pipe_eof=True,waitpid_called=False),
                             'helper confirms exclusive exit pipe EOF before any raw wait')
                        row.update(held=held,held_pin=hpin)
                        self.observe(backend,row,negative=True)
                    else:
                        while not self.active.reaped:
                            need(time.monotonic()<limit,'bounded direct raw-reap observation')
                            self.rss_only_transition();self.observe(backend,row);time.sleep(.002)
                    row['negative_window']=dict(seconds=time.monotonic()-transition,
                        raw_wait_deliberately_delayed=True,production_sampling_policy=False)
                    need(row['negative_window']['seconds']<2,'bounded held exit window')
                    if case=='indirect-held-zombie':self.marker(files['done'])
                    while not self.active.poll('exit_native_final_wait')['reaped']:
                        need(time.monotonic()<limit,'actual direct raw wait closes bounded exit window')
                        self.rss_only_transition();time.sleep(.002)
                    row['negative_window']['seconds']=time.monotonic()-transition
                    need(row['negative_window']['seconds']<2,'entire held transition and helper reap stays bounded')
        except BaseException as error:failure=error
        finally:
            if case in ('indirect-held-zombie','rapid-normal-exit','controlled-birth-chain','controlled-frontier-chain','post-yield-indirect-exit') and row['ready'] is not None and not files['done'].exists():
                try:self.marker(files['done'])
                except BaseException as error:row['release_error']=error_record(error);failure=failure or error
            if case=='post-yield-indirect-exit' and row['ready'] is not None and not files['release_reap'].exists():
                try:self.marker(files['release_reap'])
                except BaseException as error:row['reap_release_error']=error_record(error);failure=failure or error
            try:
                if self.active is not None or self.pending_process is not None:self.close_active()
                else:row['cleanup']=dict(cleanup_complete=True,no_child_created=True)
            except BaseException as error:row['cleanup_error']=error_record(error);failure=failure or error
            row['end_monotonic']=time.monotonic();row['seconds']=row['end_monotonic']-row['start_monotonic']
            if row['seconds']>=20:failure=failure or TimeoutError('native case plus independent cleanup exceeds20s')
            try:
                if files['log'].exists():
                    row['log_pin']=shared.pin(files['log']);raw=files['log'].read_bytes()
                    need(len(raw)<4096,'bounded original helper stdout');row['stdout_text']=raw.decode()
            except BaseException as error:
                row['log_error']=error_record(error);failure=failure or error
            row['error']=None if failure is None else error_record(failure)
        if failure is not None:raise failure
        need(row['raw_status']==row['returncode']==0 and row['cleanup']['cleanup_complete'] is True,
             'actual command succeeded and independently closed')
        if case!='direct-raw-reap':
            row['helper_reap']=json.loads(row['stdout_text'],object_pairs_hook=diagnostic._unique_pairs)
        self.last_fd=0;self.sample();row['live_fd_after']=True
        return row


def execute(plan=None):
    previous=signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('original300s native qualification')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+300-time.monotonic()))
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S')
    need(all(os.environ.get(name)=='1' for name in shared.THREADS),'five single-thread environment values')
    saved,pp=shared.read(PLAN)
    if plan is not None:need(exact(plan,saved),'supplied plan must equal actual fixed saved plan')
    plan=saved;preparation,pin=shared.read(plan['preparation_pin']['path'])
    need(exact(pin,plan['preparation_pin']),'original actual preparation pin')
    validate_plan(plan,preparation);verify_sources(plan)
    recorded,rp=resources.read(plan['resource_pin']['path']);tool,tp=resources.read(plan['resource_tool_pin']['path'])
    need(exact(rp,plan['resource_pin']) and exact(tp,plan['resource_tool_pin']),'actual resource receipt pins')
    end=resources.previous.strict_terminal(tool,rp,resources.STATUS)
    resources.validate_collected(recorded)
    validate_resource_evidence(plan,recorded,end)
    owner=Owner(plan,preparation,pin);failure=None;claim=None;after=None
    try:
        owner.checkpoint(True)
        before=resources.collect(owner.check,owner_started=owner.started)
        need(exact(before['source_pins'],plan['source_pins']),'live405 source identity')
        claim=owner.publish(CLAIM,dict(schema='SPOT_AUDIT_BOUNDARY_NATIVE_CLAIM_V1',plan_pin=pp,
            owner_pid=os.getpid(),owner_started=owner.started,attempts=1,retries=0,
            source_closure_sha256=plan['source_closure_sha256'],**dict.fromkeys(FALSE_FIELDS,False)))
        for job in plan['jobs']:owner.run_case(job)
    except BaseException as error:failure=error
    finally:
        if owner.active is not None or owner.pending_process is not None:
            try:owner.close_active()
            except BaseException as error:failure=failure or error
        owner.finalizing=True
        try:
            owner.sample();verify_sources(plan,owner.check)
            after=resources.collect(owner.check,owner_started=owner.started)
            need(exact(after['source_pins'],plan['source_pins']),'all405 source bytes after native work')
        except BaseException as error:failure=failure or error
        result=dict(schema=SCHEMA,status=STATUS if failure is None else 'FAILED_AUDIT_BOUNDARY_NATIVE_NO_RETRY',
            failure=None if failure is None else error_record(failure),plan_pin=pp,claim_pin=claim,
            source_count=SOURCE_COUNT,source_pins=plan['source_pins'],source_closure_sha256=plan['source_closure_sha256'],
            limits=dict(LIMITS),caps=dict(CAPS),observer_policy=dict(observer.POLICY),
            observer_source_pin=plan['source_pins'][str(CHURN/'process_pending_observer.py')],
            tool_pins=preparation['tool_pins'],tool_aliases=preparation['tool_aliases'],
            owner_pid=os.getpid(),owner_started=owner.started,elapsed_seconds=time.monotonic()-owner.started,
            peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),commands=owner.commands,
            all_children_reaped=owner.active is None and owner.pending_process is None,
            resource_before_pin=rp,resource_after=after,zero_rss_fallback_used=False,
            group_cleanup_modified=False,qualification_is_not_full_build=True,budget=owner.facts(),
            **dict.fromkeys(FALSE_FIELDS,False))
        if failure is None:
            try:validate_qualification(result,owner.check)
            except BaseException as error:
                failure=error;result.update(status='FAILED_PENDING_BOUNDARY_NATIVE_NO_RETRY',failure=error_record(error))
        result_pin=owner.publish(RESULT,result)
        print(json.dumps(dict(status=result['status'],report_pin=result_pin,budget=owner.facts(),
            all_children_reaped=result['all_children_reaped'],transport_started=False),sort_keys=True),flush=True)
        owner.check();signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,previous)
    return 0 if failure is None else 1


if __name__=='__main__':raise SystemExit(execute())
