"""Manufactured log/state cases only; no solver, compiler, or process."""
import copy
import io
import unittest

import a1b2a3_gate_readback as rb
import test_a1b2a3_prefix_forward_readback as fixtures


def gate(jt, *, passed=False):
    start = 1 if jt == 1 else 279
    value = rb.REQUESTED_EPS / 2 if passed else .001
    return dict(event='GATE', seq=jt, it=1, jt=jt,
        active_before=start, active_after=279, groups=371-start, loop_solved=92,
        zero_zero=0, zero_nonzero=0, nonfinite_ratio=0, nonfinite_einn=0,
        relative_argmax_group=start, update_argmax_group=start, flux_argmax_group=start,
        state=int(passed), maxinr=740, epsilon_actual=rb.REQUESTED_EPS,
        einn=value, max_group_relative_update=value, update_inf=value, flux_inf=1.,
        whole_active_relative_update=value, branch='pass' if passed else 'continue')


def records(last=60, *, passed=False, paired=None):
    paired = fixtures.forward_records() if paired is None else copy.deepcopy(paired)
    result = []; index = 0; forward_seq = 0
    for jt in range(1, last+1):
        while index < len(paired) and paired[index][1]['jt'] == jt:
            prefix, row = paired[index]; index += 1
            if jt == last and passed and row['event'] == 'UPDATE' and row['solved']:
                row.update(update_inf=rb.REQUESTED_EPS/2,
                           max_group_relative_update=rb.REQUESTED_EPS/2,
                           whole_block_relative_update=rb.REQUESTED_EPS/2)
            result.append((prefix, row))
            if prefix == rb.old.PREFIX:
                forward_seq = row['seq']
        result.append((rb.PREFIX, gate(jt, passed=passed and jt == last)))
    if passed and last < 30:
        result.append((rb.old.PREFIX, dict(event='EARLY_NATURAL_END', seq=forward_seq+1,
            it=1, jt=last, window_complete=0, scientific_admitted=0, reason='natural_IT1_exit')))
    result.append((rb.PREFIX, dict(event='STOP', seq=last+1, it=1, jt=last, gates=last,
        window_complete=int(last == 60), inner_passed=int(passed), scientific_admitted=0,
        reason='natural_inner' if passed else 'cap')))
    return result


def where(rows, event='GATE', jt=30):
    return next(i for i, (p, r) in enumerate(rows) if p == rb.PREFIX and r['event'] == event and r['jt'] == jt)


class GateReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paired = fixtures.forward_records()
        cls.rows = records(paired=cls.paired)
        cls.raw = fixtures.encode(cls.rows)

    def read(self, rows=None, **kwargs):
        return rb.read_stream(io.BytesIO(self.raw if rows is None else fixtures.encode(rows)), **kwargs)

    def mutate(self, field, value, jt=30):
        rows = copy.deepcopy(self.rows); rows[where(rows, jt=jt)][1][field] = value
        return rows

    def test_cap_keeps_actual_false_branch_and_original_four_checkpoints(self):
        got = self.read()
        self.assertTrue(got['gate_window_complete'] and got['original_window_complete'])
        self.assertTrue(got['finite_gate_qualified'] and got['observation_cap_reached'])
        self.assertFalse(got['actual_inner_passed'] or got['finite_gate_pass'])
        self.assertEqual([x['jt'] for x in got['forward_checkpoints']], [1, 10, 20, 30])
        self.assertEqual((len(got['gates']), got['gates'][-1]['state']), (60, 0))
        self.assertEqual(got['scientific_acceptance'], 'INDETERMINATE')

    def test_natural_boundaries_29_30_31_60(self):
        for jt in (1, 29, 30, 31, 60):
            with self.subTest(jt=jt):
                got = self.read(records(jt, passed=True, paired=self.paired))
                self.assertTrue(got['finite_gate_pass'])
                self.assertEqual(got['original_window_complete'], jt >= 30)
                self.assertEqual(got['observation_cap_reached'], jt == 60)
                self.assertFalse(got['native_evidence_authenticated'] or got['execution_admitted'])

    def test_old_window_alone_is_not_gate_completion(self):
        with self.assertRaises(rb.Refusal): self.read(self.paired)
        rows = [x for x in self.rows if x[1]['jt'] <= 30]
        with self.assertRaises(rb.Refusal): self.read(rows)
        got = self.read(rows, require_complete=False)
        self.assertTrue(got['original_window_complete'])
        self.assertFalse(got['gate_window_complete'] or got['finite_gate_pass'])

    def test_missing_duplicate_or_reordered_gate(self):
        for kind in ('missing', 'duplicate', 'before_end'):
            rows = copy.deepcopy(self.rows); i = where(rows, jt=20)
            if kind == 'missing': del rows[i]
            elif kind == 'duplicate': rows.insert(i, copy.deepcopy(rows[i]))
            else: rows[i-1], rows[i] = rows[i], rows[i-1]
            with self.subTest(kind=kind), self.assertRaises(rb.Refusal): self.read(rows)

    def test_gate30_cannot_precede_original_window_end(self):
        rows = copy.deepcopy(self.rows); i = where(rows)
        rows.insert(i-2, rows.pop(i))
        with self.assertRaises(rb.Refusal): self.read(rows)

    def test_range_counts_argument_and_actual_eps_refused(self):
        for key, value in (('active_before', 280), ('active_after', 280), ('groups', 91),
            ('loop_solved', 91), ('relative_argmax_group', 278), ('state', 3),
            ('maxinr', 60), ('epsilon_actual', 5e-8), ('einn', .002),
            ('whole_active_relative_update', .005), ('nonfinite_einn', 1)):
            with self.subTest(key=key), self.assertRaises(rb.Refusal): self.read(self.mutate(key, value))

    def test_outer_and_inner_overrun_or_false_natural_branch(self):
        for key, value in (('it', 2), ('jt', 61), ('seq', 31), ('branch', 'pass')):
            with self.subTest(key=key), self.assertRaises(rb.Refusal): self.read(self.mutate(key, value))

    def test_native_pass_with_zero_zero_is_observed_but_not_qualified(self):
        rows = records(31, passed=True, paired=self.paired)
        row = rows[where(rows, jt=31)][1]
        row.update(zero_zero=1, nonfinite_ratio=1)
        got = self.read(rows)
        self.assertTrue(got['actual_inner_passed'])
        self.assertFalse(got['numerical_flags_clean'] or got['finite_gate_pass'])

    def test_finite_negative_aggregate_is_never_a_native_pass(self):
        rows = records(31, passed=True, paired=self.paired)
        rows[where(rows, jt=31)][1].update(zero_zero=1, nonfinite_ratio=1, einn=-.5)
        with self.assertRaises(rb.Refusal): self.read(rows)

    def test_each_zero_counter_must_be_nonnegative(self):
        for key in ('zero_zero', 'zero_nonzero'):
            rows = self.mutate(key, -1, jt=60)
            other = 'zero_nonzero' if key == 'zero_zero' else 'zero_zero'
            rows[where(rows, jt=60)][1][other] = 1
            with self.subTest(key=key), self.assertRaises(rb.Refusal): self.read(rows)

    def test_scaled_gate_norms_cannot_hide_behind_unchanged_ratio(self):
        for jt in (1, 2, 30):
            rows = copy.deepcopy(self.rows); row = rows[where(rows, jt=jt)][1]
            row['update_inf'] *= 2; row['flux_inf'] *= 2
            with self.subTest(jt=jt), self.assertRaises(rb.Refusal): self.read(rows)

    def test_nonzero_over_zero_and_nonfinite_aggregate(self):
        rows = self.mutate('zero_nonzero', 1, jt=60)
        row = rows[where(rows, jt=60)][1]
        row.update(nonfinite_ratio=1, nonfinite_einn=1, einn=-1.)
        got = self.read(rows)
        self.assertFalse(got['finite_gate_qualified'] or got['actual_inner_passed'])

    def test_all_nonfinite_group_sentinel_and_counter_bounds(self):
        rows = copy.deepcopy(self.rows); row = rows[where(rows, jt=60)][1]
        row.update(zero_zero=92, nonfinite_ratio=92, nonfinite_einn=1, einn=-1.,
                   max_group_relative_update=-1., relative_argmax_group=0,
                   update_inf=0., flux_inf=0., whole_active_relative_update=0.)
        self.assertFalse(self.read(rows)['finite_gate_qualified'])
        for key, value in (('zero_zero', 93), ('relative_argmax_group', 279),
                           ('max_group_relative_update', 0.)):
            bad = copy.deepcopy(rows); bad[where(bad, jt=60)][1][key] = value
            with self.subTest(key=key), self.assertRaises(rb.Refusal): self.read(bad)

    def test_missing_early_end_and_late_data(self):
        rows = records(29, passed=True, paired=self.paired)
        del rows[-2]
        with self.assertRaises(rb.Refusal): self.read(rows)
        with self.assertRaises(rb.Refusal): self.read(self.rows + [self.rows[-1]])
        with self.assertRaises(rb.Refusal): self.read(self.rows + [self.paired[0]])

    def test_stop_cannot_invent_science_pass_or_maxinr_exhaustion(self):
        for key, value in (('scientific_admitted', 1), ('inner_passed', 1),
            ('window_complete', 0), ('gates', 59), ('reason', 'maxinr')):
            rows = copy.deepcopy(self.rows); rows[-1][1][key] = value
            with self.subTest(key=key), self.assertRaises(rb.Refusal): self.read(rows)

    def test_parser_exact_fields_nonfinite_and_protocol(self):
        line = fixtures.encode([(rb.PREFIX, gate(1))]).decode().strip()
        for bad in (line+' seq=1', line+' x=0', line.replace(rb.PREFIX, 'SPOT_INNER_GATE_V2'),
                    line.replace('einn=1.00000000000000002e-03', 'einn=NaN')):
            with self.subTest(bad=bad[-70:]), self.assertRaises(rb.Refusal): rb.parse_record(bad)

    def test_truncation_partial_readback_never_qualifies(self):
        with self.assertRaises(rb.Refusal): rb.read_stream(io.BytesIO(self.raw[:-1]))
        got = rb.read_stream(io.BytesIO(self.raw[:-1]), require_complete=False)
        self.assertTrue(got['trailing_partial_line'])
        self.assertFalse(got['gate_window_complete'])

    def test_budget_callback_and_raw_hash(self):
        calls = []
        got = self.read(check=lambda: calls.append(1))
        self.assertGreater(len(calls), 3000)
        import hashlib
        self.assertEqual(got['log_sha256'], hashlib.sha256(self.raw).hexdigest())
        self.assertLess(got['gate_bytes'], rb.MAX_GATE_BYTES)

    def test_producer_and_reader_contract_agree(self):
        import prefix_forward_gate_recipe as producer
        protocol = producer.protocol(producer.ON)
        self.assertEqual(rb.PREFIX, protocol['stream'])
        self.assertEqual(rb.FIELDS['GATE'], {'event', 'branch'} |
            set(protocol['gate_integer_fields']) | set(protocol['gate_real_fields']))
        self.assertEqual(rb.FIELDS['STOP'], {'event', 'reason'} | set(protocol['stop_integer_fields']))
        self.assertEqual((rb.LAST, rb.MAX_GATE_BYTES, rb.MAX_GATE_EVENTS),
            (protocol['active_window']['inner_last'], protocol['scalar_byte_cap'], protocol['scalar_event_cap']))
        self.assertEqual((rb.old.MAX_STREAM_BYTES, rb.old.MAX_EVENTS),
            (protocol['combined_byte_cap'], protocol['combined_event_cap']))
