"""Prepare the verified 12-cell seed; postprocessing only, no FLU/ASM solve."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
OLD = OUT.parent / 'd4a-scattering-bootstrap-prepared-20260924'
MESH = OUT.parent / 'd4a-scattering-axial-mesh12-run-20260925'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(directory, manifest):
    subprocess.run(['shasum', '-a', '256', '-c', manifest], cwd=directory,
                   check=True, stdout=subprocess.DEVNULL, timeout=10)


def main():
    if (OUT / 'Dragon').exists() or (OUT / 'preparation.json').exists():
        raise SystemExit('fresh preparation only; no overwrite or retry')
    verify(OLD, 'prepared_inputs.sha256')
    verify(MESH, 'result.sha256')
    payload = {}
    for line in (OLD / 'prepared_inputs.sha256').read_text().splitlines():
        expected, name = line.split()
        assert Path(name).name == name
        if name != 'd4a_seed_snapshots.xsm':
            payload[name] = OLD / name
    payload.update({
        'd4a_seed_axial.xsm': MESH / 'case12/axial.xsm',
        'initial_axial_track.xsm': MESH / 'case12/track.xsm',
        'initial_axial_macrolib.xsm': MESH / 'case12/macro.xsm',
        'basis_reference.xsm': MESH / 'case12/basis.xsm',
    })
    sources = dict(payload)
    for name in ('prepare_seed.x2m', 'check_seed', 'check_seed.f90'):
        sources[name] = OLD / name
    identities = {str(path): sha(path) for path in sources.values()}
    for name, path in sources.items():
        shutil.copy2(path, OUT / name)
        assert sha(OUT / name) == identities[str(path)]
        assert not os.path.samefile(path, OUT / name)
    assert sha(OUT / 'Dragon') == '873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef'
    sys.path.insert(0, str(OUT))
    from run_bounded_dragon import run
    os.environ['OMP_NUM_THREADS'] = '1'
    start = time.monotonic()
    run(OUT / 'Dragon', OUT / 'prepare_seed.x2m', OUT / 'prepare_seed.log', 10)
    log = (OUT / 'prepare_seed.log').read_text()
    assert '>|D4A-SCATTERING-SEED-PREPARED-NO-TRANSPORT' in log
    assert 'normal end of execution for dragon' in log
    with (OUT / 'check_seed.log').open('x') as output:
        subprocess.run(['./check_seed'], cwd=OUT, stdout=output,
                       stderr=subprocess.STDOUT, check=True, timeout=10)
    negative = subprocess.run(['./b2i_seal_bootstrap', 'd4a_seed_axial.xsm',
        'initial_axial_track.xsm', 'd4a_seed_snapshots.xsm', 'route_contract.xsm',
        'must_not_exist_ax.xsm', 'must_not_exist_snap.xsm'], cwd=OUT,
        capture_output=True, text=True, timeout=10)
    with (OUT / 'b2i_raw_guess_refusal.log').open('x') as output:
        output.write(negative.stdout + negative.stderr)
    assert negative.returncode != 0 and 'SPOT-R64 B2I STATUS 1' in negative.stdout
    assert not (OUT / 'must_not_exist_ax.xsm').exists()
    assert not (OUT / 'must_not_exist_snap.xsm').exists()
    assert all(sha(Path(path)) == expected for path, expected in identities.items())
    assert all(sha(OUT / name) == identities[str(path)] for name, path in sources.items())
    verify(OLD, 'prepared_inputs.sha256')
    verify(MESH, 'result.sha256')
    report = {
        'status': 'PREPARED_NOT_CLOSED0', 'axial_cells': 12,
        'physical_snapshot_zones': 3, 'transport_solves_started': 0,
        'automatic_retries': 0, 'postprocess_cap_seconds': 10,
        'elapsed_seconds': time.monotonic() - start,
        'raw_guess_false_seal_rejected_without_outputs': True,
        'source_inputs_unchanged': True, 'source_hashes': identities,
        'next_physical_compute_authorized': False,
        'next': 'Separately approve three new TYPE-S responses to this seed, then B2I/B2J; no next Picard map.'}
    with (OUT / 'preparation.json').open('x') as output:
        json.dump(report, output, indent=2)
        output.write('\n')
    names = sorted([*payload, 'd4a_seed_snapshots.xsm'])
    with (OUT / 'prepared_inputs.sha256').open('x') as output:
        for name in names:
            output.write(f'{sha(OUT / name)}  {name}\n')
    print(json.dumps({key: value for key, value in report.items()
                      if key != 'source_hashes'}, indent=2))


if __name__ == '__main__':
    main()
