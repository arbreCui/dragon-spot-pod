"""Compile/run only the small synthetic XSM generator under the original guard."""
import json
import os
from pathlib import Path
import resource
import shutil
import struct
import sys
import time

ROOT = Path(__file__).absolute().parents[4]
WORK = Path(__file__).absolute().parent
sys.path.insert(0, str(ROOT / 'validation/axial_material'))
import a1b2a3_local_guard as guard
import preflight_a1b2a3_local as pf
from snapshot_control_preflight import _open_xsm

START = time.monotonic()


class SyntheticResources:
    def check(self):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != 'darwin':
            peak *= 1024
        size = sum(p.lstat().st_size for p in WORK.rglob('*') if p.is_file() and not p.is_symlink())
        free = shutil.disk_usage(WORK).free
        if peak >= 512 * 2**20 or size >= 16 * 2**20 or free < 8 * 2**30 or time.monotonic() - START >= 60:
            raise RuntimeError('synthetic generator resource bound exceeded')
        return dict(own_host_peak_bytes=peak, own_work_bytes=size, disk_free_bytes=free,
                    elapsed_seconds=time.monotonic() - START, production_contract=False)


compiler = (ROOT.parent / '_tools/envs/fortran-build/bin/gfortran').resolve()
ganlib = ROOT.parent / '_tools/spot/lib/Ganlib/libGanlib.a'
modules = ROOT.parent / '_tools/spot/modules/Ganlib'
command = [str(compiler), '-std=f2008', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
    '-fcheck=all', '-ffp-contract=off', '-fno-fast-math', '-I', str(modules), '-J', str(WORK),
    str(WORK / 'make_white_fixture.f90'), str(ganlib), '-lc++', '-o', str(WORK / 'make_white_fixture')]
runner = guard.create_runner(WORK, 'build_final', SyntheticResources(), total_seconds=60)
runner.env['PATH'] = str(compiler.parent) + os.pathsep + os.environ['PATH']
guard.execute_short(runner, WORK, 'compile_final', command, cap=20)
guard.execute_short(runner, WORK, 'generate_final', [str(WORK / 'make_white_fixture')], cap=20,
                    marker='SYNTHETIC-WHITE-FIXTURE-COMPLETE')
with _open_xsm(WORK / 'white_input.xsm') as archive:
    names = sorted(archive.root)
    state = list(struct.unpack('<40i', archive.record(archive.root, 'STATE-VECTOR', 40, 1)))
    if names != ['NCODE', 'SIGNATURE', 'STATE-VECTOR', 'ZCODE']:
        raise ValueError('unexpected synthetic fixture records')
    if [state[i-1] for i in [6,7,8,9,15,16]] != [8,48,3,1,32,3]:
        raise ValueError('synthetic state differs')
    if archive.record(archive.root, 'NCODE', 2, 1) != struct.pack('<2i', 1, 1):
        raise ValueError('synthetic NCODE differs')
    if archive.record(archive.root, 'ZCODE', 2, 2) != struct.pack('<2f', 0, 0):
        raise ValueError('synthetic ZCODE differs')
report = dict(schema='A1B2A3_SYNTHETIC_WHITE_INPUT_GENERATOR_V1', status='PASS',
    compiler=pf.stable_pin(compiler, allow_tool_hardlink=True), ganlib=guard.pin(ganlib),
    module=guard.pin(modules / 'ganlib.mod'), source=guard.pin(WORK / 'make_white_fixture.f90'),
    generator=guard.pin(WORK / 'make_white_fixture'), output=guard.pin(WORK / 'white_input.xsm'),
    build_script=guard.pin(Path(__file__).absolute()), compile_command=command,
    stages=runner.records, guard_binding=guard.runner_proof(runner), toolchain_PATH=runner.env['PATH'],
    stage_watchdogs={name: json.loads((WORK / (name + '.watchdog.json')).read_text()) for name in ('compile_final','generate_final')},
    fixture_record_names=names, state_vector=state,
    source_of_fields='Literal synthetic values in the recorded generator; no historical track was read or copied.',
    purpose='Validate white tool record copying and two marker additions only; not a complete physical TRACK.',
    elapsed_seconds=time.monotonic()-START, compiler_executed=True, white_tool_executed=False,
    transport_executed=False, physical_geometry_validated=False)
with (WORK / 'fixture_build_result.json').open('x') as stream:
    json.dump(report, stream, indent=2, allow_nan=False)
    stream.write('\n')
print(json.dumps(dict(status='PASS', elapsed_seconds=report['elapsed_seconds'],
    output=report['output'], report=guard.pin(WORK / 'fixture_build_result.json'))))
