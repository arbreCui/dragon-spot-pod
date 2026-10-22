"""Small synthetic tests only; never calls the complete saved verifier."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'verify-saved-metadata-recovery.py'
if not SOURCE.exists():
    SOURCE = HERE / 'VERIFY_SAVED_METADATA_RECOVERY.py'
spec = importlib.util.spec_from_file_location('saved_metadata_recovery_for_tests', SOURCE)
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='spot-saved-metadata-unit-', dir='/private/tmp')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'synthetic.json'
        self.path.write_bytes(b'{"saved":true}\n')
        self.pin = recovery.pf.stable_pin(self.path)

    def read_fixture(self, pin=None, **kw):
        args = dict(expected_path=self.path, expected_sha=self.pin['sha256'],
                    expected_bytes=self.pin['size_bytes'], limit=64)
        args.update(kw)
        return recovery.bounded_exact_json(self.pin if pin is None else pin, **args)

    def test_small_exact_json(self):
        self.assertEqual(self.read_fixture(), {'saved': True})

    def test_wrong_path_refused(self):
        with self.assertRaises(Exception): self.read_fixture(dict(self.pin, path=str(self.path.parent / 'other')))

    def test_wrong_digest_refused(self):
        with self.assertRaises(Exception): self.read_fixture(dict(self.pin, sha256='0'*64))

    def test_wrong_length_and_bool_refused(self):
        for size in (self.pin['size_bytes']+1, True):
            with self.subTest(size=size), self.assertRaises(Exception):
                self.read_fixture(dict(self.pin, size_bytes=size))

    def test_bound_is_strict(self):
        with self.assertRaises(Exception): self.read_fixture(limit=self.pin['size_bytes'])

    def test_changed_content_refused(self):
        self.path.write_bytes(b'{"saved":null}\n')
        with self.assertRaises(Exception): self.read_fixture()

    def test_symlink_refused(self):
        link = self.path.parent / 'link.json'
        link.symlink_to(self.path.name)
        with self.assertRaises(Exception):
            self.read_fixture(dict(self.pin, path=str(link)), expected_path=link)

    def test_fixed_result_loader_rejects_other_file(self):
        with self.assertRaises(Exception): recovery.exact_result_json(self.pin)

    def test_default_loader_still_refuses_16_mib(self):
        with self.assertRaisesRegex(Exception, 'metadata too large'):
            recovery.pf.read_json(dict(self.pin, size_bytes=16*2**20))

    def test_real_json_above_default_limit_only_specific_loader_accepts(self):
        payload = b'{"saved":true}'
        target_size = 16*2**20+17
        with self.path.open('wb') as stream:
            stream.write(payload)
            remaining = target_size-len(payload)
            while remaining:
                count = min(remaining, 2**20)
                stream.write(b' '*count)
                remaining -= count
        self.pin = recovery.pf.stable_pin(self.path)
        self.assertEqual(self.read_fixture(limit=32*2**20), {'saved': True})
        with self.assertRaisesRegex(Exception, 'metadata too large'):
            recovery.pf.read_json(self.pin)

    def test_compact_diagnostic_keeps_counts_and_partial_markers(self):
        data = dict(status='OBSERVED_PARTIAL_UPSTREAM303', event_count=782,
            completed_upstream303_blocks=34, upstream303_trace_limit_observed=False,
            truncated_final_record=None, omitted_large_rows=['synthetic'])
        compact = recovery.compact_diagnostic_fields(data)
        self.assertEqual(len(compact), 5)
        self.assertEqual(compact['event_count'], 782)
        self.assertEqual(compact['completed_upstream303_blocks'], 34)
        self.assertIsNone(compact['truncated_final_record'])

    def test_verify_ast_has_only_one_read_change_and_no_global_patch(self):
        host_verify, default_read = recovery.host.verify, recovery.pf.read_json
        derived, proof = recovery.derive_saved_verifier()
        self.assertEqual(proof['replacement_count'], 1)
        self.assertTrue(proof['reverse_replacement_restores_original_AST'])
        self.assertIs(recovery.host.verify, host_verify)
        self.assertIs(recovery.pf.read_json, default_read)
        self.assertIs(derived.__globals__['validate_plan'], recovery.host.validate_plan)
        self.assertIs(derived.__globals__['validate_result'], recovery.host.validate_result)
        self.assertIs(derived.__globals__['stage_evidence'], recovery.host.stage_evidence)
        self.assertIs(derived.__globals__['source_review'], recovery.host.source_review)
        self.assertIs(derived.__globals__['_exact_result_json'], recovery.exact_result_json)

    def test_extra_audit_copy_is_charged_and_cannot_pass_at_limit(self):
        fake_resources = SimpleNamespace(full=lambda _: {'snapshot': {'values': dict(
            fresh_reserved_bytes=100, history_reserved_bytes=100, own_source_reserved_bytes=100,
            free_after_reserves_bytes=recovery.pf.CAPS['free_floor_bytes']+1000)}})
        fake_host = SimpleNamespace(make_resources=lambda *_: fake_resources,
                                    FRESH_BUDGET_BYTES=1000, SOURCE_BOUND=1000)
        with patch.object(recovery, 'host', fake_host):
            value = recovery.charged_snapshot({}, {}, 0, 11)
            self.assertEqual(value['charged_values']['fresh_reserved_bytes'], 111)
            self.assertEqual(value['charged_values']['own_source_reserved_bytes'], 111)
            with self.assertRaises(Exception): recovery.charged_snapshot({}, {}, 0, 900)

    def test_process_launch_is_banned(self):
        with self.assertRaisesRegex(AssertionError, 'forbids process'):
            sys.audit('subprocess.Popen', 'not-executed', [], None, None)


if __name__ == '__main__':
    unittest.main(verbosity=2)
