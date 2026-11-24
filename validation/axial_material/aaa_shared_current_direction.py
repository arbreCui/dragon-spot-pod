"""Read-only whole-section angular and spatial bounds for the shared AAA eigenfields."""

import json

import numpy as np
from scipy.optimize import linprog

from aaa_shared_current_field import (
    AUDIT, NA, NG, NR, SETUP, SPOT, digest, read_native_field, recover, track_data,
)
from aaa_shared_current_planes import (
    BASELINE, CURRENT, FISSION, FLUX, NEGATIVE, POSITIVE, WIDTH, read_mg_history,
)
from reference_statistics import bootstrap_block_means, contiguous_blocks


def solve_angular_lp(cost, matrix, target):
    """Variables are quadrature-weighted, normalized angular masses; the LP is dimensionless."""
    fit = linprog(cost, A_eq=matrix, b_eq=target, bounds=(0, None), method="highs",
                  options={"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10})
    if not fit.success:
        raise ValueError(f"Angular moment problem failed: {fit.message}")
    np.testing.assert_allclose(matrix @ fit.x, target, atol=1e-9, rtol=1e-9)
    dual = fit.eqlin.marginals
    if np.min(cost - matrix.T @ dual) < -1e-8:
        raise ValueError("Moment-bound dual certificate failed")
    np.testing.assert_allclose(target @ dual, fit.fun, atol=1e-8)
    return float(fit.fun)


def spot_observations():
    field = json.loads((AUDIT/"field.json").read_text())
    track, axial = SETUP/"initial_axial_track.xsm", SPOT/"closed_axial.xsm"
    if digest(track)!=field["track_sha256"] or digest(axial)!=field["axial_sha256"]:
        raise ValueError("SPOT transport field differs from the original current audit")
    key, mu, weights, pl, area, volume, _, _ = track_data(track)
    raw, _ = read_native_field(axial)
    cell, faces = recover(raw, key, weights, pl)
    norm = field["global_nu_fission"]
    # Order: surface, polynomial moment. Energy and radial contributions are summed before bounding.
    moment = np.einsum("glrz,r->zl", faces[..., ::4], area)/norm
    layers = (cell[:, 0]*volume).sum(axis=(0, 1)).reshape(12, 4).sum(axis=1)/norm/WIDTH
    np.testing.assert_allclose(moment[:, 1], [p["net_per_global_nufission"] for p in field["planes"]], atol=1e-15)
    np.testing.assert_allclose(layers, field["layer_scalar_flux_per_global_nufission"], rtol=1e-13)
    lower = raw[:, -NR*NA:].reshape(NG, NR, NA)
    if lower.min() < 0:
        raise ValueError("Lower-boundary directional positivity was not established")
    np.testing.assert_allclose(np.einsum("grn,r,n->", lower, area, weights*abs(mu))/norm, abs(moment[0,1]))
    return mu, pl, moment, layers


def nonnegative_bounds(mu, pl, moment):
    """Sharp bounds for Q=sum |mu| mass respecting the stored 3 moments, including P1."""
    gross_bounds = []
    for i, m in enumerate(moment):
        permitted = np.ones(NA, dtype=bool)
        if i == 0:
            permitted = mu < 0
        elif i == len(moment)-1:
            permitted = mu > 0
        matrix = pl[permitted].T
        cost = abs(mu[permitted])
        target = m/m[0]
        lower = solve_angular_lp(cost, matrix, target)*m[0]
        upper = -solve_angular_lp(-cost, matrix, target)*m[0]
        gross_bounds.append([lower, upper])
    gross = np.array(gross_bounds)
    np.testing.assert_allclose(gross[[0,-1]], np.broadcast_to(abs(moment[[0,-1],1,None]), (2,2)),
                               atol=2e-11)
    return gross


def negative_mass_for_mc(mu, pl, moment, imbalance):
    """Least possible negative mass / SPOT surface P0 if its imbalance matches the MG value."""
    measures = np.vstack((pl.T, abs(mu)))
    constraints = np.column_stack((measures, -measures))
    cost = np.r_[np.zeros(NA), np.ones(NA)]
    minimum = []
    # At the vacuum ends both imbalances have unit magnitude. At the central plane
    # the exact SPOT net current vanishes by symmetry, so a relative comparison is unstable.
    for i in (1,2,3,4,5,7,8,9,10,11):
        m = moment[i]
        target = np.r_[m, abs(m[1])/imbalance[i]]/m[0]
        minimum.append(solve_angular_lp(cost, constraints, target))
    return np.array(minimum)


def compare_means(mean, spot_moment, spot_layers):
    nu = mean[..., FISSION].sum(axis=-1, keepdims=True)
    ref_flux = mean[..., FLUX]/WIDTH/nu
    ref_net = mean[..., CURRENT]/nu
    gross = (mean[..., POSITIVE]-mean[..., NEGATIVE])/nu
    imbalance = abs(ref_net)/gross
    def fold(current, flux):
        j = (current[..., ::-1]-current)[..., 1:6]/2
        phi = (flux[..., ::-1]+flux)[..., :6]/2
        mean_phi = (phi[..., 1:]+phi[..., :-1])/2
        return j, mean_phi, np.diff(phi, axis=-1)/WIDTH
    js, ps, gs = fold(spot_moment[:, 1], spot_layers)
    jm, pm, gm = fold(ref_net, ref_flux)
    current_contrast = (js/ps)/(jm/pm)
    slope_contrast = (ps/gs)/(pm/gm)
    np.testing.assert_allclose(current_contrast*slope_contrast, (js/gs)/(jm/gm), rtol=5e-15)
    return dict(gross_per_nufission=gross, unsigned_imbalance=imbalance,
                mirror_current_over_adjacent_flux_ratio=current_contrast,
                mirror_adjacent_flux_over_gradient_ratio=slope_contrast,
                mirror_current_over_gradient_ratio=current_contrast*slope_contrast)


def main():
    mu, pl, moments, layers = spot_observations()
    bounds = nonnegative_bounds(mu, pl, moments)
    b_spot = abs(moments[:,1,None])/bounds[:, ::-1]
    rules = json.loads((BASELINE/"statistical_rules.json").read_text())
    data, _ = read_mg_history(rules)
    point = compare_means(data.mean(axis=0), moments, layers)
    neg = negative_mass_for_mc(mu, pl, moments, point["unsigned_imbalance"])
    report = dict(scope="Shared AAA, map025, whole cross-section and energy-integrated surface quantities.",
                  coordinates_cm=(np.arange(13)*WIDTH).tolist(), moments_P0_P1_P2_per_nufission=moments.tolist(),
                  spot_gross_bounds_if_nonnegative=bounds.tolist(), spot_imbalance_bounds_if_nonnegative=b_spot.tolist(),
                  angular_bound="Sharp linear bounds on abs-cosine moment Q given stored P0,P1,P2 on all 32 "
                                "ordinates, nonnegative area- and energy-integrated flux, and vacuum at ends.",
                  positivity="Lower-face directions checked directly. Interior LP feasibility is not evidence "
                             "of positivity of the realized direction field; those 32 fluxes were not saved.",
                  spot_lower_trace_all_nonnegative=True, minimum_negative_mass_face_indices=[1,2,3,4,5,7,8,9,10,11],
                  minimum_negative_mass_relative_to_signed_P0_to_match_MG_imbalance=neg.tolist(),
                  negative_mass_test="Allow arbitrary signed SN32 flux masses while retaining all stored face "
                                     "moments; minimize total negative mass subject to Q=abs(J_SPOT)/imbalance_MG.",
                  openmc_active_batches=len(data),
                  openmc_and_unconditional_spatial_ratios={k:v.tolist() for k,v in point.items()},
                  mirror_internal_depths_cm=(np.arange(1,6)*WIDTH).tolist(),
                  spatial_factorization="S is the arithmetic mean of the two neighboring 12.5-cm whole-section "
                                        "layer means, G their difference per cm, and J the shared face current. "
                                        "The ratio for J/G factors exactly into ratios of J/S and S/G, after mirror folding.",
                  blocks={})
    for length in rules["block_lengths"]:
        blocks = contiguous_blocks(data, length, rules["minimum_blocks"])
        means, _ = bootstrap_block_means(blocks, rules["bootstrap_replicates"], rules["bootstrap_seed"]+length)
        sampled = compare_means(means, moments, layers)
        quantiles = {k:np.quantile(v, [rules["lower_quantile"], rules["upper_quantile"]], axis=0,
                                   method=rules["quantile_method"]) for k,v in sampled.items()}
        # A conservative diagnostic using the *upper* reference imbalance: requiring less
        # gross current cannot increase the minimum negative mass while still above the feasible Q range.
        idx = report["minimum_negative_mass_face_indices"]
        if np.any(quantiles["unsigned_imbalance"][1, idx] >= b_spot[idx,0]):
            raise ValueError("A confidence endpoint entered the nonnegative moment interval")
        conservative = negative_mass_for_mc(mu, pl, moments, quantiles["unsigned_imbalance"][1])
        report["blocks"][length] = {**{k:v.tolist() for k,v in quantiles.items()},
            "minimum_negative_mass_if_MG_imbalance_at_upper95":conservative.tolist()}
    (AUDIT/"direction.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__=="__main__":
    main()
