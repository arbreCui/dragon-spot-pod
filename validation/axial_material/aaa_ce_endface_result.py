"""Read completed AAA end-face CE statepoints and compare to saved SPOT map012."""

import argparse
import json
from pathlib import Path

import h5py
import numpy as np

from aaa_saved_face_currents import REFERENCE, ce_planes, read, require, spot_faces
from prepare_aaa_ce_endfaces import (
    GRAZING_BAND, GRAZING_CUTOFF, GRAZING_RATIO, POLAR_EDGES, SURFACES, verify_prepared_xml,
)
from reference_statistics import bootstrap_block_means, contiguous_blocks, incremental_batches


def check_angular_pair(current, flux, lower, upper):
    # Outside the zero-support case the ratio J/flux must be a convex mean
    # of the scoring cosines in this angular bin, including the substitution.
    if (not np.isfinite(current).all() or not np.isfinite(flux).all()
            or np.any(current < 0) or np.any(flux < 0) or np.any((current == 0) != (flux == 0))):
        raise ValueError("Invalid current/flux support in an angular band")
    ratio = np.divide(current, flux, out=np.zeros_like(flux), where=flux > 0)
    if np.any((flux > 0) & ((ratio < lower * (1-1e-9) - 5e-16)
                            | (ratio > upper * (1+1e-9) + 5e-16))):
        raise ValueError("Current/flux ratio is outside the angular bin")


def read_cumulative(h):
    """One raw sum vector: F, then bottom/top J, flux, core J/flux, tail J/flux."""
    tallies = h["tallies"]
    if "tally 5" not in tallies:
        raise ValueError("Missing tally 5: historical CE currents cannot reconstruct surface flux.")
    region_ids = [i for i in range(1, 109) if i % 9]
    for fid, kind, bins in (
        (1, b"cell", region_ids), (3, b"surface", range(14, 27)),
        (5, b"surface", SURFACES), (6, b"polar", POLAR_EDGES),
    ):
        filt = tallies[f"filters/filter {fid}"]
        if filt["type"][()] != kind or not np.array_equal(filt["bins"][()], bins):
            raise ValueError(f"Unexpected CE filter {fid} definition")
    sums = []
    for tid, filters, scores, n in (
        (1, [1], [b"flux", b"nu-fission"], 96),
        (3, [3], [b"current"], 13),
        (5, [5, 6], [b"current", b"flux"], 12),
    ):
        tally = tallies[f"tally {tid}"]
        order = tally["score_bins"][()].tolist()
        if (not np.array_equal(tally["filters"][()], filters)
                or sorted(order) != sorted(scores)
                or tally["nuclides"][()].tolist() != [b"total"]
                or tally["n_realizations"][()] != h["n_realizations"][()]
                or tally["results"].shape != (n, len(scores), 2)):
            raise ValueError(f"Unexpected CE tally {tid} definition or realization count")
        raw = tally["results"][:, :, 0][:, [order.index(s) for s in scores]]
        if not np.isfinite(raw).all():
            raise ValueError(f"Nonfinite CE tally {tid} sums")
        sums.append(raw)

    rates, net, end = sums
    end = end.reshape(2, 6, 2)
    if np.any(end[0, :3]) or np.any(end[1, 3:]):
        raise ValueError("Nonzero incoming tally at a vacuum face")
    signs = np.array([-1.0, 1.0])
    if not np.allclose(end[:, :, 0].sum(axis=1), net[[0, -1], 0], rtol=1e-10, atol=0):
        raise ValueError("New and original signed CE face currents disagree")
    end[:, :, 0] *= signs[:, None]
    core_min = GRAZING_RATIO * GRAZING_CUTOFF
    core_max = 2 * GRAZING_CUTOFF
    lower = np.array([GRAZING_BAND, core_max, core_min, core_min, core_max, GRAZING_BAND])
    upper = np.array([1., GRAZING_BAND, core_max, core_max, GRAZING_BAND, 1.])
    check_angular_pair(end[:, :, 0], end[:, :, 1], lower, upper)
    fission = rates[:, 1].sum()
    if np.any(rates[:, 1] < 0) or not np.isfinite(fission) or fission <= 0:
        raise ValueError("Invalid global fission rate")
    # Global polar angles increase from +z to -z. The bins adjoining pi/2
    # cover |mu| < 2*cutoff; the four innermost cover |mu| < 1e-3.
    parts = [end.sum(axis=1), end[:, 2:4].sum(axis=1), end[:, 1:5].sum(axis=1)]
    return np.concatenate(([fission], *(pair.T.ravel() for pair in parts)))


def read_history(directory):
    files = sorted(directory.glob("statepoint.*.h5"))
    if not files:
        raise ValueError("No CE statepoints in the specified directory")
    with h5py.File(files[0], "r") as first:
        if "tallies/tally 5" not in first:
            raise ValueError("Missing tally 5: this run saved currents only at the end faces.")
    verify_prepared_xml(directory)
    sums, counts = [], []
    for count, path in enumerate(files, start=1):
        with h5py.File(path, "r") as h:
            if (int(h["current_batch"][()]) != count + 100 or int(h["n_realizations"][()]) != count
                    or int(h["n_inactive"][()]) != 100 or int(h["generations_per_batch"][()]) != 10
                    or int(h["n_particles"][()]) != 10000 or int(h["seed"][()]) != 310031
                    or int(h["n_batches"][()]) != 2100):
                raise ValueError(f"Unexpected batch sequence or sampling configuration at {path.name}")
            sums.append(read_cumulative(h))
            counts.append(count)
    if counts[-1] != 2000:
        raise ValueError(f"Found {counts[-1]} of 2000 predeclared active batches")
    return incremental_batches(sums, counts)


def log_terms(totals, spot_current, spot_flux):
    selected = totals[..., :5]
    if not np.isfinite(totals).all() or np.any(selected <= 0):
        raise ValueError("Nonfinite sums or nonpositive mean end-face scores")
    with np.errstate(over="ignore", under="ignore"):
        normalized = selected[..., 1:] / selected[..., :1]
    if not np.isfinite(normalized).all() or np.any(normalized <= 0):
        raise ValueError("End-face scores outside finite normalized range")
    intensity = np.log(spot_flux) - np.log(normalized[..., 2:])
    direction = (np.log(spot_current) - np.log(spot_flux)
                 - np.log(normalized[..., :2]) + np.log(normalized[..., 2:]))
    return np.stack((intensity, direction, intensity - direction), axis=-1)


def symmetric_percentage_points(log_values):
    """Split 100 * (J_SPOT/J_CE - 1) equally over the two factor orderings."""
    a, b = log_values[..., 0], log_values[..., 1]
    with np.errstate(over="ignore", invalid="ignore"):
        intensity = 50 * np.expm1(a) * (1 + np.exp(b))
        direction = 50 * np.expm1(b) * (1 + np.exp(a))
        total = 100 * np.expm1(a + b)
    points = np.stack((intensity, direction, total), axis=-1)
    if not np.isfinite(points).all():
        raise ValueError("End-face contributions outside finite percentage-point range")
    return points


def summarize(batches, spot_current, spot_flux):
    batches = np.asarray(batches, dtype=float)
    spot_current, spot_flux = np.asarray(spot_current), np.asarray(spot_flux)
    if (batches.ndim != 2 or batches.shape[1] != 13 or len(batches) == 0
            or not np.isfinite(batches).all() or np.any(batches < 0) or np.any(batches[:, 0] <= 0)
            or spot_current.shape != (2,) or spot_flux.shape != (2,)
            or not np.isfinite([spot_current, spot_flux]).all()
            or np.any(spot_current <= 0) or np.any(spot_current > spot_flux)):
        raise ValueError("Invalid batch or reference scores")
    current, flux, core_j, core_f, tail_j, tail_f = np.split(batches[:, 1:], 6, axis=1)
    core_max = 2 * GRAZING_CUTOFF
    check_angular_pair(core_j, core_f, GRAZING_RATIO * GRAZING_CUTOFF, core_max)
    check_angular_pair(tail_j-core_j, tail_f-core_f, core_max, GRAZING_BAND)
    check_angular_pair(current-tail_j, flux-tail_f, GRAZING_BAND, 1.)
    total = batches.sum(axis=0)
    estimates = log_terms(total, spot_current, spot_flux)
    points = symmetric_percentage_points(estimates)
    clean = ~np.any(total[5:9].reshape(2, 2) != 0, axis=0)
    tail_fraction = total[11:13] / total[3:5]
    regions = {}
    for i, name in enumerate(("bottom", "top")):
        regions[name] = dict(
            current=float(total[1+i] / total[0]), surface_flux=float(total[3+i] / total[0]),
            mean_abs_mu=float(total[1+i] / total[3+i]),
            moment_status="NO_OBSERVED_CUTOFF_HITS" if clean[i] else "REGULARIZED_ONLY",
            fraction_of_scored_flux_in_abs_mu_below_1e_3=float(tail_fraction[i]),
            log_intensity_direction_contrast=estimates[i].tolist(),
            percentage_points=points[i].tolist(),
            block_intervals={}, observed_dominance="INDETERMINATE",
        )
    # Check how the contrast responds to removing the *observed* entire
    # grazing-band scalar contribution, keeping the independently known J.
    # D=log(Phi_S/Phi_C)-log(m_S/m_C) thus changes by -2 log(1-tail).
    signs = []
    for length in (5, 10):
        if len(batches) % length or len(batches) // length < 20:
            continue
        blocks = contiguous_blocks(batches, length)
        samples, _ = bootstrap_block_means(blocks, 4000, 310037 + length)
        values = log_terms(samples, spot_current, spot_flux)
        bounds = np.quantile(values, [0.05, 0.95], axis=0, method="higher")
        point_bounds = np.quantile(symmetric_percentage_points(values), [0.05, 0.95],
                                   axis=0, method="higher")
        current_bounds = np.quantile(samples[:, 1:3] / samples[:, :1],
                                     [0.05, 0.95], axis=0, method="higher")
        tail_outside = samples[:, 3:5] - samples[:, 11:13]
        with np.errstate(divide="ignore", invalid="ignore"):
            adjusted = values[:, :, 2] - 2 * np.log(tail_outside / samples[:, 3:5])
        sensitivity = np.quantile(adjusted, [0.05, 0.95], axis=0, method="higher")
        # Do not assign dominance to differences compatible with arithmetic roundoff.
        tiny = 32 * np.finfo(float).eps * np.maximum(1, np.abs(values).max(axis=(0, 2)))
        positive = (bounds[0, :, 2] > tiny) & (sensitivity[0] > tiny)
        negative = (bounds[1, :, 2] < -tiny) & (sensitivity[1] < -tiny)
        finite = np.isfinite(adjusted).all(axis=0)
        signs.append(np.where(finite & positive, 1, np.where(finite & negative, -1, 0)))
        for i, face in enumerate(regions.values()):
            face["block_intervals"][length] = dict(
                q05=bounds[0, i].tolist(), q95=bounds[1, i].tolist(),
                percentage_points_q05=point_bounds[0, i].tolist(),
                percentage_points_q95=point_bounds[1, i].tolist(),
                outward_current_q05_q95=current_bounds[:, i].tolist(),
                contrast_omitting_observed_tail=[float(x) if np.isfinite(x) else None
                                                 for x in sensitivity[:, i]],
            )
    if len(signs) == 2:
        for i, face in enumerate(regions.values()):
            if clean[i] and signs[0][i] == signs[1][i] != 0:
                face["observed_dominance"] = "INTENSITY" if signs[0][i] > 0 else "DIRECTION"
    return dict(active_batches=len(batches), faces=regions, log_columns=["A", "B", "A-B"],
                percentage_point_columns=["intensity", "direction", "total"],
                scope="Paired block percentile diagnostics, conditional on the sampled histories "
                      "and accompanying input XML. A quiet observed grazing band does not exclude "
                      "an unsampled tail. Overlapping current intervals do not establish equivalence.")


def compare_saved_currents(faces, old_currents, old_blocks):
    """Compare marginal intervals without assuming an old/new history covariance."""
    for name, face in faces.items():
        baseline = old_currents[name + "_outward_per_nufission"]
        face["historical_ce_current"] = baseline
        face["current_ratio_to_historical_ce"] = face["current"] / baseline
        for block in old_blocks:
            interval = face["block_intervals"][block["block_length"]]
            net = block["current_per_global_nufission"]
            if name == "bottom":
                old = [-net["upper_95"][0], -net["lower_05"][0]]
            else:
                old = [net["lower_05"][-1], net["upper_95"][-1]]
            new = interval["outward_current_q05_q95"]
            overlap = max(old[0], new[0]) <= min(old[1], new[1])
            interval["historical_outward_current_q05_q95"] = old
            interval["outward_current_intervals_overlap"] = overlap
            if not overlap:
                face["observed_dominance"] = "INDETERMINATE"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="completed CE run with the prepared XML and statepoints")
    args = parser.parse_args()
    try:
        batches = read_history(args.directory)
        reference = ce_planes()
        half, flux = spot_faces(reference)
        result = summarize(batches, np.abs(half[[0, -1]].sum(axis=1)), flux)
        name = "AAA/statistics.json"
        pins = read(REFERENCE / "AAA/analysis_result.json")["outputs"]
        old_blocks = read(require(REFERENCE / name, pins[name]))["block_reports"]
        compare_saved_currents(result["faces"], reference["ce"], old_blocks)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
