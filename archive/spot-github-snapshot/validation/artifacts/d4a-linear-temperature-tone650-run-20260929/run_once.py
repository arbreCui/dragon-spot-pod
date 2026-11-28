"""Authorized once: 900 s total, private order-1 build + one material state."""
import datetime as dt
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess as sp
import sys
import time
import traceback
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = HERE.with_name('d4a-fe56-ganlib-tone650-run-20260929')
PREP = HERE.with_name('d4a-fe56-tone650-prepared-20260929')
PROBE = HERE.with_name('d4a-scattering-fix-probe-20260923')
api = runpy.run_path(str(PREVIOUS/'run_once.py'), run_name='read_only')
sha, verify, dump, require = (api[k] for k in ('sha', 'verify', 'dump', 'require'))
bounded, nr, decode = (api[k] for k in ('bounded', 'nr', 'decode'))
DRAGON_SHA = '873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef'


def manifest(folder, filename='result.sha256'):
    return {str(folder/line.split(maxsplit=1)[1]): line.split(maxsplit=1)[0]
            for line in (folder/filename).read_text().splitlines()}


def compare_material(mat):
    result = []
    current = nr.macro((mat/'macro.ascii').read_bytes(), 370, 6)
    baseline = nr.macro((PREVIOUS/'material/macro.ascii').read_bytes(), 370, 6)
    decode(mat/'macro.ascii'); decode(PREVIOUS/'material/macro.ascii')
    for order in (0, 1, 2):
        new, old = nr.scatter(current, order), nr.scatter(baseline, order)
        scalar = nr.field(current, f'SIGS{order:02d}')
        gap = new.sum(axis=1)-scalar
        loc = np.unravel_index(np.argmax(abs(gap)), gap.shape)
        result.append(dict(order=order, negative_count=int((new < 0).sum()),
            previous_negative_count=int((old < 0).sum()), minimum=float(new.min()),
            previous_minimum=float(old.min()), max_abs_matrix_minus_scalar=float(abs(gap).max()),
            worst_mix=int(loc[0])+1, worst_group=int(loc[1])+1,
            max_abs_change_from_cubic=float(abs(new-old).max())))
    return dict(status='DIAGNOSTIC_ONLY_NO_PRODUCTION_ACCEPTANCE', macroscopic=result,
                transport_solves=0, production_accepted=False)


def worker(deadline):
    require(sha(PREVIOUS/'result.sha256') == '26770010b089c335a791499e4353b7443c6c3c8b9ac5e5b70a53403e2e330b5f', 'previous result changed')
    require(sha(PREP/'prepared.sha256') == '4086eb97eea17ac32d9a6ab9a86cef21b030c5c37a2d2529cad424020e60189d', 'prepared inputs changed')
    require(sha(PROBE/'input_identity.json') == '874134ce40bfb5e7683848b083e0f7433a31b5f25da5a0ad1dff5bd436eaea21', 'base identity changed')
    pins = manifest(PREVIOUS)
    pins.update(manifest(PREP, 'prepared.sha256'))
    pins.update(json.loads((PREVIOUS/'inputs.json').read_text()))
    pins.update(json.loads((PROBE/'input_identity.json').read_text())['protected'])
    objects = [PROBE/(name+'.o') for name in ('SPOASM', 'FLU', 'FLU2DR', 'FLU2DR64')]
    object_hashes = ['1623373d2174e8614d08f5d2c32eaada2ff06c055f0c283e16409e3418ed6c05',
        '944ed6cd2b204a4206052055ba692a363975006c0cea74fc0592073940a30cda',
        '4555ef2289bdcdf328bb09a5c22d1753e67f6460e52906e77df4ed0228908ace',
        '1306f463e6ca468ece6b7f2134e5299944d1e69b5d487df0c5223ed0ee155c67']
    pins.update({str(p): h for p,h in zip(objects, object_hashes)})
    pins[str(ROOT/'src/LIBDRA.f')] = '2c91401ddc79f214954b041fec8dfcb1b2e74988c1a82f62b438f612c3c8a265'
    pins[str(ROOT/'src/LIBLEX.f')] = '4e516c6c071f916f59b13df7df06bd87247845da429bee962b6a1cceb596deae'
    pins[str(ROOT/'Ganlib/lib/Darwin_arm64/modules/ganlib.mod')] = '9ad2be2ae13310aa8273409d5cb3e70dfaa2201ada7bfc29a135bd566c4651d0'
    pins[str(HERE/'LIBDRA.f')] = sha(HERE/'LIBDRA.f')
    pins[str(Path(__file__))] = sha(__file__)
    verify(pins)
    original = (ROOT/'src/LIBDRA.f').read_bytes()
    require(original.count(b'PARAMETER (IOUT=6,MAXTMP=50,NOTX=3)') == 1, 'source anchor mismatch')
    require((HERE/'LIBDRA.f').read_bytes() == original.replace(b'NOTX=3)', b'NOTX=1)', 1), 'candidate is not exactly one-line change')
    dump(HERE/'inputs.json', pins)
    assets = {k: Path(v['path']) for k,v in json.loads((PREP/'preflight.json').read_text())['assets'].items()}
    libraries = [ROOT/'lib/Darwin_arm64/libDragon.a', ROOT/'Trivac/lib/Darwin_arm64/libTrivac.a',
                 ROOT/'Utilib/lib/Darwin_arm64/libUtilib.a', ROOT/'Ganlib/lib/Darwin_arm64/libGanlib.a']
    build = HERE/'build'; build.mkdir()
    def command(label, args):
        remaining = min(30., deadline-time.monotonic()-120.)
        require(remaining > 0, 'no budget for '+label)
        with (build/(label+'.log')).open('xb') as log:
            sp.run(list(map(str,args)), cwd=build, stdout=log, stderr=sp.STDOUT,
                   check=True, timeout=remaining)
    base = ['gfortran', '-O2', '-ffp-contract=off', ROOT/'src/DRAGON.o']
    command('control_link', [*base, *objects, *libraries, '-o', build/'Dragon_control'])
    control_hash = sha(build/'Dragon_control')
    dump(build/'control_identity.json', dict(actual=control_hash, expected=DRAGON_SHA))
    require(control_hash == DRAGON_SHA, 'unmodified control does not reproduce repaired runtime')
    gan = ROOT/'Ganlib/lib/Darwin_arm64'; lib = ROOT/'lib/Darwin_arm64'
    command('compile', ['gfortran','-O2','-march=native','-ffp-contract=off','-g','-fPIC','-frecord-marker=4',
        '-I'+str(gan/'modules'), '-I'+str(lib/'modules'), '-J'+str(build),
        '-c', HERE/'LIBDRA.f', '-o', build/'LIBDRA.o'])
    candidate = build/'Dragon_linear_temperature'
    command('candidate_link', [*base, *objects, build/'LIBDRA.o', *libraries, '-o', candidate])
    dump(build/'candidate_identity.json', dict(sha256=sha(candidate), change='LIBDRA NOTX=3 -> 1 only'))
    mat = HERE/'material'; mat.mkdir()
    for name in ('Fe56Tone650.c2m', 'material.x2m'):
        shutil.copyfile(PREP/name, mat/name)
    for name in ('rnr_cc.c2m', 'rnr_interpol.c2m', 'geometry.dat'):
        shutil.copyfile(assets[name], mat/name)
    binary = PREVIOUS/'import/DLIB_370_bin'
    require(sha(binary) == '54a86e4a7b9dacfce6c94bf14c1ba506b6a8acaa6663b363c98ba5266e372bbe', 'candidate Ganlib input changed')
    shutil.copyfile(binary, mat/'DLIB_FE56')
    (mat/'DLIB8R1_370').symlink_to(assets['full_library'])
    staged = {str(p): sha(p) for p in mat.iterdir() if p.is_file()}
    dump(HERE/'staged_inputs.json', staged)
    remaining = deadline-time.monotonic()-120.
    require(remaining > 0, 'no material budget remains')
    print('MATERIAL_START', dt.datetime.now(dt.timezone.utc).isoformat(), flush=True)
    bounded.run(candidate, mat/'material.x2m', mat/'material.log', remaining)
    print('MATERIAL_END', dt.datetime.now(dt.timezone.utc).isoformat(), flush=True)
    dump(HERE/'comparison.json', compare_material(mat))
    dump(HERE/'material_review.json', api['material_review'](mat))
    verify(pins); verify(staged)
    require(time.monotonic() < deadline, 'total deadline exceeded')
    dump(HERE/'completed.json', dict(status='COMPLETE_PENDING_INDEPENDENT_REVIEW',
        production_accepted=False, transport_solves=0, inputs_unchanged=True, retries=0,
        limits=['First-order interpolation affects all LIBDRA nuclides.',
                'One material state only; no k or CE accuracy result.',
                'Fe56 positivity does not imply full macro consistency or interpolation accuracy.']))


def controller():
    start = time.monotonic(); now = dt.datetime.now(dt.timezone.utc)
    with (HERE/'attempt.lock').open('x') as f: f.write(now.isoformat()+'\n')
    state = dict(status='RUNNING', authorization='User explicitly approved this NEW one-time 900-second private linear-temperature material comparison.',
        started_utc=now.isoformat(), deadline_utc=(now+dt.timedelta(seconds=900)).isoformat(),
        total_budget_seconds=900, postcheck_reserve_seconds=120, retries=0, supervisor_pid=os.getpid())
    dump(HERE/'authorization.json', state)
    child = watchdog = write_fd = None
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT): signal.signal(sig, signal.default_int_handler)
    try:
        with (HERE/'controller.log').open('xb') as log:
            child = sp.Popen([sys.executable, '-B', str(Path(__file__)), '--worker', str(start+900)],
                cwd=HERE, stdout=log, stderr=sp.STDOUT, start_new_session=True,
                env={**{k:v for k,v in os.environ.items() if not k.startswith('DYLD_')}, 'OMP_NUM_THREADS':'1'})
            state['worker_pid'] = child.pid
            read_fd, write_fd = os.pipe()
            watchdog = bounded.start_liveness_watchdog(read_fd, child.pid, 5)
            os.close(read_fd)
            (HERE/'run_status.json').write_text(json.dumps(state, indent=2)+'\n')
            try:
                rc = child.wait(timeout=max(.001, start+900-time.monotonic()))
                state.update(status='COMPLETE_PENDING_INDEPENDENT_REVIEW' if rc == 0 else 'FAILED_NO_RETRY', returncode=rc)
            except sp.TimeoutExpired:
                bounded.terminate_group(child)
                state.update(status='TIMEOUT_NO_RETRY', returncode=child.returncode)
    except BaseException:
        if child is not None: bounded.terminate_group(child)
        state['status'] = 'SUPERVISOR_FAILURE_NO_RETRY'
        traceback.print_exc()
    finally:
        if watchdog is not None: bounded.finish_liveness_watchdog(write_fd, watchdog)
        state.update(elapsed_s_including_cleanup=time.monotonic()-start,
                     finished_utc=dt.datetime.now(dt.timezone.utc).isoformat())
        (HERE/'run_status.json').write_text(json.dumps(state, indent=2)+'\n')
        with (HERE/'result.sha256').open('x') as f:
            for p in sorted(HERE.rglob('*')):
                if p.is_file() and not p.is_symlink() and p.name != 'result.sha256':
                    f.write(f'{sha(p)}  {p.relative_to(HERE)}\n')
    print(json.dumps(state), flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--worker': worker(float(sys.argv[2]))
    else:
        require(len(sys.argv) == 1, 'unexpected arguments')
        controller()
