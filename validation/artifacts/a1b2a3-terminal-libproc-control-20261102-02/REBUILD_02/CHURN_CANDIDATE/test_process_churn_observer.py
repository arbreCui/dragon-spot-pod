"""Pure scripted kernel calls: no child, filesystem fixture, or real sleep."""
import copy
import errno
import unittest
from unittest.mock import patch
import process_churn_observer as m


def row(pid,ppid,pgid,rss=1024,start=None):
    return dict(pid=pid,ppid=ppid,pgid=pgid,uid=501,ruid=501,
        start_sec=pid if start is None else start,start_usec=7,resident_bytes=rss)


def raw(pid,reaped=False):
    return dict(pid=pid,state='REAPED' if reaped else 'RUNNING',reaped=reaped,
        exit_status_observed=reaped,raw_status=0 if reaped else None,returncode=0 if reaped else None)


class Api:
    def __init__(self,rows):
        self.rows=copy.deepcopy(rows);self.tasks={};self.lists={};self.calls=[]

    def take(self,scripts,key,default):
        values=scripts.get(key,[]);value=values.pop(0) if values else default
        if callable(value):value=value()
        if isinstance(value,BaseException):raise value
        return copy.deepcopy(value)

    def task_info(self,pid):
        self.calls.append(('task',pid))
        return self.take(self.tasks,pid,self.rows.get(pid,OSError(errno.ESRCH,'gone')))

    def list_ids(self,kind,arg):
        self.calls.append(('list',kind,arg))
        field='ppid' if kind==m.old.PPID_ONLY else 'pgid'
        return self.take(self.lists,(kind,arg),sorted(pid for pid,r in self.rows.items() if r[field]==arg))


class Fixture:
    def __init__(self,rows=None,owner=100,direct=101):
        self.owner=owner;self.direct=direct
        self.api=Api(rows or {100:row(100,1,100),101:row(101,100,101),102:row(102,101,101)})
        self.kill_scripts={};self.kill_calls=[];self.sleeps=[];self.checks=0;self.stamp=1000.
        self.backend=m.Backend(self.check,api=self.api,kill0=self.kill,clock=self.clock,
            uid=501,ruid=501,sleep=self.sleeps.append)

    def clock(self):self.stamp+=.00001;return self.stamp
    def check(self):self.checks+=1

    def kill(self,pid):
        self.kill_calls.append(pid);values=self.kill_scripts.get(pid,[])
        value=values.pop(0) if values else None
        if callable(value):value=value()
        if isinstance(value,BaseException):raise value

    def disappear(self,pid):
        def action():
            self.api.rows.pop(pid,None)
            return OSError(errno.ESRCH,'confirmed boundary')
        return action

    def snapshot(self,gone=None):
        return self.backend.snapshot(self.owner,self.direct,self.direct,gone or (lambda pid:raw(pid)))


class ChurnTests(unittest.TestCase):
    def test_stable_original_shape_and_limits(self):
        f=Fixture();v=f.snapshot()
        self.assertEqual(v['rows'],[(100,1,100,1),(101,100,101,1),(102,101,101,1)])
        self.assertEqual(v['repair_records'],[]);self.assertEqual(v['retries'],0)
        self.assertEqual(v['metrics']['batches'],1)
        self.assertEqual(v['metrics']['confirmed_exit_repairs'],0)
        self.assertEqual(m.MAX_BATCHES,3);self.assertEqual(m.MAX_EXIT_EVENTS,16)
        self.assertEqual(m.MAX_EVIDENCE_BYTES,64*1024);self.assertEqual(m.RSS_LIMIT,512*2**20)
        self.assertFalse(v['child_process_started']);self.assertFalse(v['group_cleanup_modified'])

    def test_saved_real_three_event_pattern_finishes_fresh_complete_pass(self):
        # PID topology and sampled RSS from the preserved REBUILD_02 failure.
        rows={23045:row(23045,884,23045,30507008),23152:row(23152,23045,23152,2375680),
            23194:row(23194,23152,23152,2375680),23195:row(23195,23194,23152,1277952),
            23196:row(23196,23194,23152,1015808)}
        f=Fixture(rows,23045,23152)
        f.api.tasks[23195]=[rows[23195],f.disappear(23195)]
        f.api.tasks[23196]=[rows[23196],OSError(errno.ESRCH,'not yet reaped'),f.disappear(23196)]
        f.kill_scripts[23195]=[OSError(errno.ESRCH,'absent')]
        f.kill_scripts[23196]=[None,OSError(errno.ESRCH,'absent')]
        v=f.snapshot();events=v['exit_boundary_evidence']
        self.assertEqual([(e['pid'],e['decision']) for e in events],
            [(23195,'CONFIRMED_GONE'),(23196,'PENDING_RESCAN'),(23196,'CONFIRMED_GONE')])
        self.assertEqual([e['batch'] for e in events],[1,1,2])
        self.assertEqual(v['metrics']['batches'],2);self.assertEqual(v['retries'],1)
        self.assertEqual(v['metrics']['gone_retries'],0);self.assertEqual(v['metrics']['confirmed_exit_repairs'],2)
        self.assertEqual(v['rss_bytes'],37552128)
        self.assertEqual([r[0] for r in v['rows']],[23045,23152,23194])
        self.assertEqual([r[0] for r in v['charged_rss_rows']],list(rows))
        self.assertEqual([r['event_seq'] for r in v['repair_records']],[1,3])
        self.assertTrue(all(r['restart_from']=='first_closure' for r in v['repair_records']))
        self.assertEqual(f.sleeps,[.002])
        self.assertTrue(v['two_complete_closures_verified'] and v['final_identity_membership_verified'])
        self.assertEqual(m.validate_repair_metrics(v['metrics'],events),2)

    def test_final_task_exit_restarts_both_closures_not_just_final_tasks(self):
        f=Fixture();original=f.api.rows[102]
        f.api.tasks[102]=[original,original,f.disappear(102)]
        f.kill_scripts[102]=[OSError(errno.ESRCH,'absent')]
        v=f.snapshot();self.assertEqual(v['metrics']['batches'],1)
        self.assertEqual(v['metrics']['confirmed_exit_repairs'],1)
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),4)
        self.assertEqual(v['rows'],[(100,1,100,1),(101,100,101,1)])
        self.assertIn((102,101,101,1),v['charged_rss_rows'])

    def test_pending_empty_does_not_bypass_fresh_closure_or_permission_gate(self):
        f=Fixture();f.api.tasks[102]=[f.disappear(102)]
        f.kill_scripts[102]=[OSError(errno.ESRCH,'absent')]
        f.api.lists[(m.old.PGRP_ONLY,101)]=[[101,102],OSError(errno.EPERM,'fresh group denied')]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        proof=caught.exception.observation_evidence
        self.assertEqual(proof['pending_pids'],[])
        self.assertEqual(proof['metrics']['confirmed_exit_repairs'],1)
        self.assertFalse(proof['complete'])

    def test_higher_earlier_rss_stays_charged_after_confirmed_exit(self):
        f=Fixture();f.api.tasks[102]=[row(102,101,101,128*2**20),f.disappear(102)]
        f.kill_scripts[102]=[OSError(errno.ESRCH,'absent')]
        v=f.snapshot();self.assertEqual(v['rss_bytes'],128*2**20+2048)
        self.assertEqual(v['current_rows_rss_bytes'],2048)
        self.assertEqual(v['observed_identities']['102']['charged_bytes'],128*2**20)
        self.assertTrue(v['observed_identities']['102']['disappearance_independently_confirmed'])

    def test_ceiling_512_mib_equality_refuses_immediately_with_partial_rss(self):
        f=Fixture();f.api.tasks[102]=[row(102,101,101,512*2**20-2048)]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        proof=caught.exception.observation_evidence
        self.assertEqual(proof['partial_observed']['rss_bytes'],512*2**20)
        self.assertEqual(proof['metrics']['batches'],1)

    def test_sixteen_confirmed_exits_bounded_seventeenth_refuses(self):
        rows={100:row(100,1,100),101:row(101,100,101)}
        rows.update({pid:row(pid,101,101) for pid in range(200,217)})
        f=Fixture(rows)
        for pid in range(200,217):
            f.api.tasks[pid]=[f.disappear(pid)]
            f.kill_scripts[pid]=[OSError(errno.ESRCH,'absent')]
        with self.assertRaisesRegex(m.Refusal,'event capacity') as caught:f.snapshot()
        proof=caught.exception.observation_evidence
        self.assertEqual(len(proof['exit_boundary_evidence']),16)
        self.assertEqual(len(proof['repair_records']),16)
        self.assertEqual(proof['metrics']['confirmed_exit_repairs'],16)
        self.assertEqual(proof['metrics']['batches'],1)
        self.assertFalse(proof['complete'])

    def test_held_existing_pid_still_consumes_only_three_uncertain_batches(self):
        f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held') for _ in range(3)]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        proof=caught.exception.observation_evidence
        self.assertEqual(proof['metrics']['batches'],3)
        self.assertEqual(proof['metrics']['instability_retries'],3)
        self.assertEqual(proof['metrics']['confirmed_exit_repairs'],0)
        self.assertEqual(proof['pending_pids'],[102]);self.assertEqual(proof['repair_records'],[])
        self.assertEqual(f.sleeps,[.002,.002])

    def test_pending_pid_gone_on_third_batch_can_still_complete_that_batch(self):
        f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held'),OSError(errno.ESRCH,'held'),f.disappear(102)]
        f.kill_scripts[102]=[None,None,OSError(errno.ESRCH,'gone')]
        v=f.snapshot()
        self.assertEqual(v['metrics']['batches'],3);self.assertEqual(v['retries'],2)
        self.assertEqual(v['metrics']['confirmed_exit_repairs'],1)
        self.assertTrue(v['two_complete_closures_verified'])

    def test_permissions_io_and_short_read_never_gain_a_churn_retry(self):
        for error in (OSError(errno.EPERM,'denied'),OSError(errno.EIO,'io'),m.Refusal('short task read')):
            f=Fixture();f.api.tasks[102]=[error]
            with self.subTest(error=str(error)),self.assertRaises(m.Refusal) as caught:f.snapshot()
            self.assertEqual(caught.exception.observation_evidence['metrics']['confirmed_exit_repairs'],0)
            self.assertEqual(f.kill_calls,[]);self.assertEqual(f.sleeps,[])

    def test_pid_start_reuse_remains_bound_across_calls_and_repairs(self):
        f=Fixture();f.snapshot()
        f.api.tasks[102]=[OSError(errno.ESRCH,'boundary'),row(102,101,101,start=999)]
        with self.assertRaisesRegex(m.Refusal,'identity reused'):f.snapshot()
        f=Fixture();f.api.tasks[102]=[f.api.rows[102],OSError(errno.ESRCH,'gone')]
        f.kill_scripts[102]=[OSError(errno.ESRCH,'gone')]
        with self.assertRaisesRegex(m.Refusal,'absent PID reappeared'):f.snapshot()

    def test_direct_exit_still_needs_real_raw_reaping_and_independent_absence(self):
        f=Fixture();del f.api.rows[102];f.api.tasks[101]=[OSError(errno.ESRCH,'direct exit')]
        f.kill_scripts[101]=[None,OSError(errno.ESRCH,'reaped')]
        def reap(pid):f.api.rows.pop(pid);return raw(pid,True)
        v=f.snapshot(gone=reap)
        self.assertEqual(v['rows'],[(100,1,100,1)])
        self.assertEqual(v['gone_evidence']['101'],raw(101,True))
        self.assertEqual(v['metrics']['confirmed_exit_repairs'],1)
        f=Fixture();f.api.tasks[101]=[OSError(errno.ESRCH,'direct')]
        f.kill_scripts[101]=[OSError(errno.ESRCH,'gone')]
        with self.assertRaisesRegex(m.Refusal,'lacks authenticated raw reap'):f.snapshot()

    def test_membership_drift_without_proven_exit_still_refuses_after_three(self):
        f=Fixture();f.api.lists[(m.old.PGRP_ONLY,101)]=[[101],[101],[101]]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        proof=caught.exception.observation_evidence
        self.assertEqual(proof['metrics']['batches'],3)
        self.assertEqual(proof['metrics']['confirmed_exit_repairs'],0)

    def test_shared_deadline_refusal_is_not_a_repair(self):
        f=Fixture();f.backend.check=lambda:(_ for _ in ()).throw(m.Refusal('original clock expired'))
        with self.assertRaisesRegex(m.Refusal,'original clock expired'):f.snapshot()

    def test_unproven_vanished_exception_never_loops(self):
        f=Fixture()
        with patch.object(f.backend,'_complete_pass',side_effect=m.old._Vanished(102)):
            with self.assertRaisesRegex(m.Refusal,'newly recorded'):f.snapshot()

    def test_repair_counter_cannot_hide_or_add_events(self):
        f=Fixture();f.api.tasks[102]=[f.disappear(102)];f.kill_scripts[102]=[OSError(errno.ESRCH,'gone')]
        v=f.snapshot()
        for key,value in (('confirmed_exit_repairs',0),('gone_retries',1),('batches',4),('instability_retries',1)):
            changed=dict(v['metrics'],**{key:value})
            with self.subTest(key=key),self.assertRaises(m.Refusal):
                m.validate_repair_metrics(changed,v['exit_boundary_evidence'])

    def test_capacity_failure_keeps_exact_rss_for_parent_peak(self):
        f=Fixture()
        def sampled():
            # Many already observed readings enlarge evidence, not the RSS
            # charge. This is still entirely an in-memory kernel fixture.
            f.backend.observed[100]['readings']=[1024]*22000
            return row(102,101,101,128*2**20)
        f.api.tasks[102]=[sampled,OSError(errno.EPERM,'later task denied')]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        proof=caught.exception.observation_evidence;partial=proof['partial_observed']
        self.assertEqual(proof['status'],'REFUSED_EVIDENCE_CAPACITY')
        self.assertGreater(proof['required_bytes'],m.MAX_EVIDENCE_BYTES)
        self.assertLess(len(m.previous._encoded(proof)),m.MAX_EVIDENCE_BYTES)
        self.assertFalse(proof['complete']);self.assertFalse(proof['exit_boundary_evidence_complete'])
        self.assertFalse(proof['repair_records_complete']);self.assertFalse(partial['complete'])
        self.assertFalse(partial['charged_rows_complete']);self.assertFalse(partial['current_scope_complete'])
        self.assertIsNone(partial['current_pid_count'])
        self.assertEqual(partial['rss_bytes'],128*2**20+2048)
        self.assertEqual(partial['charged_rows_count'],3);self.assertEqual(partial['identities_count'],3)
        self.assertEqual(partial['maximum_observed_process_bytes'],128*2**20)
        self.assertEqual(partial['observed_raw_max_sum_bytes'],128*2**20+2048)
        self.assertEqual(partial['confirmed_gone_observed_count'],0)
        self.assertEqual(partial['not_confirmed_gone_observed_count'],3)
        rows=m.previous._partial(f.backend.observed)['charged_rss_rows']
        self.assertEqual(partial['charged_rows_sha256'],m.hashlib.sha256(m.previous._encoded(rows)).hexdigest())
        # The unchanged supervisor error path reads this exact scalar.
        parent_peak=max(16*2**20,proof['partial_observed']['rss_bytes'])
        self.assertEqual(parent_peak,128*2**20+2048)

    def test_capacity_failure_bounds_long_cause_without_losing_accounting(self):
        f=Fixture();v=f.snapshot();partial=m.previous._partial(f.backend.observed)
        message='\u957f'*50000
        proof=m.capacity_refusal_evidence(m.Refusal(message),partial,f.backend.metrics,set(),[],0,200000)
        self.assertEqual(proof['partial_observed']['rss_bytes'],v['rss_bytes'])
        self.assertTrue(proof['cause']['message_truncated'])
        self.assertEqual(proof['cause']['message_bytes'],len(message.encode()))
        self.assertEqual(proof['cause']['message_sha256'],m.hashlib.sha256(message.encode()).hexdigest())
        self.assertLess(len(m.previous._encoded(proof)),m.MAX_EVIDENCE_BYTES)


if __name__=='__main__':unittest.main()
