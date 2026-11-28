"""Prepare a new repaired bootstrap without radial or axial transport."""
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
VERIFIED = OUT.parent / 'd4a-scattering-export-fixed-20260924'
RELEASE = OUT.parent / 'd4a-corrected-closed0-runtime-release-20260920'
CLEAN = Path('${TMPDIR}/spot-cf469c8-clean.xZIfZa')
sys.path.insert(0, str(ROOT / 'validation/iterative'))
from run_bounded_dragon import run

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    if (OUT / 'Dragon').exists() or (OUT / 'preparation.json').exists():
        raise SystemExit('fresh preparation only')
    subprocess.run(['shasum','-a','256','-c','result.sha256'], cwd=VERIFIED,
                   check=True, stdout=subprocess.DEVNULL, timeout=10)
    subprocess.run(['sh', str(ROOT/'validation/iterative/check_d4a_closed0_release.sh'),
                    '--verify', str(RELEASE)], check=True, timeout=15)
    prior = json.loads((VERIFIED/'input_identity.json').read_text())
    for name, expected in prior.items():
        assert sha(Path(name)) == expected, name
    source = {
        'Dragon': OUT.parent/'d4a-scattering-fix-probe-20260923/Dragon_scattering_probe',
        'd4a_seed_axial.xsm': VERIFIED/'axial.xsm',
        'initial_axial_track.xsm': VERIFIED/'track.xsm',
        'initial_axial_macrolib.xsm': VERIFIED/'macro.xsm',
        'basis_reference.xsm': VERIFIED/'basis.xsm',
        'd4a_snapshots.xsm': RELEASE/'d4a_snapshots.xsm',
        'initial_radial_track.bin': RELEASE/'initial_radial_track.bin',
        'route_contract.xsm': RELEASE/'route_contract.xsm',
        'SpotRefR64.c2m': ROOT/'data/SpotRefR64.c2m',
        'SpotPlaneR64.c2m': ROOT/'data/SpotPlaneR64.c2m',
        'd4a_refresh_r64.x2m': ROOT/'validation/iterative/d4a_refresh_r64.x2m',
        'run_bounded_dragon.py': ROOT/'validation/iterative/run_bounded_dragon.py',
        'b2i_seal_bootstrap': CLEAN/'validation/iterative/b2i_seal_bootstrap',
        'prepare_r64_next_projected': CLEAN/'validation/iterative/prepare_r64_next_projected',
    }
    assert sha(source['Dragon']) == '873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef'
    identities = {str(path): sha(path) for path in source.values()}
    for name, path in source.items():
        shutil.copy2(path, OUT/name)
        assert sha(OUT/name) == identities[str(path)]
        assert not os.path.samefile(path, OUT/name)
    identities.update(prior)
    os.environ['OMP_NUM_THREADS'] = '1'
    start = time.monotonic()
    run(OUT/'Dragon', OUT/'prepare_seed.x2m', OUT/'prepare_seed.log', 10)
    assert '>|D4A-SCATTERING-SEED-PREPARED-NO-TRANSPORT' in (OUT/'prepare_seed.log').read_text()
    gan = ROOT/'Ganlib/lib/Darwin_arm64'
    subprocess.run(['gfortran','-O0','-g','-fcheck=all','-ffp-contract=off',
                    '-I'+str(gan/'modules'),str(OUT/'check_seed.f90'),str(gan/'libGanlib.a'),
                    '-lstdc++','-o',str(OUT/'check_seed')], check=True, timeout=15)
    check = subprocess.run(['./check_seed'], cwd=OUT, capture_output=True, text=True, timeout=10)
    (OUT/'check_seed.log').write_text(check.stdout+check.stderr)
    check.check_returncode()
    # Raw TYPE-K guesses must not be sealable as completed TYPE-S responses.
    negative = subprocess.run(['./b2i_seal_bootstrap','d4a_seed_axial.xsm',
        'initial_axial_track.xsm','d4a_seed_snapshots.xsm','route_contract.xsm',
        'must_not_exist_ax.xsm','must_not_exist_snap.xsm'], cwd=OUT,
        capture_output=True, text=True, timeout=10)
    (OUT/'b2i_raw_guess_refusal.log').write_text(negative.stdout+negative.stderr)
    assert negative.returncode != 0 and 'SPOT-R64 B2I STATUS 1' in negative.stdout
    assert not (OUT/'must_not_exist_ax.xsm').exists()
    assert not (OUT/'must_not_exist_snap.xsm').exists()
    assert all(sha(Path(name)) == expected for name,expected in identities.items())
    report = {'status':'PREPARED_NOT_CLOSED0', 'transport_solves_started':0,
              'postprocess_cap_seconds':10, 'elapsed_seconds':time.monotonic()-start,
              'raw_guess_false_seal_rejected_without_outputs':True,
              'source_inputs_unchanged':True, 'source_hashes':identities,
              'next':'one separately budgeted three-plane TYPE-S refresh, then strict B2I'}
    (OUT/'preparation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_hashes'},indent=2))

if __name__ == '__main__':
    main()
