"""Test the original wall on a self-consistent group-80 field before scoring interfaces."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.linalg import lu_factor, lu_solve

from aaa_g80_original_wall_gate import OUT, layer_ledger, shift
from aaa_helium_exchange_solver import digest
from aaa_live_white_solver import qualified_kernel
from aaa_white_return_binding import read_group
from aaa_white_return_grid import load_group_grid


def boundary_solver(mode, volume_seed, wall_seed, measure, angular_weights):
    """Eliminate either the 288 physical white amplitudes or the 48 original returns."""
    nz = measure.shape[-1]
    distance = np.abs(np.arange(nz)[:, None] - np.arange(nz))
    if mode == "six_diffuse_faces":
        weights = measure.sum(axis=0)
        transfer = wall_seed[..., 8:].sum(axis=0)[:, distance, :].transpose(0,1,3,2)
        matrix = np.eye(6*nz) - transfer.reshape(6*nz,6*nz)/weights.reshape(-1,1)
        factor = lu_factor(matrix)

        def amplitude(volume, wall):
            return lu_solve(factor, (wall.sum(axis=0)/weights).ravel()).reshape(6,nz)
    elif mode == "original_sodium_return":
        # The two signs use mirrored seeds. Their weights are identical, including at lag zero.
        lag = angular_weights @ volume_seed[:,0,:,8:].sum(axis=-1)
        matrix = np.eye(nz) - lag[distance]
        factor = lu_factor(matrix)

        def amplitude(volume, wall):
            return np.broadcast_to(lu_solve(factor, angular_weights @ volume[:,0,:]), (6,nz))
    else:
        raise ValueError("Unknown wall constraint")
    boundary_transfer = np.eye(matrix.shape[0])-matrix
    return amplitude, float(np.linalg.cond(matrix)), float(abs(boundary_transfer).sum(axis=1).max())


def run_gate(mode, group, grid, volume_seed, axial_seed, wall_seed, measure):
    f = group.field
    mu, w = f["mu"].astype(float), f["w"].astype(float)
    angular_weights = w*np.sqrt(1-mu*mu)
    angular_weights /= angular_weights.sum()
    opposite = f["opposite"]-1
    return_amplitude, condition, boundary_norm = boundary_solver(mode,volume_seed,wall_seed,measure,angular_weights)
    qext = f["qext"][0].transpose(0,2,1)
    self_scatter = f["sgas"][f["mat"]].transpose(2,1,0)
    # A positive transport kernel bounds the induced infinity norm by the
    # response to a unit envelope in every region, direction and cell.
    if min(volume_seed.min(),wall_seed.min()) < 0 or boundary_norm >= 1:
        raise ValueError("Cannot apply the positive-response contraction bound")
    sigma = f["total"][f["mat"]].astype(float).T
    unit_source = np.broadcast_to(sigma,(32,8,48))
    unit_volume = shift(volume_seed[..., :8],unit_source,opposite)
    unit_exterior = shift(wall_seed[..., :8],unit_source,opposite)
    unit_incident = np.broadcast_to(return_amplitude(unit_volume,unit_exterior),measure.shape)
    envelope_peak = float((unit_volume+shift(volume_seed[..., 8:],unit_incident,opposite)).max())
    scattering_op = np.einsum("al,lrz,lb->rzab",f["mn"],self_scatter,f["dn"])
    scatter_bound = envelope_peak*float((abs(scattering_op).sum(axis=-1)/sigma[...,None]).max())
    source = qext.copy()
    # Compare the two wall constraints on their own fields at the identical fixed external source.
    for iteration in range(1,201):
        q = np.einsum("al,lrz->arz",f["mn"],source)
        direct_volume = shift(volume_seed[..., :8],q,opposite)
        direct_wall = shift(wall_seed[..., :8],q,opposite)
        amp = return_amplitude(direct_volume,direct_wall)
        white = np.broadcast_to(amp,measure.shape)
        volume = direct_volume + shift(volume_seed[..., 8:],white,opposite)
        moments = np.einsum("la,arz->lrz",f["dn"],volume)
        new_source = qext + self_scatter*moments
        defect = np.max(abs(new_source-source))/np.max(abs(qext))
        if defect < 2e-13:
            break
        source = new_source
    else:
        raise RuntimeError("Group-80 self-scattering did not converge")
    outgoing = direct_wall + shift(wall_seed[..., 8:],white,opposite)
    incoming = white*measure
    ledger = layer_ledger(grid, axial_seed, np.concatenate((q,white),axis=1),
                          volume, incoming, outgoing, opposite)
    if ledger["angular_layer_defect_over_gross"] > 5e-11:
        raise ValueError("Independent axial-plane, wall, source and collision tallies disagree")
    local_white = angular_weights @ volume[:,0,:]
    net = outgoing-incoming
    gross = abs(outgoing)+abs(incoming)
    if np.any(gross.sum(axis=0)<=0) or np.any(gross.sum(axis=1)<=0):
        raise ValueError("Undefined wall comparison scale")
    face_ratio = net.sum(axis=0)/gross.sum(axis=0)
    # The original weak wall is integrated around the perimeter; compare in that same space.
    scale = w[:,None]*0.5*f["vol1d"][None,:]*f["vol2d"].sum(dtype=float)
    expected = (f["white_angle"] @ volume[:,0,:])*scale
    directional = (net.sum(axis=1)-expected)/gross.sum(axis=1)
    # A second comparison factors out small geometrical differences in the track normalizer.
    trace_only = measure.sum(axis=1)*(volume[:,0,:]-local_white)
    directional_trace = (net.sum(axis=1)-trace_only)/gross.sum(axis=1)
    angles = np.r_[13:19]
    ends = {}
    for end,z in (("bottom",0),("top",-1)):
        ends[end] = dict(
            signed_face_net_over_gross_percent=(100*face_ratio[:,z]).tolist(),
            aggregate_signed_net_over_gross_percent=float(100*net[:,:,z].sum()/gross[:,:,z].sum()),
            directional_minus_original_over_gross_percent=(100*directional[:,z]).tolist(),
            six_grazing_directional_differences_percent=(100*directional[angles,z]).tolist(),
            peak_directional_difference_percent=float(100*abs(directional[:,z]).max()))
    worst = np.unravel_index(abs(directional).argmax(),directional.shape)
    return dict(self_scatter_iterations=iteration, self_scatter_residual_over_external_peak=float(defect),
                complete_layer_ledger=ledger,
                boundary_matrix_condition=condition,
                boundary_transfer_infinity_norm=boundary_norm,
                unit_envelope_response_peak=envelope_peak,
                self_scatter_contraction_upper_bound=scatter_bound,
                minimum_external_plus_self_directional_source=float(q.min()),
                minimum_angular_volume=float(volume.min()), minimum_outgoing=float(outgoing.min()),
                minimum_incoming=float(incoming.min()), max_face_net_over_gross_percent=float(100*abs(face_ratio).max()),
                max_original_return_amplitude_difference_over_peak=float(np.max(abs(amp-local_white))/np.max(abs(amp))),
                max_directional_difference_over_gross_percent=float(100*abs(directional).max()),
                per_layer_worst_face_net_over_gross_percent=(100*abs(face_ratio).max(axis=0)).tolist(),
                per_layer_directional_differences_percent=(100*directional.T).tolist(),
                max_track_normalized_directional_difference_percent=float(100*abs(directional_trace).max()),
                largest_directional_difference=dict(direction=int(worst[0]+1),layer=int(worst[1]+1),mu=float(mu[worst[0]])),
                grazing_directions_1based=(angles+1).tolist(), ends=ends)


def main():
    group = read_group(80)
    grid = load_group_grid(80)
    data, response_digest = qualified_kernel(80,None,grid)
    seed_file = OUT/"volume_seed.npz"
    with data, np.load(seed_file,allow_pickle=False) as saved:
        volume = saved["kernel"]
        if volume.shape != (32,8,48,14) or int(saved["order"].item()) != 16:
            raise ValueError("Unexpected group-80 volume receiver")
        np.testing.assert_array_equal(data["measure"],grid.measure)
        reports = {m:run_gate(m,group,grid,volume,saved["axial"],data["kernel"],grid.measure)
                   for m in ("six_diffuse_faces","original_sodium_return")}
    # A directional match and a white face balance must hold in the same field.
    # Use the existing volume-receiver verification precision in fractional units.
    match_tolerance = 1e-10
    for result in reports.values():
        result["original_directional_wall_matches"] = bool(
            result["max_directional_difference_over_gross_percent"]/100 <= match_tolerance)
        result["each_white_face_balances"] = bool(
            result["max_face_net_over_gross_percent"]/100 <= match_tolerance)
    compatible = any(m["original_directional_wall_matches"] and m["each_white_face_balances"]
                     for m in reports.values())
    report = dict(group=80, captured_field_sha256=group.field_sha256, exterior_seed_sha256=response_digest,
                  volume_seed_sha256=digest(seed_file), source="Archived qext plus self-consistent group scattering",
                  directional_denominator="sum over six faces of abs(outgoing)+abs(incoming) in the same layer and ordinate",
                  compatible_original_wall_found=compatible, comparison_fractional_tolerance=match_tolerance,
                  internal_interface_tallies_performed=False,
                  modes=reports)
    with NamedTemporaryFile(mode="w",dir=OUT,delete=False) as stage:
        json.dump(report,stage,indent=2,allow_nan=False)
        stage.write("\n")
    Path(stage.name).replace(OUT/"self_consistent_wall.json")


if __name__=="__main__":
    main()
