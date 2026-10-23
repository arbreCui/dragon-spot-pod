"""Bounded, native-free child for run_a1b2a3_synthetic_memory.py.

Only the 81-inner case uses explicit lifetime-derived fixtures/readers. The
other 67 cases run their original methods, including their original mocks.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import ast
import copy
import gc
import gzip
import hashlib
import inspect
import json
import os
from pathlib import Path
import resource
import signal
import sys
import textwrap
import types
import unittest
from unittest import mock

LIMIT_BYTES = 480 * 2**20  # The sequential parent reserves the other 32 MiB.
LIMIT_SECONDS = 300
DEADLINE = STARTED + LIMIT_SECONDS
CASE = 'test_sampling_gap_has_no_claimed_cross_gap_propagation'
THREAD_VARIABLES = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                    'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
PHASES, OBSERVED, PROCESS_EVENTS = [], {}, []


class BudgetExceeded(BaseException):
    pass


def budget(label=None):
    seconds = time.monotonic() - STARTED
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    if time.monotonic() >= DEADLINE or seconds >= LIMIT_SECONDS or peak >= LIMIT_BYTES:
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise BudgetExceeded(f'shared 300s / child 480MiB exceeded: {seconds:.6f}s, {peak} bytes')
    if label:
        PHASES.append(dict(stage=label, elapsed_seconds=seconds, peak_rss_bytes=peak))
    return seconds, peak


def prohibit(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.system')) or event in {'os.fork', 'os.forkpty', 'os.posix_spawn'}:
        PROCESS_EVENTS.append(event)
        raise RuntimeError('native/subprocess execution forbidden in synthetic tests')


def pin(path):
    path = Path(path).resolve()
    s = path.stat()
    data = path.read_bytes()
    return dict(path=str(path), size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                identity=[s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns])


def derive_case(original, source_log, parse):
    """Keep the entire old test body, including every assertion and 81 rounds."""
    node = ast.parse(textwrap.dedent(inspect.getsource(original))).body[0]
    before = ast.dump(node)
    derived = copy.deepcopy(node)
    replacements = []
    for n in ast.walk(derived):
        if not isinstance(n, ast.Call):
            continue
        target = ast.unparse(n.func)
        if target in ('upstream279.parse', 'source_log'):
            replacements.append((n, copy.deepcopy(n.func)))
            n.func = ast.Name(id='_synthetic_parse' if target == 'upstream279.parse' else '_synthetic_log', ctx=ast.Load())
    if len(replacements) != 2 or {ast.unparse(x[1]) for x in replacements} != {'upstream279.parse', 'source_log'}:
        raise ValueError('expected exactly the original parse and fixture calls')
    if any(isinstance(n, ast.Name) and n.id in {'_synthetic_parse', '_synthetic_log', 'globals', 'locals', 'vars', 'eval', 'exec'} for n in ast.walk(node)):
        raise ValueError('case namespace collision or reflection')
    restored = copy.deepcopy(derived)
    for n in ast.walk(restored):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {'_synthetic_parse', '_synthetic_log'}:
            n.func = ast.parse('upstream279.parse' if n.func.id == '_synthetic_parse' else 'source_log', mode='eval').body
    if ast.dump(restored) != before:
        raise ValueError('test body reverse AST differs')
    namespace = dict(original.__globals__, __name__=__name__, __file__=str(Path(__file__).resolve()),
                     _synthetic_log=source_log, _synthetic_parse=parse)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[derived], type_ignores=[])), str(Path(__file__).resolve()), 'exec'), namespace)
    return namespace[node.name], dict(original_ast_sha256=hashlib.sha256(before.encode()).hexdigest(),
                                     reverse_ast_exact=True, original_assertions_preserved=True)


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


class BoundedResult(unittest.TextTestResult):
    def addError(self, test, err):
        super().addError(test, err)
        if issubclass(err[0], BudgetExceeded):
            self.stop()

    def stopTest(self, test):
        super().stopTest(test)
        # Collect completed test cycles before admitting the next case. Keep
        # the original order so the large JSON boundary precedes the 81 case.
        gc.collect()
        budget()


def make_suite(original, live, pins):
    modules = [m for n, m in sys.modules.items() if n.startswith(('test_a1b2a3_', 'a1b2a3_axial_')) and hasattr(m, '__dict__')]
    snapshots = [(m, dict(m.__dict__)) for m in modules]
    cases = list(flatten(unittest.defaultTestLoader.loadTestsFromModule(original)))
    methods = [(type(case), case._testMethodName, getattr(type(case), case._testMethodName),
                getattr(type(case), case._testMethodName).__code__) for case in cases]
    log, parse, proof = live.derive_fixture(original, pins, budget)

    def measured_log(*args, **kwargs):
        text = log(*args, **kwargs)
        digest = hashlib.sha256()
        count = 0
        for start in range(0, len(text), 65536):
            part = text[start:start+65536].encode('utf-8')
            digest.update(part); count += len(part)
        OBSERVED.update(fixture_bytes=count, fixture_sha256=digest.hexdigest(),
                        fixture_lines=text.count('\n'), requested_inner_iterations=81)
        budget('81_fixture_generated')
        return text

    def measured_parse(text):
        report = parse(text)
        OBSERVED.update(completed_blocks=report['completed_upstream279_blocks'],
                        unobserved_intervals=report['unobserved_intervals'],
                        scientific_readback_granted=report['scientific_readback_granted'])
        budget('81_fixture_parsed')
        return report

    derived, case_proof = derive_case(getattr(original.ParserTests, CASE), measured_log, measured_parse)
    ids = [case.id() for case in cases]
    targets = [case for case in cases if type(case) is original.ParserTests and case._testMethodName == CASE]
    if len(cases) != 68 or len(set(ids)) != 68 or len(targets) != 1:
        raise ValueError('original 68-test inventory changed')
    target = targets[0]
    # This new test instance is the sole modified binding. No original class,
    # module, parser globals, test method or mock target is modified.
    setattr(target, CASE, types.MethodType(derived, target))

    class EquivalenceTests(unittest.TestCase):
        def test_fixture_bytes_match_complete_continuing_and_frozen(self):
            fixtures = [original.complete(), original.fixture.continuing(2),
                        original.prefix()+[original.phase('OUTER_BEGIN', 1)]+original.inner(1, 1, 1., begin=282, end=282)]
            for events in fixtures:
                with self.subTest(events=len(events)):
                    self.assertEqual(log(events), original.source_log(events))

        def test_mutation_order_and_refusal_preserved(self):
            def mutation(rows):
                original.point_change(rows, 2, 1., 1.)
            events = original.fixture.continuing(2)
            old = original.source_log(events, mutation)
            new = log(events, mutation)
            self.assertEqual(old, new)
            for fn in (original.upstream279.parse, parse):
                with self.assertRaisesRegex(original.upstream279.Upstream279Refusal, 'adjacent printed'):
                    fn(new)

        def test_case_ast_and_all_original_test_ids(self):
            self.assertTrue(case_proof['reverse_ast_exact'])
            self.assertEqual(ids, [case.id() for case in cases])
            self.assertEqual(len(cases), 68)
            for case in cases:
                if case is not target:
                    self.assertIs(getattr(case, case._testMethodName).__func__, getattr(type(case), case._testMethodName))

        def test_original_modules_unchanged(self):
            for module, before in snapshots:
                self.assertEqual(set(module.__dict__), set(before), module.__name__)
                self.assertTrue(all(module.__dict__[key] is value for key, value in before.items()), module.__name__)
            for cls, name, function, code in methods:
                self.assertIs(getattr(cls, name), function)
                self.assertIs(function.__code__, code)

    suite = unittest.TestSuite(cases)
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(EquivalenceTests))
    return suite, dict(original_test_ids=ids, original_test_count=68, derived_case_id=target.id(),
                       unchanged_original_cases=67, case=case_proof, fixture=proof), snapshots


def main():
    global DEADLINE
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report', type=Path)
    ap.add_argument('--baseline', type=Path)
    ap.add_argument('--part', choices=('gap', 'rest', 'checks'), required=True)
    ap.add_argument('--deadline', type=float)
    ap.add_argument('--rss-limit', type=int, choices=(LIMIT_BYTES,), default=LIMIT_BYTES)
    args = ap.parse_args()
    if args.deadline is not None:
        if not time.monotonic() < args.deadline <= DEADLINE:
            ap.error('deadline must fit the existing 300-second limit')
        DEADLINE = args.deadline
    # Establish the same single-thread policy before importing project code.
    for key in THREAD_VARIABLES:
        os.environ[key] = '1'
    if args.report and args.report.exists():
        ap.error('report already exists; preserve the prior result')
    sys.addaudithook(prohibit)
    signal.signal(signal.SIGALRM, lambda *_: budget())
    signal.setitimer(signal.ITIMER_REAL, .05, .05)
    report = dict(schema='UPSTREAM279_SYNTHETIC_MEMORY_V1', limits=dict(seconds=300, rss_bytes=LIMIT_BYTES, threads=1),
                  shared_deadline=DEADLINE, part=args.part,
                  transport_started=False, original_host_verification_called=False)
    code = 1
    try:
        import test_a1b2a3_axial_upstream279 as original
        import a1b2a3_synthetic_liveness as live
        directory = Path(__file__).resolve().parent
        pins = {str(p): pin(p) for pattern in ('a1b2a3*.py', 'test_a1b2a3*.py') for p in directory.glob(pattern)}
        if args.baseline:
            before = json.loads(gzip.decompress(args.baseline.read_bytes()))
            for row in before['files']:
                if Path(row['path']).parent == directory and row != pins.get(row['path']):
                    raise ValueError('source changed from baseline: '+row['path'])
        report['entry_source_pins'] = [pins[str(directory / name)] for name in
                                      ('a1b2a3_synthetic_liveness.py', 'test_a1b2a3_synthetic_memory.py')]
        suite, proof, snapshots = make_suite(original, live, pins)
        report['proof'] = proof
        cases = list(suite)
        if args.part == 'gap':
            cases = [case for case in cases[:68] if case.id() == proof['derived_case_id']]
            expected_count = 1
        elif args.part == 'rest':
            cases = [case for case in cases[:68] if case.id() != proof['derived_case_id']]
            expected_count = 67
        else:
            import test_a1b2a3_synthetic_liveness as new_checks
            import test_a1b2a3_saved_readback_liveness as previous_checks
            cases = cases[68:]
            for module in (new_checks, previous_checks):
                cases.extend(flatten(unittest.defaultTestLoader.loadTestsFromModule(module)))
            expected_count = 21
        suite = unittest.TestSuite(cases)
        report['executed_test_ids'] = [case.id() for case in cases]
        budget('admitted_before_tests')
        result = unittest.TextTestRunner(verbosity=2, resultclass=BoundedResult).run(suite)
        budget('all_tests_complete')
        report.update(tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                      skipped=len(result.skipped), expected_failures=len(result.expectedFailures),
                      unexpected_successes=len(result.unexpectedSuccesses))
        unchanged = all(set(m.__dict__) == set(before) and all(m.__dict__[k] is v for k, v in before.items()) for m, before in snapshots)
        report['original_modules_unchanged'] = unchanged
        if any(pin(path) != expected for path, expected in pins.items()):
            raise ValueError('source changed during tests')
        report['source_pins_unchanged'] = True
        budget('source_rechecked')
        if (result.wasSuccessful() and result.testsRun == expected_count and not result.skipped
                and not result.expectedFailures and not result.unexpectedSuccesses
                and unchanged and not PROCESS_EVENTS):
            code = 0
    except BaseException as exc:
        report.update(exception_type=type(exc).__name__, exception=str(exc))
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report.update(status='PASS' if code == 0 else 'FAIL', observed=OBSERVED, phases=PHASES,
                      elapsed_seconds=time.monotonic()-STARTED,
                      peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform == 'darwin' else 1024),
                      prohibited_process_events=PROCESS_EVENTS)
        if args.report:
            with args.report.open('x') as stream:
                json.dump(report, stream, sort_keys=True, indent=2); stream.write('\n')
        # Terminal success also requires the report serialization to fit.
        terminal = {}
        try:
            elapsed, peak = budget()
            terminal = dict(final_elapsed_seconds=elapsed, final_peak_rss_bytes=peak)
        except BudgetExceeded as exc:
            code = 1
            print(str(exc), file=sys.stderr)
        print(json.dumps(dict({k: report[k] for k in ('status', 'elapsed_seconds', 'peak_rss_bytes', 'observed')},
                              **terminal, terminal_exit_code=code), sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
