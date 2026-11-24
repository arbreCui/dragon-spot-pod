"""Authenticated, childless evidence collection for the active-loop PLAN.

The frozen build is checked separately in its original 212-source interpreter;
this entry explicitly admits the six new PLAN files without changing that scope.
Scientific criteria and saved failures remain unchanged.
"""
from __future__ import annotations
import gzip
import importlib
import io
import json
import os
import stat
import tempfile
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'validation/axial_material'),str(ROOT/'runtime/a1b2a3')]
import a1b2a3_prefix_plan as legacy
import a1b2a3_prefix_forward_plan as prior
import a1b2a3_active_build_binding as frozen
import a1b2a3_active_plan_resources as resources
import a1b2a3_prefix_forward_criteria as science
import a1b2a3_equation_criteria as original
import a1b2a3_equation_closeout_repair as repair

C=ROOT/'validation/artifacts/a1b2a3-active-plan-20261031'
OUT=ROOT/'validation/artifacts/a1b2a3-active-test-20261031'
BINDING=frozen.CONTROL/'READONLY_BINDING.json.gz'
BINDING_SHA='557cac0724df1680fd4a35948b721bbb9136458258b4dd115d213edb3ecd637e'
CRITERIA_SHA='4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
LIMITS=dict(prior.LIMITS)
TEST_MODULES=tuple(dict.fromkeys((*prior.TEST_MODULES,
    'test_prefix_forward_active_build','test_a1b2a3_active_build_binding',
    'test_a1b2a3_active_plan_resources','test_a1b2a3_active_plan_checks',
    'test_a1b2a3_active_plan')))
need,exact,Registry=frozen.need,frozen.exact,frozen.Registry
Budget,ban_process,terminal=legacy.Budget,legacy.ban_process,legacy.terminal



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
    resources.draft_pool_check(len(data),check)
    check();C.mkdir(exist_ok=True)
    with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    check();resources.draft_pool_check(0,check)
    return Registry(check).add(target)


def current_sources(check):
    sources,_=resources.current_sources(check)
    return sources


def validate_clean_binding(proof,end,binding_pin,report_pin):
    need(proof.get('schema')=='SPOT_ACTIVE_PLAN_CLEAN_BINDING_CHECK_V1' and
         proof.get('status')=='PASS_INDEPENDENT_FROZEN_BINDING_RECHECK' and
         proof.get('scope')==str(C) and proof.get('future_output')==str(OUT) and
         proof.get('frozen_source_count')==212 and exact(proof.get('binding_pin'),binding_pin),
         'independent exact frozen binding proof required')
    check=proof.get('check',{})
    need(check.get('schema')==frozen.SCHEMA+'_CHECK' and
         check.get('status')=='PASS_READONLY_PREFIX_FORWARD_BINDINGS_CHECK',
         'active full binding check schema/status')
    for key,value in dict(runtime_files=7,original_inputs=10,staged_inputs=10,
        saved_output_files=14,live_dependency_files=2485,compiler_commands=117,new_attempts_authorized=0).items():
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
    suite=unittest.TestSuite()
    for name in TEST_MODULES:
        module=importlib.import_module(name)
        if name=='test_prefix_forward_active_build':
            for cls in (module.ActiveSourceTests,module.FrozenReadbackTests):
                suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
        elif name=='test_a1b2a3_active_build_binding':
            # The complete build's 1,381-case receipt remains pinned. Recheck
            # the PLAN-facing boundary here without recopying build fixtures.
            for cls in (module.CandidateTests,module.BindingBoundaryTests):
                suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
        else:
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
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
    fixture=report.get('fixture_workspace',{})
    need(fixture.get('status')=='PASS_OWNED_EMPTY_FIXTURE_RECLAIMED' and
         fixture.get('path')==str(C/'tests-tmp') and fixture.get('removed_empty_directory') is True and
         fixture.get('all_fixture_bytes_count_as_source') is True and
         fixture.get('no_frozen_build_root_reused') is True and
         fixture.get('full_shared_draft_pool_bytes')==resources.DRAFT_POOL_BOUND,
         'bounded independently reclaimed pure fixture scope required')
    for key in ('total_peak_bytes','nonfixture_bytes','linked_and_unlinked_peak_bytes'):
        need(type(fixture.get(key)) is int and 0<=fixture[key]<resources.DRAFT_POOL_BOUND,
             'complete fixture peak evidence: '+key)
    need(fixture['total_peak_bytes']==fixture['nonfixture_bytes']+fixture['linked_and_unlinked_peak_bytes'],
         'fixture peak accounting differs')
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
    failure=frozen.forward_failure_closure(registry)
    need(exact(failure,value['historical_evidence']['consumed_forward_failure']),
         'consumed old forward failure changed')
    registry.recheck()


def collect_evidence(check,tests_report,tests_terminal):
    need(science.contract_sha256()==CRITERIA_SHA,'fixed scientific contract changed')
    absent_output();registry=Registry(check);value,bp=registry.doc(BINDING)
    need(bp['sha256']==BINDING_SHA and value.get('schema')==frozen.SCHEMA and value.get('status')==frozen.STATUS and
         value.get('mode')=='first-forward-prefix-active-loop' and value.get('future_plan_or_transport_authorized') is False,
         'exact successful active-loop binding required')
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


def fixture_bytes(path):
    """Count rejection fixtures conservatively without following test links."""
    total=0
    for item in path.rglob('*'):
        info=item.lstat()
        if not stat.S_ISDIR(info.st_mode):total+=info.st_size
    return total


class FixtureScope:
    """Keep linked temporary test evidence inside the counted new control root."""
    def __init__(self,check):
        self.check_owner=check
        self.base=resources.draft_pool_check(0,check)['current_bytes']
        self.path=C/'tests-tmp'
        need(not os.path.lexists(self.path),'fresh fixture scope required')
        self.path.mkdir(mode=0o700)
        self.identity=(self.path.stat().st_dev,self.path.stat().st_ino)
        self.peak=0
        self.old_tempdir=tempfile.tempdir
        self.old_class=tempfile.TemporaryDirectory
        scope=self
        class CountedDirectory(self.old_class):
            def __init__(self,*args,**kwargs):
                # All callers in the declared pure suite use keyword dir.
                need(len(args)<3,'explicit positional tempfile directory refused')
                kwargs['dir']=str(scope.path)
                super().__init__(*args,**kwargs)
            def cleanup(self):
                scope.check()
                return super().cleanup()
        tempfile.tempdir=str(self.path)
        tempfile.TemporaryDirectory=CountedDirectory

    def check(self):
        self.check_owner()
        need((self.path.stat().st_dev,self.path.stat().st_ino)==self.identity,
             'owned fixture scope identity changed')
        count=fixture_bytes(self.path)
        unlinked=resources.previous.execution.owned_open_unlinked([os.getpid()],self.check_owner)['bytes']
        self.peak=max(self.peak,count+unlinked)
        need(self.base+self.peak<resources.DRAFT_POOL_BOUND,'complete draft plus fixture peak exceeds 3 MiB')

    def close(self):
        tempfile.tempdir=self.old_tempdir
        tempfile.TemporaryDirectory=self.old_class
        self.check()
        need(not any(self.path.iterdir()),'test fixture remnants preserved for inspection')
        self.path.rmdir()
        return dict(status='PASS_OWNED_EMPTY_FIXTURE_RECLAIMED',path=str(self.path),
            all_fixture_bytes_count_as_source=True,linked_and_unlinked_peak_bytes=self.peak,
            nonfixture_bytes=self.base,total_peak_bytes=self.base+self.peak,
            full_shared_draft_pool_bytes=resources.DRAFT_POOL_BOUND,
            no_frozen_build_root_reused=True,removed_empty_directory=True)


def run_tests(budget,report_name):
    suite,ids=expected_test_ids();sources=current_sources(budget.check);output=io.StringIO();executed=[]
    class CheckedResult(unittest.TextTestResult):
        def startTest(self,test):
            workspace.check();executed.append(test.id());super().startTest(test)
        def stopTest(self,test):
            super().stopTest(test);workspace.check()
    workspace=FixtureScope(budget.check)
    try:
        result=unittest.TextTestRunner(stream=output,verbosity=2,resultclass=CheckedResult).run(suite)
    finally:
        fixture=workspace.close()
    need(exact(sources,current_sources(budget.check)),'tested source identity changed')
    report=dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',
        modules=list(TEST_MODULES),declared=ids,executed=executed,tests=result.testsRun,
        errors=len(result.errors),failures=len(result.failures),skipped=len(result.skipped),
        output=output.getvalue(),source_pins=sources,fixture_workspace=fixture,
        transport_started=False,budget=budget.facts())
    pin=publish(report_name,report,budget.check)
    if report['status']!='PASS':print(output.getvalue()[-16000:],file=sys.stderr)
    print(json.dumps(dict(status=report['status'],tests=report['tests'],report_pin=pin,budget=budget.facts())))
    return int(report['status']!='PASS')
