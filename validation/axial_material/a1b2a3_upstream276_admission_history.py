"""Current, read-only interpretation of sealed upstream279 historical evidence.

No old Host, parser, solver, prepare or verifier is imported or replayed. Historical
full pins remain historical; new required_pins contain only exact current bindings.
Recovered temporary bytes are provenance, never authorized execution locations.
"""
import hashlib
import json
import lzma
import os
from pathlib import Path
import stat
import sys
import threading
import zlib

import a1b2a3_identity_recertification as identity

ROOT = Path('${SPOT_ROOT}')
A = ROOT / 'validation/artifacts'
C = A / 'a1b2a3-axial-upstream279-plan-20261023'
O = A / 'a1b2a3-axial-upstream279-test-20261023'
R = A / 'a1b2a3-upstream279-saved-recovery-20261024'
S = A / 'a1b2a3-upstream279-synthetic-memory-20261024'
I = A / 'a1b2a3-identity-recovery-20261026'
BINDINGS_PIN = dict(path=str(I/'bindings/BINDINGS.json.gz'),
    sha256='1a9ac09ed0a1a42468967c5fc80cca5327bdfd2af488915c8d980574ea1e12fe',
    size_bytes=319517, identity=[16777234,9405619,33152,1,319517,1792956354783482916,1792956354783829833])
RECOVERY_SHA = '853927b8f0914a56385ee096442bd204736028e8624d66871ec7b799710a2a3f'
PLAN_SHA = 'd89a5d16268fe941253c47c2c43065f8df362344ca645714e89c0ac5816e3a46'
RESULT_SHA = '321c049ffa189c910c2979052a86caa9a19699b6ba6705fc81e4c735797c03ea'
MISSING_NAMES = frozenset(('backup-boundary.json','baseline-detail.json','baseline.json',
 'build/OWNED_TEMP_CLEANUP_PLAN.json','build/preserved-logs/bytecap.log.gz',
 'build/preserved-logs/fifteenth_cap_only.log.gz','build/preserved-logs/frozen.log.gz',
 'build/preserved-logs/logger_only.log.gz','build/preserved-logs/zeroxs.log.gz'))
OLD_TMP = '/private/tmp/spot-axial-upstream279-20261023/'
RECOVERED_NAMES = frozenset((OLD_TMP+'baseline.py',OLD_TMP+'run-actual-argv.json',
 OLD_TMP+'spot-fast.log',OLD_TMP+'spot-fast-revised.log',
 '/private/tmp/spot-upstream279-saved-recovery-20261024/a1b2a3_saved_readback_liveness.py',
 '/private/tmp/spot-upstream279-saved-recovery-20261024/a1b2a3_upstream279_saved_recovery.py'))
ABSENT_SUCCESS = ('VERIFICATION.json','VERIFY_TOOLS.json','FINAL_INDEPENDENT_CHECK.json',
 'FINAL_CHECK_TOOLS.json','final-freeze.json','final-freeze.json.gz')
PROCESS_EVENTS = frozenset(('subprocess.Popen','os.system','os.exec','os.posix_spawn',
                           'os.fork','os.forkpty'))
Refusal = identity.Refusal
need = identity.need
_BAN_INSTALLED = False


def install_process_ban():
    global _BAN_INSTALLED
    if not _BAN_INSTALLED:
        def reject(event, args):
            if event in PROCESS_EVENTS:
                raise Refusal('historical collector prohibits processes: '+event)
        sys.addaudithook(reject)
        _BAN_INSTALLED = True


def same(a, b):
    """Type-aware equality: JSON true is not an integer receipt code or count."""
    return json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False) == json.dumps(
        b,sort_keys=True,separators=(',',':'),allow_nan=False)


def load_json(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            need(k not in d, 'duplicate JSON key')
            d[k] = v
        return d
    def invalid(s):
        raise Refusal('nonfinite JSON: '+s)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def inflate(raw, kind, limit=2**20):
    if kind == 'xz':
        dec = lzma.LZMADecompressor(memlimit=96*2**20)
        out = dec.decompress(raw, max_length=limit)
        need(dec.eof and not dec.unused_data, 'XZ bound/member/trailing bytes')
    else:
        need(kind == 'gzip', 'unknown archive encoding')
        dec = zlib.decompressobj(31)
        out = dec.decompress(raw, limit)
        need(dec.eof and not dec.unused_data and not dec.unconsumed_tail,
             'gzip bound/member/trailing bytes')
    need(len(out) < limit, 'inflation bound')
    return out


def read_exact(pin, checkpoint, limit):
    identity._pin(pin)
    p = identity._path(pin['path'])
    need(pin['size_bytes'] < limit, 'metadata size bound')
    identity._no_links(p)
    before = p.lstat()
    identity._regular(before, False)
    need(identity._identity(before) == pin['identity'], 'current pathname identity changed')
    parts, digest, size = [], hashlib.sha256(), 0
    with os.fdopen(os.open(p, os.O_RDONLY|os.O_NOFOLLOW), 'rb') as stream:
        need(identity._identity(os.fstat(stream.fileno())) == pin['identity'], 'open identity changed')
        while block := stream.read(min(2**20, pin['size_bytes']+1-size)):
            checkpoint(); size += len(block)
            need(size <= pin['size_bytes'], 'unexpected extra bytes')
            parts.append(block); digest.update(block)
        need(identity._identity(os.fstat(stream.fileno())) == pin['identity'], 'FD identity changed')
    identity._no_links(p)
    need(identity._identity(p.lstat()) == pin['identity'] and size == pin['size_bytes'] and
         digest.hexdigest() == pin['sha256'], 'current exact content changed')
    checkpoint()
    return b''.join(parts)


class Evidence:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.required = {BINDINGS_PIN['path']: BINDINGS_PIN}
        data = load_json(inflate(read_exact(BINDINGS_PIN, checkpoint, 2**20), 'gzip', 16*2**20))
        need(data['schema'] == 'A1B2A3_CURRENT_READONLY_BINDINGS_V1' and
             data['status'] == 'PASS_CURRENT_READONLY_BINDINGS', 'fixed bindings schema')
        self.rows = {}
        for row in data['bindings']:
            h, c = row['historical_pin'], row['current_pin']
            allow = row['approved_system_tool_hardlink']
            identity._pin(h, allow_tool_hardlink=allow); identity._pin(c, allow_tool_hardlink=allow)
            need(h['path'] == c['path'] and h['sha256'] == c['sha256'] and
                 h['size_bytes'] == c['size_bytes'] and h['identity'][1:] == c['identity'][1:],
                 'binding may only change device')
            need(c['path'] not in self.rows, 'duplicate binding')
            self.rows[c['path']] = row
        need(len(self.rows) == 4412, 'complete fixed binding catalog')
        # This new recovery manifest is an explicit anchor of the fixed binding
        # document, not one of its historical file rows.
        anchor = data['anchor_pins']['temporary_recovery']
        identity._pin(anchor)
        need(anchor['path'] == str(I/'recovered/tmp-evidence/RECOVERY_MANIFEST.json') and
             anchor['sha256'] == RECOVERY_SHA, 'fixed recovery anchor')
        need(anchor['path'] not in self.rows, 'recovery anchor must be separate')
        self.rows[anchor['path']] = dict(historical_pin=anchor,current_pin=anchor)

    def pin(self, path):
        key = str(path)
        need(key in self.rows, 'path outside fixed current binding scope: '+key)
        return self.rows[key]['current_pin']

    def raw(self, path, limit=2**20):
        pin = self.pin(path)
        raw = read_exact(pin, self.checkpoint, limit)
        self.required[pin['path']] = pin
        return raw

    def doc(self, path, limit=2**20):
        raw = self.raw(path, limit)
        if str(path).endswith('.xz'):
            raw = inflate(raw, 'xz')
        elif str(path).endswith('.gz'):
            raw = inflate(raw, 'gzip', limit)
        return load_json(raw)

    def historical(self, pin, path=None):
        identity._pin(pin)
        if path is not None:
            need(pin['path'] == str(path), 'historical reference path mismatch')
        row = self.rows.get(pin['path'])
        need(row is not None, 'historical reference outside bindings')
        h = row['historical_pin']
        need(pin['sha256'] == h['sha256'] and pin['size_bytes'] == h['size_bytes'] and
             pin['identity'][1:] == h['identity'][1:], 'historical content/identity mismatch')
        if pin['path'] not in self.required:
            self.raw(pin['path'], max(2**20, pin['size_bytes']+1))
        return row['current_pin']

    def referenced_sources(self, value):
        """Read retained source/proof pins; never execute those sources."""
        if type(value) is dict:
            if set(value) == identity.PIN_KEYS:
                self.historical(value)
            else:
                for item in value.values(): self.referenced_sources(item)
        elif type(value) is list:
            for item in value: self.referenced_sources(item)

    def zdict(self, path):
        header, payload = self.raw(path).split(b'\n',1)
        h = load_json(header)
        allowed = [
          ['validation/axial_material/a1b2a3_upstream279_saved_recovery.py',
           '53f8bed3dea6de4917d380b76905533f21fe15020dc42e3ceea87f18296cd00a','raw'],
          ['validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/BASELINE.source.py.gz',
           '54b9b5985cad405ff2bea6d45dd418d78b399a69bfc07c6b00c400ef2d4f1376','gzip']]
        need(h['schema'] == 'SPOT_EXACT_DEFLATE_TOOLS_V1' and h['window_bits'] == -15 and
             h['dictionary_sources'] == allowed, 'fixed evidence dictionary')
        parts = []
        for relative, sha, encoding in allowed:
            raw = self.raw(ROOT/relative,65536)
            need(hashlib.sha256(raw).hexdigest() == sha, 'dictionary source SHA')
            if encoding == 'gzip': raw = inflate(raw,'gzip',65536)
            parts.append(raw.decode('utf-8'))
        dictionary = json.dumps(''.join(parts),ensure_ascii=True,separators=(',',':')).encode()[-32768:]
        need(hashlib.sha256(dictionary).hexdigest() == h['dictionary_sha256'], 'dictionary SHA')
        decoder = zlib.decompressobj(-15,zdict=dictionary)
        raw = decoder.decompress(payload,2**20)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
             len(raw) < 2**20 and len(raw) == h['uncompressed_bytes'] and
             hashlib.sha256(raw).hexdigest() == h['uncompressed_sha256'], 'zdict exact single member')
        return load_json(raw)


def terminal(sequence, code):
    need(type(code) is int and type(sequence) is list and bool(sequence), 'tool sequence required')
    for row in sequence[:-1]:
        need('exit_code' not in row and type(row.get('session_id')) is int, 'premature closed tool')
    last = sequence[-1]
    need(type(last.get('exit_code')) is int and last['exit_code'] == code and
         last.get('session_id') is None and type(last.get('output')) is str, 'actual terminal exit')
    return last


def closed(doc, code):
    need(doc['observed_closed'] is True and type(doc['original_integer_exit_code']) is int and
         doc['original_integer_exit_code'] == code, 'observed closed receipt')
    last = terminal(doc['actual_tool_returns'],code)
    need(same(last,doc['actual_terminal_return']), 'terminal not last actual return')
    return last


def first_json(text):
    # Failure stdout contains a complete JSON first line followed by traceback.
    return load_json(text.splitlines()[0])


def check_failure(doc):
    last = closed(doc,1); report = first_json(last['output'])
    need(doc['native_started'] is False and doc['engineering_attempts_added'] == 0 and
         type(doc['engineering_attempts_added']) is int and doc['stdout_was_redirected'] is True,
         'failure must be read-only')
    need(report['status'] == 'REFUSED_SAVED_VERIFICATION' and report['native_started'] is False and
         report['original_function_objects_code_and_namespaces_unchanged'] is True and
         report['prohibited_process_events'] == [] and
         report['reason'] == "Refusal('bounded Host whole/RSS cap reached')", 'original resource failure')
    peak = report['sampled_host_peak_rss_bytes']
    need(type(peak) is int and peak > 512*2**20, 'actual failure peak over limit')
    return dict(status=report['status'],peak_rss_bytes=peak,elapsed_seconds=report['elapsed_seconds'],
                original_exit_code=1, original_functions_unchanged=True)


def check_result(result, claim, historical_plan):
    need(same(result['plan_pin'],historical_plan) and same(claim['plan_pin'],historical_plan),
         'run/claim exact historical PLAN')
    need(result['schema'] == 'A1B2A3_AXIAL_UPSTREAM279_RESULT_V1' and
         result['status'] == 'STOPPED_NO_RETRY' and result['completed_stages'] == [] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure'] == "RuntimeError('own-child wall cap reached')" and
         result['diagnostic_error'] is None and result['cleanup_errors'] == [] and
         result['no_retry'] is True and claim['no_retry'] is True, 'stopped result, no acceptance')
    for key in ('AAA_qualified','ABA_admitted','physics_qualified','complete_physics_equivalence',
                'full_coupled_convergence_claimed','online_BOOT_qualified','GLOBAL_or_PROJECT_produced'):
        need(result[key] is False, 'result must not grant '+key)
    d = result['upstream279_diagnostic']
    need(type(d['completed_upstream279_blocks']) is int and d['completed_upstream279_blocks'] == 30 and
         type(d['event_count']) is int and d['event_count'] == 690 and
         d['truncated_final_record'] is None and d['upstream279_trace_limit_observed'] is False,
         'observed diagnostic prefix')
    return dict(status=result['status'],completed_blocks=30,event_count=690,
                scientific_acceptance=False,final_axial_output_present=False)


def check_recovery(doc):
    need(doc['schema'] == 'SPOT_TMP_EVIDENCE_EXACT_CONTENT_RECOVERY_V1' and
         doc['status'] == 'PARTIAL_EXACT_CONTENT_RECOVERY', 'partial temporary recovery')
    for key in ('native_started','old_paths_written','original_current7_restored','host_or_test_or_solver_called'):
        need(doc[key] is False, 'recovery must not rewrite/replay history')
    rows = doc['rows']; need(len(rows) == 15, 'all fifteen historical temporary files')
    recovered, missing, seen = [], [], set()
    for row in rows:
        old, new = row['original_pin'], row['recovered_pin']
        identity._pin(old); need(old['path'] not in seen, 'duplicate recovery row'); seen.add(old['path'])
        need(row['old_path_remains_absent'] is True, 'old path must remain absent')
        if new is None:
            need(row['status'] == 'NOT_FOUND_IN_CHECKED_SOURCES', 'missing not recovered')
            missing.append(old)
        else:
            identity._pin(new)
            need(row['status'] == 'EXACT_BYTES_RECOVERED_NEW_IDENTITY' and
                 Path(new['path']).is_relative_to(I/'recovered/tmp-evidence') and
                 old['path'] != new['path'] and old['sha256'] == new['sha256'] and
                 old['size_bytes'] == new['size_bytes'], 'exact bytes at new durable path')
            recovered.append(dict(original_pin=old,recovered_pin=new,historical_execution_only=True))
    need({p['path'] for p in missing} == {OLD_TMP+n for n in MISSING_NAMES} and
         {r['original_pin']['path'] for r in recovered} == RECOVERED_NAMES and
         type(doc['recovered_count']) is int and doc['recovered_count'] == 6 and
         type(doc['unresolved_count']) is int and doc['unresolved_count'] == 9, 'complete six/nine mapping')
    return recovered, missing


def check_repaired_report(report):
    need(report['schema'] == 'A1B2A3_UPSTREAM279_SAVED_RECOVERY_VERIFICATION_V2' and
         report['status'] == 'PASS_REPAIRED_FULL_SAVED_VERIFICATION' and
         report['execution_status'] == 'STOPPED_NO_RETRY' and report['completed_stages'] == [] and
         report['diagnostic_error'] is None, 'repaired saved verification status')
    for key in ('full_saved_verification_performed','original_functions_code_globals_unchanged',
                'original_reader_functions_unchanged','derived_parser_used','original_roots_and_reserves_retained',
                'process_ban_before_project_imports'):
        need(report[key] is True, 'required repaired verification fact '+key)
    for key in ('direct_original_verify_called','native_started','retry_performed','scientific_acceptance',
                'AAA_qualified','ABA_admitted','physics_qualified','complete_physics_equivalence',
                'full_coupled_convergence_claimed','online_BOOT_qualified','GLOBAL_or_PROJECT_produced'):
        need(report[key] is False, 'repaired verification qualification '+key)
    need(report['prohibited_process_events'] == [] and report['peak_rss_bytes'] < 512*2**20 and
         report['elapsed_seconds'] < 300 and report['ast_derivation']['reverse_derivation_ast_exact'] is True and
         report['reader_derivation']['all_reverse_ast_exact'] is True and
         report['reader_derivation']['transformed_layers'] == 14, 'repaired limits/AST evidence')


def check_suite(suite, reports, tools):
    need(suite['schema'] == 'UPSTREAM279_SYNTHETIC_MEMORY_SUITE_V1' and suite['status'] == 'PASS' and
         type(suite['tests_run']) is int and suite['tests_run'] == 89 and
         suite['original_test_count'] == 68 and suite['original_coverage_exact'] is True and
         suite['original_host_verification_called'] is False and suite['transport_started'] is False and
         suite['acceptance_requires_terminal_exit_zero'] is True and suite['sequential_fresh_children'] is True,
         '89 actual tests, original 68 retained')
    need(same(suite['limits'],dict(aggregate_rss_bytes=512*2**20,child_rss_bytes=480*2**20,
              parent_rss_bytes=32*2**20,seconds=300,threads=1)) and
         suite['conservative_combined_peak_rss_bytes'] < 512*2**20 and suite['elapsed_seconds'] < 300,
         'synthetic suite original limits')
    need([p['phase'] for p in suite['phases']] == ['gap','rest','checks'], 'complete phase order')
    all_ids = []
    for row, count in zip(suite['phases'],(1,67,21)):
        phase=row['phase']; report=reports[phase]; tool=tools[phase]
        need(type(row['actual_returncode']) is int and row['actual_returncode'] == 0 and
             type(row['tests_run']) is int and row['tests_run'] == count and
             type(report['tests_run']) is int and report['tests_run'] == count and report['status'] == 'PASS' and
             report['part'] == phase and report['source_pins_unchanged'] is True and
             report['original_modules_unchanged'] is True and report['prohibited_process_events'] == [] and
             report['original_host_verification_called'] is False and report['transport_started'] is False,
             'phase actual success/unchanged sources')
        for name in ('errors','failures','skipped','expected_failures','unexpected_successes'):
            need(type(report[name]) is int and report[name] == 0, 'phase not fully passed: '+name)
        need(tool['schema'] == 'SYNTHETIC_MEMORY_SUBPROCESS_TOOLS_V1' and
             type(tool['returncode']) is int and tool['returncode'] == 0 and tool['timed_out'] is False and
             tool['original_host_verification_called'] is False and tool['transport_started'] is False and
             tool['phase'] == phase and tool['shared_deadline'] == suite['shared_deadline'], 'actual child closure')
        end = load_json(tool['stdout'])
        need(same(end,row['terminal']) and end['status'] == 'PASS' and
             type(end['terminal_exit_code']) is int and end['terminal_exit_code'] == 0 and
             end['final_peak_rss_bytes'] < 480*2**20, 'actual phase stdout')
        ids = report['executed_test_ids']
        need(same(ids,row['executed_test_ids']) and len(ids) == count and len(set(ids)) == count,
             'test identities exact')
        all_ids.extend(ids)
    need(len(set(all_ids)) == 89 and len(set(suite['original_test_ids'])) == 68 and
         set(all_ids[:68]) == set(suite['original_test_ids']), 'original coverage not reduced')
    observed = reports['gap']['observed']
    need(observed['requested_inner_iterations'] == 81 and observed['completed_blocks'] == 67 and
         observed['scientific_readback_granted'] is False and same(observed['unobserved_intervals'],
         [dict(first=66,last=79,outer=1,unobserved=True)]), 'complete 81-iteration gap fixture')


def collect_evidence(checkpoint=None):
    """Return selected current full pins and verified historical meaning, no writes."""
    install_process_ban()
    budget = identity.Budget()
    def check():
        budget.checkpoint()
        need(threading.active_count() == 1, 'single-thread historical collection')
        if checkpoint is not None: checkpoint()
    check(); store=Evidence(check)
    recovery=store.doc(I/'recovered/tmp-evidence/RECOVERY_MANIFEST.json')
    need(store.pin(I/'recovered/tmp-evidence/RECOVERY_MANIFEST.json')['sha256'] == RECOVERY_SHA,'fixed recovery manifest')
    recovered, missing=check_recovery(recovery)
    recovered_map={r['original_pin']['path']:r for r in recovered}
    for row in recovered:
        store.historical(row['recovered_pin'])
    for old in [*missing,*(r['original_pin'] for r in recovered)]:
        identity._missing(old)

    plan=store.doc(C/'PLAN.json',2**21)
    manifest=store.doc(R/'MANIFEST.json')
    hp=manifest['plan_pin']; hr=manifest['result_pin']
    store.historical(hp,C/'PLAN.json')
    # Do not read the large RESULT here: the single bounded read below validates
    # its current bytes. The sealed reference is compared with its binding row.
    hrow=store.rows[str(O/'RESULT.json')]['historical_pin']
    need(hr['path']==str(O/'RESULT.json') and hr['sha256']==hrow['sha256'] and
         hr['size_bytes']==hrow['size_bytes'] and hr['identity'][1:]==hrow['identity'][1:],
         'sealed RESULT reference and device-only binding')
    need(hp['sha256'] == PLAN_SHA and hr['sha256'] == RESULT_SHA and hr['size_bytes'] == 24632599,
         'fixed historical PLAN/RESULT')
    claim=store.doc(O/'EXECUTION_CLAIM.json')
    result=store.doc(O/'RESULT.json',32*2**20)
    result_summary=check_result(result,claim,hp)
    # Only a compact summary survives; no log parsing or second diagnostic tree.
    del result
    run=store.doc(C/'RUN_TOOLS.json'); end=first_json(closed(run,2)['output'])
    need(end['status'] == 'STOPPED_NO_RETRY' and same(end['result_pin'],hr) and
         end['completed_stages'] == [] and run['run_entry_invocations'] == 2 and
         run['initial_preclaim_failures'] == 1 and run['engineering_attempts'] == 1 and
         run['extra_authorization_used'] is True and run['no_retry'] is True, 'actual sole transport closure')
    initial=store.doc(C/'RUN_INITIAL_FAILURE_TOOLS.json'); first=first_json(closed(initial,1)['output'])
    need(first['status'] == 'REFUSED' and first['reason'] == "KeyError('actual_terminal_return')" and
         initial['native_engineering_attempts'] == 0, 'preclaim failure retained')
    authorization=store.doc(C/'RECEIPT_FIX_EXTRA_AUTHORIZATION.json')
    admission=store.doc(C/'EXTRA_ENTRY_ADMISSION.json')
    need(authorization['schema']=='A1B2A3_UPSTREAM279_RECEIPT_FIX_EXTRA_AUTHORIZATION_V1' and
         type(authorization['additional_attempts']) is int and authorization['additional_attempts']==1 and
         authorization['keep_failed_invocation'] is True and authorization['no_retry'] is True and
         authorization['long_transport_authorized'] is False and
         same(authorization['same_sealed_plan_pin'],hp), 'historical extra entry scope')
    store.historical(authorization['failed_invocation_tools_pin'],C/'RUN_INITIAL_FAILURE_TOOLS.json')
    store.historical(authorization['receipt_recheck_pin'],C/'SOURCE_RECEIPT_RECHECK.json')
    need(admission['status']=='PASS_EXTRA_ENTRY_ADMISSION' and admission['no_native_execution'] is True and
         admission['all_original_limits_unchanged'] is True and same(admission['plan_pin'],hp),
         'historical extra entry admission')
    store.historical(admission['authorization_pin'],C/'RECEIPT_FIX_EXTRA_AUTHORIZATION.json')
    extra_end=first_json(closed(store.doc(C/'EXTRA_ENTRY_ADMISSION_TOOLS.json'),0)['output'])
    need(extra_end['status']=='PASS_EXTRA_ENTRY_ADMISSION' and extra_end['native_started'] is False,
         'extra entry actual terminal')
    store.historical(extra_end['report_pin'],C/'EXTRA_ENTRY_ADMISSION.json')
    failures=[]
    for mode in ('INITIAL','MALLOC','GC'):
        path=C/('VERIFY_'+mode+'_FAILURE_TOOLS.json'); receipt=store.doc(path)
        summary=check_failure(receipt)
        empty=C/('VERIFICATION_'+mode+'_FAILURE.stdout')
        store.historical(receipt['preserved_empty_stdout_pin'],empty)
        need(store.raw(empty) == b'', 'failed verifier stdout is empty')
        summary['evidence_pin']=store.pin(path);failures.append(summary)
    # Keep every original failure record and associated archived draft, not just final PASS records.
    for key in sorted(store.rows):
        p=Path(key)
        if p.is_relative_to(C) and ('FAIL' in p.name or 'INITIAL' in p.name or 'PRECHECK' in p.name):
            store.raw(p,2**21)
    for name in ('SOURCE_DRAFT_INITIAL_FAILURE_TOOLS.json.gz','TEMPLATE_PRECHECK_INITIAL_FAILURE_TOOLS.json',
                 'TEMPLATE_PRECHECK_SECOND_FAILURE_TOOLS.json','SOURCE_REVIEW_INITIAL_FAILURE_TOOLS.json'):
        closed(store.doc(C/name),1)
    preservation=store.doc(C/'PRESERVATION_CLOSURE.json')
    need(preservation['status'] == 'PASS_RETENTION_AND_SHORT_RUN_INTEGRITY' and
         preservation['original_host_saved_verification_passed'] is False and
         preservation['final_full_acceptance'] is False and
         preservation['complete_Host_resource_reverification_performed'] is False and
         len(preservation['readonly_verification_failures']) == 3, 'limited original closure remains limited')
    ptools=store.doc(C/'PRESERVATION_CLOSURE_TOOLS.json')
    pend=first_json(closed(ptools,0)['output'])
    # The exact report was already authenticated by current bindings; also bind its tool link.
    linked=[v for v in pend.values() if type(v) is dict and v.get('path') == str(C/'PRESERVATION_CLOSURE.json')]
    need(len(linked) == 1,'preservation terminal report link');store.historical(linked[0])

    repair=store.doc(R/'VERIFICATION.json')
    check_repaired_report(repair)
    need(manifest['ready'] is True and same(manifest['plan_pin'],hp) and same(manifest['result_pin'],hr) and
         same(repair['plan_pin'],hp) and same(repair['result_pin'],hr) and
         same(manifest['old_source_pins'],plan['source_pins']), 'repair original source/PLAN/RESULT binding')
    store.referenced_sources(plan['source_pins'])
    store.historical(repair['manifest_pin'],R/'MANIFEST.json')
    for key in ('canonical_driver_pin','canonical_reader_pin','old_host_pin','old_fd_pin'):
        store.historical(manifest[key])
    for key in ('execution_driver_pin','execution_reader_pin'):
        old=manifest[key]; row=recovered_map.get(old['path'])
        need(row is not None and same(old,row['original_pin']), 'historical execution copy exact recovery')
    repairtools=store.doc(R/'VERIFY_TOOLS.json.xz')
    terminal([repairtools['initial_return'],*repairtools['polls']],0)
    need(type(repairtools['terminal_exit_code']) is int and repairtools['terminal_exit_code'] == 0 and
         repairtools['native_started'] is False,'repair actual terminal')
    store.historical(repairtools['report_pin'],R/'VERIFICATION.json')
    closure=store.doc(R/'FINAL_CLOSURE.json.xz'); closuretools=store.zdict(R/'FINAL_CLOSURE_TOOLS.zdict')
    tend=first_json(terminal([closuretools['terminal']],0)['output'])
    store.historical(tend['closure_pin'],R/'FINAL_CLOSURE.json.xz')
    need(closure['status'] == 'PASS_SAVED_RECOVERY_AND_RETENTION' and
         closure['full_saved_verification_passed'] is True and closure['direct_original_verify_called'] is False and
         closure['scientific_acceptance'] is False and closure['native_started'] is False and
         closure['original_failure_records_preserved'] is True and
         closure['two_repair_failures_exactly_reconstructed'] is True and
         closure['saved_verification_sha256'] == store.pin(R/'VERIFICATION.json')['sha256'], 'repair retention closure')
    # Preserve the archived initial repair failures and test reports without executing them.
    for key in sorted(store.rows):
        p=Path(key)
        if p.parent == R: store.raw(p,2**21)

    suite=store.doc(S/'SUITE.json'); reports={}; tools={}
    for row in suite['phases']:
        phase=row['phase']; name=phase.upper()
        store.historical(row['report_pin'],S/(name+'.json'))
        store.historical(row['tools_pin'],S/(name+'_TOOLS.json'))
        reports[phase]=store.doc(S/(name+'.json')); tools[phase]=store.doc(S/(name+'_TOOLS.json'))
    check_suite(suite,reports,tools)
    store.referenced_sources(suite['source_pins'])
    for report in reports.values():
        store.referenced_sources(report['entry_source_pins'])
        store.referenced_sources(report['proof'])
        need(report['proof']['case']['reverse_ast_exact'] is True and
             report['proof']['case']['original_assertions_preserved'] is True and
             report['proof']['original_test_count'] == 68, 'retained exact fixture/case derivation')
    st=store.doc(S/'SUITE_TOOL_RETURN.json')
    terminal_report=first_json(terminal([st['setup']['result'],*st['polls']],0)['output'])
    need(terminal_report['status'] == 'PASS' and terminal_report['tests_run'] == 89 and
         terminal_report['terminal_exit_code'] == 0 and
         terminal_report['conservative_combined_peak_rss_bytes'] == suite['conservative_combined_peak_rss_bytes'],
         'actual 89-test terminal receipt')
    for name in ('INITIAL_TEST_TOOLS.json','ORDER_GC_TEST_TOOLS.json'):
        failed=store.doc(S/name);terminal([failed['setup']['result'],*failed['polls']],1)
    retained=store.doc(S/'PRESERVATION.json'); pt=store.doc(S/'PRESERVATION_TOOL_RETURN.json')
    terminal([pt['result']],0)
    need(retained['status'] == 'PASS' and retained['original_files_verified'] == 384 and
         retained['host_verification_called'] is False and retained['transport_started'] is False and
         same(retained['old_success_files_still_absent'],list(ABSENT_SUCCESS)), 'synthetic preservation scope')
    for name in ABSENT_SUCCESS:
        identity._no_links(C/name); need(not (C/name).exists(),'original success record must remain absent')
    need(not (O/'context/ax_current.xsm').exists(),'no final converged output')
    need(not ({p['path'] for p in missing} & set(store.required)), 'missing historical paths are not required execution inputs')
    # Exact selected identities must still match after the entire read; content was checked on each read.
    for pin in store.required.values():
        identity._no_links(Path(pin['path']))
        need(identity._identity(Path(pin['path']).lstat()) == pin['identity'],'selected evidence drifted')
    check()
    return dict(schema='A1B2A3_UPSTREAM276_ADMISSION_HISTORY_V1', required_pins=store.required,
      history_summary=dict(status='PASS_CURRENT_HISTORICAL_EVIDENCE',
        historical_result_pin=hr,current_result_pin=store.pin(O/'RESULT.json'),historical_plan_pin=hp,
        current_plan_pin=store.pin(C/'PLAN.json'),result=result_summary,original_saved_verification_failures=failures,
        original_host_saved_verification_passed=False,historical_repaired_full_verification_passed=True,
        repaired_verification_pin=store.pin(R/'VERIFICATION.json'),original_engineering_attempts=1,
        original_run_entry_invocations=2,preclaim_failures=1,synthetic_tests=89,original_tests_preserved=68,
        synthetic_fixture_iterations=81,temporary_recovery_status='PARTIAL',recovered=recovered,missing=missing,
        missing_paths_required_for_new_admission=False,historical_full_reproduction_claimed=False,
        original_and_current_pins_separate=True,old_host_replayed=False,scientific_acceptance=False,
        transport_authorized=False,native_started=False,prohibited_process_events=[],
        limits=dict(whole_seconds=300,rss_bytes=512*2**20,threads=1)))
