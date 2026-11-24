"""Pure first-forward process contracts; delegates and system calls stay mocked."""
from __future__ import annotations

import copy
from contextlib import ExitStack
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import unittest
from unittest.mock import patch

import a1b2a3_active_execution_process as m
import test_a1b2a3_prefix_execution_process as retained_fixtures


def pin(path):
    return dict(path=str(path),sha256='a'*64,size_bytes=1,identity=[1,2,3])


def compound_fixture():
    parent=retained_fixtures.parent_probe()
    parent.update(started_monotonic=1000.1,effective_deadline_monotonic=1000.45,
        elapsed_seconds=.5,host_elapsed_seconds=.6,argv=[m.fd.PYTHON,'-B','-s','-S','-c',
        m.LIVE_PREFIX+'import time; time.sleep(10)'],cwd=str(m.C),
        log_path=str(m.C/'EXECUTION_PROBE_PARENT_KILL_200.log'))
    watcher=retained_fixtures.watcher_probe()
    watcher.update(started_monotonic=1000.7,elapsed_seconds=.2,host_elapsed_seconds=.9)
    return dict(schema='SPOT_PREFIX_COMPOUND_PERMISSION_PREFLIGHT_V1',
        status='PASS_COMPOUND_SAME_HOST_PERMISSION_PREFLIGHT',elapsed_seconds=1.,
        owner_pid=200,shared_host_started_monotonic=1000.,native_started=False,
        transport_started=False,execution_claim_created=False,native_role_consumed=False,
        retry_performed=False,historical_refusal_reclassified=False,
        parent_recovery_probe=parent,parent_recovery_qualification=m._validate_recovery(parent,'readonly_check'),
        watcher_permission_probe=watcher,watcher_permission_qualification=m._validate_watcher_probe(watcher))


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        for name in ('execve','execv','execl','system','kill','killpg','fork','posix_spawn'):
            if hasattr(os,name):self.stack.enter_context(patch.object(os,name,side_effect=AssertionError('process forbidden '+name)))
        for name in ('Popen','run','call','check_call','check_output'):
            self.stack.enter_context(patch.object(subprocess,name,side_effect=AssertionError('subprocess forbidden '+name)))
        self.check=lambda:None
        self.pp=pin(m.C/'EXECUTION_PLAN.json.gz');self.cp=pin(m.C/'EXECUTION_CLAIM.json')
        self.argv=[m.fd.PYTHON,'-B','-s','-S',str(m.fd.SELF),'--plan-pin',json.dumps(self.pp),'--claim-pin',json.dumps(self.cp)]
        self.args=[self.argv,m.CONTEXT,None,m.OUT/'axial.log',1000.,20,self.check,m.fd.environment()]
        self.kw=dict(python_pin=pin(m.fd.PYTHON),ps_pin=pin('/bin/ps'),role='native_once')
        self.delegate=self.stack.enter_context(patch.object(m.retained,'validate_request',return_value={'validated':True}))
        self.monitor=self.stack.enter_context(patch.object(m.retained,'monitor_bounded'))

    def validate(self):
        return m.validate_request(*self.args,self.kw['python_pin'],self.kw['ps_pin'],self.kw['role'])

    def test_native_shape_delegates_the_same_immutable_request(self):
        self.assertEqual(self.validate(),{'validated':True})
        self.delegate.assert_called_once_with(*self.args,self.kw['python_pin'],self.kw['ps_pin'],self.kw['role'])
        self.monitor.assert_not_called()

    def test_original_clock_limits_and_full_environment_are_preserved(self):
        self.validate()
        self.assertEqual((m.MODE,m.RSS_CAP,m.HOST_SECONDS,m.NATIVE_SECONDS),('first-forward-prefix-active-loop',512*2**20,300,20))
        self.assertEqual(self.delegate.call_args.args[4],1000.)
        self.assertEqual(self.delegate.call_args.args[7],m.fd.environment())
        self.assertNotIn('SPOT_PF_MODE',m.fd.environment())

    def test_mode_environment_switch_and_loader_injection_are_refused(self):
        for key,value in (('SPOT_PF_MODE','hold-prefix'),('OMP_NUM_THREADS','2'),('DYLD_LIBRARY_PATH','/other'),('PYTHONPATH','/other')):
            self.args[7]=dict(m.fd.environment(),**{key:value})
            with self.subTest(key=key),self.assertRaises(m.Refusal):self.validate()
        self.delegate.assert_not_called()

    def test_old_fd_or_direct_dragon_cannot_use_native_role(self):
        old=[[m.fd.PYTHON,'-B','-s','-S',str(m.fd.FOLDER/name),*self.argv[5:]]
             for name in m.FD_LAUNCHER_NAMES if name!=m.fd.SELF.name]
        for argv in (*old,['/runtime/Dragon'],self.argv+['extra']):
            self.args[0]=argv
            with self.subTest(argv=argv),self.assertRaises(m.Refusal):self.validate()
        self.delegate.assert_not_called()

    def test_native_context_stdin_and_log_are_fixed(self):
        for index,value in ((1,m.C),(2,'/deck'),(3,m.C/'axial.log')):
            old=self.args[index];self.args[index]=value
            with self.subTest(index=index),self.assertRaises(m.Refusal):self.validate()
            self.args[index]=old
        self.delegate.assert_not_called()

    def test_changed_python_or_native_time_refused_before_delegate(self):
        self.kw['python_pin']['path']='/other/python'
        with self.assertRaises(m.Refusal):self.validate()
        self.kw['python_pin']=pin(m.fd.PYTHON);self.args[5]=21
        with self.assertRaises(m.Refusal):self.validate()
        self.delegate.assert_not_called()

    def test_old_scope_plan_claim_and_incomplete_identity_are_refused(self):
        for index,changes in ((6,dict(path='/old/EXECUTION_PLAN.json.gz')),
                              (8,dict(path='/old/EXECUTION_CLAIM.json')),
                              (8,dict(identity=[])),(8,dict(sha256='wrong')),
                              (8,dict(size_bytes=True))):
            original=self.argv[index];value=json.loads(original);value.update(changes);self.argv[index]=json.dumps(value)
            with self.subTest(index=index,changes=changes),self.assertRaises(m.Refusal):self.validate()
            self.argv[index]=original
        self.delegate.assert_not_called()

    def test_preclaim_placeholder_is_readonly_validation_only(self):
        self.argv[8]='{}';self.validate()
        with self.assertRaises(m.Refusal):m.monitor_bounded(*self.args,**self.kw)
        self.monitor.assert_not_called()

    def test_actual_monitor_requires_new_claim_and_returns_failure_unchanged(self):
        original=dict(status='STOPPED_NO_RETRY',cleanup_errors=[dict(errno=1)],raw_status=None,returncode=None)
        self.monitor.return_value=original
        self.assertIs(m.monitor_bounded(*self.args,**self.kw),original)
        self.monitor.assert_called_once_with(*self.args,**self.kw)
        self.assertIsNone(original['raw_status']);self.assertEqual(original['cleanup_errors'],[dict(errno=1)])

    def test_readonly_role_cannot_launch_new_or_old_fd(self):
        self.kw['role']='readonly_check'
        for path in (m.fd.FOLDER/name for name in m.FD_LAUNCHER_NAMES):
            self.argv[4]=str(path)
            with self.subTest(path=path),self.assertRaises(m.Refusal):self.validate()
        self.delegate.assert_not_called()

    def test_readonly_check_owner_command_remains_available(self):
        self.args[0]=[m.fd.PYTHON,'-B','-s','-S',str(m.fd.FOLDER/'a1b2a3_active_execution.py'),'check']
        self.args[1]=m.C;self.args[3]=m.C/'EXECUTION_LIVE_ADMISSION.log';self.args[5]=120;self.kw['role']='readonly_check'
        self.validate();self.delegate.assert_called_once()

    def test_fixed_live_and_permission_probe_delegate_only_in_new_scope(self):
        for name in ('run_live',):
            returned=dict(status='fixture',transport_started=False)
            with self.subTest(name=name),patch.object(m.retained,name,return_value=returned) as delegate:
                args=(self.kw['python_pin'],self.kw['ps_pin'],m.C,1000.,self.check,m.fd.environment())
                self.assertIs(getattr(m,name)(*args),returned);delegate.assert_called_once_with(*args)

    def test_preparation_probe_binds_original_owner_without_mutating_retained_report(self):
        report=compound_fixture();report.pop('owner_pid');report.pop('shared_host_started_monotonic')
        with patch.object(m.retained,'preflight_probe',return_value=report) as delegate, \
             patch.object(m.os,'getpid',return_value=200):
            args=(self.kw['python_pin'],self.kw['ps_pin'],m.C,1000.,self.check,m.fd.environment())
            result=m.preflight_probe(*args)
        delegate.assert_called_once_with(*args)
        self.assertEqual(result['owner_pid'],200)
        self.assertEqual(result['shared_host_started_monotonic'],1000.)
        self.assertNotIn('owner_pid',report)
        self.monitor.assert_not_called()

    def test_probes_reject_old_control_scope_and_unapproved_env(self):
        for name in ('run_live','preflight_probe'):
            with self.subTest(name=name),patch.object(m.retained,name) as delegate:
                for scope,env in ((m.C.parent/'a1b2a3-prefix-execution-20261029',m.fd.environment()),
                                  (m.C,dict(m.fd.environment(),SPOT_PF_MODE='hold-prefix'))):
                    with self.assertRaises(m.Refusal):
                        getattr(m,name)(self.kw['python_pin'],self.kw['ps_pin'],scope,1000.,self.check,env)
                delegate.assert_not_called()


class RecoveryTests(unittest.TestCase):
    def test_compound_proof_revalidates_both_actual_recovery_observations(self):
        result=m.validate_preflight(compound_fixture(),host_started=1000.)
        self.assertFalse(result['transport_started'])
        self.assertEqual(result['parent']['raw_status'],signal.SIGKILL)
        self.assertTrue(result['watcher']['watcher_signal_observed'])

    def test_compound_owner_clock_scope_and_flags_cannot_be_forged(self):
        mutations=(lambda r:r.update(owner_pid=True),lambda r:r.update(owner_pid=201),
            lambda r:r.update(shared_host_started_monotonic=999.),lambda r:r.update(transport_started=True),
            lambda r:r.update(retry_performed=True),lambda r:r.update(elapsed_seconds=20.),
            lambda r:r.update(parent_recovery_qualification={}),
            lambda r:r['parent_recovery_probe'].update(cwd='/historical'),
            lambda r:r['parent_recovery_probe'].update(argv=['/runtime/Dragon']),
            lambda r:r['parent_recovery_probe'].update(log_path='/wrong/log'),
            lambda r:r['watcher_permission_probe'].update(started_monotonic=999.),
            lambda r:r['watcher_permission_probe'].update(host_elapsed_seconds=.1),
            lambda r:r['watcher_permission_probe']['watcher_receipt'].update(signal_sent=False))
        for change in mutations:
            value=compound_fixture();change(value)
            with self.subTest(change=change),self.assertRaises(m.Refusal):
                m.validate_preflight(value,host_started=1000.)

    def test_fake_parent_permission_status_cannot_replace_actual_signal(self):
        report=compound_fixture();report['parent_recovery_probe']['cleanup']['events']=[]
        with self.assertRaises(m.Refusal):m.validate_preflight(report,host_started=1000.)

    def test_retained_validators_and_fixed_dummy_cases_are_identical(self):
        for name in ('validate_closed_monitor','_validate_recovery','_validate_watcher_probe','_raw_child','LIVE_CASES','LIVE_PREFIX'):
            self.assertIs(getattr(m,name),getattr(m.retained,name))

    def test_raw_wall_exit_and_independent_reaping_remain_required(self):
        report=retained_fixtures.closed();result=m.validate_closed_monitor(report,'native_once')
        self.assertEqual(result['raw_status'],signal.SIGKILL)
        self.assertEqual(result['returncode'],-signal.SIGKILL)
        self.assertFalse(result['scientific_acceptance'])
        for change in (dict(raw_status=None),dict(returncode=None),dict(exit_status_observed=False)):
            bad=copy.deepcopy(report);bad.update(change)
            with self.subTest(change=change),self.assertRaises(m.Refusal):m.validate_closed_monitor(bad,'native_once')

    def test_absent_process_group_does_not_replace_missing_waitpid(self):
        report=retained_fixtures.closed();report['cleanup']['native'].update(reaped=False,raw_status=None,returncode=None)
        self.assertTrue(report['group_absent'])
        with self.assertRaises(m.Refusal):m.validate_closed_monitor(report,'native_once')

    def test_cleanup_permission_error_is_not_reclassified_as_success(self):
        report=retained_fixtures.closed();report['cleanup_errors']=[dict(stage='killpg',errno=1)]
        with self.assertRaises(m.Refusal):m.validate_closed_monitor(report,'native_once')

    def test_watcher_requires_actual_signal_and_separate_raw_reap(self):
        report=retained_fixtures.watcher_probe();result=m._validate_watcher_probe(report)
        self.assertTrue(result['watcher_signal_observed']);self.assertFalse(result['parent_emergency_signal_used'])
        for key,value in (('signal_sent',False),('exit_status_observed',True)):
            bad=copy.deepcopy(report);bad['watcher_receipt'][key]=value
            with self.subTest(key=key),self.assertRaises(m.Refusal):m._validate_watcher_probe(bad)

    def test_old_retry_and_relaxed_limits_remain_rejected(self):
        for key,value in (('retry_performed',True),('host_cap_seconds',301),('rss_cap_bytes',513*2**20),('wall_cap_seconds',21)):
            report=retained_fixtures.closed();report[key]=value
            with self.subTest(key=key),self.assertRaises(m.Refusal):m.validate_closed_monitor(report,'native_once')


if __name__=='__main__':
    import a1b2a3_offline_operator_audit as budget_module
    budget_module.install_process_ban()
    if not all(os.environ.get(key)=='1' for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS',
            'MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')):
        raise RuntimeError('single-thread environment required')
    with budget_module.Budget() as _BUDGET:
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
        print(json.dumps(dict(tests_run=result.testsRun,successful=result.wasSuccessful(),budget=_BUDGET.facts(),transport_started=False)))
        sys.exit(0 if result.wasSuccessful() else 1)
