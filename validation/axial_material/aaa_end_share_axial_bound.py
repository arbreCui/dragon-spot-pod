"""What part of the original AAA 48-bin gate survives arbitrary within-layer redistribution?"""

import csv
import json

import numpy as np

from aaa_full_radial_observables import serialise
from aaa_live_white_balance import ledger, regional_fields
from aaa_live_white_observables import CORRECTED, reference
from aaa_white_return_binding import read_group
from aaa_white_spectrum_shares import ART, BASELINE, ce_inputs


def saved_equations():
    """Test the saved modal equations with both the POD mode and a physical constant."""
    k, fisour, original_total, *_ = reference()
    scale = k/(fisour*original_total)
    layer = {key: np.zeros(48) for key in ("external","scatter","collision","radial","wall","streaming")}
    current = np.zeros(49)
    modal_row_max = 0.
    for g in range(1,371):
        f = read_group(g).field
        face = f["face"][:,0]
        cell, terms = regional_fields(f,face)
        basis = f["basis"][:,0].astype(float)
        area = f["vol2d"].astype(float)
        h = f["vol1d"].astype(float)
        w = f["w"].astype(float)
        modal_wall = f["white_mode"].item() * (f["white_angle"] @ cell)
        projected = ledger(f,face,terms,modal_wall,basis)
        modal_row_max = max(modal_row_max, projected["max_angular_row_relative"])
        j = scale * (area @ basis) * ((w*f["mu"]) @ face)
        current += j
        layer["streaming"] += np.diff(j)
        for key,values in terms.items():
            layer[key] += scale*h*(w @ (values @ area))
        layer["wall"] += scale*area.sum()*h*(w @ modal_wall)/basis[f["white_row"].item()-1]
    exported = np.zeros(49)
    with (CORRECTED/"observables.faces.csv").open() as stream:
        for row in csv.DictReader(stream):
            exported[int(row["face"])] += float(row["current_per_global_nufission"])
    np.testing.assert_allclose(current,exported,rtol=5e-11,atol=2e-14)
    if modal_row_max > 1e-10 or np.max(abs(layer["wall"])) > 1e-12:
        raise ValueError("Saved modal equation or integrated original white return failed")
    coarse = {key: val.reshape(12,4).sum(axis=1) for key,val in layer.items()}
    residual = coarse["streaming"]+coarse["collision"]+coarse["radial"]+coarse["wall"]-coarse["scatter"]-coarse["external"]
    return dict(scope="Native rank-one last per-group calls, actual archived external source and in-group scatter; "
                "integrals use full regional area, native angular weights and globally normalized current.",
                peak_projected_angular_relative_row_defect=modal_row_max,
                coarse_layers=coarse, physical_constant_test_residual_including_frozen_radial=residual,
                physical_constant_test_residual_omitting_internal_radial=residual-coarse["radial"])


def fuel_factors(rates):
    """Use integrated rates. All fissile cells are in physical regions 4 through 7."""
    shape = rates.shape[:-2]
    mesh = rates.reshape(*shape, 8, 12, 2)
    np.testing.assert_array_equal(mesh[..., [0, 1, 2, 7], :, 1], 0.)
    flux, production = mesh[..., 3:7, :, 0], mesh[..., 3:7, :, 1]
    if np.any(flux <= 0) or np.any(production <= 0):
        raise ValueError("Missing positive fuel-bin rate")
    layer_flux = flux.sum(axis=-2, keepdims=True)
    total_flux = layer_flux.sum(axis=-1, keepdims=True)
    layer_production = production.sum(axis=-2, keepdims=True)
    total_production = layer_production.sum(axis=-1, keepdims=True)
    share = production / total_production
    axial_flux = layer_flux / total_flux
    ring_flux = flux / layer_flux
    relative_yield = (production/flux) / (total_production/total_flux)
    np.testing.assert_allclose(share, axial_flux*ring_flux*relative_yield, rtol=1e-14, atol=0.)
    return dict(share=share, layer_share=layer_production/total_production,
                ring_share=production/layer_production, axial_fuel_flux=axial_flux,
                within_layer_ring_flux=ring_flux, relative_nufission_per_flux=relative_yield)


def discrepancies(prod, ref):
    ratios = {key: prod[key]/ref[key] for key in prod}
    np.testing.assert_allclose(ratios["share"], ratios["layer_share"]*ratios["ring_share"], rtol=1e-14)
    errors = {key: 100*(val-1) for key,val in ratios.items()}
    absolute_max = np.max(abs(errors["share"]), axis=(-2,-1))
    bound = np.max(abs(errors["layer_share"]), axis=(-2,-1))
    # Each layer error is the CE-share-weighted mean of its four signed ring errors.
    np.testing.assert_allclose((errors["share"]*ref["ring_share"]).sum(axis=-2,keepdims=True),
                               errors["layer_share"], rtol=1e-12, atol=1e-13)
    if np.any(bound > absolute_max + 1e-12):
        raise ValueError("Layer lower bound exceeds the 48-cell maximum")
    return errors, absolute_max, bound


def main():
    stats,rules,stored,mapped,*_ = ce_inputs()
    batches,_,regions,_,cells,deterministic,_ = mapped
    np.testing.assert_array_equal(regions, np.repeat(np.arange(1,9),12))
    np.testing.assert_array_equal(cells, np.tile(np.arange(1,13),8))
    prod = fuel_factors(deterministic)
    ref = fuel_factors(batches.mean(axis=0))
    np.testing.assert_allclose(prod["layer_share"][0,0],prod["layer_share"][0,-1],rtol=1e-12)
    np.testing.assert_allclose(ref["share"].ravel(), np.asarray(stored["reference_nufission_fraction"])[36:84],
                               atol=0,rtol=3e-14)
    point,gate,bound = discrepancies(prod,ref)
    np.testing.assert_allclose(gate,100*stored["point_discrepancies"][1],rtol=1e-13)
    target = 100*rules["fuel_fission_max_target"]
    # Under arbitrary radial redistribution the bound is sharp at the reference mean:
    # assign its observed ring fractions to each unchanged production layer sum.
    best_possible = np.max(abs((prod["layer_share"]*ref["ring_share"])/ref["share"] - 1))*100
    np.testing.assert_allclose(best_possible,bound,rtol=1e-13)
    blocks = {}
    for entry in stored["block_reports"]:
        length = entry["block_length"]
        means = stats.contiguous_blocks(batches,length,rules["minimum_blocks"])
        draws,_ = stats.bootstrap_block_means(means,rules["bootstrap_replicates"],rules["bootstrap_seed"]+length)
        ref_draws = fuel_factors(draws)
        draw_errors, draw_gate, draw_bound = discrepancies(prod,ref_draws)
        def interval(x):
            return np.quantile(x, [rules["lower_quantile"],rules["upper_quantile"]],
                               axis=0, method=rules["quantile_method"])
        limits = interval(draw_gate)
        np.testing.assert_allclose(limits,100*np.array([entry["lower_05"][1],entry["upper_95"][1]]),
                                   rtol=1e-12,atol=1e-13)
        limits_by_end = {}
        for side,z in (("bottom",0),("top",11)):
            limits_by_end[side] = {k: interval(arr[...,z][:,-1]) for k,arr in draw_errors.items()}
        # A symmetric candidate must lie below both end-layer upper ceilings in
        # every draw counted as passing. Invert the frozen discrete 'higher' rule.
        required = int(np.ceil(rules["upper_quantile"] * (len(draws)-1))) + 1
        sample_caps = (1+target/100)*ref_draws["layer_share"][:,0,[0,-1]].min(axis=1)
        cap = np.sort(sample_caps)[len(draws)-required]
        if (np.count_nonzero(sample_caps>=cap) < required or
                np.count_nonzero(sample_caps>cap) >= required):
            raise ValueError("Discrete bootstrap ceiling inversion failed")
        blocks[str(length)] = dict(gate_q05_q95_percent=limits, axial_lower_bound_q05_q95_percent=interval(draw_bound),
                                   symmetric_end_share_necessary_ceiling=cap,
                                   symmetric_end_min_reduction_percent=100*(1-cap/prod["layer_share"][0,0]),
                                   end_factors_at_r7_error_q05_q95_percent=limits_by_end)
    ends = {}
    for side,z in (("bottom",0),("top",11)):
        s = prod["layer_share"][0,z]
        ce = ref["layer_share"][0,z]
        ends[side] = dict(production_share=s, reference_share=ce, maximum_point_share=ce*(1+target/100),
                          minimum_relative_reduction_to_point_ceiling_percent=100*max(0.,1-ce*(1+target/100)/s),
                          within_layer_ring_share_errors_percent=point["ring_share"][:,z],
                          cell_share_error_percent=point["share"][:,z],
                          r7_factors_error_percent={k: val[-1,z] for k,val in point.items()})
    out = ART/"aaa-end-share-attribution-20261119"
    out.mkdir(exist_ok=True)
    report = dict(source=str(BASELINE.relative_to(ART)), reference_statistics_adequate=stored["reference_statistics_adequate"],
                  target_percent=target, baseline_point_max_percent=gate, sharp_layer_bound_percent=bound,
                  point_max_with_only_within_layer_nufission_shape_errors_percent=np.max(abs(point["ring_share"])),
                  layer_share_signed_errors_percent=point["layer_share"][0], ends=ends, blocks=blocks,
                  saved_group_equations=saved_equations(),
                  definitions="All rates integrated over 12.5 cm and physical fuel regions 4..7. For the cell share, "
                  "multiply the layer fraction of total fuel flux, the within-layer ring flux fraction and "
                  "the local nu-fission/flux relative to its fuel-wide mean. Bounds keep all 12 axial shares fixed. "
                  "Draw-by-draw optimal redistribution is a mathematical lower bound, not a proposed solver field.")
    (out/"axial_bound.json").write_text(json.dumps(serialise(report),indent=2,allow_nan=False)+"\n")
    print(float(gate), float(bound), ends)


if __name__ == "__main__":
    main()
