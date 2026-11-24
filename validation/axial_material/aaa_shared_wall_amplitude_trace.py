"""Factor the saved AAA incidence current into scalar trace strength and directional drift."""

import json
from hashlib import sha256
from xml.etree import ElementTree

import h5py
import numpy as np

from aaa_shared_current_field import (
    SETUP, SPOT, _open_xsm, read_array, read_native_field, track_data,
)
from aaa_shared_wall_strip_analysis import (
    BASELINE, JVOL, NU, OLD, PHI, PRIMARY, RUN, WIDTH, as_lists, bootstrap_block_means,
    contiguous_blocks, digest, evaluate, extrapolation, intervals, odd_pair, read_batches, read_json,
)


def even_pair(x):
    folded = (x[..., :6] + x[..., ::-1][..., :6])/2
    return (folded[..., 1:] + folded[..., :-1])/2


def end_pair_ratio(t, j):
    return np.stack([t[..., sl].sum(axis=-1)/j[..., sl].sum(axis=-1)
                     for sl in (slice(0,2),slice(10,12))],axis=-1)


def central_ratio(r, j):
    # Depths 37.5 and 62.5 cover layers 3–6 and their mirrors exactly once.
    selected = [2,4]
    return (r[..., selected]*j[..., selected]).sum(axis=-1)/j[..., selected].sum(axis=-1)


def signed_inner_sum(x):
    return x[...,6:10].sum(axis=-1) - x[...,2:6].sum(axis=-1)


def outer_sodium_history(history):
    """Pair the scalar sodium tally from the original, same-history statepoints."""
    xml = ElementTree.parse(RUN/"geometry.xml")
    ids = np.array([9*z+1+r for z in range(12) for r in range(8)])
    volumes = []
    for z in range(12):
        cells = []
        for r in range(8):
            cell = xml.find(f"cell[@id='{ids[8*z+r]}']")
            assert cell.attrib["name"] == f"L{z+1:03d}_R{r+1}"
            cells.append(float(cell.attrib["volume"]))
        volumes.append(cells)
    volumes = np.array(volumes)
    fraction = volumes[:,0]/volumes.sum(axis=1)
    np.testing.assert_allclose(fraction,fraction[0])
    original = RUN.parent/"openmc"
    states = [original/f"statepoint.{n:04d}.h5" for n in range(101,501)]
    cumulative = []
    for n,state in enumerate(states,1):
        with h5py.File(state) as h:
            group = h["tallies/tally 1"]
            assert h["current_batch"][()] == n+100 and group["n_realizations"][()] == n
            np.testing.assert_array_equal(group["score_bins"][:],[b"flux",b"nu-fission"])
            np.testing.assert_array_equal(h["tallies/filters/filter 1/bins"][:],ids)
            cumulative.append(group["results"][:,0,0].reshape(12,8))
    with h5py.File(RUN/"statepoint.500.h5") as h:
        np.testing.assert_array_equal(h["tallies/tally 1/results"][:,0,0],cumulative[-1].ravel())
    rates = np.diff(cumulative,axis=0,prepend=np.zeros((1,12,8)))
    np.testing.assert_allclose(rates.sum(axis=-1),history[:,PHI],rtol=1e-10,atol=2e-10)
    return rates[:,:,0].copy(), fraction[0]


def spot_trace(projection):
    track = SETUP/"initial_axial_track.xsm"
    axial = SPOT/"closed_axial.xsm"
    assert all(digest(p)==projection["input_sha256"][p.name] for p in (track,axial))
    keys, _, _, _, areas, volumes, _, dz = track_data(track)
    with _open_xsm(track) as stream:
        perimeter = read_array(stream,stream.root,"AXMAT-W-P",1,4).item()
    coarse = lambda x:x.reshape(12,4).mean(axis=-1)
    moments = read_native_field(axial)[0][:,keys].sum(axis=0)
    # P0/P1 of the outer cell feed the trial wall trace; the azimuthal
    # reduction assigns half of *each* axial ordinate to the incident half.
    u,t = [perimeter/2*coarse(m[0]) for m in moments[:2]]
    phi,j = [coarse((m*volumes).sum(axis=0)/dz) for m in moments[:2]]
    r = odd_pair(t)/odd_pair(j)
    np.testing.assert_allclose(central_ratio(r,odd_pair(j)),signed_inner_sum(t)/signed_inner_sum(j))
    np.testing.assert_allclose(r,projection["incident_trace"]["T_per_section_current_cm_inverse"])
    strength = even_pair(u)/even_pair(phi)
    return dict(r=r, scalar_strength=strength, drift_enhancement=r/strength,
                conditional_mean_mu=odd_pair(t)/even_pair(u), bulk_mean_mu=odd_pair(j)/even_pair(phi),
                outer_sodium_P1_over_section_mean=2*areas.sum()/perimeter*r,
                outer_sodium_P0_over_section_mean=2*areas.sum()/perimeter*strength,
                central_r=central_ratio(r,odd_pair(j)), end_r=end_pair_ratio(t,j),
                perimeter_over_area=perimeter/areas.sum())


def measure(draw, geometry, s, projection, reference, sodium_fraction):
    means, sodium = draw[..., :-12], draw[..., -12:]
    p, models, _, _ = evaluate(means,geometry,projection,reference)
    old = means[...,:87]
    shape = old.shape[:-1]
    strips = means[...,87:87+216].reshape(*shape,3,6,12)*geometry[0][:,None,None]
    # 'out' and 'all' count weighted path lengths, while the grazing bands
    # contain signed axial path lengths. Use even/odd mirror folding accordingly.
    u,v = (np.einsum("w,...wz->...z",geometry[1][PRIMARY],strips[...,channel,:])
           for channel in (3,4))
    t = p["T_layer"] * (WIDTH*old[...,NU,None])
    phi = even_pair(old[...,PHI])
    j = odd_pair(old[...,JVOL])
    strength = even_pair(u)/phi
    outer_scalar = even_pair(sodium)/phi/sodium_fraction
    drift = (odd_pair(t)/even_pair(u))/(j/phi)
    r = p["trace_per_current"]
    np.testing.assert_allclose(strength*drift,r,rtol=1e-13)
    conversion = p["amplitude_pp"]/(r-s["r"])
    scalar_pp = (strength-s["scalar_strength"])*(drift+s["drift_enhancement"])*conversion/2
    drift_pp = (drift-s["drift_enhancement"])*(strength+s["scalar_strength"])*conversion/2
    np.testing.assert_allclose(scalar_pp+drift_pp,p["amplitude_pp"],atol=3e-11)
    factor = central_ratio(r,j)/s["central_r"]
    np.testing.assert_allclose(factor*s["central_r"],signed_inner_sum(t)/signed_inner_sum(old[...,JVOL]))
    alternatives = np.stack([central_ratio(v["trace_per_current"],j)/s["central_r"]
                             for v in models.values()],axis=-1)
    scalar_models = np.stack([even_pair(np.einsum("w,...wz->...z",w,strips[...,3,:]))/phi
                              for w in geometry[1].values()], axis=-1)
    r_models = np.stack([m["trace_per_current"] for m in models.values()],axis=-1)
    if np.any(scalar_models <= 0) or np.any(r_models <= 0):
        raise ValueError("Positive strengths required for all-model drift envelope")
    low_drift = r_models.min(axis=-1)/scalar_models.max(axis=-1)
    high_drift = r_models.max(axis=-1)/scalar_models.min(axis=-1)
    end = end_pair_ratio(t,old[...,JVOL])
    return dict(central_r=central_ratio(r,j), multiplier=factor,
                min_multiplier_17=alternatives.min(axis=-1), max_multiplier_17=alternatives.max(axis=-1),
                end_r=end, corrected_end_relative_error_percent=100*(factor[...,None]*s["end_r"]/end-1),
                scalar_strength=strength, conditional_mean_mu=odd_pair(t)/even_pair(u),
                min_scalar_strength_5=scalar_models.min(axis=-1), max_scalar_strength_5=scalar_models.max(axis=-1),
                min_drift_all_17x5=low_drift, max_drift_all_17x5=high_drift,
                bulk_mean_mu=j/phi, drift_enhancement=drift, incident_scalar_fraction=even_pair(u)/even_pair(v),
                outer_sodium_P0_over_section_mean=outer_scalar,
                incident_P0_over_outer_sodium_P0=strength/s["perimeter_over_area"]/outer_scalar,
                physical_wall_P1_over_section_mean=r/s["perimeter_over_area"],
                scalar_strength_contribution_pp=scalar_pp, directional_drift_contribution_pp=drift_pp)


def main():
    history = read_batches(RUN)
    geometry_check = read_json(RUN/"geometry_check.json")
    geometry = extrapolation(geometry_check["apothem_cm"])
    projection,reference = (read_json(OLD/name) for name in ("projection_split.json","comparison.json"))
    rules = read_json(BASELINE/"statistical_rules.json")
    s = spot_trace(projection)
    sodium, sodium_fraction = outer_sodium_history(history)
    history = np.column_stack([history,sodium])
    def metrics(draw):
        return measure(draw,geometry,s,projection,reference,sodium_fraction)
    result = dict(
        method="T/J = (U/Phi)*[(T/U)/(J/Phi)]. T and U are wall-integrated incident signed P1 "
               "and scalar P0, from identical thin-strip fits. Both J and Phi use the whole transverse "
               "section. Use signed mirror folding for P1 and even folding for P0 before division. "
               "Split the difference of the two-factor product symmetrically on the existing "
               "response-percent-point scale. Signed mean axial cosines use outward orientation.",
        identification="The incident scalar fraction measures tracklength-derived scalar angular density, "
                       "not the count of wall hits. Vertical diffuse return has zero mean unweighted "
                       "axial P1 at the surface, so true full wall P1 equals incident wall P1 in expectation. "
                       "The true full outer-sodium *volume* P1 was not scored by region. 'all' and 'out' "
                       "in strips.tsv are scalar tracklength; only the incident subset has signed mu bins.",
        calibration="One positive constant for the axis-odd trace, fitted only on layers 3–10 "
                    "(25–125 cm) by taking ratios of outward-summed moments. The two lowest and "
                    "two highest layers are not in this fit; their old and corrected ratios use "
                    "each end separately. The histories are shared, so this is a spatial holdout.",
        input_sha256={f"{p.parent.name}/{p.name}":digest(p) for p in
                      (RUN/"strips.tsv",RUN/"analysis.json",RUN/"verification.json",RUN/"geometry.xml",
                       RUN/"statepoint.500.h5",RUN/"geometry_check.json",OLD/"batches.tsv",
                       OLD/"comparison.json",OLD/"projection_split.json",SPOT/"closed_axial.xsm",
                       BASELINE/"statistical_rules.json",SETUP/"initial_axial_track.xsm")},
        sodium_source="Original openmc/statepoint.0101.h5 through .0500.h5, tally 1, "
                      "first cell of each layer. On every batch, sum over eight cells reproduces "
                      "the independent strip-run whole-section P0. All 96 final sums match exactly.",
        sodium_batch_sha256_f64_le=sha256(sodium.astype("<f8").tobytes()).hexdigest(),
        spot=as_lists(s), point=as_lists(metrics(history.mean(axis=0))),
        blocks={})
    for length in rules["block_lengths"]:
        blocks = contiguous_blocks(history,length,rules["minimum_blocks"])
        means,_ = bootstrap_block_means(blocks,rules["bootstrap_replicates"],rules["bootstrap_seed"]+length)
        result["blocks"][str(length)] = intervals(metrics(means),rules)
    out = RUN.parent/"wall_amplitude_control"
    out.mkdir(exist_ok=True)
    (out/"trace.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
