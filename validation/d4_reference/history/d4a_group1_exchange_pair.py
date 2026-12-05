"""Compare the two radial ranks for one frozen D4-A group-1 source."""

import argparse
import json

import numpy as np
from scipy.linalg import solve

from d4a_group1_fixed_source import load_group1
from d4a_group1_rank2_check import (
    archived_and_candidate_radial, endpoint_diagnostic, moments_and_current,
    rank_error_decomposition, solve_rank2_faces,
)
from d4a_map9_leakage import digest, write_atomically
from d4a_white_radial_response import SERIES


def full_faces(data, exchange):
    """Eliminate local angle/face unknowns, retaining all 132 regional scalar fluxes."""
    nr, nz = data.total.shape
    na = len(data.mu)
    nf = (nz + 1) * na
    streaming = np.diag(data.mu)
    direct = np.empty((nr, nz + 1, na))
    response = np.empty((nr, nz + 1, na, nz))
    for r in range(nr):
        local = np.zeros((nz * na, nf))
        rhs = np.zeros((nz * na, nz + 1))
        for z, dz in enumerate(data.height):
            rows = slice(z * na, (z + 1) * na)
            right = slice((z + 1) * na, (z + 2) * na)
            interaction = data.total[r, z] * np.eye(na)
            interaction -= (data.mn * data.self_scatter[:, r, z]) @ data.dn
            if r == data.wall_region:
                interaction += data.wall_perimeter_cm / data.area[r] * data.wall_angles
            local[rows, rows] = 0.5 * dz * interaction - streaming
            local[rows, right] = 0.5 * dz * interaction + streaming
            rhs[rows, 0] = dz * (data.mn @ data.source[:, r, z])
            rhs[rows, 1 + z] = dz * data.mn[:, 0]
        # Eliminate the prescribed zero vacuum inflows; keep all signed interior/outflow values.
        free = np.ones((nz + 1, na), dtype=bool)
        free[0, data.mu > 0] = False
        free[-1, data.mu < 0] = False
        result = np.zeros((nz + 1, na, nz + 1))
        result[free] = solve(local[:, free.ravel()], rhs, assume_a="gen")
        direct[r] = result[:, :, 0]
        response[r] = result[:, :, 1:]

    scalar_direct = (0.5 * (direct[:, :-1] + direct[:, 1:])) @ data.angle_weight
    sensitivity = np.einsum("izak,a->izk", 0.5 * (response[:, :-1] + response[:, 1:]), data.angle_weight)
    by_layer = np.asarray(exchange)[data.zones]
    # phi = phi_direct - sensitivity @ (C phi), with C evaluated in the same axial layer.
    system = np.einsum("izk,kij->izjk", sensitivity, by_layer).reshape(nr * nz, nr * nz)
    system.flat[::nr * nz + 1] += 1
    scalar = solve(system, scalar_direct.ravel(), assume_a="gen").reshape(nr, nz)
    net_loss = np.einsum("zij,jz->iz", by_layer, scalar)
    faces = direct - np.einsum("izak,ik->iza", response, net_loss)
    rebuilt = (0.5 * (faces[:, :-1] + faces[:, 1:])) @ data.angle_weight
    np.testing.assert_allclose(rebuilt, scalar, rtol=3e-9, atol=1e-12 * np.max(abs(scalar)))
    return faces.transpose(1, 2, 0)


def evaluate(data, faces, exchange, basis):
    # All arrays below are in physical region order, independently of how the solution was obtained.
    f = faces.transpose(2, 0, 1)
    cell = 0.5 * (f[:, 1:] + f[:, :-1])
    moments = np.einsum("rzj,lj->lrz", cell, data.dn)
    phi = moments[0]
    current = f @ (data.angle_weight * data.mu)
    net = np.einsum("zij,jz->iz", np.asarray(exchange)[data.zones], phi)
    volume = data.area[:, None] * data.height
    wall = np.zeros_like(cell)
    r = data.wall_region
    wall[r] = (cell[r] @ data.wall_angles.T) * (data.wall_perimeter_cm / data.area[r])

    def angular(moments_by_region):
        return np.einsum("al,lrz->rza", data.mn, moments_by_region)

    terms = [
        np.diff(f, axis=1) * data.mu / data.height[None, :, None],
        data.total[:, :, None] * cell,
        -angular(data.self_scatter * moments),
        net[:, :, None] * data.mn[:, 0],
        wall,
        -angular(data.source),
    ]
    residual = sum(terms)
    scale = sum(abs(term) for term in terms)
    weighted_basis = basis.T * data.area
    projected = np.einsum("ir,rza->iza", weighted_basis, residual)
    proj_scale = np.einsum("ir,rza->iza", abs(weighted_basis), scale)
    # Scale with the larger adjacent face currents, as in the native P0 ledger.
    p0 = volume * (data.total * phi - data.self_scatter[0] * phi + net - data.source[0])
    p0 += data.area[:, None] * np.diff(current, axis=1)
    p0_scale = volume * (abs(data.total * phi) + abs(data.self_scatter[0] * phi)
                         + abs(net) + abs(data.source[0]))
    p0_scale += data.area[:, None] * (abs(current[:, :-1]) + abs(current[:, 1:]))
    layer_source = (volume * data.source[0]).sum(axis=0)
    source_integral = layer_source.sum()
    if source_integral <= 0 or np.any(p0_scale <= 0):
        raise ValueError("Invalid particle balance normalizer")
    integrated_current = data.area @ current
    bottom = f[:, 0, data.mu < 0]
    top = f[:, -1, data.mu > 0]
    ends = np.r_[bottom.ravel(), top.ravel()]
    abs_source = np.sum(volume * abs(data.source[0]))
    incoming = np.r_[f[:, 0, data.mu > 0].ravel(), f[:, -1, data.mu < 0].ravel()]
    np.testing.assert_allclose(incoming, 0, rtol=0, atol=np.max(abs(f)) * 1e-12)
    angle_backward = float(np.max(abs(projected)) / np.max(proj_scale))
    if angle_backward > 1e-9 or not np.isfinite(f).all():
        raise ValueError(f"Discrete angular equations did not close: {angle_backward}")
    cell_location = np.unravel_index(np.argmin(cell), cell.shape)
    i, z, a = cell_location
    effective_source = -(terms[2] + terms[3] + terms[4] + terms[5])
    entry = f[i, z if data.mu[a] > 0 else z + 1, a]
    exit_value = f[i, z + 1 if data.mu[a] > 0 else z, a]
    tau = data.total[i, z] * data.height[z] / abs(data.mu[a])
    exact_exit = (np.exp(-tau) * entry
                  - np.expm1(-tau) * effective_source[i, z, a] / data.total[i, z])
    source_witness = dict(
        region_layer_direction_one_based=(np.array(cell_location) + 1).tolist(), mu=float(data.mu[a]),
        external=float(-terms[5][i, z, a]), self_scatter=float(-terms[2][i, z, a]),
        radial=float(-terms[3][i, z, a]), wall=float(-terms[4][i, z, a]),
        sum=float(effective_source[i, z, a]),
        weighted_sum_all_directions=float(effective_source[i, z] @ data.angle_weight),
        incoming=float(entry), diamond_outgoing=float(exit_value), exact_outgoing_with_same_frozen_source=float(exact_exit),
    )
    peak = float(np.max(abs(f)))
    outside = np.unravel_index(np.argmax(abs(p0) / p0_scale), p0.shape)
    wall_zero = wall[r] @ data.angle_weight
    return dict(
        scalar_min=float(phi.min()), scalar_max=float(phi.max()),
        nonpositive_scalar_cells=int(np.count_nonzero(phi <= 0)), sodium_region1_scalar=phi[0].tolist(),
        minimum_angle_cell=float(cell.min()), negative_angle_cells=int(np.count_nonzero(cell < 0)),
        minimum_angle_cell_region_layer_direction_one_based=(np.array(cell_location) + 1).tolist(),
        minimum_face_angle=float(f.min()), peak_abs_face_angle=peak,
        minimum_escape_angle=float(ends.min()), negative_lower_escape_directions=int((bottom < 0).sum()),
        negative_upper_escape_directions=int((top < 0).sum()), max_abs_vacuum_inflow=float(np.max(abs(incoming))),
        outward_current_by_end=[float(-integrated_current[0]), float(integrated_current[-1])],
        signed_current_at_13_faces=integrated_current.tolist(),
        total_outward_current_over_group_source=float((integrated_current[-1] - integrated_current[0]) / source_integral),
        projected_angular_backward_error=angle_backward,
        worst_angular_cell_source=source_witness,
        cells_with_negative_angle_integrated_effective_source=int(((effective_source @ data.angle_weight) < 0).sum()),
        sodium1_max_p0_fraction=float(np.max(abs(p0[0]) / p0_scale[0])),
        max_physical_cell_p0_fraction=float((abs(p0) / p0_scale)[outside]),
        worst_p0_region_layer_one_based=(np.array(outside) + 1).tolist(),
        physical_p0_sum_absolute_over_sum_scale=float(abs(p0).sum() / p0_scale.sum()),
        layer_signed_p0_over_layer_abs_source=(p0.sum(axis=0) / np.sum(volume * abs(data.source[0]), axis=0)).tolist(),
        signed_model_p0_over_source=float(p0.sum() / abs_source),
        signed_area_integrated_radial_loss_over_source=float((volume * net).sum() / abs_source),
        signed_particle_balance_excluding_internal_radial_exchange_over_source=float((p0 - volume * net).sum() / abs_source),
        max_abs_wall_p0_over_peak_wall_angular_term=float(np.max(abs(wall_zero)) / np.max(abs(wall[r]))),
    ), phi


def compare(save=False):
    data = load_group1()
    work = SERIES / "map20"
    binding = json.loads((work / "radial_bindings.json").read_text())
    for name, sha in binding["response_sha256"].items():
        if digest(SERIES / "radial_response_ready" / name) != sha:
            raise ValueError(f"Radial response differs from the run: {name}")
    archived, exchange = archived_and_candidate_radial(work)
    original_faces, _ = solve_rank2_faces(data, archived)
    original_moments, original_current = moments_and_current(data, original_faces)
    replay = dict(
        max_scalar_difference_over_peak=float(np.max(abs(original_moments[0] - data.seed_moments[0]))
                                             / np.max(abs(data.seed_moments[0]))),
        max_current_difference_over_peak=float(np.max(abs(original_current - data.seed_current))
                                              / np.max(abs(data.seed_current))),
    )
    if max(replay.values()) > 2e-6:
        raise ValueError(f"Original rank-2 replay exceeds the original inner tolerance: {replay}")
    ranks = {}
    scalars = {}
    fields = dict(rank2=solve_rank2_faces(data, exchange)[0], full132=full_faces(data, exchange))
    for name, faces in fields.items():
        basis = data.basis if name == "rank2" else np.eye(len(data.area))
        ranks[name], scalars[name] = evaluate(data, faces, exchange, basis)
    reduced, full = scalars["rank2"], scalars["full132"]
    volume = data.area[:, None] * data.height
    result = dict(
        scope="Group 1 only. Original wall and SN8 diamond discretization. Same frozen absolute "
              "fission and off-group source at CLOSED/20 k, no power iteration or renormalization.",
        particle_balance="P0 uses area times axial height, unit angular source integral; roundoff in the saved "
                         "SN8 weights is retained. The signed physical balance excludes internal radial exchange.",
        inputs=data.checks, radial_response_sha256=binding["response_sha256"],
        original_rank2_replay=replay, ranks=ranks,
        full132_negative_outflow_replay=endpoint_diagnostic(data, fields["full132"], exchange),
        projection=rank_error_decomposition(data, fields["rank2"], fields["full132"]),
        rank2_minus_full=dict(
            volume_weighted_relative_scalar_l2=float(np.sqrt(np.sum(volume*(reduced-full)**2)/np.sum(volume*full**2))),
            sodium_region1_relative_by_layer=(reduced[0]/full[0]-1).tolist(),
            relative_outward_current_by_end=(np.array(ranks["rank2"]["outward_current_by_end"])
                                            /ranks["full132"]["outward_current_by_end"]-1).tolist(),
        ),
    )
    if save:
        from d4a_3d_holdout import save_fields
        path = work / "group1_exchange_faces.npz"
        save_fields(path, fields)
        result["saved_faces"] = dict(file=path.name, sha256=digest(path),
                                     dimensions="axial face (0–12), SN8 direction, radial region")
        write_atomically(work / "group1_exchange_pair.json", json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    print(json.dumps(compare(args.save), indent=2, allow_nan=False))
