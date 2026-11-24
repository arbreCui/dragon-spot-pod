"""Pure future-build contract tests; no real build roots or native children."""
from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import a1b2a3_gate_build_preparation as m

WORK_DIRECTORY = None
REFUSAL = (RuntimeError, ValueError)


def sources():
    return {'/source/'+str(i)+'.py': dict(path='/source/'+str(i)+'.py',
        size_bytes=10, sha256='a'*64) for i in range(243)}


def tool(end):
    return dict(calls=[dict(exit_code=0, output=json.dumps(end))])


def command(index=0):
    rc = 17 if index == 22 else 0
    pid = 1000+index
    child = dict(pid=pid, owner_pid=999, state='REAPED', reaped=True,
        exit_status_observed=True, ownership_valid=False, raw_status=rc << 8,
        returncode=rc, events_dropped=0)
    cleanup = dict(schema='A1B2A3_HOST_REAPING_V1', cleanup_complete=True,
        exit_status_observed=True, deadline_exceeded=False, events_dropped=0,
        watcher=None, native=child, group_observations=dict(native=dict(state='ABSENT')))
    return dict(kind='compiler' if index < 16 else 'manufactured-group-kernel',
        pid=pid, launch_attempts=1, exit_status_observed=True, returncode=rc,
        raw_status=rc << 8, cleanup=cleanup, failure=None, elapsed_seconds=.1,
        wall_cap_seconds=20, cpu_cap_seconds=20, stdout_eof_observed=True,
        saved_stdout_exact_readback=True, stream_finalization_errors=[],
        stdout_evidence_error=None, raw_stdout_disk_bytes=0)


def qualification(mode='native'):
    ids = list(m.fixture.CHECKS) if mode == 'native' else ['pure.complete']
    row = dict(declared=ids, executed=ids[:], count=len(ids), failures=0, errors=0, skipped=0)
    value = dict(schema='SPOT_GATE_PREPARATION_VALIDATION_V1',
        status='PASS_GATE_PREPARATION_'+mode.upper(), mode=mode, failure=None,
        source_pins=sources(), source_closure_sha256=m.digest(sources()),
        elapsed_seconds=1., limits=dict(m.proposal.LIMITS), sampled_tree_peak_bytes=2048,
        conservative_tree_peak_bytes=4096, production_build_started=False,
        transport_started=False, initialization_started=False, execution_admitted=False,
        compiler_started=mode == 'native', native_fixture_started=mode == 'native',
        tests=[row], commands=[command(i) for i in range(23)] if mode == 'native' else [],
        observations=None, owner_pid=999, owner_started=100., fd_samples=14,
        reader_boundary_evidence=[])
    if mode == 'native':
        value['reader_boundary_evidence'] = [dict(
            tag=tag, scenario=scenario, phase=phase, status='PASS_DETACHED_READER_BOUNDARY',
            owner_pid=999, owner_started=100., elapsed_seconds=(i+1)/100.,
            sampled_tree_peak_bytes=1024, conservative_tree_peak_bytes=2048,
            active_child=False, pending_child=False, fd_samples_before=i, fd_samples=i+1,
            open_unlinked_bytes=0, source_pool_peak_bytes=100, physical_pool_peak_bytes=200,
            resource_gates=dict.fromkeys(('control','free','fresh','history','log','output','source'), True))
            for i, (tag, scenario, phase) in enumerate(
                (tag, scenario, phase) for tag, scenario, _, _ in m.fixture.CASES
                for phase in ('before', 'after'))]
        value['observations'] = dict(schema=m.fixture.SCHEMA, status=m.fixture.STATUS,
            tests=deepcopy(row), comparisons=dict(first_30_physical_bit_patterns_equal=True,
                first_30_original_streams_byte_equal=True, all_1800_by_370_field_elements_checked=True),
            physics_qualified=False, native_transport_equivalence_verified=False,
            cases=[dict(tag=tag, scenario=scenario, returncode=17 if reason == 'refusal' else 0)
                   for tag, scenario, count, reason in m.fixture.CASES])
    rp = dict(path=str(m.proposal.C/'qualification.json.gz'), size_bytes=100, sha256='b'*64)
    end = dict(status=value['status'], report_pin=rp, source_count=243, root_count=205,
        compiler_started=value['compiler_started'], native_fixture_started=value['native_fixture_started'],
        transport_started=False, budget=dict(elapsed_seconds=2., peak_rss_bytes=8192,
            host_seconds=300, rss_bytes=512*m.MIB, threads=1))
    return value, tool(end), rp


class PreparationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads(gzip.decompress(m.proposal.previous.ANCHOR.read_bytes()))['full_resources']

    def test_authorization_exact_caps_scope_and_no_transport(self):
        auth = m.authorization_template('Future test authorization value only')
        self.assertEqual(auth['resource_caps'], dict(fresh_bytes=15*2**29, source_bytes=424*m.MIB))
        self.assertEqual(set(auth['paths']), {'export', 'build', 'candidate', 'control'})
        self.assertEqual(set(auth['resource_paths']), set(auth['paths']) | {'backup'})
        for key in ('transport_authorized', 'initialization_authorized', 'execution_admitted'):
            self.assertIs(auth[key], False)
        for field, value in (('scope', str(m.proposal.C)), ('control', 'first-forward-prefix-active-loop'),
                             ('transport_authorized', True), ('allowed_operations', ['transport'])):
            bad = deepcopy(auth); bad[field] = value
            with self.subTest(field=field), self.assertRaises(REFUSAL): m.validate_authorization(bad)
        for cap in ('fresh_bytes', 'source_bytes'):
            bad = deepcopy(auth); bad['resource_caps'][cap] -= 1
            with self.subTest(cap=cap), self.assertRaises(REFUSAL): m.validate_authorization(bad)
        bad = deepcopy(auth); bad['extra'] = True
        with self.assertRaises(REFUSAL): m.validate_authorization(bad)

    def test_complete_205_plus_five_roots_and_overlap_refused(self):
        roots = self.base['root_paths']
        complete = m.complete_roots(roots)
        self.assertEqual(complete[:205], roots)
        self.assertEqual(len(complete), 210)
        self.assertEqual(set(complete[205:]), set(m.RESOURCE_PATHS.values()))
        for bad in (roots[:-1], roots[:-1]+[roots[0]], roots[:-1]+[roots[0]+'/nested']):
            with self.assertRaises(REFUSAL): m.complete_roots(bad)
        with patch.object(m, 'RESOURCE_PATHS', dict(m.RESOURCE_PATHS, backup=roots[0]+'/backup')):
            with self.assertRaises(REFUSAL): m.complete_roots(roots)

    def test_full_budget_preserves_both_pools_and_all_source_caps(self):
        base = dict(full_report=deepcopy(self.base), current_free_bytes=self.base['filesystem_free_bytes'],
                    current_open_unlinked_bytes=self.base['baseline_open_unlinked_bytes'])
        value = m.project_budget(base, m.zero_usage())
        for field, mib in zip(m.proposal.FIELDS, (743, 81, 1383, -1383)):
            self.assertEqual(value[field], self.base['values'][field]+mib*m.MIB)
        self.assertEqual(value['root_count'], 210)
        self.assertEqual(value['source_envelope_bytes'], sum(m.SOURCE_ALL.values()))
        self.assertTrue(all(value['gates'].values()))
        self.assertEqual(m.CAPS['source_bytes']-value[m.proposal.FIELDS[1]], 374)
        self.assertTrue(value['all_existing_reserves_retained'])
        self.assertFalse(value['old_output_reserves_reused'])

    def test_materialized_new_roles_only_credit_free_and_fd_is_charged(self):
        base = dict(full_report=deepcopy(self.base), current_free_bytes=self.base['filesystem_free_bytes'],
                    current_open_unlinked_bytes=self.base['baseline_open_unlinked_bytes'])
        before = m.project_budget(base, m.zero_usage())
        usage = m.zero_usage(); usage['backup'] = dict(bytes=100, source_bytes=100, files=1)
        base['current_free_bytes'] -= 100
        after = m.project_budget(base, usage)
        self.assertEqual([after[f] for f in m.proposal.FIELDS], [before[f] for f in m.proposal.FIELDS])
        base['current_open_unlinked_bytes'] += 77
        changed = m.project_budget(base, usage)
        self.assertEqual(changed[m.proposal.FIELDS[0]], before[m.proposal.FIELDS[0]]+77)
        self.assertEqual(changed['directory_remaining_bytes'], before['directory_remaining_bytes']-100)

    def test_every_role_and_source_envelope_is_mandatory(self):
        for role in m.RESOURCE_PATHS:
            bad = m.zero_usage(); del bad[role]
            with self.subTest(role=role), self.assertRaises(REFUSAL): m.validate_usage(bad)
            for field, ceiling in (('bytes', m.PHYSICAL_ALL[role]), ('source_bytes', m.SOURCE_ALL[role])):
                bad = m.zero_usage(); bad[role][field] = ceiling+1
                if field == 'source_bytes': bad[role]['bytes'] = ceiling+1
                with self.subTest(role=role, field=field), self.assertRaises(REFUSAL): m.validate_usage(bad)

    def test_launch_binds_new_schema_owner_paths_and_preparation(self):
        pp = dict(path=str(m.operation_path('PREPARATION', 'build')), sha256='c'*64, size_bytes=20)
        value = dict(schema=m.LAUNCH_SCHEMA, operation='build', owner_started=12., owner_pid=123,
            preparation_pin=pp, limits=dict(m.LIMITS), paths=dict(m.PATHS), transport_started=False,
            environment=m.environment(), source_closure_sha256='d'*64)
        self.assertEqual(m.validate_launch(value, operation='build', owner_started=12., owner_pid=123,
                                          preparation_pin=pp), value)
        for field, other in (('schema', m.historical.LAUNCH_SCHEMA), ('owner_pid', True),
                             ('owner_started', 13.), ('transport_started', True), ('paths', m.RESOURCE_PATHS)):
            bad = deepcopy(value); bad[field] = other
            with self.subTest(field=field), self.assertRaises(REFUSAL):
                m.validate_launch(bad, operation='build', owner_started=12., owner_pid=123, preparation_pin=pp)

    def test_preparation_shape_requires_exact_243_sources_and_four_worker_roles(self):
        value = dict(schema=m.PREPARATION_SCHEMA, status='PASS_PREPARATION_ONLY',
            operation='build', **m.common_fields(), source_pins=sources(),
            source_closure_sha256=m.digest(sources()), source_manifest_sha256='a'*64,
            tool_pins={name: {} for name in m.TOOL_ROLES},
            tool_aliases={name: '/tools/'+name for name in m.TOOL_ROLES},
            resource_report_pin={}, authorization_pin={}, owner_started=1., measured={},
            read_only_host_binding_pending=True, qualification_manifest_pin={}, qualification_pins={},
            implementation_backup={}, gc_qualification_pin={}, copy_qualification_pin={},
            installed_libraries_pin={}, historical_references={}, historical_qualifications_reused=True,
            no_new_cross_path_object_equivalence_claim=True)
        self.assertIs(m.validate_preparation_shape(value), value)
        for mutate in (lambda v: v['source_pins'].pop(next(iter(v['source_pins']))),
                       lambda v: v['source_envelopes'].update(backup=4*m.MIB),
                       lambda v: v.update(read_only_host_binding_pending=False),
                       lambda v: v.update(schema=m.historical.PREPARATION_SCHEMA),
                       lambda v: v.update(extra='old field')):
            bad = deepcopy(value); mutate(bad)
            with self.assertRaises(REFUSAL): m.validate_preparation_shape(bad)

    def test_strict_terminal_rejects_running_boolean_exit_and_extra_json(self):
        rp = dict(path='/report', sha256='a'*64, size_bytes=1)
        good = tool(dict(status='PASS', report_pin=rp))
        self.assertEqual(m.strict_terminal(good, rp, 'PASS')['status'], 'PASS')
        for bad in (dict(calls=[dict(exit_code=False, output=good['calls'][0]['output'])]),
                    dict(calls=[dict(exit_code=0, session_id=1, output=good['calls'][0]['output'])]),
                    dict(calls=[dict(exit_code=0, output='{}\n'+good['calls'][0]['output'])]),
                    dict(calls=[dict(exit_code=1, output=good['calls'][0]['output'])])):
            with self.assertRaises(REFUSAL): m.strict_terminal(bad, rp, 'PASS')

    def test_clean_report_real_226_shape_matches_historical_budget(self):
        full = deepcopy(self.base)
        rp = dict(path=str(m.C/'CLEAN_205_RESOURCES.json.gz'), sha256='a'*64, size_bytes=20)
        budget = deepcopy(full['budget']); budget['elapsed_seconds'] += .1
        end = dict(status=m.CLEAN_STATUS, report_pin=rp, owner_started=full['owner_started'],
            source_count=226, root_count=205, compiler_started=False, transport_started=False,
            execution_admitted=False, budget=budget)
        self.assertEqual(m.validate_clean_audit(full, rp, tool(end), full['owner_started']), end)
        for field, other in (('source_count', 243), ('root_count', 204), ('owner_started', -1)):
            bad = deepcopy(end); bad[field] = other
            with self.assertRaises(REFUSAL):
                m.validate_clean_audit(full, rp, tool(bad), full['owner_started'])


class QualificationTests(unittest.TestCase):
    def test_reader_boundaries_require_complete_order_and_same_owner(self):
        mutations = (lambda v: v['reader_boundary_evidence'].pop(),
            lambda v: v['reader_boundary_evidence'].reverse(),
            lambda v: v['reader_boundary_evidence'][0].update(scenario='other'),
            lambda v: v['reader_boundary_evidence'][0].update(owner_pid=998),
            lambda v: v['reader_boundary_evidence'][0].update(owner_started=101.),
            lambda v: v.update(owner_pid=998))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_reader_boundaries_require_actual_fd_refresh_and_passing_full_gates(self):
        mutations = (lambda r: r.update(fd_samples=0),
            lambda r: r.update(fd_samples=15), lambda r: r.update(active_child=True),
            lambda r: r.update(pending_child=True), lambda r: r['resource_gates'].update(source=False),
            lambda r: r['resource_gates'].pop('history'),
            lambda r: r.update(source_pool_peak_bytes=m.proposal.SOURCE_POOL_BYTES),
            lambda r: r.update(physical_pool_peak_bytes=m.proposal.PHYSICAL_POOL_BYTES),
            lambda r: r.update(status='STOPPED_DETACHED_READER_BOUNDARY'))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value['reader_boundary_evidence'][0])
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_reader_boundaries_cannot_extend_work_time_or_hide_rss_peak(self):
        for update in ({'elapsed_seconds': 290.}, {'elapsed_seconds': 2.},
                       {'sampled_tree_peak_bytes': 3000, 'conservative_tree_peak_bytes': 2048},
                       {'conservative_tree_peak_bytes': 5000}):
            value, terminal, rp = qualification(); value['reader_boundary_evidence'][0].update(update)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def validate(self, value, terminal, rp):
        with patch.object(m, 'validate_bound_tools', return_value={}), \
             patch.object(m, 'verify_command_output', return_value={}), \
             patch.object(m, 'expected_pure_ids', return_value=['pure.complete']):
            return m.validate_validation_report(value, terminal, rp, sources(), value['mode'])

    def test_real_owner_shapes_accept_complete_pure_and_native_reports(self):
        for mode in ('pure', 'native'):
            value, terminal, rp = qualification(mode)
            self.assertIs(self.validate(value, terminal, rp), value)

    def test_pure_suite_cannot_shrink_or_spawn_native(self):
        for mutate in (lambda v: v['tests'][0].update(declared=['other'], executed=['other']),
                       lambda v: v.update(commands=[command()]),
                       lambda v: v.update(compiler_started=True)):
            value, terminal, rp = qualification('pure'); mutate(value)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_native_case_command_and_source_closure_are_complete(self):
        mutations = (lambda v: v['commands'].pop(),
            lambda v: v['observations']['cases'].pop(),
            lambda v: v['commands'][0].update(kind='manufactured-group-kernel'),
            lambda v: v['commands'][22].update(returncode=0),
            lambda v: v['observations']['cases'][0].update(scenario='other'),
            lambda v: v['source_pins'].pop(next(iter(v['source_pins']))),
            lambda v: v['observations'].update(physics_qualified=True))
        for mutate in mutations:
            value, terminal, rp = qualification(); mutate(value)
            with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_child_clock_stdout_and_finalization_failures_refuse_qualification(self):
        for field, other in (('elapsed_seconds', 20.), ('launch_attempts', 2),
                             ('stdout_eof_observed', False), ('saved_stdout_exact_readback', False),
                             ('stream_finalization_errors', ['close']), ('stdout_evidence_error', 'error'),
                             ('raw_stdout_disk_bytes', 1), ('wall_cap_seconds', 21), ('cpu_cap_seconds', 21)):
            value, terminal, rp = qualification(); value['commands'][0][field] = other
            with self.subTest(field=field), self.assertRaises(REFUSAL): self.validate(value, terminal, rp)

    def test_actual_terminal_must_cover_final_report_time_memory_and_counts(self):
        for field, other in (('source_count', 242), ('root_count', 204), ('compiler_started', False)):
            value, terminal, rp = qualification()
            end = json.loads(terminal['calls'][0]['output']); end[field] = other
            with self.assertRaises(REFUSAL): self.validate(value, tool(end), rp)
        for field, other in (('elapsed_seconds', .5), ('peak_rss_bytes', 2048), ('host_seconds', 301)):
            value, terminal, rp = qualification()
            end = json.loads(terminal['calls'][0]['output']); end['budget'][field] = other
            with self.assertRaises(REFUSAL): self.validate(value, tool(end), rp)

    def test_raw_wait_exit_reaping_and_absent_group_are_required(self):
        self.assertEqual(m.validate_native_cleanup(command()), 999)
        self.assertEqual(m.validate_native_cleanup(command(22)), 999)
        mutations = (lambda c: c.update(raw_status=True), lambda c: c.update(raw_status=9),
            lambda c: c.update(raw_status=17 << 8), lambda c: c['cleanup'].update(cleanup_complete=False),
            lambda c: c['cleanup']['native'].update(ownership_valid=True),
            lambda c: c['cleanup']['native'].update(reaped=False),
            lambda c: c['cleanup']['native'].update(state='RUNNING'),
            lambda c: c['cleanup']['native'].update(raw_status=256),
            lambda c: c['cleanup'].update(events_dropped=True),
            lambda c: c['cleanup']['group_observations']['native'].update(state='PRESENT'))
        for mutate in mutations:
            bad = command(); mutate(bad)
            with self.assertRaises(REFUSAL): m.validate_native_cleanup(bad)

    def test_different_native_owners_are_not_one_qualified_suite(self):
        value, terminal, rp = qualification()
        value['commands'][-1]['cleanup']['native']['owner_pid'] = 998
        with self.assertRaises(REFUSAL): self.validate(value, terminal, rp)


class SmallFilesystemTests(unittest.TestCase):
    def test_stdout_gzip_original_bytes_digest_and_owned_pin(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as name, patch.object(m.proposal, 'C', Path(name)):
            path = Path(name)/'stdout.gz'; raw = b'actual native stdout\n'
            path.write_bytes(gzip.compress(raw, mtime=0))
            row = dict(saved_stdout_pin=m.pin(path), stdout_bytes=len(raw),
                       stdout_sha256=hashlib.sha256(raw).hexdigest())
            self.assertEqual(m.verify_command_output(row), row['saved_stdout_pin'])
            for field, other in (('stdout_bytes', len(raw)+1), ('stdout_sha256', '0'*64)):
                bad = deepcopy(row); bad[field] = other
                with self.assertRaises(REFUSAL): m.verify_command_output(bad)
            path.write_bytes(gzip.compress(b'different bytes', mtime=0))
            with self.assertRaises(REFUSAL): m.verify_command_output(row)

    def test_retained_scanner_covers_all_roots_and_alias_targets(self):
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as name:
            roots = [str(Path(name)/('r'+str(i))) for i in range(205)]
            left, right = Path(roots[0]), Path(roots[1]); left.mkdir(); right.mkdir()
            target = right/'data'; target.write_bytes(b'abc')
            alias = left/'alias'; alias.symlink_to(target)
            result = m.scan_retained_roots(roots)
            self.assertEqual(len(result), 205)
            self.assertEqual(result[roots[0]]['bytes'], 0)
            self.assertEqual(result[roots[1]]['bytes'], 3)
            self.assertEqual(result[roots[2]], dict(state='ABSENT'))
            self.assertEqual(result[roots[0]]['symlinks']['alias']['target_path'], str(target))
            outside = Path(name)/'outside'; outside.write_bytes(b'x')
            alias.unlink(); alias.symlink_to(outside)
            with self.assertRaises(REFUSAL): m.scan_retained_roots(roots)
            alias.unlink(); os.link(target, left/'hardlink')
            with self.assertRaises(REFUSAL): m.scan_retained_roots(roots)


if __name__ == '__main__':
    unittest.main()
