"""Pure checks for the terminal owner: scopes, complete evidence and timing."""
import copy
import types
import unittest
from unittest.mock import patch

import a1b2a3_terminal_native_validation as owner
from a1b2a3_identity_recertification import Refusal


def evidence():
    from prefix_forward_terminal_native import CASES
    commands = [dict(kind='compiler' if n < 20 else 'manufactured-group-kernel',
        launch_attempts=1, raw_status=0, returncode=0, failure=None, exit_status_observed=True, stdout_eof_observed=True,
        saved_stdout_exact_readback=True, raw_stdout_disk_bytes=0,
        cleanup=dict(cleanup_complete=True)) for n in range(30)]
    boundaries = [dict(tag=t, scenario=s, phase=p, status='PASS_DETACHED_READER_BOUNDARY',
        active_child=False, pending_child=False, resource_gates=dict(fresh=True, source=True))
        for t, s, *_ in CASES for p in ('before', 'after')]
    return commands, boundaries


class CompleteNativeEvidenceTests(unittest.TestCase):
    def test_all_thirty_commands_and_eighteen_boundaries(self):
        owner.validate_execution_shape(*evidence())

    def test_command_count_and_role_must_match(self):
        for mode in ('missing', 'extra', 'role'):
            commands, boundaries = evidence()
            if mode == 'missing': commands.pop()
            elif mode == 'extra': commands.append(commands[-1])
            else: commands[0]['kind'] = 'manufactured-group-kernel'
            with self.subTest(mode=mode), self.assertRaises(Refusal):
                owner.validate_execution_shape(commands, boundaries)

    def test_missing_duplicate_reordered_boundaries_refused(self):
        for mode in ('missing', 'duplicate', 'reorder', 'phase', 'scenario'):
            commands, boundaries = evidence()
            if mode == 'missing': boundaries.pop()
            elif mode == 'duplicate': boundaries[1] = boundaries[0]
            elif mode == 'reorder': boundaries[0], boundaries[2] = boundaries[2], boundaries[0]
            elif mode == 'phase': boundaries[0]['phase'] = 'after'
            else: boundaries[-1]['scenario'] = 'natural80'
            with self.subTest(mode=mode), self.assertRaises(Refusal):
                owner.validate_execution_shape(commands, boundaries)

    def test_incomplete_command_ownership_or_stdout_refused(self):
        changes = [dict(launch_attempts=2), dict(launch_attempts=True), dict(failure={'message':'failed'}),
            dict(kind='unregistered'), dict(raw_status=None), dict(returncode=True),
            dict(raw_status=256,returncode=0), dict(raw_status=256,returncode=1),
            dict(exit_status_observed=False), dict(stdout_eof_observed=False),
            dict(saved_stdout_exact_readback=False), dict(raw_stdout_disk_bytes=1),
            dict(cleanup={'cleanup_complete':False})]
        for change in changes:
            commands, boundaries = evidence(); commands[-1].update(change)
            with self.subTest(change=change), self.assertRaises(Refusal):
                owner.validate_execution_shape(commands, boundaries)

    def test_failed_boundary_or_active_child_refused(self):
        for change in (dict(status='STOPPED_DETACHED_READER_BOUNDARY'), dict(active_child=True),
                       dict(pending_child=True), dict(resource_gates={'fresh':False})):
            commands, boundaries = evidence(); boundaries[-1].update(change)
            with self.subTest(change=change), self.assertRaises(Refusal):
                owner.validate_execution_shape(commands, boundaries)


class ReaderTimingTests(unittest.TestCase):
    def owners(self):
        calls = []
        runner = types.SimpleNamespace(active=None,pending_process=None,started=100.,fd_samples=2,
            peak=100,sampled_peak=90,open_unlinked_bytes=0,
            check_clock_rss=lambda:calls.append('rss'))
        def sample(): calls.append('fd'); runner.fd_samples += 1
        runner.sample = sample
        gate = types.SimpleNamespace(clock=lambda:calls.append('clock'),last={'gates':{'fresh':True}},
                                     peak_source_pool=11,peak_pool=22)
        return runner,gate,calls

    def test_per_line_has_no_complete_inventory_scan(self):
        runner,gate,calls = self.owners()
        gate.check = lambda: self.fail('per-line full gate')
        owner.detached_read_check(runner,gate)
        self.assertEqual(calls,['rss','clock'])

    def test_reader_requires_independent_reap(self):
        for name in ('active','pending_process'):
            runner,gate,calls = self.owners(); setattr(runner,name,object())
            with self.subTest(name=name),self.assertRaises(Refusal): owner.detached_read_check(runner,gate)
            self.assertEqual(calls,[])

    def test_real_boundaries_keep_original_clock_and_refresh_fd(self):
        from prefix_forward_terminal_native import CASES
        runner,gate,calls = self.owners(); events=[]
        with patch.object(owner.time,'monotonic',return_value=110.):
            for t,s,*_ in CASES:
                for phase in ('before','after'):
                    owner.detached_read_boundary(runner,gate,events,t,s,phase)
        self.assertEqual(len(events),18)
        self.assertEqual(runner.fd_samples,20)
        self.assertTrue(all(e['owner_started']==100. and e['elapsed_seconds']==10. for e in events))
        with self.assertRaises(Refusal):
            owner.detached_read_boundary(runner,gate,events,CASES[0][0],CASES[0][1],'before')

    def test_boundary_order_and_fd_failure_preserve_evidence(self):
        from prefix_forward_terminal_native import CASES
        runner,gate,calls = self.owners(); events=[]
        with self.assertRaises(Refusal):
            owner.detached_read_boundary(runner,gate,events,CASES[0][0],CASES[0][1],'after')
        self.assertEqual(events,[])
        runner.sample=lambda: (_ for _ in ()).throw(OSError('FD denied'))
        with self.assertRaises(OSError):
            owner.detached_read_boundary(runner,gate,events,CASES[0][0],CASES[0][1],'before')
        self.assertEqual(events[0]['status'],'STOPPED_DETACHED_READER_BOUNDARY')


class NewScopeTests(unittest.TestCase):
    def runner(self,fd=0):
        r=object.__new__(owner.StreamingRunner)
        r.work,r.output,r.parent_output='work','output','complete'
        r.current_open_unlinked=fd;r.peak_work_bytes=r.peak_evidence_bytes=0
        r.check_clock_rss=lambda:None
        return r

    def test_new_scope_uses_sixteen_not_old_128_mib(self):
        r=self.runner(1)
        with patch.object(owner.previous,'live_bytes',lambda p,c: {'work':0,'output':0,'complete':16*2**20-1}[p]):
            with self.assertRaises(Refusal):r.check()

    def test_work_and_evidence_still_have_original_limits(self):
        for work,output,fd in ((8*2**20-1,0,1),(0,2*2**20,0)):
            r=self.runner(fd)
            with patch.object(owner.previous,'live_bytes',lambda p,c: {'work':work,'output':output,'complete':work+output}[p]):
                with self.assertRaises(Refusal):r.check()

    def test_live_peak_and_unlinked_charged(self):
        r=self.runner(5)
        with patch.object(owner.previous,'live_bytes',lambda p,c: {'work':7,'output':11,'complete':18}[p]):r.check()
        self.assertEqual((r.peak_work_bytes,r.peak_evidence_bytes),(12,11))

    def test_new_and_inherited_coverage_both_declared(self):
        self.assertEqual(owner.SOURCE_COUNT,282)
        self.assertTrue(set(owner.previous.PURE_MODULES).issubset(owner.PURE_MODULES))
        self.assertEqual(len(owner.PURE_MODULES),len(set(owner.PURE_MODULES)))
        for name in ('test_prefix_forward_terminal_native','test_a1b2a3_terminal_readback',
                     'test_a1b2a3_terminal_binding_resources','test_prefix_forward_terminal_entry'):
            self.assertIn(name,owner.PURE_MODULES)

    def test_pool_prospective_and_final_reserve_kept(self):
        gate=object.__new__(owner.Gate)
        gate.base={};gate.unlinked=7;gate.binary_registry={};gate.clock=lambda:None
        gate.peak_pool=gate.peak_source_pool=0
        calls=[]
        def pool(n,**kw):
            calls.append((n,kw['open_unlinked_bytes']));return dict(current_bytes=100,current_source_bytes=80)
        with patch.object(owner.accounting,'pool_check',pool), \
             patch.object(owner.accounting,'live_projected',return_value={'gates':{'fresh':True,'source':True}}):
            gate.check(13);gate.check(17,final=True)
        self.assertEqual(calls,[(13+owner.FINAL_RESERVE,7),(17,7)])
        self.assertEqual((gate.peak_pool,gate.peak_source_pool),(100,80))


if __name__ == '__main__':
    unittest.main()
