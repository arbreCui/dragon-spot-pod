"""Bounded saved-log analysis for the frozen first-forward experiment.

This is an opt-in partial-observation wrapper around the unchanged strict
reader. Only END-qualified dual-stream checkpoints survive a timeout. A full
decision still requires both complete JT30 windows and the frozen criteria.
No child process, native execution, provenance or physical acceptance is granted.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import io

import a1b2a3_equation_execution_analysis as original_analysis
import a1b2a3_prefix_execution_analysis as frozen_io
import a1b2a3_prefix_forward_criteria as criteria
import a1b2a3_prefix_forward_readback as rb

need = rb.need
EXPECTED_CONTRACT_SHA256 = '4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
MAX_RECEIPT_BYTES = frozen_io.MAX_RECEIPT_BYTES


def _read_path(path, *, compression, expected_sha256, consume, check):
    # The frozen control reader has its own Refusal class. Translate only that
    # typed refusal, preserving the original reason/cause and all I/O checks.
    try:
        return frozen_io._read_path(path, compression=compression,
            expected_sha256=expected_sha256, consume=consume, check=check)
    except frozen_io.rb.Refusal as exc:
        raise rb.Refusal(str(exc)) from exc


def _receipts(value):
    try:
        return frozen_io._receipts(value)
    except frozen_io.rb.Refusal as exc:
        raise rb.Refusal(str(exc)) from exc


def _contract(expected):
    need(type(expected) is str and expected == EXPECTED_CONTRACT_SHA256
         and criteria.contract_sha256() == EXPECTED_CONTRACT_SHA256,
         'frozen first-forward PLAN criteria SHA256 required')


def _scan(stream, *, forward, check):
    """Parse every complete record strictly; EOF can only truncate observations."""
    old = rb.legacy.Reader(); new = rb.Reader() if forward else None
    digest = hashlib.sha256(); total = diagnostic = events = 0
    partial = False; lines = []; original_lines = []
    while True:
        check(); raw = stream.readline(rb.MAX_LINE_BYTES+1)
        need(type(raw) is bytes, 'binary saved-log stream required')
        if not raw:
            break
        total += len(raw); digest.update(raw)
        need(total <= rb.MAX_LOG_BYTES and len(raw) <= rb.MAX_LINE_BYTES,
             'saved log/line byte cap')
        stripped = raw.lstrip(b' \t')
        if not stripped.startswith((b'SPOT_EQUATION_', b'SPOT_PREFIX_')):
            continue
        diagnostic += len(raw); events += 1
        need(diagnostic <= rb.MAX_STREAM_BYTES and events <= rb.MAX_EVENTS,
             'saved diagnostic byte/event cap')
        if not raw.endswith(b'\n'):
            partial = True
            # A missing terminator is the final fragment, never a skipped row.
            check(); tail = stream.readline(rb.MAX_LINE_BYTES+1)
            need(type(tail) is bytes and not tail, 'data after partial diagnostic')
            break
        try:
            text = stripped.decode('ascii').strip()
        except UnicodeDecodeError as exc:
            raise rb.Refusal('non-ASCII saved diagnostic') from exc
        if text.startswith(rb.legacy.PREFIX+' '):
            row = rb.legacy.parse_record(text)
            if forward:
                need(row['event'] != 'TRACE_LIMIT', 'trace limit cannot qualify forward window')
                new.before_original(row, old)
            old.consume(row); original_lines.append(raw)
        else:
            need(forward, 'baseline contains a prefix intervention')
            new.consume(rb.parse_record(text), old)
        lines.append(raw)
    check(); original = old.finish(truncated_line=partial)
    complete = original['diagnostic_window_complete'] and not partial and (not forward or new.closed)
    summary = None
    if forward:
        pending = None
        if old.current is not None or new.pending is not None:
            context = old.current or new.pending
            pending = dict(jt=context['jt'], original_expected_event=old.phase,
                forward_pair_pending=None if new.pending is None else new.pending['event'],
                complete_forward_groups_received=len(new.groups),
                complete_forward_blocks_received=len(new.blocks), qualified=False)
        summary = dict(complete=bool(complete), stages=new.stages, events=new.events,
            checkpoints=new.checkpoints, early_natural_end=new.early, pending=pending,
            window_end_seen=new.closed,
            expected_next='CLOSED' if new.closed or new.early else
                new.pending['event'] if new.pending else 'ORIGINAL_'+old.phase)
        # Every retained forward checkpoint was paired with all 370 original
        # groups and all three blocks, then a strictly checked original END.
        need([c['jt'] for c in new.checkpoints] == original['qualified_full_group_checkpoints'],
             'dual-stream END-qualified checkpoint mismatch')
    return dict(log_bytes=total, log_sha256=digest.hexdigest(), diagnostic_bytes=diagnostic,
        diagnostic_events=events, trailing_partial_diagnostic=partial,
        diagnostic_window_complete=bool(complete), original=original, forward=summary,
        lines=lines, original_lines=original_lines)


def _observations(scan):
    observed = original_analysis.analyze_stream(io.BytesIO(b''.join(scan['original_lines'])))
    observed.update(log_sha256=scan['log_sha256'], log_bytes=scan['log_bytes'],
        identity_scope='containing supplied log; strict original records replayed separately')
    if scan['trailing_partial_diagnostic']:
        observed['trailing_partial_line'] = True
        observed['readback_status'] = scan['original']['status']
        observed['diagnostic_window_complete'] = False
        observed['full_window_assessment'] = 'INDETERMINATE'
        observed['mechanism_conditions']['complete_window'] = False
    if scan['forward'] is not None:
        observed['mechanism_hint'] = 'INDETERMINATE'
        observed['mechanism_conditions_scope'] = 'descriptive first-forward trajectory; only the frozen paired comparison owns a conditional decision'
        if not scan['diagnostic_window_complete']:
            observed['full_window_assessment'] = 'INDETERMINATE'
    return observed


def _compact_decision(decision):
    """Retain decisions and all failed group IDs, not 1480 duplicate row maps."""
    result = {key: value for key, value in decision.items() if key != 'group_screens'}
    screens = []
    for jt, groups in decision['group_screens'].items():
        partitions = []
        for lo, hi in ((1, 278), (279, 370)):
            rows = groups[lo-1:hi]
            partitions.append(dict(first=lo, last=hi, groups=len(rows),
                current_solve_groups=sum(r['current_solve'] for r in rows),
                unqualified_groups={key: [r['group'] for r in rows if not r[key]] for key in
                    ('residual_relative_qualified', 'fixed_scale_error_qualified',
                     'geometry_and_expanded_scale_qualified', 'mixed_identity_within_roundoff',
                     'signed_identity_norm_triangle_within_roundoff')},
                fixed_scale_ratio_status_counts=dict(Counter(r['residual_over_fixed_scale']['status'] for r in rows))))
        screens.append(dict(jt=jt, partitions=partitions))
    result['group_qualification_summary'] = screens
    result['compression_scope'] = 'all 370 qualification outcomes at all four checkpoints retained as counts and exact failed-group lists; raw log retains numerical norms'
    return result


def analyze_streams(candidate_stream, baseline_stream, *, expected_contract_sha256,
                    execution_receipts=None, check=lambda: None):
    """Interpret supplied streams only; no status or input identity is invented."""
    _contract(expected_contract_sha256); need(callable(check), 'budget callback required')
    receipts = _receipts(execution_receipts)
    candidate = _scan(candidate_stream, forward=True, check=check)
    baseline = _scan(baseline_stream, forward=False, check=check)
    complete = candidate['diagnostic_window_complete'] and baseline['diagnostic_window_complete']
    decision = None
    if complete:
        current = criteria.read_stream(io.BytesIO(b''.join(candidate['lines'])), check=check)
        current['readback'].update(log_bytes=candidate['log_bytes'], log_sha256=candidate['log_sha256'])
        prior = criteria.original.read_stream(io.BytesIO(b''.join(baseline['lines'])))
        prior.update(log_bytes=baseline['log_bytes'], log_sha256=baseline['log_sha256'])
        decision = _compact_decision(criteria.evaluate(current, prior, check=check))
    missing = [name+'_complete_diagnostic_window' for name, value in
        (('candidate', candidate), ('baseline', baseline)) if not value['diagnostic_window_complete']]
    check()
    return dict(schema='SPOT_PREFIX_FORWARD_EXECUTION_ANALYSIS_V1',
        status='COMPLETE_WINDOW_OBSERVATIONS_ONLY' if complete else 'INDETERMINATE_INCOMPLETE_WINDOW',
        criteria_contract_sha256=expected_contract_sha256,
        candidate={k: v for k, v in candidate.items() if k not in ('lines', 'original_lines')},
        baseline={k: v for k, v in baseline.items() if k not in ('lines', 'original_lines')},
        original_equation_observations=dict(candidate=_observations(candidate), baseline=_observations(baseline)),
        comparison=decision,
        conditional_response=decision['conditional_window_response'] if decision else 'INDETERMINATE_INCOMPLETE_WINDOW',
        missing_requirements=missing, supplied_execution_receipts=receipts,
        receipt_authentication='UNAUTHENTICATED_EXTERNAL_CLAIMS',
        input_identity_verified=False, input_provenance_authenticated=False,
        native_evidence_authenticated=False, native_exit_code=None, native_exit_code_known=False,
        termination_cause='NOT_INFERRED_USE_BOUND_HOST_RECEIPTS',
        original_failed_receipts_policy='Preserve all original receipts and unknown baseline exit; supplied current PASS never replaces them.',
        scientific_acceptance='INDETERMINATE', original_problem_convergence_claimed=False,
        execution_authorized=False, transport_started_by_analysis=False,
        limitations=['Complete windows authenticate diagnostic structure only, never native success or resource compliance.',
            'A path SHA binds saved bytes, not runtime or input provenance.',
            'Only complete dual-stream 370-group checkpoints followed by a validated END are observations.',
            'Ordinary timeout fragments and legal EARLY_NATURAL_END retain prior observations but never qualify a comparison.',
            'The fixed first-prefix cold-scale advance is an engineering observation; loop residual-relative guards remain required.',
            'No signed row reconstruction, full output-vector equivalence, physical convergence or causal percentage is inferred.'])


def analyze_paths(candidate_path, baseline_path, *, candidate_compression, candidate_sha256,
                  baseline_compression, baseline_sha256, expected_contract_sha256,
                  execution_receipts=None, check=lambda: None):
    """Use the frozen hash/identity reader and preserve both nested descriptors."""
    _contract(expected_contract_sha256); need(callable(check), 'budget callback required')
    baseline_pin = None
    def candidate_consumer(candidate):
        nonlocal baseline_pin
        result, baseline_pin = _read_path(baseline_path, compression=baseline_compression,
            expected_sha256=baseline_sha256, check=check,
            consume=lambda baseline: analyze_streams(candidate, baseline,
                expected_contract_sha256=expected_contract_sha256,
                execution_receipts=execution_receipts, check=check))
        return result
    result, candidate_pin = _read_path(candidate_path, compression=candidate_compression,
        expected_sha256=candidate_sha256, check=check, consume=candidate_consumer)
    result['inputs'] = dict(candidate=candidate_pin, baseline=baseline_pin)
    result['input_identity_verified'] = True
    return result
