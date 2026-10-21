#!/usr/bin/env python3
"""Pure, bounded readback of diagnostic update norms; never a science gate."""
from __future__ import annotations

import math
import re
import struct

SCHEMA = 'A1B2A3_AXIAL_RESIDUAL_READBACK_V1'
MAX_BYTES, MAX_LINE_BYTES, MAX_LINES, MAX_EVENTS = 8 * 2**20, 4096, 100000, 8192
DIMENSIONS = (500, 740, 370)
EPSILON = float(struct.unpack('f', struct.pack('f', 5e-8))[0])
GROUP_SAMPLES = (1, 100, 200, 370)
PREAMBLE = ('FLU_ENTER', 'PARAMS_BEGIN', 'PARAMS_END', 'DRIVER_BEGIN',
            'XS_BEGIN', 'XS_END', 'ITERATOR_BEGIN', 'SOLVER_ENTER')
TAIL = ('SOLVER_RETURN', 'ITERATOR_END', 'DRIVER_END', 'FLU_RETURN')
INNER_VALUES = ('INNER_CHECK', 'INNER_PASS', 'INNER_CONTINUE', 'INNER_CAP')
OUTER_VALUES = ('OUTER_CHECK', 'OUTER_PASS', 'OUTER_CONTINUE', 'OUTER_CAP')
EVENTS = set(PREAMBLE + TAIL + INNER_VALUES + OUTER_VALUES + (
    'SOLVER_CONFIG', 'B1_INIT_BEGIN', 'B1_INIT_END', 'OUTER_BEGIN', 'OUTER_END',
    'INNER_BEGIN', 'INNER_END', 'SWEEP_BEGIN', 'SWEEP_END', 'CHECK_BEGIN',
    'GROUP_BEGIN', 'GROUP_END', 'B1_OUTER_BEGIN', 'B1_OUTER_END', 'TERMINAL_PASS', 'TRACE_LIMIT'))
INT_FIELDS = ('seq', 'it', 'jt', 'ig', 'igdeb', 'igbeg', 'inner_state', 'iunk_eval',
              'mask', 'maxout', 'maxinr', 'ngrp')
REAL_FIELDS = ('einn', 'epsinr', 'eext', 'epsout', 'eunk', 'epsunk')
FLOAT_FIELDS = REAL_FIELDS + ('elapsed',)
FIELDS = ('seq', 'event') + INT_FIELDS[1:] + FLOAT_FIELDS
INTEGER = r'(?:0|[1-9][0-9]*)'
REAL = r'[+-]?[0-9]\.[0-9]{16}E[+-][0-9]{3}'
TOKENS = {key: (r'[A-Z0-9_]+' if key == 'event' else REAL if key in FLOAT_FIELDS else INTEGER) for key in FIELDS}
RECORD = re.compile('^SPOT_RESIDUAL_V1 ' + ' '.join(
    key + r'=[ ]*(' + TOKENS[key] + ')' for key in FIELDS) + '$')


class ResidualRefusal(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise ResidualRefusal(message)


def _prefix(line):
    """Validate a cut final record's visible tokens, without claiming its event."""
    head = 'SPOT_RESIDUAL_V1 '
    if head.startswith(line): return {}
    if not line.startswith(head): return None
    rest, values = line[len(head):], {}
    for index, key in enumerate(FIELDS):
        label = key + '='
        if label.startswith(rest): return values
        if not rest.startswith(label): return None
        rest = rest[len(label):].lstrip(' ')
        if not rest: return values
        token, separator, remaining = rest.partition(' ')
        if key == 'event' and token not in EVENTS:
            return values if not separator and any(x.startswith(token) for x in EVENTS) else None
        if re.fullmatch(TOKENS[key], token):
            values[key] = token
            if not separator: return values
            rest = remaining
            if index == len(FIELDS)-1: return None
        elif not separator:
            if key == 'event': return values if any(x.startswith(token) for x in EVENTS) else None
            if key in INT_FIELDS: return None
            # Every suffix here is a prefix of one ES24.16E3 real token.
            if re.fullmatch(r'[+-]?', token) or re.fullmatch(r'[+-]?[0-9](?:\.[0-9]{0,16})?', token): return values
            if re.fullmatch(r'[+-]?[0-9]\.[0-9]{16}E(?:[+-][0-9]{0,2})?', token): return values
            return None
        else: return None
    return values if not rest else None


def _row(values, line):
    row = {key: (int(value) if key in INT_FIELDS else float(value) if key in FLOAT_FIELDS else value)
           for key, value in values.items()}
    row['line'] = line
    for key in FLOAT_FIELDS:
        if key in row: need(math.isfinite(row[key]) and row[key] >= 0, 'finite nonnegative update norm: ' + key)
    for key, cap in dict(seq=MAX_EVENTS, it=500, jt=740, ig=370, igdeb=371, igbeg=371,
                         inner_state=3, iunk_eval=1, mask=3, maxout=500, maxinr=740, ngrp=370).items():
        if key in row: need(0 <= row[key] <= cap, 'bounded integer field: ' + key)
    if 'event' in row: need(row['event'] in EVENTS, 'unknown residual event')
    if 'inner_state' in row: need(row['inner_state'] in (0, 1, 3), 'unknown inner state')
    return row


def parse(text):
    need(type(text) is str, 'residual log must be text')
    try: size = len(text.encode('utf-8', errors='strict'))
    except UnicodeError as error: raise ResidualRefusal('invalid log text encoding') from error
    need(size <= MAX_BYTES, 'residual log byte limit')
    lines = text.split('\n')
    need(len(lines) <= MAX_LINES, 'residual log line limit')
    rows, truncated = [], None
    for index, raw in enumerate(lines):
        need(len(raw.encode('utf-8')) <= MAX_LINE_BYTES, 'residual log line byte limit')
        line = raw.rstrip('\r').lstrip(' \t')
        if not line.startswith('SPOT_RESIDUAL_'): continue
        match = RECORD.fullmatch(line)
        cut = index == len(lines)-1 and not text.endswith('\n')
        if cut:
            fields = _prefix(line)
            need(fields is not None, 'malformed cut residual record')
            partial = _row(fields, index+1)
            need('seq' not in partial or partial['seq'] == len(rows)+1, 'cut residual sequence mismatch')
            truncated = dict(line=index+1, text=line, completed_event=False, visible_fields=partial)
            continue
        need(match is not None, 'malformed or unsupported residual record at line ' + str(index+1))
        row = _row(dict(zip(FIELDS, match.groups())), index+1)
        need(row['seq'] == len(rows)+1, 'continuous residual sequence')
        rows.append(row)

    stack, last_completed, last_inner, last_outer = [], None, None, None
    outer = inner = completed_outer = completed_inner = completed_groups = 0
    preamble_done = configured = b1_init = terminal = trace_limited = False
    sweep_done = checked = decided = inner_terminal = b1_outer = False
    inner_decision = outer_decision = None
    latest_inner_check = latest_outer_check = None
    group_pos = tail_pos = 0
    inner_start = 0
    phase_durations = []

    def push(name, row): stack.append(dict(stage=name, entered_at=row))
    def pop(name, row):
        nonlocal last_completed
        need(stack and stack[-1]['stage'] == name, 'mismatched residual completion: ' + name)
        entry = stack.pop()['entered_at']; last_completed = row
        phase_durations.append(dict(stage=name, it=entry['it'], jt=entry['jt'], ig=entry['ig'],
            begin_seq=entry['seq'], end_seq=row['seq'],
            elapsed_seconds=row['elapsed']-entry['elapsed']))
    def repeat_values(row, prior, state=None):
        need(prior is not None, 'missing diagnostic check')
        keys = ('it', 'jt', 'igdeb', 'igbeg', 'iunk_eval', 'mask') + REAL_FIELDS
        need(all(row[key] == prior[key] for key in keys), 'decision changed measured check values')
        need(row['inner_state'] == (prior['inner_state'] if state is None else state), 'decision inner state')

    for index, row in enumerate(rows):
        event, it, jt, ig = (row[k] for k in ('event', 'it', 'jt', 'ig'))
        need(not trace_limited, 'event after diagnostic trace limit')
        need(row['elapsed'] == 0 if index == 0 else row['elapsed'] >= rows[index-1]['elapsed'],
             'native elapsed clock starts at zero and never decreases')
        expected_dims = DIMENSIONS if configured or event == 'SOLVER_CONFIG' else (0, 0, 0)
        need(tuple(row[k] for k in ('maxout', 'maxinr', 'ngrp')) == expected_dims, 'fixed solver dimensions')
        if event == 'SOLVER_CONFIG':
            need(row['mask'] == 3 and all(row[k] == EPSILON for k in ('epsinr', 'epsout', 'epsunk')) and
                 all(row[k] == 0 for k in ('einn', 'eext', 'eunk', 'igdeb', 'igbeg', 'inner_state', 'iunk_eval')), 'exact REAL32 threshold configuration')
        elif event in INNER_VALUES:
            need(row['mask'] == 1 and row['epsinr'] == EPSILON and row['iunk_eval'] == 0 and
                 1 <= row['igbeg'] <= row['igdeb'] <= 371 and
                 all(row[k] == 0 for k in ('eext', 'epsout', 'eunk', 'epsunk')), 'typed inner update norm')
        elif event in OUTER_VALUES:
            need(row['mask'] == 2 and row['igbeg'] == 0 and 1 <= row['igdeb'] <= 371 and
                 all(row[k] == EPSILON for k in ('epsinr', 'epsout', 'epsunk')) and row['inner_state'] in (1, 3) and
                 row['iunk_eval'] == int(row['eext'] < row['epsout']) and
                 (row['iunk_eval'] == 1 or row['eunk'] == 0), 'typed outer update norms and validity')
        else:
            need(row['mask'] == 0 and all(row[k] == 0 for k in REAL_FIELDS + ('igbeg', 'inner_state', 'iunk_eval')), 'phase carries no numerical claim')
            if event in ('INNER_BEGIN', 'SWEEP_BEGIN', 'SWEEP_END', 'CHECK_BEGIN', 'INNER_END'):
                need(1 <= row['igdeb'] <= 371, 'inner phase group bound')
            else: need(row['igdeb'] == 0, 'non-inner phase group bound')
        if event == 'TRACE_LIMIT':
            need(row['seq'] == MAX_EVENTS and configured and not terminal, 'fixed diagnostic trace limit')
            trace_limited = True
            continue
        need(row['seq'] < MAX_EVENTS, 'last trace slot reserved for limit marker')
        if index < len(PREAMBLE):
            need(event == PREAMBLE[index] and (it, jt, ig) == (0, 0, 0), 'exact residual preamble')
            if event in ('FLU_ENTER', 'DRIVER_BEGIN', 'ITERATOR_BEGIN', 'SOLVER_ENTER', 'PARAMS_BEGIN', 'XS_BEGIN'): push(event.rsplit('_', 1)[0], row)
            else: pop(event.rsplit('_', 1)[0], row)
            preamble_done = index == len(PREAMBLE)-1
            continue
        need(preamble_done, 'preamble incomplete')
        if not configured:
            need(event == 'SOLVER_CONFIG' and (it, jt, ig) == (0, 0, 0), 'solver config before iterations')
            configured = True
            continue
        if terminal:
            need(tail_pos < len(TAIL) and event == TAIL[tail_pos] and (it, jt, ig) == (0, 0, 0), 'post-terminal return sequence')
            pop(event.rsplit('_', 1)[0], row); tail_pos += 1
            continue
        top = stack[-1]['stage']
        if event == 'B1_INIT_BEGIN':
            need(top == 'SOLVER' and not b1_init and outer == 0 and (it, jt, ig) == (0, 0, 0), 'initial B1 position')
            b1_init = True; push('B1_INIT', row)
        elif event == 'B1_INIT_END':
            need((it, jt, ig) == (0, 0, 0), 'initial B1 fields'); pop('B1_INIT', row)
        elif event == 'OUTER_BEGIN':
            need(top == 'SOLVER' and it == outer+1 and (jt, ig) == (0, 0) and
                 (outer == 0 or outer_decision == 'OUTER_CONTINUE'), 'continuous outer iteration')
            outer = it; inner = 0; inner_terminal = b1_outer = False
            outer_decision = None; latest_outer_check = None; push('OUTER', row)
        elif event == 'INNER_BEGIN':
            need(top == 'OUTER' and not inner_terminal and not b1_outer and it == outer and jt == inner+1 and ig == 0 and
                 (inner == 0 or inner_decision == 'INNER_CONTINUE'), 'continuous inner iteration')
            if inner: need(row['igdeb'] == latest_inner_check['igdeb'], 'next inner group continuation')
            inner = jt; inner_start = row['igdeb']; group_pos = 0
            sweep_done = checked = decided = False; inner_decision = None; latest_inner_check = None
            push('INNER', row)
        elif event == 'SWEEP_BEGIN':
            need(top == 'INNER' and not sweep_done and (it, jt, ig, row['igdeb']) == (outer, inner, 0, inner_start), 'sweep entry')
            push('SWEEP', row)
        elif event in ('GROUP_BEGIN', 'GROUP_END'):
            samples = tuple(g for g in GROUP_SAMPLES if g >= inner_start)
            need((it, jt) == (1, 1), 'group samples only first sweep')
            if event == 'GROUP_BEGIN':
                need(top == 'SWEEP' and group_pos < len(samples) and ig == samples[group_pos], 'ordered group entry')
                group_pos += 1; push('GROUP', row)
            else:
                need(top == 'GROUP' and group_pos > 0 and ig == samples[group_pos-1], 'matched group completion')
                pop('GROUP', row); completed_groups += 1
        elif event == 'SWEEP_END':
            need(top == 'SWEEP' and (it, jt, ig, row['igdeb']) == (outer, inner, 0, inner_start) and
                 ((outer, inner) != (1, 1) or group_pos == len(tuple(g for g in GROUP_SAMPLES if g >= inner_start))), 'sweep completion')
            pop('SWEEP', row); sweep_done = True
        elif event == 'CHECK_BEGIN':
            need(top == 'INNER' and sweep_done and not checked and (it, jt, ig, row['igdeb']) == (outer, inner, 0, inner_start), 'update norm check entry')
            push('CHECK', row)
        elif event == 'INNER_CHECK':
            need(top == 'CHECK' and not checked and (it, jt, ig) == (outer, inner, 0) and row['igbeg'] == inner_start and row['inner_state'] == 0, 'inner measured update norm')
            latest_inner_check = row; checked = True
        elif event in ('INNER_PASS', 'INNER_CONTINUE'):
            need(top == 'CHECK' and checked and not decided, 'inner decision follows check')
            passing = latest_inner_check['einn'] < EPSILON
            need(event == ('INNER_PASS' if passing else 'INNER_CONTINUE'), 'strict inner comparison')
            repeat_values(row, latest_inner_check, 1 if passing else 0)
            decided = True; inner_decision = event; pop('CHECK', row)
        elif event == 'INNER_END':
            need(top == 'INNER' and decided and (it, jt, ig, row['igdeb']) == (outer, inner, 0, latest_inner_check['igdeb']), 'inner completed decision')
            pop('INNER', row); completed_inner += 1; last_inner = row
            inner_terminal = inner_decision == 'INNER_PASS'
        elif event == 'INNER_CAP':
            need(top == 'OUTER' and inner == 740 and inner_decision == 'INNER_CONTINUE' and not inner_terminal, 'only actual inner cap')
            repeat_values(row, latest_inner_check, 3); inner_terminal = True; inner_decision = 'INNER_CAP'
        elif event == 'B1_OUTER_BEGIN':
            need(top == 'OUTER' and inner_terminal and not b1_outer and latest_outer_check is None and (it, jt, ig) == (outer, 0, 0), 'outer B1 entry')
            push('B1_OUTER', row)
        elif event == 'B1_OUTER_END':
            need((it, jt, ig) == (outer, 0, 0), 'outer B1 fields'); pop('B1_OUTER', row); b1_outer = True
        elif event == 'OUTER_CHECK':
            need(top == 'OUTER' and inner_terminal and latest_outer_check is None and (it, jt, ig) == (outer, 0, 0) and
                 row['einn'] == latest_inner_check['einn'] and row['igdeb'] == latest_inner_check['igdeb'] and
                 row['inner_state'] == (1 if inner_decision == 'INNER_PASS' else 3), 'outer measured update norms')
            latest_outer_check = row
        elif event in ('OUTER_PASS', 'OUTER_CONTINUE'):
            need(top == 'OUTER' and latest_outer_check is not None and outer_decision is None, 'outer decision follows check')
            passing = (row['eext'] < EPSILON and row['iunk_eval'] == 1 and row['eunk'] < EPSILON and
                       row['einn'] < EPSILON and row['inner_state'] == 1 and outer >= 2)
            need(event == ('OUTER_PASS' if passing else 'OUTER_CONTINUE'), 'strict original outer conjunction')
            repeat_values(row, latest_outer_check); outer_decision = event
        elif event == 'OUTER_END':
            need(top == 'OUTER' and outer_decision is not None and (it, jt, ig) == (outer, 0, 0), 'outer completion')
            pop('OUTER', row); completed_outer += 1; last_outer = row
        elif event == 'OUTER_CAP':
            need(top == 'SOLVER' and outer == 500 and outer_decision == 'OUTER_CONTINUE', 'only actual outer cap')
            repeat_values(row, latest_outer_check); outer_decision = 'OUTER_CAP'
        elif event == 'TERMINAL_PASS':
            need(top == 'SOLVER' and outer_decision == 'OUTER_PASS' and (it, jt, ig) == (outer, 0, 0), 'terminal only after actual strict pass')
            terminal = True; last_completed = row
        else: raise ResidualRefusal('unexpected residual transition: ' + event)

    returned = tail_pos == len(TAIL)
    need(not returned or truncated is None, 'cut record after complete return')
    need(not trace_limited or truncated is None, 'record after trace exhaustion')
    status = 'OBSERVED_SOLVER_RETURN' if returned else 'OBSERVED_PARTIAL_RESIDUAL' if rows else 'NO_RESIDUAL_MARKERS'
    checks = [row for row in rows if row['event'] == 'INNER_CHECK']
    return dict(schema=SCHEMA, status=status, diagnostic_only=True, scientific_readback_granted=False,
        physics_qualified=False, quantity='relative max-norm flux update; not an equation residual',
        thresholds_source='original REAL32 epsilons converted to REAL64; no changed solver threshold',
        event_count=len(rows), events=rows, last_event=rows[-1] if rows else None, last_completed=last_completed,
        entered_not_completed=stack, current_entered_not_completed=stack[-1] if stack else None,
        observed_outer_completions=completed_outer, observed_inner_completions=completed_inner,
        observed_group_completions=completed_groups, last_completed_outer=last_outer, last_completed_inner=last_inner,
        last_inner_check=checks[-1] if checks else None, last_outer_check=latest_outer_check,
        inner_checks=checks, all_inner_iterations_logged_until_trace_limit=True,
        phase_durations=phase_durations, last_native_elapsed_seconds=rows[-1]['elapsed'] if rows else None,
        native_clock_scope='elapsed since first marker; diagnostic clock, not watchdog authority or a convergence forecast',
        group_sampling=list(GROUP_SAMPLES), trace_limit_observed=trace_limited,
        unobserved_work_may_follow=not returned,
        stop_location_is_last_observed_boundary_only=True, truncated_final_record=truncated,
        terminal_marker_observed=terminal, solver_return_observed=tail_pos >= 1, flu_return_observed=returned,
        limits=dict(log_bytes=MAX_BYTES, line_bytes=MAX_LINE_BYTES, lines=MAX_LINES, events=MAX_EVENTS))
