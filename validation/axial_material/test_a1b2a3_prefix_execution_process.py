"""Pure adapter regressions: no real processes, signals, transport or claims."""
from __future__ import annotations

import copy
from contextlib import ExitStack
import os
from pathlib import Path
import signal
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import a1b2a3_prefix_execution_process as target


def deny_process(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.fork', 'os.posix_spawn')) or event in ('os.system', 'os.kill', 'os.killpg'):
        raise RuntimeError('pure prefix process tests forbid processes and signals')


def closed(role='native_once', *, reason='WALL_CAP', immediate=False):
    code = -signal.SIGKILL if reason in ('WALL_CAP', 'CPU_CAP', 'PROBE_VERIFIED') else 0
    raw = int(signal.SIGKILL) if code else 0
    def child(pid, status, exitcode):
        return dict(pid=pid, owner_pid=200, state='REAPED', reaped=True, exit_status_observed=True,
            raw_status=status, returncode=exitcode, events_dropped=0)
    cap = 20 if role == 'native_once' else (5 if role == 'permission_probe' else 120)
    protection = reason in ('EXITED', 'PROBE_VERIFIED') and not immediate
    status = ('PASS_EXIT_ZERO' if reason == 'EXITED' else
        ('PASS_SAME_HOST_PERMISSION_PREFLIGHT' if role == 'permission_probe' else 'STOPPED_NO_RETRY'))
    receipt = (dict(status='NOT_REQUIRED_ALREADY_REAPED') if immediate else
        dict(schema='SPOT_HOST_WATCHER_V2', status='REPORTED', watcher_pid=202, target_pid=201,
            exit_status_observed=False, target_exit_time_known=False,
            reason='CANCEL' if reason == 'EXITED' else 'STOP'))
    groups = dict(native=dict(state='ABSENT', pgid=201))
    if not immediate: groups['watcher'] = dict(state='ABSENT', pgid=202)
    cleanup = dict(schema='A1B2A3_HOST_REAPING_V1', cleanup_complete=True, deadline_exceeded=False,
        events_dropped=0, events=[], issues=[], native=child(201, raw, code),
        watcher=None if immediate else child(202, 0, 0), group_observations=groups)
    return dict(schema='SPOT_HOST_PROCESS_MONITOR_V2', role=role, status=status,
        wall_cap_seconds=cap, host_cap_seconds=300, rss_cap_bytes=512*2**20,
        retry_performed=False, claim_not_handled=True, native_launcher_attempted=role == 'native_once',
        memory_hard_ceiling_proven=False, sampled_host_tree_peak_bytes=64*2**20, samples=8,
        host_elapsed_seconds=30., started_monotonic=1000., effective_deadline_monotonic=1000.+cap,
        elapsed_seconds=20.1 if reason == 'WALL_CAP' else .5, pid=201, owner_pid=200,
        cleanup_complete=True, cleanup=cleanup, cleanup_errors=[], raw_status=raw, returncode=code,
        exit_status_observed=True, group_absent=True, watcher_pid=None if immediate else 202,
        watcher_not_required_already_reaped=immediate, watcher_protection_confirmed=protection,
        watcher_returncode=None if immediate else 0, watcher_protocol_complete=not immediate,
        watcher_receipt=receipt, reason=reason, native_started=False,
        execution_claim_created=False, sampled_workload_cpu_seconds=20. if reason == 'CPU_CAP' else .1)


def parent_probe():
    value=closed('readonly_check',reason='WALL_CAP')
    value.update(wall_cap_seconds=.35,effective_deadline_monotonic=1000.35)
    value['cleanup']['events']=[dict(stage='cleanup.native_signal',operation='killpg',result='SENT')]
    return value


def watcher_probe():
    base=closed()
    token=dict(pid=201,uid=os.getuid(),ruid=os.getuid(),start_sec=123,start_usec=456)
    receipt=dict(schema='SPOT_HOST_WATCHER_V2',status='REPORTED',reason='PARENT_EOF',watcher_pid=202,
        target_pid=201,target_token=token,signal_sent=True,exit_status_observed=False,target_exit_time_known=False,
        events=[dict(operation='identity',result='MATCH'),dict(operation='getpgid',result='MATCH'),
                dict(operation='killpg',result='SIGNAL_SYSCALL_SUCCEEDED')])
    return dict(schema='SPOT_PREFIX_WATCHER_PERMISSION_PROBE_V1',status='STOPPED_WATCHER_PROBE',owner_pid=200,
        pid=201,watcher_pid=202,cleanup=base['cleanup'],cleanup_errors=[],target_token=token,
        watcher_token=dict(token,pid=202),watcher_receipt=receipt,
        both_reaped_before_emergency_cleanup=True,owner_eof_sent=True,parent_signal_before_cleanup=False,
        samples=1,sampled_host_tree_peak_bytes=64*2**20,host_elapsed_seconds=2.,
        native_started=False,transport_started=False,execution_claim_created=False,native_role_consumed=False,retry_performed=False)


class ClosureTests(unittest.TestCase):
    def reject(self, mutate, *, report=None, role='native_once'):
        value = copy.deepcopy(report if report is not None else closed(role))
        mutate(value)
        with self.assertRaises(target.Refusal): target.validate_closed_monitor(value, role)

    def test_wall_cutoff_keeps_watchdog_evidence_boundary(self):
        report = closed()
        result = target.validate_closed_monitor(report, 'native_once')
        self.assertEqual(result['raw_status'], signal.SIGKILL)
        self.assertEqual(result['returncode'], -signal.SIGKILL)
        self.assertFalse(result['watcher_protection_confirmed'])
        self.assertFalse(result['scientific_acceptance'])
        self.assertFalse(result['execution_claim_created'])

    def test_cpu_cutoff_requires_observed_threshold(self):
        value = closed(reason='CPU_CAP')
        target.validate_closed_monitor(value, 'native_once')
        self.reject(lambda r: r.update(sampled_workload_cpu_seconds=19.9), report=value)

    def test_natural_exit_is_raw_zero_and_protected(self):
        target.validate_closed_monitor(closed(reason='EXITED'), 'native_once')
        self.reject(lambda r: r.update(watcher_protection_confirmed=False), report=closed(reason='EXITED'))

    def test_immediate_exit_has_actual_reap_exemption(self):
        target.validate_closed_monitor(closed(reason='EXITED', immediate=True), 'native_once')
        self.reject(lambda r: r['cleanup']['native'].update(reaped=False), report=closed(reason='EXITED', immediate=True))

    def test_readonly_and_permission_roles(self):
        for role, reason in (('readonly_check', 'EXITED'), ('permission_probe', 'PROBE_VERIFIED')):
            with self.subTest(role=role): target.validate_closed_monitor(closed(role, reason=reason), role)

    def test_permission_cannot_use_immediate_exit_exemption(self):
        self.reject(lambda r: None, report=closed('permission_probe', reason='EXITED', immediate=True), role='permission_probe')

    def test_unknown_exit_cannot_be_replaced_by_absence(self):
        for key, value in (('returncode', None), ('raw_status', None), ('exit_status_observed', False)):
            with self.subTest(key=key): self.reject(lambda r, k=key, v=value: r.update({k:v}))

    def test_raw_wait_and_returncode_must_agree(self):
        self.reject(lambda r: r['cleanup']['native'].update(raw_status=0))
        self.reject(lambda r: r.update(raw_status=True))
        self.reject(lambda r: r['cleanup']['native'].update(raw_status=True))

    def test_nonterminal_raw_wait_is_refused(self):
        self.reject(lambda r: r['cleanup']['native'].update(raw_status=(signal.SIGSTOP << 8) | 0x7f))

    def test_failed_natural_exit_cannot_be_hidden_as_cutoff(self):
        def fail(r):
            r.update(returncode=7, raw_status=7 << 8)
            r['cleanup']['native'].update(returncode=7, raw_status=7 << 8)
        self.reject(fail)

    def test_independent_cleanup_flags_and_errors(self):
        for mutation in (lambda r:r.update(cleanup_complete=False),
                         lambda r:r['cleanup'].update(cleanup_complete=False),
                         lambda r:r.update(cleanup_errors=[dict(errno=1)]),
                         lambda r:r['cleanup'].update(issues=[dict(errno=1)]),
                         lambda r:r['cleanup'].update(deadline_exceeded=True),
                         lambda r:r['cleanup'].update(events_dropped=1),
                         lambda r:r['cleanup']['native'].update(events_dropped=1)):
            self.reject(mutation)

    def test_both_groups_must_be_observed_absent(self):
        self.reject(lambda r:r.update(group_absent=False))
        for child in ('native', 'watcher'):
            for state in ('PRESENT', 'UNKNOWN'):
                with self.subTest(child=child, state=state):
                    self.reject(lambda r,c=child,s=state:r['cleanup']['group_observations'][c].update(state=s))

    def test_watcher_must_be_reaped_and_protocol_complete(self):
        for mutation in (lambda r:r.update(watcher_protocol_complete=False),
                         lambda r:r.update(watcher_returncode=None),
                         lambda r:r['cleanup']['watcher'].update(reaped=False),
                         lambda r:r['watcher_receipt'].update(status='NOT_OBSERVED'),
                         lambda r:r['watcher_receipt'].update(reason='WATCHER_ERROR'),
                         lambda r:r['watcher_receipt'].update(exit_status_observed=True)):
            self.reject(mutation)

    def test_watcher_and_native_pid_mismatch(self):
        self.reject(lambda r:r.update(watcher_pid=201))
        self.reject(lambda r:r['watcher_receipt'].update(target_pid=203))
        self.reject(lambda r:r['cleanup']['native'].update(pid=203))
        self.reject(lambda r:r['cleanup']['native'].update(owner_pid=203))
        self.reject(lambda r:r['cleanup']['group_observations']['native'].update(pgid=203))

    def test_original_limits_remain_exact(self):
        for key, value in (('wall_cap_seconds', 21), ('host_cap_seconds', 301),
                           ('rss_cap_bytes', 513*2**20), ('host_elapsed_seconds', 300),
                           ('sampled_host_tree_peak_bytes', 512*2**20), ('memory_hard_ceiling_proven', True)):
            with self.subTest(key=key): self.reject(lambda r,k=key,v=value:r.update({k:v}))

    def test_no_claim_retry_or_role_change(self):
        for key, value in (('retry_performed', True), ('claim_not_handled', False),
                           ('native_launcher_attempted', False), ('role', 'readonly_check')):
            with self.subTest(key=key): self.reject(lambda r,k=key,v=value:r.update({k:v}))

    def test_deadline_and_cutoff_timing(self):
        self.reject(lambda r:r.update(effective_deadline_monotonic=1021.))
        self.reject(lambda r:r.update(elapsed_seconds=19.9))
        self.reject(lambda r:r.update(host_elapsed_seconds=float('nan')))

    def test_failure_reason_cannot_be_accepted(self):
        for reason in ('WATCHER_EXITED_EARLY', 'NONZERO_EXIT', 'PermissionError', None):
            with self.subTest(reason=reason): self.reject(lambda r,x=reason:r.update(reason=x))


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.args = (['python'], '/context', None, '/log', 1., 20, lambda:None, {})
        self.kw = dict(python_pin={}, ps_pin={}, role='native_once')

    def test_delegates_exactly_to_repaired_monitor(self):
        value = {'status':'STOPPED_NO_RETRY', 'original_error':'retained'}
        with patch.object(target.repaired, 'monitor_bounded', return_value=value) as monitor:
            self.assertIs(target.monitor_bounded(*self.args, **self.kw), value)
            monitor.assert_called_once_with(*self.args, **self.kw)

    def test_wrong_limit_refused_before_delegate(self):
        with patch.object(target.repaired, 'monitor_bounded') as monitor:
            with self.assertRaises(target.Refusal): target.monitor_bounded(*self.args[:5], 21, *self.args[6:], **self.kw)
            monitor.assert_not_called()

    def test_changed_underlying_limit_refused(self):
        with patch.object(target.repaired, 'RSS_CAP', 513*2**20), patch.object(target.repaired, 'monitor_bounded') as monitor:
            with self.assertRaises(target.Refusal): target.monitor_bounded(*self.args, **self.kw)
            monitor.assert_not_called()

    def test_request_validation_delegates_without_claim(self):
        with patch.object(target.repaired, 'validate_request') as validate:
            target.validate_request(*self.args, {}, {}, 'native_once')
            validate.assert_called_once_with(*self.args, {}, {}, 'native_once')

    def test_compound_probe_retains_parent_status_and_requires_independent_watcher(self):
        value = parent_probe(); before=copy.deepcopy(value)
        with patch.object(target,'monitor_bounded',return_value=value) as parent, \
             patch.object(target,'_watcher_permission_probe',return_value=watcher_probe()) as witness, \
             patch.object(target.repaired,'preflight_probe') as old:
            report=target.preflight_probe({'path':'python'}, {}, '/control', 1., lambda:None, {})
        self.assertEqual(report['status'],'PASS_COMPOUND_SAME_HOST_PERMISSION_PREFLIGHT')
        self.assertEqual(value,before)
        self.assertEqual(report['parent_recovery_probe']['status'],'STOPPED_NO_RETRY')
        self.assertFalse(report['parent_recovery_probe']['watcher_protection_confirmed'])
        old.assert_not_called();parent.assert_called_once();witness.assert_called_once()
        self.assertEqual(parent.call_args.kwargs['role'],'readonly_check')

    def test_compound_probe_refusal_carries_both_original_reports(self):
        value=watcher_probe();value['watcher_receipt']['events']=[]
        with patch.object(target,'monitor_bounded',return_value=parent_probe()), \
             patch.object(target,'_watcher_permission_probe',return_value=value):
            with self.assertRaises(target.ProbeRefusal) as caught:
                target.preflight_probe({'path':'python'}, {}, '/control', 1., lambda:None, {})
        self.assertEqual(caught.exception.report['watcher_permission_probe'],value)
        self.assertEqual(caught.exception.report['status'],'STOPPED_COMPOUND_PERMISSION_PREFLIGHT')

    def test_parent_failure_stops_before_independent_watcher_without_retry(self):
        value=parent_probe();value['cleanup_errors']=[{'errno':1}]
        with patch.object(target,'monitor_bounded',return_value=value) as parent, \
             patch.object(target,'_watcher_permission_probe') as witness:
            with self.assertRaises(target.ProbeRefusal):
                target.preflight_probe({'path':'python'}, {}, '/control', 1., lambda:None, {})
        parent.assert_called_once();witness.assert_not_called()

    def test_immediate_dependency_pairs_are_explicit(self):
        names = target.IMMEDIATE_DEPENDENCY_NAMES
        self.assertEqual(len(names), len(set(names)))
        for name in names[::2]: self.assertIn('test_'+name, names)
        self.assertIn('a1b2a3_equation_execution_resources.py', names)
        self.assertNotIn('a1b2a3_equation_execution.py', names)


class WatcherPermissionTests(unittest.TestCase):
    def test_distinct_watcher_match_signal_and_raw_reaping_required(self):
        result=target._validate_watcher_probe(watcher_probe())
        self.assertTrue(result['watcher_signal_observed'])
        self.assertEqual(result['native_returncode'],-9)
        self.assertFalse(result['parent_emergency_signal_used'])

    def test_receipt_not_enough_without_independent_reaping_and_groups(self):
        for mutation in (lambda r:r.update(both_reaped_before_emergency_cleanup=False),
                         lambda r:r.update(owner_eof_sent=False),
                         lambda r:r.update(parent_signal_before_cleanup=True),
                         lambda r:r['cleanup']['native'].update(raw_status=None),
                         lambda r:r['cleanup']['watcher'].update(reaped=False),
                         lambda r:r['cleanup']['group_observations']['watcher'].update(state='UNKNOWN'),
                         lambda r:r['cleanup'].update(events=[dict(operation='killpg',result='SENT')])):
            value=watcher_probe();mutation(value)
            with self.assertRaises(target.Refusal):target._validate_watcher_probe(value)

    def test_identity_or_signal_failure_cannot_qualify(self):
        for mutation in (lambda r:r['watcher_receipt'].update(reason='STOP'),
                         lambda r:r['watcher_receipt'].update(signal_sent=False),
                         lambda r:r['watcher_receipt'].update(target_token={}),
                         lambda r:r['watcher_receipt'].update(events=[dict(operation='killpg',result='SIGNAL_SYSCALL_SUCCEEDED')]),
                         lambda r:r['watcher_receipt'].update(events=[dict(operation='identity',result='MATCH'),dict(operation='killpg',result='ESRCH')]),
                         lambda r:r['watcher_receipt']['events'].append(dict(operation='killpg',result='ERROR'))):
            value=watcher_probe();mutation(value)
            with self.assertRaises(target.Refusal):target._validate_watcher_probe(value)

    def simulation(self, *, identity_error=False, foreign_group=False, failure=None):
        stack=ExitStack(); self.addCleanup(stack.close)
        clock=[1000.]; eof=[False]; emergency=[False]; reaped=set(); launched=[]; observed=[]
        def create(*args,**kwargs):
            if failure=='watcher_popen' and launched:raise PermissionError('watcher Popen denied')
            child=SimpleNamespace(pid=201+len(launched),returncode=None)
            launched.append((child,args,kwargs));return child
        def close(fd):
            if fd==32:eof[0]=True
        def waitpid(pid,flags):
            if (eof[0] or emergency[0]) and pid not in reaped:
                reaped.add(pid);return pid,9 if pid==201 else 0
            return 0,0
        def signal_owned(*args):emergency[0]=True
        def birth(pid):
            if identity_error or (failure=='watcher_identity' and pid==202):raise RuntimeError('identity unavailable')
            return dict(watcher_probe()['target_token'],pid=pid)
        real_cleanup=target.repaired.reaping.cleanup_owned
        def cleanup(*args,**kwargs):
            return real_cleanup(*args,**kwargs,clock=lambda:clock[0],
                sleep=lambda seconds:clock.__setitem__(0,clock[0]+seconds))
        replacements=[(target.repaired,'validate_request',lambda *a,**k:None),
            (target.repaired.reaping,'cleanup_owned',cleanup),
            (target.time,'monotonic',lambda:clock[0]),
            (target.time,'sleep',lambda seconds:clock.__setitem__(0,clock[0]+seconds)),
            (target.os,'getpid',lambda:200),(target.os,'getpgrp',lambda:200),
            (target.os,'getpgid',lambda pid:200 if foreign_group else pid),
            (target.os,'pipe',unittest.mock.Mock(side_effect=[(31,32),PermissionError('pipe denied') if failure=='pipe' else (33,34)])),
            (target.os,'close',close),(target.os,'waitpid',waitpid),
            (target.os,'killpg',unittest.mock.Mock(side_effect=signal_owned)),
            (target.os,'kill',unittest.mock.Mock(side_effect=signal_owned)),
            (target.repaired.subprocess,'Popen',create),
            (target.repaired,'owned_token',birth),
            (target.repaired.base,'verify_tool',lambda *a,**k:None),
            (target.repaired.base,'sample_tree',unittest.mock.Mock(side_effect=PermissionError('ps denied') if failure=='ps' else None,
                return_value=dict(rss_bytes=64*2**20,processes=[dict(pid=200,ppid=100),dict(pid=201,ppid=200),dict(pid=202,ppid=200)]))),
            (target.repaired,'observe_group',lambda pin,pgid,deadline:dict(state='ABSENT',pgid=pgid)),
            (target.repaired,'read_watcher_receipt',lambda *a,**k:watcher_probe()['watcher_receipt'])]
        mocks={}
        for obj,name,replacement in replacements:mocks[name]=stack.enter_context(patch.object(obj,name,replacement))
        class Check:
            deadline=1020.
            def __call__(self):pass
            def observe_processes(self,snapshot):observed.append(snapshot)
        result=target._watcher_permission_probe({'path':'python'}, {}, '/control', 999., Check(), {})
        stack.close()
        return result,launched,observed,mocks

    def test_driver_closes_pipe_then_only_waits_before_emergency_cleanup(self):
        result,launched,observed,mocks=self.simulation()
        target._validate_watcher_probe(result)
        self.assertEqual(len(launched),2)
        self.assertIn('--watch-parent',launched[1][1][0])
        self.assertEqual(launched[1][2]['pass_fds'],(31,34))
        self.assertEqual(launched[0][1][0][:5],['python','-B','-s','-S','-c'])
        self.assertNotIn('Dragon',launched[0][1][0][5])
        mocks['killpg'].assert_not_called();mocks['kill'].assert_not_called()
        self.assertTrue(observed[0]['rss_bytes_is_entire_sampled_host_subtree'])

    def test_identity_failure_still_recovers_child_and_cannot_qualify(self):
        result,launched,observed,mocks=self.simulation(identity_error=True)
        self.assertEqual(len(launched),1)
        self.assertTrue(result['cleanup']['native']['reaped'])
        mocks['killpg'].assert_called_once_with(201,signal.SIGKILL)
        with self.assertRaises(target.Refusal):target._validate_watcher_probe(result)

    def test_ps_pipe_watcher_launch_and_birth_failures_do_not_skip_raw_recovery(self):
        for failure in ('ps','pipe','watcher_popen','watcher_identity'):
            with self.subTest(failure=failure):
                result,launched,observed,mocks=self.simulation(failure=failure)
                self.assertTrue(result['cleanup']['native']['reaped'])
                if result['cleanup']['watcher'] is not None:self.assertTrue(result['cleanup']['watcher']['reaped'])
                self.assertTrue(result['error'])
                with self.assertRaises(target.Refusal):target._validate_watcher_probe(result)


class LiveContractTests(unittest.TestCase):
    def test_live_cases_are_only_fixed_python_and_never_native_role(self):
        results = []
        for name, source, cap, code, reason in target.LIVE_CASES:
            item = closed('readonly_check', reason='EXITED')
            item.update(wall_cap_seconds=cap, effective_deadline_monotonic=1000.+cap,
                        reason=reason, returncode=code, raw_status=(code << 8) if code>=0 else -code,
                        elapsed_seconds=cap+.1 if reason=='WALL_CAP' else .2)
            if reason != 'EXITED': item['status'] = 'STOPPED_NO_RETRY'
            item['cleanup']['native'].update(returncode=item['returncode'], raw_status=item['raw_status'])
            results.append(item)
            self.assertNotIn('Dragon', source)
            self.assertNotIn('execution_fd', source)
        with patch.object(target.repaired.base, 'ordinary_path', return_value=Path('/control')), \
             patch.object(target.os.path, 'lexists', return_value=False), \
             patch.object(target.time, 'monotonic', return_value=1000.), \
             patch.object(target, 'preflight_probe', return_value={'status':'PASS'}) as probe, \
             patch.object(target, 'monitor_bounded', side_effect=results) as monitor:
            report = target.run_live({'path':'python'}, {}, '/control', 999., lambda:None, {})
        self.assertEqual(report['status'], 'PASS_FIXED_PYTHON_PROCESS_PROBES_NO_TRANSPORT')
        self.assertFalse(report['native_role_consumed'])
        self.assertEqual(monitor.call_count, 3)
        for call in monitor.call_args_list:
            self.assertEqual(call.kwargs['role'], 'readonly_check')
            self.assertEqual(call.args[0][:5], ['python','-B','-s','-S','-c'])
            self.assertTrue(call.args[0][5].startswith(target.LIVE_PREFIX))
            self.assertTrue(call.args[3].name.startswith('EXECUTION_PROBE_'))
        probe.assert_called_once()

    def test_existing_probe_log_refuses_before_any_process(self):
        with patch.object(target.repaired.base, 'ordinary_path', return_value=Path('/control')), \
             patch.object(target.os.path, 'lexists', return_value=True), \
             patch.object(target, 'preflight_probe') as probe:
            with self.assertRaises(target.Refusal): target.run_live({}, {}, '/control', 1., lambda:None, {})
            probe.assert_not_called()

    def test_live_budget_forwards_complete_tree_fd_observation(self):
        class Check:
            def __init__(self): self.snapshots = []; self.calls = 0
            def __call__(self): self.calls += 1
            def observe_processes(self, snapshot): self.snapshots.append(snapshot)
        check = Check(); snapshot = {'rss_bytes':123, 'owned_live_pids':[1,2]}
        with patch.object(target.time, 'monotonic', return_value=1000.):
            budget = target._LiveBudget(check, 999.)
            budget.observe_processes(snapshot)
        self.assertEqual(check.snapshots, [snapshot]); self.assertEqual(check.calls, 1)

    def test_live_budget_does_not_reset_parent_host_clock(self):
        with patch.object(target.time, 'monotonic', return_value=1020.):
            with self.assertRaises(target.Refusal): target._LiveBudget(lambda:None, 1000.)()


if __name__ == '__main__':
    sys.addaudithook(deny_process)
    unittest.main()
