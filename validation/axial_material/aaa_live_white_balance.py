"""Audit current group solutions from the regional inputs, face traces and wall currents."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from aaa_white_positive import PositiveScorer, compile_scorer
from aaa_white_return_binding import read_group
from aaa_white_return_grid import load_group_grid
from aaa_white_return_ports import apply_white_ports


def regional_fields(field, face):
    """Reconstruct the terms before radial testing, using this solution's moments."""
    face = np.asarray(face, dtype=float)
    if face.shape != (32, 49) or not np.isfinite(face).all():
        raise ValueError("Expected the actual 32 by 49 solved modal face field")
    mu = field["mu"]
    if max(abs(face[mu > 0, 0]).max(), abs(face[mu < 0, -1]).max()) > 1e-12 * abs(face).max():
        raise ValueError("Non-vacuum incoming axial face")
    cell = 0.5 * (face[:, 1:] + face[:, :-1])
    basis = field["basis"][:, 0].astype(float)
    regional_flux = cell[:, :, None] * basis
    moments = np.einsum("la,azr->lzr", field["dn"], regional_flux)
    scatter = np.einsum("al,zrl,lzr->azr", field["mn"], field["sgas"][field["mat"]], moments)
    radial = (field["mn"][:, 0, None, None] * field["radial2d"][:, field["mat1d"]-1].T
              * moments[0])
    external = np.einsum("al,lzr->azr", field["mn"], field["qext"][0])
    collision = field["total"][field["mat"]] * regional_flux
    return cell, dict(external=external, scatter=scatter, radial=radial, collision=collision)


def ledger(field, face, terms, weak_wall, test):
    """Audit mu*d(psi)/dz + total*psi + radial + wall - scatter - qext."""
    weights = field["weight"] * test
    omega = field["w"].astype(float) / 2
    h = field["vol1d"].astype(float)
    basis = field["basis"][:, 0].astype(float)
    # Signed weak currents per transverse area, on the same w/2 angular measure.
    sided = field["mu"][:, None].astype(float) * face * (weights @ basis)
    currents = omega @ sided
    rows = {key: (value @ weights) * h for key, value in terms.items()}
    rows["wall"] = h * weak_wall
    rows["streaming"] = np.diff(sided, axis=1)
    residual = rows["streaming"] + rows["collision"] + rows["radial"] + rows["wall"] - rows["external"] - rows["scatter"]
    absolute_terms = sum(abs(x) for x in rows.values())
    scaled = np.divide(abs(residual), absolute_terms, where=absolute_terms != 0,
                       out=np.zeros_like(residual))
    if np.any((absolute_terms == 0) & (residual != 0)):
        raise ValueError("Unbalanced zero-scale row")
    integrated = {key: (omega @ value).sum().item() for key, value in rows.items()}
    layer_balance = omega @ residual
    ext = abs(omega @ rows["external"])
    return dict(**integrated, bottom_out=float(-currents[0]), top_out=float(currents[-1]),
                max_angular_row_relative=float(scaled.max()),
                max_layer_defect_over_external=float((abs(layer_balance)/ext).max()),
                signed_global_defect_over_external=float(layer_balance.sum()/ext.sum()))


def geometry_wall(field, grid, kernel, terms):
    source = (terms["external"] + terms["scatter"] - terms["radial"]).transpose(0, 2, 1)
    normal = float(field["basis"][field["white_row"].item()-1, 0])
    closed = apply_white_ports(kernel, source, grid.measure, grid.mu, grid.w.astype(float)/2,
                               normal, field["vol2d"].sum(dtype=float), 3.125)
    return source, closed


def independent_flight(number, grid, source, closed, scorer):
    """Score the actual effective source and imposed solution amplitude independently."""
    np.testing.assert_array_equal(grid.sigma, scorer.grid.sigma[number-1])
    source = np.ascontiguousarray(source)
    amplitude = np.ascontiguousarray(closed["amplitude"])
    side_incoming = closed["incoming"].sum(axis=0)
    expected = closed["outgoing"]
    source_scale = float(np.sum(grid.volume_measure * abs(source)))
    wall_scale = float(np.sum(abs(closed["incoming"])))
    direction_scale = (abs(expected) + abs(closed["incoming"])).max(axis=0)
    side_scale = (abs(expected) + abs(closed["incoming"])).sum(axis=0)
    if min(source_scale, side_scale.min(), direction_scale.min()) <= 0:
        raise ValueError("Incomplete nonzero independent source or wall reference")
    reports = {}
    low = None
    for order, (nodes, weights) in scorer.orders.items():
        outgoing = np.zeros((32, 6, 48))
        per_ray = np.zeros((32, scorer.nr, 5))
        code = scorer.fn(scorer.nr, *scorer.inputs, grid.sigma.astype(float), source,
                         amplitude, order, nodes, weights, outgoing, per_ray)
        if code:
            raise RuntimeError(f"Independent first-exit integral returned {code}")
        tallies = np.ascontiguousarray(per_ray.reshape(-1, 5).T).sum(axis=1)
        birth, side_in, collision, bottom, top = tallies
        report = dict(birth=float(birth), collision=float(collision),
                      bottom_escape=float(bottom), top_escape=float(top),
                      side_in=float(side_in), side_out=float(outgoing.sum()),
                      birth_relative=float(abs(birth - (grid.volume_measure*source).sum())/source_scale),
                      incoming_relative=float(abs(side_in-side_incoming.sum())/wall_scale),
                      particle_relative=float(abs(birth-collision-bottom-top)/source_scale),
                      open_relative=float(abs(birth+side_in-collision-bottom-top-outgoing.sum())/(source_scale+wall_scale)),
                      max_directional_relative=float((abs(outgoing-expected).max(axis=0)/direction_scale).max()),
                      max_face_layer_relative=float((abs(outgoing.sum(axis=0)-side_incoming)/side_scale).max()))
        loc = [report[key] for key in ("birth_relative", "incoming_relative", "max_directional_relative", "max_face_layer_relative")]
        if low is None:
            low = outgoing, tallies
        else:
            report["outgoing_order_relative"] = float((abs(outgoing-low[0]).max(axis=0)/direction_scale).max())
            report["tallies_order_relative_to_birth"] = float(abs(tallies-low[1]).max()/source_scale)
            loc.extend((report["outgoing_order_relative"], report["tallies_order_relative_to_birth"]))
        if not (max(loc) < 5e-12 and max(report["open_relative"], report["particle_relative"]) < 1e-10):
            raise ValueError(f"Final effective-source flight balance failed: {report}")
        reports[str(order)] = report
    return reports


def audit_group_balance(number, old_face, new_face, rollback_face, response_path, *, scorer=None):
    """Compare three POD ledgers and test the new wall on its actual converged group field."""
    group = read_group(number)
    field, grid = group.field, load_group_grid(number)
    path = Path(response_path)
    with np.load(path, allow_pickle=False) as saved:
        if saved["group"].item() != number or saved["group_signature"].item() != grid.group_signature:
            raise ValueError("Mismatched white response")
        np.testing.assert_array_equal(saved["measure"], grid.measure)
        kernel = saved["kernel"]
    basis = field["basis"][:, 0].astype(float)
    wall_region = field["white_row"].item()-1
    old_wall_matrix = field["white_mode"].item() * field["white_angle"]
    out = dict(group=number, frozen_external_sha256=sha256(field["qext"].tobytes()).hexdigest(),
               field_sha256=group.field_sha256, response_sha256=sha256(path.read_bytes()).hexdigest())
    states = {}
    for label, face in (("legacy", old_face), ("geometric", new_face), ("rollback", rollback_face)):
        cell, terms = regional_fields(field, face)
        if label == "geometric":
            actual_source, closed = geometry_wall(field, grid, kernel, terms)
            weak_wall = closed["weak_wall"]
        else:
            weak_wall = old_wall_matrix @ cell
        pod = ledger(field, face, terms, weak_wall, basis)
        area = ledger(field, face, terms, weak_wall/basis[wall_region], np.ones(8))
        if not (pod["max_angular_row_relative"] < 1e-10 and
                max(pod["max_layer_defect_over_external"], abs(pod["signed_global_defect_over_external"])) < 1e-10):
            raise ValueError(f"Group {number} {label} POD balance failed: {pod}")
        out[label] = dict(projected=pod, constant_test=area)
        states[label] = terms
    for label in ("geometric", "rollback"):
        np.testing.assert_array_equal(states["legacy"]["external"], states[label]["external"])
    old_source, frozen_wall = geometry_wall(field, grid, kernel, states["legacy"])
    def change(new, old):
        return float(abs(new-old).max()/abs(old).max())

    saved_face = field["face"][:, 0, :]
    rolled = states["rollback"]
    rollback_source = (rolled["external"] + rolled["scatter"] - rolled["radial"]).transpose(0, 2, 1)
    comparison = dict(
        legacy_face_vs_capture=change(old_face, saved_face),
        rollback_face_vs_capture=change(rollback_face, saved_face),
        rollback_scatter_vs_legacy=change(rolled["scatter"], states["legacy"]["scatter"]),
        rollback_effective_source_vs_legacy=change(rollback_source, old_source))
    if max(comparison.values()) > 1e-10:
        raise ValueError(f"Failed group {number} rollback to the archived group field: {comparison}")
    out["rollback_relative_to_reference_peak"] = comparison
    out["updated_drives"] = dict(
        regional_scatter_max_change_over_old_peak=change(states["geometric"]["scatter"], states["legacy"]["scatter"]),
        effective_source_max_change_over_old_peak=change(actual_source, old_source),
        amplitude_max_change_over_frozen_geometric_peak=change(closed["amplitude"], frozen_wall["amplitude"]),
        minimum_actual_effective_source=float(actual_source.min()),
        compression_face_layer_relative=closed["balance_relative"])
    if scorer is None:
        with TemporaryDirectory() as tmp:
            scorer = PositiveScorer(compile_scorer(tmp))
            out["independent_geometric_flights"] = independent_flight(number, grid, actual_source, closed, scorer)
    else:
        out["independent_geometric_flights"] = independent_flight(number, grid, actual_source, closed, scorer)
    return out
