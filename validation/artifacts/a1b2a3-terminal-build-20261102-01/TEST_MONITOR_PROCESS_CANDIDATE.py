"""Pure contracts for the separate process-monitor candidate.

The fake kernel contains an orphan in the active process group, a descendant
in another group, and an unrelated process of the same UID. No test loads
libproc, starts a process, probes a PID, or changes the frozen runner.
"""
from __future__ import annotations
import copy
import ctypes
import errno
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

_name = 'spot_monitor_process_candidate_pure_tests_target'
_spec = importlib.util.spec_from_file_location(_name,Path(__file__).with_name('MONITOR_PROCESS_CANDIDATE.py'))
m = importlib.util.module_from_spec(_spec)
sys.modules[_name] = m
_spec.loader.exec_module(m)

UID = 501
LIMIT = 512*2**20


def task(pid,ppid=1,pgid=None,rss=1024,**changes):
    value = dict(pid=pid,ppid=ppid,pgid=pid if pgid is None else pgid,
        uid=UID,ruid=UID,start_sec=1000+pid,start_usec=7,resident_bytes=rss)
    value.update(changes)
    return value


def tree():
    return {row['pid']:row for row in (
        task(100,10,10,1),task(101,100,100,1024),task(102,101,999,1025),
        task(200,100,200,2048),task(201,1,200,3073),task(301,1,301,8*2**20))}


class FakeApi:
    def __init__(self,rows=None):
        self.rows = tree() if rows is None else copy.deepcopy(rows)
        self.calls = []; self.reads = {}; self.lists = {}
        self.on_task = None; self.on_list = None

    def list_ids(self,kind,arg):
        self.calls.append(('list',kind,arg))
        self.lists[kind,arg] = count = self.lists.get((kind,arg),0)+1
        if self.on_list:
            override = self.on_list(self,kind,arg,count)
            if override is not None: return override
        field = {6:'ppid',2:'pgid'}[kind]
        return sorted(pid for pid,row in self.rows.items() if row[field]==arg)

    def task_info(self,pid):
        self.calls.append(('task',pid))
        self.reads[pid] = count = self.reads.get(pid,0)+1
        if self.on_task:
            override = self.on_task(self,pid,count)
            if override is not None: return copy.deepcopy(override)
        if pid not in self.rows: raise ProcessLookupError(errno.ESRCH,'fake process absent')
        return copy.deepcopy(self.rows[pid])


def backend(api,*,kill0=None):
    def must_not_probe(pid):
        raise AssertionError('unexpected PID liveness probe: '+str(pid))
    return m.Backend(api=api,kill0=kill0 or must_not_probe,
        clock=lambda:100.,uid=UID,ruid=UID)


class TaskShapeTests(unittest.TestCase):
    def test_valid_task_preserves_start_identity_and_exact_resident_bytes(self):
        value = task(100,rss=1025)
        m.validate_task(value,100,UID,UID)
        self.assertEqual(value['resident_bytes'],1025)
        self.assertEqual(m.identity_tuple(value),m.identity_tuple(copy.deepcopy(value)))
        changed = dict(value,resident_bytes=99999)
        self.assertEqual(m.identity_tuple(value),m.identity_tuple(changed))
        for field in ('pid','start_sec','start_usec'):
            changed = dict(value); changed[field] += 1
            with self.subTest(field=field):
                self.assertNotEqual(m.identity_tuple(value),m.identity_tuple(changed))

    def test_partial_boolean_negative_and_foreign_uid_records_are_refused(self):
        mutations = [('missing',None),('extra',None),('pid',101),('pid',True),
            ('ppid',-1),('pgid',0),('uid',502),('ruid',502),('start_sec',-1),
            ('start_usec',1000000),('resident_bytes',-1),('resident_bytes',True),
            ('resident_bytes',1.5)]
        for field,value in mutations:
            bad = task(100)
            if field=='missing': bad.pop('resident_bytes')
            elif field=='extra': bad['unaccounted']=0
            else: bad[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(m.Refusal):
                m.validate_task(bad,100,UID,UID)


class ClosureTests(unittest.TestCase):
    def test_owner_descendants_and_active_group_union_excludes_same_uid_neighbor(self):
        api = FakeApi(); observed = backend(api).snapshot(100,200,200)
        rows = observed['rows']; selected = {row[0]:row for row in rows}
        self.assertEqual(set(selected),{100,101,102,200,201})
        self.assertEqual(selected[102][2],999)
        self.assertEqual(selected[201][1:3],(1,200))
        self.assertNotIn(301,api.reads)
        self.assertEqual({pid:row[3] for pid,row in selected.items()},
                         {100:1,101:1,102:2,200:2,201:4})
        self.assertTrue(all(count>=3 for count in api.reads.values()))
        self.assertEqual(set(observed['identities']),{str(pid) for pid in selected})

    def test_no_active_group_still_follows_every_owner_descendant(self):
        api = FakeApi(); observed = backend(api).snapshot(100)
        self.assertEqual({row[0] for row in observed['rows']},{100,101,102,200})
        self.assertNotIn(201,api.reads)
        self.assertFalse(any(row[0]=='list' and row[1]==2 for row in api.calls))

    def test_orphan_children_are_included_even_after_leaving_active_group(self):
        api = FakeApi(); api.rows[202]=task(202,201,444,0)
        observed = backend(api).snapshot(100,200,200)
        self.assertIn(202,{row[0] for row in observed['rows']})
        self.assertEqual(next(row[3] for row in observed['rows'] if row[0]==202),0)

    def test_each_sample_enumerates_current_members_again_without_result_cache(self):
        api = FakeApi(); monitor=backend(api)
        first=monitor.snapshot(100,200,200); calls=len(api.calls)
        api.rows[103]=task(103,102,777,2048)
        second=monitor.snapshot(100,200,200)
        self.assertNotIn(103,{r[0] for r in first['rows']})
        self.assertIn(103,{r[0] for r in second['rows']})
        self.assertGreater(len(api.calls),calls)
        self.assertTrue(any(row==('list',6,100) for row in api.calls[calls:]))

    def test_rss_uses_largest_observation_instead_of_only_final_read(self):
        api=FakeApi()
        def changing_rss(api,pid,count):
            if pid==101: return dict(api.rows[pid],resident_bytes=4097 if count==1 else 0)
        api.on_task=changing_rss
        observed=backend(api).snapshot(100,200,200)
        self.assertEqual(next(r[3] for r in observed['rows'] if r[0]==101),5)

    def test_permission_denied_never_becomes_an_empty_process_tree(self):
        for stage in ('list','task','permission-at-reread'):
            api = FakeApi()
            def denied_list(api,kind,arg,count):
                if kind==6 and arg==100: raise PermissionError(errno.EPERM,'fake denied')
            def denied_task(api,pid,count):
                if pid==101 and (stage=='task' or count>=2):
                    raise PermissionError(errno.EPERM,'fake denied')
            if stage=='list': api.on_list=denied_list
            else: api.on_task=denied_task
            with self.subTest(stage=stage),self.assertRaises((m.Refusal,OSError)):
                backend(api).snapshot(100,200,200)

    def test_pid_reuse_cannot_be_hidden_by_rescan(self):
        for field in ('start_sec','start_usec'):
            api=FakeApi()
            def mutate(api,pid,count):
                if pid==101 and count>=2:
                    changed=dict(api.rows[pid]); changed[field]+=1
                    return changed
            api.on_task=mutate
            with self.subTest(field=field),self.assertRaises(m.Refusal):
                backend(api).snapshot(100,200,200)
            self.assertLess(len(api.calls),100)

    def test_start_identity_is_retained_across_separate_samples(self):
        api=FakeApi(); monitor=backend(api)
        monitor.snapshot(100,200,200)
        api.rows[101]['start_sec']+=1
        with self.assertRaises(m.Refusal): monitor.snapshot(100,200,200)

    def test_owner_disappearance_is_never_reclassified_as_a_reaped_child(self):
        api=FakeApi(); gone=mock.Mock()
        def missing(api,pid,count):
            if pid==100: raise ProcessLookupError(errno.ESRCH,'fake owner gone')
        api.on_task=missing
        with self.assertRaises(m.Refusal): backend(api).snapshot(100,200,200,gone=gone)
        gone.assert_not_called()

    def test_unknown_disappearance_without_independent_absence_proof_is_refused(self):
        api=FakeApi()
        def missing(api,pid,count):
            if pid==101: raise ProcessLookupError(errno.ESRCH,'fake task gone')
        api.on_task=missing
        with self.assertRaises((m.Refusal,OSError)):
            backend(api,kill0=lambda pid:None).snapshot(100,200,200)

    def test_liveness_permission_error_is_not_treated_as_gone(self):
        api=FakeApi()
        def missing(api,pid,count):
            if pid==101: raise ProcessLookupError(errno.ESRCH,'fake task gone')
        def denied(pid): raise PermissionError(errno.EPERM,'fake liveness denied')
        api.on_task=missing
        with self.assertRaises((m.Refusal,OSError)):
            backend(api,kill0=denied).snapshot(100,200,200)

    def test_repeated_confirmed_disappearance_has_a_finite_rescan_bound(self):
        api=FakeApi()
        def missing(api,pid,count):
            if pid==101: raise ProcessLookupError(errno.ESRCH,'fake task gone')
        def absent(pid): raise ProcessLookupError(errno.ESRCH,'fake independently absent')
        api.on_task=missing
        with self.assertRaises(m.Refusal): backend(api,kill0=absent).snapshot(100,200,200)
        self.assertLessEqual(api.reads.get(101,0),3)
        self.assertLess(len(api.calls),100)

    def test_one_member_growth_gets_a_fresh_bounded_complete_rescan(self):
        api=FakeApi()
        def new_member(api,kind,arg,count):
            if (kind,arg,count)==(6,100,2): api.rows[103]=task(103,100,444,1)
        api.on_list=new_member
        observed=backend(api).snapshot(100,200,200)
        self.assertEqual(observed['retries'],1)
        self.assertEqual({r[0] for r in observed['rows']},{100,101,102,103,200,201})
        self.assertLess(len(api.calls),100)

    def test_unending_member_churn_stops_after_three_batches(self):
        api=FakeApi()
        def churn(api,kind,arg,count):
            if (kind,arg)==(6,100):
                if count%2: api.rows[103]=task(103,100,444,1)
                else: api.rows.pop(103,None)
        api.on_list=churn
        with self.assertRaises(m.Refusal): backend(api).snapshot(100,200,200)
        self.assertLessEqual(api.lists.get((6,100),0),6)
        self.assertLess(len(api.calls),150)

    def test_transient_parent_change_reenumerates_both_old_and_new_parents(self):
        api=FakeApi()
        def reparent(api,pid,count):
            if pid==101 and count==2: api.rows[101]['ppid']=201
        api.on_task=reparent
        observed=backend(api).snapshot(100,200,200)
        self.assertGreater(observed['retries'],0)
        self.assertEqual(next(r[1] for r in observed['rows'] if r[0]==101),201)
        self.assertEqual({r[0] for r in observed['rows']},{100,101,102,200,201})
        self.assertGreaterEqual(api.lists.get((6,201),0),2)

    def test_rescans_keep_prior_rss_but_removed_member_is_not_a_current_fd_target(self):
        api=FakeApi(); api.rows[103]=task(103,100,444,4097)
        def leave_tree(api,kind,arg,count):
            if (kind,arg,count)==(6,100,2): api.rows[103]['ppid']=1
        api.on_list=leave_tree
        observed=backend(api).snapshot(100,200,200)
        self.assertEqual(observed['retries'],1)
        self.assertNotIn(103,{r[0] for r in observed['rows']})
        charges={r[0]:r for r in observed['charged_rss_rows']}
        self.assertEqual(charges[103][3],5)
        self.assertIn('103',observed['observed_identities'])
        self.assertEqual(observed['rss_bytes'],sum(r[3]*1024 for r in charges.values()))
        self.assertGreater(observed['rss_bytes'],sum(r[3]*1024 for r in observed['rows']))

    def test_disappearing_members_previous_charge_still_enforces_rss_equality(self):
        api=FakeApi(); api.rows[103]=task(103,100,444,LIMIT-10*1024)
        def leave_tree(api,kind,arg,count):
            if (kind,arg,count)==(6,100,2): api.rows[103]['ppid']=1
        api.on_list=leave_tree
        with self.assertRaises(m.Refusal): backend(api).snapshot(100,200,200)

    def test_confirmed_direct_reap_allows_bounded_rescan_but_keeps_its_orphan(self):
        api=FakeApi(); receipts=[]
        def missing(api,pid,count):
            if pid==200:
                api.rows.pop(200,None)
                raise ProcessLookupError(errno.ESRCH,'fake direct gone')
        def absent(pid): raise ProcessLookupError(errno.ESRCH,'fake independently absent')
        def gone(pid):
            receipts.append(pid)
            return dict(pid=pid,state='REAPED',reaped=True,exit_status_observed=True,
                        raw_status=17<<8,returncode=17)
        api.on_task=missing
        observed=backend(api,kill0=absent).snapshot(100,200,200,gone=gone)
        self.assertEqual(receipts,[200])
        self.assertEqual(observed['retries'],1)
        self.assertEqual({row[0] for row in observed['rows']},{100,101,102,201})
        self.assertEqual(observed['gone_evidence']['200']['raw_status'],17<<8)
        self.assertEqual(observed['confirmed_gone'],[200])

    def test_direct_child_cannot_disappear_on_boolean_or_inconsistent_reap_claim(self):
        cases=[None,dict(pid=200,state='REAPED',reaped=True,exit_status_observed=True,
                        raw_status=0,returncode=0)]
        mutations=[('pid',201),('state','RUNNING'),('reaped',False),('exit_status_observed',False),
                   ('raw_status',True),('returncode',True),('raw_status',17<<8)]
        cases += [dict(cases[1],**{key:value}) for key,value in mutations]
        for receipt in [cases[0],*cases[2:]]:
            api=FakeApi()
            def missing(api,pid,count):
                if pid==200: raise ProcessLookupError(errno.ESRCH,'fake direct gone')
            def absent(pid): raise ProcessLookupError(errno.ESRCH,'fake independently absent')
            api.on_task=missing
            with self.subTest(receipt=receipt),self.assertRaises(m.Refusal):
                backend(api,kill0=absent).snapshot(100,200,200,gone=lambda pid:receipt)

    def test_malformed_enumeration_and_partial_task_metadata_are_refused(self):
        for bad in ([101,101],[True],[0],[-1],['101'],None):
            api=FakeApi()
            if bad is None:
                api.on_task=lambda api,pid,count: {'pid':pid} if pid==101 else None
            else:
                api.on_list=lambda api,kind,arg,count:bad if (kind,arg)==(6,100) else None
            with self.subTest(bad=bad),self.assertRaises((m.Refusal,ValueError,TypeError)):
                backend(api).snapshot(100,200,200)


class RssBoundaryTests(unittest.TestCase):
    def test_sum_uses_every_selected_process_and_rejects_512_mib_equality(self):
        good=[(100,1,100,LIMIT//1024-2),(101,100,100,1)]
        m.enforce_rss(good)
        for rows in ([ (100,1,100,LIMIT//1024) ],
                     [(100,1,100,LIMIT//1024-1),(101,100,100,1)],
                     [(100,1,100,LIMIT//1024+1)]):
            with self.subTest(rows=rows),self.assertRaises(m.Refusal): m.enforce_rss(rows)

    def test_per_process_rounding_cannot_undercharge_sub_kib_children(self):
        api=FakeApi({100:task(100,1,100,LIMIT-1024),101:task(101,100,101,1)})
        self.assertLess(sum(row['resident_bytes'] for row in api.rows.values()),LIMIT)
        with self.assertRaises(m.Refusal): backend(api).snapshot(100)


class NativeFunction:
    """ctypes-like callable: accepts argtypes/restype without loading a library."""
    def __init__(self,action): self.action=action; self.calls=[]
    def __call__(self,*args):
        self.calls.append(args)
        return self.action(*args)


class FakeLibrary:
    def __init__(self,*,listing=None,info=None):
        self.proc_listpids=NativeFunction(listing or (lambda *args:0))
        self.proc_pidinfo=NativeFunction(info or (lambda *args:0))


class NativeBoundaryTests(unittest.TestCase):
    def setUp(self): self.addCleanup(ctypes.set_errno,0)

    def test_enumeration_capacity_and_nonintegral_byte_count_refuse_truncation(self):
        for result in ('full','larger','fractional','negative'):
            def listing(kind,arg,buffer,size):
                return {'full':size,'larger':size+4,'fractional':3,'negative':-1}[result]
            lib=FakeLibrary(listing=listing)
            with self.subTest(result=result),self.assertRaises(m.Refusal):
                m.NativeAPI(library=lib).list_ids(6,100)

    def test_list_and_task_permission_or_io_errors_are_not_empty_success(self):
        for operation in ('list','task'):
            for code in (errno.EPERM,errno.EACCES,errno.EIO):
                def failure(*args): ctypes.set_errno(code); return 0
                lib=FakeLibrary(listing=failure,info=failure); api=m.NativeAPI(library=lib)
                with self.subTest(operation=operation,errno=code),self.assertRaises((m.Refusal,OSError)):
                    if operation=='list': api.list_ids(2,200)
                    else: api.task_info(100)

    def test_taskallinfo_short_read_is_refused_even_with_no_errno(self):
        for fraction in ('zero','one-byte','bsd-only','one-short','oversize'):
            def info(pid,flavor,arg,buffer,size):
                ctypes.set_errno(0)
                return {'zero':0,'one-byte':1,'bsd-only':ctypes.sizeof(m.BSDInfo),
                        'one-short':size-1,'oversize':size+1}[fraction]
            lib=FakeLibrary(info=info)
            with self.subTest(fraction=fraction),self.assertRaises(m.Refusal):
                m.NativeAPI(library=lib).task_info(100)

    def test_exact_pid_bytes_are_decoded_without_uid_wide_or_ps_fallback(self):
        def listing(kind,arg,buffer,size):
            self.assertEqual((kind,arg),(6,100))
            values=ctypes.cast(buffer,ctypes.POINTER(ctypes.c_int))
            values[0]=101; values[1]=200
            return 2*ctypes.sizeof(ctypes.c_int)
        lib=FakeLibrary(listing=listing)
        result=m.NativeAPI(library=lib).list_ids(6,100)
        self.assertEqual(set(result),{101,200})
        self.assertEqual(len(lib.proc_listpids.calls),1)

    def test_exact_taskallinfo_preserves_64_bit_start_and_resident_values(self):
        expected=task(100,10,200,2**33+1,start_sec=2**40,start_usec=987654)
        def info(pid,flavor,arg,buffer,size):
            self.assertEqual((pid,flavor,arg,size),(100,2,0,232))
            data=m.TaskAllInfo()
            for field in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec'):
                setattr(data.bsd,field,expected[field])
            data.task.resident_size=expected['resident_bytes']
            ctypes.memmove(buffer,ctypes.byref(data),size)
            return size
        lib=FakeLibrary(info=info)
        self.assertEqual(m.NativeAPI(library=lib).task_info(100),expected)
        self.assertEqual(len(lib.proc_pidinfo.calls),1)
        self.assertEqual((ctypes.sizeof(m.BSDInfo),ctypes.sizeof(m.TaskInfo),
                          ctypes.sizeof(m.TaskAllInfo)),(136,96,232))


class IsolationTests(unittest.TestCase):
    def test_injected_observation_uses_no_native_loading_signal_or_wait(self):
        with mock.patch.object(m.ctypes,'CDLL',side_effect=AssertionError('native load')), \
             mock.patch.object(m.os,'kill',side_effect=AssertionError('OS signal')), \
             mock.patch.object(m.os,'waitpid',side_effect=AssertionError('OS wait')):
            observed=backend(FakeApi()).snapshot(100,200,200)
        for key in ('child_process_started','group_cleanup_modified','execution_admitted'):
            self.assertIs(observed[key],False)
        self.assertIs(observed['observation_is_not_atomic'],True)
        self.assertIs(observed['two_complete_closures_verified'],True)
        self.assertIs(observed['final_identity_membership_verified'],True)

    def test_raw_reap_accepts_real_signal_exit_and_rejects_stopped_status(self):
        receipt=dict(pid=200,state='REAPED',reaped=True,exit_status_observed=True,raw_status=9,returncode=-9)
        self.assertEqual(m.validate_reaped(receipt,200),receipt)
        for value in (dict(receipt,raw_status=0x137f,returncode=-19),
                      dict(receipt,raw_status=65536),dict(receipt,returncode=9)):
            with self.subTest(value=value),self.assertRaises(m.Refusal): m.validate_reaped(value,200)


class RunnerAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Import only: execute() is guarded by __main__. No Owner constructor,
        # PLAN/resource read, native backend, child or work directory is used.
        name='spot_monitor_study_runner_pure_tests_target'
        spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name('MONITOR_STUDY_RUNNER.py'))
        cls.runner=importlib.util.module_from_spec(spec)
        sys.modules[name]=cls.runner
        spec.loader.exec_module(cls.runner)

    def owner(self,observation=None):
        r=self.runner; owner=object.__new__(r.Owner)
        owner.mode='B'; owner.sampling=False
        owner.active_pgid=200; owner.active=SimpleNamespace(pid=200)
        owner.sampled_peak=0; owner.peak_rows=[]; owner.native_observations=0
        owner.native_metrics={}; owner.metrics={}; owner.observations=[]
        owner.check=mock.Mock()
        owner.backend=SimpleNamespace(snapshot=mock.Mock(return_value=observation))
        return owner

    def test_independent_cleanup_and_group_membership_paths_are_inherited(self):
        r=self.runner
        self.assertIs(r.Owner.group,r.terminal.Supervisor.group)
        self.assertIs(r.Owner.close_active,r.terminal.Supervisor.close_active)
        self.assertNotIn('group',r.Owner.__dict__)
        self.assertNotIn('close_active',r.Owner.__dict__)
        self.assertEqual(r.LIMITS,dict(host_seconds=300,work_seconds=290,rss_bytes=LIMIT,
            threads=1,child_seconds=20,study_control_bytes=3*2**20,study_backup_bytes=2**20))

    def test_native_table_is_used_only_for_mode_b_sampling(self):
        r=self.runner; owner=self.owner(); old_rows=[(100,1,100,1)]; new_rows=[(100,1,100,2)]
        owner.native_table=mock.Mock(return_value=new_rows)
        with mock.patch.object(r.terminal.Supervisor,'table',return_value=old_rows) as old_table:
            for mode,sampling,expected in (('A',False,old_rows),('A',True,old_rows),
                                           ('B',False,old_rows),('B',True,new_rows)):
                owner.mode,owner.sampling=mode,sampling
                with self.subTest(mode=mode,sampling=sampling):
                    self.assertEqual(owner.table(deadline=123.),expected)
            self.assertEqual(old_table.call_count,3)
            old_table.assert_called_with(123.)
            owner.native_table.assert_called_once_with()

    def test_sampling_flag_is_restored_on_success_and_exception(self):
        r=self.runner; owner=self.owner(); seen=[]
        def success(current): seen.append(current.sampling); return 'sampled'
        with mock.patch.object(r.terminal.Supervisor,'sample',success):
            self.assertEqual(owner.sample(),'sampled')
        self.assertEqual(seen,[True]); self.assertIs(owner.sampling,False)
        def failed(current):
            self.assertIs(current.sampling,True)
            raise m.Refusal('synthetic sample refused')
        with mock.patch.object(r.terminal.Supervisor,'sample',failed),self.assertRaises(m.Refusal): owner.sample()
        self.assertIs(owner.sampling,False)

    def test_cross_rescan_charge_updates_peak_while_only_current_rows_go_to_fd(self):
        r=self.runner
        current=[(100,1,100,1),(200,100,200,1)]
        charged=current+[(201,1,200,9)]
        observation=dict(rows=current,charged_rss_rows=charged,rss_bytes=11*1024,
                         metrics=dict(task_calls=18,list_calls=12,batches=2,elapsed_seconds=.25))
        owner=self.owner(observation)
        with mock.patch.object(r.os,'getpid',return_value=100): actual=owner.native_table()
        self.assertIs(actual,current)
        self.assertEqual(owner.sampled_peak,11*1024)
        self.assertEqual(owner.peak_rows,charged)
        self.assertEqual(owner.native_observations,1)
        self.assertEqual(owner.native_metrics,observation['metrics'])
        self.assertEqual(owner.metrics['native_process_table']['calls'],1)
        self.assertEqual(owner.observations,[observation])
        args=owner.backend.snapshot.call_args.args
        self.assertEqual(args[:3],(100,200,200))
        self.assertIs(args[3].__self__,owner)
        self.assertIs(args[3].__func__,r.Owner.raw_gone)
        lower=dict(observation,rss_bytes=2*1024,charged_rss_rows=current)
        owner.backend.snapshot.return_value=lower
        owner.native_table()
        self.assertEqual(owner.sampled_peak,11*1024)
        self.assertEqual(owner.peak_rows,charged)

    def test_adapter_independently_refuses_exact_cap_even_with_fake_backend(self):
        r=self.runner
        owner=self.owner(dict(rows=[(100,1,100,1)],charged_rss_rows=[(100,1,100,LIMIT//1024)],
                              rss_bytes=LIMIT,metrics={}))
        with self.assertRaises(r.shared.Refusal): owner.native_table()
        self.assertEqual(owner.sampled_peak,LIMIT)
        self.assertEqual(owner.native_observations,0)


if __name__=='__main__':
    unittest.main()
