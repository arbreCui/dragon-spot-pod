"""Bounded process monitor with independent raw-status recovery.

Successor implementation only. It cannot admit a PLAN, create a claim, or
replay the consumed transport. The original execution module stays frozen.
The caller must separately bind this implementation before any future run.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import resource
import select
import signal
import stat
import subprocess
import sys
import time

import a1b2a3_equation_execution_process as base
import a1b2a3_host_reaping as reaping

RSS_CAP=base.RSS_CAP
HOST_SECONDS=base.HOST_SECONDS
NATIVE_SECONDS=base.NATIVE_SECONDS
LOG_CAP=base.LOG_CAP
POLL_SECONDS=base.POLL_SECONDS
_NATIVE_ATTEMPTED=False
WATCHER_CAP=4096
need=base.need


class _AlreadyExited(Exception):
    """Internal control flow after a genuine raw terminal status."""


def owned_token(pid):
    """Read-only birth/UID observation; never accepts a historical PID file."""
    import a1b2a3_equation_execution_resources as accounting
    data=accounting._process(accounting.libproc(),pid)
    return dict(pid=data[0],uid=data[2],ruid=data[3],start_sec=data[4],start_usec=data[5])


def observe_group(ps_pin,pgid,deadline):
    """Independent full-table observation, separate from signal permissions."""
    remaining=deadline-time.monotonic()
    if remaining<=0:return dict(state='UNKNOWN',reason='CLEANUP_DEADLINE',pgid=pgid)
    base.verify_tool(ps_pin,'ps',full=False)
    result=subprocess.run([ps_pin['path'],'-axo','pid=,ppid=,pgid=,uid='],
        stdin=subprocess.DEVNULL,capture_output=True,text=True,
        env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C'},timeout=min(.4,remaining),check=False)
    need(result.returncode==0 and result.stderr=='' and len(result.stdout.encode())<=base.PS_OUTPUT_CAP,
         'full group table unavailable')
    rows=[];seen=set()
    for line in result.stdout.splitlines():
        if not line.strip():continue
        fields=line.split()
        need(len(fields)==4 and all(x.isascii() and x.isdecimal() for x in fields),'group table shape')
        pid,ppid,group,uid=map(int,fields)
        need(pid>0 and pid not in seen,'group table duplicate PID');seen.add(pid)
        if group==pgid:rows.append(dict(pid=pid,ppid=ppid,pgid=group,uid=uid))
    base.verify_tool(ps_pin,'ps',full=False)
    return dict(state='PRESENT' if rows else 'ABSENT',pgid=pgid,rows=rows,
        observed_monotonic=time.monotonic(),scope='FULL_PROCESS_TABLE_BY_PGID',exit_code_inferred=False)


def watch_parent(read_fd,status_fd,pgid,deadline,token):
    """Cancel/stop/EOF/deadline are explicit; a failed probe cannot skip kill."""
    need(type(read_fd) is int and read_fd>=3 and type(status_fd) is int and status_fd>=3 and
         read_fd!=status_fd and type(pgid) is int and pgid>1 and pgid!=os.getpgrp() and
         base.finite(deadline),'watcher arguments')
    need(type(token) is dict and set(token)=={'pid','uid','ruid','start_sec','start_usec'} and
         all(type(x) is int for x in token.values()) and token['pid']==pgid,'watcher birth identity')
    report=dict(schema='SPOT_HOST_WATCHER_V2',watcher_pid=os.getpid(),target_pid=pgid,
        target_token=token,reason=None,events=[],signal_sent=False,exit_status_observed=False,
        target_exit_time_known=False,started_monotonic=time.monotonic())
    try:
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0:report['reason']='DEADLINE';break
            ready,_,_=select.select([read_fd],[],[],min(.1,remaining))
            if ready:
                message=os.read(read_fd,1)
                if message==b'C':report['reason']='CANCEL';break
                if message in (b'',b'K'):
                    report['reason']='PARENT_EOF' if not message else 'STOP';break
                raise base.Refusal('invalid owner pipe command')
        if report['reason']!='CANCEL':
            # Birth identity protects against signalling a later reused PID.
            # This is an observation immediately before the signal, not an
            # atomic process handle and not a wait/reap observation.
            def event(operation,result,**fields):
                report['events'].append(dict(operation=operation,result=result,at=time.monotonic(),**fields))
            def failure(operation,error):
                event(operation,'ESRCH' if isinstance(error,ProcessLookupError) else 'ERROR',
                    error_type=type(error).__name__,errno=getattr(error,'errno',None),message=str(error)[:160])
            identity_ok=False
            try:
                need(owned_token(pgid)==token,'watcher target identity changed')
                identity_ok=True;event('identity','MATCH')
            except BaseException as error:failure('identity',error)
            if identity_ok:
                group_ok=False
                try:
                    observed=os.getpgid(pgid)
                    group_ok=observed==pgid
                    event('getpgid','MATCH' if group_ok else 'FOREIGN_GROUP',observed_pgid=observed)
                except BaseException as error:failure('getpgid',error)
                fallback=not group_ok
                if group_ok:
                    try:
                        os.killpg(pgid,signal.SIGKILL);report['signal_sent']=True
                        event('killpg','SIGNAL_SYSCALL_SUCCEEDED')
                    except BaseException as error:
                        failure('killpg',error);fallback=True
                if fallback:
                    # A failed group observation cannot suppress an independent
                    # direct-PID action, but an unknown/reused birth identity can.
                    fallback_ok=False
                    try:
                        need(owned_token(pgid)==token,'watcher fallback target identity changed')
                        fallback_ok=True;event('fallback_identity','MATCH')
                    except BaseException as error:failure('fallback_identity',error)
                    if fallback_ok:
                        try:
                            os.kill(pgid,signal.SIGKILL);report['signal_sent']=True
                            event('kill','SIGNAL_SYSCALL_SUCCEEDED')
                        except BaseException as error:failure('kill',error)
    except BaseException as error:
        report['reason']=report['reason'] or 'WATCHER_ERROR'
        report['events'].append(dict(operation='owner_pipe',result='ERROR',error_type=type(error).__name__,
            errno=getattr(error,'errno',None),message=str(error)[:160],at=time.monotonic()))
    finally:
        report['finished_monotonic']=time.monotonic()
        report['status']='REPORTED'
        raw=json.dumps(report,sort_keys=True,allow_nan=False,separators=(',',':')).encode()+b'\n'
        try:
            need(len(raw)<=WATCHER_CAP,'watcher receipt bound')
            os.write(status_fd,raw)
        except (BrokenPipeError,OSError):pass  # Owner may have died; never claim receipt delivery.
        finally:
            os.close(read_fd);os.close(status_fd)
    return report


def read_watcher_receipt(fd,watcher_pid,target_pid,*,target_token=None):
    os.set_blocking(fd,False);parts=[];total=0;eof=False
    while True:
        try:chunk=os.read(fd,WATCHER_CAP+1-total)
        except BlockingIOError:break
        if not chunk:eof=True;break
        parts.append(chunk);total+=len(chunk)
        need(total<=WATCHER_CAP,'watcher receipt byte cap')
    if not eof:return dict(status='INCOMPLETE_OR_UNAVAILABLE',bytes=total,exit_status_inferred=False)
    raw=b''.join(parts)
    if not raw:return dict(status='NOT_OBSERVED',exit_status_inferred=False)
    def pairs(items):
        out={}
        for key,value in items:need(key not in out,'duplicate watcher field');out[key]=value
        return out
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(base.Refusal(x)))
    need(value['schema']=='SPOT_HOST_WATCHER_V2' and value['watcher_pid']==watcher_pid and
         value['target_pid']==target_pid and value['exit_status_observed'] is False,'watcher receipt identity')
    need(value.get('status')=='REPORTED' and value.get('reason') in
         ('CANCEL','STOP','PARENT_EOF','DEADLINE','WATCHER_ERROR') and
         type(value.get('events')) is list and len(value['events'])<=16 and
         all(type(event) is dict for event in value['events']) and
         type(value.get('signal_sent')) is bool and value.get('target_exit_time_known') is False and
         base.finite(value.get('started_monotonic')) and base.finite(value.get('finished_monotonic')) and
         value['finished_monotonic']>=value['started_monotonic'],'watcher receipt fields')
    if target_token is not None:need(value.get('target_token')==target_token,'watcher receipt birth identity')
    return value


def validate_request(*args,**kwargs):
    return base.validate_request(*args,**kwargs)


def monitor_bounded(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,*,python_pin,ps_pin,role):
    global _NATIVE_ATTEMPTED
    need(role in ('readonly_check','native_once','permission_probe'),'monitor role')
    base.validate_request(argv,cwd,stdin_path,log_path,host_started,wall_cap,checkpoint,env,python_pin,ps_pin,role)
    if role=='native_once':need(not _NATIVE_ATTEMPTED,'native attempt consumed')
    report=dict(schema='SPOT_HOST_PROCESS_MONITOR_V2',status='STOPPED_NO_RETRY',role=role,
        owner_pid=os.getpid(),pid=None,returncode=None,raw_status=None,exit_status_observed=False,
        reason=None,group_absent=False,watcher_pid=None,watcher_returncode=None,cleanup_errors=[],
        wall_cap_seconds=wall_cap,host_cap_seconds=HOST_SECONDS,rss_cap_bytes=RSS_CAP,
        sampled_host_tree_peak_bytes=0,sampled_workload_cpu_seconds=0.,samples=0,
        claim_not_handled=True,retry_performed=False,native_launcher_attempted=False,
        cpu_limit_set_by_fd_child=role=='native_once',cpu_limit_verified_by_monitor=False,
        memory_hard_ceiling_proven=False,argv=list(argv),cwd=str(cwd),
        log_path=None if log_path is None else str(log_path),implementation_binds_no_execution_plan=True)
    report['watcher_not_required_already_reaped']=False
    native=watcher=None;read_fd=write_fd=status_read=status_write=None;instream=outstream=None;token=None
    started=time.monotonic();deadline=min(started+wall_cap,host_started+HOST_SECONDS-2)
    report.update(started_monotonic=started,effective_deadline_monotonic=deadline)
    try:
        if stdin_path is not None:
            fd=os.open(stdin_path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            instream=os.fdopen(fd,'rb')
            need(stat.S_ISREG(os.fstat(fd).st_mode) and os.fstat(fd).st_nlink==1,
                 'stdin open is not ordinary single-link file')
        if log_path is not None:
            outstream=os.fdopen(os.open(log_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb')
        checkpoint()
        if role=='native_once':_NATIVE_ATTEMPTED=True;report['native_launcher_attempted']=True
        process=subprocess.Popen(argv,cwd=cwd,stdin=instream or subprocess.DEVNULL,
            stdout=outstream or subprocess.DEVNULL,stderr=subprocess.STDOUT,env=env,
            close_fds=True,start_new_session=True)
        native=reaping.OwnedChild(process,'native');report['pid']=native.pid
        try:token=owned_token(native.pid)
        except BaseException as error:
            report['initial_identity_error']=dict(error_type=type(error).__name__,
                errno=getattr(error,'errno',None),message=str(error))
            # macOS may no longer expose birth information for a zombie. A
            # terminal wait status is stronger evidence; never invent a token
            # or start a watcher targeting a PID that has already been reaped.
            if native.poll('initial_identity_failure')['state']=='REAPED':
                report['reason']='EXITED' if native.returncode==0 else 'NONZERO_EXIT'
                report['watcher_not_required_already_reaped']=True
                report['watcher_receipt']=dict(status='NOT_REQUIRED_ALREADY_REAPED',exit_status_inferred=False)
                raise _AlreadyExited()
            raise
        read_fd,write_fd=os.pipe();status_read,status_write=os.pipe()
        watcher_argv=[python_pin['path'],'-B','-s','-S',str(Path(__file__).absolute()),'--watch-parent',
            str(read_fd),str(status_write),str(native.pid),repr(deadline),json.dumps(token,separators=(',',':'))]
        child=subprocess.Popen(watcher_argv,cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,env=env,close_fds=True,pass_fds=(read_fd,status_write),start_new_session=True)
        os.close(read_fd);read_fd=None;os.close(status_write);status_write=None
        watcher=reaping.OwnedChild(child,'watcher');report['watcher_pid']=watcher.pid
        need(native.ownership_valid,'isolated owned workload required')
        need(watcher.ownership_valid,'isolated owned watcher required')
        while True:
            checkpoint();now=time.monotonic()
            peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
            need(now-host_started<HOST_SECONDS-2 and peak<RSS_CAP,'Host time/RSS cap reached')
            if now>=deadline:report['reason']='WALL_CAP';break
            state=native.poll('monitor_native')
            if state['state']=='REAPED':
                report['reason']='EXITED' if native.returncode==0 else 'NONZERO_EXIT';break
            need(state['state']=='RUNNING','native raw status unavailable')
            witness=watcher.poll('monitor_watcher')
            if witness['state']!='RUNNING':
                report['reason']='WALL_CAP' if time.monotonic()>=deadline else 'WATCHER_EXITED_EARLY';break
            snapshot=base.sample_tree(ps_pin,os.getpid(),deadline)
            report['samples']+=1
            report['sampled_host_tree_peak_bytes']=max(report['sampled_host_tree_peak_bytes'],snapshot['rss_bytes'])
            need(snapshot['rss_bytes']<RSS_CAP,'sampled Host tree RSS cap reached')
            observe=getattr(checkpoint,'observe_processes',None)
            if callable(observe):
                live={os.getpid()}
                if native.poll('fd_native')['state']=='RUNNING':live.add(native.pid)
                if watcher.poll('fd_watcher')['state']=='RUNNING':live.add(watcher.pid)
                observe(dict(snapshot,processes=[row for row in snapshot['processes'] if row['pid'] in live],
                    owned_live_pids=sorted(live),workload_pid=native.pid,watcher_pid=watcher.pid,
                    process_table_excludes_finished_ps_helper=True,rss_bytes_is_entire_sampled_host_subtree=True))
            workload=next((x for x in snapshot['processes'] if x['pid']==native.pid),None)
            if workload:
                need(not base.workload_children(snapshot['processes'],native.pid),'workload descendants refused')
                report['sampled_workload_cpu_seconds']=max(report['sampled_workload_cpu_seconds'],workload['cpu_seconds'])
            else:need(native.poll('missing_native')['state']=='REAPED','live native absent from snapshot')
            if role=='native_once' and report['sampled_workload_cpu_seconds']>=20:report['reason']='CPU_CAP';break
            if outstream is not None:need(os.fstat(outstream.fileno()).st_size<LOG_CAP,'log cap')
            if role=='permission_probe':report['reason']='PROBE_VERIFIED';break
            remaining=deadline-time.monotonic()
            if remaining>0:time.sleep(min(POLL_SECONDS,remaining))
    except _AlreadyExited:
        pass
    except BaseException as error:
        report['reason']=report['reason'] or type(error).__name__+': '+str(error)
    finally:
        report['cleanup_started_seconds']=time.monotonic()-started
        cleanup_deadline=min(time.monotonic()+2,host_started+HOST_SECONDS)
        def close_owner_pipe():
            nonlocal write_fd
            if write_fd is not None:
                fd=write_fd;write_fd=None
                try:os.write(fd,b'C' if native is not None and native.reaped else b'K')
                finally:os.close(fd)
        try:
            cleanup=reaping.cleanup_owned(native,watcher,deadline=cleanup_deadline,close_pipe=close_owner_pipe,
                observe_group=lambda pgid:observe_group(ps_pin,pgid,cleanup_deadline))
            report['cleanup']=cleanup
            if native is not None:
                report.update(returncode=native.returncode,raw_status=native.snapshot().get('raw_status'),
                    exit_status_observed=native.reaped)
            if watcher is not None:report['watcher_returncode']=watcher.returncode
            report['group_absent']=cleanup.get('group_observations',{}).get('native',{}).get('state')=='ABSENT' if native else True
            report['cleanup_errors']=cleanup['issues']
        except BaseException as error:
            report['cleanup_errors'].append(dict(stage='cleanup_internal',error_type=type(error).__name__,
                errno=getattr(error,'errno',None),message=str(error)))
        if status_write is not None:
            fd=status_write;status_write=None
            try:os.close(fd)
            except OSError as error:
                report['cleanup_errors'].append(dict(stage='close_parent_status_writer',errno=error.errno,message=str(error)))
        if status_read is not None:
            try:report['watcher_receipt']=read_watcher_receipt(status_read,report['watcher_pid'],report['pid'],target_token=token)
            except BaseException as error:
                report['watcher_receipt']=dict(status='REFUSED',error_type=type(error).__name__,message=str(error))
        receipt=report.get('watcher_receipt',{})
        report['watcher_protocol_complete']=(watcher is not None and watcher.reaped and
            watcher.returncode==0 and receipt.get('status')=='REPORTED' and
            receipt.get('reason') in ('CANCEL','STOP','PARENT_EOF','DEADLINE'))
        actions=receipt.get('events',[])
        matched=any(e.get('operation')=='identity' and e.get('result')=='MATCH' for e in actions)
        signalled=any(e.get('operation') in ('kill','killpg') and e.get('result') in
            ('SIGNAL_SYSCALL_SUCCEEDED','ESRCH') for e in actions)
        report['watcher_protection_confirmed']=(report['watcher_protocol_complete'] and
            ((receipt.get('reason')=='CANCEL' and native is not None and native.reaped) or
             (matched and signalled)))
        if watcher is not None and not report['watcher_protocol_complete']:
            report['cleanup_errors'].append(dict(stage='watcher_receipt',result='INCOMPLETE_OR_FAILED'))
        # Final checks are independent; neither can suppress raw-status recovery.
        for label,tool_pin in (('python',python_pin),('ps',ps_pin)):
            try:base.verify_tool(tool_pin,label,full=False)
            except BaseException as error:
                report['cleanup_errors'].append(dict(stage='final_tool_'+label,
                    error_type=type(error).__name__,message=str(error)))
        for fd in (read_fd,write_fd,status_read,status_write):
            if fd is not None:
                try:os.close(fd)
                except OSError as error:report['cleanup_errors'].append(dict(stage='close_fd',errno=error.errno,message=str(error)))
        for stream in (instream,outstream):
            if stream is not None:
                try:
                    if stream is outstream:
                        report['log_bytes']=os.fstat(stream.fileno()).st_size
                        if report['log_bytes']>=LOG_CAP:
                            report['cleanup_errors'].append(dict(stage='final_log',result='LOG_CAP_REACHED',
                                bytes=report['log_bytes'],cap_bytes=LOG_CAP))
                    stream.close()
                except OSError as error:report['cleanup_errors'].append(dict(stage='close_stream',errno=error.errno,message=str(error)))
        report.update(elapsed_seconds=time.monotonic()-started,host_elapsed_seconds=time.monotonic()-host_started)
    cleanup_ok=report.get('cleanup',{}).get('cleanup_complete',False)
    report['cleanup_complete']=cleanup_ok
    protected=(report['watcher_protection_confirmed'] or
        (report['watcher_not_required_already_reaped'] and role!='permission_probe'))
    if cleanup_ok and protected and not report['cleanup_errors']:
        if report['reason']=='EXITED' and report['returncode']==0:report['status']='PASS_EXIT_ZERO'
        elif role=='permission_probe' and report['reason']=='PROBE_VERIFIED':report['status']='PASS_SAME_HOST_PERMISSION_PREFLIGHT'
    return report


def preflight_probe(python_pin,ps_pin,cwd,host_started,checkpoint,env):
    r=monitor_bounded([python_pin['path'],'-B','-s','-S','-c',base.PROBE_CODE],cwd,None,None,
        host_started,5,checkpoint,env,python_pin=python_pin,ps_pin=ps_pin,role='permission_probe')
    r.update(execution_claim_created=False,native_started=False,probe_is_not_engineering_attempt=True)
    if r['status']!='PASS_SAME_HOST_PERMISSION_PREFLIGHT':raise base.ProbeRefusal(r)
    return r


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False);parser.add_argument('--watch-parent',nargs=5,required=True)
    fd,status,pgid,deadline,token=parser.parse_args().watch_parent
    watch_parent(int(fd),int(status),int(pgid),float(deadline),json.loads(token))

if __name__=='__main__':main()
