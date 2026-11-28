"""Read saved repaired map 3 with the unchanged Ganlib-only offspace reader."""
from pathlib import Path
import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
WORK = OUT.parent / 'd4a-scattering-mesh12-picard-map3-20260926'
HOST = Path('${TMPDIR}/diagnose_d4a_radial_offspace')
TEST = ROOT / 'validation/iterative/test_d4a_radial_offspace.py'
SOURCE = ROOT / 'validation/iterative/diagnose_d4a_radial_offspace.f90'
PINS = {
    WORK / 'result.sha256': '4b2a6d45e3d65998a739252ef694b98c88e8e20b7e1d7bdedc007f2ee8c0917d',
    HOST: '5910fb352dbda8ea798da0b975e7407fc3292fc0a7a4c345d7b92e77fb2d6285',
    TEST: '1c86b792dbbc0433c8549a8e2d67e34c9aab0f0976e3ee023b67aeac8928ac60',
    SOURCE: '5da7955c649aa1bad61b9a2a33046639518fc43b9c284e5db50dfb5cd7b17687',
}

def verify_pins():
    for path, expected in PINS.items():
        with path.open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == expected, path

def checked(args, cwd, log):
    start = time.monotonic()
    with (OUT / log).open('x') as stream:
        subprocess.run([str(x) for x in args], cwd=cwd, check=True, timeout=10,
                       stdout=stream, stderr=subprocess.STDOUT)
    return time.monotonic() - start

assert not (OUT / 'summary.json').exists()
verify_pins()
assert sys.argv[1:] in ([], ['--audit-only'])
if sys.argv[1:] == ['--audit-only']:
    # Resume only aggregation of the already extracted CSV, never its reader.
    elapsed = None
    checked(['shasum', '-a', '256', '-c', 'result.sha256'], WORK, 'manifest_audit.log')
else:
    checked(['shasum', '-a', '256', '-c', 'result.sha256'], WORK, 'manifest_before.log')
    checked([sys.executable, TEST, HOST], OUT, 'synthetic_tests.log')
    elapsed = checked([HOST, '.', '3', OUT / 'map3'], WORK, 'extractor.log')
    checked(['shasum', '-a', '256', '-c', 'result.sha256'], WORK, 'manifest_after.log')
verify_pins()

def sequential_sum(values):
    # Python 3.12+ sum(float) uses a different, more accurate accumulation.
    # Explicit additions replay this O0 Fortran reader's operation order.
    total = 0.0
    for value in values:
        total = total + value
    return total

with (OUT / 'map3_groups.csv').open() as stream:
    rows = list(csv.DictReader(stream))
assert [(int(r['epoch']), int(r['plane']), int(r['group'])) for r in rows] == [
    (3, p, g) for p in range(1, 4) for g in range(1, 371)]
for row in rows:
    assert all(math.isfinite(float(v)) for v in row.values())
    n, e = float(row['weighted_norm2']), float(row['offspace_norm2'])
    assert n > 0 and e >= 0
    assert float(row['relative_offspace']) == math.sqrt(e / n)

text = (OUT / 'map3_summary.txt').read_text()
planes = []
for p in range(1, 4):
    match = re.search(r'epoch=3 plane=' + str(p) +
        r' height=\s*(\S+) norm2=\s*(\S+) error2=\s*(\S+) relative_offspace=\s*(\S+)', text)
    assert match is not None
    h, n, e, ratio = map(float, match.groups())
    local = [r for r in rows if int(r['plane']) == p]
    # Repeat the reader's stored arithmetic order; this adds no tolerance.
    assert n == sequential_sum(float(r['weighted_norm2']) for r in local)
    assert e == sequential_sum(float(r['offspace_norm2']) for r in local)
    assert ratio == math.sqrt(e / n)
    planes.append({'plane': p, 'height': h, 'norm2': n, 'error2': e, 'ratio': ratio})
match = re.search(r'epoch=3 overall_norm2=\s*(\S+) overall_error2=\s*(\S+) overall_relative_offspace=\s*(\S+)', text)
assert match is not None
n, e, ratio = map(float, match.groups())
assert n == sequential_sum(p['height'] * p['norm2'] for p in planes)
assert e == sequential_sum(p['height'] * p['error2'] for p in planes)
assert ratio == math.sqrt(e / n)
maximum = max(rows, key=lambda r: float(r['relative_offspace']))
result = {
    'classification': 'DIAGNOSTIC_ONLY_REPORTED_ONLY',
    'epoch': 3, 'map_result_sha256': PINS[WORK / 'result.sha256'],
    'extractor_elapsed_seconds': elapsed, 'planes': planes,
    'overall_ratio': ratio, 'maximum_bin': maximum,
    'bin_count': len(rows), 'all_ratios_and_sums_replayed_exactly': True,
    'source_and_saved_map_unchanged': True,
    'transport_or_compile_performed': False,
    'audit_note': 'Initial post-extraction assertion used Python compensated sum, which differs from Fortran sequential addition; only the CSV audit was resumed with explicit additions. No extraction or transport was repeated; elapsed is unavailable after the initial audit exception.',
    'input_pins': {str(p): value for p, value in PINS.items()},
    'scope': 'W-H integrated-flux offspace norm; not a k/response error bound, rank acceptance or Picard gate',
}
with (OUT / 'summary.json').open('x') as stream:
    json.dump(result, stream, indent=2)
    stream.write('\n')
print(json.dumps(result, indent=2))
