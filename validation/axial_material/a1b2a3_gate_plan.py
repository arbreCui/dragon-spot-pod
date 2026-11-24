"""Gate60 formal PLAN and read-only Host admission; no native operation.

Resource authorization applies only to this new PLAN scope. A future executor,
actual permission admission and explicit one-shot transport authorization are
still required. The original 247 sources and consumed trials remain frozen.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import json
from pathlib import Path
import signal
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_prefix_plan as legacy
import a1b2a3_gate_plan_resources as resources
import a1b2a3_gate_plan_checks as checks
import a1b2a3_prefix_forward_criteria as science

C,OUT,BACKUP = resources.C,resources.OUT,resources.BACKUP
CAPS,LIMITS = dict(resources.CAPS),dict(resources.LIMITS)
BINDING,BINDING_SHA,CRITERIA_SHA = checks.BINDING,checks.BINDING_SHA,checks.CRITERIA_SHA
MODE = 'first-forward-prefix-active-gate60'
SCHEMA = 'SPOT_GATE_READONLY_PLAN_V1'
AUTH_SCHEMA = 'SPOT_GATE_PLAN_RESOURCE_AUTHORIZATION_V1'
QUALIFICATION = dict(transport_started=False,transport_authorized=False,
    initialization_started=False,compiler_started=False,native_probe_started=False,
    execution_admitted=False,execution_claim_created=False,new_attempts_authorized=0,
    execution_entry_ready=False,scientific_acceptance='INDETERMINATE',
    original_baseline_exit_code=None,original_baseline_exit_code_known=False,
    original_baseline_failure_preserved=True,consumed_active_trial_preserved=True,
    original_problem_convergence_claimed=False,full_runtime_equivalence_claimed=False)
need,exact,Registry,Refusal = checks.need,checks.exact,checks.Registry,checks.Refusal
Budget,ban_process = legacy.Budget,legacy.ban_process
absent_output,control_file = checks.absent_output,checks.control_file


def publish(name,value,check):
    return resources.publish(control_file(name),value,check)


def validate_authorization(value):
    need(type(value) is dict and set(value) == {'schema','scope','approved_caps','unchanged_limits',
        'user_statement','transport_authorized'}, 'exact new PLAN authorization fields')
    need(value['schema'] == AUTH_SCHEMA and value['scope'] == str(C)
        and exact(value['approved_caps'],CAPS) and exact(value['unchanged_limits'],LIMITS)
        and value['transport_authorized'] is False and type(value['user_statement']) is str
        and bool(value['user_statement'].strip()), 'exact PLAN-only resource authority')
    return value


def authorization(check):
    value,pin = Registry(check).doc(C/'RESOURCE_AUTHORIZATION.json.gz')
    validate_authorization(value)
    return pin


def intervention():
    return dict(mode=MODE,outer_iteration=1,first_inner_iteration=1,last_inner_iteration=60,
        source_groups=[1,278],recipient_groups=[279,370],
        prefix_solve_order='ascending updated physical donors',
        loop_first_rhs='complete original old field',
        later_rhs='original Jacobi source assembly on the current active range',
        first_sweep_groups=370,later_sweep_groups='371-active_from',
        active_from_min=1,active_from_max=279,loop_groups_per_completed_sweep=92,
        complete60_loop_group_solves=5520,first30_loop_group_solves=2760,
        loop_npsys_assert='NPSYS(g)==g for all g in 279:370 before original dispatch throughout JT1:60',
        freezing='original prefix freezing below279 retained; no loop freeze in JT1:60',
        original_checkpoints=[1,10,20,30],original_streams_end_at=30,
        gate_scalar_records_each_completed_sweep=True,
        post30_full_group_residuals_available=False,
        post30_original_diagnostic_state_and_calculation_retained=True,
        original_jt30_stop_removed=True,natural_branch_suppressed=False,
        stop_at='first natural inner pass, after actual JT60 gate, or first resource limit',
        second_outer_iteration_forbidden=True,original_maxinr=740,
        epsilon_actual=checks.gate.REQUESTED_EPS,
        parent_comparison='exact observed original V1 ordered records and float64 bits; natural<30 compares only the observed common prefix',
        active_parent_role='comparability baseline only',
        original_equation_role='unchanged four-checkpoint residual-criteria baseline',
        initialization_reused_no_repeat=True,baseline_reused_no_repeat=True,
        any_resource_limit_precedes_observation_target=True)


def requirements():
    return ['new execution preparation bound to this exact gate60 PLAN, runtime, criteria and original initialization',
        'separate explicit authorization for one short transport attempt; no historical claim or attempt is reusable',
        'same-Host permissions, process-tree RSS, FD, output and full resource admission under one 300s owner clock',
        'independent process reaping, raw exit, actual terminal and retained cleanup failures',
        '20s transport, 512MiB full-tree RSS, one thread, one attempt and no retry or extension',
        'strict three-stream authentication; old JT30 WINDOW_END never substitutes for final gate STOP',
        'compare original records to the frozen active parent before any inner-pass interpretation',
        'evaluate original 1:278 and 279:370 equation criteria only with all four original checkpoints',
        'an authenticated finite inner pass remains separate from final eigenvalue or physical convergence']


def validate_shape(plan):
    need(type(plan) is dict and set(plan) == {'schema','kind','qualification','limits','proposed_caps',
        'authorization_pin','evidence','future_output','intervention','next_execution_requirements'}, 'exact gate PLAN fields')
    need(plan['schema'] == SCHEMA and plan['kind'] in ('DRAFT','READONLY_HOST')
        and exact(plan['qualification'],QUALIFICATION) and exact(plan['limits'],LIMITS)
        and exact(plan['proposed_caps'],CAPS) and plan['future_output'] == str(OUT), 'gate PLAN role, rights or caps')
    need((plan['authorization_pin'] is None) == (plan['kind'] == 'DRAFT'), 'explicit new PLAN authority role')
    if plan['authorization_pin'] is not None:
        checks.binding.base.check_pin_shape(plan['authorization_pin'])
        need(plan['authorization_pin']['path'] == str(C/'RESOURCE_AUTHORIZATION.json.gz'), 'same-scope PLAN authorization')
    evidence = plan['evidence']
    need(type(evidence) is dict and evidence['binding_pin']['path'] == str(BINDING)
        and evidence['binding_pin']['sha256'] == BINDING_SHA, 'exact gate Host identity')
    need(science.contract_sha256() == evidence['criteria_sha256'] == CRITERIA_SHA
        and exact(evidence['criteria'],science.contract())
        and evidence['gate_criteria_sha256'] == checks.contract_sha256()
        and exact(evidence['gate_criteria'],checks.gate_contract()), 'fixed original and new gate criteria')
    need(exact(plan['intervention'],intervention())
        and plan['next_execution_requirements'] == requirements(), 'gate intervention or execution boundary drift')


def collect(check,tests_report,tests_terminal):
    absent_output()
    evidence = checks.collect_evidence(check,tests_report,tests_terminal)
    need(evidence['binding_pin']['sha256'] == BINDING_SHA and len(evidence['source_pins']) == 253,
         'exact new binding and implementation closure')
    absent_output(); return evidence


def consistent_resources(evidence,report):
    resources.validate_report(report,source_pins=evidence['source_pins'])
    need(exact(resources.CAPS,CAPS) and exact(resources.LIMITS,LIMITS), 'PLAN/resource contract differs')


def result(plan,pin,report,budget):
    formal = plan['kind'] == 'READONLY_HOST'
    return dict(status='PASS_READONLY_HOST_ADMISSION' if formal else
        ('PASS_DRAFT_AUTHORIZATION_REQUIRED' if all(report['execution_forecast']['gates'].values()) else 'DRAFT_WITH_RESOURCE_BLOCKS'),
        plan_pin=pin,resource_report=report,read_only_host_admitted=formal,
        authorization_checked=formal,**QUALIFICATION,budget=budget.facts())


def prepare(budget,tests_report,tests_terminal,*,formal=False):
    need(type(formal) is bool, 'explicit draft/formal role')
    evidence = collect(budget.check,tests_report,tests_terminal)
    auth = authorization(budget.check) if formal else None
    report = resources.collect(budget.check,owner_started=budget.started)
    consistent_resources(evidence,report)
    need(not formal or all(report['execution_forecast']['gates'].values()), 'complete formal resource gates refused')
    plan = dict(schema=SCHEMA,kind='READONLY_HOST' if formal else 'DRAFT',qualification=QUALIFICATION,
        limits=LIMITS,proposed_caps=CAPS,authorization_pin=auth,evidence=evidence,future_output=str(OUT),
        intervention=intervention(),next_execution_requirements=requirements())
    validate_shape(plan)
    need(exact(evidence,collect(budget.check,tests_report,tests_terminal)), 'evidence drift during resource accounting')
    if formal: need(exact(auth,authorization(budget.check)), 'resource authorization drift')
    absent_output(); pin = publish('PLAN.json.gz' if formal else 'DRAFT_PLAN.json.gz',plan,budget.check)
    return result(plan,pin,report,budget)


def check_plan(budget,*,formal=False):
    need(type(formal) is bool, 'explicit draft/formal check')
    plan,pin = Registry(budget.check).doc(C/('PLAN.json.gz' if formal else 'DRAFT_PLAN.json.gz'))
    validate_shape(plan); need((plan['kind'] == 'READONLY_HOST') == formal, 'PLAN filename role')
    tests = plan['evidence']['tests']
    names = [Path(tests[k]['path']).name for k in ('report_pin','tool_pin')]
    need(exact(plan['evidence'],collect(budget.check,*names)), 'current evidence differs from PLAN')
    if formal: need(exact(plan['authorization_pin'],authorization(budget.check)), 'current PLAN authorization differs')
    report = resources.collect(budget.check,owner_started=budget.started)
    consistent_resources(plan['evidence'],report)
    need(not formal or all(report['execution_forecast']['gates'].values()), 'current complete resource gates refused')
    Registry(budget.check).add(pin['path'],expected=pin); absent_output()
    return result(plan,pin,report,budget)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('command',choices=('test','draft','prepare','check-draft','check'))
    parser.add_argument('--report',required=True)
    parser.add_argument('--tests-report',default='TESTS_01.json.gz')
    parser.add_argument('--tests-terminal',default='TESTS_01_TOOL_RETURN.json')
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'Python -B -s -S required')
    sys.addaudithook(ban_process); budget = Budget(STARTED); budget.check()
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('290s gate PLAN work limit')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+290-time.monotonic()))
    if args.command == 'test':
        status = checks.run_tests(budget,args.report)
        budget.check(); signal.setitimer(signal.ITIMER_REAL,0); return status
    value = (prepare(budget,args.tests_report,args.tests_terminal,formal=args.command == 'prepare')
        if args.command in ('draft','prepare') else check_plan(budget,formal=args.command == 'check'))
    rp = publish(args.report,value,budget.check)
    print(json.dumps(dict(status=value['status'],plan_pin=value['plan_pin'],report_pin=rp,
        execution_forecast=value['resource_report']['execution_forecast'],budget=budget.facts(),
        transport_started=False,execution_admitted=False,new_attempts_authorized=0)),flush=True)
    budget.check(); signal.setitimer(signal.ITIMER_REAL,0); return 0


if __name__ == '__main__':
    try: raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status='REFUSED_GATE_PLAN',error=type(error).__name__,detail=str(error),**QUALIFICATION)),flush=True)
        raise SystemExit(1)
