#!/usr/bin/env python3
"""Small real-file preflight regressions; no native process or history replay."""

from contextlib import ExitStack, redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import preflight_a1b2a3_local as preflight


def policy():
    return dict(
        production_config=dict(preflight.CONFIG), original_caps=dict(preflight.CAPS),
        one_shared_basis_training_order=['A1', 'B2', 'A3'], global_case_name='PIN-ABA',
        producers=[dict(plane=plane, material=material, expected_case=case)
                   for plane, material, case in (
                       (1, 'A', 'R64WARM-A-V1 '), (2, 'B', 'R64WARM-B-V1 '),
                       (3, 'A', 'R64-A3-WARM1 '))],
        fixed_readonly_fd_numbers=[101, 102, 103],
        exact_ordered_FD_roles=['current_complete_PACK', 'original_plane1_RCON',
                                'original_plane2_RCON'],
        exact_native_stage_labels=['train', 'rank', 'white_tracking',
                                    'make_route_contract', 'initial', 'axial'],
        expected_stage_exit_codes=[None] * 6,
    )


class LocalPreflightTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        # Any accidental launch must fail the test, even when a native runtime
        # happens to be available on the developer's machine.
        for name in ('Popen', 'run', 'call', 'check_call', 'check_output'):
            self.stack.enter_context(patch.object(
                subprocess, name, side_effect=AssertionError('preflight launched a process')))
        for name in ('system', 'execv', 'execve', 'execvp', 'execvpe', 'execl',
                     'execle', 'execlp', 'execlpe', 'posix_spawn', 'posix_spawnp',
                     'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'fork'):
            if hasattr(os, name):
                self.stack.enter_context(patch.object(
                    os, name, side_effect=AssertionError('preflight executed native code')))
        self.temporary = self.stack.enter_context(tempfile.TemporaryDirectory(
            prefix='spot-local-preflight-test-'))
        # macOS /tmp and /var can themselves be symlinks; the files under test
        # deliberately use their real spelling to exercise the no-alias policy.
        self.root = Path(self.temporary).resolve() / 'spot'
        self.root.mkdir()

    def put(self, name, content=b'fixture'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def historical_pin(self, name, content):
        pin = preflight.stable_pin(self.put(name, content))
        pin['path'] = '${SPOT_ROOT}/' + name
        # Historical machine identities are retained as history, never
        # overwritten with the new filesystem identity.
        pin['identity'] = [91, 92, 33152, 1, len(content), 93, 94]
        return pin

    def small_plan(self):
        plan = policy()
        plan['exact59_historical_absent_pins'] = [
            dict(path=f'${SPOT_ROOT}/absent/{i}', identity=[0] * 7)
            for i in range(59)]
        plan['PACK_full_pin'] = self.historical_pin('inputs/pack.xsm', b'PACK')
        plan['ordered_three_plane_RCON_pins'] = [
            self.historical_pin(f'inputs/plane{i}.xsm', f'RCO{i}'.encode())
            for i in range(1, 4)]
        for item in plan['producers']:
            plane = item['plane']
            item['archive'] = self.historical_pin(f'inputs/archive{plane}', f'ARC{plane}'.encode())
            item['radial_binary_track'] = self.historical_pin(
                f'inputs/track{plane}', f'TRK{plane}'.encode())
        return plan

    def bound_fixture(self):
        plan = self.small_plan()
        self.plan_file = self.put('sealed/PLAN.json', json.dumps(plan).encode())
        self.bundle = self.root / 'preflight-bundle'
        self.bundle.mkdir()
        observed = []
        roles = ['PACK_full_pin', 'plane1_RCON', 'plane2_RCON', 'plane3_RCON']
        for role, historical in zip(roles, [plan['PACK_full_pin'], *plan['ordered_three_plane_RCON_pins']]):
            path, _ = preflight.map_historical(historical['path'], self.root)
            pin = preflight.stable_pin(path)
            observed.append(dict(role=role, current_path=pin['path'], current_sha256=pin['sha256'],
                                 current_identity=pin['identity'], historical_pin=historical,
                                 bytes_read=pin['size_bytes'], sha256_matches=True, identity_stable=True))
        observation_file = self.bundle / 'input_hash_observations.json'
        observation_file.write_text(json.dumps(observed))
        (self.bundle / 'run_input_semantic_preflight.py').write_text('# synthetic fixture; never imported\n')
        semantic_file = self.bundle / 'input_semantic_preflight.json'
        semantic_file.write_text(json.dumps({
            'status': 'PASS_CURRENT_AT_REST_HEADERS_AND_RCON_WITH_HISTORICAL_CONTENT_BINDING',
            'historical_plan': preflight.stable_pin(self.plan_file),
            'native_executed': False, 'physics_qualified': False,
            'current_complete18_tree_recomputed': False, 'online_chain_qualified': False,
            'complete_SHA_observation_source': preflight.stable_pin(observation_file),
            'historical_relationships': {'synthetic_fixture_only': True},
            'current_PACK_and_RCON_SHA_observations': observed}))
        original_history = preflight.history_bindings
        for name, value in (
            ('ROOT', self.root), ('SOURCE_REL', Path('sealed')),
            ('PLAN_SHA', hashlib.sha256(self.plan_file.read_bytes()).hexdigest()),
            ('SEMANTIC_SHA', hashlib.sha256(semantic_file.read_bytes()).hexdigest()),
        ):
            self.stack.enter_context(patch.object(preflight, name, value))
        self.stack.enter_context(patch.object(
            preflight, 'history_bindings', side_effect=lambda value, expected=None:
            original_history(value, root=self.root, expected=expected)))
        for name in ('runtime_bindings', 'environment_binding', 'source_bindings', 'prepared_assets'):
            self.stack.enter_context(patch.object(preflight, name, return_value={
                'synthetic_test_only': name}))
        self.stack.enter_context(patch.object(preflight.shutil, 'disk_usage',
                                             return_value=SimpleNamespace(free=100 * 2**30)))
        return preflight.build_bindings(self.bundle)

    def write_manifest(self, manifest):
        path = self.bundle / 'local_bindings.json'
        path.write_text(json.dumps(manifest))
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    def test_stable_pin_roundtrip(self):
        path = self.put('stable')
        pin = preflight.stable_pin(path)
        self.assertEqual(preflight.stable_pin(path, expected=pin), pin)

    def test_same_size_content_change_is_rejected_even_with_fresh_current7(self):
        path = self.put('tamper', b'aaaa')
        expected = preflight.stable_pin(path)
        path.write_bytes(b'bbbb')
        expected['identity'] = preflight.identity(path.stat())
        with self.assertRaisesRegex(preflight.Refusal, 'identity/content changed'):
            preflight.stable_pin(path, expected=expected)

    def test_current7_change_with_unchanged_content_is_rejected(self):
        path = self.put('metadata')
        expected = preflight.stable_pin(path)
        os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000_000))
        with self.assertRaisesRegex(preflight.Refusal, 'identity/content changed'):
            preflight.stable_pin(path, expected=expected)

    def test_leaf_and_parent_symlinks_are_rejected(self):
        path = self.put('directory/target')
        leaf = self.root / 'alias'
        leaf.symlink_to(path)
        directory = self.root / 'directory-alias'
        directory.symlink_to(path.parent, target_is_directory=True)
        for alias in (leaf, directory / path.name):
            with self.subTest(alias=alias), self.assertRaisesRegex(preflight.Refusal, 'symlink'):
                preflight.stable_pin(alias)

    def test_hardlinks_require_explicit_tool_exception_and_exact_link_count(self):
        path = self.put('hardlink')
        os.link(path, self.root / 'second')
        with self.assertRaisesRegex(preflight.Refusal, 'hardlink'):
            preflight.stable_pin(path)
        self.assertEqual(preflight.stable_pin(path, allow_tool_hardlink=True)['identity'][3], 2)
        os.link(path, self.root / 'third')
        with self.assertRaisesRegex(preflight.Refusal, 'hardlink'):
            preflight.stable_pin(path, allow_tool_hardlink=True)

    def test_missing_file_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            preflight.stable_pin(self.root / 'missing')

    def test_history_preserves_old_identity_and_rejects_role_swap(self):
        plan = self.small_plan()
        expected = preflight.history_bindings(plan, root=self.root)
        self.assertEqual(sum(r['binding_kind'] == 'historically_absent_not_recreated'
                             for r in expected), 59)
        present = next(r for r in expected if r['current'])
        self.assertNotEqual(present['historical_references'][0]['pin']['identity'],
                            present['current']['identity'])
        plan['ordered_three_plane_RCON_pins'][0:2] = list(reversed(
            plan['ordered_three_plane_RCON_pins'][0:2]))
        with self.assertRaisesRegex(preflight.Refusal, 'binding/current7 changed'):
            preflight.history_bindings(plan, root=self.root, expected=expected)

    def test_history_sha_tamper_and_absent_role_reappearance_are_rejected(self):
        plan = self.small_plan()
        path = self.root / 'inputs/pack.xsm'
        path.write_bytes(b'FAIL')
        with self.assertRaisesRegex(preflight.Refusal, 'historical SHA mismatch'):
            preflight.history_bindings(plan, root=self.root)
        path.write_bytes(b'PACK')
        self.put('absent/0')
        with self.assertRaisesRegex(preflight.Refusal, 'absent role reappeared'):
            preflight.history_bindings(plan, root=self.root)

    def test_all_configuration_and_resource_gate_changes_are_rejected(self):
        preflight.validate_policy(policy())
        for field in ('production_config', 'original_caps'):
            for key in policy()[field]:
                changed = policy()
                changed[field][key] += 1
                with self.subTest(field=field, key=key), self.assertRaises(preflight.Refusal):
                    preflight.validate_policy(changed)

    def test_boolean_cannot_impersonate_numeric_policy(self):
        for field, key in (('production_config', 'rank'), ('original_caps', 'threads')):
            changed = policy()
            changed[field][key] = True
            with self.subTest(field=field), self.assertRaises(preflight.Refusal):
                preflight.validate_policy(changed)
        changed = policy()
        changed['producers'][0]['plane'] = True
        with self.assertRaises(preflight.Refusal):
            preflight.validate_policy(changed)

    def test_policy_role_order_and_success_promotion_are_rejected(self):
        for field in ('one_shared_basis_training_order', 'producers',
                      'fixed_readonly_fd_numbers', 'exact_ordered_FD_roles',
                      'exact_native_stage_labels'):
            changed = policy()
            changed[field][0:2] = list(reversed(changed[field][0:2]))
            with self.subTest(field=field), self.assertRaises(preflight.Refusal):
                preflight.validate_policy(changed)
        changed = policy()
        changed['expected_stage_exit_codes'][0] = 0
        with self.assertRaises(preflight.Refusal):
            preflight.validate_policy(changed)

    def test_manifest_wrong_sha_is_refused_before_rebinding(self):
        path = self.put('bad-seal.json', b'{}')
        with patch.object(preflight, 'build_bindings') as builder:
            with self.assertRaisesRegex(preflight.Refusal, 'manifest SHA mismatch'):
                preflight.check_manifest(path, '0' * 64)
            builder.assert_not_called()

    def test_check_rejects_resigned_role_and_policy_tampering(self):
        baseline = self.bound_fixture()
        path, digest = self.write_manifest(baseline)
        result = preflight.check_manifest(path, digest)
        self.assertEqual(result['execution'], preflight.NO_EXECUTION)
        for change in ('role', 'config', 'admission', 'source'):
            changed = deepcopy(baseline)
            if change == 'role':
                rows = changed['inputs']['readonly_fd_inputs']
                rows[0]['pin'], rows[1]['pin'] = rows[1]['pin'], rows[0]['pin']
            elif change == 'config':
                changed['production_config']['eps_axial'] *= 2
            elif change == 'admission':
                changed['execution']['production_execution_admitted'] = True
            else:
                changed['successor_source']['synthetic_test_only'] = 'unbound-source'
            path, digest = self.write_manifest(changed)
            with self.subTest(change=change), self.assertRaises(preflight.Refusal):
                preflight.check_manifest(path, digest)

    def test_final_closure_rejects_early_file_changed_during_later_checks(self):
        self.bound_fixture()

        def late_change(*unused):
            (self.root / 'inputs/archive1').write_bytes(b'FAIL')
            return {'synthetic_test_only': 'runtime_bindings'}

        with patch.object(preflight, 'runtime_bindings', side_effect=late_change):
            with self.assertRaisesRegex(preflight.Refusal, 'file changed before preflight closure'):
                preflight.build_bindings(self.bundle)

    def test_final_closure_rejects_absent_path_created_during_later_checks(self):
        self.bound_fixture()

        def late_change(*unused):
            self.put('absent/0')
            return {'synthetic_test_only': 'runtime_bindings'}

        with patch.object(preflight, 'runtime_bindings', side_effect=late_change):
            with self.assertRaisesRegex(preflight.Refusal, 'absent path appeared before closure'):
                preflight.build_bindings(self.bundle)

    def test_cli_prepare_check_never_creates_execution_claim_or_changes_history(self):
        self.bound_fixture()
        before = self.plan_file.read_bytes()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(preflight.main(['prepare', '--bundle', str(self.bundle)]), 0)
            path = self.bundle / 'local_bindings.json'
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            report = self.bundle / 'preflight_result.json'
            self.assertEqual(preflight.main(['check', '--manifest', str(path), '--sha256', digest,
                                             '--report', str(report)]), 0)
        self.assertFalse(any(self.root.rglob('*EXECUTION_CLAIM*')))
        self.assertFalse((self.root / 'validation/artifacts/a1b2a3-engineering-next-local').exists())
        self.assertEqual(self.plan_file.read_bytes(), before)
        result = json.loads(report.read_text())
        self.assertEqual(result['status'], 'PASS_CURRENT_BINDINGS_AND_INPUT_PREFLIGHT_NO_EXECUTION')
        self.assertFalse(any(result['execution'].values()))

    def test_cli_unknown_run_and_abbreviated_options_are_rejected(self):
        for arguments in (['run'], ['prepare', '--run'], ['check', '--sha', '0' * 64], []):
            with self.subTest(arguments=arguments), redirect_stderr(io.StringIO()):
                with patch.object(preflight, 'build_bindings') as builder:
                    with self.assertRaises(SystemExit) as error:
                        preflight.main(arguments)
                    self.assertEqual(error.exception.code, 2)
                    builder.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
