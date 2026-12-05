#!/usr/bin/env python3
"""Split each zone's DRAGON-vs-CE XS difference into absorption, P0 energy transfer and transport cross section
(Sigma_tr = Sigma_t - sum_h Sigma_s1), swapping one part at a time into the CE base (2026-12-06).
Also prints the zone-averaged relative differences in a few broad groups.  -> attribution2.json"""
from __future__ import annotations
import json, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slab  # noqa: E402
from attribution import ZL, mix, run  # noqa: E402


def parts(ce, sp):
    def ab(x): return x["total"] - x["scatter"][:, 0].sum(2)
    def tr(x): return x["total"] - x["scatter"][:, 1].sum(2)
    return ab, tr


def swap(ce, sp, zone, part):
    x = mix(ce, ce, [])
    sel = ZL == zone
    ab = lambda y: y["total"] - y["scatter"][:, 0].sum(2)
    tr = lambda y: y["total"] - y["scatter"][:, 1].sum(2)
    G = x["total"].shape[1]
    I = np.eye(G)
    if part == "absorption":
        x["total"][sel] += (ab(sp) - ab(ce))[sel]
    elif part == "transfer":                       # P0 matrix from DRAGON, absorption and Sigma_tr kept from CE
        x["scatter"][sel, 0] = sp["scatter"][sel, 0]
        x["total"][sel] = (ab(ce) + sp["scatter"][:, 0].sum(2))[sel]
        d = tr(ce)[sel] - (x["total"][sel] - x["scatter"][sel, 1].sum(2))
        x["scatter"][sel, 1] -= d[:, :, None] * I        # restore CE Sigma_tr through the P1 diagonal
    elif part == "transport":                      # Sigma_tr from DRAGON, absorption and P0 kept
        d = (tr(sp) - tr(ce))[sel]
        x["scatter"][sel, 1] -= d[:, :, None] * I
    elif part == "fission":
        x["nusf"][sel], x["chi"][sel] = sp["nusf"][sel], sp["chi"][sel]
    return x


def main():
    import attribution as at
    ce, sp = slab.ce_xs(), slab.spot_xs()
    lo = slice(25, None)
    for k in ("total", "nusf"):
        ce[k][:, lo] = sp[k][:, lo]
    ce["scatter"][:, :, lo, :] = 0.0
    ce["scatter"][:, :2, lo, :] = sp["scatter"][:, :2, lo, :]
    jobs = [("ce_P1", mix(ce, ce, []), 1)]
    for z in ("LF", "FI", "IFP", "FS", "PL"):
        for p in ("absorption", "transfer", "transport", "fission"):
            jobs.append((f"{z}:{p}", swap(ce, sp, z, p), 1))
    with Pool(6) as pool:
        res = dict(pool.map(run, jobs))
    (slab.FD / "attribution2.json").write_text(json.dumps(res, indent=1) + "\n")
    b = res["ce_P1"]
    for n, r in res.items():
        print(f"{n:16s} dk={1e5 * (r['k'] - b['k']):+6.0f}  dFI={100 * (r['shares']['FI'] - b['shares']['FI']):+.3f}"
              f"  dFS={100 * (r['shares']['FS'] - b['shares']['FS']):+.3f}")
    # broad-group zone-averaged relative differences (CE flux weights)
    bands = [(0, 6), (6, 12), (12, 18), (18, 25)]
    f = ce["flux"]
    ab = lambda y: y["total"] - y["scatter"][:, 0].sum(2)
    tr = lambda y: y["total"] - y["scatter"][:, 1].sum(2)
    rem = lambda y: y["total"] - np.einsum("lgg->lg", y["scatter"][:, 0])
    for z in ("LF", "FI", "IFP", "FS", "PL"):
        sel = ZL == z
        row = []
        for q, fn in (("abs", ab), ("tr", tr), ("removal", rem)):
            for a_, b_ in bands:
                w = f[sel, a_:b_]
                c_ = (fn(ce)[sel, a_:b_] * w).sum(); s_ = (fn(sp)[sel, a_:b_] * w).sum()
                row.append(f"{q}[{a_}-{b_ - 1}] {100 * (s_ / c_ - 1):+5.1f}%")
        print(z, "  ".join(row))


if __name__ == "__main__":
    main()
