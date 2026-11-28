"""Read-only saved-state verification and evidence manifest; no transport."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

OUT = Path(__file__).resolve().parent
OLD = OUT.parent / 'd4a-scattering-fix-probe-20260923'
PREVIOUS = OUT.parent / 'd4a-scattering-fix-probe90-20260924'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    receipt = OUT / 'saved_verification.json'
    if receipt.exists():
        raise SystemExit('verification receipt already exists')
    status = json.loads((OUT / 'experiment_status.json').read_text())
    assert status['classification'] == 'AXIAL_SOLVE_COMPLETE_NOT_A_COUPLED_FIXED_POINT'
    identities = json.loads((OUT / 'input_identity.json').read_text())
    for path in OUT.glob('*.xsm'):
        identities[str(path)] = sha(path)
    assert sha(OUT / 'system.xsm') == sha(OLD / 'case3/system.xsm')
    assert sha(OUT / 'track.xsm') == sha(OLD / 'case3/track.xsm')
    for path, expected in identities.items():
        assert sha(Path(path)) == expected, path
    for name, args in [
        ('mesh_check', ['./check_mesh', '../d4a-scattering-fix-probe-20260923/case3/system.xsm',
                        'system.xsm', 'track.xsm', 'axial.xsm']),
        ('saved_axial_check', ['./check_saved_axial']),
    ]:
        checked = subprocess.run(args, cwd=OUT, capture_output=True, text=True, timeout=10)
        (OUT / (name + '.log')).write_text(checked.stdout + checked.stderr)
        checked.check_returncode()
    log = (OUT / 'solve.log').read_text()
    previous_log = (PREVIOUS / 'solve.log').read_text()
    def line(text, prefix):
        found = [value.strip() for value in text.splitlines() if value.strip().startswith(prefix)]
        assert len(found) == 1, (prefix, len(found))
        return found[0]
    outer = line(log, 'FLU2DR-TERM OUTER-GATE=PASS')
    inner = line(log, 'FLU2DR-TERM INNER-TERMINAL')
    assert outer == line(previous_log, 'FLU2DR-TERM OUTER-GATE=PASS')
    assert inner == line(previous_log, 'FLU2DR-TERM INNER-TERMINAL')
    solver_k = float(re.search(r'KEFF=\s*(\S+)', outer).group(1))
    readback = (OUT / 'saved_axial_check.log').read_text()
    saved_k = float(line(readback, 'SAVED-K64').split()[1])
    assert saved_k == solver_k
    fractions = list(map(float, line(readback, 'NU-FISSION-FRACTIONS').split()[1:]))
    logged = list(map(float, line(log, 'SPORATE NU-FISSION-FRACTIONS').split()[2:]))
    assert fractions == logged
    for path, expected in identities.items():
        assert sha(Path(path)) == expected, path
    result = {
        'classification': 'SAVED_AXIAL_VERIFIED_NOT_COUPLED_FIXED_POINT',
        'k64': saved_k, 'outer_terminal': outer, 'inner_terminal': inner,
        'same_terminal_records_as_previous_log': True,
        'system_track_bitwise_equal_to_independently_audited_30s_assembly': True,
        'read_only_input_and_output_identities_unchanged': True,
        'nu_fission_fractions': fractions,
        'transport_started_by_verification': False,
        'scope': 'frozen map-9 radial response; no claim of online Picard or CE accuracy',
        'checked_file_hashes': identities,
    }
    receipt.write_text(json.dumps(result, indent=2) + '\n')
    with (OUT / 'result.sha256').open('x') as stream:
        for path in sorted(OUT.iterdir()):
            if path.is_file() and path.name != 'result.sha256':
                stream.write(f'{sha(path)}  {path.name}\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'checked_file_hashes'}, indent=2))

if __name__ == '__main__':
    main()
