"""Frozen engineering discrimination for the first-forward diagnostic candidate.

Pure, replayable arithmetic. No process launch, convergence certification,
new denominator floor, fitted threshold, or transport permission is supplied.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import re

import a1b2a3_equation_criteria as original
import a1b2a3_prefix_forward_readback as rb

need = rb.need
SCHEMA = 'SPOT_PREFIX_FORWARD_CRITERIA_CONTRACT_V1'
COMPARISON_JT = (1, 10, 20, 30)
LOOP_UNCHANGED = ('current_defect_inf', 'actual_solve_defect_inf',
    'rhs_assembly_gap_inf', 'old_source_inf', 'prefix_old_inf', 'fixed_rhs_inf',
    'initial_cold_rhs_scale', 'diamond_scaled', 'boundary_scaled')


def contract():
    return dict(schema=SCHEMA, purpose='conditional engineering discrimination only',
        original_contract_sha256=original.contract_sha256(),
        significant_fraction=original.FRACTION, cold_scale_fraction=original.FRACTION,
        original_solver_tolerance='unchanged approximately 5e-8 scalar-update gate in the bound input; never substituted for an equation-residual acceptance threshold',
        scope='IT1, JT1/10/20/30; all 370 GROUP rows and three BLOCKs; loop 279:370 remains active.',
        timing='Exactly two STAGE records between first BEGIN and UPDATE. Each original GROUP/BLOCK is immediately followed by its forward row. JT30 original WINDOW_END precedes forward WINDOW_END. Early natural exit is incomplete.',
        partial='Default criteria rejects missing window closure and ordinary EOF truncation. Readback opt-in may describe explicit EARLY_NATURAL_END checkpoints only, never full-window attribution. A bounded Host must preserve raw timeout logs and historical native status separately.',
        mixed_reference='JT1 prefix 1:278 uses S_new from already updated lower donors, so mixed_source_change is exactly zero. JT1 loop and every later group use S_old. Old assembly is descriptive on the first prefix.',
        compatibility=dict(jt=1, loop_fields=list(LOOP_UNCHANGED),
            loop_update='All non-sequence loop UPDATE fields must match baseline exactly.',
            initial_scales='All 370 initial cold scales and fixed RHS norms must match the unchanged baseline at every checkpoint.',
            limitation='Only these observable summaries are compared. Full old RHS and actual output vectors are not saved and are not certified equal.',
            excluded='Synchronous new-field residual, new/prefix-new source and source-change can differ already at JT1; never require baseline equality.'),
        identity='Use original gamma64 envelope with S_old replaced by S_mix: Q+S_mix+S_new+R+solve_defect+mixed_assembly_gap, plus 128 minimum-subnormal. No signed row operands are logged; this tests the producer norm envelope, not row-wise reconstruction.',
        numerical='Current solve; unchanged original geometry/expanded-scale guards; positive cold scale and residual; E=solve defect+mixed assembly+physical assembly+projection order+mixed identity <=1% residual, and mixed identity within the gamma64 envelope. Overlapping terms are deliberately counted conservatively. Frozen rows supply no current solve qualification.',
        first_prefix='A new predeclared engineering advance qualification: all 278 positive original cold scales, residual <=1% cold scale, E<=1% the same cold scale, current solve, identity and geometry guards. With S_new-S_mix=0, r=-(delta+mixed_gap) up to the measured identity and rounding; E>=|r| in exact arithmetic, so E<=1% residual is not a viable requirement for eliminating that residual. Keep residual-relative diagnostics but do not use them as this advance gate. Large synchronous old/new source change is expected. Compare first prefix residual infinity/L1 against baseline with frozen _trend. This does not alter historical criteria or certify physical accuracy.',
        later_prefix='At JT10/20/30 separately report each prefix residual and source-change <=1% positive initial scale plus geometry/expanded-scale guards; frozen observations do not imply a new solve witness.',
        effect='Separately compare original-equation prefix and loop residual infinity/L1 at JT1/10/20/30, plus full/prefix-to-loop source changes. Use frozen _trend([baseline,candidate], groups), baseline first. Never infer loop divergence, causal percentage or spectral radius from norm trends.',
        attribution='Conditional engineering window response requires exact observable compatibility; original residual-relative baseline and candidate loop witnesses at all four checkpoints; first-prefix fixed-cold-scale qualification plus reduction in both residual norms; baseline first-prefix current error within 1% its positive original cold scale, original identity/geometry guards; and later-prefix fixed-scale observations. Failed loop residual-relative guards leave window attribution INDETERMINATE. First-prefix near-zero residuals remain without relative inference; they may satisfy only the separately declared fixed-scale engineering gate.',
        zero='No denominator floor. Zero cold scale never qualifies. Zero loop residual or insufficient loop residual-relative qualification remains INDETERMINATE. A zero first-prefix residual can satisfy only its explicit positive-cold-scale engineering advance gate, never a relative or physical-accuracy claim.',
        source_formation='Physical assembly and projection-order gaps are measured separately. Their unrelated norm argmaxes cannot be subtracted or treated as a signed equality.',
        limits=dict(log_bytes=rb.MAX_LOG_BYTES, stream_bytes=rb.MAX_STREAM_BYTES,
                    events=rb.MAX_EVENTS, line_bytes=rb.MAX_LINE_BYTES),
        scientific_acceptance='INDETERMINATE', execution_authorized=False)


def contract_sha256():
    return hashlib.sha256(json.dumps(contract(), sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


class _Recorder:
    def __init__(self, stream):
        self.stream = stream; self.lines = []

    def readline(self, limit):
        line = self.stream.readline(limit)
        if isinstance(line, bytes) and line.lstrip(b' \t').startswith((b'SPOT_EQUATION_', b'SPOT_PREFIX_')):
            self.lines.append(line)
        return line


class _Replay:
    def __init__(self, lines):
        self.lines = iter(lines)

    def readline(self, limit):
        line = next(self.lines, b'')
        need(len(line) <= limit, 'replay line cap')
        return line


def read_stream(stream, *, check=lambda: None):
    recorder = _Recorder(stream)
    summary = rb.read_stream(recorder, check=check)
    return dict(schema='SPOT_PREFIX_FORWARD_CRITERIA_EVIDENCE_V1', readback=summary,
                replay_lines=[line.decode('ascii') for line in recorder.lines])


def _replay(evidence, check):
    need(type(evidence) is dict and evidence.get('schema') == 'SPOT_PREFIX_FORWARD_CRITERIA_EVIDENCE_V1',
         'forward criteria evidence schema')
    lines = evidence.get('replay_lines')
    need(type(lines) is list and len(lines) <= rb.MAX_EVENTS, 'bounded diagnostic replay required')
    raw = []; size = 0
    for line in lines:
        check(); need(type(line) is str and len(line) <= rb.MAX_LINE_BYTES, 'replay line type/length')
        try:
            item = line.encode('ascii')
        except UnicodeEncodeError as exc:
            raise rb.Refusal('non-ASCII replay line') from exc
        size += len(item)
        need(size <= rb.MAX_STREAM_BYTES and item.endswith(b'\n'), 'replay cap or truncation')
        need(item.lstrip(b' \t').startswith((rb.PREFIX.encode()+b' ', rb.legacy.PREFIX.encode()+b' ')),
             'non-diagnostic replay record')
        raw.append(item)
    actual = rb.read_stream(_Replay(raw), check=check, include_records=True)
    saved = evidence.get('readback'); archive = {'log_bytes', 'log_sha256'}
    need(type(saved) is dict, 'saved readback required')
    expected = {k: v for k, v in actual.items() if k not in archive | {'original_records', 'forward_records'}}
    need({k: v for k, v in saved.items() if k not in archive} == expected, 'readback differs from replay')
    need(type(saved.get('log_bytes')) is int and size <= saved['log_bytes'] <= rb.MAX_LOG_BYTES,
         'original whole-log byte cap')
    need(type(saved.get('log_sha256')) is str and re.fullmatch('[0-9a-f]{64}', saved['log_sha256']),
         'whole-log archival SHA required')
    return actual


def _groups(records):
    return {(r['jt'], r['group']): r for r in records if r['event'] == 'GROUP'}


def _blocks(records):
    return {(r['jt'], r['first'], r['last']): r for r in records if r['event'] == 'BLOCK'}


def _identity_bound(old, new):
    # Same six-norm derivation and epsilon as the frozen original, with mixed S.
    row = dict(old, old_source_inf=new['mixed_source_inf'],
        rhs_assembly_gap_inf=new['mixed_assembly_gap_inf'])
    return original._identity_bound(row)


def _screen(old, new):
    view = original._group(old); residual = old['residual_inf']; scale = old['initial_cold_rhs_scale']
    geometry = (view['geometry_screen'] == 'WITHIN_ENGINEERING_LIMITS'
                and view['expanded_scale_zero_count'] == 0)
    solved = bool(old['solved_this_sweep']); bound = _identity_bound(old, new) if solved else None
    error = (sum((Fraction(new[k]) for k in ('actual_solve_defect_inf', 'mixed_assembly_gap_inf',
        'physical_assembly_gap_inf', 'projection_order_gap_inf', 'mixed_identity_gap_inf')), Fraction())
        if solved else None)
    triangle = bool(solved and bound is not None and Fraction(residual) <=
        sum((Fraction(new[k]) for k in ('mixed_source_change_inf', 'actual_solve_defect_inf',
            'mixed_assembly_gap_inf', 'mixed_identity_gap_inf')), Fraction()) + Fraction(bound))
    identity = solved and bound is not None and new['mixed_identity_gap_inf'] <= bound and triangle
    relative = bool(solved and scale > 0 and residual > 0 and geometry and identity and
                    error <= Fraction(original.FRACTION)*Fraction(residual))
    fixed = bool(solved and scale > 0 and geometry and identity and
                 error <= Fraction(original.FRACTION)*Fraction(scale))
    return dict(group=old['group'], current_solve=solved, residual_relative_qualified=relative,
        fixed_scale_error_qualified=fixed, geometry_and_expanded_scale_qualified=geometry,
        mixed_identity_within_roundoff=bool(identity), mixed_identity_bound=bound,
        signed_identity_norm_triangle_within_roundoff=triangle,
        combined_error_upper=None if error is None else original._up(error),
        residual_over_fixed_scale=original._ratio(residual, scale),
        identity_over_residual=original._ratio(new['mixed_identity_gap_inf'], residual) if solved else None,
        signed_rows_reconstructed=False)


def _baseline_guard(row):
    view = original._group(row)
    return bool(row['initial_cold_rhs_scale'] > 0 and row['residual_inf'] > 0
        and view['numerical_screen'] == 'ERROR_SMALL_RELATIVE_TO_OBSERVED_RESIDUAL'
        and Fraction(row['identity_gap_inf']) <= Fraction(original.FRACTION)*Fraction(row['residual_inf']))


def _baseline_prefix_fixed_guard(row):
    view = original._group(row)
    return bool(row['solved_this_sweep'] and row['initial_cold_rhs_scale'] > 0
        and view['identity_screen'] == 'WITHIN_ROUNDOFF_ENVELOPE'
        and view['geometry_screen'] == 'WITHIN_ENGINEERING_LIMITS'
        and view['expanded_scale_zero_count'] == 0 and
        sum((Fraction(row[k]) for k in ('actual_solve_defect_inf', 'rhs_assembly_gap_inf',
            'identity_gap_inf')), Fraction()) <= Fraction(original.FRACTION)*Fraction(row['initial_cold_rhs_scale']))


def baseline_summary(evidence, *, check=lambda: None):
    """Describe saved baseline observations without upgrading historical status."""
    check(); _, summary = original._replay(evidence)
    need(summary['diagnostic_window_complete'], 'complete baseline window required')
    rows = _groups(evidence['criteria_records']); checkpoints = []
    for jt in COMPARISON_JT:
        partitions = []
        for lo, hi in ((1, 278), (279, 370)):
            failed = []; frozen = []; zero = []; fixed_failed = []
            for g in range(lo, hi+1):
                check(); row = rows[jt, g]
                if not row['solved_this_sweep']: frozen.append(g)
                if row['residual_inf'] == 0 or row['initial_cold_rhs_scale'] == 0: zero.append(g)
                if not _baseline_guard(row): failed.append(g)
                if not _baseline_prefix_fixed_guard(row): fixed_failed.append(g)
            partitions.append(dict(first=lo, last=hi, groups=hi-lo+1,
                current_numerical_unqualified_groups=failed, frozen_groups=frozen,
                current_fixed_scale_error_unqualified_groups=fixed_failed,
                zero_residual_or_cold_scale_groups=zero))
        checkpoints.append(dict(jt=jt, partitions=partitions))
    return dict(schema='SPOT_PREFIX_FORWARD_BASELINE_SUMMARY_V1',
        status='SAVED_OBSERVATIONS_REPLAYED', complete_window=True, checkpoints=checkpoints,
        archival_log_sha256=evidence.get('log_sha256'), contract_sha256=original.contract_sha256(),
        native_status='UNCHANGED_HISTORICAL_STATUS_REQUIRES_HOST_BINDING',
        native_success_inferred=False, scientific_acceptance='INDETERMINATE',
        new_candidate_evidence_present=False, transport_started=False)


def _observable_compatibility(base, candidate):
    a = _groups(base); b = _groups(candidate); mismatches = []
    for jt in COMPARISON_JT:
        for g in range(1, 371):
            for key in ('initial_cold_rhs_scale', 'fixed_rhs_inf'):
                if rb.bits(a[jt, g][key]) != rb.bits(b[jt, g][key]):
                    mismatches.append(dict(jt=jt, group=g, field=key))
    for g in range(279, 371):
        for key in LOOP_UNCHANGED:
            if rb.bits(a[1, g][key]) != rb.bits(b[1, g][key]):
                mismatches.append(dict(jt=1, group=g, field=key))
    def update(records):
        rows = [r for r in records if r['event'] == 'UPDATE' and r['jt'] == 1 and r['first'] == 279]
        need(len(rows) == 1, 'missing first loop UPDATE')
        return {k: rb.bits(v) if type(v) is float else (type(v).__name__, v)
                for k, v in rows[0].items() if k != 'seq'}
    if update(base) != update(candidate):
        mismatches.append(dict(jt=1, field='loop_UPDATE'))
    return dict(status='EXACT_OBSERVABLE_SUMMARY_MATCH' if not mismatches else 'OBSERVABLE_SUMMARY_MISMATCH',
                mismatches=mismatches, full_rhs_or_solution_vector_equivalence='NOT_OBSERVABLE')


def evaluate(candidate_evidence, baseline_evidence, *, check=lambda: None):
    candidate = _replay(candidate_evidence, check)
    _, baseline_summary = original._replay(baseline_evidence)
    need(baseline_summary['diagnostic_window_complete'], 'complete baseline window required')
    baseline = baseline_evidence['criteria_records']; records = candidate['original_records']
    before = _groups(baseline); current = _groups(records); mixed = _groups(candidate['forward_records'])
    compatibility = _observable_compatibility(baseline, records)
    screens = {}
    for jt in COMPARISON_JT:
        screens[jt] = []
        for g in range(1, 371):
            check(); screens[jt].append(_screen(current[jt, g], mixed[jt, g]))
    base_blocks = _blocks(baseline); blocks = _blocks(records); observations = []
    for jt in COMPARISON_JT:
        for lo, hi in ((1, 278), (279, 370)):
            for field in ('residual_inf', 'residual_L1', 'source_change_inf', 'source_change_L1',
                          'prefix_to_loop_change_inf', 'prefix_to_loop_change_L1'):
                a = base_blocks[jt, lo, hi][field]; b = blocks[jt, lo, hi][field]
                trend = original._trend([a, b], hi-lo+1)['pairs'][0]
                observations.append(dict(jt=jt, first=lo, last=hi, field=field,
                    baseline=a, candidate=b, **trend))
    def fixed_observation(jt, include_source):
        rows = [current[jt, g] for g in range(1, 279)]
        return all(r['initial_cold_rhs_scale'] > 0 and
            Fraction(max(r['residual_inf'], r['source_change_inf']) if include_source else r['residual_inf'])
            <= Fraction(original.FRACTION)*Fraction(r['initial_cold_rhs_scale']) for r in rows)
    first_small = fixed_observation(1, False)
    first_errors = all(r['fixed_scale_error_qualified'] for r in screens[1][:278])
    prefix_reduced = all(r['direction'] == 'DECREASE' for r in observations if
        r['jt'] == 1 and r['first'] == 1 and r['field'] in ('residual_inf', 'residual_L1'))
    later_prefix = all(fixed_observation(jt, True) and all(r['geometry_and_expanded_scale_qualified']
                       for r in screens[jt][:278]) for jt in (10, 20, 30))
    guards = dict(complete_window=True,
        compatible_observable_summaries=compatibility['status'] == 'EXACT_OBSERVABLE_SUMMARY_MATCH',
        baseline_loop_current_numerical=all(_baseline_guard(before[jt, g]) for jt in COMPARISON_JT for g in range(279, 371)),
        baseline_first_prefix_fixed_scale_error_qualified=all(_baseline_prefix_fixed_guard(before[1, g]) for g in range(1, 279)),
        first_prefix_fixed_scale_small=first_small, first_prefix_fixed_scale_error_qualified=first_errors,
        first_prefix_residual_reduction_observed=prefix_reduced,
        loop_current_residual_relative_qualified=all(r['residual_relative_qualified'] for jt in COMPARISON_JT for r in screens[jt][278:]),
        later_prefix_fixed_scale_observations=later_prefix)
    response_rows = [r for r in observations if r['jt'] in (10, 20, 30) and r['first'] == 279
                     and r['field'] in ('residual_inf', 'residual_L1')]
    directions = {r['direction'] for r in response_rows}
    response = ('INDETERMINATE_GUARDS_NOT_SATISFIED' if not all(guards.values()) else
        'CONDITIONAL_OBSERVED_LOOP_RESIDUAL_REDUCTION' if directions == {'DECREASE'} else
        'CONDITIONAL_OBSERVED_LOOP_RESIDUAL_INCREASE' if directions == {'INCREASE'} else
        'NO_SIGNIFICANT_LOOP_RESIDUAL_DIFFERENCE' if directions == {'NO_SIGNIFICANT_CHANGE'} else
        'MIXED_OBSERVABLE_LOOP_RESPONSE')
    return dict(schema='SPOT_PREFIX_FORWARD_CRITERIA_V1', contract=contract(), contract_sha256=contract_sha256(),
        compatibility=compatibility, guards=guards, group_screens=screens, observations=observations,
        first_prefix=dict(fixed_scale_small=first_small, fixed_scale_error_qualified=first_errors,
            residual_reduced_in_both_norms=prefix_reduced,
            all_residual_relative_qualified=all(r['residual_relative_qualified'] for r in screens[1][:278]),
            residual_relative_role='DESCRIPTIVE_NOT_A_GATE_FOR_TARGETED_RESIDUAL_ELIMINATION',
            baseline_residual_relative_unqualified_groups=[g for g in range(1, 279) if not _baseline_guard(before[1, g])],
            status='FIXED_SCALE_ADVANCE_OBSERVED' if first_small and first_errors and prefix_reduced
                   and guards['compatible_observable_summaries'] else
                   'INDETERMINATE_FIRST_PREFIX_ADVANCE', synchronous_source_change_is_not_a_success_gate=True),
        conditional_window_response=response,
        loop_residual_trends={norm: original._trend([blocks[jt, 279, 370]['residual_'+norm]
            for jt in COMPARISON_JT], 92) for norm in ('inf', 'L1')},
        loop_residual_remaining=[dict(jt=jt, above_cold_scale_engineering_fraction=sum(
            current[jt, g]['initial_cold_rhs_scale'] > 0 and Fraction(current[jt, g]['residual_inf']) >
            Fraction(original.FRACTION)*Fraction(current[jt, g]['initial_cold_rhs_scale']) for g in range(279, 371)),
            zero_cold_scales=sum(current[jt, g]['initial_cold_rhs_scale'] == 0 for g in range(279, 371)))
            for jt in COMPARISON_JT],
        source_formation_certified=False, signed_rows_reconstructed=False,
        native_evidence_authenticated=False, native_authentication='REQUIRED_FROM_ENCLOSING_HOST',
        scientific_acceptance='INDETERMINATE', original_problem_convergence_claimed=False,
        execution_authorized=False, transport_started_by_reader=False)


def evaluate_stream(candidate_stream, baseline_stream, *, check=lambda: None):
    return evaluate(read_stream(candidate_stream, check=check), original.read_stream(baseline_stream), check=check)
