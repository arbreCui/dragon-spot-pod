"""Pure terminal80 binding contracts; no collector, native work or real fixtures."""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import unittest
from unittest import mock

import a1b2a3_terminal_binding as b


def pin(path,sha='a'*64,size=17):
    return dict(path=str(path),sha256=sha,size_bytes=size,identity=[1,2,0o100644,1,size,100,100])


def sources():
    return {p['path']:p for p in (pin('/synthetic/source-'+str(i)+'.py') for i in range(282))}


def candidate_fixture():
    rows = [dict(path='src/source-'+str(i)+'.f') for i in range(1478)]
    manifest = dict(sources=rows+copy.deepcopy(rows[:9]))
    scope = sources(); proof = dict(exact_three_source_inverse=True)
    candidate = dict(schema=b.worker.CANDIDATE_SCHEMA,status=b.worker.CANDIDATE_STATUS,
        protocol=b.recipe.protocol(b.MODE),qualification=copy.deepcopy(b.worker.QUALIFICATION),
        temporary_build_tree_required=False,build_report_temporary_paths_are_historical_only=True,
        source_derivation=proof,provenance_pins=scope,
        inventory={name:b.base.compact(pin(b.CANDIDATE/name)) for name in b.worker.RUNTIME_NAMES})
    return candidate,manifest,{'src/one.f':b'one'},proof,scope


def gate_fixture():
    pins = {role:pin(path,sha) for role,(path,sha) in b.GATE_PINS.items()}
    plan = dict(mode=b.recipe.parent.ON,output_path=str(b.GATE_OUT),context_path=str(b.GATE_OUT/'context'),
                claim_path=str(b.GATE_C/'EXECUTION_CLAIM.json'))
    auth = pin(b.GATE_C/'EXECUTION_AUTHORIZATION.json.gz')
    decision = dict(terminal_class='COMPLETE_JT60_INNER_NOT_PASSED',scientific_acceptance='INDETERMINATE')
    full = dict(status='BOUNDED_TRIAL_CLOSED_NO_RETRY',plan_pin=pins['plan'],authorization_pin=auth,
        claim_created=True,native_attempted=True,transport_started=True,retry_performed=False,
        claim_pin=pins['claim'],analysis_pin=pins['analysis'],authenticated_gate_decision=decision)
    result = {key:copy.deepcopy(full[key]) for key in ('status','plan_pin','authorization_pin',
        'claim_created','native_attempted','transport_started','retry_performed')}
    result.update(process_evidence_complete=True,original_initialization_unchanged=True,process_evidence_pin=pins['process'])
    saved = dict(status='PASS_SAVED_GATE_TRIAL_RECHECK_NO_TRANSPORT',execution_admitted=False,
        new_transport_started=False,transport_started=False,native_attempt_authenticated=True,
        saved_transport_started=True,saved_transport_authenticated=True,original_initialization_unchanged=True,
        scientific_acceptance='INDETERMINATE',plan_pin=pins['plan'],original_result_pin=pins['result'],
        original_tool_pin=pins['tool'],process_evidence_pin=pins['process'],analysis_pin=pins['analysis'],
        authenticated_gate_decision=copy.deepcopy(decision))
    return plan,result,full,saved,pins


class PureCase(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(Path,'is_symlink',return_value=False)
        patch.start(); self.addCleanup(patch.stop)


class IdentityTests(PureCase):
    def test_exact_current_scope_and_limits_do_not_inherit_attempts(self):
        self.assertEqual(b.MODE,'first-forward-prefix-active-terminal80')
        self.assertEqual(b.CAPS,dict(fresh_bytes=8992587776,source_bytes=543162368))
        self.assertEqual(b.LIMITS,dict(host_seconds=300,work_seconds=290,rss_bytes=536870912,threads=1))
        self.assertEqual((b.SOURCE_COUNT,b.ROOT_COUNT),(282,221))
        self.assertTrue(b.QUALIFICATION['readonly_admitted'])
        for key in ('transport_authorized','transport_started','initialization_started','compiler_started',
            'execution_admitted','execution_claim_created','new_plan_created','new_plan_authorized',
            'physics_qualified','numerical_equivalence_claimed','terminal_runtime_executed',
            'terminal_native_fixture_is_transport','full_runtime_abi_equivalence_claimed',
            'current_document_is_runtime_dependency','historical_resource_authority_promoted'):
            self.assertIs(b.QUALIFICATION[key],False,key)
        self.assertEqual(b.QUALIFICATION['new_attempts_authorized'],0)
        self.assertEqual(b.QUALIFICATION['scientific_acceptance'],'INDETERMINATE')

    def test_all_282_full_implementation_pins_are_required(self):
        value = sources(); self.assertIs(b.validate_sources(value),value)
        for change in ('missing','extra','compact','key','bool-size'):
            broken = copy.deepcopy(value); first = next(iter(broken))
            if change == 'missing': broken.pop(first)
            elif change == 'extra': broken['/synthetic/extra.py'] = pin('/synthetic/extra.py')
            elif change == 'compact': broken[first].pop('identity')
            elif change == 'key': broken['/synthetic/foreign.py'] = broken.pop(first)
            else: broken[first]['size_bytes'] = True
            with self.subTest(change=change),self.assertRaises(b.Refusal): b.validate_sources(broken)

    def test_seven_permanent_runtime_full_pins_cannot_be_old_or_compact(self):
        value = {name:pin(b.CANDIDATE/name) for name in b.worker.RUNTIME_NAMES}
        self.assertIs(b.validate_runtime_inventory(value),value)
        for change in ('missing','extra','compact','old-scope','temporary'):
            broken = copy.deepcopy(value)
            if change == 'missing': broken.pop('Dragon')
            elif change == 'extra': broken['extra'] = pin(b.CANDIDATE/'extra')
            elif change == 'compact': broken['Dragon'].pop('identity')
            elif change == 'old-scope': broken['Dragon']['path'] = str(b.old.CANDIDATE/'Dragon')
            else: broken['Dragon']['path'] = '/private/tmp/Dragon'
            with self.subTest(change=change),self.assertRaises(b.Refusal): b.validate_runtime_inventory(broken)

    def test_declared_imports_only_and_exact_dependency_identity(self):
        path = b.FOLDER/'a1b2a3_terminal_binding.py'; p = pin(path)
        b.validate_loaded_sources([str(path),'/outside/standard.py'],{str(path):p})
        with self.assertRaises(b.Refusal): b.validate_loaded_sources([str(b.ROOT/'undeclared.py')],{str(path):p})
        value = {str(path):p}; broken = copy.deepcopy(value); broken[str(path)]['identity'][1] += 1
        with self.assertRaises(b.Refusal): b.validate_dependency_map(broken,value)

    def test_strict_actual_terminal_rejects_still_running_boolean_exit_and_extra_json(self):
        terminal = dict(status='PASS',report_pin=pin('/synthetic/report'))
        tool = dict(calls=[dict(exit_code=0,output=json.dumps(terminal))])
        self.assertEqual(b.strict_terminal(tool),terminal)
        for row in (dict(exit_code=True,output='{}'),dict(exit_code=0,session_id=3,output='{}'),
                    dict(exit_code=0,output='{}\n{}'),dict(exit_code=0,output='{"x":1,"x":2}')):
            with self.assertRaises(b.Refusal): b.strict_terminal(dict(calls=[row]))


class CandidateTests(PureCase):
    def test_compact_archive_inventory_with_exact_new_provenance_is_accepted(self):
        args = candidate_fixture()
        self.assertIs(b.validate_candidate_shape(*args),args[0]['inventory'])
        self.assertEqual(args[0]['protocol']['terminal_event_count'],748)
        self.assertEqual(args[0]['protocol']['active_window']['inner_last'],80)

    def test_candidate_old_schema_mode_or_claimed_execution_is_rejected(self):
        for change in ('schema','mode','executed','tmp','old-proof','old-source-count'):
            candidate,manifest,changed,proof,scope = candidate_fixture()
            if change == 'schema': candidate['schema'] = b.old.worker.CANDIDATE_SCHEMA
            elif change == 'mode': candidate['protocol'] = b.recipe.parent.protocol(b.recipe.parent.ON)
            elif change == 'executed': candidate['qualification']['terminal_snapshot_executed'] = True
            elif change == 'tmp': candidate['temporary_build_tree_required'] = True
            elif change == 'old-proof': candidate['source_derivation'] = {}
            else: scope.pop(next(iter(scope)))
            with self.subTest(change=change),self.assertRaises(b.Refusal):
                b.validate_candidate_shape(candidate,manifest,changed,proof,scope)

    def test_full_inventory_is_not_confused_with_compact_candidate_archive(self):
        args = candidate_fixture(); candidate = args[0]
        candidate['inventory']['Dragon'] = pin(b.CANDIDATE/'Dragon')
        with self.assertRaises(b.Refusal): b.validate_candidate_shape(*args)

    def test_manifest_omission_duplicate_source_basename_or_foreign_runtime_rejected(self):
        for change in ('rows','unique','basename','runtime','extra-pin-key'):
            args = list(candidate_fixture()); candidate,manifest,changed,proof,scope = args
            if change == 'rows': manifest['sources'].pop()
            elif change == 'unique':
                # Rows 0..8 have deliberate repeated copies at the tail. Remove
                # a genuinely unique source while preserving the row count.
                manifest['sources'][9] = copy.deepcopy(manifest['sources'][10])
                self.assertEqual(len(manifest['sources']),1487)
                self.assertEqual(len({row['path'] for row in manifest['sources']}),1477)
            elif change == 'basename': changed['elsewhere/one.f'] = b'collision'
            elif change == 'runtime': candidate['inventory']['Dragon']['path'] = str(b.old.CANDIDATE/'Dragon')
            else: candidate['inventory']['Dragon']['undeclared'] = True
            with self.subTest(change=change),self.assertRaises(b.Refusal): b.validate_candidate_shape(*args)


class SavedGateTests(PureCase):
    def test_eight_fixed_current_gate_receipts_preserve_consumed_trial(self):
        self.assertIsNone(b.validate_gate_history_shape(*gate_fixture()))
        plan,result,full,saved,pins = gate_fixture()
        self.assertEqual(full['status'],'BOUNDED_TRIAL_CLOSED_NO_RETRY')
        self.assertFalse(saved['new_transport_started'])
        self.assertEqual(saved['scientific_acceptance'],'INDETERMINATE')

    def test_each_historical_pin_digest_or_scope_drift_is_rejected(self):
        for key in b.GATE_PINS:
            args = list(gate_fixture()); args[-1][key]['sha256'] = 'f'*64
            with self.subTest(key=key),self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)
        args = list(gate_fixture()); args[-1].pop('saved_tool')
        with self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)

    def test_old_active_plan_or_terminal80_plan_cannot_replace_gate_consumed_claim(self):
        for key,value in (('mode',b.MODE),('mode','first-forward-prefix-active-loop'),
                          ('claim_path',str(b.C/'EXECUTION_CLAIM.json')),
                          ('output_path',str(b.CANDIDATE))):
            args = list(gate_fixture()); args[0][key] = value
            with self.subTest(key=key,value=value),self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)

    def test_process_attempt_retry_incomplete_and_initialization_mutations_rejected(self):
        for index,key,value in ((1,'process_evidence_complete',False),(1,'original_initialization_unchanged',False),
            (2,'claim_created',False),(2,'native_attempted',False),(2,'retry_performed',True),
            (2,'transport_started',None),(2,'status','RETRY_AVAILABLE')):
            args = list(gate_fixture()); args[index][key] = value
            with self.subTest(key=key),self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)

    def test_saved_recheck_cannot_create_new_attempt_or_promote_physics(self):
        for key,value in (('execution_admitted',True),('new_transport_started',True),('transport_started',True),
            ('native_attempt_authenticated',False),('saved_transport_started',None),
            ('saved_transport_authenticated',False),('scientific_acceptance','CONVERGED')):
            args = list(gate_fixture()); args[3][key] = value
            with self.subTest(key=key),self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)
        args = list(gate_fixture()); args[3]['authenticated_gate_decision']['terminal_class'] = 'PASSED'
        with self.assertRaises(b.Refusal): b.validate_gate_history_shape(*args)

    def test_original_ten_inputs_and_saved_fourteen_preserve_separate_identity(self):
        original = {str(i):pin('/synthetic/original/'+str(i),sha=str(i)*64 if i else '0'*64) for i in range(10)}
        staged = {name:dict(p,path='/synthetic/staged/'+name) for name,p in original.items()}
        saved = {p['path']:p for p in staged.values()}
        saved.update({p['path']:p for p in (pin('/synthetic/result/'+str(i)) for i in range(4))})
        b.validate_initialization_maps(original,staged,saved)
        staged['3'] = dict(staged['3'],sha256='a'*64)
        with self.assertRaises(b.Refusal): b.validate_initialization_maps(original,staged,saved)


class CollectorBoundaryTests(PureCase):
    def test_binding_recheck_is_full_static_equality_and_returns_no_authority(self):
        value = dict(schema=b.SCHEMA,status=b.STATUS,mode=b.MODE,qualification=copy.deepcopy(b.QUALIFICATION),
                     live_dependency_pins={'/synthetic/data':pin('/synthetic/data')})
        with mock.patch.object(b,'collect',return_value=copy.deepcopy(value)):
            result = b.verify_binding(value)
        self.assertEqual((result['source_files'],result['runtime_files'],result['resource_roots']),(282,7,221))
        self.assertTrue(result['original_gate_claim_consumed'])
        self.assertFalse(result['transport_started']); self.assertFalse(result['new_plan_created'])
        changed = copy.deepcopy(value); changed['live_dependency_pins'] = {}
        with mock.patch.object(b,'collect',return_value=changed),self.assertRaises(b.Refusal): b.verify_binding(value)

    def test_explicit_durable_map_rejects_unlabelled_or_conflicting_path(self):
        registry = mock.Mock()
        p = pin('/synthetic/data')
        b._add_explicit_map(registry,{p['path']:p})
        registry.add.assert_called_once_with(p['path'],expected=p,tool=True)
        with self.assertRaises(b.Refusal): b._add_explicit_map(registry,{'ambiguous':p})

    def test_cli_original_clock_and_no_dynamic_old_collector_are_explicit(self):
        source = Path(b.__file__).read_text(); tree = ast.parse(source)
        self.assertLess(source.index('STARTED = time.monotonic()'),source.index('import argparse'))
        self.assertIn('legacy.Budget(STARTED)',source)
        self.assertIn('STARTED+300-time.monotonic()',source)
        self.assertLess(source.index('print(json.dumps'),source.rindex('signal.setitimer(signal.ITIMER_REAL,0)'))
        for row in ast.walk(tree):
            if isinstance(row,ast.Call) and isinstance(row.func,ast.Attribute):
                self.assertNotIn(row.func.attr,('run','run_suite','run_worker','check_saved','check_plan',
                    'preflight_probe','monitor_bounded','Popen','system','unlink','mkdir'))
                if row.func.attr == 'collect': self.assertNotIsInstance(row.func.value,ast.Name)
        self.assertIn('resources.full_resources(budget.check,owner_started=budget.started)',source)
        self.assertNotIn("registry.add(ROOT/'INPUTS_AND_RESULTS.md'",source)


if __name__ == '__main__': unittest.main()
