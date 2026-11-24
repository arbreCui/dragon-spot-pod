"""Bounded three-stream saved-log replay; never authenticate a native process.

The original equation baseline, the active parent comparison and the actual
inner-gate witnesses have separate roles. Only the owning executor can bind
these observations to a claim, FD identity, raw exit and complete reaping.
"""
from __future__ import annotations

import hashlib
import io

import a1b2a3_gate_plan_checks as checks
import a1b2a3_gate_readback as gate
import a1b2a3_prefix_forward_execution_analysis as original

need, Refusal = checks.need, checks.Refusal
EXPECTED_CONTRACT_SHA256 = '4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
EXPECTED_GATE_CONTRACT_SHA256 = '618141857a3fe319ded5d47dd8326374edc34038864b01ed88e6d032ee2d1155'
BASELINE_LOG_SHA256 = '4c8ce6f0b3745b9fd8a3d6e7216f81da69186ee3bf2d21323e1a2c5b4b0fe014'
PARENT_LOG_SHA256 = '2a14a14910ba2650b440a1e5643cae34252041a73a224a23421f8d60be92e1c9'
SCHEMA = 'SPOT_GATE_EXECUTION_ANALYSIS_V1'
_PREFIXES = (b'SPOT_EQUATION_', b'SPOT_PREFIX_', b'SPOT_INNER_')
_REFUSALS = tuple(set((checks.Refusal, gate.Refusal, original.rb.Refusal)))


def _checked(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except _REFUSALS as error:
        if type(error) is Refusal:
            raise
        raise Refusal(str(error)) from error


def _contract(expected, expected_gate):
    need(type(expected) is str and expected == EXPECTED_CONTRACT_SHA256 ==
         checks.science.contract_sha256(), 'fixed original residual contract required')
    need(type(expected_gate) is str and expected_gate == EXPECTED_GATE_CONTRACT_SHA256 ==
         checks.contract_sha256(), 'fixed separate gate60 contract required')


class _Replay:
    """Read a bounded prefix without copying the captured log a second time."""
    def __init__(self, buffer, end):
        self.buffer, self.end = buffer, end
        buffer.seek(0)

    def readline(self, limit=-1):
        left = max(0, self.end-self.buffer.tell())
        return self.buffer.readline(left if limit < 0 else min(left, limit))


class _Capture:
    """Capture at most one log; incomplete records remain original raw bytes."""
    def __init__(self, stream, role, check, *, keep=True):
        self.stream, self.role, self.check = stream, role, check
        self.buffer = io.BytesIO() if keep else None
        self.total = 0
        self.partial = None

    def readline(self, limit):
        self.check()
        raw = self.stream.readline(limit)
        need(type(raw) is bytes, 'binary saved-log stream required')
        need(not raw or self.partial is None, 'data after terminal diagnostic fragment')
        before = self.total
        self.total += len(raw)
        need(self.total <= gate.old.MAX_LOG_BYTES and len(raw) <= gate.old.MAX_LINE_BYTES,
             'bounded saved-log capture')
        stripped = raw.lstrip(b' \t')
        if self.role == 'parent':
            need(not stripped.startswith(b'SPOT_INNER_'), 'active parent cannot contain gate intervention')
        if self.role == 'baseline':
            need(not stripped.startswith((b'SPOT_PREFIX_', b'SPOT_INNER_')),
                 'original equation baseline cannot contain prefix or gate intervention')
        if raw and stripped.startswith(_PREFIXES) and not raw.endswith(b'\n'):
            self.partial = dict(offset_bytes=before, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), raw_hex=raw.hex(),
                qualifies_as_record=False)
        if self.buffer is not None:
            self.buffer.write(raw)
        return raw

    def replay(self, *, completed_only=False):
        need(self.buffer is not None, 'captured replay required')
        end = self.partial['offset_bytes'] if completed_only and self.partial else self.total
        return _Replay(self.buffer, end)

    def close(self):
        if self.buffer is not None:
            self.buffer.close()


def _basis(ordered, log_bytes, log_sha256):
    return dict(ordered_records=ordered['ordered_records'],
        ordered_float64_record_sha256=ordered['ordered_float64_record_sha256'],
        raw_diagnostic_bytes_sha256=ordered['raw_diagnostic_bytes_sha256'],
        record_counts=ordered['record_counts'], log_bytes=log_bytes, log_sha256=log_sha256)


def analyze_streams(candidate_stream, baseline_stream, parent_stream, *,
                    expected_contract_sha256, expected_gate_contract_sha256,
                    execution_receipts=None, check=lambda: None):
    """Interpret supplied bytes only; synthetic references confer no provenance."""
    _contract(expected_contract_sha256, expected_gate_contract_sha256)
    need(callable(check), 'budget callback required')
    candidate = _Capture(candidate_stream, 'candidate', check)
    parent = _Capture(parent_stream, 'parent', check)
    baseline = _Capture(baseline_stream, 'baseline', check, keep=False)
    try:
        observed = _checked(gate.read_stream, candidate, check=check, require_complete=False)
        current = _checked(checks.ordered_records, candidate.replay(completed_only=True), check)
        prior = _checked(gate.old.read_stream, parent, check=check)
        need(prior['forward']['complete'] is True and
             prior['original_v1']['diagnostic_window_complete'] is True,
             'complete unchanged active parent window required')
        ordered = _checked(checks.ordered_records, parent.replay(), check)
        need(ordered['ordered_records'] == checks.PARENT_RECORDS and
             ordered['record_counts'] == {gate.old.legacy.PREFIX:1643, gate.old.PREFIX:1495},
             'all 3138 parent records and both original streams required')
        comparison = _checked(checks.compare_parent_records, current['records'], ordered['records'],
            original_window_complete=observed['original_window_complete'], check=check)
        decision = _checked(checks.classify_gate, observed, comparison, native_authenticated=False)
        # The frozen analyzer still owns all four-checkpoint equation decisions.
        # Replaying complete original bytes also keeps its hash and partial flags
        # truthful; it does not own the new gate terminal classification.
        old = _checked(original.analyze_streams, candidate.replay(), baseline,
            expected_contract_sha256=expected_contract_sha256,
            execution_receipts=execution_receipts, check=check)
        need(old['candidate']['log_bytes'] == observed['log_bytes'] == candidate.total and
             old['candidate']['log_sha256'] == observed['log_sha256'], 'same complete candidate bytes')
        need(old['candidate']['diagnostic_window_complete'] == observed['original_window_complete'],
             'both readers agree on the original paired window')
        absent = current['ordered_records'] == 0
        status = ('INDETERMINATE_INCOMPLETE_GATE_WINDOW' if absent and not observed['gate_window_complete'] else
                  'INDETERMINATE_PARENT_COMPARABILITY_FAILED' if not comparison['matched'] else
                  'COMPLETE_GATE_OBSERVATIONS_ONLY' if observed['gate_window_complete'] else
                  'INDETERMINATE_INCOMPLETE_GATE_WINDOW')
        result = dict(old)
        result.update(schema=SCHEMA, original_analysis_schema=old['schema'],
            original_window_analysis_status=old['status'], status=status,
            gate_criteria_contract_sha256=expected_gate_contract_sha256,
            gate_readback=observed, parent_comparison=comparison, gate_decision=decision,
            parent_basis=_basis(ordered, prior['log_bytes'], prior['log_sha256']),
            candidate_old_record_basis=_basis(current, observed['log_bytes'], observed['log_sha256']),
            partial_terminal=candidate.partial,
            no_complete_candidate_records=absent,
            absent_observation_policy='The frozen empty-prefix comparison is unqualified, not proof of a corrupt run or successful exec.',
            reference_roles=dict(candidate='gate60 supplied run log',
                baseline='original equation residual baseline', parent='active first30 comparability only'),
            fixed_reference_identities_verified=False,
            conditional_response_scope='original four-checkpoint residual comparison only; separate gate and native qualification required',
            native_evidence_authenticated=False, native_exit_code=None, native_exit_code_known=False,
            input_provenance_authenticated=False, execution_authorized=False,
            transport_started_by_analysis=False, scientific_acceptance='INDETERMINATE',
            original_problem_convergence_claimed=False,
            gate_authentication='UNAUTHENTICATED_PROTOCOL_REPLAY; owner must verify claim/FD/raw exit/reaping',
            limitations=old['limitations']+[
                'A complete original JT30 window is not a gate STOP.',
                'An EOF diagnostic fragment remains unparsed original bytes; no STOP is synthesized.',
                'Natural JT60 and cap60 retain different reasons; neither exhausts MAXINR=740.',
                'JT31--60 scalar ratios are neither full equation residuals nor a spectral-radius proof.',
                'Raw Host termination and a witnessed inner branch must remain separate.'])
        check()
        return result
    finally:
        candidate.close()
        parent.close()


def _fixed_references(value):
    reference = value['parent_basis']
    need(reference['log_sha256'] == PARENT_LOG_SHA256 and
         reference['ordered_records'] == checks.PARENT_RECORDS and
         reference['record_counts'] == {gate.old.legacy.PREFIX:1643, gate.old.PREFIX:1495} and
         reference['ordered_float64_record_sha256'] == checks.PARENT_RECORD_SHA and
         reference['raw_diagnostic_bytes_sha256'] == checks.PARENT_RAW_SHA and
         value['baseline']['log_sha256'] == BASELINE_LOG_SHA256,
         'fixed original equation and active parent identities cannot be exchanged')


def analyze_paths(candidate_path, baseline_path, parent_path, *, candidate_compression,
                  candidate_sha256, baseline_compression, baseline_sha256,
                  parent_compression, parent_sha256, expected_contract_sha256,
                  expected_gate_contract_sha256, execution_receipts=None, check=lambda: None):
    """Hash/identity-bound files, with both historical reference roles fixed."""
    _contract(expected_contract_sha256, expected_gate_contract_sha256)
    need(callable(check), 'budget callback required')
    pins = {}
    def consume_candidate(candidate):
        def consume_baseline(baseline):
            value, pins['parent'] = _checked(original._read_path, parent_path,
                compression=parent_compression, expected_sha256=parent_sha256, check=check,
                consume=lambda parent: analyze_streams(candidate, baseline, parent,
                    expected_contract_sha256=expected_contract_sha256,
                    expected_gate_contract_sha256=expected_gate_contract_sha256,
                    execution_receipts=execution_receipts, check=check))
            return value
        value, pins['baseline'] = _checked(original._read_path, baseline_path,
            compression=baseline_compression, expected_sha256=baseline_sha256,
            consume=consume_baseline, check=check)
        return value
    value, pins['candidate'] = _checked(original._read_path, candidate_path,
        compression=candidate_compression, expected_sha256=candidate_sha256,
        consume=consume_candidate, check=check)
    _fixed_references(value)
    value.update(inputs=pins, input_identity_verified=True, fixed_reference_identities_verified=True)
    check()
    return value
