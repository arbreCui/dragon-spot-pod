#!/usr/bin/env python3
"""Compare IRENA axial-case solutions with the CE reference (2026-12-02).

  python3 irena_compare.py CE_DIR [--eigen LABEL ...] [--spot LABEL ...] [--out FILE]

For every deterministic solution: reactivity difference (1/k_CE - 1/k) in pcm, nu-fission shares of the five
axial zones, the axial profile on its own mesh (CE layers summed to that mesh), and the radial pin-ring shape per
layer (ring-average fission density over the layer mean, CE per pin vs deterministic per fuel region via the
D4-A SAL/CE pin crosswalk), with its worst deviation within 5 cm of every interface and elsewhere.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import irena_mg as im  # noqa: E402

CROSSWALK = im.ROOT / "validation/artifacts/d4a-mesh12-map9-pin-diagnostic-20260929/pin_crosswalk.csv"
CE_DZ = 1.25
NRING = 9


def crosswalk():
    rows = list(csv.DictReader(CROSSWALK.open()))
    region = np.array([int(r["radial_region"]) - 1 for r in rows])
    ring = np.array([int(r["ring_from_center"]) for r in rows])
    pin = np.array([int(r["pin_index"]) for r in rows])
    order = np.argsort(pin)
    return region[order], ring[order]


def ce_load(d):
    r = json.loads((Path(d) / "result.json").read_text())
    c = json.loads((Path(d) / "contract.json").read_text())
    if "mesh_z" in c:
        r["mesh_z"] = c["mesh_z"]
    pins = json.loads((Path(d) / "pin_map.json").read_text())
    return r, pins


def ce_ring_shape(r, pins, dz):
    """(nlayer, NRING) ring-average per-pin nu-fission over the layer's fuel mean, on mesh dz."""
    ring_layer = np.array(r["ring_layer_pin_nufission"])          # (ring, CE layer), per-pin mean
    f = int(round(dz / CE_DZ))
    rl = ring_layer.reshape(NRING, -1, f).sum(axis=2)
    counts = np.array([max(6 * k, 1) for k in range(NRING)])
    mean = (rl * counts[:, None]).sum(axis=0) / counts.sum()
    with np.errstate(invalid="ignore", divide="ignore"):
        return (rl / mean).T


def det_ring_shape(region_layer, area):
    """Same from a deterministic (region, layer) production (volume-integrated)."""
    region, ring = crosswalk()
    dens = region_layer / area[:, None]                            # per area of the fuel region
    pin_dens = dens[region]                                        # (217, nz) every pin of an orbit shares the region
    rl = np.stack([pin_dens[ring == k].mean(axis=0) for k in range(NRING)])
    counts = np.array([(ring == k).sum() for k in range(NRING)])
    mean = (rl * counts[:, None]).sum(axis=0) / counts.sum()
    with np.errstate(invalid="ignore", divide="ignore"):
        return (rl / mean).T


def interface_mask(zc, width=5.0):
    edges = [z for _, z0, z1, _ in im.ZONES for z in (z0, z1)][1:-1]
    return np.array([min(abs(z - e) for e in edges) < width for z in zc])


def compare(ce, pins, label, k, layer, region_layer, dz, area):
    height, snap, axial, zc_all = im.layering(dz)
    zone = {n: float(layer[axial == i].sum()) for i, (n, *_r) in enumerate(im.ZONES)}
    z0, z1 = ce.get("mesh_z", [0.0, im.HEIGHT])                   # CE tally mesh (the fuel column for trunc/full)
    sel = (zc_all > z0) & (zc_all < z1)
    zc, layer, snap = zc_all[sel], layer[sel], snap[sel]
    if region_layer is not None:
        region_layer = region_layer[:, sel]
    f = int(round(dz / CE_DZ))
    ce_layer = np.array(ce["layer_nufission_share"]).reshape(-1, f).sum(axis=1)
    ce_sd = np.sqrt((np.array(ce["layer_share_sd"]) ** 2).reshape(-1, f).sum(axis=1))
    fuel = (snap == 0) | (snap == 1)
    rel = np.where(fuel, layer / np.where(fuel, ce_layer, 1) - 1, np.nan)
    out = dict(label=label, k=k, rho_pcm=1e5 * (1 / ce["k"] - 1 / k),
               zone_share_pp={n: 100 * (zone[n] - ce["zone_nufission_share"].get(n, 0.0)) for n in zone},
               layer_rel_max=float(np.nanmax(abs(rel))), layer_rel_rms=float(np.sqrt(np.nanmean(rel ** 2))),
               layer_z=zc.tolist(), layer_rel_profile=[None if np.isnan(v) else float(v) for v in rel],
               ce_layer_rel_sd=[float(s / c) if c > 0 else None for s, c in zip(ce_sd, ce_layer)])
    if region_layer is not None:
        cs = ce_ring_shape(ce, pins, dz)
        ds = det_ring_shape(region_layer, area)
        d = ds - cs
        near = interface_mask(zc) & fuel
        far = ~interface_mask(zc) & fuel
        out["ring_shape_max_abs_near_interface"] = float(np.nanmax(abs(d[near])))
        out["ring_shape_max_abs_elsewhere"] = float(np.nanmax(abs(d[far])))
        out["ring_shape_by_layer_max_abs"] = [float(np.nanmax(abs(r))) if fuel[i] else None for i, r in enumerate(d)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ce")
    ap.add_argument("--eigen", nargs="*", default=[])
    ap.add_argument("--spot", nargs="*", default=[])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ce, pins = ce_load(a.ce)
    from d4a_group1_fixed_source import load_group1
    from d4a_white_radial_response import SERIES
    area = load_group1(SERIES / "map20").area
    res = dict(ce=dict(k=ce["k"], k_sd=ce["k_sd"], zone_share=ce["zone_nufission_share"]), cases=[])
    for lab in a.eigen:
        j = json.loads((im.OUT / "eigen" / f"{lab}.json").read_text())
        z = np.load(im.OUT / "eigen" / f"{lab}.npz")
        res["cases"].append(compare(ce, pins, lab, j["k"], np.array(j["layer_nufission_share"]), z["region_layer"], j["dz"], area))
    for lab in a.spot:
        j = json.loads((im.OUT / f"spot{im.SUFFIX}_{lab}" / "fields.json").read_text())
        z = np.load(im.OUT / f"spot{im.SUFFIX}_{lab}" / "fields.npz")
        res["cases"].append(compare(ce, pins, "SPOT " + lab, j["k"], np.array(j["layer_nufission_share"]), z["region_layer"], j["dz"], area))
    text = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n")
    for c in res["cases"]:
        print(c["label"], f"k={c['k']:.6f} rho={c['rho_pcm']:+.1f} pcm", {n: round(v, 2) for n, v in c["zone_share_pp"].items()},
              f"layer max {100 * c['layer_rel_max']:.1f}% rms {100 * c['layer_rel_rms']:.2f}%",
              f"ring near {c.get('ring_shape_max_abs_near_interface', float('nan')):.3f} far {c.get('ring_shape_max_abs_elsewhere', float('nan')):.3f}")


if __name__ == "__main__":
    main()
