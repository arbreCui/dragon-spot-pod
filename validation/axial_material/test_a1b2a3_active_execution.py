"""Active scope, authority, fresh staging and complete lifecycle regressions."""
import gzip
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import a1b2a3_active_execution as r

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
        self.assertEqual(r.MODE,'first-forward-prefix-active-loop')
        self.assertEqual(value['loop_groups_per_completed_sweep'],92)
        self.assertEqual(value['complete_window_loop_group_solves'],2760)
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
            no_frozen_build_root_reused=True,full_shared_draft_pool_bytes=2*2**20,
            total_peak_bytes=120,nonfixture_bytes=100,linked_and_unlinked_peak_bytes=20)
    def test_exact_bounded_fixture_receipt(self):
        r.validate_fixture_evidence(self.proof())
    def test_missing_or_changed_scope_peak_or_cleanup_refused(self):
        for key,bad in [('path','/tmp/old'),('removed_empty_directory',False),
            ('all_fixture_bytes_count_as_source',False),('no_frozen_build_root_reused',False),
            ('full_shared_draft_pool_bytes',3*2**20),('total_peak_bytes',2*2**20),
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

    def test_unapproved_measurement_stays_in_old_quota_draft_pool(self):
        check=r.Budget()
        with patch.object(Path,'exists',return_value=False),patch.object(r.os.path,'lexists',return_value=False),\
             patch.object(r,'resource_authorization') as auth,patch.object(r,'full_resources') as full,\
             patch.object(r,'proposal_resources',return_value={'draft':True}) as proposal:
            self.assertEqual(r.measure_current_resources(check),{'draft':True})
        auth.assert_not_called();full.assert_not_called()
        proposal.assert_called_once_with(check,'before-output')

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

if __name__=='__main__':unittest.main()
