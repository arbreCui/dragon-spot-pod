#!/usr/bin/env python3
"""Small resident owner for the complete prefix build. No runtime execution.

Heavy imports, source planning and accounting run only in serial owned workers.
The owner retains its original clock and both simultaneous-tree and conservative
parent/child RSS accounting across every worker and compiler command.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import ctypes
import base64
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
import threading
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT/'validation/axial_material'
sys.path.insert(0,str(FOLDER))
import a1b2a3_host_reaping as reaping

MIB=2**20
FINAL_RECEIPT_RESERVE=128*1024
C=ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-gc'
PATHS=dict(export='/private/tmp/a1b2a3-prefix-export-20261029-09',
    build='/private/tmp/a1b2a3-prefix-build-20261029-09',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-gc'),control=str(C))
OLD_PATHS=('/private/tmp/a1b2a3-prefix-export-20261029-07',
    '/private/tmp/a1b2a3-prefix-build-20261029-07',
    str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029'),
    '/private/tmp/a1b2a3-prefix-export-20261029-08','/private/tmp/a1b2a3-prefix-build-20261029-08',
    str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-lowmem'))
LIMITS=dict(host_seconds=300,rss_bytes=512*MIB,threads=1,compilation_jobs=1,
            future_transport_wall_cpu_seconds=20,future_attempts_authorized=0)
CAPS=dict(fresh_bytes=17*2**28,source_bytes=96*MIB)
ENVELOPES=dict(export=32*MIB,build=512*MIB,candidate=96*MIB,control=3*MIB)
SOURCE_ENVELOPES=dict(export=32*MIB,build=32*MIB,candidate=2*MIB,control=3*MIB)
THREADS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
RUNTIME_NAMES=('Dragon','white_tracking','make_route_contract','white_fixture',
    'lib/libgfortran.5.dylib','lib/libquadmath.0.dylib','lib/libgcc_s.1.1.dylib')
WORKER=ROOT/'runtime/a1b2a3/prefix_control_build_v4.py'
RESOURCES=FOLDER/'a1b2a3_prefix_gc_resources.py'

class Refusal(RuntimeError):pass

def need(value,message):
    if not value:raise Refusal(message)

def exact(left,right):return raw_json(left)==raw_json(right)

def raw_json(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()

def safe(value):
    p=Path(value)
    need(p.is_absolute() and '..' not in p.parts and str(p)==str(value),'canonical absolute path required')
    need(not any(x.is_symlink() for x in (p,*p.parents)),'linked project path')
    need(p==p.resolve(strict=False),'canonical project path required')
    return p

def identity(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def pin(value,*,tool=False):
    p=Path(value).resolve(strict=True) if tool else safe(value)
    before=p.stat();need(stat.S_ISREG(before.st_mode) and (tool or before.st_nlink==1),'ordinary pinned file required')
    h=hashlib.sha256()
    with p.open('rb') as f:
        need(identity(os.fstat(f.fileno()))==identity(before),'pin open race')
        for block in iter(lambda:f.read(131072),b''):h.update(block)
        need(identity(os.fstat(f.fileno()))==identity(before),'pin read race')
    need(identity(p.stat())==identity(before),'pin path race')
    return dict(path=str(p),size_bytes=before.st_size,sha256=h.hexdigest(),identity=identity(before))

def compact(p):return {k:p[k] for k in ('path','size_bytes','sha256')}

def verify(expected,*,tool=False):
    got=pin(expected['path'],tool=tool)
    need(exact(got if 'identity' in expected else compact(got),expected),'pinned file changed: '+expected['path'])
    return got

def read(path,*,bound=2*MIB):
    p=pin(path);need(p['size_bytes']<bound,'wire evidence bound')
    wire=Path(path).read_bytes()
    data=gzip.decompress(wire) if str(path).endswith('.gz') else wire
    need(len(data)<bound,'decoded evidence bound')
    def pairs(rows):
        result={}
        for key,value in rows:need(key not in result,'duplicate JSON key');result[key]=value
        return result
    value=json.loads(data,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(Refusal('nonfinite JSON')))
    verify(p);return value,p

def is_binary(path,kind):
    rel=str(path.relative_to(PATHS[kind]))
    eligible=(kind=='candidate' and rel in RUNTIME_NAMES) or (kind=='build' and
        (path.suffix in ('.o','.a') or rel.startswith('runtime/') and rel[8:] in RUNTIME_NAMES))
    if not eligible:return False
    with path.open('rb') as f:head=f.read(8)
    return head.startswith(b'!<arch>\n') or head[:4] in (b'\xcf\xfa\xed\xfe',b'\xce\xfa\xed\xfe',
        b'\xfe\xed\xfa\xcf',b'\xfe\xed\xfa\xce',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca')

def scan_owned():
    for old in OLD_PATHS:need(not os.path.lexists(old),'retired build slot reappeared')
    result={}
    for kind,value in PATHS.items():
        root=safe(value);total=source=count=gone=0
        if root.exists():
            need(root.is_dir(),'owned role root must be a directory')
            for p in root.rglob('*'):
                try:s=p.lstat()
                except FileNotFoundError:
                    try:p.lstat()
                    except FileNotFoundError:gone+=1;continue
                    raise
                need(not stat.S_ISLNK(s.st_mode),'link in owned tree')
                if stat.S_ISDIR(s.st_mode):continue
                need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'single-link ordinary output required')
                total+=s.st_size;count+=1;binary=False
                try:binary=is_binary(p,kind)
                except FileNotFoundError:
                    try:p.lstat()
                    except FileNotFoundError:gone+=1
                    else:raise
                if not binary:source+=s.st_size
        result[kind]=dict(bytes=total,source_bytes=source,files=count,confirmed_gone_during_scan=gone)
    return result

def control_bytes():
    total=0
    for p in C.rglob('*'):
        s=p.lstat();need(not stat.S_ISLNK(s.st_mode),'linked control artifact')
        if stat.S_ISREG(s.st_mode):need(s.st_nlink==1,'hardlinked control artifact');total+=s.st_size
        else:need(stat.S_ISDIR(s.st_mode),'special control artifact')
    return total

def select_owned(rows,owner,pgid=None):
    need(type(rows) is list and rows and all(type(r) in (tuple,list) and len(r)==4 and
        all(type(x) is int and x>=0 for x in r) and r[0]>0 for r in rows),'complete numeric process table required')
    need(len({r[0] for r in rows})==len(rows) and any(r[0]==owner for r in rows),'unique table including owner required')
    owned={owner}
    if pgid is not None:owned|={r[0] for r in rows if r[2]==pgid}
    while True:
        newer=owned|{r[0] for r in rows if r[1] in owned}
        if newer==owned:break
        owned=newer
    return [list(r) for r in rows if r[0] in owned]

@contextmanager
def blocked_alarm():
    previous=signal.pthread_sigmask(signal.SIG_BLOCK,{signal.SIGALRM})
    try:yield previous
    finally:signal.pthread_sigmask(signal.SIG_SETMASK,previous)

def cpu_usage():
    own=resource.getrusage(resource.RUSAGE_SELF);child=resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(self_user_seconds=own.ru_utime,self_system_seconds=own.ru_stime,
        children_user_seconds=child.ru_utime,children_system_seconds=child.ru_stime)

def cpu_delta(after,before):return {key:after[key]-before[key] for key in before}

@contextmanager
def measure(owner,key):
    started=time.monotonic();cpu=time.process_time()
    try:yield
    finally:
        row=owner.metrics.setdefault(key,dict(calls=0,wall_seconds=0.,self_cpu_seconds=0.))
        row['calls']+=1;row['wall_seconds']+=time.monotonic()-started;row['self_cpu_seconds']+=time.process_time()-cpu

def metric_delta(after,before):
    return {key:{field:value-before.get(key,{}).get(field,0) for field,value in row.items()} for key,row in after.items()}

def error_record(error):return dict(type=type(error).__name__,message=str(error),errno=getattr(error,'errno',None))

class Supervisor:
    def __init__(self,preparation,preparation_pin,*,started=None):
        self.started=STARTED if started is None else started;self.deadline=self.started+300
        self.preparation=preparation;self.preparation_pin=preparation_pin
        self.tool_pins=preparation['tool_pins'];self.tool_aliases=preparation['tool_aliases']
        self.active=None;self.pending_process=None;self.active_row=None;self.active_pgid=None
        self.cleanup_deadline=None;self.commands=[];self.workers=[];self.timeline=[];self.bundles=[];self.requests=[]
        self.resource_report_pins={};self.sampled_peak=0;self.conservative_peak=0;self.peak_rows=[]
        self.fd_samples=0;self.unlinked=0;self.peak_unlinked=0;self.fd_reaped=[];self.departed=0
        self.last_scan=self.last_fd=0;self.usage={};self.peak_usage={};self.finalizing=False
        self.boundary_free=None;self.boundary_owned=None;self.forecast_free=None
        self.candidate_manifest_pin=None;self.final_publication=False;self.claim_pin=None
        self.metrics={};self.cpu_start=cpu_usage();self.operation=preparation.get('operation','build')

    def check(self):
        need(time.monotonic()<self.deadline-(0 if self.finalizing else 10),'original shared 300s clock/work reserve')
        need(threading.active_count()==1,'single-thread supervisor required')
        factor=1 if sys.platform=='darwin' else 1024
        hwm=factor*(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        self.conservative_peak=max(self.conservative_peak,hwm)
        need(self.conservative_peak<512*MIB,'512MiB conservative complete process RSS')
        for old in OLD_PATHS:need(not os.path.lexists(old),'retired build slot reappeared')

    def checkpoint(self,force=False):
        self.check();now=time.monotonic()
        if force or now-self.last_scan>=.25:
            with measure(self,'owned_tree_scan'):self.usage=scan_owned()
            self.last_scan=now
            for kind,row in self.usage.items():
                previous=self.peak_usage.setdefault(kind,dict(bytes=0,source_bytes=0))
                for key in previous:previous[key]=max(previous[key],row[key])
            if self.forecast_free is not None:
                free=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
                adjusted=self.forecast_free+free-self.boundary_free+sum(x['bytes'] for x in self.usage.values())-self.boundary_owned
                need(adjusted>=8*2**30,'live free floor with all retained reserves')
        for kind,row in self.usage.items():
            unlinked=self.unlinked if kind=='build' else 0
            need(row['bytes']+unlinked<ENVELOPES[kind]-(FINAL_RECEIPT_RESERVE if kind=='control' and not self.final_publication else 0),'physical envelope exceeded: '+kind)
            need(row['source_bytes']+unlinked<SOURCE_ENVELOPES[kind],'source envelope exceeded: '+kind)

    def publish(self,path,value):
        path=safe(path);need(path.parent==C and not path.exists(),'exclusive bounded control publication')
        data=raw_json(value)
        if path.suffix=='.gz':data=gzip.compress(data,mtime=0)
        self.checkpoint(force=True)
        need(self.usage['control']['bytes']+len(data)<ENVELOPES['control']-FINAL_RECEIPT_RESERVE,'complete control reserve before write')
        with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        self.checkpoint(force=True);return pin(path)

    def verify_tool(self,role):
        observed=pin(self.tool_aliases[role],tool=True)
        need(exact(observed,self.tool_pins[role]),'actual tool alias target changed: '+role)
        return observed

    def table(self,deadline=None):
        with measure(self,'process_table_and_tool_identity'):return self._table(deadline)

    def _table(self,deadline=None):
        remaining=min(self.deadline,deadline or self.deadline)-time.monotonic()
        need(remaining>0,'no shared time left for ps')
        self.verify_tool('ps')
        cpu_before=cpu_usage()
        result=subprocess.run([self.tool_aliases['ps'],'-axo','pid=,ppid=,pgid=,rss='],
            text=True,capture_output=True,timeout=min(2,remaining))
        cpu_after=cpu_usage()
        metrics=self.metrics.setdefault('process_table_children',dict(calls=0,cpu_seconds=0.))
        metrics['calls']+=1;metrics['cpu_seconds']+=sum(cpu_after[k]-cpu_before[k] for k in ('children_user_seconds','children_system_seconds'))
        need(result.returncode==0,'complete process table unavailable')
        return [tuple(map(int,line.split())) for line in result.stdout.splitlines()]

    def group(self,pgid,deadline):
        members=[r[0] for r in self.table(deadline) if r[2]==pgid]
        return dict(state='PRESENT' if members else 'ABSENT',members=members)

    def sample(self):
        self.check();rows=select_owned(self.table(),os.getpid(),self.active_pgid)
        rss=sum(r[3]*1024 for r in rows)
        if rss>self.sampled_peak:self.sampled_peak=rss;self.peak_rows=rows
        need(self.sampled_peak<512*MIB,'512MiB simultaneous complete process tree RSS')
        now=time.monotonic()
        if now-self.last_fd>=.25:
            self.last_fd=now;files={}
            for pid in sorted(r[0] for r in rows):
                observed=None
                for attempt in range(3):
                    self.check()
                    try:
                        with measure(self,'owned_fd_scan'):observed=owned_open_unlinked([pid],self.check)
                        break
                    except (Refusal,OSError):
                        if self.active is not None and self.active.pid==pid:
                            raw=self.active.poll('resource_fd_unavailable')
                            if raw['reaped']:
                                need(type(raw['raw_status']) is int and raw['returncode']==os.waitstatus_to_exitcode(raw['raw_status']),
                                     'real raw wait required before closing FD charge')
                                self.fd_reaped.append(raw);break
                        try:os.kill(pid,0)
                        except ProcessLookupError:self.departed+=1;break
                        if attempt==2:raise
                        time.sleep(.002)
                if observed is not None:
                    for row in observed['unlinked']:
                        key=(row['device'],row['inode']);files[key]=max(files.get(key,0),row['bytes'])
            self.unlinked=sum(files.values());self.peak_unlinked=max(self.peak_unlinked,self.unlinked);self.fd_samples+=1
        self.checkpoint()

    def close_active(self):
        with measure(self,'independent_closeout'):return self._close_active()

    def _close_active(self):
        if self.active is None and self.pending_process is None:return None
        with blocked_alarm():
            if self.cleanup_deadline is None:self.cleanup_deadline=min(self.deadline,time.monotonic()+2)
            child=self.active
            if child is None:
                child=self.recover_wrapper(self.pending_process,'wrapper-unavailable')
                self.active=child
            try:
                outcome=reaping.cleanup_owned(child,None,deadline=self.cleanup_deadline,close_pipe=lambda:None,
                    observe_group=lambda pgid:self.group(pgid,self.cleanup_deadline),clock=time.monotonic,sleep=time.sleep)
            except BaseException as error:
                outcome=self.emergency_cleanup(child,error)
                self.active_row['cleanup_helper_error']=error_record(error)
            row=self.active_row
            row.update(cleanup=outcome,returncode=child.returncode,raw_status=child.raw_status,exit_status_observed=child.reaped)
            if outcome['cleanup_complete']:
                self.active=None;self.pending_process=None;self.active_pgid=None;self.active_row=None
            return outcome

    def recover_wrapper(self,process,role):
        child=object.__new__(reaping.OwnedChild)
        child.process=process;child.pid=process.pid;child.owner_pid=os.getpid();child.role=role
        child.clock=time.monotonic;child.returncode=None;child.raw_status=None;child.reaped=False
        child.ownership_valid=False;child.state='ERROR';child.events=[];child.events_dropped=0
        child.running_samples=0;child._event_keys=set()
        need(type(child.pid) is int and child.pid>1 and child.pid!=os.getpid(),'known newly launched direct child required')
        if process.returncode is not None:child.state='UNKNOWN';return child
        try:child.ownership_valid=child.pid!=os.getpgrp() and os.getpgid(child.pid)==child.pid
        except OSError:pass
        return child

    def emergency_cleanup(self,child,error):
        issues=[error_record(error)];group=dict(state='UNKNOWN',members=[])
        try:child.poll('emergency_initial_raw_wait')
        except BaseException as exc:issues.append(error_record(exc))
        if not child.reaped and child.ownership_valid and child.owner_pid==os.getpid() and child.pid!=os.getpgrp():
            try:
                if os.getpgid(child.pid)==child.pid:os.killpg(child.pid,signal.SIGKILL)
                else:child.ownership_valid=False
            except ProcessLookupError:pass
            except OSError as exc:
                issues.append(error_record(exc))
                try:
                    child.poll('emergency_before_direct_signal')
                    if not child.reaped and child.ownership_valid and child.state!='UNKNOWN':os.kill(child.pid,signal.SIGKILL)
                except BaseException as second:issues.append(error_record(second))
        while not child.reaped and child.state!='UNKNOWN' and time.monotonic()<self.cleanup_deadline:
            try:child.poll('emergency_raw_wait')
            except BaseException as exc:issues.append(error_record(exc));break
            if not child.reaped:time.sleep(.01)
        if time.monotonic()<self.cleanup_deadline:
            try:group=self.group(child.pid,self.cleanup_deadline)
            except BaseException as exc:issues.append(error_record(exc))
        return dict(cleanup_complete=child.reaped and group['state']=='ABSENT',native=child.snapshot(),
            watcher=None,exit_status_observed=child.reaped,group_observations=dict(native=group),
            issues=issues,helper_exception_retained=True)

    def run(self,job,env,*,worker=False,plan_pin=None,plan_index=None):
        need(self.active is None and self.pending_process is None,'previous child not closed')
        argv=job['argv'];label=job['label'];cwd=safe(job['cwd'])
        need(type(argv) is list and argv and all(type(x) is str for x in argv),'literal command argv required')
        aliases=self.tool_aliases;allowed={aliases['python']} if worker else {v for k,v in aliases.items() if k not in ('python','ps')}
        need(argv[0] in allowed,'command executable not allowlisted')
        role=next(k for k,v in aliases.items() if v==argv[0]);self.verify_tool(role)
        need(all(env.get(k)=='1' for k in THREADS),'single-thread environment required')
        need(cwd==C or cwd.is_relative_to(C) or cwd==Path(PATHS['build']) or cwd.is_relative_to(PATHS['build']), 'child cwd outside owned build/control roots')
        need(env.get('TMPDIR') in (str(Path(PATHS['build'])/'tmp'),str(C/'tmp'),str(C/'probe-tmp')),'uncharged TMPDIR')
        need(Path(label).name==label and label not in ('','.', '..'),'safe unique label')
        log=(C/('probe-worker-logs' if self.operation=='probe' else 'worker-logs') if worker else Path(PATHS['build'])/'logs')/(label+'.log')
        safe(log);need(not log.exists(),'command log already exists')
        self.checkpoint(force=True)
        remaining=self.deadline-(2 if self.finalizing else 10)-time.monotonic()
        wall=min(float(job.get('timeout_seconds',20)),remaining)
        if worker or not label.startswith(('base-','overlay-','compile-','link-')):wall=min(wall,20)
        need(math.isfinite(wall) and wall>0,'bounded command wall time required')
        row_cpu=cpu_usage();row_metrics={k:dict(v) for k,v in self.metrics.items()}
        row=dict(label=label,argv=argv,original_recipe_argv=job.get('original_recipe_argv',argv),cwd=str(cwd),
            owner_pid=os.getpid(),owner_started=self.started,start_monotonic=time.monotonic(),
            returncode=None,raw_status=None,exit_status_observed=False,cleanup=None,error=None,timed_out=False,
            timeout_seconds=wall,launch_attempts=0,plan_pin=plan_pin,plan_index=plan_index)
        (self.workers if worker else self.commands).append(row);self.timeline.append(dict(kind='worker' if worker else 'command',label=label))
        self.active_row=row;self.cleanup_deadline=None;failure=None;child_sigmask=None
        def child_limits():
            if child_sigmask is not None:signal.pthread_sigmask(signal.SIG_SETMASK,child_sigmask)
            cpu=max(1,min(298,int(wall)+1));resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(512*MIB,512*MIB))
        try:
            with log.open('xb') as stream:
                with blocked_alarm() as child_sigmask:
                    row['launch_attempts']=1
                    process=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=stream,
                        stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limits)
                    self.pending_process=process;row['pid']=process.pid;self.active_pgid=process.pid
                    self.active=reaping.OwnedChild(process,'worker' if worker else 'compiler')
                need(self.active.ownership_valid,'isolated child ownership unavailable')
                while True:
                    observed=self.active.poll('supervisor_monitor')
                    if observed['reaped']:break
                    need(observed['state']=='RUNNING','raw child status unavailable')
                    self.sample()
                    if time.monotonic()-row['start_monotonic']>=wall:raise TimeoutError('child wall deadline')
                    time.sleep(.05)
        except BaseException as exc:failure=exc
        finally:
            try:
                if self.active is None and self.pending_process is None and 'pid' not in row:
                    row['cleanup']=dict(cleanup_complete=True,no_child_created=True,exit_status_observed=False)
                    self.active_row=None
                else:self.close_active()
            except BaseException as exc:failure=failure or exc;row['cleanup_error']=error_record(exc)
            finished=time.monotonic()
            if (worker or self.operation=='probe') and finished-row['start_monotonic']>wall:
                failure=failure or TimeoutError('complete child and cleanup wall deadline')
            row.update(end_monotonic=finished,seconds=finished-row['start_monotonic'],
                timed_out=isinstance(failure,TimeoutError),error=None if failure is None else error_record(failure),
                sampled_preparation_process_tree_peak_bytes=max(self.sampled_peak,self.conservative_peak))
        if log.exists():
            try:row['log']=compact(pin(log))
            except BaseException as exc:failure=failure or exc;row['log_error']=error_record(exc)
        row['cpu_usage']=cpu_delta(cpu_usage(),row_cpu)
        row['supervision_metrics']=metric_delta(self.metrics,row_metrics)
        if failure is not None:raise failure
        need(not row.get('cleanup_helper_error'),'cleanup helper failure retained despite independent recovery')
        need(row['cleanup'] is not None and row['cleanup']['cleanup_complete'] and row['raw_status']==0 and row['returncode']==0,
             'child raw exit/independent closeout is not successful')
        self.check();return row


# Darwin public ABI from the installed SDK sys/proc_info.h. No executable helper
# or cross-process descriptor duplication is involved. Loading is lazy.
class BSDInfo(ctypes.Structure):
    _fields_=[(n,ctypes.c_uint32) for n in ('flags','status','xstatus','pid','ppid','uid','gid','ruid','rgid','svuid','svgid','rfu')]+[
        ('comm',ctypes.c_char*16),('name',ctypes.c_char*32)]+[(n,ctypes.c_uint32) for n in ('nfiles','pgid','pjobc','tdev','tpgid')]+[
        ('nice',ctypes.c_int32),('start_sec',ctypes.c_uint64),('start_usec',ctypes.c_uint64)]


class FDInfo(ctypes.Structure):
    _fields_=[('fd',ctypes.c_int32),('kind',ctypes.c_uint32)]


class VStat(ctypes.Structure):
    _fields_=[('dev',ctypes.c_uint32),('mode',ctypes.c_uint16),('nlink',ctypes.c_uint16),('ino',ctypes.c_uint64),
        ('uid',ctypes.c_uint32),('gid',ctypes.c_uint32)]+[(n,ctypes.c_int64) for n in
        ('atime','atimensec','mtime','mtimensec','ctime','ctimensec','birthtime','birthtimensec','size','blocks')]+[
        ('blksize',ctypes.c_int32),('flags',ctypes.c_uint32),('gen',ctypes.c_uint32),('rdev',ctypes.c_uint32),('qspare',ctypes.c_int64*2)]


class VNodeFD(ctypes.Structure):
    _fields_=[('openflags',ctypes.c_uint32),('status',ctypes.c_uint32),('offset',ctypes.c_int64),
        ('filetype',ctypes.c_int32),('guardflags',ctypes.c_uint32),('vstat',VStat),
        ('vtype',ctypes.c_int32),('pad',ctypes.c_int32),('fsid',ctypes.c_int32*2)]


_LIBPROC=None


def libproc():
    global _LIBPROC
    need(sys.platform=='darwin','Darwin libproc required for owned descriptor accounting')
    need((ctypes.sizeof(BSDInfo),ctypes.sizeof(FDInfo),ctypes.sizeof(VStat),ctypes.sizeof(VNodeFD))==(136,8,136,176),
         'unexpected Darwin process/fd ABI')
    if _LIBPROC is None:
        _LIBPROC=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
        _LIBPROC.proc_pidinfo.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_int)
        _LIBPROC.proc_pidinfo.restype=ctypes.c_int
        _LIBPROC.proc_pidfdinfo.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_void_p,ctypes.c_int)
        _LIBPROC.proc_pidfdinfo.restype=ctypes.c_int
    return _LIBPROC


def _process(lib,pid):
    data=BSDInfo(); ctypes.set_errno(0)
    got=lib.proc_pidinfo(pid,3,0,ctypes.byref(data),ctypes.sizeof(data))
    need(got==ctypes.sizeof(data) and data.pid==pid,'owned PID identity unavailable: '+str(pid))
    need(data.uid==os.geteuid() and data.ruid==os.getuid(),'owned PID UID mismatch')
    return (int(data.pid),int(data.ppid),int(data.uid),int(data.ruid),int(data.start_sec),int(data.start_usec))


def _fds(lib,pid):
    data=(FDInfo*4096)(); ctypes.set_errno(0)
    got=lib.proc_pidinfo(pid,1,0,data,ctypes.sizeof(data)); error=ctypes.get_errno()
    need(got>=0 and got<ctypes.sizeof(data) and got%ctypes.sizeof(FDInfo)==0 and (got>0 or error==0),
         'complete owned FD table unavailable: '+str(pid))
    rows=[(int(row.fd),int(row.kind)) for row in data[:got//ctypes.sizeof(FDInfo)]]
    need(all(fd>=0 for fd,kind in rows) and len({fd for fd,kind in rows})==len(rows),'malformed FD table')
    return sorted(rows)


def owned_open_unlinked(pids,check):
    """Sample every caller-owned PID; unavailable PIDs/permissions never mean 0.

The caller must authenticate ownership/lineage. Same UID and start identities
are checked here. Up to three bounded FD-table observations handle normal
open/close activity; an unstable table fails closed. Shared unlinked inodes are
charged once at their largest observed size, matching original self-FD rules.
"""
    pids=tuple(pids)
    need(pids and len(pids)<=64 and all(type(pid) is int and pid>0 for pid in pids) and
         len(set(pids))==len(pids),'explicit unique owned PID set required')
    need(callable(check),'shared budget checkpoint required')
    lib=libproc(); files={}; processes={}; regular=0
    for pid in sorted(pids):
        check(); before=_process(lib,pid); stable=False
        for observation in range(3):
            check(); rows=_fds(lib,pid); vanished=set()
            for fd,kind in rows:
                if kind!=1: continue
                check(); data=VNodeFD(); ctypes.set_errno(0)
                got=lib.proc_pidfdinfo(pid,fd,1,ctypes.byref(data),ctypes.sizeof(data)); error=ctypes.get_errno()
                if got!=ctypes.sizeof(data):
                    need(got<=0 and error==errno.EBADF,'owned vnode descriptor unavailable')
                    vanished.add(fd); continue
                value=data.vstat
                if stat.S_ISREG(value.mode):
                    regular+=1; need(value.size>=0,'negative regular file size')
                    if value.nlink==0:
                        key=(int(value.dev),int(value.ino)); files[key]=max(files.get(key,0),int(value.size))
            after=_fds(lib,pid)
            need(_process(lib,pid)==before,'owned PID identity changed during FD scan')
            if rows==after and not vanished: stable=True; break
            # A closed descriptor number may already name a different open
            # file. Rescan instead of treating normal reuse as permission or
            # accounting success; every vnode must be readable on a stable
            # final observation, otherwise the bounded loop refuses.
        need(stable,'owned FD table did not stabilize within bounded observation')
        processes[str(pid)]=list(before)
    check()
    return dict(bytes=sum(files.values()),files=len(files),pids=list(sorted(pids)),process_identities=processes,
        unlinked=[dict(device=key[0],inode=key[1],bytes=size) for key,size in sorted(files.items())],
        regular_fd_observations=regular,permission_verified=True,ownership_verified_by_caller_required=True,
        observation_is_not_atomic=True,native_process_started=False)


def verify_preparation(preparation):
    for key,value in dict(paths=PATHS,limits=LIMITS,resource_caps=CAPS).items():
        need(exact(preparation[key],value),'exact preparation '+key+' required')
    need(preparation.get('status')=='PASS_PREPARATION_ONLY' and preparation.get('operation') in ('probe','build'),'formal preparation required')
    if preparation['operation']=='build':verify(preparation['gc_qualification_pin'])
    for key in ('transport_authorized','initialization_authorized','execution_admitted'):
        need(preparation.get(key) is False,'preparation cannot authorize transport')
    for p in preparation['source_pins'].values():verify(p)
    need(len(preparation['source_pins'])==103,'complete old and new source closure required')
    need(set(preparation['tool_pins'])==set(preparation['tool_aliases'])==
        {'fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python'},'exact complete tool roles')
    for role,p in preparation['tool_pins'].items():
        verify(p,tool=True)
        need(str(Path(preparation['tool_aliases'][role]).resolve())==p['path'],'tool alias changed')
    need(str(Path(sys.executable).resolve())==preparation['tool_pins']['python']['path'],'own Python differs')
    for key in ('export','build','candidate'):need(not os.path.lexists(PATHS[key]),'exclusive new build path already exists')
    for old in OLD_PATHS:need(not os.path.lexists(old),'old build slot not retired')

def summary_from_log(row):
    verify(row['log']);p=Path(row['log']['path'])
    need(p.stat().st_size<16384,'bounded worker summary required')
    lines=p.read_text().strip().splitlines();need(len(lines)==1,'one worker summary JSON required')
    result=json.loads(lines[0]);need(type(result) is dict,'worker summary object required')
    return result

def audit_resources(owner,phase,env):
    operation=owner.operation
    job=dict(label='resource-'+phase,argv=[owner.tool_aliases['python'],'-B','-s','-S',str(RESOURCES),
        'audit','--phase',phase,'--operation',operation,'--owner-start',repr(owner.started)],cwd=str(C),timeout_seconds=20)
    job_pin=owner.publish(C/('RESOURCE_'+operation.upper()+'_'+phase.upper()+'_JOB.json.gz'),job)
    row=owner.run(job,env,worker=True,plan_pin=job_pin,plan_index=0)
    row.update(role='resource-audit',stage=phase,request_pin=job_pin)
    summary=summary_from_log(row)
    need(summary.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and summary.get('phase')==phase and summary.get('operation')==operation,
         'successful complete resource worker required')
    need(summary.get('owner_started')==owner.started and summary.get('owner_pid')==os.getpid() and
         exact(summary.get('launch_pin'),owner.claim_pin),'resource worker clock/launch identity differs')
    rp=summary['report_pin'];need(rp['path']==str(C/('RESOURCE_AUDIT_'+operation.upper()+'_'+phase.upper()+'.json.gz')),'fixed resource report')
    verify(rp);row['report_pin']=rp;owner.resource_report_pins[phase]=rp
    need(summary.get('source_closure_sha256')==hashlib.sha256(raw_json(owner.preparation['source_pins'])).hexdigest(),
         'resource worker source closure differs')
    forecast=summary['forecast'];need(all(forecast['gates'].values()),'complete resource budget refused')
    owner.forecast_free=forecast['projected_free_after_reserves_bytes']
    owner.boundary_free=summary['filesystem_free_bytes']
    owner.boundary_owned=summary['active_owned_bytes']
    need(all(type(v) is int and v>=0 for v in (owner.boundary_free,owner.boundary_owned)),'audited filesystem boundary required')
    owner.checkpoint(force=True)
    return summary

def run_build():
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'Python -B -s -S required')
    prep,pp=read(C/'PREPARATION_BUILD.json.gz')
    owner=Supervisor(prep,pp);failure=None;final_summary=None
    def timeout(*_):raise TimeoutError('original 300 second complete build Host deadline')
    previous=signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,owner.deadline-time.monotonic()))
    try:
        need(prep['operation']=='build','qualified build preparation required')
        verify_preparation(prep);owner.check()
        claim_pin=owner.publish(C/'BUILD_LAUNCH.json.gz',dict(schema='SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1',
            owner_started=owner.started,owner_pid=os.getpid(),preparation_pin=pp,limits=LIMITS,paths=PATHS,operation='build',transport_started=False))
        owner.claim_pin=claim_pin
        for p in (C/'worker-logs',C/'tmp'):
            safe(p);need(not p.exists(),'new worker log/tmp directory required');p.mkdir()
        env=dict(os.environ,TMPDIR=str(C/'tmp'),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
        env.update({k:'1' for k in THREADS})
        # Verify real process-table and descriptor permissions before a worker.
        owner.sample();audit_resources(owner,'before',env)
        stage='prepare';state_pin=None;serial=0
        while stage is not None:
            need(serial<24 and stage in ('prepare','metadata','libraries','next','final'),'bounded worker stage sequence')
            commands_pin=owner.publish(C/f'COMMANDS_{serial:02d}.json.gz',owner.commands)
            request=dict(schema='SPOT_PREFIX_BUILD_WORKER_REQUEST_V4',stage=stage,owner_start=owner.started,
                paths=PATHS,tools=dict(aliases=prep['tool_aliases'],pins=prep['tool_pins']),
                preparation_pin=pp,build_claim_pin=claim_pin,gc_qualification_pin=prep['gc_qualification_pin'],completed_commands_pin=commands_pin,state_pin=state_pin,
                bundle_path=str(C/f'BUNDLE_{serial:02d}.json.gz'),state_path=str(C/f'STATE_{serial:02d}.json.gz'))
            request_pin=owner.publish(C/f'REQUEST_{serial:02d}.json.gz',request);owner.requests.append(request_pin)
            job=dict(label=f'worker-{serial:02d}-{stage}',argv=[owner.tool_aliases['python'],'-B','-s','-S',str(WORKER),
                '--request-pin',raw_json(request_pin).decode()],cwd=str(C),timeout_seconds=20)
            job_pin=owner.publish(C/f'WORKER_JOB_{serial:02d}.json.gz',job)
            row=owner.run(job,env,worker=True,plan_pin=job_pin,plan_index=0)
            row.update(role='build-stage',stage=stage,request_pin=request_pin)
            summary=summary_from_log(row)
            need(summary.get('status')=='PASS_PREFIX_BUILD_WORKER' and summary.get('stage')==stage,'successful exact build worker required')
            bp=summary['bundle_pin'];need(bp['path']==request['bundle_path'],'worker bundle path differs')
            verify(bp);bundle,observed=read(bp['path'])
            need(exact(bp,observed if 'identity' in bp else compact(observed)),'bundle changed')
            need(bundle['schema']=='SPOT_PREFIX_BUILD_JOB_BUNDLE_V4' and bundle['stage']==stage and
                bundle['owner_start']==owner.started and exact(bundle['request_pin'],request_pin),'worker request/clock binding differs')
            need(bundle['source_manifest_sha256']==prep['source_manifest_sha256'],'worker source manifest differs')
            row['report_pin']=bp;owner.bundles.append(bp)
            jobs=bundle['jobs'];need(type(jobs) is list and len(jobs)<=80,'bounded exact job bundle')
            state_pin=bundle['state_pin'];verify(state_pin)
            for index,command in enumerate(jobs):owner.run(command,bundle['env'],plan_pin=bp,plan_index=index)
            stage=bundle['next_stage'];serial+=1
            if stage is None:
                need(not jobs and bundle.get('candidate_manifest_pin') is not None,'only final worker may finish')
                owner.candidate_manifest_pin=bundle['candidate_manifest_pin'];verify(owner.candidate_manifest_pin)
                final_summary=summary
            del bundle,jobs
        need(len(owner.commands)==117,'all original 117 build commands required')
        owner.finalizing=True;audit_resources(owner,'after',env)
        for p in prep['source_pins'].values():verify(p)
        for p in prep['tool_pins'].values():verify(p,tool=True)
        owner.checkpoint(force=True);owner.check()
    except BaseException as error:failure=error
    finally:
        with blocked_alarm():
            try:
                if owner.active is not None or owner.pending_process is not None:owner.close_active()
            except BaseException as error:failure=failure or error
            if signal.SIGALRM in signal.sigpending():
                signal.sigwait({signal.SIGALRM});failure=failure or TimeoutError('deadline during protected cleanup')
    closed=owner.active is None and owner.pending_process is None and all((r.get('cleanup') or {}).get('cleanup_complete') is True for r in (*owner.commands,*owner.workers))
    if not closed:failure=failure or Refusal('unclosed direct child or process group')
    if time.monotonic()>=owner.deadline:failure=failure or TimeoutError('300 second total Host exhausted')
    report=dict(schema='SPOT_PREFIX_GC_SUPERVISOR_V1',status='FAIL_BUILD_RETAINED_NO_TRANSPORT' if failure else 'PASS_COMPLETE_BUILD_NO_TRANSPORT',
        limits=LIMITS,resource_caps=CAPS,paths=PATHS,retired_paths=list(OLD_PATHS),preparation_pin=pp,
        build_claim_pin=locals().get('claim_pin'),gc_qualification_pin=prep.get('gc_qualification_pin'),
        operation='build',cpu_usage=cpu_delta(cpu_usage(),owner.cpu_start),supervision_metrics=owner.metrics,
        supervision_metrics_are_inclusive=True,additive_monitor_categories=['owned_tree_scan','owned_fd_scan','process_table_and_tool_identity'],
        source_pins=prep['source_pins'],tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],
        source_manifest_sha256=prep['source_manifest_sha256'],commands=owner.commands,workers=owner.workers,
        timeline=owner.timeline,compiler_bundle_pins=owner.bundles,request_pins=owner.requests,
        resource_report_pins=owner.resource_report_pins,candidate_manifest_pin=owner.candidate_manifest_pin,
        owner_pid=os.getpid(),owner_started=owner.started,finished_monotonic=time.monotonic(),elapsed_seconds=time.monotonic()-owner.started,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),sampled_tree_peak_bytes=owner.sampled_peak,
        conservative_hwm_sum_bytes=owner.conservative_peak,sampled_peak_process_rows=owner.peak_rows,
        supervisor_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        final_owned_usage=owner.usage,peak_owned_usage=owner.peak_usage,peak_owned_open_unlinked_bytes=owner.peak_unlinked,
        fd_samples=owner.fd_samples,fd_independent_reap_evidence=owner.fd_reaped,confirmed_gone_fd_processes=owner.departed,
        all_children_reaped=closed,work_deadline_seconds=290,cleanup_and_final_audit_reserve_seconds=10,
        final_worker_summary=final_summary,failure=None if failure is None else error_record(failure),
        transport_started=False,initialization_started=False,execution_admitted=False)
    try:
        terminal,failed=publish_gate(owner,report,failure)
        print(json.dumps(terminal),flush=True)
        return 1 if failed else 0
    finally:
        with blocked_alarm():
            signal.setitimer(signal.ITIMER_REAL,0)
            expired=signal.SIGALRM in signal.sigpending()
            if expired:signal.sigwait({signal.SIGALRM})
            signal.signal(signal.SIGALRM,previous)
        if expired:raise TimeoutError('deadline during terminal publication')

def publish_gate(owner,report,failure):
    """Keep the original alarm armed through serialization, fsync and pinning.

    A post-publication refusal leaves the immutable report intact and produces
    a failed actual terminal result. Admission requires both successful records.
    """
    owner.finalizing=True;owner.final_publication=True
    final_error=None;rp=None;published=False
    try:
        if failure is None:owner.checkpoint(force=True)
        path=C/('PROBE_GATE.json.gz' if owner.operation=='probe' else 'BUILD_GATE.json.gz');need(not path.exists(),'build report already exists')
        wire=gzip.compress(raw_json(report),mtime=0)
        need(len(wire)<FINAL_RECEIPT_RESERVE,'terminal report exceeds reserved slot')
        need(control_bytes()+len(wire)<ENVELOPES['control'],'failure report reserve unavailable')
        if failure is None:owner.check()
        with path.open('xb') as f:f.write(wire);f.flush();os.fsync(f.fileno())
        rp=pin(path);published=True
        if failure is None:owner.checkpoint(force=True)
    except BaseException as error:
        final_error=error_record(error);failure=failure or error
    finished=time.monotonic()
    factor=1 if sys.platform=='darwin' else 1024
    own=factor*resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    hwm=own+factor*resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    owner.conservative_peak=max(owner.conservative_peak,hwm)
    if finished>=owner.deadline or max(owner.sampled_peak,owner.conservative_peak)>=512*MIB:
        failure=failure or Refusal('post-publication original time/RSS limit')
        final_error=final_error or error_record(failure)
    terminal=dict(status=('FAIL_GC_PROBE_RETAINED_NO_TRANSPORT' if owner.operation=='probe' else 'FAIL_BUILD_RETAINED_NO_TRANSPORT') if failure else report['status'],
        report_pin=rp,publication_complete=published,finalization_error=final_error,
        owner_started=owner.started,owner_pid=os.getpid(),finished_monotonic=finished,elapsed_seconds=finished-owner.started,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),sampled_tree_peak_bytes=owner.sampled_peak,
        conservative_hwm_sum_bytes=owner.conservative_peak,supervisor_peak_rss_bytes=own,
        cpu_usage=cpu_delta(cpu_usage(),owner.cpu_start),supervision_metrics=owner.metrics,transport_started=False)
    return terminal,failure is not None

GC_ZERO=dict(ggc_min_expand=0,ggc_min_heapsize=1024)
GC_FIVE=dict(ggc_min_expand=5,ggc_min_heapsize=4096)
PROBE_TARGETS=('Trivac/src/NSSANM3.f90','Ganlib/src/lcmmod.f90','src/SAL_GEOMETRY_MOD.f90')
PROBE_DEPS=('Ganlib/src/lcmaux.f90','src/PRECISION_AND_KINDS.f90','src/g2s_constUtil.f90',
    'src/SAL_GEOMETRY_TYPES.f90','src/SAL_NUMERIC_MOD.f90','src/SAL_TRACKING_TYPES.f90','src/SALGET_FUNS_MOD.f90')

def gc_flags(policy):
    need(exact(policy,GC_ZERO) or exact(policy,GC_FIVE),'two fixed compiler GC policies only')
    return ['--param=ggc-min-expand='+str(policy['ggc_min_expand']),
        '--param=ggc-min-heapsize='+str(policy['ggc_min_heapsize'])]

def probe_jobs(preparation):
    """Deterministic same-context compiler-only experiment; never run outputs."""
    need(exact(preparation['paths'],PATHS),'fixed probe paths required')
    fc=preparation['tool_aliases']['fc'];build=Path(PATHS['build']);jobs=[]
    def add(label,argv,cwd,original=None):
        jobs.append(dict(label=label,argv=argv,original_recipe_argv=argv if original is None else original,
                         cwd=str(cwd),timeout_seconds=20))
    for name,policy in (('zero',GC_ZERO),('five',GC_FIVE)):
        add('gc-settings-'+name,[fc,*gc_flags(policy),'-O2','-Q','--help=params'],build)
    def compile_job(name,relative,policy):
        path=Path(relative);cwd=build/'source'/path.parent
        original=[fc,'-fPIC','-Wall','-ffpe-summary=none','-O2','-ffp-contract=off','-fno-fast-math','-g0']
        if str(path).startswith('Trivac/'):
            original+=['-I../../Ganlib/lib/Darwin_arm64/modules/']
        elif str(path).startswith('src/'):
            original+=['-I../Ganlib/lib/Darwin_arm64/modules/']
        original+=['-c',path.name,'-o',path.with_suffix('.o').name]
        argv=original[:4]+gc_flags(policy)+original[4:]
        add(name,argv,cwd,original)
    for target in PROBE_DEPS:compile_job('probe-dependency-'+Path(target).stem,target,GC_ZERO)
    for target in PROBE_TARGETS:
        for index,policy in enumerate((GC_ZERO,GC_FIVE,GC_FIVE,GC_ZERO)):
            compile_job('compile-probe-'+Path(target).stem+'-'+str(index),target,policy)
    need(len(jobs)==21 and len({j['label'] for j in jobs})==21,'exact bounded probe command set')
    return jobs

def archive_probe_object(objects,path):
    p=pin(path);data=Path(path).read_bytes();verify(p)
    key=p['sha256'];entry=dict(size_bytes=len(data),sha256=key,content_base64=base64.b64encode(data).decode())
    need(key not in objects or exact(objects[key],entry),'one content-addressed object per exact byte sequence')
    objects[key]=entry
    return p,key

def check_gc_settings(row,policy):
    verify(row['log']);raw=Path(row['log']['path']).read_text()
    for name,key in (('ggc-min-expand','ggc_min_expand'),('ggc-min-heapsize','ggc_min_heapsize')):
        matches=[line.split() for line in raw.splitlines() if '--param='+name+'=' in line]
        need(len(matches)==1 and matches[0][-1]==str(policy[key]),'compiler effective GC setting differs')

def run_probe():
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'Python -B -s -S required')
    prep,pp=read(C/'PREPARATION_PROBE.json.gz');need(prep['operation']=='probe','probe-only preparation required')
    owner=Supervisor(prep,pp);failure=None;comparisons=[];objects={};object_pin=None;setup_pin=None;jobs_pin=None
    def timeout(*_):raise TimeoutError('original 300 second complete probe Host deadline')
    previous=signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,owner.deadline-time.monotonic()))
    try:
        verify_preparation(prep);owner.check()
        claim_pin=owner.publish(C/'PROBE_LAUNCH.json.gz',dict(schema='SPOT_PREFIX_GC_PROBE_LAUNCH_V1',
            owner_started=owner.started,owner_pid=os.getpid(),preparation_pin=pp,limits=LIMITS,paths=PATHS,
            operation='probe',transport_started=False));owner.claim_pin=claim_pin
        for path in (C/'probe-worker-logs',C/'probe-tmp'):
            safe(path);need(not path.exists(),'fresh probe worker directory required');path.mkdir()
        env=dict(os.environ,TMPDIR=str(C/'probe-tmp'),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
        env.update({k:'1' for k in THREADS})
        owner.sample();audit_resources(owner,'before',env)
        request=dict(schema='SPOT_PREFIX_GC_PROBE_SETUP_V1',owner_start=owner.started,paths=PATHS,
            preparation_pin=pp,probe_claim_pin=claim_pin,bundle_path=str(C/'PROBE_SETUP_BUNDLE.json.gz'))
        request_pin=owner.publish(C/'PROBE_SETUP_REQUEST.json.gz',request)
        job=dict(label='probe-setup',argv=[prep['tool_aliases']['python'],'-B','-s','-S',str(WORKER),
            '--probe-request-pin',raw_json(request_pin).decode()],cwd=str(C),timeout_seconds=20)
        job_pin=owner.publish(C/'PROBE_SETUP_JOB.json.gz',job)
        row=owner.run(job,env,worker=True,plan_pin=job_pin,plan_index=0)
        row.update(role='probe-setup',request_pin=request_pin)
        summary=summary_from_log(row);need(summary['status']=='PASS_PROBE_SETUP','probe setup success required')
        setup_pin=summary['bundle_pin'];verify(setup_pin);bundle,_=read(setup_pin['path'])
        need(bundle['schema']=='SPOT_PREFIX_GC_PROBE_SETUP_BUNDLE_V1' and
             exact(bundle['request_pin'],request_pin) and bundle['owner_start']==owner.started and
             bundle['source_manifest_sha256']==prep['source_manifest_sha256'],'exact probe setup binding')
        row['report_pin']=setup_pin;owner.bundles.append(setup_pin);owner.requests.append(request_pin)
        jobs=probe_jobs(prep);jobs_pin=owner.publish(C/'PROBE_JOBS.json.gz',jobs)
        native_env=bundle['env'];del bundle
        module_dir=Path(PATHS['build'])/'source/Ganlib/lib/Darwin_arm64/modules'
        safe(module_dir);module_dir.mkdir(parents=True,exist_ok=True);owner.checkpoint(force=True)
        for index,job in enumerate(jobs[:9]):
            result=owner.run(job,native_env,plan_pin=jobs_pin,plan_index=index)
            if index<2:check_gc_settings(result,GC_ZERO if index==0 else GC_FIVE)
        # Every compared run starts with the same immutable input modules and
        # no target object/module output. The source, cwd and -o spelling match.
        for target_index,target in enumerate(PROBE_TARGETS):
            path=Path(PATHS['build'])/'source'/target;source_pin=pin(ROOT/target);staged_pin=pin(path)
            need(staged_pin['sha256']==source_pin['sha256'] and staged_pin['size_bytes']==source_pin['size_bytes'],'canonical probe source equality')
            cwd=path.parent;out=path.with_suffix('.o');module=cwd/(path.stem.lower()+'.mod')
            dependency_pins={str(p):pin(p) for p in sorted(cwd.glob('*.mod')) if p!=module}
            comparison=dict(target=target,cwd=str(cwd),source_pin=source_pin,staged_source_pin=staged_pin,
                dependency_pins=dependency_pins,records=[],byte_equal=False)
            baseline=None
            for repeat,policy in enumerate((GC_ZERO,GC_FIVE,GC_FIVE,GC_ZERO)):
                for output in (out,module):
                    if output.exists():safe(output);output.unlink()
                for expected in dependency_pins.values():verify(expected)
                verify(source_pin);verify(staged_pin);owner.checkpoint(force=True)
                index=9+target_index*4+repeat;job=jobs[index]
                row=owner.run(job,native_env,plan_pin=jobs_pin,plan_index=index)
                op,key=archive_probe_object(objects,out)
                data=out.read_bytes()
                if baseline is None:baseline=data
                need(data==baseline,'object bytes differ between same-context GC runs')
                comparison['records'].append(dict(label=row['label'],gc_policy=policy,object_pin=op,archive_key=key))
                for expected in dependency_pins.values():verify(expected)
            comparison['byte_equal']=True;comparisons.append(comparison)
        object_pin=owner.publish(C/'PROBE_OBJECTS.json.gz',dict(schema='SPOT_PREFIX_GC_OBJECT_ARCHIVE_V1',objects=objects))
        owner.finalizing=True;audit_resources(owner,'after',env)
        for p in prep['source_pins'].values():verify(p)
        for role in prep['tool_pins']:owner.verify_tool(role)
        owner.checkpoint(force=True)
    except BaseException as error:failure=error
    finally:
        with blocked_alarm():
            try:
                if owner.active is not None or owner.pending_process is not None:owner.close_active()
            except BaseException as error:failure=failure or error
            if signal.SIGALRM in signal.sigpending():
                signal.sigwait({signal.SIGALRM});failure=failure or TimeoutError('probe deadline during cleanup')
    closed=owner.active is None and owner.pending_process is None and all((r.get('cleanup') or {}).get('cleanup_complete') is True for r in (*owner.commands,*owner.workers))
    if not closed:failure=failure or Refusal('probe direct child/group not closed')
    report=dict(schema='SPOT_PREFIX_GC_PROBE_V1',status='FAIL_GC_PROBE_RETAINED_NO_TRANSPORT' if failure else 'PASS_GC_PAIRS_NO_TRANSPORT',
        operation='probe',limits=LIMITS,resource_caps=CAPS,paths=PATHS,preparation_pin=pp,probe_claim_pin=locals().get('claim_pin'),
        source_pins=prep['source_pins'],tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],
        source_manifest_sha256=prep['source_manifest_sha256'],jobs_pin=jobs_pin,setup_bundle_pin=setup_pin,
        commands=owner.commands,workers=owner.workers,timeline=owner.timeline,resource_report_pins=owner.resource_report_pins,
        comparisons=comparisons,object_archive_pin=object_pin,all_children_reaped=closed,
        owner_pid=os.getpid(),owner_started=owner.started,finished_monotonic=time.monotonic(),elapsed_seconds=time.monotonic()-owner.started,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),sampled_tree_peak_bytes=owner.sampled_peak,
        conservative_hwm_sum_bytes=owner.conservative_peak,supervisor_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        sampled_peak_process_rows=owner.peak_rows,cpu_usage=cpu_delta(cpu_usage(),owner.cpu_start),supervision_metrics=owner.metrics,
        supervision_metrics_are_inclusive=True,additive_monitor_categories=['owned_tree_scan','owned_fd_scan','process_table_and_tool_identity'],
        final_owned_usage=owner.usage,peak_owned_usage=owner.peak_usage,peak_owned_open_unlinked_bytes=owner.peak_unlinked,
        fd_samples=owner.fd_samples,fd_independent_reap_evidence=owner.fd_reaped,confirmed_gone_fd_processes=owner.departed,
        work_deadline_seconds=290,cleanup_and_final_audit_reserve_seconds=10,
        failure=None if failure is None else error_record(failure),transport_started=False,initialization_started=False,execution_admitted=False)
    try:
        terminal,failed=publish_gate(owner,report,failure);print(json.dumps(terminal),flush=True)
        return 1 if failed else 0
    finally:
        with blocked_alarm():
            signal.setitimer(signal.ITIMER_REAL,0);expired=signal.SIGALRM in signal.sigpending()
            if expired:signal.sigwait({signal.SIGALRM})
            signal.signal(signal.SIGALRM,previous)
        if expired:raise TimeoutError('probe deadline during terminal publication')

def self_check():
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'Python -B -s -S required')
    ps=pin('/bin/ps',tool=True)
    proc=subprocess.run(['/bin/ps','-axo','pid=,ppid=,pgid=,rss='],text=True,capture_output=True,timeout=2)
    need(proc.returncode==0,'process-table permission unavailable')
    rows=select_owned([tuple(map(int,line.split())) for line in proc.stdout.splitlines()],os.getpid())
    def check():
        need(time.monotonic()-STARTED<20 and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<512*MIB,'bounded self check')
    fds=owned_open_unlinked([os.getpid()],check);check();verify(ps,tool=True)
    print(json.dumps(dict(status='PASS_LIGHT_SUPERVISOR_MONITOR_ONLY',elapsed_seconds=time.monotonic()-STARTED,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,process_rows=rows,
        fd_permission_verified=fds['permission_verified'],source_pin=pin(__file__),limits=LIMITS,transport_started=False)))

if __name__=='__main__':
    if sys.argv[1:]==['--self-check']:self_check()
    elif sys.argv[1:]==['--probe']:raise SystemExit(run_probe())
    elif sys.argv[1:]==['--build']:raise SystemExit(run_build())
    else:raise SystemExit('Use --self-check or the separately authorized --build; no runtime operation exists.')
