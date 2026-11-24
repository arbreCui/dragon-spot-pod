"""Pure gate/parent comparisons; no process, native work, or publication."""
from __future__ import annotations

import copy
import io
import math
import unittest
from unittest import mock

import a1b2a3_gate_plan_checks as checks
import a1b2a3_gate_readback as gate
import test_a1b2a3_gate_readback as gate_fixture
import test_a1b2a3_prefix_forward_readback as pair_fixture


def clone(value):
    return copy.deepcopy(value)


def early_prefix(parent, jt):
    rows = clone([x for x in parent if x[1]['jt'] <= jt])
    sequence = sum(marker == gate.old.PREFIX for marker, _ in rows) + 1
    rows.append([gate.old.PREFIX, dict(event='EARLY_NATURAL_END', seq=sequence,
        it=1, jt=jt, window_complete=0, scientific_admitted=0,
        reason='natural_IT1_exit')])
    return rows


class OrderedParentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent = [[p, r] for p, r in pair_fixture.forward_records()]

    def compare(self, candidate, complete=True):
        return checks.compare_parent_records(candidate, self.parent,
                                              original_window_complete=complete)

    def test_full_window_is_all_3138_ordered_records(self):
        got = self.compare(clone(self.parent))
        self.assertEqual(len(self.parent), 3138)
        self.assertEqual(got['status'], 'EXACT_COMPLETE_PARENT_MATCH')
        self.assertTrue(got['matched'] and got['full_parent_window_compared'])
        self.assertEqual((got['compared_records'], got['parent_records']), (3138, 3138))
        self.assertFalse(got['physical_equivalence_claimed'])

    def test_one_ulp_and_negative_zero_are_not_tolerance_comparisons(self):
        for signed_zero in (False, True):
            rows = clone(self.parent)
            for _, row in rows:
                keys = [k for k, v in row.items() if type(v) is float and
                        (v == 0.0 if signed_zero else v > 0.0)]
                if keys:
                    key = keys[0]
                    row[key] = -0.0 if signed_zero else math.nextafter(row[key], math.inf)
                    break
            else:
                self.fail('manufactured reference lacks the requested float')
            with self.subTest(signed_zero=signed_zero):
                self.assertFalse(self.compare(rows)['matched'])

    def test_missing_reordered_field_and_sequence_drift_fail(self):
        for changed in ('missing-record', 'reordered', 'missing-field', 'seq'):
            rows = clone(self.parent)
            if changed == 'missing-record':
                rows.pop(3)
            elif changed == 'reordered':
                rows[3], rows[4] = rows[4], rows[3]
            elif changed == 'missing-field':
                rows[0][1].pop('event')
            else:
                rows[0][1]['seq'] += 1
            with self.subTest(changed=changed):
                self.assertFalse(self.compare(rows)['matched'])

    def test_natural_before_30_compares_only_observed_prefix(self):
        for jt in (1, 29):
            rows = early_prefix(self.parent, jt)
            got = self.compare(rows, complete=False)
            with self.subTest(jt=jt):
                self.assertTrue(got['matched'])
                self.assertEqual(got['status'], 'EXACT_OBSERVED_PARENT_PREFIX_MATCH')
                self.assertFalse(got['full_parent_window_compared'] or
                                 got['original_window_complete'])
                self.assertEqual(got['compared_records'], len(rows)-1)
                self.assertEqual(got['early_natural_end']['jt'], jt)

    def test_early_natural_end_does_not_excuse_observed_numeric_drift(self):
        rows = early_prefix(self.parent, 1)
        row = next(row for _, row in rows if row['event'] == 'UPDATE')
        row['update_inf'] = math.nextafter(row['update_inf'], math.inf)
        self.assertFalse(self.compare(rows, complete=False)['matched'])

    def test_untagged_partial_window_cannot_claim_complete(self):
        got = self.compare(self.parent[:100])
        self.assertFalse(got['matched'] or got['full_parent_window_compared'])

    def test_ordered_extractor_preserves_parsed_types_and_diagnostic_order(self):
        # Additional scalar witnesses are a separate stream; the old pair stays
        # exactly ordered and is not converted through rounded decimal JSON.
        rows = self.parent[:4]
        raw = pair_fixture.encode(rows)
        extra = pair_fixture.encode([(gate.PREFIX, gate_fixture.gate(1))])
        one = checks.ordered_records(io.BytesIO(raw))
        two = checks.ordered_records(io.BytesIO(b'native banner\n'+raw+extra))
        self.assertEqual(one['records'], two['records'])
        self.assertEqual(one['ordered_float64_record_sha256'],
                         two['ordered_float64_record_sha256'])
        self.assertEqual(one['raw_diagnostic_bytes_sha256'], two['raw_diagnostic_bytes_sha256'])
        self.assertNotEqual(one['log_sha256'], two['log_sha256'])

    def test_early_closure_is_checked_separately_not_skipped_arbitrarily(self):
        for key, bad in (('seq', 999), ('jt', 30), ('scientific_admitted', 1),
                         ('reason', 'cap')):
            rows = early_prefix(self.parent, 1)
            rows[-1][1][key] = bad
            with self.subTest(key=key), self.assertRaises(checks.Refusal):
                self.compare(rows, complete=False)
        rows = early_prefix(self.parent, 1)
        rows.insert(1, clone(rows[-1]))
        with self.assertRaises(checks.Refusal):
            self.compare(rows, complete=False)

    def test_unknown_protocol_and_truncated_diagnostic_are_not_ignored(self):
        raw = pair_fixture.encode(self.parent[:1])
        for bad in (raw[:-1], raw.replace(b'SPOT_EQUATION_V1', b'SPOT_EQUATION_V9'),
                    b'SPOT_INNER_GATE_V9 event=STOP\n'):
            with self.subTest(raw=bad[:50]), self.assertRaises(checks.Refusal):
                checks.ordered_records(io.BytesIO(bad))


def readback(last=60, *, passed=False, complete=True, dirty_at=None):
    rows = [gate_fixture.gate(jt, passed=passed and jt == last)
            for jt in range(1, last+1)]
    if dirty_at is not None:
        rows[dirty_at-1].update(zero_zero=1, nonfinite_ratio=1)
    clean = bool(rows) and dirty_at is None
    stop = dict(event='STOP', seq=last+1, it=1, jt=last, gates=last,
        window_complete=int(last == 60), inner_passed=int(passed), scientific_admitted=0,
        reason='natural_inner' if passed else 'cap') if complete else None
    return dict(schema='SPOT_INNER_GATE_READBACK_V1', gates=rows, terminal=stop,
        original_window_complete=last >= 30,
        original_v1=dict(diagnostic_window_complete=last >= 30),
        gate_window_complete=complete, actual_inner_passed=complete and passed,
        finite_gate_qualified=complete and clean, finite_gate_pass=complete and clean and passed)


def comparison(value, matched=True):
    full = value['original_window_complete']
    return dict(matched=matched, original_window_complete=full,
        full_parent_window_compared=matched and full, physical_equivalence_claimed=False)


class ClassificationTests(unittest.TestCase):
    def classify(self, value, *, authenticated=True, parent=None):
        return checks.classify_gate(value, comparison(value) if parent is None else parent,
                                    native_authenticated=authenticated)

    def test_natural_boundaries_have_separate_three_window_flags(self):
        for jt in (1, 29, 30, 31, 60):
            with self.subTest(jt=jt):
                got = self.classify(readback(jt, passed=True))
                self.assertEqual(got['terminal_class'], 'AUTHENTICATED_FINITE_NATURAL_INNER_PASS')
                self.assertEqual((got['original_window_complete'], got['terminal_witness_complete'],
                                  got['observation_cap_reached']), (jt >= 30, True, jt == 60))
                self.assertEqual((got['completed_sweeps'], got['loop_group_solves']), (jt, jt*92))
                self.assertEqual(got['terminal']['reason'], 'natural_inner')
                self.assertEqual(got['scientific_acceptance'], 'INDETERMINATE')
                self.assertFalse(got['original_problem_convergence_claimed'])

    def test_scalar_log_cannot_authenticate_its_own_natural_pass(self):
        got = self.classify(readback(31, passed=True), authenticated=False)
        self.assertEqual(got['terminal_class'], 'NATIVE_AUTHENTICATION_REQUIRED')
        self.assertFalse(got['native_evidence_authenticated'])
        with self.assertRaises(checks.Refusal):
            self.classify(readback(31, passed=True), authenticated=1)

    def test_cap60_is_not_maxinr_exhaustion_or_a_natural_pass(self):
        got = self.classify(readback())
        self.assertEqual(got['terminal_class'], 'COMPLETE_JT60_INNER_NOT_PASSED')
        self.assertTrue(got['original_window_complete'] and got['terminal_witness_complete'])
        self.assertFalse(got['actual_inner_passed'])
        self.assertEqual(got['terminal']['reason'], 'cap')
        self.assertEqual((got['last_gate']['maxinr'], got['loop_group_solves']), (740, 5520))

    def test_complete_old_window_never_substitutes_for_gate_stop(self):
        for jt in (30, 60):
            got = self.classify(readback(jt, complete=False))
            with self.subTest(jt=jt):
                self.assertEqual(got['terminal_class'], 'RESOURCE_OR_TIME_TRUNCATED_INCOMPLETE')
                self.assertTrue(got['original_window_complete'])
                self.assertFalse(got['terminal_witness_complete'] or got['observation_cap_reached']
                                 or got['finite_gate_qualified'])

    def test_hidden_zero_zero_blocks_finite_qualification_even_if_max_passes(self):
        for dirty_at in (1, 31):
            got = self.classify(readback(31, passed=True, dirty_at=dirty_at))
            with self.subTest(dirty_at=dirty_at):
                self.assertEqual(got['terminal_class'],
                                 'NATURAL_BRANCH_WITH_NONFINITE_DIVISIONS_NOT_QUALIFIED')
                self.assertTrue(got['actual_inner_passed'])
                self.assertFalse(got['finite_gate_qualified'])

    def test_exact_epsilon_equality_continues_original_strict_gate(self):
        value = readback()
        value['gates'][-1].update(einn=gate.REQUESTED_EPS,
            max_group_relative_update=gate.REQUESTED_EPS, update_inf=gate.REQUESTED_EPS,
            whole_active_relative_update=gate.REQUESTED_EPS)
        self.assertEqual(self.classify(value)['terminal_class'], 'COMPLETE_JT60_INNER_NOT_PASSED')
        value['gates'][-1].update(branch='pass', state=1)
        with self.assertRaises(checks.Refusal):
            self.classify(value)

    def test_92_actual_solves_and_original_range_cannot_be_faked(self):
        for key, bad in (('loop_solved', 91), ('groups', 91), ('active_before', 280),
                         ('maxinr', 60), ('epsilon_actual', 5e-8), ('it', 2)):
            value = readback()
            value['gates'][-1][key] = bad
            with self.subTest(key=key), self.assertRaises(checks.Refusal):
                self.classify(value)

    def test_parent_mismatch_prevents_success_classification(self):
        value = readback(31, passed=True)
        got = self.classify(value, parent=comparison(value, matched=False))
        self.assertEqual(got['terminal_class'], 'PROTOCOL_OR_PARENT_COMPARABILITY_FAILED')
        self.assertFalse(got['parent_comparable'])

    def test_parent_complete_summary_cannot_be_reused_for_partial_window(self):
        value = readback(1, passed=True)
        for key in ('original_window_complete', 'full_parent_window_compared'):
            parent = comparison(value)
            parent[key] = True
            with self.subTest(key=key), self.assertRaises(checks.Refusal):
                self.classify(value, parent=parent)

    def test_actual_paired_reader_cap_result_integrates_without_relabeling(self):
        paired = pair_fixture.forward_records()
        value = gate.read_stream(io.BytesIO(pair_fixture.encode(gate_fixture.records(paired=paired))))
        got = self.classify(value, authenticated=False)
        self.assertEqual(got['terminal_class'], 'COMPLETE_JT60_INNER_NOT_PASSED')
        self.assertFalse(got['native_evidence_authenticated'])
        self.assertEqual(got['scientific_acceptance'], 'INDETERMINATE')


class FixedContractTests(unittest.TestCase):
    def test_original_criteria_and_scalar_threshold_are_distinct_fixed_roles(self):
        contract = checks.gate_contract()
        self.assertEqual(checks.science.contract_sha256(), checks.CRITERIA_SHA)
        self.assertEqual(contract['original_criteria_sha256'],
                         '4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349')
        self.assertEqual(contract['reference_roles'], dict(active_parent='comparability only',
            original_equation='unchanged residual criteria baseline'))
        self.assertNotEqual(contract['true_gate']['epsilon_actual'], 5e-8)
        self.assertIsNone(contract['true_gate']['denominator_floor'])
        self.assertFalse(contract['observed_window']['post30_full_group_residuals_available'])
        self.assertEqual(contract['scientific_acceptance'], 'INDETERMINATE')
        self.assertFalse(contract['execution_authorized'])

    def test_original_59_component_suites_remain_declared(self):
        self.assertEqual(checks.TEST_MODULES[:3], ('test_a1b2a3_gate_readback',
            'test_prefix_forward_gate_recipe', 'test_a1b2a3_prefix_forward_criteria'))
        self.assertEqual(len(set(checks.TEST_MODULES)), 6)
        self.assertEqual(checks.TEST_MODULES[-3:], ('test_a1b2a3_gate_plan_resources',
            'test_a1b2a3_gate_plan_checks', 'test_a1b2a3_gate_plan'))
        counts = [unittest.defaultTestLoader.loadTestsFromModule(
            checks.importlib.import_module(name)).countTestCases() for name in checks.TEST_MODULES[:3]]
        self.assertEqual(counts, [19, 19, 21])
        self.assertEqual(sum(counts), 59)

    def test_contract_digest_changes_if_an_observation_limit_changes(self):
        baseline = checks.contract_sha256()
        changed = clone(checks.gate_contract())
        changed['observed_window']['last_inner'] = 61
        with mock.patch.object(checks, 'gate_contract', return_value=changed):
            self.assertNotEqual(checks.contract_sha256(), baseline)


if __name__ == '__main__':
    unittest.main()
