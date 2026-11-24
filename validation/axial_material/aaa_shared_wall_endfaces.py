"""Score the saved AAA wall reconstruction against the two vacuum-face CE tallies."""

import json

import numpy as np

from aaa_ce_endface_result import log_terms, read_history, symmetric_percentage_points
from aaa_end_layer_shape import CE, CORRECTED, corrected, spot_observables
from aaa_shared_current_field import (
    BASELINE, NL, NR, NZ, SETUP, SPOT, digest, export, fission_data, read_native_field,
    recover, track_data,
)
from aaa_shared_momentum_report import write_atomically
from reference_statistics import bootstrap_block_means, contiguous_blocks


FINAL = SPOT.parent / "wall_native/coupled"
ENDS = ("bottom", "top")
COLUMNS = ("strength_bias_percent", "mean_abs_mu_bias_percent", "strength_current_pp",
           "direction_current_pp", "total_current_bias_percent")


def saved_endfaces(directory, epoch, comparison, grid):
    receipt_path = directory / "convergence.json"
    receipt = json.loads(receipt_path.read_text())
    fixed = json.loads(comparison.read_text())["spot_fixed_point"]
    if fixed != dict(epoch=epoch, classification="VALID_MET", receipt_sha256=digest(receipt_path)):
        raise ValueError("Unexpected coupled field or convergence receipt")
    if not receipt["converged"] or receipt["terminal_epoch"] != epoch:
        raise ValueError("Field is not the requested terminal map")
    axial = directory / "closed_axial.xsm"
    macro = directory / "initial_axial_macrolib.xsm"
    if (digest(axial) != receipt["terminal_sha256"][axial.name]
            or digest(macro) != receipt["shared_axial_macro"]):
        raise ValueError("Saved field or normalization library changed")
    for name in ("observables.faces.csv", "observables.regions.csv"):
        if digest(directory / name) != receipt["output_sha256"][name]:
            raise ValueError(f"Changed terminal export: {name}")

    key, _, weights, polys, area, volume, mat, _ = grid
    raw, _ = read_native_field(axial)
    cells, faces = recover(raw, key, weights, polys)
    fission = fission_data(macro, mat, volume * cells[:, 0])
    norm = fission.sum()
    np.testing.assert_allclose(fission, export(directory / "observables.regions.csv",
                               "axial_cell", 1, NZ, ["integrated_nufission"])[0], rtol=1e-13)
    first = NL * NR * NZ
    slots = raw[:, first:first + NR * (NZ+1)].reshape(-1, NR, NZ+1)
    diff = np.abs(faces[:, 1] - slots)
    rel = (diff / np.abs(slots).max(axis=-1, keepdims=True)).max()
    if not np.isfinite(rel) or rel > 3e-12:
        raise ValueError("Recovered P1 differs from the saved group/region face currents")
    net = (area[:, None] * faces[:, 1]).sum(axis=0) / norm
    exported, = export(directory / "observables.faces.csv", "face", 0, NZ+1,
                       ["current_per_global_nufission"])
    np.testing.assert_allclose(net, exported, rtol=0, atol=1e-15)
    # Vacuum inflow is zero. On each end P0 is the outgoing scalar, and
    # outward-normal P1 is the outgoing current, including at the upper end.
    end_scalar = faces[:, 0, :, [0, NZ]]
    end_current = faces[:, 1, :, [0, NZ]] * np.array([-1, 1])[:, None, None]
    if np.any(end_current <= 0) or np.any(end_current > end_scalar):
        raise ValueError("Unphysical outgoing group/region endpoint moments")
    phi = (end_scalar * area).sum(axis=(1, 2)) / norm
    current = (end_current * area).sum(axis=(1, 2)) / norm
    return phi, current, dict(epoch=epoch, receipt_sha256=fixed["receipt_sha256"],
                              axial_sha256=digest(axial), global_nufission=norm,
                              native_current_comparisons=slots.size,
                              max_group_region_peak_relative_current_difference=rel,
                              max_normalized_regional_current_export_difference=abs(net-exported).max())


def metrics(totals, current, phi):
    logs = log_terms(totals, current, phi)
    points = symmetric_percentage_points(logs)
    direct_current_bias = 100 * (current * totals[..., :1] / totals[..., 1:3] - 1)
    np.testing.assert_allclose(points[..., :2].sum(axis=-1), direct_current_bias, rtol=0, atol=3e-13)
    return np.concatenate((100*np.expm1(logs[..., :2]), points), axis=-1)


def score():
    track = SETUP / "initial_axial_track.xsm"
    if digest(track) != json.loads((BASELINE / "result.json").read_text())["sha256"][track.name]:
        raise ValueError("Unexpected track or angular quadrature")
    grid = track_data(track)
    old_phi = spot_observables(corrected, CORRECTED)[:, 1]
    seed_phi, _, seed_check = saved_endfaces(SPOT, 25, SPOT.parent / "comparison.json", grid)
    phi, current, final_check = saved_endfaces(FINAL, 42, FINAL / "comparison.json", grid)
    if json.loads((FINAL / "convergence.json").read_text())["native_restart"]["seed_record_sha256"] != seed_check["receipt_sha256"]:
        raise ValueError("Wall continuation did not start at the scored map025")

    if json.loads((CE / "native_exit.json").read_text())["returncode"] != 0:
        raise ValueError("End-face CE run did not exit normally")
    batches = read_history(CE)
    total = batches.sum(axis=0)
    ce_j, ce_phi = total[1:3]/total[0], total[3:5]/total[0]
    archive = json.loads((CE / "endface_result.json").read_text())["faces"]
    values = metrics(total, current, phi)
    faces = {}
    for i, end in enumerate(ENDS):
        np.testing.assert_allclose([ce_j[i], ce_phi[i]], [archive[end]["current"], archive[end]["surface_flux"]],
                                   atol=0, rtol=5e-13)
        faces[end] = dict(
            ce=dict(outward_current=ce_j[i], outgoing_scalar=ce_phi[i], mean_abs_mu=ce_j[i]/ce_phi[i],
                    fraction_of_scored_flux_in_abs_mu_below_1e_3=total[11+i]/total[3+i],
                    observed_core_empty=bool(total[5+i] == 0 and total[7+i] == 0)),
            spot=dict(outward_current=current[i], outgoing_scalar=phi[i], mean_abs_mu=current[i]/phi[i]),
            map012_outgoing_scalar=old_phi[i], map012_strength_bias_percent=100*(old_phi[i]/ce_phi[i]-1),
            map025_outgoing_scalar=seed_phi[i], map025_strength_bias_percent=100*(seed_phi[i]/ce_phi[i]-1),
            map042=dict(zip(COLUMNS, values[i], strict=True)), intervals={},
        )
    for length in (5, 10):
        samples, _ = bootstrap_block_means(contiguous_blocks(batches, length), 4000, 310037 + length)
        bounds = np.quantile(metrics(samples, current, phi), [.05, .95], axis=0, method="higher")
        for i, end in enumerate(ENDS):
            faces[end]["intervals"][length] = dict(zip(COLUMNS, bounds[:, i].T.tolist(), strict=True))
    return dict(faces=faces, fields=[seed_check, final_check], track_sha256=digest(track),
                ce_active_batches=len(batches), ce_final_statepoint_sha256=digest(CE / "statepoint.2100.h5"),
                ce_tally_sha256=digest(CE / "tallies.xml"),
                units="Area integrals divided by each method's global nu-fission production.",
                intervals="Paired CE 5th and 95th percentiles (higher), 4000 contiguous-block draws "
                          "per block length, seed 310037 + length; SPOT field held fixed.")


if __name__ == "__main__":
    write_atomically(FINAL / "endface_ce.json", json.dumps(score(), indent=2, allow_nan=False) + "\n")
