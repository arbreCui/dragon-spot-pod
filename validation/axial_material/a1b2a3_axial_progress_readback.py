"""Pure, bounded parser for the fixed sparse SPOT_PROGRESS_V1 protocol.

An observed BEGIN is not a completed calculation. The sampled iteration and
group positions are lower bounds; unsampled work may follow the final record.
No result of this module constitutes a convergence or scientific acceptance.
"""
from __future__ import annotations

import re

SCHEMA = 'A1B2A3_AXIAL_PROGRESS_READBACK_V1'
MAX_BYTES = 8 * 2**20
MAX_LINE_BYTES = 4096
MAX_LINES = 100000
MAX_EVENTS = 20000
OUTER_SAMPLES = (1, 2, 3, 10, 25, 50, 100, 200, 370, 500)
INNER_SAMPLES = (1, 2, 3, 10, 25, 50, 100, 200, 370, 500, 740)
GROUP_SAMPLES = (1, 100, 200, 370)
PREAMBLE = ('FLU_ENTER', 'PARAMS_BEGIN', 'PARAMS_END', 'DRIVER_BEGIN',
            'XS_BEGIN', 'XS_END', 'ITERATOR_BEGIN', 'SOLVER_ENTER')
TAIL = ('SOLVER_RETURN', 'ITERATOR_END', 'DRIVER_END', 'FLU_RETURN')
EVENTS = set(PREAMBLE + TAIL + ('B1_INIT_BEGIN', 'B1_INIT_END',
    'OUTER_BEGIN', 'OUTER_END', 'INNER_BEGIN', 'INNER_END',
    'SWEEP_BEGIN', 'SWEEP_END', 'GROUP_BEGIN', 'GROUP_END',
    'B1_OUTER_BEGIN', 'B1_OUTER_END', 'TERMINAL_PASS'))
INTEGER = r'(?:0|[1-9][0-9]*)'
RECORD = re.compile(r'^SPOT_PROGRESS_V1 seq=(' + INTEGER +
    r') event=([A-Z0-9_]+) it=(' + INTEGER + r') jt=(' + INTEGER +
    r') ig=(' + INTEGER + r')$')


class ProgressRefusal(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise ProgressRefusal(message)


def _partial_record(line):
    """Only a lexical prefix of this exact protocol can be a cut final line."""
    rest = line
    for part in ('SPOT_PROGRESS_V1 seq=', 'integer', ' event=', 'event',
                 ' it=', 'integer', ' jt=', 'integer', ' ig=', 'integer'):
        if not rest:
            return True
        if part == 'integer':
            match = re.match(INTEGER, rest)
            if not match:
                return False
            rest = rest[match.end():]
        elif part == 'event':
            match = re.match('[A-Z0-9_]+', rest)
            if not match:
                return False
            word = match.group()
            rest = rest[match.end():]
            if not rest:
                return any(event.startswith(word) for event in EVENTS)
            if word not in EVENTS:
                return False
        else:
            if part.startswith(rest):
                return True
            if not rest.startswith(part):
                return False
            rest = rest[len(part):]
    return not rest


def parse(text):
    need(type(text) is str, 'progress log must be text')
    try:
        size = len(text.encode('utf-8', errors='strict'))
    except UnicodeError as error:
        raise ProgressRefusal('invalid log text encoding') from error
    need(size <= MAX_BYTES, 'progress log byte limit')
    lines = text.split('\n')
    need(len(lines) <= MAX_LINES, 'progress log line limit')
    rows, truncated = [], None
    for index, raw in enumerate(lines):
        need(len(raw.encode('utf-8')) <= MAX_LINE_BYTES, 'progress log line byte limit')
        line = raw.rstrip('\r').lstrip(' \t')
        # CLE input, decorated ECHO, quoted text and compiler source listings
        # cannot supply a native record merely by containing its marker.
        if not line.startswith('SPOT_PROGRESS_'):
            continue
        match = RECORD.fullmatch(line)
        if not match:
            if index == len(lines)-1 and not text.endswith('\n') and _partial_record(line):
                # A cut line is not authority to conceal an already readable
                # invalid sequence or out-of-range numeric field.
                partial = {key: int(value) for key, value in re.findall(r'\b(seq|it|jt|ig)=([0-9]+)(?= |$)', line)}
                need('seq' not in partial or partial['seq'] == len(rows)+1, 'truncated progress sequence mismatch')
                for key, cap in (('it', 500), ('jt', 740), ('ig', 370)):
                    need(key not in partial or partial[key] <= cap, 'truncated progress bound')
                truncated = {'line': index+1, 'text': line}
                continue
            raise ProgressRefusal('malformed or unsupported progress record at line ' + str(index+1))
        seq, event, it, jt, ig = match.groups()
        need(event in EVENTS, 'unknown progress event')
        numbers = tuple(int(value) for value in (seq, it, jt, ig))
        need(numbers[0] == len(rows)+1 and numbers[0] <= MAX_EVENTS, 'continuous bounded progress sequence')
        need(0 <= numbers[1] <= 500 and 0 <= numbers[2] <= 740 and 0 <= numbers[3] <= 370,
             'progress iteration/group bounds')
        rows.append(dict(seq=numbers[0], event=event, it=numbers[1], jt=numbers[2], ig=numbers[3], line=index+1))

    stack, last_completed = [], None
    outer_pos = inner_pos = group_pos = 0
    outer = inner = 0
    sweep_done = b1_outer_done = False
    b1_init_seen = terminal = False
    observed_outer = observed_inner = observed_group = 0
    last_outer = last_inner = last_group = None
    tail_pos = 0

    def push(name, row):
        stack.append(dict(stage=name, entered_at=row))

    def pop(name, row):
        nonlocal last_completed
        need(stack and stack[-1]['stage'] == name, 'mismatched progress completion: ' + name)
        stack.pop()
        last_completed = row

    for index, row in enumerate(rows):
        event, it, jt, ig = (row[key] for key in ('event', 'it', 'jt', 'ig'))
        if index < len(PREAMBLE):
            need(event == PREAMBLE[index] and (it, jt, ig) == (0, 0, 0), 'exact progress preamble')
            if event in ('FLU_ENTER', 'DRIVER_BEGIN', 'ITERATOR_BEGIN', 'SOLVER_ENTER', 'PARAMS_BEGIN', 'XS_BEGIN'):
                push(event.rsplit('_', 1)[0], row)
            else:
                pop(event.rsplit('_', 1)[0], row)
            continue
        if terminal:
            need(tail_pos < len(TAIL) and event == TAIL[tail_pos] and (it, jt, ig) == (0, 0, 0),
                 'exact post-terminal return sequence')
            pop(event.rsplit('_', 1)[0], row)
            tail_pos += 1
            continue
        top = stack[-1]['stage']
        if event == 'B1_INIT_BEGIN':
            need(top == 'SOLVER' and not b1_init_seen and outer_pos == 0 and (it, jt, ig) == (0, 0, 0), 'initial B1 position')
            b1_init_seen = True
            push('B1_INIT', row)
        elif event == 'B1_INIT_END':
            need((it, jt, ig) == (0, 0, 0), 'initial B1 fields')
            pop('B1_INIT', row)
        elif event == 'OUTER_BEGIN':
            need(top == 'SOLVER' and outer_pos < len(OUTER_SAMPLES) and
                 it == OUTER_SAMPLES[outer_pos] and (jt, ig) == (0, 0), 'ordered sampled outer entry')
            outer = it
            outer_pos += 1
            inner_pos = 0
            b1_outer_done = False
            push('OUTER', row)
        elif event == 'INNER_BEGIN':
            need(top == 'OUTER' and not b1_outer_done and it == outer and ig == 0 and
                 inner_pos < len(INNER_SAMPLES) and jt == INNER_SAMPLES[inner_pos], 'ordered sampled inner entry')
            inner = jt
            inner_pos += 1
            group_pos = 0
            sweep_done = False
            push('INNER', row)
        elif event == 'SWEEP_BEGIN':
            need(top == 'INNER' and not sweep_done and (it, jt, ig) == (outer, inner, 0), 'sweep entry fields')
            push('SWEEP', row)
        elif event == 'GROUP_BEGIN':
            need(top == 'SWEEP' and (it, jt) == (1, 1) and group_pos < len(GROUP_SAMPLES) and
                 ig == GROUP_SAMPLES[group_pos], 'ordered first-sweep sampled group')
            group_pos += 1
            push('GROUP', row)
        elif event == 'GROUP_END':
            need(top == 'GROUP' and (it, jt, ig) == (1, 1, GROUP_SAMPLES[group_pos-1]), 'group completion fields')
            pop('GROUP', row)
            observed_group += 1
            last_group = row
        elif event == 'SWEEP_END':
            need(top == 'SWEEP' and (it, jt, ig) == (outer, inner, 0) and
                 ((outer, inner) != (1, 1) or group_pos == len(GROUP_SAMPLES)), 'complete sampled sweep')
            pop('SWEEP', row)
            sweep_done = True
        elif event == 'INNER_END':
            need(top == 'INNER' and sweep_done and (it, jt, ig) == (outer, inner, 0), 'inner completion fields')
            pop('INNER', row)
            observed_inner += 1
            last_inner = row
        elif event == 'B1_OUTER_BEGIN':
            need(top == 'OUTER' and inner_pos > 0 and not b1_outer_done and (it, jt, ig) == (outer, 0, 0), 'outer B1 position')
            push('B1_OUTER', row)
        elif event == 'B1_OUTER_END':
            need((it, jt, ig) == (outer, 0, 0), 'outer B1 fields')
            pop('B1_OUTER', row)
            b1_outer_done = True
        elif event == 'OUTER_END':
            need(top == 'OUTER' and inner_pos > 0 and (it, jt, ig) == (outer, 0, 0), 'outer completion fields')
            pop('OUTER', row)
            observed_outer += 1
            last_outer = row
        elif event == 'TERMINAL_PASS':
            need(top == 'SOLVER' and observed_outer > 0 and 2 <= it <= 500 and it >= outer and
                 (jt, ig) == (0, 0) and (it not in OUTER_SAMPLES or it == outer), 'terminal diagnostic position')
            terminal = True
            last_completed = row
        else:
            raise ProgressRefusal('unexpected progress transition: ' + event)

    returned = bool(rows and rows[-1]['event'] == 'FLU_RETURN')
    need(not returned or truncated is None, 'unexpected truncated record after complete return')
    unobserved = None
    if rows:
        last = rows[-1]
        choices = {'INNER_END': ('jt', INNER_SAMPLES), 'OUTER_END': ('it', OUTER_SAMPLES),
                   'GROUP_END': ('ig', GROUP_SAMPLES)}
        if last['event'] in choices:
            axis, samples = choices[last['event']]
            following = next((x for x in samples if x > last[axis]), None)
            if following is not None and following > last[axis]+1:
                unobserved = dict(axis=axis, first=last[axis]+1, last=following-1,
                    after_record=last['seq'], possible_not_observed=True,
                    note='These sampled-out positions may have executed; the last record does not locate the current iteration.')
    status = ('OBSERVED_SOLVER_RETURN' if returned else 'OBSERVED_PARTIAL_PROGRESS') if rows else 'NO_PROGRESS_MARKERS'
    return dict(schema=SCHEMA, status=status, diagnostic_only=True, scientific_readback_granted=False,
        physics_qualified=False, sampling_lower_bound=True, unsampled_work_may_follow=True,
        event_count=len(rows), events=rows, last_event=rows[-1] if rows else None,
        last_completed=last_completed, entered_not_completed=stack,
        current_entered_not_completed=stack[-1] if stack else None,
        observed_outer_completions=observed_outer, observed_inner_completions=observed_inner,
        observed_group_completions=observed_group, last_completed_outer=last_outer,
        last_completed_inner=last_inner, last_completed_group=last_group,
        terminal_marker_observed=terminal, solver_return_observed=tail_pos >= 1,
        flu_return_observed=returned,
        unobserved_next_interval=unobserved,
        truncated_final_record=truncated,
        limits=dict(log_bytes=MAX_BYTES, line_bytes=MAX_LINE_BYTES, lines=MAX_LINES, events=MAX_EVENTS),
        sampling=dict(outer=list(OUTER_SAMPLES), inner=list(INNER_SAMPLES), first_sweep_groups=list(GROUP_SAMPLES)))
