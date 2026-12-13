"""Pure candidate checks.  The actual failed build stays failed and immutable."""
from __future__ import annotations

import base64
import copy
import gzip
import hashlib
import json
from pathlib import Path
import struct
import unittest
from unittest import mock
import zlib

import process_evidence_codec as m

GATE = Path('${SPOT_ROOT}/validation/artifacts/'
    'a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/'
    'REBUILD_04/REBUILD_05/BUILD_GATE.json.gz')
GATE_SHA = 'dcc1ffa38f4f60a81f2dc68ee20e448792add229dda003e5df2fa3e1a5342a3d'


def sample():
    return {key: [] for key in m.STREAMS}


def one_sample():
    value = sample()
    value['exit_boundary_evidence'] = [dict(seq=1, pid=1844, decision='CONFIRMED_GONE',
        exact_ns=18446744073709551610, signed_zero=-0.0, tiny=1.2345678901234567e-16)]
    value['repair_records'] = [dict(event_seq=1, batch=1, pid=1844, restart_from='first_closure')]
    return value


def streams_from_samples(values):
    streams = sample()
    for index, value in enumerate(values, 1):
        for key in m.STREAMS:
            streams[key].extend({'sample_index': index, m.ITEM_KEYS[key]: row} for row in value[key])
    return streams


def ledger(values=None):
    values = [one_sample()] if values is None else values
    return m.encode_streams(streams_from_samples(values), len(values))


def raw_block(raw, index=1):
    return dict(sample_index=index, raw_size=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest(),
                zlib_base64=base64.b64encode(zlib.compress(raw, 6)).decode())


def rehash(transaction):
    transaction['replacement_sha256'] = hashlib.sha256(m.canonical(transaction['replacement'])).hexdigest()


class ActualFailureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = GATE.read_bytes()
        if len(raw) != 105734 or hashlib.sha256(raw).hexdigest() != GATE_SHA:
            raise AssertionError('fixed failed BUILD_GATE bytes changed')
        cls.gate = json.loads(gzip.decompress(raw))
        cls.summary = cls.gate['process_observation']
        cls.streams = {key: cls.summary[key] for key in m.STREAMS}

    def test_all_354_actual_records_roundtrip_canonical_bytes(self):
        self.assertEqual(sum(map(len, self.streams.values())), 354)
        self.assertEqual(len(m.canonical(self.streams)), 264233)
        encoded = m.encode_streams(self.streams, self.summary['samples'])
        self.assertEqual(m.canonical(m.decode_streams(encoded)), m.canonical(self.streams))
        self.assertEqual(len(encoded['blocks']), 84)
        self.assertLess(len(m.canonical(encoded)), 110000)
        self.assertLess(max(row['raw_size'] for row in encoded['blocks']), 16000)

    def test_failed_terminal_and_half_submitted_sample_are_not_upgraded(self):
        self.assertEqual(self.gate['status'], 'FAIL_BUILD_RETAINED_NO_TRANSPORT')
        self.assertIn('five-stream boundary evidence', self.gate['failure']['message'])
        before = {key: [row for row in rows if row['sample_index'] < 1587]
                  for key, rows in self.streams.items()}
        self.assertEqual(len(m.canonical(before)), 257765)
        self.assertEqual(len(m.canonical(self.streams)) - len(m.canonical(before)), 6468)
        proof = m.validate_ledger(m.encode_streams(self.streams, self.summary['samples']))
        self.assertFalse(proof['production_integrated'])
        self.assertFalse(proof['process_evidence_qualified'])
        self.assertFalse(proof['native_observation_started'])
        self.assertEqual(proof['scientific_acceptance'], 'INDETERMINATE')


class RoundtripTests(unittest.TestCase):
    def test_empty_samples_are_counted_without_spurious_blocks(self):
        value = m.empty_ledger(10)
        self.assertEqual(m.decode_streams(value), sample())
        self.assertEqual(m.validate_ledger(value)['samples'], 10)
        self.assertEqual(value['blocks'], [])

    def test_gaps_and_multiple_records_preserve_order_and_values(self):
        values = [one_sample(), sample(), one_sample()]
        values[-1]['exit_boundary_evidence'].append(dict(seq=2, pid=1846, arbitrary={'s': '\u4e2d\u6587'}))
        original = streams_from_samples(values)
        saved = copy.deepcopy(original)
        decoded = m.decode_streams(m.encode_streams(original, 3))
        self.assertEqual(m.canonical(decoded), m.canonical(original))
        self.assertEqual(original, saved)
        record = decoded['exit_boundary_evidence'][0]['event']
        self.assertEqual(record['exact_ns'], 18446744073709551610)
        self.assertEqual(struct.pack('>d', record['signed_zero']), struct.pack('>d', -0.0))
        self.assertEqual(struct.pack('>d', record['tiny']), struct.pack('>d', one_sample()['exit_boundary_evidence'][0]['tiny']))

    def test_encoding_does_not_accept_python_only_or_nonfinite_values(self):
        for bad in (float('nan'), float('inf'), -float('inf'), (1, 2), b'x', {1: 'integer key'}):
            with self.subTest(value=repr(bad)):
                value = one_sample()
                value['exit_boundary_evidence'][0]['bad'] = bad
                with self.assertRaises(m.Refusal):
                    ledger([value])

    def test_boolean_sample_count_and_indexes_are_rejected(self):
        for value in (True, False, -1, 1.0):
            with self.subTest(value=value):
                with self.assertRaises(m.Refusal):
                    m.empty_ledger(value)
        value = ledger()
        value['blocks'][0]['sample_index'] = True
        with self.assertRaises(m.Refusal):
            m.validate_ledger(value)


class LimitTests(unittest.TestCase):
    def test_existing_encoded_gate_is_exactly_262144_bytes(self):
        self.assertEqual(m.MAX_ENCODED_BYTES, 262144)
        text = 'x' * (262144 - 2)
        self.assertEqual(len(m.canonical(text, m.MAX_ENCODED_BYTES)), 262144)
        with self.assertRaises(m.Refusal):
            m.canonical(text + 'x', m.MAX_ENCODED_BYTES)
        value = ledger()
        value['blocks'][0]['zlib_base64'] = 'A' * 262144
        with mock.patch.object(m, '_decode_block', side_effect=AssertionError('decompression before encoded gate')):
            with self.assertRaisesRegex(m.Refusal, 'encoded ledger byte limit'):
                m.validate_ledger(value)

    def test_each_of_five_streams_keeps_512_limit(self):
        for key in m.STREAMS:
            with self.subTest(stream=key):
                values = []
                for _ in range(32):
                    value = sample()
                    value[key] = [dict(item=index) for index in range(16)]
                    values.append(value)
                accepted = ledger(values)
                self.assertEqual(m.validate_ledger(accepted)['stream_counts'][key], 512)
                final = sample()
                final[key] = [dict(item=512)]
                with self.assertRaises(m.Refusal):
                    ledger(values + [final])

    def test_exit_and_topology_keep_shared_sixteen_event_limit(self):
        value = sample()
        value['exit_boundary_evidence'] = [dict(seq=i) for i in range(8)]
        value['topology_evidence'] = [dict(seq=i) for i in range(8)]
        m.validate_ledger(ledger([value]))
        value['topology_evidence'].append(dict(seq=8))
        with self.assertRaises(m.Refusal):
            ledger([value])

    def test_sixteen_boundaries_with_all_repair_and_pending_references_remain_legal(self):
        value = sample()
        value['exit_boundary_evidence'] = [dict(seq=i + 1, pid=1800 + i) for i in range(16)]
        value['repair_records'] = [dict(event_seq=i + 1, pid=1800 + i) for i in range(16)]
        value['pending_rechecks'] = [dict(event_seq=i + 1, pid=1800 + i) for i in range(16)]
        original = streams_from_samples([value])
        decoded = m.decode_streams(m.encode_streams(original, 1))
        self.assertEqual(sum(map(len, decoded.values())), 48)
        self.assertEqual(m.canonical(decoded), m.canonical(original))

    def test_actual_decompression_is_bounded_not_only_declared_length(self):
        value = ledger()
        block = value['blocks'][0]
        bomb = b' ' * (m.MAX_BLOCK_BYTES * 8)
        block.update(raw_size=100, raw_sha256=hashlib.sha256(bomb).hexdigest(),
                     zlib_base64=base64.b64encode(zlib.compress(bomb)).decode())
        with self.assertRaisesRegex(m.Refusal, 'actual decoded block byte limit'):
            m.validate_ledger(value)

    def test_cumulative_decode_four_mib_gate_applies_even_to_tiny_compressed_blocks(self):
        value = sample()
        value['exit_boundary_evidence'] = [dict(payload='x' * 62000)]
        block = raw_block(m.canonical(value))
        encoded = m.empty_ledger(70)
        encoded['blocks'] = [dict(block, sample_index=index) for index in range(1, 71)]
        encoded['stream_counts']['exit_boundary_evidence'] = 70
        self.assertLess(len(m.canonical(encoded)), m.MAX_ENCODED_BYTES)
        with self.assertRaisesRegex(m.Refusal, 'cumulative decoded byte limit'):
            m.validate_ledger(encoded)

    def test_declared_sizes_types_and_counts_are_exact(self):
        for bad in (True, 0, -1, 65537, 1.0):
            value = ledger()
            value['blocks'][0]['raw_size'] = bad
            with self.subTest(raw_size=bad), self.assertRaises(m.Refusal):
                m.validate_ledger(value)
        for bad in (True, -1, 513, 1.0, 0):
            value = ledger()
            value['stream_counts']['exit_boundary_evidence'] = bad
            with self.subTest(count=bad), self.assertRaises(m.Refusal):
                m.validate_ledger(value)


class CorruptionTests(unittest.TestCase):
    def test_unknown_fields_or_reference_modes_are_not_ignored(self):
        for where, key in (('ledger', 'extra'), ('block', 'block_ref'), ('counts', 'sixth_stream')):
            value = ledger()
            target = value if where == 'ledger' else value['blocks'][0] if where == 'block' else value['stream_counts']
            target[key] = 0
            with self.subTest(where=where), self.assertRaises(m.Refusal):
                m.validate_ledger(value)

    def test_duplicate_reordered_and_out_of_scope_sample_references(self):
        for mutation in ('duplicate', 'reverse', 'unknown', 'negative'):
            value = ledger([one_sample(), one_sample()])
            if mutation == 'duplicate':
                value['blocks'][1]['sample_index'] = 1
            elif mutation == 'reverse':
                value['blocks'].reverse()
            elif mutation == 'unknown':
                value['blocks'][1]['sample_index'] = 3
            else:
                value['blocks'][0]['sample_index'] = -1
            with self.subTest(mutation=mutation), self.assertRaises(m.Refusal):
                m.validate_ledger(value)

    def test_bad_source_references_are_rejected_before_encoding(self):
        for mutation in ('reversed', 'foreign', 'bool', 'missing'):
            streams = streams_from_samples([one_sample(), one_sample()])
            rows = streams['exit_boundary_evidence']
            if mutation == 'reversed':
                rows.reverse()
            elif mutation == 'foreign':
                rows[0]['reference'] = 'other-job'
            elif mutation == 'bool':
                rows[0]['sample_index'] = True
            else:
                del rows[0]['event']
            with self.subTest(mutation=mutation), self.assertRaises(m.Refusal):
                m.encode_streams(streams, 2)

    def test_corrupt_hash_size_and_base64(self):
        for field, bad in (('raw_sha256', 'f' * 64), ('raw_sha256', 'A' * 64),
                           ('raw_size', 1), ('zlib_base64', '!invalid'), ('zlib_base64', 'eA==\n')):
            value = ledger()
            value['blocks'][0][field] = bad
            with self.subTest(field=field, bad=bad), self.assertRaises(m.Refusal):
                m.validate_ledger(value)

    def test_zlib_truncation_tail_concatenation_and_corruption(self):
        original = ledger()
        packed = base64.b64decode(original['blocks'][0]['zlib_base64'])
        variants = [packed[:-1], packed + b'junk', packed + zlib.compress(b'{}'), b'bad-zlib']
        for bad in variants:
            value = copy.deepcopy(original)
            value['blocks'][0]['zlib_base64'] = base64.b64encode(bad).decode()
            with self.subTest(length=len(bad)), self.assertRaises(m.Refusal):
                m.validate_ledger(value)

    def test_decoded_duplicate_keys_noncanonical_json_and_unknown_stream(self):
        canonical = m.canonical(one_sample())
        unknown = dict(one_sample(), sixth_stream=[])
        variants = [b'{"exit_boundary_evidence":[],"exit_boundary_evidence":[]}',
                    b' ' + canonical, m.canonical(unknown), b'{"x":NaN}']
        for raw in variants:
            value = ledger()
            value['blocks'][0] = raw_block(raw)
            with self.subTest(length=len(raw)), self.assertRaises(m.Refusal):
                m.validate_ledger(value)


class AtomicReplacementTests(unittest.TestCase):
    def state(self):
        return {'global': m.empty_ledger(10), 'job': m.empty_ledger()}

    def test_prepare_and_commit_return_complete_replacement_without_mutation(self):
        old = self.state()
        original = copy.deepcopy(old)
        transaction = m.prepare_atomic_append(old, one_sample())
        self.assertEqual(old, original)
        new = m.commit_prepared(old, transaction)
        self.assertEqual(old, original)
        self.assertEqual((new['global']['samples'], new['job']['samples']), (11, 1))
        self.assertEqual(new['global']['blocks'][0]['sample_index'], 11)
        self.assertEqual(new['job']['blocks'][0]['sample_index'], 1)
        transaction['replacement']['global']['samples'] = 999
        self.assertEqual(new['global']['samples'], 11)

    def test_second_job_limit_refusal_leaves_both_old_ledgers_unchanged(self):
        values = []
        for _ in range(32):
            row = sample()
            row['pending_rechecks'] = [dict(i=i) for i in range(16)]
            values.append(row)
        state = {'global': m.empty_ledger(), 'job': ledger(values)}
        original = copy.deepcopy(state)
        addition = sample()
        addition['pending_rechecks'] = [dict(i=513)]
        with self.assertRaises(m.Refusal):
            m.prepare_atomic_append(state, addition)
        self.assertEqual(state, original)

    def test_timeout_between_two_preparations_does_not_partially_commit(self):
        state = self.state()
        original = copy.deepcopy(state)
        append = m._append_ledger
        calls = []
        def interrupted(*args):
            calls.append(1)
            if len(calls) == 2:
                raise TimeoutError('simulated original owner deadline')
            return append(*args)
        with mock.patch.object(m, '_append_ledger', side_effect=interrupted):
            with self.assertRaises(TimeoutError):
                m.prepare_atomic_append(state, one_sample())
        self.assertEqual(len(calls), 2)
        self.assertEqual(state, original)

    def test_commit_interrupt_never_mutates_prior_or_prepared_state(self):
        state = self.state()
        transaction = m.prepare_atomic_append(state, one_sample())
        original, prepared = copy.deepcopy(state), copy.deepcopy(transaction)
        calls = []
        def stop():
            calls.append(1)
            if len(calls) == 4:
                raise TimeoutError('simulated interruption')
        with self.assertRaises(TimeoutError):
            m.commit_prepared(state, transaction, check=stop)
        self.assertEqual(state, original)
        self.assertEqual(transaction, prepared)

    def test_stale_state_and_changed_replacement_are_rejected(self):
        for mutation in ('old', 'prepared'):
            state = self.state()
            transaction = m.prepare_atomic_append(state, one_sample())
            if mutation == 'old':
                state['global']['samples'] += 1
            else:
                transaction['replacement']['global']['samples'] += 1
            before = copy.deepcopy(state)
            with self.subTest(mutation=mutation), self.assertRaises(m.Refusal):
                m.commit_prepared(state, transaction)
            self.assertEqual(state, before)

    def test_rehashed_forgery_cannot_rewrite_history_or_disagree_between_scopes(self):
        for mutation in ('history', 'new_sample'):
            state = {'global': ledger(), 'job': ledger()}
            transaction = m.prepare_atomic_append(state, one_sample())
            if mutation == 'history':
                different = one_sample()
                different['exit_boundary_evidence'][0]['pid'] = 888
                transaction['replacement']['global']['blocks'][0] = raw_block(m.canonical(different), 1)
            else:
                different = one_sample()
                different['exit_boundary_evidence'][0]['pid'] = 999
                transaction['replacement']['global']['blocks'][-1] = raw_block(m.canonical(different), 2)
            rehash(transaction)
            with self.subTest(mutation=mutation), self.assertRaises(m.Refusal):
                m.commit_prepared(state, transaction)

    def test_empty_sample_advances_both_counters_without_fabricating_events(self):
        state = self.state()
        new = m.commit_prepared(state, m.prepare_atomic_append(state, sample()))
        self.assertEqual((new['global']['samples'], new['job']['samples']), (11, 1))
        self.assertEqual(new['global']['blocks'], [])
        self.assertEqual(new['job']['blocks'], [])


if __name__ == '__main__':
    unittest.main()
