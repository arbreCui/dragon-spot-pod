"""Pure gate PLAN contracts and small sealed evidence reads; never a collector."""
from __future__ import annotations

import copy
import ast
import gzip
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock

import a1b2a3_gate_plan as plan
import a1b2a3_gate_binding as binding


def clone(value):
    return copy.deepcopy(value)


def pin(path, sha='a'*64):
    return dict(path=str(path), sha256=sha, size_bytes=17,
                identity=[1, 2, 0o100644, 1, 17, 100, 100])


def authorization():
    return dict(schema=plan.AUTH_SCHEMA, scope=str(plan.C), approved_caps=clone(plan.CAPS),
        unchanged_limits=clone(plan.LIMITS), user_statement='7.625 GiB / 430 MiB; readonly PLAN only',
        transport_authorized=False)


def shape(formal=False):
    evidence = dict(binding_pin=pin(plan.BINDING, plan.BINDING_SHA),
        criteria=plan.science.contract(), criteria_sha256=plan.CRITERIA_SHA,
        gate_criteria=plan.checks.gate_contract(), gate_criteria_sha256=plan.checks.contract_sha256(),
        tests=dict(report_pin=pin(plan.C/'TESTS_01.json.gz'),
                   tool_pin=pin(plan.C/'TESTS_01_TOOL_RETURN.json')))
    return dict(schema=plan.SCHEMA, kind='READONLY_HOST' if formal else 'DRAFT',
        qualification=clone(plan.QUALIFICATION), limits=clone(plan.LIMITS),
        proposed_caps=clone(plan.CAPS), authorization_pin=pin(plan.C/'RESOURCE_AUTHORIZATION.json.gz')
        if formal else None, evidence=evidence, future_output=str(plan.OUT),
        intervention=plan.intervention(), next_execution_requirements=plan.requirements())


class AuthorizationTests(unittest.TestCase):
    def test_exact_new_scope_budget_is_only_readonly_authority(self):
        value = authorization()
        self.assertEqual(plan.validate_authorization(value), value)
        self.assertEqual(value['approved_caps'], dict(fresh_bytes=61*2**27, source_bytes=430*2**20))
        self.assertEqual({k: value['unchanged_limits'][k] for k in
            ('native_seconds', 'host_seconds', 'rss_bytes', 'threads', 'attempts', 'retries')},
            dict(native_seconds=20, host_seconds=300, rss_bytes=512*2**20, threads=1, attempts=1, retries=0))

    def test_old_scope_extra_authority_and_empty_statement_are_refused(self):
        for key, bad in (('schema', 'SPOT_PREFIX_FORWARD_ACTIVE_PLAN_RESOURCE_AUTHORIZATION_V1'),
                         ('scope', str(binding.C)), ('transport_authorized', True),
                         ('transport_authorized', 0), ('user_statement', '  ')):
            value = authorization()
            value[key] = bad
            with self.subTest(key=key, bad=bad), self.assertRaises(plan.Refusal):
                plan.validate_authorization(value)
        value = authorization()
        value['execution_authorized'] = True
        with self.assertRaises(plan.Refusal):
            plan.validate_authorization(value)

    def test_caps_and_every_unchanged_limit_are_exact_not_minima(self):
        for section in ('approved_caps', 'unchanged_limits'):
            for key in authorization()[section]:
                value = authorization()
                value[section][key] += 1
                with self.subTest(section=section, key=key), self.assertRaises(plan.Refusal):
                    plan.validate_authorization(value)

    def test_authorization_loads_only_new_resource_receipt(self):
        receipt = pin(plan.C/'RESOURCE_AUTHORIZATION.json.gz')
        with mock.patch.object(plan, 'Registry') as registry:
            registry.return_value.doc.return_value = (authorization(), receipt)
            self.assertEqual(plan.authorization(lambda: None), receipt)
            registry.return_value.doc.assert_called_once_with(plan.C/'RESOURCE_AUTHORIZATION.json.gz')


class PlanShapeTests(unittest.TestCase):
    def test_draft_and_formal_shapes_preserve_all_readonly_qualifications(self):
        for formal in (False, True):
            value = shape(formal)
            plan.validate_shape(value)
            q = value['qualification']
            self.assertFalse(q['transport_authorized'] or q['execution_admitted'] or
                             q['execution_entry_ready'] or q['native_probe_started'])
            self.assertEqual(q['new_attempts_authorized'], 0)
            self.assertIsNone(q['original_baseline_exit_code'])
            self.assertFalse(q['original_baseline_exit_code_known'])
            self.assertEqual(q['scientific_acceptance'], 'INDETERMINATE')

    def test_formal_and_draft_cannot_exchange_authority_pins(self):
        for formal in (False, True):
            value = shape(formal)
            value['authorization_pin'] = None if formal else pin(plan.C/'RESOURCE_AUTHORIZATION.json.gz')
            with self.subTest(formal=formal), self.assertRaises(plan.Refusal):
                plan.validate_shape(value)
        value = shape(True)
        value['authorization_pin']['path'] = str(binding.C/'RESOURCE_AUTHORIZATION.json.gz')
        with self.assertRaises(plan.Refusal):
            plan.validate_shape(value)

    def test_old_mode_binding_and_future_output_cannot_be_substituted(self):
        for changed in ('schema', 'mode', 'binding', 'output', 'unknown'):
            value = shape()
            if changed == 'schema': value['schema'] = 'SPOT_PREFIX_FORWARD_ACTIVE_READONLY_PLAN_V1'
            elif changed == 'mode': value['intervention']['mode'] = 'first-forward-prefix-active-loop'
            elif changed == 'binding': value['evidence']['binding_pin']['sha256'] = 'b'*64
            elif changed == 'output': value['future_output'] = str(binding.ACTIVE_OUT)
            else: value['unused_transport_permission'] = True
            with self.subTest(changed=changed), self.assertRaises(plan.Refusal):
                plan.validate_shape(value)

    def test_no_qualification_can_upgrade_execution_or_historical_failure(self):
        for key, old in plan.QUALIFICATION.items():
            value = shape()
            value['qualification'][key] = not old if type(old) is bool else (
                1 if type(old) is int else 0 if old is None else 'PASS')
            with self.subTest(key=key), self.assertRaises(plan.Refusal):
                plan.validate_shape(value)

    def test_original_and_active_baseline_roles_cannot_be_interchanged(self):
        value = shape()
        roles = value['evidence']['gate_criteria']['reference_roles']
        roles['active_parent'], roles['original_equation'] = roles['original_equation'], roles['active_parent']
        with self.assertRaises(plan.Refusal):
            plan.validate_shape(value)
        value = shape()
        value['evidence']['criteria_sha256'] = value['evidence']['gate_criteria_sha256']
        with self.assertRaises(plan.Refusal):
            plan.validate_shape(value)

    def test_gate_window_and_future_execution_requirements_are_fixed(self):
        for key, bad in (('last_inner_iteration', 61), ('original_maxinr', 60),
                         ('natural_branch_suppressed', True),
                         ('post30_full_group_residuals_available', True),
                         ('loop_groups_per_completed_sweep', 91)):
            value = shape()
            value['intervention'][key] = bad
            with self.subTest(key=key), self.assertRaises(plan.Refusal):
                plan.validate_shape(value)
        value = shape()
        value['next_execution_requirements'].pop()
        with self.assertRaises(plan.Refusal):
            plan.validate_shape(value)

    def test_cli_has_only_test_and_readonly_plan_operations(self):
        tree = ast.parse(Path(plan.__file__).read_text())
        command_choices = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and \
                    node.func.attr == 'add_argument' and node.args and \
                    isinstance(node.args[0], ast.Constant) and node.args[0].value == 'command':
                command_choices = ast.literal_eval(next(k.value for k in node.keywords if k.arg == 'choices'))
        self.assertEqual(command_choices, ('test', 'draft', 'prepare', 'check-draft', 'check'))
        for event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn'):
            with self.subTest(event=event), self.assertRaises(RuntimeError):
                plan.ban_process(event, ())


class ReadonlyFlowTests(unittest.TestCase):
    def setUp(self):
        self.value = shape(True)
        self.budget = SimpleNamespace(started=123.0, check=lambda: None, facts=lambda: {'bounded': True})
        self.report = dict(execution_forecast=dict(gates=dict(fresh=True, source=True)))

    def test_prepare_publishes_only_after_rechecking_evidence_and_authorization(self):
        evidence = self.value['evidence']
        auth = self.value['authorization_pin']
        with mock.patch.object(plan, 'collect', return_value=evidence) as collect, \
             mock.patch.object(plan, 'authorization', return_value=auth) as authority, \
             mock.patch.object(plan.resources, 'collect', return_value=self.report), \
             mock.patch.object(plan, 'consistent_resources'), \
             mock.patch.object(plan, 'absent_output') as absent, \
             mock.patch.object(plan, 'publish', return_value=pin(plan.C/'PLAN.json.gz')) as publish:
            got = plan.prepare(self.budget, 'TESTS_01.json.gz', 'TESTS_01_TOOL_RETURN.json', formal=True)
            self.assertEqual(collect.call_count, 2)
            self.assertEqual(authority.call_count, 2)
            self.assertTrue(absent.called)
            self.assertEqual(publish.call_args.args[0], 'PLAN.json.gz')
            self.assertEqual(got['status'], 'PASS_READONLY_HOST_ADMISSION')
            self.assertFalse(got['execution_admitted'] or got['transport_authorized'])
            self.assertEqual(got['new_attempts_authorized'], 0)

    def test_resource_failure_or_evidence_drift_never_publishes(self):
        for drift in (False, True):
            evidence = self.value['evidence']
            changed = clone(evidence)
            changed['binding_pin']['sha256'] = 'f'*64
            report = self.report if drift else dict(execution_forecast=dict(gates=dict(source=False)))
            with mock.patch.object(plan, 'collect', side_effect=[evidence, changed]), \
                 mock.patch.object(plan, 'authorization', return_value=self.value['authorization_pin']), \
                 mock.patch.object(plan.resources, 'collect', return_value=report), \
                 mock.patch.object(plan, 'consistent_resources'), \
                 mock.patch.object(plan, 'absent_output'), \
                 mock.patch.object(plan, 'publish') as publish:
                with self.subTest(drift=drift), self.assertRaises(plan.Refusal):
                    plan.prepare(self.budget, 'tests.json', 'tool.json', formal=True)
                publish.assert_not_called()

    def test_formal_check_is_readonly_and_does_not_republish(self):
        with mock.patch.object(plan, 'Registry') as registry, \
             mock.patch.object(plan, 'collect', return_value=self.value['evidence']), \
             mock.patch.object(plan, 'authorization', return_value=self.value['authorization_pin']), \
             mock.patch.object(plan.resources, 'collect', return_value=self.report), \
             mock.patch.object(plan, 'consistent_resources'), \
             mock.patch.object(plan, 'absent_output') as absent, \
             mock.patch.object(plan, 'publish') as publish:
            registry.return_value.doc.return_value = (self.value, pin(plan.C/'PLAN.json.gz'))
            got = plan.check_plan(self.budget, formal=True)
            publish.assert_not_called()
            self.assertTrue(absent.called)
            self.assertTrue(got['read_only_host_admitted'])
            self.assertFalse(got['execution_admitted'] or got['compiler_started'] or
                             got['initialization_started'] or got['native_probe_started'])


class HistoricalRepresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(__file__).resolve().parents[1]/'artifacts/a1b2a3-gate-build-20261101-01'
        cls.saved = []
        for name, sha in (
            ('CANDIDATE_READONLY.json.gz',
             '16003f06d4cd552b50fe6ad2db5a48f4827378ad6f736b4bfd11dd797b76a4bb'),
            ('HOST_BINDING.json.gz',
             '036a9cf2c72454daaa10bc0277ed3d5df8d7328f644c6713c2c23e13034d6955')):
            raw = (folder/name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != sha:
                raise AssertionError('sealed scientific/runtime test reference changed')
            cls.saved.append(json.loads(gzip.decompress(raw)))

    def test_real_archived_compact_and_live_full_runtime_representations(self):
        candidate, live = self.saved
        compact, deps = candidate['runtime_pins'], candidate['live_dependency_pins']
        self.assertEqual((len(compact), len(deps), len(live['source_pins']),
                          len(live['live_dependency_pins'])), (7, 1978, 247, 2199))
        self.assertTrue(all(set(p) == {'path', 'size_bytes', 'sha256'} for p in compact.values()))
        binding.validate_runtime_inventory(compact, deps, historical=True)
        binding.validate_runtime_inventory(live['runtime_pins'])
        for name, old in compact.items():
            current = live['runtime_pins'][name]
            self.assertEqual({k: current[k] for k in old}, old)
            self.assertEqual(current, deps[old['path']])
        self.assertFalse(live['execution_admitted'] or live['transport_authorized'])
        self.assertEqual(live['new_attempts_authorized'], 0)

    def test_real_compact_pins_cannot_substitute_for_final_full_identity(self):
        candidate, live = self.saved
        with self.assertRaises(binding.Refusal):
            binding.validate_runtime_inventory(candidate['runtime_pins'])
        with self.assertRaises(binding.Refusal):
            binding.validate_runtime_inventory(live['runtime_pins'],
                candidate['live_dependency_pins'], historical=True)

    def test_real_archived_inventory_requires_matching_full_crossmap(self):
        candidate, _ = self.saved
        compact = candidate['runtime_pins']
        path = compact['Dragon']['path']
        for changed in ('missing', 'hash', 'compact'):
            deps = clone(candidate['live_dependency_pins'])
            if changed == 'missing':
                del deps[path]
            elif changed == 'hash':
                deps[path]['sha256'] = 'f'*64
            else:
                deps[path].pop('identity')
            with self.subTest(changed=changed), self.assertRaises(binding.Refusal):
                binding.validate_runtime_inventory(compact, deps, historical=True)

    def test_real_consumed_parent_never_supplies_an_unused_attempt(self):
        _, live = self.saved
        old = live['consumed_active']
        self.assertFalse(old['old_claim_reusable'])
        self.assertEqual(old['remaining_attempts'], 0)
        self.assertEqual(old['new_attempts_authorized'], 0)
        self.assertEqual(old['scientific_acceptance'], 'INDETERMINATE')
        self.assertFalse(live['current_document_is_runtime_dependency'])


if __name__ == '__main__':
    unittest.main()
