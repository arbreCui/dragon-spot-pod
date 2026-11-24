"""Artificial process tables and mocked children only; never starts a child."""
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import a1b2a3_equation_execution_process as p


def reject_process(event,args):
    if event.startswith(('subprocess.','os.exec','os.spawn','os.fork','os.posix_spawn')) or event in ('os.system','os.killpg'):
        raise RuntimeError('tests prohibit real process launch or signals')


sys.addaudithook(reject_process)


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='spot-equation-process-mock-')
        self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()
        self.env={name:'1' for name in p.THREAD_KEYS}
        self.env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PATH='/usr/bin:/bin',HOME='${HOME}',LANG='C',LC_ALL='C')
        self.python={'path':'${HOME}/Projects/_tools/envs/openmc-dev/bin/python3.12'}
        self.ps={'path':'/bin/ps'}
        self.args=[self.python['path'],'-B','-s','-S','/synthetic/launcher.py']
        self.now=1000.;self.children=[];self.events=[]
        self.finished_on_wait=True;self.rss=100*2**20;self.cpu=0.1;self.extra=False
        self.popen_failure=None;self.sample_failure=None;self.check_failure=None
        self.patches=[]
        for target,value in (
            ('verify_tool',lambda *a,**k: Path(a[0]['path'])),
            ('sample_tree',self.sample),('group_absent',self.absent),('kill_group',self.kill),
            ('_NATIVE_ATTEMPTED',False)):
            item=patch.object(p,target,value);item.start();self.patches.append(item)
        for obj,target,value in ((p.subprocess,'Popen',self.launch),(p.os,'getpgid',lambda pid:pid),
                             (p.time,'monotonic',lambda:self.now)):
            item=patch.object(obj,target,value);item.start();self.patches.append(item)
        self.addCleanup(lambda:[item.stop() for item in reversed(self.patches)])

    def checkpoint(self):
        if self.check_failure and self.children: raise self.check_failure

    def launch(self,argv,**kwargs):
        index=len(self.children)
        if self.popen_failure==index: raise OSError('synthetic launch refusal')
        outer=self
        class Child:
            pid=200001+index
            returncode=None
            def poll(self): return self.returncode
            def wait(self,timeout=None):
                if self.returncode is not None: return self.returncode
                if index==1 or outer.finished_on_wait:
                    self.returncode=0;return 0
                outer.now+=timeout
                raise subprocess.TimeoutExpired(argv,timeout)
            def kill(self): self.returncode=-9
        child=Child();self.children.append(child);self.events.append(('launch',index,argv,kwargs))
        return child

    def absent(self,pid):
        return next((c.returncode is not None for c in self.children if c.pid==pid),True)

    def kill(self,pid):
        self.events.append(('kill',pid))
        next(c for c in self.children if c.pid==pid).returncode=-9

    def sample(self,*args):
        if self.sample_failure: raise self.sample_failure
        rows=[dict(pid=os.getpid(),ppid=1,rss_bytes=30*2**20,cpu_seconds=1),
              dict(pid=200001,ppid=os.getpid(),rss_bytes=60*2**20,cpu_seconds=self.cpu),
              dict(pid=200002,ppid=os.getpid(),rss_bytes=10*2**20,cpu_seconds=0.1)]
        if self.extra: rows.append(dict(pid=200003,ppid=200001,rss_bytes=1024,cpu_seconds=0.1))
        return dict(root_pid=os.getpid(),rss_bytes=self.rss,processes=rows,process_count=len(rows))

    def run_monitor(self,role='native_once',wall=20):
        return p.monitor_bounded(self.args,self.root,None,self.root/'run.log',999.,wall,
            self.checkpoint,self.env,python_pin=self.python,ps_pin=self.ps,role=role)

    def test_01_tree_sums_host_children_and_grandchildren(self):
        result=p.parse_process_table('10 1 11 0:01.23\n11 10 20 01:02.00\n12 11 30 0:00.04\n13 1 999 0:00.00\n',10)
        self.assertEqual(result['rss_bytes'],61*1024)
        self.assertEqual([r['pid'] for r in result['processes']],[10,11,12])

    def test_02_cpu_time_formats_and_invalid_values(self):
        for text,wanted in [('0:00.25',.25),('12:34.50',754.5),('2:03:04.1',7384.1),('1-02:03:04',93784)]:
            self.assertAlmostEqual(p.cpu_seconds(text),wanted)
        for text in ('NaN','1:60.0','1:01:60','-1:00','1-01:00'):
            with self.assertRaises(p.Refusal): p.cpu_seconds(text)

    def test_03_ps_missing_owner_duplicate_or_bad_fields_refuse(self):
        for text in ('11 1 3 0:00.0\n','10 1 2 0:00.0\n10 1 3 0:00.0\n','10 1 -2 0:00.0\n','10 1 2\n'):
            with self.assertRaises(p.Refusal): p.parse_process_table(text,10)

    def test_04_same_pid_completion_and_watcher_cleanup(self):
        report=self.run_monitor()
        self.assertEqual(report['status'],'PASS_EXIT_ZERO');self.assertEqual(report['pid'],200001)
        self.assertTrue(report['group_absent']);self.assertEqual(report['watcher_returncode'],0)
        self.assertTrue(report['claim_not_handled']);self.assertEqual(len(self.children),2)
        self.assertFalse(report['cpu_limit_verified_by_monitor'])

    def test_05_native_second_invocation_refuses_before_spawn(self):
        self.run_monitor()
        with self.assertRaises(p.Refusal): self.run_monitor()
        self.assertEqual(len(self.children),2)

    def test_06_launch_failure_consumes_once_without_retry(self):
        self.popen_failure=0;report=self.run_monitor()
        self.assertEqual(report['status'],'STOPPED_NO_RETRY');self.assertIn('launch refusal',report['reason'])
        self.assertTrue(report['native_launcher_attempted']);self.assertTrue(report['group_absent'])
        (self.root/'run.log').unlink()
        with self.assertRaisesRegex(p.Refusal,'already consumed'): self.run_monitor()

    def test_07_watcher_launch_failure_kills_workload(self):
        self.popen_failure=1;report=self.run_monitor()
        self.assertTrue(report['group_absent']);self.assertEqual(report['returncode'],-9)
        self.assertEqual(len(self.children),1)

    def test_08_whole_host_tree_rss_cap_stops_even_small_workload(self):
        self.rss=p.RSS_CAP;report=self.run_monitor()
        self.assertEqual(report['sampled_host_tree_peak_bytes'],p.RSS_CAP)
        self.assertIn('subtree 512',report['reason']);self.assertEqual(report['returncode'],-9)

    def test_09_sample_failure_is_not_ignored(self):
        self.sample_failure=PermissionError('ps denied');report=self.run_monitor()
        self.assertIn('ps denied',report['reason']);self.assertTrue(report['group_absent'])

    def test_10_absolute_wall_deadline_kills_without_new_attempt(self):
        self.finished_on_wait=False;report=self.run_monitor()
        self.assertEqual(report['reason'],'WALL_CAP');self.assertAlmostEqual(report['elapsed_seconds'],20)
        self.assertEqual(len(self.children),2);self.assertEqual(report['returncode'],-9)

    def test_11_cpu_observation_limit_stops_native(self):
        self.cpu=20.;report=self.run_monitor()
        self.assertEqual(report['reason'],'CPU_CAP');self.assertEqual(report['returncode'],-9)

    def test_12_workload_descendant_is_rejected(self):
        self.extra=True;report=self.run_monitor()
        self.assertIn('unexpected workload descendant',report['reason'])
        self.assertTrue(report['group_absent'])

    def test_13_host_checkpoint_exception_cleans_child(self):
        self.check_failure=RuntimeError('disk grew');report=self.run_monitor()
        self.assertIn('disk grew',report['reason']);self.assertTrue(report['group_absent'])

    def test_14_probe_uses_same_host_tree_and_consumes_no_native_attempt(self):
        report=p.preflight_probe(self.python,self.ps,self.root,999.,self.checkpoint,self.env)
        self.assertEqual(report['status'],'PASS_SAME_HOST_PERMISSION_PREFLIGHT')
        self.assertFalse(report['execution_claim_created']);self.assertFalse(report['native_started'])
        self.assertEqual(report['owner_pid'],os.getpid());self.assertFalse(p._NATIVE_ATTEMPTED)
        self.assertFalse((self.root/'run.log').exists());self.assertTrue(report['group_absent'])

    def test_15_failed_probe_has_report_and_does_not_retry(self):
        self.sample_failure=PermissionError('ps scope denied')
        with self.assertRaises(p.ProbeRefusal) as error:
            p.preflight_probe(self.python,self.ps,self.root,999.,self.checkpoint,self.env)
        self.assertEqual(error.exception.report['status'],'STOPPED_NO_RETRY')
        self.assertEqual(len(self.children),2);self.assertFalse(p._NATIVE_ATTEMPTED)

    def test_16_readonly_child_does_not_consume_native_once(self):
        report=self.run_monitor('readonly_check',30)
        self.assertEqual(report['status'],'PASS_EXIT_ZERO');self.assertFalse(p._NATIVE_ATTEMPTED)

    def test_17_environment_injection_or_threads_refuse_prelaunch(self):
        for name,value in [('OMP_NUM_THREADS','2'),('DYLD_INSERT_LIBRARIES','x'),('PYTHONPATH','/tmp')]:
            env=dict(self.env);env[name]=value
            with self.assertRaises(p.Refusal):
                p.validate_request(self.args,self.root,None,self.root/'new.log',999.,20,
                    self.checkpoint,env,self.python,self.ps,'native_once')
        self.assertEqual(self.children,[])

    def test_18_invalid_native_caps_and_insufficient_host_time_refuse(self):
        for cap,started in ((21,999.),(True,999.),(20,710.)):
            with self.assertRaises(p.Refusal):
                p.validate_request(self.args,self.root,None,self.root/'new.log',started,cap,
                    self.checkpoint,self.env,self.python,self.ps,'native_once')

    def test_19_existing_log_and_symlink_stdin_reject_prelaunch(self):
        log=self.root/'run.log';log.write_bytes(b'KEEP')
        with self.assertRaises(p.Refusal): self.run_monitor()
        self.assertEqual(log.read_bytes(),b'KEEP');self.assertFalse(p._NATIVE_ATTEMPTED)
        target=self.root/'input';target.write_bytes(b'x');link=self.root/'link';link.symlink_to(target)
        with self.assertRaises(p.Refusal):
            p.validate_request(self.args,self.root,link,self.root/'new.log',999.,20,
                self.checkpoint,self.env,self.python,self.ps,'native_once')

    def test_20_watcher_pipe_eof_kills_only_target_group(self):
        with patch.object(p,'group_absent',return_value=False),patch.object(p.select,'select',return_value=([9],[],[])),\
             patch.object(p.os,'read',return_value=b''),patch.object(p.os,'close') as close,\
             patch.object(p,'kill_group') as kill:
            p.watch_parent(9,200001,1020.)
        kill.assert_called_once_with(200001);close.assert_called_once_with(9)

    def test_21_watcher_deadline_kills_without_waiting_for_owner(self):
        with patch.object(p,'group_absent',return_value=False),patch.object(p.select,'select') as select,\
             patch.object(p.os,'close'),patch.object(p,'kill_group') as kill:
            p.watch_parent(9,200001,999.)
        select.assert_not_called();kill.assert_called_once_with(200001)

    def test_22_ps_denial_or_oversize_is_not_a_zero_sample(self):
        for value in (types.SimpleNamespace(returncode=1,stderr='Denied',stdout=''),
                      types.SimpleNamespace(returncode=0,stderr='',stdout='x'*(p.PS_OUTPUT_CAP+1))):
            with patch.object(p.subprocess,'run',return_value=value),self.assertRaises(p.Refusal):
                # setUp replaces sample_tree; invoke the original captured below.
                ORIGINAL_SAMPLE(self.ps,os.getpid(),1020.)

    def test_23_ps_root_owner_and_mode_are_distinct_from_project_files(self):
        value=types.SimpleNamespace(st_mode=0o104755,st_uid=0,st_nlink=1)
        p.require_tool_stat('/bin/ps',value,'ps')
        for key,bad in [('st_uid',os.getuid()),('st_nlink',2),('st_mode',0o100777),('st_mode',0o100644)]:
            altered=copy.copy(value);setattr(altered,key,bad)
            with self.subTest(key=key),self.assertRaises(p.Refusal): p.require_tool_stat('/bin/ps',altered,'ps')

    def test_24_python_fixed_approved_hardlink_exception_is_narrow(self):
        value=types.SimpleNamespace(st_mode=0o100755,st_uid=os.getuid(),st_nlink=2)
        p.require_tool_stat(self.python['path'],value,'python')
        for path in ('/tmp/python',self.python['path']+'.other'):
            with self.assertRaises(p.Refusal): p.require_tool_stat(path,value,'python')
        value.st_nlink=3
        with self.assertRaises(p.Refusal): p.require_tool_stat(self.python['path'],value,'python')

    def test_25_final_log_cap_is_checked_even_on_zero_exit(self):
        original=self.launch
        def launch(argv,**kwargs):
            child=original(argv,**kwargs)
            if len(self.children)==1:
                kwargs['stdout'].truncate(p.LOG_CAP)
                child.returncode=0
            return child
        with patch.object(p.subprocess,'Popen',side_effect=launch): report=self.run_monitor()
        self.assertEqual(report['status'],'STOPPED_NO_RETRY')
        self.assertIn('final log cap',report['reason'])

    def test_26_tool_change_after_exit_cannot_report_pass(self):
        def verify(*args,**kwargs):
            if self.children and all(child.returncode is not None for child in self.children):
                raise p.Refusal('tool replaced during run')
            return Path(args[0]['path'])
        with patch.object(p,'verify_tool',side_effect=verify): report=self.run_monitor()
        self.assertEqual(report['status'],'STOPPED_NO_RETRY')
        self.assertIn('tool replaced',report['reason'])

    def test_27_open_unlinked_callback_gets_only_live_owned_pids(self):
        seen=[]
        def check(): pass
        check.observe_processes=seen.append
        original_sample=self.sample
        def sample(*args):
            value=original_sample(*args)
            value['processes'].append(dict(pid=200004,ppid=os.getpid(),rss_bytes=1024,cpu_seconds=.1))
            return value
        with patch.object(p,'sample_tree',side_effect=sample):
            report=p.monitor_bounded(self.args,self.root,None,self.root/'run.log',999.,20,
                check,self.env,python_pin=self.python,ps_pin=self.ps,role='native_once')
        self.assertEqual(report['status'],'PASS_EXIT_ZERO');self.assertEqual(len(seen),1)
        self.assertEqual(seen[0]['owned_live_pids'],sorted([os.getpid(),200001,200002]))
        self.assertNotIn(200004,[r['pid'] for r in seen[0]['processes']])
        self.assertTrue(seen[0]['rss_bytes_is_entire_sampled_host_subtree'])

    def test_28_open_unlinked_callback_failure_kills_payload(self):
        def check(): pass
        def observe(snapshot): raise p.Refusal('deleted open file exceeds reserve')
        check.observe_processes=observe
        report=p.monitor_bounded(self.args,self.root,None,self.root/'run.log',999.,20,
            check,self.env,python_pin=self.python,ps_pin=self.ps,role='native_once')
        self.assertIn('deleted open file',report['reason']);self.assertTrue(report['group_absent'])


ORIGINAL_SAMPLE=p.sample_tree

if __name__=='__main__': unittest.main()
