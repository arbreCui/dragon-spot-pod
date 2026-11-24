"""Pure replay of cap80, unchanged first-30 streams, and one terminal snapshot.

No process or filesystem access.  A log cannot authenticate native execution.
Fixed cold-scale screens describe engineering observations, not physical accuracy.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
from fractions import Fraction

import a1b2a3_gate_readback as gate
import a1b2a3_gate_plan_checks as comparison
import a1b2a3_prefix_forward_criteria as criteria

old = gate.old
eq = old.legacy
Refusal = eq.Refusal
need = eq.need
PREFIX = 'SPOT_TERMINAL_V1'
LAST = 80
MAX_GATE_EVENTS = 84
TERMINAL_EVENTS = 748
MAX_STREAM_BYTES = eq.MAX_STREAM_BYTES
EXTRA_INF = ('mixed_equation_residual_inf', 'dual_residual_identity_gap_inf')
EXTRA_SUM = ('mixed_equation_residual_L1',)
EXTRA = set(EXTRA_INF + EXTRA_SUM)
COMMON = {'event', 'seq', 'it', 'jt'}
FIELDS = {
    'BEGIN': COMMON | {'active_from', 'groups', 'blocks'},
    'END': COMMON | {'groups', 'blocks', 'records', 'scientific_admitted'},
    'EQUATION_GROUP': eq.FIELDS['GROUP'],
    'EQUATION_BLOCK': eq.FIELDS['BLOCK'],
    'FORWARD_GROUP': old.FIELDS['GROUP'] | EXTRA,
    'FORWARD_BLOCK': old.FIELDS['BLOCK'] | EXTRA,
}


def contract():
    return dict(schema='SPOT_TERMINAL_CRITERIA_V1', last=LAST,
        terminal_records=TERMINAL_EVENTS, groups=370, blocks=list(eq.BLOCKS),
        original_window=[1, 10, 20, 30], original_streams_unchanged=True,
        epsilon_actual=gate.REQUESTED_EPS, strict_gate=True, maxinr=740,
        finite_norm_relation='With no nonfinite group divisions, flux infinity norm is positive and max group ratio >= recomputed whole-active ratio, allowing only the frozen four-ulp ratio comparison, without an absolute floor.',
        order='GATE, optional old EARLY_NATURAL_END, terminal BEGIN, 370 paired GROUPs, 3 paired BLOCKs, terminal END, STOP',
        fixed_scale='Each group uses its exact original positive JT1 initial_cold_rhs_scale; never a denominator floor.',
        engineering_fraction=criteria.original.FRACTION,
        residuals='Direct original and mixed-equation infinity norms each <=1% of the same fixed cold scale.',
        current_error='Current active groups: sum of solve, mixed assembly, physical assembly, projection-order and mixed identity norms <=1% fixed cold scale; original geometry and identity guards retained.',
        zero='Zero residual may qualify in a positive fixed scale. Zero cold scale never qualifies. Residual-relative error is descriptive only.',
        frozen='Current residual observations only; historical captures never provide a current solve/error witness.',
        dual_identity='gamma64*(Q+Snew+Smix+Roriginal+Rmixed)+128*minimum_subnormal, and all three norm triangle inequalities.',
        limitations=['No assembled backward-error or physical convergence claim.',
            'The first outer iteration and a natural inner pass do not establish final convergence.',
            'Scalar and aggregate records require independent producer/native provenance.'],
        scientific_acceptance='INDETERMINATE', transport_authorized=False)


def contract_sha256():
    return hashlib.sha256(json.dumps(contract(), sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _line(prefix, row):
    return prefix + ' ' + ' '.join(f'{key}={value:.17e}' if type(value) is float
        else f'{key}={value}' for key, value in row.items())


def parse_record(line):
    need(line.startswith(PREFIX + ' '), 'terminal marker')
    rest = line[len(PREFIX):]; fields = {}; end = 0
    for match in eq.TOKEN.finditer(rest):
        need(not rest[end:match.start()].strip(), 'malformed terminal token')
        key, value = match.groups()
        need(key not in fields, 'duplicate terminal field')
        fields[key] = value; end = match.end()
    need(not rest[end:].strip(), 'terminal suffix')
    event = fields.get('event')
    need(event in FIELDS and set(fields) == FIELDS[event], 'exact terminal fields')
    if event in ('BEGIN', 'END'):
        row = {'event': event}
        for key, value in fields.items():
            if key == 'event': continue
            need(len(value) <= 10 and eq.INTEGER.fullmatch(value) is not None, 'terminal integer')
            row[key] = int(value)
        return row
    forward = event.startswith('FORWARD_')
    base = {key: value for key, value in fields.items() if key not in EXTRA}
    base['event'] = event.split('_', 1)[1]
    parser, marker = (old.parse_record, old.PREFIX) if forward else (eq.parse_record, eq.PREFIX)
    row = parser(marker + ' ' + ' '.join(f'{k}={v}' for k, v in base.items()))
    row['event'] = event
    if forward:
        for key in EXTRA:
            try: value = float(fields[key])
            except ValueError as exc: raise Refusal('terminal real') from exc
            need(math.isfinite(value) and value >= 0, 'nonnegative finite terminal residual')
            row[key] = value
    return row


def _original(row):
    return dict((key, row[key]) for key in row if key not in EXTRA) | {
        'event': row['event'].split('_', 1)[1]}


def _same_snapshot(actual, prior):
    for key, value in prior.items():
        if key in ('event', 'seq'): continue
        need(old.bits(actual[key]) == old.bits(value) if type(value) is float else actual[key] == value,
            'terminal differs from same-sweep original checkpoint: ' + key)


def _pair(prior, row):
    g = prior['group']; solved = bool(prior['solved_this_sweep'])
    first = prior['jt'] == 1 and g <= 278
    need(row['group'] == g and row['solved_this_sweep'] == int(solved)
        and row['first_forward'] == int(first) and row['rows'] == 1536,
        'terminal forward group identity')
    need(row['reference'] == 'first_prefix_new_other_old' and row['old_assembly_gate'] == 0,
        'terminal mixed reference')
    for key in old.SENTINELS:
        need(row[key] >= 0 if solved else row[key] == -1, 'terminal current/frozen error witness')
    for a, b in (('actual_solve_defect_inf', 'actual_solve_defect_inf'),
        ('old_assembly_descriptive_inf', 'rhs_assembly_gap_inf'),
        ('original_residual_inf', 'residual_inf'), ('original_residual_L1', 'residual_L1'),
        ('synchronous_source_change_inf', 'source_change_inf')):
        need(old.bits(row[a]) == old.bits(prior[b]), 'terminal paired metric: ' + a)
    need(old.bits(row['mixed_source_inf']) == old.bits(prior['new_source_inf' if first else 'old_source_inf']),
        'terminal mixed source selection')
    need(row['mixed_source_change_inf'] == (0.0 if first else prior['source_change_inf']),
        'terminal mixed source change')
    if not first:
        for a, b in (('mixed_assembly_gap_inf', 'rhs_assembly_gap_inf'),
                     ('mixed_identity_gap_inf', 'identity_gap_inf')):
            need(old.bits(row[a]) == old.bits(prior[b]), 'terminal old reference')
    need(row['original_residual_L1'] >= row['original_residual_inf'] and
         row['mixed_equation_residual_L1'] >= row['mixed_equation_residual_inf'], 'terminal residual L1')
    need(not solved or row['mixed_assembly_gap_L1'] >= row['mixed_assembly_gap_inf'], 'terminal assembly L1')


def _forward_block(row, prior, groups):
    lo, hi = prior['first'], prior['last']; subset = groups[lo-1:hi]
    need((row['first'], row['last'], row['groups'], row['solved'], row['rows']) ==
        (lo, hi, hi-lo+1, prior['solved'], 1536*(hi-lo+1)), 'terminal forward block identity')
    need(row['reference'] == 'first_prefix_new_other_old' and row['old_assembly_gate'] == 0,
        'terminal forward block reference')
    for key in old.INF_FIELDS + EXTRA_INF:
        need(row[key] == max(r[key] for r in subset), 'terminal block maximum: ' + key)
    for key in old.SUM_FIELDS + EXTRA_SUM:
        values = [r[key] for r in subset if key != 'mixed_assembly_gap_L1' or r['solved_this_sweep']]
        need(eq.sum_matches(row[key], values), 'terminal block sum: ' + key)


def terminal_screen(groups, forwards):
    """Separate a fixed-scale engineering screen from relative/physics claims."""
    need(len(groups) == len(forwards) == 370, 'terminal screen requires all groups')
    rows = []; fraction = Fraction(criteria.original.FRACTION)
    eps = Fraction(criteria.original.EPS); gamma = 64*eps/(1-64*eps)
    for index, (r, f) in enumerate(zip(groups, forwards), 1):
        need(r['group'] == f['group'] == index, 'terminal screen group order')
        scale = Fraction(r['initial_cold_rhs_scale']); positive = scale > 0
        orig, mixed = Fraction(r['residual_inf']), Fraction(f['mixed_equation_residual_inf'])
        source, gap = Fraction(f['mixed_source_change_inf']), Fraction(f['dual_residual_identity_gap_inf'])
        total = sum((Fraction(x) for x in (r['fixed_rhs_inf'], r['new_source_inf'],
            f['mixed_source_inf'], r['residual_inf'], f['mixed_equation_residual_inf'])), Fraction())
        bound = gamma*total + 128*Fraction(criteria.original.MIN_SUBNORMAL)
        bound_float = criteria.original._up(bound)
        identity = bound_float is not None and gap <= bound and all(a <= b+c+gap+bound
            for a,b,c in ((orig,mixed,source),(mixed,orig,source),(source,orig,mixed)))
        geometry = (r['diamond_scaled'] <= criteria.original.DIAMOND_LIMIT and
            r['boundary_scaled'] <= criteria.original.BOUNDARY_LIMIT and
            r['zero_expanded_scale_nonzero_residual'] == 0)
        screen = criteria._screen(r, f)
        small = positive and orig <= fraction*scale and mixed <= fraction*scale
        current = bool(r['solved_this_sweep'])
        rows.append(dict(group=index, current_solve=current, positive_fixed_scale=positive,
            original_residual_inf=float(orig), mixed_equation_residual_inf=float(mixed),
            original_fixed_scale=criteria.original._ratio(float(orig), float(scale)),
            mixed_fixed_scale=criteria.original._ratio(float(mixed), float(scale)),
            residuals_fixed_scale_small=small, geometry_qualified=geometry,
            dual_identity_qualified=identity, dual_identity_bound=bound_float,
            current_error_fixed_scale_qualified=screen['fixed_scale_error_qualified'] if current else None,
            current_error_upper=screen['combined_error_upper'] if current else None,
            residual_relative_error_qualified=screen['residual_relative_qualified'] if current else None,
            current_identity_qualified=screen['mixed_identity_within_roundoff'] if current else None))
    all_residual = all(x['residuals_fixed_scale_small'] and x['geometry_qualified'] and
        x['dual_identity_qualified'] for x in rows)
    loop_current = all(x['current_solve'] and x['current_error_fixed_scale_qualified'] for x in rows[278:])
    active_current = all(x['current_error_fixed_scale_qualified'] for x in rows if x['current_solve'])
    qualified = all_residual and loop_current and active_current
    return dict(status='TERMINAL_FIXED_SCALE_ENGINEERING_SMALL' if qualified else
        'TERMINAL_FIXED_SCALE_NOT_QUALIFIED', qualified=qualified,
        all_group_residuals_qualified=all_residual, loop_current_error_qualified=loop_current,
        active_current_error_qualified=active_current, group_screens=rows,
        current_solve_groups=sum(x['current_solve'] for x in rows),
        frozen_groups_without_current_solve=sum(not x['current_solve'] for x in rows),
        residual_relative_gate_required=False, scientific_acceptance='INDETERMINATE')


class Reader(gate.Reader):
    """Own cap80 state; frozen reader constants and globals are never modified."""
    def __init__(self):
        super().__init__()
        self.snapshot_begin = None; self.snapshot_end = None; self.snapshot_events = 0
        self.snapshot_original = None; self.snapshot_forward = []; self.snapshot_blocks = []
        self.pending_equation = None; self.capture = [None]*371

    def original_record(self, row):
        need(self.snapshot_begin is None, 'old row inside/after terminal snapshot')
        super().original_record(row)

    def forward_record(self, row):
        need(self.snapshot_begin is None, 'forward row inside/after terminal snapshot')
        super().forward_record(row)

    def consume(self, row):
        # Round-trip validation also protects direct dictionary callers.
        row = gate.parse_record(_line(gate.PREFIX, row))
        self.events += 1
        need(self.stop is None and row['seq'] == self.events <= MAX_GATE_EVENTS, 'gate80 sequence')
        need(row['it'] == 1 and 1 <= row['jt'] <= LAST, 'gate80 window')
        if row['event'] == 'STOP':
            need(self.gates and self.snapshot_end is not None, 'STOP needs complete terminal snapshot')
            last = self.gates[-1]; passed = last['branch'] == 'pass'
            need(row['jt'] == last['jt'] and row['gates'] == len(self.gates), 'STOP actual sweep')
            need(row['inner_passed'] == int(passed) and row['scientific_admitted'] == 0,
                'STOP cannot grant convergence')
            need(row['reason'] == ('natural_inner' if passed else 'cap') and
                (passed or row['jt'] == LAST), 'STOP actual reason')
            need(row['window_complete'] == int(row['jt'] == LAST), 'STOP observation extent')
            self.stop = row
            return
        need(self.snapshot_begin is None, 'GATE inside/after terminal snapshot')
        need(row['jt'] == len(self.gates)+1 and
            (not self.gates or self.gates[-1]['branch'] == 'continue'), 'gate80 consecutive sweep')
        before, after = row['active_before'], row['active_after']
        need(1 <= before <= after <= 279 and
            before == (self.gates[-1]['active_after'] if self.gates else 1), 'gate80 active range')
        need(row['groups'] == 371-before and row['loop_solved'] == 92 and
            row['maxinr'] == 740 and row['epsilon_actual'] == gate.REQUESTED_EPS, 'gate80 original limits')
        need(row['zero_zero'] >= 0 and row['zero_nonzero'] >= 0 and
            0 <= row['zero_zero']+row['zero_nonzero'] <= row['nonfinite_ratio'] <= row['groups'],
            'gate80 zero/finite counters')
        need(row['nonfinite_einn'] in (0,1) and
            ((row['einn'] == -1) == bool(row['nonfinite_einn'])) and
            (row['nonfinite_einn'] or row['einn'] >= 0), 'gate80 aggregate')
        finite = row['groups']-row['nonfinite_ratio']
        need((row['max_group_relative_update'] >= 0 and before <= row['relative_argmax_group'] <= 370)
            if finite else (row['max_group_relative_update'] == -1 and row['relative_argmax_group'] == 0),
            'gate80 finite maximum')
        need(row['update_inf'] >= 0 and row['flux_inf'] >= 0 and
            all(before <= row[k] <= 370 for k in ('update_argmax_group','flux_argmax_group')),
            'gate80 norm range')
        whole = eq.ratio(row['update_inf'], row['flux_inf'])
        need(eq.close_ratio(row['whole_active_relative_update'], whole),
            'gate80 descriptive norm ratio')
        passed = not row['nonfinite_einn'] and row['einn'] < row['epsilon_actual']
        need(row['branch'] == ('pass' if passed else 'continue') and row['state'] == int(passed),
            'gate80 strict original branch')
        if row['nonfinite_ratio'] == 0:
            need(row['nonfinite_einn'] == 0 and old.bits(row['einn']) == old.bits(row['max_group_relative_update']),
                'gate80 actual finite maximum')
            # Compare with the recomputed ratio, not its already tolerated printout:
            # two successive tolerances must not widen the existing four-ulp rule.
            need(row['flux_inf'] > 0 and math.isfinite(whole), 'gate80 finite divisions need positive flux norm')
            need(row['max_group_relative_update'] >= whole or
                eq.close_ratio(row['max_group_relative_update'], whole),
                'gate80 whole norm ratio exceeds every finite group ratio')
        if row['jt'] <= 30:
            need(self.original.current is None and self.original.last and
                self.original.last['jt'] == row['jt'] and self.forward.pending is None,
                'gate80 before completed old sweep')
            need(before == self.original.last['active_from'], 'gate80 old active range')
            need(row['jt'] != 30 or self.original.window_closed and self.forward.closed,
                'gate80 before old window closure')
            need(old.bits(row['update_inf']) == old.bits(self.original.updates[0]['update_inf']),
                'gate80 old update differs')
            if before in (1,279):
                block = self.original.updates[0 if before == 1 else 2]
                need(old.bits(row['flux_inf']) == old.bits(block['flux_inf']) and
                    old.bits(row['whole_active_relative_update']) == old.bits(block['whole_block_relative_update']),
                    'gate80 old norm differs')
            if row['nonfinite_ratio'] == 0:
                need(old.bits(row['einn']) == old.bits(self.original.updates[0]['max_group_relative_update']),
                    'gate80 old relative maximum differs')
        else:
            need(self.original.window_closed and self.forward.closed, 'gate80 beyond unclosed old window')
        for group in range(before, 371): self.capture[group] = (1, row['jt'])
        self.gates.append(row)

    def terminal_record(self, row):
        row = parse_record(_line(PREFIX, row))
        need(self.stop is None and self.snapshot_end is None, 'terminal row after closure')
        self.snapshot_events += 1
        need(row['seq'] == self.snapshot_events <= TERMINAL_EVENTS, 'terminal sequence')
        need(self.gates and (row['it'],row['jt']) == (1,self.gates[-1]['jt']), 'terminal gate identity')
        event = row['event']
        if self.snapshot_begin is None:
            last = self.gates[-1]
            need(event == 'BEGIN' and row['seq'] == 1 and
                (last['branch'] == 'pass' or last['jt'] == LAST), 'terminal BEGIN before real endpoint')
            need((row['active_from'],row['groups'],row['blocks']) == (last['active_before'],370,3),
                'terminal BEGIN active sweep')
            need(self.forward.early is not None if row['jt'] < 30 else
                self.original.window_closed and self.forward.closed, 'terminal old closure')
            self.snapshot_begin = row
            replay = eq.Reader(); replay.current = dict(it=1,jt=row['jt'],active_from=row['active_from'])
            replay.last_capture = list(self.capture); replay.initial_scales = self.original.initial_scales
            replay.phase = 'GROUP'; self.snapshot_original = replay
            need(replay.initial_scales is not None and len(replay.initial_scales) == 370,
                'terminal original cold scales required')
            return
        replay = self.snapshot_original
        if self.pending_equation is not None:
            prior = self.pending_equation
            need(event == 'FORWARD_'+prior['event'], 'terminal paired row required')
            if prior['event'] == 'GROUP':
                _pair(prior, row)
                if row['jt'] in eq.TARGETS:
                    _same_snapshot(row, self.forward.groups[row['group']-1])
                self.snapshot_forward.append(row)
            else:
                _forward_block(row, prior, self.snapshot_forward)
                if row['jt'] in eq.TARGETS:
                    _same_snapshot(row, self.forward.blocks[len(self.snapshot_blocks)])
                self.snapshot_blocks.append(row)
            self.pending_equation = None
            return
        if event == 'EQUATION_GROUP':
            need(replay.phase == 'GROUP', 'terminal group order')
            prior = _original(row)
            replay._group(prior)
            if row['jt'] in eq.TARGETS:
                _same_snapshot(prior, self.original.group_rows[prior['group']-1])
            need(old.bits(prior['initial_cold_rhs_scale']) ==
                old.bits(replay.initial_scales[prior['group']-1]), 'terminal cold scale bits')
            self.pending_equation = prior
        elif event == 'EQUATION_BLOCK':
            need(replay.phase == 'BLOCK' and len(self.snapshot_forward) == 370, 'terminal block order')
            prior = _original(row); replay._block(prior)
            if row['jt'] in eq.TARGETS:
                _same_snapshot(prior, self.original.blocks[len(replay.blocks)-1])
            self.pending_equation = prior
        else:
            need(event == 'END' and replay.phase == 'END' and len(self.snapshot_blocks) == 3,
                'terminal END before all pairs')
            need((row['groups'],row['blocks'],row['records'],row['scientific_admitted']) ==
                (370,3,TERMINAL_EVENTS,0) and self.snapshot_events == TERMINAL_EVENTS, 'terminal END counts')
            self.snapshot_end = row

    def finish(self, require_complete=True):
        complete = self.stop is not None and self.snapshot_end is not None
        need(complete or not require_complete, 'missing complete terminal snapshot/STOP')
        clean = bool(self.gates) and all(not any(r[k] for k in
            ('zero_zero','zero_nonzero','nonfinite_ratio','nonfinite_einn')) for r in self.gates)
        passed = bool(self.gates and self.gates[-1]['branch'] == 'pass')
        snapshot = None
        if self.snapshot_end is not None:
            snapshot = dict(begin=self.snapshot_begin, end=self.snapshot_end,
                equation_groups=self.snapshot_original.group_rows, forward_groups=self.snapshot_forward,
                equation_blocks=self.snapshot_original.blocks, forward_blocks=self.snapshot_blocks,
                engineering=terminal_screen(self.snapshot_original.group_rows, self.snapshot_forward))
        status = 'COMPLETE_TERMINAL_OBSERVATIONS_ONLY' if complete else 'INCOMPLETE_NOT_QUALIFIED'
        if not complete: classification = 'OBSERVATION_INCOMPLETE'
        elif not clean: classification = 'NONFINITE_DIVISIONS_NOT_QUALIFIED'
        elif passed: classification = 'NATIVE_AUTHENTICATION_REQUIRED'
        else: classification = 'COMPLETE_CAP80_INNER_NOT_PASSED'
        return dict(schema='SPOT_TERMINAL_READBACK_V1', status=status, terminal_class=classification,
            original_window_complete=self.original.window_closed and self.forward.closed,
            terminal_snapshot_complete=self.snapshot_end is not None, terminal_witness_complete=complete,
            observation_cap_reached=bool(complete and self.stop['jt'] == LAST),
            actual_branch_observed='natural' if passed else 'continue' if self.gates else None,
            actual_inner_passed=bool(complete and passed), finite_gate_qualified=complete and clean,
            finite_gate_pass=complete and clean and passed, numerical_flags_clean=clean,
            completed_sweeps=len(self.gates), loop_group_solves=sum(x['loop_solved'] for x in self.gates),
            gates=self.gates, stop=self.stop, terminal_snapshot=snapshot,
            pending_terminal=dict(records=self.snapshot_events, paired_row_pending=self.pending_equation is not None),
            original_v1=self.original.finish(),
            forward=dict(complete=self.forward.closed,early_natural_end=self.forward.early,
                checkpoints=self.forward.checkpoints),
            contract_sha256=contract_sha256(), native_evidence_authenticated=False,
            scientific_acceptance='INDETERMINATE', original_problem_convergence_claimed=False,
            transport_started_by_reader=False, execution_authorized=False, execution_admitted=False)


def read_stream(stream, *, check=lambda: None, require_complete=True, include_records=False):
    reader = Reader(); digest = hashlib.sha256(); total = diagnostic = events = terminal_bytes = gate_bytes = 0
    old_lines = []; partial = None
    while True:
        check(); raw = stream.readline(eq.MAX_LINE_BYTES+1)
        if not raw: break
        need(type(raw) is bytes, 'binary log stream required')
        total += len(raw); digest.update(raw)
        need(total <= eq.MAX_LOG_BYTES and len(raw) <= eq.MAX_LINE_BYTES, 'whole log/line cap')
        stripped = raw.lstrip(b' \t')
        if not stripped.startswith(b'SPOT_'): continue
        diagnostic += len(raw); events += 1
        need(diagnostic <= MAX_STREAM_BYTES and events <= eq.MAX_EVENTS, 'combined diagnostic caps')
        if not raw.endswith(b'\n'):
            need(not require_complete and not stream.readline(eq.MAX_LINE_BYTES+1), 'partial diagnostic inside stream')
            partial = dict(offset_bytes=total-len(raw), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                raw_hex=raw.hex(), qualifies_as_record=False)
            break
        try: line = stripped.decode('ascii').rstrip('\r\n')
        except UnicodeDecodeError as exc: raise Refusal('ASCII diagnostics required') from exc
        if line.startswith(PREFIX+' '):
            terminal_bytes += len(raw)
            reader.terminal_record(parse_record(line))
        elif line.startswith(gate.PREFIX+' '):
            gate_bytes += len(raw); need(gate_bytes <= gate.MAX_GATE_BYTES, 'gate byte cap')
            reader.consume(gate.parse_record(line))
        elif line.startswith(eq.PREFIX+' '):
            reader.original_record(eq.parse_record(line)); old_lines.append(raw)
        elif line.startswith(old.PREFIX+' '):
            reader.forward_record(old.parse_record(line)); old_lines.append(raw)
        else: raise Refusal('unknown diagnostic marker')
    result = reader.finish(require_complete=require_complete)
    # A partial record after an otherwise complete STOP is still an invalid tail.
    need(partial is None or not result['terminal_witness_complete'], 'partial diagnostic after STOP')
    result.update(log_bytes=total,log_sha256=digest.hexdigest(),diagnostic_bytes=diagnostic,
        diagnostic_events=events,terminal_bytes=terminal_bytes,gate_bytes=gate_bytes,
        trailing_partial_line=partial is not None,partial_terminal=partial)
    if include_records: result['old_record_bytes'] = b''.join(old_lines)
    return result


def analyze_streams(candidate_stream, parent_stream, baseline_stream=None, *, check=lambda: None):
    """Preserve reference roles: parent bit comparison versus original baseline criteria."""
    result = read_stream(candidate_stream, check=check, require_complete=False, include_records=True)
    raw = result.pop('old_record_bytes')
    candidate = comparison.ordered_records(io.BytesIO(raw), check)
    class ParentCapture:
        def __init__(self, stream): self.stream = stream; self.lines = []
        def readline(self, limit):
            value = self.stream.readline(limit)
            if value.lstrip(b' \t').startswith((eq.PREFIX.encode()+b' ', old.PREFIX.encode()+b' ')):
                self.lines.append(value)
            return value
    capture = ParentCapture(parent_stream)
    parent = comparison.ordered_records(capture, check)
    paired = comparison.compare_parent_records(candidate['records'], parent['records'],
        original_window_complete=result['original_window_complete'], check=check)
    common = [line for line in raw.splitlines(keepends=True) if b'event=EARLY_NATURAL_END' not in line]
    raw_match = bool(common) and common == capture.lines[:len(common)]
    response = None; previous = None
    if result['original_window_complete'] and baseline_stream is not None:
        previous = criteria.evaluate_stream(io.BytesIO(raw), baseline_stream, check=check)
        response = previous['conditional_window_response']
    result.update(parent_comparison=paired,parent_raw_common_prefix_match=raw_match,
        parent_basis={key:parent[key] for key in
        ('ordered_records','ordered_float64_record_sha256','raw_diagnostic_bytes_sha256','record_counts','log_sha256')},
        old_window_comparison=previous, conditional_response=response,
        conditional_response_status='ORIGINAL_COMPLETE_WINDOW_CRITERIA' if previous is not None else
            'INCOMPLETE_OR_MISSING_BASELINE_NOT_INFERRED',
        reference_roles=dict(active_parent='ordered bit comparison only', original_equation='unchanged old window criteria'))
    if not paired['matched'] or not raw_match: result['terminal_class'] = 'PROTOCOL_OR_PARENT_COMPARABILITY_FAILED'
    return result
