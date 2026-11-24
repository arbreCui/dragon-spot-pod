"""Pure scripted kernel/timing cases. No process, actual sleep or disk fixture."""
from copy import deepcopy
import errno
import unittest
import process_pending_observer as m
import test_process_frontier_observer as inherited

row, raw = inherited.row, inherited.raw


class Fixture(inherited.Fixture):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sleep_actions = []
        self.backend = m.Backend(self.check, api=self.api, kill0=self.kill,
            clock=self.clock, uid=501, ruid=501, sleep=self.sleep)

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.stamp += seconds
        if self.sleep_actions:
            action = self.sleep_actions.pop(0)
            if callable(action): action = action()
            if isinstance(action, BaseException): raise action


def settlement_fixture(*, pid=102, rss=1024):
    rows = {100:row(100, 1, 100), 101:row(101, 100, 101), pid:row(pid, 101, 101, rss)}
    f = Fixture(rows)
    f.api.tasks[pid] = [rows[pid], OSError(errno.ESRCH, 'waiting for parent reap')]
    f.kill_scripts[pid] = [None, f.disappear(pid)]
    return f


class PendingTests(unittest.TestCase):
    def test_stable_path_preserves_original_closures_and_zero_new_activity(self):
        f = Fixture(); value = f.snapshot()
        self.assertEqual(value['rows'], [(100,1,100,1), (101,100,101,1), (102,101,101,1)])
        self.assertEqual(value['pending_protocol'], m.PENDING_PROTOCOL)
        self.assertEqual(value['pending_rechecks'], [])
        self.assertEqual({k:value['metrics'][k] for k in m.PENDING_METRICS},
            dict(pending_yield_requests=0, pending_second_checks=0, pending_settled_exits=0,
                 pending_requested_yield_seconds=0., pending_observed_yield_seconds=0))
        self.assertEqual(f.kill_calls, []); self.assertEqual(f.sleeps, [])
        self.assertTrue(value['two_complete_closures_verified'])
        self.assertTrue(value['final_identity_membership_verified'])
        self.assertFalse(value['execution_admitted'] or value['child_process_started'])
        self.assertFalse(value['group_cleanup_modified'])
        self.assertEqual((m.MAX_BATCHES, m.MAX_EVENTS, m.MAX_EVIDENCE_BYTES, m.RSS_LIMIT),
                         (3, 16, 65536, 512*2**20))
        self.assertNotIn('pending_protocol', m.parent.POLICY)

    def test_one_actual_postyield_absence_restarts_whole_pass_in_same_batch(self):
        f = settlement_fixture(); value = f.snapshot()
        self.assertEqual(f.kill_calls, [102,102]); self.assertEqual(f.sleeps, [.002])
        event = value['exit_boundary_evidence'][0]; record = value['pending_rechecks'][0]
        self.assertEqual(event['kill0'], [{'state':'EXISTS','errno':None},
                                         {'state':'ABSENT','errno':errno.ESRCH}])
        self.assertEqual((event['decision'], event['batch']), ('CONFIRMED_GONE', 1))
        self.assertEqual(record['outcome'], 'CONFIRMED_GONE')
        self.assertTrue(record['sleep_completed'])
        self.assertLessEqual(record['sleep_started_monotonic'], record['sleep_finished_monotonic'])
        self.assertLessEqual(record['sleep_finished_monotonic'], record['check_started_monotonic'])
        self.assertEqual(value['metrics']['batches'], 1)
        self.assertEqual(value['metrics']['confirmed_exit_repairs'], 1)
        self.assertEqual(value['metrics']['pending_settled_exits'], 1)
        self.assertEqual(value['metrics']['exit_boundary_yield_seconds'], .002)
        self.assertEqual(value['repair_records'],
            [dict(event_seq=1,batch=1,pid=102,restart_from='first_closure')])
        # ESRCH arose during second closure. Both closures are freshly repeated.
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)), 4)
        self.assertEqual([r[0] for r in value['rows']], [100,101])
        self.assertEqual([r[0] for r in value['charged_rss_rows']], [100,101,102])

    def test_saved1844_1846_hypothesis_can_settle_without_reclassifying_saved_failure(self):
        # A counterfactual scripted timing hypothesis; it does not assert that
        # either real failed-build PID was absent at an unperformed syscall.
        rows = {100:row(100,1,100), 101:row(101,100,101),
                1844:row(1844,101,101,4097), 1846:row(1846,101,101,8193)}
        f = Fixture(rows)
        for pid in (1844,1846):
            f.api.tasks[pid] = [rows[pid], OSError(errno.ESRCH,'held then reaped')]
            f.kill_scripts[pid] = [None, f.disappear(pid)]
        value = f.snapshot()
        self.assertEqual([(e['pid'],e['batch']) for e in value['exit_boundary_evidence']],
                         [(1844,1),(1846,1)])
        self.assertEqual(f.sleeps, [.002,.002])
        self.assertEqual(f.kill_calls, [1844,1844,1846,1846])
        self.assertEqual(value['metrics']['pending_settled_exits'], 2)
        self.assertEqual(value['metrics']['exit_boundary_yield_seconds'], .004)
        self.assertEqual(value['metrics']['instability_retries'], 0)
        self.assertEqual(value['rss_bytes'], (1+1+5+9)*1024)

    def test_persistent_pending_keeps_three_batches_and_only_two_sleeps_checks(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'still held')]*3
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        value = caught.exception.observation_evidence
        self.assertEqual(value['metrics']['batches'], 3)
        self.assertEqual(value['metrics']['instability_retries'], 3)
        self.assertEqual(value['metrics']['pending_yield_requests'], 2)
        self.assertEqual(value['metrics']['pending_second_checks'], 2)
        self.assertEqual(value['metrics']['pending_settled_exits'], 0)
        self.assertEqual(f.sleeps, [.002,.002]); self.assertEqual(f.kill_calls, [102]*5)
        self.assertEqual([len(e['kill0']) for e in value['exit_boundary_evidence']], [2,2,1])
        self.assertEqual([r['batch'] for r in value['pending_rechecks']], [1,2])
        self.assertEqual(value['pending_pids'], [102]); self.assertFalse(value['complete'])

    def test_third_batch_does_not_consume_queued_absence_probe(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'held')]*3
        f.kill_scripts[102] = [None]*5 + [f.disappear(102)]
        with self.assertRaises(m.Refusal): f.snapshot()
        self.assertEqual(len(f.kill_scripts[102]), 1)
        self.assertIn(102, f.api.rows); self.assertEqual(f.sleeps, [.002,.002])

    def test_first_probe_absence_needs_no_yield_or_second_probe(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'gone')]
        f.kill_scripts[102] = [f.disappear(102)]
        value = f.snapshot()
        self.assertEqual(f.sleeps, []); self.assertEqual(f.kill_calls, [102])
        self.assertEqual(value['pending_rechecks'], [])
        self.assertEqual(value['metrics']['confirmed_exit_repairs'], 1)
        self.assertEqual(value['metrics']['pending_settled_exits'], 0)

    def test_still_exists_then_readable_does_not_forge_exit_credit(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'transient')]
        value = f.snapshot()
        self.assertEqual(value['metrics']['batches'], 2)
        self.assertEqual(value['metrics']['pending_settled_exits'], 0)
        self.assertEqual(value['pending_rechecks'][0]['outcome'], 'PENDING_RESCAN')
        self.assertEqual(value['exit_boundary_evidence'][0]['resolution']['kind'], 'READABLE_TASK')
        self.assertEqual(value['metrics']['exit_boundary_yield_seconds'], .002)
        self.assertIn(102, [r[0] for r in value['rows']])

    def test_settled_exit_still_checks_fresh_group_and_final_task(self):
        for failure_point in ('group','final'):
            f = settlement_fixture()
            if failure_point == 'group':
                f.api.lists[(m.old.PGRP_ONLY,101)] = [[101,102],[101,102],OSError(errno.EPERM,'denied')]
            else:
                f.api.tasks[101] = [row(101,100,101)]*4 + [OSError(errno.EIO,'short final task')]
            with self.subTest(point=failure_point), self.assertRaises(m.Refusal) as caught: f.snapshot()
            value = caught.exception.observation_evidence
            self.assertEqual(value['metrics']['pending_settled_exits'], 1)
            self.assertFalse(value['complete'])

    def test_second_kill_permission_error_is_preserved_and_refused(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'held')]
        f.kill_scripts[102] = [None, OSError(errno.EPERM,'denied')]
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        value = caught.exception.observation_evidence; event = value['exit_boundary_evidence'][0]
        self.assertEqual(event['decision'], 'REFUSED')
        self.assertEqual(event['kill0'][1], {'state':'ERROR','errno':errno.EPERM})
        self.assertEqual(value['pending_rechecks'][0]['check_result'], event['kill0'][1])
        self.assertEqual(value['pending_rechecks'][0]['outcome'], 'REFUSED')
        self.assertEqual(value['metrics']['pending_second_checks'], 1)
        self.assertEqual(value['metrics']['pending_settled_exits'], 0)
        self.assertEqual(f.sleeps, [.002])

    def test_first_kill_permission_and_non_esrch_do_not_yield(self):
        for failure in ('first-kill', 'task-denied', 'task-short'):
            f = Fixture()
            f.api.tasks[102] = [OSError(errno.ESRCH if failure=='first-kill' else
                                       errno.EPERM if failure=='task-denied' else errno.EIO, failure)]
            f.kill_scripts[102] = [OSError(errno.EPERM,'denied')]
            with self.subTest(failure=failure), self.assertRaises(m.Refusal): f.snapshot()
            self.assertEqual(f.sleeps, [])

    def test_pid_reuse_after_pending_or_confirmed_absence_is_never_accepted(self):
        f = Fixture(); initial = row(102,101,101)
        f.api.tasks[102] = [initial, OSError(errno.ESRCH,'held'), row(102,101,101,start=999)]
        with self.assertRaisesRegex(m.Refusal,'identity reused'): f.snapshot()
        f = settlement_fixture()
        def absent_then_reused():
            f.api.rows[102] = row(102,101,101,start=999)
            return OSError(errno.ESRCH,'absent at this one check')
        f.kill_scripts[102] = [None, absent_then_reused]
        with self.assertRaisesRegex(m.Refusal,'identity reused'): f.snapshot()

    def test_direct_child_uses_original_raw_wait_without_settlement_probe(self):
        f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'direct held')]
        value = f.snapshot()
        self.assertEqual(f.kill_calls, [101]); self.assertEqual(f.sleeps, [.002])
        self.assertEqual(value['pending_rechecks'], [])
        self.assertEqual(value['metrics']['pending_yield_requests'], 0)
        self.assertEqual(value['metrics']['exit_boundary_yield_seconds'], .002)
        self.assertEqual(value['exit_boundary_evidence'][0]['raw_exit'], raw(101))

    def test_absent_direct_child_without_raw_reap_still_refuses(self):
        f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'gone')]
        f.kill_scripts[101] = [OSError(errno.ESRCH,'absent')]
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        self.assertEqual(caught.exception.observation_evidence['pending_rechecks'], [])
        self.assertEqual(f.sleeps, [])

    def test_owner_and_group_esrch_are_never_settled(self):
        for kind in ('owner','group'):
            f = Fixture()
            if kind == 'owner': f.api.tasks[100] = [OSError(errno.ESRCH,'owner')]
            else: f.api.lists[(m.old.PGRP_ONLY,101)] = [OSError(errno.ESRCH,'group')]
            with self.subTest(kind=kind), self.assertRaises(m.Refusal) as caught: f.snapshot()
            self.assertEqual(caught.exception.observation_evidence['pending_rechecks'], [])
            self.assertEqual(f.sleeps, []); self.assertEqual(f.kill_calls, [])

    def test_prior_rss_remains_charged_after_settlement(self):
        f = settlement_fixture(rss=128*2**20+1); value = f.snapshot()
        self.assertEqual(value['rss_bytes'], 128*2**20+3072)
        self.assertEqual(value['current_rows_rss_bytes'], 2048)
        self.assertFalse(value['observed_identities']['102']['current'])
        self.assertTrue(value['observed_identities']['102']['disappearance_independently_confirmed'])

    def test_rss_equality_refuses_before_any_settlement(self):
        f = settlement_fixture(rss=512*2**20-2048)
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        self.assertEqual(caught.exception.observation_evidence['partial_observed']['rss_bytes'], 512*2**20)
        self.assertEqual(f.sleeps, []); self.assertEqual(f.kill_calls, [])

    def test_sleep_exception_keeps_request_and_duration_but_no_probe(self):
        f = settlement_fixture(); f.sleep_actions = [TimeoutError('owner clock during yield')]
        with self.assertRaises(TimeoutError) as caught: f.snapshot()
        value = caught.exception.observation_evidence; record = value['pending_rechecks'][0]
        self.assertFalse(record['sleep_completed']); self.assertIsNone(record['check_started_monotonic'])
        self.assertEqual(record['outcome'], 'REFUSED')
        self.assertEqual(value['metrics']['pending_yield_requests'], 1)
        self.assertEqual(value['metrics']['pending_second_checks'], 0)
        self.assertGreater(value['metrics']['pending_observed_yield_seconds'], 0)
        self.assertEqual(f.kill_calls, [102])

    def test_original_check_after_sleep_prevents_second_syscall(self):
        f = settlement_fixture()
        def check():
            f.checks += 1
            if f.sleeps: raise TimeoutError('original shared deadline')
        f.backend.check = check
        with self.assertRaises(TimeoutError) as caught: f.snapshot()
        value = caught.exception.observation_evidence; record = value['pending_rechecks'][0]
        self.assertTrue(record['sleep_completed']); self.assertIsNone(record['check_started_monotonic'])
        self.assertEqual(record['outcome'], 'REFUSED'); self.assertEqual(f.kill_calls, [102])

    def test_pre_sleep_clock_refusal_records_no_actual_yield(self):
        f = settlement_fixture()
        def check():
            if f.backend.pending_rechecks: raise TimeoutError('deadline before sleep')
        f.backend.check = check
        with self.assertRaises(TimeoutError) as caught: f.snapshot()
        record = caught.exception.observation_evidence['pending_rechecks'][0]
        self.assertIsNone(record['sleep_started_monotonic']); self.assertFalse(record['sleep_completed'])
        self.assertEqual(f.sleeps, []); self.assertEqual(f.kill_calls, [102])

    def test_pending_rechecks_share_original_event_count_limit(self):
        rows = {100:row(100,1,100),101:row(101,100,101)}
        rows.update({pid:row(pid,101,101) for pid in range(102,119)})
        f = Fixture(rows)
        for pid in range(102,119):
            f.api.tasks[pid] = [OSError(errno.ESRCH,'will settle')]
            f.kill_scripts[pid] = [None,f.disappear(pid)]
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        value = caught.exception.observation_evidence
        self.assertLessEqual(value['metrics']['pending_settled_exits'], 16)
        self.assertLessEqual(len(f.sleeps), 16)
        self.assertLessEqual(len(m.canonical(value)), 65536)
        self.assertFalse(value['complete'])

    def test_capacity_refusal_retains_pending_counts_and_conservative_rss(self):
        f = settlement_fixture(rss=32*2**20)
        # A second unresolved PID makes the original topology failure message
        # large; this tests real error serialization without any disk fixture.
        f.api.rows[103] = row(103,101,101)
        f.api.tasks[103] = [OSError(errno.ESRCH,'held')]
        original = f.backend._event
        def large(*args, **kwargs):
            event = original(*args, **kwargs); event['reason'] = 'x'*70000
            return event
        f.backend._event = large
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        value = caught.exception.observation_evidence
        self.assertEqual(value['status'], 'REFUSED_EVIDENCE_CAPACITY')
        self.assertFalse(value['pending_rechecks_complete'])
        self.assertGreater(value['pending_rechecks_count'], 0)
        self.assertEqual(len(value['pending_rechecks_sha256']), 64)
        self.assertGreater(value['partial_observed']['rss_bytes'], 0)
        self.assertFalse(value['partial_observed']['current_scope_complete'])
        self.assertLessEqual(len(m.canonical(value)), 65536)

    def test_payload_contains_fifth_stream_and_preserves_parent_protocol(self):
        f = settlement_fixture(); value = f.snapshot()
        payload = f.backend._payload()
        self.assertEqual(set(payload), {'exit_boundary_evidence','repair_records','topology_evidence',
                                       'topology_repair_records','pending_rechecks'})
        self.assertEqual(value['frontier_protocol'], m.parent.SCHEMA)
        self.assertEqual(value['pending_rechecks'], payload['pending_rechecks'])
        self.assertEqual(value['metrics']['pending_second_checks'], 1)
        self.assertEqual(value['metrics']['kill0_checks'], 2)


if __name__ == '__main__': unittest.main()
