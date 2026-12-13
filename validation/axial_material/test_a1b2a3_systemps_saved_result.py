"""Small saved-reader regressions; no solver, process, or large-result parsing."""
from __future__ import annotations
import copy
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import a1b2a3_systemps_saved_result as reader


def compact(raw, chunk_size=1):
    writer = reader._WhitespaceCompactor()
    for offset in range(0, len(raw), chunk_size):
        writer.feed(raw[offset:offset+chunk_size])
    return bytes(writer.finish())


@contextmanager
def fixture(raw):
    # Only this test's module constant is temporarily replaced. The production
    # interface has no path/limit override and remains fixed to its real RESULT.
    with tempfile.TemporaryDirectory(prefix='spot-saved-reader-') as directory:
        path = Path(directory).resolve() / 'RESULT.json'
        path.write_bytes(raw)
        pin = dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(),
                   size_bytes=len(raw), identity=reader.identity(path.stat()))
        with patch.object(reader, 'EXPECTED_PIN', copy.deepcopy(pin)):
            yield path, pin


class SavedResultTests(unittest.TestCase):
    def setUp(self):
        self.bans = ExitStack()
        for name in ('system', 'fork', 'posix_spawn', 'posix_spawnp', 'execve',
                     'execv', 'execvp', 'execvpe'):
            if hasattr(os, name):
                self.bans.enter_context(patch.object(os, name, side_effect=AssertionError('process forbidden')))
        self.addCleanup(self.bans.close)

    def test_strings_escapes_unicode_and_one_byte_boundaries(self):
        value = {'text': 'a b\t\n quote" slash\\ \u4e2d\u6587', 'values': [1, -2.5, True, None]}
        raw = (' \r\n' + json.dumps(value, ensure_ascii=False, indent=3) + '\t ').encode()
        result = compact(raw)
        self.assertEqual(reader._decode_object(result), value)
        self.assertEqual(result, json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode())

    def test_number_and_string_spelling_preserved(self):
        raw = b'{ "number" : -1.2300e+04, "text" : "a  b\\n\\u0020\\\"\\\\" }'
        self.assertEqual(compact(raw), b'{"number":-1.2300e+04,"text":"a  b\\n\\u0020\\\"\\\\"}')
        self.assertEqual(json.loads(compact(raw)), json.loads(raw))

    def test_truncated_string_and_escape_rejected(self):
        for raw in (b'{"x":"abc', b'{"x":"abc\\'):
            with self.subTest(raw=raw), self.assertRaises(reader.SavedResultRefusal):
                compact(raw)

    def test_scalar_fragments_cannot_be_joined(self):
        for raw in (b'{"x":1 2}', b'{"x":tru e}', b'{"x":- 2}', b'{"x":1 e3}'):
            with self.subTest(raw=raw), self.assertRaises(reader.SavedResultRefusal):
                compact(raw)

    def test_extra_json_and_garbage_rejected(self):
        for raw in (b'{} {}', b'{} trailing', b'{"x":1}0'):
            with self.subTest(raw=raw), self.assertRaises((ValueError, reader.SavedResultRefusal)):
                reader._decode_object(compact(raw))

    def test_duplicate_keys_nonfinite_and_nonobject_rejected(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'[]'):
            with self.subTest(raw=raw), self.assertRaises(reader.SavedResultRefusal):
                reader._decode_object(compact(raw))

    def test_small_chunk_and_strict_compact_bounds(self):
        with self.assertRaises(reader.SavedResultRefusal):
            reader._WhitespaceCompactor().feed(b' ' * (reader.CHUNK_BYTES+1))
        with patch.object(reader, 'COMPACT_BOUND', 3):
            self.assertEqual(compact(b' {} '), b'{}')
            with self.assertRaises(reader.SavedResultRefusal):
                compact(b'[0]')

    def test_wrong_public_pin_refuses_before_open(self):
        cases = []
        for key, value in (('path', '/tmp/other-result.json'), ('sha256', '0'*64),
                           ('size_bytes', reader.EXPECTED_PIN['size_bytes']+1), ('size_bytes', True)):
            pin = copy.deepcopy(reader.EXPECTED_PIN)
            pin[key] = value
            cases.append(pin)
        for index in range(7):
            pin = copy.deepcopy(reader.EXPECTED_PIN)
            pin['identity'][index] += 1
            cases.append(pin)
        pin = copy.deepcopy(reader.EXPECTED_PIN)
        pin['identity'][3] = True
        cases.append(pin)
        for pin in cases:
            with self.subTest(pin=pin), patch.object(os, 'open') as opened:
                with self.assertRaises(reader.SavedResultRefusal):
                    reader.load_saved_result_bytes(pin)
                opened.assert_not_called()

    def test_actual_saved_path_readonly_fd_identity_without_payload(self):
        pin = copy.deepcopy(reader.EXPECTED_PIN)
        path = reader._check_path(pin)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            self.assertEqual(reader._check_path(pin, fd), path)
        finally:
            os.close(fd)
        with tempfile.TemporaryFile() as wrong:
            with self.assertRaises(reader.SavedResultRefusal):
                reader._check_path(pin, wrong.fileno())

    def test_small_same_fd_stream_and_facts(self):
        raw = b' \n{ "word": " space ", "items": [1,2] }\n'
        with fixture(raw) as (_, pin):
            output, facts = reader.load_saved_result_bytes(pin)
            self.assertEqual(output, b'{"word":" space ","items":[1,2]}')
            self.assertEqual(facts['raw_bytes_read'], len(raw))
            self.assertEqual(facts['raw_sha256'], pin['sha256'])
            self.assertFalse(facts['native_started'])
            self.assertFalse(facts['execution_authorized'])
            self.assertFalse(facts['scientific_success_granted'])
            self.assertFalse(facts['original_live_reader_changed'])
            self.assertEqual(facts['original_cli_exit_code'], 1)
            self.assertEqual(reader.read_saved_result(pin), json.loads(raw))

    def test_real_file_tail_identity_and_symlink_changes_refused(self):
        for mode in ('tail', 'same-size', 'symlink'):
            with self.subTest(mode=mode), fixture(b'{"a":1}') as (path, pin):
                if mode == 'tail':
                    with path.open('ab') as out:
                        out.write(b'{}')
                elif mode == 'same-size':
                    path.write_bytes(b'{"a":2}')
                else:
                    other = path.with_name('other.json')
                    path.rename(other)
                    path.symlink_to(other.name)
                with self.assertRaises(reader.SavedResultRefusal):
                    reader.load_saved_result_bytes(pin)

    def test_real_file_wrong_sha_and_writable_fd_refused(self):
        with fixture(b'{}') as (path, pin):
            bad = copy.deepcopy(pin)
            bad['sha256'] = '0'*64
            with patch.object(reader, 'EXPECTED_PIN', bad):
                with self.assertRaises(reader.SavedResultRefusal):
                    reader.load_saved_result_bytes(bad)
            fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW)
            try:
                with self.assertRaises(reader.SavedResultRefusal):
                    reader._check_path(pin, fd)
            finally:
                os.close(fd)


if __name__ == '__main__':
    unittest.main(verbosity=2)
