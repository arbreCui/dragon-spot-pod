"""Axial-mesh study of the D4-A multigroup directional eigenvalue (rank 2 by default), no solver change.

Each of the 12 material layers is split into `parts` equal sub-layers with the same
cross sections; solve_directional, close_white and the 370-group track cache are
reused unchanged. Unlike the frozen-source test, fission and all off-group
scattering sources are re-converged on the refined mesh, so the axial shape of the
downscatter source can change with the mesh. Results go to
validation/artifacts/d4a-reference-diagnosis-20261124/mesh/.
"""
import os

if __name__ == "__main__":
    for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_name] = "8"

import argparse
import json
import time

import numpy as np

from d4a_multigroup_directional import Multigroup, eigen, shares
from d4a_multigroup_directional import OUT as MG_OUT
from d4a_reference_diagnosis import OUT as DIAG, split_layers

OUT = DIAG / "mesh"


class FineMultigroup(Multigroup):
    def __init__(self, parts):
        super().__init__(load_all_tracks=True)
        self.parts = parts
        rep = lambda a, axis: np.repeat(a, parts, axis=axis)  # noqa: E731
        self.materials = rep(self.materials, 1)
        self.volume = rep(self.volume, 1) / parts
        self.mixes = [(mix, self.materials == mix) for mix in np.unique(self.materials)]
        self.base = split_layers(self.base, parts)
        self.saved_moments = rep(self.saved_moments, -1)


def end_leakage(mg, moments, k, rank2):
    from d4a_group1_directional_axial import solve_directional
    production = float(np.sum(mg.volume * mg.production(moments)))
    leak = absorption = 0.0
    negative = 0
    for g in range(370):
        data = mg.load_group(g, moments, moments, k)
        faces, cells = solve_directional(data, mg.action(g), data.basis if rank2 else None)
        current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
        leak += float(-data.area @ current[0] + data.area @ current[-1])
        out_total = mg.scatter[mg.materials, g, :, 0].sum(axis=-1)
        phi = np.einsum("a,zar->rz", data.angle_weight, cells)
        absorption += float(np.sum(mg.volume * (mg.total[mg.materials, g] - out_total) * phi))
        negative += int((np.r_[faces[0, data.mu < 0].ravel(), faces[-1, data.mu > 0].ravel()] < 0).sum())
    return dict(leakage_over_production=leak / production, absorption_over_production=absorption / production,
                leakage_percent_of_losses=100 * leak / (leak + absorption), negative_outgoing=negative)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parts", type=int, required=True)
    ap.add_argument("--rank", choices=["rank2", "full"], default="rank2")
    ap.add_argument("--budget-min", type=float, default=30)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    mg = FineMultigroup(args.parts)
    rank2 = args.rank == "rank2"
    with np.load(MG_OUT / f"{args.rank}_converged.npz") as z:      # 12-layer converged start, repeated
        start, k0 = np.repeat(z["moments"], args.parts, axis=-1), float(z["k"])
    with (OUT / f"history_{args.rank}_{12 * args.parts}.jsonl").open("a") as log:
        moments, k, history, converged = eigen(mg, rank2, start, k0, budget_s=args.budget_min * 60,
                                               label=f"{args.rank}_{12 * args.parts}", log=log)
    report = dict(layers=12 * args.parts, rank=args.rank, k=k, converged=converged, outers=len(history),
                  history=history, zone_nufission_share=shares(mg, moments)["zone"].tolist(),
                  balance=end_leakage(mg, moments, k, rank2), wall_s=time.perf_counter() - t0)
    path = OUT / f"eigen_{args.rank}_{12 * args.parts}_{time.strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    np.savez(path.with_suffix(".npz"), moments=moments, k=k)
    print(json.dumps({k: v for k, v in report.items() if k != "history"}))


if __name__ == "__main__" and not os.environ.get("D4A_MESH_ITEM2"):
    main()


def frozen_combined(parts=2):
    """Item 2: all groups, sources frozen at the 12-layer full-rank field; parts-way split AND exponential everywhere."""
    from d4a_group1_directional_axial import solve_directional
    from d4a_reference_diagnosis import exponential_weights, outflow_stats, removal_split, solve_with_weights
    mg = Multigroup(load_all_tracks=False)
    with np.load(MG_OUT / "full_converged.npz") as z:
        moments, k = z["moments"], float(z["k"])
    production = float(np.sum(mg.volume * mg.production(moments)))
    out = {}
    for name in ("baseline_12_diamond", f"layers_{12 * parts}_exponential"):
        t0 = time.perf_counter()
        acc = dict(axial_leakage=0.0, absorption=0.0, negative_outgoing=0, negative_interior_faces=0,
                   negative_cell_angles=0, nonpositive_scalar_cells=0, worst_outgoing_over_max=1.0)
        for g in range(370):
            data = mg.load_group(g, moments, moments, k)
            action = mg.action(g)
            if name.startswith("baseline"):
                d, (faces, cells) = data, solve_directional(data, action, None)
            else:
                d = split_layers(data, parts)
                faces, cells = solve_with_weights(d, action, exponential_weights(d))
            s = outflow_stats(d, faces, cells)
            acc["axial_leakage"] += s["end_leakage"] / production
            phi = np.einsum("a,zar->rz", d.angle_weight, cells)
            absorption = np.repeat(removal_split(mg, g)[0], len(d.height) // 12, axis=1)
            acc["absorption"] += float(np.sum(d.area[:, None] * d.height[None, :] * absorption * phi)) / production
            acc["nonpositive_scalar_cells"] += int((phi <= 0).sum())
            for key in ("negative_outgoing", "negative_interior_faces", "negative_cell_angles"):
                acc[key] += s[key]
            acc["worst_outgoing_over_max"] = min(acc["worst_outgoing_over_max"], s["worst_outgoing_over_max"])
        acc["wall_s"] = time.perf_counter() - t0
        out[name] = acc
        print(name, json.dumps(acc), flush=True)
    b = out["baseline_12_diamond"]
    for v in out.values():
        v["first_order_k_effect_pcm"] = -1e5 * ((v["axial_leakage"] - b["axial_leakage"]) + (v["absorption"] - b["absorption"]))
    path = OUT / f"frozen_layers{12 * parts}_exponential_{time.strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    return out


if __name__ == "__main__" and os.environ.get("D4A_MESH_ITEM2"):
    frozen_combined()
