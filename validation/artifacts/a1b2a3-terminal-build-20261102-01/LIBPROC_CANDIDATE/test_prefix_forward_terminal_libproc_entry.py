"""Pure new-entry regressions; the declared suite also retains frozen study tests."""
from __future__ import annotations
import copy
import hashlib
import inspect
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
import prefix_forward_terminal_libproc_supervisor as s
import prefix_forward_terminal_libproc_worker as w
import TEST_MONITOR_PROCESS_CANDIDATE as observer_tests


def full_pin(path):
    return dict(path=str(path),size_bytes=17,sha256='a'*64,identity=[1,2,0o100644,1,17,100,100])


def preparation():
    pins = {f'/synthetic/source-{i}':full_pin(f'/synthetic/source-{i}') for i in range(295)}
    source = full_pin(s.OBSERVER_SOURCE); pins[source['path']] = source
    return dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_LIBPROC_PREPARATION_V1',status='PASS_PREPARATION_ONLY',
        operation='build',paths=dict(s.PATHS),limits=dict(s.LIMITS),resource_caps=dict(s.CAPS),
        source_pins=pins,source_closure_sha256=hashlib.sha256(s.raw_json(pins)).hexdigest(),
        transport_authorized=False,initialization_authorized=False,execution_admitted=False,
        observer_policy=dict(s.OBSERVER_POLICY),observer_source_pin=source,
        observer_qualification_pin=full_pin(s.OBSERVER_SOURCE.parent/'MONITOR_STUDY_V2_RESULT.json.gz'),
        observer_qualification_tool_pin=full_pin(s.OBSERVER_SOURCE.parent/'MONITOR_V2_STUDY_TOOL.json.gz'))


def request():
    value = dict.fromkeys(w.REQUEST_FIELDS)
    value.update(schema=w.REQUEST_SCHEMA,stage='prepare',owner_start=100.,paths=dict(w.PATHS),
        preparation_pin=full_pin(w.C/'PREPARATION_BUILD.json.gz'),
        build_claim_pin=full_pin(w.C/'BUILD_LAUNCH.json.gz'))
    return value


def launch_fixture():
    req,prep = request(),preparation(); prep['environment'] = {'threads':{'OMP_NUM_THREADS':'1'}}
    launch = dict(schema=w.LAUNCH_SCHEMA,operation='build',owner_started=req['owner_start'],owner_pid=123,
        preparation_pin=req['preparation_pin'],limits=prep['limits'],paths=dict(w.PATHS),
        transport_started=False,environment=prep['environment'],
        source_closure_sha256=prep['source_closure_sha256'],**w.observer_fields(prep))
    return req,prep,launch


def observation():
    api = observer_tests.FakeApi()
    api.rows[777] = observer_tests.task(777,100,444,100*1024)
    # Use a genuine bounded rescan of the fake tree, not fabricated totals.
    def change(api,kind,arg,count):
        if (kind,arg,count) == (6,100,2): api.rows[777]['ppid'] = 1
    api.on_list = change
    return observer_tests.backend(api).snapshot(100,200,200)


def owner(value=None):
    result = object.__new__(s.Supervisor)
    result.sampling = False; result.active_pgid = 200
    result.active = SimpleNamespace(pid=200); result.active_row = None
    result.sampled_peak = 0; result.peak_rows = []; result.metrics = {}
    result.process_observation = s.new_observation()
    result.check = mock.Mock()
    result.backend = SimpleNamespace(snapshot=mock.Mock(return_value=value))
    return result


class ScopeTests(unittest.TestCase):
    def test_scope_paths_and_original_limits_are_exact(self):
        self.assertEqual(s.PATHS,w.PATHS)
        self.assertEqual(s.SOURCE_COUNT,296)
        self.assertEqual(s.CAPS,dict(fresh_bytes=9*2**30,source_bytes=591*2**20))
        self.assertEqual(s.LIMITS,s.shared.LIMITS)
        self.assertEqual(s.LIMITS['host_seconds'],300)
        self.assertEqual(s.LIMITS['rss_bytes'],512*2**20)
        self.assertEqual(s.LIMITS['threads'],1)
        self.assertEqual(s.LIMITS['future_attempts_authorized'],0)
        self.assertEqual(s.WORKER,HERE/'prefix_forward_terminal_libproc_worker.py')
        self.assertEqual(s.RESOURCES,HERE/'a1b2a3_terminal_libproc_preparation.py')
        self.assertNotEqual(s.PATHS,s.shared.PATHS)
        self.assertEqual(set(s.PATHS),{'export','build','candidate','control'})
        self.assertEqual(s.OBSERVER_POLICY,w.OBSERVER_POLICY)
        self.assertEqual(s.OBSERVER_POLICY['poll_seconds'],.05)
        self.assertEqual(s.OBSERVER_POLICY['fd_interval_seconds'],.25)
        self.assertFalse(s.OBSERVER_POLICY['all_samples_retained'])

    def test_valid_pure_scope_grants_no_new_transport_or_initialization(self):
        value = preparation(); self.assertIs(s.validate_scope(value),value)
        w.validate_observer(value)
        for field in ('transport_authorized','initialization_authorized','execution_admitted'):
            bad = copy.deepcopy(value); bad[field] = True
            with self.subTest(field=field),self.assertRaises(s.Refusal): s.validate_scope(bad)

    def test_old_caps_mode_partial_sources_or_path_aliases_fail_scope(self):
        changes = (dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_V1'),
            dict(resource_caps=dict(fresh_bytes=67*2**27,source_bytes=518*2**20)),
            dict(paths=s.shared.PATHS),dict(operation='probe'),dict(status='DRAFT'),
            dict(source_closure_sha256='0'*64),dict(limits=dict(s.LIMITS,threads=2)))
        for change in changes:
            value = preparation(); value.update(change)
            with self.subTest(change=change),self.assertRaises(s.Refusal): s.validate_scope(value)
        for count in (282,287,295):
            value = preparation()
            for key in list(value['source_pins'])[:296-count]: value['source_pins'].pop(key)
            value['source_closure_sha256'] = hashlib.sha256(s.raw_json(value['source_pins'])).hexdigest()
            with self.subTest(count=count),self.assertRaises(s.Refusal): s.validate_scope(value)

    def test_observer_identity_policy_and_evidence_are_part_of_new_authority(self):
        for kind in ('policy','source-path','source-digest','report-path','tool-path','compact'):
            value = preparation()
            if kind == 'policy': value['observer_policy']['maximum_batches'] = 4
            elif kind == 'source-path': value['observer_source_pin']['path'] = '/synthetic/observer.py'
            elif kind == 'source-digest': value['observer_source_pin'] = dict(value['observer_source_pin'],sha256='f'*64)
            elif kind == 'report-path': value['observer_qualification_pin']['path'] = str(s.OBSERVER_SOURCE.parent/'MONITOR_STUDY_RESULT.json.gz')
            elif kind == 'tool-path': value['observer_qualification_tool_pin']['path'] = '/synthetic/tool.json'
            else: value['observer_qualification_pin'].pop('identity')
            with self.subTest(kind=kind),self.assertRaises((s.Refusal,RuntimeError)): s.validate_observer(value)
            with self.subTest(worker=kind),self.assertRaises(RuntimeError): w.validate_observer(value)

    def test_complete_physics_recipe_and_gc_settings_are_not_shortened(self):
        self.assertEqual(s.STAGE_SEQUENCE,('prepare','metadata','libraries',*('next',)*14,'final'))
        self.assertEqual(len(w.RUNTIME_NAMES),7)
        self.assertEqual(w.GC_POLICY,w.shared.GC_POLICY)
        self.assertIs(w.lineage,w.shared.lineage)
        self.assertIs(w.verify_loaded_sources,w.shared.verify_loaded_sources)
        self.assertEqual(w.STATE_FIELDS,w.shared.STATE_FIELDS)
        self.assertEqual(w.recipe.ON,'first-forward-prefix-active-terminal80')
        for field in ('terminal_snapshot_executed','real_inner_gate_witness_executed',
                      'native_equivalence_claimed','numeric_equivalence_claimed'):
            self.assertIs(w.QUALIFICATION[field],False)
        self.assertEqual(s.ENVELOPES,dict(export=32*2**20,build=512*2**20,candidate=96*2**20,control=5*2**20))

    def test_owner_clock_is_not_reset_after_import_or_setup(self):
        prep = dict(tool_pins={},tool_aliases={})
        with mock.patch.object(s.observer,'Backend'):
            default = s.Supervisor(prep,{})
            explicit = s.Supervisor(prep,{},started=123.25)
        self.assertEqual((default.started,default.deadline),(s.STARTED,s.STARTED+300))
        self.assertEqual((explicit.started,explicit.deadline),(123.25,423.25))
        text = inspect.getsource(s)
        self.assertLess(text.index('STARTED = time.monotonic()'),text.index('import argparse'))


class WorkerIdentityTests(unittest.TestCase):
    def test_new_claim_has_exact_owner_clock_and_observer_pins(self):
        req,prep,value = launch_fixture()
        with mock.patch.object(w.os,'getppid',return_value=123),mock.patch.object(w.old,'read_pin',return_value=value):
            self.assertIs(w.validate_launch(req,prep),value)
        for key,new in (('schema','SPOT_PREFIX_FORWARD_TERMINAL_BUILD_LAUNCH_V1'),
            ('owner_started',101.),('owner_pid',124),('paths',w.shared.PATHS),
            ('transport_started',True),('source_closure_sha256','0'*64),('observer_policy',{})):
            bad = copy.deepcopy(value); bad[key] = new
            with self.subTest(key=key),mock.patch.object(w.os,'getppid',return_value=123), \
                 mock.patch.object(w.old,'read_pin',return_value=bad),self.assertRaises(RuntimeError):
                w.validate_launch(req,prep)

    def test_missing_observer_pin_or_extra_claim_field_is_refused(self):
        req,prep,value = launch_fixture()
        for key in (*w.OBSERVER_PIN_KEYS,'extra'):
            bad = copy.deepcopy(value)
            if key == 'extra': bad[key] = False
            else: bad.pop(key)
            with self.subTest(key=key),mock.patch.object(w.old,'read_pin',return_value=bad),self.assertRaises(RuntimeError):
                w.validate_launch(req,prep)

    def test_old_claim_and_request_stop_before_evidence_read_or_write(self):
        req = request(); req['build_claim_pin']['path'] = str(w.shared.C/'BUILD_LAUNCH.json.gz')
        with mock.patch.object(w.old,'read_pin',side_effect=AssertionError('read before path refusal')):
            with self.assertRaises(RuntimeError): w.validate_launch(req,{})
        for key,new in (('schema',w.shared.REQUEST_SCHEMA),('stage','probe'),
                        ('paths',w.shared.PATHS),('owner_start',float('nan'))):
            req = request(); req[key] = new
            with self.subTest(key=key),mock.patch.object(w.old,'read_pin',side_effect=AssertionError('unexpected read')):
                with self.assertRaises(RuntimeError): w.run_worker(req,{})


class SamplingAdapterTests(unittest.TestCase):
    def test_ps_group_raw_wait_and_independent_recovery_are_inherited(self):
        for name in ('group','close_active','_close_active','recover_wrapper','emergency_cleanup',
                     'check','_table','verify_tool'):
            with self.subTest(name=name):
                self.assertIs(getattr(s.Supervisor,name),getattr(s.shared.Supervisor,name))
                self.assertNotIn(name,s.Supervisor.__dict__)

    def test_only_sampling_routes_to_libproc_and_cleanup_keeps_old_table(self):
        own = owner(); old_rows = [(100,1,100,1)]; new_rows = [(100,1,100,2)]
        own.native_table = mock.Mock(return_value=new_rows)
        with mock.patch.object(s.shared.Supervisor,'table',return_value=old_rows) as old_table:
            self.assertIs(own.table(123.),old_rows)
            own.sampling = True; self.assertIs(own.table(124.),new_rows)
            old_table.assert_called_once_with(123.)
            own.native_table.assert_called_once_with()

    def test_sampling_flag_cannot_leak_on_failure_or_recurse(self):
        own = owner(); seen = []
        def complete(current): seen.append(current.sampling); return 'sampled'
        with mock.patch.object(s.shared.Supervisor,'sample',complete): self.assertEqual(own.sample(),'sampled')
        self.assertEqual(seen,[True]); self.assertFalse(own.sampling)
        with mock.patch.object(s.shared.Supervisor,'sample',side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError): own.sample()
        self.assertFalse(own.sampling)
        own.sampling = True
        with self.assertRaises(s.Refusal): own.sample()

    def test_conservative_union_updates_peak_but_fd_receives_only_current_rows(self):
        value = observation()
        own = owner(value); own.active_row = {'process_observation':s.new_observation()}
        with mock.patch.object(s.os,'getpid',return_value=100): rows = own.native_table()
        self.assertIs(rows,value['rows'])
        self.assertEqual(own.sampled_peak,value['rss_bytes'])
        self.assertEqual(own.peak_rows,value['charged_rss_rows'])
        self.assertNotIn(777,{row[0] for row in rows})
        self.assertEqual(own.process_observation['samples'],1)
        self.assertEqual(own.active_row['process_observation']['samples'],1)
        args = own.backend.snapshot.call_args.args
        self.assertEqual(args[:3],(100,200,200))
        self.assertIs(args[3].__func__,s.Supervisor.raw_gone)
        original_peak = own.sampled_peak
        own.backend.snapshot.return_value = observer_tests.backend(observer_tests.FakeApi()).snapshot(100,200,200)
        with mock.patch.object(s.os,'getpid',return_value=100): own.native_table()
        self.assertEqual(own.sampled_peak,original_peak)
        self.assertEqual(own.process_observation['samples'],2)

    def test_adapter_rejects_512mib_equality_even_if_backend_is_faulty(self):
        own = owner(dict(rows=[],charged_rss_rows=[(100,1,100,512*1024)],rss_bytes=512*2**20))
        with self.assertRaises(s.Refusal): own.native_table()
        self.assertEqual(own.sampled_peak,512*2**20)
        self.assertEqual(own.process_observation['samples'],0)

    def test_direct_disappearance_only_uses_owned_raw_wait(self):
        own = owner(); own.active = SimpleNamespace(pid=200,poll=mock.Mock(return_value={'raw_status':0}))
        self.assertEqual(own.raw_gone(200),{'raw_status':0})
        own.active.poll.assert_called_once_with('native_observer_disappearance')
        with self.assertRaises(s.Refusal): own.raw_gone(201)
        own.active = None
        with self.assertRaises(s.Refusal): own.raw_gone(200)


class ObservationReceiptTests(unittest.TestCase):
    def test_only_peak_is_retained_but_counts_and_latency_cover_every_sample(self):
        value = observer_tests.backend(observer_tests.FakeApi()).snapshot(100,200,200)
        summary = s.new_observation(10.)
        s.record_observation(summary,value,10.1,10.2)
        lower = copy.deepcopy(value); lower['rss_bytes'] -= 1
        s.record_observation(summary,lower,10.3,10.4)
        s.close_observation(summary,10.5)
        self.assertEqual(summary['samples'],2)
        self.assertEqual(summary['peak_rss_bytes'],value['rss_bytes'])
        self.assertEqual(summary['peak_snapshot'],s.snapshot_evidence(value))
        self.assertAlmostEqual(summary['maximum_finish_to_next_start_seconds'],.1)
        self.assertAlmostEqual(summary['total_observer_seconds'],.2)
        self.assertAlmostEqual(summary['first_sample_delay_seconds'],.1)
        self.assertAlmostEqual(summary['last_sample_to_close_seconds'],.1)
        self.assertFalse(summary['all_samples_retained'])
        for key,count in value['metrics'].items():
            if key in summary['backend_counters']: self.assertEqual(summary['backend_counters'][key],2*count)

    def test_nonfinite_overlap_and_before_owner_intervals_are_refused(self):
        value = observer_tests.backend(observer_tests.FakeApi()).snapshot(100,200,200)
        for started,finished in ((float('nan'),1.),(1.,float('inf')),(11.,10.),(9.,9.5)):
            with self.subTest(started=started,finished=finished),self.assertRaises(s.Refusal):
                s.record_observation(s.new_observation(10.),value,started,finished)
        summary = s.new_observation(); s.record_observation(summary,value,10.,11.)
        with self.assertRaises(s.Refusal): s.record_observation(summary,value,10.5,12.)
        with self.assertRaises(s.Refusal): s.close_observation(summary,10.5)


class PermanentObservationTests(unittest.TestCase):
    def command(self):
        # Include raw exits, independently reaped ownership, stdout identity,
        # timing, original argv and an unrelated future field. Projection must
        # preserve every one, not a hand-maintained allowlist of familiar keys.
        return dict(label='compile-fixture',argv=['/synthetic/fc','-c','one.f'],
            original_recipe_argv=['/synthetic/fc','-c','one.f'],cwd='/synthetic/build',
            owner_pid=100,pid=200,owner_started=10.,start_monotonic=11.,end_monotonic=12.,
            returncode=0,raw_status=0,exit_status_observed=True,launch_attempts=1,
            timed_out=False,error=None,log=full_pin('/synthetic/build/logs/compile-fixture.log'),
            cleanup=dict(cleanup_complete=True,direct_child=dict(state='REAPED',reaped=True,
                raw_status=0,returncode=0,ownership_valid=False)),
            process_observation=dict(samples=1,peak_rss_bytes=12345,
                peak_snapshot={'observed_identities':{'200':{'start_sec':1000,'rss_observed_bytes':[12345]}}}),
            future_original_evidence=dict(retained='unchanged'))

    def test_projection_preserves_all_raw_exit_log_and_other_fields_without_mutating_input(self):
        row = self.command(); before = copy.deepcopy(row); projected = w.permanent_command(row)
        self.assertEqual(row,before)
        expected = {key:value for key,value in row.items() if key != 'process_observation'}
        self.assertEqual(set(projected),set(expected)|{'process_observation_sha256'})
        self.assertEqual({key:projected[key] for key in expected},expected)
        self.assertNotIn('process_observation',projected)
        self.assertEqual(projected['process_observation_sha256'],
            hashlib.sha256(w.recipe.canonical(row['process_observation'])).hexdigest())

    def test_every_observer_change_changes_the_persistent_summary_binding(self):
        original = self.command(); reference = w.permanent_command(original)
        for kind in ('rss','identity','count','extra'):
            changed = copy.deepcopy(original); value = changed['process_observation']
            if kind == 'rss': value['peak_rss_bytes'] += 1
            elif kind == 'identity': value['peak_snapshot']['observed_identities']['200']['start_sec'] += 1
            elif kind == 'count': value['samples'] += 1
            else: value['additional_observation'] = False
            with self.subTest(kind=kind):
                actual = w.permanent_command(changed)
                self.assertNotEqual(actual['process_observation_sha256'],reference['process_observation_sha256'])
                self.assertEqual({k:v for k,v in actual.items() if k != 'process_observation_sha256'},
                                 {k:v for k,v in reference.items() if k != 'process_observation_sha256'})

    def test_report_marker_is_explicit_and_double_projection_or_preinjected_hash_is_rejected(self):
        source = dict(commands=[self.command()],status='PASS_SOURCE_BUILD_NO_TRANSPORT',
            runtime_files={'Dragon':full_pin('/synthetic/Dragon')},transport_executed=False)
        before = copy.deepcopy(source); result = w.permanent_report(source)
        self.assertEqual(source,before)
        self.assertEqual(result['command_observation_storage'],
            'full-control-evidence-with-per-command-canonical-sha256')
        self.assertIs(w.validate_permanent_report(result),result)
        self.assertEqual(result['runtime_files'],source['runtime_files'])
        with self.assertRaises(RuntimeError): w.permanent_report(result)
        for kind in ('missing','not-dict','preinjected'):
            row = self.command()
            if kind == 'missing': row.pop('process_observation')
            elif kind == 'not-dict': row['process_observation'] = []
            else: row['process_observation_sha256'] = 'a'*64
            with self.subTest(kind=kind),self.assertRaises(RuntimeError): w.permanent_command(row)

    def test_archive_marker_missing_malformed_digest_or_full_observer_mixing_is_rejected(self):
        report = w.permanent_report(dict(commands=[self.command()]))
        for kind in ('marker','missing','short','uppercase','nonhex','nonstring','mixed'):
            bad = copy.deepcopy(report); row = bad['commands'][0]
            if kind == 'marker': bad['command_observation_storage'] = 'observer-discarded'
            elif kind == 'missing': row.pop('process_observation_sha256')
            elif kind == 'short': row['process_observation_sha256'] = 'a'*63
            elif kind == 'uppercase': row['process_observation_sha256'] = 'A'*64
            elif kind == 'nonhex': row['process_observation_sha256'] = 'g'*64
            elif kind == 'nonstring': row['process_observation_sha256'] = 0
            else: row['process_observation'] = self.command()['process_observation']
            with self.subTest(kind=kind),self.assertRaises(RuntimeError): w.validate_permanent_report(bad)

    def test_compact_permanent_bytes_are_sorted_stable_and_decode_to_all_original_values(self):
        report = dict(z_note='original record kept',commands=[self.command()],a_status='PASS_SOURCE_BUILD_NO_TRANSPORT')
        before = copy.deepcopy(report); expected = w.permanent_report(report)
        raw = w.permanent_report_bytes(report)
        self.assertIsInstance(raw,bytes)
        self.assertEqual(json.loads(raw),expected)
        self.assertEqual(raw,(json.dumps(expected,sort_keys=True,ensure_ascii=False,
            allow_nan=False,separators=(',',':'))+'\n').encode('utf-8'))
        self.assertEqual(raw,w.permanent_report_bytes(dict(reversed(list(report.items())))))
        self.assertTrue(raw.endswith(b'\n')); self.assertFalse(raw.endswith(b'\n\n'))
        self.assertEqual(report,before)

    def test_compact_permanent_serialization_refuses_nonfinite_original_fields(self):
        for value in (float('nan'),float('inf'),-float('inf')):
            report = dict(commands=[self.command()],cpu_usage={'seconds':value})
            with self.subTest(value=value),self.assertRaises(ValueError):
                w.permanent_report_bytes(report)


if __name__ == '__main__': unittest.main()
