"""Compare the two archived AAA solutions with the paired CE face and layer tallies."""

import csv

import h5py
import numpy as np

import prepare_refined_AAA_angular_capture as original
import prepare_rank1_cache_memory_dedup_file_snapshot_native_angular_capture as corrected
from aaa_ce_endface_result import read_cumulative
from prepare_aaa_ce_endfaces import verify_prepared_xml
from reference_statistics import bootstrap_block_means, contiguous_blocks, incremental_batches


CE = original.ART / "aaa-ce-endface-run-20261118"
ORIGINAL = original.ART / "axial-material-qualified-AAA-white-trace-refined-observables-20261005"
CORRECTED = original.ART / "axial-material-qualified-AAA-rank1-factor-cache-reference-20261007/fine"
WIDTH = 12.5
END = [0, -1]
NEXT = [1, -2]
FUEL = slice(3, 7)  # Zero-based region indices for the four fuel rings.


def spot_observables(module, directory):
    """Integrate the angular field on all 49 faces and check all 384 scalar cell integrals."""
    with (directory / "observables.faces.csv").open() as f:
        faces = list(csv.DictReader(f))
    area = np.full(8, np.nan)
    net_current = np.full((8, 49), np.nan)
    for row in faces:
        region, face = int(row["radial_region"]) - 1, int(row["face"])
        area[region] = float(row["area_cm2"])
        net_current[region, face] = float(row["current_per_global_nufission"])
    with (directory / "observables.regions.csv").open() as f:
        integral = np.full((8, 48), np.nan)
        for row in csv.DictReader(f):
            integral[int(row["radial_region"]) - 1, int(row["axial_cell"]) - 1] = float(row["flux_per_global_nufission"])
    lines = (directory / "observables.summary.txt").read_text().splitlines()
    summary = dict(line.split("=", 1) for line in lines if "=" in line)
    captured = module.read_capture(module.OUT / "AAA/angular_capture.bin")
    k, source = captured["normalization"]
    if k != float(summary["k64"]):
        raise ValueError("Angular field and export use different eigenvalues")
    scale = k / source / float(summary["global_nufission"])
    phi = np.zeros_like(net_current)
    current = np.zeros_like(net_current)
    for group in captured["groups"]:
        data = module.unpack(group, int(captured["dimensions"][6]))
        field = data["face"][:, 0, :]
        mu, w = data["mu"].astype(float), data["w"].astype(float)
        if (np.any(field[mu > 0, 0]) or np.any(field[mu < 0, -1])
                or not np.all(data["vol1d"] == WIDTH / 4)):
            raise ValueError("Expected vacuum ends and four equal fine cells per observation layer")
        factor = (scale * area * data["basis"][:, 0])[:, None]
        phi += factor * (w @ field)
        current += factor * ((w * mu) @ field)
    np.testing.assert_allclose(current, net_current, rtol=0, atol=1e-14, equal_nan=False)
    # The export uses independently stored REAL32 region volumes.
    trapezoid = (phi[:, :-1] + phi[:, 1:]) * WIDTH / 8
    np.testing.assert_allclose(trapezoid, integral, rtol=2e-7, atol=0, equal_nan=False)
    layers = integral.reshape(8, 12, 4).sum(axis=2) / WIDTH
    return np.stack((np.ones(2), phi[:, END].sum(axis=0), layers[:, END].sum(axis=0),
                     layers[FUEL, :][:, END].sum(axis=0), layers[:, NEXT].sum(axis=0),
                     np.abs(current.sum(axis=0)[[4, -5]])), axis=-1)


def ce_batches():
    """Collect matching face, whole-layer and fuel scores from the same realization."""
    verify_prepared_xml(CE)
    sums, counts = [], []
    for path in sorted(CE.glob("statepoint.*.h5")):
        with h5py.File(path, "r") as f:
            count = int(f["n_realizations"][()])
            if int(f["current_batch"][()]) != 100 + count:
                raise ValueError("Unexpected active batch sequence")
            scores = read_cumulative(f)
            tally = f["tallies/tally 1"]
            flux_idx = list(tally["score_bins"][()]).index(b"flux")
            layers = tally["results"][:, flux_idx, 0].reshape(12, 8) / WIDTH
            current = f["tallies/tally 3/results"][:, 0, 0]
            sums.append(np.stack((np.repeat(scores[0], 2), scores[3:5], layers[END].sum(axis=1),
                                  layers[END, FUEL].sum(axis=1), layers[NEXT].sum(axis=1),
                                  current[NEXT] * [-1, 1]), axis=-1))
            counts.append(count)
    if len(counts) != 2000:
        raise ValueError("The paired diagnostic requires all 2,000 active batches")
    return incremental_batches(sums, counts)


def comparisons(spot, ce):
    face, layer, fuel, adjacent, current = np.moveaxis(ce[..., 1:] / ce[..., :1], -1, 0)
    _, spot_face, spot_layer, spot_fuel, spot_adjacent, spot_current = spot.T
    # The end face enters one half of one of four equal cells in the observed layer.
    direct = (spot_face - face) / (8 * layer)
    result = {
        "face excess": spot_face / face - 1,
        "whole end layer excess": spot_layer / layer - 1,
        "fuel end layer excess": spot_fuel / fuel - 1,
        "adjacent whole layer excess": spot_adjacent / adjacent - 1,
        "face/end layer ratio excess": (spot_face / spot_layer) / (face / layer) - 1,
        "trace-only contribution to layer excess": direct,
        "layer excess after trace-only substitution": spot_layer / layer - 1 - direct,
        "interior current/gradient ratio excess":
            (spot_current / current) * ((adjacent - layer) / (spot_adjacent - spot_layer)) - 1,
    }
    return {key: 100 * value for key, value in result.items()}


def main():
    batches = ce_batches()
    samples = [bootstrap_block_means(contiguous_blocks(batches, n), 4000, 310037 + n)[0] for n in (5, 10)]
    for label, module, directory in (("original", original, ORIGINAL), ("sender corrected", corrected, CORRECTED)):
        spot = spot_observables(module, directory)
        print(label, "SPOT end surface flux:", spot[:, 1])
        point = comparisons(spot, batches.mean(axis=0))
        resampled = [comparisons(spot, sample) for sample in samples]
        for key, value in point.items():
            bounds = [np.quantile(draw[key], [.05, .95], axis=0, method="higher") for draw in resampled]
            print(key, "(bottom/top, percent):", value, "5-batch:", bounds[0].T, "10-batch:", bounds[1].T)


if __name__ == "__main__":
    main()
