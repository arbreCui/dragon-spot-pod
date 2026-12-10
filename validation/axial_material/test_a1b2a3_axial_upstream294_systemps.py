"""Pure permission-successor admission tests; all subprocesses are synthetic."""
from __future__ import annotations
import contextlib, copy, hashlib, io, importlib.util, json, math, os, re, signal, subprocess, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
import test_a1b2a3_axial_upstream294 as old
import test_a1b2a3_axial_grouped as fixture
import a1b2a3_axial_upstream294_readback as upstream294
import a1b2a3_axial_upstream294_systemps as driver
import a1b2a3_axial_upstream294_systemps_fd as fd
NoExecution, pin = fixture.NoExecution, old.pin
PS_ACTUAL_PIN = driver.pf.stable_pin('/bin/ps')
source_log, complete, prefix = old.source_log, old.complete, old.prefix


def current_volume(value):
    """Saved pins include st_dev, which macOS can renumber at a restart.  Replace that one field, and only
    when inode, mode, links, size, mtime and ctime still match the file on disk."""
    if isinstance(value, list): return [current_volume(x) for x in value]
    if not isinstance(value, dict): return value
    value = {k: current_volume(v) for k, v in value.items()}
    saved, path = value.get('identity'), value.get('path')
    if isinstance(saved, list) and isinstance(path, str) and os.path.lexists(path):
        now = fd.identity(os.lstat(path))
        if saved[1:] == now[1:]: value['identity'] = now
    return value


def saved_failure_chains():
    read = fd.read_metadata
    with mock.patch.object(fd, 'read_metadata', side_effect=lambda pin: current_volume(read(pin))):
        return fd.failed294_evidence(), fd.failed_permission_evidence()


def probe(plan, owner=12345):
    return dict(schema='A1B2A3_UPSTREAM294_RSS_PERMISSION_PREFLIGHT_V1', status='PASS_SAME_SCOPE_RSS_PREFLIGHT',
        owner_pid=owner, child_pid=23456, uid=501,euid=501, python_pin=plan['rss_preflight_python_pin'],
        ps_pin=plan['support_pins']['rss_ps'],authorization_pin=plan['additional_attempt_authorization_pin'],
        child_command=[plan['rss_preflight_python_pin']['path'],'-B','-S','-c',driver.PROBE_CODE],
        ps_command=['/bin/ps','-o','rss=','-p','23456'],cwd=str(driver.BUNDLE),sample_returncode=0,
        sample_stdout='10240\n',sample_stderr='',rss_kib=10240,child_alive_after_sample=True,
        child_returncode=-15,cleanup_complete=True,child_group_absent=True,same_host_process_scope=True,
        engineering_native_started=False,execution_claim_created=False,started_unix=1.,finished_unix=2.,
        elapsed_seconds=1.,policy=driver.PROBE_POLICY,failure=None)


def claim(plan,plan_pin,owner=12345):
    return dict(schema='A1B2A3_UPSTREAM294_SYSTEMPS_EXECUTION_CLAIM_V1',plan_pin=plan_pin,
        authorization_pin=plan['additional_attempt_authorization_pin'],PID=owner,no_retry=True,
        single_stage='axial',stage_cap_seconds=20,whole_seconds=300,started_unix=3.,
        rss_permission_preflight=probe(plan,owner))

def policy():
    original, corrected = pin('/old/axial.x2m'), pin(driver.BUNDLE/'decks/axial.x2m')
    bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
        'runtime': {'executable_roles': {'Dragon': pin('/old/Dragon')}},
        'inputs': {'readonly_fd_inputs': []}}
    runtime = {'Dragon': pin(driver.DIAGNOSTIC_RUNTIME/'Dragon', 2),
               'candidate_manifest.json': pin(driver.DIAGNOSTIC_RUNTIME/'candidate_manifest.json', 3)}
    plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
        engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, fresh_budget_bytes=driver.FRESH_BUDGET_BYTES, no_retry=True,
        result_metadata_bound_bytes=driver.RESULT_METADATA_BOUND,
        run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
        production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
        resource_policy=dict(driver.RESOURCE_POLICY), diagnostic_runtime_pins=runtime,
        prior_upstream300_plan_pin=dict(pin(driver.UPSTREAM300_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM300_PLAN_SHA),
        prior_upstream300_result_pin=dict(pin(driver.UPSTREAM300_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM300_RESULT_SHA,size_bytes=driver.UPSTREAM300_RESULT_BYTES),
        prior_upstream297_plan_pin=dict(pin(driver.UPSTREAM297_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM297_PLAN_SHA),
        prior_upstream297_result_pin=dict(pin(driver.UPSTREAM297_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM297_RESULT_SHA,size_bytes=driver.UPSTREAM297_RESULT_BYTES),
        prior_upstream303_plan_pin=dict(pin(driver.UPSTREAM303_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM303_PLAN_SHA),
        prior_upstream303_result_pin=dict(pin(driver.UPSTREAM303_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM303_RESULT_SHA,size_bytes=driver.UPSTREAM303_RESULT_BYTES),
        prior_upstream306_plan_pin=dict(pin(driver.UPSTREAM306_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM306_PLAN_SHA),
        prior_upstream306_result_pin=dict(pin(driver.UPSTREAM306_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM306_RESULT_SHA),
        prior_upstream_plan_pin=dict(pin(driver.UPSTREAM_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM_PLAN_SHA),
        prior_upstream_result_pin=dict(pin(driver.UPSTREAM_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM_RESULT_SHA),
        prior_donorflow_plan_pin=dict(pin(driver.DONORFLOW_CONTROL/'PLAN.json'),sha256=driver.DONORFLOW_PLAN_SHA),
        prior_donorflow_result_pin=dict(pin(driver.DONORFLOW_OUTPUT/'RESULT.json'),sha256=driver.DONORFLOW_RESULT_SHA),
        prior_sourceterm_plan_pin=dict(pin(driver.SOURCETERM_CONTROL/'PLAN.json'),sha256=driver.SOURCETERM_PLAN_SHA),
        prior_sourceterm_result_pin=dict(pin(driver.SOURCETERM_OUTPUT/'RESULT.json'),sha256=driver.SOURCETERM_RESULT_SHA),
        prior_grouped_plan_pin=dict(pin(driver.GROUPED_CONTROL/'PLAN.json'),sha256=driver.GROUPED_PLAN_SHA),
        prior_grouped_result_pin=dict(pin(driver.GROUPED_OUTPUT/'RESULT.json'),sha256=driver.GROUPED_RESULT_SHA),
        prior_residual_plan_pin=dict(pin(driver.RESIDUAL_CONTROL/'PLAN.json'), sha256=driver.RESIDUAL_PLAN_SHA),
        prior_residual_result_pin=dict(pin(driver.RESIDUAL_OUTPUT/'RESULT.json'), sha256=driver.RESIDUAL_RESULT_SHA),
        support_pins={'upstream297_readback':dict(pin(driver.UPSTREAM297_READBACK),sha256=driver.UPSTREAM297_READBACK_SHA),
            'upstream300_readback':dict(pin(driver.UPSTREAM300_READBACK),sha256=driver.UPSTREAM300_READBACK_SHA),
            'upstream303_readback':dict(pin(driver.UPSTREAM303_READBACK),sha256=driver.UPSTREAM303_READBACK_SHA),
            'upstream306_readback':dict(pin(driver.UPSTREAM306_READBACK),sha256=driver.UPSTREAM306_READBACK_SHA),
            'upstream_readback':dict(pin(driver.UPSTREAM_READBACK),sha256=driver.UPSTREAM_READBACK_SHA),
            'donorflow_readback':dict(pin(driver.DONORFLOW_READBACK),sha256=driver.DONORFLOW_READBACK_SHA),
            'residual_readback':dict(pin(driver.RESIDUAL_READBACK),sha256=driver.RESIDUAL_READBACK_SHA),
            'sourceterm_readback':dict(pin(driver.SOURCETERM_READBACK),sha256=driver.SOURCETERM_READBACK_SHA),
            'grouped_readback':dict(pin(driver.GROUPED_READBACK),sha256=driver.GROUPED_READBACK_SHA)},
        prior_progress_plan_pin=dict(pin(driver.PROGRESS_CONTROL/'PLAN.json'), sha256=driver.PROGRESS_PLAN_SHA),
        prior_progress_result_pin=dict(pin(driver.PROGRESS_OUTPUT/'RESULT.json'), sha256=driver.PROGRESS_RESULT_SHA),
        source_pins={role: pin(path) for role, path in driver.SOURCE_FILES.items()},
        input_pins={name: pin(driver.PREDECESSOR_OUTPUT/'context'/name, i+10) for i, name in enumerate(driver.INPUT_NAMES)},
        original_deck_pin=original, corrected_deck_pin=corrected,
        fd_stages={'axial': driver.expected_stage(bindings, corrected, runtime['Dragon'])})
    bindings['environment']={'python':pin('/synthetic/python')}
    plan.update(control_bound_bytes=driver.CONTROL_BOUND,
        prior_permission_plan_pin=dict(pin(driver.PERMISSION_CONTROL/'PLAN.json'),sha256=driver.PERMISSION_PLAN_SHA),
        prior_permission_result_pin=dict(pin(driver.PERMISSION_OUTPUT/'RESULT.json'),sha256=driver.PERMISSION_RESULT_SHA),
        prior_permission_claim_pin=dict(pin(driver.PERMISSION_OUTPUT/'EXECUTION_CLAIM.json'),sha256=driver.PERMISSION_CLAIM_SHA),rss_preflight_policy=driver.PROBE_POLICY,rss_preflight_python_pin=bindings['environment']['python'],
        prior_failed294_plan_pin=dict(pin(driver.FAILED_CONTROL/'PLAN.json'),sha256=driver.FAILED_PLAN_SHA),
        prior_failed294_result_pin=dict(pin(driver.FAILED_OUTPUT/'RESULT.json'),sha256=driver.FAILED_RESULT_SHA),
        prior_failed294_claim_pin=dict(pin(driver.FAILED_OUTPUT/'EXECUTION_CLAIM.json'),sha256=driver.FAILED_CLAIM_SHA),
        additional_attempt_authorization_pin=dict(pin(driver.BUNDLE/'ADDITIONAL_ATTEMPT_AUTHORIZATION.json'),sha256=driver.AUTHORIZATION_SHA))
    plan['support_pins']['rss_ps']=copy.deepcopy(PS_ACTUAL_PIN)
    return plan, bindings


def result_fixture(success=False):
    plan, _ = policy()
    copied = {name: dict(value, path=str(driver.CONTEXT/name)) for name, value in plan['input_pins'].items()}
    outputs = {value['path']: value for value in copied.values()}
    axial = pin(driver.CONTEXT/'ax_current.xsm', 50)
    if success: outputs[axial['path']] = axial
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_UPSTREAM294_SYSTEMPS_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300, fresh_budget_bytes=driver.FRESH_BUDGET_BYTES,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        upstream294_diagnostic=upstream294.parse(source_log(complete() if success else prefix())), diagnostic_error=None,
        upstream294_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    result['control_bound_bytes']=driver.CONTROL_BOUND
    result['rss_permission_preflight']=probe(plan)
    for key in ('prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin','prior_failed294_plan_pin','prior_failed294_result_pin','prior_failed294_claim_pin','additional_attempt_authorization_pin'):result[key]=plan[key]
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_original_caps_and_all_legacy_roots_remain(self):
        self.assertEqual(driver.pf.CAPS['fresh_bytes'], 2**31)
        self.assertIs(type(driver.FRESH_BUDGET_BYTES), int)
        self.assertEqual(fd.FRESH_BUDGET_BYTES, driver.FRESH_BUDGET_BYTES)
        self.assertEqual(driver.STAGE_CAPS, {'axial': 20})
        self.assertEqual(driver.WHOLE_SECONDS, 300)
        plan, bindings = policy()
        roots = [Path('/synthetic/root'+str(i)) for i in range(87)]
        fake = types.SimpleNamespace(roots=roots, extra_roots=[driver.BUNDLE], external={})
        with mock.patch.object(driver.previous, 'resource_contract', return_value=fake), \
             mock.patch.object(driver.pf, 'read_json', return_value={}), \
             mock.patch.object(driver, 'LiveResources', side_effect=lambda x:x):
            driver.make_resources(plan, {'historical_plan':{}}, 0.)
        for old in ('PROGRESS','RESIDUAL','GROUPED','SOURCETERM','DONORFLOW','UPSTREAM','UPSTREAM306','UPSTREAM303','UPSTREAM300','UPSTREAM297'):
            for kind in ('CONTROL','OUTPUT','RUNTIME'):
                self.assertIn(getattr(driver, old+'_'+kind), fake.all_roots)
        self.assertEqual(fake.roots, roots)

    def prior297_metadata(self):
        pp=dict(pin(driver.UPSTREAM297_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM297_PLAN_SHA)
        rp=dict(pin(driver.UPSTREAM297_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM297_RESULT_SHA,size_bytes=driver.UPSTREAM297_RESULT_BYTES)
        vp=dict(pin(driver.UPSTREAM297_CONTROL/'VERIFICATION.json'),sha256='7677753eff8e041c8dbc76860f855439b0f7a51fc0d879dcc281ab1624caed22')
        tp=dict(pin(driver.UPSTREAM297_CONTROL/'VERIFY_TOOLS.json'),sha256='a269e40ee2ba686106dad07756f8b8624db941117c0f15f758df748928e9a36b')
        code=dict(pin(driver.UPSTREAM297_CONTROL/'VERIFY_SAVED_COMPACT.py'),sha256='3faa875239347fa20692da21730b75c8e19ed26087f07324a5c867e29d53e60e')
        unexpected=pin(driver.UPSTREAM297_RUNTIME/'nested/support-with-no-special-role.dat')
        evidence=pin(driver.UPSTREAM297_CONTROL/'SOURCE_REVIEW.json')
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,source_review_pin=evidence)
        verification=dict(status='PASS_SAVED_UPSTREAM297_EVIDENCE',execution_status='STOPPED_NO_RETRY',native_started=False,
            stdout_mode='full_readonly_verification_compact_stdout',actual_verifier_process={'returncode':0},
            plan_pin=pp,result_pin=rp,verifier_helper_pin=code)
        actual=dict(exit_code=0,output=json.dumps(verification))
        tools=dict(observed_closed=True,original_integer_exit_code=0,actual_terminal_return=actual,actual_tool_returns=[copy.deepcopy(actual)])
        metadata={pp['path']:{'any_nested_role':{'pin':unexpected}},vp['path']:verification,tp['path']:tools}
        pins={r['path']:r for r in (pp,rp,vp,tp,code,unexpected,evidence)}
        return metadata,pins,result,tools,verification,unexpected,evidence

    def check_prior297(self, mutate=lambda *x:None):
        metadata,pins,result,tools,verification,unexpected,evidence=self.prior297_metadata()
        mutate(pins,result,tools,verification)
        verified=[]
        with mock.patch.object(driver.pf,'stable_pin',side_effect=lambda path,expected=None:pins[str(path)]), \
             mock.patch.object(driver.pf,'read_json',side_effect=lambda p:metadata[p['path']]), \
             mock.patch.object(driver,'read_result',return_value=result), \
             mock.patch.object(driver.pf,'verify_pins',side_effect=lambda p:verified.extend(p)):
            pp,rp,support=driver.prior_upstream297_pins()
        return {v['path']:v for v in support.values()},verified,unexpected,evidence

    def test_prior297_closure_includes_arbitrary_nested_dependency_and_source_review(self):
        support,verified,unexpected,evidence=self.check_prior297()
        self.assertEqual(support[unexpected['path']],unexpected)
        self.assertEqual(support[evidence['path']],evidence)
        self.assertEqual({r['path'] for r in verified},set(support))
        self.assertEqual(len(support),7)

    def test_prior297_rejects_forged_status_tool_exit_and_helper(self):
        def change(key):
            def mutate(pins,result,tools,verification):
                if key=='science':result['scientific_readback']={'status':'PASS'}
                elif key=='stopped':result['status']='PASS'
                elif key=='closed':tools['observed_closed']=False
                elif key=='bool_exit':tools['original_integer_exit_code']=True
                elif key=='terminal':tools['actual_terminal_return']['exit_code']=1
                elif key=='child':verification['actual_verifier_process']['returncode']=1
                elif key=='helper':verification['verifier_helper_pin']['path']='/decoy/VERIFY_SAVED_COMPACT.py'
                else:verification['result_pin']=dict(verification['result_pin'],sha256='f'*64)
            return mutate
        for key in ('science','stopped','closed','bool_exit','terminal','child','helper','result'):
            with self.subTest(key=key),self.assertRaises(driver.pf.Refusal):self.check_prior297(change(key))

    def test_result_only_metadata_limit_is_exact_and_typed(self):
        for value in (True, float(driver.RESULT_METADATA_BOUND), driver.RESULT_METADATA_BOUND-1,
                      driver.RESULT_METADATA_BOUND+1, None):
            plan, bindings = policy(); plan['result_metadata_bound_bytes'] = value
            with self.subTest(value=value), self.assertRaises(driver.pf.Refusal):
                driver.validate_policy(plan, bindings)

    def test_prior_donorflow_binding_and_explicit_disk_budget_required(self):
        for role in ('prior_upstream297_plan_pin','prior_upstream297_result_pin','prior_upstream300_plan_pin','prior_upstream300_result_pin','upstream297_readback','upstream300_readback','prior_upstream303_plan_pin','prior_upstream303_result_pin','prior_upstream306_plan_pin','prior_upstream306_result_pin','upstream303_readback','upstream306_readback','prior_upstream_plan_pin','prior_upstream_result_pin','upstream_readback','prior_donorflow_plan_pin','prior_donorflow_result_pin','donorflow_readback'):
            plan,bindings=policy()
            row=plan['support_pins'][role] if role.endswith('_readback') else plan[role]
            row['sha256']='f'*64
            with self.subTest(role=role),self.assertRaises(driver.pf.Refusal):driver.validate_policy(plan,bindings)
        for value in (True,float(driver.FRESH_BUDGET_BYTES),driver.FRESH_BUDGET_BYTES-1,driver.FRESH_BUDGET_BYTES+1,None):
            plan,bindings=policy();plan['fresh_budget_bytes']=value
            with self.subTest(value=value),self.assertRaises(driver.pf.Refusal):driver.validate_policy(plan,bindings)
        self.assertEqual(driver.pf.CAPS['fresh_bytes'],2**31)

    def test_new_runtime_is_separate_from_unchanged_scientific_binding(self):
        plan, bindings = policy()
        before = copy.deepcopy(bindings)
        driver.validate_policy(plan, bindings)
        self.assertEqual(bindings, before)
        self.assertNotEqual(plan['fd_stages']['axial']['runtime_pin'], bindings['runtime']['executable_roles']['Dragon'])
        for key in ('runtime', 'cap', 'stage', 'whole_bool', 'retry', 'auto', 'math', 'source', 'input', 'prior_plan', 'prior_result', 'residual_plan', 'residual_result', 'sealed_reader', 'grouped_plan', 'grouped_result', 'grouped_reader', 'source_plan', 'source_result', 'source_reader', 'old_output'):
            bad, bindings = policy()
            if key == 'runtime': bad['fd_stages']['axial']['runtime_pin'] = bindings['runtime']['executable_roles']['Dragon']
            elif key == 'cap': bad['stage_caps']['axial'] = 21
            elif key == 'stage': bad['engineering_stages'] = ['initial', 'axial']
            elif key == 'whole_bool': bad['whole_seconds'] = True
            elif key == 'retry': bad['no_retry'] = False
            elif key == 'auto': bad['run_automatically'] = True
            elif key == 'math': bad['production_config']['eps_axial'] = 5e-6
            elif key == 'source': bad['source_pins']['upstream294']['path'] = '/other/parser.py'
            elif key == 'input': bad['input_pins']['initial_system.xsm']['path'] = '/other/initial.xsm'
            elif key == 'prior_plan': bad['prior_progress_plan_pin']['sha256'] = 'f'*64
            elif key == 'prior_result': bad['prior_progress_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'residual_plan': bad['prior_residual_plan_pin']['sha256'] = 'f'*64
            elif key == 'residual_result': bad['prior_residual_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'sealed_reader': bad['support_pins']['residual_readback']['sha256'] = 'f'*64
            elif key == 'grouped_plan': bad['prior_grouped_plan_pin']['sha256'] = 'f'*64
            elif key == 'grouped_result': bad['prior_grouped_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'grouped_reader': bad['support_pins']['grouped_readback']['sha256'] = 'f'*64
            elif key == 'source_plan': bad['prior_sourceterm_plan_pin']['sha256']='f'*64
            elif key == 'source_result': bad['prior_sourceterm_result_pin']['path']='/other/RESULT.json'
            elif key == 'source_reader': bad['support_pins']['sourceterm_readback']['sha256']='f'*64
            else: bad['engineering_output'] = str(driver.ALIAS_OUTPUT)
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_policy(bad, bindings)

    def test_stopped_upstream294_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'upstream294_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'upstream294_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('upstream294', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'upstream294': bad['upstream294_diagnostic'] = upstream294.parse(source_log(prefix()))
            elif key == 'diagnostic_error': bad['diagnostic_error'] = 'malformed'
            elif key == 'record': bad['actual_stages'] = []
            elif key == 'failure': bad['failure'] = 'stopped'
            elif key == 'readback': bad['scientific_readback'] = None
            elif key == 'whole': bad['elapsed_seconds'] = 300
            else: bad['actual_stages'].append({'label': 'context/axial'})
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_prepare_verify_and_unknown_extensions_do_not_execute(self):
        with mock.patch.object(driver, 'prepare', return_value={}), mock.patch.object(driver, 'verify', return_value={}), \
             mock.patch.object(driver, 'run', side_effect=AssertionError('must not run')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']), 0)
            self.assertEqual(driver.main(['verify', '--plan-pin', '{}', '--result-pin', '{}']), 0)
        for argv in (['train'], ['initial'], ['run', '--plan-pin', '{}', '--extend-seconds', '60']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): driver.main(argv)

    def synthetic_run(self, *, after_readback=False, malformed=False):
        with tempfile.TemporaryDirectory(prefix='spot-upstream294-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan,_=policy();plan.update(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = source_log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_UPSTREAM294_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
            def execute(directory, label, command, cap, **kwargs):
                calls.append((label, cap)); (context/'axial.log').write_text(text)
                runner.records.append({'label': 'context/'+label, 'status': 'PASS' if after_readback else 'FAILED'})
                if not after_readback: raise TimeoutError('synthetic 20 second stop')
                (context/'ax_current.xsm').write_bytes(b'synthetic output')
                return text
            runner.execute = execute
            def full(label):
                if after_readback and label == 'after_readback_axial': raise ValueError('postreadback resources changed')
            resources = types.SimpleNamespace(full=full, checkpoint=lambda: None, full_records=[], light_count=0)
            with contextlib.ExitStack() as stack:
                for key, value in (('OUT', out), ('CONTEXT', context), ('RESULT', out/'RESULT.json')):
                    stack.enter_context(mock.patch.object(driver, key, value))
                for owner, key, value in ((driver, 'validate_plan', (plan, {})), (driver, 'source_review', ({}, {})),
                    (driver, 'make_resources', resources), (driver,'rss_permission_preflight',probe(plan)), (driver.contract, 'validate', {}),
                    (driver.guard, 'create_runner', runner), (driver.guard, 'runner_proof', {}),
                    (driver, 'stage_command', ['never-executed']), (driver, 'stage_evidence', ({}, text)),
                    (driver.readback, 'verify_stage', {'status': 'synthetic'})):
                    stack.enter_context(mock.patch.object(owner, key, return_value=value))
                result = driver.pf.read_json(driver.run({'path': '/synthetic/PLAN.json'}))
                driver.validate_result(result, plan, driver.inventory(out, exclude=(out/'RESULT.json',)))
                driver.preserved(inputs)
            return result, calls

    def test_timeout_keeps_upstream294_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['upstream294_diagnostic']['status'], 'OBSERVED_PARTIAL_UPSTREAM294')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_upstream294_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['upstream294_diagnostic'])
        self.assertIn('Upstream294Refusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['upstream294_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class ResultMetadataTests(NoExecution):
    def setUp(self):
        super().setUp()
        self.directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-upstream294-result-'))).resolve()
        self.path = self.directory/'RESULT.json'
        self.stack.enter_context(mock.patch.object(driver, 'RESULT', self.path))

    def write(self, raw=b'{"saved":true}'):
        self.path.write_bytes(raw)
        return driver.pf.stable_pin(self.path)

    def test_real_result_above_sixteen_mib_reads_without_changing_generic_loader(self):
        original = driver.pf.read_json
        row = self.write(b'{"saved":true}'+b' '*(16*2**20))
        self.assertGreater(row['size_bytes'], 16*2**20)
        self.assertEqual(driver.read_result(row), {'saved': True})
        self.assertIs(driver.pf.read_json, original)
        with self.assertRaisesRegex(driver.pf.Refusal, 'metadata too large'):
            original(row)

    def test_only_fixed_result_path_is_allowed_even_with_valid_content(self):
        row = self.write()
        other = self.directory/'PLAN.json'; other.write_bytes(self.path.read_bytes())
        with self.assertRaisesRegex(driver.pf.Refusal, 'fixed saved-result path'):
            driver.read_result(driver.pf.stable_pin(other))
        self.assertEqual(driver.read_result(row), {'saved': True})

    def test_bound_is_strict_and_refuses_before_open(self):
        row = self.write()
        for size in (True, 0, -1, float(row['size_bytes']), driver.RESULT_METADATA_BOUND,
                     driver.RESULT_METADATA_BOUND+1):
            with self.subTest(size=size), mock.patch.object(os, 'open', side_effect=AssertionError('must refuse before open')):
                with self.assertRaisesRegex(driver.pf.Refusal, 'bounded saved-result metadata size'):
                    driver.read_result(dict(row, size_bytes=size))

    def test_three_exact_prior_results_require_original_sha_and_length(self):
        row = self.write()
        for role in ('UPSTREAM303', 'UPSTREAM300', 'UPSTREAM297'):
            prior = self.directory/role; prior.mkdir()
            path = prior/'RESULT.json'; path.write_bytes(self.path.read_bytes())
            saved = driver.pf.stable_pin(path)
            with self.subTest(role=role), mock.patch.object(driver, role+'_OUTPUT', prior):
                with self.assertRaisesRegex(driver.pf.Refusal, 'exact prior saved result bytes'):
                    driver.read_result(saved)
                for bad in (dict(saved, sha256=getattr(driver,role+'_RESULT_SHA')),
                            dict(saved, size_bytes=getattr(driver,role+'_RESULT_BYTES'))):
                    with self.assertRaisesRegex(driver.pf.Refusal, 'exact prior saved result bytes'):
                        driver.read_result(bad)

    def test_three_prior_reader_routes_accept_exact_synthetic_large_pins(self):
        # Pure fixture: substitute only this module's three constants for each
        # predecessor; no historical input or shared loader is changed.
        row = self.write(b'{"saved":true}'+b' '*(16*2**20))
        generic_loader = driver.pf.read_json
        for role in ('UPSTREAM303', 'UPSTREAM300', 'UPSTREAM297'):
            with self.subTest(role=role), contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.object(driver, 'RESULT', self.directory/'unused.json'))
                stack.enter_context(mock.patch.object(driver, role+'_OUTPUT', self.directory))
                stack.enter_context(mock.patch.object(driver, role+'_RESULT_SHA', row['sha256']))
                stack.enter_context(mock.patch.object(driver, role+'_RESULT_BYTES', row['size_bytes']))
                self.assertEqual(driver.read_result(row), {'saved': True})
                self.assertIs(driver.pf.read_json, generic_loader)
                with self.assertRaisesRegex(driver.pf.Refusal, 'metadata too large'):
                    generic_loader(row)

    def test_current_identity_length_hash_and_symlink_are_required(self):
        row = self.write()
        variants = [dict(row, sha256='f'*64), dict(row, size_bytes=row['size_bytes']+1)]
        changed = copy.deepcopy(row); changed['identity'][-1] += 1; variants.append(changed)
        for bad in variants:
            with self.subTest(pin=bad), self.assertRaises(driver.pf.Refusal): driver.read_result(bad)
        self.path.unlink(); target=self.directory/'target.json'; target.write_bytes(b'{"saved":true}')
        self.path.symlink_to(target)
        with self.assertRaisesRegex(driver.pf.Refusal, 'symlink'): driver.read_result(row)

    def test_second_open_identity_is_checked_independently(self):
        row = self.write()
        # The initial stable-pin hash cannot replace the bounded read's own FD checks.
        with mock.patch.object(driver.pf, 'stable_pin', return_value=row):
            other = self.directory/'replacement'; other.write_bytes(b'{"saved":false}')
            other.replace(self.path)
            with self.assertRaisesRegex(driver.pf.Refusal, 'result metadata open changed'):
                driver.read_result(row)

    def test_bounded_reread_checks_eof_identity_and_sha_again(self):
        row = self.write(); changed = list(row['identity']); changed[-1] += 1
        with mock.patch.object(driver.pf, 'stable_pin', return_value=row), \
             mock.patch.object(driver.pf, 'identity', side_effect=[row['identity'], changed]):
            with self.assertRaisesRegex(driver.pf.Refusal, 'result metadata EOF changed'):
                driver.read_result(row)
        bad = dict(row, sha256='f'*64)
        with mock.patch.object(driver.pf, 'stable_pin', return_value=bad):
            with self.assertRaisesRegex(driver.pf.Refusal, 'result metadata changed'):
                driver.read_result(bad)


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-upstream294-fd-'))
        self.context = Path(temporary).resolve()/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd,'verify_support',side_effect=lambda role,p:fd.verify_ps(p) if role=='rss_ps' else fd.verify(p)))
        self.stack.enter_context(mock.patch.object(fd, 'check_current'))
        pp, rp = pin(fd.PREDECESSOR_CONTROL/'PLAN.json'), pin(fd.PREDECESSOR_OUTPUT/'RESULT.json')
        pp['sha256'], rp['sha256'] = fd.PREDECESSOR_PLAN_SHA, fd.PREDECESSOR_RESULT_SHA
        vp, tp = pin(fd.VERIFICATION_CONTROL/'PREDECESSOR_VERIFICATION.json'), pin(fd.VERIFICATION_CONTROL/'PREDECESSOR_VERIFICATION_TOOLS.json')
        bp = pin(fd.pins.BINDINGS); bp['sha256'] = fd.pins.BINDING_SHA
        self.plan, self.bindings = policy()
        self.bindings.update(environment={'python': pin(Path(sys.executable).resolve())})
        self.plan['rss_preflight_python_pin']=self.bindings['environment']['python']
        self.bindings['runtime'].update(files={}, seal=pin('/old/seal'))
        self.bindings['inputs']['readonly_fd_inputs'] = [{'fd': n, 'role': role, 'pin': pin('/input/'+str(n), n)} for n, role in fd.FD_ROLES]
        self.copied = {name: dict(value, path=str(self.context/name)) for name, value in self.plan['input_pins'].items()}
        self.facts = {'status': 'PASS_AXIAL_ALIAS_CONTRACT'}
        self.plan.update(predecessor_plan_pin=pp, predecessor_result_pin=rp,
            predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp, binding_manifest_pin=bp, alias_contract=self.facts)
        stage = driver.expected_stage(self.bindings, self.plan['corrected_deck_pin'], self.plan['diagnostic_runtime_pins']['Dragon'])
        stage.update(cwd=str(self.context), receipt_path=str(self.context/'axial.FD_before_exec.json'))
        self.plan['fd_stages'] = {'axial': stage}; planpin = pin(fd.PLAN_PATH)
        self.manifest = dict(schema='A1B2A3_AXIAL_UPSTREAM294_SYSTEMPS_FD_STAGE_V1', stage_label='axial', upstream294_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied,execution_claim_pin=pin(fd.OUT/'EXECUTION_CLAIM.json'))
        self.manifest_pin = pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train','rank','white_tracking','make_route_contract','initial'],
            stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_DONORFLOW_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
            original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)],
            argv=[self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')), '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))])
        reviewpin, reviewtoolpin = pin(fd.BUNDLE/'SOURCE_REVIEW.json'), pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_UPSTREAM294_SYSTEMPS_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin','control_bound_bytes','source_pins','caps','resource_policy','qualification','fresh_budget_bytes','result_metadata_bound_bytes','additional_attempt_authorization_pin','prior_failed294_plan_pin','prior_failed294_result_pin','prior_failed294_claim_pin','rss_preflight_policy','rss_preflight_python_pin')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_UPSTREAM294_SYSTEMPS_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        self.reviewtools['actual_tool_returns'] = [copy.deepcopy(self.reviewtools['actual_terminal_return'])]
        claimpin=self.manifest['execution_claim_pin']
        self.claim=claim(self.plan,planpin)
        self.stack.enter_context(mock.patch.object(fd.os,'getppid',return_value=12345))
        self.stack.enter_context(mock.patch.object(fd,'permission_authorization',side_effect=lambda:self.plan['additional_attempt_authorization_pin']))
        self.stack.enter_context(mock.patch.object(fd,'failed294_evidence',side_effect=lambda:(self.plan['prior_failed294_plan_pin'],self.plan['prior_failed294_result_pin'],self.plan['prior_failed294_claim_pin'],{})))
        self.stack.enter_context(mock.patch.object(fd,'failed_permission_evidence',side_effect=lambda:(self.plan['prior_permission_plan_pin'],self.plan['prior_permission_result_pin'],self.plan['prior_permission_claim_pin'],{})))
        self.metadata = {claimpin['path']:self.claim,self.manifest_pin['path']: self.manifest, planpin['path']: self.plan, pp['path']: old,
            rp['path']: old_result, vp['path']: checked, tp['path']: self.tools, bp['path']: self.bindings,
            reviewpin['path']: self.review, reviewtoolpin['path']: self.reviewtools}
        self.stack.enter_context(mock.patch.object(fd, 'read_metadata', side_effect=lambda p: self.metadata[p['path']]))
        self.stack.enter_context(mock.patch.object(fd.pf, 'stable_pin', side_effect=lambda path, expected=None: expected or pin(path)))
        self.stack.enter_context(mock.patch.object(fd.contract, 'validate', return_value=self.facts))
        self.runtime = copy.deepcopy(self.plan['diagnostic_runtime_pins'])
        self.stack.enter_context(mock.patch.object(fd, 'runtime_evidence', side_effect=lambda: self.runtime))

    def check(self): return fd.validate_stage(self.manifest_pin)

    def test_result_only_metadata_limit_and_source_review_must_agree(self):
        for value in (True, float(fd.RESULT_METADATA_BOUND), fd.RESULT_METADATA_BOUND-1,
                      fd.RESULT_METADATA_BOUND+1, None):
            self.plan['result_metadata_bound_bytes'] = value
            with self.subTest(value=value), self.assertRaises(fd.FDRefusal): self.check()
        self.plan['result_metadata_bound_bytes'] = fd.RESULT_METADATA_BOUND
        self.review['result_metadata_bound_bytes'] = 16*2**20
        with self.assertRaises(fd.FDRefusal): self.check()
        self.review.pop('result_metadata_bound_bytes')
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_prior_donorflow_and_reused_original_receipt_cannot_be_relabelled(self):
        self.assertEqual(fd.VERIFICATION_CONTROL,fd.DONORFLOW_CONTROL)
        for role in ('prior_upstream297_plan_pin','prior_upstream297_result_pin','prior_upstream300_plan_pin','prior_upstream300_result_pin','prior_upstream303_plan_pin','prior_upstream303_result_pin','prior_upstream306_plan_pin','prior_upstream306_result_pin','prior_upstream_plan_pin','prior_upstream_result_pin','prior_donorflow_plan_pin','prior_donorflow_result_pin'):
            original=copy.deepcopy(self.plan[role]);self.plan[role]['sha256']='f'*64
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):self.check()
            self.plan[role]=original
        for role in ('upstream297_readback','upstream300_readback','upstream303_readback','upstream306_readback','upstream_readback','donorflow_readback'):
            original=self.plan['support_pins'][role]['sha256']
            self.plan['support_pins'][role]['sha256']='f'*64
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):self.check()
            self.plan['support_pins'][role]['sha256']=original
        self.tools['schema']='A1B2A3_AXIAL_UPSTREAM294_SYSTEMPS_PREDECESSOR_VERIFICATION_TOOLS_V1'
        with self.assertRaises(fd.FDRefusal):self.check()
        self.tools['schema']='A1B2A3_AXIAL_DONORFLOW_PREDECESSOR_VERIFICATION_TOOLS_V1'
        self.plan['predecessor_verification_pin']['path']=str(fd.BUNDLE/'PREDECESSOR_VERIFICATION.json')
        with self.assertRaises(fd.FDRefusal):self.check()

    def test_exact_diagnostic_runtime_preserves_original_binding_and_copies(self):
        before = copy.deepcopy(self.bindings)
        self.assertIs(self.check()[0], self.manifest)
        self.assertEqual(self.bindings, before)

    def test_old_runtime_or_changed_diagnostic_current_identity_refused(self):
        self.plan['fd_stages']['axial']['runtime_pin'] = self.bindings['runtime']['executable_roles']['Dragon']
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['fd_stages']['axial']['runtime_pin'] = copy.deepcopy(self.runtime['Dragon'])
        self.runtime['Dragon']['identity'][-1] += 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_caps_schema_plan_path_and_fd_role_swaps_refused(self):
        original = copy.deepcopy(self.manifest)
        for key in ('schema','path','cpu','roles'):
            self.manifest.clear(); self.manifest.update(copy.deepcopy(original))
            if key == 'schema': self.manifest['schema'] = 'A1B2A3_AXIAL_ALIAS_FD_STAGE_V1'
            elif key == 'path': self.manifest['upstream294_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
            elif key == 'cpu': self.manifest['stage']['cpu_seconds'] = True
            else: self.manifest['stage']['readonly_fd_inputs'][0]['role'] = 'original_plane1_RCON'
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()

    def test_source_review_and_predecessor_actual_closed_tool_required(self):
        for key, bad in (('original_integer_exit_code', True), ('observed_closed', False)):
            old = self.tools[key]; self.tools[key] = bad
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()
            self.tools[key] = old
        self.review['native_started'] = True
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_prior_progress_identity_and_actual_review_closure_required(self):
        saved = copy.deepcopy(self.plan['prior_progress_result_pin'])
        self.plan['prior_progress_result_pin']['sha256'] = 'e'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['prior_progress_result_pin'] = saved
        for role in ('prior_residual_plan_pin', 'prior_residual_result_pin', 'prior_grouped_plan_pin', 'prior_grouped_result_pin'):
            saved = copy.deepcopy(self.plan[role])
            self.plan[role]['sha256'] = 'f'*64
            with self.subTest(role=role), self.assertRaises(fd.FDRefusal): self.check()
            self.plan[role] = saved
        saved = copy.deepcopy(self.plan['support_pins']['residual_readback'])
        self.plan['support_pins']['residual_readback']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['support_pins']['residual_readback'] = saved
        saved = copy.deepcopy(self.plan['support_pins']['grouped_readback'])
        self.plan['support_pins']['grouped_readback']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['support_pins']['grouped_readback'] = saved
        self.reviewtools['actual_tool_returns'][-1]['exit_code'] = 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_changed_initial_copy_and_loader_environment_refused(self):
        self.copied['initial_system.xsm']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.copied['initial_system.xsm']['sha256'] = self.plan['input_pins']['initial_system.xsm']['sha256']
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/unbound.dylib'}), self.assertRaises(fd.FDRefusal): self.check()



class PermissionProbeTests(NoExecution):
    def fake_probe(self, *, sample_error=None, stdout='10240\n', stderr='', code=0,
                   create_error=None, term_timeout=False, absent=True, child_alive=True):
        plan,bindings=policy()
        child=types.SimpleNamespace(pid=23456,returncode=None)
        child.poll=lambda: None if child_alive else 0
        waits=[]
        def wait(timeout):
            waits.append(timeout)
            if term_timeout and len(waits)==1:raise subprocess.TimeoutExpired('harmless',timeout)
            child.returncode=-9 if term_timeout else -15
            return child.returncode
        child.wait=wait
        with tempfile.TemporaryDirectory() as temporary, contextlib.ExitStack() as stack:
            out=Path(temporary).resolve()/'fresh'
            stack.enter_context(mock.patch.object(driver,'OUT',out))
            stack.enter_context(mock.patch.object(driver.pf,'stable_pin',side_effect=lambda p,expected=None,**k:expected or pin(p)))
            create=stack.enter_context(mock.patch.object(driver.subprocess,'Popen',side_effect=create_error,return_value=child))
            sample=stack.enter_context(mock.patch.object(driver.subprocess,'run',side_effect=sample_error,
                return_value=types.SimpleNamespace(returncode=code,stdout=stdout,stderr=stderr)))
            stack.enter_context(mock.patch.object(driver.os,'getpgid',return_value=child.pid))
            kills=stack.enter_context(mock.patch.object(driver.os,'killpg'))
            stack.enter_context(mock.patch.object(driver,'group_absent',return_value=absent))
            try:
                report=driver.rss_permission_preflight(plan,bindings);error=None
            except driver.PermissionPreflightRefusal as exc:
                report=exc.report;error=exc
            self.assertFalse(out.exists())
            if create_error is None:
                self.assertTrue(waits)
                self.assertEqual(create.call_args.kwargs['start_new_session'],True)
                self.assertEqual(kills.call_args_list[0],mock.call(child.pid,signal.SIGTERM))
            else:self.assertFalse(sample.called)
            return report,error,sample,waits,kills.call_args_list

    def test_exact_original_ps_arguments_and_reaped_harmless_child(self):
        report,error,sample,waits,kills=self.fake_probe()
        self.assertIsNone(error)
        self.assertEqual(sample.call_args,mock.call(['/bin/ps','-o','rss=','-p','23456'],capture_output=True,text=True,timeout=2.))
        self.assertEqual(report['owner_pid'],os.getpid())
        self.assertEqual(report['status'],'PASS_SAME_SCOPE_RSS_PREFLIGHT')
        self.assertFalse(report['engineering_native_started'])
        self.assertEqual(waits,[1.])

    def test_permission_and_sample_timeout_fail_closed_and_reap(self):
        for error in (PermissionError(1,'Operation not permitted'),subprocess.TimeoutExpired('/bin/ps',2.)):
            with self.subTest(error=error):
                report,refusal,_,waits,_=self.fake_probe(sample_error=error)
                self.assertIsNotNone(refusal);self.assertTrue(report['cleanup_complete'])
                self.assertEqual(waits,[1.]);self.assertFalse(report['execution_claim_created'])

    def test_child_creation_failure_has_no_ps_or_claim(self):
        report,error,sample,waits,kills=self.fake_probe(create_error=PermissionError('cannot spawn'))
        self.assertIsNotNone(error);self.assertFalse(sample.called)
        self.assertEqual(waits,[]);self.assertEqual(kills,[])
        self.assertNotIn('child_pid',report)

    def test_term_timeout_requires_kill_and_reap_before_pass(self):
        report,error,_,waits,kills=self.fake_probe(term_timeout=True)
        self.assertIsNone(error);self.assertEqual(waits,[1.,1.])
        self.assertEqual(kills,[mock.call(23456,signal.SIGTERM),mock.call(23456,signal.SIGKILL)])
        self.assertEqual(report['child_returncode'],-9)

    def test_unavailable_nonpositive_nonfinite_multiple_or_large_rss_refused(self):
        for text in ('','0\n','nan\n','1024\n2048\n','-1\n',str(512*1024)):
            with self.subTest(text=text):self.assertIsNotNone(self.fake_probe(stdout=text)[1])
        for kwargs in ({'code':1},{'stderr':'permission denied'},{'child_alive':False},{'absent':False}):
            with self.subTest(kwargs=kwargs):self.assertIsNotNone(self.fake_probe(**kwargs)[1])

    def test_permission_failure_precedes_namespace_and_runner_creation(self):
        plan,bindings=policy()
        with tempfile.TemporaryDirectory() as temporary, contextlib.ExitStack() as stack:
            out=Path(temporary).resolve()/'fresh'
            stack.enter_context(mock.patch.object(driver,'OUT',out))
            stack.enter_context(mock.patch.object(driver,'validate_plan',return_value=(plan,bindings)))
            stack.enter_context(mock.patch.object(driver,'source_review',return_value=({},{})))
            stack.enter_context(mock.patch.object(driver,'rss_permission_preflight',side_effect=driver.PermissionPreflightRefusal({'failure':'EPERM'})))
            runner=stack.enter_context(mock.patch.object(driver.guard,'create_runner'))
            with self.assertRaises(driver.PermissionPreflightRefusal):driver.run(pin(driver.PLAN_PATH))
            self.assertFalse(out.exists());runner.assert_not_called()

    def test_probe_record_rejects_wrong_pid_commands_scope_cleanup_and_typed_values(self):
        plan,_=policy();value=probe(plan)
        self.assertIs(fd.validate_probe(value,plan,owner_pid=12345),value)
        for key,replacement in [('owner_pid',True),('owner_pid',98765),('child_pid',True),('rss_kib',True),
            ('sample_returncode',False),('child_returncode',0),('elapsed_seconds',5.),('elapsed_seconds',math.nan),
            ('child_group_absent',False),('cleanup_complete',False),('engineering_native_started',True),
            ('execution_claim_created',True),('same_host_process_scope',False),('failure','bad'),
            ('ps_command',['/bin/ps','aux']),('sample_stdout','1\n2\n')]:
            changed=copy.deepcopy(value);changed[key]=replacement
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.validate_probe(changed,plan,owner_pid=12345)

    def test_claim_binds_same_owner_completed_preflight_and_plan(self):
        plan,_=policy();pp=pin(driver.PLAN_PATH);value=claim(plan,pp)
        self.assertIs(fd.validate_claim(value,pp,plan,parent_pid=12345),value)
        for key,replacement in [('PID',23457),('PID',True),('no_retry',False),('stage_cap_seconds',True),
            ('whole_seconds',301),('started_unix',1.),('schema','old'),('plan_pin',pin('/old/PLAN.json'))]:
            changed=copy.deepcopy(value);changed[key]=replacement
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.validate_claim(changed,pp,plan,parent_pid=12345)

    def test_prepare_verify_have_no_probe_call_and_no_native_extension_cli(self):
        import ast
        tree=ast.parse(Path(driver.__file__).read_text())
        for node in tree.body:
            if isinstance(node,ast.FunctionDef) and node.name in ('prepare','verify','validate_plan','validate_result'):
                self.assertFalse(any(isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and
                    x.func.id=='rss_permission_preflight' for x in ast.walk(node)))
        self.assertEqual(driver.PROBE_POLICY,fd.PROBE_POLICY)
        self.assertEqual(driver.FRESH_BUDGET_BYTES,21*2**27)
        self.assertEqual(driver.pf.CAPS['fresh_bytes'],2**31)

    def test_fresh_paths_reuse_candidate_and_failed_roots_remain_charged(self):
        self.assertIn('-systemps-plan-',str(driver.BUNDLE));self.assertIn('-systemps-test-',str(driver.OUT))
        self.assertEqual(driver.DIAGNOSTIC_RUNTIME,old.driver.DIAGNOSTIC_RUNTIME)
        self.assertEqual(fd.RUNTIME,old.fd.RUNTIME)
        self.assertEqual(driver.SOURCE_FILES['upstream294'],old.driver.SOURCE_FILES['upstream294'])
        self.assertEqual(driver.SOURCE_FILES['runtime_builder'],old.driver.SOURCE_FILES['runtime_builder'])
        fake=types.SimpleNamespace(roots=[Path('/synthetic/root'+str(i)) for i in range(87)],extra_roots=[driver.BUNDLE],external={})
        with mock.patch.object(driver.previous,'resource_contract',return_value=fake),mock.patch.object(driver.pf,'read_json',return_value={}),mock.patch.object(driver,'LiveResources',side_effect=lambda x:x):
            driver.make_resources({}, {'historical_plan':{}},0.)
        self.assertIn(driver.FAILED_CONTROL,fake.all_roots);self.assertIn(driver.FAILED_OUTPUT,fake.all_roots)
        self.assertEqual(fake.all_roots.count(driver.DIAGNOSTIC_RUNTIME),1)

    def test_failed_and_authorization_role_swaps_and_budget_changes_refused(self):
        for role in ('prior_failed294_plan_pin','prior_failed294_result_pin','prior_failed294_claim_pin','additional_attempt_authorization_pin'):
            plan,bindings=policy();plan[role]['path']='/decoy'
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):driver.validate_policy(plan,bindings)
        for value in (True,driver.FRESH_BUDGET_BYTES-1,driver.FRESH_BUDGET_BYTES+1,float(driver.FRESH_BUDGET_BYTES)):
            plan,bindings=policy();plan['fresh_budget_bytes']=value
            with self.subTest(value=value),self.assertRaises(driver.pf.Refusal):driver.validate_policy(plan,bindings)

    def test_failed_original_record_closure_contains_claim_nested_output_and_old_source(self):
        pp=dict(pin(fd.FAILED_CONTROL/'PLAN.json'),sha256=fd.FAILED_PLAN_SHA)
        rp=dict(pin(fd.FAILED_OUTPUT/'RESULT.json'),sha256=fd.FAILED_RESULT_SHA)
        cp=dict(pin(fd.FAILED_OUTPUT/'EXECUTION_CLAIM.json'),sha256=fd.FAILED_CLAIM_SHA)
        source=pin(fd.ROOT/'validation/axial_material/a1b2a3_axial_upstream294.py')
        extra=pin(fd.FAILED_OUTPUT/'context/arbitrary-retained.dat')
        original=dict(source_pins={'driver':source},nested=[extra])
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,
            axial_output_pin=None,failure="PermissionError(1, 'Operation not permitted')",
            upstream294_diagnostic={'event_count':0,'completed_upstream294_blocks':0})
        claim_value=dict(plan_pin=pp,no_retry=True)
        metadata={pp['path']:original,rp['path']:result,cp['path']:claim_value}
        pinmap={x['path']:x for x in (pp,rp,cp,source,extra)}
        verified=[]
        with mock.patch.object(fd.pf,'stable_pin',side_effect=lambda p:pinmap[str(p)]),mock.patch.object(fd,'read_metadata',side_effect=lambda p:metadata[p['path']]),mock.patch.object(fd.pf,'verify_pins',side_effect=lambda p:verified.extend(p)),mock.patch.object(fd.os.path,'lexists',return_value=False):
            got=fd.failed294_evidence()
            self.assertEqual(got[:3],(pp,rp,cp));self.assertEqual({p['path'] for p in verified},set(pinmap))
            result['upstream294_diagnostic']['event_count']=1
            with self.assertRaises(fd.FDRefusal):fd.failed294_evidence()


class SystemPSRealTests(NoExecution):
    def test_actual_root_ps_both_gates_and_unchanged_user_owned_gate(self):
        self.assertEqual(os.stat('/bin/ps').st_uid,0)
        self.assertNotEqual(os.getuid(),0)
        with self.assertRaisesRegex(fd.FDRefusal,'OWNED_REGULAR_FILE_REQUIRED'):
            fd.pins.verify(PS_ACTUAL_PIN)
        fd.verify_support('rss_ps',PS_ACTUAL_PIN)
        fd.check_support('rss_ps',PS_ACTUAL_PIN)
        descriptor=os.open('/bin/ps',os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:fd.check_ps_current(PS_ACTUAL_PIN,descriptor)
        finally:os.close(descriptor)
        for role in ('source','runtime','rss_ps_extra'):
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):fd.verify_support(role,PS_ACTUAL_PIN)
        for key,value in [('path','/bin/ls'),('sha256','0'*64),('size_bytes',True),('identity',[0]*7)]:
            changed=copy.deepcopy(PS_ACTUAL_PIN);changed[key]=value
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.verify_support('rss_ps',changed)

    def test_real_nonroot_copy_symlink_and_writable_policy_refused(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
            p=Path(tmp)/'copy';p.write_bytes(Path('/bin/ps').read_bytes());p.chmod(0o777)
            with self.assertRaises(fd.FDRefusal):fd.require_system_ps_stat(p.stat())
            with self.assertRaises(fd.FDRefusal):fd.verify_ps(driver.pf.stable_pin(p))
            link=Path(tmp)/'link';link.symlink_to('/bin/ps')
            with self.assertRaises(fd.FDRefusal):fd.verify_ps(dict(PS_ACTUAL_PIN,path=str(link)))
        actual=os.stat('/bin/ps')
        for mode in (actual.st_mode|0o020,actual.st_mode|0o002,actual.st_mode&~0o111):
            changed=types.SimpleNamespace(st_uid=0,st_mode=mode,st_nlink=1)
            with self.assertRaises(fd.FDRefusal):fd.require_system_ps_stat(changed)

    def test_only_the_volume_number_of_a_saved_pin_is_updated(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve()/'record';path.write_bytes(b'x')
            now=driver.pf.stable_pin(path)
            self.assertEqual(current_volume({'a':[dict(now,identity=[now['identity'][0]+1,*now['identity'][1:]])]}),{'a':[now]})
            for i in range(1,len(now['identity'])):
                changed=dict(now,identity=list(now['identity']));changed['identity'][0]+=1;changed['identity'][i]+=1
                with self.subTest(field=i):self.assertEqual(current_volume(changed),changed)

    def test_both_failure_chains_are_real_and_ps_has_one_role(self):
        before={p:os.path.lexists(p) for p in (driver.OUT,driver.PLAN_PATH)}
        first,second=saved_failure_chains()
        self.assertEqual(first[1]['sha256'],fd.FAILED_RESULT_SHA)
        self.assertEqual(second[1]['sha256'],fd.PERMISSION_RESULT_SHA)
        for row in (first,second):
            self.assertIn(row[2],list(row[3].values()))
            self.assertNotIn('/bin/ps',[p['path'] for p in row[3].values()])
        self.assertEqual(fd.permission_authorization()['sha256'],fd.AUTHORIZATION_SHA)
        self.assertEqual(before,{p:os.path.lexists(p) for p in before})

    def test_second_lineage_roles_control_and_original_reserves_are_exact(self):
        for role in ('prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin'):
            plan,bindings=policy();plan[role]['sha256']='0'*64
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):driver.validate_policy(plan,bindings)
        for value in (True,float(driver.CONTROL_BOUND),driver.CONTROL_BOUND-1,driver.CONTROL_BOUND+1):
            plan,bindings=policy();plan['control_bound_bytes']=value
            with self.subTest(value=value),self.assertRaises(fd.FDRefusal):driver.validate_policy(plan,bindings)
        self.assertEqual(driver.SOURCE_BOUND,8*2**20)
        self.assertEqual(driver.FRESH_BUDGET_BYTES,21*2**27)
        self.assertEqual(driver.OUTPUT_BOUND,128*2**20)
        fake=types.SimpleNamespace(roots=[Path('/synthetic/'+str(i)) for i in range(87)],extra_roots=[driver.BUNDLE],external={})
        with mock.patch.object(driver.previous,'resource_contract',return_value=fake),mock.patch.object(driver.pf,'read_json',return_value={}),mock.patch.object(driver,'LiveResources',side_effect=lambda x:x):
            driver.make_resources({}, {'historical_plan':{}},0.)
        for p in (driver.FAILED_CONTROL,driver.FAILED_OUTPUT,driver.PERMISSION_CONTROL,driver.PERMISSION_OUTPUT,driver.DIAGNOSTIC_RUNTIME):
            self.assertEqual(fake.all_roots.count(p),1)

    def test_control_bound_real_bytes_including_projected_plan_size(self):
        with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp,mock.patch.object(fd,'BUNDLE',Path(tmp)):
            path=Path(tmp)/'data';path.write_bytes(b'a'*fd.CONTROL_BOUND)
            self.assertEqual(fd.control_bytes(),fd.CONTROL_BOUND)
            with self.assertRaisesRegex(fd.FDRefusal,'TWO_MIB'):fd.control_bytes(1)
            with self.assertRaises(fd.FDRefusal):fd.control_bytes(True)
            with path.open('ab') as stream:stream.write(b'x')
            with self.assertRaisesRegex(fd.FDRefusal,'TWO_MIB'):fd.control_bytes()

    def test_system_contract_matches_reviewed_repair_and_control_gates_exist(self):
        import ast
        package=Path(driver.ROOT)/'validation/axial_material/repairs/upstream294_system_ps'
        reviewed=ast.parse((package/'contract.py').read_text().replace('owned.','pins.'))
        new=ast.parse(Path(fd.__file__).read_text())
        functions={n.name:n for n in new.body if isinstance(n,ast.FunctionDef)}
        for node in reviewed.body:
            if isinstance(node,ast.FunctionDef):self.assertEqual(ast.dump(node),ast.dump(functions[node.name]))
        self.assertIn('verify_support(role, pin)',ast.unparse(functions['validate_stage']))
        self.assertIn('check_support(role, pin)',ast.unparse(functions['launch']))
        host=ast.parse(Path(driver.__file__).read_text())
        for name in ('prepare','validate_plan'):
            node=next(n for n in host.body if isinstance(n,ast.FunctionDef) and n.name==name)
            self.assertIn('control_bytes(',ast.unparse(node))
        live=next(n for n in host.body if isinstance(n,ast.ClassDef) and n.name=='LiveResources')
        for name in ('full','check'):
            node=next(n for n in live.body if isinstance(n,ast.FunctionDef) and n.name==name)
            self.assertIn('control_bytes()',ast.unparse(node))


class RealParentClaimIntegration(unittest.TestCase):
    """Real Python parent/child IDs; synthetic RSS record, never a run admission."""
    def test_real_parent_child_claim_readonly_fd_and_mismatch(self):
        before={p:os.path.lexists(p) for p in (driver.OUT,driver.PLAN_PATH)}
        plan,bindings=policy()
        bindings['environment']['python']=driver.pf.stable_pin(Path(sys.executable).resolve(),allow_tool_hardlink=True)
        plan['rss_preflight_python_pin']=bindings['environment']['python']
        plan['additional_attempt_authorization_pin']=fd.permission_authorization()
        for prefix,row in zip(('prior_failed294','prior_permission'),saved_failure_chains()):
            for kind,value in zip(('plan','result','claim'),row[:3]):plan[prefix+'_'+kind+'_pin']=value
        root=Path('/private/tmp/spot-axial-upstream294-systemps-20261023');root.mkdir(exist_ok=True)
        child_code=r'''
import json,os,resource,subprocess,sys
resource.setrlimit(resource.RLIMIT_CPU,(5,5));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def forbidden(*a,**k):raise AssertionError('no child, Host.run, launcher, or native allowed')
subprocess.Popen=forbidden
for n in ('execve','execv','execvp','execvpe','system','posix_spawn','posix_spawnp','fork'):
 if hasattr(os,n):setattr(os,n,forbidden)
sys.path.insert(0,sys.argv[1])
import a1b2a3_axial_upstream294_systemps_fd as fd
data=fd.read_metadata(json.loads(sys.argv[2]));plan=data['plan'];claim=data['claim']
fd.permission_policy(plan,data['bindings'])
fd.verify_support('rss_ps',plan['support_pins']['rss_ps'])
try:fd.validate_claim(claim,data['plan_pin'],plan,parent_pid=os.getppid())
except fd.FDRefusal as error:
 print(json.dumps({'status':'REFUSED_EXPECTED_PARENT_MISMATCH','reason':str(error),'actual_parent_pid':os.getppid()}));sys.exit(2)
fd.check_support('rss_ps',plan['support_pins']['rss_ps'])
print(json.dumps({'status':'PASS_REAL_PARENT_CLAIM_HELPER_ONLY','actual_parent_pid':os.getppid(),'pid':os.getpid(),'claim_pid':claim['PID'],'rss_record_is_synthetic_fixture':True,'host_run_called':False,'native_started':False}))
'''
        records=[]
        with tempfile.TemporaryDirectory(prefix='parent-claim-',dir=root) as tmp:
            directory=Path(tmp);ppath=directory/'plan-fixture.json';ppath.write_text(json.dumps(plan))
            pp=driver.pf.stable_pin(ppath)
            for bad in (False,True):
                cp=claim(plan,pp,owner=os.getpid()+(10000 if bad else 0))
                path=directory/('wrong-parent.json' if bad else 'actual-parent.json')
                path.write_text(json.dumps(dict(plan=plan,plan_pin=pp,bindings=bindings,claim=cp)))
                argv=[sys.executable,'-B','-c',child_code,str(Path(fd.__file__).parent),json.dumps(driver.pf.stable_pin(path),sort_keys=True)]
                process=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
                try:stdout,stderr=process.communicate(timeout=8)
                except BaseException:
                    os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=2);raise
                record=dict(argv=argv,returncode=process.returncode,stdout=stdout,stderr=stderr)
                records.append(record)
                self.assertEqual(process.returncode,2 if bad else 0);self.assertEqual(stderr,'')
                value=json.loads(stdout);self.assertEqual(value['actual_parent_pid'],os.getpid())
                if not bad:self.assertEqual(value['claim_pid'],os.getpid())
                self.assertTrue(driver.group_absent(process.pid))
        destination=root/('PARENT_INTEGRATION_'+str(os.getpid())+'.json')
        with destination.open('x') as stream:json.dump(dict(records=records,native_started=False,real_parent_check=True,rss_record_is_synthetic_fixture=True),stream,indent=2)
        self.assertEqual(before,{p:os.path.lexists(p) for p in before})


if __name__ == '__main__':
    unittest.main()
