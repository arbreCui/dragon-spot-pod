"""Small local-file tests only; no Host, process, archive, or transport execution."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock


def no_process(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.posix_spawn', 'os.spawn')) or event in (
            'os.system', 'os.fork', 'os.forkpty'):
        raise RuntimeError('process launch forbidden in pure recertification tests')


sys.addaudithook(no_process)
import a1b2a3_identity_recertification as r


class RecertificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='spot-recert-')
        self.root = Path(self.tmp.name).resolve()
        self.source = self.root / 'canonical.py'
        self.source.write_bytes(b'# canonical\nvalue = 17\n')
        self.pin = r.stable_current_pin(self.source)
        self.budget = r.Budget()

    def tearDown(self):
        self.tmp.cleanup()

    def historical_missing(self, name='old-temporary.py'):
        old = copy.deepcopy(self.pin)
        old['path'] = str(self.root / name)
        old['identity'][0] += 33
        old['identity'][1] += 37
        return old

    def test_exact_and_device_only_are_distinct_without_rewriting(self):
        exact = r.recertify(self.pin)
        self.assertEqual(exact['kind'], 'unchanged')
        old = copy.deepcopy(self.pin)
        old['identity'][0] += 31
        frozen = json.dumps(old, sort_keys=True)
        row = r.recertify(old)
        self.assertEqual(row['kind'], 'device_only_transition')
        self.assertEqual(row['historical_pin'], old)
        self.assertEqual(row['current_pin'], self.pin)
        self.assertEqual(json.dumps(old, sort_keys=True), frozen)
        self.assertFalse(row['historical_identity_rewritten'])

    def test_all_other_identity_fields_and_sha_refused(self):
        for index in range(1, 7):
            old = copy.deepcopy(self.pin)
            old['identity'][index] += 1
            with self.subTest(index=index), self.assertRaises(r.Refusal):
                r.recertify(old)
        old = copy.deepcopy(self.pin)
        old['sha256'] = '0' * 64
        with self.assertRaises(r.Refusal):
            r.recertify(old)

    def test_full_streaming_sha_including_last_chunk(self):
        data = b'a' * (2 * r.CHUNK_BYTES) + b'Z'
        self.source.write_bytes(data)
        p = r.stable_current_pin(self.source)
        self.assertEqual(p['size_bytes'], len(data))
        self.assertEqual(p['sha256'], hashlib.sha256(data).hexdigest())
        with self.source.open('r+b') as stream:
            stream.seek(-1, os.SEEK_END)
            stream.write(b'Y')
        with self.assertRaises(r.Refusal):
            r.recertify(p)

    def test_pin_schema_exact_types_and_int64_roundtrip(self):
        for change in ({'size_bytes': True}, {'identity': [True] + self.pin['identity'][1:]},
                       {'path': 'relative'}, {'sha256': 'A' * 64}, {'extra': 1}):
            bad = copy.deepcopy(self.pin)
            bad.update(change)
            with self.subTest(change=change), self.assertRaises(r.Refusal):
                r.recertify(bad)
        got = json.loads(json.dumps(r.recertify(self.pin)))
        self.assertEqual(got['current_pin']['identity'], self.pin['identity'])
        self.assertGreater(self.pin['identity'][-1], 2**53)

    def test_file_parent_symlinks_and_hardlinks_refused(self):
        link = self.root / 'linked.py'
        link.symlink_to(self.source)
        parent = self.root / 'parent-link'
        parent.symlink_to(self.root, target_is_directory=True)
        for path in (link, parent / self.source.name):
            with self.subTest(path=path), self.assertRaises(r.Refusal):
                r.stable_current_pin(path)
        hard = self.root / 'hard.py'
        os.link(self.source, hard)
        with self.assertRaises(r.Refusal):
            r.stable_current_pin(self.source)

    def test_full_hash_detects_callback_mutation(self):
        calls = 0
        def mutate():
            nonlocal calls
            calls += 1
            if calls == 2:
                self.source.write_bytes(b'changed while hashing')
        with self.assertRaises(r.Refusal):
            r.stable_current_pin(self.source, checkpoint=mutate)

    def test_system_tool_exception_is_explicit_and_fixed_path_only(self):
        p = r.stable_current_pin('/bin/ps', allow_tool_hardlink=True)
        row = r.recertify(p, allow_tool_hardlink=True)
        self.assertTrue(row['approved_system_tool_hardlink'])
        with self.assertRaises(r.Refusal):
            r.validate_bindings([p], [row])
        report = r.validate_bindings([p], [row], approved_system_tools=['/bin/ps'])
        self.assertTrue(report['complete'])
        with self.assertRaises(r.Refusal):
            r.stable_current_pin(self.source, allow_tool_hardlink=True)
        with self.assertRaises(r.Refusal):
            r.validate_bindings([self.pin], [r.recertify(self.pin)],
                                 approved_system_tools=[str(self.source)])
        # The link-count branch uses a real two-link inode, without altering a tool.
        os.link(self.source, self.root / 'second-link')
        r._regular(self.source.stat(), True)
        with self.assertRaises(r.Refusal):
            r._regular(self.source.stat(), False)
        two = copy.deepcopy(p)
        two['identity'][3] = 2
        r._pin(two, allow_tool_hardlink=True)
        with self.assertRaises(r.Refusal):
            r._pin(two)

    def test_restoration_never_accepts_tool_hardlink_exception(self):
        old = self.historical_missing()
        tool = r.stable_current_pin('/bin/ps')
        tool['identity'][3] = 2
        with self.assertRaises(r.Refusal):
            r.restore_missing(old, tool, self.root / 'copy.py')

    def test_restore_new_identity_and_complete_recheck(self):
        old = self.historical_missing()
        target = self.root / 'persistent.py'
        row = r.restore_missing(old, self.pin, target, checkpoint=self.budget.checkpoint)
        self.assertFalse(Path(old['path']).exists())
        self.assertEqual(target.read_bytes(), self.source.read_bytes())
        self.assertNotEqual(row['current_pin']['identity'], old['identity'])
        self.assertEqual(row['canonical_pin'], self.pin)
        report = r.validate_bindings([old], [row], checkpoint=self.budget.checkpoint)
        self.assertEqual(report['status'], 'PASS_CURRENT_BINDINGS_COMPLETE')
        self.assertTrue(report['new_plan_required'])
        for key in ('original_host_verified', 'scientific_acceptance', 'transport_authorized'):
            self.assertIs(report[key], False)

    def test_restore_exclusive_no_overwrite_and_no_old_path(self):
        old = self.historical_missing()
        target = self.root / 'persistent.py'
        target.write_bytes(b'do not overwrite')
        with self.assertRaises(FileExistsError):
            r.restore_missing(old, self.pin, target)
        self.assertEqual(target.read_bytes(), b'do not overwrite')
        for path in (old['path'], self.source):
            with self.subTest(path=path), self.assertRaises(r.Refusal):
                r.restore_missing(old, self.pin, path)

    def test_restore_refuses_existing_history_or_changed_canonical(self):
        target = self.root / 'persistent.py'
        with self.assertRaises(r.Refusal):
            r.restore_missing(self.pin, self.pin, target)
        old = self.historical_missing()
        bad = copy.deepcopy(self.pin)
        bad['identity'][0] += 1
        with self.assertRaises(r.Refusal):
            r.restore_missing(old, bad, target)
        bad = copy.deepcopy(self.pin)
        bad['sha256'] = '0' * 64
        with self.assertRaises(r.Refusal):
            r.restore_missing(old, bad, target)
        self.assertFalse(target.exists())

    def test_restore_symlink_or_missing_parent_refused(self):
        old = self.historical_missing()
        target = self.root / 'persistent.py'
        target.symlink_to(self.source)
        with self.assertRaises(r.Refusal):
            r.restore_missing(old, self.pin, target)
        with self.assertRaises(FileNotFoundError):
            r.restore_missing(old, self.pin, self.root / 'absent' / 'copy.py')

    def test_failed_copy_never_produces_positive_binding_or_deletes_evidence(self):
        old = self.historical_missing()
        target = self.root / 'partial.py'
        with mock.patch.object(r.os, 'fsync', side_effect=OSError('fixture fsync failure')):
            with self.assertRaises(OSError):
                r.restore_missing(old, self.pin, target)
        self.assertTrue(target.exists())
        self.assertFalse(Path(old['path']).exists())

    def test_missing_stays_partial_and_scope_cannot_silently_shrink(self):
        old = self.historical_missing()
        rows = [r.recertify(self.pin), r.unresolved(old, 'No byte-identical source located')]
        report = r.validate_bindings([old, self.pin], rows)
        self.assertEqual(report['status'], 'PARTIAL_CURRENT_BINDINGS_UNRESOLVED')
        self.assertFalse(report['complete'])
        self.assertEqual((report['historical_count'], report['current_count']), (2, 1))
        with self.assertRaises(r.Refusal):
            r.validate_bindings([old, self.pin], rows[:1])
        with self.assertRaises(r.Refusal):
            r.validate_bindings([], [])

    def test_duplicate_unknown_and_forged_qualifications_refused(self):
        row = r.recertify(self.pin)
        with self.assertRaises(r.Refusal):
            r.validate_bindings([self.pin, self.pin], [row, row])
        with self.assertRaises(r.Refusal):
            r.validate_bindings([self.pin], [row, row])
        for key, value in (('scientific_acceptance', True), ('original_host_verified', 0),
                           ('historical_identity_rewritten', True), ('kind', 'approved')):
            bad = copy.deepcopy(row)
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(r.Refusal):
                r.validate_bindings([self.pin], [bad])
        bad = copy.deepcopy(row)
        bad['current_pin']['identity'][3] = True  # Python equality alone accepts True == 1.
        with self.assertRaises(r.Refusal):
            r.validate_bindings([self.pin], [bad])

    def test_restore_rows_rehash_all_sources_and_destinations(self):
        old = self.historical_missing()
        target = self.root / 'persistent.py'
        row = r.restore_missing(old, self.pin, target)
        target.write_bytes(b'bad replacement')
        with self.assertRaises(r.Refusal):
            r.validate_bindings([old], [row])

    def test_unresolved_path_must_actually_be_absent(self):
        with self.assertRaises(r.Refusal):
            r.unresolved(self.pin, 'not really missing')
        old = self.historical_missing()
        with self.assertRaises(r.Refusal):
            r.unresolved(old, '')
        Path(old['path']).symlink_to(self.root / 'absent')
        with self.assertRaises(r.Refusal):
            r.unresolved(old, 'dangling symlink is not missing')

    def test_batch_scope_digest_stable_and_inputs_not_mutated(self):
        old = self.historical_missing()
        rows = [r.recertify(self.pin), r.unresolved(old, 'pending root inventory')]
        before = json.dumps([self.pin, old, rows], sort_keys=True)
        a = r.validate_bindings([old, self.pin], rows)
        b = r.validate_bindings([self.pin, old], rows[::-1])
        self.assertEqual(a, b)
        self.assertEqual(before, json.dumps([self.pin, old, rows], sort_keys=True))

    def test_300_second_and_512_mib_guards_are_strict(self):
        budget = r.Budget()
        budget.started = time.monotonic() - 300
        with self.assertRaises(r.Refusal):
            budget.checkpoint()
        rss = 512 * 2**20 if sys.platform == 'darwin' else 512 * 2**10
        with mock.patch.object(r.resource, 'getrusage', return_value=type('Usage', (),
                              {'ru_maxrss': rss})()):
            with self.assertRaises(r.Refusal):
                r.Budget().checkpoint()

    def test_shared_batch_checkpoint_refusal_propagates(self):
        def stop():
            raise r.Refusal('fixture batch deadline')
        with self.assertRaisesRegex(r.Refusal, 'batch deadline'):
            r.recertify(self.pin, checkpoint=stop)
        with self.assertRaisesRegex(r.Refusal, 'batch deadline'):
            r.validate_bindings([self.pin], [r.recertify(self.pin)], checkpoint=stop)


if __name__ == '__main__':
    unittest.main()
