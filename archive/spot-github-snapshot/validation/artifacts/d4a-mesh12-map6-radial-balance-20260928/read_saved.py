"""One transport-free read of completed CLOSED/6's returned radial equation."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path('${SPOT_ROOT}')
OUT = Path(__file__).resolve().parent
WORK = ROOT / 'validation/artifacts/d4a-scattering-mesh12-picard-map6-20260927'
OLD = ROOT / 'validation/artifacts/d4a-radial-balance-diagnostic-20260923'
PINS = {
    WORK / 'candidate_radial.xsm': '2c366d9a4380933eee6979d895f5583781501ddbe0576e36b2853f3b59c7724d',
    WORK / 'result.sha256': '77c3f6b33cc3d5ccfd72afcef9dc5eca4f3d58dbbe5a16d2ac7a71f2bae40d5b',
    ROOT / 'validation/iterative/diagnose_d4a_radial_balance.f90': 'e45edabcfe5c2030fa4427847744bc513a535a6d4e05cca8bebb7e852373a14f',
    OLD / 'diagnose_d4a_radial_balance': 'e8e4f2cf39396823794587c5f742e9058a89671aa360d11b0b712a506873b23a',
    OLD / 'independent_summary.py': '66bd9efd12fe3721a9646145432f3ce8e219c110185e9a38aaf4c553fee61a7d',
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_inputs():
    for path, expected in PINS.items():
        assert digest(path) == expected, str(path)
    entries = [line.split(None, 1) for line in (WORK / 'result.sha256').read_text().splitlines()]
    assert [h for h, p in entries if p.strip() == 'candidate_radial.xsm'] == [PINS[WORK / 'candidate_radial.xsm']]


def exclusive(name, text):
    with (OUT / name).open('x') as stream:
        stream.write(text)


def main():
    assert sorted(p.name for p in OUT.iterdir()) == ['read_saved.py'], 'REFUSE existing output'
    verify_inputs()
    exclusive('inputs.sha256', ''.join(f'{h}  {p}\n' for p, h in PINS.items()))
    started = time.monotonic()
    try:
        run = subprocess.run([str(OLD / 'diagnose_d4a_radial_balance'),
                              'candidate_radial.xsm', str(OUT / 'radial_balance.csv')],
                             cwd=WORK, capture_output=True, text=True, timeout=10)
        exclusive('reader.log', run.stdout + run.stderr)
        assert run.returncode == 0, 'read-only extraction refused'
        assert 'SOURCE_EPOCH=6 ' in run.stdout
        check = subprocess.run([sys.executable, str(OLD / 'independent_summary.py'),
                                str(OUT / 'radial_balance.csv')],
                               capture_output=True, text=True, timeout=10)
        exclusive('independent_summary.json' if check.returncode == 0 else 'checker_failure.log',
                  check.stdout + check.stderr)
        assert check.returncode == 0, 'CSV arithmetic check failed'
        result = json.loads(check.stdout)
        assert result['rows'] == 1110
        assert all(p['boundary_net'] == 0 for p in result['planes'])
    finally:
        verify_inputs()
    exclusive('read_receipt.json', json.dumps({
        'classification': 'DIAGNOSTIC_ONLY_NO_PHYSICS_OR_CONVERGENCE_ACCEPTANCE',
        'elapsed_seconds': time.monotonic() - started,
        'source_epoch': 6, 'source_work': str(WORK),
        'inputs_unchanged': True, 'transport_runs': 0, 'compilations': 0,
        'arithmetic_replay_rows': result['rows'],
        'limitations': ['BC zero is an identity, not independent ray accounting',
                        'FLUBAL64 already enforces group balance',
                        'net removal is not independently reconstructed absorption',
                        'not a 3D local balance or accuracy test'],
    }, indent=2) + '\n')
    files = sorted(p for p in OUT.iterdir() if p.is_file())
    exclusive('result.sha256', ''.join(f'{digest(p)}  {p.name}\n' for p in files))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
