#!/usr/bin/env python3
"""Core-like proxy (no white wall = infinite lattice laterally): S32 vs S4 (= P3 = SP3 in slab geometry) with
CE / SPOT / conventional XS, to size the angular (SPN3) part of the FI deficit (2026-12-06). -> angular.json"""
import json, sys
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import slab  # noqa: E402
from attribution import mix  # noqa: E402


def run(a):
    name, xs, nmu, white = a
    k, lay, it = slab.solve(xs, order=1, h=0.5, nmu=nmu, maxit=10000, tol=1e-10, white=white)
    return name, dict(k=k, shares=slab.zone_shares(lay), layer=lay.tolist(), it=it)


def main():
    ce, sp, cv = slab.ce_xs(), slab.spot_xs(), slab.conv_xs()
    lo = slice(25, None)
    for k in ("total", "nusf"):
        ce[k][:, lo] = sp[k][:, lo]
    ce["scatter"][:, :, lo, :] = 0.0
    ce["scatter"][:, :2, lo, :] = sp["scatter"][:, :2, lo, :]
    W = slab.WHITE_KAPPA
    jobs = []
    for nm, x in (("ce", ce), ("spot", sp), ("conv", cv)):
        x1 = mix(x, x, [])
        jobs += [(f"{nm}_S32_lattice", x1, 32, 0.0), (f"{nm}_S4_lattice", x1, 4, 0.0), (f"{nm}_S4_white", x1, 4, W)]
    with Pool(6) as p:
        res = dict(p.map(run, jobs))
    (slab.FD / "angular.json").write_text(json.dumps(res, indent=1) + "\n")
    for n, r in res.items():
        print(f"{n:18s} k={r['k']:.5f} FI={100 * r['shares']['FI']:.3f} FS={100 * r['shares']['FS']:.3f}")


if __name__ == "__main__":
    main()
