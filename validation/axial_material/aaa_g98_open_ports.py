"""Direct first-layer open-boundary response of the uniform AAA group 98 slab."""

import argparse
from pathlib import Path

import numpy as np

from aaa_white_return_grid import LAYERED


def exponential_moments(length, sigma):
    """Integral of exp(-sigma*x) and its weighted mean x for 0 <= x <= length."""
    optical = sigma * length
    mass = -np.expm1(-optical) / sigma
    # 1/tau - 1/expm1(tau) loses accuracy when the cut is very short.
    mean_fraction = np.empty_like(optical)
    small = optical < 0.01
    t = optical[small]
    mean_fraction[small] = 0.5 - t * (1 / 12 - t**2 * (1 / 720 - t**2 / 30240))
    t = optical[~small]
    mean_fraction[~small] = 1 / t - 1 / np.expm1(t)
    return mass, length * mean_fraction


def open_orientation(kernel, mu, weights, sigma, dz, widths, regions, track_weight, entry, exit_face):
    """Widths and regions are in backward order from the viewed exit wall."""
    active = widths > 0
    ntrack = widths.shape[0]
    radial = regions[active]
    if np.any((radial < 0) | (radial >= 8)):
        raise ValueError("Invalid interior ray region")
    track = np.broadcast_to(np.arange(ntrack)[:, None], widths.shape)[active]
    optical = np.zeros_like(widths)
    optical[active] = widths[active] * sigma[radial]
    # Prefix sums are planar. Each actual inclination scales the distance
    # and the optical thickness by its own 1/sin(theta).
    zero = np.zeros((ntrack, 1))
    path = np.column_stack((zero, widths.cumsum(axis=1)))
    depth = np.column_stack((zero, optical.cumsum(axis=1)))
    start = path[:, :-1][active]
    end = path[:, 1:][active]
    near_optical = depth[:, :-1][active]
    sigma_segment = sigma[radial]
    volume_port = 8 * exit_face[track] + radial
    wall_port = 6 * exit_face + entry
    nz = kernel.shape[2]

    for s, (ordinate, weight) in enumerate(zip(mu, weights, strict=True)):
        sine = np.sqrt(1 - ordinate**2)
        incidence = track_weight * (0.5 * weight * sine * dz)
        direction = abs(ordinate)
        step = dz / direction  # ray distance corresponding to exactly one layer
        # A uniformly distributed starting height in layer zero crosses either
        # floor(d/step) or the next higher number of layers, with linear weights.
        # For negative mu only the same-layer fraction survives the vacuum end.
        from_exit = start / sine
        to_exit = end / sine
        first_depth = near_optical / sine
        last_lag = min(nz - 1, int(np.floor(to_exit.max() / step))) if ordinate > 0 else 0
        for lag in range(last_lag + 1):
            left = np.maximum(from_exit, lag * step)
            right = np.minimum(to_exit, (lag + 1) * step)
            used = right > left
            sigma_used = sigma_segment[used]
            lower = left[used]
            mass, centroid = exponential_moments(right[used] - lower, sigma_used)
            upstream_depth = first_depth[used] + (lower - from_exit[used]) * sigma_used
            current = incidence[track[used]] * np.exp(-upstream_depth) * mass
            fraction = ((lower - lag * step) + centroid) / step
            coordinate = volume_port[used]
            kernel[s, :, lag, :8] += np.bincount(
                coordinate, weights=current * (1 - fraction), minlength=48).reshape(6, 8)
            if ordinate > 0 and lag + 1 < nz:
                kernel[s, :, lag + 1, :8] += np.bincount(
                    coordinate, weights=current * fraction, minlength=48).reshape(6, 8)

        # A wall source has no path integral: its survivor traversed the whole ray.
        displacement = (path[:, -1] / sine) / step
        lag = np.floor(displacement).astype(int)
        fraction = displacement - lag
        transmission = incidence * np.exp(-depth[:, -1] / sine)
        for offset, part in ((0, 1 - fraction), (1, fraction)):
            dest = lag + offset
            stays = dest < nz if ordinate > 0 else dest == 0
            coordinates = dest[stays] * 36 + wall_port[stays]
            values = np.bincount(coordinates, weights=(transmission * part)[stays], minlength=nz * 36)
            kernel[s, :, :, 8:] += values.reshape(nz, 6, 6).transpose(1, 0, 2)


def compute_open_kernel(inventory, mu, w, sigma, dz, nz):
    """Integrate all per-region and per-face first-layer modes; no white closure."""
    mu, w, sigma = (np.asarray(a, dtype=np.float64) for a in (mu, w, sigma))
    widths = inventory["planar_widths"]
    regions = inventory["nom"][:, 1:-1] - 1
    entry, outgoing = inventory["entry_surface"], inventory["exit_surface"]
    track_weight = inventory["wei"]
    if (mu.ndim != 1 or w.shape != mu.shape or not np.all((abs(mu) > 0) & (abs(mu) < 1))
            or sigma.shape != (8,) or not np.all(sigma > 0) or not np.all(w > 0)
            or dz <= 0 or nz <= 0 or widths.shape != regions.shape
            or np.any((widths > 0).sum(axis=1) != inventory["nseg"] - 2)):
        raise ValueError("Inconsistent quadrature, material or track columns")
    kernel = np.zeros((mu.size, 6, nz, 14))
    open_orientation(kernel, mu, w, sigma, dz, widths[:, ::-1], regions[:, ::-1],
                     track_weight, entry, outgoing)
    open_orientation(kernel, mu, w, sigma, dz, widths, regions, track_weight, outgoing, entry)
    if not np.isfinite(kernel).all() or np.any(kernel < 0) or np.any(kernel[mu < 0, :, 1:]):
        raise ValueError("Nonphysical current or flight across a vacuum end")
    return kernel


def measure_group98(grid):
    with np.load(LAYERED / "inputs/inventory.npz", allow_pickle=False) as inventory:
        return compute_open_kernel(inventory, grid.mu, grid.w, grid.sigma, 3.125, 48)


if __name__ == "__main__":
    from aaa_white_return_grid import load_group_grid

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new file for the unclosed 14 ports")
    args = parser.parse_args()
    grid = load_group_grid(98)
    ports = measure_group98(grid)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        np.savez_compressed(stream, group=98, kernel=ports, group_signature=grid.group_signature)
    print("Group 98, 14 first-layer modes, directional wall currents", ports.shape)
