"""Measure spatial redistribution by SPOLE1D on the saved D4-A CLOSED/9 field."""
import json

import numpy as np

import d4a_map9_leakage as d4


def measure():
    with d4._open_xsm(d4.FINAL / "initial_axial_track.xsm") as x:
        key = d4.read_array(x, x.root, "KEYFLX$ANIS", (3, d4.NR, d4.NZ), 1) - 1
        area = d4.read_array(x, x.root, "AREA2D", d4.NR, 2).astype(float)
        dz = d4.read_array(x, x.root, "VOL1D", d4.NZ, 2).astype(float)
        zones = d4.read_array(x, x.root, "MAT1D", d4.NZ, 1)
    np.testing.assert_array_equal(zones, np.repeat([1, 2, 3], 4))
    np.testing.assert_array_equal(dz, np.full(d4.NZ, 12.5))
    with d4._open_xsm(d4.MAP / "closed_axial.xsm") as x:
        raw = np.stack([np.frombuffer(x.read(offset, length), "<f8")
                        for offset, length, _ in d4.list_handles(x, x.root, "FLUX64", d4.NG)])
    scalar = raw[:, key[0]]
    face_end = key.size + d4.NR * (d4.NZ + 1)
    current = raw[:, key.size:face_end].reshape(d4.NG, d4.NR, d4.NZ + 1)
    # Index order is group, radial region, physical zone, cell within zone.
    shape = (d4.NG, d4.NR, 3, 4)
    physical = (np.diff(current, axis=2) * area[None, :, None]).reshape(shape)
    integrated_flux = (scalar * area[None, :, None] * dz).reshape(shape)
    coefficient = physical.sum(axis=(1, 3)) / integrated_flux.sum(axis=(1, 3))
    with d4._open_xsm(d4.MAP / "closed_snapshots.xsm") as x:
        stored = np.stack([d4.read_array(x, x.directory(offset), "SPOT-LEAK1D", d4.NG, 2)
                           for offset, _, _ in d4.list_handles(x, x.root, "FLUX", 3)], axis=1)
    np.testing.assert_array_equal(coefficient.astype(np.float32), stored)
    saved = json.loads((d4.ART / "d4a-map9-reassessment-20261121/leakage.json").read_text())["spot"]
    scale = 100 * saved["k"] / saved["fission_norm"]  # percentage of starting source
    direct = physical * scale
    assigned = coefficient[:, None, :, None] * integrated_flux * scale
    difference = assigned - direct
    # Within each group and zone this redistribution conserves the signed sum.
    # Half the absolute sum thus counts each reassigned quantity only once.
    np.testing.assert_allclose(difference.sum(axis=(1, 3)), 0, atol=1e-14)
    return {
        "signed_total_leakage_percent": float(direct.sum()),
        "redistribution_percentage_points": {
            "between_cells_after_summing_regions": float(abs(difference.sum(axis=1)).sum() / 2),
            "between_regions_after_summing_cells_in_zone": float(abs(difference.sum(axis=3)).sum() / 2),
            "retaining_all_cells_and_regions": float(abs(difference).sum() / 2),
        },
        "net_axial_loss_by_cell_percent_lower_to_upper": {
            "direct_face_divergence": direct.sum(axis=(0, 1)).ravel().tolist(),
            "zone_coefficient_times_local_flux": assigned.sum(axis=(0, 1)).ravel().tolist(),
        },
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, allow_nan=False))
