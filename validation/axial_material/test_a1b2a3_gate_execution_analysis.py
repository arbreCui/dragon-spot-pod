"""Pure manufactured three-stream replay and read-only historical path checks."""
from __future__ import annotations

import copy
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import a1b2a3_gate_execution_analysis as m
import test_a1b2a3_gate_readback as gates
import test_a1b2a3_prefix_forward_criteria as fixture


def clone(value):
    return copy.deepcopy(value)


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        baseline, candidate = fixture.pair_records(zero_prefix=True, loop_scale=.5)
        cls.baseline = fixture.old_fixture.encode(baseline)
        cls.paired = fixture.fixture.forward_records(candidate)
        cls.parent = fixture.fixture.encode(cls.paired)
        cls.rows = gates.records(paired=cls.paired)
        cls.raw = fixture.fixture.encode(cls.rows)

    def analyze(self, candidate=None, *, baseline=None, parent=None, **kwargs):
        return m.analyze_streams(io.BytesIO(self.raw if candidate is None else candidate),
            io.BytesIO(self.baseline if baseline is None else baseline),
            io.BytesIO(self.parent if parent is None else parent),
            expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256,
            expected_gate_contract_sha256=m.EXPECTED_GATE_CONTRACT_SHA256, **kwargs)

    def natural(self, jt):
        rows = gates.records(jt, passed=True, paired=self.paired)
        # A synthetic parent must have the same observed numerical prefix.
        # Natural closure is separately validated and is not a parent record.
        replacements = {(p, r['seq']): r for p, r in rows
                        if p != m.gate.PREFIX and r['event'] != 'EARLY_NATURAL_END'}
        parent = [[p, clone(replacements.get((p, r['seq']), r))] for p, r in self.paired]
        return rows, fixture.fixture.encode(parent)

    def test_full_cap_retains_original_equation_decision_and_all_370_groups(self):
        value = self.analyze()
        self.assertEqual(value['status'], 'COMPLETE_GATE_OBSERVATIONS_ONLY')
        self.assertEqual(value['conditional_response'], 'CONDITIONAL_OBSERVED_LOOP_RESIDUAL_REDUCTION')
        self.assertEqual(value['gate_decision']['terminal_class'], 'COMPLETE_JT60_INNER_NOT_PASSED')
        self.assertEqual(value['gate_decision']['loop_group_solves'], 5520)
        self.assertTrue(value['parent_comparison']['full_parent_window_compared'])
        self.assertEqual(value['parent_basis']['ordered_records'], 3138)
        self.assertEqual(value['gate_readback']['combined_events'], 3199)
        summaries = value['comparison']['group_qualification_summary']
        self.assertEqual([x['jt'] for x in summaries], [1, 10, 20, 30])
        self.assertTrue(all([p['groups'] for p in x['partitions']] == [278, 92] for x in summaries))
        for key in ('native_evidence_authenticated', 'native_exit_code_known',
                    'input_provenance_authenticated', 'execution_authorized',
                    'transport_started_by_analysis', 'original_problem_convergence_claimed'):
            self.assertIs(value[key], False)
        self.assertIsNone(value['native_exit_code'])
        self.assertEqual(value['scientific_acceptance'], 'INDETERMINATE')
        self.assertLess(len(json.dumps(value).encode()), 2*2**20)

    def test_natural_1_29_30_31_60_keep_three_distinct_window_flags(self):
        for jt in (1, 29, 30, 31, 60):
            rows, parent = self.natural(jt)
            value = self.analyze(fixture.fixture.encode(rows), parent=parent)
            decision = value['gate_decision']
            with self.subTest(jt=jt):
                self.assertEqual(decision['terminal_class'], 'NATIVE_AUTHENTICATION_REQUIRED')
                self.assertEqual((decision['original_window_complete'], decision['terminal_witness_complete'],
                                  decision['observation_cap_reached']), (jt >= 30, True, jt == 60))
                self.assertEqual(decision['terminal']['reason'], 'natural_inner')
                self.assertEqual(value['parent_comparison']['full_parent_window_compared'], jt >= 30)
                self.assertTrue(value['parent_comparison']['matched'])
                if jt < 30:
                    self.assertIsNone(value['comparison'])
                    self.assertIsNotNone(value['parent_comparison']['early_natural_end'])
                self.assertEqual(value['scientific_acceptance'], 'INDETERMINATE')

    def test_old_complete_window_without_gate_stop_is_incomplete(self):
        rows = [row for row in self.rows if row[1]['jt'] <= 30]
        value = self.analyze(fixture.fixture.encode(rows))
        self.assertTrue(value['candidate']['diagnostic_window_complete'])
        self.assertIsNotNone(value['comparison'])
        self.assertEqual(value['status'], 'INDETERMINATE_INCOMPLETE_GATE_WINDOW')
        self.assertFalse(value['gate_decision']['terminal_witness_complete'])
        self.assertEqual(value['gate_decision']['terminal_class'], 'RESOURCE_OR_TIME_TRUNCATED_INCOMPLETE')

    def test_missing_all_gate_rows_is_a_protocol_failure_not_old_window_success(self):
        with self.assertRaises(m.Refusal):
            self.analyze(self.parent)

    def test_zero_zero_hidden_by_finite_max_never_qualifies_natural_pass(self):
        rows, parent = self.natural(31)
        rows[gates.where(rows, jt=31)][1].update(zero_zero=1, nonfinite_ratio=1)
        value = self.analyze(fixture.fixture.encode(rows), parent=parent)
        self.assertTrue(value['gate_decision']['actual_inner_passed'])
        self.assertFalse(value['gate_decision']['finite_gate_qualified'])
        self.assertEqual(value['gate_decision']['terminal_class'],
                         'NATURAL_BRANCH_WITH_NONFINITE_DIVISIONS_NOT_QUALIFIED')

    def test_nonfinite_sentinel_preserved_and_literal_nan_rejected(self):
        rows = clone(self.rows)
        rows[gates.where(rows, jt=60)][1].update(zero_nonzero=1, nonfinite_ratio=1,
                                               nonfinite_einn=1, einn=-1.)
        value = self.analyze(fixture.fixture.encode(rows))
        self.assertFalse(value['gate_decision']['finite_gate_qualified'])
        self.assertEqual(value['gate_decision']['last_gate']['einn'], -1.)
        rows[gates.where(rows, jt=60)][1]['einn'] = float('nan')
        with self.assertRaises(m.Refusal):
            self.analyze(fixture.fixture.encode(rows))

    def test_epsilon_equality_continues_and_false_pass_is_rejected(self):
        rows = clone(self.rows)
        row = rows[gates.where(rows, jt=60)][1]
        row.update(einn=m.gate.REQUESTED_EPS, max_group_relative_update=m.gate.REQUESTED_EPS,
                   update_inf=m.gate.REQUESTED_EPS, whole_active_relative_update=m.gate.REQUESTED_EPS)
        value = self.analyze(fixture.fixture.encode(rows))
        self.assertFalse(value['gate_decision']['actual_inner_passed'])
        row.update(state=1, branch='pass')
        with self.assertRaises(m.Refusal):
            self.analyze(fixture.fixture.encode(rows))

    def test_one_bit_parent_update_difference_cannot_be_called_equivalent(self):
        parent = clone(self.paired)
        for _, row in parent:
            if row['event'] == 'UPDATE' and row['jt'] == 1 and row['max_group_relative_update'] > 0:
                row['max_group_relative_update'] = math.nextafter(row['max_group_relative_update'], math.inf)
        value = self.analyze(parent=fixture.fixture.encode(parent))
        self.assertEqual(value['status'], 'INDETERMINATE_PARENT_COMPARABILITY_FAILED')
        self.assertFalse(value['parent_comparison']['matched'])
        self.assertEqual(value['gate_decision']['terminal_class'], 'PROTOCOL_OR_PARENT_COMPARABILITY_FAILED')

    def test_empty_banner_and_only_eof_fragment_never_imply_execution(self):
        for raw in (b'', b'no native observation\n', b'SPOT_INNER_GATE_V1 event=GATE seq=',
                    b'SPOT_EQUATION_V1 event=BEGIN seq='):
            value = self.analyze(raw)
            with self.subTest(raw=raw):
                self.assertEqual(value['status'], 'INDETERMINATE_INCOMPLETE_GATE_WINDOW')
                self.assertTrue(value['no_complete_candidate_records'])
                self.assertEqual(value['candidate']['original']['events'], 0)
                self.assertFalse(value['parent_comparison']['matched'])
                self.assertFalse(value['gate_decision']['terminal_witness_complete'])
                self.assertEqual(value['candidate']['log_sha256'], hashlib.sha256(raw).hexdigest())
                self.assertFalse(value['native_evidence_authenticated'])

    def test_complete_final_gate_or_stop_without_lf_is_only_a_fragment(self):
        for rows in (self.rows[:-1], self.rows):
            raw = fixture.fixture.encode(rows)[:-1]
            value = self.analyze(raw)
            with self.subTest(last=rows[-1][1]['event']):
                self.assertFalse(value['gate_decision']['terminal_witness_complete'])
                self.assertTrue(value['candidate']['diagnostic_window_complete'])
                self.assertEqual(value['candidate']['log_sha256'], hashlib.sha256(raw).hexdigest())
                fragment = value['partial_terminal']
                observed = bytes.fromhex(fragment['raw_hex'])
                self.assertEqual(raw[fragment['offset_bytes']:], observed)
                self.assertEqual(fragment['sha256'], hashlib.sha256(observed).hexdigest())
                self.assertFalse(fragment['qualifies_as_record'])
                self.assertTrue(value['parent_comparison']['matched'])

    def test_partial_gate_after_original_window_does_not_change_raw_hash(self):
        rows = [row for row in self.rows if row[1]['jt'] <= 30]
        fragment = b'SPOT_INNER_GATE_V1 event=GATE seq=31 it=1'
        raw = fixture.fixture.encode(rows)+fragment
        value = self.analyze(raw)
        self.assertTrue(value['gate_readback']['original_window_complete'])
        self.assertFalse(value['gate_readback']['gate_window_complete'])
        self.assertEqual(value['candidate']['log_bytes'], len(raw))
        self.assertEqual(value['candidate']['log_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(bytes.fromhex(value['partial_terminal']['raw_hex']), fragment)
        self.assertEqual(value['candidate_old_record_basis']['ordered_records'], 3138)

    def test_partial_old_record_retains_only_completed_checkpoints(self):
        for marker in (m.gate.old.PREFIX, m.gate.old.legacy.PREFIX):
            index = next(i for i, (p, r) in enumerate(self.rows) if p == marker and
                         r['event'] == 'GROUP' and r['jt'] == 20 and r['group'] == 11)
            fragment = fixture.fixture.encode([self.rows[index]])[:70]
            raw = fixture.fixture.encode(self.rows[:index])+fragment
            value = self.analyze(raw)
            with self.subTest(marker=marker):
                self.assertEqual(value['candidate']['original']['qualified_full_group_checkpoints'], [1, 10])
                self.assertIsNone(value['comparison'])
                self.assertFalse(value['gate_decision']['original_window_complete'])
                self.assertTrue(value['parent_comparison']['matched'])
                self.assertEqual(value['candidate']['log_sha256'], hashlib.sha256(raw).hexdigest())

    def test_bad_complete_line_and_unknown_protocol_are_hard_failures(self):
        for malformed in (b'SPOT_INNER_GATE_V2 event=GATE\n',
                          b'SPOT_INNER_GATE_V1 event=GATE seq=1 bad=field\n'):
            with self.subTest(raw=malformed), self.assertRaises(m.Refusal):
                self.analyze(malformed+self.raw)

    def test_nonterminal_fragment_is_rejected_without_repair(self):
        class Broken:
            def __init__(self):
                self.parts = iter((b'SPOT_INNER_GATE_V1 event=', b'GATE\n', b''))
            def readline(self, limit):
                return next(self.parts)
        with self.assertRaises(m.Refusal):
            m.analyze_streams(Broken(), io.BytesIO(self.baseline), io.BytesIO(self.parent),
                expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256,
                expected_gate_contract_sha256=m.EXPECTED_GATE_CONTRACT_SHA256)

    def test_parent_requires_full_old_pair_and_no_gate_intervention(self):
        for parent in (self.parent[:-1], fixture.fixture.encode(self.paired[:-1]), self.raw):
            with self.subTest(length=len(parent)), self.assertRaises(m.Refusal):
                self.analyze(parent=parent)

    def test_original_baseline_cannot_be_active_parent_or_gate_candidate(self):
        for raw in (self.parent, self.raw):
            with self.subTest(length=len(raw)), self.assertRaises(m.Refusal):
                self.analyze(baseline=raw)

    def test_unverified_native_receipt_does_not_upgrade_old_unknown_exit(self):
        receipts = dict(original=dict(native_exit_code=None, native_exit_code_known=False),
                        current=dict(native_exit_code=0, native_evidence_authenticated=True))
        value = self.analyze(execution_receipts=receipts)
        self.assertEqual(value['supplied_execution_receipts'], receipts)
        self.assertFalse(value['native_evidence_authenticated'] or value['native_exit_code_known'])
        self.assertIsNone(value['native_exit_code'])
        self.assertFalse(value['gate_decision']['native_evidence_authenticated'])
        receipts['original']['native_exit_code'] = 0
        self.assertIsNone(value['supplied_execution_receipts']['original']['native_exit_code'])

    def test_both_contracts_checked_before_any_input_read(self):
        for old, new in (('0'*64, m.EXPECTED_GATE_CONTRACT_SHA256),
                         (m.EXPECTED_CONTRACT_SHA256, '0'*64)):
            with self.subTest(old=old), self.assertRaises(m.Refusal):
                m.analyze_streams(None, None, None, expected_contract_sha256=old,
                                 expected_gate_contract_sha256=new)

    def test_budget_binary_stream_and_caps_remain_effective(self):
        def stop():
            raise TimeoutError('shared owner work limit')
        with self.assertRaises(TimeoutError):
            self.analyze(check=stop)
        with self.assertRaises(m.Refusal):
            m.analyze_streams(io.StringIO(''), None, None,
                expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256,
                expected_gate_contract_sha256=m.EXPECTED_GATE_CONTRACT_SHA256)
        with mock.patch.object(m.gate.old, 'MAX_LOG_BYTES', 1), self.assertRaises(m.Refusal):
            self.analyze()


class FixedPathTests(unittest.TestCase):
    def test_fixed_reference_validator_rejects_role_or_record_basis_drift(self):
        value = dict(parent_basis=dict(log_sha256=m.PARENT_LOG_SHA256,
            ordered_records=3138, record_counts={m.gate.old.legacy.PREFIX:1643, m.gate.old.PREFIX:1495},
            ordered_float64_record_sha256=m.checks.PARENT_RECORD_SHA,
            raw_diagnostic_bytes_sha256=m.checks.PARENT_RAW_SHA),
            baseline=dict(log_sha256=m.BASELINE_LOG_SHA256))
        m._fixed_references(value)
        for key in value['parent_basis']:
            changed = clone(value)
            changed['parent_basis'][key] = {} if key == 'record_counts' else 0 if key == 'ordered_records' else 'f'*64
            with self.subTest(key=key), self.assertRaises(m.Refusal):
                m._fixed_references(changed)
        value['baseline']['log_sha256'] = m.PARENT_LOG_SHA256
        with self.assertRaises(m.Refusal):
            m._fixed_references(value)

    def test_actual_historical_paths_are_hash_bound_but_cannot_authenticate_empty_run(self):
        root = Path(__file__).resolve().parents[2]
        baseline = root/'validation/artifacts/a1b2a3-equation-test-20261027/axial.log'
        parent = root/'validation/artifacts/a1b2a3-active-test-20261031/axial.log'
        with tempfile.TemporaryDirectory() as folder:
            candidate = Path(folder).resolve()/'empty-candidate'
            candidate.write_bytes(b'')
            value = m.analyze_paths(candidate, baseline, parent,
                candidate_compression='none', candidate_sha256=hashlib.sha256(b'').hexdigest(),
                baseline_compression='none', baseline_sha256=m.BASELINE_LOG_SHA256,
                parent_compression='none', parent_sha256=m.PARENT_LOG_SHA256,
                expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256,
                expected_gate_contract_sha256=m.EXPECTED_GATE_CONTRACT_SHA256)
        self.assertTrue(value['input_identity_verified'] and value['fixed_reference_identities_verified'])
        self.assertEqual(set(value['inputs']), {'candidate', 'baseline', 'parent'})
        self.assertEqual(value['parent_basis']['ordered_float64_record_sha256'], m.checks.PARENT_RECORD_SHA)
        self.assertFalse(value['native_evidence_authenticated'] or value['execution_authorized'])
        self.assertIsNone(value['native_exit_code'])

    def test_gzip_and_storage_hash_failures_keep_retained_reader_semantics(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve()/'saved'
            raw = gzip.compress(b'empty\n', mtime=0)
            path.write_bytes(raw)
            read = lambda stream: stream.read()
            result, identity = m._checked(m.original._read_path, path, compression='gzip',
                expected_sha256=hashlib.sha256(raw).hexdigest(), consume=read, check=lambda: None)
            self.assertEqual(result, b'empty\n')
            self.assertTrue(identity['identity_unchanged'])
            with self.assertRaises(m.Refusal):
                m._checked(m.original._read_path, path, compression='gzip',
                    expected_sha256='0'*64, consume=read, check=lambda: None)
            path.write_bytes(raw[:-4])
            with self.assertRaises(m.Refusal):
                m._checked(m.original._read_path, path, compression='gzip',
                    expected_sha256=hashlib.sha256(raw[:-4]).hexdigest(), consume=read, check=lambda: None)


if __name__ == '__main__':
    unittest.main()
