"""Compare saved signed AAA plane currents and layer fluxes, without transport."""

import json

import h5py
import numpy as np

from aaa_end_share_layer_balance import TRIANGLE, combined_estimator
from aaa_shared_mg_results import MG_SEED, RUN
from aaa_white_spectrum_shares import BASELINE
from reference_statistics import bootstrap_block_means, contiguous_blocks, digest, incremental_batches


OUT = RUN / "current_audit"
WIDTH = 12.5
# The first 34 columns follow the original combined-estimator routine's layout.
FISSION = slice(0, 12)
CURRENT = slice(12, 25)
FLUX = slice(34, 46)
POSITIVE = slice(46, 59)
NEGATIVE = slice(59, 72)


def read_mg_history(rules):
    work = RUN / "openmc"
    score = json.loads((RUN / "comparison.json").read_text())
    files = sorted(work.glob("statepoint.*.h5"), key=lambda p: int(p.name.split(".")[1]))
    if len(files) != rules["active_batches"] or digest(files[-1]) != score["final_mg_statepoint_sha256"]:
        raise ValueError("The scored OpenMC reference is incomplete or changed")
    cumulative = []
    counts = []
    for n, path in enumerate(files, 1):
        with h5py.File(path) as h:
            if (int(h["current_batch"][()]) != n + rules["inactive_batches"]
                    or int(h["seed"][()]) != MG_SEED or h["energy_mode"][()] != b"multi-group"):
                raise ValueError(f"Unexpected history identity in {path}")
            counts.append(int(h["n_realizations"][()]))
            tallies = h["tallies"]
            if n in (1, len(files)):
                np.testing.assert_array_equal(tallies["filters/filter 3/bins"][:], np.arange(14, 27))
                np.testing.assert_array_equal(tallies["filters/filter 4/bins"][:], [0, np.pi/2, np.pi])
                np.testing.assert_array_equal(tallies["tally 2/score_bins"][:], [b"flux", b"nu-fission"])
                for index in (3, 4):
                    np.testing.assert_array_equal(tallies[f"tally {index}/score_bins"][:], [b"current"])
            rates = tallies["tally 2/results"][:, :, 0]
            fine = tallies["tally 1/results"][:, :, 0].reshape(12, 8, 2)
            np.testing.assert_allclose(rates, fine.sum(axis=1), rtol=1e-9)
            net = tallies["tally 3/results"][:, 0, 0]
            plus, minus = tallies["tally 4/results"][:, 0, 0].reshape(13, 2).T
            global_tallies = h["global_tallies"][:]
            cumulative.append(np.r_[rates[:, 1], net, global_tallies[:3, 1],
                                    rates[:, 0], plus, minus, global_tallies[3, 1]])
            if n == len(files):
                native_k, sigma = h["k_combined"][()]
    raw = incremental_batches(cumulative, counts)
    batch_k = raw[:, 25:28]
    products = batch_k[:, TRIANGLE[0]] * batch_k[:, TRIANGLE[1]]
    data = np.column_stack((raw[:, :28], products, raw[:, 28:]))
    net, plus, minus = data[:, CURRENT], data[:, POSITIVE], data[:, NEGATIVE]
    np.testing.assert_allclose(net, plus+minus, atol=2e-9, rtol=1e-8)
    np.testing.assert_array_equal(plus[:, 0], 0)
    np.testing.assert_array_equal(minus[:, -1], 0)
    if plus.min() < 0 or minus.max() > 0:
        raise ValueError("Incorrect orientation of the two OpenMC half-range tallies")
    np.testing.assert_allclose(net[:, -1]-net[:, 0], data[:, -1], atol=1e-10)
    np.testing.assert_allclose(combined_estimator(data.mean(axis=0)), native_k, rtol=2e-11)
    return data, float(sigma)


def spot_profile():
    field = json.loads((OUT / "field.json").read_text())
    if digest(RUN / "spot/closed_axial.xsm") != field["axial_sha256"]:
        raise ValueError("The angular reconstruction used a different field")
    np.testing.assert_allclose([r["z_cm"] for r in field["planes"]], np.arange(13)*WIDTH)
    return (np.array([r["net_per_global_nufission"] for r in field["planes"]]),
            np.array(field["layer_scalar_flux_per_global_nufission"]), field["k"])


def diagnostics(mean, spot_current, spot_flux, spot_k):
    production = mean[..., FISSION].sum(axis=-1, keepdims=True)
    current = mean[..., CURRENT]/production
    flux = mean[..., FLUX]/production/WIDTH
    mg_k = combined_estimator(mean)
    # Mirror-average whole-section flux and outward-oriented current. Avoid the centre,
    # where the expected net current and the symmetric flux gradient both vanish.
    def mirrored(j, phi):
        return (j[..., ::-1]-j)[..., :6]/2, (phi[..., ::-1]+phi)[..., :6]/2
    js, ps = mirrored(spot_current, spot_flux)
    jm, pm = mirrored(current, flux)
    ratio_j = js/jm
    ratio_d = ratio_j[..., 1:] * np.diff(pm, axis=-1)/np.diff(ps)
    # Flux gradients use the next entire 12.5-cm layer on the other side of the face.
    separate = (spot_current[[1, -2]] / current[..., [1, -2]]
                * (flux[..., [1, -2]] - flux[..., [0, -1]]) / (spot_flux[[1, -2]] - spot_flux[[0, -1]]))
    scale_shape = ratio_d / ratio_d[..., :1]
    return dict(net_per_nufission=current, plus_per_nufission=mean[..., POSITIVE]/production,
                minus_per_nufission=mean[..., NEGATIVE]/production, net_per_start=mean[..., CURRENT],
                layer_flux_per_nufission=flux, signed_difference_per_nufission=spot_current-current,
                combined_k=mg_k, leakage_per_start=mean[..., -1], production_per_start=production[..., 0],
                mirror_net_ratio=ratio_j, mirror_current_gradient_ratio=ratio_d,
                first_inner_current_gradient_ratio_by_end=separate,
                mirror_ratio_after_dividing_current_by_spot_k=ratio_d/spot_k,
                mirror_ratio_after_dividing_current_by_openmc_k=ratio_d/mg_k[..., None],
                mirror_ratio_relative_to_first_inner=scale_shape)


def main():
    rules = json.loads((BASELINE/"statistical_rules.json").read_text())
    data, sigma = read_mg_history(rules)
    current, flux, k = spot_profile()
    point = diagnostics(data.mean(axis=0), current, flux, k)
    report = dict(units="Signed whole-section net and half-range currents along +z, per global nu-fission "
                        "unless labeled per source start. Layer flux is cross-section integrated and layer averaged.",
                  coordinates_cm=(np.arange(13)*WIDTH).tolist(), spot_net_per_nufission=current.tolist(),
                  spot_layer_flux_per_nufission=flux.tolist(), spot_k=k, openmc_k_sigma=sigma,
                  field_audit_sha256=digest(OUT/"field.json"), source_batches=len(data),
                  mirror_current_depths_cm=(np.arange(6)*WIDTH).tolist(),
                  mirror_gradient_depths_cm=(np.arange(1, 6)*WIDTH).tolist(),
                  openmc_and_comparison={key:np.asarray(v).tolist() for key,v in point.items()}, blocks={})
    for length in rules["block_lengths"]:
        blocks = contiguous_blocks(data, length, rules["minimum_blocks"])
        sample, _ = bootstrap_block_means(blocks, rules["bootstrap_replicates"], rules["bootstrap_seed"]+length)
        values = diagnostics(sample, current, flux, k)
        report["blocks"][length] = {key:np.quantile(v, [rules["lower_quantile"], rules["upper_quantile"]],
                                                     axis=0, method=rules["quantile_method"]).tolist()
                                    for key,v in values.items()}
    OUT.mkdir(exist_ok=True)
    (OUT/"planes.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
