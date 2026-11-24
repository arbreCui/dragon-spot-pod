"""Pure terminal-entry scope and monitor regressions; no native processes/files."""
import copy
import hashlib
import inspect
import time
import unittest
from unittest.mock import patch

import prefix_forward_terminal_supervisor as supervisor
import prefix_forward_terminal_worker as worker


def preparation():
    sources = {f'/source/{i}': {'path': f'/source/{i}'} for i in range(supervisor.SOURCE_COUNT)}
    return dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_PREPARATION_V1',
        status='PASS_PREPARATION_ONLY', operation='build',
        paths=dict(supervisor.PATHS), limits=dict(supervisor.LIMITS),
        resource_caps=dict(supervisor.CAPS), source_pins=sources,
        source_closure_sha256=hashlib.sha256(supervisor.raw_json(sources)).hexdigest(),
        transport_authorized=False, initialization_authorized=False, execution_admitted=False)


def request():
    result = dict.fromkeys(worker.REQUEST_FIELDS)
    result.update(schema=worker.REQUEST_SCHEMA, stage='prepare', owner_start=time.monotonic(),
        paths=dict(worker.PATHS), preparation_pin={'path': str(worker.C/'PREPARATION_BUILD.json.gz')})
    return result


def owner():
    p = dict(tool_pins={}, tool_aliases={'python': '/fixture/python', 'fc': '/fixture/fc'}, operation='build')
    value = supervisor.Supervisor(p, {}, started=time.monotonic())
    value.verify_tool = lambda role: {}
    return value


class TerminalEntryTests(unittest.TestCase):
    def test_new_scope_does_not_mutate_frozen_entries(self):
        self.assertEqual(supervisor.PATHS, worker.PATHS)
        self.assertNotEqual(supervisor.PATHS, supervisor.shared.PATHS)
        self.assertNotEqual(worker.PATHS, worker.shared.PATHS)
        self.assertIn('active-build-20261031', str(supervisor.shared.C))
        self.assertIn('active-build-20261031', str(worker.shared.C))
        self.assertEqual(str(supervisor.WORKER), str(worker.HERE/'prefix_forward_terminal_worker.py'))
        self.assertEqual(supervisor.RESOURCES.name, 'a1b2a3_terminal_build_preparation.py')
        self.assertEqual(set(supervisor.PATHS), {'export', 'build', 'candidate', 'control'})

    def test_exact_scope_is_pure_and_cannot_grant_transport(self):
        p = preparation()
        self.assertIs(supervisor.validate_scope(p), p)
        for key in ('transport_authorized', 'initialization_authorized', 'execution_admitted'):
            bad = copy.deepcopy(p); bad[key] = True
            with self.subTest(key=key), self.assertRaises(supervisor.Refusal):
                supervisor.validate_scope(bad)

    def test_old_identity_caps_or_partial_closure_rejected(self):
        p = preparation()
        variants = [dict(schema='SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_V1'),
            dict(paths=dict(supervisor.shared.PATHS)), dict(resource_caps=dict(supervisor.shared.CAPS)),
            dict(operation='probe'), dict(status='DRAFT'), dict(source_closure_sha256='0'*64)]
        for changes in variants:
            bad = copy.deepcopy(p); bad.update(changes)
            with self.subTest(changes=changes), self.assertRaises(supervisor.Refusal):
                supervisor.validate_scope(bad)
        for count in (243, 267, 278, 281, 283):
            bad = copy.deepcopy(p)
            bad['source_pins'] = {f'/source/{i}': {'path': f'/source/{i}'} for i in range(count)}
            bad['source_closure_sha256'] = hashlib.sha256(supervisor.raw_json(bad['source_pins'])).hexdigest()
            with self.subTest(count=count), self.assertRaises(supervisor.Refusal):
                supervisor.validate_scope(bad)

    def test_source_path_keys_and_original_limits_are_checked(self):
        p = preparation(); p['source_pins']['/source/0']['path'] = '/wrong'
        p['source_closure_sha256'] = hashlib.sha256(supervisor.raw_json(p['source_pins'])).hexdigest()
        with self.assertRaises(supervisor.Refusal): supervisor.validate_scope(p)
        for key, value in (('host_seconds', 301), ('rss_bytes', 513*2**20), ('threads', 2),
                           ('future_attempts_authorized', 1)):
            p = preparation(); p['limits'][key] = value
            with self.subTest(key=key), self.assertRaises(supervisor.Refusal): supervisor.validate_scope(p)

    def test_original_monitor_and_raw_recovery_are_inherited_unchanged(self):
        for name in ('check', 'sample', '_table', 'group', 'close_active', '_close_active',
                     'recover_wrapper', 'emergency_cleanup', 'verify_tool'):
            with self.subTest(name=name):
                self.assertIs(getattr(supervisor.Supervisor, name), getattr(supervisor.shared.Supervisor, name))
        for name in ('checkpoint', 'publish', 'run'):
            self.assertIs(getattr(supervisor.Supervisor, name).__globals__, supervisor.__dict__)

    def test_import_clock_is_not_restarted_at_build_setup(self):
        p = dict(tool_pins={}, tool_aliases={})
        default = supervisor.Supervisor(p, {})
        explicit = supervisor.Supervisor(p, {}, started=123.25)
        self.assertEqual((default.started, default.deadline), (supervisor.STARTED, supervisor.STARTED+300))
        self.assertEqual((explicit.started, explicit.deadline), (123.25, 423.25))

    def test_old_worker_requests_rejected_before_read_or_write(self):
        for key, value in (('schema', worker.shared.REQUEST_SCHEMA), ('stage', 'probe'),
                           ('paths', worker.shared.PATHS), ('owner_start', float('nan'))):
            r = request(); r[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                worker.run_worker(r, {})
        r = request(); r['unknown'] = 0
        with self.assertRaises(RuntimeError): worker.run_worker(r, {})

    def test_new_schema_and_compilation_only_qualification(self):
        for name in ('REQUEST_SCHEMA', 'BUNDLE_SCHEMA', 'STATE_SCHEMA', 'LAUNCH_SCHEMA', 'CANDIDATE_SCHEMA'):
            self.assertNotEqual(getattr(worker, name), getattr(worker.shared, name))
        self.assertTrue(worker.QUALIFICATION['compilation_executed'])
        self.assertTrue(worker.QUALIFICATION['real_inner_gate_witness_compiled'])
        self.assertFalse(worker.QUALIFICATION['real_inner_gate_witness_executed'])
        self.assertFalse(worker.QUALIFICATION['numeric_equivalence_claimed'])
        self.assertEqual(worker.recipe.ON, 'first-forward-prefix-active-terminal80')

    def test_phase_job_and_gc_contracts_stay_complete(self):
        self.assertEqual(supervisor.STAGE_SEQUENCE, ('prepare', 'metadata', 'libraries', *('next',)*14, 'final'))
        self.assertEqual(len(worker.RUNTIME_NAMES), 7)
        self.assertEqual(worker.GC_POLICY, worker.shared.GC_POLICY)
        self.assertIs(worker.lineage, worker.shared.lineage)
        self.assertIs(worker.verify_loaded_sources, worker.shared.verify_loaded_sources)
        self.assertEqual(worker.STATE_FIELDS, worker.shared.STATE_FIELDS)

    def test_old_cwd_and_tmpdir_rejected_without_launch(self):
        o = owner(); env = {k: '1' for k in supervisor.THREADS}
        env['TMPDIR'] = str(supervisor.C/'tmp')
        job = dict(argv=['/fixture/python'], cwd=str(supervisor.shared.C), label='test')
        with self.assertRaises(supervisor.Refusal): o.run(job, env, worker=True)
        job['cwd'] = str(supervisor.C); env['TMPDIR'] = str(supervisor.shared.C/'tmp')
        with self.assertRaises(supervisor.Refusal): o.run(job, env, worker=True)
        self.assertEqual(o.commands, []); self.assertEqual(o.workers, [])
        self.assertIsNone(o.pending_process)

    def test_nonallowlisted_command_rejected_without_tool_inspection(self):
        o = owner()
        o.verify_tool = lambda role: self.fail('tool inspection reached')
        with self.assertRaises(supervisor.Refusal):
            o.run(dict(argv=['/fixture/transport'], cwd=str(supervisor.C), label='test'), {})
        self.assertIsNone(o.pending_process)

    def test_open_unlinked_build_bytes_and_final_receipt_reserve_still_count(self):
        o = owner(); o.check = lambda: None
        o.last_scan = time.monotonic(); o.usage = {k: {'bytes': 0, 'source_bytes': 0} for k in supervisor.PATHS}
        o.unlinked = supervisor.SOURCE_ENVELOPES['build']
        with self.assertRaises(supervisor.Refusal): o.checkpoint()
        o.unlinked = 0
        o.usage['control']['bytes'] = supervisor.ENVELOPES['control']-supervisor.FINAL_RECEIPT_RESERVE
        with self.assertRaises(supervisor.Refusal): o.checkpoint()

    def test_old_candidate_cannot_be_misnamed_terminal_identity(self):
        self.assertNotEqual(worker.CANDIDATE_SCHEMA, worker.shared.CANDIDATE_SCHEMA)
        code = inspect.getsource(worker.validate_candidate)
        self.assertIn('CANDIDATE_SCHEMA', code)
        self.assertIn('source.protocol', code)
        self.assertIn('QUALIFICATION', code)


    def test_terminal_mode_caps_and_closed_authority_are_exact(self):
        self.assertEqual(supervisor.SOURCE_COUNT, 282)
        self.assertEqual(supervisor.CAPS, dict(fresh_bytes=67*2**27, source_bytes=518*2**20))
        self.assertEqual(worker.recipe.ON, 'first-forward-prefix-active-terminal80')
        self.assertEqual(worker.QUALIFICATION, dict(worker.recipe.QUALIFICATION,
            compilation_executed=True, real_inner_gate_witness_compiled=True,
            terminal_snapshot_compiled=True))
        for name in ('terminal_snapshot_executed', 'real_inner_gate_witness_executed',
                     'native_equivalence_claimed', 'numeric_equivalence_claimed'):
            self.assertIs(worker.QUALIFICATION[name], False)
        self.assertEqual(supervisor.LIMITS['host_seconds'], 300)
        self.assertEqual(supervisor.LIMITS['rss_bytes'], 512*2**20)
        self.assertEqual(supervisor.LIMITS['threads'], 1)
        self.assertEqual(supervisor.LIMITS['future_attempts_authorized'], 0)

    def test_previous_gate_receipt_and_partial_implementation_caps_are_rejected(self):
        for changes in (dict(schema='SPOT_PREFIX_FORWARD_GATE_PREPARATION_V1'),
                        dict(resource_caps=dict(fresh_bytes=15*2**29, source_bytes=424*2**20))):
            value = preparation(); value.update(changes)
            with self.subTest(changes=changes), self.assertRaises(supervisor.Refusal):
                supervisor.validate_scope(value)

    def test_old_launch_path_fails_before_historical_evidence_read(self):
        r = request(); r['build_claim_pin'] = {'path': str(worker.shared.C/'BUILD_LAUNCH.json.gz')}
        with patch.object(worker.old, 'read_pin', side_effect=AssertionError('unexpected evidence read')):
            with self.assertRaises(RuntimeError): worker.validate_launch(r, {})

    def test_launch_preserves_original_owner_clock_and_terminal_source_identity(self):
        r = request(); p = preparation(); p['environment'] = {'threads': {'OMP_NUM_THREADS': '1'}}
        r['build_claim_pin'] = {'path': str(worker.C/'BUILD_LAUNCH.json.gz')}
        value = dict(schema=worker.LAUNCH_SCHEMA, operation='build',
            owner_started=r['owner_start'], owner_pid=worker.os.getppid(),
            preparation_pin=r['preparation_pin'], limits=p['limits'], paths=dict(worker.PATHS),
            transport_started=False, environment=p['environment'],
            source_closure_sha256=p['source_closure_sha256'])
        with patch.object(worker.old, 'read_pin', return_value=value):
            self.assertIs(worker.validate_launch(r, p), value)
        variants = (dict(schema='SPOT_PREFIX_FORWARD_GATE_BUILD_LAUNCH_V1'),
            dict(owner_started=r['owner_start']+1), dict(owner_pid=worker.os.getppid()+1),
            dict(paths=dict(worker.shared.PATHS)), dict(transport_started=True),
            dict(environment={}), dict(source_closure_sha256='0'*64),
            dict(limits=dict(p['limits'], rss_bytes=513*2**20)))
        for changes in variants:
            bad = copy.deepcopy(value); bad.update(changes)
            with self.subTest(changes=changes), patch.object(worker.old, 'read_pin', return_value=bad):
                with self.assertRaises(RuntimeError): worker.validate_launch(r, p)

    def test_worker_rejects_old_preparation_before_write_gate_or_childless_validator(self):
        r = request()
        for schema in ('SPOT_PREFIX_FORWARD_GATE_PREPARATION_V1',
                       'SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_V1'):
            p = preparation(); p['schema'] = schema
            with self.subTest(schema=schema), patch.object(worker.old, 'read_pin', return_value=p), \
                 patch.object(worker.old, 'WriteGate', side_effect=AssertionError('unexpected write gate')):
                with self.assertRaises(RuntimeError): worker.run_worker(r, {})

    def test_build_entry_keeps_all_stages_and_no_transport_cli(self):
        self.assertEqual(len(supervisor.STAGE_SEQUENCE), 18)
        self.assertEqual(supervisor.STAGE_SEQUENCE.count('next'), 14)
        self.assertEqual(supervisor.ENVELOPES,
            dict(export=32*2**20, build=512*2**20, candidate=96*2**20, control=5*2**20))
        self.assertEqual(supervisor.SOURCE_ENVELOPES,
            dict(export=32*2**20, build=32*2**20, candidate=2*2**20, control=5*2**20))
        with patch.object(supervisor, 'run_build', side_effect=AssertionError('unexpected build')):
            for operation in ('probe', 'run', 'transport'):
                with self.subTest(operation=operation), patch('sys.stderr'):
                    with self.assertRaises(SystemExit): supervisor.main([operation])


if __name__ == '__main__': unittest.main()
