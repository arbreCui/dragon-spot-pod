"""Read-only PLAN for first-forward-prefix; never invokes a native process.

The frozen build binding is independently recomputed in a clean interpreter.
This entry verifies that actual terminal and every live pin, then adds the
declared new source closure, fixed criteria and complete retained resource bill.
Formal publication requires a new exact resource authorization, never a reused
build authorization. Execution always requires a separate one-shot admission.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT/'validation/axial_material'
sys.path[:0] = [str(FOLDER),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_prefix_plan as legacy
import a1b2a3_prefix_forward_binding_v2 as frozen
import a1b2a3_prefix_forward_plan_resources as resources
import a1b2a3_prefix_forward_criteria as science
import a1b2a3_equation_criteria as original
import a1b2a3_equation_closeout_repair as repair

C = ROOT/'validation/artifacts/a1b2a3-prefix-forward-plan-20261031'
OUT = ROOT/'validation/artifacts/a1b2a3-prefix-forward-test-20261031'
BINDING = frozen.CONTROL/'BINDINGS.json.gz'
BINDING_SHA = 'eef6081eab2ef2be74ff99c53114fd5089de5fc9acb03dea9351ca95f8cafa08'
CAPS = dict(fresh_bytes=6*2**30,source_bytes=248*2**20)
LIMITS = dict(native_seconds=20,host_seconds=300,rss_bytes=512*2**20,threads=1,
              attempts=1,retries=0,output_bytes=128*2**20,log_bytes=32*2**20,
              control_bytes=3*2**20)
SCHEMA = 'SPOT_PREFIX_FORWARD_READONLY_PLAN_V1'
AUTH_SCHEMA = 'SPOT_PREFIX_FORWARD_PLAN_RESOURCE_AUTHORIZATION_V1'
QUALIFICATION = dict(transport_started=False,transport_authorized=False,
    initialization_started=False,compiler_started=False,execution_admitted=False,
    execution_claim_created=False,new_attempts_authorized=0,execution_entry_ready=False,
    scientific_acceptance='INDETERMINATE',original_baseline_exit_code=None,
    original_baseline_exit_code_known=False,original_baseline_failure_preserved=True,
    consumed_hold_prefix_trial_preserved=True)
TEST_MODULES = (*legacy.TEST_MODULES,
    'test_a1b2a3_equation_readback','test_a1b2a3_prefix_roundoff_review',
    'test_a1b2a3_prefix_forward_model','test_a1b2a3_prefix_forward_readback',
    'test_a1b2a3_prefix_forward_criteria','test_a1b2a3_prefix_forward_plan_resources',
    'test_a1b2a3_prefix_forward_plan')
need,exact,Registry = frozen.need,frozen.exact,frozen.Registry
Budget,ban_process,terminal = legacy.Budget,legacy.ban_process,legacy.terminal


def absent_output():
    frozen.old.persistent_path(str(OUT))
    need(not os.path.lexists(OUT),'future output must remain absent in read-only preparation')


def control_file(name):
    need(type(name) is str and Path(name).name==name and name.endswith(('.json','.json.gz')),
         'flat explicit control JSON filename required')
    return C/name


def control_bytes():
    frozen.old.persistent_path(str(C))
    if not os.path.lexists(C): return 0
    need(C.is_dir(),'control directory required')
    total=0
    for path in C.iterdir():
        need(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1,
             'flat unlinked control files required')
        total+=path.stat().st_size
    return total


def publish(name,value,check):
    target=control_file(name)
    data=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if target.suffix=='.gz': data=gzip.compress(data,mtime=0)
    need(control_bytes()+len(data)<LIMITS['control_bytes']-128*1024,
         '3MiB control envelope with 128KiB closing reserve')
    check();C.mkdir(exist_ok=True)
    with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();return Registry(check).add(target)


def current_sources(check):
    sources,_=resources.current_sources(check)
    return sources


def validate_clean_binding(proof,end,binding_pin,report_pin):
    need(proof.get('schema')=='SPOT_PREFIX_FORWARD_PLAN_CLEAN_BINDING_CHECK_V1' and
         proof.get('status')=='PASS_INDEPENDENT_FROZEN_BINDING_RECHECK' and
         proof.get('scope')==str(C) and proof.get('future_output')==str(OUT) and
         proof.get('frozen_source_count')==171 and exact(proof.get('binding_pin'),binding_pin),
         'independent exact frozen binding proof required')
    check=proof.get('check',{})
    need(check.get('status')=='PASS_READONLY_PREFIX_FORWARD_BINDINGS_CHECK','full binding check status')
    for key,value in dict(runtime_files=7,original_inputs=10,staged_inputs=10,
        saved_output_files=14,live_dependency_files=2424,compiler_commands=117,new_attempts_authorized=0).items():
        need(type(check.get(key)) is int and check[key]==value,'complete binding closure: '+key)
    for key in ('readonly_admitted','full_identity_and_sha_checked','complete_request_state_bundle_chain_rechecked',
                'full_resource_audits_rechecked','current_full_host_checked'):
        need(check.get(key) is True,'independent complete binding check: '+key)
    for key in ('transport_authorized','transport_started','execution_admitted'):
        need(check.get(key) is False and proof.get(key) is False,'read-only proof boundary: '+key)
    need(proof.get('new_plan_authorized') is False and proof.get('compiler_started') is False and
         proof.get('initialization_started') is False,'old clean proof grants no new authority')
    need(end.get('status')==proof['status'] and exact(end.get('report_pin'),report_pin) and
         exact(end.get('binding_pin'),binding_pin) and exact(end.get('check'),check) and
         end.get('transport_started') is False and end.get('execution_admitted') is False,
         'actual clean terminal does not cover proof')
    legacy.validate_budget(proof['budget'],legacy=True);legacy.validate_budget(end['budget'],legacy=True)
    legacy.terminal_covers_report(proof['budget'],end['budget'])


def expected_test_ids():
    def leaves(suite):
        for test in suite:
            if isinstance(test,unittest.TestSuite): yield from leaves(test)
            else: yield test.id()
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(n))
                             for n in TEST_MODULES)
    ids=list(leaves(suite));need(len(set(ids))==len(ids),'unique declared test IDs required')
    return suite,ids


def test_evidence(registry,sources,report_name,tool_name):
    report,rp=registry.doc(control_file(report_name));tool,tp=registry.doc(control_file(tool_name))
    end=terminal(tool);_,ids=expected_test_ids()
    need(report.get('status')=='PASS' and exact(report.get('modules'),list(TEST_MODULES)) and
         exact(report.get('declared'),ids) and exact(report.get('executed'),ids) and
         type(report.get('tests')) is int and report['tests']==len(ids) and
         all(type(report.get(k)) is int and report[k]==0 for k in ('errors','failures','skipped')) and
         exact(report.get('source_pins'),sources) and report.get('transport_started') is False,
         'complete current pure regressions with exact sources required')
    need(end.get('status')=='PASS' and end.get('tests')==len(ids) and exact(end.get('report_pin'),rp),
         'actual test terminal differs')
    legacy.validate_budget(report['budget']);legacy.validate_budget(end['budget'])
    legacy.terminal_covers_report(report['budget'],end['budget'])
    return dict(report_pin=rp,tool_pin=tp,tests=len(ids),modules=list(TEST_MODULES))


def inventory_check(value,check):
    candidate=Path(value['candidate']['candidate_manifest_pin']['path']).parent
    need(exact(frozen.old.candidate_entries(candidate,check),value['candidate']['entries']),
         'candidate file inventory changed')
    stage=dict(input_pins=value['original_input_pins'],staged_input_pins=value['staged_input_pins'],
               deck_pin=value['deck_pin'],context_path=str(Path(value['deck_pin']['path']).parent))
    observed=repair.verify_saved_stage(stage,dict(output_pins=value['saved_output_pins']),check)
    historical=value['historical_evidence']['saved_stage']
    need(exact(observed,{key:historical[key] for key in observed}), 'original saved inventory changed')
    registry=Registry(check)
    full=frozen.historical.scientific_saved_closure(registry)
    need(exact(full,historical) and exact(full['deck_pin'],value['deck_pin']),
         'complete saved scientific provenance changed')
    registry.recheck()


def collect(check,tests_report,tests_terminal):
    absent_output();registry=Registry(check);value,bp=registry.doc(BINDING)
    need(bp['sha256']==BINDING_SHA and value.get('status')==frozen.STATUS and
         value.get('mode')=='first-forward-prefix' and value.get('future_plan_or_transport_authorized') is False,
         'exact successful forward V2 binding required')
    proof,pp=registry.doc(C/'BINDING_RECHECK.json.gz')
    tool,tp=registry.doc(C/'BINDING_RECHECK_TOOL_RETURN.json')
    validate_clean_binding(proof,terminal(tool),bp,pp)
    frozen.validate_environment(value['environment'],frozen.environment())
    need(exact(proof['environment'],value['environment']),'proof Host identity changed')
    for path,pin in value['live_dependency_pins'].items():
        need(path==pin['path'],'binding pin map path differs')
        registry.add(path,expected=pin,tool=not Path(path).is_relative_to(ROOT))
    for row in value['complete_build_toolchain']['alias_resolutions']:
        need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'],'tool alias changed')
    inventory_check(value,check)
    sources=current_sources(check)
    for path,pin in sources.items():registry.add(path,expected=pin,source=True)
    tests=test_evidence(registry,sources,tests_report,tests_terminal)
    for name,pin in value['original_input_pins'].items():
        saved=value['staged_input_pins'][name]
        need((saved['sha256'],saved['size_bytes'])==(pin['sha256'],pin['size_bytes']),'saved initialization differs')
    total=sum(p['size_bytes'] for p in value['original_input_pins'].values())+value['deck_pin']['size_bytes']
    need(total<LIMITS['output_bytes']-LIMITS['log_bytes'],'inputs/deck and full log must fit future output')
    log=value['saved_output_pins'][str(ROOT/'validation/artifacts/a1b2a3-equation-test-20261027/axial.log')]
    with open(log['path'],'rb') as stream: baseline=original.read_stream(stream)
    check();need(baseline['log_sha256']==log['sha256'],'saved baseline SHA differs')
    summary=science.baseline_summary(baseline,check=check)
    result=dict(binding_pin=bp,binding_recheck_pin=pp,binding_recheck_terminal_pin=tp,
        original_dependency_files=len(value['live_dependency_pins']),source_pins=sources,tests=tests,
        runtime_pins=value['candidate']['runtime_pins'],original_input_pins=value['original_input_pins'],
        deck_pin=value['deck_pin'],staged_input_bytes=total,baseline_log_pin=log,
        baseline_summary=summary,environment=value['environment'],criteria=science.contract(),
        criteria_sha256=science.contract_sha256())
    registry.recheck();need(exact(sources,current_sources(check)),'new source identity changed')
    inventory_check(value,check);absent_output();return result


def authorization(check):
    auth,pin=Registry(check).doc(C/'RESOURCE_AUTHORIZATION.json.gz')
    need(set(auth)=={'schema','scope','approved_caps','unchanged_limits','user_statement','transport_authorized'} and
         auth['schema']==AUTH_SCHEMA and auth['scope']==str(C) and exact(auth['approved_caps'],CAPS) and
         exact(auth['unchanged_limits'],LIMITS) and auth['transport_authorized'] is False and
         type(auth['user_statement']) is str and bool(auth['user_statement'].strip()),
         'new exact PLAN resource authorization required; build scope is not transferable')
    return pin


def intervention():
    return dict(mode='first-forward-prefix',outer_iteration=1,first_inner_iteration=1,
        source_groups=[1,278],recipient_groups=[279,370],prefix_solve_order='ascending updated physical donors',
        loop_first_rhs='complete original old field',resumes_original_jacobi_at_jt=2,
        group_solves_per_sweep=370,additional_prefix_source_assemblies=278,
        prefix_feed_anchor_control='disabled',cold_scales='original pre-intervention initial field',
        checkpoints=[1,10,20,30],stop_at='complete JT30 window, IT1 natural end, or first resource limit',
        actual_mixed_rhs_and_synchronous_original_equation_required=True,
        baseline_reused_no_repeat=True,initialization_reused_no_repeat=True,
        scalar_solver_tolerance_unchanged=5e-8)


def requirements():
    return ['separate explicit one-shot short-transport authorization and new execution PLAN',
        'new executor bound to this candidate, criteria, original inputs and complete resource ledger',
        'fresh actual permission, process-tree RSS, FD and resource admission using one 300s Host clock',
        'independent process reaping and raw exit evidence including cleanup failures',
        'authenticated full diagnostic streams before interpretation; baseline unknown exit remains unknown']


def validate_shape(plan):
    need(set(plan)=={'schema','kind','qualification','limits','proposed_caps','authorization_pin','evidence',
                     'future_output','intervention','next_execution_requirements'},'exact PLAN shape required')
    need(plan['schema']==SCHEMA and plan['kind'] in ('DRAFT','READONLY_HOST') and
         exact(plan['qualification'],QUALIFICATION) and exact(plan['limits'],LIMITS) and
         exact(plan['proposed_caps'],CAPS) and plan['future_output']==str(OUT),'PLAN scope/limits differ')
    need((plan['authorization_pin'] is None)==(plan['kind']=='DRAFT'),'PLAN authority differs')
    need(exact(plan['evidence']['criteria'],science.contract()) and
         plan['evidence']['criteria_sha256']==science.contract_sha256(),'fixed criteria differ')
    need(exact(plan['intervention'],intervention()) and plan['next_execution_requirements']==requirements(),
         'intervention or execution boundary differs')


def consistent_resources(evidence,report):
    resources.validate_report(report,source_pins=evidence['source_pins'])
    need(exact(resources.CAPS,CAPS),'PLAN/resource proposed caps differ')


def prepare(budget,tests_report,tests_terminal,*,formal=False):
    evidence=collect(budget.check,tests_report,tests_terminal)
    auth=authorization(budget.check) if formal else None
    report=resources.collect(budget.check,owner_started=budget.started)
    consistent_resources(evidence,report)
    need(not formal or all(report['execution_forecast']['gates'].values()),'complete proposed resource gates refused')
    plan=dict(schema=SCHEMA,kind='READONLY_HOST' if formal else 'DRAFT',qualification=QUALIFICATION,
        limits=LIMITS,proposed_caps=CAPS,authorization_pin=auth,evidence=evidence,
        future_output=str(OUT),intervention=intervention(),next_execution_requirements=requirements())
    validate_shape(plan)
    need(exact(evidence,collect(budget.check,tests_report,tests_terminal)),'evidence changed during accounting')
    if formal:need(exact(auth,authorization(budget.check)),'new authorization changed')
    pin=publish('PLAN.json.gz' if formal else 'DRAFT_PLAN.json.gz',plan,budget.check)
    return result(plan,pin,report,budget)


def result(plan,pin,report,budget):
    formal=plan['kind']=='READONLY_HOST'
    return dict(status='PASS_READONLY_HOST_ADMISSION' if formal else
        ('PASS_DRAFT_AUTHORIZATION_REQUIRED' if all(report['execution_forecast']['gates'].values()) else 'DRAFT_WITH_RESOURCE_BLOCKS'),
        plan_pin=pin,resource_report=report,read_only_host_admitted=formal,authorization_checked=formal,
        **QUALIFICATION,budget=budget.facts())


def check_plan(budget,*,formal=False):
    plan,pin=Registry(budget.check).doc(C/('PLAN.json.gz' if formal else 'DRAFT_PLAN.json.gz'))
    validate_shape(plan);need((plan['kind']=='READONLY_HOST')==formal,'PLAN filename role differs')
    tests=plan['evidence']['tests'];rp=Path(tests['report_pin']['path']).name;tp=Path(tests['tool_pin']['path']).name
    need(exact(plan['evidence'],collect(budget.check,rp,tp)),'current evidence differs from PLAN')
    if formal:need(exact(plan['authorization_pin'],authorization(budget.check)),'authorization changed')
    report=resources.collect(budget.check,owner_started=budget.started)
    consistent_resources(plan['evidence'],report)
    need(not formal or all(report['execution_forecast']['gates'].values()),'complete current resource gates refused')
    Registry(budget.check).add(pin['path'],expected=pin);absent_output()
    return result(plan,pin,report,budget)


def run_tests(budget,report_name):
    suite,ids=expected_test_ids();sources=current_sources(budget.check);output=io.StringIO();executed=[]
    class CheckedResult(unittest.TextTestResult):
        def startTest(self,test):
            budget.check();executed.append(test.id());super().startTest(test)
        def stopTest(self,test):
            super().stopTest(test);budget.check()
    result=unittest.TextTestRunner(stream=output,verbosity=2,resultclass=CheckedResult).run(suite)
    need(exact(sources,current_sources(budget.check)),'tested source identity changed')
    report=dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',
        modules=list(TEST_MODULES),declared=ids,executed=executed,tests=result.testsRun,
        errors=len(result.errors),failures=len(result.failures),skipped=len(result.skipped),
        output=output.getvalue(),source_pins=sources,transport_started=False,budget=budget.facts())
    pin=publish(report_name,report,budget.check)
    if report['status']!='PASS':print(output.getvalue()[-16000:],file=sys.stderr)
    print(json.dumps(dict(status=report['status'],tests=report['tests'],report_pin=pin,budget=budget.facts())))
    return int(report['status']!='PASS')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('test','draft','prepare','check-draft','check'))
    parser.add_argument('--report',required=True)
    parser.add_argument('--tests-report',default='TESTS_01.json.gz')
    parser.add_argument('--tests-terminal',default='TESTS_01_TOOL_RETURN.json')
    args=parser.parse_args()
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'canonical Python -B -s -S required')
    sys.addaudithook(ban_process);budget=Budget(STARTED);budget.check()
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('290s PLAN work limit')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,budget.started+290-time.monotonic()))
    if args.command=='test':return run_tests(budget,args.report)
    value=(prepare(budget,args.tests_report,args.tests_terminal,formal=args.command=='prepare')
           if args.command in ('draft','prepare') else check_plan(budget,formal=args.command=='check'))
    rp=publish(args.report,value,budget.check)
    print(json.dumps(dict(status=value['status'],plan_pin=value['plan_pin'],report_pin=rp,
        prepared_forecast=value['resource_report']['prepared_forecast'],
        execution_forecast=value['resource_report']['execution_forecast'],
        execution_gates=value['resource_report']['execution_forecast']['gates'],budget=budget.facts(),
        transport_started=False,execution_admitted=False)))
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status='REFUSED_PREFIX_FORWARD_PLAN',error=type(error).__name__,detail=str(error),
                              **QUALIFICATION)))
        raise SystemExit(1)
