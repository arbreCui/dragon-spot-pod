"""Bounded gate60 preparation checks; only registered manufactured children.

Call run() after collecting the original 226-source resource report in a clean
interpreter.  This module cannot start Dragon or a complete runtime build.
"""
from __future__ import annotations

import importlib
import gzip
import hashlib
import io
import math
import os
from pathlib import Path
import resource
import signal
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import a1b2a3_active_execution as retained
import a1b2a3_prefix_forward_runner as native

need = retained.need
FINAL_RESERVE = 128 * 1024
STDOUT_LIMIT = 8 * 2**20
PURE_MODULES = (
    'test_prefix_forward_gate_native',
    'test_a1b2a3_gate_preparation_resources',
    'test_a1b2a3_gate_native_validation',
    'test_a1b2a3_gate_build_preparation',
    'test_prefix_forward_gate_entry',
    'test_prefix_forward_gate_recipe',
    'test_a1b2a3_gate_readback',
    'test_a1b2a3_gate_resources',
    'test_prefix_forward_active_recipe',
    'test_prefix_forward_active_build',
    'test_a1b2a3_prefix_forward_readback',
    'test_a1b2a3_prefix_forward_criteria',
)


def validate_name(mode, name):
    need(mode in ('pure', 'native'), 'known preparation mode')
    need(type(name) is str and Path(name).name == name and
         name.startswith(mode.upper() + '_') and
         all(c.isalnum() or c == '_' for c in name), 'exclusive flat run name')
    return name


def complete_tests(row):
    need(type(row) is dict and type(row.get('count')) is int and row['count'] > 0,
         'nonempty test evidence')
    need(row.get('declared') == row.get('executed') and
         len(row['declared']) == len(set(row['declared'])) == row['count'],
         'every declared case executed exactly once')
    need(all(type(row.get(k)) is int and row[k] == 0
             for k in ('failures', 'errors', 'skipped')), 'no failed or skipped cases')
    return row


def pure_suite():
    suite = unittest.TestSuite()
    for name in PURE_MODULES:
        module = importlib.import_module(name)
        if name == 'test_prefix_forward_active_build':
            for selected in ('ActiveSourceTests', 'FrozenReadbackTests'):
                suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(getattr(module, selected)))
        else:
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    return suite


class FinalHostTimeout(TimeoutError):
    pass


def final_clock(started):
    if time.monotonic() - started >= 300:
        raise FinalHostTimeout('original 300s preparation Host cap')


class HostDeadline:
    """One absolute clock: 290s work, with the 300s alarm retained through fsync."""
    def __init__(self, started, *, clock=None, timer=None, handler=None):
        self.clock = clock or time.monotonic
        self.timer = timer or signal.setitimer
        self.handler = handler or signal.signal
        need(type(started) in (int, float) and math.isfinite(started) and
             0 <= self.clock() - started < 290, 'finite original work clock required')
        self.started, self.finalizing = started, False
        self.old_handler = None

    def arm(self, seconds):
        remaining = self.started + seconds - self.clock()
        need(remaining > 0, 'original absolute Host deadline expired')
        self.timer(signal.ITIMER_REAL, remaining)

    def expired(self, *_):
        if not self.finalizing:
            self.finalizing = True
            self.arm(300)  # Cleanup and evidence still share the original clock.
            raise TimeoutError('original 290s preparation work cap')
        raise FinalHostTimeout('original 300s preparation Host cap')

    def __enter__(self):
        self.old_handler = self.handler(signal.SIGALRM, self.expired)
        try:
            self.arm(290)
        except BaseException:
            self.handler(signal.SIGALRM, self.old_handler)
            raise
        return self

    def begin_finalization(self):
        self.finalizing = True
        self.arm(300)

    def __exit__(self, kind, value, traceback):
        try:
            if kind is None:
                need(self.clock() - self.started < 300, 'final publication exceeded original Host cap')
        finally:
            self.timer(signal.ITIMER_REAL, 0)
            self.handler(signal.SIGALRM, self.old_handler)
        return False


def finish_stream(row, operations, failure=None, check=lambda: None):
    """Retain every close/flush failure without losing independent raw cleanup."""
    for label, operation in operations:
        check()
        try:
            operation()
        except BaseException as error:
            row.setdefault('stream_finalization_errors', []).append(
                dict(operation=label, error=native.previous.error_record(error)))
            failure = failure or error
            if isinstance(error, FinalHostTimeout):
                raise
    return failure


def validate_tool_identity(binding, resolved, observed, compact):
    for role in ('fc', 'ps'):
        expected = binding['tool_pins'][role]
        need(resolved[role] == expected['path'] and observed[role] == expected,
             'exact frozen bound tool required: ' + role)
        need(compact[role] == {key: expected[key] for key in ('path', 'size_bytes', 'sha256')},
             'runner tool differs from frozen binding: ' + role)
    need(binding['tool_aliases']['ps'] == '/bin/ps' and resolved['ps'] == '/bin/ps',
         'fixed system ps required')


def verify_bound_tools(runner, check):
    bp = retained.pin(retained.formal.BINDING, check)
    need(bp['sha256'] == retained.formal.BINDING_SHA, 'frozen active binding identity')
    binding = retained.load(bp, check, cap=16 * 2**20)
    resolved = {role: str(Path(binding['tool_aliases'][role]).resolve(strict=True))
                for role in ('fc', 'ps')}
    observed = {role: native.strict_pin(Path(path), tool=True, full=True)
                for role, path in resolved.items()}
    validate_tool_identity(binding, resolved, observed,
                           dict(fc=runner.compiler_pin, ps=runner.ps_pin))
    need(str(runner.compiler) == resolved['fc'], 'registered compiler path differs from bound alias')
    check()
    return dict(binding_pin=bp, aliases={role: binding['tool_aliases'][role] for role in ('fc', 'ps')},
                resolved_paths=resolved, tool_pins=observed)


def live_bytes(directory, check=lambda: None):
    # Only mutable directory sampling is new; the frozen scanners stay intact.
    import a1b2a3_gate_preparation_resources as accounting
    directory = native.clean_path(Path(directory))
    need(directory.is_dir(), 'existing ordinary owned directory required')
    rows = accounting.live_inventory(directory, check=check)
    return sum(row['size_bytes'] for row in rows.values())


def merge_binary_registry(retained_registry, current_registry):
    need(type(retained_registry) is dict and type(current_registry) is dict,
         'explicit retained and current binary registries required')
    result = dict(retained_registry)
    for name, row in current_registry.items():
        need(name not in result or result[name] == row, 'retained binary cannot be replaced')
        result[name] = row
    return result


class Gate:
    def __init__(self, base, started, accounting):
        self.base, self.started, self.accounting = base, started, accounting
        self.unlinked = base['baseline_open_unlinked_bytes']
        self.peak_pool = 0
        self.peak_source_pool = 0
        self.finalizing = False
        self.last = None
        self.retained_binary_registry = accounting.retained_binary_registry(self.clock)
        self.binary_registry = dict(self.retained_binary_registry)

    def clock(self):
        need(0 <= time.monotonic() - self.started < (299 if self.finalizing else 290),
             'original 300s Host clock, 290s work cap')
        factor = 1 if sys.platform == 'darwin' else 1024
        peak = factor * (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss +
                         resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        need(peak < 512 * 2**20 and threading.active_count() == 1,
             '512 MiB conservative full tree and single thread')

    def check(self, prospective=0, *, final=False):
        self.clock()
        usage = self.accounting.pool_check(
            prospective + (0 if final else FINAL_RESERVE), check=self.clock,
            open_unlinked_bytes=self.unlinked, binary_registry=self.binary_registry)
        self.peak_pool = max(self.peak_pool, usage['current_bytes'])
        self.peak_source_pool = max(self.peak_source_pool, usage['current_source_bytes'])
        self.last = self.accounting.live_projected(self.base,
            output_bytes=live_bytes(retained.OUT, self.clock),
            control_bytes=live_bytes(retained.C, self.clock),
            backup_bytes=live_bytes(retained.accounting.BACKUP, self.clock),
            filesystem_free_bytes=shutil.disk_usage(self.accounting.ROOT).free,
            open_unlinked_bytes=self.unlinked,
            log_bytes=(retained.OUT / 'axial.log').stat().st_size,
            actual_pool_bytes=usage['current_bytes'])
        need(all(self.last['gates'].values()), 'complete conserved resource gates')
        return usage

    def save(self, path, value):
        raw = retained.encoded(value)
        need(len(raw) < FINAL_RESERVE, 'bounded final evidence slot')
        self.check(len(raw), final=True)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                               os.O_NOFOLLOW, 0o600), 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        need(path.read_bytes() == raw, 'saved evidence exact bytes')
        self.check(final=True)
        return retained.pin(path, self.clock)


class StreamCapture:
    """Bounded in-memory return plus a completely charged streaming gzip file."""
    def __init__(self, stream, before_write):
        self.before_write = before_write
        self.raw = bytearray()
        before_write(64)
        self.packed = gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0)
        self.closed = False

    def append(self, block):
        need(type(block) is bytes and len(self.raw) + len(block) <= STDOUT_LIMIT,
             '8 MiB complete manufactured stdout cap')
        self.before_write(len(block) + 64)
        self.raw.extend(block)
        self.packed.write(block)
        self.packed.flush()

    def close(self):
        if not self.closed:
            self.packed.close()
            self.closed = True


class StreamingRunner(native.ScopedRunner):
    """Reuse ownership/monitoring, with no raw stdout file or gzip subprocess."""

    def check_clock_rss(self):
        # Same frozen runner limits, without its racy rglob/lstat byte scan.
        need(time.monotonic() < self.deadline - 2,
             '300s shared deadline including cleanup')
        factor = 1 if sys.platform == 'darwin' else 1024
        peak = factor * (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss +
                         resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        self.peak = max(self.peak, peak)
        need(self.peak < 512 * 2**20 and threading.active_count() == 1,
             '512 MiB conservative full tree and single thread')

    def check(self, *_):
        self.check_clock_rss()
        fd = self.current_open_unlinked
        work = live_bytes(self.work, self.check_clock_rss)
        output = live_bytes(self.output, self.check_clock_rss)
        complete = live_bytes(self.parent_output, self.check_clock_rss)
        self.peak_work_bytes = max(self.peak_work_bytes, work + fd)
        self.peak_evidence_bytes = max(self.peak_evidence_bytes, output)
        need(self.peak_work_bytes < 8 * 2**20, '8 MiB complete manufactured work cap')
        need(self.peak_evidence_bytes < 2 * 2**20, '2 MiB complete evidence cap')
        need(complete + fd < 128 * 2**20,
             '128 MiB complete existing output including open-unlinked cap')
        self.check_clock_rss()

    def run(self, command, cwd, input_text=None, expected_success=True):
        need(self.guard_active and self.active is None and self.pending_process is None,
             'one guarded owned child at a time')
        self.check()
        argv, cwd, destination, compile_only, used = self.parse_command(command, cwd)
        need(input_text is None or (type(input_text) is str and len(input_text.encode()) < 2**20),
             'bounded manufactured stdin')
        index = len(self.commands) + 1
        incoming = self.work / f'child-{index}.stdin'
        errors = self.work / f'child-{index}.stderr'
        saved = self.output / f'MANUFACTURED_{index:03}.log.gz'
        self.before_evidence_write(len((input_text or '').encode()) + 128)
        with incoming.open('x') as stream:
            stream.write(input_text or '')
        env = dict(os.environ)
        for key in ('CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH',
                    'COMPILER_PATH', 'GCC_EXEC_PREFIX', 'DYLD_INSERT_LIBRARIES', 'LD_PRELOAD'):
            env.pop(key, None)
        env.update({key: '1' for key in native.THREADS})
        env['TMPDIR'] = str(self.work)
        child_sigmask = None
        def limits():
            if child_sigmask is not None:
                signal.pthread_sigmask(signal.SIG_SETMASK, child_sigmask)
            resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 2**20, 8 * 2**20))
        started = time.monotonic()
        role = 'compiler' if destination is not None else 'manufactured-group-kernel'
        row = dict(argv=argv, cwd=str(cwd), kind=role,
            source_pins={str(p): v for p, v in used.items()}, returncode=None, raw_status=None,
            exit_status_observed=False, cleanup=None, wall_cap_seconds=20, cpu_cap_seconds=20,
            launch_attempts=0, stdout_mode='nonblocking-pipe-to-bounded-memory-and-gzip',
            stdout_limit_bytes=STDOUT_LIMIT, raw_stdout_disk_bytes=0)
        self.commands.append(row)
        self.active_row, self.active_role, self.cleanup_deadline = row, role, None
        failure = child = cleanup = process = None
        eof = False
        with incoming.open('rb') as stdin, errors.open('xb') as stderr, saved.open('xb') as out:
            capture = StreamCapture(out, self.before_evidence_write)
            def drain():
                nonlocal eof
                # A busy writer cannot monopolize the owner clock or sampling.
                for unused in range(4):
                    try:
                        block = os.read(process.stdout.fileno(), 65536)
                    except BlockingIOError:
                        break
                    if not block:
                        eof = True
                        break
                    capture.append(block)
            try:
                with native.previous.blocked_alarm() as child_sigmask:
                    row['launch_attempts'] = 1
                    with self.permitted(argv, str(cwd), env):
                        process = subprocess.Popen(argv, cwd=str(cwd), env=env, stdin=stdin,
                            stdout=subprocess.PIPE, stderr=stderr, start_new_session=True, preexec_fn=limits)
                    self.pending_process = process
                    row['pid'] = process.pid
                    try:
                        child = native.previous.reaping.OwnedChild(process, role)
                    except BaseException as error:
                        failure = error
                        row['constructor_error'] = native.previous.error_record(error)
                        child = self.recover_wrapper(process, role, error)
                    self.active = child
                if failure is not None:
                    raise failure
                need(child.ownership_valid, 'isolated child ownership required')
                os.set_blocking(process.stdout.fileno(), False)
                while True:
                    drain()
                    observed = child.poll('stream_monitor')
                    self.sample()
                    need(time.monotonic() - started < 20, '20s child including cleanup cap')
                    if observed['reaped'] and eof:
                        break
                    need(observed['reaped'] or observed['state'] == 'RUNNING', 'independent raw child status')
                    if not eof:
                        time.sleep(.002)
            except BaseException as error:
                failure = failure or error
                row['failure'] = native.previous.error_record(failure)
            finally:
                try:
                    cleanup = self.close_active('stream_run_finally')
                except BaseException as error:
                    failure = failure or error
                    row['closeout_error'] = native.previous.error_record(error)
                    cleanup = row.get('cleanup')
                closing = []
                if process is not None and process.stdout is not None:
                    closing.append(('stdout_pipe_close', process.stdout.close))
                closing.extend((('gzip_close', capture.close), ('gzip_flush', out.flush),
                                ('gzip_fsync', lambda: os.fsync(out.fileno()))))
                failure = finish_stream(row, closing, failure, lambda: final_clock(self.started))
                if cleanup is None and row.get('pid') is None and self.pending_process is None and self.active is None:
                    cleanup = dict(cleanup_complete=True, exit_status_observed=False, no_child_created=True)
                    row['cleanup'] = cleanup
                row.update(elapsed_seconds=time.monotonic() - started,
                    sampled_and_conservative_tree_peak_bytes=self.peak, stdout_eof_observed=eof)
                if row['elapsed_seconds'] > 20:
                    failure = failure or TimeoutError('20s child including cleanup cap')
                if row.get('cleanup_helper_failed'):
                    failure = failure or RuntimeError('cleanup helper failed; independent facts retained')
                if failure is not None:
                    row['failure'] = native.previous.error_record(failure)
        raw = bytes(capture.raw)
        row.update(stdout_bytes=len(raw), stdout_sha256=hashlib.sha256(raw).hexdigest(),
                   reused_identical_stdout=False)
        try:
            row['saved_stdout_pin'] = native.strict_pin(saved)
            self.logs.append(row['saved_stdout_pin'])
            row['stderr_tail'] = errors.read_text(errors='replace')[-4000:]
            with gzip.open(saved, 'rb') as decoded:
                need(decoded.read(STDOUT_LIMIT + 1) == raw, 'exact saved streamed stdout bytes')
            row['saved_stdout_exact_readback'] = True
        except BaseException as error:
            row['saved_stdout_exact_readback'] = False
            row['stdout_evidence_error'] = native.previous.error_record(error)
            failure = failure or error
        if failure is not None:
            row['failure'] = native.previous.error_record(failure)
            raise failure
        need(cleanup is not None and cleanup['cleanup_complete'] and child is not None and child.reaped,
             'independent raw reap and complete process-group cleanup')
        for p, expected in used.items():
            need(native.strict_pin(p, full='identity' in expected) == expected, 'registered input changed')
        if destination is not None and child.returncode == 0:
            produced = native.strict_pin(destination)
            self.products[destination] = produced
            if not compile_only:
                self.executables[destination] = produced
            for module in self.work.rglob('*.mod'):
                self.modules[module] = native.strict_pin(module)
            row['product_pin'] = produced
        self.check()
        if expected_success:
            need(child.returncode == 0, row['stderr_tail'] + '\n' + raw[-4000:].decode(errors='replace'))
        return subprocess.CompletedProcess(argv, child.returncode, raw.decode(errors='strict'), row['stderr_tail'])


def detached_read_check(runner, gate):
    need(runner.active is None and runner.pending_process is None,
         'reader requires independently closed native child')
    runner.check_clock_rss()
    gate.clock()


def detached_read_boundary(runner, gate, events, tag, scenario, phase):
    need(phase in ('before', 'after') and len(events) < 14, 'bounded seven-scenario reader boundaries')
    row = dict(tag=tag, scenario=scenario, phase=phase, status='CHECKING',
               owner_pid=os.getpid(), owner_started=runner.started, fd_samples_before=runner.fd_samples)
    events.append(row)
    try:
        detached_read_check(runner, gate)
        runner.sample()  # Fresh ps/libproc; checked() performs the full resource gate.
        detached_read_check(runner, gate)
        need(runner.fd_samples > row['fd_samples_before'] and all(gate.last['gates'].values()),
             'fresh complete FD observation and resource gates required')
        row.update(status='PASS_DETACHED_READER_BOUNDARY',
            elapsed_seconds=time.monotonic()-runner.started,
            conservative_tree_peak_bytes=runner.peak,
            sampled_tree_peak_bytes=runner.sampled_peak,
            open_unlinked_bytes=runner.open_unlinked_bytes,
            fd_samples=runner.fd_samples, source_pool_peak_bytes=gate.peak_source_pool,
            physical_pool_peak_bytes=gate.peak_pool, resource_gates=dict(gate.last['gates']),
            active_child=False, pending_child=False)
    except BaseException as error:
        row.update(status='STOPPED_DETACHED_READER_BOUNDARY',
                   failure=native.previous.error_record(error))
        raise


def _run(base, *, mode, name, started, deadline):
    """Fresh clean baseline + explicit extended closure, one bounded owner."""
    validate_name(mode, name)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'Python -B -s -S required')
    need(all(os.environ.get(k) == '1' for k in native.THREADS), 'one native thread')
    import a1b2a3_gate_preparation_resources as accounting
    gate = Gate(base, started, accounting)
    sources = accounting.current_sources(base, gate.clock)
    accounting.validate_source_union(base, sources)
    fd = retained.accounting.owned_open_unlinked([os.getpid()], gate.clock)
    gate.unlinked = max(gate.unlinked, fd['bytes'])
    gate.check()
    scope = accounting.C
    scope.mkdir(exist_ok=True)
    output, work = scope / name, scope / (name + '_WORK')
    need(not os.path.lexists(output) and not os.path.lexists(work), 'new output/work only')
    output.mkdir()
    work.mkdir()
    tempfile.tempdir = str(work)
    os.environ['TMPDIR'] = str(work)
    runner = StreamingRunner(work, output, started=started, parent_output=accounting.OUT)
    bound_tools = verify_bound_tools(runner, gate.clock)
    original_check = runner.check
    def checked(*unused):
        original_check()
        gate.unlinked = max(base['baseline_open_unlinked_bytes'], runner.open_unlinked_bytes)
        registry = {}
        for p, expected in runner.products.items():
            if p.suffix == '.o' or p in runner.executables:
                observed = native.strict_pin(p, full=True)
                need({key: observed[key] for key in expected} == expected, 'confirmed binary identity changed')
                registry[str(p)] = dict(pin=observed,
                    kind='executable' if p in runner.executables else 'object')
        gate.binary_registry = merge_binary_registry(gate.retained_binary_registry, registry)
        gate.check()
    runner.check = checked
    runner.before_evidence_write = gate.check
    buffer = io.StringIO()
    counts, observations = [], None
    reader_boundaries = []
    failure, cleanup = None, None
    try:
        with runner.process_guard():
            if mode == 'pure':
                suite = pure_suite()
                accounting.validate_source_union(base, sources)
                ids = native.previous.suite_ids(suite)
                class Result(native.previous.RecordingResult):
                    def startTest(self, test):
                        gate.check()
                        super().startTest(test)
                result = unittest.TextTestRunner(stream=buffer, verbosity=2, resultclass=Result).run(suite)
                row = dict(kind='pure', declared=ids, executed=result.started_case_ids,
                           count=result.testsRun, failures=len(result.failures),
                           errors=len(result.errors), skipped=len(result.skipped))
                counts.append(row)
                complete_tests(row)
            else:
                fixture = importlib.import_module('prefix_forward_gate_native')
                accounting.validate_source_union(base, sources)
                runner.sample()  # Actual ps/libproc permission before any compiler.
                observations = fixture.run_suite(runner.run,
                    lambda path, **unused: runner.register_source(path, native.strict_pin(path)),
                    gate.check, work, compiler=str(runner.compiler),
                    read_check=lambda: detached_read_check(runner, gate),
                    read_boundary=lambda tag, scenario, phase: detached_read_boundary(
                        runner, gate, reader_boundaries, tag, scenario, phase))
                counts.append(complete_tests(observations['tests']))
            need(len(buffer.getvalue().encode()) < 256 * 1024, 'bounded test transcript')
            cleanup = runner.close_active('gate_preparation_owner_finally')
            for pin in sources.values():
                retained.verify(pin, gate.clock)
            accounting.validate_source_union(base, sources)
            gate.check()
    except BaseException as error:
        failure = native.previous.error_record(error)
        gate.finalizing = True
        deadline.begin_finalization()
        with runner.process_guard():
            try:
                cleanup = runner.close_active('gate_preparation_owner_failure')
            except BaseException as closing:
                failure['cleanup_error'] = native.previous.error_record(closing)
    finally:
        gate.finalizing = True
        deadline.begin_finalization()
    value = dict(schema='SPOT_GATE_PREPARATION_VALIDATION_V1',
        status='PASS_GATE_PREPARATION_' + mode.upper() if failure is None else 'STOPPED_GATE_PREPARATION',
        mode=mode, owner_started=started, owner_pid=os.getpid(),
        failure=failure, tests=counts, observations=observations,
        reader_boundary_evidence=reader_boundaries,
        test_output=buffer.getvalue(), source_pins=sources,
        source_closure_sha256=accounting.digest(sources),
        frozen_base_source_sha256=base['source_closure_sha256'],
        compiler_pin=runner.compiler_pin, ps_pin=runner.ps_pin, bound_tools=bound_tools,
        commands=runner.commands, cleanup=cleanup,
        source_registrations={str(k): v for k, v in runner.sources.items()},
        products={str(k): v for k, v in runner.products.items()},
        retained_binary_registry=gate.retained_binary_registry,
        physical_pool_peak_bytes=gate.peak_pool, source_pool_peak_bytes=gate.peak_source_pool,
        resource_projection=gate.last,
        sampled_tree_peak_bytes=runner.sampled_peak,
        conservative_tree_peak_bytes=runner.peak,
        fd_samples=runner.fd_samples, peak_open_unlinked_bytes=runner.peak_open_unlinked_bytes,
        elapsed_seconds=time.monotonic() - started, limits=accounting.LIMITS,
        compiler_started=any(row['kind'] == 'compiler' for row in runner.commands),
        native_fixture_started=any(row['kind'] != 'compiler' for row in runner.commands),
        production_build_started=False, transport_started=False, initialization_started=False,
        execution_admitted=False, scientific_acceptance='INDETERMINATE',
        qualification='Manufactured arithmetic and scheduling only; no full runtime or physical equivalence claim.')
    saved = gate.save(output / 'RESULT.json.gz', value)
    return value, saved


def run(base, *, mode, name, started):
    with HostDeadline(started) as deadline:
        return _run(base, mode=mode, name=name, started=started, deadline=deadline)
