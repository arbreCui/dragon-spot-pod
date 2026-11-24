"""Bind measured open-wall currents to the corrected AAA frozen group equation.

All inputs are saved arrays. The default command audits the grid, ports and native equations. With a
measured group response it evaluates the alternate residual at the saved state.
It never advances a flux iterate or starts an external program.
"""

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np

from aaa_white_return_binding import assemble, read_group, relative_row_defect


def frozen_drive(field):
    """Lift the full regional forcing of the attenuating flight, in native SN order."""
    basis = field["basis"][:, 0].astype(float)
    test = field["weight"] * basis
    modal = field["modal_flux"][:, :, 0]
    flux = field["flux"][0]  # moment, layer, region, in the original basis sign
    np.testing.assert_array_equal(flux, modal[:, :, None] * basis)
    np.testing.assert_allclose(field["dn"] @ field["cell"][:, 0], modal,
                               rtol=0, atol=4e-15 * np.max(abs(modal)))
    external = field["qext"][0]
    scatter = field["sgas"][field["mat"]].transpose(2, 0, 1) * flux
    radial = field["radial2d"][:, field["mat1d"] - 1].T * flux[0]

    # Compare each term before cancellation. The scale is the sum of absolute
    # regional contributions since a nearly vanishing radial projection is valid.
    def check_projection(regional, native):
        scale = np.max(abs(regional) @ abs(test))
        error = np.max(abs(regional @ test - native))
        if not np.isfinite(error) or error > 4e-15 * scale:
            raise ValueError("Regional source differs from the native projected equation")
        return error / scale if scale else 0.

    defects = [
        check_projection(external, field["source_projected"][:, :, 0]),
        check_projection(scatter, field["scat_projected"][0, 0] * modal),
        check_projection(radial, field["radial_projected"][0, 0] * modal[0]),
    ]
    moments = external + scatter
    moments[0] -= radial
    q = np.einsum("sl,lzr->srz", field["mn"], moments)
    if not np.isfinite(q).all():
        raise ValueError("Invalid frozen regional angular source")
    return q, np.array(defects)


@lru_cache(maxsize=1)
def target_grid():
    from aaa_white_return_grid import load_target_grid
    return load_target_grid()


@lru_cache(maxsize=1)
def measured_group_grid(number):
    from aaa_white_return_grid import load_group_grid
    return load_group_grid(number)


def checked_action(kernel, q, measure, mu, omega, basis_side, area, dz, check, *,
                   volume_measure, inverse=None):
    """Check an independently scored positive source before using the same ports on q."""
    from aaa_white_return_ports import apply_white_ports

    shape = q.shape
    reference = check["check_q"]
    outgoing = check["check_outgoing"]
    if (reference.shape != shape or outgoing.shape != measure.shape or volume_measure.shape != shape
            or not np.isfinite(reference).all() or not np.isfinite(outgoing).all()
            or not np.isfinite(volume_measure).all() or np.any(volume_measure <= 0)
            or np.any(reference < 0) or np.any(outgoing < 0) or outgoing.max() <= 0
            or np.array_equal(reference, reference[:, :, ::-1]) or not np.any(reference[:, :, 1:])):
        raise ValueError("Incomplete independent positive-source wall reference")
    # The second column may be signed. Only the independent control is subject
    # to the positivity and global particle balance checks.
    result = apply_white_ports(kernel, np.stack([reference, q], axis=-1), measure,
                               mu, omega, basis_side, area, dz, inverse=inverse)
    # Use each face/layer's own peak angular current for the reference comparison.
    expected = outgoing.max(axis=0)
    err = abs(result["outgoing"][..., 0] - outgoing).max(axis=0)
    if not np.all(err <= 5e-12 * expected):
        raise ValueError("Compressed response differs from independent directional wall currents")
    if not np.any(result["cross_layer_fraction"] > 0):
        raise ValueError("Response contains no inter-layer lateral current")
    birth = np.asarray(check["check_birth"]).item()
    collision = np.asarray(check["check_collision"]).item()
    escape = np.asarray(check["check_escape"])
    measured_birth = np.sum(volume_measure * reference)
    if (escape.shape != (2,) or not np.all(np.isfinite([birth, measured_birth, collision, *escape]))
            or birth <= 0 or collision < 0 or np.any(escape < 0)
            or abs(birth - measured_birth) > 5e-12 * birth
            or abs(birth - collision - escape.sum()) > 1e-10 * birth):
        raise ValueError("Independent positive-source collision/end leakage balance failed")
    return result["weak_wall"][..., 1]


def verified_wall(group, response):
    """Compute the signed weak wall at this frozen call. Never accept a bare wall array."""
    if not isinstance(response, (str, Path)):
        raise ValueError("A measured group response file is required")
    field = group.field
    with np.load(response, allow_pickle=False) as data:
        required = {"schema", "group", "group_signature", "kernel", "measure", "check_q",
                    "check_outgoing", "check_birth", "check_collision", "check_escape"}
        if not required.issubset(data.files):
            raise ValueError("Missing target open-wall response or independent reference")
        grid = measured_group_grid(group.number)
        if (data["schema"].item() != "AAA-first-layer-directed-v1"
                or data["group"].item() != group.number
                or data["group_signature"].item() != grid.group_signature):
            raise ValueError("AAA response has a different group, mesh, tracks or ordinate identity")
        measure = data["measure"]
        if (measure.shape != (32, 6, 48) or not np.isfinite(measure).all()
                or not np.allclose(measure, grid.measure, rtol=1e-12, atol=0)):
            raise ValueError("Inconsistent target angular incidence on the six faces")
        np.testing.assert_array_equal(field["mu"], grid.mu)
        np.testing.assert_array_equal(field["w"], grid.w)
        np.testing.assert_array_equal(field["total"][field["mat"]],
                                      np.broadcast_to(grid.sigma, (48, 8)))
        q, _ = frozen_drive(field)
        side = field["white_row"].item() - 1
        return checked_action(data["kernel"], q, grid.measure, grid.mu, grid.w.astype(float) / 2,
                              float(field["basis"][side, 0]), field["vol2d"].sum(dtype=float),
                              field["vol1d"][0].item(), data, volume_measure=grid.volume_measure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--response", type=Path, help="measured target NPZ for the specified group")
    parser.add_argument("--group", type=int, choices=range(1, 371), metavar="1..370")
    args = parser.parse_args()
    if (args.response is None) != (args.group is None):
        parser.error("--group and --response must be supplied together")
    if args.response is not None:
        group = read_group(args.group)
        candidate = assemble(group, mode="geometric", response=args.response)
        original = assemble(group)
        face = group.field["face"][:, 0]
        print(f"group {group.number}, frozen native rows (each equation uses its own row scale): "
              f"original max scaled residual "
              f"{relative_row_defect(*original, face):.12g}, geometric "
              f"{relative_row_defect(*candidate, face):.12g}")
        return
    from aaa_white_return_binding import audit
    from aaa_white_return_grid import LAYERED
    from aaa_white_return_ports import verify_saved_ports

    print("Target grid:", target_grid().audit)
    print("Archived open-flight and closed-wall controls:", verify_saved_ports())
    print("Native assembly and rollback:", audit())
    wrong_grid = LAYERED / "white/h20_n4/g51_q32.npz"
    try:
        assemble(read_group(51), mode="geometric", response=wrong_grid)
    except ValueError as exc:
        if "Missing target open-wall response" not in str(exc):
            raise
    else:
        raise ValueError("Accepted an H20/N4 archive on the SN32 production mesh")
    worst = np.zeros(3)
    for number in range(1, 371):
        _, defects = frozen_drive(read_group(number).field)
        worst = np.maximum(worst, defects)
    print("370 frozen regional source projections, maximum scaled defects "
          "(external, in-group scattering, radial)", *[f"{v:.5g}" for v in worst])


if __name__ == "__main__":
    main()
