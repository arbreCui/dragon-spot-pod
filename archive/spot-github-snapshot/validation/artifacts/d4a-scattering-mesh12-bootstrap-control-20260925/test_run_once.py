#!/usr/bin/env python3
"""Synthetic controller tests: never launch transport or a Ganlib host.

All payloads and outputs are fake bytes in a temporary directory. The actual
controller's copying, hashes, status transitions and deadline handling run;
its bounded solver, subprocess.run and subprocess.Popen are always mocked.
These tests do not authorize or validate any physical calculation.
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
SPEC = importlib.util.spec_from_file_location('bootstrap_controller_tested', SOURCE)
controller = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controller)
APPROVAL = '--approved-32400-plus-60'
PAYLOADS = (
    'Dragon', 'SpotPlaneR64.c2m', 'SpotRefR64.c2m',
    'b2i_seal_bootstrap', 'basis_reference.xsm', 'd4a_refresh_r64.x2m',
    'd4a_seed_axial.xsm', 'd4a_seed_snapshots.xsm', 'd4a_snapshots.xsm',
    'initial_axial_macrolib.xsm', 'initial_axial_track.xsm',
    'initial_radial_track.bin', 'prepare_r64_next_projected',
    'route_contract.xsm', 'run_bounded_dragon.py',
)
MARKERS = {
    'b2i_seal_bootstrap': 'SPOT-R64 B2I BOOTSTRAP COMMITTED CLOSED/0',
    'prepare_r64_next_projected': 'SPOT-R64 B2J CLOSED/0 -> PROJECTED/1',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FakeAttempt:
    def __enter__(self):
        self.stack = ExitStack()
        root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.prepared, self.work = root / 'prepared', root / 'never-real-work'
        self.prepared.mkdir()
        for name in PAYLOADS:
            (self.prepared / name).write_text('SYNTHETIC INPUT ONLY: ' + name)
        manifest = self.prepared / 'prepared_inputs.sha256'
        manifest.write_text(''.join(
            f'{digest(self.prepared / name)}  {name}\n' for name in PAYLOADS))
        self.before = {p.name: digest(p) for p in self.prepared.iterdir()}
        self.clock = 100.0
        self.events, self.host_timeouts = [], []
        self.planes = ['1', '2', '3']
        self.radial_extra = ''
        self.radial_error = None
        self.host_durations = [0.0, 0.0]
        self.host_marker_override = {}
        self.mutate = None
        self.skip_output = None
        self.awake = mock.Mock()
        self.awake.poll.return_value = None
        self.awake.wait.return_value = 0
        self.stack.enter_context(mock.patch.multiple(
            controller, CONTROL=root / 'control', PREPARED=self.prepared,
            WORK=self.work, PREPARED_SHA=digest(manifest)))
        self.stack.enter_context(mock.patch.object(
            controller.time, 'monotonic', side_effect=lambda: self.clock))
        self.solver = self.stack.enter_context(mock.patch.object(
            controller, 'bounded_run', side_effect=self.radial))
        self.host = self.stack.enter_context(mock.patch.object(
            controller.subprocess, 'run', side_effect=self.run_host))
        self.popen = self.stack.enter_context(mock.patch.object(
            controller.subprocess, 'Popen', return_value=self.awake))
        self.stack.enter_context(mock.patch.dict(controller.os.environ, {}))
        self.stack.enter_context(redirect_stdout(io.StringIO()))
        return self

    def __exit__(self, *args):
        return self.stack.__exit__(*args)

    def main(self, args=(APPROVAL,)):
        with mock.patch.object(controller.sys, 'argv', [str(SOURCE), *args]):
            controller.main()

    def output(self, name):
        if name != self.skip_output:
            (self.work / name).write_text('SYNTHETIC OUTPUT ONLY: ' + name)

    def radial(self, binary, deck, log, limit):
        assert (binary, deck, log, limit) == (
            self.work / 'Dragon', self.work / 'd4a_refresh_r64.x2m',
            self.work / 'radial.log', 32400)
        self.events.append('radial')
        self.clock += 100.0
        if self.radial_error:
            raise self.radial_error
        log.write_text(''.join(
            f'>|SPOT-REFRESH-R64-RESULT {p}\n' for p in self.planes)
            + '>|D4A-R64-REFRESH-COMPLETE\n'
            + 'normal end of execution for dragon\n' + self.radial_extra)
        self.output('d4a_refreshed_snapshots.xsm')
        if self.mutate:
            self.mutate(self, 'radial')

    def run_host(self, command, *, cwd, stdout, stderr, check, timeout):
        name = Path(command[0]).name
        assert name in MARKERS, 'no other executable may be invoked'
        assert command[0] == str(self.work / name)
        assert cwd == self.work and check and stderr == subprocess.STDOUT
        self.events.append(name)
        self.host_timeouts.append(timeout)
        duration = self.host_durations[len(self.host_timeouts) - 1]
        if duration > timeout:
            self.clock += timeout
            raise subprocess.TimeoutExpired(command, timeout)
        self.clock += duration
        stdout.write(self.host_marker_override.get(name, MARKERS[name]) + '\n')
        if name == 'b2i_seal_bootstrap':
            self.output('closed_axial.xsm')
            self.output('closed_snapshots.xsm')
        else:
            self.output('projected_check_only.xsm')
        if self.mutate:
            self.mutate(self, name)
        return subprocess.CompletedProcess(command, 0)

    def status(self):
        return json.loads((self.work / 'run_status.json').read_text())


class ControllerTests(unittest.TestCase):
    def assert_failed(self, run):
        status = run.status()
        self.assertEqual(status['classification'], 'FAILED_NO_AUTOMATIC_RETRY')
        self.assertEqual(status['automatic_retries'], 0)
        self.assertFalse(status['next_picard_map_authorized'])
        self.assertFalse((run.work / 'result.sha256').exists())
        self.assertEqual(run.solver.call_count, 1)
        run.awake.terminate.assert_called_once()

    def test_approval_and_preflight_reject_before_work_creation(self):
        for condition in ('no-approval', 'wrong-approval', 'existing-work',
                          'manifest-tamper', 'payload-tamper'):
            with self.subTest(condition=condition), FakeAttempt() as run:
                args = (APPROVAL,)
                if condition == 'no-approval':
                    args = ()
                elif condition == 'wrong-approval':
                    args = ('--approved',)
                elif condition == 'existing-work':
                    run.work.mkdir()
                    (run.work / 'keep-evidence').write_text('unchanged')
                elif condition == 'manifest-tamper':
                    with (run.prepared / 'prepared_inputs.sha256').open('a') as out:
                        out.write('\n')
                else:
                    (run.prepared / 'route_contract.xsm').write_text('changed')
                with self.assertRaises(SystemExit):
                    run.main(args)
                self.assertEqual(run.events, [])
                run.popen.assert_not_called()
                if condition == 'existing-work':
                    self.assertEqual([p.name for p in run.work.iterdir()], ['keep-evidence'])
                    self.assertEqual((run.work / 'keep-evidence').read_text(), 'unchanged')
                else:
                    self.assertFalse(run.work.exists())

    def test_one_radial_then_seal_then_projection_not_a_coupled_map(self):
        with FakeAttempt() as run:
            run.main()
            self.assertEqual(run.events, ['radial', *MARKERS])
            self.assertEqual(run.solver.call_count, 1)
            self.assertEqual(run.host.call_count, 2)
            self.assertEqual(run.host_timeouts, [60.0, 60.0])
            self.assertEqual(run.status()['classification'],
                             'CLOSED0_SEALED_PROJECTABLE_NOT_FIXED_POINT')
            self.assertFalse(run.status()['next_picard_map_authorized'])
            self.assertEqual(run.status()['automatic_retries'], 0)
            self.assertTrue(run.status()['input_identities_unchanged'])
            self.assertEqual(run.before, {p.name: digest(p) for p in run.prepared.iterdir()})
            self.assertFalse(controller.os.path.samefile(
                run.prepared / 'Dragon', run.work / 'Dragon'))
            for line in (run.work / 'result.sha256').read_text().splitlines():
                expected, name = line.split()
                self.assertEqual(digest(run.work / name), expected)
            with self.assertRaises(SystemExit):
                run.main()
            self.assertEqual(run.solver.call_count, 1, 'no automatic or explicit same-dir retry')

    def test_failed_or_incomplete_radial_never_seals(self):
        cases = ('solver-failure', 'missing-plane', 'duplicate-plane',
                 'out-of-order', 'fatal-marker')
        for condition in cases:
            with self.subTest(condition=condition), FakeAttempt() as run:
                if condition == 'solver-failure':
                    run.radial_error = RuntimeError('fake radial failure')
                elif condition == 'missing-plane':
                    run.planes = ['1', '2']
                elif condition == 'duplicate-plane':
                    run.planes = ['1', '2', '2', '3']
                elif condition == 'out-of-order':
                    run.planes = ['2', '1', '3']
                else:
                    run.radial_extra = 'CONVERGENCE NOT REACHED\n'
                with self.assertRaises(RuntimeError):
                    run.main()
                self.assertEqual(run.events, ['radial'])
                self.assert_failed(run)

    def test_hosts_share_one_sixty_second_budget(self):
        for durations, succeeds in (([40, 15], True), ([40, 21], False), ([60, 0], False)):
            with self.subTest(durations=durations), FakeAttempt() as run:
                run.host_durations = durations
                if succeeds:
                    run.main()
                    self.assertEqual(run.status()['post_elapsed_seconds'], 55)
                else:
                    with self.assertRaises((TimeoutError, subprocess.TimeoutExpired)):
                        run.main()
                    self.assert_failed(run)
                self.assertEqual(run.host_timeouts[0], 60.0)
                if durations[0] < 60:
                    self.assertEqual(run.host_timeouts[1], 20.0)
                else:
                    self.assertEqual(run.host.call_count, 1)

    def test_missing_or_duplicate_host_markers_are_refused(self):
        for name in MARKERS:
            for marker in ('wrong success text', MARKERS[name] + '\n' + MARKERS[name]):
                with self.subTest(host=name, marker=marker), FakeAttempt() as run:
                    run.host_marker_override[name] = marker
                    with self.assertRaisesRegex(RuntimeError, 'host success marker'):
                        run.main()
                    self.assert_failed(run)
                    self.assertEqual(run.host.call_count, 1 if name == 'b2i_seal_bootstrap' else 2)

    def test_changed_prepared_or_private_inputs_cannot_be_accepted(self):
        for target in ('prepared', 'work'):
            for name in ('route_contract.xsm', 'prepared_inputs.sha256'):
                with self.subTest(target=target, name=name), FakeAttempt() as run:
                    def mutate(attempt, stage):
                        if stage == 'radial':
                            actual_name = ('input_manifest.sha256'
                                if target == 'work' and name == 'prepared_inputs.sha256' else name)
                            (getattr(attempt, target) / actual_name).write_text('changed in fake solve')
                    run.mutate = mutate
                    with self.assertRaisesRegex(RuntimeError, 'input.*changed'):
                        run.main()
                    self.assert_failed(run)

    def test_required_outputs_must_exist(self):
        for name in ('d4a_refreshed_snapshots.xsm', 'closed_axial.xsm',
                     'closed_snapshots.xsm', 'projected_check_only.xsm'):
            with self.subTest(name=name), FakeAttempt() as run:
                run.skip_output = name
                with self.assertRaisesRegex(RuntimeError, 'missing required bootstrap output'):
                    run.main()
                self.assert_failed(run)


if __name__ == '__main__':
    unittest.main(verbosity=2)
