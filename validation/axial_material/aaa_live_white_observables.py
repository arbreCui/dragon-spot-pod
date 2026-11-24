"""Measure a solved single-group AAA field in the units of the corrected end-face study."""

import csv
from functools import lru_cache

import numpy as np

from aaa_end_layer_shape import CORRECTED, FUEL, WIDTH, spot_observables
from aaa_white_return_binding import ARCHIVE, capture, read_group
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


def region_observations(volume_flux):
    """Report cross-section integrals averaged over the requested axial extent."""
    output = []
    for i, four in ((0, slice(0, 4)), (-1, slice(-4, None))):
        fine = volume_flux[FUEL, i] / (WIDTH / 4)
        layer = volume_flux[FUEL, four].sum(axis=1) / WIDTH
        output.append(dict(fuel_3p125_sum=fine.sum(), fuel_3p125_rings=fine,
                           fuel_12p5_sum=layer.sum(), fuel_12p5_rings=layer))
    return output


@lru_cache(maxsize=1)
def reference():
    # Read the scale operands once. All compared fields keep the same external
    # source and the denominator from this published full-spectrum reference.
    with (ARCHIVE / "angular_capture.bin").open("rb") as stream:
        if stream.read(8) != b"AXCAP002":
            raise ValueError("Unrecognized corrected field header")
        # 11 dimensions, 9 terminal integers, 7 terminal doubles, then 4 REAL32 B2 words.
        stream.seek(11*4 + 9*4 + 7*8 + 4*4, 1)
        k, fisour = np.frombuffer(stream.read(16), "<f8")
    summary = dict(line.split("=", 1) for line in (CORRECTED / "observables.summary.txt").read_text().splitlines()
                   if "=" in line)
    denominator = float(summary["global_nufission"])
    if k != float(summary["k64"]) or not (fisour > 0 and denominator > 0):
        raise ValueError("Inconsistent archived source scale")
    with _open_xsm(CORRECTED / "track.xsm") as track:
        def record(name, count, dtype, kind):
            return np.frombuffer(track.record(track.root, name, count, kind), dtype).copy()
        areas = record("AREA2D", 8, "<f4", 2).astype(float)
        volume = record("VOLUME", 384, "<f4", 2).astype(float).reshape(8, 48)
        keys = record("KEYFLX", 384, "<i4", 1).reshape(8, 48) - 1
        mats = record("MATCOD", 384, "<i4", 1).reshape(8, 48) - 1
        np.testing.assert_array_equal(record("VOL1D", 48, "<f4", 2), np.full(48, WIDTH/4))

    published_volume_flux = np.full((8, 48), np.nan)
    with (CORRECTED / "observables.regions.csv").open() as stream:
        for row in csv.DictReader(stream):
            i, z = int(row["radial_region"])-1, int(row["axial_cell"])-1
            if float(row["volume_cm3"]) != volume[i, z] or int(row["material"])-1 != mats[i, z]:
                raise ValueError("Published regional observation mesh differs from the tracking")
            published_volume_flux[i, z] = float(row["flux_per_global_nufission"])
    if not np.isfinite(published_volume_flux).all():
        raise ValueError("Missing archived regional observation")
    all_energy = region_observations(published_volume_flux)
    full = spot_observables(capture, CORRECTED)
    for i, e in enumerate(all_energy):
        e["outgoing_scalar"] = full[i, 1]
        np.testing.assert_allclose(e["fuel_12p5_sum"], full[i, 3], atol=0, rtol=1e-15)
    return k, fisour, denominator, keys, mats, areas, volume, all_energy


def field_moments(field, face):
    face = np.asarray(face, dtype=np.float64)
    if face.shape != (32, 49) or not np.isfinite(face).all():
        raise ValueError("Expected the 32 directed amplitudes on 49 native axial faces")
    cell = 0.5 * (face[:, :-1] + face[:, 1:])
    mu, weights = field["mu"].astype(float), field["w"].astype(float)
    scale = abs(face).max()
    if max(abs(face[mu > 0, 0]).max(), abs(face[mu < 0, -1]).max()) > 1e-12 * scale:
        raise ValueError("Non-vacuum incoming end traces")
    scalar, current, outward = np.zeros(48), np.zeros(49), np.zeros(2)
    for direction, weight, mean, trace in zip(mu, weights, cell, face, strict=True):
        # Use native order so the published scalar/current words can be checked exactly.
        scalar += weight * mean
        current += (weight * direction) * trace
        if direction < 0:
            outward[0] += weight * trace[0]
        else:
            outward[1] += weight * trace[-1]
    basis = field["basis"].astype(float)
    return basis * scalar, basis * current, basis * outward


def compare_observables(number, legacy_face, geometric_face, rollback_face):
    """Compare two converged fixed-source solutions at the original SAVED normalization."""
    field = read_group(number).field
    k, fisour, denominator, keys, mats, area, volumes, all_energy = reference()
    np.testing.assert_array_equal(field["vol2d"], area)
    with _open_xsm(CORRECTED / "macro.xsm") as macro:
        entry = list_handles(macro, macro.root, "GROUP", 370)[number-1]
        mdir = macro.directory(entry[0])
        offset, length, kind = mdir["NUSIGF"]
        if kind != 2 or length % 24:
            raise ValueError("Unexpected fission cross-section map")
        nuf = np.frombuffer(macro.read(offset, length), "<f4").reshape(-1, 24).sum(axis=0)
        np.testing.assert_array_equal(nuf[mats] > 0,
                                      np.broadcast_to(np.isin(np.arange(8), np.arange(3, 7))[:, None], (8, 48)))
    with _open_xsm(CORRECTED / "axial.xsm") as axial:
        at, length, kind = list_handles(axial, axial.root, "FLUX64", 370)[number-1]
        if kind != 4 or length != 3600:
            raise ValueError("Expected the last published double precision AAA group")
        u = np.frombuffer(axial.read(at, length), "<f8").copy()

    cases = {}
    for name, face in (("archived", field["face"][:, 0]), ("legacy", legacy_face),
                       ("geometric", geometric_face), ("rollback", rollback_face)):
        scalar, current, out = field_moments(field, face)
        physical = scalar * (k/fisour)
        if name == "archived":
            np.testing.assert_array_equal(physical.view("u8"), u[keys].view("u8"))
            begin = field["flux"].size
            np.testing.assert_array_equal((current*(k/fisour)).view("u8"),
                                          u[begin:begin+8*49].reshape(8, 49).view("u8"))
        elif name != "geometric":
            np.testing.assert_allclose(physical, u[keys], rtol=5e-11, atol=0)
        cells = region_observations(physical * volumes / denominator)
        outgoing = area @ (out*(k/fisour)/denominator)
        for i, e in enumerate(cells):
            e["outgoing_scalar"] = outgoing[i]
        cases[name] = cells
    ends = {}
    for i, end in enumerate(("bottom", "top")):
        values = {}
        for key in all_energy[i]:
            series = {name: case[i][key] for name, case in cases.items()}
            if not all(np.isfinite(v).all() and np.all(v > 0) for v in series.values()):
                raise ValueError(f"Nonpositive physical observation at {end} in {key}")
            np.testing.assert_allclose(series["legacy"], series["archived"], atol=0, rtol=5e-11)
            np.testing.assert_allclose(series["rollback"], series["archived"], atol=0, rtol=5e-11)
            delta = series["geometric"]-series["legacy"]
            series.update(delta=delta, delta_percent=100*delta/series["legacy"],
                          saved_all_energy=all_energy[i][key],
                          delta_percent_of_saved_all_energy=100*delta/all_energy[i][key])
            values[key] = {name: np.asarray(v).tolist() for name, v in series.items()}
        ends[end] = values
    return dict(group=number, k64=k, native_fisour=fisour, fixed_global_nufission=denominator,
                fuel_radial_regions=[4, 5, 6, 7], published_scalar_values_verified=384,
                published_current_values_verified=392, ends=ends)
