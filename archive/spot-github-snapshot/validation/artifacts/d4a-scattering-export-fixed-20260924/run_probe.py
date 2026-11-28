"""One newly approved 90-second run of the export-fixed axial deck."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
OLD = OUT.parent / 'd4a-scattering-fix-probe-20260923'
PREVIOUS = OUT.parent / 'd4a-scattering-fix-probe90-20260924'
SOURCE = OUT.parent / 'd4a-corrected-material-rank2-series-from-map8-restart-20260923/map-001.portable'
CANDIDATE = OLD / 'Dragon_scattering_probe'
EXPECTED = '873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef'
sys.path.insert(0, str(ROOT / 'validation/iterative'))
from run_bounded_dragon import run

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    if any((OUT / name).exists() for name in ('experiment_status.json', 'solve.log', 'probe.x2m')):
        raise SystemExit('no overwrite or automatic retry')
    previous = json.loads((OLD / 'input_identity.json').read_text())
    identities = {**previous['protected'], **previous['sources_inputs']}
    identities[str(CANDIDATE)] = EXPECTED
    for path, expected in identities.items():
        if sha(Path(path)) != expected:
            raise SystemExit('identity mismatch: ' + path)
    subprocess.run(['shasum', '-a', '256', '-c', 'result.sha256'],
                   cwd=SOURCE, check=True, stdout=subprocess.DEVNULL, timeout=10)
    inputs = {'radial.xsm': 'candidate_radial.xsm', 'basis.xsm': 'basis_reference.xsm',
              'macro.xsm': 'initial_axial_macrolib.xsm', 'reference.xsm': 'candidate_system.xsm'}
    for dest, name in inputs.items():
        if (OUT / dest).exists():
            raise SystemExit('input destination already exists')
        shutil.copyfile(SOURCE / name, OUT / dest)
        identities[str(OUT / dest)] = sha(SOURCE / name)
    fixed = PREVIOUS / 'probe_export_fixed.x2m'
    # Verify that the prepared correction changes only comments and two duplicate exports.
    def active(path):
        return [line for line in path.read_text().splitlines() if not line.startswith('*')]
    expected = active(PREVIOUS / 'probe.x2m')
    for line in ('SYS_OUT := SYS ;', 'TRK_OUT := TRK ;'):
        assert expected.count(line) == 2
        expected.pop(len(expected) - 1 - expected[::-1].index(line))
    assert active(fixed) == expected
    shutil.copyfile(fixed, OUT / 'probe.x2m')
    identities[str(fixed)] = sha(fixed)
    identities[str(OUT / 'probe.x2m')] = sha(OUT / 'probe.x2m')
    (OUT / 'input_identity.json').write_text(json.dumps(identities, indent=2) + '\n')
    status = {'classification': 'INCOMPLETE', 'wall_limit_seconds': 90,
              'automatic_retries': 0, 'separately_authorized_export_fix_run': True,
              'scope': 'frozen map-9 radial, rank-2, 3-cell SCAT3 axial; NOT PICARD',
              'candidate_sha256': EXPECTED,
              'changes_from_previous_run': 'remove duplicate post-FLU SYS_OUT/TRK_OUT exports only'}
    os.environ['OMP_NUM_THREADS'] = '1'
    os.environ['GFORTRAN_UNBUFFERED_ALL'] = 'y'
    start = time.monotonic()
    try:
        run(CANDIDATE, OUT / 'probe.x2m', OUT / 'solve.log', 90)
        log = (OUT / 'solve.log').read_text(errors='replace')
        for marker in ('FLU2DR-TERM OUTER-GATE=PASS', 'FLU2DR-TERM INNER-TERMINAL',
                       '>|D4A-AXIAL-MESH-DIAGNOSTIC-COMPLETE'):
            if log.count(marker) != 1:
                raise RuntimeError('missing/duplicate completion marker: ' + marker)
        if not (OUT / 'axial.xsm').is_file():
            raise RuntimeError('missing exported axial state')
        status['classification'] = 'AXIAL_SOLVE_COMPLETE_NOT_A_COUPLED_FIXED_POINT'
    except BaseException as exc:
        status['failure'] = str(exc)
        raise
    finally:
        status['elapsed_seconds'] = time.monotonic() - start
        status['all_protected_and_input_identities_unchanged'] = all(
            sha(Path(path)) == expected for path, expected in identities.items())
        (OUT / 'experiment_status.json').write_text(json.dumps(status, indent=2) + '\n')
        print(json.dumps(status), flush=True)
        if not status['all_protected_and_input_identities_unchanged']:
            raise RuntimeError('protected/input identity changed')

if __name__ == '__main__':
    main()
