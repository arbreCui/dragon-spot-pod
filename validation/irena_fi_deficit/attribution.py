#!/usr/bin/env python3
"""Attribute the FI share deficit with the 1-D slab proxy (slab.py, white radial wall term on) (2026-12-06).

Cases (k, zone shares):  CE XS with P1 / P2 / P3 scattering, SPOT XS (P1), conventional XS (P1), and swaps:
CE base with one zone replaced by SPOT XS, SPOT base with one zone replaced by CE XS, and, inside each zone,
one reaction (total / scattering / nu-fission+chi) replaced.  Results -> attribution.json
"""
from __future__ import annotations
import json, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slab  # noqa: E402

ZL = slab.zone_of_layer()
KEYS = ("total", "nusf", "chi", "scatter")
PARTS = {"total": ("total",), "scatter": ("scatter",), "fission": ("nusf", "chi")}


def mix(base, other, zones, parts=KEYS, order=1):
    out = {k: np.array(base[k][:, :order + 1] if k == "scatter" else base[k], copy=True) for k in KEYS}
    sel = np.isin(ZL, zones)
    for k in parts:
        src = other[k][:, :order + 1] if k == "scatter" else other[k]
        out[k][sel] = src[sel]
    return out


def run(args):
    name, xs, order = args
    k, lay, it = slab.solve(xs, order=order, h=0.5, maxit=8000, tol=1e-10, white=slab.WHITE_KAPPA)
    return name, dict(k=k, iterations=it, shares=slab.zone_shares(lay), layer=lay.tolist())


def main():
    ce, sp, cv = slab.ce_xs(), slab.spot_xs(), slab.conv_xs()
    # CE bins below 67.9 eV (groups >= 25) are empty or noisy (flux < 1e-5 of the total): DRAGON SPOT rows there
    lo = slice(25, None)
    for k in ("total", "nusf"):
        ce[k][:, lo] = sp[k][:, lo]
    ce["scatter"][:, :, lo, :] = 0.0
    ce["scatter"][:, :2, lo, :] = sp["scatter"][:, :2, lo, :]
    ce1 = mix(ce, ce, [])
    jobs = [("ce_P1", ce1, 1), ("ce_P2", mix(ce, ce, [], order=2), 2), ("ce_P3", mix(ce, ce, [], order=3), 3),
            ("spot_P1", mix(sp, sp, []), 1), ("conv_P1", mix(cv, cv, []), 1)]
    for z, _, _ in slab.ZONES:
        jobs.append((f"ce+spot[{z}]", mix(ce, sp, [z]), 1))
        jobs.append((f"spot+ce[{z}]", mix(sp, ce, [z]), 1))
    for z in ("LF", "FI", "IFP", "FS", "PL"):
        for p, keys in PARTS.items():
            jobs.append((f"ce+spot[{z}:{p}]", mix(ce, sp, [z], keys), 1))
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as pool:
        res = dict(pool.map(run, jobs))
    out = slab.FD / "attribution.json"
    out.write_text(json.dumps(res, indent=1) + "\n")
    b = res["ce_P1"]
    for n, r in res.items():
        print(f"{n:24s} k={r['k']:.5f} dk={1e5 * (r['k'] - b['k']):+7.0f}  FI={100 * r['shares']['FI']:.3f} "
              f"dFI={100 * (r['shares']['FI'] - b['shares']['FI']):+.3f}  dFS={100 * (r['shares']['FS'] - b['shares']['FS']):+.3f}")


if __name__ == "__main__":
    main()
