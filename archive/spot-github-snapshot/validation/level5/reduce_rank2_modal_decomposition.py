#!/usr/bin/env python3
"""Reduce the sealed rank-2 response through exact nested POD projectors.

This is a local archived-data reducer.  It performs no transport operation.
Stored binary32 inputs are first checked as exact promotions, then lifted to
``Fraction`` for the projector and direct-leakage identities.  A separate
binary32 path replays the production SPOLE1 accumulation order.
"""

from __future__ import annotations

from array import array
import csv
from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path
import re
import struct
import sys
from typing import Iterable, Sequence


NGROUP = 370
NUNKNOWN = 1992
NRADIAL = 8
NFLOOR = 60
NFACE = NFLOOR + 1
NSNAPSHOT = 3
NAXIAL_CELL = NRADIAL * NFLOOR
LL4 = 1440
LL5 = NRADIAL * NFACE
BOUNDARY_COUNT = NUNKNOWN - LL4 - LL5
FIELDS = ("flux", "source", "current")
BRANCHES = ("rank1", "rank2")
COUPLED_GATE = 5.0e-7

NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")

GEOMETRY_HEADER = (
    "region", "radial", "floor", "key", "material", "snapshot",
    "area", "dz", "volume",
)
BASIS_HEADER = (
    "group", "region", "area", "b1_rank1", "b1_rank2", "b2_rank2",
)
POD_META_HEADER = (
    "group", "nmode_rank1", "nmode_rank2",
    "coeff_rank1_1", "coeff_rank1_2", "coeff_rank1_3",
    "coeff_rank2_1_1", "coeff_rank2_1_2", "coeff_rank2_1_3",
    "coeff_rank2_2_1", "coeff_rank2_2_2", "coeff_rank2_2_3",
    "sigma_rank1_1", "sigma_rank1_2", "sigma_rank1_3",
    "sigma_rank2_1", "sigma_rank2_2", "sigma_rank2_3",
    "rec_err_rank1", "rec_err_rank2", "ortho_rank1", "ortho_rank2",
)
SYSTEM_COMMON_HEADER = (
    "group", "record", "index1", "index2", "rank1", "rank2",
)
UNKNOWNS_HEADER = (
    "group", "unknown", "segment", "local", "flux_rank1", "flux_rank2",
    "source_rank1", "source_rank2",
)
ARCHIVE_CELLS_HEADER = (
    "snapshot", "group", "region", "volume", "previous_phi", "rank1_phi",
    "rank2_phi",
)
LEAKAGE_HEADER = ("snapshot", "group", "previous", "rank1", "rank2")
ANCHORS_HEADER = ("branch", "record", "storage", "value")

BASIS_GATE_HEADER = (
    "group", "count", "rank1_norm2", "rank2_prefix1_norm2", "cross",
    "span_gap", "projector_distance2", "gram2_det",
)
FIELD_BLOCK_HEADER = (
    "field", "axial_index", "group", "count", "total_norm2",
    "common_b1_norm2", "added_b2_norm2", "outside_b2_norm2",
)
FIELD_GLOBAL_HEADER = (
    "field", "block_count", "count", "total_norm2", "common_b1_norm2",
    "added_b2_norm2", "outside_b2_norm2", "common_b1_fraction",
    "added_b2_fraction", "outside_b2_fraction", "classification",
)
LEAKAGE_COMPONENTS_HEADER = (
    "snapshot", "group", "n_rank1", "d_rank1", "n_rank2", "d_rank2",
    "l_rank1_exact", "l_rank2_exact", "l_rank1_stored", "l_rank2_stored",
    "delta_exact", "common_b1", "added_b2", "outside_b2",
    "publication_order", "delta_stored", "closure",
)
LEAKAGE_SUMMARY_HEADER = (
    "rank1_rleak", "rank2_rleak", "rank1_max_snapshot", "rank1_max_group",
    "rank2_max_snapshot", "rank2_max_group", "cross_max_snapshot",
    "cross_max_group", "cross_max_abs", "rank2_location_rank1_error",
    "rank2_location_rank2_error", "rank2_location_common_b1",
    "rank2_location_added_b2", "rank2_location_outside_b2",
    "rank2_location_publication_order", "largest_algebraic_component",
)
RESIDUAL_REPLAY_HEADER = (
    "rank", "r_rho", "r_leak", "r_phi", "leak_delta", "leak_scale",
    "phi_scale", "phi_dot", "phi_current_norm2", "phi_previous_norm2",
    "phi_residual2", "coupled_gate",
)
CLASSIFICATION_HEADER = ("quantity", "classification")

INPUTS = (
    "geometry.tsv", "basis.tsv", "pod_meta.tsv", "system_common.tsv",
    "unknowns.tsv", "archive_cells.tsv", "leakage.tsv", "anchors.tsv",
)
OUTPUTS = (
    "basis_gate.tsv", "field_block.tsv", "field_global.tsv",
    "leakage_components.tsv", "leakage_summary.tsv", "residual_replay.tsv",
    "classification.tsv",
)


@dataclass(frozen=True)
class Geometry:
    region: int
    radial: int
    floor: int
    key: int
    material: int
    snapshot: int
    area32: float
    dz32: float
    volume32: float


@dataclass(frozen=True)
class Projector:
    weights: tuple[Fraction, ...]
    rank1: tuple[Fraction, ...]
    prefix1: tuple[Fraction, ...]
    added2: tuple[Fraction, ...]
    prefix1_norm2: Fraction
    added2_norm2: Fraction


@dataclass
class FieldStore:
    flux1: array
    flux2: array
    source1: array
    source2: array
    current1: array
    current2: array


@dataclass(frozen=True)
class ArchiveCell:
    volume: float
    previous: float
    rank1: float
    rank2: float


@dataclass(frozen=True)
class LeakageRow:
    previous: float
    rank1: float
    rank2: float


@dataclass(frozen=True)
class LeakageExact:
    snapshot: int
    group: int
    n1: Fraction
    d1: Fraction
    n2: Fraction
    d2: Fraction
    l1: Fraction
    l2: Fraction
    stored1: Fraction
    stored2: Fraction
    delta: Fraction
    components: tuple[Fraction, Fraction, Fraction]
    publication: Fraction
    delta_stored: Fraction
    closure: Fraction


@dataclass(frozen=True)
class PhiReplay:
    scale: float
    dot: float
    current_norm2: float
    previous_norm2: float
    residual2: float
    residual: float


def fail(message: str) -> None:
    raise SystemExit(f"reduce_rank2_modal_decomposition: {message}")


def canonical_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        fail(f"{label} is not a nonempty regular file")
    final = b""
    with path.open("rb") as stream:
        for payload in iter(lambda: stream.read(1024 * 1024), b""):
            if b"\r" in payload:
                fail(f"{label} has noncanonical line endings")
            final = payload[-1:]
    if final != b"\n":
        fail(f"{label} has noncanonical line endings")


def strict_rows(path: Path, expected_header: tuple[str, ...], label: str):
    canonical_regular(path, label)
    with path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = tuple(next(reader))
        except StopIteration:
            fail(f"{label} is empty")
        if header != expected_header:
            fail(f"{label} header differs: {header!r}")
        for line, fields in enumerate(reader, 2):
            if len(fields) != len(expected_header):
                fail(f"{label}:{line}: wrong field count")
            yield line, fields


def integer(text: str, label: str) -> int:
    if text != text.strip() or re.fullmatch(r"[-+]?\d+", text) is None:
        fail(f"{label}: invalid integer {text!r}")
    value = int(text)
    if not -(2**31) <= value < 2**31:
        fail(f"{label}: integer outside i32")
    return value


def parsed_float(text: str, label: str) -> float:
    token = text.strip()
    if NUMBER.fullmatch(token) is None:
        fail(f"{label}: invalid floating value {text!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        fail(f"{label}: non-finite floating value")
    return value


def real32(text: str, label: str) -> float:
    value = parsed_float(text, label)
    try:
        promoted = struct.unpack(">f", struct.pack(">f", value))[0]
    except OverflowError:
        fail(f"{label}: value is not representable as binary32")
    if bits64(value) != bits64(float(promoted)):
        fail(f"{label}: value is not an exact binary32 promotion")
    return value


def real64(text: str, label: str) -> float:
    return parsed_float(text, label)


def bits32(value: float) -> bytes:
    try:
        return struct.pack(">f", value)
    except OverflowError:
        fail("non-finite or overflowing binary32 comparison")


def bits64(value: float) -> bytes:
    return struct.pack(">d", value)


def exact32(value: float) -> Fraction:
    return Fraction.from_float(value)


def dot(
    weights: Sequence[Fraction], left: Sequence[Fraction],
    right: Sequence[Fraction],
) -> Fraction:
    return sum(
        (w * x * y for w, x, y in zip(weights, left, right, strict=True)),
        Fraction(0),
    )


def project(
    weights: Sequence[Fraction], direction: Sequence[Fraction],
    norm2: Fraction, vector: Sequence[Fraction],
) -> tuple[Fraction, ...]:
    coordinate = dot(weights, direction, vector) / norm2
    return tuple(coordinate * value for value in direction)


def public_fraction(value: Fraction, label: str) -> str:
    try:
        result = float(value)
    except OverflowError:
        fail(f"{label}: exact value cannot be published as binary64")
    return public_float(result, label)


def public_float(value: float, label: str) -> str:
    if not math.isfinite(value):
        fail(f"{label}: non-finite publication value")
    return f"{value:.17e}"


def f32(value: float, label: str) -> float:
    try:
        result = struct.unpack(">f", struct.pack(">f", value))[0]
    except OverflowError:
        fail(f"{label}: binary32 operation overflowed")
    if not math.isfinite(result):
        fail(f"{label}: non-finite binary32 operation")
    return result


def f32_add(left: float, right: float, label: str) -> float:
    return f32(left + right, label)


def f32_sub(left: float, right: float, label: str) -> float:
    return f32(left - right, label)


def f32_mul(left: float, right: float, label: str) -> float:
    return f32(left * right, label)


def f32_div(left: float, right: float, label: str) -> float:
    if right == 0.0:
        fail(f"{label}: binary32 division by zero")
    return f32(left / right, label)


def flat_cell(group: int, axial: int, radial: int, axial_count: int) -> int:
    return ((group - 1) * axial_count + (axial - 1)) * NRADIAL + radial - 1


def read_geometry(path: Path) -> tuple[
    tuple[Geometry, ...], tuple[float, ...], tuple[float, ...], tuple[int, ...],
]:
    rows: list[Geometry] = []
    for line, fields in strict_rows(path, GEOMETRY_HEADER, "geometry.tsv"):
        values = [integer(fields[i], f"geometry.tsv:{line}:{GEOMETRY_HEADER[i]}")
                  for i in range(6)]
        item = Geometry(
            *values,
            real32(fields[6], f"geometry.tsv:{line}:area"),
            real32(fields[7], f"geometry.tsv:{line}:dz"),
            real32(fields[8], f"geometry.tsv:{line}:volume"),
        )
        rows.append(item)
    if len(rows) != NAXIAL_CELL:
        fail(f"geometry.tsv row count is {len(rows)}, expected {NAXIAL_CELL}")

    area_by_radial: list[float | None] = [None] * NRADIAL
    dz_by_floor: list[float | None] = [None] * NFLOOR
    snapshot_by_floor: list[int | None] = [None] * NFLOOR
    keys: set[int] = set()
    for expected_region, item in enumerate(rows, 1):
        radial = (expected_region - 1) // NFLOOR + 1
        floor = (expected_region - 1) % NFLOOR + 1
        if (item.region, item.radial, item.floor) != (expected_region, radial, floor):
            fail("geometry.tsv is not the canonical region/radial/floor product")
        expected_key = 1 + 3 * (expected_region - 1)
        if item.key != expected_key or item.key > LL4:
            fail(f"geometry.tsv:{expected_region + 1}: scalar key differs")
        if item.key in keys:
            fail("geometry.tsv has duplicate scalar keys")
        keys.add(item.key)
        if not 1 <= item.material <= 24 or not 1 <= item.snapshot <= NSNAPSHOT:
            fail(f"geometry row {expected_region} is not one active physical cell")
        if item.area32 <= 0.0 or item.dz32 <= 0.0 or item.volume32 <= 0.0:
            fail(f"geometry row {expected_region} has nonpositive measure")
        previous_area = area_by_radial[radial - 1]
        if previous_area is None:
            area_by_radial[radial - 1] = item.area32
        elif bits32(previous_area) != bits32(item.area32):
            fail(f"geometry radial area changes at radial region {radial}")
        previous_dz = dz_by_floor[floor - 1]
        if previous_dz is None:
            dz_by_floor[floor - 1] = item.dz32
        elif bits32(previous_dz) != bits32(item.dz32):
            fail(f"geometry floor height changes at floor {floor}")
        previous_snapshot = snapshot_by_floor[floor - 1]
        if previous_snapshot is None:
            snapshot_by_floor[floor - 1] = item.snapshot
        elif previous_snapshot != item.snapshot:
            fail(f"geometry snapshot changes across radial cells at floor {floor}")
        expected_volume = f32_mul(item.area32, item.dz32, "geometry volume")
        if bits32(expected_volume) != bits32(item.volume32):
            fail(f"geometry stored volume bits do not equal area*dz at row {expected_region}")
    if set(snapshot_by_floor) != set(range(1, NSNAPSHOT + 1)):
        fail("geometry does not use exactly three snapshots")
    if any(value is None for value in (*area_by_radial, *dz_by_floor, *snapshot_by_floor)):
        fail("geometry census is incomplete")
    return (
        tuple(rows), tuple(value for value in area_by_radial if value is not None),
        tuple(value for value in dz_by_floor if value is not None),
        tuple(value for value in snapshot_by_floor if value is not None),
    )


def read_pod_meta(path: Path) -> None:
    coeff_names = POD_META_HEADER[3:12]
    sigma_names = POD_META_HEADER[12:18]
    tail_names = POD_META_HEADER[18:]
    count = 0
    for line, fields in strict_rows(path, POD_META_HEADER, "pod_meta.tsv"):
        count += 1
        group = integer(fields[0], f"pod_meta.tsv:{line}:group")
        if group != count:
            fail("pod_meta.tsv groups are not canonical")
        if integer(fields[1], f"pod_meta.tsv:{line}:nmode_rank1") != 1:
            fail(f"pod_meta.tsv group {group} rank-1 mode count differs")
        if integer(fields[2], f"pod_meta.tsv:{line}:nmode_rank2") != 2:
            fail(f"pod_meta.tsv group {group} rank-2 mode count differs")
        for offset, name in enumerate(coeff_names, 3):
            real32(fields[offset], f"pod_meta.tsv:{line}:{name}")
        sigmas = [
            real64(fields[offset], f"pod_meta.tsv:{line}:{name}")
            for offset, name in enumerate(sigma_names, 12)
        ]
        for branch_start in (0, 3):
            values = sigmas[branch_start:branch_start + 3]
            if any(value <= 0.0 for value in values) or not (
                values[0] >= values[1] >= values[2]
            ):
                fail(f"pod_meta.tsv group {group} has invalid singular values")
        for offset, name in enumerate(tail_names, 18):
            if real64(fields[offset], f"pod_meta.tsv:{line}:{name}") < 0.0:
                fail(f"pod_meta.tsv group {group} has negative diagnostic")
    if count != NGROUP:
        fail(f"pod_meta.tsv row count is {count}, expected {NGROUP}")


def expected_system_keys() -> list[tuple[str, int, int]]:
    result = [("txsc", mix, 0) for mix in range(25)]
    result.extend(("s0xsc", mix, anis) for mix in range(25) for anis in range(1, 4))
    result.extend(("radial", region, snapshot)
                  for region in range(1, NRADIAL + 1)
                  for snapshot in range(1, NSNAPSHOT + 1))
    return result


def read_system_common(path: Path) -> None:
    product = expected_system_keys()
    wanted = [(group, *key) for group in range(1, NGROUP + 1) for key in product]
    count = 0
    for line, fields in strict_rows(
        path, SYSTEM_COMMON_HEADER, "system_common.tsv"
    ):
        if count >= len(wanted):
            fail("system_common.tsv has excess rows")
        group = integer(fields[0], f"system_common.tsv:{line}:group")
        record = fields[1]
        index1 = integer(fields[2], f"system_common.tsv:{line}:index1")
        index2 = integer(fields[3], f"system_common.tsv:{line}:index2")
        if (group, record, index1, index2) != wanted[count]:
            fail(f"system_common.tsv:{line}: noncanonical key/order")
        rank1 = real32(fields[4], f"system_common.tsv:{line}:rank1")
        rank2 = real32(fields[5], f"system_common.tsv:{line}:rank2")
        if bits32(rank1) != bits32(rank2):
            fail(f"system common record differs between branches at line {line}")
        count += 1
    if count != len(wanted):
        fail(f"system_common.tsv row count is {count}, expected {len(wanted)}")


def read_basis(
    path: Path, area32: tuple[float, ...],
) -> tuple[tuple[Projector, ...], list[list[str]]]:
    raw: list[tuple[int, int, float, float, float, float]] = []
    for line, fields in strict_rows(path, BASIS_HEADER, "basis.tsv"):
        group = integer(fields[0], f"basis.tsv:{line}:group")
        region = integer(fields[1], f"basis.tsv:{line}:region")
        raw.append((
            group, region,
            real32(fields[2], f"basis.tsv:{line}:area"),
            real32(fields[3], f"basis.tsv:{line}:b1_rank1"),
            real32(fields[4], f"basis.tsv:{line}:b1_rank2"),
            real32(fields[5], f"basis.tsv:{line}:b2_rank2"),
        ))
    if len(raw) != NGROUP * NRADIAL:
        fail(f"basis.tsv row count is {len(raw)}, expected {NGROUP * NRADIAL}")

    projectors: list[Projector] = []
    rows: list[list[str]] = []
    position = 0
    for group in range(1, NGROUP + 1):
        block = raw[position:position + NRADIAL]
        position += NRADIAL
        if [(item[0], item[1]) for item in block] != [
            (group, region) for region in range(1, NRADIAL + 1)
        ]:
            fail("basis.tsv is not the canonical group/region product")
        if any(bits32(item[2]) != bits32(area32[item[1] - 1]) for item in block):
            fail(f"basis/geometry radial areas differ in group {group}")
        weights = tuple(exact32(item[2]) for item in block)
        old = tuple(exact32(item[3]) for item in block)
        prefix = tuple(exact32(item[4]) for item in block)
        second = tuple(exact32(item[5]) for item in block)
        old_norm = dot(weights, old, old)
        prefix_norm = dot(weights, prefix, prefix)
        cross = dot(weights, old, prefix)
        if old_norm <= 0 or prefix_norm <= 0:
            fail(f"group {group} has singular rank-1 Gram matrix")
        span_gap = old_norm * prefix_norm - cross * cross
        projector_distance = Fraction(2) - (
            Fraction(2) * cross * cross / (old_norm * prefix_norm)
        )
        if span_gap != 0 or projector_distance != 0:
            fail(f"group {group} common-P1 projector gate failed")
        try:
            pivot = next(i for i, value in enumerate(old) if value != 0)
        except StopIteration:
            fail(f"group {group} rank-1 basis is zero")
        scale = prefix[pivot] / old[pivot]
        if scale == 0 or any(prefix[i] != scale * old[i] for i in range(NRADIAL)):
            fail(f"group {group} first-prefix spans differ")
        for i in range(NRADIAL):
            for j in range(i + 1, NRADIAL):
                if old[i] * prefix[j] - old[j] * prefix[i] != 0:
                    fail(f"group {group} has nonzero common-span minor")

        prefix_second = dot(weights, prefix, second)
        second_norm = dot(weights, second, second)
        gram2_det = prefix_norm * second_norm - prefix_second * prefix_second
        if gram2_det <= 0:
            fail(f"group {group} has singular rank-2 Gram matrix")
        coordinate = prefix_second / prefix_norm
        added = tuple(second[i] - coordinate * prefix[i] for i in range(NRADIAL))
        added_norm = dot(weights, added, added)
        if added_norm <= 0 or prefix_norm * added_norm != gram2_det:
            fail(f"group {group} rank-2 Gram determinant proof failed")
        if dot(weights, prefix, added) != 0:
            fail(f"group {group} exact Gram-Schmidt gate failed")
        projector = Projector(
            weights, old, prefix, added, prefix_norm, added_norm,
        )

        # Check both common-P1 equality and P1 P2 = P1 on a full coordinate
        # basis.  These are exact rational operator identities.
        for coordinate_index in range(NRADIAL):
            unit = tuple(
                Fraction(1 if i == coordinate_index else 0)
                for i in range(NRADIAL)
            )
            old_piece = project(weights, old, old_norm, unit)
            common_piece = project(weights, prefix, prefix_norm, unit)
            if old_piece != common_piece:
                fail(f"group {group} common-P1 operator gate failed")
            added_piece = project(weights, added, added_norm, unit)
            p2_unit = tuple(common_piece[i] + added_piece[i] for i in range(NRADIAL))
            if project(weights, prefix, prefix_norm, p2_unit) != common_piece:
                fail(f"group {group} P1P2=P1 gate failed")
        projectors.append(projector)
        rows.append([
            str(group), str(NRADIAL),
            public_fraction(old_norm, f"basis group {group} rank1_norm2"),
            public_fraction(prefix_norm, f"basis group {group} prefix_norm2"),
            public_fraction(cross, f"basis group {group} cross"),
            public_fraction(span_gap, f"basis group {group} span_gap"),
            public_fraction(projector_distance, f"basis group {group} projector distance"),
            public_fraction(gram2_det, f"basis group {group} gram2 determinant"),
        ])
    return tuple(projectors), rows


def new_field_store() -> FieldStore:
    scalar_count = NGROUP * NFLOOR * NRADIAL
    current_count = NGROUP * NFACE * NRADIAL
    return FieldStore(
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * current_count,
        array("f", [0.0]) * current_count,
    )


def read_unknowns(
    path: Path, geometry: tuple[Geometry, ...],
) -> FieldStore:
    store = new_field_store()
    key_to_geometry = {item.key: item for item in geometry}
    selected_scalar = 0
    selected_current = 0
    count = 0
    for line, fields in strict_rows(path, UNKNOWNS_HEADER, "unknowns.tsv"):
        group = integer(fields[0], f"unknowns.tsv:{line}:group")
        unknown = integer(fields[1], f"unknowns.tsv:{line}:unknown")
        expected_group = count // NUNKNOWN + 1
        expected_unknown = count % NUNKNOWN + 1
        if (group, unknown) != (expected_group, expected_unknown):
            fail(f"unknowns.tsv:{line}: noncanonical group/unknown product")
        if unknown <= LL4:
            expected_segment, expected_local = "moment", unknown
        elif unknown <= LL4 + LL5:
            expected_segment, expected_local = "current", unknown - LL4
        else:
            expected_segment, expected_local = "boundary", unknown - LL4 - LL5
        segment = fields[2]
        local = integer(fields[3], f"unknowns.tsv:{line}:local")
        if (segment, local) != (expected_segment, expected_local):
            fail(f"unknowns.tsv:{line}: segment/local layout differs")
        values = [
            real32(fields[i], f"unknowns.tsv:{line}:{UNKNOWNS_HEADER[i]}")
            for i in range(4, 8)
        ]
        if segment == "moment" and unknown in key_to_geometry:
            cell = key_to_geometry[unknown]
            index = flat_cell(group, cell.floor, cell.radial, NFLOOR)
            store.flux1[index], store.flux2[index] = values[0], values[1]
            store.source1[index], store.source2[index] = values[2], values[3]
            selected_scalar += 1
        elif segment == "current":
            radial = (local - 1) // NFACE + 1
            face = (local - 1) % NFACE + 1
            if not 1 <= radial <= NRADIAL:
                fail(f"unknowns.tsv:{line}: current local index differs")
            index = flat_cell(group, face, radial, NFACE)
            store.current1[index], store.current2[index] = values[0], values[1]
            selected_current += 1
        count += 1
    if count != NGROUP * NUNKNOWN:
        fail(f"unknowns.tsv row count is {count}, expected {NGROUP * NUNKNOWN}")
    if selected_scalar != NGROUP * NAXIAL_CELL:
        fail("unknowns.tsv scalar-cell census failed")
    if selected_current != NGROUP * LL5:
        fail("unknowns.tsv current-face census failed")
    return store


def decompose(
    projector: Projector, delta: tuple[Fraction, ...], label: str,
) -> tuple[
    tuple[Fraction, ...], tuple[Fraction, ...], tuple[Fraction, ...],
    tuple[Fraction, Fraction, Fraction, Fraction],
]:
    size = len(delta)
    if not (
        size == len(projector.weights) == len(projector.prefix1)
        == len(projector.added2)
    ):
        fail(f"{label}: projector vector length mismatch")
    common_moment = dot(projector.weights, projector.prefix1, delta)
    added_moment = dot(projector.weights, projector.added2, delta)
    common_coordinate = common_moment / projector.prefix1_norm2
    added_coordinate = added_moment / projector.added2_norm2
    common = tuple(common_coordinate * value for value in projector.prefix1)
    added = tuple(added_coordinate * value for value in projector.added2)
    outside = tuple(delta[i] - common[i] - added[i] for i in range(size))
    for i in range(size):
        if delta[i] != common[i] + added[i] + outside[i]:
            fail(f"{label}: exact per-cell closure failed")
    # The first pair is the already-proved exact group-level Gram-Schmidt
    # identity.  Check the two block-dependent moments explicitly.
    if (
        common_coordinate * added_coordinate
        * dot(projector.weights, projector.prefix1, projector.added2)
    ) != 0:
        fail(f"{label}: common/added W-orthogonality failed")
    if dot(projector.weights, projector.prefix1, outside) != 0:
        fail(f"{label}: common/outside W-orthogonality failed")
    if dot(projector.weights, projector.added2, outside) != 0:
        fail(f"{label}: added/outside W-orthogonality failed")
    total = dot(projector.weights, delta, delta)
    energies = (
        common_moment * common_moment / projector.prefix1_norm2,
        added_moment * added_moment / projector.added2_norm2,
        dot(projector.weights, outside, outside),
    )
    if any(value < 0 for value in (total, *energies)):
        fail(f"{label}: negative exact norm square")
    if total != sum(energies, Fraction(0)):
        fail(f"{label}: exact Pythagorean closure failed")
    return common, added, outside, (total, *energies)


def field_arrays(store: FieldStore, field: str) -> tuple[array, array, int]:
    if field == "flux":
        return store.flux1, store.flux2, NFLOOR
    if field == "source":
        return store.source1, store.source2, NFLOOR
    if field == "current":
        return store.current1, store.current2, NFACE
    fail(f"unknown field {field}")


def reduce_fields(
    store: FieldStore, projectors: tuple[Projector, ...],
    area32: tuple[float, ...], dz32: tuple[float, ...],
    snapshot_by_floor: tuple[int, ...],
) -> tuple[
    list[list[str]], list[list[str]], dict[str, str],
    list[list[list[Fraction]]], list[list[list[Fraction]]],
]:
    block_rows: list[list[str]] = []
    global_rows: list[list[str]] = []
    classifications: dict[str, str] = {}
    # [snapshot-1][group-1][component]
    delta_n = [
        [[Fraction(0) for _ in range(3)] for _ in range(NGROUP)]
        for _ in range(NSNAPSHOT)
    ]
    delta_d = [
        [[Fraction(0) for _ in range(3)] for _ in range(NGROUP)]
        for _ in range(NSNAPSHOT)
    ]
    area = tuple(exact32(value) for value in area32)
    dz = tuple(exact32(value) for value in dz32)

    for field in FIELDS:
        branch1, branch2, axial_count = field_arrays(store, field)
        aggregate = [Fraction(0) for _ in range(4)]
        every_outside_zero = True
        for axial_index in range(1, axial_count + 1):
            for group in range(1, NGROUP + 1):
                delta = tuple(
                    exact32(branch2[flat_cell(group, axial_index, radial, axial_count)])
                    - exact32(branch1[flat_cell(group, axial_index, radial, axial_count)])
                    for radial in range(1, NRADIAL + 1)
                )
                common, added, outside, energies = decompose(
                    projectors[group - 1], delta,
                    f"{field} axial={axial_index} group={group}",
                )
                every_outside_zero = every_outside_zero and all(
                    value == 0 for value in outside
                )
                for i, value in enumerate(energies):
                    aggregate[i] += value
                block_rows.append([
                    field, str(axial_index), str(group), str(NRADIAL),
                    *(public_fraction(
                        value, f"{field} block {axial_index}/{group} norm"
                    ) for value in energies),
                ])

                components = (common, added, outside)
                if field == "flux":
                    snapshot = snapshot_by_floor[axial_index - 1] - 1
                    for component_index, component in enumerate(components):
                        delta_d[snapshot][group - 1][component_index] += sum(
                            (
                                area[radial] * dz[axial_index - 1] * component[radial]
                                for radial in range(NRADIAL)
                            ),
                            Fraction(0),
                        )
                elif field == "current":
                    for component_index, component in enumerate(components):
                        weighted = sum(
                            (area[radial] * component[radial] for radial in range(NRADIAL)),
                            Fraction(0),
                        )
                        if axial_index > 1:
                            snapshot = snapshot_by_floor[axial_index - 2] - 1
                            delta_n[snapshot][group - 1][component_index] += weighted
                        if axial_index <= NFLOOR:
                            snapshot = snapshot_by_floor[axial_index - 1] - 1
                            delta_n[snapshot][group - 1][component_index] -= weighted

        if aggregate[0] != sum(aggregate[1:], Fraction(0)):
            fail(f"{field}: exact global orthogonal-energy closure failed")
        if aggregate[0] == 0:
            if any(value != 0 for value in aggregate[1:]):
                fail(f"{field}: zero total has nonzero component energy")
            fractions = (Fraction(0), Fraction(0), Fraction(0))
        else:
            fractions = tuple(value / aggregate[0] for value in aggregate[1:])
        classification = (
            "PROJECTOR-TWO-TERM-EXACT"
            if every_outside_zero else "PROJECTOR-WITH-OFFSPACE"
        )
        classifications[field] = classification
        global_rows.append([
            field, str(axial_count * NGROUP), str(axial_count * NGROUP * NRADIAL),
            *(public_fraction(value, f"{field} global norm") for value in aggregate),
            *(public_fraction(value, f"{field} global fraction") for value in fractions),
            classification,
        ])
    return block_rows, global_rows, classifications, delta_n, delta_d


def exact_raw_leakage(
    store: FieldStore, area32: tuple[float, ...], dz32: tuple[float, ...],
    snapshot_by_floor: tuple[int, ...],
) -> tuple[
    list[list[Fraction]], list[list[Fraction]], list[list[Fraction]],
    list[list[Fraction]],
]:
    n1 = [[Fraction(0) for _ in range(NGROUP)] for _ in range(NSNAPSHOT)]
    d1 = [[Fraction(0) for _ in range(NGROUP)] for _ in range(NSNAPSHOT)]
    n2 = [[Fraction(0) for _ in range(NGROUP)] for _ in range(NSNAPSHOT)]
    d2 = [[Fraction(0) for _ in range(NGROUP)] for _ in range(NSNAPSHOT)]
    area = tuple(exact32(value) for value in area32)
    dz = tuple(exact32(value) for value in dz32)
    for group in range(1, NGROUP + 1):
        for floor in range(1, NFLOOR + 1):
            snapshot = snapshot_by_floor[floor - 1] - 1
            for radial in range(1, NRADIAL + 1):
                weight = area[radial - 1]
                phi_index = flat_cell(group, floor, radial, NFLOOR)
                d1[snapshot][group - 1] += (
                    weight * dz[floor - 1] * exact32(store.flux1[phi_index])
                )
                d2[snapshot][group - 1] += (
                    weight * dz[floor - 1] * exact32(store.flux2[phi_index])
                )
                left = flat_cell(group, floor, radial, NFACE)
                right = flat_cell(group, floor + 1, radial, NFACE)
                n1[snapshot][group - 1] += weight * (
                    exact32(store.current1[right]) - exact32(store.current1[left])
                )
                n2[snapshot][group - 1] += weight * (
                    exact32(store.current2[right]) - exact32(store.current2[left])
                )
    for snapshot in range(NSNAPSHOT):
        for group in range(NGROUP):
            if d1[snapshot][group] <= 0 or d2[snapshot][group] <= 0:
                fail(f"nonpositive exact leakage denominator at {(snapshot + 1, group + 1)}")
    return n1, d1, n2, d2


def production_leakage(
    flux: array, current: array, area32: tuple[float, ...],
    dz32: tuple[float, ...], snapshot_by_floor: tuple[int, ...], label: str,
) -> list[list[float]]:
    result = [[0.0 for _ in range(NGROUP)] for _ in range(NSNAPSHOT)]
    for group in range(1, NGROUP + 1):
        numerator = [0.0 for _ in range(NSNAPSHOT)]
        denominator = [0.0 for _ in range(NSNAPSHOT)]
        for floor in range(1, NFLOOR + 1):
            snapshot = snapshot_by_floor[floor - 1] - 1
            for radial in range(1, NRADIAL + 1):
                left = current[flat_cell(group, floor, radial, NFACE)]
                right = current[flat_cell(group, floor + 1, radial, NFACE)]
                difference = f32_sub(right, left, f"{label} current difference")
                term_n = f32_mul(area32[radial - 1], difference, f"{label} numerator term")
                numerator[snapshot] = f32_add(
                    numerator[snapshot], term_n, f"{label} numerator accumulation",
                )
                area_dz = f32_mul(
                    area32[radial - 1], dz32[floor - 1], f"{label} area*dz",
                )
                term_d = f32_mul(
                    area_dz, flux[flat_cell(group, floor, radial, NFLOOR)],
                    f"{label} denominator term",
                )
                denominator[snapshot] = f32_add(
                    denominator[snapshot], term_d, f"{label} denominator accumulation",
                )
        for snapshot in range(NSNAPSHOT):
            if denominator[snapshot] <= 0.0:
                fail(f"{label} nonpositive production denominator at {(snapshot + 1, group)}")
            result[snapshot][group - 1] = f32_div(
                numerator[snapshot], denominator[snapshot], f"{label} leakage division",
            )
    return result


def read_leakage(path: Path) -> list[list[LeakageRow]]:
    result = [[LeakageRow(0.0, 0.0, 0.0) for _ in range(NGROUP)]
              for _ in range(NSNAPSHOT)]
    count = 0
    for line, fields in strict_rows(path, LEAKAGE_HEADER, "leakage.tsv"):
        snapshot = integer(fields[0], f"leakage.tsv:{line}:snapshot")
        group = integer(fields[1], f"leakage.tsv:{line}:group")
        expected = (count // NGROUP + 1, count % NGROUP + 1)
        if (snapshot, group) != expected:
            fail(f"leakage.tsv:{line}: noncanonical snapshot/group product")
        result[snapshot - 1][group - 1] = LeakageRow(
            real32(fields[2], f"leakage.tsv:{line}:previous"),
            real32(fields[3], f"leakage.tsv:{line}:rank1"),
            real32(fields[4], f"leakage.tsv:{line}:rank2"),
        )
        count += 1
    if count != NSNAPSHOT * NGROUP:
        fail(f"leakage.tsv row count is {count}, expected {NSNAPSHOT * NGROUP}")
    return result


def leakage_exact_rows(
    leakage: list[list[LeakageRow]],
    raw: tuple[list[list[Fraction]], list[list[Fraction]],
               list[list[Fraction]], list[list[Fraction]]],
    delta_n: list[list[list[Fraction]]],
    delta_d: list[list[list[Fraction]]],
    production1: list[list[float]], production2: list[list[float]],
) -> list[LeakageExact]:
    n1, d1, n2, d2 = raw
    result: list[LeakageExact] = []
    for snapshot in range(NSNAPSHOT):
        for group in range(NGROUP):
            stored = leakage[snapshot][group]
            if bits32(production1[snapshot][group]) != bits32(stored.rank1):
                fail(f"rank-1 production leakage bits differ at {(snapshot + 1, group + 1)}")
            if bits32(production2[snapshot][group]) != bits32(stored.rank2):
                fail(f"rank-2 production leakage bits differ at {(snapshot + 1, group + 1)}")
            delta_n_total = sum(delta_n[snapshot][group], Fraction(0))
            delta_d_total = sum(delta_d[snapshot][group], Fraction(0))
            if delta_n_total != n2[snapshot][group] - n1[snapshot][group]:
                fail(
                    "exact leakage numerator components do not close at "
                    f"{(snapshot + 1, group + 1)}"
                )
            if delta_d_total != d2[snapshot][group] - d1[snapshot][group]:
                fail(
                    "exact leakage denominator components do not close at "
                    f"{(snapshot + 1, group + 1)}"
                )
            l1 = n1[snapshot][group] / d1[snapshot][group]
            l2 = n2[snapshot][group] / d2[snapshot][group]
            components = tuple(
                (
                    delta_n[snapshot][group][component] * d1[snapshot][group]
                    - n1[snapshot][group] * delta_d[snapshot][group][component]
                ) / (d1[snapshot][group] * d2[snapshot][group])
                for component in range(3)
            )
            delta = l2 - l1
            if delta != sum(components, Fraction(0)):
                fail(f"exact direct-leakage identity (6) failed at {(snapshot + 1, group + 1)}")
            stored1 = exact32(stored.rank1)
            stored2 = exact32(stored.rank2)
            publication = (stored2 - l2) - (stored1 - l1)
            delta_stored = stored2 - stored1
            closure = delta_stored - sum(components, Fraction(0)) - publication
            if closure != 0:
                fail(f"stored direct-leakage identity (7) failed at {(snapshot + 1, group + 1)}")
            result.append(LeakageExact(
                snapshot + 1, group + 1,
                n1[snapshot][group], d1[snapshot][group],
                n2[snapshot][group], d2[snapshot][group], l1, l2,
                stored1, stored2, delta, components, publication,
                delta_stored, closure,
            ))
    if len(result) != NSNAPSHOT * NGROUP:
        fail("exact leakage row census failed")
    return result


def leakage_component_output(rows: list[LeakageExact]) -> list[list[str]]:
    result: list[list[str]] = []
    for item in rows:
        values = (
            item.n1, item.d1, item.n2, item.d2, item.l1, item.l2,
            item.stored1, item.stored2, item.delta, *item.components,
            item.publication, item.delta_stored, item.closure,
        )
        result.append([
            str(item.snapshot), str(item.group),
            *(public_fraction(
                value, f"leakage component {item.snapshot}/{item.group}"
            ) for value in values),
        ])
    return result


def replay_rleak(
    leakage: list[list[LeakageRow]], branch: str,
) -> tuple[float, float, tuple[int, int]]:
    if branch not in BRANCHES:
        fail(f"invalid leakage replay branch {branch}")
    delta = 0.0
    current_scale = 0.0
    previous_scale = 0.0
    location = (1, 1)
    for snapshot in range(NSNAPSHOT):
        for group in range(NGROUP):
            item = leakage[snapshot][group]
            current = item.rank1 if branch == "rank1" else item.rank2
            difference = abs(current - item.previous)
            if difference > delta:
                delta = difference
                location = (snapshot + 1, group + 1)
            current_scale = max(current_scale, abs(current))
            previous_scale = max(previous_scale, abs(item.previous))
    scale = max(current_scale, previous_scale)
    if scale == 0.0:
        if delta != 0.0:
            fail(f"{branch} zero leakage scale has nonzero distance")
        residual = 0.0
    else:
        residual = delta / scale
    if not all(math.isfinite(value) and value >= 0.0 for value in (delta, scale, residual)):
        fail(f"{branch} invalid leakage residual replay")
    return residual, scale, location


def read_archive_cells(
    path: Path, area32: tuple[float, ...],
) -> tuple[tuple[ArchiveCell, ...], bool]:
    result: list[ArchiveCell] = []
    exact_current = True
    count = 0
    for line, fields in strict_rows(
        path, ARCHIVE_CELLS_HEADER, "archive_cells.tsv"
    ):
        snapshot = integer(fields[0], f"archive_cells.tsv:{line}:snapshot")
        group = integer(fields[1], f"archive_cells.tsv:{line}:group")
        region = integer(fields[2], f"archive_cells.tsv:{line}:region")
        expected = (
            count // (NGROUP * NRADIAL) + 1,
            (count // NRADIAL) % NGROUP + 1,
            count % NRADIAL + 1,
        )
        if (snapshot, group, region) != expected:
            fail(f"archive_cells.tsv:{line}: noncanonical snapshot/group/region product")
        volume = real32(fields[3], f"archive_cells.tsv:{line}:volume")
        previous = real32(fields[4], f"archive_cells.tsv:{line}:previous_phi")
        rank1 = real32(fields[5], f"archive_cells.tsv:{line}:rank1_phi")
        rank2 = real32(fields[6], f"archive_cells.tsv:{line}:rank2_phi")
        if volume <= 0.0 or bits32(volume) != bits32(area32[region - 1]):
            fail(f"archive_cells.tsv:{line}: radial volume differs from frozen area")
        exact_current = exact_current and bits32(rank1) == bits32(rank2)
        result.append(ArchiveCell(volume, previous, rank1, rank2))
        count += 1
    expected_count = NSNAPSHOT * NGROUP * NRADIAL
    if count != expected_count:
        fail(f"archive_cells.tsv row count is {count}, expected {expected_count}")
    if not exact_current:
        fail("rank-1/rank-2 current radial snapshot fields are not byte-identical")
    return tuple(result), exact_current


def replay_phi(cells: tuple[ArchiveCell, ...], branch: str) -> PhiReplay:
    dot_cp = 0.0
    norm_c2 = 0.0
    norm_p2 = 0.0
    for item in cells:
        current = item.rank1 if branch == "rank1" else item.rank2
        dot_cp = dot_cp + (item.volume * current) * item.previous
        norm_c2 = norm_c2 + (item.volume * current) * current
        norm_p2 = norm_p2 + (item.volume * item.previous) * item.previous
    if not all(math.isfinite(value) for value in (dot_cp, norm_c2, norm_p2)):
        fail(f"{branch} non-finite radial snapshot inner product")
    if norm_c2 <= 0.0 or norm_p2 <= 0.0:
        fail(f"{branch} nonpositive radial snapshot norm")
    scale = dot_cp / norm_p2
    if not math.isfinite(scale):
        fail(f"{branch} non-finite radial snapshot scale")
    residual2 = 0.0
    for item in cells:
        current = item.rank1 if branch == "rank1" else item.rank2
        difference = current - scale * item.previous
        residual2 = residual2 + item.volume * (difference * difference)
    if not math.isfinite(residual2) or residual2 < 0.0:
        fail(f"{branch} invalid radial snapshot residual norm")
    residual = math.sqrt(residual2 / norm_c2)
    if not math.isfinite(residual) or residual < 0.0:
        fail(f"{branch} invalid radial snapshot residual")
    return PhiReplay(scale, dot_cp, norm_c2, norm_p2, residual2, residual)


ANCHOR_KEYS = (
    ("previous", "iter_k", "f64"),
    ("rank1", "iter_k", "f64"),
    ("rank1", "axial_k", "f32"),
    ("rank1", "gbal", "f32"),
    ("rank1", "gbal_max", "f32"),
    ("rank1", "phi_min", "f32"),
    ("rank1", "negative_mass", "f32"),
    ("rank1", "nonpositive", "i32"),
    ("rank1", "r_rho", "f64"),
    ("rank1", "r_leak", "f64"),
    ("rank1", "r_phi", "f64"),
    ("rank2", "iter_k", "f64"),
    ("rank2", "axial_k", "f32"),
    ("rank2", "gbal", "f32"),
    ("rank2", "gbal_max", "f32"),
    ("rank2", "phi_min", "f32"),
    ("rank2", "negative_mass", "f32"),
    ("rank2", "nonpositive", "i32"),
    ("rank2", "r_rho", "f64"),
    ("rank2", "r_leak", "f64"),
    ("rank2", "r_phi", "f64"),
)


def read_anchors(path: Path) -> dict[tuple[str, str], float | int]:
    result: dict[tuple[str, str], float | int] = {}
    count = 0
    for line, fields in strict_rows(path, ANCHORS_HEADER, "anchors.tsv"):
        if count >= len(ANCHOR_KEYS):
            fail("anchors.tsv has excess rows")
        branch, record, storage = fields[:3]
        if (branch, record, storage) != ANCHOR_KEYS[count]:
            fail(f"anchors.tsv:{line}: noncanonical branch/record/storage order")
        if storage == "f32":
            value: float | int = real32(fields[3], f"anchors.tsv:{line}:value")
        elif storage == "f64":
            value = real64(fields[3], f"anchors.tsv:{line}:value")
        elif storage == "i32":
            value = integer(fields[3], f"anchors.tsv:{line}:value")
        else:
            fail(f"anchors.tsv:{line}: unsupported storage {storage!r}")
        result[branch, record] = value
        count += 1
    if count != len(ANCHOR_KEYS):
        fail(f"anchors.tsv row count is {count}, expected {len(ANCHOR_KEYS)}")

    previous_k = result["previous", "iter_k"]
    if not isinstance(previous_k, float) or previous_k <= 0.0:
        fail("previous iter_k anchor is not positive f64")
    for branch in BRANCHES:
        iter_k = result[branch, "iter_k"]
        axial_k = result[branch, "axial_k"]
        if not isinstance(iter_k, float) or not isinstance(axial_k, float):
            fail(f"{branch} k anchors have wrong storage")
        if iter_k <= 0.0 or axial_k <= 0.0 or bits64(iter_k) != bits64(axial_k):
            fail(f"{branch} stored iter_k is not the exact axial binary32 promotion")
        for record in ("gbal", "gbal_max", "negative_mass"):
            value = result[branch, record]
            if not isinstance(value, float) or value < 0.0:
                fail(f"{branch} {record} endpoint is invalid")
        phi_min = result[branch, "phi_min"]
        if not isinstance(phi_min, float):
            fail(f"{branch} phi_min endpoint has wrong storage")
        nonpositive = result[branch, "nonpositive"]
        if not isinstance(nonpositive, int) or nonpositive < 0:
            fail(f"{branch} nonpositive endpoint is invalid")
        for record in ("r_rho", "r_leak", "r_phi"):
            value = result[branch, record]
            if not isinstance(value, float) or value < 0.0:
                fail(f"{branch} {record} anchor is invalid")
    return result


def require_f64_bits(actual: float, expected: float | int, label: str) -> None:
    if not isinstance(expected, float) or bits64(actual) != bits64(expected):
        fail(f"{label} does not bit-match the archived f64 anchor")


def replay_residuals(
    anchors: dict[tuple[str, str], float | int],
    leakage: list[list[LeakageRow]], cells: tuple[ArchiveCell, ...],
) -> tuple[list[list[str]], dict[str, tuple[float, float, tuple[int, int]]],
           dict[str, tuple[float, float, float]]]:
    previous_k = anchors["previous", "iter_k"]
    if not isinstance(previous_k, float):
        fail("internal previous-k type failure")
    rows: list[list[str]] = []
    leak_replays: dict[str, tuple[float, float, tuple[int, int]]] = {}
    residual_vectors: dict[str, tuple[float, float, float]] = {}
    for rank, branch in enumerate(BRANCHES, 1):
        current_k = anchors[branch, "iter_k"]
        if not isinstance(current_k, float):
            fail(f"internal {branch} current-k type failure")
        r_rho = abs(1.0 / current_k - 1.0 / previous_k)
        r_leak, leak_scale, max_location = replay_rleak(leakage, branch)
        leak_delta = 0.0
        for snapshot in range(NSNAPSHOT):
            for group in range(NGROUP):
                item = leakage[snapshot][group]
                current = item.rank1 if branch == "rank1" else item.rank2
                leak_delta = max(leak_delta, abs(current - item.previous))
        phi = replay_phi(cells, branch)
        require_f64_bits(r_rho, anchors[branch, "r_rho"], f"{branch} R_rho")
        require_f64_bits(r_leak, anchors[branch, "r_leak"], f"{branch} R_leak")
        require_f64_bits(phi.residual, anchors[branch, "r_phi"], f"{branch} R_phi")
        coupled = int(
            r_rho <= COUPLED_GATE
            and r_leak <= COUPLED_GATE
            and phi.residual <= COUPLED_GATE
        )
        rows.append([
            str(rank),
            public_float(r_rho, f"{branch} R_rho"),
            public_float(r_leak, f"{branch} R_leak"),
            public_float(phi.residual, f"{branch} R_phi"),
            public_float(leak_delta, f"{branch} leakage delta"),
            public_float(leak_scale, f"{branch} leakage scale"),
            public_float(phi.scale, f"{branch} phi scale"),
            public_float(phi.dot, f"{branch} phi dot"),
            public_float(phi.current_norm2, f"{branch} phi current norm"),
            public_float(phi.previous_norm2, f"{branch} phi previous norm"),
            public_float(phi.residual2, f"{branch} phi residual norm"),
            str(coupled),
        ])
        leak_replays[branch] = (r_leak, leak_scale, max_location)
        residual_vectors[branch] = (r_rho, r_leak, phi.residual)
    if rows[0][6:11] != rows[1][6:11]:
        fail("rank-1/rank-2 radial snapshot replay primitives differ")
    return rows, leak_replays, residual_vectors


def leakage_summary_output(
    leakage: list[list[LeakageRow]], exact_rows: list[LeakageExact],
    leak_replays: dict[str, tuple[float, float, tuple[int, int]]],
) -> list[list[str]]:
    rank1_location = leak_replays["rank1"][2]
    rank2_location = leak_replays["rank2"][2]
    cross_abs = Fraction(-1)
    cross_location = (1, 1)
    for snapshot in range(NSNAPSHOT):
        for group in range(NGROUP):
            item = leakage[snapshot][group]
            value = abs(exact32(item.rank2) - exact32(item.rank1))
            if value > cross_abs:
                cross_abs = value
                cross_location = (snapshot + 1, group + 1)
    item = leakage[rank2_location[0] - 1][rank2_location[1] - 1]
    exact = exact_rows[(rank2_location[0] - 1) * NGROUP + rank2_location[1] - 1]
    magnitudes = [abs(value) for value in exact.components]
    largest = max(magnitudes)
    names = ("common_b1", "added_b2", "outside_b2")
    largest_names = "|".join(
        name for name, magnitude in zip(names, magnitudes, strict=True)
        if magnitude == largest
    )
    row = [
        public_float(leak_replays["rank1"][0], "summary rank1 R_leak"),
        public_float(leak_replays["rank2"][0], "summary rank2 R_leak"),
        str(rank1_location[0]), str(rank1_location[1]),
        str(rank2_location[0]), str(rank2_location[1]),
        str(cross_location[0]), str(cross_location[1]),
        public_fraction(cross_abs, "summary cross maximum"),
        public_fraction(
            exact32(item.rank1) - exact32(item.previous),
            "summary rank2-location rank1 signed error",
        ),
        public_fraction(
            exact32(item.rank2) - exact32(item.previous),
            "summary rank2-location rank2 signed error",
        ),
        *(public_fraction(value, "summary rank2-location component")
          for value in exact.components),
        public_fraction(exact.publication, "summary rank2-location publication order"),
        largest_names,
    ]
    return [row]


def residual_classification(
    residual_vectors: dict[str, tuple[float, float, float]],
) -> str:
    rank1 = residual_vectors["rank1"]
    rank2 = residual_vectors["rank2"]
    if all(right == left for left, right in zip(rank1, rank2, strict=True)):
        return "RANK2-EQUAL"
    if all(right <= left for left, right in zip(rank1, rank2, strict=True)) and any(
        right < left for left, right in zip(rank1, rank2, strict=True)
    ):
        return "RANK2-PARETO-IMPROVES"
    if all(right >= left for left, right in zip(rank1, rank2, strict=True)) and any(
        right > left for left, right in zip(rank1, rank2, strict=True)
    ):
        return "RANK2-PARETO-WORSE"
    return "RANK2-TRADEOFF"


def write_table(path: Path, header: tuple[str, ...], rows: Iterable[Sequence[str]]) -> None:
    with path.open("xb") as stream:
        stream.write(("\t".join(header) + "\n").encode("ascii"))
        for row in rows:
            if len(row) != len(header):
                fail(f"internal output width differs for {path.name}")
            stream.write(("\t".join(row) + "\n").encode("ascii"))


def main() -> None:
    if len(sys.argv) != 3:
        fail("two arguments expected: RAWDIR OUTDIR")
    rawdir, outdir = map(Path, sys.argv[1:])
    if rawdir.is_symlink() or not rawdir.is_dir():
        fail("RAWDIR is not a regular directory")
    if outdir.is_symlink() or not outdir.is_dir():
        fail("OUTDIR is not a regular directory")
    raw_entries = {entry.name for entry in rawdir.iterdir()}
    if raw_entries != set(INPUTS):
        fail("RAWDIR entries differ from the eight locked input tables")
    for name in INPUTS:
        canonical_regular(rawdir / name, name)
    if any(outdir.iterdir()):
        fail("OUTDIR is not empty")

    geometry, area32, dz32, snapshot_by_floor = read_geometry(rawdir / "geometry.tsv")
    read_pod_meta(rawdir / "pod_meta.tsv")
    read_system_common(rawdir / "system_common.tsv")
    projectors, basis_rows = read_basis(rawdir / "basis.tsv", area32)
    store = read_unknowns(rawdir / "unknowns.tsv", geometry)
    field_rows, global_rows, field_classes, delta_n, delta_d = reduce_fields(
        store, projectors, area32, dz32, snapshot_by_floor,
    )
    raw_leakage = exact_raw_leakage(store, area32, dz32, snapshot_by_floor)
    stored_leakage = read_leakage(rawdir / "leakage.tsv")
    production1 = production_leakage(
        store.flux1, store.current1, area32, dz32, snapshot_by_floor, "rank1",
    )
    production2 = production_leakage(
        store.flux2, store.current2, area32, dz32, snapshot_by_floor, "rank2",
    )
    exact_leakage = leakage_exact_rows(
        stored_leakage, raw_leakage, delta_n, delta_d, production1, production2,
    )
    archive_cells, radial_exact = read_archive_cells(
        rawdir / "archive_cells.tsv", area32,
    )
    anchors = read_anchors(rawdir / "anchors.tsv")
    residual_rows, leak_replays, residual_vectors = replay_residuals(
        anchors, stored_leakage, archive_cells,
    )
    leakage_summary = leakage_summary_output(
        stored_leakage, exact_leakage, leak_replays,
    )
    classification_rows = [
        ["flux", field_classes["flux"]],
        ["source", field_classes["source"]],
        ["current", field_classes["current"]],
        ["radial_snapshot_flux", "RANK1-RANK2-EXACT" if radial_exact else ""],
        ["residual_vector", residual_classification(residual_vectors)],
    ]

    write_table(outdir / "basis_gate.tsv", BASIS_GATE_HEADER, basis_rows)
    write_table(outdir / "field_block.tsv", FIELD_BLOCK_HEADER, field_rows)
    write_table(outdir / "field_global.tsv", FIELD_GLOBAL_HEADER, global_rows)
    write_table(
        outdir / "leakage_components.tsv", LEAKAGE_COMPONENTS_HEADER,
        leakage_component_output(exact_leakage),
    )
    write_table(
        outdir / "leakage_summary.tsv", LEAKAGE_SUMMARY_HEADER, leakage_summary,
    )
    write_table(
        outdir / "residual_replay.tsv", RESIDUAL_REPLAY_HEADER, residual_rows,
    )
    write_table(
        outdir / "classification.tsv", CLASSIFICATION_HEADER,
        classification_rows,
    )


if __name__ == "__main__":
    main()
