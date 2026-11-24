"""Read the original AAA histories to compare production and net axial outflow by end layer."""

import csv
import json
from pathlib import Path
from xml.etree import ElementTree

import h5py
import numpy as np

from aaa_white_spectrum_shares import ART, BASELINE, CE
from aaa_live_white_observables import CORRECTED, reference
from aaa_white_return_binding import ARCHIVE, read_group
from qualified_snapshot_ingestion import list_handles
from reference_statistics import bootstrap_block_means, contiguous_blocks, digest, incremental_batches
from snapshot_control_preflight import _open_xsm


OUT = ART / "aaa-end-share-attribution-20261119"
OBS = BASELINE / "observation"
N = 2000
TRIANGLE = np.triu_indices(3)
METRICS = ("left_current_plus_z", "right_current_plus_z", "axial_net_outflow", "production_over_k",
           "inferred_balance_remainder")


def read_batches(stored, rules):
    contract = json.loads((CE / "reference_contract.json").read_text())
    side = contract["boundary"]
    geom = ElementTree.parse(CE / "geometry.xml")
    walls = [int(f.get("id")) for f in geom.findall("surface") if f.get("boundary") == "white"]
    ends = [int(f.get("id")) for f in geom.findall("surface") if f.get("boundary") == "vacuum"]
    if (walls != list(range(8, 14)) or ends != [14, 26] or side["albedo"] != 1 or
            side["boundary_type"] != "white" or not all(p["positive_normal"] == "+z" for p in contract["plane_bins"])):
        raise ValueError("Unexpected sides, ends or current orientation")
    ids = stored["statepoint_identities"]
    if len(ids) != N or rules["active_batches"] != N or rules["generations_per_batch"] != 10:
        raise ValueError("Expected the original 2,000 active batches")
    by_layer = [row["region_tally_bins"] for row in contract["layer_bins"]]
    layer, integrated_flux, current, partial, k_estimates, counts = [], [], [], [], [], []
    for index, identity in enumerate(ids, 1):
        path = CE / Path(identity["path"]).name
        if digest(path) != identity["sha256"]:
            raise ValueError(f"Original CE statepoint changed: {path.name}")
        with h5py.File(path, "r") as h:
            counts.append(int(h["n_realizations"][()]))
            if int(h["current_batch"][()]) != index + rules["inactive_batches"]:
                raise ValueError("Wrong active history order")
            if index == 1:
                for tally_id, scores in ((1, [b"flux", b"nu-fission"]), (2, [b"flux", b"nu-fission"]),
                                         (3, [b"current"]), (4, [b"current"])):
                    if list(h[f"tallies/tally {tally_id}/score_bins"][()]) != scores:
                        raise ValueError("Unexpected tally score")
                for fid, expected in ((1, [p["cell_id"] for p in contract["region_layer_bins"]]),
                                      (2, [p["cell_id"] for p in contract["layer_bins"]]),
                                      (3, [p["surface_id"] for p in contract["plane_bins"]]),
                                      (4, [0.0, np.pi / 2, np.pi])):
                    np.testing.assert_array_equal(h[f"tallies/filters/filter {fid}/bins"][()], expected)
            rates = h["tallies/tally 2/results"][:, :, 0]
            fine = h["tallies/tally 1/results"][:, :, 0]
            np.testing.assert_allclose(fine[by_layer].sum(axis=1), rates, rtol=1e-9)
            layer.append(rates[:, 1])
            integrated_flux.append(rates[:, 0])
            current.append(h["tallies/tally 3/results"][:, 0, 0])
            partial.append(h["tallies/tally 4/results"][:, 0, 0].reshape(13, 2))
            k_estimates.append(h["global_tallies"][:3, 1])
            if index == N:
                second = np.diag(h["global_tallies"][:3, 2])
                for i, j, name in ((0, 1, "k_col_abs"), (0, 2, "k_col_tra"), (1, 2, "k_abs_tra")):
                    second[i, j] = second[j, i] = h[name][()]
                official_k = h["k_combined"][0]
    layer, current, partial, k_estimates = (incremental_batches(array, counts)
                                            for array in (layer, current, partial, k_estimates))
    if np.any(partial[:, :, 0] < 0) or np.any(partial[:, :, 1] > 0) or np.any(partial[:, 0, 0]) or np.any(partial[:, -1, 1]):
        raise ValueError("Directional partials have an inconsistent sign or nonzero vacuum inflow")
    err = abs(partial.sum(axis=2) - current)
    relative_partial = float(np.max(err / np.maximum(abs(partial).sum(axis=2), 1e-30)))
    if relative_partial > rules["independent_tally_relative_tolerance"] or np.min(layer) <= 0:
        raise ValueError("Per-batch partial current or layer production failed")
    np.testing.assert_allclose(k_estimates.T @ k_estimates, second, rtol=5e-13)
    second_batches = k_estimates[:, TRIANGLE[0]] * k_estimates[:, TRIANGLE[1]]
    data = np.column_stack((layer, current, k_estimates, second_batches, incremental_batches(integrated_flux, counts)))
    return data, float(official_k), relative_partial


def combined_estimator(mean):
    """Inverse covariance weighting of the three jointly sampled OpenMC k estimates."""
    first = mean[..., 25:28]
    second = np.empty((*first.shape[:-1], 3, 3))
    second[..., TRIANGLE[0], TRIANGLE[1]] = mean[..., 28:34]
    second[..., TRIANGLE[1], TRIANGLE[0]] = mean[..., 28:34]
    covariance = second - first[..., None] * first[..., None, :]
    if np.any(np.linalg.eigvalsh(covariance) <= 0):
        raise ValueError("Singular covariance for the combined k estimator")
    weights = np.linalg.solve(covariance, np.ones_like(first)[..., None])[..., 0]
    return np.sum(first * weights, axis=-1) / np.sum(weights, axis=-1)


def observables(production, current, k):
    f = production / np.asarray(k)[..., None]
    outflow = np.diff(current, axis=-1)
    np.testing.assert_allclose(outflow.sum(axis=-1), current[..., -1] - current[..., 0], atol=1e-14)
    return np.stack((current[..., :-1], current[..., 1:], outflow, f, f - outflow), axis=-1)


def ce_observations(mean):
    denominator = mean[..., :12].sum(axis=-1, keepdims=True)
    return observables(mean[..., :12] / denominator, mean[..., 12:25] / denominator, combined_estimator(mean))


def material_removal(model):
    """Two independent sums over the actual P0 transfer records at the converged flux."""
    k, fisour, published, _, mat, _, volume, _ = reference()
    factor = k / (fisour * published)
    def layers(field):
        return (field * volume * factor).sum(axis=0).reshape(12, 4).sum(axis=1)

    ng, nm = 370, 24
    phi = np.empty((ng, 8, 48))
    ntot = np.empty((ng, nm))
    self_raw = np.zeros_like(ntot)
    self_actual = np.empty_like(ntot)
    total_actual = np.empty_like(ntot)
    sigs = np.empty_like(ntot)
    sigw = np.empty_like(ntot)
    col = np.zeros_like(ntot)
    production = np.zeros((32, 8, 48))
    chi_sum = np.zeros((32, nm))
    off_by_destination = np.zeros((8, 48))
    saved_ext = np.zeros_like(off_by_destination)
    angular_quadrature_shift = np.zeros_like(saved_ext)
    macro = CORRECTED / "macro.xsm"
    if digest(macro) != digest(ARCHIVE / "initial_axial_macrolib.xsm"):
        raise ValueError("Published and group-call macrolibs differ")
    for g in range(ng):
        f = read_group(g + 1).field
        np.testing.assert_array_equal(f["mat"].T - 1, mat)
        moments = f["flux"][0].transpose(0, 2, 1)
        phi[g] = moments[0]
        saved_ext += f["qext"][0, 0].T
        sensitivity = f["dn"][0] @ f["mn"]
        if g == 0:
            alpha = sensitivity
        np.testing.assert_array_equal(sensitivity, alpha)
        self_source = f["sgas"][mat + 1].transpose(2, 0, 1) * moments
        source = f["qext"][0].transpose(0, 2, 1) + self_source
        angular_quadrature_shift += np.einsum("l,lrz->rz", alpha - [1.0, 0.0, 0.0], source)
        self_actual[g] = f["sgas"][1:, 0]
        total_actual[g] = f["total"][1:]
    with _open_xsm(macro) as m:
        for g, h in enumerate(list_handles(m, m.root, "GROUP", ng)):
            row = m.directory(h[0])
            def record(name, dtype, count=nm):
                return np.frombuffer(m.record(row, name, count, 1 if dtype == "<i4" else 2), dtype)

            ntot[g] = record("NTOT0", "<f4")
            sigw[g] = record("SIGW00", "<f4")
            sigs[g] = record("SIGS00", "<f4")
            tranc = record("TRANC", "<f4")
            np.testing.assert_array_equal(total_actual[g], ntot[g].astype("<f4") - tranc)
            nus = record("NUSIGF", "<f4", 32 * nm).reshape(32, nm)
            chi = record("CHI", "<f4", 32 * nm).reshape(32, nm)
            production += nus[:, mat] * phi[g]
            chi_sum += chi
            lengths = record("NJJS00", "<i4")
            first = record("IJJS00", "<i4") - 1
            offset = record("IPOS00", "<i4") - 1
            scatter = record("SCAT00", "<f4", row["SCAT00"][1]).astype(float)
            used = np.zeros(scatter.size, dtype=int)
            for mix in range(nm):
                step = np.arange(lengths[mix])
                src, pos = first[mix] - step, offset[mix] + step
                if (lengths[mix] < 0 or np.any(src < 0) or np.any(src >= ng) or
                        np.any(pos < 0) or np.any(pos >= len(scatter))):
                    raise ValueError("Invalid compressed transfer span")
                col[src, mix] += scatter[pos]
                used[pos] += 1
                self_raw[g, mix] = scatter[pos[src == g]].sum()
                cells = mat == mix
                off = src != g
                off_by_destination[cells] += scatter[pos[off]] @ phi[src[off]][:, cells]
            np.testing.assert_array_equal(used, 1)
    def integrate(coeff):
        return np.sum(coeff[:, mat] * phi, axis=0)

    off = integrate(col - self_raw)
    np.testing.assert_allclose(off, off_by_destination, rtol=3e-13)
    raw = layers(integrate(ntot - col))
    actual = layers(integrate(total_actual - self_actual - col + self_raw))
    fission = np.sum(production * chi_sum[:, mat], axis=0) / k
    birth = layers(fission)

    archived = ART / "axial-material-AAA-saved-full370-after-latest-full50-20261014-v3/retained_science_result"
    audit = json.loads((archived / "RESULT.json").read_text())
    norm = audit["actual_publication_header"]["normalization_factor"]
    np.testing.assert_equal(norm, k / fisour)
    comparisons = {}
    archived_off_group = {}
    for name, native in (("raw_offgroup_source", off_by_destination), ("all32_fission_source", fission),
                         ("saved_terminal_source", saved_ext)):
        meta = audit["array_layout"][name]
        path = archived / meta["path"]
        if digest(path) != meta["sha256"]:
            raise ValueError("Archived verification array changed")
        original = np.memmap(path, dtype=meta["dtype"], mode="r", shape=tuple(meta["shape"]))
        if original.ndim == 4:
            original = original[:, 0]
        saved = original.sum(axis=0)
        if name == "raw_offgroup_source" and not np.any(original):
            archived_off_group = dict(archived_peak=0.0, fresh_peak=float(np.max(abs(native * norm))),
                                      status="All archived entries are zero; excluded from independent calibration. The historical producer wrote into a temporary ravel of a non-contiguous 2-D view.")
            continue
        comparisons[name] = float(np.max(abs(native * norm - saved)) / np.max(abs(saved)))
        if comparisons[name] > 3e-12:
            raise ValueError("Independent saved 370-group source disagrees")
    np.testing.assert_allclose(layers(production.sum(axis=0)) / k, model[:, 3], rtol=2e-13)
    phase = layers(saved_ext - off - fission)
    angular = layers(angular_quadrature_shift)
    residual = model[:, -1] - actual
    classified = dict(raw_macrolib_removal=raw, corrected_native_removal=actual,
                      raw_minus_corrected=raw - actual,
                      share_over_k_minus_chi_emission=model[:, 3] - birth,
                      saved_ext_minus_final_off_and_fission=phase,
                      native_angular_source_minus_ideal_p0=angular,
                      inferred_remainder_minus_corrected_removal=residual,
                      saved_native_drive_minus_collisions_and_axial_outflow=residual + (birth - model[:, 3]) + phase + angular)
    return dict(native_angular_projection=alpha.tolist(), coarse_layers={key: value.tolist() for key, value in classified.items()},
                independent_saved_source_peak_relative=comparisons,
                historical_scatter_source_check=archived_off_group,
                global_sums={key: float(value.sum()) for key, value in classified.items()},
                macro_sha256=digest(macro), raw_column_minus_SIGS00_max=float(np.max(abs(col - sigs))),
                raw_diagonal_minus_SIGW00_max=float(np.max(abs(self_raw - sigw))),
                corrected_minus_raw_net_xs_max=float(np.max(abs(total_actual - self_actual - ntot + self_raw))),
                method="Raw removal uses NTOT0 - column-summed P0 SCAT00. Native removal uses captured DRAGON-TXSC and in-group SGAS0, plus the same raw off-diagonal columns. Source normalization and geometry are the corrected baseline's. A signed operator removal is not an event absorption tally.",
                angular_scope="Projection of P0/P1/P2 into the scalar balance is measured from the captured quadrature and sources. No six transverse or mixed 3-D moments are inferred.",
                last_row="The final balance includes captured source phase, chi spectrum sum and axial quadrature. It still contains radial and projection terms omitted from this scalar material audit.")


def main():
    stored = json.loads((BASELINE / "AAA/statistics.json").read_text())
    rules = json.loads((BASELINE / "statistical_rules.json").read_text())
    if not stored["reference_statistics_adequate"]:
        raise ValueError("Historical qualification input changed")
    batch, official_k, agreement = read_batches(stored, rules)
    mean = batch.mean(axis=0)
    np.testing.assert_allclose(combined_estimator(mean), official_k, rtol=1e-12)
    np.testing.assert_allclose(official_k, stored["k"]["reference"], rtol=1e-14)
    np.testing.assert_allclose(mean[12:25] / mean[:12].sum(), stored["currents"]["net_plus_z_per_nufission"], rtol=1e-13)
    np.testing.assert_allclose(mean[:12] / mean[:12].sum(),
                               np.array(stored["reference_nufission_fraction"]).reshape(8, 12).sum(axis=0), rtol=2e-13)
    ce = ce_observations(mean)
    with (OBS / "observables.regions.csv").open() as stream:
        production = np.zeros((8, 12))
        spot_flux = np.zeros((8, 12))
        for row in csv.DictReader(stream):
            production[int(row["radial_region"]) - 1, int(row["axial_cell"]) - 1] = float(row["nufission_fraction"])
            spot_flux[int(row["radial_region"]) - 1, int(row["axial_cell"]) - 1] = float(row["flux_per_global_nufission"])
    with (OBS / "observables.faces.csv").open() as stream:
        current = np.full((8, 13), np.nan)
        for row in csv.DictReader(stream):
            current[int(row["radial_region"]) - 1, int(row["face"])] = float(row["current_per_global_nufission"])
    np.testing.assert_allclose(production.sum(), 1.0, atol=1e-14)
    model = observables(production.sum(axis=0), current.sum(axis=0), stored["k"]["production"])
    material = material_removal(model)
    removal = np.array(material["coarse_layers"]["corrected_native_removal"])
    spot_flux = spot_flux.sum(axis=0)
    def removal_factors(draw, ce_obs):
        ce_flux = draw[..., 34:46] / draw[..., :12].sum(axis=-1, keepdims=True)
        eff_ce = ce_obs[..., 4] / ce_flux
        eff_spot = removal / spot_flux
        flux_term = (spot_flux - ce_flux) * eff_ce
        xs_term = spot_flux * (eff_spot - eff_ce)
        np.testing.assert_allclose(flux_term + xs_term, removal - ce_obs[..., 4], atol=2e-16)
        return dict(relative_flux_excess_percent=100 * (spot_flux / ce_flux - 1),
                    relative_effective_removal_excess_percent=100 * (eff_spot / eff_ce - 1),
                    flux_shape_term=flux_term, effective_removal_term=xs_term)

    point_factors = removal_factors(mean, ce)
    factors = {e: {key: dict(value=float(arr[i]), intervals={}) for key, arr in point_factors.items()}
               for e, i in (("lower", 0), ("upper", -1))}
    rows = {}
    for e, i in (("lower", 0), ("upper", -1)):
        rows[e] = {key: dict(spot=float(model[i, m]), ce=float(ce[i, m]), spot_minus_ce=float(model[i, m] - ce[i, m]),
                             spot_minus_ce_intervals={}) for m, key in enumerate(METRICS)}
    for block in rules["block_lengths"]:
        draws, _ = bootstrap_block_means(contiguous_blocks(batch, block), rules["bootstrap_replicates"],
                                         rules["bootstrap_seed"] + block)
        ce_draws = ce_observations(draws)
        lo, hi = np.quantile(model - ce_draws, [0.05, 0.95], axis=0, method=rules["quantile_method"])
        for e, i in (("lower", 0), ("upper", -1)):
            for m, key in enumerate(METRICS):
                rows[e][key]["spot_minus_ce_intervals"][str(block)] = [float(lo[i, m]), float(hi[i, m])]
        for key, values in removal_factors(draws, ce_draws).items():
            lo, hi = np.quantile(values, [0.05, 0.95], axis=0, method=rules["quantile_method"])
            for e, i in (("lower", 0), ("upper", -1)):
                factors[e][key]["intervals"][str(block)] = [float(lo[i]), float(hi[i])]
    report = dict(ends=rows, layers=12, layer_width_cm=12.5, batches=N, replicates=rules["bootstrap_replicates"],
                  relative_batch_net_partial_current_difference=agreement, reference_k=official_k,
                  reproduced_combined_k=float(combined_estimator(mean)), spot_k=stored["k"]["production"],
                  k_uncertainty="Recompute k from the three correlated OpenMC estimators and their six second moments in every paired resample.",
                  denominator="Each method's total integrated nu-fission. All 13 plane normals point +z. Outflow is Jright-Jleft; six external white faces have albedo one.",
                  remainder="Layer nu-fission share / k minus net axial outflow. This inferred balance may include both reaction terms and any SPOT closure defect. No separate absorption, multiplication or group contribution is measured.",
                  input_sha256={p.name: digest(p) for p in (OBS / "observables.regions.csv", OBS / "observables.faces.csv",
                                                            BASELINE / "AAA/statistics.json", BASELINE / "statistical_rules.json",
                                                            CE / "geometry.xml", CE / "reference_contract.json")})
    report["spot_material_operator"] = material
    report["whole_layer_removal_factors"] = factors
    report["whole_layer_removal_factor_definition"] = "For normalized layer-integrated flux H and effective removal u, Mspot-QeffCE = (Hspot-Hce)*uce + Hspot*(uspot-uce). SPOT M is reconstructed from total and signed scatter production. CE uses its inferred remainder. Effective u includes spatial composition and spectral weighting."
    OUT.mkdir(exist_ok=True)
    (OUT / "layer_balance.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

# ---------------------------------------------------------------------------
# RECONSTRUCTED SOURCE. The original aaa_end_share_layer_balance.py was untracked and was deleted
# in the 2026-11-24 cleanup of validation/axial_material/. It was rebuilt
# on 2026-11-25 by hand from __pycache__/aaa_end_share_layer_balance.cpython-312.pyc
# (dated 2026-11-23). Compiling it with CPython 3.12 reproduces that file's
# bytecode, constants, names, exception tables and line-number tables exactly.
# Original comments and the layout inside multi-line expressions could not be
# recovered; former comment-only lines are left blank.
