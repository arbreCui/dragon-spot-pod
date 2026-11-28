#!/usr/bin/env python3
"""Synthetic one-map controller checks; no transport or host is ever launched.

Every subprocess and bounded runner entry point is mocked. Temporary manifests,
hash checks, controller status writes and deadline decisions remain real Python.
Passing these tests neither authorizes a run nor validates a physical result.
"""
from contextlib import ExitStack, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).with_name('run_once.py')
SPEC = importlib.util.spec_from_file_location('mesh12_map_controller_tested', SOURCE)
controller = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controller)
APPROVAL = '--approved-32400-600-120'
MARKERS = {
    'prepare.log': 'SPOT-R64 B2J CLOSED/8 -> PROJECTED/9',
    'close.log': 'SPOT-R64 CLOSED/9 COMPLETE NO-TRANSPORT',
    'independent_check.log': 'ONE-MAP-XSM COMPLETE',
    'gate.log': 'SPOT-GATE COMPLETE',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(directory, name, members):
    (directory / name).write_text(''.join(
        f'{digest(directory / member)}  {member}\n' for member in members))


class FakeAttempt:
    def __enter__(self):
        self.stack = ExitStack()
        root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.control, self.work = root / 'control', root / 'never-real-map'
        self.parent, self.runtime = root / 'parent', root / 'runtime'
        for directory in (self.control, self.parent, self.runtime):
            directory.mkdir()
        self.runner = root / 'synthetic_runner.sh'
        self.launch = self.control / 'launch.sh'
        self.runner.write_text('SYNTHETIC RUNNER; NEVER EXECUTE')
        self.launch.write_text('SYNTHETIC LAUNCH; NEVER EXECUTE')
        for directory, name in ((self.parent, 'result.sha256'),
                                (self.runtime, 'runtime.sha256')):
            (directory / 'payload').write_text('SYNTHETIC INPUT: ' + directory.name)
            manifest(directory, name, ['payload'])
        self.pins = {
            self.parent / 'result.sha256': digest(self.parent / 'result.sha256'),
            self.runtime / 'runtime.sha256': digest(self.runtime / 'runtime.sha256'),
            self.runner: digest(self.runner), self.launch: digest(self.launch),
        }
        self.before = {path: digest(path) for path in self.pins}
        self.clock = 100.0
        self.events, self.verifications, self.verify_timeouts = [], [], []
        self.verify_durations = []
        self.run_duration = 100.0
        self.run_error = None
        self.mutate = None
        self.receipts = dict(MARKERS)
        self.classifications = ['CLASSIFICATION=VALID_NOT_MET']
        self.post_pin_duration = 0.0
        self.awake = mock.Mock()
        self.awake.poll.return_value = None
        self.awake.wait.return_value = 0
        self.stack.enter_context(mock.patch.multiple(
            controller, CONTROL=self.control, WORK=self.work, PARENT=self.parent,
            RUNTIME=self.runtime, RUNNER=self.runner, PINS=self.pins))
        self.stack.enter_context(mock.patch.object(
            controller.time, 'monotonic', side_effect=lambda: self.clock))
        self.stack.enter_context(mock.patch.object(controller, 'sha', side_effect=self.sha))
        self.bounded = self.stack.enter_context(mock.patch.object(
            controller, 'bounded_run', side_effect=self.one_map))
        self.subprocess = self.stack.enter_context(mock.patch.object(
            controller.subprocess, 'run', side_effect=self.verify_manifest))
        self.popen = self.stack.enter_context(mock.patch.object(
            controller.subprocess, 'Popen', return_value=self.awake))
        self.stack.enter_context(mock.patch.dict(controller.os.environ, {}))
        self.original_guard = controller.os.environ.get('SPOT_MESH12_ONE_SHOT')
        self.stack.enter_context(redirect_stdout(io.StringIO()))
        return self

    def __exit__(self, *args):
        return self.stack.__exit__(*args)

    def main(self, args=(APPROVAL,)):
        with mock.patch.object(controller.sys, 'argv', [str(SOURCE), *args]):
            controller.main()

    def sha(self, path):
        value = digest(path)
        if self.work.exists() and path in self.pins:
            self.clock += self.post_pin_duration
        return value

    def one_map(self, binary, deck, log, limit):
        assert (binary, deck, log) == (
            Path('/bin/sh'), self.launch, self.control / 'controller.log')
        assert 0 < limit <= 33000
        assert controller.os.environ['SPOT_MESH12_ONE_SHOT'] == '32400-600-120'
        self.events.append('one-map')
        self.clock += self.run_duration
        if self.run_error:
            raise self.run_error
        self.work.mkdir()
        members = []
        for name, receipt in self.receipts.items():
            if receipt is not None:
                text = receipt + '\n'
                if name == 'gate.log':
                    text += ''.join(line + '\n' for line in self.classifications)
                (self.work / name).write_text(text)
                members.append(name)
        (self.work / 'closed_axial.xsm').write_bytes(b'SYNTHETIC CLOSED/9 AXIAL')
        members.append('closed_axial.xsm')
        manifest(self.work, 'result.sha256', members)
        if self.mutate:
            self.mutate(self)

    def verify_manifest(self, command, *, cwd, check, stdout, timeout):
        assert command[:4] == ['shasum', '-a', '256', '-c']
        assert check and stdout == subprocess.DEVNULL and 0 < timeout <= 30
        self.verifications.append((cwd, command[4]))
        self.verify_timeouts.append(timeout)
        index = len(self.verifications) - 1
        duration = self.verify_durations[index] if index < len(self.verify_durations) else 0
        if duration > timeout:
            self.clock += timeout
            raise subprocess.TimeoutExpired(command, timeout)
        self.clock += duration
        for line in (cwd / command[4]).read_text().splitlines():
            expected, member = line.split()
            if digest(cwd / member) != expected:
                raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0)

    def status(self):
        return json.loads((self.control / 'run_status.json').read_text())


class ControllerTests(unittest.TestCase):
    def assert_failed(self, run, *, launched=True):
        status = run.status()
        self.assertEqual(status['classification'], 'FAILED_NO_AUTOMATIC_RETRY')
        self.assertEqual(status['automatic_retries'], 0)
        self.assertFalse(status['next_map_authorized'])
        self.assertEqual(run.bounded.call_count, int(launched))
        self.assertEqual(controller.os.environ.get('SPOT_MESH12_ONE_SHOT'), run.original_guard)
        if launched:
            run.awake.terminate.assert_called_once()
            run.awake.wait.assert_called_once_with(timeout=5)
        else:
            run.popen.assert_not_called()

    def test_no_or_wrong_approval_creates_no_state_and_no_process(self):
        for args in ((), ('--approved',), (APPROVAL, 'extra')):
            with self.subTest(args=args), FakeAttempt() as run:
                with self.assertRaises(SystemExit):
                    run.main(args)
                self.assertFalse(run.work.exists())
                self.assertFalse((run.control / 'run_status.json').exists())
                run.bounded.assert_not_called()
                run.subprocess.assert_not_called()
                run.popen.assert_not_called()

    def test_existing_attempt_or_state_preserves_evidence_without_launch(self):
        for condition in ('work', 'dangling-work-symlink', 'state'):
            with self.subTest(condition=condition), FakeAttempt() as run:
                evidence = run.control / 'run_status.json'
                if condition == 'work':
                    run.work.mkdir()
                    evidence = run.work / 'keep'
                elif condition == 'dangling-work-symlink':
                    run.work.symlink_to(run.control / 'nonexistent-target')
                else:
                    evidence.write_text('UNCHANGED PRIOR STATE')
                if condition != 'dangling-work-symlink':
                    evidence.write_text('UNCHANGED PRIOR STATE')
                with self.assertRaises(SystemExit):
                    run.main()
                if condition != 'dangling-work-symlink':
                    self.assertEqual(evidence.read_text(), 'UNCHANGED PRIOR STATE')
                else:
                    self.assertTrue(run.work.is_symlink())
                run.bounded.assert_not_called()
                run.subprocess.assert_not_called()
                run.popen.assert_not_called()

    def test_all_four_pins_are_checked_before_any_process(self):
        for index in range(4):
            for mutation in ('bytes', 'symlink'):
                with self.subTest(pin=index, mutation=mutation), FakeAttempt() as run:
                    path = list(run.pins)[index]
                    if mutation == 'bytes':
                        path.write_text('TAMPERED PIN')
                    else:
                        target = path.with_name(path.name + '.real')
                        path.rename(target)
                        path.symlink_to(target)
                    with self.assertRaisesRegex(RuntimeError, 'input identity changed'):
                        run.main()
                    self.assert_failed(run, launched=False)
                    run.subprocess.assert_not_called()
                    self.assertFalse(run.work.exists())

    def test_manifest_payload_tamper_prevents_runner(self):
        for label in ('parent', 'runtime'):
            with self.subTest(label=label), FakeAttempt() as run:
                (getattr(run, label) / 'payload').write_text('TAMPERED PAYLOAD')
                with self.assertRaises(subprocess.CalledProcessError):
                    run.main()
                self.assert_failed(run, launched=False)
                self.assertFalse(run.work.exists())

    def test_one_map_met_or_not_met_stays_pending_and_cannot_repeat(self):
        for classification in ('VALID_MET', 'VALID_NOT_MET'):
            with self.subTest(classification=classification), FakeAttempt() as run:
                run.classifications = ['CLASSIFICATION=' + classification]
                run.main()
                status = run.status()
                self.assertEqual(status['classification'], classification + '_PENDING_INDEPENDENT_REVIEW')
                self.assertFalse(status['next_map_authorized'])
                self.assertEqual(status['automatic_retries'], 0)
                self.assertTrue(status['input_identities_unchanged'])
                self.assertEqual(status['result_manifest_sha256'], digest(run.work / 'result.sha256'))
                self.assertEqual(run.events, ['one-map'])
                self.assertEqual(run.bounded.call_count, 1)
                self.assertEqual(run.subprocess.call_count, 5)
                self.assertEqual(run.before, {path: digest(path) for path in run.pins})
                self.assertEqual(controller.os.environ.get('SPOT_MESH12_ONE_SHOT'), run.original_guard)
                before_state = (run.control / 'run_status.json').read_bytes()
                with self.assertRaises(SystemExit):
                    run.main()
                self.assertEqual((run.control / 'run_status.json').read_bytes(), before_state)
                self.assertEqual(run.bounded.call_count, 1, 'same directory must never run twice')

    def test_changed_saved_inputs_or_result_bytes_fail_after_runner(self):
        for target in ('parent-payload', 'runtime-payload', 'parent-manifest',
                       'runtime-manifest', 'runner', 'launch', 'result'):
            with self.subTest(target=target), FakeAttempt() as run:
                def mutate(attempt):
                    paths = {
                        'parent-payload': attempt.parent / 'payload',
                        'runtime-payload': attempt.runtime / 'payload',
                        'parent-manifest': attempt.parent / 'result.sha256',
                        'runtime-manifest': attempt.runtime / 'runtime.sha256',
                        'runner': attempt.runner, 'launch': attempt.launch,
                        'result': attempt.work / 'closed_axial.xsm',
                    }
                    if target.endswith('-manifest'):
                        # Still individually verifiable, but no longer the pinned manifest.
                        paths[target].write_text(paths[target].read_text() * 2)
                    else:
                        paths[target].write_text('CHANGED DURING SYNTHETIC RUN')
                run.mutate = mutate
                with self.assertRaises((RuntimeError, subprocess.CalledProcessError)):
                    run.main()
                self.assert_failed(run)

    def test_required_receipts_reject_missing_duplicate_or_wrong_epoch(self):
        cases = [(name, kind) for name in MARKERS
                 for kind in ('missing-file', 'missing', 'duplicate')]
        cases += [('prepare.log', 'wrong-epoch'), ('close.log', 'wrong-epoch')]
        for name, kind in cases:
            with self.subTest(name=name, kind=kind), FakeAttempt() as run:
                if kind == 'missing-file':
                    run.receipts[name] = None
                elif kind == 'missing':
                    run.receipts[name] = 'INCOMPLETE RECEIPT'
                elif kind == 'duplicate':
                    run.receipts[name] = MARKERS[name] + '\n' + MARKERS[name]
                else:
                    run.receipts[name] = MARKERS[name].replace('CLOSED/8', 'CLOSED/10').replace('CLOSED/9', 'CLOSED/10')
                if kind == 'missing-file':
                    with self.assertRaises(FileNotFoundError):
                        run.main()
                else:
                    with self.assertRaisesRegex(RuntimeError, 'missing or ambiguous receipt'):
                        run.main()
                self.assert_failed(run)

    def test_gate_requires_exactly_one_recognized_classification(self):
        for lines in ([], ['CLASSIFICATION=VALID_MET'] * 2,
                      ['CLASSIFICATION=VALID_MET', 'CLASSIFICATION=VALID_NOT_MET'],
                      ['CLASSIFICATION=UNKNOWN']):
            with self.subTest(lines=lines), FakeAttempt() as run:
                run.classifications = lines
                with self.assertRaisesRegex(RuntimeError, 'convergence classification'):
                    run.main()
                self.assert_failed(run)

    def test_single_failed_runner_is_not_retried(self):
        for error in (RuntimeError('synthetic runner failed'), TimeoutError('synthetic map limit')):
            with self.subTest(error=error), FakeAttempt() as run:
                run.run_error = error
                with self.assertRaises(type(error)):
                    run.main()
                self.assert_failed(run)
                self.assertEqual(run.subprocess.call_count, 2, 'no post checks or continuation after failure')

    def test_post_checks_share_120_seconds_and_obey_total_33120(self):
        cases = (
            ('inside-post-budget', 100, 8, True),
            ('shared-post-exhausted', 100, 9, False),
            # A delayed cleanup return is not extra authorized solver time.
            ('overall-deadline-wins', 33020, 4, False),
        )
        for label, run_duration, hash_duration, succeeds in cases:
            with self.subTest(label=label), FakeAttempt() as run:
                self.assertEqual(controller.TOTAL_LIMIT, 33120)
                self.assertEqual(controller.POST_LIMIT, 120)
                run.run_duration = run_duration
                run.verify_durations = [0, 0, 29, 29, 29]
                run.post_pin_duration = hash_duration
                if succeeds:
                    run.main()
                    self.assertEqual(run.status()['elapsed_seconds'], 219)
                else:
                    with self.assertRaisesRegex(TimeoutError, 'shared deadline exhausted'):
                        run.main()
                    self.assert_failed(run)
                self.assertEqual(run.bounded.call_count, 1)
                self.assertEqual(run.bounded.call_args.args[3], 33000)


if __name__ == '__main__':
    unittest.main(verbosity=2)
