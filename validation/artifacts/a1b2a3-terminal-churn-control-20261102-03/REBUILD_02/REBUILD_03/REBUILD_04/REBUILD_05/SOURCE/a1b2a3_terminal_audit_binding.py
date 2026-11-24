"""Childless terminal80 Host identity binding with durable scientific history.

The complete build and manufactured qualification keep their original scopes.
Only permanent sources, seven runtime files, installed tools and saved receipts
enter the live identity. Temporary build paths and mutable documentation do not.
No PLAN, native attempt, compiler, permission probe or transport is started.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys

ROOT = Path(__file__).resolve().parents[8]
FOLDER, RUNTIME = ROOT/'validation/axial_material', ROOT/'runtime/a1b2a3'
LIBPROC = ROOT/'validation/artifacts/a1b2a3-terminal-build-20261102-01/LIBPROC_CANDIDATE'
sys.path[:0] = [str(Path(__file__).resolve().parent),str(LIBPROC),str(LIBPROC.parent),str(FOLDER),str(RUNTIME)]
import a1b2a3_gate_binding as old
import a1b2a3_terminal_audit_preparation as preparation
import prefix_forward_terminal_recipe as recipe
import prefix_forward_terminal_audit_worker as worker

base, shared, historical, legacy = old.base, old.shared, old.historical, old.legacy
need, exact, Refusal, Registry = base.need, base.exact, base.Refusal, base.Registry
strict_terminal = old.strict_terminal
validate_dependency_map = old.validate_dependency_map
validate_loaded_sources = old.validate_loaded_sources
validate_initialization_maps = old.validate_initialization_maps
C = Path(worker.PATHS['control'])
CANDIDATE = Path(worker.PATHS['candidate'])
MODE = recipe.ON
SCHEMA = 'SPOT_TERMINAL_AUDIT_READONLY_HOST_BINDING_V1'
STATUS = 'PASS_CURRENT_TERMINAL_HOST_BINDING_NO_TRANSPORT'
CAPS = dict(preparation.CAPS)
LIMITS = dict(host_seconds=300,work_seconds=290,rss_bytes=512*2**20,threads=1)
SOURCE_COUNT, ROOT_COUNT = preparation.SOURCE_COUNT, 228
QUALIFICATION = dict(old.QUALIFICATION, terminal_runtime_executed=False,
    terminal_native_fixture_is_transport=False, current_document_is_runtime_dependency=False,
    full_runtime_abi_equivalence_claimed=False, historical_tmp_payload_restored=False,
    scientific_acceptance='INDETERMINATE')
OLD_BINDING = old.C/'HOST_BINDING.json.gz'
OLD_BINDING_SHA = '036a9cf2c72454daaa10bc0277ed3d5df8d7328f644c6713c2c23e13034d6955'
GATE_C = ROOT/'validation/artifacts/a1b2a3-gate-execution-20261101-01'
GATE_OUT = ROOT/'validation/artifacts/a1b2a3-gate-test-20261101'
GATE_PINS = {
    'plan':(GATE_C/'EXECUTION_PLAN.json.gz','676fce2b22ab5409f1fbb2fee36de7d57f3c39ab19eb669b42ab8811861fb825'),
    'result':(GATE_C/'EXECUTION_RESULT.json.gz','7908190ba84b3b3cc87686687adf39ed8087a192622758a2821e97818adf2608'),
    'tool':(GATE_C/'EXECUTION_RESULT_TOOL_RETURN.json','e3453409334999a9b5a34ddc3b5dbd4612d9a20b3ced9fb3659b29a3caf120fc'),
    'claim':(GATE_C/'EXECUTION_CLAIM.json','ef2df3199c2615a94720c1cf6cbbce968f0b425b868da59ef24485409aca345c'),
    'process':(GATE_OUT/'EXECUTION_PROCESS_EVIDENCE.json.gz','78750d603edf544dcc5a11b647b0a4bd6ee5986decfdd9d93cf022b5c89eb5ed'),
    'analysis':(GATE_OUT/'ANALYSIS.json.gz','fe2b935d19cb3d442c7d9b23dd059c0ae1eeeafc29df3beaed999bf1da47cec4'),
    'saved':(GATE_C/'SAVED_CHECK_01.json.gz','c8fa172b65c7b368f9fa4469b100b9a11dd249ec40bbef8bebd680bb768b529c'),
    'saved_tool':(GATE_C/'SAVED_CHECK_01_TOOL_RETURN.json','a7440b85471189790a065e511cc6e89af128e2c31f2db1cc2abec709205ceece'),
}


def digest(value):
    return hashlib.sha256(base.canonical(value)).hexdigest()


def validate_sources(sources):
    need(type(sources) is dict and len(sources) == SOURCE_COUNT and
         worker.HISTORY_SOURCE_PATHS <= set(sources),
         'complete405 implementation including all three explicit historical readers')
    validate_dependency_map(sources,sources)
    return sources


def validate_runtime_inventory(runtime):
    need(type(runtime) is dict and set(runtime) == set(worker.RUNTIME_NAMES), 'exact seven terminal runtime roles')
    for name,pin in runtime.items():
        need(type(pin) is dict and set(pin) == base.PIN_KEYS and pin['path'] == str(CANDIDATE/name),
             'permanent terminal runtime needs a full identity')
        base.check_pin_shape(pin)
    return runtime


def validate_candidate_shape(candidate,manifest,changed,proof,sources):
    validate_sources(sources)
    need(candidate.get('schema') == worker.CANDIDATE_SCHEMA and candidate.get('status') == worker.CANDIDATE_STATUS
         and exact(candidate.get('protocol'),recipe.protocol(MODE))
         and exact(candidate.get('qualification'),worker.QUALIFICATION), 'new compiled terminal identity')
    need(candidate.get('temporary_build_tree_required') is False and
         candidate.get('build_report_temporary_paths_are_historical_only') is True and
         exact(candidate.get('source_derivation'),proof) and exact(candidate.get('provenance_pins'),sources),
         'exact complete current provenance without temporary runtime dependency')
    need(len(manifest['sources']) == 1487 and len({r['path'] for r in manifest['sources']}) == 1478,
         'complete scientific source manifest')
    need(len({Path(n).name for n in changed}) == len(changed), 'derived source basename uniqueness')
    inventory = candidate.get('inventory')
    need(type(inventory) is dict and set(worker.RUNTIME_NAMES) <= set(inventory), 'complete runtime inventory')
    for name,pin in inventory.items():
        shared.relative_name(name); base.check_pin_shape(pin)
        need(set(pin) == base.COMPACT_KEYS and pin['path'] == str(CANDIDATE/name),
             'exact candidate compact inventory is promoted during binding')
    return inventory


def candidate_closure(registry,sources,prep):
    manifest,changed,proof = recipe.source_plan(MODE)
    candidate = worker.validate_candidate(CANDIDATE,manifest,changed,proof,registry.check)
    inventory = validate_candidate_shape(candidate,manifest,changed,proof,sources)
    for key,value in worker.observer_fields(prep).items():
        need(exact(candidate.get(key),value), 'candidate uses the exact admitted observer: '+key)
    report,rp = registry.doc(CANDIDATE/'build_report.json')
    cp = registry.add(CANDIDATE/'candidate_manifest.json')
    need(report['mode'] == MODE and report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT'
         and report['transport_executed'] is False and
         report['historical_binary_byte_identical_claim'] is False and
         report['no_new_cross_path_object_equivalence_claim'] is True, 'compile-only scope preserved')
    manifest_sha = hashlib.sha256(recipe.canonical(manifest)).hexdigest()
    need(report['source_manifest']['sha256'] == manifest_sha == prep['source_manifest_sha256'],
         'actual compilation used the admitted terminal source manifest')
    rows = report.get('commands')
    need(type(rows) is list and 110 <= len(rows) <= 117, 'complete original compiler recipe')
    expected = set(worker.RUNTIME_NAMES)|{'build_report.json','derived_manifest.json'}|{
        'derived_sources/'+Path(name).name for name in changed}
    for row in rows:
        pin = row['log']; name = 'logs/'+Path(pin['path']).name
        need(pin['path'] == str(Path(worker.PATHS['build'])/'logs'/(row['label']+'.log'))
             and name not in expected, 'unique historical log pathname')
        need(name in inventory and all(inventory[name][k] == pin[k] for k in ('size_bytes','sha256')),
             'permanent native log matches original raw command receipt')
        expected.add(name)
    need(set(inventory) == expected, 'exact runtime, derived sources and retained native logs')
    entries = base.candidate_entries(CANDIDATE,registry.check)
    directories = {str(p) for name in expected for p in Path(name).parents if str(p) != '.'}
    need({n for n,k in entries if k == 'file'} == expected|{'candidate_manifest.json'} and
         {n for n,k in entries if k == 'directory'} == directories, 'complete permanent candidate tree')
    files = {name:registry.add(CANDIDATE/name,expected=p) for name,p in inventory.items()}
    files['candidate_manifest.json'] = cp
    replacements = {'src/equation_kernel.f90':RUNTIME/'equation_kernel.f90',
        'src/equation_diagnostic.f90':RUNTIME/'prefix_forward_diagnostic.f90',
        'src/prefix_forward_kernel.f90':RUNTIME/'prefix_forward_kernel.f90',
        'src/prefix_forward_step.f90':RUNTIME/'prefix_forward_step.f90'}
    need((CANDIDATE/'derived_manifest.json').read_bytes() == recipe.canonical(manifest), 'literal derived manifest')
    for row in manifest['sources']:
        name = shared.relative_name(row['path'])
        pin = registry.add(replacements.get(name,ROOT/name),source=True)
        if name in changed:
            raw = changed[name]
            need(len(raw) == row['size_bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'] and
                 (CANDIDATE/'derived_sources'/Path(name).name).read_bytes() == raw, 'exact derived source bytes')
        else:
            need((pin['size_bytes'],pin['sha256']) == (row['size_bytes'],row['sha256']), 'original manifest source bytes')
    for name,pin in report['runtime_files'].items():
        need(pin['path'] == str(Path(worker.PATHS['build'])/'runtime'/name) and
             all(pin[k] == files[name][k] for k in ('size_bytes','sha256')), 'copied runtime preserves built bytes')
    runtime = {name:files[name] for name in worker.RUNTIME_NAMES}; validate_runtime_inventory(runtime)
    return dict(candidate_manifest_pin=cp,build_report_pin=rp,runtime_pins=runtime,
        files=files,entries=entries,source_rows=1487,unique_source_files=1478,
        derived_manifest_sha256=manifest_sha,source_derivation=proof,
        temporary_build_paths_read=False), report


def prior_binding_closure(registry):
    """Recheck the fixed old proof directly, never invoke its dynamic collector."""
    value,pin = registry.doc(OLD_BINDING)
    need(pin['sha256'] == OLD_BINDING_SHA and value.get('schema') == old.SCHEMA and
         value.get('status') == old.STATUS and value.get('mode') == old.MODE and
         exact(value.get('qualification'),old.QUALIFICATION), 'sealed gate60 Host proof')
    deps = value['live_dependency_pins']
    need(len(deps) == 2199, 'complete historical gate Host closure')
    validate_dependency_map(deps,deps)
    for path,p in deps.items(): registry.add(path,expected=p,tool=not Path(path).is_relative_to(ROOT))
    old.validate_runtime_inventory(value['runtime_pins'])
    need(base.candidate_entries(old.CANDIDATE,registry.check) == value['candidate_entries'], 'old permanent runtime retained')
    shared.validate_environment(value['environment'],shared.environment())
    science = old._saved_science(registry); active = old._active_history(registry)
    need(exact(science,value['saved_science']) and exact(active,value['consumed_active']),
         'original initialization/results and consumed active trial preserved')
    return dict(binding_pin=pin,live_dependencies=len(deps),saved_science=science,
        consumed_active=active,old_claim_reusable=False,old_authority_transferred=False,
        scientific_acceptance='INDETERMINATE')


def validate_gate_history_shape(plan,result,full,saved,pins):
    need(type(pins) is dict and set(pins) == set(GATE_PINS), 'all eight fixed gate trial evidence roles')
    for role,(path,sha) in GATE_PINS.items():
        p = pins[role]; base.check_pin_shape(p)
        need(p['path'] == str(path) and p['sha256'] == sha, 'fixed historical gate trial: '+role)
    need(plan.get('mode') == recipe.parent.ON and plan.get('output_path') == str(GATE_OUT) and
         plan.get('context_path') == str(GATE_OUT/'context') and
         plan.get('claim_path') == str(GATE_C/'EXECUTION_CLAIM.json'), 'old gate attempt has separate scope')
    need(result.get('status') == full.get('status') == 'BOUNDED_TRIAL_CLOSED_NO_RETRY' and
         result.get('process_evidence_complete') is True and result.get('original_initialization_unchanged') is True,
         'original complete closed gate attempt')
    for key in ('status','plan_pin','authorization_pin','claim_created','native_attempted','transport_started','retry_performed'):
        need(exact(result.get(key),full.get(key)), 'result and complete process evidence differ: '+key)
    need(full['claim_created'] is True and full['native_attempted'] is True and
         full['transport_started'] is True and full['retry_performed'] is False,
         'historical gate claim is consumed without retry')
    historical.same_pin(result['plan_pin'],pins['plan'])
    historical.same_pin(result['process_evidence_pin'],pins['process'])
    historical.same_pin(full['claim_pin'],pins['claim']); historical.same_pin(full['analysis_pin'],pins['analysis'])
    need(saved.get('status') == 'PASS_SAVED_GATE_TRIAL_RECHECK_NO_TRANSPORT' and
         saved.get('execution_admitted') is False and saved.get('new_transport_started') is False and
         saved.get('transport_started') is False and saved.get('native_attempt_authenticated') is True and
         saved.get('saved_transport_started') is True and saved.get('saved_transport_authenticated') is True and
         saved.get('original_initialization_unchanged') is True and
         saved.get('scientific_acceptance') == 'INDETERMINATE', 'saved trial verification retains original scope')
    for key,role in (('plan_pin','plan'),('original_result_pin','result'),('original_tool_pin','tool'),
                     ('process_evidence_pin','process'),('analysis_pin','analysis')):
        historical.same_pin(saved[key],pins[role])
    need(exact(saved['authenticated_gate_decision'],full['authenticated_gate_decision']), 'unchanged observed gate decision')


def consumed_gate_closure(registry):
    """Reuse pure process/readback primitives, with no old dynamic resource gate."""
    import a1b2a3_gate_execution as execution
    docs,pins = {},{}
    for role,(path,_) in GATE_PINS.items(): docs[role],pins[role] = registry.doc(path)
    plan,result,full,saved = (docs[k] for k in ('plan','result','process','saved'))
    validate_gate_history_shape(plan,result,full,saved,pins)
    execution.fd.validate_shape(plan)
    for role,report_role,status in (('tool','result',result['status']),
                                   ('saved_tool','saved','PASS_SAVED_GATE_TRIAL_RECHECK_NO_TRANSPORT')):
        end = strict_terminal(docs[role])
        need(end.get('status') == status and exact(end.get('report_pin'),pins[report_role]), 'actual historical terminal pin')
        legacy.validate_budget(docs[report_role]['budget']); legacy.validate_budget(end['budget'])
        legacy.terminal_covers_report(docs[report_role]['budget'],end['budget'])
    closure = execution.authenticate_process(plan,pins['plan'],full,registry.check)
    need(exact(closure,saved['original_closure']), 'same independently reaped historical gate process')
    execution.verify_saved_inputs(plan,full['output_context_pins'],registry.check)
    # Do not recheck old staged input bytes: Dragon may have legitimately
    # written context files. The ten permanent originals and saved final pins
    # are distinct obligations, as they were in the original saved checker.
    for value in (plan['input_pins'],full['output_context_pins']): old._register_pins(value,registry)
    for key in ('runtime_pin','runtime_library_pins','baseline_log_pin','parent_log_pin','deck_pin',
                'source_pins','evidence','formal_plan_pin','preparation_preflight_pin','resource_authorization_pin',
                'python_pin','ps_pin'):
        old._register_pins(plan[key],registry)
    old._register_pins(full,registry); old._register_pins(docs['claim'],registry)
    analyzed = execution.analyze_current(plan,full['log_pin'],registry.check)
    need(exact(analyzed,docs['analysis']), 'original three-log analysis reproduced without a solve')
    decision = execution.formal.checks.classify_gate(analyzed['gate_readback'],
        analyzed['parent_comparison'],native_authenticated=True)
    need(exact(decision,full['authenticated_gate_decision']) and
         decision['scientific_acceptance'] == 'INDETERMINATE' and
         decision['terminal_class'] == 'COMPLETE_JT60_INNER_NOT_PASSED', 'old JT60 remains unpassed')
    return dict(evidence_pins=pins,original_closure=closure,authenticated_gate_decision=decision,
        output_context_pins=full['output_context_pins'],log_pin=full['log_pin'],
        old_claim_reusable=False,remaining_attempts=0,new_attempts_authorized=0,
        original_initialization_unchanged=True,final_context_not_assumed_initial_bytes=True,
        original_native_exit_code=analyzed['native_exit_code'],
        original_native_exit_code_known=analyzed['native_exit_code_known'],
        scientific_acceptance='INDETERMINATE',new_transport_started=False)


def _add_explicit_map(registry,pins):
    need(type(pins) is dict, 'explicit persistent evidence map')
    for name,p in pins.items():
        need(type(p) is dict and name == p.get('path'), 'path-keyed durable evidence')
        registry.add(name,expected=p,tool=not Path(name).is_relative_to(ROOT))


def collect(check=lambda:None):
    check(); sys.addaudithook(legacy.ban_process)
    import a1b2a3_terminal_audit_binding_resources as resources
    # One invocation owns one complete historical basis; immutable proofs are
    # not recursively reloaded at every receipt. Live sources are rehashed below.
    frozen = resources.frozen_evidence(check)
    sources,anchors = frozen['source_pins'],frozen['bridge_pins']; validate_sources(sources)
    basis_seal = digest(frozen['bridge'])
    registry = Registry(check,forbidden_roots=(worker.PATHS['export'],preparation.ACCOUNTING_PATHS['build']))
    prep = frozen['preparation']; pp = frozen['preparation_pin']
    need(exact(prep['source_pins'],sources) and prep['source_closure_sha256'] == digest(sources)
         and exact(prep['resource_caps'],CAPS) and prep['control'] == MODE,
         'complete current prepared terminal source and exact approved resources')
    preparation.validate_preparation_shape(prep)
    for value in (anchors,frozen['bridge_pins'],frozen['evidence_pins']): _add_explicit_map(registry,value)
    registry.add(pp['path'],expected=pp)
    authorization,ap = registry.doc(prep['authorization_pin']['path'],expected=prep['authorization_pin'])
    preparation.validate_authorization(authorization)
    need(exact(frozen['qualifications'],{key:prep[key] for key in frozen['qualifications']}),
         'original full-source native and pure qualifications')
    old._register_pins(frozen['qualifications'],registry)
    candidate,report = candidate_closure(registry,sources,prep)
    need(exact(candidate['runtime_pins'],frozen['runtime_inventory']), 'independently verified seven runtime identities')
    tools = shared.complete_toolchain(registry,report,prep,CANDIDATE)
    for role,p in prep['tool_pins'].items():
        registry.add(p['path'],expected=p,tool=True)
        need(str(Path(prep['tool_aliases'][role]).resolve(strict=True)) == p['path'], 'current installed tool alias')
    need(shared.environment()['python_executable'] == prep['tool_pins']['python']['path'], 'current bound Python')
    shared.validate_environment(prep['environment'],shared.environment())
    compiler = old._compiler_history(registry,prep)
    prior = prior_binding_closure(registry)
    consumed = consumed_gate_closure(registry)
    for path,p in sources.items(): registry.add(path,expected=p,source=True)
    validate_loaded_sources([getattr(m,'__file__','') for m in tuple(sys.modules.values())
                             if getattr(m,'__file__',None)],sources)
    registry.recheck()
    current = resources.proposal.current_sources(frozen['bridge'],check)
    need(exact(current,sources) and digest(frozen['bridge']) == basis_seal,
         'unchanged complete implementation and sealed basis after collection')
    need(base.candidate_entries(CANDIDATE,check) == candidate['entries'], 'permanent candidate inventory changed')
    shared.validate_environment(prep['environment'],shared.environment())
    return dict(schema=SCHEMA,status=STATUS,mode=MODE,scope=str(C),limits=LIMITS,resource_caps=CAPS,
        qualification=QUALIFICATION,authorization_pin=ap,source_pins=sources,
        implementation_source_pins=sources,implementation_source_closure_sha256=digest(sources),
        compiled_source_pins=sources,compiled_source_closure_sha256=digest(sources),
        candidate_manifest_pin=candidate['candidate_manifest_pin'],build_report_pin=candidate['build_report_pin'],
        runtime_pins=candidate['runtime_pins'],candidate_entries=candidate['entries'],
        candidate_source_rows=1487,candidate_unique_source_files=1478,
        candidate_files=len(candidate['files']),source_derivation=candidate['source_derivation'],
        derived_manifest_sha256=candidate['derived_manifest_sha256'],preparation_pin=pp,
        build_gate_pin=frozen['build_result_pin'],build_tool_pin=frozen['build_tool_pin'],
        complete_build_proof=frozen['compiled_proof'],historical_baseline_pin=frozen['baseline_pin'],
        accounting_paths=dict(preparation.ACCOUNTING_PATHS),execution_paths=dict(preparation.PATHS),
        original_failure_boundary_pin=prep['failure_boundary_pin'],
        readonly_export_manifest_historical_pin=prep['readonly_export_pin'],
        original_failure_preserved=True,consumed_build_not_resumed=True,
        historical_bridge_pins=frozen['bridge_pins'],
        historical_disposition=frozen['baseline']['retained'],
        history_disposition_evidence_pins=resources.proposal.history_bridge_pins(frozen['bridge']),
        historical_build_qualifications=frozen['qualifications'],
        historical_compiler_qualifications=compiler,complete_build_toolchain=tools,
        tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],environment=prep['environment'],
        prior_gate_binding=prior,saved_science=prior['saved_science'],consumed_active=prior['consumed_active'],
        consumed_gate=consumed,live_dependency_pins=registry.pins,
        interface_scope=dict(source_and_compiled_link_closure_verified=True,runtime_files_byte_bound=True,
            native_manufactured_qualification_is_separate=True,new_runtime_executed=False,
            complete_argument_abi_equivalence_claimed=False),temporary_build_paths_read=False,
        current_document_is_runtime_dependency=False,resource_authority_inherited=False,
        new_plan_created=False,transport_authorized=False,execution_admitted=False,new_attempts_authorized=0)


def verify_binding(value,check=lambda:None):
    need(type(value) is dict and value.get('schema') == SCHEMA and value.get('status') == STATUS and
         value.get('mode') == MODE and exact(value.get('qualification'),QUALIFICATION), 'terminal Host binding scope')
    need(exact(collect(check),value), 'complete current terminal Host identity differs')
    return dict(schema=SCHEMA+'_CHECK',status='PASS_TERMINAL_HOST_BINDING_RECHECK',
        source_files=SOURCE_COUNT,compiled_source_files=SOURCE_COUNT,runtime_files=7,resource_roots=ROOT_COUNT,
        live_dependency_files=len(value['live_dependency_pins']),original_inputs=10,staged_inputs=10,saved_output_files=14,
        original_active_claim_consumed=True,original_gate_claim_consumed=True,
        transport_started=False,execution_admitted=False,new_plan_created=False,new_attempts_authorized=0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('command',choices=('check',)); parser.add_argument('--binding-sha',required=True)
    args = parser.parse_args(argv)
    need(len(args.binding_sha) == 64 and all(c in '0123456789abcdef' for c in args.binding_sha), 'exact binding SHA256')
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'Python -B -s -S required')
    budget = legacy.Budget(STARTED); sys.addaudithook(legacy.ban_process); budget.check()
    def timeout(*unused): raise TimeoutError('300 second complete read-only Host limit')
    signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+300-time.monotonic()))
    registry = Registry(budget.check)
    value,pin = registry.doc(C/'HOST_BINDING.json.gz')
    need(pin['sha256'] == args.binding_sha, 'requested immutable binding identity')
    result = verify_binding(value,budget.check)
    import a1b2a3_terminal_audit_binding_resources as resources
    measured = resources.full_resources(budget.check,owner_started=budget.started)
    resources.validate_resources(measured)
    need(exact(measured['source_pins'],value['source_pins']), 'complete resource and Host source identity')
    registry.recheck(); budget.check()
    print(json.dumps(dict(**result,binding_pin=pin,resource_forecast=measured['forecast'],
        current_document_pin=measured.get('document_pin'),budget=budget.facts()),sort_keys=True),flush=True)
    budget.check(); signal.setitimer(signal.ITIMER_REAL,0)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

