"""Integrate 370 independent AAA solutions on the archived end-face and fuel scoring mesh."""

import json
from functools import lru_cache

import h5py
import numpy as np

from aaa_ce_endface_result import read_cumulative
from aaa_end_layer_shape import CE, CORRECTED, FUEL, WIDTH, ce_batches
from aaa_live_white_observables import field_moments, reference, region_observations
from aaa_white_return_binding import NG, read_group
from qualified_snapshot_ingestion import list_handles
from reference_statistics import bootstrap_block_means, contiguous_blocks
from snapshot_control_preflight import _open_xsm


ENDS = ("bottom", "top")
TOTALS = ("outgoing_scalar", "fuel_3p125_sum", "fuel_12p5_sum")


def ce_endpoints():
    """Use the cumulative final 2,000-batch tally for point estimates on like supports."""
    with h5py.File(CE / "statepoint.2100.h5", "r") as state:
        if int(state["current_batch"][()]) != 2100 or int(state["n_realizations"][()]) != 2000:
            raise ValueError("Incomplete reference end-face tally")
        totals = read_cumulative(state)
        tally = state["tallies/tally 1"]
        index = list(tally["score_bins"][()]).index(b"flux")
        flux = tally["results"][:, index, 0].reshape(12, 8)
    reviewed = json.loads((CE / "endface_result.json").read_text())
    out = []
    for i, z in enumerate((0, -1)):
        scalar = totals[3+i] / totals[0]
        np.testing.assert_allclose(scalar, reviewed["faces"][ENDS[i]]["surface_flux"], rtol=5e-13, atol=0)
        rings = flux[z, FUEL] / (WIDTH * totals[0])
        out.append(dict(outgoing_scalar=scalar, fuel_12p5_rings=rings, fuel_12p5_sum=rings.sum()))
    return out


@lru_cache(maxsize=1)
def paired_ce_draws():
    """Keep both ends, both tallies and the shared nu-fission denominator in every draw."""
    batches = ce_batches()[..., [0, 1, 3]]  # denominator, outgoing scalar, end-layer fuel sum
    if batches.shape != (2000, 2, 3):
        raise ValueError("Expected the full end-face CE history")
    np.testing.assert_array_equal(batches[:, 0, 0], batches[:, 1, 0])
    if np.any(batches < 0):
        raise ValueError("Negative batch increment in the paired endpoint tallies")
    average = batches.mean(axis=0)
    point = average[:, 1:] / average[:, :1]
    samples = {}
    for length in (5, 10):
        blocks = contiguous_blocks(batches, length)
        draws, _ = bootstrap_block_means(blocks, 4000, 310037 + length)
        if not np.isfinite(draws).all() or np.any(draws <= 0):
            raise ValueError("Invalid resampled endpoint tallies or denominator")
        samples[length] = draws[..., 1:] / draws[..., :1]
    return point, samples


def compare_paired_ce(results):
    """Compute change in absolute bias within each draw, including crossings of zero bias."""
    point, samples = paired_ce_draws()
    for i, end in enumerate(ENDS):
        for j, key in enumerate(("outgoing_scalar", "fuel_12p5_sum")):
            record = results[end][key]
            np.testing.assert_allclose(point[i, j], record["ce"], rtol=5e-13, atol=0)
            record["absolute_bias_change_pp"] = (abs(record["geometric_ce_bias_percent"])
                                                 - abs(record["legacy_ce_bias_percent"]))
            intervals = {}
            for length, draws in samples.items():
                legacy = 100 * (record["legacy"]/draws[:, i, j] - 1)
                geometric = 100 * (record["geometric_own_norm"]/draws[:, i, j] - 1)
                change = abs(geometric) - abs(legacy)
                intervals[str(length)] = {
                    name: np.quantile(series, [.05, .95], method="higher").tolist()
                    for name, series in (("legacy_bias_percent", legacy), ("geometric_bias_percent", geometric),
                                         ("absolute_bias_change_pp", change))
                }
            record["paired_ce_q05_q95"] = intervals


def contribution_order(deltas, old_total):
    """Signed contributions as percentage points of the original integrated SPOT quantity."""
    points = 100 * deltas / old_total
    ordered = np.argsort(-abs(points), kind="stable")[:5]
    return dict(increased_groups=int(np.count_nonzero(points > 0)),
                decreased_groups=int(np.count_nonzero(points < 0)),
                unchanged_groups=int(np.count_nonzero(points == 0)),
                positive_contribution_pp=float(points[points > 0].sum()),
                negative_contribution_pp=float(points[points < 0].sum()),
                largest_absolute_contributors=[
                    dict(group=int(i+1), signed_contribution_pp=float(points[i])) for i in ordered if points[i] != 0])


def evaluate_endpoints(legacy_face, geometric_face, legacy_scalar, geometric_scalar):
    """Use native modal faces [g,s,boundary] and regional scalar fluxes [g,z,r].

    Both inputs retain the original source amplitude. The endpoint tally is the outward
    half-space scalar (no |mu|), integrated over the full area. Volume scores use the
    eight archived REAL32 volumes per layer and the same four fuel rings as the CE tally.
    """
    faces = [np.asarray(x) for x in (legacy_face, geometric_face)]
    scalars = [np.asarray(x) for x in (legacy_scalar, geometric_scalar)]
    for array, shape in zip(faces+scalars, [(NG, 32, 49)]*2+[(NG, 48, 8)]*2, strict=True):
        if array.shape != shape or array.dtype != np.float64 or not np.isfinite(array).all():
            raise ValueError("Expected two complete finite float64 native group spectra")

    k, fisour, saved_norm, keys, mats, area, volumes, published_ends = reference()
    scale = k / fisour
    nuf = np.empty((NG, 24))
    outgoing = np.empty((2, NG, 2))
    with (_open_xsm(CORRECTED / "macro.xsm") as macro, _open_xsm(CORRECTED / "axial.xsm") as axial):
        macros = list_handles(macro, macro.root, "GROUP", NG)
        words = list_handles(axial, axial.root, "FLUX64", NG)
        for g, (entry, (offset, length, kind)) in enumerate(zip(macros, words, strict=True)):
            f = read_group(g+1).field
            np.testing.assert_array_equal(f["vol2d"], area)
            np.testing.assert_array_equal(f["mat"].T-1, mats)
            nuf[g] = np.frombuffer(macro.record(macro.directory(entry[0]), "NUSIGF", 32*24, 2),
                                   "<f4").reshape(32, 24).sum(axis=0, dtype=np.float64)
            if length != 3600 or kind != 4:
                raise ValueError("Unexpected native flux layout")
            saved = np.frombuffer(axial.read(offset, length), "<f8")
            np.testing.assert_array_equal((scalars[0][g].T * scale).view(np.uint64), saved[keys].view(np.uint64))
            np.testing.assert_array_equal(faces[0][g].view(np.uint64), f["face"][:, 0].view(np.uint64))
            for mode in (0, 1):
                scalar, _, half = field_moments(f, faces[mode][g])
                np.testing.assert_allclose(scalar.T, scalars[mode][g], rtol=3e-13, atol=0)
                outgoing[mode, g] = scale * (area @ half)

    if (nuf < 0).any() or not np.isfinite(nuf).all():
        raise ValueError("Invalid regional nu-fission cross section")
    norms = []
    group_records = []
    for mode in (0, 1):
        physical = scalars[mode].transpose(0, 2, 1) * scale
        integrated = physical * volumes
        spectrum_norm = np.sum(integrated * nuf[:, mats])
        if not np.isfinite(spectrum_norm) or spectrum_norm <= 0:
            raise ValueError("Invalid all-region all-energy nu-fission integral")
        norms.append(float(spectrum_norm))
        group_ends = []
        for g in range(NG):
            observations = region_observations(integrated[g])
            for i, end in enumerate(observations):
                end["outgoing_scalar"] = outgoing[mode, g, i]
            group_ends.append(observations)
        group_records.append(group_ends)
    np.testing.assert_allclose(norms[0], saved_norm, rtol=5e-14, atol=0)

    ce = ce_endpoints()
    results = {}
    for i, end in enumerate(ENDS):
        quantities = {}
        for key, published in published_ends[i].items():
            old, new = (np.array([row[i][key] for row in records]) for records in group_records)
            old_sum, new_sum = old.sum(axis=0), new.sum(axis=0)
            baseline = old_sum / saved_norm
            fixed = new_sum / saved_norm
            renormalized = new_sum / norms[1]
            np.testing.assert_allclose(baseline, published, rtol=5e-13, atol=0)
            if np.any(baseline <= 0) or np.any(renormalized <= 0):
                raise ValueError("Nonpositive all-energy endpoint flux")
            values = dict(legacy=baseline, geometric_fixed_norm=fixed, geometric_own_norm=renormalized,
                          fixed_norm_delta_percent=100*(fixed/baseline-1),
                          own_norm_delta_percent=100*(renormalized/baseline-1))
            if key in ce[i]:
                point = ce[i][key]
                values.update(ce=point, legacy_ce_bias_percent=100*(baseline/point-1),
                              geometric_ce_bias_percent=100*(renormalized/point-1))
            result = {name: np.asarray(value).tolist() for name, value in values.items()}
            if key in TOTALS:
                result["groups_fixed_norm"] = contribution_order(new - old, old_sum)
            quantities[key] = result
        results[end] = quantities
    compare_paired_ce(results)
    return dict(
        normalization=dict(k64_original=k, native_fisour_original=fisour, legacy_global_nufission=saved_norm,
                           reconstructed_legacy_global_nufission=norms[0], geometric_global_nufission=norms[1],
                           percent_change=100*(norms[1]/saved_norm-1)),
        ends=results, fuel_rings_1based=[4, 5, 6, 7],
        ce_point_source="aaa-ce-endface-run-20261118/statepoint.2100.h5, 2000 active batches",
        ce_block_bootstrap=dict(active_batches=2000, contiguous_lengths=[5, 10], draws_per_length=4000,
                                seeds=[310042, 310047], quantiles=[0.05, 0.95], quantile_method="higher"),
        finest_ce_layer_cm=12.5, nonpositive_geometric_regional_scalars=int(np.count_nonzero(scalars[1] <= 0)),
        published_group_scalar_words_checked=NG*48*8, captured_legacy_face_words_checked=NG*32*49)
