"""Pure alias-contract and bounded continuation regressions; no native child."""
from __future__ import annotations
import contextlib
import copy
import io
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import a1b2a3_axial_alias_contract as contract
import a1b2a3_axial_alias as driver
import a1b2a3_axial_alias_fd as fd

ORIGINAL_AXIAL = b'''XSM_FILE TRACK_AX :: FILE './axial_track.xsm' ;
XSM_FILE MACROLIB3 :: FILE './axial_macro.xsm' ;
XSM_FILE SYSTEM_NEXT :: FILE './initial_system.xsm' ;
XSM_FILE AX_OUT :: FILE './ax_current.xsm' ;
LINKED_LIST AX_CURRENT ;
MODULE FLU: SPOGBAL: SPOSTATE: END: ;
AX_CURRENT := FLU: MACROLIB3 TRACK_AX SYSTEM_NEXT ::
  EDIT -3 TYPE K B1 SIGS EXTE 500 5.00000000E-08 REBA OFF
  ACCE 3 0
  UNKT 5.00000000E-08 THER 740 5.00000000E-08 ;
AX_CURRENT := SPOGBAL: AX_CURRENT TRACK_AX SYSTEM_NEXT MACROLIB3 :: ;
AX_CURRENT := SPOSTATE: AX_CURRENT TRACK_AX SYSTEM_NEXT MACROLIB3 :: ;
AX_OUT := AX_CURRENT ;
ECHO "CURRENT-B-CONTEXT-AXIAL-ENGINEERING-COMPLETE" ;
END: ; QUIT "LIST" .
'''
INITIAL = '''XSM_FILE SYSOUT :: FILE './initial_system.xsm' ;
XSM_FILE MACRO :: FILE './axial_macro.xsm' ;
XSM_FILE AXTRACK :: FILE './axial_track.xsm' ;
XSM_FILE PACK :: FILE '/dev/fd/101' ;
XSM_FILE BASIS :: FILE './basis.xsm' ;
XSM_FILE GRCON :: FILE './global_rcon.xsm' ;
XSM_FILE RCON1 :: FILE '/dev/fd/102' ;
XSM_FILE RCON2 :: FILE '/dev/fd/103' ;
XSM_FILE RCON3 :: FILE './plane3_rcon.xsm' ;
MODULE SPOOPP64: END: ;
SYSOUT := SPOOPP64: MACRO AXTRACK PACK BASIS GRCON RCON1 RCON2 RCON3 :: RANK 1 EDIT 0 ;
ECHO "CURRENT-B-CONTEXT-INITIAL-SYSTEM-COMPLETE" ;
END: ; QUIT "LIST" .
'''
CORRECTED_AXIAL = ORIGINAL_AXIAL.replace(b'MACROLIB3', b'MACRO').replace(b'TRACK_AX', b'AXTRACK')
SAVED_LINKS = {'LINK.MACRO': 'MACRO', 'LINK.TRACK': 'AXTRACK'}


class NoExecution(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        for name in ('subprocess.Popen', 'os.system', 'os.execve', 'os.execv', 'os.execvp', 'os.execvpe'):
            self.stack.enter_context(mock.patch(name, side_effect=AssertionError('native/subprocess forbidden in pure alias test')))


class ContractTests(NoExecution):
    def test_only_eight_alias_tokens_change(self):
        self.assertEqual(ORIGINAL_AXIAL.count(b'MACROLIB3'), 4)
        self.assertEqual(ORIGINAL_AXIAL.count(b'TRACK_AX'), 4)
        actual = contract.derive_bytes(ORIGINAL_AXIAL)
        self.assertEqual(actual, CORRECTED_AXIAL)
        self.assertEqual(actual.replace(b'MACRO', b'MACROLIB3').replace(b'AXTRACK', b'TRACK_AX'), ORIGINAL_AXIAL)

    def test_modified_source_deck_or_second_derivation_is_refused(self):
        for raw in (CORRECTED_AXIAL, ORIGINAL_AXIAL+b'* new comment\n',
                    ORIGINAL_AXIAL.replace(b'EXTE 500', b'EXTE 1'),
                    ORIGINAL_AXIAL.replace(b'5.00000000E-08', b'5.00000000E-06'),
                    ORIGINAL_AXIAL.replace(b'ACCE 3 0', b'ACCE 3 1'),
                    ORIGINAL_AXIAL.replace(b'./axial_macro.xsm', b'./other_macro.xsm'),
                    ORIGINAL_AXIAL.replace(b'MODULE FLU:', b'MODULE OTHER:'),
                    ORIGINAL_AXIAL.replace(b'LINKED_LIST AX_CURRENT', b'LINKED_LIST OTHER')):
            with self.subTest(raw=raw), self.assertRaises((ValueError, RuntimeError)):
                contract.derive_bytes(raw)

    def test_cross_stage_names_and_three_native_calls_match(self):
        facts = contract.parse_contract(INITIAL, CORRECTED_AXIAL.decode(), dict(SAVED_LINKS))
        self.assertIsInstance(facts, dict)

    def test_original_broken_names_and_single_group_fix_refused(self):
        for raw in (ORIGINAL_AXIAL, ORIGINAL_AXIAL.replace(b'MACROLIB3', b'MACRO'),
                    ORIGINAL_AXIAL.replace(b'TRACK_AX', b'AXTRACK')):
            with self.subTest(raw=raw), self.assertRaises((ValueError, RuntimeError)):
                contract.parse_contract(INITIAL, raw.decode(), dict(SAVED_LINKS))

    def test_declaration_and_each_call_must_agree(self):
        good = CORRECTED_AXIAL.decode()
        for text in (good.replace('XSM_FILE MACRO ', 'XSM_FILE OTHER ', 1),
                     good.replace('FLU: MACRO AXTRACK', 'FLU: OTHER AXTRACK', 1),
                     good.replace('SPOGBAL: AX_CURRENT AXTRACK', 'SPOGBAL: AX_CURRENT OTHER', 1),
                     good.replace('SPOSTATE: AX_CURRENT AXTRACK SYSTEM_NEXT MACRO', 'SPOSTATE: AX_CURRENT AXTRACK SYSTEM_NEXT OTHER', 1),
                     good.replace('XSM_FILE AXTRACK', 'XSM_FILE TRACK_AX', 1)):
            with self.subTest(text=text), self.assertRaises((ValueError, RuntimeError)):
                contract.parse_contract(INITIAL, text, dict(SAVED_LINKS))

    def test_saved_link_swaps_and_wrong_producer_names_refused(self):
        for links in ({'LINK.MACRO': 'MACROLIB3', 'LINK.TRACK': 'AXTRACK'},
                      {'LINK.MACRO': 'AXTRACK', 'LINK.TRACK': 'MACRO'},
                      {'LINK.MACRO': 'MACRO'},
                      {'LINK.MACRO': 'MACRO', 'LINK.TRACK': 'TRACK_AX'}):
            with self.subTest(links=links), self.assertRaises((ValueError, RuntimeError, KeyError)):
                contract.parse_contract(INITIAL, CORRECTED_AXIAL.decode(), links)
        with self.assertRaises((ValueError, RuntimeError)):
            contract.parse_contract(INITIAL.replace('SPOOPP64: MACRO AXTRACK', 'SPOOPP64: OTHER AXTRACK'), CORRECTED_AXIAL.decode(), dict(SAVED_LINKS))

    def test_comments_and_echo_cannot_supply_missing_binding(self):
        for text in (ORIGINAL_AXIAL.decode()+'\nECHO "MACRO AXTRACK" ;\n',
                     CORRECTED_AXIAL.decode().replace('XSM_FILE MACRO', '* XSM_FILE MACRO', 1),
                     CORRECTED_AXIAL.decode().replace('AX_CURRENT := FLU:', '* AX_CURRENT := FLU:', 1)):
            with self.subTest(text=text), self.assertRaises((ValueError, RuntimeError)):
                contract.parse_contract(INITIAL, text, dict(SAVED_LINKS))

    def test_module_declaration_and_quoted_call_do_not_count_as_execution(self):
        actual = 'AX_CURRENT := SPOGBAL: AX_CURRENT AXTRACK SYSTEM_NEXT MACRO :: ;'
        for replacement in ('MODULE SPOGBAL: ;', 'ECHO "'+actual+'" ;', ''):
            bad = CORRECTED_AXIAL.decode().replace(actual, replacement)
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                contract.parse_contract(INITIAL, bad, dict(SAVED_LINKS))
        duplicate = CORRECTED_AXIAL.decode().replace('END: ; QUIT', actual+'\nEND: ; QUIT')
        with self.assertRaises(ValueError): contract.parse_contract(INITIAL, duplicate, dict(SAVED_LINKS))
        quoted = contract.tokens('ECHO "MACROLIB3 TRACK_AX FLU: ;" ;')
        self.assertEqual([value for kind, value, *_ in quoted if kind == 'string'], ['"MACROLIB3 TRACK_AX FLU: ;"'])
        self.assertFalse(any(kind == 'identifier' and value in contract.ALIASES for kind, value, *_ in quoted))

    def test_unsupported_comments_unclosed_quotes_and_nonascii_refused(self):
        for text in ('* comment', '! comment', '# comment', '/* comment */', 'ECHO "unterminated', 'ECHO "\u4e2d\u6587" ;'):
            with self.subTest(text=text), self.assertRaises(ValueError): contract.tokens(text)

    def test_derive_deck_checks_actual_pin_and_same_size_modification(self):
        with tempfile.TemporaryDirectory(prefix='spot-alias-deck-') as temporary:
            path = Path(temporary).resolve()/'axial.x2m'; path.write_bytes(ORIGINAL_AXIAL)
            pin = contract.pf.stable_pin(path)
            self.assertEqual(contract.derive_deck(pin), CORRECTED_AXIAL)
            path.write_bytes(ORIGINAL_AXIAL.replace(b'EXTE 500', b'EXTE 501'))
            with self.assertRaises((ValueError, RuntimeError)): contract.derive_deck(pin)

    def validate_fixture(self):
        def pin(name, raw):
            return {'path': '/bound/'+name, 'sha256': hashlib.sha256(raw).hexdigest(), 'size_bytes': len(raw),
                    'identity': [1, 2, 33188, 1, len(raw), 3, 4]}
        original, corrected = pin('axial.x2m', ORIGINAL_AXIAL), pin('corrected.x2m', CORRECTED_AXIAL)
        initial = pin('initial.x2m', INITIAL.encode())
        system = pin('initial_system.xsm', b'synthetic')
        bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}, 'initial.x2m': {'prepared': initial}}}
        payloads = {original['path']: ORIGINAL_AXIAL, corrected['path']: CORRECTED_AXIAL, initial['path']: INITIAL.encode()}
        root = {'SIGNATURE': (b'L_PIJ       ', 3, 3), 'SPOT-BTYPE': (b'POD-FIXED   ', 3, 3),
                'LINK.MACRO': (b'MACRO       ', 3, 3), 'LINK.TRACK': (b'AXTRACK     ', 3, 3)}
        oldhook = lambda: None
        def chars(a, d, name, expected):
            contract.need(d[name][1:] == (3, 3) and d[name][0].decode().rstrip() == expected, 'synthetic character record')
        parser = types.SimpleNamespace(READ_CHECK=oldhook, _open_xsm=lambda path: contextlib.nullcontext(types.SimpleNamespace(root=root)),
                                       chars=chars, read_record=lambda a, d, name: d[name][0])
        return original, corrected, system, bindings, payloads, root, parser

    def test_validate_crosschecks_pins_typed_links_and_restores_budget_hook(self):
        original, corrected, system, bindings, payloads, root, parser = self.validate_fixture()
        oldhook = parser.READ_CHECK
        stable = lambda path, expected=None: expected if expected is not None else {'path': str(path), 'sha256': contract.BINDING_SHA}
        with mock.patch.object(contract.pf, 'stable_pin', side_effect=stable), \
             mock.patch.object(contract.pf, 'read_json', return_value=bindings), \
             mock.patch.object(contract, 'pinned_bytes', side_effect=lambda pin: payloads[pin['path']]), \
             mock.patch.object(contract.readback, 'module', return_value=parser):
            facts = contract.validate(original, corrected, system, bindings=bindings)
            self.assertEqual(facts['status'], 'PASS_AXIAL_ALIAS_CONTRACT')
            self.assertEqual(facts['identifier_changes'], 8)
            self.assertIs(parser.READ_CHECK, oldhook)
            for mutated in ((b'MACRO       ', 3, 2), (b'MACRO\x00      ', 3, 3), (b' MACRO      ', 3, 3), (b'OTHER       ', 3, 3)):
                previous = root['LINK.MACRO']; root['LINK.MACRO'] = mutated
                with self.subTest(mutated=mutated), self.assertRaises((ValueError, RuntimeError)):
                    contract.validate(original, corrected, system, bindings=bindings)
                self.assertIs(parser.READ_CHECK, oldhook); root['LINK.MACRO'] = previous
            payloads[corrected['path']] = CORRECTED_AXIAL.replace(b'EXTE 500', b'EXTE 1')
            with self.assertRaisesRegex(ValueError, 'eight alias'):
                contract.validate(original, corrected, system, bindings=bindings)
            payloads[corrected['path']] = CORRECTED_AXIAL
            wrong = copy.deepcopy(bindings); wrong['other'] = True
            with self.assertRaisesRegex(ValueError, 'exact original bindings'):
                contract.validate(original, corrected, system, bindings=wrong)
            with self.assertRaisesRegex(TimeoutError, 'budget'):
                contract.validate(original, corrected, system, checkpoint=lambda: (_ for _ in ()).throw(TimeoutError('budget')), bindings=bindings)


class DriverTests(NoExecution):
    def pin(self, path, index=1):
        return {'path': str(path), 'sha256': ('%064x' % index), 'size_bytes': 5,
                'identity': [1, index, 33188, 1, 5, 6, 7]}

    def policy(self):
        original = self.pin('/original/axial.x2m')
        bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
            'runtime': {'executable_roles': {'Dragon': self.pin('/runtime/Dragon')}},
            'inputs': {'readonly_fd_inputs': []}}
        corrected = self.pin(driver.BUNDLE/'decks/axial.x2m')
        plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
            engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, no_retry=True,
            run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
            production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
            resource_policy=dict(driver.RESOURCE_POLICY),
            source_pins={role: self.pin(path) for role, path in driver.SOURCE_FILES.items()},
            input_pins={name: self.pin(driver.PREDECESSOR_OUTPUT/'context'/name, i+1) for i, name in enumerate(driver.INPUT_NAMES)},
            original_deck_pin=original, corrected_deck_pin=corrected,
            fd_stages={'axial': driver.expected_stage(bindings, corrected)})
        return plan, bindings

    def fixture_result(self, success=False):
        plan, _ = self.policy()
        copied = {name: dict(pin, path=str(driver.CONTEXT/name), identity=[1, 100+i, 33188, 1, 5, 6, 7])
                  for i, (name, pin) in enumerate(plan['input_pins'].items())}
        output = {pin['path']: pin for pin in copied.values()}
        axial = self.pin(driver.CONTEXT/'ax_current.xsm', 50)
        if success: output[axial['path']] = axial
        result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_ALIAS_READBACK' if success else 'STOPPED_NO_RETRY',
            completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300,
            elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
            partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall limit', cleanup_errors=[],
            stage_evidence={} if success else None, scientific_readback={} if success else None,
            axial_output_pin=axial if success else None, output_pins=output, copied_input_pins=copied, **driver.QUALIFICATION)
        return result, plan, {path: pin['identity'] for path, pin in output.items()}

    def test_single_axial_policy_and_no_scientific_parameter_change(self):
        plan, bindings = self.policy(); driver.validate_policy(plan, bindings)
        for change in ('train', 'cap', 'math', 'retry', 'auto', 'future', 'input', 'source', 'cpu_bool'):
            plan, bindings = self.policy()
            if change == 'train': plan['engineering_stages'] = ['initial', 'axial']
            elif change == 'cap': plan['stage_caps']['axial'] = 21
            elif change == 'math': plan['production_config']['eps_axial'] = 5e-6
            elif change == 'retry': plan['no_retry'] = False
            elif change == 'auto': plan['run_automatically'] = True
            elif change == 'future': plan['engineering_output'] = str(driver.bounded.OUT)
            elif change == 'input': plan['input_pins']['initial_system.xsm']['path'] = '/other/system.xsm'
            elif change == 'source': plan['source_pins']['contract']['path'] = '/other/contract.py'
            else: plan['fd_stages']['axial']['cpu_seconds'] = True
            with self.subTest(change=change), self.assertRaises(driver.pf.Refusal): driver.validate_policy(plan, bindings)

    def test_saved_stopped_result_cannot_claim_axial_science_or_retry(self):
        stopped, plan, entries = self.fixture_result()
        driver.validate_result(stopped, plan, entries)
        for change in ('science', 'rerun', 'stage', 'fake_pass', 'scope', 'elapsed', 'copied_sha', 'pin_path'):
            bad = copy.deepcopy(stopped)
            if change == 'science': bad['scientific_readback'] = {'status': 'PASS'}
            elif change == 'rerun': bad['actual_stages'].append({'label': 'context/axial'})
            elif change == 'stage': bad['actual_stages'][0]['label'] = 'context/train'
            elif change == 'fake_pass': bad['status'] = 'PASS_BOUNDED_AXIAL_ALIAS_READBACK'
            elif change == 'scope': bad['physics_qualified'] = True
            elif change == 'elapsed': bad['elapsed_seconds'] = float('nan')
            elif change == 'copied_sha': bad['copied_input_pins']['initial_system.xsm']['sha256'] = 'f'*64
            else: next(iter(bad['output_pins'].values()))['path'] = '/wrong'
            with self.subTest(change=change), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_success_requires_complete_axial_pin_and_every_reused_input(self):
        result, plan, entries = self.fixture_result(True)
        driver.validate_result(result, plan, entries)
        for change in ('missing_input', 'no_axial', 'wrong_axial', 'whole_cap'):
            bad = copy.deepcopy(result)
            if change == 'missing_input': del bad['copied_input_pins']['initial_system.xsm']
            elif change == 'no_axial': bad['axial_output_pin'] = None
            elif change == 'wrong_axial': bad['axial_output_pin']['path'] = '/other/axial'
            else: bad['elapsed_seconds'] = 300
            with self.subTest(change=change), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)
        bad = copy.deepcopy(result)
        bad.update(status='STOPPED_NO_RETRY', failure='cleanup failed', partial_outputs_are_not_scientific_checkpoints=True, actual_stages=[])
        with self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_stream_copy_supports_large_macro_and_proves_exact_bytes(self):
        with tempfile.TemporaryDirectory(prefix='spot-alias-copy-') as temporary:
            root = Path(temporary).resolve(); context = root/'context'; context.mkdir()
            source = root/'macro.xsm'; source.write_bytes(b'abcdefgh'*(512*1024))
            original = driver.pf.stable_pin(source); checkpoints = []
            with mock.patch.object(driver, 'CONTEXT', context):
                copied = driver.copy_verified(original, context/'macro.xsm', lambda: checkpoints.append(1))
                self.assertEqual(copied['sha256'], original['sha256'])
                self.assertEqual(copied['size_bytes'], 4*2**20)
                self.assertGreaterEqual(len(checkpoints), 4)
                self.assertNotEqual(copied['identity'][:2], original['identity'][:2])
                driver.pf.stable_pin(source, expected=original)
                with self.assertRaises(FileExistsError): driver.copy_verified(original, context/'macro.xsm', lambda: None)
                with self.assertRaises(driver.pf.Refusal): driver.copy_verified(original, root/'outside', lambda: None)
                with self.assertRaises(TimeoutError): driver.copy_verified(original, context/'interrupted', lambda: (_ for _ in ()).throw(TimeoutError('budget')))
                source.write_bytes(b'ABCDEFGH'*(512*1024))
                with self.assertRaises(driver.pf.Refusal): driver.copy_verified(original, context/'changed', lambda: None)

    def test_source_review_must_bind_exact_plan_and_actual_closed_exit(self):
        plan, _ = self.policy(); planpin = self.pin(driver.PLAN_PATH)
        reviewpin = self.pin(driver.BUNDLE/'SOURCE_REVIEW.json')
        review = dict(schema='A1B2A3_AXIAL_ALIAS_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(plan[key]) for key in ('source_pins', 'caps', 'resource_policy', 'qualification')})
        tools = dict(schema='A1B2A3_AXIAL_ALIAS_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        read = lambda pin: review if Path(pin['path']).name == 'SOURCE_REVIEW.json' else tools
        with mock.patch.object(driver.pf, 'stable_pin', side_effect=self.pin), mock.patch.object(driver.pf, 'read_json', side_effect=read):
            driver.source_review(planpin, plan)
            for change in ('wrong_plan', 'native', 'false_closed', 'bool_exit', 'session'):
                before_review, before_tools = copy.deepcopy(review), copy.deepcopy(tools)
                if change == 'wrong_plan': review['plan_pin'] = self.pin('/other')
                elif change == 'native': review['native_started'] = True
                elif change == 'false_closed': tools['observed_closed'] = False
                elif change == 'bool_exit': tools['actual_terminal_return']['exit_code'] = False
                else: tools['actual_terminal_return']['session_id'] = 42
                with self.subTest(change=change), self.assertRaises(driver.pf.Refusal): driver.source_review(planpin, plan)
                review.clear(); review.update(before_review); tools.clear(); tools.update(before_tools)

    def test_prepare_and_verify_never_trigger_run(self):
        with mock.patch.object(driver, 'prepare', return_value={'path': '/plan'}), \
             mock.patch.object(driver, 'verify', return_value={'status': 'synthetic'}), \
             mock.patch.object(driver, 'run', side_effect=AssertionError('run must be explicit')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']), 0)
            self.assertEqual(driver.main(['verify', '--plan-pin', '{}', '--result-pin', '{}']), 0)
        for argv in (['run', '--plan-pin', '{}', '--extend-seconds', '60'], ['initial'], ['train']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): driver.main(argv)

    def synthetic_run(self, *, fail_after_readback=False):
        with tempfile.TemporaryDirectory(prefix='spot-alias-run-') as temporary:
            root = Path(temporary).resolve(); source = root/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('preserved '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = root/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            def execute(directory, label, command, cap, **kwargs):
                calls.append((label, cap))
                runner.records.append({'label': 'context/'+label, 'status': 'PASS' if fail_after_readback else 'FAILED'})
                if not fail_after_readback: raise TimeoutError('twenty second synthetic stop')
                (context/'ax_current.xsm').write_bytes(b'synthetic partial evidence')
                return 'synthetic log'
            runner.execute = execute
            def full(label):
                if fail_after_readback and label == 'after_readback_axial': raise ValueError('resource postcheck failed')
            resources = types.SimpleNamespace(full=full, checkpoint=lambda: None, full_records=[], light_count=0)
            with contextlib.ExitStack() as stack:
                for key, value in (('OUT', out), ('CONTEXT', context), ('RESULT', out/'RESULT.json')):
                    stack.enter_context(mock.patch.object(driver, key, value))
                stack.enter_context(mock.patch.object(driver, 'validate_plan', return_value=(plan, {})))
                stack.enter_context(mock.patch.object(driver, 'source_review', return_value=({}, {})))
                stack.enter_context(mock.patch.object(driver, 'make_resources', return_value=resources))
                stack.enter_context(mock.patch.object(driver.contract, 'validate', return_value={}))
                stack.enter_context(mock.patch.object(driver.guard, 'create_runner', return_value=runner))
                stack.enter_context(mock.patch.object(driver.guard, 'runner_proof', return_value={}))
                stack.enter_context(mock.patch.object(driver, 'stage_command', return_value=['synthetic-never-executed']))
                stack.enter_context(mock.patch.object(driver, 'stage_evidence', return_value=({}, 'synthetic log')))
                stack.enter_context(mock.patch.object(driver.readback, 'verify_stage', return_value={'status': 'synthetic'}))
                pin = driver.run({'path': '/synthetic/PLAN.json'})
                result = driver.pf.read_json(pin)
                driver.validate_result(result, plan, driver.inventory(out, exclude=(out/'RESULT.json',)))
                driver.preserved(inputs)
            return result, calls

    def test_single_timeout_reuses_all_inputs_and_never_runs_train_or_initial(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['completed_stages'], [])
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(set(result['copied_input_pins']), set(driver.INPUT_NAMES))

    def test_resource_failure_after_readback_leaves_no_success_claim(self):
        result, calls = self.synthetic_run(fail_after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['completed_stages'], [])
        self.assertIsNone(result['scientific_readback'])
        self.assertIsNone(result['axial_output_pin'])
        self.assertTrue(result['partial_outputs_are_not_scientific_checkpoints'])
        self.assertTrue(any(path.endswith('/ax_current.xsm') for path in result['output_pins']))


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-alias-fd-'))
        self.context = Path(temporary).resolve()/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd, 'check_current'))
        self.pin = lambda path, sha='a'*64: {'path': str(path), 'sha256': sha, 'size_bytes': 5, 'identity': [1, 2, 33188, 1, 5, 6, 7]}
        pp = self.pin(fd.PREDECESSOR_CONTROL/'PLAN.json', fd.PREDECESSOR_PLAN_SHA)
        rp = self.pin(fd.PREDECESSOR_OUTPUT/'RESULT.json', fd.PREDECESSOR_RESULT_SHA)
        vp, tp = self.pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION.json'), self.pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION_TOOLS.json')
        bp = self.pin(fd.pins.BINDINGS, fd.pins.BINDING_SHA)
        self.bindings = {'environment': {'python': self.pin(Path(sys.executable).resolve())},
            'runtime': {'executable_roles': {'Dragon': self.pin('/bound/Dragon')}, 'files': {}, 'seal': self.pin('/bound/seal')},
            'inputs': {'readonly_fd_inputs': [{'fd': n, 'role': role, 'pin': self.pin('/bound/'+str(n))} for n, role in fd.FD_ROLES]},
            'prepared_inputs': {'axial.x2m': {'prepared': self.pin('/bound/old_axial.x2m')}}}
        self.copied = {name: self.pin(self.context/name) for name in fd.INPUT_NAMES}
        self.facts = {'status': 'PASS_AXIAL_ALIAS_CONTRACT'}
        self.plan = dict(schema='A1B2A3_AXIAL_ALIAS_PLAN_V1', bundle=str(fd.BUNDLE), engineering_output=str(fd.OUT),
            caps=copy.deepcopy(fd.pf.CAPS), production_config=copy.deepcopy(fd.pf.CONFIG),
            qualification=dict(driver.QUALIFICATION), resource_policy=dict(driver.RESOURCE_POLICY),
            engineering_stages=['axial'], stage_caps={'axial': 20},
            whole_seconds=300, no_retry=True, run_automatically=False, workload_budget=1,
            source_pins={role: self.pin(fd.ROOT/('validation/axial_material/a1b2a3_axial_alias'+suffix+'.py'))
                         for role, suffix in (('driver', ''), ('fd', '_fd'), ('contract', '_contract'))}, support_pins={},
            predecessor_plan_pin=pp, predecessor_result_pin=rp, predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp,
            binding_manifest_pin=bp, input_pins={name: self.pin(fd.PREDECESSOR_OUTPUT/'context'/name) for name in fd.INPUT_NAMES},
            original_deck_pin=self.bindings['prepared_inputs']['axial.x2m']['prepared'],
            corrected_deck_pin=self.pin(fd.BUNDLE/'decks/axial.x2m'), alias_contract=copy.deepcopy(self.facts))
        stage = dict(purpose='axial_alias_bounded', cwd=str(self.context), deck_pin=self.plan['corrected_deck_pin'],
            runtime_pin=self.bindings['runtime']['executable_roles']['Dragon'], readonly_fd_inputs=copy.deepcopy(self.bindings['inputs']['readonly_fd_inputs']),
            exact_environment=dict(fd.ENVIRONMENT), receipt_path=str(self.context/'axial.FD_before_exec.json'), cpu_seconds=20)
        self.plan['fd_stages'] = {'axial': stage}
        planpin = self.pin(fd.PLAN_PATH)
        self.manifest = dict(schema='A1B2A3_AXIAL_ALIAS_FD_STAGE_V1', stage_label='axial', alias_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied)
        self.manifest_pin = self.pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train', 'rank', 'white_tracking', 'make_route_contract', 'initial'],
                          stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_ALIAS_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
                          original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)])
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': self.pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        self.tools['argv'] = [self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                              '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')),
                              '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))]
        reviewpin = self.pin(fd.BUNDLE/'SOURCE_REVIEW.json'); reviewtoolpin = self.pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_ALIAS_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins', 'caps', 'resource_policy', 'qualification')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_ALIAS_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
                                actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        self.metadata = {self.manifest_pin['path']: self.manifest, planpin['path']: self.plan, pp['path']: old,
                         rp['path']: old_result, vp['path']: checked, tp['path']: self.tools, bp['path']: self.bindings}
        self.metadata.update({reviewpin['path']: self.review, reviewtoolpin['path']: self.reviewtools})
        self.stack.enter_context(mock.patch.object(fd, 'read_metadata', side_effect=lambda pin: self.metadata[pin['path']]))
        self.stack.enter_context(mock.patch.object(fd.pf, 'stable_pin', side_effect=lambda path, expected=None: expected if expected is not None else self.pin(path)))
        self.stack.enter_context(mock.patch.object(fd.contract, 'validate', return_value=self.facts))

    def check(self):
        return fd.validate_stage(self.manifest_pin)

    def test_exact_single_stage_and_copied_inputs_accepted_without_exec(self):
        self.assertIs(self.check()[0], self.manifest)

    def test_only_new_axial_path_caps_and_sources_allowed(self):
        for field, value in (('engineering_stages', ['initial', 'axial']), ('stage_caps', {'axial': 21}),
                             ('whole_seconds', True), ('no_retry', False), ('run_automatically', True)):
            old = self.plan[field]; self.plan[field] = value
            with self.subTest(field=field), self.assertRaises(fd.FDRefusal): self.check()
            self.plan[field] = old
        self.manifest['stage_label'] = 'initial'
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_ten_copies_must_preserve_exact_saved_sha_size_and_destination(self):
        for change in ('missing', 'sha', 'size', 'destination', 'contract'):
            old = copy.deepcopy(self.copied)
            if change == 'missing': del self.copied['initial_system.xsm']
            elif change == 'sha': self.copied['initial_system.xsm']['sha256'] = 'f'*64
            elif change == 'size': self.copied['initial_system.xsm']['size_bytes'] += 1
            elif change == 'destination': self.copied['initial_system.xsm']['path'] = '/other/system.xsm'
            else: self.plan['alias_contract'] = {'status': 'wrong'}
            with self.subTest(change=change), self.assertRaises(fd.FDRefusal): self.check()
            self.copied.clear(); self.copied.update(old); self.plan['alias_contract'] = copy.deepcopy(self.facts)
        with mock.patch.object(fd, 'verify', side_effect=fd.FDRefusal('CURRENT7_CHANGED')):
            with self.assertRaisesRegex(fd.FDRefusal, 'CURRENT7_CHANGED'): self.check()

    def test_wrong_runtime_deck_cpu_and_fd_roles_refused(self):
        stage = self.manifest['stage']; original = copy.deepcopy(stage)
        for change in ('runtime', 'deck', 'cpu', 'roles'):
            if change == 'runtime': stage['runtime_pin'] = self.pin('/other/Dragon')
            elif change == 'deck': stage['deck_pin'] = self.bindings['prepared_inputs']['axial.x2m']['prepared']
            elif change == 'cpu': stage['cpu_seconds'] = True
            else: stage['readonly_fd_inputs'].reverse()
            with self.subTest(change=change), self.assertRaises(fd.FDRefusal): self.check()
            stage.clear(); stage.update(copy.deepcopy(original))

    def test_predecessor_tool_must_be_closed_and_not_bool_exit(self):
        for change in ('closed', 'exit', 'session', 'wrong_result'):
            old = copy.deepcopy(self.tools)
            if change == 'closed': self.tools['observed_closed'] = False
            elif change == 'exit': self.tools['actual_terminal_return']['exit_code'] = False
            elif change == 'session': self.tools['actual_terminal_return']['session_id'] = 4
            else: self.tools['actual_terminal_return']['output'] = '{}'
            with self.subTest(change=change), self.assertRaises(fd.FDRefusal): self.check()
            self.tools.clear(); self.tools.update(old)

    def test_independent_review_is_required_at_fd_boundary(self):
        for change in ('wrong_plan', 'native', 'false_closed', 'bool_exit', 'tool_sequence', 'verify_argv'):
            old_review, old_tools, old_predecessor_tools = copy.deepcopy(self.review), copy.deepcopy(self.reviewtools), copy.deepcopy(self.tools)
            if change == 'wrong_plan': self.review['plan_pin'] = self.pin('/other')
            elif change == 'native': self.review['native_started'] = True
            elif change == 'false_closed': self.reviewtools['observed_closed'] = False
            elif change == 'bool_exit': self.reviewtools['actual_terminal_return']['exit_code'] = False
            elif change == 'tool_sequence': self.tools['actual_tool_returns'][-1] = {'exit_code': 9}
            else: self.tools['argv'][3] = 'run'
            with self.subTest(change=change), self.assertRaises(fd.FDRefusal): self.check()
            self.review.clear(); self.review.update(old_review); self.reviewtools.clear(); self.reviewtools.update(old_tools)
            self.tools.clear(); self.tools.update(old_predecessor_tools)
        with mock.patch.object(fd, 'check_current', side_effect=fd.FDRefusal('SOURCE_REVIEW_CHANGED')):
            with self.assertRaisesRegex(fd.FDRefusal, 'SOURCE_REVIEW_CHANGED'): self.check()

    def test_environment_existing_receipt_and_budget_refused(self):
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/other'}):
            with self.assertRaises(fd.FDRefusal): self.check()
        with self.assertRaises(TimeoutError):
            fd.validate_stage(self.manifest_pin, lambda: (_ for _ in ()).throw(TimeoutError('budget')))
        Path(self.manifest['stage']['receipt_path']).write_text('used')
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_nonisolated_launch_and_generic_commands_refused(self):
        with mock.patch.object(os, 'getpid', return_value=1), mock.patch.object(os, 'getpgrp', return_value=2):
            with self.assertRaises(fd.FDRefusal): fd.launch(self.manifest_pin)
        for args in (['run'], ['--command', '/bin/true'], ['--manifest-pin', '{}', '--stage', 'initial']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): fd.main(args)


if __name__ == '__main__':
    unittest.main()
