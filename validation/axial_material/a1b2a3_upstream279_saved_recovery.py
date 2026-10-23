#!/usr/bin/env python3
"""Saved-only recovery with explicit parser lifetime derivation; no old code is changed."""
import time
STARTED = time.monotonic()
import argparse, ast, hashlib, importlib, inspect, json, os, platform, resource, stat, sys
from pathlib import Path

ROOT = Path('${SPOT_ROOT}')
SOURCE = ROOT / 'validation/axial_material'
C = ROOT / 'validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024'
T = Path('/private/tmp/spot-upstream279-saved-recovery-20261024')
DRIVER = 'a1b2a3_upstream279_saved_recovery.py'
READER = 'a1b2a3_saved_readback_liveness.py'
OLD_C = ROOT / 'validation/artifacts/a1b2a3-axial-upstream279-plan-20261023'
OLD_O = ROOT / 'validation/artifacts/a1b2a3-axial-upstream279-test-20261023'
HOST_SHA = '20bc2ecf4a30bfd90c3ec34f7078cd046102e17e8cb74558fe7f5cc62e9a0c24'
FD_SHA = 'd297ebcf41e2e2b5d886c48206fbe93375dde85cab79ea3713d1be351f9e597b'
PLAN_SHA = 'd89a5d16268fe941253c47c2c43065f8df362344ca645714e89c0ac5816e3a46'
RESULT_SHA = '321c049ffa189c910c2979052a86caa9a19699b6ba6705fc81e4c735797c03ea'
ADMISSION_SHA = 'e403fe141dcc87e6543efacb238c62487490862c7922efa84d23b7ecfc5d3211'
PREFIXED = frozenset('CONTEXT FRESH_BUDGET_BYTES OUT QUALIFICATION RESOURCE_POLICY RESULT contract exact_canonical_json_equal inventory make_resources owner_budget pf preserved read_result readback source_review stage_evidence time upstream279 upstream279_fd validate_plan validate_result'.split())
ORIGINAL_PARSE = 'h.upstream279.parse(h.upstream279.read_log(log_path))'
DERIVED_PARSE = 'derived_parse(h.upstream279.read_log(log_path))'
PID, PARENT = os.getpid(), os.getppid()
PROCESS_EVENTS, PHASES = [], []
UNCHANGED = None


def need(value, message):
  if not value:
    raise RuntimeError(message)


def budget(label=None):
  elapsed = time.monotonic() - STARTED
  peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
  need(elapsed < 300 and peak < 512 * 2**20, 'whole-process 300s/512MiB cap')
  need(os.getpid() == PID and os.getppid() == PARENT, 'process identity changed')
  if label:
    PHASES.append(dict(stage=label, elapsed_seconds=elapsed, peak_rss_bytes=peak))
  return elapsed, peak


def prohibit(event, args):
  if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.system')) or event in {'os.fork', 'os.forkpty', 'os.posix_spawn'}:
    PROCESS_EVENTS.append(event)
    raise RuntimeError('saved-only process execution prohibited')


def identity(info):
  return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def pin(path, expected=None):
  path = Path(path)
  need(path.is_absolute() and '..' not in path.parts, 'absolute pin path')
  for part in (path, *path.parents):
    need(not part.is_symlink(), 'symlink pin')
  with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
    before = os.fstat(stream.fileno())
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'single-link regular pin')
    digest, count = hashlib.sha256(), 0
    while chunk := stream.read(65536):
      digest.update(chunk); count += len(chunk); budget()
    need(identity(before) == identity(os.fstat(stream.fileno())) == identity(path.lstat()) and count == before.st_size, 'pin changed during read')
  result = dict(path=str(path), size_bytes=count, sha256=digest.hexdigest(), identity=identity(before))
  need(expected is None or result == expected, 'full pin mismatch: ' + str(path))
  return result


def metadata(p):
  pin(p['path'], p)
  need(p['size_bytes'] < 16 * 2**20, 'metadata bound')
  data = Path(p['path']).read_bytes()
  need(len(data) == p['size_bytes'] and hashlib.sha256(data).hexdigest() == p['sha256'], 'metadata changed')
  pin(p['path'], p)
  return json.loads(data)


def ast_proof(h):
  original = ast.parse(inspect.getsource(h.verify)).body[0]
  repaired = ast.parse(inspect.getsource(verify_repaired)).body[0]
  signature = ast.parse(inspect.getsource(h.verify)).body[0].args
  signature.args.insert(0, ast.arg(arg='h'))
  signature.args.append(ast.arg(arg='derived_parse'))
  need(ast.dump(repaired.args) == ast.dump(signature), 'repair signature')
  replacement=ast.parse(DERIVED_PARSE,mode='eval').body
  restored=ast.parse(ORIGINAL_PARSE,mode='eval').body
  candidates=[n for n in ast.walk(repaired) if isinstance(n,ast.Try) and len(n.body)==1 and
    isinstance(n.body[0],ast.Assign) and ast.dump(n.body[0].value)==ast.dump(replacement)]
  need(len(candidates)==1,'one diagnostic parse try')
  branch=candidates[0]
  need(len(branch.orelse)==2 and ast.dump(branch.orelse[-1])==ast.dump(ast.parse('del diagnostic').body[0]),
    'release only after successful exact comparison')
  end=branch.orelse[-1].lineno
  need(not any(isinstance(n,ast.Name) and n.id=='diagnostic' and isinstance(n.ctx,ast.Load) and
    n.lineno>end for n in ast.walk(repaired)),'released diagnostic still used')
  branch.orelse.pop()
  class Reverse(ast.NodeTransformer):
    count=0
    def visit_Call(self,node):
      if ast.dump(node)==ast.dump(replacement):
        self.count+=1
        return self.visit(restored)
      return self.generic_visit(node)
    def visit_Attribute(self,node):
      if isinstance(node.value,ast.Name) and node.value.id=='h':
        need(node.attr in PREFIXED and isinstance(node.ctx,ast.Load),'original-global prefix')
        return ast.copy_location(ast.Name(id=node.attr,ctx=ast.Load()),node)
      return self.generic_visit(node)
  reverse=Reverse();repaired=reverse.visit(repaired)
  need(reverse.count==1,'one exact derived parse call')
  repaired.name,repaired.args=original.name,original.args
  need(ast.dump(repaired)==ast.dump(original),'original verify AST differs')
  return dict(original_verify_ast_sha256=hashlib.sha256(ast.dump(original).encode()).hexdigest(),
        replaced_parse_calls=1,removed_dead_diagnostic_deletions=1,diagnostic_dead_after_comparison=True,reverse_derivation_ast_exact=True)


def verify_repaired(h, plan_pin, result_pin, derived_parse):
  started = h.time.monotonic()
  plan, bindings = h.validate_plan(plan_pin, started=started)
  rp, tp = h.source_review(plan_pin, plan)
  h.pf.need(result_pin['path'] == str(h.RESULT), 'fixed result path')
  result = h.read_result(result_pin)
  h.pf.need(h.pf.same_json(result['plan_pin'], plan_pin) and h.pf.same_json(result['predecessor_result_pin'], plan['predecessor_result_pin']) and h.pf.same_json(result['source_review_pin'], rp) and h.pf.same_json(result['source_review_tools_pin'], tp) and h.pf.same_json(result['resource_policy'], h.RESOURCE_POLICY) and h.pf.same_json(result['alias_contract'], plan['alias_contract']), 'result provenance')
  h.validate_result(result, plan, h.inventory(h.OUT, exclude=(h.RESULT,)))
  h.pf.verify_pins(list(result['output_pins'].values()))
  claim = h.pf.read_json(result['output_pins'][str(h.OUT / 'EXECUTION_CLAIM.json')])
  h.upstream279_fd.validate_claim(claim, plan_pin, plan)
  h.pf.need(h.pf.same_json(claim['rss_permission_preflight'], result['rss_permission_preflight']), 'saved same-process probe differs')
  log_path = h.CONTEXT / 'axial.log'
  if log_path.exists():
    try:
      diagnostic = derived_parse(h.upstream279.read_log(log_path))
    except Exception as exc:
      h.pf.need(result['diagnostic_error'] == repr(exc) and result['upstream279_diagnostic'] is None and (result['status'] == 'STOPPED_NO_RETRY'), 'honest diagnostic parsing failure')
    else:
      h.pf.need(result['diagnostic_error'] is None and h.exact_canonical_json_equal(diagnostic, result['upstream279_diagnostic'], lambda: h.owner_budget(started)), 'saved upstream279 diagnostics changed')
      del diagnostic
  else:
    h.pf.need(result['upstream279_diagnostic'] is None and result['diagnostic_error'] is None, 'no upstream279 without a log')
  h.preserved(plan['input_pins'])
  h.preserved(result['copied_input_pins'])
  resources = h.make_resources(plan, bindings, started)
  resources.full('readonly_verification')
  if 'initial_system.xsm' in result['copied_input_pins']:
    facts = h.contract.validate(plan['original_deck_pin'], plan['corrected_deck_pin'], result['copied_input_pins']['initial_system.xsm'], checkpoint=resources.checkpoint, bindings=bindings)
    h.pf.need(h.pf.same_json(facts, plan['alias_contract']), 'copied input alias contract')
  if result['actual_stages']:
    path = str(h.OUT / 'AXIAL_UPSTREAM279_ONLY/stages.json')
    h.pf.need(h.pf.same_json(h.pf.read_json(result['output_pins'][path])['stages'], result['actual_stages']), 'original runner records')
    if (h.CONTEXT / 'axial.watchdog.json').exists():
      proof, text = h.stage_evidence(plan, bindings, plan_pin, result['actual_stages'][0], success=bool(result['completed_stages']))
      if result['completed_stages']:
        h.pf.need(h.pf.same_json(proof, result['stage_evidence']), 'actual stage proof changed')
        actual = h.readback.verify_stage('axial', h.CONTEXT, bindings, text, resources.checkpoint)
        h.pf.need(h.pf.same_json(actual, result['scientific_readback']), 'scientific readback changed')
    else:
      h.pf.need(not result['completed_stages'] and result['actual_stages'][0]['status'] != 'PASS', 'completed stage lacks watchdog')
  resources.full('after_readonly_verification')
  h.owner_budget(started)
  h.pf.stable_pin(result_pin['path'], expected=result_pin)
  return dict(schema='A1B2A3_AXIAL_UPSTREAM279_VERIFICATION_V1', status='PASS_SAVED_UPSTREAM279_EVIDENCE', execution_status=result['status'], plan_pin=plan_pin, result_pin=result_pin, fresh_budget_bytes=h.FRESH_BUDGET_BYTES, completed_stages=result['completed_stages'], upstream279_diagnostic=result['upstream279_diagnostic'], diagnostic_error=result['diagnostic_error'], native_started=False, **h.QUALIFICATION)


def package(manifest):
  """Every retained new byte, plus both explicit future reserves, is charged."""
  paths = set()
  for root in (C, T):
    need(root.is_dir() and not root.is_symlink(), 'real work directory')
    for path in root.rglob('*'):
      need(not path.is_symlink(), 'symlink in work package')
      if path.is_file(): paths.add(path)
      else: need(path.is_dir(), 'special work object')
  listed = manifest['work_files']
  need(isinstance(listed, list) and len(listed) == len(set(listed)), 'unique work files')
  for value in listed:
    path = Path(value)
    need(path.is_absolute() and path.parent == SOURCE, 'explicit new repository source path')
    paths.add(path)
  need({SOURCE / DRIVER, SOURCE / READER, SOURCE / ('test_' + READER)} <= paths, 'all new sources/tests charged')
  pins = [pin(path) for path in sorted(paths)]
  total = sum(p['size_bytes'] for p in pins)
  reserve = manifest['mutable_growth_budget_bytes'] + manifest['future_receipts_reserve_bytes']
  need(total + reserve <= manifest['work_budget_bytes'], 'new package exceeds prepaid closing allowance')
  return dict(files=pins, actual_bytes=total, mutable_growth_budget_bytes=manifest['mutable_growth_budget_bytes'],
        future_receipts_reserve_bytes=manifest['future_receipts_reserve_bytes'],
        total_reserved_bytes=total + reserve, prepaid_limit_bytes=131072)


def main():
  global UNCHANGED
  parser = argparse.ArgumentParser(allow_abbrev=False)
  parser.add_argument('--manifest-pin', type=json.loads, required=True)
  mp = parser.parse_args().manifest_pin
  need(Path(mp['path']) == C / 'MANIFEST.json', 'fixed manifest')
  manifest = metadata(mp)
  need(manifest['schema'] == 'A1B2A3_UPSTREAM279_SAVED_RECOVERY_MANIFEST_V2' and manifest['ready'] is True, 'unsealed recovery')
  for key, value in dict(work_budget_bytes=131072, mutable_growth_budget_bytes=4096,
                          future_receipts_reserve_bytes=4096, whole_seconds=300, rss_bytes=512*2**20).items():
    need(type(manifest[key]) is int and manifest[key] == value, 'unchanged resource contract: ' + key)
  fixed = {
    'plan_pin': (OLD_C/'PLAN.json', PLAN_SHA),
    'result_pin': (OLD_O/'RESULT.json', RESULT_SHA),
    'old_host_pin': (SOURCE/'a1b2a3_axial_upstream279.py', HOST_SHA),
    'old_fd_pin': (SOURCE/'a1b2a3_axial_upstream279_fd.py', FD_SHA),
    'prepaid_admission_pin': (OLD_C/'EXTRA_ENTRY_ADMISSION.json', ADMISSION_SHA)}
  for kind, name in [('driver', DRIVER), ('reader', READER)]:
    for scope, folder in [('canonical', SOURCE), ('execution', T)]:
      fixed[scope+'_'+kind+'_pin'] = folder/name, None
  for key, (path, digest) in fixed.items():
    p = manifest[key]
    need(p['path'] == str(path) and (digest is None or p['sha256'] == digest), 'fixed recovery pin: ' + key)
    pin(path, p)
  need(manifest['result_pin']['size_bytes'] == 24632599 < 32*2**20, 'original RESULT size')
  for name in ('driver', 'reader'):
    a, b = (manifest[k + '_' + name + '_pin'] for k in ('canonical', 'execution'))
    need(a['size_bytes'] == b['size_bytes'] and a['sha256'] == b['sha256'], 'actual temporary copy differs')
  need(Path(__file__).absolute() == T/DRIVER, 'execute real temporary copy, without path disguise')
  pin(manifest['baseline_pin']['path'], manifest['baseline_pin'])
  envelope = metadata(manifest['prepaid_admission_pin'])['full_future_resource_envelope']
  need(envelope['projected_fresh_bytes'] == 3239386128 < 3355443200 and
         envelope['projected_source_bytes'] == 8386995 < 8388608 and
         envelope['closing_external_allowance_bytes'] == 131072 and
         envelope['control_ceiling_bytes'] == 2097152 and envelope['full_future_output_bytes'] == 134217728 and
         envelope['original_unconditional_output_source_receipt_cold_metadata_reserves_retained'] is True, 'prepaid full envelope')
  before = package(manifest)
  actual_platform = platform.platform()  # Real discovery, never a fabricated cache.
  sys.addaudithook(prohibit)
  sys.dont_write_bytecode = True
  sys.path.insert(0, str(SOURCE)); sys.path.insert(0, str(T))
  factory=importlib.import_module('a1b2a3_saved_readback_liveness')
  need(Path(factory.__file__).absolute()==T/READER,'real temporary reader factory')
  h = importlib.import_module('a1b2a3_axial_upstream279')
  need(Path(h.__file__).resolve() == Path(manifest['old_host_pin']['path']), 'original Host module')
  need(h.WHOLE_SECONDS == 300 and h.RESULT_METADATA_BOUND == 32*2**20 and h.FRESH_BUDGET_BYTES == 3355443200, 'original Host caps')
  proof = ast_proof(h)
  modules = (h,h.pf,h.upstream279_fd,h.readback,h.guard,
    *(sys.modules['a1b2a3_axial_'+name+'_readback'] for name in factory.CHAIN))
  namespaces = [(m, dict(m.__dict__)) for m in modules]
  functions = [(m, k, f, f.__code__, f.__globals__) for m in modules for k, f in m.__dict__.items()
                 if inspect.isfunction(f)]
  def unchanged():
    return (all(m.__dict__.keys() == saved.keys() and all(m.__dict__[k] is v for k, v in saved.items()) for m, saved in namespaces)
        and all(getattr(m, k) is f and f.__code__ is code and f.__globals__ is ns and
            ns is sys.modules[f.__module__].__dict__ for m, k, f, code, ns in functions))
  old_sources = manifest['old_source_pins']
  plan = metadata(manifest['plan_pin'])
  need(old_sources == plan['source_pins'], 'complete original source pins')
  for p in old_sources.values(): pin(p['path'], p)
  pins={p['path']:p for p in h.pf.full_pins(plan)}
  derived_parse,full_proof=factory.derive_readers(h.upstream279,pins,budget)
  encoded=json.dumps(full_proof,sort_keys=True,separators=(',',':')).encode()
  reader_proof=dict(transformed_layers=14,all_reverse_ast_exact=all(x['reverse_ast_exact'] for x in full_proof['layers']),
    full_proof_sha256=hashlib.sha256(encoded).hexdigest(),full_proof_bytes=len(encoded),original_residual_unchanged=True)
  need(full_proof['transformed_layers']==14 and reader_proof['all_reverse_ast_exact'],'complete reader derivation')
  del encoded,full_proof
  del pins,plan
  need(unchanged(), 'original namespace provenance')
  budget('before_repaired_full_verify')
  try:
    value = verify_repaired(h, manifest['plan_pin'], manifest['result_pin'], derived_parse)
  finally:
    UNCHANGED = unchanged()
    need(UNCHANGED, 'original functions/globals changed')
  budget('after_repaired_full_verify')
  need(value['status'] == 'PASS_SAVED_UPSTREAM279_EVIDENCE' and value['native_started'] is False, 'complete verification result')
  need(all(value[k] is v for k, v in h.QUALIFICATION.items()), 'original qualifications')
  digest, size = hashlib.sha256(), 0
  for piece in json.JSONEncoder(sort_keys=True, separators=(',', ':'), allow_nan=False).iterencode(value):
    raw = piece.encode(); digest.update(raw); size += len(raw)
    if size % 65536 < len(raw): budget()
  digest.update(b'\n'); size += 1
  d = value['upstream279_diagnostic']
  compact = None if d is None else {k:d[k] for k in ('status','event_count','completed_upstream279_blocks','upstream279_trace_limit_observed','truncated_final_record')}
  summary = {k:v for k,v in value.items() if k != 'upstream279_diagnostic'}
  del d, value
  budget('after_complete_return_hash_and_release')
  # Duplicate accounting trees are deliberately loaded only after big data dies.
  plan = h.pf.read_json(manifest['plan_pin']); bindings = h.pf.read_json(plan['binding_manifest_pin'])
  resources = h.make_resources(plan, bindings, STARTED)
  snap = resources.full('after_repaired_complete_saved_verification')['snapshot']
  after = package(manifest)
  need(before == after, 'work package changed while verifying')
  previous = h.pf.read_json(h.pf.stable_pin(OLD_C/'SOURCE_REVIEW.json'))['full_future_resource_envelope']['additional_code_pins']
  extra = {p['path']:p for p in [*previous, *after['files']] if not h.within(Path(p['path']), resources.base.all_roots) and Path(p['path']) not in resources.base.external}
  for p in extra.values(): pin(p['path'], p)
  amount = sum(p['size_bytes'] for p in extra.values()) + 4096 + 4096
  charged = dict(snap['values'])
  for key in ('fresh_reserved_bytes','history_reserved_bytes','own_source_reserved_bytes'): charged[key] += amount
  charged['free_after_reserves_bytes'] -= amount
  need(charged['fresh_reserved_bytes'] < h.FRESH_BUDGET_BYTES and charged['history_reserved_bytes'] < h.pf.CAPS['history_bytes'] and
         charged['own_source_reserved_bytes'] < h.SOURCE_BOUND and charged['own_output_bytes'] < h.OUTPUT_BOUND and
         charged['free_after_reserves_bytes'] >= h.pf.CAPS['free_floor_bytes'], 'charged original resource gates')
  output = C/'VERIFICATION.json'
  need(output.is_file() and output.stat().st_size == 0 and identity(os.fstat(sys.stdout.fileno())) == identity(output.stat()), 'redirect stdout to new empty report only')
  need(unchanged() and not PROCESS_EVENTS, 'original provenance/process ban')
  for key in fixed: pin(manifest[key]['path'], manifest[key])
  pin(mp['path'], mp)
  elapsed, peak = budget('finished_all_checks')
  summary.update(schema='A1B2A3_UPSTREAM279_SAVED_RECOVERY_VERIFICATION_V2', status='PASS_REPAIRED_FULL_SAVED_VERIFICATION',
    manifest_pin=mp, ast_derivation=proof, reader_derivation=reader_proof, compact_diagnostic=compact,
    full_saved_verification_performed=True, direct_original_verify_called=False,
    original_functions_code_globals_unchanged=UNCHANGED, original_reader_functions_unchanged=True, derived_parser_used=True,
    full_verification_value_bytes=size, full_verification_value_sha256=digest.hexdigest(),
    resource_after=dict(original_values=snap['values'], additional_source_bytes=amount,
              charged_values=charged, additional_source_paths_count=len(extra), additional_source_paths_sha256=hashlib.sha256(json.dumps(sorted(extra),separators=(',',':')).encode()).hexdigest()),
    work_package={k:v for k,v in after.items() if k != 'files'},
    original_roots_and_reserves_retained=True,
    phase_peaks=PHASES, actual_platform=actual_platform, platform_probe_before_process_ban=True,
    process_ban_before_project_imports=True, prohibited_process_events=PROCESS_EVENTS,
    elapsed_seconds=elapsed,peak_rss_bytes=peak,
    native_started=False, retry_performed=False, scientific_acceptance=False)
  data = (json.dumps(summary, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
  need(after['total_reserved_bytes'] + len(data) <= 131072, 'report plus future reserve exceeds package')
  need(charged['own_source_reserved_bytes'] + len(data) < h.SOURCE_BOUND and
         charged['fresh_reserved_bytes'] + len(data) < h.FRESH_BUDGET_BYTES and
         charged['history_reserved_bytes'] + len(data) < h.pf.CAPS['history_bytes'] and
         charged['free_after_reserves_bytes'] - len(data) >= h.pf.CAPS['free_floor_bytes'], 'final report resource charge')
  budget()
  sys.stdout.buffer.write(data); sys.stdout.buffer.flush(); os.fsync(sys.stdout.fileno())


if __name__ == '__main__':
  try:
    main()
  except Exception as error:
    print(json.dumps(dict(schema='A1B2A3_UPSTREAM279_SAVED_RECOVERY_REFUSAL_V2', status='REFUSED_SAVED_RECOVERY',
      reason=repr(error), elapsed_seconds=time.monotonic()-STARTED,
      peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),
      original_functions_code_globals_unchanged=UNCHANGED, prohibited_process_events=PROCESS_EVENTS,
      direct_original_verify_called=False, native_started=False, phase_peaks=PHASES),
      sort_keys=True,separators=(',',':')), file=sys.stderr)
    raise
