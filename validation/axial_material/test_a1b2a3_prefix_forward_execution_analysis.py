"""Manufactured saved-log integration tests; never start a native process."""
from __future__ import annotations

import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_execution_analysis as m
import test_a1b2a3_prefix_forward_criteria as fixture


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline_records, candidate = fixture.pair_records(zero_prefix=True, loop_scale=.5)
        cls.records = fixture.fixture.forward_records(candidate)
        cls.raw = fixture.fixture.encode(cls.records)
        cls.baseline = fixture.old_fixture.encode(cls.baseline_records)

    def setUp(self):
        budget = globals().get('_BUDGET')
        if budget: budget.check()

    tearDown = setUp

    def analyze(self, candidate=None, baseline=None, **kwargs):
        return m.analyze_streams(io.BytesIO(self.raw if candidate is None else candidate),
            io.BytesIO(self.baseline if baseline is None else baseline),
            expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256, **kwargs)

    def index(self, event, jt=1, group=None, forward=True):
        return fixture.fixture.find(self.records, event, jt=jt, group=group, forward=forward)

    def part(self, event, jt=1, group=None, forward=True, after=False):
        index = self.index(event, jt, group, forward)
        return fixture.fixture.encode(self.records[:index+int(after)])

    def paths(self, directory, *, compression='none', candidate=None, baseline=None):
        candidate = self.raw if candidate is None else candidate
        baseline = self.baseline if baseline is None else baseline
        if compression == 'gzip':
            candidate, baseline = (gzip.compress(item, mtime=0) for item in (candidate, baseline))
        c, b = directory/'candidate', directory/'baseline'
        c.write_bytes(candidate); b.write_bytes(baseline)
        return m.analyze_paths(c, b, candidate_compression=compression,
            candidate_sha256=hashlib.sha256(candidate).hexdigest(), baseline_compression=compression,
            baseline_sha256=hashlib.sha256(baseline).hexdigest(),
            expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256)

    def test_complete_window_uses_exact_frozen_decision_compactly(self):
        result = self.analyze()
        expected = m.criteria.evaluate_stream(io.BytesIO(self.raw), io.BytesIO(self.baseline))
        self.assertEqual(result['comparison'], m._compact_decision(expected))
        self.assertEqual(result['conditional_response'], 'CONDITIONAL_OBSERVED_LOOP_RESIDUAL_REDUCTION')
        self.assertEqual(result['scientific_acceptance'], 'INDETERMINATE')
        self.assertNotIn('group_screens', result['comparison'])
        self.assertEqual([row['jt'] for row in result['comparison']['group_qualification_summary']], [1, 10, 20, 30])
        self.assertLess(len(json.dumps(result).encode()), 512*2**10)
        for key in ('input_identity_verified', 'input_provenance_authenticated',
                    'native_evidence_authenticated', 'execution_authorized',
                    'transport_started_by_analysis', 'original_problem_convergence_claimed'):
            self.assertIs(result[key], False)

    def test_first_prefix_relative_failure_is_preserved_and_not_a_loop_gate(self):
        result = self.analyze(); comparison = result['comparison']
        prefix = comparison['group_qualification_summary'][0]['partitions'][0]
        self.assertEqual(prefix['unqualified_groups']['residual_relative_qualified'], list(range(1, 279)))
        self.assertEqual(prefix['unqualified_groups']['fixed_scale_error_qualified'], [])
        self.assertEqual(comparison['first_prefix']['status'], 'FIXED_SCALE_ADVANCE_OBSERVED')
        self.assertEqual(comparison['first_prefix']['residual_relative_role'],
                         'DESCRIPTIVE_NOT_A_GATE_FOR_TARGETED_RESIDUAL_ELIMINATION')

    def test_partial_original_group_preserves_only_completed_dual_checkpoints(self):
        result = self.analyze(self.part('GROUP', 20, 100, forward=False))
        self.assertEqual(result['candidate']['original']['qualified_full_group_checkpoints'], [1, 10])
        forward = result['candidate']['forward']
        self.assertEqual([row['jt'] for row in forward['checkpoints']], [1, 10])
        self.assertEqual(forward['pending']['complete_forward_groups_received'], 99)
        self.assertIsNone(result['comparison'])
        self.assertEqual(result['conditional_response'], 'INDETERMINATE_INCOMPLETE_WINDOW')

    def test_partial_forward_group_cannot_qualify_current_original_checkpoint(self):
        result = self.analyze(self.part('GROUP', 20, 100))
        pending = result['candidate']['forward']['pending']
        self.assertEqual(pending['forward_pair_pending'], 'GROUP')
        self.assertEqual(pending['complete_forward_groups_received'], 99)
        self.assertEqual(result['candidate']['original']['pending']['groups_received'], 100)
        self.assertEqual(result['candidate']['original']['qualified_full_group_checkpoints'], [1, 10])

    def test_all_groups_without_end_are_not_checkpoint(self):
        result = self.analyze(self.part('END', 20, forward=False))
        self.assertEqual(result['candidate']['forward']['pending']['complete_forward_groups_received'], 370)
        self.assertEqual(result['candidate']['forward']['pending']['complete_forward_blocks_received'], 3)
        self.assertEqual([row['jt'] for row in result['candidate']['forward']['checkpoints']], [1, 10])

    def test_missing_or_truncated_forward_window_cannot_qualify_comparison(self):
        for raw in (self.part('WINDOW_END', 30), self.raw[:-1]):
            with self.subTest(length=len(raw)):
                result = self.analyze(raw)
                self.assertEqual([row['jt'] for row in result['candidate']['forward']['checkpoints']], [1, 10, 20, 30])
                self.assertIsNone(result['comparison'])
                self.assertFalse(result['candidate']['diagnostic_window_complete'])
        self.assertTrue(result['candidate']['trailing_partial_diagnostic'])
        self.assertEqual(result['candidate']['log_sha256'], hashlib.sha256(self.raw[:-1]).hexdigest())

    def test_missing_original_window_preserves_four_end_observations_only(self):
        result = self.analyze(self.part('WINDOW_END', 30, forward=False))
        self.assertFalse(result['candidate']['original']['diagnostic_window_complete'])
        self.assertIsNone(result['comparison'])
        self.assertEqual(result['original_equation_observations']['candidate']['qualified_checkpoints'], [1, 10, 20, 30])

    def test_empty_or_no_candidate_data_is_indeterminate(self):
        for raw in (b'', b'no native start\n'):
            result = self.analyze(raw)
            self.assertEqual(result['candidate']['original']['events'], 0)
            self.assertEqual(result['candidate']['forward']['checkpoints'], [])
            self.assertIsNone(result['comparison'])
            self.assertTrue(result['baseline']['diagnostic_window_complete'])

    def test_partial_first_record_never_establishes_native_observation(self):
        result = self.analyze(b'SPOT_EQUATION_V1 event=BEGIN seq=')
        self.assertEqual(result['candidate']['original']['events'], 0)
        self.assertTrue(result['candidate']['trailing_partial_diagnostic'])
        self.assertIsNone(result['native_exit_code'])

    def test_early_natural_end_after_valid_end_is_observation_only(self):
        raw = self.part('END', 10, forward=False, after=True)
        seq = sum(line.startswith(m.rb.PREFIX.encode()) for line in raw.splitlines())+1
        raw += (f'{m.rb.PREFIX} event=EARLY_NATURAL_END seq={seq} it=1 jt=10 '
                'window_complete=0 scientific_admitted=0 reason=natural_IT1_exit\n').encode()
        result = self.analyze(raw)
        self.assertEqual([row['jt'] for row in result['candidate']['forward']['checkpoints']], [1, 10])
        self.assertEqual(result['candidate']['forward']['early_natural_end']['jt'], 10)
        self.assertEqual(result['conditional_response'], 'INDETERMINATE_INCOMPLETE_WINDOW')

    def test_early_inside_checkpoint_or_after_jt30_is_refused(self):
        for event, jt, group, forward in (('GROUP', 10, 3, True), ('END', 30, None, False)):
            raw = self.part(event, jt, group, forward, after=True)
            seq = sum(line.startswith(m.rb.PREFIX.encode()) for line in raw.splitlines())+1
            raw += (f'{m.rb.PREFIX} event=EARLY_NATURAL_END seq={seq} it=1 jt={jt} '
                    'window_complete=0 scientific_admitted=0 reason=natural_IT1_exit\n').encode()
            with self.subTest(jt=jt), self.assertRaises(m.rb.Refusal): self.analyze(raw)

    def test_incomplete_baseline_never_qualifies_candidate(self):
        result = self.analyze(baseline=fixture.old_fixture.encode(self.baseline_records[:-1]))
        self.assertIn('baseline_complete_diagnostic_window', result['missing_requirements'])
        self.assertIsNone(result['comparison'])

    def test_native_claims_never_upgrade_baseline_unknown_exit(self):
        claims = dict(original=dict(status='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY', native_exit_code=None,
            native_exit_code_known=False), current=dict(status='PASS', native_exit_code=0,
            native_exit_code_known=True, native_evidence_authenticated=True))
        result = self.analyze(execution_receipts=claims)
        self.assertEqual(result['supplied_execution_receipts'], claims)
        claims['original']['native_exit_code'] = 0
        self.assertIsNone(result['supplied_execution_receipts']['original']['native_exit_code'])
        self.assertFalse(result['native_exit_code_known'])
        self.assertFalse(result['native_evidence_authenticated'])
        self.assertEqual(result['receipt_authentication'], 'UNAUTHENTICATED_EXTERNAL_CLAIMS')

    def test_contract_must_match_literal_and_current_frozen_contract_before_read(self):
        with self.assertRaisesRegex(m.rb.Refusal, 'frozen first-forward'):
            m.analyze_streams(None, None, expected_contract_sha256='0'*64)
        with patch.object(m.criteria, 'contract_sha256', return_value='0'*64), self.assertRaises(m.rb.Refusal):
            m.analyze_streams(None, None, expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256)

    def test_invalid_complete_forward_record_is_hard_failure_not_partial(self):
        for field, value in (('actual_solve_defect_inf', .1), ('rows', 1535), ('first_forward', 1)):
            records = copy.deepcopy(self.records)
            records[self.index('GROUP', 20, 279)][1][field] = value
            with self.subTest(field=field), self.assertRaises(m.rb.Refusal):
                self.analyze(fixture.fixture.encode(records))

    def test_missing_pair_or_stages_and_corrupt_original_not_downgraded(self):
        for event, jt, group, forward in (('GROUP', 20, 279, True), ('STAGE', 1, None, True),
                                         ('END', 10, None, False)):
            records = copy.deepcopy(self.records)
            del records[self.index(event, jt, group, forward)]
            with self.subTest(event=event), self.assertRaises(m.rb.Refusal):
                self.analyze(fixture.fixture.encode(records))

    def test_error_trace_and_wrong_version_are_hard_failures(self):
        for line in ('SPOT_PREFIX_FORWARD_V1 event=ERROR seq=1 it=1 jt=1 reason=bad\n',
            'SPOT_EQUATION_V1 event=TRACE_LIMIT seq=1 it=1 jt=1 reason=output_limit\n',
            'SPOT_PREFIX_FORWARD_V2 event=STAGE seq=1 it=1 jt=1 stage=1\n'):
            with self.subTest(line=line), self.assertRaises(m.rb.Refusal): self.analyze(line.encode())

    def test_prefix_intervention_in_baseline_is_refused(self):
        with self.assertRaisesRegex(m.rb.Refusal, 'baseline contains'): self.analyze(baseline=self.raw)

    def test_records_after_window_or_early_closure_refused(self):
        with self.assertRaises(m.rb.Refusal): self.analyze(self.raw+self.part('BEGIN', after=True, forward=False))

    def test_nonfinite_nonjson_and_oversized_receipts_are_refused(self):
        for claims in ({'bad': float('nan')}, {'bad': object()}, {'big': 'x'*(m.MAX_RECEIPT_BYTES+1)}, []):
            with self.subTest(kind=type(claims)), self.assertRaises(m.rb.Refusal):
                self.analyze(execution_receipts=claims)

    def test_raw_and_gzip_identity_bound_reading_same_decision(self):
        for compression in ('none', 'gzip'):
            with tempfile.TemporaryDirectory() as temp:
                result = self.paths(Path(temp).resolve(), compression=compression)
                self.assertTrue(result['input_identity_verified'])
                self.assertFalse(result['input_provenance_authenticated'])
                self.assertEqual(result['candidate']['log_sha256'], hashlib.sha256(self.raw).hexdigest())
                self.assertEqual(result['baseline']['log_sha256'], hashlib.sha256(self.baseline).hexdigest())
                self.assertEqual(result['conditional_response'], 'CONDITIONAL_OBSERVED_LOOP_RESIDUAL_REDUCTION')

    def test_hash_symlink_and_hardlink_refused_by_reused_identity_reader(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve(); path = directory/'input'; alias = directory/'alias'
            path.write_bytes(self.raw); alias.symlink_to(path)
            for target, sha in ((path, '0'*64), (alias, hashlib.sha256(self.raw).hexdigest())):
                with self.subTest(target=target), self.assertRaises(m.rb.Refusal):
                    m._read_path(target, compression='none', expected_sha256=sha, consume=lambda s: None, check=lambda: None)
            alias.unlink(); os.link(path, alias)
            with self.assertRaisesRegex(m.rb.Refusal, 'single regular'):
                m._read_path(path, compression='none', expected_sha256=hashlib.sha256(self.raw).hexdigest(),
                    consume=lambda s: None, check=lambda: None)

    def test_incomplete_gzip_is_not_valid_partial_log(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()/'bad'; raw = gzip.compress(self.raw, mtime=0)[:-7]; path.write_bytes(raw)
            with self.assertRaisesRegex(m.rb.Refusal, 'incomplete gzip'):
                m._read_path(path, compression='gzip', expected_sha256=hashlib.sha256(raw).hexdigest(),
                    consume=lambda s: m._scan(s, forward=True, check=lambda: None), check=lambda: None)

    def test_file_changed_during_consumption_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()/'input'; path.write_bytes(self.raw)
            def consume(stream):
                result = m._scan(stream, forward=True, check=lambda: None)
                with path.open('ab') as target: target.write(b'changed\n')
                return result
            with self.assertRaisesRegex(m.rb.Refusal, 'changed during read'):
                m._read_path(path, compression='none', expected_sha256=hashlib.sha256(self.raw).hexdigest(),
                    consume=consume, check=lambda: None)

    def test_empty_text_stream_is_not_binary_evidence(self):
        with self.assertRaisesRegex(m.rb.Refusal, 'binary'):
            m.analyze_streams(io.StringIO(''), io.BytesIO(self.baseline), expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256)

    def test_partial_record_can_only_be_terminal(self):
        class BrokenStream:
            def __init__(self): self.lines = iter([b'SPOT_EQUATION_V1 event=', b'BEGIN\n', b''])
            def readline(self, limit): return next(self.lines)
        with self.assertRaisesRegex(m.rb.Refusal, 'data after partial'):
            m.analyze_streams(BrokenStream(), io.BytesIO(self.baseline), expected_contract_sha256=m.EXPECTED_CONTRACT_SHA256)

    def test_stream_caps_and_budget_callback_remain_enforced(self):
        for name in ('MAX_LOG_BYTES', 'MAX_STREAM_BYTES', 'MAX_LINE_BYTES', 'MAX_EVENTS'):
            with self.subTest(name=name), patch.object(m.rb, name, 3), self.assertRaises(m.rb.Refusal): self.analyze()
        calls = []; self.analyze(check=lambda: calls.append(None)); self.assertGreater(len(calls), 3000)
        def stop(): raise TimeoutError('budget')
        with self.assertRaises(TimeoutError): self.analyze(check=stop)


if __name__ == '__main__':
    import a1b2a3_offline_operator_audit as budget_module
    budget_module.install_process_ban()
    if not all(os.environ.get(key) == '1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
            'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')):
        raise RuntimeError('single-thread environment required')
    with budget_module.Budget() as _BUDGET:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(AnalysisTests))
        print(json.dumps(dict(tests_run=result.testsRun, successful=result.wasSuccessful(),
            budget=_BUDGET.facts(), contract_sha256=m.EXPECTED_CONTRACT_SHA256, transport_started=False)))
        sys.exit(0 if result.wasSuccessful() else 1)
