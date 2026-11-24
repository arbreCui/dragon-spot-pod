"""Keep all 31 reader tests using three fresh interpreters with one PID.

Generate the original 81-inner fixture, exec the exact one-case parse phase,
then exec the remaining 30 tests. All work shares 300s and a sole-process
512MiB ceiling. There are no simultaneous Python processes or old-source edits.
"""
import time
ENTERED = time.monotonic()
import argparse
import ast
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import tempfile
import unittest

SECONDS, RSS_BYTES = 300, 512 * 2**20
CASE = 'test_sampling_gap_has_no_claimed_cross_gap_propagation'
SELF = Path(__file__).resolve()
TEST_SOURCE = SELF.with_name('test_a1b2a3_axial_upstream276.py')
THREAD_KEYS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
               'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
ALLOWED_EXEC = None
EXEC_EVENTS = []
DEADLINE = ENTERED + SECONDS
SHARED_START = ENTERED
CURRENT_RESULT = None
LIMITS = dict(seconds=SECONDS, rss_bytes=RSS_BYTES, threads=1)
GAP_FUNCTION = '''def gap_fixture():
    def mutate(rows):
        point_change(rows,80,1.,1.);point_change(rows,81,1.,1.)
    return source_log(fixture.continuing(81),mutate)
'''
GAP_ASSERTIONS = '''self.assertEqual(len(r['upstream276_blocks']),67)
self.assertEqual(r['unobserved_intervals'],[dict(outer=1,first=66,last=79,unobserved=True)])
self.assertFalse(any(x['inner']==80 for x in r['consecutive_printed_inner_checks']))
self.assertTrue(any(x['previous_inner']==80 and x['inner']==81 for x in r['consecutive_printed_inner_checks']))
'''


class BudgetExceeded(BaseException):
    pass


def need(value, reason):
    if not value:
        raise ValueError(reason)


def budget(*_):
    now = time.monotonic()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    if now >= DEADLINE or peak >= RSS_BYTES:
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise BudgetExceeded(f'shared 300s / sole-process 512MiB exceeded: {now-SHARED_START:.6f}s, {peak} bytes')
    return now - SHARED_START, peak


def prohibit(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.system')) or event in {'os.fork', 'os.forkpty', 'os.posix_spawn', 'os.posix_spawnp'}:
        permitted = (event == 'os.exec' and ALLOWED_EXEC is not None and
                     args[0] == sys.executable and tuple(args[1]) == ALLOWED_EXEC)
        EXEC_EVENTS.append(dict(event=event, permitted=permitted))
        need(permitted, 'only the fixed next-phase same-PID exec is permitted')


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def pin(path):
    path = Path(path).absolute()
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink source/evidence')
    digest = hashlib.sha256()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'regular singly-linked source/evidence')
        size = 0
        for chunk in iter(lambda: stream.read(65536), b''):
            digest.update(chunk); size += len(chunk)
        need(identity(before) == identity(os.fstat(stream.fileno())) == identity(path.stat()), 'source/evidence changed')
    need(size == before.st_size, 'source/evidence size changed')
    return dict(path=str(path), size_bytes=size, sha256=digest.hexdigest(), identity=identity(before))


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return pin(path)


def read(path):
    before = pin(path)
    need(before['size_bytes'] < 2**20, 'bounded phase receipt')
    value = json.loads(path.read_bytes())
    need(pin(path) == before, 'phase receipt changed')
    return value, before


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


class BoundedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        global CURRENT_RESULT
        super().__init__(*args, **kwargs)
        CURRENT_RESULT = self

    def stopTest(self, test):
        super().stopTest(test)
        gc.collect(); budget()


def contract():
    tree = ast.parse(TEST_SOURCE.read_bytes())
    fixture = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'gap_fixture')
    expected = ast.parse(GAP_FUNCTION).body[0]
    need(ast.dump(fixture) == ast.dump(expected), 'exact original 81-input generation and 80/81 mutation')
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'ParserTests')
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == CASE)
    assertions = [n for n in method.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
                  and isinstance(n.value.func, ast.Attribute) and n.value.func.attr.startswith('assert')]
    need(ast.dump(ast.Module(body=assertions, type_ignores=[])) == ast.dump(ast.parse(GAP_ASSERTIONS)),
         'all four original 81-inner assertions preserved')
    provider = [n for n in ast.walk(method) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id == 'self' and n.func.attr == 'gap_fixture_provider']
    need(len(provider) == 1 and not provider[0].args and not provider[0].keywords, 'one explicit fixture provider')
    return dict(generation_mutation_ast_sha256=hashlib.sha256(ast.dump(expected).encode()).hexdigest(),
                four_assertions_ast_sha256=hashlib.sha256(ast.dump(ast.parse(GAP_ASSERTIONS)).encode()).hexdigest(),
                requested_inner_iterations=81, expected_sampled_blocks=67,
                expected_gap=dict(outer=1, first=66, last=79, unobserved=True))


def transition(part, output, fixture_sha, gap_sha=None):
    global ALLOWED_EXEC
    budget()
    argv = [sys.executable, '-B', str(SELF), '--part', part, '--output', str(output),
            '--shared-start', repr(SHARED_START), '--deadline', repr(DEADLINE), '--fixture-sha256', fixture_sha]
    if gap_sha is not None:
        argv += ['--gap-sha256', gap_sha]
    ALLOWED_EXEC = tuple(argv)
    sys.stdout.flush(); sys.stderr.flush()
    # exec resets Python signal handlers. The next interpreter reinstalls its
    # timer against the same absolute deadline before importing project code.
    signal.setitimer(signal.ITIMER_REAL, 0)
    os.execv(sys.executable, argv)
    raise AssertionError('execv returned')


def main():
    global DEADLINE, SHARED_START
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path)
    ap.add_argument('--part', choices=('fixture', 'gap', 'rest'), default='fixture')
    ap.add_argument('--deadline', type=float)
    ap.add_argument('--shared-start', type=float)
    ap.add_argument('--fixture-sha256')
    ap.add_argument('--gap-sha256')
    args = ap.parse_args()
    need(all(os.environ.get(key) == '1' for key in THREAD_KEYS), 'single-thread environment required')
    fixture_report = fixture_pin = gap = gap_pin = None
    if args.part == 'fixture':
        need(all(value is None for value in (args.deadline, args.shared_start, args.fixture_sha256, args.gap_sha256)),
             'initial fixture phase owns the shared deadline')
        output = args.output.resolve() if args.output else Path(tempfile.mkdtemp(prefix='spot-upstream276-reader-')).resolve()
        # The full text is temporary input, not a large control-bundle report.
        need(output.is_relative_to(Path('/private/tmp')), 'full fixture/output directory must be under /private/tmp')
        if args.output:
            output.mkdir(parents=False, exist_ok=False)
    else:
        need(args.output is not None and args.deadline is not None and args.shared_start is not None and args.fixture_sha256 is not None,
             'next phase requires the successful fixture transition')
        need(math.isfinite(args.deadline) and math.isfinite(args.shared_start) and
             args.deadline == args.shared_start + SECONDS and args.shared_start < ENTERED < args.deadline,
             'same bounded shared deadline')
        DEADLINE, SHARED_START = args.deadline, args.shared_start
        output = args.output.resolve()
        need(output.is_relative_to(Path('/private/tmp')), 'temporary output path')
        fixture_report, fixture_pin = read(output / 'FIXTURE.json')
        need(fixture_pin['sha256'] == args.fixture_sha256 and fixture_report['status'] == 'PASS_FIXTURE_GENERATION', 'exact successful fixture receipt')
        need(fixture_report['pid'] == os.getpid() and fixture_report['shared_start'] == SHARED_START and
             fixture_report['shared_deadline'] == DEADLINE and fixture_report['finished_monotonic'] <= ENTERED and
             fixture_report['limits'] == LIMITS, 'same PID, fresh interpreter, original budget')
        if args.part == 'rest':
            need(args.gap_sha256 is not None, 'rest requires exact successful gap receipt')
            gap, gap_pin = read(output / 'GAP.json')
            need(gap_pin['sha256'] == args.gap_sha256 and gap['status'] == 'PASS' and gap['part'] == 'gap' and
                 gap['pid'] == os.getpid() and gap['shared_start'] == SHARED_START and gap['shared_deadline'] == DEADLINE and
                 gap['finished_monotonic'] <= ENTERED and gap['limits'] == LIMITS and gap['fixture_report_pin'] == fixture_pin,
                 'successful gap, same PID and deadline')
        else:
            need(args.gap_sha256 is None, 'gap cannot claim prior gap completion')
    sys.addaudithook(prohibit)
    signal.signal(signal.SIGALRM, budget)
    signal.setitimer(signal.ITIMER_REAL, .1, .1)
    budget()
    sys.path.insert(0, str(SELF.parent))
    import test_a1b2a3_axial_upstream276 as tests
    cases = list(flatten(unittest.defaultTestLoader.loadTestsFromModule(tests)))
    ids = [case.id() for case in cases]
    need(len(ids) == len(set(ids)) == 31, 'complete 31-test inventory')
    gap_cases = [case for case in cases if type(case) is tests.ParserTests and case._testMethodName == CASE]
    need(len(gap_cases) == 1, 'one original 81-inner case')
    paths = [SELF, TEST_SOURCE, Path(tests.upstream276.__file__).resolve(),
             Path(tests.reader_liveness.__file__).resolve(), Path(tests.fixture_liveness.__file__).resolve()]
    paths += [tests.reader_liveness.ROOT / ('a1b2a3_axial_' + name + '_readback.py') for name in tests.reader_liveness.CHAIN]
    paths += [tests.reader_liveness.ROOT / ('test_a1b2a3_axial_' + name + '.py')
              for name in (*tests.fixture_liveness.FIXTURES, 'grouped')]
    source_pins = {str(path): pin(path) for path in paths}
    gap_contract = contract()
    if fixture_report is not None:
        need(fixture_report['source_pins'] == source_pins and fixture_report['all_test_ids'] == ids and
             fixture_report['gap_contract'] == gap_contract and fixture_report['prohibited_process_events'] == [],
             'same complete sources, IDs and original fixture contract')
    if gap is not None:
        need(gap['source_pins'] == source_pins and gap['all_test_ids'] == ids and gap['selected_test_ids'] == [gap_cases[0].id()] and
             gap['tests_run'] == 1 and all(gap[key] == 0 for key in ('failures', 'errors', 'skipped', 'expected_failures', 'unexpected_successes')) and
             gap['prohibited_process_events'] == [], 'exact successful gap coverage')
    base = dict(schema='UPSTREAM276_READER_PHASE_V1', part=args.part, pid=os.getpid(),
                interpreter_entered_monotonic=ENTERED, shared_start=SHARED_START, shared_deadline=DEADLINE,
                limits=LIMITS, all_test_ids=ids, source_pins=source_pins, gap_contract=gap_contract,
                native_started=False, original_host_called=False, subprocess_created=False)
    try:
        if args.part == 'fixture':
            text = tests.gap_fixture()
            budget()
            need(type(text) is str and text.count('SPOT_UPSTREAM276_V1 ') == 67*23, 'full 81-input fixture with all 67 sampled frames')
            path = output / 'FIXTURE.log'
            digest, count = hashlib.sha256(), 0
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
            with os.fdopen(fd, 'wb') as stream:
                for offset in range(0, len(text), 65536):
                    chunk = text[offset:offset+65536].encode('utf-8')
                    digest.update(chunk); count += len(chunk); stream.write(chunk); budget()
                stream.flush(); os.fsync(stream.fileno())
            need(count <= tests.upstream276.MAX_BYTES, 'complete fixture within original total-log bound')
            lines = text.count('\n')
            del text
            gc.collect(); elapsed, peak = budget()
            input_pin = pin(path)
            need(input_pin['sha256'] == digest.hexdigest() and input_pin['size_bytes'] == count, 'full fixture encoded bytes exactly retained')
            need({str(path): pin(path) for path in paths} == source_pins and EXEC_EVENTS == [], 'pure generation and unchanged source')
            report = dict(base, status='PASS_FIXTURE_GENERATION', input_pin=input_pin, log_lines=lines,
                          complete_input_generated=True, parsed_current_layer=False, tests_run=0,
                          elapsed_seconds=elapsed, peak_rss_bytes=peak, finished_monotonic=time.monotonic(),
                          prohibited_process_events=EXEC_EVENTS)
            fixture_pin = save(output / 'FIXTURE.json', report)
            print(json.dumps(dict(status=report['status'], pid=os.getpid(), report_pin=fixture_pin,
                                  input_pin=input_pin, parsed_current_layer=False)), flush=True)
            transition('gap', output, fixture_pin['sha256'])
        selected = gap_cases if args.part == 'gap' else [case for case in cases if case is not gap_cases[0]]
        need(len(selected) == (1 if args.part == 'gap' else 30), 'complete phase coverage')
        if args.part == 'gap':
            path = output / 'FIXTURE.log'
            expected = fixture_report['input_pin']
            def provider():
                need(pin(path) == expected, 'exact retained full fixture pin')
                text = tests.upstream276.read_log(path)
                need(pin(path) == expected, 'retained full fixture unchanged after read')
                budget()
                return text
            # Only this new instance's provider changes. The original method,
            # all four assertions, old fixtures/readers and their globals stay.
            gap_cases[0].gap_fixture_provider = provider
        budget()
        result = unittest.TextTestRunner(verbosity=2, resultclass=BoundedResult).run(unittest.TestSuite(selected))
    except BaseException as exc:
        failure = dict(base, status='FAIL', exception_type=type(exc).__name__, exception=str(exc),
                       tests_run=CURRENT_RESULT.testsRun if CURRENT_RESULT else 0,
                       elapsed_seconds=time.monotonic()-SHARED_START, peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024))
        save(output / (args.part.upper() + '_FAILURE.json'), failure)
        raise
    elapsed, peak = budget()
    report = dict(base, status='PASS' if result.wasSuccessful() else 'FAIL', finished_monotonic=time.monotonic(),
                  elapsed_seconds=elapsed, peak_rss_bytes=peak, fixture_report_pin=fixture_pin,
                  selected_test_ids=[case.id() for case in selected], tests_run=result.testsRun,
                  failures=len(result.failures), errors=len(result.errors), skipped=len(result.skipped),
                  expected_failures=len(result.expectedFailures), unexpected_successes=len(result.unexpectedSuccesses),
                  prohibited_process_events=EXEC_EVENTS)
    need({str(path): pin(path) for path in paths} == source_pins, 'sources unchanged during phase')
    need(pin(output/'FIXTURE.log') == fixture_report['input_pin'], 'full input unchanged during verification')
    report_pin = save(output / (args.part.upper() + '.json'), report)
    need(result.wasSuccessful() and result.testsRun == len(selected) and
         all(report[key] == 0 for key in ('failures', 'errors', 'skipped', 'expected_failures', 'unexpected_successes')),
         'phase did not pass every selected original test')
    need(EXEC_EVENTS == [], 'no process events during pure tests')
    if args.part == 'gap':
        print(json.dumps(dict(status='PASS_GAP', pid=os.getpid(), report_pin=report_pin, tests_run=1)), flush=True)
        transition('rest', output, fixture_pin['sha256'], report_pin['sha256'])
    covered = gap['selected_test_ids'] + report['selected_test_ids']
    need(len(covered) == len(set(covered)) == 31 and set(covered) == set(ids), 'exact 31-test union without duplication')
    summary = dict(schema='UPSTREAM276_READER_SPLIT_SUITE_V2', status='PASS', tests_run=31, test_ids=ids,
                   phases=dict(fixture=fixture_pin, gap=gap_pin, rest=report_pin), fixture_pin=fixture_report['input_pin'],
                   pid=os.getpid(), same_pid_fresh_interpreter_transitions_observed=2, subprocess_created=False,
                   phase_counts=[0, 1, 30], shared_deadline=DEADLINE, shared_start=SHARED_START,
                   elapsed_seconds=budget()[0], peak_rss_bytes=max(fixture_report['peak_rss_bytes'], gap['peak_rss_bytes'], peak),
                   limits=LIMITS, all_source_pins_unchanged=True, native_started=False, original_host_called=False, skipped=0)
    summary_pin = save(output/'SUMMARY.json', summary)
    budget(); signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps(dict(status='PASS', report_pin=summary_pin, tests_run=31, phase_counts=[0, 1, 30],
                          elapsed_seconds=summary['elapsed_seconds'], peak_rss_bytes=summary['peak_rss_bytes'],
                          native_started=False), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
