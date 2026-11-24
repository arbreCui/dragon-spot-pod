"""Recover the shared-model face net currents without reading the stored current slots.

The native map025 saves the full lower-face angular trace and P0/P1/P2 in
each fine cell. Diamond differencing relates each cell moment to the two
adjacent face moments. This calculation never assembles or solves transport.
"""

import csv
import json
from pathlib import Path

import numpy as np

from aaa_shared_mg_spot import BASELINE, OUT as SPOT, SETUP, digest
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


NG, NR, NZ, NA, NL = 370, 8, 48, 32, 3
AUDIT = SPOT.parent / "current_audit"


def read_array(xsm, directory, name, shape, kind):
    dtype = np.dtype({1: "<i4", 2: "<f4", 4: "<f8"}[kind])
    words = int(np.prod(shape)) * (dtype.itemsize // 4)
    return np.frombuffer(xsm.record(directory, name, words, kind), dtype).reshape(shape)


def track_data(path):
    with _open_xsm(path) as x:
        def get(name, shape, kind=2):
            return read_array(x, x.root, name, shape, kind)

        state = get("STATE-VECTOR", 40, 1)
        np.testing.assert_array_equal(state[[0, 1, 5, 6, 10, 11, 14, 15]],
                                      [384, 1800, NR, NZ, NR*NZ*NL, NR*(NZ+1), NA, NL])
        np.testing.assert_array_equal(get("NCODE", 2, 1), [1, 1])
        np.testing.assert_array_equal(get("ZCODE", 2), [0., 0.])
        key = get("KEYFLX$ANIS", (NL, NR, NZ), 1) - 1
        np.testing.assert_array_equal(key[0]+1, get("KEYFLX", (NR, NZ), 1))
        np.testing.assert_array_equal(np.sort(key.ravel()), np.arange(NZ*NR*NL))
        mu, weights = get("U", NA).astype(float), get("W", NA).astype(float)
        polys = get("PL", (NA, NL)).astype(float)
        np.testing.assert_array_equal(polys[:, 1], mu)
        np.testing.assert_array_equal(polys[:, 0], np.ones(NA))
        dz = get("VOL1D", NZ).astype(float)
        np.testing.assert_array_equal(dz, np.full(NZ, 3.125))
        return (key, mu, weights, polys, get("AREA2D", NR).astype(float),
                get("VOLUME", (NR, NZ)).astype(float), get("MATCOD", (NR, NZ), 1)-1, dz)


def read_native_field(path):
    with _open_xsm(path) as x:
        count = NL*NR*NZ + NR*(NZ+1) + NA*NR
        groups = list_handles(x, x.root, "FLUX64", NG)
        if any((words, kind) != (count*2, 4) for _, words, kind in groups):
            raise ValueError("Unexpected angular moment, face current or lower trace layout")
        u = np.array([np.frombuffer(x.read(offset, words), "<f8") for offset, words, _ in groups])
        k = read_array(x, x.root, "SPOT-KEFF64", 1, 4).item()
    return u, k


def recover(raw, key, weights, polys):
    moments = raw[:, key]
    # XNEI is all signed directions on the lower face. Skip the saved current
    # slots: they are used only after reconstruction for an independent test.
    lower = raw[:, -NR*NA:].reshape(NG, NR, NA)
    if np.any(lower[:, :, polys[:, 1] > 0]):
        raise ValueError("The lower vacuum boundary has nonzero inflow")
    face = np.empty((NG, NL, NR, NZ+1))
    face[..., 0] = np.einsum("grn,n,nl->glr", lower, weights, polys)
    for z in range(NZ):
        face[..., z+1] = 2*moments[..., z] - face[..., z]
    return moments, face


def fission_data(path, mat, volume_phi):
    with _open_xsm(path) as x:
        groups = list_handles(x, x.root, "GROUP", NG)
        total = np.empty((NG, NR, NZ))
        for g, (offset, _, _) in enumerate(groups):
            group = x.directory(offset)
            nuf = read_array(x, group, "NUSIGF", (32, 24), 2).astype(float).sum(axis=0)
            total[g] = nuf[mat] * volume_phi[g]
    return total.sum(axis=0)


def export(path, index_name, first, count, columns):
    data = np.full((len(columns), NR, count), np.nan)
    with path.open() as stream:
        for row in csv.DictReader(stream):
            r, i = int(row["radial_region"])-1, int(row[index_name])-first
            if not (0 <= r < NR and 0 <= i < count) or np.isfinite(data[0, r, i]):
                raise ValueError("Export index repeated or outside geometry")
            data[:, r, i] = [float(row[name]) for name in columns]
    if not np.isfinite(data).all():
        raise ValueError("Incomplete exported observations")
    return data


def independent_half_range_test(mu, weights, polys):
    # A change at one interior face in the nullspace of all three quadrature
    # moments leaves every saved cell moment unchanged but changes half-current.
    matrix = polys.T * weights
    half_weight = weights * np.maximum(mu, 0)
    fit = np.linalg.lstsq(matrix.T, half_weight, rcond=None)[0]
    perturbation = half_weight - fit @ matrix
    np.testing.assert_allclose(matrix @ perturbation, 0, atol=2e-16)
    change = float(half_weight @ perturbation)
    if change < 1e-8:
        raise ValueError("Unexpected identifiability of the half-range current")
    return dict(interior_half_range_identifiable=False, unchanged_moment_absolute_max=float(
        np.max(np.abs(matrix @ perturbation))), positive_current_change_in_witness=change)


def main():
    track = SETUP / "initial_axial_track.xsm"
    axial = SPOT / "closed_axial.xsm"
    macro = SPOT / "initial_axial_macrolib.xsm"
    receipt = json.loads((SPOT/"convergence.json").read_text())
    geometry_hash = json.loads((BASELINE/"result.json").read_text())["sha256"][track.name]
    for path, expected in ((track, geometry_hash), (axial, receipt["terminal_sha256"][axial.name]),
                           (macro, receipt["shared_axial_macro"]),
                           *((SPOT/name, value) for name, value in receipt["output_sha256"].items())):
        if digest(path) != expected:
            raise ValueError(f"Input differs from archived version: {path}")
    key, mu, w, polys, area, volume, mat, dz = track_data(track)
    raw, k = read_native_field(axial)
    moments, faces = recover(raw, key, w, polys)
    rebuilt = faces[:, 1]
    slot = raw[:, NL*NR*NZ:NL*NR*NZ+NR*(NZ+1)].reshape(NG, NR, NZ+1)
    errors = np.abs(rebuilt-slot)
    scales = np.abs(slot).max(axis=2, keepdims=True)
    if scales.min() <= 0 or (errors/scales).max() > 3e-12:
        raise ValueError("Reconstructed group/region currents differ from native slots")
    net = (rebuilt*area[:, None]).sum(axis=0)
    volume_phi = volume*moments[:, 0]
    nu_rate = fission_data(macro, mat, volume_phi)
    norm = nu_rate.sum()
    exj, exj_norm = export(SPOT/"observables.faces.csv", "face", 0, NZ+1,
                            ["integrated_net_current_plus_z", "current_per_global_nufission"])
    exphi, exphi_norm, exrate = export(SPOT/"observables.regions.csv", "axial_cell", 1, NZ,
                                    ["integrated_flux", "flux_per_global_nufission", "integrated_nufission"])
    phi = volume_phi.sum(axis=0)
    np.testing.assert_allclose(net, exj, rtol=0, atol=1e-15)
    np.testing.assert_allclose(net/norm, exj_norm, rtol=0, atol=1e-15)
    np.testing.assert_allclose(phi, exphi, rtol=1e-13)
    np.testing.assert_allclose(phi/norm, exphi_norm, rtol=1e-13)
    np.testing.assert_allclose(nu_rate, exrate, rtol=1e-13)
    profiles = []
    for i in range(0, NZ+1, 4):
        j = float(net.sum(axis=0)[i]/norm)
        profiles.append(dict(z_cm=float(dz[:i].sum()), net_per_global_nufission=j,
            positive_per_global_nufission=(0.0 if i==0 else j if i==NZ else None),
            negative_per_global_nufission=(j if i==0 else 0.0 if i==NZ else None)))
    results = dict(model="AAA shared P0 / converged map025", k=k, global_nu_fission=norm,
        axial_sha256=digest(axial), macro_sha256=digest(macro), track_sha256=geometry_hash,
        directions=NA, groups=NG, rings=NR, fine_cells=NZ, quadrature_weight_sum=w.sum(),
        direct_angular_storage="32 directions at lower face (XNEI), three moments in every cell",
        full_interior_angular_fields_stored=False, input_for_current="lower trace and cell P1 only",
        span_test=independent_half_range_test(mu, w, polys),
        all_actual_lower_vacuum_incoming_zero=True, upper_vacuum_imposed=True,
        group_region_fine_face_comparisons=int(rebuilt.size),
        maximum_abs_native_slot_error=float(errors.max()),
        maximum_even_face_absolute_slot_error=float(errors[..., ::2].max()),
        maximum_odd_face_absolute_slot_error=float(errors[..., 1::2].max()),
        maximum_group_region_scaled_slot_error=float((errors/scales).max()),
        maximum_abs_diamond_cell_p1_defect=float(np.max(np.abs(moments[:, 1] -
                                                         .5*(slot[..., :-1]+slot[..., 1:])))),
        max_export_net_absolute_error=float(np.max(abs(net-exj))),
        max_export_net_absolute_error_per_global_nufission=float(np.max(abs(net/norm-exj_norm))),
        max_export_integrated_flux_absolute_error=float(np.max(abs(phi-exphi))),
        max_export_integrated_nufission_absolute_error=float(np.max(abs(nu_rate-exrate))),
        volume_normalization="native cell P0 times stored region volume; divide by full nu-fission integral",
        face_normalization="integrated J times stored region area; same full nu-fission denominator",
        layer_scalar_flux_per_global_nufission=(phi.sum(axis=0).reshape(12,4).sum(axis=1)/12.5/norm).tolist(),
        planes=profiles)
    AUDIT.mkdir(exist_ok=True)
    (AUDIT/"field.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
