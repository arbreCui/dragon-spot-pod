"""Active scope, authority, fresh staging and complete lifecycle regressions."""
import gzip
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import a1b2a3_gate_execution as r

class CapacityTests(unittest.TestCase):
    def test_actual_previous_overfull_control_cannot_be_admitted(self):
        with patch.object(r,'tree_bytes',return_value=3825575),self.assertRaises(ValueError):
            r.validate_capacity(lambda:None,'before-run')

    def test_complete_remaining_artifacts_not_just_current_usage(self):
        required=320*1024+64*1024+512*1024
        with patch.object(r,'tree_bytes',return_value=r.LIMITS['control_bytes']-required),self.assertRaises(ValueError):
            r.validate_capacity(lambda:None,'before-run')
        with patch.object(r,'tree_bytes',return_value=r.LIMITS['control_bytes']-required-1):
            value=r.validate_capacity(lambda:None,'before-run')
        self.assertEqual(value['required_remaining_bytes'],required)
        self.assertEqual(value['remaining_bytes'],required+1)

    def test_claim_stage_no_second_admission_but_keeps_full_final_and_ancillary(self):
        with patch.object(r,'tree_bytes',return_value=100):
            value=r.validate_capacity(lambda:None,'before-claim')
        self.assertEqual(value['required_remaining_bytes'],576*1024)

    def test_prospective_check_publication_is_charged_before_it_is_written(self):
        with patch.object(r,'tree_bytes',return_value=2124*1024):
            with self.assertRaises(ValueError):
                r.validate_capacity(lambda:None,'before-run',additional_bytes=100*1024)
        with patch.object(r,'tree_bytes',return_value=100):
            value=r.validate_capacity(lambda:None,'before-run',additional_bytes=2048)
        self.assertEqual(value['current_control_bytes'],2148)

    def test_invalid_phase_and_noninteger_prospective_bytes_refused(self):
        for phase,extra in [('after-native',0),('before-run',True),('before-run',-1),('before-run',1.)]:
            with self.subTest(phase=phase,extra=extra),self.assertRaises(ValueError):
                r.validate_capacity(lambda:None,phase,additional_bytes=extra)

    def test_actual_admission_and_final_resource_encoding_measured(self):
        value={'resources':{'input_pins':{'old':{'sha256':'a'*64}}}}
        with patch.object(r,'tree_bytes',return_value=0):
            proof=r.validate_capacity(lambda:None,'before-run',resources=value,
                                      admission_document={'complete':value})
        self.assertEqual(proof['sizing']['admission_encoded_bytes'],len(r.encoded({'complete':value})))
        self.assertEqual(proof['sizing']['final_resources_bytes'],len(r.encoded({'final_resources':value})))
        self.assertEqual(proof['sizing']['final_nonresource_reserve_bytes'],16*1024)

    def test_oversized_complete_admission_not_silently_compacted(self):
        with patch.object(r,'tree_bytes',return_value=0),patch.object(r,'encoded',return_value=b'x'*(320*1024)),self.assertRaises(ValueError):
            r.validate_capacity(lambda:None,'before-run',admission_document={'full':True})

    def test_oversized_final_resource_receipt_not_silently_compacted(self):
        with patch.object(r,'tree_bytes',return_value=0),patch.object(r,'encoded',return_value=b'x'*(512*1024)),self.assertRaises(ValueError):
            r.validate_capacity(lambda:None,'before-run',resources={'full':True})


class CompleteProcessEvidenceTests(unittest.TestCase):
    def check(self):
        class Check:
            process_evidence_finalizing=False
            def __call__(self):pass
        return Check()

    def test_large_original_errors_retained_without_truncation_in_output(self):
        value={'status':'STOPPED_NO_RETRY','transport_started':None,'native_attempted':True,
               'claim_created':True,'retry_performed':False,
               'error':'original error '*100000,'unknown_exit':None,
               'monitor':{'raw_status':None,'cleanup_errors':['unmodified original '*50000]}}
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'OUT',Path(tmp).resolve()):
            check=self.check();summary=r.close_process_evidence(value,check)
            saved=Path(summary['process_evidence_pin']['path'])
            self.assertEqual(json.loads(gzip.decompress(saved.read_bytes())),value)
            self.assertTrue(summary['process_evidence_complete'])
            self.assertIsNone(summary['transport_started'])
            self.assertLess(len(r.encoded(summary)),16*1024)
            self.assertNotIn('error',summary);self.assertTrue(check.process_evidence_finalizing)

    def test_failed_evidence_publication_cannot_claim_complete_or_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'OUT',Path(tmp).resolve()):
            target=r.OUT/'EXECUTION_PROCESS_EVIDENCE.json.gz';target.write_bytes(b'preserved')
            summary=r.close_process_evidence({'status':'BOUNDED_TRIAL_CLOSED_NO_RETRY'},self.check())
            self.assertFalse(summary['process_evidence_complete'])
            self.assertEqual(summary['status'],'STOPPED_PROCESS_EVIDENCE_FAILURE_NO_RETRY')
            self.assertEqual(target.read_bytes(),b'preserved')

    def test_output_cap_failure_preserves_partial_artifact_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'OUT',Path(tmp).resolve()),\
             patch.object(r,'tree_bytes',return_value=r.LIMITS['output_bytes']):
            summary=r.close_process_evidence({'large':'original value'},self.check())
            self.assertFalse(summary['process_evidence_complete'])
            self.assertIn('partial_process_evidence_pin',summary)

    def test_same_live_gate_failure_does_not_recursively_erase_partial_observation(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'OUT',Path(tmp).resolve()):
            check=r.Budget();check.finalizing=True
            with patch.object(r.Budget,'__call__',side_effect=ValueError('output cap')),\
                 patch.object(check,'closing_checkpoint') as closing:
                summary=r.close_process_evidence({'status':'STOPPED_NO_RETRY','raw_exit':None},check)
            self.assertFalse(summary['process_evidence_complete'])
            self.assertIn('partial_process_evidence_pin',summary)
            closing.assert_called()

    def test_failed_partial_identity_is_preserved_as_failure_not_rethrown(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'OUT',Path(tmp).resolve()):
            (r.OUT/'EXECUTION_PROCESS_EVIDENCE.json.gz').write_bytes(b'original')
            with patch.object(r,'pin',side_effect=ValueError('identity unavailable')):
                result=r.close_process_evidence({'status':'STOPPED_NO_RETRY'},self.check())
            self.assertFalse(result['process_evidence_complete'])
            self.assertIn('identity unavailable',result['partial_observation_error'])


class ActiveBoundaryTests(unittest.TestCase):
    def test_missing_transport_authorization_stops_before_any_process_or_invocation(self):
        check=Mock();check.started=100.
        plan={'authorization_path':'/missing/EXECUTION_AUTHORIZATION.json.gz'}
        with patch.object(r,'load',return_value=plan),patch.object(r.fd,'validate_shape'),\
             patch.object(r,'pin',side_effect=FileNotFoundError),patch.object(r,'publish') as publish,\
             patch.object(r.process,'preflight_probe') as probe,self.assertRaises(FileNotFoundError):
            r.run({'path':'plan'},check)
        publish.assert_not_called();probe.assert_not_called()

    def test_missing_resource_auth_prevents_stage_and_permission_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Path(tmp).resolve();out=c/'out'
            with patch.object(r,'C',c),patch.object(r,'OUT',out),\
                 patch.object(r,'resource_authorization',side_effect=FileNotFoundError),\
                 patch.object(r.process,'preflight_probe') as probe,patch.object(r,'copy_input') as copy,\
                 self.assertRaises(FileNotFoundError):
                r.prepare(SimpleNamespace(resource_report=None))
            self.assertFalse(out.exists());probe.assert_not_called();copy.assert_not_called()

    def test_existing_active_output_refused_before_authority_or_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Path(tmp).resolve();out=c/'out';out.mkdir()
            with patch.object(r,'C',c),patch.object(r,'OUT',out),\
                 patch.object(r,'resource_authorization') as auth,self.assertRaises(ValueError):
                r.prepare(SimpleNamespace(resource_report=None))
            auth.assert_not_called()

    def test_stage_copies_saved_bytes_exclusively_without_initializing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp).resolve();src=path/'saved';dst=path/'staged'
            src.write_bytes(b'saved initialization');before=r.pin(src)
            saved=r.copy_input(before,dst,lambda:None)
            self.assertEqual((saved['sha256'],saved['size_bytes']),(before['sha256'],before['size_bytes']))
            self.assertEqual(r.pin(src),before)
            with self.assertRaises(ValueError):r.copy_input(before,dst,lambda:None)
            self.assertEqual(dst.read_bytes(),src.read_bytes())

    def test_proposal_does_not_grant_proposed_resource_authority(self):
        check=r.Budget();report={'budget_blocks':['authorization'],'gates':{'fresh':False}}
        with patch.object(r.accounting,'draft_pool_check') as pool,\
             patch.object(r.accounting,'collect_evidence',return_value=report):
            self.assertIs(r.proposal_resources(check),report)
        self.assertEqual(pool.call_count,2);self.assertIsNone(check.resource_report)
        self.assertFalse(check.resources_authorized)

    def test_failed_draft_pool_stops_before_full_scan(self):
        with patch.object(r.accounting,'draft_pool_check',side_effect=ValueError('pool')),\
             patch.object(r.accounting,'collect_evidence') as scan,self.assertRaises(ValueError):
            r.proposal_resources(r.Budget())
        scan.assert_not_called()

    def test_fixed_science_and_intervention_are_not_relaxed(self):
        value=r.formal.intervention()
        self.assertEqual(r.MODE,'first-forward-prefix-active-gate60')
        self.assertEqual(value['loop_groups_per_completed_sweep'],92)
        self.assertEqual(value['complete60_loop_group_solves'],5520)
        self.assertEqual(r.fd.CRITERIA_SHA,r.formal.CRITERIA_SHA)
        self.assertEqual(r.formal.QUALIFICATION['scientific_acceptance'],'INDETERMINATE')

    def test_full_resource_failure_never_admitted(self):
        check=r.Budget()
        with patch.object(r.accounting,'collect_evidence',return_value={'budget_blocks':['source'],'gates':{'source':False}}),self.assertRaises(ValueError):
            r.full_resources(check,'before-output')
        self.assertIsNone(check.resource_report)

    def test_exact_original_limits(self):
        self.assertEqual([r.LIMITS[k] for k in ('native_seconds','host_seconds','rss_bytes','threads','attempts','retries')],
                         [20,300,512*2**20,1,1,0])

    def test_unknown_transport_exit_is_not_upgraded(self):
        self.assertIsNone(r.observed_transport({'candidate':{'original':{'events':0}}}))
        self.assertTrue(r.observed_transport({'candidate':{'original':{'events':1}}}))

class ClosingTests(unittest.TestCase):
    def test_final_receipt_uses_slot_without_waiving_absolute_cap(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'C',Path(tmp).resolve()):
            check=r.Budget();check.finalizing=True;check.resources_authorized=True
            filled=r.LIMITS['control_bytes']-r.accounting.FINAL_RECEIPT_RESERVE_BYTES+32
            with patch.object(r,'tree_bytes',return_value=filled):
                with self.assertRaises(ValueError):r.publish('OTHER.json.gz',{},check)
                saved=r.publish('EXECUTION_RESULT.json.gz',{'failure_preserved':True},check)
                self.assertTrue(json.loads(gzip.decompress(Path(saved['path']).read_bytes()))['failure_preserved'])

    def test_failure_checkpoint_does_not_erase_receipt(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'C',Path(tmp).resolve()):
            check=r.Budget();check.finalizing=True;check.resources_authorized=True
            with patch.object(r.Budget,'__call__',side_effect=ValueError('prior output refusal')):
                saved=r.publish('EXECUTION_RESULT.json.gz',{'status':'STOPPED_NO_RETRY'},check)
            self.assertEqual(json.loads(gzip.decompress(Path(saved['path']).read_bytes()))['status'],'STOPPED_NO_RETRY')

    def test_receipt_still_enforces_clock_and_memory(self):
        check=r.Budget();check.finalizing=True
        with patch.object(check,'host_only',side_effect=ValueError('bound')),self.assertRaises(ValueError):
            check.closing_checkpoint()

    def test_unapproved_publication_accounts_prospective_bytes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'C',Path(tmp).resolve()),\
             patch.object(r.accounting,'draft_pool_check') as pool:
            check=r.Budget();r.publish('DRAFT.json.gz',{'readonly':True},check)
        self.assertGreater(pool.call_args_list[0].args[0],0)
        self.assertEqual(pool.call_args_list[-1].args[0],0)


class FixtureEvidenceTests(unittest.TestCase):
    def proof(self):
        return dict(status='PASS_OWNED_EMPTY_FIXTURE_RECLAIMED',path=str(r.C/'tests-tmp'),
            removed_empty_directory=True,all_fixture_bytes_count_as_source=True,
            no_frozen_build_root_reused=True,full_shared_draft_pool_bytes=r.accounting.DRAFT_POOL_BOUND,
            total_peak_bytes=120,nonfixture_bytes=100,linked_and_unlinked_peak_bytes=20)
    def test_exact_bounded_fixture_receipt(self):
        r.validate_fixture_evidence(self.proof())
    def test_missing_or_changed_scope_peak_or_cleanup_refused(self):
        for key,bad in [('path','/tmp/old'),('removed_empty_directory',False),
            ('all_fixture_bytes_count_as_source',False),('no_frozen_build_root_reused',False),
            ('full_shared_draft_pool_bytes',3*2**20),('total_peak_bytes',r.accounting.DRAFT_POOL_BOUND),
            ('total_peak_bytes',121),('nonfixture_bytes',True),('linked_and_unlinked_peak_bytes',-1)]:
            with self.subTest(key=key):
                value=self.proof();value[key]=bad
                with self.assertRaises(ValueError):r.validate_fixture_evidence(value)
        with self.assertRaises(ValueError):r.validate_fixture_evidence(None)


class AuthorizedMeasurementTests(unittest.TestCase):
    def test_staged_readonly_measurement_requires_exact_new_resource_authority(self):
        check=r.Budget()
        with patch.object(Path,'exists',return_value=True),patch.object(r,'resource_authorization') as auth,\
             patch.object(r,'full_resources',return_value={'full':True}) as full,\
             patch.object(r,'proposal_resources') as proposal:
            self.assertEqual(r.measure_current_resources(check),{'full':True})
        auth.assert_called_once_with(check);full.assert_called_once_with(check,'staged-inputs')
        proposal.assert_not_called()

    def test_before_output_measurement_also_requires_exact_new_scope_authority(self):
        check=r.Budget()
        with patch.object(Path,'exists',return_value=False),patch.object(r,'resource_authorization') as auth,\
             patch.object(r,'full_resources',return_value={'full':True}) as full:
            self.assertEqual(r.measure_current_resources(check),{'full':True})
        auth.assert_called_once_with(check);full.assert_called_once_with(check,'before-output')

    def test_failed_preparation_preserves_actual_probe_without_retry_or_transport(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'C',Path(tmp).resolve()):
            check=r.Budget();check.resources_authorized=True
            proof={'status':'STOPPED_COMPOUND_PERMISSION_PREFLIGHT','original_error':'retained'}
            error=r.process.ProbeRefusal(proof)
            saved=r.preserve_preparation_failure(error,check)
            record=json.loads(gzip.decompress(Path(saved['path']).read_bytes()))
            self.assertEqual(record['permission_probe'],proof)
            self.assertFalse(record['transport_started']);self.assertTrue(check.finalizing)
            with self.assertRaises(FileExistsError):r.preserve_preparation_failure(error,check)



class GateAdapterTests(unittest.TestCase):
    def test_saved_attempt_and_observed_transport_are_distinct(self):
        unknown=r.saved_transport_fields(None)
        self.assertTrue(unknown['native_attempt_authenticated'])
        self.assertIsNone(unknown['saved_transport_started'])
        self.assertFalse(unknown['saved_transport_authenticated'])
        observed=r.saved_transport_fields(True)
        self.assertTrue(observed['saved_transport_started'])
        self.assertTrue(observed['saved_transport_authenticated'])
        for invalid in (False,0,1,'true'):
            with self.subTest(value=invalid),self.assertRaises(ValueError):
                r.saved_transport_fields(invalid)

    def setUp(self):
        import test_a1b2a3_gate_execution_fd as fixtures
        self.f=fixtures.fixture();self.pin=fixtures.pin
        self.base=[r.fd.PYTHON,'-B','-s','-S',str(r.fd.SELF),'--plan-pin',json.dumps(self.f.plan_pin),
                   '--claim-pin',json.dumps(self.f.claim_pin)]
        self.check=lambda:None
    def call(self,args,role='native_once',*,monitor=False):
        native=role=='native_once';cwd=r.CONTEXT if native else r.C
        log=r.OUT/'axial.log' if native else r.C/'EXECUTION_LIVE_ADMISSION.log'
        kwargs=dict(python_pin=self.f.plan['python_pin'],ps_pin=self.f.plan['ps_pin'],role=role)
        fn=r.monitor_bounded if monitor else r.validate_request
        return fn(args,cwd,None,log,1000.,20 if native else 120,self.check,r.fd.environment(),**kwargs)
    def test_new_native_and_exact_readonly_argv_pass_only_to_generic_validator(self):
        with patch.object(r.process,'validate_request',return_value='validated') as validate:
            self.assertEqual(self.call(self.base),'validated')
            args=[r.fd.PYTHON,'-B','-s','-S',str(r.SELF),'check','--authorize',
                  '--owner-start','1000.0','--report','EXECUTION_LIVE_ADMISSION.json.gz']
            self.assertEqual(self.call(args,'readonly_check'),'validated')
            self.assertEqual(validate.call_count,2)
    def test_legacy_fd_arbitrary_python_and_native_under_readonly_are_refused(self):
        variants=[self.base,[r.fd.PYTHON,'-B','-s','-S','-c','print(1)'],
                  [r.fd.PYTHON,'-B','-s','-S','/old/a1b2a3_active_execution_fd.py']]
        with patch.object(r.process,'validate_request') as validate:
            for args in variants:
                with self.subTest(args=args),self.assertRaises(ValueError):self.call(args,'readonly_check')
            validate.assert_not_called()
    def test_native_launcher_scope_and_complete_pins_cannot_drift(self):
        for index,value in ((4,'/old/fd.py'),(5,'--other'),(6,'{}'),(8,json.dumps({'path':'old'}))):
            args=list(self.base);args[index]=value
            with self.subTest(index=index),patch.object(r.process,'validate_request') as validate,self.assertRaises(ValueError):
                self.call(args)
            validate.assert_not_called()
    def test_empty_claim_is_preclaim_validation_only_and_cannot_launch(self):
        args=list(self.base);args[-1]='{}'
        with patch.object(r.process,'validate_request'),patch.object(r.process,'monitor_bounded') as monitor:
            self.call(args)
            with self.assertRaises(ValueError):self.call(args,monitor=True)
            monitor.assert_not_called()
    def test_role_parameter_cannot_expose_arbitrary_permission_argv(self):
        with patch.object(r.process,'validate_request') as validate,self.assertRaises(ValueError):
            self.call(self.base,'permission_probe')
        validate.assert_not_called()
    def test_probe_api_is_only_current_scope_fixed_tools_and_environment(self):
        with patch.object(r.process,'run_live',return_value={'observed':True}) as live:
            self.assertEqual(r.run_live(self.f.plan['python_pin'],self.f.plan['ps_pin'],r.C,1000.,self.check,r.fd.environment()),{'observed':True})
            with self.assertRaises(ValueError):r.run_live(self.f.plan['python_pin'],self.f.plan['ps_pin'],r.OUT,1000.,self.check,r.fd.environment())
            self.assertEqual(live.call_count,1)
    def test_saved_context_uses_final_staged_pins_and_permanent_input_pins(self):
        import copy
        final={p['path']:copy.deepcopy(p) for p in (*self.f.plan['staged_input_pins'].values(),self.f.plan['deck_pin'])}
        changed=next(iter(final));final[changed]['sha256']='c'*64
        final[str(r.CONTEXT/'_main001')]=self.pin(r.CONTEXT/'_main001')
        with patch.object(r,'verify') as verify,patch.object(r,'saved_context_inventory',return_value=final):
            r.verify_saved_inputs(self.f.plan,final,self.check)
        called=[row.args[0] for row in verify.call_args_list]
        for original in self.f.plan['input_pins'].values():self.assertIn(original,called)
        self.assertIn(final[changed],called)
        with patch.object(r,'verify'),patch.object(r,'saved_context_inventory',return_value={}),self.assertRaises(ValueError):
            r.verify_saved_inputs(self.f.plan,final,self.check)


class ActualRawChainTests(unittest.TestCase):
    def setUp(self):
        import copy
        import test_a1b2a3_gate_execution_fd as f
        import test_a1b2a3_prefix_execution_process as raw
        self.f=f.fixture();self.docs=self.f.docs;self.f.claim['owner_pid']=200
        budget=dict(host_seconds=300,work_seconds=290,rss_bytes=512*2**20,threads=1,
                    elapsed_seconds=2.,peak_rss_bytes=100*2**20,shared_owner_started=1000.)
        self.f.admission['budget']=budget
        am=raw.closed('readonly_check',reason='EXITED')
        am.update(argv=[r.fd.PYTHON,'-B','-s','-S',str(r.SELF),'check','--authorize','--owner-start',
                       '1000.0','--report','EXECUTION_LIVE_ADMISSION.json.gz'],cwd=str(r.C),
                  log_path=str(r.C/'EXECUTION_LIVE_ADMISSION.log'))
        nm=raw.closed();nm.update(argv=[r.fd.PYTHON,'-B','-s','-S',str(r.fd.SELF),'--plan-pin',
            json.dumps(self.f.plan_pin),'--claim-pin',json.dumps(self.f.claim_pin)],cwd=str(r.CONTEXT),
            log_path=str(r.OUT/'axial.log'),started_monotonic=1002.,effective_deadline_monotonic=1022.)
        rp=f.pin(self.f.plan['fd_receipt_path']);lp=f.pin(r.C/'EXECUTION_LIVE_ADMISSION.log')
        receipt=dict(schema='SPOT_GATE_FD_BEFORE_EXEC_V1',mode=r.MODE,PID=201,process_group=201,owner_pid=200,
            owner_started=1000.,plan_pin=self.f.plan_pin,claim_pin=self.f.claim_pin,authorization_pin=self.f.auth_pin,
            runtime_pin=copy.deepcopy(self.f.plan['runtime_pin']),stdin_pin=self.f.plan['deck_pin'],limits=r.LIMITS,caps=r.CAPS,
            environment=r.fd.environment(),same_pid_exec=True,additional_child_spawned=False,retry_performed=False,
            native_exec_success_claimed=False,scientific_acceptance=False,
            exact_native_exec_argv=[self.f.plan['runtime_pin']['path']],rlimit_cpu=[20,20],rlimit_core=[0,0])
        self.docs[rp['path']]=receipt
        self.docs[lp['path']]=dict(status='PASS_EXECUTION_ADMISSION',report_pin=self.f.claim['live_admission_pin'],budget=budget)
        self.result=dict(status='BOUNDED_TRIAL_CLOSED_NO_RETRY',plan_pin=self.f.plan_pin,authorization_pin=self.f.auth_pin,
            claim_pin=self.f.claim_pin,claim_created=True,native_attempted=True,retry_performed=False,
            admission_monitor=am,admission_log_pin=lp,native_monitor=nm,fd_before_exec_pin=rp)
    def authenticate(self):
        with patch.object(r,'load',side_effect=lambda p,*a,**k:self.docs[p['path']]),             patch.object(r.fd,'load',side_effect=lambda p,*a,**k:self.docs[p['path']]):
            return r.authenticate_process(self.f.plan,self.f.plan_pin,self.result,lambda:None)
    def test_complete_actual_raw_cleanup_identity_and_terminal_chain_accepts(self):
        closure=self.authenticate()
        self.assertEqual(closure['returncode'],-9)
        self.assertFalse(closure['scientific_acceptance'])
    def test_unknown_raw_status_and_false_group_recovery_do_not_authenticate(self):
        import copy
        original=copy.deepcopy(self.result)
        for key,value in (('raw_status',None),('group_absent',False),('cleanup_complete',False)):
            self.result=copy.deepcopy(original);self.result['native_monitor'][key]=value
            with self.subTest(key=key),self.assertRaises(r.process.Refusal):self.authenticate()
    def test_old_claim_wrong_runtime_and_mislabelled_readonly_launcher_refused(self):
        import copy
        original=copy.deepcopy(self.result)
        variants=[lambda:self.result['claim_pin'].update(path='/old/EXECUTION_CLAIM.json'),
                  lambda:self.result['admission_monitor']['argv'].__setitem__(4,str(r.fd.SELF)),
                  lambda:self.docs[self.result['fd_before_exec_pin']['path']]['runtime_pin'].update(sha256='b'*64)]
        for change in variants:
            self.result=copy.deepcopy(original);change()
            with self.assertRaises((ValueError,KeyError)):self.authenticate()
    def test_gate_decision_cannot_come_from_an_unauthenticated_stdout_only(self):
        self.result['claim_created']=False
        with self.assertRaises(ValueError):self.authenticate()

if __name__=='__main__':unittest.main()
