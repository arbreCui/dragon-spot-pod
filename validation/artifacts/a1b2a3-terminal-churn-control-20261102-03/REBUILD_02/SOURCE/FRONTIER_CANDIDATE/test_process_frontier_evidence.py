"""Independent in-memory replay; stored frontier evidence never grants execution."""
from copy import deepcopy
import errno
import unittest
from unittest.mock import patch
import process_frontier_evidence as r
import process_frontier_observer as observer
from test_process_frontier_observer import Fixture,staggered_fixture,SAVED_BATCH2,row


def accepted(frontiers=1):return staggered_fixture(frontiers).snapshot()


def held_refusal(*,after_frontier=False):
    f=staggered_fixture() if after_frontier else Fixture()
    pid=103 if after_frontier else 102
    f.api.tasks[pid]=([row(103,102,101)]*3 if after_frontier else [])+[OSError(errno.ESRCH,'held')]*3
    try:f.snapshot()
    except observer.Refusal as error:return error.observation_evidence
    raise AssertionError('held task must not produce a complete snapshot')


def capacity_refusal():
    f=staggered_fixture();original=f.backend._event
    def huge(*args,**kwargs):
        value=original(*args,**kwargs);value['reason']='x'*70000;return value
    f.backend._event=huge
    try:f.snapshot()
    except observer.Refusal as error:return error.observation_evidence
    raise AssertionError('oversized evidence cannot produce a complete snapshot')


class SnapshotTests(unittest.TestCase):
    def validate(self,value):return r.validate_snapshot(value,owner_pid=100,direct_pid=101,uid=501,ruid=501)

    def test_distinct_frontier_proof_retains_final_closed_snapshot_and_rss(self):
        value=accepted(3);result=self.validate(value)
        self.assertEqual(result['proven_frontier_repairs'],3)
        self.assertEqual(result['proven_addition_repairs'],0)
        self.assertEqual(result['rss_bytes'],value['rss_bytes'])
        self.assertTrue(result['complete_pass_still_required'])
        for key in ('frontier_is_a_complete_observation','native_authenticated','execution_admitted','all_sampling_history_replayed'):
            self.assertFalse(result[key])
        self.assertEqual(result['batches'],1)
        self.assertEqual(len(value['topology_repair_records']),3)

    def test_closed_and_frontier_restart_classes_remain_separate(self):
        value=staggered_fixture(births=3).snapshot();result=self.validate(value)
        self.assertEqual(result['proven_frontier_repairs'],1)
        self.assertEqual(result['proven_addition_repairs'],1)
        self.assertEqual(value['topology_evidence'][0]['decision'],'PROVEN_FRONTIER')
        self.assertEqual(value['topology_evidence'][1]['decision'],'PROVEN_ADDITION')
        self.assertEqual(r.projection(value)['topology_repair_records'],
            [dict(event_seq=1,batch=1,restart_from='first_closure')])

    def test_unchanged_stable_path_needs_explicit_new_protocol(self):
        value=Fixture().snapshot();result=self.validate(value)
        self.assertEqual(result['proven_frontier_repairs'],0)
        with self.assertRaises(r.Refusal):r.frozen.validate_snapshot(value,owner_pid=100,direct_pid=101)
        bad=deepcopy(value);bad.pop('frontier_protocol')
        with self.assertRaises(r.Refusal):self.validate(bad)

    def test_missing_reordered_records_wrong_counter_and_extra_authority_rejected(self):
        for kind in ('missing-event','missing-repair','reverse','counter','bool','negative','restart','field','protocol','clock'):
            value=accepted(2)
            if kind=='missing-event':value['topology_evidence'].pop()
            elif kind=='missing-repair':value['topology_repair_records'].pop()
            elif kind=='reverse':value['topology_repair_records'].reverse()
            elif kind=='counter':value['metrics']['proven_frontier_repairs']=0
            elif kind=='bool':value['metrics']['proven_frontier_repairs']=True
            elif kind=='negative':value['metrics']['proven_frontier_repairs']=-1
            elif kind=='restart':value['topology_repair_records'][0]['restart_from']='final_task'
            elif kind=='field':value['topology_evidence'][0]['native_authenticated']=True
            elif kind=='protocol':value['frontier_protocol']='SPOT_PROCESS_TOPOLOGY_BOUNDARY_EVIDENCE_V1'
            else:value['topology_evidence'][0]['finished_monotonic']=float('nan')
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_frontier_is_not_a_closed_expansion_or_an_uncertain_batch(self):
        for decision in ('PROVEN_ADDITION','UNCERTAIN','INTERRUPTED','UNKNOWN'):
            value=accepted();value['topology_evidence'][0]['decision']=decision
            with self.subTest(decision=decision),self.assertRaises(r.Refusal):self.validate(value)
        value=accepted();value['topology_evidence'][0]['interruption']={'type':'OSError','message':'not completed'}
        with self.assertRaises(r.Refusal):self.validate(value)

    def test_old_identity_relation_and_filter_contraction_refused_independently(self):
        for kind in ('missing','reparent','pgid','uid','start','old-hole','new-hole-old','unread','false-child','reordered','duplicate'):
            value=accepted();event=value['topology_evidence'][0];after=event['after']
            if kind=='missing':after['rows'].pop('102');after['children'].pop('102')
            elif kind=='reparent':after['rows']['102']['ppid']=100
            elif kind=='pgid':after['rows']['102']['pgid']=102
            elif kind=='uid':after['rows']['103']['uid']=502
            elif kind=='start':after['rows']['102']['start_sec']+=1
            elif kind=='old-hole':after['group'].remove(102)
            elif kind=='new-hole-old':after['children']['101']=[]
            elif kind=='unread':after['complete']=False
            elif kind=='false-child':after['children']['100'].append(103)
            elif kind=='reordered':after['group'].reverse()
            else:after['group'].append(102)
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_task_values_and_partial_conservative_rss_are_independently_retained(self):
        for kind in ('actual-reading','partial-id','partial-rss','partial-prefix','final-rss','drop-history'):
            value=accepted();event=value['topology_evidence'][0]
            if kind=='actual-reading':event['after']['rows']['103']['resident_bytes']+=999
            elif kind=='partial-id':event['partial_observed']['identities']['102']['identity'][3]+=1
            elif kind=='partial-rss':event['partial_observed']['rss_bytes']+=1024
            elif kind=='partial-prefix':event['partial_observed']['identities']['102']['rss_observed_bytes'][0]+=1
            elif kind=='final-rss':value['rss_bytes']-=1024
            else:value['observed_identities']['102']['rss_observed_bytes']=[]
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_complete_double_closure_and_final_task_may_never_be_inferred(self):
        for kind in ('closures','final','current','zero-pending','rss'):
            value=accepted()
            if kind=='closures':value['two_complete_closures_verified']=False
            elif kind=='final':value['final_identity_membership_verified']=False
            elif kind=='current':value['rows'].pop()
            elif kind=='zero-pending':value['identities'].pop('103')
            else:value['rss_bytes']=512*2**20
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_duplicate_increment_does_not_buy_another_repair_even_if_count_matches(self):
        value=accepted(2);event=deepcopy(value['topology_evidence'][0]);event['seq']=2
        event['started_monotonic']=value['topology_evidence'][1]['started_monotonic']
        event['finished_monotonic']=value['topology_evidence'][1]['finished_monotonic']
        value['topology_evidence'][1]=event
        with self.assertRaisesRegex(r.Refusal,'increment'):self.validate(value)

    def test_reader_never_uses_production_predicate_for_qualification(self):
        value=accepted();value['topology_evidence'][0]['after']['group'].remove(102)
        with patch.object(observer,'frontier_additions',return_value=[['group',101,102]]):
            with self.assertRaises(r.Refusal):self.validate(value)

    def test_shared_count_and_byte_bounds_apply_before_projection(self):
        value=accepted();event=deepcopy(value['topology_evidence'][0])
        value['topology_evidence']=[dict(event,seq=i+1) for i in range(17)]
        value['topology_repair_records']=[dict(event_seq=i+1,batch=1,restart_from='first_closure') for i in range(17)]
        value['metrics']['proven_frontier_repairs']=17
        with self.assertRaises(r.Refusal):self.validate(value)
        value=accepted();value['topology_evidence'][0]['reason']='x'*70000
        with self.assertRaises(r.Refusal):self.validate(value)


class RefusalTests(unittest.TestCase):
    def validate(self,value):return r.validate_refusal_evidence(value,owner_pid=100,direct_pid=101,pgid=101)

    def test_held_three_batches_remain_failure_without_frontier_credit(self):
        value=held_refusal();result=self.validate(value)
        self.assertEqual(result['uncertain_boundaries'],3)
        self.assertEqual(result['proven_frontier_repairs'],0)
        self.assertFalse(result['native_authenticated'])
        self.assertEqual(value['pending_pids'],[102])

    def test_final_task_failure_after_frontier_retains_both_exact_paths(self):
        value=held_refusal(after_frontier=True);result=self.validate(value)
        self.assertEqual(result['proven_frontier_repairs'],1)
        self.assertEqual(result['uncertain_boundaries'],3)
        self.assertEqual(value['pending_pids'],[103])
        self.assertFalse(result['execution_admitted'])
        self.assertEqual(value['topology_evidence'][0]['decision'],'PROVEN_FRONTIER')
        self.assertEqual(value['topology_evidence'][1]['stage'],'final_task')

    def test_failure_reason_owner_and_partial_memory_cannot_be_relabelled(self):
        for kind in ('reason','owner','stage','counter','complete','partial'):
            value=held_refusal(after_frontier=True)
            if kind=='reason':value['retry_reasons'].pop()
            elif kind=='owner':value['owner_pid']=999
            elif kind=='stage':value['topology_evidence'][0]['stage']='skip-full-closure'
            elif kind=='counter':value['metrics']['proven_frontier_repairs']=0
            elif kind=='complete':value['complete']=True
            else:value['partial_observed']['rss_bytes']=0
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_original_full_refusal_over64KiB_is_rejected_before_projection(self):
        value=held_refusal(after_frontier=True)
        value['cause']['message']+='x'*(65537-len(r.canonical(value)))
        self.assertEqual(len(r.canonical(value)),65537)
        projected=r.projection(value)
        self.assertLessEqual(len(r.canonical(projected)),65536)
        streams={key:value[key] for key in ('exit_boundary_evidence','repair_records',
                 'topology_evidence','topology_repair_records')}
        self.assertLessEqual(len(r.canonical(streams)),65536)
        # The unchanged inherited reader accepts the smaller projection; the
        # original complete record still exceeds the producer's hard bound.
        r.frozen.validate_refusal_evidence(projected,owner_pid=100,direct_pid=101,pgid=101)
        with self.assertRaisesRegex(r.Refusal,'original bounded refusal'):
            self.validate(value)

    def test_capacity_failure_keeps_rss_but_explicitly_omits_full_frontier_evidence(self):
        value=capacity_refusal();result=self.validate(value)
        self.assertEqual(result['proven_frontier_repairs'],1)
        self.assertEqual(result['partial_rss_bytes'],value['partial_observed']['rss_bytes'])
        self.assertFalse(result['rss_rows_recomputed'])
        self.assertFalse(result['frontier_evidence_complete'])
        self.assertLessEqual(len(r.canonical(value)),65536)
        for kind in ('rss','frontier','closed','count','digest','complete'):
            bad=deepcopy(value)
            if kind=='rss':bad['partial_observed']['rss_bytes']=0
            elif kind=='frontier':bad['metrics']['proven_frontier_repairs']+=1
            elif kind=='closed':bad['proven_addition_repairs']+=1
            elif kind=='count':bad['topology_repair_records_count']+=1
            elif kind=='digest':bad['topology_evidence_sha256']='bad'
            else:bad['topology_evidence_complete']=True
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(bad)


class SavedDifferenceTests(unittest.TestCase):
    def test_actual_failed_frame_is_only_difference_proof_never_a_successful_snapshot(self):
        original=deepcopy(SAVED_BATCH2);v=SAVED_BATCH2
        proof=r.frontier_relations(v['before'],v['after'],owner_pid=v['owner'],pgid=v['direct'],direct_pid=v['direct'],gone={})
        self.assertEqual(proof['holes_before'],[['group',31710,33012]])
        self.assertEqual(proof['holes_after'],[['group',31710,33013]])
        self.assertEqual(proof['new_pids'],[33013])
        self.assertEqual(proof['added_relations'],[['group',31710,33012],['child',33011,33013]])
        self.assertFalse(proof['complete_observation'])
        self.assertEqual(SAVED_BATCH2,original)
        self.assertEqual(v['saved_build_status'],'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        self.assertEqual(v['saved_decision'],'UNCERTAIN')
        with self.assertRaises(r.Refusal):r.validate_snapshot(v,owner_pid=v['owner'],direct_pid=v['direct'])

    def test_saved_frame_cannot_prove_unrecorded33007_disappearance(self):
        v=deepcopy(SAVED_BATCH2);a=v['before']
        a['rows']['33007']=row(33007,31710,31710,2899968)
        a['children']['33007']=[];a['children']['31710'].append(33007)
        a['children']['31710'].sort();a['group'].append(33007);a['group'].sort()
        with self.assertRaises(r.Refusal):r.frontier_relations(a,v['after'],owner_pid=v['owner'],pgid=v['direct'],direct_pid=v['direct'],gone={})


if __name__=='__main__':unittest.main()
