"""Freeze the group-1 source and read the SPOT CLOSED/20 angular operators once."""

from dataclasses import dataclass
import json

import numpy as np

from d4a_3d_reference_xs import MACRO, original_xs
from d4a_frozen_sn_scores import track_arrays
from d4a_map9_leakage import ART, NG, NR, NZ, _open_xsm, digest, list_handles, read_array


@dataclass
class Group1Input:
    source: np.ndarray          # (moment, radial region, layer); before multiplication by mn
    total: np.ndarray           # uncorrected axial total; (region, layer)
    self_scatter: np.ndarray    # uncorrected axial within-group moments; (moment, region, layer)
    basis: np.ndarray           # archived rank-two radial basis; (region, mode)
    mn: np.ndarray              # source moments to directions; (direction, moment)
    dn: np.ndarray              # directions to flux moments; (moment, direction)
    mu: np.ndarray
    angle_weight: np.ndarray
    area: np.ndarray
    height: np.ndarray
    zones: np.ndarray           # zero-based physical temperature zones
    wall_angles: np.ndarray     # (outgoing equation direction, incoming field direction)
    wall_region: int            # zero-based
    wall_perimeter_cm: float
    seed_moments: np.ndarray    # group-1 saved moments; (moment, region, layer)
    seed_current: np.ndarray    # group-1 signed saved current; (region, face)
    k: float
    checks: dict


def load_group1(work=ART / "d4a-wall-p1-20261121/map20"):
    """Freeze all fission at the converged k and field. Leave self scattering on the left."""
    state_file = work / "closed_axial.xsm"
    track_file = work / "initial_axial_track.xsm"
    macro_file = work / "initial_axial_macrolib.xsm"
    wall_file = work.parent / "wall_p1.dat"
    identity = json.loads((work / "comparison.json").read_text())
    inputs = {key: digest(path) for key, path in
              (("flux", state_file), ("track", track_file), ("macro", macro_file))}
    if (identity["converged_epoch"] != 20 or digest(MACRO) != inputs["macro"] or
            any(value != identity["inputs"][key]["sha256"] for key, value in inputs.items())):
        raise ValueError("The saved group-1 inputs differ from the CLOSED/20 receipt")
    wall_sha = digest(wall_file)
    if wall_sha != json.loads((work / "axial_bindings.json").read_text())["wall"]:
        raise ValueError("White wall differs from the CLOSED/20 binding")
    index, perimeter = wall_file.read_text().split()
    wall_region = int(index) - 1
    perimeter = float(perimeter)
    if wall_region != 126 or perimeter <= 0:
        raise ValueError("Unexpected wall geometry")

    geom, mu, weights, pl, count = track_arrays(track_file, expected_sn=8)
    key = geom["KEYFLX$ANIS"] - 1
    materials = geom["MATCOD"] - 1
    total, scatter, fission, _ = original_xs()
    # The actual group-1 scattering band has no incident group other than 1,
    # in any of the 18 mixtures or three retained angular moments.
    if np.any(scatter[:, 1:, 0, :]):
        raise ValueError("An off-group scattering transfer into group 1 requires a new source evaluation")
    with _open_xsm(state_file) as x:
        rank = read_array(x, x.root, "SPOT-X-RANK", NG, 1)
        np.testing.assert_array_equal(rank, np.full(NG, 2))
        k = read_array(x, x.root, "SPOT-KEFF64", 1, 4).item()
        if k != identity["keff"]:
            raise ValueError("Inconsistent saved eigenvalue")
        basis = read_array(x, x.root, "SPOT-X-BASIS", (NG, 2, NR), 2)[0].T.astype(float)
        scalar = np.empty((NG, NR, NZ))
        for g, (address, words, kind) in enumerate(list_handles(x, x.root, "FLUX64", NG)):
            if (words, kind) != (2 * count, 4):
                raise ValueError("Invalid saved field")
            field = np.frombuffer(x.read(address, words), "<f8")
            scalar[g] = field[key[0]]
            if g == 0:
                seed_moments = field[key]
                start = key.size
                seed_current = field[start:start + NR*(NZ + 1)].reshape(NR, NZ + 1)
        addr, words, kind = list_handles(x, x.root, "SOUR", NG)[0]
        if (words, kind) != (count, 2):
            raise ValueError("Invalid archived source")
        archived = np.frombuffer(x.read(addr, words), "<f4")[key]

    # F[m,h,g] is assembled from all 32 chi and nu-sigma-f pairs.
    source = np.zeros_like(seed_moments)
    for mix in np.unique(materials):
        cells = materials == mix
        source[0, cells] = (fission[mix, :, 0] @ scalar[:, cells]) / k
    own_fission = fission[materials, 0, 0] * scalar[0] / k
    if not np.isfinite(source).all() or np.min(source) < 0:
        raise ValueError("Invalid frozen source")
    np.testing.assert_array_equal(archived[1:], source[1:])
    max_archived_error = np.max(abs(source - archived)) / np.max(source[0])
    if max_archived_error > np.finfo(np.float32).eps:
        raise ValueError("Rebuilt final-coordinate source disagrees with the saved single-precision source")
    mn = pl * (np.array([1., 3., 5.]) / 2.)
    dn = pl.T * weights
    wall_angles = np.outer(mu / np.sum(weights * mu ** 2),
                           weights * mu * np.sqrt(1. - mu ** 2)) / np.pi
    # Pairing the signed SN8 directions leaves the scalar particle equation unchanged.
    np.testing.assert_allclose(weights @ wall_angles, np.zeros_like(mu), rtol=0, atol=1e-16)
    volume = geom["VOLUME"].astype(float)
    integrated = np.sum(volume * source[0])
    checks = dict(source_convention="All-group fission frozen on CLOSED/20 FLUX64 at its k, "
                  "including group 1. Off-group scattering into group 1 is identically zero. "
                  "Within-group P0/P1/P2 scattering acts on the solved field.",
                  source_integral=float(integrated),
                  frozen_group1_fission_integral=float(np.sum(volume * own_fission)),
                  frozen_group1_fission_fraction=float(np.sum(volume * own_fission) / integrated),
                  max_difference_to_stored_source_over_peak=float(max_archived_error),
                  relative_l2_to_stored_source=float(np.linalg.norm(source-archived) / np.linalg.norm(source)),
                  max_absolute_wall_scalar_moment=float(np.max(abs(weights @ wall_angles))),
                  inputs_sha256={**inputs, "wall": wall_sha})
    return Group1Input(source=source, total=total[materials, 0], self_scatter=scatter[materials, 0, 0, :].transpose(2, 0, 1),
                       basis=basis, mn=mn, dn=dn, mu=mu, angle_weight=weights,
                       area=geom["AREA2D"].astype(float), height=geom["VOL1D"].astype(float),
                       zones=geom["MAT1D"] - 1, wall_angles=wall_angles, wall_region=wall_region,
                       wall_perimeter_cm=perimeter, seed_moments=seed_moments, seed_current=seed_current,
                       k=k, checks=checks)


if __name__ == "__main__":
    print(json.dumps(load_group1().checks, indent=2, allow_nan=False))
