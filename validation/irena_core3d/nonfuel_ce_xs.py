#!/usr/bin/env python3
"""33-group XS of the non-fuel assemblies (CSD rod, DSDF follower, PNL) homogenized from the 2-D rods-in CE
core (ce2d_ari_mgxs, flux-weighted over all positions of a kind), and comparison with the group's compo33
(2026-12-07).  -> ce2d_ari_mgxs/nonfuel_ce.npz

  python3 nonfuel_ce_xs.py [--compare]
"""
import argparse, sys
from pathlib import Path
import numpy as np
import openmc
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core3d_donjon import OUT, POSITIONS, nonfuel  # noqa: E402

KINDS = ("CSD", "DSDF", "PNL", "INT", "EXT")


def extract(d=OUT / "ce2d_ari_mgxs"):
    sp = sorted(d.glob("statepoint.*.h5"), key=lambda p: int(p.stem.split(".")[1]))[-1]
    with openmc.StatePoint(sp) as s:
        rr = s.get_tally(name="pos_rr"); sc = s.get_tally(name="pos_scat")
        g = 33
        v = lambda t, k: t.get_values(scores=[k]).reshape(91, -1)
        flux, tot, ab = (v(rr, k).reshape(91, g)[:, ::-1] for k in ("flux", "total", "absorption"))
        scat = sc.get_values(scores=["nu-scatter"]).reshape(91, 2, g, g)[:, :, ::-1, ::-1]
        fsd = rr.get_values(scores=["flux"], value="std_dev").reshape(91, g)[:, ::-1]
    out = {}
    for k in KINDS:
        sel = np.array([p == k for p in POSITIONS])
        f = flux[sel].sum(0)
        out[f"{k}_flux"] = f
        out[f"{k}_flux_relsd"] = np.sqrt((fsd[sel] ** 2).sum(0)) / f
        out[f"{k}_total"] = tot[sel].sum(0) / f
        out[f"{k}_absorption"] = ab[sel].sum(0) / f
        out[f"{k}_scatter"] = scat[sel].sum(0) / f[None, :, None]
    np.savez(d / "nonfuel_ce.npz", **out)
    return out


def compare(ce):
    nf, _ = nonfuel()
    np.set_printoptions(precision=1, linewidth=220, suppress=True)
    for m in nf:
        k = m.name
        print(k, "total  CE/compo33-1 %", 100 * (ce[f"{k}_total"] / m.total - 1))
        print(k, "absorp CE/compo33-1 %", 100 * (ce[f"{k}_absorption"] / np.maximum(m.absorption, 1e-12) - 1))
        print(k, "flux relsd %", 100 * ce[f"{k}_flux_relsd"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--compare", action="store_true"); a = ap.parse_args()
    ce = extract()
    if a.compare:
        compare(ce)
