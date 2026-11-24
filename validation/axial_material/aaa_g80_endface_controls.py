"""Independently integrate end scores and check cell balances for group 80 controls."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from aaa_full_radial_observables import serialise
from aaa_helium_endpoints import OUTPUT as PREVIOUS, digest, face_score
from aaa_live_white_observables import reference, region_observations
from aaa_white_return_binding import read_group


OUTPUT = PREVIOUS.parent / "aaa-g080-negative-endfaces-20261118"
ENDS = ("bottom", "top")


def measure(field, face, cell, phi, radial_matrix, scale, volumes):
    """Use the actual angular cell mean, also for non-diamond spatial discretizations."""
    if face.shape != (32,49,8) or cell.shape != (32,48,8) or phi.shape != (48,8):
        raise ValueError("Missing group-80 field coordinates")
    if not all(np.isfinite(a).all() for a in (face, cell, phi)):
        raise ValueError("Nonfinite angular field")
    w = field["w"].astype(float)
    mu = field["mu"].astype(float)
    moments = np.einsum("la,azr->lzr", field["dn"], cell)
    np.testing.assert_allclose(phi, moments[0], rtol=0, atol=np.max(abs(phi))*2e-10)
    # A regional and an all-region balance independently test both angular allocations.
    m = w @ field["mn"]
    mats = field["mat"]
    ext = np.einsum("l,lzr->zr", m, field["qext"][0])
    scatter = np.einsum("l,zrl,lzr->zr", m, field["sgas"][mats], moments)
    current = np.einsum("a,azr->zr", w*mu, face)
    angular_wall = np.zeros_like(phi)
    angular_wall[:,0] = (w @ field["white_angle"]) @ cell[:,:,0] / field["weight"][0]
    if radial_matrix is None:
        radial = field["radial2d"][:,field["mat1d"]-1].T * phi
    else:
        radial = phi @ radial_matrix.T
    residual = (np.diff(current, axis=0)/field["vol1d"][:, None] + field["total"][mats]*phi
                + m[0]*radial + angular_wall - ext - scatter)
    regional_residual = np.max(abs(residual)) / np.max(abs(ext))
    areas = field["vol2d"].astype(float)
    layer_residual = np.max(abs(residual @ areas) / (abs(ext) @ areas))
    if max(regional_residual, layer_residual) > 2e-7:
        raise ValueError(f"Scalar balance differs from native group-80 equations: {regional_residual}, {layer_residual}")
    ends = face_score(field, face) * scale
    fuel = region_observations(phi.T * volumes * scale)
    report = {}
    for i, (sign, z) in enumerate(((-1, 0),(1, -1))):
        take = sign*mu > 0
        out = face[take, z, :]
        neg = (w[take] @ np.minimum(out, 0)) * areas * scale
        report[ENDS[i]] = dict(strength=ends[i].sum(), strength_by_region=ends[i], negative_strength=neg.sum(),
                               negative_traces=int((out<0).sum()), fuel_3p125_rings=fuel[i]["fuel_3p125_rings"],
                               fuel_12p5_rings=fuel[i]["fuel_12p5_rings"])
    return dict(ends=report, regional_balance_over_peak_external=regional_residual,
                area_integrated_layer_balance_over_own_external=layer_residual)


def comparison(base, changed):
    result = {}
    for end in ENDS:
        old, new = base["ends"][end], changed["ends"][end]
        result[end] = dict(
            strength_change_percent=100*(new["strength"]/old["strength"]-1),
            negative_trace_counts=[old["negative_traces"],new["negative_traces"]],
            fuel_3p125_ring_change_percent=100*(new["fuel_3p125_rings"]/old["fuel_3p125_rings"]-1),
            fuel_12p5_ring_change_percent=100*(new["fuel_12p5_rings"]/old["fuel_12p5_rings"]-1))
    return result


def main():
    field = read_group(80).field
    k, fisour, denominator, _, _, _, volume, _ = reference()
    scale = k/(fisour*denominator)
    records = {}
    original = PREVIOUS / "exchange_fields.npz"
    files = (original, OUTPUT/"spatial_fields.npz", OUTPUT/"angular_fields.npz")
    identities = {p.name:digest(p) for p in files}
    for name in ("spatial", "angular"):
        report = json.loads((OUTPUT/(name+".json")).read_text())
        if identities[name+"_fields.npz"] != report["fields_sha256"]:
            raise ValueError(f"{name} fields disagree with their solver report")
    with np.load(original, allow_pickle=False) as saved:
        matrix = saved["radial_C"]
        for arm in ("frozen","updated"):
            face = saved[arm+"_face"]
            records["diamond_p0_"+arm] = measure(
                field, face, 0.5*(face[:,:-1]+face[:,1:]), saved[arm+"_scalar"],
                matrix if arm=="updated" else None, scale, volume)
    with np.load(files[1], allow_pickle=False) as saved:
        for arm in ("frozen","updated"):
            records["characteristic_p0_"+arm] = measure(
                field, saved[arm+"_face"], saved[arm+"_cell"], saved[arm+"_scalar"],
                matrix if arm=="updated" else None, scale, volume)
    with np.load(files[2], allow_pickle=False) as saved:
        for scheme in ("diamond","characteristic"):
            for arm in ("frozen","updated"):
                key = scheme+"_"+arm+"_"
                records[scheme+"_directional_"+arm] = measure(
                    field, saved[key+"face"], saved[key+"cell"], saved[key+"scalar"],
                    matrix if arm=="updated" else None, scale, volume)
    previous = json.loads((PREVIOUS/"endpoints.json").read_text())
    if identities[original.name] != previous["selected_fields_sha256"]:
        raise ValueError("Saved fields differ from the original group-80 comparison")
    for end in ENDS:
        previous_end = previous["ends"][end]
        for arm in ("frozen", "updated"):
            np.testing.assert_allclose(records["diamond_p0_"+arm]["ends"][end]["strength"],
                                       np.sum(previous_end[arm+"_group"]), rtol=4e-13)
    effects = {}
    for scheme in ("diamond","characteristic"):
        for allocation in ("p0","directional"):
            key = scheme+"_"+allocation
            effects[key] = comparison(records[key+"_frozen"], records[key+"_updated"])
    result = dict(group=80, inputs_sha256=identities,
                  common_nufission=denominator, fuel_radial_regions=[4,5,6,7],
                  scores=records, updated_relative_to_matched_frozen=effects)
    with NamedTemporaryFile(mode="w", dir=OUTPUT, delete=False) as f:
        json.dump(serialise(result), f, indent=2, allow_nan=False)
        f.write("\n")
    Path(f.name).replace(OUTPUT/"endpoints.json")


if __name__=="__main__":
    main()
