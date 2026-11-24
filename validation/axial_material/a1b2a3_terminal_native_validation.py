"""Terminal80 manufactured qualification under one bounded owner; no transport.

The immutable gate runner supplies raw ownership, streaming and process guards.
This module owns the new source closure, resource scope, tools and nine scenarios.
"""
from __future__ import annotations

import time
ENTRY_STARTED = time.monotonic()
import gzip
import importlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'validation/axial_material'), str(ROOT/'runtime/a1b2a3')]

import a1b2a3_gate_native_validation as previous
import a1b2a3_terminal_preparation_resources as accounting

native, retained, need = previous.native, previous.retained, previous.need
HostDeadline = previous.HostDeadline
FINAL_RESERVE = 128 * 1024
SOURCE_COUNT = 282
MAIN_COMMANDS, COMPILER_COMMANDS, CASE_COUNT = 30, 20, 9
PURE_MODULES = tuple(dict.fromkeys((*previous.PURE_MODULES,
    'test_prefix_forward_terminal_recipe', 'test_a1b2a3_terminal_readback',
    'test_a1b2a3_terminal_resources', 'test_prefix_forward_terminal_native',
    'test_a1b2a3_terminal_preparation_resources', 'test_a1b2a3_terminal_native_validation',
    'test_a1b2a3_terminal_build_preparation', 'test_prefix_forward_terminal_entry',
    'test_a1b2a3_terminal_binding', 'test_a1b2a3_terminal_binding_resources')))


def pure_suite():
    suite = unittest.TestSuite()
    for name in PURE_MODULES:
        module = importlib.import_module(name)
        if name == 'test_prefix_forward_active_build':
            for selected in ('ActiveSourceTests', 'FrozenReadbackTests'):
                suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(getattr(module, selected)))
        else:
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    return suite


def verify_bound_tools(runner, base, check):
    expected = base['actual_tool_pins']
    aliases = base['actual_tool_aliases']
    binding = dict(tool_pins=expected, tool_aliases=aliases)
    resolved = {role: str(Path(aliases[role]).resolve(strict=True)) for role in ('fc', 'ps')}
    observed = {role: native.strict_pin(Path(p), tool=True, full=True) for role, p in resolved.items()}
    previous.validate_tool_identity(binding, resolved, observed,
                                    dict(fc=runner.compiler_pin, ps=runner.ps_pin))
    need(str(runner.compiler) == resolved['fc'], 'new bound compiler role required')
    check()
    return dict(clean_bridge_pin=accounting.pin(accounting.BASELINE, check),
                aliases={k: aliases[k] for k in ('fc', 'ps')},
                resolved_paths=resolved, tool_pins=observed)


class Gate:
    clock = previous.Gate.clock
    save = previous.Gate.save

    def __init__(self, base, started):
        self.base, self.started = base, started
        self.unlinked = 0
        self.peak_pool = self.peak_source_pool = 0
        self.finalizing = False
        self.last = None
        self.retained_binary_registry = accounting.retained_binary_registry(self.clock)
        self.binary_registry = dict(self.retained_binary_registry)

    def check(self, prospective=0, *, final=False):
        self.clock()
        usage = accounting.pool_check(prospective + (0 if final else FINAL_RESERVE),
            check=self.clock, open_unlinked_bytes=self.unlinked,
            binary_registry=self.binary_registry)
        self.peak_pool = max(self.peak_pool, usage['current_bytes'])
        self.peak_source_pool = max(self.peak_source_pool, usage['current_source_bytes'])
        self.last = accounting.live_projected(self.base, actual_pool_bytes=usage['current_bytes'],
            open_unlinked_bytes=self.unlinked, filesystem_free_bytes=shutil.disk_usage(accounting.ROOT).free)
        need(all(self.last['gates'].values()), 'complete approved terminal resource gates')
        return usage


class StreamingRunner(previous.StreamingRunner):
    """Keep the audited launch/reap path, apply the new 16 MiB physical scope."""
    def check(self, *_):
        self.check_clock_rss()
        fd = self.current_open_unlinked
        work = previous.live_bytes(self.work, self.check_clock_rss)
        output = previous.live_bytes(self.output, self.check_clock_rss)
        complete = previous.live_bytes(self.parent_output, self.check_clock_rss)
        self.peak_work_bytes = max(self.peak_work_bytes, work + fd)
        self.peak_evidence_bytes = max(self.peak_evidence_bytes, output)
        need(self.peak_work_bytes < 8 * 2**20, '8 MiB terminal manufactured work cap')
        need(self.peak_evidence_bytes < 2 * 2**20, '2 MiB terminal evidence cap')
        need(complete + fd < 16 * 2**20, '16 MiB complete terminal preparation scope')
        self.check_clock_rss()


def detached_read_check(runner, gate):
    previous.detached_read_check(runner, gate)


def detached_read_boundary(runner, gate, events, tag, scenario, phase):
    from prefix_forward_terminal_native import CASES
    expected = [(t, s, p) for t, s, *_ in CASES for p in ('before', 'after')]
    need(len(CASES) == CASE_COUNT and len(events) < 2 * CASE_COUNT and
         (tag, scenario, phase) == expected[len(events)], 'exact nine-case reader boundary order')
    row = dict(tag=tag, scenario=scenario, phase=phase, status='CHECKING',
               owner_pid=os.getpid(), owner_started=runner.started, fd_samples_before=runner.fd_samples)
    events.append(row)
    try:
        detached_read_check(runner, gate)
        runner.sample()
        detached_read_check(runner, gate)
        need(runner.fd_samples > row['fd_samples_before'] and all(gate.last['gates'].values()),
             'fresh complete FD observation and resource gates required')
        row.update(status='PASS_DETACHED_READER_BOUNDARY',
            elapsed_seconds=time.monotonic()-runner.started,
            conservative_tree_peak_bytes=runner.peak, sampled_tree_peak_bytes=runner.sampled_peak,
            open_unlinked_bytes=runner.open_unlinked_bytes, fd_samples=runner.fd_samples,
            source_pool_peak_bytes=gate.peak_source_pool, physical_pool_peak_bytes=gate.peak_pool,
            resource_gates=dict(gate.last['gates']), active_child=False, pending_child=False)
    except BaseException as error:
        row.update(status='STOPPED_DETACHED_READER_BOUNDARY', failure=native.previous.error_record(error))
        raise


def validate_execution_shape(commands, boundaries):
    from prefix_forward_terminal_native import CASES
    need(len(commands) == MAIN_COMMANDS and
         sum(c['kind'] == 'compiler' for c in commands) == COMPILER_COMMANDS,
         'complete 20 compilation/link and 10 fixture/helper commands required')
    need(len(boundaries) == 2 * CASE_COUNT and
         [(b['tag'], b['scenario'], b['phase']) for b in boundaries] ==
         [(t, s, p) for t, s, *_ in CASES for p in ('before', 'after')],
         'all nine detached readbacks have both boundaries')
    need(all(b['status'] == 'PASS_DETACHED_READER_BOUNDARY' and
             b['active_child'] is False and b['pending_child'] is False and
             all(b['resource_gates'].values()) for b in boundaries), 'all readback resource gates passed')
    for command in commands:
        need(command.get('kind') in ('compiler', 'manufactured-group-kernel') and
             type(command.get('launch_attempts')) is int and command['launch_attempts'] == 1 and
             type(command.get('raw_status')) is int and type(command.get('returncode')) is int and
             os.waitstatus_to_exitcode(command['raw_status']) == command['returncode'] and
             (command['returncode'] == 0 if command['kind'] == 'compiler' else command['returncode'] in (0,17)) and
             command.get('failure') is None and
             command.get('exit_status_observed') is True and command.get('stdout_eof_observed') is True and
             command.get('saved_stdout_exact_readback') is True and
             command.get('raw_stdout_disk_bytes') == 0 and
             command.get('cleanup', {}).get('cleanup_complete') is True,
             'independent raw exit, exact stdout and cleanup required for every native command')


def _run(base, *, mode, name, started, deadline):
    previous.validate_name(mode, name)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'Python -B -s -S required')
    need(all(os.environ.get(k) == '1' for k in native.THREADS), 'one native thread')
    gate = Gate(base, started)
    sources = accounting.current_sources(base, gate.clock)
    need(len(sources) == SOURCE_COUNT, 'all fifteen new sources declared before execution')
    accounting.validate_source_union(base, sources)
    before = accounting.collect(gate.clock, owner_started=started)
    gate.unlinked = retained.accounting.owned_open_unlinked([os.getpid()], gate.clock)['bytes']
    gate.check()
    output, work = accounting.C/name, accounting.C/(name+'_WORK')
    need(not os.path.lexists(output) and not os.path.lexists(work), 'fresh native/pure output and work')
    output.mkdir(); work.mkdir()
    basis = dict(schema='SPOT_TERMINAL_PREPARATION_BASIS_V1', mode=mode,
        source_pins=sources, source_closure_sha256=accounting.digest(sources),
        clean_bridge_pin=accounting.pin(accounting.BASELINE, gate.clock),
        owner_started=started, before_resources=before)
    basis_pin = gate.save(accounting.C/('BASIS_'+name+'.json.gz'), basis)
    tempfile.tempdir = str(work); os.environ['TMPDIR'] = str(work)
    runner = StreamingRunner(work, output, started=started, parent_output=accounting.C)
    bound_tools = verify_bound_tools(runner, base, gate.clock)
    original_check = runner.check
    def checked(*unused):
        original_check()
        gate.unlinked = runner.open_unlinked_bytes
        registry = {}
        for p, expected in runner.products.items():
            if p.suffix == '.o' or p in runner.executables:
                observed = native.strict_pin(p, full=True)
                need({k: observed[k] for k in expected} == expected, 'successful product identity changed')
                registry[str(p)] = dict(pin=observed,
                    kind='executable' if p in runner.executables else 'object')
        gate.binary_registry = previous.merge_binary_registry(gate.retained_binary_registry, registry)
        gate.check()
    runner.check = checked
    runner.before_evidence_write = gate.check
    transcript = io.StringIO()
    tests, observations, boundaries = [], None, []
    failure = cleanup = after = None
    try:
        with runner.process_guard():
            if mode == 'pure':
                suite = pure_suite()
                accounting.validate_source_union(base, sources)
                ids = native.previous.suite_ids(suite)
                class Result(native.previous.RecordingResult):
                    def startTest(self, test):
                        gate.check()
                        super().startTest(test)
                result = unittest.TextTestRunner(stream=transcript, verbosity=2, resultclass=Result).run(suite)
                row = dict(kind='pure', declared=ids, executed=result.started_case_ids,
                    count=result.testsRun, failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped))
                tests.append(row); previous.complete_tests(row)
            else:
                fixture = importlib.import_module('prefix_forward_terminal_native')
                accounting.validate_source_union(base, sources)
                runner.sample()
                observations = fixture.run_suite(runner.run,
                    lambda p, **unused: runner.register_source(p, native.strict_pin(p)),
                    gate.check, work, compiler=str(runner.compiler),
                    read_check=lambda: detached_read_check(runner, gate),
                    read_boundary=lambda t, s, p: detached_read_boundary(runner, gate, boundaries, t, s, p))
                tests.append(previous.complete_tests(observations['tests']))
                validate_execution_shape(runner.commands, boundaries)
            need(len(transcript.getvalue().encode()) < 256*1024, 'bounded test transcript')
            cleanup = runner.close_active('terminal_preparation_owner_finally')
            for expected in sources.values(): retained.verify(expected, gate.clock)
            accounting.validate_source_union(base, sources)
            gate.check()
            after = accounting.collect(gate.clock, owner_started=started, binary_registry=gate.binary_registry)
    except BaseException as error:
        failure = native.previous.error_record(error)
        gate.finalizing = True; deadline.begin_finalization()
        with runner.process_guard():
            try: cleanup = runner.close_active('terminal_preparation_owner_failure')
            except BaseException as closing: failure['cleanup_error'] = native.previous.error_record(closing)
    finally:
        gate.finalizing = True; deadline.begin_finalization()
    value = dict(schema='SPOT_TERMINAL_PREPARATION_VALIDATION_V1',
        status='PASS_TERMINAL_PREPARATION_'+mode.upper() if failure is None else 'STOPPED_TERMINAL_PREPARATION',
        mode=mode, owner_started=started, owner_pid=os.getpid(), failure=failure,
        tests=tests, observations=observations, reader_boundary_evidence=boundaries,
        test_output=transcript.getvalue(), source_pins=sources,
        source_closure_sha256=accounting.digest(sources), frozen_base_source_sha256=base['source_closure_sha256'],
        baseline_pin=basis_pin, compiler_pin=runner.compiler_pin, ps_pin=runner.ps_pin, bound_tools=bound_tools,
        commands=runner.commands, cleanup=cleanup,
        source_registrations={str(k):v for k,v in runner.sources.items()},
        products={str(k):v for k,v in runner.products.items()}, binary_registry=gate.binary_registry,
        retained_binary_registry=gate.retained_binary_registry,
        physical_pool_peak_bytes=gate.peak_pool, source_pool_peak_bytes=gate.peak_source_pool,
        resource_projection=gate.last, after_resources=after,
        sampled_tree_peak_bytes=runner.sampled_peak, conservative_tree_peak_bytes=runner.peak,
        fd_samples=runner.fd_samples, peak_open_unlinked_bytes=runner.peak_open_unlinked_bytes,
        elapsed_seconds=time.monotonic()-started, limits=accounting.LIMITS,
        compiler_started=any(c['kind']=='compiler' for c in runner.commands),
        native_fixture_started=any(c['kind']!='compiler' for c in runner.commands),
        production_build_started=False, transport_started=False, initialization_started=False,
        execution_admitted=False, scientific_acceptance='INDETERMINATE',
        qualification='Manufactured arithmetic and stop timing only; no complete runtime or physical equivalence claim.')
    saved = gate.save(output/'RESULT.json.gz', value)
    return value, saved


def run(base, *, mode, name, started):
    with HostDeadline(started) as deadline:
        return _run(base, mode=mode, name=name, started=started, deadline=deadline)


def main(argv=None):
    """Keep the original alarm armed through the final actual terminal output."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('pure', 'native'))
    parser.add_argument('name')
    args = parser.parse_args(argv)
    with HostDeadline(ENTRY_STARTED) as deadline:
        with gzip.open(accounting.BASELINE, 'rt') as stream:
            base = json.load(stream)
        value, saved = _run(base, mode=args.mode, name=args.name,
                            started=ENTRY_STARTED, deadline=deadline)
        deadline.begin_finalization()
        elapsed = time.monotonic()-ENTRY_STARTED
        factor = 1 if sys.platform == 'darwin' else 1024
        peak = max(value['conservative_tree_peak_bytes'], factor*(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
        need(elapsed < 300 and peak < 512*2**20 and threading.active_count() == 1,
             'actual publication shares original full-tree owner bounds')
        print(json.dumps(dict(status=value['status'], report_pin=saved,
            baseline_pin=value['baseline_pin'], failure=value['failure'],
            source_count=SOURCE_COUNT, root_count=216, complete_root_count=221,
            source_closure_sha256=value['source_closure_sha256'],
            compiler_started=value['compiler_started'], native_fixture_started=value['native_fixture_started'],
            transport_started=False, execution_admitted=False,
            budget=dict(elapsed_seconds=elapsed, peak_rss_bytes=peak, host_seconds=300,
                work_seconds=290, rss_bytes=512*2**20, threads=1, shared_owner_started=ENTRY_STARTED))),flush=True)
    return 0 if value['failure'] is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
