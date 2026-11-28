#!/usr/bin/env python3
"""Build the exact frozen rank-one perpendicular physical ledger.

This is a read-only derived calculation.  It consumes the already sealed
physical-cell table and rank-one radial basis; it does not open XSM, assemble
an operator, solve transport, or change the selected rank.

For every cell, binary64 input values are lifted to exact ``Fraction`` values
and the solve-used residual density is written as

    d_used = local + radial + axial + scatter + fission + source_delta
             + arithmetic.

The first six terms are the declared physical ledger. ``arithmetic`` is the
exact representation remainder between that analytic six-term expression and
the archived binary64 balance; it is not a seventh physical term or a model
correction.  Every vector is projected with the same W-orthogonal rank-one
projector, W=diag(cell volume).  The reported signed power is

    <d_used_perp, component_perp>_W.

Signed powers, unlike component norm squares, close additively.  No tolerance,
fit, relaxation, cutoff, or empirical coefficient is used.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path
import re
import sys


STATES = (8, 9)
COMPONENTS = (
    "local", "radial", "axial", "scatter", "fission", "source_delta",
    "arithmetic",
)
VECTORS = ("residual", *COMPONENTS)
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")

CELL_SCHEMA = {
    "state": ("state",),
    "floor": ("floor",),
    "group": ("group",),
    "region": ("region",),
    "volume": ("volume",),
    "balance_used": ("balance_used",),
    "q_used": ("q_used",),
    "q_consistent": ("q_consistent",),
    "q_scatter": ("q_scatter_consistent",),
    "q_fission": ("q_fission_consistent",),
    "phi": ("phi",),
    "tx": ("tx",),
    "s0": ("s0",),
    "d_radial": ("d_radial",),
    "current_left": ("current_left",),
    "current_right": ("current_right",),
}
BASIS_SCHEMA = {
    "state": ("state",),
    "group": ("group",),
    "region": ("region",),
    # The parent raw_basis table calls the 2-D radial area ``volume``.
    "area": ("volume",),
    "basis": ("basis",),
}
INTEGER_FIELDS = {"state", "floor", "group", "region"}

BLOCK_HEADER = (
    "state", "floor", "group", "vector", "count", "basis_norm2",
    "coefficient", "perp_norm2", "signed_power",
)
SUMMARY_HEADERS = {
    "floor.tsv": (
        "state", "floor", "vector", "block_count", "count", "perp_norm2",
        "signed_power",
    ),
    "group.tsv": (
        "state", "group", "vector", "block_count", "count", "perp_norm2",
        "signed_power",
    ),
    "global.tsv": (
        "state", "vector", "block_count", "count", "perp_norm2",
        "signed_power",
    ),
}
OUTPUTS = ("block.tsv", *SUMMARY_HEADERS)


@dataclass(frozen=True)
class Basis:
    area: Fraction
    value: Fraction


@dataclass(frozen=True)
class Cell:
    state: int
    floor: int
    group: int
    region: int
    volume: Fraction
    balance_used: Fraction
    q_used: Fraction
    q_consistent: Fraction
    q_scatter: Fraction
    q_fission: Fraction
    phi: Fraction
    tx: Fraction
    s0: Fraction
    d_radial: Fraction
    current_left: Fraction
    current_right: Fraction


@dataclass
class Aggregate:
    block_count: int = 0
    count: int = 0
    perp_norm2: Fraction = Fraction(0)
    signed_power: Fraction = Fraction(0)


def fail(message: str) -> None:
    raise SystemExit(f"reduce_frozen_scalar_ledger: {message}")


def canonical_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        fail(f"{label} is not a nonempty regular file")
    final = b""
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            if b"\r" in block:
                fail(f"{label} has noncanonical line endings")
            final = block[-1:]
    if final != b"\n":
        fail(f"{label} has noncanonical line endings")


def resolve_schema(
    header: list[str], schema: dict[str, tuple[str, ...]], label: str
) -> dict[str, int]:
    if not header or any(not field for field in header):
        fail(f"{label} has an empty header field")
    if len(header) != len(set(header)):
        fail(f"{label} has duplicate header fields")
    positions = {name: index for index, name in enumerate(header)}
    result: dict[str, int] = {}
    for semantic, aliases in schema.items():
        present = [positions[name] for name in aliases if name in positions]
        if len(present) != 1:
            fail(
                f"{label} must contain exactly one alias for {semantic}: "
                f"{aliases}"
            )
        result[semantic] = present[0]
    return result


def integer(text: str, label: str) -> int:
    token = text.strip()
    if re.fullmatch(r"[-+]?\d+", token) is None:
        fail(f"{label}: invalid integer {text!r}")
    return int(token)


def exact_number(text: str, label: str) -> Fraction:
    token = text.strip()
    if NUMBER.fullmatch(token) is None:
        fail(f"{label}: invalid floating value {text!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        fail(f"{label}: non-finite floating value")
    return Fraction.from_float(value)


def contiguous(values: set[int], label: str) -> tuple[int, ...]:
    if not values or min(values) != 1 or values != set(range(1, max(values) + 1)):
        fail(f"{label} indices are not contiguous from one")
    return tuple(sorted(values))


def read_basis(
    path: Path,
) -> tuple[dict[tuple[int, int, int], Basis], tuple[int, ...], tuple[int, ...]]:
    canonical_regular(path, "raw rank-one basis")
    rows: list[tuple[tuple[int, int, int], Basis]] = []
    with path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = next(reader)
        except StopIteration:
            fail("raw rank-one basis is empty")
        columns = resolve_schema(header, BASIS_SCHEMA, "raw rank-one basis")
        for line, fields in enumerate(reader, 2):
            if len(fields) != len(header):
                fail(f"raw rank-one basis:{line}: wrong field count")
            key = (
                integer(fields[columns["state"]], f"basis:{line}:state"),
                integer(fields[columns["group"]], f"basis:{line}:group"),
                integer(fields[columns["region"]], f"basis:{line}:region"),
            )
            item = Basis(
                exact_number(fields[columns["area"]], f"basis:{line}:area"),
                exact_number(fields[columns["basis"]], f"basis:{line}:basis"),
            )
            if item.area <= 0:
                fail(f"basis {key} has nonpositive radial area")
            rows.append((key, item))
    if not rows:
        fail("raw rank-one basis has no data rows")
    keys = [key for key, _ in rows]
    if len(keys) != len(set(keys)):
        fail("raw rank-one basis has duplicate keys")
    if {key[0] for key in keys} != set(STATES):
        fail("basis states must be exactly 8 and 9")
    groups = contiguous({key[1] for key in keys}, "group")
    regions = contiguous({key[2] for key in keys}, "region")
    expected = [
        (state, group, region)
        for state in STATES for group in groups for region in regions
    ]
    if keys != expected:
        fail("basis rows are not the canonical state/group/region product")
    basis = dict(rows)
    area_by_region: dict[int, Fraction] = {}
    for (state, group, region), item in rows:
        previous = area_by_region.setdefault(region, item.area)
        if previous != item.area:
            fail(
                f"radial area changes across state/group for region {region}"
            )
    for state in STATES:
        for group in groups:
            if all(basis[state, group, region].value == 0 for region in regions):
                fail(f"state {state} group {group} has a zero basis vector")
    return basis, groups, regions


def cell_rows(path: Path):
    canonical_regular(path, "raw scalar cells")
    with path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = next(reader)
        except StopIteration:
            fail("raw scalar cells is empty")
        columns = resolve_schema(header, CELL_SCHEMA, "raw scalar cells")
        for line, fields in enumerate(reader, 2):
            if len(fields) != len(header):
                fail(f"raw scalar cells:{line}: wrong field count")
            parsed_int = {
                name: integer(fields[index], f"cells:{line}:{name}")
                for name, index in columns.items() if name in INTEGER_FIELDS
            }
            parsed_real = {
                name: exact_number(fields[index], f"cells:{line}:{name}")
                for name, index in columns.items() if name not in INTEGER_FIELDS
            }
            cell = Cell(
                parsed_int["state"], parsed_int["floor"],
                parsed_int["group"], parsed_int["region"],
                parsed_real["volume"], parsed_real["balance_used"],
                parsed_real["q_used"], parsed_real["q_consistent"],
                parsed_real["q_scatter"], parsed_real["q_fission"],
                parsed_real["phi"], parsed_real["tx"], parsed_real["s0"],
                parsed_real["d_radial"], parsed_real["current_left"],
                parsed_real["current_right"],
            )
            if cell.volume <= 0:
                fail(
                    f"cell {(cell.state, cell.floor, cell.group, cell.region)} "
                    "has nonpositive volume"
                )
            yield cell


def cell_vectors(cell: Cell, area: Fraction) -> dict[str, Fraction]:
    residual = cell.balance_used / cell.volume
    physical = {
        "local": (cell.tx - cell.s0) * cell.phi,
        "radial": cell.d_radial * cell.phi,
        "axial": area * (cell.current_right - cell.current_left) / cell.volume,
        "scatter": -cell.q_scatter,
        "fission": -cell.q_fission,
        "source_delta": cell.q_consistent - cell.q_used,
    }
    arithmetic = residual - sum(physical.values(), Fraction(0))
    return {"residual": residual, **physical, "arithmetic": arithmetic}


def format_exact(value: Fraction, label: str) -> str:
    try:
        converted = float(value)
    except OverflowError:
        fail(f"{label} cannot be represented as binary64")
    if not math.isfinite(converted):
        fail(f"{label} is non-finite after binary64 publication conversion")
    return f"{converted:.17e}"


def write_block(
    stream,
    state: int,
    floor: int,
    group: int,
    cells: list[Cell],
    basis: dict[tuple[int, int, int], Basis],
) -> dict[str, tuple[Fraction, Fraction]]:
    weights = [cell.volume for cell in cells]
    b = [basis[state, group, cell.region].value for cell in cells]
    denominator = sum(
        (weight * value * value for weight, value in zip(weights, b, strict=True)),
        Fraction(0),
    )
    if denominator <= 0:
        fail(f"state {state} floor {floor} group {group}: nonpositive basis norm")

    vectors: dict[str, list[Fraction]] = {name: [] for name in VECTORS}
    for cell in cells:
        values = cell_vectors(cell, basis[state, group, cell.region].area)
        if values["residual"] != sum(
            (values[name] for name in COMPONENTS), Fraction(0)
        ):
            fail("exact cell ledger closure failed")
        for name in VECTORS:
            vectors[name].append(values[name])

    coefficients: dict[str, Fraction] = {}
    perpendicular: dict[str, list[Fraction]] = {}
    norm2: dict[str, Fraction] = {}
    for name in VECTORS:
        values = vectors[name]
        numerator = sum(
            (
                weight * value_b * value
                for weight, value_b, value in zip(weights, b, values, strict=True)
            ),
            Fraction(0),
        )
        coefficient = numerator / denominator
        perp = [
            value - coefficient * value_b
            for value, value_b in zip(values, b, strict=True)
        ]
        orthogonality = sum(
            (
                weight * value_b * value_perp
                for weight, value_b, value_perp in zip(
                    weights, b, perp, strict=True
                )
            ),
            Fraction(0),
        )
        cross = sum(
            (
                weight * (coefficient * value_b) * value_perp
                for weight, value_b, value_perp in zip(
                    weights, b, perp, strict=True
                )
            ),
            Fraction(0),
        )
        total2 = sum(
            (weight * value * value for weight, value in zip(weights, values, strict=True)),
            Fraction(0),
        )
        parallel2 = denominator * coefficient * coefficient
        perpendicular2 = sum(
            (
                weight * value_perp * value_perp
                for weight, value_perp in zip(weights, perp, strict=True)
            ),
            Fraction(0),
        )
        if orthogonality != 0 or cross != 0:
            fail("exact rank-one W-orthogonality failed")
        if total2 != parallel2 + perpendicular2:
            fail("exact rank-one Pythagorean identity failed")
        coefficients[name] = coefficient
        perpendicular[name] = perp
        norm2[name] = perpendicular2

    if coefficients["residual"] != sum(
        (coefficients[name] for name in COMPONENTS), Fraction(0)
    ):
        fail("exact projection-coordinate ledger closure failed")
    for index in range(len(cells)):
        if perpendicular["residual"][index] != sum(
            (perpendicular[name][index] for name in COMPONENTS), Fraction(0)
        ):
            fail("exact perpendicular-vector ledger closure failed")

    residual_perp = perpendicular["residual"]
    powers: dict[str, Fraction] = {"residual": norm2["residual"]}
    for name in COMPONENTS:
        powers[name] = sum(
            (
                weight * value_d * value_c
                for weight, value_d, value_c in zip(
                    weights, residual_perp, perpendicular[name], strict=True
                )
            ),
            Fraction(0),
        )
    if sum((powers[name] for name in COMPONENTS), Fraction(0)) != norm2["residual"]:
        fail("exact signed-power ledger closure failed")

    for name in VECTORS:
        fields = (
            str(state), str(floor), str(group), name, str(len(cells)),
            format_exact(denominator, "basis norm"),
            format_exact(coefficients[name], f"{name} coefficient"),
            format_exact(norm2[name], f"{name} perpendicular norm"),
            format_exact(powers[name], f"{name} signed power"),
        )
        stream.write(("\t".join(fields) + "\n").encode("ascii"))
    return {name: (norm2[name], powers[name]) for name in VECTORS}


def add_aggregate(
    table: dict[tuple[int | str, ...], Aggregate],
    key: tuple[int | str, ...],
    count: int,
    values: tuple[Fraction, Fraction],
) -> None:
    target = table.setdefault(key, Aggregate())
    target.block_count += 1
    target.count += count
    target.perp_norm2 += values[0]
    target.signed_power += values[1]


def check_scope_closure(
    table: dict[tuple[int | str, ...], Aggregate], prefix: tuple[int, ...]
) -> None:
    residual = table[(*prefix, "residual")]
    if residual.signed_power != residual.perp_norm2:
        fail(f"aggregate residual signed-power identity failed at {prefix}")
    if sum(
        (table[(*prefix, name)].signed_power for name in COMPONENTS),
        Fraction(0),
    ) != residual.perp_norm2:
        fail(f"aggregate signed-power ledger closure failed at {prefix}")


def write_summary(
    path: Path,
    header: tuple[str, ...],
    ordered_keys: list[tuple[int | str, ...]],
    table: dict[tuple[int | str, ...], Aggregate],
) -> None:
    with path.open("xb") as stream:
        stream.write(("\t".join(header) + "\n").encode("ascii"))
        for key in ordered_keys:
            row = table[key]
            fields = [str(value) for value in key]
            fields.extend((str(row.block_count), str(row.count)))
            fields.extend((
                format_exact(row.perp_norm2, f"{path.name} perpendicular norm"),
                format_exact(row.signed_power, f"{path.name} signed power"),
            ))
            stream.write(("\t".join(fields) + "\n").encode("ascii"))


def main() -> None:
    if len(sys.argv) != 4:
        fail("three arguments expected: RAW_CELLS RAW_BASIS OUTDIR")
    cells_path, basis_path, outdir = map(Path, sys.argv[1:])
    if outdir.is_symlink() or not outdir.is_dir():
        fail("OUTDIR is not a regular directory")
    if any((outdir / name).exists() for name in OUTPUTS):
        fail("an output table already exists")

    basis, groups, regions = read_basis(basis_path)
    floor_aggregates: dict[tuple[int | str, ...], Aggregate] = {}
    group_aggregates: dict[tuple[int | str, ...], Aggregate] = {}
    global_aggregates: dict[tuple[int | str, ...], Aggregate] = {}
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
        if pair_index <= 0 or expected_pairs[pair_index - 1] != pair:
            fail("internal state/group sequence error")
        if not cells:
            fail(f"state/group {pair} has no cells")
        if floors is None:
            first_region = regions[0]
            floors = contiguous(
                {cell.floor for cell in cells if cell.region == first_region},
                "floor",
            )
        wanted = [
            (region, floor) for region in regions for floor in floors
        ]
        actual = [(cell.region, cell.floor) for cell in cells]
        if actual != wanted:
            fail(
                f"state/group {pair} rows are not the canonical "
                "region/floor product"
            )
        by_key = {(cell.region, cell.floor): cell for cell in cells}
        for cell in cells:
            previous = geometry.setdefault((cell.floor, cell.region), cell.volume)
            if previous != cell.volume:
                fail(
                    f"cell volume changes across state/group at "
                    f"{(cell.floor, cell.region)}"
                )
        for floor in floors:
            block = [by_key[region, floor] for region in regions]
            values = write_block(stream, state, floor, group, block, basis)
            block_count += 1
            for name in VECTORS:
                add_aggregate(
                    floor_aggregates, (state, floor, name), len(regions), values[name]
                )
                add_aggregate(
                    group_aggregates, (state, group, name), len(regions), values[name]
                )
                add_aggregate(
                    global_aggregates, (state, name), len(regions), values[name]
                )

    with (outdir / "block.tsv").open("xb") as block_stream:
        block_stream.write(("\t".join(BLOCK_HEADER) + "\n").encode("ascii"))
        for cell in cell_rows(cells_path):
            pair = (cell.state, cell.group)
            if current_pair is None:
                current_pair = pair
            elif pair != current_pair:
                if pair_index >= len(expected_pairs) or current_pair != expected_pairs[pair_index]:
                    fail("cell rows are not in canonical state/group order")
                pair_index += 1
                consume(current_pair, chunk, block_stream)
                current_pair = pair
                chunk = []
            chunk.append(cell)
        if current_pair is None:
            fail("raw scalar cells has no data rows")
        if pair_index >= len(expected_pairs) or current_pair != expected_pairs[pair_index]:
            fail("cell rows are not in canonical state/group order")
        pair_index += 1
        consume(current_pair, chunk, block_stream)

    if pair_index != len(expected_pairs) or floors is None:
        fail("cell state/group Cartesian product is incomplete")
    expected_blocks = len(STATES) * len(groups) * len(floors)
    if block_count != expected_blocks:
        fail("block census failed")

    for state in STATES:
        for floor in floors:
            check_scope_closure(floor_aggregates, (state, floor))
        for group in groups:
            check_scope_closure(group_aggregates, (state, group))
        check_scope_closure(global_aggregates, (state,))

    floor_keys = [
        (state, floor, name)
        for state in STATES for floor in floors for name in VECTORS
    ]
    group_keys = [
        (state, group, name)
        for state in STATES for group in groups for name in VECTORS
    ]
    global_keys = [(state, name) for state in STATES for name in VECTORS]
    if set(floor_aggregates) != set(floor_keys):
        fail("floor aggregate census failed")
    if set(group_aggregates) != set(group_keys):
        fail("group aggregate census failed")
    if set(global_aggregates) != set(global_keys):
        fail("global aggregate census failed")
    write_summary(
        outdir / "floor.tsv", SUMMARY_HEADERS["floor.tsv"], floor_keys,
        floor_aggregates,
    )
    write_summary(
        outdir / "group.tsv", SUMMARY_HEADERS["group.tsv"], group_keys,
        group_aggregates,
    )
    write_summary(
        outdir / "global.tsv", SUMMARY_HEADERS["global.tsv"], global_keys,
        global_aggregates,
    )
    print(
        "FROZEN-SCALAR LEDGER COMPLETE "
        f"states=2 floors={len(floors)} groups={len(groups)} "
        f"regions={len(regions)} blocks={block_count} vectors={len(VECTORS)}"
    )


if __name__ == "__main__":
    main()
