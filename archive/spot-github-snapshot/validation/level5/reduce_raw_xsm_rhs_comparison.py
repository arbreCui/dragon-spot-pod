#!/usr/bin/env python3
"""Reduce two frozen raw-XSM RHS cell tables to a strict comparison."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, field
import math
from pathlib import Path
import re
import struct
from typing import Iterable

import reduce_raw_xsm_rhs as rhs


BALANCE_TERMS = ("collision", "self", "fission", "scatter_used", "axial")
TERMS = (*BALANCE_TERMS, "radial")
VALUE_FIELDS = (
    "count",
    "projection_rank1",
    "projection_rank2",
    "x8_delta_integral",
    "x8_delta_norm2",
    "x9_delta_integral",
    "x9_delta_norm2",
)
OUTPUT_KEYS = {
    "summary.tsv": (),
    "plane.tsv": ("plane",),
    "group.tsv": ("group",),
    "plane_group.tsv": ("plane", "group"),
}
OUTPUT_FILES = (
    "arm_scale.tsv",
    "summary.tsv",
    "plane.tsv",
    "group.tsv",
    "plane_group.tsv",
)
ARM_HEADER = (
    "rank",
    "dot",
    "norm_current2",
    "norm_previous2",
    "scale",
    "residual2",
    "rphi",
)

TRAJECTORY_FLOAT_FIELDS = (
    "k_current",
    "k_previous",
    "leak_delta",
    "leak_scale_current",
    "leak_scale_previous",
    "leak_scale",
    "dot_cp",
    "norm_current2",
    "norm_previous2",
    "scale_current",
    "residual2",
    "stored_r_rho",
    "rebuilt_r_rho",
    "stored_r_leak",
    "rebuilt_r_leak",
    "stored_r_phi",
    "rebuilt_r_phi",
)
TRAJECTORY_HEADER = (
    "state_from",
    "state_to",
    "active_cells",
    *(item for name in TRAJECTORY_FLOAT_FIELDS for item in (
        f"{name}_decimal", f"{name}_hex"
    )),
)
NUMBER = re.compile(
    r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?\Z"
)
HEX64 = re.compile(r"[0-9A-F]{16}\Z")


def fail(message: str) -> None:
    raise SystemExit(f"reduce_raw_xsm_rhs_comparison: {message}")


def bits_of(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def explicit_five(
    collision: float,
    self_source: float,
    fission: float,
    scatter_used: float,
    axial: float,
) -> float:
    """Add the five frozen terms in their one declared binary64 order."""

    return (((collision + self_source) + fission) + scatter_used) + axial


@dataclass(frozen=True)
class TrajectoryRow:
    dot: float
    norm_current: float
    norm_previous: float
    scale: float
    residual2: float
    rphi: float


@dataclass(frozen=True)
class ArmScale:
    dot: float
    norm_current2: float
    norm_previous2: float
    scale: float
    residual2: float
    rphi: float


@dataclass
class Bucket:
    count: int = 0
    terms: dict[str, dict[str, float]] = field(default_factory=lambda: {
        name: {
            "projection_rank1": 0.0,
            "projection_rank2": 0.0,
            "x8_delta_integral": 0.0,
            "x8_delta_norm2": 0.0,
            "x9_delta_integral": 0.0,
            "x9_delta_norm2": 0.0,
        }
        for name in BALANCE_TERMS
    })
    x8_radial_norm2: float = 0.0
    x9_radial_norm2: float = 0.0


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        fail(f"{label} is not a nonempty regular file")


def read_trajectory(path: Path, label: str) -> TrajectoryRow:
    """Read one canonical nine-row raw trajectory table and select x8->x9."""

    require_regular(path, label)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        fail(f"{label} has noncanonical line endings")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        fail(f"{label} is not ASCII: {exc}")
    records = list(csv.reader(text.splitlines(), delimiter="\t", strict=True))
    if not records or tuple(records[0]) != TRAJECTORY_HEADER:
        fail(f"{label} header differs from the raw trajectory schema")
    if len(records) != 10:
        fail(f"{label} must contain exactly nine state pairs")

    selected: dict[str, float] | None = None
    for index, fields in enumerate(records[1:], 1):
        if len(fields) != len(TRAJECTORY_HEADER):
            fail(f"{label}: row {index} field count differs")
        if any(re.fullmatch(r"\d+", token) is None for token in fields[:3]):
            fail(f"{label}: row {index} has a noncanonical integer")
        state_from, state_to, active = (int(token) for token in fields[:3])
        if (state_from, state_to, active) != (index - 1, index, 24):
            fail(f"{label}: row {index} state pair or active-cell count differs")
        parsed: dict[str, float] = {}
        cursor = 3
        for name in TRAJECTORY_FLOAT_FIELDS:
            decimal = fields[cursor].strip()
            hexadecimal = fields[cursor + 1]
            cursor += 2
            if NUMBER.fullmatch(decimal) is None or HEX64.fullmatch(hexadecimal) is None:
                fail(f"{label}: row {index} {name} has invalid decimal/hex")
            value = float(decimal.replace("D", "E").replace("d", "e"))
            if not math.isfinite(value) or bits_of(value) != int(hexadecimal, 16):
                fail(f"{label}: row {index} {name} decimal/hex differs")
            parsed[name] = value
        if bits_of(parsed["stored_r_phi"]) != bits_of(parsed["rebuilt_r_phi"]):
            fail(f"{label}: row {index} stored/rebuilt rphi differs")
        if state_from == 8 and state_to == 9:
            selected = parsed

    if selected is None:
        fail(f"{label} has no x8-to-x9 row")
    result = TrajectoryRow(
        selected["dot_cp"],
        selected["norm_current2"],
        selected["norm_previous2"],
        selected["scale_current"],
        selected["residual2"],
        selected["stored_r_phi"],
    )
    if (
        result.dot <= 0.0
        or result.norm_current <= 0.0
        or result.norm_previous <= 0.0
        or result.scale <= 0.0
        or result.residual2 < 0.0
        or result.rphi < 0.0
    ):
        fail(f"{label} x9 primitives are outside their physical domain")
    if bits_of(result.dot / result.norm_previous) != bits_of(result.scale):
        fail(f"{label} x9 scale is not reproducible from DOT/NP2")
    if bits_of(math.sqrt(result.residual2 / result.norm_current)) != bits_of(
        result.rphi
    ):
        fail(f"{label} x9 Rphi is not reproducible from RES2/NC2")
    return result


def cell_key(row: dict[str, int | float]) -> tuple[int, int, int]:
    return (int(row["plane"]), int(row["group"]), int(row["region"]))


def validate_geometry(
    rank1: list[dict[str, int | float]],
    rank2: list[dict[str, int | float]],
) -> None:
    """Require one exact, ordered physical-cell geometry across both ranks."""

    if not rank1 or len(rank1) != len(rank2):
        fail("rank cell counts differ or are empty")
    previous: tuple[int, int, int] | None = None
    for index, (left, right) in enumerate(zip(rank1, rank2), 1):
        left_key = cell_key(left)
        right_key = cell_key(right)
        if left_key != right_key or (previous is not None and left_key <= previous):
            fail(f"cell {index}: rank keys differ or are not canonical")
        previous = left_key
        if int(left["material"]) != int(right["material"]):
            fail(f"cell {index}: material differs across ranks")
        left_volume = rhs.value(left, "volume")
        right_volume = rhs.value(right, "volume")
        if (
            left_volume <= 0.0
            or bits_of(left_volume) != bits_of(right_volume)
        ):
            fail(f"cell {index}: volume differs across ranks")


def compute_arm(
    rows: list[dict[str, int | float]],
    expected: TrajectoryRow,
    label: str,
) -> ArmScale:
    """Rebuild x8/x9 normalization primitives in one fixed binary64 order."""

    dot = 0.0
    norm_current = 0.0
    norm_previous = 0.0
    for row in rows:
        volume = rhs.value(row, "volume")
        phi8 = rhs.value(row, "phi8")
        phi9 = rhs.value(row, "phi9")
        dot = dot + (volume * phi9) * phi8
        norm_current = norm_current + (volume * phi9) * phi9
        norm_previous = norm_previous + (volume * phi8) * phi8
    if (
        not all(math.isfinite(value) for value in (
            dot, norm_current, norm_previous
        ))
        or dot <= 0.0
        or norm_current <= 0.0
        or norm_previous <= 0.0
    ):
        fail(f"{label}: nonpositive normalization primitive")
    scale = dot / norm_previous
    result = ArmScale(
        dot, norm_current, norm_previous, scale,
        expected.residual2, expected.rphi,
    )
    for actual_name, expected_name in (
        ("dot", "dot"),
        ("norm_current2", "norm_current"),
        ("norm_previous2", "norm_previous"),
        ("scale", "scale"),
    ):
        if bits_of(getattr(result, actual_name)) != bits_of(
            getattr(expected, expected_name)
        ):
            fail(
                f"{label}: cells and trajectory {actual_name} differ in "
                "binary64"
            )
    return result


def fixed_state(
    row: dict[str, int | float], step: int
) -> dict[str, float]:
    """Reuse the frozen RHS state semantics and replace its five-term sum."""

    source = rhs.state(row, step)
    result = {name: source[name] for name in BALANCE_TERMS}
    result["radial"] = explicit_five(
        result["collision"],
        result["self"],
        result["fission"],
        result["scatter_used"],
        result["axial"],
    )
    if any(not math.isfinite(value) for value in result.values()):
        fail(f"step {step}: non-finite five-term state")
    return result


def bucket_keys(row: dict[str, int | float]) -> dict[str, tuple[int, ...]]:
    plane = int(row["plane"])
    group = int(row["group"])
    return {
        "summary.tsv": (),
        "plane.tsv": (plane,),
        "group.tsv": (group,),
        "plane_group.tsv": (plane, group),
    }


def get_bucket(
    table: dict[tuple[int, ...], Bucket], key: tuple[int, ...]
) -> Bucket:
    if key not in table:
        table[key] = Bucket()
    return table[key]


def accumulate_cell(
    bucket: Bucket,
    volume: float,
    e1: float,
    e2: float,
    state18: dict[str, float],
    state19: dict[str, float],
    state28: dict[str, float],
    state29: dict[str, float],
    scale1: float,
    scale2: float,
) -> None:
    bucket.count += 1
    delta8: dict[str, float] = {}
    delta9: dict[str, float] = {}
    for name in BALANCE_TERMS:
        arm_delta1 = state19[name] - scale1 * state18[name]
        arm_delta2 = state29[name] - scale2 * state28[name]
        cross8 = state28[name] - state18[name]
        cross9 = state29[name] - state19[name]
        delta8[name] = cross8
        delta9[name] = cross9
        item = bucket.terms[name]
        item["projection_rank1"] = (
            item["projection_rank1"] + (volume * e1) * arm_delta1
        )
        item["projection_rank2"] = (
            item["projection_rank2"] + (volume * e2) * arm_delta2
        )
        item["x8_delta_integral"] = (
            item["x8_delta_integral"] + volume * cross8
        )
        item["x8_delta_norm2"] = (
            item["x8_delta_norm2"] + (volume * cross8) * cross8
        )
        item["x9_delta_integral"] = (
            item["x9_delta_integral"] + volume * cross9
        )
        item["x9_delta_norm2"] = (
            item["x9_delta_norm2"] + (volume * cross9) * cross9
        )
    radial8 = explicit_five(
        delta8["collision"], delta8["self"], delta8["fission"],
        delta8["scatter_used"], delta8["axial"],
    )
    radial9 = explicit_five(
        delta9["collision"], delta9["self"], delta9["fission"],
        delta9["scatter_used"], delta9["axial"],
    )
    bucket.x8_radial_norm2 = (
        bucket.x8_radial_norm2 + (volume * radial8) * radial8
    )
    bucket.x9_radial_norm2 = (
        bucket.x9_radial_norm2 + (volume * radial9) * radial9
    )


def radial_values(bucket: Bucket) -> dict[str, float]:
    """Publish additive radial fields from the five primitive aggregates.

    The two radial squared norms are deliberately different: they are direct
    cellwise norms of add5(dC,dS,dF,dG,dA).  The protocol does not equate a
    separately reassociated binary64 inner product or integral with these
    identity-preserving additive fields.
    """

    def add_field(name: str) -> float:
        return explicit_five(
            bucket.terms["collision"][name],
            bucket.terms["self"][name],
            bucket.terms["fission"][name],
            bucket.terms["scatter_used"][name],
            bucket.terms["axial"][name],
        )

    return {
        "projection_rank1": add_field("projection_rank1"),
        "projection_rank2": add_field("projection_rank2"),
        "x8_delta_integral": add_field("x8_delta_integral"),
        "x8_delta_norm2": bucket.x8_radial_norm2,
        "x9_delta_integral": add_field("x9_delta_integral"),
        "x9_delta_norm2": bucket.x9_radial_norm2,
    }


def rows_for_table(
    table: dict[tuple[int, ...], Bucket], key_names: tuple[str, ...]
) -> list[dict[str, str | int | float]]:
    result: list[dict[str, str | int | float]] = []
    for key in sorted(table):
        bucket = table[key]
        prefix: dict[str, str | int | float] = dict(zip(key_names, key))
        for name in TERMS:
            values = radial_values(bucket) if name == "radial" else bucket.terms[name]
            result.append({
                **prefix,
                "term": name,
                "count": bucket.count,
                **values,
            })
    return result


def encode(
    header: tuple[str, ...], rows: Iterable[dict[str, str | int | float]]
) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields: list[str] = []
        for name in header:
            value = row[name]
            if isinstance(value, str):
                field_value = value
            elif isinstance(value, int):
                field_value = str(value)
            else:
                if not math.isfinite(value):
                    fail(f"non-finite output field {name}")
                field_value = f"{value:.17e}"
            if "\t" in field_value or "\n" in field_value or "\r" in field_value:
                fail(f"output field {name} contains a delimiter")
            fields.append(field_value)
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def build_outputs(
    rank1_rows: list[dict[str, int | float]],
    rank2_rows: list[dict[str, int | float]],
    rank1_trajectory: TrajectoryRow,
    rank2_trajectory: TrajectoryRow,
) -> dict[str, bytes]:
    validate_geometry(rank1_rows, rank2_rows)
    arm1 = compute_arm(rank1_rows, rank1_trajectory, "rank1")
    arm2 = compute_arm(rank2_rows, rank2_trajectory, "rank2")
    tables: dict[str, dict[tuple[int, ...], Bucket]] = {
        name: {} for name in OUTPUT_KEYS
    }
    for left, right in zip(rank1_rows, rank2_rows):
        state18 = fixed_state(left, 8)
        state19 = fixed_state(left, 9)
        state28 = fixed_state(right, 8)
        state29 = fixed_state(right, 9)
        volume = rhs.value(left, "volume")
        e1 = rhs.value(left, "phi9") - arm1.scale * rhs.value(left, "phi8")
        e2 = rhs.value(right, "phi9") - arm2.scale * rhs.value(right, "phi8")
        for table_name, key in bucket_keys(left).items():
            accumulate_cell(
                get_bucket(tables[table_name], key),
                volume,
                e1,
                e2,
                state18,
                state19,
                state28,
                state29,
                arm1.scale,
                arm2.scale,
            )

    arm_rows: list[dict[str, str | int | float]] = [
        {"rank": "rank1", **arm1.__dict__},
        {"rank": "rank2", **arm2.__dict__},
    ]
    outputs = {"arm_scale.tsv": encode(ARM_HEADER, arm_rows)}
    for name, key_names in OUTPUT_KEYS.items():
        header = (*key_names, "term", *VALUE_FIELDS)
        outputs[name] = encode(
            header, rows_for_table(tables[name], key_names)
        )
    if tuple(outputs) != OUTPUT_FILES:
        fail("internal output-file order differs")
    return outputs


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="Compare two frozen raw-XSM five-term RHS cell tables."
    )
    result.add_argument("--rank1", type=Path, required=True)
    result.add_argument("--rank2", type=Path, required=True)
    result.add_argument("--rank1-trajectory", type=Path, required=True)
    result.add_argument("--rank2-trajectory", type=Path, required=True)
    result.add_argument("--output", type=Path, required=True)
    return result


def main() -> None:
    args = parser().parse_args()
    for path, label in ((args.rank1, "rank1"), (args.rank2, "rank2")):
        if path.is_symlink() or not path.is_dir():
            fail(f"{label} is not a regular directory")
    if args.rank1.resolve() == args.rank2.resolve():
        fail("rank1 and rank2 directories are the same")
    if args.output.exists() or args.output.is_symlink():
        fail("output path already exists")
    if not args.output.parent.is_dir() or args.output.parent.is_symlink():
        fail("output parent is not a regular directory")

    rank1_rows = rhs.read_cells(args.rank1 / "cells.tsv")
    rank2_rows = rhs.read_cells(args.rank2 / "cells.tsv")
    trajectory1 = read_trajectory(args.rank1_trajectory, "rank1 trajectory")
    trajectory2 = read_trajectory(args.rank2_trajectory, "rank2 trajectory")
    outputs = build_outputs(rank1_rows, rank2_rows, trajectory1, trajectory2)

    args.output.mkdir()
    for name in OUTPUT_FILES:
        with (args.output / name).open("xb") as stream:
            stream.write(outputs[name])
    if {entry.name for entry in args.output.iterdir()} != set(OUTPUT_FILES):
        fail("output file census differs")
    print(
        "RAWRHS COMPARISON REDUCE COMPLETE "
        f"cells={len(rank1_rows)} summary=6 plane=18 group=2220 "
        "plane_group=6660"
    )


if __name__ == "__main__":
    main()
