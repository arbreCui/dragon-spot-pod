#!/usr/bin/env python3
"""Serial, childless preparation workers for the low-residency build owner.

This module is never imported by the supervising process. It emits the frozen
recipe's tool jobs, consumes their independently reaped receipts, and exits
before the supervisor starts a compiler. No generated executable is run.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT/'validation/axial_material')]
import prefix_control_build_v2 as previous

frozen = previous.frozen
need, pin = frozen.need, frozen.pin
REQUEST_SCHEMA = 'SPOT_PREFIX_BUILD_WORKER_REQUEST_V3'
BUNDLE_SCHEMA = 'SPOT_PREFIX_BUILD_JOB_BUNDLE_V3'
STATE_SCHEMA = 'SPOT_PREFIX_BUILD_WORKER_STATE_V3'
STATUS = 'PASS_PREFIX_BUILD_WORKER'
LIBRARIES = ('libgfortran.5.dylib', 'libquadmath.0.dylib', 'libgcc_s.1.1.dylib')
LINKER_NAMES = ('libgfortran.dylib', 'libquadmath.dylib', 'libgcc_s.1.1.dylib')
RUNTIME_ORDER = tuple('lib/'+name for name in LIBRARIES) + (
    'Dragon', 'white_tracking', 'make_route_contract', 'white_fixture')
MAX_EVIDENCE = 16*2**20
CONTROL_TERMINAL_RESERVE = 128*1024


def exact(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(',', ':')).encode()


def decode(data):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate evidence key')
            result[key] = value
        return result
    need(len(data) < MAX_EVIDENCE, 'bounded worker evidence required')
    return json.loads(data, object_pairs_hook=pairs,
        parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))


def read_pin(expected):
    need(type(expected) is dict and set(expected) >= {'path', 'size_bytes', 'sha256'}, 'file pin required')
    path = previous.clean_path(expected['path'])
    actual = pin(path)
    need(exact(actual, {key: expected[key] for key in actual}), 'worker input pin changed')
    data = path.read_bytes()
    need(len(data) < MAX_EVIDENCE, 'bounded worker input required')
    if path.suffix == '.gz':
        # Bound expanded input before parsing, including adversarial compressed input.
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data = stream.read(MAX_EVIDENCE)
    value = decode(data)
    need(pin(path) == actual, 'worker input changed while reading')
    return value


def deny_child_processes(event, args):
    if event in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty',
                 'os.posix_spawn', 'os.posix_spawnp', 'pty.spawn') or event.startswith('os.exec'):
        raise RuntimeError('build worker cannot create or replace a process: '+event)


def _binary(path, kind, root):
    relative = str(path.relative_to(root))
    expected = ((kind == 'candidate' and relative in frozen.RUNTIME_NAMES) or
        (kind == 'build' and ((relative.startswith('runtime/') and relative[8:] in frozen.RUNTIME_NAMES)
                              or path.suffix in ('.o', '.a'))))
    if not expected:
        return False
    with path.open('rb') as stream:
        head = stream.read(8)
    return head.startswith(b'!<arch>\n') or head[:4] in (
        b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xfe\xed\xfa\xcf',
        b'\xfe\xed\xfa\xce', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca')


class WriteGate:
    """Reserve each worker mutation inside its already-approved sub-envelope.

    The owning supervisor independently monitors total retained disk, every
    live descriptor and the complete simultaneous process tree. This local
    gate cannot grant a new disk/source envelope or a new clock.
    """
    def __init__(self, receipt, started):
        self.started = started
        self.deadline = started+300
        self.paths = {key: previous.clean_path(value) for key, value in receipt['paths'].items()}
        need(set(self.paths) == {'export', 'build', 'candidate', 'control'}, 'exact owned roots required')
        self.physical = dict(zip(('export', 'build', 'candidate', 'control'),
            (receipt['envelopes'][key] for key in
             ('export_bytes', 'build_tree_bytes', 'candidate_bytes', 'control_evidence_bytes'))))
        self.source = receipt['source_envelopes']
        self.usage = {key: [0, 0] for key in self.paths}
        for kind, root in self.paths.items():
            if root.exists():
                for path in root.rglob('*'):
                    info = path.lstat()
                    need(not stat.S_ISLNK(info.st_mode), 'linked worker artifact')
                    if stat.S_ISDIR(info.st_mode):
                        continue
                    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'ordinary single-link worker artifact required')
                    self.usage[kind][0] += info.st_size
                    if not _binary(path, kind, root):
                        self.usage[kind][1] += info.st_size
        self.checkpoint()

    def checkpoint(self):
        need(type(self.started) in (int, float) and self.started <= time.monotonic() < self.deadline,
             'shared 300 second owner deadline')
        hwm = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != 'darwin':
            hwm *= 1024
        need(hwm < 512*2**20, 'worker 512 MiB RSS limit')
        for kind, (physical, source) in self.usage.items():
            # Workers cannot consume the owner's final success/failure receipt
            # space. The authorized and accounted total remains 2 MiB; only
            # the owner may use this already-accounted terminal reservation.
            available = self.physical[kind] - (CONTROL_TERMINAL_RESERVE if kind == 'control' else 0)
            need(physical < available and source < self.source[kind],
                 'worker sub-envelope exceeded: '+kind)

    def before_write(self, path, max_growth, category):
        path = previous.clean_path(path)
        kinds = [key for key, root in self.paths.items() if path == root or path.is_relative_to(root)]
        need(len(kinds) == 1 and type(max_growth) is int and max_growth >= 0, 'owned positive write reservation required')
        kind = kinds[0]
        need(category == kind or category == kind+'_source', 'write category/root differs')
        self.usage[kind][0] += max_growth
        relative = str(path.relative_to(self.paths[kind]))
        binary_target = ((kind == 'candidate' and relative in frozen.RUNTIME_NAMES) or
                         (kind == 'build' and relative.startswith('runtime/') and relative[8:] in frozen.RUNTIME_NAMES))
        if category.endswith('_source') or not binary_target:
            self.usage[kind][1] += max_growth
        self.checkpoint()


def job(label, argv, build, *, cwd=None, timeout=120):
    raw = [str(value) for value in argv]
    return dict(label=label, original_recipe_argv=raw,
        argv=previous.tighter_compiler_argv(label, raw),
        cwd=str(cwd or build), timeout_seconds=timeout)


def metadata_jobs(tools, build):
    rows = [job(name+'-version', [tools[name], '--version'], build, timeout=20)
            for name in ('fc', 'cc', 'make')]
    rows.append(job('sdk-path', [tools['xcrun'], '--show-sdk-path'], build, timeout=20))
    rows.extend(job('fc-'+name, [tools['fc'], '-print-prog-name='+name], build, timeout=20)
                for name in ('f951', 'cc1', 'collect2', 'ld', 'as'))
    return rows


def compilation_jobs(manifest, tools, build, order, python):
    """Literal argv projection of build.py; offline tests compare all 117 jobs."""
    build = Path(build)
    source, runtime = build/'source', build/'runtime'
    fc, cc = tools['fc'], tools['cc']
    common = [f'F90={fc}', f'C={cc}', f'PREPRO={tools["cpp"]}', f'PY={python}',
        'opt=-O2 -ffp-contract=off -fno-fast-math -g', 'COMP=', 'SUBMAKE_DEPS=',
        'FFLAGS=-fPIC -Wall -ffpe-summary=none',
        'FFLAG77=-fPIC -Wall -frecord-marker=4 -ffpe-summary=none',
        'openmp=0', 'mpi=0', 'hdf5=0', 'intel=0', 'nvidia=0', 'llvm=0']
    jobs = [job('base-'+library, [tools['make'], '-j1', '-C', source/folder, library, *common],
                build, timeout=900)
            for folder, library in (('Ganlib/src', 'libGanlib.a'), ('Utilib/src', 'libUtilib.a'),
                                    ('Trivac/src', 'libTrivac.a'), ('src', 'libDragon.a'))]
    overlay = source/'overlay'
    includes = [overlay, source/'lib/Darwin_arm64/modules', source/'Ganlib/lib/Darwin_arm64/modules']
    flags = ['-O2', '-ffp-contract=off', '-fno-fast-math', '-fcheck=all', '-fbacktrace',
             '-g', '-fPIC', '-frecord-marker=4', '-ffixed-line-length-none', '-ffree-line-length-none']
    rows = {str(source/row['destination']): row for row in manifest['sources'] if row['role'] == 'dragon_overlay'}
    need(len(rows) == 67 and len(order) == 67 and set(order) == set(rows), 'exact 67 overlay topological closure')
    for name in order:
        row = rows[name]
        jobs.append(job('overlay-'+Path(row['object']).stem,
            [fc, *flags, *('-I'+str(path) for path in includes), '-J'+str(overlay), '-c', name,
             '-o', overlay/row['object']], build, cwd=overlay))
    jobs.append(job('link-Dragon', [fc, '-O2', '-ffp-contract=off',
        *(source/path for path in manifest['dragon_link_order']), '-o', runtime/'Dragon'], build))
    small = source/'tools'
    for name in ('axmat_white_trace_model', 'axmat_white_trace_tracking'):
        jobs.append(job('compile-'+name, [fc, *flags, '-I'+str(small), '-I'+str(includes[-1]),
            '-J'+str(small), '-c', small/(name+'.f90'), '-o', small/(name+'.o')], build, cwd=small))
    jobs.append(job('link-white_tracking', [fc, *flags, small/'axmat_white_trace_tracking.o',
        small/'axmat_white_trace_model.o', source/'Utilib/src/libUtilib.a', source/'Ganlib/src/libGanlib.a',
        '-o', runtime/'white_tracking'], build))
    for name in ('make_route_contract', 'white_fixture'):
        jobs.append(job('link-'+name, [fc, '-O0', '-ffp-contract=off', '-fcheck=all', '-I'+str(includes[-1]),
            small/(name+'.f90'), source/'Ganlib/src/libGanlib.a', '-o', runtime/name], build))
    for name, linker in zip(LIBRARIES, LINKER_NAMES):
        jobs.append(job('locate-'+name, [fc, '-print-file-name='+linker], build, timeout=20))
    need(len(jobs) == 80, 'complete 77 compilation/link and three locate jobs required')
    return jobs


def dependency_job(tools, build, index):
    need(type(index) is int and 0 <= index < 7, 'seven-file dependency cursor')
    path = Path(build)/'runtime'/RUNTIME_ORDER[index]
    return job('dependencies-'+path.name, [tools['otool'], '-L', path], build, timeout=20)


def closure_jobs(tools, build, index, dependencies):
    path = Path(build)/'runtime'/RUNTIME_ORDER[index]
    changes = []
    for line in dependencies.splitlines()[1:]:
        dependency = line.strip().split(' (', 1)[0]
        if not dependency or dependency.startswith(('/usr/lib/', '/System/Library/')):
            continue
        need(Path(dependency).name in LIBRARIES, 'unexpected runtime dependency: '+dependency)
        prefix = '@loader_path/' if path.parent.name == 'lib' else '@loader_path/lib/'
        changes += ['-change', dependency, prefix+Path(dependency).name]
    jobs = []
    if changes:
        jobs.append(job('rebind-'+path.name, [tools['install_name_tool'], *changes, path], build, timeout=20))
    jobs.append(job('sign-'+path.name, [tools['codesign'], '--force', '--sign', '-', path], build, timeout=20))
    jobs.append(job('verify-'+path.name, [tools['codesign'], '--verify', '--strict', path], build, timeout=20))
    return jobs


def validate_completed(rows, state):
    jobs = state['issued_jobs']
    need(type(rows) is list and len(rows) == len(jobs), 'every issued command must complete exactly once')
    previous_end = state['owner_start']
    for index, (row, expected) in enumerate(zip(rows, jobs)):
        need(type(row) is dict and all(exact(row.get(key), expected[key]) for key in
             ('label', 'argv', 'cwd', 'original_recipe_argv')), 'completed recipe/order differs at '+str(index))
        need(type(row.get('returncode')) is int and row['returncode'] == 0
             and type(row.get('raw_status')) is int and row['raw_status'] == 0 and row.get('exit_status_observed') is True
             and row.get('timed_out') is False and row.get('error') is None
             and row.get('cleanup', {}).get('cleanup_complete') is True
             and row.get('launch_attempts') == 1, 'successful independently reaped single launch required')
        start, end = row.get('start_monotonic'), row.get('end_monotonic')
        need(type(start) in (int, float) and type(end) in (int, float)
             and previous_end <= start <= end < state['owner_start']+300, 'serial command/shared clock violated')
        previous_end = end
        need(type(row.get('pid')) is int and row['pid'] > 0 and type(row.get('owner_pid')) is int
             and row['owner_pid'] > 0 and row['pid'] != row['owner_pid'], 'exact owned command PID required')
        need(pin(row['log']['path']) == row['log'], 'completed tool log changed')
    return {row['label']: row for row in rows}


def tool_output(row):
    need(pin(row['log']['path']) == row['log'], 'tool output pin changed')
    path = Path(row['log']['path'])
    need(path.stat().st_size < 2**20, 'bounded metadata output required')
    value = path.read_text(errors='replace')
    need(pin(path) == row['log'], 'tool output changed during read')
    return value


def validate_launch(request, receipt):
    """The real build owns a new clock; preparation keeps its historical clock."""
    launch = read_pin(request['build_claim_pin'])
    need(request['build_claim_pin']['path'] == str(Path(request['paths']['control'])/'BUILD_LAUNCH.json.gz'),
         'same-round fixed build launch record required')
    need(launch.get('schema') == 'SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1'
         and launch.get('owner_started') == request['owner_start']
         and type(launch.get('owner_pid')) is int and launch['owner_pid'] > 0
         and launch['owner_pid'] == os.getppid()
         and exact(launch.get('preparation_pin'), request['preparation_pin'])
         and exact(launch.get('limits'), receipt['limits'])
         and exact(launch.get('paths'), request['paths'])
         and launch.get('transport_started') is False,
         'build owner launch/scope/clock differs')
    return launch


def _write_json(gate, path, value):
    raw = encode(value)
    if str(path).endswith('.gz'):
        raw = gzip.compress(raw, mtime=0)
    previous.checked_write(gate, path, raw, 'control')
    return pin(path)


def _toolchain(tools, env):
    report = {role: dict(path=str(alias), size_bytes=Path(alias).stat().st_size,
        sha256=previous.tool_pin(alias)['sha256'], resolved_path=str(Path(alias).resolve(strict=True)))
        for role, alias in tools.items() if role in previous.TOOLS}
    report['compiler_path'] = env['PATH']
    clang = shutil.which('clang', path=env['PATH'])
    if clang:
        report['assembler_clang'] = frozen.legacy().base().pin(Path(clang).resolve())
    return report


def prepare_state(request, receipt, gate):
    paths = {key: Path(value) for key, value in request['paths'].items()}
    manifest, changed, _ = frozen.source_plan('hold-prefix')
    need(frozen.sha_bytes(frozen.json_bytes(manifest)) == receipt['source_manifest_sha256'], 'authorized source manifest differs')
    need(len(manifest['sources']) == 1486 and len({row['path'] for row in manifest['sources']}) == 1477,
         'complete original source closure required')
    builder = previous.export_source(paths['export'], manifest, changed, gate)
    base = frozen.load(builder, 'prefix_control_v3_exported_recipe')
    base.fresh_output(paths['build'])
    previous.checked_mkdir(gate, paths['build'], 'build')
    for name in ('logs', 'tmp', 'source', 'runtime', 'runtime/lib'):
        previous.checked_mkdir(gate, paths['build']/name, 'build', parents=True, exist_ok=True)
    for row in manifest['sources']:
        destination = paths['build']/'source'/row['destination']
        previous.checked_mkdir(gate, destination.parent, 'build_source', parents=True, exist_ok=True)
        data = (paths['export']/row['path']).read_bytes()
        need(len(data) == row['size_bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'], 'staging source changed')
        previous.checked_write(gate, destination, data, 'build_source')
    source = paths['build']/'source'
    spec = importlib.util.spec_from_file_location('prefix_control_v3_make_depend', source/'script/make_depend.py')
    deps = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(deps)
    files = [str(source/row['destination']) for row in manifest['sources'] if row['role'] == 'dragon_overlay']
    graph, _ = deps.build_dep_graph({name: deps.parse_file(name) for name in files})
    order = deps.topo_sort(files, graph)
    env = base.clean_environment(paths['build'])
    aliases = receipt['tool_aliases']
    env['PATH'] = str(Path(aliases['fc']).parent)+os.pathsep+env.get('PATH', '')
    need(str(base.executable('ar', env['PATH'])) == aliases['ar'], 'actual recipe ar PATH differs')
    report = dict(schema='SPOT_A1B2A3_SOURCE_BUILD_RESULT_V1', status='BUILDING',
        source_manifest=pin(paths['export']/'runtime/a1b2a3/source_manifest.json'),
        source_summary=manifest['summary'], builder=pin(builder), invocation=list(sys.argv),
        output=str(paths['build']), transport_executed=False, host_binding_changed=False,
        historical_binary_byte_identical_claim=False, toolchain=_toolchain(aliases, env),
        compiler_runtime_libraries={}, runtime_files={})
    state = dict(schema=STATE_SCHEMA, owner_start=request['owner_start'], paths=request['paths'],
        preparation_pin=request['preparation_pin'], source_manifest_sha256=receipt['source_manifest_sha256'],
        build_claim_pin=request['build_claim_pin'],
        env=env, report=report, order=order, issued_jobs=[], next_stage='metadata', runtime_index=0,
        runtime_phase='dependencies', stage_history=[])
    return state, metadata_jobs(aliases, paths['build'])


def metadata_state(state, receipt, completed):
    tools, report = receipt['tool_aliases'], state['report']['toolchain']
    for name in ('fc', 'cc', 'make'):
        report[name]['version'] = tool_output(completed[name+'-version'])
    report['sdk_path'] = tool_output(completed['sdk-path']).strip()
    settings = Path(report['sdk_path'])/'SDKSettings.json'
    if settings.is_file():
        report['sdk_settings'] = frozen.legacy().base().pin(settings)
    for name in ('f951', 'cc1', 'collect2', 'ld', 'as'):
        resolved = tool_output(completed['fc-'+name]).strip()
        path = Path(resolved)
        if not path.is_absolute():
            found = shutil.which(resolved, path=state['env']['PATH'])
            path = Path(found) if found else path
        need(path.is_file(), 'unresolved compiler component: '+resolved)
        report[name] = frozen.legacy().base().pin(path.resolve())
    manifest = json.loads((Path(state['paths']['export'])/'runtime/a1b2a3/source_manifest.json').read_bytes())
    need(frozen.sha_bytes(frozen.json_bytes(manifest)) == state['source_manifest_sha256'], 'exported manifest changed')
    state['next_stage'] = 'libraries'
    return compilation_jobs(manifest, tools, Path(state['paths']['build']), state['order'], tools['python'])


def libraries_state(state, receipt, completed, gate):
    runtime = Path(state['paths']['build'])/'runtime'
    for name in LIBRARIES:
        original = Path(tool_output(completed['locate-'+name]).strip()).resolve()
        need(original.is_file(), 'missing compiler runtime: '+name)
        state['report']['compiler_runtime_libraries'][name] = frozen.legacy().base().pin(original)
        previous.checked_copy(gate, original, runtime/'lib'/name, 'build')
        gate.before_write(runtime/'lib'/name, 0, 'build')
        (runtime/'lib'/name).chmod(0o755)
    state['next_stage'] = 'next'
    return [dependency_job(receipt['tool_aliases'], state['paths']['build'], 0)]


def next_state(state, receipt, completed, gate):
    index = state['runtime_index']
    path = Path(state['paths']['build'])/'runtime'/RUNTIME_ORDER[index]
    if state['runtime_phase'] == 'dependencies':
        jobs = closure_jobs(receipt['tool_aliases'], state['paths']['build'], index,
                            tool_output(completed['dependencies-'+path.name]))
        state['runtime_phase'] = 'verified'
        return jobs
    need(state['runtime_phase'] == 'verified' and 'verify-'+path.name in completed, 'completed runtime closure phase required')
    state['report']['runtime_files'][RUNTIME_ORDER[index]] = pin(path)
    state['runtime_index'] += 1
    state['runtime_phase'] = 'dependencies'
    if state['runtime_index'] == 7:
        state['next_stage'] = 'final'
        return []
    return [dependency_job(receipt['tool_aliases'], state['paths']['build'], state['runtime_index'])]


def finalize_state(state, receipt, rows, gate):
    need(len(rows) == 117 and len({row['label'] for row in rows}) == 117, 'complete original 117-command recipe required')
    need(state['runtime_index'] == 7 and set(state['report']['runtime_files']) == set(frozen.RUNTIME_NAMES),
         'complete seven-file runtime closure required')
    base = frozen.legacy().base()
    export, build = Path(state['paths']['export']), Path(state['paths']['build'])
    base.check_sources(export, export/'runtime/a1b2a3/source_manifest.json')
    for row in receipt['source_pins'].values():
        need(pin(row['path']) == {key: row[key] for key in ('path', 'size_bytes', 'sha256')}, 'authorized implementation source changed')
    for row in state['report']['runtime_files'].values():
        need(pin(row['path']) == row, 'runtime changed after signing')
    for row in list(state['report']['toolchain'].values()) + list(state['report']['compiler_runtime_libraries'].values()):
        if type(row) is dict and {'path', 'size_bytes', 'sha256'} <= set(row):
            need(base.pin(Path(row['path'])) == {key: row[key] for key in ('path', 'size_bytes', 'sha256')},
                 'compiler component/runtime source changed during build')
    report = state['report']
    report.update(status='PASS_SOURCE_BUILD_NO_TRANSPORT', commands=rows,
                  elapsed_seconds=round(time.monotonic()-state['owner_start'], 4))
    previous.checked_write(gate, build/'build_report.json', frozen.json_bytes(report), 'build')
    previous.stage(build, Path(state['paths']['candidate']), 'hold-prefix', gate)
    state['next_stage'] = None
    return pin(Path(state['paths']['candidate'])/'candidate_manifest.json')


def run_worker(request, request_pin, *, validate_receipt=None):
    need(request.get('schema') == REQUEST_SCHEMA and request.get('stage') in
         ('prepare', 'metadata', 'libraries', 'next', 'final'), 'exact V3 worker request required')
    started = request['owner_start']
    need(type(started) in (int, float) and started <= time.monotonic() < started+300, 'original owner clock required')
    receipt = read_pin(request['preparation_pin'])
    need(exact(receipt['paths'], request['paths']), 'worker request differs from preparation scope')
    launch = validate_launch(request, receipt)
    need(exact(request['tools'], dict(aliases=receipt['tool_aliases'], pins=receipt['tool_pins'])),
         'worker tool authorization differs')
    gate = WriteGate(receipt, started)
    if validate_receipt is None:
        import a1b2a3_prefix_lowmem_resources as resources
        validate_receipt = resources.validate_preparation_evidence
    validate_receipt(receipt, gate.checkpoint)
    authorized_sources = {row['path']: row for row in receipt['source_pins'].values()}
    for module in tuple(sys.modules.values()):
        value = getattr(module, '__file__', None)
        if value and Path(value).suffix == '.py' and Path(value).is_absolute() and Path(value).is_relative_to(ROOT):
            path = str(Path(value).resolve())
            need(path in authorized_sources, 'loaded worker source is outside authorized closure: '+path)
            expected = authorized_sources[path]
            need(pin(path) == {key: expected[key] for key in ('path', 'size_bytes', 'sha256')},
                 'loaded worker source changed: '+path)
            gate.checkpoint()
    control = Path(request['paths']['control'])
    for key in ('bundle_path', 'state_path'):
        output = previous.clean_path(request[key])
        need(output.parent == control and not output.exists(), 'exclusive current control publication required')
    rows = read_pin(request['completed_commands_pin'])
    candidate = None
    if request['stage'] == 'prepare':
        need(request['state_pin'] is None and rows == [], 'fresh worker preparation required')
        state, jobs = prepare_state(request, receipt, gate)
    else:
        state = read_pin(request['state_pin'])
        need(state.get('schema') == STATE_SCHEMA and state['next_stage'] == request['stage']
             and state['owner_start'] == started and exact(state['paths'], request['paths'])
             and exact(state['preparation_pin'], request['preparation_pin'])
             and exact(state['build_claim_pin'], request['build_claim_pin']), 'worker state scope/phase differs')
        completed = validate_completed(rows, state)
        need(all(row['owner_pid'] == launch['owner_pid'] for row in rows), 'commands belong to a different build owner')
        if request['stage'] == 'metadata':
            jobs = metadata_state(state, receipt, completed)
        elif request['stage'] == 'libraries':
            jobs = libraries_state(state, receipt, completed, gate)
        elif request['stage'] == 'next':
            jobs = next_state(state, receipt, completed, gate)
        else:
            candidate = finalize_state(state, receipt, rows, gate)
            jobs = []
    state['issued_jobs'].extend(jobs)
    need(len({item['label'] for item in state['issued_jobs']}) == len(state['issued_jobs']), 'duplicate issued job')
    state['stage_history'].append(dict(stage=request['stage'], request_pin=request_pin,
        completed_commands_pin=request['completed_commands_pin'], previous_state_pin=request['state_pin']))
    state_pin = _write_json(gate, Path(request['state_path']), state)
    bundle = dict(schema=BUNDLE_SCHEMA, status=STATUS, request_pin=request_pin, owner_start=started,
        stage=request['stage'], source_manifest_sha256=state['source_manifest_sha256'],
        jobs=jobs, env=state['env'], next_stage=state['next_stage'], state_pin=state_pin)
    if candidate is not None:
        bundle['candidate_manifest_pin'] = candidate
    bundle_pin = _write_json(gate, Path(request['bundle_path']), bundle)
    gate.checkpoint()
    return dict(status=STATUS, stage=request['stage'], bundle_pin=bundle_pin,
                next_stage=state['next_stage'], transport_executed=False, initialization_executed=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--request-pin', required=True)
    args = parser.parse_args(argv)
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'worker Python -B -s -S required')
    sys.addaudithook(deny_child_processes)
    request_pin = decode(args.request_pin.encode())
    request = read_pin(request_pin)
    result = run_worker(request, request_pin)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
