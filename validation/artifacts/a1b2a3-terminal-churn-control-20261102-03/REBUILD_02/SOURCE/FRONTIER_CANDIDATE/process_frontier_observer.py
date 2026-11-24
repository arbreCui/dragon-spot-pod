"""Pure frontier candidate; a growing frame can restart, never finish a sample.

Only complete raw calls with monotone actual identities/relations qualify.
Previously omitted relations must be supplied; all newly omitted relations must
refer to newly read PIDs. Three uncertain batches, shared16/64KiB, original
clock, conservative RSS and the final double closure are unchanged.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import process_topology_observer as parent
ROOT=parent.ROOT
old=parent.old
Refusal,need=parent.Refusal,parent.need
canonical,same,membership=parent.canonical,parent.same,parent.membership
MAX_BATCHES,MAX_EVENTS,MAX_EVIDENCE_BYTES,RSS_LIMIT=parent.MAX_BATCHES,parent.MAX_EVENTS,parent.MAX_EVIDENCE_BYTES,parent.RSS_LIMIT
MAX_EXIT_EVENTS=MAX_EVENTS
RETRY_YIELD_SECONDS=parent.RETRY_YIELD_SECONDS
STAGES=parent.STAGES
validate_exit_boundary_evidence=parent.validate_exit_boundary_evidence
validate_repair_metrics=parent.validate_repair_metrics
SCHEMA='SPOT_PROCESS_FRONTIER_BOUNDARY_EVIDENCE_V1'
POLICY=dict(parent.POLICY,frontier_boundary='proved-monotone-raw-frontier-full-restart',
    frontier_not_closed=True,frontier_missing='all-old-holes-filled-new-holes-only-new-task-pids',
    frontier_accounting='same-shared-sixteen-boundaries-and64KiB-no-extra-attempts')


def raw_holes(frame,owner,pgid,direct,gone):
    """Return omitted known relations, or None for any other inconsistency."""
    if not frame['complete']:return None
    rows,children,group=frame['rows'],frame['children'],frame['group']
    if str(owner) not in rows or set(rows)!=set(children):return None
    if any(str(pid) not in rows or rows[str(pid)]['ppid']!=int(ppid)
           for ppid,ids in children.items() for pid in ids):return None
    if any(str(pid) not in rows or rows[str(pid)]['pgid']!=pgid for pid in group):return None
    if direct is not None:
        if str(direct) not in rows and str(direct) not in gone:return None
        if str(direct) in rows and (rows[str(direct)]['ppid']!=owner or rows[str(direct)]['pgid']!=pgid):return None
    selected={owner}|set(group)
    while True:
        nxt=selected|{row['pid'] for row in rows.values() if row['ppid'] in selected}
        if nxt==selected:break
        selected=nxt
    if selected!={int(k) for k in rows}:return None
    holes=[]
    for pid,row in sorted(rows.items(),key=lambda item:int(item[0])):
        if pgid is not None and row['pgid']==pgid and row['pid'] not in group:
            holes.append(['group',pgid,row['pid']])
        if row['pid']!=owner and str(row['ppid']) in rows and row['pid'] not in children[str(row['ppid'])]:
            holes.append(['child',row['ppid'],row['pid']])
    return holes


def frontier_additions(before,after,owner,pgid,direct,gone):
    """Pure predicate: a not-yet-closed frontier earns only a full restart."""
    holes_before=raw_holes(before,owner,pgid,direct,gone)
    holes_after=raw_holes(after,owner,pgid,direct,gone)
    if not holes_before or not holes_after:return None
    a,b=before['rows'],after['rows']
    if not set(a)<=set(b) or not set(before['children'])<=set(after['children']):return None
    if any(membership(row)!=membership(b[key]) for key,row in a.items()):return None
    if not set(before['group'])<=set(after['group']):return None
    if any(not set(ids)<=set(after['children'][key]) for key,ids in before['children'].items()):return None
    fresh={int(k) for k in set(b)-set(a)}
    if not fresh or any(hole[2] not in fresh for hole in holes_after):return None
    if any(hole in holes_after for hole in holes_before):return None
    added=[['group',pgid,pid] for pid in sorted(set(after['group'])-set(before['group']))]
    for key,ids in sorted(after['children'].items(),key=lambda item:int(item[0])):
        added.extend(['child',int(key),pid] for pid in sorted(set(ids)-set(before['children'].get(key,[]))))
    if not added or any(hole not in added for hole in holes_before):return None
    if not fresh<={relation[2] for relation in added}:return None
    return added


def project(value):
    """Drop only the new restart class for unchanged inherited checks."""
    result=deepcopy(value);result.pop('frontier_protocol',None)
    result['metrics'].pop('proven_frontier_repairs',None)
    if result.get('schema')==SCHEMA:result['schema']=parent.SCHEMA
    if 'topology_evidence' in result:
        events=[];mapping={}
        for event in result['topology_evidence']:
            if event['decision']=='PROVEN_FRONTIER':continue
            mapping[event['seq']]=len(events)+1;event['seq']=len(events)+1;events.append(event)
        result['topology_evidence']=events
        records=[]
        for record in result['topology_repair_records']:
            if record['event_seq'] in mapping:
                record['event_seq']=mapping[record['event_seq']];records.append(record)
        result['topology_repair_records']=records
    return result


def validate_topology_accounting(value):
    events=value['topology_evidence'];repairs=value['topology_repair_records'];metrics=value['metrics']
    need(value.get('frontier_protocol')==SCHEMA,'explicit frontier-only protocol')
    need(len(events)+len(value['exit_boundary_evidence'])<=MAX_EVENTS and
         len(canonical({k:value[k] for k in ('exit_boundary_evidence','repair_records','topology_evidence','topology_repair_records')}))<=MAX_EVIDENCE_BYTES,
         'unchanged combined boundary count and evidence size')
    wanted=[dict(event_seq=e['seq'],batch=e['batch'],restart_from='first_closure') for e in events
            if e['decision'] in ('PROVEN_ADDITION','PROVEN_FRONTIER')]
    need(same(repairs,wanted),'all closed and frontier repairs have exact original event lineage')
    count=sum(e['decision']=='PROVEN_FRONTIER' for e in events)
    need(type(metrics['proven_frontier_repairs']) is int and metrics['proven_frontier_repairs']==count,
         'frontier repairs never masquerade as closed additions')
    parent.validate_topology_accounting(project(value))
    return count


class Backend(parent.Backend):
    def _attempt(self):
        try:return self._complete_pass()
        except parent._Boundary as boundary:
            event=self._event(boundary.reason,boundary.stage,boundary.before,boundary.after)
            try:
                if event['after'] is None:event['after']=self._raw_closure('addition_refresh')
                args=(event['before'],event['after'],self.owner,self.pgid,self.direct_pid,self.gone_evidence)
                added=parent.pure_additions(*args);decision='PROVEN_ADDITION';counter='proven_addition_repairs'
                if added is None:
                    added=frontier_additions(*args);decision='PROVEN_FRONTIER';counter='proven_frontier_repairs'
                if added is not None:
                    tokens=[(*relation,*old.identity_tuple(event['after']['rows'][str(relation[2])])) for relation in added]
                    need(all(token not in self.additions_seen for token in tokens),'same addition cannot buy another restart')
                    self.additions_seen.update(tokens);event['added_relations']=added
                    self.metrics[counter]+=1
                    self.topology_repair_records.append(dict(event_seq=event['seq'],batch=event['batch'],restart_from='first_closure'))
                    self._finish(event,decision);raise parent._Addition()
                self._finish(event,'UNCERTAIN')
                error=old._Unstable(boundary.reason);error.topology_event_recorded=True;raise error
            except (parent._Addition,old._Unstable) as error:
                if isinstance(error,old._Unstable) and not getattr(error,'topology_event_recorded',False):
                    self._finish(event,'INTERRUPTED',error=error)
                raise
            except BaseException as error:self._finish(event,'INTERRUPTED',error=error);raise

    def _snapshot(self,owner_pid,active_pgid,direct_pid,gone):
        old.integer(owner_pid,minimum=1)
        if active_pgid is not None:old.integer(active_pgid,minimum=1)
        if direct_pid is not None:old.integer(direct_pid,minimum=1);need(direct_pid!=owner_pid,'distinct direct child')
        need(self.owner is None or self.owner==owner_pid,'same owner throughout backend')
        self.owner,self.pgid,self.direct_pid,self.gone_callback=owner_pid,active_pgid,direct_pid,gone
        self.gone_evidence={};self.observed={};self.confirmed_gone=set();self.additions_seen=set()
        self.metrics=dict(list_calls=0,task_calls=0,kill0_checks=0,batches=0,instability_retries=0,
            gone_retries=0,confirmed_exit_repairs=0,proven_addition_repairs=0,proven_frontier_repairs=0)
        started=self.clock();disappeared=[];reasons=[]
        for attempt in range(MAX_BATCHES):
            self.check();self.metrics['batches']+=1
            while True:
                event_start=len(self.exit_boundary_evidence)
                try:
                    final,children,group=self._attempt()
                    value=self._result(final,children,group,started,attempt,reasons,disappeared)
                    value.update(frontier_protocol=SCHEMA,topology_evidence=deepcopy(self.topology_evidence),
                                 topology_repair_records=deepcopy(self.topology_repair_records))
                    self._limit();validate_topology_accounting(value);return value
                except parent._Addition:self._limit();continue
                except old._Vanished as vanished:
                    events=self.exit_boundary_evidence
                    need(len(events)>event_start and events[-1]['pid']==vanished.pid and
                         events[-1]['decision']=='CONFIRMED_GONE' and vanished.pid in self.confirmed_gone,
                         'same-batch restart requires actual independent absence')
                    self.metrics['confirmed_exit_repairs']+=1;event=events[-1]
                    self.repair_records.append(dict(event_seq=event['seq'],batch=event['batch'],pid=event['pid'],restart_from='first_closure'))
                    disappeared.append(vanished.pid);self._limit();continue
                except old._Unstable as unstable:
                    if not getattr(unstable,'topology_event_recorded',False):
                        event=self._event(str(unstable),self.stage,self.frame);self._finish(event,'UNCERTAIN')
                    self.metrics['instability_retries']+=1
                    reasons.append(dict(kind='membership_instability',message=str(unstable)))
                    self.retry_reasons=deepcopy(reasons);self._limit()
                    if attempt+1==MAX_BATCHES:raise Refusal('process membership did not stabilize in three complete observations')
                    break
        raise Refusal('no complete process observation')

    def snapshot(self,owner_pid,active_pgid=None,direct_pid=None,gone=None):
        try:return super().snapshot(owner_pid,active_pgid,direct_pid,gone)
        except Exception as error:
            value=getattr(error,'observation_evidence',None)
            if value is not None:
                value['schema']=SCHEMA;value['frontier_protocol']=SCHEMA
                size=len(canonical(value))
                if size>MAX_EVIDENCE_BYTES:
                    core={k:v for k,v in self.metrics.items() if k not in ('proven_addition_repairs','proven_frontier_repairs')}
                    compact=parent.previous.capacity_refusal_evidence(error,parent.previous.previous._partial(self.observed),
                        core,self.confirmed_gone,sorted(self.pending),len(self.repair_records),size)
                    compact.update(schema=SCHEMA,frontier_protocol=SCHEMA,stage=self.stage,
                        unrecorded_boundary=self.unrecorded_boundary,owner_pid=self.owner,active_pgid=self.pgid,
                        direct_pid=self.direct_pid,gone_evidence=deepcopy(self.gone_evidence),
                        topology_evidence_complete=False,topology_evidence_count=len(self.topology_evidence),
                        topology_evidence_sha256=hashlib.sha256(canonical(self.topology_evidence)).hexdigest(),
                        topology_repair_records_count=len(self.topology_repair_records),
                        topology_repair_records_sha256=hashlib.sha256(canonical(self.topology_repair_records)).hexdigest(),
                        proven_addition_repairs=self.metrics['proven_addition_repairs'])
                    compact['metrics']['proven_frontier_repairs']=self.metrics['proven_frontier_repairs'];value=compact
                need(len(canonical(value))<=MAX_EVIDENCE_BYTES,'bounded refusal preserves all charged RSS')
                error.observation_evidence=value
            raise
