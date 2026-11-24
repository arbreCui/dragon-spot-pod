"""Evaluate a lateral white-return candidate using archived response matrices only."""

import json

import numpy as np

import prepare_rank1_cache_memory_dedup_file_snapshot_native_angular_capture as corrected
from probe_refined_AAA_white_odd_response import native
from white_side_trace_kernel import trace_exchange


ART = corrected.ART
GROUPS = (51, 61, 98)
FULL = ART / "axial-material-AAA-white-trace-refined-layered-full-20261005"
WHITE = FULL / "white/h20_n4"
TRACE = ART / "axial-material-AAA-native-white-surface-trace-analysis-20261006/analysis"
ANGULAR = ART / "axial-material-AAA-white-trace-refined-native-angular-response-20261005"


def relative_columns(error, scale):
    """Maximum of the columnwise infinity errors, using a scale for each source."""
    columns = error.reshape(-1, error.shape[-1])
    if np.any(scale <= 0):
        raise ValueError("Expected a positive reference scale in each source column")
    return float(np.max(np.abs(columns).max(axis=0) / scale))


def odd_screen(group, sigma, area_by_region, perimeter):
    """Apply just the old/new wall term to one saved zero-gradient odd field."""
    odd = ART / 'axial-material-AAA-white-trace-refined-native-odd-response-20261005'
    area_by_region = np.asarray(area_by_region, dtype=float)
    sigma = np.asarray(sigma, dtype=float)
    if area_by_region.shape != (8,) or sigma.shape != (8,) or not np.all(area_by_region > 0):
        raise ValueError('Expected eight regional physical areas and eight collision totals')
    area = sum(float(x) for x in area_by_region)
    fractions = area_by_region / area
    with np.load(ANGULAR / f'angular_response_g{group}.npz', allow_pickle=False) as z:
        mu, omega = z['native_mu'], z['omega']
        gram = float(z['gram'])
        basis = z['source_lifting'][:8, 0]
        lifted = z['source_lifting'] @ mu
        modal = z['projected_response'] @ mu
        bulk = z['white_integrals'] @ lifted
        outgoing = (z['white_outgoing'] @ lifted).reshape(8, 6)
        angular_means = (z['white_angular_means'] @ lifted).reshape(8, 8)
        incoming_amp = z['white_amplitudes'] @ lifted
        even_amp = z['white_amplitudes'] @ abs(lifted)
        relative_return = np.max(abs(incoming_amp)) / np.max(abs(even_amp))
        positive_balance = np.max(abs(z['raw_balance_defect']) / z['raw_balance_scale'])
        if relative_return > 5e-12 or positive_balance > 1e-6:
            raise ValueError('Archived odd cancellation or positive-source balance failed')
        np.testing.assert_allclose(gram * modal, angular_means @ (fractions * basis),
                                   atol=5e-12, rtol=5e-12)

        # Independent native pair b(1+mu/2) minus b(1-mu/2). Both flights
        # had identical prescribed white inflow, so its difference is exactly zero.
        fields, self_term, groups, _ = native(odd / 'inputs/white.bin')
        idx = np.flatnonzero(np.asarray(groups) == group)
        if len(idx) != 3:
            raise ValueError('Expected the archived minus/zero/plus triplet')
        delta = fields[..., idx[2]] - fields[..., idx[0]]
        positive_bulk = fields[:, :, :8, idx[2]] + self_term[..., idx[2]]
        negative_bulk = fields[:, :, :8, idx[0]] + self_term[..., idx[0]]
        native_bulk = (positive_bulk - negative_bulk).ravel()
        native_out = delta[:, :, 8:].reshape(8, 6)
        bulk_check = np.max(abs(native_bulk - bulk)) / np.max(abs(native_bulk))
        out_check = np.max(abs(native_out - outgoing)) / np.max(abs(native_out))
        if max(bulk_check, out_check) > 5e-12:
            raise ValueError('Independent native odd pair does not reproduce the response action')

        rhs = gram * mu
        tau = np.dot(fractions * basis**2, sigma)
        old_wall = basis[0]**2 * (trace_exchange(mu, 2 * omega, perimeter, area) @ modal)
        # Outgoing is integrated over the face and carries the angular weight.
        true_wall = basis[0] * outgoing.sum(axis=1) / (omega * area)
        full_collision = angular_means @ (fractions * basis * sigma)
        def defect(wall, collision):
            return float(np.max(abs(rhs - collision - wall)) / np.max(abs(rhs)))

        return dict(old_relative_residual=defect(old_wall, tau * modal),
                    wall_only_relative_residual=defect(true_wall, tau * modal),
                    full_collision_relative_residual=defect(true_wall, full_collision),
                    collision_offspace_over_rhs=float(np.max(abs(full_collision - tau * modal)) / np.max(abs(rhs))),
                    signed_odd_current=float(gram * np.dot(omega * mu, modal)),
                    conditional_signed_odd_current=float(gram * np.dot(omega * mu, z['conditional_response'] @ mu)),
                    odd_return_amplitude_relative=float(relative_return), positive_balance=float(positive_balance),
                    independent_odd_volume_relative=float(bulk_check), independent_odd_outgoing_relative=float(out_check))


def wall_return(response, q, normalizer):
    """Apply the saved lateral inverse for a vacuum-ended source on the archive grid."""
    # Each state has 64 fixed input columns: 32 volume, 24 wall and 8 end.
    columns = np.arange(512).reshape(8, 64)
    black = response["fixed_radial"]
    drive = (black[:, columns[:, :32].ravel()] @ q.reshape(256, -1)) / normalizer[:, None]
    transfer = black[:, columns[:, 32:56]].sum(axis=1) / normalizer[:, None]
    inverse = response["white_inverse"]
    np.testing.assert_allclose(transfer, response["white_transfer"], rtol=1e-13, atol=1e-15)
    np.testing.assert_allclose((np.eye(24) - transfer) @ inverse, np.eye(24), rtol=0, atol=5e-12)
    return inverse @ drive, transfer, drive


def finite_height(group, sigma, geometry):
    # The external volume sources and zero axial inflow are identical in both cases.
    q = geometry["q"]
    measure = geometry["radial"]
    normalizer = measure.sum(axis=0)
    if q.shape != (8, 32, 258) or np.any(measure <= 0):
        raise ValueError("Expected 258 archived sources and a positive measure on each wall coordinate")
    np.testing.assert_array_equal(q[:, :, :256].reshape(256, 256), np.eye(256))
    with (np.load(WHITE / f"g{group}_q16.npz") as low,
          np.load(WHITE / f"g{group}_q32.npz") as reference,
          np.load(TRACE / f"raw_g{group}.npz") as raw,
          np.load(TRACE / f"g{group}.npz") as trace):
        amplitude, transfer, drive = wall_return(low, q, normalizer)
        np.testing.assert_array_equal(normalizer, low["white_normalizer"])
        side = slice(32, 56)
        operator = raw["operator"]
        direct = np.einsum("sov,svc->soc", operator[:, :, :32], q, optimize=True)
        returned = operator[:, :, side] @ amplitude
        output = direct + returned
        out_current = output[:, side]
        in_current = measure[:, :, None] * amplitude
        imbalance = out_current.sum(axis=0) - in_current.sum(axis=0)
        closure = relative_columns(imbalance, out_current.sum(axis=0).max(axis=0))
        birth = np.einsum("sv,svc->c", geometry["volume"], q)
        collision = np.einsum("v,svc->c", np.repeat(sigma, 4), output[:, :32])
        escape = output[:, 56:].sum(axis=(0, 1))
        balance = float(np.max(np.abs(birth - collision - escape) / birth))
        amplitude_error = relative_columns(amplitude - reference["white_amplitudes"],
                                           reference["white_amplitudes"].max(axis=0))
        angular_flux = output[:, :32] / geometry["stored_volume"][None, :, None]
        jz = np.einsum("s,svc->vc", geometry["mu"], angular_flux)
        current_error = relative_columns(jz - reference["white_jz"], reference["white_jz_scale"].max(axis=0))
        if (not np.isfinite(output).all() or np.min(output) < 0 or np.min(amplitude) < 0
                or max(closure, amplitude_error, current_error) >= 5e-12 or balance >= 1e-10):
            raise ValueError("Archived geometric white or balance screen failed")

        # Weight rows by physical incoming measure to count current, rather than amplitude.
        cross = np.arange(24)[:, None] % 4 != np.arange(24)[None, :] % 4
        flow = normalizer[:, None] * transfer
        fraction = (flow * cross).sum(axis=0) / flow.sum(axis=0)
        omitted = (transfer * cross) @ amplitude
        omitted_relative = np.abs(omitted).max(axis=0) / np.abs(drive).max(axis=0)

        # Test only the signed lateral wall term: do not insert collision or axial escape into it.
        order = raw["angular_to_full"]
        omega = raw["omega"]
        area = raw["volume"].sum()
        dz = 5.0
        np.testing.assert_array_equal(geometry["mu"][order], raw["mu"])
        diff = (out_current - in_current)[order].reshape(8, 6, 4, -1)
        wall = raw["basis"][0] * diff.sum(axis=1) / (omega[:, None, None] * area * dz)
        lifted = raw["source_lifting"] @ raw["source_coefficients"]
        native_wall = trace["native_weak_wall"]
        trial_wall = wall[:, :, :256] @ lifted
        weights = np.sqrt(omega[:, None, None] * dz)
        def error_by_source(candidate):
            return (np.linalg.norm(weights * (candidate - native_wall), axis=(0, 1))
                    / np.linalg.norm(weights * native_wall, axis=(0, 1)))
        weak_error = error_by_source(trial_wall).max()
        if weak_error >= 5e-12:
            raise ValueError("Directional wall terms disagree on the saved source family")
        local_error = error_by_source(trace["conditional_weak_wall"])[-6:]

        # On the full family of radial sources, can wall current be recovered from projected volume alone?
        full_field = angular_flux[order, :, :256].reshape(8, 8, 4, 256) / omega[:, None, None, None]
        volume_map = np.einsum("r,srzc->szc", raw["testing"], full_field).reshape(32, 256)
        wall_map = (weights * wall[:, :, :256]).reshape(32, 256)
        _, singular, row_basis = np.linalg.svd(volume_map, full_matrices=False)
        if singular[-1] <= 256 * np.finfo(float).eps * singular[0]:
            raise ValueError("Expected 32 observable volume coordinates")
        invisible = wall_map - (wall_map @ row_basis.T) @ row_basis
        return dict(cross_layer_percent=100 * np.array([fraction.min(), fraction.max()]),
                    suppress_cross_layer_residual_percent=100 * np.array([omitted_relative.min(), omitted_relative.max()]),
                    amplitude_relative=amplitude_error, face_layer_balance=closure, physical_balance=balance,
                    signed_current_scaled_error=current_error, angular_wall_relative=float(weak_error),
                    old_wall_six_combinations_percent=100 * np.array([local_error.min(), local_error.max()]),
                    volume_only_unobservable_wall_percent=100 * np.linalg.norm(invisible) / np.linalg.norm(wall_map))


def check_baseline(group, field, sigma, areas):
    with np.load(ANGULAR / f"angular_response_g{group}.npz") as native:
        np.testing.assert_array_equal(field["basis"][:, 0], -native["source_lifting"][:8, 0])
    np.testing.assert_array_equal(field["vol2d"], areas)
    np.testing.assert_array_equal(field["total"][field["mat"]], np.broadcast_to(sigma, (48, 8)))
    np.testing.assert_array_equal(field["vol1d"], np.full(48, 3.125))
    np.testing.assert_array_equal(field["zcode"], [0, 0])
    if field["white_row"].item() != 1:
        raise ValueError("Unexpected sidewall radial region")
    np.testing.assert_allclose(field["white_mode"].item(), float(field["basis"][0, 0])**2, rtol=1e-13)
    kernel = trace_exchange(field["mu"], field["w"], field["white_perimeter"].item(), areas.sum())
    np.testing.assert_allclose(kernel, field["white_angle"], rtol=1e-13, atol=5e-15)


def main():
    capture = corrected.read_capture(corrected.OUT / "AAA/angular_capture.bin")
    with (np.load(FULL / "inputs/inventory.npz") as inventory,
          np.load(WHITE / "geometry.npz") as geometry):
        np.testing.assert_array_equal(inventory["groups"], GROUPS)
        for i, group in enumerate(GROUPS):
            sigma, areas = inventory["group_totals"][i], inventory["weights"][:8]
            field = corrected.unpack(capture["groups"][group - 1], capture["dimensions"][6])
            check_baseline(group, field, sigma, areas)
            result = finite_height(group, sigma, geometry)
            result["zero_gradient"] = odd_screen(group, sigma, areas, field["white_perimeter"].item())
            print(json.dumps({"group": group, **result}, default=lambda x: x.tolist(), allow_nan=False))


if __name__ == "__main__":
    main()
