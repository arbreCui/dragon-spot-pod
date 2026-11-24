"""Retally cylindrical crossings in the four archived planar MOC polar nodes."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from aaa_helium_currents import INVENTORY, MAP, OUT as PREVIOUS, digest, reference_plane_data
from aaa_white_return_binding import read_group
from aaa_white_return_grid import ART, RAYS_SHA, track_geometry
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


OUT = ART / "aaa-g080-sn32-interface-identifiability-20261119"
INTERFACES = np.array([2, 3, 7])  # outer region of each pair, one based


def tally():
    planes, map_hash = reference_plane_data(80)
    sources = np.stack([plane["q"] for plane in planes], axis=1)
    boundary = np.stack([plane["phi"][8:] for plane in planes], axis=1)
    sigma = planes[0]["total"]
    for plane in planes:
        np.testing.assert_array_equal(plane["total"], sigma)

    previous = json.loads((PREVIOUS / "interface_g080.json").read_text())
    with np.load(INVENTORY, allow_pickle=False) as saved:
        track_geometry(saved)
        size, material, width = (saved[key] for key in ("nseg", "nom", "h2"))
        transverse_weight, polar_secant, polar_weight = (saved[key] for key in ("wei", "zmu", "wzmu"))
        num_azimuths = len(np.unique(saved["angle"]))
    if previous["radial_map_archive_sha256"] != map_hash or previous["physical_rays_sha256"] != RAYS_SHA:
        raise ValueError("Archived current comparison and planar inputs differ")
    if previous["inventory_sha256"] != digest(INVENTORY):
        raise ValueError("Unexpected tracking inventory")

    # The same physical ring crossing is tallied with its actual direction of
    # travel.  RP/RM are the two orientations in the transverse plane.
    gross = np.zeros((polar_secant.size, 7, 2, len(planes)))
    rays = np.arange(size.size)
    for step in (1, -1):
        entry = 0 if step == 1 else size-1
        sides = -material[rays, entry]-1
        for p, (secant, angular_weight) in enumerate(zip(polar_secant, polar_weight, strict=True)):
            flux = boundary[sides].copy()
            current_weight = transverse_weight * angular_weight
            for j in range(1, int(size.max())-1):
                active = rays[j < size-1]
                pos = j if step == 1 else size[active]-1-j
                region = material[active, pos]
                next_region = material[active, pos+step]
                total = sigma[region-1]
                tau = total * width[active, pos] * secant
                segment_source = sources[region-1]
                leaving = (np.exp(-tau)[:, None] * flux[active]
                           + (-np.expm1(-tau)/total)[:, None] * segment_source)
                flux[active] = leaving
                inside = next_region > 0
                if np.any(abs(region[inside]-next_region[inside]) != 1):
                    raise ValueError("Unexpected internal crossing")
                interface = np.minimum(region, next_region)
                for sense, crossing in enumerate((region > next_region, region < next_region)):
                    take = inside & crossing
                    np.add.at(gross[p, :, sense], interface[take]-1,
                              leaving[take] * current_weight[active[take], None])

    gross = gross[:, INTERFACES-1]
    mu_abs = np.sqrt(1. - 1. / polar_secant.astype(float)**2)
    with _open_xsm(MAP / "candidate_radial.xsm") as archive:
        for offset, _, _ in list_handles(archive, archive.root, "TRACK", 3):
            record = archive.directory(offset)
            for name, expected in (("ZMU$MCCG", polar_secant), ("WZMU$MCCG", polar_weight)):
                native = np.frombuffer(archive.record(record, name, 4, 2), "<f4")
                np.testing.assert_array_equal(native, expected)
            half_range = np.frombuffer(archive.record(record, "XMU$MCCG", 4, 2), "<f4").astype(float)
            # The binary32 secant and its separately rounded polar cosine differ.
            np.testing.assert_allclose(-half_range, mu_abs, atol=4e-7, rtol=0)
    sn = read_group(80).field["mu"].astype(float)
    nearest = np.min(abs(mu_abs[:, None] - sn[sn>0]), axis=0)
    if min(nearest) < 1e-6 or not np.all(gross > 0):
        raise ValueError("Unexpected match to SN32 or nonpositive archived partial currents")
    output = {}
    for index, name in enumerate(("bottom", "middle", "top")):
        partial = gross[..., index]
        reference = previous["radial_planes_50cm"][str(index+1)]
        published = np.stack([reference["outgoing"], reference["incoming"]], axis=1)
        np.testing.assert_allclose(partial.sum(axis=0), published, rtol=5e-13, atol=0.)
        net = partial[:, :, 0] - partial[:, :, 1]
        err = abs(net.sum(axis=0)-reference["inferred_net_from_saved_radial_loss"])
        output[name] = dict(outward=partial[:, :, 0].tolist(), inward=partial[:, :, 1].tolist(),
                            net_outward=net.tolist(), summed_outward=partial[:, :, 0].sum(0).tolist(),
                            summed_inward=partial[:, :, 1].sum(0).tolist(),
                            max_four_polar_sum_difference=float(np.max(abs(partial.sum(0)-published))),
                            net_difference_over_gross=float(np.max(err/published.sum(axis=1))))
    end_symmetry = float(np.max(abs(gross[..., 0]-gross[..., 2]) / gross[..., 0]))
    if end_symmetry > 1e-7:
        raise ValueError("Original lower and upper plane angular tallies unexpectedly disagree")
    return dict(group=80, planar_rays=len(rays), planar_azimuths=num_azimuths, planar_orientations=2,
                inventory_sha256=digest(INVENTORY), ray_sha256=RAYS_SHA, radial_archive_sha256=map_hash,
                polar_1_over_transverse_cosine=polar_secant.tolist(),
                absolute_axial_direction_cosine=mu_abs.tolist(),
                stored_half_range_representatives_XMU_MCCG=half_range.tolist(),
                polar_current_weight=polar_weight.tolist(),
                sn32_mu=sn.tolist(), matching_positive_sn32_nodes_at_1e_minus_6=int(sum(nearest < 1e-6)),
                target_abs_mu=sn[16:19].tolist(),
                minimum_distance_to_native_abs_mu_for_three_grazing=nearest[:3].tolist(),
                interfaces_outer_inner=[[int(i), int(i+1)] for i in INTERFACES],
                indices="matrix rows are four native unsigned polar bins, columns the three inner cylindrical surfaces",
                units="native radial amplitude, circumference-integrated current per axial cm; both in-plane orientations included",
                lower_upper_max_relative_difference=end_symmetry, planes_50cm=output)


if __name__ == "__main__":
    result = tally()
    OUT.mkdir(exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=OUT, delete=False) as tmp:
        json.dump(result, tmp, indent=2, allow_nan=False)
        tmp.write("\n")
    Path(tmp.name).replace(OUT / "native_polar.json")
