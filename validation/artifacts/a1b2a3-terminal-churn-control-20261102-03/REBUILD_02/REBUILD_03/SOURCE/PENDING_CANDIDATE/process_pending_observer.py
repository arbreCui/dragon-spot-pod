"""Offline candidate: one post-yield existence check, never an assumed exit.

An indirect ESRCH whose first independent kill0 still succeeds receives the
original 2 ms yield in batches one and two. One fresh kill0 may then prove its
absence. It buys only a restart of both closures and the final TASK read. A
still-existing PID consumes the original uncertain batch; direct children,
owner/group failures, all limits and independent cleanup remain unchanged.
"""
from __future__ import annotations
from copy import deepcopy
import errno
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FROZEN = HERE.parents[2] / 'SOURCE/FRONTIER_CANDIDATE'
sys.path.insert(0, str(FROZEN))
import process_frontier_observer as parent

ROOT, old = parent.ROOT, parent.old
Refusal, need = parent.Refusal, parent.need
canonical, same = parent.canonical, parent.same
MAX_BATCHES, MAX_EVENTS = parent.MAX_BATCHES, parent.MAX_EVENTS
MAX_EXIT_EVENTS = MAX_EVENTS
MAX_EVIDENCE_BYTES, RSS_LIMIT = parent.MAX_EVIDENCE_BYTES, parent.RSS_LIMIT
RETRY_YIELD_SECONDS = parent.RETRY_YIELD_SECONDS
SCHEMA = parent.SCHEMA
PENDING_PROTOCOL = 'SPOT_PROCESS_PENDING_SETTLEMENT_V1'
PENDING_METRICS = (
    'pending_yield_requests', 'pending_second_checks', 'pending_settled_exits',
    'pending_requested_yield_seconds', 'pending_observed_yield_seconds')
POLICY = dict(parent.POLICY,
    pending_protocol=PENDING_PROTOCOL,
    pending_recheck='one-real-kill0-after-original-yield-indirect-only-batches-one-two',
    pending_settlement='independent-absence-then-full-first-second-final-restart',
    pending_limits='unchanged-three-uncertain-batches-shared-sixteen-64KiB')
validate_exit_boundary_evidence = parent.validate_exit_boundary_evidence
validate_repair_metrics = parent.validate_repair_metrics
validate_topology_accounting = parent.validate_topology_accounting
_churn = parent.parent.previous
_partial = _churn.previous._partial


def pending_metrics(records):
    """Count actual attempts, including a callback/check that later refused."""
    sleeps = [r for r in records if r['sleep_started_monotonic'] is not None]
    return dict(
        pending_yield_requests=len(sleeps),
        pending_second_checks=sum(r['check_started_monotonic'] is not None for r in records),
        pending_settled_exits=sum(r['outcome'] == 'CONFIRMED_GONE' for r in records),
        pending_requested_yield_seconds=RETRY_YIELD_SECONDS * len(sleeps),
        pending_observed_yield_seconds=sum(
            r['sleep_finished_monotonic'] - r['sleep_started_monotonic'] for r in sleeps))


class Backend(parent.Backend):
    def _payload(self):
        return dict(super()._payload(), pending_rechecks=self.pending_rechecks)

    def _confirm(self, pid, event):
        self.confirmed_gone.add(pid)
        self._resolve(pid, 'CONFIRMED_GONE')
        event['decision'] = 'CONFIRMED_GONE'
        event['resolution'] = dict(kind='CONFIRMED_GONE', identity=None, task=None,
                                   monotonic=self.clock())

    def _settlement(self, pid, event):
        record = dict(event_seq=event['seq'], batch=event['batch'], pid=pid,
            sleep_requested_seconds=RETRY_YIELD_SECONDS,
            sleep_started_monotonic=None, sleep_finished_monotonic=None,
            sleep_completed=False, check_started_monotonic=None,
            check_finished_monotonic=None, check_result=None, outcome='REFUSED')
        self.pending_rechecks.append(record)
        self._limit()
        record['sleep_started_monotonic'] = self.clock()
        try:
            self.sleep(RETRY_YIELD_SECONDS)
            record['sleep_completed'] = True
        finally:
            record['sleep_finished_monotonic'] = self.clock()
        self.check()
        record['check_started_monotonic'] = self.clock()
        try:
            exists = self._kill(pid, event)
        finally:
            record['check_finished_monotonic'] = self.clock()
            if len(event['kill0']) == 2:
                record['check_result'] = deepcopy(event['kill0'][1])
        record['outcome'] = 'PENDING_RESCAN' if exists else 'CONFIRMED_GONE'
        return exists

    def _gone(self, pid, error, *, group_query=False):
        # Delegation is only for the unchanged paths, never recursion/retry of
        # an eligible boundary. In particular, a direct child still needs raw
        # wait evidence and its original independent absence checks.
        if (not isinstance(error, OSError) or error.errno != errno.ESRCH or
                group_query or pid in (self.owner, self.direct_pid)):
            return super()._gone(pid, error, group_query=group_query)
        if len(self.exit_boundary_evidence) + len(self.topology_evidence) >= MAX_EVENTS:
            self.unrecorded_boundary = dict(stage=self.stage, operation=deepcopy(self.operation),
                                           pid=pid, errno=error.errno)
            raise Refusal('shared sixteen-boundary limit before another ESRCH')
        stamp = self.clock()
        event = dict(seq=len(self.exit_boundary_evidence)+1, operation=dict(self.operation),
            pid=pid, errno=error.errno, batch=self.metrics['batches'],
            started_monotonic=stamp, finished_monotonic=stamp,
            prior_identity=list(self.seen[pid]) if pid in self.seen else None,
            kill0=[], raw_exit=None, partial_observed=_partial(self.observed),
            decision='REFUSED', resolution=None)
        need(len(canonical(self.exit_boundary_evidence + [event])) <= MAX_EVIDENCE_BYTES,
             'exit evidence capacity before another boundary')
        self.exit_boundary_evidence.append(event)
        try:
            exists = self._kill(pid, event)
            if not exists:
                self._confirm(pid, event)
                raise old._Vanished(pid)
            event['decision'] = 'PENDING_RESCAN'
            self.pending.setdefault(pid, []).append(len(self.exit_boundary_evidence)-1)
            if self.metrics['batches'] < MAX_BATCHES:
                exists = self._settlement(pid, event)
                if not exists:
                    self._confirm(pid, event)
                    raise old._Vanished(pid)
            raise old._Unstable('ESRCH with existing PID requires complete fresh observation')
        except (old._Vanished, old._Unstable):
            raise
        except BaseException:
            event['decision'] = 'REFUSED'
            if self.pending_rechecks and self.pending_rechecks[-1]['event_seq'] == event['seq']:
                self.pending_rechecks[-1]['outcome'] = 'REFUSED'
            raise
        finally:
            event['finished_monotonic'] = self.clock()

    def _compact(self, error, required_bytes):
        # Reuse the frozen exact charged-RSS summary. Omitted streams cannot
        # certify closure, settlement or native execution.
        core = {k:v for k,v in self.metrics.items()
                if k not in ('proven_addition_repairs', 'proven_frontier_repairs')}
        value = _churn.capacity_refusal_evidence(error, _partial(self.observed), core,
            self.confirmed_gone, sorted(self.pending), len(self.repair_records), required_bytes)
        value.update(schema=SCHEMA, frontier_protocol=SCHEMA, pending_protocol=PENDING_PROTOCOL,
            stage=self.stage, unrecorded_boundary=self.unrecorded_boundary,
            owner_pid=self.owner, active_pgid=self.pgid, direct_pid=self.direct_pid,
            gone_evidence=deepcopy(self.gone_evidence),
            topology_evidence_complete=False, topology_evidence_count=len(self.topology_evidence),
            topology_evidence_sha256=hashlib.sha256(canonical(self.topology_evidence)).hexdigest(),
            topology_repair_records_count=len(self.topology_repair_records),
            topology_repair_records_sha256=hashlib.sha256(canonical(self.topology_repair_records)).hexdigest(),
            proven_addition_repairs=self.metrics['proven_addition_repairs'],
            pending_rechecks_complete=False, pending_rechecks_count=len(self.pending_rechecks),
            pending_rechecks_sha256=hashlib.sha256(canonical(self.pending_rechecks)).hexdigest())
        value['metrics']['proven_frontier_repairs'] = self.metrics['proven_frontier_repairs']
        value['metrics'].update(pending_metrics(self.pending_rechecks))
        need(len(canonical(value)) <= MAX_EVIDENCE_BYTES, 'bounded refusal preserves charged RSS')
        return value

    def snapshot(self, owner_pid, active_pgid=None, direct_pid=None, gone=None):
        self.pending_rechecks = []
        try:
            value = super().snapshot(owner_pid, active_pgid, direct_pid, gone)
            value['pending_protocol'] = PENDING_PROTOCOL
            value['pending_rechecks'] = deepcopy(self.pending_rechecks)
            new_metrics = pending_metrics(self.pending_rechecks)
            value['metrics'].update(new_metrics)
            # The frozen derived value counts only events still marked pending.
            # Settled exits did request their original yield and must retain it.
            value['metrics']['exit_boundary_yield_seconds'] += (
                RETRY_YIELD_SECONDS * new_metrics['pending_settled_exits'])
            need(len(canonical(value)) <= MAX_EVIDENCE_BYTES,
                 'complete pending observation evidence capacity')
            return value
        except Exception as error:
            value = getattr(error, 'observation_evidence', None)
            if value is None:
                value = dict(schema=SCHEMA, status='REFUSED', complete=False,
                    cause=dict(type=type(error).__name__, message=str(error)), stage=self.stage,
                    last_frame=deepcopy(self.frame), unrecorded_boundary=self.unrecorded_boundary,
                    owner_pid=self.owner, active_pgid=self.pgid, direct_pid=self.direct_pid,
                    gone_evidence=deepcopy(self.gone_evidence), **deepcopy(self._payload()),
                    pending_pids=sorted(self.pending), retry_reasons=deepcopy(self.retry_reasons),
                    partial_observed=_partial(self.observed), metrics=dict(self.metrics))
            value['pending_protocol'] = PENDING_PROTOCOL
            value['frontier_protocol'] = SCHEMA
            value['metrics'].update(pending_metrics(self.pending_rechecks))
            if value['status'] == 'REFUSED_EVIDENCE_CAPACITY':
                value = self._compact(error, value['required_bytes'])
            else:
                value['pending_rechecks'] = deepcopy(self.pending_rechecks)
                size = len(canonical(value))
                if size > MAX_EVIDENCE_BYTES:
                    value = self._compact(error, size)
            error.observation_evidence = value
            raise
