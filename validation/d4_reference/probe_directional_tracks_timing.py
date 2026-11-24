"""Scratch probe: time the D4-A directional track build for arbitrary groups.

Copies the build() logic of d4a_group1_directional_tracks.py, parameterized by
group. Only the per-plane radial total cross sections (and the white-table check)
depend on the group; geometry, quadrature and SAL rays are shared. Writes only
under validation/artifacts/d4a-multigroup-probe-20261124/ and never overwrites.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

from d4a_3d_reference_xs import directories, vector
from d4a_group1_directional_tracks import CACHE, KERNEL, TRACK
from d4a_group1_fixed_source import load_group1
from d4a_map9_leakage import ART, _open_xsm, digest
from d4a_native_radial_table import rays
from d4a_white_radial_response import N, NF, NR, SERIES, read_white_response

WORK = SERIES / 'map20'
OUT = ART / 'd4a-multigroup-probe-20261124'
FIELDS = ('response', 'internal_in', 'internal_out', 'wall_in', 'wall_out', 'mu_abs', 'wall_weight')


def maxrss_mb(who):
    # macOS reports ru_maxrss in bytes.
    return resource.getrusage(who).ru_maxrss / 2**20 if sys.platform == 'darwin' else \
        resource.getrusage(who).ru_maxrss / 2**10


def setup():
    t0 = time.perf_counter()
    data = load_group1()   # group-independent geometry/quadrature only is used below
    source_hash = digest(TRACK)
    ready = json.loads((SERIES/'radial_response_ready/ready.json').read_text())
    if source_hash != ready['track_sha256']:
        raise ValueError('D4-A geometric ray copy differs')
    _, skip, count, _ = rays(TRACK, None, False)
    with _open_xsm(WORK/'closed_snapshots.xsm') as x:
        tracks = directories(x, x.root, 'TRACK', 3)
        t = tracks[0]
        half = -vector(x, t, 'XMU$MCCG').astype(float)
        secant = vector(x, t, 'ZMU$MCCG').astype(float)
        native_w = vector(x, t, 'WZMU$MCCG').astype(float)
        surface = vector(x, t, 'V$MCCG').astype(float)[NR:]
        for entry in tracks:
            for key, value in (('XMU$MCCG', -half), ('ZMU$MCCG', secant), ('WZMU$MCCG', native_w)):
                np.testing.assert_array_equal(vector(x, entry, key), value)
            np.testing.assert_array_equal(vector(x, entry, 'BC-REFL+TRAN', 1), np.arange(1, NF+1))
            np.testing.assert_array_equal(vector(x, entry, 'ALBEDO'), np.ones(6))
            np.testing.assert_array_equal(vector(x, entry, 'V$MCCG'), np.r_[data.area, surface])
    axial_weight = data.angle_weight[data.mu > 0]
    np.testing.assert_array_equal(half, data.mu[data.mu > 0])
    geo = dict(data=data, skip=skip, count=count, half=half, secant=secant, native_w=native_w,
               surface=surface, axial_weight=axial_weight, wall_weight=native_w/native_w.sum(),
               regional_weight=native_w/axial_weight, track_sha=source_hash, ready=ready)
    return geo, time.perf_counter() - t0


def build_group(group, geo, binary, workdir, threads):
    data, secant, native_w, surface = geo['data'], geo['secant'], geo['native_w'], geo['surface']
    regional_weight, skip, count = geo['regional_weight'], geo['skip'], geo['count']
    timing = {}
    t0 = time.perf_counter()
    reference = [read_white_response(z+1, group) for z in range(3)]
    timing['read_white_response_s'] = time.perf_counter() - t0
    axes = (3, 4)
    response = np.empty((*axes, N, N))
    ledgers = [np.empty((*axes, NR, N)) for _ in range(4)]
    area = np.empty((*axes, NR))
    faces = np.empty((*axes, NF))
    own_balance = np.empty((*axes, NR))
    kernel_s = {}

    def apply(index):
        z, p = index
        path = workdir/f'g{group}-{z}-{p}'
        par = path.with_suffix('.input')
        np.r_[secant[p], reference[z].total_xs].astype('<f8').tofile(par)
        k0 = time.perf_counter()
        subprocess.run([binary, TRACK, par, path, str(skip), str(count)], check=True)
        kernel_s[f'{z}-{p}'] = time.perf_counter() - k0
        with path.open('rb') as f:
            resp = np.fromfile(f, '<f8', N*N).reshape(N, N)
            response[z, p, :NR] = resp[:NR] * regional_weight[p] / data.area[:, None]
            response[z, p, NR:] = resp[NR:] * native_w.sum() / surface[:, None]
            for matrix in ledgers:
                raw = np.fromfile(f, '<f8', NR*N).reshape(NR, N)
                matrix[z, p] = raw * regional_weight[p] / data.area[:, None]
            area[z, p] = np.fromfile(f, '<f8', NR)
            own_balance[z, p] = np.fromfile(f, '<f8', NR) * regional_weight[p]/data.area
            faces[z, p] = np.fromfile(f, '<f8', NF)
            if f.read(1):
                raise ValueError('Bad end of directional score')
        path.unlink()
        par.unlink()

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=threads) as pool:
        list(pool.map(apply, np.ndindex(axes)))
    timing['kernels_wall_s'] = time.perf_counter() - t0
    timing['kernel_each_s'] = kernel_s
    timing['kernel_cpu_sum_s'] = sum(kernel_s.values())

    t0 = time.perf_counter()
    axial_weight, wall_weight = geo['axial_weight'], geo['wall_weight']
    white_errors = []
    for z in range(3):
        a = np.vstack((np.einsum('p,prc->rc', axial_weight, response[z, :, :NR]),
                       np.einsum('p,pfc->fc', wall_weight, response[z, :, NR:])))
        b = np.linalg.solve(np.eye(NF)-a[NR:, NR:], a[NR:, :NR])
        r = a[:NR, :NR]+a[:NR, NR:]@b
        white_errors.append(float(abs(r-reference[z].matrix).max()/abs(reference[z].matrix).max()))
    internal_in, internal_out, wall_in, wall_out = ledgers
    geometric_birth = secant[None, :, None] * regional_weight[None, :, None] * area/data.area
    defect = internal_out-internal_in+wall_out-wall_in + response[:, :, :NR]*np.stack(
        [r.total_xs for r in reference])[:, None, :, None]
    for r in range(NR):
        defect[:, :, r, r] -= geometric_birth[:, :, r]
    raw_resid = float(abs(defect).max())
    for r in range(NR):
        defect[:, :, r, r] -= own_balance[:, :, r]
    max_resid = float(abs(defect).max())
    summed = np.einsum('r,zprc->zpc', data.area, internal_out-internal_in)
    gross = np.einsum('r,zprc->zpc', data.area, internal_out+internal_in)
    balance = float(np.max(abs(summed)/np.maximum(np.finfo(float).tiny, gross)))
    timing['checks_s'] = time.perf_counter() - t0
    gates = dict(white_errors=white_errors, raw_local_balance=raw_resid, local_balance=max_resid,
                 internal_cancellation=balance,
                 passed=bool(max(white_errors) <= 3e-6 and max_resid <= 1e-8 and balance <= 1e-9))
    arrays = dict(response=response, internal_in=internal_in, internal_out=internal_out,
                  wall_in=wall_in, wall_out=wall_out, mu_abs=geo['half'], wall_weight=wall_weight)
    extra = dict(radial_total_xs=[r.total_xs.tolist() for r in reference],
                 measure_relative_to_stored_max=float(np.max(abs(geometric_birth-1))))
    return arrays, gates, timing, extra


def compare_cache(arrays):
    out = {}
    with np.load(CACHE, allow_pickle=False) as saved:
        for k in FIELDS:
            a, b = arrays[k], saved[k]
            same_shape = a.shape == b.shape
            out[k] = dict(identical=bool(same_shape and np.array_equal(a, b)),
                          max_abs_diff=float(abs(a-b).max()) if same_shape else None,
                          max_rel_to_peak=float(abs(a-b).max()/max(abs(b).max(), 1e-300)) if same_shape else None)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--groups', type=int, nargs='+', default=[1])
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--save', action='store_true', help='also write per-group npz (new files only)')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tag = f"g{'-'.join(map(str, args.groups))}-t{args.threads}"
    report_path = OUT/f'timing_{tag}.json'
    if report_path.exists():
        raise SystemExit(f'Refusing to overwrite {report_path}')
    t_all = time.perf_counter()
    geo, setup_s = setup()
    report = dict(threads=args.threads, groups=args.groups, setup_s=setup_s, tracks=geo['count'],
                  kernel_sha256=digest(KERNEL), probe_sha256=digest(Path(__file__)), per_group={})
    with TemporaryDirectory() as directory:
        workdir = Path(directory)
        binary = workdir/'replay'
        t0 = time.perf_counter()
        subprocess.run(['c++', '-O3', '-std=c++17', '-ffp-contract=off', str(KERNEL), '-o', str(binary)], check=True)
        report['compile_s'] = time.perf_counter() - t0
        for g in args.groups:
            t0 = time.perf_counter()
            arrays, gates, timing, extra = build_group(g, geo, binary, workdir, args.threads)
            timing['group_wall_s'] = time.perf_counter() - t0
            entry = dict(timing=timing, gates=gates, **extra)
            if g == 1:
                entry['cache_comparison'] = compare_cache(arrays)
                entry['cache_identical'] = all(v['identical'] for v in entry['cache_comparison'].values())
            if args.save:
                path = OUT/f'group{g}_directional_tracks_t{args.threads}.npz'
                if path.exists():
                    raise SystemExit(f'Refusing to overwrite {path}')
                np.savez_compressed(path, **arrays)
                entry['saved'] = dict(file=path.name, bytes=path.stat().st_size)
            report['per_group'][str(g)] = entry
            print(json.dumps({g: dict(timing={k: v for k, v in timing.items() if k != 'kernel_each_s'},
                                      gates=gates, cache_identical=entry.get('cache_identical'))}), flush=True)
    report['total_wall_s'] = time.perf_counter() - t_all
    report['peak_rss_self_mb'] = maxrss_mb(resource.RUSAGE_SELF)
    report['peak_rss_largest_child_mb'] = maxrss_mb(resource.RUSAGE_CHILDREN)
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'per_group'}, indent=2))


if __name__ == '__main__':
    main()
