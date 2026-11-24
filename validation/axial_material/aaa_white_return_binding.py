"""Assemble frozen AAA group equations without factorization or a transport solve."""

from dataclasses import dataclass
from hashlib import sha256
import json
from types import MappingProxyType

import numpy as np

import prepare_rank1_cache_memory_dedup_file_snapshot_native_angular_capture as capture


ARCHIVE = capture.OUT / "AAA"
NG, NZ, NA = 370, 48, 32


@dataclass(frozen=True)
class Group:
    number: int
    field_sha256: str
    field: MappingProxyType


def read_group(number):
    """Read the last angular capture for this group on the corrected native baseline."""
    if type(number) is not int or not 1 <= number <= NG:
        raise ValueError("Expected a 1-based AAA energy group from 1 through 370")
    raw = (ARCHIVE / f"angular_field_g{number:03d}.bin").read_bytes()
    header = np.frombuffer(raw, "<i4", count=8, offset=8)
    with (ARCHIVE / "angular_capture.bin").open("rb") as stream:
        if stream.read(8) != b"AXCAP002":
            raise ValueError("Unexpected native capture")
        dims = np.frombuffer(stream.read(44), "<i4").tolist()
        if dims != [NG, 1800, NZ, NA, 8, 3, 24, 3, 469, 326, 7884]:
            raise ValueError("Expected the full 370-group AAA angular capture")
        # Terminal metadata precede 370 records of context and two published fields.
        stream.seek(36 + 56 + 16 + 16 + 48 + (number - 1) * (36 + 16 * dims[1]), 1)
        context = np.frombuffer(stream.read(36), "<i4")
    if (raw[:8] != b"AXCFD001" or context[0] != number or context[1] != context[4]
            or context[2:4].tolist() != [3, 1] or not np.array_equal(header[:4], context[:4])
            or header[4:7].tolist() != dims[8:]):
        raise ValueError("Field does not match the original final angular call")
    words = {}
    offset = 40
    for name, dtype, size in zip(("integer", "single", "double"), ("<i4", "<f4", "<f8"), dims[8:]):
        words[name] = np.frombuffer(raw, dtype, count=size, offset=offset)
        offset += size * np.dtype(dtype).itemsize
    if offset != len(raw) or not all(np.isfinite(a).all() for a in words.values()):
        raise ValueError("Invalid frozen field")
    field = capture.unpack(words, dims[6])
    if (not np.all(field["vol1d"] == 3.125) or not np.all(field["ncode"] == 1)
            or np.any(field["zcode"]) or field["white_row"].item() != 1
            or field["ischm"].item() != 1 or field["lfixup"].item() != 0):
        raise ValueError("Expected the 150 cm, 48-layer, rank-one vacuum-ended AAA baseline")
    return Group(number, sha256(raw).hexdigest(), MappingProxyType(field))


def _assemble(field, weak_wall):
    """A frozen signed wall density has a minus sign on the RHS of the native rows."""
    h = field["vol1d"].astype(np.float64)
    mu = field["mu"].astype(np.float64)
    positive, negative = mu > 0, mu < 0
    index = np.arange(NA)
    k = np.zeros((NA, NA, NZ))
    k[index, index] = field["total_projected"][0, 0]
    source = np.zeros((NA, NZ))
    for ell in range(3):
        mn = field["mn"][:, ell]
        k -= mn[:, None, None] * field["scat_projected"][0, 0, ell] * field["dn"][ell, :, None]
        source += mn[:, None] * field["source_projected"][ell, :, 0]
    k += (field["mn"][:, 0, None, None] * field["radial_projected"][0, 0]
          * field["dn"][0, :, None])
    if weak_wall is None:
        k += field["white_mode"].item() * field["white_angle"][:, :, None]
    elif weak_wall.shape != (NA, NZ) or not np.isfinite(weak_wall).all():
        raise ValueError("Expected a finite signed modal wall density on the native angles and layers")

    half = 0.5 * h * k
    forward, backward = half.copy(), half.copy()
    streaming = mu[:, None] * field["mass"].item()
    forward[index, index] += streaming
    backward[index, index] -= streaming
    blocks = np.zeros((3, NA, NA, NZ + 1))
    lower, diagonal, upper = blocks
    lower[positive, :, 1:] = backward[positive]
    diagonal[positive, :, 1:] = forward[positive]
    diagonal[negative, :, :-1] = backward[negative]
    upper[negative, :, :-1] = forward[negative]
    for indices, face in ((index[positive], 0), (index[negative], -1)):
        diagonal[indices, indices, face] = 1.
        diagonal[indices, field["opposite"][indices] - 1, face] = -0.
    rhs = np.zeros((NA, NZ + 1))
    volume_rhs = h * source
    if weak_wall is not None:
        volume_rhs -= h * weak_wall
    rhs[positive, 1:] = volume_rhs[positive]
    rhs[negative, :-1] = volume_rhs[negative]
    return blocks, rhs


def assemble(group, mode="legacy", *, response=None):
    """Return fresh lower/diagonal/upper blocks and RHS for this frozen native call.

    The measured mode represents a wall evaluated on the saved group source and
    field. A dynamic scattering solve would have to update or couple that source.
    This offline assembly owns no factors and cannot reuse the legacy factor cache.
    """
    if not isinstance(group, Group):
        raise ValueError("Expected a corrected AAA capture from read_group")
    original = read_group(group.number)
    if original.field_sha256 != group.field_sha256:
        raise ValueError("Frozen group field identity mismatch")
    if mode == "legacy":
        if response is not None:
            raise ValueError("Unexpected response on the original wall branch")
        return _assemble(original.field, None)
    if mode != "geometric":
        raise ValueError("Expected legacy or geometric wall mode")
    if response is None or isinstance(response, np.ndarray):
        raise ValueError("A verified target-grid wall response is required")
    from aaa_white_return_replay import verified_wall
    weak_wall = verified_wall(original, response)
    if not isinstance(weak_wall, np.ndarray) or weak_wall.dtype != np.dtype("<f8"):
        raise ValueError("Measured response must return a float64 projected signed wall density")
    return _assemble(original.field, weak_wall)


def native_blocks(number):
    raw = (ARCHIVE / f"angular_collision_g{number:03d}.bin").read_bytes()
    header = np.frombuffer(raw, "<i4", count=8, offset=8)
    if raw[:8] != b"AXCBL001" or header[0] != number or header[4:].tolist() != [NA, NZ + 1, 1, 0]:
        raise ValueError("Unexpected native block record")
    return np.frombuffer(raw, "<f8", offset=40).reshape(3, NZ + 1, NA, NA).transpose(0, 3, 2, 1)


def relative_row_defect(blocks, rhs, face):
    adjacent = np.zeros((3, NA, NZ + 1))
    adjacent[0, :, 1:] = face[:, :-1]
    adjacent[1] = face
    adjacent[2, :, :-1] = face[:, 1:]
    action = np.einsum("bijz,bjz->iz", blocks, adjacent)
    scale = np.einsum("bijz,bjz->iz", np.abs(blocks), np.abs(adjacent)) + np.abs(rhs)
    defect = np.abs(action - rhs)
    if np.any((scale == 0) & (defect != 0)):
        raise ValueError("Nonzero residual at zero scale")
    return float(np.divide(defect, scale, out=np.zeros_like(defect), where=scale > 0).max())


def audit():
    """Exercise the original branch, an internal signed-wall control, and rollback."""
    words = 0
    legacy_max = control_max = 0.0
    for number in range(1, NG + 1):
        group = read_group(number)
        field = group.field
        legacy, rhs = assemble(group)
        native = native_blocks(number)
        if not np.array_equal(legacy.view("<u8"), native.view("<u8")):
            raise ValueError(f"Group {number} original matrix differs from the native block capture")
        face, cell = field["face"][:, 0], field["cell"][:, 0]
        # Project the three actual regional source moments in the same radial order
        # as the corrected kernel, independently of the saved modal RHS.
        projected = np.zeros((3, NZ))
        for region, w in enumerate(field["weight"]):
            active = field["mat"][:, region] != 0
            modal_weight = w * float(field["basis"][region, 0])
            regional_source = field["qext"][0, :, :, region]
            projected[:, active] += modal_weight * regional_source[:, active]
        if not np.array_equal(projected.view("<u8"), field["source_projected"][:, :, 0].view("<u8")):
            raise ValueError(f"Group {number} regional source fails native modal projection")
        average = 0.5 * (face[:, :-1] + face[:, 1:])
        if not np.array_equal(cell.view("<u8"), average.view("<u8")):
            raise ValueError(f"Group {number} native angular traces fail the diamond identity")
        legacy_max = max(legacy_max, relative_row_defect(legacy, rhs, face))

        # Exercise the signed RHS port with a known wall, independently of any new
        # response measurement. Freeze exactly the local term on the archived field.
        weak_local = (field["white_mode"].item() * field["white_angle"]) @ cell
        bulk, moved_rhs = _assemble(field, weak_local)
        if np.array_equal(bulk, legacy) or np.array_equal(moved_rhs, rhs):
            raise ValueError(f"Group {number} old-wall substitution control is insensitive")
        positive = field["mu"] > 0
        if (np.any(bulk[:, positive, :, 0] != native[:, positive, :, 0])
                or np.any(bulk[:, ~positive, :, -1] != native[:, ~positive, :, -1])
                or np.any(moved_rhs[positive, 0]) or np.any(moved_rhs[~positive, -1])):
            raise ValueError("Wall substitution changed axial vacuum boundary equations")
        # Each interior row loses exactly one half wall block per touching face.
        # Subtraction in the reconstructed full block permits floating-point roundoff.
        half_wall = (0.5 * field["vol1d"].astype(np.float64)
                     * (field["white_mode"].item() * field["white_angle"])[:, :, None])
        for b, angles, layers in ((0, positive, slice(1, None)), (1, positive, slice(1, None)),
                                  (1, ~positive, slice(None, -1)), (2, ~positive, slice(None, -1))):
            old = native[b, angles, :, layers]
            new = bulk[b, angles, :, layers]
            wall = half_wall[angles]
            bound = 12 * np.finfo(np.float64).eps * (np.abs(old) + np.abs(new) + np.abs(wall))
            if np.any(np.abs((old - new) - wall) > bound):
                raise ValueError(f"Group {number} substitution changed a bulk coefficient")
        # No new coupling between nonadjacent axial faces is attached to the bulk factors.
        if np.any(bulk[0, ~positive]) or np.any(bulk[2, positive]):
            raise ValueError("Unexpected entries outside diamond streaming support")
        expected_rhs = rhs.copy()
        decrement = field["vol1d"].astype(np.float64) * weak_local
        expected_rhs[positive, 1:] -= decrement[positive]
        expected_rhs[~positive, :-1] -= decrement[~positive]
        if not np.array_equal(expected_rhs.view("<u8"), moved_rhs.view("<u8")):
            raise ValueError(f"Group {number} wall RHS sign, scaling or location differs")
        control_max = max(control_max, relative_row_defect(bulk, moved_rhs, face))

        restored, restored_rhs = assemble(group, "legacy")
        if (not np.array_equal(native.view("<u8"), restored.view("<u8"))
                or not np.array_equal(rhs.view("<u8"), restored_rhs.view("<u8"))):
            raise ValueError(f"Group {number} wall rollback failed")
        words += native.size
    if max(legacy_max, control_max) > 1e-12:
        raise ValueError("Native row residual exceeds the frozen-field comparison tolerance")

    example = read_group(1)
    for mode, response in (("geometric", None), ("geometric", np.zeros((NA, NZ))),
                           ("legacy", object()), ("unrecognized", None)):
        try:
            assemble(example, mode, response=response)
        except ValueError:
            continue
        raise ValueError("Unbound or incompatible wall selection accepted")
    return dict(groups=NG, matching_native_float64_words=words, native_equations=NG * (NZ + 1) * NA,
                matching_diamond_cells=NG * NZ * NA, legacy_max_relative_row_defect=legacy_max,
                frozen_local_wall_control_max_relative_row_defect=control_max,
                original_rhs_and_blocks_restored_groups=NG, rejected_unbound_selections=4)


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
