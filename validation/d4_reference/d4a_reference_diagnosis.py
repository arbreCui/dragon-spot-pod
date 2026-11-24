"""Diagnose the D4-A multigroup directional reference: k deficit and negative end outflow (no fixes).

A. Particle balance by term (absorption, bottom/top axial leakage, wall-P1 P0 term,
   net internal radial exchange, fission and off-group transfer), each normalized by
   the field's own production (sum of nu-fission emission), for the converged
   full-rank and rank-2 directional fields and for the saved SPOT CLOSED/20 field,
   summed over groups and for groups 1, 80, 199 and 300. Group 1 with the source
   frozen at CLOSED/20 is compared term by term with the CLOSED/20 group-1 field.
B. Groups 79, 199 and 363 with sources frozen at the converged full-rank field:
   baseline, (1) exponential propagation in every layer, (2) 24 half layers,
   (3) full rank with the archived local radial coefficients of CLOSED/20.
solve_directional is unchanged; variant (1) uses a copy whose only change is the
layer weights. Results go to validation/artifacts/d4a-reference-diagnosis-20261124/.
"""
import os

if __name__ == "__main__":
    for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_name] = os.environ.get("D4A_BLAS_THREADS", "8")

import argparse
from dataclasses import replace
import json
import time

import numpy as np
from scipy.linalg import solve

from d4a_group1_directional_axial import solve_directional
from d4a_map9_leakage import ART, NG
from d4a_multigroup_directional import OUT as MG_OUT, WORK, Multigroup
from d4a_wall_p1_p0_balance import radial_response

OUT = ART / "d4a-reference-diagnosis-20261124"
REFERENCE_3D = ART / "d4a-independent-3d-20261121/final_attribution.json"
GROUPS_A = (1, 80, 199, 300)
GROUPS_B = (79, 199, 363)


# ---------------------------------------------------------------- balance terms
def fission_part(mg, g, moments, k):
    out = np.zeros(mg.materials.shape)
    scalar = moments[:, 0]
    for mix, cells in mg.mixes:
        out[cells] = (mg.fission[mix, :, g] @ scalar[:, cells]) / k
    return out


def removal_split(mg, g):
    """Per-cell absorption and off-group P0 out-scatter coefficients of group g."""
    out_total = mg.scatter[mg.materials, g, :, 0].sum(axis=-1)
    self0 = mg.scatter[mg.materials, g, g, 0]
    return mg.total[mg.materials, g] - out_total, out_total - self0


def directional_terms(mg, g, data, action, faces, cells, moments, k):
    """Group-g P0 balance terms of a directional solution (rates, not normalized)."""
    w, mu, nr = data.angle_weight, data.mu, len(data.area)
    volume = data.area[:, None] * data.height[None, :]
    phi = np.einsum("a,zar->rz", w, cells)
    absorption, outscatter = removal_split(mg, g)
    fission = fission_part(mg, g, moments, k)
    current = np.einsum("a,far->fr", w * mu, faces)
    radial = np.stack([(action[t] @ c.ravel()).reshape(len(mu), nr) for t, c in zip(data.zones, cells)])
    wall = np.zeros_like(cells)
    r = data.wall_region
    wall[:, :, r] = (cells[:, :, r] @ data.wall_angles.T) * (data.wall_perimeter_cm / data.area[r])
    per_layer = lambda f: np.einsum("zar,a,r->z", f, w, data.area) * data.height  # noqa: E731
    t = dict(fission_source=float(np.sum(volume * fission)),
             inscatter=float(np.sum(volume * (data.source[0] - fission))),
             absorption=float(np.sum(volume * absorption * phi)),
             outscatter=float(np.sum(volume * outscatter * phi)),
             leak_bottom=float(-data.area @ current[0]), leak_top=float(data.area @ current[-1]),
             wall_p1=float(per_layer(wall).sum()), radial_net=float(per_layer(radial).sum()),
             radial_gross=float(np.einsum("zar,a,r,z->", abs(radial), w, data.area, data.height)),
             flux_integral=float(np.sum(volume * phi)))
    t["residual"] = (t["fission_source"] + t["inscatter"] - t["absorption"] - t["outscatter"]
                     - t["leak_bottom"] - t["leak_top"] - t["wall_p1"] - t["radial_net"])
    return t


def spot_terms(mg, g, radial_coefficient=None):
    """Same terms for the saved CLOSED/20 field; radial net from the archived local coefficients."""
    phi = mg.saved_moments[g, 0]
    volume = mg.volume
    area = mg.base.area
    absorption, outscatter = removal_split(mg, g)
    fission = fission_part(mg, g, mg.saved_moments, mg.k_saved)
    source = mg.source(g, mg.saved_moments, mg.saved_moments, mg.k_saved)
    current = mg.saved_current[g]
    t = dict(fission_source=float(np.sum(volume * fission)), inscatter=float(np.sum(volume * (source[0] - fission))),
             absorption=float(np.sum(volume * absorption * phi)), outscatter=float(np.sum(volume * outscatter * phi)),
             leak_bottom=float(-area @ current[:, 0]), leak_top=float(area @ current[:, -1]), wall_p1=0.0,
             flux_integral=float(np.sum(volume * phi)))
    closure = (t["fission_source"] + t["inscatter"] - t["absorption"] - t["outscatter"]
               - t["leak_bottom"] - t["leak_top"])
    t["radial_net_from_closure"] = closure
    if radial_coefficient is not None:
        t["radial_net_archived_coefficient"] = float(np.sum(volume * radial_coefficient[g][:, mg.base.zones] * phi))
    return t


def total_production(mg, moments):
    return float(np.sum(mg.volume * mg.production(moments)))


def summarize(rows, production, k):
    keys = rows[0].keys()
    total = {key: sum(r[key] for r in rows) for key in keys}
    norm = {key: v / production for key, v in total.items()}
    leak = norm["leak_bottom"] + norm["leak_top"]
    norm["axial_leakage"] = leak
    norm["leakage_percent_of_losses"] = 100 * leak / (norm["absorption"] + leak)
    norm["leakage_percent_of_production"] = 100 * leak
    norm["k"] = k
    norm["one_over_k"] = 1 / k
    return norm


def field_balance(mg, moments, k, rank2, label):
    t0 = time.perf_counter()
    rows, picked = [], {}
    production = total_production(mg, moments)
    for g in range(NG):
        data = mg.load_group(g, moments, moments, k)
        action = mg.action(g)
        faces, cells = solve_directional(data, action, data.basis if rank2 else None)
        t = directional_terms(mg, g, data, action, faces, cells, moments, k)
        rows.append(t)
        if g + 1 in GROUPS_A:
            picked[g + 1] = {key: v / production for key, v in t.items()}
    out = dict(label=label, summed=summarize(rows, production, k), groups=picked, wall_s=time.perf_counter() - t0)
    out["zone_nufission_share"] = zone_shares(mg, moments)
    return out, rows


def zone_shares(mg, moments):
    p = mg.volume * mg.production(moments)
    return [float(p[:, mg.base.zones == z].sum() / p.sum()) for z in range(3)]


# ---------------------------------------------------------------- group 1 frozen
def group1_frozen(mg, coefficient):
    data = mg.load_group(0)
    action = mg.action(0)
    p = total_production(mg, mg.saved_moments)
    spot = {key: v / p for key, v in spot_terms(mg, 0, coefficient).items()}
    out = dict(map20=spot)
    for name, basis in (("full132", None), ("rank2", data.basis)):
        faces, cells = solve_directional(data, action, basis)
        t = directional_terms(mg, 0, data, action, faces, cells, mg.saved_moments, mg.k_saved)
        t = {key: v / p for key, v in t.items()}
        t["minus_map20"] = {key: t[key] - spot[key] for key in ("absorption", "outscatter", "leak_bottom", "leak_top",
                                                                "flux_integral") if key in spot}
        t["minus_map20"]["radial_net_vs_closure"] = t["radial_net"] - spot["radial_net_from_closure"]
        t["flux_integral_ratio"] = t["flux_integral"] / spot["flux_integral"]
        out[name] = t
    # The same directional axial solver with the archived local coefficients (CLOSED/20 radial form).
    local = local_action(mg, data, coefficient[0])
    faces, cells = solve_directional(data, local, None)
    t = directional_terms(mg, 0, data, local, faces, cells, mg.saved_moments, mg.k_saved)
    t = {key: v / p for key, v in t.items()}
    t["flux_integral_ratio"] = t["flux_integral"] / spot["flux_integral"]
    out["local_coefficient_axial_directional"] = t
    return out


# ---------------------------------------------------------------- B variants
def local_action(mg, data, coefficient):
    """Isotropic local net-loss C_i phi_i per direction, the archived CLOSED/20 radial form."""
    angular = np.outer(data.mn[:, 0], data.angle_weight)
    return np.stack([np.kron(angular, np.diag(coefficient[:, z])) for z in range(3)])


def exponential_weights(data):
    """Characteristic low-face weight in every layer (the end-layer formula of left_face_weights)."""
    na, nr = len(data.mu), len(data.area)
    weights = np.empty((len(data.height), na, nr))
    for z in range(len(data.height)):
        tau = data.total[:, z] * data.height[z] / abs(data.mu[:, None])
        incoming = np.empty_like(tau)
        thin = tau < 1e-3
        incoming[thin] = 0.5 - tau[thin] / 12 + tau[thin] ** 3 / 720
        t = tau[~thin]
        incoming[~thin] = 1 / t - np.exp(-t) / (-np.expm1(-t))
        weights[z] = np.where(data.mu[:, None] > 0, incoming, 1 - incoming)
    return weights


def solve_with_weights(data, radial_action, wleft):
    """solve_directional (full rank) with prescribed layer weights; otherwise identical."""
    nz, na, nr = len(data.height), len(data.mu), len(data.area)
    modes = nr
    plus = np.repeat(data.mu > 0, modes)
    minus = ~plus
    nn, np_ = minus.sum(), plus.sum()
    bottom_emission = np.zeros(np_)
    bottom_reflection = np.zeros((np_, nn))
    saved = []
    region = np.arange(nr)
    diagonal = np.diag_indices(na * nr)
    streaming = np.repeat(data.mu, nr)
    for z, dz in enumerate(data.height):
        h = np.array(radial_action[data.zones[z]], dtype=float, copy=True)
        h[diagonal] += np.tile(data.total[:, z], na)
        h4 = h.reshape(na, nr, na, nr)
        scatter = np.einsum("al,lr,lb->arb", data.mn, data.self_scatter[:, :, z], data.dn)
        h4[:, region, :, region] -= scatter.transpose(1, 0, 2)
        wall = data.wall_region
        h4[:, wall, :, wall] += (data.wall_perimeter_cm / data.area[wall]) * data.wall_angles
        low = h * wleft[z].ravel()
        high = h - low
        low[diagonal] -= streaming / dz
        high[diagonal] += streaming / dz
        source = (data.mn @ data.source[:, :, z]).ravel()
        lp = low[:, plus]
        mat = np.column_stack((low[:, minus] + lp @ bottom_reflection, high[:, plus]))
        rhs = np.column_stack((source - lp @ bottom_emission, -high[:, minus]))
        response = solve(mat, rhs, assume_a="gen", check_finite=True)
        saved.append(response)
        bottom_emission = response[nn:, 0]
        bottom_reflection = response[nn:, 1:]
    modal = np.zeros((nz + 1, na * modes))
    for z in reversed(range(nz)):
        response = saved[z]
        outgoing = response[:, 0] + response[:, 1:] @ modal[z + 1, minus]
        modal[z, minus], modal[z + 1, plus] = outgoing[:nn], outgoing[nn:]
    faces = modal.reshape(nz + 1, na, modes)
    cells = wleft * faces[:-1] + (1 - wleft) * faces[1:]
    return faces, cells


def split_layers(data, parts=2):
    rep = lambda a, axis: np.repeat(a, parts, axis=axis)  # noqa: E731
    return replace(data, height=rep(data.height, 0) / parts, zones=rep(data.zones, 0), total=rep(data.total, 1),
                   self_scatter=rep(data.self_scatter, 2), source=rep(data.source, 2))


def outflow_stats(data, faces, cells):
    bottom = faces[0, data.mu < 0]
    top = faces[-1, data.mu > 0]
    ends = np.r_[bottom.ravel(), top.ravel()]
    volume = data.area[:, None] * data.height[None, :]
    phi = np.einsum("a,zar->rz", data.angle_weight, cells)
    current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
    return dict(negative_outgoing=int((ends < 0).sum()), outgoing_count=int(ends.size),
                worst_outgoing_over_max=float(ends.min() / ends.max()),
                negative_interior_faces=int((faces[1:-1] < 0).sum()), negative_cell_angles=int((cells < 0).sum()),
                group_integral=float(np.sum(volume * phi)),
                end_leakage=float(-data.area @ current[0] + data.area @ current[-1]))


def part_b(mg, moments, k, coefficient):
    out = {}
    for g1 in GROUPS_B:
        g = g1 - 1
        data = mg.load_group(g, moments, moments, k)
        action = mg.action(g)
        res = {}
        res["baseline"] = outflow_stats(data, *solve_directional(data, action, None))
        res["exponential_all_layers"] = outflow_stats(data, *solve_with_weights(data, action, exponential_weights(data)))
        fine = split_layers(data)
        res["layers_24"] = outflow_stats(fine, *solve_directional(fine, action, None))
        res["local_coefficient_radial"] = outflow_stats(data, *solve_directional(data, local_action(mg, data, coefficient[g]), None))
        base = res["baseline"]["group_integral"]
        for v in res.values():
            v["integral_over_baseline"] = v["group_integral"] / base
        out[g1] = res
        print(g1, json.dumps({n: (v["negative_outgoing"], round(v["worst_outgoing_over_max"], 4),
                                   round(v["integral_over_baseline"], 5)) for n, v in res.items()}), flush=True)
    return out


def mesh_sensitivity(mg, moments, k):
    """All groups with sources frozen at the converged full-rank field: axial-mesh and propagation variants."""
    production = total_production(mg, moments)
    variants = dict(baseline_12=lambda d, a: (d, solve_directional(d, a, None)),
                    exponential_12=lambda d, a: (d, solve_with_weights(d, a, exponential_weights(d))))
    for parts in (2, 4):
        variants[f"layers_{12 * parts}"] = (lambda p: lambda d, a: (split_layers(d, p),
                                                                    solve_directional(split_layers(d, p), a, None)))(parts)
    out = {}
    for name, run in variants.items():
        t0 = time.perf_counter()
        acc = dict(leak_bottom=0.0, leak_top=0.0, absorption=0.0, flux_integral=0.0, negative_outgoing=0,
                   negative_interior_faces=0, negative_cell_angles=0, worst_outgoing_over_max=1.0)
        for g in range(NG):
            data = mg.load_group(g, moments, moments, k)
            action = mg.action(g)
            d, (faces, cells) = run(data, action)
            w, mu = d.angle_weight, d.mu
            current = np.einsum("a,far->fr", w * mu, faces)
            phi = np.einsum("a,zar->rz", w, cells)
            volume = d.area[:, None] * d.height[None, :]
            absorption, _ = removal_split(mg, g)
            absorption = np.repeat(absorption, len(d.height) // absorption.shape[1], axis=1)
            acc["leak_bottom"] += float(-d.area @ current[0]) / production
            acc["leak_top"] += float(d.area @ current[-1]) / production
            acc["absorption"] += float(np.sum(volume * absorption * phi)) / production
            acc["flux_integral"] += float(np.sum(volume * phi)) / production
            s = outflow_stats(d, faces, cells)
            for key in ("negative_outgoing", "negative_interior_faces", "negative_cell_angles"):
                acc[key] += s[key]
            acc["worst_outgoing_over_max"] = min(acc["worst_outgoing_over_max"], s["worst_outgoing_over_max"])
        acc["axial_leakage"] = acc["leak_bottom"] + acc["leak_top"]
        acc["wall_s"] = time.perf_counter() - t0
        out[name] = acc
        print(name, json.dumps(acc), flush=True)
    base = out["baseline_12"]
    for v in out.values():
        v["leakage_minus_baseline_pcm_first_order"] = -1e5 * (v["axial_leakage"] - base["axial_leakage"])
        v["absorption_minus_baseline_pcm_first_order"] = -1e5 * (v["absorption"] - base["absorption"])
    return out


def isotropic_exchange_sensitivity(mg, moments, k):
    """Frozen-source sweep with the isotropic dense white-response exchange R^-1 - diag(total) per group and zone."""
    from d4a_white_radial_response import read_white_response
    production = total_production(mg, moments)
    acc = dict(leak_bottom=0.0, leak_top=0.0, absorption=0.0, flux_integral=0.0, negative_outgoing=0)
    t0 = time.perf_counter()
    for g in range(NG):
        data = mg.load_group(g, moments, moments, k)
        blocks = []
        for z in range(3):
            r = read_white_response(z + 1, g + 1)
            blocks.append(np.linalg.solve(r.matrix, np.eye(len(r.area))) - np.diag(r.total_xs))
        angular = np.outer(data.mn[:, 0], data.angle_weight)
        action = np.stack([np.kron(angular, b) for b in blocks])
        faces, cells = solve_directional(data, action, None)
        current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
        phi = np.einsum("a,zar->rz", data.angle_weight, cells)
        volume = data.area[:, None] * data.height[None, :]
        absorption, _ = removal_split(mg, g)
        acc["leak_bottom"] += float(-data.area @ current[0]) / production
        acc["leak_top"] += float(data.area @ current[-1]) / production
        acc["absorption"] += float(np.sum(volume * absorption * phi)) / production
        acc["flux_integral"] += float(np.sum(volume * phi)) / production
        acc["negative_outgoing"] += outflow_stats(data, faces, cells)["negative_outgoing"]
    acc["axial_leakage"] = acc["leak_bottom"] + acc["leak_top"]
    acc["wall_s"] = time.perf_counter() - t0
    print("isotropic_dense", json.dumps(acc), flush=True)
    return acc


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parts", default="A,G1,B")
    args = ap.parse_args()
    parts = set(args.parts.split(","))
    OUT.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()
    mg = Multigroup(load_all_tracks=False)
    _, scatter, fission, _ = __import__("d4a_3d_reference_xs").original_xs()
    offgroup = scatter[:, :, :, 0].copy()
    offgroup[:, np.arange(NG), np.arange(NG)] = 0.0
    coefficient = radial_response(WORK, offgroup, fission)       # (group, region, zone), CLOSED/20 archived
    with np.load(MG_OUT / "full_converged.npz") as z:
        full_m, full_k = z["moments"], float(z["k"])
    with np.load(MG_OUT / "rank2_converged.npz") as z:
        rank2_m, rank2_k = z["moments"], float(z["k"])
    report = dict(inputs=dict(full=str(MG_OUT / "full_converged.npz"), rank2=str(MG_OUT / "rank2_converged.npz")))
    ref = json.load(open(REFERENCE_3D))
    report["independent_3d_and_ce"] = {
        case: dict(k_3d=c["independent_3d_k"],
                   leakage_percent={s: c["estimands"]["total_leakage_percentage_points"][s] for s in ("independent_3d", "ce")},
                   reactivity_pcm={s: c["estimands"]["reactivity_pcm"][s] for s in ("independent_3d", "ce")},
                   zone_share_percent={s: [c["estimands"][f"{z}_share_percentage_points"][s] for z in ("lower", "middle", "upper")]
                                       for s in ("independent_3d", "ce")})
        for case, c in ref["cases"].items()}
    if "A" in parts:
        p_spot = total_production(mg, mg.saved_moments)
        spot_rows = [spot_terms(mg, g, coefficient) for g in range(NG)]
        spot = summarize([{k: v for k, v in r.items()} for r in spot_rows], p_spot, mg.k_saved)
        spot["zone_nufission_share"] = zone_shares(mg, mg.saved_moments)
        report["map20_spot"] = dict(summed=spot, groups={g: {k: v / p_spot for k, v in spot_rows[g - 1].items()}
                                                          for g in GROUPS_A})
        print("map20", json.dumps(spot), flush=True)
        for label, m, k, rank2 in (("rank2", rank2_m, rank2_k, True), ("full132", full_m, full_k, False)):
            report[label], _ = field_balance(mg, m, k, rank2, label)
            print(label, json.dumps(report[label]["summed"]), flush=True)
    if "G1" in parts:
        report["group1_frozen_at_map20"] = group1_frozen(mg, coefficient)
        print("group1", json.dumps(report["group1_frozen_at_map20"])[:2000], flush=True)
    if "M" in parts:
        report["frozen_source_mesh_sensitivity"] = mesh_sensitivity(mg, full_m, full_k)
    if "I" in parts:
        report["frozen_source_isotropic_exchange"] = isotropic_exchange_sensitivity(mg, full_m, full_k)
    if "B" in parts:
        report["negative_outflow_variants"] = part_b(mg, full_m, full_k, coefficient)
    report["total_wall_s"] = time.perf_counter() - t_all
    path = OUT / f"diagnosis_{'-'.join(sorted(parts))}_{time.strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print("report", path)


if __name__ == "__main__":
    main()
