"""Childless gate60 PLAN evidence and fixed, separate scientific decisions.

The 247-source Host check is produced in its original interpreter. This new
253-source scope rechecks the published identities without broadening that
frozen collector. An inner pass is never a physical-convergence certificate.
"""
from __future__ import annotations
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'validation/axial_material'), str(ROOT/'runtime/a1b2a3')]
import a1b2a3_gate_binding as binding
import a1b2a3_gate_plan_resources as resources
import a1b2a3_gate_readback as gate
import a1b2a3_prefix_forward_readback as rb
import a1b2a3_prefix_forward_criteria as science
import a1b2a3_equation_criteria as original
import a1b2a3_prefix_plan as legacy
import prefix_forward_gate_recipe as recipe

C, OUT = resources.C, resources.OUT
BINDING = binding.C/'HOST_BINDING.json.gz'
BINDING_SHA = '036a9cf2c72454daaa10bc0277ed3d5df8d7328f644c6713c2c23e13034d6955'
CRITERIA_SHA = '4ddf0cdf04cc20d7d1cee45a095b0e374ab06d693208beef025da878b3b63349'
PROPOSAL_SHA = '4d2e69db2eb9a1f061f0da91789a49365dd8e8c9d035791cdeaa965afd119f9c'
PROPOSAL_TOOL_SHA = '6246078c7bdc40b269b6d87fe713a22d97301dfae76841175339a6e5e267e093'
PARENT_RECORDS = 3138
PARENT_RECORD_SHA = 'f6179f4c927843095a83beabf7cb5d19d68fc363796dc4893b873bae83889467'
PARENT_RAW_SHA = '63a1a7d7efd61ee934b17e66d545abda454228b523c918bc43616a23cdaafc77'
TEST_MODULES = ('test_a1b2a3_gate_readback', 'test_prefix_forward_gate_recipe',
    'test_a1b2a3_prefix_forward_criteria', 'test_a1b2a3_gate_plan_resources',
    'test_a1b2a3_gate_plan_checks', 'test_a1b2a3_gate_plan')
need, exact, Registry, Refusal = binding.need, binding.exact, binding.Registry, binding.Refusal
terminal = binding.strict_terminal


def digest(value):
    return hashlib.sha256(binding.base.canonical(value)).hexdigest()


def gate_contract():
    return dict(schema='SPOT_GATE_PLAN_SCIENTIFIC_CONTRACT_V1', mode=recipe.ON,
        original_criteria_sha256=CRITERIA_SHA, candidate_protocol=recipe.protocol(recipe.ON),
        true_gate=dict(expression='max_g(max|old-new| / max|new|) < DBLE(REAL EPSINR)',
            epsilon_actual=gate.REQUESTED_EPS, maxinr=740, strict_less=True,
            denominator_floor=None, whole_active_norm_ratio_is_not_stop_gate=True,
            clean_finite_requires_all_zero=['zero_zero','zero_nonzero','nonfinite_ratio','nonfinite_einn']),
        observed_window=dict(outer=1, last_inner=60, first_sweep_groups=370,
            later_sweep_groups='371-active_from', active_from_max=279,
            loop_solves_per_completed_sweep=92, complete60_loop_solves=5520,
            second_outer_forbidden=True, original_checkpoints=[1,10,20,30],
            post30_full_group_residuals_available=False,
            terminal_flags_separate=['original_window_complete','terminal_witness_complete','observation_cap_reached']),
        parent_comparison=dict(log_sha256=binding.ACTIVE_PINS['log'][1],
            ordered_records=PARENT_RECORDS, ordered_float64_record_sha256=PARENT_RECORD_SHA,
            raw_diagnostic_bytes_sha256=PARENT_RAW_SHA,
            rule='exact ordered parsed fields; IEEE754 float64 bits; sequence retained; exclude only additional SPOT_INNER_GATE_V1 records',
            early_natural='compare only observed common parent prefix; validate EARLY_NATURAL_END separately; no missing checkpoints invented',
            physical_equivalence_claimed=False),
        reference_roles=dict(active_parent='comparability only', original_equation='unchanged residual criteria baseline'),
        terminal_classes=['AUTHENTICATED_FINITE_NATURAL_INNER_PASS',
            'NATURAL_BRANCH_WITH_NONFINITE_DIVISIONS_NOT_QUALIFIED',
            'COMPLETE_JT60_INNER_NOT_PASSED','RESOURCE_OR_TIME_TRUNCATED_INCOMPLETE',
            'PROTOCOL_OR_PARENT_COMPARABILITY_FAILED'],
        unverified_native='NATIVE_AUTHENTICATION_REQUIRED',
        safeguards=['any resource bound wins over reaching JT60','no retry or extension',
            'old WINDOW_END never substitutes for gate STOP','natural_inner at JT60 is not cap',
            'cap60 is not MAXINR740 exhaustion','no final eigenvalue or physical convergence implied',
            'post30 scalar ratios are not equation residuals or spectral radius'],
        original_four_checkpoint_analysis_requires_complete_original_window=True,
        original_baseline_exit_code_known=False, scientific_acceptance='INDETERMINATE',
        execution_authorized=False)


def contract_sha256():
    return digest(gate_contract())


def tagged(value):
    """Preserve signed zero and every float64 bit in ordered comparisons."""
    if type(value) is float:
        need(math.isfinite(value), 'finite parsed field required')
        return {'float64_bits': struct.pack('>d', value).hex()}
    if type(value) is dict: return {k:tagged(v) for k,v in value.items()}
    if type(value) is list: return [tagged(v) for v in value]
    return value


def ordered_records(stream, check=lambda: None):
    """Read unchanged V1 records; gate records are separately parsed, not hidden."""
    rows, counts = [], {}; total = diagnostic = events = 0
    raw_hash = hashlib.sha256(); log_hash = hashlib.sha256()
    while True:
        check(); raw = stream.readline(rb.MAX_LINE_BYTES+1)
        need(type(raw) is bytes, 'binary record stream required')
        if not raw: break
        total += len(raw); log_hash.update(raw)
        need(total <= rb.MAX_LOG_BYTES and len(raw) <= rb.MAX_LINE_BYTES, 'bounded record log/line')
        line = raw.lstrip(b' \t')
        if not line.startswith((b'SPOT_EQUATION_',b'SPOT_PREFIX_',b'SPOT_INNER_')): continue
        diagnostic += len(raw); events += 1
        need(raw.endswith(b'\n') and diagnostic <= rb.MAX_STREAM_BYTES and events <= rb.MAX_EVENTS,
             'complete bounded diagnostic record')
        try: text = line.decode('ascii').strip()
        except UnicodeDecodeError as error: raise Refusal('ASCII records required') from error
        try:
            if text.startswith(gate.PREFIX+' '):
                gate.parse_record(text); continue
            if text.startswith(rb.PREFIX+' '): marker, row = rb.PREFIX, rb.parse_record(text)
            else: marker, row = rb.legacy.PREFIX, rb.legacy.parse_record(text)
        except rb.Refusal as error:
            raise Refusal(str(error)) from error
        counts[marker] = counts.get(marker,0)+1; rows.append([marker,row]); raw_hash.update(raw)
    return dict(records=rows, record_counts=counts, ordered_records=len(rows),
        ordered_float64_record_sha256=digest(tagged(rows)), raw_diagnostic_bytes_sha256=raw_hash.hexdigest(),
        log_bytes=total, log_sha256=log_hash.hexdigest())


def compare_parent_records(candidate_records, parent_records, *, original_window_complete, check=lambda: None):
    need(type(original_window_complete) is bool and type(candidate_records) is list
        and type(parent_records) is list and len(parent_records) == PARENT_RECORDS,
        'complete frozen parent and explicit observed-window role')
    need(len(candidate_records) <= PARENT_RECORDS+1, 'bounded candidate comparison')
    common = list(candidate_records); early = None
    for index, item in enumerate(common):
        check(); need(type(item) is list and len(item) == 2 and type(item[1]) is dict,
                      'ordered marker and parsed record required')
        if item[1].get('event') == 'EARLY_NATURAL_END':
            need(index == len(common)-1 and not original_window_complete and item[0] == rb.PREFIX,
                 'early closure only after observed prefix')
            early = item[1]
            need(early.get('it') == 1 and type(early.get('jt')) is int and 1 <= early['jt'] < 30
                and early.get('window_complete') == 0 and early.get('scientific_admitted') == 0
                and early.get('reason') == 'natural_IT1_exit', 'separate legal early natural closure')
    if early is not None:
        common.pop()
        need(bool(common) and common[-1][0] == rb.legacy.PREFIX
            and common[-1][1].get('event') == 'END' and common[-1][1].get('jt') == early['jt'],
            'early terminal follows the completed observed sweep')
        previous = [r[1]['seq'] for r in common if r[0] == rb.PREFIX]
        need(previous and early.get('seq') == previous[-1]+1, 'early terminal preserves forward sequence')
    mismatch = None
    for index, (left,right) in enumerate(zip(common,parent_records)):
        check()
        if not exact(tagged(left),tagged(right)):
            mismatch = index; break
    if mismatch is None and (not common or len(common) > len(parent_records)
            or original_window_complete and len(common) != len(parent_records)):
        mismatch = min(len(common),len(parent_records))
    matched = mismatch is None
    return dict(status=('EXACT_COMPLETE_PARENT_MATCH' if original_window_complete else
        'EXACT_OBSERVED_PARENT_PREFIX_MATCH') if matched else 'PARENT_RECORD_MISMATCH',
        matched=matched, original_window_complete=original_window_complete,
        full_parent_window_compared=bool(matched and original_window_complete),
        compared_records=len(common), parent_records=len(parent_records), early_natural_end=early,
        first_mismatch=mismatch, physical_equivalence_claimed=False)


def classify_gate(readback, parent_comparison, *, native_authenticated=False):
    """Classify validated witness data; never infer authentication from a log."""
    need(type(native_authenticated) is bool and type(readback) is dict
        and readback.get('schema') == 'SPOT_INNER_GATE_READBACK_V1', 'gate readback scope required')
    rows, stop = readback.get('gates'), readback.get('terminal')
    need(type(rows) is list and len(rows) <= 60 and type(parent_comparison.get('matched')) is bool,
         'bounded gate rows and explicit parent comparison')
    clean = bool(rows); prior_after = 1
    for index,row in enumerate(rows,1):
        need(type(row) is dict and set(row) == gate.FIELDS['GATE'], 'exact actual gate row')
        need(all(type(row[k]) is int for k in gate.FIELDS['GATE']-gate.FLOATS-{'event','branch'})
            and all(type(row[k]) in (int,float) and math.isfinite(row[k]) for k in gate.FLOATS),
            'typed finite gate scalar evidence')
        before,after = row['active_before'],row['active_after']
        need(row['event'] == 'GATE' and row['seq'] == row['jt'] == index and row['it'] == 1
            and before == prior_after and 1 <= before <= after <= 279
            and row['groups'] == 371-before and row['loop_solved'] == 92
            and row['maxinr'] == 740 and row['epsilon_actual'] == gate.REQUESTED_EPS,
            'original gate clock, threshold and actual active solves')
        need(row['zero_zero'] >= 0 and row['zero_nonzero'] >= 0
            and row['zero_zero']+row['zero_nonzero'] <= row['nonfinite_ratio'] <= row['groups']
            and row['nonfinite_einn'] in (0,1)
            and ((row['einn'] == -1) == bool(row['nonfinite_einn']))
            and (row['nonfinite_einn'] or row['einn'] >= 0), 'zero and nonfinite gate evidence')
        passed = not row['nonfinite_einn'] and row['einn'] < row['epsilon_actual']
        need(row['branch'] == ('pass' if passed else 'continue') and row['state'] == int(passed)
            and (index == len(rows) or not passed), 'actual strict gate branch')
        if row['nonfinite_ratio'] == 0:
            need(row['nonfinite_einn'] == 0 and rb.bits(float(row['einn'])) == rb.bits(float(row['max_group_relative_update'])),
                 'finite gate is the original group maximum')
        finite = row['groups']-row['nonfinite_ratio']
        need((row['max_group_relative_update'] >= 0 and before <= row['relative_argmax_group'] <= 370)
             if finite else (row['max_group_relative_update'] == -1 and row['relative_argmax_group'] == 0),
             'finite maximum or all-nonfinite sentinel')
        need(row['update_inf'] >= 0 and row['flux_inf'] >= 0
            and before <= row['update_argmax_group'] <= 370 and before <= row['flux_argmax_group'] <= 370
            and rb.legacy.close_ratio(row['whole_active_relative_update'],rb.legacy.ratio(row['update_inf'],row['flux_inf'])),
            'descriptive whole-active norm ratio')
        clean = clean and not any(row[k] for k in ('zero_zero','zero_nonzero','nonfinite_ratio','nonfinite_einn'))
        prior_after = after
    complete = stop is not None; passed = bool(rows and rows[-1]['branch'] == 'pass')
    if complete:
        need(type(stop) is dict and set(stop) == gate.FIELDS['STOP'] and rows
            and all(type(stop[k]) is int for k in gate.FIELDS['STOP']-{'event','reason'}), 'exact gate terminal')
        need(stop['event'] == 'STOP' and stop['it'] == 1 and stop['seq'] == len(rows)+1
            and stop['jt'] == stop['gates'] == len(rows) and stop['scientific_admitted'] == 0
            and stop['inner_passed'] == int(passed) and stop['window_complete'] == int(len(rows) == 60)
            and stop['reason'] == ('natural_inner' if passed else 'cap')
            and (passed or len(rows) == 60), 'terminal follows actual original branch')
    original_complete = readback.get('original_window_complete')
    need(type(original_complete) is bool and original_complete == (len(rows) >= 30 or
        bool(readback.get('original_v1',{}).get('diagnostic_window_complete'))), 'independent original window extent')
    need(readback.get('gate_window_complete') is complete
        and readback.get('actual_inner_passed') is bool(complete and passed)
        and readback.get('finite_gate_qualified') is bool(complete and clean)
        and readback.get('finite_gate_pass') is bool(complete and clean and passed), 'replayed gate flags differ')
    need(parent_comparison.get('original_window_complete') is original_complete
        and parent_comparison.get('full_parent_window_compared') is bool(parent_comparison['matched'] and original_complete),
        'parent comparison belongs to the same observed window')
    if not parent_comparison['matched']: classification = 'PROTOCOL_OR_PARENT_COMPARABILITY_FAILED'
    elif not complete: classification = 'RESOURCE_OR_TIME_TRUNCATED_INCOMPLETE'
    elif passed and not clean: classification = 'NATURAL_BRANCH_WITH_NONFINITE_DIVISIONS_NOT_QUALIFIED'
    elif passed: classification = 'AUTHENTICATED_FINITE_NATURAL_INNER_PASS' if native_authenticated else 'NATIVE_AUTHENTICATION_REQUIRED'
    else: classification = 'COMPLETE_JT60_INNER_NOT_PASSED'
    return dict(terminal_class=classification, original_window_complete=original_complete,
        terminal_witness_complete=complete, observation_cap_reached=bool(complete and stop['jt'] == 60),
        actual_inner_passed=bool(complete and passed), finite_gate_qualified=bool(complete and clean),
        native_evidence_authenticated=native_authenticated,parent_comparable=parent_comparison['matched'],
        completed_sweeps=len(rows),loop_group_solves=92*len(rows),last_gate=rows[-1] if rows else None,
        terminal=stop,scientific_acceptance='INDETERMINATE',original_problem_convergence_claimed=False)


def validate_clean_binding(proof, end, binding_pin, report_pin):
    need(exact(proof.get('clean_binding_pin'),binding_pin)
        and type(proof.get('source_pins')) is dict and len(proof['source_pins']) == 247,
        'clean original 247-source binding proof')
    observed = proof.get('clean_binding_check',{})
    need(observed.get('schema') == binding.SCHEMA+'_CHECK'
        and observed.get('status') == 'PASS_GATE_HOST_BINDING_RECHECK', 'clean gate Host check status')
    for key,value in dict(source_files=247,compiled_source_files=243,compiled_dependencies=1978,
            live_dependency_files=2199,runtime_files=7,original_inputs=10,staged_inputs=10,
            saved_output_files=14,new_attempts_authorized=0).items():
        need(type(observed.get(key)) is int and observed[key] == value, 'clean complete binding: '+key)
    need(observed.get('original_active_claim_consumed') is True and
        all(observed.get(k) is False for k in ('transport_started','execution_admitted','new_plan_created')),
        'clean proof grants no new execution')
    need(end.get('status') == 'PASS_CLEAN_210_GATE_BINDING_RESOURCES'
        and exact(end.get('report_pin'),report_pin) and exact(end.get('binding_pin'),binding_pin)
        and exact(end.get('check'),observed) and type(end.get('source_count')) is int and end['source_count'] == 247
        and type(end.get('root_count')) is int and end['root_count'] == 210
        and end.get('transport_started') is False and end.get('execution_admitted') is False,
        'actual clean terminal identity and scope')
    legacy.validate_budget(proof['budget'],legacy=True); legacy.validate_budget(end['budget'],legacy=True)
    legacy.terminal_covers_report(proof['budget'],end['budget'])


def expected_test_ids():
    def leaves(suite):
        for item in suite:
            if isinstance(item,unittest.TestSuite): yield from leaves(item)
            else: yield item.id()
    suite = unittest.TestSuite()
    for name in TEST_MODULES:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    ids = list(leaves(suite)); need(len(set(ids)) == len(ids), 'unique declared pure tests')
    return suite,ids


def test_evidence(registry, sources, report_name, tool_name):
    report,rp = registry.doc(control_file(report_name)); tool,tp = registry.doc(control_file(tool_name))
    end = terminal(tool); _,ids = expected_test_ids()
    need(report.get('status') == 'PASS' and exact(report.get('modules'),list(TEST_MODULES))
        and exact(report.get('declared'),ids) and exact(report.get('executed'),ids)
        and type(report.get('tests')) is int and report['tests'] == len(ids)
        and all(type(report.get(k)) is int and report[k] == 0 for k in ('errors','failures','skipped'))
        and exact(report.get('source_pins'),sources) and report.get('transport_started') is False,
        'complete same-source declared pure suite')
    need(end.get('status') == 'PASS' and type(end.get('tests')) is int and end['tests'] == len(ids)
        and exact(end.get('report_pin'),rp) and end.get('transport_started') is False, 'actual test terminal')
    legacy.validate_budget(report['budget']); legacy.validate_budget(end['budget'])
    legacy.terminal_covers_report(report['budget'],end['budget'])
    fixture = report.get('fixture_workspace',{})
    need(fixture.get('status') == 'PASS_OWNED_EMPTY_FIXTURE_RECLAIMED'
        and fixture.get('path') == str(C/'tests-tmp') and fixture.get('removed_empty_directory') is True
        and fixture.get('all_fixture_bytes_count_as_source') is True, 'bounded owned test fixture evidence')
    return dict(report_pin=rp,tool_pin=tp,tests=len(ids),modules=list(TEST_MODULES))


def control_file(name):
    need(type(name) is str and Path(name).name == name and name.endswith(('.json','.json.gz')),
         'flat named control JSON required')
    return C/name


def absent_output():
    binding.base.persistent_path(str(OUT))
    need(not os.path.lexists(OUT), 'future output absent until separate execution admission')


def proposal_evidence(registry, bp):
    report,rp = registry.doc(binding.C/'HOST_BINDING_NEXT_PLAN_PROPOSAL_002.json.gz')
    tool,tp = registry.doc(binding.C/'HOST_BINDING_NEXT_PLAN_PROPOSAL_002_TOOL_RETURN.json')
    need(rp['sha256'] == PROPOSAL_SHA and tp['sha256'] == PROPOSAL_TOOL_SHA
        and report.get('status') == 'PASS_READONLY_NEXT_PLAN_DESIGN_AUTHORIZATION_REQUIRED'
        and report.get('failure') is None and exact(report.get('binding_pin'),bp), 'fixed successful proposal')
    end = terminal(tool)
    need(end.get('status') == report['status'] and exact(end.get('report_pin'),rp)
        and end.get('failure') is None and end.get('transport_started') is False, 'actual proposal terminal')
    legacy.validate_budget(report['budget'],legacy=True); legacy.validate_budget(end['budget'],legacy=True)
    legacy.terminal_covers_report(report['budget'],end['budget'])
    design,contract = report['design'],gate_contract()
    need(exact(design['true_gate'],contract['true_gate']) and exact(design['candidate_protocol'],contract['candidate_protocol'])
        and design['original_criteria_sha256'] == CRITERIA_SHA
        and design['terminal_classes'] == contract['terminal_classes'], 'fixed proposal science boundaries')
    need(exact(end.get('tests'),dict(count=59,failures=0,errors=0,skipped=0)), 'original 59 component checks')
    return report,dict(proposal_pin=rp,proposal_tool_pin=tp)


def collect_evidence(check, tests_report, tests_terminal):
    absent_output(); need(science.contract_sha256() == CRITERIA_SHA, 'unchanged original scientific contract')
    registry = Registry(check,forbidden_roots=(binding.worker.PATHS['export'],binding.worker.PATHS['build']))
    value,bp = registry.doc(BINDING)
    need(bp['sha256'] == BINDING_SHA and value.get('schema') == binding.SCHEMA
        and value.get('status') == binding.STATUS and value.get('mode') == recipe.ON
        and exact(value.get('qualification'),binding.QUALIFICATION), 'fixed successful gate Host binding')
    resources.load_baseline(check)
    proof,pp = registry.doc(C/'INHERITED_210_RESOURCES.json.gz')
    tool,tp = registry.doc(C/'INHERITED_210_RESOURCES_TOOL_RETURN.json')
    validate_clean_binding(proof,terminal(tool),bp,pp)
    need(exact(proof['source_pins'],value['source_pins']), 'clean proof frozen implementation identity')
    binding.shared.validate_environment(value['environment'],binding.shared.environment())
    need(len(value['live_dependency_pins']) == 2199, 'all original gate Host dependencies')
    binding.validate_dependency_map(value['live_dependency_pins'],value['live_dependency_pins'])
    for path,pin in value['live_dependency_pins'].items():
        registry.add(path,expected=pin,tool=not Path(path).is_relative_to(ROOT))
    binding.validate_runtime_inventory(value['runtime_pins'])
    candidate = Path(value['candidate_manifest_pin']['path']).parent
    need(exact(binding.base.candidate_entries(candidate,check),value['candidate_entries']), 'permanent runtime inventory')
    science_facts = binding._saved_science(registry)
    need(exact(science_facts,value['saved_science']) and exact(binding._active_history(registry),value['consumed_active']),
         'unchanged scientific initialization and consumed parent trial')
    prep,_ = registry.doc(value['preparation_pin']['path'],expected=value['preparation_pin'])
    build,_ = registry.doc(value['build_report_pin']['path'],expected=value['build_report_pin'])
    need(exact(binding.shared.complete_toolchain(registry,build,prep,candidate),value['complete_build_toolchain']),
         'all 19 actual toolchain roles and aliases')
    for role,pin in value['tool_pins'].items():
        registry.add(pin['path'],expected=pin,tool=True)
        need(str(Path(value['tool_aliases'][role]).resolve(strict=True)) == pin['path'], 'current Host tool alias')
    proposal,proposal_pins = proposal_evidence(registry,bp)
    parent_pin = value['consumed_active']['evidence_pins']['log']
    with open(parent_pin['path'],'rb') as stream: parent = rb.read_stream(stream,check=check,include_records=True)
    with open(parent_pin['path'],'rb') as stream: ordered = ordered_records(stream,check)
    need(parent['forward']['complete'] is True and parent['original_v1']['diagnostic_window_complete'] is True
        and parent['log_sha256'] == parent_pin['sha256'] == ordered['log_sha256']
        and ordered['ordered_records'] == PARENT_RECORDS
        and ordered['ordered_float64_record_sha256'] == PARENT_RECORD_SHA
        and ordered['raw_diagnostic_bytes_sha256'] == PARENT_RAW_SHA, 'actual complete active parent 3138 records')
    parent_basis = proposal['active_parent_comparability_basis']
    for key in ('ordered_records','ordered_float64_record_sha256','raw_diagnostic_bytes_sha256','record_counts'):
        need(exact(parent_basis[key],ordered[key]), 'unchanged ordered parent basis: '+key)
    need(exact(parent_basis['log_pin'],parent_pin), 'parent log role pin')
    log = science_facts['saved_output_pins'][str(ROOT/'validation/artifacts/a1b2a3-equation-test-20261027/axial.log')]
    with open(log['path'],'rb') as stream: baseline = original.read_stream(stream)
    check(); need(baseline['log_sha256'] == log['sha256'], 'original equation baseline log')
    baseline_summary = science.baseline_summary(baseline,check=check)
    sources,anchors = resources.current_sources(check)
    for path,pin in sources.items(): registry.add(path,expected=pin,source=True)
    tests = test_evidence(registry,sources,tests_report,tests_terminal)
    total = sum(p['size_bytes'] for p in science_facts['original_input_pins'].values())+science_facts['deck_pin']['size_bytes']
    need(total < resources.LIMITS['output_bytes']-resources.LIMITS['log_bytes'], 'inputs, deck and full log fit output')
    binding.validate_loaded_sources([getattr(m,'__file__','') for m in tuple(sys.modules.values())
        if getattr(m,'__file__',None)],sources)
    registry.recheck(); need(exact(sources,resources.current_sources(check)[0]), 'new 253-source identity drift')
    need(exact(binding.base.candidate_entries(candidate,check),value['candidate_entries']), 'runtime inventory drift')
    binding.shared.validate_environment(value['environment'],binding.shared.environment()); absent_output()
    return dict(binding_pin=bp,binding_recheck_pin=pp,binding_recheck_terminal_pin=tp,
        original_dependency_files=2199,source_pins=sources,tests=tests,resource_basis_pins=anchors,
        runtime_pins=value['runtime_pins'],candidate_manifest_pin=value['candidate_manifest_pin'],
        original_input_pins=science_facts['original_input_pins'],deck_pin=science_facts['deck_pin'],staged_input_bytes=total,
        baseline_log_pin=log,baseline_summary=baseline_summary,active_parent_basis=parent_basis,
        consumed_active=value['consumed_active'],environment=value['environment'],
        criteria=science.contract(),criteria_sha256=CRITERIA_SHA,
        gate_criteria=gate_contract(),gate_criteria_sha256=contract_sha256(),**proposal_pins)


def run_tests(budget, report_name):
    """Only declared pure tests; all temporary evidence remains in new C."""
    import tempfile
    suite,ids = expected_test_ids(); sources,_ = resources.current_sources(budget.check)
    path = C/'tests-tmp'; need(not os.path.lexists(path), 'fresh independently counted fixture root')
    resources.draft_pool_check(0,budget.check); path.mkdir(mode=0o700)
    identity = (path.stat().st_dev,path.stat().st_ino)
    old_temp,old_class = tempfile.tempdir,tempfile.TemporaryDirectory
    output = io.StringIO(); executed = []; peak = 0
    def checked():
        nonlocal peak
        budget.check(); need((path.stat().st_dev,path.stat().st_ino) == identity, 'fixture root identity')
        peak = max(peak,sum(p.lstat().st_size for p in path.rglob('*') if not p.is_dir()))
        resources.draft_pool_check(0,budget.check)
    class CountedDirectory(old_class):
        def __init__(self,*args,**kwargs):
            need(len(args)<3,'explicit temporary directory scope'); kwargs['dir'] = str(path)
            super().__init__(*args,**kwargs)
        def cleanup(self):
            checked(); return super().cleanup()
    class CheckedResult(unittest.TextTestResult):
        def startTest(self,test): checked(); executed.append(test.id()); super().startTest(test)
        def stopTest(self,test): super().stopTest(test); checked()
    tempfile.tempdir=str(path); tempfile.TemporaryDirectory=CountedDirectory
    try: result = unittest.TextTestRunner(stream=output,verbosity=2,resultclass=CheckedResult).run(suite)
    finally:
        tempfile.tempdir, tempfile.TemporaryDirectory = old_temp,old_class
        checked(); need(not any(path.iterdir()), 'unexpected fixture remnants retained'); path.rmdir()
    need(exact(sources,resources.current_sources(budget.check)[0]), 'tested sources changed')
    report = dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',
        modules=list(TEST_MODULES),declared=ids,executed=executed,tests=result.testsRun,
        errors=len(result.errors),failures=len(result.failures),skipped=len(result.skipped),
        output=output.getvalue(),source_pins=sources,transport_started=False,budget=budget.facts(),
        fixture_workspace=dict(status='PASS_OWNED_EMPTY_FIXTURE_RECLAIMED',path=str(path),
            removed_empty_directory=True,all_fixture_bytes_count_as_source=True,linked_peak_bytes=peak))
    pin = resources.publish(control_file(report_name),report,budget.check)
    print(json.dumps(dict(status=report['status'],tests=report['tests'],report_pin=pin,
        budget=budget.facts(),transport_started=False)),flush=True)
    budget.check(); return int(report['status'] != 'PASS')
