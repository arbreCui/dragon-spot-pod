"""Pure producer/independent-reader bridge and mutation tests; no native calls."""
from copy import deepcopy
import errno
import unittest
from unittest.mock import patch
import process_pending_observer as producer
import process_pending_evidence as r
from test_process_pending_observer import Fixture,settlement_fixture,row,raw
import test_process_frontier_evidence as prior
import test_process_frontier_observer as frontier_fixture


def accepted():return settlement_fixture(rss=4097).snapshot()


def refusal(f):
    try:f.snapshot()
    except Exception as error:return error.observation_evidence
    raise AssertionError('negative fixture unexpectedly returned a complete observation')


def held():
    f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held')]*3
    return refusal(f)


def capacity():
    f=settlement_fixture(rss=4097);original=f.backend._settlement
    def huge(pid,event):
        result=original(pid,event)
        event['partial_observed']['identities']['102']['rss_observed_bytes']+=[4097]*15000
        f.backend.observed[102]['readings']+=[4097]*15000
        return result
    f.backend._settlement=huge
    return refusal(f)


class SnapshotTests(unittest.TestCase):
    def validate(self,value):return r.validate_snapshot(value,owner_pid=100,direct_pid=101,uid=501,ruid=501)

    def test_actual_producer_settlement_preserves_yield_rss_and_full_restart(self):
        value=accepted();result=self.validate(value)
        self.assertEqual(result['pending_settlement']['settled_exits'],1)
        self.assertEqual(result['pending_settlement']['requests'],1)
        self.assertEqual(result['pending_settlement']['second_checks'],1)
        self.assertEqual(value['metrics']['kill0_checks'],2)
        self.assertEqual(value['metrics']['exit_boundary_yield_seconds'],.002)
        self.assertEqual(r.project(value)['metrics']['exit_boundary_yield_seconds'],0.)
        self.assertEqual(value['metrics']['batches'],1)
        self.assertEqual(result['rss_bytes'],7*1024)
        self.assertGreater(result['rss_bytes'],result['current_rss_bytes'])
        self.assertTrue(result['complete_double_closure_still_required'])
        self.assertFalse(result['native_authenticated'] or result['execution_admitted'])

    def test_stable_and_existing_frontier_paths_remain_separate(self):
        value=Fixture().snapshot();result=self.validate(value)
        self.assertEqual(result['pending_settlement']['requests'],0)
        f=frontier_fixture.staggered_fixture()
        f.backend=producer.Backend(f.check,api=f.api,kill0=f.kill,clock=f.clock,uid=501,ruid=501,sleep=f.sleeps.append)
        value=f.snapshot();result=self.validate(value)
        self.assertEqual(result['proven_frontier_repairs'],1)
        self.assertEqual(result['pending_settlement']['settled_exits'],0)

    def test_still_exists_then_same_task_readable_consumes_original_batch(self):
        f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'temporary'),row(102,101,101)]
        value=f.snapshot();result=self.validate(value)
        self.assertEqual(result['batches'],2)
        self.assertEqual(result['pending_settlement']['second_checks'],1)
        self.assertEqual(result['pending_settlement']['settled_exits'],0)
        self.assertEqual(value['exit_boundary_evidence'][0]['kill0'],[{'state':'EXISTS','errno':None}]*2)
        self.assertEqual(value['exit_boundary_evidence'][0]['resolution']['kind'],'READABLE_TASK')

    def test_raw_direct_reap_path_does_not_acquire_new_settlement_record(self):
        f=Fixture({100:row(100,1,100),101:row(101,100,101)})
        f.api.tasks[101]=[OSError(errno.ESRCH,'direct')]
        def reaped(pid):f.api.rows.pop(pid,None);return raw(pid,True)
        f.kill_scripts[101]=[None,OSError(errno.ESRCH,'raw reaped')]
        value=f.snapshot(gone=reaped);result=self.validate(value)
        self.assertEqual(value['pending_rechecks'],[])
        self.assertEqual(result['pending_settlement']['second_checks'],0)
        self.assertEqual(value['metrics']['kill0_checks'],2)

    def test_lineage_missing_duplicates_wrong_pid_or_batch_are_refused(self):
        for kind in ('missing','duplicate','event','pid','batch','extra','protocol'):
            value=accepted()
            if kind=='missing':value['pending_rechecks']=[]
            elif kind=='duplicate':value['pending_rechecks']*=2
            elif kind=='event':value['pending_rechecks'][0]['event_seq']=2
            elif kind=='pid':value['pending_rechecks'][0]['pid']=101
            elif kind=='batch':value['pending_rechecks'][0]['batch']=3
            elif kind=='extra':value['pending_rechecks'][0]['native_authenticated']=True
            else:value.pop('pending_protocol')
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_only_original_wait_and_one_independent_probe_are_allowed(self):
        for kind in ('request','third-probe','cached','no-sleep','no-check','false-exists','false-gone'):
            value=accepted();event=value['exit_boundary_evidence'][0];proof=value['pending_rechecks'][0]
            if kind=='request':proof['sleep_requested_seconds']=.003
            elif kind=='third-probe':event['kill0'].append({'state':'ABSENT','errno':3})
            elif kind=='cached':proof['check_result']={'state':'ABSENT','errno':0}
            elif kind=='no-sleep':proof['sleep_completed']=False
            elif kind=='no-check':proof['check_started_monotonic']=None
            elif kind=='false-exists':proof['check_result']={'state':'EXISTS','errno':None}
            else:event['decision']='PENDING_RESCAN'
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_wait_probe_resolution_intervals_are_bound_to_original_event(self):
        for kind in ('early','late','reverse','probe-before-wait','resolution-before-probe','nan'):
            value=accepted();event=value['exit_boundary_evidence'][0];proof=value['pending_rechecks'][0]
            if kind=='early':proof['sleep_started_monotonic']=event['started_monotonic']-1
            elif kind=='late':proof['check_finished_monotonic']=event['finished_monotonic']+1
            elif kind=='reverse':proof['sleep_finished_monotonic']=proof['sleep_started_monotonic']-1
            elif kind=='probe-before-wait':proof['check_started_monotonic']=proof['sleep_started_monotonic']
            elif kind=='resolution-before-probe':event['resolution']['monotonic']=proof['check_started_monotonic']
            else:proof['sleep_started_monotonic']=float('nan')
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_all_new_counters_and_actual_kill0_are_exact(self):
        for key in (*producer.PENDING_METRICS,'kill0_checks','exit_boundary_yield_seconds'):
            value=accepted();value['metrics'][key]+=1
            with self.subTest(key=key),self.assertRaises(r.Refusal):self.validate(value)
        for key in producer.PENDING_METRICS:
            value=accepted();value['metrics'].pop(key)
            with self.subTest(missing=key),self.assertRaises(r.Refusal):self.validate(value)
        value=accepted();value['metrics']['exit_boundary_yield_seconds']=0.
        with self.assertRaises(r.Refusal):self.validate(value)

    def test_actual_partial_rss_never_falls_out_of_conservative_union(self):
        for kind in ('partial','reading','peak','memory','closure','final'):
            value=accepted()
            if kind=='partial':value['exit_boundary_evidence'][0]['partial_observed']['rss_bytes']=0
            elif kind=='reading':value['observed_identities']['102']['rss_observed_bytes']=[]
            elif kind=='peak':value['rss_bytes']=value['current_rows_rss_bytes']
            elif kind=='memory':value['rss_bytes']=512*2**20
            elif kind=='closure':value['two_complete_closures_verified']=False
            else:value['final_identity_membership_verified']=False
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_independent_reader_does_not_call_producer_accounting(self):
        value=accepted();value['pending_rechecks'][0]['outcome']='PENDING_RESCAN'
        with patch.object(producer,'pending_metrics',return_value={}):
            with self.assertRaises(r.Refusal):self.validate(value)

    def test_unknown_capacity_fields_cannot_hide_in_full_snapshot_projection(self):
        value=accepted();value['pending_rechecks_complete']=False
        with self.assertRaises(r.Refusal):self.validate(value)


class RefusalTests(unittest.TestCase):
    def validate(self,value):return r.validate_refusal_evidence(value,owner_pid=100,direct_pid=101,pgid=101)

    def test_three_persistent_uncertain_batches_keep_two_yields_and_five_probes(self):
        value=held();result=self.validate(value)
        self.assertEqual(result['uncertain_boundaries'],3)
        self.assertEqual(result['pending_settlement']['requests'],2)
        self.assertEqual(value['metrics']['kill0_checks'],5)
        self.assertEqual(value['pending_pids'],[102])
        self.assertFalse(result['execution_admitted'])

    def test_third_batch_probe_or_yield_forgery_refused(self):
        for kind in ('probe','yield','extra-counter'):
            value=held()
            if kind=='probe':value['exit_boundary_evidence'][-1]['kill0'].append({'state':'EXISTS','errno':None})
            elif kind=='yield':
                proof=deepcopy(value['pending_rechecks'][-1]);proof.update(event_seq=3,batch=3)
                value['pending_rechecks'].append(proof)
            else:value['metrics']['pending_yield_requests']=3
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_permission_error_second_probe_is_retained_as_refusal(self):
        f=settlement_fixture();f.kill_scripts[102]=[None,OSError(errno.EPERM,'denied')]
        value=refusal(f);result=self.validate(value)
        self.assertEqual(value['pending_rechecks'][0]['check_result'],{'state':'ERROR','errno':1})
        self.assertEqual(result['pending_settlement']['settled_exits'],0)
        self.assertFalse(result['execution_admitted'])
        value['pending_rechecks'][0]['outcome']='CONFIRMED_GONE'
        with self.assertRaises(r.Refusal):self.validate(value)

    def test_refused_registered_pending_remains_unknown_and_cannot_be_forged(self):
        f=settlement_fixture();f.kill_scripts[102]=[None,OSError(errno.EPERM,'denied')]
        value=refusal(f);original=deepcopy(value);result=self.validate(value)
        self.assertEqual(result['pending_pids'],[102])
        self.assertEqual(result['interrupted_pending_pids'],[102])
        self.assertEqual(value,original)
        self.assertFalse(result['execution_admitted'] or result['complete_pass_verified'])
        for kind in ('missing','extra','duplicate','false-resolution','false-decision'):
            bad=deepcopy(value)
            if kind=='missing':bad['pending_pids']=[]
            elif kind=='extra':bad['pending_pids']=[102,103]
            elif kind=='duplicate':bad['pending_pids']=[102,102]
            elif kind=='false-resolution':
                bad['exit_boundary_evidence'][0]['resolution']=dict(kind='CONFIRMED_GONE',
                    identity=None,task=None,monotonic=bad['exit_boundary_evidence'][0]['finished_monotonic'])
                bad['pending_pids']=[]
            else:bad['exit_boundary_evidence'][0]['decision']='PENDING_RESCAN'
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(bad)

    def test_failed_sleep_retains_actual_wait_but_no_second_call(self):
        f=settlement_fixture();f.sleep_actions=[TimeoutError('interrupted wait')]
        value=refusal(f);result=self.validate(value)
        self.assertFalse(value['pending_rechecks'][0]['sleep_completed'])
        self.assertEqual(result['pending_settlement']['requests'],1)
        self.assertEqual(result['pending_settlement']['second_checks'],0)
        self.assertEqual(value['metrics']['kill0_checks'],1)

    def test_original_deadline_before_sleep_after_sleep_or_inside_check_still_refuses(self):
        for stage in ('before','after','inside'):
            f=settlement_fixture();original=f.backend.check
            def check():
                records=f.backend.pending_rechecks
                if records:
                    row=records[-1]
                    if ((stage=='before' and row['sleep_started_monotonic'] is None) or
                        (stage=='after' and row['sleep_completed'] and row['check_started_monotonic'] is None) or
                        (stage=='inside' and row['check_started_monotonic'] is not None)):
                        raise TimeoutError('original deadline')
                original()
            f.backend.check=check
            with self.subTest(stage=stage):
                value=refusal(f);result=self.validate(value)
                self.assertEqual(result['pending_settlement']['requests'],int(stage!='before'))
                self.assertEqual(result['pending_settlement']['second_checks'],int(stage=='inside'))
                self.assertEqual(value['metrics']['kill0_checks'],1)
                self.assertFalse(result['execution_admitted'])

    def test_direct_raw_reaped_but_still_existing_failure_keeps_original_evidence(self):
        f=Fixture();f.api.tasks[101]=[OSError(errno.ESRCH,'direct')]
        f.kill_scripts[101]=[None,None]
        try:f.snapshot(gone=lambda pid:raw(pid,True))
        except Exception as error:value=error.observation_evidence
        else:raise AssertionError('raw-reaped PID still present must fail')
        result=self.validate(value)
        self.assertEqual(value['pending_rechecks'],[])
        self.assertEqual(result['pending_settlement']['requests'],0)
        self.assertFalse(result['execution_admitted'])

    def test_capacity_preserves_rss_and_counts_but_cannot_certify_omitted_records(self):
        value=capacity();result=self.validate(value)
        self.assertEqual(value['status'],'REFUSED_EVIDENCE_CAPACITY')
        self.assertGreater(result['partial_rss_bytes'],0)
        self.assertFalse(result['pending_rechecks_complete'])
        self.assertFalse(result['settlement_records_replayed'])
        self.assertFalse(result['rss_rows_recomputed'])
        for kind in ('rss','count','sha','complete','records'):
            bad=deepcopy(value)
            if kind=='rss':bad['partial_observed']['rss_bytes']=0
            elif kind=='count':bad['pending_rechecks_count']=0
            elif kind=='sha':bad['pending_rechecks_sha256']='bad'
            elif kind=='complete':bad['pending_rechecks_complete']=True
            else:bad['pending_rechecks']=[]
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(bad)

    def test_original_failure_over64KiB_cannot_shrink_through_projection(self):
        value=held();value['cause']['message']+='x'*(65537-len(r.canonical(value)))
        self.assertEqual(len(r.canonical(value)),65537)
        self.assertLessEqual(len(r.canonical(r.project(value))),65536)
        with self.assertRaisesRegex(r.Refusal,'original full refusal'):self.validate(value)
        value=held();value['pending_rechecks_complete']=False
        with self.assertRaises(r.Refusal):self.validate(value)

    def test_unknown_or_dropped_new_metrics_and_extra_kill_calls_fail_closed(self):
        for kind in ('metric','kill','outcome','record'):
            value=held()
            if kind=='metric':value['metrics']['pending_second_checks']=0
            elif kind=='kill':value['metrics']['kill0_checks']+=2
            elif kind=='outcome':value['pending_rechecks'][0]['outcome']='ASSUME_GONE'
            else:value['pending_rechecks'].pop()
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)


class HistoricalScopeTests(unittest.TestCase):
    def test_saved_frontier_failure_remains_failed_and_cannot_claim_new_probe(self):
        value=prior.held_refusal(after_frontier=True);original=deepcopy(value)
        result=r.validate_saved_frontier_refusal(value,owner_pid=100,direct_pid=101,pgid=101)
        self.assertEqual(result['saved_outcome'],'REFUSED')
        self.assertFalse(result['post_yield_check_observed'] or result['hypothetical_success_claimed'])
        self.assertEqual(value,original)
        with self.assertRaises(r.Refusal):r.validate_refusal_evidence(value)
        value['pending_protocol']=r.PROTOCOL
        with self.assertRaises(r.Refusal):r.validate_saved_frontier_refusal(value)


if __name__=='__main__':unittest.main()
