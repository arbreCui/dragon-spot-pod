"""Offline arithmetic review of saved fixed-prefix results; never admission.

Frozen per-group decisions are replayed unchanged. Intervals here enclose norms
of the producer's *computed binary64 rows*, conditional on its recorded maxima.
They do not enclose the exact physical equation or certify source formation.
"""
from __future__ import annotations

import time
STARTED = time.monotonic()
from fractions import Fraction as F
import argparse
import gzip
import json
import math
import os
from pathlib import Path
import sys
import unittest

import a1b2a3_prefix_control_criteria as frozen

U = F(1, 2**53)
ETA = F(1, 2**1074)
ROWS = 1536
ERROR_FIELDS = ('actual_solve_defect_inf', 'control_assembly_gap_inf',
                'injection_gap_inf', 'source_formation_gap_inf')
HERE = Path(__file__).resolve().parent
SOURCES = (HERE / 'a1b2a3_prefix_roundoff_review.py',
           HERE / 'test_a1b2a3_prefix_roundoff_review.py')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def nonnegative(value):
    need(type(value) in (int, float) and math.isfinite(value) and value >= 0,
         'finite nonnegative scalar required')
    return F(value)


def gamma(n):
    need(type(n) is int and 0 <= n <= 1000000, 'bounded operation count')
    return n*U/(1-n*U)


def outward(value, direction):
    result = float(value)
    need(math.isfinite(result), 'finite report endpoint required')
    if (direction < 0 and F(result) > value) or (direction > 0 and F(result) < value):
        result = math.nextafter(result, -math.inf if direction < 0 else math.inf)
    need(math.isfinite(result), 'finite outward endpoint required')
    return result


def packed_interval(interval):
    lo, hi = interval
    need(0 <= lo <= hi, 'ordered nonnegative interval')
    return dict(lower=outward(lo, -1), upper=outward(hi, 1))


def exact(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator),
                nearest=float(value))


def sum_interval(measured, rows):
    """Nonnegative serial binary64 sum, including conservative subnormal error.

    |s-S| <= gamma_n*S + n*eta/(1-n*u). Invert that inequality, rather
    than treating the reported sum as exact. n includes the initial +0.
    """
    s = nonnegative(measured)
    g = gamma(rows)
    additive = rows*ETA/(1-rows*U)
    return max(F(0), (s-additive)/(1+g)), (s+additive)/(1-g)


def norm_intervals(groups, stem):
    need(bool(groups), 'nonempty row groups')
    inf = max(nonnegative(row[stem+'_inf']) for row in groups)
    l1 = [sum_interval(row[stem+'_L1'], row['checked_rows']) for row in groups]
    return dict(inf=(inf, inf), L1=(sum((v[0] for v in l1), F()),
                                  sum((v[1] for v in l1), F())))


def engineering_proxy(row):
    """The frozen diagnostic sum; NOT an exact-equation error certificate."""
    return sum((nonnegative(row[k]) for k in ERROR_FIELDS), F()) + abs(F(row['witness_g']))


def row_identity_bound(row):
    """Conditional bound for exact differences of computed row scalars.

    Producer chooses witness_g by MAX(abs(gap)), not by its normalized ratio.
    Two rounded subtractions form gap=(ro-rc)-dp. Its rounding envelope is
    gamma_2*(|ro|+|rc|+|dp|)+2*eta. Relating ro to original V1 additionally
    uses measured formation=(original_rhs-v1_rhs) and two rounded residual
    subtractions. The result-based error bound is (u*|fl(x)|+eta)/(1-u).
    """
    r = nonnegative(row['original_residual_inf'])
    c = nonnegative(row['control_residual_inf'])
    d = nonnegative(row['feed_bias_inf'])
    v = nonnegative(row['original_v1_residual_inf'])
    formation = nonnegative(row['source_formation_gap_inf'])
    dual = abs(F(row['witness_g'])) + gamma(2)*(r+c+d) + 2*ETA
    bridge = (formation + U*(r+v) + 3*ETA)/(1-U)
    return dual + bridge


def block_budgets(groups):
    need([r['group'] for r in groups] == list(range(279, 371)), 'all 92 groups required')
    need(all(type(r['checked_rows']) is int and r['checked_rows'] == ROWS for r in groups),
         'all 1536 rows per group required')
    proxies = [engineering_proxy(r) for r in groups]
    identities = [row_identity_bound(r) for r in groups]
    return dict(
        proxy=dict(inf=max(proxies), L1=sum((ROWS*x for x in proxies), F())),
        identity=dict(inf=max(identities), L1=sum((ROWS*x for x in identities), F())))


def ratio_upper(numerator, denominator_interval):
    lower = denominator_interval[0]
    return None if lower <= 0 else outward(numerator/lower, 1)


def separated(a, b):
    """Exploratory norm comparison using the existing 1% effect size."""
    fraction = F(frozen.original.FRACTION)
    if b[0]-a[1] > fraction*a[1]:
        return 'INCREASE'
    if a[0]-b[1] > fraction*a[1]:
        return 'DECREASE'
    return 'UNRESOLVED_BY_INTERVAL'


def inflate(interval, radius):
    need(radius >= 0, 'nonnegative inflation')
    return max(F(), interval[0]-radius), interval[1]+radius


def witness_review(row):
    # Exact rational computations on logged binary64 inputs, not lost vectors.
    vals = {k: F(row['witness_'+k]) for k in ('a', 'q', 'll_new', 'anchor', 'dx', 'r_control')}
    recorded_a = vals['a'] + vals['anchor'] - vals['dx']
    component = vals['q'] + vals['ll_new'] + vals['anchor'] - vals['dx']
    return dict(group=row['group'], jt=row['jt'], angle=row['witness_angle'],
        height=row['witness_height'], actual_control=float(vals['r_control']),
        recorded_a_exact_control=exact(recorded_a), component_exact_control=exact(component),
        actual_minus_recorded_a=exact(vals['r_control']-recorded_a),
        actual_minus_components=exact(vals['r_control']-component),
        rounding_in_a=exact(vals['a']-vals['q']-vals['ll_new']),
        error_proxy=outward(engineering_proxy(row), 1),
        control_residual_inf=row['control_residual_inf'],
        error_proxy_over_control=ratio_upper(engineering_proxy(row),
            (F(row['control_residual_inf']), F(row['control_residual_inf']))),
        scope='selected maximum absolute cancellation-gap witness only; not all-row exact replay')


def analyze(candidate, baseline, check=lambda: None):
    decision = frozen.evaluate(candidate, baseline, check=check)
    current = frozen._replay(candidate, check)
    controls = frozen._groups(current['control_records'])
    reference = frozen._groups(baseline['criteria_records'])
    cases = []
    for jt in (20, 30):
        check()
        groups = [controls[jt, g] for g in range(279, 371)]
        budgets = block_budgets(groups)
        norms = {stem: norm_intervals(groups, stem) for stem in
                 ('control_residual', 'original_v1_residual', 'feed_bias')}
        base_rows = [dict(reference[jt, g], checked_rows=ROWS) for g in range(279, 371)]
        base_norms = norm_intervals(base_rows, 'residual')
        base_proxy = [sum((nonnegative(r[k]) for k in
            ('actual_solve_defect_inf', 'rhs_assembly_gap_inf', 'identity_gap_inf')), F()) for r in base_rows]
        base_budgets = dict(inf=max(base_proxy), L1=sum((ROWS*x for x in base_proxy), F()))
        summaries = {}
        for norm in ('inf', 'L1'):
            a = base_norms[norm]; b = norms['original_v1_residual'][norm]
            c = norms['control_residual'][norm]; d = norms['feed_bias'][norm]
            h = budgets['identity'][norm]
            # Triangle inequality for exact norms of already computed rows.
            envelope = (max(F(), d[0]-c[1]-h), d[1]+c[1]+h)
            summaries[norm] = dict(baseline=packed_interval(a), original=packed_interval(b),
                control=packed_interval(c), feed_bias=packed_interval(d),
                algebraic_original_envelope=packed_interval(envelope),
                original_interval_inside_algebraic_envelope=(envelope[0] <= b[0] and b[1] <= envelope[1]),
                computed_row_identity_bound=outward(h, 1),
                engineering_proxy=outward(budgets['proxy'][norm], 1),
                baseline_engineering_proxy=outward(base_budgets[norm], 1),
                proxy_over_control_upper=ratio_upper(budgets['proxy'][norm], c),
                proxy_over_original_upper=ratio_upper(budgets['proxy'][norm], b),
                norm_reduction_interval_comparison=separated(a, b),
                diagnostic_proxy_sensitivity_comparison=separated(
                    inflate(a, base_budgets[norm]), inflate(b, budgets['proxy'][norm])),
                sensitivity_scope='proxy inflation only; not a certified physical residual interval')
        cases.append(dict(jt=jt, groups=92, rows=92*ROWS, norms=summaries))
    failed = [witness_review(controls[int(jt), r['group']])
        for jt, rows in decision['group_screens'].items() for r in rows if not r['qualified']]
    return dict(schema='SPOT_PREFIX_OFFLINE_ROUNDOFF_REVIEW_V1',
        status='OFFLINE_OBSERVATIONS_NOT_NEW_ACCEPTANCE', frozen_decision=decision,
        witnesses=failed, blocks=cases,
        inference=dict(frozen_qualification_overridden=False, denominator_floor_added=False,
            groups_dropped=False, source_formation_certified=False,
            full_row_exact_replay=False, physical_residual_intervals_certified=False,
            transport_started=False, scientific_acceptance='INDETERMINATE'),
        method=dict(proxy='same five frozen terms; block infinity=max E_g; L1=sum 1536*E_g',
            identity='gamma2*(ro_inf+rc_inf+dp_inf)+2eta+max_abs_gap; plus (formation_inf+u*(ro_inf+v1_inf)+3eta)/(1-u)',
            reduction='invert nonnegative serial-sum gamma1536 inequality per group; sum exact rational endpoints',
            conditional_assumptions='recorded producer maxima cover all1536 rows, nearest binary64 with gradual underflow, unchanged producer source/runtime; arithmetic enclosures concern computed rows only',
            selection='producer selects maximum absolute gap across1536 rows; it is not maximum bound or relative error',
            proposal_status='post-run exploratory review; cannot replace frozen acceptance for this run'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, help='new flat output filename, .json.gz')
    args = parser.parse_args()
    # Reuse the established single-process owner, resource scan and identities;
    # never invoke execution check/run, native binaries, or process probes.
    import a1b2a3_prefix_execution as host
    sys.addaudithook(host.ban_process)
    check = host.Budget(started=STARTED)
    check()
    need(Path(args.report).name == args.report and args.report.endswith('.json.gz'), 'flat report filename')
    target = host.OUT / args.report
    need(not os.path.lexists(target), 'exclusive new review report')
    host.recheck_formal(check)
    sources = {str(p): host.pin(p, check) for p in SOURCES}
    resource_before = host.accounting.collect_evidence(check, owner_started=STARTED,
        extra_sources=SOURCES, phase='output-present')
    need(all(resource_before['gates'].values()), 'complete offline resource gate')
    check.resource_report = resource_before
    tests = unittest.defaultTestLoader.loadTestsFromNames((*host.TEST_MODULES,
        'test_a1b2a3_prefix_roundoff_review'))
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(tests)
    need(result.wasSuccessful() and not result.skipped, 'complete regression must pass without skips')
    pins = {key: host.pin(path, check) for key, path in dict(
        candidate=host.OUT/'axial.log', baseline=host.ROOT/'validation/artifacts/a1b2a3-equation-test-20261027/axial.log',
        frozen_analysis=host.OUT/'ANALYSIS.json.gz', previous_review=host.OUT/'NUMERICAL_QUALIFICATION_REVIEW.json.gz',
        execution=host.C/'EXECUTION_RESULT.json.gz', plan=host.C/'EXECUTION_PLAN.json.gz').items()}
    need(pins['candidate']['sha256']=='f7a9a5f31d4d8faffec31a2c9b5677b8e5a142bd073cbc72a3cb87cba9436ff7' and
         pins['baseline']['sha256']=='4c8ce6f0b3745b9fd8a3d6e7216f81da69186ee3bf2d21323e1a2c5b4b0fe014' and
         pins['frozen_analysis']['sha256']=='90d4560a85dac25b49bd01f0926531055cc6c9e5194a3087eda2ed84ea25ed35' and
         pins['execution']['sha256']=='453b6c90445946267d1a9b8dcad0f096a8d6f46f8389b5b23650e08198582f23' and
         pins['plan']['sha256']=='150968433e2fa98284bf03c865177ca4db5cf6c66f9007deaf7a7ee0f5984101',
         'exact saved diagnostic inputs required')
    with open(pins['candidate']['path'], 'rb') as stream:
        candidate = frozen.read_stream(stream, check=check.host_only)
    with open(pins['baseline']['path'], 'rb') as stream:
        baseline = frozen.original.read_stream(stream)
    review = analyze(candidate, baseline, check.host_only)
    archived = host.load(pins['frozen_analysis'], check, cap=32*2**20)
    need(host.exact(review['frozen_decision'], archived['comparison']), 'frozen decision changed')
    for pin in (*pins.values(), *sources.values()):
        host.verify(pin, check)
    check.resource_report = None
    resources = host.accounting.collect_evidence(check, owner_started=STARTED,
        extra_sources=SOURCES, phase='output-present')
    need(all(resources['gates'].values()), 'final complete resource gate')
    check.resource_report = resources
    review.update(input_pins=pins, source_pins=sources, resources=resources,
        tests=dict(count=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                   skipped=len(result.skipped), original_modules=list(host.TEST_MODULES)),
        owner=check.facts())
    raw=(json.dumps(review, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    data=gzip.compress(raw, mtime=0)
    need(len(raw)<16*2**20 and host.tree_bytes(host.OUT)+len(data)<host.LIMITS['output_bytes'], 'bounded review output')
    with os.fdopen(os.open(target, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600), 'wb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    check()
    print(json.dumps(dict(status='PASS_OFFLINE_REVIEW', report_pin=host.pin(target, check),
        tests=result.testsRun, frozen_response=review['frozen_decision']['conditional_response'],
        owner=check.facts(), transport_started=False), sort_keys=True))


if __name__ == '__main__':
    main()
