#!/usr/bin/env python3
"""Directional radial track responses of the IRENA axial case, all 370 groups (2026-12-02).

Copy of probe_directional_tracks_timing.build_group (same D4-A SAL rays, kernel and packing) with the per-zone
radial totals taken from the IRENA macrolib (NTOT0 - TRANC of the three snapshot zones) instead of the D4-A
white-response tables.  The white-table comparison is therefore not available; the local balance and internal
cancellation gates are kept.

  python3 irena_tracks.py MACRO OUTDIR [--threads 8] [--first 1 --last 370]
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import irena_mg as im  # noqa: E402
from d4a_group1_directional_tracks import KERNEL, TRACK  # noqa: E402
from d4a_white_radial_response import N, NF, NR  # noqa: E402
from probe_directional_tracks_timing import setup  # noqa: E402


def build(totals, geo, binary, workdir, threads, tag):
    data, secant, native_w, surface = geo['data'], geo['secant'], geo['native_w'], geo['surface']
    regional_weight, skip, count = geo['regional_weight'], geo['skip'], geo['count']
    axes = (len(totals), 4)
    response = np.empty((*axes, N, N))
    ledgers = [np.empty((*axes, NR, N)) for _ in range(4)]
    area = np.empty((*axes, NR))
    faces = np.empty((*axes, NF))
    own_balance = np.empty((*axes, NR))

    def apply(index):
        z, p = index
        path = workdir / f'{tag}-{z}-{p}'
        par = path.with_suffix('.input')
        np.r_[secant[p], totals[z]].astype('<f8').tofile(par)
        subprocess.run([binary, TRACK, par, path, str(skip), str(count)], check=True)
        with path.open('rb') as f:
            resp = np.fromfile(f, '<f8', N * N).reshape(N, N)
            response[z, p, :NR] = resp[:NR] * regional_weight[p] / data.area[:, None]
            response[z, p, NR:] = resp[NR:] * native_w.sum() / surface[:, None]
            for matrix in ledgers:
                raw = np.fromfile(f, '<f8', NR * N).reshape(NR, N)
                matrix[z, p] = raw * regional_weight[p] / data.area[:, None]
            area[z, p] = np.fromfile(f, '<f8', NR)
            own_balance[z, p] = np.fromfile(f, '<f8', NR) * regional_weight[p] / data.area
            faces[z, p] = np.fromfile(f, '<f8', NF)
            if f.read(1):
                raise ValueError('Bad end of directional score')
        path.unlink()
        par.unlink()

    with ThreadPoolExecutor(max_workers=threads) as pool:
        list(pool.map(apply, np.ndindex(axes)))
    internal_in, internal_out, wall_in, wall_out = ledgers
    geometric_birth = secant[None, :, None] * regional_weight[None, :, None] * area / data.area
    defect = internal_out - internal_in + wall_out - wall_in + response[:, :, :NR] * np.asarray(totals)[:, None, :, None]
    for r in range(NR):
        defect[:, :, r, r] -= geometric_birth[:, :, r] + own_balance[:, :, r]
    max_resid = float(abs(defect).max())
    summed = np.einsum('r,zprc->zpc', data.area, internal_out - internal_in)
    gross = np.einsum('r,zprc->zpc', data.area, internal_out + internal_in)
    balance = float(np.max(abs(summed) / np.maximum(np.finfo(float).tiny, gross)))
    gates = dict(local_balance=max_resid, internal_cancellation=balance, passed=bool(max_resid <= 1e-8 and balance <= 1e-9))
    arrays = dict(response=response, internal_in=internal_in, internal_out=internal_out, wall_in=wall_in,
                  wall_out=wall_out, mu_abs=geo['half'], wall_weight=geo['wall_weight'])
    return arrays, gates


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('macro', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--threads', type=int, default=8)
    ap.add_argument('--first', type=int, default=1)
    ap.add_argument('--last', type=int, default=im.NG)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    total, _, _, tranc = im.read_macro(a.macro)
    mix2d = im.d4a_mix2d()
    geo, _ = setup()
    t_all = time.perf_counter()
    with TemporaryDirectory() as d, (a.out / f'build_{a.first}-{a.last}.jsonl').open('a') as ledger:
        work = Path(d)
        binary = work / 'replay'
        subprocess.run(['c++', '-O3', '-std=c++17', '-ffp-contract=off', str(KERNEL), '-o', str(binary)], check=True)
        for g in range(a.first, a.last + 1):
            path = im.track_path(a.out, g)
            if path.exists():
                continue
            t0 = time.perf_counter()
            sig = (total[:, g - 1].astype(np.float32) - tranc[:, g - 1].astype(np.float32)).astype(float)
            totals = np.stack([sig[6 * z + mix2d] for z in range(im.NSNAP)]).astype(float)
            arrays, gates = build(totals, geo, binary, work, a.threads, f'g{g}')
            if not gates['passed']:
                raise ValueError(f'group {g} gates failed: {gates}')
            tmp = path.with_suffix('.partial.npz')
            np.savez(tmp, **arrays)
            tmp.replace(path)
            ledger.write(json.dumps(dict(group=g, wall_s=time.perf_counter() - t0, **gates)) + '\n')
            ledger.flush()
            print(g, f'{time.perf_counter() - t0:.2f}s', flush=True)
    print(json.dumps(dict(groups=[a.first, a.last], wall_s=time.perf_counter() - t_all)))


if __name__ == '__main__':
    main()
