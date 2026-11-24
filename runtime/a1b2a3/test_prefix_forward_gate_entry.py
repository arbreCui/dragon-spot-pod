"""Pure gate-entry scope and monitor regressions; no native processes/files."""
import copy
import hashlib
import inspect
import time
import unittest

import prefix_forward_gate_supervisor as supervisor
import prefix_forward_gate_worker as worker


def preparation():
    sources = {f'/source/{i}': {'path': f'/source/{i}'} for i in range(243)}
    return dict(schema='SPOT_PREFIX_FORWARD_GATE_PREPARATION_V1',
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


class GateEntryTests(unittest.TestCase):
    def test_new_scope_does_not_mutate_frozen_entries(self):
        self.assertEqual(supervisor.PATHS, worker.PATHS)
        self.assertNotEqual(supervisor.PATHS, supervisor.shared.PATHS)
        self.assertNotEqual(worker.PATHS, worker.shared.PATHS)
        self.assertIn('active-build-20261031', str(supervisor.shared.C))
        self.assertIn('active-build-20261031', str(worker.shared.C))
        self.assertEqual(str(supervisor.WORKER), str(worker.HERE/'prefix_forward_gate_worker.py'))
        self.assertEqual(supervisor.RESOURCES.name, 'a1b2a3_gate_build_preparation.py')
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
        for count in (242, 244):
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
        self.assertEqual(worker.recipe.ON, 'first-forward-prefix-active-gate60')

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

    def test_old_candidate_cannot_be_misnamed_gate_identity(self):
        self.assertNotEqual(worker.CANDIDATE_SCHEMA, worker.shared.CANDIDATE_SCHEMA)
        code = inspect.getsource(worker.validate_candidate)
        self.assertIn('CANDIDATE_SCHEMA', code)
        self.assertIn('source.protocol', code)
        self.assertIn('QUALIFICATION', code)


if __name__ == '__main__': unittest.main()
