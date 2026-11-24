"""Scoped, bounded compiler and manufactured group-kernel test ownership.

This is not a Dragon launcher or a production build entry point. The owner must
use ``process_guard`` around the complete test suite and supply independently
recorded source pins to ``register_source`` before calling ``run``.
"""
from __future__ import annotations

from contextlib import contextmanager
import gzip
import hashlib
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import subprocess
import sys
import threading
import time

import a1b2a3_prefix_control_validation as previous

OUT = previous.ROOT/'validation/artifacts/a1b2a3-prefix-test-20261029'
RUNTIME = previous.RUNTIME
RUNTIME_SOURCES = frozenset(RUNTIME/name for name in (
    'equation_kernel.f90', 'equation_diagnostic.f90',
    'prefix_forward_kernel.f90', 'prefix_forward_diagnostic.f90', 'prefix_forward_step.f90'))
FLAGS = frozenset(('-O0', '-O1', '-O2', '-g0', '-ffp-contract=off',
    '-fno-fast-math', '-fcheck=all', '-fcheck=bounds', '-ffree-line-length-none',
    '-ffixed-line-length-none', '-std=f2008', '-std=legacy', '-fbacktrace'))
THREADS = previous.THREADS
need, clean_path = previous.need, previous.clean_path
PS_ARGV = ['/bin/ps', '-axo', 'pid=,ppid=,pgid=,rss=']
SOURCE_SUFFIXES = ('.f', '.f90', '.F90')


def strict_pin(path, *, tool=False, full=False):
    path = clean_path(Path(path).absolute())
    before = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                          s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stat.S_ISREG(before.st_mode) and (tool or before.st_nlink == 1),
         'ordinary single-link source/product required')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        need(identity(os.fstat(stream.fileno())) == identity(before), 'pin open race')
        for block in iter(lambda: stream.read(131072), b''):
            digest.update(block)
        need(identity(os.fstat(stream.fileno())) == identity(before), 'pin read race')
    need(identity(path.stat()) == identity(before), 'pin path race')
    result = dict(path=str(path), size_bytes=before.st_size, sha256=digest.hexdigest())
    if full:
        result['identity'] = list(identity(before))
    return result


def strict_bytes(path):
    path = clean_path(path)
    need(path.is_dir(), 'owned directory required')
    total = 0
    for child in path.rglob('*'):
        info = child.lstat()
        need(not stat.S_ISLNK(info.st_mode), 'linked owned object refused')
        if stat.S_ISDIR(info.st_mode):
            continue
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
             'ordinary single-link owned file required')
        total += info.st_size
    return total


class ScopedRunner(previous.Runner):
    def __init__(self, work, output, *, started=None, parent_output=OUT, before_evidence_write=None):
        need(started is None or (type(started) in (int, float) and math.isfinite(started)
             and 0 <= time.monotonic()-started < 300), 'unchanged finite original owner clock required')
        self.parent_output = clean_path(Path(parent_output))
        work, output = clean_path(Path(work)), clean_path(Path(output))
        need(work != output and work.is_relative_to(self.parent_output) and
             output.is_relative_to(self.parent_output) and
             not work.is_relative_to(output) and not output.is_relative_to(work),
             'separate manufactured work/evidence under the existing output envelope required')
        super().__init__(work, output, started=started)
        self.sources = {}; self.products = {}; self.modules = {}
        self.ps_pin = strict_pin(Path('/bin/ps'), tool=True)
        self.compiler_pin = strict_pin(self.compiler, tool=True)
        self.guard_active = False; self.guard_installed = False; self.permit = None
        self.audit_events = []; self.sampled_rows = []; self.sampled_peak = 0
        self.current_owned_pids = []; self.current_open_unlinked = 0
        self.peak_open_unlinked = 0; self.fd_samples = 0; self.fd_departed = 0
        self.last_fd_observation = None
        need(before_evidence_write is None or callable(before_evidence_write),
             'explicit callable evidence write gate required')
        self.before_evidence_write = before_evidence_write
        self.environment = dict(python_executable=sys.executable, python_version=sys.version,
            uid=os.getuid(), euid=os.geteuid(), uname=list(os.uname()),
            threads={key: os.environ.get(key) for key in THREADS},
            scope='manufactured-native-only', execution_admitted=False,
            transport_authorized=False, current_transport_host_binding_verified=False)

    @property
    def open_unlinked_bytes(self):
        return self.current_open_unlinked

    @property
    def peak_open_unlinked_bytes(self):
        return self.peak_open_unlinked

    def check(self, *_):
        super().check()
        need(threading.active_count() == 1, 'single-thread owner required')
        self.peak_work_bytes = max(self.peak_work_bytes, strict_bytes(self.work)+self.current_open_unlinked)
        self.peak_evidence_bytes = max(self.peak_evidence_bytes, strict_bytes(self.output))
        need(self.peak_work_bytes < 8*2**20, '8MiB complete manufactured work cap')
        need(self.peak_evidence_bytes < 2*2**20, '2MiB complete evidence cap')
        need(strict_bytes(self.parent_output)+self.current_open_unlinked < 128*2**20,
             '128MiB complete existing output including open-unlinked cap')

    def register_source(self, path, expected_pin):
        path = clean_path(Path(path).absolute())
        need(path.suffix in SOURCE_SUFFIXES and
             (path in RUNTIME_SOURCES or path.is_relative_to(self.work)),
             'registered source outside exact runtime/owned fixture scope')
        need(type(expected_pin) is dict and set(expected_pin) in (
            {'path', 'size_bytes', 'sha256'}, {'path', 'size_bytes', 'sha256', 'identity'}),
            'exact compact or full source pin required')
        observed = strict_pin(path, full='identity' in expected_pin)
        need(observed == expected_pin, 'explicit source pin mismatch')
        need(path not in self.sources or self.sources[path] == observed,
             'registered source cannot be replaced')
        raw = path.read_text()
        need(not re.search(r'(?im)^\s*(?:#\s*include\b|include\s*[\'\"]|.*\bcall\s+(?:system|execute_command_line)\s*\()', raw),
             'unregistered include or process-launching fixture source refused')
        need(strict_pin(path, full='identity' in observed) == observed, 'source changed during registration')
        self.sources[path] = observed
        return observed

    def audit_event(self, event, args):
        if not self.guard_active:
            return
        if event == 'subprocess.Popen':
            expected = self.permit
            need(expected is not None, 'process launch outside bounded registered callback')
            executable, argv, cwd, env = args
            need(executable == expected['argv'][0] and list(argv) == expected['argv'] and
                 cwd == expected['cwd'] and env == expected['env'], 'dynamic process argv/cwd/environment mismatch')
            self.permit = None
            self.audit_events.append(dict(event=event, argv=list(argv), cwd=cwd))
        elif event in ('os.system', 'os.posix_spawn', 'os.posix_spawnp', 'os.fork',
                       'os.forkpty', 'os.exec', 'pty.spawn'):
            raise RuntimeError('unowned process API refused: '+event)

    @contextmanager
    def process_guard(self):
        need(not self.guard_active, 'process guard cannot nest')
        if not self.guard_installed:
            sys.addaudithook(self.audit_event); self.guard_installed = True
        self.guard_active = True
        try:
            yield self
        finally:
            self.permit = None; self.guard_active = False

    @contextmanager
    def permitted(self, argv, cwd, env):
        need(self.guard_active and self.permit is None, 'active exclusive process guard required')
        self.permit = dict(argv=list(argv), cwd=cwd, env=None if env is None else dict(env))
        try:
            yield
        finally:
            self.permit = None

    def table(self, deadline=None):
        remaining = min(self.deadline, deadline or self.deadline)-time.monotonic()
        need(remaining > 0, 'no shared time for process table')
        need(strict_pin(Path('/bin/ps'), tool=True) == self.ps_pin, 'ps identity changed')
        with self.permitted(PS_ARGV, None, None):
            result = subprocess.run(PS_ARGV, text=True, capture_output=True, timeout=min(2, remaining))
        need(result.returncode == 0, 'complete process table unavailable')
        rows = [tuple(map(int, line.split())) for line in result.stdout.splitlines()]
        need(rows and all(len(row) == 4 and row[0] > 0 and min(row[1:]) >= 0 for row in rows)
             and len({row[0] for row in rows}) == len(rows), 'complete unique process table required')
        return rows

    def sample(self):
        rows = self.table(); owner = os.getpid()
        need(any(row[0] == owner for row in rows), 'owner absent from process table')
        pgid = self.active.pid if self.active is not None else (
            self.pending_process.pid if self.pending_process is not None else None)
        owned = {owner} | {pid for pid, _, group, _ in rows if pgid is not None and group == pgid}
        while True:
            newer = owned | {pid for pid, parent, _, _ in rows if parent in owned}
            if newer == owned:
                break
            owned = newer
        selected = [row for row in rows if row[0] in owned]
        self.current_owned_pids = sorted(owned)
        rss = sum(row[3]*1024 for row in selected)
        if rss > self.sampled_peak:
            self.sampled_peak = rss; self.sampled_rows = selected
        self.peak = max(self.peak, rss)
        observed = self.observe_unlinked(self.current_owned_pids)
        need(type(observed.get('bytes')) is int and observed['bytes'] >= 0,
             'explicit complete open-unlinked observation required')
        self.current_open_unlinked = observed['bytes']
        self.peak_open_unlinked = max(self.peak_open_unlinked, self.current_open_unlinked)
        self.last_fd_observation = observed; self.fd_samples += 1
        self.check()

    def fd_checkpoint(self):
        """No sample/check callbacks: descriptor observations cannot recurse."""
        need(0 <= time.monotonic()-self.started < 298, 'original descriptor-observation work clock')
        need(threading.active_count() == 1, 'single-thread descriptor observer required')
        factor = 1 if sys.platform == 'darwin' else 1024
        hwm = factor*(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+
                      resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        self.peak = max(self.peak, hwm)
        need(self.peak < 512*2**20, '512MiB descriptor-observation complete process RSS')

    def observe_unlinked(self, pids):
        """Reuse the immutable libproc observer; departed ps/compiler PIDs need proof."""
        import a1b2a3_prefix_execution_resources as accounting
        files = {}; identities = {}; live = []
        for pid in pids:
            observed = None
            for attempt in range(3):
                self.fd_checkpoint()
                try:
                    observed = accounting.owned_open_unlinked([pid], self.fd_checkpoint)
                    break
                except (RuntimeError, OSError):
                    if self.active is not None and self.active.pid == pid:
                        raw = self.active.poll('descriptor_observation_unavailable')
                        if raw['reaped']:
                            need(type(raw['raw_status']) is int and
                                 raw['returncode'] == os.waitstatus_to_exitcode(raw['raw_status']),
                                 'independent raw reap required before closing descriptor charge')
                            break
                    try:
                        os.kill(pid, 0)
                    except ProcessLookupError:
                        self.fd_departed += 1
                        break
                    if attempt == 2:
                        raise
                    time.sleep(.002)
            if observed is not None:
                live.append(pid); identities.update(observed['process_identities'])
                for row in observed['unlinked']:
                    key = (row['device'], row['inode'])
                    files[key] = max(files.get(key, 0), row['bytes'])
        return dict(bytes=sum(files.values()), pids=live, process_identities=identities,
            unlinked=[dict(device=k[0], inode=k[1], bytes=v) for k, v in sorted(files.items())],
            departed_observations=self.fd_departed, unknown_unlinked_charged_as_source=True,
            observation_is_not_atomic=True, native_process_started=False)

    def parse_command(self, command, cwd):
        need(type(command) is list and command and all(type(x) is str and '\x00' not in x for x in command),
             'literal string argv required')
        cwd = clean_path(Path(cwd))
        need(cwd == self.work or cwd.is_relative_to(self.work), 'cwd outside owned fixture work')
        executable = clean_path(Path(command[0]).resolve(strict=True))
        need(executable.name != 'Dragon', 'Dragon execution forbidden')
        argv = [str(executable), *command[1:]]
        if executable != self.compiler:
            need(executable in self.executables and strict_pin(executable) == self.executables[executable],
                 'only this owner\'s compiled fixture may execute')
            need(all(re.fullmatch(r'[A-Za-z0-9_+.,:=\-]+', value) for value in argv[1:]),
                 'manufactured arguments must be scalar tokens')
            return argv, cwd, None, False, {}
        need(strict_pin(executable, tool=True) == self.compiler_pin, 'compiler identity changed')
        need('-ffp-contract=off' in argv and '-fno-fast-math' in argv,
             'strict floating point flags required')
        used = {}; destination = None; compile_only = False; index = 1
        while index < len(argv):
            token = argv[index]
            if token in FLAGS:
                index += 1; continue
            if token == '-c':
                need(not compile_only, 'duplicate compile-only flag'); compile_only = True
                index += 1; continue
            if token in ('-o', '-I', '-J'):
                need(index+1 < len(argv), 'missing owned path argument')
                p = Path(argv[index+1]); p = clean_path(p if p.is_absolute() else cwd/p)
                need(p.is_relative_to(self.work), 'compiler path outside owned work')
                if token == '-o':
                    need(destination is None and not os.path.lexists(p), 'exclusive compiler destination required')
                    destination = p
                else:
                    need(p.is_dir(), 'existing owned module directory required')
                argv[index+1] = str(p); index += 2; continue
            p = Path(token); p = clean_path(p if p.is_absolute() else cwd/p)
            if p in self.sources:
                need(strict_pin(p, full='identity' in self.sources[p]) == self.sources[p], 'registered source changed')
                used[p] = self.sources[p]
            elif p in self.products and p.suffix == '.o':
                need(strict_pin(p) == self.products[p], 'manufactured object changed')
                used[p] = self.products[p]
            else:
                raise RuntimeError('unregistered compiler input/flag: '+token)
            argv[index] = str(p); index += 1
        need(destination is not None and used, 'explicit destination and registered inputs required')
        need(not compile_only or (destination.suffix == '.o' and sum(p in self.sources for p in used) == 1),
             'compile-only command must produce one owned object from one source')
        need(compile_only or destination.suffix != '.o', 'linked fixture must not masquerade as object')
        for module in self.work.rglob('*.mod'):
            need(module in self.modules and strict_pin(module) == self.modules[module],
                 'unregistered or changed module input')
        return argv, cwd, destination, compile_only, used

    def save_stdout(self, index, actual_bytes):
        packed = gzip.compress(actual_bytes, mtime=0)
        self.check()
        # Existing candidate evidence is immutable. A reuse has no new physical
        # or source bytes, but still proves the exact gzip bytes and identity.
        for scope in sorted(self.parent_output.iterdir()):
            if not scope.name.startswith('PREFIX_FORWARD_NATIVE_') or scope.name.endswith('_WORK'):
                continue
            clean_path(scope)
            if not scope.is_dir():
                continue
            for candidate in sorted(scope.rglob('MANUFACTURED_*.log.gz')):
                self.check()
                before = strict_pin(candidate, full=True)
                need(before['size_bytes'] < 2*2**20, 'bounded prior manufactured stdout required')
                stored = candidate.read_bytes()
                after = strict_pin(candidate, full=True)
                need(before == after and len(stored) == before['size_bytes'] and
                     hashlib.sha256(stored).hexdigest() == before['sha256'],
                     'prior manufactured stdout changed while comparing')
                if stored == packed:
                    self.check()
                    return {key: after[key] for key in ('path', 'size_bytes', 'sha256')}, True
        need(callable(self.before_evidence_write), 'explicit before_evidence_write gate required')
        need(strict_bytes(self.output)+len(packed) < 2*2**20 and
             strict_bytes(self.parent_output)+len(packed)+self.current_open_unlinked < 128*2**20,
             'complete evidence/output gates before publication')
        saved = self.output/f'MANUFACTURED_{index:03}.log.gz'
        self.before_evidence_write(len(packed))
        need(strict_bytes(self.output)+len(packed) < 2*2**20 and
             strict_bytes(self.parent_output)+len(packed)+self.current_open_unlinked < 128*2**20,
             'complete evidence/output gates immediately before publication')
        with saved.open('xb') as stream:
            stream.write(packed); stream.flush(); os.fsync(stream.fileno())
        self.check()
        return strict_pin(saved), False

    def run(self, command, cwd, input_text=None, expected_success=True):
        need(self.guard_active, 'owner must guard the whole manufactured suite')
        need(self.active is None and self.pending_process is None, 'previous child not closed')
        self.check()
        argv, cwd, destination, compile_only, used = self.parse_command(command, cwd)
        need(input_text is None or (type(input_text) is str and len(input_text.encode()) < 2**20),
             'bounded scalar fixture stdin required')
        index = len(self.commands)+1
        output = self.work/f'child-{index}.stdout'; errors = self.work/f'child-{index}.stderr'
        incoming = self.work/f'child-{index}.stdin'
        need(strict_bytes(self.work)+len((input_text or '').encode())+self.current_open_unlinked < 8*2**20,
             'complete work gate before fixture stdin publication')
        with incoming.open('x') as stream:
            stream.write(input_text or '')
        env = dict(os.environ)
        for key in ('CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH',
                    'COMPILER_PATH', 'GCC_EXEC_PREFIX', 'DYLD_INSERT_LIBRARIES', 'LD_PRELOAD'):
            env.pop(key, None)
        env.update({key: '1' for key in THREADS}); env['TMPDIR'] = str(self.work)
        child_sigmask = None
        def limits():
            if child_sigmask is not None:
                signal.pthread_sigmask(signal.SIG_SETMASK, child_sigmask)
            resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            resource.setrlimit(resource.RLIMIT_FSIZE, (8*2**20, 8*2**20))
        started = time.monotonic(); failure = None; child = None; cleanup = None
        role = 'compiler' if destination is not None else 'manufactured-group-kernel'
        row = dict(argv=argv, cwd=str(cwd), kind=role, source_pins={str(p): v for p, v in used.items()},
            returncode=None, raw_status=None, exit_status_observed=False, cleanup=None,
            wall_cap_seconds=20, cpu_cap_seconds=20, launch_attempts=0)
        self.commands.append(row); self.active_row = row; self.active_role = role; self.cleanup_deadline = None
        with incoming.open('rb') as stdin, output.open('xb') as stdout, errors.open('xb') as stderr:
            try:
                with previous.blocked_alarm() as child_sigmask:
                    row['launch_attempts'] = 1
                    with self.permitted(argv, str(cwd), env):
                        process = subprocess.Popen(argv, cwd=str(cwd), env=env, stdin=stdin, stdout=stdout,
                            stderr=stderr, start_new_session=True, preexec_fn=limits)
                    self.pending_process = process; row['pid'] = process.pid
                    try:
                        child = previous.reaping.OwnedChild(process, role)
                    except BaseException as error:
                        failure = error; row['constructor_error'] = previous.error_record(error)
                        child = self.recover_wrapper(process, role, error)
                    self.active = child
                if failure is not None:
                    raise failure
                need(child.ownership_valid, 'new child isolation ownership unavailable')
                while True:
                    observed = child.poll('monitor')
                    if observed['reaped']:
                        break
                    need(observed['state'] == 'RUNNING', 'raw child status unavailable: '+observed['state'])
                    self.sample()
                    if time.monotonic()-started >= 20:
                        raise TimeoutError('20s child wall cap')
                    time.sleep(.02)
            except BaseException as error:
                failure = failure or error; row['failure'] = previous.error_record(failure)
            finally:
                try:
                    cleanup = self.close_active('run_finally')
                except BaseException as error:
                    failure = failure or error; row['closeout_error'] = previous.error_record(error)
                    cleanup = row.get('cleanup')
                if cleanup is None and row.get('pid') is None and self.pending_process is None and self.active is None:
                    cleanup = dict(cleanup_complete=True, exit_status_observed=False, no_child_created=True)
                    row['cleanup'] = cleanup
                row.update(elapsed_seconds=time.monotonic()-started, sampled_and_conservative_tree_peak_bytes=self.peak)
                if row['elapsed_seconds'] > 20:
                    failure = failure or TimeoutError('20s child including cleanup wall cap')
                if row.get('cleanup_helper_failed'):
                    failure = failure or RuntimeError('cleanup helper raised; independent facts retained')
                if failure is not None:
                    row['failure'] = previous.error_record(failure)
        if cleanup is None or not cleanup['cleanup_complete']:
            row['retained_temporary_files'] = list(map(str, (incoming, output, errors)))
            if failure is not None:
                raise failure
            raise RuntimeError('child cleanup not closed; temporary evidence retained')
        self.check()
        raw = output.read_bytes(); out = raw.decode(errors='strict'); err = errors.read_text(errors='replace')
        row.update(stdout_bytes=len(raw), stdout_sha256=hashlib.sha256(raw).hexdigest(), stderr_tail=err[-4000:])
        if raw:
            saved, reused = self.save_stdout(index, raw)
            row['saved_stdout_pin'] = saved; row['reused_identical_stdout'] = reused; self.logs.append(saved)
        for path in (incoming, output, errors):
            path.unlink()
        if failure is not None:
            raise failure
        need(child is not None and child.reaped and child.returncode is not None, 'actual raw exit required')
        for p, expected in used.items():
            need(strict_pin(p, full='identity' in expected) == expected, 'compiler input changed during command')
        if destination is not None and child.returncode == 0:
            produced = strict_pin(destination); self.products[destination] = produced
            if not compile_only:
                self.executables[destination] = produced
            for module in self.work.rglob('*.mod'):
                self.modules[module] = strict_pin(module)
            row['product_pin'] = produced
        self.check()
        if expected_success:
            need(child.returncode == 0, err+'\n'+out[-4000:])
        return subprocess.CompletedProcess(argv, child.returncode, out, err)
