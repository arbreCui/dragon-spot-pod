"""Validate the group-98 pilot against independently integrated pulses and a positive source."""

import argparse
import json
from pathlib import Path

import numpy as np

from aaa_white_return_binding import read_group
from aaa_white_return_grid import LAYERED, load_group_grid
from aaa_white_return_ports import _open_action, apply_white_ports
from aaa_white_return_replay import checked_action

ROOT = Path(__file__).resolve().parents[1] / "artifacts" / "aaa-g98-white-sidewall-20261118"
CHECK_FIELDS = ("check_q", "check_amplitude", "check_incoming", "check_outgoing", "check_birth",
                "check_collision", "check_escape")


def pulse_errors(found, reference, layers):
    """Normalize each source port and signed direction by its own reference maximum."""
    if found.shape != (2, 32, 6, 48, 14) or reference.shape != found.shape:
        raise ValueError("Expected 14 independent pulses on both held-out source layers")
    if not np.isfinite(found).all() or not np.isfinite(reference).all() or reference.min() < 0:
        raise ValueError("Invalid pulse current")
    diff = abs(found - reference)
    reports = []
    for idx, layer in enumerate(layers):
        levels = np.arange(48)
        result = {}
        for name, z in (("all", levels), ("other_layers", levels[levels != layer])):
            scale = reference[idx][:, :, z, :].max(axis=(1, 2))
            err = diff[idx][:, :, z, :].max(axis=(1, 2))
            if np.any((scale == 0) & (err != 0)):
                raise ValueError("Found spurious angular outflow on an empty reference port")
            ratio = np.divide(err, scale, out=np.zeros_like(err), where=scale > 0)
            result[name] = {"regional": float(ratio[:, :8].max()), "wall": float(ratio[:, 8:].max())}
            if ratio.max() >= 5e-12:
                raise ValueError(f"Layer {layer+1} pulse mismatch: {result[name]}")
        reports.append(result)
    return reports


def validate(data, grid, group=98):
    if (data["group"].item() != group or data["group_signature"].item() != grid.group_signature
            or data["schema"].item() != "AAA-first-layer-directed-v1"):
        raise ValueError(f"Response is not bound to corrected AAA group {group}")
    np.testing.assert_array_equal(data["measure"], grid.measure)
    layers = np.asarray(data["probe_layers"])
    np.testing.assert_array_equal(layers, [23, 46])
    kernel = data["kernel"]
    field = read_group(group).field
    opposite = field["opposite"] - 1
    # Impulses on 14 source ports. Compare with the actual layer-24/47 scores.
    predicted = []
    for layer in layers:
        drive = np.zeros((32, 14, 48, 14))
        drive[:, :, layer, :] = np.eye(14)
        predicted.append(_open_action(kernel, drive, opposite))
    predicted = np.stack(predicted)
    references = [data["probe_outgoing_16"], data["probe_outgoing_32"]]
    pulses = {name: pulse_errors(predicted, ref, layers)
              for name, ref in zip(("offset_16", "offset_32"), references, strict=True)}
    pulses["between_orders"] = pulse_errors(*references, layers)
    area = field["vol2d"].sum(dtype=float)
    omega = grid.w.astype(float) / 2
    args = (grid.measure, grid.mu, omega, field["basis"][0, 0], area, 3.125)
    checked_action(kernel, data["check_q"], *args, data, volume_measure=grid.volume_measure)
    closed = apply_white_ports(kernel, data["check_q"], *args)
    scored = data["check_outgoing"]
    if min(closed["amplitude"].min(), closed["outgoing"].min()) < 0:
        raise ValueError("Positive source must give positive boundary currents")
    np.testing.assert_allclose(data["check_amplitude"], closed["amplitude"], rtol=5e-12, atol=0)
    np.testing.assert_allclose(data["check_incoming"], grid.measure * data["check_amplitude"],
                               rtol=5e-12, atol=0)
    local_in = data["check_incoming"].sum(axis=0)
    local_out = scored.sum(axis=0)
    face_defect = abs(local_in - local_out) / (abs(local_in) + abs(local_out))
    independent_balance = float(face_defect.max())
    directional_error = float((abs(scored - closed["outgoing"]).max(axis=0) / scored.max(axis=0)).max())
    if not np.isfinite(independent_balance) or independent_balance >= 5e-12:
        raise ValueError("Independent white closure failed on a face/layer")
    birth = data["check_birth"].item()
    collision = data["check_collision"].item()
    escape = data["check_escape"]
    transfer = closed["cross_layer_fraction"].reshape(6, 48)

    # A uniform unit field gives exact radiance when the upstream ray cannot
    # touch an axial vacuum end (q = Sigma, unit lateral intensity).
    with np.load(LAYERED / "inputs/inventory.npz") as inventory:
        longest = float(inventory["planar_widths"].sum(axis=1).max())
    mu = grid.mu.astype(float)
    axial = abs(mu) / np.sqrt(1 - mu**2) * longest
    reach = np.ceil(axial / 3.125).astype(int)
    for s, last in enumerate(reach):
        if np.any(kernel[s, :, last+1:]):
            raise ValueError("Current beyond the maximum geometric flight distance")
    q = np.broadcast_to(grid.sigma[None, :, None, None], (32, 8, 48, 1))
    faces = np.ones((32, 6, 48, 1))
    out = (_open_action(kernel[..., :8], q, opposite) + _open_action(kernel[..., 8:], faces, opposite))[..., 0]
    level = np.arange(48)
    interior = np.where(mu[:, None] > 0, level >= reach[:, None], 47 - level >= reach[:, None])
    equilibrium = float(np.max(abs(out / grid.measure - 1), where=interior[:, None], initial=0))
    if equilibrium > 5e-12:
        raise ValueError("Uniform interior intensity violates the native incident measure")
    return dict(group=group, energy_interval_eV=grid.energy_edges.tolist(), tracks=11364,
                mesh=dict(height_cm=150, layers=48, directions=32, first_layer_modes=14),
                independent_source_layers=(layers+1).tolist(), pulse_relative_errors=pulses,
                max_axial_single_flight_cm=float(axial.max()),
                maximum_measured_layer_difference=int(np.flatnonzero(np.any(kernel, axis=(0, 1, 3)))[-1]),
                wall_cross_layer_fraction_range=[float(transfer.min()), float(transfer.max())],
                interior_equilibrium_max_relative=equilibrium, interior_equilibrium_bins=int(interior.sum()*6),
                positive_source=dict(birth=birth, collision=collision, escape_bottom_top=escape.tolist(),
                    relative_particle_defect=float(abs(birth-collision-escape.sum())/birth),
                    max_relative_directional_outgoing=directional_error,
                    max_relative_face_layer_balance=independent_balance,
                    max_per_face=face_defect.max(axis=1).tolist()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", nargs=3, metavar=("FIRST_LAYER", "HELD_OUT", "POSITIVE_SOURCE"),
                        type=Path, help="assemble and validate a new response from measurement files")
    parser.add_argument("--response", type=Path, default=ROOT / "response.npz")
    parser.add_argument("--result", type=Path, help="also save the check results as JSON")
    args = parser.parse_args()
    grid = load_group_grid(98)
    if args.pack:
        with (np.load(args.pack[0], allow_pickle=False) as first,
              np.load(args.pack[1], allow_pickle=False) as held,
              np.load(args.pack[2], allow_pickle=False) as pos):
            for part in (first, held, pos):
                if part["group"].item() != 98 or part["group_signature"].item() != grid.group_signature:
                    raise ValueError("Measurement components do not match group 98")
            data = {k: pos[k] for k in CHECK_FIELDS}
            data.update({k: held[k] for k in ("probe_layers", "probe_outgoing_16", "probe_outgoing_32")})
            data.update(schema=np.array("AAA-first-layer-directed-v1"), group=first["group"],
                        group_signature=first["group_signature"], kernel=first["kernel"], measure=grid.measure)
        result = validate(data, grid)
        with args.response.open("xb") as output:
            np.savez_compressed(output, **data)
    else:
        with np.load(args.response, allow_pickle=False) as data:
            result = validate(data, grid)
    summary = json.dumps(result, indent=2, allow_nan=False)
    if args.result:
        args.result.write_text(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main()
