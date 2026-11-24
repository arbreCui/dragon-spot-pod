"""Identify the corrected AAA grid and reconstruct its geometric white inflow measure."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

from aaa_white_return_binding import ARCHIVE, read_group
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm

# The archived ray parser inserts its original machine's path on import.
# Only its binary-record reader is needed here.
_search_path = sys.path.copy()
try:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from iterative.terminal_AB_and_current_track_inputs import native_track_inventory
finally:
    sys.path[:] = _search_path


ART = ARCHIVE.parent.parent
LAYERED = ART / "axial-material-AAA-white-trace-refined-layered-full-20261005"
RAYS = ART / "axial-material-r64-system-normalization-20261003/A/radial_track.bin"
RAYS_SHA = "f7b27cb4a5d37f903b93e49610e2daa2290d55c164e2ca0e73ccb8d22fe486b8"
ONE_TRACK = ART / ("axial-material-one-actual-track-H150-NZ48-full370-component-20261014-v2/"
                   "component/ONE_ACTUAL_TRACK_COMPONENT_REPORT.json")
REFERENCE_GROUPS = (51, 61, 98)


@dataclass(frozen=True)
class TargetGrid:
    measure: np.ndarray       # integrated incoming current for unit intensity [angle, face, layer]
    volume_measure: np.ndarray  # birth for unit angular source [angle, radial region, layer]
    mu: np.ndarray
    w: np.ndarray             # original SN32 weights, sum approximately two
    energy_edges: np.ndarray  # eV, original descending boundary order
    sigma: np.ndarray         # actual flight attenuation [group, radial region]
    group_signatures: tuple
    signature: str
    audit: dict


def track_geometry(inventory):
    """Verify each archived planar ray before collapsing its two ends into face measures."""
    original = native_track_inventory(dict(path=str(RAYS), sha256=RAYS_SHA))
    np.testing.assert_array_equal(inventory["original_track"], np.arange(11364))
    np.testing.assert_array_equal(inventory["original_record_multiplicity"], np.ones(11364))
    angles, weights = inventory["angle"], inventory["wei"]
    sizes, nom, widths = inventory["nseg"], inventory["nom"], inventory["planar_widths"]
    entry, outgoing = inventory["entry_surface"], inventory["exit_surface"]
    for i, ray in enumerate(original["tracks"]):
        n = int(sizes[i])
        if (ray["original_track"] != i or ray["angle"] != angles[i] or ray["weight"] != weights[i]
                or ray["entry_surface"] != entry[i] or ray["exit_surface"] != outgoing[i]
                or not np.array_equal(ray["all_original_nom"], nom[i, :n])
                or not np.array_equal(ray["planar_widths"], widths[i, :n-2])):
            raise ValueError(f"Original ray geometry differs at track {i}")
    faces = np.array([weights[entry == face].sum() + weights[outgoing == face].sum()
                      for face in range(6)])
    weighted_lengths = weights[:, None] * widths
    # Interior segment region numbers are one-based. Padded and endpoint slots have zero width.
    region_labels = nom[:, 1:-1]
    regions = np.array([weighted_lengths[region_labels == r].sum() for r in range(1, 9)])
    return faces, regions


def native_measure_check(inventory, side_width, region_lengths):
    # The original native polar convention is wzmu/2, repeated for both axial signs.
    native = np.repeat(inventory["wzmu"] * .5, 2)
    measure = native[:, None, None] * side_width[None, :, None] * np.full(4, 5.)
    native_weight = native * np.repeat(inventory["zmu"], 2)
    volume = 2 * native_weight[:, None, None] * region_lengths[None, :, None] * np.full(4, 5.)
    with np.load(LAYERED / "white/h20_n4/geometry.npz") as geometry:
        stored = geometry["radial"].reshape(8, 6, 4)
        stored_volume = geometry["volume"].reshape(8, 8, 4)
    np.testing.assert_allclose(measure, stored, rtol=0, atol=1e-14)
    np.testing.assert_allclose(volume, stored_volume, rtol=1e-12, atol=1e-15)
    for group in REFERENCE_GROUPS:
        for offset_order in (16, 32):
            with np.load(LAYERED / f"white/h20_n4/g{group}_q{offset_order}.npz") as response:
                np.testing.assert_array_equal(stored.sum(axis=0).ravel(), response["white_normalizer"])
    return float(abs(measure - stored).max()), float(abs(volume - stored_volume).max())


def xsm_array(archive, directory, name, size, dtype="<f4"):
    return np.frombuffer(archive.record(directory, name, size, 2 if dtype == "<f4" else 1), dtype).copy()


def _geometry(side_width, region_lengths, regional_area):
    with _open_xsm(ARCHIVE / "initial_axial_track.xsm") as track:
        root = track.root
        mu = xsm_array(track, root, "U", 32)
        w = xsm_array(track, root, "W", 32)
        dz = xsm_array(track, root, "VOL1D", 48)
        pl = xsm_array(track, root, "PL", 96).reshape(32, 3).T
        mat = xsm_array(track, root, "MATCOD", 384, "<i4").reshape(48, 8, order="F")
        np.testing.assert_array_equal(xsm_array(track, root, "AREA2D", 8), regional_area)
        np.testing.assert_array_equal(xsm_array(track, root, "NCODE", 2, "<i4"), [1, 1])
        np.testing.assert_array_equal(xsm_array(track, root, "ZCODE", 2), [0., 0.])
    if (not np.all(np.diff(mu) > 0) or not np.array_equal(mu, -mu[::-1])
            or not np.array_equal(w, w[::-1]) or np.any(w <= 0) or np.any(abs(mu) >= 1)
            or abs(w.sum(dtype=float) - 2) > 1e-7 or not np.all(dz == 3.125)):
        raise ValueError("Expected symmetric SN32, unit-sum half-weights and 48 layers over 150 cm")
    angular = .5 * w.astype(float) * np.sqrt(1. - mu.astype(float)**2)
    measure = angular[:, None, None] * side_width[None, :, None] * dz[None, None, :]
    volume = w.astype(float)[:, None, None] * region_lengths[None, :, None] * dz[None, None, :]
    mn = pl.T.astype(float) * np.array([.5, 1.5, 2.5])
    dn = pl.astype(float) * w.astype(float)

    geometry_key = hashlib.sha256(b"AAA SN32 unit white intensity; angle,physical-face,layer; "
                                  b"both track orientations; vacuum ends; " + bytes.fromhex(RAYS_SHA))
    for value in (mu, w, dz, mat, regional_area, pl):
        geometry_key.update(value.tobytes())
    return mu, w, dz, pl, measure, volume, mat, mn, dn, geometry_key


def _group_key(geometry_key, number, energy_edges, sigma, basis, mn):
    key = geometry_key.copy()
    key.update(struct.pack("<I", number))
    for value in (energy_edges, sigma, basis, mn):
        key.update(value.tobytes())
    return key.digest()


@dataclass(frozen=True)
class GroupGrid:
    mu: np.ndarray
    w: np.ndarray
    measure: np.ndarray
    volume_measure: np.ndarray
    sigma: np.ndarray
    energy_edges: np.ndarray
    group_signature: str


def load_group_grid(number):
    """Bind one measured group to the original tracks, corrected material and saved field."""
    field = read_group(number).field
    with np.load(LAYERED / "inputs/inventory.npz") as inventory:
        side_width, region_lengths = track_geometry(inventory)
        area = inventory["weights"][:8]
    mu, w, dz, pl, measure, volume, mat, mn, dn, key = _geometry(side_width, region_lengths, area)
    with (_open_xsm(ARCHIVE / "candidate_system.xsm") as system,
          _open_xsm(ARCHIVE / "initial_axial_macrolib.xsm") as macro):
        sg = system.directory(list_handles(system, system.root, "GROUP", 370)[number-1][0])
        mg = macro.directory(list_handles(macro, macro.root, "GROUP", 370)[number-1][0])
        total = xsm_array(system, sg, "DRAGON-TXSC", 25)
        ntot = xsm_array(macro, mg, "NTOT0", 24)
        tranc = xsm_array(macro, mg, "TRANC", 24)
        np.testing.assert_array_equal(total[1:], ntot - tranc)
        basis = xsm_array(system, sg, "POD-BASIS", 8)
        edges = xsm_array(macro, macro.root, "ENERGY", 371)[number-1:number+1]
    sigma = total[mat[0]]
    np.testing.assert_array_equal(total[mat], np.broadcast_to(sigma, mat.shape))
    for name, value in (("mu", mu), ("w", w), ("vol1d", dz), ("pl", pl), ("mat", mat),
                        ("mn", mn), ("dn", dn), ("vol2d", area), ("total", total)):
        np.testing.assert_array_equal(field[name], value)
    np.testing.assert_array_equal(field["basis"][:, 0], basis)
    if not (edges[0] > edges[1] > 0 and np.all(sigma > 0) and np.all(np.isfinite(sigma))):
        raise ValueError("Invalid energy interval or attenuation")
    signature = _group_key(key, number, edges, sigma, basis, mn).hex()
    for data in (mu, w, measure, volume, sigma, edges):
        data.setflags(write=False)
    return GroupGrid(mu, w, measure, volume, sigma, edges, signature)


def load_target_grid(fields=None):
    """Read the target once, optionally taking 370 unpacked native fields in group order."""
    with np.load(LAYERED / "inputs/inventory.npz") as inventory:
        np.testing.assert_array_equal(inventory["groups"], REFERENCE_GROUPS)
        side_width, region_lengths = track_geometry(inventory)
        native_error, volume_error = native_measure_check(inventory, side_width, region_lengths)
        selected_sigma = inventory["group_totals"]
        regional_area = inventory["weights"][:8]
    mu, w, dz, pl, measure, volume, mat, mn, dn, geometry_key = _geometry(side_width, region_lengths, regional_area)

    component = json.loads(ONE_TRACK.read_text())
    if not (component["groups"] == 370 and component["H"] == 150 and component["nz"] == 48
            and component["actual_tracks_executed"] == 1 and component["actual_actions_executed"] == 16
            and component["formal_SN32_equivalence_claimed"] is False
            and component["whole_white_cache_created"] is False):
        raise ValueError("Unexpected coverage of the historical one-track control")
    records = component["material_NTOT0_original_record_metadata"]
    if len(records) != 370:
        raise ValueError("Incomplete one-track material inventory")
    if fields is None:
        fields = (read_group(group).field for group in range(1, 371))
    sigma = np.empty((370, 8), dtype="<f4")
    group_keys = []
    raw_matches = 0
    with (_open_xsm(ARCHIVE / "candidate_system.xsm") as system,
          _open_xsm(ARCHIVE / "initial_axial_macrolib.xsm") as macro):
        energy = xsm_array(macro, macro.root, "ENERGY", 371)
        if not (np.isfinite(energy).all() and np.all(np.diff(energy) < 0) and energy[-1] > 0):
            raise ValueError("Expected the original descending positive energy boundaries")
        systems = list_handles(system, system.root, "GROUP", 370)
        macros = list_handles(macro, macro.root, "GROUP", 370)
        for i, (field, hs, hm) in enumerate(zip(fields, systems, macros, strict=True)):
            sg, mg = system.directory(hs[0]), macro.directory(hm[0])
            total = xsm_array(system, sg, "DRAGON-TXSC", 25)
            ntot = xsm_array(macro, mg, "NTOT0", 24)
            tranc = xsm_array(macro, mg, "TRANC", 24)
            np.testing.assert_array_equal(total[1:], ntot - tranc)
            sigma[i] = total[mat[0]]
            np.testing.assert_array_equal(total[mat], np.broadcast_to(sigma[i], mat.shape))
            record = records[i]
            if (record["path"] != ["MACROLIB", "GROUP", i+1, "NTOT0"]
                    or record["native_payload_sha256"] != hashlib.sha256(ntot[:8].tobytes()).hexdigest()):
                raise ValueError(f"Archived one-track material identity differs for group {i+1}")
            raw_matches += int(np.array_equal(ntot[:8], sigma[i]))
            basis = xsm_array(system, sg, "POD-BASIS", 8)
            for actual, wanted in ((field["total"], total), (field["mat"], mat), (field["mu"], mu),
                                   (field["w"], w), (field["vol1d"], dz), (field["vol2d"], regional_area),
                                   (field["pl"], pl), (field["mn"], mn), (field["dn"], dn),
                                   (field["white_row"], [1]), (field["ncode"], [1, 1]),
                                   (field["zcode"], [0., 0.]), (field["basis"][:, 0], basis)):
                np.testing.assert_array_equal(actual, wanted)
            group_keys.append(_group_key(geometry_key, i+1, energy[i:i+2], sigma[i], basis, field["mn"]))
    np.testing.assert_array_equal(sigma[np.array(REFERENCE_GROUPS)-1], selected_sigma)
    if not (np.isfinite(sigma).all() and np.all(sigma > 0) and np.all(measure > 0) and np.all(volume > 0)):
        raise ValueError("Expected positive finite attenuation, inflow and volume weights")
    signature = hashlib.sha256(b"".join(group_keys)).hexdigest()
    for value in (measure, volume, mu, w, energy, sigma):
        value.setflags(write=False)
    normalizer = measure.sum(axis=0)
    audit = dict(tracks=11364, azimuths=96, target_shape=list(measure.shape),
                 track_sha256=RAYS_SHA, groups=370, layers=48, height_cm=float(dz.sum()),
                 distinct_effective_regional_totals=len({row.tobytes() for row in sigma}),
                 raw_one_track_NTOT0_matches_effective_groups=raw_matches,
                 archived_measured_groups=list(REFERENCE_GROUPS), archived_signed_polar_states=8,
                 one_track_actions=component["actual_actions_executed"],
                 native_H20_N4_max_measure_error=native_error,
                 native_H20_N4_max_volume_error=volume_error,
                 target_measure_min_max=[float(measure.min()), float(measure.max())],
                 target_normalizer_min_max=[float(normalizer.min()), float(normalizer.max())],
                 grid_sha256=signature)
    return TargetGrid(measure, volume, mu, w, energy, sigma, tuple(k.hex() for k in group_keys),
                      signature, audit)


if __name__ == "__main__":
    print(json.dumps(load_target_grid().audit, indent=2, allow_nan=False))
