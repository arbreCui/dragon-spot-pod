"""Meaningful refusal tests for the new admission boundary; no transport."""
import copy
import gzip
import json
import random
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import a1b2a3_upstream276_admission as h


def plan():
    return dict(schema=h.SCHEMA, qualification=copy.deepcopy(h.QUALIFICATION),
        limits=copy.deepcopy(h.LIMITS), bindings_pin=copy.deepcopy(h.BINDINGS_PIN),
        evidence={}, resource_caps=dict(fresh_cap_bytes=2**31, source_cap_bytes=8*2**20),
        authorization_pin=None, future_output=str(h.OUT), admission_kind='DRAFT')


class AdmissionBoundaryTests(unittest.TestCase):
    def test_qualification_cannot_grant_execution_or_science(self):
        for key in ('transport_authorized', 'transport_started', 'execution_admitted',
                    'old_host_verified', 'old_full_history_reproduced', 'scientific_acceptance',
                    'same_host_child_rss_probe_performed', 'execution_claim_created'):
            with self.subTest(key=key):
                p = plan(); p['qualification'][key] = True
                with self.assertRaises(h.r.Refusal): h.validate_shape(p)

    def test_no_silent_time_memory_threads_retry_or_output_expansion(self):
        for key in h.LIMITS:
            with self.subTest(key=key):
                p = plan(); p['limits'][key] += 1
                with self.assertRaises(h.r.Refusal): h.validate_shape(p)

    def test_bool_does_not_equal_integer_limit(self):
        p = plan(); p['limits']['threads'] = True
        with self.assertRaises(h.r.Refusal): h.validate_shape(p)

    def test_fixed_binding_and_future_output_and_no_extra_plan_fields(self):
        for mutate in (lambda p: p['bindings_pin']['identity'].__setitem__(0, 1),
                       lambda p: p.__setitem__('future_output', '/private/tmp/transport'),
                       lambda p: p.__setitem__('run', True),
                       lambda p: p.__setitem__('admission_kind', 'EXECUTE')):
            p = plan(); mutate(p)
            with self.assertRaises(h.r.Refusal): h.validate_shape(p)

    def test_no_old_round_authorization_inheritance(self):
        self.assertEqual(h.resource_caps(None, lambda: None),
                         dict(fresh_cap_bytes=2**31, source_cap_bytes=8*2**20))
        with self.assertRaises(h.r.Refusal):
            h.resource_caps({'path': '/private/tmp/old-authorization.json'}, lambda: None)

    def test_all_resource_gates_required_and_booleans_exact(self):
        def report(gates):
            return dict(gates=gates, implementation_source_inventory_complete=True,
                        pending_expected_source_paths=[])
        gates = dict(fresh=False, source=False, history=True, free=True, output=True)
        self.assertEqual(h.budget_failures(report(gates)),
                         ['fresh', 'source'])
        for gates in ({}, {'fresh': 1}, {'fresh': 'PASS'}, []):
            with self.assertRaises(h.r.Refusal): h.budget_failures(report(gates))
        partial = report(dict(fresh=True, source=True, history=True, free=True, output=True))
        partial['implementation_source_inventory_complete'] = False
        with self.assertRaises(h.r.Refusal): h.budget_failures(partial)

    def test_process_audit_deny_events_and_allow_read(self):
        for event in ('subprocess.Popen', 'os.fork', 'os.exec', 'os.posix_spawn', 'os.system'):
            with self.assertRaises(RuntimeError): h.ban_process(event, ())
        h.ban_process('open', ())

    def test_actual_environment_is_readable_with_process_ban_already_active(self):
        result = h.environment(lambda: None)
        self.assertEqual(result['os_uname'], list(h.os.uname()))
        self.assertEqual(result['machine'], h.os.uname().machine)
        self.assertTrue(result['no_bytecode'])
        self.assertEqual(set(result['threads'].values()), {'1'})

    def test_publication_preserves_int64_and_is_exclusive(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as d, mock.patch.object(h, 'C', Path(d)):
            p = plan(); p['evidence'] = {'timestamp': 1792956354783482916}
            target = Path(d) / 'PLAN.json.gz'
            got = h.publish(target, p, lambda: None)
            self.assertEqual(json.loads(gzip.decompress(target.read_bytes())), p)
            self.assertEqual(got['size_bytes'], target.stat().st_size)
            with self.assertRaises(FileExistsError): h.publish(target, p, lambda: None)

    def test_actual_control_boundary_refuses_before_write(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as d, mock.patch.object(h, 'C', Path(d)):
            (Path(d) / 'existing').write_bytes(b'0' * h.LIMITS['control_bytes'])
            target = Path(d) / 'PLAN.json.gz'
            with self.assertRaises(h.r.Refusal): h.publish(target, plan(), lambda: None)
            self.assertFalse(target.exists())

    def test_compression_level_cannot_underestimate_control_boundary(self):
        rng = random.Random(621)
        p = plan()
        p['evidence'] = {'rows': [str(i % 97) + ''.join(rng.choices('abcdef', k=40))
                                  for i in range(2000)]}
        raw = (json.dumps(p, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
        packed6, packed9 = (gzip.compress(raw, compresslevel=n, mtime=0) for n in (6, 9))
        self.assertGreater(len(packed6), len(packed9))
        with tempfile.TemporaryDirectory(dir='/private/tmp') as d, mock.patch.object(h, 'C', Path(d)):
            (Path(d) / 'existing').write_bytes(b'0' * (h.LIMITS['control_bytes']-len(packed9)-1))
            target = Path(d) / 'PLAN.json.gz'
            with self.assertRaises(h.r.Refusal): h.publish(target, p, lambda: None)
            self.assertFalse(target.exists())

    def test_current_scopes_conflicts_refused_and_history_never_reinterpreted(self):
        p = plan(); pin = copy.deepcopy(h.BINDINGS_PIN); scope = {pin['path']: pin}
        p['evidence'] = dict(candidate_and_inputs={'required_pins': copy.deepcopy(scope)},
            historical_evidence={'required_pins': copy.deepcopy(scope),
                                 'old_pin': {'path': '/private/tmp/missing-history'}},
            admission_source_pins=copy.deepcopy(scope), environment={'python_pin': pin},
            preservation_pin=pin)
        self.assertEqual(h.current_evidence_pins(p), scope)
        p['evidence']['historical_evidence']['required_pins'][pin['path']]['identity'][0] += 1
        with self.assertRaisesRegex(h.r.Refusal, 'conflicting current reference'):
            h.current_evidence_pins(p)

    def test_changed_plan_full_identity_refused_before_science_or_resources(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as d, mock.patch.object(h, 'C', Path(d)):
            target = Path(d) / 'PLAN.json.gz'; target.write_bytes(b'placeholder')
            pin = h.r.stable_current_pin(target); pin['identity'][5] += 1
            with mock.patch.object(h, 'collect', side_effect=AssertionError('must refuse first')):
                with self.assertRaises(h.r.Refusal): h.check_plan(pin, lambda: None)

    def test_draft_filename_cannot_claim_host_admission(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as d, mock.patch.object(h, 'C', Path(d)):
            target = Path(d) / 'DRAFT_PLAN.json.gz'
            p = plan(); p['admission_kind'] = 'READONLY_HOST'
            pin = h.publish(target, p, lambda: None)
            with mock.patch.object(h, 'collect', side_effect=AssertionError('must refuse before collect')):
                with self.assertRaisesRegex(h.r.Refusal, 'filename and admission kind'):
                    h.check_plan(pin, lambda: None)

    def test_real_output_or_symlink_is_not_empty_future_output(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as d:
            target = Path(d) / 'out'; target.mkdir()
            with mock.patch.object(h, 'OUT', target):
                with self.assertRaises(h.r.Refusal): h.absent_outputs()
            target.rmdir(); target.symlink_to(Path(d) / 'missing')
            with mock.patch.object(h, 'OUT', target):
                with self.assertRaises(h.r.Refusal): h.absent_outputs()


if __name__ == '__main__':
    unittest.main()
