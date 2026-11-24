"""No processes or signals are created by these deterministic regression tests."""
import errno
import os
import signal
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import a1b2a3_host_reaping as target


class Clock:
    def __init__(self): self.now = 100.0
    def __call__(self): return self.now
    def sleep(self, duration):
        if duration < 0: raise AssertionError('negative sleep')
        self.now += duration


class ReapingTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.patches = [patch.object(target.os, 'getpid', return_value=100),
                        patch.object(target.os, 'getpgrp', return_value=100),
                        patch.object(target.os, 'getpgid', side_effect=lambda pid: pid),
                        patch.object(target.os, 'killpg'), patch.object(target.os, 'kill'),
                        patch.object(target.os, 'waitpid', return_value=(0, 0))]
        self.pid, self.pgrp, self.pgid, self.killpg, self.kill, self.waitpid = [p.start() for p in self.patches]
        self.addCleanup(lambda: [p.stop() for p in reversed(self.patches)])
        self.close = Mock()
        self.observe = Mock(return_value={'state': 'ABSENT'})

    def child(self, pid=201, role='native'):
        process = SimpleNamespace(pid=pid, returncode=None,
                                  poll=Mock(side_effect=AssertionError('Popen.poll forbidden')),
                                  wait=Mock(side_effect=AssertionError('Popen.wait forbidden')),
                                  kill=Mock(side_effect=AssertionError('Popen.kill forbidden')))
        return target.OwnedChild(process, role, clock=self.clock)

    def cleanup(self, native=None, watcher=None, **overrides):
        args = dict(deadline=self.clock()+2.0, close_pipe=self.close,
                    observe_group=self.observe, clock=self.clock, sleep=self.clock.sleep)
        args.update(overrides)
        return target.cleanup_owned(native, watcher, **args)

    def scripted(self, native, watcher=None, native_status=signal.SIGKILL, watcher_status=0):
        killed = set()
        self.killpg.side_effect = lambda pid, sig: killed.add(pid)
        self.kill.side_effect = lambda pid, sig: killed.add(pid)
        def wait(pid, flags):
            if pid in killed or (watcher is not None and pid == watcher.pid and self.close.called):
                return pid, int(watcher_status if watcher is not None and pid == watcher.pid else native_status)
            return 0, 0
        self.waitpid.side_effect = wait
        return killed

    def test_real_wait_status_preserves_nonzero_exit(self):
        child = self.child()
        self.waitpid.return_value = (child.pid, 7 << 8)
        result = child.poll()
        self.assertEqual(result['returncode'], 7)
        self.assertEqual(result['raw_status'], 7 << 8)
        self.assertTrue(result['exit_status_observed'])
        self.assertEqual(child.process.returncode, 7)

    def test_signal_status_is_negative_signal(self):
        child = self.child(); self.waitpid.return_value = (child.pid, int(signal.SIGKILL))
        self.assertEqual(child.poll()['returncode'], -signal.SIGKILL)

    def test_running_samples_do_not_accumulate_events(self):
        child = self.child()
        for _ in range(200): child.poll()
        self.assertEqual(child.running_samples, 200)
        self.assertEqual(child.events, [])

    def test_echild_is_unknown_and_not_fake_exit_zero(self):
        child = self.child(); self.waitpid.side_effect = ChildProcessError(errno.ECHILD, 'no child')
        result = child.poll(); child.poll()
        self.assertEqual(result['state'], 'UNKNOWN')
        self.assertIsNone(child.returncode)
        self.assertIsNone(child.process.returncode)
        self.assertFalse(child.ownership_valid)
        self.assertEqual(self.waitpid.call_count, 1)

    def test_poll_eperm_is_recorded_once_and_can_later_reap(self):
        child = self.child(); self.waitpid.side_effect = PermissionError(errno.EPERM, 'denied')
        for _ in range(20): child.poll()
        self.assertEqual(len(child.events), 1)
        self.waitpid.side_effect = None; self.waitpid.return_value = (child.pid, 0)
        self.assertEqual(child.poll()['returncode'], 0)
        self.assertEqual(len(child.events), 2)

    def test_poll_does_not_reap_twice(self):
        child = self.child(); self.waitpid.return_value = (child.pid, 0)
        child.poll(); child.poll()
        self.assertEqual(self.waitpid.call_count, 1)

    def test_nonterminal_status_is_not_exit_status(self):
        child = self.child(); self.waitpid.return_value = (child.pid, (signal.SIGSTOP << 8) | 0x7f)
        self.assertEqual(child.poll()['state'], 'ERROR')
        self.assertIsNone(child.returncode)

    def test_invalid_wait_pid_revokes_ownership(self):
        child = self.child(); self.waitpid.return_value = (999, 0)
        self.assertEqual(child.poll()['state'], 'UNKNOWN')
        self.assertFalse(child.ownership_valid)

    def test_constructor_retains_prepolled_or_foreign_group_without_signals(self):
        child = target.OwnedChild(SimpleNamespace(pid=201, returncode=0), 'native')
        self.assertEqual(child.state, 'UNKNOWN'); self.assertIsNone(child.returncode)
        self.assertFalse(child.ownership_valid)
        self.pgid.return_value = 999; self.pgid.side_effect = None
        child = self.child()
        self.assertFalse(child.ownership_valid)
        self.waitpid.return_value = (child.pid, 0)
        self.assertEqual(child.poll()['state'], 'REAPED')

    def test_initial_pgid_denial_retains_raw_wait_handle(self):
        self.pgid.side_effect = PermissionError(errno.EPERM, 'denied')
        child = self.child()
        self.assertFalse(child.ownership_valid)
        self.waitpid.return_value = (child.pid, int(signal.SIGKILL))
        report = self.cleanup(child)
        self.assertTrue(report['exit_status_observed']); self.assertEqual(child.returncode, -9)
        self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_constructor_refuses_owner_or_invalid_pid(self):
        for pid in (True, 0, 1, 100):
            with self.subTest(pid=pid), self.assertRaises(ValueError): self.child(pid)

    def test_normal_cleanup_reaps_both_without_killing_cooperative_watcher(self):
        native = self.child(); watcher = self.child(202, 'watcher'); self.scripted(native, watcher)
        report = self.cleanup(native, watcher)
        self.assertTrue(report['cleanup_complete'])
        self.assertTrue(report['exit_status_observed'])
        self.assertEqual(report['native']['returncode'], -9)
        self.assertEqual(report['watcher']['returncode'], 0)
        self.assertEqual(self.killpg.call_args_list[0].args, (201, signal.SIGKILL))
        self.assertEqual(self.killpg.call_count, 1)
        native.process.poll.assert_not_called(); native.process.wait.assert_not_called()

    def test_already_reaped_child_never_signalled(self):
        native = self.child(); self.waitpid.return_value = (native.pid, 0)
        report = self.cleanup(native)
        self.assertTrue(report['cleanup_complete']); self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_probe_eperm_does_not_prevent_signal_or_reap(self):
        native = self.child(); self.scripted(native)
        self.pgid.side_effect = PermissionError(errno.EPERM, 'probe denied')
        report = self.cleanup(native)
        self.assertTrue(report['cleanup_complete'])
        self.assertTrue(any(e['operation'] == 'getpgid' and e.get('errno') == errno.EPERM for e in report['issues']))
        self.killpg.assert_called_once()

    def test_signal_eperm_allows_direct_pid_fallback(self):
        native = self.child(); self.scripted(native)
        self.killpg.side_effect = PermissionError(errno.EPERM, 'group denied')
        report = self.cleanup(native)
        self.assertTrue(report['cleanup_complete']); self.kill.assert_called_once_with(201, signal.SIGKILL)
        self.assertTrue(any(e['operation'] == 'killpg' for e in report['issues']))

    def test_probe_and_signal_eperm_both_retained(self):
        native = self.child(); self.scripted(native)
        self.pgid.side_effect = PermissionError(errno.EPERM, 'probe denied')
        self.killpg.side_effect = PermissionError(errno.EPERM, 'signal denied')
        report = self.cleanup(native)
        self.assertTrue(report['cleanup_complete'])
        self.assertEqual({e['operation'] for e in report['issues']}, {'getpgid', 'killpg'})

    def test_wait_eperm_does_not_block_watcher_and_group_observation(self):
        native = self.child(); watcher = self.child(202, 'watcher')
        self.waitpid.side_effect = lambda pid, flags: (_ for _ in ()).throw(PermissionError(errno.EPERM, 'wait denied')) if pid == 201 else (202, 0)
        report = self.cleanup(native, watcher)
        self.assertFalse(report['cleanup_complete'])
        self.assertIsNone(report['native']['returncode'])
        self.assertEqual(report['watcher']['returncode'], 0)
        self.assertEqual(set(report['group_observations']), {'native', 'watcher'})
        self.assertLessEqual(report['elapsed_seconds'], 2.0 + 1e-9)

    def test_echild_prevents_all_signals_and_absence_does_not_make_exit_zero(self):
        native = self.child(); self.waitpid.side_effect = ChildProcessError(errno.ECHILD, 'status unavailable')
        report = self.cleanup(native)
        self.assertFalse(report['cleanup_complete']); self.assertIsNone(report['native']['returncode'])
        self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_probe_esrch_still_reaps(self):
        native = self.child(); calls = 0
        def wait(pid, flags):
            nonlocal calls
            calls += 1
            return (0, 0) if calls == 1 else (pid, int(signal.SIGKILL))
        self.waitpid.side_effect = wait
        self.pgid.side_effect = ProcessLookupError(errno.ESRCH, 'gone')
        report = self.cleanup(native)
        self.assertTrue(report['cleanup_complete']); self.killpg.assert_not_called()

    def test_signal_esrch_race_still_reaps(self):
        native = self.child(); gone = False
        def killpg(pid, sig):
            nonlocal gone
            gone = True
            raise ProcessLookupError(errno.ESRCH, 'gone')
        self.killpg.side_effect = killpg
        self.waitpid.side_effect = lambda pid, flags: (pid, 0) if gone else (0, 0)
        self.assertTrue(self.cleanup(native)['cleanup_complete'])
        self.kill.assert_not_called()

    def test_fallback_race_never_signals_reaped_pid(self):
        native = self.child(); calls = 0
        def wait(pid, flags):
            nonlocal calls
            calls += 1
            return (pid, 0) if calls >= 2 else (0, 0)
        self.waitpid.side_effect = wait
        self.killpg.side_effect = PermissionError(errno.EPERM, 'denied')
        self.assertTrue(self.cleanup(native)['cleanup_complete']); self.kill.assert_not_called()

    def test_foreign_group_revokes_signal_ownership(self):
        native = self.child(); self.pgid.side_effect = None; self.pgid.return_value = 999
        report = self.cleanup(native)
        self.assertFalse(report['cleanup_complete']); self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_foreign_owner_never_signalled(self):
        native = self.child(); self.pid.return_value = 300
        report = self.cleanup(native)
        self.assertFalse(report['cleanup_complete']); self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_wait_success_final_observation_denied_preserves_exitcode(self):
        native = self.child(); self.scripted(native)
        self.observe.side_effect = PermissionError(errno.EPERM, 'ps denied')
        report = self.cleanup(native)
        self.assertFalse(report['cleanup_complete']); self.assertEqual(report['native']['returncode'], -9)
        self.assertEqual(report['group_observations']['native']['state'], 'UNKNOWN')

    def test_close_pipe_failure_does_not_prevent_reaping(self):
        native = self.child(); watcher = self.child(202, 'watcher'); self.scripted(native, watcher)
        self.close.side_effect = PermissionError(errno.EPERM, 'pipe denied')
        report = self.cleanup(native, watcher)
        self.assertTrue(report['exit_status_observed'])
        self.assertTrue(any(e['operation'] == 'close_pipe' for e in report['issues']))

    def test_watcher_gets_grace_then_bounded_signal(self):
        watcher = self.child(202, 'watcher'); killed_at = []
        self.killpg.side_effect = lambda pid, sig: killed_at.append(self.clock())
        self.waitpid.side_effect = lambda pid, flags: (pid, int(signal.SIGKILL)) if killed_at else (0, 0)
        report = self.cleanup(watcher=watcher)
        self.assertTrue(report['cleanup_complete'])
        self.assertGreaterEqual(killed_at[0], 100.1)
        self.assertLessEqual(killed_at[0], 100.12)

    def test_watcher_nonzero_exit_preserved_separately(self):
        native = self.child(); watcher = self.child(202, 'watcher'); self.scripted(native, watcher, watcher_status=3 << 8)
        report = self.cleanup(native, watcher)
        self.assertTrue(report['cleanup_complete'])
        self.assertEqual(report['native']['returncode'], -9)
        self.assertEqual(report['watcher']['returncode'], 3)

    def test_shared_deadline_not_per_child_timeout(self):
        native = self.child(); watcher = self.child(202, 'watcher')
        self.killpg.side_effect = PermissionError(errno.EPERM, 'denied')
        self.kill.side_effect = PermissionError(errno.EPERM, 'denied')
        report = self.cleanup(native, watcher)
        self.assertFalse(report['cleanup_complete'])
        self.assertLessEqual(report['elapsed_seconds'], 2.0 + 1e-9)
        self.assertTrue(self.close.called)
        self.assertEqual(set(report['group_observations']), {'native', 'watcher'})

    def test_no_child_needs_no_signal_or_wait(self):
        report = self.cleanup()
        self.assertTrue(report['cleanup_complete']); self.assertFalse(report['exit_status_observed'])
        self.waitpid.assert_not_called(); self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_invalid_deadline_refused_without_signals(self):
        for deadline in (True, float('inf'), float('nan'), self.clock()+2.01):
            with self.subTest(deadline=deadline), self.assertRaises(ValueError): self.cleanup(deadline=deadline)
        self.killpg.assert_not_called()

    def test_invalid_observation_cannot_pass(self):
        native = self.child(); self.waitpid.return_value = (native.pid, 0)
        self.observe.return_value = {'state': 'NO_SUCH_STATE'}
        self.assertFalse(self.cleanup(native)['cleanup_complete'])

    def test_event_storage_bounded(self):
        native = self.child(); self.waitpid.side_effect = PermissionError(errno.EPERM, 'denied')
        for i in range(100): native.poll(stage='different_'+str(i))
        self.assertEqual(len(native.events), 64); self.assertEqual(native.events_dropped, 36)

    def test_foreign_group_still_allows_raw_reaping_without_signals(self):
        native = self.child(); calls = 0
        def wait(pid, flags):
            nonlocal calls
            calls += 1
            return (0, 0) if calls == 1 else (pid, 4 << 8)
        self.waitpid.side_effect = wait
        self.pgid.side_effect = None; self.pgid.return_value = 999
        report = self.cleanup(native)
        self.assertEqual(report['native']['returncode'], 4)
        self.killpg.assert_not_called(); self.kill.assert_not_called()

    def test_observation_overrun_cannot_pass(self):
        native = self.child(); self.waitpid.return_value = (native.pid, 0)
        def observe(pid):
            self.clock.sleep(2.1)
            return {'state': 'ABSENT'}
        report = self.cleanup(native, observe_group=observe)
        self.assertFalse(report['cleanup_complete']); self.assertTrue(report['deadline_exceeded'])

    def test_group_slots_do_not_collide_when_roles_match(self):
        native = self.child(); watcher = self.child(202, 'native')
        self.scripted(native, watcher)
        report = self.cleanup(native, watcher)
        self.assertEqual(set(report['group_observations']), {'native', 'watcher'})

    def test_boolean_or_negative_raw_wait_data_refused(self):
        for result in ((False, 0), (201, True), (201, -9)):
            with self.subTest(result=result):
                child = self.child(); self.waitpid.return_value = result
                self.assertEqual(child.poll()['state'], 'UNKNOWN')
                self.assertIsNone(child.returncode)

    def test_past_deadline_still_signals_reaps_and_closes_without_waiting(self):
        native = self.child(); watcher = self.child(202, 'watcher')
        self.scripted(native, watcher)
        sleep = Mock(side_effect=AssertionError('expired cleanup must not sleep'))
        report = self.cleanup(native, watcher, deadline=self.clock()-1, sleep=sleep)
        self.assertFalse(report['cleanup_complete'])
        self.assertTrue(report['deadline_exceeded'])
        self.assertTrue(report['exit_status_observed'])
        self.assertEqual(report['native']['returncode'], -9)
        self.assertEqual(report['watcher']['returncode'], 0)
        self.close.assert_called_once(); sleep.assert_not_called(); self.observe.assert_not_called()
        self.assertTrue(any(e.get('result') == 'ALREADY_REACHED_BEFORE_CLEANUP'
                            for e in report['issues']))

    def test_past_deadline_uncooperative_watcher_signalled_without_grace_sleep(self):
        watcher = self.child(202, 'watcher'); killed = set()
        self.killpg.side_effect = lambda pid, sig: killed.add(pid)
        self.waitpid.side_effect = lambda pid, flags: (pid, 9) if pid in killed else (0, 0)
        sleep = Mock(side_effect=AssertionError('no remaining budget'))
        report = self.cleanup(watcher=watcher, deadline=self.clock()-0.1, sleep=sleep)
        self.assertFalse(report['cleanup_complete'])
        self.assertTrue(report['exit_status_observed'])
        self.killpg.assert_called_once_with(202, signal.SIGKILL)
        sleep.assert_not_called(); self.observe.assert_not_called()

    def test_past_deadline_invalid_ownership_never_uses_pid_fallback(self):
        self.pgid.side_effect = PermissionError(errno.EPERM, 'initial ownership denied')
        native = self.child(); polls = 0
        def wait(pid, flags):
            nonlocal polls
            polls += 1
            return (0, 0) if polls == 1 else (pid, 0)
        self.waitpid.side_effect = wait
        report = self.cleanup(native, deadline=self.clock()-1)
        self.assertTrue(report['exit_status_observed'])
        self.assertFalse(report['cleanup_complete'])
        self.killpg.assert_not_called(); self.kill.assert_not_called()
        self.close.assert_called_once(); self.observe.assert_not_called()


if __name__ == '__main__':
    unittest.main()
