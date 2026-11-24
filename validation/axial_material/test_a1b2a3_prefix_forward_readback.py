"""Pure manufactured protocol checks; no child, compiler, or transport run."""
from __future__ import annotations

import copy
import io
import math
import unittest
from unittest.mock import patch

import a1b2a3_prefix_forward_readback as rb
import test_a1b2a3_equation_criteria as fixture


def forward_records(original=None):
    """A compact norm fixture, not signed native state or a solver result."""
    original = fixture.synthetic_records() if original is None else original
    result = []; groups = []; sequence = 0
    def add(row):
        nonlocal sequence
        sequence += 1; row['seq'] = sequence
        result.append((rb.PREFIX, row))
    for old in original:
        result.append((rb.legacy.PREFIX, copy.deepcopy(old)))
        if old['event'] == 'BEGIN':
            groups = []
            if old['jt'] == 1:
                for stage in (1, 2):
                    add(dict(event='STAGE', it=1, jt=1, stage=stage,
                        scheme='first_forward_prefix', old_assembly_semantics='descriptive_only'))
        elif old['event'] == 'GROUP':
            first = old['jt'] == 1 and old['group'] <= 278
            solved = bool(old['solved_this_sweep'])
            row = dict(event='GROUP', it=1, jt=old['jt'], group=old['group'],
                solved_this_sweep=old['solved_this_sweep'], first_forward=int(first), rows=1536,
                reference='first_prefix_new_other_old', old_assembly_gate=0)
            row.update({key: 0.0 for key in rb.METRICS})
            row.update(actual_solve_defect_inf=old['actual_solve_defect_inf'],
                mixed_assembly_gap_inf=0.0 if first else old['rhs_assembly_gap_inf'],
                original_residual_inf=old['residual_inf'], original_residual_L1=old['residual_L1'],
                mixed_identity_gap_inf=0.0 if first else old['identity_gap_inf'],
                old_assembly_descriptive_inf=old['rhs_assembly_gap_inf'],
                synchronous_source_change_inf=old['source_change_inf'],
                mixed_source_change_inf=0.0 if first else old['source_change_inf'],
                mixed_source_inf=old['new_source_inf' if first else 'old_source_inf'])
            if not solved:
                row.update({key: -1.0 for key in rb.SENTINELS})
            groups.append(row); add(row)
        elif old['event'] == 'BLOCK':
            rows = groups[old['first']-1:old['last']]
            row = dict(event='BLOCK', it=1, jt=old['jt'], first=old['first'], last=old['last'],
                groups=old['groups'], solved=old['solved'], rows=1536*old['groups'],
                reference='first_prefix_new_other_old', old_assembly_gate=0)
            row.update({key: max(r[key] for r in rows) for key in rb.INF_FIELDS})
            row.update({key: math.fsum(r[key] for r in rows if key != 'mixed_assembly_gap_L1'
                or r['solved_this_sweep']) for key in rb.SUM_FIELDS})
            add(row)
        elif old['event'] == 'WINDOW_END':
            add(dict(event='WINDOW_END', it=1, jt=30, window_complete=1, scientific_admitted=0,
                reason='diagnostic_window_complete'))
    return result


def encode(records):
    return ''.join(prefix+' '+' '.join(f'{k}={v:.17e}' if type(v) is float else f'{k}={v}'
        for k, v in row.items())+'\n' for prefix, row in records).encode('ascii')


def find(records, event, *, jt=1, group=None, forward=True):
    prefix = rb.PREFIX if forward else rb.legacy.PREFIX
    return next(i for i, (p, r) in enumerate(records) if p == prefix and r['event'] == event
        and r['jt'] == jt and (group is None or r.get('group') == group))


class ReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = forward_records()
        cls.raw = encode(cls.records)

    def read(self, records=None, **kw):
        return rb.read_stream(io.BytesIO(self.raw if records is None else encode(records)), **kw)

    def mutated(self, event, field, value, **kw):
        records = copy.deepcopy(self.records)
        records[find(records, event, **kw)][1][field] = value
        return records

    def test_all_370_groups_four_checkpoints_and_stages(self):
        result = self.read(include_records=True)
        self.assertEqual(result['status'], 'PASS_OFFLINE_PROTOCOL_ONLY')
        self.assertEqual([r['jt'] for r in result['forward']['checkpoints']], [1, 10, 20, 30])
        self.assertEqual(len([r for r in result['forward_records'] if r['event'] == 'GROUP']), 1480)
        self.assertEqual(result['forward']['stages'], 2)
        self.assertFalse(result['execution_admitted'])

    def test_mixed_reference_first_prefix_and_later_old(self):
        result = self.read(include_records=True)
        rows = {(r['jt'], r['group']): r for r in result['forward_records'] if r['event'] == 'GROUP'}
        self.assertEqual(rows[1, 278]['mixed_source_change_inf'], 0)
        self.assertGreater(rows[1, 278]['synchronous_source_change_inf'], 0)
        self.assertEqual(rows[1, 279]['mixed_source_change_inf'], rows[1, 279]['synchronous_source_change_inf'])
        self.assertEqual(rows[10, 278]['mixed_assembly_gap_inf'], -1)

    def test_missing_stage_or_duplicate_is_refused(self):
        for action in ('remove', 'duplicate'):
            records = copy.deepcopy(self.records); i = find(records, 'STAGE')
            if action == 'remove': del records[i]
            else: records.insert(i, records[i])
            with self.subTest(action=action), self.assertRaises(rb.Refusal): self.read(records)

    def test_stage_late_wrong_order_and_later_iteration(self):
        for field, value in (('stage', 2), ('jt', 10), ('it', 2)):
            with self.subTest(field=field), self.assertRaises(rb.Refusal):
                self.read(self.mutated('STAGE', field, value))

    def test_missing_forward_row_even_when_sequence_repaired(self):
        records = copy.deepcopy(self.records); del records[find(records, 'GROUP', group=72)]
        seq = 0
        for prefix, row in records:
            if prefix == rb.PREFIX: seq += 1; row['seq'] = seq
        with self.assertRaisesRegex(rb.Refusal, 'missing interleaved'): self.read(records)

    def test_cross_stream_fields_and_reference_flags_refused(self):
        for field, value in (('original_residual_inf', 2.0), ('old_assembly_descriptive_inf', 1.0),
            ('actual_solve_defect_inf', 1.0), ('original_residual_L1', 9.0),
            ('synchronous_source_change_inf', 4.0), ('mixed_source_inf', 4.0),
            ('mixed_source_change_inf', 1.0), ('first_forward', 0), ('rows', 1535), ('old_assembly_gate', 1)):
            with self.subTest(field=field), self.assertRaises(rb.Refusal):
                self.read(self.mutated('GROUP', field, value, group=1))

    def test_later_reference_and_frozen_sentinels(self):
        for field in rb.SENTINELS:
            with self.subTest(field=field), self.assertRaises(rb.Refusal):
                self.read(self.mutated('GROUP', field, 0.0, jt=10, group=1))
        with self.assertRaises(rb.Refusal):
            self.read(self.mutated('GROUP', 'mixed_identity_gap_inf', 1.0, group=279))

    def test_all_block_reductions_checked(self):
        for field in rb.INF_FIELDS + rb.SUM_FIELDS:
            with self.subTest(field=field), self.assertRaises(rb.Refusal):
                self.read(self.mutated('BLOCK', field, 100000.0))

    def test_unknown_nonfinite_duplicate_and_wrong_marker(self):
        for value in (float('nan'), float('inf'), -2.0):
            with self.subTest(value=value), self.assertRaises(rb.Refusal):
                self.read(self.mutated('GROUP', 'physical_assembly_gap_inf', value, group=1))
        line = encode([self.records[find(self.records, 'STAGE')]]).decode().strip()
        for changed in (line+' stage=1', line+' extra=1', line.replace(rb.PREFIX, 'SPOT_PREFIX_FORWARD_V2')):
            with self.subTest(changed=changed), self.assertRaises(rb.Refusal): rb.parse_record(changed)

    def test_partial_and_window_omission_refused(self):
        with self.assertRaises(rb.Refusal): rb.read_stream(io.BytesIO(self.raw[:-1]))
        with self.assertRaises(rb.Refusal): self.read(self.records[:-1])
        with self.assertRaises(rb.Refusal): self.read(self.records[:-2]+self.records[-1:])

    def test_early_natural_end_is_explicitly_incomplete(self):
        records = copy.deepcopy(self.records[:find(self.records, 'END', forward=False)+1])
        seq = sum(p == rb.PREFIX for p, _ in records)+1
        records.append((rb.PREFIX, dict(event='EARLY_NATURAL_END', seq=seq, it=1, jt=1,
            window_complete=0, scientific_admitted=0, reason='natural_IT1_exit')))
        with self.assertRaises(rb.Refusal): self.read(records)
        result = self.read(records, require_complete=False)
        self.assertEqual(result['status'], 'INCOMPLETE_NOT_QUALIFIED')
        self.assertEqual([r['jt'] for r in result['forward']['checkpoints']], [1])

    def test_trace_error_late_event_or_claimed_science_refused(self):
        with self.assertRaises(rb.Refusal): self.read(self.records+self.records[-1:])
        with self.assertRaises(rb.Refusal): self.read(self.mutated('WINDOW_END', 'scientific_admitted', 1, jt=30))
        for prefix in (rb.PREFIX, rb.legacy.PREFIX, 'SPOT_PREFIX_CONTROL_V1'):
            with self.subTest(prefix=prefix), self.assertRaises(rb.Refusal):
                rb.read_stream(io.BytesIO((prefix+' event=ERROR reason=bad\n').encode()))

    def test_resource_caps_and_callback(self):
        for name in ('MAX_EVENTS', 'MAX_STREAM_BYTES', 'MAX_LOG_BYTES', 'MAX_LINE_BYTES'):
            with self.subTest(name=name), patch.object(rb, name, 3), self.assertRaises(rb.Refusal): self.read()
        calls = []
        self.read(check=lambda: calls.append(1))
        self.assertGreater(len(calls), 3000)

    def test_loop_cannot_freeze(self):
        with self.assertRaisesRegex(rb.Refusal, 'loop freeze'):
            self.read(forward_records(fixture.synthetic_records(280)))

    def test_tiny_norm_no_floor(self):
        self.assertFalse(rb.legacy.sum_matches(1e-30, [1e-100, 2e-100]))


if __name__ == '__main__':
    unittest.main()
