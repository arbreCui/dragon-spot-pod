"""Conservation, source closure and immutable-basis tests; no native execution."""
from contextlib import ExitStack
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_prefix_execution_resources as r


def base_values():
    return dict(projected_fresh_bytes=4_000_000_000, projected_source_bytes=94_000_000,
                projected_history_bytes=40_000_000_000, projected_free_after_reserves_bytes=90_000_000_000)


class LedgerTests(unittest.TestCase):
    def extend(self, control=1000, output=0, base=None):
        return r.extend_ledger(base_values() if base is None else base,
                               control_bytes=control, output_bytes=output)

    def full(self):
        return dict(schema=r.SCHEMA, values=self.extend(), filesystem_free_bytes=100_000_000_000,
                    baseline_open_unlinked_bytes=100)

    def test_conserves_existing_envelopes_without_additional_reserve(self):
        empty = self.extend(control=0); used = self.extend(control=10000, output=36_500_000)
        for key in ('projected_fresh_bytes', 'projected_source_bytes', 'projected_history_bytes'):
            self.assertEqual(empty[key], used[key])
        self.assertEqual(used['future_output_bytes']+used['equation_output_remaining_bytes'], r.OUTPUT_BOUND)
        self.assertEqual(used['admission_control_current_bytes']+used['admission_control_remaining_bytes'], r.CONTROL_BOUND)
        for key in ('execution_added_future_output_bytes', 'execution_added_control_reserve_bytes',
                    'execution_source_bytes_added_again'):
            self.assertEqual(used[key], 0)

    def test_same_caps_preserve_plan_forecast_and_all_cap_dependent_reserves(self):
        expected = r.prior.forecast(base_values(), extra_source_bytes=0, control_actual_bytes=1000)['forecast']
        got = self.extend()
        for key, value in expected.items(): self.assertEqual(got[key], value)
        self.assertEqual(got['proposed_additional_source_disk_reserve_bytes'], 4*2**20)
        self.assertEqual(got['proposed_additional_fresh_cap_history_free_reserve_bytes'], 128*2**20)
        self.assertTrue(got['inherited_preparation_reserves_retained'])
        self.assertTrue(got['original_180_roots_retained'])

    def test_already_charged_new_sources_are_not_added_twice(self):
        base = base_values(); base['projected_source_bytes'] += 1234; base['projected_fresh_bytes'] += 1234
        before, after = self.extend(), self.extend(base=base)
        self.assertEqual(after['projected_source_bytes']-before['projected_source_bytes'], 1234)
        self.assertEqual(after['projected_fresh_bytes']-before['projected_fresh_bytes'], 1234)

    def test_exact_current_caps_refuse_old_higher_bool_or_fractional(self):
        r.exact_caps(**r.CAPS)
        for fresh, source in ((17*2**28, 96*2**20), (5*2**30, 100*2**20),
                              (True, 100*2**20), (35*2**27, 100.0*2**20)):
            with self.subTest(fresh=fresh, source=source), self.assertRaises(ValueError):
                r.exact_caps(fresh, source)

    def test_envelope_overflow_negative_and_bool_refused(self):
        for control, output in ((r.CONTROL_BOUND, 0), (0, r.OUTPUT_BOUND), (-1, 0), (0, True)):
            with self.subTest(control=control, output=output), self.assertRaises(ValueError):
                self.extend(control=control, output=output)

    def test_phase_and_strict_caps(self):
        got = self.extend(output=1)
        self.assertFalse(r.gates_for(got, 'before-output')['output'])
        self.assertTrue(r.gates_for(got, 'output-present')['output'])
        for gate, key, value in (('fresh', 'projected_fresh_bytes', r.CAPS['fresh_cap_bytes']),
                                ('source', 'projected_source_bytes', r.CAPS['source_cap_bytes']),
                                ('output', 'future_output_bytes', r.OUTPUT_BOUND),
                                ('control', 'admission_control_current_bytes', r.CONTROL_BOUND)):
            row = dict(got); row[key] = value
            with self.subTest(gate=gate): self.assertFalse(r.gates_for(row, 'output-present')[gate])
        with self.assertRaises(ValueError): r.gates_for(got, 'unknown')

    def test_live_growth_consumes_old_reserves_and_not_new_disk_budget(self):
        full = self.full(); output = 36_500_000; control = 14000
        got = r.light_usage(full, output_bytes=output, control_bytes=control,
            filesystem_free_bytes=full['filesystem_free_bytes']-output-control+1000,
            open_unlinked_bytes=100, log_bytes=1200)
        for key in ('projected_fresh_bytes', 'projected_source_bytes',
                    'projected_history_bytes', 'projected_free_after_reserves_bytes'):
            self.assertEqual(got['values'][key], full['values'][key])
        self.assertFalse(got['historical_roots_rescanned']); self.assertFalse(got['source_pins_checked_here'])
        self.assertEqual(got['values']['new_output_actual_bytes'], output)

    def test_live_open_unlinked_growth_remains_charged(self):
        full = self.full()
        got = r.light_usage(full, output_bytes=0, control_bytes=1000, log_bytes=0,
            filesystem_free_bytes=full['filesystem_free_bytes'], open_unlinked_bytes=4096)
        self.assertEqual(got['values']['projected_fresh_bytes']-full['values']['projected_fresh_bytes'], 3996)

    def test_live_external_pressure_and_log_are_enforced(self):
        got = r.light_usage(self.full(), output_bytes=0, control_bytes=1000, log_bytes=r.LOG_BOUND,
                           filesystem_free_bytes=0, open_unlinked_bytes=100)
        self.assertFalse(got['gates']['free']); self.assertFalse(got['gates']['log'])

    def test_live_invalid_measurements_and_missing_fd_observation_refused(self):
        kwargs = dict(output_bytes=0, control_bytes=1000, log_bytes=0,
                      filesystem_free_bytes=100_000_000_000, open_unlinked_bytes=100)
        for key in kwargs:
            for value in (-1, True):
                row = dict(kwargs); row[key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    r.light_usage(self.full(), **row)
        kwargs.pop('open_unlinked_bytes')
        with self.assertRaises(TypeError): r.light_usage(self.full(), **kwargs)


class SourceAndOutputTests(unittest.TestCase):
    def test_fixed_ten_sources_and_four_process_dependencies(self):
        self.assertEqual(len(r.EXPECTED_NAMES), 10); self.assertEqual(len(r.PROCESS_NAMES), 4)
        self.assertIn('test_a1b2a3_prefix_execution_analysis.py', r.EXPECTED_NAMES)
        self.assertIn('test_a1b2a3_host_reaping.py', r.PROCESS_NAMES)

    def test_missing_source_refused_and_duplicates_count_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve(); folder = root/'sources'; folder.mkdir()
            paths = [folder/n for n in (*r.EXPECTED_NAMES, *r.PROCESS_NAMES)]
            for path in paths[:-1]: path.write_text('# fixture\n')
            with patch.object(r, 'ROOT', root), patch.object(r, 'FOLDER', folder):
                with self.assertRaises(ValueError): r.required_sources()
                paths[-1].write_text('# fixture\n')
                self.assertEqual(r.required_sources((paths[0], paths[0])), sorted(paths))

    def test_new_fortran_and_shell_sources_remain_refused(self):
        for suffix in ('.f', '.f90', '.sh'):
            with self.subTest(suffix=suffix),tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve(); folder = root/'sources'; folder.mkdir()
                for name in (*r.EXPECTED_NAMES, *r.PROCESS_NAMES): (folder/name).write_text('# fixture\n')
                new = folder/('unadmitted'+suffix); new.write_text('new input\n')
                with patch.object(r, 'ROOT', root),patch.object(r, 'FOLDER', folder),self.assertRaises(ValueError):
                    r.required_sources((new,))

    def test_undeclared_dynamic_source_refused_without_hiding_sys_modules(self):
        root = Path('/fixture'); path = root/'new.py'
        modules = {'new':SimpleNamespace(__file__=str(path)), 'stdlib':SimpleNamespace(__file__='/usr/lib/abc.py')}
        with patch.object(r, 'ROOT', root), patch.object(r, 'sys', SimpleNamespace(modules=modules)):
            with self.assertRaises(ValueError): r.validate_dynamic_sources({})
            r.validate_dynamic_sources({str(path):{}})
            self.assertEqual(set(modules), {'new', 'stdlib'})

    def test_output_phase_absent_then_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp).resolve()/'output'
            with patch.object(r, 'OUT', out):
                r.output_phase('before-output'); self.assertEqual(r.output_inventory(), {})
                with self.assertRaises(ValueError): r.output_phase('output-present')
                out.mkdir(); r.output_phase('output-present')
                with self.assertRaises(ValueError): r.output_phase('before-output')

    def test_output_nested_files_count_once_per_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp).resolve(); (out/'context').mkdir()
            (out/'context/input').write_bytes(b'1234'); (out/'log').write_bytes(b'1234')
            with patch.object(r, 'OUT', out): result = r.output_inventory()
            self.assertEqual(len(result), 2); self.assertEqual(sum(p['size_bytes'] for p in result.values()), 8)

    def test_output_symlinks_hardlinks_and_special_files_refused(self):
        for mode in ('symlink', 'hardlink', 'fifo'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp).resolve(); source = out/'source'; source.write_bytes(b'data')
                if mode == 'symlink': (out/'linked').symlink_to(source)
                elif mode == 'hardlink': os.link(source, out/'linked')
                else: os.mkfifo(out/'fifo')
                with patch.object(r, 'OUT', out), self.assertRaises(ValueError): r.output_inventory()


class FrozenBasisTests(unittest.TestCase):
    def fixtures(self):
        pin = lambda path, sha: dict(path=str(path), size_bytes=1, sha256=sha)
        pp, hp = pin(r.PLAN, r.PLAN_SHA), pin(r.HOST_REPORT, r.HOST_SHA)
        ap = pin(r.CONTROL/'RESOURCE_AUTHORIZATION.json.gz', 'a'*64)
        caps = dict(fresh_bytes=r.CAPS['fresh_cap_bytes'], source_bytes=r.CAPS['source_cap_bytes'])
        sources = {str(r.FOLDER/('old_%03d.py'%n)):pin(r.FOLDER/('old_%03d.py'%n), 'b'*64) for n in range(117)}
        extra = dict(list(sources.items())[-6:])
        plan = dict(schema='SPOT_PREFIX_CONTROL_READONLY_PLAN_V1', kind='READONLY_HOST',
            limits=dict(r.LIMITS), proposed_caps=caps, future_output=str(r.OUT), authorization_pin=ap,
            evidence=dict(source_pins=extra))
        host = dict(status='PASS_READONLY_HOST_ADMISSION', read_only_host_admitted=True,
            authorization_checked=True, execution_admitted=False, transport_authorized=False,
            transport_started=False, plan_pin=pp, resource_report=dict(
                inherited_resource_report=dict(source_pins=sources), root_paths=list(range(182)),
                extra_source_pins=extra, proposed_caps=caps, proposal_blocks=[], proposal_gates={'fresh':True}))
        auth = dict(schema='SPOT_PREFIX_CONTROL_PLAN_RESOURCE_AUTHORIZATION_V1', scope=str(r.CONTROL),
                    approved_caps=caps, unchanged_limits=dict(r.LIMITS), transport_authorized=False)
        return {str(r.PLAN):(plan,pp), str(r.HOST_REPORT):(host,hp), ap['path']:(auth,ap)}

    def read_basis(self, fixture):
        with patch.object(r.prior.prior, 'read', side_effect=lambda p,c:fixture[str(p)]),\
             patch.object(r.prior.prior, 'verify') as verify:
            got = r.frozen_basis()
        self.assertEqual(verify.call_count, 117)
        return got

    def test_exact_basis_verifies_117_pins_without_old_plan_checker(self):
        got = self.read_basis(self.fixtures())
        self.assertEqual(len(got['root_paths']), 182); self.assertEqual(len(got['sources']), 117)

    def test_hash_cap_limits_transport_and_scope_mutations_refused(self):
        for mode in ('plan_sha', 'host_sha', 'caps', 'limit', 'transport', 'authorization', 'source', 'roots'):
            fixture = self.fixtures(); plan, pp = fixture[str(r.PLAN)]; host, hp = fixture[str(r.HOST_REPORT)]
            auth, _ = fixture[plan['authorization_pin']['path']]
            if mode == 'plan_sha': pp['sha256'] = 'x'*64
            elif mode == 'host_sha': hp['sha256'] = 'x'*64
            elif mode == 'caps': plan['proposed_caps']['source_bytes'] += 1
            elif mode == 'limit': plan['limits']['native_seconds'] = 21
            elif mode == 'transport': host['transport_authorized'] = True
            elif mode == 'authorization': auth['scope'] += '-other'
            elif mode == 'source': host['resource_report']['inherited_resource_report']['source_pins'].popitem()
            else: host['resource_report']['root_paths'].pop()
            with self.subTest(mode=mode), self.assertRaises(ValueError): self.read_basis(fixture)


class CompleteCollectorTests(unittest.TestCase):
    def collect_fixture(self, *, mutation=None, phase='before-output'):
        pin = lambda path, size=1:dict(path=str(path), size_bytes=size, sha256='a'*64)
        roots = ['/fixture/root%03d'%n for n in range(180)]
        def source_path(n):
            return r.FOLDER/('old_000.f' if n == 0 else 'old_001.sh' if n == 1 else 'old_%03d.py'%n)
        sources = {str(source_path(n)):pin(source_path(n)) for n in range(117)}
        old = dict(list(sources.items())[:111]); extra = {k:v for k,v in sources.items() if k not in old}
        for name in (*r.EXPECTED_NAMES, *r.PROCESS_NAMES):
            path = r.FOLDER/name; sources[str(path)] = pin(path); extra[str(path)] = pin(path)
        basis = dict(sources=dict(list(sources.items())[:117]), root_paths=r.prior.roots_with_new_scope(roots),
                     evidence_pins={})
        base = base_values()
        ledger = dict(root_paths=roots, source_pins=sources, old_source_pins=old, extra_source_pins=extra,
            forecast=base, inherited_resource_audit=dict(filesystem_free_bytes=100_000_000_000,
                                                       baseline_open_unlinked_bytes=111))
        controls = {str(r.CONTROL/'EXEC_TEST.json.gz'):pin(r.CONTROL/'EXEC_TEST.json.gz', 1000)}
        output = {} if phase == 'before-output' else {str(r.OUT/'context/input'):pin(r.OUT/'context/input', 4000)}
        fresh = extra; changed_control = controls
        if mutation == 'roots': basis['root_paths'] = basis['root_paths'][:-1]
        elif mutation == 'old_pin':
            key = next(iter(basis['sources'])); basis['sources'] = dict(basis['sources'])
            basis['sources'][key] = dict(basis['sources'][key], sha256='b'*64)
        elif mutation == 'missing_nonpython':
            sources.pop(str(source_path(0)))
        elif mutation == 'new_pin': fresh = dict(extra); fresh.popitem()
        elif mutation == 'control': changed_control = {}
        elif mutation == 'budget': base['projected_source_bytes'] = r.CAPS['source_cap_bytes']
        requested = sorted(Path(path) for path in sources if Path(path).suffix == '.py')
        with ExitStack() as stack:
            stack.enter_context(patch.object(r, 'frozen_basis', return_value=basis))
            stack.enter_context(patch.object(r, 'output_phase'))
            def required(paths):
                # The unmodified frozen PLAN's additional-source adapter only
                # accepts Python; inherited native/shell sources must stay in
                # its independently pinned 111-source branch.
                self.assertTrue(all(Path(p).suffix == '.py' for p in paths))
                return requested
            stack.enter_context(patch.object(r, 'required_sources', side_effect=required))
            stack.enter_context(patch.object(r, 'validate_dynamic_sources'))
            stack.enter_context(patch.object(r.prior.prior, 'owner_clock'))
            stack.enter_context(patch.object(r.prior.prior, 'verify'))
            full = stack.enter_context(patch.object(r.prior, 'extended_preparation_ledger', return_value=ledger))
            stack.enter_context(patch.object(r.prior, 'new_control_inventory', side_effect=[controls, changed_control]))
            stack.enter_context(patch.object(r, 'output_inventory', return_value=output))
            stack.enter_context(patch.object(r.prior, 'additional_sources', return_value=fresh))
            old_checker = stack.enter_context(patch.object(r.prior, 'collect'))
            result = r.collect_evidence(owner_started=123.5, phase=phase, extra_sources=iter(()))
            old_checker.assert_not_called()
            self.assertEqual(full.call_args.kwargs['owner_started'], 123.5)
            self.assertTrue(all(p.suffix == '.py' for p in full.call_args.kwargs['extra_sources']))
        return result

    def test_full_before_output_retains_roots_sources_and_separate_authorization(self):
        result = self.collect_fixture()
        self.assertEqual(len(result['root_paths']), 182)
        self.assertEqual(len(result['new_source_pins']), 131)
        self.assertEqual(result['budget_blocks'], [])
        self.assertEqual(result['baseline_open_unlinked_bytes'], 111)
        self.assertFalse(result['execution_admitted']); self.assertFalse(result['transport_authorized'])
        self.assertFalse(result['policy']['new_execution_authorization_verified'])
        self.assertTrue(result['policy']['inherited_readonly_plan_does_not_authorize_execution'])

    def test_output_present_reuses_original_envelope_with_initialized_context(self):
        absent = self.collect_fixture(); present = self.collect_fixture(phase='output-present')
        for key in ('projected_fresh_bytes', 'projected_source_bytes', 'projected_history_bytes'):
            self.assertEqual(absent['values'][key], present['values'][key])
        self.assertEqual(present['values']['future_output_bytes'], 4000)
        self.assertEqual(present['values']['new_output_remaining_bytes'], r.OUTPUT_BOUND-4000)

    def test_frozen_fortran_and_shell_keep_identity_and_charge_in_complete_union(self):
        result = self.collect_fixture()
        for name in ('old_000.f', 'old_001.sh'):
            path = str(r.FOLDER/name)
            self.assertIn(path, result['inherited_source_paths'])
            self.assertIn(path, result['new_source_pins'])
            self.assertEqual(result['new_source_pins'][path]['path'], path)
            self.assertEqual(result['new_source_pins'][path]['size_bytes'], 1)
        with self.assertRaises(ValueError): self.collect_fixture(mutation='missing_nonpython')

    def test_changed_scope_pins_or_live_control_refused(self):
        for mode in ('roots', 'old_pin', 'new_pin', 'control'):
            with self.subTest(mode=mode), self.assertRaises(ValueError): self.collect_fixture(mutation=mode)

    def test_budget_failure_reported_without_silent_cap_increase(self):
        result = self.collect_fixture(mutation='budget')
        self.assertEqual(result['budget_blocks'], ['source'])
        self.assertEqual(result['policy']['source_cap_bytes'], 100*2**20)
        self.assertFalse(result['execution_admitted'])


if __name__ == '__main__':
    unittest.main()
