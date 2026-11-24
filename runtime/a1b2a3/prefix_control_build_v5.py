#!/usr/bin/env python3
"""Childless installed-library packaging fix; frozen 103 sources stay unchanged.

The 117 native jobs remain the qualified V4 recipe. Only installed-library
copying permits pinned package-manager hardlinks; all generated outputs remain
exclusive single-link files. This module cannot launch native commands.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import stat
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT/'validation/axial_material')]
import prefix_control_build_v4 as gc_worker
frozen_worker = gc_worker.frozen_worker

previous = frozen_worker.previous
frozen = frozen_worker.frozen
need, pin, exact = frozen_worker.need, frozen_worker.pin, frozen_worker.exact
REQUEST_SCHEMA = 'SPOT_PREFIX_BUILD_WORKER_REQUEST_V5'
BUNDLE_SCHEMA = 'SPOT_PREFIX_BUILD_JOB_BUNDLE_V5'
STATE_SCHEMA = 'SPOT_PREFIX_BUILD_WORKER_STATE_V5'
QUALIFICATION_SCHEMA = 'SPOT_PREFIX_GC_QUALIFICATION_V1'
QUALIFICATION_STATUS = 'PASS_GC5_OBJECT_EQUIVALENCE_NO_TRANSPORT'
COPY_SCHEMA = 'SPOT_PREFIX_INSTALLED_COPY_QUALIFICATION_V1'
COPY_STATUS = 'PASS_INSTALLED_COPY_QUALIFIED_NO_NATIVE'
LIBRARY_SCHEMA = 'SPOT_PREFIX_INSTALLED_LIBRARIES_V1'
LIBRARY_STATUS = 'PASS_INSTALLED_LIBRARY_IDENTITIES'
STATUS = frozen_worker.STATUS
LIBRARIES = frozen_worker.LIBRARIES
RUNTIME_ORDER = frozen_worker.RUNTIME_ORDER
OLD_C = ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-gc'
C = OLD_C/'packaging'
PATHS = dict(export='/private/tmp/a1b2a3-prefix-export-20261029-10',
    build='/private/tmp/a1b2a3-prefix-build-20261029-10',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-installed-copy'), control=str(OLD_C))
GC_POLICY = dict(ggc_min_expand=5, ggc_min_heapsize=4096)
BASELINE_POLICY = dict(ggc_min_expand=0, ggc_min_heapsize=1024)
BASELINE_GC = ('--param=ggc-min-expand=0', '--param=ggc-min-heapsize=1024')
QUALIFIED_GC = ('--param=ggc-min-expand=5', '--param=ggc-min-heapsize=4096')
JOB_FIELDS = {'label', 'argv', 'original_recipe_argv', 'cwd', 'timeout_seconds'}
REQUEST_FIELDS = {'schema', 'stage', 'owner_start', 'paths', 'tools', 'preparation_pin',
    'build_claim_pin', 'gc_qualification_pin', 'copy_qualification_pin', 'completed_commands_pin', 'state_pin', 'bundle_path', 'state_path'}


require_policy = gc_worker.require_policy
gc5_argv = gc_worker.gc5_argv
qualified_job = gc_worker.qualified_job
metadata_jobs = gc_worker.metadata_jobs
compilation_jobs = gc_worker.compilation_jobs
dependency_job = gc_worker.dependency_job
closure_jobs = gc_worker.closure_jobs


def validate_qualification(request, receipt, check, validator=None):
    expected = receipt.get('gc_qualification_pin')
    need(type(expected) is dict and expected.get('path') == str(OLD_C/'GC_QUALIFICATION.json.gz')
         and exact(request.get('gc_qualification_pin'), expected), 'same fixed preparation GC qualification required')
    report = frozen_worker.read_pin(expected)
    need(report.get('schema') == QUALIFICATION_SCHEMA and report.get('status') == QUALIFICATION_STATUS,
         'actual successful paired GC qualification required')
    require_policy(report.get('gc_policy'))
    need(exact(report.get('baseline_gc_policy'), BASELINE_POLICY), 'fixed GC0 baseline required')
    need(report.get('scope') == str(OLD_C), 'GC qualification belongs to a different candidate scope')
    check()
    # The resource validator checks actual paired command/tool receipts,
    # objects, identities, shared probe clock and complete resource gates.
    if validator is not None:
        validator(report, check)
    check()
    return report


def _verify_loaded_sources(receipt, check):
    sources = receipt['source_pins']
    need(type(sources) is dict and len(sources) == 111, 'complete frozen103 plus eight new sources required')
    authorized = {row['path']: row for row in sources.values()}
    for module in tuple(sys.modules.values()):
        value = getattr(module, '__file__', None)
        if value and Path(value).suffix == '.py' and Path(value).is_absolute() and Path(value).is_relative_to(ROOT):
            path = str(Path(value).resolve())
            need(path in authorized, 'loaded worker source is outside authorized closure: '+path)
            expected = authorized[path]
            need(pin(path) == {key: expected[key] for key in ('path', 'size_bytes', 'sha256')},
                 'loaded worker source changed: '+path)
            check()


def identity(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns]


def installed_pin(value, check=lambda:None, *, single_link=False):
    """Pin a canonical installed input without treating hardlinks as outputs."""
    path = previous.clean_path(value)
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink >= 1
         and (not single_link or before.st_nlink == 1), 'ordinary authorized library file required')
    digest = hashlib.sha256()
    check()
    with path.open('rb') as stream:
        need(identity(os.fstat(stream.fileno())) == identity(before), 'library open identity changed')
        for block in iter(lambda:stream.read(128*1024), b''):
            digest.update(block)
            check()
        need(identity(os.fstat(stream.fileno())) == identity(before), 'library descriptor changed during hashing')
    need(identity(path.stat()) == identity(before), 'library path changed during hashing')
    return dict(path=str(path), size_bytes=before.st_size, sha256=digest.hexdigest(), identity=identity(before))


def check_library_input(name, row, check=lambda:None):
    need(name in LIBRARIES and type(row) is dict
         and set(row) == {'locate_output', 'source_pin', 'locate_log_pin'}, 'fixed installed-library role required')
    expected = row['source_pin']
    need(type(expected) is dict and set(expected) == {'path','size_bytes','sha256','identity'}
         and type(expected['identity']) is list and len(expected['identity']) == 7,
         'complete installed-library identity required')
    alias = row['locate_output']
    need(type(alias) is str and '\n' not in alias and '\x00' not in alias and Path(alias).is_absolute(),
         'literal absolute compiler locate result required')
    resolved = Path(alias).resolve(strict=True)
    need(str(resolved) == expected['path'] and resolved.name == name, 'installed-library alias/role changed')
    actual = installed_pin(resolved, check)
    need(exact(actual, expected), 'authorized installed-library identity or bytes changed')
    need(str(Path(alias).resolve(strict=True)) == expected['path'], 'installed-library alias changed during read')
    return actual


def read_installed_manifest(expected, check=lambda:None):
    need(type(expected) is dict and expected.get('path') == str(C/'INSTALLED_LIBRARIES.json.gz'),
         'fixed installed-library manifest required')
    manifest = frozen_worker.read_pin(expected)
    need(type(manifest) is dict and set(manifest) == {'schema','status','metadata_archive_pin','libraries'}
         and manifest['schema'] == LIBRARY_SCHEMA and manifest['status'] == LIBRARY_STATUS,
         'exact installed-library manifest required')
    libraries = manifest['libraries']
    need(type(libraries) is dict and set(libraries) == set(LIBRARIES), 'complete fixed three-library input required')
    archived = manifest['metadata_archive_pin']
    need(type(archived) is dict and archived.get('path') == str(OLD_C/'FAILED_BUILD_METADATA.json.gz'),
         'fixed retained complete-build metadata archive required')
    archive = frozen_worker.read_pin(archived)
    need(archive.get('schema') == 'SPOT_PREFIX_GC_METADATA_ARCHIVE_V1'
         and type(archive.get('files')) is dict, 'retained complete-build metadata files required')
    for name in LIBRARIES:
        row = libraries[name]
        check_library_input(name, row, check)
        log = row['locate_log_pin']
        need(type(log) is dict and set(log) == {'path','size_bytes','sha256'}
             and log['path'] == '/private/tmp/a1b2a3-prefix-build-20261029-09/logs/locate-'+name+'.log'
             and type(log['size_bytes']) is int and 0 < log['size_bytes'] < 16384,
             'exact historical locate log descriptor required')
        entry = archive['files'].get(log['path'])
        need(type(entry) is dict and exact({key:entry['pin'][key] for key in log},log),
             'unique original locate log must be retained in metadata')
        data = base64.b64decode(entry['content_base64'], validate=True)
        need(len(data) == log['size_bytes'] and hashlib.sha256(data).hexdigest() == log['sha256']
             and data.decode().strip() == row['locate_output'], 'archived locate result changed')
        check()
    return manifest


def validate_copy_lineage(request, receipt, check):
    expected = receipt.get('copy_qualification_pin')
    need(type(expected) is dict and expected.get('path') == str(C/'COPY_QUALIFICATION.json.gz')
         and exact(request.get('copy_qualification_pin'), expected), 'same fixed copy qualification required')
    qualification = frozen_worker.read_pin(expected)
    need(qualification.get('schema') == COPY_SCHEMA and qualification.get('status') == COPY_STATUS,
         'actual successful installed-library copy qualification required')
    manifest_pin = qualification.get('manifest_pin')
    return manifest_pin, read_installed_manifest(manifest_pin, check)


def validate_launch(request, receipt):
    expected = request['build_claim_pin']
    need(expected['path'] == str(C/'BUILD_LAUNCH.json.gz'), 'same packaging build launch required')
    launch = frozen_worker.read_pin(expected)
    need(type(launch) is dict and set(launch) == {'schema','operation','owner_started','owner_pid',
         'preparation_pin','limits','paths','transport_started'}
         and launch['schema'] == 'SPOT_PREFIX_PACKAGING_BUILD_LAUNCH_V1' and launch['operation'] == 'build'
         and launch['owner_started'] == request['owner_start'] and type(launch['owner_pid']) is int
         and launch['owner_pid'] == os.getppid() and launch['owner_pid'] > 0
         and exact(launch['preparation_pin'], request['preparation_pin'])
         and exact(launch['limits'], receipt['limits']) and exact(launch['paths'], PATHS)
         and launch['transport_started'] is False, 'packaging build launch owner/scope/clock differs')
    return launch


def copy_installed_library(gate, name, row, target, check=lambda:None, *, created=None):
    """Copy only a fully pinned installed input into a fresh single-link output."""
    before = check_library_input(name, row, check)
    source = previous.clean_path(before['path'])
    target = previous.clean_path(target)
    build = Path(PATHS['build'])
    need(target in (build/'runtime/lib'/name, build/'copy-check'/name)
         and not os.path.lexists(target), 'exclusive fixed library output required')
    gate.before_write(target, before['size_bytes'], 'build')
    digest = hashlib.sha256()
    with source.open('rb') as incoming:
        need(identity(os.fstat(incoming.fileno())) == before['identity'], 'copy source open identity changed')
        with target.open('xb') as outgoing:
            opened = os.fstat(outgoing.fileno())
            need(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1, 'fresh single-link destination required')
            if created is not None:
                created.append(dict(path=str(target), device=opened.st_dev, inode=opened.st_ino))
            count = 0
            for block in iter(lambda:incoming.read(128*1024), b''):
                count += len(block)
                need(count <= before['size_bytes'], 'copy source grew beyond reserved size')
                outgoing.write(block)
                digest.update(block)
                check(); gate.checkpoint()
            outgoing.flush(); os.fsync(outgoing.fileno())
            need(identity(os.fstat(incoming.fileno())) == before['identity'], 'copy source descriptor changed')
            need(count == before['size_bytes'] and digest.hexdigest() == before['sha256'], 'copied library bytes differ')
    need(exact(check_library_input(name,row,check), before), 'installed input changed during copy')
    final = target.stat()
    need(stat.S_ISREG(final.st_mode) and final.st_nlink == 1
         and (final.st_dev,final.st_ino) == (opened.st_dev,opened.st_ino), 'copy destination identity changed')
    gate.before_write(target, 0, 'build')
    target.chmod(0o755)
    observed = installed_pin(target, check, single_link=True)
    need(observed['size_bytes'] == before['size_bytes'] and observed['sha256'] == before['sha256'],
         'installed output bytes differ')
    need(observed['identity'][:2] == [opened.st_dev,opened.st_ino], 'copy destination replaced before publication')
    gate.checkpoint()
    return dict(name=name, source_pin=before, target_pin=observed,
                locate_output=row['locate_output'], bytes_equal=True)


def libraries_state(state, receipt, completed, gate, manifest):
    libraries = manifest['libraries']
    state['report']['compiler_runtime_libraries'] = {}
    state['report']['compiler_runtime_library_aliases'] = {}
    for name in LIBRARIES:
        row = libraries[name]
        need(frozen_worker.tool_output(completed['locate-'+name]).strip() == row['locate_output'],
             'new compiler locate result differs from qualified installed input')
        result = copy_installed_library(gate,name,row,Path(PATHS['build'])/'runtime/lib'/name,gate.checkpoint)
        state['report']['compiler_runtime_libraries'][name] = result['source_pin']
        state['report']['compiler_runtime_library_aliases'][name] = result['locate_output']
    state['next_stage'] = 'next'
    return [frozen_worker.dependency_job(receipt['tool_aliases'], state['paths']['build'], 0)]


def recheck_library_inputs(state, manifest, check):
    report = state['report']
    need(set(report['compiler_runtime_libraries']) == set(LIBRARIES)
         and set(report['compiler_runtime_library_aliases']) == set(LIBRARIES), 'complete installed input closure required')
    for name in LIBRARIES:
        row = manifest['libraries'][name]
        need(exact(check_library_input(name,row,check), report['compiler_runtime_libraries'][name])
             and row['locate_output'] == report['compiler_runtime_library_aliases'][name],
             'installed library input changed before final staging')


def run_copy_check(manifest_pin, gate, check=lambda:None):
    """Caller supplies its complete resource gate; this function launches nothing.

    It creates only the absent build/copy-check tree and removes only the exact
    files/directories it created. Failure reports retain original errors and
    cleanup facts. The caller must persist and actually close the report.
    """
    started = time.monotonic()
    need(type(gate.started) in (int,float) and gate.started <= started < gate.started+300
         and {key:str(value) for key,value in gate.paths.items()} == PATHS,
         'current complete owner gate and exact paths required')
    for method in ('before_write','checkpoint'):
        need(callable(getattr(gate,method,None)), 'complete caller write gate required')
    build = previous.clean_path(PATHS['build']); directory = build/'copy-check'
    need(not os.path.lexists(build), 'copy check requires a fresh absent build role')
    made = []; directories = []; copies = []; failure = None; cleanup_error = None
    cleanup = dict(created_build_root=False,created_copy_directory=False,targets_removed=[],
        copy_directory_removed=False,build_root_removed=False,complete=False)
    try:
        manifest = read_installed_manifest(manifest_pin,check)
        for path,key in ((build,'created_build_root'),(directory,'created_copy_directory')):
            gate.before_write(path,0,'build');path.mkdir()
            info=path.stat();directories.append((path,info.st_dev,info.st_ino))
            cleanup[key]=True;check();gate.checkpoint()
        for name in LIBRARIES:
            copies.append(copy_installed_library(gate,name,manifest['libraries'][name],directory/name,check,created=made))
        for name in LIBRARIES:check_library_input(name,manifest['libraries'][name],check)
    except BaseException as error:
        failure = dict(type=type(error).__name__,message=str(error))
    finally:
        try:
            for item in made:
                check();target=previous.clean_path(item['path']);info=target.stat()
                need(stat.S_ISREG(info.st_mode) and info.st_nlink==1
                     and (info.st_dev,info.st_ino)==(item['device'],item['inode']), 'created copy identity changed before cleanup')
                target.unlink();cleanup['targets_removed'].append(str(target))
            for path,device,inode in reversed(directories):
                check();previous.clean_path(path);info=path.stat()
                need(stat.S_ISDIR(info.st_mode) and (info.st_dev,info.st_ino)==(device,inode),
                     'created copy directory identity changed before cleanup')
                path.rmdir()
                cleanup['copy_directory_removed' if path==directory else 'build_root_removed']=True
            cleanup['complete'] = not os.path.lexists(build)
            gate.checkpoint();check()
        except BaseException as error:
            cleanup_error=dict(type=type(error).__name__,message=str(error))
            failure=failure or cleanup_error
    finished=time.monotonic()
    success=failure is None and len(copies)==3 and cleanup['complete']
    return dict(schema='SPOT_PREFIX_INSTALLED_COPY_CHECK_V1',
        status='PASS_INSTALLED_COPY_CHECK_NO_NATIVE' if success else 'FAIL_INSTALLED_COPY_CHECK_RETAINED',
        manifest_pin=manifest_pin,copies=copies,cleanup=cleanup,cleanup_error=cleanup_error,
        owner_started=gate.started,started_monotonic=started,finished_monotonic=finished,
        elapsed_seconds=finished-gate.started,native_commands_executed=0,transport_started=False,failure=failure)


def run_worker(request, request_pin, *, validate_receipt=None, validate_gc=None):
    need(type(request) is dict and set(request) == REQUEST_FIELDS and request.get('schema') == REQUEST_SCHEMA
         and request.get('stage') in ('prepare', 'metadata', 'libraries', 'next', 'final'), 'exact V5 worker request required')
    started = request['owner_start']
    need(type(started) in (int, float) and started <= time.monotonic() < started+300, 'original complete-build owner clock required')
    need(exact(request['paths'], PATHS), 'fixed GC-qualified candidate paths required')
    receipt = frozen_worker.read_pin(request['preparation_pin'])
    need(request['preparation_pin']['path'] == str(C/'PREPARATION_BUILD.json.gz')
         and receipt.get('operation') == 'build', 'fixed formal build preparation required')
    need(exact(receipt['paths'], PATHS), 'worker differs from qualified preparation scope')
    launch = validate_launch(request, receipt)
    need(type(launch) is dict and set(launch) == {'schema', 'operation', 'owner_started', 'owner_pid',
         'preparation_pin', 'limits', 'paths', 'transport_started'}
         and launch.get('operation') == 'build', 'exact formal build launch fields required')
    need(exact(request['tools'], dict(aliases=receipt['tool_aliases'], pins=receipt['tool_pins'])),
         'worker tool authorization differs')
    gate = frozen_worker.WriteGate(receipt, started)
    if validate_receipt is None:
        import a1b2a3_prefix_packaging_resources as resources
        # This immutable-evidence validator already delegates the complete
        # paired-evidence qualification to its independent binding owner.
        validate_receipt = resources.validate_preparation_evidence
    validate_receipt(receipt, gate.checkpoint)
    validate_qualification(request, receipt, gate.checkpoint, validate_gc)
    manifest_pin, manifest = validate_copy_lineage(request, receipt, gate.checkpoint)
    _verify_loaded_sources(receipt, gate.checkpoint)
    for key in ('bundle_path', 'state_path'):
        output = previous.clean_path(request[key])
        need(output.parent == C and not output.exists(), 'exclusive current control publication required')
    rows = frozen_worker.read_pin(request['completed_commands_pin'])
    candidate = None
    if request['stage'] == 'prepare':
        need(request['state_pin'] is None and rows == [], 'fresh qualified worker preparation required')
        state, jobs = frozen_worker.prepare_state(request, receipt, gate)
        state.update(schema=STATE_SCHEMA, gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY),
            copy_qualification_pin=request['copy_qualification_pin'], installed_libraries_pin=manifest_pin)
        state['report'].update(gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY),
            copy_qualification_pin=request['copy_qualification_pin'], installed_libraries_pin=manifest_pin)
    else:
        state = frozen_worker.read_pin(request['state_pin'])
        need(state.get('schema') == STATE_SCHEMA and state['next_stage'] == request['stage']
             and state['owner_start'] == started and exact(state['paths'], PATHS)
             and exact(state['preparation_pin'], request['preparation_pin'])
             and exact(state['build_claim_pin'], request['build_claim_pin'])
             and exact(state['gc_qualification_pin'], request['gc_qualification_pin'])
             and exact(state['copy_qualification_pin'], request['copy_qualification_pin'])
             and exact(state['installed_libraries_pin'], manifest_pin), 'qualified worker state scope/phase differs')
        require_policy(state.get('gc_policy'))
        need(exact(state['report'].get('gc_qualification_pin'), request['gc_qualification_pin'])
             and exact(state['report'].get('gc_policy'), GC_POLICY)
             and exact(state['report'].get('copy_qualification_pin'), request['copy_qualification_pin'])
             and exact(state['report'].get('installed_libraries_pin'), manifest_pin), 'qualified build-report lineage differs')
        completed = frozen_worker.validate_completed(rows, state)
        need(all(row['owner_pid'] == launch['owner_pid'] for row in rows), 'commands belong to a different complete-build owner')
        if request['stage'] == 'metadata':
            jobs = frozen_worker.metadata_state(state, receipt, completed)
        elif request['stage'] == 'libraries':
            jobs = libraries_state(state, receipt, completed, gate, manifest)
        elif request['stage'] == 'next':
            jobs = frozen_worker.next_state(state, receipt, completed, gate)
        else:
            recheck_library_inputs(state, manifest, gate.checkpoint)
            candidate = frozen_worker.finalize_state(state, receipt, rows, gate)
            jobs = []
    jobs = [qualified_job(row) for row in jobs]
    state['issued_jobs'].extend(jobs)
    need(len({row['label'] for row in state['issued_jobs']}) == len(state['issued_jobs']), 'duplicate qualified job')
    state['stage_history'].append(dict(stage=request['stage'], request_pin=request_pin,
        completed_commands_pin=request['completed_commands_pin'], previous_state_pin=request['state_pin']))
    state_pin = frozen_worker._write_json(gate, Path(request['state_path']), state)
    bundle = dict(schema=BUNDLE_SCHEMA, status=STATUS, request_pin=request_pin, owner_start=started,
        stage=request['stage'], source_manifest_sha256=state['source_manifest_sha256'],
        gc_policy=dict(GC_POLICY), gc_qualification_pin=request['gc_qualification_pin'],
        copy_qualification_pin=request['copy_qualification_pin'], installed_libraries_pin=manifest_pin,
        jobs=jobs, env=state['env'], next_stage=state['next_stage'], state_pin=state_pin)
    if candidate is not None:
        bundle['candidate_manifest_pin'] = candidate
    bundle_pin = frozen_worker._write_json(gate, Path(request['bundle_path']), bundle)
    gate.checkpoint()
    return dict(status=STATUS, stage=request['stage'], bundle_pin=bundle_pin, next_stage=state['next_stage'],
                gc_qualification_pin=request['gc_qualification_pin'], gc_policy=dict(GC_POLICY),
                copy_qualification_pin=request['copy_qualification_pin'], installed_libraries_pin=manifest_pin,
                transport_executed=False, initialization_executed=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--request-pin', required=True)
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'worker Python -B -s -S required')
    sys.addaudithook(frozen_worker.deny_child_processes)
    request_pin = frozen_worker.decode(args.request_pin.encode())
    request = frozen_worker.read_pin(request_pin)
    print(json.dumps(run_worker(request, request_pin), sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
