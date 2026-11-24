"""Full-lifecycle storage and retained-input preparation regressions."""
import gzip
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import a1b2a3_prefix_forward_execution_v2 as r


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
        with patch.object(r,'tree_bytes',return_value=1100*1024):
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


class ClosingPublicationTests(unittest.TestCase):
    def make_check(self,closing):
        class Check:
            finalizing=closing
            def __call__(self):pass
        return Check()

    def test_final_result_can_actually_use_reserved_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            control=Path(tmp).resolve()
            with (control/'retained').open('wb') as f:
                f.truncate(r.LIMITS['control_bytes']-r.accounting.FINAL_RECEIPT_RESERVE_BYTES+32)
            with patch.object(r,'C',control):
                with self.assertRaises(ValueError):r.publish('READONLY.json.gz',{},self.make_check(False))
                value={'status':'STOPPED_NO_RETRY','full_resources':{'preserved':True}}
                saved=r.publish('EXECUTION_RESULT.json.gz',value,self.make_check(True))
                self.assertEqual(json.loads(gzip.decompress(Path(saved['path']).read_bytes())),value)

    def test_only_named_final_result_can_use_reserve(self):
        with tempfile.TemporaryDirectory() as tmp:
            control=Path(tmp).resolve()
            with (control/'retained').open('wb') as f:
                f.truncate(r.LIMITS['control_bytes']-r.accounting.FINAL_RECEIPT_RESERVE_BYTES+1)
            with patch.object(r,'C',control),self.assertRaises(ValueError):
                r.publish('ARBITRARY.json.gz',{},self.make_check(True))

    def test_final_receipt_cannot_exceed_its_reserved_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(r,'C',Path(tmp).resolve()),patch.object(r.gzip,'compress',return_value=b'x'*(512*1024+1)),self.assertRaises(ValueError):
                r.publish('EXECUTION_RESULT.json.gz',{},self.make_check(True))

    def test_final_receipt_does_not_waive_absolute_control_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            control=Path(tmp).resolve()
            with (control/'retained').open('wb') as f:f.truncate(r.LIMITS['control_bytes'])
            with patch.object(r,'C',control),self.assertRaises(ValueError):
                r.publish('EXECUTION_RESULT.json.gz',{},self.make_check(True))

    def test_failed_live_output_gate_does_not_suppress_fixed_failure_receipt(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'C',Path(tmp).resolve()):
            check=r.Budget();check.finalizing=True
            with patch.object(check,'host_only'),patch.object(r.Budget,'__call__',side_effect=ValueError('prior output cap')):
                saved=r.publish('EXECUTION_RESULT.json.gz',{'status':'STOPPED_NO_RETRY','output_cap_exceeded':True},check)
            self.assertEqual(json.loads(gzip.decompress(Path(saved['path']).read_bytes()))['status'],'STOPPED_NO_RETRY')

    def test_closing_checkpoint_still_enforces_original_time_memory_and_threads(self):
        check=r.Budget();check.finalizing=True
        with patch.object(check,'host_only',side_effect=ValueError('original limit')),self.assertRaises(ValueError):
            check.closing_checkpoint()


class AuthorityAndHistoryTests(unittest.TestCase):
    def test_v2_suite_keeps_all_v1_modules(self):
        self.assertTrue(set(r.previous_owner.TEST_MODULES)<=set(r.TEST_MODULES))
        self.assertEqual(len(r.TEST_MODULES),len(set(r.TEST_MODULES)))
        self.assertIn('test_a1b2a3_prefix_forward_execution_v2_resources',r.TEST_MODULES)

    def test_missing_transport_authorization_stops_before_any_process_or_invocation(self):
        check=Mock();check.started=100.
        plan={'authorization_path':'/missing/EXECUTION_AUTHORIZATION.json.gz'}
        with patch.object(r,'load',return_value=plan),patch.object(r.fd,'validate_shape'),\
             patch.object(r,'pin',side_effect=FileNotFoundError),patch.object(r,'publish') as publish,\
             patch.object(r.process,'preflight_probe') as process, self.assertRaises(FileNotFoundError):
            r.run({'path':'plan'},check)
        publish.assert_not_called();process.assert_not_called()

    def test_previous_stage_reused_without_recopy_or_new_initialization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();out=root/'out';out.mkdir();(out/'context').mkdir()
            control=root/'control';control.mkdir()
            original=(out/'context'/'input');original.write_bytes(b'original initialization')
            before=r.pin(original)
            staged={'input':before};deck={'path':'original deck'};sources={'source':'unchanged'}
            previous={'staged_input_pins':staged,'deck_pin':deck}
            basis={'execution_plan':previous,'evidence_pins':{'previous_execution_plan':{},'readonly_plan':{}},
                   'plan':{'evidence':{'runtime_pins':{'Dragon':{}},'original_input_pins':{},'baseline_log_pin':{}}}}
            with patch.object(r,'C',control),patch.object(r,'OUT',out),\
                 patch.object(r,'resource_authorization',return_value={}),patch.object(r,'recheck_formal',return_value=basis),\
                 patch.object(r,'sources',return_value=sources),patch.object(r,'evidence',return_value={}),\
                 patch.object(r,'full_resources',return_value={'new_source_pins':sources}),patch.object(r,'resource_summary',return_value={}),\
                 patch.object(r,'pin',return_value={}),patch.object(r.fd,'validate_shape'),\
                 patch.object(r.fd,'verify_stage') as verify_stage,patch.object(r,'validate_capacity'),\
                 patch.object(r,'publish',return_value={}) as publish,patch.object(r,'copy_input') as copy:
                result=r.prepare(SimpleNamespace(resource_report=None))
            copy.assert_not_called();self.assertEqual(r.pin(original),before)
            self.assertEqual(original.read_bytes(),b'original initialization')
            self.assertEqual(verify_stage.call_args_list[0].args[0],previous)
            published=publish.call_args.args[1]
            self.assertEqual(published['staged_input_pins'],staged)
            self.assertEqual(published['deck_pin'],deck)
            self.assertFalse(result['transport_started'])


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


if __name__=='__main__':unittest.main()
