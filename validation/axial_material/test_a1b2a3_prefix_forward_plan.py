"""Frozen boundaries, terminal authenticity and non-executing PLAN tests."""
import copy
import json
import unittest
from unittest import mock
import a1b2a3_prefix_forward_plan as p


def plan():
    return dict(schema=p.SCHEMA,kind='DRAFT',qualification=copy.deepcopy(p.QUALIFICATION),
        limits=dict(p.LIMITS),proposed_caps=dict(p.CAPS),authorization_pin=None,
        evidence=dict(criteria=p.science.contract(),criteria_sha256=p.science.contract_sha256()),
        future_output=str(p.OUT),intervention=p.intervention(),next_execution_requirements=p.requirements())


def proof_fixture():
    bp={'path':'binding','sha256':'a'*64};rp={'path':'clean','sha256':'b'*64}
    check=dict(status='PASS_READONLY_PREFIX_FORWARD_BINDINGS_CHECK',readonly_admitted=True,
        full_identity_and_sha_checked=True,complete_request_state_bundle_chain_rechecked=True,
        full_resource_audits_rechecked=True,current_full_host_checked=True,
        runtime_files=7,original_inputs=10,staged_inputs=10,saved_output_files=14,
        live_dependency_files=2424,compiler_commands=117,new_attempts_authorized=0,
        transport_authorized=False,transport_started=False,execution_admitted=False)
    budget=dict(elapsed_seconds=2.,peak_rss_bytes=100*2**20,threads=1,wall_cap_seconds=300,rss_cap_bytes=512*2**20)
    proof=dict(schema='SPOT_PREFIX_FORWARD_PLAN_CLEAN_BINDING_CHECK_V1',
        status='PASS_INDEPENDENT_FROZEN_BINDING_RECHECK',scope=str(p.C),future_output=str(p.OUT),
        frozen_source_count=171,binding_pin=bp,check=check,budget=budget,
        new_plan_authorized=False,compiler_started=False,initialization_started=False,
        transport_authorized=False,transport_started=False,execution_admitted=False)
    end=dict(status=proof['status'],report_pin=rp,binding_pin=bp,check=copy.deepcopy(check),
             budget=copy.deepcopy(budget),transport_started=False,execution_admitted=False)
    return proof,end,bp,rp


class CleanBindingTests(unittest.TestCase):
    def test_full_actual_readonly_proof(self):p.validate_clean_binding(*proof_fixture())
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


class PlanBoundaryTests(unittest.TestCase):
    def test_actual_saved_inventory_and_full_provenance_are_distinct_shapes(self):
        value,_=p.Registry(lambda:None).doc(p.BINDING)
        p.inventory_check(value,lambda:None)
        broken=copy.deepcopy(value)
        broken['historical_evidence']['saved_stage']['original_inputs']=9
        with self.assertRaises(Exception):p.inventory_check(broken,lambda:None)
    def test_full_provenance_change_not_hidden_by_inventory_counts(self):
        value,_=p.Registry(lambda:None).doc(p.BINDING)
        value['historical_evidence']['saved_stage']['original_native_exit_code_known']=True
        with self.assertRaises(Exception):p.inventory_check(value,lambda:None)
    def test_valid_draft_and_formal_shape(self):
        value=plan();p.validate_shape(value)
        value['kind']='READONLY_HOST';value['authorization_pin']={'path':'new exact authority'};p.validate_shape(value)
    def test_kind_requires_corresponding_authority(self):
        value=plan();value['kind']='READONLY_HOST'
        with self.assertRaises(Exception):p.validate_shape(value)
        value=plan();value['authorization_pin']={'path':'old build scope'}
        with self.assertRaises(Exception):p.validate_shape(value)
    def test_no_scientific_or_execution_upgrade(self):
        for key,value in (('scientific_acceptance','PASS'),('execution_admitted',True),
                          ('execution_claim_created',True),('new_attempts_authorized',1),
                          ('original_baseline_exit_code_known',True),('transport_started',True)):
            row=plan();row['qualification'][key]=value
            with self.subTest(key=key),self.assertRaises(Exception):p.validate_shape(row)
    def test_original_limits_and_no_retry(self):
        for key,value in (('native_seconds',21),('rss_bytes',1024*2**20),('host_seconds',301),
                          ('threads',2),('attempts',2),('retries',1),('output_bytes',256*2**20)):
            row=plan();row['limits'][key]=value
            with self.subTest(key=key),self.assertRaises(Exception):p.validate_shape(row)
    def test_fixed_mode_and_timing(self):
        for key,value in (('mode','hold-prefix'),('first_inner_iteration',10),
                          ('resumes_original_jacobi_at_jt',3),('group_solves_per_sweep',648),
                          ('checkpoints',[1,10,20,40]),('prefix_feed_anchor_control','enabled')):
            row=plan();row['intervention'][key]=value
            with self.subTest(key=key),self.assertRaises(Exception):p.validate_shape(row)
    def test_altered_criteria_or_hash_refused(self):
        row=plan();row['evidence']['criteria']['new_floor']=1e-12
        with self.assertRaises(Exception):p.validate_shape(row)
        row=plan();row['evidence']['criteria_sha256']='0'*64
        with self.assertRaises(Exception):p.validate_shape(row)
    def test_old_output_and_missing_future_requirements(self):
        row=plan();row['future_output']='old'
        with self.assertRaises(Exception):p.validate_shape(row)
        row=plan();row['next_execution_requirements']=[]
        with self.assertRaises(Exception):p.validate_shape(row)
    def test_future_output_must_stay_absent(self):
        with mock.patch.object(p.os.path,'lexists',return_value=True),self.assertRaises(Exception):p.absent_output()
    def test_control_path_traversal_refused(self):
        for name in ('../foo.json','/tmp/foo.json','nested/foo.json','foo.txt',''):
            with self.subTest(name=name),self.assertRaises(Exception):p.control_file(name)
        self.assertEqual(p.control_file('TESTS_01.json.gz'),p.C/'TESTS_01.json.gz')
    def test_write_before_control_limit_refused(self):
        with mock.patch.object(p,'control_bytes',return_value=p.LIMITS['control_bytes']-128*1024),self.assertRaises(Exception):
            p.publish('should_not_exist.json.gz',{'x':1},lambda:None)
    def test_new_exact_resource_authorization(self):
        auth=dict(schema=p.AUTH_SCHEMA,scope=str(p.C),approved_caps=dict(p.CAPS),
            unchanged_limits=dict(p.LIMITS),user_statement='This round 6 GiB/248 MiB, read-only PLAN',transport_authorized=False)
        registry=mock.Mock();registry.doc.return_value=(auth,{'path':'authorized'})
        with mock.patch.object(p,'Registry',return_value=registry):self.assertEqual(p.authorization(lambda:None),{'path':'authorized'})
        for key,value in (('scope',str(p.frozen.CONTROL)),('schema',p.resources.previous.AUTHORIZATION_SCHEMA),
                          ('transport_authorized',True),('user_statement','')):
            bad=copy.deepcopy(auth);bad[key]=value;registry.doc.return_value=(bad,{'path':'old'})
            with self.subTest(key=key),mock.patch.object(p,'Registry',return_value=registry),self.assertRaises(Exception):
                p.authorization(lambda:None)
    def test_no_native_process_hook(self):
        for event in ('subprocess.Popen','os.exec','os.spawn','os.posix_spawn','os.fork','os.system','os.kill','os.killpg'):
            with self.subTest(event=event),self.assertRaises(RuntimeError):p.ban_process(event,())
        p.ban_process('open',())
    def test_shared_limits_match_resource_entry(self):
        self.assertEqual(p.LIMITS,p.resources.LIMITS)
        self.assertEqual(p.CAPS,p.resources.CAPS)
        self.assertEqual(p.C,p.resources.C);self.assertEqual(p.OUT,p.resources.OUT)


if __name__=='__main__':unittest.main()
