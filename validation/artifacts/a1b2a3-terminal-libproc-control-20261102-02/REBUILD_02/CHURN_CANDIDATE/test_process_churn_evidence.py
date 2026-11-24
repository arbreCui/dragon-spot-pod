"""Pure malformed-evidence and arithmetic cases; never query a real process."""
from __future__ import annotations
from copy import deepcopy
import hashlib
import unittest
import process_churn_evidence as r


def proof(pid, ppid, pgid, readings=(1025, 2048, 1024), *, current=True, gone=False):
    return dict(pid=pid, ppid=ppid, pgid=pgid, uid=501, ruid=501, start_sec=1000+pid,
        start_usec=123, resident_bytes=readings[-1], identity=[pid, 501, 501, 1000+pid, 123],
        rss_observed_bytes=list(readings), charged_bytes=max(readings), charged_kib=(max(readings)+1023)//1024,
        current=current, disappearance_independently_confirmed=gone)


def partial(proofs):
    rows = [[p['pid'], p['ppid'], p['pgid'], p['charged_kib']] for p in proofs]
    rows.sort()
    return dict(charged_rss_rows=rows, identities={str(p['pid']): dict(identity=p['identity'][:],
        rss_observed_bytes=p['rss_observed_bytes'][:], charged_bytes=p['charged_bytes']) for p in proofs},
        rss_bytes=sum(row[3]*1024 for row in rows))


def event(seq, pid, batch, part, *, pending=False, raw=None):
    prior = part['identities'].get(str(pid), {}).get('identity')
    return dict(seq=seq, operation=dict(api='task_info', kind=None), pid=pid, errno=3, batch=batch,
        started_monotonic=10+seq*.01, finished_monotonic=10+seq*.01+.002,
        prior_identity=deepcopy(prior), kill0=[dict(state='EXISTS', errno=None) if pending else
            dict(state='ABSENT', errno=3)], raw_exit=raw, partial_observed=deepcopy(part),
        decision='PENDING_RESCAN' if pending else 'CONFIRMED_GONE',
        resolution=dict(kind='CONFIRMED_GONE', identity=None, task=None, monotonic=10+seq*.01+.003))


def refresh(value):
    """Recalculate fixture rows after an intentional semantic mutation."""
    proofs = value['observed_identities']
    value['identities'] = {k: deepcopy(p) for k,p in proofs.items() if p['current']}
    charged = sorted([[p[k] for k in ('pid','ppid','pgid','charged_kib')] for p in proofs.values()])
    rows = [row for row in charged if str(row[0]) in value['identities']]
    value.update(charged_rss_rows=charged, rows=rows, rss_bytes=sum(x[3]*1024 for x in charged),
        current_rows_rss_bytes=sum(x[3]*1024 for x in rows), rss_raw_max_sum_bytes=sum(p['charged_bytes'] for p in proofs.values()),
        group_members=sorted(x[0] for x in rows if x[2] == value['active_pgid']),
        children={str(row[0]): sorted(other[0] for other in rows if other[1] == row[0]) for row in rows})
    return value


def snapshot(repairs=0, *, pending=False, direct_gone=False):
    # Same-group orphan and changed-group descendant must both remain in scope.
    ps = [proof(100, 1, 100), proof(200,100,200), proof(201,1,200), proof(300,200,300)]
    if direct_gone:
        ps[1]['current'] = False; ps[1]['disappearance_independently_confirmed'] = True
        ps[3]['ppid'] = 1; ps[3]['pgid'] = 200
    departed = [proof(400+i,200,200,(512,3073),current=False,gone=True) for i in range(repairs)]
    ps.extend(departed)
    events = []
    if direct_gone:
        raw = dict(pid=200,state='REAPED',reaped=True,exit_status_observed=True,raw_status=0,returncode=0)
        events.append(event(1,200,1,partial(ps),raw=raw))
    if pending:
        events.append(event(len(events)+1,departed[0]['pid'],1,partial(ps),pending=True))
    for p in departed:
        events.append(event(len(events)+1,p['pid'],2 if pending else 1,partial(ps)))
    if pending:
        events[0]['resolution']['monotonic'] = events[1]['resolution']['monotonic']
    records = [dict(event_seq=e['seq'],batch=e['batch'],pid=e['pid'],restart_from='first_closure')
               for e in events if e['decision']=='CONFIRMED_GONE']
    metrics = dict(list_calls=20,task_calls=30,kill0_checks=len(events),batches=2 if pending else 1,
        instability_retries=1 if pending else 0,gone_retries=0,confirmed_exit_repairs=len(records),
        elapsed_seconds=.1,exit_boundary_events=len(events),exit_boundary_pending_rescans=int(pending),
        exit_boundary_yield_seconds=.002 if pending else 0.)
    value = dict(observed_identities={str(p['pid']):p for p in ps}, metrics=metrics,
        retries=int(pending),retry_reasons=[dict(kind='membership_instability',message='existing PID')] if pending else [],
        confirmed_gone=[record['pid'] for record in records], gone_evidence={'200':events[0]['raw_exit']} if direct_gone else {},
        owner_pid=100,active_pgid=200,direct_pid=200,rss_rounding='ceil_each_process_bytes_to_KiB',
        observation_is_not_atomic=True,two_complete_closures_verified=True,final_identity_membership_verified=True,
        child_process_started=False,group_cleanup_modified=False,execution_admitted=False,
        exit_boundary_evidence=events,repair_records=records)
    return refresh(value)


def refusal():
    value = snapshot(1)
    return dict(schema=r.SCHEMA,status='REFUSED',complete=False,cause=dict(type='Refusal',message='original clock'),
        pending_pids=[],partial_observed=partial(list(value['observed_identities'].values())),
        metrics={key:value['metrics'][key] for key in r.CORE_METRICS},
        exit_boundary_evidence=value['exit_boundary_evidence'],repair_records=value['repair_records'])


def capacity():
    empty = hashlib.sha256(b'[]').hexdigest()
    return dict(schema=r.SCHEMA,status='REFUSED_EVIDENCE_CAPACITY',complete=False,
        cause=dict(type='Refusal',message='capacity',message_truncated=False,message_bytes=8,
                   message_sha256=hashlib.sha256(b'capacity').hexdigest()),
        required_bytes=65537,maximum_bytes=65536,exit_boundary_evidence_complete=False,
        repair_records_complete=False,repair_records_count=1,pending_pids_count=0,pending_pids_sha256=empty,
        metrics={key:refusal()['metrics'][key] for key in r.CORE_METRICS},
        partial_observed=dict(complete=False,charged_rows_complete=False,rss_bytes=12288,
            charged_rows_count=5,charged_rows_sha256='a'*64,identities_count=5,
            observed_raw_max_sum_bytes=11265,maximum_observed_process_bytes=3073,
            confirmed_gone_observed_count=1,not_confirmed_gone_observed_count=4,
            current_scope_complete=False,current_pid_count=None))


class SnapshotTests(unittest.TestCase):
    def check(self, value):
        return r.validate_snapshot(value,owner_pid=100,direct_pid=200,uid=501,ruid=501)

    def reject(self, mutate, value=None):
        value = snapshot(1) if value is None else value
        mutate(value)
        with self.assertRaises(r.Refusal): self.check(value)

    def test_complete_union_preserves_orphan_and_changed_group_descendant(self):
        result = self.check(snapshot())
        self.assertEqual((result['current_pids'],result['charged_pids'],result['rss_bytes']), (4,4,8192))
        self.assertFalse(result['native_authenticated'])
        self.assertFalse(result['execution_admitted'])

    def test_confirmed_exits_repair_in_same_batch_with_all_charges(self):
        result = self.check(snapshot(3))
        self.assertEqual((result['batches'],result['confirmed_exit_repairs']), (1,3))
        self.assertEqual(result['rss_bytes'],8192+3*4096)
        self.assertEqual(result['current_rss_bytes'],8192)

    def test_pending_costs_outer_batch_but_confirmed_absence_does_not(self):
        result = self.check(snapshot(1,pending=True))
        self.assertEqual((result['batches'],result['confirmed_exit_repairs']), (2,1))

    def test_three_uncertain_batches_with_several_repairs_are_distinct(self):
        value = snapshot(3)
        value['metrics'].update(batches=3,instability_retries=2)
        value.update(retries=2,retry_reasons=[dict(kind='membership_instability',message='new member')]*2)
        self.assertEqual(self.check(value)['batches'],3)

    def test_full_restart_record_must_match_event_in_every_field(self):
        for field,wrong in [('event_seq',9),('batch',2),('pid',401),('restart_from','second_closure')]:
            with self.subTest(field=field):
                self.reject(lambda v:v['repair_records'][0].__setitem__(field,wrong))
        self.reject(lambda v:v['repair_records'].clear())
        self.reject(lambda v:v['repair_records'].append(deepcopy(v['repair_records'][0])))
        self.reject(lambda v:v['repair_records'][0].__setitem__('native_authenticated',True))

    def test_batch_counters_cannot_hide_repair_or_uncertainty(self):
        for field,wrong in [('confirmed_exit_repairs',0),('gone_retries',1),('batches',4),('instability_retries',1)]:
            with self.subTest(field=field): self.reject(lambda v:v['metrics'].__setitem__(field,wrong))
        self.reject(lambda v:v.__setitem__('retries',True))

    def test_uncertain_event_cannot_succeed_in_its_own_batch(self):
        value = snapshot(1,pending=True)
        value['exit_boundary_evidence'][0]['batch']=2
        self.reject(lambda v:None,value)

    def test_counts_and_yield_are_exact_not_truthy(self):
        for field,wrong in [('exit_boundary_events',False),('exit_boundary_pending_rescans',1),
                            ('exit_boundary_yield_seconds',.002),('kill0_checks',0)]:
            with self.subTest(field=field): self.reject(lambda v:v['metrics'].__setitem__(field,wrong))

    def test_rss_ceiling_and_every_retained_reading_are_charged(self):
        self.reject(lambda v:v.__setitem__('rss_bytes',v['rss_bytes']-1))
        self.reject(lambda v:v['observed_identities']['400'].__setitem__('charged_kib',3))
        self.reject(lambda v:v['observed_identities']['400'].__setitem__('rss_observed_bytes',[3073]))

    def test_equal_512mib_is_rejected_even_when_current_rows_are_small(self):
        value=snapshot(1); p=value['observed_identities']['400']
        p.update(rss_observed_bytes=[512,r.RSS_LIMIT-8192],resident_bytes=r.RSS_LIMIT-8192,
                 charged_bytes=r.RSS_LIMIT-8192,charged_kib=(r.RSS_LIMIT-8192)//1024)
        value['exit_boundary_evidence'][0]['partial_observed']=partial(list(value['observed_identities'].values()))
        refresh(value)
        self.assertEqual(value['rss_bytes'],r.RSS_LIMIT)
        self.reject(lambda v:None,value)

    def test_uid_start_and_event_prior_identity_cannot_drift(self):
        self.reject(lambda v:v['observed_identities']['400'].__setitem__('uid',502))
        self.reject(lambda v:v['exit_boundary_evidence'][0]['prior_identity'].__setitem__(3,999))
        self.reject(lambda v:v['observed_identities']['400']['identity'].__setitem__(4,124))

    def test_current_set_cannot_silently_drop_or_add_rows(self):
        self.reject(lambda v:v['rows'].pop())
        value=snapshot();value['observed_identities']['500']=proof(500,1,500);refresh(value)
        self.reject(lambda v:None,value)
        self.reject(lambda v:v['children']['200'].clear())
        self.reject(lambda v:v['group_members'].pop())

    def test_confirmed_pid_cannot_reappear_or_lose_historical_charge(self):
        self.reject(lambda v:(v['observed_identities']['400'].__setitem__('current',True),refresh(v)))
        self.reject(lambda v:(v['observed_identities'].pop('400'),refresh(v)))
        self.reject(lambda v:v['observed_identities']['400'].__setitem__('disappearance_independently_confirmed',False))

    def test_direct_reap_independently_retained_and_decoded(self):
        result=self.check(snapshot(direct_gone=True))
        self.assertEqual(result['confirmed_exit_repairs'],1)
        for mutate in (lambda v:v['gone_evidence'].clear(),
                       lambda v:v['gone_evidence']['200'].__setitem__('raw_status',9),
                       lambda v:v['exit_boundary_evidence'][0].__setitem__('raw_exit',None)):
            self.reject(mutate,snapshot(direct_gone=True))

    def test_permission_ambiguous_absence_and_nonfinite_clock_refuse(self):
        self.reject(lambda v:v['exit_boundary_evidence'][0].__setitem__('errno',1))
        self.reject(lambda v:v['exit_boundary_evidence'][0]['kill0'][0].update(state='EXISTS',errno=None))
        self.reject(lambda v:v['exit_boundary_evidence'][0].__setitem__('started_monotonic',float('nan')))
        self.reject(lambda v:v['metrics'].__setitem__('elapsed_seconds',float('inf')))

    def test_complete_pass_and_readonly_flags_cannot_be_upgraded(self):
        for key in ('two_complete_closures_verified','final_identity_membership_verified'):
            self.reject(lambda v:v.__setitem__(key,False))
        for key in ('execution_admitted','child_process_started','group_cleanup_modified'):
            self.reject(lambda v:v.__setitem__(key,True))
        self.reject(lambda v:v.__setitem__('active_pgid',999))

    def test_same_list_or_tuple_rows_do_not_repeat_study_comparison_bug(self):
        value=snapshot(1)
        value['rows']=[tuple(row) for row in value['rows']]
        value['charged_rss_rows']=[tuple(row) for row in value['charged_rss_rows']]
        self.assertEqual(self.check(value)['confirmed_exit_repairs'],1)

    def test_input_is_never_rewritten(self):
        value=snapshot(2); original=deepcopy(value)
        self.check(value);self.assertEqual(value,original)


class FailureTests(unittest.TestCase):
    def test_incomplete_failure_is_diagnostic_and_preserves_repairs(self):
        result=r.validate_refusal_evidence(refusal())
        self.assertEqual(result['confirmed_exit_repairs'],1)
        self.assertFalse(result['complete_pass_verified'])
        self.assertFalse(result['native_authenticated'])

    def test_pending_failure_remains_unresolved(self):
        value=refusal();e=value['exit_boundary_evidence'][0]
        e.update(decision='PENDING_RESCAN',kill0=[dict(state='EXISTS',errno=None)],resolution=None)
        value.update(pending_pids=[400],repair_records=[])
        value['metrics'].update(confirmed_exit_repairs=0,instability_retries=1)
        self.assertEqual(r.validate_refusal_evidence(value)['pending_pids'],[400])
        value['pending_pids']=[]
        with self.assertRaises(r.Refusal):r.validate_refusal_evidence(value)

    def test_failure_may_record_limit_crossing_but_never_qualifies(self):
        value=refusal();p=value['partial_observed']['identities']['400']
        p['rss_observed_bytes'].append(r.RSS_LIMIT);p['charged_bytes']=r.RSS_LIMIT
        value['partial_observed']['charged_rss_rows'][-1][3]=r.RSS_LIMIT//1024
        value['partial_observed']['rss_bytes']=r.RSS_LIMIT+8192
        result=r.validate_refusal_evidence(value)
        self.assertGreater(result['partial_rss_bytes'],r.RSS_LIMIT)
        self.assertFalse(result['execution_admitted'])

    def test_capacity_error_explicitly_unqualified(self):
        value=capacity();result=r.validate_refusal_evidence(value)
        self.assertEqual(result['status'],'INCOMPLETE_CAPACITY_DIAGNOSTIC_ONLY')
        self.assertEqual(result['partial_rss_bytes'],12288)
        self.assertFalse(result['rss_rows_recomputed'])
        value['repair_records_complete']=True
        with self.assertRaises(r.Refusal):r.validate_refusal_evidence(value)

    def test_capacity_summary_cannot_invent_current_closure_or_erase_peak(self):
        for key,wrong in [('rss_bytes',0),('identities_count',4),('current_scope_complete',True),
                          ('current_pid_count',4),('not_confirmed_gone_observed_count',3),
                          ('charged_rows_sha256','wrong'),('maximum_observed_process_bytes',12000)]:
            value=capacity();value['partial_observed'][key]=wrong
            with self.subTest(field=key), self.assertRaises(r.Refusal):r.validate_refusal_evidence(value)

    def test_capacity_cause_truncation_and_repair_counters_stay_explicit(self):
        value=capacity();full='x'*600
        value['cause'].update(message=full[:512],message_truncated=True,message_bytes=600,
                              message_sha256=hashlib.sha256(full.encode()).hexdigest())
        self.assertFalse(r.validate_refusal_evidence(value)['complete_pass_verified'])
        for mutate in (lambda v:v.__setitem__('repair_records_count',0),
                       lambda v:v['cause'].__setitem__('message_truncated',False),
                       lambda v:v.__setitem__('pending_pids_sha256','f'*64)):
            bad=deepcopy(value);mutate(bad)
            with self.assertRaises(r.Refusal):r.validate_refusal_evidence(bad)

    def test_bad_failure_arithmetic_or_repair_does_not_get_sanitized(self):
        for mutate in (lambda v:v['repair_records'].clear(),
                       lambda v:v['partial_observed'].__setitem__('rss_bytes',0),
                       lambda v:v.__setitem__('complete',True),
                       lambda v:v['metrics'].__setitem__('gone_retries',1)):
            value=refusal();mutate(value)
            with self.assertRaises(r.Refusal):r.validate_refusal_evidence(value)


if __name__ == '__main__':
    unittest.main()
