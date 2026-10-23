"""Run the complete synthetic suite in three sequential, bounded Python children.

Only the fixed sibling test entry point may be launched. All phases share one
300-second deadline. Parent 32 MiB plus child 480 MiB preserves the 512 MiB
aggregate ceiling; no engineering or Host entry point is called here.
"""
import time
STARTED = time.monotonic()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile

SECONDS = 300
PARENT_BYTES = 32 * 2**20
CHILD_BYTES = 480 * 2**20
TOTAL_BYTES = 512 * 2**20
DEADLINE = STARTED + SECONDS
CHILD = Path(__file__).resolve().with_name('test_a1b2a3_synthetic_memory.py')
FACTORY = CHILD.with_name('a1b2a3_synthetic_liveness.py')
PHASES = (('gap', 1), ('rest', 67), ('checks', 21))
THREAD_VARIABLES = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                    'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
ALLOWED_COMMAND = None
PROCESS_EVENTS = []


class Refusal(BaseException):
    pass


def need(condition, reason):
    if not condition:
        raise Refusal(reason)


def parent_budget():
    now = time.monotonic()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    if now >= DEADLINE or peak >= PARENT_BYTES:
        signal.setitimer(signal.ITIMER_REAL, 0)
        raise Refusal(f'parent/shared limit exceeded: {now-STARTED:.6f}s, {peak} bytes')
    return now - STARTED, peak


def prohibit(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.system')) or event in {
            'os.fork', 'os.forkpty', 'os.posix_spawn'}:
        permitted = (event == 'subprocess.Popen' and ALLOWED_COMMAND is not None and
                     args[0] == sys.executable and tuple(args[1]) == ALLOWED_COMMAND)
        PROCESS_EVENTS.append(dict(event=event, permitted=permitted))
        need(permitted, 'only the fixed synthetic child command may be launched')


def identity(stat):
    return [stat.st_dev, stat.st_ino, stat.st_mode, stat.st_nlink, stat.st_size,
            stat.st_mtime_ns, stat.st_ctime_ns]


def pin(path):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink(), 'regular absolute evidence path')
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        digest = hashlib.sha256()
        size = 0
        for block in iter(lambda: stream.read(65536), b''):
            size += len(block)
            digest.update(block)
        need(identity(before) == identity(os.fstat(stream.fileno())) == identity(path.stat()),
             'evidence changed while hashing')
    return dict(path=str(path), size_bytes=size, sha256=digest.hexdigest(), identity=identity(before))


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(',', ':'))
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def read_report(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size < 2**20,
         'bounded regular child report required')
    return json.loads(path.read_bytes())


def actual_text(raw):
    return (raw or b'').decode('utf-8', errors='surrogateescape')


def run_phase(part, count, output, baseline, source_pins):
    global ALLOWED_COMMAND
    parent_budget()
    report_path = output / (part.upper() + '.json')
    command = [sys.executable, '-B', str(CHILD), '--part', part,
               '--deadline', repr(DEADLINE), '--rss-limit', str(CHILD_BYTES),
               '--report', str(report_path)]
    if baseline is not None:
        command.extend(('--baseline', str(baseline)))
    environment = dict(os.environ, **{key: '1' for key in THREAD_VARIABLES})
    receipt = dict(schema='SYNTHETIC_MEMORY_SUBPROCESS_TOOLS_V1', phase=part,
                   provenance='actual subprocess.run return; not an agent tool receipt',
                   argv=command, cwd=str(CHILD.parents[2]), shared_deadline=DEADLINE,
                   output_encoding='utf-8 with reversible surrogateescape',
                   transport_started=False, original_host_verification_called=False)
    begin = time.monotonic()
    ALLOWED_COMMAND = tuple(command)
    try:
        completed = subprocess.run(command, cwd=CHILD.parents[2], env=environment,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   timeout=DEADLINE-time.monotonic(), check=False)
        receipt.update(returncode=completed.returncode, stdout=actual_text(completed.stdout),
                       stderr=actual_text(completed.stderr), timed_out=False)
    except subprocess.TimeoutExpired as exc:
        receipt.update(returncode=None, stdout=actual_text(exc.stdout), stderr=actual_text(exc.stderr),
                       timed_out=True, exception_type=type(exc).__name__,
                       subprocess_run_killed_and_reaped=True)
    except BaseException as exc:
        receipt.update(returncode=None, stdout=None, stderr=None, timed_out=False,
                       exception_type=type(exc).__name__, exception=str(exc))
        raise
    finally:
        ALLOWED_COMMAND = None
        receipt['elapsed_seconds'] = time.monotonic() - begin
        write_json(output / (part.upper() + '_TOOLS.json'), receipt)
    parent_budget()
    need(receipt['returncode'] == 0 and not receipt['timed_out'], 'child failed: ' + part)
    lines = receipt['stdout'].splitlines()
    need(bool(lines), 'child terminal JSON absent')
    terminal = json.loads(lines[-1])
    report = read_report(report_path)
    need(report['schema'] == 'UPSTREAM279_SYNTHETIC_MEMORY_V1' and
         report['status'] == terminal['status'] == 'PASS' and report['part'] == part and
         report['shared_deadline'] == DEADLINE and terminal['terminal_exit_code'] == 0,
         'child report/terminal identity or status')
    need(report['limits'] == dict(seconds=300, rss_bytes=CHILD_BYTES, threads=1), 'child limits changed')
    need(report['tests_run'] == count and all(report[key] == 0 for key in
         ('failures', 'errors', 'skipped', 'expected_failures', 'unexpected_successes')),
         'child test coverage/status')
    need(report['original_modules_unchanged'] is True and report['source_pins_unchanged'] is True and
         report['prohibited_process_events'] == [] and report['transport_started'] is False and
         report['original_host_verification_called'] is False, 'child provenance or no-process gate')
    for key in ('elapsed_seconds', 'final_elapsed_seconds'):
        value = terminal[key]
        need(type(value) in (int, float) and math.isfinite(value) and 0 <= value < SECONDS,
             'child elapsed bound')
    peak = terminal['final_peak_rss_bytes']
    need(type(peak) is int and 0 < peak < CHILD_BYTES and
         report['peak_rss_bytes'] <= peak and terminal['peak_rss_bytes'] == report['peak_rss_bytes'],
         'child cumulative RSS bound')
    need(report['elapsed_seconds'] == terminal['elapsed_seconds'] and
         report['observed'] == terminal['observed'], 'child terminal/report mismatch')
    need(report['entry_source_pins'] == [source_pins[str(FACTORY)], source_pins[str(CHILD)]],
         'child execution source identity')
    ids = report['executed_test_ids']
    original = report['proof']['original_test_ids']
    need(len(ids) == len(set(ids)) == count and len(original) == len(set(original)) == 68 and
         report['proof']['original_test_count'] == 68 and
         report['proof']['case']['reverse_ast_exact'] is True and
         report['proof']['case']['original_assertions_preserved'] is True,
         'test identities or original assertion preservation')
    if part == 'gap':
        need(ids == [report['proof']['derived_case_id']] and report['observed']['requested_inner_iterations'] == 81
             and report['observed']['completed_blocks'] == 67 and
             report['observed']['scientific_readback_granted'] is False, 'complete original 81-inner case')
    summary = dict(phase=part, tests_run=count, executed_test_ids=ids,
                   report_pin=pin(report_path), tools_pin=pin(output / (part.upper() + '_TOOLS.json')),
                   actual_returncode=receipt['returncode'], terminal=terminal)
    return summary, original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    temporary = None
    if args.output_dir is None:
        temporary = tempfile.TemporaryDirectory(prefix='spot-synthetic-memory-')
        output = Path(temporary.name).resolve()
    else:
        need(not args.output_dir.is_symlink(), 'output directory symlink')
        output = args.output_dir.absolute()
        output.mkdir(parents=True, exist_ok=True)
    names = ['SUITE.json'] + [part.upper() + suffix for part, _ in PHASES for suffix in ('.json', '_TOOLS.json')]
    need(all(not (output / name).exists() and not (output / name).is_symlink() for name in names),
         'existing evidence must not be overwritten')
    baseline = args.baseline.resolve() if args.baseline else None
    code = 1
    phases = []
    report = dict(schema='UPSTREAM279_SYNTHETIC_MEMORY_SUITE_V1', status='FAIL',
                  limits=dict(seconds=300, aggregate_rss_bytes=TOTAL_BYTES,
                              parent_rss_bytes=PARENT_BYTES, child_rss_bytes=CHILD_BYTES, threads=1),
                  shared_deadline=DEADLINE, transport_started=False,
                  original_host_verification_called=False, sequential_fresh_children=True,
                  acceptance_requires_terminal_exit_zero=True, phases=phases)
    sys.addaudithook(prohibit)
    signal.signal(signal.SIGALRM, lambda *_: parent_budget())
    signal.setitimer(signal.ITIMER_REAL, .05, .05)
    try:
        parent_budget()
        sources = {str(path): pin(path) for path in (Path(__file__).resolve(), CHILD, FACTORY)}
        baseline_pin = pin(baseline) if baseline else None
        original_ids = None
        for part, count in PHASES:
            phase, ids = run_phase(part, count, output, baseline, sources)
            phases.append(phase)
            need(original_ids is None or ids == original_ids, 'original inventory differs across children')
            original_ids = ids
        gap, rest, checks = [set(phase['executed_test_ids']) for phase in phases]
        need(not gap & rest and gap | rest == set(original_ids) and
             not checks & (gap | rest) and sum(phase['tests_run'] for phase in phases) == 89,
             'original 68-test coverage overlaps or is incomplete')
        need(all(pin(path) == expected for path, expected in sources.items()) and
             (baseline is None or pin(baseline) == baseline_pin), 'entry or baseline changed')
        need(len(PROCESS_EVENTS) == 3 and all(event['permitted'] for event in PROCESS_EVENTS),
             'exactly three approved child launches required')
        elapsed, peak = parent_budget()
        combined = peak + max(phase['terminal']['final_peak_rss_bytes'] for phase in phases)
        need(combined < TOTAL_BYTES, 'aggregate 512MiB limit')
        report.update(status='PASS', tests_run=89, original_test_ids=original_ids,
                      original_test_count=68, original_coverage_exact=True, source_pins=list(sources.values()),
                      baseline_pin=baseline_pin, conservative_combined_peak_rss_bytes=combined,
                      elapsed_seconds=elapsed, parent_peak_rss_bytes=peak)
        code = 0
    except BaseException as exc:
        report.update(exception_type=type(exc).__name__, exception=str(exc))
        print(f'{type(exc).__name__}: {exc}', file=sys.stderr)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report['process_events'] = PROCESS_EVENTS
        write_json(output / 'SUITE.json', report)
        if temporary is not None:
            temporary.cleanup()
        terminal = dict(status='FAIL', terminal_exit_code=1)
        try:
            elapsed, peak = parent_budget()
            combined = peak + max((phase['terminal']['final_peak_rss_bytes'] for phase in phases), default=0)
            need(combined < TOTAL_BYTES, 'final aggregate 512MiB limit')
            terminal.update(status='PASS' if code == 0 else 'FAIL', terminal_exit_code=code,
                            final_elapsed_seconds=elapsed, final_parent_peak_rss_bytes=peak,
                            conservative_combined_peak_rss_bytes=combined,
                            tests_run=sum(phase['tests_run'] for phase in phases))
        except BaseException as exc:
            code = 1
            terminal.update(exception_type=type(exc).__name__, exception=str(exc))
        print(json.dumps(terminal, sort_keys=True, allow_nan=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
