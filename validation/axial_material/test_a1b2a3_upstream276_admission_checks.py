"""Small, process-free regressions for the new read-only content gate."""
import ast
import contextlib
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


def no_process(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.posix_spawn', 'os.fork')) or event == 'os.system':
        raise RuntimeError('test prohibits every process/transport launch')


sys.addaudithook(no_process)
import a1b2a3_upstream276_admission_checks as c


def binding_document(pins):
    rows = []
    for pin in pins:
        old = copy.deepcopy(pin)
        old['identity'][0] += 1
        rows.append(dict(kind='device_only_transition', historical_pin=old,
            current_pin=pin, historical_identity_rewritten=False,
            original_host_verified=False, scientific_acceptance=False))
    temporary = [dict(original_pin={'path': '/private/tmp/missing-admission-' + str(i)}) for i in range(15)]
    return dict(schema='A1B2A3_CURRENT_READONLY_BINDINGS_V1', status='PASS_CURRENT_READONLY_BINDINGS',
        old_host_verified=False, old_full_history_reproduced=False, scientific_acceptance=False,
        transport_authorized=False, original_files_written=False, bindings=rows,
        historical_temporary_recovery=dict(status='PARTIAL', historical_count=15,
            recovered_count=6, unresolved_count=9, rows=temporary))


class ContentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir='/private/tmp')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'file.json'
        self.path.write_bytes(b'{"value":17}\n')
        self.pin = c.identity.stable_current_pin(self.path)
        self.document = binding_document([self.pin])
        self.calls = 0

    def checkpoint(self):
        self.calls += 1

    def resolver(self):
        return c.CurrentResolver(self.document, self.checkpoint)

    def test_device_only_resolution_does_not_rewrite_history(self):
        before = copy.deepcopy(self.document)
        resolver = self.resolver()
        got = resolver.resolve(self.document['bindings'][0]['historical_pin'])
        self.assertEqual(got, self.pin)
        self.assertEqual(self.document, before)
        self.assertGreater(self.calls, 0)

    def test_current_identity_cannot_silently_recertify_again(self):
        self.document['bindings'][0]['current_pin']['identity'][0] += 9
        with self.assertRaisesRegex(ValueError, 'fresh recertification'):
            self.resolver().resolve(self.document['bindings'][0]['historical_pin'])

    def test_nondevice_identity_and_content_conflicts_reject(self):
        for field in ('sha256', 'identity'):
            doc = copy.deepcopy(self.document)
            if field == 'sha256':
                doc['bindings'][0]['historical_pin'][field] = '0' * 64
            else:
                doc['bindings'][0]['historical_pin'][field][1] += 1
            with self.assertRaises(ValueError):
                c.CurrentResolver(doc, self.checkpoint)

    def test_duplicate_and_false_history_claims_reject(self):
        for key in ('old_host_verified', 'old_full_history_reproduced', 'transport_authorized'):
            doc = copy.deepcopy(self.document); doc[key] = True
            with self.assertRaises(ValueError):
                c.CurrentResolver(doc, self.checkpoint)
        self.document['bindings'].append(self.document['bindings'][0])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.resolver()

    def test_missing_history_cannot_be_current_required_input(self):
        resolver = self.resolver()
        with self.assertRaisesRegex(ValueError, 'missing historical'):
            resolver.add(next(iter(resolver.missing)))

    def test_unknown_historical_reference_rejects(self):
        historical = copy.deepcopy(self.pin); historical['path'] += '.unknown'
        with self.assertRaisesRegex(ValueError, 'outside authenticated'):
            self.resolver().resolve(historical)

    def test_read_bytes_same_fd_sha_bound_and_checkpoint(self):
        self.assertEqual(c.read_bytes(self.pin, self.checkpoint), self.path.read_bytes())
        self.assertGreater(self.calls, 0)
        for bad, limit in ((dict(self.pin, sha256='0' * 64), 2**20),
                           (self.pin, self.pin['size_bytes'])):
            with self.assertRaises(ValueError):
                c.read_bytes(bad, self.checkpoint, limit)

    def test_symlink_and_hardlink_refused(self):
        link = self.path.with_suffix('.link'); link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            self.resolver().add(link)
        hard = self.path.with_suffix('.hard'); os.link(self.path, hard)
        with self.assertRaises(ValueError):
            self.resolver().add(self.path)

    def test_json_duplicate_and_nonfinite_reject(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}'):
            with self.assertRaises(ValueError):
                c.json_bytes(raw)

    def test_checkpoint_exception_never_becomes_pass(self):
        def stop():
            raise RuntimeError('resource stop')
        with self.assertRaisesRegex(RuntimeError, 'resource stop'):
            c.CurrentResolver(self.document, stop).add(self.path)

    def test_all_ten_input_roles_and_exact_output_references(self):
        pins = {}
        for name in c.INPUT_NAMES:
            p = copy.deepcopy(self.pin)
            p['path'] = str(c.BOUNDED_RESULT.parent / 'context' / name)
            pins[name] = p
        result = dict(successful_output_pins=pins, output_pins={p['path']: p for p in pins.values()},
            completed_stages=['train', 'rank', 'white_tracking', 'make_route_contract', 'initial'],
            status='STOPPED_NO_RETRY', stopped_stage='axial')
        seen = []
        resolver = types.SimpleNamespace(checkpoint=self.checkpoint,
            resolve=lambda p: (seen.append(p['path']), copy.deepcopy(p))[1])
        self.assertEqual(set(c.input_evidence(result, resolver)), set(c.INPUT_NAMES))
        self.assertEqual(len(seen), 10)
        for mode in ('missing', 'wrong_path', 'changed_output', 'wrong_stage'):
            bad = copy.deepcopy(result)
            if mode == 'missing': del bad['successful_output_pins']['basis.xsm']
            elif mode == 'wrong_path': bad['successful_output_pins']['basis.xsm']['path'] = str(self.path)
            elif mode == 'changed_output':
                key = pins['basis.xsm']['path']
                bad['output_pins'][key] = dict(bad['output_pins'][key], sha256='0' * 64)
            else: bad['completed_stages'] = bad['completed_stages'][:-1]
            with self.assertRaises((ValueError, KeyError)):
                c.input_evidence(bad, resolver)

    def test_typed_link_extent_padding_and_names(self):
        records = {'SIGNATURE': b'L_PIJ   ', 'SPOT-BTYPE': b'POD-FIXED   ',
                   'LINK.MACRO': b'MACRO       ', 'LINK.TRACK': b'AXTRACK     '}
        data = types.SimpleNamespace(root={k: (0, len(v)//4, 3) for k, v in records.items()})
        @contextlib.contextmanager
        def opened(path): yield data
        def chars(a, directory, key, expected):
            self.assertEqual(records[key].decode().rstrip(), expected)
        reader = types.SimpleNamespace(_open_xsm=opened, chars=chars,
            read_record=lambda a, directory, key: records[key])
        self.assertEqual(c.typed_links(reader, 'unused'), c.contract.LINKS)
        data.root['LINK.MACRO'] = (0, 3, 2)
        with self.assertRaisesRegex(ValueError, 'typed twelve'):
            c.typed_links(reader, 'unused')
        data.root['LINK.MACRO'] = (0, 3, 3)
        records['LINK.MACRO'] = b'MACRO      '
        with self.assertRaisesRegex(ValueError, 'canonical padded'):
            c.typed_links(reader, 'unused')

    def test_private_typed_reader_exact_ast_and_no_old_namespace_write(self):
        raw_bindings = c.json_bytes(c.RAW_BINDINGS.read_bytes())
        historical = raw_bindings['successor_source']['complete_B_engineering_context_readback.UNREADY.py']
        path = Path(historical['path']); raw = path.read_bytes()
        current = c.identity.stable_current_pin(path)
        self.assertEqual(current['sha256'], historical['sha256'])
        before = dict(vars(c.xsm))
        reader, proof = c.typed_reader(raw, current, self.checkpoint)
        self.assertEqual(proof['selected_definitions'], list(c.TYPED_UNITS))
        self.assertTrue(proof['definitions_unmodified'])
        self.assertIs(reader.READ_CHECK.__self__, self)
        self.assertIs(reader.READ_CHECK.__func__, self.checkpoint.__func__)
        self.assertEqual(vars(c.xsm), before)
        reader.READ_CHECK(); self.assertGreater(self.calls, 0)
        with self.assertRaisesRegex(ValueError, 'source mismatch'):
            c.typed_reader(raw + b'\n', current, self.checkpoint)
        missing = raw.replace(b'def chars(', b'def not_chars(')
        bad = dict(current, sha256=hashlib.sha256(missing).hexdigest(), size_bytes=len(missing))
        with self.assertRaisesRegex(ValueError, 'missing/duplicate'):
            c.typed_reader(missing, bad, self.checkpoint)

    def test_candidate_provenance_refused_before_loading_code(self):
        resolver = types.SimpleNamespace(document=lambda p: {'provenance_pins': {}})
        with patch.object(c.importlib.util, 'spec_from_file_location', side_effect=AssertionError('must not import')):
            with self.assertRaisesRegex(ValueError, 'provenance roles'):
                c.candidate_evidence(resolver)

    def test_existing_alias_derivation_rejects_changed_numeric_deck(self):
        raw = c.json_bytes(c.RAW_BINDINGS.read_bytes())
        path = Path(raw['prepared_inputs']['axial.x2m']['prepared']['path'])
        original = path.read_bytes()
        corrected = c.contract.derive_bytes(original)
        self.assertNotEqual(original, corrected)
        self.assertEqual(corrected, original.replace(b'MACROLIB3', b'MACRO').replace(b'TRACK_AX', b'AXTRACK'))
        with self.assertRaises(ValueError):
            c.contract.derive_bytes(original + b' ')

    def test_core_has_no_host_entry_or_process_call(self):
        tree = ast.parse(Path(c.__file__).read_text())
        imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
        text = '\n'.join(ast.unparse(n) for n in imports)
        self.assertNotIn('a1b2a3_axial_upstream276_fd', text)
        self.assertNotIn('import a1b2a3_axial_upstream276\n', text + '\n')
        self.assertNotIn('subprocess', text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                self.assertNotIn(node.func.attr, ('prepare', 'run', 'execve', 'Popen', 'system', 'validate_plan'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
