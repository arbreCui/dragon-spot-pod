"""One bounded Python launcher, then same-PID Dragon; no work on import.

The execution owner authenticates PLAN/claim/FD launcher and disk accounting.
This module never creates a claim, never retries, and never imports old Hosts.
The independent watcher kills the workload group at its absolute deadline or
on owner-pipe EOF. RSS is sampled for the entire owner process subtree; this
is a sampled limit, not an OS hard RSS ceiling.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import select
import signal
import stat
import subprocess
import sys
import time

RSS_CAP=512*2**20
HOST_SECONDS=300
NATIVE_SECONDS=20
LOG_CAP=32*2**20
PS_OUTPUT_CAP=4*2**20
POLL_SECONDS=0.1
THREAD_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
PROBE_CODE='import time; time.sleep(10)'
_NATIVE_ATTEMPTED=False


class Refusal(RuntimeError): pass


class ProbeRefusal(Refusal):
    def __init__(self,report):
        self.report=report
        super().__init__('same-Host permission preflight failed: '+str(report.get('reason')))


def need(value,message):
    if not value: raise Refusal(message)


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def identity(info):
    return [info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_size,
            info.st_mtime_ns,info.st_ctime_ns]


def ordinary_path(value,*,directory=False):
    need(type(value) in (str,Path) or isinstance(value,Path),'path value required')
    path=Path(value)
    need(path.is_absolute() and '..' not in path.parts,'absolute path required')
    for part in (path,*path.parents):
        if os.path.lexists(part): need(not part.is_symlink(),'symlink refused')
    if directory: need(path.is_dir() and path.stat().st_uid==os.getuid(),'owned ordinary directory required')
    return path


def require_tool_stat(path,info,role):
    need(stat.S_ISREG(info.st_mode) and info.st_mode&0o111 and
         not info.st_mode&0o022,'ordinary executable tool required')
    if role=='ps':
        need(str(path)=='/bin/ps' and info.st_uid==0 and info.st_nlink==1,
             'root-owned single-link /bin/ps required')
    elif role=='python':
        need(str(path)=='${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12' and
             info.st_uid in (os.getuid(),0) and info.st_nlink in (1,2),'fixed Python ownership/link contract')
    else: raise Refusal('unknown tool role')


def verify_tool(pin,role,*,full=True):
    need(type(pin) is dict and set(pin)=={'path','sha256','size_bytes','identity'},'tool full pin required')
    path=ordinary_path(pin['path']);before=path.lstat()
    need(type(pin['identity']) is list and len(pin['identity'])==7 and
         all(type(n) is int for n in pin['identity']) and identity(before)==pin['identity'],
         'tool current7 differs')
    need(type(pin['size_bytes']) is int and pin['size_bytes']==before.st_size and
         type(pin['sha256']) is str and len(pin['sha256'])==64 and
         all(ch in '0123456789abcdef' for ch in pin['sha256']),'tool content pin invalid')
    require_tool_stat(path,before,role)
    if full:
        digest=hashlib.sha256();count=0
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
            need(identity(os.fstat(stream.fileno()))==pin['identity'],'tool open race')
            while block:=stream.read(2**20): digest.update(block);count+=len(block)
            need(identity(os.fstat(stream.fileno()))==pin['identity'],'tool changed during hashing')
        need(count==pin['size_bytes'] and digest.hexdigest()==pin['sha256'],'tool SHA differs')
    need(identity(path.lstat())==pin['identity'],'tool pathname changed')
    return path


def cpu_seconds(text):
    import re
    match=re.fullmatch(r'(?:(\d+)-)?(\d+):(\d{2})(?::(\d{2}))?(?:\.(\d+))?',text)
    need(match is not None,'invalid ps CPU time')
    days,a,b,c,fraction=match.groups();fraction=float('0.'+(fraction or '0'))
    need(int(b)<60 and (c is None or int(c)<60),'invalid ps CPU component')
    need(days is None or c is not None,'day CPU time requires hours')
    value=(int(days or 0)*86400 + (int(a)*60+int(b) if c is None else
                                 int(a)*3600+int(b)*60+int(c)) + fraction)
    need(math.isfinite(value),'nonfinite CPU time')
    return value


def parse_process_table(text,root_pid):
    need(type(text) is str and len(text.encode())<=PS_OUTPUT_CAP,'ps output bound')
    need(type(root_pid) is int and root_pid>1,'owner PID required')
    rows={}
    for line in text.splitlines():
        if not line.strip(): continue
        fields=line.split();need(len(fields)==4,'ps table shape')
        need(all(x.isascii() and x.isdecimal() for x in fields[:3]),'ps integer fields')
        pid,ppid,rss=map(int,fields[:3]);need(pid>0 and pid not in rows,'duplicate or invalid ps PID')
        rows[pid]=dict(pid=pid,ppid=ppid,rss_bytes=rss*1024,cpu_seconds=cpu_seconds(fields[3]))
    need(root_pid in rows,'owner absent from ps table')
    selected={root_pid}
    while True:
        more={pid for pid,row in rows.items() if row['ppid'] in selected}
        updated=selected|more
        if updated==selected: break
        selected=updated
    own=[rows[pid] for pid in sorted(selected)]
    return dict(rss_bytes=sum(r['rss_bytes'] for r in own),processes=own,
                process_count=len(own),root_pid=root_pid)


def workload_children(rows,pid):
    """Any workload descendant violates the fixed same-PID launcher contract."""
    selected={pid}
    while True:
        updated=selected|{r['pid'] for r in rows if r['ppid'] in selected}
        if updated==selected: return sorted(selected-{pid})
        selected=updated


def sample_tree(ps_pin,host_pid,deadline):
    verify_tool(ps_pin,'ps',full=False)
    remaining=deadline-time.monotonic();need(remaining>0,'wall cap reached before ps')
    result=subprocess.run([ps_pin['path'],'-axo','pid=,ppid=,rss=,time='],
        stdin=subprocess.DEVNULL,capture_output=True,text=True,
        env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C'},timeout=min(1.,remaining),check=False)
    need(type(result.returncode) is int and result.returncode==0 and result.stderr=='',
         'same-scope ps denied or failed')
    verify_tool(ps_pin,'ps',full=False)
    return parse_process_table(result.stdout,host_pid)


def group_absent(pgid):
    need(type(pgid) is int and pgid>1 and pgid!=os.getpgrp(),'isolated owned group required')
    try: os.killpg(pgid,0)
    except ProcessLookupError: return True
    return False


def kill_group(pgid):
    need(type(pgid) is int and pgid>1 and pgid!=os.getpgrp(),'refuse owner group signal')
    try: os.killpg(pgid,signal.SIGKILL)
    except ProcessLookupError: pass


def watch_parent(read_fd,pgid,deadline):
    """Fixed stdlib-only child. EOF or absolute deadline kills one group."""
    need(type(read_fd) is int and read_fd>=3 and type(pgid) is int and pgid>1 and
         finite(deadline),'watcher arguments')
    try:
        while not group_absent(pgid):
            remaining=deadline-time.monotonic()
            if remaining<=0: break
            ready,_,_=select.select([read_fd],[],[],min(0.1,remaining))
            if ready and not os.read(read_fd,1): break
    finally:
        try: kill_group(pgid)
        finally: os.close(read_fd)


def validate_request(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,python_pin,ps_pin,role):
    need(role in ('readonly_check','native_once','permission_probe'),'monitor role')
    need(type(argv) is list and argv and all(type(x) is str and '\0' not in x for x in argv),
         'explicit argv required')
    need(argv[0]==python_pin['path'] and argv[1:4]==['-B','-s','-S'],'fixed isolated Python launcher required')
    need(callable(checkpoint),'owner resource checkpoint required')
    need(finite(host_started) and 0<host_started<=time.monotonic() and finite(wall_cap) and
         0<wall_cap<=HOST_SECONDS,'bounded monotonic time contract')
    need(role!='native_once' or wall_cap==NATIVE_SECONDS,'native wall cap must be 20 seconds')
    need(type(env) is dict and all(type(k) is str and type(v) is str for k,v in env.items()),'explicit environment required')
    need(all(env.get(k)=='1' for k in THREAD_KEYS) and env.get('PYTHONDONTWRITEBYTECODE')=='1' and
         env.get('PYTHONNOUSERSITE')=='1','single-thread isolated environment required')
    need(not any(k.startswith(('DYLD_','LD_')) for k in env),'loader injection forbidden')
    need(set(env)<=set(THREAD_KEYS)|{'PYTHONDONTWRITEBYTECODE','PYTHONNOUSERSITE',
         'PATH','HOME','LANG','LC_ALL'},'unplanned inherited environment forbidden')
    need(env.get('PATH')=='/usr/bin:/bin' and env.get('LANG')=='C' and env.get('LC_ALL')=='C',
         'fixed system lookup and numeric locale required')
    ordinary_path(cwd,directory=True)
    if stdin_path is not None:
        path=ordinary_path(stdin_path);need(path.is_file() and path.stat().st_nlink==1,'ordinary stdin required')
    if log_path is not None:
        path=ordinary_path(log_path);ordinary_path(path.parent,directory=True)
        need(not os.path.lexists(path),'exclusive new log required')
    else: need(role=='permission_probe','persistent log required')
    verify_tool(python_pin,'python');verify_tool(ps_pin,'ps');checkpoint()
    need(time.monotonic()-host_started<HOST_SECONDS-2,'Host cleanup time reserve')
    if role=='native_once':
        need(time.monotonic()-host_started<HOST_SECONDS-wall_cap-2,'full native wall and cleanup reserve required')


def _monitor(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,*,python_pin,ps_pin,role):
    global _NATIVE_ATTEMPTED
    validate_request(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,python_pin,ps_pin,role)
    if role=='native_once': need(not _NATIVE_ATTEMPTED,'native attempt already consumed in this Host')
    process=watcher=None;read_fd=write_fd=None;instream=outstream=None
    report=dict(schema='A1B2A3_EQUATION_PROCESS_MONITOR_V1',status='STOPPED_NO_RETRY',role=role,
        owner_pid=os.getpid(),pid=None,returncode=None,reason=None,group_absent=False,
        wall_cap_seconds=wall_cap,host_cap_seconds=HOST_SECONDS,rss_cap_bytes=RSS_CAP,
        sampled_host_tree_peak_bytes=0,sampled_workload_cpu_seconds=0.,samples=0,
        claim_not_handled=True,retry_performed=False,cpu_limit_set_by_fd_child=role=='native_once',
        cpu_limit_verified_by_monitor=False,memory_hard_ceiling_proven=False,
        argv=list(argv),cwd=str(cwd),log_path=None if log_path is None else str(log_path),
        watcher_pid=None,watcher_returncode=None,cleanup_errors=[],same_host_process_scope=True)
    started=time.monotonic();deadline=min(started+wall_cap,host_started+HOST_SECONDS-1)
    report['started_monotonic']=started;report['effective_deadline_monotonic']=deadline
    try:
        if stdin_path is not None:
            fd=os.open(stdin_path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            instream=os.fdopen(fd,'rb')
            need(stat.S_ISREG(os.fstat(fd).st_mode) and os.fstat(fd).st_nlink==1,
                 'stdin open is not ordinary single-link file')
        if log_path is not None:
            outstream=os.fdopen(os.open(log_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb')
        checkpoint()
        if role=='native_once': _NATIVE_ATTEMPTED=True
        process=subprocess.Popen(argv,cwd=cwd,stdin=instream or subprocess.DEVNULL,
            stdout=outstream or subprocess.DEVNULL,stderr=subprocess.STDOUT,
            env=env,close_fds=True,start_new_session=True)
        report['pid']=process.pid
        need(process.pid>1 and os.getpgid(process.pid)==process.pid,'isolated workload group required')
        read_fd,write_fd=os.pipe()
        watcher_argv=[python_pin['path'],'-B','-s','-S',str(Path(__file__).absolute()),
            '--watch-parent',str(read_fd),str(process.pid),repr(deadline)]
        watcher=subprocess.Popen(watcher_argv,cwd=cwd,stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,
            close_fds=True,pass_fds=(read_fd,),start_new_session=True)
        report['watcher_pid']=watcher.pid;report['watcher_argv']=watcher_argv
        os.close(read_fd);read_fd=None
        while True:
            checkpoint()
            now=time.monotonic()
            own_peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
            need(now-host_started<HOST_SECONDS and own_peak<RSS_CAP,'Host wall/RSS cap reached')
            if now>=deadline:
                report['reason']='WALL_CAP';break
            rc=process.poll()
            if rc is not None:
                report['reason']='EXITED' if rc==0 else 'NONZERO_EXIT';break
            need(watcher.poll() is None,'liveness watcher exited while workload alive')
            snapshot=sample_tree(ps_pin,os.getpid(),deadline)
            report['samples']+=1
            report['sampled_host_tree_peak_bytes']=max(report['sampled_host_tree_peak_bytes'],snapshot['rss_bytes'])
            observe=getattr(checkpoint,'observe_processes',None)
            if callable(observe):
                live={os.getpid()}
                if process.poll() is None: live.add(process.pid)
                if watcher.poll() is None: live.add(watcher.pid)
                observation=dict(snapshot,
                    processes=[row for row in snapshot['processes'] if row['pid'] in live],
                    owned_live_pids=sorted(live),workload_pid=process.pid,watcher_pid=watcher.pid,
                    process_table_excludes_finished_ps_helper=True,
                    rss_bytes_is_entire_sampled_host_subtree=True)
                observe(observation)
            workload=next((row for row in snapshot['processes'] if row['pid']==process.pid),None)
            if workload is None:
                need(process.poll() is not None,'live workload absent from Host subtree')
                continue
            need(not workload_children(snapshot['processes'],process.pid),
                 'unexpected workload descendant; fixed single-process launcher required')
            report['sampled_workload_cpu_seconds']=max(report['sampled_workload_cpu_seconds'],workload['cpu_seconds'])
            need(snapshot['rss_bytes']<RSS_CAP,'sampled Host subtree 512 MiB RSS cap reached')
            if role=='native_once' and workload['cpu_seconds']>=NATIVE_SECONDS:
                report['reason']='CPU_CAP';break
            if log_path is not None: need(os.fstat(outstream.fileno()).st_size<LOG_CAP,'32 MiB log cap reached')
            if role=='permission_probe':
                need(workload['rss_bytes']>0 and watcher.pid in {r['pid'] for r in snapshot['processes']},
                     'positive live probe and watcher must both be observed')
                report['reason']='PROBE_VERIFIED';break
            remaining=deadline-time.monotonic()
            if remaining>0:
                try: process.wait(timeout=min(POLL_SECONDS,remaining))
                except subprocess.TimeoutExpired: pass
    except BaseException as error:
        report['reason']=report['reason'] or type(error).__name__+': '+str(error)
    finally:
        report['cleanup_started_seconds']=time.monotonic()-started
        if process is not None:
            try:
                if not group_absent(process.pid): kill_group(process.pid)
                process.wait(timeout=1.)
                report['returncode']=process.returncode
                report['group_absent']=group_absent(process.pid)
                need(report['group_absent'],'owned workload group survived cleanup')
            except BaseException as error: report['cleanup_errors'].append(repr(error))
        else: report['group_absent']=True
        for fd in (read_fd,write_fd):
            if fd is not None:
                try: os.close(fd)
                except OSError as error: report['cleanup_errors'].append(repr(error))
        if watcher is not None:
            try:
                try: watcher.wait(timeout=1.)
                except subprocess.TimeoutExpired:
                    watcher.kill();watcher.wait(timeout=1.)
                report['watcher_returncode']=watcher.returncode
                report['watcher_group_absent']=group_absent(watcher.pid)
                need(report['watcher_group_absent'],'watcher group survived cleanup')
            except BaseException as error: report['cleanup_errors'].append(repr(error))
        try:
            if outstream is not None:
                report['log_bytes']=os.fstat(outstream.fileno()).st_size
                need(report['log_bytes']<LOG_CAP,'32 MiB final log cap reached')
            verify_tool(python_pin,'python',full=False);verify_tool(ps_pin,'ps',full=False)
            report['tool_current7_unchanged']=True
        except BaseException as error:
            report['reason']='FINAL_GATE: '+repr(error)
        for stream in (instream,outstream):
            if stream is not None:
                try: stream.close()
                except OSError as error: report['cleanup_errors'].append(repr(error))
        report['elapsed_seconds']=time.monotonic()-started
        report['host_elapsed_seconds']=time.monotonic()-host_started
        report['native_launcher_attempted']=role=='native_once' and _NATIVE_ATTEMPTED
    if not report['cleanup_errors'] and report['group_absent']:
        if role=='permission_probe' and report['reason']=='PROBE_VERIFIED' and report['elapsed_seconds']<5:
            report['status']='PASS_SAME_HOST_PERMISSION_PREFLIGHT'
        elif report['reason']=='EXITED' and report['returncode']==0:
            report['status']='PASS_EXIT_ZERO'
    return report


def monitor_bounded(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,*,python_pin,ps_pin,role):
    need(role in ('readonly_check','native_once'),'public monitor role')
    return _monitor(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,
                    python_pin=python_pin,ps_pin=ps_pin,role=role)


def preflight_probe(python_pin,ps_pin,cwd,host_started,checkpoint,env):
    command=[python_pin['path'],'-B','-s','-S','-c',PROBE_CODE]
    report=_monitor(command,cwd,None,None,host_started,5,checkpoint,env,
                    python_pin=python_pin,ps_pin=ps_pin,role='permission_probe')
    report.update(execution_claim_created=False,native_started=False,
                  probe_is_not_engineering_attempt=True)
    if report['status']!='PASS_SAME_HOST_PERMISSION_PREFLIGHT': raise ProbeRefusal(report)
    return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--watch-parent',nargs=3,required=True)
    fd,pgid,deadline=parser.parse_args().watch_parent
    watch_parent(int(fd),int(pgid),float(deadline))


if __name__=='__main__': main()
