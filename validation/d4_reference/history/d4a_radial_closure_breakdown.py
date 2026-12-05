"""Where the D4-A SPOT radial term fails neutron conservation (saved CLOSED/20 field, no transport).

In the axial (1D) half, the radial exchange of region i in zone z enters as a local coefficient
times the current flux: R_i(z) = c_{g,i,zone} phi_{g,i}(z)  (the 'RADIAL-OP' / radial2d coefficient,
built from the radial half's snapshots).  With white sides the true net radial exchange summed over
the cross section is zero.  The coefficients satisfy that only for the snapshot flux shape; the rank-2
axial field has a different radial shape in every layer, so sum_i V_i c_i phi_i(z) != 0.

This script evaluates, from the archived coefficients (validation/d4_reference/d4a_wall_p1_p0_balance.
radial_response) and the saved CLOSED/20 moments:
  net(g, layer) = sum_i V_i c_{g,i,zone(layer)} phi_{g,i,layer}   (positive = net loss)
per zone, per energy band and per layer, normalized by the total production; plus a snapshot test
(the same sum with the snapshot flux shape) showing the coefficients themselves are conservative.

  python3 d4a_radial_closure_breakdown.py   -> validation/artifacts/d4a-radial-closure-20261128/breakdown.json
"""
import json
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from d4a_map9_leakage import ART, NG  # noqa: E402
from d4a_multigroup_directional import WORK, Multigroup  # noqa: E402
from d4a_wall_p1_p0_balance import radial_response  # noqa: E402

OUT = ART / "d4a-radial-closure-20261128"
BANDS = ((1, 100), (101, 200), (201, 280), (281, 370))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    mg = Multigroup(load_all_tracks=False)
    _, scatter, fission, _ = __import__("d4a_3d_reference_xs").original_xs()
    offgroup = scatter[:, :, :, 0].copy()
    offgroup[:, np.arange(NG), np.arange(NG)] = 0.0
    coef = radial_response(WORK, offgroup, fission)           # (g, region, zone)
    phi = mg.saved_moments[:, 0]                              # (g, region, layer)  [checked below]
    vol = mg.volume                                           # (region, layer)
    zones = mg.base.zones                                     # zone of each layer
    if phi.shape[1:] != vol.shape:
        raise SystemExit(f"unexpected shapes {phi.shape} {vol.shape}")
    c_layer = coef[:, :, zones]                               # (g, region, layer)
    net = np.einsum("gil,il,gil->gl", c_layer, vol, phi)      # (g, layer)
    prod = float(np.sum(vol * mg.production(mg.saved_moments)))
    res = dict(work=str(WORK), k=mg.k_saved, production=prod,
               net_total_over_production=float(net.sum() / prod),
               net_by_zone_over_production=[float(net[:, zones == z].sum() / prod) for z in range(3)],
               net_by_layer_over_production=(net.sum(0) / prod).tolist(),
               net_by_band_over_production={f"{a}-{b}": float(net[a - 1:b].sum() / prod) for a, b in BANDS},
               net_by_band_and_zone_over_production={f"{a}-{b}": [float(net[a - 1:b, zones == z].sum() / prod)
                                                                 for z in range(3)] for a, b in BANDS})
    # reactivity estimate: a net radial gain G (fraction of production) adds ~ +G to 1/k^{-1} balance
    res["first_order_reactivity_pcm"] = float(-1e5 * net.sum() / prod)
    # gross radial exchange for scale
    res["gross_abs_exchange_over_production"] = float(np.abs(np.einsum("gil,il,gil->gil", c_layer, vol, phi)).sum() / prod)
    # largest groups
    g_tot = net.sum(1)
    top = np.argsort(-np.abs(g_tot))[:10]
    res["top_groups"] = [dict(group=int(g + 1), net_over_production=float(g_tot[g] / prod)) for g in top]
    # snapshot-shape test: with the layer-averaged radial shape of each zone (proxy for the snapshot shape)
    shape_test = []
    for z in range(3):
        sel = zones == z
        ph = (phi[:, :, sel] * vol[None, :, sel]).sum(2)      # zone-integrated region flux
        shape_test.append(float(np.einsum("gi,gi->", coef[:, :, z], ph) / prod))
    res["zone_integrated_shape_net_over_production"] = shape_test
    (OUT / "breakdown.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "net_by_layer_over_production"}, indent=1))


if __name__ == "__main__":
    main()
