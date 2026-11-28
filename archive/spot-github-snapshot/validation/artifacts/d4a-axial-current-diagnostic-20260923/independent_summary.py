"""Independent CSV arithmetic replay; diagnostic only, no tolerance gate."""
import csv
import hashlib
import json
import math
from pathlib import Path
import struct

here = Path(__file__).resolve().parent
source = here / 'map8_axial_current.csv'
with source.open() as stream:
    rows = list(csv.DictReader(stream))
assert [(int(r['plane']), int(r['group'])) for r in rows] == [
    (p, g) for p in range(1, 4) for g in range(1, 371)]
for row in rows:
    n, d, saved, found = (float(row[k]) for k in (
        'numerator', 'denominator', 'saved_leak', 'recomputed_leak'))
    assert all(math.isfinite(float(v)) for v in row.values())
    assert d != 0 and n/d == found
    assert found-saved == float(row['leak_difference'])
    assert int(row['bitwise_equal']) == int(struct.pack('d', found) == struct.pack('d', saved))
    assert ((float(row['high_current'])-float(row['low_current']))-n ==
            float(row['face_integral_difference']))
    assert int(row['snapshot']) == int(row['plane'])  # actual map-8 identity mapping

unique = rows[:370]
for g in range(370):
    floors = [rows[g+p*370] for p in range(3)]
    for name in ('group_numerator', 'bottom_outflow', 'top_outflow',
                 'telescoping_difference', 'bottom_negative_outflow_regions',
                 'top_negative_outflow_regions'):
        assert all(r[name] == floors[0][name] for r in floors)
    # Python >=3.12 sum uses compensated float summation. Replay the saved
    # Fortran sequential order explicitly; use fsum only for reported totals.
    n = 0.0
    for r in floors:
        n += float(r['numerator'])
    bottom, top = float(floors[0]['bottom_outflow']), float(floors[0]['top_outflow'])
    assert n == float(floors[0]['group_numerator'])
    assert n-(bottom+top) == float(floors[0]['telescoping_difference'])
    assert bottom == -float(floors[0]['low_current'])
    assert top == float(floors[2]['high_current'])
    for p in (0, 1):
        assert floors[p]['high_current'] == floors[p+1]['low_current']

relative = []
for r in unique:
    scale = abs(float(r['bottom_outflow']))+abs(float(r['top_outflow']))
    relative.append(None if scale == 0 else abs(float(r['telescoping_difference']))/scale)
summary = {
    'status': 'DIAGNOSTIC_ONLY / REPORTED_ONLY',
    'csv_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'row_count': len(rows),
    'bitwise_equal': sum(int(r['bitwise_equal']) for r in rows),
    'max_abs_leak_difference': max(abs(float(r['leak_difference'])) for r in rows),
    'max_abs_telescoping_difference': max(abs(float(r['telescoping_difference'])) for r in unique),
    'max_telescope_relative_to_absolute_end_outflows': max(v for v in relative if v is not None),
    'undefined_telescoping_scales': sum(v is None for v in relative),
    'negative_bottom_regions': sum(int(r['bottom_negative_outflow_regions']) for r in unique),
    'negative_top_regions': sum(int(r['top_negative_outflow_regions']) for r in unique),
    'nonpositive_flux_regions': sum(int(r['nonpositive_flux_regions']) for r in rows),
    'bottom_outflow': math.fsum(float(r['bottom_outflow']) for r in unique),
    'top_outflow': math.fsum(float(r['top_outflow']) for r in unique),
    'all_floor_numerators': math.fsum(float(r['numerator']) for r in rows),
    'floor_numerators': [math.fsum(float(r['numerator']) for r in rows if int(r['plane']) == p)
                         for p in range(1, 4)],
    'negative_floor_numerators': sum(float(r['numerator']) < 0 for r in rows),
    'internal_face_bitwise_equal_count': 2*370,
}
print(json.dumps(summary, indent=2))
