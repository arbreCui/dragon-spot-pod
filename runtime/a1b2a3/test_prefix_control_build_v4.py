"""Pure V4 recipe/qualification checks; native commands are never executed."""
from contextlib import redirect_stdout
import copy
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import prefix_control_build_v4 as worker
import test_prefix_control_build_v3 as fixtures


class RecipeTests(unittest.TestCase):
    setUp = fixtures.RecipeTests.setUp
    dependencies = fixtures.RecipeTests.dependencies

    def all_jobs(self):
        jobs = worker.metadata_jobs(self.tools, self.build)
        jobs += worker.compilation_jobs(self.manifest, self.tools, self.build, self.order, sys.executable)
        for index in range(7):
            jobs.append(worker.dependency_job(self.tools, self.build, index))
            jobs += worker.closure_jobs(self.tools, self.build, index, self.dependencies(index))
        return jobs

    def test_complete_117_job_projection_matches_executed_frozen_recipe_with_mock_tools(self):
        """Run the original Python recipe, replacing only tool execution with facts.

        Both recipe code paths really stage their fixture and parse dependencies;
        native binaries are neither compiled nor run. This catches order, flags,
        cwd, timeout, linking and rebinding drift in the new projection.
        """
        base = worker.frozen.load(worker.frozen.BASE_BUILDER, 'v4_recipe_equivalence_fixture')
        input_root = self.root/'input-root'
        input_root.mkdir()
        for row in self.manifest['sources']:
            source = input_root/row['path']
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text('! fixture\n')
            row['sha256'] = base.sha(source)
        dependency_script = input_root/'make_depend.py'
        dependency_script.write_text('def parse_file(name): return []\n'
            'def build_dep_graph(files): return ({}, {})\n'
            'def topo_sort(files, graph): return list(reversed(files))\n')
        self.manifest['sources'].append(dict(path='make_depend.py', destination='script/make_depend.py',
            role='build_script', sha256=base.sha(dependency_script)))
        manifest_path = input_root/'manifest.json'
        manifest_path.write_text(json.dumps(self.manifest))
        for alias in self.tools.values():
            path = Path(alias)
            path.parent.mkdir(exist_ok=True)
            path.write_text('fixture tool; never executed\n')
        libraries = self.root/'libraries'
        libraries.mkdir()
        for name in worker.frozen_worker.LIBRARIES:
            (libraries/name).write_bytes(b'\xcf\xfa\xed\xfe'+b'fixture\n')
        captured = []
        outer = self
        class Commands:
            def __init__(self, output, env):
                self.output, self.env, self.rows = output, env, []
            def run(self, label, argv, cwd=None, timeout=120, data=None, expected=None):
                outer.assertIsNone(data)
                outer.assertIsNone(expected)
                raw = dict(label=label, original_recipe_argv=[str(x) for x in argv],
                    cwd=str(cwd or self.output), timeout_seconds=timeout)
                captured.append(raw)
                self.rows.append(dict(raw, returncode=0, timed_out=False))
                if label.startswith('link-'):
                    (outer.build/'runtime'/label.removeprefix('link-')).write_bytes(b'\xcf\xfa\xed\xfefixture')
                if label.startswith('locate-'):
                    return str(libraries/label.removeprefix('locate-'))+'\n'
                if label.startswith('dependencies-'):
                    index = [Path(name).name for name in worker.frozen_worker.RUNTIME_ORDER].index(label.removeprefix('dependencies-'))
                    return outer.dependencies(index)
                if label.startswith('fc-') and not label.endswith('version'):
                    return outer.tools['fc']+'\n'
                if label == 'sdk-path':
                    return str(outer.root/'sdk')+'\n'
                return 'fixture metadata\n'
        base.ROOT, base.MANIFEST = input_root, manifest_path
        base.Commands = Commands
        base.check_sources = lambda: self.manifest
        base.executable = lambda value, search_path=None: Path(self.tools.get(str(value), str(value)))
        base.shutil = SimpleNamespace(which=lambda *a, **kw: None, copyfile=shutil.copyfile)
        base.platform = SimpleNamespace(system=lambda: 'Darwin', machine=lambda: 'arm64')
        with redirect_stdout(io.StringIO()):
            status = base.build(SimpleNamespace(output=str(self.build), fc=self.tools['fc'],
                cc=self.tools['cc'], cpp=self.tools['cpp'], jobs=1))
        self.assertEqual(status, 0)
        generated = self.all_jobs()
        self.assertEqual(len(captured), 117)
        self.assertEqual(len(generated), 117)
        self.assertEqual(captured, [{key: row[key] for key in
            ('label', 'original_recipe_argv', 'cwd', 'timeout_seconds')} for row in generated])
        for row in generated:
            self.assertEqual(row['argv'], worker.frozen.legacy().bounded_compiler_argv(row['label'], row['original_recipe_argv']))

    def test_all_117_only_gc_differs_from_v3(self):
        old = fixtures.RecipeTests.all_jobs(self)
        new = self.all_jobs()
        self.assertEqual(len(new), 117)
        self.assertEqual(len({row['label'] for row in new}), 117)
        for before, after in zip(old, new):
            self.assertEqual({k:v for k,v in before.items() if k != 'argv'},
                             {k:v for k,v in after.items() if k != 'argv'})
            self.assertEqual(after['argv'], [value.replace('--param=ggc-min-expand=0', '--param=ggc-min-expand=5')
                .replace('--param=ggc-min-heapsize=1024', '--param=ggc-min-heapsize=4096') for value in before['argv']])

    def test_original_optimization_fp_and_debug_preserved(self):
        for row in self.all_jobs():
            if row['label'].startswith('base-'):
                self.assertIn('-j1', row['argv'])
                self.assertIn('opt=-O2 -ffp-contract=off -fno-fast-math -g0', row['argv'])
                self.assertEqual(row['timeout_seconds'], 900)
                for field in ('FFLAGS=', 'FFLAG77='):
                    value = next(x for x in row['argv'] if x.startswith(field))
                    self.assertTrue(value.endswith(' '.join(worker.QUALIFIED_GC)))
            elif row['label'].startswith(('overlay-', 'compile-')):
                for flag in ('-O2', '-ffp-contract=off', '-fno-fast-math', '-g'):
                    self.assertIn(flag, row['argv'])
                self.assertEqual(row['argv'][-2:], list(worker.QUALIFIED_GC))
            else:
                self.assertEqual(row['argv'], row['original_recipe_argv'])

    def test_metadata_and_links_not_parameterized(self):
        for row in self.all_jobs():
            if not row['label'].startswith(('base-', 'overlay-', 'compile-')):
                self.assertFalse(any('ggc-' in arg for arg in row['argv']))
                self.assertEqual(row['argv'], row['original_recipe_argv'])

    def test_reject_missing_duplicate_or_unknown_gc(self):
        old = fixtures.RecipeTests.all_jobs(self)
        for row in [old[9], old[13]]:
            mutations = [row['argv']+['--param=ggc-min-expand=0'], row['argv']+['--param=unknown=1'],
                [x.replace('--param=ggc-min-expand=0', '--param=ggc-min-expand=1') for x in row['argv']],
                [x.replace('--param=ggc-min-expand=0', '') for x in row['argv']]]
            for argv in mutations:
                with self.subTest(label=row['label'], argv=argv), self.assertRaises(Exception):
                    worker.gc5_argv(row['label'], argv, row['original_recipe_argv'])

    def test_reject_second_conversion(self):
        row = self.all_jobs()[13]
        with self.assertRaises(Exception):
            worker.qualified_job(row)

    def test_reject_original_gc_injection(self):
        old = fixtures.RecipeTests.all_jobs(self)[13]
        for original in (old['original_recipe_argv']+['--param=ggc-min-expand=0'],
                         ['arbitrary --param=ggc-min-expand=5']+old['original_recipe_argv']):
            with self.assertRaises(Exception):
                worker.gc5_argv(old['label'], old['argv'], original)

    def test_reject_unknown_job_fields_and_types(self):
        row = fixtures.RecipeTests.all_jobs(self)[13]
        for value in (dict(row, gc_policy=worker.GC_POLICY), dict(row, argv=tuple(row['argv'])),
                      dict(row, argv=[None]), dict(row, label=None)):
            with self.assertRaises(Exception):
                worker.qualified_job(value)

    def test_reject_incomplete_overlay_closure(self):
        for order in (self.order[:-1], self.order+[self.order[0]], self.order[:-1]+['other']):
            with self.assertRaises(Exception):
                worker.compilation_jobs(self.manifest, self.tools, self.build, order, sys.executable)

    def test_closure_rejects_unknown_dependency(self):
        with self.assertRaises(Exception):
            worker.closure_jobs(self.tools, self.build, 0, 'header\n\t/tmp/unknown.dylib (1)\n')


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.control = Path(self.temp.name).resolve()
        self.addCleanup(patch.stopall)
        patch.object(worker, 'C', self.control).start()
        self.path = self.control/'GC_QUALIFICATION.json.gz'
        self.report = dict(schema=worker.QUALIFICATION_SCHEMA, status=worker.QUALIFICATION_STATUS,
            scope=str(self.control), gc_policy=dict(worker.GC_POLICY), baseline_gc_policy=dict(worker.BASELINE_POLICY))
        self.check, self.validator = Mock(), Mock()
        self.save()

    def save(self):
        self.path.write_bytes(gzip.compress(worker.frozen_worker.encode(self.report)))
        self.receipt = dict(gc_qualification_pin=worker.pin(self.path))
        self.request = copy.deepcopy(self.receipt)

    def validate(self):
        return worker.validate_qualification(self.request, self.receipt, self.check, self.validator)

    def test_success_calls_independent_raw_evidence_validator(self):
        self.assertEqual(self.validate(), self.report)
        self.validator.assert_called_once_with(self.report, self.check)
        self.assertEqual(self.check.call_count, 2)

    def test_fixed_policy_rejects_arbitrary_or_bool(self):
        for policy in ({}, dict(worker.GC_POLICY, extra=1), dict(ggc_min_expand=0, ggc_min_heapsize=1024),
                       dict(ggc_min_expand=True, ggc_min_heapsize=4096), dict(ggc_min_expand=5., ggc_min_heapsize=4096)):
            with self.subTest(policy=policy), self.assertRaises(Exception):
                worker.require_policy(policy)

    def test_missing_or_foreign_qualification_pin(self):
        for value in (None, {}, dict(self.receipt['gc_qualification_pin'], path='/tmp/foreign')):
            self.receipt['gc_qualification_pin'] = value
            self.request = copy.deepcopy(self.receipt)
            with self.assertRaises(Exception):
                self.validate()
        self.validator.assert_not_called()

    def test_request_cannot_substitute_qualification(self):
        self.request['gc_qualification_pin'] = dict(self.request['gc_qualification_pin'], sha256='0'*64)
        with self.assertRaises(Exception):
            self.validate()
        self.validator.assert_not_called()

    def test_changed_persisted_qualification_refused(self):
        self.path.write_bytes(b'changed')
        with self.assertRaises(Exception):
            self.validate()
        self.validator.assert_not_called()

    def test_schema_status_scope_and_policies_are_fixed(self):
        original = copy.deepcopy(self.report)
        for key, value in (('schema', 'old'), ('status', 'PASS_GC_QUALIFICATION_NO_TRANSPORT'),
            ('scope', '/foreign'), ('gc_policy', worker.BASELINE_POLICY), ('baseline_gc_policy', worker.GC_POLICY)):
            self.report = dict(original, **{key:value})
            self.save()
            with self.subTest(key=key), self.assertRaises(Exception):
                self.validate()
        self.validator.assert_not_called()

    def test_actual_raw_evidence_refusal_is_not_swallowed(self):
        self.validator.side_effect = RuntimeError('actual raw probe status refused')
        with self.assertRaisesRegex(RuntimeError, 'actual raw probe'):
            self.validate()


class WorkerProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.control = Path(self.temp.name).resolve()
        self.started = time.monotonic()-1
        self.paths = dict(worker.PATHS, control=str(self.control))
        self.addCleanup(patch.stopall)
        patch.object(worker, 'C', self.control).start()
        patch.object(worker, 'PATHS', self.paths).start()
        self.receipt = dict(operation='build', paths=self.paths, limits={'wall':300}, tool_aliases={}, tool_pins={},
            gc_qualification_pin={'path':str(self.control/'GC_QUALIFICATION.json.gz')})
        self.preppin = {'path':str(self.control/'PREPARATION_BUILD.json.gz')}
        self.claimpin = {'path':str(self.control/'BUILD_LAUNCH.json.gz')}
        self.request = dict(schema=worker.REQUEST_SCHEMA, stage='prepare', owner_start=self.started, paths=self.paths,
            tools=dict(aliases={}, pins={}), preparation_pin=self.preppin, build_claim_pin=self.claimpin,
            gc_qualification_pin=self.receipt['gc_qualification_pin'], completed_commands_pin={'path':'completed'},
            state_pin=None, bundle_path=str(self.control/'bundle.json.gz'), state_path=str(self.control/'state.json.gz'))
        self.claim = dict(schema='SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1', operation='build', owner_started=self.started,
            owner_pid=os.getppid(), preparation_pin=self.preppin, limits=self.receipt['limits'],
            paths=self.paths, transport_started=False)
        self.state = dict(schema='old', report={}, issued_jobs=[], stage_history=[], owner_start=self.started,
            next_stage='metadata', source_manifest_sha256='digest', env={})
        patch.object(worker.frozen_worker, 'read_pin', side_effect=self.read).start()
        patch.object(worker.frozen_worker, 'validate_launch', return_value=self.claim).start()
        self.gate = Mock()
        patch.object(worker.frozen_worker, 'WriteGate', return_value=self.gate).start()
        self.qual = patch.object(worker, 'validate_qualification').start()
        patch.object(worker, '_verify_loaded_sources').start()
        self.prepare = patch.object(worker.frozen_worker, 'prepare_state', return_value=(self.state, [])).start()
        self.published = []
        patch.object(worker.frozen_worker, '_write_json', side_effect=self.write).start()
        self.validator = Mock()

    def read(self, value):
        return self.receipt if value == self.preppin else []

    def write(self, gate, path, value):
        self.published.append((path, copy.deepcopy(value)))
        return {'path':str(path), 'sha256':'fixture', 'size_bytes':1}

    def invoke(self):
        return worker.run_worker(self.request, {'path':'request'}, validate_receipt=self.validator)

    def test_build_state_report_bundle_share_fixed_qualification(self):
        result = self.invoke()
        self.assertEqual(result['status'], worker.STATUS)
        self.validator.assert_called_once_with(self.receipt, self.gate.checkpoint)
        self.qual.assert_called_once()
        state, bundle = [row[1] for row in self.published]
        self.assertEqual(state['schema'], worker.STATE_SCHEMA)
        self.assertEqual(bundle['schema'], worker.BUNDLE_SCHEMA)
        for record in (state, state['report'], bundle, result):
            self.assertEqual(record['gc_qualification_pin'], self.receipt['gc_qualification_pin'])
            self.assertEqual(record['gc_policy'], worker.GC_POLICY)

    def test_unknown_request_parameter_refused_before_prepare(self):
        self.request['gc_policy'] = dict(worker.GC_POLICY)
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_unqualified_receipt_cannot_issue_jobs(self):
        self.validator.side_effect = RuntimeError('qualification not closed')
        with self.assertRaisesRegex(RuntimeError, 'qualification not closed'): self.invoke()
        self.prepare.assert_not_called()
        self.assertEqual(self.published, [])

    def test_probe_receipt_cannot_run_build(self):
        self.receipt['operation'] = 'probe'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_historical_preparation_path_refused(self):
        self.preppin['path'] = str(self.control/'PREPARATION.json.gz')
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_clock_cannot_reset_or_expire(self):
        for value in (time.monotonic()-301, time.monotonic()+10, True):
            self.request['owner_start'] = value
            with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_claim_cannot_run_build(self):
        self.claim['operation'] = 'probe'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_unknown_claim_fields_cannot_run_build(self):
        self.claim['arbitrary'] = 'option'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_foreign_paths_and_output_refused(self):
        self.request['bundle_path'] = '/tmp/not-authorized-bundle'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()


class ProbeProtocolTests(unittest.TestCase):
    write = WorkerProtocolTests.write

    def setUp(self):
        WorkerProtocolTests.setUp(self)
        self.receipt['operation'] = 'probe'
        self.receipt.pop('gc_qualification_pin')
        self.preppin['path'] = str(self.control/'PREPARATION_PROBE.json.gz')
        self.claimpin['path'] = str(self.control/'PROBE_LAUNCH.json.gz')
        self.claim = dict(schema='SPOT_PREFIX_GC_PROBE_LAUNCH_V1', operation='probe', owner_started=self.started,
            owner_pid=os.getppid(), preparation_pin=self.preppin, limits=self.receipt['limits'],
            paths=self.paths, transport_started=False)
        self.request = dict(schema=worker.PROBE_REQUEST_SCHEMA, owner_start=self.started, paths=self.paths,
            preparation_pin=self.preppin, probe_claim_pin=self.claimpin,
            bundle_path=str(self.control/'PROBE_SETUP_BUNDLE.json.gz'))
        self.state['report'].update(source_manifest={'path':'fixture-manifest'}, source_summary={'count':1486})
        self.prepare.return_value = (self.state, [{} for i in range(9)])

    def read(self, value):
        if value == self.preppin: return self.receipt
        if value == self.claimpin: return self.claim
        raise AssertionError('probe read unexpected evidence')

    def invoke(self):
        return worker.run_probe_setup(self.request, {'path':'request'}, validate_receipt=self.validator)

    def test_probe_only_stages_complete_tree_and_discards_jobs(self):
        result = self.invoke()
        self.assertEqual(result['status'], 'PASS_PROBE_SETUP')
        self.assertEqual(result['native_commands_executed'], 0)
        self.assertEqual(len(self.published), 1)
        path, bundle = self.published[0]
        self.assertEqual(path, self.control/'PROBE_SETUP_BUNDLE.json.gz')
        self.assertEqual(bundle['schema'], worker.PROBE_BUNDLE_SCHEMA)
        self.assertEqual(bundle['source_manifest_pin'], self.state['report']['source_manifest'])
        self.assertNotIn('jobs', bundle)
        self.qual.assert_not_called()
        self.validator.assert_called_once_with(self.receipt, self.gate.checkpoint)
        shim = self.prepare.call_args.args[0]
        self.assertEqual(shim['build_claim_pin'], self.claimpin)

    def test_probe_cannot_accept_qualification_or_parameter(self):
        self.request['gc_policy'] = dict(worker.GC_POLICY)
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_cannot_use_formal_preparation(self):
        self.receipt['operation'] = 'build'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_cannot_claim_existing_qualification(self):
        self.receipt['gc_qualification_pin'] = {'path':'foreign'}
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_full_preparation_refusal_halts_before_export(self):
        self.validator.side_effect = RuntimeError('source changed')
        with self.assertRaisesRegex(RuntimeError, 'source changed'): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_claim_wrong_owner_clock_scope_or_limits_refused(self):
        original = copy.deepcopy(self.claim)
        for key, value in (('owner_pid', os.getpid()), ('owner_started', self.started-1), ('operation', 'build'),
             ('schema', 'old'), ('limits', {}), ('paths', {}), ('preparation_pin', {}), ('transport_started', True)):
            self.claim = dict(original, **{key:value})
            with self.subTest(key=key), self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_exact_claim_fields_required(self):
        self.claim['arbitrary'] = 'option'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_foreign_bundle_refused(self):
        self.request['bundle_path'] = str(self.control/'other.json.gz')
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_setup_cannot_record_native_execution(self):
        self.state['issued_jobs'] = [{}]
        with self.assertRaises(Exception): self.invoke()
        self.assertEqual(self.published, [])

    def test_probe_original_owner_clock_required(self):
        self.request['owner_start'] = time.monotonic()-301
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()


class SourceClosureTests(unittest.TestCase):
    def test_exact_103_source_count(self):
        for count in (0, 95, 102, 104):
            with self.subTest(count=count), self.assertRaises(Exception):
                worker._verify_loaded_sources({'source_pins': {str(i):{} for i in range(count)}}, lambda:None)

    def test_changed_or_unapproved_loaded_module_refused(self):
        value = SimpleNamespace(__file__=str(Path(worker.__file__).resolve()))
        pins = {str(i):dict(worker.pin(worker.__file__)) for i in range(103)}
        with patch.object(worker.sys, 'modules', {'worker':value}):
            worker._verify_loaded_sources({'source_pins':pins}, lambda:None)
            for row in pins.values(): row['sha256'] = '0'*64
            with self.assertRaises(Exception): worker._verify_loaded_sources({'source_pins':pins}, lambda:None)
            for row in pins.values(): row['path'] = '/foreign'
            with self.assertRaises(Exception): worker._verify_loaded_sources({'source_pins':pins}, lambda:None)

    def test_childless_audit_rejects_all_native_launch_paths(self):
        for event in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty', 'os.posix_spawn',
                      'os.posix_spawnp', 'os.exec', 'os.execve', 'pty.spawn'):
            with self.subTest(event=event), self.assertRaises(RuntimeError):
                worker.frozen_worker.deny_child_processes(event, ())


if __name__ == '__main__':
    unittest.main()

