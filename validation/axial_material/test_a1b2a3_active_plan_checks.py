"""Reject stale bindings, incomplete proof, scientific upgrades and changed inputs."""
import copy
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import a1b2a3_active_plan_checks as p
import a1b2a3_prefix_forward_readback as reader


def proof_fixture():
    bp={'path':'binding','sha256':'a'*64};rp={'path':'clean','sha256':'b'*64}
    check=dict(schema=p.frozen.SCHEMA+'_CHECK',
        status='PASS_READONLY_PREFIX_FORWARD_BINDINGS_CHECK',readonly_admitted=True,
        full_identity_and_sha_checked=True,complete_request_state_bundle_chain_rechecked=True,
        full_resource_audits_rechecked=True,current_full_host_checked=True,
        runtime_files=7,original_inputs=10,staged_inputs=10,saved_output_files=14,
        live_dependency_files=2485,compiler_commands=117,new_attempts_authorized=0,
        transport_authorized=False,transport_started=False,execution_admitted=False)
    budget=dict(elapsed_seconds=2.,peak_rss_bytes=100*2**20,threads=1,wall_cap_seconds=300,rss_cap_bytes=512*2**20)
    proof=dict(schema='SPOT_ACTIVE_PLAN_CLEAN_BINDING_CHECK_V1',
        status='PASS_INDEPENDENT_FROZEN_BINDING_RECHECK',scope=str(p.C),future_output=str(p.OUT),
        frozen_source_count=212,binding_pin=bp,check=check,budget=budget,
        new_plan_authorized=False,compiler_started=False,initialization_started=False,
        transport_authorized=False,transport_started=False,execution_admitted=False)
    end=dict(status=proof['status'],report_pin=rp,binding_pin=bp,check=copy.deepcopy(check),
             budget=copy.deepcopy(budget),transport_started=False,execution_admitted=False)
    return proof,end,bp,rp

class CleanBindingTests(unittest.TestCase):
    def test_full_actual_readonly_proof(self):p.validate_clean_binding(*proof_fixture())
    def test_check_schema_cannot_be_missing_or_old(self):
        for schema in (None,'SPOT_PREFIX_FORWARD_READONLY_BINDINGS_V2_CHECK'):
            a,b,c,d=proof_fixture();a['check']['schema']=schema
            with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_missing_complete_chain(self):
        for key in ('full_identity_and_sha_checked','complete_request_state_bundle_chain_rechecked',
                    'full_resource_audits_rechecked','current_full_host_checked','readonly_admitted'):
            with self.subTest(key=key):
                a,b,c,d=proof_fixture();a['check'][key]=False
                with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_shortened_counts(self):
        for key in ('runtime_files','original_inputs','staged_inputs','saved_output_files',
                    'live_dependency_files','compiler_commands'):
            with self.subTest(key=key):
                a,b,c,d=proof_fixture();a['check'][key]-=1
                with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_boolean_count_rejected(self):
        a,b,c,d=proof_fixture();a['check']['new_attempts_authorized']=False
        with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_old_scope_is_not_new_proof(self):
        for key in ('scope','future_output','schema','status'):
            with self.subTest(key=key):
                a,b,c,d=proof_fixture();a[key]='old'
                with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_changed_binding_or_report_pin(self):
        a,b,c,d=proof_fixture();b['binding_pin']={'path':'other'}
        with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
        a,b,c,d=proof_fixture();b['report_pin']={'path':'other'}
        with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_no_permission_upgrade(self):
        for key in ('new_plan_authorized','compiler_started','initialization_started',
                    'transport_authorized','transport_started','execution_admitted'):
            with self.subTest(key=key):
                a,b,c,d=proof_fixture();a[key]=True
                with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_terminal_covers_final_time_and_peak(self):
        for key,value in (('elapsed_seconds',1.),('peak_rss_bytes',1)):
            a,b,c,d=proof_fixture();b['budget'][key]=value
            with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_original_limits_remain(self):
        for key,value in (('elapsed_seconds',300.),('peak_rss_bytes',512*2**20),('threads',2)):
            a,b,c,d=proof_fixture();a['budget'][key]=value
            with self.assertRaises(Exception):p.validate_clean_binding(a,b,c,d)
    def test_actual_terminal_rejects_running_failed_or_ambiguous(self):
        for row in ({'exit_code':True,'output':'{}'}, {'exit_code':1,'output':'{}'},
                    {'session_id':7,'exit_code':0,'output':'{}'},
                    {'exit_code':0,'output':'{"status":"PASS","status":"FAIL"}'}):
            with self.subTest(row=row),self.assertRaises(Exception):p.terminal({'calls':[row]})

class ScientificAndInventoryTests(unittest.TestCase):
    def test_fixture_counter_counts_linked_rejection_bytes_without_following_alias(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'raw').write_bytes(b'abc')
            os.link(root/'raw',root/'hard')
            (root/'alias').symlink_to('raw')
            (root/'dir').mkdir();(root/'dir'/'data').write_bytes(b'12345')
            self.assertEqual(p.fixture_bytes(root),3+3+3+5)
    def test_fixed_scientific_contract_and_wire_sources_unchanged(self):
        self.assertEqual(p.science.contract_sha256(),p.CRITERIA_SHA)
        paths={
            'a1b2a3_prefix_forward_criteria.py':'bc31cfab659cb20e07b95f9e1cb25d633fc1c2ee988d8797a61964b3f06c50b6',
            'a1b2a3_prefix_forward_readback.py':'73a27038f53d848fd26381636307626e21129415f35e9c27daf8af634e924cc1',
            'a1b2a3_prefix_forward_model.py':'b8f1e00bf82c29d9308d03f8084dd6a31450eaf1a7a223bbb5b45508725a0170'}
        for name,sha in paths.items():
            self.assertEqual(hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest(),sha)
    def test_active_saved_inventory_and_consumed_failure_preserved(self):
        value,pin=p.Registry(lambda:None).doc(p.BINDING)
        self.assertEqual(pin['sha256'],p.BINDING_SHA)
        p.inventory_check(value,lambda:None)
    def test_saved_failure_closure_cannot_be_relabelled(self):
        value,_=p.Registry(lambda:None).doc(p.BINDING)
        value['historical_evidence']['consumed_forward_failure']['new_attempts_authorized']=1
        with self.assertRaises(Exception):p.inventory_check(value,lambda:None)
    def test_saved_initialization_provenance_cannot_be_shortened(self):
        value,_=p.Registry(lambda:None).doc(p.BINDING)
        value['historical_evidence']['saved_stage']['original_inputs']=9
        with self.assertRaises(Exception):p.inventory_check(value,lambda:None)
    def test_actual_failed_transport_still_refused(self):
        path=p.ROOT/'validation/artifacts/a1b2a3-prefix-forward-test-20261031/axial.log'
        with path.open('rb') as stream:
            with self.assertRaisesRegex(ValueError,'loop freeze'):
                reader.read_stream(stream)
    def test_old_source_count_and_binding_protocol_cannot_be_reused(self):
        proof,end,bp,rp=proof_fixture()
        proof['frozen_source_count']=171
        with self.assertRaises(Exception):p.validate_clean_binding(proof,end,bp,rp)
    def test_raw_old_failure_bytes_and_baseline_are_not_replaced(self):
        pins={
          'a1b2a3-prefix-forward-test-20261031/axial.log':'4c594f5c540524df1e928fd46b119b8c3bfa86752622f45ed1b02cdbd2d2cb06',
          'a1b2a3-equation-test-20261027/axial.log':'4c8ce6f0b3745b9fd8a3d6e7216f81da69186ee3bf2d21323e1a2c5b4b0fe014'}
        for name,sha in pins.items():
            h=hashlib.sha256()
            with (p.ROOT/'validation/artifacts'/name).open('rb') as stream:
                for block in iter(lambda:stream.read(65536),b''):h.update(block)
            self.assertEqual(h.hexdigest(),sha)
    def test_no_native_or_transport_called_by_checks(self):
        for event,args in (('subprocess.Popen',()),('os.system',()),('os.posix_spawn',()),('os.exec',())):
            with self.assertRaises(Exception):p.ban_process(event,args)

if __name__=='__main__':unittest.main()
