#!/usr/bin/env python3
"""Rods half inserted (absorber bottom 160 cm) vs all rods out: CE vs DONJON conventional / SPOT (2026-12-06).
k biases, rod worth (pcm, 1e5 (1/k_half - 1/k_aro)), zone shares and their rod-induced change, axial shape RMS,
position shares.  -> compare_half.json"""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from core3d_compare import load_ce, load_dj, shares, zone_table  # noqa: E402
from core3d_donjon import OUT, POSITIONS  # noqa: E402


def main():
    suf = sys.argv[1] if len(sys.argv) > 1 else ""      # e.g. _ceNF (CE non-fuel XS, 2026-12-08)
    ce = {c: load_ce(n) for c, n in (("aro", "ce_prod"), ("half", "ce_half"))}
    rep = {}
    fuel = np.array([k in ("INT", "EXT") for k in POSITIONS])
    rho = lambda ka, kh: 1e5 * (1 / kh - 1 / ka)
    rep["ce"] = dict(k_aro=ce["aro"][0]["k"], k_half=ce["half"][0]["k"], worth_pcm=rho(ce["aro"][0]["k"], ce["half"][0]["k"]),
                     worth_sd_pcm=1e5 * np.hypot(ce["aro"][0]["k_std"] / ce["aro"][0]["k"] ** 2, ce["half"][0]["k_std"] / ce["half"][0]["k"] ** 2),
                     zones={c: {k: zone_table(ce[c][1], k) for k in ("INT", "EXT")} for c in ce})
    for s in ("conv", "spot"):
        d = {c: load_dj(f"donjon_{s}_3d" + ("" if c == "aro" else "_half") + suf) for c in ("aro", "half")}
        e = dict(k_aro=d["aro"][0]["k"], k_half=d["half"][0]["k"], worth_pcm=rho(d["aro"][0]["k"], d["half"][0]["k"]))
        e["worth_err_pcm"] = e["worth_pcm"] - rep["ce"]["worth_pcm"]
        e["dk_half_pcm"] = 1e5 * (e["k_half"] - rep["ce"]["k_half"])
        e["dk_aro_pcm"] = 1e5 * (e["k_aro"] - rep["ce"]["k_aro"])
        zd = {}
        for c in ("aro", "half"):
            r = d[c][1]
            zt = {k: zone_table(r, k) for k in ("INT", "EXT")}
            zd[c] = {k: {z: 100 * (zt[k][z] - rep["ce"]["zones"][c][k][z]) for z in zt[k]} for k in zt}
        e["zone_dev_pp"] = zd
        e["zone_shift_err_pp"] = {k: {z: zd["half"][k][z] - zd["aro"][k][z] for z in zd["half"][k]} for k in zd["half"]}
        rh, ch = d["half"][1], ce["half"][1]
        pos = shares(rh.sum(1)); cpos = shares(ch.sum(1))
        rel = (pos[fuel] - cpos[fuel]) / cpos[fuel]
        e["half_position_share_rel_rms_pct"] = float(100 * np.sqrt((rel ** 2).mean()))
        e["half_position_share_rel_max_pct"] = float(100 * np.abs(rel).max())
        for kind in ("INT", "EXT"):
            sel = np.array([k == kind for k in POSITIONS])
            ld, lc = shares(rh[sel].sum(0)), shares(ch[sel].sum(0)); a = lc > 1e-4
            e[f"half_{kind}_axial_rel_rms_pct"] = float(100 * np.sqrt((((ld - lc) / lc)[a] ** 2).mean()))
            e[f"half_{kind}_axial_rel_max_pct"] = float(100 * np.abs((ld - lc) / lc)[a].max())
        rep[s] = e
    (OUT / f"compare_half{suf}.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
