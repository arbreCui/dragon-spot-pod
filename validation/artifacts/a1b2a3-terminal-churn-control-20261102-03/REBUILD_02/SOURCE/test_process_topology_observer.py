"""Scripted kernel-only checks: no native call, child, file fixture or sleep."""
import copy
import errno
import unittest
from unittest.mock import patch
import process_topology_observer as m
import test_process_churn_observer as prior

row,raw=prior.row,prior.raw


class Fixture(prior.Fixture):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.backend=m.Backend(self.check,api=self.api,kill0=self.kill,clock=self.clock,
                              uid=501,ruid=501,sleep=self.sleeps.append)


def stable_frame():
    return dict(rows={'100':row(100,1,100),'101':row(101,100,101)},
                children={'100':[101],'101':[]},group=[101],complete=True)


def expanded_frame():
    value=stable_frame();value['rows']['102']=row(102,101,101)
    value['children']['101']=[102];value['children']['102']=[];value['group'].append(102)
    return value


def birth_fixture(two=False):
    f=Fixture({100:row(100,1,100),101:row(101,100,101)})
    def birth102():
        f.api.rows[102]=row(102,101,101,4097)
        return [101]
    sequence=[birth102]
    if two:
        def birth103():
            f.api.rows[103]=row(103,102,101,8193)
            return [101,102]
        sequence += [[101,102],birth103]
    f.api.lists[(m.old.PGRP_ONLY,101)]=sequence
    return f


class PredicateTests(unittest.TestCase):
    def test_pure_new_task_and_stale_group_have_exact_added_relations(self):
        a,b=stable_frame(),expanded_frame()
        self.assertEqual(m.pure_additions(a,b,100,101,101,{}),[['group',101,102],['child',101,102]])
        a=copy.deepcopy(b);a['group']=[101]
        self.assertEqual(m.pure_additions(a,b,100,101,101,{}),[['group',101,102]])
        self.assertIsNone(m.pure_additions(b,b,100,101,101,{}))

    def test_removal_reparent_group_identity_or_incomplete_is_not_an_addition(self):
        for kind in ('removed','reparent','group','start','uid','missing-list','unread','contradiction'):
            a,b=stable_frame(),expanded_frame()
            if kind=='removed':b['rows'].pop('101');b['children'].pop('101')
            elif kind=='reparent':b['rows']['101']['ppid']=1
            elif kind=='group':b['rows']['101']['pgid']=999
            elif kind=='start':b['rows']['101']['start_sec']+=1
            elif kind=='uid':b['rows']['101']['uid']+=1
            elif kind=='missing-list':b['children']['100']=[]
            elif kind=='unread':b['complete']=False
            else:a['children']['100']=[102]
            with self.subTest(kind=kind):self.assertIsNone(m.pure_additions(a,b,100,101,101,{}))


class BackendTests(unittest.TestCase):
    def test_stable_no_credit_or_authority_and_original_limits(self):
        f=Fixture();v=f.snapshot()
        self.assertEqual(v['rows'],[(100,1,100,1),(101,100,101,1),(102,101,101,1)])
        self.assertEqual(v['topology_evidence'],[]);self.assertEqual(v['topology_repair_records'],[])
        self.assertEqual(v['metrics']['proven_addition_repairs'],0)
        self.assertEqual((m.MAX_BATCHES,m.MAX_EVENTS,m.MAX_EVIDENCE_BYTES,m.RSS_LIMIT),(3,16,65536,512*2**20))
        self.assertFalse(v['child_process_started']);self.assertFalse(v['group_cleanup_modified'])
        self.assertFalse(v['execution_admitted'])

    def test_stale_group_addition_restarts_both_complete_closures(self):
        f=birth_fixture();v=f.snapshot()
        self.assertEqual((v['metrics']['batches'],v['metrics']['proven_addition_repairs'],v['retries']),(1,1,0))
        self.assertEqual(v['topology_evidence'][0]['stage'],'first_closure')
        self.assertEqual(v['topology_evidence'][0]['reason'],'known_active_group_member_missing_from_filter')
        self.assertEqual(v['topology_repair_records'],[dict(event_seq=1,batch=1,restart_from='first_closure')])
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),4)
        self.assertTrue(v['two_complete_closures_verified'] and v['final_identity_membership_verified'])

    def test_two_new_generations_are_bounded_same_batch_repairs(self):
        f=birth_fixture(two=True);v=f.snapshot()
        self.assertEqual(v['metrics']['proven_addition_repairs'],2)
        self.assertEqual(v['metrics']['batches'],1)
        self.assertEqual([r[0] for r in v['rows']],[100,101,102,103])
        self.assertEqual(v['rss_bytes'],2*1024+5*1024+9*1024)
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),6)

    def test_between_two_consistent_closures_addition_restarts_full_pass(self):
        f=Fixture({100:row(100,1,100),101:row(101,100,101)})
        def birth():f.api.rows[102]=row(102,101,101);return []
        f.api.lists[(m.old.PPID_ONLY,101)]=[birth]
        v=f.snapshot();event=v['topology_evidence'][0]
        self.assertEqual(event['stage'],'closure_comparison')
        self.assertEqual(event['added_relations'],[['group',101,102],['child',101,102]])
        self.assertEqual(v['metrics']['batches'],1)
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),4)

    def test_saved_pending_gone_then_new_chain_pattern_keeps_original_uncertain_count(self):
        rows={27229:row(27229,884,27229,37519360),28269:row(28269,27229,28269,2736128),
              28400:row(28400,28269,28269,2834432)}
        f=Fixture(rows,27229,28269)
        f.api.tasks[28400]=[OSError(errno.ESRCH,'pending'),f.disappear(28400)]
        f.kill_scripts[28400]=[None,OSError(errno.ESRCH,'gone')]
        def birth_parent():
            f.api.rows[28405]=row(28405,28269,28269,2375680)
            return [28269]
        def birth_children():
            f.api.rows[28406]=row(28406,28405,28269,933888)
            f.api.rows[28407]=row(28407,28405,28269,1163264)
            return [28269,28405]
        f.api.lists[(m.old.PGRP_ONLY,28269)]=[[28269,28400],birth_parent,[28269,28405],birth_children]
        v=f.snapshot()
        self.assertEqual([e['decision'] for e in v['exit_boundary_evidence']],['PENDING_RESCAN','CONFIRMED_GONE'])
        self.assertEqual((v['metrics']['batches'],v['metrics']['instability_retries'],v['metrics']['confirmed_exit_repairs'],
                          v['metrics']['proven_addition_repairs']),(2,1,1,2))
        self.assertEqual(v['rss_bytes'],44728320)
        self.assertEqual([e['decision'] for e in v['topology_evidence']],['UNCERTAIN','PROVEN_ADDITION','PROVEN_ADDITION'])
        self.assertEqual(f.sleeps,[.002])

    def test_previous_high_reading_remains_charged_after_addition_refresh(self):
        f=birth_fixture();f.api.tasks[102]=[row(102,101,101,128*2**20),row(102,101,101,1024)]
        v=f.snapshot();self.assertEqual(v['rss_bytes'],128*2**20+2048)
        self.assertEqual(v['observed_identities']['102']['rss_observed_bytes'][0],128*2**20)

    def test_strict512_crossing_during_refresh_stops_with_conservative_partial(self):
        f=birth_fixture();f.api.tasks[102]=[row(102,101,101,512*2**20-2048)]
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        self.assertEqual(caught.exception.observation_evidence['partial_observed']['rss_bytes'],512*2**20)

    def test_permission_shortread_and_pid_reuse_never_become_additions(self):
        for error in (OSError(errno.EPERM,'denied'),OSError(errno.EIO,'short'),m.Refusal('short task')):
            f=birth_fixture();f.api.tasks[102]=[error]
            with self.subTest(error=str(error)),self.assertRaises(m.Refusal) as caught:f.snapshot()
            self.assertEqual(caught.exception.observation_evidence['metrics']['proven_addition_repairs'],0)
        f=birth_fixture();f.api.tasks[102]=[row(102,101,101),row(102,101,101,start=999)]
        with self.assertRaisesRegex(m.Refusal,'identity reused'):f.snapshot()

    def test_unknown_missing_group_members_never_get_a_pure_addition_credit(self):
        f=Fixture();f.api.lists[(m.old.PGRP_ONLY,101)]=[[101]]*6
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        e=caught.exception.observation_evidence
        self.assertEqual(e['metrics']['instability_retries'],3)
        self.assertEqual(e['metrics']['proven_addition_repairs'],0)
        self.assertEqual(len(e['retry_reasons']),3)
        self.assertEqual([v['decision'] for v in e['topology_evidence']],['UNCERTAIN']*3)
        self.assertTrue(all(v['before']['group']==v['after']['group']==[101] for v in e['topology_evidence']))

    def test_held_pending_three_batches_keeps_all_original_reasons(self):
        f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held')]*3
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        v=caught.exception.observation_evidence
        self.assertEqual(v['metrics']['batches'],3)
        self.assertEqual(v['metrics']['proven_addition_repairs'],0)
        self.assertEqual(v['pending_pids'],[102])
        self.assertEqual(len(v['topology_evidence']),3)
        self.assertTrue(all(e['decision']=='UNCERTAIN' and 'ESRCH' in e['reason'] for e in v['topology_evidence']))

    def test_final_membership_change_never_bypasses_two_new_closures(self):
        f=Fixture();original=f.api.rows[102]
        changed=row(102,101,999)
        def move():f.api.rows[102]=changed;return changed
        f.api.tasks[102]=[original,original,move]
        v=f.snapshot();self.assertEqual(v['metrics']['proven_addition_repairs'],0)
        self.assertEqual(v['metrics']['batches'],2)
        self.assertEqual(v['topology_evidence'][0]['stage'],'final_task')
        self.assertEqual(f.api.calls.count(('list',m.old.PGRP_ONLY,101)),4)

    def test_exit_during_addition_refresh_preserves_interrupted_boundary(self):
        f=birth_fixture();f.api.tasks[102]=[row(102,101,101),f.disappear(102)]
        f.kill_scripts[102]=[OSError(errno.ESRCH,'gone')]
        v=f.snapshot();self.assertEqual(v['metrics']['confirmed_exit_repairs'],1)
        self.assertEqual(v['metrics']['proven_addition_repairs'],0)
        self.assertEqual(v['topology_evidence'][0]['decision'],'INTERRUPTED')
        self.assertEqual(v['topology_evidence'][0]['interruption']['type'],'_Vanished')

    def test_direct_raw_wait_and_group_cleanup_contract_stays_original(self):
        f=Fixture({100:row(100,1,100),101:row(101,100,101)})
        f.api.tasks[101]=[OSError(errno.ESRCH,'direct')]
        f.kill_scripts[101]=[None,OSError(errno.ESRCH,'gone')]
        def reap(pid):f.api.rows.pop(pid);return raw(pid,True)
        v=f.snapshot(reap)
        self.assertEqual(v['gone_evidence']['101'],raw(101,True))
        self.assertEqual(v['rows'],[(100,1,100,1)])
        self.assertFalse(v['group_cleanup_modified'])

    def test_same_pid_relation_cannot_purchase_repeated_restart_credit(self):
        f=birth_fixture();f.api.lists[(m.old.PGRP_ONLY,101)]+=[[101,102],[101]]
        with self.assertRaisesRegex(m.Refusal,'same addition') as caught:f.snapshot()
        self.assertEqual(caught.exception.observation_evidence['metrics']['proven_addition_repairs'],1)

    def test_shared_seventeenth_boundary_refuses_with_explicit_unrecorded_operation(self):
        f=Fixture({100:row(100,1,100),101:row(101,100,101),**{i:row(i,101,101) for i in range(200,217)}})
        for pid in range(200,217):
            f.api.tasks[pid]=[f.disappear(pid)];f.kill_scripts[pid]=[OSError(errno.ESRCH,'gone')]
        with self.assertRaisesRegex(m.Refusal,'sixteen') as caught:f.snapshot()
        value=caught.exception.observation_evidence
        self.assertEqual(len(value['exit_boundary_evidence']),16)
        self.assertEqual(value['unrecorded_boundary']['pid'],216)
        self.assertFalse(value['complete'])

    def test_capacity_failure_retains_usable_rss_and_never_invents_full_history(self):
        f=birth_fixture()
        original=f.backend._event
        def huge(*args,**kwargs):
            event=original(*args,**kwargs);event['reason']='x'*70000
            return event
        f.backend._event=huge
        with self.assertRaises(m.Refusal) as caught:f.snapshot()
        value=caught.exception.observation_evidence
        self.assertEqual(value['status'],'REFUSED_EVIDENCE_CAPACITY')
        self.assertEqual(value['partial_observed']['rss_bytes'],7168)
        self.assertFalse(value['topology_evidence_complete'])
        self.assertLessEqual(len(m.canonical(value)),65536)

    def test_caller_clock_refusal_stops_all_progress(self):
        f=birth_fixture();checks=0
        def check():
            nonlocal checks
            checks+=1
            if checks==30:raise TimeoutError('original owner clock')
        f.backend.check=check
        with self.assertRaises(TimeoutError) as caught:f.snapshot()
        self.assertFalse(caught.exception.observation_evidence['complete'])


if __name__=='__main__':unittest.main()
