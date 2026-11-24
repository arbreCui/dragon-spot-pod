"""Apply saved, angle-resolved lateral open-flight responses on a uniform AAA stack.

The first-layer seed contains face-integrated, angular-weighted outgoing currents
per unit regional volume source (ports 0..7) or imposed incident face amplitude
(ports 8..13). Layers run bottom to top, faces retain their native order and the
axial ends are vacuum. Only open flights are shifted. White closure is global
over all faces and layers. Inputs and outputs retain the caller's angular order.
"""

import json
from pathlib import Path

import numpy as np


def _array(value, name):
    array = np.asarray(value)
    if array.dtype.kind not in "fiu" or not np.isfinite(array).all():
        raise ValueError(f"{name} must contain finite real numbers")
    return np.asarray(array, dtype=np.float64)


def _open_action(seed, drive, opposite):
    """Shift first-layer open-flight columns without forming the full operator."""
    ns, _, nz, cases = drive.shape
    out = np.zeros((ns, 6, nz, cases))
    for lag in range(nz):
        count = nz - lag
        out[:, :, lag:] += np.einsum("sfr,srzc->sfzc", seed[:, :, lag], drive[:, :, :count])
        if lag:
            # Reverse the flight direction in the seed lookup only. The source
            # keeps its own signed direction, even for a downward flight.
            out[:, :, :count] += np.einsum("sfr,srzc->sfzc", seed[opposite, :, lag], drive[:, :, lag:])
    return out


def apply_white_ports(kernel, q, measure, mu, omega, basis_side, area, dz, *, inverse=None):
    """Act on q[angle,region,layer,(case)] using kernel[angle,face,lag,14].

    measure[angle,face,layer] is current per unit white inflow on that face.
    omega is the physical angular weight (native w/2). basis_side carries
    the sign of the solver's test function. Outgoing and incoming remain
    integrated face currents; weak_wall is their signed, tested difference
    per angular weight and cell volume. q may be signed. An archived inverse
    can replace the boundary linear solve after checking it against this kernel.
    """
    mu, omega = _array(mu, "mu"), _array(omega, "omega")
    if mu.ndim != 1 or not mu.size or omega.shape != mu.shape:
        raise ValueError("Expected one angular weight per axial ordinate")
    if np.any(mu == 0) or np.any(abs(mu) >= 1) or np.any(omega <= 0) or abs(omega.sum() - 1) > 2e-7:
        raise ValueError("Expected interior, nonzero ordinates and physical weights w/2")
    if len(np.unique(mu)) != len(mu):
        raise ValueError("Expected unique axial ordinates")
    opposite = np.abs(mu[:, None] + mu).argmin(axis=1)
    if (not np.array_equal(mu[opposite], -mu) or not np.array_equal(omega[opposite], omega)):
        raise ValueError("Every angle must have its opposite with the same angular weight")
    kernel, measure, q = _array(kernel, "kernel"), _array(measure, "measure"), _array(q, "q")
    ns = len(mu)
    if kernel.ndim != 4 or kernel.shape[:2] != (ns, 6) or kernel.shape[3] != 14:
        raise ValueError("Expected a first-layer open kernel [angle,6 faces,layer lag,8+6 ports]")
    nz = kernel.shape[2]
    if not nz or measure.shape != (ns, 6, nz) or q.ndim not in (3, 4) or q.shape[:3] != (ns, 8, nz):
        raise ValueError("Source and incident measures must use the same angles, regions, faces and layers as the kernel")
    if np.any(kernel < 0) or np.any(measure <= 0) or np.any(kernel[mu < 0, :, 1:] != 0):
        raise ValueError("Open currents must be nonnegative, with no upward propagation for negative mu")
    if not np.allclose(kernel[:, :, 0], kernel[opposite, :, 0], rtol=5e-12, atol=0):
        raise ValueError("Opposite ordinates disagree on the same-layer response")
    if (not np.allclose(measure, measure[:, :, :1], rtol=2e-13, atol=0) or
            not np.allclose(measure, measure[opposite], rtol=2e-13, atol=0)):
        raise ValueError("Shifting a seed requires layer-uniform measures and axial reflection symmetry")
    for scalar, name in ((basis_side, "basis_side"), (area, "area"), (dz, "dz")):
        if _array(scalar, name).ndim or (name != "basis_side" and scalar <= 0):
            raise ValueError(f"Invalid normalization scalar {name}")
    one = q.ndim == 3
    if one:
        q = q[..., None]
    nc = q.shape[-1]
    if not nc:
        raise ValueError("Expected at least one source")
    direct = _open_action(kernel[..., :8], q, opposite)
    normalizer = measure.sum(axis=0)
    layers = np.arange(nz)
    lag = np.abs(layers[:, None] - layers)
    # Summing all angular states commutes with the opposite-state permutation.
    # The input amplitudes are common across angles only after the white closure.
    wall_seed = kernel[..., 8:]
    flow = wall_seed.sum(axis=0)[:, lag, :].transpose(0, 1, 3, 2).reshape(6 * nz, 6 * nz)
    transfer = flow / normalizer.reshape(-1, 1)
    emitted = normalizer.ravel()
    if np.any(flow.sum(axis=0) > (1 + 5e-12) * emitted):
        raise ValueError("Open flights return more lateral current than was injected")
    system = np.eye(6 * nz) - transfer
    drive = direct.sum(axis=0).reshape(6 * nz, nc) / emitted[:, None]
    if inverse is None:
        amplitudes = np.linalg.solve(system, drive)
    else:
        inverse = _array(inverse, "inverse")
        if inverse.shape != system.shape or np.max(abs(system @ inverse - np.eye(6 * nz))) >= 5e-12:
            raise ValueError("Archived white inverse does not match the open kernel")
        amplitudes = inverse @ drive
    amplitude = amplitudes.reshape(6, nz, nc)
    angular_in = np.broadcast_to(amplitude, (ns, 6, nz, nc))
    outgoing = direct + _open_action(wall_seed, angular_in, opposite)
    incoming = measure[..., None] * angular_in
    net = outgoing - incoming
    defect = np.abs(net.sum(axis=0))
    scale = (np.abs(outgoing) + np.abs(incoming)).sum(axis=0)
    ratio = np.divide(defect, scale, out=np.zeros_like(defect), where=scale > 0)
    balance = float(np.max(ratio))
    if not np.isfinite(amplitude).all() or not np.isfinite(scale).all() or not np.isfinite(balance) or balance >= 5e-12:
        raise ValueError("White return fails angular-current closure on a face/layer")
    weak = basis_side * net.sum(axis=1) / (omega[:, None, None] * area * dz)
    if not np.isfinite(weak).all():
        raise ValueError("Non-finite weak wall term")
    different_layers = (np.tile(layers, 6)[:, None] != np.tile(layers, 6))
    received = flow.sum(axis=0)
    cross = np.divide((flow * different_layers).sum(axis=0), received,
                      out=np.zeros_like(received), where=received > 0)
    return dict(weak_wall=weak[..., 0] if one else weak, outgoing=outgoing[..., 0] if one else outgoing,
                incoming=incoming[..., 0] if one else incoming, amplitude=amplitude[..., 0] if one else amplitude,
                transfer=transfer, cross_layer_fraction=cross, balance_relative=balance)


def _relative_columns(value, reference):
    """Scale each input by its own largest reference output, including zero columns."""
    value, reference = np.asarray(value), np.asarray(reference)
    if value.shape != reference.shape:
        raise ValueError("Incompatible reference shape")
    err = np.abs(value - reference).reshape(-1, value.shape[-1]).max(axis=0)
    den = np.abs(reference).reshape(-1, value.shape[-1]).max(axis=0)
    if np.any((den == 0) & (err != 0)):
        raise ValueError("A null archived response is nonzero")
    return float(np.divide(err, den, out=np.zeros_like(err), where=den > 0).max())


def verify_saved_ports():
    """Recreate independent H20/L4 columns and native responses, using saved inverses."""
    from aaa_white_return_replay import checked_action

    artifacts = Path(__file__).resolve().parents[1] / "artifacts"
    white = artifacts / "axial-material-AAA-white-trace-refined-layered-full-20261005/white/h20_n4"
    trace = artifacts / "axial-material-AAA-native-white-surface-trace-analysis-20261006/analysis"
    result = {}
    with np.load(white / "geometry.npz", allow_pickle=False) as geom:
        mu = geom["mu"]
        opposite = np.abs(mu[:, None] + mu).argmin(axis=1)
        measure = geom["radial"].reshape(8, 6, 4)
        q = geom["q"].reshape(8, 8, 4, 258)
        np.testing.assert_array_equal(q[..., :256].reshape(256, 256), np.eye(256))
        for group in (51, 61, 98):
            with (np.load(trace / f"raw_g{group}.npz", allow_pickle=False) as raw,
                  np.load(trace / f"g{group}.npz", allow_pickle=False) as fields,
                  np.load(white / f"g{group}_q32.npz", allow_pickle=False) as reference):
                order = raw["angular_to_full"]
                np.testing.assert_array_equal(mu[order], raw["mu"])
                np.testing.assert_array_equal(measure[order], raw["geometric_incoming_measure"])
                omega = np.empty_like(mu)
                omega[order] = raw["omega"]
                full = raw["operator"][:, 32:56, :56].reshape(8, 6, 4, 14, 4)
                seed = full[..., 0]
                # Probe all angle-tagged drives independently at each source layer
                # and compare with actual columns that were excluded from the seed.
                errors = {}
                for name, ports in (("volume_columns", slice(0, 8)), ("wall_columns", slice(8, 14))):
                    black = seed[..., ports]
                    nport = black.shape[-1]
                    drive = np.broadcast_to(np.eye(nport * 4).reshape(nport, 4, -1), (8, nport, 4, nport * 4))
                    out = _open_action(black, drive, opposite)
                    target = full[:, :, :, ports, :].reshape(8, 6, 4, nport * 4)
                    errors[name] = max(_relative_columns(state, ref) for state, ref in zip(out, target))

                def apply(source):
                    return apply_white_ports(seed, source, measure, mu, omega, raw["basis"][0],
                                             raw["volume"].sum(), 5., inverse=reference["white_inverse"])

                closed = apply(q)
                amp = reference["white_amplitudes"]
                errors["transfer"] = _relative_columns(closed["transfer"], reference["white_transfer"])
                errors["amplitude"] = _relative_columns(closed["amplitude"].reshape(24, 258), amp)
                open_volume = full[:, :, :, :8].reshape(8, 24, 32)
                open_wall = full[:, :, :, 8:].reshape(8, 24, 24)
                expected_out = open_volume @ q.reshape(8, 32, 258) + open_wall @ amp
                errors["directional_outgoing"] = _relative_columns(closed["outgoing"].reshape(8, 24, 258), expected_out)
                errors["integrated_outgoing"] = _relative_columns(closed["outgoing"].sum(axis=0).reshape(24, 258),
                                                                  reference["white_radial"])
                if min(closed["outgoing"].min(), closed["incoming"].min(), closed["amplitude"].min()) < 0:
                    raise ValueError("A positive archived source produced a negative current")

                # Independent archived tests include 32 angular/layer drives and
                # six combinations. Also subtract two as a genuinely signed drive.
                combo = raw["inputs"][:, :32].reshape(8, 8, 4, 38)
                model = apply(combo)
                ref_weak = fields["native_weak_wall"]
                errors["weak_wall"] = _relative_columns(model["weak_wall"][order], ref_weak)
                errors["combo_outgoing"] = _relative_columns(model["outgoing"][order], fields["actual_radial_outgoing"])
                signed_q = combo[..., 0] - combo[..., 17]
                signed = apply(signed_q)
                signed_ref = ref_weak[..., 0] - ref_weak[..., 17]
                errors["signed_weak_wall"] = _relative_columns(signed["weak_wall"][order, :, None], signed_ref[..., None])
                # Replay the production interface with the positive nonuniform
                # control measured independently of the first-layer seed. Its
                # full archived outputs resolve both axial ends and all angles.
                control = dict(check_q=q[..., -2], check_outgoing=expected_out[..., -2].reshape(8, 6, 4),
                               check_birth=reference["white_birth"][-2], check_collision=reference["white_collision"][-2],
                               check_escape=reference["white_axial"][:, -2].reshape(2, 8).sum(axis=1))
                def checked(control_data):
                    return checked_action(seed, signed_q, measure, mu, omega, raw["basis"][0],
                                          raw["volume"].sum(), 5., control_data,
                                          volume_measure=geom["volume"].reshape(8, 8, 4), inverse=reference["white_inverse"])

                wall = checked(control)
                errors["checked_signed_weak_wall"] = _relative_columns(wall[order, :, None], signed_ref[..., None])
                # Changing collision with birth preserves their tabulated balance;
                # the separate integral of the actual source must reject the pair.
                incorrect = (
                    dict(control, check_birth=control["check_birth"] + 1., check_collision=control["check_collision"] + 1.),
                    dict(control, check_outgoing=control["check_outgoing"][opposite]),
                )
                for invalid in incorrect:
                    try:
                        checked(invalid)
                    except ValueError:
                        continue
                    raise ValueError("The independent control accepted mismatched evidence")
                errors["local_balance"] = max(r["balance_relative"] for r in (closed, model, signed))
                if not all(0 <= e < 5e-12 for e in errors.values()):
                    raise ValueError(f"Group {group} compressed reconstruction failed: {errors}")
                # Independently close the positive-source ledger using the measured
                # full open volume/end rows and the reconstructed white amplitudes.
                op = raw["operator"]
                all_out = op[:, :, :32] @ q.reshape(8, 32, 258) + op[:, :, 32:56] @ closed["amplitude"].reshape(24, 258)
                with np.load(white.parent.parent / "inputs/inventory.npz", allow_pickle=False) as inventory:
                    gi, = np.flatnonzero(inventory["groups"] == group)
                    sigma = inventory["group_totals"][gi]
                birth = np.einsum("sv,svc->c", geom["volume"], q.reshape(8, 32, 258))
                collision = np.einsum("v,svc->c", np.repeat(sigma, 4), all_out[:, :32])
                escape = all_out[:, 56:].sum(axis=(0, 1))
                physical = float(np.max(np.abs(birth - collision - escape) / birth))
                if not 0 <= physical < 1e-10:
                    raise ValueError(f"Group {group} positive-source balance defect {physical}")
                fraction = closed["cross_layer_fraction"]
                result[group] = dict(**errors, positive_balance=physical,
                                     cross_layer_percent=[100 * float(fraction.min()), 100 * float(fraction.max())])
    return result


if __name__ == "__main__":
    print(json.dumps(verify_saved_ports(), indent=2))
