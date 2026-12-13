"""Read-only scope, variable scheduling and formal authorization regressions."""
import copy
from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest import mock
import a1b2a3_active_plan as p


def evidence():
    return dict(binding_pin=dict(path=str(p.BINDING), size_bytes=1, sha256=p.BINDING_SHA),
        criteria=p.science.contract(), criteria_sha256=p.CRITERIA_SHA, source_pins={},
        tests=dict(report_pin={'path':str(p.C/'TESTS_01.json.gz')},
                   tool_pin={'path':str(p.C/'TESTS_01_TOOL_RETURN.json')}))


def plan(formal=False):
    return dict(schema=p.SCHEMA, kind='READONLY_HOST' if formal else 'DRAFT',
        qualification=copy.deepcopy(p.QUALIFICATION), limits=dict(p.LIMITS),
        proposed_caps=dict(p.CAPS), authorization_pin={'path':'new authority'} if formal else None,
        evidence=evidence(), future_output=str(p.OUT), intervention=p.intervention(),
        next_execution_requirements=p.requirements())


class ShapeTests(unittest.TestCase):
    def test_draft_and_formal_shape_do_not_grant_transport(self):
        for formal in (False,True):
            value=plan(formal);p.validate_shape(value)
            self.assertFalse(value['qualification']['transport_authorized'])
            self.assertEqual(value['qualification']['new_attempts_authorized'],0)

    def test_exact_scientific_contract_is_reused(self):
        self.assertEqual(p.science.contract_sha256(),p.CRITERIA_SHA)
        self.assertEqual(p.CRITERIA_SHA,'4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349')
        for key,value in (('criteria_sha256','0'*64),('criteria',{})):
            row=plan();row['evidence'][key]=value
            with self.assertRaises(p.frozen.Refusal):p.validate_shape(row)

    def test_loop_schedule_is_exact_but_total_group_count_may_decrease(self):
        row=p.intervention()
        self.assertEqual(row['first_sweep_groups'],370)
        self.assertEqual(row['later_sweep_groups'],'371-active_from')
        self.assertEqual((371-1,371-279),(370,92))
        self.assertEqual((row['loop_groups_per_completed_sweep'],row['complete_window_loop_group_solves']),(92,30*92))
        self.assertEqual(row['active_window'],dict(outer=1,first_inner=1,last_inner=30))
        self.assertNotIn('group_solves_per_sweep',row)
        self.assertIn('NPSYS(g)==g',row['loop_npsys_assert'])

    def test_schedule_loosening_and_false_full_sweep_claim_are_rejected(self):
        for key,value in (('mode','first-forward-prefix'),('first_sweep_groups',648),
                ('later_sweep_groups',370),('active_from_max',280),('active_from_min',0),
                ('loop_groups_per_completed_sweep',91),('complete_window_loop_group_solves',2759),
                ('loop_npsys_assert','optional'),('active_window',dict(outer=1,first_inner=1,last_inner=29)),
                ('group_solves_per_sweep',370),('natural_early_end','PASS')):
            row=plan();row['intervention'][key]=value
            with self.subTest(key=key),self.assertRaises(p.frozen.Refusal):p.validate_shape(row)

    def test_original_limits_and_once_no_retry_remain(self):
        expected=dict(native_seconds=20,host_seconds=300,rss_bytes=512*2**20,threads=1,
            attempts=1,retries=0,output_bytes=128*2**20,log_bytes=32*2**20,control_bytes=3*2**20)
        self.assertEqual(p.LIMITS,expected)
        for key in expected:
            row=plan();row['limits'][key]+=1
            with self.subTest(key=key),self.assertRaises(p.frozen.Refusal):p.validate_shape(row)

    def test_failure_history_and_unknown_scientific_status_cannot_upgrade(self):
        for key,value in (('transport_started',True),('execution_admitted',True),
                ('execution_claim_created',True),('new_attempts_authorized',1),
                ('scientific_acceptance','PASS'),('original_baseline_exit_code_known',True),
                ('original_baseline_failure_preserved',False),('consumed_forward_trial_preserved',False),
                ('loop_freeze_failure_preserved',False)):
            row=plan();row['qualification'][key]=value
            with self.subTest(key=key),self.assertRaises(p.frozen.Refusal):p.validate_shape(row)

    def test_old_binding_or_output_or_schema_is_refused(self):
        for target,key,value in (('evidence','binding_pin',{'path':'old','sha256':p.BINDING_SHA}),
                ('evidence','binding_pin',{'path':str(p.BINDING),'sha256':'0'*64}),
                (None,'future_output','old'),(None,'schema','SPOT_PREFIX_FORWARD_READONLY_PLAN_V1'),
                (None,'next_execution_requirements',[])):
            row=plan();(row if target is None else row[target])[key]=value
            with self.assertRaises(p.frozen.Refusal):p.validate_shape(row)

    def test_exact_authority_role_and_kind(self):
        for formal in (False,True):
            row=plan(formal);row['authorization_pin']=None if formal else {'path':'old'}
            with self.assertRaises(p.frozen.Refusal):p.validate_shape(row)
        row=plan();row['kind']='EXECUTION'
        with self.assertRaises(p.frozen.Refusal):p.validate_shape(row)


class AuthorizationTests(unittest.TestCase):
    def auth(self):
        return dict(schema=p.AUTH_SCHEMA,scope=str(p.C),approved_caps=dict(p.CAPS),
            unchanged_limits=dict(p.LIMITS),user_statement='New scope exact quota, formal read-only admission only',transport_authorized=False)

    def test_new_exact_scope_authority_only(self):
        registry=mock.Mock();registry.doc.return_value=(self.auth(),{'path':'authorized'})
        with mock.patch.object(p,'Registry',return_value=registry):
            self.assertEqual(p.authorization(lambda:None),{'path':'authorized'})
        registry.doc.assert_called_once_with(p.C/'RESOURCE_AUTHORIZATION.json.gz')

    def test_build_authority_old_caps_and_transport_permission_are_rejected(self):
        for key,value in (('scope',str(p.BINDING.parent)),('schema','SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_AUTHORIZATION_V1'),
                ('approved_caps',dict(fresh_bytes=53*2**27,source_bytes=336*2**20)),
                ('unchanged_limits',dict(p.LIMITS,attempts=2)),('user_statement',' '),
                ('transport_authorized',True),('extra',False)):
            row=self.auth();row[key]=value;registry=mock.Mock();registry.doc.return_value=(row,{})
            with self.subTest(key=key),mock.patch.object(p,'Registry',return_value=registry),self.assertRaises(p.frozen.Refusal):
                p.authorization(lambda:None)

    def test_no_execution_or_process_probe_through_readonly_entry(self):
        for event in ('subprocess.Popen','os.execv','os.spawn','os.posix_spawn','os.fork','os.system','os.kill','os.killpg'):
            with self.assertRaises(RuntimeError):p.ban_process(event,())
        p.ban_process('open',())

    def test_control_names_and_prewrite_reserve(self):
        for name in ('../x.json','/tmp/x.json','sub/x.json','x.txt','',None):
            with self.assertRaises(p.frozen.Refusal):p.control_file(name)
        with mock.patch.object(p,'control_bytes',return_value=p.LIMITS['control_bytes']-128*1024), \
             mock.patch.object(p.os,'open') as write,self.assertRaises(p.frozen.Refusal):
            p.publish('REFUSED.json.gz',{'x':1},lambda:None)
        write.assert_not_called()

    def test_future_output_must_remain_absent(self):
        with mock.patch.object(p.os.path,'lexists',return_value=True),self.assertRaises(p.frozen.Refusal):
            p.absent_output()


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.stack=self.enterContext(ExitStack())
        self.budget=SimpleNamespace(started=100.,check=mock.Mock(),facts=lambda:{'fixture':True})
        self.evidence=evidence()
        self.report=dict(prepared_forecast={'gates':{'fresh':True}},execution_forecast={'gates':{'fresh':True}})
        self.collect=self.stack.enter_context(mock.patch.object(p,'collect',return_value=self.evidence))
        self.resources=self.stack.enter_context(mock.patch.object(p.resources,'collect',return_value=self.report))
        self.validate=self.stack.enter_context(mock.patch.object(p.resources,'validate_report'))
        self.absent=self.stack.enter_context(mock.patch.object(p,'absent_output'))
        self.publish=self.stack.enter_context(mock.patch.object(p,'publish',return_value={'path':'new plan'}))
        self.authority=self.stack.enter_context(mock.patch.object(p,'authorization',return_value={'path':'new authority'}))

    def test_draft_describes_blocked_full_budget_without_claiming_admission(self):
        self.report['execution_forecast']['gates']['fresh']=False
        result=p.prepare(self.budget,'TESTS_01.json.gz','TESTS_01_TOOL_RETURN.json')
        self.assertEqual(result['status'],'DRAFT_WITH_RESOURCE_BLOCKS')
        self.assertFalse(result['read_only_host_admitted']);self.authority.assert_not_called()
        self.assertEqual(self.publish.call_args.args[0],'DRAFT_PLAN.json.gz')
        self.assertEqual(self.collect.call_count,2)

    def test_formal_complete_gates_and_same_auth_are_required_before_publication(self):
        result=p.prepare(self.budget,'TESTS_01.json.gz','TESTS_01_TOOL_RETURN.json',formal=True)
        self.assertEqual(result['status'],'PASS_READONLY_HOST_ADMISSION')
        self.assertFalse(result['transport_authorized'])
        self.assertEqual(self.authority.call_count,2)
        self.assertEqual(self.publish.call_args.args[0],'PLAN.json.gz')

    def test_formal_resource_block_prevents_plan_publication(self):
        self.report['execution_forecast']['gates']['fresh']=False
        with self.assertRaises(p.frozen.Refusal):p.prepare(self.budget,'tests','terminal',formal=True)
        self.publish.assert_not_called()

    def test_missing_or_changed_authorization_prevents_publication(self):
        self.authority.side_effect=RuntimeError('no new authorization')
        with self.assertRaises(RuntimeError):p.prepare(self.budget,'tests','terminal',formal=True)
        self.publish.assert_not_called()
        self.authority.side_effect=[{'path':'first'},{'path':'changed'}]
        with self.assertRaisesRegex(p.frozen.Refusal,'authorization changed'):
            p.prepare(self.budget,'tests','terminal',formal=True)
        self.publish.assert_not_called()

    def test_evidence_drift_is_not_hidden_by_valid_resource_report(self):
        self.collect.side_effect=[self.evidence,dict(self.evidence,baseline_summary={'changed':True})]
        with self.assertRaisesRegex(p.frozen.Refusal,'evidence changed'):
            p.prepare(self.budget,'tests','terminal')
        self.publish.assert_not_called()

    def test_check_draft_rechecks_current_evidence_and_full_budget(self):
        stored=plan();registry=mock.Mock();registry.doc.return_value=(stored,{'path':str(p.C/'DRAFT_PLAN.json.gz')})
        with mock.patch.object(p,'Registry',return_value=registry):
            result=p.check_plan(self.budget)
        self.assertEqual(result['status'],'PASS_DRAFT_AUTHORIZATION_REQUIRED')
        self.collect.assert_called_once_with(self.budget.check,'TESTS_01.json.gz','TESTS_01_TOOL_RETURN.json')
        self.resources.assert_called_once_with(self.budget.check,owner_started=100.)
        self.publish.assert_not_called();self.authority.assert_not_called()

    def test_wrong_filename_role_refused_before_new_evidence(self):
        registry=mock.Mock();registry.doc.return_value=(plan(True),{'path':'old'})
        with mock.patch.object(p,'Registry',return_value=registry),self.assertRaisesRegex(p.frozen.Refusal,'filename role'):
            p.check_plan(self.budget)
        self.collect.assert_not_called()

    def test_formal_role_is_boolean_and_resource_constants_agree(self):
        for value in (1,None,'yes'):
            with self.assertRaises(p.frozen.Refusal):p.prepare(self.budget,'tests','terminal',formal=value)
            with self.assertRaises(p.frozen.Refusal):p.check_plan(self.budget,formal=value)
        self.assertEqual((p.C,p.OUT,p.CAPS,p.LIMITS),(p.resources.C,p.resources.OUT,p.resources.CAPS,p.resources.LIMITS))


if __name__=='__main__':unittest.main()
