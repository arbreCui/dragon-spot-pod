"""Measure the shared-leakage sensitivity of the archived D4-A CLOSED/20 field."""

import argparse
import json

import numpy as np

from d4a_frozen_sn_scores import track_arrays
from d4a_map9_leakage import ART, NG, NR, NZ, _open_xsm, digest, list_handles, read_array, write_atomically


def native_leakage(scalar, current, area, height, zones):
    """Use the scalar accumulation order of SPOLE1D, vectorized over groups only."""
    numerator = np.zeros((NG, 3))
    denominator = np.zeros_like(numerator)
    for layer, zone in enumerate(zones):
        for region in range(NR):
            numerator[:, zone] += area[region] * (
                current[:, region, layer + 1] - current[:, region, layer]
            )
            denominator[:, zone] += area[region] * height[layer] * scalar[:, region, layer]
    return numerator / denominator


def measure(work):
    track = work / "initial_axial_track.xsm"
    field = work / "closed_axial.xsm"
    library = work / "initial_axial_macrolib.xsm"
    snapshots = work / "closed_snapshots.xsm"
    geom, _, _, _, count = track_arrays(track, expected_sn=8)
    area = geom["AREA2D"].astype(float)
    height = geom["VOL1D"].astype(float)
    zones = geom["MAT1D"] - 1
    key = geom["KEYFLX$ANIS"] - 1
    with _open_xsm(field) as x:
        np.testing.assert_array_equal(read_array(x, x.root, "SPOT-X-RANK", NG, 1), np.full(NG, 2))
        recorded = read_array(x, x.root, "SPOT-X-L", (3, NG), 4).T
        raw = []
        for offset, words, kind in list_handles(x, x.root, "FLUX64", NG):
            if (words, kind) != (2 * count, 4):
                raise ValueError("Invalid angular field record")
            raw.append(np.frombuffer(x.read(offset, words), "<f8"))
        raw = np.stack(raw)
    scalar = raw[:, key[0]]
    start = key.size
    current = raw[:, start:start + NR * (NZ + 1)].reshape(NG, NR, NZ + 1)
    if not np.all(scalar > 0) or not np.isfinite(raw).all():
        raise ValueError("The saved field is not admissible")
    np.testing.assert_array_equal(native_leakage(scalar, current, area, height, zones), recorded)
    with _open_xsm(snapshots) as x:
        mirror = np.stack([read_array(x, x.directory(o), "SPOT-LEAK1D", NG, 2)
                           for o, _, _ in list_handles(x, x.root, "FLUX", 3)], axis=1)
    np.testing.assert_array_equal(recorded.astype(np.float32), mirror)
    with _open_xsm(library) as x:
        production = np.stack([read_array(x, x.directory(o), "NUSIGF", (32, 18), 2)
                               for o, _, _ in list_handles(x, x.root, "GROUP", NG)])
    active_material = np.any(production != 0, axis=(0, 1))
    nonfuel = ~active_material[geom["MATCOD"] - 1].any(axis=1)
    if nonfuel.sum() != 107:
        raise ValueError("Unexpected non-fission region partition")

    # N and D are the individual regional contributions to the shared quotient.
    def within_zones(cells):
        return cells.reshape(NG, NR, 3, 4).sum(axis=3).transpose(0, 2, 1)

    numerator = within_zones(np.diff(current, axis=2) * area[None, :, None])
    denominator = within_zones(scalar * (area[:, None] * height))
    total = denominator.sum(axis=2)
    derivative = (numerator - recorded[:, :, None] * denominator) / total[:, :, None]
    matrix = derivative[:, :, nonfuel].reshape(NG * 3, -1)
    _, singular, vectors = np.linalg.svd(matrix, full_matrices=False)
    cutoff = singular[0] * max(matrix.shape) * np.finfo(float).eps
    controls = {}
    for label, vector in (("weakest", vectors[-1]), ("strongest", vectors[0])):
        peak = int(np.argmax(abs(vector)))
        direction = vector / vector[peak]  # increasing the peak region fixes the arbitrary SVD sign
        checks = []
        for change in (0.01, -0.01):
            factors = np.ones(NR)
            factors[nonfuel] += change * direction
            # A positive factor scales every direction, layer and group of a region equally.
            # Only scalar flux and current enter the quotient. Fuel factors are exactly one.
            actual = native_leakage(scalar * factors[:, None], current * factors[:, None],
                                    area, height, zones)
            delta = actual - recorded
            perturbation = change * direction
            predicted = (matrix @ perturbation).reshape(NG, 3)
            predicted /= 1 + (denominator[:, :, nonfuel] @ perturbation) / total
            np.testing.assert_allclose(predicted, delta, atol=2e-17, rtol=1e-10)
            checks.append(dict(
                peak_fractional_change=change,
                max_abs_leakage_change_per_cm=float(abs(delta).max()),
                relative_leakage_change_as_in_spoxconv=float(
                    abs(delta).max() / max(abs(recorded).max(), abs(actual).max())),
                changed_float64_entries=int(np.count_nonzero(actual != recorded)),
                changed_float32_mirrors=int(np.count_nonzero(actual.astype(np.float32) != mirror)),
            ))
        controls[label] = dict(peak_region_one_based=int(np.flatnonzero(nonfuel)[peak]) + 1, checks=checks)
    return dict(
        operator="Shared L for 370 groups and 3 zones; unweighted L in cm^-1 vs fractional amplitude.",
        perturbation="One independent, common scale for all groups, layers and directions of each "
                     "non-fission region. Fixed k, fuel field, local fission sources and normalization.",
        baseline_replay="All 1110 SPOT-X-L binary64 values and their SPOT-LEAK1D mirrors agree exactly.",
        rows=matrix.shape[0], columns=matrix.shape[1], numerical_rank=int(np.count_nonzero(singular > cutoff)),
        svd_cutoff_per_cm=float(cutoff), largest_singular_per_cm=float(singular[0]),
        smallest_singular_per_cm=float(singular[-1]), condition_number=float(singular[0] / singular[-1]),
        finite_changes=controls,
        scope="Sensitivity at the rank-2 field. Neither a full coupled Jacobian nor a rank error bound.",
        inputs_sha256={p.name: digest(p) for p in (track, field, library, snapshots)},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="also write the result alongside the saved field")
    args = parser.parse_args()
    work = ART / "d4a-wall-p1-20261121/map20"
    result = measure(work)
    payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.save:
        write_atomically(work / "amplitude_feedback.json", payload)
    print(payload, end="")
