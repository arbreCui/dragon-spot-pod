"""Offline active-loop derivation and manufactured scheduling validation only.

The consumed transport PLAN remains immutable. This owner can launch only the
existing ScopedRunner's registered small compiler/fixture commands, never Dragon.
The new source/evidence pool is charged in addition to every retained reserve.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import sys
import tempfile
import threading
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNTIME = ROOT / 'runtime/a1b2a3'
sys.path[:0] = [str(HERE), str(RUNTIME)]
import a1b2a3_prefix_forward_execution_v2 as retained
import a1b2a3_prefix_forward_runner as runner_module

OUT = retained.OUT
SCOPE = OUT / 'ACTIVE_LOOP_OFFLINE_20261031'
POOL_BYTES = 480 * 1024
FINAL_RESERVE = 16 * 1024
SCOPE_BYTES = 16 * 2**20
PLAN_SHA = 'f08e3a7c9092a0aa14b6ff04d0a486cef81822f65152a0e8a93a8e0e97290ae8'
RESULT_SHA = 'c0aac4e8d15912a55688cdbf4db47ed014be55854169b089e06a77c723d68246'
NEW_FILES = (RUNTIME / 'prefix_forward_active_build.py',
             RUNTIME / 'test_prefix_forward_active_build.py',
             HERE / 'a1b2a3_prefix_forward_active_validation.py',
             HERE / 'test_a1b2a3_prefix_forward_active_validation.py')
PURE_MODULES = ('test_prefix_forward_active_build',
                'test_a1b2a3_prefix_forward_active_validation',
                'test_prefix_forward_build',
                'test_a1b2a3_prefix_forward_readback',
                'test_a1b2a3_prefix_forward_criteria')
need = retained.need


def projected(base, *, unlinked=0, filesystem_free=None, output_bytes=None):
    """Extend a fresh old-closure measurement; no reserve or root is removed."""
    need(type(unlinked) is int and unlinked >= 0, 'nonnegative complete FD bytes')
    live = retained.accounting.light_usage(base,
        output_bytes=retained.tree_bytes(OUT) if output_bytes is None else output_bytes,
        control_bytes=retained.tree_bytes(retained.C),
        filesystem_free_bytes=shutil.disk_usage(ROOT).free if filesystem_free is None else filesystem_free,
        open_unlinked_bytes=unlinked,
        log_bytes=(OUT / 'axial.log').stat().st_size)
    values = dict(live['values'])
    for name in ('projected_fresh_bytes', 'projected_source_bytes', 'projected_history_bytes'):
        need(name in values and type(values[name]) is int, 'explicit retained accounting field')
        values[name] += POOL_BYTES
    values['projected_free_after_reserves_bytes'] -= POOL_BYTES
    gates = retained.accounting.gates_for(values, 'output-present')
    gates['log'] = live['gates']['log']
    return dict(values=values, gates=gates, source_evidence_pool_bytes=POOL_BYTES,
        original_output_reserve_reused_without_refund=True, additional_root_count=0,
        resource_measurement_scope='fresh retained 195-root boundary plus explicit new pool',
        open_unlinked_bytes=unlinked)


def pool_usage(products=None, *, root=SCOPE, sources=NEW_FILES, unlinked=0):
    """Count every new source/evidence byte, excluding only exact binary products."""
    need(type(unlinked) is int and unlinked >= 0, 'explicit FD charge')
    products = {} if products is None else products
    total = unlinked; count = 0; binary = 0
    paths = list(sources)
    if root.exists():
        retained.tree_bytes(root)  # Reject links, specials, and multiply linked files.
        paths += [p for p in root.rglob('*') if p.is_file()]
    need(len(paths) == len(set(paths)), 'unique new pool paths')
    for path in paths:
        pin = runner_module.strict_pin(path)
        if path in products:
            need(pin == products[path], 'registered compiler product changed')
            need(path.is_relative_to(root) and path.suffix not in ('.py', '.f', '.f90', '.mod', '.json', '.gz'),
                 'only confirmed binary product exempt from source pool')
            with path.open('rb') as stream:
                magic = stream.read(8)
            need(magic[:4] in (b'\x7fELF', b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe',
                              b'\xfe\xed\xfa\xcf', b'\xfe\xed\xfa\xce') or magic == b'!<arch>\n',
                 'verified compiler binary format required for source exemption')
            binary += pin['size_bytes']
        else:
            total += pin['size_bytes']; count += 1
    return dict(source_evidence_bytes=total, charged_files=count,
                confirmed_binary_bytes=binary, open_unlinked_bytes=unlinked)


class Gate:
    def __init__(self, baseline, started=STARTED):
        self.baseline = baseline
        self.started = started
        self.products = {}
        self.unlinked = baseline['baseline_open_unlinked_bytes']
        self.finalizing = False
        self.last = None
        self.peak_pool = 0

    def clock(self):
        need(time.monotonic() - self.started < (299 if self.finalizing else 290),
             'original 300 second complete owner clock')
        factor = 1 if sys.platform == 'darwin' else 1024
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * factor < 512 * 2**20,
             '512 MiB owner RSS')
        need(threading.active_count() == 1, 'one owner thread')

    def check(self, additional=0, *, final=False, closing_failure=False):
        self.clock()
        need(type(additional) is int and additional >= 0, 'explicit future bytes')
        usage = pool_usage(self.products, unlinked=self.unlinked)
        self.peak_pool = max(self.peak_pool, usage['source_evidence_bytes'])
        need(usage['source_evidence_bytes'] + additional < POOL_BYTES - (0 if final else FINAL_RESERVE),
             '480 KiB complete new source/evidence pool including closing reserve')
        need(retained.tree_bytes(SCOPE) + additional + self.unlinked < SCOPE_BYTES,
             '16 MiB inner manufactured scope')
        need(retained.tree_bytes(OUT) + additional + self.unlinked + 8 * 2**20 < retained.LIMITS['output_bytes'],
             'existing 128 MiB output and process-evidence reserve')
        try:
            self.last = projected(self.baseline, unlinked=self.unlinked)
            need(all(self.last['gates'].values()), 'complete extended resource gate')
        except BaseException:
            if not (closing_failure and final and self.finalizing):
                raise
        return usage

    def save(self, path, value, *, final=False):
        need(path.parent.is_relative_to(SCOPE), 'owned offline evidence path')
        raw = retained.encoded(value)
        failure = final and self.finalizing and value.get('status') == 'STOPPED_OFFLINE_VALIDATION'
        if final:
            need(len(raw) <= FINAL_RESERVE, 'bounded final receipt slot')
        self.check(len(raw), final=final, closing_failure=failure)
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        need(path.read_bytes() == raw, 'offline evidence raw readback')
        self.check(final=final, closing_failure=failure)
        return retained.pin(path, self.clock)


def source_pins():
    return {str(p): retained.pin(p) for p in NEW_FILES}


def verify_project_modules(pins):
    for module in tuple(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if not name or str(name).startswith('<'):
            continue
        path = Path(name).absolute()
        if path.is_relative_to(ROOT):
            need(str(path) in pins, 'undeclared imported project source: ' + str(path))
            retained.verify(pins[str(path)])


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument('--basis-sha', required=True)
    ap.add_argument('--basis-name', default='BASELINE.json.gz')
    ap.add_argument('--mode', choices=('preflight', 'validate'), default='preflight')
    ap.add_argument('--name', required=True)
    args = ap.parse_args()
    need(Path(args.name).name == args.name and args.name.startswith(args.mode + '_'), 'exclusive scope name')
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'Python -B -s -S')
    need(all(os.environ.get(k) == '1' for k in runner_module.THREADS), 'single-thread environment')
    need(Path(args.basis_name).name == args.basis_name and args.basis_name.endswith('.json.gz'),
         'flat retained baseline filename')
    basis_pin = retained.pin(SCOPE / args.basis_name)
    need(basis_pin['sha256'] == args.basis_sha, 'explicit independently measured baseline pin')
    basis = retained.load(basis_pin, cap=2 * 2**20)
    need(basis['schema'] == 'SPOT_ACTIVE_LOOP_RETAINED_BASELINE_V1' and basis['root_count'] == 195,
         'fresh old-closure boundary required')
    need(basis['plan_pin']['sha256'] == PLAN_SHA and basis['result_pin']['sha256'] == RESULT_SHA,
         'consumed historical experiment must stay frozen')
    gate = Gate(basis['live_baseline'])
    initial = source_pins()
    need(retained.exact(initial, basis['new_source_pins']), 'fresh new-source identities')
    all_pins = dict(basis['old_source_pins'], **initial)
    for pin in (*all_pins.values(), basis['plan_pin'], basis['result_pin']): retained.verify(pin, gate.clock)
    output = SCOPE / args.name
    work = SCOPE / (args.name + '_WORK')
    need(not os.path.lexists(output) and not os.path.lexists(work), 'new work/evidence only')
    output.mkdir(); work.mkdir()
    tempfile.tempdir = str(work); os.environ['TMPDIR'] = str(work)
    runner = runner_module.ScopedRunner(work, output, started=STARTED, parent_output=OUT)
    original_check = runner.check
    def bounded_check(*unused):
        original_check()
        gate.products = runner.products
        gate.unlinked = max(basis['live_baseline']['baseline_open_unlinked_bytes'], runner.open_unlinked_bytes)
        gate.check()
    runner.check = bounded_check
    runner.before_evidence_write = lambda size: gate.check(size)
    failure = None; counts = []; derivations = {}; buffer = io.StringIO(); cleanup = None
    previous = signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('290s offline work cap')))
    signal.setitimer(signal.ITIMER_REAL, max(.001, 290 - (time.monotonic() - STARTED)))
    try:
        with runner.process_guard():
            gate.check()
            builder = importlib.import_module('prefix_forward_active_build')
            modules = {name: importlib.import_module(name) for name in PURE_MODULES}
            verify_project_modules(all_pins)
            module = modules['test_prefix_forward_active_build']
            module.RUN_COMMAND = runner.run
            module.REGISTER_SOURCE = lambda path, **unused: runner.register_source(path, runner_module.strict_pin(path))
            module.BEFORE_WRITE = lambda size: gate.check(size)
            module.WORK_DIRECTORY = work
            # NativeTests are deliberately absent from the pure suite.
            pure = unittest.TestSuite()
            for name, value in modules.items():
                if name == 'test_prefix_forward_active_build':
                    pure.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(value.ActiveSourceTests))
                    pure.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(value.FrozenReadbackTests))
                else:
                    pure.addTests(unittest.defaultTestLoader.loadTestsFromModule(value))
            ids = runner_module.previous.suite_ids(pure)
            class Result(runner_module.previous.RecordingResult):
                def startTest(self, test):
                    gate.check(); super().startTest(test)
            result = unittest.TextTestRunner(stream=buffer, verbosity=2, resultclass=Result).run(pure)
            counts.append(dict(kind='pure', declared=ids, executed=result.started_case_ids,
                count=result.testsRun, failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped)))
            need(result.wasSuccessful() and not result.skipped and result.started_case_ids == ids, 'all pure tests, no skips')
            for mode in builder.MODES:
                manifest, changed, proof = builder.source_plan(mode)
                derivations[mode] = dict(manifest_sha256=hashlib.sha256(
                    json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
                    proof=proof, protocol=builder.protocol(mode), source_summary=manifest['summary'],
                    derived_flu_sha256=hashlib.sha256(changed[builder.FLU]).hexdigest())
                if mode != 'disabled':
                    raw = changed[builder.FLU]; gate.check(len(raw))
                    with (output / 'FLU2DR64.f').open('xb') as stream: stream.write(raw)
            if args.mode == 'validate':
                runner.sample()  # Actual permission before any compiler or fixture.
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(module.ActiveNativeScheduleTests)
                ids = runner_module.previous.suite_ids(suite)
                result = unittest.TextTestRunner(stream=buffer, verbosity=2, resultclass=Result).run(suite)
                counts.append(dict(kind='manufactured_schedule', declared=ids, executed=result.started_case_ids,
                    count=result.testsRun, failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped)))
                need(result.wasSuccessful() and not result.skipped and result.started_case_ids == ids, 'all native fixture tests, no skips')
            cleanup = runner.close_active('offline_owner_finally')
            for pin in all_pins.values(): retained.verify(pin, gate.clock)
            verify_project_modules(all_pins)
            gate.check()
    except BaseException as error:
        failure = runner_module.previous.error_record(error)
        with runner.process_guard():
            cleanup = runner.close_active('offline_owner_failure')
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0); signal.signal(signal.SIGALRM, previous)
    gate.finalizing = True
    value = dict(schema='SPOT_ACTIVE_LOOP_OFFLINE_VALIDATION_V1',
        status='PASS_OFFLINE_ACTIVE_LOOP_ONLY' if failure is None else 'STOPPED_OFFLINE_VALIDATION',
        mode=args.mode, failure=failure, tests=counts, test_output=buffer.getvalue(),
        derivations=derivations, new_source_pins=initial, inherited_source_count=len(basis['old_source_pins']),
        old_plan_pin=basis['plan_pin'], original_failed_result_pin=basis['result_pin'], baseline_pin=basis_pin,
        compiler_pin=runner.compiler_pin, ps_pin=runner.ps_pin, commands=runner.commands,
        products={str(k):v for k,v in runner.products.items()}, source_registrations={str(k):v for k,v in runner.sources.items()},
        cleanup=cleanup, resource_projection=gate.last, source_pool_peak_bytes=gate.peak_pool,
        sampled_tree_peak_bytes=runner.sampled_peak, conservative_tree_peak_bytes=runner.peak,
        elapsed_seconds=time.monotonic()-STARTED, old_sources_and_receipts_unchanged=failure is None,
        native_fixture_only=True, production_build_started=False, transport_started=False,
        execution_admitted=False, original_problem_convergence_claimed=False,
        qualification='Scheduling fixtures do not solve transport or establish runtime/physics equivalence.')
    saved = gate.save(output / 'RESULT.json.gz', value, final=True)
    print(json.dumps(dict(status=value['status'], report_pin=saved,
        counts=[{k:v for k,v in row.items() if k not in ('declared', 'executed')} for row in counts],
        source_pool_peak_bytes=gate.peak_pool, elapsed_seconds=time.monotonic()-STARTED,
        conservative_tree_peak_bytes=runner.peak, transport_started=False)))
    return int(failure is not None)


if __name__ == '__main__':
    raise SystemExit(main())
