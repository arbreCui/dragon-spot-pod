"""Rank the change of the frozen, corrected AAA wall equation at each axial end."""

import argparse
import csv
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from aaa_g98_wall_residual import DEFAULT_RESPONSE, block_action, physical_rows
from aaa_white_return_binding import _assemble, assemble, native_blocks, read_group
from aaa_white_return_grid import ART, load_target_grid
from aaa_white_return_ports import apply_white_ports
from aaa_white_return_replay import checked_action, frozen_drive


ROOT = ART / "aaa-white-sidewall-370-20261118"


def group_sensitivity(number, path, grid, *, check_reference=True):
    """Compare both equations on the same faces, using original scales throughout."""
    group = read_group(number)
    field = group.field
    mu = field["mu"].astype(float)
    omega = field["w"].astype(float) * .5
    face = field["face"][:, 0]
    cell = field["cell"][:, 0]
    h = field["vol1d"].astype(float)
    np.testing.assert_array_equal(mu, grid.mu)
    np.testing.assert_array_equal(field["total"][field["mat"]], np.broadcast_to(grid.sigma[number-1], (48, 8)))
    np.testing.assert_array_equal(cell, .5 * (face[:, 1:] + face[:, :-1]))
    q, _ = frozen_drive(field)
    args = (grid.measure, mu, omega, float(field["basis"][0, 0]), field["vol2d"].sum(dtype=float), h[0])
    with np.load(path, allow_pickle=False) as data:
        if (data["group"].item() != number or
                data["group_signature"].item() != grid.group_signatures[number-1]):
            raise ValueError(f"Group {number} has a different response or grid identity")
        kernel = data["kernel"]
        if check_reference:
            if data["schema"].item() != "AAA-first-layer-directed-v1":
                raise ValueError("Unknown measured response")
            np.testing.assert_array_equal(data["measure"], grid.measure)
            new_wall = checked_action(kernel, q, *args, data, volume_measure=grid.volume_measure)
        else:
            new_wall = apply_white_ports(kernel, q, *args)["weak_wall"]

    original, old_rhs = assemble(group)
    np.testing.assert_array_equal(original.view("u8"), native_blocks(number).view("u8"))
    candidate, new_rhs = _assemble(field, new_wall)
    for angles, side in ((mu > 0, 0), (mu < 0, -1)):
        np.testing.assert_array_equal(original[:, angles, :, side].view("u8"),
                                      candidate[:, angles, :, side].view("u8"))
        if np.any(face[angles, side]) or np.any(old_rhs[angles, side]) or np.any(new_rhs[angles, side]):
            raise ValueError("Vacuum boundary data changed")
    r_old = physical_rows(block_action(original, face) - old_rhs, mu)
    r_new = physical_rows(block_action(candidate, face) - new_rhs, mu)
    scale = physical_rows(block_action(abs(original), abs(face)) + abs(old_rhs), mu)
    rhs_norm = float(abs(old_rhs).max())
    if np.any(scale <= 0) or not rhs_norm > 0:
        raise ValueError(f"Nonpositive original row or source scale for group {number}")
    old_wall = (field["white_mode"].item() * field["white_angle"]) @ cell
    delta = h * (new_wall - old_wall)
    substitution_error = float((abs(r_new - r_old - delta) / scale).max())
    mean_change = float(abs(omega @ delta).max() / rhs_norm)
    if substitution_error > 2e-14 or mean_change > 5e-12 or (abs(r_old) / scale).max() > 1e-12:
        raise ValueError(f"Frozen substitution, original residual or angular balance failed: {number}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    rows = []
    for side, first in (("bottom", 0), ("top", 44)):
        layers = slice(first, first+4)
        end = delta[:, layers]
        relative = abs(end) / scale[:, layers]
        a, z = np.unravel_index(np.argmax(relative), relative.shape)
        aa, zz = np.unravel_index(np.argmax(abs(end)), end.shape)
        # Equations adjacent to the actual face, limited to angles that leave it.
        # This subset screens an end-directed perturbation without solving for new flux.
        boundary = 0 if side == "bottom" else -1
        outward = mu < 0 if side == "bottom" else mu > 0
        rows.append(dict(group=number, end=side, energy_low_eV=float(grid.energy_edges[number]),
                         energy_high_eV=float(grid.energy_edges[number-1]),
                         delta_relative_to_old_row=float(relative[a, z]),
                         relative_peak_layer=int(z)+first+1, relative_peak_mu=float(mu[a]),
                         relative_peak_signed_delta=float(end[a, z]), relative_peak_scale=float(scale[a, first+z]),
                         delta_abs=float(abs(end[aa, zz])), absolute_peak_layer=int(zz)+first+1,
                         absolute_peak_mu=float(mu[aa]), absolute_peak_signed_delta=float(end[aa, zz]),
                         delta_relative_to_group_source=float(abs(end).max() / rhs_norm),
                         group_source_max=rhs_norm,
                         delta_abs_rms=float(np.sqrt(np.sum(omega[:, None]*end**2)/(4*omega.sum()))),
                         boundary_outward_relative=float(relative[outward, boundary].max()),
                         boundary_outward_abs=float(abs(end[outward, boundary]).max()),
                         old_row_residual_max=float((abs(r_old[:, layers]) / scale[:, layers]).max()),
                         new_row_residual_max=float((abs(r_new[:, layers]) / scale[:, layers]).max()),
                         wall_only_error_over_old_row=substitution_error,
                         mean_delta_over_group_source=mean_change, response_sha256=digest))
    return rows


RANKS = {"relative_rank": "delta_relative_to_old_row", "absolute_rank": "delta_abs",
         "group_source_rank": "delta_relative_to_group_source", "rms_rank": "delta_abs_rms",
         "outward_relative_rank": "boundary_outward_relative", "outward_absolute_rank": "boundary_outward_abs"}


def rank_ends(rows):
    for side in ("bottom", "top"):
        same_end = [row for row in rows if row["end"] == side]
        for rank, column in RANKS.items():
            for i, row in enumerate(sorted(same_end, key=lambda r: (-r[column], r["group"])), 1):
                row[rank] = i


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    grid = load_target_grid()
    rows = []
    for number in range(1, 371):
        response = DEFAULT_RESPONSE if number == 98 else args.root / "responses" / f"g{number:03d}.npz"
        rows.extend(group_sensitivity(number, response, grid))
    rank_ends(rows)
    with NamedTemporaryFile(mode="w", dir=args.root, newline="", delete=False) as output:
        table = csv.DictWriter(output, fieldnames=list(rows[0]))
        table.writeheader()
        table.writerows(rows)
    Path(output.name).replace(args.root / "endpoint_sensitivity.csv")
    for end in ("bottom", "top"):
        for rank in RANKS:
            best = sorted((r for r in rows if r["end"] == end), key=lambda r: r[rank])[:5]
            print(end, rank, [(r["group"], r[RANKS[rank]]) for r in best])


if __name__ == "__main__":
    main()
