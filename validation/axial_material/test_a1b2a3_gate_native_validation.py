"""Pure fail-closed checks for the manufactured gate60 validation owner."""
import unittest
import gzip
import io
from copy import deepcopy
import types
from unittest.mock import patch
import a1b2a3_gate_native_validation as owner
from a1b2a3_identity_recertification import Refusal


class OwnerContractTests(unittest.TestCase):
    def test_streaming_capture_exact_bytes_and_idempotent_close(self):
        charged = []
        target = io.BytesIO()
        capture = owner.StreamCapture(target, charged.append)
        for chunk in (b'first\n', b'\x00second\n', b'last'):
            capture.append(chunk)
        capture.close()
        capture.close()
        self.assertEqual(gzip.decompress(target.getvalue()), b'first\n\x00second\nlast')
        self.assertEqual(bytes(capture.raw), gzip.decompress(target.getvalue()))
        self.assertEqual(charged, [64, 70, 72, 68])

    def test_streaming_capture_refuses_overrun_before_write(self):
        target = io.BytesIO()
        capture = owner.StreamCapture(target, lambda size: None)
        before = target.getvalue()
        with self.assertRaises(Refusal):
            capture.append(b'x' * (owner.STDOUT_LIMIT + 1))
        self.assertEqual(capture.raw, b'')
        self.assertEqual(target.getvalue(), before)
        capture.close()

    def test_streaming_capture_budget_refusal_precedes_append(self):
        def check(size):
            if size != 64:
                raise RuntimeError('pool exhausted')
        target = io.BytesIO()
        capture = owner.StreamCapture(target, check)
        with self.assertRaises(RuntimeError):
            capture.append(b'blocked')
        self.assertEqual(capture.raw, b'')
        capture.close()

    def test_valid_names(self):
        for mode in ('pure', 'native'):
            self.assertEqual(owner.validate_name(mode, mode.upper() + '_001'), mode.upper() + '_001')

    def test_rejects_path_or_unknown_mode(self):
        for mode, name in (('transport', 'TRANSPORT_001'), ('native', '../NATIVE_1'),
                           ('pure', 'PURE_1/child'), ('native', 'PURE_001')):
            with self.subTest(mode=mode, name=name), self.assertRaises(Refusal):
                owner.validate_name(mode, name)

    def test_full_case_evidence(self):
        row = dict(count=2, declared=['a', 'b'], executed=['a', 'b'], failures=0, errors=0, skipped=0)
        self.assertIs(owner.complete_tests(row), row)

    def test_no_partial_or_duplicate_coverage(self):
        row = dict(count=2, declared=['a', 'b'], executed=['a', 'b'], failures=0, errors=0, skipped=0)
        for update in ({'executed': ['a']}, {'skipped': 1}, {'failures': 1}, {'errors': 1},
                       {'count': 0}, {'count': True}, {'declared': ['a', 'a'], 'executed': ['a', 'a']}):
            with self.subTest(update=update), self.assertRaises(Refusal):
                owner.complete_tests(dict(row, **update))


class DeadlineAndCleanupTests(unittest.TestCase):
    def deadline(self, now):
        events = []
        def timer(kind, duration):
            events.append(('timer', duration))
        def handler(kind, value):
            events.append(('handler', value))
            return 'prior'
        return owner.HostDeadline(100., clock=lambda: now[0], timer=timer, handler=handler), events

    def test_absolute_final_alarm_remains_through_publication(self):
        now = [100.]
        deadline, events = self.deadline(now)
        with deadline:
            self.assertEqual(events[-1], ('timer', 290.))
            now[0] = 378.
            deadline.begin_finalization()
            self.assertEqual(events[-1], ('timer', 22.))
            now[0] = 399.
            self.assertNotIn(('timer', 0), events)
        self.assertEqual(events[-2:], [('timer', 0), ('handler', 'prior')])

    def test_work_alarm_arms_original_final_deadline_before_raising(self):
        now = [100.]
        deadline, events = self.deadline(now)
        with deadline:
            now[0] = 390.
            with self.assertRaisesRegex(TimeoutError, '290s'):
                deadline.expired()
            self.assertTrue(deadline.finalizing)
            self.assertEqual(events[-1], ('timer', 10.))
            now[0] = 399.
            with self.assertRaises(owner.FinalHostTimeout):
                deadline.expired()

    def test_exception_publication_restores_handler_without_clock_reset(self):
        now = [100.]
        deadline, events = self.deadline(now)
        with self.assertRaisesRegex(OSError, 'fsync'), deadline:
            now[0] = 395.
            deadline.begin_finalization()
            self.assertEqual(events[-1], ('timer', 5.))
            raise OSError('fsync')
        self.assertEqual(events[-2:], [('timer', 0), ('handler', 'prior')])

    def test_expired_or_nonfinite_initial_clock_refused(self):
        for started in (True, float('nan'), float('inf'), 101., -190.):
            with self.subTest(started=started), self.assertRaises(Refusal):
                owner.HostDeadline(started, clock=lambda: 100.)

    def test_all_close_errors_preserve_raw_cleanup_and_primary_failure(self):
        primary = RuntimeError('monitor')
        row = {'cleanup': {'cleanup_complete': True, 'raw_status': 0}}
        calls = []
        def bad():
            calls.append('gzip')
            raise OSError('gzip trailer')
        result = owner.finish_stream(row, [('gzip_close', bad), ('flush', lambda: calls.append('flush'))], primary)
        self.assertIs(result, primary)
        self.assertEqual(calls, ['gzip', 'flush'])
        self.assertEqual(row['cleanup'], {'cleanup_complete': True, 'raw_status': 0})
        self.assertEqual(row['stream_finalization_errors'][0]['operation'], 'gzip_close')

    def test_final_host_timeout_aborts_remaining_stream_operations(self):
        row, calls = {}, []
        def expired():
            raise owner.FinalHostTimeout('absolute clock')
        with self.assertRaises(owner.FinalHostTimeout):
            owner.finish_stream(row, [('gzip_close', expired), ('flush', lambda: calls.append('flush'))])
        self.assertEqual(calls, [])
        self.assertEqual(len(row['stream_finalization_errors']), 1)

    def test_final_clock_check_precedes_every_stream_operation(self):
        calls = []
        def expired():
            raise owner.FinalHostTimeout('absolute clock')
        with self.assertRaises(owner.FinalHostTimeout):
            owner.finish_stream({}, [('flush', lambda: calls.append('flush'))], check=expired)
        self.assertEqual(calls, [])


class BoundToolAndCoverageTests(unittest.TestCase):
    def evidence(self):
        pins = {role: dict(path=path, size_bytes=10, sha256=role * 32, identity=[1, 2, 3])
                for role, path in (('fc', '/tools/fc'), ('ps', '/bin/ps'))}
        binding = dict(tool_aliases=dict(fc='/tools/compiler_alias', ps='/bin/ps'), tool_pins=pins)
        compact = {role: {key: pin[key] for key in ('path', 'size_bytes', 'sha256')}
                   for role, pin in pins.items()}
        return binding, {role: pin['path'] for role, pin in pins.items()}, deepcopy(pins), compact

    def test_exact_bound_alias_and_full_identity(self):
        owner.validate_tool_identity(*self.evidence())

    def test_rejects_wrong_alias_full_identity_or_runner_pin(self):
        for index in range(4):
            binding, resolved, observed, compact = self.evidence()
            if index == 0:
                resolved['fc'] = '/other/compiler'
            elif index == 1:
                observed['fc']['identity'][0] = 999
            elif index == 2:
                compact['ps']['sha256'] = '0' * 64
            else:
                binding['tool_aliases']['ps'] = '/other/ps'
            with self.subTest(index=index), self.assertRaises(Refusal):
                owner.validate_tool_identity(binding, resolved, observed, compact)

    def test_previous_pure_coverage_kept_without_native_test_class(self):
        required = {'test_prefix_forward_active_recipe', 'test_prefix_forward_active_build',
                    'test_a1b2a3_prefix_forward_readback', 'test_a1b2a3_prefix_forward_criteria'}
        self.assertTrue(required.issubset(owner.PURE_MODULES))
        class A(unittest.TestCase):
            def test_source(self): pass
        class B(unittest.TestCase):
            def test_reader(self): pass
        class ForbiddenNative(unittest.TestCase):
            def test_native(self): pass
        selected = types.ModuleType('selected')
        selected.ActiveSourceTests, selected.FrozenReadbackTests = A, B
        selected.ForbiddenNative = ForbiddenNative
        def imported(name):
            return selected if name == 'test_prefix_forward_active_build' else types.ModuleType(name)
        with patch.object(owner.importlib, 'import_module', imported):
            suite = owner.pure_suite()
        ids = owner.native.previous.suite_ids(suite)
        self.assertEqual(len(ids), 2)
        self.assertTrue(any(x.endswith('.test_source') for x in ids))
        self.assertTrue(any(x.endswith('.test_reader') for x in ids))
        self.assertFalse(any(x.endswith('.test_native') for x in ids))


class LiveOwnerBoundaryTests(unittest.TestCase):
    def runner(self, fd=0):
        runner = object.__new__(owner.StreamingRunner)
        runner.work, runner.output, runner.parent_output = 'work', 'output', 'all'
        runner.current_open_unlinked = fd
        runner.peak_work_bytes = runner.peak_evidence_bytes = 0
        runner.check_clock_rss = lambda: None
        return runner

    def check_usage(self, runner, values):
        with patch.object(owner, 'live_bytes', lambda path, check: values[path]), \
             patch.object(owner.native, 'strict_bytes', side_effect=AssertionError('frozen scanner called')), \
             patch.object(owner.native.previous, 'tree_bytes', side_effect=AssertionError('frozen scanner called')):
            runner.check()

    def test_live_scan_preserves_all_three_directory_scopes(self):
        runner = self.runner(7)
        self.check_usage(runner, dict(work=11, output=13, all=24))
        self.assertEqual(runner.peak_work_bytes, 18)
        self.assertEqual(runner.peak_evidence_bytes, 13)

    def test_live_scan_still_charges_unlinked_work_and_complete_output(self):
        for values, fd in ((dict(work=8*2**20-1, output=0, all=8*2**20-1), 1),
                           (dict(work=0, output=0, all=128*2**20-1), 1)):
            with self.subTest(values=values), self.assertRaises(Refusal):
                self.check_usage(self.runner(fd), values)

    def test_live_scan_keeps_evidence_cap_and_prior_peak(self):
        with self.assertRaises(Refusal):
            self.check_usage(self.runner(), dict(work=0, output=2*2**20, all=2*2**20))
        runner = self.runner()
        runner.peak_work_bytes = 8*2**20
        with self.assertRaises(Refusal):
            self.check_usage(runner, dict(work=0, output=0, all=0))

    def test_clock_and_rss_checked_before_and_after_live_sampling(self):
        runner, calls = self.runner(), []
        runner.check_clock_rss = lambda: calls.append('clock')
        def scan(path, check):
            calls.append(path)
            check()
            return 0
        with patch.object(owner, 'live_bytes', scan):
            runner.check()
        self.assertEqual(calls, ['clock', 'work', 'clock', 'output', 'clock', 'all', 'clock', 'clock'])

    def test_retained_exact_registry_survives_new_runner(self):
        old = {'old.o': {'pin': {'sha256': 'old'}, 'kind': 'object'}}
        new = {'new': {'pin': {'sha256': 'new'}, 'kind': 'executable'}}
        self.assertEqual(owner.merge_binary_registry(old, new), {**old, **new})
        self.assertEqual(owner.merge_binary_registry(old, {}), old)
        self.assertEqual(set(old), {'old.o'})

    def test_retained_binary_replacement_refused(self):
        with self.assertRaises(Refusal):
            owner.merge_binary_registry({'x': {'kind': 'object'}}, {'x': {'kind': 'executable'}})


class DetachedOwnerReaderTests(unittest.TestCase):
    def owners(self):
        calls = []
        runner = types.SimpleNamespace(active=None, pending_process=None, started=100.,
            peak=200, sampled_peak=100, open_unlinked_bytes=0, fd_samples=2,
            check_clock_rss=lambda: calls.append('rss-clock'),
            sample=None)
        def full_sample():
            calls.append('full-sample')
            runner.fd_samples += 1
        runner.sample = full_sample
        gate = types.SimpleNamespace(clock=lambda: calls.append('work-clock'), peak_source_pool=55,
            peak_pool=77, last={'gates': {'fresh': True}},
            check=lambda: (_ for _ in ()).throw(AssertionError('per-record full scan forbidden')))
        return runner, gate, calls

    def test_per_record_check_has_no_directory_or_hash_gate(self):
        runner, gate, calls = self.owners()
        owner.detached_read_check(runner, gate)
        self.assertEqual(calls, ['rss-clock', 'work-clock'])

    def test_per_record_refuses_any_unclosed_child(self):
        for key in ('active', 'pending_process'):
            runner, gate, calls = self.owners()
            setattr(runner, key, object())
            with self.assertRaises(Refusal):
                owner.detached_read_check(runner, gate)
            self.assertEqual(calls, [])

    def test_full_boundaries_refresh_fd_and_record_original_owner(self):
        runner, gate, calls = self.owners()
        events = []
        with patch.object(owner.time, 'monotonic', return_value=110.):
            owner.detached_read_boundary(runner, gate, events, 'gate', 'cap', 'before')
        self.assertEqual(calls, ['rss-clock', 'work-clock', 'full-sample', 'rss-clock', 'work-clock'])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]['status'], 'PASS_DETACHED_READER_BOUNDARY')
        self.assertEqual(events[0]['owner_started'], 100.)
        self.assertEqual(events[0]['elapsed_seconds'], 10.)
        self.assertEqual(events[0]['fd_samples_before'], 2)
        self.assertEqual(events[0]['fd_samples'], 3)
        self.assertEqual(events[0]['resource_gates'], {'fresh': True})
        self.assertFalse(events[0]['active_child'])
        self.assertFalse(events[0]['pending_child'])

    def test_failed_final_boundary_keeps_its_own_evidence(self):
        runner, gate, calls = self.owners()
        failure = RuntimeError('FD boundary refused')
        runner.sample = lambda: (_ for _ in ()).throw(failure)
        events = []
        with self.assertRaises(RuntimeError) as observed:
            owner.detached_read_boundary(runner, gate, events, 'gate', 'cap', 'after')
        self.assertIs(observed.exception, failure)
        self.assertEqual(events[0]['status'], 'STOPPED_DETACHED_READER_BOUNDARY')
        self.assertEqual(events[0]['failure']['message'], 'FD boundary refused')
