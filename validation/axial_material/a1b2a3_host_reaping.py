"""Bounded, independently recorded cleanup for caller-owned direct children.

This module never starts a process. Only a real waitpid terminal status can
establish an exit code. Group observations do not manufacture exit status.
The caller must be the sole reaper of each supplied, newly spawned Popen.
"""
from __future__ import annotations

import errno
import math
import os
import signal
import time

MAX_EVENTS = 64
MAX_CLEANUP_SECONDS = 2.0
WATCHER_GRACE_SECONDS = 0.1
POLL_SECONDS = 0.01


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _event(clock, stage, operation, **fields):
    stamp = clock()
    if not _finite(stamp):
        raise ValueError('finite monotonic clock required')
    return dict(stage=stage, operation=operation, monotonic=stamp, **fields)


def _error(error):
    return dict(error_type=type(error).__name__, errno=getattr(error, 'errno', None),
                message=str(error)[:512])


class OwnedChild:
    """A new isolated Popen, whose wait status belongs exclusively to this owner."""

    def __init__(self, process, role, *, clock=time.monotonic):
        self.process = process
        self.pid = process.pid
        self.owner_pid = os.getpid()
        if type(self.pid) is not int or self.pid <= 1 or self.pid == self.owner_pid:
            raise ValueError('owned child PID required')
        if type(role) is not str or not role or len(role) > 64:
            raise ValueError('bounded child role required')
        self.role = role
        self.clock = clock
        self.returncode = None
        self.raw_status = None
        self.reaped = False
        self.ownership_valid = True
        self.state = 'RUNNING'
        self.events = []
        self.events_dropped = 0
        self.running_samples = 0
        self._event_keys = set()
        if process.returncode is not None:
            self.ownership_valid = False
            self.state = 'UNKNOWN'
            self._record('ownership.initial', 'Popen.returncode',
                         result='CACHED_STATUS_UNVERIFIED')
            return
        try:
            pgid = os.getpgid(self.pid)
            if self.pid == os.getpgrp() or pgid != self.pid:
                self.ownership_valid = False
                self.state = 'ERROR'
                self._record('ownership.initial', 'getpgid',
                             result='FOREIGN_GROUP', observed_pgid=pgid)
        except OSError as error:
            # Retain the newly spawned direct child for raw reaping even
            # when its isolation cannot be confirmed. Never signal it.
            self.ownership_valid = False
            self.state = 'ERROR'
            self._record('ownership.initial', 'getpgid',
                         result='UNKNOWN', **_error(error))

    def _record(self, stage, operation, **fields):
        key = (stage, operation, fields.get('result'), fields.get('errno'),
               fields.get('error_type'))
        if key in self._event_keys:
            return
        if len(self.events) >= MAX_EVENTS:
            self.events_dropped += 1
            return
        self._event_keys.add(key)
        self.events.append(_event(self.clock, stage, operation, pid=self.pid, **fields))

    def snapshot(self):
        return dict(pid=self.pid, role=self.role, owner_pid=self.owner_pid,
                    state=self.state, returncode=self.returncode,
                    raw_status=self.raw_status, reaped=self.reaped,
                    exit_status_observed=self.reaped,
                    ownership_valid=self.ownership_valid,
                    running_samples=self.running_samples,
                    events=[dict(e) for e in self.events],
                    events_dropped=self.events_dropped)

    def poll(self, stage='poll'):
        """Nonblocking raw wait; ECHILD is unavailable status, never exit zero."""
        if self.reaped or self.state == 'UNKNOWN':
            return self.snapshot()
        if os.getpid() != self.owner_pid:
            self.state = 'UNKNOWN'
            self.ownership_valid = False
            self._record(stage, 'waitpid', result='FOREIGN_OWNER')
            return self.snapshot()
        try:
            pid, status = os.waitpid(self.pid, os.WNOHANG)
        except OSError as error:
            self.state = 'UNKNOWN' if error.errno == errno.ECHILD else 'ERROR'
            if self.state == 'UNKNOWN':
                self.ownership_valid = False
            self._record(stage, 'waitpid', result=self.state, **_error(error))
            return self.snapshot()
        if type(pid) is not int or type(status) is not int or status < 0:
            self.state = 'UNKNOWN'
            self.ownership_valid = False
            self._record(stage, 'waitpid', result='INVALID_WAIT_RESULT')
            return self.snapshot()
        if pid == 0:
            self.state = 'RUNNING'
            self.running_samples += 1
            return self.snapshot()
        if pid != self.pid:
            self.state = 'UNKNOWN'
            self.ownership_valid = False
            self._record(stage, 'waitpid', result='INVALID_WAIT_RESULT')
            return self.snapshot()
        if not (os.WIFEXITED(status) or os.WIFSIGNALED(status)):
            self.state = 'ERROR'
            self._record(stage, 'waitpid', result='NONTERMINAL_WAIT_STATUS', raw_status=status)
            return self.snapshot()
        self.raw_status = status
        self.returncode = os.waitstatus_to_exitcode(status)
        self.process.returncode = self.returncode
        self.reaped = True
        self.ownership_valid = False
        self.state = 'REAPED'
        self._record(stage, 'waitpid', result='REAPED', raw_status=status,
                     returncode=self.returncode)
        return self.snapshot()


def cleanup_owned(native, watcher, *, deadline, close_pipe, observe_group,
                  clock=time.monotonic, sleep=time.sleep):
    """Clean both children independently within one caller-owned time budget.

    Group probe and signal errors never suppress raw reaping. The watcher gets
    a short cooperation window after close_pipe before an emergency signal.
    A recovered signal/probe error remains an issue even when cleanup closes.
    """
    started = clock()
    if not (_finite(started) and _finite(deadline) and
            deadline - started <= MAX_CLEANUP_SECONDS + 1e-9):
        raise ValueError('cleanup deadline must be finite and at most two seconds ahead')
    if not callable(close_pipe) or not callable(observe_group):
        raise ValueError('cleanup callbacks required')
    for child in (native, watcher):
        if child is not None and not isinstance(child, OwnedChild):
            raise ValueError('OwnedChild or None required')
    if native is not None and watcher is not None and native.pid == watcher.pid:
        raise ValueError('distinct native and watcher required')
    pairs = [(slot, child) for slot, child in (('native', native), ('watcher', watcher))
             if child is not None]
    children = [child for slot, child in pairs]
    events, issues = [], []
    dropped = 0

    def record(stage, operation, *, issue=False, **fields):
        nonlocal dropped
        event = _event(clock, stage, operation, **fields)
        if len(events) < MAX_EVENTS:
            events.append(event)
            if issue:
                issues.append(dict(event))
        else:
            dropped += 1

    def raw_poll(child, stage):
        if child is None:
            return
        try:
            child.poll(stage)
        except Exception as error:
            record(stage, 'waitpid', issue=True, pid=child.pid, **_error(error))

    def signal_owned(child, stage):
        if child is None or child.reaped or not child.ownership_valid:
            return
        if os.getpid() != child.owner_pid or child.pid == os.getpgrp():
            child.ownership_valid = False
            child.state = 'UNKNOWN'
            record(stage, 'ownership', issue=True, pid=child.pid, result='FOREIGN_OWNER')
            return
        # A positive foreign-group result revokes permission. A denied probe
        # does not erase the original isolated direct-child ownership proof.
        try:
            pgid = os.getpgid(child.pid)
            if pgid != child.pid:
                child.ownership_valid = False
                child.state = 'ERROR'
                record(stage, 'getpgid', issue=True, pid=child.pid,
                       result='FOREIGN_GROUP', observed_pgid=pgid)
                return
            record(stage, 'getpgid', pid=child.pid, result='OWNED_GROUP')
        except ProcessLookupError as error:
            record(stage, 'getpgid', pid=child.pid, result='ABSENT', **_error(error))
            return
        except OSError as error:
            record(stage, 'getpgid', issue=True, pid=child.pid,
                   result='UNKNOWN', **_error(error))
        try:
            os.killpg(child.pid, signal.SIGKILL)
            record(stage, 'killpg', pid=child.pid, result='SENT', signal=signal.SIGKILL)
            return
        except ProcessLookupError as error:
            record(stage, 'killpg', pid=child.pid, result='ABSENT', **_error(error))
            return
        except OSError as error:
            record(stage, 'killpg', issue=True, pid=child.pid,
                   result='ERROR', **_error(error))
        # Poll before the direct-PID fallback: a reaped PID must never be
        # signalled after its identity can be reused by the operating system.
        raw_poll(child, stage + '.before_pid_fallback')
        if child.reaped or not child.ownership_valid:
            return
        try:
            os.kill(child.pid, signal.SIGKILL)
            record(stage, 'kill', pid=child.pid, result='SENT', signal=signal.SIGKILL)
        except ProcessLookupError as error:
            record(stage, 'kill', pid=child.pid, result='ABSENT', **_error(error))
        except OSError as error:
            record(stage, 'kill', issue=True, pid=child.pid,
                   result='ERROR', **_error(error))

    if started >= deadline:
        record('cleanup.deadline', 'deadline', issue=True,
               result='ALREADY_REACHED_BEFORE_CLEANUP')
    for child in children:
        raw_poll(child, 'cleanup.initial')
    signal_owned(native, 'cleanup.native_signal')
    raw_poll(native, 'cleanup.after_native_signal')
    try:
        close_pipe()
        record('cleanup.pipe', 'close_pipe', result='CLOSED')
    except Exception as error:
        record('cleanup.pipe', 'close_pipe', issue=True, result='ERROR', **_error(error))
    grace_deadline = min(deadline, clock() + WATCHER_GRACE_SECONDS)
    watcher_signalled = False
    rounds = 0
    while True:
        rounds += 1
        for child in children:
            raw_poll(child, 'cleanup.reap')
        now = clock()
        if not watcher_signalled and watcher is not None and now >= grace_deadline:
            signal_owned(watcher, 'cleanup.watcher_signal')
            watcher_signalled = True
            raw_poll(watcher, 'cleanup.after_watcher_signal')
        if all(child.reaped or child.state == 'UNKNOWN' for child in children):
            break
        if now >= deadline:
            record('cleanup.deadline', 'deadline', issue=True, result='UNRESOLVED')
            break
        if rounds >= 512:
            record('cleanup.clock', 'clock', issue=True, result='POLL_LOOP_BOUND')
            break
        remaining = deadline - now
        if not watcher_signalled and watcher is not None:
            remaining = min(remaining, max(0.0, grace_deadline - now))
        sleep(min(POLL_SECONDS, remaining))
    for child in children:
        raw_poll(child, 'cleanup.final_reap')
    groups = {}
    for slot, child in pairs:
        try:
            if clock() >= deadline:
                raise TimeoutError('shared cleanup deadline reached before group observation')
            observation = observe_group(child.pid)
            if type(observation) is not dict or observation.get('state') not in ('ABSENT', 'PRESENT', 'UNKNOWN'):
                raise ValueError('invalid group observation')
            groups[slot] = dict(observation)
            record('cleanup.group_observation', 'observe_group',
                   issue=observation['state'] != 'ABSENT', pid=child.pid,
                   result=observation['state'])
        except Exception as error:
            groups[slot] = dict(state='UNKNOWN', **_error(error))
            record('cleanup.group_observation', 'observe_group', issue=True,
                   pid=child.pid, result='UNKNOWN', **_error(error))
    for child in children:
        for event in child.events:
            if event.get('result') not in ('REAPED',):
                if len(issues) < MAX_EVENTS:
                    issues.append(dict(event))
    deadline_exceeded = clock() > deadline
    complete = (all(child.reaped and groups[slot]['state'] == 'ABSENT'
                    for slot, child in pairs) and not deadline_exceeded and dropped == 0 and
                all(child.events_dropped == 0 for child in children))
    return dict(schema='A1B2A3_HOST_REAPING_V1', cleanup_complete=complete,
                exit_status_observed=bool(children) and all(child.reaped for child in children),
                native=None if native is None else native.snapshot(),
                watcher=None if watcher is None else watcher.snapshot(),
                group_observations=groups, events=events, issues=issues,
                events_dropped=dropped, started_monotonic=started,
                deadline_monotonic=deadline, elapsed_seconds=clock() - started,
                deadline_exceeded=deadline_exceeded,
                poll_rounds=rounds, process_started=False,
                transport_started=False, retry_performed=False)
