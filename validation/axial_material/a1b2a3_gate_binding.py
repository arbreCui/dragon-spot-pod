"""Persistent, childless gate60 Host identity binding; no PLAN or execution.

The sealed compile/readback proof keeps its original 243-source scope.  Four
new binding files form a separate 247-source closure.  Saved transport results,
compiler qualification and document archives retain their historical meaning.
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
import tarfile

ROOT = Path(__file__).resolve().parents[2]
FOLDER, RUNTIME = ROOT/'validation/axial_material', ROOT/'runtime/a1b2a3'
sys.path[:0] = [str(FOLDER), str(RUNTIME)]
import a1b2a3_prefix_control_binding as base
import a1b2a3_prefix_control_binding_v4 as historical
import a1b2a3_active_build_binding as shared
import a1b2a3_prefix_plan as legacy
import a1b2a3_gate_build_preparation as preparation
import prefix_forward_gate_recipe as recipe
import prefix_forward_gate_worker as worker

need, exact, Refusal = base.need, base.exact, base.Refusal
Registry = base.Registry
C = ROOT/'validation/artifacts/a1b2a3-gate-build-20261101-01'
CANDIDATE = ROOT/'validation/artifacts/a1b2a3-gate-runtime-20261101-01'
BACKUP = ROOT/'validation/artifacts/a1b2a3-gate-build-backup-20261101-01'
MODE = recipe.ON
SCHEMA = 'SPOT_GATE_READONLY_HOST_BINDING_V1'
STATUS = 'PASS_CURRENT_GATE_HOST_BINDING_NO_TRANSPORT'
AUTH_SCHEMA = 'SPOT_GATE_READONLY_HOST_BINDING_AUTHORIZATION_V1'
READONLY_SCHEMA = 'SPOT_GATE_COMPILED_CANDIDATE_INDEPENDENT_READONLY_V1'
READONLY_STATUS = 'PASS_GATE_COMPILED_CANDIDATE_READONLY'
READONLY_SHA = '16003f06d4cd552b50fe6ad2db5a48f4827378ad6f736b4bfd11dd797b76a4bb'
READONLY_TOOL_SHA = '2ed3def96a87f9edf40a34083785b4d8beb421678fbb03d92052356e5dbc470b'
COMPILED_SOURCE_SHA = '4448a6ed2412a656738962ad37f2acb49386e82fd8fd3f3d143197524e0be6d7'
CAPS = dict(fresh_bytes=15*2**29, source_bytes=424*2**20)
LIMITS = dict(host_seconds=300, work_seconds=290, rss_bytes=512*2**20, threads=1)
QUALIFICATION = dict(readonly_admitted=True, transport_authorized=False,
    transport_started=False, initialization_started=False, compiler_started=False,
    execution_admitted=False, execution_claim_created=False, new_plan_created=False,
    new_plan_authorized=False, new_attempts_authorized=0, physics_qualified=False,
    numerical_equivalence_claimed=False, historical_receipts_modified=False,
    historical_resource_authority_promoted=False, future_execution_requires_new_plan=True)
ACTIVE_C = ROOT/'validation/artifacts/a1b2a3-active-execution-20261031-01'
ACTIVE_OUT = ROOT/'validation/artifacts/a1b2a3-active-test-20261031'
ACTIVE_PINS = {
    'plan': (ACTIVE_C/'EXECUTION_PLAN.json.gz', 'ac2417c718e7a39c5542f087f4085393bbeb00c931f318e2dbd6d80f1e1b7eab'),
    'result': (ACTIVE_C/'EXECUTION_RESULT.json.gz', 'a568836854db4fe4a9707dd194472a50afc479fc4f3d0d1037f9a38b71f0eb63'),
    'claim': (ACTIVE_C/'EXECUTION_CLAIM.json', 'b23a7e3b90e6b71e90b94bf51359d45ce8d03e06d3624c50c5138981554aed06'),
    'process': (ACTIVE_OUT/'EXECUTION_PROCESS_EVIDENCE.json.gz', 'cdfc97dd973cd7f97dfd765909e3c0fe2bf61cf11856c830bed9d63d736717b8'),
    'analysis': (ACTIVE_OUT/'ANALYSIS.json.gz', '423d14c7d33650979884ae5f63bb38c535cd1cc41cfef446ad72a3777107b0db'),
    'log': (ACTIVE_OUT/'axial.log', '2a14a14910ba2650b440a1e5643cae34252041a73a224a23421f8d60be92e1c9'),
    'context': (ACTIVE_OUT/'context/_main001', '518da0e668efb22bfe1feb0f50f61f18a26e781b5af9427c6b6ad68e1610b13d'),
}


def authorization(user_statement):
    value = dict(schema=AUTH_SCHEMA, status='APPROVED_READONLY_HOST_BINDING_ONLY',
        scope=str(C), mode=MODE, allowed_operations=['bind', 'check'],
        resource_caps=CAPS, limits=LIMITS, qualification=QUALIFICATION,
        user_statement=user_statement)
    return validate_authorization(value)


def validate_authorization(value):
    need(type(value) is dict and set(value) == {'schema','status','scope','mode',
        'allowed_operations','resource_caps','limits','qualification','user_statement'},
        'exact read-only Host authorization fields')
    need(value['schema'] == AUTH_SCHEMA and value['status'] == 'APPROVED_READONLY_HOST_BINDING_ONLY'
        and value['scope'] == str(C) and value['mode'] == MODE
        and value['allowed_operations'] == ['bind','check']
        and exact(value['resource_caps'], CAPS) and exact(value['limits'], LIMITS)
        and exact(value['qualification'], QUALIFICATION)
        and type(value['user_statement']) is str and bool(value['user_statement'].strip()),
        'read-only authority cannot become a PLAN, attempt or new resource grant')
    return value


def strict_terminal(tool):
    need(type(tool) is dict and type(tool.get('calls')) is list and tool['calls'], 'actual tool calls')
    for row in tool['calls'][:-1]:
        need(type(row) is dict and 'exit_code' not in row and type(row.get('session_id')) is int,
            'open tool receipt shape')
    row = tool['calls'][-1]
    need(type(row) is dict and type(row.get('exit_code')) is int and row['exit_code'] == 0
        and 'session_id' not in row and type(row.get('output')) is str, 'actual closed zero exit')
    try:
        value = base.decode(row['output'].strip().encode())
    except (ValueError, TypeError, UnicodeError) as error:
        raise Refusal('exactly one complete terminal JSON object required') from error
    need(type(value) is dict, 'terminal JSON object required')
    return value


def validate_dependency_map(actual, expected):
    need(type(actual) is dict and type(expected) is dict and exact(actual, expected), 'complete dependency map differs')
    for name, pin in actual.items():
        need(type(pin) is dict and set(pin) == base.PIN_KEYS and name == pin.get('path'), 'full path-keyed dependency')
        base.check_pin_shape(pin)
    return actual


def validate_loaded_sources(names, source_pins):
    for name in names:
        path = Path(name).absolute()
        if path.is_relative_to(ROOT) and path.suffix == '.py':
            need(str(path) in source_pins and source_pins[str(path)]['path'] == str(path), 'undeclared imported source: '+str(path))


def validate_runtime_inventory(runtime, dependencies=None, *, historical=False):
    need(type(runtime) is dict and set(runtime) == set(worker.RUNTIME_NAMES), 'exact seven runtime roles')
    for name, pin in runtime.items():
        keys = base.COMPACT_KEYS if historical else base.PIN_KEYS
        need(type(pin) is dict and set(pin) == keys and pin['path'] == str(CANDIDATE/name),
            'exact permanent runtime identity representation')
        base.check_pin_shape(pin)
        if historical:
            need(type(dependencies) is dict and pin['path'] in dependencies,
                'archived runtime requires its complete dependency identity')
            current = dependencies[pin['path']]
            need(type(current) is dict and set(current) == base.PIN_KEYS
                and exact(base.compact(current), pin), 'runtime archive and full dependency differ')
            base.check_pin_shape(current)


def validate_candidate_evidence(report, tool, report_pin):
    need(report_pin['path'] == str(C/'CANDIDATE_READONLY.json.gz') and report_pin['sha256'] == READONLY_SHA,
        'sealed independent readback report')
    need(report.get('schema') == READONLY_SCHEMA and report.get('status') == READONLY_STATUS
        and report.get('source_closure_sha256') == COMPILED_SOURCE_SHA
        and exact(report.get('qualification'), worker.QUALIFICATION), 'original compile-only candidate scope')
    for key, value in dict(source_count=243, source_rows=1487, unique_source_files=1478,
            commands=117, stages=18, workers=20, candidate_files=133).items():
        need(type(report.get(key)) is int and report[key] == value, 'complete sealed readback: '+key)
    for key in ('all_children_reaped','all_raw_exits_zero','all_stages_and_actual_stdout_bound','serial_original_clock_verified'):
        need(report.get(key) is True, 'original independent build verification: '+key)
    need(report.get('candidate_validation_temporary_paths_read') is False
        and report.get('read_only_host_binding_pending') is True
        and report.get('scientific_acceptance') == 'INDETERMINATE'
        and all(report.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
        'original readback cannot be promoted to execution')
    deps = report.get('live_dependency_pins')
    need(type(deps) is dict and len(deps) == 1978, 'all 1978 original dependencies')
    validate_dependency_map(deps, deps)
    validate_runtime_inventory(report['runtime_pins'], deps, historical=True)
    end = strict_terminal(tool)
    need(end.get('status') == READONLY_STATUS and exact(end.get('report_pin'), report_pin)
        and exact(end.get('candidate_manifest_pin'), report['candidate_manifest_pin'])
        and end.get('transport_started') is False and end.get('read_only_host_binding_pending') is True,
        'actual terminal binds complete published candidate proof')
    for key, value in dict(commands=117,stages=18,workers=20,runtime_files=7,candidate_files=133,live_dependencies=1978).items():
        need(type(end.get(key)) is int and end[key] == value, 'terminal completeness: '+key)
    legacy.validate_budget(report['budget'], legacy=True); legacy.validate_budget(end['budget'], legacy=True)
    legacy.terminal_covers_report(report['budget'], end['budget'])
    return end


def validate_initialization_maps(original, staged, saved):
    need(type(original) is dict and type(staged) is dict and type(saved) is dict
        and len(original) == len(staged) == 10 and set(original) == set(staged) and len(saved) == 14,
        'complete original10/staged10/saved14 scope')
    for name, pin in original.items():
        other = staged[name]
        base.check_pin_shape(pin); base.check_pin_shape(other)
        need(Path(name).name == name and Path(pin['path']).name == Path(other['path']).name == name
            and pin['path'] != other['path']
            and all(pin[k] == other[k] for k in ('size_bytes','sha256'))
            and exact(saved.get(other['path']), other), 'initialization pair or saved inventory differs')
    for path, pin in saved.items():
        need(path == pin['path'], 'saved map path differs'); base.check_pin_shape(pin)


def validate_consumed_active(plan, result, claim, pins):
    need(type(pins) is dict and set(pins) == set(ACTIVE_PINS), 'complete consumed active evidence')
    for name, (path, digest) in ACTIVE_PINS.items():
        base.check_pin_shape(pins[name])
        need(pins[name]['path'] == str(path) and pins[name]['sha256'] == digest, 'frozen active evidence: '+name)
    need(plan.get('schema') == 'SPOT_PREFIX_FORWARD_ACTIVE_EXECUTION_PREPARATION_PLAN_V1'
        and plan.get('mode') == 'first-forward-prefix-active-loop'
        and plan.get('output_path') == str(ACTIVE_OUT) and plan.get('context_path') == str(ACTIVE_OUT/'context')
        and plan.get('claim_path') == str(ACTIVE_C/'EXECUTION_CLAIM.json'), 'historical active scope')
    need(result.get('status') == 'BOUNDED_TRIAL_CLOSED_NO_RETRY' and result.get('native_attempted') is True
        and result.get('transport_started') is True and result.get('retry_performed') is False
        and result.get('original_initialization_unchanged') is True and result.get('claim_created') is True,
        'preserve consumed active run')
    need(claim.get('schema') == 'SPOT_PREFIX_FORWARD_ACTIVE_EXECUTION_CLAIM_V1'
        and type(claim.get('native_attempts_allowed')) is int and claim['native_attempts_allowed'] == 1
        and type(claim.get('retries')) is int and claim['retries'] == 0,
        'original single attempt is consumed')
    historical.same_pin(result['plan_pin'], pins['plan']); historical.same_pin(claim['plan_pin'], pins['plan'])
    historical.same_pin(result['authorization_pin'], claim['authorization_pin'])
    historical.same_pin(result['process_evidence_pin'], pins['process'])
    need(type(plan.get('input_pins')) is dict and len(plan['input_pins']) == 10
        and set(plan['input_pins']) == set(plan.get('staged_input_pins', {})), 'ten active initialization pairs')
    for name, pin in plan['input_pins'].items():
        staged = plan['staged_input_pins'][name]
        need(staged['path'] == str(ACTIVE_OUT/'context'/name)
            and all(pin[k] == staged[k] for k in ('size_bytes','sha256')), 'active saved initialization bytes')
    return dict(status=result['status'],transport_started=True,native_attempted=True,retry_performed=False,
        old_claim_reusable=False,remaining_attempts=0,new_attempts_authorized=0,
        context_main_is_run_output_not_initialization=True,original_receipts_preserved=True)


def _register_pins(value, registry):
    """Promote current full/compact byte evidence to full stable identities.

    Only explicitly current evidence is passed here. Archived locate-log pins
    in the old installed-library manifest use _compiler_history instead.
    """
    if type(value) is dict:
        if set(value) in (base.PIN_KEYS, base.COMPACT_KEYS):
            need(value['path'] != str(ROOT/'INPUTS_AND_RESULTS.md'), 'mutable document is not a live dependency')
            registry.add(value['path'], expected=value, tool=not Path(value['path']).is_relative_to(ROOT))
        else:
            for child in value.values(): _register_pins(child, registry)
    elif type(value) is list:
        for child in value: _register_pins(child, registry)


def verify_archive(registry, archive_pin, members):
    """Stream exact archive members without extracting or creating any file."""
    registry.add(archive_pin['path'], expected=archive_pin)
    need(type(members) is dict and members, 'explicit complete archive members')
    need(sum(p['size_bytes'] for p in members.values()) < 128*2**20, 'bounded complete source/evidence archive')
    observed = {}
    with tarfile.open(archive_pin['path'], mode='r|xz') as stream:
        for item in stream:
            registry.check()
            name = shared.relative_name(item.name.rstrip('/'))
            if item.isdir(): continue
            need(item.isfile() and name in members and name not in observed, 'unexpected archive member')
            expected = members[name]
            need(item.size == expected['size_bytes'], 'archive member size')
            source = stream.extractfile(item); digest = hashlib.sha256(); total = 0
            need(source is not None, 'archive member data')
            with source:
                while block := source.read(128*1024):
                    registry.check(); total += len(block); digest.update(block)
            need(total == expected['size_bytes'] and digest.hexdigest() == expected['sha256'], 'archive original bytes')
            observed[name] = dict(size_bytes=total, sha256=digest.hexdigest())
    need(set(observed) == set(members), 'complete restored archive inventory')
    registry.add(archive_pin['path'], expected=archive_pin)
    return dict(archive_pin=archive_pin, files=len(observed), all_original_bytes_verified=True,
                extracted_files=0, restored_members_sha256=hashlib.sha256(base.canonical(observed)).hexdigest())


def _qualifications(registry, original_sources):
    facts = preparation.qualification_evidence(original_sources, registry.check)
    _register_pins(facts, registry)
    qualification, _ = registry.doc(facts['qualification_manifest_pin']['path'], expected=facts['qualification_manifest_pin'])
    for mode in ('pure','native'):
        report, _ = registry.doc(qualification[mode+'_report_pin']['path'], expected=qualification[mode+'_report_pin'])
        _register_pins(report, registry)
    retained, _ = registry.doc(facts['implementation_backup']['retention_pin']['path'], expected=facts['implementation_backup']['retention_pin'])
    members = {str(Path(path).relative_to(ROOT)): pin for path,pin in retained['source_pins'].items()}
    need(len(members) == 11, 'all eleven implementation source archive members')
    restored = verify_archive(registry, retained['archive_pin'], members)
    return dict(**facts, implementation_archive_recheck=restored)


def _saved_science(registry):
    facts = historical.scientific_saved_closure(registry)
    plan, _ = registry.doc(facts['execution_plan_pin']['path'], expected=facts['execution_plan_pin'])
    closeout, _ = registry.doc(facts['saved_closeout_pin']['path'], expected=facts['saved_closeout_pin'])
    validate_initialization_maps(plan['input_pins'], plan['staged_input_pins'], closeout['output_pins'])
    return dict(**facts,original_input_pins=plan['input_pins'],staged_input_pins=plan['staged_input_pins'],
                saved_output_pins=closeout['output_pins'])


def _compiler_history(registry, receipt):
    """Preserve old GC/copy scope; inspect archived locate logs, never /tmp."""
    import a1b2a3_prefix_control_binding_v5 as packaging
    values, pins = {}, {}
    for role in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):
        p = receipt[role]
        values[role], pins[role] = registry.doc(p['path'],expected=p)
    gc = values['gc_qualification_pin']; copy = values['copy_qualification_pin']
    installed = values['installed_libraries_pin']
    need(gc.get('schema') == historical.QUALIFICATION_SCHEMA
        and gc.get('status') == historical.QUALIFICATION_STATUS
        and copy.get('schema') == packaging.COPY_QUALIFICATION_SCHEMA
        and copy.get('status') == packaging.COPY_QUALIFICATION_STATUS
        and copy.get('old_gc_proof_reused_without_relabeling') is True
        and copy.get('no_new_cross_path_object_equivalence_claim') is True,
        'original compiler qualifications retain original scope')
    historical.same_pin(copy['gc_qualification_pin'], pins['gc_qualification_pin'])
    historical.same_pin(copy['manifest_pin'], pins['installed_libraries_pin'])
    for value in (gc,copy):
        for path,pin in value['live_dependency_pins'].items():
            need(path == pin['path'], 'historical compiler dependency map')
            registry.add(path,expected=pin,tool=not Path(path).is_relative_to(ROOT))
    archived, archive_pin = registry.doc(installed['metadata_archive_pin']['path'],
        expected=installed['metadata_archive_pin'])
    metadata = historical.decode_metadata_archive(archived)
    libraries, aliases = packaging.validate_installed_manifest(installed,metadata,registry)
    need(exact(libraries,copy['installed_library_pins']) and exact(aliases,copy['installed_library_aliases']),
        'original three installed-library identities')
    return dict(**pins, metadata_archive_pin=archive_pin, installed_library_pins=libraries,
        installed_library_aliases=aliases, archived_locate_logs_verified=3,
        old_resource_scopes_are_historical=True,new_object_equivalence_claimed=False)


def _active_history(registry):
    pins = {name:registry.add(path) for name,(path,_) in ACTIVE_PINS.items()}
    plan, _ = registry.doc(pins['plan']['path'], expected=pins['plan'])
    result, _ = registry.doc(pins['result']['path'], expected=pins['result'])
    claim, _ = registry.doc(pins['claim']['path'], expected=pins['claim'])
    facts = validate_consumed_active(plan, result, claim, pins)
    process, _ = registry.doc(pins['process']['path'], expected=pins['process'])
    analysis, _ = registry.doc(pins['analysis']['path'], expected=pins['analysis'])
    for key, name in (('plan_pin','plan'),('claim_pin','claim'),('analysis_pin','analysis'),('log_pin','log')):
        historical.same_pin(process[key], pins[name])
    need(process['status'] == result['status'] and process['transport_started'] is True
        and process['native_attempted'] is True and process['retry_performed'] is False,
        'actual consumed process evidence')
    need(analysis['status'] == 'COMPLETE_WINDOW_OBSERVATIONS_ONLY'
        and analysis['scientific_acceptance'] == 'INDETERMINATE'
        and analysis['native_exit_code'] is None and analysis['native_exit_code_known'] is False
        and analysis['original_problem_convergence_claimed'] is False
        and analysis['transport_started_by_analysis'] is False, 'original scientific unknowns preserved')
    _register_pins(plan, registry); _register_pins(process, registry); _register_pins(claim, registry)
    expected = {Path(p['path']).name for p in plan['staged_input_pins'].values()} | {'axial.deck','_main001'}
    entries = base.candidate_entries(ACTIVE_OUT/'context', registry.check)
    need({name for name,kind in entries if kind == 'file'} == expected
        and all(kind == 'file' for _,kind in entries), 'exact original active context inventory')
    return dict(**facts,evidence_pins=pins,context_entries=entries,
        original_native_exit_code=None, original_native_exit_code_known=False,
        scientific_acceptance=analysis['scientific_acceptance'],conditional_response=analysis['conditional_response'])


def collect(check=lambda: None):
    """Rebind current identities to immutable evidence, with no new authority."""
    check(); sys.addaudithook(legacy.ban_process)
    import a1b2a3_gate_binding_resources as resources
    sources = resources.current_sources(check)
    need(len(sources) == 247, '243 frozen plus four binding files')
    registry = Registry(check, forbidden_roots=(worker.PATHS['export'], worker.PATHS['build']))
    auth, ap = registry.doc(C/'HOST_BINDING_AUTHORIZATION.json.gz'); validate_authorization(auth)
    report, rp = registry.doc(C/'CANDIDATE_READONLY.json.gz')
    tool, tp = registry.doc(C/'CANDIDATE_READONLY_TOOL_RETURN.json')
    need(tp['sha256'] == READONLY_TOOL_SHA, 'sealed actual candidate tool result')
    terminal = validate_candidate_evidence(report, tool, rp)
    for path,pin in report['live_dependency_pins'].items():
        registry.add(path,expected=pin,tool=not Path(path).is_relative_to(ROOT))
    runtime_pins = {name:registry.pins[pin['path']] for name,pin in report['runtime_pins'].items()}
    validate_runtime_inventory(runtime_pins)
    frozen = resources.frozen_evidence(check)
    for path,pin in frozen['evidence_pins'].items():
        registry.add(path,expected=pin,tool=not Path(path).is_relative_to(ROOT))
    original = frozen['original_source_pins']
    need(len(original) == 243 and exact(original, {p:sources[p] for p in original})
        and hashlib.sha256(base.canonical(original)).hexdigest() == COMPILED_SOURCE_SHA, 'unchanged compiled closure')
    qualifications = _qualifications(registry, original)
    prep, pp = registry.doc(report['preparation_pin']['path'], expected=report['preparation_pin'])
    need(exact(prep['source_pins'], original) and prep['source_closure_sha256'] == COMPILED_SOURCE_SHA,
        'historical build preparation source closure')
    compiler_history = _compiler_history(registry,prep)
    shared.validate_environment(prep['environment'],shared.environment())
    manifest, changed, proof = recipe.source_plan(MODE)
    candidate = worker.validate_candidate(CANDIDATE,manifest,changed,proof,check)
    need(exact(candidate['provenance_pins'],original), 'candidate exact frozen provenance')
    entries = base.candidate_entries(CANDIDATE,check)
    build, bp = registry.doc(report['build_report_pin']['path'],expected=report['build_report_pin'])
    tools = shared.complete_toolchain(registry,build,prep,CANDIDATE)
    for role,pin in prep['tool_pins'].items():
        registry.add(pin['path'],expected=pin,tool=True)
        need(str(Path(prep['tool_aliases'][role]).resolve(strict=True)) == pin['path'], 'current tool alias')
    need(shared.environment()['python_executable'] == prep['tool_pins']['python']['path'], 'current bound Python')
    for row in tools['alias_resolutions']:
        need(str(Path(row['recorded_path']).resolve(strict=True)) == row['resolved_path'], 'complete tool alias')
    gate, gp = registry.doc(report['build_gate_pin']['path'],expected=report['build_gate_pin'])
    gate_tool, gtp = registry.doc(report['build_tool_pin']['path'],expected=report['build_tool_pin'])
    historical.validate_build_terminal(gate_tool,gp,gate,
        schema='SPOT_PREFIX_FORWARD_GATE_BUILD_SUPERVISOR_V1',status='PASS_COMPLETE_BUILD_NO_TRANSPORT')
    need(exact(gate['candidate_manifest_pin'],base.compact(report['candidate_manifest_pin']))
        or exact(gate['candidate_manifest_pin'],report['candidate_manifest_pin']), 'build candidate identity')
    closeout, closepin = registry.doc(C/'CLOSEOUT.json.gz')
    retention, retpin = registry.doc(closeout['backup_retention_pin']['path'],expected=closeout['backup_retention_pin'])
    archive = verify_archive(registry,closeout['main_archive_pin'],retention['files'])
    science = _saved_science(registry)
    active = _active_history(registry)
    for path,pin in sources.items(): registry.add(path,expected=pin,source=True)
    validate_loaded_sources([getattr(m,'__file__','') for m in tuple(sys.modules.values())
                             if getattr(m,'__file__',None)],sources)
    registry.recheck()
    need(exact(sources,resources.current_sources(check)), 'binding implementation drift')
    need(base.candidate_entries(CANDIDATE,check) == entries, 'candidate inventory drift')
    shared.validate_environment(prep['environment'],shared.environment())
    # Historical ABI/compiler evidence is not an executed ABI qualification of
    # this new Dragon. No dynamic resource/DOC observations enter the identity.
    return dict(schema=SCHEMA,status=STATUS,mode=MODE,scope=str(C),limits=LIMITS,
        qualification=QUALIFICATION,authorization_pin=ap,candidate_readonly_pin=rp,
        candidate_readonly_tool_pin=tp,candidate_manifest_pin=report['candidate_manifest_pin'],
        runtime_pins=runtime_pins,candidate_entries=entries,source_pins=sources,
        implementation_source_pins=sources,
        implementation_source_closure_sha256=hashlib.sha256(base.canonical(sources)).hexdigest(),
        compiled_source_pins=original,compiled_source_closure_sha256=COMPILED_SOURCE_SHA,
        build_report_pin=bp,build_gate_pin=gp,build_tool_pin=gtp,preparation_pin=pp,
        original_readonly_terminal=terminal,complete_build_toolchain=tools,
        tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],environment=prep['environment'],
        historical_baseline_pin=frozen['baseline_pin'],historical_document=frozen['historical_document'],
        historical_build_qualifications=qualifications,complete_build_archive=archive,
        historical_compiler_qualifications=compiler_history,
        historical_closeout_pin=closepin,historical_retention_pin=retpin,
        saved_science=science,consumed_active=active,live_dependency_pins=registry.pins,
        interface_scope=dict(source_and_compiled_link_closure_verified=True,
            runtime_files_byte_bound=True,old_interface_comparison_is_historical=True,
            new_runtime_executed=False,complete_argument_abi_equivalence_claimed=False),
        temporary_build_paths_read=False,current_document_is_runtime_dependency=False,
        resource_authority_inherited=False,new_plan_created=False,transport_authorized=False,
        execution_admitted=False,new_attempts_authorized=0)


def verify_binding(value, check=lambda: None):
    need(type(value) is dict and value.get('schema') == SCHEMA and value.get('status') == STATUS
        and value.get('mode') == MODE and exact(value.get('qualification'),QUALIFICATION), 'new read-only gate binding')
    current = collect(check)
    need(exact(current,value), 'complete current Host binding differs')
    return dict(schema=SCHEMA+'_CHECK',status='PASS_GATE_HOST_BINDING_RECHECK',
        source_files=247,compiled_source_files=243,compiled_dependencies=1978,
        live_dependency_files=len(value['live_dependency_pins']),runtime_files=7,
        original_inputs=10,staged_inputs=10,saved_output_files=14,
        original_active_claim_consumed=True,transport_started=False,
        execution_admitted=False,new_plan_created=False,new_attempts_authorized=0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('command',choices=('check',))
    parser.add_argument('--binding-sha',required=True)
    args = parser.parse_args(argv)
    need(len(args.binding_sha) == 64 and all(c in '0123456789abcdef' for c in args.binding_sha), 'exact binding SHA256')
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'Python -B -s -S required')
    budget = legacy.Budget(STARTED); sys.addaudithook(legacy.ban_process)
    budget.check()
    def timeout(*_): raise TimeoutError('300 second total read-only Host limit')
    signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+300-time.monotonic()))
    registry = Registry(budget.check)
    value,pin = registry.doc(C/'HOST_BINDING.json.gz')
    need(pin['sha256'] == args.binding_sha, 'requested immutable binding identity')
    result = verify_binding(value,budget.check)
    import a1b2a3_gate_binding_resources as resources
    measured = resources.full_resources(budget.check,owner_started=budget.started)
    resources.validate_resources(measured,value['source_pins'])
    registry.recheck(); budget.check()
    print(json.dumps(dict(**result,binding_pin=pin,resource_forecast=measured['forecast'],
        current_document_pin=measured.get('current_document_pin'),budget=budget.facts()),sort_keys=True),flush=True)
    budget.check()
    signal.setitimer(signal.ITIMER_REAL,0)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
