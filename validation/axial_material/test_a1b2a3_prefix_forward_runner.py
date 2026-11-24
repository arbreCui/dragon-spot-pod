"""Pure mocked owner tests: no compiler, ps, native child or signal executes."""
import errno
import gzip
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

import a1b2a3_prefix_forward_runner as runner


class Clock:
    def __init__(self): self.now = 100.
    def __call__(self): return self.now
    def sleep(self, duration): self.now += duration


class ScopedRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='prefix-forward-runner-mock-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.work = self.root/'work'; self.output = self.root/'evidence'
        self.work.mkdir(); self.output.mkdir()
        self.compiler = self.root/'fc'; self.compiler.write_text('mock compiler never executed')
        self.source = self.work/'driver.f90'; self.source.write_text('program fixture\nend\n')
        self.exe = self.work/'fixture'; self.exe.write_text('mock fixture never executed')
        self.clock = Clock(); self.pid = 424242; self.killed = False
        self.wait_values = [(self.pid, 0)]; self.process = SimpleNamespace(pid=self.pid, returncode=None)
        self.patchers = []
        def use(target, **kwargs):
            p = patch(target, **kwargs); self.patchers.append(p); return p.start()
        self.addCleanup(lambda: [p.stop() for p in reversed(self.patchers)])
        use('a1b2a3_prefix_forward_runner.time.monotonic', side_effect=self.clock)
        use('a1b2a3_prefix_forward_runner.time.sleep', side_effect=self.clock.sleep)
        use('a1b2a3_prefix_forward_runner.os.getpgid', side_effect=lambda pid: pid)
        use('a1b2a3_prefix_forward_runner.os.getpgrp', return_value=999)
        self.wait = use('a1b2a3_prefix_forward_runner.os.waitpid', side_effect=self.waitpid)
        self.killpg = use('a1b2a3_prefix_forward_runner.os.killpg', side_effect=self.mark_killed)
        self.kill = use('a1b2a3_prefix_forward_runner.os.kill', side_effect=self.mark_killed)
        self.popen = use('a1b2a3_prefix_forward_runner.subprocess.Popen', return_value=self.process)
        self.other = use('a1b2a3_prefix_forward_runner.subprocess.run',
                         side_effect=AssertionError('no real process allowed'))
        with patch.dict(os.environ, {'FC': str(self.compiler)}):
            self.owner = runner.ScopedRunner(self.work, self.output, parent_output=self.root)
        self.owner.check = Mock(); self.owner.sample = Mock()
        self.owner.before_evidence_write = Mock()
        self.owner.observe_unlinked = Mock(return_value=dict(bytes=0))
        self.owner.group = Mock(return_value=dict(state='ABSENT', members=[]))
        self.owner.guard_active = True
        self.owner.executables[self.exe] = runner.strict_pin(self.exe)

    def mark_killed(self, *_): self.killed = True

    def waitpid(self, pid, flags):
        self.assertEqual((pid, flags), (self.pid, os.WNOHANG))
        if self.killed: return self.pid, 9
        value = self.wait_values.pop(0) if len(self.wait_values) > 1 else self.wait_values[0]
        if isinstance(value, BaseException): raise value
        return value

    def compile_command(self, *extra):
        return [str(self.compiler), '-O2', '-g0', '-ffp-contract=off', '-fno-fast-math',
                '-fcheck=all', '-ffree-line-length-none', str(self.source),
                *extra, '-o', str(self.work/'new-fixture')]

    def register(self):
        return self.owner.register_source(self.source, runner.strict_pin(self.source))

    def test_exact_registered_source_and_owner_paths_parse(self):
        expected = self.register()
        argv, cwd, target, only, used = self.owner.parse_command(self.compile_command(), self.work)
        self.assertEqual(used, {self.source: expected})
        self.assertEqual(cwd, self.work); self.assertFalse(only)
        self.assertEqual(target, self.work/'new-fixture')
        self.assertEqual(argv[0], str(self.compiler)); self.popen.assert_not_called()

    def test_unregistered_source_refused_before_launch(self):
        with self.assertRaisesRegex(RuntimeError, 'unregistered compiler'):
            self.owner.run(self.compile_command(), self.work)
        self.popen.assert_not_called(); self.assertEqual(self.owner.commands, [])

    def test_pin_mismatch_and_replacement_are_rejected(self):
        bad = dict(runner.strict_pin(self.source), sha256='0'*64)
        with self.assertRaisesRegex(RuntimeError, 'pin mismatch'):
            self.owner.register_source(self.source, bad)
        self.register(); self.source.write_text('program changed\nend\n')
        with self.assertRaisesRegex(RuntimeError, 'cannot be replaced'):
            self.owner.register_source(self.source, runner.strict_pin(self.source))
        with self.assertRaisesRegex(RuntimeError, 'source changed'):
            self.owner.run(self.compile_command(), self.work)
        self.popen.assert_not_called()

    def test_full_source_identity_is_preserved_and_rechecked(self):
        expected = runner.strict_pin(self.source, full=True)
        self.assertEqual(self.owner.register_source(self.source, expected), expected)
        self.owner.parse_command(self.compile_command(), self.work)
        raw = self.source.read_bytes(); replacement = self.work/'replacement.f90'
        replacement.write_bytes(raw); replacement.replace(self.source)
        with self.assertRaisesRegex(RuntimeError, 'source changed'):
            self.owner.run(self.compile_command(), self.work)
        self.popen.assert_not_called()

    def test_future_or_nonfinite_owner_clock_cannot_extend_budget(self):
        for started in (101., float('nan'), float('inf'), True):
            with self.subTest(started=started), self.assertRaisesRegex(RuntimeError, 'original owner clock'):
                runner.ScopedRunner(self.work, self.output, started=started, parent_output=self.root)

    def test_unapproved_external_and_unregistered_include_are_rejected(self):
        outside = self.root/'external.f90'; outside.write_text('program external\nend\n')
        with self.assertRaisesRegex(RuntimeError, 'outside exact'):
            self.owner.register_source(outside, runner.strict_pin(outside))
        for text in ("include 'secret.inc'\n", '#include "secret.inc"\n',
                     "call execute_command_line('command')\n"):
            self.source.write_text(text)
            with self.assertRaisesRegex(RuntimeError, 'include or process-launching'):
                self.owner.register_source(self.source, runner.strict_pin(self.source))

    def test_exact_runtime_allowlist_excludes_original_solver_path(self):
        self.assertNotIn(runner.RUNTIME/'overlay/SPOT1P64.f90', runner.RUNTIME_SOURCES)
        self.assertIn(runner.RUNTIME/'prefix_forward_kernel.f90', runner.RUNTIME_SOURCES)
        self.assertIn(runner.RUNTIME/'equation_diagnostic.f90', runner.RUNTIME_SOURCES)

    def test_response_plugin_library_and_unregistered_object_flags_refused(self):
        self.register()
        for token in ('@response', '-fplugin=plugin.so', '-lganlib', '-Wl,-rpath,/other',
                      '-B/other', 'unregistered.o', '-fopenmp', '-ffast-math', '-cpp'):
            with self.subTest(token=token), self.assertRaises(RuntimeError):
                self.owner.run(self.compile_command(token), self.work)
        self.popen.assert_not_called()

    def test_owned_module_paths_and_exclusive_destination(self):
        self.register()
        self.owner.parse_command(self.compile_command('-I', str(self.work), '-J', str(self.work)), self.work)
        with self.assertRaisesRegex(RuntimeError, 'outside owned'):
            self.owner.parse_command(self.compile_command('-I', str(self.root)), self.work)
        (self.work/'new-fixture').write_text('prior output')
        with self.assertRaisesRegex(RuntimeError, 'exclusive compiler destination'):
            self.owner.run(self.compile_command(), self.work)
        self.popen.assert_not_called()

    def test_unregistered_module_is_not_implicitly_trusted(self):
        self.register(); module = self.work/'foreign.mod'; module.write_bytes(b'unregistered')
        with self.assertRaisesRegex(RuntimeError, 'unregistered or changed module'):
            self.owner.run(self.compile_command(), self.work)
        self.popen.assert_not_called()

    def test_foreign_executable_cannot_run(self):
        foreign = self.root/'foreign'; foreign.write_text('unregistered fixture')
        with self.assertRaisesRegex(RuntimeError, 'only this owner'):
            self.owner.run([str(foreign)], self.work)

    def test_changed_fixture_and_disabled_guard_refuse_before_spawn(self):
        self.exe.write_text('changed fixture')
        with self.assertRaisesRegex(RuntimeError, 'only this owner'):
            self.owner.run([str(self.exe)], self.work)
        self.owner.guard_active = False
        with self.assertRaisesRegex(RuntimeError, 'guard the whole'):
            self.owner.run([str(self.exe)], self.work)
        self.popen.assert_not_called()

    def test_dynamic_audit_requires_exact_one_shot_argv_cwd_env(self):
        argv = [str(self.exe), '1']; env = {'OMP_NUM_THREADS': '1'}
        with self.assertRaisesRegex(RuntimeError, 'outside bounded'):
            self.owner.audit_event('subprocess.Popen', (str(self.exe), argv, str(self.work), env))
        with self.owner.permitted(argv, str(self.work), env):
            with self.assertRaisesRegex(RuntimeError, 'mismatch'):
                self.owner.audit_event('subprocess.Popen', (str(self.exe), argv+['extra'], str(self.work), env))
            self.owner.audit_event('subprocess.Popen', (str(self.exe), argv, str(self.work), env))
            with self.assertRaisesRegex(RuntimeError, 'outside bounded'):
                self.owner.audit_event('subprocess.Popen', (str(self.exe), argv, str(self.work), env))
        self.assertEqual(len(self.owner.audit_events), 1)
        for api in ('os.system', 'os.posix_spawn', 'os.fork', 'os.exec'):
            with self.assertRaisesRegex(RuntimeError, 'unowned process API'):
                self.owner.audit_event(api, ())

    def test_guard_installs_once_and_records_no_transport_admission(self):
        self.owner.guard_active = False
        with patch.object(runner.sys, 'addaudithook') as install:
            with self.owner.process_guard(): self.assertTrue(self.owner.guard_active)
            with self.owner.process_guard(): pass
            install.assert_called_once()
        self.assertFalse(self.owner.guard_active)
        self.assertFalse(self.owner.environment['execution_admitted'])
        self.assertFalse(self.owner.environment['transport_authorized'])
        self.assertEqual(self.owner.environment['uname'], list(os.uname()))

    def test_sample_counts_orphan_group_and_descendants(self):
        pid = os.getpid()
        self.owner.active = SimpleNamespace(pid=self.pid)
        self.owner.table = Mock(return_value=[(pid, 1, 888, 10), (11, pid, 888, 20),
            (self.pid, 1, self.pid, 30), (12, 1, self.pid, 40), (13, 12, 999, 50), (14, 1, 777, 100)])
        runner.ScopedRunner.sample(self.owner)
        self.assertEqual(self.owner.sampled_peak, 150*1024)
        self.assertEqual({row[0] for row in self.owner.sampled_rows}, {pid, 11, self.pid, 12, 13})
        self.owner.observe_unlinked.assert_called_once_with(sorted((pid, 11, self.pid, 12, 13)))

    def test_sample_records_open_unlinked_current_and_peak(self):
        pid = os.getpid(); self.owner.table = Mock(return_value=[(pid, 1, 888, 10)])
        self.owner.observe_unlinked.side_effect = [dict(bytes=700), dict(bytes=300)]
        runner.ScopedRunner.sample(self.owner); runner.ScopedRunner.sample(self.owner)
        self.assertEqual(self.owner.current_open_unlinked, 300)
        self.assertEqual(self.owner.peak_open_unlinked, 700)
        self.assertEqual(self.owner.fd_samples, 2)

    def test_unlinked_descriptor_bytes_are_charged_to_owned_envelopes(self):
        self.owner.current_open_unlinked = 8*2**20
        with patch.object(runner.previous.Runner, 'check'), patch.object(runner, 'strict_bytes', return_value=0):
            with self.assertRaisesRegex(RuntimeError, '8MiB'):
                runner.ScopedRunner.check(self.owner)
        self.owner.current_open_unlinked = 1; self.owner.peak_work_bytes = 0
        with patch.object(runner.previous.Runner, 'check'), patch.object(runner, 'strict_bytes',
                side_effect=lambda p: 128*2**20-1 if p == self.root else 0):
            with self.assertRaisesRegex(RuntimeError, 'open-unlinked'):
                runner.ScopedRunner.check(self.owner)

    def test_fd_checkpoint_never_calls_recursive_sample_or_check(self):
        with patch.object(runner.resource, 'getrusage', return_value=SimpleNamespace(ru_maxrss=1)):
            self.owner.fd_checkpoint()
        self.owner.check.assert_not_called(); self.owner.sample.assert_not_called()

    def test_fd_observer_deduplicates_shared_unlinked_inode_and_does_not_spawn(self):
        import a1b2a3_prefix_execution_resources as accounting
        def observe(pids, check):
            check(); pid = pids[0]
            return dict(process_identities={str(pid): [pid]},
                        unlinked=[dict(device=1, inode=2, bytes=pid)])
        self.owner.fd_checkpoint = Mock()
        with patch.object(accounting, 'owned_open_unlinked', side_effect=observe):
            result = runner.ScopedRunner.observe_unlinked(self.owner, [10, 20])
        self.assertEqual(result['bytes'], 20); self.assertEqual(result['pids'], [10, 20])
        self.assertTrue(result['unknown_unlinked_charged_as_source'])
        self.popen.assert_not_called(); self.other.assert_not_called()

    def test_fd_observer_departure_requires_process_lookup_proof(self):
        import a1b2a3_prefix_execution_resources as accounting
        self.owner.fd_checkpoint = Mock(); self.kill.side_effect = ProcessLookupError('gone')
        with patch.object(accounting, 'owned_open_unlinked', side_effect=RuntimeError('unavailable')):
            result = runner.ScopedRunner.observe_unlinked(self.owner, [123])
        self.assertEqual(result['bytes'], 0); self.assertEqual(result['pids'], [])
        self.assertEqual(self.owner.fd_departed, 1)

    def test_fd_permission_denial_for_live_pid_is_not_zero_usage(self):
        import a1b2a3_prefix_execution_resources as accounting
        self.owner.fd_checkpoint = Mock()
        with patch.object(accounting, 'owned_open_unlinked', side_effect=RuntimeError('denied')):
            with self.assertRaisesRegex(RuntimeError, 'denied'):
                runner.ScopedRunner.observe_unlinked(self.owner, [123])

    def test_sample_refuses_missing_owner(self):
        self.owner.table = Mock(return_value=[(11, 1, 2, 1)])
        with self.assertRaisesRegex(RuntimeError, 'owner absent'):
            runner.ScopedRunner.sample(self.owner)

    def test_success_requires_real_raw_status_and_one_launch(self):
        result = self.owner.run([str(self.exe), '1', '0'], self.work)
        self.assertEqual(result.returncode, 0)
        row = self.owner.commands[0]
        self.assertEqual((row['raw_status'], row['returncode'], row['launch_attempts']), (0, 0, 1))
        self.assertTrue(row['cleanup']['cleanup_complete'])
        self.assertIsNone(self.owner.active); self.popen.assert_called_once()
        env = self.popen.call_args.kwargs['env']
        self.assertTrue(all(env[key] == '1' for key in runner.THREADS))
        self.assertEqual(env['TMPDIR'], str(self.work)); self.other.assert_not_called()

    def test_spawn_failure_retained_without_retry_or_fake_exit(self):
        self.popen.side_effect = OSError('mock denied')
        with self.assertRaisesRegex(OSError, 'mock denied'):
            self.owner.run([str(self.exe)], self.work)
        row = self.owner.commands[0]
        self.assertIsNone(row['raw_status']); self.assertFalse(row['exit_status_observed'])
        self.assertTrue(row['cleanup']['no_child_created']); self.popen.assert_called_once()

    def test_wrapper_failure_independently_reaps(self):
        with patch.object(runner.previous.reaping.OwnedChild, '__init__', side_effect=RuntimeError('wrapper failed')):
            with self.assertRaisesRegex(RuntimeError, 'wrapper failed'):
                self.owner.run([str(self.exe)], self.work)
        self.assertTrue(self.owner.commands[0]['exit_status_observed'])
        self.assertEqual(self.owner.commands[0]['raw_status'], 0)

    def test_timeout_kills_only_owned_child_and_retains_raw_status(self):
        self.wait_values = [(0, 0)]
        self.owner.sample.side_effect = lambda: self.clock.sleep(20.001)
        with self.assertRaisesRegex(TimeoutError, '20s child'):
            self.owner.run([str(self.exe)], self.work)
        row = self.owner.commands[0]
        self.assertEqual((row['raw_status'], row['returncode']), (9, -9))
        self.killpg.assert_called_once(); self.popen.assert_called_once()

    def test_echild_retains_unknown_status_and_files(self):
        self.wait_values = [ChildProcessError(errno.ECHILD, 'no raw status')]
        with self.assertRaisesRegex(RuntimeError, 'raw child status unavailable'):
            self.owner.run([str(self.exe)], self.work)
        row = self.owner.commands[0]
        self.assertIsNone(row['raw_status']); self.assertFalse(row['exit_status_observed'])
        self.assertIn('retained_temporary_files', row)
        self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_cleanup_helper_exception_does_not_claim_success(self):
        with patch.object(runner.previous.reaping, 'cleanup_owned', side_effect=RuntimeError('cleanup failed')):
            with self.assertRaisesRegex(RuntimeError, 'cleanup helper raised'):
                self.owner.run([str(self.exe)], self.work)
        row = self.owner.commands[0]
        self.assertTrue(row['cleanup']['cleanup_complete']); self.assertTrue(row['cleanup_helper_failed'])

    def test_20_second_bound_includes_independent_closeout(self):
        real = self.owner.close_active
        def close(stage):
            result = real(stage); self.clock.sleep(20.001); return result
        self.owner.close_active = close
        with self.assertRaisesRegex(TimeoutError, 'including cleanup'):
            self.owner.run([str(self.exe)], self.work)

    def test_owned_output_rejects_hardlinks_and_symlinks(self):
        linked = self.output/'linked'; os.link(self.source, linked)
        with self.assertRaisesRegex(RuntimeError, 'single-link'):
            runner.strict_bytes(self.output)
        linked.unlink(); linked.symlink_to(self.source)
        with self.assertRaisesRegex(RuntimeError, 'linked owned'):
            runner.strict_bytes(self.output)

    def test_publication_exclusive_and_complete_output_caps(self):
        saved, reused = self.owner.save_stdout(1, b'fixture report')
        self.assertFalse(reused); self.assertTrue(Path(saved['path']).is_file())
        with self.assertRaises(FileExistsError): self.owner.save_stdout(1, b'fixture report')
        with patch.object(runner, 'strict_bytes', side_effect=lambda p: 2*2**20 if p == self.output else 0):
            with self.assertRaisesRegex(RuntimeError, 'before publication'):
                self.owner.save_stdout(2, b'fixture report')
        with patch.object(runner, 'strict_bytes', side_effect=lambda p: 128*2**20 if p == self.root else 0):
            with self.assertRaisesRegex(RuntimeError, 'before publication'):
                self.owner.save_stdout(2, b'fixture report')
        self.assertFalse((self.output/'MANUFACTURED_002.log.gz').exists())

    def test_missing_or_failed_shared_source_gate_writes_nothing(self):
        self.owner.before_evidence_write = None
        with self.assertRaisesRegex(RuntimeError, 'before_evidence_write gate'):
            self.owner.save_stdout(1, b'new fixture report')
        self.assertEqual(list(self.output.iterdir()), [])
        gate = Mock(side_effect=RuntimeError('shared source pool refused'))
        self.owner.before_evidence_write = gate
        with self.assertRaisesRegex(RuntimeError, 'shared source pool refused'):
            self.owner.save_stdout(1, b'new fixture report')
        gate.assert_called_once_with(len(gzip.compress(b'new fixture report', mtime=0)))
        self.assertEqual(list(self.output.iterdir()), [])

    def test_matching_prior_gzip_reuses_stable_identity_without_write_gate(self):
        prior = self.root/'PREFIX_FORWARD_NATIVE_PREVIOUS'; prior.mkdir()
        nested = prior/'logs'; nested.mkdir()
        raw = b'exact prior native stdout\n'
        source = nested/'MANUFACTURED_007.log.gz'; source.write_bytes(gzip.compress(raw, mtime=0))
        expected = runner.strict_pin(source, full=True)
        self.owner.before_evidence_write = Mock(side_effect=AssertionError('reuse adds no bytes'))
        saved, reused = self.owner.save_stdout(1, raw)
        self.assertTrue(reused)
        self.assertEqual(saved, {key: expected[key] for key in ('path', 'size_bytes', 'sha256')})
        self.assertEqual(runner.strict_pin(source, full=True), expected)
        self.owner.before_evidence_write.assert_not_called()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_prior_stdout_change_during_reuse_is_rejected(self):
        prior = self.root/'PREFIX_FORWARD_NATIVE_PREVIOUS'; prior.mkdir()
        source = prior/'MANUFACTURED_007.log.gz'; source.write_bytes(gzip.compress(b'prior', mtime=0))
        expected = runner.strict_pin(source, full=True)
        changed = dict(expected, sha256='0'*64)
        with patch.object(runner, 'strict_pin', side_effect=[expected, changed]):
            with self.assertRaisesRegex(RuntimeError, 'changed while comparing'):
                self.owner.save_stdout(1, b'prior')
        self.owner.before_evidence_write.assert_not_called()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_work_and_unrelated_history_are_not_reuse_sources(self):
        raw = b'only approved evidence may be reused'
        for name in ('PREFIX_FORWARD_NATIVE_PREVIOUS_WORK', 'OTHER_HISTORY'):
            prior = self.root/name; prior.mkdir()
            (prior/'MANUFACTURED_007.log.gz').write_bytes(gzip.compress(raw, mtime=0))
        saved, reused = self.owner.save_stdout(1, raw)
        self.assertFalse(reused)
        self.assertEqual(Path(saved['path']).parent, self.output)
        self.owner.before_evidence_write.assert_called_once()

    def test_check_complete_128mib_and_local_work_caps(self):
        with patch.object(runner.previous.Runner, 'check'), patch.object(runner, 'strict_bytes',
                side_effect=lambda p: 128*2**20 if p == self.root else 0):
            with self.assertRaisesRegex(RuntimeError, '128MiB'):
                runner.ScopedRunner.check(self.owner)
        with patch.object(runner.previous.Runner, 'check'), patch.object(runner, 'strict_bytes',
                side_effect=lambda p: 8*2**20 if p == self.work else 0):
            with self.assertRaisesRegex(RuntimeError, '8MiB'):
                runner.ScopedRunner.check(self.owner)


if __name__ == '__main__':
    unittest.main()
