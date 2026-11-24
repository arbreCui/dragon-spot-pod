"""Score fixed-source AAA radial-space comparisons against the archived OpenMC tallies."""

from hashlib import file_digest
import json
from pathlib import Path

import numpy as np

from aaa_live_white_observables import reference, region_observations
from aaa_white_return_binding import NG, read_group
from aaa_white_spectrum_endpoints import ENDS, ce_endpoints, paired_ce_draws
from aaa_white_spectrum_shares import ART, evaluate_shares


OUTPUT = ART / "aaa-original-wall-full-radial-20261118"


def attribution(rank1, full, ce):
    """Signed bias decomposition in percentage points of the same CE score."""
    original = 100 * (rank1 / ce - 1)
    remaining = 100 * (full / ce - 1)
    explained = 100 * (rank1 - full) / ce
    np.testing.assert_allclose(original, remaining + explained, rtol=2e-13, atol=2e-12)
    result = dict(rank1_bias_percent=original, full_bias_percent=remaining, rank_contribution_pp=explained)
    # The fraction is defined relative to the signed original excess. An interval
    # spanning a zero denominator does not identify the fraction of that excess.
    gap = rank1 - ce
    if np.all(gap > 0) or np.all(gap < 0):
        result["fraction_of_rank1_bias_percent"] = 100 * (rank1 - full) / gap
    return result


def serialise(item):
    if isinstance(item, dict):
        return {key: serialise(value) for key, value in item.items()}
    if isinstance(item, list):
        return [serialise(value) for value in item]
    if isinstance(item, (np.ndarray, np.generic)):
        return item.tolist()
    return item


def rename_spaces(item):
    """The reused share routine names its two input slots after the older wall experiment."""
    if isinstance(item, dict):
        return {key.replace("legacy", "rank1").replace("geometric", "full_radial"): rename_spaces(value)
                for key, value in item.items()}
    if isinstance(item, list):
        return [rename_spaces(value) for value in item]
    return item


def extract_observables(full_face, full_scalar):
    """Integrate the native physical fields [group, direction, axial face, region]."""
    for array, shape in ((full_face, (NG, 32, 49, 8)), (full_scalar, (NG, 48, 8))):
        if array.shape != shape or array.dtype != np.float64 or not np.isfinite(array).all():
            raise ValueError("Incomplete or nonfinite physical field")
    k, fisour, saved_norm, _, materials, area, volume, published = reference()
    rank_scalar = np.empty_like(full_scalar)
    outgoing = np.zeros((2, 2), dtype=np.float64)  # modelling choice, end
    regional_outgoing = np.zeros((2, 2, 8))  # modelling choice, end, region
    max_scalar_difference = 0.
    negative_outward = np.zeros((2, 2), dtype=int)
    groups_negative_outward = np.zeros((2, 2), dtype=int)
    negative_strength = np.zeros((2, 2))
    max_vacuum = 0.
    for g in range(NG):
        f = read_group(g+1).field
        w = f["w"].astype(float)
        np.testing.assert_array_equal(area, f["vol2d"])
        np.testing.assert_array_equal(materials.T+1, f["mat"])
        rank_scalar[g] = f["flux"][0, 0]
        rank_trace = f["face"][:, 0, :, None] * f["basis"][:, 0].astype(float)
        for mode, (trace, scalar) in enumerate(zip((rank_trace, full_face[g]),
                                                    (rank_scalar[g], full_scalar[g]), strict=True)):
            scale = np.max(abs(trace))
            if scale == 0:
                raise ValueError(f"Empty angular field for group {g+1}")
            p0 = w @ (.5*(trace[:, :-1] + trace[:, 1:])).reshape(32, -1)
            mismatch = float(np.max(abs(p0.reshape(48, 8)-scalar)) / scale)
            if mismatch > 2e-13:
                raise ValueError(f"Group {g+1} angular field does not reconstruct its P0")
            max_scalar_difference = max(max_scalar_difference, mismatch)
            for i, (z, sign) in enumerate(((0, -1), (-1, 1))):
                take = sign*f["mu"] > 0
                half = trace[take, z, :]
                vacuum = np.max(abs(trace[~take, z, :])) / scale
                if vacuum > 1e-12:
                    raise ValueError(f"Non-vacuum incoming field on {ENDS[i]} in group {g+1}")
                max_vacuum = max(max_vacuum, vacuum)
                negative_outward[mode, i] += np.count_nonzero(half < 0)
                groups_negative_outward[mode, i] += np.any(half < 0)
                negative_strength[mode, i] += (w[take] @ np.minimum(half, 0)) @ area
                scalar_half = w[take] @ half
                outgoing[mode, i] += scalar_half @ area
                regional_outgoing[mode, i] += scalar_half * area

    scale = k / fisour
    scores = []
    np.testing.assert_allclose(regional_outgoing.sum(axis=2), outgoing, rtol=3e-14, atol=0)
    for field, strength, regions in zip((rank_scalar, full_scalar), outgoing, regional_outgoing, strict=True):
        raw = region_observations((field.sum(axis=0).T * scale) * volume)
        for i, row in enumerate(raw):
            row["outgoing_scalar"] = strength[i] * scale
            row["outgoing_scalar_by_region"] = regions[i] * scale
        scores.append(raw)
    for computed, saved in zip(scores[0], published, strict=True):
        for key in saved:
            np.testing.assert_allclose(computed[key]/saved_norm, saved[key], rtol=5e-13, atol=0)
    checks = dict(angular_p0_max_abs_difference_over_peak_trace=max_scalar_difference,
                  incoming_vacuum_max_over_peak_trace=max_vacuum,
                  negative_outgoing_angles_bottom_top={label: negative_outward[i].tolist()
                                                       for i, label in enumerate(("rank1", "full_radial"))},
                  groups_with_negative_outgoing_angles_bottom_top={
                      label: groups_negative_outward[i].tolist() for i, label in enumerate(("rank1", "full_radial"))},
                  signed_negative_fraction_of_end_strength_percent={
                      label: (100*negative_strength[i]/outgoing[i]).tolist() for i, label in enumerate(("rank1", "full_radial"))})
    for name, field in (("rank1", rank_scalar), ("full_radial", full_scalar)):
        checks[name+"_p0"] = dict(nonpositive_count=int(np.count_nonzero(field <= 0)),
                                   negative_count=int(np.count_nonzero(field < 0)),
                                   minimum=float(field.min()),
                                   nonpositive_counts_by_region=np.count_nonzero(field <= 0, axis=(0, 1)).tolist(),
                                   groups_with_nonpositive=(np.flatnonzero(np.any(field <= 0, axis=(1, 2)))+1).tolist())
    return rank_scalar, scores, checks


def evaluate_full_radial_observables(full_face, full_scalar):
    rank_scalar, (raw_old, raw_full), checks = extract_observables(full_face, full_scalar)
    shares = rename_spaces(evaluate_shares(rank_scalar, full_scalar))
    k, fisour, saved_norm, *_ = reference()
    full_norm = shares["full_radial"]["global_nufission"]
    np.testing.assert_allclose(shares["rank1"]["global_nufission"], saved_norm, rtol=3e-14, atol=0)
    if full_norm <= 0 or not np.isfinite(full_norm):
        raise ValueError("Invalid full-radial nu-fission normalization")
    ce = ce_endpoints()
    point, draws = paired_ce_draws()
    ends = {}
    for i, end in enumerate(ENDS):
        quantities = {}
        for key in raw_old[i]:
            old = raw_old[i][key] / saved_norm
            full = raw_full[i][key] / full_norm
            fixed = raw_full[i][key] / saved_norm
            result = dict(rank1=old, full_own_norm=full, full_fixed_norm=fixed,
                          own_norm_change=full-old, fixed_norm_change=fixed-old,
                          own_norm_change_percent=100*(full / old-1), fixed_norm_change_percent=100*(fixed / old-1))
            if key in ce[i]:
                c = ce[i][key]
                result.update(ce=c, own_norm_attribution=attribution(old, full, c),
                              fixed_norm_attribution=attribution(old, fixed, c))
            if key in ("outgoing_scalar", "fuel_12p5_sum"):
                j = ("outgoing_scalar", "fuel_12p5_sum").index(key)
                np.testing.assert_allclose(point[i, j], c, rtol=5e-13, atol=0)
                for norm, numerator in (("own", full), ("fixed", fixed)):
                    intervals = {}
                    for length, sample in draws.items():
                        measures = attribution(old, numerator, sample[:, i, j])
                        intervals[str(length)] = {name: np.quantile(series, [.05, .95], method="higher")
                                                  for name, series in measures.items()}
                    result[norm+"_norm_q05_q95"] = intervals
            quantities[key] = result
        # Divide all eight regional changes by one total CE end tally. This lets
        # the regional percentage points add to the independently scored full face.
        fixed = quantities["outgoing_scalar_by_region"]
        regional_pp = 100 * fixed["fixed_norm_change"] / ce[i]["outgoing_scalar"]
        net_pp = -quantities["outgoing_scalar"]["fixed_norm_attribution"]["rank_contribution_pp"]
        np.testing.assert_allclose(regional_pp.sum(), net_pp, rtol=3e-14, atol=2e-12)
        contributions = dict(regions_1based=list(range(1, 9)), full_minus_rank1_pp=regional_pp,
                             summed_pp=regional_pp.sum(), independently_scored_total_pp=net_pp)
        if abs(net_pp) > 1e-12:
            contributions["percent_of_net_change"] = 100*regional_pp/net_pp
        quantities["fixed_norm_regional_end_strength_contributions"] = contributions
        ends[end] = quantities
    return serialise(dict(
        ends=ends, fission_shares=shares, field_checks=checks,
        normalization=dict(k64=k, native_fisour=fisour, rank1_global_nufission=saved_norm,
                           full_radial_global_nufission=full_norm, change_percent=100*(full_norm/saved_norm-1)),
        endpoint_ce_reference="aaa-ce-endface-run-20261118/statepoint.2100.h5",
        finest_ce_fuel_layer_cm=12.5, fuel_rings_1based=[4, 5, 6, 7],
        endpoint_resampling=dict(active_batches=2000, contiguous_block_lengths=[5, 10], replicates=4000,
                                 seeds=[310042, 310047], quantiles=[.05, .95], method="higher",
                                 source_of_uncertainty="CE sampling only; the two SPOT fields are deterministic"),
        rank_contribution_definition="100*(rank1-full)/CE; fraction is 100*(rank1-full)/(rank1-CE)",
        scope="Independent fixed external sources for 370 groups on the original white wall."))


def score(output=OUTPUT):
    path = output / "fields.npz"
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    native = json.loads((output / "native.json").read_text())
    if digest != native["outputs"]["fields.npz"]:
        raise ValueError("Physical fields do not match the native rank comparison")
    with np.load(path, allow_pickle=False) as saved:
        np.testing.assert_array_equal(saved["group"], np.arange(1, NG+1))
        result = evaluate_full_radial_observables(saved["full_face"], saved["full_scalar"])
    result["fields_sha256"] = digest
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    (output / "observables.json").write_text(text)
    return result


if __name__ == "__main__":
    score()
