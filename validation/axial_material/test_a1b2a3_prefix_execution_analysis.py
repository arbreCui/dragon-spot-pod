"""Manufactured saved-log tests only: no native process or transport."""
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

import a1b2a3_prefix_execution_analysis as m
import test_a1b2a3_prefix_control_criteria as fixture


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.old = fixture.manufactured()
        cls.raw = fixture.control_fixture.encode(cls.records)
        cls.baseline = fixture.old_fixture.encode(cls.old)

    def setUp(self):
        budget = globals().get('_BUDGET')
        if budget:
            budget.check()

    tearDown = setUp

    def analyze(self, raw=None, baseline=None, **kwargs):
        return m.analyze_streams(io.BytesIO(self.raw if raw is None else raw),
            io.BytesIO(self.baseline if baseline is None else baseline),
            expected_contract_sha256=m.criteria.contract_sha256(), **kwargs)

    def part(self, event, jt, group=None, *, after=False):
        index = next(i for i, (prefix, row) in enumerate(self.records)
            if prefix == m.rb.PREFIX and row['event'] == event and row['jt'] == jt and
            (group is None or row.get('group') == group))
        return fixture.control_fixture.encode(self.records[:index + int(after)])

    def paths(self, directory, candidate=None, baseline=None, *, compression='none', **kwargs):
        candidate = self.raw if candidate is None else candidate
        baseline = self.baseline if baseline is None else baseline
        if compression == 'gzip':
            candidate, baseline = (gzip.compress(item, mtime=0) for item in (candidate, baseline))
        c, b = directory/'candidate', directory/'baseline'
        c.write_bytes(candidate)
        b.write_bytes(baseline)
        return m.analyze_paths(c, b, candidate_compression=compression,
            candidate_sha256=hashlib.sha256(candidate).hexdigest(), baseline_compression=compression,
            baseline_sha256=hashlib.sha256(baseline).hexdigest(),
            expected_contract_sha256=m.criteria.contract_sha256(), **kwargs)

    def test_complete_window_uses_exact_frozen_decision(self):
        result = self.analyze()
        expected = m.criteria.evaluate_stream(io.BytesIO(self.raw), io.BytesIO(self.baseline))
        self.assertEqual(result['comparison'], expected)
        self.assertEqual(result['conditional_response'], 'CONDITIONAL_FEED_SENSITIVE_OBSERVED_WINDOW')
        self.assertEqual(result['scientific_acceptance'], 'INDETERMINATE')
        self.assertEqual(result['original_equation_observations']['candidate']['mechanism_hint'], 'INDETERMINATE')
        for key in ('input_identity_verified', 'native_evidence_authenticated',
                    'input_provenance_authenticated', 'execution_authorized',
                    'transport_started_by_analysis', 'original_problem_convergence_claimed'):
            self.assertIs(result[key], False)

    def test_partial_control_group_keeps_completed_checkpoints_only(self):
        result = self.analyze(self.part('GROUP', 20, 300))
        self.assertEqual([x['jt'] for x in result['candidate']['control']['checkpoints']], [10, 11])
        self.assertEqual(result['candidate']['control']['pending']['groups_received'], 21)
        self.assertEqual(result['candidate']['original']['qualified_full_group_checkpoints'], [1, 10, 20])
        self.assertIsNone(result['comparison'])
        self.assertEqual(result['conditional_response'], 'INDETERMINATE_INCOMPLETE_WINDOW')

    def test_missing_or_truncated_stop_preserves_complete_groups_without_comparison(self):
        for data in (self.part('STOP', 30), self.raw[:-1]):
            with self.subTest(length=len(data)):
                result = self.analyze(data)
                self.assertEqual([x['jt'] for x in result['candidate']['control']['checkpoints']], [10, 11, 20, 30])
                self.assertFalse(result['candidate']['diagnostic_window_complete'])
                self.assertIsNone(result['comparison'])
        self.assertTrue(result['candidate']['trailing_partial_diagnostic'])
        self.assertEqual(result['candidate']['log_sha256'], hashlib.sha256(self.raw[:-1]).hexdigest())

    def test_missing_original_window_keeps_prior_control_checkpoints(self):
        index = next(i for i, (prefix, row) in enumerate(self.records)
            if prefix == m.rb.legacy.PREFIX and row['event'] == 'WINDOW_END')
        result = self.analyze(fixture.control_fixture.encode(self.records[:index]))
        self.assertIsNone(result['comparison'])
        self.assertFalse(result['candidate']['original']['diagnostic_window_complete'])

    def test_partial_original_group_preserves_preceding_end(self):
        index = next(i for i, (prefix, row) in enumerate(self.records)
            if prefix == m.rb.legacy.PREFIX and row['event'] == 'GROUP' and
            row['jt'] == 20 and row['group'] == 100)
        result = self.analyze(fixture.control_fixture.encode(self.records[:index]))
        self.assertEqual(result['candidate']['original']['qualified_full_group_checkpoints'], [1, 10])
        self.assertEqual(result['candidate']['original']['pending']['groups_received'], 99)

    def test_no_candidate_data_is_indeterminate_not_failure_of_old_result(self):
        result = self.analyze(b'no native start occurred\n')
        self.assertEqual(result['candidate']['original']['qualified_full_group_checkpoints'], [])
        self.assertTrue(result['baseline']['diagnostic_window_complete'])
        self.assertIsNone(result['comparison'])

    def test_incomplete_baseline_never_qualifies_comparison(self):
        result = self.analyze(baseline=fixture.old_fixture.encode(self.old[:-1]))
        self.assertIn('baseline_complete_diagnostic_window', result['missing_requirements'])
        self.assertIsNone(result['comparison'])

    def test_early_stop_is_observation_only(self):
        data = self.part('END', 10, after=True)
        count = sum(1 for line in data.splitlines() if line.startswith(m.rb.PREFIX.encode()))
        data += (f'{m.rb.PREFIX} event=STOP seq={count+1} it=1 jt=10 reason=it1_end\n').encode()
        result = self.analyze(data)
        self.assertEqual(result['candidate']['control']['stop']['reason'], 'it1_end')
        self.assertIsNone(result['comparison'])

    def test_claimed_native_success_never_overwrites_old_unknown_exit(self):
        claims = dict(original=dict(status='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY',
            native_exit_code=None, native_exit_code_known=False),
            current=dict(status='PASS', native_exit_code=0, native_exit_code_known=True,
                         cleanup='RECYCLED', native_evidence_authenticated=True))
        result = self.analyze(execution_receipts=claims)
        self.assertEqual(result['supplied_execution_receipts'], claims)
        claims['original']['native_exit_code'] = 0
        self.assertIsNone(result['supplied_execution_receipts']['original']['native_exit_code'])
        self.assertIsNone(result['native_exit_code'])
        self.assertFalse(result['native_exit_code_known'])
        self.assertFalse(result['native_evidence_authenticated'])
        self.assertEqual(result['receipt_authentication'], 'UNAUTHENTICATED_EXTERNAL_CLAIMS')

    def test_unknown_contract_is_refused_before_read(self):
        with self.assertRaisesRegex(m.rb.Refusal, 'frozen PLAN'):
            m.analyze_streams(None, None, expected_contract_sha256='0'*64)

    def test_nonfinite_oversized_or_nonjson_receipt_claims_refused(self):
        for claims in ({'bad':float('nan')}, {'bad':object()}, {'large':'x'*(m.MAX_RECEIPT_BYTES+1)}, []):
            with self.subTest(kind=type(claims)), self.assertRaises(m.rb.Refusal):
                self.analyze(execution_receipts=claims)

    def test_full_invalid_control_record_is_not_downgraded_to_truncation(self):
        records = copy.deepcopy(self.records)
        fixture.find(records, 'GROUP', 20, 279)['witness_r_control'] += 1
        with self.assertRaises(m.rb.Refusal):
            self.analyze(fixture.control_fixture.encode(records))

    def test_cross_stream_duplicate_mismatch_preserves_frozen_refusal(self):
        records = copy.deepcopy(self.records)
        fixture.find(records, 'GROUP', 20, 279)['actual_solve_defect_inf'] = .1
        with self.assertRaisesRegex(m.rb.Refusal, 'cross-stream metric'):
            self.analyze(fixture.control_fixture.encode(fixture.refresh(records)))

    def test_controlled_baseline_is_refused(self):
        with self.assertRaisesRegex(m.rb.Refusal, 'baseline contains'):
            self.analyze(baseline=self.raw)

    def test_identity_bound_raw_and_gzip_have_same_observations(self):
        for compression in ('none', 'gzip'):
            with tempfile.TemporaryDirectory() as temp:
                result = self.paths(Path(temp).resolve(), compression=compression)
                self.assertTrue(result['input_identity_verified'])
                self.assertFalse(result['input_provenance_authenticated'])
                self.assertEqual(result['candidate']['log_sha256'], hashlib.sha256(self.raw).hexdigest())
                self.assertEqual(result['baseline']['log_sha256'], hashlib.sha256(self.baseline).hexdigest())

    def test_hash_symlink_and_hardlink_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            source = directory/'file'
            source.write_bytes(self.raw)
            alias = directory/'alias'
            alias.symlink_to(source)
            for target, expected in ((source, '0'*64), (alias, hashlib.sha256(self.raw).hexdigest())):
                with self.assertRaises(m.rb.Refusal):
                    m._read_path(target, compression='none', expected_sha256=expected,
                        consume=lambda stream: None, check=lambda: None)
            alias.unlink()
            os.link(source, alias)
            with self.assertRaisesRegex(m.rb.Refusal, 'single regular'):
                m._read_path(source, compression='none', expected_sha256=hashlib.sha256(self.raw).hexdigest(),
                    consume=lambda stream: None, check=lambda: None)

    def test_incomplete_gzip_is_not_a_valid_diagnostic_prefix(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()/'bad'
            data = gzip.compress(self.raw, mtime=0)[:-7]
            path.write_bytes(data)
            with self.assertRaisesRegex(m.rb.Refusal, 'incomplete gzip'):
                m._read_path(path, compression='gzip', expected_sha256=hashlib.sha256(data).hexdigest(),
                    consume=lambda stream: m._scan(stream, control=True, check=lambda: None), check=lambda: None)

    def test_mutation_during_analysis_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()/'input'
            path.write_bytes(self.raw)
            def consume(stream):
                result = m._scan(stream, control=True, check=lambda: None)
                with path.open('ab') as target:
                    target.write(b'changed\n')
                return result
            with self.assertRaisesRegex(m.rb.Refusal, 'changed during read'):
                m._read_path(path, compression='none', expected_sha256=hashlib.sha256(self.raw).hexdigest(),
                    consume=consume, check=lambda: None)

    def test_replacing_path_by_symlink_to_same_inode_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()/'input'
            path.write_bytes(self.raw)
            def consume(stream):
                result = m._scan(stream, control=True, check=lambda: None)
                renamed = path.with_name('renamed')
                path.rename(renamed)
                path.symlink_to(renamed)
                return result
            with self.assertRaisesRegex(m.rb.Refusal, 'became symlink'):
                m._read_path(path, compression='none', expected_sha256=hashlib.sha256(self.raw).hexdigest(),
                    consume=consume, check=lambda: None)

    def test_empty_text_stream_is_not_binary_evidence(self):
        with self.assertRaisesRegex(m.rb.Refusal, 'binary'):
            m.analyze_streams(io.StringIO(''), io.BytesIO(self.baseline),
                expected_contract_sha256=m.criteria.contract_sha256())

    def test_stream_line_event_and_receipt_caps_stay_bounded(self):
        for key, cap in (('MAX_LOG_BYTES', 50), ('MAX_LINE_BYTES', 50),
                         ('MAX_STREAM_BYTES', 100), ('MAX_EVENTS', 2)):
            with self.subTest(key=key), patch.object(m.rb, key, cap), self.assertRaises(m.rb.Refusal):
                self.analyze()

    def test_budget_callback_runs_and_can_stop_before_analysis(self):
        checks = []
        self.analyze(check=lambda: checks.append(None))
        self.assertGreater(len(checks), 1000)
        def stop():
            raise TimeoutError('test budget')
        with self.assertRaises(TimeoutError):
            self.analyze(check=stop)


if __name__ == '__main__':
    import a1b2a3_offline_operator_audit as budget_module
    budget_module.install_process_ban()
    if not all(os.environ.get(key) == '1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
            'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')):
        raise RuntimeError('single-thread environment required')
    with budget_module.Budget() as _BUDGET:
        result = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(AnalysisTests))
        print(json.dumps(dict(tests_run=result.testsRun, successful=result.wasSuccessful(),
            budget=_BUDGET.facts(), contract_sha256=m.criteria.contract_sha256(), transport_started=False)))
        sys.exit(0 if result.wasSuccessful() else 1)
