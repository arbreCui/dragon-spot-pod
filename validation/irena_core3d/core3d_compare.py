#!/usr/bin/env python3
"""Compare the DONJON two-step runs (conventional vs SPOT XS) with the CE references (2026-12-05).

  k            3D: DONJON conv / spot vs CE 3D;  2D rods out: DONJON conv vs CE 2D (radial-bias control)
  axial increment  (k_D3 - k_CE3) - (k_D2aro - k_CE2aro)  in pcm (k difference x 1e5)
  power        nu-fission shares per position (fuel positions), per layer (2.5 cm, core-summed and per assembly
               type) and per axial zone, vs CE, with the CE standard deviations

  python3 core3d_compare.py [--out compare.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core3d_donjon import OUT, POSITIONS, COLUMN  # noqa: E402

CE2D_ARI_GROUP = (1.14616, 0.00014)        # group's 2D CE (mc2027 independent, rods in)


def load_ce(name):
    r = json.loads((OUT / name / "result.json").read_text())
    pl = np.load(OUT / name / "position_layer.npz")
    return r, pl["nu-fission_mean"], pl["nu-fission_std"]


def load_dj(name):
    d = OUT / name
    if not (d / "result.json").exists():
        return None, None
    r = json.loads((d / "result.json").read_text())
    rates = np.load(d / "cell_rates.npz")["nufission_rate"].T          # (91, nz) like CE
    return r, rates


def shares(a):
    return a / a.sum()


def zone_table(rate, kind):
    pos = [i for i, k in enumerate(POSITIONS) if k == kind]
    col = rate[pos].sum(axis=0)
    zc = (np.arange(col.size) + 0.5) * 2.5
    out = {}
    for j, (name, z0, z1) in enumerate(COLUMN[kind]):
        key = f"{name}_{z0}-{z1}"
        out[key] = float(col[(zc > z0) & (zc < z1)].sum() / rate.sum())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT / "compare.json")
    a = ap.parse_args()
    ce3, ce_nf, ce_sd = load_ce("ce_prod")
    rep = dict(ce3d=dict(k=ce3["k"], std_pcm=1e5 * ce3["k_std"]))
    try:
        ce2 = json.loads((OUT / "ce2d_aro/result.json").read_text())
        rep["ce2d_aro"] = dict(k=ce2["k"], std_pcm=1e5 * ce2["k_std"])
    except FileNotFoundError:
        ce2 = None
    fuel = np.array([k in ("INT", "EXT") for k in POSITIONS])
    ce_pos = shares(ce_nf.sum(axis=1))
    ce_pos_sd = np.sqrt((ce_sd ** 2).sum(axis=1)) / ce_nf.sum()
    rep["ce_zone_shares"] = {k: zone_table(ce_nf, k) for k in ("INT", "EXT")}
    d2a, _ = load_dj("donjon_conv_2d_aro")
    d2i, _ = load_dj("donjon_conv_2d_ari")
    if d2i:
        rep["conv_2d_ari_vs_group_ce"] = dict(k=d2i["k"], dk_pcm=1e5 * (d2i["k"] - CE2D_ARI_GROUP[0]))
    radial = None
    if d2a and ce2:
        radial = d2a["k"] - ce2["k"]
        rep["conv_2d_aro"] = dict(k=d2a["k"], dk_pcm=1e5 * radial)
    for name in ("donjon_conv_3d", "donjon_spot_3d"):
        r, rate = load_dj(name)
        if r is None:
            continue
        pos = shares(rate.sum(axis=1))
        rel = (pos[fuel] - ce_pos[fuel]) / ce_pos[fuel]
        lay_d, lay_c = shares(rate[fuel].sum(axis=0)), shares(ce_nf[fuel].sum(axis=0))
        act = lay_c > 1e-4
        entry = dict(k=r["k"], dk_pcm=1e5 * (r["k"] - ce3["k"]), seconds=r["seconds"],
                     position_share_rel_rms_pct=float(100 * np.sqrt((rel ** 2).mean())),
                     position_share_rel_max_pct=float(100 * np.abs(rel).max()),
                     layer_share_rel_rms_pct=float(100 * np.sqrt((((lay_d - lay_c) / lay_c)[act] ** 2).mean())),
                     zone_shares={k: zone_table(rate, k) for k in ("INT", "EXT")})
        if radial is not None:
            entry["axial_increment_pcm"] = entry["dk_pcm"] - 1e5 * radial
        for kind in ("INT", "EXT"):
            sel = np.array([k == kind for k in POSITIONS])
            ld, lc = shares(rate[sel].sum(axis=0)), shares(ce_nf[sel].sum(axis=0))
            a_ = lc > 1e-4
            entry[f"{kind}_axial_shape_rel_rms_pct"] = float(100 * np.sqrt((((ld - lc) / lc)[a_] ** 2).mean()))
            entry[f"{kind}_axial_shape_rel_max_pct"] = float(100 * np.abs((ld - lc) / lc)[a_].max())
        rep[name] = entry
        np.savez(OUT / f"{name}_vs_ce.npz", position_share=pos, ce_position_share=ce_pos, ce_position_sd=ce_pos_sd,
                 layer_rate=rate, ce_layer_rate=ce_nf, ce_layer_sd=ce_sd)
    a.out.write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
