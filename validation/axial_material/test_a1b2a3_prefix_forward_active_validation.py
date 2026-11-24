"""Pure gates; temporary fixtures inherit the owner's manufactured work root."""
from contextlib import ExitStack, redirect_stderr
from copy import deepcopy
import io
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_active_validation as candidate
from a1b2a3_identity_recertification import Refusal


class ResourceGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='active-resource-')
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.scope = self.directory / 'candidate'
        self.scope.mkdir()

    def write(self, relative, data):
        path = self.directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_new_pool_preserves_all_old_reserves(self):
        values = dict(projected_fresh_bytes=6335070426,
            projected_source_bytes=267910794,
            projected_history_bytes=6400000000,
            projected_free_after_reserves_bytes=9000000000,
            future_output_bytes=40648957, new_output_full_bytes=128 * 2**20,
            v2_added_control_reserve_bytes=2 * 2**20,
            v2_added_backup_reserve_bytes=2**20)
        before = deepcopy(values)
        base = {'root_paths': [f'/preserved/{n}' for n in range(195)],
                'values': deepcopy(values)}
        untouched = deepcopy(base)
        self.write('candidate/axial.log', b'retained log')
        with patch.object(candidate, 'OUT', self.scope), \
             patch.object(candidate.retained, 'tree_bytes', return_value=19), \
             patch.object(candidate.retained.accounting, 'light_usage',
                          return_value={'values': values, 'gates': {'log': True}}) as measure, \
             patch.object(candidate.retained.accounting, 'gates_for',
                          return_value={'fresh': True, 'source': True}) as gates:
            got = candidate.projected(base, unlinked=17,
                filesystem_free=123456789, output_bytes=40648957)
        self.assertEqual(base, untouched)
        self.assertEqual(values, before)
        for field in ('projected_fresh_bytes', 'projected_source_bytes',
                      'projected_history_bytes'):
            self.assertEqual(got['values'][field], before[field] + 480 * 1024)
        self.assertEqual(got['values']['projected_free_after_reserves_bytes'],
                         before['projected_free_after_reserves_bytes'] - 480 * 1024)
        for field in set(before) - {'projected_fresh_bytes', 'projected_source_bytes',
                'projected_history_bytes', 'projected_free_after_reserves_bytes'}:
            self.assertEqual(got['values'][field], before[field])
        self.assertEqual(got['additional_root_count'], 0)
        self.assertEqual(got['source_evidence_pool_bytes'], 491520)
        self.assertEqual(measure.call_args.kwargs['open_unlinked_bytes'], 17)
        self.assertEqual(gates.call_args.args, (got['values'], 'output-present'))
        self.assertNotIn('transport_authorized', got)
        self.assertNotIn('execution_admitted', got)

    def test_pool_counts_every_nonbinary_byte(self):
        external = self.write('implementation.py', b'new source')
        raw = (('generated.f90', b'fixture'), ('ganlib.mod', b'opaque module'),
               ('stdout.log', b'raw stdout'), ('RESULT.json.gz', b'compressed evidence'),
               ('SUPPLEMENT.tar.xz', b'compressed full source and document'))
        for name, data in raw:
            self.write('candidate/' + name, data)
        unconfirmed = self.write('candidate/unknown.o', b'\xcf\xfa\xed\xfe' + b'object')
        confirmed = self.write('candidate/fixture', b'\xcf\xfa\xed\xfe' + b'fixture')
        pin = candidate.runner_module.strict_pin(confirmed)
        got = candidate.pool_usage({confirmed: pin}, root=self.scope,
                                   sources=(external,), unlinked=23)
        expected = len(b'new source') + sum(len(data) for _, data in raw)
        expected += unconfirmed.stat().st_size + 23
        self.assertEqual(got['source_evidence_bytes'], expected)
        self.assertEqual(got['confirmed_binary_bytes'], confirmed.stat().st_size)
        self.assertEqual(got['charged_files'], 7)

    def test_registered_product_tampering_is_rejected(self):
        path = self.write('candidate/fixture', b'\xcf\xfa\xed\xfeoriginal')
        pin = candidate.runner_module.strict_pin(path)
        path.write_bytes(b'\xcf\xfa\xed\xfechanged!')
        with self.assertRaises(Refusal):
            candidate.pool_usage({path: pin}, root=self.scope, sources=())

    def test_false_binary_exemptions_rejected(self):
        for name, data in (('fake.o', b'ordinary source text'),
                           ('backup.tar.xz', b'\xfd7zXZ\x00compressed evidence'),
                           ('ganlib.mod', b'\xcf\xfa\xed\xfemodule still counts')):
            with self.subTest(name=name):
                path = self.write('candidate/' + name, data)
                with self.assertRaises(Refusal):
                    candidate.pool_usage({path: candidate.runner_module.strict_pin(path)},
                                         root=self.scope, sources=())

    def gate_context(self, used):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(candidate, 'SCOPE', self.scope))
        stack.enter_context(patch.object(candidate, 'OUT', self.scope))
        stack.enter_context(patch.object(candidate.Gate, 'clock'))
        stack.enter_context(patch.object(candidate, 'projected',
            return_value={'values': {}, 'gates': {'fresh': True, 'source': True}}))
        def size(_path):
            return sum(p.stat().st_size for p in self.scope.rglob('*') if p.is_file())
        stack.enter_context(patch.object(candidate.retained, 'tree_bytes', side_effect=size))
        stack.enter_context(patch.object(candidate, 'pool_usage',
            side_effect=lambda *_a, **_k: {'source_evidence_bytes': used + size(self.scope)}))
        return candidate.Gate({'baseline_open_unlinked_bytes': 0})

    def test_normal_write_cannot_consume_final_slot(self):
        gate = self.gate_context(candidate.POOL_BYTES - candidate.FINAL_RESERVE - 5)
        destination = self.scope / 'too_large.json.gz'
        with patch.object(candidate.retained, 'encoded', return_value=b'12345'):
            with self.assertRaises(Refusal):
                gate.save(destination, {})
        self.assertFalse(destination.exists())

    def test_entire_final_slot_remains_writable(self):
        gate = self.gate_context(candidate.POOL_BYTES - candidate.FINAL_RESERVE - 1)
        gate.check()
        gate.finalizing = True
        destination = self.scope / 'FINAL.json.gz'
        raw = b'x' * candidate.FINAL_RESERVE
        with patch.object(candidate.retained, 'encoded', return_value=raw):
            saved = gate.save(destination, {}, final=True)
        self.assertEqual(destination.read_bytes(), raw)
        self.assertEqual(saved['size_bytes'], 16384)
        self.assertEqual(gate.peak_pool, candidate.POOL_BYTES - 1)

    def test_failed_resource_gate_prevents_write(self):
        gate = self.gate_context(0)
        destination = self.scope / 'blocked.json.gz'
        with patch.object(candidate, 'projected',
                          return_value={'values': {}, 'gates': {'source': False}}):
            with self.assertRaises(Refusal):
                gate.save(destination, {'small': True})
        self.assertFalse(destination.exists())

    def test_rejected_precharge_does_not_inflate_actual_peak(self):
        gate = self.gate_context(100)
        with self.assertRaises(Refusal):
            gate.check(candidate.POOL_BYTES)
        self.assertEqual(gate.peak_pool, 100)
        self.assertEqual(gate.check()['source_evidence_bytes'], 100)

    def test_recorded_resource_failure_can_close_but_cannot_publish_pass(self):
        gate = self.gate_context(0)
        gate.finalizing = True
        failed = self.scope / 'FAILED.json.gz'
        passed = self.scope / 'FALSE_PASS.json.gz'
        with patch.object(candidate, 'projected',
                          return_value={'values': {}, 'gates': {'source': False}}):
            with self.assertRaises(Refusal):
                gate.check()
            gate.save(failed, {'status': 'STOPPED_OFFLINE_VALIDATION',
                'failure': {'message': 'source resource gate refused'}}, final=True)
            with self.assertRaises(Refusal):
                gate.save(passed, {'status': 'PASS_OFFLINE_ACTIVE_LOOP_ONLY',
                                  'failure': None}, final=True)
        self.assertTrue(failed.is_file())
        self.assertLessEqual(failed.stat().st_size, candidate.FINAL_RESERVE)
        self.assertFalse(passed.exists())

    def test_no_transport_or_authorization_cli(self):
        for arguments in (['--mode', 'run'], ['--authorize']):
            with self.subTest(arguments=arguments), \
                 patch('sys.argv', ['offline', '--basis-sha', 'unused',
                      '--name', 'preflight_test', *arguments]), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as stopped:
                    candidate.main()
                self.assertEqual(stopped.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
