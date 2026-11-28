#!/usr/bin/env python3
"""Independently audit the frozen residual in nested SPOD spaces.

The reducer explicitly forms nested perpendicular directions.  This checker
does not import it and does not form those vectors.  For each frozen
state/floor/group block it instead uses exact Gram moments

    G_k = B_k^T W B_k,  h_k = B_k^T W d,
    pi_k = h_k^T G_k^-1 h_k,

where ``pi_k`` is evaluated by an exact bordered-determinant identity.  The
four mutually exclusive energies are pi_1, pi_2-pi_1, pi_3-pi_2, and
<d,d>-pi_3.  Every input binary64 value is first lifted with
``Fraction.from_float``; publication converts each exact result to binary64
once and formats it with 17 digits.  No acceptance threshold is used.
"""

from __future__ import annotations

import argparse
import ast
import csv
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile


STATES = (8, 9)
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")
READER_TABLES = ("raw_basis3.tsv", "group_meta3.tsv")

BASIS1_HEADER = ("state", "group", "region", "volume", "basis")
BASIS3_HEADER = (
    "state", "group", "region", "volume", "b1", "b2", "b3",
)
META3_HEADER = (
    "state", "group", "nmode", "nsnap",
    "coeff_1_1", "coeff_1_2", "coeff_1_3",
    "coeff_2_1", "coeff_2_2", "coeff_2_3",
    "coeff_3_1", "coeff_3_2", "coeff_3_3",
    "sigma1", "sigma2", "sigma3", "rec_err", "ortho",
)
ARCHIVED_META_HEADER = (
    "state", "group", "nmode", "nsnap",
    "coeff_1", "coeff_2", "coeff_3",
    "sigma_1", "sigma_2", "sigma_3", "rec_err", "ortho",
)
CELL_REQUIRED = (
    "state", "floor", "group", "region", "volume", "balance_used",
)

# These public headers are locked to the reducer contract.  If that source is
# revised, the checker must be revised independently and the archived artifact
# regenerated; header adaptation is deliberately not implicit.
BASIS_EQ_HEADER = (
    "state", "group", "count", "archived_norm2", "nested_norm2",
    "cross", "span_gap", "projector_distance2",
)
BLOCK_HEADER = (
    "state", "floor", "group", "count", "total_norm2", "in_b1_norm2",
    "added_b2_norm2", "added_b3_norm2", "outside_b3_norm2",
)
SUMMARY_VALUES = (
    "block_count", "count", "total_norm2", "in_b1_norm2",
    "added_b2_norm2", "added_b3_norm2", "outside_b3_norm2",
    "in_b1_fraction", "added_b2_fraction", "added_b3_fraction",
    "outside_b3_fraction", "prefix1_fraction", "prefix2_fraction",
    "prefix3_fraction",
)
HEADERS = {
    "basis_equivalence.tsv": BASIS_EQ_HEADER,
    "block.tsv": BLOCK_HEADER,
    "floor.tsv": ("state", "floor", *SUMMARY_VALUES),
    "group.tsv": ("state", "group", *SUMMARY_VALUES),
    "global.tsv": ("state", *SUMMARY_VALUES),
}
DERIVED_TABLES = tuple(HEADERS)

INTEGER_FIELDS = {
    "state", "floor", "group", "region", "nmode", "nsnap", "count",
    "block_count",
}
F32_BASIS3_FIELDS = {
    "volume", "b1", "b2", "b3",
    *(f"coeff_{mode}_{snap}" for mode in range(1, 4)
      for snap in range(1, 4)),
}
F32_ARCHIVED_FIELDS = {"volume", "basis", "coeff_1", "coeff_2", "coeff_3"}


def require_file(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")


def validate_text(path: Path, label: str) -> None:
    require_file(path, label)
    final = b""
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            if b"\r" in chunk:
                raise AssertionError(f"{label} has noncanonical line endings")
            final = chunk[-1:]
    if final != b"\n":
        raise AssertionError(f"{label} has noncanonical line endings")


def require_text(path: Path, label: str) -> bytes:
    validate_text(path, label)
    return path.read_bytes()


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def integer(text: str, label: str) -> int:
    token = text.strip()
    if re.fullmatch(r"[-+]?\d+", token) is None:
        raise AssertionError(f"{label} is not an integer: {text!r}")
    return int(token)


def exact_number(text: str, label: str) -> Fraction:
    token = text.strip()
    if NUMBER.fullmatch(token) is None:
        raise AssertionError(f"{label} is not a floating value: {text!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label} is non-finite")
    return Fraction.from_float(value)


def f64_bits(value: Fraction) -> int:
    return struct.unpack(">Q", struct.pack(">d", float(value)))[0]


def f32(value: float) -> float:
    return struct.unpack(">f", struct.pack(">f", value))[0]


def require_promoted_f32(value: Fraction, label: str) -> None:
    promoted = float(value)
    if f64_bits(value) != struct.unpack(
        ">Q", struct.pack(">d", f32(promoted))
    )[0]:
        raise AssertionError(f"{label} is not an exact REAL32 promotion")


def read_table(
    path: Path, header: tuple[str, ...], label: str,
) -> list[dict[str, int | Fraction]]:
    raw = require_text(path, label)
    table = list(csv.reader(
        raw.decode("ascii", errors="strict").splitlines(),
        delimiter="\t", strict=True,
    ))
    if not table or tuple(table[0]) != header:
        raise AssertionError(f"{label} header differs from the locked schema")
    rows: list[dict[str, int | Fraction]] = []
    for line, fields in enumerate(table[1:], 2):
        if len(fields) != len(header):
            raise AssertionError(f"{label}:{line}: wrong field count")
        row: dict[str, int | Fraction] = {}
        for name, field in zip(header, fields, strict=True):
            row[name] = (
                integer(field, f"{label}:{line}:{name}")
                if name in INTEGER_FIELDS
                else exact_number(field, f"{label}:{line}:{name}")
            )
        rows.append(row)
    return rows


def as_int(row: dict[str, int | Fraction], name: str) -> int:
    value = row[name]
    if not isinstance(value, int):
        raise AssertionError(f"internal integer type failure for {name}")
    return value


def as_fraction(row: dict[str, int | Fraction], name: str) -> Fraction:
    value = row[name]
    if isinstance(value, int):
        raise AssertionError(f"internal real type failure for {name}")
    return value


def expected_keys(groups: int, regions: int) -> list[tuple[int, int, int]]:
    return [
        (state, group, region)
        for state in STATES for group in range(1, groups + 1)
        for region in range(1, regions + 1)
    ]


def load_bases(
    basis1_path: Path, basis3_path: Path, groups: int, regions: int,
) -> tuple[
    dict[tuple[int, int, int], tuple[Fraction, Fraction]],
    dict[tuple[int, int, int], tuple[Fraction, tuple[Fraction, ...]]],
]:
    old_rows = read_table(basis1_path, BASIS1_HEADER, "archived rank-one basis")
    new_rows = read_table(basis3_path, BASIS3_HEADER, "nested rank-three basis")
    keys = expected_keys(groups, regions)
    old_keys = [
        (as_int(row, "state"), as_int(row, "group"), as_int(row, "region"))
        for row in old_rows
    ]
    new_keys = [
        (as_int(row, "state"), as_int(row, "group"), as_int(row, "region"))
        for row in new_rows
    ]
    if old_keys != keys or new_keys != keys:
        raise AssertionError("basis tables are not canonical complete products")
    old: dict[tuple[int, int, int], tuple[Fraction, Fraction]] = {}
    new: dict[
        tuple[int, int, int], tuple[Fraction, tuple[Fraction, ...]]
    ] = {}
    area_reference: dict[int, Fraction] = {}
    for key, old_row, new_row in zip(keys, old_rows, new_rows, strict=True):
        old_area = as_fraction(old_row, "volume")
        new_area = as_fraction(new_row, "volume")
        if old_area <= 0 or new_area != old_area:
            raise AssertionError(f"basis area mismatch at {key}")
        if area_reference.setdefault(key[2], new_area) != new_area:
            raise AssertionError(f"basis area changes across state/group at {key}")
        old_b = as_fraction(old_row, "basis")
        columns = tuple(as_fraction(new_row, f"b{mode}") for mode in range(1, 4))
        for name in F32_ARCHIVED_FIELDS & set(BASIS1_HEADER):
            require_promoted_f32(as_fraction(old_row, name), f"basis1 {key}:{name}")
        for name in ("volume", "b1", "b2", "b3"):
            require_promoted_f32(as_fraction(new_row, name), f"basis3 {key}:{name}")
        old[key] = (old_area, old_b)
        new[key] = (new_area, columns)
    return old, new


def load_metadata(
    archived_path: Path, nested_path: Path, groups: int,
) -> None:
    archived = read_table(
        archived_path, ARCHIVED_META_HEADER, "archived rank-one POD metadata"
    )
    nested = read_table(nested_path, META3_HEADER, "nested rank-three metadata")
    wanted = [(state, group) for state in STATES for group in range(1, groups + 1)]
    for rows, label in ((archived, "archived"), (nested, "nested")):
        actual = [(as_int(row, "state"), as_int(row, "group")) for row in rows]
        if actual != wanted:
            raise AssertionError(f"{label} POD metadata are not canonical")
    for key, old, new in zip(wanted, archived, nested, strict=True):
        if (as_int(old, "nmode"), as_int(old, "nsnap")) != (1, 3):
            raise AssertionError(f"archived POD dimensions differ at {key}")
        if (as_int(new, "nmode"), as_int(new, "nsnap")) != (3, 3):
            raise AssertionError(f"nested POD dimensions differ at {key}")
        for name in F32_ARCHIVED_FIELDS & set(ARCHIVED_META_HEADER):
            require_promoted_f32(as_fraction(old, name), f"archived {key}:{name}")
        for name in F32_BASIS3_FIELDS & set(META3_HEADER):
            require_promoted_f32(as_fraction(new, name), f"nested {key}:{name}")
        sigma = tuple(as_fraction(new, f"sigma{mode}") for mode in range(1, 4))
        if not (sigma[0] >= sigma[1] >= sigma[2] > 0):
            raise AssertionError(f"nested singular values are invalid at {key}")
        for mode in range(1, 4):
            old_sigma = as_fraction(old, f"sigma_{mode}")
            if f64_bits(old_sigma) != f64_bits(sigma[mode - 1]):
                raise AssertionError(
                    f"archived/nested sigma{mode} bits differ at {key}"
                )
        if as_fraction(new, "rec_err") < 0 or as_fraction(new, "ortho") < 0:
            raise AssertionError(f"negative POD diagnostic at {key}")


def dot(
    weights: list[Fraction], left: list[Fraction], right: list[Fraction],
) -> Fraction:
    return sum(
        (weight * a * b for weight, a, b in zip(weights, left, right, strict=True)),
        Fraction(0),
    )


def determinant(matrix: list[list[Fraction]]) -> Fraction:
    size = len(matrix)
    if any(len(row) != size for row in matrix):
        raise AssertionError("internal non-square determinant")
    if size == 0:
        return Fraction(1)
    if size == 1:
        return matrix[0][0]
    result = Fraction(0)
    sign = 1
    for column in range(size):
        minor = [
            row[:column] + row[column + 1:]
            for row in matrix[1:]
        ]
        result += sign * matrix[0][column] * determinant(minor)
        sign = -sign
    return result


def projection_energy(
    gram: list[list[Fraction]], moment: list[Fraction], rank: int,
) -> Fraction:
    leading = [row[:rank] for row in gram[:rank]]
    det_gram = determinant(leading)
    if det_gram <= 0:
        raise AssertionError(f"rank-{rank} exact Gram determinant is nonpositive")
    h = moment[:rank]
    bordered = [
        [*leading[row], h[row]] for row in range(rank)
    ]
    bordered.append([*h, Fraction(0)])
    result = -determinant(bordered) / det_gram
    if result < 0:
        raise AssertionError(f"rank-{rank} projected energy is negative")
    return result


def basis_equivalence_rows(
    old: dict[tuple[int, int, int], tuple[Fraction, Fraction]],
    new: dict[tuple[int, int, int], tuple[Fraction, tuple[Fraction, ...]]],
    groups: int,
    regions: int,
) -> list[dict[str, int | Fraction]]:
    result: list[dict[str, int | Fraction]] = []
    for state in STATES:
        for group in range(1, groups + 1):
            weights = [old[state, group, region][0] for region in range(1, regions + 1)]
            archived = [old[state, group, region][1] for region in range(1, regions + 1)]
            nested = [new[state, group, region][1][0] for region in range(1, regions + 1)]
            old_norm = dot(weights, archived, archived)
            new_norm = dot(weights, nested, nested)
            cross = dot(weights, archived, nested)
            if old_norm <= 0 or new_norm <= 0:
                raise AssertionError(f"zero rank-one basis at {(state, group)}")
            span_gap = old_norm * new_norm - cross * cross
            if span_gap != 0:
                raise AssertionError(
                    f"archived B1 and nested B1 spans differ at {(state, group)}"
                )
            for left in range(regions):
                for right in range(left + 1, regions):
                    if archived[left] * nested[right] != archived[right] * nested[left]:
                        raise AssertionError(
                            f"exact rank-one minor differs at {(state, group)}"
                        )
            distance = Fraction(2) - Fraction(2) * cross * cross / (
                old_norm * new_norm
            )
            if distance != 0:
                raise AssertionError("exact rank-one projector distance is nonzero")
            result.append({
                "state": state, "group": group, "count": regions,
                "archived_norm2": old_norm, "nested_norm2": new_norm,
                "cross": cross, "span_gap": span_gap,
                "projector_distance2": distance,
            })
    return result


def new_summary() -> dict[str, int | float]:
    return {
        "block_count": 0, "count": 0, "total_norm2": 0.0,
        "in_b1_norm2": 0.0, "added_b2_norm2": 0.0,
        "added_b3_norm2": 0.0, "outside_b3_norm2": 0.0,
    }


def add_summary(
    table: dict[tuple[int, ...], dict[str, int | float]],
    key: tuple[int, ...], count: int, published_energies: tuple[float, ...],
) -> None:
    target = table.setdefault(key, new_summary())
    target["block_count"] = int(target["block_count"]) + 1
    target["count"] = int(target["count"]) + count
    for name, value in zip((
        "total_norm2", "in_b1_norm2", "added_b2_norm2",
        "added_b3_norm2", "outside_b3_norm2",
    ), published_energies, strict=True):
        target[name] = float(target[name]) + value
        if not math.isfinite(float(target[name])):
            raise AssertionError(f"non-finite binary64 aggregate at {key}")


def complete_summary(row: dict[str, int | float]) -> dict[str, int | float]:
    total = float(row["total_norm2"])
    components = tuple(
        float(row[name]) for name in (
            "in_b1_norm2", "added_b2_norm2", "added_b3_norm2",
            "outside_b3_norm2",
        )
    )
    if total == 0.0:
        if any(value != 0.0 for value in components):
            raise AssertionError("zero aggregate total has nonzero components")
        fractions = (0.0,) * 7
    else:
        fractions = (
            components[0] / total, components[1] / total,
            components[2] / total, components[3] / total,
            components[0] / total,
            (components[0] + components[1]) / total,
            ((components[0] + components[1]) + components[2]) / total,
        )
    result = dict(row)
    for name, value in zip(
        (
            "in_b1_fraction", "added_b2_fraction", "added_b3_fraction",
            "outside_b3_fraction", "prefix1_fraction", "prefix2_fraction",
            "prefix3_fraction",
        ),
        fractions, strict=True,
    ):
        result[name] = value
    return result


def published(value: Fraction) -> str:
    try:
        result = float(value)
    except OverflowError as exc:
        raise AssertionError("exact output does not fit in binary64") from exc
    if not math.isfinite(result):
        raise AssertionError("exact output is non-finite after publication")
    return f"{result:.17e}"


def write_rows(
    path: Path, header: tuple[str, ...],
    rows: list[dict[str, int | float | Fraction]],
) -> None:
    with path.open("x", encoding="ascii", newline="") as stream:
        stream.write("\t".join(header) + "\n")
        for row in rows:
            fields: list[str] = []
            for name in header:
                value = row[name]
                if isinstance(value, int):
                    fields.append(str(value))
                elif isinstance(value, Fraction):
                    fields.append(published(value))
                else:
                    if not math.isfinite(value):
                        raise AssertionError("non-finite public aggregate")
                    fields.append(f"{value:.17e}")
            stream.write("\t".join(fields) + "\n")


def construct_expected(
    cells_path: Path,
    old: dict[tuple[int, int, int], tuple[Fraction, Fraction]],
    new: dict[tuple[int, int, int], tuple[Fraction, tuple[Fraction, ...]]],
    output: Path,
    floors: int,
    groups: int,
    regions: int,
) -> None:
    output.mkdir()
    equivalence = basis_equivalence_rows(old, new, groups, regions)
    block_rows: list[dict[str, int | Fraction]] = []
    floor_sums: dict[tuple[int, ...], dict[str, int | float]] = {}
    group_sums: dict[tuple[int, ...], dict[str, int | float]] = {}
    global_sums: dict[tuple[int, ...], dict[str, int | float]] = {}
    volume_reference: dict[tuple[int, int], Fraction] = {}

    validate_text(cells_path, "frozen scalar cells")
    with cells_path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise AssertionError("frozen scalar cells are empty") from exc
        if len(header) != len(set(header)) or any(not name for name in header):
            raise AssertionError("frozen scalar cells have an invalid header")
        positions = {name: index for index, name in enumerate(header)}
        missing = [name for name in CELL_REQUIRED if name not in positions]
        if missing:
            raise AssertionError(f"frozen scalar cells lack columns: {missing}")
        line = 1
        for state in STATES:
            for group in range(1, groups + 1):
                gram = [
                    [[Fraction(0) for _ in range(3)] for _ in range(3)]
                    for _ in range(floors)
                ]
                moment = [[Fraction(0) for _ in range(3)] for _ in range(floors)]
                old_moment = [Fraction(0) for _ in range(floors)]
                old_norm = [Fraction(0) for _ in range(floors)]
                total = [Fraction(0) for _ in range(floors)]
                for region in range(1, regions + 1):
                    _, old_b = old[state, group, region]
                    area, columns = new[state, group, region]
                    if area != old[state, group, region][0]:
                        raise AssertionError("internal basis area mismatch")
                    for floor in range(1, floors + 1):
                        try:
                            fields = next(reader)
                        except StopIteration as exc:
                            raise AssertionError(
                                "frozen scalar cells ended before declared census"
                            ) from exc
                        line += 1
                        if len(fields) != len(header):
                            raise AssertionError(f"cells:{line}: wrong field count")
                        actual = tuple(integer(
                            fields[positions[name]], f"cells:{line}:{name}"
                        ) for name in ("state", "floor", "group", "region"))
                        wanted = (state, floor, group, region)
                        if actual != wanted:
                            raise AssertionError(
                                f"cells:{line}: expected key {wanted}, got {actual}"
                            )
                        volume = exact_number(
                            fields[positions["volume"]], f"cells:{line}:volume"
                        )
                        require_promoted_f32(volume, f"cells:{line}:volume")
                        balance = exact_number(
                            fields[positions["balance_used"]],
                            f"cells:{line}:balance_used",
                        )
                        if volume <= 0:
                            raise AssertionError(f"cells:{line}: nonpositive volume")
                        geometry_key = (floor, region)
                        if volume_reference.setdefault(geometry_key, volume) != volume:
                            raise AssertionError(
                                f"cell volume changes at floor/region {geometry_key}"
                            )
                        d = balance / volume
                        index = floor - 1
                        total[index] += volume * d * d
                        old_moment[index] += volume * old_b * d
                        old_norm[index] += volume * old_b * old_b
                        for left in range(3):
                            moment[index][left] += volume * columns[left] * d
                            for right in range(3):
                                gram[index][left][right] += (
                                    volume * columns[left] * columns[right]
                                )
                for floor in range(1, floors + 1):
                    index = floor - 1
                    pi = [
                        projection_energy(gram[index], moment[index], rank)
                        for rank in range(1, 4)
                    ]
                    terms = (
                        pi[0], pi[1] - pi[0], pi[2] - pi[1],
                        total[index] - pi[2],
                    )
                    if any(value < 0 for value in terms):
                        raise AssertionError(
                            f"negative nested energy at {(state, floor, group)}"
                        )
                    if sum(terms, Fraction(0)) != total[index]:
                        raise AssertionError("exact block nested-energy closure failed")
                    if old_norm[index] <= 0:
                        raise AssertionError("archived B1 norm is nonpositive")
                    archived_pi1 = (
                        old_moment[index] * old_moment[index] / old_norm[index]
                    )
                    if archived_pi1 != pi[0]:
                        raise AssertionError(
                            "archived and nested B1 projector actions differ"
                        )
                    row: dict[str, int | Fraction] = {
                        "state": state, "floor": floor, "group": group,
                        "count": regions, "total_norm2": total[index],
                        "in_b1_norm2": terms[0], "added_b2_norm2": terms[1],
                        "added_b3_norm2": terms[2],
                        "outside_b3_norm2": terms[3],
                    }
                    block_rows.append(row)
                    published_energies = tuple(float(value) for value in (
                        total[index], *terms
                    ))
                    add_summary(
                        floor_sums, (state, floor), regions, published_energies
                    )
                    add_summary(
                        group_sums, (state, group), regions, published_energies
                    )
                    add_summary(
                        global_sums, (state,), regions, published_energies
                    )
        try:
            extra = next(reader)
        except StopIteration:
            extra = None
        if extra is not None:
            raise AssertionError(f"cells:{line + 1}: row exceeds declared census")

    floor_rows = [
        {"state": state, "floor": floor, **complete_summary(floor_sums[state, floor])}
        for state in STATES for floor in range(1, floors + 1)
    ]
    group_rows = [
        {"state": state, "group": group, **complete_summary(group_sums[state, group])}
        for state in STATES for group in range(1, groups + 1)
    ]
    global_rows = [
        {"state": state, **complete_summary(global_sums[(state,)])}
        for state in STATES
    ]
    tables = {
        "basis_equivalence.tsv": equivalence,
        "block.tsv": block_rows,
        "floor.tsv": floor_rows,
        "group.tsv": group_rows,
        "global.tsv": global_rows,
    }
    expected_counts = {
        "basis_equivalence.tsv": len(STATES) * groups,
        "block.tsv": len(STATES) * floors * groups,
        "floor.tsv": len(STATES) * floors,
        "group.tsv": len(STATES) * groups,
        "global.tsv": len(STATES),
    }
    if {name: len(rows) for name, rows in tables.items()} != expected_counts:
        raise AssertionError("independent nested-space row census failed")
    for name, rows in tables.items():
        write_rows(output / name, HEADERS[name], rows)


def compare_files(expected: Path, actual: Path, label: str) -> None:
    require_file(expected, f"expected {label}")
    require_text(actual, label)
    with expected.open("rb") as left, actual.open("rb") as right:
        line = 0
        while True:
            a = left.readline()
            b = right.readline()
            if not a and not b:
                return
            line += 1
            if a != b:
                raise AssertionError(
                    f"{label}:{line}: differs from independent exact replay"
                )


def verify_derived(path: Path, expected: Path, label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory")
    for name in DERIVED_TABLES:
        compare_files(expected / name, path / name, f"{label}/{name}")


def compare_named(left: Path, right: Path, names: tuple[str, ...], label: str) -> None:
    for name in names:
        compare_files(left / name, right / name, f"{label}/{name}")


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
    source = require_text(path, "nested-space reducer source").decode("ascii")
    tree = ast.parse(source, filename=str(path))
    imports = {name.split(".", 1)[0] for name in imported_modules(tree)}
    forbidden_imports = imports & {
        "requests", "urllib", "socket", "http", "ftplib", "subprocess",
    }
    if forbidden_imports:
        raise AssertionError(
            f"nested reducer has external dependencies: {sorted(forbidden_imports)}"
        )
    forbidden = {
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
        elif isinstance(node, ast.keyword) and node.arg is not None:
            identifiers.add(node.arg.lower())
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            identifiers.add(node.name.lower())
        if isinstance(node, ast.Call):
            name = terminal_name(node.func)
            if name in {"isclose", "allclose"}:
                raise AssertionError(f"nested reducer calls forbidden {name}()")
            if isinstance(node.func, ast.Name) and name in {
                "eval", "exec", "compile", "__import__",
            }:
                raise AssertionError(f"nested reducer calls forbidden {name}()")
    controls = identifiers & forbidden
    if controls:
        raise AssertionError(
            f"nested reducer has forbidden control identifiers: {sorted(controls)}"
        )
    for token in (
        "Fraction.from_float", "span_gap", "projector_distance2",
        *DERIVED_TABLES,
    ):
        if token not in source:
            raise AssertionError(f"nested reducer lacks locked token {token!r}")
    checker_tree = ast.parse(
        Path(__file__).read_text(encoding="ascii"), filename=__file__
    )
    if any(
        "reduce_frozen_nested_space" in name
        for name in imported_modules(checker_tree)
    ):
        raise AssertionError("checker imports the nested-space reducer")


def executable_fortran(source: str) -> str:
    return "\n".join(line.split("!", 1)[0] for line in source.splitlines())


def deck_source_contract(path: Path) -> None:
    source = require_text(path, "frozen SPOD3 rebuild deck").decode("ascii")
    executable = "\n".join(
        line for line in source.splitlines()
        if not line.lstrip().startswith("*")
    )
    assignments = {
        "RECOVER": len(re.findall(
            r":=\s*RECOVER\s*:", executable, re.IGNORECASE
        )),
        "SPOLIB": len(re.findall(
            r":=\s*SPOLIB\s*:", executable, re.IGNORECASE
        )),
        "ASM": len(re.findall(
            r":=\s*ASM\s*:", executable, re.IGNORECASE
        )),
        "DELETE": len(re.findall(
            r":=\s*DELETE\s*:", executable, re.IGNORECASE
        )),
    }
    if assignments != {"RECOVER": 2, "SPOLIB": 2, "ASM": 2, "DELETE": 1}:
        raise AssertionError(
            f"SPOD3 deck execution counts differ: {assignments}"
        )
    if len(re.findall(r"\bSPOD\s+3\b", executable, re.IGNORECASE)) != 2:
        raise AssertionError("SPOD3 deck must contain exactly two SPOD 3 requests")
    if re.search(r"\bSPOD\s+(?:0|1|2)\b", executable, re.IGNORECASE):
        raise AssertionError("SPOD3 deck contains a non-three rank request")
    forbidden_execution = (
        "FLU", "SPOT", "SOLVE", "FEEDBACK", "ALPHA", "OMEGA", "RELAX",
        "RELAXATION", "DAMP", "DAMPING", "TOL", "TOLERANCE", "THRESHOLD",
        "CUTOFF", "FIT", "FITTED", "EMPIRICAL", "CALIBRATE", "TUNING",
    )
    hits = [
        token for token in forbidden_execution
        if re.search(rf"\b{token}\b", executable, re.IGNORECASE)
    ]
    if hits:
        raise AssertionError(f"SPOD3 deck contains forbidden execution: {hits}")


def reader_source_contract(path: Path) -> None:
    source = require_text(path, "SPOD3 reader source").decode("ascii")
    executable = executable_fortran(source)
    if re.search(
        r"^\s*program\s+raw_xsm_spod3\s*$", executable,
        re.IGNORECASE | re.MULTILINE,
    ) is None:
        raise AssertionError("SPOD3 reader program declaration differs")
    uses = [
        " ".join(line.strip().lower().split())
        for line in executable.splitlines()
        if line.lstrip().lower().startswith("use")
    ]
    if not uses or uses[0] != "use ganlib" or any(
        not (entry == "use ganlib" or entry.startswith("use, intrinsic ::"))
        for entry in uses
    ):
        raise AssertionError(f"SPOD3 reader has unexpected modules: {uses}")
    for mutation in (
        "LCMPUT", "LCMPDL", "LCMPPD", "LCMPPL", "LCMPTC", "LCMPLC",
        "LCMEQU", "LCMDEL", "LCMEXP", "REDPUT",
    ):
        if re.search(rf"\b{mutation}\s*\(", executable, re.IGNORECASE):
            raise AssertionError(f"SPOD3 reader mutates LCM through {mutation}")
    open_calls = re.findall(r"\bcall\s+LCMOP\b", executable, re.IGNORECASE)
    readonly_opens = re.findall(
        r"\bcall\s+LCMOP\s*\(.{0,300}?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        executable, re.IGNORECASE | re.DOTALL,
    )
    if len(open_calls) != 1 or len(readonly_opens) != 1:
        raise AssertionError(
            "SPOD3 reader must have one reusable LCMOP(...,2,2,0) call site"
        )
    close_calls = re.findall(r"\bcall\s+LCMCL\b", executable, re.IGNORECASE)
    readonly_closes = re.findall(
        r"\bcall\s+LCMCL\s*\(.{0,120}?,\s*1\s*\)",
        executable, re.IGNORECASE | re.DOTALL,
    )
    if len(close_calls) != 1 or len(readonly_closes) != 1:
        raise AssertionError(
            "SPOD3 reader must have one reusable LCMCL(...,1) call site"
        )
    if re.search(
        r"^\s*(?:call\s+)?(?:flu|asm|spoleak|spoproj|spoconv|spofsrc|spot)\b",
        executable, re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError("SPOD3 reader calls a solver or SPOT implementation")
    compact = re.sub(r"\s+", "", source.lower())
    for token in (
        "raw_basis3.tsv", "group_meta3.tsv", "pod-basis", "pod-coeff",
        "max_xsm_path=72", "len_trim(sys8_path)>max_xsm_path",
        "len_trim(sys9_path)>max_xsm_path",
        "basis_work(data%nreg,expected_modes)",
        "coeff_work(expected_modes,data%nsnap)",
        "systems(s)%basis(r,1,g)", "systems(s)%basis(r,2,g)",
        "systems(s)%basis(r,3,g)", "systems(s)%coeff(a,k,g)",
    ):
        if re.sub(r"\s+", "", token.lower()) not in compact:
            raise AssertionError(f"SPOD3 reader lacks layout token {token!r}")


def reader_binary_contract(path: Path) -> None:
    require_file(path, "SPOD3 reader executable")
    if not path.stat().st_mode & 0o111:
        raise AssertionError("SPOD3 reader executable bit is absent")
    result = subprocess.run(
        ["nm", str(path)], capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0 or not re.search(
        r"lcmop", result.stdout, re.IGNORECASE
    ):
        raise AssertionError("SPOD3 reader binary lacks Ganlib LCMOP")
    if re.search(
        r"spoleak|spoproj|spoconv|spofsrc|spotreffs|spot_leakage|\bdragon\b",
        result.stdout, re.IGNORECASE,
    ):
        raise AssertionError("SPOD3 reader binary contains a forbidden solver symbol")


def parse_reader_stdout(raw: bytes, groups: int, regions: int, label: str) -> None:
    text = raw.decode("ascii", errors="strict")
    if not text.endswith("\n") or "\r" in text:
        raise AssertionError(f"{label} reader stdout is noncanonical")
    lines = text.splitlines()
    expected = [
        f"RAWSPOD3 DIMS 2 {groups} {regions} {2 * groups * regions} {2 * groups}",
        "RAWSPOD3 NMODE/NSNAP 3 3 3 3",
        "RAWSPOD3 COMPLETE",
    ]
    if lines != expected:
        raise AssertionError(f"{label} reader stdout differs: {lines}")


def parse_reducer_stdout(
    raw: bytes, label: str, floors: int | None = None,
    groups: int | None = None, regions: int | None = None,
) -> None:
    text = raw.decode("ascii", errors="strict")
    if not text.endswith("\n") or "\r" in text:
        raise AssertionError(f"{label} reducer stdout is noncanonical")
    lines = text.splitlines()
    pattern = (
        r"FROZEN-NESTED SPACE COMPLETE states=2 floors=(\d+) groups=(\d+) "
        r"regions=(\d+) blocks=(\d+)"
    )
    match = re.fullmatch(pattern, lines[0]) if len(lines) == 1 else None
    if match is None:
        raise AssertionError(f"{label} reducer stdout differs: {lines}")
    actual = tuple(int(value) for value in match.groups())
    if floors is not None and groups is not None and regions is not None:
        expected = (floors, groups, regions, len(STATES) * floors * groups)
        if actual != expected:
            raise AssertionError(
                f"{label} reducer stdout dimensions differ: {actual}"
            )


def run_reducer(
    reducer: Path, cells: Path, basis1: Path, basis3: Path, meta3: Path,
    outdir: Path,
) -> bytes:
    outdir.mkdir()
    result = subprocess.run(
        [
            sys.executable, str(reducer.resolve()), str(cells.resolve()),
            str(basis1.resolve()), str(basis3.resolve()), str(meta3.resolve()),
            str(outdir.resolve()),
        ],
        capture_output=True, timeout=600,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"live nested reducer failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError("live nested reducer wrote to stderr")
    parse_reducer_stdout(result.stdout, "live")
    return result.stdout


def run_reader(verifier: Path, sys8: Path, sys9: Path, outdir: Path) -> bytes:
    outdir.mkdir()
    sys8 = sys8.resolve()
    sys9 = sys9.resolve()
    if sys8.parent != sys9.parent:
        raise AssertionError("SPOD3 XSM replay files are not in one directory")
    # Ganlib's XSM backend accepts filenames of at most 72 characters.  Keep
    # the exact archived files in place, change only the child process cwd,
    # and pass their short basenames exactly as the archived first pass did.
    # The digests prove that the nominally read-only extraction changed
    # neither input file.
    if max(len(sys8.name), len(sys9.name)) > 72:
        raise AssertionError("SPOD3 XSM replay basename exceeds 72 characters")
    source_before = (digest(sys8), digest(sys9))
    result = subprocess.run(
        [str(verifier.resolve()), sys8.name, sys9.name, str(outdir.resolve())],
        cwd=sys8.parent, capture_output=True, timeout=300,
    )
    if (digest(sys8), digest(sys9)) != source_before:
        raise AssertionError("live SPOD3 reader changed source XSM bytes")
    if result.returncode != 0:
        raise AssertionError(
            f"live SPOD3 reader failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError("live SPOD3 reader wrote to stderr")
    return result.stdout


REPLAY_ARGUMENTS = (
    "source", "verifier", "sys8_a", "sys9_a", "sys8_b", "sys9_b",
    "reader_log_a", "reader_log_b", "reduce_log_a", "reduce_log_b",
)


def replay_reader_bundle(
    args: argparse.Namespace, expected: Path, groups: int, regions: int,
    temporary: Path,
) -> None:
    values = [getattr(args, name) for name in REPLAY_ARGUMENTS]
    if not any(value is not None for value in values):
        return
    if any(value is None for value in values):
        raise AssertionError("reader replay arguments must be supplied all together")
    reader_source_contract(args.source)
    reader_binary_contract(args.verifier)
    for path, label in (
        (args.sys8_a, "SYS8 A"), (args.sys9_a, "SYS9 A"),
        (args.sys8_b, "SYS8 B"), (args.sys9_b, "SYS9 B"),
    ):
        require_file(path, label)
    for path, label in (
        (args.reader_log_a, "reader log A"),
        (args.reader_log_b, "reader log B"),
        (args.reduce_log_a, "reducer log A"),
        (args.reduce_log_b, "reducer log B"),
    ):
        require_text(path, label)
    if digest(args.sys8_a) != digest(args.sys8_b):
        raise AssertionError("SPOD3 SYS8 A/B differs")
    if digest(args.sys9_a) != digest(args.sys9_b):
        raise AssertionError("SPOD3 SYS9 A/B differs")
    reader_a = args.reader_log_a.read_bytes()
    reader_b = args.reader_log_b.read_bytes()
    reducer_a = args.reduce_log_a.read_bytes()
    reducer_b = args.reduce_log_b.read_bytes()
    if reader_a != reader_b or reducer_a != reducer_b:
        raise AssertionError("archived reader/reducer A/B stdout differs")
    parse_reader_stdout(reader_a, groups, regions, "archived")
    parse_reducer_stdout(reducer_a, "archived")

    for suffix, sys8, sys9 in (
        ("a", args.sys8_a, args.sys9_a),
        ("b", args.sys8_b, args.sys9_b),
    ):
        outdir = temporary / f"reader_{suffix}"
        stdout = run_reader(args.verifier, sys8, sys9, outdir)
        parse_reader_stdout(stdout, groups, regions, f"live {suffix}")
        if stdout != reader_a:
            raise AssertionError(f"live reader {suffix} stdout differs from archive")
        archived = args.run_a if suffix == "a" else args.run_b
        compare_named(outdir, archived, READER_TABLES, f"live reader {suffix}")
        reduce_stdout = run_reducer(
            args.reducer, args.cells, args.basis1,
            outdir / "raw_basis3.tsv", outdir / "group_meta3.tsv",
            temporary / f"reader_reduce_{suffix}",
        )
        if reduce_stdout != reducer_a:
            raise AssertionError(f"live reducer {suffix} stdout differs from archive")
        verify_derived(temporary / f"reader_reduce_{suffix}", expected,
                       f"reader live reduced {suffix}")


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit frozen residual energy in nested SPOD spaces."
    )
    parser.add_argument("--reducer", type=Path, required=True)
    parser.add_argument("--deck", type=Path, required=True)
    parser.add_argument("--cells", type=Path, required=True)
    parser.add_argument("--basis1", type=Path, required=True)
    parser.add_argument("--archived-meta", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    parser.add_argument("--expected-floors", type=int, default=60)
    parser.add_argument("--expected-groups", type=int, default=370)
    parser.add_argument("--expected-regions", type=int, default=8)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--verifier", type=Path)
    parser.add_argument("--sys8-a", type=Path)
    parser.add_argument("--sys9-a", type=Path)
    parser.add_argument("--sys8-b", type=Path)
    parser.add_argument("--sys9-b", type=Path)
    parser.add_argument("--reader-log-a", type=Path)
    parser.add_argument("--reader-log-b", type=Path)
    parser.add_argument("--reduce-log-a", type=Path)
    parser.add_argument("--reduce-log-b", type=Path)
    return parser.parse_args()


def main() -> None:
    args = arguments()
    floors, groups, regions = (
        args.expected_floors, args.expected_groups, args.expected_regions
    )
    if min(floors, groups, regions) <= 0:
        raise AssertionError("declared nested-space dimensions are invalid")
    for path, label in (
        (args.reducer, "nested-space reducer"),
        (args.deck, "frozen SPOD3 rebuild deck"),
        (args.cells, "frozen scalar cells"),
        (args.basis1, "archived rank-one basis"),
        (args.archived_meta, "archived rank-one POD metadata"),
    ):
        require_file(path, label)
    reducer_source_contract(args.reducer)
    deck_source_contract(args.deck)
    for path, label in ((args.run_a, "run A"), (args.run_b, "run B")):
        if path.is_symlink() or not path.is_dir():
            raise AssertionError(f"{label} is not a regular directory")
        for name in (*READER_TABLES, *DERIVED_TABLES):
            require_file(path / name, f"{label}/{name}")
    compare_named(args.run_a, args.run_b, (*READER_TABLES, *DERIVED_TABLES),
                  "archived A/B")
    protected_list = [
        args.reducer, args.deck, args.cells, args.basis1, args.archived_meta,
        *(args.run_a / name for name in READER_TABLES),
        *(args.run_b / name for name in READER_TABLES),
        *(args.run_a / name for name in DERIVED_TABLES),
        *(args.run_b / name for name in DERIVED_TABLES),
    ]
    for name in REPLAY_ARGUMENTS:
        path = getattr(args, name)
        if path is not None:
            protected_list.append(path)
    protected = tuple(protected_list)
    before = tuple(digest(path) for path in protected)

    old, new = load_bases(
        args.basis1, args.run_a / "raw_basis3.tsv", groups, regions
    )
    load_metadata(
        args.archived_meta, args.run_a / "group_meta3.tsv", groups
    )
    with tempfile.TemporaryDirectory(prefix="spot-frozen-nested-") as tmp:
        root = Path(tmp)
        expected = root / "expected"
        construct_expected(
            args.cells, old, new, expected, floors, groups, regions
        )
        verify_derived(args.run_a, expected, "run A")
        verify_derived(args.run_b, expected, "run B")

        stdout_a = run_reducer(
            args.reducer, args.cells, args.basis1,
            args.run_a / "raw_basis3.tsv", args.run_a / "group_meta3.tsv",
            root / "reduce_a",
        )
        stdout_b = run_reducer(
            args.reducer, args.cells, args.basis1,
            args.run_b / "raw_basis3.tsv", args.run_b / "group_meta3.tsv",
            root / "reduce_b",
        )
        if stdout_a != stdout_b:
            raise AssertionError("two live nested reducer stdout streams differ")
        verify_derived(root / "reduce_a", expected, "live reducer A")
        verify_derived(root / "reduce_b", expected, "live reducer B")
        compare_named(root / "reduce_a", root / "reduce_b", DERIVED_TABLES,
                      "live reducer A/B")
        replay_reader_bundle(args, expected, groups, regions, root)

    after = tuple(digest(path) for path in protected)
    if before != after:
        raise AssertionError("a frozen nested-space input changed during checking")
    print(
        "FROZEN NESTED SPACE CHECK PASS: "
        f"states=8,9 floors={floors} groups={groups} regions={regions}; "
        "archived B1 projector and singular values exact; rank-1/2/3 Gram "
        "moments, four-way nested energy closure, archived A/B and two live "
        "replays exact"
    )


if __name__ == "__main__":
    main()
