"""Read a boundary-eliminated D4-A radial response from saved native flight tables."""

import argparse
from dataclasses import dataclass
import json
import struct

import numpy as np

from d4a_3d_reference_xs import directories, vector
from d4a_map9_leakage import ART, _open_xsm, digest, list_handles, read_array


SERIES = ART / "d4a-wall-p1-20261121"
NG, NR, NF = 370, 132, 12
N = NR + NF


@dataclass
class GroupResponse:
    matrix: np.ndarray        # regional scalar flux per composite volume-source density
    area: np.ndarray          # region order, cm²
    total_xs: np.ndarray      # transport total from the group-specific MOC SYSTEM
    saved_source: np.ndarray  # external + (within-group scattering - axial leakage) * saved flux
    saved_flux: np.ndarray
    leak: object = None       # 2026-11-29: the archived axial leakage coefficient LEAK1D64 used in saved_source


def read_white_response(plane, group, series=SERIES):
    """Return R in physical region order, together with its archived field and source.

    Plane and group are one-based. R includes source isolation and white return.
    Scattering, leakage feedback, ACA and group rebalance are outside the matrix.
    """
    if plane not in (1, 2, 3) or not 1 <= group <= NG:
        raise ValueError("Expected planes 1–3 and groups 1–370")
    work = series / "map20"
    table = series / "radial_response_ready" / f"plane{plane}.bin"
    with table.open("rb") as stream:
        if stream.read(8) != b"D4TRAW01" or struct.unpack("<9i", stream.read(36)) != (
                plane, NG, N, NR, 6, 4, 91656, 144, 100):
            raise ValueError(f"Unexpected native table geometry: {table}")
        xs_header = np.fromfile(stream, "<f4", 13 * NG).reshape(NG, 13)[group - 1]
        stream.seek((group - 1) * N * N * 8, 1)
        flight = np.fromfile(stream, "<f8", N * N).reshape(N, N).T
    with _open_xsm(work / "closed_snapshots.xsm") as x:
        track, system, field = [directories(x, x.root, name, 3)[plane - 1]
                                for name in ("TRACK", "SYSTEM", "FLUX")]
        xs = directories(x, system, "GROUP", NG)[group - 1]
        regions = vector(x, track, "KEYFLX$ANIS", 1) - 1
        faces = vector(x, track, "KEYCUR$MCCG", 1) - 1
        order = np.r_[regions, faces]
        np.testing.assert_array_equal(np.sort(order), np.arange(N))
        np.testing.assert_array_equal(regions + 1, vector(x, field, "KEYFLX", 1))
        volumes = vector(x, track, "V$MCCG").astype(float)
        area = volumes[:NR]
        np.testing.assert_array_equal(area, vector(x, track, "VOLUME"))
        mat = vector(x, track, "MATCOD", 1)
        mat_albedo = vector(x, track, "NZON$MCCG", 1)
        np.testing.assert_array_equal(mat, mat_albedo[:NR])
        np.testing.assert_array_equal(xs_header[6:], vector(x, xs, "DRAGON-TXSC"))
        native_albedo = vector(x, track, "ALBEDO")
        np.testing.assert_array_equal(xs_header[:6], native_albedo[::-1])
        albedo = native_albedo[-mat_albedo[NR:] - 1]
        np.testing.assert_array_equal(albedo, np.ones(NF))
        reflection = vector(x, track, "BC-REFL+TRAN", 1) - 1
        np.testing.assert_array_equal(np.sort(reflection), np.arange(NF))
        # MCGFST divides receiver scores by tracking volumes and restores local Pjj.
        t = flight[np.ix_(order, order)] / volumes[:, None]
        t[np.arange(NR), np.arange(NR)] += vector(x, xs, "PJJ$MCCG")
        p = np.eye(NF)[reflection] * albedo[:, None]
        incident = np.linalg.solve(np.eye(NF) - p @ t[NR:, NR:], p @ t[NR:, :NR])
        response = t[:NR, :NR] + t[:NR, NR:] @ incident
        authority = x.directory(field["SPOT-R64"][0])

        def saved_values(name):
            loc, size, kind = list_handles(x, authority, name, NG)[group - 1]
            if (size, kind) != (2 * N, 4):
                raise ValueError(f"Invalid saved REAL64 {name}")
            return np.frombuffer(x.read(loc, size), "<f8")[regions]

        flux = saved_values("FLUX")
        leak = read_array(x, field, "LEAK1D64", NG, 4)[group - 1]
        physical_s0 = vector(x, xs, "SPOT-S0-PHYS")
        np.testing.assert_array_equal(physical_s0[1:], vector(x, xs, "DRAGON-S0XSC")[1:])
        source = saved_values("SOUR") + (physical_s0[mat].astype(float) - leak) * flux
    with _open_xsm(work / "initial_axial_track.xsm") as x:
        np.testing.assert_array_equal(area, vector(x, x.root, "AREA2D"))
    return GroupResponse(response, area, xs_header[6:][mat].astype(float), source, flux, leak)


def balance(data):
    """Signed defect = total collision rate minus the integrated composite source."""
    w = data.area
    removal = w * data.total_xs
    row = (removal @ data.matrix - w) / w
    s = data.saved_source
    integrated_source = w @ s
    integral_abs_source = w @ abs(s)
    if integral_abs_source == 0:
        raise ValueError("No archived source for relative normalization")
    replay = data.matrix @ s
    return dict(relative_defect_each_unit_source_column=row.tolist(),
                worst_region_one_based=int(np.argmax(abs(row)) + 1),
                largest_absolute_relative_column_defect=float(np.max(abs(row))),
                signed_source_integral=integrated_source, absolute_source_integral=integral_abs_source,
                replay_balance_over_absolute_source=(removal @ replay - integrated_source) / integral_abs_source,
                stored_flux_balance_over_absolute_source=(removal @ data.saved_flux - integrated_source) / integral_abs_source,
                replay_balance_over_signed_source=((removal @ replay - integrated_source) / integrated_source
                                                   if integrated_source != 0 else None))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", type=int, default=1)
    args = parser.parse_args()
    tables = SERIES / "radial_response_ready"
    binding = json.loads((SERIES / "map20/radial_bindings.json").read_text())
    for name, sha in binding["response_sha256"].items():
        if digest(tables / name) != sha:
            raise ValueError(f"Radial table differs from the CLOSED/20 binding: {name}")
    print(json.dumps([balance(read_white_response(plane, args.group)) for plane in (1, 2, 3)],
                     indent=2, allow_nan=False))
