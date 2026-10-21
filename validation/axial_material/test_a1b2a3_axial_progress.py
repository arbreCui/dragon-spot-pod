"""Pure protocol and new-runtime continuation regressions; never start native."""
from __future__ import annotations
import contextlib
import copy
import io
import importlib.util
import json
import os
import re
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import a1b2a3_axial_progress_readback as progress
import a1b2a3_axial_progress as driver
import a1b2a3_axial_progress_fd as fd


def log(events):
    return ''.join(' SPOT_PROGRESS_V1 seq=%d event=%s it=%d jt=%d ig=%d\n' % (i+1, *row)
                   for i, row in enumerate(events))


def prefix():
    return [(event, 0, 0, 0) for event in progress.PREAMBLE]


def inner(it, jt):
    rows = [('INNER_BEGIN', it, jt, 0), ('SWEEP_BEGIN', it, jt, 0)]
    if (it, jt) == (1, 1):
        for ig in progress.GROUP_SAMPLES:
            rows.extend([('GROUP_BEGIN', it, jt, ig), ('GROUP_END', it, jt, ig)])
    return rows + [('SWEEP_END', it, jt, 0), ('INNER_END', it, jt, 0)]


def complete():
    rows = prefix() + [('B1_INIT_BEGIN', 0, 0, 0), ('B1_INIT_END', 0, 0, 0)]
    for it in (1, 2):
        rows += [('OUTER_BEGIN', it, 0, 0)] + inner(it, 1)
        rows += [('B1_OUTER_BEGIN', it, 0, 0), ('B1_OUTER_END', it, 0, 0), ('OUTER_END', it, 0, 0)]
    return rows + [('TERMINAL_PASS', 2, 0, 0)] + [(event, 0, 0, 0) for event in progress.TAIL]


def pin(path, index=1):
    return dict(path=str(path), sha256='%064x' % index, size_bytes=5, identity=[1, index, 33188, 1, 5, 6, 7])


class NoExecution(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        for name in ('subprocess.Popen', 'os.system', 'os.execve', 'os.execv', 'os.execvp', 'os.execvpe'):
            self.stack.enter_context(mock.patch(name, side_effect=AssertionError('native/subprocess forbidden in progress unit test')))


class ParserTests(NoExecution):
    def test_source_insertion_events_and_logger_sampling_match_parser(self):
        path = driver.ROOT/'runtime/a1b2a3/progress_build.py'
        spec = importlib.util.spec_from_file_location('pure_progress_build_contract_test', path)
        builder = importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        logger = builder.LOGGER.read_text()
        for variable, expected in (('outers', progress.OUTER_SAMPLES), ('inners', progress.INNER_SAMPLES)):
            matched = re.search(variable+r'\(\d+\)=\[([^]]+)\]', logger)
            self.assertIsNotNone(matched)
            self.assertEqual(tuple(int(x) for x in matched[1].split(',')), expected)
        self.assertIn('any(group == [1,100,200,370])', logger)
        self.assertRegex(logger, r'write\(6,[\s\S]+?flush\(6\)')
        self.assertEqual(tuple(builder.OUTERS), progress.OUTER_SAMPLES)
        self.assertEqual(tuple(builder.INNERS), progress.INNER_SAMPLES)
        # The old builder tests own the whole base closure. This test exercises
        # the real four small sources and derivation without rehashing 1474 files.
        base_manifest = json.loads(builder.BASE_MANIFEST.read_text())
        with mock.patch.object(builder, 'base', return_value=types.SimpleNamespace(check_sources=lambda: copy.deepcopy(base_manifest))):
            derived, changed, proof = builder.source_plan()
        events = set()
        for name, facts in proof.items():
            original = (driver.ROOT/name).read_bytes()
            recovered = b''.join(line for line in changed[name].splitlines(keepends=True)
                                 if not line.startswith(b'      CALL SPOT_PROGRESS('))
            self.assertEqual(recovered, original)
            self.assertTrue(facts['erased_insertions_exact_original'])
            events.update(re.findall(r"SPOT_PROGRESS\('([A-Z0-9_]+)'", changed[name].decode()))
        self.assertEqual(events, progress.EVENTS)
        self.assertEqual(set(changed), {'src/FLU.f','src/FLUDRV.f','src/FLU2DR64.f','src/SPOF64.f','src/SPOT_PROGRESS.f90'})
        self.assertEqual(len(derived['sources']), len(base_manifest['sources'])+1)
        for old_row, row in zip(base_manifest['sources'], derived['sources'][:-1], strict=True):
            if row['path'] not in changed: self.assertEqual(row, old_row)

    def test_old_or_listed_log_cannot_claim_native_progress(self):
        marker = log(prefix()).splitlines()[0].strip()
        for text in ('', 'FLU call listed but no native progress\n', 'ECHO "'+marker+'" ; 0001\n',
                     '<|'+marker+' |<0001\n', '>|'+marker+' |>0001\n', '"'+marker+'"\n'):
            with self.subTest(text=text):
                result = progress.parse(text)
                self.assertEqual(result['status'], 'NO_PROGRESS_MARKERS')
                self.assertIsNone(result['last_completed'])
                self.assertFalse(result['scientific_readback_granted'])

    def test_every_complete_prefix_is_honest_partial_state(self):
        events = complete()
        for length in range(1, len(events)):
            with self.subTest(length=length):
                result = progress.parse(log(events[:length]))
                self.assertEqual(result['status'], 'OBSERVED_PARTIAL_PROGRESS')
                self.assertEqual(result['event_count'], length)
                self.assertFalse(result['scientific_readback_granted'])
        result = progress.parse(log(events))
        self.assertEqual(result['status'], 'OBSERVED_SOLVER_RETURN')
        self.assertTrue(result['terminal_marker_observed'])
        self.assertEqual(result['entered_not_completed'], [])
        self.assertEqual(result['observed_inner_completions'], 2)
        self.assertEqual(result['observed_group_completions'], 4)
        self.assertFalse(result['physics_qualified'])
        after_solver = progress.parse(log(events[:-3]))
        self.assertTrue(after_solver['solver_return_observed'])
        self.assertFalse(after_solver['flu_return_observed'])
        self.assertEqual(after_solver['status'], 'OBSERVED_PARTIAL_PROGRESS')

    def test_entering_group_is_not_completing_group_or_inner(self):
        events = prefix() + [('OUTER_BEGIN', 1, 0, 0), ('INNER_BEGIN', 1, 1, 0),
                             ('SWEEP_BEGIN', 1, 1, 0), ('GROUP_BEGIN', 1, 1, 1)]
        result = progress.parse(log(events))
        self.assertEqual(result['current_entered_not_completed']['stage'], 'GROUP')
        self.assertEqual(result['observed_group_completions'], 0)
        self.assertEqual(result['observed_inner_completions'], 0)
        self.assertEqual(result['last_completed']['event'], 'XS_END')

    def test_sparse_next_interval_is_not_claimed_current_iteration(self):
        rows = prefix() + [('OUTER_BEGIN', 1, 0, 0)]
        for jt in (1, 2, 3, 10): rows += inner(1, jt)
        result = progress.parse(log(rows))
        self.assertEqual(result['last_completed_inner']['jt'], 10)
        self.assertEqual(result['observed_inner_completions'], 4)
        self.assertEqual(result['current_entered_not_completed']['stage'], 'OUTER')
        self.assertEqual(result['unobserved_next_interval']['first'], 11)
        self.assertEqual(result['unobserved_next_interval']['last'], 24)
        self.assertTrue(result['sampling_lower_bound'])
        self.assertTrue(result['unsampled_work_may_follow'])

    def test_unsampled_terminal_iteration_is_valid_but_not_science(self):
        rows = prefix()
        for it in (1, 2, 3):
            rows += [('OUTER_BEGIN', it, 0, 0)] + inner(it, 1) + [('OUTER_END', it, 0, 0)]
        rows += [('TERMINAL_PASS', 4, 0, 0)] + [(event, 0, 0, 0) for event in progress.TAIL]
        result = progress.parse(log(rows))
        self.assertEqual(result['status'], 'OBSERVED_SOLVER_RETURN')
        self.assertEqual(result['observed_outer_completions'], 3)
        self.assertFalse(result['scientific_readback_granted'])

    def test_duplicate_missing_reversed_and_postreturn_events_refused(self):
        rows = complete()
        variants = (rows[:2]+rows[1:], rows[:2]+rows[3:], rows[:2]+[rows[3], rows[2]]+rows[4:],
                    rows+[('FLU_ENTER', 0, 0, 0)], prefix()+[('SOLVER_RETURN', 0, 0, 0)])
        for bad in variants:
            with self.subTest(events=bad), self.assertRaises(progress.ProgressRefusal): progress.parse(log(bad))

    def test_exact_sample_order_and_matched_begin_end_required(self):
        variants = [prefix()+[('OUTER_BEGIN', 2, 0, 0)],
                    prefix()+[('OUTER_BEGIN', 1, 0, 0), ('INNER_BEGIN', 1, 2, 0)],
                    prefix()+[('OUTER_BEGIN', 1, 0, 0), ('OUTER_END', 1, 0, 0)],
                    prefix()+[('OUTER_BEGIN', 1, 0, 0), ('INNER_BEGIN', 1, 1, 0), ('INNER_END', 1, 1, 0)],
                    prefix()+[('OUTER_BEGIN', 1, 0, 0), ('INNER_BEGIN', 1, 1, 0), ('SWEEP_BEGIN', 1, 1, 0), ('SWEEP_END', 1, 1, 0)]]
        for bad in variants:
            with self.subTest(events=bad), self.assertRaises(progress.ProgressRefusal): progress.parse(log(bad))
        for axis, value in (('it', 2), ('jt', 2), ('ig', 100)):
            text = log(complete()).replace('event=GROUP_END it=1 jt=1 ig=1\n',
                'event=GROUP_END '+('it=2 jt=1 ig=1' if axis == 'it' else 'it=1 jt=2 ig=1' if axis == 'jt' else 'it=1 jt=1 ig=100')+'\n', 1)
            with self.subTest(axis=axis), self.assertRaises(progress.ProgressRefusal): progress.parse(text)

    def test_all_numbers_are_canonical_bounded_integers(self):
        for value in ('True', 'false', 'NaN', 'Inf', '1.0', '-1', '+1', '01', '501'):
            bad = log(prefix()).replace('it=0', 'it='+value, 1)
            with self.subTest(value=value), self.assertRaises(progress.ProgressRefusal): progress.parse(bad)
        for text in (log(prefix()).replace('seq=1', 'seq=2', 1), log(prefix()).replace('seq=2', 'seq=1', 1),
                     log(prefix()).replace('jt=0', 'jt=741', 1), log(prefix()).replace('ig=0', 'ig=371', 1)):
            with self.assertRaises(progress.ProgressRefusal): progress.parse(text)

    def test_unknown_version_fields_and_malformed_records_refused(self):
        for text in (log(prefix()).replace('V1', 'V2', 1), log(prefix()).replace('FLU_ENTER', 'FAKE', 1),
                     log(prefix()).replace('ig=0', 'ig=0 residual=0.0', 1),
                     log(prefix()).replace('seq=1', 'seq=1 seq=1', 1),
                     log(prefix()).replace('it=0', 'it=0\x00', 1)):
            with self.subTest(text=text), self.assertRaises(progress.ProgressRefusal): progress.parse(text)

    def test_truncated_final_record_never_completes_a_phase(self):
        base = log(prefix()+[('OUTER_BEGIN', 1, 0, 0)])
        result = progress.parse(base+'SPOT_PROGRESS_V1 seq=10 event=INNER_BEG')
        self.assertEqual(result['event_count'], 9)
        self.assertEqual(result['current_entered_not_completed']['stage'], 'OUTER')
        self.assertIsNotNone(result['truncated_final_record'])
        for bad in (base+'SPOT_PROGRESS_V1 seq=10 event=INNER_BEG\n',
                    base+'SPOT_PROGRESS_V1 seq=-1', base+'SPOT_PROGRESS_V1 seq=99 event=',
                    base+'SPOT_PROGRESS_V1 seq=10 event=INNER_BEGIN it=501',
                    log(complete())+'SPOT_PROGRESS_V1 seq=99 event='):
            with self.assertRaises(progress.ProgressRefusal): progress.parse(bad)

    def test_bounded_input_and_event_limits(self):
        for text in (b'not text', '\ud800', 'x'*(progress.MAX_LINE_BYTES+1), '\n'*progress.MAX_LINES):
            with self.subTest(kind=type(text)), self.assertRaises(progress.ProgressRefusal): progress.parse(text)
        with mock.patch.object(progress, 'MAX_BYTES', 8), self.assertRaises(progress.ProgressRefusal): progress.parse('123456789')
        with mock.patch.object(progress, 'MAX_EVENTS', 3), self.assertRaises(progress.ProgressRefusal): progress.parse(log(prefix()))


def policy():
    original, corrected = pin('/old/axial.x2m'), pin(driver.BUNDLE/'decks/axial.x2m')
    bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
        'runtime': {'executable_roles': {'Dragon': pin('/old/Dragon')}},
        'inputs': {'readonly_fd_inputs': []}}
    runtime = {'Dragon': pin(driver.DIAGNOSTIC_RUNTIME/'Dragon', 2),
               'candidate_manifest.json': pin(driver.DIAGNOSTIC_RUNTIME/'candidate_manifest.json', 3)}
    plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
        engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, no_retry=True,
        run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
        production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
        resource_policy=dict(driver.RESOURCE_POLICY), diagnostic_runtime_pins=runtime,
        source_pins={role: pin(path) for role, path in driver.SOURCE_FILES.items()},
        input_pins={name: pin(driver.PREDECESSOR_OUTPUT/'context'/name, i+10) for i, name in enumerate(driver.INPUT_NAMES)},
        original_deck_pin=original, corrected_deck_pin=corrected,
        fd_stages={'axial': driver.expected_stage(bindings, corrected, runtime['Dragon'])})
    return plan, bindings


def result_fixture(success=False):
    plan, _ = policy()
    copied = {name: dict(value, path=str(driver.CONTEXT/name)) for name, value in plan['input_pins'].items()}
    outputs = {value['path']: value for value in copied.values()}
    axial = pin(driver.CONTEXT/'ax_current.xsm', 50)
    if success: outputs[axial['path']] = axial
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_PROGRESS_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        progress_diagnostic=progress.parse(log(complete() if success else prefix())), diagnostic_error=None,
        progress_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_new_runtime_is_separate_from_unchanged_scientific_binding(self):
        plan, bindings = policy()
        before = copy.deepcopy(bindings)
        driver.validate_policy(plan, bindings)
        self.assertEqual(bindings, before)
        self.assertNotEqual(plan['fd_stages']['axial']['runtime_pin'], bindings['runtime']['executable_roles']['Dragon'])
        for key in ('runtime', 'cap', 'stage', 'whole_bool', 'retry', 'auto', 'math', 'source', 'input', 'old_output'):
            bad, bindings = policy()
            if key == 'runtime': bad['fd_stages']['axial']['runtime_pin'] = bindings['runtime']['executable_roles']['Dragon']
            elif key == 'cap': bad['stage_caps']['axial'] = 21
            elif key == 'stage': bad['engineering_stages'] = ['initial', 'axial']
            elif key == 'whole_bool': bad['whole_seconds'] = True
            elif key == 'retry': bad['no_retry'] = False
            elif key == 'auto': bad['run_automatically'] = True
            elif key == 'math': bad['production_config']['eps_axial'] = 5e-6
            elif key == 'source': bad['source_pins']['progress']['path'] = '/other/parser.py'
            elif key == 'input': bad['input_pins']['initial_system.xsm']['path'] = '/other/initial.xsm'
            else: bad['engineering_output'] = str(driver.ALIAS_OUTPUT)
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_policy(bad, bindings)

    def test_stopped_progress_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'progress_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'progress_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('progress', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'progress': bad['progress_diagnostic'] = progress.parse(log(prefix()))
            elif key == 'diagnostic_error': bad['diagnostic_error'] = 'malformed'
            elif key == 'record': bad['actual_stages'] = []
            elif key == 'failure': bad['failure'] = 'stopped'
            elif key == 'readback': bad['scientific_readback'] = None
            elif key == 'whole': bad['elapsed_seconds'] = 300
            else: bad['actual_stages'].append({'label': 'context/axial'})
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_prepare_verify_and_unknown_extensions_do_not_execute(self):
        with mock.patch.object(driver, 'prepare', return_value={}), mock.patch.object(driver, 'verify', return_value={}), \
             mock.patch.object(driver, 'run', side_effect=AssertionError('must not run')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']), 0)
            self.assertEqual(driver.main(['verify', '--plan-pin', '{}', '--result-pin', '{}']), 0)
        for argv in (['train'], ['initial'], ['run', '--plan-pin', '{}', '--extend-seconds', '60']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): driver.main(argv)

    def synthetic_run(self, *, after_readback=False, malformed=False):
        with tempfile.TemporaryDirectory(prefix='spot-progress-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_PROGRESS_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
            def execute(directory, label, command, cap, **kwargs):
                calls.append((label, cap)); (context/'axial.log').write_text(text)
                runner.records.append({'label': 'context/'+label, 'status': 'PASS' if after_readback else 'FAILED'})
                if not after_readback: raise TimeoutError('synthetic 20 second stop')
                (context/'ax_current.xsm').write_bytes(b'synthetic output')
                return text
            runner.execute = execute
            def full(label):
                if after_readback and label == 'after_readback_axial': raise ValueError('postreadback resources changed')
            resources = types.SimpleNamespace(full=full, checkpoint=lambda: None, full_records=[], light_count=0)
            with contextlib.ExitStack() as stack:
                for key, value in (('OUT', out), ('CONTEXT', context), ('RESULT', out/'RESULT.json')):
                    stack.enter_context(mock.patch.object(driver, key, value))
                for owner, key, value in ((driver, 'validate_plan', (plan, {})), (driver, 'source_review', ({}, {})),
                    (driver, 'make_resources', resources), (driver.contract, 'validate', {}),
                    (driver.guard, 'create_runner', runner), (driver.guard, 'runner_proof', {}),
                    (driver, 'stage_command', ['never-executed']), (driver, 'stage_evidence', ({}, text)),
                    (driver.readback, 'verify_stage', {'status': 'synthetic'})):
                    stack.enter_context(mock.patch.object(owner, key, return_value=value))
                result = driver.pf.read_json(driver.run({'path': '/synthetic/PLAN.json'}))
                driver.validate_result(result, plan, driver.inventory(out, exclude=(out/'RESULT.json',)))
                driver.preserved(inputs)
            return result, calls

    def test_timeout_keeps_progress_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['progress_diagnostic']['status'], 'OBSERVED_PARTIAL_PROGRESS')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_progress_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['progress_diagnostic'])
        self.assertIn('ProgressRefusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['progress_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-progress-fd-'))
        self.context = Path(temporary).resolve()/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd, 'check_current'))
        pp, rp = pin(fd.PREDECESSOR_CONTROL/'PLAN.json'), pin(fd.PREDECESSOR_OUTPUT/'RESULT.json')
        pp['sha256'], rp['sha256'] = fd.PREDECESSOR_PLAN_SHA, fd.PREDECESSOR_RESULT_SHA
        vp, tp = pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION.json'), pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION_TOOLS.json')
        bp = pin(fd.pins.BINDINGS); bp['sha256'] = fd.pins.BINDING_SHA
        self.plan, self.bindings = policy()
        self.bindings.update(environment={'python': pin(Path(sys.executable).resolve())})
        self.bindings['runtime'].update(files={}, seal=pin('/old/seal'))
        self.bindings['inputs']['readonly_fd_inputs'] = [{'fd': n, 'role': role, 'pin': pin('/input/'+str(n), n)} for n, role in fd.FD_ROLES]
        self.copied = {name: dict(value, path=str(self.context/name)) for name, value in self.plan['input_pins'].items()}
        self.facts = {'status': 'PASS_AXIAL_ALIAS_CONTRACT'}
        self.plan.update(support_pins={}, predecessor_plan_pin=pp, predecessor_result_pin=rp,
            predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp, binding_manifest_pin=bp, alias_contract=self.facts)
        stage = driver.expected_stage(self.bindings, self.plan['corrected_deck_pin'], self.plan['diagnostic_runtime_pins']['Dragon'])
        stage.update(cwd=str(self.context), receipt_path=str(self.context/'axial.FD_before_exec.json'))
        self.plan['fd_stages'] = {'axial': stage}; planpin = pin(fd.PLAN_PATH)
        self.manifest = dict(schema='A1B2A3_AXIAL_PROGRESS_FD_STAGE_V1', stage_label='axial', progress_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied)
        self.manifest_pin = pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train','rank','white_tracking','make_route_contract','initial'],
            stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_PROGRESS_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
            original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)],
            argv=[self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')), '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))])
        reviewpin, reviewtoolpin = pin(fd.BUNDLE/'SOURCE_REVIEW.json'), pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_PROGRESS_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins','caps','resource_policy','qualification')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_PROGRESS_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        self.metadata = {self.manifest_pin['path']: self.manifest, planpin['path']: self.plan, pp['path']: old,
            rp['path']: old_result, vp['path']: checked, tp['path']: self.tools, bp['path']: self.bindings,
            reviewpin['path']: self.review, reviewtoolpin['path']: self.reviewtools}
        self.stack.enter_context(mock.patch.object(fd, 'read_metadata', side_effect=lambda p: self.metadata[p['path']]))
        self.stack.enter_context(mock.patch.object(fd.pf, 'stable_pin', side_effect=lambda path, expected=None: expected or pin(path)))
        self.stack.enter_context(mock.patch.object(fd.contract, 'validate', return_value=self.facts))
        self.runtime = copy.deepcopy(self.plan['diagnostic_runtime_pins'])
        self.stack.enter_context(mock.patch.object(fd, 'runtime_evidence', side_effect=lambda: self.runtime))

    def check(self): return fd.validate_stage(self.manifest_pin)

    def test_exact_diagnostic_runtime_preserves_original_binding_and_copies(self):
        before = copy.deepcopy(self.bindings)
        self.assertIs(self.check()[0], self.manifest)
        self.assertEqual(self.bindings, before)

    def test_old_runtime_or_changed_diagnostic_current_identity_refused(self):
        self.plan['fd_stages']['axial']['runtime_pin'] = self.bindings['runtime']['executable_roles']['Dragon']
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['fd_stages']['axial']['runtime_pin'] = copy.deepcopy(self.runtime['Dragon'])
        self.runtime['Dragon']['identity'][-1] += 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_caps_schema_plan_path_and_fd_role_swaps_refused(self):
        original = copy.deepcopy(self.manifest)
        for key in ('schema','path','cpu','roles'):
            self.manifest.clear(); self.manifest.update(copy.deepcopy(original))
            if key == 'schema': self.manifest['schema'] = 'A1B2A3_AXIAL_ALIAS_FD_STAGE_V1'
            elif key == 'path': self.manifest['progress_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
            elif key == 'cpu': self.manifest['stage']['cpu_seconds'] = True
            else: self.manifest['stage']['readonly_fd_inputs'][0]['role'] = 'original_plane1_RCON'
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()

    def test_source_review_and_predecessor_actual_closed_tool_required(self):
        for key, bad in (('original_integer_exit_code', True), ('observed_closed', False)):
            old = self.tools[key]; self.tools[key] = bad
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()
            self.tools[key] = old
        self.review['native_started'] = True
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_changed_initial_copy_and_loader_environment_refused(self):
        self.copied['initial_system.xsm']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.copied['initial_system.xsm']['sha256'] = self.plan['input_pins']['initial_system.xsm']['sha256']
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/unbound.dylib'}), self.assertRaises(fd.FDRefusal): self.check()


if __name__ == '__main__':
    unittest.main()
