"""One-off binary saved-array audit; no solver, compilation, or fitted tolerance."""
from pathlib import Path
import hashlib
import json
import math
import struct

HERE = Path(__file__).resolve().parent


def records(data):
    """Flat LCMEXP binary records, as defined in GANLIB lcm_c.c.

    Dictionaries and lists are deliberately unsupported except the flat root
    list exported directly from FLUX64. Names can contain garbage after NUL.
    """
    pos, result = 0, []
    while pos < len(data):
        assert pos + 16 <= len(data)
        level, namelen, kind, length = struct.unpack_from('<4i', data, pos)
        pos += 16
        if level == -1:
            assert (namelen, kind, length) == (0, 0, 0) and pos == len(data)
            break
        assert level == 1 and namelen in (0, 12) and length >= 0
        name = data[pos:pos+namelen].split(b'\0')[0].decode('ascii').rstrip()
        pos += namelen
        if kind == 3:
            assert pos + 4*length <= len(data)
            sizes = struct.unpack_from(f'<{length}i', data, pos)
            assert all(n == 4 for n in sizes)
            pos += 4*length
            values = data[pos:pos+sum(sizes)].decode('ascii')
            pos += sum(sizes)
        else:
            assert kind in (1, 2, 4, 5, 6)
            fmt = {1: 'i', 2: 'f', 4: 'd', 5: 'i', 6: 'f'}[kind]
            count = length * (2 if kind == 6 else 1)
            size = struct.calcsize(fmt) * count
            assert pos + size <= len(data)
            values = struct.unpack_from(f'<{count}{fmt}', data, pos)
            pos += size
        result.append((name, kind, length, values))
    assert pos == len(data)
    return result


def self_check():
    def record(name, kind, fmt, values):
        name = name.encode('ascii') + b'\0'
        name = (name + b'!'*12)[:12]
        return struct.pack('<4i', 1, 12, kind, len(values)) + name + struct.pack(fmt, *values)
    fixture = record('I', 1, '<2i', (12, -7)) + record('R', 2, '<2f', (0.5, -0.25))
    fixture += record('D', 4, '<2d', (math.nextafter(1.0, 2.0), -0.0))
    fixture += struct.pack('<4i', -1, 0, 0, 0)
    parsed = records(fixture)
    assert parsed[0] == ('I', 1, 2, (12, -7))
    assert parsed[1] == ('R', 2, 2, (0.5, -0.25))
    assert struct.pack('<2d', *parsed[2][3]) == struct.pack('<2d', math.nextafter(1.0, 2.0), -0.0)
    anonymous = struct.pack('<4i2d', 1, 0, 4, 2, -3.0, 0.0)
    assert records(anonymous) == [('', 4, 2, (-3.0, 0.0))]
    for bad in (fixture[:-1], anonymous[:-1], struct.pack('<4i', 2, 0, 4, 0), struct.pack('<4i', 1, 0, 10, 1)):
        try:
            records(bad)
        except (AssertionError, struct.error):
            pass
        else:
            raise AssertionError('malformed/unsupported input accepted')


self_check()
target = HERE/'summary.json'
assert not target.exists()
track_rows = records((HERE/'track.bin').read_bytes())
track = {name: values for name, kind, length, values in track_rows}
assert len(track) == len(track_rows)
st = track['STATE-VECTOR']
nr, nf, ll4, ll5 = st[5], st[6], st[10], st[11]
u, w, area = track['U'], track['W'], track['AREA2D']
nq, nu = len(u), st[1]
assert (nr, nf, nq, ll4, ll5, nu) == (132, 12, 8, 4752, 1716, 7524)
assert all(math.isfinite(x) for x in (*u, *w, *area))
assert all(x > 0 for x in (*w, *area))
assert sum(x > 0 for x in u) == sum(x < 0 for x in u) == nq//2
assert track['NCODE'] == (1, 1) and track['ZCODE'] == (0.0, 0.0)
flux = records((HERE/'flux64.bin').read_bytes())
assert len(flux) == 370
assert all(name == '' and kind == 4 and length == nu for name, kind, length, vec in flux)
old_negative = {}
old_log = HERE.parent/'d4a-mesh12-map1-current-diagnostic-20260926/current.log'
for line in old_log.read_text().splitlines():
    if line.startswith('NEGATIVE-END bottom '):
        _, end, g, r, raw, weighted = line.split()
        old_negative[(int(g), int(r))] = float(raw)
assert len(old_negative) == 1285

incoming_nonzero = outgoing_negative = opposite_sign = 0
incoming_max = max_difference = max_relative_difference = 0.0
signed_groups, negative_angle_groups = set(), set()
reconstructed_negative = saved_negative = {}
saved_negative = {}
reconstructed_negative = {}
worst_angle = None
negative_angular_integral = 0.0
for group, (_, _, _, vec) in enumerate(flux, 1):
    assert all(math.isfinite(x) for x in vec)
    for region in range(nr):
        angles = vec[ll4+ll5+region*nq:ll4+ll5+(region+1)*nq]
        terms = []
        for n, psi in enumerate(angles):
            if u[n] > 0:
                incoming_nonzero += psi != 0.0
                incoming_max = max(incoming_max, abs(psi))
            else:
                if psi < 0:
                    outgoing_negative += 1
                    negative_angle_groups.add(group)
                    negative_angular_integral += area[region] * (-w[n]*u[n]) * (-psi)
                    if worst_angle is None or psi < worst_angle['psi']:
                        worst_angle = dict(group=group, radial=region+1, direction=n+1, mu=u[n], psi=psi)
            terms.append(w[n]*u[n]*psi)
        angular_current = math.fsum(terms)
        stored_current = vec[ll4+region*(nf+1)]
        delta = abs(angular_current-stored_current)
        scale = math.fsum(abs(x) for x in terms)
        max_difference = max(max_difference, delta)
        if scale != 0:
            max_relative_difference = max(max_relative_difference, delta/scale)
        if stored_current > 0:
            saved_negative[(group, region+1)] = -stored_current
            signed_groups.add(group)
        if angular_current > 0:
            reconstructed_negative[(group, region+1)] = -angular_current
        opposite_sign += (stored_current > 0) != (angular_current > 0)

assert saved_negative == old_negative
result = dict(
    classification='DIAGNOSTIC_ONLY_SAVED_MESH12_CLOSED1_NOT_MET',
    parser_self_checks='PASS',
    dimensions=dict(groups=370, radial_regions=nr, cells=nf, angles=nq, unknowns=nu),
    boundary_codes=list(track['NCODE']), albedos=list(track['ZCODE']),
    incoming_samples=370*nr*(nq//2), incoming_nonzero=incoming_nonzero,
    incoming_max_abs=incoming_max,
    outgoing_samples=370*nr*(nq//2), outgoing_negative_samples=outgoing_negative,
    outgoing_negative_groups=len(negative_angle_groups), worst_outgoing_sample=worst_angle,
    saved_negative_bottom_region_groups=len(saved_negative), saved_negative_bottom_groups=len(signed_groups),
    previous_GANLIB_reader_negative_bottom_values_bit_identical=True,
    reconstructed_negative_bottom_region_groups=len(reconstructed_negative),
    current_sign_disagreements=opposite_sign,
    max_abs_current_reconstruction_difference=max_difference,
    max_difference_over_abs_angular_term_sum=max_relative_difference,
    area_integrated_negative_outgoing_angular_contribution=negative_angular_integral,
    limits='Bottom face only. Full angle-resolved interior/top fields are not saved. Reconstructed angular sum and saved current use different operation order; differences are reported, not accepted against a fitted tolerance. This does not separate diamond/POD/anisotropic-source causes or validate final physical accuracy. No clipping, solver, build, threshold change or CE rerun.',
    input_sha256={name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                  for name in ('track.bin', 'flux64.bin')},
)
with target.open('x') as stream:
    json.dump(result, stream, indent=2, allow_nan=False)
    stream.write('\n')
print(json.dumps(result, indent=2, allow_nan=False))
