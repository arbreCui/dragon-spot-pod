#!/usr/bin/env python3
"""Conventional core XS (core3d_xs.conventional) shifted by the CE - DRAGON difference measured on the
single-assembly case (2026-12-06): for each material, delta = CE layer XS - SPOT-weighted DRAGON layer XS,
averaged with the CE flux over the zones of that material (FIS: FI+FS, FERT: LF+IFP, PLEN: PL), groups 1-25
(above 67.9 eV) only.  Used by core3d_donjon.py set "convce" to size the XS part of the core FI deficit."""
from __future__ import annotations
import dataclasses, os, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slab  # noqa: E402

ZONES_OF = {"FIS_INT": ("FI", "FS"), "FIS_EXT": ("FI", "FS"), "FERT": ("LF", "IFP"), "PLEN": ("PL",)}
NHI = 25


def deltas():
    ce, sp = slab.ce_xs(), slab.spot_xs()
    zl = slab.zone_of_layer()
    out = {}
    for mat, zs in ZONES_OF.items():
        sel = np.isin(zl, zs)
        f = ce["flux"][sel][:, :NHI]
        fs = f.sum(0)
        av = lambda a: (a[sel][:, :NHI] * f).sum(0) / fs
        avs = lambda a: np.einsum("lgh,lg->gh", a[sel][:, :NHI, :], f) / fs[:, None]
        d = dict(total=av(ce["total"]) - av(sp["total"]), nusf=av(ce["nusf"]) - av(sp["nusf"]),
                 scatter=np.stack([avs(ce["scatter"][:, l]) - avs(sp["scatter"][:, l]) for l in range(2)]))
        out[mat] = d
    return out


def corrected_conventional(parts=None):
    from core3d_xs import conventional
    parts = parts or os.environ.get("FI_CORR_PARTS", "total,scatter,nusf").split(",")
    dl = deltas()
    res = []
    for m in conventional():
        d = dl[m.name]
        tot, sc, nf = m.total.copy(), m.scatter_matrix.copy(), m.nu_fission.copy()
        if "total" in parts:
            tot[:NHI] += d["total"]
        if "scatter" in parts:
            sc[:2, :NHI, :] += d["scatter"]
            sc[0] = np.clip(sc[0], 0, None)
        if "nusf" in parts and m.fissionable:
            nf[:NHI] = np.clip(nf[:NHI] + d["nusf"], 0, None)
        eps = float(os.environ.get("FI_TR_EPS", "0"))     # test: lower Sigma_tr by eps (axial streaming proxy)
        if eps:
            tr = tot - sc[1].sum(1)
            sc[1][np.arange(NHI), np.arange(NHI)] += eps * tr[:NHI]
        res.append(dataclasses.replace(m, total=tot, scatter_matrix=sc, nu_fission=nf,
                                       fission=nf / 2.9 if m.fissionable else m.fission,
                                       absorption=np.clip(tot - sc[0].sum(1), 0, None)))
    return res


if __name__ == "__main__":
    for k, d in deltas().items():
        print(k, "rel total delta % (g1-25):", np.round(100 * d["total"], 4)[:12])
