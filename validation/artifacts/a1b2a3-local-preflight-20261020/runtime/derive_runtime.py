"""Local loader derivation only; no transport, PACK, training, or host execution."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path('${SPOT_ROOT}')
OUT = Path(__file__).resolve().parent
ART = ROOT / 'validation/artifacts'
OLD = ART / 'axial-material-current-B-plane2-minimal-runtime-complete71-build-only-20261016-v1'
LIB = Path('${HOME}/Projects/_tools/envs/fortran-build/lib')
SOURCES = {
    'Dragon': (OLD / 'sources/runtime/Dragon', 'ec53b2aa6686a532c5663b6aea24011dd56c759ca5ede24a3f93832d86c5d9be'),
    'white_tracking': (ART / 'axial-material-AAA-white-trace-angular-convergence-20261005/runtime/tracking', 'cc89d5409d3ee1068aedcf27376a006ef105d0b4e8771fe9cbe5d63841d2b69d'),
    'make_route_contract': (Path('${HOME}/Projects/_tools/spot/bin/make_route_contract'), '3405c03f7369479d8de5d747c4f5518eb4996d4f0328a416ad0366937793dad4'),
}
LIB_NAMES = ('libgfortran.5.dylib', 'libquadmath.0.dylib', 'libgcc_s.1.1.dylib')
ENV = {k: v for k, v in os.environ.items() if not k.startswith('DYLD_')}
ENV.update(PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    ENV[key] = '1'
REPORT = {'schema': 'LOCAL_LOADER_DERIVATION_NO_TRANSPORT_V1', 'status': 'STARTED',
          'scope': 'Loader compatibility and parser admission only; no numerical or physical equivalence claim.',
          'python': {'executable': sys.executable, 'version': platform.python_version(),
                     'historical_version': '3.14.4', 'historical_replay_equivalent': False},
          'commands': [], 'files': {}, 'transport_executed': False,
          'pack_training_initial_axial_full_host_executed': False}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sections(path):
    """Hash stored Mach-O sections, including the supplied single-architecture fat dylib."""
    return section_bytes(Path(path).read_bytes())


def section_bytes(data):
    if data[:4] == b'\xca\xfe\xba\xbe':
        result = {}
        for index in range(struct.unpack_from('>I', data, 4)[0]):
            cpu, subtype, start, length, _ = struct.unpack_from('>IIIII', data, 8 + 20*index)
            for key, value in section_bytes(data[start:start+length]).items():
                result[f'{cpu}:{subtype}/' + key] = value
        return result
    if data[:4] != b'\xcf\xfa\xed\xfe':
        raise ValueError('expected little-endian Mach-O64')
    cursor = 32
    result = {}
    for _ in range(struct.unpack_from('<I', data, 16)[0]):
        command, size = struct.unpack_from('<II', data, cursor)
        if command == 0x19:
            for index in range(struct.unpack_from('<I', data, cursor + 64)[0]):
                offset = cursor + 72 + 80 * index
                name = data[offset:offset + 16].split(b'\0')[0].decode()
                segment = data[offset + 16:offset + 32].split(b'\0')[0].decode()
                length = struct.unpack_from('<Q', data, offset + 40)[0]
                start = struct.unpack_from('<I', data, offset + 48)[0]
                flags = struct.unpack_from('<I', data, offset + 64)[0]
                if start and (flags & 0xff) not in (1, 0xc, 0x12):
                    result[segment + '/' + name] = {'bytes': length, 'sha256': hashlib.sha256(data[start:start + length]).hexdigest()}
        cursor += size
    return result


def run(label, command, *, cwd=OUT, data=None, expected=0, dyld=False):
    start = time.monotonic()
    env = dict(ENV)
    if dyld:
        env['DYLD_PRINT_LIBRARIES'] = '1'
    process = subprocess.Popen(command, cwd=cwd, env=env, text=True,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=True)
    timed_out = False
    try:
        output, _ = process.communicate(data, timeout=20)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate(timeout=3)
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        absent = True
    else:
        absent = False
        os.killpg(process.pid, signal.SIGKILL)
    log = OUT / 'logs' / (label + '.log')
    log.write_text(output)
    record = dict(label=label, command=list(map(str, command)), returncode=process.returncode,
                  seconds=time.monotonic()-start, timeout_seconds=20, timed_out=timed_out,
                  process_group_absent=absent, log=str(log), log_sha256=digest(log))
    REPORT['commands'].append(record)
    passed = process.returncode == expected if expected is not None else process.returncode != 0
    if timed_out or not absent or not passed:
        raise RuntimeError(label + ': ' + output[-2000:])
    return output


def main():
    installed = Path('${HOME}/Projects/_recovery/manifests/spot-iterative-installed.json')
    installed_report = json.loads(installed.read_text())
    tool = next(row for row in installed_report['tools'] if row['name'] == 'make_route_contract')
    current_source = ROOT / 'validation/iterative/make_route_contract.f90'
    recovery_source = Path('${HOME}/Projects/_recovery/build/spot-iterative/sources/make_route_contract.f90')
    source_hash = installed_report['sources']['make_route_contract.f90']['sha256']
    if digest(current_source) != source_hash or digest(recovery_source) != source_hash:
        raise ValueError('new-machine route tool source provenance mismatch')
    if tool['sha256'] != SOURCES['make_route_contract'][1]:
        raise ValueError('new-machine route tool installed manifest mismatch')
    REPORT['route_tool_provenance'] = dict(manifest=str(installed), manifest_sha256=digest(installed),
        source=str(current_source), source_sha256=source_hash, recovery_source=str(recovery_source),
        installed_tool=tool, historical_binary_sha256='db66e520cb421188eb96fe85b0c022f2ab3746afb0a27ea66dec5d0a6b3d94fc',
        historical_candidate_rejected='Missing Homebrew libstdc++.6; new-machine source-derived tool selected explicitly.')
    summary_path = OLD / 'Root_actual_B_plane2_minimal_runtime_build_summary.json'
    summary = json.loads(summary_path.read_text())
    pins = [summary[key] for key in ('source_freeze_pin', 'host_freeze_pin', 'control_plan_pin', 'actual_new_Dragon_pin')]
    pins += summary['actual_new_three_object_pins']
    pins += [pin for pin in summary['whole_new_output_pins'] if pin['path'].endswith(('.f90', '.F'))]
    verified = []
    for pin in pins:
        local = Path(pin['path'].replace('${SPOT_ROOT}', str(ROOT), 1))
        if digest(local) != pin['sha256']:
            raise ValueError('historical source/build pin mismatch: ' + str(local))
        verified.append(dict(historical_path=pin['path'], local_path=str(local), sha256=pin['sha256'], bytes=local.stat().st_size))
    REPORT['historical_build'] = dict(summary=str(summary_path), summary_sha256=digest(summary_path),
        status=summary['status'], recorded_host_exit=summary['actual_original_owned_runtime_Root_integer_exit_code'],
        stage_statuses=[dict(label=row['label'], status=row['status']) for row in summary['records']],
        verified_pins=verified, all_transitive_inputs_recertified=False, physics_qualified=False)
    (OUT / 'lib').mkdir(exist_ok=False)
    (OUT / 'logs').mkdir(exist_ok=False)
    pairs = []
    for name in LIB_NAMES:
        pairs.append((LIB / name, OUT / 'lib' / name, None))
    for name, (source, expected) in SOURCES.items():
        pairs.append((source, OUT / name, expected))
    for source, target, expected in pairs:
        before = digest(source)
        if expected and before != expected:
            raise ValueError('source identity mismatch: ' + str(source))
        shutil.copy2(source, target)
        original_sections = sections(source)
        raw = run(target.name + '-dependencies-before', ['/usr/bin/otool', '-L', str(target)])
        changes = []
        for line in raw.splitlines()[1:]:
            dependency = line.strip().split(' (', 1)[0]
            name = dependency.rsplit('/', 1)[-1]
            if name in LIB_NAMES and dependency != '@rpath/' + target.name:
                new = '@loader_path/' + ('' if target.parent.name == 'lib' else 'lib/') + name
                if dependency != new:
                    changes += ['-change', dependency, new]
        if changes:
            run(target.name + '-rebind', ['/usr/bin/install_name_tool', *changes, str(target)])
        run(target.name + '-sign', ['/usr/bin/codesign', '--force', '--sign', '-', str(target)])
        run(target.name + '-signature-check', ['/usr/bin/codesign', '--verify', '--strict', str(target)])
        after_sections = sections(target)
        if original_sections != after_sections:
            raise ValueError('section payload changed: ' + str(target))
        after_deps = run(target.name + '-dependencies-after', ['/usr/bin/otool', '-L', str(target)])
        REPORT['files'][str(target.relative_to(OUT))] = dict(source=str(source), source_sha256=before,
            derived_sha256=digest(target), source_bytes=source.stat().st_size,
            derived_bytes=target.stat().st_size, section_payloads_unchanged=True,
            section_payloads=after_sections, dependencies_after=after_deps)
    with tempfile.TemporaryDirectory(prefix='spot-runtime-parser-', dir='/private/tmp') as temporary:
        cwd = Path(temporary)
        echo = 'MODULE END: ;\nECHO "A1B2A3-LOCAL-LOADER-NO-TRANSPORT" ;\nEND: ;\nQUIT "LIST" .\n'
        output = run('Dragon-echo-only', [str(OUT / 'Dragon')], cwd=cwd, data=echo, dyld=True)
        if 'A1B2A3-LOCAL-LOADER-NO-TRANSPORT' not in output or 'normal end of execution' not in output.lower():
            raise ValueError('Dragon ECHO-only parser markers missing')
        output = run('white_tracking-invalid-argc', [str(OUT / 'white_tracking')], cwd=cwd, expected=None, dyld=True)
        if 'TWO PATHS REQUIRED' not in output:
            raise ValueError('white_tracking parser refusal missing')
        output = run('make_route_contract-invalid-argc', [str(OUT / 'make_route_contract')], cwd=cwd, expected=None, dyld=True)
        if 'expected out case-name' not in output:
            raise ValueError('route-contract parser refusal missing')
    for source, target, expected in pairs:
        if digest(source) != REPORT['files'][str(target.relative_to(OUT))]['source_sha256']:
            raise ValueError('source mutated: ' + str(source))
    REPORT['originals_unchanged'] = True
    REPORT['status'] = 'PASS_LOCAL_LOADER_AND_PARSER_ONLY'


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        REPORT['status'] = 'FAILED_NO_TRANSPORT'
        REPORT['failure'] = repr(error)
        raise
    finally:
        (OUT / 'derivation_report.json').write_text(json.dumps(REPORT, indent=2) + '\n')
