"""Conservative axial characteristic control for the original-wall AAA group 80.

The within-cell directional source is constant and depends on the true cell
average. No clipping is applied in constructing a source, field or tally.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import numpy as np
from scipy.linalg.lapack import dgbtrf, dgbtrs

from aaa_full_radial_audit import _bands, regional_equation
from aaa_helium_endpoints import face_score
from aaa_helium_exchange_solver import ART, GROUP, NA, NR, NZ, digest
from aaa_white_return_binding import read_group


ARCHIVE = ART / "aaa-helium-exchange-20261118"
OUT = ART / "aaa-g080-negative-endfaces-20261118"


def characteristic_left_weight(f, scheme="characteristic"):
    """Weight on the low-z face in the physical cell average [direction, cell, region]."""
    mu = f["mu"].astype(float)
    total = f["total"][f["mat"]].astype(float)
    tau = f["vol1d"].astype(float)[None, :, None] * total / abs(mu[:, None, None])
    if scheme == "diamond":
        return np.full(tau.shape, 0.5)
    if scheme != "characteristic" or np.any(tau <= 0):
        raise ValueError("Expected positive optical thickness and a supported spatial scheme")
    # The smallest actual optical thickness is 0.042. Also allow thin/opaque
    # nonvoid cells without cancellation or overflow at the limiting weights.
    incoming = np.empty_like(tau)
    thin = tau < 1e-3
    incoming[thin] = .5 - tau[thin]/12 + tau[thin]**3/720
    regular = ~thin
    t = tau[regular]
    incoming[regular] = 1/t - np.exp(-t)/(-np.expm1(-t))
    return np.where(mu[:, None, None] > 0, incoming, 1 - incoming)


def regional_response(f, left_weight):
    """Solve frozen regional blocks for the inhomogeneous and 48 extra P0 sources."""
    mu = f["mu"].astype(float)
    thickness = f["vol1d"].astype(float)
    kl, ku, il, ir, vacuum = _bands(mu)
    cells, directions = np.arange(NZ)[:, None], np.arange(NA)[None, :]
    row_faces = cells + (mu[None, :] > 0)
    base = np.empty((NA, NZ + 1, NR))
    maps = np.empty((NA, NZ + 1, NR, NZ))
    stream = np.diag(mu)
    for r in range(NR):
        dd_left, dd_right, source = regional_equation(f, r)
        h_kernel = dd_left + dd_right
        left = left_weight[:, :, r].T[:, None, :]
        band = np.zeros((2*kl+ku+1, (NZ+1)*NA), order="F")
        band[il] = h_kernel * left - stream
        band[ir] = h_kernel * (1-left) + stream
        band[kl+ku, vacuum] = 1.
        lu, piv, info = dgbtrf(band, kl, ku, overwrite_ab=1)
        if info:
            raise ValueError(f"Singular regional system in region {r+1}")
        rhs = np.zeros((NZ+1, NA, NZ+1))
        rhs[row_faces, directions, 0] = source
        rhs[row_faces, directions, cells+1] = thickness[:, None]*f["mn"][None, :, 0]
        x, info = dgbtrs(lu, kl, ku, rhs.reshape(-1, NZ+1), piv)
        if info:
            raise ValueError(f"Regional responses failed in region {r+1}")
        columns = x.reshape(NZ+1, NA, NZ+1).transpose(1, 0, 2)
        base[:, :, r], maps[:, :, r] = columns[:, :, 0], columns[:, :, 1:]
    return base, maps


def directional_source(f, cell, operator):
    moments = np.einsum("la,azr->lzr", f["dn"], cell)
    scatter = np.einsum("al,zrl,lzr->azr", f["mn"], f["sgas"][f["mat"]], moments)
    external = np.einsum("al,lzr->azr", f["mn"], f["qext"][0])
    exchange = np.einsum("zrs,zs->zr", operator, moments[0])
    total_source = external + scatter - f["mn"][:, 0, None, None]*exchange[None, :, :]
    wall = f["white_row"].item()-1
    total_source[:, :, wall] -= f["white_angle"] @ cell[:, :, wall] / f["weight"][wall]
    return total_source, external, exchange


def check_field(f, face, cell, operator, characteristic):
    """Check the physical conservation equation and an independent exponential sweep."""
    q, external, exchange = directional_source(f, cell, operator)
    mu, w = f["mu"].astype(float), f["w"].astype(float)
    h, area = f["vol1d"].astype(float), f["vol2d"].astype(float)
    total = f["total"][f["mat"]].astype(float)
    defect = mu[:, None, None]*np.diff(face, axis=1)/h[None, :, None] + total*cell - q
    # Constant radial/angle test: include the actual exchange, retaining the
    # native small radial balance defect instead of resetting the radial sum.
    layer_residual = np.einsum("a,azr,r->z", w, defect, area)
    layer_source = np.einsum("a,azr,r->z", w, external, area)
    if np.any(layer_source <= 0):
        raise ValueError("Expected positive external integrated sources")
    scalar = np.einsum("a,azr->zr", w, cell)
    check = dict(max_angular_balance_over_external_peak=float(abs(defect).max()/abs(external).max()),
                 max_layer_balance_over_external=float(np.max(abs(layer_residual)/layer_source)),
                 min_cell_scalar=float(scalar.min()), min_directional_source=float(q.min()),
                 area_integrated_radial_exchange_end_over_sum_abs=[
                     float(area@exchange[z]/(area@abs(exchange[z]))) for z in (0, -1)])
    if not np.isfinite(face).all() or check["max_angular_balance_over_external_peak"] > 1e-8:
        raise ValueError(f"Angular or scalar balance check failed: {check}")
    if characteristic:
        trial = np.zeros_like(face)
        trial_cell = np.empty_like(cell)
        for a, direction in enumerate(mu):
            order = range(NZ) if direction > 0 else reversed(range(NZ))
            for z in order:
                incoming = trial[a, z if direction > 0 else z+1]
                tau = total[z]*h[z]/abs(direction)
                equilibrium = q[a, z] / total[z]
                one_minus_atten = -np.expm1(-tau)
                trial[a, z+1 if direction > 0 else z] = incoming + one_minus_atten*(equilibrium-incoming)
                trial_cell[a, z] = equilibrium + (incoming-equilibrium)*(one_minus_atten/tau)
        check["exp_sweep_face_error_over_peak"] = float(abs(trial-face).max()/abs(face).max())
        check["exp_sweep_cell_average_error_over_peak"] = float(abs(trial_cell-cell).max()/abs(cell).max())
        if max(check["exp_sweep_face_error_over_peak"], check["exp_sweep_cell_average_error_over_peak"]) > 1e-8:
            raise ValueError("Independent constant-source characteristic replay disagrees")
    check["ends"] = []
    intensity = face_score(f, face)
    for i, (z, mask) in enumerate(((0, mu < 0), (-1, mu > 0))):
        trace = face[mask, z]
        neg = np.minimum(trace, 0.)
        check["ends"].append(dict(outgoing_intensity=float(intensity[i].sum()),
                                  negative_angles=int((trace<0).sum()), minimum=float(trace.min()),
                                  negative_integral=float((w[mask] @ neg) @ area)))
    return scalar, check


def solve_pair(f, c, scheme):
    left = characteristic_left_weight(f, scheme)
    base, maps = regional_response(f, left)
    base_cell = left*base[:, :-1] + (1-left)*base[:, 1:]
    maps_cell = left[:, :, :, None]*maps[:, :-1] + (1-left)[:, :, :, None]*maps[:, 1:]
    zero_source_scalar = np.einsum("a,azr->zr", f["dn"][0], base_cell)
    scalar_response = np.einsum("a,azrs->zrs", f["dn"][0], maps_cell)
    d = f["radial2d"][:, f["mat1d"]-1].T[:, :, None]*np.eye(NR)
    saved, metadata = {}, {}
    for label, operator in (("frozen", d), ("updated", np.broadcast_to(c, d.shape))):
        delta = operator-d
        # Solve for the extra signed radial source directly. The close regional
        # scalar values give a much smaller difference after the exchange action.
        schur = np.einsum("zrt,zts->zrst", delta, scalar_response).reshape(NZ*NR, NZ*NR) + np.eye(NZ*NR)
        rhs = np.einsum("zrs,zs->zr", delta, zero_source_scalar)
        extra = np.linalg.solve(schur, rhs.ravel()).reshape(NZ, NR)
        for refinement in range(2):
            face = base - np.einsum("azrk,kr->azr", maps, extra)
            cell = left*face[:, :-1] + (1-left)*face[:, 1:]
            phi = np.einsum("a,azr->zr", f["dn"][0], cell)
            source_error = np.einsum("zrs,zs->zr", delta, phi)-extra
            if refinement == 0:
                extra += np.linalg.solve(schur, source_error.ravel()).reshape(NZ, NR)
        scalar, check = check_field(f, face, cell, operator, scheme == "characteristic")
        check["exchange_source_residual_over_external_peak"] = float(abs(source_error).max()/abs(f["qext"]).max())
        if check["exchange_source_residual_over_external_peak"] > 1e-9:
            raise ValueError("Schur source and reconstructed exchange disagree")
        saved.update({label+"_face":face, label+"_cell":cell, label+"_scalar":scalar})
        metadata[label] = check
    return saved, metadata


def main():
    captured = read_group(GROUP)
    source_file = ARCHIVE / "exchange_fields.npz"
    receipt = json.loads((ARCHIVE/"exchange_solver.json").read_text())
    if digest(source_file) != receipt["exchange_fields_sha256"] or captured.field_sha256 != receipt["capture_sha256"]:
        raise ValueError("Group or exchange capture identity mismatch")
    with np.load(source_file, allow_pickle=False) as archive:
        if archive["group"].item() != GROUP:
            raise ValueError("Group mismatch")
        c = archive["radial_C"]
        historical, diamond_checks = solve_pair(captured.field, c, "diamond")
        rollback = {}
        for label in ("frozen", "updated"):
            for suffix in ("face", "scalar"):
                name = f"{label}_{suffix}"
                rollback[name] = float(np.max(abs(historical[name]-archive[name]))/np.max(abs(archive[name])))
        if max(rollback.values()) > 1e-10:
            raise ValueError("Diamond rollback disagrees with original group field")
    fields, characteristic_checks = solve_pair(captured.field, c, "characteristic")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUT) as temp:
        fields_file = Path(temp) / "spatial_fields.npz"
        np.savez_compressed(fields_file, group=GROUP, **fields)
        report = dict(group=GROUP, historical_exchange_sha256=receipt["exchange_fields_sha256"],
                      capture_sha256=captured.field_sha256, fields_sha256=digest(fields_file),
                      diamond_rollback_over_peak=rollback, diamond=diamond_checks, characteristic=characteristic_checks,
                      spatial_scheme="Constant effective directional source per layer; analytic exponential face and volume averages",
                      exchange_action="Native P0 angular placement of full C phi or same archived diagonal D phi",
                      conservation="Per-direction signed streaming + total collision - effective source, tested before angle and area integration")
        report_file = Path(temp) / "spatial.json"
        report_file.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
        fields_file.replace(OUT/fields_file.name)
        report_file.replace(OUT/report_file.name)


if __name__ == "__main__":
    main()
