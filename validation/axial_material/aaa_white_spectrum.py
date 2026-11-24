"""Independent AAA single-group wall substitutions on the frozen corrected sources.

The native library contains only the within-group entry. The sum over groups
and the CE statistics are evaluated afterwards, from the saved final fields.
"""
import argparse
import csv
import json
from hashlib import sha256
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

import numpy as np

from aaa_live_white_comparison import OUTPUT as PILOT, check_native_outputs
from aaa_live_white_native import native_solver, verify_catalog
from aaa_white_return_batch import ROOT
from aaa_white_return_binding import read_group

OUTPUT = ROOT.parent / 'aaa-live-white-370-20261118'
GROUPS = range(1, 371)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def json_write(path, obj):
    payload = json.dumps(obj, allow_nan=False, indent=2) + '\n'
    with NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as tmp:
        tmp.write(payload)
    os.replace(tmp.name, path)


def same_words(actual, expected):
    a, b = actual.view(np.uint64), expected.view(np.uint64)
    if a.shape != b.shape or not np.array_equal(a, b):
        raise ValueError('Native baseline or replay differs from the archived double-precision words')
    return a.size


def legacy_arrays(f):
    return dict(face=f['face'][:, 0], cell=f['cell'][:, 0], flux=f['flux'],
                current=f['current'], xnei=f['xnei'])


def measure_native(output):
    catalog = verify_catalog()
    pilot_report = json.loads((PILOT/'result.json').read_text())
    if pilot_report['catalog'] != catalog:
        raise ValueError('Pilot and spectrum have different response catalogs')
    with (ROOT/'group_checks.csv').open(newline='') as stream:
        qualified = {int(row['group']): row for row in csv.DictReader(stream)}
    faces = np.empty((370,32,49))
    amplitude = np.empty((370,6,48))
    scalar = np.empty((370,48,8))
    rows = []
    with native_solver() as native:
        for n in GROUPS:
            group = read_group(n)
            reference = legacy_arrays(group.field)
            qsha = sha256(group.field['qext'].tobytes()).hexdigest()
            if n in pilot_report['solved_groups']:
                record = pilot_report['groups'][str(n)]
                packed = PILOT / record['archive']['path']
                if (digest(packed) != record['archive']['sha256'] or
                        record['balance']['frozen_external_sha256'] != qsha or
                        record['balance']['field_sha256'] != group.field_sha256 or
                        record['balance']['response_sha256'] != qualified[n]['response_sha256']):
                    raise ValueError(f'Pilot capture mismatch in group {n}')
                with np.load(packed, allow_pickle=False) as p:
                    same_words(p['legacy_face'], reference['face'])
                    same_words(p['rollback_face'], reference['face'])
                    geometric = {k: p['geometric_'+k] for k in (*reference, 'amplitude')}
                words = []
                for label in ('legacy', 'rollback'):
                    checks = record['native_checks'][label]['saved']
                    if any(checks[k]['identical_words'] != v.size for k,v in reference.items()):
                        raise ValueError('Pilot failed to reproduce its saved group')
                    words.append(sum(v.size for v in reference.values()))
                origin = 'pilot'
            else:
                old = native.solve(n, 'legacy')
                geometric = native.solve(n, 'geometric')
                rollback = native.solve(n, 'legacy')
                words = [sum(same_words(case[k], v) for k,v in reference.items()) for case in (old,rollback)]
                origin = 'new'
            publication = check_native_outputs(geometric, group.field)
            if any(v['identical_words'] != v['words'] for v in publication.values()):
                raise ValueError(f'Group {n} native moment/current reconstruction differs')
            faces[n-1] = geometric['face']
            amplitude[n-1] = geometric['amplitude']
            scalar[n-1] = geometric['flux'][0,0]
            rows.append(dict(group=n, origin=origin, field_sha256=group.field_sha256,
                             qext_sha256=qsha, response_sha256=qualified[n]['response_sha256'],
                             legacy_identical_words=words[0], rollback_identical_words=words[1]))
            if n%25 == 0:
                print(f'Collected native old/new/switchback through group {n}/370',flush=True)
    path = output/'fields.npz'
    # After both native comparisons pass, the original capture supplies all legacy
    # and rollback words. Only the changed faces, white amplitudes and scalar are stored.
    np.savez_compressed(path, group=np.array(GROUPS), geometric_face=faces,
                        geometric_amplitude=amplitude, geometric_scalar=scalar)
    with (output/'group_inputs.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    json_write(output/'native.json', dict(groups=370, new_groups=368, reused_groups=[20,80],
               catalog=catalog, fields_sha256=digest(path), group_inputs_sha256=digest(output/'group_inputs.csv'),
               pilot_result_sha256=digest(PILOT/'result.json')))


def load_fields(output):
    receipt = json.loads((output/'native.json').read_text())
    if (receipt['fields_sha256'] != digest(output/'fields.npz') or
            receipt['group_inputs_sha256'] != digest(output/'group_inputs.csv')):
        raise ValueError('Saved field or input inventory changed')
    all_old = [read_group(n) for n in GROUPS]
    with (output/'group_inputs.csv').open(newline='') as stream:
        for group,row in zip(all_old, csv.DictReader(stream), strict=True):
            if (int(row['group']) != group.number or group.field_sha256 != row['field_sha256'] or
                    sha256(group.field['qext'].tobytes()).hexdigest() != row['qext_sha256'] or
                    int(row['legacy_identical_words']) != 4904 or int(row['rollback_identical_words']) != 4904):
                raise ValueError('Original capture does not match native replay')
    old_face = np.stack([group.field['face'][:,0] for group in all_old])
    old_scalar = np.stack([group.field['flux'][0,0] for group in all_old])
    with np.load(output/'fields.npz', allow_pickle=False) as data:
        np.testing.assert_array_equal(data['group'], np.array(GROUPS))
        return old_face, data['geometric_face'], old_scalar, data['geometric_scalar'], data['geometric_amplitude']


def collect(output):
    if output.exists():
        load_fields(output)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix='.aaa-one-group-') as temp:
        stage = Path(temp)/'native'
        stage.mkdir()
        measure_native(stage)
        load_fields(stage)
        stage.rename(output)


def independent_comparison(output):
    """Verify every native group using an independently assembled sparse DD system and GMRES."""
    from aaa_live_white_solver import solve_group
    old, new, _, _, amps = load_fields(output)
    rows = []
    for n in GROUPS:
        j = n-1
        solved = solve_group(n, mode='geometric', initial_face=old[j])
        face = np.max(np.abs(solved['face']-new[j])) / np.max(np.abs(new[j]))
        wall = np.max(np.abs(solved['amplitude']-amps[j])) / np.max(np.abs(amps[j]))
        diag = solved['diagnostics']
        if not max(face, wall) < 5e-11:
            raise ValueError(f'Independent group solve disagrees in group {n}')
        rows.append(dict(group=n, gmres_iterations=diag['gmres_iterations'],
                         face_difference_over_peak=float(face), amplitude_difference_over_peak=float(wall),
                         final_max_row_relative=diag['max_native_row_residual']))
    obj = dict(fields_sha256=digest(output/'fields.npz'), groups=rows)
    json_write(output/'solver_check.json', obj)
    return obj


def score(output):
    from aaa_white_spectrum_endpoints import evaluate_endpoints
    from aaa_white_spectrum_shares import evaluate_shares
    old, new, old_scalar, new_scalar, _ = load_fields(output)
    ends = evaluate_endpoints(old, new, old_scalar, new_scalar)
    shares = evaluate_shares(old_scalar, new_scalar)
    for name in ('legacy', 'geometric'):
        np.testing.assert_allclose(ends['normalization'][name+'_global_nufission'],
                                   shares[name]['global_nufission'], rtol=1e-13, atol=0)
    json_write(output/'observables.json', dict(fields_sha256=digest(output/'fields.npz'),
               endpoints=ends, fission_shares=shares, coupled_eigenvalue_calculated=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--stage', choices=('all','native','independent','balance','observables'), default='all')
    args = parser.parse_args()
    if args.stage in ('all','native'):
        collect(args.output)
    if args.stage in ('all','independent'):
        independent_comparison(args.output)
    if args.stage in ('all','balance'):
        from aaa_white_spectrum_balance import audit_spectrum
        audit_spectrum(args.output)
    if args.stage in ('all','observables'):
        score(args.output)
