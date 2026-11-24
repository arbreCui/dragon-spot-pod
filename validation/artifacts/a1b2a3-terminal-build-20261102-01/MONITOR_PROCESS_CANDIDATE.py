"""Unadmitted, childless owned-process observation candidate.

Only the sampling backend is proposed here. This module never launches a tool,
changes group cleanup, waits for a child, signals a child, compiles, or runs
transport. A caller supplies its original shared deadline/RSS checkpoint.
The kernel PID filters are not UID filters: every enumerated member must be
readable and owned; a denied member is a refusal, never an omitted process.
"""
from __future__ import annotations
import ctypes
import errno
import os
import sys
import time

PPID_ONLY = 6
PGRP_ONLY = 2
TASKALLINFO = 2
LIST_CAPACITY = 4096
MAX_OWNED_PIDS = 4096
MAX_BATCHES = 3
RSS_LIMIT = 512 * 2**20
TASK_FIELDS = frozenset(('pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes'))


class Refusal(RuntimeError):
    pass


def need(condition, message):
    if not condition: raise Refusal(message)


def integer(value, *, minimum=0):
    need(type(value) is int and value >= minimum, 'exact bounded nonnegative integer')
    return value


def identity_tuple(row):
    return tuple(row[key] for key in ('pid','uid','ruid','start_sec','start_usec'))


def membership_tuple(row):
    return identity_tuple(row)+(row['ppid'],row['pgid'])


def validate_task(row, pid, uid, ruid):
    need(type(row) is dict and set(row) == TASK_FIELDS, 'exact complete task/BSD record')
    for key in TASK_FIELDS: integer(row[key])
    need(row['pid'] == integer(pid, minimum=1) and row['uid'] == uid and row['ruid'] == ruid,
         'owned PID/UID identity mismatch')
    need(row['pgid'] > 0 and row['start_usec'] < 1000000 and
         row['resident_bytes'] < 2**64, 'bounded task process group/start/RSS')
    return dict(row)


def enforce_rss(rows, limit=RSS_LIMIT):
    integer(limit, minimum=1)
    need(type(rows) is list and rows, 'nonempty complete observed process rows')
    pids=set();total=0
    for row in rows:
        need(type(row) in (tuple,list) and len(row)==4, 'four-column process row')
        for value in row: integer(value)
        need(row[0]>0 and row[0] not in pids and row[2]>0, 'unique positive PID and PGID')
        pids.add(row[0]);total+=row[3]*1024
    need(total < limit, '512 MiB complete sampled tree RSS including equality refused')
    return total


class BSDInfo(ctypes.Structure):
    _fields_=[(n,ctypes.c_uint32) for n in ('flags','status','xstatus','pid','ppid','uid','gid','ruid',
        'rgid','svuid','svgid','rfu')]+[('comm',ctypes.c_char*16),('name',ctypes.c_char*32)]+[
        (n,ctypes.c_uint32) for n in ('nfiles','pgid','pjobc','tdev','tpgid')]+[
        ('nice',ctypes.c_int32),('start_sec',ctypes.c_uint64),('start_usec',ctypes.c_uint64)]


class TaskInfo(ctypes.Structure):
    _fields_=[(n,ctypes.c_uint64) for n in ('virtual_size','resident_size','total_user','total_system',
        'threads_user','threads_system')]+[(n,ctypes.c_int32) for n in ('policy','faults','pageins',
        'cow_faults','messages_sent','messages_received','syscalls_mach','syscalls_unix','csw',
        'threadnum','numrunning','priority')]


class TaskAllInfo(ctypes.Structure):
    _fields_=[('bsd',BSDInfo),('task',TaskInfo)]


class NativeAPI:
    """Independent lazy libproc handle; no changes to any frozen module."""
    def __init__(self, library=None):
        self.library=library
        self.bound=False

    def _library(self):
        need((ctypes.sizeof(BSDInfo),ctypes.sizeof(TaskInfo),ctypes.sizeof(TaskAllInfo))==(136,96,232),
             'installed Darwin arm64 process ABI required')
        if self.library is None:
            need(sys.platform=='darwin', 'Darwin libproc is required')
            self.library=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
        if not self.bound:
            self.library.proc_listpids.argtypes=(ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_int)
            self.library.proc_listpids.restype=ctypes.c_int
            self.library.proc_pidinfo.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_int)
            self.library.proc_pidinfo.restype=ctypes.c_int
            self.bound=True
        return self.library

    def list_ids(self, kind, argument):
        need(kind in (PPID_ONLY,PGRP_ONLY), 'only exact parent/group kernel filters')
        integer(argument,minimum=1)
        need(argument < 2**31, 'PID argument fits Darwin pid_t')
        data=(ctypes.c_int*LIST_CAPACITY)()
        size=ctypes.sizeof(data);lib=self._library();ctypes.set_errno(0)
        got=lib.proc_listpids(kind,argument,data,size);error=ctypes.get_errno()
        need(type(got) is int, 'exact libproc byte count')
        if got <= 0 and error:
            raise OSError(error, 'proc_listpids failed')
        need(error==0 and 0<=got<size and got%ctypes.sizeof(ctypes.c_int)==0,
             'complete untruncated PID filter byte result')
        result=[int(x) for x in data[:got//ctypes.sizeof(ctypes.c_int)]]
        need(all(pid>0 for pid in result) and len(result)==len(set(result)),
             'complete unique positive enumerated process IDs')
        return sorted(result)

    def task_info(self, pid):
        integer(pid,minimum=1);need(pid<2**31,'PID fits Darwin pid_t')
        data=TaskAllInfo();size=ctypes.sizeof(data);lib=self._library();ctypes.set_errno(0)
        got=lib.proc_pidinfo(pid,TASKALLINFO,0,ctypes.byref(data),size);error=ctypes.get_errno()
        if got <= 0 and error:
            raise OSError(error,'proc_pidinfo TASKALLINFO failed')
        need(type(got) is int and got==size and error==0,
             'complete readable combined BSD/task info')
        b=data.bsd
        return dict(pid=int(b.pid),ppid=int(b.ppid),pgid=int(b.pgid),uid=int(b.uid),ruid=int(b.ruid),
            start_sec=int(b.start_sec),start_usec=int(b.start_usec),resident_bytes=int(data.task.resident_size))


class _Unstable(Exception):
    pass


def stable(condition,message):
    if not condition: raise _Unstable(message)


class _Vanished(Exception):
    def __init__(self,pid): self.pid=pid


def validate_reaped(value, pid):
    need(type(value) is dict and value.get('pid')==pid and value.get('state')=='REAPED' and
         value.get('reaped') is True and value.get('exit_status_observed') is True,
         'direct child disappearance requires actual raw wait proof')
    raw=value.get('raw_status');rc=value.get('returncode')
    need(type(raw) is int and 0<=raw<2**16 and type(rc) is int and
         (os.WIFEXITED(raw) or os.WIFSIGNALED(raw)) and os.waitstatus_to_exitcode(raw)==rc,
         'real completed child wait status and decoded returncode')
    return dict(value)


class Backend:
    def __init__(self, check=lambda:None, *, api=None, kill0=None, clock=None, uid=None, ruid=None):
        need(callable(check), 'shared original-clock checkpoint required')
        self.check=check;self.api=api if api is not None else NativeAPI()
        self.kill0=kill0 if kill0 is not None else lambda pid:os.kill(pid,0)
        self.clock=clock if clock is not None else time.monotonic
        self.uid=os.geteuid() if uid is None else integer(uid)
        self.ruid=os.getuid() if ruid is None else integer(ruid)
        # Never discard an identity silently. Reused PIDs are rejected for this
        # backend lifetime; there is intentionally no unrestricted reset API.
        self.seen={};self.owner=None;self.metrics={};self.gone_evidence={}
        self.observed={};self.confirmed_gone=set()

    def _gone(self,pid,error,*,group_query=False):
        need(type(error) is not Refusal and isinstance(error,OSError) and error.errno==errno.ESRCH,
             'unreadable process is not proven gone')
        need(not group_query and pid!=self.owner,'owner/group enumeration cannot disappear silently')
        self.check();self.metrics['kill0_checks']+=1
        try: self.kill0(pid)
        except OSError as observed:
            need(observed.errno==errno.ESRCH,'disappearance independently denied or unknown')
        else: raise Refusal('ESRCH task read contradicted by existing PID')
        self.confirmed_gone.add(pid)
        if pid==self.direct_pid:
            need(callable(self.gone_callback),'missing direct-child raw wait callback')
            self.check();value=self.gone_callback(pid)
            self.gone_evidence[str(pid)]=validate_reaped(value,pid)
        raise _Vanished(pid)

    def _list(self,kind,argument):
        self.check();self.metrics['list_calls']+=1
        try: result=self.api.list_ids(kind,argument)
        except OSError as error: return self._gone(argument,error,group_query=kind==PGRP_ONLY)
        need(type(result) is list and len(result)<LIST_CAPACITY and
             all(type(pid) is int and 0<pid<2**31 for pid in result) and len(result)==len(set(result)),
             'complete unique bounded PID filter result')
        self.check();return sorted(result)

    def _task(self,pid):
        self.check();self.metrics['task_calls']+=1
        try: result=self.api.task_info(pid)
        except OSError as error: return self._gone(pid,error)
        row=validate_task(result,pid,self.uid,self.ruid)
        current=identity_tuple(row)
        need(pid not in self.seen or self.seen[pid]==current,'PID start identity reused or changed')
        need(pid not in self.confirmed_gone,'independently absent PID reappeared')
        self.seen[pid]=current
        prior=self.observed.setdefault(pid,dict(row=row,readings=[]))
        prior['row']=row;prior['readings'].append(row['resident_bytes'])
        self.check();return row

    def _closure(self):
        group=self._list(PGRP_ONLY,self.pgid) if self.pgid is not None else []
        seeds={self.owner,*group};queue=sorted(seeds);rows={};children={}
        while queue:
            pid=queue.pop(0)
            if pid in rows: continue
            need(len(rows)<MAX_OWNED_PIDS,'bounded complete owned process closure')
            rows[pid]=self._task(pid)
            members=self._list(PPID_ONLY,pid);children[pid]=members
            for child in members:
                if child not in rows and child not in queue:queue.append(child)
        for pid,members in children.items():
            stable(all(child in rows and rows[child]['ppid']==pid for child in members),
                 'enumerated parent relation changed or was incomplete')
        stable(all(rows[pid]['pgid']==self.pgid for pid in group), 'enumerated group membership changed')
        # Every in-scope relation observed in task records must occur in its
        # complete kernel-filter list; cross-parent cycles/omissions refuse.
        for pid,row in rows.items():
            if pid!=self.owner and row['ppid'] in rows:
                stable(pid in children[row['ppid']], 'known owned child omitted by kernel filter')
            if self.pgid is not None and row['pgid']==self.pgid:
                stable(pid in group,'known active group member omitted by kernel filter')
        if self.direct_pid is not None:
            if self.direct_pid not in rows and str(self.direct_pid) not in self.gone_evidence:
                self._task(self.direct_pid)
                raise _Unstable('live direct child missing from owned closure')
            if self.direct_pid in rows:
                stable(rows[self.direct_pid]['ppid']==self.owner and
                     (self.pgid is None or rows[self.direct_pid]['pgid']==self.pgid),
                     'direct child original owner/group differs')
        return rows,children,group

    def snapshot(self,owner_pid,active_pgid=None,direct_pid=None,gone=None):
        integer(owner_pid,minimum=1)
        if active_pgid is not None: integer(active_pgid,minimum=1)
        if direct_pid is not None:
            integer(direct_pid,minimum=1);need(direct_pid!=owner_pid,'distinct direct child PID')
        need(self.owner is None or self.owner==owner_pid,'one original supervisor owner')
        self.owner=owner_pid;self.pgid=active_pgid;self.direct_pid=direct_pid;self.gone_callback=gone
        self.gone_evidence={};self.observed={};self.confirmed_gone=set()
        self.metrics=dict(list_calls=0,task_calls=0,kill0_checks=0,batches=0,instability_retries=0,gone_retries=0)
        started=self.clock();disappeared=[];retry_reasons=[]
        for attempt in range(MAX_BATCHES):
            self.check();self.metrics['batches']+=1
            try:
                first,first_children,first_group=self._closure()
                second,second_children,second_group=self._closure()
                stable(set(first)==set(second) and first_children==second_children and first_group==second_group,
                     'two complete process closures/memberships must agree')
                stable(all(membership_tuple(first[pid])==membership_tuple(second[pid]) for pid in first),
                     'stable start/parent/group identity across full closures')
                final={pid:self._task(pid) for pid in sorted(second)}
                stable(all(membership_tuple(second[pid])==membership_tuple(final[pid]) for pid in second),
                     'task identity or membership changed after complete closure')
                identities={};observed_identities={};rows=[];charged_rows=[]
                for pid,observation in sorted(self.observed.items()):
                    values=list(observation['readings']);maximum=max(values);kib=(maximum+1023)//1024
                    row=observation['row']
                    proof=dict(row,identity=list(identity_tuple(row)),rss_observed_bytes=values,
                        charged_bytes=maximum,charged_kib=kib,current=pid in final,
                        disappearance_independently_confirmed=pid in self.confirmed_gone)
                    observed_identities[str(pid)]=proof
                    charged_rows.append((pid,row['ppid'],row['pgid'],kib))
                    if pid in final:
                        identities[str(pid)]=proof;rows.append((pid,row['ppid'],row['pgid'],kib))
                # Failed observations never erase an already sampled peak.
                # Keep historical samples out of current FD membership while
                # charging their per-PID maxima conservatively within this call.
                total=enforce_rss(charged_rows);current_total=enforce_rss(rows)
                self.check();elapsed=self.clock()-started
                need(type(elapsed) in (int,float) and 0<=elapsed<300,'bounded original-owner observation interval')
                return dict(rows=rows,identities=identities,observed_identities=observed_identities,
                    charged_rss_rows=charged_rows,metrics=dict(self.metrics,elapsed_seconds=elapsed),
                    retries=attempt,retry_reasons=retry_reasons,confirmed_gone=disappeared,
                    gone_evidence=dict(self.gone_evidence),owner_pid=self.owner,active_pgid=self.pgid,
                    direct_pid=self.direct_pid,group_members=second_group,
                    children={str(pid):members for pid,members in sorted(second_children.items())},
                    rss_bytes=total,current_rows_rss_bytes=current_total,
                    rss_raw_max_sum_bytes=sum(x['charged_bytes'] for x in observed_identities.values()),
                    rss_rounding='ceil_each_process_bytes_to_KiB',observation_is_not_atomic=True,
                    two_complete_closures_verified=True,final_identity_membership_verified=True,
                    child_process_started=False,group_cleanup_modified=False,execution_admitted=False)
            except _Unstable as unstable:
                self.metrics['instability_retries']+=1
                retry_reasons.append(dict(kind='membership_instability',message=str(unstable)))
                if attempt+1==MAX_BATCHES:
                    raise Refusal('process membership did not stabilize in three complete observations')
            except _Vanished as gone_event:
                disappeared.append(gone_event.pid);self.metrics['gone_retries']+=1
                retry_reasons.append(dict(kind='independently_confirmed_disappearance',pid=gone_event.pid))
                if attempt+1==MAX_BATCHES:raise Refusal('confirmed process churn exceeded three complete observations')
        raise Refusal('no complete owned process observation')
