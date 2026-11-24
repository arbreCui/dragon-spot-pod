"""Small pure helper tests.  Never invoke real prepare/check or old Host modules."""
import copy
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import rebind_a1b2a3_saved as c


class BindingCLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='spot-bind-unit-', dir='/private/tmp')
        self.root = Path(self.temp.name).resolve()
        self.file = self.root / 'source.py'
        self.file.write_bytes(b'example\n')
        self.pin = c.r.stable_current_pin(self.file)
        self.check = c.r.Budget().checkpoint

    def tearDown(self):
        self.temp.cleanup()

    def test_json_duplicates_nonfinite_and_type_equality(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(c.r.Refusal):
                c.decode_json(raw)
        self.assertFalse(c.exact({'a': 1}, {'a': True}))
        self.assertFalse(c.exact({'a': 1}, {'a': 1.0}))

    def test_gzip_single_member_eof_and_bound(self):
        raw = gzip.compress(b'{"example":42}', mtime=0)
        self.assertEqual(c.decode_json(raw, compressed=True), {'example': 42})
        for bad in (raw + b'x', raw + raw, raw[:-1]):
            with self.subTest(bad=bad[-8:]), self.assertRaises(c.r.Refusal):
                c.decode_json(bad, compressed=True)
        with mock.patch.object(c, 'JSON_BOUND', 10), self.assertRaises(c.r.Refusal):
            c.decode_json(raw, compressed=True)

    def test_merge_only_device_transition_and_first_historical_pin_wins(self):
        old = copy.deepcopy(self.pin); old['identity'][0] += 9
        scope = {}; c.merge_pin(scope, old); c.merge_pin(scope, self.pin)
        self.assertEqual(scope[self.pin['path']], old)
        for change in ('inode', 'sha'):
            bad = copy.deepcopy(self.pin)
            if change == 'inode': bad['identity'][1] += 1
            else: bad['sha256'] = '0' * 64
            with self.subTest(change=change), self.assertRaises(c.r.Refusal):
                c.merge_pin(scope, bad)

    def test_full_pins_exact_shape_no_files_followed(self):
        old = copy.deepcopy(self.pin); old['identity'][0] += 4
        # Arbitrary nested pathname strings do not trigger reading another manifest.
        result = c.full_pins({'pins': [old, self.pin], 'historical': '${HOME}/unavailable'})
        self.assertEqual(result, [old])

    def test_tree_exact_set_rejects_added_file_and_symlink(self):
        (self.root / 'directory').mkdir()
        expected = [str(self.file), str(self.root / 'directory')]
        c.check_trees({str(self.root): expected}, self.check)
        extra = self.root / 'extra'; extra.write_bytes(b'new')
        with self.assertRaises(c.r.Refusal):
            c.check_trees({str(self.root): expected}, self.check)
        extra.unlink(); extra.symlink_to(self.file)
        with self.assertRaises(c.r.Refusal):
            c.check_trees({str(self.root): expected + [str(extra)]}, self.check)

    def test_metadata_read_checks_exact_current_identity(self):
        p = self.root / 'value.json'
        p.write_bytes(b'{"a":1}')
        pin = c.r.stable_current_pin(p)
        self.assertEqual(c.read_pin(pin, self.check), {'a': 1})
        pin['identity'][0] += 1
        with self.assertRaises(c.r.Refusal):
            c.read_pin(pin, self.check)

    def test_atomic_gzip_exclusive_roundtrip_and_no_temp_left(self):
        p = self.root / 'bindings.json.gz'
        value = {'identity': self.pin, 'missing': ['unresolved'], 'qualified': False}
        pin = c.atomic_json_gzip(p, value, self.check)
        self.assertEqual(c.read_pin(pin, self.check, compressed=True), value)
        original = p.read_bytes()
        with self.assertRaises(FileExistsError):
            c.atomic_json_gzip(p, {'different': True}, self.check)
        self.assertEqual(p.read_bytes(), original)
        self.assertEqual(list(self.root.glob('.*.tmp')), [])

    def fixture_documents(self):
        def named(name, device=None):
            value = copy.deepcopy(self.pin); value['path'] = name
            if device is not None: value['identity'][0] = device
            return value
        files = [named(str(self.root / f'historical-{i}')) for i in range(4261)]
        plan = copy.deepcopy(files[:3049])
        for p in plan: p['identity'][0] += 8
        missing, recovered = [], []
        for i in range(15):
            old = named(str(self.root / f'missing-{i}'))
            new = named(str(c.C / 'recovered/tmp-evidence' / f'restored-{i}')) if i < 6 else None
            missing.append(old)
            recovered.append(dict(original_pin=old, recovered_pin=new, old_path_remains_absent=True,
                status='EXACT_BYTES_RECOVERED_NEW_IDENTITY' if new else 'NOT_FOUND_IN_CHECKED_SOURCES'))
        return dict(upstream279_plan={'pins': plan}, bounded_plan={'pins': files[:56]},
            historical_start=dict(schema='A1B2A3_IDENTITY_REPAIR_START_V1', files=files,
                trees={str(self.root / f'tree-{i}'): [] for i in range(65)}, links=[]),
            baseline276=dict(schema='UPSTREAM276_PREPARATION_BASELINE_V1',
                additional_files=files[:407] + missing),
            temporary_recovery=dict(schema='SPOT_TMP_EVIDENCE_EXACT_CONTENT_RECOVERY_V1',
                status='PARTIAL_EXACT_CONTENT_RECOVERY', recovered_count=6, unresolved_count=9,
                rows=recovered, native_started=False, old_paths_written=False,
                original_current7_restored=False, host_or_test_or_solver_called=False))

    def test_complete_scope_and_all_fifteen_gaps_remain_explicit(self):
        docs = self.fixture_documents()
        scope, trees, missing = c.derive_scope(docs)
        self.assertEqual((len(scope), len(trees), len(missing)), (4267, 65, 15))
        self.assertEqual(sum(row['recovered_pin'] is None for row in missing), 9)
        first = docs['upstream279_plan']['pins'][0]
        self.assertEqual(scope[first['path']], first)
        self.assertTrue(all(row['original_pin']['path'] not in scope for row in missing))
        self.assertTrue(all(row['recovered_pin']['path'] in scope for row in missing if row['recovered_pin']))

    def test_scope_cannot_omit_gap_change_recovery_or_conflict_content(self):
        for mutation in ('omit', 'relabel', 'content', 'destination'):
            docs = self.fixture_documents()
            if mutation == 'omit': docs['temporary_recovery']['rows'].pop()
            elif mutation == 'relabel': docs['temporary_recovery']['status'] = 'PASS'
            elif mutation == 'content': docs['historical_start']['files'][0]['sha256'] = '0' * 64
            else: docs['temporary_recovery']['rows'][0]['recovered_pin']['path'] = str(self.root / 'outside')
            with self.subTest(mutation=mutation), self.assertRaises(c.r.Refusal):
                c.derive_scope(docs)

    def test_actual_missing_path_must_stay_missing(self):
        docs = self.fixture_documents()
        Path(docs['temporary_recovery']['rows'][0]['original_pin']['path']).write_bytes(b'x')
        with self.assertRaises(c.r.Refusal):
            c.derive_scope(docs)


if __name__ == '__main__':
    unittest.main()
