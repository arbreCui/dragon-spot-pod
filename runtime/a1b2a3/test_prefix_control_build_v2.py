"""Pure resource-door and exceptional child tests; no compiler is launched."""
import argparse
import errno
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

import prefix_control_build_v2 as build


class Gate:
    def __init__(self):self.writes=[];self.checks=0;self.denied=False;self.observations=[]
    def authorize(self,*_):return {}
    def before_write(self,path,growth,category):
        self.writes.append((Path(path),growth,category))
        if self.denied:raise RuntimeError('mock resource envelope full')
    def checkpoint(self):self.checks+=1
    def observe_processes(self,rows):self.observations.append(rows)
    def finish(self,result):self.result=result


class WriteGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='prefix-build-v2-mock-')
        self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name).resolve();self.gate=Gate()
        self.popen=patch.object(build.subprocess,'Popen',side_effect=AssertionError('test cannot launch'))
        self.run=patch.object(build.subprocess,'run',side_effect=AssertionError('test cannot probe'))
        self.popen.start();self.run.start();self.addCleanup(self.popen.stop);self.addCleanup(self.run.stop)

    def test_all_gate_methods_required(self):
        for name in ('authorize','before_write','checkpoint','finish','observe_processes'):
            gate=Gate();setattr(gate,name,None)
            with self.subTest(name=name),self.assertRaisesRegex(RuntimeError,name):build.require_gate(gate)

    def test_rejected_new_write_has_no_side_effect(self):
        target=self.root/'source';self.gate.denied=True
        with self.assertRaisesRegex(RuntimeError,'envelope'):build.checked_write(self.gate,target,b'abc','export_source')
        self.assertFalse(target.exists());self.assertEqual(self.gate.writes,[(target,3,'export_source')])

    def test_rejected_replacement_preserves_previous_bytes(self):
        target=self.root/'source';target.write_bytes(b'original');self.gate.denied=True
        with self.assertRaises(RuntimeError):build.checked_write(self.gate,target,b'longer changed','build_source',exclusive=False)
        self.assertEqual(target.read_bytes(),b'original')

    def test_write_charges_growth_and_checks_after_mutation(self):
        target=self.root/'source';target.write_bytes(b'abc')
        build.checked_write(self.gate,target,b'1234567','build_source',exclusive=False)
        self.assertEqual(self.gate.writes,[(target,4,'build_source')]);self.assertEqual(self.gate.checks,1)

    def test_exclusive_existing_write_is_refused_without_reservation(self):
        target=self.root/'source';target.write_bytes(b'abc')
        with self.assertRaisesRegex(RuntimeError,'exclusive'):build.checked_write(self.gate,target,b'x','export_source')
        self.assertEqual(self.gate.writes,[]);self.assertEqual(target.read_bytes(),b'abc')

    def test_rejected_copy_preserves_existing_file(self):
        source=self.root/'source';source.write_bytes(b'new source')
        target=self.root/'target';target.write_bytes(b'old');self.gate.denied=True
        with self.assertRaises(RuntimeError):build.checked_copy(self.gate,source,target,'candidate')
        self.assertEqual(target.read_bytes(),b'old')

    def test_copy_records_actual_destination_and_identity(self):
        source=self.root/'source';source.write_bytes(b'complete source');target=self.root/'target'
        build.checked_copy(self.gate,source,target,'candidate')
        self.assertEqual(target.read_bytes(),source.read_bytes())
        self.assertEqual(self.gate.writes,[(target,len(source.read_bytes()),'candidate')])

    def test_symlink_and_dotdot_paths_refused(self):
        link=self.root/'link';link.symlink_to(self.root,target_is_directory=True)
        for path in (link/'bad',self.root/'notthere'/'..'/'bad'):
            with self.subTest(path=path),self.assertRaises(RuntimeError):build.clean_path(path)

    def test_recipe_proxy_gates_mkdir_source_write_copy_and_chmod(self):
        module=SimpleNamespace(ROOT=self.root,HERE=self.root,MANIFEST=self.root/'manifest')
        output=self.root/'build';source=self.root/'source';source.write_bytes(b'123')
        Guarded=build.install_write_gate(module,self.gate,output)
        root=Guarded(output);root.mkdir();folder=root/'source';folder.mkdir()
        target=folder/'a.f90';target.write_bytes(b'abcd');target.chmod(0o644)
        (root/'report').write_text('report')
        module.shutil.copyfile(source,root/'runtime')
        self.assertIn((Path(target),4,'build_source'),self.gate.writes)
        self.assertIn((output/'runtime',3,'build'),self.gate.writes)
        self.assertEqual((root/'report').read_text(),'report')
        self.assertIs(build.Path,Path)

    def test_recipe_proxy_refuses_write_outside_root(self):
        module=SimpleNamespace(ROOT=self.root,HERE=self.root,MANIFEST=self.root/'manifest')
        Guarded=build.install_write_gate(module,self.gate,self.root/'build')
        target=Guarded(self.root/'escape')
        with self.assertRaisesRegex(RuntimeError,'outside'):target.write_text('bad')
        self.assertFalse(target.exists())

    def test_source_plan_is_exactly_frozen_v1_and_no_new_hook(self):
        manifest,changed,proof=build.frozen.source_plan('hold-prefix')
        self.assertEqual(manifest['prefix_control_derivation']['builder'],build.pin(Path(build.frozen.__file__)))
        self.assertEqual(changed[build.frozen.FLU].count(build.frozen.CONFIGURE.encode()),1)
        self.assertTrue(all(p['inverse_exact_v1'] for p in proof.values()))


class Clock:
    def __init__(self):self.now=100.
    def __call__(self):return self.now
    def sleep(self,value):self.now+=value


class CompilerGCRecipeTests(unittest.TestCase):
    def setUp(self):
        self.base=['make','-j1','opt=-O2 -ffp-contract=off -fno-fast-math -g',
                   'FFLAGS=-fPIC -Wall -ffpe-summary=none',
                   'FFLAG77=-fPIC -Wall -frecord-marker=4 -ffpe-summary=none',
                   'CFLAGS=-fPIC','other=unchanged']
        self.compile=['gfortran','-O2','-ffp-contract=off','-fno-fast-math',
                      '-fcheck=all','-g','-c','some.f90','-o','some.o']

    def test_base_changes_only_two_exact_existing_gc_pairs(self):
        self.assertEqual(build.COMPILER_GC,('--param=ggc-min-expand=0','--param=ggc-min-heapsize=1024'))
        before=list(self.base)
        old=build.frozen.legacy().bounded_compiler_argv('base-libDragon.a',self.base)
        actual=build.tighter_compiler_argv('base-libDragon.a',self.base)
        self.assertEqual(self.base,before)
        restored=[value.replace(' '.join(build.COMPILER_GC),' '.join(build.PREVIOUS_GC)) for value in actual]
        self.assertEqual(restored,old)
        self.assertEqual(sum(value.count(build.COMPILER_GC[0]) for value in actual),2)
        self.assertEqual(sum(value.count(build.COMPILER_GC[1]) for value in actual),2)
        self.assertIn('opt=-O2 -ffp-contract=off -fno-fast-math -g0',actual)

    def test_overlay_and_compile_change_only_terminal_pair(self):
        for label in ('overlay-SPOT1P64','compile-tracking'):
            with self.subTest(label=label):
                old=build.frozen.legacy().bounded_compiler_argv(label,self.compile)
                actual=build.tighter_compiler_argv(label,self.compile)
                self.assertEqual(actual[:-2],old[:-2])
                self.assertEqual(actual[-2:],['--param=ggc-min-expand=0','--param=ggc-min-heapsize=1024'])
                self.assertEqual(actual[:-2],self.compile)

    def test_metadata_and_link_are_byte_for_byte_unchanged(self):
        for label,argv in (('fc-version',['gfortran','--version']),
                ('resource-before',['python','-B','-s','-S','audit.py']),
                ('link-Dragon',['gfortran','-O2','-ffp-contract=off','some.o','-o','Dragon']),
                ('sign-Dragon',['codesign','--force','--sign','-','Dragon'])):
            with self.subTest(label=label):self.assertEqual(build.tighter_compiler_argv(label,argv),argv)

    def assert_bad_legacy(self,label,raw):
        old=SimpleNamespace(bounded_compiler_argv=Mock(return_value=raw))
        with patch.object(build.frozen,'legacy',return_value=old):
            with self.assertRaises(RuntimeError):build.tighter_compiler_argv(label,[])

    def test_base_rejects_unknown_duplicate_missing_or_misplaced_gc(self):
        old=build.frozen.legacy().bounded_compiler_argv('base-libDragon.a',self.base)
        at=next(i for i,value in enumerate(old) if value.startswith('FFLAGS='))
        cases=[]
        unknown=list(old);unknown[at]=unknown[at].replace('ggc-min-expand=5','ggc-min-expand=4');cases.append(unknown)
        duplicate=list(old);duplicate[at]+=' '+build.PREVIOUS_GC[0];cases.append(duplicate)
        missing=list(old);missing[at]=missing[at].replace(' '+build.PREVIOUS_GC[1],'');cases.append(missing)
        cases.append([*old,'CXXFLAGS='+build.PREVIOUS_GC[0]])
        cases.append([*old,old[at]])
        for raw in cases:
            with self.subTest(raw=raw):self.assert_bad_legacy('base-libDragon.a',raw)

    def test_compile_rejects_unknown_duplicate_missing_or_extra_gc(self):
        old=build.frozen.legacy().bounded_compiler_argv('overlay-SPOT1P64',self.compile)
        cases=[old[:-2]+['--param=ggc-min-expand=4',old[-1]],
               old+[old[-1]],old[:-1],old[:-2]+['--param=other=1']+old[-2:],
               old[:-2]+['-Dggc-min-expand=5']+old[-2:]]
        for raw in cases:
            with self.subTest(raw=raw):self.assert_bad_legacy('overlay-SPOT1P64',raw)

    def test_legacy_still_rejects_preexisting_parameters_in_original_recipe(self):
        for label,argv in (('base-libDragon.a',self.base[:3]+[self.base[3]+' --param=unknown=1']+self.base[4:]),
                          ('overlay-SPOT1P64',self.compile+['--param=ggc-min-expand=1'])):
            with self.subTest(label=label),self.assertRaises(RuntimeError):build.tighter_compiler_argv(label,argv)


class CompilerOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='prefix-build-child-mock-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.work=self.root/'build';self.work.mkdir()
        (self.work/'logs').mkdir();(self.work/'tmp').mkdir()
        self.fc=self.root/'compiler';self.fc.write_bytes(b'not executable, mocked only')
        self.fc.chmod(0o755)
        self.gate=Gate();self.clock=Clock();self.pid=424242;self.killed=False
        self.wait_values=[(self.pid,0)];self.process=SimpleNamespace(pid=self.pid,returncode=None)
        self.patchers=[]
        def use(target,**kw):
            item=patch(target,**kw);self.patchers.append(item);return item.start()
        self.addCleanup(lambda:[p.stop() for p in reversed(self.patchers)])
        use('prefix_control_build_v2.time.monotonic',side_effect=self.clock)
        use('prefix_control_build_v2.time.sleep',side_effect=self.clock.sleep)
        use('prefix_control_build_v2.os.getpgid',side_effect=lambda pid:pid)
        use('prefix_control_build_v2.os.getpgrp',return_value=999)
        self.wait=use('prefix_control_build_v2.os.waitpid',side_effect=self.waitpid)
        self.killpg=use('prefix_control_build_v2.os.killpg',side_effect=self.mark_killed)
        self.kill=use('prefix_control_build_v2.os.kill',side_effect=self.mark_killed)
        self.popen=use('prefix_control_build_v2.subprocess.Popen',return_value=self.process)
        self.probe=use('prefix_control_build_v2.subprocess.run',side_effect=AssertionError('no real probe'))
        self.gate.tool_pins={'fc':build.tool_pin(self.fc)};self.gate.tool_aliases={'fc':self.fc}
        self.runner=build.CompileRunner(self.work,self.gate,{'fc':self.fc},self.clock())
        self.runner.check=Mock();self.runner.sample=Mock();self.runner.group=Mock(return_value={'state':'ABSENT'})
        self.env={key:'1' for key in build.ownership.THREADS};self.env['TMPDIR']=str(self.work/'tmp')

    def mark_killed(self,*_):self.killed=True
    def waitpid(self,pid,flags):
        self.assertEqual((pid,flags),(self.pid,os.WNOHANG))
        if self.killed:return self.pid,9
        item=self.wait_values.pop(0) if len(self.wait_values)>1 else self.wait_values[0]
        if isinstance(item,BaseException):raise item
        return item
    def run_child(self,label='fc-version',argv=None,**kwargs):
        return self.runner.run_command(label,argv or [self.fc,'--version'],cwd=self.work,env=self.env,**kwargs)

    def test_success_preserves_real_wait_status_and_cleanup(self):
        self.run_child();row=self.runner.commands[0]
        self.assertEqual((row['raw_status'],row['returncode']),(0,0))
        self.assertTrue(row['exit_status_observed']);self.assertTrue(row['cleanup']['cleanup_complete'])
        self.assertEqual(row['launch_attempts'],1);self.assertIsNone(self.runner.active)
        self.popen.assert_called_once();self.probe.assert_not_called()

    def test_constructor_exception_preserves_owned_child_and_raw_wait(self):
        with patch.object(build.ownership.reaping.OwnedChild,'__init__',side_effect=RuntimeError('bad constructor')):
            with self.assertRaisesRegex(RuntimeError,'bad constructor'):self.run_child()
        row=self.runner.commands[0];self.assertEqual(row['raw_status'],0)
        self.assertTrue(row['exit_status_observed']);self.assertIsNone(self.runner.pending_process)

    def test_cleanup_exception_preserves_error_and_reaped_exit(self):
        with patch.object(build.ownership.reaping,'cleanup_owned',side_effect=RuntimeError('cleanup bad')):
            with self.assertRaisesRegex(RuntimeError,'cleanup helper raised'):self.run_child()
        row=self.runner.commands[0];self.assertTrue(row['cleanup_helper_failed'])
        self.assertEqual((row['raw_status'],row['returncode']),(0,0))

    def test_resource_failure_signals_and_independently_reaps(self):
        self.wait_values=[(0,0)];self.runner.sample.side_effect=RuntimeError('RSS boundary')
        with self.assertRaisesRegex(RuntimeError,'RSS boundary'):self.run_child()
        row=self.runner.commands[0]
        self.assertEqual((row['raw_status'],row['returncode']),(9,-9))
        self.killpg.assert_called_once();self.assertTrue(row['cleanup']['cleanup_complete'])

    def test_unknown_exit_never_becomes_success(self):
        self.wait_values=[ChildProcessError(errno.ECHILD,'missing raw exit')]
        with self.assertRaisesRegex(RuntimeError,'raw compiler status unavailable'):self.run_child()
        row=self.runner.commands[0];self.assertIsNone(row['returncode']);self.assertIsNone(row['raw_status'])
        self.assertFalse(row['exit_status_observed']);self.assertFalse(row['cleanup']['cleanup_complete'])
        self.killpg.assert_not_called()
        with self.assertRaisesRegex(RuntimeError,'unresolved'):self.run_child()
        self.popen.assert_called_once()

    def test_spawn_failure_retains_no_child_receipt(self):
        self.popen.side_effect=OSError('spawn refused')
        with self.assertRaisesRegex(OSError,'spawn refused'):self.run_child()
        row=self.runner.commands[0];self.assertTrue(row['cleanup']['no_child_created'])
        self.assertEqual(row['launch_attempts'],1);self.assertIsNone(row['returncode'])

    def test_unverified_isolation_still_attempts_raw_reap_without_signal(self):
        with patch.object(build.os,'getpgid',side_effect=PermissionError('denied')):
            with self.assertRaisesRegex(RuntimeError,'ownership unavailable'):self.run_child()
        self.assertTrue(self.runner.commands[0]['exit_status_observed'])
        self.killpg.assert_not_called();self.kill.assert_not_called();self.runner.sample.assert_not_called()

    def test_changed_compiler_refused_before_spawn(self):
        self.fc.write_bytes(b'changed tool')
        with self.assertRaisesRegex(RuntimeError,'identity changed'):self.run_child()
        self.popen.assert_not_called()

    def test_installed_compiler_hardlinks_are_pinned_and_permitted(self):
        alias=self.root/'compiler-hardlink';os.link(self.fc,alias)
        self.gate.tool_pins={'fc':build.tool_pin(self.fc)}
        runner=build.CompileRunner(self.work,self.gate,{'fc':self.fc},self.clock())
        self.assertEqual(runner.tool_pins[str(self.fc)]['identity'][3],2)
        self.assertEqual(build.tool_pin(alias)['sha256'],build.tool_pin(self.fc)['sha256'])

    def test_tool_identity_and_alias_must_match_authorization(self):
        alias=self.root/'compiler-alias';alias.symlink_to(self.fc)
        self.gate.tool_pins={'fc':build.tool_pin(self.fc)}
        with self.assertRaisesRegex(RuntimeError,'invocation alias'):
            build.CompileRunner(self.work,self.gate,{'fc':alias},self.clock())
        self.gate.tool_pins['fc']['sha256']='0'*64
        with self.assertRaisesRegex(RuntimeError,'resource authorization'):
            build.CompileRunner(self.work,self.gate,{'fc':self.fc},self.clock())
        self.popen.assert_not_called()

    def test_active_group_retained_until_independent_closeout(self):
        groups=[]
        def construct(child,process,role):
            groups.append(self.gate.active_pgid)
            return original(child,process,role)
        original=build.ownership.reaping.OwnedChild.__init__
        with patch.object(build.ownership.reaping.OwnedChild,'__init__',new=construct):self.run_child()
        self.assertEqual(groups,[self.pid]);self.assertIsNone(self.gate.active_pgid)

    def test_native_runtime_and_nonallowlisted_tools_refused(self):
        for name in ('Dragon','white_tracking','unexpected'):
            path=self.work/name;path.write_bytes(b'never run')
            with self.subTest(name=name),self.assertRaises(RuntimeError):self.run_child(argv=[path])
        self.popen.assert_not_called()

    def test_metadata_probe_is_capped_at_20s(self):
        self.wait_values=[(0,0)];self.runner.sample.side_effect=lambda:self.clock.sleep(20.01)
        with self.assertRaisesRegex(TimeoutError,'wall deadline'):self.run_child(timeout=120)
        row=self.runner.commands[0];self.assertEqual(row['timeout_seconds'],20)
        self.assertEqual((row['raw_status'],row['returncode']),(9,-9))

    def test_base_make_keeps_recipe_and_uses_remaining_host_budget(self):
        argv=[self.fc,'-j1','opt=-O2 -ffp-contract=off -fno-fast-math -g',
              'FFLAGS=-fPIC','FFLAG77=-fPIC']
        self.run_child(label='base-libDragon.a',argv=argv,timeout=900)
        row=self.runner.commands[0]
        self.assertEqual(row['timeout_seconds'],298)
        self.assertIn('opt=-O2 -ffp-contract=off -fno-fast-math -g0',row['argv'])
        self.assertEqual(row['original_recipe_argv'],list(map(str,argv)))
        self.assertEqual(sum(arg.count(build.COMPILER_GC[0]) for arg in row['argv']),2)
        self.assertEqual(sum(arg.count(build.COMPILER_GC[1]) for arg in row['argv']),2)
        self.assertFalse(any(old in arg for old in build.PREVIOUS_GC for arg in row['argv']))

    def test_deck_stdin_and_nonsinglethread_environment_refused(self):
        with self.assertRaisesRegex(RuntimeError,'runtime stdin'):self.run_child(data='deck')
        self.env['OMP_NUM_THREADS']='2'
        with self.assertRaisesRegex(RuntimeError,'single-thread'):self.run_child()
        self.popen.assert_not_called()

    def test_compiler_tmpdir_must_be_charged_build_tree(self):
        self.env['TMPDIR']=str(self.root)
        with self.assertRaisesRegex(RuntimeError,'TMPDIR'):self.run_child()
        self.popen.assert_not_called()

    def make_active_for_fd(self):
        child=build.ownership.reaping.OwnedChild(self.process,'compiler')
        self.runner.active=child;self.runner.pending_process=self.process
        self.gate.active_pgid=self.pid
        return child

    def test_fd_callback_raw_terminal_keeps_active_until_independent_cleanup(self):
        child=self.make_active_for_fd()
        observed=self.gate.reap_owned_for_fd(self.pid)
        self.assertEqual((observed['pid'],observed['state'],observed['raw_status'],observed['returncode']),
                         (self.pid,'REAPED',0,0))
        self.assertTrue(observed['reaped']);self.assertTrue(observed['exit_status_observed'])
        self.assertIs(self.runner.active,child);self.assertIs(self.runner.pending_process,self.process)
        self.assertEqual(self.gate.active_pgid,self.pid)
        self.assertEqual(observed['events'][-1]['stage'],'resource_fd_unavailable')
        closed=self.runner.close_active('after_resource_raw_wait')
        self.assertTrue(closed['cleanup_complete']);self.assertIsNone(self.runner.active)
        self.assertIsNone(self.gate.active_pgid)

    def test_fd_callback_running_is_not_a_closed_descriptor_proof(self):
        self.wait_values=[(0,0)];child=self.make_active_for_fd()
        observed=self.gate.reap_owned_for_fd(self.pid)
        self.assertEqual(observed['state'],'RUNNING');self.assertFalse(observed['reaped'])
        self.assertFalse(observed['exit_status_observed']);self.assertIsNone(observed['raw_status'])
        self.assertIs(self.runner.active,child);self.killpg.assert_not_called()

    def test_fd_callback_never_polls_other_pid_or_missing_child(self):
        self.assertIsNone(self.gate.reap_owned_for_fd(self.pid))
        child=self.make_active_for_fd()
        for pid in (self.pid+1,True,'424242',None):
            with self.subTest(pid=pid):self.assertIsNone(self.gate.reap_owned_for_fd(pid))
        self.wait.assert_not_called();self.assertIs(self.runner.active,child)

    def test_fd_callback_unknown_raw_status_remains_unknown(self):
        self.wait_values=[ChildProcessError(errno.ECHILD,'raw status unavailable')]
        child=self.make_active_for_fd();observed=self.gate.reap_owned_for_fd(self.pid)
        self.assertEqual(observed['state'],'UNKNOWN');self.assertFalse(observed['reaped'])
        self.assertFalse(observed['exit_status_observed']);self.assertIsNone(observed['raw_status'])
        self.assertIsNone(observed['returncode']);self.assertIs(self.runner.active,child)
        self.killpg.assert_not_called();self.kill.assert_not_called()

    def test_fd_callback_signal_exit_keeps_exact_nonzero_raw_status(self):
        self.wait_values=[(self.pid,9)];self.make_active_for_fd()
        observed=self.gate.reap_owned_for_fd(self.pid)
        self.assertEqual((observed['state'],observed['raw_status'],observed['returncode']),('REAPED',9,-9))
        self.assertTrue(observed['reaped']);self.assertTrue(observed['exit_status_observed'])

    def test_fd_callback_wait_permission_error_is_not_zero_or_terminal(self):
        self.wait_values=[PermissionError(errno.EPERM,'raw wait denied')]
        child=self.make_active_for_fd();observed=self.gate.reap_owned_for_fd(self.pid)
        self.assertEqual(observed['state'],'ERROR');self.assertFalse(observed['reaped'])
        self.assertFalse(observed['exit_status_observed']);self.assertIsNone(observed['raw_status'])
        self.assertIs(self.runner.active,child);self.killpg.assert_not_called()


if __name__=='__main__':unittest.main()
