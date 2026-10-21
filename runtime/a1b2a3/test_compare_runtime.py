#!/usr/bin/env python3
"""Synthetic comparison-gate regressions; no native processes or production data."""
from contextlib import ExitStack, redirect_stderr
import copy
import errno
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import compare_runtime as c


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for owner, name in ((subprocess, 'Popen'), (os, 'system'), (os, 'execve')):
            self.stack.enter_context(patch.object(owner, name,
                side_effect=AssertionError('pure tests prohibit execution')))
        self.folder = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.watch = dict(limit_failure=None, rss_cap_mib=512, wall_cap_seconds=19.9,
            sampled_peak_rss_mib=12.5, elapsed_seconds=.05, own_child_only=True,
            liveness_group_cleanup=True, pid=12345, returncode=0)
        self.receipt = dict(PID=12345, process_group=12345, environment=c.environment(),
            cpu_seconds=20, same_PID_exec_requested=True)
        self.stage = dict(status='PASS')

    def result(self, case, log):
        (self.folder/'stage.log').write_text(log)
        return c.result_for(case, self.folder, self.watch, self.receipt, self.stage)

    def case(self, label):
        return next(row for row in c.cases() if row['label'] == label)

    def test_fixed_scope_has_no_production_stage(self):
        self.assertEqual(len(c.cases()), 19)
        self.assertEqual(len({r['label'] for r in c.cases()}), 19)
        for row in c.cases():
            self.assertNotIn(row['label'], ('train', 'rank', 'initial', 'axial'))
            deck = row.get('deck', '')
            for word in ('ASM:', 'SPOT:', 'FLU:', 'APACKX64:', 'LIB:'):
                self.assertNotIn(word, deck)
        self.assertTrue(all(value is False for value in c.QUALIFICATION.values()))

    def test_cli_refuses_arbitrary_stage_and_command(self):
        for args in (['run-engineering'], ['run', '--build-report', 'x', '--command', 'train'],
                     ['_child', '--plan-pin', '{}', '--side', 'new', '--label', 'train']):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                c.main(args)
            self.assertEqual(error.exception.code, 2)

    def test_type_strict_equality(self):
        self.assertFalse(c.same({'cap': True}, {'cap': 1}))
        self.assertFalse(c.same({'cap': 20.0}, {'cap': 20}))
        self.assertTrue(c.same({'a': 1, 'b': 2}, {'b': 2, 'a': 1}))

    def test_fixture_all_states_and_sentinel_exact(self):
        for floors, nlf in ((12, 8), (24, 16), (48, 32)):
            data = c.fixture_bytes(floors, nlf)
            (self.folder/'input.xsm').write_bytes(data)
            tree = c.typed_tree(self.folder/'input.xsm')
            state = struct.unpack('<40i', bytes.fromhex(tree['STATE-VECTOR']['hex']))
            self.assertEqual(state[5:9], (8, floors, 3, 1))
            self.assertEqual(state[14:16], (nlf, 3))
            self.assertEqual(tree['SENTINEL'], c.record(4, '3d', 1., 2., 3.))
        invalid = c._XSM(c.fixture_bytes(invalid=True))
        self.assertEqual(invalid.integers(invalid.root['STATE-VECTOR'][0]+5, 1), (9,))

    def test_marker_listing_cannot_fake_execution(self):
        case = self.case('echo')
        listing = '<|ECHO "RUNTIME-COMPARE-ECHO-PASS" ;\nnormal end of execution for dragon\n'
        with self.assertRaisesRegex(c.Refusal, 'executed Dragon'):
            self.result(case, listing)
        self.result(case, '>|RUNTIME-COMPARE-ECHO-PASS\nnormal end of execution for dragon\n')

    def test_success_requires_real_zero_exit_and_normal_end(self):
        case = self.case('echo')
        with self.assertRaises(c.Refusal):
            self.result(case, '>|RUNTIME-COMPARE-ECHO-PASS\n')
        with self.assertRaisesRegex(c.Refusal, 'abnormal Dragon'):
            self.result(case, '>|RUNTIME-COMPARE-ECHO-PASS\nFATAL native error\nnormal end of execution for dragon\n')
        self.watch['returncode'] = 1
        with self.assertRaisesRegex(c.Refusal, 'positive stage'):
            self.result(case, '>|RUNTIME-COMPARE-ECHO-PASS\nnormal end of execution for dragon\n')

    def test_refusal_requires_actual_nonzero_original_guard_failure(self):
        case = self.case('registration_refusal')
        with self.assertRaises(c.Refusal):
            self.result(case, case['refusal'])
        self.watch['returncode'], self.stage['status'] = 1, 'FAILED'
        self.assertEqual(self.result(case, case['refusal'])['returncode'], 1)
        with self.assertRaises(c.Refusal):
            self.result(case, '<|'+case['refusal'])
        (self.folder/'output.xsm').write_bytes(b'bad')
        with self.assertRaisesRegex(c.Refusal, 'produced output'):
            self.result(case, case['refusal'])

    def test_watchdog_timeout_rss_pid_cpu_limits_fail_closed(self):
        case = self.case('symbols_Dragon')
        for key, bad in (('limit_failure', 'timeout'), ('rss_cap_mib', 1024),
                         ('sampled_peak_rss_mib', 512), ('wall_cap_seconds', 21),
                         ('elapsed_seconds', 20), ('pid', 12346)):
            with self.subTest(key=key), patch.dict(self.watch, {key: bad}), self.assertRaises(c.Refusal):
                self.result(case, '00000001 T _spopp64_\n')
        with patch.dict(self.receipt, {'cpu_seconds': True}), self.assertRaises(c.Refusal):
            self.result(case, '00000001 T _spopp64_\n')
        with patch.dict(self.watch, {'wall_cap_seconds': 1, 'elapsed_seconds': 19}), self.assertRaises(c.Refusal):
            self.result(case, '00000001 T _spopp64_\n')

    def test_success_receipt_with_failure_is_refused_before_any_read(self):
        report = dict(schema=c.SCHEMA, status=c.STATUS, failure='previous failure',
            qualification=c.QUALIFICATION, limits=c.LIMITS,
            allowed_provenance_differences=c.ALLOWED_PROVENANCE_DIFFERENCES)
        with patch.object(c, 'read_pin', side_effect=AssertionError('must reject first')):
            with self.assertRaisesRegex(c.Refusal, 'status/scope'):
                c.verify_report_data(report)

    def test_group_closure_requires_actual_esrch_and_recorded_proof(self):
        with patch.object(c.os, 'killpg', side_effect=ProcessLookupError(errno.ESRCH, 'gone')):
            self.assertTrue(c.assert_group_absent(12345))
            c.verify_group_completion({'group_absent_after_original_cleanup': True}, self.watch)
            with self.assertRaisesRegex(c.Refusal, 'proof missing'):
                c.verify_group_completion({}, self.watch)
        with patch.object(c.os, 'killpg', return_value=None), self.assertRaisesRegex(c.Refusal, 'still live'):
            c.verify_group_completion({'group_absent_after_original_cleanup': True}, self.watch)
        with patch.object(c.os, 'killpg', side_effect=PermissionError(errno.EPERM, 'blocked')), \
                self.assertRaisesRegex(c.Refusal, 'unavailable'):
            c.assert_group_absent(12345)

    def test_loader_external_absolute_path_refused(self):
        case = self.case('loader_Dragon')
        valid = 'Dragon:\n @loader_path/lib/libgfortran.5.dylib (compatibility version 6.0.0)\n'
        self.result(case, valid)
        with self.assertRaisesRegex(c.Refusal, 'loader dependency'):
            self.result(case, valid.replace('@loader_path', '/tmp/old-runtime'))

    def test_symbol_types_compared_without_addresses(self):
        case = self.case('symbols_Dragon')
        first = self.result(case, '00000001 T _spopp64_\n00000004 D _global\n')
        second = self.result(case, '00009999 T _spopp64_\n00000002 D _global\n')
        self.assertEqual(first, second)
        third = self.result(case, '00009999 D _spopp64_\n00000002 D _global\n')
        self.assertNotEqual(first, third)

    def test_route_oracle_preserves_precision_types_all_records(self):
        tree = c.expected_route(self.case('route_1')['args'])
        self.assertEqual(len(tree), 6)
        self.assertEqual(tree['EPS-TERMINAL'], c.record(2, '3f', 2.5e-6, 1e-8, 3.125e-5))
        self.assertEqual(tree['FLU-CAPS'], c.record(1, '2i', 17, 23))
        self.assertEqual(tree['FLU-ACCE'], c.record(1, '2i', 2, 4))

    def test_full_persistence_tree_rejects_one_bit_sentinel_change(self):
        case = self.case('persist')
        raw = c.fixture_bytes()
        (self.folder/'input.xsm').write_bytes(raw)
        (self.folder/'output.xsm').write_bytes(raw)
        log = '>|RUNTIME-COMPARE-PERSIST-PASS 9.0\nnormal end of execution for dragon\n'
        self.result(case, log)
        data = bytearray(raw)
        a = c._XSM(data)
        data[4*a.root['SENTINEL'][0]] ^= 1
        (self.folder/'output.xsm').write_bytes(data)
        with self.assertRaisesRegex(c.Refusal, 'typed bytes'):
            self.result(case, log)

    def test_pairwise_gate_detects_omission_swap_or_value_difference(self):
        rows = [dict(label=case['label'], side=side, result={'value': 3})
                for case in c.cases() for side in ('old', 'new')]
        self.assertEqual(len(c.compare_results(rows)), 19)
        for bad in (rows[:-1], [rows[1], rows[0], *rows[2:]]):
            with self.assertRaisesRegex(c.Refusal, 'sequence'):
                c.compare_results(bad)
        changed = copy.deepcopy(rows)
        changed[1]['result']['value'] = 4
        with self.assertRaisesRegex(c.Refusal, 'runtime difference'):
            c.compare_results(changed)

    def test_only_predeclared_system_sdk_version_difference_is_allowed(self):
        rows = [dict(label=case['label'], side=side, result={'value': 3})
                for case in c.cases() for side in ('old', 'new')]
        indices = [i for i, row in enumerate(rows) if row['label'] == 'loader_Dragon']
        common = '@loader_path/lib/libgfortran.5.dylib (compatibility version 6.0.0, current version 6.0.0)'
        rows[indices[0]]['result'] = {'dependencies': [common, c.SYSTEM_OLD]}
        rows[indices[1]]['result'] = {'dependencies': [common, c.SYSTEM_NEW]}
        result = next(r for r in c.compare_results(rows) if r['label'] == 'loader_Dragon')
        self.assertFalse(result['equal'])
        self.assertTrue(result['compatible'])
        self.assertEqual(len(result['allowed_provenance_difference']), 1)
        for bad in (c.SYSTEM_NEW.replace('1359.0.0', '1360.0.0'),
                    c.SYSTEM_NEW.replace('compatibility version 1', 'compatibility version 2')):
            changed = copy.deepcopy(rows)
            changed[indices[1]]['result']['dependencies'][1] = bad
            with self.assertRaisesRegex(c.Refusal, 'unapproved loader'):
                c.compare_results(changed)
        changed = copy.deepcopy(rows)
        changed[indices[1]]['result']['dependencies'][0] = common.replace('6.0.0', '7.0.0')
        with self.assertRaisesRegex(c.Refusal, 'unapproved loader'):
            c.compare_results(changed)

    def test_fullpin_same_size_change_and_links_rejected(self):
        path = self.folder/'source'
        path.write_bytes(b'1234')
        pinned = c.pin(path)
        c.verify_pin(pinned)
        path.write_bytes(b'1235')
        with self.assertRaises(Exception):
            c.verify_pin(pinned)
        path.unlink()
        original = self.folder/'original'
        original.write_bytes(b'1234')
        path.symlink_to(original)
        with self.assertRaises(Exception):
            c.pin(path)


if __name__ == '__main__':
    unittest.main()
