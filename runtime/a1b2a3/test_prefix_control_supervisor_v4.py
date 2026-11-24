"""Pure regressions for the low-resident owner; no compiler/runtime is started."""
import ast
import gzip
import json
import os
from pathlib import Path
import signal
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import prefix_control_supervisor_v4 as s

class LowResidentSource(unittest.TestCase):
    def test_fd_leaf_matches_frozen_accounting(self):
        old=ast.parse((s.FOLDER/'a1b2a3_equation_execution_resources.py').read_text())
        new=ast.parse(Path(s.__file__).read_text())
        names={'BSDInfo','FDInfo','VStat','VNodeFD','libproc','_process','_fds','owned_open_unlinked'}
        pick=lambda tree:{node.name:ast.dump(node,include_attributes=False) for node in tree.body if isinstance(node,(ast.ClassDef,ast.FunctionDef)) and node.name in names}
        self.assertEqual(set(pick(old)),names);self.assertEqual(pick(new),pick(old))

    def test_no_heavy_accounting_or_builder_imports(self):
        tree=ast.parse(Path(s.__file__).read_text())
        names=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):names.extend(x.name for x in node.names)
            if isinstance(node,ast.ImportFrom):names.append(node.module)
        project=[x for x in names if x.startswith(('a1b2a3_','prefix_control_'))]
        self.assertEqual(project,['a1b2a3_host_reaping'])
        self.assertNotIn('unittest',names)

    def test_limits_keep_original_caps(self):
        self.assertEqual(s.LIMITS,dict(host_seconds=300,rss_bytes=512*2**20,threads=1,compilation_jobs=1,future_transport_wall_cpu_seconds=20,future_attempts_authorized=0))
        self.assertEqual(s.CAPS,dict(fresh_bytes=17*2**28,source_bytes=96*2**20))

class OwnershipSelection(unittest.TestCase):
    def setUp(self):self.rows=[[10,1,10,100],[11,10,11,200],[12,11,11,300],[13,1,11,400],[14,12,14,500],[99,1,99,9000]]
    def test_descendants_and_reparented_group_all_count(self):
        self.assertEqual([r[0] for r in s.select_owned(self.rows,10,11)],[10,11,12,13,14])
    def test_unrelated_process_not_charged(self):
        self.assertNotIn(99,[r[0] for r in s.select_owned(self.rows,10,11)])
    def test_missing_owner_refused(self):
        with self.assertRaises(s.Refusal):s.select_owned(self.rows,123)
    def test_duplicate_pid_refused(self):
        with self.assertRaises(s.Refusal):s.select_owned(self.rows+[self.rows[0]],10)
    def test_boolean_pid_refused(self):
        with self.assertRaises(s.Refusal):s.select_owned([[True,0,1,1]],True)
    def test_incomplete_row_refused(self):
        with self.assertRaises(s.Refusal):s.select_owned([[10,1,10]],10)
    def test_negative_rss_refused(self):
        with self.assertRaises(s.Refusal):s.select_owned([[10,1,10,-1]],10)

class ExactEvidence(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
    def test_compact_and_full_pins_both_verified(self):
        p=self.root/'a';p.write_bytes(b'input')
        pin=s.pin(p);self.assertEqual(s.verify(pin),pin);self.assertEqual(s.verify(s.compact(pin)),pin)
    def test_same_size_changed_bytes_rejected(self):
        p=self.root/'a';p.write_bytes(b'aa');pin=s.pin(p);p.write_bytes(b'bb')
        with self.assertRaises(s.Refusal):s.verify(pin)
    def test_symlink_rejected(self):
        a=self.root/'a';a.write_bytes(b'input');b=self.root/'b';b.symlink_to(a)
        with self.assertRaises(s.Refusal):s.pin(b)
    def test_project_hardlink_rejected(self):
        a=self.root/'a';a.write_bytes(b'input');os.link(a,self.root/'b')
        with self.assertRaises(s.Refusal):s.pin(a)
    def test_duplicate_json_refused(self):
        p=self.root/'x.json';p.write_text('{"scope":1,"scope":2}')
        with self.assertRaises(s.Refusal):s.read(p)
    def test_nonfinite_json_refused(self):
        p=self.root/'x.json';p.write_text('{"time":NaN}')
        with self.assertRaises(s.Refusal):s.read(p)
    def test_decoded_evidence_size_bound(self):
        p=self.root/'x.gz';p.write_bytes(gzip.compress(b' '*1000))
        with self.assertRaises(s.Refusal):s.read(p,bound=100)
    def test_worker_extra_stdout_rejected(self):
        p=self.root/'x';p.write_text('{}\n{}\n')
        with self.assertRaises(s.Refusal):s.summary_from_log(dict(log=s.compact(s.pin(p))))

class BudgetAndScan(unittest.TestCase):
    def owner(self):return s.Supervisor(dict(tool_pins={},tool_aliases={}),{},started=100)
    def test_unchanged_whole_host_work_stop(self):
        owner=self.owner()
        with mock.patch.object(s.time,'monotonic',return_value=390),self.assertRaises(s.Refusal):owner.check()
    def test_finalization_does_not_reset_deadline(self):
        owner=self.owner();owner.finalizing=True
        with mock.patch.object(s.time,'monotonic',return_value=400),self.assertRaises(s.Refusal):owner.check()
    def test_noncoincident_hwm_sum_still_refuses(self):
        owner=self.owner()
        with mock.patch.object(s.time,'monotonic',return_value=120),mock.patch.object(s.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=270*2**20)),self.assertRaises(s.Refusal):owner.check()
    def test_retired_slot_reappearance_refused(self):
        owner=self.owner()
        with mock.patch.object(s.time,'monotonic',return_value=120),mock.patch.object(s.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=1)),mock.patch.object(s.os.path,'lexists',return_value=True),self.assertRaises(s.Refusal):owner.check()
    def test_unknown_binary_suffix_is_charged_as_source(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve();p=root/'unknown.bin';p.write_bytes(b'\xcf\xfa\xed\xfe'+b'x'*40)
            with mock.patch.object(s,'PATHS',dict(build=str(root))),mock.patch.object(s,'OLD_PATHS',()):
                scan=s.scan_owned()['build'];self.assertEqual(scan['source_bytes'],44)
    def test_fake_object_is_charged_as_source(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve();(root/'fake.o').write_bytes(b'not a native object')
            with mock.patch.object(s,'PATHS',dict(build=str(root))),mock.patch.object(s,'OLD_PATHS',()):
                scan=s.scan_owned()['build'];self.assertEqual(scan['source_bytes'],scan['bytes'])
    def test_real_object_header_only_excludes_eligible_path(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve();(root/'okay.o').write_bytes(b'\xcf\xfa\xed\xfe'+b'x'*40)
            with mock.patch.object(s,'PATHS',dict(build=str(root))),mock.patch.object(s,'OLD_PATHS',()):
                scan=s.scan_owned()['build'];self.assertEqual(scan['bytes'],44);self.assertEqual(scan['source_bytes'],0)
    def test_live_source_subenvelope_checked(self):
        owner=self.owner();owner.usage=dict(build=dict(bytes=10,source_bytes=33*2**20))
        owner.last_scan=1000
        with mock.patch.object(owner,'check'),mock.patch.object(s.time,'monotonic',return_value=1001),mock.patch.object(s,'scan_owned',return_value=owner.usage),self.assertRaises(s.Refusal):owner.checkpoint()

class IndependentCloseout(unittest.TestCase):
    def test_emergency_never_signals_unowned_child(self):
        owner=s.Supervisor(dict(tool_pins={},tool_aliases={}),{},started=s.time.monotonic())
        owner.cleanup_deadline=s.time.monotonic()+.1
        child=SimpleNamespace(reaped=True,ownership_valid=False,owner_pid=os.getpid(),pid=os.getpid()+123,state='REAPED',
            poll=lambda stage:None,snapshot=lambda:dict(raw_status=0,reaped=True,returncode=0))
        with mock.patch.object(s.os,'killpg') as kill, mock.patch.object(owner,'group',return_value=dict(state='ABSENT',members=[])):
            result=owner.emergency_cleanup(child,ValueError('helper error'))
        kill.assert_not_called();self.assertTrue(result['cleanup_complete']);self.assertTrue(result['helper_exception_retained'])
    def test_unknown_group_cannot_be_success(self):
        owner=s.Supervisor(dict(tool_pins={},tool_aliases={}),{},started=s.time.monotonic());owner.cleanup_deadline=s.time.monotonic()+.1
        child=SimpleNamespace(reaped=True,ownership_valid=False,owner_pid=os.getpid(),pid=os.getpid()+123,state='REAPED',poll=lambda stage:None,snapshot=lambda:dict(raw_status=0,reaped=True,returncode=0))
        with mock.patch.object(owner,'group',side_effect=PermissionError('ps denied')):
            result=owner.emergency_cleanup(child,ValueError('helper error'))
        self.assertFalse(result['cleanup_complete'])
    def test_cached_popen_exit_is_not_raw_recovery(self):
        owner=s.Supervisor(dict(tool_pins={},tool_aliases={}),{},started=s.time.monotonic())
        child=owner.recover_wrapper(SimpleNamespace(pid=os.getpid()+123,returncode=0),'failed-wrapper')
        self.assertFalse(child.reaped);self.assertEqual(child.state,'UNKNOWN');self.assertIsNone(child.raw_status)

class LaunchFailureAndAliases(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();(self.root/'worker-logs').mkdir()
        tool=self.root/'python';tool.write_bytes(b'tool')
        self.owner=s.Supervisor(dict(tool_pins=dict(python=s.pin(tool)),tool_aliases=dict(python=str(tool))),{},started=s.time.monotonic())
        self.job=dict(label='test',argv=[str(tool)],cwd=str(self.root),timeout_seconds=20)
        self.env=dict(TMPDIR=str(self.root/'tmp'),**{k:'1' for k in s.THREADS})
    def invoke(self):
        with mock.patch.object(s,'C',self.root),mock.patch.object(self.owner,'checkpoint'):
            self.owner.run(self.job,self.env,worker=True)
    def test_popen_refusal_preserves_no_child_exit_unknown(self):
        with mock.patch.object(s.subprocess,'Popen',side_effect=PermissionError('spawn denied')) as popen:
            with self.assertRaisesRegex(PermissionError,'spawn denied'):self.invoke()
        self.assertEqual(popen.call_count,1);row=self.owner.workers[0]
        self.assertEqual(row['launch_attempts'],1);self.assertTrue(row['cleanup']['no_child_created'])
        self.assertTrue(row['cleanup']['cleanup_complete']);self.assertIsNone(row['raw_status'])
        self.assertFalse(row['exit_status_observed']);self.assertIsNone(self.owner.active_row)
    def test_log_refusal_preserves_original_error_and_no_launch(self):
        original=Path.open
        def open_file(path,*args,**kwargs):
            if path.suffix=='.log':raise PermissionError('log denied')
            return original(path,*args,**kwargs)
        with mock.patch.object(Path,'open',open_file),mock.patch.object(s.subprocess,'Popen') as popen:
            with self.assertRaisesRegex(PermissionError,'log denied'):self.invoke()
        popen.assert_not_called();row=self.owner.workers[0]
        self.assertEqual(row['launch_attempts'],0);self.assertTrue(row['cleanup']['cleanup_complete'])
        self.assertNotIn('log',row);self.assertIsNone(row['raw_status'])
    def test_alias_redirect_refused_even_when_old_target_unchanged(self):
        old=self.root/'python';new=self.root/'new';new.write_bytes(b'other')
        alias=self.root/'alias';alias.symlink_to(old)
        self.owner.tool_aliases['python']=str(alias);alias.unlink();alias.symlink_to(new)
        with self.assertRaisesRegex(s.Refusal,'actual tool alias'):self.owner.verify_tool('python')
        self.assertEqual(s.pin(old),self.owner.tool_pins['python'])
    def test_ps_checks_actual_alias_before_launch(self):
        self.owner.tool_aliases['ps']='/bin/ps';self.owner.tool_pins['ps']={}
        with mock.patch.object(self.owner,'verify_tool',side_effect=s.Refusal('redirected')) as verify,mock.patch.object(s.subprocess,'run') as run:
            with self.assertRaises(s.Refusal):self.owner.table()
        verify.assert_called_once_with('ps');run.assert_not_called()
    def test_raw_success_after_complete_worker_deadline_is_refused(self):
        now=[s.time.monotonic()]
        child=SimpleNamespace(ownership_valid=True,poll=lambda _:dict(reaped=True))
        def close():
            self.owner.active_row.update(raw_status=0,returncode=0,exit_status_observed=True,
                cleanup=dict(cleanup_complete=True))
            self.owner.active=None;self.owner.pending_process=None;now[0]+=20.01
        with mock.patch.object(s.subprocess,'Popen',return_value=SimpleNamespace(pid=123)),\
             mock.patch.object(s.reaping,'OwnedChild',return_value=child),\
             mock.patch.object(self.owner,'close_active',side_effect=close),\
             mock.patch.object(s.time,'monotonic',side_effect=lambda:now[0]):
            with self.assertRaisesRegex(TimeoutError,'complete child and cleanup'):self.invoke()
        row=self.owner.workers[0]
        self.assertEqual(row['raw_status'],0);self.assertTrue(row['timed_out'])
        self.assertGreater(row['seconds'],20);self.assertTrue(row['cleanup']['cleanup_complete'])

class FinalPublication(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.owner=s.Supervisor(dict(tool_pins={},tool_aliases={}),{},started=100)
        self.report=dict(status='PASS_COMPLETE_BUILD_NO_TRANSPORT')
    def publish(self):
        with mock.patch.object(s,'C',self.root),mock.patch.object(s.time,'monotonic',return_value=120),mock.patch.object(s.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=1000,ru_utime=0.1,ru_stime=0.1)):
            return s.publish_gate(self.owner,self.report,None)
    def test_success_observed_after_fsync_and_pin(self):
        with mock.patch.object(self.owner,'check'),mock.patch.object(self.owner,'checkpoint') as checkpoint:
            terminal,failed=self.publish()
        self.assertFalse(failed);self.assertEqual(checkpoint.call_count,2)
        self.assertTrue(terminal['publication_complete']);self.assertIsNone(terminal['finalization_error'])
        self.assertEqual(terminal['finished_monotonic']-terminal['owner_started'],terminal['elapsed_seconds'])
        self.assertEqual(s.verify(terminal['report_pin']),terminal['report_pin'])
    def test_post_publication_limit_failure_keeps_original_report(self):
        with mock.patch.object(self.owner,'check'),mock.patch.object(self.owner,'checkpoint',side_effect=[None,s.Refusal('512 MiB after fsync')]):
            terminal,failed=self.publish()
        self.assertTrue(failed);self.assertTrue(terminal['publication_complete'])
        self.assertEqual(terminal['status'],'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        saved,_=s.read(self.root/'BUILD_GATE.json.gz')
        self.assertEqual(saved['status'],'PASS_COMPLETE_BUILD_NO_TRANSPORT')
        self.assertIn('512 MiB',terminal['finalization_error']['message'])
    def test_serialization_timeout_returns_failure(self):
        with mock.patch.object(self.owner,'checkpoint'),mock.patch.object(s.gzip,'compress',side_effect=TimeoutError('original alarm')):
            terminal,failed=self.publish()
        self.assertTrue(failed);self.assertFalse(terminal['publication_complete'])
        self.assertEqual(terminal['finalization_error']['type'],'TimeoutError')
    def test_terminal_hwm_refuses_after_last_checkpoint(self):
        self.owner.conservative_peak=512*s.MIB
        with mock.patch.object(self.owner,'check'),mock.patch.object(self.owner,'checkpoint'):
            terminal,failed=self.publish()
        self.assertTrue(failed);self.assertEqual(terminal['peak_process_tree_bytes'],512*s.MIB)
    def test_normal_control_writes_cannot_spend_terminal_reserve(self):
        self.owner.usage={'control':{'bytes':s.ENVELOPES['control']-s.FINAL_RECEIPT_RESERVE-1}}
        with mock.patch.object(s,'C',self.root),mock.patch.object(self.owner,'checkpoint'):
            with self.assertRaises(s.Refusal):self.owner.publish(self.root/'normal.json',{})
        self.assertFalse((self.root/'normal.json').exists())
    def test_alarm_stays_armed_until_terminal_publication(self):
        tree=ast.parse(Path(s.__file__).read_text())
        fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='run_build')
        calls=[x for x in ast.walk(fn) if isinstance(x,ast.Call)]
        publish=next(x for x in calls if isinstance(x.func,ast.Name) and x.func.id=='publish_gate')
        zero=[x for x in calls if isinstance(x.func,ast.Attribute) and x.func.attr=='setitimer' and isinstance(x.args[1],ast.Constant) and x.args[1].value==0]
        self.assertEqual(len(zero),1);self.assertGreater(zero[0].lineno,publish.lineno)

class GCProbeRecipe(unittest.TestCase):
    def jobs(self):return s.probe_jobs(dict(paths=s.PATHS,tool_aliases=dict(fc='/compiler/gfortran')))
    def test_exact_twenty_one_commands_and_per_command_20s(self):
        jobs=self.jobs();self.assertEqual(len(jobs),21);self.assertEqual(len({r['label'] for r in jobs}),21)
        self.assertTrue(all(row['timeout_seconds']==20 for row in jobs))
    def test_same_context_abba_differs_only_gc(self):
        jobs=self.jobs()[9:]
        for target in range(3):
            rows=jobs[target*4:(target+1)*4]
            self.assertTrue(all(r['cwd']==rows[0]['cwd'] and r['original_recipe_argv']==rows[0]['original_recipe_argv'] for r in rows))
            self.assertEqual(rows[0]['argv'],rows[3]['argv']);self.assertEqual(rows[1]['argv'],rows[2]['argv'])
            for row,policy in zip(rows,(s.GC_ZERO,s.GC_FIVE,s.GC_FIVE,s.GC_ZERO)):
                self.assertEqual([a for a in row['argv'] if a.startswith('--param=')],s.gc_flags(policy))
                self.assertEqual([a for a in row['argv'] if not a.startswith('--param=')],row['original_recipe_argv'])
                for flag in ('-O2','-ffp-contract=off','-fno-fast-math','-g0'):self.assertIn(flag,row['argv'])
    def test_targets_cover_three_original_compile_contexts(self):
        rows=self.jobs()[9::4]
        self.assertEqual([r['argv'][-3] for r in rows],['NSSANM3.f90','lcmmod.f90','SAL_GEOMETRY_MOD.f90'])
        self.assertEqual([r['argv'][-1] for r in rows],['NSSANM3.o','lcmmod.o','SAL_GEOMETRY_MOD.o'])
        self.assertIn('-I../../Ganlib/lib/Darwin_arm64/modules/',rows[0]['argv'])
        self.assertNotIn('-I../Ganlib/lib/Darwin_arm64/modules/',rows[1]['argv'])
        self.assertIn('-I../Ganlib/lib/Darwin_arm64/modules/',rows[2]['argv'])
    def test_all_probe_calls_compile_or_query_never_run_outputs(self):
        for row in self.jobs():
            self.assertEqual(row['argv'][0],'/compiler/gfortran')
            self.assertTrue('-c' in row['argv'] or '--help=params' in row['argv'])
    def test_fixed_dependency_order_and_unchanged_gc_zero(self):
        rows=self.jobs()[2:9]
        self.assertEqual([r['argv'][-3] for r in rows],[s.Path(x).name for x in s.PROBE_DEPS])
        self.assertTrue(all(s.gc_flags(s.GC_ZERO)[0] in r['argv'] for r in rows))
    def test_unapproved_policy_refused(self):
        for p in ({'ggc_min_expand':1,'ggc_min_heapsize':4096},dict(s.GC_FIVE,extra=1)):
            with self.assertRaises(s.Refusal):s.gc_flags(p)
    def test_alternate_paths_refused(self):
        with self.assertRaises(s.Refusal):s.probe_jobs(dict(paths=dict(s.PATHS,build='/tmp/other'),tool_aliases=dict(fc='/f')))
    def test_report_output_uses_distinct_probe_path(self):
        with tempfile.TemporaryDirectory() as name:
            owner=s.Supervisor(dict(tool_pins={},tool_aliases={},operation='probe'),{},started=s.time.monotonic())
            with mock.patch.object(s,'C',Path(name).resolve()),mock.patch.object(owner,'checkpoint'),mock.patch.object(owner,'check'):
                terminal,failed=s.publish_gate(owner,dict(status='PASS_GC_PAIRS_NO_TRANSPORT'),None)
            self.assertFalse(failed);self.assertEqual(Path(terminal['report_pin']['path']).name,'PROBE_GATE.json.gz')
    def test_source_archived_object_exact_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name).resolve()/'a.o';path.write_bytes(b'exact object bytes')
            archive={};p,key=s.archive_probe_object(archive,path)
            other=path.with_name('b.o');other.write_bytes(path.read_bytes());p2,key2=s.archive_probe_object(archive,other)
            self.assertEqual(key,key2);self.assertEqual(len(archive),1)
            self.assertEqual(s.base64.b64decode(archive[key]['content_base64']),path.read_bytes())
    def test_actual_settings_log_requires_both_exact_numbers(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name).resolve()/'settings.log'
            path.write_text('  --param=ggc-min-expand=       5\n  --param=ggc-min-heapsize=     4096\n')
            row=dict(log=s.pin(path));s.check_gc_settings(row,s.GC_FIVE)
            with self.assertRaises(s.Refusal):s.check_gc_settings(row,s.GC_ZERO)
    def test_mutated_settings_log_refused(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name).resolve()/'settings.log';path.write_text('x');row=dict(log=s.pin(path));path.write_text('y')
            with self.assertRaises(s.Refusal):s.check_gc_settings(row,s.GC_FIVE)

class SupervisionTiming(unittest.TestCase):
    def test_measure_retains_refused_operation_timing(self):
        owner=SimpleNamespace(metrics={})
        with mock.patch.object(s.time,'monotonic',side_effect=[10.,10.7]),mock.patch.object(s.time,'process_time',side_effect=[3.,3.2]):
            with self.assertRaises(ValueError):
                with s.measure(owner,'scan'):raise ValueError('still measured')
        self.assertAlmostEqual(owner.metrics['scan']['wall_seconds'],.7)
        self.assertAlmostEqual(owner.metrics['scan']['self_cpu_seconds'],.2)
        self.assertEqual(owner.metrics['scan']['calls'],1)
    def test_per_command_metrics_are_deltas_not_cumulative(self):
        self.assertEqual(s.metric_delta({'scan':{'calls':9,'wall_seconds':1.5}}, {'scan':{'calls':5,'wall_seconds':1.0}}),
            {'scan':{'calls':4,'wall_seconds':.5}})
    def test_cpu_usage_keeps_self_and_children_separate(self):
        usage=[SimpleNamespace(ru_utime=2.,ru_stime=1.),SimpleNamespace(ru_utime=7.,ru_stime=3.)]
        with mock.patch.object(s.resource,'getrusage',side_effect=usage):values=s.cpu_usage()
        self.assertEqual(values,dict(self_user_seconds=2.,self_system_seconds=1.,children_user_seconds=7.,children_system_seconds=3.))

if __name__=='__main__':unittest.main()
