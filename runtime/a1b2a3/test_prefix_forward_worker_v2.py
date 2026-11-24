"""Synthetic file/receipt tests only; never compile, initialize or run a solver."""
import copy
import gzip
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import prefix_forward_worker_v2 as worker


class Gate:
    def __init__(self): self.writes = []; self.checks = 0
    def before_write(self, path, size, category): self.writes.append((Path(path), size, category))
    def checkpoint(self): self.checks += 1


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.control = self.root/'control'; self.control.mkdir()
        self.paths = {key: str(self.root/key) for key in ('export', 'build', 'candidate')}
        self.paths['control'] = str(self.control)
        self.enterContext(patch.object(worker, 'PATHS', self.paths))
        self.enterContext(patch.object(worker, 'C', self.control))
        self.gate = Gate()
        self.started = time.monotonic()
        self.tools = {key: '/fixture/'+key for key in worker.recipe.TOOLS}
        self.receipt = dict(operation='build', paths=self.paths, limits={'host_seconds': 300},
            environment={'uname': ['new-fixture-host']}, source_closure_sha256='closure',
            tool_aliases=self.tools, tool_pins={}, source_pins={}, source_manifest_sha256='manifest')
        self.prep = self.doc('PREPARATION_BUILD.json.gz', self.receipt)
        self.claim = dict(schema=worker.LAUNCH_SCHEMA, operation='build', owner_started=self.started,
            owner_pid=os.getppid(), preparation_pin=self.prep, limits=self.receipt['limits'],
            paths=self.paths, transport_started=False, environment=self.receipt['environment'],
            source_closure_sha256=self.receipt['source_closure_sha256'])
        self.claim_pin = self.doc('BUILD_LAUNCH.json.gz', self.claim)
        self.gc = {'path': '/historical/gc', 'size_bytes': 0, 'sha256': 'gc'}
        self.cp = {'path': '/historical/copy', 'size_bytes': 0, 'sha256': 'copy'}
        self.installed = {'path': '/historical/installed', 'size_bytes': 0, 'sha256': 'installed'}
        self.serial = 0

    def doc(self, name, value):
        target = self.control/name
        raw = worker.old.encode(value)
        target.write_bytes(gzip.compress(raw, mtime=0) if target.suffix == '.gz' else raw)
        return worker.pin(target)

    def request(self, stage='prepare', state=None, rows=None):
        self.serial += 1; stem = str(self.serial)
        value = dict(schema=worker.REQUEST_SCHEMA, stage=stage, owner_start=self.started,
            paths=self.paths, tools=dict(aliases=self.tools, pins={}), preparation_pin=self.prep,
            build_claim_pin=self.claim_pin, gc_qualification_pin=self.gc, copy_qualification_pin=self.cp,
            completed_commands_pin=self.doc('COMMANDS'+stem+'.json.gz', rows or []),
            state_pin=None if state is None else self.doc('PRIOR'+stem+'.json.gz', state),
            bundle_path=str(self.control/('BUNDLE'+stem+'.json.gz')),
            state_path=str(self.control/('STATE'+stem+'.json.gz')))
        return value, self.doc('REQUEST'+stem+'.json.gz', value)

    def state(self, stage='metadata'):
        lineage = dict(gc_qualification_pin=self.gc, copy_qualification_pin=self.cp,
            installed_libraries_pin=self.installed, gc_policy=worker.GC_POLICY)
        return dict(schema=worker.STATE_SCHEMA, owner_start=self.started, owner_pid=self.claim['owner_pid'],
            paths=self.paths, preparation_pin=self.prep, source_manifest_sha256='manifest', build_claim_pin=self.claim_pin,
            env=dict({k: '1' for k in worker.old.frozen.legacy().base().THREADS}, TMPDIR=self.paths['build']+'/tmp'),
            report=dict(lineage), order=[], issued_jobs=[], next_stage=stage, runtime_index=0,
            runtime_phase='dependencies', stage_history=[], **lineage)

    def execute(self, request, request_pin):
        with patch.object(worker.old, 'WriteGate', return_value=self.gate), \
             patch.object(worker, 'lineage', return_value=(self.installed, {'libraries': {}})), \
             patch.object(worker, 'verify_loaded_sources'), \
             patch.object(worker.old, 'validate_completed', return_value={}):
            return worker.run_worker(request, request_pin, validate_receipt=lambda r, c: c())


class WorkerProtocolTests(Fixture):
    def test_prepare_emits_exact_current_bundle_and_keeps_historical_pins(self):
        request, rp = self.request(); state = self.state()
        jobs = worker.historical.metadata_jobs(self.tools, Path(self.paths['build']))
        with patch.object(worker, 'prepare_state', return_value=(state, jobs)) as prepare:
            terminal = self.execute(request, rp)
        prepare.assert_called_once()
        bundle = worker.old.read_pin(terminal['bundle_pin'])
        saved = worker.old.read_pin(bundle['state_pin'])
        self.assertEqual(bundle['schema'], worker.BUNDLE_SCHEMA)
        self.assertEqual(bundle['jobs'], jobs)
        self.assertEqual(set(saved), worker.STATE_FIELDS)
        self.assertEqual(saved['issued_jobs'], jobs)
        self.assertEqual(saved['stage_history'][0]['request_pin'], rp)
        for key, expected in (('gc_qualification_pin', self.gc), ('copy_qualification_pin', self.cp),
                              ('installed_libraries_pin', self.installed)):
            self.assertEqual(bundle[key], expected)
        self.assertFalse(terminal['transport_executed'])
        self.assertFalse(terminal['initialization_executed'])

    def test_metadata_converts_gc_once_without_changing_recipe(self):
        state = self.state(); request, rp = self.request('metadata', state)
        raw = worker.old.job('compile-fixture', [self.tools['fc'], '-O2', '-g', '-c', 'fixture.f90'], Path(self.paths['build']))
        with patch.object(worker.old, 'metadata_state', return_value=[raw]):
            result = self.execute(request, rp)
        jobs = worker.old.read_pin(result['bundle_pin'])['jobs']
        self.assertEqual(jobs, [worker.historical.qualified_job(raw)])
        self.assertEqual(jobs[0]['argv'][-2:], list(worker.historical.QUALIFIED_GC))
        self.assertEqual(jobs[0]['original_recipe_argv'], raw['original_recipe_argv'])
        with self.assertRaises(RuntimeError): worker.historical.qualified_job(jobs[0])

    def test_libraries_next_and_final_dispatch_without_native_execution(self):
        for stage, function in (('libraries', 'libraries_state'), ('next', 'next_state'), ('final', 'finalize_state')):
            with self.subTest(stage=stage):
                request, rp = self.request(stage, self.state(stage))
                expected = {'path': '/permanent/candidate', 'size_bytes': 1, 'sha256': 'fixture'}
                with patch.object(worker, function, return_value=expected if stage == 'final' else []) as call:
                    result = self.execute(request, rp)
                call.assert_called_once()
                bundle = worker.old.read_pin(result['bundle_pin'])
                self.assertEqual(bundle.get('candidate_manifest_pin'), expected if stage == 'final' else None)

    def test_invalid_request_rejected_before_worker_staging(self):
        request, rp = self.request()
        variants = [dict(request, unexpected=True), dict(request, schema='old-hold'),
            dict(request, stage='transport'), dict(request, owner_start=True),
            dict(request, owner_start=time.monotonic()-301), dict(request, paths=dict(self.paths, build='/wrong'))]
        for changed in variants:
            with self.subTest(changed=changed), patch.object(worker, 'prepare_state') as prepare, self.assertRaises(RuntimeError):
                self.execute(changed, rp)
            prepare.assert_not_called()

    def test_request_pin_and_exclusive_publication_are_enforced(self):
        request, rp = self.request()
        for changed in (dict(request, bundle_path=request['state_path']),
                        dict(request, bundle_path=str(self.root/'outside.json.gz'))):
            with self.assertRaises(RuntimeError): self.execute(changed, rp)
        Path(request['state_path']).write_bytes(b'existing')
        with self.assertRaises(RuntimeError): self.execute(request, rp)
        Path(request['state_path']).unlink()
        changed = dict(request, gc_qualification_pin=dict(self.gc, sha256='other'))
        with self.assertRaisesRegex(RuntimeError, 'request receipt'): self.execute(changed, rp)

    def test_launch_binds_current_parent_host_source_and_clock(self):
        request, _ = self.request()
        self.assertEqual(worker.validate_launch(request, self.receipt), self.claim)
        for key, value in (('owner_pid', os.getppid()+1), ('owner_started', self.started+1),
            ('schema', 'old'), ('environment', {'uname': ['old-host']}), ('source_closure_sha256', 'wrong'),
            ('transport_started', True), ('limits', {'host_seconds': 301}), ('extra', True)):
            changed = dict(self.claim); changed[key] = value
            with patch.object(worker.old, 'read_pin', return_value=changed), self.assertRaises(RuntimeError):
                worker.validate_launch(request, self.receipt)

    def test_state_phase_owner_source_environment_and_lineage_refused(self):
        request, _ = self.request('metadata', self.state())
        good = self.state()
        worker.validate_state(good, request, self.receipt, self.claim, self.installed)
        for key, value in (('owner_pid', -1), ('next_stage', 'final'), ('schema', 'old'),
            ('source_manifest_sha256', 'other'), ('gc_policy', {}), ('installed_libraries_pin', {}),
            ('preparation_pin', {}), ('env', {}), ('report', {}), ('extra', True)):
            changed = copy.deepcopy(good); changed[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                worker.validate_state(changed, request, self.receipt, self.claim, self.installed)

    def test_current_source_identity_and_loaded_closure_refuse_drift(self):
        path = self.root/'source.py'; path.write_bytes(b'initial')
        expected = worker.historical.installed_pin(path, single_link=True)
        worker.verify_source(expected, lambda: None)
        path.write_bytes(b'changed')
        with self.assertRaises(RuntimeError): worker.verify_source(expected, lambda: None)
        with patch.object(worker, 'ROOT', self.root), patch.object(worker.sys, 'modules',
                {'fixture': SimpleNamespace(__file__=str(path))}):
            with self.assertRaises(RuntimeError): worker.verify_loaded_sources({'source_pins': {}}, lambda: None)
            worker.verify_loaded_sources({'source_pins': {str(path): worker.pin(path)}}, lambda: None)

    def test_child_creation_audit_is_fail_closed(self):
        for name in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty',
                     'os.posix_spawn', 'os.posix_spawnp', 'pty.spawn', 'os.execv'):
            with self.assertRaises(RuntimeError): worker.old.deny_child_processes(name, ())
        worker.old.deny_child_processes('open', ())

    def test_lineage_reads_only_small_installed_manifest_after_preparation(self):
        expected = dict(path=str(worker.historical.C/'INSTALLED_LIBRARIES.json.gz'), size_bytes=0, sha256='installed')
        receipt = dict(installed_libraries_pin=expected,
            gc_qualification_pin={'path': str(worker.historical.OLD_C/'GC_QUALIFICATION.json.gz')},
            copy_qualification_pin={'path': str(worker.historical.C/'COPY_QUALIFICATION.json.gz')})
        request = {k: receipt[k] for k in ('gc_qualification_pin', 'copy_qualification_pin')}
        document = dict(schema=worker.historical.LIBRARY_SCHEMA, status=worker.historical.LIBRARY_STATUS,
            metadata_archive_pin={'path': '/retained/archive'}, libraries={n: {} for n in worker.LIBRARIES})
        with patch.object(worker.old, 'read_pin', return_value=document) as read, \
             patch.object(worker.historical, 'check_library_input') as current, \
             patch.object(worker.historical, 'validate_qualification', side_effect=AssertionError('heavy old proof')), \
             patch.object(worker.historical, 'read_installed_manifest', side_effect=AssertionError('archive decode')):
            self.assertEqual(worker.lineage(request, receipt, lambda: None), (expected, document))
        read.assert_called_once_with(expected)
        self.assertEqual(current.call_count, 3)
        with self.assertRaises(RuntimeError): worker.lineage(dict(request, gc_qualification_pin={}), receipt, lambda: None)


class InstalledCopyTests(Fixture):
    def installed_row(self):
        name = worker.LIBRARIES[0]
        path = self.root/name; path.write_bytes(b'\xcf\xfa\xed\xfe'+b'fixture'*50000)
        os.link(path, self.root/'package-manager-hardlink')
        target = Path(self.paths['build'])/'runtime/lib'/name
        target.parent.mkdir(parents=True)
        row = dict(locate_output=str(path), source_pin=worker.historical.installed_pin(path),
                   locate_log_pin={'path': '/historical/locate', 'size_bytes': 1, 'sha256': 'log'})
        return name, path, target, row

    def test_hardlinked_input_becomes_independent_single_link_executable(self):
        name, path, target, row = self.installed_row()
        result = worker.copy_installed_library(self.gate, name, row, target, self.gate.checkpoint)
        self.assertTrue(result['bytes_equal'])
        self.assertEqual(path.read_bytes(), target.read_bytes())
        self.assertEqual(path.stat().st_nlink, 2); self.assertEqual(target.stat().st_nlink, 1)
        self.assertNotEqual(path.stat().st_ino, target.stat().st_ino)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755)
        self.assertEqual(self.gate.writes[0][1], len(path.read_bytes()))

    def test_existing_wrong_role_wrong_target_and_stale_input_refused(self):
        name, path, target, row = self.installed_row()
        with self.assertRaises(RuntimeError): worker.copy_installed_library(self.gate, 'wrong', row, target, lambda: None)
        with self.assertRaises(RuntimeError): worker.copy_installed_library(self.gate, name, row, target.parent/'other', lambda: None)
        target.write_bytes(b'existing')
        with self.assertRaises(RuntimeError): worker.copy_installed_library(self.gate, name, row, target, lambda: None)
        target.unlink(); path.write_bytes(b'changed')
        with self.assertRaises(RuntimeError): worker.copy_installed_library(self.gate, name, row, target, lambda: None)

    def test_input_mutation_during_stream_is_detected(self):
        name, path, target, row = self.installed_row(); changed = False
        def check():
            nonlocal changed
            if target.exists() and not changed:
                changed = True
                with path.open('ab') as stream: stream.write(b'change')
        with self.assertRaises(RuntimeError): worker.copy_installed_library(self.gate, name, row, target, check)


class RuntimeAndPersistenceTests(Fixture):
    def test_runtime_cursor_uses_actual_dependency_header_and_finishes_after_seven(self):
        state = self.state('next'); target = Path(self.paths['build'])/'runtime'/worker.RUNTIME_ORDER[0]
        target.parent.mkdir(parents=True); target.write_bytes(b'fixture')
        record = {'dependencies-'+target.name: {}}
        for header in (str(target)+':\n', str(target)+' (architecture arm64):\n'):
            state['runtime_phase'] = 'dependencies'
            with patch.object(worker.old, 'tool_output', return_value=header):
                jobs = worker.next_state(state, self.receipt, record)
            self.assertEqual(len(jobs), 2)
        self.assertEqual(len(jobs), 2); self.assertEqual(state['runtime_phase'], 'verified')
        state['report']['runtime_files'] = {}
        jobs = worker.next_state(state, self.receipt, {'verify-'+target.name: {}})
        self.assertEqual(state['runtime_index'], 1); self.assertEqual(len(jobs), 1)
        state['runtime_index'] = 6; state['runtime_phase'] = 'verified'
        final = Path(self.paths['build'])/'runtime'/worker.RUNTIME_ORDER[6]; final.write_bytes(b'last')
        self.assertEqual(worker.next_state(state, self.receipt, {'verify-'+final.name: {}}), [])
        self.assertEqual(state['next_stage'], 'final')
        for index in (-1, 7, True):
            state['runtime_index'] = index
            with self.assertRaises(RuntimeError): worker.next_state(state, self.receipt, {})

    def test_dynamic_recipe_accepts_110_and_117_but_not_forged_dependencies(self):
        overlay = ['overlay/'+str(i)+'.f90' for i in range(67)]
        fixed = [dict(label='metadata'+str(i)) for i in range(9)]
        compiled = [dict(label='compile'+str(i)) for i in range(80)]
        completed = {'dependencies-'+Path(n).name: {'name': n} for n in worker.RUNTIME_ORDER}
        with patch.object(worker.recipe, 'topology', return_value={'overlay_order': overlay}), \
             patch.object(worker.historical, 'metadata_jobs', side_effect=lambda *args: copy.deepcopy(fixed)), \
             patch.object(worker.historical, 'compilation_jobs', return_value=compiled):
            for suffix, count in (('', 110), (' /installed/libgfortran.5.dylib (x)\n', 117)):
                with patch.object(worker.old, 'tool_output', side_effect=lambda row: str(Path(self.paths['build'])/'runtime'/row['name'])+':\n'+suffix):
                    self.assertEqual(len(worker.expected_jobs({}, {}, self.tools, completed)), count)
            with patch.object(worker.old, 'tool_output', return_value='wrong:\n'), self.assertRaises(RuntimeError):
                worker.expected_jobs({}, {}, self.tools, completed)

    def test_permanent_candidate_survives_loss_of_temporary_build_tree(self):
        build = Path(self.paths['build']); (build/'runtime/lib').mkdir(parents=True)
        report = dict(status='PASS_SOURCE_BUILD_NO_TRANSPORT', transport_executed=False,
            mode='first-forward-prefix', protocol=worker.source.protocol('first-forward-prefix'),
            source_manifest={'sha256': worker.source.sha_bytes(worker.recipe.canonical({'fixture': True}))},
            builder=worker.pin(worker.old.frozen.BASE_BUILDER), runtime_files={}, commands=[])
        for name in worker.RUNTIME_NAMES:
            path = build/'runtime'/name; path.write_bytes(b'fixture-'+name.encode())
            report['runtime_files'][name] = worker.pin(path)
        log = build/'native.log'; log.write_bytes(b'actual fixture log')
        report['commands'].append(dict(returncode=0, raw_status=0, exit_status_observed=True, timed_out=False,
            error=None, cleanup={'cleanup_complete': True}, log=worker.pin(log)))
        state = {'report': report}; manifest = {'fixture': True}; changed = {'src/derived.f90': b'! derived'}; proof = {'inverse': True}
        worker.stage(state, self.receipt, manifest, changed, proof, self.gate)
        import shutil
        shutil.rmtree(build)
        saved = worker.validate_candidate(Path(self.paths['candidate']), manifest, changed, proof)
        self.assertFalse(saved['temporary_build_tree_required'])
        self.assertFalse(saved['qualification']['execution_admitted'])
        self.assertFalse(saved['qualification']['native_equivalence_verified'])
        self.assertTrue(saved['qualification']['compilation_executed'])
        target = Path(self.paths['candidate'])/'derived_sources/derived.f90'; target.write_bytes(b'tampered')
        with self.assertRaises(RuntimeError): worker.validate_candidate(Path(self.paths['candidate']), manifest, changed, proof)


class VersionedScopeTests(unittest.TestCase):
    def test_scope_imports_and_wire_schemas_are_explicit_v2(self):
        self.assertEqual(worker.recipe.__name__, 'prefix_forward_recipe_v2')
        self.assertEqual(worker.source.__name__, 'prefix_forward_build')
        self.assertEqual(worker.historical.__name__, 'prefix_control_build_v5')
        expected = dict(
            export='/private/tmp/a1b2a3-prefix-forward-export-20261031-02',
            build='/private/tmp/a1b2a3-prefix-forward-build-20261031-02',
            candidate=str(worker.ROOT/'validation/artifacts/a1b2a3-prefix-forward-runtime-20261031-02'),
            control=str(worker.ROOT/'validation/artifacts/a1b2a3-prefix-forward-build-20261031-02'))
        self.assertEqual(worker.PATHS, expected)
        self.assertEqual(str(worker.C), expected['control'])
        for key, stem in (
            ('REQUEST_SCHEMA', 'SPOT_PREFIX_FORWARD_BUILD_WORKER_REQUEST'),
            ('BUNDLE_SCHEMA', 'SPOT_PREFIX_FORWARD_BUILD_JOB_BUNDLE'),
            ('STATE_SCHEMA', 'SPOT_PREFIX_FORWARD_BUILD_WORKER_STATE'),
            ('LAUNCH_SCHEMA', 'SPOT_PREFIX_FORWARD_BUILD_LAUNCH'),
            ('CANDIDATE_SCHEMA', 'SPOT_A1B2A3_PREFIX_FORWARD_COMPILED_CANDIDATE')):
            self.assertEqual(getattr(worker, key), stem+'_V2')

    def test_entire_worker_changes_only_explicit_scope_and_imports(self):
        old = Path(worker.__file__).with_name('prefix_forward_worker.py').read_text()
        replacements = {
            'import prefix_forward_recipe as recipe': 'import prefix_forward_recipe_v2 as recipe',
            'import a1b2a3_prefix_forward_preparation as preparation': 'import a1b2a3_prefix_forward_preparation_v2 as preparation',
            "REQUEST_V1'": "REQUEST_V2'", "BUNDLE_V1'": "BUNDLE_V2'",
            "STATE_V1'": "STATE_V2'", "LAUNCH_V1'": "LAUNCH_V2'",
            "CANDIDATE_V1'": "CANDIDATE_V2'",
            "C = ROOT/'validation/artifacts/a1b2a3-prefix-forward-build-20261031'": "C = ROOT/'validation/artifacts/a1b2a3-prefix-forward-build-20261031-02'",
            'prefix-forward-export-20261031-01': 'prefix-forward-export-20261031-02',
            'prefix-forward-build-20261031-01': 'prefix-forward-build-20261031-02',
            "prefix-forward-runtime-20261031'": "prefix-forward-runtime-20261031-02'",
            "'prefix_forward_exported_recipe'": "'prefix_forward_exported_recipe_v2'"}
        for prior, current in replacements.items():
            self.assertEqual(old.count(prior), 1)
            old = old.replace(prior, current)
        self.assertEqual(Path(worker.__file__).read_text(), old)


class VersionedRejectionTests(Fixture):
    def test_v1_request_launch_state_and_candidate_are_rejected(self):
        request, rp = self.request()
        with self.assertRaisesRegex(RuntimeError, 'exact forward request'):
            self.execute(dict(request, schema='SPOT_PREFIX_FORWARD_BUILD_WORKER_REQUEST_V1'), rp)
        with patch.object(worker.old, 'read_pin', return_value=dict(self.claim,
                schema='SPOT_PREFIX_FORWARD_BUILD_LAUNCH_V1')), self.assertRaises(RuntimeError):
            worker.validate_launch(request, self.receipt)
        request, _ = self.request('metadata', self.state())
        with self.assertRaises(RuntimeError):
            worker.validate_state(dict(self.state(), schema='SPOT_PREFIX_FORWARD_BUILD_WORKER_STATE_V1'),
                request, self.receipt, self.claim, self.installed)
        candidate = Path(self.paths['candidate']); candidate.mkdir()
        (candidate/'candidate_manifest.json').write_bytes(worker.old.encode(dict(
            schema='SPOT_A1B2A3_PREFIX_FORWARD_COMPILED_CANDIDATE_V1', status=worker.CANDIDATE_STATUS)))
        with self.assertRaisesRegex(RuntimeError, 'candidate schema/status'):
            worker.validate_candidate(candidate)


if __name__ == '__main__': unittest.main()
