"""Pure protocol and new-runtime continuation regressions; never start native."""
from __future__ import annotations
import contextlib
import copy
import hashlib
import io
import importlib.util
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import a1b2a3_axial_residual_readback as residual
import a1b2a3_axial_residual as driver
import a1b2a3_axial_residual_fd as fd


def phase(event, it=0, jt=0, ig=0, **values):
    row = dict(event=event, it=it, jt=jt, ig=ig, igdeb=0, igbeg=0,
               inner_state=0, iunk_eval=0, mask=0,
               **{key: 0. for key in residual.REAL_FIELDS})
    row.update(values)
    return row


def log(events):
    lines, configured = [], False
    for seq, event in enumerate(events, 1):
        if event['event'] == 'SOLVER_CONFIG': configured = True
        row = dict(seq=seq, maxout=500 if configured else 0,
                   maxinr=740 if configured else 0, ngrp=370 if configured else 0, elapsed=(seq-1)*0.001)
        row.update(event)
        parts = []
        for key in residual.FIELDS:
            if key in residual.FLOAT_FIELDS:
                mantissa, exponent = format(row[key], '.16E').split('E')
                value = mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
                parts.append(key+'= '+value)
            else: parts.append(key+'='+str(row[key]))
        lines.append(' SPOT_RESIDUAL_V1 '+' '.join(parts)+'\n')
    return ''.join(lines)


def prefix():
    return [phase(event) for event in residual.PREAMBLE] + [phase('SOLVER_CONFIG', mask=3,
        **{key: residual.EPSILON for key in ('epsinr', 'epsout', 'epsunk')})]


def inner(it, jt, value=None, *, begin=1, end=1):
    value = residual.EPSILON/2 if value is None else value
    rows = [phase('INNER_BEGIN', it, jt, igdeb=begin), phase('SWEEP_BEGIN', it, jt, igdeb=begin)]
    if (it, jt) == (1, 1):
        for ig in residual.GROUP_SAMPLES:
            if ig >= begin: rows += [phase('GROUP_BEGIN', it, jt, ig), phase('GROUP_END', it, jt, ig)]
    rows += [phase('SWEEP_END', it, jt, igdeb=begin), phase('CHECK_BEGIN', it, jt, igdeb=begin)]
    values = dict(mask=1, igdeb=end, igbeg=begin, einn=value, epsinr=residual.EPSILON)
    rows += [phase('INNER_CHECK', it, jt, **values), phase('INNER_PASS' if value < residual.EPSILON else 'INNER_CONTINUE',
             it, jt, inner_state=1 if value < residual.EPSILON else 0, **values), phase('INNER_END', it, jt, igdeb=end)]
    return rows


def outer_end(it, *, passing=False, inner_value=None, inner_state=1, igdeb=1):
    value = residual.EPSILON/2 if inner_value is None else inner_value
    values = dict(mask=2, igdeb=igdeb, inner_state=inner_state,
        einn=value, epsinr=residual.EPSILON, epsout=residual.EPSILON, epsunk=residual.EPSILON,
        eext=residual.EPSILON/2 if passing else residual.EPSILON*2,
        eunk=residual.EPSILON/2 if passing else 0., iunk_eval=int(passing))
    return [phase('OUTER_CHECK', it, **values), phase('OUTER_PASS' if passing else 'OUTER_CONTINUE', it, **values), phase('OUTER_END', it)]


def complete():
    rows = prefix()+[phase('B1_INIT_BEGIN'), phase('B1_INIT_END')]
    for it in (1, 2):
        rows += [phase('OUTER_BEGIN', it)] + inner(it, 1)
        rows += [phase('B1_OUTER_BEGIN', it), phase('B1_OUTER_END', it)] + outer_end(it, passing=it == 2)
    return rows + [phase('TERMINAL_PASS', 2)] + [phase(event) for event in residual.TAIL]


def pin(path, index=1):
    return dict(path=str(path), sha256='%064x' % index, size_bytes=5, identity=[1, index, 33188, 1, 5, 6, 7])


class NoExecution(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        for name in ('subprocess.Popen', 'os.system', 'os.execve', 'os.execv', 'os.execvp', 'os.execvpe'):
            self.stack.enter_context(mock.patch(name, side_effect=AssertionError('native/subprocess forbidden in residual unit test')))


class ParserTests(NoExecution):
    def test_real_source_insertions_and_logger_protocol_match_readback(self):
        spec = importlib.util.spec_from_file_location('pure_residual_builder_contract', driver.SOURCE_FILES['runtime_builder'])
        builder = importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        manifest = json.loads(builder.BASE_MANIFEST.read_text())
        with mock.patch.object(builder, 'base', return_value=types.SimpleNamespace(check_sources=lambda: copy.deepcopy(manifest))):
            derived, changed, proofs = builder.source_plan()
        events = {'SOLVER_CONFIG', 'TRACE_LIMIT'}
        for name, proof in proofs.items():
            original = (driver.ROOT/name).read_bytes()
            self.assertEqual(builder.erase_insertions(changed[name]), original)
            self.assertEqual(proof['original_sha256'], hashlib.sha256(original).hexdigest())
            self.assertTrue(proof['erased_insertions_exact_original'])
            events.update(re.findall(r"SPOT_RESIDUAL_(?:EVENT|INNER|OUTER)\('([A-Z0-9_]+)'", changed[name].decode()))
        self.assertEqual(events, residual.EVENTS)
        self.assertEqual(builder.MAX_EVENTS, residual.MAX_EVENTS)
        self.assertEqual(tuple(builder.PROTOCOL['group_only_outer1_inner1']), residual.GROUP_SAMPLES)
        for old, new in zip(manifest['sources'], derived['sources'][:-1], strict=True):
            if old['path'] not in changed: self.assertEqual(old, new)
        logger = builder.LOGGER.read_text()
        self.assertIn('intent(in)', logger)
        self.assertIn('if(sequence == MAX_EVENTS-1)', logger)
        self.assertIn("out_event='TRACE_LIMIT'", logger)
        self.assertIn('7(A,ES24.16E3)', logger)
        self.assertRegex(logger, r'write\(6,[\s\S]+?flush\(6\)')
        field_names = re.findall(r"' ([a-z_]+)='", logger)
        self.assertEqual(field_names, list(residual.FIELDS[1:]))

    def test_all_complete_prefixes_are_only_diagnostic(self):
        rows = complete()
        for stop in range(1, len(rows)):
            with self.subTest(stop=stop):
                report = residual.parse(log(rows[:stop]))
                self.assertEqual(report['status'], 'OBSERVED_PARTIAL_RESIDUAL')
                self.assertEqual(report['event_count'], stop)
                self.assertFalse(report['scientific_readback_granted'])
        report = residual.parse(log(rows))
        self.assertEqual(report['status'], 'OBSERVED_SOLVER_RETURN')
        self.assertEqual(report['entered_not_completed'], [])
        self.assertEqual(report['observed_inner_completions'], 2)
        self.assertTrue(report['terminal_marker_observed'])
        self.assertFalse(report['physics_qualified'])

    def test_after_inner25_exact_next_entered_phase_is_reported(self):
        rows = prefix()+[phase('OUTER_BEGIN', 1)]
        for jt in range(1, 27): rows += inner(1, jt, residual.EPSILON*2)
        rows += [phase('INNER_BEGIN', 1, 27, igdeb=1), phase('SWEEP_BEGIN', 1, 27, igdeb=1)]
        report = residual.parse(log(rows))
        self.assertEqual(report['observed_inner_completions'], 26)
        self.assertEqual(report['last_inner_check']['jt'], 26)
        self.assertEqual(report['current_entered_not_completed']['stage'], 'SWEEP')
        self.assertEqual(report['current_entered_not_completed']['entered_at']['jt'], 27)
        self.assertIn('not an equation residual', report['quantity'])
        self.assertTrue(report['unobserved_work_may_follow'])

    def test_sparse_inner_skip_duplicate_and_out_of_order_are_rejected(self):
        good = prefix()+[phase('OUTER_BEGIN', 1)]+inner(1, 1, 1.)
        for bad in (good+inner(1, 3, 1.), good+inner(1, 1, 1.),
                    good[:-1]+[phase('INNER_BEGIN', 1, 2, igdeb=1)], prefix()+[phase('OUTER_BEGIN', 2)]):
            with self.subTest(tail=bad[-1]), self.assertRaises(residual.ResidualRefusal): residual.parse(log(bad))

    def test_all_phases_and_exact_group_order_are_required(self):
        rows = complete()
        for index, row in enumerate(rows):
            if row['event'] in ('SWEEP_END', 'CHECK_BEGIN', 'INNER_CHECK', 'INNER_PASS', 'GROUP_END', 'OUTER_CHECK', 'OUTER_PASS'):
                with self.subTest(event=row['event']), self.assertRaises(residual.ResidualRefusal): residual.parse(log(rows[:index]+rows[index+1:]))

    def test_inequality_is_strict_and_real32_epsilon_is_not_rounded(self):
        rows = prefix()+[phase('OUTER_BEGIN', 1)]+inner(1, 1, residual.EPSILON)
        self.assertEqual(residual.parse(log(rows))['last_inner_check']['einn'], residual.EPSILON)
        bad = copy.deepcopy(rows)
        bad[-2]['event'], bad[-2]['inner_state'] = 'INNER_PASS', 1
        with self.assertRaises(residual.ResidualRefusal): residual.parse(log(bad))
        bad = prefix(); bad[-1]['epsinr'] = 5e-8
        with self.assertRaises(residual.ResidualRefusal): residual.parse(log(bad))

    def test_outer_gate_needs_all_conditions_and_two_iterations(self):
        rows = prefix()+[phase('OUTER_BEGIN', 1)]+inner(1, 1)+outer_end(1, passing=True)
        with self.assertRaises(residual.ResidualRefusal): residual.parse(log(rows))
        for key, value in (('eext', residual.EPSILON), ('eunk', residual.EPSILON), ('iunk_eval', 0), ('inner_state', 3)):
            bad = complete()
            for row in bad:
                if row['event'] in ('OUTER_CHECK', 'OUTER_PASS') and row['it'] == 2: row[key] = value
            with self.subTest(key=key), self.assertRaises(residual.ResidualRefusal): residual.parse(log(bad))

    def test_nans_inf_negative_false_types_and_threshold_changes_refused(self):
        baseline = log(complete())
        for token in ('NaN', 'Infinity', '-1.0000000000000000E+000', '1.0000000000000000E+309', 'true'):
            bad = baseline.replace('einn= 0.0000000000000000E+000', 'einn= '+token, 1)
            with self.subTest(token=token), self.assertRaises(residual.ResidualRefusal): residual.parse(bad)
        for source, dest in (('seq=1 ', 'seq=True '), ('mask=0 ', 'mask=1 '), ('ngrp=370 ', 'ngrp=371 '),
                             ('inner_state=0 ', 'inner_state=2 '), ('seq=2 ', 'seq=3 ')):
            with self.subTest(dest=dest), self.assertRaises(residual.ResidualRefusal): residual.parse(baseline.replace(source, dest, 1))

    def test_inner_group_bounds_and_check_values_cannot_drift(self):
        good = prefix()+[phase('OUTER_BEGIN', 1)]+inner(1, 1, 1., begin=1, end=3)
        residual.parse(log(good+inner(1, 2, 1., begin=3, end=4)))
        with self.assertRaises(residual.ResidualRefusal): residual.parse(log(good+inner(1, 2, 1., begin=1, end=4)))
        for key, value in (('einn', 2.), ('igbeg', 2), ('igdeb', 4)):
            bad = copy.deepcopy(good); bad[-2][key] = value
            with self.subTest(key=key), self.assertRaises(residual.ResidualRefusal): residual.parse(log(bad))

    def test_cap_is_not_strict_pass_or_science(self):
        rows = prefix()+[phase('OUTER_BEGIN', 1)]
        for jt in range(1, 741): rows += inner(1, jt, 1.)
        cap = phase('INNER_CAP', 1, 740, mask=1, igdeb=1, igbeg=1, inner_state=3, einn=1., epsinr=residual.EPSILON)
        rows.append(cap)
        report = residual.parse(log(rows))
        self.assertEqual(report['observed_inner_completions'], 740)
        self.assertEqual(report['last_event']['event'], 'INNER_CAP')
        self.assertFalse(report['terminal_marker_observed'])
        with self.assertRaises(residual.ResidualRefusal): residual.parse(log(rows+[phase('TERMINAL_PASS', 1)]))

    def test_truncated_last_line_never_completes_or_measures(self):
        rows = prefix()+[phase('OUTER_BEGIN', 1)]+inner(1, 1, 1.)
        report = residual.parse(log(rows).rstrip('\n'))
        self.assertEqual(report['observed_inner_completions'], 0)
        self.assertFalse(report['truncated_final_record']['completed_event'])
        base = log(rows[:-3])
        for suffix in ('SPOT_RESIDUAL_V1 seq=22 event=INNER_C', 'SPOT_RESIDUAL_V1 seq='):
            # Use the real next sequence for a cut record.
            suffix = suffix.replace('seq=22', 'seq='+str(len(rows[:-3])+1))
            report = residual.parse(base+suffix)
            self.assertEqual(report['observed_inner_completions'], 0)
            self.assertIsNone(report['last_inner_check'])
        for suffix in ('SPOT_RESIDUAL_V1 seq=999 event=', 'SPOT_RESIDUAL_V2 seq=', 'SPOT_RESIDUAL_V1 seq=-1'):
            with self.assertRaises(residual.ResidualRefusal): residual.parse(base+suffix)

    def test_listing_and_legacy_progress_cannot_forge_residual_execution(self):
        marker = log(prefix()).splitlines()[0].strip()
        for text in ('', 'SPOT_PROGRESS_V1 seq=1 event=FLU_ENTER it=0 jt=0 ig=0\n',
                     'ECHO "'+marker+'" ; 0001\n', '<|'+marker+' |<0001\n', '"'+marker+'"\n'):
            self.assertEqual(residual.parse(text)['status'], 'NO_RESIDUAL_MARKERS')

    def test_trace_limit_is_explicit_and_forbids_false_terminal(self):
        rows = prefix()+[phase('OUTER_BEGIN', 1)]
        for jt in range(1, 5): rows += inner(1, jt, 1.)
        rows += [phase('TRACE_LIMIT', 1, 4)]
        with mock.patch.object(residual, 'MAX_EVENTS', len(rows)):
            report = residual.parse(log(rows))
            self.assertTrue(report['trace_limit_observed'])
            self.assertFalse(report['terminal_marker_observed'])
            with self.assertRaises(residual.ResidualRefusal): residual.parse(log(rows+[phase('TERMINAL_PASS', 1)]))
        with self.assertRaises(residual.ResidualRefusal): residual.parse(log(rows))

    def test_limits_and_encoding_are_enforced(self):
        for text in (b'bytes', '\ud800', 'x'*(residual.MAX_LINE_BYTES+1), '\n'*residual.MAX_LINES):
            with self.subTest(kind=type(text)), self.assertRaises(residual.ResidualRefusal): residual.parse(text)
        with mock.patch.object(residual, 'MAX_BYTES', 8), self.assertRaises(residual.ResidualRefusal): residual.parse('123456789')

    def test_native_elapsed_clock_is_finite_monotonic_and_only_diagnostic(self):
        rows = complete()
        report = residual.parse(log(rows))
        self.assertGreater(report['last_native_elapsed_seconds'], 0)
        self.assertTrue(all(x['elapsed_seconds'] >= 0 for x in report['phase_durations']))
        for index, value in ((0, 1.), (2, 0.), (2, -1.), (2, float('inf'))):
            bad = copy.deepcopy(rows); bad[index]['elapsed'] = value
            if math.isfinite(value):
                with self.assertRaises(residual.ResidualRefusal): residual.parse(log(bad))
            else:
                badtext = log(rows).replace('elapsed= 2.0000000000000000E-003', 'elapsed= Infinity')
                with self.assertRaises(residual.ResidualRefusal): residual.parse(badtext)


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
        prior_progress_plan_pin=dict(pin(driver.PROGRESS_CONTROL/'PLAN.json'), sha256=driver.PROGRESS_PLAN_SHA),
        prior_progress_result_pin=dict(pin(driver.PROGRESS_OUTPUT/'RESULT.json'), sha256=driver.PROGRESS_RESULT_SHA),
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
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_RESIDUAL_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        residual_diagnostic=residual.parse(log(complete() if success else prefix())), diagnostic_error=None,
        residual_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_new_runtime_is_separate_from_unchanged_scientific_binding(self):
        plan, bindings = policy()
        before = copy.deepcopy(bindings)
        driver.validate_policy(plan, bindings)
        self.assertEqual(bindings, before)
        self.assertNotEqual(plan['fd_stages']['axial']['runtime_pin'], bindings['runtime']['executable_roles']['Dragon'])
        for key in ('runtime', 'cap', 'stage', 'whole_bool', 'retry', 'auto', 'math', 'source', 'input', 'prior_plan', 'prior_result', 'old_output'):
            bad, bindings = policy()
            if key == 'runtime': bad['fd_stages']['axial']['runtime_pin'] = bindings['runtime']['executable_roles']['Dragon']
            elif key == 'cap': bad['stage_caps']['axial'] = 21
            elif key == 'stage': bad['engineering_stages'] = ['initial', 'axial']
            elif key == 'whole_bool': bad['whole_seconds'] = True
            elif key == 'retry': bad['no_retry'] = False
            elif key == 'auto': bad['run_automatically'] = True
            elif key == 'math': bad['production_config']['eps_axial'] = 5e-6
            elif key == 'source': bad['source_pins']['residual']['path'] = '/other/parser.py'
            elif key == 'input': bad['input_pins']['initial_system.xsm']['path'] = '/other/initial.xsm'
            elif key == 'prior_plan': bad['prior_progress_plan_pin']['sha256'] = 'f'*64
            elif key == 'prior_result': bad['prior_progress_result_pin']['path'] = '/other/RESULT.json'
            else: bad['engineering_output'] = str(driver.ALIAS_OUTPUT)
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_policy(bad, bindings)

    def test_stopped_residual_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'residual_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'residual_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('residual', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'residual': bad['residual_diagnostic'] = residual.parse(log(prefix()))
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
        with tempfile.TemporaryDirectory(prefix='spot-residual-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_RESIDUAL_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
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

    def test_timeout_keeps_residual_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['residual_diagnostic']['status'], 'OBSERVED_PARTIAL_RESIDUAL')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_residual_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['residual_diagnostic'])
        self.assertIn('ResidualRefusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['residual_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-residual-fd-'))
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
        self.manifest = dict(schema='A1B2A3_AXIAL_RESIDUAL_FD_STAGE_V1', stage_label='axial', residual_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied)
        self.manifest_pin = pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train','rank','white_tracking','make_route_contract','initial'],
            stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_RESIDUAL_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
            original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)],
            argv=[self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')), '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))])
        reviewpin, reviewtoolpin = pin(fd.BUNDLE/'SOURCE_REVIEW.json'), pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_RESIDUAL_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins','caps','resource_policy','qualification')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_RESIDUAL_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        self.reviewtools['actual_tool_returns'] = [copy.deepcopy(self.reviewtools['actual_terminal_return'])]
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
            elif key == 'path': self.manifest['residual_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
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

    def test_prior_progress_identity_and_actual_review_closure_required(self):
        saved = copy.deepcopy(self.plan['prior_progress_result_pin'])
        self.plan['prior_progress_result_pin']['sha256'] = 'e'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['prior_progress_result_pin'] = saved
        self.reviewtools['actual_tool_returns'][-1]['exit_code'] = 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_changed_initial_copy_and_loader_environment_refused(self):
        self.copied['initial_system.xsm']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.copied['initial_system.xsm']['sha256'] = self.plan['input_pins']['initial_system.xsm']['sha256']
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/unbound.dylib'}), self.assertRaises(fd.FDRefusal): self.check()


if __name__ == '__main__':
    unittest.main()
