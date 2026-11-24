"""Non-executable prefix first-sweep design from saved evidence and exact toys.

No native solver, preparation PLAN or execution admission is offered here.
The first sweep changes only prefix donor freshness; subsequent sweeps retain
the original Jacobi equations. Saved native observations are not fabricated.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import argparse
from collections import Counter
from fractions import Fraction
import gzip
import json
import os
from pathlib import Path
import sys
import unittest

import a1b2a3_prefix_mechanism as mechanism
import a1b2a3_prefix_roundoff_review as roundoff
import a1b2a3_prefix_forward_model as model

HERE=Path(__file__).resolve().parent
SOURCES=(*roundoff.SOURCES, *(HERE/name for name in (
    'a1b2a3_prefix_forward_model.py', 'test_a1b2a3_prefix_forward_model.py',
    'a1b2a3_prefix_forward_design.py')))
PREVIOUS=mechanism.ROOT/'validation/artifacts/a1b2a3-equation-admission-20261028/prefix-mechanism-20261029/REVIEW.json.gz'


def offline_environment(expected, actual):
    """A changed hostname is recorded for analysis, never accepted for launch."""
    keys={'python_executable','python_version','uid','euid','uname','threads'}
    mechanism.need(type(expected) is dict and type(actual) is dict and
        set(expected)==set(actual)==keys,'explicit complete offline environment view')
    for value in (expected,actual):
        mechanism.need(all(type(value[k]) is str and value[k].strip()
            for k in ('python_executable','python_version')) and
            Path(value['python_executable']).is_absolute(),'explicit absolute Python identity')
        mechanism.need(all(type(value[k]) is int and value[k]>=0 for k in ('uid','euid')),
            'explicit integer owner identity')
        mechanism.need(type(value['uname']) is list and len(value['uname'])==5 and
            all(type(x) is str and x for x in value['uname']),'five explicit uname fields')
        thread_keys={'OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'}
        mechanism.need(type(value['threads']) is dict and set(value['threads'])==thread_keys and
            all(v=='1' for v in value['threads'].values()),'five numerical thread limits')
    mechanism.need(all(expected[k]==actual[k] for k in keys-{'uname'}),
        'offline Python, owner or threading identity differs')
    differences=[i for i,(a,b) in enumerate(zip(expected['uname'],actual['uname'])) if a!=b]
    mechanism.need(differences in ([],[1]),'offline kernel/architecture identity differs')
    return dict(expected=expected,actual=actual,changed_uname_indices=differences,
        same_frozen_host=not differences,scope='offline saved-data analysis only',
        execution_admitted=False,execution_host_rebind_required=bool(differences),
        current_execution_host_binding_verified=False,
        historical_host_receipt_unchanged=True,original_strict_host_check_unchanged=True)


def offline_binding(host,check):
    """Verify the original files without misreporting a same-Host admission."""
    import a1b2a3_prefix_plan as formal
    basis=host.accounting.frozen_basis(check)
    formal.validate_shape(basis['plan'])
    registry=formal.frozen.Registry(check)
    binding,pin=registry.doc(formal.BINDING)
    host.need(pin['sha256']==formal.BINDING_SHA and
        host.exact(pin,basis['plan']['evidence']['binding_pin']),'exact original binding')
    tool,_=registry.doc(host.C/'BINDING_CHECK_TOOL_RETURN.json')
    formal.validate_binding_terminal(formal.terminal(tool),pin)
    for path,p in binding['live_dependency_pins'].items():
        host.need(path==p['path'],'dependency path identity')
        registry.add(path,expected=p,tool=not Path(path).is_relative_to(host.ROOT))
    for row in binding['complete_build_toolchain']['alias_resolutions']:
        host.need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'],
            'original toolchain alias differs')
    env=binding['environment']
    expected={k:env[k] for k in ('python_executable','python_version','uid','euid','uname','threads')}
    actual=dict(python_executable=str(Path(sys.executable).resolve()),python_version=sys.version,
        uid=os.getuid(),euid=os.geteuid(),uname=list(os.uname()),
        threads={k:os.environ.get(k) for k in env['threads']})
    result=offline_environment(expected,actual)
    formal.inventory_check(binding,check)
    registry.recheck()
    result.update(binding_pin=pin,original_dependencies_verified=len(binding['live_dependency_pins']),
        old_runtime_and_input_inventory_verified=True)
    return result


def contract():
    return dict(schema='SPOT_PREFIX_FIRST_FORWARD_DESIGN_V1',
        status='DESIGN_ONLY_NOT_EXECUTABLE',
        candidate='IT1/JT1 prefix-forward; loop-Jacobi with the complete original old field; JT2 onward original algorithm',
        fixed_equation='D_g x_g = q_g + sum(j!=g) C_gj x_j',
        prefix_update='x_g_new = inverse(D_g)*(q_g + sum(j<g) C_gj*x_j_new), g=1..278',
        loop_first_update='x_g_new = inverse(D_g)*(q_g + sum(j!=g) C_gj*x_j_old), g=279..370',
        proof_scope='fixed q and D, invertible each group D, exact arithmetic, complete lower-triangular prefix; manufactured systems only',
        preserved=['original source and operator equation', 'all scattering moments and physical reconstruction',
            'within-group self-scattering in D', 'original boundary conditions and radial operator',
            'q formed once before first JT from unchanged external flux',
            'original cold fixed diagnostic scales captured before the changed update',
            'original P0 error comparison old field vs completed new field',
            'original convergence thresholds, output normalization and subsequent Jacobi schedule'],
        forbidden_shortcuts=['do not set LSCAL globally', 'do not hold the prefix feed at an old anchor',
            'do not substitute least-squares modal cold flux for the actual physical initial field',
            'do not add diagonal scattering to the RHS again', 'do not infer an actual speedup from path depth',
            'do not reuse the consumed fixed-feed execution PLAN or its compatibility criteria',
            'do not freeze the prefix permanently across new outer q'],
        implementation_outline=[
            'Keep the original full old-source assembly first; retain its loop RHS in field8 and the complete old flux in field6.',
            'After JPSYS lookup and before the original batch call, reset each prefix RHS from fixed field4, reassemble offgroup source from reconstructed new lower donors in field7, then dispatch only that group.',
            'Keep raw Legendre moment conventions and the existing volume-weighted source projection/within-group solver/reconstruction.',
            'Dispatch the loop once against its saved old-field RHS; do not consume the new prefix in this first loop sweep.',
            'Perform original all-group error/field-rotation logic once after all groups; return to original scheduling from JT2.'],
        fresh_preconditions=['actual 370-group P0/P1/P2 raw and projected graph has no backward prefix edges',
            'current geometry/rank/moment/track/boundary/operator identities match the audited input',
            'current INSB=1, LSCAL=false, ITPIJ=1, ILEAK=3, B2=0, acceleration and rebalancing inactive',
            'all 278 prefix groups active at entry, fixed q and D during IT1',
            'hold-prefix control disabled; explicit one-shot first-sweep lifecycle'],
        acceptance_before_native=['default-disabled derived source inverse/equivalence checks',
            'manufactured multi-moment source/projection and exact donor freshness tests',
            'actual native group solver and boundary/face state equivalence on bounded manufactured cases',
            'original equation full-row residual with unchanged cold scales; separately check actual RHS against fresh-lower/old-loop mixed donor reference',
            'retain actual-minus-q-minus-S(old) as timing difference, never relabel it as mixed-source assembly error',
            'snapshot/alias, single-group dispatch, all-group snapshot and STOP timing validation',
            'complete build/runtime resource forecast and new identity before any native admission'],
        eventual_window_rules=['future trial limited to IT1, complete JT30 or earlier 20-second bound; no retry',
            'prefix JT1 original residual must be checked, not replaced by update size or toy proof',
            'loop JT1 old RHS and group solve outputs/defects must match the unchanged baseline where saved; full vector equivalence requires separate paired manufactured evidence',
            'loop JT1 synchronous new-field residual and source-change diagnostics may differ because the end-state prefix changed; never require their baseline equality',
            'JT10/20/30 compare original prefix and loop residuals using separately frozen candidate criteria',
            'invalid graph, changed q/operator, missing row diagnostics or resource failure stops without fallback run',
            'IT2 and full coupled convergence require a separate scope; no guarantee from the first-sweep proof'],
        limits=dict(native_seconds=20,host_seconds=300,rss_bytes=512*2**20,threads=1,attempts=1,retries=0),
        native_candidate_implemented=False, production_sources_changed=False,
        cost_note='still 370 group solves at JT1, but 278 extra source assemblies and single-group dispatch overhead; no speed estimate',
        actual_runtime_cost_measured=False, actual_native_equivalence_proven=False,
        full_problem_convergence_proven=False, transport_authorized=False)


def observations(check):
    replay=mechanism.analyze_saved(check)
    with mechanism.LOG.open('rb') as stream:
        evidence=mechanism.criteria.read_stream(stream)
    _,rows=mechanism.qualified_views(evidence)
    cases=[]
    for jt,values in rows.items():
        check()
        views={r['group']:mechanism.criteria._group(r) for r in values}
        _,failed,_=mechanism.failure_sets(values)
        selected=[r for r in values if r['group'] in failed]
        maxima={}
        for field in ('actual_solve_defect_inf','rhs_assembly_gap_inf','identity_gap_inf'):
            valid=[r for r in selected if r['residual_inf']>0 and r['solved_this_sweep']]
            top=max(valid,key=lambda r:Fraction(r[field])/Fraction(r['residual_inf'])) if valid else None
            maxima[field]=None if top is None else dict(group=top['group'],
                ratio=float(Fraction(top[field])/Fraction(top['residual_inf'])))
        needs_review=[dict(group=r['group'],residual_inf=r['residual_inf'],
            source_change_inf=r['source_change_inf'],geometry=views[r['group']]['geometry_screen'])
            for r in values if views[r['group']]['numerical_screen']=='NEEDS_NUMERICAL_REVIEW']
        cases.append(dict(jt=jt,active=sum(r['solved_this_sweep'] for r in values),
            numerical_screens=dict(Counter(v['numerical_screen'] for v in views.values())),
            numerical_review_groups=needs_review,fixed_scale_failure_count=len(failed),
            fixed_scale_failure_intervals=mechanism.intervals(failed),
            threshold_failure_current_numerical_pass_count=sum(views[g]['numerical_screen']==
                'ERROR_SMALL_RELATIVE_TO_OBSERVED_RESIDUAL' for g in failed),
            threshold_failure_error_over_residual_maxima=maxima))
    moving=[]
    for before,after in zip(mechanism.CHECKPOINTS,mechanism.CHECKPOINTS[1:]):
        fields={}
        for field in ('residual_inf','source_change_inf'):
            directions={g:mechanism.criteria._trend([rows[before][g-1][field],rows[after][g-1][field]],1)
                ['pairs'][0]['direction'] for g in range(71,141)}
            fields[field]=dict(counts=dict(Counter(directions.values())),
                increasing_intervals=mechanism.intervals(g for g,d in directions.items() if d=='INCREASE'))
        moving.append(dict(jt_pair=[before,after],first=71,last=140,fields=fields))
    return dict(replayed_whole_prefix=replay,numerical_review=cases,
        concentration_transitions=moving,
        interpretation='moving cold-start transient is consistent with these norm observations; signed causal paths and actual convergence rates remain unmeasured')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',required=True,help='new flat .json.gz file in the existing output envelope')
    args=parser.parse_args()
    import a1b2a3_prefix_execution as host
    sys.addaudithook(host.ban_process)
    check=host.Budget(started=STARTED)
    host.need(Path(args.report).name==args.report and args.report.endswith('.json.gz'),'flat report name')
    path=host.OUT/args.report
    host.need(not os.path.lexists(path),'exclusive new design evidence')
    binding_review=offline_binding(host,check)
    prior_pin=host.pin(host.OUT/'ROUNDOFF_REVIEW_20261030.json.gz',check)
    host.need(prior_pin['sha256']=='cf71147c6f164317bc0f1c230665301958f2a080b0afd97c476e7631f7cc2cee',
        'frozen saved roundoff evidence')
    prior=host.load(prior_pin,check,cap=16*2**20)
    for pin in prior['source_pins'].values():host.verify(pin,check)
    own_sources={str(p):host.pin(p,check) for p in SOURCES}
    resources=host.accounting.collect_evidence(check,owner_started=STARTED,
        extra_sources=SOURCES,phase='output-present')
    host.need(all(resources['gates'].values()),'complete design resource budget')
    modules=(*host.TEST_MODULES,'test_a1b2a3_prefix_roundoff_review',
        'test_a1b2a3_prefix_mechanism','test_a1b2a3_prefix_forward_model')
    suite=unittest.defaultTestLoader.loadTestsFromNames(modules)
    tests=unittest.TextTestRunner(stream=sys.stderr,verbosity=1).run(suite)
    host.need(tests.wasSuccessful() and not tests.skipped,'all regressions without omissions')
    check()
    observation=observations(check.host_only)
    previous_pin=host.pin(PREVIOUS,check)
    host.need(previous_pin['sha256']=='e61dd04243c9caeec8a19264053e1b97d6a5e8b21e1bab1c76da86c72ac96d49',
        'frozen saved prefix evidence')
    previous=host.load(previous_pin,check,cap=16*2**20)
    host.need(host.exact(previous['observation'],observation['replayed_whole_prefix']),
        'original saved whole-prefix analysis differs')
    demonstration=model.manufactured_report()
    code_paths=[host.ROOT/p for p in ('src/FLU2DR64.f','src/SPOF64.f',
        'src/FLUDRV.f','runtime/a1b2a3/overlay/SPOT1P64.f90','runtime/a1b2a3/equation_diagnostic.f90')]
    code_pins={str(p):host.pin(p,check) for p in code_paths}
    refusal_pins={name:host.pin(host.OUT/name,check) for name in (
        'PREFIX_FORWARD_INITIAL_TOOL_RETURN_20261030.json',
        'PREFIX_FORWARD_INITIAL_SOURCES_20261030.json.gz')}
    for pin in (*own_sources.values(),*code_pins.values()):host.verify(pin,check)
    final_resources=host.accounting.collect_evidence(check,owner_started=STARTED,
        extra_sources=SOURCES,phase='output-present')
    host.need(all(final_resources['gates'].values()),'final full design budget')
    check.resource_report=final_resources
    report=dict(schema='SPOT_PREFIX_FORWARD_OFFLINE_DESIGN_REPORT_V1',
        status='PASS_OFFLINE_EVIDENCE_AND_MANUFACTURED_MODEL_ONLY',
        contract=contract(),observations=observation,manufactured=demonstration,
        offline_binding=binding_review,
        preserved_initial_host_refusal=refusal_pins,
        source_pins=own_sources,semantic_code_pins=code_pins,
        prior_pins=dict(whole_prefix=previous_pin,roundoff=prior_pin),
        frozen_fixed_feed_outcome=prior['frozen_decision']['conditional_response'],
        original_whole_prefix_replay_exact=True,resources=final_resources,
        tests=dict(count=tests.testsRun,failures=len(tests.failures),errors=len(tests.errors),skipped=len(tests.skipped),modules=list(modules)),
        owner=check.facts(),transport_started=False,initialization_started=False,build_started=False,
        formal_plan_created=False,scientific_acceptance='INDETERMINATE')
    raw=(json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    data=gzip.compress(raw,mtime=0)
    host.need(len(raw)<16*2**20 and host.tree_bytes(host.OUT)+len(data)<host.LIMITS['output_bytes'],'bounded output')
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    check()
    print(json.dumps(dict(status=report['status'],report_pin=host.pin(path,check),
        tests=tests.testsRun,owner=check.facts(),transport_started=False),sort_keys=True))


if __name__=='__main__':main()
