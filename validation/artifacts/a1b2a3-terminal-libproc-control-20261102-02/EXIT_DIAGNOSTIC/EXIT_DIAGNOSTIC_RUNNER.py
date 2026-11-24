"""Fixed-Python exit observations; no compiler, transport or production policy fix.

Holding a zombie is intentional and bounded. TASKALLINFO/kill0/FD refusals are
measurement data, never zero-RSS qualifications. Both child jobs use the frozen
ps sampler and raw-wait/group cleanup; only the short exit-observation window
delays raw waiting so that the kernel state can actually be measured.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import ctypes
import errno
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys

D = Path(__file__).resolve().parent
C = D.parent
ROOT = C.parents[2]
FROZEN = ROOT/'validation/artifacts/a1b2a3-terminal-build-20261102-01/LIBPROC_CANDIDATE'
sys.path[:0] = [str(FROZEN),str(FROZEN.parent),str(ROOT/'runtime/a1b2a3'),str(ROOT/'validation/axial_material')]
import prefix_forward_terminal_libproc_supervisor as s
import MONITOR_PROCESS_CANDIDATE as observed

shared = s.shared
need, exact = shared.need, shared.exact
Refusal = shared.Refusal
MIB = 2**20
BACKUP = ROOT/'validation/artifacts/a1b2a3-terminal-libproc-backup-20261102-02'
BACKUP_D = BACKUP/'EXIT_DIAGNOSTIC'
REBUILD = C/'REBUILD_CANDIDATE'
PLAN = D/'PLAN.json.gz'
CLAIM = D/'CLAIM.json.gz'
RESULT = D/'RESULT.json.gz'
SCHEMA = 'SPOT_LIBPROC_EXIT_DIAGNOSTIC_PLAN_V1'
STATUS = 'READY_DIAGNOSTIC_ONLY'
CASES = ('indirect-zombie','direct-zombie')
SOURCE_NAMES = ('EXIT_DIAGNOSTIC_RUNNER.py','TEST_EXIT_DIAGNOSTIC.py')
LIMITS = dict(host_seconds=300,work_seconds=290,rss_bytes=512*MIB,threads=1,
    child_seconds=20,diagnostic_bytes=512*1024,backup_bytes=256*1024)
CAPS = dict(fresh_bytes=9*2**30,source_bytes=591*MIB)
FALSE_FIELDS = ('compiler_started','transport_started','initialization_started','execution_admitted')
VALUE_FIELDS = ('projected_fresh_bytes','projected_source_bytes','projected_history_bytes',
                'projected_free_after_reserves_bytes')
CLEAN_STATUS = 'PASS_CLEAN_296_EXIT_DIAGNOSTIC_RESOURCES'
GATE_NAMES = {'fresh','source','history','free','output','control','log'}

# Every child waits at a barrier before exiting. The owner first measures the
# ordinary live tree, then releases a fixed exit-only transition. An indirect
# parent does not wait until explicitly released, and records its actual wait.
CHILD = '''import json,os,signal,sys,time
case,ready,exit_now,done=sys.argv[1:]
signal.alarm(17)
def barrier(path):
    while not os.path.exists(path): time.sleep(.01)
target=os.getpid()
if case=='indirect-zombie':
    target=os.fork()
    if target==0:
        barrier(exit_now)
        os._exit(0)
elif case!='direct-zombie': raise SystemExit(91)
value=dict(schema='SPOT_EXIT_DIAGNOSTIC_READY_V1',case=case,parent_pid=os.getpid(),target_pid=target,pgid=os.getpgrp())
with open(ready+'.part','x') as f:
    f.write(json.dumps(value,sort_keys=True)+'\\n');f.flush();os.fsync(f.fileno())
if os.path.exists(ready): raise SystemExit(92)
os.rename(ready+'.part',ready)
if case=='direct-zombie':
    barrier(exit_now)
    os._exit(0)
barrier(done)
pid,raw=os.waitpid(target,0)
print(json.dumps(dict(schema='SPOT_EXIT_DIAGNOSTIC_CHILD_REAP_V1',parent_pid=os.getpid(),pid=pid,raw_status=raw,returncode=os.waitstatus_to_exitcode(raw)),sort_keys=True),flush=True)
raise SystemExit(0 if pid==target and raw==0 else 93)
'''


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def canonical(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def paths(case):
    need(case in CASES,'fixed diagnostic case')
    return {name:D/(case+'.'+name) for name in ('ready','exit','done','log')}


def expected_jobs(python):
    need(type(python) is str and Path(python).is_absolute(),'fixed absolute Python alias')
    return [dict(case=case,argv=[python,'-B','-s','-S','-c',CHILD,case,
        str(paths(case)['ready']),str(paths(case)['exit']),str(paths(case)['done'])],
        cwd=str(D),timeout_seconds=20) for case in CASES]


def plan_template(*,preparation,preparation_pin,clean_resource_pin,clean_resource_tool_pin,
                  source_pins,resource_values,filesystem_free_bytes,retained_paths,
                  baseline_backup_bytes,authorization_statement):
    """Pure template; no claim, root creation, qualification or child launch."""
    value = dict(schema=SCHEMA,status=STATUS,scope=str(D),limits=dict(LIMITS),caps=dict(CAPS),
        source_pins=source_pins,source_closure_sha256=sha(source_pins),source_count=298,
        preparation_pin=preparation_pin,clean_resource_pin=clean_resource_pin,
        clean_resource_tool_pin=clean_resource_tool_pin,resource_values=resource_values,
        filesystem_free_bytes=filesystem_free_bytes,retained_paths=retained_paths,
        baseline_backup_bytes=baseline_backup_bytes,cases=list(CASES),
        jobs=expected_jobs(preparation['tool_aliases']['python']),diagnostic_authorized=True,
        authorization_statement=authorization_statement,**dict.fromkeys(FALSE_FIELDS,False))
    validate_plan(value,preparation)
    return value


def validate_plan(value,preparation):
    keys={'schema','status','scope','limits','caps','source_pins','source_closure_sha256','source_count',
        'preparation_pin','clean_resource_pin','clean_resource_tool_pin','resource_values','filesystem_free_bytes',
        'retained_paths','baseline_backup_bytes','cases','jobs','diagnostic_authorized','authorization_statement',*FALSE_FIELDS}
    need(type(value) is dict and set(value)==keys and value['schema']==SCHEMA and value['status']==STATUS
         and value['scope']==str(D),'exact independent exit diagnostic plan')
    need(exact(value['limits'],LIMITS) and exact(value['caps'],CAPS) and value['diagnostic_authorized'] is True
         and type(value['authorization_statement']) is str and value['authorization_statement'].strip()
         and all(value[k] is False for k in FALSE_FIELDS),'bounded diagnostic-only authority')
    s.validate_scope(preparation)
    old=preparation['source_pins'];pins=value['source_pins'];added={str(D/n) for n in SOURCE_NAMES}
    need(type(pins) is dict and len(pins)==value['source_count']==298 and set(pins)==set(old)|added
         and all(exact(pins[n],p) for n,p in old.items()) and all(n==p.get('path') for n,p in pins.items())
         and value['source_closure_sha256']==sha(pins),'frozen296 plus only two declared diagnostic sources')
    for name in added:
        p=pins[name]
        need(set(p)=={'path','size_bytes','sha256','identity'} and type(p['size_bytes']) is int and p['size_bytes']>=0
             and type(p['sha256']) is str and len(p['sha256'])==64 and all(c in '0123456789abcdef' for c in p['sha256'])
             and type(p['identity']) is list and len(p['identity'])==7,'full identity of each new diagnostic source')
    need(value['preparation_pin']['path']==str(C/'PREPARATION_BUILD.json.gz') and
         value['clean_resource_pin']['path']==str(D/'CLEAN_296_RESOURCES.json.gz') and
         value['clean_resource_tool_pin']['path']==str(D/'CLEAN_296_RESOURCES_TOOL_RETURN.json'),
         'fixed original preparation and independently cleaned resource evidence')
    need(exact(value['cases'],list(CASES)) and exact(value['jobs'],expected_jobs(preparation['tool_aliases']['python'])),
         'only two literal fixed-Python jobs, no compiler or transport')
    need(type(value['resource_values']) is dict and all(type(value['resource_values'].get(k)) is int
         and value['resource_values'][k]>=0 for k in VALUE_FIELDS),'complete inherited budget values')
    v=value['resource_values']
    need(v[VALUE_FIELDS[0]]<CAPS['fresh_bytes'] and v[VALUE_FIELDS[1]]<CAPS['source_bytes']
         and v[VALUE_FIELDS[2]]<96*2**30 and v[VALUE_FIELDS[3]]>=8*2**30,'unchanged complete resource gates')
    need(type(value['filesystem_free_bytes']) is int and value['filesystem_free_bytes']>=0
         and type(value['baseline_backup_bytes']) is int and 0<=value['baseline_backup_bytes']<4*MIB,
         'actual free and retained backup observations')
    need(type(value['retained_paths']) is dict and set(value['retained_paths'])=={'export','build','candidate','control','backup'},
         'all active roles plus complete backup retained')
    return value


def _identity(info):
    return [info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns]


def tree_state(root,check=lambda:None,*,exclude=()):
    """Freeze old descendants; only declared D/R roots may alter parent mtime."""
    root=Path(root)
    if not os.path.lexists(root):return dict(state='ABSENT',path=str(root))
    info=root.lstat();need(stat.S_ISDIR(info.st_mode) and root.resolve()==root,'ordinary canonical retained root')
    rows=[];total=0
    def failed(error):raise error
    for folder,dirs,files in os.walk(root,followlinks=False,onerror=failed):
        check();folder=Path(folder)
        for name in tuple(dirs):
            path=folder/name;row=path.lstat();need(stat.S_ISDIR(row.st_mode),'retained directory alias')
            if path in exclude:dirs.remove(name)
            else:rows.append([str(path.relative_to(root)),*_identity(row)])
        for name in files:
            path=folder/name;row=path.lstat()
            need(stat.S_ISREG(row.st_mode) and row.st_nlink==1,'ordinary retained single-link file')
            total+=row.st_size;rows.append([str(path.relative_to(root)),*_identity(row)])
    return dict(state='PRESENT',path=str(root),root_identity=[info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid],
        entries=len(rows),bytes=total,metadata_sha256=sha(sorted(rows)))


def retention_snapshot(check=lambda:None):
    values={role:tree_state(path,check,exclude=(D,REBUILD) if role=='control' else ()) for role,path in s.PATHS.items()}
    values['backup']=tree_state(BACKUP,check,exclude=(BACKUP_D,))
    return values


def actual_size(root,check=lambda:None):
    value=tree_state(root,check)
    return value.get('bytes',0)


def strict_tool(tool):
    need(type(tool) is dict and type(tool.get('calls')) is list and bool(tool['calls']),'actual clean tool returns')
    calls=tool['calls'];row=calls[-1]
    need(all(type(part) is dict and type(part.get('output')) is str for part in calls),'literal actual output chunks')
    need(all(part.get('exit_code') is None and type(part.get('session_id')) is int for part in calls[:-1]),
         'only pending actual calls precede terminal')
    need(len({part['session_id'] for part in calls[:-1]})<=1,'one actual execution session')
    need(type(row.get('exit_code')) is int and row['exit_code']==0 and not row.get('session_id')
         and type(row.get('output')) is str,'completed clean tool exit')
    return json.loads(''.join(part['output'] for part in calls),object_pairs_hook=_unique_pairs,
                      parse_constant=lambda value:(_ for _ in ()).throw(Refusal('nonfinite tool JSON')))


def _unique_pairs(pairs):
    value={}
    for key,item in pairs:need(key not in value,'duplicate JSON key');value[key]=item
    return value


def validate_clean(plan,preparation,report,tool):
    end=strict_tool(tool)
    need(end.get('status')==CLEAN_STATUS and exact(end.get('report_pin'),plan['clean_resource_pin']),
         'actual independently completed clean296 resource receipt')
    need(report.get('source_count')==296 and report.get('root_count')==225 and
         exact(report.get('source_pins'),preparation['source_pins']) and
         exact(report['forecast']['values'],plan['resource_values']) and
         set(report['forecast']['gates'])==GATE_NAMES and
         all(v is True for v in report['forecast']['gates'].values()) and
         report['filesystem_free_bytes']==plan['filesystem_free_bytes'],'complete clean296/225 ledger')
    for facts in (report['budget'],end['budget']):
        need(finite(facts.get('elapsed_seconds')) and 0<=facts['elapsed_seconds']<300
             and type(facts.get('peak_rss_bytes')) is int and 0<facts['peak_rss_bytes']<512*MIB,
             'clean resource and terminal bounded budget')
    need(end['budget']['elapsed_seconds']>=report['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes']>=report['budget']['peak_rss_bytes'],'actual terminal covers clean report')


def error_record(error):
    return dict(type=type(error).__name__,message=str(error),errno=getattr(error,'errno',None))


def capture(label,operation,check=lambda:None):
    row=dict(api=label,started_monotonic=time.monotonic())
    try:row.update(ok=True,value=operation(),error=None)
    except TimeoutError:raise
    except Exception as error:row.update(ok=False,value=None,error=error_record(error))
    row['finished_monotonic']=time.monotonic();check();return row


def bsd_read(lib,pid):
    data=observed.BSDInfo();size=ctypes.sizeof(data)
    need(size==136,'exact Darwin BSDINFO ABI')
    ctypes.set_errno(0);got=lib.proc_pidinfo(pid,3,0,ctypes.byref(data),size);error=ctypes.get_errno()
    fields={name:(getattr(data,name).hex() if isinstance(getattr(data,name),bytes) else int(getattr(data,name)))
            for name,_ in data._fields_}
    return dict(api='proc_pidinfo',flavor=3,pid=pid,requested_bytes=size,returned_bytes=got,errno=error,
                raw_hex=ctypes.string_at(ctypes.byref(data),size).hex(),fields=fields)


def bsd_identity(value,pid):
    need(type(value) is dict and value.get('requested_bytes')==136 and type(value.get('returned_bytes')) is int
         and value['returned_bytes']==136 and value.get('errno')==0,'complete BSDINFO136 result')
    f=value['fields']
    need(f['pid']==pid and all(type(f[k]) is int for k in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec','status')),
         'literal BSD process identity')
    return tuple(f[k] for k in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec'))


class RecordingFunction:
    def __init__(self,function,records):self.function,self.records=function,records
    def __call__(self,pid,flavor,arg,buffer,size):
        need(flavor==2 and size==232,'only measured TASKALLINFO232')
        got=self.function(pid,flavor,arg,buffer,size);error=ctypes.get_errno()
        self.records.append(dict(api='proc_pidinfo',pid=pid,flavor=flavor,requested_bytes=size,
            returned_bytes=got,errno=error,raw_hex=ctypes.string_at(buffer,size).hex()))
        ctypes.set_errno(error);return got


def task_observation(lib,pid,check=lambda:None):
    records=[]
    proxy=type('RecordedLibrary',(),{})()
    proxy.proc_pidinfo=RecordingFunction(lib.proc_pidinfo,records)
    proxy.proc_listpids=lib.proc_listpids
    api=observed.NativeAPI(library=proxy)
    result=capture('frozen_NativeAPI.task_info',lambda:api.task_info(pid),check)
    result['raw_calls']=records
    return result


def validate_measurement(value,*,pid,identity):
    order=['bsd_before','task','kill0','ps','fd','bsd_after']
    need(value.get('sequence')==order,'literal complete measurement order')
    previous=None
    for name in order:
        row=value[name];a,b=row['started_monotonic'],row['finished_monotonic']
        need(finite(a) and finite(b) and a<=b and (previous is None or previous<=a),'ordered finite API observation clock')
        need(type(row['ok']) is bool and (row['error'] is None if row['ok'] else type(row['error']) is dict),
             'original API success or precise refusal retained')
        previous=b
    before=value['bsd_before']['value'];after=value['bsd_after']['value']
    need(value['bsd_before']['ok'] and value['bsd_after']['ok'] and
         bsd_identity(before,pid)==bsd_identity(after,pid)==tuple(identity) and
         before['fields']['status']==after['fields']['status']==5,'same PID/start held zombie at both boundaries')
    rows=value['ps']['value'] if value['ps']['ok'] else []
    need(len(rows)==1 and tuple(rows[0][:3])==tuple(identity[:3]) and type(rows[0][3]) is int and rows[0][3]>=0,
         'one actual same-PID ps RSS row within held-zombie window')
    need(value['kill0']['ok'] is True,'actual kill0 still sees this held zombie')
    task=value['task'];fd=value['fd']
    calls=task.get('raw_calls')
    need(type(calls) is list and len(calls)==1 and calls[0].get('api')=='proc_pidinfo'
         and calls[0].get('pid')==pid and calls[0].get('flavor')==2 and calls[0].get('requested_bytes')==232
         and type(calls[0].get('returned_bytes')) is int and type(calls[0].get('errno')) is int
         and type(calls[0].get('raw_hex')) is str and len(calls[0]['raw_hex'])==464,
         'one literal raw TASKALLINFO232 syscall observation')
    reproduced=not task['ok'] and task['error']['errno']==errno.ESRCH and calls[0]['errno']==errno.ESRCH and calls[0]['returned_bytes']<=0
    return dict(held_zombie_confirmed=True,task_esrch_with_existing_pid=reproduced,
        task_read_succeeded=task['ok'],fd_read_succeeded=fd['ok'],ps_rss_kib=rows[0][3],
        measurement_complete=True,production_adapter_admitted=False,zero_rss_fallback_validated=False,
        policy_changed=False,compiler_started=False,transport_started=False)


class Owner(s.Supervisor):
    def __init__(self,plan,preparation,preparation_pin):
        super().__init__(preparation,preparation_pin,started=STARTED)
        self.plan=plan;self.operation='exit-diagnostic';self.measurements=[]

    def table(self,deadline=None):
        return shared.Supervisor.table(self,deadline)

    def sample(self):
        return shared.Supervisor.sample(self)

    def checkpoint(self,force=False):
        super().checkpoint(force)
        need(self.usage['control']['bytes']+self.unlinked<5*MIB-128*1024,'complete control, including D and R, keeps original reserve')
        need(actual_size(D,self.check)+self.unlinked<LIMITS['diagnostic_bytes']-64*1024,
             'all diagnostic source/plan/log/FD plus final64KiB within512KiB')
        backup=actual_size(BACKUP,self.check)
        need(backup<4*MIB and backup-self.plan['baseline_backup_bytes']<256*1024,'full backup plus diagnostic delta')
        fs=os.statvfs(ROOT);free=fs.f_bavail*fs.f_frsize
        need(self.plan['resource_values'][VALUE_FIELDS[3]]+free-self.plan['filesystem_free_bytes']>=8*2**30,
             'complete retained-reserve actual free floor')

    def publish(self,path,value):
        path=Path(path);need(path.parent==D and not os.path.lexists(path),'exclusive diagnostic evidence')
        self.checkpoint(force=True);raw=gzip.compress(canonical(value),mtime=0)
        need(actual_size(D,self.check)+self.unlinked+len(raw)<512*1024 and
             self.usage['control']['bytes']+self.unlinked+len(raw)<5*MIB-128*1024,'full final publication budget')
        with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        self.check();return shared.pin(path)

    def marker(self,path):
        need(path.parent==D and not os.path.lexists(path),'one new fixed diagnostic marker')
        self.checkpoint()
        with path.open('xb') as stream:stream.write(b'1\n');stream.flush();os.fsync(stream.fileno())

    def rss_only_transition(self):
        # No raw wait here: a direct child must remain unreaped long enough to
        # observe its kernel status. This fixed exit-only window is <=2s and
        # follows a full live FD sample; it grants no production qualification.
        self.check();rows=shared.select_owned(self.table(),os.getpid(),self.active_pgid)
        rss=sum(row[3]*1024 for row in rows)
        if rss>self.sampled_peak:self.sampled_peak,self.peak_rows=rss,rows
        need(self.sampled_peak<512*MIB,'complete ps RSS including exit-observation window')
        self.checkpoint();return rows

    def observe(self,lib,pid,identity):
        value=dict(pid=pid,identity=list(identity),sequence=[])
        self.measurements.append(value)
        def add(key,operation):
            value['sequence'].append(key);value[key]=capture(key,operation,self.check)
        add('bsd_before',lambda:bsd_read(lib,pid))
        value['sequence'].append('task');value['task']=task_observation(lib,pid,self.check)
        add('kill0',lambda:os.kill(pid,0))
        add('ps',lambda:[row for row in self.rss_only_transition() if row[0]==pid])
        add('fd',lambda:shared.owned_open_unlinked([pid],self.check))
        add('bsd_after',lambda:bsd_read(lib,pid))
        value['qualification']=validate_measurement(value,pid=pid,identity=identity)
        return value

    def run_case(self,job,lib):
        case=job['case'];fixed=expected_jobs(self.tool_aliases['python'])[CASES.index(case)]
        need(exact(job,fixed) and self.active is None and self.pending_process is None,'literal once-only child job')
        files=paths(case)
        need(all(not os.path.lexists(path) for path in files.values()),'fresh diagnostic case evidence')
        self.verify_tool('python');self.verify_tool('ps');self.sample()
        env=dict(os.environ,TMPDIR=str(D),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
        env.update({name:'1' for name in shared.THREADS})
        row=dict(case=case,argv=job['argv'],cwd=str(D),owner_pid=os.getpid(),owner_started=self.started,
            start_monotonic=time.monotonic(),timeout_seconds=20,launch_attempts=0,pid=None,
            returncode=None,raw_status=None,exit_status_observed=False,cleanup=None,error=None,
            measurement=None,ready=None)
        self.commands.append(row);self.active_row=row;self.cleanup_deadline=None;failure=None;mask=None
        def child_limits():
            if mask is not None:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
            resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024,64*1024))
        try:
            with files['log'].open('xb') as stream:
                with shared.blocked_alarm() as mask:
                    row['launch_attempts']=1
                    child=subprocess.Popen(job['argv'],cwd=D,env=env,stdin=subprocess.DEVNULL,
                        stdout=stream,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limits)
                    self.pending_process=child;row['pid']=child.pid;self.active_pgid=child.pid
                    self.active=shared.reaping.OwnedChild(child,'exit-diagnostic')
                need(self.active.ownership_valid,'independent owned direct child')
                deadline=min(self.deadline-10,row['start_monotonic']+18)
                while not files['ready'].exists():
                    need(time.monotonic()<deadline,'fixed child readiness deadline')
                    self.sample();time.sleep(.01)
                ready,rp=shared.read(files['ready'],bound=4096);row.update(ready=ready,ready_pin=rp)
                need(set(ready)=={'schema','case','parent_pid','target_pid','pgid'} and
                     ready['schema']=='SPOT_EXIT_DIAGNOSTIC_READY_V1' and ready['case']==case and
                     ready['parent_pid']==ready['pgid']==child.pid and type(ready['target_pid']) is int
                     and ready['target_pid']>1,'fixed helper-owned target PID')
                target=ready['target_pid']
                need((target==child.pid) is (case=='direct-zombie'),'direct/indirect PID relationship')
                initial=bsd_read(lib,target);row['live_bsd']=initial;identity=bsd_identity(initial,target)
                expected_parent=os.getpid() if case=='direct-zombie' else child.pid
                need(identity[1:5]==(expected_parent,child.pid,os.geteuid(),os.getuid()),'actual direct or helper-owned child identity')
                self.sample();self.marker(files['exit']);transition=time.monotonic()
                limit=min(deadline,transition+2);samples=0
                while True:
                    need(time.monotonic()<limit,'bounded exit-only zombie transition')
                    self.rss_only_transition();last=bsd_read(lib,target);samples+=1
                    row['transition_last_bsd']=last
                    need(bsd_identity(last,target)==identity,'same PID/start across exit transition')
                    if last['fields']['status']==5:break
                    time.sleep(.01)
                need(time.monotonic()<limit,'complete exit-only observation transition within2s')
                row['transition']=dict(seconds=time.monotonic()-transition,samples=samples,
                    raw_wait_deliberately_delayed=True,production_qualification=False)
                row['measurement']=self.observe(lib,target,identity)
                need(time.monotonic()<limit,'complete held-zombie API observations within2s')
                if case=='indirect-zombie':self.marker(files['done'])
                while not self.active.poll('exit_diagnostic_final_raw_wait')['reaped']:
                    need(time.monotonic()<deadline,'complete fixed child deadline before cleanup')
                    self.sample();time.sleep(.01)
        except BaseException as error:failure=error
        finally:
            # Release a live indirect parent first, so it can preserve its own
            # child's real waitpid receipt even if observation was refused.
            if case=='indirect-zombie' and row['ready'] is not None and not files['done'].exists():
                try:self.marker(files['done'])
                except BaseException as error:row['release_error']=error_record(error);failure=failure or error
            try:
                if self.active is not None or self.pending_process is not None:self.close_active()
                else:row['cleanup']=dict(cleanup_complete=True,no_child_created=True)
            except BaseException as error:row['cleanup_error']=error_record(error);failure=failure or error
            row['end_monotonic']=time.monotonic();row['seconds']=row['end_monotonic']-row['start_monotonic']
            if row['seconds']>=20:failure=failure or TimeoutError('complete child and independent cleanup exceed20s')
            row['error']=None if failure is None else error_record(failure)
            if files['log'].exists():row['log_pin']=shared.pin(files['log'])
        if failure is not None:raise failure
        need(row['raw_status']==row['returncode']==0 and row['exit_status_observed'] is True
             and row['cleanup']['cleanup_complete'] is True,'original independent zero raw exit and group closure')
        if case=='indirect-zombie':
            raw=files['log'].read_bytes();need(len(raw)<4096,'bounded helper raw wait receipt')
            reap=json.loads(raw,object_pairs_hook=_unique_pairs);row['helper_reap']=reap
            need(set(reap)=={'schema','parent_pid','pid','raw_status','returncode'} and
                 reap['schema']=='SPOT_EXIT_DIAGNOSTIC_CHILD_REAP_V1' and reap['parent_pid']==row['pid'] and
                 reap['pid']==row['ready']['target_pid'] and type(reap['raw_status']) is int and
                 reap['raw_status']==reap['returncode']==0,'indirect helper independently reaped its exact target')
        self.sample();return row


def verify_sources(plan):
    for pin in plan['source_pins'].values():shared.verify(pin)
    for module in tuple(sys.modules.values()):
        name=getattr(module,'__file__',None)
        if name:
            path=Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix=='.py':
                need(str(path) in plan['source_pins'],'undeclared diagnostic project import: '+str(path))


def execute():
    previous=signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('original300s Host deadline')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+300-time.monotonic()))
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S')
    need(all(os.environ.get(name)=='1' for name in shared.THREADS),'single-thread environment')
    plan,pp=shared.read(PLAN);prep,pin=shared.read(plan['preparation_pin']['path'])
    need(exact(pin,plan['preparation_pin']),'actual old preparation identity');validate_plan(plan,prep)
    report,rp=shared.read(plan['clean_resource_pin']['path']);tool,tp=shared.read(plan['clean_resource_tool_pin']['path'])
    need(exact(rp,plan['clean_resource_pin']) and exact(tp,plan['clean_resource_tool_pin']),'actual clean receipt identities')
    validate_clean(plan,prep,report,tool);verify_sources(plan)
    need(exact(retention_snapshot(),plan['retained_paths']),'all retained old artifacts before diagnostics')
    owner=Owner(plan,prep,pin);failure=None;claim=None
    try:
        owner.check();owner.checkpoint(force=True)
        claim=owner.publish(CLAIM,dict(schema='SPOT_LIBPROC_EXIT_DIAGNOSTIC_CLAIM_V1',plan_pin=pp,
            owner_pid=os.getpid(),owner_started=owner.started,attempts=1,retries=0,
            source_closure_sha256=plan['source_closure_sha256'],**dict.fromkeys(FALSE_FIELDS,False)))
        lib=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
        lib.proc_pidinfo.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_int)
        lib.proc_pidinfo.restype=ctypes.c_int
        for job in plan['jobs']:owner.run_case(job,lib)
    except BaseException as error:failure=error
    finally:
        if owner.active is not None or owner.pending_process is not None:
            try:owner.close_active()
            except BaseException as error:failure=failure or error
        owner.finalizing=True
        try:
            owner.sample();verify_sources(plan)
            need(exact(retention_snapshot(owner.check),plan['retained_paths']),'all retained artifacts and failures unchanged')
        except BaseException as error:failure=failure or error
        result=dict(schema='SPOT_LIBPROC_EXIT_DIAGNOSTIC_RESULT_V1',
            status='PASS_MEASUREMENTS_ONLY_NOT_PRODUCTION_ADMISSION' if failure is None else 'FAILED_DIAGNOSTIC_NO_RETRY',
            failure=None if failure is None else error_record(failure),plan_pin=pp,claim_pin=claim,
            source_count=298,source_closure_sha256=plan['source_closure_sha256'],limits=LIMITS,caps=CAPS,
            owner_pid=os.getpid(),owner_started=owner.started,elapsed_seconds=time.monotonic()-owner.started,
            peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),
            sampled_tree_peak_bytes=owner.sampled_peak,conservative_hwm_sum_bytes=owner.conservative_peak,
            peak_open_unlinked_bytes=owner.peak_unlinked,commands=owner.commands,measurements=owner.measurements,
            all_children_reaped=owner.active is None and owner.pending_process is None,
            production_adapter_admitted=False,zero_rss_fallback_validated=False,policy_changed=False,
            **dict.fromkeys(FALSE_FIELDS,False))
        result_pin=owner.publish(RESULT,result)
        print(json.dumps(dict(status=result['status'],report_pin=result_pin,elapsed_seconds=time.monotonic()-owner.started,
            peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),all_children_reaped=result['all_children_reaped'],
            production_adapter_admitted=False,transport_started=False),sort_keys=True),flush=True)
        owner.check();signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,previous)
    return 0 if failure is None else 1


if __name__=='__main__':raise SystemExit(execute())
