#!/usr/bin/env python3
"""Pure gate60 Host-binding contract tests; no native execution or real project scan."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import unittest
from unittest import mock

import a1b2a3_gate_binding as binding
import a1b2a3_active_build_binding as host


def clone(value):
    return copy.deepcopy(value)


def fake_pin(name, digest="a"*64, size=17):
    return dict(path=str(Path("/synthetic/spot")/name), size_bytes=size, sha256=digest,
                identity=[1, 2, 0o100644, 1, size, 100, 100])


def host_fixture():
    return dict(python_executable='/synthetic/python', python_version='Python synthetic',
                uid=501, euid=501, uname=['Darwin', 'bounded-host', '26', 'version', 'arm64'],
                threads=dict.fromkeys(host.THREADS, '1'))


class HostIdentityTests(unittest.TestCase):
    def test_complete_host_and_five_thread_identity(self):
        expected = host_fixture()
        self.assertEqual(len(expected['threads']), 5)
        self.assertEqual(host.validate_environment(expected, clone(expected)), expected)

    def test_current_host_field_drift_is_rejected(self):
        for key in ('python_executable', 'python_version', 'uid', 'euid', 'uname'):
            with self.subTest(key=key):
                actual = host_fixture()
                if key == 'uname':
                    actual[key][1] += '-foreign'
                elif key in ('uid', 'euid'):
                    actual[key] += 1
                else:
                    actual[key] += '-foreign'
                with self.assertRaises(host.Refusal):
                    host.validate_environment(host_fixture(), actual)

    def test_missing_extra_or_malformed_host_field_is_rejected(self):
        for edit in ('missing', 'extra', 'bool-owner', 'relative-python', 'short-uname'):
            with self.subTest(edit=edit):
                value = host_fixture()
                if edit == 'missing':
                    del value['python_version']
                elif edit == 'extra':
                    value['extra'] = True
                elif edit == 'bool-owner':
                    value['uid'] = value['euid'] = True
                elif edit == 'relative-python':
                    value['python_executable'] = 'python'
                else:
                    value['uname'].pop()
                with self.assertRaises(host.Refusal):
                    host.validate_environment(value, clone(value))

    def test_each_thread_cap_is_literal_one(self):
        for key in host.THREADS:
            for bad in ('2', 1, None):
                with self.subTest(key=key, bad=bad):
                    value = host_fixture()
                    value['threads'][key] = bad
                    with self.assertRaises(host.Refusal):
                        host.validate_environment(value, clone(value))

    def test_thread_role_cannot_be_removed_or_added(self):
        for extra in (False, True):
            value = host_fixture()
            if extra:
                value['threads']['UNDECLARED_THREADS'] = '1'
            else:
                del value['threads'][host.THREADS[0]]
            with self.assertRaises(host.Refusal):
                host.validate_environment(value, clone(value))


def actual_tool(summary):
    return dict(calls=[dict(exit_code=0, output=json.dumps(summary))])


class PureCase(unittest.TestCase):
    def setUp(self):
        # Pin shape validators inspect ancestor link status; synthetic fixtures
        # deliberately provide that fact without touching the real repository.
        patcher = mock.patch.object(Path, 'is_symlink', return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)


class TerminalTests(PureCase):
    def test_one_closed_actual_json_terminal(self):
        end = dict(status='synthetic-success', report_pin=fake_pin('report.json'))
        self.assertEqual(binding.strict_terminal(actual_tool(end)), end)

    def test_failed_unknown_and_still_running_exit_are_rejected(self):
        for change in (dict(exit_code=1), dict(exit_code=True), dict(session_id=3)):
            value = actual_tool(dict(status='synthetic-success'))
            value['calls'][-1].update(change)
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.strict_terminal(value)
        value = actual_tool(dict(status='synthetic-success'))
        del value['calls'][-1]['exit_code']
        with self.assertRaises(host.Refusal):
            binding.strict_terminal(value)

    def test_extra_stdout_and_duplicate_json_fields_are_rejected(self):
        for output in ('{}\n{}', 'diagnostic\n{}', '{"status":1,"status":2}',
                       '{"number":NaN}', ''):
            with self.subTest(output=output), self.assertRaises(host.Refusal):
                binding.strict_terminal(dict(calls=[dict(exit_code=0, output=output)]))


class DependencyTests(PureCase):
    def test_full_1978_map_accepted_without_filesystem_access(self):
        expected = {p['path']: p for p in (fake_pin(f'dep-{n}') for n in range(1978))}
        self.assertEqual(binding.validate_dependency_map(clone(expected), expected), expected)

    def test_omission_addition_identity_and_byte_drift_rejected(self):
        p = fake_pin('dependency')
        expected = {p['path']: p}
        for change in ('missing', 'extra', 'hash', 'identity', 'key', 'compact'):
            value = clone(expected)
            if change == 'missing':
                value.clear()
            elif change == 'extra':
                extra = fake_pin('undeclared')
                value[extra['path']] = extra
            elif change == 'hash':
                value[p['path']]['sha256'] = 'b'*64
            elif change == 'identity':
                value[p['path']]['identity'][1] += 1
            elif change == 'key':
                value['/synthetic/wrong-key'] = value.pop(p['path'])
            else:
                del value[p['path']]['identity']
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_dependency_map(value, expected)

    def test_unknown_project_import_is_rejected(self):
        good = str(host.ROOT/'validation/axial_material/gate_declared.py')
        bad = str(host.ROOT/'validation/axial_material/gate_undeclared.py')
        pins = {good: fake_pin(good)}
        binding.validate_loaded_sources([good, '/synthetic/stdlib/json.py'], pins)
        with self.assertRaises(host.Refusal):
            binding.validate_loaded_sources([good, bad], pins)

    def test_runtime_file_omission_addition_path_and_compact_pin_rejected(self):
        runtime = {name: fake_pin(binding.CANDIDATE/name) for name in host.RUNTIME_NAMES}
        binding.validate_runtime_inventory(runtime)
        for change in ('missing', 'extra', 'foreign-path', 'compact'):
            value = clone(runtime)
            if change == 'missing':
                del value['Dragon']
            elif change == 'extra':
                value['unexpected'] = fake_pin(binding.CANDIDATE/'unexpected')
            elif change == 'foreign-path':
                value['Dragon']['path'] = '/synthetic/old-runtime/Dragon'
            else:
                del value['Dragon']['identity']
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_runtime_inventory(value)

    def test_actual_historical_runtime_is_compact_with_full_crossmap(self):
        report, _, _ = candidate_fixture()
        runtime, dependencies = report['runtime_pins'], report['live_dependency_pins']
        self.assertTrue(all(set(pin) == {'path', 'size_bytes', 'sha256'}
                            for pin in runtime.values()))
        binding.validate_runtime_inventory(runtime, dependencies, historical=True)
        current = {name: clone(dependencies[pin['path']]) for name, pin in runtime.items()}
        binding.validate_runtime_inventory(current)
        with self.assertRaises(host.Refusal):
            binding.validate_runtime_inventory(runtime)
        with self.assertRaises(host.Refusal):
            binding.validate_runtime_inventory(current, dependencies, historical=True)

    def test_historical_runtime_requires_full_matching_dependency(self):
        for change in ('no-map', 'missing', 'hash', 'size', 'path', 'compact'):
            report, _, _ = candidate_fixture()
            runtime, dependencies = report['runtime_pins'], report['live_dependency_pins']
            path = runtime['Dragon']['path']
            if change == 'no-map':
                dependencies = None
            elif change == 'missing':
                del dependencies[path]
            elif change == 'hash':
                dependencies[path]['sha256'] = 'b'*64
            elif change == 'size':
                dependencies[path]['size_bytes'] += 1
                dependencies[path]['identity'][4] += 1
            elif change == 'path':
                dependencies[path]['path'] = '/synthetic/foreign/Dragon'
            else:
                del dependencies[path]['identity']
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_runtime_inventory(runtime, dependencies, historical=True)


def candidate_fixture():
    full_runtime = {name: fake_pin(binding.CANDIDATE/name) for name in host.RUNTIME_NAMES}
    # The sealed readback actually stores compact runtime pins; its complete
    # dependency map carries the corresponding full identities separately.
    runtime = {name: {key: pin[key] for key in ('path', 'size_bytes', 'sha256')}
               for name, pin in full_runtime.items()}
    dependencies = {p['path']: p for p in (fake_pin(f'dep-{n}') for n in range(1971))}
    dependencies.update({p['path']: p for p in full_runtime.values()})
    rp = fake_pin(binding.CANDIDATE.parent/'a1b2a3-gate-build-20261101-01'/'CANDIDATE_READONLY.json.gz',
                  '16003f06d4cd552b50fe6ad2db5a48f4827378ad6f736b4bfd11dd797b76a4bb', 178283)
    cp = fake_pin(binding.CANDIDATE/'candidate_manifest.json')
    budget = dict(elapsed_seconds=5.0, finalization_only=False, peak_rss_bytes=100*2**20,
                  rss_cap_bytes=512*2**20, threads=1, wall_cap_seconds=300,
                  work_cap_seconds=290, worker_cap_seconds=None, worker_elapsed_seconds=4.9)
    report = dict(schema='SPOT_GATE_COMPILED_CANDIDATE_INDEPENDENT_READONLY_V1',
                  status='PASS_GATE_COMPILED_CANDIDATE_READONLY', source_count=243,
                  source_closure_sha256=binding.COMPILED_SOURCE_SHA,
                  source_rows=1487, unique_source_files=1478, commands=117, stages=18,
                  workers=20, candidate_files=133, runtime_pins=runtime,
                  candidate_manifest_pin=cp, live_dependency_pins=dependencies,
                  qualification=clone(binding.worker.QUALIFICATION), budget=budget,
                  all_children_reaped=True, all_raw_exits_zero=True,
                  all_stages_and_actual_stdout_bound=True, serial_original_clock_verified=True,
                  transport_started=False, initialization_started=False, execution_admitted=False,
                  candidate_validation_temporary_paths_read=False,
                  read_only_host_binding_pending=True, scientific_acceptance='INDETERMINATE')
    summary = dict(status=report['status'], report_pin=rp, candidate_manifest_pin=cp,
                   commands=117, stages=18, workers=20, runtime_files=7,
                   candidate_files=133, live_dependencies=1978, transport_started=False,
                   read_only_host_binding_pending=True,
                   budget=dict(budget, elapsed_seconds=6.0, peak_rss_bytes=110*2**20))
    return report, actual_tool(summary), rp


class SealedCandidateTests(PureCase):
    def test_complete_sealed_candidate_and_actual_terminal(self):
        report, tool, rp = candidate_fixture()
        self.assertEqual(binding.validate_candidate_evidence(report, tool, rp),
                         json.loads(tool['calls'][-1]['output']))

    def test_actual_terminal_must_bind_exact_report_and_candidate(self):
        for key in ('report_pin', 'candidate_manifest_pin'):
            report, tool, rp = candidate_fixture()
            summary = json.loads(tool['calls'][-1]['output'])
            summary[key]['sha256'] = 'b'*64
            with self.subTest(key=key), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, actual_tool(summary), rp)

    def test_sealed_path_hash_and_all_count_fields_cannot_change(self):
        for key in ('source_count', 'source_rows', 'unique_source_files', 'commands',
                    'stages', 'workers', 'candidate_files'):
            report, tool, rp = candidate_fixture()
            report[key] += 1
            with self.subTest(key=key), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, tool, rp)
        report, tool, rp = candidate_fixture()
        report['source_closure_sha256'] = 'f'*64
        with self.assertRaises(host.Refusal):
            binding.validate_candidate_evidence(report, tool, rp)
        for key, bad in (('path', '/synthetic/foreign-report'), ('sha256', 'f'*64)):
            report, tool, rp = candidate_fixture()
            rp[key] = bad
            with self.subTest(key=key), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, tool, rp)

    def test_deleted_dependency_and_false_completion_cannot_qualify(self):
        for key in ('all_children_reaped', 'all_raw_exits_zero',
                    'all_stages_and_actual_stdout_bound', 'serial_original_clock_verified',
                    'live_dependency_pins'):
            report, tool, rp = candidate_fixture()
            if key == 'live_dependency_pins':
                report[key].pop(next(iter(report[key])))
            else:
                report[key] = False
            with self.subTest(key=key), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, tool, rp)

    def test_runtime_crossmap_cannot_be_replaced_while_preserving_1978_count(self):
        for change in ('missing', 'hash', 'compact'):
            report, tool, rp = candidate_fixture()
            deps = report['live_dependency_pins']
            path = report['runtime_pins']['Dragon']['path']
            if change == 'missing':
                del deps[path]
                replacement = fake_pin('undeclared-runtime-replacement')
                deps[replacement['path']] = replacement
            elif change == 'hash':
                deps[path]['sha256'] = 'b'*64
            else:
                del deps[path]['identity']
            self.assertEqual(len(deps), 1978)
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, tool, rp)

    def test_runtime_execution_and_science_authority_cannot_be_upgraded(self):
        for key in ('transport_started', 'initialization_started', 'execution_admitted',
                    'candidate_validation_temporary_paths_read', 'scientific_acceptance',
                    'read_only_host_binding_pending'):
            report, tool, rp = candidate_fixture()
            report[key] = ('PASS' if key == 'scientific_acceptance' else
                           False if key == 'read_only_host_binding_pending' else True)
            with self.subTest(key=key), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, tool, rp)
        for key in ('transport_executed', 'physics_qualified', 'native_equivalence_verified',
                    'numeric_equivalence_claimed', 'real_inner_gate_witness_executed'):
            report, tool, rp = candidate_fixture()
            report['qualification'][key] = True
            with self.subTest(qualification=key), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, tool, rp)

    def test_terminal_budget_must_cover_report_without_relaxing_limits(self):
        for key, bad in (('elapsed_seconds', 4.0), ('peak_rss_bytes', 99*2**20),
                         ('elapsed_seconds', 300.0), ('peak_rss_bytes', 512*2**20),
                         ('threads', 2)):
            report, tool, rp = candidate_fixture()
            summary = json.loads(tool['calls'][-1]['output'])
            summary['budget'][key] = bad
            with self.subTest(key=key, bad=bad), self.assertRaises(host.Refusal):
                binding.validate_candidate_evidence(report, actual_tool(summary), rp)


def initialization_fixture():
    original = {f'input-{n}.xsm': fake_pin(f'original/input-{n}.xsm') for n in range(10)}
    staged = {name: fake_pin('staged/'+name) for name in original}
    saved = {p['path']: clone(p) for p in staged.values()}
    saved.update({p['path']: p for p in (fake_pin(f'staged/result-{n}') for n in range(4))})
    return original, staged, saved


class InitializationTests(PureCase):
    def test_all_ten_originals_and_staged_inputs_are_preserved(self):
        binding.validate_initialization_maps(*initialization_fixture())

    def test_missing_original_staged_or_saved_file_is_rejected(self):
        for index in range(3):
            values = initialization_fixture()
            values[index].pop(next(iter(values[index])))
            with self.subTest(index=index), self.assertRaises(host.Refusal):
                binding.validate_initialization_maps(*values)

    def test_changed_input_bytes_and_replaced_initialization_are_rejected(self):
        for change in ('hash', 'basename', 'same-path', 'saved-pin'):
            original, staged, saved = initialization_fixture()
            name = next(iter(staged))
            if change == 'hash':
                staged[name]['sha256'] = 'b'*64
            elif change == 'basename':
                staged[name]['path'] = '/synthetic/staged/_main001'
            elif change == 'same-path':
                staged[name]['path'] = original[name]['path']
            else:
                saved[staged[name]['path']] = fake_pin('substituted/'+name)
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_initialization_maps(original, staged, saved)


def consumed_fixture():
    pins = {name: fake_pin(path, digest) for name, (path, digest) in binding.ACTIVE_PINS.items()}
    original, _, _ = initialization_fixture()
    staged = {name: fake_pin(binding.ACTIVE_OUT/'context'/name) for name in original}
    plan = dict(schema='SPOT_PREFIX_FORWARD_ACTIVE_EXECUTION_PREPARATION_PLAN_V1',
                mode='first-forward-prefix-active-loop', output_path=str(binding.ACTIVE_OUT),
                context_path=str(binding.ACTIVE_OUT/'context'),
                claim_path=str(binding.ACTIVE_C/'EXECUTION_CLAIM.json'),
                input_pins=original, staged_input_pins=staged)
    authorization = fake_pin('historical/authorization.json')
    result = dict(status='BOUNDED_TRIAL_CLOSED_NO_RETRY', native_attempted=True,
                  transport_started=True, retry_performed=False, claim_created=True,
                  original_initialization_unchanged=True, process_evidence_complete=True,
                  plan_pin=pins['plan'], authorization_pin=authorization,
                  process_evidence_pin=pins['process'])
    claim = dict(schema='SPOT_PREFIX_FORWARD_ACTIVE_EXECUTION_CLAIM_V1',
                 native_attempts_allowed=1, retries=0, plan_pin=pins['plan'],
                 authorization_pin=authorization)
    return plan, result, claim, pins


class ConsumedHistoryTests(PureCase):
    def test_saved_attempt_remains_consumed_and_scientifically_separate(self):
        facts = binding.validate_consumed_active(*consumed_fixture())
        self.assertFalse(facts['old_claim_reusable'])
        self.assertEqual(facts['remaining_attempts'], 0)
        self.assertEqual(facts['new_attempts_authorized'], 0)
        self.assertTrue(facts['context_main_is_run_output_not_initialization'])

    def test_each_frozen_history_pin_is_required_and_immutable(self):
        for name in binding.ACTIVE_PINS:
            for omit in (False, True):
                plan, result, claim, pins = clone(consumed_fixture())
                if omit:
                    del pins[name]
                else:
                    pins[name]['sha256'] = 'f'*64
                with self.subTest(name=name, omit=omit), self.assertRaises(host.Refusal):
                    binding.validate_consumed_active(plan, result, claim, pins)

    def test_original_status_unknowns_and_scope_cannot_be_rewritten(self):
        for field, bad in (('status', 'READY'), ('native_attempted', False),
                           ('transport_started', None), ('retry_performed', True),
                           ('original_initialization_unchanged', False), ('claim_created', False)):
            plan, result, claim, pins = consumed_fixture()
            result[field] = bad
            with self.subTest(field=field), self.assertRaises(host.Refusal):
                binding.validate_consumed_active(plan, result, claim, pins)
        plan, result, claim, pins = consumed_fixture()
        plan['mode'] = binding.MODE
        with self.assertRaises(host.Refusal):
            binding.validate_consumed_active(plan, result, claim, pins)

    def test_retry_attempt_or_replacement_plan_is_rejected(self):
        for field, bad in (('native_attempts_allowed', 2), ('native_attempts_allowed', True),
                           ('retries', 1), ('retries', False),
                           ('plan_pin', fake_pin('new-plan')), ('authorization_pin', fake_pin('new-auth'))):
            plan, result, claim, pins = consumed_fixture()
            claim[field] = bad
            with self.subTest(field=field, bad=bad), self.assertRaises(host.Refusal):
                binding.validate_consumed_active(plan, result, claim, pins)

    def test_changed_initialization_and_substituted_main_output_rejected(self):
        for change in ('hash', 'context-main', 'missing'):
            plan, result, claim, pins = consumed_fixture()
            name = next(iter(plan['staged_input_pins']))
            if change == 'hash':
                plan['staged_input_pins'][name]['sha256'] = 'b'*64
            elif change == 'context-main':
                plan['staged_input_pins'][name]['path'] = str(binding.ACTIVE_OUT/'context/_main001')
            else:
                del plan['staged_input_pins'][name]
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_consumed_active(plan, result, claim, pins)


class ReadonlyAuthorityTests(PureCase):
    def test_readonly_authorization_has_no_execution_or_new_plan_grant(self):
        value = binding.authorization('Continue the existing read-only Host binding.')
        self.assertEqual(value['allowed_operations'], ['bind', 'check'])
        self.assertEqual(value['resource_caps'], binding.CAPS)
        self.assertEqual(value['limits'], binding.LIMITS)
        self.assertEqual(value['qualification']['new_attempts_authorized'], 0)

    def test_old_schema_resource_change_and_authority_escalation_rejected(self):
        for change in ('schema', 'mode', 'scope', 'operation', 'cap', 'limits', 'transport', 'plan', 'attempt'):
            value = binding.authorization('Read-only only.')
            if change in ('schema', 'mode', 'scope'):
                value[change] += '-foreign'
            elif change == 'operation':
                value['allowed_operations'].append('run')
            elif change == 'cap':
                value['resource_caps'] = dict(value['resource_caps'], fresh_bytes=8*2**30)
            elif change == 'limits':
                value['limits'] = dict(value['limits'], threads=2)
            else:
                key = dict(transport='transport_authorized', plan='new_plan_authorized', attempt='new_attempts_authorized')[change]
                value['qualification'] = dict(value['qualification'], **{key: 1 if change == 'attempt' else True})
            with self.subTest(change=change), self.assertRaises(host.Refusal):
                binding.validate_authorization(value)

    def test_old_binding_shape_rejected_before_any_collect(self):
        value = dict(schema=binding.SCHEMA, status=binding.STATUS, mode=binding.MODE,
                     qualification=clone(binding.QUALIFICATION))
        for field in ('schema', 'status', 'mode', 'qualification'):
            altered = clone(value)
            altered[field] = {} if field == 'qualification' else 'old'
            with mock.patch.object(binding, 'collect') as collect:
                with self.subTest(field=field), self.assertRaises(host.Refusal):
                    binding.verify_binding(altered)
                collect.assert_not_called()

    def test_exact_independent_readback_preserves_zero_new_attempts(self):
        value = dict(schema=binding.SCHEMA, status=binding.STATUS, mode=binding.MODE,
                     qualification=clone(binding.QUALIFICATION), live_dependency_pins={})
        with mock.patch.object(binding, 'collect', return_value=clone(value)) as collect:
            result = binding.verify_binding(value)
            collect.assert_called_once()
        self.assertEqual(result['source_files'], 247)
        self.assertFalse(result['transport_started'])
        self.assertFalse(result['execution_admitted'])
        self.assertEqual(result['new_attempts_authorized'], 0)
        with mock.patch.object(binding, 'collect', return_value=dict(value, unexpected=True)):
            with self.assertRaises(host.Refusal):
                binding.verify_binding(value)


if __name__ == '__main__':
    unittest.main()
