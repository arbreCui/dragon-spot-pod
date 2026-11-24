"""Independent dense face-equation replay for the fixed-source group-1 rank-two comparison."""

import numpy as np

from d4a_3d_reference_xs import original_xs
from d4a_wall_p1_p0_balance import radial_response
from d4a_white_radial_response import SERIES, read_white_response


def archived_and_candidate_radial(work):
    _, scatter, fission, _ = original_xs()
    offgroup = scatter[:, :, :, 0].copy()
    group = np.arange(offgroup.shape[1])
    offgroup[:, group, group] = 0.0
    archived = radial_response(work, offgroup, fission)[0]
    old_blocks = [np.diag(archived[:, zone]) for zone in range(3)]
    candidate_blocks = []
    for zone in range(3):
        data = read_white_response(zone + 1, 1)
        inverse = np.linalg.solve(data.matrix, np.eye(len(data.area)))
        candidate_blocks.append(inverse - np.diag(data.total_xs))
    return old_blocks, candidate_blocks


def solve_rank2_faces(data, radial):
    """Direct Galerkin assembly, with two basis coefficients for each SN direction on each face."""
    basis = data.basis
    test = basis.T * (data.area / data.area.sum())
    nm = basis.shape[1]
    nq = len(data.mu)
    layers = len(data.height)
    block = nm * nq
    size = (layers + 1) * block
    matrix = np.zeros((layers * block, size))
    rhs = np.zeros(layers * block)
    streaming = np.kron(np.diag(data.mu), test @ basis)
    wall_test = (data.wall_perimeter_cm / data.area.sum()
                 * np.outer(basis[data.wall_region], basis[data.wall_region]))
    wall = np.kron(data.wall_angles, wall_test)
    moments = [np.outer(data.mn[:, order], data.dn[order]) for order in range(data.dn.shape[0])]
    radial_test = [test @ operator @ basis for operator in radial]

    for layer, height in enumerate(data.height):
        total = (test * data.total[:, layer]) @ basis
        collision = np.kron(np.eye(nq), total) + wall
        collision += np.kron(moments[0], radial_test[data.zones[layer]])
        for order, kernel in enumerate(moments):
            within_group = (test * data.self_scatter[order, :, layer]) @ basis
            collision -= np.kron(kernel, within_group)
        left = slice(layer * block, (layer + 1) * block)
        right = slice((layer + 1) * block, (layer + 2) * block)
        matrix[left, left] = 0.5 * height * collision - streaming
        matrix[left, right] = 0.5 * height * collision + streaming
        rhs[left] = (height * (data.mn @ data.source[:, :, layer]) @ test.T).ravel()
    # Eliminate the prescribed zero inflow coordinates before factorization.
    # This keeps the actual vacuum exact without modifying any computed flux.
    free = np.ones((layers + 1, nq, nm), dtype=bool)
    free[0, data.mu > 0, :] = False
    free[-1, data.mu < 0, :] = False
    solution = np.zeros(size)
    solution[free.ravel()] = np.linalg.solve(matrix[:, free.ravel()], rhs)
    denominator = np.linalg.norm(matrix, np.inf) * np.linalg.norm(solution, np.inf) + np.linalg.norm(rhs, np.inf)
    backward_error = np.linalg.norm(matrix @ solution - rhs, np.inf) / denominator
    if backward_error > 100 * np.finfo(float).eps:
        raise ArithmeticError(f"Rank-two dense solve backward error {backward_error}")
    return solution.reshape(layers + 1, nq, nm) @ basis.T, float(backward_error)


def moments_and_current(data, faces):
    """Same order as KEYFLX$ANIS and the saved signed current slots."""
    cells = 0.5 * (faces[:-1] + faces[1:])
    moments = np.einsum("ln,znr->lrz", data.dn, cells)
    current = np.einsum("n,znr->rz", data.angle_weight * data.mu, faces)
    return moments, current


def scalar_error_decomposition(data, reduced, full):
    """Separate truncation of the saved basis from changes in its two coefficients."""
    basis = data.basis
    test = basis.T * (data.area / data.area.sum())
    projection = basis @ np.linalg.solve(test @ basis, test @ full)
    measure = data.area[:, None] * data.height

    def squared_norm(field):
        return np.sum(measure * field ** 2)

    reference = squared_norm(full)
    actual_error = squared_norm(reduced - full)
    outside = squared_norm(full - projection)
    inside = squared_norm(reduced - projection)
    np.testing.assert_allclose(outside + inside, actual_error, rtol=1e-12, atol=0)
    return dict(relative_l2_actual=float(np.sqrt(actual_error / reference)),
                relative_l2_best_in_saved_basis=float(np.sqrt(outside / reference)),
                relative_l2_within_basis=float(np.sqrt(inside / reference)),
                outside_share_of_squared_error=float(outside / actual_error) if actual_error else None)


def rank_error_decomposition(data, reduced_faces, full_faces):
    """Measure the best scalar approximation and split the signed end-current differences."""
    reduced_moments, reduced_current = moments_and_current(data, reduced_faces)
    full_moments, full_current = moments_and_current(data, full_faces)
    result = scalar_error_decomposition(data, reduced_moments[0], full_moments[0])
    basis = data.basis
    test = basis.T * (data.area / data.area.sum())
    projector = basis @ np.linalg.solve(test @ basis, test)
    full_cells = 0.5 * (full_faces[1:] + full_faces[:-1])
    reduced_cells = 0.5 * (reduced_faces[1:] + reduced_faces[:-1])
    projected_cells = full_cells @ projector.T
    measure = data.height[:, None, None] * data.angle_weight[None, :, None] * data.area

    def angular_squared_norm(values):
        return np.sum(measure * values ** 2)

    total = angular_squared_norm(reduced_cells - full_cells)
    outside = angular_squared_norm(projected_cells - full_cells)
    within = angular_squared_norm(reduced_cells - projected_cells)
    reference = angular_squared_norm(full_cells)
    np.testing.assert_allclose(total, outside + within, rtol=1e-12, atol=0)
    out = np.vstack((full_faces[0, data.mu < 0], full_faces[-1, data.mu > 0]))
    result["cell_angle_space_and_volume_weighted"] = dict(
        relative_l2_actual=float(np.sqrt(total / reference)),
        relative_l2_best_in_saved_basis=float(np.sqrt(outside / reference)),
        relative_l2_within_basis=float(np.sqrt(within / reference)),
        outside_share_of_squared_error=float(outside / total) if total else None,
        negative_cells_after_projection=int(np.count_nonzero(projected_cells < 0)),
        negative_escaping_angles_after_projection=int(np.count_nonzero(out @ projector.T < 0)))
    # Outward current is -J at the bottom and +J at the top. Project the regional
    # current itself before integration, a linear operation on the angular flux.
    sign = np.array([-1., 1.])
    target = full_current[:, [0, -1]] * sign
    projected = projector @ target
    full = data.area @ target
    best = data.area @ projected
    actual = data.area @ (reduced_current[:, [0, -1]] * sign)
    if np.any(full <= 0):
        raise ValueError("Cannot form signed relative end-current differences")
    result["end_currents_bottom_top"] = dict(
        full=full.tolist(), projected_full=best.tolist(), rank2=actual.tolist(),
        relative_projection_minus_full=((best - full) / full).tolist(),
        relative_rank2_minus_projection=((actual - best) / full).tolist(),
        relative_rank2_minus_full=((actual - full) / full).tolist())
    return result


def endpoint_diagnostic(data, full_faces, exchange):
    """Trace negative escaping values through each end cell with its solved source fixed."""
    faces = full_faces.transpose(2, 0, 1)
    cells = 0.5 * (faces[:, :-1] + faces[:, 1:])
    moments, _ = moments_and_current(data, full_faces)
    local_source = np.einsum("nl,lrz->rzn", data.mn, data.source + data.self_scatter * moments)
    wall = data.wall_region
    local_source[wall] -= cells[wall] @ data.wall_angles.T * (data.wall_perimeter_cm / data.area[wall])
    zone_exchange = np.asarray(exchange)[data.zones]
    radial = np.einsum("zij,jz->iz", zone_exchange, moments[0])
    absolute_radial_product = np.einsum("zij,jz->iz", abs(zone_exchange), abs(moments[0]))
    effective_source = local_source - radial[:, :, None] * data.mn[:, 0]
    ends = {}
    for name, end, upwind, layer, mask in (
        ("lower", 0, 1, 0, data.mu < 0), ("upper", -1, -2, -1, data.mu > 0),
    ):
        outgoing = faces[:, end, mask]
        incoming = faces[:, upwind, mask]
        source = effective_source[:, layer, mask]
        sigma = data.total[:, layer, None]
        tau = sigma * data.height[layer] / abs(data.mu[mask])
        negative = outgoing < 0
        negative_source = negative & (source < 0)
        low_tau = negative_source & (tau < 2)
        high_tau = negative & (source > 0) & (tau > 2)
        diamond = ((1 - 0.5 * tau) * incoming + tau * source / sigma) / (1 + 0.5 * tau)
        characteristic = incoming * np.exp(-tau) - (source / sigma) * np.expm1(-tau)
        # The face-reconstructed scalar is the result of a second floating-point
        # evaluation of the condensed scalar system. The angular source contains
        # the highly cancelling C*phi product, so scale the backward check by
        # |C|*|phi| before cancellation, including the local sweep factor.
        sweep = tau / ((1 + 0.5 * tau) * sigma)
        raw_scale = (abs(incoming) + abs(outgoing)
                     + sweep * (abs(source) + absolute_radial_product[:, layer, None] * abs(data.mn[mask, 0])))
        backward_error = np.max(abs(diamond - outgoing) / raw_scale)
        system_size = moments[0].size
        if backward_error > 8 * system_size * np.finfo(float).eps:
            raise ArithmeticError(f"Endpoint diamond backward error {backward_error}")
        np.testing.assert_array_equal(diamond < 0, negative)

        def tau_range(selection):
            selected = tau[selection]
            return [float(selected.min()), float(selected.max())] if selected.size else None

        ends[name] = dict(
            negative_outgoing=int(negative.sum()),
            positive_upwind=int((negative & (incoming > 0)).sum()),
            negative_effective_source=int(negative_source.sum()),
            positive_before_radial_among_negative_source=int(
                (negative_source & (local_source[:, layer, mask] > 0)).sum()),
            characteristic_still_negative=int((negative & (characteristic < 0)).sum()),
            characteristic_turns_positive=int((negative & (characteristic > 0)).sum()),
            positive_source_tau_over_two=int(high_tau.sum()),
            negative_source_tau_below_two=int(low_tau.sum()),
            positive_source_high_tau_characteristic_positive=int((high_tau & (characteristic > 0)).sum()),
            negative_source_low_tau_characteristic_negative=int((low_tau & (characteristic < 0)).sum()),
            positive_source_high_tau_range=tau_range(high_tau),
            negative_source_low_tau_range=tau_range(low_tau),
            diamond_replay_max_abs_error=float(np.max(abs(diamond - outgoing))),
            diamond_replay_max_scaled_backward_error=float(backward_error),
        )
    return ends


def compare():
    from d4a_group1_fixed_source import load_group1
    data = load_group1()
    results = {}
    old, candidate = archived_and_candidate_radial(SERIES / "map20")
    for label, radial in (("old_rank2", old), ("candidate_rank2", candidate)):
        faces, backward_error = solve_rank2_faces(data, radial)
        moments, current = moments_and_current(data, faces)
        difference = abs(moments - data.seed_moments)
        results[label] = dict(
            equation_backward_error=backward_error,
            moment_max_difference_over_saved_peak_by_order=(
                difference.max(axis=(1, 2)) / abs(data.seed_moments).max(axis=(1, 2))).tolist(),
            current_max_difference_over_saved_peak=float(
                abs(current - data.seed_current).max() / abs(data.seed_current).max()),
            sodium_scalar_by_layer=moments[0, 0].tolist(),
            nonpositive_scalar_cells=int(np.count_nonzero(moments[0] <= 0)),
            bottom_top_outward_current=(-data.area @ current[:, 0], data.area @ current[:, -1]),
        )
    return results


if __name__ == "__main__":
    import json
    print(json.dumps(compare(), indent=2, allow_nan=False))
