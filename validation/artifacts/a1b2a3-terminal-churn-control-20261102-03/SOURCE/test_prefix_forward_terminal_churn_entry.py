"""Pure new-scope entry, sampling, evidence and storage regression fixtures."""
from __future__ import annotations
import copy
import errno
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import prefix_forward_terminal_churn_supervisor as supervisor
import prefix_forward_terminal_churn_worker as worker
import test_process_churn_observer as fixtures
import process_churn_evidence as reader

observer=fixtures.m


def pin(path,data=b'x'):
    return dict(path=str(path),size_bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                identity=[1,2,33188,1,len(data),6,7])


def receipt_fixture():
    sources={str(supervisor.ROOT/f'fake-source-{i}.py'):pin(supervisor.ROOT/f'fake-source-{i}.py')
             for i in range(supervisor.SOURCE_COUNT-1)}
    source=pin(supervisor.OBSERVER_SOURCE);sources[source['path']]=source
    return dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_CHURN_PREPARATION_V1',status='PASS_PREPARATION_ONLY',
        operation='build',paths=dict(supervisor.PATHS),limits=dict(supervisor.LIMITS),
        resource_caps=dict(supervisor.CAPS),source_pins=sources,
        source_closure_sha256=hashlib.sha256(supervisor.raw_json(sources)).hexdigest(),
        observer_policy=dict(observer.POLICY),observer_source_pin=source,
        observer_qualification_pin=pin(supervisor.HERE/'EXIT_NATIVE_RESULT.json.gz'),
        observer_qualification_tool_pin=pin(supervisor.HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
        environment=dict(threads={name:'1' for name in supervisor.THREADS}),
        accounting_paths=dict(supervisor.ACCOUNTING_PATHS),
        failure_boundary_pin=pin(supervisor.C/'RETRY_BASELINE.json.gz'),
        readonly_export_pin=pin(Path(worker.PATHS['export'])/'runtime/a1b2a3/source_manifest.json'),
        source_envelopes=dict(supervisor.SOURCE_ENVELOPES),
        execution_envelopes=dict(supervisor.ENVELOPES,export=0),
        transport_authorized=False,initialization_authorized=False,execution_admitted=False)


def launch_fixture():
    receipt=receipt_fixture();claim=pin(worker.C/'BUILD_LAUNCH.json.gz')
    prep=pin(worker.C/'PREPARATION_BUILD.json.gz')
    request=dict(build_claim_pin=claim,owner_start=1000.,preparation_pin=prep)
    launch=dict(schema=worker.LAUNCH_SCHEMA,operation='build',owner_started=1000.,owner_pid=777,
        preparation_pin=prep,limits=receipt['limits'],paths=dict(worker.PATHS),transport_started=False,
        environment=receipt['environment'],source_closure_sha256=receipt['source_closure_sha256'],
        **worker.observer_fields(receipt),**{key:receipt[key] for key in worker.LAUNCH_ADDITIONAL_FIELDS})
    return receipt,request,launch


def repaired_snapshot(*,pending=False):
    f=fixtures.Fixture()
    f.api.tasks[102]=([f.api.rows[102],OSError(errno.ESRCH,'pending'),f.disappear(102)] if pending else
                      [f.api.rows[102],f.disappear(102)])
    f.kill_scripts[102]=[None,OSError(errno.ESRCH,'gone')] if pending else [OSError(errno.ESRCH,'gone')]
    return f.snapshot()


class ScopeTests(unittest.TestCase):
    def test_new_paths_full_caps_and_frozen_observer_are_exact(self):
        self.assertEqual(supervisor.SOURCE_COUNT,348)
        self.assertEqual(worker.SOURCE_COUNT,348)
        self.assertEqual(supervisor.PATHS,worker.PATHS)
        self.assertEqual(supervisor.C,worker.C)
        self.assertEqual(supervisor.HERE,supervisor.C/'SOURCE')
        self.assertEqual(supervisor.CAPS,dict(fresh_bytes=77*2**27,source_bytes=640*2**20))
        self.assertEqual(set(supervisor.PATHS),{'export','build','candidate','control'})
        self.assertEqual(set(supervisor.ACCOUNTING_PATHS),set(supervisor.PATHS)|{'backup'})
        self.assertEqual(supervisor.ACCOUNTING_PATHS['build'],supervisor.PATHS['build'])
        self.assertEqual(supervisor.ACCOUNTING_PATHS['control'],str(supervisor.C))
        self.assertEqual(supervisor.ACCOUNTING_PATHS['backup'],str(supervisor.BACKUP))
        self.assertEqual(supervisor.OBSERVER_POLICY,observer.POLICY)
        self.assertEqual(worker.OBSERVER_POLICY,observer.POLICY)
        self.assertEqual(supervisor.OBSERVER_SOURCE,Path(observer.__file__).resolve())
        self.assertEqual(supervisor.LAUNCH_ADDITIONAL_FIELDS,worker.LAUNCH_ADDITIONAL_FIELDS)

    def test_300_290_512_single_thread_gc_and_complete_recipe_unchanged(self):
        self.assertEqual(supervisor.LIMITS,supervisor.shared.LIMITS)
        self.assertEqual(supervisor.LIMITS['host_seconds'],300)
        self.assertEqual(supervisor.LIMITS['rss_bytes'],512*2**20)
        self.assertEqual(supervisor.LIMITS['threads'],1)
        self.assertEqual(supervisor.LIMITS['compilation_jobs'],1)
        self.assertEqual(supervisor.LIMITS['future_transport_wall_cpu_seconds'],20)
        self.assertEqual(supervisor.LIMITS['future_attempts_authorized'],0)
        self.assertEqual(worker.GC_POLICY,worker.shared.GC_POLICY)
        self.assertEqual(len(supervisor.STAGE_SEQUENCE),18)
        self.assertEqual(len(supervisor.RUNTIME_NAMES),7)
        self.assertEqual(supervisor.FINAL_RECEIPT_RESERVE,256*1024)
        self.assertEqual(worker.FINAL_RECEIPT_RESERVE,256*1024)

    def test_formal_scope_positive_and_old_identity_or_caps_refused(self):
        value=receipt_fixture();self.assertIs(supervisor.validate_scope(value),value)
        for mutate in (lambda r:r.update(schema='SPOT_PREFIX_FORWARD_TERMINAL_RETRY_PREPARATION_V1'),
                       lambda r:r['resource_caps'].update(source_bytes=591*2**20),
                       lambda r:r['resource_caps'].update(fresh_bytes=9*2**30),
                       lambda r:r['source_pins'].pop(next(iter(r['source_pins']))),
                       lambda r:r.update(transport_authorized=True),
                       lambda r:r.update(operation='probe'),
                       lambda r:r['paths'].update(build=supervisor.PATHS['build']+'/REBUILD_02')):
            changed=copy.deepcopy(value);mutate(changed)
            with self.assertRaises(supervisor.Refusal):supervisor.validate_scope(changed)

    def test_previous_parent_debt_or_five_key_worker_source_map_refused(self):
        for mutate in (lambda r:r['accounting_paths'].update(build=str(Path(supervisor.PATHS['build']).parent)),
                       lambda r:r['accounting_paths'].pop('backup'),
                       lambda r:r['source_envelopes'].update(backup=4*2**20),
                       lambda r:r['execution_envelopes'].update(export=1),
                       lambda r:r['execution_envelopes'].update(build=511*2**20),
                       lambda r:r['failure_boundary_pin'].update(path=str(supervisor.C/'old.json.gz'))):
            changed=receipt_fixture();mutate(changed)
            with self.assertRaises(supervisor.Refusal):supervisor.validate_scope(changed)

    def test_new_native_qualification_cannot_be_replaced_by_pure_or_old_scope(self):
        for module in (supervisor,worker):
            self.assertIsNone(module.validate_observer(receipt_fixture()))
            for field,bad in [('observer_source_pin',supervisor.HERE/'process_churn_observer.py'),
                              ('observer_qualification_pin',supervisor.OBSERVER_FOLDER/'CHURN_PURE_002.json.gz'),
                              ('observer_qualification_tool_pin',supervisor.C/'EXIT_NATIVE_RESULT_TOOL_RETURN.json')]:
                value=receipt_fixture();value[field]=pin(bad)
                with self.subTest(module=module.__name__,field=field), self.assertRaises(RuntimeError):
                    module.validate_observer(value)

    def test_exact_launch_positive_and_every_provenance_field_checked(self):
        receipt,request,launch=launch_fixture()
        with patch.object(worker.old,'read_pin',return_value=launch),patch.object(worker.os,'getppid',return_value=777):
            self.assertEqual(worker.validate_launch(request,receipt),launch)
        for key in worker.LAUNCH_ADDITIONAL_FIELDS+worker.OBSERVER_PIN_KEYS:
            bad=copy.deepcopy(launch);bad[key]={'wrong':True}
            with patch.object(worker.old,'read_pin',return_value=bad),patch.object(worker.os,'getppid',return_value=777):
                with self.subTest(field=key),self.assertRaises(RuntimeError):worker.validate_launch(request,receipt)

    def test_launch_owner_clock_status_and_extra_fields_rejected(self):
        receipt,request,launch=launch_fixture()
        for mutate in (lambda v:v.update(owner_started=1001.),lambda v:v.update(owner_pid=778),
                       lambda v:v.update(schema='SPOT_PREFIX_FORWARD_TERMINAL_RETRY_BUILD_LAUNCH_V1'),
                       lambda v:v.update(transport_started=True),lambda v:v.update(retry_authorized=True),
                       lambda v:v.pop('readonly_export_pin')):
            changed=copy.deepcopy(launch);mutate(changed)
            with patch.object(worker.old,'read_pin',return_value=changed),patch.object(worker.os,'getppid',return_value=777):
                with self.assertRaises(RuntimeError):worker.validate_launch(request,receipt)


class GateTests(unittest.TestCase):
    def test_readonly_export_refuses_write_before_old_gate(self):
        gate=object.__new__(worker.ReadonlyExportWriteGate)
        gate.paths={key:Path(value) for key,value in worker.PATHS.items()}
        with patch.object(worker.old.WriteGate,'before_write',return_value='accepted') as base:
            for target in (gate.paths['export'],gate.paths['export']/'runtime/a1b2a3/source_manifest.json'):
                with self.assertRaises(RuntimeError):gate.before_write(target,1,'export')
            base.assert_not_called()
            self.assertEqual(gate.before_write(gate.paths['build']/'source.f',1,'build'),'accepted')

    def test_worker_honors_256k_final_slot_not_old128k_slot(self):
        gate=object.__new__(worker.ReadonlyExportWriteGate)
        gate.physical={'control':7*2**20};gate.usage={'control':[7*2**20-256*1024-1,0]}
        with patch.object(worker.old.WriteGate,'checkpoint'):
            gate.checkpoint()
            gate.usage['control'][0]+=1
            with self.assertRaises(RuntimeError):gate.checkpoint()

    def test_scanner_owns_five_full_domains_and_no_old_child_prefix(self):
        with patch.object(supervisor,'scan_roots',return_value={'sentinel':True}) as scan:
            self.assertEqual(supervisor.scan_owned(),{'sentinel':True})
        self.assertEqual(scan.call_args.args[0],supervisor.ACCOUNTING_PATHS)
        self.assertTrue(supervisor.binary_eligible('build','source/Ganlib/src/clecop.o'))
        self.assertTrue(supervisor.binary_eligible('build','source/Ganlib/lib/libGanlib.a'))
        self.assertTrue(supervisor.binary_eligible('candidate',supervisor.RUNTIME_NAMES[0]))
        self.assertFalse(supervisor.binary_eligible('export','source/file.o'))
        self.assertFalse(supervisor.binary_eligible('backup','runtime/Dragon'))
        self.assertFalse(supervisor.binary_eligible('control','source/file.o'))
        self.assertFalse(supervisor.binary_eligible('build','source/file.f'))
        for path in ('../foreign.o','/tmp/foreign.o'):
            with self.assertRaises(supervisor.Refusal):supervisor.binary_eligible('build',path)

    def test_checkpoint_charges_backup_source_and_control_reserve(self):
        owner=object.__new__(supervisor.Supervisor)
        owner.check=lambda:None;owner.last_scan=0;owner.usage={};owner.peak_usage={}
        owner.forecast_free=None;owner.unlinked=0;owner.final_publication=False
        usage={key:dict(bytes=1,source_bytes=1,files=1,confirmed_gone_during_scan=0)
               for key in supervisor.ACCOUNTING_PATHS}
        with patch.object(supervisor,'scan_owned',side_effect=lambda:copy.deepcopy(usage)),patch.object(supervisor,'measure',return_value=nullcontext()):
            owner.checkpoint(force=True)
            for role,field,limit in [('backup','bytes',4*2**20),('backup','source_bytes',4*2**20),
                                     ('build','source_bytes',32*2**20),('control','bytes',7*2**20-256*1024)]:
                usage[role][field]=limit
                with self.subTest(role=role,field=field),self.assertRaises(supervisor.Refusal):owner.checkpoint(force=True)
                usage[role][field]=1


class ObservationTests(unittest.TestCase):
    def test_success_snapshot_projection_is_exact_frozen_reader_shape(self):
        value=repaired_snapshot(pending=True);saved=supervisor.snapshot_evidence(value)
        self.assertEqual(saved,value)
        checked=reader.validate_snapshot(saved,owner_pid=100,direct_pid=101,uid=501,ruid=501)
        self.assertEqual(checked['confirmed_exit_repairs'],1)
        self.assertEqual(checked['batches'],2)

    def test_nonpeak_repair_and_exit_records_survive_complete_summary(self):
        f=fixtures.Fixture();f.api.rows[102]['resident_bytes']=2**20
        high=f.snapshot();low=repaired_snapshot(pending=True)
        summary=supervisor.new_observation(1000.)
        supervisor.record_observation(summary,high,1000.1,1000.2)
        supervisor.record_observation(summary,low,1000.3,1000.4)
        supervisor.close_observation(summary,1000.5)
        self.assertEqual(summary['peak_snapshot'],high)
        self.assertEqual(summary['repair_records'],[dict(sample_index=2,repair=low['repair_records'][0])])
        self.assertEqual(summary['exit_boundary_evidence'],[dict(sample_index=2,event=e) for e in low['exit_boundary_evidence']])
        counters=summary['backend_counters']
        self.assertEqual(counters['confirmed_exit_repairs'],1)
        self.assertEqual(counters['gone_retries'],0)
        self.assertEqual(counters['batches'],summary['samples']+summary['retries'])
        self.assertEqual(summary['retries'],counters['instability_retries'])

    def test_global_and_per_command_repair_indices_are_independently_scoped(self):
        initial=fixtures.Fixture().snapshot();value=repaired_snapshot()
        global_summary=supervisor.new_observation(999.);row_summary=supervisor.new_observation(1000.)
        supervisor.record_observation(global_summary,initial,999.1,999.2)
        for summary in (global_summary,row_summary):supervisor.record_observation(summary,value,1000.1,1000.2)
        self.assertEqual(global_summary['repair_records'][0]['sample_index'],2)
        self.assertEqual(row_summary['repair_records'][0]['sample_index'],1)
        self.assertEqual(global_summary['repair_records'][0]['repair'],row_summary['repair_records'][0]['repair'])

    def test_repair_counters_or_witness_cannot_reuse_old_batch_semantics(self):
        for mutate in (lambda v:v['metrics'].update(gone_retries=1),
                       lambda v:v['metrics'].update(confirmed_exit_repairs=0),
                       lambda v:v.update(retries=1),lambda v:v['repair_records'].clear(),
                       lambda v:v['repair_records'][0].update(restart_from='final_tasks')):
            value=repaired_snapshot();mutate(value)
            with self.assertRaises(RuntimeError):
                supervisor.record_observation(supervisor.new_observation(0.),value,1.,2.)

    def owner(self,backend):
        owner=object.__new__(supervisor.Supervisor)
        owner.check=lambda:None;owner.backend=backend;owner.active=SimpleNamespace(pid=101)
        owner.active_pgid=101;owner.sampled_peak=0;owner.peak_rows=[];owner.metrics={}
        owner.process_observation=supervisor.new_observation(0.)
        owner.active_row={'process_observation':supervisor.new_observation(0.)}
        return owner

    def test_native_sampling_returns_current_fd_set_but_charges_all_batches(self):
        value=repaired_snapshot();owner=self.owner(SimpleNamespace(snapshot=lambda *args:value))
        with patch.object(supervisor,'measure',return_value=nullcontext()),patch.object(supervisor.time,'monotonic',side_effect=[1.,2.]):
            rows=owner.native_table()
        self.assertEqual(rows,value['rows'])
        self.assertEqual(owner.sampled_peak,value['rss_bytes'])
        self.assertGreater(owner.sampled_peak,value['current_rows_rss_bytes'])
        self.assertEqual(owner.peak_rows,value['charged_rss_rows'])
        self.assertEqual(owner.process_observation['repair_records'][0]['repair'],value['repair_records'][0])

    def test_original_ps_group_cleanup_and_reaping_paths_are_inherited(self):
        self.assertIs(supervisor.Supervisor.group,supervisor.shared.Supervisor.group)
        self.assertIs(supervisor.Supervisor.close_active,supervisor.shared.Supervisor.close_active)
        self.assertIs(supervisor.Supervisor._close_active,supervisor.shared.Supervisor._close_active)
        owner=object.__new__(supervisor.Supervisor);owner.sampling=False
        with patch.object(supervisor.shared.Supervisor,'table',return_value=['ps']) as old:
            self.assertEqual(owner.table(123),['ps']);old.assert_called_once_with(123)
        owner.sampling=True
        with patch.object(supervisor.Supervisor,'native_table',return_value=['native']):
            self.assertEqual(owner.table(),['native'])

    def test_sample_flag_is_restored_on_refusal(self):
        owner=object.__new__(supervisor.Supervisor);owner.sampling=False
        with patch.object(supervisor.shared.Supervisor,'sample',side_effect=supervisor.Refusal('stop')):
            with self.assertRaises(supervisor.Refusal):owner.sample()
        self.assertFalse(owner.sampling)

    def test_capacity_failure_scalar_is_merged_without_inventing_current_rows(self):
        error=observer.Refusal('capacity')
        error.observation_evidence=dict(status='REFUSED_EVIDENCE_CAPACITY',complete=False,
            partial_observed=dict(rss_bytes=128*2**20,current_scope_complete=False,current_pid_count=None))
        def fail(*args):raise error
        owner=self.owner(SimpleNamespace(snapshot=fail))
        with patch.object(supervisor,'measure',return_value=nullcontext()):
            with self.assertRaises(observer.Refusal):owner.native_table()
        self.assertEqual(owner.sampled_peak,128*2**20)
        self.assertEqual(owner.peak_rows,[])
        self.assertIs(supervisor.error_record(error)['observation_evidence'],error.observation_evidence)
        self.assertEqual(owner.process_observation['samples'],0)


class PermanentEvidenceTests(unittest.TestCase):
    def report(self):
        value=repaired_snapshot();summary=supervisor.new_observation(0.)
        supervisor.record_observation(summary,value,1.,2.);supervisor.close_observation(summary,3.)
        return dict(status='PASS_SOURCE_BUILD_NO_TRANSPORT',commands=[dict(label='original',argv=['/fixed/compiler'],
            raw_status=0,returncode=0,exit_status_observed=True,cleanup=dict(cleanup_complete=True,raw_reap={'pid':101}),
            log=dict(path='/fixed/raw.log',size_bytes=13,sha256='a'*64),process_observation=summary)])

    def test_compact_permanent_storage_preserves_all_raw_fields_and_binds_full_repairs(self):
        report=self.report();original=copy.deepcopy(report);normalized=worker.permanent_report(report)
        self.assertEqual(report,original)
        row=normalized['commands'][0];full=report['commands'][0]
        self.assertEqual({k:v for k,v in row.items() if k!='process_observation_sha256'},
                         {k:v for k,v in full.items() if k!='process_observation'})
        self.assertEqual(row['process_observation_sha256'],hashlib.sha256(worker.recipe.canonical(full['process_observation'])).hexdigest())
        changed=copy.deepcopy(report);changed['commands'][0]['process_observation']['repair_records'][0]['repair']['pid']=999
        self.assertNotEqual(worker.permanent_report(changed)['commands'][0]['process_observation_sha256'],row['process_observation_sha256'])

    def test_permanent_bytes_stable_sort_and_full_object_roundtrip(self):
        report=self.report();raw=worker.permanent_report_bytes(report)
        self.assertEqual(json.loads(raw),worker.permanent_report(report))
        self.assertTrue(raw.endswith(b'\n'))
        reversed_report=dict(reversed(list(report.items())))
        self.assertEqual(worker.permanent_report_bytes(reversed_report),raw)
        decoded=json.loads(raw)
        self.assertIs(worker.validate_permanent_report(decoded),decoded)

    def test_preset_digest_marker_nonfinite_or_full_payload_cannot_be_smuggled(self):
        report=self.report();report['commands'][0]['process_observation_sha256']='a'*64
        with self.assertRaises(RuntimeError):worker.permanent_report(report)
        report=self.report();report['command_observation_storage']='old'
        with self.assertRaises(RuntimeError):worker.permanent_report(report)
        report=self.report();report['seconds']=float('nan')
        with self.assertRaises(ValueError):worker.permanent_report_bytes(report)
        value=worker.permanent_report(self.report());value['commands'][0]['process_observation']={}
        with self.assertRaises(RuntimeError):worker.validate_permanent_report(value)


if __name__=='__main__':unittest.main()
