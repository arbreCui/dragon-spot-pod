"""Offline candidate: a proven exit restarts a complete observation in-batch.

Three uncertain batches, sixteen recorded exit events and the original owner
clock remain hard limits. No process is started and no cleanup is changed.
This source is a candidate, not authority to rebuild or execute transport.
"""
from __future__ import annotations
import importlib.util
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[5]
FROZEN_SOURCE=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02/REBUILD_CANDIDATE_V3/process_exit_observer.py'
_spec=importlib.util.spec_from_file_location('_spot_r3_exit_observer_for_churn',FROZEN_SOURCE)
previous=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=previous
_spec.loader.exec_module(previous)
old=previous.old
Refusal,need=old.Refusal,old.need
MAX_BATCHES,MAX_EXIT_EVENTS=previous.MAX_BATCHES,previous.MAX_EXIT_EVENTS
MAX_EVIDENCE_BYTES,RSS_LIMIT=previous.MAX_EVIDENCE_BYTES,previous.RSS_LIMIT
RETRY_YIELD_SECONDS=previous.RETRY_YIELD_SECONDS
validate_exit_boundary_evidence=previous.validate_exit_boundary_evidence
SCHEMA='SPOT_PROCESS_CHURN_BOUNDARY_EVIDENCE_V1'
POLICY=dict(previous.POLICY,
    exit_boundary='pending-three-batches-confirmed-exit-in-batch-full-restart',
    confirmed_exit_restart='first-closure-second-closure-final-task',
    maximum_confirmed_exit_repairs=MAX_EXIT_EVENTS,
    uncertain_batch_accounting='instability-only-no-confirmed-exit-credit')


def validate_repair_metrics(metrics,events,*,complete=True):
    """Pure counter checks; stored data does not authenticate system calls."""
    validate_exit_boundary_evidence(events,complete=complete)
    repairs=sum(event['decision']=='CONFIRMED_GONE' for event in events)
    need(type(metrics) is dict and type(metrics.get('confirmed_exit_repairs')) is int and
         metrics['confirmed_exit_repairs']==repairs<=MAX_EXIT_EVENTS and
         type(metrics.get('batches')) is int and 1<=metrics['batches']<=MAX_BATCHES and
         metrics.get('gone_retries')==0 and type(metrics.get('gone_retries')) is int and
         type(metrics.get('instability_retries')) is int and metrics['instability_retries']>=0,
         'bounded independent repair and uncertain-batch counters')
    if complete:
        need(metrics['instability_retries']==metrics['batches']-1,
             'only uncertain observations consume successful outer batches')
    return repairs


def capacity_refusal_evidence(error,partial,metrics,confirmed_gone,pending_pids,repair_count,required_bytes):
    """Keep exact RSS accounting when complete diagnostic evidence cannot fit.

    The compact record cannot certify a complete current process closure or
    replay dropped rows/events. Its RSS scalar remains usable by the caller's
    failure path; it is not a successful process-observation qualification.
    """
    rows=partial['charged_rss_rows'];identities=partial['identities']
    observed={r[0] for r in rows};gone=observed&set(confirmed_gone)
    readings=[p['charged_bytes'] for p in identities.values()]
    partial_summary=dict(complete=False,charged_rows_complete=False,
        rss_bytes=partial['rss_bytes'],charged_rows_count=len(rows),
        charged_rows_sha256=hashlib.sha256(previous._encoded(rows)).hexdigest(),
        identities_count=len(identities),observed_raw_max_sum_bytes=sum(readings),
        maximum_observed_process_bytes=max(readings,default=0),
        confirmed_gone_observed_count=len(gone),not_confirmed_gone_observed_count=len(observed-gone),
        current_scope_complete=False,current_pid_count=None)
    message=str(error);message_raw=message.encode('utf-8')
    cause=dict(type=type(error).__name__,message=message[:512],message_truncated=len(message)>512,
        message_bytes=len(message_raw),message_sha256=hashlib.sha256(message_raw).hexdigest())
    value=dict(schema=SCHEMA,status='REFUSED_EVIDENCE_CAPACITY',complete=False,cause=cause,
        required_bytes=required_bytes,maximum_bytes=MAX_EVIDENCE_BYTES,
        exit_boundary_evidence_complete=False,repair_records_complete=False,repair_records_count=repair_count,
        pending_pids_count=len(pending_pids),
        pending_pids_sha256=hashlib.sha256(previous._encoded(sorted(pending_pids))).hexdigest(),
        partial_observed=partial_summary,metrics=dict(metrics))
    need(len(previous._encoded(value))<=MAX_EVIDENCE_BYTES,'compact refusal preserves RSS within evidence bound')
    return value


class Backend(previous.Backend):
    def _check_charged(self):
        self.check()
        old.enforce_rss(previous._partial(self.observed)['charged_rss_rows'])

    def _task(self,pid):
        row=super()._task(pid)
        # In-batch restarts cannot defer a known limit crossing until success.
        self._check_charged()
        return row

    def _complete_pass(self):
        first,first_children,first_group=self._closure()
        second,second_children,second_group=self._closure()
        old.stable(set(first)==set(second) and first_children==second_children and first_group==second_group,
                   'two complete process closures/memberships must agree')
        old.stable(all(old.membership_tuple(first[pid])==old.membership_tuple(second[pid]) for pid in first),
                   'stable start/parent/group identity across full closures')
        final={pid:self._task(pid) for pid in sorted(second)}
        old.stable(all(old.membership_tuple(second[pid])==old.membership_tuple(final[pid]) for pid in second),
                   'task identity or membership changed after complete closure')
        need(not self.pending,'complete pass cannot omit an unresolved ESRCH PID')
        return final,second_children,second_group

    def _result(self,final,children,group,started,attempt,reasons,disappeared):
        identities={};observations={};rows=[];charged=[]
        for pid,sampled in sorted(self.observed.items()):
            readings=list(sampled['readings']);maximum=max(readings);kib=(maximum+1023)//1024
            row=sampled['row']
            proof=dict(row,identity=list(old.identity_tuple(row)),rss_observed_bytes=readings,
                charged_bytes=maximum,charged_kib=kib,current=pid in final,
                disappearance_independently_confirmed=pid in self.confirmed_gone)
            observations[str(pid)]=proof;charged.append((pid,row['ppid'],row['pgid'],kib))
            if pid in final:identities[str(pid)]=proof;rows.append((pid,row['ppid'],row['pgid'],kib))
        total=old.enforce_rss(charged);current=old.enforce_rss(rows)
        self.check();elapsed=self.clock()-started
        need(type(elapsed) in (int,float) and 0<=elapsed<300,'bounded original-owner observation interval')
        events=self.exit_boundary_evidence
        validate_repair_metrics(self.metrics,events)
        need(len(previous._encoded(dict(exit_boundary_evidence=events,
             repair_records=self.repair_records)))<=MAX_EVIDENCE_BYTES,'combined exit/repair evidence capacity')
        metrics=dict(self.metrics,elapsed_seconds=elapsed,exit_boundary_events=len(events),
            exit_boundary_pending_rescans=sum(e['decision']=='PENDING_RESCAN' for e in events),
            exit_boundary_yield_seconds=RETRY_YIELD_SECONDS*sum(
                e['decision']=='PENDING_RESCAN' and e['batch']<MAX_BATCHES for e in events))
        return dict(rows=rows,identities=identities,observed_identities=observations,charged_rss_rows=charged,
            metrics=metrics,retries=attempt,retry_reasons=reasons,confirmed_gone=disappeared,
            gone_evidence=dict(self.gone_evidence),owner_pid=self.owner,active_pgid=self.pgid,
            direct_pid=self.direct_pid,group_members=group,
            children={str(pid):members for pid,members in sorted(children.items())},
            rss_bytes=total,current_rows_rss_bytes=current,
            rss_raw_max_sum_bytes=sum(p['charged_bytes'] for p in observations.values()),
            rss_rounding='ceil_each_process_bytes_to_KiB',observation_is_not_atomic=True,
            two_complete_closures_verified=True,final_identity_membership_verified=True,
            child_process_started=False,group_cleanup_modified=False,execution_admitted=False,
            exit_boundary_evidence=events,repair_records=list(self.repair_records))

    def _snapshot(self,owner_pid,active_pgid,direct_pid,gone):
        old.integer(owner_pid,minimum=1)
        if active_pgid is not None:old.integer(active_pgid,minimum=1)
        if direct_pid is not None:
            old.integer(direct_pid,minimum=1);need(direct_pid!=owner_pid,'distinct direct child PID')
        need(self.owner is None or self.owner==owner_pid,'one original supervisor owner')
        self.owner=owner_pid;self.pgid=active_pgid;self.direct_pid=direct_pid;self.gone_callback=gone
        self.gone_evidence={};self.observed={};self.confirmed_gone=set()
        self.metrics=dict(list_calls=0,task_calls=0,kill0_checks=0,batches=0,
            instability_retries=0,gone_retries=0,confirmed_exit_repairs=0)
        started=self.clock();disappeared=[];reasons=[]
        for attempt in range(MAX_BATCHES):
            self.check();self.metrics['batches']+=1
            while True:
                # A restart is allowed only after one newly recorded, proven
                # disappearance. Every restart repeats the whole pass; no row
                # is deleted from an otherwise incomplete successful result.
                event_start=len(self.exit_boundary_evidence)
                try:
                    final,children,group=self._complete_pass()
                    return self._result(final,children,group,started,attempt,reasons,disappeared)
                except old._Vanished as vanished:
                    events=self.exit_boundary_evidence
                    need(len(events)>event_start and events[-1]['pid']==vanished.pid and
                         events[-1]['decision']=='CONFIRMED_GONE' and vanished.pid in self.confirmed_gone,
                         'in-batch restart requires a newly recorded independent absence')
                    validate_exit_boundary_evidence(events,complete=False)
                    self.metrics['confirmed_exit_repairs']+=1
                    event=events[-1]
                    self.repair_records.append(dict(event_seq=event['seq'],batch=event['batch'],
                        pid=event['pid'],restart_from='first_closure'))
                    need(self.metrics['confirmed_exit_repairs']<=MAX_EXIT_EVENTS,
                         'bounded confirmed-exit repair capacity')
                    need(len(previous._encoded(dict(exit_boundary_evidence=events,
                         repair_records=self.repair_records)))<=MAX_EVIDENCE_BYTES,'combined exit/repair evidence capacity')
                    disappeared.append(vanished.pid)
                    self._check_charged()
                    continue
                except old._Unstable as unstable:
                    self.metrics['instability_retries']+=1
                    reasons.append(dict(kind='membership_instability',message=str(unstable)))
                    self._check_charged()
                    if attempt+1==MAX_BATCHES:
                        raise Refusal('process membership did not stabilize in three complete observations')
                    break
        raise Refusal('no complete owned process observation')

    def snapshot(self,owner_pid,active_pgid=None,direct_pid=None,gone=None):
        self.exit_boundary_evidence=[];self.pending={};self.repair_records=[]
        try:return self._snapshot(owner_pid,active_pgid,direct_pid,gone)
        except Exception as error:
            evidence=dict(schema=SCHEMA,status='REFUSED',complete=False,
                cause=dict(type=type(error).__name__,message=str(error)),
                exit_boundary_evidence=self.exit_boundary_evidence,pending_pids=sorted(self.pending),
                partial_observed=previous._partial(self.observed),metrics=dict(self.metrics),
                repair_records=list(self.repair_records))
            size=len(previous._encoded(evidence))
            if size>MAX_EVIDENCE_BYTES:
                evidence=capacity_refusal_evidence(error,evidence['partial_observed'],self.metrics,
                    self.confirmed_gone,sorted(self.pending),len(self.repair_records),size)
            error.observation_evidence=evidence
            raise
