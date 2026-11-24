"""Compare the two group-98 wall equations at the same archived AAA field."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from aaa_white_return_binding import assemble, native_blocks, read_group
from aaa_white_return_replay import verified_wall


DEFAULT_RESPONSE = (Path(__file__).resolve().parents[1] / "artifacts"
                    / "aaa-g98-white-sidewall-20261118" / "response.npz")


def block_action(blocks, face):
    neighbors = np.zeros((3, *face.shape))
    neighbors[0, :, 1:] = face[:, :-1]
    neighbors[1] = face
    neighbors[2, :, :-1] = face[:, 1:]
    return np.einsum("bijz,bjz->iz", blocks, neighbors)


def physical_rows(values, mu):
    """Place both direction signs at their physical cell instead of their DD row."""
    return np.where(mu[:, None] > 0, values[:, 1:], values[:, :-1])


def summarize(residual, scale, rhs_norm, mu, opposite):
    even = .5 * (residual + residual[opposite])
    odd = .5 * (residual - residual[opposite])
    scaled = abs(residual) / scale
    direction, layer = np.unravel_index(np.argmax(scaled), scaled.shape)
    stats = {}
    for name, layers in (("whole", slice(None)), ("bottom_12p5_cm", slice(0, 4)),
                         ("inner_125_cm", slice(4, -4)), ("top_12p5_cm", slice(-4, None))):
        stats[name] = dict(
            max_abs=float(abs(residual[:, layers]).max()),
            max_relative_to_original_row=float(scaled[:, layers].max()),
            max_relative_to_original_source=float(abs(residual[:, layers]).max() / rhs_norm),
            even_relative_to_original_source=float(abs(even[:, layers]).max() / rhs_norm),
            odd_relative_to_original_source=float(abs(odd[:, layers]).max() / rhs_norm),
        )
    stats["max_scaled_row"] = dict(layer=int(layer + 1), direction=int(direction + 1),
                                   mu=float(mu[direction]), signed_residual=float(residual[direction, layer]))
    return stats


def compare(response):
    group = read_group(98)
    field = group.field
    h = field["vol1d"].astype(float)
    mu, opposite = field["mu"], field["opposite"] - 1
    positive, negative = mu > 0, mu < 0
    np.testing.assert_array_equal(mu[opposite], -mu)
    face, cell = field["face"][:, 0], field["cell"][:, 0]
    np.testing.assert_array_equal(cell, .5 * (face[:, 1:] + face[:, :-1]))
    original, old_rhs = assemble(group)
    np.testing.assert_array_equal(original.view("u8"), native_blocks(98).view("u8"))
    geometric, new_rhs = assemble(group, "geometric", response=response)
    for mask, end in ((positive, 0), (negative, -1)):
        np.testing.assert_array_equal(original[:, mask, :, end].view("u8"), geometric[:, mask, :, end].view("u8"))
        if np.any(face[mask, end]) or np.any(old_rhs[mask, end]) or np.any(new_rhs[mask, end]):
            raise ValueError("Incoming vacuum field or constraint RHS changed")

    baseline = physical_rows(block_action(original, face) - old_rhs, mu)
    candidate = physical_rows(block_action(geometric, face) - new_rhs, mu)
    scale = physical_rows(block_action(abs(original), abs(face)) + abs(old_rhs), mu)
    rhs_norm = float(abs(old_rhs).max())
    if np.any(scale <= 0) or rhs_norm <= 0:
        raise ValueError("A frozen interior baseline scale is zero")
    # Independent of the assembled candidate RHS, compute the wall action using
    # the measured, normalized directional net currents, with the original basis sign.
    old_wall = (field["white_mode"].item() * field["white_angle"]) @ cell
    new_wall = verified_wall(group, response)
    wall_change = h * (new_wall - old_wall)
    relative_error = float(np.max(abs(candidate - baseline - wall_change) / scale))
    if relative_error > 2e-14:
        raise ValueError("Residual difference contains more than the signed wall replacement")
    omega = field["w"].astype(float) * .5
    net_over_rhs = float(abs(omega @ wall_change).max() / rhs_norm)
    if net_over_rhs > 5e-12:
        raise ValueError("Unexpected net change in the angle-integrated white wall residual")
    return dict(
        group=98, layers=48, angles=32, frozen_native_field_sha256=group.field_sha256,
        measured_response_sha256=hashlib.sha256(response.read_bytes()).hexdigest(),
        sign="left hand side minus right hand side; original signed modal basis",
        common_row_scale="(|A_original| |face| + |b_original|) at the same interior equation",
        original_source_infinity_norm=rhs_norm,
        half_sum_and_difference="even and odd with respect to opposite mu at the same cell",
        identical_vacuum_rows=32, interior_rows=int(scale.size),
        max_relative_error_in_wall_only_difference=relative_error,
        max_abs_angular_mean_wall_difference_over_original_source=net_over_rhs,
        original=summarize(baseline, scale, rhs_norm, mu, opposite),
        measured_wall=summarize(candidate, scale, rhs_norm, mu, opposite),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--response", type=Path, default=DEFAULT_RESPONSE)
    parser.add_argument("--output", type=Path, help="Write the same JSON printed to standard output")
    args = parser.parse_args()
    report = json.dumps(compare(args.response), indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(report + "\n")
    print(report)
