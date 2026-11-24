"""Compare the AAA shared-model axial momentum scores with map025, without transport."""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree

import numpy as np

from aaa_shared_current_field import (
    AUDIT, SETUP, SPOT, digest, read_native_field, recover, track_data,
)
from aaa_shared_current_planes import WIDTH
from aaa_white_spectrum_shares import BASELINE
from reference_statistics import bootstrap_block_means, contiguous_blocks


RUN = SPOT.parent / "momentum_run"

K, MATERIAL, BEFORE, AFTER = slice(0, 13), slice(13, 25), slice(25, 37), slice(37, 49)
J, PHI, NU, JVOL = slice(49, 62), slice(62, 74), 74, slice(75, 87)
COMPONENTS = ("face_to_layer", "moment_gradient", "material", "white_wall", "balance_residual")


def read_spot():
    field = json.loads((AUDIT / "field.json").read_text())
    moments = json.loads((AUDIT / "moments.json").read_text())
    track = SETUP / "initial_axial_track.xsm"
    axial = SPOT / "closed_axial.xsm"
    if (digest(track) != field["track_sha256"] or digest(axial) != field["axial_sha256"] or
            moments["inputs"][axial.name] != field["axial_sha256"] or
            moments["inputs"][track.name] != field["track_sha256"] or
            digest(SPOT / "candidate_system.xsm") != moments["inputs"]["candidate_system.xsm"]):
        raise ValueError("Saved SPOT inputs do not match the current and momentum balances")
    key, _, weights, polys, area, volume, _, _ = track_data(track)
    cell, face = recover(read_native_field(axial)[0], key, weights, polys)
    norm = field["global_nu_fission"]
    k = np.einsum("grz,r->z", (face[:, 0] + 2 * face[:, 2]) / 3, area)[::4] / norm
    jvol = np.einsum("grz,rz->z", cell[:, 1], volume).reshape(12, 4).sum(axis=1) / WIDTH / norm
    profile = dict(K=k, D=-np.diff(k) / WIDTH, C=np.array(moments["material_collision_per_cm"]) / norm,
                   W=np.array(moments["inferred_wall_per_cm"]) / norm, Jvol=jvol,
                   J=np.array([f["net_per_global_nufission"] for f in field["planes"]]),
                   Phi=np.array(field["layer_scalar_flux_per_global_nufission"]))
    np.testing.assert_allclose(profile["D"], np.array(moments["drive_per_cm"]) / norm, rtol=2e-13)
    np.testing.assert_allclose(profile["D"], profile["C"] + profile["W"], atol=4e-16)
    return profile


def mc_profile(mean):
    production = mean[..., NU, None]
    k = mean[..., K] / production
    before = mean[..., BEFORE] / (WIDTH * production)
    after = mean[..., AFTER] / (WIDTH * production)
    return dict(K=k, D=-np.diff(k, axis=-1) / WIDTH, C=mean[..., MATERIAL] / (WIDTH * production),
                W=before - after, Wbefore=before, Wafter=after, J=mean[..., J] / production,
                Phi=mean[..., PHI] / (WIDTH * production), Jvol=mean[..., JVOL] / (WIDTH * production))


def layer_scores(profile):
    residual = profile["D"] - profile["C"] - profile["W"]
    return {**profile, "residual": residual}


def mirrored(profile):

    even = lambda x: (x[..., :6] + x[..., ::-1][..., :6]) / 2
    odd = lambda x: (x[..., ::-1][..., :6] - x[..., :6]) / 2
    pair = lambda x: (x[..., 1:] + x[..., :-1]) / 2
    grad = np.diff(even(profile["Phi"]), axis=-1) / WIDTH
    current = odd(profile["J"])[..., 1:]
    jvol = pair(odd(profile["Jvol"]))
    drive = pair(odd(profile["D"]))
    if any(np.any(a <= 0) for a in (grad, current, jvol, drive)):
        raise ValueError("Unresolved folded gradient, drive, or signed current")
    c = pair(odd(profile["C"])) / jvol
    w = pair(odd(profile["W"])) / jvol
    h = drive / jvol
    return dict(response=current / grad, face_to_layer=current / jvol, moment_gradient=drive / grad,
                material=c, white_wall=w, balance_residual=h - c - w, total_damping=h)


def log_mean(x, y):

    relative = (x - y) / y
    return y * np.divide(relative, np.log1p(relative), out=np.ones_like(relative), where=relative != 0)


def attribute(spot, mc):
    """Exact additive split of the symmetric-face ratio R_SPOT/R_MC - 1, in pp."""
    r = spot["response"] / mc["response"]
    common = 100 * log_mean(r, 1.0)
    terms = {name: common * np.log(spot[name] / mc[name]) for name in COMPONENTS[:2]}
    damping_mean = log_mean(mc["total_damping"], spot["total_damping"])
    for name in COMPONENTS[2:]:
        terms[name] = common * (mc[name] - spot[name]) / damping_mean
    total = 100 * (r - 1)
    np.testing.assert_allclose(sum(terms.values()), total, rtol=2e-11, atol=1e-10)
    return {**terms, "total": total}


def dominance(terms):


    margins = {}
    for name in COMPONENTS[:-1]:
        others = np.maximum.reduce([abs(terms[k]) for k in COMPONENTS if k != name])
        hurdle = np.maximum(others, 0.5 * terms["total"])
        margins[name] = (terms[name] - hurdle).min(axis=-1)
    return margins


def as_lists(values):
    return {k: np.asarray(v).tolist() for k, v in values.items()}


def intervals(values, rules):
    return {k: np.quantile(v, [rules["lower_quantile"], rules["upper_quantile"]], axis=0,
                           method=rules["quantile_method"]).tolist() for k, v in values.items()}


def closure_band(point, samples, rules):
    """Two-sided 90% max-standardized-deviation band, simultaneous across 12 layers."""
    se = np.std(samples, axis=0, ddof=1)
    if np.any(se <= 0):
        raise ValueError("Cannot estimate joint balance uncertainty with zero standard error")
    largest = np.max(abs((samples - point) / se), axis=-1)
    coverage = rules["upper_quantile"] - rules["lower_quantile"]
    critical = np.quantile(largest, coverage, method=rules["quantile_method"])
    widen = critical * se
    return dict(coverage=coverage, absolute_max_z_quantile=float(critical),
                intervals=np.stack([point - widen, point + widen]).tolist(),
                zero_inside_all=bool(np.all(abs(point) <= widen)))


def analyze(history, rules):
    spot = layer_scores(read_spot())
    mc = layer_scores(mc_profile(history.mean(axis=0)))
    s, m = mirrored(spot), mirrored(mc)
    terms = attribute(s, m)
    report = dict(
        method=("R=J_face/grad(phi)=(J_face/Jvol)*(D/grad(phi))/H. D=-delta(K)/12.5. "
                "H=C/Jvol+W/Jvol+residual/Jvol. At each of five interior depths, fold the two ends first, "
                "then average the two adjacent layers for Jvol, D, C and W. Logarithmic-mean decomposition "
                "assigns additive signed percentage points: L(r,1)*100 times log drive/sampling ratio, "
                "or (H_i,MC-H_i,SPOT)/L(H_MC,H_SPOT), where r=R_SPOT/R_MC. "
                "No angular term or sampling mismatch is allocated to W."),
        units=("Signed +z; K and J at 13 faces per total nu-fission. D,C,W and residual are layer integrals "
               "divided by 12.5 cm and by total nu-fission. Phi and Jvol are track-length integrals divided "
               "by the same factors. C is total collision removal; in the common isotropic model the expected "
               "first moment of angular births vanishes. MC W is the difference of measured pre/post wall "
               "momentum; SPOT W is the projected balance remainder."),
        scope=("Decomposition of the observed response at the two converged fields, not a prediction of the "
               "effect of changing the solver. Both 5- and 10-batch 5th/95th percentiles use paired draws for "
               "all faces, layers and denominator. A positive dominance-margin lower bound requires a "
               "contribution larger than half the discrepancy and every other absolute contribution at every "
               "one of the five depths."),
        z_cm=(np.arange(13) * WIDTH).tolist(), paired_depth_cm=(np.arange(1, 6) * WIDTH).tolist(),
        active_batches=len(history), spot=as_lists(spot), openmc=as_lists(mc),
        spot_factors=as_lists(s), openmc_factors=as_lists(m), terms_pp=as_lists(terms),
        dominance_margin_pp=as_lists(dominance(terms)), blocks={})
    for length in rules["block_lengths"]:
        blocks = contiguous_blocks(history, length, rules["minimum_blocks"])
        draws, _ = bootstrap_block_means(blocks, rules["bootstrap_replicates"], rules["bootstrap_seed"] + length)
        profiles = layer_scores(mc_profile(draws))
        factors = mirrored(profiles)
        components = attribute(s, factors)
        report["blocks"][str(length)] = dict(
            count=len(blocks), replicates=rules["bootstrap_replicates"],
            openmc=intervals(profiles, rules), factors=intervals(factors, rules), terms_pp=intervals(components, rules),
            dominance_margin_pp=intervals(dominance(components), rules),
            residual_joint_band=closure_band(mc["residual"], profiles["residual"], rules))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    args = parser.parse_args()
    rules_path = BASELINE / "statistical_rules.json"
    rules = json.loads(rules_path.read_text())
    settings = ElementTree.parse(args.run / "settings.xml").getroot()
    inactive = int(settings.findtext("inactive"))
    last = int(settings.findtext("batches"))
    batch_path = args.run / "batches.tsv"
    raw = np.loadtxt(batch_path, ndmin=2)
    if raw.shape != (last - inactive, 88) or not np.all(np.isfinite(raw)):
        raise ValueError("Expected one complete finite score vector per active batch")
    np.testing.assert_array_equal(raw[:, 0], np.arange(inactive + 1, last + 1))
    history = raw[:, 1:]
    if np.any(history[:, K] < 0) or np.any(history[:, PHI] <= 0) or np.any(history[:, NU] <= 0):
        raise ValueError("Unphysical sampled K, flux or production")
    report = analyze(history, rules)
    paths = (rules_path, args.run / "settings.xml", batch_path, AUDIT / "moments.json", AUDIT / "field.json")
    report["input_sha256"] = {p.name: digest(p) for p in paths}
    (args.run / "comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

# ---------------------------------------------------------------------------
# RECONSTRUCTED SOURCE. The original aaa_shared_momentum_compare.py was untracked and was deleted
# in the 2026-11-24 cleanup of validation/axial_material/. It was rebuilt
# on 2026-11-25 by hand from __pycache__/aaa_shared_momentum_compare.cpython-312.pyc
# (dated 2026-11-23). Compiling it with CPython 3.12 reproduces that file's
# bytecode, constants, names, exception tables and line-number tables exactly.
# Original comments and the layout inside multi-line expressions could not be
# recovered; former comment-only lines are left blank.
