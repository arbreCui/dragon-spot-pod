"""Mock monitor regressions; opt-in live mode launches bounded Python dummies only.

Importing this module does not install an audit hook or launch any process.
The live harness is a separate invocation and cannot run Dragon, FD or a claim.
"""
from __future__ import annotations

import argparse
import errno
import gzip
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

import a1b2a3_host_process_v2 as p
import a1b2a3_host_reaping as reap
from a1b2a3_identity_recertification import stable_current_pin

FOLDER = Path(__file__).absolute().parent
PYTHON = '${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12'
NEW_SOURCES = ('a1b2a3_host_reaping.py', 'test_a1b2a3_host_reaping.py',
               'a1b2a3_host_process_v2.py', 'test_a1b2a3_host_process_v2.py',
               'a1b2a3_equation_closeout_repair.py', 'test_a1b2a3_equation_closeout_repair.py')
THREAD_KEYS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
               'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
RSS_CAP = 512 * 2**20
DUMMY_PREFIX = ('import resource; resource.setrlimit(resource.RLIMIT_CPU,(20,20)); '
                'resource.setrlimit(resource.RLIMIT_CORE,(0,0)); ')
DUMMY_SCRIPTS = {'exit_zero': DUMMY_PREFIX + 'import time; time.sleep(.15); raise SystemExit(0)',
                 'exit_seven': DUMMY_PREFIX + 'import time; time.sleep(.15); raise SystemExit(7)',
                 'wall_cutoff': DUMMY_PREFIX + 'import time; time.sleep(10)',
                 'owned_zombie': DUMMY_PREFIX + 'import os,time; os.write(1,b"READY\\n"); time.sleep(10)'}


def reject_process(event, args):
    if (event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.fork', 'os.posix_spawn'))
            or event in ('os.system', 'os.kill', 'os.killpg')):
        raise RuntimeError('mock tests prohibit real process launch or signals')


def _env():
    return dict({key: '1' for key in THREAD_KEYS}, PYTHONDONTWRITEBYTECODE='1',
                PYTHONNOUSERSITE='1', PATH='/usr/bin:/bin', HOME='${HOME}',
                LANG='C', LC_ALL='C')


def _peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def _need(value, message):
    if not value:
        raise AssertionError(message)


def _dummy_argv(name):
    _need(name in DUMMY_SCRIPTS, 'fixed dummy name required')
    return [PYTHON, '-B', '-s', '-S', '-c', DUMMY_SCRIPTS[name]]


def _write_report(path, report):
    _need(path.is_absolute() and path.suffix == '.gz' and path.parent.is_dir(),
          'absolute existing-parent .gz report path required')
    _need(not any(x.is_symlink() for x in (path, *path.parents)), 'report symlink refused')
    raw = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    _need(len(raw) < 256 * 2**10, 'compact live report bound')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        with gzip.GzipFile(fileobj=stream, mode='wb', mtime=0) as zipped:
            zipped.write(raw)
    return stable_current_pin(path)


def _raw_case_check(report, expected):
    _need(report['returncode'] == expected and report['exit_status_observed'] is True,
          'actual raw terminal status required')
    _need(report['cleanup']['native']['pid'] == report['pid'], 'same dummy PID must be reaped')
    _need(report['cleanup']['native']['raw_status'] is not None, 'missing raw wait status')
    _need(report['cleanup']['cleanup_complete'] is True, 'dummy and watcher cleanup incomplete')
    _need(report.get('watcher_receipt', {}).get('status') == 'REPORTED',
          'missing independent watcher receipt for a watcher-required live case')
    _need(report['watcher_returncode'] == 0, 'watcher did not raw-exit zero')
    _need(report['sampled_host_tree_peak_bytes'] < RSS_CAP, 'sampled whole Host RSS limit')
    _need(report['native_launcher_attempted'] is False, 'dummy must not consume native role')


def run_live(report_path):
    """One explicit invocation: at most four owned, fixed, non-transport dummies."""
    _need(str(Path(sys.executable).absolute()) == PYTHON, 'fixed Python required')
    _need(all(os.environ.get(key) == '1' for key in THREAD_KEYS), 'single-thread invocation required')
    _need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
          'isolated -B -s -S Python required')
    _need(report_path.is_absolute() and not report_path.exists(), 'exclusive absolute report required')
    started = time.monotonic()
    deadline = started + 20.
    def check():
        _need(time.monotonic() < deadline, '20 second entire dummy harness deadline')
        _need(_peak() < RSS_CAP, '512 MiB Host RSS limit')
    source_pins = {str(FOLDER/name): stable_current_pin(FOLDER/name, checkpoint=check)
                   for name in NEW_SOURCES}
    python_pin = stable_current_pin(PYTHON, checkpoint=check, allow_tool_hardlink=True)
    ps_pin = stable_current_pin('/bin/ps', checkpoint=check)
    report = dict(schema='A1B2A3_HOST_PROCESS_V2_LIVE_V1', status='FAILED',
                  source_pins=source_pins, python_pin=python_pin, ps_pin=ps_pin,
                  cases=[], native_started=False, transport_started=False,
                  execution_claim_created=False,
                  initialization_started=False, native_attempts=0, retries=0,
                  dummy_python_processes_started=0, watcher_processes_started=0,
                  original_native_exit_status_recovered=False,
                  original_execution_status_modified=False,
                  limits=dict(live_total_seconds=20, host_seconds=300, rss_bytes=RSS_CAP,
                              dummy_cpu_seconds=20, threads=1))
    def expired(signum, frame):
        raise TimeoutError('live harness absolute 20 second deadline')
    old_alarm = signal.signal(signal.SIGALRM, expired)
    old_timer = signal.setitimer(signal.ITIMER_REAL, max(.001, deadline-time.monotonic()))
    try:
        # Load the read-only birth-identity adapter before short dummy lifetimes.
        # This observes only the current Host; it grants no process authority.
        owner_token = p.owned_token(os.getpid())
        _need(owner_token['pid'] == os.getpid(), 'live Host birth identity mismatch')
        report['owner_birth_identity_observed'] = True
        with tempfile.TemporaryDirectory(prefix='spot-host-v2-live-') as temp:
            root = Path(temp).resolve()
            for name, wall, expected in (('exit_zero', 2., 0), ('exit_seven', 2., 7),
                                         ('wall_cutoff', .35, -signal.SIGKILL)):
                check()
                result = p.monitor_bounded(_dummy_argv(name), root, None, root/(name+'.log'),
                    started, wall, check, _env(), python_pin=python_pin, ps_pin=ps_pin,
                    role='readonly_check')
                report['cases'].append(dict(name=name, monitor=result))
                report['dummy_python_processes_started'] += int(result['pid'] is not None)
                report['watcher_processes_started'] += int(result['watcher_pid'] is not None)
                _raw_case_check(result, expected)
                if name == 'wall_cutoff':
                    _need(result['reason'] == 'WALL_CAP', 'sleep must trigger wall cutoff')
                else:
                    _need(result['reason'] == ('EXITED' if expected == 0 else 'NONZERO_EXIT'),
                          'raw exit classification differs')
            def zombie_started(case):
                report['cases'].append(case)
                report['dummy_python_processes_started'] += 1
            _live_zombie(root, started, deadline, check, python_pin, ps_pin,
                         on_started=zombie_started)
        check()
        _need(all(stable_current_pin(path, checkpoint=check) == pin
                  for path, pin in source_pins.items()), 'live-tested sources changed')
        report['status'] = 'PASS'
    except BaseException as exc:
        report['error'] = repr(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_alarm)
        if old_timer != (0., 0.):
            signal.setitimer(signal.ITIMER_REAL, *old_timer)
    report.update(elapsed_seconds=time.monotonic()-started, peak_rss_bytes=_peak())
    report['sampled_host_tree_peak_bytes'] = max(
        [report['peak_rss_bytes']] + [case.get('monitor', case).get('sampled_host_tree_peak_bytes', 0)
                                   for case in report['cases']])
    pin = _write_report(report_path, report)
    print(json.dumps(dict(status=report['status'], cases=len(report['cases']),
                          native_started=False, transport_started=False, report_pin=pin), allow_nan=False))
    return 0 if report['status'] == 'PASS' else 1


def _live_zombie(root, started, harness_deadline, check, python_pin, ps_pin, *, on_started):
    """Only the newly owned dummy is signalled, never a PID read from history."""
    process = subprocess.Popen(_dummy_argv('owned_zombie'), cwd=root, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=_env(), close_fds=True,
        start_new_session=True)
    owned = reap.OwnedChild(process, 'native')
    case = dict(name='owned_zombie', pid=owned.pid, watcher='NOT_APPLICABLE',
                ready_marker_observed=False, observed_probe=None,
                probe_proves_exit_code=False, native_started=False)
    on_started(case)
    try:
        _need(owned.ownership_valid, 'owned isolated zombie dummy required')
        ready, _, _ = select.select([process.stdout], [], [], min(1., harness_deadline-time.monotonic()))
        _need(bool(ready), 'dummy CPU/core limits ready marker timeout')
        _need(os.read(process.stdout.fileno(), 6) == b'READY\n', 'dummy limits not confirmed')
        case['ready_marker_observed'] = True
        check()
        sample = p.base.sample_tree(ps_pin, os.getpid(), min(harness_deadline, time.monotonic()+1))
        case['sampled_host_tree_peak_bytes'] = sample['rss_bytes']
        _need(sample['rss_bytes'] < RSS_CAP, 'zombie-case whole Host RSS limit')
        os.kill(owned.pid, signal.SIGKILL)
        # No poll/wait here: leave this direct child waitable for the probe.
        until = min(harness_deadline, time.monotonic()+.6)
        states = []
        while time.monotonic() < until:
            check()
            p.base.verify_tool(ps_pin, 'ps', full=False)
            state = subprocess.run([ps_pin['path'], '-p', str(owned.pid), '-o', 'stat='],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, env=_env(),
                timeout=max(.001, min(.2, until-time.monotonic())), check=False)
            p.base.verify_tool(ps_pin, 'ps', full=False)
            _need(state.returncode == 0 and state.stderr == '' and len(state.stdout) < 128,
                  'owned zombie state observation unavailable')
            states.append(state.stdout.strip())
            if state.stdout.strip().startswith('Z'):
                break
            time.sleep(.01)
        case['observed_states'] = states
        _need(bool(states) and states[-1].startswith('Z'), 'SIGKILL dummy not observed unreaped zombie')
        try:
            os.killpg(owned.pid, 0)
            case['observed_probe'] = dict(result='SYSCALL_SUCCEEDED', errno=None,
                                         proves_exit_status=False)
        except OSError as error:
            case['observed_probe'] = dict(result='OS_ERROR', errno=error.errno,
                error_type=type(error).__name__, message=str(error), proves_exit_status=False)
        case['eperm_reproduced'] = case['observed_probe']['errno'] == errno.EPERM
    finally:
        cleanup_deadline = min(time.monotonic()+2, started+300, harness_deadline)
        case['cleanup'] = reap.cleanup_owned(owned, None, deadline=cleanup_deadline,
            close_pipe=lambda: None,
            observe_group=lambda pgid: p.observe_group(ps_pin, pgid, cleanup_deadline))
        if process.stdout is not None:
            process.stdout.close()
    _need(case['cleanup']['cleanup_complete'], 'independent zombie cleanup incomplete')
    _need(case['cleanup']['native']['exit_status_observed'] and owned.returncode == -signal.SIGKILL,
          'independent zombie requires raw SIGKILL wait status')
    _need(case['cleanup']['watcher'] is None, 'independent case must not invent a watcher')
    return case


REAL_CHILD = reap.OwnedChild
REAL_CLEANUP = reap.cleanup_owned


class MonitorTests(unittest.TestCase):
    """Actual raw-reaping algorithm, artificial waitpid/signal/process tables."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='spot-host-v2-mock-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.now = 1000.
        self.children = []
        self.events = []
        self.exit_after = .15
        self.exit_rc = 0
        self.launch_failure = None
        self.sample_failure = None
        self.check_failure = None
        self.group_failure = None
        self.group_unknown = False
        self.wait_echild = False
        self.killpg_eperm = False
        self.rss = 100 * 2**20
        self.cpu = .1
        self.extra = False
        self.receipt_status = 'REPORTED'
        self.receipt_reason = None
        self.last_command = None
        self.receipt_signals = True
        self.python = {'path': PYTHON}
        self.ps = {'path': '/bin/ps'}
        self.argv = [PYTHON, '-B', '-s', '-S', '/synthetic/launcher.py']
        outer = self
        class ClockChild(REAL_CHILD):
            def __init__(child, process, role, **kwargs):
                super().__init__(process, role, clock=lambda: outer.now)
        def cleanup(*args, **kwargs):
            return REAL_CLEANUP(*args, **kwargs, clock=lambda: outer.now, sleep=outer.sleep)
        targets = ((p.base, 'verify_tool', lambda pin, *a, **k: Path(pin['path'])),
            (p.base, 'sample_tree', self.sample), (p, 'owned_token', self.token),
            (p, 'observe_group', self.group), (p, 'read_watcher_receipt', self.receipt),
            (p, '_NATIVE_ATTEMPTED', False), (p.subprocess, 'Popen', self.launch),
            (p.os, 'getpgid', lambda pid: pid), (p.os, 'waitpid', self.waitpid),
            (p.os, 'killpg', self.killpg), (p.os, 'kill', self.kill),
            (p.os, 'write', self.write), (p.time, 'monotonic', lambda: self.now),
            (p.time, 'sleep', self.sleep), (reap, 'OwnedChild', ClockChild),
            (reap, 'cleanup_owned', cleanup))
        self.patches = []
        for obj, name, replacement in targets:
            item = patch.object(obj, name, replacement)
            item.start(); self.patches.append(item)
        self.addCleanup(lambda: [item.stop() for item in reversed(self.patches)])

    def token(self, pid):
        return dict(pid=pid, uid=os.getuid(), ruid=os.getuid(), start_sec=100, start_usec=0)

    def launch(self, argv, **kwargs):
        index = len(self.children)
        if self.launch_failure == index:
            raise OSError('synthetic launch refusal')
        class Process:
            pid = 200001 + index
            returncode = None
            raw = None
            taken = False
            def poll(self):
                raise AssertionError('Popen.poll must never fabricate a status')
            def wait(self, *args, **kwargs):
                raise AssertionError('Popen.wait must never fabricate a status')
            def kill(self):
                raise AssertionError('use owned raw cleanup')
        child = Process()
        self.children.append(child)
        self.events.append(('launch', index, argv, kwargs))
        return child

    def waitpid(self, pid, flags):
        self.assertEqual(flags, os.WNOHANG)
        child = next(c for c in self.children if c.pid == pid)
        if self.wait_echild and pid == 200001:
            raise ChildProcessError(errno.ECHILD, 'synthetic other reaper')
        if child.taken:
            raise ChildProcessError(errno.ECHILD, 'already reaped')
        if pid == 200001 and self.exit_after is not None and self.now >= 1000.+self.exit_after:
            child.raw = self.exit_rc << 8
        if child.raw is None:
            return 0, 0
        child.taken = True
        self.events.append(('raw_reaped', pid, child.raw))
        return pid, child.raw

    def killpg(self, pid, sig):
        self.events.append(('killpg', pid, sig))
        if self.killpg_eperm and pid == 200001:
            raise PermissionError(errno.EPERM, 'synthetic group denied')
        self.kill(pid, sig)

    def kill(self, pid, sig):
        self.events.append(('kill', pid, sig))
        child = next(c for c in self.children if c.pid == pid)
        if child.taken:
            raise ProcessLookupError(errno.ESRCH, 'already reaped')
        child.raw = int(sig)

    def write(self, fd, data):
        self.events.append(('pipe_command', data))
        if data in (b'C', b'K') and len(self.children) > 1:
            self.last_command = data
            if data == b'K' and not self.children[0].taken and self.children[0].raw is None:
                self.children[0].raw = int(signal.SIGKILL)
            self.children[1].raw = 0
        return len(data)

    def sleep(self, seconds):
        self.now += seconds

    def group(self, ps_pin, pid, deadline):
        if self.group_failure:
            raise self.group_failure
        child = next(c for c in self.children if c.pid == pid)
        return dict(state='UNKNOWN' if self.group_unknown else 'ABSENT' if child.taken else 'PRESENT',
                    pgid=pid, rows=[], observed_monotonic=self.now, exit_code_inferred=False)

    def receipt(self, fd, watcher_pid, target_pid, *, target_token=None):
        reason = self.receipt_reason or ('STOP' if self.last_command == b'K' else 'CANCEL')
        events = ([dict(operation='identity', result='MATCH'),
                   dict(operation='kill', result='SIGNAL_SYSCALL_SUCCEEDED')]
                  if reason != 'CANCEL' and self.receipt_signals else [])
        return dict(schema='SPOT_HOST_WATCHER_V2', status=self.receipt_status,
                    watcher_pid=watcher_pid, target_pid=target_pid,
                    target_token=self.token(target_pid), reason=reason, events=events,
                    signal_sent=bool(events), exit_status_observed=False, target_exit_time_known=False,
                    started_monotonic=1000., finished_monotonic=self.now)

    def checkpoint(self):
        if self.children and self.check_failure:
            raise self.check_failure

    def sample(self, *args):
        if self.sample_failure:
            raise self.sample_failure
        rows = [dict(pid=os.getpid(), ppid=1, rss_bytes=30*2**20, cpu_seconds=1),
                dict(pid=200001, ppid=os.getpid(), rss_bytes=60*2**20, cpu_seconds=self.cpu),
                dict(pid=200002, ppid=os.getpid(), rss_bytes=10*2**20, cpu_seconds=.1)]
        if self.extra:
            rows.append(dict(pid=200003, ppid=200001, rss_bytes=1024, cpu_seconds=.1))
        return dict(root_pid=os.getpid(), rss_bytes=self.rss, processes=rows, process_count=len(rows))

    def monitor(self, role='readonly_check', wall=2):
        return p.monitor_bounded(self.argv, self.root, None, self.root/'run.log', 999., wall,
            self.checkpoint, _env(), python_pin=self.python, ps_pin=self.ps, role=role)

    def test_01_raw_exit_zero_and_cancel_receipt(self):
        result = self.monitor()
        self.assertEqual(result['status'], 'PASS_EXIT_ZERO')
        self.assertEqual(result['returncode'], 0)
        self.assertTrue(result['exit_status_observed'])
        self.assertEqual(result['raw_status'], 0)
        self.assertTrue(result['cleanup_complete'])
        self.assertTrue(result['group_absent'])
        self.assertIn(('pipe_command', b'C'), self.events)

    def test_02_raw_nonzero_kept_separate_from_cleanup(self):
        self.exit_rc = 7
        result = self.monitor()
        self.assertEqual(result['returncode'], 7)
        self.assertEqual(result['raw_status'], 7 << 8)
        self.assertEqual(result['reason'], 'NONZERO_EXIT')
        self.assertTrue(result['cleanup_complete'])
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_03_wall_cap_reaps_signal_status(self):
        self.exit_after = None
        result = self.monitor(wall=.35)
        self.assertEqual(result['reason'], 'WALL_CAP')
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertTrue(result['cleanup_complete'])
        self.assertLessEqual(result['elapsed_seconds'], 2.35+1e-9)

    def test_04_group_eperm_does_not_skip_raw_reap(self):
        self.exit_after = None; self.killpg_eperm = True
        result = self.monitor(wall=.35)
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertTrue(result['cleanup_complete'])
        self.assertTrue(result['cleanup_errors'])
        self.assertIn(('kill', 200001, signal.SIGKILL), self.events)
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_05_echild_is_unknown_not_exit_zero(self):
        self.wait_echild = True
        result = self.monitor()
        self.assertIsNone(result['returncode'])
        self.assertFalse(result['exit_status_observed'])
        self.assertFalse(result['cleanup_complete'])
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')
        self.assertFalse(any(e[0] in ('kill', 'killpg') and e[1] == 200001 for e in self.events))

    def test_06_ps_denial_still_cleans_both_children(self):
        self.sample_failure = PermissionError(errno.EPERM, 'ps denied')
        result = self.monitor()
        self.assertIn('ps denied', result['reason'])
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertTrue(result['cleanup_complete'])

    def test_07_final_group_observation_denial_preserves_raw_status(self):
        self.group_failure = PermissionError(errno.EPERM, 'final table denied')
        result = self.monitor()
        self.assertEqual(result['returncode'], 0)
        self.assertTrue(result['exit_status_observed'])
        self.assertFalse(result['cleanup_complete'])
        self.assertFalse(result['group_absent'])
        self.assertTrue(result['cleanup_errors'])

    def test_08_final_group_unknown_does_not_become_absence(self):
        self.group_unknown = True
        result = self.monitor()
        self.assertFalse(result['group_absent'])
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_09_native_one_shot_mock_only(self):
        result = self.monitor('native_once', 20)
        self.assertTrue(result['native_launcher_attempted'])
        with self.assertRaises(p.base.Refusal):
            self.monitor('native_once', 20)
        self.assertEqual(len(self.children), 2)

    def test_10_failed_native_launch_consumes_mock_attempt(self):
        self.launch_failure = 0
        result = self.monitor('native_once', 20)
        self.assertTrue(result['native_launcher_attempted'])
        self.assertIn('launch refusal', result['reason'])
        (self.root/'run.log').unlink()
        with self.assertRaises(p.base.Refusal):
            self.monitor('native_once', 20)
        self.assertEqual(len(self.children), 0)

    def test_11_watcher_launch_failure_reaps_workload(self):
        self.launch_failure = 1
        result = self.monitor()
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertTrue(result['exit_status_observed'])
        self.assertEqual(len(self.children), 1)

    def test_12_whole_tree_rss_cap(self):
        self.rss = RSS_CAP
        result = self.monitor()
        self.assertIn('RSS cap', result['reason'])
        self.assertTrue(result['cleanup_complete'])
        self.assertEqual(result['sampled_host_tree_peak_bytes'], RSS_CAP)

    def test_13_native_cpu_cap_mock_only(self):
        self.cpu = 20
        result = self.monitor('native_once', 20)
        self.assertEqual(result['reason'], 'CPU_CAP')
        self.assertEqual(result['returncode'], -signal.SIGKILL)

    def test_14_unexpected_descendant_refused(self):
        self.extra = True
        result = self.monitor()
        self.assertIn('descendants', result['reason'])
        self.assertTrue(result['cleanup_complete'])

    def test_15_resource_checkpoint_failure_still_reaps(self):
        self.check_failure = RuntimeError('disk grew')
        result = self.monitor()
        self.assertIn('disk grew', result['reason'])
        self.assertTrue(result['cleanup_complete'])

    def test_16_readonly_role_never_consumes_native(self):
        result = self.monitor()
        self.assertFalse(result['native_launcher_attempted'])
        self.assertFalse(p._NATIVE_ATTEMPTED)
        self.assertTrue(result['claim_not_handled'])

    def test_17_invalid_native_cap_refused_prelaunch(self):
        for cap in (True, 0, 21, .35):
            with self.subTest(cap=cap), self.assertRaises(p.base.Refusal):
                self.monitor('native_once', cap)
        self.assertFalse(self.children)

    def test_18_environment_injection_refused_prelaunch(self):
        for key, value in (('OMP_NUM_THREADS', '2'), ('PYTHONPATH', '/tmp'), ('DYLD_INSERT_LIBRARIES', 'x')):
            env = _env(); env[key] = value
            with self.subTest(key=key), self.assertRaises(p.base.Refusal):
                p.monitor_bounded(self.argv, self.root, None, self.root/'run.log', 999., 2,
                    self.checkpoint, env, python_pin=self.python, ps_pin=self.ps, role='readonly_check')
        self.assertFalse(self.children)

    def test_19_existing_log_never_overwritten(self):
        (self.root/'run.log').write_bytes(b'KEEP')
        with self.assertRaises(p.base.Refusal):
            self.monitor()
        self.assertEqual((self.root/'run.log').read_bytes(), b'KEEP')
        self.assertFalse(self.children)

    def test_20_missing_watcher_receipt_blocks_pass(self):
        self.receipt_status = 'NOT_OBSERVED'
        result = self.monitor()
        self.assertTrue(result['exit_status_observed'])
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_21_final_log_limit_applies_after_zero_exit(self):
        self.exit_after = 0
        original = self.launch
        def launch(argv, **kwargs):
            child = original(argv, **kwargs)
            if len(self.children) == 1:
                kwargs['stdout'].truncate(p.LOG_CAP)
            return child
        with patch.object(p.subprocess, 'Popen', side_effect=launch):
            result = self.monitor()
        self.assertEqual(result['returncode'], 0)
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')
        self.assertTrue(any(e.get('stage') == 'final_log' for e in result['cleanup_errors']))

    def test_22_tool_change_after_exit_blocks_pass(self):
        def verify(pin, *args, **kwargs):
            if self.children and all(c.taken for c in self.children):
                raise p.base.Refusal('tool replaced during run')
            return Path(pin['path'])
        with patch.object(p.base, 'verify_tool', side_effect=verify):
            result = self.monitor()
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_23_fd_observation_uses_only_live_owned_children(self):
        seen = []
        def check():
            pass
        check.observe_processes = seen.append
        result = p.monitor_bounded(self.argv, self.root, None, self.root/'run.log', 999., 2,
            check, _env(), python_pin=self.python, ps_pin=self.ps, role='readonly_check')
        self.assertEqual(result['returncode'], 0)
        self.assertTrue(seen)
        self.assertTrue(all(x['owned_live_pids'] == sorted([os.getpid(), 200001, 200002]) for x in seen))

    def test_24_fd_observer_failure_still_reaps(self):
        def check():
            pass
        def observe(value):
            raise RuntimeError('open unlinked budget')
        check.observe_processes = observe
        result = p.monitor_bounded(self.argv, self.root, None, self.root/'run.log', 999., 2,
            check, _env(), python_pin=self.python, ps_pin=self.ps, role='readonly_check')
        self.assertIn('open unlinked', result['reason'])
        self.assertTrue(result['cleanup_complete'])

    def test_25_initial_group_probe_failure_still_constructs_watcher(self):
        self.exit_after = None
        calls = []
        def getpgid(pid):
            calls.append(pid)
            if len(calls) == 1:
                raise PermissionError(errno.EPERM, 'initial group unavailable')
            return pid
        with patch.object(p.os, 'getpgid', side_effect=getpgid):
            result = self.monitor()
        self.assertEqual(len(self.children), 2)
        self.assertEqual(result['watcher_pid'], 200002)
        self.assertIn(('pipe_command', b'K'), self.events)
        self.assertTrue(result['exit_status_observed'])
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_26_parent_inherited_pipe_ends_closed_before_watcher_wrapper(self):
        current_class = reap.OwnedChild
        outer = self
        class InspectChild(current_class):
            def __init__(child, process, role, **kwargs):
                if role == 'watcher':
                    inherited = outer.events[1][3]['pass_fds']
                    for fd in inherited:
                        with outer.assertRaises(OSError):
                            os.fstat(fd)
                super().__init__(process, role, **kwargs)
        with patch.object(reap, 'OwnedChild', InspectChild):
            result = self.monitor()
        self.assertTrue(result['watcher_protocol_complete'])

    def test_27_receipt_without_protective_action_is_not_permission_pass(self):
        self.receipt_reason = 'STOP'; self.receipt_signals = False
        result = self.monitor('permission_probe', 5)
        self.assertTrue(result['watcher_protocol_complete'])
        self.assertFalse(result['watcher_protection_confirmed'])
        self.assertNotEqual(result['status'], 'PASS_SAME_HOST_PERMISSION_PREFLIGHT')

    def test_28_early_raw_exit_zero_needs_no_watcher_or_signal(self):
        self.exit_after = 0
        with patch.object(p, 'owned_token', side_effect=p.base.Refusal('zombie identity unavailable')):
            result = self.monitor()
        self.assertEqual(len(self.children), 1)
        self.assertEqual(result['returncode'], 0)
        self.assertEqual(result['raw_status'], 0)
        self.assertTrue(result['exit_status_observed'])
        self.assertEqual(result['status'], 'PASS_EXIT_ZERO')
        self.assertEqual(result['watcher_receipt']['status'], 'NOT_REQUIRED_ALREADY_REAPED')
        self.assertTrue(result['watcher_not_required_already_reaped'])
        self.assertFalse(any(e[0] in ('kill', 'killpg') for e in self.events))

    def test_29_early_raw_nonzero_is_not_success(self):
        self.exit_after = 0; self.exit_rc = 7
        with patch.object(p, 'owned_token', side_effect=p.base.Refusal('zombie identity unavailable')):
            result = self.monitor()
        self.assertEqual(result['returncode'], 7)
        self.assertEqual(result['reason'], 'NONZERO_EXIT')
        self.assertTrue(result['exit_status_observed'])
        self.assertEqual(result['watcher_receipt']['status'], 'NOT_REQUIRED_ALREADY_REAPED')
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_30_identity_unavailable_while_running_still_refuses_and_reaps(self):
        self.exit_after = None
        with patch.object(p, 'owned_token', side_effect=p.base.Refusal('live identity unavailable')):
            result = self.monitor()
        self.assertEqual(len(self.children), 1)
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertIn('live identity unavailable', result['reason'])
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')
        self.assertFalse(result.get('watcher_not_required_already_reaped', False))

    def test_31_identity_unavailable_and_echild_never_invents_exit(self):
        self.wait_echild = True
        with patch.object(p, 'owned_token', side_effect=p.base.Refusal('identity unavailable')):
            result = self.monitor()
        self.assertIsNone(result['returncode'])
        self.assertFalse(result['exit_status_observed'])
        self.assertFalse(result.get('watcher_not_required_already_reaped', False))
        self.assertNotEqual(result['status'], 'PASS_EXIT_ZERO')

    def test_32_early_exit_cannot_prove_permission_probe(self):
        self.exit_after = 0
        with patch.object(p, 'owned_token', side_effect=p.base.Refusal('zombie identity unavailable')):
            result = self.monitor('permission_probe', 5)
        self.assertEqual(result['returncode'], 0)
        self.assertTrue(result['watcher_not_required_already_reaped'])
        self.assertNotEqual(result['status'], 'PASS_SAME_HOST_PERMISSION_PREFLIGHT')


class WatcherTests(unittest.TestCase):
    def token(self):
        return dict(pid=200001, uid=os.getuid(), ruid=os.getuid(), start_sec=100, start_usec=0)

    def watch(self, command, *, deadline=1001., group_error=None, change_fallback=False,
              lookup_error=None, lookup_result=200001, identity_sequence=None):
        token = self.token()
        identities = (identity_sequence if identity_sequence is not None else
                      [token, dict(token, start_usec=1)] if change_fallback else [token, token])
        with patch.object(p.time, 'monotonic', return_value=1000.), \
             patch.object(p.select, 'select', return_value=([9], [], [])) as selected, \
             patch.object(p.os, 'read', return_value=command), \
             patch.object(p.os, 'close'), patch.object(p.os, 'write') as write, \
             patch.object(p.os, 'getpgid', return_value=lookup_result, side_effect=lookup_error), \
             patch.object(p, 'owned_token', side_effect=identities) as identity, \
             patch.object(p.os, 'killpg', side_effect=group_error) as group, \
             patch.object(p.os, 'kill') as direct:
            result = p.watch_parent(9, 10, 200001, deadline, token)
        encoded = write.call_args.args[1]
        self.assertLessEqual(len(encoded), 4096)
        self.assertEqual(json.loads(encoded), result)
        self.assertFalse(result['exit_status_observed'])
        self.assertFalse(result['target_exit_time_known'])
        return result, group, direct, identity, selected

    def test_01_cancel_is_not_a_kill_or_exit_proof(self):
        result, group, direct, identity, _ = self.watch(b'C')
        self.assertEqual(result['reason'], 'CANCEL')
        self.assertFalse(result['signal_sent'])
        group.assert_not_called(); direct.assert_not_called(); identity.assert_not_called()

    def test_02_parent_eof_uses_owned_identity_before_signal(self):
        result, group, direct, identity, _ = self.watch(b'')
        self.assertEqual(result['reason'], 'PARENT_EOF')
        group.assert_called_once_with(200001, signal.SIGKILL)
        identity.assert_called_once_with(200001); direct.assert_not_called()
        self.assertTrue(result['signal_sent'])

    def test_03_deadline_does_not_wait_for_parent(self):
        result, group, _, _, selected = self.watch(b'C', deadline=999.)
        self.assertEqual(result['reason'], 'DEADLINE')
        selected.assert_not_called(); group.assert_called_once()

    def test_04_explicit_stop_signals_only_owned_group(self):
        result, group, _, _, _ = self.watch(b'K')
        self.assertEqual(result['reason'], 'STOP')
        group.assert_called_once_with(200001, signal.SIGKILL)

    def test_05_eperm_signal_gets_independent_pid_fallback(self):
        result, group, direct, identity, _ = self.watch(b'K', group_error=PermissionError(errno.EPERM, 'denied'))
        group.assert_called_once(); direct.assert_called_once_with(200001, signal.SIGKILL)
        self.assertEqual(identity.call_count, 2)
        self.assertTrue(any(x.get('errno') == errno.EPERM for x in result['events']))

    def test_06_changed_birth_identity_prevents_pid_fallback(self):
        result, _, direct, _, _ = self.watch(b'K', group_error=PermissionError(errno.EPERM, 'denied'),
                                             change_fallback=True)
        direct.assert_not_called(); self.assertFalse(result['signal_sent'])
        self.assertTrue(any('identity changed' in x.get('message', '') for x in result['events']))

    def test_07_group_esrch_still_rechecks_pid_and_never_proves_exit(self):
        result, _, direct, identity, _ = self.watch(b'K', group_error=ProcessLookupError(errno.ESRCH, 'gone'))
        self.assertTrue(result['signal_sent']); direct.assert_called_once_with(200001, signal.SIGKILL)
        self.assertEqual(identity.call_count, 2)
        self.assertTrue(any(x.get('result') == 'ESRCH' for x in result['events']))

    def test_08_getpgid_eperm_does_not_skip_owned_pid_fallback(self):
        result, group, direct, identity, _ = self.watch(b'K', lookup_error=PermissionError(errno.EPERM, 'denied'))
        group.assert_not_called(); direct.assert_called_once_with(200001, signal.SIGKILL)
        self.assertEqual(identity.call_count, 2)
        self.assertTrue(any(x['operation'] == 'getpgid' and x.get('errno') == errno.EPERM
                            for x in result['events']))

    def test_09_foreign_group_avoids_group_signal_but_rechecks_same_pid(self):
        result, group, direct, identity, _ = self.watch(b'K', lookup_result=999)
        group.assert_not_called(); direct.assert_called_once_with(200001, signal.SIGKILL)
        self.assertEqual(identity.call_count, 2)
        self.assertTrue(any(x.get('result') == 'FOREIGN_GROUP' for x in result['events']))

    def test_10_unknown_initial_birth_forbids_all_signals(self):
        result, group, direct, _, _ = self.watch(b'K', identity_sequence=[PermissionError(errno.EPERM, 'identity denied')])
        group.assert_not_called(); direct.assert_not_called()
        self.assertFalse(result['signal_sent'])

    def test_11_missing_pid_at_fallback_is_not_signalled(self):
        result, group, direct, _, _ = self.watch(b'K', group_error=ProcessLookupError(errno.ESRCH, 'group gone'),
            identity_sequence=[self.token(), ProcessLookupError(errno.ESRCH, 'pid gone')])
        group.assert_called_once(); direct.assert_not_called()
        self.assertFalse(result['signal_sent'])
        self.assertTrue(any(x['operation'] == 'fallback_identity' and x.get('result') == 'ESRCH'
                            for x in result['events']))


class ReceiptTests(unittest.TestCase):
    def report(self):
        return dict(schema='SPOT_HOST_WATCHER_V2', status='REPORTED', watcher_pid=200002,
            target_pid=200001, target_token=dict(pid=200001, uid=os.getuid(), ruid=os.getuid(),
                start_sec=100, start_usec=0), reason='CANCEL', events=[], signal_sent=False,
            exit_status_observed=False, target_exit_time_known=False,
            started_monotonic=1000., finished_monotonic=1000.1)

    def read(self, raw, close=True, *, target_token=None):
        r, w = os.pipe()
        try:
            if raw:
                os.write(w, raw)
            if close:
                os.close(w); w = None
            return p.read_watcher_receipt(r, 200002, 200001, target_token=target_token)
        finally:
            os.close(r)
            if w is not None:
                os.close(w)

    def test_01_complete_independent_receipt(self):
        report = self.report()
        self.assertEqual(self.read(json.dumps(report).encode()+b'\n'), report)

    def test_02_empty_and_unclosed_pipe_not_complete(self):
        self.assertEqual(self.read(b'')['status'], 'NOT_OBSERVED')
        self.assertEqual(self.read(b'{', close=False)['status'], 'INCOMPLETE_OR_UNAVAILABLE')

    def test_03_duplicate_fields_refused(self):
        raw = json.dumps(self.report()).replace('"reason": "CANCEL"', '"reason":"CANCEL","reason":"STOP"')
        with self.assertRaises(p.base.Refusal):
            self.read(raw.encode())

    def test_04_nonfinite_refused(self):
        raw = json.dumps(self.report()).replace('1000.1', 'NaN')
        with self.assertRaises(p.base.Refusal):
            self.read(raw.encode())

    def test_05_receipt_cap_refused(self):
        with self.assertRaises(p.base.Refusal):
            self.read(b'x' * (p.WATCHER_CAP+1))

    def test_06_wrong_pid_or_inferred_exit_refused(self):
        for key, value in (('watcher_pid', 999), ('target_pid', 999), ('exit_status_observed', True)):
            report = self.report(); report[key] = value
            with self.subTest(key=key), self.assertRaises(p.base.Refusal):
                self.read(json.dumps(report).encode())

    def test_07_unknown_reason_or_status_refused(self):
        for key, value in (('reason', 'NORMAL_NATIVE_EXIT'), ('status', 'PASS')):
            report = self.report(); report[key] = value
            with self.subTest(key=key), self.assertRaises(p.base.Refusal):
                self.read(json.dumps(report).encode())

    def test_08_bound_birth_identity_must_match(self):
        report = self.report()
        self.assertEqual(self.read(json.dumps(report).encode(), target_token=report['target_token']), report)
        with self.assertRaises(p.base.Refusal):
            self.read(json.dumps(report).encode(), target_token=dict(report['target_token'], start_usec=1))


class GroupObservationTests(unittest.TestCase):
    def observe(self, stdout='', returncode=0, stderr=''):
        with patch.object(p.time, 'monotonic', return_value=1000.), \
             patch.object(p.base, 'verify_tool'), \
             patch.object(p.subprocess, 'run', return_value=types.SimpleNamespace(
                 stdout=stdout, returncode=returncode, stderr=stderr)):
            return p.observe_group({'path': '/bin/ps'}, 200001, 1001.)

    def test_01_matches_pgid_even_when_leader_pid_absent(self):
        value = self.observe('42 1 200001 501\n43 1 43 501\n')
        self.assertEqual(value['state'], 'PRESENT')
        self.assertEqual(value['rows'][0]['pid'], 42)
        self.assertFalse(value['exit_code_inferred'])

    def test_02_empty_full_table_means_current_absence_only(self):
        self.assertEqual(self.observe()['state'], 'ABSENT')

    def test_03_failed_table_not_treated_as_absent(self):
        with self.assertRaises(p.base.Refusal):
            self.observe(returncode=1, stderr='denied')

    def test_04_malformed_or_duplicate_table_refused(self):
        for raw in ('42 1 200001\n', '42 1 200001 501\n42 1 200001 501\n', '42 1 -1 501\n'):
            with self.subTest(raw=raw), self.assertRaises(p.base.Refusal):
                self.observe(raw)

    def test_05_expired_deadline_does_not_spawn_ps(self):
        with patch.object(p.time, 'monotonic', return_value=1001.), \
             patch.object(p.subprocess, 'run') as run:
            value = p.observe_group({'path': '/bin/ps'}, 200001, 1000.)
        self.assertEqual(value['state'], 'UNKNOWN'); run.assert_not_called()


class LiveHarnessContractTests(unittest.TestCase):
    def test_01_only_fixed_python_scripts_are_available(self):
        self.assertEqual(set(DUMMY_SCRIPTS), {'exit_zero', 'exit_seven', 'wall_cutoff', 'owned_zombie'})
        for name in DUMMY_SCRIPTS:
            argv = _dummy_argv(name)
            self.assertEqual(argv[:5], [PYTHON, '-B', '-s', '-S', '-c'])
            self.assertTrue(argv[5].startswith(DUMMY_PREFIX))
            self.assertNotIn('Dragon', argv[5])
            self.assertNotIn('execution_fd', argv[5])
        with self.assertRaises(AssertionError):
            _dummy_argv('native_once')

    def test_02_report_is_compact_exclusive_gzip(self):
        with tempfile.TemporaryDirectory(prefix='spot-live-report-mock-') as temp:
            path = Path(temp).resolve()/'mock.json.gz'
            value = dict(status='MANUFACTURED', native_started=False)
            pin = _write_report(path, value)
            self.assertEqual(json.loads(gzip.decompress(path.read_bytes())), value)
            self.assertEqual(pin, stable_current_pin(path))
            with self.assertRaises(FileExistsError):
                _write_report(path, dict(status='MUST_NOT_REPLACE'))
            self.assertEqual(json.loads(gzip.decompress(path.read_bytes())), value)

    def test_03_raw_case_requires_real_status_not_only_absence(self):
        good = dict(returncode=0, exit_status_observed=True, pid=2,
                    cleanup=dict(native=dict(pid=2, raw_status=0), cleanup_complete=True),
                    watcher_receipt=dict(status='REPORTED'), watcher_returncode=0,
                    sampled_host_tree_peak_bytes=1024, native_launcher_attempted=False)
        _raw_case_check(good, 0)
        for key, bad in (('exit_status_observed', False), ('returncode', None),
                         ('native_launcher_attempted', True), ('sampled_host_tree_peak_bytes', RSS_CAP)):
            with self.subTest(key=key), self.assertRaises(AssertionError):
                _raw_case_check(dict(good, **{key: bad}), 0)

    def test_04_live_contract_lists_exact_six_sources(self):
        self.assertEqual(len(NEW_SOURCES), 6)
        self.assertEqual(len(set(NEW_SOURCES)), 6)
        self.assertNotIn('a1b2a3_equation_execution.py', NEW_SOURCES)
        self.assertIn(Path(__file__).name, NEW_SOURCES)
        self.assertTrue(all(value == '1' for key, value in _env().items() if key in THREAD_KEYS))


if __name__ == '__main__':
    if '--live-report' in sys.argv:
        parser = argparse.ArgumentParser(allow_abbrev=False)
        parser.add_argument('--live-report', type=Path, required=True)
        raise SystemExit(run_live(parser.parse_args().live_report))
    sys.addaudithook(reject_process)
    unittest.main()

