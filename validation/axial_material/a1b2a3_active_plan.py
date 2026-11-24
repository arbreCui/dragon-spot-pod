"""Read-only active-loop PLAN; resource approval never authorizes transport.

The independently checked active build, saved initialization and unchanged
scientific contract supply this new scope. No compiler, process probe,
initialization or transport can run through this entry.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import json
import os
from pathlib import Path
import signal
import sys

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT/'validation/axial_material'
sys.path[:0] = [str(FOLDER), str(ROOT/'runtime/a1b2a3')]
import a1b2a3_prefix_plan as legacy
import a1b2a3_active_build_binding as frozen
import a1b2a3_active_plan_resources as resources
import a1b2a3_active_plan_checks as checks
import a1b2a3_prefix_forward_criteria as science

C, OUT = resources.C, resources.OUT
CAPS, LIMITS = dict(resources.CAPS), dict(resources.LIMITS)
BINDING = ROOT/'validation/artifacts/a1b2a3-active-build-20261031-01/READONLY_BINDING.json.gz'
BINDING_SHA = '557cac0724df1680fd4a35948b721bbb9136458258b4dd115d213edb3ecd637e'
CRITERIA_SHA = '4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
MODE = 'first-forward-prefix-active-loop'
SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_READONLY_PLAN_V1'
AUTH_SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_PLAN_RESOURCE_AUTHORIZATION_V1'
QUALIFICATION = dict(transport_started=False, transport_authorized=False,
    initialization_started=False, compiler_started=False, execution_admitted=False,
    execution_claim_created=False, new_attempts_authorized=0, execution_entry_ready=False,
    scientific_acceptance='INDETERMINATE', original_baseline_exit_code=None,
    original_baseline_exit_code_known=False, original_baseline_failure_preserved=True,
    consumed_hold_prefix_trial_preserved=True, consumed_forward_trial_preserved=True,
    loop_freeze_failure_preserved=True)
need, exact, Registry = frozen.need, frozen.exact, frozen.Registry
Budget, ban_process, terminal = legacy.Budget, legacy.ban_process, legacy.terminal


def absent_output():
    frozen.old.persistent_path(str(OUT))
    need(not os.path.lexists(OUT), 'new output must remain absent until separate execution admission')


def control_file(name):
    need(type(name) is str and Path(name).name == name and
         name.endswith(('.json', '.json.gz')), 'flat explicit control JSON filename required')
    return C/name


def control_bytes():
    frozen.old.persistent_path(str(C))
    if not os.path.lexists(C): return 0
    need(C.is_dir(), 'control directory required')
    total = 0
    for path in C.iterdir():
        need(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
             'flat ordinary single-link control files required')
        total += path.stat().st_size
    return total


def publish(name, value, check):
    target = control_file(name)
    data = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    if target.suffix == '.gz': data = gzip.compress(data, mtime=0)
    need(control_bytes()+len(data) < LIMITS['control_bytes']-128*1024,
         'complete control envelope with 128KiB closing reserve required')
    resources.draft_pool_check(len(data), check)
    check(); C.mkdir(exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(target, flags, 0o600), 'wb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
    check()
    need(control_bytes() < LIMITS['control_bytes']-128*1024, 'published control envelope exceeded')
    resources.draft_pool_check(0, check)
    return Registry(check).add(target)


def collect(check, tests_report, tests_terminal):
    absent_output()
    evidence = checks.collect_evidence(check, tests_report, tests_terminal)
    need(evidence['binding_pin']['path'] == str(BINDING) and
         evidence['binding_pin']['sha256'] == BINDING_SHA, 'exact successful active build binding required')
    need(science.contract_sha256() == CRITERIA_SHA and
         evidence['criteria_sha256'] == CRITERIA_SHA and
         exact(evidence['criteria'], science.contract()), 'unchanged scientific criteria required')
    absent_output()
    return evidence


def authorization(check):
    auth, pin = Registry(check).doc(C/'RESOURCE_AUTHORIZATION.json.gz')
    need(set(auth) == {'schema', 'scope', 'approved_caps', 'unchanged_limits',
                       'user_statement', 'transport_authorized'} and
         auth['schema'] == AUTH_SCHEMA and auth['scope'] == str(C) and
         exact(auth['approved_caps'], CAPS) and exact(auth['unchanged_limits'], LIMITS) and
         auth['transport_authorized'] is False and type(auth['user_statement']) is str and
         bool(auth['user_statement'].strip()),
         'new exact PLAN resource authorization required; build authorization is not transferable')
    return pin


def intervention():
    return dict(mode=MODE, outer_iteration=1, first_inner_iteration=1,
        source_groups=[1, 278], recipient_groups=[279, 370],
        prefix_solve_order='ascending updated physical donors',
        loop_first_rhs='complete original old field',
        later_rhs='original Jacobi source assembly on the current active range',
        active_window=dict(outer=1, first_inner=1, last_inner=30),
        first_sweep_groups=370, later_sweep_groups='371-active_from',
        active_from_min=1, active_from_max=279,
        loop_groups_per_completed_sweep=92, complete_window_loop_group_solves=2760,
        entry_cap='validate incoming range, then cap IGDEB at 279 before BEGIN and old-field snapshots',
        loop_npsys_assert='NPSYS(g)==g for every g in 279:370 immediately before original dispatch',
        freezing='original sequential freeze below 279 remains possible; loop freeze forbidden within window',
        outside_window='new guards inert; original scheduling remains',
        additional_prefix_source_assemblies=278, prefix_feed_anchor_control='disabled',
        cold_scales='original pre-intervention initial field', checkpoints=[1, 10, 20, 30],
        stop_at='complete JT30 window, IT1 natural end, or first resource limit',
        natural_early_end='incomplete window; never a forced scientific pass',
        actual_mixed_rhs_and_synchronous_original_equation_required=True,
        baseline_reused_no_repeat=True, initialization_reused_no_repeat=True,
        scalar_solver_tolerance_unchanged=5e-8)


def requirements():
    return ['separate explicit one-shot short-transport authorization and a new execution PLAN',
        'new executor bound to this active candidate, unchanged criteria, saved initialization and full resource ledger',
        'fresh actual permission, process-tree RSS, FD and resource admission under one 300s Host clock',
        'independent process reaping and raw exit evidence including cleanup failures',
        'all 92 loop groups active in each completed sweep; 2760 loop group solves only for a complete 30-sweep window',
        'authenticated diagnostic streams before interpretation; preserved historical failures and unknown baseline exit remain unchanged']


def validate_shape(plan):
    need(type(plan) is dict and set(plan) == {'schema', 'kind', 'qualification', 'limits',
        'proposed_caps', 'authorization_pin', 'evidence', 'future_output', 'intervention',
        'next_execution_requirements'}, 'exact active PLAN shape required')
    need(plan['schema'] == SCHEMA and plan['kind'] in ('DRAFT', 'READONLY_HOST') and
         exact(plan['qualification'], QUALIFICATION) and exact(plan['limits'], LIMITS) and
         exact(plan['proposed_caps'], CAPS) and plan['future_output'] == str(OUT), 'PLAN scope/limits differ')
    need((plan['authorization_pin'] is None) == (plan['kind'] == 'DRAFT'), 'PLAN authority differs')
    evidence = plan['evidence']
    need(evidence['binding_pin']['path'] == str(BINDING) and
         evidence['binding_pin']['sha256'] == BINDING_SHA, 'active binding identity differs')
    need(science.contract_sha256() == CRITERIA_SHA == evidence['criteria_sha256'] and
         exact(evidence['criteria'], science.contract()), 'fixed scientific criteria differ')
    need(exact(plan['intervention'], intervention()) and
         plan['next_execution_requirements'] == requirements(), 'intervention or execution boundary differs')


def consistent_resources(evidence, report):
    resources.validate_report(report, source_pins=evidence['source_pins'])
    need(exact(resources.CAPS, CAPS) and exact(resources.LIMITS, LIMITS), 'PLAN/resource caps or limits differ')


def prepare(budget, tests_report, tests_terminal, *, formal=False):
    need(type(formal) is bool, 'explicit draft/formal role required')
    evidence = collect(budget.check, tests_report, tests_terminal)
    auth = authorization(budget.check) if formal else None
    report = resources.collect(budget.check, owner_started=budget.started)
    consistent_resources(evidence, report)
    need(not formal or all(report['execution_forecast']['gates'].values()), 'complete proposed resource gates refused')
    plan = dict(schema=SCHEMA, kind='READONLY_HOST' if formal else 'DRAFT',
        qualification=QUALIFICATION, limits=LIMITS, proposed_caps=CAPS,
        authorization_pin=auth, evidence=evidence, future_output=str(OUT),
        intervention=intervention(), next_execution_requirements=requirements())
    validate_shape(plan)
    need(exact(evidence, collect(budget.check, tests_report, tests_terminal)), 'evidence changed during accounting')
    if formal: need(exact(auth, authorization(budget.check)), 'new scope authorization changed')
    absent_output()
    pin = publish('PLAN.json.gz' if formal else 'DRAFT_PLAN.json.gz', plan, budget.check)
    return result(plan, pin, report, budget)


def result(plan, pin, report, budget):
    formal = plan['kind'] == 'READONLY_HOST'
    return dict(status='PASS_READONLY_HOST_ADMISSION' if formal else
        ('PASS_DRAFT_AUTHORIZATION_REQUIRED' if all(report['execution_forecast']['gates'].values())
         else 'DRAFT_WITH_RESOURCE_BLOCKS'), plan_pin=pin, resource_report=report,
        read_only_host_admitted=formal, authorization_checked=formal,
        **QUALIFICATION, budget=budget.facts())


def check_plan(budget, *, formal=False):
    need(type(formal) is bool, 'explicit draft/formal role required')
    plan, pin = Registry(budget.check).doc(C/('PLAN.json.gz' if formal else 'DRAFT_PLAN.json.gz'))
    validate_shape(plan); need((plan['kind'] == 'READONLY_HOST') == formal, 'PLAN filename role differs')
    tests = plan['evidence']['tests']
    rp, tp = (Path(tests[key]['path']).name for key in ('report_pin', 'tool_pin'))
    need(exact(plan['evidence'], collect(budget.check, rp, tp)), 'current evidence differs from PLAN')
    if formal: need(exact(plan['authorization_pin'], authorization(budget.check)), 'authorization changed')
    report = resources.collect(budget.check, owner_started=budget.started)
    consistent_resources(plan['evidence'], report)
    need(not formal or all(report['execution_forecast']['gates'].values()), 'complete current resource gates refused')
    Registry(budget.check).add(pin['path'], expected=pin); absent_output()
    return result(plan, pin, report, budget)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('command', choices=('test', 'draft', 'prepare', 'check-draft', 'check'))
    parser.add_argument('--report', required=True)
    parser.add_argument('--tests-report', default='TESTS_01.json.gz')
    parser.add_argument('--tests-terminal', default='TESTS_01_TOOL_RETURN.json')
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'canonical Python -B -s -S required')
    sys.addaudithook(ban_process); budget = Budget(STARTED); budget.check()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('290s active PLAN work limit')))
    signal.setitimer(signal.ITIMER_REAL, max(.001, budget.started+290-time.monotonic()))
    if args.command == 'test': return checks.run_tests(budget, args.report)
    value = (prepare(budget, args.tests_report, args.tests_terminal, formal=args.command == 'prepare')
             if args.command in ('draft', 'prepare') else check_plan(budget, formal=args.command == 'check'))
    rp = publish(args.report, value, budget.check)
    print(json.dumps(dict(status=value['status'], plan_pin=value['plan_pin'], report_pin=rp,
        prepared_forecast=value['resource_report']['prepared_forecast'],
        execution_forecast=value['resource_report']['execution_forecast'],
        execution_gates=value['resource_report']['execution_forecast']['gates'],
        budget=budget.facts(), transport_started=False, execution_admitted=False)))
    return 0


if __name__ == '__main__':
    try: raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status='REFUSED_ACTIVE_PLAN', error=type(error).__name__,
                              detail=str(error), **QUALIFICATION)))
        raise SystemExit(1)
