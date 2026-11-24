"""Independent mutation checks on scripted evidence; no real process or file IO."""
from copy import deepcopy
import errno
import unittest
import process_topology_evidence as r
import process_topology_observer as observer
from test_process_topology_observer import Fixture,birth_fixture,row,raw
import test_process_churn_evidence as prior_fixture


def snapshot(repairs=0,*,pending=False,direct_gone=False):
    """Compatible frozen binding fixture, projected into the new exact protocol."""
    value=prior_fixture.snapshot(repairs,pending=pending,direct_gone=direct_gone)
    value['metrics']['proven_addition_repairs']=0
    value['topology_evidence']=[];value['topology_repair_records']=[]
    if pending:
        original=next(e for e in value['exit_boundary_evidence'] if e['decision']=='PENDING_RESCAN')
        value['topology_evidence']=[dict(seq=1,batch=1,stage='pending_reconciliation',
            reason=value['retry_reasons'][0]['message'],before=dict(rows={},children={},group=[],complete=False),
            after=None,decision='UNCERTAIN',added_relations=[],
            started_monotonic=original['started_monotonic'],finished_monotonic=original['finished_monotonic'],
            interruption=None,partial_observed=deepcopy(original['partial_observed']))]
    return value


def accepted():return birth_fixture(two=True).snapshot()

def held_refusal():
    f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'held')]*3
    try:f.snapshot()
    except observer.Refusal as error:return error.observation_evidence
    raise AssertionError('negative fixture unexpectedly accepted')


class SnapshotTests(unittest.TestCase):
    def validate(self,value):return r.validate_snapshot(value,owner_pid=100,direct_pid=101,uid=501,ruid=501)

    def test_independently_recomputes_two_proved_additions_and_full_rss_union(self):
        value=accepted();result=self.validate(value)
        self.assertEqual(result['proven_addition_repairs'],2)
        self.assertEqual(result['batches'],1)
        self.assertEqual(result['rss_bytes'],value['rss_bytes'])
        self.assertFalse(result['native_authenticated']);self.assertFalse(result['execution_admitted'])
        self.assertFalse(result['all_sampling_history_replayed'])

    def test_legacy_binding_fixture_roles_keep_actual_exit_and_pending_contracts(self):
        for repairs,pending,direct in ((0,False,False),(2,False,False),(1,True,False),(0,False,True)):
            value=snapshot(repairs,pending=pending,direct_gone=direct)
            checked=r.validate_snapshot(value,owner_pid=100,direct_pid=200,uid=501,ruid=501)
            self.assertEqual(checked['proven_addition_repairs'],0)
            self.assertEqual(checked['uncertain_boundaries'],int(pending))

    def test_stable_projection_keeps_original_churn_fields_and_authority(self):
        value=Fixture().snapshot();result=self.validate(value)
        self.assertEqual(result['topology_boundaries'],0)
        self.assertEqual(result['uncertain_boundaries'],0)
        self.assertEqual(result['proven_addition_repairs'],0)

    def test_missing_reordered_repair_or_stale_metrics_rejected(self):
        for kind in ('missing-event','missing-repair','reverse','counter','wrong-stage','old-schema','extra-field'):
            value=accepted()
            if kind=='missing-event':value['topology_evidence'].pop()
            elif kind=='missing-repair':value['topology_repair_records'].pop()
            elif kind=='reverse':value['topology_repair_records'].reverse()
            elif kind=='counter':value['metrics']['proven_addition_repairs']=0
            elif kind=='wrong-stage':value['topology_repair_records'][0]['restart_from']='final_task'
            elif kind=='old-schema':value.pop('topology_evidence')
            else:value['topology_evidence'][0]['native_authenticated']=True
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_false_additions_missing_old_members_and_relation_changes_rejected(self):
        for kind in ('missing-old','reparent','pgid','uid','start','unread','wrong-list','missing-list','empty','falsified-task'):
            value=accepted();event=value['topology_evidence'][0];after=event['after'];before=event['before']
            if kind=='missing-old':after['rows'].pop('101');after['children'].pop('101')
            elif kind=='reparent':after['rows']['101']['ppid']=1
            elif kind=='pgid':after['rows']['101']['pgid']=77
            elif kind=='uid':after['rows']['102']['uid']=502
            elif kind=='start':after['rows']['102']['start_sec']+=1
            elif kind=='unread':after['complete']=False
            elif kind=='wrong-list':after['children']['100']=[]
            elif kind=='missing-list':after['children'].pop('102')
            elif kind=='empty':event['before']=deepcopy(after)
            else:after['rows']['102']['resident_bytes']=12345
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_list_order_duplicates_and_unknown_rows_rejected(self):
        for kind in ('duplicate','order','unknown','row-key','bool','incomplete'):
            value=accepted();frame=value['topology_evidence'][0]['after']
            if kind=='duplicate':frame['group'].append(102)
            elif kind=='order':frame['group'].reverse()
            elif kind=='unknown':frame['children']['101'].append(999)
            elif kind=='row-key':frame['rows']['102']['pid']=103
            elif kind=='bool':frame['rows']['102']['resident_bytes']=True
            else:frame['complete']=True;frame['children'].pop('100')
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_actual_task_reading_and_partial_rss_may_not_be_dropped(self):
        for kind in ('frame','identity','rss','prefix','peak'):
            value=accepted();event=value['topology_evidence'][0]
            if kind=='frame':event['before']['rows']['102']['resident_bytes']+=99
            elif kind=='identity':event['partial_observed']['identities']['102']['identity'][3]+=1
            elif kind=='rss':event['partial_observed']['rss_bytes']+=1024
            elif kind=='prefix':event['partial_observed']['identities']['102']['rss_observed_bytes'][0]+=1
            else:value['rss_bytes']-=1024
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_uncertain_boundary_records_are_complete_and_not_repair_credits(self):
        f=Fixture();f.api.tasks[102]=[OSError(errno.ESRCH,'pending'),f.api.rows[102]]
        value=f.snapshot();self.assertEqual(self.validate(value)['uncertain_boundaries'],1)
        for kind in ('reason','missing','batch','credited','zero','clock'):
            bad=deepcopy(value);event=bad['topology_evidence'][0]
            if kind=='reason':event['reason']='unrelated generic reason'
            elif kind=='missing':bad['topology_evidence']=[]
            elif kind=='batch':event['batch']=2
            elif kind=='credited':event['decision']='PROVEN_ADDITION'
            elif kind=='zero':event['reason']=''
            else:event['finished_monotonic']=float('nan')
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(bad)

    def test_complete_pass_and_strict_memory_gate_never_inferred_from_no_pending(self):
        for kind in ('first-second','final','rss','current','repair'):
            value=accepted()
            if kind=='first-second':value['two_complete_closures_verified']=False
            elif kind=='final':value['final_identity_membership_verified']=False
            elif kind=='rss':value['rss_bytes']=512*2**20
            elif kind=='current':value['rows'].pop()
            else:value['topology_evidence'][0]['decision']='INTERRUPTED'
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):self.validate(value)

    def test_retained_added_identity_cannot_buy_another_identical_credit(self):
        value=accepted();event=deepcopy(value['topology_evidence'][0]);event['seq']=2
        value['topology_evidence'][1]=event
        value['topology_repair_records'][1]['event_seq']=2
        with self.assertRaises(r.Refusal):self.validate(value)


class RefusalTests(unittest.TestCase):
    def test_three_uncertain_batches_keep_exact_failure_reason_and_stage(self):
        value=held_refusal();result=r.validate_refusal_evidence(value,owner_pid=100,direct_pid=101,pgid=101)
        self.assertEqual(result['uncertain_boundaries'],3)
        self.assertFalse(result['native_authenticated'])
        self.assertEqual([e['stage'] for e in value['topology_evidence']],['first_closure','pending_reconciliation','pending_reconciliation'])
        self.assertEqual(value['pending_pids'],[102])

    def test_deleted_failure_reason_relabelled_stage_or_wrong_owner_refused(self):
        for kind in ('reason','stage','count','owner','last-frame','unknown'):
            value=held_refusal()
            if kind=='reason':value['retry_reasons'].pop()
            elif kind=='stage':value['topology_evidence'][0]['stage']='assumed-stable'
            elif kind=='count':value['metrics']['instability_retries']=2
            elif kind=='owner':value['owner_pid']=999
            elif kind=='last-frame':value['last_frame']['children']={'999':[]}
            else:value['unrecorded_boundary']={'pid':999}
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):
                r.validate_refusal_evidence(value,owner_pid=100,direct_pid=101,pgid=101)

    def test_failure_after_proven_addition_can_be_replayed_without_promoting_scope(self):
        f=birth_fixture();script=f.api.lists[(observer.old.PGRP_ONLY,101)]
        script.extend([[101,102],OSError(errno.EPERM,'later enumeration denied')])
        with self.assertRaises(observer.Refusal) as caught:f.snapshot()
        value=caught.exception.observation_evidence
        result=r.validate_refusal_evidence(value,owner_pid=100,direct_pid=101,pgid=101)
        self.assertEqual(result['proven_addition_repairs'],1)
        self.assertFalse(result['native_authenticated'])
        self.assertFalse(result['execution_admitted'])

    def test_capacity_keeps_rss_scalar_with_explicit_incomplete_rows_and_streams(self):
        f=birth_fixture();original=f.backend._event
        def huge(*args,**kwargs):
            value=original(*args,**kwargs);value['reason']='x'*70000;return value
        f.backend._event=huge
        with self.assertRaises(observer.Refusal) as caught:f.snapshot()
        value=caught.exception.observation_evidence
        result=r.validate_refusal_evidence(value)
        self.assertEqual(result['partial_rss_bytes'],7168)
        self.assertFalse(result['topology_evidence_complete'])
        self.assertFalse(result['rss_rows_recomputed'])
        for kind in ('rss','count','digest','complete'):
            bad=deepcopy(value)
            if kind=='rss':bad['partial_observed']['rss_bytes']=0
            elif kind=='count':bad['proven_addition_repairs']+=1
            elif kind=='digest':bad['topology_evidence_sha256']='not-sha'
            else:bad['topology_evidence_complete']=True
            with self.subTest(kind=kind),self.assertRaises(r.Refusal):r.validate_refusal_evidence(bad)


if __name__=='__main__':unittest.main()
