#!/usr/bin/env python3
"""Childless staged first-forward build worker; the owner alone runs tools.

Historical GC/copy evidence describes its original scope. A newly built
forward runtime is compile-only and does not acquire numerical equivalence,
scientific qualification, Host execution admission, or transport authority.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT/'validation/axial_material')]
import prefix_forward_active_build as source
import prefix_forward_active_recipe as recipe
import prefix_control_build_v5 as historical

old = historical.frozen_worker
io = old.previous
need, pin, exact = old.need, old.pin, old.exact
REQUEST_SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_BUILD_WORKER_REQUEST_V1'
BUNDLE_SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_BUILD_JOB_BUNDLE_V1'
STATE_SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_BUILD_WORKER_STATE_V1'
LAUNCH_SCHEMA = 'SPOT_PREFIX_FORWARD_ACTIVE_BUILD_LAUNCH_V1'
STATUS = 'PASS_PREFIX_FORWARD_BUILD_WORKER'
CANDIDATE_SCHEMA = 'SPOT_A1B2A3_PREFIX_FORWARD_ACTIVE_COMPILED_CANDIDATE_V1'
CANDIDATE_STATUS = 'PASS_COMPILE_ONLY_FORWARD_RUNTIME_NOT_ADMITTED'
C = ROOT/'validation/artifacts/a1b2a3-active-build-20261031-01'
PATHS = dict(export='/private/tmp/a1b2a3-active-export-20261031-01',
    build='/private/tmp/a1b2a3-active-build-20261031-01',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-active-runtime-20261031-01'), control=str(C))
REQUEST_FIELDS = set(historical.REQUEST_FIELDS)
STAGES = ('prepare', 'metadata', 'libraries', 'next', 'final')
RUNTIME_ORDER = historical.RUNTIME_ORDER
RUNTIME_NAMES = tuple(old.frozen.RUNTIME_NAMES)
LIBRARIES = historical.LIBRARIES
GC_POLICY = dict(historical.GC_POLICY)
QUALIFICATION = dict(source.QUALIFICATION, compilation_executed=True)
STATE_FIELDS = {'schema', 'owner_start', 'owner_pid', 'paths', 'preparation_pin',
    'source_manifest_sha256', 'build_claim_pin', 'env', 'report', 'order', 'issued_jobs',
    'next_stage', 'runtime_index', 'runtime_phase', 'stage_history', 'gc_qualification_pin',
    'gc_policy', 'copy_qualification_pin', 'installed_libraries_pin'}


def verify_source(expected, check):
    actual = historical.installed_pin(expected['path'], check, single_link=True) if 'identity' in expected else pin(expected['path'])
    need(exact(actual, expected), 'authorized source identity changed: '+expected['path'])
    check()


def verify_loaded_sources(receipt, check):
    """The preparation validator authenticates the exact complete source set."""
    sources = receipt['source_pins']
    need(type(sources) is dict and all(k == v['path'] for k, v in sources.items()), 'path-keyed source closure')
    for module in tuple(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if name and Path(name).is_absolute() and Path(name).suffix == '.py' and Path(name).is_relative_to(ROOT):
            path = str(Path(name).resolve())
            need(path in sources, 'loaded source outside preparation: '+path)
            verify_source(sources[path], check)


def validate_launch(request, receipt):
    expected = request['build_claim_pin']
    need(expected['path'] == str(C/'BUILD_LAUNCH.json.gz'), 'fixed current build claim required')
    launch = old.read_pin(expected)
    need(type(launch) is dict and set(launch) == {'schema', 'operation', 'owner_started', 'owner_pid',
        'preparation_pin', 'limits', 'paths', 'transport_started', 'environment',
        'source_closure_sha256'}, 'exact build claim fields')
    need(launch['schema'] == LAUNCH_SCHEMA and launch['operation'] == 'build'
        and launch['owner_started'] == request['owner_start']
        and type(launch['owner_pid']) is int and launch['owner_pid'] == os.getppid() and launch['owner_pid'] > 0
        and exact(launch['preparation_pin'], request['preparation_pin'])
        and exact(launch['limits'], receipt['limits']) and exact(launch['paths'], PATHS)
        and exact(launch['environment'], receipt['environment'])
        and launch['source_closure_sha256'] == receipt['source_closure_sha256']
        and launch['transport_started'] is False, 'claim owner, clock, limits or scope differs')
    return launch


def lineage(request, receipt, check):
    """Preparation authenticates the large old proofs; each worker checks pins.

    Do not repeatedly decompress the historical GC qualification or failed-build
    metadata archive. The exact small library manifest supplies the live inputs.
    """
    for key, path in (('gc_qualification_pin', historical.OLD_C/'GC_QUALIFICATION.json.gz'),
                      ('copy_qualification_pin', historical.C/'COPY_QUALIFICATION.json.gz')):
        need(exact(request[key], receipt[key]) and receipt[key]['path'] == str(path), 'fixed historical pin differs')
    expected = receipt['installed_libraries_pin']
    need(expected['path'] == str(historical.C/'INSTALLED_LIBRARIES.json.gz'), 'original installed manifest scope')
    installed = old.read_pin(expected)
    need(type(installed) is dict and set(installed) == {'schema', 'status', 'metadata_archive_pin', 'libraries'}
         and installed['schema'] == historical.LIBRARY_SCHEMA and installed['status'] == historical.LIBRARY_STATUS
         and type(installed['libraries']) is dict and set(installed['libraries']) == set(LIBRARIES), 'exact installed input closure')
    for name, row in installed['libraries'].items(): historical.check_library_input(name, row, check)
    return expected, installed


def prepare_state(request, receipt, gate, owner_pid):
    paths = {k: Path(v) for k, v in PATHS.items()}
    manifest, changed, _ = source.source_plan('first-forward-prefix-active-loop')
    need(source.sha_bytes(recipe.canonical(manifest)) == receipt['source_manifest_sha256'], 'authorized forward manifest differs')
    need(len(manifest['sources']) == 1487 and len({r['path'] for r in manifest['sources']}) == 1478,
         'complete forward source closure')
    graph = recipe.topology(manifest, changed, 'first-forward-prefix-active-loop')
    builder = io.export_source(paths['export'], manifest, changed, gate)
    base = old.frozen.load(builder, 'prefix_forward_active_exported_recipe_v1')
    base.fresh_output(paths['build'])
    io.checked_mkdir(gate, paths['build'], 'build')
    for name in ('logs', 'tmp', 'source', 'runtime', 'runtime/lib'):
        io.checked_mkdir(gate, paths['build']/name, 'build', parents=True, exist_ok=True)
    for row in manifest['sources']:
        destination = paths['build']/'source'/row['destination']
        io.checked_mkdir(gate, destination.parent, 'build_source', parents=True, exist_ok=True)
        data = (paths['export']/row['path']).read_bytes()
        need(len(data) == row['size_bytes'] and source.sha_bytes(data) == row['sha256'], 'staged source changed')
        io.checked_write(gate, destination, data, 'build_source')
    order = [str(paths['build']/'source'/p) for p in graph['overlay_order']]
    env = base.clean_environment(paths['build'])
    tools = receipt['tool_aliases']
    env['PATH'] = str(Path(tools['fc']).parent)+os.pathsep+env.get('PATH', '')
    need(str(base.executable('ar', env['PATH'])) == tools['ar'], 'archive tool lookup differs')
    report = dict(schema='SPOT_A1B2A3_SOURCE_BUILD_RESULT_V1', status='BUILDING',
        mode='first-forward-prefix-active-loop', protocol=source.protocol('first-forward-prefix-active-loop'),
        source_manifest=pin(paths['export']/'runtime/a1b2a3/source_manifest.json'),
        source_summary=manifest['summary'], builder=pin(builder), invocation=list(sys.argv),
        output=str(paths['build']), transport_executed=False, host_binding_changed=False,
        historical_binary_byte_identical_claim=False, no_new_cross_path_object_equivalence_claim=True,
        toolchain=old._toolchain(tools, env), compiler_runtime_libraries={}, runtime_files={})
    state = dict(schema=STATE_SCHEMA, owner_start=request['owner_start'], owner_pid=owner_pid,
        paths=dict(PATHS), preparation_pin=request['preparation_pin'],
        source_manifest_sha256=receipt['source_manifest_sha256'], build_claim_pin=request['build_claim_pin'],
        env=env, report=report, order=order, issued_jobs=[], next_stage='metadata',
        runtime_index=0, runtime_phase='dependencies', stage_history=[])
    return state, historical.metadata_jobs(tools, paths['build'])


def copy_installed_library(gate, name, row, target, check):
    """Historical qualified copying semantics, with the new exclusive target."""
    before = historical.check_library_input(name, row, check)
    source_path, target = io.clean_path(before['path']), io.clean_path(target)
    need(target == Path(PATHS['build'])/'runtime/lib'/name and not os.path.lexists(target), 'fresh current library output')
    gate.before_write(target, before['size_bytes'], 'build')
    digest = hashlib.sha256()
    with source_path.open('rb') as incoming:
        need(historical.identity(os.fstat(incoming.fileno())) == before['identity'], 'input open identity changed')
        with target.open('xb') as outgoing:
            opened = os.fstat(outgoing.fileno())
            need(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1, 'single-link new output required')
            count = 0
            for block in iter(lambda: incoming.read(128*1024), b''):
                count += len(block)
                need(count <= before['size_bytes'], 'input grew past reservation')
                outgoing.write(block); digest.update(block); check(); gate.checkpoint()
            outgoing.flush(); os.fsync(outgoing.fileno())
            need(historical.identity(os.fstat(incoming.fileno())) == before['identity'], 'input descriptor changed')
            need(count == before['size_bytes'] and digest.hexdigest() == before['sha256'], 'copied bytes differ')
    need(exact(historical.check_library_input(name, row, check), before), 'installed input changed during copy')
    current = target.stat()
    need(stat.S_ISREG(current.st_mode) and current.st_nlink == 1
         and (current.st_dev, current.st_ino) == (opened.st_dev, opened.st_ino), 'output identity changed')
    gate.before_write(target, 0, 'build'); target.chmod(0o755)
    after = historical.installed_pin(target, check, single_link=True)
    need(after['size_bytes'] == before['size_bytes'] and after['sha256'] == before['sha256']
         and after['identity'][:2] == [opened.st_dev, opened.st_ino], 'output replaced before publication')
    gate.checkpoint()
    return dict(name=name, source_pin=before, target_pin=after,
                locate_output=row['locate_output'], bytes_equal=True)


def libraries_state(state, receipt, completed, gate, installed):
    report = state['report']
    report.update(compiler_runtime_libraries={}, compiler_runtime_library_aliases={})
    for name in LIBRARIES:
        row = installed['libraries'][name]
        need(old.tool_output(completed['locate-'+name]).strip() == row['locate_output'], 'new locate result differs')
        result = copy_installed_library(gate, name, row, Path(PATHS['build'])/'runtime/lib'/name, gate.checkpoint)
        report['compiler_runtime_libraries'][name] = result['source_pin']
        report['compiler_runtime_library_aliases'][name] = result['locate_output']
    state['next_stage'] = 'next'
    return [historical.dependency_job(receipt['tool_aliases'], PATHS['build'], 0)]


def next_state(state, receipt, completed):
    index = state['runtime_index']
    need(type(index) is int and 0 <= index < 7, 'runtime cursor')
    path = Path(PATHS['build'])/'runtime'/RUNTIME_ORDER[index]
    if state['runtime_phase'] == 'dependencies':
        out = old.tool_output(completed['dependencies-'+path.name])
        jobs = recipe.closure_jobs(receipt['tool_aliases'], PATHS['build'], index, out)
        state['runtime_phase'] = 'verified'
        return jobs
    need(state['runtime_phase'] == 'verified' and 'verify-'+path.name in completed, 'completed runtime closure required')
    state['report']['runtime_files'][RUNTIME_ORDER[index]] = pin(path)
    state['runtime_index'] += 1
    state['runtime_phase'] = 'dependencies'
    if state['runtime_index'] == 7:
        state['next_stage'] = 'final'
        return []
    return [historical.dependency_job(receipt['tool_aliases'], PATHS['build'], state['runtime_index'])]


def expected_jobs(manifest, changed, tools, completed):
    graph = recipe.topology(manifest, changed, 'first-forward-prefix-active-loop')
    order = [str(Path(PATHS['build'])/'source'/p) for p in graph['overlay_order']]
    jobs = historical.metadata_jobs(tools, PATHS['build'])
    jobs += historical.compilation_jobs(manifest, tools, PATHS['build'], order, tools['python'])
    for index, name in enumerate(RUNTIME_ORDER):
        jobs.append(historical.dependency_job(tools, PATHS['build'], index))
        jobs.extend(recipe.closure_jobs(tools, PATHS['build'], index,
            old.tool_output(completed['dependencies-'+Path(name).name])))
    need(110 <= len(jobs) <= 117 and len({r['label'] for r in jobs}) == len(jobs), 'complete unique dynamic recipe')
    return jobs


def validate_candidate(directory, manifest=None, changed=None, proof=None, check=lambda: None):
    """Read permanent files only; a completed build tree is never required."""
    directory = io.clean_path(directory)
    candidate = old.decode((directory/'candidate_manifest.json').read_bytes())
    need(candidate.get('schema') == CANDIDATE_SCHEMA and candidate.get('status') == CANDIDATE_STATUS,
         'forward compiled candidate schema/status')
    need(exact(candidate['protocol'], source.protocol('first-forward-prefix-active-loop')) and
         exact(candidate['qualification'], QUALIFICATION), 'compile-only forward qualification')
    need(candidate['temporary_build_tree_required'] is False and
         candidate['build_report_temporary_paths_are_historical_only'] is True, 'persistent evidence required')
    inventory = candidate['inventory']
    actual = set()
    for path in directory.rglob('*'):
        info = path.lstat(); need(not stat.S_ISLNK(info.st_mode), 'linked candidate member')
        if stat.S_ISDIR(info.st_mode): continue
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'regular exclusive candidate member')
        actual.add(str(path.relative_to(directory)))
    need(actual == set(inventory)|{'candidate_manifest.json'} and set(RUNTIME_NAMES) <= set(inventory), 'complete candidate inventory')
    for name, expected in inventory.items():
        need(not Path(name).is_absolute() and '..' not in Path(name).parts, 'safe inventory name')
        need(pin(directory/name) == expected, 'candidate content changed'); check()
    for key, expected in candidate['provenance_pins'].items():
        need(key == expected['path'], 'source provenance path differs'); verify_source(expected, check)
    if manifest is None:
        manifest, changed, proof = source.source_plan('first-forward-prefix-active-loop')
    need((directory/'derived_manifest.json').read_bytes() == recipe.canonical(manifest), 'derived manifest differs')
    need(exact(candidate['source_derivation'], proof), 'forward inverse proof differs')
    for name, raw in changed.items():
        need((directory/'derived_sources'/Path(name).name).read_bytes() == raw, 'derived source differs')
    report = old.decode((directory/'build_report.json').read_bytes())
    need(report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False
         and report['mode'] == 'first-forward-prefix-active-loop' and exact(report['protocol'], candidate['protocol']), 'compile-only report')
    need(report['source_manifest']['sha256'] == source.sha_bytes(recipe.canonical(manifest)), 'built source identity')
    need(report['builder']['sha256'] == pin(old.frozen.BASE_BUILDER)['sha256'], 'base builder identity')
    need(set(report['runtime_files']) == set(RUNTIME_NAMES), 'seven runtime files required')
    for name, expected in report['runtime_files'].items():
        need(all(inventory[name][k] == expected[k] for k in ('size_bytes', 'sha256')), 'runtime copy differs')
    for row in report['commands']:
        need(row['returncode'] == row['raw_status'] == 0 and row['exit_status_observed'] is True
             and row['timed_out'] is False and row['error'] is None and row['cleanup']['cleanup_complete'], 'failed native record')
        saved = inventory['logs/'+Path(row['log']['path']).name]
        need(all(saved[k] == row['log'][k] for k in ('size_bytes', 'sha256')), 'retained native log differs')
    return candidate


def stage(state, receipt, manifest, changed, proof, gate):
    build, destination = Path(PATHS['build']), Path(PATHS['candidate'])
    need(not os.path.lexists(destination), 'fresh permanent candidate required')
    report = state['report']
    io.checked_mkdir(gate, destination, 'candidate')
    for name, expected in report['runtime_files'].items():
        original, target = build/'runtime'/name, destination/name
        need(pin(original) == expected, 'runtime changed after signing')
        io.checked_mkdir(gate, target.parent, 'candidate', parents=True, exist_ok=True)
        io.checked_copy(gate, original, target, 'candidate')
        gate.before_write(target, 0, 'candidate'); target.chmod(0o755)
    io.checked_write(gate, destination/'build_report.json', recipe.canonical(report), 'candidate')
    io.checked_write(gate, destination/'derived_manifest.json', recipe.canonical(manifest), 'candidate_source')
    need(len({Path(n).name for n in changed}) == len(changed), 'derived basename collision')
    for name, raw in changed.items():
        target = destination/'derived_sources'/Path(name).name
        io.checked_mkdir(gate, target.parent, 'candidate', exist_ok=True)
        io.checked_write(gate, target, raw, 'candidate_source')
    for row in report['commands']:
        original = Path(row['log']['path']); need(pin(original) == row['log'], 'native log changed')
        target = destination/'logs'/original.name
        io.checked_mkdir(gate, target.parent, 'candidate', exist_ok=True)
        need(not os.path.lexists(target), 'duplicate retained log')
        io.checked_copy(gate, original, target, 'candidate')
    inventory = {str(p.relative_to(destination)): pin(p) for p in sorted(destination.rglob('*')) if p.is_file()}
    candidate = dict(schema=CANDIDATE_SCHEMA, status=CANDIDATE_STATUS,
        protocol=source.protocol('first-forward-prefix-active-loop'), qualification=QUALIFICATION,
        inventory=inventory, source_derivation=proof, provenance_pins=receipt['source_pins'],
        build_report_temporary_paths_are_historical_only=True, temporary_build_tree_required=False)
    io.checked_write(gate, destination/'candidate_manifest.json', recipe.canonical(candidate), 'candidate')
    validate_candidate(destination, manifest, changed, proof, gate.checkpoint)
    return pin(destination/'candidate_manifest.json')


def finalize_state(state, receipt, rows, gate, installed):
    need(state['runtime_index'] == 7 and set(state['report']['runtime_files']) == set(RUNTIME_NAMES), 'complete signed runtime')
    manifest, changed, proof = source.source_plan('first-forward-prefix-active-loop')
    need(source.sha_bytes(recipe.canonical(manifest)) == receipt['source_manifest_sha256'], 'source drift after compilation')
    completed = old.validate_completed(rows, state)
    need(exact(state['issued_jobs'], expected_jobs(manifest, changed, receipt['tool_aliases'], completed)), 'full dynamic recipe differs')
    old.frozen.legacy().base().check_sources(Path(PATHS['export']), Path(PATHS['export'])/'runtime/a1b2a3/source_manifest.json')
    for expected in receipt['source_pins'].values(): verify_source(expected, gate.checkpoint)
    for role, expected in receipt['tool_pins'].items():
        need(exact(io.tool_pin(receipt['tool_aliases'][role]), expected), 'authorized tool drift')
    historical.recheck_library_inputs(state, installed, gate.checkpoint)
    for expected in state['report']['runtime_files'].values(): need(pin(expected['path']) == expected, 'signed runtime drift')
    for expected in state['report']['toolchain'].values():
        if type(expected) is dict and {'path', 'size_bytes', 'sha256'} <= set(expected):
            path = Path(expected.get('resolved_path', expected['path']))
            observed = old.frozen.legacy().base().pin(path)
            need(all(observed[k] == expected[k] for k in ('size_bytes', 'sha256')), 'compiler component drift')
    state['report'].update(status='PASS_SOURCE_BUILD_NO_TRANSPORT', commands=rows,
        elapsed_seconds=round(time.monotonic()-state['owner_start'], 4))
    io.checked_write(gate, Path(PATHS['build'])/'build_report.json', recipe.canonical(state['report']), 'build')
    candidate = stage(state, receipt, manifest, changed, proof, gate)
    state['next_stage'] = None
    return candidate


def validate_state(state, request, receipt, launch, installed_pin):
    need(type(state) is dict and set(state) == STATE_FIELDS and state['schema'] == STATE_SCHEMA
         and state['next_stage'] == request['stage'] and state['owner_start'] == request['owner_start']
         and state['owner_pid'] == launch['owner_pid'] and exact(state['paths'], PATHS)
         and state['source_manifest_sha256'] == receipt['source_manifest_sha256'], 'state scope/phase/identity differs')
    for key in ('preparation_pin', 'build_claim_pin', 'gc_qualification_pin', 'copy_qualification_pin'):
        need(exact(state[key], request[key]), 'state lineage differs: '+key)
    need(exact(state['installed_libraries_pin'], installed_pin) and exact(state['gc_policy'], GC_POLICY), 'state library/GC lineage')
    for key in ('gc_qualification_pin', 'copy_qualification_pin', 'installed_libraries_pin', 'gc_policy'):
        need(exact(state['report'].get(key), state[key]), 'report lineage differs')
    need(type(state['issued_jobs']) is list and type(state['stage_history']) is list
         and all(state['env'].get(k) == '1' for k in old.frozen.legacy().base().THREADS)
         and state['env'].get('TMPDIR') == str(Path(PATHS['build'])/'tmp'), 'single-thread owned environment')


def run_worker(request, request_pin, *, validate_receipt=None):
    need(type(request) is dict and set(request) == REQUEST_FIELDS and request['schema'] == REQUEST_SCHEMA
         and request['stage'] in STAGES, 'exact forward request')
    started = request['owner_start']
    need(type(started) in (int, float) and started <= time.monotonic() < started+300, 'original 300s owner clock')
    need(exact(request['paths'], PATHS) and request['preparation_pin']['path'] == str(C/'PREPARATION_BUILD.json.gz'), 'fixed forward paths')
    receipt = old.read_pin(request['preparation_pin'])
    need(receipt.get('schema') == 'SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_V1'
         and receipt.get('operation') == 'build' and exact(receipt['paths'], PATHS),
         'formal active forward build preparation')
    need(type(receipt.get('source_envelopes')) is dict
         and set(receipt['source_envelopes']) == set(PATHS), 'four worker source envelopes required')
    launch = validate_launch(request, receipt)
    need(exact(request['tools'], dict(aliases=receipt['tool_aliases'], pins=receipt['tool_pins'])), 'tool authorization differs')
    gate = old.WriteGate(receipt, started)
    if validate_receipt is None:
        import a1b2a3_active_build_preparation as preparation
        validate_receipt = preparation.validate_preparation_evidence
    validate_receipt(receipt, gate.checkpoint)
    installed_pin, installed = lineage(request, receipt, gate.checkpoint)
    verify_loaded_sources(receipt, gate.checkpoint)
    for key in ('bundle_path', 'state_path'):
        output = io.clean_path(request[key])
        need(output.parent == C and output.suffix == '.gz' and not os.path.lexists(output), 'exclusive current control publication')
    need(request['bundle_path'] != request['state_path'], 'distinct state and bundle files')
    need(Path(request_pin['path']).parent == C and exact(old.read_pin(request_pin), request), 'exact owner request receipt')
    need(Path(request['completed_commands_pin']['path']).parent == C, 'current completed-command evidence')
    rows = old.read_pin(request['completed_commands_pin']); candidate = None
    if request['stage'] == 'prepare':
        need(request['state_pin'] is None and rows == [], 'fresh build requires empty state and commands')
        state, jobs = prepare_state(request, receipt, gate, launch['owner_pid'])
        lineage_fields = dict(gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY),
            copy_qualification_pin=request['copy_qualification_pin'], installed_libraries_pin=installed_pin)
        state.update(lineage_fields); state['report'].update(lineage_fields)
    else:
        need(Path(request['state_pin']['path']).parent == C, 'current worker state required')
        state = old.read_pin(request['state_pin'])
        validate_state(state, request, receipt, launch, installed_pin)
        completed = old.validate_completed(rows, state)
        need(all(row['owner_pid'] == launch['owner_pid'] for row in rows), 'native command owner differs')
        if request['stage'] == 'metadata':
            jobs = [historical.qualified_job(row) for row in old.metadata_state(state, receipt, completed)]
        elif request['stage'] == 'libraries':
            jobs = libraries_state(state, receipt, completed, gate, installed)
        elif request['stage'] == 'next':
            jobs = next_state(state, receipt, completed)
        else:
            candidate = finalize_state(state, receipt, rows, gate, installed); jobs = []
    state['issued_jobs'].extend(jobs)
    need(len({row['label'] for row in state['issued_jobs']}) == len(state['issued_jobs']), 'duplicate job issuance')
    state['stage_history'].append(dict(stage=request['stage'], request_pin=request_pin,
        completed_commands_pin=request['completed_commands_pin'], previous_state_pin=request['state_pin']))
    state_pin = old._write_json(gate, Path(request['state_path']), state)
    bundle = dict(schema=BUNDLE_SCHEMA, status=STATUS, request_pin=request_pin, owner_start=started,
        stage=request['stage'], source_manifest_sha256=state['source_manifest_sha256'], gc_policy=dict(GC_POLICY),
        gc_qualification_pin=request['gc_qualification_pin'], copy_qualification_pin=request['copy_qualification_pin'],
        installed_libraries_pin=installed_pin, jobs=jobs, env=state['env'], next_stage=state['next_stage'], state_pin=state_pin)
    if candidate is not None: bundle['candidate_manifest_pin'] = candidate
    bundle_pin = old._write_json(gate, Path(request['bundle_path']), bundle)
    gate.checkpoint()
    return dict(status=STATUS, stage=request['stage'], bundle_pin=bundle_pin, next_stage=state['next_stage'],
        gc_qualification_pin=request['gc_qualification_pin'], copy_qualification_pin=request['copy_qualification_pin'],
        installed_libraries_pin=installed_pin, gc_policy=dict(GC_POLICY), transport_executed=False, initialization_executed=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--request-pin', required=True)
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'worker Python -B -s -S required')
    sys.addaudithook(old.deny_child_processes)
    request_pin = old.decode(args.request_pin.encode())
    print(json.dumps(run_worker(old.read_pin(request_pin), request_pin), sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == '__main__': raise SystemExit(main())
