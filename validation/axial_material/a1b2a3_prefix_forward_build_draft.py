"""Childless build proposal; no export, native launch or authorization."""
from __future__ import annotations
import time
STARTED=time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import unittest
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RUNTIME=ROOT/'runtime/a1b2a3'
sys.path[:0]=[str(HERE),str(RUNTIME)]
import a1b2a3_prefix_forward_validation as validation
from a1b2a3_prefix_forward_validation import host,design,resources
import a1b2a3_prefix_forward_build_resources as proposed
import prefix_forward_recipe as recipe

NEW_SOURCES=(Path(__file__),HERE/'a1b2a3_prefix_forward_build_resources.py',
  HERE/'test_a1b2a3_prefix_forward_build_resources.py',
  RUNTIME/'prefix_forward_recipe.py',RUNTIME/'test_prefix_forward_recipe.py')
PYTHON_SOURCES=(*validation.PYTHON_SOURCES,HERE/'a1b2a3_prefix_forward_closeout.py',
  ROOT/'script/make_depend.py',*NEW_SOURCES)
PATHS=dict(export='/private/tmp/a1b2a3-prefix-forward-export-20261031-01',
  build='/private/tmp/a1b2a3-prefix-forward-build-20261031-01',
  candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-forward-runtime-20261031'),
  control=str(ROOT/'validation/artifacts/a1b2a3-prefix-forward-build-20261031'))
NATIVE_REPORT=host.OUT/'PREFIX_FORWARD_NATIVE_20261031_VALIDATE02/REPORT.json.gz'
NATIVE_SHA='1f5205e7575d90cb8844d4fa7e77eb629286beba80c2a06cf20168d457afb2ad'
RETENTION=host.OUT/'PREFIX_FORWARD_CANDIDATE_RETENTION_20261031.json.gz'
RETENTION_SHA='a202951a36564c76a09b1c43287c2547e97e5b50c9ebfd5cfd41911f2461301e'


def raw(value):
  return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def terminal_check(tool,pin):
  host.need(tool['terminal']['exit_code']==0,'actual zero terminal exit')
  value=json.loads(tool['terminal']['output'].strip())
  host.need(value['status']=='PASS_NATIVE_MANUFACTURED_ONLY' and
    host.exact(value['report_pin'],pin) and value['tests']==611 and
    value['transport_started'] is False and value['production_runtime_built'] is False,
    'exact actual terminal report identity')


def current_gates(value):
  host.need(all(value['gates'].values()),'current preparation exceeds existing caps')


class DraftTests(unittest.TestCase):
  def test_terminal_identity(self):
    p={'sha256':'a'};v=dict(status='PASS_NATIVE_MANUFACTURED_ONLY',report_pin=p,
      tests=611,transport_started=False,production_runtime_built=False)
    t=dict(terminal=dict(exit_code=0,output=json.dumps(v)))
    terminal_check(t,p)
    with self.assertRaises(Exception):terminal_check(t,{'sha256':'b'})
    t['terminal']['exit_code']=2
    with self.assertRaises(Exception):terminal_check(t,p)
  def test_current_caps(self):
    current_gates({'gates':{'source':True}})
    with self.assertRaises(Exception):current_gates({'gates':{'source':False}})
  def test_finalization_margin(self):
    b=host.Budget(started=0)
    with patch.object(host.time,'monotonic',return_value=291):
      with self.assertRaises(Exception):b.host_only()
      b.finalizing=True;b.host_only()
    with patch.object(host.time,'monotonic',return_value=299):
      with self.assertRaises(Exception):b.host_only()


def publish(path,value,check):
  data=gzip.compress(raw(value),mtime=0)
  host.need(path.parent==host.OUT and path.name.startswith('PREFIX_FORWARD_CANDIDATE_') and
    path.name.endswith('.json.gz') and not os.path.lexists(path),'exclusive proposal evidence required')
  usage=resources.envelope_usage()
  host.need(sum(usage.values())+len(data)<resources.SOURCE_EVIDENCE_BOUND and
    host.tree_bytes(host.OUT)+len(data)<host.LIMITS['output_bytes'],'existing evidence/output cap')
  check()
  with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
  resources.envelope_usage();return host.pin(path,check)


def prior_evidence(check):
  p=host.pin(NATIVE_REPORT,check)
  host.need(p['sha256']==NATIVE_SHA,'frozen 611-check manufactured report')
  tool_pin=host.pin(NATIVE_REPORT.parent/'TOOL_RETURN.json',check)
  tool=host.load(tool_pin,check)
  terminal_check(tool,p)
  rp=host.pin(RETENTION,check)
  host.need(rp['sha256']==RETENTION_SHA,'frozen complete candidate retention')
  saved=host.load(rp,check,cap=2**20)
  host.need(host.exact(saved['final_report_pin'],p) and
    host.exact(saved['all_backup_source_pins'][tool_pin['path']],tool_pin),'frozen terminal/report pins')
  for pin in saved['resources']['source_pins'].values():host.verify(pin,check)
  host.verify(saved['backup_pin'],check)
  return dict(manufactured_report_pin=p,terminal_pin=tool_pin,retention_pin=rp,
    backup_pin=saved['backup_pin'],inherited_sources=len(saved['resources']['source_pins']),
    manufactured_tests=611,native_tests_repeated=False)


def collect(check):
  base=host.accounting.collect_evidence(check,owner_started=STARTED,
    extra_sources=PYTHON_SOURCES,phase='output-present')
  pins={str(p):host.pin(p,check) for p in validation.NATIVE_SOURCES}
  current=resources.extend(base,pins,root=ROOT)
  current['current_candidate_envelopes']=resources.envelope_usage()
  for pin in current['source_pins'].values():host.verify(pin,check)
  return current


def main():
  parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
  parser.add_argument('--report',required=True)
  args=parser.parse_args()
  path=host.OUT/args.report
  host.need(Path(args.report).name==args.report and not os.path.lexists(path),'fresh flat report name')
  host.need(sys.dont_write_bytecode and sys.flags.no_user_site and sys.flags.no_site,'Python -B -s -S required')
  host.need(all(os.environ.get(k)=='1' for k in validation.runner_module.THREADS),'five thread caps')
  check=host.Budget(started=STARTED)
  work=host.OUT/(args.report+'_WORK')
  host.need(not work.exists(),'fresh test work');work.mkdir()
  tempfile.tempdir=str(work)
  host.need(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),'no existing owner alarm')
  old=signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('shared owner deadline')))
  signal.setitimer(signal.ITIMER_REAL,max(.001,290-(time.monotonic()-STARTED)))
  sys.addaudithook(host.ban_process)
  report=dict(schema='SPOT_PREFIX_FORWARD_FULL_BUILD_DRAFT_V1',status='FAILED_DRAFT',
    proposed_paths=PATHS,transport_started=False,initialization_started=False,
    production_build_started=False,authorization_checked=False,build_admitted=False,
    current_host_runtime_binding_admitted=False,execution_admitted=False)
  buffer=io.StringIO()
  try:
    report['prior_evidence']=prior_evidence(check)
    names=(*validation.PURE_MODULES,'test_prefix_forward_recipe',
       'test_a1b2a3_prefix_forward_build_resources','test_prefix_forward_diagnostic')
    modules={name:importlib.import_module(name) for name in names}
    modules['test_a1b2a3_prefix_mechanism'].OUTER_BUDGET_CHECK=check
    report['offline_host']=design.offline_binding(host,check)
    for value in PATHS.values():
      host.need(not os.path.lexists(value),'fresh build role already exists: '+value)
    report['new_scopes_observed_absent']=dict(PATHS)
    import a1b2a3_prefix_build_gate as gate
    tools,aliases=gate.tools_now(check)
    report['tools']=dict(pins=tools,aliases=aliases,invoked=False)
    before=collect(check)
    current_gates(before)
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(modules[n])
      for n in names if n!='test_prefix_forward_diagnostic')
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(modules['test_prefix_forward_diagnostic'].PureTests))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(DraftTests))
    ids=validation.runner_module.previous.suite_ids(suite)
    result=unittest.TextTestRunner(stream=buffer,verbosity=2,
      resultclass=validation.runner_module.previous.RecordingResult).run(suite)
    report['tests']=dict(declared=ids,executed=result.started_case_ids,count=result.testsRun,
      failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),detail=buffer.getvalue())
    host.need(result.wasSuccessful() and not result.skipped and ids==result.started_case_ids,
      'all declared pure checks must pass')
    report['recipe']=recipe.plan(aliases,PATHS['build'],aliases['python'],mode='first-forward-prefix')
    after=collect(check)
    current_gates(after)
    host.need(host.exact(before['source_pins'],after['source_pins']),'source closure changed')
    report['source_pins']=after['source_pins']
    report['retained_basis']=dict(root_paths=after['root_paths'],values=after['values'],
      old_gates=after['gates'],candidate_pool=after['current_candidate_envelopes'],
      source_count=len(after['source_pins']),full_measurement_sha256=hashlib.sha256(raw(after)).hexdigest(),
      frozen_basis_pins=after['original_python_accounting']['evidence_pins'])
    report['proposal']=proposed.project(after,new_paths=PATHS)
    host.need(all(report['proposal']['proposal_gates'].values()),'proposed full ledger refused')
    report['implementation_boundary']=dict(
      complete_build_recipe_ready=True,production_worker_and_new_binding_entry_ready=False,
      future_implementation_reserve_bytes=2**20,
      missing=['scoped supervisor/worker','forward binding validator','formal preparation'],
      future_transport_seconds=20,future_attempts_authorized=0)
    report['status']='PASS_FULL_BUILD_PROPOSAL_AUTHORIZATION_REQUIRED'
  except BaseException as error:
    check.finalizing=True
    signal.setitimer(signal.ITIMER_REAL,max(.001,299-(time.monotonic()-STARTED)))
    report['failure']=dict(type=type(error).__name__,message=str(error))
    report['new_source_snapshot']={}
    for p in NEW_SOURCES:
      try:
        check();host.need(p.stat().st_size<32768,'bounded failure source')
        report['new_source_snapshot'][str(p)]=p.read_text()
      except BaseException as e:report['new_source_snapshot'][str(p)]={'error':repr(e)}
    report.setdefault('test_detail',buffer.getvalue())
  try:
    report['owner']=check.facts()
    rp=publish(path,report,check)
    print(json.dumps(dict(status=report['status'],report_pin=rp,
      tests=report.get('tests',{}).get('count'),
      forecast=report.get('proposal',{}).get('values'),
      proposed_caps=report.get('proposal',{}).get('proposed_caps'),
      owner=report['owner'],failure=report.get('failure'),transport_started=False),sort_keys=True))
    return 0 if report['status'].startswith('PASS_') else 2
  finally:
    if not any(work.iterdir()):work.rmdir()
    signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,old)


if __name__=='__main__':raise SystemExit(main())
