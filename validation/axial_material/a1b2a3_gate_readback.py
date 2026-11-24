"""Bounded, offline replay of gate60 witnesses and the unchanged JT1--30 pair.

A native branch is an observation, never physics admission. In particular a
finite aggregate can hide nonfinite per-group divisions in the original MAX.
"""
from __future__ import annotations

import hashlib
import math
import struct

import a1b2a3_prefix_forward_readback as old

PREFIX = 'SPOT_INNER_GATE_V1'
need, Refusal = old.need, old.Refusal
MAX_GATE_BYTES = 128 * 1024
MAX_GATE_EVENTS = 64
LAST = 60
COMMON = {'event', 'seq', 'it', 'jt'}
FLOATS = {'epsilon_actual', 'einn', 'max_group_relative_update',
          'update_inf', 'flux_inf', 'whole_active_relative_update'}
FIELDS = {
    'GATE': COMMON | FLOATS | {'active_before', 'active_after', 'groups',
        'loop_solved', 'zero_zero', 'zero_nonzero', 'nonfinite_ratio',
        'nonfinite_einn', 'relative_argmax_group', 'update_argmax_group',
        'flux_argmax_group', 'state', 'maxinr', 'branch'},
    'STOP': COMMON | {'gates', 'window_complete', 'inner_passed',
        'scientific_admitted', 'reason'},
}
REQUESTED_EPS = struct.unpack('f', struct.pack('f', 5e-8))[0]


def parse_record(line):
    need(line.startswith(PREFIX + ' '), 'exact gate protocol required')
    rest = line[len(PREFIX):]; fields = {}; end = 0
    for match in old.legacy.TOKEN.finditer(rest):
        need(not rest[end:match.start()].strip(), 'malformed gate token')
        key, value = match.groups()
        need(key not in fields, 'duplicate gate field')
        fields[key] = value; end = match.end()
    need(not rest[end:].strip(), 'unparsed gate suffix')
    event = fields.get('event')
    need(event in FIELDS and set(fields) == FIELDS[event], 'exact gate event fields')
    row = {'event': event}
    for key, value in fields.items():
        if key == 'event':
            continue
        if key in ('branch', 'reason'):
            allowed = ('pass', 'continue') if key == 'branch' else ('natural_inner', 'cap')
            need(value in allowed, 'gate enum')
            row[key] = value
        elif key in FLOATS:
            try:
                number = float(value)
            except ValueError as exc:
                raise Refusal('invalid gate float') from exc
            need(math.isfinite(number) and number >= -1, 'finite gate value or sentinel required')
            row[key] = number
        else:
            need(len(value) <= 10 and old.legacy.INTEGER.fullmatch(value) is not None,
                 'gate integer required')
            row[key] = int(value)
    return row


class Reader:
    def __init__(self):
        self.original = old.legacy.Reader(); self.forward = old.Reader()
        self.gates = []; self.events = 0; self.stop = None

    def original_record(self, row):
        need(self.stop is None, 'old record after final gate STOP')
        event, jt = row['event'], row['jt']
        need(jt <= 30, 'old diagnostic beyond preserved window')
        if event == 'BEGIN':
            need(jt == len(self.gates) + 1, 'next BEGIN before actual previous gate')
            need(not self.gates or self.gates[-1]['branch'] == 'continue', 'BEGIN after natural pass')
        else:
            need(jt == len(self.gates) + 1, 'old record after same sweep gate')
        self.forward.before_original(row, self.original)
        self.original.consume(row)

    def forward_record(self, row):
        need(self.stop is None, 'forward record after final gate STOP')
        if row['event'] == 'EARLY_NATURAL_END':
            need(bool(self.gates) and self.gates[-1]['branch'] == 'pass'
                 and self.gates[-1]['jt'] == row['jt'] < 30, 'early end needs actual pass')
        else:
            need(row['jt'] == len(self.gates) + 1, 'forward record after actual gate')
        self.forward.consume(row, self.original)

    def consume(self, row):
        self.events += 1
        need(self.stop is None and row['seq'] == self.events <= MAX_GATE_EVENTS,
             'gate sequence or event after STOP')
        need(row['it'] == 1 and 1 <= row['jt'] <= LAST, 'gate outside IT1/JT60')
        if row['event'] == 'STOP':
            need(bool(self.gates), 'STOP without gate')
            last = self.gates[-1]
            passed = last['branch'] == 'pass'
            need(row['jt'] == last['jt'] and row['gates'] == len(self.gates), 'STOP gate count')
            need(row['scientific_admitted'] == 0 and row['inner_passed'] == int(passed),
                 'STOP cannot grant physics or change actual branch')
            need(row['window_complete'] == int(row['jt'] == LAST), 'STOP observation extent')
            need(row['reason'] == ('natural_inner' if passed else 'cap'), 'STOP branch reason')
            need(passed or row['jt'] == LAST, 'cap before JT60')
            if row['jt'] < 30:
                need(self.forward.early is not None, 'missing original early natural end')
            else:
                need(self.forward.closed and self.original.window_closed, 'missing old paired window')
            self.stop = row
            return
        need(row['jt'] == len(self.gates) + 1, 'missing or repeated GATE')
        need(not self.gates or self.gates[-1]['branch'] == 'continue', 'GATE after natural pass')
        before, after = row['active_before'], row['active_after']
        need(1 <= before <= after <= 279, 'loop active range must be retained')
        need(before == (1 if not self.gates else self.gates[-1]['active_after']), 'active range continuity')
        need(row['groups'] == 371 - before and row['loop_solved'] == 92, 'actual group solve/ratio count')
        need(row['maxinr'] == 740 and row['epsilon_actual'] == REQUESTED_EPS,
             'original MAXINR and real EPSINR must stay fixed')
        count = row['groups']
        need(row['zero_zero'] >= 0 and row['zero_nonzero'] >= 0, 'individual zero counters')
        need(0 <= row['zero_zero'] + row['zero_nonzero'] <= row['nonfinite_ratio'] <= count,
             'zero denominator and nonfinite division counters')
        need(row['nonfinite_einn'] in (0, 1), 'aggregate finite flag')
        need((row['einn'] == -1) == bool(row['nonfinite_einn']), 'aggregate sentinel')
        need(row['nonfinite_einn'] or row['einn'] >= 0, 'nonnegative finite aggregate')
        for key in ('update_inf', 'flux_inf'):
            need(row[key] >= 0, 'nonnegative actual norm')
        for key in ('update_argmax_group', 'flux_argmax_group'):
            need(before <= row[key] <= 370, 'norm argmax active range')
        finite = count - row['nonfinite_ratio']
        if finite:
            need(row['max_group_relative_update'] >= 0 and before <= row['relative_argmax_group'] <= 370,
                 'finite group maximum witness')
        else:
            need(row['max_group_relative_update'] == -1 and row['relative_argmax_group'] == 0,
                 'all nonfinite group sentinel')
        expected = old.legacy.ratio(row['update_inf'], row['flux_inf'])
        need(old.legacy.close_ratio(row['whole_active_relative_update'], expected), 'active norm ratio')
        passed = not row['nonfinite_einn'] and row['einn'] < row['epsilon_actual']
        need(row['branch'] == ('pass' if passed else 'continue') and row['state'] == int(passed),
             'actual original comparison and state')
        if row['nonfinite_ratio'] == 0:
            need(row['nonfinite_einn'] == 0 and old.bits(row['einn']) == old.bits(row['max_group_relative_update']),
                 'actual finite reduction maximum')
        if row['jt'] <= 30:
            need(self.original.current is None and self.original.last is not None
                 and self.original.last['jt'] == row['jt'] and self.forward.pending is None,
                 'GATE must follow complete original sweep')
            need(before == self.original.last['active_from'], 'original/GATE active range')
            need(row['jt'] != 30 or (self.original.window_closed and self.forward.closed),
                 'JT30 GATE must follow both preserved WINDOW_END records')
            need(old.bits(row['update_inf']) == old.bits(self.original.updates[0]['update_inf']),
                 'same absolute update; frozen groups have zero update')
            if before in (1, 279):
                block = self.original.updates[0 if before == 1 else 2]
                need(old.bits(row['flux_inf']) == old.bits(block['flux_inf']) and
                     old.bits(row['whole_active_relative_update']) == old.bits(block['whole_block_relative_update']),
                     'same active flux and norm ratio in preserved partition')
            if row['nonfinite_ratio'] == 0:
                need(old.bits(row['einn']) == old.bits(self.original.updates[0]['max_group_relative_update']),
                     'same physical P0 finite gate and diagnostic maximum')
        else:
            need(self.original.window_closed and self.forward.closed, 'later gate before original window')
        self.gates.append(row)

    def finish(self, require_complete=True):
        complete = self.stop is not None
        need(complete or not require_complete, 'missing gate terminal; old WINDOW_END is insufficient')
        clean = bool(self.gates) and all(not any(r[k] for k in
            ('zero_zero', 'zero_nonzero', 'nonfinite_ratio', 'nonfinite_einn')) for r in self.gates)
        return dict(schema='SPOT_INNER_GATE_READBACK_V1',
            status='PASS_OFFLINE_PROTOCOL_ONLY' if complete else 'INCOMPLETE_NOT_QUALIFIED',
            gate_window_complete=complete, observation_cap_reached=bool(self.stop and self.stop['jt'] == LAST),
            actual_inner_passed=bool(self.stop and self.stop['inner_passed']),
            finite_gate_qualified=bool(complete and clean),
            finite_gate_pass=bool(complete and clean and self.stop['inner_passed']),
            original_window_complete=self.original.window_closed and self.forward.closed,
            original_v1=self.original.finish(), forward_checkpoints=self.forward.checkpoints,
            gates=self.gates, terminal=self.stop, numerical_flags_clean=clean,
            native_evidence_authenticated=False, scientific_acceptance='INDETERMINATE',
            execution_admitted=False, transport_started=False,
            limitations=['Scalar protocol replay cannot authenticate a native run.',
                'The first outer iteration and an inner pass cannot establish final convergence.',
                'Nonfinite group divisions disqualify a finite aggregate pass.'])


def read_stream(stream, *, check=lambda: None, require_complete=True):
    need(callable(check), 'budget callback required')
    reader = Reader(); total = diagnostic = events = gate_bytes = 0
    digest = hashlib.sha256(); partial = False
    while True:
        check(); raw = stream.readline(old.MAX_LINE_BYTES + 1)
        need(type(raw) is bytes, 'binary log stream required')
        if not raw:
            break
        total += len(raw); digest.update(raw)
        need(total <= old.MAX_LOG_BYTES and len(raw) <= old.MAX_LINE_BYTES, 'bounded log and line')
        stripped = raw.lstrip(b' \t')
        if not stripped.startswith((b'SPOT_EQUATION_', b'SPOT_PREFIX_', b'SPOT_INNER_')):
            continue
        diagnostic += len(raw); events += 1
        need(diagnostic <= old.MAX_STREAM_BYTES and events <= old.MAX_EVENTS, 'joint diagnostic caps')
        if not raw.endswith(b'\n'):
            need(not require_complete and not stream.readline(old.MAX_LINE_BYTES + 1), 'truncated diagnostic')
            partial = True; break
        try:
            text = stripped.decode('ascii').strip()
        except UnicodeDecodeError as exc:
            raise Refusal('ASCII diagnostic required') from exc
        if text.startswith(old.legacy.PREFIX + ' '):
            reader.original_record(old.legacy.parse_record(text))
        elif text.startswith(old.PREFIX + ' '):
            reader.forward_record(old.parse_record(text))
        else:
            gate_bytes += len(raw)
            need(gate_bytes <= MAX_GATE_BYTES, 'gate byte cap')
            reader.consume(parse_record(text))
    check(); result = reader.finish(require_complete)
    need(not partial or not result['gate_window_complete'], 'fragment after terminal')
    result.update(log_bytes=total, log_sha256=digest.hexdigest(), diagnostic_bytes=diagnostic,
                  combined_events=events, gate_bytes=gate_bytes, trailing_partial_line=partial)
    return result
