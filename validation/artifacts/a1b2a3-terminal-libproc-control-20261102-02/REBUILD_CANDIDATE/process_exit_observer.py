"""Bounded exit-boundary retry; never infer zero RSS or omit an unreadable PID.

The frozen backend still owns complete closure, identity, RSS and churn checks.
This adapter only permits a pending ESRCH boundary to consume another original
three-batch observation. It starts no process and changes no cleanup operation.
"""
from __future__ import annotations
import errno
import importlib.util
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[4]
FROZEN_SOURCE = ROOT/'validation/artifacts/a1b2a3-terminal-build-20261102-01/MONITOR_PROCESS_CANDIDATE.py'
_spec = importlib.util.spec_from_file_location('_spot_frozen_process_observer_exit_base', FROZEN_SOURCE)
old = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = old
_spec.loader.exec_module(old)
Refusal, need = old.Refusal, old.need
MAX_BATCHES, RSS_LIMIT = old.MAX_BATCHES, old.RSS_LIMIT
MAX_EXIT_EVENTS = 16
MAX_EVIDENCE_BYTES = 64 * 1024
RETRY_YIELD_SECONDS = .002
SCHEMA = 'SPOT_PROCESS_EXIT_BOUNDARY_EVIDENCE_V1'
POLICY = dict(backend='darwin-libproc-owned-closure-v1',
    membership='fresh-ppid-and-active-pgid-two-closure-final-identity',
    maximum_batches=3, rss='per-pid-max-across-batches-ceil-kib-conservative-union',
    current_rows_for_fd=True, poll_seconds=.05, fd_interval_seconds=.25,
    tree_interval_seconds=.25, independent_closeout='original-ps-and-raw-wait',
    snapshot_retention='per-command-summary-and-charged-rss-peak-only',
    all_samples_retained=False,
    exit_boundary='pending-pid-fresh-three-batch-no-zero-rss',
    retry_yield_seconds=RETRY_YIELD_SECONDS, maximum_exit_events=MAX_EXIT_EVENTS,
    maximum_exit_evidence_bytes=MAX_EVIDENCE_BYTES,
    exit_evidence_retention='all-exit-events-including-nonpeak-and-failure')


def _encoded(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    except (TypeError, ValueError) as error:
        raise Refusal('finite JSON observation evidence required') from error


def _partial(observed):
    rows = []
    identities = {}
    for pid, entry in sorted(observed.items()):
        row = entry['row']; readings = entry['readings']; maximum = max(readings)
        rows.append([pid, row['ppid'], row['pgid'], (maximum + 1023)//1024])
        identities[str(pid)] = dict(identity=list(old.identity_tuple(row)),
            rss_observed_bytes=list(readings), charged_bytes=maximum)
    return dict(charged_rss_rows=rows, identities=identities,
                rss_bytes=sum(row[3]*1024 for row in rows))


def validate_exit_boundary_evidence(events, *, complete=True):
    """Validate stored evidence; it does not authenticate native system calls."""
    need(type(events) is list and len(events) <= MAX_EXIT_EVENTS, 'bounded exit events')
    need(len(_encoded(events)) <= MAX_EVIDENCE_BYTES, 'exit evidence byte limit')
    for index, event in enumerate(events, 1):
        need(type(event) is dict and set(event) == {
            'seq','operation','pid','errno','batch','started_monotonic','finished_monotonic',
            'prior_identity','kill0','raw_exit','partial_observed','decision','resolution'},
            'exact exit boundary evidence shape')
        need(event['seq'] == index and type(event['seq']) is int and
             type(event['pid']) is int and event['pid'] > 0 and
             type(event['errno']) is int and event['errno'] == errno.ESRCH and
             type(event['batch']) is int and 1 <= event['batch'] <= MAX_BATCHES,
             'exact ESRCH PID/batch evidence')
        operation = event['operation']
        need(type(operation) is dict and set(operation) == {'api','kind'} and
             ((operation['api'] == 'task_info' and operation['kind'] is None) or
              (operation['api'] == 'list_ids' and operation['kind'] in (old.PPID_ONLY, old.PGRP_ONLY))),
             'original failing operation recorded')
        start, end = event['started_monotonic'], event['finished_monotonic']
        need(type(start) in (int,float) and type(end) in (int,float) and
             0 <= start <= end, 'ordered exit observation timestamps')
        prior = event['prior_identity']
        need(prior is None or (type(prior) is list and len(prior) == 5 and
             all(type(x) is int and x >= 0 for x in prior) and prior[0] == event['pid']),
             'prior identity preserved')
        need(type(event['kill0']) is list and len(event['kill0']) <= 2, 'bounded kill0 evidence')
        for probe in event['kill0']:
            need(type(probe) is dict and set(probe) == {'state','errno'} and
                 ((probe['state'] == 'EXISTS' and probe['errno'] is None) or
                  (probe['state'] == 'ABSENT' and probe['errno'] == errno.ESRCH) or
                  (probe['state'] == 'ERROR' and type(probe['errno']) is int)),
                 'exact independent existence result')
        partial = event['partial_observed']
        need(type(partial) is dict and set(partial) == {'charged_rss_rows','identities','rss_bytes'},
             'partial RSS evidence shape')
        rows = partial['charged_rss_rows']; identities = partial['identities']
        need(type(rows) is list and type(identities) is dict and
             len(rows) == len(identities), 'complete partial identity set')
        seen = set()
        for row in rows:
            need(type(row) is list and len(row) == 4 and
                 all(type(x) is int and x >= 0 for x in row) and row[0] > 0 and
                 row[2] > 0 and row[0] not in seen, 'partial charged PID rows')
            seen.add(row[0]); proof = identities.get(str(row[0]))
            need(type(proof) is dict and set(proof) == {'identity','rss_observed_bytes','charged_bytes'},
                 'partial sampled identity/RSS proof')
            identity, readings = proof['identity'], proof['rss_observed_bytes']
            need(type(identity) is list and len(identity) == 5 and identity[0] == row[0] and
                 all(type(x) is int and x >= 0 for x in identity) and
                 type(readings) is list and readings and
                 all(type(x) is int and 0 <= x < 2**64 for x in readings) and
                 type(proof['charged_bytes']) is int and proof['charged_bytes'] == max(readings) and
                 row[3] == (max(readings)+1023)//1024, 'partial RSS retains every sampled maximum')
        need(set(identities) == {str(x) for x in seen} and
             type(partial['rss_bytes']) is int and
             partial['rss_bytes'] == sum(row[3]*1024 for row in rows), 'partial RSS exact sum')
        need(event['decision'] in ('PENDING_RESCAN','CONFIRMED_GONE','REFUSED'), 'explicit boundary decision')
        resolution = event['resolution']
        need(resolution is None or (type(resolution) is dict and set(resolution) ==
             {'kind','identity','task','monotonic'} and resolution['kind'] in ('READABLE_TASK','CONFIRMED_GONE') and
             type(resolution['monotonic']) in (int,float) and resolution['monotonic'] >= start),
             'explicit pending PID resolution')
        if resolution is not None:
            identity = resolution['identity']
            if resolution['kind'] == 'READABLE_TASK':
                need(type(identity) is list and len(identity) == 5 and identity[0] == event['pid'] and
                     all(type(x) is int and x >= 0 for x in identity) and
                     (prior is None or identity == prior), 'pending PID recovered identical start identity')
                task = old.validate_task(resolution['task'], event['pid'], identity[1], identity[2])
                need(list(old.identity_tuple(task)) == identity, 'full recovered task identity matches')
            else:
                need(identity is None and resolution['task'] is None,
                     'gone resolution makes no live identity or RSS claim')
        raw = event['raw_exit']
        if raw is not None:
            need(type(raw) is dict and raw.get('pid') == event['pid'], 'actual direct raw callback PID')
            if raw.get('reaped') is True:
                old.validate_reaped(raw, event['pid'])
            else:
                need(raw.get('state') == 'RUNNING' and raw.get('reaped') is False and
                     raw.get('exit_status_observed') is False and raw.get('raw_status') is None and
                     raw.get('returncode') is None, 'unreaped child remains explicitly running')
        if event['decision'] == 'CONFIRMED_GONE':
            need(event['kill0'] and event['kill0'][-1]['state'] == 'ABSENT' and
                 resolution is not None and resolution['kind'] == 'CONFIRMED_GONE',
                 'gone requires independent absence')
            need(raw is None or raw.get('reaped') is True, 'gone direct child needs actual raw reap')
        if event['decision'] == 'PENDING_RESCAN':
            need(event['kill0'] and event['kill0'][-1]['state'] == 'EXISTS',
                 'pending boundary records independently existing PID')
            if resolution is not None and resolution['kind'] == 'CONFIRMED_GONE':
                need(any(later.get('seq',0) > event['seq'] and later.get('pid') == event['pid'] and
                         later.get('decision') == 'CONFIRMED_GONE' and later.get('kill0') and
                         later['kill0'][-1] == dict(state='ABSENT',errno=errno.ESRCH)
                         for later in events), 'pending disappearance links to later absence evidence')
        if complete:
            need(event['decision'] != 'REFUSED' and resolution is not None,
                 'success cannot omit an unresolved ESRCH PID')
    return events


class Backend(old.Backend):
    def __init__(self, check=lambda:None, *, sleep=None, **kwargs):
        super().__init__(check, **kwargs)
        self.sleep = time.sleep if sleep is None else sleep
        need(callable(self.sleep), 'bounded yield callback')
        self.exit_boundary_evidence = []; self.pending = {}; self.operation = None

    def _task(self, pid):
        previous = self.operation; self.operation = dict(api='task_info', kind=None)
        try:
            value = super()._task(pid)
            self._resolve(pid, 'READABLE_TASK', value)
            return value
        finally:
            self.operation = previous

    def _list(self, kind, argument):
        previous = self.operation; self.operation = dict(api='list_ids', kind=kind)
        try: return super()._list(kind, argument)
        finally: self.operation = previous

    def _resolve(self, pid, kind, task=None):
        for index in self.pending.pop(pid, []):
            self.exit_boundary_evidence[index]['resolution'] = dict(
                kind=kind, identity=list(old.identity_tuple(task)) if task is not None else None,
                task=dict(task) if task is not None else None, monotonic=self.clock())

    def _closure(self):
        # A pending PID cannot silently disappear from the next enumeration.
        for pid in sorted(self.pending): self._task(pid)
        return super()._closure()

    def _kill(self, pid, event):
        self.check(); self.metrics['kill0_checks'] += 1
        try: self.kill0(pid)
        except OSError as error:
            state = 'ABSENT' if error.errno == errno.ESRCH else 'ERROR'
            event['kill0'].append(dict(state=state, errno=error.errno))
            need(state == 'ABSENT', 'exit boundary independent existence denied or unknown')
            return False
        event['kill0'].append(dict(state='EXISTS', errno=None))
        return True

    def _gone(self, pid, error, *, group_query=False):
        # Other errors retain the frozen refusal path; no permissions fallback.
        if not isinstance(error, OSError) or error.errno != errno.ESRCH:
            return super()._gone(pid, error, group_query=group_query)
        need(len(self.exit_boundary_evidence) < MAX_EXIT_EVENTS, 'exit event capacity exceeded')
        stamp = self.clock()
        event = dict(seq=len(self.exit_boundary_evidence)+1, operation=dict(self.operation),
            pid=pid, errno=error.errno, batch=self.metrics['batches'],
            started_monotonic=stamp, finished_monotonic=stamp,
            prior_identity=list(self.seen[pid]) if pid in self.seen else None,
            kill0=[], raw_exit=None, partial_observed=_partial(self.observed),
            decision='REFUSED', resolution=None)
        need(len(_encoded(self.exit_boundary_evidence+[event])) <= MAX_EVIDENCE_BYTES,
             'exit evidence capacity exceeded before recording another boundary')
        self.exit_boundary_evidence.append(event)
        try:
            need(not group_query and pid != self.owner,
                 'owner/group enumeration cannot disappear silently')
            exists = self._kill(pid, event)
            if pid == self.direct_pid:
                need(callable(self.gone_callback), 'direct-child ESRCH requires raw wait callback')
                self.check(); raw = self.gone_callback(pid)
                # Copy exact raw callback evidence; reject unbounded/non-JSON values.
                need(len(_encoded(raw)) <= 8192, 'raw wait evidence byte limit')
                event['raw_exit'] = json.loads(_encoded(raw))
                if type(raw) is dict and raw.get('reaped') is True:
                    self.gone_evidence[str(pid)] = old.validate_reaped(raw, pid)
                    exists = self._kill(pid, event)
                    need(not exists, 'raw-reaped direct PID still exists or was reused')
                else:
                    need(type(raw) is dict and raw.get('pid') == pid and raw.get('state') == 'RUNNING' and
                         raw.get('reaped') is False and raw.get('exit_status_observed') is False and
                         raw.get('raw_status') is None and raw.get('returncode') is None,
                         'direct-child raw exit evidence unavailable')
                    need(exists, 'absent direct child lacks authenticated raw reap')
            if not exists:
                self.confirmed_gone.add(pid)
                self._resolve(pid, 'CONFIRMED_GONE')
                event['decision'] = 'CONFIRMED_GONE'
                event['resolution'] = dict(kind='CONFIRMED_GONE', identity=None, task=None,
                                           monotonic=self.clock())
                raise old._Vanished(pid)
            event['decision'] = 'PENDING_RESCAN'
            self.pending.setdefault(pid, []).append(len(self.exit_boundary_evidence)-1)
            if self.metrics['batches'] < MAX_BATCHES:
                self.check(); self.sleep(RETRY_YIELD_SECONDS); self.check()
            raise old._Unstable('ESRCH with existing PID requires complete fresh observation')
        finally:
            event['finished_monotonic'] = self.clock()

    def snapshot(self, owner_pid, active_pgid=None, direct_pid=None, gone=None):
        self.exit_boundary_evidence = []; self.pending = {}
        try:
            value = super().snapshot(owner_pid, active_pgid, direct_pid, gone)
            need(not self.pending, 'unresolved ESRCH PID cannot be omitted')
            validate_exit_boundary_evidence(self.exit_boundary_evidence)
            value['exit_boundary_evidence'] = self.exit_boundary_evidence
            value['metrics']['exit_boundary_events'] = len(self.exit_boundary_evidence)
            value['metrics']['exit_boundary_pending_rescans'] = sum(
                x['decision'] == 'PENDING_RESCAN' for x in self.exit_boundary_evidence)
            value['metrics']['exit_boundary_yield_seconds'] = RETRY_YIELD_SECONDS * sum(
                x['decision'] == 'PENDING_RESCAN' and x['batch'] < MAX_BATCHES
                for x in self.exit_boundary_evidence)
            return value
        except Exception as error:
            evidence = dict(schema=SCHEMA, status='REFUSED', complete=False,
                cause=dict(type=type(error).__name__, message=str(error)),
                exit_boundary_evidence=self.exit_boundary_evidence,
                pending_pids=sorted(self.pending), partial_observed=_partial(self.observed),
                metrics=dict(self.metrics))
            size = len(_encoded(evidence))
            if size > MAX_EVIDENCE_BYTES:
                evidence = dict(schema=SCHEMA, status='REFUSED_EVIDENCE_CAPACITY', complete=False,
                    cause=dict(type=type(error).__name__, message=str(error)),
                    required_bytes=size, maximum_bytes=MAX_EVIDENCE_BYTES,
                    exit_boundary_evidence_complete=False, pending_pids=sorted(self.pending))
            error.observation_evidence = evidence
            raise
