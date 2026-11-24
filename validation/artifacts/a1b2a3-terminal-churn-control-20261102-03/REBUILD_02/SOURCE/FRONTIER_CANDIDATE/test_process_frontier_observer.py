"""Memory-only scripted-kernel and fixed failed-frame regression cases."""
from copy import deepcopy
import errno
import json
import unittest
import process_frontier_observer as m
import test_process_topology_observer as inherited
row,raw=inherited.row,inherited.raw


class Fixture(inherited.Fixture):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.backend=m.Backend(self.check,api=self.api,kill0=self.kill,clock=self.clock,
            uid=501,ruid=501,sleep=self.sleeps.append)


def staggered_fixture(frontiers=1,*,births=None):
    f=Fixture({100:row(100,1,100),101:row(101,100,101)})
    total=frontiers*2 if births is None else births
    script=[]
    for index in range(total):
        pid=102+index
        def addition(pid=pid):
            original=sorted(p for p,r in f.api.rows.items() if r['pgid']==101)
            f.api.rows[pid]=row(pid,pid-1,101,1024+pid)
            return original
        script.append(addition)
    f.api.lists[(m.old.PGRP_ONLY,101)]=script
    return f


SAVED_BATCH2=json.loads(r'''{"saved_build_sha256":"2729c250900c503b14f8990a266f6fdd26769feee61c0ea491bd75edfd1ced7e","saved_build_status":"FAIL_BUILD_RETAINED_NO_TRANSPORT","saved_decision":"UNCERTAIN","owner":30670,"direct":31710,"before":{"children":{"30670":[31710],"31710":[33011],"33011":[33012],"33012":[]},"complete":true,"group":[31710,33011],"rows":{"30670":{"pgid":30670,"pid":30670,"ppid":884,"resident_bytes":47693824,"ruid":501,"start_sec":1793585896,"start_usec":24,"uid":501},"31710":{"pgid":31710,"pid":31710,"ppid":30670,"resident_bytes":3555328,"ruid":501,"start_sec":1793585932,"start_usec":834125,"uid":501},"33011":{"pgid":31710,"pid":33011,"ppid":31710,"resident_bytes":2375680,"ruid":501,"start_sec":1793585970,"start_usec":95410,"uid":501},"33012":{"pgid":31710,"pid":33012,"ppid":33011,"resident_bytes":0,"ruid":501,"start_sec":1793585970,"start_usec":97974,"uid":501}}},"after":{"children":{"30670":[31710],"31710":[33011],"33011":[33012,33013],"33012":[],"33013":[]},"complete":true,"group":[31710,33011,33012],"rows":{"30670":{"pgid":30670,"pid":30670,"ppid":884,"resident_bytes":47693824,"ruid":501,"start_sec":1793585896,"start_usec":24,"uid":501},"31710":{"pgid":31710,"pid":31710,"ppid":30670,"resident_bytes":3555328,"ruid":501,"start_sec":1793585932,"start_usec":834125,"uid":501},"33011":{"pgid":31710,"pid":33011,"ppid":31710,"resident_bytes":2375680,"ruid":501,"start_sec":1793585970,"start_usec":95410,"uid":501},"33012":{"pgid":31710,"pid":33012,"ppid":33011,"resident_bytes":1818624,"ruid":501,"start_sec":1793585970,"start_usec":97974,"uid":501},"33013":{"pgid":31710,"pid":33013,"ppid":33011,"resident_bytes":1802240,"ruid":501,"start_sec":1793585970,"start_usec":98256,"uid":501}}}}''')


class PredicateTests(unittest.TestCase):
    def test_actual_failed_frame_difference_explained_without_reclassifying_saved_build(self):
        v=SAVED_BATCH2;a,b=v['before'],v['after']
        self.assertEqual(v['saved_build_status'],'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        self.assertEqual(v['saved_decision'],'UNCERTAIN')
        self.assertEqual(m.raw_holes(a,v['owner'],v['direct'],v['direct'],{}),[['group',31710,33012]])
        self.assertEqual(m.raw_holes(b,v['owner'],v['direct'],v['direct'],{}),[['group',31710,33013]])
        self.assertIsNone(m.parent.pure_additions(a,b,v['owner'],v['direct'],v['direct'],{}))
        self.assertEqual(m.frontier_additions(a,b,v['owner'],v['direct'],v['direct'],{}),
            [['group',31710,33012],['child',33011,33013]])
        self.assertEqual(a['rows']['33012']['resident_bytes'],0)
        self.assertEqual(b['rows']['33012']['resident_bytes'],1818624)
        self.assertEqual(v['saved_decision'],'UNCERTAIN')

    def test_no_missing_old_identity_or_relation_can_be_treated_as_frontier(self):
        for kind in ('remove','identity','uid','reparent','regroup','shrink-group','shrink-child','false-parent','partial'):
            v=deepcopy(SAVED_BATCH2);a,b=v['before'],v['after']
            if kind=='remove':b['rows'].pop('33012');b['children'].pop('33012')
            elif kind=='identity':b['rows']['33012']['start_usec']+=1
            elif kind=='uid':b['rows']['33012']['uid']+=1
            elif kind=='reparent':b['rows']['33012']['ppid']=31710
            elif kind=='regroup':b['rows']['33012']['pgid']=33012
            elif kind=='shrink-group':b['group'].remove(33011)
            elif kind=='shrink-child':b['children']['33011'].remove(33012)
            elif kind=='false-parent':b['children']['31710']=[33012]
            else:b['complete']=False
            with self.subTest(kind=kind):self.assertIsNone(m.frontier_additions(a,b,v['owner'],v['direct'],v['direct'],{}))

    def test_all_old_holes_must_be_filled_and_next_hole_needs_a_new_actual_pid(self):
        for kind in ('old-unfilled','no-new-pid','closed','unread','unknown-owned'):
            v=deepcopy(SAVED_BATCH2);a,b=v['before'],v['after']
            if kind=='old-unfilled':b['group'].remove(33012)
            elif kind=='no-new-pid':a=deepcopy(b)
            elif kind=='closed':b['group'].append(33013)
            elif kind=='unread':b['rows'].pop('33013')
            else:b['rows']['33013']['ppid']=1
            with self.subTest(kind=kind):self.assertIsNone(m.frontier_additions(a,b,v['owner'],v['direct'],v['direct'],{}))

    def test_missing33007_is_not_invented_as_confirmed_absence(self):
        v=deepcopy(SAVED_BATCH2);a,b=v['before'],v['after']
        a['rows']['33007']=row(33007,31710,31710,2899968)
        a['children']['33007']=[];a['children']['31710'].append(33007);a['group'].append(33007)
        self.assertIsNone(m.frontier_additions(a,b,v['owner'],v['direct'],v['direct'],{}))


class BackendTests(unittest.TestCase):
    def test_staggered_raw_filters_grant_restart_only_then_two_complete_closures(self):
        f=staggered_fixture();v=f.snapshot()
        self.assertEqual(v['metrics']['proven_frontier_repairs'],1)
        self.assertEqual(v['metrics']['proven_addition_repairs'],0)
        self.assertEqual(v['metrics']['batches'],1);self.assertEqual(v['retries'],0)
        self.assertEqual(v['topology_evidence'][0]['decision'],'PROVEN_FRONTIER')
        event=v['topology_evidence'][0]
        self.assertIsNotNone(m.parent.frame_reason(event['after'],100,101,101,{}))
        self.assertTrue(v['two_complete_closures_verified'] and v['final_identity_membership_verified'])
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),4)
        self.assertEqual([r[0] for r in v['rows']],[100,101,102,103])
        self.assertFalse(v['execution_admitted']);self.assertFalse(v['group_cleanup_modified'])

    def test_several_actual_new_frontiers_each_consume_an_evidence_slot(self):
        f=staggered_fixture(3);v=f.snapshot()
        self.assertEqual(v['metrics']['proven_frontier_repairs'],3)
        self.assertEqual(v['metrics']['batches'],1)
        self.assertEqual(len(v['topology_repair_records']),3)
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),8)

    def test_frontier_and_closed_addition_have_separate_counters(self):
        v=staggered_fixture(births=3).snapshot()
        self.assertEqual([e['decision'] for e in v['topology_evidence']],['PROVEN_FRONTIER','PROVEN_ADDITION'])
        self.assertEqual(v['metrics']['proven_frontier_repairs'],1)
        self.assertEqual(v['metrics']['proven_addition_repairs'],1)

    def test_exact_stable_path_unchanged_and_inherited_source_unmodified(self):
        v=Fixture().snapshot()
        self.assertEqual(v['metrics']['proven_frontier_repairs'],0)
        self.assertEqual((m.MAX_BATCHES,m.MAX_EVENTS,m.MAX_EVIDENCE_BYTES,m.RSS_LIMIT),(3,16,65536,512*2**20))
        self.assertNotIn('frontier_boundary',m.parent.POLICY)
        self.assertEqual(v['topology_evidence'],[])

    def test_prior_rss_max_and_zero_actual_read_are_both_preserved(self):
        f=staggered_fixture();f.api.tasks[102]=[row(102,101,101,0),row(102,101,101,128*2**20),row(102,101,101,1)]
        v=f.snapshot();p=v['observed_identities']['102']
        self.assertEqual(p['rss_observed_bytes'][:3],[0,128*2**20,1])
        self.assertEqual(p['charged_bytes'],128*2**20)
        self.assertGreater(v['rss_bytes'],128*2**20)

    def test_strict512_refuses_even_during_frontier_refresh(self):
        f=staggered_fixture();f.api.tasks[103]=[row(103,102,101,512*2**20)]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        self.assertGreaterEqual(caught.exception.observation_evidence['partial_observed']['rss_bytes'],512*2**20)

    def test_persistent_pending_still_consumes_only_original_three_uncertain_batches(self):
        f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held')]*3
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        v=caught.exception.observation_evidence
        self.assertEqual(v['metrics']['instability_retries'],3)
        self.assertEqual(v['metrics']['proven_frontier_repairs'],0)
        self.assertEqual(v['pending_pids'],[102])

    def test_frontier_does_not_skip_final_task_failure(self):
        f=staggered_fixture()
        f.api.tasks[103]=[row(103,102,101)]*3+[OSError(errno.ESRCH,'held')]*3
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        v=caught.exception.observation_evidence
        self.assertEqual(v['metrics']['proven_frontier_repairs'],1)
        self.assertEqual(v['metrics']['instability_retries'],3)
        self.assertEqual(v['pending_pids'],[103])
        self.assertFalse(v['complete'])

    def test_permission_shortread_pid_reuse_never_purchase_frontier_credit(self):
        for failure in (OSError(errno.EPERM,'denied'),OSError(errno.EIO,'short'),m.Refusal('short task read')):
            f=staggered_fixture();f.api.tasks[103]=[failure]
            with self.subTest(failure=str(failure)),self.assertRaises(m.Refusal) as caught:f.snapshot()
            self.assertEqual(caught.exception.observation_evidence['metrics']['proven_frontier_repairs'],0)
        f=staggered_fixture();f.api.tasks[102]=[row(102,101,101),row(102,101,101,start=999)]
        with self.assertRaisesRegex(m.Refusal,'identity reused'):f.snapshot()

    def test_continual_births_stop_at_original_count_or_byte_gate(self):
        f=staggered_fixture(17)
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        v=caught.exception.observation_evidence
        self.assertLessEqual(v['metrics']['proven_frontier_repairs'],16)
        self.assertLessEqual(len(m.canonical(v)),65536)
        self.assertFalse(v['complete'])

    def test_repeated_same_increment_is_rejected_across_frontier_and_closed_classes(self):
        f=staggered_fixture()
        # Initial frontier credits group102/child103; the next fresh sample
        # deliberately omits102 again, although no new process appears.
        f.api.lists[(m.old.PGRP_ONLY,101)].append([101,103])
        with self.assertRaisesRegex(m.Refusal,'same addition'):f.snapshot()

    def test_capacity_failure_keeps_rss_and_explicit_unqualified_frontier_count(self):
        f=staggered_fixture();original=f.backend._event
        def large(*args,**kwargs):
            result=original(*args,**kwargs);result['reason']='x'*70000;return result
        f.backend._event=large
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        v=caught.exception.observation_evidence
        self.assertEqual(v['status'],'REFUSED_EVIDENCE_CAPACITY')
        self.assertEqual(v['metrics']['proven_frontier_repairs'],1)
        self.assertGreater(v['partial_observed']['rss_bytes'],0)
        self.assertFalse(v['topology_evidence_complete'])
        self.assertLessEqual(len(m.canonical(v)),65536)

    def test_shared_clock_is_still_checked_inside_new_restarts(self):
        f=staggered_fixture(3);calls=0
        def check():
            nonlocal calls
            calls+=1
            if calls==40:raise TimeoutError('original owner deadline')
        f.backend.check=check
        with self.assertRaises(TimeoutError) as caught:f.snapshot()
        self.assertFalse(caught.exception.observation_evidence['complete'])


if __name__=='__main__':unittest.main()
