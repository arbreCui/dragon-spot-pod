"""D4-A group 1, signed angular radial exchange and conservative end characteristics."""

import numpy as np
from scipy.linalg import solve


def left_face_weights(data):
    """Physical layer mean as low-face weight plus its complementary high-face weight."""
    na, nr = len(data.mu), len(data.area)
    weights = np.full((len(data.height), na, nr), 0.5)
    for z in (0, len(data.height) - 1):
        tau = data.total[:, z] * data.height[z] / abs(data.mu[:, None])
        if np.any(tau <= 0):
            raise ValueError("Positive end layer optical thickness required for D4-A")
        incoming = np.empty_like(tau)
        thin = tau < 1e-3
        incoming[thin] = 0.5 - tau[thin] / 12 + tau[thin] ** 3 / 720
        t = tau[~thin]
        incoming[~thin] = 1/t - np.exp(-t)/(-np.expm1(-t))
        weights[z] = np.where(data.mu[:, None] > 0, incoming, 1 - incoming)
    return weights


# 2026-12-01: optional Petrov-Galerkin test spaces, keyed by the trial basis bytes (empty: Bubnov-Galerkin, unchanged)
TEST_BASES = {}


def test_basis_for(basis):
    return TEST_BASES.get(np.ascontiguousarray(basis, dtype=float).tobytes(), basis) if TEST_BASES else basis


def solve_directional(data, radial_action, basis=None):
    """Eliminate one layer at a time with zero imposed incoming flux at each end.

    Each physical angular balance sees net internal radial outflow per area.
    An optional basis restricts the angular *faces*. The physical end-cell mean
    used to evaluate all terms is the characteristic mean at the local total XS.
    """
    nz, na, nr = len(data.height), len(data.mu), len(data.area)
    if np.shape(radial_action) != (len(np.unique(data.zones)), na*nr, na*nr):
        raise ValueError("Expected one physical angular radial matrix per temperature zone")
    wleft = left_face_weights(data)
    modes = nr if basis is None else basis.shape[1]
    if basis is not None:
        trial = np.kron(np.eye(na), basis)
        test = np.kron(np.eye(na), test_basis_for(basis).T * (data.area/data.area.sum()))
    plus = np.repeat(data.mu > 0, modes)
    minus = ~plus
    nn, np_ = minus.sum(), plus.sum()
    bottom_emission = np.zeros(np_)
    bottom_reflection = np.zeros((np_, nn))
    saved = []
    region = np.arange(nr)
    diagonal = np.diag_indices(na*nr)
    streaming = np.repeat(data.mu, nr)
    for z, dz in enumerate(data.height):
        h = np.array(radial_action[data.zones[z]], dtype=float, copy=True)
        h[diagonal] += np.tile(data.total[:, z], na)
        h4 = h.reshape(na, nr, na, nr)
        scatter = np.einsum("al,lr,lb->arb", data.mn, data.self_scatter[:, :, z], data.dn)
        h4[:, region, :, region] -= scatter.transpose(1, 0, 2)
        wall = data.wall_region
        h4[:, wall, :, wall] += (data.wall_perimeter_cm / data.area[wall]) * data.wall_angles
        low = h * wleft[z].ravel()
        high = h - low
        low[diagonal] -= streaming / dz
        high[diagonal] += streaming / dz
        source = (data.mn @ data.source[:, :, z]).ravel()
        if basis is not None:
            low = (test @ low) @ trial
            high = (test @ high) @ trial
            source = test @ source
        # p_z = emission + reflection @ n_z.  At bottom p_0 = 0.
        lp = low[:, plus]
        mat = np.column_stack((low[:, minus] + lp @ bottom_reflection, high[:, plus]))
        rhs = np.column_stack((source - lp @ bottom_emission, -high[:, minus]))
        response = solve(mat, rhs, assume_a="gen", check_finite=True)
        saved.append(response)
        bottom_emission = response[nn:, 0]
        bottom_reflection = response[nn:, 1:]
    # At top n_N = 0. Each saved map returns both unknown outgoing half ranges.
    modal = np.zeros((nz+1, na*modes))
    for z in reversed(range(nz)):
        response = saved[z]
        outgoing = response[:, 0] + response[:, 1:] @ modal[z+1, minus]
        modal[z, minus], modal[z+1, plus] = outgoing[:nn], outgoing[nn:]
    faces = modal.reshape(nz+1, na, modes)
    if basis is not None:
        faces = faces @ basis.T
    cells = wleft*faces[:-1] + (1-wleft)*faces[1:]
    return faces, cells


def audit_directional(data, radial_action, faces, cells, basis=None):
    """Independent balance, exponential face/true-mean replay, positivity and currents."""
    nr, nz = data.total.shape
    na = len(data.mu)
    if faces.shape != (nz+1, na, nr) or cells.shape != (nz, na, nr):
        raise ValueError("Invalid physical angular field dimensions")
    if not (np.isfinite(faces).all() and np.isfinite(cells).all()):
        raise ValueError("Nonfinite angular field")
    moments = np.einsum("la,zar->lrz", data.dn, cells)
    scatter = np.einsum("al,lrz->zar", data.mn, data.self_scatter*moments)
    external = np.einsum("al,lrz->zar", data.mn, data.source)
    wall = np.zeros_like(cells)
    r = data.wall_region
    wall[:, :, r] = ((cells[:, :, r] @ data.wall_angles.T) *
                     (data.wall_perimeter_cm / data.area[r]))
    radial = np.stack([(radial_action[t] @ c.ravel()).reshape(na, nr)
                       for t, c in zip(data.zones, cells, strict=True)])
    q = external + scatter - radial - wall
    streaming = np.diff(faces, axis=0) * data.mu[None, :, None] / data.height[:, None, None]
    collision = cells * data.total.T[:, None, :]
    residual = streaming + collision - q
    scale = abs(streaming) + abs(collision) + abs(external) + abs(scatter) + abs(radial) + abs(wall)
    def layer_rate(field):
        return np.einsum("zar,a,r->z", field, data.angle_weight, data.area)*data.height

    source = layer_rate(external)
    if np.any(source <= 0):
        raise ValueError("Expected positive integrated layer source")
    radial_rate = layer_rate(radial)
    wall_rate = layer_rate(wall)
    balance = layer_rate(residual)/source
    geometry_balance = layer_rate(residual-radial)/source
    projected = residual
    projected_scale = scale
    if basis is not None:
        test = basis * (data.area/data.area.sum())[:, None]
        projected, projected_scale = residual @ test, scale @ abs(test)
    peak = abs(faces).max()
    ends = []
    for name, z, hface, leaving in (("lower", 0, 0, data.mu<0), ("upper", nz-1, nz, data.mu>0)):
        lo, hi = faces[z], faces[z+1]
        pos = data.mu[:, None] > 0
        incoming = np.where(pos, lo, hi)
        outgoing = np.where(pos, hi, lo)
        tau = data.total[:,z]*data.height[z]/abs(data.mu[:, None])
        equilibrium = q[z] / data.total[:, z]
        loss = -np.expm1(-tau)
        independent_face = np.exp(-tau)*incoming + loss*equilibrium
        independent_mean = equilibrium + (incoming-equilibrium)*(loss/tau)
        trace = faces[hface, leaving]
        ends.append(dict(
            end=name, negative_outgoing_count=int((trace<0).sum()), min_outgoing=float(trace.min()),
            outgoing_count=int(trace.size),
            outward_current=float((data.angle_weight[leaving]*abs(data.mu[leaving])) @ trace @ data.area),
            characteristic_face_max_error_over_global_peak=float(abs(independent_face-outgoing).max()/peak),
            characteristic_mean_max_error_over_global_peak=float(abs(independent_mean-cells[z]).max()/peak),
        ))
    inflow = np.r_[faces[0, data.mu>0].ravel(), faces[-1, data.mu<0].ravel()]
    return dict(ends=ends,
                projected_angular_max_residual_over_peak_scale=float(abs(projected).max()/projected_scale.max()),
                layer_integrated_rates=dict(external=source.tolist(), axial_divergence=layer_rate(streaming).tolist(),
                                            total_collision=layer_rate(collision).tolist(),
                                            self_scatter=layer_rate(scatter).tolist(),
                                            internal_radial_net=radial_rate.tolist(), wall_net=wall_rate.tolist()),
                layer_balance_over_external=balance.tolist(),
                layer_balance_excluding_internal_exchange_over_external=geometry_balance.tolist(),
                layer_internal_radial_net_over_external=(radial_rate/source).tolist(),
                layer_wall_net_over_external=(wall_rate/source).tolist(),
                max_abs_vacuum_inflow=float(abs(inflow).max()),
                min_interior_face_angle=float(faces[1:-1].min()),
                negative_interior_face_angles=int((faces[1:-1]<0).sum()),
                min_cell_angle=float(cells.min()), negative_cell_angles=int((cells<0).sum()),
                min_scalar=float(moments[0].min()), nonpositive_scalar_cells=int((moments[0]<=0).sum()))
