"""Strict owned-tree candidate: only proved pure additions restart in-batch.

No process or cleanup primitive is introduced. Three uncertain batches, sixteen
combined boundaries, 64 KiB complete diagnostics and the caller's original clock
remain hard limits. A restart is never a successful observation.
"""
from __future__ import annotations
from copy import deepcopy
import errno
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[5]
FROZEN=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02/REBUILD_02/CHURN_CANDIDATE'
sys.path.insert(0,str(FROZEN))
import process_churn_observer as previous
old=previous.old
Refusal,need=previous.Refusal,previous.need
MAX_BATCHES=previous.MAX_BATCHES
MAX_EVENTS=MAX_EXIT_EVENTS=previous.MAX_EXIT_EVENTS
MAX_EVIDENCE_BYTES=previous.MAX_EVIDENCE_BYTES
RSS_LIMIT=previous.RSS_LIMIT
RETRY_YIELD_SECONDS=previous.RETRY_YIELD_SECONDS
validate_exit_boundary_evidence=previous.validate_exit_boundary_evidence
validate_repair_metrics=previous.validate_repair_metrics
SCHEMA='SPOT_PROCESS_TOPOLOGY_BOUNDARY_EVIDENCE_V1'
POLICY=dict(previous.POLICY,topology_boundary='proved-pure-addition-full-restart',
    maximum_combined_boundaries=16,maximum_combined_evidence_bytes=65536,
    addition_acceptance='fresh-consistent-closure-old-identities-and-relations-unchanged',
    completion='two-equal-complete-closures-and-final-task-check',
    refusal_diagnostics='all-uncertain-stage-reason-lists-and-conservative-rss')
TASK_FIELDS={'pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes'}
STAGES={'first_closure','second_closure','closure_comparison','final_task','addition_refresh','pending_reconciliation'}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def same(a,b):return canonical(a)==canonical(b)
def membership(row):return tuple(row[k] for k in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec'))


def frame_reason(frame,owner,pgid,direct,gone):
    """Return a precise incomplete-relation reason; no repair or tolerance."""
    rows,children,group=frame['rows'],frame['children'],frame['group']
    if not frame['complete']:return 'collection_incomplete'
    if str(owner) not in rows:return 'owner_missing'
    if set(children)!=set(rows):return 'children_lists_incomplete'
    for parent,members in children.items():
        for child in members:
            if str(child) not in rows:return 'enumerated_child_not_read'
            if rows[str(child)]['ppid']!=int(parent):return 'enumerated_parent_relation_changed'
    for pid in group:
        if str(pid) not in rows:return 'enumerated_group_member_not_read'
        if rows[str(pid)]['pgid']!=pgid:return 'enumerated_group_relation_changed'
    for key,row in rows.items():
        if row['pid']!=owner and str(row['ppid']) in rows and row['pid'] not in children[str(row['ppid'])]:
            return 'known_owned_child_missing_from_filter'
        if pgid is not None and row['pgid']==pgid and row['pid'] not in group:
            return 'known_active_group_member_missing_from_filter'
    if direct is not None:
        if str(direct) not in rows and str(direct) not in gone:return 'direct_child_not_independently_closed'
        if str(direct) in rows and (rows[str(direct)]['ppid']!=owner or rows[str(direct)]['pgid']!=pgid):
            return 'direct_child_owner_or_group_changed'
    selected={owner}|set(group)
    while True:
        expanded=selected|{row['pid'] for row in rows.values() if row['ppid'] in selected}
        if expanded==selected:break
        selected=expanded
    if selected!={int(key) for key in rows}:return 'unrelated_task_in_closure'
    return None


def pure_additions(before,after,owner,pgid,direct,gone):
    """Prove set expansion, never infer biological/process birth from PID order."""
    if not before['complete'] or frame_reason(after,owner,pgid,direct,gone) is not None:return None
    a,b=before['rows'],after['rows']
    if not set(a)<=set(b) or not set(before['children'])<=set(after['children']):return None
    if any(membership(row)!=membership(b[key]) for key,row in a.items()):return None
    if not set(before['group'])<=set(after['group']):return None
    if any(not set(children)<=set(after['children'][parent]) for parent,children in before['children'].items()):return None
    # Existing enumerated relations must already agree with actual task rows.
    # A stale list may only omit a new relation; it cannot contradict one.
    for parent,children in before['children'].items():
        if any(str(pid) not in a or a[str(pid)]['ppid']!=int(parent) for pid in children):return None
    if any(str(pid) not in a or a[str(pid)]['pgid']!=pgid for pid in before['group']):return None
    relations=[]
    for pid in sorted(set(after['group'])-set(before['group'])):relations.append(['group',pgid,pid])
    for parent,children in sorted(after['children'].items(),key=lambda item:int(item[0])):
        for pid in sorted(set(children)-set(before['children'].get(parent,[]))):relations.append(['child',int(parent),pid])
    if not relations:return None
    # Every added task must be discoverable through an actually refreshed relation.
    represented={row[2] for row in relations}
    if not {int(key) for key in set(b)-set(a)}<=represented:return None
    return relations


def validate_topology_accounting(value):
    events=value.get('topology_evidence');repairs=value.get('topology_repair_records');metrics=value.get('metrics',{})
    need(type(events) is list and type(repairs) is list and
         len(events)+len(value.get('exit_boundary_evidence',[]))<=MAX_EVENTS,'shared bounded topology/exit lists')
    need(len(canonical({k:value[k] for k in ('exit_boundary_evidence','repair_records','topology_evidence','topology_repair_records')}))<=MAX_EVIDENCE_BYTES,
         'shared bounded complete diagnostics')
    wanted=[];uncertain=[]
    for index,event in enumerate(events,1):
        need(type(event) is dict and event.get('seq')==index and type(event['seq']) is int and
             type(event.get('batch')) is int and 1<=event['batch']<=metrics['batches'], 'actual ordered event batch')
        if event.get('decision')=='PROVEN_ADDITION':
            need(event.get('added_relations') and event.get('interruption') is None,'explicit completed addition proof')
            wanted.append(dict(event_seq=index,batch=event['batch'],restart_from='first_closure'))
        elif event.get('decision')=='UNCERTAIN':uncertain.append(event)
        else:need(event.get('decision')=='INTERRUPTED','known incomplete refresh boundary')
    need(same(repairs,wanted) and type(metrics.get('proven_addition_repairs')) is int and
         metrics['proven_addition_repairs']==len(wanted), 'exact addition restart accounting')
    need(len(uncertain)==metrics['instability_retries'] and
         same(value['retry_reasons'],[dict(kind='membership_instability',message=e['reason']) for e in uncertain]),
         'every uncertain batch has its original reason')
    return len(wanted)


class _Boundary(Exception):
    def __init__(self,reason,stage,before,after=None):
        super().__init__(reason);self.reason=reason;self.stage=stage
        self.before=deepcopy(before);self.after=deepcopy(after)


class _Addition(Exception):pass


class Backend(previous.Backend):
    def _payload(self):
        return dict(exit_boundary_evidence=self.exit_boundary_evidence,repair_records=self.repair_records,
                    topology_evidence=self.topology_evidence,topology_repair_records=self.topology_repair_records)

    def _limit(self):
        need(len(self.exit_boundary_evidence)+len(self.topology_evidence)<=MAX_EVENTS,'shared sixteen-boundary limit')
        need(len(canonical(self._payload()))<=MAX_EVIDENCE_BYTES,'shared complete boundary evidence limit')
        self._check_charged()

    def _gone(self,pid,error,*,group_query=False):
        if isinstance(error,OSError) and error.errno==errno.ESRCH:
            if len(self.exit_boundary_evidence)+len(self.topology_evidence)>=MAX_EVENTS:
                self.unrecorded_boundary=dict(stage=self.stage,operation=deepcopy(self.operation),pid=pid,errno=error.errno)
                raise Refusal('shared sixteen-boundary limit before another ESRCH')
        return super()._gone(pid,error,group_query=group_query)

    def _raw_closure(self,stage):
        self.stage=stage
        frame=dict(rows={},children={},group=[],complete=False);self.frame=frame
        group=self._list(old.PGRP_ONLY,self.pgid) if self.pgid is not None else []
        frame['group']=list(group);queue=sorted({self.owner,*group})
        while queue:
            pid=queue.pop(0);key=str(pid)
            if key in frame['rows']:continue
            need(len(frame['rows'])<old.MAX_OWNED_PIDS,'bounded complete owned closure')
            frame['rows'][key]=dict(self._task(pid))
            children=self._list(old.PPID_ONLY,pid);frame['children'][key]=list(children)
            for child in children:
                if str(child) not in frame['rows'] and child not in queue:queue.append(child)
        frame['complete']=True
        if self.direct_pid is not None and str(self.direct_pid) not in frame['rows'] and str(self.direct_pid) not in self.gone_evidence:
            self._task(self.direct_pid)
        return deepcopy(frame)

    def _closed(self,stage):
        frame=self._raw_closure(stage)
        reason=frame_reason(frame,self.owner,self.pgid,self.direct_pid,self.gone_evidence)
        if reason is not None:raise _Boundary(reason,stage,frame)
        return frame

    def _complete_pass(self):
        self.stage='pending_reconciliation';self.frame=dict(rows={},children={},group=[],complete=False)
        for pid in sorted(self.pending):self._task(pid)
        first=self._closed('first_closure');second=self._closed('second_closure')
        self.stage='closure_comparison'
        if set(first['rows'])!=set(second['rows']) or first['children']!=second['children'] or first['group']!=second['group']:
            raise _Boundary('two_complete_closures_differ',self.stage,first,second)
        if any(membership(first['rows'][key])!=membership(second['rows'][key]) for key in first['rows']):
            raise _Boundary('old_task_membership_changed_between_closures',self.stage,first,second)
        self.stage='final_task';final=deepcopy(second);final['complete']=False;self.frame=final
        for key in sorted(second['rows'],key=int):final['rows'][key]=dict(self._task(int(key)))
        final['complete']=True
        if any(membership(second['rows'][key])!=membership(final['rows'][key]) for key in second['rows']):
            raise _Boundary('membership_changed_at_final_task',self.stage,second,final)
        need(not self.pending,'complete pass cannot omit pending PID')
        return ({int(k):v for k,v in final['rows'].items()},
                {int(k):v for k,v in second['children'].items()},second['group'])

    def _event(self,reason,stage,before,after=None):
        if len(self.exit_boundary_evidence)+len(self.topology_evidence)>=MAX_EVENTS:
            self.unrecorded_boundary=dict(stage=stage,operation=None,pid=None,errno=None)
            raise Refusal('shared sixteen-boundary limit before another topology boundary')
        stamp=self.clock()
        value=dict(seq=len(self.topology_evidence)+1,batch=self.metrics['batches'],stage=stage,reason=str(reason),
            before=deepcopy(before),after=deepcopy(after),decision='INTERRUPTED',added_relations=[],
            started_monotonic=stamp,finished_monotonic=stamp,interruption=None,
            partial_observed=previous.previous._partial(self.observed))
        self.topology_evidence.append(value);self._limit();return value

    def _finish(self,event,decision,*,error=None):
        event.update(decision=decision,finished_monotonic=self.clock(),
            interruption=None if error is None else dict(type=type(error).__name__,message=str(error)),
            partial_observed=previous.previous._partial(self.observed))

    def _attempt(self):
        try:return self._complete_pass()
        except _Boundary as boundary:
            event=self._event(boundary.reason,boundary.stage,boundary.before,boundary.after)
            try:
                if event['after'] is None:event['after']=self._raw_closure('addition_refresh')
                additions=pure_additions(event['before'],event['after'],self.owner,self.pgid,self.direct_pid,self.gone_evidence)
                if additions is not None:
                    for relation in additions:
                        identity=old.identity_tuple(event['after']['rows'][str(relation[2])])
                        key=(*relation,*identity)
                        need(key not in self.additions_seen,'same addition cannot buy another restart')
                    for relation in additions:
                        self.additions_seen.add((*relation,*old.identity_tuple(event['after']['rows'][str(relation[2])])))
                    event['added_relations']=additions
                    self.metrics['proven_addition_repairs']+=1
                    self.topology_repair_records.append(dict(event_seq=event['seq'],batch=event['batch'],restart_from='first_closure'))
                    self._finish(event,'PROVEN_ADDITION')
                    raise _Addition()
                self._finish(event,'UNCERTAIN')
                error=old._Unstable(boundary.reason);error.topology_event_recorded=True
                raise error
            except (_Addition,old._Unstable) as error:
                if isinstance(error,old._Unstable) and not getattr(error,'topology_event_recorded',False):
                    self._finish(event,'INTERRUPTED',error=error)
                raise
            except BaseException as error:
                self._finish(event,'INTERRUPTED',error=error);raise

    def _snapshot(self,owner_pid,active_pgid,direct_pid,gone):
        old.integer(owner_pid,minimum=1)
        if active_pgid is not None:old.integer(active_pgid,minimum=1)
        if direct_pid is not None:old.integer(direct_pid,minimum=1);need(direct_pid!=owner_pid,'distinct direct child')
        need(self.owner is None or self.owner==owner_pid,'same owner throughout one backend')
        self.owner,self.pgid,self.direct_pid,self.gone_callback=owner_pid,active_pgid,direct_pid,gone
        self.gone_evidence={};self.observed={};self.confirmed_gone=set();self.additions_seen=set()
        self.metrics=dict(list_calls=0,task_calls=0,kill0_checks=0,batches=0,instability_retries=0,
                          gone_retries=0,confirmed_exit_repairs=0,proven_addition_repairs=0)
        started=self.clock();disappeared=[];reasons=[]
        for attempt in range(MAX_BATCHES):
            self.check();self.metrics['batches']+=1
            while True:
                event_start=len(self.exit_boundary_evidence)
                try:
                    final,children,group=self._attempt()
                    value=super()._result(final,children,group,started,attempt,reasons,disappeared)
                    value.update(topology_evidence=deepcopy(self.topology_evidence),
                                 topology_repair_records=deepcopy(self.topology_repair_records))
                    self._limit();validate_topology_accounting(value);return value
                except _Addition:
                    self._limit();continue
                except old._Vanished as vanished:
                    events=self.exit_boundary_evidence
                    need(len(events)>event_start and events[-1]['pid']==vanished.pid and
                         events[-1]['decision']=='CONFIRMED_GONE' and vanished.pid in self.confirmed_gone,
                         'restart needs a newly proven actual absence')
                    self.metrics['confirmed_exit_repairs']+=1;event=events[-1]
                    self.repair_records.append(dict(event_seq=event['seq'],batch=event['batch'],pid=event['pid'],restart_from='first_closure'))
                    disappeared.append(vanished.pid);self._limit();continue
                except old._Unstable as unstable:
                    if not getattr(unstable,'topology_event_recorded',False):
                        event=self._event(str(unstable),self.stage,self.frame)
                        self._finish(event,'UNCERTAIN')
                    self.metrics['instability_retries']+=1
                    reasons.append(dict(kind='membership_instability',message=str(unstable)))
                    self.retry_reasons=deepcopy(reasons);self._limit()
                    if attempt+1==MAX_BATCHES:raise Refusal('process membership did not stabilize in three complete observations')
                    break
        raise Refusal('no complete process observation')

    def snapshot(self,owner_pid,active_pgid=None,direct_pid=None,gone=None):
        self.exit_boundary_evidence=[];self.pending={};self.repair_records=[]
        self.topology_evidence=[];self.topology_repair_records=[];self.retry_reasons=[]
        self.stage='first_closure';self.frame=dict(rows={},children={},group=[],complete=False)
        self.unrecorded_boundary=None
        try:return self._snapshot(owner_pid,active_pgid,direct_pid,gone)
        except Exception as error:
            value=dict(schema=SCHEMA,status='REFUSED',complete=False,
                cause=dict(type=type(error).__name__,message=str(error)),stage=self.stage,
                last_frame=deepcopy(self.frame),unrecorded_boundary=self.unrecorded_boundary,
                owner_pid=self.owner,active_pgid=self.pgid,direct_pid=self.direct_pid,gone_evidence=deepcopy(self.gone_evidence),
                **deepcopy(self._payload()),pending_pids=sorted(self.pending),retry_reasons=self.retry_reasons,
                partial_observed=previous.previous._partial(self.observed),metrics=dict(self.metrics))
            size=len(canonical(value))
            if size>MAX_EVIDENCE_BYTES:
                core={k:v for k,v in self.metrics.items() if k!='proven_addition_repairs'}
                compact=previous.capacity_refusal_evidence(error,value['partial_observed'],core,
                    self.confirmed_gone,sorted(self.pending),len(self.repair_records),size)
                compact.update(schema=SCHEMA,stage=self.stage,unrecorded_boundary=self.unrecorded_boundary,
                    owner_pid=self.owner,active_pgid=self.pgid,direct_pid=self.direct_pid,gone_evidence=deepcopy(self.gone_evidence),
                    topology_evidence_complete=False,topology_evidence_count=len(self.topology_evidence),
                    topology_evidence_sha256=hashlib.sha256(canonical(self.topology_evidence)).hexdigest(),
                    topology_repair_records_count=len(self.topology_repair_records),
                    topology_repair_records_sha256=hashlib.sha256(canonical(self.topology_repair_records)).hexdigest(),
                    proven_addition_repairs=self.metrics['proven_addition_repairs'])
                value=compact
            need(len(canonical(value))<=MAX_EVIDENCE_BYTES,'bounded refusal always retains conservative RSS')
            error.observation_evidence=value;raise
