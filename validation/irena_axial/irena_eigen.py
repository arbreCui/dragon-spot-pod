#!/usr/bin/env python3
"""IRENA axial case: multigroup directional 2D/1D eigenvalue, full rank or Galerkin on a basis (2026-12-02).

  python3 irena_eigen.py LABEL --macro M --tracks T [--basis B.npy] [--wall-factor W.npy] [--dz 2.5]
                         [--start S.npz [--refine n]] [--budget-min 600] [--k-tol 5e-7 --flux-tol 5e-6]
Writes validation/artifacts/irena-axial-20261202/eigen/<LABEL>.json/.npz (k, shares per axial zone, layer and
region-layer production, end leakage), appending every outer to <LABEL>.jsonl; partial results are saved when
the budget ends (restart with --start).
"""
import os
if __name__ == "__main__":
    for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_n] = os.environ.get("IRENA_BLAS_THREADS", "8")
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import irena_mg as im  # noqa: E402

OUT = im.OUT / "eigen"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("label")
    ap.add_argument("--macro", required=True)
    ap.add_argument("--tracks", required=True)
    ap.add_argument("--basis", default=None, help="Galerkin basis npy (G, R, m); omit for full rank")
    ap.add_argument("--wall-factor", default=None, help="npy (3, 370) per snapshot zone and group")
    ap.add_argument("--dz", type=float, default=2.5)
    ap.add_argument("--start", default=None)
    ap.add_argument("--refine", type=int, default=1, help="repeat each start layer this many times")
    ap.add_argument("--budget-min", type=float, default=600)
    ap.add_argument("--k-tol", type=float, default=5e-7)
    ap.add_argument("--flux-tol", type=float, default=5e-6)
    ap.add_argument("--max-outer", type=int, default=400)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    reduced = a.basis is not None
    mg = im.IrenaMG(a.macro, a.tracks, dz=a.dz, basis=a.basis, wall_factor=a.wall_factor, load_tracks=True)
    if a.start:
        with np.load(a.start) as s:
            moments, k = np.repeat(s["moments"], a.refine, axis=-1), float(s["k"])
    else:
        moments, k = mg.flat_start(), 1.0
    if moments.shape[-1] != len(mg.height):
        raise ValueError("start field is not on this mesh")
    w = mg.volume
    production = np.sum(w * mg.production(moments))
    history, converged = [], False
    with (OUT / f"{a.label}.jsonl").open("a") as log:
        for it in range(1, a.max_outer + 1):
            ts = time.perf_counter()
            new = mg.sweep(moments, moments, k, reduced)
            newp = np.sum(w * mg.production(new))
            k_new = k * newp / production
            l2 = float(np.sqrt(np.sum(w * (new[:, 0] - moments[:, 0] * newp / production) ** 2) / np.sum(w * new[:, 0] ** 2)))
            e = dict(outer=it, k=float(k_new), dk=float(k_new - k), flux_rel_l2=l2, sweep_s=time.perf_counter() - ts)
            history.append(e)
            log.write(json.dumps(e) + "\n"); log.flush()
            print(json.dumps(e), flush=True)
            moments, k, production = new, k_new, newp
            if abs(e["dk"]) < a.k_tol and l2 < a.flux_tol:
                converged = True
                break
            if time.perf_counter() - t0 > a.budget_min * 60:
                break
    sh = mg.shares(moments)
    rep = dict(label=a.label, k=k, converged=converged, outers=len(history), basis=a.basis, wall_factor=a.wall_factor,
               dz=a.dz, start=a.start, zone_nufission_share=sh["zone"], layer_nufission_share=sh["layer"].tolist(),
               history=history, wall_s=time.perf_counter() - t0)
    if converged:
        rep["balance"] = mg.end_leakage(moments, k, reduced)
    (OUT / f"{a.label}.json").write_text(json.dumps(rep, indent=1) + "\n")
    np.savez(OUT / f"{a.label}.npz", moments=moments, k=k, region_layer=sh["region_layer"])
    print(json.dumps({x: y for x, y in rep.items() if x not in ("history", "layer_nufission_share")}))


if __name__ == "__main__":
    main()
