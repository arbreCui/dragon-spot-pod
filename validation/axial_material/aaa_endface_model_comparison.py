"""Compare the saved AAA endpoint moments across the two SPOT operators, MG and CE."""

import json

import numpy as np

from aaa_ce_endface_result import read_history
from aaa_end_layer_shape import CE, CORRECTED
from aaa_full_radial_observables import serialise
from aaa_shared_current_field import NR, NZ, SETUP, SPOT, digest, export, read_native_field, recover, track_data
from aaa_shared_current_planes import CURRENT, FISSION, read_mg_history
from aaa_shared_mg_results import MG_SEED, RUN
from aaa_shared_momentum_compare import J, K, NU
from aaa_shared_momentum_report import write_atomically
from aaa_shared_wall_endfaces import ENDS, FINAL
from aaa_white_spectrum_shares import BASELINE
from reference_statistics import bootstrap_block_means, contiguous_blocks


def spot_faces(directory, record, grid):
    path = directory / "closed_axial.xsm"
    if digest(path) != record["axial_sha256"] or digest(directory / "convergence.json") != record["receipt_sha256"]:
        raise ValueError("Archived field differs from the validated CE comparison")
    key, mu, weights, polys, area, _, _, _ = grid
    raw, _ = read_native_field(path)
    _, faces = recover(raw, key, weights, polys)
    p0, p1, p2 = np.einsum("glrz,r->lz", faces, area)[:, [0, -1]] / record["global_nufission"]
    current = p1 * [-1, 1]
    second = (p0 + 2*p2)/3
    lower = raw[:, -NR*len(mu):].reshape(-1, NR, len(mu))
    per_direction = np.einsum("grn,r,n->n", lower, area, weights) / record["global_nufission"]
    np.testing.assert_array_equal(per_direction[mu > 0], 0.)
    np.testing.assert_allclose([per_direction.sum(), per_direction @ -mu], [p0[0], current[0]], rtol=2e-13)
    # PL is stored as REAL32. Check its second moment against the direct SN32 trace.
    np.testing.assert_allclose(per_direction @ (mu**2), second[0], rtol=1e-7)
    outgoing = np.flatnonzero(mu < 0)
    ordered = outgoing[np.argsort(abs(mu[outgoing]))]
    return dict(phi=p0, j=current, m=current/p0, k=second, k_over_j=second/current,
                lower_abs_mu=abs(mu[ordered]), lower_scalar_by_ordinate=per_direction[ordered])


def current_budget(ce_row, mg_row, s25, s42):
    ce = ce_row[..., 1:3] / ce_row[..., :1]
    mg = mg_row[..., 1:3] / mg_row[..., :1]
    to_pp = 100/ce
    model, initial, wall = (mg-ce)*to_pp, (s25-mg)*to_pp, (s42-s25)*to_pp
    net = (s42-ce)*to_pp
    np.testing.assert_allclose(model+initial+wall, net, atol=5e-13, rtol=0)
    return dict(mg_minus_ce_pp=model, map025_minus_mg_pp=initial, map042_minus_map025_pp=wall,
                map042_minus_mg_pp=(s42-mg)*to_pp, map042_minus_ce_percent=net,
                map042_vs_mg_percent=100*(s42/mg-1))


def crossing_direction(row, s25, s42):
    # All three scores in this ratio/bound must come from the same 400 histories.
    j = row[..., 1:3] / row[..., :1]
    k = row[..., 3:5] / row[..., :1]
    c = k/j
    if np.any((c <= 0) | (c > 1)):
        raise ValueError("Crossing-weighted mean cosine outside its physical range")
    return dict(mg_k_over_j=c, mg_phi_lower_bound=j/c,
                map025_vs_mg_k_over_j_percent=100*(s25/c-1),
                map042_vs_mg_k_over_j_percent=100*(s42/c-1))


def draw(rows, length, seed):
    return bootstrap_block_means(contiguous_blocks(rows, length), 4000, seed)[0]


def main():
    trace_result = FINAL / "endface_ce.json"
    trace = json.loads(trace_result.read_text())
    track = SETUP / "initial_axial_track.xsm"
    if digest(track) != trace["track_sha256"]:
        raise ValueError("Axial quadrature changed")
    grid = track_data(track)
    s25, s42 = [spot_faces(d, r, grid) for d, r in zip((SPOT, FINAL), trace["fields"], strict=True)]
    old_phi = np.array([trace["faces"][end]["map012_outgoing_scalar"] for end in ENDS])
    original_faces, = export(CORRECTED/"observables.faces.csv", "face", 0, NZ+1, ["current_per_global_nufission"])
    old_j = original_faces.sum(axis=0)[[0,-1]] * [-1,1]
    s12 = dict(phi=old_phi, j=old_j, m=old_j/old_phi)
    ce_rows = read_history(CE)[:, :5]
    ce_mean = ce_rows.mean(axis=0)
    ce_j, ce_phi = ce_mean[1:3]/ce_mean[0], ce_mean[3:5]/ce_mean[0]
    np.testing.assert_allclose(ce_phi, [trace["faces"][end]["ce"]["outgoing_scalar"] for end in ENDS], rtol=1e-12)
    np.testing.assert_allclose(s42["phi"], [trace["faces"][end]["spot"]["outgoing_scalar"] for end in ENDS], rtol=1e-12)
    ce = dict(phi=ce_phi, j=ce_j, m=ce_j/ce_phi)
    rules = json.loads((BASELINE/"statistical_rules.json").read_text())
    data, _ = read_mg_history(rules)
    mg_rows = np.column_stack((data[:, FISSION].sum(axis=1), data[:, CURRENT][:, [0,-1]] * [-1,1]))

    batches = RUN / "momentum_run/batches.tsv"
    verified = json.loads((batches.parent/"verification.json").read_text())
    if digest(batches) != verified["sha256"][batches.name] or verified["active_batches"] != 400:
        raise ValueError("Unexpected supplementary momentum history")
    raw = np.loadtxt(batches)
    np.testing.assert_array_equal(raw[:, 0], np.arange(101,501))
    h = raw[:, 1:]
    moments = np.column_stack((h[:, NU], h[:, J][:, [0,-1]] * [-1,1], h[:, K][:, [0,-1]]))
    np.testing.assert_allclose(moments[:, :3], mg_rows[:400], rtol=1e-8, atol=2e-11)
    comparison = current_budget(ce_mean, mg_rows.mean(axis=0), s25["j"], s42["j"])
    angular = crossing_direction(moments.mean(axis=0), s25["k_over_j"], s42["k_over_j"])
    intervals = {}
    for length in (5, 10):
        seed = 310037 + length
        ce_draw = draw(ce_rows, length, seed)
        mg_draw = draw(mg_rows, length, np.random.SeedSequence([seed, MG_SEED]))
        current_draws = current_budget(ce_draw, mg_draw, s25["j"], s42["j"])
        moment_draws = crossing_direction(draw(moments, length, seed), s25["k_over_j"], s42["k_over_j"])
        intervals[length] = {name:np.quantile(x, [.05,.95], axis=0, method="higher")
                             for name, x in {**current_draws, **moment_draws}.items()}
    changes = {key:dict(map025_minus_map012_pp=100*(s25[key]-s12[key])/ce[key],
                        map042_minus_map025_pp=100*(s42[key]-s25[key])/ce[key],
                        map042_vs_map025_percent=100*(s42[key]/s25[key]-1))
               for key in ("phi", "j", "m")}
    np.testing.assert_array_equal(s25["lower_abs_mu"], s42["lower_abs_mu"])
    result = dict(ends=list(ENDS), ce=ce, mg_j_2000=mg_rows[:,1:].sum(axis=0)/mg_rows[:,0].sum(),
                  map012=s12, map025=s25, map042=s42, spot_changes=changes,
                  current_budget=comparison, crossing_current_direction_400=angular, intervals=intervals,
                  lower_directional_change_percent=100*(s42["lower_scalar_by_ordinate"]/s25["lower_scalar_by_ordinate"]-1),
                  units="Currents, scalar fluxes and second moments are per global nu-fission. "
                        "Current-budget pp use the corresponding CE end current as denominator.",
                  sources_sha256=dict(previous_endface_score=digest(trace_result), momentum_batches=digest(batches),
                                      ce_end_statepoint=digest(CE/"statepoint.2100.h5"),
                                      mg_end_statepoint=digest(RUN/"openmc/statepoint.2100.h5")),
                  sampling="2000 active CE and MG batches resampled independently, both ends and production "
                           "paired within each history. K/J uses only the 400 matched MG batches. "
                           "90% marginal intervals [q05,q95] for each end, 4000 draws per block length.")
    write_atomically(FINAL/"endface_model_comparison.json", json.dumps(serialise(result), indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
