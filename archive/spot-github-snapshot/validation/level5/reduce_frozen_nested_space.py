#!/usr/bin/env python3
"""Reduce one frozen residual through exact nested SPOD prefix spaces.

The three columns in RAW_BASIS3 must come from one SPOD-3 assembly.  For
every state/floor/group block, archived floating values are lifted to exact
``Fraction`` values.  The stored REAL32 columns are orthogonalized without a
square root, and the solve-used residual is split into

    in_B1 + added_B2 + added_B3 + outside_B3.

The archived rank-one basis and the first SPOD-3 column must span exactly the
same line.  Column signs and nonzero scaling are immaterial.  Every block is
proved closed and pairwise W-orthogonal before its five energies are
published once as binary64.  Aggregate tables then add those published block
values in canonical order.  No approximate comparison or adjustable control
is used.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path
import re
import struct
import sys


STATES = (8, 9)
MODES = (1, 2, 3)
ENERGY_NAMES = (
    "total_norm2", "in_b1_norm2", "added_b2_norm2", "added_b3_norm2",
    "outside_b3_norm2",
)
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")

CELL_REQUIRED = (
    "state", "floor", "group", "region", "volume", "balance_used",
)
ARCHIVED_BASIS_REQUIRED = (
    "state", "group", "region", "volume", "basis",
)
NESTED_BASIS_REQUIRED = (
    "state", "group", "region", "volume", "b1", "b2", "b3",
)
COEFFICIENT_COLUMNS = tuple(
    f"coeff_{mode}_{snapshot}"
    for mode in MODES for snapshot in MODES
)
META_REQUIRED = (
    "state", "group", "nmode", "nsnap", *COEFFICIENT_COLUMNS,
    "sigma1", "sigma2", "sigma3", "rec_err", "ortho",
)
INTEGER_COLUMNS = {"state", "floor", "group", "region", "nmode", "nsnap"}

BASIS_EQUIVALENCE_HEADER = (
    "state", "group", "count", "archived_norm2", "nested_norm2", "cross",
    "span_gap", "projector_distance2",
)
BLOCK_HEADER = (
    "state", "floor", "group", "count", *ENERGY_NAMES,
)
SUMMARY_VALUE_HEADER = (
    "block_count", "count", *ENERGY_NAMES,
    "in_b1_fraction", "added_b2_fraction", "added_b3_fraction",
    "outside_b3_fraction", "prefix1_fraction", "prefix2_fraction",
    "prefix3_fraction",
)
SUMMARY_HEADERS = {
    "floor.tsv": ("state", "floor", *SUMMARY_VALUE_HEADER),
    "group.tsv": ("state", "group", *SUMMARY_VALUE_HEADER),
    "global.tsv": ("state", *SUMMARY_VALUE_HEADER),
}
OUTPUTS = (
    "basis_equivalence.tsv", "block.tsv", *SUMMARY_HEADERS,
)


@dataclass(frozen=True)
class ArchivedBasis:
    area: Fraction
    value: Fraction


@dataclass(frozen=True)
class NestedBasis:
    area: Fraction
    values: tuple[Fraction, Fraction, Fraction]


@dataclass(frozen=True)
class Cell:
    state: int
    floor: int
    group: int
    region: int
    volume: Fraction
    balance_used: Fraction


@dataclass
class Aggregate:
    block_count: int = 0
    count: int = 0
    energies: list[float] | None = None

    def __post_init__(self) -> None:
        if self.energies is None:
            self.energies = [0.0 for _ in ENERGY_NAMES]


def fail(message: str) -> None:
    raise SystemExit(f"reduce_frozen_nested_space: {message}")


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


def resolve_header(
    header: list[str], required: tuple[str, ...], label: str,
) -> dict[str, int]:
    if not header or any(not field for field in header):
        fail(f"{label} has an empty header field")
    if len(header) != len(set(header)):
        fail(f"{label} has duplicate header fields")
    positions = {name: index for index, name in enumerate(header)}
    missing = [name for name in required if name not in positions]
    if missing:
        fail(f"{label} lacks required columns: {missing}")
    return {name: positions[name] for name in required}


def integer(text: str, label: str) -> int:
    token = text.strip()
    if re.fullmatch(r"[-+]?\d+", token) is None:
        fail(f"{label}: invalid integer {text!r}")
    return int(token)


def parsed_float(text: str, label: str) -> float:
    token = text.strip()
    if NUMBER.fullmatch(token) is None:
        fail(f"{label}: invalid floating value {text!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        fail(f"{label}: non-finite floating value")
    return value


def exact_number(text: str, label: str) -> Fraction:
    return Fraction.from_float(parsed_float(text, label))


def promoted_real32(text: str, label: str) -> Fraction:
    value = parsed_float(text, label)
    try:
        promoted = struct.unpack(">f", struct.pack(">f", value))[0]
    except OverflowError:
        fail(f"{label}: value is not representable as REAL32")
    if struct.pack(">d", value) != struct.pack(">d", float(promoted)):
        fail(f"{label}: value is not an exact REAL32 promotion")
    return Fraction.from_float(value)


def contiguous(values: set[int], label: str) -> tuple[int, ...]:
    if not values or min(values) != 1 or values != set(range(1, max(values) + 1)):
        fail(f"{label} indices are not contiguous from one")
    return tuple(sorted(values))


def strict_rows(path: Path, required: tuple[str, ...], label: str):
    canonical_regular(path, label)
    with path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = next(reader)
        except StopIteration:
            fail(f"{label} is empty")
        columns = resolve_header(header, required, label)
        for line, fields in enumerate(reader, 2):
            if len(fields) != len(header):
                fail(f"{label}:{line}: wrong field count")
            yield line, fields, columns


def read_meta(path: Path) -> tuple[int, ...]:
    keys: list[tuple[int, int]] = []
    for line, fields, columns in strict_rows(path, META_REQUIRED, "SPOD-3 metadata"):
        state = integer(fields[columns["state"]], f"meta:{line}:state")
        group = integer(fields[columns["group"]], f"meta:{line}:group")
        nmode = integer(fields[columns["nmode"]], f"meta:{line}:nmode")
        nsnap = integer(fields[columns["nsnap"]], f"meta:{line}:nsnap")
        if nmode != 3 or nsnap != 3:
            fail(f"metadata {(state, group)} is not one three-mode/three-snapshot space")
        for name in COEFFICIENT_COLUMNS:
            promoted_real32(fields[columns[name]], f"meta:{line}:{name}")
        sigma = tuple(
            exact_number(fields[columns[f"sigma{mode}"]], f"meta:{line}:sigma{mode}")
            for mode in MODES
        )
        if any(value <= 0 for value in sigma):
            fail(f"metadata {(state, group)} has a nonpositive singular value")
        if not (sigma[0] >= sigma[1] >= sigma[2]):
            fail(f"metadata {(state, group)} singular values are not nonincreasing")
        rec_err = exact_number(fields[columns["rec_err"]], f"meta:{line}:rec_err")
        ortho = exact_number(fields[columns["ortho"]], f"meta:{line}:ortho")
        if rec_err < 0 or ortho < 0:
            fail(f"metadata {(state, group)} has a negative diagnostic")
        keys.append((state, group))
    if not keys:
        fail("SPOD-3 metadata has no rows")
    if len(keys) != len(set(keys)):
        fail("SPOD-3 metadata has duplicate keys")
    if {key[0] for key in keys} != set(STATES):
        fail("metadata states must be exactly 8 and 9")
    groups = contiguous({key[1] for key in keys}, "group")
    expected = [(state, group) for state in STATES for group in groups]
    if keys != expected:
        fail("SPOD-3 metadata rows are not the canonical state/group product")
    return groups


def read_archived_basis(
    path: Path, groups: tuple[int, ...],
) -> tuple[dict[tuple[int, int, int], ArchivedBasis], tuple[int, ...]]:
    rows: list[tuple[tuple[int, int, int], ArchivedBasis]] = []
    for line, fields, columns in strict_rows(
        path, ARCHIVED_BASIS_REQUIRED, "archived rank-one basis"
    ):
        key = tuple(
            integer(fields[columns[name]], f"archived basis:{line}:{name}")
            for name in ("state", "group", "region")
        )
        rows.append((key, ArchivedBasis(
            promoted_real32(fields[columns["volume"]], f"archived basis:{line}:volume"),
            promoted_real32(fields[columns["basis"]], f"archived basis:{line}:basis"),
        )))
    if not rows:
        fail("archived rank-one basis has no rows")
    keys = [key for key, _ in rows]
    if len(keys) != len(set(keys)):
        fail("archived rank-one basis has duplicate keys")
    regions = contiguous({key[2] for key in keys}, "region")
    expected = [
        (state, group, region)
        for state in STATES for group in groups for region in regions
    ]
    if keys != expected:
        fail("archived basis rows are not the canonical state/group/region product")
    result = dict(rows)
    area_by_region: dict[int, Fraction] = {}
    for (state, group, region), item in rows:
        if item.area <= 0:
            fail(f"archived basis has nonpositive radial volume at {(state, group, region)}")
        previous = area_by_region.setdefault(region, item.area)
        if previous != item.area:
            fail(f"archived radial area changes at region {region}")
        if all(
            result[state, group, candidate].value == 0 for candidate in regions
        ):
            fail(f"archived basis is zero at state/group {(state, group)}")
    return result, regions


def read_nested_basis(
    path: Path, groups: tuple[int, ...], regions: tuple[int, ...],
    archived: dict[tuple[int, int, int], ArchivedBasis],
) -> dict[tuple[int, int, int], NestedBasis]:
    rows: list[tuple[tuple[int, int, int], NestedBasis]] = []
    for line, fields, columns in strict_rows(
        path, NESTED_BASIS_REQUIRED, "three-mode basis"
    ):
        key = tuple(
            integer(fields[columns[name]], f"nested basis:{line}:{name}")
            for name in ("state", "group", "region")
        )
        item = NestedBasis(
            promoted_real32(fields[columns["volume"]], f"nested basis:{line}:volume"),
            tuple(
                promoted_real32(fields[columns[f"b{mode}"]], f"nested basis:{line}:b{mode}")
                for mode in MODES
            ),
        )
        rows.append((key, item))
    keys = [key for key, _ in rows]
    expected = [
        (state, group, region)
        for state in STATES for group in groups for region in regions
    ]
    if keys != expected or len(keys) != len(set(keys)):
        fail("three-mode basis rows are not the canonical state/group/region product")
    result = dict(rows)
    for key, item in rows:
        if item.area != archived[key].area:
            fail(f"archived/SPOD-3 radial volumes differ at {key}")
    return result


def dot(
    weights: list[Fraction], left: list[Fraction], right: list[Fraction],
) -> Fraction:
    return sum(
        (
            weight * value_left * value_right
            for weight, value_left, value_right in zip(
                weights, left, right, strict=True
            )
        ),
        Fraction(0),
    )


def exact_to_public(value: Fraction, label: str) -> float:
    try:
        result = float(value)
    except OverflowError:
        fail(f"{label} cannot be published as binary64")
    if not math.isfinite(result):
        fail(f"{label} cannot be published as binary64")
    return result


def public_text(value: float, label: str) -> str:
    if not math.isfinite(value):
        fail(f"{label} is not finite")
    return f"{value:.17e}"


def write_basis_equivalence(
    path: Path,
    groups: tuple[int, ...],
    regions: tuple[int, ...],
    archived: dict[tuple[int, int, int], ArchivedBasis],
    nested: dict[tuple[int, int, int], NestedBasis],
) -> None:
    with path.open("xb") as stream:
        stream.write(("\t".join(BASIS_EQUIVALENCE_HEADER) + "\n").encode("ascii"))
        for state in STATES:
            for group in groups:
                area = [archived[state, group, region].area for region in regions]
                old = [archived[state, group, region].value for region in regions]
                new = [nested[state, group, region].values[0] for region in regions]
                try:
                    pivot = next(index for index, value in enumerate(old) if value != 0)
                except StopIteration:
                    fail(f"zero archived basis at state/group {(state, group)}")
                scale = new[pivot] / old[pivot]
                if scale == 0:
                    fail(f"zero SPOD-3 first column at state/group {(state, group)}")
                for i in range(len(regions)):
                    if new[i] != scale * old[i]:
                        fail(f"archived and SPOD-3 first spans differ at {(state, group)}")
                    for j in range(i + 1, len(regions)):
                        if old[i] * new[j] - old[j] * new[i] != 0:
                            fail(f"nonzero first-span minor at {(state, group)}")
                old_norm = dot(area, old, old)
                new_norm = dot(area, new, new)
                cross = dot(area, old, new)
                if old_norm <= 0 or new_norm <= 0:
                    fail(f"nonpositive first-span norm at {(state, group)}")
                span_gap = old_norm * new_norm - cross * cross
                projector_distance2 = Fraction(2) - (
                    Fraction(2) * cross * cross / (old_norm * new_norm)
                )
                if span_gap != 0 or projector_distance2 != 0:
                    fail(f"exact first-span projector gate failed at {(state, group)}")
                values = (old_norm, new_norm, cross, span_gap, projector_distance2)
                published = [
                    public_text(
                        exact_to_public(value, f"basis equivalence {state}/{group}"),
                        f"basis equivalence {state}/{group}",
                    )
                    for value in values
                ]
                fields = [str(state), str(group), str(len(regions)), *published]
                stream.write(("\t".join(fields) + "\n").encode("ascii"))


def cell_rows(path: Path):
    for line, fields, columns in strict_rows(path, CELL_REQUIRED, "raw scalar cells"):
        state = integer(fields[columns["state"]], f"cells:{line}:state")
        floor = integer(fields[columns["floor"]], f"cells:{line}:floor")
        group = integer(fields[columns["group"]], f"cells:{line}:group")
        region = integer(fields[columns["region"]], f"cells:{line}:region")
        volume = promoted_real32(fields[columns["volume"]], f"cells:{line}:volume")
        balance = exact_number(fields[columns["balance_used"]], f"cells:{line}:balance_used")
        if volume <= 0:
            fail(f"cell {(state, floor, group, region)} has nonpositive volume")
        yield Cell(state, floor, group, region, volume, balance)


def gram_determinants(
    weights: list[Fraction], columns: list[list[Fraction]],
) -> tuple[Fraction, Fraction, Fraction]:
    gram = [[dot(weights, left, right) for right in columns] for left in columns]
    det1 = gram[0][0]
    det2 = gram[0][0] * gram[1][1] - gram[0][1] * gram[1][0]
    det3 = (
        gram[0][0] * (gram[1][1] * gram[2][2] - gram[1][2] * gram[2][1])
        - gram[0][1] * (gram[1][0] * gram[2][2] - gram[1][2] * gram[2][0])
        + gram[0][2] * (gram[1][0] * gram[2][1] - gram[1][1] * gram[2][0])
    )
    return det1, det2, det3


def exact_orthogonal_columns(
    weights: list[Fraction], columns: list[list[Fraction]],
) -> tuple[list[list[Fraction]], list[Fraction]]:
    orthogonal: list[list[Fraction]] = []
    norm2: list[Fraction] = []
    for column in columns:
        value = list(column)
        for previous, previous_norm in zip(orthogonal, norm2, strict=True):
            coordinate = dot(weights, previous, column) / previous_norm
            value = [
                current - coordinate * direction
                for current, direction in zip(value, previous, strict=True)
            ]
        current_norm = dot(weights, value, value)
        if current_norm <= 0:
            fail("stored SPOD-3 prefix has a singular exact Gram matrix")
        if any(
            dot(weights, value, previous) != 0 for previous in orthogonal
        ):
            fail("exact weighted Gram-Schmidt orthogonality failed")
        orthogonal.append(value)
        norm2.append(current_norm)
    determinants = gram_determinants(weights, columns)
    products = (
        norm2[0], norm2[0] * norm2[1], norm2[0] * norm2[1] * norm2[2],
    )
    if determinants != products or any(value <= 0 for value in determinants):
        fail("exact Gram-prefix determinant proof failed")
    return orthogonal, norm2


def project(
    weights: list[Fraction], direction: list[Fraction],
    direction_norm2: Fraction, residual: list[Fraction],
) -> list[Fraction]:
    coordinate = dot(weights, direction, residual) / direction_norm2
    return [coordinate * value for value in direction]


def block_energies(
    cells: list[Cell],
    archived: dict[tuple[int, int, int], ArchivedBasis],
    nested: dict[tuple[int, int, int], NestedBasis],
) -> tuple[Fraction, Fraction, Fraction, Fraction, Fraction]:
    state = cells[0].state
    group = cells[0].group
    weights = [cell.volume for cell in cells]
    residual = [cell.balance_used / cell.volume for cell in cells]
    columns = [
        [nested[state, group, cell.region].values[mode - 1] for cell in cells]
        for mode in MODES
    ]
    orthogonal, direction_norm2 = exact_orthogonal_columns(weights, columns)
    components = [
        project(weights, direction, norm2, residual)
        for direction, norm2 in zip(orthogonal, direction_norm2, strict=True)
    ]
    outside = [
        value - sum((component[index] for component in components), Fraction(0))
        for index, value in enumerate(residual)
    ]
    vectors = (*components, outside)
    for i, left in enumerate(vectors):
        for right in vectors[i + 1:]:
            if dot(weights, left, right) != 0:
                fail("exact nested-space component orthogonality failed")
    for index, value in enumerate(residual):
        if value != sum((vector[index] for vector in vectors), Fraction(0)):
            fail("exact nested-space vector closure failed")

    old = [archived[state, group, cell.region].value for cell in cells]
    old_norm = dot(weights, old, old)
    if old_norm <= 0:
        fail("archived rank-one block norm is nonpositive")
    old_projection = project(weights, old, old_norm, residual)
    if old_projection != components[0]:
        fail("archived and nested rank-one projectors differ")

    total = dot(weights, residual, residual)
    component_energy = [dot(weights, vector, vector) for vector in vectors]
    if total != sum(component_energy, Fraction(0)):
        fail("exact nested-space Pythagorean identity failed")
    if any(value < 0 for value in (total, *component_energy)):
        fail("negative exact nested-space energy")
    return (total, *component_energy)


def add_aggregate(
    table: dict[tuple[int, ...], Aggregate], key: tuple[int, ...], count: int,
    published: tuple[float, float, float, float, float],
) -> None:
    row = table.setdefault(key, Aggregate())
    row.block_count += 1
    row.count += count
    if row.energies is None:
        fail("internal aggregate initialization failed")
    for index, value in enumerate(published):
        row.energies[index] += value
        if not math.isfinite(row.energies[index]):
            fail(f"non-finite published aggregate at {key}")


def summary_values(row: Aggregate) -> list[str]:
    if row.energies is None:
        fail("internal aggregate initialization failed")
    total, in_b1, added_b2, added_b3, outside_b3 = row.energies
    if total == 0.0:
        if any(value != 0.0 for value in row.energies[1:]):
            fail("zero published total has nonzero published components")
        fractions = [0.0] * 7
    else:
        fractions = [
            in_b1 / total,
            added_b2 / total,
            added_b3 / total,
            outside_b3 / total,
            in_b1 / total,
            (in_b1 + added_b2) / total,
            ((in_b1 + added_b2) + added_b3) / total,
        ]
    values = [*row.energies, *fractions]
    return [public_text(value, "summary value") for value in values]


def write_summary(
    path: Path,
    header: tuple[str, ...],
    keys: list[tuple[int, ...]],
    table: dict[tuple[int, ...], Aggregate],
) -> None:
    if set(keys) != set(table):
        fail(f"{path.name} aggregate census failed")
    with path.open("xb") as stream:
        stream.write(("\t".join(header) + "\n").encode("ascii"))
        for key in keys:
            row = table[key]
            fields = [*(str(value) for value in key), str(row.block_count), str(row.count)]
            fields.extend(summary_values(row))
            stream.write(("\t".join(fields) + "\n").encode("ascii"))


def main() -> None:
    if len(sys.argv) != 6:
        fail(
            "five arguments expected: RAW_CELLS ARCHIVED_BASIS1 "
            "RAW_BASIS3 GROUP_META3 OUTDIR"
        )
    cells_path, archived_path, nested_path, meta_path, outdir = map(
        Path, sys.argv[1:]
    )
    if outdir.is_symlink() or not outdir.is_dir():
        fail("OUTDIR is not a regular directory")
    if any((outdir / name).exists() for name in OUTPUTS):
        fail("an output table already exists")

    groups = read_meta(meta_path)
    archived, regions = read_archived_basis(archived_path, groups)
    nested = read_nested_basis(nested_path, groups, regions, archived)
    write_basis_equivalence(
        outdir / "basis_equivalence.tsv", groups, regions, archived, nested
    )

    floor_sums: dict[tuple[int, ...], Aggregate] = {}
    group_sums: dict[tuple[int, ...], Aggregate] = {}
    global_sums: dict[tuple[int, ...], Aggregate] = {}
    geometry: dict[tuple[int, int], Fraction] = {}
    floors: tuple[int, ...] | None = None
    expected_pairs = [(state, group) for state in STATES for group in groups]
    pair_index = 0
    current_pair: tuple[int, int] | None = None
    chunk: list[Cell] = []
    block_count = 0

    def consume(pair: tuple[int, int], cells: list[Cell], stream) -> None:
        nonlocal floors, block_count
        state, group = pair
        if not cells:
            fail(f"state/group {pair} has no cells")
        if floors is None:
            floors = contiguous(
                {cell.floor for cell in cells if cell.region == regions[0]},
                "floor",
            )
        wanted = [(region, floor) for region in regions for floor in floors]
        actual = [(cell.region, cell.floor) for cell in cells]
        if actual != wanted:
            fail(f"state/group {pair} rows are not the canonical region/floor product")
        by_key = {(cell.region, cell.floor): cell for cell in cells}
        for cell in cells:
            location = (cell.floor, cell.region)
            previous = geometry.setdefault(location, cell.volume)
            if previous != cell.volume:
                fail(f"cell volume changes across state/group at {location}")
        for floor in floors:
            block = [by_key[region, floor] for region in regions]
            exact = block_energies(block, archived, nested)
            published = tuple(
                exact_to_public(value, f"block {state}/{floor}/{group} energy")
                for value in exact
            )
            fields = [str(state), str(floor), str(group), str(len(regions))]
            fields.extend(public_text(value, "block energy") for value in published)
            stream.write(("\t".join(fields) + "\n").encode("ascii"))
            add_aggregate(floor_sums, (state, floor), len(regions), published)
            add_aggregate(group_sums, (state, group), len(regions), published)
            add_aggregate(global_sums, (state,), len(regions), published)
            block_count += 1

    with (outdir / "block.tsv").open("xb") as stream:
        stream.write(("\t".join(BLOCK_HEADER) + "\n").encode("ascii"))
        for cell in cell_rows(cells_path):
            pair = (cell.state, cell.group)
            if current_pair is None:
                current_pair = pair
            elif pair != current_pair:
                if pair_index >= len(expected_pairs) or current_pair != expected_pairs[pair_index]:
                    fail("cell rows are not in canonical state/group order")
                consume(current_pair, chunk, stream)
                pair_index += 1
                current_pair = pair
                chunk = []
            chunk.append(cell)
        if current_pair is None:
            fail("raw scalar cells has no rows")
        if pair_index >= len(expected_pairs) or current_pair != expected_pairs[pair_index]:
            fail("cell rows are not in canonical state/group order")
        consume(current_pair, chunk, stream)
        pair_index += 1

    if pair_index != len(expected_pairs) or floors is None:
        fail("cell state/group Cartesian product is incomplete")
    expected_blocks = len(STATES) * len(floors) * len(groups)
    if block_count != expected_blocks:
        fail("block census failed")

    floor_keys = [(state, floor) for state in STATES for floor in floors]
    group_keys = [(state, group) for state in STATES for group in groups]
    global_keys = [(state,) for state in STATES]
    write_summary(
        outdir / "floor.tsv", SUMMARY_HEADERS["floor.tsv"], floor_keys,
        floor_sums,
    )
    write_summary(
        outdir / "group.tsv", SUMMARY_HEADERS["group.tsv"], group_keys,
        group_sums,
    )
    write_summary(
        outdir / "global.tsv", SUMMARY_HEADERS["global.tsv"], global_keys,
        global_sums,
    )
    print(
        "FROZEN-NESTED SPACE COMPLETE "
        f"states=2 floors={len(floors)} groups={len(groups)} "
        f"regions={len(regions)} blocks={block_count}"
    )


if __name__ == "__main__":
    main()
