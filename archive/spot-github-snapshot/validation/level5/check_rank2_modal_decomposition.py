#!/usr/bin/env python3
"""Independent exact audit of the frozen rank-1/rank-2 modal response.

The reader exposes archived binary32 values only.  This checker lifts every
published floating value with ``Fraction.from_float`` and reconstructs the
rank-one and rank-two weighted projectors with a direct 2 by 2 adjugate.  It
does not import the reducer and it does not call Dragon, FLU, SPOT, or any
transport implementation.
"""

from __future__ import annotations

import argparse
from array import array
import ast
import csv
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import Iterable, Sequence


GROUPS = 370
RADIAL_REGIONS = 8
FLOORS = 60
SNAPSHOTS = 3
UNKNOWN_COUNT = 1992
MOMENT_COUNT = 1440
CURRENT_COUNT = 488
BOUNDARY_COUNT = 64
COUPLED_GATE = Fraction.from_float(5.0e-7)

FROZEN_HASHES = {
    "track": "101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7",
    "previous-state": "269723248e7d87f4134341b499064d5634b86259b0b1d34f60e1d3bda319d14c",
    "rank1-system": "9f4997157c58722e945b926920214021cfd5d863b36b6ffa7696d82c7c8661d5",
    "rank1-axial": "0819ebacd58358ec3d5cac0724757c683f2fe1cfcd863a2a8d44f2bb0532752f",
    "rank1-state": "e0445048375a1474d541718589cdff2aca743c86334698ab8ebead86cb4fdd12",
    "rank2-system": "a271e08e53a93eb5161da59cd449780e84ef4c6e674a35a23a724254c6da4af9",
    "rank2-axial": "3c03048a00e004b2a49a61abe4ce84e9f4e2a9f9a70774a2ab72e008cb2659df",
    "rank2-state": "9837ee0e68968929ffe81dbd4432a0ddf503a49eea443d7d461337499ca26815",
}

PARENT_TABLE_HASHES = {
    "response": "68574ddcdd2126c4bc5ccd00748a85019f271629027f8737937ad88b6e57a31a",
    "comparison": "47503cf85b82ad3cd8fdedf18349d52432c4a47218331657ac39cce4c7d8bb58",
}
PARENT_MANIFEST_HASHES = {
    "input_manifest.sha256": "c9d38bacc95bdba0dd76327fc95bfffd898db6f9a4c34342f81c726382923947",
    "artifact_manifest.sha256": "404e4dcb669a0b59d145aae5803c6d76b5f0ddde4935e2d2225a5eb2a3028f07",
}

NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")

RAW_HEADERS = {
    "geometry.tsv": (
        "region", "radial", "floor", "key", "material", "snapshot",
        "area", "dz", "volume",
    ),
    "basis.tsv": (
        "group", "region", "area", "b1_rank1", "b1_rank2", "b2_rank2",
    ),
    "system_common.tsv": (
        "group", "record", "index1", "index2", "rank1", "rank2",
    ),
    "pod_meta.tsv": (
        "group", "nmode_rank1", "nmode_rank2",
        "coeff_rank1_1", "coeff_rank1_2", "coeff_rank1_3",
        "coeff_rank2_1_1", "coeff_rank2_1_2", "coeff_rank2_1_3",
        "coeff_rank2_2_1", "coeff_rank2_2_2", "coeff_rank2_2_3",
        "sigma_rank1_1", "sigma_rank1_2", "sigma_rank1_3",
        "sigma_rank2_1", "sigma_rank2_2", "sigma_rank2_3",
        "rec_err_rank1", "rec_err_rank2", "ortho_rank1", "ortho_rank2",
    ),
    "unknowns.tsv": (
        "group", "unknown", "segment", "local", "flux_rank1", "flux_rank2",
        "source_rank1", "source_rank2",
    ),
    "archive_cells.tsv": (
        "snapshot", "group", "region", "volume", "previous_phi",
        "rank1_phi", "rank2_phi",
    ),
    "leakage.tsv": ("snapshot", "group", "previous", "rank1", "rank2"),
    "anchors.tsv": ("branch", "record", "storage", "value"),
}

DERIVED_HEADERS = {
    "basis_gate.tsv": (
        "group", "count", "rank1_norm2", "rank2_prefix1_norm2", "cross",
        "span_gap", "projector_distance2", "gram2_det",
    ),
    "field_block.tsv": (
        "field", "axial_index", "group", "count", "total_norm2",
        "common_b1_norm2", "added_b2_norm2", "outside_b2_norm2",
    ),
    "field_global.tsv": (
        "field", "block_count", "count", "total_norm2", "common_b1_norm2",
        "added_b2_norm2", "outside_b2_norm2", "common_b1_fraction",
        "added_b2_fraction", "outside_b2_fraction", "classification",
    ),
    "leakage_components.tsv": (
        "snapshot", "group", "n_rank1", "d_rank1", "n_rank2", "d_rank2",
        "l_rank1_exact", "l_rank2_exact", "l_rank1_stored", "l_rank2_stored",
        "delta_exact", "common_b1", "added_b2", "outside_b2",
        "publication_order", "delta_stored", "closure",
    ),
    "leakage_summary.tsv": (
        "rank1_rleak", "rank2_rleak", "rank1_max_snapshot", "rank1_max_group",
        "rank2_max_snapshot", "rank2_max_group", "cross_max_snapshot",
        "cross_max_group", "cross_max_abs", "rank2_location_rank1_error",
        "rank2_location_rank2_error", "rank2_location_common_b1",
        "rank2_location_added_b2", "rank2_location_outside_b2",
        "rank2_location_publication_order", "largest_algebraic_component",
    ),
    "residual_replay.tsv": (
        "rank", "r_rho", "r_leak", "r_phi", "leak_delta", "leak_scale",
        "phi_scale", "phi_dot", "phi_current_norm2", "phi_previous_norm2",
        "phi_residual2", "coupled_gate",
    ),
    "classification.tsv": ("quantity", "classification"),
}

RAW_TABLES = tuple(RAW_HEADERS)
DERIVED_TABLES = tuple(DERIVED_HEADERS)
INTEGER_COLUMNS = {
    "region", "radial", "floor", "key", "material", "snapshot", "group",
    "index1", "index2", "nmode_rank1", "nmode_rank2", "unknown", "local",
    "count", "axial_index", "block_count", "rank", "rank1_max_snapshot",
    "rank1_max_group", "rank2_max_snapshot", "rank2_max_group",
    "cross_max_snapshot", "cross_max_group", "coupled_gate", "nonpositive",
}


def require_file(path: Path, label: str, *, allow_empty: bool = False) -> None:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"{label} is not a regular file: {path}")
    if not allow_empty and path.stat().st_size == 0:
        raise AssertionError(f"{label} is empty: {path}")


def require_directory(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory: {path}")


def require_text(path: Path, label: str, *, allow_empty: bool = False) -> bytes:
    require_file(path, label, allow_empty=allow_empty)
    raw = path.read_bytes()
    if b"\r" in raw:
        raise AssertionError(f"{label} has noncanonical line endings")
    if raw and not raw.endswith(b"\n"):
        raise AssertionError(f"{label} lacks a final newline")
    return raw


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for payload in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(payload)
    return result.hexdigest()


def integer(text: str, label: str) -> int:
    token = text.strip()
    if re.fullmatch(r"[-+]?\d+", token) is None:
        raise AssertionError(f"{label} is not an integer: {text!r}")
    return int(token)


def floating(text: str, label: str) -> float:
    token = text.strip()
    if NUMBER.fullmatch(token) is None:
        raise AssertionError(f"{label} is not a floating value: {text!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label} is non-finite")
    return value


def exact_number(text: str, label: str) -> Fraction:
    return Fraction.from_float(floating(text, label))


def f32(value: float) -> float:
    try:
        return struct.unpack(">f", struct.pack(">f", value))[0]
    except OverflowError as exc:
        raise AssertionError("value is not representable as REAL32") from exc


def f32_bits(value: float) -> int:
    return struct.unpack(">I", struct.pack(">f", value))[0]


def f64_bits(value: float | Fraction) -> int:
    return struct.unpack(">Q", struct.pack(">d", float(value)))[0]


def promoted_f32(text: str, label: str) -> Fraction:
    value = floating(text, label)
    rounded = f32(value)
    if struct.pack(">d", value) != struct.pack(">d", rounded):
        raise AssertionError(f"{label} is not an exact REAL32 promotion")
    return Fraction.from_float(value)


def promoted_f32_float(text: str, label: str) -> float:
    value = floating(text, label)
    rounded = f32(value)
    if struct.pack(">d", value) != struct.pack(">d", rounded):
        raise AssertionError(f"{label} is not an exact REAL32 promotion")
    return value


def output_number(value: Fraction | float) -> str:
    result = float(value)
    if not math.isfinite(result):
        raise AssertionError("an exact public value does not fit binary64")
    return f"{result:.17e}"


def table_rows(
    path: Path, header: tuple[str, ...], label: str,
) -> list[dict[str, str]]:
    raw = require_text(path, label)
    decoded = raw.decode("ascii", errors="strict")
    rows = list(csv.reader(decoded.splitlines(), delimiter="\t", strict=True))
    if not rows or tuple(rows[0]) != header:
        raise AssertionError(f"{label} header differs from the locked schema")
    result: list[dict[str, str]] = []
    for line, fields in enumerate(rows[1:], 2):
        if len(fields) != len(header):
            raise AssertionError(f"{label}:{line}: wrong field count")
        result.append(dict(zip(header, fields, strict=True)))
    return result


@dataclass(frozen=True)
class Geometry:
    radial: int
    floor: int
    snapshot: int
    key: int
    material: int
    area: Fraction
    dz: Fraction
    volume: Fraction


@dataclass(frozen=True)
class Basis:
    area: Fraction
    rank1: Fraction
    prefix1: Fraction
    added: Fraction


@dataclass(frozen=True)
class Unknown:
    flux1: Fraction
    flux2: Fraction
    source1: Fraction
    source2: Fraction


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


@dataclass
class RawData:
    geometry: dict[int, Geometry]
    basis: dict[tuple[int, int], Basis]
    fields: FieldStore
    archive: tuple[ArchiveCell, ...]
    leakage: dict[tuple[int, int], tuple[float, float, float]]
    anchors: dict[tuple[str, str], float | int]


def _f32_product(left: Fraction, right: Fraction) -> Fraction:
    return Fraction.from_float(f32(float(left) * float(right)))


def load_geometry(path: Path, *, radial_count: int, floors: int,
                  snapshots: int) -> dict[int, Geometry]:
    rows = table_rows(path, RAW_HEADERS["geometry.tsv"], "raw geometry")
    if len(rows) != radial_count * floors:
        raise AssertionError("raw geometry row count differs")
    result: dict[int, Geometry] = {}
    area_ref: dict[int, Fraction] = {}
    dz_ref: dict[int, Fraction] = {}
    snapshot_ref: dict[int, int] = {}
    for expected, row in enumerate(rows, 1):
        region = integer(row["region"], f"geometry:{expected}:region")
        radial = integer(row["radial"], f"geometry:{expected}:radial")
        floor = integer(row["floor"], f"geometry:{expected}:floor")
        key = integer(row["key"], f"geometry:{expected}:key")
        material = integer(row["material"], f"geometry:{expected}:material")
        snapshot = integer(row["snapshot"], f"geometry:{expected}:snapshot")
        if region != expected or region != (radial - 1) * floors + floor:
            raise AssertionError(f"geometry row {expected} has transposed indices")
        if not (1 <= radial <= radial_count and 1 <= floor <= floors):
            raise AssertionError(f"geometry row {expected} index overflow")
        if key != (region - 1) * 3 + 1 or material <= 0:
            raise AssertionError(f"geometry row {expected} has invalid key/material")
        if not 1 <= snapshot <= snapshots:
            raise AssertionError(f"geometry row {expected} snapshot overflow")
        area = promoted_f32(row["area"], f"geometry:{expected}:area")
        dz = promoted_f32(row["dz"], f"geometry:{expected}:dz")
        volume = promoted_f32(row["volume"], f"geometry:{expected}:volume")
        if area <= 0 or dz <= 0 or volume <= 0:
            raise AssertionError(f"geometry row {expected} has nonpositive measure")
        if _f32_product(area, dz) != volume:
            raise AssertionError(f"geometry row {expected} volume is not AREA2D*VOL1D")
        if area_ref.setdefault(radial, area) != area:
            raise AssertionError("AREA2D changes by floor")
        if dz_ref.setdefault(floor, dz) != dz:
            raise AssertionError("VOL1D changes by radial region")
        if snapshot_ref.setdefault(floor, snapshot) != snapshot:
            raise AssertionError("snapshot map changes by radial region")
        result[region] = Geometry(radial, floor, snapshot, key, material,
                                  area, dz, volume)
    if set(snapshot_ref.values()) != set(range(1, snapshots + 1)):
        raise AssertionError("snapshot floor map is incomplete")
    return result


def load_basis(path: Path, *, groups: int, regions: int,
               areas: dict[int, Fraction]) -> dict[tuple[int, int], Basis]:
    rows = table_rows(path, RAW_HEADERS["basis.tsv"], "raw POD basis")
    wanted = [(g, r) for g in range(1, groups + 1)
              for r in range(1, regions + 1)]
    if len(rows) != len(wanted):
        raise AssertionError("raw POD basis row count differs")
    result: dict[tuple[int, int], Basis] = {}
    for line, (key, row) in enumerate(zip(wanted, rows, strict=True), 2):
        actual = (integer(row["group"], f"basis:{line}:group"),
                  integer(row["region"], f"basis:{line}:region"))
        if actual != key:
            raise AssertionError(f"basis:{line}: expected {key}, got {actual}")
        area = promoted_f32(row["area"], f"basis:{line}:area")
        if area != areas[key[1]]:
            raise AssertionError(f"basis:{line}: area differs from track")
        values = tuple(promoted_f32(row[name], f"basis:{line}:{name}") for name in
                       ("b1_rank1", "b1_rank2", "b2_rank2"))
        result[key] = Basis(area, *values)
    return result


def weighted_dot(weights: Sequence[Fraction], left: Sequence[Fraction],
                 right: Sequence[Fraction]) -> Fraction:
    if not (len(weights) == len(left) == len(right)):
        raise AssertionError("weighted inner-product length mismatch")
    return sum((w * x * y for w, x, y in zip(weights, left, right, strict=True)),
               Fraction(0))


@dataclass(frozen=True)
class Decomposition:
    common: tuple[Fraction, ...]
    added: tuple[Fraction, ...]
    outside: tuple[Fraction, ...]
    total_energy: Fraction
    common_energy: Fraction
    added_energy: Fraction
    outside_energy: Fraction
    rank1_norm: Fraction
    prefix_norm: Fraction
    cross: Fraction
    span_gap: Fraction
    gram_det: Fraction


def exact_decomposition(weights: Sequence[Fraction], rank1: Sequence[Fraction],
                        prefix: Sequence[Fraction], added: Sequence[Fraction],
                        delta: Sequence[Fraction]) -> Decomposition:
    """Form P1/P2 by direct exact adjugates and prove all identities."""
    if not (len(weights) == len(rank1) == len(prefix) == len(added) == len(delta)):
        raise AssertionError("projector vector length mismatch")
    n1 = weighted_dot(weights, rank1, rank1)
    np = weighted_dot(weights, prefix, prefix)
    cross = weighted_dot(weights, rank1, prefix)
    if n1 <= 0 or np <= 0:
        raise AssertionError("zero common POD direction")
    span_gap = n1 * np - cross * cross
    if span_gap != 0:
        raise AssertionError("rank-one and rank-two prefix projectors differ")
    g12 = weighted_dot(weights, prefix, added)
    g22 = weighted_dot(weights, added, added)
    determinant = np * g22 - g12 * g12
    if determinant <= 0:
        raise AssertionError("rank-two Gram matrix is singular")
    h_old = weighted_dot(weights, rank1, delta)
    h1 = weighted_dot(weights, prefix, delta)
    h2 = weighted_dot(weights, added, delta)
    common = tuple(x * h_old / n1 for x in rank1)
    coefficient1 = (g22 * h1 - g12 * h2) / determinant
    coefficient2 = (np * h2 - g12 * h1) / determinant
    projected2 = tuple(x * coefficient1 + y * coefficient2
                       for x, y in zip(prefix, added, strict=True))
    extra = tuple(p2 - p1 for p1, p2 in zip(common, projected2, strict=True))
    outside = tuple(d - p2 for d, p2 in zip(delta, projected2, strict=True))
    for d, p1, p2, po in zip(delta, common, extra, outside, strict=True):
        if d != p1 + p2 + po:
            raise AssertionError("projector component vector does not close")
    if any(weighted_dot(weights, left, right) != 0 for left, right in (
        (common, extra), (common, outside), (extra, outside),
    )):
        raise AssertionError("projector components are not exactly orthogonal")
    total = weighted_dot(weights, delta, delta)
    # Independent moment/adjugate energies, not norms of reducer vectors.
    pi1 = h_old * h_old / n1
    pi2 = (g22 * h1 * h1 - 2 * g12 * h1 * h2 + np * h2 * h2) / determinant
    energies = (pi1, pi2 - pi1, total - pi2)
    if any(value < 0 for value in energies) or sum(energies) != total:
        raise AssertionError("projector energies do not close")
    if weighted_dot(weights, common, common) != energies[0] or \
       weighted_dot(weights, extra, extra) != energies[1] or \
       weighted_dot(weights, outside, outside) != energies[2]:
        raise AssertionError("vector and bordered-Gram energies differ")
    return Decomposition(common, extra, outside, total, *energies,
                         n1, np, cross, span_gap, determinant)


def require_exact_directory(path: Path, names: Iterable[str], label: str) -> None:
    require_directory(path, label)
    expected = set(names)
    actual = {entry.name for entry in path.iterdir()}
    if actual != expected:
        raise AssertionError(
            f"{label} entries differ: missing={sorted(expected - actual)}, "
            f"extra={sorted(actual - expected)}"
        )
    for name in expected:
        require_file(path / name, f"{label}/{name}")


def compare_bytes(left: Path, right: Path, label: str) -> None:
    require_file(left, f"{label} left", allow_empty=True)
    require_file(right, f"{label} right", allow_empty=True)
    if left.read_bytes() != right.read_bytes():
        raise AssertionError(f"{label} differs byte-for-byte")


def compare_expected_rows(
    path: Path, header: tuple[str, ...], expected: Iterable[Sequence[str]],
    label: str,
) -> None:
    """Compare a reducer table byte-for-byte with independent canonical rows."""
    raw = require_text(path, label)
    reader = csv.reader(raw.decode("ascii", errors="strict").splitlines(),
                        delimiter="\t", strict=True)
    try:
        actual_header = tuple(next(reader))
    except StopIteration as exc:
        raise AssertionError(f"{label} is empty") from exc
    if actual_header != header:
        raise AssertionError(f"{label} header differs from the locked schema")
    count = 0
    for count, wanted in enumerate(expected, 1):
        try:
            actual = next(reader)
        except StopIteration as exc:
            raise AssertionError(f"{label} is missing row {count}") from exc
        wanted_list = list(wanted)
        if actual != wanted_list:
            raise AssertionError(
                f"{label}:{count + 1}: differs from independent exact replay"
            )
    try:
        extra = next(reader)
    except StopIteration:
        return
    raise AssertionError(f"{label} has an extra row after {count}: {extra!r}")


def flat_index(group: int, axial: int, radial: int, axial_count: int,
               radial_count: int = RADIAL_REGIONS) -> int:
    return ((group - 1) * axial_count + axial - 1) * radial_count + radial - 1


def unknown_segment(unknown: int, moment_count: int,
                    current_count: int) -> tuple[str, int]:
    if unknown <= moment_count:
        return "moment", unknown
    if unknown <= moment_count + current_count:
        return "current", unknown - moment_count
    return "boundary", unknown - moment_count - current_count


def validate_unknown_layout(
    records: Sequence[tuple[int, int, str, int]], *, groups: int,
    unknown_count: int, moment_count: int, current_count: int,
) -> None:
    wanted = [(group, unknown) for group in range(1, groups + 1)
              for unknown in range(1, unknown_count + 1)]
    if len(records) != len(wanted):
        raise AssertionError("unknown record census differs")
    for position, (record, key) in enumerate(zip(records, wanted, strict=True), 1):
        group, unknown, segment, local = record
        if (group, unknown) != key:
            raise AssertionError(f"unknown record {position} is not canonical")
        if (segment, local) != unknown_segment(unknown, moment_count, current_count):
            raise AssertionError(f"unknown record {position} segment/local differs")


def load_pod_meta(path: Path, *, groups: int) -> None:
    rows = table_rows(path, RAW_HEADERS["pod_meta.tsv"], "raw POD metadata")
    if len(rows) != groups:
        raise AssertionError("raw POD metadata row count differs")
    coefficients = RAW_HEADERS["pod_meta.tsv"][3:12]
    sigmas = RAW_HEADERS["pod_meta.tsv"][12:18]
    diagnostics = RAW_HEADERS["pod_meta.tsv"][18:]
    for group, row in enumerate(rows, 1):
        if integer(row["group"], f"pod_meta:{group}:group") != group:
            raise AssertionError("POD metadata group order differs")
        if integer(row["nmode_rank1"], f"pod_meta:{group}:rank1") != 1 or \
           integer(row["nmode_rank2"], f"pod_meta:{group}:rank2") != 2:
            raise AssertionError(f"POD group {group} rank is not 1/2")
        for name in coefficients:
            promoted_f32(row[name], f"pod_meta:{group}:{name}")
        sigma_values = [floating(row[name], f"pod_meta:{group}:{name}")
                        for name in sigmas]
        for start in (0, 3):
            branch = sigma_values[start:start + 3]
            if any(value <= 0 for value in branch) or not (
                branch[0] >= branch[1] >= branch[2]
            ):
                raise AssertionError(f"POD group {group} singular values differ")
        if any(floating(row[name], f"pod_meta:{group}:{name}") < 0
               for name in diagnostics):
            raise AssertionError(f"POD group {group} has a negative diagnostic")


def system_keys() -> list[tuple[str, int, int]]:
    result = [("txsc", mix, 0) for mix in range(25)]
    result.extend(("s0xsc", mix, anis) for mix in range(25)
                  for anis in range(1, 4))
    result.extend(("radial", region, snapshot)
                  for region in range(1, RADIAL_REGIONS + 1)
                  for snapshot in range(1, SNAPSHOTS + 1))
    return result


def load_system_common(path: Path, *, groups: int) -> None:
    rows = table_rows(path, RAW_HEADERS["system_common.tsv"],
                      "raw common system")
    wanted = [(group, *key) for group in range(1, groups + 1)
              for key in system_keys()]
    if len(rows) != len(wanted):
        raise AssertionError("raw common-system row count differs")
    for position, (expected, row) in enumerate(zip(wanted, rows, strict=True), 2):
        actual = (
            integer(row["group"], f"system:{position}:group"), row["record"],
            integer(row["index1"], f"system:{position}:index1"),
            integer(row["index2"], f"system:{position}:index2"),
        )
        if actual != expected:
            raise AssertionError(f"system:{position}: noncanonical key/order")
        left = promoted_f32_float(row["rank1"], f"system:{position}:rank1")
        right = promoted_f32_float(row["rank2"], f"system:{position}:rank2")
        if f32_bits(left) != f32_bits(right):
            raise AssertionError(f"system:{position}: supposedly common record differs")


def new_field_store(*, groups: int, floors: int,
                    radial_count: int) -> FieldStore:
    scalar_count = groups * floors * radial_count
    current_count = groups * (floors + 1) * radial_count
    return FieldStore(
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * scalar_count,
        array("f", [0.0]) * current_count,
        array("f", [0.0]) * current_count,
    )


def load_unknowns(
    path: Path, geometry: dict[int, Geometry], *, groups: int,
    unknown_count: int, moment_count: int, current_count: int,
    floors: int, radial_count: int,
) -> FieldStore:
    rows = table_rows(path, RAW_HEADERS["unknowns.tsv"], "raw axial unknowns")
    if len(rows) != groups * unknown_count:
        raise AssertionError("raw unknown row count differs")
    store = new_field_store(groups=groups, floors=floors,
                            radial_count=radial_count)
    key_geometry = {item.key: item for item in geometry.values()}
    scalar_seen = current_seen = 0
    for position, row in enumerate(rows):
        line = position + 2
        expected = (position // unknown_count + 1, position % unknown_count + 1)
        group = integer(row["group"], f"unknowns:{line}:group")
        unknown = integer(row["unknown"], f"unknowns:{line}:unknown")
        if (group, unknown) != expected:
            raise AssertionError(f"unknowns:{line}: noncanonical product")
        segment, local = unknown_segment(unknown, moment_count, current_count)
        if row["segment"] != segment or \
           integer(row["local"], f"unknowns:{line}:local") != local:
            raise AssertionError(f"unknowns:{line}: segment/local differs")
        values = [promoted_f32_float(row[name], f"unknowns:{line}:{name}")
                  for name in RAW_HEADERS["unknowns.tsv"][4:]]
        if segment == "moment" and unknown in key_geometry:
            cell = key_geometry[unknown]
            index = flat_index(group, cell.floor, cell.radial, floors,
                               radial_count)
            store.flux1[index], store.flux2[index] = values[0], values[1]
            store.source1[index], store.source2[index] = values[2], values[3]
            scalar_seen += 1
        elif segment == "current":
            face_count = floors + 1
            radial = (local - 1) // face_count + 1
            face = (local - 1) % face_count + 1
            if not 1 <= radial <= radial_count:
                raise AssertionError(f"unknowns:{line}: current layout overflows")
            index = flat_index(group, face, radial, face_count, radial_count)
            store.current1[index], store.current2[index] = values[0], values[1]
            current_seen += 1
    if scalar_seen != groups * floors * radial_count:
        raise AssertionError("raw scalar-cell unknown census differs")
    if current_seen != groups * current_count:
        raise AssertionError("raw current-face unknown census differs")
    return store


def load_archive(path: Path, *, groups: int, radial_count: int,
                 areas: dict[int, Fraction]) -> tuple[ArchiveCell, ...]:
    rows = table_rows(path, RAW_HEADERS["archive_cells.tsv"],
                      "raw completed radial snapshots")
    wanted = [(snapshot, group, region)
              for snapshot in range(1, SNAPSHOTS + 1)
              for group in range(1, groups + 1)
              for region in range(1, radial_count + 1)]
    if len(rows) != len(wanted):
        raise AssertionError("raw radial snapshot row count differs")
    result: list[ArchiveCell] = []
    for line, (expected, row) in enumerate(zip(wanted, rows, strict=True), 2):
        actual = tuple(integer(row[name], f"archive:{line}:{name}")
                       for name in ("snapshot", "group", "region"))
        if actual != expected:
            raise AssertionError(f"archive:{line}: noncanonical product")
        volume = promoted_f32_float(row["volume"], f"archive:{line}:volume")
        previous = promoted_f32_float(row["previous_phi"],
                                      f"archive:{line}:previous")
        rank1 = promoted_f32_float(row["rank1_phi"], f"archive:{line}:rank1")
        rank2 = promoted_f32_float(row["rank2_phi"], f"archive:{line}:rank2")
        if volume <= 0 or f32_bits(volume) != f32_bits(float(areas[expected[2]])):
            raise AssertionError(f"archive:{line}: radial volume differs from area")
        if f32_bits(rank1) != f32_bits(rank2):
            raise AssertionError(f"archive:{line}: rank-1/rank-2 radial flux differs")
        result.append(ArchiveCell(volume, previous, rank1, rank2))
    return tuple(result)


def load_leakage(path: Path, *, groups: int) -> dict[
    tuple[int, int], tuple[float, float, float]
]:
    rows = table_rows(path, RAW_HEADERS["leakage.tsv"], "raw stored leakage")
    wanted = [(snapshot, group) for snapshot in range(1, SNAPSHOTS + 1)
              for group in range(1, groups + 1)]
    if len(rows) != len(wanted):
        raise AssertionError("raw leakage row count differs")
    result: dict[tuple[int, int], tuple[float, float, float]] = {}
    for line, (expected, row) in enumerate(zip(wanted, rows, strict=True), 2):
        actual = (integer(row["snapshot"], f"leakage:{line}:snapshot"),
                  integer(row["group"], f"leakage:{line}:group"))
        if actual != expected:
            raise AssertionError(f"leakage:{line}: noncanonical product")
        result[expected] = tuple(
            promoted_f32_float(row[name], f"leakage:{line}:{name}")
            for name in ("previous", "rank1", "rank2")
        )
    return result


ANCHOR_KEYS = (
    ("previous", "iter_k", "f64"),
    ("rank1", "iter_k", "f64"), ("rank1", "axial_k", "f32"),
    ("rank1", "gbal", "f32"), ("rank1", "gbal_max", "f32"),
    ("rank1", "phi_min", "f32"), ("rank1", "negative_mass", "f32"),
    ("rank1", "nonpositive", "i32"), ("rank1", "r_rho", "f64"),
    ("rank1", "r_leak", "f64"), ("rank1", "r_phi", "f64"),
    ("rank2", "iter_k", "f64"), ("rank2", "axial_k", "f32"),
    ("rank2", "gbal", "f32"), ("rank2", "gbal_max", "f32"),
    ("rank2", "phi_min", "f32"), ("rank2", "negative_mass", "f32"),
    ("rank2", "nonpositive", "i32"), ("rank2", "r_rho", "f64"),
    ("rank2", "r_leak", "f64"), ("rank2", "r_phi", "f64"),
)


def load_anchors(path: Path) -> dict[tuple[str, str], float | int]:
    rows = table_rows(path, RAW_HEADERS["anchors.tsv"], "raw endpoint anchors")
    if len(rows) != len(ANCHOR_KEYS):
        raise AssertionError("raw endpoint-anchor row count differs")
    result: dict[tuple[str, str], float | int] = {}
    for line, (expected, row) in enumerate(zip(ANCHOR_KEYS, rows, strict=True), 2):
        actual = (row["branch"], row["record"], row["storage"])
        if actual != expected:
            raise AssertionError(f"anchors:{line}: noncanonical key/order")
        if expected[2] == "f32":
            value: float | int = promoted_f32_float(row["value"],
                                                     f"anchors:{line}:value")
        elif expected[2] == "f64":
            value = floating(row["value"], f"anchors:{line}:value")
        else:
            value = integer(row["value"], f"anchors:{line}:value")
        result[expected[:2]] = value
    previous_k = result["previous", "iter_k"]
    if not isinstance(previous_k, float) or previous_k <= 0:
        raise AssertionError("previous iter_k anchor is not positive")
    for branch in ("rank1", "rank2"):
        iter_k, axial_k = result[branch, "iter_k"], result[branch, "axial_k"]
        if not isinstance(iter_k, float) or not isinstance(axial_k, float) or \
           iter_k <= 0 or axial_k <= 0 or f64_bits(iter_k) != f64_bits(axial_k):
            raise AssertionError(f"{branch} archived/axial k bits differ")
        for name in ("gbal", "gbal_max", "negative_mass"):
            value = result[branch, name]
            if not isinstance(value, float) or value < 0:
                raise AssertionError(f"{branch} {name} endpoint is invalid")
        phi_min = result[branch, "phi_min"]
        if not isinstance(phi_min, float) or phi_min <= 0:
            raise AssertionError(f"{branch} phi_min endpoint is invalid")
        nonpositive = result[branch, "nonpositive"]
        if not isinstance(nonpositive, int) or nonpositive < 0:
            raise AssertionError(f"{branch} nonpositive endpoint is invalid")
        for name in ("r_rho", "r_leak", "r_phi"):
            value = result[branch, name]
            if not isinstance(value, float) or value < 0:
                raise AssertionError(f"{branch} {name} anchor is invalid")
    return result


def load_raw(rawdir: Path) -> RawData:
    require_exact_directory(rawdir, RAW_TABLES, "raw directory")
    geometry = load_geometry(rawdir / "geometry.tsv", radial_count=RADIAL_REGIONS,
                             floors=FLOORS, snapshots=SNAPSHOTS)
    areas = {radial: geometry[(radial - 1) * FLOORS + 1].area
             for radial in range(1, RADIAL_REGIONS + 1)}
    load_pod_meta(rawdir / "pod_meta.tsv", groups=GROUPS)
    load_system_common(rawdir / "system_common.tsv", groups=GROUPS)
    basis = load_basis(rawdir / "basis.tsv", groups=GROUPS,
                       regions=RADIAL_REGIONS, areas=areas)
    fields = load_unknowns(
        rawdir / "unknowns.tsv", geometry, groups=GROUPS,
        unknown_count=UNKNOWN_COUNT, moment_count=MOMENT_COUNT,
        current_count=CURRENT_COUNT, floors=FLOORS,
        radial_count=RADIAL_REGIONS,
    )
    archive = load_archive(rawdir / "archive_cells.tsv", groups=GROUPS,
                           radial_count=RADIAL_REGIONS, areas=areas)
    leakage = load_leakage(rawdir / "leakage.tsv", groups=GROUPS)
    anchors = load_anchors(rawdir / "anchors.tsv")
    return RawData(geometry, basis, fields, archive, leakage, anchors)


@dataclass(frozen=True)
class ProjectorSpace:
    weights: tuple[Fraction, ...]
    rank1: tuple[Fraction, ...]
    prefix: tuple[Fraction, ...]
    second: tuple[Fraction, ...]
    rank1_norm: Fraction
    prefix_norm: Fraction
    cross: Fraction
    prefix_second: Fraction
    second_norm: Fraction
    gram_det: Fraction


def projector_spaces(raw: RawData) -> tuple[
    tuple[ProjectorSpace, ...], list[list[str]]
]:
    spaces: list[ProjectorSpace] = []
    rows: list[list[str]] = []
    for group in range(1, GROUPS + 1):
        block = [raw.basis[group, radial]
                 for radial in range(1, RADIAL_REGIONS + 1)]
        weights = tuple(item.area for item in block)
        rank1 = tuple(item.rank1 for item in block)
        prefix = tuple(item.prefix1 for item in block)
        second = tuple(item.added for item in block)
        n1 = weighted_dot(weights, rank1, rank1)
        np = weighted_dot(weights, prefix, prefix)
        cross = weighted_dot(weights, rank1, prefix)
        if n1 <= 0 or np <= 0:
            raise AssertionError(f"group {group} singular rank-one Gram matrix")
        span_gap = n1 * np - cross * cross
        distance = Fraction(2) - Fraction(2) * cross * cross / (n1 * np)
        if span_gap != 0 or distance != 0:
            raise AssertionError(f"group {group} common P1 projector differs")
        pivot = next((index for index, value in enumerate(rank1) if value), None)
        if pivot is None:
            raise AssertionError(f"group {group} rank-one basis is zero")
        scale = prefix[pivot] / rank1[pivot]
        if scale == 0 or any(p != scale * old
                             for p, old in zip(prefix, rank1, strict=True)):
            raise AssertionError(f"group {group} common span differs")
        for left in range(RADIAL_REGIONS):
            for right in range(left + 1, RADIAL_REGIONS):
                if rank1[left] * prefix[right] != rank1[right] * prefix[left]:
                    raise AssertionError(f"group {group} common-span minor differs")
        g12 = weighted_dot(weights, prefix, second)
        g22 = weighted_dot(weights, second, second)
        determinant = np * g22 - g12 * g12
        if determinant <= 0:
            raise AssertionError(f"group {group} singular rank-two Gram matrix")
        space = ProjectorSpace(weights, rank1, prefix, second, n1, np,
                               cross, g12, g22, determinant)
        # A full coordinate-basis proof that the two stored P1 operators agree.
        for coordinate in range(RADIAL_REGIONS):
            unit = tuple(Fraction(index == coordinate)
                         for index in range(RADIAL_REGIONS))
            old_h = weighted_dot(weights, rank1, unit)
            new_h = weighted_dot(weights, prefix, unit)
            old_projection = tuple(value * old_h / n1 for value in rank1)
            new_projection = tuple(value * new_h / np for value in prefix)
            if old_projection != new_projection:
                raise AssertionError(f"group {group} P1 operator proof failed")
        spaces.append(space)
        rows.append([
            str(group), str(RADIAL_REGIONS), output_number(n1),
            output_number(np), output_number(cross), output_number(span_gap),
            output_number(distance), output_number(determinant),
        ])
    return tuple(spaces), rows


def decompose_space(space: ProjectorSpace,
                    delta: Sequence[Fraction]) -> Decomposition:
    if len(delta) != RADIAL_REGIONS:
        raise AssertionError("field block radial length differs")
    h_old = weighted_dot(space.weights, space.rank1, delta)
    h1 = weighted_dot(space.weights, space.prefix, delta)
    h2 = weighted_dot(space.weights, space.second, delta)
    common = tuple(value * h_old / space.rank1_norm for value in space.rank1)
    coefficient1 = (
        space.second_norm * h1 - space.prefix_second * h2
    ) / space.gram_det
    coefficient2 = (
        space.prefix_norm * h2 - space.prefix_second * h1
    ) / space.gram_det
    p2 = tuple(first * coefficient1 + second * coefficient2
               for first, second in zip(space.prefix, space.second, strict=True))
    added = tuple(right - left for left, right in zip(common, p2, strict=True))
    outside = tuple(value - projected
                    for value, projected in zip(delta, p2, strict=True))
    if any(value != one + two + residual for value, one, two, residual in
           zip(delta, common, added, outside, strict=True)):
        raise AssertionError("field block exact component closure failed")
    if any(weighted_dot(space.weights, left, right) != 0 for left, right in (
        (common, added), (common, outside), (added, outside),
    )):
        raise AssertionError("field block exact W-orthogonality failed")
    total = weighted_dot(space.weights, delta, delta)
    p1_energy = h_old * h_old / space.rank1_norm
    p2_energy = (
        space.second_norm * h1 * h1
        - 2 * space.prefix_second * h1 * h2
        + space.prefix_norm * h2 * h2
    ) / space.gram_det
    energies = (p1_energy, p2_energy - p1_energy, total - p2_energy)
    if any(value < 0 for value in energies) or sum(energies) != total:
        raise AssertionError("field block bordered-Gram energies do not close")
    vectors = (common, added, outside)
    if tuple(weighted_dot(space.weights, value, value) for value in vectors) != energies:
        raise AssertionError("field block vector/bordered-Gram energies differ")
    return Decomposition(common, added, outside, total, *energies,
                         space.rank1_norm, space.prefix_norm, space.cross,
                         Fraction(0), space.gram_det)


def field_arrays(store: FieldStore, field: str) -> tuple[array, array, int]:
    if field == "flux":
        return store.flux1, store.flux2, FLOORS
    if field == "source":
        return store.source1, store.source2, FLOORS
    if field == "current":
        return store.current1, store.current2, FLOORS + 1
    raise AssertionError(f"unknown field {field!r}")


def audit_fields(raw: RawData, spaces: tuple[ProjectorSpace, ...]) -> tuple[
    list[list[str]], list[list[str]], dict[str, str],
    list[list[list[Fraction]]], list[list[list[Fraction]]],
]:
    block_rows: list[list[str]] = []
    global_rows: list[list[str]] = []
    classes: dict[str, str] = {}
    delta_n = [[[Fraction(0) for _ in range(3)] for _ in range(GROUPS)]
               for _ in range(SNAPSHOTS)]
    delta_d = [[[Fraction(0) for _ in range(3)] for _ in range(GROUPS)]
               for _ in range(SNAPSHOTS)]
    areas = tuple(raw.geometry[(radial - 1) * FLOORS + 1].area
                  for radial in range(1, RADIAL_REGIONS + 1))
    dz = tuple(raw.geometry[floor].dz for floor in range(1, FLOORS + 1))
    snapshots = tuple(raw.geometry[floor].snapshot
                      for floor in range(1, FLOORS + 1))
    for field in ("flux", "source", "current"):
        branch1, branch2, axial_count = field_arrays(raw.fields, field)
        aggregate = [Fraction(0) for _ in range(4)]
        outside_zero = True
        for axial in range(1, axial_count + 1):
            for group in range(1, GROUPS + 1):
                delta = tuple(
                    Fraction.from_float(float(branch2[
                        flat_index(group, axial, radial, axial_count)
                    ])) - Fraction.from_float(float(branch1[
                        flat_index(group, axial, radial, axial_count)
                    ]))
                    for radial in range(1, RADIAL_REGIONS + 1)
                )
                result = decompose_space(spaces[group - 1], delta)
                energies = (result.total_energy, result.common_energy,
                            result.added_energy, result.outside_energy)
                for index, value in enumerate(energies):
                    aggregate[index] += value
                outside_zero = outside_zero and all(value == 0
                                                     for value in result.outside)
                block_rows.append([
                    field, str(axial), str(group), str(RADIAL_REGIONS),
                    *(output_number(value) for value in energies),
                ])
                components = (result.common, result.added, result.outside)
                if field == "flux":
                    snapshot = snapshots[axial - 1] - 1
                    for component_index, component in enumerate(components):
                        delta_d[snapshot][group - 1][component_index] += sum(
                            (areas[radial] * dz[axial - 1] * component[radial]
                             for radial in range(RADIAL_REGIONS)), Fraction(0)
                        )
                elif field == "current":
                    for component_index, component in enumerate(components):
                        weighted = sum(
                            (areas[radial] * component[radial]
                             for radial in range(RADIAL_REGIONS)), Fraction(0)
                        )
                        if axial > 1:
                            snapshot = snapshots[axial - 2] - 1
                            delta_n[snapshot][group - 1][component_index] += weighted
                        if axial <= FLOORS:
                            snapshot = snapshots[axial - 1] - 1
                            delta_n[snapshot][group - 1][component_index] -= weighted
        if aggregate[0] != sum(aggregate[1:], Fraction(0)):
            raise AssertionError(f"{field} global orthogonal energy does not close")
        fractions = ((Fraction(0),) * 3 if aggregate[0] == 0 else
                     tuple(value / aggregate[0] for value in aggregate[1:]))
        classification = ("PROJECTOR-TWO-TERM-EXACT" if outside_zero else
                          "PROJECTOR-WITH-OFFSPACE")
        classes[field] = classification
        global_rows.append([
            field, str(axial_count * GROUPS),
            str(axial_count * GROUPS * RADIAL_REGIONS),
            *(output_number(value) for value in aggregate),
            *(output_number(value) for value in fractions), classification,
        ])
    return block_rows, global_rows, classes, delta_n, delta_d


def binary32_sub(left: float, right: float) -> float:
    return f32(left - right)


def binary32_add(left: float, right: float) -> float:
    return f32(left + right)


def binary32_mul(left: float, right: float) -> float:
    return f32(left * right)


def binary32_div(left: float, right: float) -> float:
    if right == 0.0:
        raise AssertionError("binary32 division by zero")
    return f32(left / right)


def leakage_primitives(raw: RawData) -> tuple[
    list[list[Fraction]], list[list[Fraction]],
    list[list[Fraction]], list[list[Fraction]],
]:
    n1 = [[Fraction(0) for _ in range(GROUPS)] for _ in range(SNAPSHOTS)]
    d1 = [[Fraction(0) for _ in range(GROUPS)] for _ in range(SNAPSHOTS)]
    n2 = [[Fraction(0) for _ in range(GROUPS)] for _ in range(SNAPSHOTS)]
    d2 = [[Fraction(0) for _ in range(GROUPS)] for _ in range(SNAPSHOTS)]
    for group in range(1, GROUPS + 1):
        for floor in range(1, FLOORS + 1):
            snapshot = raw.geometry[floor].snapshot - 1
            dz = raw.geometry[floor].dz
            for radial in range(1, RADIAL_REGIONS + 1):
                area = raw.geometry[(radial - 1) * FLOORS + 1].area
                scalar = flat_index(group, floor, radial, FLOORS)
                left = flat_index(group, floor, radial, FLOORS + 1)
                right = flat_index(group, floor + 1, radial, FLOORS + 1)
                flux1 = Fraction.from_float(float(raw.fields.flux1[scalar]))
                flux2 = Fraction.from_float(float(raw.fields.flux2[scalar]))
                current1_left = Fraction.from_float(float(raw.fields.current1[left]))
                current1_right = Fraction.from_float(float(raw.fields.current1[right]))
                current2_left = Fraction.from_float(float(raw.fields.current2[left]))
                current2_right = Fraction.from_float(float(raw.fields.current2[right]))
                d1[snapshot][group - 1] += area * dz * flux1
                d2[snapshot][group - 1] += area * dz * flux2
                n1[snapshot][group - 1] += area * (current1_right - current1_left)
                n2[snapshot][group - 1] += area * (current2_right - current2_left)
    for snapshot in range(SNAPSHOTS):
        for group in range(GROUPS):
            if d1[snapshot][group] <= 0 or d2[snapshot][group] <= 0:
                raise AssertionError(
                    f"nonpositive exact leakage denominator at "
                    f"{snapshot + 1}/{group + 1}"
                )
    return n1, d1, n2, d2


def production_leakage(raw: RawData, branch: int) -> list[list[float]]:
    if branch not in (1, 2):
        raise AssertionError("production leakage branch must be 1 or 2")
    flux = raw.fields.flux1 if branch == 1 else raw.fields.flux2
    current = raw.fields.current1 if branch == 1 else raw.fields.current2
    result = [[0.0 for _ in range(GROUPS)] for _ in range(SNAPSHOTS)]
    for group in range(1, GROUPS + 1):
        numerator = [0.0 for _ in range(SNAPSHOTS)]
        denominator = [0.0 for _ in range(SNAPSHOTS)]
        for floor in range(1, FLOORS + 1):
            snapshot = raw.geometry[floor].snapshot - 1
            dz = float(raw.geometry[floor].dz)
            for radial in range(1, RADIAL_REGIONS + 1):
                area = float(raw.geometry[(radial - 1) * FLOORS + 1].area)
                left = current[flat_index(group, floor, radial, FLOORS + 1)]
                right = current[flat_index(group, floor + 1, radial, FLOORS + 1)]
                difference = binary32_sub(float(right), float(left))
                numerator[snapshot] = binary32_add(
                    numerator[snapshot], binary32_mul(area, difference)
                )
                scalar = flux[flat_index(group, floor, radial, FLOORS)]
                area_dz = binary32_mul(area, dz)
                denominator[snapshot] = binary32_add(
                    denominator[snapshot], binary32_mul(area_dz, float(scalar))
                )
        for snapshot in range(SNAPSHOTS):
            if denominator[snapshot] <= 0:
                raise AssertionError("nonpositive binary32 leakage denominator")
            result[snapshot][group - 1] = binary32_div(
                numerator[snapshot], denominator[snapshot]
            )
    return result


@dataclass(frozen=True)
class ExactLeakage:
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
    stored_delta: Fraction
    closure: Fraction


def direct_leakage_contributions(
    n1: Fraction, d1: Fraction, n2: Fraction, d2: Fraction,
    delta_n: Sequence[Fraction], delta_d: Sequence[Fraction],
) -> tuple[Fraction, Fraction, Fraction]:
    if len(delta_n) != 3 or len(delta_d) != 3:
        raise AssertionError("direct leakage requires exactly three components")
    if d1 <= 0 or d2 <= 0:
        raise AssertionError("direct leakage denominator is nonpositive")
    if sum(delta_n, Fraction(0)) != n2 - n1:
        raise AssertionError("direct leakage numerator increments do not close")
    if sum(delta_d, Fraction(0)) != d2 - d1:
        raise AssertionError("direct leakage denominator increments do not close")
    contributions = tuple(
        (dn * d1 - n1 * dd) / (d1 * d2)
        for dn, dd in zip(delta_n, delta_d, strict=True)
    )
    if n2 / d2 - n1 / d1 != sum(contributions, Fraction(0)):
        raise AssertionError("direct leakage algebraic contributions do not close")
    return contributions  # type: ignore[return-value]


def audit_leakage(
    raw: RawData, delta_n: list[list[list[Fraction]]],
    delta_d: list[list[list[Fraction]]],
) -> tuple[list[ExactLeakage], list[list[str]]]:
    n1, d1, n2, d2 = leakage_primitives(raw)
    production1 = production_leakage(raw, 1)
    production2 = production_leakage(raw, 2)
    exact_rows: list[ExactLeakage] = []
    public_rows: list[list[str]] = []
    for snapshot in range(1, SNAPSHOTS + 1):
        for group in range(1, GROUPS + 1):
            previous, stored1_float, stored2_float = raw.leakage[snapshot, group]
            del previous
            if f32_bits(production1[snapshot - 1][group - 1]) != f32_bits(stored1_float):
                raise AssertionError(f"rank1 SPOLEAK bits differ at {snapshot}/{group}")
            if f32_bits(production2[snapshot - 1][group - 1]) != f32_bits(stored2_float):
                raise AssertionError(f"rank2 SPOLEAK bits differ at {snapshot}/{group}")
            index_s, index_g = snapshot - 1, group - 1
            left = n1[index_s][index_g] / d1[index_s][index_g]
            right = n2[index_s][index_g] / d2[index_s][index_g]
            contributions = direct_leakage_contributions(
                n1[index_s][index_g], d1[index_s][index_g],
                n2[index_s][index_g], d2[index_s][index_g],
                delta_n[index_s][index_g], delta_d[index_s][index_g],
            )
            delta = right - left
            if delta != sum(contributions, Fraction(0)):
                raise AssertionError(f"exact leakage identity (6) fails at {snapshot}/{group}")
            stored1 = Fraction.from_float(stored1_float)
            stored2 = Fraction.from_float(stored2_float)
            publication = (stored2 - right) - (stored1 - left)
            stored_delta = stored2 - stored1
            closure = stored_delta - sum(contributions, Fraction(0)) - publication
            if closure != 0:
                raise AssertionError(f"stored leakage identity (7) fails at {snapshot}/{group}")
            item = ExactLeakage(
                snapshot, group, n1[index_s][index_g], d1[index_s][index_g],
                n2[index_s][index_g], d2[index_s][index_g], left, right,
                stored1, stored2, delta, contributions, publication,
                stored_delta, closure,
            )
            exact_rows.append(item)
            values = (item.n1, item.d1, item.n2, item.d2, item.l1, item.l2,
                      item.stored1, item.stored2, item.delta, *item.components,
                      item.publication, item.stored_delta, item.closure)
            public_rows.append([
                str(snapshot), str(group),
                *(output_number(value) for value in values),
            ])
    return exact_rows, public_rows


@dataclass(frozen=True)
class PhiReplay:
    scale: float
    dot: float
    current_norm2: float
    previous_norm2: float
    residual2: float
    residual: float


def replay_rleak(raw: RawData, branch: str) -> tuple[
    float, float, tuple[int, int], float
]:
    if branch not in ("rank1", "rank2"):
        raise AssertionError("invalid leakage residual branch")
    delta = current_scale = previous_scale = 0.0
    location = (1, 1)
    column = 1 if branch == "rank1" else 2
    for snapshot in range(1, SNAPSHOTS + 1):
        for group in range(1, GROUPS + 1):
            values = raw.leakage[snapshot, group]
            current, previous = values[column], values[0]
            difference = abs(current - previous)
            if difference > delta:
                delta, location = difference, (snapshot, group)
            current_scale = max(current_scale, abs(current))
            previous_scale = max(previous_scale, abs(previous))
    scale = max(current_scale, previous_scale)
    if scale == 0.0:
        if delta != 0.0:
            raise AssertionError("zero leakage scale has nonzero delta")
        residual = 0.0
    else:
        residual = delta / scale
    if not all(math.isfinite(value) and value >= 0
               for value in (delta, scale, residual)):
        raise AssertionError(f"{branch} leakage replay is invalid")
    return residual, scale, location, delta


def replay_phi(cells: Sequence[ArchiveCell], branch: str) -> PhiReplay:
    if branch not in ("rank1", "rank2"):
        raise AssertionError("invalid radial residual branch")
    dot = current_norm = previous_norm = 0.0
    for item in cells:
        current = item.rank1 if branch == "rank1" else item.rank2
        dot = dot + (item.volume * current) * item.previous
        current_norm = current_norm + (item.volume * current) * current
        previous_norm = previous_norm + (item.volume * item.previous) * item.previous
    if not all(math.isfinite(value) for value in (dot, current_norm, previous_norm)):
        raise AssertionError(f"{branch} radial replay primitive is non-finite")
    if current_norm <= 0 or previous_norm <= 0:
        raise AssertionError(f"{branch} radial replay norm is nonpositive")
    scale = dot / previous_norm
    residual2 = 0.0
    for item in cells:
        current = item.rank1 if branch == "rank1" else item.rank2
        difference = current - scale * item.previous
        residual2 = residual2 + item.volume * (difference * difference)
    if not math.isfinite(residual2) or residual2 < 0:
        raise AssertionError(f"{branch} radial residual square is invalid")
    residual = math.sqrt(residual2 / current_norm)
    if not math.isfinite(residual) or residual < 0:
        raise AssertionError(f"{branch} radial residual is invalid")
    return PhiReplay(scale, dot, current_norm, previous_norm, residual2, residual)


def residual_classification(
    rank1: tuple[float, float, float], rank2: tuple[float, float, float],
) -> str:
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


def audit_residuals(
    raw: RawData, exact_leakage: Sequence[ExactLeakage],
    field_classes: dict[str, str],
) -> tuple[list[list[str]], list[list[str]], list[list[str]],
           dict[str, tuple[float, float, float]]]:
    previous_k = raw.anchors["previous", "iter_k"]
    if not isinstance(previous_k, float):
        raise AssertionError("previous k anchor type differs")
    rows: list[list[str]] = []
    vectors: dict[str, tuple[float, float, float]] = {}
    leak_info: dict[str, tuple[float, float, tuple[int, int], float]] = {}
    phi_rows: list[list[str]] = []
    for rank, branch in enumerate(("rank1", "rank2"), 1):
        current_k = raw.anchors[branch, "iter_k"]
        if not isinstance(current_k, float):
            raise AssertionError(f"{branch} k anchor type differs")
        r_rho = abs(1.0 / current_k - 1.0 / previous_k)
        r_leak, leak_scale, location, leak_delta = replay_rleak(raw, branch)
        phi = replay_phi(raw.archive, branch)
        for name, actual in (("r_rho", r_rho), ("r_leak", r_leak),
                             ("r_phi", phi.residual)):
            expected = raw.anchors[branch, name]
            if not isinstance(expected, float) or f64_bits(actual) != f64_bits(expected):
                raise AssertionError(f"{branch} {name} does not bit-match archive")
        coupled = int(r_rho <= float(COUPLED_GATE)
                      and r_leak <= float(COUPLED_GATE)
                      and phi.residual <= float(COUPLED_GATE))
        rows.append([
            str(rank), output_number(r_rho), output_number(r_leak),
            output_number(phi.residual), output_number(leak_delta),
            output_number(leak_scale), output_number(phi.scale),
            output_number(phi.dot), output_number(phi.current_norm2),
            output_number(phi.previous_norm2), output_number(phi.residual2),
            str(coupled),
        ])
        phi_rows.append(rows[-1][6:11])
        vectors[branch] = (r_rho, r_leak, phi.residual)
        leak_info[branch] = (r_leak, leak_scale, location, leak_delta)
    if phi_rows[0] != phi_rows[1]:
        raise AssertionError("rank1/rank2 radial replay primitives differ")

    rank1_location = leak_info["rank1"][2]
    rank2_location = leak_info["rank2"][2]
    cross_abs = Fraction(-1)
    cross_location = (1, 1)
    for snapshot in range(1, SNAPSHOTS + 1):
        for group in range(1, GROUPS + 1):
            _, left, right = raw.leakage[snapshot, group]
            value = abs(Fraction.from_float(right) - Fraction.from_float(left))
            if value > cross_abs:
                cross_abs, cross_location = value, (snapshot, group)
    stored = raw.leakage[rank2_location]
    exact = exact_leakage[(rank2_location[0] - 1) * GROUPS
                          + rank2_location[1] - 1]
    magnitudes = tuple(abs(value) for value in exact.components)
    largest = max(magnitudes)
    component_names = ("common_b1", "added_b2", "outside_b2")
    largest_names = "|".join(
        name for name, magnitude in zip(component_names, magnitudes, strict=True)
        if magnitude == largest
    )
    summary = [[
        output_number(leak_info["rank1"][0]),
        output_number(leak_info["rank2"][0]),
        str(rank1_location[0]), str(rank1_location[1]),
        str(rank2_location[0]), str(rank2_location[1]),
        str(cross_location[0]), str(cross_location[1]),
        output_number(cross_abs),
        output_number(Fraction.from_float(stored[1]) - Fraction.from_float(stored[0])),
        output_number(Fraction.from_float(stored[2]) - Fraction.from_float(stored[0])),
        *(output_number(value) for value in exact.components),
        output_number(exact.publication), largest_names,
    ]]
    classification = residual_classification(vectors["rank1"], vectors["rank2"])
    classifications = [
        ["flux", field_classes["flux"]],
        ["source", field_classes["source"]],
        ["current", field_classes["current"]],
        ["radial_snapshot_flux", "RANK1-RANK2-EXACT"],
        ["residual_vector", classification],
    ]
    return rows, summary, classifications, vectors


def verify_derived(raw: RawData, derived: Path) -> dict[
    str, tuple[float, float, float]
]:
    require_exact_directory(derived, DERIVED_TABLES, "derived directory")
    spaces, basis_rows = projector_spaces(raw)
    compare_expected_rows(derived / "basis_gate.tsv",
                          DERIVED_HEADERS["basis_gate.tsv"], basis_rows,
                          "derived/basis_gate.tsv")
    block_rows, global_rows, field_classes, delta_n, delta_d = audit_fields(raw, spaces)
    compare_expected_rows(derived / "field_block.tsv",
                          DERIVED_HEADERS["field_block.tsv"], block_rows,
                          "derived/field_block.tsv")
    compare_expected_rows(derived / "field_global.tsv",
                          DERIVED_HEADERS["field_global.tsv"], global_rows,
                          "derived/field_global.tsv")
    exact_leakage, leakage_rows = audit_leakage(raw, delta_n, delta_d)
    compare_expected_rows(
        derived / "leakage_components.tsv",
        DERIVED_HEADERS["leakage_components.tsv"], leakage_rows,
        "derived/leakage_components.tsv",
    )
    residual_rows, summary_rows, classification_rows, vectors = audit_residuals(
        raw, exact_leakage, field_classes,
    )
    compare_expected_rows(derived / "leakage_summary.tsv",
                          DERIVED_HEADERS["leakage_summary.tsv"], summary_rows,
                          "derived/leakage_summary.tsv")
    compare_expected_rows(derived / "residual_replay.tsv",
                          DERIVED_HEADERS["residual_replay.tsv"], residual_rows,
                          "derived/residual_replay.tsv")
    compare_expected_rows(derived / "classification.tsv",
                          DERIVED_HEADERS["classification.tsv"],
                          classification_rows, "derived/classification.tsv")
    return vectors


RESPONSE_HEADER = (
    "rank", "replicate", "system_sha256", "axial_sha256", "state_sha256",
    "outer_iterations", "inner_iterations", "terminal_eigenvalue",
    "terminal_outer_flux", "terminal_inner_flux", "k9", "gbal", "gmax",
    "phi_min", "negative_mass", "nonpositive", "direct_leakage",
    "r_rho", "r_leak", "r_phi", "r_max", "coupled_gate",
)
COMPARISON_HEADER = (
    "classification", "rank1_coupled_gate", "rank2_coupled_gate",
    "rank1_r_rho", "rank2_r_rho", "delta_r_rho", "ratio_r_rho",
    "rank1_r_leak", "rank2_r_leak", "delta_r_leak", "ratio_r_leak",
    "rank1_r_phi", "rank2_r_phi", "delta_r_phi", "ratio_r_phi",
    "rank1_r_max", "rank2_r_max", "delta_r_max", "ratio_r_max",
)


def verify_parent_tables(
    response_path: Path, comparison_path: Path,
    vectors: dict[str, tuple[float, float, float]], args: argparse.Namespace,
    raw: RawData,
) -> None:
    if digest(response_path) != PARENT_TABLE_HASHES["response"]:
        raise AssertionError("sealed parent response.tsv hash differs")
    if digest(comparison_path) != PARENT_TABLE_HASHES["comparison"]:
        raise AssertionError("sealed parent comparison.tsv hash differs")
    response = table_rows(response_path, RESPONSE_HEADER, "parent response")
    keys = [(integer(row["rank"], "parent response rank"), row["replicate"])
            for row in response]
    if keys != [(1, "a"), (1, "b"), (2, "a"), (2, "b")]:
        raise AssertionError("parent response row product differs")
    path_sets = {
        (1, "a"): (args.rank1_system_a, args.rank1_axial_a, args.rank1_state_a),
        (1, "b"): (args.rank1_system_b, args.rank1_axial_b, args.rank1_state_b),
        (2, "a"): (args.rank2_system_a, args.rank2_axial_a, args.rank2_state_a),
        (2, "b"): (args.rank2_system_b, args.rank2_axial_b, args.rank2_state_b),
    }
    for row, key in zip(response, keys, strict=True):
        expected_hashes = tuple(digest(path) for path in path_sets[key])
        if tuple(row[name] for name in
                 ("system_sha256", "axial_sha256", "state_sha256")) != expected_hashes:
            raise AssertionError(f"parent response hashes differ for {key}")
        for name in ("outer_iterations", "inner_iterations", "nonpositive",
                     "coupled_gate"):
            integer(row[name], f"parent response {key} {name}")
        for name in RESPONSE_HEADER[7:15] + RESPONSE_HEADER[16:21]:
            floating(row[name], f"parent response {key} {name}")
    for start in (0, 2):
        left = dict(response[start])
        right = dict(response[start + 1])
        left.pop("replicate")
        right.pop("replicate")
        if left != right:
            raise AssertionError(f"parent rank {start // 2 + 1} A/B response differs")

    endpoint_map = {
        "iter_k": "k9", "gbal": "gbal", "gbal_max": "gmax",
        "phi_min": "phi_min", "negative_mass": "negative_mass",
    }
    parent_vectors: dict[str, tuple[float, float, float]] = {}
    for rank, branch, row in ((1, "rank1", response[0]),
                              (2, "rank2", response[2])):
        del rank
        for anchor_name, response_name in endpoint_map.items():
            endpoint = raw.anchors[branch, anchor_name]
            parent_endpoint = floating(
                row[response_name], f"parent {branch} {response_name}"
            )
            # The sealed parent endpoint line contains exactly six digits
            # after the decimal in exponential notation.  Match that locked
            # serialization exactly; this is an endpoint check, not a claim
            # that GBAL or its maximum has been recomputed here.
            if not isinstance(endpoint, float) or \
               f"{endpoint:.6e}" != f"{parent_endpoint:.6e}":
                raise AssertionError(
                    f"{branch} {anchor_name} endpoint does not match parent response"
                )
        nonpositive = raw.anchors[branch, "nonpositive"]
        if not isinstance(nonpositive, int) or nonpositive != integer(
            row["nonpositive"], f"parent {branch} nonpositive"
        ):
            raise AssertionError(f"{branch} nonpositive endpoint differs")
        parent_vector = tuple(
            floating(row[name], f"parent {branch} {name}")
            for name in ("r_rho", "r_leak", "r_phi")
        )
        parent_vectors[branch] = parent_vector
        for name, value, published in zip(
            ("r_rho", "r_leak", "r_phi"), vectors[branch], parent_vector,
            strict=True,
        ):
            # Parent residual records are sealed at ES23.15 precision.  The
            # raw archive retains the binary64 value; bind the two by the
            # exact archived serialization, never by a numerical tolerance.
            if f"{value:.15E}" != f"{published:.15E}":
                raise AssertionError(f"parent {branch} {name} differs from replay")
        if f64_bits(max(parent_vector)) != f64_bits(floating(
            row["r_max"], f"parent {branch} r_max"
        )):
            raise AssertionError(f"parent {branch} r_max differs from parent vector")

    comparison = table_rows(
        comparison_path, COMPARISON_HEADER, "parent comparison"
    )
    if len(comparison) != 1:
        raise AssertionError("parent comparison must contain one row")
    row = comparison[0]
    classification = residual_classification(vectors["rank1"], vectors["rank2"])
    parent_classification = residual_classification(
        parent_vectors["rank1"], parent_vectors["rank2"]
    )
    if row["classification"] != classification or classification != parent_classification:
        raise AssertionError("parent residual classification differs")
    expected_gate = {
        "rank1_coupled_gate": int(max(parent_vectors["rank1"]) <= float(COUPLED_GATE)),
        "rank2_coupled_gate": int(max(parent_vectors["rank2"]) <= float(COUPLED_GATE)),
    }
    for name, value in expected_gate.items():
        if integer(row[name], f"parent comparison {name}") != value:
            raise AssertionError(f"parent comparison {name} differs")
    names = ("rho", "leak", "phi")
    for index, name in enumerate(names):
        old, new = parent_vectors["rank1"][index], parent_vectors["rank2"][index]
        values = (old, new, new - old, math.inf if old == 0 else new / old)
        columns = (f"rank1_r_{name}", f"rank2_r_{name}",
                   f"delta_r_{name}", f"ratio_r_{name}")
        for column, value in zip(columns, values, strict=True):
            if f64_bits(floating(row[column], f"parent comparison {column}")) != f64_bits(value):
                raise AssertionError(f"parent comparison {column} differs")
    old_max, new_max = max(parent_vectors["rank1"]), max(parent_vectors["rank2"])
    maximums = (old_max, new_max, new_max - old_max,
                math.inf if old_max == 0 else new_max / old_max)
    for column, value in zip(("rank1_r_max", "rank2_r_max", "delta_r_max",
                              "ratio_r_max"), maximums, strict=True):
        if f64_bits(floating(row[column], f"parent comparison {column}")) != f64_bits(value):
            raise AssertionError(f"parent comparison {column} differs")


def imported_modules(tree: ast.AST) -> set[str]:
    result: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            result.add(node.module or "")
    return result


def terminal_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def reducer_source_contract(path: Path) -> None:
    source = require_text(path, "modal reducer source").decode("ascii")
    tree = ast.parse(source, filename=str(path))
    imports = {name.split(".", 1)[0] for name in imported_modules(tree)}
    forbidden_imports = imports & {
        "requests", "urllib", "socket", "http", "ftplib", "subprocess",
    }
    if forbidden_imports:
        raise AssertionError(f"reducer has external imports: {sorted(forbidden_imports)}")
    forbidden_identifiers = {
        "tol", "atol", "rtol", "tolerance", "alpha", "omega", "epsilon",
        "threshold", "damping", "relaxation", "empirical", "calibration",
        "calibrate", "tuning", "cutoff", "fit", "fitted",
    }
    identifiers: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            identifiers.add(node.id.lower())
        elif isinstance(node, ast.Attribute):
            identifiers.add(node.attr.lower())
        elif isinstance(node, ast.arg):
            identifiers.add(node.arg.lower())
        elif isinstance(node, ast.keyword) and node.arg:
            identifiers.add(node.arg.lower())
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            identifiers.add(node.name.lower())
        if isinstance(node, ast.Call):
            name = terminal_name(node.func)
            if name in {"isclose", "allclose"}:
                raise AssertionError(f"reducer calls forbidden {name}()")
            if isinstance(node.func, ast.Name) and name in {
                "eval", "exec", "compile", "__import__",
            }:
                raise AssertionError(f"reducer calls forbidden {name}()")
    controls = identifiers & forbidden_identifiers
    if controls:
        raise AssertionError(f"reducer has adjustable controls: {sorted(controls)}")
    for token in ("Fraction.from_float", "gram2_det", "publication_order",
                  *RAW_TABLES, *DERIVED_TABLES):
        if token not in source:
            raise AssertionError(f"reducer lacks locked token {token!r}")
    checker_tree = ast.parse(Path(__file__).read_text(encoding="ascii"),
                             filename=__file__)
    if any("reduce_rank2_modal_decomposition" in name
           for name in imported_modules(checker_tree)):
        raise AssertionError("checker imports the reducer")


def executable_fortran(source: str) -> str:
    return "\n".join(line.split("!", 1)[0] for line in source.splitlines())


def reader_source_contract(path: Path) -> None:
    source = require_text(path, "modal reader source").decode("ascii")
    executable = executable_fortran(source)
    if re.search(r"^\s*program\s+raw_xsm_rank2_modal\s*$", executable,
                 re.IGNORECASE | re.MULTILINE) is None:
        raise AssertionError("modal reader program declaration differs")
    uses = [" ".join(line.strip().lower().split())
            for line in executable.splitlines()
            if line.lstrip().lower().startswith("use")]
    if not uses or uses[0] != "use ganlib" or any(
        entry != "use ganlib" and not entry.startswith("use, intrinsic ::")
        for entry in uses
    ):
        raise AssertionError(f"modal reader uses unexpected modules: {uses}")
    for mutation in ("LCMPUT", "LCMPDL", "LCMPPD", "LCMPPL", "LCMPTC",
                     "LCMPLC", "LCMEQU", "LCMDEL", "LCMEXP", "REDPUT"):
        if re.search(rf"\b{mutation}\s*\(", executable, re.IGNORECASE):
            raise AssertionError(f"modal reader mutates LCM through {mutation}")
    opens = re.findall(r"\bcall\s+LCMOP\s*\(", executable, re.IGNORECASE)
    readonly_opens = re.findall(
        r"\bcall\s+LCMOP\s*\(.{0,400}?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        executable, re.IGNORECASE | re.DOTALL,
    )
    if not opens or len(opens) != len(readonly_opens):
        raise AssertionError("all modal-reader LCMOP calls must be read-only")
    closes = re.findall(r"\bcall\s+LCMCL\s*\(", executable, re.IGNORECASE)
    readonly_closes = re.findall(
        r"\bcall\s+LCMCL\s*\(.{0,120}?,\s*1\s*\)", executable,
        re.IGNORECASE | re.DOTALL,
    )
    if not closes or len(closes) != len(readonly_closes):
        raise AssertionError("all modal-reader LCMCL calls must preserve inputs")
    if re.search(
        r"\bcall\s+(?:SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|FLU[A-Z0-9_]*|"
        r"DRAGON[A-Z0-9_]*|ASM)\s*\(", executable, re.IGNORECASE,
    ):
        raise AssertionError("modal reader calls a transport/SPOT implementation")
    compact = re.sub(r"\s+", "", source.lower())
    for token in ("expected_groups=370", "expected_unknowns=1992",
                  "expected_cells=480", "expected_radial=8",
                  "expected_floors=60", "expected_snapshots=3",
                  "(data%state(9)/=1)", "(data%state(10)/=1)",
                  "(data%state(16)/=expected_anisotropy)",
                  "unknowns.tsv", "archive_cells.tsv", "leakage.tsv"):
        if re.sub(r"\s+", "", token.lower()) not in compact:
            raise AssertionError(f"modal reader lacks locked layout token {token!r}")


def reader_binary_contract(path: Path) -> None:
    require_file(path, "modal reader executable")
    if path.stat().st_mode & 0o111 == 0:
        raise AssertionError("modal reader executable bit is absent")
    result = subprocess.run(["nm", str(path)], capture_output=True, text=True,
                            timeout=30)
    if result.returncode != 0 or re.search(r"lcmop", result.stdout,
                                          re.IGNORECASE) is None:
        raise AssertionError("modal reader binary lacks Ganlib LCMOP")
    if re.search(
        r"spole1|spoleak|spoproj|spoconv|spot1p|spotreffs|\bdragon\b|"
        r"\bflu(?:_|$)|\basm(?:_|$)", result.stdout, re.IGNORECASE,
    ):
        raise AssertionError("modal reader binary contains a solver symbol")


def verify_protocol(path: Path) -> None:
    text = require_text(path, "modal protocol").decode("ascii")
    normalized = " ".join(text.split())
    for value in (*PARENT_MANIFEST_HASHES.values(), *FROZEN_HASHES.values()):
        if text.count(value) != 1:
            raise AssertionError(f"protocol does not lock digest {value}")
    for token in ("Exact nested decomposition", "Exact direct-leakage identity",
                  "Residual replay and reporting rule", "Claim boundary",
                  "performs no transport calculation", "No smallness threshold"):
        if token not in normalized:
            raise AssertionError(f"protocol lacks locked statement {token!r}")


def verify_sha_manifest(root: Path, manifest: Path, label: str) -> None:
    raw = require_text(manifest, label).decode("ascii")
    seen: set[str] = set()
    for line_number, line in enumerate(raw.splitlines(), 1):
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
        if match is None:
            raise AssertionError(f"{label}:{line_number}: malformed sha256sum row")
        expected, relative_text = match.groups()
        relative = Path(relative_text)
        if relative.is_absolute() or ".." in relative.parts:
            raise AssertionError(f"{label}:{line_number}: unsafe manifest path")
        normalized = relative.as_posix()
        if normalized in seen:
            raise AssertionError(f"{label}:{line_number}: duplicate path")
        seen.add(normalized)
        target = root / relative
        require_file(target, f"{label}:{relative_text}", allow_empty=True)
        if digest(target) != expected:
            raise AssertionError(f"{label}:{relative_text}: digest differs")


def verify_parent_manifests(response: Path, comparison: Path) -> None:
    parent = response.parent.parent
    require_directory(parent, "sealed parent artifact")
    if comparison.parent.parent != parent:
        raise AssertionError("parent response/comparison are from different artifacts")
    for name, expected in PARENT_MANIFEST_HASHES.items():
        manifest = parent / name
        require_file(manifest, f"parent {name}")
        if digest(manifest) != expected:
            raise AssertionError(f"parent {name} hash differs")
        verify_sha_manifest(parent, manifest, f"parent {name}")
    symlink_manifest = parent / "symlink_manifest.txt"
    require_file(symlink_manifest, "parent symlink manifest", allow_empty=True)
    if symlink_manifest.read_bytes():
        raise AssertionError("parent artifact records symlinks")


def frozen_input_paths(args: argparse.Namespace) -> dict[str, Path]:
    return {
        "track": args.track, "previous-state": args.previous_state,
        "rank1-system": args.rank1_system_a,
        "rank1-axial": args.rank1_axial_a,
        "rank1-state": args.rank1_state_a,
        "rank2-system": args.rank2_system_a,
        "rank2-axial": args.rank2_axial_a,
        "rank2-state": args.rank2_state_a,
    }


def verify_frozen_inputs(args: argparse.Namespace) -> None:
    for label, path in frozen_input_paths(args).items():
        require_file(path, label)
        if digest(path) != FROZEN_HASHES[label]:
            raise AssertionError(f"{label} frozen hash differs")
    pairs = (
        (args.rank1_system_a, args.rank1_system_b, "rank1 system"),
        (args.rank1_axial_a, args.rank1_axial_b, "rank1 axial"),
        (args.rank1_state_a, args.rank1_state_b, "rank1 state"),
        (args.rank2_system_a, args.rank2_system_b, "rank2 system"),
        (args.rank2_axial_a, args.rank2_axial_b, "rank2 axial"),
        (args.rank2_state_a, args.rank2_state_b, "rank2 state"),
    )
    for left, right, label in pairs:
        require_file(right, f"{label} B")
        if os.path.samefile(left, right):
            raise AssertionError(f"{label} A/B use the same inode")
        compare_bytes(left, right, f"{label} A/B")


BRANCH_ENTRIES = {
    "raw", "derived", "reader.log", "reader.err", "reducer.log", "reducer.err",
}


def verify_branch_layout(path: Path, label: str) -> None:
    require_directory(path, label)
    actual = {entry.name for entry in path.iterdir()}
    if actual != BRANCH_ENTRIES:
        raise AssertionError(
            f"{label} entries differ: missing={sorted(BRANCH_ENTRIES - actual)}, "
            f"extra={sorted(actual - BRANCH_ENTRIES)}"
        )
    require_exact_directory(path / "raw", RAW_TABLES, f"{label}/raw")
    require_exact_directory(path / "derived", DERIVED_TABLES, f"{label}/derived")
    for name in ("reader.log", "reducer.log"):
        require_file(path / name, f"{label}/{name}", allow_empty=True)
    for name in ("reader.err", "reducer.err"):
        require_file(path / name, f"{label}/{name}", allow_empty=True)
        if (path / name).read_bytes():
            raise AssertionError(f"{label}/{name} is not empty")


def expected_reader_stdout() -> bytes:
    return (
        b"RAWRANK2MODAL ROWS 480 2960 370 45880 737040 8880 1110 21\n"
        b"RAWRANK2MODAL COMPLETE\n"
    )


def verify_archived_bundle(run_a: Path, run_b: Path) -> None:
    verify_branch_layout(run_a, "run A")
    verify_branch_layout(run_b, "run B")
    if os.path.samefile(run_a, run_b):
        raise AssertionError("run A/B use the same directory inode")
    for directory, names in (("raw", RAW_TABLES), ("derived", DERIVED_TABLES)):
        for name in names:
            left, right = run_a / directory / name, run_b / directory / name
            if os.path.samefile(left, right):
                raise AssertionError(f"archived A/B {directory}/{name} shares an inode")
            compare_bytes(left, right, f"archived A/B {directory}/{name}")
    for name in ("reader.log", "reader.err", "reducer.log", "reducer.err"):
        compare_bytes(run_a / name, run_b / name, f"archived A/B {name}")
    if (run_a / "reader.log").read_bytes() != expected_reader_stdout():
        raise AssertionError("archived reader stdout differs from locked census")
    if (run_a / "reducer.log").read_bytes():
        raise AssertionError("archived reducer stdout is not the locked empty stream")


STAGED_XSM_NAMES = (
    "track.xsm", "rank1_system.xsm", "rank1_axial.xsm", "rank1_state.xsm",
    "rank2_system.xsm", "rank2_axial.xsm", "rank2_state.xsm",
    "previous_state.xsm",
)


def run_reader(
    reader: Path, source_files: Sequence[Path], root: Path, label: str,
) -> tuple[bytes, Path]:
    if len(source_files) != len(STAGED_XSM_NAMES):
        raise AssertionError("reader replay requires exactly eight XSM inputs")
    work = root / f"work_{label}"
    outdir = root / f"raw_{label}"
    work.mkdir()
    outdir.mkdir()
    original_hashes = tuple(digest(path) for path in source_files)
    for source, name in zip(source_files, STAGED_XSM_NAMES, strict=True):
        require_file(source, f"{label} source {name}")
        if len(name) > 72 or Path(name).name != name:
            raise AssertionError("staged XSM basename is invalid")
        target = work / name
        shutil.copyfile(source, target)
        target.chmod(0o444)
        if target.stat().st_mode & 0o222:
            raise AssertionError(f"staged XSM {name} is writable")
        if digest(target) != digest(source):
            raise AssertionError(f"staged XSM {name} bytes differ")
    result = subprocess.run(
        [str(reader.resolve()), *STAGED_XSM_NAMES, str(outdir.resolve())],
        cwd=work, capture_output=True, timeout=600,
    )
    if tuple(digest(path) for path in source_files) != original_hashes:
        raise AssertionError(f"{label} reader replay changed original XSM bytes")
    for source, name, expected_hash in zip(
        source_files, STAGED_XSM_NAMES, original_hashes, strict=True
    ):
        staged = work / name
        require_file(staged, f"{label} staged {name}")
        if staged.stat().st_mode & 0o222 or digest(staged) != expected_hash or \
           digest(staged) != digest(source):
            raise AssertionError(f"{label} reader changed staged XSM {name}")
    if result.returncode != 0:
        raise AssertionError(
            f"{label} reader replay failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError(f"{label} reader replay wrote to stderr")
    return result.stdout, outdir


def run_reducer(reducer: Path, rawdir: Path, root: Path,
                label: str) -> tuple[bytes, Path]:
    outdir = root / f"derived_{label}"
    outdir.mkdir()
    result = subprocess.run(
        [sys.executable, str(reducer.resolve()), str(rawdir.resolve()),
         str(outdir.resolve())], capture_output=True, timeout=1200,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"{label} reducer replay failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError(f"{label} reducer replay wrote to stderr")
    return result.stdout, outdir


def compare_directory_files(left: Path, right: Path, names: Iterable[str],
                            label: str) -> None:
    require_exact_directory(left, names, f"{label} left")
    require_exact_directory(right, names, f"{label} right")
    for name in names:
        compare_bytes(left / name, right / name, f"{label}/{name}")


def fresh_replay(args: argparse.Namespace, temporary: Path) -> None:
    branches = (
        ("a", args.run_a, (
            args.track, args.rank1_system_a, args.rank1_axial_a,
            args.rank1_state_a, args.rank2_system_a, args.rank2_axial_a,
            args.rank2_state_a, args.previous_state,
        )),
        ("b", args.run_b, (
            args.track, args.rank1_system_b, args.rank1_axial_b,
            args.rank1_state_b, args.rank2_system_b, args.rank2_axial_b,
            args.rank2_state_b, args.previous_state,
        )),
    )
    replay_outputs: list[tuple[Path, Path]] = []
    for label, archived, sources in branches:
        stdout, rawdir = run_reader(args.reader, sources, temporary, label)
        if stdout != (archived / "reader.log").read_bytes() or \
           stdout != expected_reader_stdout():
            raise AssertionError(f"fresh reader {label} stdout differs")
        compare_directory_files(rawdir, archived / "raw", RAW_TABLES,
                                f"fresh reader {label}")
        reducer_stdout, derived = run_reducer(
            args.reducer, rawdir, temporary, label,
        )
        if reducer_stdout != (archived / "reducer.log").read_bytes():
            raise AssertionError(f"fresh reducer {label} stdout differs")
        compare_directory_files(derived, archived / "derived", DERIVED_TABLES,
                                f"fresh reducer {label}")
        replay_outputs.append((rawdir, derived))
    compare_directory_files(replay_outputs[0][0], replay_outputs[1][0],
                            RAW_TABLES, "fresh A/B raw")
    compare_directory_files(replay_outputs[0][1], replay_outputs[1][1],
                            DERIVED_TABLES, "fresh A/B derived")


def evidence_paths(args: argparse.Namespace) -> list[Path]:
    result = [
        args.source, args.reader, args.reducer, args.protocol, args.track,
        args.previous_state, args.parent_response, args.parent_comparison,
        args.rank1_system_a, args.rank1_axial_a, args.rank1_state_a,
        args.rank1_system_b, args.rank1_axial_b, args.rank1_state_b,
        args.rank2_system_a, args.rank2_axial_a, args.rank2_state_a,
        args.rank2_system_b, args.rank2_axial_b, args.rank2_state_b,
    ]
    for branch in (args.run_a, args.run_b):
        result.extend(branch / name for name in
                      ("reader.log", "reader.err", "reducer.log", "reducer.err"))
        result.extend(branch / "raw" / name for name in RAW_TABLES)
        result.extend(branch / "derived" / name for name in DERIVED_TABLES)
    return result


def capture_hashes(paths: Iterable[Path]) -> dict[Path, str]:
    result: dict[Path, str] = {}
    for path in paths:
        require_file(path, f"protected input {path}", allow_empty=True)
        result[path] = digest(path)
    return result


def arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Independently audit the frozen rank-2 modal decomposition."
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--reader", type=Path, required=True)
    parser.add_argument("--reducer", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--track", type=Path, required=True)
    for rank in (1, 2):
        for kind in ("system", "axial", "state"):
            for replicate in ("a", "b"):
                parser.add_argument(f"--rank{rank}-{kind}-{replicate}",
                                    type=Path, required=True)
    parser.add_argument("--previous-state", type=Path, required=True)
    parser.add_argument("--parent-response", type=Path, required=True)
    parser.add_argument("--parent-comparison", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = arguments(argv)
    verify_archived_bundle(args.run_a, args.run_b)
    protected = capture_hashes(evidence_paths(args))
    verify_protocol(args.protocol)
    reader_source_contract(args.source)
    reader_binary_contract(args.reader)
    reducer_source_contract(args.reducer)
    verify_frozen_inputs(args)
    verify_parent_manifests(args.parent_response, args.parent_comparison)
    raw = load_raw(args.run_a / "raw")
    vectors = verify_derived(raw, args.run_a / "derived")
    verify_parent_tables(args.parent_response, args.parent_comparison,
                         vectors, args, raw)
    with tempfile.TemporaryDirectory(prefix="rank2-modal-check-") as temporary:
        fresh_replay(args, Path(temporary))
    if capture_hashes(protected) != protected:
        raise AssertionError("a protected input changed during modal audit")
    print(
        "RANK2 MODAL DECOMPOSITION CHECK PASS: exact P1/P2/off-space, "
        "1110 leakage closures, residual replay, and fresh A/B replay"
    )


if __name__ == "__main__":
    main()
