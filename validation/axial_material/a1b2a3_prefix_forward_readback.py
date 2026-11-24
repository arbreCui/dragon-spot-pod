"""Strict, bounded replay of the first-forward candidate; never runs a solver.

The native diagnostic publishes norms, not signed row vectors.  Protocol and
cross-stream checks authenticate their relationships only; native provenance
and the tested all-row producer remain an enclosing Host responsibility.
"""
from __future__ import annotations

import hashlib
import math
import re
import struct

import a1b2a3_equation_readback as legacy

PREFIX = 'SPOT_PREFIX_FORWARD_V1'
TARGETS = legacy.TARGETS
BLOCKS = legacy.BLOCKS
MAX_LOG_BYTES = legacy.MAX_LOG_BYTES
MAX_STREAM_BYTES = legacy.MAX_STREAM_BYTES
MAX_EVENTS = legacy.MAX_EVENTS
MAX_LINE_BYTES = legacy.MAX_LINE_BYTES
Refusal = legacy.Refusal
need = legacy.need
COMMON = {'event', 'seq', 'it', 'jt'}
INF_FIELDS = ('actual_solve_defect_inf', 'mixed_assembly_gap_inf',
    'original_residual_inf', 'mixed_identity_gap_inf',
    'old_assembly_descriptive_inf', 'synchronous_source_change_inf',
    'mixed_source_change_inf', 'physical_assembly_gap_inf',
    'projection_order_gap_inf', 'mixed_source_inf')
SUM_FIELDS = ('original_residual_L1', 'mixed_assembly_gap_L1')
METRICS = set(INF_FIELDS + SUM_FIELDS)
SENTINELS = {'actual_solve_defect_inf', 'mixed_assembly_gap_inf',
    'mixed_identity_gap_inf', 'old_assembly_descriptive_inf',
    'physical_assembly_gap_inf', 'projection_order_gap_inf', 'mixed_assembly_gap_L1'}
FIELDS = {
    'STAGE': COMMON | {'stage', 'scheme', 'old_assembly_semantics'},
    'GROUP': COMMON | METRICS | {'group', 'solved_this_sweep', 'first_forward',
        'rows', 'reference', 'old_assembly_gate'},
    'BLOCK': COMMON | METRICS | {'first', 'last', 'groups', 'solved', 'rows',
        'reference', 'old_assembly_gate'},
    'WINDOW_END': COMMON | {'window_complete', 'scientific_admitted', 'reason'},
    'EARLY_NATURAL_END': COMMON | {'window_complete', 'scientific_admitted', 'reason'},
}
ENUMS = dict(scheme='first_forward_prefix', old_assembly_semantics='descriptive_only',
    reference='first_prefix_new_other_old')


def bits(value):
    return struct.pack('!d', value)


def parse_record(line):
    need(line.startswith(PREFIX+' '), 'invalid forward marker')
    rest = line[len(PREFIX):]; fields = {}; end = 0
    for match in legacy.TOKEN.finditer(rest):
        need(not rest[end:match.start()].strip(), 'malformed forward token')
        key, value = match.groups()
        need(key not in fields, 'duplicate forward field: '+key)
        fields[key] = value; end = match.end()
    need(not rest[end:].strip(), 'unparsed forward suffix')
    event = fields.get('event')
    need(event in FIELDS and set(fields) == FIELDS[event], 'forward event or exact fields differ')
    row = {'event': event}
    for key, value in fields.items():
        if key == 'event':
            continue
        if key in ENUMS or key == 'reason':
            expected = ENUMS.get(key, 'diagnostic_window_complete' if event == 'WINDOW_END'
                                  else 'natural_IT1_exit')
            need(value == expected, 'forward enum differs: '+key)
            row[key] = value
        elif key in METRICS:
            try:
                number = float(value)
            except ValueError as exc:
                raise Refusal('invalid forward float: '+key) from exc
            need(math.isfinite(number), 'nonfinite forward metric: '+key)
            need(number >= 0 or number == -1 and key in SENTINELS, 'negative forward metric: '+key)
            row[key] = number
        else:
            need(len(value) <= 10 and legacy.INTEGER.fullmatch(value) is not None,
                 'invalid forward integer: '+key)
            row[key] = int(value)
    return row


class Reader:
    def __init__(self):
        self.events = 0; self.stages = 0; self.pending = None
        self.groups = []; self.blocks = []; self.checkpoints = []
        self.closed = False; self.early = None

    def before_original(self, row, old):
        need(not self.closed and self.early is None, 'event after forward closure')
        need(self.pending is None, 'missing interleaved forward row')
        if row['event'] == 'BEGIN':
            need(row['active_from'] <= 279, 'loop freeze during forward window')
            self.groups = []; self.blocks = []
        if row['jt'] == 1 and row['event'] != 'BEGIN':
            need(self.stages == 2, 'missing first-sweep stages')
        if row['event'] in ('GROUP', 'BLOCK'):
            self.pending = row
        elif row['event'] == 'END' and row['jt'] in TARGETS:
            need(len(self.groups) == 370 and len(self.blocks) == 3,
                 'forward checkpoint missing full 370 groups or blocks')
            self.checkpoints.append(dict(it=1, jt=row['jt'], groups=370,
                blocks=list(self.blocks), solved=row['captured']))

    def consume(self, row, old):
        self.events += 1
        need(row['seq'] == self.events and self.events <= MAX_EVENTS,
             'forward sequence gap/duplicate or cap')
        need(row['it'] == 1 and 1 <= row['jt'] <= 30, 'forward outside IT1 window')
        need(not self.closed and self.early is None, 'forward event after closure')
        event = row['event']
        if event == 'STAGE':
            need(old.current and old.current['jt'] == 1 and old.phase == 'UPDATE'
                 and not old.updates and self.pending is None, 'forward STAGE timing')
            need(row['jt'] == 1 and row['stage'] == self.stages+1 <= 2,
                 'forward STAGE order or repeat')
            self.stages += 1
            return
        if event in ('WINDOW_END', 'EARLY_NATURAL_END'):
            need(self.pending is None and old.current is None and old.last
                 and old.last['jt'] == row['jt'], 'forward closure inside sweep')
            need(row['scientific_admitted'] == 0, 'scientific admission forbidden')
            if event == 'WINDOW_END':
                need(row['jt'] == 30 and row['window_complete'] == 1 and old.window_closed,
                     'forward WINDOW_END before complete original window')
                need([c['jt'] for c in self.checkpoints] == list(TARGETS), 'missing forward checkpoint')
                self.closed = True
            else:
                need(row['jt'] < 30 and row['window_complete'] == 0 and not old.window_closed,
                     'invalid early natural closure')
                self.early = row
            return
        prior = self.pending
        need(prior is not None and event == prior['event'] and row['jt'] == prior['jt'],
             'forward row must immediately follow matching original row')
        need(row['old_assembly_gate'] == 0, 'descriptive old assembly used as mixed gate')
        if event == 'GROUP':
            g = row['group']; solved = bool(prior['solved_this_sweep'])
            first = row['jt'] == 1 and g <= 278
            need(g == len(self.groups)+1 == prior['group'], 'forward GROUP order or identity')
            need(row['rows'] == 1536 and row['solved_this_sweep'] == int(solved)
                 and row['first_forward'] == int(first), 'forward GROUP rows or flags')
            for key in SENTINELS:
                need(row[key] >= 0 if solved else row[key] == -1,
                     'forward current/frozen witness: '+key)
            for a, b in (('actual_solve_defect_inf', 'actual_solve_defect_inf'),
                ('old_assembly_descriptive_inf', 'rhs_assembly_gap_inf'),
                ('original_residual_inf', 'residual_inf'), ('original_residual_L1', 'residual_L1'),
                ('synchronous_source_change_inf', 'source_change_inf')):
                need(bits(row[a]) == bits(prior[b]), 'forward/original metric differs: '+a)
            need(bits(row['mixed_source_inf']) == bits(prior['new_source_inf' if first else 'old_source_inf']),
                 'mixed source reference differs')
            need(row['mixed_source_change_inf'] == (0.0 if first else prior['source_change_inf']),
                 'mixed source-change reference differs')
            if not first:
                for a, b in (('mixed_assembly_gap_inf', 'rhs_assembly_gap_inf'),
                             ('mixed_identity_gap_inf', 'identity_gap_inf')):
                    need(bits(row[a]) == bits(prior[b]), 'later/loop mixed reference differs: '+a)
            need(row['original_residual_L1'] >= row['original_residual_inf'], 'forward residual L1 below inf')
            need(not solved or row['mixed_assembly_gap_L1'] >= row['mixed_assembly_gap_inf'],
                 'forward mixed assembly L1 below inf')
            self.groups.append(row)
        else:
            lo, hi = BLOCKS[len(self.blocks)]
            need((row['first'], row['last'], row['groups'], row['rows']) ==
                 (lo, hi, hi-lo+1, 1536*(hi-lo+1)), 'forward BLOCK identity')
            subset = self.groups[lo-1:hi]
            need(row['solved'] == prior['solved'] == sum(r['solved_this_sweep'] for r in subset),
                 'forward BLOCK solved count')
            for key in INF_FIELDS:
                need(row[key] == max(r[key] for r in subset), 'forward BLOCK maximum: '+key)
            for key in SUM_FIELDS:
                values = [r[key] for r in subset if key != 'mixed_assembly_gap_L1' or r['solved_this_sweep']]
                need(legacy.sum_matches(row[key], values), 'forward BLOCK sum: '+key)
            self.blocks.append(row)
        self.pending = None

    def finish(self, old, require_complete):
        complete = self.closed and old.window_closed
        need(complete or not require_complete and self.early is not None,
             'incomplete first-forward diagnostic window')
        return dict(complete=complete, stages=self.stages, events=self.events,
                    checkpoints=self.checkpoints, early_natural_end=self.early)


def read_stream(stream, *, check=lambda: None, include_records=False, require_complete=True):
    need(callable(check), 'budget callback required')
    old = legacy.Reader(); forward = Reader(); original_records = []; forward_records = []
    total = diagnostic = events = 0; digest = hashlib.sha256()
    while True:
        check(); raw = stream.readline(MAX_LINE_BYTES+1)
        if not raw:
            break
        need(type(raw) is bytes, 'binary stream required')
        total += len(raw); digest.update(raw)
        need(total <= MAX_LOG_BYTES and len(raw) <= MAX_LINE_BYTES, 'combined log/line cap')
        stripped = raw.lstrip(b' \t')
        if not stripped.startswith((b'SPOT_EQUATION_', b'SPOT_PREFIX_')):
            continue
        events += 1; diagnostic += len(raw)
        need(events <= MAX_EVENTS and diagnostic <= MAX_STREAM_BYTES, 'combined event/stream cap')
        need(raw.endswith(b'\n'), 'truncated diagnostic record')
        try:
            text = stripped.decode('ascii').strip()
        except UnicodeDecodeError as exc:
            raise Refusal('non-ASCII diagnostic record') from exc
        if text.startswith(legacy.PREFIX+' '):
            row = legacy.parse_record(text)
            need(row['event'] != 'TRACE_LIMIT', 'trace limit cannot qualify forward window')
            forward.before_original(row, old); old.consume(row); original_records.append(row)
        else:
            row = parse_record(text); forward.consume(row, old); forward_records.append(row)
    check(); old_summary = old.finish(); summary = forward.finish(old, require_complete)
    result = dict(schema='SPOT_PREFIX_FORWARD_READBACK_V1',
        status='PASS_OFFLINE_PROTOCOL_ONLY' if summary['complete'] else 'INCOMPLETE_NOT_QUALIFIED',
        original_v1=old_summary, forward=summary, log_bytes=total, log_sha256=digest.hexdigest(),
        diagnostic_bytes=diagnostic, combined_events=events,
        native_evidence_authenticated=False, scientific_acceptance='INDETERMINATE',
        execution_admitted=False, transport_started=False,
        limitations=['Only scalar norms are present; signed row identities cannot be reconstructed.',
            'All-row producer binding, immutable input identity and native status need Host authentication.',
            'No full output-vector equivalence or physical convergence is inferred.'])
    if include_records:
        result.update(original_records=original_records, forward_records=forward_records)
    return result
