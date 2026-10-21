#!/usr/bin/env python3
"""Read grouped update diagnostics against the unchanged residual protocol."""
from __future__ import annotations

import math
import re

import a1b2a3_axial_residual_readback as residual

SCHEMA = 'A1B2A3_AXIAL_GROUPED_READBACK_V1'
MAX_BYTES, MAX_LINE_BYTES, MAX_LINES, MAX_EVENTS = 16 * 2**20, 4096, 100000, 8192
NREG, NUNK = 384, 1800
FULL_INNERS = (1, 25, 38)
FIELDS = {
    'BEGIN': ('seq', 'event', 'it', 'jt', 'mode', 'igbeg', 'igend', 'total', 'selected', 'nreg', 'nunk'),
    'ROW': ('seq', 'event', 'it', 'jt', 'rank', 'ig', 'numer', 'denom', 'ratio', 'diff_region', 'diff_index',
            'old', 'new', 'den_region', 'den_index', 'den_new', 'neg_old', 'neg_new', 'zero_den', 'finite', 'witness_ok'),
    'END': ('seq', 'event', 'it', 'jt', 'count', 'captured', 'ratio_count', 'finite_count', 'zero_den_count', 'max_ig', 'max_ratio', 'einn',
            'reduce_ok', 'witnesses_ok', 'accel', 'ncptm', 'nctot', 'zmu', 'after_inner_accel', 'elapsed'),
    'TRACE_LIMIT': ('seq', 'event', 'it', 'jt'),
    'ERROR': ('seq', 'event', 'it', 'jt', 'code'),
}
REAL_FIELDS = {'numer', 'denom', 'ratio', 'old', 'new', 'den_new', 'max_ratio', 'einn', 'zmu', 'elapsed'}
SIGNED_FIELDS = {'old', 'new', 'den_new', 'zmu'}
TEXT_FIELDS = {'event', 'mode', 'code'}
TOKENS = {key: (residual.REAL if key in REAL_FIELDS else '[A-Z_]+' if key in TEXT_FIELDS else residual.INTEGER)
          for fields in FIELDS.values() for key in fields}
PATTERNS = {event: re.compile('^SPOT_GROUPED_V1 ' + ' '.join(
    key+r'=[ ]*('+(event if key == 'event' else TOKENS[key])+')' for key in fields)+'$')
    for event, fields in FIELDS.items()}


class GroupedRefusal(ValueError):
    pass


def need(condition, message):
    if not condition: raise GroupedRefusal(message)


def _typed(values, line):
    row = {key: value if key in TEXT_FIELDS else float(value) if key in REAL_FIELDS else int(value)
           for key, value in values.items()}
    row['line'] = line
    for key in REAL_FIELDS & row.keys():
        need(math.isfinite(row[key]) and (key in SIGNED_FIELDS or row[key] >= 0), 'finite grouped field: '+key)
    for key, cap in dict(seq=MAX_EVENTS, it=500, jt=740, rank=370, ig=370, igbeg=371, igend=370,
        total=370, selected=370, count=370, captured=370, ratio_count=370, finite_count=370, zero_den_count=370, nreg=NREG, nunk=NUNK,
        diff_region=NREG, den_region=NREG, diff_index=NUNK, den_index=NUNK,
        neg_old=NREG, neg_new=NREG, max_ig=370, zero_den=1, finite=1, witness_ok=1,
        reduce_ok=1, witnesses_ok=1, accel=1, after_inner_accel=1, ncptm=4, nctot=3).items():
        if key in row: need(0 <= row[key] <= cap, 'grouped integer bound: '+key)
    if 'mode' in row: need(row['mode'] in ('FULL', 'TOP'), 'unknown selection mode')
    return row


def _cut_prefix(line, event):
    head = 'SPOT_GROUPED_V1 '
    if head.startswith(line): return {}
    if not line.startswith(head): return None
    rest, values = line[len(head):], {}
    fields = FIELDS[event]
    for index, key in enumerate(fields):
        label = key+'='
        if label.startswith(rest): return values
        if not rest.startswith(label): return None
        rest = rest[len(label):].lstrip(' ')
        if not rest: return values
        token, separator, rest_after = rest.partition(' ')
        if key == 'event' and token != event:
            return values if not separator and event.startswith(token) else None
        if key == 'mode' and token not in ('FULL', 'TOP'):
            return values if not separator and any(x.startswith(token) for x in ('FULL', 'TOP')) else None
        if re.fullmatch(TOKENS[key], token):
            values[key] = token
            if not separator: return values
            if index == len(fields)-1: return None
            rest = rest_after
        elif not separator and key in REAL_FIELDS:
            if re.fullmatch(r'[+-]?', token) or re.fullmatch(r'[+-]?[0-9](?:\.[0-9]{0,16})?', token): return values
            if re.fullmatch(r'[+-]?[0-9]\.[0-9]{16}E(?:[+-][0-9]{0,2})?', token): return values
            return None
        else: return None
    return values


def parse(text):
    need(type(text) is str, 'grouped log must be text')
    try: size = len(text.encode('utf-8', errors='strict'))
    except UnicodeError as exc: raise GroupedRefusal('invalid grouped log encoding') from exc
    need(size <= MAX_BYTES, 'grouped log byte limit')
    lines = text.split('\n'); need(len(lines) <= MAX_LINES, 'grouped log line limit')
    rows, phase_lines, cut = [], [], None
    for index, raw in enumerate(lines):
        need(len(raw.encode('utf-8')) <= MAX_LINE_BYTES, 'grouped log line byte limit')
        line = raw.rstrip('\r').lstrip(' \t')
        if not line.startswith('SPOT_GROUPED_'):
            phase_lines.append(raw); continue
        phase_lines.append('')
        if index == len(lines)-1 and not text.endswith('\n'):
            candidates = [_cut_prefix(line, event) for event in FIELDS]
            candidates = [candidate for candidate in candidates if candidate is not None]
            need(candidates, 'malformed cut grouped record')
            fields = max(candidates, key=len); partial = _typed(fields, index+1)
            need('seq' not in partial or partial['seq'] == len(rows)+1, 'cut grouped sequence')
            cut = dict(line=index+1, text=line, completed_event=False, visible_fields=partial)
            continue
        matched = [(event, regex.fullmatch(line)) for event, regex in PATTERNS.items()]
        matched = [(event, match) for event, match in matched if match]
        need(len(matched) == 1, 'malformed or unsupported grouped record at line '+str(index+1))
        event, match = matched[0]
        row = _typed(dict(zip(FIELDS[event], match.groups())), index+1)
        need(row['seq'] == len(rows)+1, 'continuous grouped sequence')
        rows.append(row)

    # Keep line locations while removing the separate bounded detail stream.
    # The original parser stays byte-identical and its limits are not patched.
    phases = residual.parse('\n'.join(phase_lines))
    events = phases['events']
    position = 0; preceding = None; active = None; blocks = []; limited = False
    previous_end_time = 0.
    for row in rows:
        while position < len(events) and events[position]['line'] < row['line']:
            preceding = events[position]; position += 1
        event = row['event']
        need(not limited, 'grouped record after trace limit')
        phase_limited = preceding is not None and preceding['event'] == 'TRACE_LIMIT'
        need(phase_limited or (preceding is not None and preceding['event'] == 'CHECK_BEGIN' and
            (row['it'], row['jt']) == (preceding['it'], preceding['jt'])), 'grouped record outside actual inner check')
        if event == 'TRACE_LIMIT':
            need(row['seq'] == MAX_EVENTS, 'last grouped slot only')
            limited = True; continue
        need(row['seq'] < MAX_EVENTS, 'last grouped slot reserved')
        need(event != 'ERROR', 'native grouped capture error: '+row.get('code', 'unknown'))
        if event == 'BEGIN':
            need(active is None, 'nested or incomplete grouped block')
            expected_mode = 'FULL' if row['it'] == 1 and row['jt'] in FULL_INNERS else 'TOP'
            total = 371-row['igbeg']
            need(row['mode'] == expected_mode and 1 <= row['igbeg'] <= 371 and row['igend'] == 370 and
                row['total'] == total and row['selected'] == (total if expected_mode == 'FULL' else min(3,total)) and
                (row['nreg'],row['nunk']) == (NREG,NUNK) and (phase_limited or row['igbeg'] == preceding['igdeb']),
                'exact group scope and fixed input dimensions')
            need(not any((b['begin']['it'],b['begin']['jt']) == (row['it'],row['jt']) for b in blocks), 'duplicate grouped block')
            if blocks:
                previous = blocks[-1]['begin']
                need((row['it'],row['jt']) in ((previous['it'],previous['jt']+1),(previous['it']+1,1)),
                     'continuous grouped iteration coverage')
            else: need((row['it'],row['jt']) == (1,1), 'grouped coverage starts at first iteration')
            active = dict(begin=row, rows=[], phase_begin=preceding)
        elif event == 'ROW':
            need(active is not None and active['phase_begin'] == preceding, 'row without its matching group begin')
            begin, selected = active['begin'], active['rows']
            need(row['rank'] == len(selected)+1 <= begin['selected'] and begin['igbeg'] <= row['ig'] <= 370 and
                 row['ig'] not in [r['ig'] for r in selected], 'exact selected group rank and distinct group')
            need(row['finite'] == row['witness_ok'] == 1 and row['zero_den'] == 0 and row['denom'] > 0,
                 'finite nonzero denominator and exact native witnesses')
            need(1 <= row['diff_region'] <= NREG and row['diff_index'] == 3*row['diff_region']-2 and
                 1 <= row['den_region'] <= NREG and row['den_index'] == 3*row['den_region']-2,
                 'saved track scalar KEYFLX witness mapping')
            need(abs(row['new']-row['old']) == row['numer'] and abs(row['den_new']) == row['denom'] and
                 row['numer']/row['denom'] == row['ratio'], 'exact binary64 numerator denominator and actual ratio')
            need((row['old'] >= 0 or row['neg_old'] > 0) and
                 (min(row['new'],row['den_new']) >= 0 or row['neg_new'] > 0), 'negative witness count consistency')
            if begin['mode'] == 'FULL': need(row['ig'] == begin['igbeg']+len(selected), 'complete ascending full group range')
            elif selected: need((-selected[-1]['ratio'], selected[-1]['ig']) <= (-row['ratio'],row['ig']), 'top group descending ratio and first-tie order')
            selected.append(row)
        elif event == 'END':
            need(active is not None and active['phase_begin'] == preceding, 'end without matching grouped begin')
            begin, selected = active['begin'], active['rows']
            need(row['count'] == len(selected) == begin['selected'] and
                row['captured'] == row['ratio_count'] == row['finite_count'] == begin['total'] and
                row['zero_den_count'] == 0 and row['reduce_ok'] == row['witnesses_ok'] == 1,
                'complete all-group native capture and reduction')
            winner = min(selected, key=lambda r:(-r['ratio'],r['ig'])) if selected else None
            need(row['max_ig'] == (winner['ig'] if winner else 0) and
                row['max_ratio'] == row['einn'] == (winner['ratio'] if winner else 0.), 'selected/global maximum equality')
            need(row['ncptm'] == 4 and row['nctot'] == 3 and row['after_inner_accel'] == 1 and
                row['accel'] == int((row['jt']-1)%row['nctot'] >= row['ncptm']) and
                (row['accel'] != 0 or row['zmu'] == 1.), 'original ACCE 3 0 predicate and observed ZMU')
            need(preceding['elapsed'] <= row['elapsed'] and previous_end_time <= row['elapsed'], 'grouped elapsed ordering')
            active['end'] = row; active['dominant'] = winner; blocks.append(active); active = None
            previous_end_time = row['elapsed']
        else: raise GroupedRefusal('unknown grouped transition')

    by_iteration = {(block['begin']['it'],block['begin']['jt']):block for block in blocks}
    checks = phases['inner_checks']
    for check in checks:
        block = by_iteration.get((check['it'],check['jt']))
        if block is None:
            need(limited and rows[-1]['line'] < check['line'], 'inner check missing complete grouped evidence')
            continue
        begin, end = block['begin'], block['end']
        need(end['line'] < check['line'] and begin['igbeg'] == check['igbeg'] and
            end['max_ratio'] == check['einn'] and end['elapsed'] <= check['elapsed'], 'group reduction differs from original INNER_CHECK')
        block['inner_check'] = check
    for block in blocks:
        if 'inner_check' not in block:
            following = [event for event in events if event['line'] > block['end']['line']]
            need(not following or phases['trace_limit_observed'] and all(event['event'] == 'TRACE_LIMIT' for event in following),
                 'completed grouped data lacks its following original inner check')
            block['phase_check_unavailable'] = True
    if active is not None:
        need(limited or not any(event['line'] > active['begin']['line'] for event in events), 'incomplete grouped data before later phase')
    need(not limited or cut is None, 'cut record after grouped trace limit')
    returned = phases['status'] == 'OBSERVED_SOLVER_RETURN' and not limited and cut is None and active is None
    need(not returned or all('inner_check' in block for block in blocks), 'unmatched group block at solver return')
    status = 'OBSERVED_SOLVER_RETURN' if returned else 'OBSERVED_PARTIAL_GROUPED' if events or rows else 'NO_GROUPED_MARKERS'
    return dict(schema=SCHEMA, status=status, diagnostic_only=True, scientific_readback_granted=False,
        physics_qualified=False, quantity='active-group flux update norm; not equation residual or full-field convergence',
        selected_rows_independently_recomputed=True, all_group_reduction_scope='sealed native capture asserts all active groups; FULL rows permit complete independent max readback',
        event_count=len(rows), grouped_events=rows, grouped_blocks=blocks,
        completed_grouped_checks=sum('inner_check' in block for block in blocks),
        last_grouped_block=blocks[-1] if blocks else None, incomplete_grouped_block=active,
        grouped_trace_limit_observed=limited, truncated_final_record=cut,
        residual_diagnostic=phases,
        full_sample_policy=dict(outer=1, inner=list(FULL_INNERS), otherwise='top three ratio, ties by ascending group'),
        keyflx_scope='fixed reused axial_track: NREG384/NUNK1800, KEYFLX(IR)=3*IR-2',
        limits=dict(log_bytes=MAX_BYTES,line_bytes=MAX_LINE_BYTES,lines=MAX_LINES,group_events=MAX_EVENTS))
