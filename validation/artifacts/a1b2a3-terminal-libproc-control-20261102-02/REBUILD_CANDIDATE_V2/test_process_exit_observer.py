"""Pure memory-only exit-boundary tests; no process, filesystem fixture or sleep."""
import copy
import errno
import unittest
from unittest.mock import patch
import process_exit_observer as m


def row(pid, ppid, pgid, rss=1024, start=None):
    return dict(pid=pid, ppid=ppid, pgid=pgid, uid=501, ruid=501,
                start_sec=pid if start is None else start, start_usec=7,
                resident_bytes=rss)


def raw(pid=101, reaped=False):
    return dict(pid=pid, state='REAPED' if reaped else 'RUNNING', reaped=reaped,
                exit_status_observed=reaped, raw_status=0 if reaped else None,
                returncode=0 if reaped else None)


class Api:
    def __init__(self):
        self.rows = {100:row(100, 1, 100), 101:row(101, 100, 101), 102:row(102, 101, 101)}
        self.tasks = {}; self.lists = {}; self.calls = []

    def _take(self, scripts, key, default):
        sequence = scripts.get(key, [])
        value = sequence.pop(0) if sequence else default
        if callable(value): value = value()
        if isinstance(value, BaseException): raise value
        return copy.deepcopy(value)

    def task_info(self, pid):
        self.calls.append(('task', pid))
        return self._take(self.tasks, pid, self.rows.get(pid, OSError(errno.ESRCH, 'gone')))

    def list_ids(self, kind, argument):
        self.calls.append(('list', kind, argument))
        field = 'ppid' if kind == m.old.PPID_ONLY else 'pgid'
        found = sorted(pid for pid, value in self.rows.items() if value[field] == argument)
        return self._take(self.lists, (kind, argument), found)


class Fixture:
    def __init__(self):
        self.api = Api(); self.kill_scripts = {}; self.kill_calls = []
        self.sleeps = []; self.checks = 0; self.stamp = 1000.
        self.backend = m.Backend(self.check, api=self.api, kill0=self.kill,
            clock=self.clock, uid=501, ruid=501, sleep=self.sleeps.append)

    def check(self): self.checks += 1

    def clock(self):
        self.stamp += .00001
        return self.stamp

    def kill(self, pid):
        self.kill_calls.append(pid)
        script = self.kill_scripts.get(pid, [])
        value = script.pop(0) if script else None
        if callable(value): value = value()
        if isinstance(value, BaseException): raise value

    def snapshot(self, direct=101, gone=None):
        return self.backend.snapshot(100, 101, direct, gone or (lambda pid:raw(pid)))


class ExitBoundaryTests(unittest.TestCase):
    def test_stable_uses_frozen_closure_and_no_retry(self):
        f = Fixture(); result = f.snapshot()
        self.assertEqual(result['rows'], [(100,1,100,1),(101,100,101,1),(102,101,101,1)])
        self.assertEqual(result['exit_boundary_evidence'], [])
        self.assertEqual(result['metrics']['exit_boundary_events'], 0)
        self.assertEqual(result['retries'], 0)
        self.assertEqual(f.sleeps, [])
        self.assertEqual(m.MAX_BATCHES, 3)

    def test_transient_existing_descendant_recovers_complete_task(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH, 'transition')]
        result = f.snapshot(); event, = result['exit_boundary_evidence']
        self.assertEqual(result['retries'], 1)
        self.assertEqual(event['operation'], dict(api='task_info',kind=None))
        self.assertEqual(event['kill0'], [dict(state='EXISTS',errno=None)])
        self.assertEqual(event['decision'], 'PENDING_RESCAN')
        self.assertEqual(event['resolution']['kind'], 'READABLE_TASK')
        self.assertEqual(f.sleeps, [.002])
        self.assertEqual(m.validate_exit_boundary_evidence([event]), [event])
        self.assertTrue(result['two_complete_closures_verified'])
        self.assertTrue(result['final_identity_membership_verified'])
        self.assertEqual(result['metrics']['exit_boundary_pending_rescans'], 1)

    def test_pending_pid_cannot_disappear_from_enumeration_without_absence_proof(self):
        f = Fixture()
        def vanish_from_lists():
            del f.api.rows[102]
            return OSError(errno.ESRCH, 'still exists but no task')
        f.api.tasks[102] = [vanish_from_lists]
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        proof = caught.exception.observation_evidence
        self.assertEqual(proof['pending_pids'], [102])
        self.assertEqual(len(proof['exit_boundary_evidence']), 3)
        self.assertEqual(proof['metrics']['batches'], 3)
        self.assertEqual(f.sleeps, [.002,.002])
        self.assertEqual(f.kill_calls, [102,102,102])
        self.assertTrue(all(x['resolution'] is None for x in proof['exit_boundary_evidence']))

    def test_pending_disappearance_requires_independent_esrch_and_fresh_closures(self):
        f = Fixture()
        def disappear():
            del f.api.rows[102]
            return OSError(errno.ESRCH, 'exit')
        f.api.tasks[102] = [OSError(errno.ESRCH, 'transition'), disappear]
        f.kill_scripts[102] = [None, OSError(errno.ESRCH, 'absent')]
        result = f.snapshot(); first, second = result['exit_boundary_evidence']
        self.assertEqual(result['retries'], 2)
        self.assertEqual(first['resolution']['kind'], 'CONFIRMED_GONE')
        self.assertEqual(second['decision'], 'CONFIRMED_GONE')
        self.assertEqual(result['confirmed_gone'], [102])
        self.assertEqual([x[0] for x in result['rows']], [100,101])

    def test_partial_sampled_rss_survives_retry_and_disappearance(self):
        f = Fixture(); high = row(102,101,101,128*2**20)
        def disappear():
            del f.api.rows[102]
            return OSError(errno.ESRCH, 'gone')
        f.api.tasks[102] = [high, OSError(errno.ESRCH, 'transition'), disappear]
        f.kill_scripts[102] = [None, OSError(errno.ESRCH, 'gone')]
        result = f.snapshot()
        self.assertNotIn(102, [r[0] for r in result['rows']])
        self.assertIn([102,101,101,128*1024], [list(r) for r in result['charged_rss_rows']])
        self.assertEqual(result['rss_bytes'], 128*2**20+2048)
        self.assertEqual(result['exit_boundary_evidence'][0]['partial_observed']['rss_bytes'],
                         128*2**20+2048)

    def test_cross_snapshot_start_identity_is_still_bound(self):
        f = Fixture(); f.snapshot()
        f.api.tasks[102] = [OSError(errno.ESRCH, 'boundary'), row(102,101,101,start=999)]
        with self.assertRaisesRegex(m.Refusal, 'identity reused'): f.snapshot()

    def test_pending_recovered_uid_or_start_change_refused(self):
        for key, value in [('uid',502),('ruid',502),('start_sec',999),('start_usec',8)]:
            with self.subTest(key=key):
                f = Fixture(); f.snapshot(); changed = dict(f.api.rows[102], **{key:value})
                f.api.tasks[102] = [OSError(errno.ESRCH,'boundary'), changed]
                with self.assertRaises(m.Refusal): f.snapshot()

    def test_permissions_io_and_short_read_never_retry(self):
        for error in (OSError(errno.EPERM,'denied'),OSError(errno.EIO,'io'),m.Refusal('short read')):
            with self.subTest(error=str(error)):
                f = Fixture(); f.api.tasks[102] = [error]
                with self.assertRaises(m.Refusal) as caught: f.snapshot()
                self.assertEqual(f.kill_calls, [])
                self.assertEqual(f.sleeps, [])
                self.assertEqual(caught.exception.observation_evidence['exit_boundary_evidence'], [])

    def test_kill_permission_or_unknown_error_is_fatal(self):
        for code in (errno.EPERM, errno.EIO):
            f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'boundary')]
            f.kill_scripts[102] = [OSError(code,'unknown')]
            with self.assertRaises(m.Refusal) as caught: f.snapshot()
            event, = caught.exception.observation_evidence['exit_boundary_evidence']
            self.assertEqual(event['kill0'], [dict(state='ERROR',errno=code)])
            self.assertEqual(event['decision'], 'REFUSED')
            self.assertEqual(f.sleeps, [])

    def test_owner_and_group_esrch_never_retry(self):
        for which in ('owner','group'):
            f = Fixture()
            if which == 'owner': f.api.tasks[100] = [OSError(errno.ESRCH,'owner')]
            else: f.api.lists[(m.old.PGRP_ONLY,101)] = [OSError(errno.ESRCH,'group')]
            with self.assertRaises(m.Refusal) as caught: f.snapshot()
            self.assertEqual(f.kill_calls, [])
            self.assertEqual(f.sleeps, [])
            self.assertEqual(caught.exception.observation_evidence['exit_boundary_evidence'][0]['pid'],
                             100 if which == 'owner' else 101)

    def test_parent_list_esrch_is_identified_and_pending_pid_rechecked(self):
        f = Fixture(); f.api.lists[(m.old.PPID_ONLY,102)] = [OSError(errno.ESRCH,'list boundary')]
        result = f.snapshot(); event, = result['exit_boundary_evidence']
        self.assertEqual(event['operation'], dict(api='list_ids',kind=m.old.PPID_ONLY))
        self.assertEqual(event['resolution']['kind'], 'READABLE_TASK')
        self.assertIn(102, [r[0] for r in result['rows']])

    def test_direct_raw_reaped_then_independent_absence(self):
        f = Fixture(); del f.api.rows[102]
        f.api.tasks[101] = [OSError(errno.ESRCH,'direct exit')]
        f.kill_scripts[101] = [None,OSError(errno.ESRCH,'reaped')]
        def reap(pid):
            del f.api.rows[101]
            return raw(pid,True)
        result = f.snapshot(gone=reap)
        self.assertEqual(result['rows'], [(100,1,100,1)])
        self.assertEqual(result['gone_evidence']['101'], raw(101,True))
        event, = result['exit_boundary_evidence']
        self.assertEqual(event['raw_exit'], raw(101,True))
        self.assertEqual([x['state'] for x in event['kill0']], ['EXISTS','ABSENT'])

    def test_direct_running_can_recover_task_but_never_claims_reaped(self):
        f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'direct boundary')]
        result = f.snapshot(); event, = result['exit_boundary_evidence']
        self.assertEqual(event['raw_exit'], raw())
        self.assertEqual(result['gone_evidence'], {})
        self.assertEqual(event['resolution']['kind'], 'READABLE_TASK')

    def test_direct_absent_without_raw_reap_is_refused(self):
        f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'direct boundary')]
        f.kill_scripts[101] = [OSError(errno.ESRCH,'absent')]
        with self.assertRaisesRegex(m.Refusal, 'lacks authenticated raw reap'): f.snapshot()

    def test_direct_raw_reaped_but_pid_still_exists_is_refused(self):
        f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'direct boundary')]
        with self.assertRaisesRegex(m.Refusal, 'still exists or was reused'):
            f.snapshot(gone=lambda pid:raw(pid,True))

    def test_bad_or_missing_direct_raw_callback_is_refused(self):
        for reply in (None, {}, dict(raw(101,True),raw_status=9), dict(raw(),pid=999)):
            f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'direct boundary')]
            with self.assertRaises(m.Refusal): f.snapshot(gone=lambda pid:reply)
        f = Fixture(); f.api.tasks[101] = [OSError(errno.ESRCH,'direct boundary')]
        with self.assertRaisesRegex(m.Refusal, 'raw wait callback'):
            f.backend.snapshot(100,101,101,None)

    def test_persistent_held_zombie_like_error_is_negative_without_zero_rss(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'zombie') for _ in range(3)]
        with self.assertRaises(m.Refusal) as caught: f.snapshot()
        proof = caught.exception.observation_evidence
        self.assertEqual(proof['metrics']['batches'], 3)
        self.assertEqual(proof['pending_pids'], [102])
        self.assertNotIn('102', proof['partial_observed']['identities'])
        self.assertFalse(proof['complete'])

    def test_partial_rss_limit_equality_still_refuses(self):
        f = Fixture(); f.api.rows[102]['resident_bytes'] = m.RSS_LIMIT-2048
        f.api.tasks[102] = [copy.deepcopy(f.api.rows[102]),OSError(errno.ESRCH,'boundary')]
        with self.assertRaisesRegex(m.Refusal, 'including equality'): f.snapshot()

    def test_deadline_during_yield_preserves_failure_evidence(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'boundary')]
        def denied_sleep(seconds): raise m.Refusal('original clock expired')
        f.backend.sleep = denied_sleep
        with self.assertRaisesRegex(m.Refusal,'original clock expired') as caught: f.snapshot()
        self.assertEqual(caught.exception.observation_evidence['pending_pids'], [102])
        self.assertEqual(len(caught.exception.observation_evidence['exit_boundary_evidence']),1)

    def test_success_and_final_failure_events_have_independent_shapes(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'boundary')]
        events = f.snapshot()['exit_boundary_evidence']
        bad = copy.deepcopy(events); bad[0]['resolution'] = None
        with self.assertRaises(m.Refusal): m.validate_exit_boundary_evidence(bad)
        m.validate_exit_boundary_evidence(bad,complete=False)
        for change in (lambda e:e.update(errno=errno.EPERM),
                       lambda e:e.update(seq=2),
                       lambda e:e['partial_observed'].update(rss_bytes=0),
                       lambda e:e['resolution'].update(identity=[102,501,501,999,7])):
            bad = copy.deepcopy(events); change(bad[0])
            # The last identity mutation needs an observed earlier identity.
            if bad[0]['prior_identity'] is None:
                bad[0]['prior_identity'] = [102,501,501,102,7]
            with self.assertRaises(m.Refusal): m.validate_exit_boundary_evidence(bad)

    def test_evidence_limit_refuses_explicitly(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'boundary')]
        with patch.object(m,'MAX_EVIDENCE_BYTES',32):
            with self.assertRaisesRegex(m.Refusal,'capacity') as caught: f.snapshot()
        proof = caught.exception.observation_evidence
        self.assertEqual(proof['status'],'REFUSED_EVIDENCE_CAPACITY')
        self.assertFalse(proof['exit_boundary_evidence_complete'])
        self.assertGreater(proof['required_bytes'],proof['maximum_bytes'])

    def test_event_count_limit_refuses_before_omitting(self):
        f = Fixture(); f.api.tasks[102] = [OSError(errno.ESRCH,'boundary')]
        with patch.object(m,'MAX_EXIT_EVENTS',0):
            with self.assertRaisesRegex(m.Refusal,'event capacity'): f.snapshot()

    def test_no_new_process_or_cleanup_api(self):
        self.assertIs(m.Backend._library if hasattr(m.Backend,'_library') else None,None)
        self.assertNotIn('group',m.Backend.__dict__)
        self.assertNotIn('close_active',m.Backend.__dict__)
        self.assertFalse(m.POLICY['all_samples_retained'])
        self.assertEqual(m.POLICY['independent_closeout'],'original-ps-and-raw-wait')
        self.assertEqual(m.POLICY['maximum_batches'],3)
        self.assertEqual(m.POLICY['retry_yield_seconds'],.002)


if __name__ == '__main__': unittest.main()
