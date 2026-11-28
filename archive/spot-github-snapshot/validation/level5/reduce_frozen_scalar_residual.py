#!/usr/bin/env python3
"""Reduce frozen physical-cell scalar-balance residuals by rank-one space.

Input is an adapter schema, not the final raw-reader layout.  Column order is
irrelevant, additional columns are ignored, and exactly one listed alias must
be present for every required semantic field.

Cell input semantics
--------------------
state, floor, group, region
    Integer physical-cell key.  The formal states are 8 and 9.
volume
    Positive physical cell volume used as the projection weight.
balance_used
    Integrated cell balance formed with the archived solve-used source.
q_used
    Archived solve-used source density.
q_consistent
    Source density rebuilt from archived REAL32 primitives using the declared
    binary64/mathematical formula at the final flux and eigenvalue.  A raw
    binary32 companion may be present as an extra column but is not a fourth
    residual vector.

Basis input semantics
---------------------
state, group, region
    Rank-one basis key.
basis
    The corresponding radial basis entry.

The observable archived-source mismatch is defined without a causal label:

    mismatch = q_used - q_consistent

With residual density d = (operator*phi - q), this gives the exact identity

    d_consistent = d_used + mismatch.

The reader supplies the archived used-source integrated balance.  This
reducer divides it by the actual cell volume and changes only the source term
to form the consistent and mismatch vectors before applying W=diag(volume),
avoiding a second volume weight.
Every state/floor/group block is lifted from binary64 to Fraction and must
close decomposition, W-orthogonality, and Pythagoras exactly.  No epsilon,
cutoff, relaxation, fitted coefficient, or empirical acceptance rule exists.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path
import re
import sys


NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")
STATES = (8, 9)
KINDS = ("used", "consistent", "mismatch")

# This is the only layer that knows possible raw-reader column names.  The
# computation below consumes the canonical dataclasses exclusively.
CELL_SCHEMA = {
    "state": ("state", "step"),
    "floor": ("floor", "axial_cell", "cell"),
    "group": ("group",),
    "region": ("region",),
    "volume": ("volume", "cell_volume"),
    "balance_used": (
        "balance_used", "residual_used", "cell_balance_used",
    ),
    "q_used": (
        "q_used", "source_used", "archived_source_used",
    ),
    "q_consistent": (
        "q_consistent", "source_consistent", "rebuilt_source_consistent",
    ),
}
BASIS_SCHEMA = {
    "state": ("state", "step"),
    "group": ("group",),
    "region": ("region",),
    "basis": ("basis", "b", "pod_basis"),
}
INTEGER_FIELDS = {"state", "floor", "group", "region"}

BLOCK_HEADER = (
    "state", "residual", "floor", "group", "count", "coefficient",
    "basis_norm2", "balance_sum", "balance_abs_sum", "total_norm2",
    "parallel_norm2", "perp_norm2", "cross", "orthogonality",
    "parallel_fraction", "perp_fraction",
)
AGGREGATE_VALUES = (
    "block_count", "count", "balance_sum", "balance_abs_sum",
    "total_norm2", "parallel_norm2", "perp_norm2", "cross",
    "orthogonality", "parallel_fraction", "perp_fraction",
)
OUTPUT_HEADERS = {
    "block.tsv": BLOCK_HEADER,
    "floor.tsv": ("state", "residual", "floor", *AGGREGATE_VALUES),
    "group.tsv": ("state", "residual", "group", *AGGREGATE_VALUES),
    "global.tsv": ("state", "residual", *AGGREGATE_VALUES),
}


@dataclass(frozen=True)
class Cell:
    state: int
    floor: int
    group: int
    region: int
    volume: float
    balance_used: float
    q_used: float
    q_consistent: float


@dataclass(frozen=True)
class Basis:
    state: int
    group: int
    region: int
    value: float


@dataclass(frozen=True)
class Dimensions:
    floors: tuple[int, ...]
    groups: tuple[int, ...]
    regions: tuple[int, ...]


def fail(message: str) -> None:
    raise SystemExit(f"reduce_frozen_scalar_residual: {message}")


def require_regular(path: Path, label: str) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        fail(f"{label} is not a nonempty regular file")
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        fail(f"{label} has noncanonical line endings")
    return raw


def resolve_schema(
    header: list[str], schema: dict[str, tuple[str, ...]], label: str
) -> dict[str, int]:
    if not header or any(not name for name in header):
        fail(f"{label} has an empty header field")
    if len(header) != len(set(header)):
        fail(f"{label} has duplicate header fields")
    positions = {name: index for index, name in enumerate(header)}
    resolved: dict[str, int] = {}
    for semantic, aliases in schema.items():
        present = [positions[name] for name in aliases if name in positions]
        if len(present) != 1:
            fail(
                f"{label} must contain exactly one alias for {semantic}: "
                f"{aliases}"
            )
        resolved[semantic] = present[0]
    return resolved


def integer(field: str, label: str) -> int:
    text = field.strip()
    if not re.fullmatch(r"[-+]?\d+", text):
        fail(f"{label}: invalid integer {field!r}")
    return int(text)


def number(field: str, label: str) -> float:
    text = field.strip()
    if not NUMBER.fullmatch(text):
        fail(f"{label}: invalid floating value {field!r}")
    value = float(text.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        fail(f"{label}: non-finite floating value")
    return value


def read_rows(
    path: Path, schema: dict[str, tuple[str, ...]], label: str
) -> list[dict[str, int | float]]:
    raw = require_regular(path, label)
    table = list(csv.reader(
        raw.decode("utf-8", errors="strict").splitlines(),
        delimiter="\t", strict=True,
    ))
    if not table:
        fail(f"{label} is empty")
    columns = resolve_schema(table[0], schema, label)
    rows: list[dict[str, int | float]] = []
    for line, fields in enumerate(table[1:], 2):
        if len(fields) != len(table[0]):
            fail(f"{label}:{line}: wrong field count")
        row: dict[str, int | float] = {}
        for semantic, position in columns.items():
            field_label = f"{label}:{line}:{semantic}"
            row[semantic] = (
                integer(fields[position], field_label)
                if semantic in INTEGER_FIELDS
                else number(fields[position], field_label)
            )
        rows.append(row)
    if not rows:
        fail(f"{label} has no data rows")
    return rows


def as_int(row: dict[str, int | float], name: str) -> int:
    value = row[name]
    if not isinstance(value, int):
        fail(f"internal type error for integer {name}")
    return value


def as_float(row: dict[str, int | float], name: str) -> float:
    value = row[name]
    if isinstance(value, int):
        fail(f"internal type error for floating {name}")
    return value


def contiguous(values: set[int], label: str) -> tuple[int, ...]:
    if not values or min(values) != 1 or values != set(range(1, max(values) + 1)):
        fail(f"{label} indices are not contiguous from one")
    return tuple(sorted(values))


def canonicalize(
    raw_cells: list[dict[str, int | float]],
    raw_basis: list[dict[str, int | float]],
) -> tuple[dict[tuple[int, int, int, int], Cell],
           dict[tuple[int, int, int], Basis], Dimensions]:
    cells: dict[tuple[int, int, int, int], Cell] = {}
    for row in raw_cells:
        item = Cell(
            as_int(row, "state"), as_int(row, "floor"),
            as_int(row, "group"), as_int(row, "region"),
            as_float(row, "volume"), as_float(row, "balance_used"),
            as_float(row, "q_used"), as_float(row, "q_consistent"),
        )
        key = (item.state, item.floor, item.group, item.region)
        if key in cells:
            fail(f"duplicate cell key {key}")
        if item.volume <= 0.0:
            fail(f"cell {key} has nonpositive volume")
        cells[key] = item

    if {key[0] for key in cells} != set(STATES):
        fail("cell states must be exactly 8 and 9")
    floors = contiguous({key[1] for key in cells}, "floor")
    groups = contiguous({key[2] for key in cells}, "group")
    regions = contiguous({key[3] for key in cells}, "region")
    expected_cells = {
        (state, floor, group, region)
        for state in STATES for floor in floors for group in groups
        for region in regions
    }
    if set(cells) != expected_cells:
        fail("cells do not form the complete state/floor/group/region product")

    geometry: dict[tuple[int, int], float] = {}
    for item in cells.values():
        key = (item.floor, item.region)
        previous = geometry.setdefault(key, item.volume)
        if previous != item.volume:
            fail(f"cell volume changes across state/group at {key}")

    bases: dict[tuple[int, int, int], Basis] = {}
    for row in raw_basis:
        item = Basis(
            as_int(row, "state"), as_int(row, "group"),
            as_int(row, "region"), as_float(row, "basis"),
        )
        key = (item.state, item.group, item.region)
        if key in bases:
            fail(f"duplicate basis key {key}")
        bases[key] = item
    expected_basis = {
        (state, group, region)
        for state in STATES for group in groups for region in regions
    }
    if set(bases) != expected_basis:
        fail("basis does not form the complete state/group/region product")
    for state in STATES:
        for group in groups:
            if all(bases[(state, group, region)].value == 0.0
                   for region in regions):
                fail(f"state {state} group {group} has a zero basis vector")
    return cells, bases, Dimensions(floors, groups, regions)


def exact(value: float) -> Fraction:
    return Fraction.from_float(value)


def residual_values(item: Cell) -> dict[str, tuple[float, float]]:
    """Return (integrated balance, density) in declared binary64 order."""
    used_density = item.balance_used / item.volume
    mismatch_density = item.q_used - item.q_consistent
    mismatch_balance = item.volume * mismatch_density
    consistent_density = used_density + mismatch_density
    consistent_balance = item.balance_used + mismatch_balance
    return {
        "used": (item.balance_used, used_density),
        "consistent": (consistent_balance, consistent_density),
        "mismatch": (mismatch_balance, mismatch_density),
    }


def exact_block_audit(
    block: list[Cell], bases: dict[tuple[int, int, int], Basis]
) -> None:
    vectors: dict[str, list[tuple[Fraction, Fraction, Fraction]]] = {
        kind: [] for kind in KINDS
    }
    for item in block:
        volume = exact(item.volume)
        b = exact(bases[(item.state, item.group, item.region)].value)
        used = exact(item.balance_used) / volume
        mismatch = exact(item.q_used) - exact(item.q_consistent)
        consistent = used + mismatch
        if consistent != used + mismatch:
            fail("exact archived-source mismatch identity failed")
        balance_consistent = exact(item.balance_used) + volume * mismatch
        if balance_consistent - exact(item.balance_used) != volume * mismatch:
            fail("exact integrated archived-source mismatch identity failed")
        vectors["used"].append((volume, b, used))
        vectors["consistent"].append((volume, b, consistent))
        vectors["mismatch"].append((volume, b, mismatch))

    denominator = sum(
        (volume * b * b for volume, b, _ in vectors["used"]), Fraction(0)
    )
    if denominator <= 0:
        fail("exact basis norm is nonpositive")
    exact_results: dict[
        str, tuple[Fraction, tuple[Fraction, ...], tuple[Fraction, ...]]
    ] = {}
    for kind in KINDS:
        numerator = sum(
            (volume * b * density for volume, b, density in vectors[kind]),
            Fraction(0),
        )
        coefficient = numerator / denominator
        total2 = parallel2 = perp2 = cross = orthogonality = Fraction(0)
        parallel_vector: list[Fraction] = []
        perp_vector: list[Fraction] = []
        for volume, b, density in vectors[kind]:
            parallel = coefficient * b
            perpendicular = density - parallel
            parallel_vector.append(parallel)
            perp_vector.append(perpendicular)
            if density != parallel + perpendicular:
                fail("exact residual decomposition failed")
            total2 += volume * density * density
            parallel2 += volume * parallel * parallel
            perp2 += volume * perpendicular * perpendicular
            cross += volume * parallel * perpendicular
            orthogonality += volume * b * perpendicular
        if cross != 0 or orthogonality != 0:
            fail("exact W-orthogonality failed")
        if total2 != parallel2 + perp2:
            fail("exact Pythagorean identity failed")
        exact_results[kind] = (
            coefficient, tuple(parallel_vector), tuple(perp_vector)
        )
    used_result = exact_results["used"]
    consistent_result = exact_results["consistent"]
    mismatch_result = exact_results["mismatch"]
    if consistent_result[0] != used_result[0] + mismatch_result[0]:
        fail("exact projection-coordinate linearity failed")
    for index in (1, 2):
        if any(
            consistent != used + mismatch
            for consistent, used, mismatch in zip(
                consistent_result[index], used_result[index],
                mismatch_result[index], strict=True,
            )
        ):
            label = "parallel" if index == 1 else "perpendicular"
            fail(f"exact {label}-projection linearity failed")


def float_block(
    state: int, floor: int, group: int, block: list[Cell],
    bases: dict[tuple[int, int, int], Basis], kind: str,
) -> dict[str, int | float | str]:
    denominator = numerator = 0.0
    density: list[tuple[float, float, float, float]] = []
    for item in block:
        b = bases[(state, group, item.region)].value
        balance, value = residual_values(item)[kind]
        density.append((item.volume, b, value, balance))
        numerator += (item.volume * b) * value
        denominator += (item.volume * b) * b
    if denominator <= 0.0 or not math.isfinite(denominator):
        fail(f"state {state} floor {floor} group {group}: invalid basis norm")
    coefficient = numerator / denominator
    balance_sum = balance_abs_sum = 0.0
    total2 = parallel2 = perp2 = cross = orthogonality = 0.0
    for volume, b, value, balance in density:
        parallel = coefficient * b
        perpendicular = value - parallel
        balance_sum += balance
        balance_abs_sum += abs(balance)
        total2 += volume * value * value
        parallel2 += volume * parallel * parallel
        perp2 += volume * perpendicular * perpendicular
        cross += volume * parallel * perpendicular
        orthogonality += volume * b * perpendicular
    parallel_fraction = 0.0 if total2 == 0.0 else parallel2 / total2
    perp_fraction = 0.0 if total2 == 0.0 else perp2 / total2
    values = (
        coefficient, denominator, balance_sum, balance_abs_sum, total2,
        parallel2, perp2, cross, orthogonality, parallel_fraction,
        perp_fraction,
    )
    if any(not math.isfinite(value) for value in values):
        fail(f"state {state} floor {floor} group {group}: non-finite result")
    return {
        "state": state, "residual": kind, "floor": floor, "group": group,
        "count": len(block), "coefficient": coefficient,
        "basis_norm2": denominator, "balance_sum": balance_sum,
        "balance_abs_sum": balance_abs_sum, "total_norm2": total2,
        "parallel_norm2": parallel2, "perp_norm2": perp2, "cross": cross,
        "orthogonality": orthogonality,
        "parallel_fraction": parallel_fraction, "perp_fraction": perp_fraction,
    }


def block_rows(
    cells: dict[tuple[int, int, int, int], Cell],
    bases: dict[tuple[int, int, int], Basis], dimensions: Dimensions,
) -> list[dict[str, int | float | str]]:
    result: list[dict[str, int | float | str]] = []
    for state in STATES:
        for kind in KINDS:
            for floor in dimensions.floors:
                for group in dimensions.groups:
                    block = [
                        cells[(state, floor, group, region)]
                        for region in dimensions.regions
                    ]
                    if kind == "used":
                        # All three exact projections are audited once per
                        # physical block; no global Fraction denominator is built.
                        exact_block_audit(block, bases)
                    result.append(float_block(
                        state, floor, group, block, bases, kind
                    ))
    return result


def aggregate(
    blocks: list[dict[str, int | float | str]], keys: tuple[str, ...]
) -> list[dict[str, int | float | str]]:
    buckets: dict[tuple[int | str, ...], dict[str, int | float | str]] = {}
    order: list[tuple[int | str, ...]] = []
    for block in blocks:
        key = tuple(block[name] for name in keys)
        if key not in buckets:
            order.append(key)
            buckets[key] = {
                **dict(zip(keys, key)), "block_count": 0, "count": 0,
                "balance_sum": 0.0, "balance_abs_sum": 0.0,
                "total_norm2": 0.0, "parallel_norm2": 0.0,
                "perp_norm2": 0.0, "cross": 0.0, "orthogonality": 0.0,
            }
        row = buckets[key]
        row["block_count"] = int(row["block_count"]) + 1
        row["count"] = int(row["count"]) + int(block["count"])
        for name in (
            "balance_sum", "balance_abs_sum", "total_norm2",
            "parallel_norm2", "perp_norm2", "cross", "orthogonality",
        ):
            row[name] = float(row[name]) + float(block[name])
    result: list[dict[str, int | float | str]] = []
    for key in order:
        row = buckets[key]
        total2 = float(row["total_norm2"])
        row["parallel_fraction"] = (
            0.0 if total2 == 0.0 else float(row["parallel_norm2"]) / total2
        )
        row["perp_fraction"] = (
            0.0 if total2 == 0.0 else float(row["perp_norm2"]) / total2
        )
        result.append(row)
    return result


def encode(
    header: tuple[str, ...], rows: list[dict[str, int | float | str]]
) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields: list[str] = []
        for name in header:
            value = row[name]
            if isinstance(value, str):
                fields.append(value)
            elif isinstance(value, int):
                fields.append(str(value))
            else:
                fields.append(f"{value:.17e}")
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def write_new(path: Path, payload: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(payload)


def main() -> None:
    if len(sys.argv) != 4:
        fail("three arguments expected: RAW_CELLS RAW_BASIS OUTDIR")
    cells_path, basis_path, outdir = map(Path, sys.argv[1:])
    if outdir.is_symlink() or not outdir.is_dir():
        fail("OUTDIR is not a regular directory")
    if any((outdir / name).exists() for name in OUTPUT_HEADERS):
        fail("an output table already exists")

    raw_cells = read_rows(cells_path, CELL_SCHEMA, "raw scalar cells")
    raw_basis = read_rows(basis_path, BASIS_SCHEMA, "raw rank-one basis")
    cells, bases, dimensions = canonicalize(raw_cells, raw_basis)
    blocks = block_rows(cells, bases, dimensions)
    tables = {
        "block.tsv": blocks,
        "floor.tsv": aggregate(blocks, ("state", "residual", "floor")),
        "group.tsv": aggregate(blocks, ("state", "residual", "group")),
        "global.tsv": aggregate(blocks, ("state", "residual")),
    }
    expected = {
        "block.tsv": len(STATES) * len(KINDS) * len(dimensions.floors)
        * len(dimensions.groups),
        "floor.tsv": len(STATES) * len(KINDS) * len(dimensions.floors),
        "group.tsv": len(STATES) * len(KINDS) * len(dimensions.groups),
        "global.tsv": len(STATES) * len(KINDS),
    }
    if {name: len(rows) for name, rows in tables.items()} != expected:
        fail("internal output row census failed")
    for name, header in OUTPUT_HEADERS.items():
        write_new(outdir / name, encode(header, tables[name]))
    print(
        "FROZEN-SCALAR REDUCE COMPLETE "
        f"states=2 floors={len(dimensions.floors)} "
        f"groups={len(dimensions.groups)} regions={len(dimensions.regions)} "
        f"blocks={len(blocks)}"
    )


if __name__ == "__main__":
    main()
