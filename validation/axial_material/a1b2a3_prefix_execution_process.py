"""Thin fixed-prefix adapter for the independently reaping Host monitor.

No PLAN, authorization, claim or process is created on import. The execution
owner authenticates this file and the complete local dependency closure. A
bounded cutoff is a closed observation window, never a converged solution.
"""
from __future__ import annotations

import math
import json
import os
from pathlib import Path
import signal
import time

import a1b2a3_host_process_v2 as repaired

RSS_CAP = 512 * 2**20
HOST_SECONDS = 300
NATIVE_SECONDS = 20
ROLES = ('readonly_check', 'native_once', 'permission_probe')
Refusal = repaired.base.Refusal
ProbeRefusal = repaired.base.ProbeRefusal
need = repaired.need

# Explicit immediate implementation/test dependencies. The owner must also pin
# recursive imports (notably equation_execution_resources' accounting chain).
IMMEDIATE_DEPENDENCY_NAMES = (
    'a1b2a3_host_process_v2.py', 'test_a1b2a3_host_process_v2.py',
    'a1b2a3_host_reaping.py', 'test_a1b2a3_host_reaping.py',
    'a1b2a3_equation_execution_process.py', 'test_a1b2a3_equation_execution_process.py',
    'a1b2a3_equation_execution_resources.py', 'test_a1b2a3_equation_execution_resources.py',
)


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _contract(role, wall_cap):
    need(role in ROLES, 'fixed-prefix monitor role')
    need(repaired.RSS_CAP == RSS_CAP and repaired.HOST_SECONDS == HOST_SECONDS and
         repaired.NATIVE_SECONDS == NATIVE_SECONDS, 'repaired monitor limits changed')
    need(_finite(wall_cap) and 0 < wall_cap <= HOST_SECONDS, 'bounded wall cap')
    need(role != 'native_once' or wall_cap == NATIVE_SECONDS, 'native wall cap must remain 20 seconds')


def validate_request(argv, cwd, stdin_path, log_path, host_started, wall_cap,
                     checkpoint, env, python_pin, ps_pin, role):
    _contract(role, wall_cap)
    return repaired.validate_request(argv, cwd, stdin_path, log_path, host_started,
        wall_cap, checkpoint, env, python_pin, ps_pin, role)


def monitor_bounded(argv, cwd, stdin_path, log_path, host_started, wall_cap,
                    checkpoint, env, *, python_pin, ps_pin, role):
    _contract(role, wall_cap)
    # Return failures unchanged so the owner can preserve their original facts.
    return repaired.monitor_bounded(argv, cwd, stdin_path, log_path, host_started,
        wall_cap, checkpoint, env, python_pin=python_pin, ps_pin=ps_pin, role=role)


def preflight_probe(python_pin, ps_pin, cwd, host_started, checkpoint, env):
    """Separately prove parent recovery and an actual independent watcher kill.

    The historical v2 permission-probe refusal is never reclassified. Here a
    fresh parent-cutoff observation and another fresh EOF-triggered watcher
    observation prove distinct capabilities, using only fixed Python dummies.
    """
    _contract('permission_probe', 5); checkpoint()
    started = time.monotonic()
    report = dict(schema='SPOT_PREFIX_COMPOUND_PERMISSION_PREFLIGHT_V1',
        status='STOPPED_COMPOUND_PERMISSION_PREFLIGHT', native_started=False,
        transport_started=False, execution_claim_created=False,
        native_role_consumed=False, retry_performed=False,
        historical_refusal_reclassified=False)
    try:
        path = Path(cwd)/('EXECUTION_PROBE_PARENT_KILL_'+str(os.getpid())+'.log')
        args = [python_pin['path'], '-B', '-s', '-S', '-c', LIVE_PREFIX+'import time; time.sleep(10)']
        parent = monitor_bounded(args, cwd, None, path, host_started, .35, checkpoint, env,
            python_pin=python_pin, ps_pin=ps_pin, role='readonly_check')
        report['parent_recovery_probe'] = parent
        parent_closed = _validate_recovery(parent, 'readonly_check')
        actions = parent['cleanup']['events']
        need(parent['reason'] == 'WALL_CAP' and parent_closed['returncode'] == -int(signal.SIGKILL) and
             parent['samples'] > 0 and parent['elapsed_seconds'] >= .35 and
             any(e.get('stage') == 'cleanup.native_signal' and e.get('operation') in ('killpg','kill') and
                 e.get('result') == 'SENT' for e in actions), 'observed parent signal and raw recovery required')
        report['parent_recovery_qualification'] = parent_closed
        checkpoint()
        watcher = _watcher_permission_probe(python_pin, ps_pin, cwd, host_started, checkpoint, env)
        report['watcher_permission_probe'] = watcher
        report['watcher_permission_qualification'] = _validate_watcher_probe(watcher)
        checkpoint(); report['status'] = 'PASS_COMPOUND_SAME_HOST_PERMISSION_PREFLIGHT'
    except BaseException as error:
        report['reason'] = type(error).__name__+': '+str(error)
        report['elapsed_seconds'] = time.monotonic()-started
        raise ProbeRefusal(report) from error
    report['elapsed_seconds'] = time.monotonic()-started
    return report


def _watcher_permission_probe(python_pin, ps_pin, cwd, host_started, checkpoint, env):
    """One owned Python sleeper; the frozen watcher must kill before cleanup.

    A failed observation still triggers independent emergency cleanup. Such a
    cleanup can recover processes but cannot qualify watcher permissions.
    """
    args = [python_pin['path'], '-B', '-s', '-S', '-c', LIVE_PREFIX+'import time; time.sleep(10)']
    repaired.validate_request(args, cwd, None, None, host_started, 5, checkpoint, env,
        python_pin, ps_pin, 'permission_probe')
    started = time.monotonic()
    outer = getattr(checkpoint, 'deadline', host_started+HOST_SECONDS)
    deadline = min(started+5, host_started+HOST_SECONDS-2, outer-2)
    need(deadline > started, 'watcher probe and cleanup reserve required')
    report = dict(schema='SPOT_PREFIX_WATCHER_PERMISSION_PROBE_V1', status='STOPPED_WATCHER_PROBE',
        owner_pid=os.getpid(), pid=None, watcher_pid=None, native_started=False,
        transport_started=False, execution_claim_created=False, native_role_consumed=False,
        retry_performed=False, expected_pipe_reason='PARENT_EOF', samples=0,
        sampled_host_tree_peak_bytes=0, cleanup_errors=[],
        started_monotonic=started, deadline_monotonic=deadline,
        both_reaped_before_emergency_cleanup=False, owner_eof_sent=False,
        parent_signal_before_cleanup=False)
    native = watcher = None
    read_fd = write_fd = status_read = status_write = None
    token = None
    try:
        checkpoint()
        child = repaired.subprocess.Popen(args, cwd=cwd, stdin=repaired.subprocess.DEVNULL,
            stdout=repaired.subprocess.DEVNULL, stderr=repaired.subprocess.DEVNULL,
            env=env, close_fds=True, start_new_session=True)
        native = repaired.reaping.OwnedChild(child, 'native'); report['pid'] = native.pid
        need(native.ownership_valid, 'new isolated watcher-probe child required')
        token = repaired.owned_token(native.pid); report['target_token'] = token
        read_fd, write_fd = os.pipe(); status_read, status_write = os.pipe()
        watcher_argv = [python_pin['path'], '-B', '-s', '-S', str(Path(repaired.__file__).absolute()),
            '--watch-parent', str(read_fd), str(status_write), str(native.pid), repr(deadline),
            json.dumps(token, separators=(',',':'))]
        witness = repaired.subprocess.Popen(watcher_argv, cwd=cwd, stdin=repaired.subprocess.DEVNULL,
            stdout=repaired.subprocess.DEVNULL, stderr=repaired.subprocess.DEVNULL, env=env,
            close_fds=True, pass_fds=(read_fd,status_write), start_new_session=True)
        watcher = repaired.reaping.OwnedChild(witness, 'watcher'); report['watcher_pid'] = watcher.pid
        report['watcher_argv'] = watcher_argv
        watcher_token = repaired.owned_token(watcher.pid); report['watcher_token'] = watcher_token
        need(token['pid']==native.pid and watcher_token['pid']==watcher.pid and
             all(t['uid']==t['ruid']==os.getuid() for t in (token,watcher_token)),
             'both fresh process birth identities and current UID required')
        os.close(read_fd); read_fd = None; os.close(status_write); status_write = None
        need(watcher.ownership_valid, 'new isolated watcher required')
        while True:
            checkpoint()
            peak = repaired.resource.getrusage(repaired.resource.RUSAGE_SELF).ru_maxrss * (1 if repaired.sys.platform=='darwin' else 1024)
            need(peak < RSS_CAP and time.monotonic() < deadline, 'watcher probe time/RSS limit')
            for owned in (native, watcher): owned.poll('watcher_probe.raw_wait')
            if native.reaped and watcher.reaped:
                report['both_reaped_before_emergency_cleanup'] = True; break
            need(all(owned.reaped or owned.state == 'RUNNING' for owned in (native,watcher)),
                 'watcher probe raw exit state unavailable')
            snapshot = repaired.base.sample_tree(ps_pin, os.getpid(), deadline)
            report['samples'] += 1
            report['sampled_host_tree_peak_bytes'] = max(report['sampled_host_tree_peak_bytes'], snapshot['rss_bytes'])
            need(snapshot['rss_bytes'] < RSS_CAP, 'complete watcher probe Host tree RSS cap')
            need(not repaired.base.workload_children(snapshot['processes'],native.pid), 'dummy descendants refused')
            need(not repaired.base.workload_children(snapshot['processes'],watcher.pid), 'watcher descendants refused')
            if write_fd is not None:
                need({native.pid,watcher.pid}<={row['pid'] for row in snapshot['processes']},
                     'both live children must appear in the complete first process-tree sample')
            observe = getattr(checkpoint,'observe_processes',None)
            if callable(observe):
                live = {os.getpid()}
                for owned in (native,watcher):
                    if owned.poll('watcher_probe.fd_wait')['state']=='RUNNING': live.add(owned.pid)
                observe(dict(snapshot,processes=[r for r in snapshot['processes'] if r['pid'] in live],
                    owned_live_pids=sorted(live),workload_pid=native.pid,watcher_pid=watcher.pid,
                    process_table_excludes_finished_ps_helper=True,rss_bytes_is_entire_sampled_host_subtree=True))
            if write_fd is not None:
                fd = write_fd; write_fd = None; os.close(fd)
                report['owner_eof_sent'] = True
            remaining = deadline-time.monotonic()
            if remaining>0: time.sleep(min(.01,remaining))
    except BaseException as error:
        report['error'] = dict(error_type=type(error).__name__,message=str(error))
    finally:
        cleanup_deadline = min(time.monotonic()+2,host_started+HOST_SECONDS,outer)
        def close_pipe():
            nonlocal write_fd
            if write_fd is not None:
                fd = write_fd; write_fd = None; os.close(fd)
        try:
            report['cleanup'] = repaired.reaping.cleanup_owned(native,watcher,deadline=cleanup_deadline,
                close_pipe=close_pipe,observe_group=lambda pgid:repaired.observe_group(ps_pin,pgid,cleanup_deadline))
        except BaseException as error:
            report['cleanup_errors'].append(dict(stage='independent_cleanup',error_type=type(error).__name__,message=str(error)))
        if status_write is not None:
            fd = status_write; status_write = None
            try: os.close(fd)
            except OSError as error: report['cleanup_errors'].append(dict(stage='status_writer',message=str(error)))
        if status_read is not None:
            try:
                report['watcher_receipt'] = repaired.read_watcher_receipt(status_read,report['watcher_pid'],report['pid'],target_token=token)
            except BaseException as error:
                report['cleanup_errors'].append(dict(stage='watcher_receipt',error_type=type(error).__name__,message=str(error)))
        for label,pin in (('python',python_pin),('ps',ps_pin)):
            try: repaired.base.verify_tool(pin,label,full=False)
            except BaseException as error:
                report['cleanup_errors'].append(dict(stage='final_tool_'+label,message=str(error)))
        for descriptor in (read_fd,write_fd,status_read,status_write):
            if descriptor is not None:
                try: os.close(descriptor)
                except OSError as error: report['cleanup_errors'].append(dict(stage='close_fd',message=str(error)))
        report['elapsed_seconds'] = time.monotonic()-started
        report['host_elapsed_seconds'] = time.monotonic()-host_started
    return report


def _validate_watcher_probe(report):
    need(type(report) is dict and report.get('schema')=='SPOT_PREFIX_WATCHER_PERMISSION_PROBE_V1' and
         not report.get('error') and report.get('cleanup_errors')==[] and
         report.get('both_reaped_before_emergency_cleanup') is True and report.get('owner_eof_sent') is True and
         report.get('parent_signal_before_cleanup') is False, 'independent watcher termination was not observed')
    need(report.get('native_started') is False and report.get('transport_started') is False and
         report.get('execution_claim_created') is False and report.get('native_role_consumed') is False and
         report.get('retry_performed') is False, 'watcher probe must remain nontransport')
    owner,pid,watcher = (report.get(k) for k in ('owner_pid','pid','watcher_pid'))
    need(all(_integer(p,2) for p in (owner,pid,watcher)) and len({owner,pid,watcher})==3, 'distinct owned PIDs required')
    for key,expected in (('target_token',pid),('watcher_token',watcher)):
        token=report.get(key)
        need(type(token) is dict and set(token)=={'pid','uid','ruid','start_sec','start_usec'} and
             all(type(n) is int for n in token.values()) and token['pid']==expected and
             token['uid']==token['ruid']==os.getuid(), 'complete owned child birth identities required')
    need(_integer(report.get('samples'),1) and _integer(report.get('sampled_host_tree_peak_bytes'),1) and
         report['sampled_host_tree_peak_bytes']<RSS_CAP and
         _finite(report.get('host_elapsed_seconds')) and 0<=report['host_elapsed_seconds']<HOST_SECONDS,
         'sampled whole tree and original Host budget required')
    cleanup=report.get('cleanup',{})
    need(cleanup.get('schema')=='A1B2A3_HOST_REAPING_V1' and cleanup.get('cleanup_complete') is True and
         cleanup.get('deadline_exceeded') is False and cleanup.get('events_dropped')==0 and cleanup.get('issues')==[],
         'independent watcher-probe cleanup required')
    _raw_child(cleanup.get('native'),pid,returncode=-int(signal.SIGKILL),owner_pid=owner)
    _raw_child(cleanup.get('watcher'),watcher,returncode=0,owner_pid=owner)
    need(not any(e.get('operation') in ('kill','killpg') for e in cleanup.get('events',[])),
         'emergency parent signalling cannot prove watcher permissions')
    for name,expected in (('native',pid),('watcher',watcher)):
        group=cleanup.get('group_observations',{}).get(name,{})
        need(group.get('state')=='ABSENT' and group.get('pgid')==expected,'independent group absence required')
    receipt=report.get('watcher_receipt',{}); actions=receipt.get('events',[])
    need(receipt.get('schema')=='SPOT_HOST_WATCHER_V2' and receipt.get('status')=='REPORTED' and
         receipt.get('reason')=='PARENT_EOF' and receipt.get('watcher_pid')==watcher and receipt.get('target_pid')==pid and
         receipt.get('target_token')==report.get('target_token') and receipt.get('signal_sent') is True and
         receipt.get('exit_status_observed') is False and receipt.get('target_exit_time_known') is False and
         type(actions) is list and any(e.get('operation')=='identity' and e.get('result')=='MATCH' for e in actions) and
         any(e.get('operation') in ('kill','killpg') and e.get('result')=='SIGNAL_SYSCALL_SUCCEEDED' for e in actions),
         'fresh watcher identity match and actual successful signal are mandatory')
    need(not any(e.get('result') in ('ERROR','FOREIGN_GROUP') for e in actions), 'watcher permission error retained')
    return dict(status='PASS_INDEPENDENT_WATCHER_EOF_SIGNAL_AND_RAW_REAP',
        watcher_signal_observed=True, parent_emergency_signal_used=False,
        native_raw_status=cleanup['native']['raw_status'],native_returncode=cleanup['native']['returncode'],
        watcher_raw_status=cleanup['watcher']['raw_status'],watcher_returncode=cleanup['watcher']['returncode'],
        independent_group_absence=True,transport_started=False)


def _raw_child(child, pid, *, returncode=None, owner_pid=None):
    need(type(child) is dict and child.get('pid') == pid and
         child.get('state') == 'REAPED' and child.get('reaped') is True and
         child.get('exit_status_observed') is True, 'actual child reaping required')
    need(owner_pid is None or child.get('owner_pid') == owner_pid, 'child owner differs')
    raw = child.get('raw_status')
    need(_integer(raw) and (os.WIFEXITED(raw) or os.WIFSIGNALED(raw)), 'terminal raw wait status required')
    code = child.get('returncode')
    need(type(code) is int and code == os.waitstatus_to_exitcode(raw), 'raw status and exit code differ')
    need(returncode is None or code == returncode, 'child and monitor exit code differ')
    need(child.get('events_dropped', 0) == 0, 'child evidence was truncated')
    return raw, code


def _validate_recovery(report, role):
    """Validate observed closure; group absence cannot supply a missing exit.

The watchdog may report that the already killed native no longer exposes its
birth identity. If parent raw reaping and both independent group observations
close, a cutoff remains usable; watchdog protection is returned truthfully.
"""
    need(type(report) is dict and report.get('schema') == 'SPOT_HOST_PROCESS_MONITOR_V2' and
         report.get('role') == role, 'new repaired monitor report required')
    _contract(role, report.get('wall_cap_seconds'))
    need(report.get('host_cap_seconds') == HOST_SECONDS and report.get('rss_cap_bytes') == RSS_CAP,
         'reported resource limits changed')
    need(report.get('retry_performed') is False and report.get('claim_not_handled') is True,
         'monitor cannot claim or retry')
    need(report.get('native_launcher_attempted') is (role == 'native_once'), 'native role attempt mismatch')
    need(report.get('memory_hard_ceiling_proven') is False, 'sampled RSS cannot establish hard ceiling')
    peak = report.get('sampled_host_tree_peak_bytes')
    need(_integer(peak) and peak < RSS_CAP and _integer(report.get('samples')), 'entire sampled tree RSS bound')
    need(_finite(report.get('host_elapsed_seconds')) and 0 <= report['host_elapsed_seconds'] < HOST_SECONDS,
         'complete Host wall limit exceeded')
    started, deadline = report.get('started_monotonic'), report.get('effective_deadline_monotonic')
    need(_finite(started) and _finite(deadline) and 0 < deadline-started <= report['wall_cap_seconds']+1e-9,
         'bounded absolute native deadline required')
    need(_finite(report.get('elapsed_seconds')) and 0 <= report['elapsed_seconds'], 'monitor elapsed time required')
    pid, owner = report.get('pid'), report.get('owner_pid')
    need(_integer(pid, 2) and _integer(owner, 2) and pid != owner, 'owned native PID required')
    cleanup = report.get('cleanup')
    need(type(cleanup) is dict and cleanup.get('schema') == 'A1B2A3_HOST_REAPING_V1' and
         report.get('cleanup_complete') is True and cleanup.get('cleanup_complete') is True and
         cleanup.get('deadline_exceeded') is False and cleanup.get('events_dropped') == 0 and
         cleanup.get('issues') == [] and report.get('cleanup_errors') == [], 'independent clean recovery required')
    raw, code = _raw_child(cleanup.get('native'), pid, owner_pid=owner)
    need(report.get('raw_status') == raw and type(report.get('raw_status')) is int and
         report.get('returncode') == code and type(report.get('returncode')) is int and
         report.get('exit_status_observed') is True, 'monitor must preserve actual raw terminal status')
    groups = cleanup.get('group_observations')
    need(type(groups) is dict and report.get('group_absent') is True and
         groups.get('native', {}).get('state') == 'ABSENT' and
         groups['native'].get('pgid') == pid, 'independent native group absence required')
    watcher = report.get('watcher_pid')
    immediate = report.get('watcher_not_required_already_reaped')
    protection = report.get('watcher_protection_confirmed')
    need(type(immediate) is bool and type(protection) is bool, 'watcher qualification must be explicit')
    if immediate:
        need(role != 'permission_probe' and watcher is None and cleanup.get('watcher') is None and
             report.get('watcher_receipt', {}).get('status') == 'NOT_REQUIRED_ALREADY_REAPED' and
             report.get('reason') == 'EXITED' and code == 0, 'watcher exemption only after true immediate success')
    else:
        need(_integer(watcher, 2) and watcher not in (pid, owner), 'independent watcher PID required')
        _raw_child(cleanup.get('watcher'), watcher, returncode=0, owner_pid=owner)
        need(type(report.get('watcher_returncode')) is int and report['watcher_returncode'] == 0 and
             groups.get('watcher', {}).get('state') == 'ABSENT' and groups['watcher'].get('pgid') == watcher and
             report.get('watcher_protocol_complete') is True, 'watcher raw recovery and protocol required')
        receipt = report.get('watcher_receipt', {})
        need(receipt.get('schema') == 'SPOT_HOST_WATCHER_V2' and receipt.get('status') == 'REPORTED' and
             receipt.get('watcher_pid') == watcher and receipt.get('target_pid') == pid and
             receipt.get('exit_status_observed') is False and receipt.get('target_exit_time_known') is False and
             receipt.get('reason') in ('CANCEL', 'STOP', 'PARENT_EOF', 'DEADLINE'), 'independent watcher receipt required')
    return dict(status='PASS_OBSERVED_PROCESS_CLOSURE', role=role, returncode=code,
        raw_status=raw, exit_status_observed=True, cleanup_complete=True,
        watcher_protection_confirmed=protection, sampled_host_tree_peak_bytes=peak,
        host_elapsed_seconds=report['host_elapsed_seconds'], scientific_acceptance=False,
        transport_authorization_created=False, execution_claim_created=False, retry_performed=False)


def validate_closed_monitor(report, role):
    """Require successful read-only/probe closure or a bounded native window."""
    result = _validate_recovery(report, role)
    code = result['returncode']; protection = result['watcher_protection_confirmed']
    immediate = report['watcher_not_required_already_reaped']; reason = report.get('reason')
    if role == 'permission_probe':
        need(reason == 'PROBE_VERIFIED' and report.get('status') == 'PASS_SAME_HOST_PERMISSION_PREFLIGHT' and
             protection and report.get('native_started') is False and
             report.get('execution_claim_created') is False, 'same-Host permissions were not proved')
    elif role == 'readonly_check':
        need(reason == 'EXITED' and code == 0 and report.get('status') == 'PASS_EXIT_ZERO' and
             (immediate or protection), 'read-only checker did not close successfully')
    else:
        need(reason in ('WALL_CAP', 'CPU_CAP', 'EXITED'), 'native observation ended for an unapproved reason')
        if reason == 'EXITED':
            need(code == 0 and report.get('status') == 'PASS_EXIT_ZERO' and (immediate or protection),
                 'native natural exit must be successful')
        else:
            need(report.get('status') == 'STOPPED_NO_RETRY' and code in (0, -signal.SIGKILL, -signal.SIGXCPU),
                 'bounded cutoff cannot conceal another native failure')
            if reason == 'WALL_CAP':
                need(report['elapsed_seconds'] >= report['effective_deadline_monotonic']-report['started_monotonic'],
                     'wall cutoff precedes deadline')
            else:
                cpu = report.get('sampled_workload_cpu_seconds')
                need(_finite(cpu) and cpu >= NATIVE_SECONDS, 'CPU cutoff lacks CPU-limit observation')
    return result


LIVE_CASES = (
    ('EXIT_ZERO', 'import time; time.sleep(.15); raise SystemExit(0)', 5., 0, 'EXITED'),
    ('EXIT_SEVEN', 'import time; time.sleep(.15); raise SystemExit(7)', 5., 7, 'NONZERO_EXIT'),
    ('WALL_CUTOFF', 'import time; time.sleep(10)', .35, -int(signal.SIGKILL), 'WALL_CAP'),
)
LIVE_PREFIX = 'import resource; resource.setrlimit(resource.RLIMIT_CPU,(20,20)); resource.setrlimit(resource.RLIMIT_CORE,(0,0)); '


class _LiveBudget:
    def __init__(self, checkpoint, started):
        self.checkpoint, self.started = checkpoint, started
        self.deadline = started+20
    def __call__(self):
        self.checkpoint()
        need(time.monotonic()-self.started < 20, 'complete Python probe suite 20 second cap')
    def observe_processes(self, snapshot):
        observe = getattr(self.checkpoint, 'observe_processes', None)
        if callable(observe): observe(snapshot)
        self()


def run_live(python_pin, ps_pin, cwd, host_started, checkpoint, env):
    """At most three fixed Python dummies plus permission probe, no native role.

    The caller owns persistent publication, full resource accounting and the
    shared 300 second Host clock. This function has an additional 20 second
    entire-suite limit and exclusive flat log names; there is no retry loop.
    """
    started = time.monotonic(); check = _LiveBudget(checkpoint, started)
    cwd = repaired.base.ordinary_path(cwd, directory=True)
    logs = {name:Path(cwd)/('EXECUTION_PROBE_'+name+'.log') for name, *_ in LIVE_CASES}
    need(all(not os.path.lexists(path) for path in logs.values()), 'exclusive unused Python probe logs required')
    report = dict(schema='SPOT_PREFIX_EXECUTION_PROCESS_LIVE_V1', status='STOPPED_PROBE_NO_RETRY',
        cases=[], native_started=False, transport_started=False, execution_claim_created=False,
        native_role_consumed=False, retry_performed=False, suite_cap_seconds=20,
        shared_host_started_monotonic=host_started)
    try:
        check()
        report['permission_probe'] = preflight_probe(python_pin, ps_pin, cwd, host_started, check, env)
        for name, source, cap, expected, reason in LIVE_CASES:
            check()
            need(time.monotonic()-started+cap+2 < 20, 'full dummy and cleanup reserve required')
            args = [python_pin['path'], '-B', '-s', '-S', '-c', LIVE_PREFIX+source]
            item = monitor_bounded(args, cwd, None, logs[name], host_started, cap, check, env,
                python_pin=python_pin, ps_pin=ps_pin, role='readonly_check')
            report['cases'].append(dict(name=name, monitor=item))
            result = _validate_recovery(item, 'readonly_check')
            need(item['reason'] == reason and result['returncode'] == expected,
                 'fixed Python dummy outcome differs: '+name)
            if name == 'EXIT_ZERO': validate_closed_monitor(item, 'readonly_check')
            if name == 'WALL_CUTOFF':
                need(item['elapsed_seconds'] >= cap, 'dummy cutoff precedes requested deadline')
            report['cases'][-1]['closure'] = result
        check(); report['status'] = 'PASS_FIXED_PYTHON_PROCESS_PROBES_NO_TRANSPORT'
    except BaseException as error:
        report['error'] = dict(error_type=type(error).__name__, message=str(error))
        if isinstance(error, ProbeRefusal): report['permission_probe'] = error.report
    report['elapsed_seconds'] = time.monotonic()-started
    report['host_elapsed_seconds'] = time.monotonic()-host_started
    return report
