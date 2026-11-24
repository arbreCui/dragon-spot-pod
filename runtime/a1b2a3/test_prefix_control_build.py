"""Offline derivation and refusal tests. No compiler or built program runs."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import prefix_control_build as build


class PrefixBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = build.legacy()
        cls.original = {name: (build.ROOT/name).read_bytes() for name in (build.FLU, build.SPOT)}
        cls.v1 = {name: cls.old.derive_source(name, raw)[0] for name, raw in cls.original.items()}

    def setUp(self):
        self.start = patch.object(build.subprocess, 'Popen', side_effect=AssertionError('offline test started a process'))
        self.run = patch.object(build.subprocess, 'run', side_effect=AssertionError('offline test started a tool'))
        self.start.start()
        self.run.start()
        self.addCleanup(self.start.stop)
        self.addCleanup(self.run.stop)

    def derive(self, name, control='disabled'):
        return build.derive_source(name, self.v1[name], control)[0]

    def test_both_modes_reverse_exactly_to_v1_and_original_solver(self):
        for control in build.CONTROL_MODES:
            for name in self.v1:
                with self.subTest(control=control, name=name):
                    raw = self.derive(name, control)
                    self.assertEqual(build.reverse_control(name, raw, control), self.v1[name])
                    self.assertEqual(self.old.erase_insertions(build.reverse_control(name, raw, control)), self.original[name])

    def test_default_disabled_has_no_configuration(self):
        self.assertNotIn(b'SPOT_PC_CONFIGURE', self.derive(build.FLU))
        self.assertEqual(build.protocol('disabled')['control'], 'disabled')

    def test_enabled_configuration_only_at_first_begin(self):
        text = self.derive(build.FLU, 'hold-prefix').decode()
        self.assertEqual(text.count(build.CONFIGURE), 1)
        self.assertIn(build.CONFIGURE+'      CALL SPOT_EQ_BEGIN(', text)
        self.assertIn('IF((IT.EQ.1).AND.(JT.EQ.1))', build.CONFIGURE)

    def test_unique_injection_after_both_source_branches_before_all_solves(self):
        text = self.derive(build.SPOT).decode()
        point = text.index(build.INJECT)
        self.assertEqual(text.count('call SPOT_PC_INJECT('), 1)
        for source in ('source_m(l,ifloor,i)=', 'source_m(l,ifloor,a)='):
            self.assertLess(text.index(source), point)
        for solve in ('call boundary_solve(', 'call translation_solve('):
            self.assertLess(point, text.index(solve))

    def test_source_argument_is_only_native_mutable_argument(self):
        self.assertEqual(build.INJECT,
            '  call SPOT_PC_INJECT(igroup,nreg2d,nfloor,nmode,nsct,source_m)\n')

    def test_original_capture_is_byte_identical_and_after_solution(self):
        raw = self.derive(build.SPOT)
        v1 = self.v1[build.SPOT]
        capture = v1[v1.index(b'  call SPOT_EQ_CAPTURE('):v1.index(b'  flux=0.0\n')]
        self.assertEqual(raw.count(capture), 1)
        self.assertLess(raw.index(b'call boundary_solve('), raw.index(capture))
        self.assertIn(capture+b'  flux=0.0\n', raw)

    def test_finish_is_immediately_after_original_end_before_acceleration(self):
        text = self.derive(build.FLU).decode()
        self.assertIn('      CALL SPOT_EQ_END(NUNKNO,NGRP,FLUX(1,1,7))\n'+build.FINISH, text)
        self.assertLess(text.index(build.FINISH), text.index('CALL FLU2AC64'))

    def test_label_target_preserves_both_gotos_and_if(self):
        raw = self.derive(build.FLU)
        self.assertEqual(raw.count(b'GOTO 280'), self.v1[build.FLU].count(b'GOTO 280'))
        self.assertEqual(raw.count(build.END_CONTROL.encode()), 1)
        self.assertNotIn(build.END_LABEL.encode(), raw)

    def test_fixed_form_inserts_fit_72_columns(self):
        _, proof = build.derive_source(build.FLU, self.v1[build.FLU], 'hold-prefix')
        self.assertTrue(all(len(line) <= 72 for block in proof['inserted_blocks'] for line in block.splitlines()))

    def test_missing_or_duplicate_injection_anchor_refused(self):
        for bad in (self.v1[build.SPOT].replace(build.INJECT_ANCHOR.encode(), b''),
                    self.v1[build.SPOT]+build.INJECT_ANCHOR.encode()):
            with self.assertRaisesRegex(RuntimeError, 'nonunique control anchor'):
                build.derive_source(build.SPOT, bad)

    def test_missing_or_duplicate_label_refused(self):
        for bad in (self.v1[build.FLU].replace(build.END_LABEL.encode(), b''),
                    self.v1[build.FLU]+build.END_LABEL.encode()):
            with self.assertRaisesRegex(RuntimeError, 'nonunique IT1 end label'):
                build.derive_source(build.FLU, bad)

    def test_reinstrumentation_and_unknown_source_refused(self):
        with self.assertRaisesRegex(RuntimeError, 'already control instrumented'):
            build.derive_source(build.FLU, self.derive(build.FLU))
        with self.assertRaisesRegex(RuntimeError, 'unselected control source'):
            build.derive_source('other.f', b'')

    def test_relocated_source_assignment_refused(self):
        original = self.v1[build.SPOT].decode()
        assignment = 'source_m(l,ifloor,a)='
        bad = original.replace(assignment, 'other(l,ifloor,a)=')+'\n'+assignment+'0\n'
        with self.assertRaisesRegex(RuntimeError, 'complete projected source'):
            build.derive_source(build.SPOT, bad.encode())

    def test_mathematical_change_survives_inverse_and_cannot_claim_original(self):
        raw = self.derive(build.FLU).replace(b'      ZMU=1.0\n', b'      ZMU=2.0\n')
        self.assertNotEqual(self.old.erase_insertions(build.reverse_control(build.FLU, raw, 'disabled')),
                            self.original[build.FLU])

    def test_unknown_or_boolean_mode_refused(self):
        for value in (True, False, None, 'enabled', 'hold-prefix '):
            with self.assertRaises(RuntimeError):
                build.mode(value)

    def test_compiler_flags_remain_original_fp_recipe(self):
        original = ['gfortran', '-O2', '-ffp-contract=off', '-fno-fast-math', '-c', 'one.f90']
        self.assertEqual(self.old.bounded_compiler_argv('overlay-one', original),
                         original+list(self.old.COMPILER_GC))

    def test_runtime_commands_refused_before_spawn(self):
        for name in build.RUNTIME_NAMES[:4]:
            with self.assertRaisesRegex(RuntimeError, 'execution is forbidden'):
                build.runtime_forbidden(['/fresh/runtime/'+name])
        build.runtime_forbidden(['gfortran', '-c', 'one.f90'])

    def test_qualification_does_not_admit_execution_or_claim_numerical_equivalence(self):
        for key in ('transport_executed', 'initialization_executed', 'execution_admitted',
                    'physics_qualified', 'numerical_equivalence_claimed', 'original_sources_modified'):
            self.assertIs(build.QUALIFICATION[key], False)
        self.assertEqual(build.LIMITS, dict(host_seconds=300, rss_bytes=512*2**20, threads=1,
            compilation_jobs=1, future_transport_wall_cpu_seconds=20, future_attempts_authorized=0))

    def test_disk_envelopes_charge_all_parallel_copies_and_retain_old_scope(self):
        manifest = dict(sources=[dict(path='a.f', size_bytes=13), dict(path='a.f', size_bytes=13)])
        value = build.disk_design(manifest, old_projected_bytes=1000, new_source_bytes=77)
        self.assertEqual(value['sizes']['staged_source_payload_bytes'], 26)
        self.assertEqual(value['sizes']['source_unique_files'], 1)
        self.assertEqual(sum(value['envelopes'].values()), 642*2**20)
        self.assertEqual(value['projected_total_bytes'], 1000+77+642*2**20)
        self.assertEqual(value['inherited_charged_roots'], 162)
        self.assertIs(value['inherited_roots_and_unconditional_reserves_retained'], True)
        self.assertIs(value['execution_admitted'], False)

    def test_budget_boolean_and_negative_counts_rejected(self):
        for value in (True, -1, 3.5):
            with self.assertRaises(RuntimeError):
                build.disk_design(dict(sources=[]), new_source_bytes=value)

    def test_receipt_json_rejects_duplicates_and_nonfinite(self):
        with tempfile.TemporaryDirectory(prefix='prefix-control-build-test-', dir='/private/tmp') as directory:
            path = Path(directory)/'receipt.json'
            for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
                path.write_text(raw)
                with self.assertRaisesRegex(RuntimeError, 'duplicate|nonfinite'):
                    build.read_receipt(path)

    def test_small_export_uses_manifest_bytes_and_excludes_old_controller(self):
        with tempfile.TemporaryDirectory(prefix='prefix-control-build-test-', dir='/private/tmp') as directory:
            root = Path(directory)/'original'
            root.mkdir()
            (root/'base.f').write_bytes(b'original base\n')
            original = (root/'base.f').read_bytes()
            changed = {'src/equation_diagnostic.f90': b'new controller\n'}
            manifest = dict(sources=[
                dict(path='base.f', destination='base.f', size_bytes=len(original), sha256=build.sha_bytes(original)),
                dict(path='src/equation_diagnostic.f90', destination='src/equation_diagnostic.f90',
                    size_bytes=len(changed['src/equation_diagnostic.f90']),
                    sha256=build.sha_bytes(changed['src/equation_diagnostic.f90']))])
            checked = []
            fake_base = SimpleNamespace(fresh_output=self.old.base().fresh_output,
                check_sources=lambda output, path: checked.append((output, path)))
            fake = SimpleNamespace(base=lambda: fake_base)
            output = Path(directory)/'export'
            with patch.object(build, 'ROOT', root), patch.object(build, 'legacy', return_value=fake), \
                 patch.object(build, 'source_plan', return_value=(manifest, changed, {})):
                exported_builder = build.export_source(output, 'disabled')
            self.assertEqual((output/'base.f').read_bytes(), original)
            self.assertEqual((output/'src/equation_diagnostic.f90').read_bytes(), b'new controller\n')
            self.assertEqual(exported_builder.read_bytes(), build.BASE_BUILDER.read_bytes())
            self.assertEqual(json.loads((exported_builder.parent/'source_manifest.json').read_bytes()), manifest)
            self.assertEqual(len(checked), 1)
            self.assertEqual((root/'base.f').read_bytes(), original)

    def test_export_refuses_existing_destination_without_overwriting(self):
        with tempfile.TemporaryDirectory(prefix='prefix-control-build-test-', dir='/private/tmp') as directory:
            path = Path(directory)/'existing'
            path.mkdir()
            sentinel = path/'keep'
            sentinel.write_text('preserve')
            with self.assertRaisesRegex(RuntimeError, 'must not exist'):
                build.export_source(path)
            self.assertEqual(sentinel.read_text(), 'preserve')

    def test_standalone_build_without_owner_gate_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, 'owning full-resource checkpoint'):
            build.main(['build', '--export', '/new/export', '--output', '/new/build',
                        '--candidate', '/new/candidate', '--preparation-receipt', '/missing/receipt'])

    def test_build_without_checkpoint_never_exports(self):
        args = argparse.Namespace(jobs=1, control='disabled')
        with patch.object(build, 'export_source') as export:
            with self.assertRaisesRegex(RuntimeError, 'full-resource checkpoint'):
                build.run_build(args, checkpoint=None, resource_receipt={})
            export.assert_not_called()

    def test_all_build_roots_checked_before_compilation(self):
        with tempfile.TemporaryDirectory(prefix='prefix-control-build-test-', dir='/private/tmp') as directory:
            root = Path(directory)
            args = argparse.Namespace(export=str(root/'export'), output=str(root/'build'), candidate=str(root/'candidate'))
            self.assertEqual(build.validate_paths(args), [root/'export', root/'build', root/'candidate'])
            (root/'candidate').mkdir()
            with self.assertRaisesRegex(RuntimeError, 'fresh candidate'):
                build.validate_paths(args)

    def test_overlapping_and_relative_build_roots_rejected(self):
        for paths in (('/private/tmp/export', '/private/tmp/export/build', '/private/tmp/candidate'),
                      ('export', '/private/tmp/build', '/private/tmp/candidate')):
            with self.assertRaises(RuntimeError):
                build.validate_paths(argparse.Namespace(export=paths[0], output=paths[1], candidate=paths[2]))

    def test_incomplete_candidate_refused(self):
        with tempfile.TemporaryDirectory(prefix='prefix-control-build-test-', dir='/private/tmp') as directory:
            (Path(directory)/'candidate_manifest.json').write_text('{"schema":"old","status":"PASS"}')
            with self.assertRaisesRegex(RuntimeError, 'wrong candidate'):
                build.validate_candidate(Path(directory))

    def test_actual_source_plan_replaces_controller_once_preserves_every_other_row(self):
        manifest, changed, proof = build.source_plan('hold-prefix')
        parent, parent_changed, _ = self.old.source_plan()
        old = {r['destination']: r for r in parent['sources']}
        new = {r['destination']: r for r in manifest['sources']}
        self.assertEqual(len(manifest['sources']), len(parent['sources'])+1)
        self.assertEqual(set(new)-set(old), {'src/prefix_control_kernel.f90'})
        selected = {r['destination'] for r in parent['sources'] if r['path'] in
                    (build.FLU, build.SPOT, 'src/equation_diagnostic.f90')}
        for destination in set(old)-selected:
            self.assertEqual(new[destination], old[destination])
        self.assertEqual(changed['src/equation_kernel.f90'], parent_changed['src/equation_kernel.f90'])
        self.assertEqual(changed['src/equation_diagnostic.f90'],
                         (build.HERE/'prefix_control_diagnostic.f90').read_bytes())
        self.assertEqual(set(proof), {build.FLU, build.SPOT})


class PreparationReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='prefix-control-build-test-', dir='/private/tmp')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'evidence.json'
        self.path.write_text('{}\n')
        self.row = build.pin(self.path)
        self.manifest = dict(sources=[])
        self.args = argparse.Namespace(control='disabled', export='/new/export', output='/new/build', candidate='/new/candidate')
        self.receipt = dict(schema=build.PREPARATION_SCHEMA, status='PASS_PREPARATION_ONLY', control='disabled',
            source_manifest_sha256=build.sha_bytes(build.json_bytes(self.manifest)),
            source_pins={str(self.path): self.row}, paths=dict(export='/new/export', build='/new/build', candidate='/new/candidate'),
            limits=build.LIMITS, envelopes=build.disk_design(self.manifest)['envelopes'],
            resource_caps=dict(fresh_bytes=10000, source_bytes=2000),
            measured=dict(projected_fresh_bytes=9000, projected_source_bytes=1000, inherited_root_count=162,
                inherited_reserves_retained=True, complete_current_measurement=True),
            resource_report_pin=self.row, authorization_pin=self.row,
            transport_authorized=False, initialization_authorized=False, execution_admitted=False)
        self.plans = patch.object(build, 'source_plan', return_value=(self.manifest, {}, {}))
        self.pins = patch.object(build, 'dependency_pins', return_value={str(self.path): self.row})
        self.plans.start(); self.pins.start()
        self.addCleanup(self.plans.stop); self.addCleanup(self.pins.stop)

    def test_complete_receipt_is_preparation_only(self):
        self.assertEqual(build.validate_preparation_receipt(self.args, self.receipt), self.manifest)

    def test_receipt_exact_fields_limits_and_paths(self):
        for key, value in (('extra', 1), ('control', 'hold-prefix'), ('limits', {}), ('paths', {})):
            bad = copy.deepcopy(self.receipt); bad[key] = value
            with self.assertRaises(RuntimeError):
                build.validate_preparation_receipt(self.args, bad)

    def test_boolean_limits_cannot_equal_integer_limits(self):
        for key in ('threads', 'compilation_jobs', 'future_attempts_authorized'):
            bad = copy.deepcopy(self.receipt); bad['limits'][key] = bool(build.LIMITS[key])
            with self.assertRaisesRegex(RuntimeError, 'mode/limits'):
                build.validate_preparation_receipt(self.args, bad)

    def test_receipt_cannot_admit_transport_or_initialization(self):
        for key in ('transport_authorized', 'initialization_authorized', 'execution_admitted'):
            bad = copy.deepcopy(self.receipt); bad[key] = True
            with self.assertRaisesRegex(RuntimeError, 'cannot grant execution'):
                build.validate_preparation_receipt(self.args, bad)

    def test_resource_cap_equal_or_boolean_refused(self):
        for amount in (True, 9000, 8999, -1):
            bad = copy.deepcopy(self.receipt); bad['resource_caps']['fresh_bytes'] = amount
            with self.assertRaisesRegex(RuntimeError, 'resource cap'):
                build.validate_preparation_receipt(self.args, bad)

    def test_old_scope_or_reserve_omission_refused(self):
        for key, value in (('inherited_root_count', 161), ('inherited_reserves_retained', False),
                           ('complete_current_measurement', False)):
            bad = copy.deepcopy(self.receipt); bad['measured'][key] = value
            with self.assertRaisesRegex(RuntimeError, '162 roots'):
                build.validate_preparation_receipt(self.args, bad)

    def test_changed_source_hash_and_missing_closure_refused(self):
        for key, value in (('source_manifest_sha256', '0'*64), ('source_pins', {})):
            bad = copy.deepcopy(self.receipt); bad[key] = value
            with self.assertRaises(RuntimeError):
                build.validate_preparation_receipt(self.args, bad)

    def test_changed_evidence_refused(self):
        self.path.write_text('{"changed":true}\n')
        with self.assertRaisesRegex(RuntimeError, 'source changed'):
            build.validate_preparation_receipt(self.args, self.receipt)


if __name__ == '__main__':
    unittest.main()
