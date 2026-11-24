"""Bounded observation/one-object ABBA study; no full build or transport entry."""
from __future__ import annotations
import time
STARTED=time.monotonic()
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys

C=Path(__file__).resolve().parent
ROOT=C.parents[2]
sys.path[:0]=[str(C),str(ROOT/'runtime/a1b2a3'),str(ROOT/'validation/axial_material')]
import MONITOR_PROCESS_CANDIDATE as candidate
import prefix_forward_terminal_supervisor as terminal
shared=terminal.shared
need=shared.need
MIB=2**20
PLAN=C/'MONITOR_STUDY_V2_PLAN.json.gz'
RESULT=C/'MONITOR_STUDY_V2_RESULT.json.gz'
CLAIM=C/'MONITOR_STUDY_V2_CLAIM.json.gz'
WORK=C/'MONITOR_V2_WORK'
SOURCES=('MONITOR_PROCESS_CANDIDATE.py','TEST_MONITOR_PROCESS_CANDIDATE.py','MONITOR_STUDY_RUNNER.py',
         'MONITOR_STUDY_RUNNER_V2.py','TEST_MONITOR_STUDY_V2.py')
LIMITS=dict(host_seconds=300,work_seconds=290,rss_bytes=512*MIB,threads=1,child_seconds=20,
            study_control_bytes=3*MIB,study_backup_bytes=MIB)


def tree_digest(root,check):
    rows=[]
    for directory,dirs,files in os.walk(root,followlinks=False):
        check()
        for name in dirs:
            need(stat.S_ISDIR((Path(directory)/name).lstat().st_mode),'ordinary retained directory')
        for name in files:
            path=Path(directory)/name;pin=shared.pin(path)
            rows.append((str(path.relative_to(root)),pin))
    return dict(files=len(rows),bytes=sum(p['size_bytes'] for _,p in rows),
        sha256=hashlib.sha256(shared.raw_json(sorted(rows))).hexdigest())


def publish(path,value,check=lambda:None):
    check()
    need(path.parent==C and not path.exists(),'exclusive study evidence')
    data=gzip.compress(shared.raw_json(value),mtime=0)
    need(sum(p.stat().st_size for p in C.rglob('*') if p.is_file())+len(data)<5*MIB-128*1024,
         'complete control keeps final128KiB reserve')
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    check()
    return shared.pin(path)



def compare_row_snapshots(current,prior,owner_pid):
    need(type(owner_pid) is int and owner_pid>0,'exact current owner')
    mappings=[]
    for rows in (current,prior):
        need(type(rows) is list and rows,'complete stable observation')
        mapped={}
        for row in rows:
            need(type(row) in (list,tuple) and len(row)==4 and
                 all(type(x) is int and x>=0 for x in row) and row[0]>0 and row[2]>0 and
                 row[0] not in mapped,'unique numeric current rows')
            mapped[row[0]]=row
        need(owner_pid in mapped,'owner included')
        mappings.append(mapped)
    new,old=mappings
    need(set(new)==set(old),'ps/native complete stable PID sets agree')
    for pid,row in new.items():
        need(tuple(row[1:3])==tuple(old[pid][1:3]),'stable PPID/PGID agree')
        tolerance=4*MIB if pid==owner_pid else 256*1024
        need(abs(row[3]-old[pid][3])*1024<=tolerance,'bounded timing-only RSS variation')


class Owner(terminal.Supervisor):
    def __init__(self,plan):
        super().__init__(plan['preparation'],plan['preparation_pin'],started=STARTED)
        self.study=plan;self.mode='A';self.sampling=False;self.backend=None
        self.observations=[];self.native_observations=0;self.native_metrics={}
        self.operation='study';self.boundary_comparison=[]

    def checkpoint(self,force=False):
        self.check();now=time.monotonic()
        if force or now-self.last_scan>=.25:
            with shared.measure(self,'owned_tree_scan'):self.usage=terminal.scan_owned()
            self.last_scan=now
            for kind,row in self.usage.items():
                previous=self.peak_usage.setdefault(kind,dict(bytes=0,source_bytes=0))
                for key in previous:previous[key]=max(previous[key],row[key])
        for kind,row in self.usage.items():
            unlinked=self.unlinked if kind=='control' else 0
            reserve=128*1024 if kind=='control' else 0
            need(row['bytes']+unlinked<terminal.ENVELOPES[kind]-reserve,'complete physical envelope '+kind)
            need(row['source_bytes']+unlinked<terminal.SOURCE_ENVELOPES[kind],'complete source envelope '+kind)
        need(self.usage['control']['bytes']+self.unlinked-self.study['baseline_control_bytes']<3*MIB,
             'all auxiliary source/object/log/temp/unlinked bytes within3MiB')
        fs=os.statvfs(ROOT)
        adjusted=self.study['free_after_reserves_bytes']+(fs.f_bavail*fs.f_frsize-self.study['filesystem_free_bytes'])
        need(adjusted>=8*2**30,'complete retained-reserve free floor')

    def raw_gone(self,pid):
        need(self.active is not None and self.active.pid==pid,'only actual direct child wait')
        return self.active.poll('native_observer_disappearance')

    def native_table(self):
        begin=time.monotonic()
        value=self.backend.snapshot(os.getpid(),self.active_pgid,
            self.active.pid if self.active is not None else None,self.raw_gone)
        if value['rss_bytes']>self.sampled_peak:
            self.sampled_peak=value['rss_bytes'];self.peak_rows=value['charged_rss_rows']
        need(self.sampled_peak<512*MIB,'complete repeated-observation peak remains charged')
        self.native_observations+=1
        for key,number in value['metrics'].items():
            if type(number) in (int,float):self.native_metrics[key]=self.native_metrics.get(key,0)+number
        row=self.metrics.setdefault('native_process_table',dict(calls=0,wall_seconds=0.))
        row['calls']+=1;row['wall_seconds']+=time.monotonic()-begin
        need(len(self.observations)<8192,'bounded full observation evidence')
        self.observations.append(value)
        return value['rows']

    def table(self,deadline=None):
        if self.sampling and self.mode=='B':return self.native_table()
        return super().table(deadline)

    def sample(self):
        self.sampling=True
        try:return super().sample()
        finally:self.sampling=False

    # group(), close_active(), raw waiting, FD scans, check() and all original
    # independent cleanup remain inherited. The native adapter is sample-only.

    def compare_stable(self):
        # A distinct backend avoids reusing a PID seen in another child job.
        self.backend=candidate.Backend(self.check)
        for index in range(8):
            for mode in ('A','B','B','A'):
                self.check();before=time.monotonic()
                if mode=='A':
                    rows=shared.select_owned(super().table(),os.getpid(),self.active_pgid)
                    live=[]
                    for row in rows:
                        try:os.kill(row[0],0)
                        except ProcessLookupError:continue
                        live.append(row)
                    rows=live
                else:rows=self.native_table()
                ids={row[0] for row in rows}
                need(len(ids)==4,'stable manufactured three-generation tree plus owner')
                self.boundary_comparison.append(dict(sequence=index,mode=mode,rows=rows,
                    wall_seconds=time.monotonic()-before))
                if len(self.boundary_comparison)>1:
                    prior=self.boundary_comparison[-2]['rows']
                    compare_row_snapshots(rows,prior,os.getpid())
                self.checkpoint()

    def run_job(self,label,argv,mode,*,stable=False):
        need(self.active is None and self.pending_process is None,'prior child independently closed')
        need(mode in ('A','B') and Path(label).name==label,'exact ABBA mode/label')
        self.mode=mode;self.backend=candidate.Backend(self.check)
        role='python' if stable else 'fc';self.verify_tool(role)
        need(argv[0]==self.tool_aliases[role],'fixed pinned child tool')
        env=dict(os.environ);env.update(self.study['child_environment']);env['TMPDIR']=str(WORK)
        need(all(env.get(name)=='1' for name in shared.THREADS),'one numerical thread')
        log=C/(label+'.log');need(not log.exists(),'new exact child log')
        self.checkpoint(force=True);row_cpu=shared.cpu_usage();metrics={k:dict(v) for k,v in self.metrics.items()}
        row=dict(label=label,mode=mode,argv=argv,cwd=str(C),owner_pid=os.getpid(),owner_started=self.started,
            start_monotonic=time.monotonic(),timeout_seconds=20,launch_attempts=0,returncode=None,raw_status=None,
            exit_status_observed=False,cleanup=None,error=None)
        self.commands.append(row);self.active_row=row;self.cleanup_deadline=None
        failure=None;mask=None
        def child_limits():
            if mask is not None:signal.pthread_sigmask(signal.SIG_SETMASK,mask)
            resource.setrlimit(resource.RLIMIT_CPU,(20,20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            resource.setrlimit(resource.RLIMIT_FSIZE,(2*MIB,2*MIB))
        try:
            with log.open('xb') as stream:
                with shared.blocked_alarm() as mask:
                    row['launch_attempts']=1
                    process=subprocess.Popen(argv,cwd=C,env=env,stdin=subprocess.DEVNULL,stdout=stream,
                        stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limits)
                    self.pending_process=process;row['pid']=process.pid;self.active_pgid=process.pid
                    self.active=shared.reaping.OwnedChild(process,'monitor-study')
                need(self.active.ownership_valid,'isolated owned child')
                compared=False
                while True:
                    observed=self.active.poll('study_monitor')
                    if observed['reaped']:break
                    need(observed['state']=='RUNNING','real child status required')
                    self.sample()
                    elapsed=time.monotonic()-row['start_monotonic']
                    if stable and not compared and elapsed>.25:
                        self.compare_stable();compared=True
                    need(time.monotonic()-row['start_monotonic']<20,'child20s including cleanup')
                    time.sleep(.05)
                if stable:need(compared,'stable comparison completed')
        except BaseException as error:failure=error
        finally:
            try:self.close_active()
            except BaseException as error:failure=failure or error;row['cleanup_error']=shared.error_record(error)
            row['end_monotonic']=time.monotonic();row['seconds']=row['end_monotonic']-row['start_monotonic']
            row['log']=shared.pin(log) if log.exists() else None
            row['cpu_usage']=shared.cpu_delta(shared.cpu_usage(),row_cpu)
            row['supervision_metrics']=shared.metric_delta(self.metrics,metrics)
            row['error']=shared.error_record(failure) if failure is not None else None
        if failure is not None:raise failure
        need(row['seconds']<20 and row['returncode']==0 and row['raw_status']==0 and
             row['exit_status_observed'] and row['cleanup']['cleanup_complete'] and
             not row.get('cleanup_helper_error'),'actual raw exit, original independent reap, complete20s')
        self.checkpoint(force=True);return row


def execute():
    plan,pp=shared.read(PLAN);need(plan['schema']=='SPOT_TERMINAL_MONITOR_STUDY_PLAN_V1','fixed study plan')
    need(shared.exact(plan['limits'],LIMITS) and plan['source_count']==287 and
         len(plan['source_pins'])==287 and plan['transport_started'] is False and
         plan['full_build_authorized'] is False,'only bounded monitor/object comparison')
    owner=Owner(plan);failure=None;objects=[];old_trees={}
    def alarm(*args):raise TimeoutError('original300s monitor study clock')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+300-time.monotonic()))
    try:
        scope,scope_pin=shared.read(C/'MONITOR_SCOPE_V2.json.gz')
        need(shared.exact(scope_pin,plan['scope_pin']) and
             scope['status']=='PASS_CORRECTED_COMPARISON_WITHIN_EXISTING_CAPS', 'actual complete prior resource scope')
        old_sources=plan['preparation']['source_pins']
        need(set(plan['source_pins'])==set(old_sources)|{str(C/name) for name in SOURCES} and
             all(shared.exact(plan['source_pins'][name],pin) for name,pin in old_sources.items()),
             'explicit unchanged282 plus exact five retained/new study sources')
        gate,gate_pin=shared.read(C/'BUILD_GATE.json.gz')
        need(shared.exact(gate_pin,plan['failed_build_pin']) and gate['status']=='FAIL_BUILD_RETAINED_NO_TRANSPORT',
             'retained original failed-build command authority')
        jobs=[row for row in gate['commands'] if row['label']=='overlay-SPOR64_A8']
        need(len(jobs)==1 and jobs[0]['returncode']==0,'one actually compiled representative object')
        argv=jobs[0]['argv']
        need(argv.count('-o')==1 and argv.count('-c')==1 and sum(a.startswith('-J') for a in argv)==1 and
             argv[argv.index('-c')+1]==terminal.PATHS['build']+'/source/overlay/SPOR64_A8.f90',
             'exact retained source and compiler output grammar')
        expected=[('-J'+str(WORK)) if a.startswith('-J') else a for a in argv]
        expected[expected.index('-o')+1]=str(WORK/'monitor.o')
        need(shared.exact(expected,plan['compiler_argv']) and
             '--param=ggc-min-expand=5' in expected and '--param=ggc-min-heapsize=4096' in expected,
             'only output/module directory changes; complete originalflags and GC')
        for pin in plan['source_pins'].values():owner.check();shared.verify(pin)
        for pin in plan['sdk_pins'].values():owner.check();shared.verify(pin)
        for role,pin in plan['preparation']['tool_pins'].items():owner.check();shared.verify(pin,tool=True)
        for name,expected in plan['retained_trees'].items():
            old_trees[name]=tree_digest(Path(name),owner.check)
            need(shared.exact(old_trees[name],expected),'all retained build/export original bytes before')
        need(not WORK.exists() and not CLAIM.exists() and not RESULT.exists(),'study once, exclusive new work/receipt')
        owner.checkpoint(force=True)
        publish(CLAIM,dict(schema='SPOT_TERMINAL_MONITOR_STUDY_CLAIM_V1',owner_pid=os.getpid(),owner_started=STARTED,
            plan_pin=pp,limits=LIMITS,transport_started=False,full_build_started=False),owner.check)
        WORK.mkdir()
        helper="import os,time\np=os.fork()\nif p==0:\n q=os.fork()\n hold=bytearray(8*1024*1024)\n time.sleep(4)\n if q:os.waitpid(q,0)\n os._exit(0)\nhold=bytearray(8*1024*1024)\ntime.sleep(4)\nos.waitpid(p,0)\n"
        owner.run_job('MONITOR_V2_TREE',[owner.tool_aliases['python'],'-B','-s','-S','-c',helper],'A',stable=True)
        for label,mode in (('A1','A'),('B1','B'),('B2','B'),('A2','A')):
            output=WORK/'monitor.o';need(not output.exists(),'same fresh output name for every object')
            row=owner.run_job('MONITOR_V2_'+label,plan['compiler_argv'],mode)
            need(output.is_file() and not output.is_symlink(),'actual object produced')
            destination=C/('MONITOR_V2_'+label+'.o');need(not destination.exists(),'distinct preserved result')
            output.rename(destination);objects.append(shared.pin(destination));row['object_pin']=objects[-1]
        need(len({(p['size_bytes'],p['sha256']) for p in objects})==1,'all four original object bytes equal')
        for name,expected in old_trees.items():
            need(shared.exact(tree_digest(Path(name),owner.check),expected),'retained failure tree unchanged')
        for pin in plan['source_pins'].values():owner.check();shared.verify(pin)
    except BaseException as error:failure=error
    finally:
        if owner.active is not None or owner.pending_process is not None:
            try:owner.close_active()
            except BaseException as error:failure=failure or error
    owner.finalizing=True
    try:owner.checkpoint(force=True)
    except BaseException as error:failure=failure or error
    value=dict(schema='SPOT_TERMINAL_MONITOR_STUDY_RESULT_V1',status='PASS_MONITOR_AND_OBJECT_ABBA' if failure is None else 'FAIL_MONITOR_STUDY_RETAINED',
        plan_pin=pp,owner_pid=os.getpid(),owner_started=STARTED,elapsed_seconds=time.monotonic()-STARTED,
        limits=LIMITS,source_count=287,commands=owner.commands,objects=objects,
        observations=owner.observations,stable_comparisons=owner.boundary_comparison,
        supervision_metrics=owner.metrics,native_metrics=owner.native_metrics,
        sampled_peak_bytes=owner.sampled_peak,conservative_peak_bytes=owner.conservative_peak,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),peak_owned_usage=owner.peak_usage,
        final_owned_usage=owner.usage,peak_open_unlinked_bytes=owner.peak_unlinked,fd_samples=owner.fd_samples,
        all_children_reaped=all(row.get('cleanup',{}).get('cleanup_complete') and row.get('exit_status_observed') for row in owner.commands),
        failure=shared.error_record(failure) if failure is not None else None,
        retained_failure_trees_unchanged=failure is None,source_pins_unchanged=failure is None,
        transport_started=False,initialization_started=False,full_build_started=False,new_host_binding_created=False)
    rp=publish(RESULT,value,owner.check)
    owner.check()
    print(json.dumps(dict(status=value['status'],report_pin=rp,elapsed_seconds=time.monotonic()-STARTED,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),all_children_reaped=value['all_children_reaped'],
        failure=value['failure'],objects_equal=len(objects)==4 and len({p['sha256'] for p in objects})==1)),flush=True)
    owner.check()
    return 0 if failure is None else 1


if __name__=='__main__':
    raise SystemExit(execute())
