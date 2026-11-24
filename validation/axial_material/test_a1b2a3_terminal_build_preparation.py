"""Pure terminal build admission tests; no native processes or filesystem fixtures."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import a1b2a3_terminal_build_preparation as m

REFUSAL = (RuntimeError, ValueError)


def sources():
    return {f'/source/{i}.py': dict(path=f'/source/{i}.py', size_bytes=10, sha256='a'*64)
            for i in range(282)}


def tool(end):
    return dict(calls=[dict(exit_code=0, output=json.dumps(end))])


def preparation():
    return dict(schema=m.PREPARATION_SCHEMA, status='PASS_PREPARATION_ONLY',
        operation='build', **m.common_fields(), source_pins=sources(),
        source_closure_sha256=m.digest(sources()), source_manifest_sha256='a'*64,
        tool_pins={name: {} for name in m.TOOL_ROLES},
        tool_aliases={name: '/tools/'+name for name in m.TOOL_ROLES},
        resource_report_pin={}, authorization_pin={}, owner_started=1., measured={},
        read_only_host_binding_pending=True, qualification_manifest_pin={}, qualification_pins={},
        implementation_backup={}, gc_qualification_pin={}, copy_qualification_pin={},
        installed_libraries_pin={}, historical_references={}, historical_qualifications_reused=True,
        no_new_cross_path_object_equivalence_claim=True)


def command(index, wanted):
    rc = wanted['returncode']; pid = 1000+index
    child = dict(pid=pid, owner_pid=999, state='REAPED', reaped=True,
        exit_status_observed=True, ownership_valid=False, raw_status=rc << 8,
        returncode=rc, events_dropped=0)
    cleanup = dict(schema='A1B2A3_HOST_REAPING_V1', cleanup_complete=True,
        exit_status_observed=True, deadline_exceeded=False, events_dropped=0,
        watcher=None, native=child, group_observations=dict(native=dict(state='ABSENT')))
    return dict(argv=list(wanted['argv']), cwd=wanted['cwd'],
        kind='compiler' if wanted['kind'] == 'compiler' else 'manufactured-group-kernel',
        pid=pid, launch_attempts=1, exit_status_observed=True, returncode=rc,
        raw_status=rc << 8, cleanup=cleanup, failure=None, elapsed_seconds=.1,
        wall_cap_seconds=20, cpu_cap_seconds=20, stdout_eof_observed=True,
        saved_stdout_exact_readback=True, stream_finalization_errors=[],
        stdout_evidence_error=None, raw_stdout_disk_bytes=0, stdout_bytes=10, stdout_sha256='e'*64)


def qualification(mode='native'):
    ids = list(m.fixture.CHECKS) if mode == 'native' else ['pure.complete']
    suite = dict(declared=ids, executed=ids[:], count=len(ids), failures=0, errors=0, skipped=0)
    rp = dict(path=str(m.proposal.C/'NATIVE_FIXTURE'/'RESULT.json.gz'), size_bytes=100, sha256='b'*64)
    compiler = dict(path='/fixture/compiler', size_bytes=20, sha256='c'*64)
    plan = m.fixture.expected_commands(m.proposal.C/'NATIVE_FIXTURE_WORK', compiler['path'])
    value = dict(schema='SPOT_TERMINAL_PREPARATION_VALIDATION_V1',
        status='PASS_TERMINAL_PREPARATION_'+mode.upper(), mode=mode, failure=None,
        source_pins=sources(), source_closure_sha256=m.digest(sources()),
        elapsed_seconds=1., limits=dict(m.proposal.LIMITS), sampled_tree_peak_bytes=2048,
        conservative_tree_peak_bytes=4096, production_build_started=False,
        transport_started=False, initialization_started=False, execution_admitted=False,
        compiler_started=mode == 'native', native_fixture_started=mode == 'native',
        tests=[suite], commands=[command(i, row) for i, row in enumerate(plan)] if mode == 'native' else [],
        observations=None, owner_pid=999, owner_started=100., fd_samples=18,
        reader_boundary_evidence=[], compiler_pin=compiler,
        source_registrations={str(m.proposal.C/'NATIVE_FIXTURE_WORK'/'fixture.f90'):
            dict(path=str(m.proposal.C/'NATIVE_FIXTURE_WORK'/'fixture.f90'), size_bytes=12, sha256='f'*64)},
        baseline_pin=dict(path=str(m.proposal.C/'BASIS_NATIVE_FIXTURE.json.gz'), size_bytes=10, sha256='d'*64))
    if mode == 'native':
        expected = [(tag, scenario, phase) for tag, scenario, _, _ in m.fixture.CASES
                    for phase in ('before', 'after')]
        value['reader_boundary_evidence'] = [dict(
            tag=tag, scenario=scenario, phase=phase, status='PASS_DETACHED_READER_BOUNDARY',
            owner_pid=999, owner_started=100., elapsed_seconds=(i+1)/100.,
            sampled_tree_peak_bytes=1024, conservative_tree_peak_bytes=2048,
            active_child=False, pending_child=False, fd_samples_before=i, fd_samples=i+1,
            open_unlinked_bytes=0, source_pool_peak_bytes=100, physical_pool_peak_bytes=200,
            resource_gates=dict.fromkeys(('control','free','fresh','history','log','output','source'), True))
            for i, (tag, scenario, phase) in enumerate(expected)]
        value['observations'] = dict(schema=m.fixture.SCHEMA, status=m.fixture.STATUS,
            tests=deepcopy(suite), commands=deepcopy(plan[:20]),
            generated_sources={'fixture.f90': dict(size_bytes=12, sha256='f'*64)},
            comparisons=dict(first_30_physical_bit_patterns_equal=True,
                first_30_original_streams_byte_equal=True, all_1800_by_370_field_elements_checked=True,
                all_370_terminal_group_oracles_verified=True, all_three_terminal_block_oracles_verified=True,
                disabled_complete_diagnostic_objects_equal=True),
            physics_qualified=False, native_transport_equivalence_verified=False,
            cases=[dict(tag=tag, scenario=scenario, argv=list(wanted['argv']), cwd=wanted['cwd'],
                        returncode=wanted['returncode'], stdout_bytes=10, stdout_sha256='e'*64)
                for (tag, scenario, _, _), wanted in zip(m.fixture.CASES, plan[20:29])],
            helper=dict(argv=list(plan[29]['argv']), cwd=plan[29]['cwd'], returncode=0,
                rows=8, rejections=2, stdout_bytes=10, stdout_sha256='e'*64, direct_signed_bits_verified=True,
                nonfinite_input_rejected=True, nonfinite_result_rejected=True,
                native_transport_equivalence_verified=False))
    end = dict(status=value['status'], report_pin=rp, source_count=282, root_count=216,
        complete_root_count=221, source_closure_sha256=m.digest(sources()),
        baseline_pin=deepcopy(value['baseline_pin']), failure=None,
        compiler_started=value['compiler_started'], native_fixture_started=value['native_fixture_started'],
        transport_started=False, execution_admitted=False,
        budget=dict(elapsed_seconds=2., peak_rss_bytes=8192, host_seconds=300,
                    rss_bytes=512*m.MIB, threads=1))
    return value, tool(end), rp


class TerminalPreparationContractTests(unittest.TestCase):
    def test_authorization_exact_caps_four_build_six_resource_roles(self):
        value = m.authorization_template('Approved terminal native/build/read-only scope')
        self.assertEqual(value['resource_caps'], dict(fresh_bytes=67*2**27, source_bytes=518*2**20))
        self.assertEqual(set(value['paths']), {'export', 'build', 'candidate', 'control'})
        self.assertEqual(set(value['resource_paths']), set(value['paths']) | {'backup', 'native'})
        self.assertEqual(value['control'], 'first-forward-prefix-active-terminal80')
        self.assertEqual(value['limits'], dict(m.LIMITS))
        for name in ('transport_authorized', 'initialization_authorized', 'execution_admitted'):
            self.assertIs(value[name], False)
        for field, replacement in (('control', 'first-forward-prefix-active-gate60'),
            ('transport_authorized', True), ('allowed_operations', ['transport']),
            ('user_statement', ''), ('schema', 'SPOT_PREFIX_FORWARD_GATE_PREPARATION_AUTHORIZATION_V1')):
            bad = deepcopy(value); bad[field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_authorization(bad)
        for cap in ('fresh_bytes', 'source_bytes'):
            for delta in (-1, 1):
                bad = deepcopy(value); bad['resource_caps'][cap] += delta
                with self.subTest(cap=cap, delta=delta), self.assertRaises(REFUSAL):
                    m.validate_authorization(bad)
        bad = deepcopy(value); bad['extra'] = True
        with self.assertRaises(REFUSAL): m.validate_authorization(bad)

    def test_each_native_backup_role_and_original_limit_is_required(self):
        value = m.authorization_template('Explicit scope')
        for role in value['resource_paths']:
            bad = deepcopy(value); del bad['resource_paths'][role]
            with self.subTest(role=role), self.assertRaises(REFUSAL): m.validate_authorization(bad)
        for field, replacement in (('host_seconds', 301), ('rss_bytes', 513*2**20),
            ('threads', 2), ('compilation_jobs', 2), ('future_attempts_authorized', 1)):
            bad = deepcopy(value); bad['limits'][field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_authorization(bad)

    def test_launch_requires_original_clock_parent_and_exact_new_paths(self):
        pp = dict(path=str(m.operation_path('PREPARATION', 'build')), sha256='c'*64, size_bytes=20)
        value = dict(schema=m.LAUNCH_SCHEMA, operation='build', owner_started=12., owner_pid=123,
            preparation_pin=pp, limits=dict(m.LIMITS), paths=dict(m.PATHS), transport_started=False,
            environment=m.environment(), source_closure_sha256='d'*64)
        self.assertIs(m.validate_launch(value, operation='build', owner_started=12., owner_pid=123,
            preparation_pin=pp), value)
        for field, replacement in (('schema', 'SPOT_PREFIX_FORWARD_GATE_BUILD_LAUNCH_V1'),
            ('owner_pid', True), ('owner_started', 13.), ('transport_started', True),
            ('paths', m.RESOURCE_PATHS), ('preparation_pin', dict(pp, sha256='0'*64))):
            bad = deepcopy(value); bad[field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL):
                m.validate_launch(bad, operation='build', owner_started=12., owner_pid=123, preparation_pin=pp)

    def test_actual_terminal_rejects_running_boolean_exit_extra_json_and_wrong_pin(self):
        rp = dict(path='/report', sha256='a'*64, size_bytes=1)
        value = tool(dict(status='PASS', report_pin=rp))
        self.assertEqual(m.strict_terminal(value, rp, 'PASS')['status'], 'PASS')
        output = value['calls'][0]['output']
        for bad in (dict(calls=[dict(exit_code=False, output=output)]),
            dict(calls=[dict(exit_code=0, session_id=1, output=output)]),
            dict(calls=[dict(exit_code=0, output='{}\n'+output)]),
            dict(calls=[dict(exit_code=1, output=output)]),
            tool(dict(status='PASS', report_pin=dict(rp, sha256='0'*64)))):
            with self.assertRaises(REFUSAL): m.strict_terminal(bad, rp, 'PASS')


class TerminalPreparationShapeTests(unittest.TestCase):
    def test_exact_282_sources_and_four_worker_envelopes(self):
        value = preparation()
        self.assertIs(m.validate_preparation_shape(value), value)
        mutations = (lambda v: v['source_pins'].pop(next(iter(v['source_pins']))),
            lambda v: v['source_pins']['/source/0.py'].update(path='/wrong'),
            lambda v: v['source_envelopes'].update(backup=4*m.MIB),
            lambda v: v.update(read_only_host_binding_pending=False),
            lambda v: v.update(schema='SPOT_PREFIX_FORWARD_GATE_PREPARATION_V1'),
            lambda v: v.update(extra=True), lambda v: v['tool_pins'].pop('fc'),
            lambda v: v.update(owner_started=float('nan')))
        for mutate in mutations:
            bad = deepcopy(value); mutate(bad)
            with self.assertRaises(REFUSAL): m.validate_preparation_shape(bad)
        for count in (267, 273, 278, 281, 283):
            bad = deepcopy(value)
            bad['source_pins'] = {f'/source/{i}.py': dict(path=f'/source/{i}.py') for i in range(count)}
            bad['source_closure_sha256'] = m.digest(bad['source_pins'])
            with self.subTest(count=count), self.assertRaises(REFUSAL): m.validate_preparation_shape(bad)

    def test_all_215_retained_and_six_new_roots_must_be_disjoint(self):
        roots = [f'/fixture-retained/r{i}' for i in range(215)]
        complete = m.complete_roots(roots)
        self.assertEqual(complete[:215], roots)
        self.assertEqual(len(complete), 221)
        self.assertEqual(set(complete[215:]), set(m.RESOURCE_PATHS.values()))
        for bad in (roots[:-1], roots[:-1]+[roots[0]], roots[:-1]+[roots[0]+'/nested']):
            with self.assertRaises(REFUSAL): m.complete_roots(bad)
        with patch.object(m, 'RESOURCE_PATHS', dict(m.RESOURCE_PATHS, native=roots[0]+'/native')):
            with self.assertRaises(REFUSAL): m.complete_roots(roots)


class TerminalQualificationTests(unittest.TestCase):
    def validate(self, value, terminal, rp):
        with patch.object(m, 'validate_bound_tools', return_value={}), \
             patch.object(m, 'verify_command_output', return_value={}), \
             patch.object(m.proposal, 'successful_products', return_value={}), \
             patch.object(m, 'expected_pure_ids', return_value=['pure.complete']):
            return m.validate_validation_report(value, terminal, rp, sources(), value['mode'])

    def test_complete_pure_and_nine_case_native_shapes_pass(self):
        for mode in ('pure', 'native'):
            value, terminal, rp = qualification(mode)
            self.assertIs(self.validate(value, terminal, rp), value)
        value, _, _ = qualification()
        self.assertEqual(len(value['commands']), 30)
        self.assertEqual(value['commands'][28]['returncode'], 17)
        self.assertEqual(value['commands'][29]['returncode'], 0)
        self.assertEqual(len(value['reader_boundary_evidence']), 18)
        self.assertEqual(value['tests'][0]['count'], 25)

    def test_each_of_ten_noncompiler_commands_requires_exact_exit_raw_and_cleanup(self):
        for index in range(20, 30):
            for defect in ('returncode', 'raw_status', 'cleanup'):
                value, terminal, rp = qualification(); row = value['commands'][index]
                if defect == 'returncode': row['returncode'] = 0 if index == 28 else 17
                elif defect == 'raw_status': row['raw_status'] = 0 if index == 28 else 17 << 8
                else: row['cleanup']['cleanup_complete'] = False
                with self.subTest(index=index, defect=defect), self.assertRaises(REFUSAL):
                    self.validate(value, terminal, rp)

    def test_successful_capture_refusal_or_failed_helper_cannot_be_qualified(self):
        for index, replacement in ((28, 0), (29, 17)):
            value, terminal, rp = qualification(); row = value['commands'][index]
            row.update(returncode=replacement, raw_status=replacement << 8)
            row['cleanup']['native'].update(returncode=replacement, raw_status=replacement << 8)
            with self.subTest(index=index), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_command_argv_cwd_role_order_and_complete_count_are_fixed(self):
        mutations = (lambda v: v['commands'].pop(),
            lambda v: v['commands'].reverse(),
            lambda v: v['commands'][0]['argv'].append('-ffast-math'),
            lambda v: v['commands'][20]['argv'].append('retry'),
            lambda v: v['commands'][29].update(cwd='/unbudgeted'),
            lambda v: v['commands'][0].update(kind='manufactured-group-kernel'),
            lambda v: v['commands'][20].update(kind='compiler'))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_case_and_helper_summaries_cannot_swap_roles(self):
        mutations = (lambda v: v['observations']['cases'].pop(),
            lambda v: v['observations']['cases'].reverse(),
            lambda v: v['observations']['cases'][0].update(scenario='natural80'),
            lambda v: v['observations']['cases'][-1].update(returncode=0),
            lambda v: v['observations']['helper']['argv'].append('wrong'),
            lambda v: v['observations']['helper'].update(cwd='/wrong'))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_generated_source_manifest_matches_registered_original_bytes(self):
        for defect in ('missing', 'extra', 'bytes', 'path'):
            value, terminal, rp = qualification()
            if defect == 'missing': value['observations']['generated_sources'].clear()
            elif defect == 'extra': value['observations']['generated_sources']['extra.f90'] = dict(size_bytes=1, sha256='0'*64)
            elif defect == 'bytes': value['observations']['generated_sources']['fixture.f90']['sha256'] = '0'*64
            else: next(iter(value['source_registrations'].values()))['path'] = '/wrong'
            with self.subTest(defect=defect), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_helper_signed_and_nonfinite_summary_matches_actual_stdout(self):
        for field, replacement in (('returncode', 17), ('rows', 7), ('rejections', 1),
            ('direct_signed_bits_verified', False), ('nonfinite_input_rejected', False),
            ('nonfinite_result_rejected', False), ('native_transport_equivalence_verified', True),
            ('stdout_bytes', 11), ('stdout_sha256', '0'*64)):
            value, terminal, rp = qualification(); value['observations']['helper'][field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_all_rows_blocks_disabled_objects_and_no_physics_claim_are_required(self):
        value, _, _ = qualification()
        for name in value['observations']['comparisons']:
            value, terminal, rp = qualification(); value['observations']['comparisons'][name] = False
            with self.subTest(name=name), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)
        for name in ('physics_qualified', 'native_transport_equivalence_verified'):
            value, terminal, rp = qualification(); value['observations'][name] = True
            with self.subTest(name=name), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)
        for name in ('production_build_started', 'transport_started', 'initialization_started', 'execution_admitted'):
            value, terminal, rp = qualification(); value[name] = True
            with self.subTest(name=name), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_full_suite_cannot_shrink_skip_duplicate_or_run_in_pure_mode(self):
        mutations = (lambda v: v['tests'][0].update(skipped=1),
            lambda v: v['tests'][0]['executed'].pop(),
            lambda v: v['tests'][0]['declared'].append('unexpected'),
            lambda v: v['source_pins'].pop(next(iter(v['source_pins']))))
        for mode in ('pure', 'native'):
            for mutate in mutations:
                value, terminal, rp = qualification(mode); mutate(value)
                with self.subTest(mode=mode), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)
        native, _, _ = qualification()
        for changes in (dict(compiler_started=True), dict(commands=native['commands']),
                        dict(reader_boundary_evidence=native['reader_boundary_evidence'])):
            value, terminal, rp = qualification('pure'); value.update(changes)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_reader_boundaries_must_be_all_eighteen_in_order_same_owner(self):
        mutations = (lambda v: v['reader_boundary_evidence'].pop(),
            lambda v: v['reader_boundary_evidence'].reverse(),
            lambda v: v['reader_boundary_evidence'][0].update(scenario='other'),
            lambda v: v['reader_boundary_evidence'][0].update(owner_pid=998),
            lambda v: v['reader_boundary_evidence'][0].update(owner_started=101.),
            lambda v: v.update(owner_pid=998))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_reader_boundaries_refresh_full_fd_resources_and_original_clock_rss(self):
        mutations = (lambda r: r.update(fd_samples=0), lambda r: r.update(fd_samples=19),
            lambda r: r.update(active_child=True), lambda r: r.update(pending_child=True),
            lambda r: r['resource_gates'].update(source=False), lambda r: r['resource_gates'].pop('history'),
            lambda r: r.update(source_pool_peak_bytes=m.proposal.SOURCE_POOL_BYTES),
            lambda r: r.update(physical_pool_peak_bytes=m.proposal.PHYSICAL_POOL_BYTES),
            lambda r: r.update(status='STOPPED_DETACHED_READER_BOUNDARY'),
            lambda r: r.update(elapsed_seconds=290.), lambda r: r.update(elapsed_seconds=2.),
            lambda r: r.update(sampled_tree_peak_bytes=3000, conservative_tree_peak_bytes=2048),
            lambda r: r.update(conservative_tree_peak_bytes=5000))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value['reader_boundary_evidence'][0])
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_every_command_preserves_wall_cpu_stdout_and_finalization_limits(self):
        for field, replacement in (('elapsed_seconds', 20.), ('launch_attempts', 2),
            ('stdout_eof_observed', False), ('saved_stdout_exact_readback', False),
            ('stream_finalization_errors', ['close']), ('stdout_evidence_error', 'error'),
            ('raw_stdout_disk_bytes', 1), ('wall_cap_seconds', 21), ('cpu_cap_seconds', 21)):
            value, terminal, rp = qualification(); value['commands'][0][field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_actual_terminal_covers_counts_baseline_and_final_time_memory(self):
        for field, replacement in (('source_count', 278), ('root_count', 215),
            ('complete_root_count', 220), ('compiler_started', False),
            ('source_closure_sha256', '0'*64), ('baseline_pin', {}), ('transport_started', True)):
            value, terminal, rp = qualification(); end = json.loads(terminal['calls'][0]['output'])
            end[field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL): self.validate(value, tool(end), rp)
        for field, replacement in (('elapsed_seconds', .5), ('peak_rss_bytes', 2048), ('host_seconds', 301)):
            value, terminal, rp = qualification(); end = json.loads(terminal['calls'][0]['output'])
            end['budget'][field] = replacement
            with self.subTest(field=field), self.assertRaises(REFUSAL): self.validate(value, tool(end), rp)

    def test_raw_wait_requires_independent_reaping_and_absent_group(self):
        value, _, _ = qualification()
        self.assertEqual(m.validate_native_cleanup(value['commands'][0]), 999)
        self.assertEqual(m.validate_native_cleanup(value['commands'][28]), 999)
        mutations = (lambda c: c.update(raw_status=True), lambda c: c.update(raw_status=9),
            lambda c: c['cleanup']['native'].update(ownership_valid=True),
            lambda c: c['cleanup']['native'].update(reaped=False),
            lambda c: c['cleanup']['native'].update(state='RUNNING'),
            lambda c: c['cleanup']['native'].update(raw_status=256),
            lambda c: c['cleanup'].update(events_dropped=True),
            lambda c: c['cleanup']['group_observations']['native'].update(state='PRESENT'))
        for mutate in mutations:
            bad = deepcopy(value['commands'][0]); mutate(bad)
            with self.assertRaises(REFUSAL): m.validate_native_cleanup(bad)
        value, terminal, rp = qualification()
        value['commands'][-1]['cleanup']['native']['owner_pid'] = 998
        with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)


if __name__ == '__main__': unittest.main()
