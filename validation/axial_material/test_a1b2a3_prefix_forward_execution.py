"""Owner orchestration checks using temporary files and mocked process APIs."""
from contextlib import ExitStack
import gzip
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import a1b2a3_prefix_forward_execution as r


class BudgetTests(unittest.TestCase):
    def environment(self, *, now=101., rss=32*2**20, threads=1):
        stack=ExitStack()
        stack.enter_context(patch.object(r.time,'monotonic',return_value=now))
        stack.enter_context(patch.object(r.resource,'getrusage',return_value=SimpleNamespace(ru_maxrss=rss)))
        stack.enter_context(patch.object(r.threading,'active_count',return_value=threads))
        return stack

    def test_original_owner_clock_and_limits_are_preserved(self):
        with self.environment(): facts=r.Budget(100.).facts()
        self.assertEqual(facts['shared_owner_started'],100.)
        self.assertEqual(facts['elapsed_seconds'],1.)
        self.assertEqual((facts['host_seconds'],facts['work_seconds'],facts['rss_bytes'],facts['threads']),
                         (300,290,512*2**20,1))

    def test_time_rss_thread_and_future_start_refused(self):
        for changes in (dict(now=390.),dict(now=99.),dict(rss=512*2**20),dict(threads=2)):
            with self.subTest(changes=changes),self.environment(**changes),self.assertRaises(ValueError):
                r.Budget(100.).host_only()

    def test_finalization_keeps_original_clock_and_299_second_terminal_margin(self):
        check=r.Budget(100.)
        with self.environment(now=395.),self.assertRaises(ValueError):check.host_only()
        check.finalizing=True
        with self.environment(now=395.):check.host_only()
        self.assertEqual(check.started,100.)
        with self.environment(now=399.),self.assertRaises(ValueError):check.host_only()

    def test_live_refusal_and_observed_unlinked_peak(self):
        check=r.Budget(100.)
        with patch.object(check,'host_only'),patch.object(r.accounting,'owned_open_unlinked',
                side_effect=[dict(bytes=99),dict(bytes=50)]) as observe:
            check.observe_processes(dict(processes=[dict(pid=1),dict(pid=2)],ps_pid=2))
            check.observe_processes(dict(processes=[dict(pid=1)],ps_pid=None))
        self.assertEqual(check.peak_unlinked,99);self.assertEqual(check.live_samples,2)
        self.assertEqual(check.observed_pids,{1});self.assertEqual(observe.call_args_list[0].args[0],[1])
        check.resource_report={}
        with patch.object(check,'host_only'),patch.object(r,'tree_bytes',return_value=0),\
             patch.object(r.shutil,'disk_usage',return_value=SimpleNamespace(free=1000)),\
             patch.object(r.accounting,'light_usage',return_value=dict(gates={'fresh':False})),\
             self.assertRaises(ValueError):check()

    def test_full_accounting_temporarily_suspends_live_recursion_and_restores_state(self):
        check=r.Budget(100.);old={'retained':True};check.resource_report=old
        def collect(callback,**kwargs):
            self.assertIsNone(check.resource_report);self.assertEqual(kwargs['owner_started'],100.)
            return dict(budget_blocks=[],gates={'fresh':True})
        with patch.object(r.accounting,'collect_evidence',side_effect=collect):
            result=r.full_resources(check,'before-output')
        self.assertIs(check.resource_report,old);self.assertTrue(result['gates']['fresh'])
        with patch.object(r.accounting,'collect_evidence',side_effect=ValueError('blocked')),self.assertRaises(ValueError):
            r.full_resources(check,'output-present')
        self.assertIs(check.resource_report,old)


class FileTests(unittest.TestCase):
    def test_copy_preserves_bytes_and_source_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();source=root/'input';target=root/'copy'
            source.write_bytes(b'input\x00data'*(150000));before=r.pin(source)
            copied=r.copy_input(before,target,lambda:None)
            self.assertEqual((copied['sha256'],copied['size_bytes']),(before['sha256'],before['size_bytes']))
            self.assertEqual(r.pin(source),before);self.assertEqual(target.read_bytes(),source.read_bytes())

    def test_existing_copy_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();source=root/'input';target=root/'copy'
            source.write_bytes(b'input');target.write_bytes(b'keep')
            with self.assertRaises(ValueError):r.copy_input(r.pin(source),target,lambda:None)
            self.assertEqual(target.read_bytes(),b'keep')

    def test_copy_refuses_changed_original_or_mismatched_destination(self):
        for mode in ('source','destination'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp).resolve();source=root/'input';target=root/'copy';source.write_bytes(b'input')
                original=r.pin(source)
                if mode=='source':
                    source.write_bytes(b'changed')
                    with self.assertRaises(ValueError):r.copy_input(original,target,lambda:None)
                    self.assertFalse(target.exists())
                else:
                    with patch.object(r,'pin',return_value=dict(sha256='wrong',size_bytes=5)),self.assertRaises(ValueError):
                        r.copy_input(original,target,lambda:None)

    def test_publish_flat_exclusive_and_complete_control_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            control=Path(tmp).resolve()
            with patch.object(r,'C',control):
                value=r.publish('EXEC_TEST.json',dict(ok=True));saved=(control/'EXEC_TEST.json').read_bytes()
                self.assertEqual(value['path'],str(control/'EXEC_TEST.json'))
                self.assertEqual(json.loads(saved),dict(ok=True))
                with self.assertRaises(FileExistsError):r.publish('EXEC_TEST.json',dict(ok=False))
                self.assertEqual((control/'EXEC_TEST.json').read_bytes(),saved)
                for name in ('../other.json','sub/other.json','EXEC_TEST.txt'):
                    with self.subTest(name=name),self.assertRaises(ValueError):r.publish(name,{})
                (control/'filler').write_bytes(b'x'*r.LIMITS['control_bytes'])
                with self.assertRaises(ValueError):r.publish('EXEC_FULL.json',{})
                self.assertFalse((control/'EXEC_FULL.json').exists())

    def test_publish_rechecks_control_growth_before_return(self):
        with tempfile.TemporaryDirectory() as tmp:
            control=Path(tmp).resolve();filler=control/'concurrent-growth'
            def check():
                if not filler.exists():filler.write_bytes(b'x'*r.LIMITS['control_bytes'])
            with patch.object(r,'C',control),self.assertRaises(ValueError):r.publish('EXEC_GROWTH.json',{},check)

    def test_analysis_publication_keeps_full_arrays_and_is_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp).resolve();(out/'context').mkdir();(out/'context/input').write_bytes(b'kept')
            value=dict(groups=list(range(1,371)),original_residual=[.1]*370,control_residual=[.01]*370)
            with patch.object(r,'OUT',out):
                saved=r.publish_analysis(value,lambda:None);path=out/'ANALYSIS.json.gz';before=path.read_bytes()
                self.assertEqual(saved['path'],str(path))
                self.assertEqual(json.loads(gzip.decompress(before)),value)
                with self.assertRaises(FileExistsError):r.publish_analysis(dict(replacement=True),lambda:None)
                self.assertEqual(path.read_bytes(),before)
                self.assertEqual((out/'context/input').read_bytes(),b'kept')

    def test_analysis_prewrite_gate_counts_complete_128_mib_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp).resolve();(out/'context').mkdir();filler=out/'context/retained'
            # Sparse logical bytes exercise the exact 128 MiB boundary without
            # allocating a 128 MiB Python object or physical test payload.
            size=r.LIMITS['output_bytes']-len(gzip.compress(b'{}\n',mtime=0))
            with filler.open('wb') as stream:stream.truncate(size)
            with patch.object(r,'OUT',out),self.assertRaises(ValueError):r.publish_analysis({},lambda:None)
            self.assertFalse((out/'ANALYSIS.json.gz').exists())
            self.assertEqual(filler.stat().st_size,size)

    def test_analysis_postwrite_gate_rechecks_complete_output_growth(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp).resolve();(out/'context').mkdir();filler=out/'context/concurrent-growth'
            def check():
                if not filler.exists():
                    with filler.open('wb') as stream:stream.truncate(r.LIMITS['output_bytes'])
            with patch.object(r,'OUT',out),self.assertRaises(ValueError):r.publish_analysis({},check)
            self.assertTrue((out/'ANALYSIS.json.gz').exists())
            self.assertEqual(filler.stat().st_size,128*2**20)

    def test_tree_rejects_links_and_counts_nested_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();(root/'nested').mkdir();source=root/'nested/input';source.write_bytes(b'123')
            self.assertEqual(r.tree_bytes(root),3)
            (root/'link').symlink_to(source)
            with self.assertRaises(ValueError):r.tree_bytes(root)


class AuthorizationTests(unittest.TestCase):
    def check(self):
        return SimpleNamespace(started=100.,resource_report=None)

    def no_process(self,stack):
        root=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        control=root/'control';control.mkdir();out=root/'output';out.mkdir()
        stack.enter_context(patch.object(r,'C',control));stack.enter_context(patch.object(r,'OUT',out))
        stack.enter_context(patch.object(r,'CONTEXT',out/'context'))
        stack.enter_context(patch.object(r,'resource_authorization',return_value={'resource':1}))
        probe=stack.enter_context(patch.object(r.process,'preflight_probe'))
        monitor=stack.enter_context(patch.object(r.process,'monitor_bounded'))
        publish=stack.enter_context(patch.object(r,'publish'))
        return probe,monitor,publish

    def test_run_missing_authorization_cannot_declare_claim_or_spawn(self):
        with ExitStack() as stack:
            probe,monitor,publish=self.no_process(stack)
            stack.enter_context(patch.object(r,'load',return_value=dict(authorization_path='/fixture/missing')))
            stack.enter_context(patch.object(r.fd,'validate_shape'))
            stack.enter_context(patch.object(r,'pin',side_effect=FileNotFoundError('missing authorization')))
            with self.assertRaises(FileNotFoundError):r.run({'path':'/fixture/plan'},self.check())
            for action in (probe,monitor,publish):action.assert_not_called()

    def test_readonly_authorization_or_changed_source_cannot_start_run(self):
        for mode in ('readonly','source'):
            with self.subTest(mode=mode),ExitStack() as stack:
                probe,monitor,publish=self.no_process(stack)
                plan=dict(authorization_path='/fixture/auth',source_pins={})
                stack.enter_context(patch.object(r,'load',side_effect=[plan,{}]))
                stack.enter_context(patch.object(r,'pin',return_value={'path':'/fixture/auth'}))
                stack.enter_context(patch.object(r.fd,'validate_shape'))
                if mode=='source':
                    stack.enter_context(patch.object(r.fd,'validate_authorization'))
                    stack.enter_context(patch.object(r,'sources',return_value={'changed':{}}))
                with self.assertRaises(ValueError):r.run({'path':'/fixture/plan'},self.check())
                for action in (probe,monitor,publish):action.assert_not_called()

    def test_failed_full_resource_gate_precedes_permission_probe_and_claim(self):
        with ExitStack() as stack:
            probe,monitor,publish=self.no_process(stack)
            plan=dict(authorization_path='/fixture/auth',source_pins={},input_pins={},resource_authorization_pin={'resource':1},
                      fd_receipt_path=str(r.C/'receipt'))
            stack.enter_context(patch.object(r,'load',side_effect=[plan,{}]))
            stack.enter_context(patch.object(r,'pin',return_value={'path':'/fixture/auth'}))
            stack.enter_context(patch.object(r.fd,'validate_shape'))
            stack.enter_context(patch.object(r.fd,'validate_authorization'))
            stack.enter_context(patch.object(r,'sources',return_value={}))
            stack.enter_context(patch.object(r,'full_resources',side_effect=ValueError('budget fail')))
            result=r.run({'path':'/fixture/plan'},self.check())
            probe.assert_not_called();monitor.assert_not_called()
            self.assertEqual([c.args[0] for c in publish.call_args_list],['EXECUTION_RUN_INVOCATION.json'])
            self.assertFalse(result['claim_created']);self.assertFalse(result['native_attempted'])
            self.assertEqual(result['status'],'STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY')
            self.assertIn('budget fail',result['error']);self.assertIn('budget fail',result['final_resource_error'])

    def test_native_request_refusal_precedes_exclusive_claim(self):
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            control=Path(tmp).resolve();stack.enter_context(patch.object(r,'C',control))
            stack.enter_context(patch.object(r,'OUT',control/'output'))
            stack.enter_context(patch.object(r,'CONTEXT',control/'output/context'))
            stack.enter_context(patch.object(r.time,'monotonic',return_value=110.))
            stack.enter_context(patch.object(r,'resource_authorization',return_value={'resource':1}))
            pp={'path':str(control/'EXECUTION_PLAN.json.gz')};ap={'path':str(control/'auth')}
            plan=dict(authorization_path=ap['path'],source_pins={},python_pin={},ps_pin={},input_pins={},resource_authorization_pin={'resource':1},
                      fd_receipt_path=str(control/'receipt'))
            admission=dict(status='PASS_EXECUTION_ADMISSION',plan_pin=pp,authorization_pin=ap,
                           owner_started=100.,resources={})
            stack.enter_context(patch.object(r,'load',side_effect=[plan,{},admission]))
            stack.enter_context(patch.object(r,'pin',side_effect=lambda path,check:dict(path=str(path))))
            stack.enter_context(patch.object(r.fd,'validate_shape'))
            stack.enter_context(patch.object(r.fd,'validate_authorization'))
            stack.enter_context(patch.object(r.fd,'verify_stage'))
            stack.enter_context(patch.object(r,'sources',return_value={}))
            stack.enter_context(patch.object(r,'full_resources',return_value={}))
            stack.enter_context(patch.object(r.process,'preflight_probe',return_value={}))
            monitor=stack.enter_context(patch.object(r.process,'monitor_bounded',return_value={}))
            stack.enter_context(patch.object(r.process,'validate_closed_monitor'))
            stack.enter_context(patch.object(r.process,'validate_request',side_effect=ValueError('preclaim request refused')))
            publish=stack.enter_context(patch.object(r,'publish',return_value={}))
            check=Mock();check.started=100.;check.resource_report=None
            result=r.run(pp,check)
            self.assertEqual(monitor.call_count,1)
            self.assertEqual(monitor.call_args.kwargs['role'],'readonly_check')
            self.assertEqual([c.args[0] for c in publish.call_args_list],['EXECUTION_RUN_INVOCATION.json'])
            self.assertFalse(result['claim_created']);self.assertFalse(result['native_attempted'])
            self.assertIn('preclaim request refused',result['error'])


class ReadonlyAndPreparationTests(unittest.TestCase):
    def test_before_exec_or_partial_log_does_not_prove_transport_started(self):
        for count in (0,False,True,None):
            self.assertIsNone(r.observed_transport(dict(candidate=dict(original=dict(events=count)))))
        self.assertIs(r.observed_transport(dict(candidate=dict(original=dict(events=1)))),True)

    def test_readonly_check_requires_no_transport_authorization_or_process(self):
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            root=Path(tmp).resolve();control=root/'control';control.mkdir();out=root/'output';out.mkdir();(out/'context').mkdir()
            stack.enter_context(patch.object(r,'C',control));stack.enter_context(patch.object(r,'OUT',out))
            data=dict(runtime_pins={'Dragon':{'runtime':1},'lib/a':{'library':1}},original_input_pins={},
                      baseline_log_pin={'baseline':1},deck_pin={'sha256':'a'*64,'size_bytes':10})
            plan=dict(claim_path=str(control/'claim'),fd_receipt_path=str(control/'fd'),source_pins={},evidence={},resource_authorization_pin={'resource':1},
                runtime_pin=data['runtime_pins']['Dragon'],runtime_library_pins={'lib/a':data['runtime_pins']['lib/a']},
                input_pins={},baseline_log_pin=data['baseline_log_pin'],deck_pin=data['deck_pin'],python_pin={},ps_pin={})
            stack.enter_context(patch.object(r,'load',return_value=plan))
            stack.enter_context(patch.object(r.fd,'validate_shape'))
            stack.enter_context(patch.object(r,'recheck_formal',return_value=dict(plan={'evidence':data})))
            stack.enter_context(patch.object(r,'resource_authorization',return_value={'resource':1}))
            stack.enter_context(patch.object(r,'sources',return_value={}))
            stack.enter_context(patch.object(r,'evidence',return_value={}))
            stack.enter_context(patch.object(r.fd,'verify_stage'))
            stack.enter_context(patch.object(r,'verify'))
            stack.enter_context(patch.object(r.fd.shared,'tool_contract'))
            stack.enter_context(patch.object(r,'full_resources',return_value=dict(new_source_pins={})))
            auth=stack.enter_context(patch.object(r.fd,'validate_authorization'))
            pin=stack.enter_context(patch.object(r,'pin'))
            publish=stack.enter_context(patch.object(r,'publish'))
            monitor=stack.enter_context(patch.object(r.process,'monitor_bounded'))
            result=r.check_plan({'path':str(control/'EXECUTION_PLAN.json.gz')},SimpleNamespace(started=100.))
            self.assertEqual(result['status'],'PASS_READONLY_EXECUTION_READINESS')
            self.assertFalse(result['execution_admitted']);self.assertFalse(result['transport_authorized'])
            self.assertIsNone(result['authorization_pin'])
            for action in (auth,pin,publish,monitor):action.assert_not_called()

    def test_prepare_resource_refusal_creates_no_output_or_plan(self):
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            root=Path(tmp).resolve();control=root/'control';control.mkdir();out=root/'output'
            stack.enter_context(patch.object(r,'C',control));stack.enter_context(patch.object(r,'OUT',out))
            stack.enter_context(patch.object(r,'recheck_formal',return_value={}))
            stack.enter_context(patch.object(r,'resource_authorization',return_value={'resource':1}))
            stack.enter_context(patch.object(r,'sources',return_value={}))
            stack.enter_context(patch.object(r,'evidence',return_value={}))
            stack.enter_context(patch.object(r,'full_resources',side_effect=ValueError('budget refused')))
            publish=stack.enter_context(patch.object(r,'publish'))
            with self.assertRaises(ValueError):r.prepare(SimpleNamespace(started=100.,resource_report=None))
            self.assertFalse(out.exists());self.assertEqual(list(control.iterdir()),[]);publish.assert_not_called()





class ForwardPreparationTests(unittest.TestCase):
    def test_full_fd_baseline_is_not_refunded_before_a_live_observation(self):
        check=r.Budget(100.);check.resource_report={'baseline_open_unlinked_bytes':4888}
        with patch.object(check,'host_only'),patch.object(r,'tree_bytes',return_value=0),\
             patch.object(r.shutil,'disk_usage',return_value=SimpleNamespace(free=1000)),\
             patch.object(r.accounting,'light_usage',return_value={'gates':{'fresh':True}}) as live:
            check()
            self.assertEqual(live.call_args.kwargs['open_unlinked_bytes'],4888)
            self.assertEqual(check.peak_unlinked,4888)
            check.peak_unlinked=9000;check()
            self.assertEqual(live.call_args.kwargs['open_unlinked_bytes'],9000)

    def test_malformed_full_fd_baseline_cannot_produce_a_refund(self):
        for baseline in (-1,True,0.5):
            check=r.Budget(100.);check.resource_report={'baseline_open_unlinked_bytes':baseline}
            with self.subTest(baseline=baseline),patch.object(check,'host_only'),\
                 patch.object(r.accounting,'light_usage') as live,self.assertRaises(ValueError):check()
            live.assert_not_called()

    def test_missing_new_resource_authorization_stops_before_scientific_work_or_copy(self):
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            root=Path(tmp).resolve();control=root/'control';control.mkdir()
            stack.enter_context(patch.object(r,'C',control));stack.enter_context(patch.object(r,'OUT',root/'out'))
            stack.enter_context(patch.object(r,'resource_authorization',side_effect=ValueError('new resource auth absent')))
            formal=stack.enter_context(patch.object(r,'recheck_formal'))
            copy=stack.enter_context(patch.object(r,'copy_input'))
            monitor=stack.enter_context(patch.object(r.process,'monitor_bounded'))
            with self.assertRaises(ValueError):r.prepare(SimpleNamespace(started=100.,resource_report=None))
            for action in (formal,copy,monitor):action.assert_not_called()
            self.assertFalse((root/'out').exists())

    def test_pure_draft_does_not_use_resource_or_transport_authorization_or_stage(self):
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            stack.enter_context(patch.object(r,'OUT',Path(tmp)/'absent'))
            stack.enter_context(patch.object(r,'recheck_formal',return_value=dict(evidence_pins={'readonly_plan':{'plan':1}})))
            stack.enter_context(patch.object(r,'sources',return_value={'source':{}}))
            stack.enter_context(patch.object(r,'test_evidence',return_value=({'test':1},{'tool':1})))
            stack.enter_context(patch.object(r,'full_resources',return_value={'gates':{'source':True}}))
            auth=stack.enter_context(patch.object(r,'resource_authorization'))
            copy=stack.enter_context(patch.object(r,'copy_input'))
            probe=stack.enter_context(patch.object(r.process,'preflight_probe'))
            result=r.draft(SimpleNamespace(started=100.))
            self.assertEqual(result['mode'],'first-forward-prefix')
            self.assertTrue(result['resource_authorization_required'])
            for key in ('execution_admitted','transport_authorized','transport_started','compiler_started','initialization_started'):
                self.assertIs(result[key],False)
            for action in (auth,copy,probe):action.assert_not_called()

    def test_probe_needs_new_resource_authorization_before_fixed_python(self):
        with patch.object(r,'resource_authorization',side_effect=ValueError('resource auth')),\
             patch.object(r,'sources') as sources,patch.object(r.process,'run_live') as live:
            with self.assertRaises(ValueError):r.probe(SimpleNamespace(started=100.))
            sources.assert_not_called();live.assert_not_called()

    def test_old_resource_authorization_is_not_accepted_by_entry(self):
        with patch.object(r,'pin',return_value={'path':'/fixture/auth'}),\
             patch.object(r,'load',return_value={'schema':'old'}),\
             patch.object(r.fd,'validate_resource_authorization',side_effect=ValueError('wrong scope')) as validate:
            with self.assertRaises(ValueError):r.resource_authorization(lambda:None)
            validate.assert_called_once_with({'schema':'old'})

    def test_exact_test_ids_and_source_identity_are_required(self):
        current={'code':{}}
        valid=dict(status='PASS',modules=list(r.TEST_MODULES),declared=['a','b'],executed=['a','b'],
            tests=2,errors=0,failures=0,skipped=0,source_pins=current,transport_started=False)
        changes=({}, {'declared':['a','c']},{'executed':['a','a']},{'tests':True},
                 {'source_pins':{'new':{}}},{'skipped':1},{'transport_started':True})
        for change in changes:
            report=dict(valid,**change)
            with self.subTest(change=change),patch.object(r,'pin',side_effect=lambda path,check:{'path':str(path)}),\
                 patch.object(r,'load',side_effect=[{},report]),patch.object(r.fd,'closed_tool'),\
                 patch.object(r,'expected_test_ids',return_value=(None,['a','b'])):
                if change:
                    with self.assertRaises(ValueError):r.test_evidence(lambda:None,current)
                else:self.assertEqual(len(r.test_evidence(lambda:None,current)),2)

    def test_readonly_current_host_requires_same_source_union(self):
        for changed in (False,True):
            with self.subTest(changed=changed),patch.object(r,'recheck_formal',return_value=dict(evidence_pins={'readonly_plan':{}})),\
                 patch.object(r,'sources',return_value={'original':{}}),\
                 patch.object(r,'full_resources',return_value={'new_source_pins':{'changed' if changed else 'original':{}}}):
                if changed:
                    with self.assertRaises(ValueError):r.current_host(SimpleNamespace(started=100.))
                else:
                    result=r.current_host(SimpleNamespace(started=100.))
                    self.assertTrue(result['readonly'])
                    self.assertFalse(result['authorization_checked'])
                    self.assertEqual(result['mode'],'first-forward-prefix')
                    self.assertFalse(result['transport_started'])

    def test_contract_retains_formal_248_and_proposes_separate_256_scope(self):
        contract=r.plan_contract()
        self.assertEqual(contract['old_resource_caps'],{'fresh_bytes':6*2**30,'source_bytes':248*2**20})
        self.assertEqual(contract['proposed_execution_caps'],{'fresh_bytes':6*2**30,'source_bytes':256*2**20})
        self.assertEqual(contract['new_control_bytes'],4*2**20)
        self.assertEqual(contract['external_code_bytes'],512*1024)
        self.assertTrue(contract['output_128_mib_is_current_formal_reservation'])
        self.assertTrue(contract['separate_one_shot_transport_authorization_required'])

if __name__=='__main__':unittest.main()
