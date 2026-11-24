"""No compiler, subprocess or generated program is launched by these tests."""
from contextlib import redirect_stdout
import copy
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import prefix_control_build_v3 as worker


class RecipeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.build = self.root/'output'
        self.tools = {name: str(self.root/'tools'/name) for name in (*worker.previous.TOOLS, 'python', 'ps')}
        self.manifest = {'sources': [dict(path='input/O%02d.f90'%i, destination='overlay/O%02d.f90'%i,
            role='dragon_overlay', object='O%02d.o'%i) for i in range(67)],
            'dragon_link_order': ['overlay/O%02d.o'%i for i in range(67)] +
                ['src/libDragon.a', 'Trivac/src/libTrivac.a', 'Utilib/src/libUtilib.a', 'Ganlib/src/libGanlib.a'],
            'summary': {'test_fixture': True}}
        self.order = [str(self.build/'source'/row['destination']) for row in reversed(self.manifest['sources'])]

    def all_jobs(self):
        jobs = worker.metadata_jobs(self.tools, self.build)
        jobs += worker.compilation_jobs(self.manifest, self.tools, self.build, self.order, sys.executable)
        for index in range(7):
            jobs.append(worker.dependency_job(self.tools, self.build, index))
            jobs += worker.closure_jobs(self.tools, self.build, index, self.dependencies(index))
        return jobs

    def dependencies(self, index):
        return str(self.build/'runtime'/worker.RUNTIME_ORDER[index])+':\n'+''.join(
            '\t/absolute/compiler/'+name+' (compatibility version 1.0.0, current version 1.0.0)\n'
            for name in worker.LIBRARIES)+'\t/usr/lib/libSystem.B.dylib (compatibility version 1)\n'

    def test_complete_117_job_projection_matches_executed_frozen_recipe_with_mock_tools(self):
        """Run the original Python recipe, replacing only tool execution with facts.

        Both recipe code paths really stage their fixture and parse dependencies;
        native binaries are neither compiled nor run. This catches order, flags,
        cwd, timeout, linking and rebinding drift in the new projection.
        """
        base = worker.frozen.load(worker.frozen.BASE_BUILDER, 'v3_recipe_equivalence_fixture')
        input_root = self.root/'input-root'
        input_root.mkdir()
        for row in self.manifest['sources']:
            source = input_root/row['path']
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text('! fixture\n')
            row['sha256'] = base.sha(source)
        dependency_script = input_root/'make_depend.py'
        dependency_script.write_text('def parse_file(name): return []\n'
            'def build_dep_graph(files): return ({}, {})\n'
            'def topo_sort(files, graph): return list(reversed(files))\n')
        self.manifest['sources'].append(dict(path='make_depend.py', destination='script/make_depend.py',
            role='build_script', sha256=base.sha(dependency_script)))
        manifest_path = input_root/'manifest.json'
        manifest_path.write_text(json.dumps(self.manifest))
        for alias in self.tools.values():
            path = Path(alias)
            path.parent.mkdir(exist_ok=True)
            path.write_text('fixture tool; never executed\n')
        libraries = self.root/'libraries'
        libraries.mkdir()
        for name in worker.LIBRARIES:
            (libraries/name).write_bytes(b'\xcf\xfa\xed\xfe'+b'fixture\n')
        captured = []
        outer = self
        class Commands:
            def __init__(self, output, env):
                self.output, self.env, self.rows = output, env, []
            def run(self, label, argv, cwd=None, timeout=120, data=None, expected=None):
                outer.assertIsNone(data)
                outer.assertIsNone(expected)
                raw = dict(label=label, original_recipe_argv=[str(x) for x in argv],
                    cwd=str(cwd or self.output), timeout_seconds=timeout)
                captured.append(raw)
                self.rows.append(dict(raw, returncode=0, timed_out=False))
                if label.startswith('link-'):
                    (outer.build/'runtime'/label.removeprefix('link-')).write_bytes(b'\xcf\xfa\xed\xfefixture')
                if label.startswith('locate-'):
                    return str(libraries/label.removeprefix('locate-'))+'\n'
                if label.startswith('dependencies-'):
                    index = [Path(name).name for name in worker.RUNTIME_ORDER].index(label.removeprefix('dependencies-'))
                    return outer.dependencies(index)
                if label.startswith('fc-') and not label.endswith('version'):
                    return outer.tools['fc']+'\n'
                if label == 'sdk-path':
                    return str(outer.root/'sdk')+'\n'
                return 'fixture metadata\n'
        base.ROOT, base.MANIFEST = input_root, manifest_path
        base.Commands = Commands
        base.check_sources = lambda: self.manifest
        base.executable = lambda value, search_path=None: Path(self.tools.get(str(value), str(value)))
        base.shutil = SimpleNamespace(which=lambda *a, **kw: None, copyfile=shutil.copyfile)
        base.platform = SimpleNamespace(system=lambda: 'Darwin', machine=lambda: 'arm64')
        with redirect_stdout(io.StringIO()):
            status = base.build(SimpleNamespace(output=str(self.build), fc=self.tools['fc'],
                cc=self.tools['cc'], cpp=self.tools['cpp'], jobs=1))
        self.assertEqual(status, 0)
        generated = self.all_jobs()
        self.assertEqual(len(captured), 117)
        self.assertEqual(len(generated), 117)
        self.assertEqual(captured, [{key: row[key] for key in
            ('label', 'original_recipe_argv', 'cwd', 'timeout_seconds')} for row in generated])
        for row in generated:
            self.assertEqual(row['argv'], worker.previous.tighter_compiler_argv(row['label'], row['original_recipe_argv']))

    def test_counts_and_base_jobs_remain_serial(self):
        jobs = self.all_jobs()
        self.assertEqual(len(jobs), 117)
        self.assertEqual(len({job['label'] for job in jobs}), 117)
        for row in jobs[9:13]:
            self.assertIn('-j1', row['argv'])
            self.assertEqual(row['timeout_seconds'], 900)

    def test_compiler_gc_zero_and_original_optimization(self):
        for row in self.all_jobs():
            if row['label'].startswith('base-'):
                self.assertIn('opt=-O2 -ffp-contract=off -fno-fast-math -g0', row['argv'])
                for field in ('FFLAGS=', 'FFLAG77='):
                    value = next(arg for arg in row['argv'] if arg.startswith(field))
                    self.assertTrue(value.endswith('--param=ggc-min-expand=0 --param=ggc-min-heapsize=1024'))
            elif row['label'].startswith(('overlay-', 'compile-')):
                self.assertEqual(row['argv'][-2:], list(worker.previous.COMPILER_GC))
                for flag in ('-O2', '-ffp-contract=off', '-fno-fast-math', '-g'):
                    self.assertIn(flag, row['argv'])
            else:
                self.assertEqual(row['argv'], row['original_recipe_argv'])

    def test_reject_incomplete_overlay_closure(self):
        for order in (self.order[:-1], self.order+[self.order[0]], self.order[:-1]+['other']):
            with self.subTest(order=len(order)), self.assertRaises(Exception):
                worker.compilation_jobs(self.manifest, self.tools, self.build, order, sys.executable)

    def test_runtime_order_libraries_first(self):
        self.assertEqual([worker.dependency_job(self.tools, self.build, i)['label'] for i in range(7)],
            ['dependencies-'+Path(name).name for name in worker.RUNTIME_ORDER])

    def test_rebind_uses_correct_loader_prefix(self):
        for i in range(7):
            first = worker.closure_jobs(self.tools, self.build, i, self.dependencies(i))[0]
            prefix = '@loader_path/' if i < 3 else '@loader_path/lib/'
            self.assertIn(prefix+'libgfortran.5.dylib', first['argv'])

    def test_unknown_runtime_dependency_refused(self):
        with self.assertRaises(Exception):
            worker.closure_jobs(self.tools, self.build, 0, 'header\n\t/tmp/unknown.dylib (1)\n')

    def test_system_only_dependencies_preserve_original_conditional(self):
        jobs = worker.closure_jobs(self.tools, self.build, 0, 'header\n\t/usr/lib/libSystem.B.dylib (1)\n')
        self.assertEqual([row['label'].split('-')[0] for row in jobs], ['sign', 'verify'])

    def test_runtime_cursor_rejects_bool_negative_and_overrun(self):
        for index in (True, -1, 7):
            with self.subTest(index=index), self.assertRaises(Exception):
                worker.dependency_job(self.tools, self.build, index)


class ReceiptsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.log = self.root/'tool.log'
        self.log.write_text('metadata\n')
        self.started = time.monotonic()-2
        self.job = worker.job('fc-version', ['/tool/fc', '--version'], self.root, timeout=20)
        self.state = dict(owner_start=self.started, issued_jobs=[self.job])
        self.row = dict(self.job, returncode=0, raw_status=0, exit_status_observed=True, timed_out=False,
            error=None, cleanup={'cleanup_complete': True}, launch_attempts=1,
            start_monotonic=self.started+.1, end_monotonic=self.started+.2,
            pid=123, owner_pid=456, log=worker.pin(self.log))

    def test_successful_exact_closed_command(self):
        self.assertEqual(worker.validate_completed([self.row], self.state)['fc-version'], self.row)

    def test_missing_or_extra_command_refused(self):
        for rows in ([], [self.row, self.row]):
            with self.subTest(count=len(rows)), self.assertRaises(Exception):
                worker.validate_completed(rows, self.state)

    def test_command_change_refused(self):
        for key, value in (('argv', ['/tool/changed']), ('original_recipe_argv', []), ('label', 'wrong'), ('cwd', '/elsewhere')):
            with self.subTest(key=key), self.assertRaises(Exception):
                worker.validate_completed([dict(self.row, **{key: value})], self.state)

    def test_nonzero_raw_terminal_refused(self):
        for status in (None, False, 9, 256):
            with self.subTest(status=status), self.assertRaises(Exception):
                worker.validate_completed([dict(self.row, raw_status=status)], self.state)

    def test_unobserved_or_failed_closeout_refused(self):
        for delta in ({'exit_status_observed': False}, {'returncode': -9}, {'timed_out': True},
                      {'error': 'failed'}, {'cleanup': {}}, {'launch_attempts': 2}):
            with self.subTest(delta=delta), self.assertRaises(Exception):
                worker.validate_completed([dict(self.row, **delta)], self.state)

    def test_clock_reset_or_owner_overlap_refused(self):
        for delta in ({'start_monotonic': self.started-1}, {'end_monotonic': self.started+301},
                      {'end_monotonic': self.started}, {'pid': 456}, {'owner_pid': 0}):
            with self.subTest(delta=delta), self.assertRaises(Exception):
                worker.validate_completed([dict(self.row, **delta)], self.state)

    def test_changed_saved_log_refused(self):
        self.log.write_text('changed')
        with self.assertRaises(Exception):
            worker.validate_completed([self.row], self.state)

    def test_two_commands_cannot_overlap(self):
        second_job = dict(self.job, label='second')
        state = dict(self.state, issued_jobs=[self.job, second_job])
        second = dict(self.row, **second_job)
        with self.assertRaises(Exception):
            worker.validate_completed([self.row, second], state)

    def test_metadata_output_is_pinned(self):
        self.assertEqual(worker.tool_output(self.row), 'metadata\n')
        self.log.write_text('changed')
        with self.assertRaises(Exception):
            worker.tool_output(self.row)


class EvidenceAndGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.receipt = dict(paths={name: str(self.root/name) for name in ('export', 'build', 'candidate', 'control')},
            envelopes=dict(export_bytes=10000, build_tree_bytes=10000, candidate_bytes=10000, control_evidence_bytes=2*2**20),
            source_envelopes=dict(export=10000, build=10000, candidate=10000, control=2*2**20))

    def test_plain_and_gzip_pinned_evidence(self):
        for suffix in ('.json', '.json.gz'):
            p = self.root/('evidence'+suffix)
            data = worker.encode({'value': 1})
            p.write_bytes(gzip.compress(data) if suffix.endswith('gz') else data)
            self.assertEqual(worker.read_pin(worker.pin(p)), {'value': 1})

    def test_changed_pin_refused(self):
        p = self.root/'input.json'
        p.write_bytes(b'{}')
        expected = worker.pin(p)
        p.write_bytes(b'[]')
        with self.assertRaises(Exception):
            worker.read_pin(expected)

    def test_duplicate_key_and_nonfinite_refused(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(Exception):
                worker.decode(raw)

    def test_symlink_input_refused(self):
        source = self.root/'input.json'
        source.write_bytes(b'{}')
        target = self.root/'link.json'
        target.symlink_to(source)
        with self.assertRaises(Exception):
            worker.read_pin({'path': str(target), 'size_bytes': 2, 'sha256': worker.pin(source)['sha256']})

    def test_childless_audit_refuses_all_launch_types(self):
        for event in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty', 'os.posix_spawn',
                      'os.posix_spawnp', 'os.exec', 'os.execve', 'pty.spawn'):
            with self.subTest(event=event), self.assertRaises(RuntimeError):
                worker.deny_child_processes(event, ())
        worker.deny_child_processes('open', ())

    def test_early_owner_clock_cannot_be_reset(self):
        for started in (time.monotonic()-301, time.monotonic()+100):
            with self.assertRaises(Exception):
                worker.WriteGate(self.receipt, started)

    def test_write_outside_owned_roots_refused(self):
        gate = worker.WriteGate(self.receipt, time.monotonic())
        with self.assertRaises(Exception):
            gate.before_write(self.root/'other', 1, 'build')

    def test_category_cannot_cross_source_root(self):
        gate = worker.WriteGate(self.receipt, time.monotonic())
        with self.assertRaises(Exception):
            gate.before_write(self.root/'build'/'file', 1, 'candidate')

    def test_physical_write_reserved_before_mutation(self):
        gate = worker.WriteGate(self.receipt, time.monotonic())
        with self.assertRaises(Exception):
            gate.before_write(self.root/'build'/'file', 10000, 'build')
        self.assertFalse((self.root/'build'/'file').exists())

    def test_unknown_extensions_count_as_source(self):
        self.receipt['source_envelopes']['build'] = 100
        gate = worker.WriteGate(self.receipt, time.monotonic())
        with self.assertRaises(Exception):
            gate.before_write(self.root/'build'/'unknown.data', 100, 'build')

    def test_existing_fake_binary_is_counted_as_source(self):
        path = self.root/'build'/'runtime'/'Dragon'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'text not a Mach-O')
        self.receipt['source_envelopes']['build'] = 10
        with self.assertRaises(Exception):
            worker.WriteGate(self.receipt, time.monotonic())

    def test_existing_real_binary_exempt_only_from_source_subset(self):
        path = self.root/'build'/'runtime'/'Dragon'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'\xcf\xfa\xed\xfe'+b'x'*100)
        self.receipt['source_envelopes']['build'] = 10
        gate = worker.WriteGate(self.receipt, time.monotonic())
        self.assertEqual(gate.usage['build'], [104, 0])

    def test_hardlinked_or_symlink_owned_file_refused(self):
        path = self.root/'build'/'first'
        path.parent.mkdir()
        path.write_text('data')
        os.link(path, path.parent/'second')
        with self.assertRaises(Exception):
            worker.WriteGate(self.receipt, time.monotonic())

    def test_incomplete_final_recipe_refused_before_write(self):
        with self.assertRaises(Exception):
            worker.finalize_state({}, {}, [], None)

    def test_control_reserves_terminal_space_without_changing_total_caps(self):
        gate = worker.WriteGate(self.receipt, time.monotonic())
        normal = 2*2**20-worker.CONTROL_TERMINAL_RESERVE
        self.assertEqual(worker.CONTROL_TERMINAL_RESERVE, 128*1024)
        self.assertEqual(gate.physical['control'], 2*2**20)
        self.assertEqual(gate.source['control'], 2*2**20)
        gate.before_write(self.root/'control'/'state.json', normal-1, 'control')
        with self.assertRaises(Exception):
            gate.before_write(self.root/'control'/'next.json', 1, 'control')

    def test_existing_control_cannot_consume_terminal_reserve(self):
        control = self.root/'control'
        control.mkdir()
        (control/'existing.json').write_bytes(b'x'*(2*2**20-worker.CONTROL_TERMINAL_RESERVE))
        with self.assertRaises(Exception):
            worker.WriteGate(self.receipt, time.monotonic())

    def test_worker_cannot_use_terminal_reserve_even_for_named_final_report(self):
        gate = worker.WriteGate(self.receipt, time.monotonic())
        normal = 2*2**20-worker.CONTROL_TERMINAL_RESERVE
        with self.assertRaises(Exception):
            gate.before_write(self.root/'control'/'BUILD_GATE.json.gz', normal, 'control')

    def test_control_reserve_does_not_reduce_build_envelope(self):
        gate = worker.WriteGate(self.receipt, time.monotonic())
        gate.before_write(self.root/'build'/'source.txt', 9999, 'build_source')
        self.assertEqual(gate.usage['build'], [9999, 9999])


class LaunchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path = self.root/'BUILD_LAUNCH.json.gz'
        self.prep = dict(path=str(self.root/'PREPARATION.json.gz'), size_bytes=4, sha256='a'*64)
        self.started = time.monotonic()
        self.request = dict(paths={'control': str(self.root)}, owner_start=self.started, preparation_pin=self.prep)
        self.receipt = dict(limits={'host_seconds': 300, 'rss_bytes': 512*2**20}, owner_started=self.started-10000)
        self.launch = dict(schema='SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1', owner_started=self.started,
            owner_pid=os.getppid(), preparation_pin=self.prep, limits=self.receipt['limits'],
            paths=self.request['paths'], transport_started=False)

    def publish(self, **changes):
        self.path.write_bytes(gzip.compress(worker.encode(dict(self.launch, **changes)), mtime=0))
        self.request['build_claim_pin'] = worker.pin(self.path)

    def test_historical_preparation_does_not_reset_real_build_clock(self):
        self.publish()
        self.assertEqual(worker.validate_launch(self.request, self.receipt), self.launch)

    def test_different_parent_rejected(self):
        self.publish(owner_pid=os.getppid()+1)
        with self.assertRaises(Exception):
            worker.validate_launch(self.request, self.receipt)

    def test_different_clock_rejected(self):
        self.publish(owner_started=self.started+1)
        with self.assertRaises(Exception):
            worker.validate_launch(self.request, self.receipt)

    def test_different_preparation_rejected(self):
        self.publish(preparation_pin=dict(self.prep, sha256='b'*64))
        with self.assertRaises(Exception):
            worker.validate_launch(self.request, self.receipt)

    def test_different_limits_rejected(self):
        self.publish(limits={'host_seconds': 301})
        with self.assertRaises(Exception):
            worker.validate_launch(self.request, self.receipt)

    def test_transport_claim_rejected(self):
        self.publish(transport_started=True)
        with self.assertRaises(Exception):
            worker.validate_launch(self.request, self.receipt)

    def test_noncanonical_claim_name_rejected(self):
        self.path = self.root/'other.json.gz'
        self.publish()
        with self.assertRaises(Exception):
            worker.validate_launch(self.request, self.receipt)


class PhaseTests(unittest.TestCase):
    def setUp(self):
        self.state = dict(paths={'build': '/private/tmp/v3-fixture'}, runtime_index=0,
            runtime_phase='dependencies', next_stage='next', report={'runtime_files': {}})
        self.receipt = {'tool_aliases': {name: '/tools/'+name for name in worker.previous.TOOLS}}

    def test_seven_dynamic_cycles_preserve_dependency_then_sign_verify(self):
        issued = []
        for index in range(7):
            label = Path(worker.RUNTIME_ORDER[index]).name
            completed = {'dependencies-'+label: {}, 'verify-'+label: {}}
            with patch.object(worker, 'tool_output', return_value='header\n\t/compiler/libgfortran.5.dylib (1)\n'):
                jobs = worker.next_state(self.state, self.receipt, completed, None)
            self.assertEqual([row['label'] for row in jobs], ['rebind-'+label, 'sign-'+label, 'verify-'+label])
            self.assertEqual(self.state['runtime_index'], index)
            self.assertEqual(self.state['runtime_phase'], 'verified')
            issued += jobs
            with patch.object(worker, 'pin', return_value={'path': label, 'sha256': 'a'*64, 'size_bytes': 4}):
                following = worker.next_state(self.state, self.receipt, completed, None)
            self.assertEqual(self.state['runtime_index'], index+1)
            if index < 6:
                self.assertEqual(following[0]['label'], 'dependencies-'+Path(worker.RUNTIME_ORDER[index+1]).name)
            else:
                self.assertEqual(following, [])
                self.assertEqual(self.state['next_stage'], 'final')
        self.assertEqual(set(self.state['report']['runtime_files']), set(worker.RUNTIME_ORDER))

    def test_missing_completed_dependency_refused(self):
        with self.assertRaises(Exception):
            worker.next_state(self.state, self.receipt, {}, None)

    def test_unverified_runtime_cannot_be_pinned(self):
        self.state['runtime_phase'] = 'verified'
        with patch.object(worker, 'pin') as pin:
            with self.assertRaises(Exception):
                worker.next_state(self.state, self.receipt, {}, None)
            pin.assert_not_called()

    def test_unknown_dynamic_phase_refused(self):
        self.state['runtime_phase'] = 'unrecognized'
        with self.assertRaises(Exception):
            worker.next_state(self.state, self.receipt, {}, None)

    def test_source_closure_numbers_are_actual_frozen_plan(self):
        manifest, _, _ = worker.frozen.source_plan('hold-prefix')
        self.assertEqual(len(manifest['sources']), 1486)
        self.assertEqual(len({row['path'] for row in manifest['sources']}), 1477)


if __name__ == '__main__':
    unittest.main()
