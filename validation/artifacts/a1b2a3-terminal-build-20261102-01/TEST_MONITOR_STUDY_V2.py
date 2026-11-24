"""Pure regression for mixed process-row representations in the V2 study.

The four-row constants below are the exact values saved in the first failed
study. Tests never read that result at runtime, invoke ps/libproc, construct a
real Owner, or start a compiler/child. Old study sources and receipts stay frozen.
"""
from __future__ import annotations
import copy
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

_name='spot_monitor_study_v2_pure_tests_target'
_spec=importlib.util.spec_from_file_location(_name,Path(__file__).with_name('MONITOR_STUDY_RUNNER_V2.py'))
r=importlib.util.module_from_spec(_spec)
sys.modules[_name]=r
_spec.loader.exec_module(r)

OWNER=10701
DIRECT=10708
ACTUAL_ROWS=((10701,884,10701,34096),
             (10708,10701,10708,16640),
             (10710,10708,10708,10720),
             (10711,10710,10708,10416))


def rows(kind=list):
    return [kind(row) for row in ACTUAL_ROWS]


def changed(index,column,value,*,kind=list):
    result=rows();result[index][column]=value
    return [kind(row) for row in result]


class PairComparisonTests(unittest.TestCase):
    def test_exact_failed_study_rows_accept_mixed_list_and_tuple_in_both_directions(self):
        a,b=rows(list),rows(tuple)
        self.assertEqual(a[0],[10701,884,10701,34096])
        self.assertNotEqual(a[0][1:3],b[0][1:3])
        for current,prior in ((a,b),(b,a),(a,a),(b,b)):
            with self.subTest(current_type=type(current[0]),prior_type=type(prior[0])):
                self.assertIsNone(r.compare_row_snapshots(current,prior,OWNER))
        self.assertEqual(a,rows(list));self.assertEqual(b,rows(tuple))

    def test_row_order_does_not_change_process_identity(self):
        self.assertIsNone(r.compare_row_snapshots(list(reversed(rows(tuple))),rows(list),OWNER))

    def test_actual_parent_or_group_change_is_rejected_for_each_process(self):
        for index in range(4):
            for column in (1,2):
                drift=changed(index,column,ACTUAL_ROWS[index][column]+1,kind=tuple)
                with self.subTest(pid=ACTUAL_ROWS[index][0],column=column),self.assertRaises(r.shared.Refusal):
                    r.compare_row_snapshots(drift,rows(list),OWNER)

    def test_missing_extra_replaced_and_duplicate_pid_sets_are_rejected(self):
        cases=[rows()[:-1],rows()+[[99999,1,DIRECT,1]],changed(3,0,99999),
               [rows()[0],rows()[1],rows()[2],list(rows()[2])]]
        for current in cases:
            with self.subTest(current=current),self.assertRaises(r.shared.Refusal):
                r.compare_row_snapshots(current,rows(tuple),OWNER)

    def test_owner_rss_accepts_exact_four_mib_but_rejects_one_kib_more(self):
        for sign in (-1,1):
            within=changed(0,3,ACTUAL_ROWS[0][3]+sign*4096,kind=tuple)
            self.assertIsNone(r.compare_row_snapshots(within,rows(list),OWNER))
            outside=changed(0,3,ACTUAL_ROWS[0][3]+sign*4097,kind=list)
            with self.subTest(sign=sign),self.assertRaises(r.shared.Refusal):
                r.compare_row_snapshots(outside,rows(tuple),OWNER)

    def test_each_child_rss_accepts_exact_256_kib_but_rejects_257_kib(self):
        for index in (1,2,3):
            for sign in (-1,1):
                within=changed(index,3,ACTUAL_ROWS[index][3]+sign*256,kind=tuple)
                self.assertIsNone(r.compare_row_snapshots(within,rows(list),OWNER))
                outside=changed(index,3,ACTUAL_ROWS[index][3]+sign*257,kind=list)
                with self.subTest(pid=ACTUAL_ROWS[index][0],sign=sign),self.assertRaises(r.shared.Refusal):
                    r.compare_row_snapshots(outside,rows(tuple),OWNER)

    def test_owner_tolerance_is_assigned_by_pid_not_row_position(self):
        owner_last=rows(tuple)[1:]+[tuple(changed(0,3,ACTUAL_ROWS[0][3]+4096)[0])]
        self.assertIsNone(r.compare_row_snapshots(owner_last,rows(list),OWNER))
        child_first=[tuple(changed(3,3,ACTUAL_ROWS[3][3]+257)[3]),*rows(tuple)[:3]]
        with self.assertRaises(r.shared.Refusal): r.compare_row_snapshots(child_first,rows(list),OWNER)

    def test_tolerances_are_per_process_and_do_not_cancel_opposite_changes(self):
        current=rows()
        current[1][3]+=257;current[2][3]-=257
        self.assertEqual(sum(row[3] for row in current),sum(row[3] for row in ACTUAL_ROWS))
        with self.assertRaises(r.shared.Refusal): r.compare_row_snapshots(current,rows(tuple),OWNER)


class Clock:
    def __init__(self): self.value=100.;self.calls=0
    def __call__(self): self.calls+=1;self.value+=.001;return self.value


class FakeBackend:
    def __init__(self,first=None):
        self.first=first;self.calls=[]
    def snapshot(self,owner,group,direct,gone):
        self.calls.append((owner,group,direct,gone))
        current=copy.deepcopy(self.first) if len(self.calls)==1 and self.first is not None else rows(tuple)
        return dict(rows=current,charged_rss_rows=current,rss_bytes=sum(row[3]*1024 for row in current),
                    metrics=dict(task_calls=12,list_calls=10,batches=1,elapsed_seconds=.0005))


class StableComparisonTests(unittest.TestCase):
    def owner(self):
        owner=object.__new__(r.Owner)
        owner.mode='A';owner.sampling=False;owner.active_pgid=DIRECT
        owner.active=SimpleNamespace(pid=DIRECT)
        owner.check=mock.Mock();owner.checkpoint=mock.Mock()
        owner.sampled_peak=0;owner.peak_rows=[];owner.native_observations=0
        owner.native_metrics={};owner.metrics={};owner.observations=[];owner.boundary_comparison=[]
        return owner

    def run_comparison(self,owner,backend,*,old_rows=None):
        clock=Clock()
        # Every execution-facing path is a fake. The real pure selection and
        # pair comparator remain in the path, reproducing list/tuple mixing.
        with mock.patch.object(r.candidate,'Backend',return_value=backend) as construct, \
             mock.patch.object(r.terminal.Supervisor,'table',return_value=old_rows or rows(list)) as table, \
             mock.patch.object(r.os,'getpid',return_value=OWNER), \
             mock.patch.object(r.os,'kill',return_value=None) as kill, \
             mock.patch.object(r.time,'monotonic',side_effect=clock), \
             mock.patch.object(r.subprocess,'Popen',side_effect=AssertionError('no real child')), \
             mock.patch.object(r,'compare_row_snapshots',wraps=r.compare_row_snapshots) as pair:
            owner.compare_stable()
            return dict(construct=construct,table=table,kill=kill,pair=pair,clock=clock)

    def test_full_32_observation_abba_cycle_accepts_actual_mixed_rows(self):
        owner=self.owner();backend=FakeBackend()
        evidence=self.run_comparison(owner,backend)
        self.assertEqual(len(owner.boundary_comparison),32)
        self.assertEqual([x['mode'] for x in owner.boundary_comparison],['A','B','B','A']*8)
        self.assertEqual([x['sequence'] for x in owner.boundary_comparison],
                         [cycle for cycle in range(8) for _ in range(4)])
        self.assertEqual(evidence['table'].call_count,16)
        self.assertEqual(evidence['kill'].call_count,64)
        self.assertEqual(evidence['pair'].call_count,31)
        self.assertEqual(len(backend.calls),16)
        self.assertEqual(owner.native_observations,16)
        self.assertEqual(len(owner.observations),16)
        self.assertEqual(owner.checkpoint.call_count,32)
        self.assertEqual(owner.check.call_count,32)
        evidence['construct'].assert_called_once_with(owner.check)
        for row in owner.boundary_comparison:
            self.assertEqual(tuple(map(tuple,row['rows'])),ACTUAL_ROWS)
            self.assertGreaterEqual(row['wall_seconds'],0.)
        for args in backend.calls:
            self.assertEqual(args[:3],(OWNER,DIRECT,DIRECT))
            self.assertIs(args[3].__self__,owner)
        self.assertTrue(all(call.args[2]==OWNER for call in evidence['pair'].call_args_list))
        self.assertEqual(owner.sampled_peak,sum(row[3]*1024 for row in ACTUAL_ROWS))

    def test_actual_group_change_stops_at_first_changed_pair(self):
        owner=self.owner();backend=FakeBackend(changed(3,2,DIRECT+1,kind=tuple))
        with self.assertRaises(r.shared.Refusal): self.run_comparison(owner,backend)
        self.assertEqual(len(owner.boundary_comparison),2)
        self.assertEqual(len(backend.calls),1)
        self.assertEqual(owner.checkpoint.call_count,1)

    def test_actual_parent_change_stops_at_first_changed_pair(self):
        owner=self.owner();backend=FakeBackend(changed(3,1,OWNER,kind=tuple))
        with self.assertRaises(r.shared.Refusal): self.run_comparison(owner,backend)
        self.assertEqual(len(owner.boundary_comparison),2)
        self.assertEqual(len(backend.calls),1)

    def test_pid_replacement_is_not_accepted_as_same_four_row_tree(self):
        owner=self.owner();backend=FakeBackend(changed(3,0,99999,kind=tuple))
        with self.assertRaises(r.shared.Refusal): self.run_comparison(owner,backend)
        self.assertEqual(len(backend.calls),1)

    def test_rss_beyond_each_role_tolerance_stops_comparison(self):
        for index,delta in ((0,4097),(1,257),(2,257),(3,257)):
            owner=self.owner();backend=FakeBackend(changed(index,3,ACTUAL_ROWS[index][3]+delta,kind=tuple))
            with self.subTest(pid=ACTUAL_ROWS[index][0]),self.assertRaises(r.shared.Refusal):
                self.run_comparison(owner,backend)
            self.assertEqual(len(backend.calls),1)

    def test_exact_rss_tolerances_pass_entire_cycle_and_return_to_prior_level(self):
        at_boundary=rows(tuple)
        at_boundary[0]=tuple(changed(0,3,ACTUAL_ROWS[0][3]+4096)[0])
        at_boundary[3]=tuple(changed(3,3,ACTUAL_ROWS[3][3]+256)[3])
        owner=self.owner();backend=FakeBackend(at_boundary)
        self.run_comparison(owner,backend)
        self.assertEqual(len(owner.boundary_comparison),32)
        self.assertEqual(owner.sampled_peak,sum(row[3]*1024 for row in at_boundary))
        self.assertEqual(tuple(map(tuple,owner.boundary_comparison[-1]['rows'])),ACTUAL_ROWS)


if __name__=='__main__':
    unittest.main()
