"""Source/resource checks and bounded native manufactured validation only.

No full source export, production build, initialization or Dragon launcher.
The inherited PLAN is data; its consumed execution grant is never reused.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import importlib
import io
import json
import os
from pathlib import Path
import signal
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNTIME = ROOT/'runtime/a1b2a3'
sys.path[:0] = [str(HERE), str(RUNTIME)]
import a1b2a3_prefix_execution as host
import a1b2a3_prefix_forward_design as design
import a1b2a3_prefix_forward_resources as resources
import a1b2a3_prefix_forward_runner as runner_module

PYTHON_SOURCES = (*design.SOURCES, *(HERE/name for name in (
    'a1b2a3_prefix_forward_resources.py','test_a1b2a3_prefix_forward_resources.py',
    'a1b2a3_prefix_forward_runner.py','test_a1b2a3_prefix_forward_runner.py',
    'a1b2a3_prefix_forward_validation.py')), *(RUNTIME/name for name in (
    'prefix_forward_build.py','test_prefix_forward_build.py',
    'test_prefix_forward_diagnostic.py','test_prefix_forward_step.py',
    'test_prefix_forward_group_solver.py')))
NATIVE_SOURCES = (*(RUNTIME/name for name in (
    'equation_kernel.f90','equation_diagnostic.f90','prefix_forward_kernel.f90',
    'prefix_forward_diagnostic.f90','prefix_forward_step.f90','overlay/SPOT1P64.f90')),
    ROOT/'Utilib/src/ALSBD.f')
PURE_MODULES = (*host.TEST_MODULES, 'test_a1b2a3_prefix_roundoff_review',
    'test_a1b2a3_prefix_mechanism','test_a1b2a3_prefix_forward_model',
    'test_prefix_forward_build','test_a1b2a3_prefix_forward_resources',
    'test_a1b2a3_prefix_forward_runner')
NATIVE_MODULES = ('test_prefix_forward_step','test_prefix_forward_diagnostic',
                  'test_prefix_forward_group_solver')


def write_json(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    host.need(len(raw) < 24*2**20, 'bounded uncompressed validation report')
    packed = gzip.compress(raw, mtime=0)
    usage=resources.envelope_usage()
    host.need(sum(usage.values())+len(packed)<resources.SOURCE_EVIDENCE_BOUND,
              'new evidence must fit shared source/raw-log/evidence allowance')
    host.need(host.tree_bytes(path.parent)+len(packed) < 2*2**20 and
              host.tree_bytes(host.OUT)+len(packed) < host.LIMITS['output_bytes'],
              'report must fit existing evidence and output envelopes')
    with path.open('xb') as stream:
        stream.write(packed);stream.flush();os.fsync(stream.fileno())
    resources.envelope_usage()
    host.need(host.tree_bytes(path.parent)<2*2**20 and host.tree_bytes(host.OUT)<host.LIMITS['output_bytes'],
              'post-publication evidence/output bounds')
    return host.pin(path)


def all_resources(check):
    return resources.collect(check, owner_started=STARTED,
        python_sources=PYTHON_SOURCES, native_sources=NATIVE_SOURCES)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', required=True, help='fresh directory name under existing output')
    parser.add_argument('--mode', choices=('preflight','validate'), default='preflight')
    args=parser.parse_args()
    host.need(Path(args.evidence).name==args.evidence and args.evidence.startswith('PREFIX_FORWARD_NATIVE_'),
              'fresh flat prefix-forward evidence directory')
    host.need(sys.dont_write_bytecode and sys.flags.no_user_site and sys.flags.no_site,
              'Python -B -s -S required')
    host.need(all(os.environ.get(k)=='1' for k in runner_module.THREADS), 'single-thread environment')
    output=host.OUT/args.evidence; work=host.OUT/(args.evidence+'_WORK')
    host.need(not os.path.lexists(output) and not os.path.lexists(work), 'exclusive new evidence/work')
    output.mkdir(); work.mkdir()
    tempfile.tempdir=str(work); os.environ['TMPDIR']=str(work)
    check=host.Budget(started=STARTED)
    runner=runner_module.ScopedRunner(work,output,started=STARTED)
    original_runner_check=runner.check
    envelope_peak=dict(candidate_evidence_bytes=0,generated_source_bytes=0,combined_source_bytes=0)
    live_base=None
    def bounded_check(*_):
        original_runner_check();check()
        unlinked=getattr(runner,'open_unlinked_bytes',0)
        current=resources.envelope_usage(work,products=runner.products,open_unlinked_bytes=unlinked)
        for key,value in current.items(): envelope_peak[key]=max(envelope_peak[key],value)
        envelope_peak['combined_source_bytes']=max(envelope_peak['combined_source_bytes'],sum(current.values()))
        if live_base is not None:
            base=live_base['original_python_accounting']
            live=host.accounting.light_usage(base,output_bytes=host.tree_bytes(host.OUT),
                control_bytes=host.tree_bytes(host.C),filesystem_free_bytes=shutil.disk_usage(ROOT).free,
                open_unlinked_bytes=unlinked,log_bytes=0)
            host.need(all(live['gates'].values()),'live free/output/FD resources refused')
            host.need(live['values']['projected_fresh_bytes']+live_base['additional_native_source_bytes']
                      <host.accounting.CAPS['fresh_cap_bytes'],'live native extension exceeds disk cap')
    runner.check=bounded_check
    def before_evidence_write(size):
        host.need(type(size) is int and size>=0,'explicit packed evidence size')
        bounded_check()
        usage=resources.envelope_usage(work,products=runner.products,
            open_unlinked_bytes=runner.open_unlinked_bytes)
        host.need(sum(usage.values())+size<resources.SOURCE_EVIDENCE_BOUND,
                  'new compressed evidence exceeds shared pool before write')
    runner.before_evidence_write=before_evidence_write
    before=None; after=None; binding=None; derivation=None; failure=None
    counts=[]; initial_pins={}; final_cleanup=None; result=None; saved_outer_check=None
    buffer=io.StringIO()
    host.need(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0), 'no existing owner alarm')
    previous=signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(
        TimeoutError('290s shared validation work limit; 300s total including finalization')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,290-(time.monotonic()-STARTED)))
    process_guard=runner.process_guard();process_guard.__enter__()
    try:
        modules={name:importlib.import_module(name) for name in (*PURE_MODULES,*NATIVE_MODULES)}
        saved_outer_check=modules['test_a1b2a3_prefix_mechanism'].OUTER_BUDGET_CHECK
        modules['test_a1b2a3_prefix_mechanism'].OUTER_BUDGET_CHECK=check
        binding=design.offline_binding(host,check)
        prior_pin=host.pin(host.OUT/'PREFIX_FORWARD_DESIGN_20261030.json.gz',check)
        host.need(prior_pin['sha256']=='c99f95d101b08c911204ed1d84534a9a8e31f3792de42b18d90844e44bcb11ba',
                  'frozen design required')
        prior=host.load(prior_pin,check,cap=16*2**20)
        for pin in prior['source_pins'].values(): host.verify(pin,check)
        initial_pins={str(p):host.pin(p,check) for p in (*PYTHON_SOURCES,*NATIVE_SOURCES)}
        before=all_resources(check)
        live_base=before
        # No physical process is possible while the pure source suite runs.
        suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(modules[n]) for n in PURE_MODULES)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(modules['test_prefix_forward_diagnostic'].PureTests))
        ids=runner_module.previous.suite_ids(suite)
        result=unittest.TextTestRunner(stream=buffer,verbosity=2,
            resultclass=runner_module.previous.RecordingResult).run(suite)
        counts.append(dict(kind='pure',declared=ids,executed=result.started_case_ids,
            count=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped)))
        host.need(result.wasSuccessful() and not result.skipped and result.started_case_ids==ids,
                  'complete pure suite without omission')
        builder=importlib.import_module('prefix_forward_build')
        derivation={}
        for mode in builder.MODES:
            manifest,changed,proof=builder.source_plan(mode)
            derivation[mode]=dict(summary=manifest['summary'],proof=proof,protocol=builder.protocol(mode),
                derived_source_pins={name:dict(size_bytes=len(raw),sha256=builder.sha_bytes(raw))
                                     for name,raw in changed.items()})
        if args.mode=='validate':
            for p in runner_module.RUNTIME_SOURCES:
                runner.register_source(p,initial_pins[str(p)])
            def register(path, *, role):
                host.need(role in ('manufactured-group-kernel','manufactured-diagnostic','manufactured-step'),
                          'explicit manufactured source role')
                return runner.register_source(path,runner_module.strict_pin(path))
            for name in NATIVE_MODULES:
                modules[name].RUN_COMMAND=runner.run
                modules[name].REGISTER_SOURCE=register
            runner.sample() # prove actual ps permission before any compiler/test child.
            suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(modules[n].NativeTests)
                if n=='test_prefix_forward_diagnostic' else unittest.defaultTestLoader.loadTestsFromModule(modules[n])
                for n in NATIVE_MODULES)
            ids=runner_module.previous.suite_ids(suite)
            result=unittest.TextTestRunner(stream=buffer,verbosity=2,
                resultclass=runner_module.previous.RecordingResult).run(suite)
            counts.append(dict(kind='native_manufactured',declared=ids,executed=result.started_case_ids,
                count=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped)))
            host.need(result.wasSuccessful() and not result.skipped and result.started_case_ids==ids,
                      'complete native manufactured suite without omission')
            runner.sample()
        for pin in initial_pins.values(): host.verify(pin,check)
        after=all_resources(check)
        runner.check()
    except BaseException as error:
        failure=runner_module.previous.error_record(error)
    finally:
        with runner_module.previous.blocked_alarm():
            try:
                final_cleanup=runner.close_active('owner_finally')
                if final_cleanup is not None and not final_cleanup['cleanup_complete']:
                    failure=failure or dict(type='CleanupIncomplete',message='owned child not independently closed')
            except BaseException as error:
                failure=failure or runner_module.previous.error_record(error)
            signal.setitimer(signal.ITIMER_REAL,0)
            if signal.SIGALRM in signal.sigpending():
                signal.sigwait({signal.SIGALRM})
                failure=failure or dict(type='TimeoutError',message='deadline reached during closeout')
            signal.signal(signal.SIGALRM,previous)
            if 'modules' in locals():
                modules['test_a1b2a3_prefix_mechanism'].OUTER_BUDGET_CHECK=saved_outer_check
            process_guard.__exit__(None,None,None)
    # Tests own exact temporary fixtures. No blanket removal of failed evidence.
    if not any(work.iterdir()): work.rmdir()
    elapsed=time.monotonic()-STARTED
    if elapsed>=299: failure=failure or dict(type='TimeoutError',message='final publication margin exceeded')
    report=dict(schema='SPOT_PREFIX_FORWARD_NATIVE_VALIDATION_V1',
        status=('PASS_SOURCE_RESOURCE_PREFLIGHT' if args.mode=='preflight' else 'PASS_NATIVE_MANUFACTURED_ONLY')
               if failure is None else 'FAIL_RETAINED',
        mode=args.mode,failure=failure,source_pins=initial_pins,
        offline_binding=binding,current_manufactured_environment=runner.environment,
        source_derivation=derivation,pre_resources=before,post_resources=after,
        tests=counts,test_output=buffer.getvalue(),commands=runner.commands,
        registered_native_sources={str(p):v for p,v in runner.sources.items()},
        compiler_pin=runner.compiler_pin,ps_pin=runner.ps_pin,cleanup_history=runner.history,
        final_cleanup=final_cleanup,active_child_unresolved=runner.active is not None or runner.pending_process is not None,
        process_audit_events=runner.audit_events,sampled_peak_rows=runner.sampled_rows,
        sampled_peak_bytes=runner.sampled_peak,conservative_peak_tree_bytes=runner.peak,
        peak_open_unlinked_bytes=getattr(runner,'peak_open_unlinked_bytes',0),
        elapsed_seconds_before_publication=elapsed,peak_work_bytes=runner.peak_work_bytes,
        peak_evidence_bytes=runner.peak_evidence_bytes,work_removed=not work.exists(),
        candidate_source_evidence_peaks=envelope_peak,
        limits=dict(host_seconds=300,work_seconds=290,child_wall_cpu_seconds=20,
                    rss_bytes=512*2**20,threads=1,disk_bytes=35*2**27,source_bytes=100*2**20),
        physical_input_used=False,transport_started=False,initialization_started=False,
        production_runtime_built=False,full_build_admitted=False,formal_plan_created=False,
        execution_admitted=False,scientific_acceptance='INDETERMINATE',
        actual_group_kernel_linked=any('observed_group.f90' in ' '.join(r['argv']) for r in runner.commands),
        qualification='manufactured source timing and group-kernel equivalence only; no 370-group physical result')
    pin=write_json(output/'REPORT.json.gz',report)
    host.need(time.monotonic()-STARTED<300,'300s complete Host bound')
    print(json.dumps(dict(status=report['status'],report_pin=pin,tests=sum(x['count'] for x in counts),
        elapsed_seconds=time.monotonic()-STARTED,peak_tree_bytes=runner.peak,
        transport_started=False,production_runtime_built=False)))
    if failure: print(buffer.getvalue()[-16000:],file=sys.stderr)
    return int(failure is not None)


if __name__=='__main__': raise SystemExit(main())
