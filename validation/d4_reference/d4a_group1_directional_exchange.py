"""D4-A group 1. Reconstruct internal interface currents from the original white-boundary ray sweep."""

from dataclasses import dataclass
import argparse
import json

import numpy as np
from scipy.linalg import solve

from d4a_group1_fixed_source import load_group1
from d4a_white_radial_response import SERIES
from d4a_map9_leakage import digest, write_atomically


@dataclass
class AngularExchange:
    action: np.ndarray             # zone, receiving (angle,region), driving (angle,region)
    inverse: np.ndarray            # inverse volume response at fixed incoming white intensities
    wall_to_source: np.ndarray     # volume source change at fixed mean angular flux per wall input
    wall_from_flux: np.ndarray     # closed-wall intensities per driving (angle,region)
    bin_index: np.ndarray
    weights: np.ndarray
    conditioning: list


def close_white(data, trace):
    """Eliminate volume sources and the twelve common-white inflows at prescribed angular means."""
    nr, na = len(data.area), len(data.mu)
    polar = np.abs(data.mu)[:, None] == trace.mu_abs[None, :]
    np.testing.assert_array_equal(polar.sum(axis=1), np.ones(na))
    bins = np.argmax(polar, axis=1)
    weights = trace.wall_weight[bins] / 2
    np.testing.assert_allclose(weights.sum(), 1)
    nf = trace.response.shape[-1] - nr
    actions, inverses, wall_to_source, wall_from_flux, conditioning = [], [], [], [], []
    for zone, response in enumerate(trace.response):
        vv, vb = response[:, :nr, :nr], response[:, :nr, nr:]
        bv, bb = response[:, nr:, :nr], response[:, nr:, nr:]
        inverse = np.stack([solve(m, np.eye(nr), assume_a="gen") for m in vv])
        subtract_source = inverse @ vb
        out_from_flux = bv @ inverse
        # The original 12 numerical white faces reflect into themselves, with unit albedo.
        wall_system = np.eye(nf) - np.einsum("a,afg->fg", weights, (bb - bv @ subtract_source)[bins])
        summed_out = np.hstack([weight * out_from_flux[p] for weight, p in zip(weights, bins)])
        wall_map = solve(wall_system, summed_out, assume_a="gen")
        internal = trace.internal_out[zone] - trace.internal_in[zone]
        local = internal[:, :, :nr] @ inverse
        from_wall = internal[:, :, nr:] - internal[:, :, :nr] @ subtract_source
        action = from_wall[bins].reshape(na * nr, nf) @ wall_map
        for a, p in enumerate(bins):
            s = slice(a * nr, (a + 1) * nr)
            action[s, s] += local[p]
        actions.append(action)
        inverses.append(inverse)
        wall_to_source.append(subtract_source)
        wall_from_flux.append(wall_map)
        conditioning.append(dict(region_response=np.linalg.cond(vv).tolist(),
                                 white_inflow_system=float(np.linalg.cond(wall_system))))
    return AngularExchange(np.stack(actions), np.stack(inverses), np.stack(wall_to_source),
                           np.stack(wall_from_flux), bins, weights, conditioning)


def interface_ledger(data, trace, operator, cells):
    """Recover the two actual gross currents independently of their condensed difference."""
    ledger = {k: [] for k in ("internal_in", "internal_out", "wall_in", "wall_out",
                              "white_inflow", "white_outflow", "auxiliary_radial_source")}
    layer_mismatch, white_residual, interface_residual, action_residual = [], [], [], []
    wall_particle_residual = []
    wall_measure_ratio = (np.array(trace.summary["face_unweighted_track_measure"]) *
                          sum(trace.summary["native_current_weight"]) / trace.summary["face_native_measure"])
    for z, psi in enumerate(cells):
        zone = data.zones[z]
        bins = operator.bin_index
        b = operator.wall_from_flux[zone] @ psi.ravel()
        q = (operator.inverse[zone, bins] @ psi[:, :, None])[:, :, 0] - operator.wall_to_source[zone, bins] @ b
        driving = np.column_stack((q, np.broadcast_to(b, (len(bins), len(b)))))
        faces = np.einsum("aij,aj->ai", trace.response[zone, bins], driving)
        layer_mismatch.append(float(np.max(abs(faces[:, :len(data.area)] - psi)) / np.max(abs(psi))))
        outgoing = faces[:, len(data.area):]
        white_residual.append(float(np.max(abs(operator.weights @ outgoing - b)) / np.max(abs(b))))
        # The directional boundary response uses stored V$; incoming particles actually see the track measure.
        face_out = operator.weights @ outgoing
        face_in = wall_measure_ratio * b
        wall_particle_residual.append(float(np.max(abs(face_out - face_in)/(abs(face_out) + abs(face_in)))))
        ledger["white_inflow"].append(b)
        ledger["white_outflow"].append(outgoing)
        ledger["auxiliary_radial_source"].append(q)
        for key in ("internal_in", "internal_out", "wall_in", "wall_out"):
            ledger[key].append(np.einsum("aij,aj->ai", getattr(trace, key)[zone, bins], driving))
        incoming, exiting = ledger["internal_in"][-1], ledger["internal_out"][-1]
        gross_scale = (abs(incoming) + abs(exiting)) @ data.area
        interface_residual.append(float(np.max(abs((exiting - incoming) @ data.area) / gross_scale)))
        condensed = (operator.action[zone] @ psi.ravel()).reshape(psi.shape)
        action_residual.append(float(np.max(abs(condensed - (exiting - incoming))) / np.max(abs(incoming) + abs(exiting))))
    return ({key: np.stack(val) for key, val in ledger.items()},
            dict(flux_trace_relative_by_layer=layer_mismatch, white_face_relative_by_layer=white_residual,
                 measured_white_particle_balance_by_layer=wall_particle_residual,
                 internal_transfer_relative_by_layer=interface_residual,
                 condensed_vs_interface_relative_by_layer=action_residual))


def physical_balance(data, fields, cells, faces):
    """P0 audit using crossing tallies, physical region areas and an independent current sum."""
    phi = np.einsum("a,zar->zr", data.angle_weight, cells)
    current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
    volume = data.height[:, None] * data.area
    endflow = np.diff(current, axis=0) * data.area
    collision = volume * data.total.T * phi
    self_source = volume * data.self_scatter[0].T * phi
    source = volume * data.source[0].T
    internal = volume * np.einsum("a,zar->zr", data.angle_weight, fields["internal_out"] - fields["internal_in"])
    # P0 of the original axial P1 wall vanishes. Keep the f32 quadrature weights as archived.
    region = endflow + collision + internal - self_source - source
    scale = ((abs(current[1:]) + abs(current[:-1])) * data.area + abs(collision) +
             abs(self_source) + abs(internal) + abs(source))
    layer_source = source.sum(axis=1)
    with_exchange = region.sum(axis=1) / layer_source
    without_exchange = (endflow + collision - self_source - source).sum(axis=1) / layer_source
    worst = np.unravel_index(np.argmax(abs(region)/scale), region.shape)
    return dict(layer_current_change=endflow.sum(axis=1).tolist(), layer_collisions=collision.sum(axis=1).tolist(),
                layer_self_scattering=self_source.sum(axis=1).tolist(), layer_external_source=layer_source.tolist(),
                layer_internal_net=internal.sum(axis=1).tolist(), layer_relative_balance=with_exchange.tolist(),
                layer_relative_balance_excluding_internal=without_exchange.tolist(),
                max_abs_layer_relative_balance=float(max(abs(with_exchange).max(), abs(without_exchange).max())),
                worst_region_layer_one_based=[int(worst[1])+1, int(worst[0])+1],
                max_abs_region_relative_balance=float(np.max(abs(region)/scale)))


def compare_old(data, old, faces):
    ends = {}
    for label, i, mask in (("lower", 0, data.mu < 0), ("upper", -1, data.mu > 0)):
        previous, current = old[i, mask], faces[i, mask]
        neg = previous < 0
        if neg.sum() != 80:
            raise ValueError("Wrong comparison field for the earlier negative-outflow result")
        ends[label] = dict(previous_negative=int(neg.sum()), now_negative=int((current < 0).sum()),
                           old_negative_still_negative=int((neg & (current < 0)).sum()),
                           new_negative=int((~neg & (current < 0)).sum()),
                           lower_bound_on_former_negatives=float(current[neg].min()))
    return ends


def compare_ranks(data, full_faces, full_cells, reduced_faces, reduced_cells):
    volume = data.height[:, None] * data.area
    weights = data.angle_weight
    scalar, reduced = [np.einsum("a,zar->zr", weights, field) for field in (full_cells, reduced_cells)]
    currents = []
    for f in (full_faces, reduced_faces):
        j = np.einsum("a,far,r->f", weights * data.mu, f, data.area)
        currents.append(np.array([-j[0], j[-1]]))
    relative = np.sqrt(np.sum(volume * (reduced-scalar)**2) / np.sum(volume * scalar**2))
    return dict(relative_scalar_l2=float(relative), full132_end_current=currents[0].tolist(),
                rank2_end_current=currents[1].tolist(),
                rank2_minus_full_relative_end_current=(currents[1]/currents[0]-1).tolist(),
                full132_sodium_by_layer=scalar[:, 0].tolist(), rank2_sodium_by_layer=reduced[:, 0].tolist(),
                rank2_minus_full_relative_sodium_by_layer=(reduced[:, 0]/scalar[:, 0]-1).tolist())


def run(save=False):
    from d4a_3d_holdout import save_fields
    from d4a_group1_directional_axial import audit_directional, solve_directional
    from d4a_group1_directional_tracks import CACHE, load_directional_tracks
    work = SERIES / "map20"
    data = load_group1()
    trace = load_directional_tracks()
    operator = close_white(data, trace)
    old_binding = json.loads((work / "group1_exchange_pair.json").read_text())["saved_faces"]
    old_path = work / old_binding["file"]
    if digest(old_path) != old_binding["sha256"]:
        raise ValueError("Previous group-1 comparison fields differ from their result record")
    faces, cells = solve_directional(data, operator.action)
    audit = audit_directional(data, operator.action, faces, cells)
    fields, tallies = interface_ledger(data, trace, operator, cells)
    balance = physical_balance(data, fields, cells, faces)
    radial_birth = np.asarray(trace.summary["conditional_angular_volume_over_stored_area"])[operator.bin_index]
    sig_rad = np.asarray(trace.summary["radial_total_xs"])[data.zones, None, :]
    terms = [fields["internal_out"], -fields["internal_in"], fields["wall_out"], -fields["wall_in"],
             sig_rad * cells, -radial_birth * fields["auxiliary_radial_source"]]
    # Native source isolation and ray propagation use distinct self-integration formulas.
    per_layer = np.max(abs(sum(terms)), axis=(1, 2)) / np.max(sum(abs(t) for t in terms), axis=(1, 2))
    with np.load(old_path, allow_pickle=False) as previous:
        paired = compare_old(data, previous["full132"], faces)
    limit = 5e-7
    passes = dict(all_outgoing_nonnegative=all(r["now_negative"] == 0 for r in paired.values()),
                  each_layer_balanced=balance["max_abs_layer_relative_balance"] <= limit,
                  zero_vacuum_inflow=audit["max_abs_vacuum_inflow"] == 0,
                  angular_equation=audit["projected_angular_max_residual_over_peak_scale"] <= limit,
                  trace_reconstruction=all(max(values) <= limit for values in tallies.values()))
    result = dict(group=1, source=data.checks, previous_full_sha256=old_binding["sha256"],
                  characteristics="Analytic constant-source cell mean and exit in end layers 1 and 12. Interior diamond.",
                  wall="Original 12-face white inflow closes the auxiliary radial reconstruction. "
                       "Only internal crossings enter physical region balances. Original axial P1 wall enters once.",
                  trace=trace.summary, trace_cache_sha256=digest(CACHE),
                  conditioning=operator.conditioning, tolerance=limit,
                  full132=dict(end_comparison=paired, angular=audit, trace=tallies, balance=balance,
                               auxiliary_radial_raw_balance_over_peak_scale_by_layer=per_layer.tolist(),
                               minimum_directional_internal_in=float(fields["internal_in"].min()),
                               minimum_directional_internal_out=float(fields["internal_out"].min())),
                  full_gate=passes)
    archive = dict(full132_faces=faces, full132_cell_mean=cells, **fields)
    if all(passes.values()):
        rf, rc = solve_directional(data, operator.action, data.basis)
        reduced_fields, reduced_tallies = interface_ledger(data, trace, operator, rc)
        result["rank2"] = dict(angular=audit_directional(data, operator.action, rf, rc, data.basis),
                               balance=physical_balance(data, reduced_fields, rc, rf), trace=reduced_tallies,
                               negative_internal_in=int(np.sum(reduced_fields["internal_in"] < 0)),
                               negative_internal_out=int(np.sum(reduced_fields["internal_out"] < 0)))
        result["rank2_minus_full"] = compare_ranks(data, faces, cells, rf, rc)
        archive.update(rank2_faces=rf, rank2_cell_mean=rc)
        archive.update({"rank2_" + name: reduced_fields[name] for name in ("internal_in", "internal_out")})
    if save:
        path = work / "group1_directional_fields.npz"
        save_fields(path, archive)
        result["saved"] = dict(file=path.name, sha256=digest(path),
                               radial_current_units="Directional incoming/outgoing interface crossing rates per area",
                               internal_current_axes=["layer", "signed SN8 direction", "receiving region"])
        write_atomically(work / "group1_directional_exchange.json", json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(run(parser.parse_args().save), indent=2, allow_nan=False))
