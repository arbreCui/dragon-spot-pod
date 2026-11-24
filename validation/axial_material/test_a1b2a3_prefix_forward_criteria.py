"""Pure fixed-policy and replay tests, using manufactured norm observations."""
from __future__ import annotations

import copy
from fractions import Fraction
import io
import math
import unittest

import a1b2a3_equation_criteria as original
import a1b2a3_prefix_forward_criteria as criteria
import a1b2a3_prefix_forward_readback as rb
import test_a1b2a3_equation_criteria as old_fixture
import test_a1b2a3_prefix_forward_readback as fixture


def pair_records(zero_prefix=False, loop_scale=1.0):
    baseline = old_fixture.synthetic_records()
    candidate = copy.deepcopy(baseline)
    for row in candidate:
        if row['event'] != 'GROUP': continue
        if row['group'] <= 278 and row['jt'] == 1 and zero_prefix:
            row.update(residual_inf=0.0, residual_L1=0.0, initial_scaled_residual=0.0)
        if row['group'] >= 279:
            # This changes synchronous source and residual summaries only.
            # Actual old RHS/solve/update summaries stay exactly unchanged.
            for key in ('residual_inf', 'residual_L1', 'source_change_inf', 'source_change_L1'):
                row[key] *= loop_scale
            row['initial_scaled_residual'] = row['residual_inf']/row['initial_cold_rhs_scale']
    old_fixture.refresh_blocks(candidate)
    return baseline, candidate


def evidence(original_records):
    return criteria.read_stream(io.BytesIO(fixture.encode(fixture.forward_records(original_records))))


def baseline_evidence(records):
    return original.read_stream(io.BytesIO(old_fixture.encode(records)))


class CriteriaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.candidate = pair_records(zero_prefix=True, loop_scale=.5)
        cls.before = baseline_evidence(cls.base)
        cls.after = evidence(cls.candidate)
        cls.result = criteria.evaluate(cls.after, cls.before)

    def test_contract_frozen_fractions_limits_and_no_physical_acceptance(self):
        contract = criteria.contract()
        self.assertEqual(contract['significant_fraction'], .01)
        self.assertEqual(contract['cold_scale_fraction'], .01)
        self.assertIn('5e-8', contract['original_solver_tolerance'])
        contract['cold_scale_fraction'] = 1.0
        self.assertEqual(criteria.contract()['cold_scale_fraction'], .01)
        self.assertEqual(len(criteria.contract_sha256()), 64)
        self.assertEqual(self.result['scientific_acceptance'], 'INDETERMINATE')
        self.assertFalse(self.result['execution_authorized'])
        self.assertFalse(self.result['original_problem_convergence_claimed'])

    def test_first_loop_old_observables_match_despite_new_residual_change(self):
        self.assertEqual(self.result['compatibility']['status'], 'EXACT_OBSERVABLE_SUMMARY_MATCH')
        row = next(r for r in self.result['observations'] if r['jt'] == 1 and r['first'] == 279
                   and r['field'] == 'residual_inf')
        self.assertEqual(row['direction'], 'DECREASE')
        self.assertEqual(row['candidate'], .5*row['baseline'])
        self.assertEqual(self.result['compatibility']['full_rhs_or_solution_vector_equivalence'], 'NOT_OBSERVABLE')

    def test_zero_prefix_uses_explicit_fixed_scale_gate_not_impossible_relative_gate(self):
        first = self.result['first_prefix']
        self.assertEqual(first['status'], 'FIXED_SCALE_ADVANCE_OBSERVED')
        self.assertTrue(first['fixed_scale_small'])
        self.assertTrue(first['fixed_scale_error_qualified'])
        self.assertFalse(first['all_residual_relative_qualified'])
        self.assertNotIn('first_prefix_residual_relative_qualified', self.result['guards'])
        self.assertEqual(self.result['conditional_window_response'], 'CONDITIONAL_OBSERVED_LOOP_RESIDUAL_REDUCTION')
        self.assertEqual(self.result['scientific_acceptance'], 'INDETERMINATE')

    def test_targeted_residual_equals_defect_cannot_pass_relative_but_can_pass_cold_scale(self):
        raw = fixture.forward_records(old_fixture.synthetic_records())
        old = next(r for p, r in raw if p == rb.legacy.PREFIX and r['event'] == 'GROUP' and r['group'] == 1)
        new = next(r for p, r in raw if p == rb.PREFIX and r['event'] == 'GROUP' and r['group'] == 1)
        old['actual_solve_defect_inf'] = old['residual_inf']
        new['actual_solve_defect_inf'] = old['residual_inf']
        screen = criteria._screen(old, new)
        self.assertTrue(screen['signed_identity_norm_triangle_within_roundoff'])
        self.assertFalse(screen['residual_relative_qualified'])
        self.assertTrue(screen['fixed_scale_error_qualified'])

    def test_first_prefix_error_or_residual_over_cold_scale_fails(self):
        raw = fixture.forward_records(old_fixture.synthetic_records())
        old = next(r for p, r in raw if p == rb.legacy.PREFIX and r['event'] == 'GROUP' and r['group'] == 1)
        new = next(r for p, r in raw if p == rb.PREFIX and r['event'] == 'GROUP' and r['group'] == 1)
        # r = -d-e is compatible in magnitude: finite residual and equal defect.
        old.update(residual_inf=.03, actual_solve_defect_inf=.03)
        new.update(original_residual_inf=.03, actual_solve_defect_inf=.03)
        self.assertFalse(criteria._screen(old, new)['fixed_scale_error_qualified'])
        # Residual itself must pass separately, even when a malformed norm set
        # claims a tiny error; the signed-identity envelope also rejects it.
        new['actual_solve_defect_inf'] = 0.0
        self.assertFalse(criteria._screen(old, new)['fixed_scale_error_qualified'])
        candidate = copy.deepcopy(self.candidate)
        for row in candidate:
            if row['event'] == 'GROUP' and row['jt'] == 1 and row['group'] == 1:
                row.update(residual_inf=.03, residual_L1=.03*1536, initial_scaled_residual=.015)
        result = criteria.evaluate(evidence(old_fixture.refresh_blocks(candidate)), self.before)
        self.assertFalse(result['guards']['first_prefix_fixed_scale_small'])
        self.assertEqual(result['conditional_window_response'], 'INDETERMINATE_GUARDS_NOT_SATISFIED')

    def test_zero_loop_residual_keeps_window_indeterminate(self):
        candidate = copy.deepcopy(self.candidate)
        for row in candidate:
            if row['event'] == 'GROUP' and row['group'] == 279:
                row.update(residual_inf=0.0, residual_L1=0.0, initial_scaled_residual=0.0)
        result = criteria.evaluate(evidence(old_fixture.refresh_blocks(candidate)), self.before)
        self.assertFalse(result['guards']['loop_current_residual_relative_qualified'])
        self.assertEqual(result['conditional_window_response'], 'INDETERMINATE_GUARDS_NOT_SATISFIED')

    def test_source_change_not_first_prefix_success_gate(self):
        self.assertTrue(self.result['first_prefix']['synchronous_source_change_is_not_a_success_gate'])
        a, b = pair_records(zero_prefix=True)
        for row in b:
            if row['event'] == 'GROUP' and row['jt'] == 1 and row['group'] <= 278:
                row['source_change_inf'] = 1000.0; row['source_change_L1'] = 1536000.0
        result = criteria.evaluate(evidence(old_fixture.refresh_blocks(b)), baseline_evidence(a))
        self.assertEqual(result['first_prefix']['status'], 'FIXED_SCALE_ADVANCE_OBSERVED')

    def test_current_loop_mixed_screen_and_all_370_groups_retained(self):
        self.assertEqual({jt: len(rows) for jt, rows in self.result['group_screens'].items()},
                         {1: 370, 10: 370, 20: 370, 30: 370})
        self.assertTrue(self.result['guards']['loop_current_residual_relative_qualified'])
        self.assertFalse(self.result['group_screens'][10][0]['current_solve'])
        self.assertIsNone(self.result['group_screens'][10][0]['combined_error_upper'])

    def test_mixed_signed_norm_identity_cannot_be_fabricated_from_norm_subtraction(self):
        raw = fixture.forward_records(old_fixture.synthetic_records())
        old = next(r for p, r in raw if p == rb.legacy.PREFIX and r['event'] == 'GROUP' and r['group'] == 1)
        new = next(r for p, r in raw if p == rb.PREFIX and r['event'] == 'GROUP' and r['group'] == 1)
        self.assertEqual(new['mixed_source_change_inf'], 0)
        self.assertGreater(old['residual_inf'], 0)
        screen = criteria._screen(old, new)
        self.assertFalse(screen['signed_identity_norm_triangle_within_roundoff'])
        self.assertFalse(screen['residual_relative_qualified'])

    def test_physical_and_projection_errors_separately_enter_guard(self):
        raw = fixture.forward_records(old_fixture.synthetic_records())
        old = next(r for p, r in raw if p == rb.legacy.PREFIX and r['event'] == 'GROUP' and r['group'] == 279)
        new = next(r for p, r in raw if p == rb.PREFIX and r['event'] == 'GROUP' and r['group'] == 279)
        self.assertTrue(criteria._screen(old, new)['residual_relative_qualified'])
        for field in ('physical_assembly_gap_inf', 'projection_order_gap_inf', 'mixed_identity_gap_inf'):
            changed = dict(new); changed[field] = .02*old['residual_inf']
            with self.subTest(field=field):
                self.assertFalse(criteria._screen(old, changed)['residual_relative_qualified'])

    def test_identity_envelope_is_unchanged_gamma64_with_mixed_source(self):
        old = old_fixture.group(279, 1)
        new = dict(mixed_source_inf=2.0, mixed_assembly_gap_inf=0.0)
        self.assertEqual(criteria._identity_bound(old, new),
            original._identity_bound(dict(old, old_source_inf=2.0, rhs_assembly_gap_inf=0.0)))

    def test_current_residual_and_near_zero_have_no_new_floor(self):
        raw = fixture.forward_records(old_fixture.synthetic_records())
        old = next(r for p, r in raw if p == rb.legacy.PREFIX and r['event'] == 'GROUP' and r['group'] == 279)
        new = next(r for p, r in raw if p == rb.PREFIX and r['event'] == 'GROUP' and r['group'] == 279)
        for residual in (0.0, 1e-300):
            changed = dict(old, residual_inf=residual)
            numerical = dict(new, actual_solve_defect_inf=1e-290)
            screen = criteria._screen(changed, numerical)
            with self.subTest(residual=residual):
                self.assertFalse(screen['residual_relative_qualified'])
                self.assertTrue(screen['fixed_scale_error_qualified'])

    def test_geometry_zero_scale_and_identity_cannot_pass(self):
        raw = fixture.forward_records(old_fixture.synthetic_records())
        old = next(r for p, r in raw if p == rb.legacy.PREFIX and r['event'] == 'GROUP' and r['group'] == 279)
        new = next(r for p, r in raw if p == rb.PREFIX and r['event'] == 'GROUP' and r['group'] == 279)
        for field, value in (('initial_cold_rhs_scale', 0.0), ('diamond_scaled', 1.0),
                             ('boundary_scaled', 1.0), ('zero_expanded_scale_nonzero_residual', 1)):
            with self.subTest(field=field):
                self.assertFalse(criteria._screen(dict(old, **{field: value}), new)['residual_relative_qualified'])

    def test_cold_scale_and_fixed_q_all_groups_compatibility(self):
        for field in ('initial_cold_rhs_scale', 'fixed_rhs_inf'):
            candidate = copy.deepcopy(self.candidate)
            row = next(r for r in candidate if r['event'] == 'GROUP' and r['jt'] == 1 and r['group'] == 1)
            row[field] = 3.0
            with self.subTest(field=field):
                comparison = criteria._observable_compatibility(self.base, candidate)
                self.assertEqual(comparison['status'], 'OBSERVABLE_SUMMARY_MISMATCH')

    def test_incompatible_cold_scale_cannot_claim_local_advance(self):
        candidate = copy.deepcopy(self.candidate)
        for row in candidate:
            if row['event'] == 'GROUP' and row['group'] == 1:
                row['initial_cold_rhs_scale'] = 3.0
                row['initial_scaled_residual'] = row['residual_inf']/3.0
        result = criteria.evaluate(evidence(old_fixture.refresh_blocks(candidate)), self.before)
        self.assertTrue(result['first_prefix']['fixed_scale_small'])
        self.assertEqual(result['first_prefix']['status'], 'INDETERMINATE_FIRST_PREFIX_ADVANCE')
        self.assertFalse(result['guards']['compatible_observable_summaries'])

    def test_loop_old_rhs_update_and_actual_defect_mismatch(self):
        for field in criteria.LOOP_UNCHANGED:
            candidate = copy.deepcopy(self.candidate)
            row = next(r for r in candidate if r['event'] == 'GROUP' and r['jt'] == 1 and r['group'] == 279)
            row[field] = math.nextafter(row[field], math.inf)
            with self.subTest(field=field):
                self.assertEqual(criteria._observable_compatibility(self.base, candidate)['status'],
                                 'OBSERVABLE_SUMMARY_MISMATCH')
        candidate = copy.deepcopy(self.candidate)
        row = next(r for r in candidate if r['event'] == 'UPDATE' and r['jt'] == 1 and r['first'] == 279)
        row['update_inf'] = .5
        self.assertEqual(criteria._observable_compatibility(self.base, candidate)['status'], 'OBSERVABLE_SUMMARY_MISMATCH')

    def test_criteria_replay_tampered_summary_or_line_rejected(self):
        changed = copy.deepcopy(self.after); changed['readback']['scientific_acceptance'] = 'PASS'
        with self.assertRaises(rb.Refusal): criteria.evaluate(changed, self.before)
        changed = copy.deepcopy(self.after); changed['replay_lines'][-1] = changed['replay_lines'][-1].rstrip('\n')
        with self.assertRaises(rb.Refusal): criteria.evaluate(changed, self.before)
        changed = copy.deepcopy(self.after); changed['readback']['log_sha256'] = 'missing'
        with self.assertRaises(rb.Refusal): criteria.evaluate(changed, self.before)

    def test_missing_baseline_window_refused(self):
        records = self.base[:-1]
        with self.assertRaises(rb.Refusal): criteria.evaluate(self.after, baseline_evidence(records))

    def test_baseline_summary_preserves_qualification_and_unknown_native_status(self):
        summary = criteria.baseline_summary(self.before)
        self.assertEqual(summary['status'], 'SAVED_OBSERVATIONS_REPLAYED')
        self.assertEqual(len(summary['checkpoints']), 4)
        self.assertEqual(summary['checkpoints'][1]['partitions'][0]['frozen_groups'], list(range(1, 279)))
        self.assertFalse(summary['native_success_inferred'])
        self.assertFalse(summary['new_candidate_evidence_present'])
        self.assertEqual(summary['scientific_acceptance'], 'INDETERMINATE')

    def test_baseline_near_zero_is_kept_not_removed(self):
        old = old_fixture.group(1, 1)
        self.assertFalse(criteria._baseline_guard(dict(old, residual_inf=0.0)))
        self.assertFalse(criteria._baseline_guard(dict(old, residual_inf=1e-300, actual_solve_defect_inf=1e-200)))

    def test_fixed_trend_margin_no_fitted_threshold(self):
        self.assertEqual(original._trend([1.0, 1.005], 92)['pairs'][0]['direction'], 'NO_SIGNIFICANT_CHANGE')
        self.assertEqual(original._trend([1.0, .5], 92)['pairs'][0]['direction'], 'DECREASE')
        self.assertEqual(criteria.contract()['original_contract_sha256'], original.contract_sha256())


if __name__ == '__main__':
    unittest.main()
