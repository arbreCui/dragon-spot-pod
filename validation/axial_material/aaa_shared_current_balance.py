"""Read the final AAA common-model fields and evaluate the axial neutron balance."""

import csv
import json

import h5py
import numpy as np

from aaa_shared_mg_compare_inputs import OUT as RUN, spot_tables
from aaa_shared_mg_spot import SETUP
from qualified_snapshot_ingestion import list_handles
from reference_statistics import digest
from snapshot_control_preflight import _open_xsm


SPOT = RUN / "spot"
TRACK = SETUP / "initial_axial_track.xsm"
AXIAL = SPOT / "closed_axial.xsm"
MACRO = SPOT / "initial_axial_macrolib.xsm"
SYSTEM = SPOT / "candidate_system.xsm"
STATEPOINT = RUN / "openmc/statepoint.2100.h5"
OUTPUT = RUN / "current_audit/balance.json"


def read_xsm(xsm, directory, name, size, dtype):
    kind = {"<i4": 1, "<f4": 2, "<f8": 4}[dtype]
    words = size * np.dtype(dtype).itemsize // 4
    return np.frombuffer(xsm.record(directory, name, words, kind), dtype)


def read_geometry():
    with _open_xsm(TRACK) as track:
        def field(name, size, dtype):
            return read_xsm(track, track.root, name, size, dtype).copy()

        state = field("STATE-VECTOR", 40, "<i4")
        np.testing.assert_array_equal(state[[0, 1, 5, 6, 10, 11]], [384, 1800, 8, 48, 1152, 392])
        key = field("KEYFLX", 384, "<i4") - 1
        material = field("MATCOD", 384, "<i4") - 1
        plane = field("MAT1D", 48, "<i4") - 1
        volume = field("VOLUME", 384, "<f4")
        height = field("VOL1D", 48, "<f4")
        area = field("AREA2D", 8, "<f4")
    np.testing.assert_array_equal(material.reshape(8,48), 8*plane + np.arange(8)[:, None])
    np.testing.assert_allclose(volume.reshape(8,48), area[:,None]*height, rtol=2e-7)
    np.testing.assert_array_equal(height, 3.125)
    if key.min() < 0 or key.max() >= state[10] or len(np.unique(key)) != len(key):
        raise ValueError("Invalid scalar indices in the axial track")
    return key, material, volume, area, state


def spot_ledger():
    key, material, volume, area, state = read_geometry()
    with _open_xsm(AXIAL) as axial:
        k = read_xsm(axial, axial.root, "SPOT-KEFF64", 1, "<f8").item()
        handles = list_handles(axial, axial.root, "FLUX64", 370)
        if any((length,kind) != (2*state[1],4) for _,length,kind in handles):
            raise ValueError("Unexpected double-precision axial group vector")
        unknowns = np.stack([np.frombuffer(axial.read(offset,length), "<f8")
                             for offset,length,_ in handles])
    phi = unknowns[:, key]
    if np.any(phi <= 0) or not np.isfinite(unknowns).all():
        raise ValueError("Invalid terminal SPOT flux")
    current = (unknowns[:, state[10]:state[10]+state[11]].reshape(370,8,49)
               * area[None,:,None]).sum(axis=(0,1))
    _, total, transfer, nu, chi = spot_tables(MACRO)
    with _open_xsm(SYSTEM) as system:
        groups = [system.directory(h[0]) for h in list_handles(system, system.root, "GROUP", 370)]
        radial = np.stack([read_xsm(system,g,"RADIAL-OP",24,"<f4") for g in groups],axis=1)
        native_total = np.stack([read_xsm(system,g,"DRAGON-TXSC",25,"<f4")[1:]
                                 for g in groups],axis=1)
        native_self = np.stack([read_xsm(system,g,"DRAGON-S0XSC",75,"<f4")[1:25]
                                for g in groups],axis=1)
    np.testing.assert_array_equal(total, native_total)
    np.testing.assert_array_equal(np.diagonal(transfer,axis1=1,axis2=2), native_self)

    def integrate(xs):
        density = (phi * xs[material].T).sum(axis=0)
        return (density * volume).reshape(8,48).sum(axis=0)

    fission = integrate(nu.sum(axis=2))
    normalization = fission.sum()
    birth = integrate(np.einsum("mgc,mc->mg", nu, chi.sum(axis=1))) / (normalization*k)
    removal = integrate(total - transfer.sum(axis=2)) / normalization
    radial_term = integrate(radial) / normalization
    current /= normalization
    fission /= normalization
    # The first tally is nu-fission. The actual fission source also includes the stored chi sums.
    np.testing.assert_allclose(birth, fission/k, rtol=1e-7)
    check_fission = np.zeros(48)
    with (SPOT/"observables.regions.csv").open() as stream:
        for row in csv.DictReader(stream):
            check_fission[int(row["axial_cell"])-1] += float(row["nufission_fraction"])
    check_current = np.zeros(49)
    with (SPOT/"observables.faces.csv").open() as stream:
        for row in csv.DictReader(stream):
            check_current[int(row["face"])] += float(row["current_per_global_nufission"])
    np.testing.assert_allclose(fission, check_fission, rtol=5e-13)
    np.testing.assert_allclose(current, check_current, atol=1e-15, rtol=5e-13)
    integrated_flux = (phi.sum(axis=0)*volume).reshape(8,48).sum(axis=0)/normalization
    return k, normalization, current, dict(nu_fission_share=fission, chi_weighted_birth_over_k=birth,
                                           material_net_removal=removal, radial_operator=radial_term,
                                           volume_integrated_flux=integrated_flux)


def spot_checks(k, current, layer):
    divergence = np.diff(current)
    material_predictor = layer["chi_weighted_birth_over_k"] - layer["material_net_removal"]
    coupled_predictor = material_predictor - layer["radial_operator"]
    np.testing.assert_allclose(divergence.sum(), current[-1] - current[0], rtol=1e-14)
    tests = {}
    for name, scale in (("unchanged",1.0), ("current_divided_by_k",1/k), ("current_times_k",k)):
        residual = coupled_predictor - scale*divergence
        material_only = material_predictor - scale*divergence
        tests[name] = dict(current_factor=scale, coupled_residual=residual.tolist(),
                           coupled_max_abs=float(np.abs(residual).max()),
                           coupled_global=float(residual.sum()),
                           material_only_residual=material_only.tolist(),
                           material_only_max_abs=float(np.abs(material_only).max()),
                           material_only_global=float(material_only.sum()))
    return dict(fields={name:values.tolist() for name,values in layer.items()},
                net_current_plus_z=current.tolist(), axial_net_outflow=divergence.tolist(),
                scaling_tests=tests, current_factor_from_unweighted_global_coupled_balance=float(
                    coupled_predictor.sum()/divergence.sum()),
                current_factor_from_unweighted_global_material_only_balance=float(
                    material_predictor.sum()/divergence.sum()))


def monte_carlo_ledger():
    with h5py.File(STATEPOINT) as h:
        if h["energy_mode"][()] != b"multi-group" or h["n_realizations"][()] != 2000:
            raise ValueError("Incomplete or incorrect OpenMC reference")
        k = h["k_combined"][0]
        batches = int(h["n_realizations"][()])
        np.testing.assert_array_equal(h["tallies/tally 2/score_bins"][()], [b"flux",b"nu-fission"])
        np.testing.assert_array_equal(h["tallies/tally 3/score_bins"][()], [b"current"])
        np.testing.assert_array_equal(h["tallies/filters/filter 3/bins"][()], np.arange(14,27))
        layer = h["tallies/tally 2/results"][:,1,0]
        denominator = layer.sum()
        np.testing.assert_allclose(denominator,h["tallies/tally 1/results"][:,1,0].sum(),rtol=1e-10)
        net = h["tallies/tally 3/results"][:,0,0]
        partial = h["tallies/tally 4/results"][:,0,0].reshape(13,2)
        np.testing.assert_allclose(net, partial.sum(axis=1), atol=1e-11, rtol=5e-12)
        np.testing.assert_array_equal([partial[0,0], partial[-1,1]], 0.0)
        escape = net[-1] - net[0]
        global_leakage = h["global_tallies"][3,1]
        np.testing.assert_allclose(escape,global_leakage,rtol=2e-12)
    birth = layer / (denominator*k)
    net = net / denominator
    outflow = np.diff(net)
    return dict(k_combined=k, nu_fission_per_source=denominator/batches,
                vacuum_escape_per_source=escape/batches, independent_global_leakage_per_source=global_leakage/batches,
                nu_fission_share=(layer/denominator).tolist(), production_over_k=birth.tolist(),
                current_plus_z=net.tolist(), axial_net_outflow=outflow.tolist(),
                inferred_net_removal=(birth-outflow).tolist(),
                scope="The stored tracklength tallies resolve neither energy nor net removal. The MG layer remainder "
                      "is inferred from nu-fission/k and the signed flux of particles across the two faces, "
                      "and is not an independently scored reaction rate.")


def eigenvalue_relabel(k, normalization, faces, coarse):
    """Hold the angular field fixed and multiply both the fission operator and k by c."""
    c = 1/k
    k_prime = c*k
    raw_production = normalization*coarse["nu_fission_share"]
    raw_emission = normalization*k*coarse["chi_weighted_birth_over_k"]
    raw_flux = normalization*coarse["volume_integrated_flux"]
    raw_current = normalization*faces
    production_prime = c*raw_production
    flux_prime_norm = raw_flux/production_prime.sum()
    current_prime_norm = raw_current/production_prime.sum()
    # Only score planes off the symmetry axis where the gradient is resolved.
    indices = [0,1,2,3,4,6,7,8,9,10]
    def diagnostic(current, flux):
        # Each flux is integrated across the full cross section and over 12.5 cm.
        gradient = np.diff(flux/12.5)/12.5
        return current[1:-1][indices]/gradient[indices]

    def maximum_difference(old,new):
        np.testing.assert_allclose(old, new, rtol=5e-13, atol=1e-15)
        return float(np.max(abs(old-new)))

    return dict(scope="Fixed-field algebraic relabeling of the linear eigen-equation; no transport "
                      "or new physical case. nu-sigma-f and k are multiplied by the same c.",
                c=c, k_prime=k_prime, raw_production_before=normalization,
                raw_production_after=float(production_prime.sum()),
                each_normalized_current_and_flux_multiplier=1/c,
                max_abs_raw_emission_over_k_change=
                    maximum_difference(raw_emission/k, c*raw_emission/k_prime),
                max_abs_normalized_fission_share_change=maximum_difference(
                    coarse["nu_fission_share"], production_prime/production_prime.sum()),
                max_abs_current_scaling_error=maximum_difference(faces/c, current_prime_norm),
                max_abs_flux_scaling_error=maximum_difference(coarse["volume_integrated_flux"]/c, flux_prime_norm),
                max_abs_inner_J_over_gradient_change=maximum_difference(
                    diagnostic(faces,coarse["volume_integrated_flux"]), diagnostic(current_prime_norm,flux_prime_norm)),
                max_abs_layer_net_current_over_flux_change=maximum_difference(
                    np.diff(faces)/coarse["volume_integrated_flux"], np.diff(current_prime_norm)/flux_prime_norm),
                interpretation="Absolute physical F/k and the terminal field are invariant; global nu-fission "
                               "normalization rescales both J and scalar flux by 1/c. The current/gradient, "
                               "net-outflow/flux and fission shares remain unchanged; a current-only k correction "
                               "is a different operation. The outflow/flux check here uses whole physical layers.")


def main():
    receipt = json.loads((SPOT / "convergence.json").read_text())
    previous = json.loads((RUN / "comparison.json").read_text())
    identities = {str(p.relative_to(RUN)) if p.is_relative_to(RUN) else p.name:digest(p)
                  for p in (AXIAL, MACRO, SYSTEM, TRACK, STATEPOINT)}
    for path, expected in ((AXIAL,receipt["terminal_sha256"][AXIAL.name]),
                           (MACRO,receipt["shared_axial_macro"]),
                           (SYSTEM,receipt["assembled_system_sha256"]),
                           (STATEPOINT,previous["final_mg_statepoint_sha256"])):
        if identities[str(path.relative_to(RUN))] != expected:
            raise ValueError(f"Saved identity mismatch for {path.name}")
    k, normalization, faces, layers = spot_ledger()
    coarse = {key:value.reshape(12,4).sum(axis=1) for key,value in layers.items()}
    report = dict(input_sha256=identities, spot_k=k, spot_global_nu_fission=normalization,
                  units="All extensive SPOT and MG balance terms are divided by that solution's global nu-fission.",
                  equation="chi-weighted nu-fission/k - (total minus summed outgoing neutron transfer)*scalar_flux "
                           "- assembled RADIAL-OP*scalar_flux - (Jright-Jleft). Spatial rates use physical volumes; "
                           "currents use physical face areas and the +z orientation.",
                  interpretation="The material-only balance omits the measured radial-operator integral. The coupled "
                                 "unweighted remainder also includes the radial projection and numerical residual. "
                                 "It is a physical sum, distinct from the native basis-weighted Galerkin residual.",
                  spot_48_native_layers=spot_checks(k,faces,layers),
                  spot_12_scored_layers=spot_checks(k,faces[::4],coarse),
                  algebraic_eigenvalue_relabel=eigenvalue_relabel(k,normalization,faces[::4],coarse),
                  openmc_12_scored_layers=monte_carlo_ledger())
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(OUTPUT)


if __name__ == "__main__":
    main()
