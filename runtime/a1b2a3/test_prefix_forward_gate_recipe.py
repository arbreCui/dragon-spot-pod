"""Pure candidate source, topology and real-gate placement checks.

These checks never compile, run Fortran, create a runtime, or grant admission.
"""
import contextlib
import copy
import io
import os
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import prefix_forward_gate_recipe as recipe


class GateRecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent_manifest, cls.parent_changed, _ = recipe.parent.s.source_plan(recipe.parent.ON)
        cls.manifest, cls.changed, cls.proof = recipe.source_plan(recipe.ON)
        cls.tools = {name: '/tools/'+name for name in recipe.TOOLS}
        cls.build = '/private/tmp/gate-recipe-readonly-fixture'
        cls.flu = cls.changed[recipe.FLU].decode('ascii')
        cls.diagnostic = cls.changed[recipe.DIAGNOSTIC].decode('ascii')
        cls.kernel = cls.changed[recipe.KERNEL].decode('ascii')

    def test_new_identity_is_unadmitted_and_cannot_reuse_old_mode(self):
        self.assertEqual(self.manifest[recipe.FIELD]['protocol'], recipe.protocol(recipe.ON))
        self.assertEqual(self.manifest[recipe.FIELD]['qualification'], recipe.QUALIFICATION)
        self.assertNotIn('prefix_forward_active_derivation', self.manifest)
        self.assertEqual(self.manifest[recipe.PARENT_FIELD],
                         self.parent_manifest['prefix_forward_active_derivation'])
        for key in ('transport_executed', 'initialization_executed', 'compilation_executed',
                    'execution_admitted', 'physics_qualified', 'native_equivalence_verified',
                    'numeric_equivalence_claimed', 'real_inner_gate_witness_executed'):
            self.assertIs(recipe.QUALIFICATION[key], False)
        for mode in (None, True, 'first-forward-prefix', recipe.parent.ON, 'hold-prefix'):
            with self.subTest(mode=mode), self.assertRaises(RuntimeError):
                recipe.source_plan(mode)

    def test_exactly_three_sources_change_without_adding_native_sources(self):
        self.assertEqual(set(self.proof), set(recipe.SELECTED))
        self.assertEqual(set(self.changed), set(self.parent_changed))
        for name, raw in self.changed.items():
            if name in recipe.SELECTED:
                self.assertNotEqual(raw, self.parent_changed[name], name)
            else:
                self.assertEqual(raw, self.parent_changed[name], name)
        self.assertEqual(len(self.manifest['sources']), 1487)
        self.assertEqual(len({r['path'] for r in self.manifest['sources']}), 1478)
        for before, after in zip(self.parent_manifest['sources'], self.manifest['sources']):
            if before['path'] not in recipe.SELECTED:
                self.assertEqual(before, after)
            else:
                raw = self.changed[after['path']]
                self.assertEqual((after['sha256'], after['size_bytes']),
                                 (recipe.sha_bytes(raw), len(raw)))

    def test_each_actual_derived_source_has_an_exact_parent_inverse(self):
        for name in recipe.SELECTED:
            with self.subTest(name=name):
                self.assertEqual(recipe.reverse_gate(name, self.changed[name]), self.parent_changed[name])
                self.assertEqual(recipe.derive_source(name, self.parent_changed[name]),
                                 (self.changed[name], self.proof[name]))
                self.assertFalse(self.proof[name]['original_gate_expression_changed'])
                self.assertFalse(self.proof[name]['numerical_equivalence_claimed'])

    def test_parent_drift_repeated_instrumentation_or_inverse_tampering_refused(self):
        for name in recipe.SELECTED:
            with self.subTest(name=name):
                for raw in (self.parent_changed[name]+b'\n', self.changed[name]):
                    with self.assertRaises(RuntimeError): recipe.derive_source(name, raw)
                with self.assertRaises(RuntimeError):
                    recipe.reverse_gate(name, self.changed[name]+b'\n')
        for name, raw in ((recipe.FLU, self.changed[recipe.FLU].replace(b'DBLE(EPSINR)', b'5.0D-8')),
                          (recipe.DIAGNOSTIC, self.changed[recipe.DIAGNOSTIC].replace(b'jt==60', b'jt==61')),
                          (recipe.KERNEL, self.changed[recipe.KERNEL].replace(b'jt>60', b'jt>59'))):
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                recipe.reverse_gate(name, raw)

    def test_original_division_and_maximum_are_observed_in_order_not_replaced(self):
        old = self.parent_changed[recipe.FLU].decode('ascii')
        for expression in ('GINN=GINN/FINN', 'EINN=MAX(EINN,GINN)', 'IF(EINN.LT.EPSINR) THEN',
                           'FINN=MAX(FINN,ABS(FLUX(IND,IG,7)))',
                           'GINN=MAX(GINN,ABS(FLUX(IND,IG,6)-FLUX(IND,IG,7)))'):
            self.assertEqual(self.flu.count(expression), old.count(expression), expression)
        self.assertIn('      CALL SPOT_IG_GROUP(IT,JT,IG,GINN,FINN)\n'
                      '      GINN=GINN/FINN\n'
                      '      CALL SPOT_IG_RATIO(IT,JT,IG,GINN)\n', self.flu)
        self.assertNotIn('GINN_UPDATE', self.flu)
        self.assertIn('if(denominator==0.0d0) then', self.diagnostic)
        self.assertIn('if(ieee_is_finite(original_ratio)) then', self.diagnostic)
        self.assertIn('gate_groups==gate_ratios+1', self.diagnostic)

    def test_witness_is_in_the_actual_pass_and_continue_branches(self):
        gate = self.flu.index('      IF(EINN.LT.EPSINR) THEN')
        end = self.flu.index('  270 CONTINUE', gate)
        actual = self.flu[gate:end]
        self.assertEqual(actual.count('CALL SPOT_IG_GATE'), 2)
        self.assertIn('         IINR_STATE=1\n'
            '         CALL SPOT_IG_GATE(IT,JT,IGDEBO,IGDEB,NGRP,MAXINR,\n'
            '     &    IINR_STATE,EINN,DBLE(EPSINR),.TRUE.)\n         GOTO 280\n', actual)
        self.assertIn('      ENDIF\n'
            '      CALL SPOT_IG_GATE(IT,JT,IGDEBO,IGDEB,NGRP,MAXINR,\n'
            '     & IINR_STATE,EINN,DBLE(EPSINR),.FALSE.)\n', actual)
        self.assertLess(self.flu.index('EINR_LAST=EINN'), gate)
        self.assertIn('passed.eqv.(einn<epsilon)', self.diagnostic)
        self.assertIn('state==merge(1,0,passed)', self.diagnostic)

    def test_hooks_use_actual_double_precision_values_and_real_promoted_epsilon(self):
        self.assertEqual(self.flu.count('EINN,DBLE(EPSINR)'), 2)
        self.assertIn('double precision,intent(in) :: einn,epsilon', self.diagnostic)
        self.assertIn('double precision,intent(in) :: delta,denominator', self.diagnostic)
        self.assertIn('double precision,intent(in) :: original_ratio', self.diagnostic)
        self.assertNotIn('5.0d-8', self.diagnostic.lower())
        self.assertNotIn('5.0e-8', self.diagnostic.lower())

    def test_active_entry_freeze_dispatch_and_state_all_cover_sixty(self):
        for old in (recipe.parent.s.ENTRY_CAP, recipe.parent.s.DISPATCH_ASSERT,
                    recipe.parent.s.FREEZE_IF_NEW):
            self.assertNotIn(old, self.flu)
            self.assertEqual(self.flu.count(old.replace('30', '60')), 1)
        self.assertEqual(self.kernel.count('jt>60'), 2)
        self.assertNotIn('jt>30', self.kernel)
        self.assertIn('it/=1.or.jt<1.or.jt>60', self.diagnostic)
        self.assertIn('if(it>1.or.jt>60) then', self.diagnostic)
        self.assertIn('gate_groups==NG-first+1.and.gate_ratios==gate_groups', self.diagnostic)

    def test_scalar_loop_coverage_comes_from_actual_capture_not_only_reduction(self):
        self.assertIn('all(seen(first:NG)).and.all(seen(279:NG))', self.diagnostic)
        self.assertIn('all(seen(279:NG)).and.count(seen(279:NG))==92', self.diagnostic)
        self.assertIn("' loop_solved=',count(seen(279:NG))", self.diagnostic)
        self.assertIn('.not.in_sweep.and.end_count==jt.and.begin_count==jt', self.diagnostic)
        self.assertIn("call require(all(seen(start_group:NG)),'missing active group CAPTURE')", self.diagnostic)

    def test_old_four_snapshots_and_jt30_window_records_are_preserved_without_stop(self):
        checkpoint = 'if(current_it==1.and.any(current_jt==[1,10,20,30])) call full_equation_snapshot()'
        self.assertEqual(self.diagnostic.count(checkpoint), 1)
        start = self.diagnostic.index('    if(current_it==1.and.current_jt==30) then')
        end = self.diagnostic.index('  end subroutine', start)
        window = self.diagnostic[start:end]
        self.assertIn('SPOT_EQUATION_V1 event=WINDOW_END', window)
        self.assertIn('SPOT_PREFIX_FORWARD_V1 event=WINDOW_END', window)
        self.assertIn('window_complete=1 scientific_admitted=0 reason=diagnostic_window_complete', window)
        self.assertNotIn('stop 0', window)
        self.assertIn('if(.not.forward_state%enabled) diagnostics_enabled=.false.', window)
        self.assertEqual(self.diagnostic.count('if(current_jt>30) return'), 2)

    def test_natural_inner_exit_is_preserved_and_separate_from_observation_cap(self):
        self.assertIn(recipe.NEW_NATURAL, self.diagnostic)
        self.assertNotIn('window_stop_was_bypassed', self.diagnostic)
        natural = self.diagnostic[self.diagnostic.index('  subroutine forward_it1_end'):]
        natural = natural[:natural.index('  end subroutine')]
        self.assertLess(natural.index('if(jt<30) then'), natural.index('event=EARLY_NATURAL_END'))
        self.assertLess(natural.index("call inner_gate_stop(it,jt,'natural_inner')"), natural.index('stop 0'))
        self.assertIn("if(jt==60.and..not.passed) then\n      call inner_gate_stop(it,jt,'cap')\n      stop 0", self.diagnostic)
        self.assertIn("' scientific_admitted=',0", self.diagnostic)
        self.assertIn("' window_complete=',merge(1,0,jt==60)", self.diagnostic)
        self.assertIn('(IT.GE.2)) THEN', self.flu)

    def test_nonfinite_observations_cannot_be_silently_relabelled_finite(self):
        self.assertIn('gate_max_relative=-1.0d0', self.diagnostic)
        self.assertIn('gate_relative_arg=0', self.diagnostic)
        self.assertIn('reported_einn=-1.0d0; nonfinite_einn=1', self.diagnostic)
        self.assertIn('gate_nonfinite=gate_nonfinite+1', self.diagnostic)
        self.assertIn("' zero_zero=',gate_zero_zero,' zero_nonzero=',gate_zero_nonzero", self.diagnostic)
        self.assertIn("' nonfinite_ratio=',gate_nonfinite,' nonfinite_einn=',nonfinite_einn", self.diagnostic)
        self.assertIn('whole=ratio(gate_update,gate_flux)', self.diagnostic)
        self.assertIn('if(denominator==0.0d0.and.numerator==0.0d0) value=0.0d0', self.diagnostic)

    def test_scalar_protocol_fields_and_all_trace_caps_are_explicit(self):
        protocol = recipe.protocol(recipe.ON)
        for name in (*recipe.GATE_INTS, *recipe.GATE_REALS, 'branch', *recipe.STOP_INTS, 'reason'):
            self.assertIn("' "+name+"='", self.diagnostic, name)
        self.assertEqual(protocol['scalar_byte_cap'], 128*1024)
        self.assertEqual(protocol['scalar_event_cap'], 64)
        self.assertEqual(protocol['combined_byte_cap'], 4*1024*1024)
        self.assertEqual(protocol['combined_event_cap'], 4096)
        self.assertEqual(self.diagnostic.count('sequence+pf_sequence+gate_sequence>=MAX_EVENTS-1'), 2)
        self.assertEqual(self.diagnostic.count('byte_count+pf_bytes+gate_bytes+len_trim(line)+1+256'), 2)
        self.assertIn('byte_count+pf_bytes+gate_bytes+len_trim(line)+1+512<=MAX_BYTES', self.diagnostic)

    def test_new_fixed_form_and_free_form_lines_fit_compiler_widths(self):
        for _, after in recipe.replacements(recipe.FLU):
            self.assertTrue(all(len(line) <= 72 for line in after.splitlines()))
        for source in (recipe.WITNESS, recipe.WITNESS_STATE, recipe.WRAPPERS, recipe.NEW_NATURAL):
            self.assertTrue(all(len(line) <= 132 for line in source.splitlines()))

    def test_topology_and_all_native_jobs_remain_parent_equivalent(self):
        plan = recipe.plan(self.tools, self.build, self.tools['python'], recipe.ON)
        old = recipe.parent.plan(self.tools, self.build, self.tools['python'], recipe.parent.ON)
        for key in ('topology', 'metadata_jobs', 'compilation_jobs', 'runtime_steps', 'command_counts', 'gc_policy'):
            self.assertEqual(plan[key], old[key], key)
        self.assertNotEqual(plan['source_manifest_sha256'], old['source_manifest_sha256'])
        self.assertEqual(plan['source_manifest_sha256'], recipe.sha_bytes(recipe.canonical(self.manifest)))
        self.assertEqual(plan['command_counts']['complete_range'], [110, 117])
        for key in ('execution_admitted', 'compilation_executed', 'transport_started',
                    'resource_admitted', 'identity_binding_created'):
            self.assertIs(plan[key], False)
        self.assertEqual(plan['limits']['future_transport_wall_cpu_seconds'], 20)
        self.assertEqual(plan['limits']['rss_bytes'], 512*2**20)
        self.assertEqual(plan['limits']['host_seconds'], 300)
        self.assertEqual(plan['limits']['threads'], 1)

    def test_topology_refuses_forged_protocol_qualification_proof_or_source_hash(self):
        changes = (
            lambda m: m.update(prefix_forward_active_derivation=m[recipe.PARENT_FIELD]),
            lambda m: m[recipe.FIELD]['protocol'].update(original_jt30_stop_removed=False),
            lambda m: m[recipe.FIELD]['qualification'].update(execution_admitted=True),
            lambda m: m[recipe.FIELD]['proof'].pop(recipe.KERNEL),
            lambda m: m[recipe.FIELD]['proof'][recipe.FLU].update(inverse_exact_parent=False),
            lambda m: m[recipe.PARENT_FIELD]['protocol'].update(enabled=False),
        )
        for change in changes:
            manifest = copy.deepcopy(self.manifest); change(manifest)
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                recipe.topology(manifest, self.changed, recipe.ON)
        for name in recipe.SELECTED:
            changed = dict(self.changed); changed[name] += b'\n'
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                recipe.topology(self.manifest, changed, recipe.ON)

    def test_disabled_source_closure_is_exact_parent_without_gate_hooks(self):
        manifest, changed, proof = recipe.source_plan()
        old_manifest, old_changed, _ = recipe.parent.s.source_plan('disabled')
        self.assertEqual(changed, old_changed)
        self.assertEqual(manifest['sources'], old_manifest['sources'])
        self.assertEqual(proof, {})
        self.assertFalse(manifest[recipe.FIELD]['protocol']['enabled'])
        self.assertFalse(manifest[recipe.FIELD]['protocol']['original_jt30_stop_removed'])
        self.assertFalse(any(b'SPOT_IG_' in raw for raw in changed.values()))
        recipe.topology(manifest, changed, 'disabled')

    def test_recipe_refuses_relative_paths_or_changed_tool_roles(self):
        for tools, build, python in (
            (self.tools, '../elsewhere', self.tools['python']),
            (self.tools, self.build, '/wrong-python'),
            (dict(self.tools, fc='gfortran'), self.build, self.tools['python']),
        ):
            with self.assertRaises(RuntimeError): recipe.plan(tools, build, python, recipe.ON)

    def test_source_and_plan_never_launch_export_or_write(self):
        original = io.open
        def readonly(path, mode='r', *args, **kwargs):
            self.assertFalse(any(c in mode for c in 'wax+'))
            return original(path, mode, *args, **kwargs)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(io, 'open', side_effect=readonly))
            for obj, name in ((subprocess, 'Popen'), (subprocess, 'run'), (os, 'system'),
                              (os, 'execve'), (Path, 'mkdir'), (Path, 'write_text'), (Path, 'write_bytes')):
                stack.enter_context(mock.patch.object(obj, name, side_effect=AssertionError('source-only recipe')))
            plan = recipe.plan(self.tools, self.build, self.tools['python'], recipe.ON)
            self.assertEqual(plan['status'], recipe.STATUS)
