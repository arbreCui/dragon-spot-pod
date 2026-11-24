"""Pure FD admission tests; every process/exec/resource mutation is mocked."""
from __future__ import annotations

from contextlib import ExitStack
import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_gate_execution_fd as m
import test_a1b2a3_prefix_execution_process as probe_fixtures
import a1b2a3_prefix_execution_process as process
import a1b2a3_gate_execution as entry


def pin(path, label='a'):
    return dict(path=str(path), sha256=label*64, size_bytes=1, identity=[1,2,33152,1,1,0,0])


def preparation_probe():
    parent=probe_fixtures.parent_probe()
    parent.update(started_monotonic=900.25,effective_deadline_monotonic=900.60,
        elapsed_seconds=.5,host_elapsed_seconds=.75,argv=[m.PYTHON,'-B','-s','-S','-c',
        process.LIVE_PREFIX+'import time; time.sleep(10)'],cwd=str(m.C),
        log_path=str(m.C/'EXECUTION_PROBE_PARENT_KILL_200.log'))
    watcher=probe_fixtures.watcher_probe()
    watcher.update(started_monotonic=901.,elapsed_seconds=.25,host_elapsed_seconds=1.25)
    return dict(schema='SPOT_PREFIX_COMPOUND_PERMISSION_PREFLIGHT_V1',
        status='PASS_COMPOUND_SAME_HOST_PERMISSION_PREFLIGHT',owner_pid=200,
        shared_host_started_monotonic=900.,elapsed_seconds=1.25,
        native_started=False,transport_started=False,execution_claim_created=False,
        native_role_consumed=False,retry_performed=False,historical_refusal_reclassified=False,
        parent_recovery_probe=parent,parent_recovery_qualification=process._validate_recovery(parent,'readonly_check'),
        watcher_permission_probe=watcher,watcher_permission_qualification=process._validate_watcher_probe(watcher))


def fixture():
    inherited={str(Path(module.__file__).absolute()):pin(Path(module.__file__).absolute())
        for module in (m.shared,m.shared.identity)}
    inherited.update({str(m.FOLDER/('frozen-'+str(i)+'.py')):pin(m.FOLDER/('frozen-'+str(i)+'.py'))
                      for i in range(253-len(inherited))})
    sources=copy.deepcopy(inherited)
    sources.update({str(m.FOLDER/n):pin(m.FOLDER/n) for n in m.SOURCE_NAMES})
    original={str(i):pin('/original/input-'+str(i)+'.bin') for i in range(10)}
    staged={Path(p['path']).name:dict(p,path=str(m.CONTEXT/Path(p['path']).name)) for p in original.values()}
    runtime={'Dragon':pin('/runtime/Dragon'),'lib/libA.dylib':pin('/runtime/lib/libA.dylib')}
    formal_pin=pin(m.FORMAL_C/'PLAN.json.gz');formal_pin['sha256']=m.FORMAL_SHA
    formal=dict(kind='READONLY_HOST',qualification=dict(transport_authorized=False),
        proposed_caps=copy.deepcopy(m.FORMAL_CAPS),intervention=dict(mode=m.MODE),
        evidence=dict(source_pins=inherited,runtime_pins=copy.deepcopy(runtime),
            original_input_pins=copy.deepcopy(original),baseline_log_pin=pin('/original/axial.log'),
            deck_pin=pin('/original/axial.deck'),criteria_sha256=m.CRITERIA_SHA,gate_criteria_sha256=m.GATE_CRITERIA_SHA,
            active_parent_basis=dict(log_pin=pin('/parent/axial.log'))))
    evidence={k:pin(m.C/name) for k,name in dict(tests_pin='EXECUTION_TESTS_CURRENT_03.json.gz',
        tests_tool_pin='EXECUTION_TESTS_CURRENT_03_TOOL_RETURN.json',live_pin='EXECUTION_LIVE_CURRENT.json.gz',
        live_tool_pin='EXECUTION_LIVE_CURRENT_TOOL_RETURN.json',formal_host_pin='CURRENT_HOST_CHECK_01.json.gz',
        formal_host_tool_pin='CURRENT_HOST_CHECK_01_TOOL_RETURN.json').items()}
    resource_auth_pin=pin(m.C/'RESOURCE_AUTHORIZATION.json.gz')
    resource_auth=dict(schema=m.RESOURCE_AUTH_SCHEMA,scope=str(m.C),approved_caps=copy.deepcopy(m.CAPS),
        unchanged_limits=copy.deepcopy(m.LIMITS),user_statement='fixture preparation-only active resources',transport_authorized=False)
    plan=dict(schema=m.SCHEMA,mode=m.MODE,preparation_preflight_pin=pin(m.C/'PREPARATION_PREFLIGHT.json.gz'),
        control_capacity_contract=copy.deepcopy(m.CONTROL_CAPACITY_CONTRACT),resource_authorization_pin=resource_auth_pin,
        formal_plan_pin=formal_pin,limits=copy.deepcopy(m.LIMITS),caps=copy.deepcopy(m.CAPS),
        source_pins=sources,python_pin=pin(m.PYTHON),ps_pin=pin('/bin/ps'),
        runtime_pin=copy.deepcopy(runtime['Dragon']),runtime_library_pins={k:copy.deepcopy(p) for k,p in runtime.items() if k.startswith('lib/')},
        input_pins=original,staged_input_pins=staged,deck_pin=pin(m.CONTEXT/'axial.deck'),
        context_path=str(m.CONTEXT),output_path=str(m.OUT),control_path=str(m.C),
        claim_path=str(m.C/'EXECUTION_CLAIM.json'),fd_receipt_path=str(m.C/'EXECUTION_FD_BEFORE_EXEC.json'),
        run_invocation_path=str(m.C/'EXECUTION_RUN_INVOCATION.json'),authorization_path=str(m.C/'EXECUTION_AUTHORIZATION.json.gz'),
        criteria_sha256=m.CRITERIA_SHA,gate_criteria_sha256=m.GATE_CRITERIA_SHA,
        parent_log_pin=pin('/parent/axial.log'),baseline_log_pin=pin('/original/axial.log'),evidence=evidence,
        transport_authorized_by_plan=False,execution_authorization_separate=True)
    plan_pin=pin(m.C/'EXECUTION_PLAN.json.gz');auth_pin=pin(plan['authorization_path'])
    auth=dict(schema=m.AUTH_SCHEMA,scope=str(m.C),plan_pin=copy.deepcopy(plan_pin),
        limits=copy.deepcopy(m.LIMITS),caps=copy.deepcopy(m.CAPS),user_statement='fixture one-shot transport',
        bounded_transport_authorized=True,long_transport_authorized=False)
    claim=dict(schema=m.CLAIM_SCHEMA,plan_pin=copy.deepcopy(plan_pin),authorization_pin=copy.deepcopy(auth_pin),
        live_admission_pin=pin(m.C/'EXECUTION_LIVE_ADMISSION.json.gz'),
        control_capacity_pin=pin(m.C/'EXECUTION_CONTROL_RESERVATION.json.gz'),
        owner_pid=10001,owner_started=1000.,created_monotonic=1001.,native_attempts_allowed=1,retries=0)
    claim_pin=pin(m.C/'EXECUTION_CLAIM.json')
    report=dict(schema='A1B2A3_GATE_EXECUTION_RESOURCE_AUDIT_V1',phase='staged-inputs',
        proposed_caps=copy.deepcopy(m.CAPS),root_paths=['/accounted/root-'+str(i) for i in range(215)],
        new_source_pins=sources,values={},source_closure_sha256='a'*64,budget_blocks=[],
        gates={k:True for k in ('fresh','source','history','free','output','control')},
        policy=dict(charged_root_count=215,inherited_root_count=213,fresh_cap_bytes=m.CAPS['fresh_bytes'],
            source_cap_bytes=m.CAPS['source_bytes'],execution_added_output_reserve_bytes=0,
            control_bytes=m.LIMITS['control_bytes'],final_receipt_reserve_bytes=m.FINAL_RECEIPT_RESERVE_BYTES,
            backup_reserve_bytes=m.CONTROL_CAPACITY_CONTRACT['backup_bytes']))
    admission=dict(status='PASS_EXECUTION_ADMISSION',execution_admitted=True,transport_authorized=True,
        transport_started=False,owner_started=1000.,plan_pin=copy.deepcopy(plan_pin),
        authorization_pin=copy.deepcopy(auth_pin),source_pins=sources,resources=report)
    reservation=dict(schema=m.CONTROL_RESERVATION_SCHEMA,plan_pin=copy.deepcopy(plan_pin),source_pins=sources,
        capacity_contract=copy.deepcopy(m.CONTROL_CAPACITY_CONTRACT),phase='before-claim',control_bytes=100,
        remaining_bytes=m.LIMITS['control_bytes']-100,required_remaining_bytes=576*2**10)
    preflight=dict(status='PASS_GATE_PREPARATION_PREFLIGHT',mode=m.MODE,owner_started=900.,
        formal_plan_pin=copy.deepcopy(formal_pin),source_pins=copy.deepcopy(sources),
        permission_probe=preparation_probe(),transport_started=False,
        budget=dict(shared_owner_started=900.,elapsed_seconds=2.,peak_rss_bytes=100*2**20,
            host_seconds=300,work_seconds=290,rss_bytes=512*2**20,threads=1))
    docs={resource_auth_pin['path']:resource_auth,plan_pin['path']:plan,
        claim_pin['path']:claim,auth_pin['path']:auth,claim['live_admission_pin']['path']:admission,
        claim['control_capacity_pin']['path']:reservation,formal_pin['path']:formal,
        plan['preparation_preflight_pin']['path']:preflight,
        evidence['tests_pin']['path']:dict(status='PASS',source_pins=sources,failures=0,errors=0,skipped=0,tests=10),
        evidence['live_pin']['path']:dict(status='PASS_LIVE_NONTRANSPORT_PREFLIGHT',source_pins=sources,transport_started=False,probes={}),
        evidence['formal_host_pin']['path']:dict(status='PASS_CURRENT_GATE_READONLY_HOST_V1',
            formal_plan_pin=formal_pin,mode=m.MODE,source_pins=sources,read_only_host_admitted=True,readonly=True,
            runtime_dependency_files=2199,original_sources=253,current_sources=261,formal_original_sources=253,
            initialization_started=False,compiler_started=False,transport_authorized=False,transport_started=False,execution_admitted=False)}
    for tool,rep in (('tests_tool_pin','tests_pin'),('live_tool_pin','live_pin'),('formal_host_tool_pin','formal_host_pin')):
        docs[evidence[tool]['path']]=dict(calls=[dict(exit_code=0,output=json.dumps(dict(report_pin=evidence[rep])))])
    return SimpleNamespace(plan=plan,plan_pin=plan_pin,auth=auth,auth_pin=auth_pin,claim=claim,claim_pin=claim_pin,
        formal=formal,admission=admission,docs=docs,preflight=preflight,
        resource_auth=resource_auth,resource_auth_pin=resource_auth_pin,reservation=reservation)


class NoNativeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.f = fixture()
        self.native = {}
        for name in ('execve', 'execv', 'execl', 'system', 'kill', 'killpg', 'fork', 'posix_spawn'):
            if hasattr(os, name):
                self.native[name] = self.stack.enter_context(patch.object(os, name,
                    side_effect=AssertionError('unexpected native/process operation '+name)))
        for name in ('Popen', 'run', 'call', 'check_call', 'check_output'):
            self.stack.enter_context(patch.object(subprocess, name,
                side_effect=AssertionError('unexpected subprocess '+name)))
        for name in ('signal', 'setitimer', 'alarm', 'raise_signal', 'pthread_kill'):
            if hasattr(signal, name):
                self.stack.enter_context(patch.object(signal, name,
                    side_effect=AssertionError('unexpected signal '+name)))
        self.stdin = self.stack.enter_context(patch.object(m.shared, 'connect_stdin'))
        self.publish = self.stack.enter_context(patch.object(m.shared, 'publish_receipt'))
        self.rlimit = self.stack.enter_context(patch.object(m.resource, 'setrlimit'))
        self.stack.enter_context(patch.object(m.shared,'directory'))
        self.stack.enter_context(patch.object(m,'output_tree_bytes',return_value=36525640))
        self.stack.enter_context(patch.object(m, 'ATTEMPTED', False))
        budget = globals().get('_BUDGET')
        if budget:
            budget.check()

    def tearDown(self):
        budget = globals().get('_BUDGET')
        if budget:
            # Monotonic clock may be mocked; check after local mocks close.
            self.stack.close()
            budget.check()

    def reject_shape(self, change):
        value = copy.deepcopy(self.f.plan)
        change(value)
        with self.assertRaises((m.shared.Refusal, TypeError, KeyError)):
            m.validate_shape(value)

    def rejection(self, function, values):
        for value in values:
            with self.subTest(value=value), self.assertRaises((m.shared.Refusal, TypeError, KeyError)):
                function(value)


class ShapeTests(NoNativeTests):
    def test_complete_readonly_preparation_shape(self):
        m.validate_shape(self.f.plan)
        self.assertFalse(self.f.plan['transport_authorized_by_plan'])
        self.assertTrue(self.f.plan['execution_authorization_separate'])

    def test_missing_extra_and_legacy_schema_refused(self):
        for key in m.PLAN_KEYS:
            self.reject_shape(lambda p, key=key:p.pop(key))
        self.reject_shape(lambda p:p.update(unexpected=True))
        self.reject_shape(lambda p:p.update(schema='old'))

    def test_all_resource_fields_are_exact_and_boolean_is_not_integer(self):
        for group in ('limits', 'caps'):
            for key in self.f.plan[group]:
                self.reject_shape(lambda p, group=group, key=key:p[group].__setitem__(key, p[group][key]+1))
        self.reject_shape(lambda p:p['limits'].__setitem__('threads', True))

    def test_preparation_cannot_grant_transport_authority(self):
        for key, value in (('transport_authorized_by_plan',True), ('transport_authorized_by_plan',0),
                           ('execution_authorization_separate',False), ('execution_authorization_separate',1)):
            self.reject_shape(lambda p, key=key, value=value:p.__setitem__(key,value))

    def test_every_fixed_path_and_frozen_policy_is_checked(self):
        for key in ('context_path','output_path','control_path','claim_path','fd_receipt_path',
                    'run_invocation_path','authorization_path','criteria_sha256','gate_criteria_sha256'):
            self.reject_shape(lambda p, key=key:p.__setitem__(key,'wrong'))
        for key in ('path','sha256'):
            self.reject_shape(lambda p, key=key:p['formal_plan_pin'].__setitem__(key,'wrong'))

    def test_all_eight_sources_and_exact_evidence_set_required(self):
        for name in m.SOURCE_NAMES:
            self.reject_shape(lambda p, name=name:p['source_pins'].pop(str(m.FOLDER/name)))
        for key in m.EVIDENCE_KEYS:
            self.reject_shape(lambda p, key=key:p['evidence'].pop(key))
        self.reject_shape(lambda p:p['evidence'].update(extra={}))


class AuthorizationTests(NoNativeTests):
    def test_explicit_new_one_shot_authorization(self):
        m.validate_authorization(self.f.auth, self.f.plan_pin)

    def test_exact_auth_schema_scope_pin_and_limits_required(self):
        changes = [lambda a, key=key:a.pop(key) for key in m.AUTH_KEYS]
        changes += [lambda a:a.update(extra=True), lambda a:a.update(schema='old'),
            lambda a:a.update(scope='/different'), lambda a:a['plan_pin'].update(sha256='b'*64),
            lambda a:a['caps'].update(source_bytes=1), lambda a:a['limits'].update(native_seconds=21)]
        for change in changes:
            value = copy.deepcopy(self.f.auth)
            change(value)
            with self.assertRaises((m.shared.Refusal, TypeError, KeyError)):
                m.validate_authorization(value,self.f.plan_pin)

    def test_readonly_blank_or_long_transport_authorization_refused(self):
        for key, value in (('user_statement',' '), ('user_statement',True),
                           ('bounded_transport_authorized',False), ('bounded_transport_authorized',1),
                           ('long_transport_authorized',True), ('long_transport_authorized',0)):
            auth = copy.deepcopy(self.f.auth)
            auth[key] = value
            with self.subTest(key=key,value=value), self.assertRaises(m.shared.Refusal):
                m.validate_authorization(auth,self.f.plan_pin)

    def test_terminal_chain_requires_pending_calls_then_one_closed_result(self):
        report = pin('/report')
        closed = dict(exit_code=0, output=json.dumps(dict(report_pin=report)))
        m.closed_tool(dict(calls=[dict(session_id=123,output='still running'),closed]),report)
        for row in ({}, dict(session_id=True), dict(exit_code=0,output='old completed'),
                    dict(session_id=123,exit_code=1,output='old failure')):
            with self.subTest(row=row), self.assertRaises(m.shared.Refusal):
                m.closed_tool(dict(calls=[row,closed]),report)


class ClaimTests(NoNativeTests):
    def valid(self, claim=None, **kwargs):
        return m.validate_claim(self.f.claim if claim is None else claim,self.f.plan_pin,self.f.auth_pin,
            owner_pid=kwargs.get('owner_pid',10001),now=kwargs.get('now',1002.))

    def test_same_plan_authorization_owner_and_clock(self):
        self.valid()

    def test_missing_extra_old_pin_or_old_authorization_rejected(self):
        changes = [lambda c, key=key:c.pop(key) for key in m.CLAIM_KEYS]
        changes += [lambda c:c.update(extra=0), lambda c:c.update(schema='old'),
            lambda c:c['plan_pin'].update(sha256='b'*64),
            lambda c:c['authorization_pin'].update(sha256='b'*64)]
        for change in changes:
            claim = copy.deepcopy(self.f.claim)
            change(claim)
            with self.assertRaises((m.shared.Refusal, TypeError, KeyError)):
                self.valid(claim)

    def test_wrong_owner_boolean_attempts_and_retries_rejected(self):
        for key, value in (('owner_pid',True), ('owner_pid',1), ('owner_pid',10002),
                           ('native_attempts_allowed',True), ('native_attempts_allowed',2),
                           ('retries',False), ('retries',1)):
            claim = copy.deepcopy(self.f.claim)
            claim[key] = value
            with self.subTest(key=key,value=value), self.assertRaises(m.shared.Refusal):
                self.valid(claim)

    def test_live_admission_pin_must_be_the_same_host_path(self):
        for value in (None,{},pin('/different/admission.json.gz')):
            claim = copy.deepcopy(self.f.claim)
            claim['live_admission_pin'] = value
            with self.subTest(value=value), self.assertRaises(m.shared.Refusal):
                self.valid(claim)

    def test_clock_finiteness_order_and_full_native_reserve(self):
        for key, value in (('owner_started',0.), ('owner_started',True), ('owner_started',float('nan')),
                           ('created_monotonic',float('inf')), ('created_monotonic',999.),
                           ('created_monotonic',1003.)):
            claim = copy.deepcopy(self.f.claim)
            claim[key] = value
            with self.subTest(key=key,value=value), self.assertRaises(m.shared.Refusal):
                self.valid(claim)
        for now in (1278.,float('inf'),float('nan'),True):
            with self.subTest(now=now), self.assertRaises(m.shared.Refusal):
                self.valid(now=now)
        self.valid(now=1277.999)


class StageTests(NoNativeTests):
    def stage(self, plan=None, files=None):
        plan = self.f.plan if plan is None else plan
        expected = [Path(p['path']) for p in plan['staged_input_pins'].values()] + [Path(plan['deck_pin']['path'])]
        with patch.object(Path,'iterdir',return_value=iter(expected if files is None else files)), patch.object(m,'verify') as verify:
            m.verify_stage(plan,lambda:None)
            return verify

    def test_exact_ten_saved_inputs_and_deck_are_verified(self):
        self.assertEqual(self.stage().call_count,21)

    def test_missing_original_or_staged_input_refused(self):
        for key in ('input_pins','staged_input_pins'):
            plan = copy.deepcopy(self.f.plan)
            plan[key].pop(next(iter(plan[key])))
            with self.assertRaises(m.shared.Refusal):
                self.stage(plan)

    def test_duplicate_original_basename_refused(self):
        plan = copy.deepcopy(self.f.plan)
        plan['input_pins']['1']['path'] = '/another/input-0.bin'
        with self.assertRaises(m.shared.Refusal):
            self.stage(plan)

    def test_stage_path_hash_size_or_deck_mismatch_refused(self):
        for key, value in (('path','/elsewhere/input-0.bin'), ('sha256','b'*64), ('size_bytes',2)):
            plan = copy.deepcopy(self.f.plan)
            plan['staged_input_pins']['input-0.bin'][key] = value
            with self.subTest(key=key), self.assertRaises(m.shared.Refusal):
                self.stage(plan)
        plan = copy.deepcopy(self.f.plan)
        plan['deck_pin']['path'] = '/elsewhere/axial.deck'
        with self.assertRaises(m.shared.Refusal):
            self.stage(plan)

    def test_missing_or_extra_context_file_refused(self):
        files = [Path(p['path']) for p in self.f.plan['staged_input_pins'].values()] + [Path(self.f.plan['deck_pin']['path'])]
        for changed in (files[:-1], files+[m.CONTEXT/'unexpected']):
            with self.assertRaises(m.shared.Refusal):
                self.stage(files=changed)


class ValidationTests(NoNativeTests):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.object(m,'load',side_effect=lambda p, *args, **kw:self.f.docs[p['path']]))
        self.verify = self.stack.enter_context(patch.object(m,'verify'))
        self.stack.enter_context(patch.object(m.shared,'interpreter'))
        self.stack.enter_context(patch.object(m.shared,'directory'))
        self.stack.enter_context(patch.object(m.shared,'tool_contract'))
        self.stage_mock = self.stack.enter_context(patch.object(m,'verify_stage'))
        self.stack.enter_context(patch.object(m,'control_tree_bytes',return_value=100))
        self.stack.enter_context(patch.dict(os.environ,m.environment(),clear=True))
        for name, value in (('getpid',10002), ('getpgrp',10002), ('getppid',10001), ('getcwd',str(m.CONTEXT))):
            self.stack.enter_context(patch.object(m.os,name,return_value=value))
        self.stack.enter_context(patch.object(m.os.path,'lexists',return_value=False))
        self.stack.enter_context(patch.object(m.time,'monotonic',return_value=1002.))
        self.stack.enter_context(patch.object(Path,'stat',return_value=SimpleNamespace(st_mode=0o700)))

    def validate(self):
        return m.validate(self.f.plan_pin,self.f.claim_pin)

    def test_complete_fixture_passes_without_starting_any_process(self):
        plan, claim, auth_pin, checked = self.validate()
        self.assertEqual(plan,self.f.plan)
        self.assertEqual(claim,self.f.claim)
        self.assertEqual(auth_pin,self.f.auth_pin)
        self.assertGreaterEqual(len(checked),40)
        self.stdin.assert_not_called()
        self.publish.assert_not_called()

    def test_missing_explicit_authorization_fails_before_stage_or_stdin(self):
        self.f.docs.pop(self.f.auth_pin['path'])
        with self.assertRaises(KeyError):
            self.validate()
        self.stage_mock.assert_not_called()
        self.stdin.assert_not_called()

    def test_readonly_authorization_cannot_reach_launch_mutations(self):
        self.f.auth['bounded_transport_authorized'] = False
        with self.assertRaises(m.shared.Refusal):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.assertTrue(m.ATTEMPTED)
        self.stdin.assert_not_called()
        self.publish.assert_not_called()
        self.rlimit.assert_not_called()
        self.native['execve'].assert_not_called()

    def test_isolation_existing_receipt_and_environment_rejections(self):
        for name, value in (('getpgrp',10001), ('getcwd','/wrong')):
            with patch.object(m.os,name,return_value=value), self.assertRaises(m.shared.Refusal):
                self.validate()
        with patch.object(m.os.path,'lexists',return_value=True), self.assertRaises(m.shared.Refusal):
            self.validate()
        with patch.dict(os.environ,{'OMP_NUM_THREADS':'2'}), self.assertRaises(m.shared.Refusal):
            self.validate()

    def test_source_map_missing_helper_or_current_source_mismatch_refused(self):
        path = next(iter(self.f.plan['source_pins']))
        self.f.plan['source_pins'][path]['path'] = '/other'
        with self.assertRaises(m.shared.Refusal):
            self.validate()
        self.f.plan['source_pins'][path]['path'] = path
        self.f.plan['source_pins'].pop(str(Path(m.shared.identity.__file__).absolute()))
        with self.assertRaises(m.shared.Refusal):
            self.validate()

    def test_runtime_library_and_original_input_drift_refused(self):
        for key in ('runtime_pin','baseline_log_pin','deck_pin'):
            plan = copy.deepcopy(self.f.plan)
            self.f.plan[key] = copy.deepcopy(self.f.plan[key])
            self.f.plan[key]['sha256'] = 'b'*64
            with self.subTest(key=key), self.assertRaises(m.shared.Refusal):
                self.validate()
            self.f.plan[key] = plan[key]
        self.f.plan['runtime_library_pins'] = {}
        with self.assertRaises(m.shared.Refusal):
            self.validate()

    def test_nonzero_running_boolean_or_wrong_report_terminal_refused(self):
        key = self.f.plan['evidence']['tests_tool_pin']['path']
        for row in (dict(exit_code=1,output='{}'),dict(exit_code=0,session_id=3,output='{}'),
                    dict(exit_code=False,output='{}'),dict(exit_code=0,output='{}')):
            self.f.docs[key] = dict(calls=[row])
            with self.subTest(row=row), self.assertRaises((m.shared.Refusal,KeyError)):
                self.validate()

    def test_prior_failed_terminal_cannot_be_hidden_by_later_pass(self):
        key = self.f.plan['evidence']['tests_tool_pin']['path']
        self.f.docs[key]['calls'].insert(0,dict(exit_code=1,output='failed before final success'))
        with self.assertRaises(m.shared.Refusal):
            self.validate()

    def test_nonmatching_test_source_and_skipped_test_are_refused(self):
        tests = self.f.docs[self.f.plan['evidence']['tests_pin']['path']]
        for key, value in (('status','FAIL'), ('failures',1), ('errors',1), ('skipped',1),
                           ('tests',0), ('tests',True), ('source_pins',{})):
            original = tests[key]
            tests[key] = value
            with self.subTest(key=key), self.assertRaises(m.shared.Refusal):
                self.validate()
            tests[key] = original

    def test_live_transport_or_wrong_host_plan_rejected(self):
        live = self.f.docs[self.f.plan['evidence']['live_pin']['path']]
        live['transport_started'] = True
        with self.assertRaises(m.shared.Refusal):
            self.validate()
        live['transport_started'] = False
        host = self.f.docs[self.f.plan['evidence']['formal_host_pin']['path']]
        host['formal_plan_pin'] = {}
        with self.assertRaises(m.shared.Refusal):
            self.validate()

    def test_execution_admission_state_same_clock_pins_and_sources_required(self):
        for key,value in (('status','PASS_READONLY_EXECUTION_READINESS'), ('execution_admitted',False),
                          ('transport_authorized',False), ('transport_started',True),
                          ('owner_started',999.), ('plan_pin',{}), ('authorization_pin',{}), ('source_pins',{})):
            previous = self.f.admission[key]
            self.f.admission[key] = value
            with self.subTest(key=key), self.assertRaises(m.shared.Refusal):
                self.validate()
            self.f.admission[key] = previous

    def test_persistent_preparation_proof_is_verified_without_new_processes(self):
        self.assertIs(m.verify_preparation_preflight(self.f.plan),self.f.preflight)
        self.validate()
        self.assertLess(self.f.preflight['owner_started'],self.f.claim['owner_started'])
        self.publish.assert_not_called();self.native['execve'].assert_not_called()

    def test_missing_preparation_pin_or_historical_fields_are_refused(self):
        self.reject_shape(lambda p:p.pop('preparation_preflight_pin'))
        self.reject_shape(lambda p:p.update(previous_execution_plan_pin=pin('/historical/PLAN.json.gz')))
        self.f.docs.pop(self.f.plan['preparation_preflight_pin']['path'])
        with self.assertRaises(KeyError):self.validate()
        self.stage_mock.assert_not_called()

    def test_preparation_identity_flags_and_exact_fields_are_required(self):
        for key,value in (('status','PASS'),('mode','first-forward-prefix'),('owner_started',True),
                          ('formal_plan_pin',{}),('source_pins',{}),('transport_started',True)):
            old=self.f.preflight[key];self.f.preflight[key]=value
            with self.subTest(key=key),self.assertRaises(m.shared.Refusal):self.validate()
            self.f.preflight[key]=old
        self.f.preflight['unbound_field']=True
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_preparation_budget_and_probe_clock_cannot_be_relaxed(self):
        budget=self.f.preflight['budget']
        for key,value in (('shared_owner_started',899.),('elapsed_seconds',290.),
                          ('elapsed_seconds',float('nan')),('elapsed_seconds',1.),
                          ('peak_rss_bytes',512*2**20),('peak_rss_bytes',True),
                          ('rss_bytes',513*2**20),('threads',True),('host_seconds',301),('work_seconds',291)):
            old=budget[key];budget[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(m.shared.Refusal):self.validate()
            budget[key]=old
        self.f.preflight['permission_probe']['shared_host_started_monotonic']=899.
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_preparation_raw_recovery_must_be_true_not_only_pass_status(self):
        report=self.f.preflight['permission_probe']
        report['watcher_permission_probe']['watcher_receipt']['signal_sent']=False
        original=copy.deepcopy(report)
        with self.assertRaises(m.shared.Refusal) as caught:self.validate()
        self.assertIsInstance(caught.exception.__cause__,process.Refusal)
        self.assertEqual(str(caught.exception),str(caught.exception.__cause__))
        self.assertEqual(report,original)
        self.stage_mock.assert_not_called();self.native['execve'].assert_not_called()

    def test_preparation_cannot_finish_after_the_execution_owner_started(self):
        self.f.claim['owner_started']=901.
        self.f.admission['owner_started']=901.
        with self.assertRaisesRegex(m.shared.Refusal,'preparation must precede'):self.validate()

    def test_admission_failed_empty_or_blocked_resource_gates_rejected(self):
        resources = self.f.admission['resources']
        for value in ({},dict(resources['gates'],fresh=False)):
            previous = resources['gates']
            resources['gates'] = value
            with self.subTest(value=value), self.assertRaises(m.shared.Refusal):
                self.validate()
            resources['gates'] = previous
        resources['budget_blocks'] = ['fresh']
        with self.assertRaises(m.shared.Refusal):
            self.validate()

    def test_admission_all_six_resource_gates_must_be_exact_booleans(self):
        resources = self.f.admission['resources']
        for value in ({'fresh':True}, {'other':True},
                      dict(resources['gates'],fresh=1), dict(resources['gates'],source='true')):
            previous = resources['gates']
            resources['gates'] = value
            with self.subTest(value=value), self.assertRaises(m.shared.Refusal):
                self.validate()
            resources['gates'] = previous

    def test_admission_resource_schema_phase_and_sources_are_bound(self):
        resources = self.f.admission['resources']
        for key,value in (('schema','old'), ('phase','before-output'), ('new_source_pins',{})):
            previous = resources[key]
            resources[key] = value
            with self.subTest(key=key), self.assertRaises(m.shared.Refusal):
                self.validate()
            resources[key] = previous


    def test_new_compiled_mode_and_resource_authorization_scope_are_exact(self):
        self.reject_shape(lambda p:p.update(mode='hold-prefix'))
        self.reject_shape(lambda p:p['resource_authorization_pin'].update(path='/old/RESOURCE_AUTHORIZATION.json.gz'))
        self.reject_shape(lambda p:p['evidence']['formal_host_pin'].update(path='/old/READONLY_HOST_CHECK.json.gz'))
        for key,value in (('scope','/old'),('schema','old'),('transport_authorized',True),
                           ('approved_caps',m.FORMAL_CAPS),('user_statement',' ')):
            auth=copy.deepcopy(self.f.resource_auth);auth[key]=value
            with self.subTest(key=key),self.assertRaises(m.shared.Refusal):m.validate_resource_authorization(auth)

    def test_resource_and_transport_authorizations_are_not_interchangeable(self):
        m.validate_resource_authorization(self.f.resource_auth)
        with self.assertRaises(m.shared.Refusal):m.validate_authorization(self.f.resource_auth,self.f.plan_pin)
        with self.assertRaises(m.shared.Refusal):m.validate_resource_authorization(self.f.auth)
        self.f.docs.pop(self.f.resource_auth_pin['path'])
        with self.assertRaises(KeyError):self.validate()
        self.stdin.assert_not_called();self.native['execve'].assert_not_called()

    def test_old_formal_caps_remain_distinct_from_new_preparation_caps(self):
        self.validate()
        self.assertEqual(self.f.formal['proposed_caps']['source_bytes'],430*2**20)
        self.assertEqual(self.f.plan['caps']['source_bytes'],436*2**20)
        self.f.formal['proposed_caps']=copy.deepcopy(m.CAPS)
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_exact_old_source_closure_refuses_original_formal_pin_drift(self):
        path=next(iter(self.f.formal['evidence']['source_pins']))
        self.f.formal['evidence']['source_pins'][path]['sha256']='b'*64
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_exact_source_closure_cannot_hide_an_additional_source(self):
        self.f.plan['source_pins']['/unaccounted/source.py']=pin('/unaccounted/source.py')
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_staged_inputs_is_the_only_pre_native_resource_phase(self):
        self.assertEqual(self.f.admission['resources']['phase'],'staged-inputs')
        self.validate()
        for phase in ('before-output','output-present'):
            self.f.admission['resources']['phase']=phase
            with self.subTest(phase=phase),self.assertRaises(m.shared.Refusal):self.validate()

    def test_new_resource_roots_policy_and_cap_cannot_fall_back_to_old_scope(self):
        report=self.f.admission['resources']
        changes=(('charged_root_count',195),('inherited_root_count',193),
                 ('execution_added_output_reserve_bytes',128*2**20),('source_cap_bytes',430*2**20))
        for key,value in changes:
            old=report['policy'][key];report['policy'][key]=value
            with self.subTest(key=key),self.assertRaises(m.shared.Refusal):self.validate()
            report['policy'][key]=old
        report['root_paths'][-1]=report['root_paths'][0]
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_current_host_mode_counts_and_readonly_flags_are_exact(self):
        host=self.f.docs[self.f.plan['evidence']['formal_host_pin']['path']]
        for key,value in (('status','PASS_READONLY_HOST_ADMISSION'),('mode','hold-prefix'),('readonly',False),
                          ('runtime_dependency_files',2484),('original_sources',217),('current_sources',218),
                          ('compiler_started',True),('initialization_started',True)):
            old=host[key];host[key]=value
            with self.subTest(key=key),self.assertRaises(m.shared.Refusal):self.validate()
            host[key]=old

    def entry_reports(self,*,authorized=True):
        # Run both actual entry serializers, not a second handwritten copy of
        # the FD schema. Only I/O/scientific identity boundaries are mocked.
        f=self.f;basis=dict(plan=f.formal,evidence_pins=dict(readonly_plan=f.plan['formal_plan_pin']))
        allpins={p['path']:p for p in (f.plan_pin,f.auth_pin,f.resource_auth_pin,*f.plan['evidence'].values())}
        def measured(check,phase):
            self.assertEqual(phase,'staged-inputs')
            return f.admission['resources']
        with ExitStack() as stack:
            stack.enter_context(patch.object(entry,'recheck_formal',return_value=basis))
            stack.enter_context(patch.object(entry.accounting,'frozen_basis',return_value=(basis,{})))
            stack.enter_context(patch.object(entry,'sources',return_value=f.plan['source_pins']))
            stack.enter_context(patch.object(entry,'full_resources',side_effect=measured))
            stack.enter_context(patch.object(entry,'proposal_resources',side_effect=measured))
            stack.enter_context(patch.object(entry,'load',side_effect=lambda p,*a,**kw:f.docs[p['path']]))
            stack.enter_context(patch.object(entry,'pin',side_effect=lambda path,*a:allpins[str(path)]))
            stack.enter_context(patch.object(entry,'verify'))
            stack.enter_context(patch.object(entry,'tree_bytes',return_value=100))
            stack.enter_context(patch.object(entry,'validate_live'))
            stack.enter_context(patch.object(entry,'test_evidence',return_value=(
                f.plan['evidence']['tests_pin'],f.plan['evidence']['tests_tool_pin'])))
            stack.enter_context(patch.object(Path,'exists',return_value=True))
            stack.enter_context(patch.object(Path,'iterdir',return_value=iter([m.CONTEXT])))
            check=SimpleNamespace(started=1000.)
            host=entry.current_host(check)
            f.docs[f.plan['evidence']['formal_host_pin']['path']]=host
            admission=entry.check_plan(f.plan_pin,check,require_authorization=authorized)
        f.docs[f.claim['live_admission_pin']['path']]=admission
        return host,admission

    def test_actual_entry_current_host_and_authorized_check_pass_fd_validation(self):
        host,admission=self.entry_reports()
        self.assertEqual(host['status'],'PASS_CURRENT_GATE_READONLY_HOST_V1')
        self.assertNotIn('resources',host)
        self.assertEqual(host['resource_summary']['root_count'],215)
        self.assertEqual(host['resource_summary']['source_count'],261)
        self.assertEqual(admission['resources']['phase'],'staged-inputs')
        self.validate()
        self.native['execve'].assert_not_called();self.publish.assert_not_called()

    def test_actual_entry_readonly_check_cannot_be_promoted_to_execution(self):
        _,admission=self.entry_reports(authorized=False)
        self.assertFalse(admission['transport_authorized'])
        self.assertIsNone(admission['authorization_pin'])
        with self.assertRaises(m.shared.Refusal):self.validate()

    def test_actual_entry_host_output_drift_fails_fd_before_native(self):
        host,_=self.entry_reports();host['readonly']=False
        with self.assertRaises(m.shared.Refusal):self.validate()
        self.stdin.assert_not_called();self.publish.assert_not_called();self.native['execve'].assert_not_called()


class CapacityTests(NoNativeTests):
    def assess(self,value=None,actual=100):
        with patch.object(m,'control_tree_bytes',return_value=actual):
            return m.validate_control_reservation(self.f.reservation if value is None else value,
                self.f.plan,self.f.plan_pin)

    def test_complete_before_claim_reservation_accepts_exact_minimum(self):
        self.assertEqual(self.assess(),100)
        value=copy.deepcopy(self.f.reservation)
        value.update(control_bytes=m.LIMITS['control_bytes']-576*2**10,remaining_bytes=576*2**10)
        self.assertEqual(self.assess(value,actual=value['control_bytes']),value['control_bytes'])

    def test_free_immediate_receipt_space_without_full_closeout_is_refused(self):
        value=copy.deepcopy(self.f.reservation)
        value.update(control_bytes=m.LIMITS['control_bytes']-65*2**10,remaining_bytes=65*2**10)
        with self.assertRaises(m.shared.Refusal):self.assess(value,actual=value['control_bytes'])

    def test_claim_or_concurrent_growth_cannot_consume_final_slot(self):
        with self.assertRaises(m.shared.Refusal):
            self.assess(actual=m.LIMITS['control_bytes']-576*2**10+1)
        with self.assertRaises(m.shared.Refusal):self.assess(actual=99)

    def test_wrong_plan_source_phase_or_slot_is_refused(self):
        for key,value in (('schema','old'),('phase','before-run'),('plan_pin',{}),('source_pins',{}),
                          ('capacity_contract',dict(m.CONTROL_CAPACITY_CONTRACT,final_receipt_bytes=384*2**10))):
            changed=copy.deepcopy(self.f.reservation);changed[key]=value
            with self.subTest(key=key),self.assertRaises(m.shared.Refusal):self.assess(changed)

    def test_exact_keys_integer_types_and_arithmetic_are_required(self):
        changes=[lambda x:x.pop('phase'),lambda x:x.update(extra=True),
                 lambda x:x.update(control_bytes=True),lambda x:x.update(remaining_bytes=-1),
                 lambda x:x.update(required_remaining_bytes=64*2**10),lambda x:x.update(remaining_bytes=100),
                 lambda x:x.update(control_bytes=100.0)]
        for change in changes:
            value=copy.deepcopy(self.f.reservation);change(value)
            with self.assertRaises((m.shared.Refusal,KeyError,TypeError)):self.assess(value)

    def test_contract_cannot_be_adjusted_just_for_the_new_plan(self):
        self.f.plan['control_capacity_contract']['ancillary_bytes']=1
        with self.assertRaises(m.shared.Refusal):self.assess()

    def test_old_claim_and_previous_plan_paths_are_refused(self):
        self.reject_shape(lambda p:p.update(previous_execution_plan_pin=pin('/old/EXECUTION_PLAN.json.gz')))
        self.reject_shape(lambda p:p['preparation_preflight_pin'].update(path='/old/PREPARATION_PREFLIGHT.json.gz'))
        self.reject_shape(lambda p:p['control_capacity_contract'].update(control_bytes=4*2**20))
        claim=copy.deepcopy(self.f.claim);claim['control_capacity_pin']['path']='/old/EXECUTION_CONTROL_RESERVATION.json.gz'
        with self.assertRaises(m.shared.Refusal):
            m.validate_claim(claim,self.f.plan_pin,self.f.auth_pin,owner_pid=10001,now=1002.)


    def test_complete_process_evidence_reserve_keeps_original_output_cap(self):
        self.assertEqual(m.CONTROL_CAPACITY_CONTRACT['process_evidence_bytes'],8*2**20)
        self.assertEqual(m.LIMITS['output_bytes'],128*2**20)
        with patch.object(m,'output_tree_bytes',return_value=120*2**20-1):
            self.assertEqual(m.validate_process_evidence_reserve(),120*2**20-1)
        for value in (120*2**20,128*2**20,True,-1):
            with patch.object(m,'output_tree_bytes',return_value=value),self.assertRaises(m.shared.Refusal):
                m.validate_process_evidence_reserve()

    def test_control_inventory_measures_each_file_and_rejects_links(self):
        item=SimpleNamespace(is_file=lambda:True,is_symlink=lambda:False,
            lstat=lambda:SimpleNamespace(st_nlink=1,st_size=123))
        with patch.object(Path,'iterdir',return_value=iter([item])):
            self.assertEqual(m.control_tree_bytes(m.C),123)
        for is_file,symlink,nlink in ((False,False,1),(True,True,1),(True,False,2)):
            item=SimpleNamespace(is_file=lambda:is_file,is_symlink=lambda:symlink,
                lstat=lambda:SimpleNamespace(st_nlink=nlink,st_size=123))
            with patch.object(Path,'iterdir',return_value=iter([item])),self.assertRaises(m.shared.Refusal):
                m.control_tree_bytes(m.C)


class LaunchTests(NoNativeTests):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.object(m,'validate',return_value=(self.f.plan,self.f.claim,self.f.auth_pin,[])))
        self.stack.enter_context(patch.object(m.time,'monotonic',return_value=1002.))
        self.stack.enter_context(patch.object(m.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=100*2**20)))
        for name, value in (('getpid',10002), ('getpgrp',10002), ('getppid',10001)):
            self.stack.enter_context(patch.object(m.os,name,return_value=value))
        self.stack.enter_context(patch.dict(os.environ,m.environment(),clear=True))
        self.limits = {m.resource.RLIMIT_CPU:(20,20),m.resource.RLIMIT_CORE:(0,0)}
        self.stack.enter_context(patch.object(m.resource,'getrlimit',side_effect=lambda key:self.limits[key]))
        self.stack.enter_context(patch.object(Path,'iterdir',return_value=iter(())))

    def test_single_same_pid_exec_has_no_success_claim_before_exec(self):
        self.native['execve'].side_effect = RuntimeError('intercepted native exec')
        with self.assertRaisesRegex(RuntimeError,'intercepted native exec'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_called_once_with(self.f.plan['runtime_pin']['path'],
            [self.f.plan['runtime_pin']['path']],m.environment())
        self.stdin.assert_called_once()
        receipt = self.publish.call_args.args[1]
        self.assertIs(receipt['native_exec_success_claimed'],False)
        self.assertIs(receipt['additional_child_spawned'],False)
        self.assertEqual(receipt['owner_started'],self.f.claim['owner_started'])
        with self.assertRaisesRegex(m.shared.Refusal,'attempt already consumed'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.assertEqual(self.native['execve'].call_count,1)

    def test_validation_failure_consumes_attempt_without_any_native_mutation(self):
        with patch.object(m,'validate',side_effect=m.shared.Refusal('missing explicit authorization')):
            with self.assertRaises(m.shared.Refusal):
                m.launch(self.f.plan_pin,self.f.claim_pin)
        self.assertTrue(m.ATTEMPTED)
        self.stdin.assert_not_called()
        self.publish.assert_not_called()
        self.native['execve'].assert_not_called()

    def test_final_host_clock_reserve_checked_before_exec(self):
        self.f.claim['owner_started'] = 724.
        with self.assertRaisesRegex(m.shared.Refusal,'full native reserve'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()

    def test_cpu_hard_limit_cannot_be_relaxed(self):
        self.limits[m.resource.RLIMIT_CPU] = (1,19)
        with self.assertRaisesRegex(m.shared.Refusal,'CPU limit too small'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.rlimit.assert_not_called()
        self.native['execve'].assert_not_called()

    def test_failed_rlimit_setting_never_executes(self):
        self.limits[m.resource.RLIMIT_CORE] = (1,1)
        with self.assertRaisesRegex(m.shared.Refusal,'CPU/core limits'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()

    def test_final_rss_guard_fails_closed(self):
        with patch.object(m.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=512*2**20)):
            with self.assertRaisesRegex(m.shared.Refusal,'bounded FD validation'):
                m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()

    def test_final_environment_group_and_fd_wall_guard_fail_closed(self):
        with patch.dict(os.environ,{'OMP_NUM_THREADS':'2'}), self.assertRaisesRegex(m.shared.Refusal,'environment/group'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()
        m.ATTEMPTED = False
        with patch.object(m.os,'getpgrp',return_value=10001), self.assertRaisesRegex(m.shared.Refusal,'environment/group'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()
        m.ATTEMPTED = False
        with patch.object(m.time,'monotonic',side_effect=[1002.,1002.,1022.]), self.assertRaisesRegex(m.shared.Refusal,'bounded FD validation'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()

    def test_final_identity_change_blocks_exec(self):
        checked = [self.f.auth_pin]
        with patch.object(m,'validate',return_value=(self.f.plan,self.f.claim,self.f.auth_pin,checked)), \
             patch.object(m.shared.identity,'_no_links'), patch.object(Path,'lstat'), \
             patch.object(m.shared.identity,'_identity',return_value=['changed']), \
             self.assertRaisesRegex(m.shared.Refusal,'pin changed before exec'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.native['execve'].assert_not_called()

    def test_publication_failure_blocks_exec_and_retry(self):
        self.publish.side_effect = FileExistsError('original receipt retained')
        with self.assertRaises(FileExistsError):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.assertTrue(m.ATTEMPTED)
        self.native['execve'].assert_not_called()

    def test_final_control_reserve_cannot_be_consumed(self):
        entry = SimpleNamespace(is_file=lambda:True,is_symlink=lambda:False,
            lstat=lambda:SimpleNamespace(st_nlink=1,st_size=m.LIMITS['control_bytes']-64*2**10))
        with patch.object(Path,'iterdir',return_value=iter([entry])), self.assertRaisesRegex(m.shared.Refusal,'receipt reserve'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.publish.assert_not_called()
        self.native['execve'].assert_not_called()

    def test_control_symlink_or_hardlink_is_refused_before_publication(self):
        for is_file,symlink,nlink in ((False,False,1),(True,True,1),(True,False,2)):
            m.ATTEMPTED = False
            entry = SimpleNamespace(is_file=lambda:is_file,is_symlink=lambda:symlink,
                lstat=lambda:SimpleNamespace(st_nlink=nlink,st_size=1))
            with patch.object(Path,'iterdir',return_value=iter([entry])), self.assertRaisesRegex(m.shared.Refusal,'ordinary flat'):
                m.launch(self.f.plan_pin,self.f.claim_pin)
        self.publish.assert_not_called()
        self.native['execve'].assert_not_called()


    def test_fd_publication_cannot_consume_the_complete_final_result_slot(self):
        with patch.object(m,'control_tree_bytes',side_effect=[100,m.LIMITS['control_bytes']-m.FINAL_RECEIPT_RESERVE_BYTES+1]), \
             self.assertRaisesRegex(m.shared.Refusal,'final result reserve'):
            m.launch(self.f.plan_pin,self.f.claim_pin)
        self.publish.assert_called_once();self.native['execve'].assert_not_called()

    def test_exec_return_is_not_success(self):
        self.native['execve'].side_effect = None
        self.native['execve'].return_value = None
        with self.assertRaisesRegex(m.shared.Refusal,'execve unexpectedly returned'):
            m.launch(self.f.plan_pin,self.f.claim_pin)



class GateTerminalTests(unittest.TestCase):
    def test_one_actual_json_terminal_preserves_exact_report_pin(self):
        p=pin(m.C/'report.json.gz')
        tool={'calls':[{'exit_code':0,'output':json.dumps({'report_pin':p,'status':'PASS'})}]}
        self.assertEqual(m.closed_tool(tool,p)['report_pin'],p)
    def test_multiple_json_boolean_exit_and_open_final_session_refused(self):
        p=pin(m.C/'report.json.gz');raw=json.dumps({'report_pin':p})
        variants=[{'exit_code':0,'output':'{}\n'+raw},{'exit_code':False,'output':raw},
                  {'exit_code':0,'output':raw,'session_id':10}]
        for row in variants:
            with self.subTest(row=row),self.assertRaises(m.shared.Refusal):m.closed_tool({'calls':[row]},p)
    def test_old_three_group_or_active_plan_never_matches_gate_contract(self):
        f=fixture()
        for key,value in (('mode','first-forward-prefix-active-loop'),('gate_criteria_sha256',m.CRITERIA_SHA)):
            p=copy.deepcopy(f.plan);p[key]=value
            with self.assertRaises(m.shared.Refusal):m.validate_shape(p)

if __name__ == '__main__':
    import a1b2a3_offline_operator_audit as budget_module
    budget_module.install_process_ban()
    if not all(os.environ.get(key) == '1' for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
            'MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')):
        raise RuntimeError('single-thread environment required')
    with budget_module.Budget() as _BUDGET:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
        print(json.dumps(dict(tests_run=result.testsRun,successful=result.wasSuccessful(),
            budget=_BUDGET.facts(),transport_started=False)))
        sys.exit(0 if result.wasSuccessful() else 1)
