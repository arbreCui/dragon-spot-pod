"""Independent rational/binary64 arithmetic tests; no solver or subprocess."""
from __future__ import annotations

import copy
from fractions import Fraction as F
import math
import random
import sys
import unittest

import a1b2a3_prefix_roundoff_review as review


def serial(values):
    result = 0.0
    for value in values:
        result = result + value
    return result


def rational_record(value):
    return F(int(value['numerator']), int(value['denominator']))


def group(g=279, **changes):
    value = dict(group=g, jt=20, checked_rows=1536,
        actual_solve_defect_inf=0., control_assembly_gap_inf=0., injection_gap_inf=0.,
        source_formation_gap_inf=0., original_residual_inf=0., control_residual_inf=0.,
        feed_bias_inf=0., original_v1_residual_inf=0., witness_g=0.,
        witness_a=0., witness_q=0., witness_ll_new=0., witness_anchor=0., witness_dx=0.,
        witness_r_control=0., witness_angle=1, witness_height=1)
    value.update(changes)
    return value


def computed_row(q, ll, p, anchor, dx, total):
    """Independent evaluation in the producer's explicit binary64 order."""
    a = q + ll
    original_rhs = a + p
    control_rhs = a + anchor
    ro = original_rhs - dx
    rc = control_rhs - dx
    dp = p - anchor
    gap = (ro - rc) - dp
    old_rhs = q + total
    v1 = old_rhs - dx
    formation = original_rhs - old_rhs
    values = (a, original_rhs, control_rhs, ro, rc, dp, gap, old_rhs, v1, formation)
    if not all(math.isfinite(x) for x in values):
        raise AssertionError('manufactured binary64 arithmetic overflow')
    row = group(original_residual_inf=abs(ro), control_residual_inf=abs(rc),
        feed_bias_inf=abs(dp), original_v1_residual_inf=abs(v1),
        source_formation_gap_inf=abs(formation), witness_g=gap,
        witness_a=a, witness_q=q, witness_ll_new=ll, witness_anchor=anchor,
        witness_dx=dx, witness_r_control=rc)
    return row, abs(F(v1) - F(rc) - F(dp))


class SumIntervalTests(unittest.TestCase):
    def assert_contains_sum(self, terms):
        self.assertTrue(all(math.isfinite(x) and x >= 0 for x in terms))
        measured = serial(terms)
        exact_sum = sum(map(F, terms), F())
        lo, hi = review.sum_interval(measured, len(terms))
        self.assertGreaterEqual(lo, 0)
        self.assertLessEqual(lo, exact_sum)
        self.assertGreaterEqual(hi, exact_sum)
        return lo, hi, exact_sum

    def test_nonexact_decimal_serial_sum_encloses_exact_binary64_terms(self):
        terms = [.1] * 1536
        lo, hi, exact_sum = self.assert_contains_sum(terms)
        self.assertNotEqual(F(serial(terms)), exact_sum)
        self.assertLess(lo, hi)

    def test_large_dynamic_range_includes_terms_lost_by_serial_rounding(self):
        terms = [math.ldexp(1., 900)] + [math.ldexp(1., -900)] * 1535
        lo, hi, exact_sum = self.assert_contains_sum(terms)
        self.assertGreater(exact_sum, F(serial(terms)))

    def test_order_variants_remain_enclosures(self):
        terms = [math.ldexp(1., e) for e in range(-100, 101)]
        for data in (terms, list(reversed(terms)), terms[::2] + terms[1::2]):
            with self.subTest(first=data[0]): self.assert_contains_sum(data)

    def test_subnormal_serial_sum_has_explicit_absolute_error_allowance(self):
        eta = math.nextafter(0., 1.)
        lo, hi, exact_sum = self.assert_contains_sum([eta] * 1536)
        self.assertEqual(F(eta), F(1, 2**1074))
        self.assertEqual(lo, 0)
        self.assertGreater(hi, exact_sum)

    def test_normal_subnormal_boundary_is_enclosed(self):
        self.assert_contains_sum([sys.float_info.min] + [math.nextafter(0., 1.)] * 1535)

    def test_zero_sum_does_not_invent_positive_lower_floor(self):
        lo, hi = review.sum_interval(0., 1536)
        self.assertEqual(lo, 0)
        self.assertGreater(hi, 0)
        self.assertIsNone(review.ratio_upper(F(1), (lo, hi)))

    def test_no_operations_leaves_exact_value(self):
        self.assertEqual(review.sum_interval(.1, 0), (F(.1), F(.1)))

    def test_negative_measured_sum_is_refused(self):
        with self.assertRaises(ValueError): review.sum_interval(-1., 3)

    def test_signed_cancellation_is_outside_nonnegative_sum_assumption(self):
        terms = [float(2**53), 1., -float(2**53)]
        with self.assertRaises(ValueError):
            for term in terms: review.nonnegative(term)
        # A final scalar alone cannot reveal signed cancellation. This explicit
        # counterexample prevents treating the nonnegative formula as universal.
        self.assertEqual(serial(terms), 0.)
        self.assertEqual(sum(map(F, terms), F()), 1)
        self.assertLess(review.sum_interval(serial(terms), len(terms))[1], 1)

    def test_overflowed_measured_sum_is_refused(self):
        with self.assertRaises(ValueError): review.sum_interval(serial([sys.float_info.max] * 2), 2)

    def test_operation_count_contract(self):
        self.assertEqual(review.gamma(0), 0)
        self.assertEqual(review.gamma(2), F(2, 2**53-2))
        for count in (-1, True, 1.5, 1000001):
            with self.subTest(count=count), self.assertRaises(ValueError): review.gamma(count)


class OutwardAndComparisonTests(unittest.TestCase):
    def test_outward_endpoints_never_round_inward(self):
        values = (F(1, 10), F(1, 3), F(1) + F(1, 2**53), F(1) + F(3, 2**54),
                  F(1, 2**1075), F(3, 2**1075), F(2**900) + 1, -F(1, 3))
        for value in values:
            with self.subTest(value=str(value)):
                lo, hi = review.outward(value, -1), review.outward(value, 1)
                self.assertLessEqual(F(lo), value)
                self.assertGreaterEqual(F(hi), value)
                if F(lo) != value: self.assertGreaterEqual(F(math.nextafter(lo, math.inf)), value)
                if F(hi) != value: self.assertLessEqual(F(math.nextafter(hi, -math.inf)), value)

    def test_exactly_representable_endpoint_is_not_needlessly_expanded(self):
        for value in (F(), F(1, 2), F(1, 2**1074), F(2**900)):
            self.assertEqual(review.outward(value, -1), float(value))
            self.assertEqual(review.outward(value, 1), float(value))

    def test_packed_interval_preserves_outer_enclosure(self):
        lo, hi = F(1, 3), F(2, 3)
        packed = review.packed_interval((lo, hi))
        self.assertLessEqual(F(packed['lower']), lo)
        self.assertGreaterEqual(F(packed['upper']), hi)
        for pair in ((F(-1), F(1)), (F(2), F(1))):
            with self.assertRaises(ValueError): review.packed_interval(pair)

    def test_nonfinite_inputs_are_rejected(self):
        for value in (math.inf, -math.inf, math.nan):
            for operation in (lambda x:review.nonnegative(x), lambda x:review.sum_interval(x, 1536),
                              lambda x:review.outward(x, 1)):
                with self.subTest(value=value, operation=operation), self.assertRaises((ValueError, OverflowError)):
                    operation(value)
        with self.assertRaises(ValueError): review.nonnegative(True)

    def test_upper_ratio_uses_denominator_lower_endpoint(self):
        result = review.ratio_upper(F(1), (F(1, 3), F(2)))
        self.assertGreaterEqual(F(result), 3)
        self.assertEqual(result, 3.)

    def test_zero_or_unbounded_relative_denominator_has_no_floor(self):
        for interval in ((F(), F(1)), (F(), F()), (-F(1), F(2))):
            self.assertIsNone(review.ratio_upper(F(1), interval))
            self.assertIsNone(review.ratio_upper(F(), interval))
        self.assertEqual(review.ratio_upper(F(), (F(1), F(2))), 0.)

    def test_overlapping_intervals_do_not_claim_a_direction(self):
        self.assertEqual(review.separated((F(100), F(110)), (F(105), F(115))), 'UNRESOLVED_BY_INTERVAL')
        self.assertEqual(review.separated((F(100), F(102)), (F(101), F(103))), 'UNRESOLVED_BY_INTERVAL')

    def test_strict_effect_boundary_and_outside_margin(self):
        fraction = F(review.frozen.original.FRACTION)
        a = (F(100), F(100)); edge = a[1] * (1 + fraction)
        self.assertEqual(review.separated(a, (edge, edge)), 'UNRESOLVED_BY_INTERVAL')
        self.assertEqual(review.separated(a, (edge + F(1, 100), edge + F(1, 100))), 'INCREASE')
        lower_edge = a[0] - fraction * a[1]
        self.assertEqual(review.separated(a, (lower_edge, lower_edge)), 'UNRESOLVED_BY_INTERVAL')
        self.assertEqual(review.separated(a, (lower_edge - F(1, 100), lower_edge - F(1, 100))), 'DECREASE')

    def test_wide_baseline_uses_upper_scale_not_favorable_lower_scale(self):
        a = (F(100), F(200)); b = (F(98), F(99))
        self.assertEqual(review.separated(a, b), 'UNRESOLVED_BY_INTERVAL')

    def test_inflation_can_remove_evidence_but_does_not_create_it(self):
        a, b = (F(100), F(100)), (F(90), F(90))
        self.assertEqual(review.separated(a, b), 'DECREASE')
        self.assertEqual(review.separated(review.inflate(a, F(20)), review.inflate(b, F(20))),
                         'UNRESOLVED_BY_INTERVAL')
        self.assertEqual(review.inflate((F(1), F(2)), F(5)), (F(), F(7)))
        with self.assertRaises(ValueError): review.inflate(a, -F(1))


class BlockBudgetTests(unittest.TestCase):
    def test_all_groups_and_all_rows_are_mandatory(self):
        rows = [group(g) for g in range(279, 371)]
        review.block_budgets(rows)
        for modified in (rows[:-1], rows[1:], rows + [copy.deepcopy(rows[-1])], list(reversed(rows))):
            with self.assertRaises(ValueError): review.block_budgets(modified)
        for count in (1535, 1537, 1536., True):
            modified = copy.deepcopy(rows); modified[0]['checked_rows'] = count
            with self.subTest(count=count), self.assertRaises(ValueError): review.block_budgets(modified)

    def test_duplicate_group_cannot_hide_missing_group(self):
        rows = [group(g) for g in range(279, 371)]; rows[1]['group'] = 279
        with self.assertRaises(ValueError): review.block_budgets(rows)

    def test_l1_error_budget_multiplies_every_group_maximum_by_all_rows(self):
        rows = [group(g, actual_solve_defect_inf=float(g-278)) for g in range(279, 371)]
        budget = review.block_budgets(rows)
        expected = F(1536) * sum((F(g-278) for g in range(279, 371)), F())
        self.assertEqual(budget['proxy']['inf'], 92)
        self.assertEqual(budget['proxy']['L1'], expected)
        self.assertGreater(budget['proxy']['L1'], sum((F(g-278) for g in range(279, 371)), F()))
        identities = [review.row_identity_bound(row) for row in rows]
        self.assertEqual(budget['identity']['L1'], F(1536) * sum(identities, F()))

    def test_block_aggregation_is_rational_and_does_not_re_round_group_sums(self):
        rows = [dict(control_residual_inf=.1, control_residual_L1=serial([.1]*1536), checked_rows=1536),
                dict(control_residual_inf=.2, control_residual_L1=serial([.2]*1536), checked_rows=1536)]
        norms = review.norm_intervals(rows, 'control_residual')
        exact_sum = F(1536) * (F(.1)+F(.2))
        self.assertEqual(norms['inf'], (F(.2), F(.2)))
        self.assertLessEqual(norms['L1'][0], exact_sum)
        self.assertGreaterEqual(norms['L1'][1], exact_sum)
        separate = [review.sum_interval(row['control_residual_L1'], 1536) for row in rows]
        self.assertEqual(norms['L1'], tuple(sum((pair[i] for pair in separate), F()) for i in (0,1)))

    def test_empty_norm_block_and_nonfinite_maxima_are_refused(self):
        with self.assertRaises(ValueError): review.norm_intervals([], 'control_residual')
        for value in (math.inf, math.nan, -1.):
            with self.assertRaises(ValueError):
                review.norm_intervals([dict(control_residual_inf=value, control_residual_L1=1., checked_rows=1536)], 'control_residual')

    def test_engineering_proxy_has_exactly_four_positive_gaps_and_absolute_witness(self):
        row = group(actual_solve_defect_inf=.1, control_assembly_gap_inf=.2,
            injection_gap_inf=.3, source_formation_gap_inf=.4, witness_g=-.5,
            original_residual_inf=1e200)
        expected = sum(map(F, (.1,.2,.3,.4,.5)), F())
        self.assertEqual(review.engineering_proxy(row), expected)


class WitnessAndIdentityTests(unittest.TestCase):
    def test_recorded_a_and_component_exact_references_differ_by_rounding_in_a(self):
        q, ll = float(2**53), 1.
        row = group(witness_q=q, witness_ll_new=ll, witness_a=q+ll,
            witness_anchor=-q, witness_dx=0., witness_r_control=0.)
        result = review.witness_review(row)
        self.assertEqual(rational_record(result['recorded_a_exact_control']), 0)
        self.assertEqual(rational_record(result['component_exact_control']), 1)
        self.assertEqual(rational_record(result['rounding_in_a']), -1)
        self.assertEqual(rational_record(result['actual_minus_recorded_a']), 0)
        self.assertEqual(rational_record(result['actual_minus_components']), -1)
        self.assertIn('not all-row exact replay', result['scope'])

    def test_later_addition_cancellation_can_differ_from_both_exact_references(self):
        a, anchor, dx = float(2**53), 1., float(2**53)
        actual = (a+anchor)-dx
        result = review.witness_review(group(witness_a=a, witness_q=a, witness_anchor=anchor,
            witness_dx=dx, witness_r_control=actual))
        self.assertEqual(rational_record(result['recorded_a_exact_control']), 1)
        self.assertEqual(rational_record(result['component_exact_control']), 1)
        self.assertEqual(rational_record(result['actual_minus_recorded_a']), -1)

    def test_witness_zero_control_relative_error_stays_none(self):
        result = review.witness_review(group(actual_solve_defect_inf=1., control_residual_inf=0.))
        self.assertIsNone(result['error_proxy_over_control'])
        self.assertEqual(result['control_residual_inf'], 0.)

    def test_witness_nonfinite_inputs_do_not_produce_a_certificate(self):
        for name in ('witness_g','witness_a','witness_q','witness_ll_new','witness_anchor','witness_dx','witness_r_control'):
            for value in (math.inf, math.nan):
                with self.subTest(name=name,value=value), self.assertRaises((ValueError,OverflowError)):
                    review.witness_review(group(**{name:value}))

    def test_identity_encloses_exact_computed_scalar_identity_for_binary64_rows(self):
        cases = [(2.,3.,5.,4.,8.,8.),
                 (float(2**53),1.,1.,-float(2**53),1.,float(2**53)),
                 (.1,.2,.3,.4,.6,.5),
                 (1e100,-1e100,3.,1.,2.,-1e100),
                 (sys.float_info.min,math.nextafter(0.,1.),math.nextafter(0.,1.),0.,sys.float_info.min,0.)]
        rng=random.Random(729)
        for _ in range(128):
            scale=math.ldexp(1.,rng.randrange(-450,451))
            cases.append(tuple(float(rng.uniform(-2,2)*scale) for _ in range(6)))
        nonzero=0
        for values in cases:
            row, exact_identity=computed_row(*values)
            bound=review.row_identity_bound(row)
            with self.subTest(values=values): self.assertLessEqual(exact_identity,bound)
            nonzero += exact_identity > 0
        self.assertGreater(nonzero,100)

    def test_identity_formation_bridge_is_necessary_for_v1_comparison(self):
        row, discrepancy=computed_row(2.,3.,5.,4.,8.,20.)
        self.assertGreater(discrepancy,0)
        bound=review.row_identity_bound(row)
        without_formation=review.row_identity_bound(dict(row,source_formation_gap_inf=0.))
        self.assertLessEqual(discrepancy,bound)
        self.assertGreater(discrepancy,without_formation)

    def test_identity_bound_is_not_the_unqualified_engineering_proxy(self):
        row=group(original_residual_inf=1e200,control_residual_inf=1e200,
                  feed_bias_inf=1e200,original_v1_residual_inf=1e200)
        self.assertEqual(review.engineering_proxy(row),0)
        self.assertGreater(review.row_identity_bound(row),0)


def deny_process(event,args):
    if event.startswith(('subprocess.','os.exec','os.spawn','os.fork','os.posix_spawn')) or event in ('os.system','os.kill','os.killpg'):
        raise RuntimeError('roundoff mathematical regressions forbid process operations')


if __name__=='__main__':
    sys.addaudithook(deny_process)
    unittest.main()
