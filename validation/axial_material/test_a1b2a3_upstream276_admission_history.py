"""Pure rejection tests for saved history, no historical Host or parser replay."""
import copy
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import a1b2a3_upstream276_admission_history as h


def clone(x):
    return copy.deepcopy(x)


def fixture(name, directory=h.C):
    return json.loads((directory/name).read_bytes())


def result_fixture():
    plan=fixture('MANIFEST.json',h.R)['plan_pin']
    result=dict(schema='A1B2A3_AXIAL_UPSTREAM279_RESULT_V1',plan_pin=plan,
                status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,
                axial_output_pin=None,failure="RuntimeError('own-child wall cap reached')",
                diagnostic_error=None,cleanup_errors=[],no_retry=True,
                upstream279_diagnostic=dict(completed_upstream279_blocks=30,event_count=690,
                    truncated_final_record=None,upstream279_trace_limit_observed=False))
    for k in ('AAA_qualified','ABA_admitted','physics_qualified','complete_physics_equivalence',
              'full_coupled_convergence_claimed','online_BOOT_qualified','GLOBAL_or_PROJECT_produced'):
        result[k]=False
    return result,dict(plan_pin=clone(plan),no_retry=True),plan


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h.install_process_ban()
        cls.failure=fixture('VERIFY_INITIAL_FAILURE_TOOLS.json')
        cls.repair=fixture('VERIFICATION.json',h.R)
        cls.recovery=fixture('RECOVERY_MANIFEST.json',h.I/'recovered/tmp-evidence')
        cls.suite=fixture('SUITE.json',h.S)
        cls.reports={p:fixture(p.upper()+'.json',h.S) for p in ('gap','rest','checks')}
        cls.tools={p:fixture(p.upper()+'_TOOLS.json',h.S) for p in cls.reports}

    def test_actual_three_failure_receipts_remain_failed(self):
        for label in ('INITIAL','MALLOC','GC'):
            result=h.check_failure(fixture('VERIFY_'+label+'_FAILURE_TOOLS.json'))
            self.assertEqual(result['original_exit_code'],1)
            self.assertGreater(result['peak_rss_bytes'],512*2**20)

    def test_terminal_boolean_code_is_not_integer(self):
        d=clone(self.failure);d['original_integer_exit_code']=True
        with self.assertRaises(h.Refusal): h.closed(d,1)
        d=clone(self.failure);d['actual_terminal_return']['exit_code']=True
        d['actual_tool_returns'][-1]=clone(d['actual_terminal_return'])
        with self.assertRaises(h.Refusal): h.closed(d,1)

    def test_running_or_earlier_closed_return_is_not_terminal(self):
        d=clone(self.failure);d['actual_tool_returns'][-1]['session_id']=123
        d['actual_terminal_return']=clone(d['actual_tool_returns'][-1])
        with self.assertRaises(h.Refusal): h.closed(d,1)
        d=clone(self.failure);d['actual_tool_returns'].insert(0,dict(exit_code=0,output=''))
        with self.assertRaises(h.Refusal): h.closed(d,1)

    def test_terminal_must_match_last_real_return(self):
        d=clone(self.failure);d['actual_terminal_return']['output']='fabricated'
        with self.assertRaises(h.Refusal): h.closed(d,1)

    def test_failure_reason_and_actual_peak_are_not_inferred(self):
        for key,value in [('reason','some other failure'),('sampled_host_peak_rss_bytes',512*2**20),
                          ('native_started',True),('prohibited_process_events',['os.exec'])]:
            d=clone(self.failure);end=d['actual_terminal_return']
            first=h.first_json(end['output']);first[key]=value
            end['output']=json.dumps(first)+'\ntraceback'
            d['actual_tool_returns'][-1]=clone(end)
            with self.subTest(key=key),self.assertRaises(h.Refusal): h.check_failure(d)

    def test_stopped_result_can_never_grant_science(self):
        r,c,p=result_fixture();self.assertFalse(h.check_result(r,c,p)['scientific_acceptance'])
        for key,value in [('status','PASS'),('completed_stages',['axial']),('scientific_readback',{}),
                          ('axial_output_pin',{}),('physics_qualified',True),('no_retry',False)]:
            altered=clone(r);altered[key]=value
            with self.subTest(key=key),self.assertRaises(h.Refusal): h.check_result(altered,c,p)

    def test_historical_plan_not_substituted_with_current_device(self):
        r,c,p=result_fixture();c['plan_pin']['identity'][0]+=1
        with self.assertRaises(h.Refusal): h.check_result(r,c,p)

    def test_result_counts_or_truncated_prefix_not_silently_accepted(self):
        r,c,p=result_fixture()
        for key,value in [('event_count',691),('completed_upstream279_blocks',True),
                          ('truncated_final_record','partial'),('upstream279_trace_limit_observed',True)]:
            altered=clone(r);altered['upstream279_diagnostic'][key]=value
            with self.subTest(key=key),self.assertRaises(h.Refusal): h.check_result(altered,c,p)

    def test_repaired_pass_preserves_no_original_verify_no_science(self):
        h.check_repaired_report(self.repair)
        for key,value in [('direct_original_verify_called',True),('scientific_acceptance',True),
                          ('full_saved_verification_performed',False),('peak_rss_bytes',512*2**20),
                          ('prohibited_process_events',['subprocess.Popen'])]:
            d=clone(self.repair);d[key]=value
            with self.subTest(key=key),self.assertRaises(h.Refusal): h.check_repaired_report(d)

    def test_repaired_derivation_must_be_reversible(self):
        d=clone(self.repair);d['ast_derivation']['reverse_derivation_ast_exact']=False
        with self.assertRaises(h.Refusal): h.check_repaired_report(d)
        d=clone(self.repair);d['reader_derivation']['transformed_layers']=13
        with self.assertRaises(h.Refusal): h.check_repaired_report(d)

    def test_complete_six_recovered_nine_missing_mapping(self):
        restored,missing=h.check_recovery(self.recovery)
        self.assertEqual(len(restored),6);self.assertEqual(len(missing),9)
        self.assertTrue(all(p['historical_execution_only'] for p in restored))

    def test_omitted_or_duplicate_missing_evidence_refused(self):
        d=clone(self.recovery);d['rows'].pop()
        with self.assertRaises(h.Refusal): h.check_recovery(d)
        d=clone(self.recovery);d['rows'][-1]=clone(d['rows'][0])
        with self.assertRaises(h.Refusal): h.check_recovery(d)

    def test_recovered_bytes_wrong_sha_or_recreated_old_path_refused(self):
        for mutation in ('sha','oldpath','unrelated'):
            d=clone(self.recovery);row=next(r for r in d['rows'] if r['recovered_pin'])
            if mutation=='sha': row['recovered_pin']['sha256']='0'*64
            elif mutation=='oldpath': row['recovered_pin']['path']=row['original_pin']['path']
            else: row['recovered_pin']['path']='/private/tmp/unrelated.py'
            with self.subTest(mutation=mutation),self.assertRaises(h.Refusal): h.check_recovery(d)

    def test_recovery_does_not_claim_original_identity_restored(self):
        d=clone(self.recovery);d['original_current7_restored']=True
        with self.assertRaises(h.Refusal): h.check_recovery(d)

    def test_actual_89_suite_and_81_fixture_coverage(self):
        h.check_suite(self.suite,self.reports,self.tools)
        self.assertEqual(len(self.suite['original_test_ids']),68)

    def test_89_suite_dropped_old_test_is_refused(self):
        s=clone(self.suite);s['original_test_ids'][0]='decoy'
        with self.assertRaises(h.Refusal): h.check_suite(s,self.reports,self.tools)
        r=clone(self.reports);r['rest']['executed_test_ids'][0]='decoy'
        with self.assertRaises(h.Refusal): h.check_suite(self.suite,r,self.tools)

    def test_suite_child_failure_and_skipped_test_refused(self):
        t=clone(self.tools);t['checks']['returncode']=1
        with self.assertRaises(h.Refusal): h.check_suite(self.suite,self.reports,t)
        r=clone(self.reports);r['checks']['skipped']=1
        with self.assertRaises(h.Refusal): h.check_suite(self.suite,r,self.tools)
        r=clone(self.reports);r['checks']['errors']=False
        with self.assertRaises(h.Refusal): h.check_suite(self.suite,r,self.tools)

    def test_no_invented_cross_gap_propagation(self):
        r=clone(self.reports);r['gap']['observed']['unobserved_intervals']=[]
        with self.assertRaises(h.Refusal): h.check_suite(self.suite,r,self.tools)
        r=clone(self.reports);r['gap']['observed']['requested_inner_iterations']=64
        with self.assertRaises(h.Refusal): h.check_suite(self.suite,r,self.tools)

    def test_archive_single_member_bound_and_trailing_garbage(self):
        raw=b'{"x":1}'
        packed=gzip.compress(raw,mtime=0)
        self.assertEqual(h.inflate(packed,'gzip'),raw)
        for bad in (packed+b'tail',packed+packed,packed[:-1]):
            with self.assertRaises(h.Refusal): h.inflate(bad,'gzip')
        with self.assertRaises(h.Refusal): h.inflate(packed,'gzip',len(raw))

    def test_json_duplicate_nonfinite_and_boolean_equality(self):
        for raw in (b'{"a":1,"a":2}',b'{"a":NaN}'):
            with self.assertRaises(h.Refusal): h.load_json(raw)
        self.assertFalse(h.same({'exit_code':True},{'exit_code':1}))

    def test_exact_current_file_wrong_path_sha_and_identity(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td).resolve()/'evidence.json';p.write_bytes(b'{}')
            pin=h.identity.stable_current_pin(p)
            self.assertEqual(h.read_exact(pin,lambda:None,10),b'{}')
            for key,value in [('sha256','0'*64),('identity',[pin['identity'][0]+1,*pin['identity'][1:]])]:
                bad=clone(pin);bad[key]=value
                with self.subTest(key=key),self.assertRaises(h.Refusal): h.read_exact(bad,lambda:None,10)
            symlink=p.parent/'link.json';symlink.symlink_to(p)
            bad=clone(pin);bad['path']=str(symlink)
            with self.assertRaises(h.Refusal): h.read_exact(bad,lambda:None,10)

    def test_read_checkpoint_failure_propagates(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td).resolve()/'evidence.json';p.write_bytes(b'{}')
            pin=h.identity.stable_current_pin(p)
            def refusal(): raise h.Refusal('budget expired')
            with self.assertRaisesRegex(h.Refusal,'budget expired'): h.read_exact(pin,refusal,10)

    def test_missing_path_cannot_be_requested_as_current_dependency(self):
        e=object.__new__(h.Evidence);e.rows={};e.required={}
        with self.assertRaises(h.Refusal): e.pin(h.OLD_TMP+'baseline.json')

    def test_process_audit_bans_without_spawning_any_child(self):
        # An enclosing entry point may register an earlier rejecting hook.
        # Test this module's exact closure without dispatching global audit hooks.
        with mock.patch.object(h, '_BAN_INSTALLED', False), mock.patch.object(h.sys, 'addaudithook') as register:
            h.install_process_ban()
            register.assert_called_once()
            hook = register.call_args.args[0]
        for event in h.PROCESS_EVENTS:
            with self.subTest(event=event),self.assertRaises(h.Refusal): hook(event, ())
        self.assertIsNone(hook('unrelated.readonly.event', ()))


if __name__ == '__main__':
    unittest.main()
