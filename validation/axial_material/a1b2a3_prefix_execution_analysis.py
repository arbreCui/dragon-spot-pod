"""Bounded saved-log analysis for the frozen fixed-prefix experiment.

No execution, input provenance, native exit, or physical acceptance is granted
here. The enclosing Host binds this reader, both log pins, the frozen contract,
and its original/new terminal receipts. Missing closure keeps observations but
never qualifies a comparison. Invalid complete records remain hard failures.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat

import a1b2a3_equation_execution_analysis as old_analysis
import a1b2a3_prefix_control_criteria as criteria
import a1b2a3_prefix_control_readback as rb

need = rb.need
MAX_RECEIPT_BYTES = 2 * 2**20


def _contract(expected):
    need(type(expected) is str and expected == criteria.contract_sha256(),
         'frozen PLAN criteria SHA256 required')


def _receipts(value):
    """Opaque preservation only; even caller-supplied PASS/exit=0 is untrusted."""
    need(value is None or type(value) is dict, 'receipt claims must be a dictionary')
    if value is None:
        return None
    try:
        raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise rb.Refusal('finite JSON receipt claims required') from exc
    need(len(raw.encode()) <= MAX_RECEIPT_BYTES, 'receipt claims byte cap')
    return json.loads(raw)


def _scan(stream, *, control, check):
    """Keep END-qualified prefixes using unchanged frozen record validators."""
    old = rb.legacy.Reader()
    new = rb.Reader() if control else None
    digest = hashlib.sha256()
    total = diagnostic = events = 0
    partial = False
    lines = []
    original_lines = []
    while True:
        check()
        raw = stream.readline(rb.MAX_LINE_BYTES + 1)
        need(type(raw) is bytes, 'binary saved-log stream required')
        if not raw:
            break
        total += len(raw)
        digest.update(raw)
        need(total <= rb.MAX_LOG_BYTES and len(raw) <= rb.MAX_LINE_BYTES,
             'saved log/line byte cap')
        stripped = raw.lstrip(b' \t')
        if not stripped.startswith((b'SPOT_EQUATION_', b'SPOT_PREFIX_CONTROL_')):
            continue
        diagnostic += len(raw)
        events += 1
        need(diagnostic <= rb.MAX_STREAM_BYTES and events <= rb.MAX_EVENTS,
             'saved diagnostic byte/event cap')
        if not raw.endswith(b'\n'):
            partial = True
            # A partial diagnostic must be the terminal fragment, not a hole.
            need(not stream.readline(rb.MAX_LINE_BYTES + 1), 'data after partial diagnostic')
            break
        try:
            text = stripped.decode('ascii').strip()
        except UnicodeDecodeError as exc:
            raise rb.Refusal('non-ASCII saved diagnostic') from exc
        if text.startswith(rb.legacy.PREFIX):
            need(not control or new.phase not in ('GROUP', 'BLOCK', 'END'),
                 'original event inside control checkpoint')
            row = rb.legacy.parse_record(text)
            if control and row['event'] == 'BEGIN' and row['jt'] >= 10:
                need(row['active_from'] <= 279, 'loop freeze during controlled window')
            old.consume(row)
            original_lines.append(raw)
        else:
            need(control, 'baseline contains a controlled intervention')
            new.consume(rb.parse_record(text), old)
        lines.append(raw)
    check()
    original = old.finish(truncated_line=partial)
    new_complete = bool(control and new.phase == 'DONE' and len(new.checkpoints) == 4)
    complete = original['diagnostic_window_complete'] and not partial and (not control or new_complete)
    return dict(log_bytes=total, log_sha256=digest.hexdigest(), diagnostic_bytes=diagnostic,
        diagnostic_events=events, trailing_partial_diagnostic=partial,
        diagnostic_window_complete=bool(complete), original=original,
        control=None if not control else dict(complete=new_complete and not partial,
            expected_next_event=new.phase, checkpoints=new.checkpoints, stop=new.stop,
            pending=None if new.phase not in ('GROUP', 'BLOCK', 'END') else
                dict(jt=new.header['jt'], groups_received=len(new.groups), expected_event=new.phase)),
        lines=lines, original_lines=original_lines)


def _observations(scan):
    # This retains original-equation block observations, not modified-equation
    # acceptance. Its complete-window diagnosis is not the control decision.
    observed = old_analysis.analyze_stream(io.BytesIO(b''.join(scan['original_lines'])))
    observed['log_sha256'] = scan['log_sha256']
    observed['log_bytes'] = scan['log_bytes']
    observed['identity_scope'] = 'containing supplied log; original records replayed separately'
    if scan['trailing_partial_diagnostic']:
        observed['trailing_partial_line'] = True
        observed['readback_status'] = scan['original']['status']
        observed['diagnostic_window_complete'] = False
        observed['full_window_assessment'] = 'INDETERMINATE'
        observed['mechanism_hint'] = 'INDETERMINATE'
        observed['mechanism_conditions']['complete_window'] = False
    if scan['control'] is not None:
        observed['mechanism_hint'] = 'INDETERMINATE'
        observed['mechanism_conditions_scope'] = 'descriptive only: controlled trajectory; use frozen dual-residual comparison'
    return observed


def analyze_streams(candidate_stream, baseline_stream, *, expected_contract_sha256,
                    execution_receipts=None, check=lambda: None):
    """Pure manufactured/saved stream interpretation; no input authentication."""
    _contract(expected_contract_sha256)
    need(callable(check), 'budget callback required')
    receipts = _receipts(execution_receipts)
    candidate = _scan(candidate_stream, control=True, check=check)
    baseline = _scan(baseline_stream, control=False, check=check)
    complete = candidate['diagnostic_window_complete'] and baseline['diagnostic_window_complete']
    decision = None
    if complete:
        # The exact frozen interpreter, including dual residuals, compatibility,
        # timing, all numerical guards and four comparisons, owns this decision.
        current = criteria.read_stream(io.BytesIO(b''.join(candidate['lines'])), check=check)
        current['readback'].update(log_bytes=candidate['log_bytes'], log_sha256=candidate['log_sha256'])
        prior = criteria.original.read_stream(io.BytesIO(b''.join(baseline['lines'])))
        prior.update(log_bytes=baseline['log_bytes'], log_sha256=baseline['log_sha256'])
        decision = criteria.evaluate(current, prior, check=check)
    missing = []
    for name, scan in (('candidate', candidate), ('baseline', baseline)):
        if not scan['diagnostic_window_complete']:
            missing.append(name + '_complete_diagnostic_window')
    check()
    return dict(schema='SPOT_PREFIX_EXECUTION_ANALYSIS_V1',
        status='COMPLETE_WINDOW_OBSERVATIONS_ONLY' if complete else 'INDETERMINATE_INCOMPLETE_WINDOW',
        criteria_contract_sha256=expected_contract_sha256,
        candidate={k:v for k,v in candidate.items() if k not in ('lines', 'original_lines')},
        baseline={k:v for k,v in baseline.items() if k not in ('lines', 'original_lines')},
        original_equation_observations=dict(candidate=_observations(candidate), baseline=_observations(baseline)),
        comparison=decision,
        conditional_response=decision['conditional_response'] if decision else 'INDETERMINATE_INCOMPLETE_WINDOW',
        missing_requirements=missing,
        supplied_execution_receipts=receipts,
        receipt_authentication='UNAUTHENTICATED_EXTERNAL_CLAIMS',
        input_identity_verified=False, input_provenance_authenticated=False,
        native_evidence_authenticated=False, native_exit_code=None, native_exit_code_known=False,
        termination_cause='NOT_INFERRED_USE_BOUND_HOST_RECEIPTS',
        original_failed_receipts_policy='Preserve original receipts and unknown exit; never replace them with new terminal claims.',
        scientific_acceptance='INDETERMINATE', original_problem_convergence_claimed=False,
        execution_authorized=False, transport_started_by_analysis=False,
        limitations=['Complete diagnostics do not authenticate native completion or Host limits.',
            'SHA-bound files do not establish runtime, input or process provenance.',
            'Conditional observations require separate enclosing Host evidence authentication.',
            'Only END-qualified complete checkpoints are retained; incomplete windows never qualify a comparison.',
            'An intervention response proves neither original-problem convergence nor a causal percentage.'])


def _read_path(path, *, compression, expected_sha256, consume, check):
    need(compression in ('gzip', 'none'), 'explicit log compression required')
    need(type(expected_sha256) is str and re.fullmatch('[0-9a-f]{64}', expected_sha256) is not None,
         'expected log SHA256 required')
    path = Path(path).absolute()
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink saved-log path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'single regular saved log required')
    need(before.st_size <= rb.MAX_LOG_BYTES, 'stored log byte cap')
    keys = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    identity = lambda item: tuple(getattr(item, key) for key in keys)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as source:
        need(identity(before) == identity(os.fstat(source.fileno())), 'saved log changed before open')
        digest = hashlib.sha256()
        count = 0
        while True:
            check()
            block = source.read(2**16)
            if not block:
                break
            count += len(block)
            need(count <= rb.MAX_LOG_BYTES, 'saved log hash-read byte cap')
            digest.update(block)
        need(digest.hexdigest() == expected_sha256, 'saved log SHA256 mismatch')
        source.seek(0)
        try:
            if compression == 'gzip':
                with gzip.GzipFile(fileobj=source, mode='rb') as stream:
                    result = consume(stream)
            else:
                result = consume(source)
        except (gzip.BadGzipFile, EOFError) as exc:
            raise rb.Refusal('invalid or incomplete gzip saved log') from exc
        after = os.fstat(source.fileno())
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'saved-log path became symlink')
    need(identity(before) == identity(after) == identity(path.lstat()), 'saved log changed during read')
    check()
    return result, dict(path=str(path), compression=compression, bytes=before.st_size,
                        sha256=expected_sha256, identity_unchanged=True)


def analyze_paths(candidate_path, baseline_path, *, candidate_compression, candidate_sha256,
                  baseline_compression, baseline_sha256, expected_contract_sha256,
                  execution_receipts=None, check=lambda: None):
    """Hash-bound path interface for Host use; neither pin authenticates execution."""
    _contract(expected_contract_sha256)
    need(callable(check), 'budget callback required')
    # Nested descriptors keep candidate identity checked again after baseline and
    # interpretation. No persistent log is rewritten, recompressed or replaced.
    baseline_pin = None
    def candidate_consumer(candidate):
        nonlocal baseline_pin
        value, baseline_pin = _read_path(baseline_path, compression=baseline_compression,
            expected_sha256=baseline_sha256, check=check,
            consume=lambda baseline: analyze_streams(candidate, baseline,
                expected_contract_sha256=expected_contract_sha256,
                execution_receipts=execution_receipts, check=check))
        return value
    result, candidate_pin = _read_path(candidate_path, compression=candidate_compression,
        expected_sha256=candidate_sha256, check=check, consume=candidate_consumer)
    result['inputs'] = dict(candidate=candidate_pin, baseline=baseline_pin)
    result['input_identity_verified'] = True
    return result
