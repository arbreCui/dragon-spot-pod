#!/usr/bin/env python3
"""Small synthetic Host/FD regressions; these tests never execute native code."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_rebuilt_fd as fd
import a1b2a3_rebuilt_host as host
import a1b2a3_rebuilt_review as review
import a1b2a3_local_resources as resources


def pin(path):
    return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                size_bytes=path.stat().st_size, identity=fd.identity(path.stat()))


class NoNativeTest(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for name in ('Popen', 'run', 'call', 'check_call', 'check_output'):
            self.stack.enter_context(patch.object(subprocess, name,
                side_effect=AssertionError('unit test attempted to start a process')))
        for name in ('system', 'execv', 'execve', 'execvp', 'execvpe', 'execl',
                     'execle', 'execlp', 'execlpe', 'posix_spawn', 'posix_spawnp',
                     'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'fork'):
            if hasattr(os, name):
                self.stack.enter_context(patch.object(os, name,
                    side_effect=AssertionError('unit test attempted native execution')))
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-local-host-test-'))
        self.root = Path(temporary).resolve()

    def put(self, name, content=b'synthetic fixture only\n', executable=False):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        if executable:
            path.chmod(0o700)
        return path

    def write_json(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, sort_keys=True))
        return pin(path)


class FDLauncherFixture(NoNativeTest):
    def setUp(self):
        super().setUp()
        self.bundle = self.root / 'host'
        self.context = self.bundle / 'smoke/context'
        self.context.mkdir(parents=True)
        self.engineering = self.root / 'future/context'
        self.engineering.mkdir(parents=True)
        self.plan_path = self.bundle / 'PLAN.json'
        self.binding_path = self.root / 'bindings/local_bindings.json'
        self.launcher = self.put('source/fd.py')
        python = self.put('tools/python', executable=True)
        runtime = pin(self.put('runtime/Dragon', executable=True))
        self.bindings = dict(
            schema='A1_B2_A3_REBUILT_BINDINGS_PREFLIGHT_ONLY_V1',
            environment=dict(python=pin(python)),
            runtime=dict(executable_roles=dict(Dragon=runtime), files=dict(Dragon=runtime),
                         seal=pin(self.put('runtime/seal.json', b'{}'))),
            inputs=dict(readonly_fd_inputs=[dict(fd=number, role=role,
                pin=pin(self.put('inputs/' + role, role.encode()))) for number, role in fd.FD_ROLES]),
            prepared_inputs={label+'.x2m': dict(prepared=pin(self.put('decks/'+label+'.x2m')))
                             for label in ('train', 'rank', 'initial', 'axial')})
        probe_deck = pin(self.put('host/decks/readonly_probe.x2m', b'END ;\n'))
        self.plan = dict(schema='A1B2A3_REBUILT_HOST_PLAN_V1', source_pins={
            role: pin(self.launcher if role == 'fd' else self.put('source/'+role+'.py'))
            for role in fd.SOURCE_ROLES}, fd_stages={})
        for label in ('readonly_probe', 'train', 'rank', 'initial', 'axial'):
            probe = label == 'readonly_probe'
            cwd = self.context if probe else self.engineering
            self.plan['fd_stages'][label] = dict(purpose='readonly_probe' if probe else 'engineering',
                cwd=str(cwd), deck_pin=probe_deck if probe else self.bindings['prepared_inputs'][label+'.x2m']['prepared'],
                runtime_pin=deepcopy(runtime), readonly_fd_inputs=deepcopy(self.bindings['inputs']['readonly_fd_inputs']),
                exact_environment=dict(fd.ENVIRONMENT), receipt_path=str(cwd/(label+'.FD_before_exec.json')),
                cpu_seconds=20 if probe else 600)
        for name, value in (('ROOT', self.root), ('HOST_BUNDLE', self.bundle),
                ('PLAN_PATH', self.plan_path), ('BINDINGS_PATH', self.binding_path),
                ('PROBE_CONTEXT', self.context), ('ENGINEERING_CONTEXT', self.engineering),
                ('__file__', str(self.launcher))):
            self.stack.enter_context(patch.object(fd, name, value))
        self.stack.enter_context(patch.object(fd.sys, 'executable', str(python)))
        self.stack.enter_context(patch.object(fd.sys, 'dont_write_bytecode', True))
        self.stack.enter_context(patch.dict(os.environ, fd.ENVIRONMENT))
        for key in list(os.environ):
            if key.startswith('DYLD_') or key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'PYTHONOPTIMIZE'):
                self.stack.enter_context(patch.dict(os.environ, {key: ''}))

    def seal(self, label='readonly_probe', status=None):
        self.plan['binding_manifest_pin'] = self.write_json(self.binding_path, self.bindings)
        plan_pin = self.write_json(self.plan_path, self.plan)
        if status is None:
            status = ('PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY' if label == 'readonly_probe'
                      else 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION')
        admission = dict(schema=('A1B2A3_REBUILT_HOST_SOURCE_ADMISSION_V1' if label == 'readonly_probe'
            else 'A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1'), status=status, plan_pin=plan_pin,
                         source_pins=self.plan['source_pins'], engineering_run_started=False)
        admission_pin = self.write_json(self.bundle / 'admission.json', admission)
        self.manifest = dict(schema=fd.SCHEMA, stage_label=label, host_plan_pin=plan_pin,
            host_admission_pin=admission_pin, stage=deepcopy(self.plan['fd_stages'][label]))
        self.manifest_pin = self.write_json(self.bundle / 'stage.json', self.manifest)
        return self.manifest_pin


class FDLauncherTests(FDLauncherFixture):
    def test_probe_and_each_engineering_stage_accept_only_sealed_source_deck(self):
        for label in ('readonly_probe', 'train', 'rank', 'initial', 'axial'):
            with self.subTest(stage=label):
                manifest, _, _ = fd.validate_stage(self.seal(label))
                self.assertEqual(manifest['stage_label'], label)
                self.assertNotEqual(Path(manifest['stage']['deck_pin']['path']).parent,
                                    Path(manifest['stage']['cwd']))

    def test_predecessor_plan_and_binding_schemas_are_rejected(self):
        self.plan['schema'] = 'A1B2A3_LOCAL_HOST_PLAN_V1'
        with self.assertRaisesRegex(fd.FDRefusal, 'HOST_PLAN_SCHEMA'):
            fd.validate_stage(self.seal())
        self.plan['schema'] = 'A1B2A3_REBUILT_HOST_PLAN_V1'
        self.bindings['schema'] = 'A1_B2_A3_LOCAL_BINDINGS_PREFLIGHT_ONLY_V1'
        with self.assertRaisesRegex(fd.FDRefusal, 'LOCAL_BINDING_SCHEMA'):
            fd.validate_stage(self.seal())

    def test_old_or_missing_admission_schema_is_rejected_with_matching_status_and_pins(self):
        for label in ('readonly_probe', 'train'):
            for schema in (None, 'A1B2A3_LOCAL_HOST_SOURCE_ADMISSION_V1',
                           'A1B2A3_LOCAL_ENGINEERING_HOST_ADMISSION_V1'):
                self.seal(label)
                admission = fd.read_metadata(self.manifest['host_admission_pin'])
                if schema is None:
                    admission.pop('schema')
                else:
                    admission['schema'] = schema
                self.manifest['host_admission_pin'] = self.write_json(self.bundle/'admission.json', admission)
                manifest_pin = self.write_json(self.bundle/'stage.json', self.manifest)
                with self.subTest(label=label, schema=schema), self.assertRaisesRegex(fd.FDRefusal, 'HOST_ADMISSION_NOT_BOUND'):
                    fd.validate_stage(manifest_pin)

    def test_source_admission_cannot_authorize_engineering_or_final_admission_probe(self):
        for label, status in (
            ('train', 'PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY'),
            ('readonly_probe', 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION'),
            ('readonly_probe', 'PASS'), ('axial', 'PASS')):
            with self.subTest(label=label, status=status), self.assertRaisesRegex(fd.FDRefusal, 'HOST_ADMISSION_NOT_BOUND'):
                fd.validate_stage(self.seal(label, status))

    def test_plan_and_receipt_role_current7_are_bound(self):
        manifest_pin = self.seal()
        admission = fd.read_metadata(self.manifest['host_admission_pin'])
        admission['source_pins']['host'] = admission['source_pins']['guard']
        self.manifest['host_admission_pin'] = self.write_json(self.bundle / 'admission.json', admission)
        manifest_pin = self.write_json(self.bundle / 'stage.json', self.manifest)
        with self.assertRaisesRegex(fd.FDRefusal, 'HOST_ADMISSION_NOT_BOUND'):
            fd.validate_stage(manifest_pin)

    def test_stage_changes_cannot_bypass_exact_policy_even_when_resigned(self):
        cases = [('cpu_seconds', True, 'EXACT_STAGE_PURPOSE'),
                 ('cpu_seconds', 21, 'EXACT_STAGE_PURPOSE'),
                 ('purpose', 'engineering', 'EXACT_STAGE_PURPOSE'),
                 ('cwd', str(self.engineering), 'FIXED_STAGE_CWD'),
                 ('receipt_path', str(self.context/'other.json'), 'FRESH_EXACT_RECEIPT'),
                 ('deck_pin', pin(self.put('decks/arbitrary.x2m')), 'FIXED_PROBE_DECK'),
                 ('exact_environment', {**fd.ENVIRONMENT, 'OMP_NUM_THREADS': '2'}, 'EXACT_SINGLE_THREAD')]
        original = deepcopy(self.plan['fd_stages']['readonly_probe'])
        for field, value, error in cases:
            with self.subTest(field=field, value=value):
                self.plan['fd_stages']['readonly_probe'] = {**deepcopy(original), field: value}
                with self.assertRaisesRegex(fd.FDRefusal, error):
                    fd.validate_stage(self.seal())

    def test_runtime_and_input_role_swaps_refused(self):
        original = deepcopy(self.plan['fd_stages']['readonly_probe'])
        self.plan['fd_stages']['readonly_probe']['runtime_pin'] = pin(self.put('runtime/other', executable=True))
        with self.assertRaisesRegex(fd.FDRefusal, 'BOUND_RUNTIME_AND_INPUTS'):
            fd.validate_stage(self.seal())
        self.plan['fd_stages']['readonly_probe'] = original
        rows = self.plan['fd_stages']['readonly_probe']['readonly_fd_inputs']
        rows[0]['pin'], rows[1]['pin'] = rows[1]['pin'], rows[0]['pin']
        with self.assertRaisesRegex(fd.FDRefusal, 'BOUND_RUNTIME_AND_INPUTS'):
            fd.validate_stage(self.seal())

    def test_forbidden_environment_and_existing_receipt_refused(self):
        manifest_pin = self.seal()
        for key, value in (('DYLD_INSERT_LIBRARIES', '/tmp/override'),
                           ('PYTHONPATH', '/tmp/override'), ('OMP_NUM_THREADS', '2')):
            with self.subTest(key=key), patch.dict(os.environ, {key: value}), self.assertRaises(fd.FDRefusal):
                fd.validate_stage(manifest_pin)
        (self.context/'readonly_probe.FD_before_exec.json').write_text('existing receipt')
        with self.assertRaisesRegex(fd.FDRefusal, 'FRESH_EXACT_RECEIPT'):
            fd.validate_stage(manifest_pin)

    def test_same_size_tamper_stale_current7_missing_symlinks_and_hardlinks_refused(self):
        path = self.put('tamper', b'AAAA')
        expected = pin(path)
        path.write_bytes(b'BBBB')
        expected['identity'] = fd.identity(path.stat())
        with self.assertRaisesRegex(fd.FDRefusal, 'COMPLETE_SHA_MISMATCH'):
            fd.open_verified(expected)
        expected = pin(path)
        os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000_000))
        with self.assertRaisesRegex(fd.FDRefusal, 'CURRENT7_MISMATCH'):
            fd.open_verified(expected)
        expected = pin(path)
        alias = self.root/'alias'
        alias.symlink_to(path)
        with self.assertRaisesRegex(fd.FDRefusal, 'SYMLINK_REFUSED'):
            fd.open_verified({**expected, 'path': str(alias)})
        parent = self.root/'directory-alias'
        parent.symlink_to(path.parent, target_is_directory=True)
        with self.assertRaisesRegex(fd.FDRefusal, 'SYMLINK_REFUSED'):
            fd.open_verified({**expected, 'path': str(parent/path.name)})
        alias.unlink()
        os.link(path, alias)
        with self.assertRaisesRegex(fd.FDRefusal, 'HARDLINK_REFUSED'):
            fd.open_verified(pin(path))
        with self.assertRaises(FileNotFoundError):
            fd.open_verified({**expected, 'path': str(self.root/'missing')})

    def test_writable_descriptor_and_malformed_metadata_refused(self):
        path = self.put('writable')
        descriptor = os.open(path, os.O_RDWR)
        try:
            with self.assertRaisesRegex(fd.FDRefusal, 'OPEN_FD_NOT_READONLY'):
                fd.check_current(pin(path), descriptor)
        finally:
            os.close(descriptor)
        for value in (None, [], {}, {'size_bytes': True}):
            with self.subTest(value=value), self.assertRaises(fd.FDRefusal):
                fd.read_metadata(value)
        for raw, error in ((b'{"a":1,"a":2}', 'DUPLICATE_JSON_KEY'), (b'{"a":NaN}', 'NONFINITE_JSON')):
            with self.subTest(raw=raw), self.assertRaisesRegex(fd.FDRefusal, error):
                fd.read_metadata(pin(self.put('metadata.json', raw)))

    def isolated_launch(self, manifest_pin, exec_observer=None):
        # Run the real descriptor setup in this process, but preserve its stdin,
        # directory and limits and replace the terminal exec call with an observer.
        saved_stdin = os.dup(0)
        saved_cwd = os.open('.', os.O_RDONLY)
        saved_inheritable = os.get_inheritable(0)
        try:
            with patch.object(fd.os, 'getpgrp', side_effect=os.getpid), \
                 patch.object(fd.resource, 'setrlimit') as limits, \
                 patch.object(fd.os, 'execve', side_effect=exec_observer or AssertionError('unexpected exec')):
                fd.launch(manifest_pin)
                return limits
        finally:
            os.dup2(saved_stdin, 0, inheritable=saved_inheritable)
            os.close(saved_stdin)
            os.fchdir(saved_cwd)
            os.close(saved_cwd)

    def test_real_fd_setup_reaches_exact_exec_with_readonly_fds_and_truthful_receipt(self):
        manifest_pin = self.seal()
        observed = []
        class ExecObserved(Exception):
            pass
        def observe(executable, argv, environment):
            self.assertEqual(executable, self.manifest['stage']['runtime_pin']['path'])
            self.assertEqual(argv, [executable])
            self.assertEqual(Path.cwd(), self.context)
            for row in self.manifest['stage']['readonly_fd_inputs']:
                fd.check_current(row['pin'], row['fd'])
                self.assertTrue(os.get_inheritable(row['fd']))
            fd.check_current(self.manifest['stage']['deck_pin'], 0)
            self.assertEqual(set(environment), set(fd.ENVIRONMENT)|{'PATH','HOME','LANG','LC_ALL'})
            receipt = json.loads(Path(self.manifest['stage']['receipt_path']).read_text())
            self.assertEqual(receipt['PID'], os.getpid())
            self.assertEqual(receipt['process_group'], os.getpid())
            self.assertFalse(receipt['native_exec_observed'])
            self.assertFalse(receipt['new_child_spawned'])
            self.assertEqual(receipt['stdin_observed_identity'], self.manifest['stage']['deck_pin']['identity'])
            self.assertEqual([row['fd'] for row in receipt['fixed_fd_proofs']], [101, 102, 103])
            observed.append(receipt)
            raise ExecObserved()
        with self.assertRaises(ExecObserved):
            self.isolated_launch(manifest_pin, observe)
        self.assertEqual(len(observed), 1)
        for target, _ in fd.FD_ROLES:
            with self.assertRaises(OSError):
                os.fstat(target)

    def test_duplicate_inode_and_occupied_descriptor_refused_before_exec(self):
        rows = self.bindings['inputs']['readonly_fd_inputs']
        rows[1]['pin'] = rows[0]['pin']
        self.plan['fd_stages']['readonly_probe']['readonly_fd_inputs'] = deepcopy(rows)
        with self.assertRaisesRegex(fd.FDRefusal, 'DUPLICATE_DEVICE_INODE'):
            self.isolated_launch(self.seal())
        descriptor = os.open(self.launcher, os.O_RDONLY)
        os.dup2(descriptor, 101)
        try:
            with self.assertRaisesRegex(fd.FDRefusal, 'FD_SLOT_ALREADY_OCCUPIED'):
                self.isolated_launch(self.seal())
            self.assertEqual(os.fstat(101).st_ino, self.launcher.stat().st_ino)
        finally:
            os.close(101)
            os.close(descriptor)

    def test_process_group_and_generic_command_modes_are_rejected(self):
        with patch.object(fd.os, 'getpgrp', return_value=-1), self.assertRaisesRegex(fd.FDRefusal, 'ISOLATED_CHILD'):
            fd.launch(self.seal())
        for arguments in (['run'], ['--manifest-pin', '{}', '--command', '/bin/echo'],
                          ['--manifest-pin', '{}', '--testmode'], ['--manifest-p', '{}']):
            with self.subTest(arguments=arguments), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
                fd.main(arguments)
            self.assertEqual(result.exception.code, 2)


class ResourceTests(NoNativeTest):
    def resource_fixture(self):
        self.art = self.root/'validation/artifacts'
        self.art.mkdir(parents=True)
        roots = []
        for index in range(87):
            path = self.art/f'original-{index}'
            path.mkdir()
            roots.append(str(path))
        self.bundle = self.art/'local-host'
        self.old_bundle = self.art/'local-preflight'
        self.bundle.mkdir()
        self.old_bundle.mkdir()
        self.future = self.art/'future'
        source = pin(self.put('source/host.py'))
        runtime = pin(self.put('runtime/Dragon'))
        history_input = pin(self.put('input/PACK'))
        self.absent = self.root/'input/absent'
        plan = dict(bundle=str(self.bundle), engineering_output=str(self.future),
                    binding_manifest_pin=self.write_json(self.old_bundle/'local_bindings.json', {}),
                    source_pins=dict(host=source), support_pins={}, guard_dependency_pins=[],
                    guard_evidence_pins=[], white_fixture_pin=pin(self.put('fixtures/white')),
                    guard_controls_pin=pin(self.put('fixtures/controls')))
        bindings = dict(history=[dict(current_path=history_input['path'], historical_path='/old/PACK', current=history_input),
                                 dict(current_path=str(self.absent), historical_path='/old/absent', current=None)],
                        successor_source={}, runtime=dict(files=dict(Dragon=runtime)))
        historical = dict(complete_joint_roots=roots, explicit_cumulative_metadata_file_pins=[])
        self.stack.enter_context(patch.object(resources.pf, 'ROOT', self.root))
        self.stack.enter_context(patch.object(resources, 'historical_control_pins', return_value=[
            pin(self.put('historical-controls/'+str(index))) for index in range(6)]))
        self.stack.enter_context(patch.object(resources.pf, 'map_historical', side_effect=lambda value: (Path(value), 'synthetic')))
        self.stack.enter_context(patch.object(resources.resource, 'getrusage', return_value=SimpleNamespace(ru_maxrss=1)))
        self.stack.enter_context(patch.object(resources.shutil, 'disk_usage', return_value=SimpleNamespace(free=256 * 2**30)))
        return resources.HostResources(plan, bindings, historical, work=self.future)

    def test_complete_original_root_count_and_reserves(self):
        monitor = self.resource_fixture()
        observed = monitor.check()
        self.assertEqual(observed['retained_joint_roots'], 87)
        self.assertTrue(observed['new_engineering_root_additional'])
        self.assertTrue(all(observed['checks'].values()))
        self.assertEqual(observed['values']['fresh_reserved_bytes'],
            observed['joint']['bytes'] + observed['extras']['bytes'] + observed['external']['bytes'] +
            observed['values']['open_unlinked_bytes'] + resources.OUTPUT_BOUND + resources.SOURCE_BOUND + resources.RECEIPT_RESERVE)

    def test_missing_original_root_and_reappeared_absence_refused(self):
        monitor = self.resource_fixture()
        monitor.roots[0].rmdir()
        with self.assertRaisesRegex(resources.pf.Refusal, 'resource path missing'):
            monitor.check()
        monitor.roots[0].mkdir()
        self.absent.write_text('reappeared')
        with self.assertRaisesRegex(resources.pf.Refusal, 'absent path reappeared'):
            monitor.check()

    def test_bound_source_input_and_runtime_mutations_refused(self):
        monitor = self.resource_fixture()
        for kind, expected, message in (
            ('source', monitor.plan['source_pins']['host'], 'Host source current7 changed'),
            ('dependency', monitor.plan['white_fixture_pin'], 'Host source current7 changed'),
            ('binding', monitor.plan['binding_manifest_pin'], 'Host source current7 changed'),
            ('runtime', monitor.bindings['runtime']['files']['Dragon'], 'runtime current7 changed'),
            ('input', monitor.bindings['history'][0]['current'], 'bound input changed')):
            with self.subTest(kind=kind):
                path = Path(expected['path'])
                path.write_bytes(b'changed')
                with self.assertRaisesRegex(resources.pf.Refusal, message):
                    monitor.check()
                expected.update(pin(path))

    def test_elapsed_rss_free_and_output_caps_are_enforced(self):
        monitor = self.resource_fixture()
        with patch.object(resources.time, 'monotonic', return_value=monitor.started+monitor.whole_seconds), \
             self.assertRaisesRegex(resources.pf.Refusal, 'elapsed/RSS cap'):
            monitor.check()
        with patch.object(resources.resource, 'getrusage', return_value=SimpleNamespace(ru_maxrss=2**40)), \
             self.assertRaisesRegex(resources.pf.Refusal, 'elapsed/RSS cap'):
            monitor.check()
        with patch.object(resources.shutil, 'disk_usage', return_value=SimpleNamespace(free=0)), \
             self.assertRaisesRegex(resources.pf.Refusal, 'resource admission failed'):
            monitor.check()
        self.future.mkdir()
        (self.future/'stdout').write_bytes(b'12345678')
        with patch.object(resources, 'OUTPUT_BOUND', 8), self.assertRaisesRegex(resources.pf.Refusal, 'resource admission failed'):
            monitor.check()

    def test_scan_never_follows_nested_symlink_and_refuses_aliased_root(self):
        path = self.put('tree/file', b'abcd')
        (path.parent/'cycle').symlink_to(path.parent, target_is_directory=True)
        observed = resources.scan([path.parent])
        self.assertEqual(observed, dict(bytes=4, regular_files=1, ignored_symlinks=1))
        with self.assertRaisesRegex(resources.pf.Refusal, 'symlink'):
            resources.scan([path.parent/'cycle'])


class HostPlanTests(FDLauncherFixture):
    def setUp(self):
        super().setUp()
        self.plan.update(bundle=str(self.bundle), engineering_output=str(self.engineering.parent),
            caps=deepcopy(host.pf.CAPS), production_config=deepcopy(host.pf.CONFIG),
            engineering_stages=list(host.STAGES), expected_engineering_exit_codes=[None]*6,
            short_cap_seconds=20, whole_smoke_seconds=300, qualification=dict(host.FALSE),
            run_engineering_after_admission_automatically=False, support_pins={},
            guard_dependency_pins=[], guard_evidence_pins=[],
            white_fixture_pin=pin(self.put('fixtures/white.xsm')))
        self.plan['fd_stages']['readonly_probe']['deck_pin'] = pin(self.put(
            'host/decks/readonly_probe.x2m', host.PROBE_DECK.encode()))
        self.bindings['historical_plan'] = self.write_json(self.root/'history/PLAN.json', {})
        for name, value in (('BUNDLE', self.bundle), ('PLAN_PATH', self.plan_path),
                            ('OUT', self.engineering.parent), ('SOURCE_FILES', {
                                role: Path(value['path']) for role, value in self.plan['source_pins'].items()})):
            self.stack.enter_context(patch.object(host, name, value))
        self.stack.enter_context(patch.object(host.pf, 'BUNDLE', self.binding_path.parent))
        self.stack.enter_context(patch.object(host.pf, 'predecessor_bindings', return_value={}))
        self.stack.enter_context(patch.object(host, 'validate_evidence', return_value={'synthetic_external_evidence': True}))
        self.stack.enter_context(patch.object(host.guard, 'load_guards', return_value=(None, None, {'local_import_dependencies': []})))
        self.stack.enter_context(patch.object(host, 'resource_contract', return_value=SimpleNamespace(check=lambda: {'synthetic_resources': True})))
        self.stack.enter_context(patch.object(host.pf, 'check_manifest', side_effect=lambda path, sha:
            {'manifest_pin': host.pf.stable_pin(path)}))

    def host_seal(self):
        self.seal()
        self.stack.enter_context(patch.object(host, 'BINDING_PIN_SHA', self.plan['binding_manifest_pin']['sha256']))
        review = dict(schema='A1B2A3_REBUILT_HOST_SOURCE_REVIEW_V1',
            status='PASS_SOURCE_REVIEW_LOCAL_ENGINEERING_HOST', failure=None, source_only=True,
            engineering_run_started=False, plan_pin=self.manifest['host_plan_pin'], source_pins=self.plan['source_pins'])
        review_pin = self.write_json(self.bundle/'review.json', review)
        tools = dict(observed_closed=True, original_integer_exit_code=0,
            actual_review_return=dict(exit_code=0, output=json.dumps({'review_pin': review_pin})))
        tools_pin = self.write_json(self.bundle/'review_tools.json', tools)
        return self.manifest['host_plan_pin'], review_pin, tools_pin

    def test_current_plan_and_source_review_admit_only_short_tests(self):
        common = self.host_seal()
        self.assertEqual(host.validate_plan(self.plan), self.bindings)
        result = host.source_check(*common)
        self.assertEqual(result['status'], 'PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY')
        self.assertFalse(result['engineering_run_started'])
        self.assertFalse(result['short_tests_completed'])
        self.assertFalse((self.engineering.parent/'EXECUTION_CLAIM.json').exists())
        self.assertFalse((self.bundle/'smoke/runtime').exists())

    def test_source_only_receipt_cannot_enter_engineering_even_after_refresh(self):
        common = self.host_seal()
        report = host.source_check(*common)
        report['smoke_pin'] = {'synthetic': 'not an execution authorization'}
        admission_pin = self.write_json(self.bundle/'source_admission.json', report)
        with patch.object(host, 'final_admit', return_value={
                'status': 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION'}) as refresh, \
             patch.object(host.guard, 'create_runner', side_effect=AssertionError('engineering runner started')), \
             self.assertRaisesRegex(host.pf.Refusal, 'current final Host admission required'):
            host.run_engineering(*common, admission_pin)
        self.assertEqual(refresh.call_count, 1)
        self.assertFalse((self.engineering.parent/'EXECUTION_CLAIM.json').exists())

    def test_relaxed_caps_configuration_automatic_execution_and_stage_swap_refused(self):
        self.host_seal()
        mutations = [
            lambda p: p['caps'].update(threads=True),
            lambda p: p['caps'].update(stage_seconds=601),
            lambda p: p['production_config'].update(rank=True),
            lambda p: p['production_config'].update(eps_axial=1e-7),
            lambda p: p.update(short_cap_seconds=True),
            lambda p: p.update(whole_smoke_seconds=301),
            lambda p: p.update(whole_smoke_seconds=300.0),
            lambda p: p.update(run_engineering_after_admission_automatically=True),
            lambda p: p['qualification'].update(physics_qualified=True),
            lambda p: p['engineering_stages'].reverse(),
            lambda p: p['fd_stages']['train']['readonly_fd_inputs'].reverse(),
            lambda p: p['fd_stages']['readonly_probe'].update(cpu_seconds=600),
            lambda p: p['source_pins']['host'].update(path=p['source_pins']['guard']['path']),
        ]
        for mutate in mutations:
            candidate = deepcopy(self.plan)
            mutate(candidate)
            with self.subTest(candidate=candidate), self.assertRaises(host.pf.Refusal):
                host.validate_plan(candidate)

    def test_probe_deck_cannot_be_replaced_with_numerical_deck_even_when_resealed(self):
        self.host_seal()
        candidate = deepcopy(self.plan)
        path = Path(candidate['fd_stages']['readonly_probe']['deck_pin']['path'])
        path.write_text('MODULE SPOT: ; SPOT: ; END: ;\n')
        candidate['fd_stages']['readonly_probe']['deck_pin'] = pin(path)
        with self.assertRaisesRegex(host.pf.Refusal, 'readonly probe may not contain'):
            host.validate_plan(candidate)

    def test_old_review_and_false_closed_or_boolean_exit_cannot_admit(self):
        common = list(self.host_seal())
        original_review = host.pf.read_json(common[1])
        original_tools = host.pf.read_json(common[2])
        for field, value in (('schema', 'OLD_HOST_REVIEW'), ('source_only', False),
                             ('engineering_run_started', True), ('failure', 'prior failed report')):
            with self.subTest(field=field):
                review = {**original_review, field: value}
                common[1] = self.write_json(self.bundle/'review.json', review)
                tools = deepcopy(original_tools)
                tools['actual_review_return']['output'] = json.dumps({'review_pin': common[1]})
                common[2] = self.write_json(self.bundle/'review_tools.json', tools)
                with self.assertRaisesRegex(host.pf.Refusal, 'source review not bound'):
                    host.source_check(*common)
        common[1] = self.write_json(self.bundle/'review.json', original_review)
        for mutate in (lambda x: x.update(observed_closed=False),
                       lambda x: x.update(original_integer_exit_code=False),
                       lambda x: x['actual_review_return'].update(exit_code=False),
                       lambda x: x['actual_review_return'].update(session_id=123)):
            tools = deepcopy(original_tools)
            tools['actual_review_return']['output'] = json.dumps({'review_pin': common[1]})
            mutate(tools)
            common[2] = self.write_json(self.bundle/'review_tools.json', tools)
            with self.assertRaisesRegex(host.pf.Refusal, 'not genuinely closed'):
                host.source_check(*common)

    def test_old_machine_review_path_and_changed_binding_current7_refused(self):
        common = list(self.host_seal())
        review = host.pf.read_json(common[1])
        common[1] = self.write_json(self.root/'historical/review.json', review)
        with self.assertRaisesRegex(host.pf.Refusal, 'source review must belong to new Host'):
            host.source_check(*common)
        common = self.host_seal()
        changed = deepcopy(self.plan['binding_manifest_pin'])
        changed['identity'][1] += 1
        with patch.object(host.pf, 'check_manifest', return_value={'manifest_pin': changed}), \
             self.assertRaisesRegex(host.pf.Refusal, 'binding current7 changed'):
            host.source_check(*common)

    def test_small_copy_is_exclusive_matches_source_and_refuses_changed_pin(self):
        source = self.put('copy/source', b'bound source deck')
        expected = pin(source)
        destination = self.root/'copy/destination'
        result = host.copy_small(expected, destination)
        self.assertEqual(result['sha256'], expected['sha256'])
        self.assertEqual(destination.read_bytes(), source.read_bytes())
        with self.assertRaises(FileExistsError):
            host.copy_small(expected, destination)
        source.write_bytes(b'bound CHANGED deck')
        with self.assertRaises(host.pf.Refusal):
            host.copy_small(expected, self.root/'copy/second')

    def final_admission_fixture(self):
        self.bindings['production_config'] = dict(host.pf.CONFIG)
        for label in ('white_tracking', 'make_route_contract'):
            self.bindings['runtime']['executable_roles'][label] = pin(self.put('runtime/'+label, executable=True))
        controls = dict(status='PASS', original_guard_class_and_MRO_unchanged=True, controls=[])
        for label, failure, code, peak in (('positive', None, 0, 1),
                ('timeout', 'wall cap exceeded', -15, 1), ('rss', '512 MiB cap exceeded', -15, 513)):
            watch = dict(returncode=code, limit_failure=failure, sampled_peak_rss_mib=peak,
                         rss_cap_mib=512, own_child_only=True, liveness_group_cleanup=True)
            watch_pin = self.write_json(self.bundle/('controls/'+label+'.watchdog.json'), watch)
            controls['controls'].append(dict(label=label, status='PASS',
                group_absent_after_original_cleanup=True, watch_pin=watch_pin, watch=watch))
        self.plan['guard_controls_pin'] = self.write_json(self.bundle/'controls.json', controls)
        common = self.host_seal()
        source = host.source_check(*common)
        source_pin = self.write_json(self.bundle/'source_admission.json', source)
        manifest = dict(schema=fd.SCHEMA, stage_label='readonly_probe', host_plan_pin=common[0],
                        host_admission_pin=source_pin, stage=self.plan['fd_stages']['readonly_probe'])
        manifest_pin = self.write_json(self.context/'readonly_probe.FD_manifest.json', manifest)
        commands = dict(readonly_probe=[str(Path(host.sys.executable).resolve()), '-B',
            self.plan['source_pins']['fd']['path'], '--manifest-pin', json.dumps(manifest_pin, sort_keys=True, separators=(',', ':'))],
            white_tracking=[self.bindings['runtime']['executable_roles']['white_tracking']['path'], 'white_input.xsm', 'white_output.xsm'],
            make_route_contract=[self.bindings['runtime']['executable_roles']['make_route_contract']['path'], *host.route_arguments(self.bindings)])
        receipt = dict(schema='A1B2A3_REBUILT_FD_BEFORE_EXEC_V1', stage_label='readonly_probe', purpose='readonly_probe',
            PID=7123, process_group=7123, manifest_pin=manifest_pin, host_plan_pin=common[0], host_admission_pin=source_pin,
            cwd=str(self.context), runtime_pin=self.plan['fd_stages']['readonly_probe']['runtime_pin'],
            exact_native_exec_argv=[self.plan['fd_stages']['readonly_probe']['runtime_pin']['path']],
            stdin_deck_pin=self.plan['fd_stages']['readonly_probe']['deck_pin'], stdin_readonly_fd=0,
            stdin_observed_identity=self.plan['fd_stages']['readonly_probe']['deck_pin']['identity'],
            new_child_spawned=False, native_exec_observed=False,
            fixed_fd_proofs=[{**row, 'readonly': True, 'complete_SHA_verified': True, 'inheritable': True,
                             'observed_identity': row['pin']['identity']}
                            for row in self.plan['fd_stages']['readonly_probe']['readonly_fd_inputs']])
        self.write_json(self.context/'readonly_probe.FD_before_exec.json', receipt)
        rows = []
        for label, command in commands.items():
            marker = 'LOCAL-HOST-READONLY-PACK-RCON-PASS' if label == 'readonly_probe' else host.MARKERS[label]
            text = ('>|'+marker+'\nnormal end of execution for dragon\n') if label == 'readonly_probe' else marker+'\n'
            log = self.put('host/smoke/context/'+label+'.log', text.encode())
            watch = dict(command=command, returncode=0, limit_failure=None, elapsed_seconds=0.1,
                wall_cap_seconds=20, rss_cap_mib=512, sampled_peak_rss_mib=1,
                own_child_only=True, liveness_group_cleanup=True, pid=7123)
            self.write_json(self.context/(label+'.watchdog.json'), watch)
            rows.append(dict(label='context/'+label, status='PASS', log_sha256=pin(log)['sha256'], command=command))
        smoke = dict(schema='A1B2A3_REBUILT_HOST_SMOKE_V1', status='PASS', failure=None, plan_pin=common[0], source_admission_pin=source_pin,
            transport_started=False, engineering_run_started=False, new_basis_computed=False,
            route_readback_passed=True, white_readback={'synthetic_readback_only': True}, elapsed_seconds=0.5,
            actual_stages=rows, output_pins=[pin(path) for path in sorted(self.context.iterdir())], **host.FALSE)
        # Load the exact original log gate, not a simplified test replacement.
        original_pin = pin(host.guard.PARENT)
        self.assertEqual(original_pin['sha256'], host.guard.EXPECTED[host.guard.PARENT])
        original = host.source_module(original_pin, 'local_host_test_original_production')
        self.stack.enter_context(patch.object(host.guard, 'load_guards', return_value=(None, original, {'local_import_dependencies': []})))
        return common, smoke, original

    def save_smoke(self, smoke):
        smoke['output_pins'] = [pin(path) for path in sorted(self.context.iterdir())]
        return self.write_json(self.bundle/'SMOKE_RESULT.json', smoke)

    def test_final_admission_verifies_actual_short_evidence_without_running_engineering(self):
        common, smoke, _ = self.final_admission_fixture()
        report = host.final_admit(*common, self.save_smoke(smoke))
        self.assertEqual(report['status'], 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION')
        self.assertTrue(report['host_admission_complete'])
        self.assertFalse(report['engineering_run_started'])
        self.assertFalse(report['engineering_execution_authorized_by_this_task'])
        self.assertFalse((self.engineering.parent/'EXECUTION_CLAIM.json').exists())

    def test_final_admission_refuses_predecessor_source_admission_schema(self):
        common, smoke, _ = self.final_admission_fixture()
        source = host.pf.read_json(smoke['source_admission_pin'])
        for schema in (None, 'A1B2A3_LOCAL_HOST_SOURCE_ADMISSION_V1'):
            changed = deepcopy(source)
            if schema is None:
                changed.pop('schema')
            else:
                changed['schema'] = schema
            smoke['source_admission_pin'] = self.write_json(self.bundle/'source_admission.json', changed)
            with self.subTest(schema=schema), self.assertRaisesRegex(host.pf.Refusal, 'short admission source/plan/review mismatch'):
                host.final_admit(*common, self.save_smoke(smoke))

    def test_final_admission_refuses_listing_only_marker_or_nonzero_watchdog(self):
        common, smoke, original = self.final_admission_fixture()
        log = self.context/'readonly_probe.log'
        real_text = log.read_text()
        log.write_text('<|ECHO "LOCAL-HOST-READONLY-PACK-RCON-PASS" ;\nnormal end of execution for dragon\n')
        smoke['actual_stages'][0]['log_sha256'] = pin(log)['sha256']
        with self.assertRaisesRegex(original.Refusal, 'missing executed completion marker'):
            host.final_admit(*common, self.save_smoke(smoke))
        log.write_text(real_text)
        smoke['actual_stages'][0]['log_sha256'] = pin(log)['sha256']
        watch_path = self.context/'readonly_probe.watchdog.json'
        watch = json.loads(watch_path.read_text())
        watch['returncode'] = 1
        self.write_json(watch_path, watch)
        with self.assertRaisesRegex(host.pf.Refusal, 'short watchdog/stage failure'):
            host.final_admit(*common, self.save_smoke(smoke))

    def test_final_admission_refuses_scope_promotion_stage_reorder_and_old_plan(self):
        common, smoke, _ = self.final_admission_fixture()
        for mutate in (lambda x: x.update(schema='A1B2A3_LOCAL_HOST_SMOKE_V1'),
                       lambda x: x.pop('schema'),
                       lambda x: x.update(transport_started=True),
                       lambda x: x.update(engineering_run_started=True),
                       lambda x: x.update(physics_qualified=True),
                       lambda x: x['actual_stages'].reverse(),
                       lambda x: x['plan_pin'].update(sha256='0'*64)):
            candidate = deepcopy(smoke)
            mutate(candidate)
            with self.assertRaises(host.pf.Refusal):
                host.final_admit(*common, self.save_smoke(candidate))

    def test_final_admission_rejects_resigned_command_and_fd_proof_substitutions(self):
        common, smoke, _ = self.final_admission_fixture()
        receipt_path = self.context/'readonly_probe.FD_before_exec.json'
        original_receipt = json.loads(receipt_path.read_text())
        mutations = [
            ('swapped pin', lambda x: x['fixed_fd_proofs'][0].update(pin=x['fixed_fd_proofs'][1]['pin'])),
            ('writable', lambda x: x['fixed_fd_proofs'][0].update(readonly=False)),
            ('wrong role', lambda x: x['fixed_fd_proofs'][0].update(role='original_plane1_RCON')),
            ('noninheritable', lambda x: x['fixed_fd_proofs'][0].update(inheritable=False)),
            ('wrong stdin', lambda x: x.update(stdin_readonly_fd=False)),
            ('wrong stdin identity', lambda x: x['stdin_observed_identity'].__setitem__(1, -1)),
            ('old receipt', lambda x: x.update(schema='OLD_FD_RECEIPT')),
        ]
        for label, mutate in mutations:
            candidate = deepcopy(original_receipt)
            mutate(candidate)
            self.write_json(receipt_path, candidate)
            with self.subTest(label=label), self.assertRaises(host.pf.Refusal):
                host.final_admit(*common, self.save_smoke(smoke))
        self.write_json(receipt_path, original_receipt)
        for index in range(3):
            candidate = deepcopy(smoke)
            label = candidate['actual_stages'][index]['label'].split('/')[1]
            watch_path = self.context/(label+'.watchdog.json')
            original_watch = json.loads(watch_path.read_text())
            watch = deepcopy(original_watch)
            watch['command'] = ['/bin/echo', 'forged marker']
            candidate['actual_stages'][index]['command'] = watch['command']
            self.write_json(watch_path, watch)
            with self.subTest(command=label), self.assertRaises(host.pf.Refusal):
                host.final_admit(*common, self.save_smoke(candidate))
            self.write_json(watch_path, original_watch)


class HostCLITests(NoNativeTest):
    def test_each_command_dispatches_only_its_explicit_action(self):
        for command, target in (('prepare', 'prepare_plan'), ('source-check', 'source_check'),
                                 ('smoke', 'run_smoke'), ('admit', 'final_admit'),
                                 ('run-engineering', 'run_engineering')):
            with self.subTest(command=command), ExitStack() as stack:
                calls = {name: stack.enter_context(patch.object(host, name, return_value={'synthetic': name}))
                         for name in ('prepare_plan', 'source_check', 'run_smoke', 'final_admit', 'run_engineering')}
                arguments = [command]
                if command == 'prepare':
                    arguments += ['--controls', str(self.root/'controls.json')]
                else:
                    for flag in ('plan-pin', 'review-pin', 'review-tools-pin'):
                        arguments += ['--'+flag, '{}']
                    if command in ('source-check', 'admit'):
                        arguments += ['--report', str(self.root/(command+'.json'))]
                    if command == 'admit':
                        arguments += ['--smoke-pin', '{}']
                    if command == 'run-engineering':
                        arguments += ['--admission-pin', '{}']
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(host.main(arguments), 0)
                for name, called in calls.items():
                    self.assertEqual(called.call_count, 1 if name == target else 0)
        self.assertFalse((self.root/'EXECUTION_CLAIM.json').exists())

    def test_unrecognized_run_command_flags_and_missing_explicit_admission_refused(self):
        for arguments in (['run'], ['prepare', '--controls', 'x', '--run'],
                          ['smoke', '--plan-p', '{}'], ['run-engineering']):
            with self.subTest(arguments=arguments), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as result:
                host.main(arguments)
            self.assertEqual(result.exception.code, 2)



class ParserImportBindingTests(NoNativeTest):
    def fixture(self):
        historical_rel = 'validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/snapshot_control_preflight.py'
        current_rel = 'validation/axial_material/snapshot_control_preflight.py'
        old = pin(self.put(historical_rel, b'parser bytes\n'))
        current = pin(self.put(current_rel, b'parser bytes\n'))
        other = pin(self.put('source/original_guard.py', b'unchanged guard\n'))
        plan = dict(source_pins={}, support_pins=dict(parser=current))
        controls = dict(guard_binding=dict(local_import_dependencies=[old, other]))
        self.stack.enter_context(patch.object(review, 'ROOT', self.root))
        self.stack.enter_context(patch.object(review, 'REVIEWED_SOURCE_SHA', {historical_rel: old['sha256']}))
        return plan, controls, old, current, other

    def test_only_fixed_parser_path_changes_and_both_original_pins_remain_evidence(self):
        plan, controls, old, current, other = self.fixture()
        before = deepcopy(controls)
        expected, proof = review.expected_guard_dependencies(plan, controls)
        self.assertEqual(expected, sorted([current, other], key=lambda x: x['path']))
        self.assertEqual(proof['tested_historical_parser_pin'], old)
        self.assertEqual(proof['declared_current_parser_pin'], current)
        self.assertTrue(proof['complete_bytes_identical'])
        self.assertEqual(controls, before)

    def test_identical_bytes_at_an_unlisted_path_cannot_generalize_the_exception(self):
        plan, controls, _, _, _ = self.fixture()
        plan['support_pins']['parser'] = pin(self.put('arbitrary/parser.py', b'parser bytes\n'))
        with self.assertRaisesRegex(review.Refusal, 'only the fixed declared parser'):
            review.expected_guard_dependencies(plan, controls)

    def test_changed_or_missing_historical_parser_is_refused(self):
        plan, controls, old, current, _ = self.fixture()
        Path(current['path']).write_bytes(b'changed parser\n')
        plan['support_pins']['parser'] = pin(Path(current['path']))
        with self.assertRaisesRegex(review.Refusal, 'parser bytes differ'):
            review.expected_guard_dependencies(plan, controls)
        controls['guard_binding']['local_import_dependencies'] = [p for p in controls['guard_binding']['local_import_dependencies'] if p!=old]
        with self.assertRaisesRegex(review.Refusal, 'tested historical parser dependency absent'):
            review.expected_guard_dependencies(plan, controls)


class RebuiltBoundaryTests(NoNativeTest):
    def test_original_modules_and_predecessor_profiles_are_separate(self):
        self.assertNotEqual(host.BUNDLE, host.pf.PREDECESSOR_HOST)
        self.assertNotEqual(host.pf.BUNDLE, host.pf.legacy.BUNDLE)
        self.assertNotEqual(host.OUT, host.pf.OLD_OUT)
        for role in ('guard', 'resources', 'admission'):
            self.assertEqual(host.SOURCE_FILES[role].name, 'a1b2a3_local_' + role + '.py')
        for role in ('host', 'fd', 'review'):
            self.assertEqual(host.SOURCE_FILES[role].name, 'a1b2a3_rebuilt_' + role + '.py')
        self.assertIs(host.HostResources, resources.HostResources)
        self.assertEqual(host.pf.CAPS, host.pf.legacy.CAPS)

    def test_resource_contract_adds_predecessor_roots_once_and_keeps_old_class(self):
        roots = [self.root / ('original-' + str(i)) for i in range(87)]
        new_binding, new_host, future = [self.root / n for n in ('new-binding', 'new-host', 'future')]
        old_binding, old_host = [self.root / n for n in ('old-binding', 'old-host')]
        historical_file = old_binding / 'preserved.json'
        outside = self.root / 'outside.py'
        monitor = SimpleNamespace(roots=roots, extra_roots=[new_binding, new_host, future],
                                  external={historical_file, outside})
        with patch.object(host, 'HostResources', return_value=monitor) as create, \
             patch.object(host.pf.legacy, 'BUNDLE', old_binding), \
             patch.object(host.pf, 'PREDECESSOR_HOST', old_host):
            actual = host.resource_contract({'support_pins': {}}, {'provenance_pins': []}, {}, work=future)
        self.assertIs(actual, monitor)
        self.assertEqual(len(actual.all_roots), 92)
        self.assertEqual(actual.extra_roots, [new_binding, new_host, future, old_binding, old_host])
        self.assertEqual(actual.external, {outside})
        self.assertEqual(create.call_count, 1)

    def test_resource_contract_refuses_nested_or_duplicate_predecessor_roots(self):
        roots = [self.root / ('original-' + str(i)) for i in range(87)]
        for old_binding in (roots[0], roots[0] / 'nested'):
            monitor = SimpleNamespace(roots=roots, extra_roots=[self.root / n for n in ('binding', 'host', 'future')], external=set())
            with patch.object(host, 'HostResources', return_value=monitor), \
                 patch.object(host.pf.legacy, 'BUNDLE', old_binding), \
                 patch.object(host.pf, 'PREDECESSOR_HOST', self.root/'old-host'), \
                 self.assertRaisesRegex(host.pf.Refusal, 'distinct/nonoverlapping'):
                host.resource_contract({'support_pins': {}}, {'provenance_pins': []}, {}, work=self.root/'future')

    def test_full_pin_closure_rejects_conflicts_and_does_not_promote_historical_refs(self):
        current = pin(self.put('content'))
        self.assertEqual(host.pf.full_pins({'pin': current, 'same': current,
            'historical': {'path': '${HOME}/old', 'sha256': '0'*64}}), [current])
        conflicting = dict(current, sha256='0'*64)
        with self.assertRaisesRegex(host.pf.Refusal, 'conflicting full pins'):
            host.pf.full_pins([current, conflicting])

    def test_original_scientific_fields_cannot_be_rebound_as_new_history(self):
        original = {key: {'original': key} for key in host.pf.PRESERVED_FIELDS}
        original['successor_source'] = {'old.py': {'original': 'source'}}
        path = self.root / 'legacy/local_bindings.json'
        original_pin = self.write_json(path, original)
        rebound = deepcopy(original)
        rebound['predecessor_binding_pin'] = original_pin
        rebound['successor_source']['a1b2a3_rebuilt_preflight.py'] = {'new': 'support'}
        with patch.object(host.pf.legacy, 'BUNDLE', path.parent), \
             patch.object(host.pf, 'OLD_BINDING_SHA', original_pin['sha256']):
            self.assertEqual(host.pf.predecessor_bindings(rebound), original)
            for key in host.pf.PRESERVED_FIELDS:
                altered = deepcopy(rebound)
                altered[key] = {'changed': key}
                with self.subTest(field=key), self.assertRaisesRegex(host.pf.Refusal, 'original scientific/policy'):
                    host.pf.predecessor_bindings(altered)


if __name__ == '__main__':
    unittest.main()
