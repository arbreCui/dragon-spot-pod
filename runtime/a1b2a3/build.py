#!/usr/bin/env python3
"""Build the A1/B2/A3 source closure outside the checkout; never run transport."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MANIFEST = HERE / 'source_manifest.json'
SCHEMA = 'SPOT_A1B2A3_SOURCE_BUILD_V1'
THREADS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')


class Refusal(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise Refusal(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def pin(path):
    path = Path(path)
    st = path.stat()
    return dict(path=str(path), size_bytes=st.st_size, sha256=sha(path))


def clean_relative(value):
    p = Path(value)
    need(not p.is_absolute() and '..' not in p.parts and p.parts and
         not any(c.isspace() for c in value), 'unsafe relative source path: ' + value)
    return p


def no_symlinks(path):
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink path: ' + str(path))


def check_sources(root=ROOT, manifest_path=MANIFEST):
    manifest = json.loads(manifest_path.read_text())
    need(manifest['schema'] == SCHEMA, 'wrong source manifest schema')
    destinations = set()
    for row in manifest['sources']:
        relative = clean_relative(row['path'])
        destination = clean_relative(row['destination'])
        need(str(destination) not in destinations, 'duplicate staged source')
        destinations.add(str(destination))
        p = root / relative
        no_symlinks(p)
        need(p.is_file() and stat.S_ISREG(p.stat().st_mode), 'missing regular source: ' + str(p))
        need(p.stat().st_size == row['size_bytes'] and sha(p) == row['sha256'],
             'source content changed: ' + str(relative))
        need(p.suffix.lower() not in ('.o', '.a', '.mod', '.dylib', '.so'), 'binary build input')
    overlays = [r for r in manifest['sources'] if r['role'] == 'dragon_overlay']
    need(len(overlays) == 70, 'the selected 70 overlay objects are required')
    objects = []
    for row in overlays:
        obj = clean_relative(row['object'])
        need(len(obj.parts) == 1 and obj.suffix == '.o', 'invalid overlay object name')
        objects.append('overlay/' + str(obj))
    archives = ['src/libDragon.a', 'Trivac/src/libTrivac.a',
                'Utilib/src/libUtilib.a', 'Ganlib/src/libGanlib.a']
    link = [str(clean_relative(p)) for p in manifest['dragon_link_order']]
    need(len(link) == 74 and len(set(link)) == 74 and set(link) == set(objects + archives),
         'link order must contain exactly the fresh 70 objects and four staged archives')
    return manifest


def fresh_output(value, root=ROOT):
    p = Path(value)
    need(p.is_absolute() and '..' not in p.parts and not any(c.isspace() for c in str(p)),
         'output must be an absolute clean path without whitespace')
    no_symlinks(p)
    need(p != root and root not in p.parents and p not in root.parents,
         'output must be outside the source checkout and its ancestors')
    need(p.parent.is_dir(), 'output parent must already exist')
    need(not p.exists(), 'output must not exist; existing and active runtimes are never replaced')
    return p


def clean_environment(output):
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(('DYLD_', 'LD_')) or key in (
                'PYTHONPATH', 'PYTHONHOME', 'CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH',
                'LIBRARY_PATH', 'COMPILER_PATH', 'GCC_EXEC_PREFIX', 'MAKEFLAGS', 'MAKEFILES', 'MFLAGS',
                'GNUMAKEFLAGS', 'FFLAGS', 'FCFLAGS', 'LDFLAGS', 'CFLAGS', 'CPPFLAGS'):
            env.pop(key, None)
    env.update({name: '1' for name in THREADS})
    env.update(PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
               TMPDIR=str(output / 'tmp'), LC_ALL='C')
    return env


class Commands:
    def __init__(self, output, env):
        self.output, self.env, self.rows = output, env, []

    def run(self, label, argv, cwd=None, timeout=120, data=None, expected=None):
        log = self.output / 'logs' / (label + '.log')
        started = time.monotonic()
        with log.open('wb') as stream:
            proc = subprocess.Popen([str(x) for x in argv], cwd=cwd or self.output,
                env=self.env, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
            timed_out = False
            try:
                proc.communicate(data.encode() if data is not None else None, timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
            except BaseException:
                # A user interrupt must not strand this newly created build group.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.communicate()
                raise
        result = dict(label=label, argv=[str(x) for x in argv], cwd=str(cwd or self.output),
                      returncode=proc.returncode, timed_out=timed_out,
                      seconds=round(time.monotonic()-started, 4), timeout_seconds=timeout,
                      log=pin(log))
        self.rows.append(result)
        text = log.read_text(errors='replace')
        need(not timed_out, label + ': timeout (process group terminated)')
        if expected is None:
            need(proc.returncode == 0, label + ': exit ' + str(proc.returncode) + '; see ' + str(log))
        else:
            need(expected in text and 'normal end of execution' not in text.lower(),
                 label + ': expected refusal did not occur; see ' + str(log))
        return text


def executable(value, search_path=None):
    found = shutil.which(value, path=search_path)
    need(found is not None, 'missing tool: ' + value)
    # Keep the invocation name: cpp/clang, cc/c++ and other multicall drivers
    # can select their behavior from argv[0]. Resolve only for provenance.
    p = Path(found).absolute()
    need(p.is_file() and os.access(p, os.X_OK), 'not executable: ' + str(p))
    return p


def build(args):
    output = fresh_output(args.output)
    manifest = check_sources()
    need(platform.system() == 'Darwin' and platform.machine() == 'arm64',
         'this explicit toolchain recipe supports Darwin arm64 only')
    fc, cc = executable(args.fc), executable(args.cc)
    output.mkdir()  # Exclusive creation: never clean or reuse an existing directory.
    for name in ('logs', 'tmp', 'source', 'runtime', 'runtime/lib'):
        (output / name).mkdir(parents=True, exist_ok=True)
    env = clean_environment(output)
    # Conda GNU Fortran's assembler locates its companion clang through PATH.
    env['PATH'] = str(fc.parent) + os.pathsep + env.get('PATH', '')
    commands = Commands(output, env)
    report = dict(schema='SPOT_A1B2A3_SOURCE_BUILD_RESULT_V1', status='BUILDING',
        source_manifest=pin(MANIFEST), source_summary=manifest['summary'],
        builder=pin(Path(__file__).resolve()), invocation=list(sys.argv),
        output=str(output), transport_executed=False, host_binding_changed=False,
        historical_binary_byte_identical_claim=False, commands=commands.rows)
    started = time.monotonic()
    try:
        tools = {'fc': fc, 'cc': cc, 'make': executable('make'),
                 'cpp': executable(args.cpp), 'ar': executable('ar', env['PATH']),
                 'otool': executable('otool'), 'install_name_tool': executable('install_name_tool'),
                 'codesign': executable('codesign'), 'xcrun': executable('xcrun')}
        report['toolchain'] = {name: dict(pin(path), resolved_path=str(path.resolve(strict=True)))
                               for name, path in tools.items()}
        report['toolchain']['compiler_path'] = env['PATH']
        backend_clang = shutil.which('clang', path=env['PATH'])
        if backend_clang:
            report['toolchain']['assembler_clang'] = pin(Path(backend_clang).resolve())
        for name in ('fc', 'cc', 'make'):
            report['toolchain'][name]['version'] = commands.run(name+'-version', [tools[name], '--version'], timeout=20)
        report['toolchain']['sdk_path'] = commands.run('sdk-path', [tools['xcrun'], '--show-sdk-path'], timeout=20).strip()
        sdksettings = Path(report['toolchain']['sdk_path']) / 'SDKSettings.json'
        if sdksettings.is_file():
            report['toolchain']['sdk_settings'] = pin(sdksettings)
        for name in ('f951', 'cc1', 'collect2', 'ld', 'as'):
            resolved = commands.run('fc-'+name, [fc, '-print-prog-name='+name], timeout=20).strip()
            path = Path(resolved)
            if not path.is_absolute():
                candidate = shutil.which(resolved, path=env['PATH'])
                path = Path(candidate) if candidate else path
            need(path.is_file(), 'unresolved compiler component: ' + resolved)
            report['toolchain'][name] = pin(path.resolve())
        for row in manifest['sources']:
            destination = output / 'source' / row['destination']
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / row['path']).read_bytes())
            need(sha(destination) == row['sha256'], 'source changed during staging')
        source = output / 'source'
        common = [f'F90={fc}', f'C={cc}', f'PREPRO={tools["cpp"]}', f'PY={sys.executable}',
                  'opt=-O2 -ffp-contract=off -fno-fast-math -g', 'COMP=', 'SUBMAKE_DEPS=',
                  'FFLAGS=-fPIC -Wall -ffpe-summary=none',
                  'FFLAG77=-fPIC -Wall -frecord-marker=4 -ffpe-summary=none',
                  'openmp=0', 'mpi=0', 'hdf5=0', 'intel=0', 'nvidia=0', 'llvm=0']
        for folder, library in (('Ganlib/src','libGanlib.a'), ('Utilib/src','libUtilib.a'),
                                ('Trivac/src','libTrivac.a'), ('src','libDragon.a')):
            print('Building ' + library, flush=True)
            commands.run('base-'+library, [tools['make'], '-j'+str(args.jobs), '-C',
                source / folder, library, *common], timeout=900)
        overlay = source / 'overlay'
        spec = importlib.util.spec_from_file_location('a1b2a3_make_depend', source / 'script/make_depend.py')
        deps = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deps)
        rows = [r for r in manifest['sources'] if r['role'] == 'dragon_overlay']
        files = [str(source / r['destination']) for r in rows]
        graph, _ = deps.build_dep_graph({name: deps.parse_file(name) for name in files})
        order = deps.topo_sort(files, graph)
        includes = [overlay, source / 'lib/Darwin_arm64/modules',
                    source / 'Ganlib/lib/Darwin_arm64/modules']
        flags = ['-O2', '-ffp-contract=off', '-fno-fast-math', '-fcheck=all', '-fbacktrace',
                 '-g', '-fPIC', '-frecord-marker=4', '-ffixed-line-length-none', '-ffree-line-length-none']
        for name in order:
            row = next(r for r in rows if str(source / r['destination']) == name)
            commands.run('overlay-'+Path(row['object']).stem, [fc, *flags,
                *('-I'+str(p) for p in includes), '-J'+str(overlay), '-c', name,
                '-o', overlay / row['object']], cwd=overlay)
        runtime = output / 'runtime'
        commands.run('link-Dragon', [fc, '-O2', '-ffp-contract=off',
            *(source / p for p in manifest['dragon_link_order']), '-o', runtime / 'Dragon'])
        small = source / 'tools'
        for name in ('axmat_white_trace_model', 'axmat_white_trace_tracking'):
            commands.run('compile-'+name, [fc, *flags, '-I'+str(small),
                '-I'+str(includes[-1]), '-J'+str(small), '-c', small / (name+'.f90'),
                '-o', small / (name+'.o')], cwd=small)
        commands.run('link-white_tracking', [fc, *flags,
            small / 'axmat_white_trace_tracking.o', small / 'axmat_white_trace_model.o',
            source / 'Utilib/src/libUtilib.a', source / 'Ganlib/src/libGanlib.a',
            '-o', runtime / 'white_tracking'])
        for name in ('make_route_contract', 'white_fixture'):
            commands.run('link-'+name, [fc, '-O0', '-ffp-contract=off', '-fcheck=all',
                '-I'+str(includes[-1]), small / (name+'.f90'),
                source / 'Ganlib/src/libGanlib.a', '-o', runtime / name])
        libraries = ('libgfortran.5.dylib', 'libquadmath.0.dylib', 'libgcc_s.1.1.dylib')
        linker_names = ('libgfortran.dylib', 'libquadmath.dylib', 'libgcc_s.1.1.dylib')
        report['compiler_runtime_libraries'] = {}
        for name, linker_name in zip(libraries, linker_names):
            original = Path(commands.run('locate-'+name, [fc, '-print-file-name='+linker_name], timeout=20).strip()).resolve()
            need(original.is_file(), 'missing compiler runtime: '+name)
            report['compiler_runtime_libraries'][name] = pin(original)
            shutil.copyfile(original, runtime / 'lib' / name)
            (runtime / 'lib' / name).chmod(0o755)
        report['runtime_files'] = {}
        for path in [*(runtime / 'lib' / n for n in libraries),
                     *(runtime / n for n in ('Dragon','white_tracking','make_route_contract','white_fixture'))]:
            label = path.name
            dependencies = commands.run('dependencies-'+label, [tools['otool'], '-L', path], timeout=20)
            changes = []
            for line in dependencies.splitlines()[1:]:
                dependency = line.strip().split(' (',1)[0]
                if not dependency or dependency.startswith(('/usr/lib/', '/System/Library/')):
                    continue
                need(Path(dependency).name in libraries, 'unexpected runtime dependency: '+dependency)
                prefix = '@loader_path/' if path.parent.name == 'lib' else '@loader_path/lib/'
                changes += ['-change', dependency, prefix+Path(dependency).name]
            if changes:
                commands.run('rebind-'+label, [tools['install_name_tool'], *changes, path], timeout=20)
            commands.run('sign-'+label, [tools['codesign'], '--force', '--sign', '-', path], timeout=20)
            commands.run('verify-'+label, [tools['codesign'], '--verify', '--strict', path], timeout=20)
            report['runtime_files'][str(path.relative_to(runtime))] = pin(path)
        check_sources()
        report['status'] = 'PASS_SOURCE_BUILD_NO_TRANSPORT'
        print(report['status'], flush=True)
        return 0
    except (Refusal, OSError, ValueError) as error:
        report['status'], report['error'] = 'FAIL', str(error)
        print('BUILD FAILED: '+str(error), file=sys.stderr)
        return 1
    except BaseException as error:
        report['status'], report['error'] = 'INTERRUPTED', type(error).__name__
        raise
    finally:
        report['elapsed_seconds'] = round(time.monotonic()-started, 4)
        (output / 'build_report.json').write_text(json.dumps(report, indent=2)+'\n')


def smoke(args):
    output = Path(args.output)
    no_symlinks(output)
    report_path = output / 'build_report.json'
    report = json.loads(report_path.read_text())
    need(report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT', 'successful source build required')
    need(report['output'] == str(output), 'build output path changed')
    need(report['source_manifest']['sha256'] == sha(MANIFEST), 'source manifest changed')
    for name, row in report['runtime_files'].items():
        p = output / 'runtime' / clean_relative(name)
        no_symlinks(p)
        need(pin(p) == row, 'built runtime changed: '+name)
    work = output / 'smoke'
    need(not work.exists(), 'smoke output already exists')
    work.mkdir()
    commands = Commands(output, clean_environment(output))
    runtime = output / 'runtime'
    result = dict(schema='SPOT_A1B2A3_NONTRANSPORT_SMOKE_V1', status='RUNNING',
                  transport_executed=False, host_binding_changed=False,
                  build_report=pin(report_path), commands=commands.rows)
    try:
        text = commands.run('smoke-parser', [runtime / 'Dragon'], cwd=work, timeout=15,
            data='MODULE END: ;\nECHO "A1B2A3-SOURCE-PARSER-PASS" ;\nEND: ;\nQUIT "LIST" .\n')
        need('normal end of execution' in text.lower() and 'A1B2A3-SOURCE-PARSER-PASS' in text, 'parser failed')
        commands.run('smoke-SPOOPP64-registration', [runtime / 'Dragon'], cwd=work, timeout=15,
            data='MODULE SPOOPP64: END: ;\nSPOOPP64: ;\nEND: ;\nQUIT "LIST" .\n',
            expected='SPOOPP64: NINE FULL OPERANDS REQUIRED.')
        text = commands.run('smoke-route', [runtime / 'make_route_contract', 'route.xsm',
            'BUILD-SMOKE', '1e-7', '1e-7', '1e-7', '10', '10', '0', '0', 'B0'], cwd=work, timeout=15)
        need('ROUTE CONTRACT SEALED: route.xsm' in text.splitlines() and
             (work/'route.xsm').stat().st_size > 0, 'route marker/output missing')
        commands.run('smoke-white-fixture', [runtime/'white_fixture', 'create'], cwd=work, timeout=15)
        text = commands.run('smoke-white', [runtime/'white_tracking', 'white_input.xsm', 'white_output.xsm'], cwd=work, timeout=15)
        need('AXMAT-WHITE-TRACKING-COMPLETE' in text.splitlines(), 'white marker missing')
        commands.run('smoke-white-verify', [runtime/'white_fixture', 'verify'], cwd=work, timeout=15)
        result['status'] = 'PASS_NONTRANSPORT_SMOKE'
        print(result['status'])
        return 0
    except (Refusal, OSError, ValueError) as error:
        result['status'], result['error'] = 'FAIL', str(error)
        print('SMOKE FAILED: '+str(error), file=sys.stderr)
        return 1
    finally:
        (output/'smoke_report.json').write_text(json.dumps(result, indent=2)+'\n')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest='command')
    sub.add_parser('check', help='hash the explicit sources; no compiler or solver runs', allow_abbrev=False)
    compile_parser = sub.add_parser('build', help='fresh external output; compiles only', allow_abbrev=False)
    compile_parser.add_argument('--output', required=True)
    compile_parser.add_argument('--fc', default=os.environ.get('FC', 'gfortran'))
    compile_parser.add_argument('--cc', default='clang')
    compile_parser.add_argument('--cpp', default='/usr/bin/cpp',
        help='cpp-compatible driver (Darwin default /usr/bin/cpp; invocation name is preserved)')
    compile_parser.add_argument('--jobs', type=int, choices=range(1,5), default=2)
    smoke_parser = sub.add_parser('smoke', help='fixed synthetic nontransport probes only', allow_abbrev=False)
    smoke_parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in (None, 'check'):
            manifest = check_sources()
            print(json.dumps(dict(status='PASS_SOURCE_CLOSURE', **manifest['summary']), indent=2))
            return 0
        return build(args) if args.command == 'build' else smoke(args)
    except (Refusal, OSError, ValueError, KeyError) as error:
        print('REFUSED: '+str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
