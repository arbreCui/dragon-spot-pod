#!/usr/bin/env python3
"""Derive closed plane and energy tables from frozen raw-feedback evidence."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import math
from pathlib import Path
import re
import sys


NUMBER = re.compile(
    r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
)
INTEGER = re.compile(r"\d+")
CELL_HEADER = (
    "plane",
    "group",
    "region",
    "material",
    "volume",
    "phi7",
    "phi8",
    "phi9",
    "leak7",
    "leak8",
    "leak9",
    "e78",
    "e89",
    "q8",
    "q9",
    "rebound",
    "dl78",
    "dl89",
    "lag_product",
    "lag_dl2",
    "lag_e2",
    "same_energy",
    "opposite_energy",
    "zero_energy",
)
INTEGER_FIELDS = {"plane", "group", "region", "material"}
PLANE_CLOSURE_HEADER = (
    "plane",
    "count",
    "nc2_8",
    "nc2_8_share",
    "res2_8",
    "q8",
    "q8_share",
    "local_rphi8",
    "nc2_9",
    "nc2_9_share",
    "res2_9",
    "q9",
    "q9_share",
    "local_rphi9",
    "rebound",
    "rebound_share",
)
PLANE_LAG_HEADER = (
    "plane",
    "count",
    "lag_product",
    "lag_dl2",
    "e2_9",
    "lag_cosine",
    "q9_same",
    "q9_opposite",
    "q9_zero",
    "same_share",
    "opposite_share",
    "zero_share",
)
ENERGY_HEADER = ("group", "upper_ev", "lower_ev")
OUTPUT_NAMES = (
    "plane_closure.tsv",
    "plane_lag.tsv",
    "energy_groups.tsv",
)


class EvidenceError(Exception):
    """The frozen inputs do not satisfy their structural contract."""


@dataclass(frozen=True)
class Pair:
    rrho: float
    rleak: float
    rphi: float
    scale: float
    dot: float
    nc2: float
    np2: float
    res2: float
    leak_delta: float
    leak_scale: float


@dataclass(frozen=True)
class Summary:
    dims: tuple[int, int, int, int]
    k: tuple[float, float, float]
    pair78: Pair
    pair89: Pair
    rebound: tuple[float, float, float, float, float]
    lag: tuple[float, float, float, float, float, float, float]


@dataclass
class Totals:
    count: int = 0
    dot78: float = 0.0
    np2_78: float = 0.0
    nc2_8: float = 0.0
    res2_8: float = 0.0
    dot89: float = 0.0
    np2_89: float = 0.0
    nc2_9: float = 0.0
    res2_9: float = 0.0
    cell_q8: float = 0.0
    cell_q9: float = 0.0
    rebound_plus: float = 0.0
    rebound_minus: float = 0.0
    lag_product: float = 0.0
    lag_dl2: float = 0.0
    e2_9: float = 0.0
    q9_same: float = 0.0
    q9_opposite: float = 0.0
    q9_zero: float = 0.0

    def add(
        self,
        *,
        volume: float,
        phi7: float,
        phi8: float,
        phi9: float,
        e78: float,
        e89: float,
        q8: float,
        q9: float,
        rebound: float,
        lag_product: float,
        lag_dl2: float,
        lag_e2: float,
    ) -> None:
        self.count += 1
        self.dot78 += (volume * phi8) * phi7
        self.np2_78 += (volume * phi7) * phi7
        self.nc2_8 += (volume * phi8) * phi8
        self.res2_8 += volume * (e78 * e78)
        self.dot89 += (volume * phi9) * phi8
        self.np2_89 += (volume * phi8) * phi8
        self.nc2_9 += (volume * phi9) * phi9
        self.res2_9 += volume * (e89 * e89)
        self.cell_q8 += q8
        self.cell_q9 += q9
        if rebound > 0.0:
            self.rebound_plus += rebound
        elif rebound < 0.0:
            self.rebound_minus += rebound
        self.lag_product += lag_product
        self.lag_dl2 += lag_dl2
        self.e2_9 += lag_e2
        if lag_product > 0.0:
            self.q9_same += q9
        elif lag_product < 0.0:
            self.q9_opposite += q9
        else:
            self.q9_zero += q9


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file():
        raise EvidenceError(f"{label} is not a regular file: {path}")
    if path.stat().st_size == 0:
        raise EvidenceError(f"{label} is empty: {path}")


def canonical_text(path: Path, label: str) -> str:
    require_regular(path, label)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise EvidenceError(f"{label} does not use canonical LF records")
    try:
        return raw.decode("ascii", errors="strict")
    except UnicodeDecodeError as exc:
        raise EvidenceError(f"{label} is not ASCII text") from exc


def as_float(field: str, label: str) -> float:
    token = field.strip()
    if NUMBER.fullmatch(token) is None:
        raise EvidenceError(f"{label} is not a floating value: {field!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise EvidenceError(f"{label} is not finite")
    return value


def as_int(field: str, label: str) -> int:
    if INTEGER.fullmatch(field) is None:
        raise EvidenceError(f"{label} is not an unsigned decimal integer: {field!r}")
    return int(field)


def exact(actual: float, expected: float, label: str) -> None:
    if not math.isfinite(actual) or actual != expected:
        raise EvidenceError(
            f"{label} does not reproduce: {actual:.17E} != {expected:.17E}"
        )


def parse_values(line: str, prefix: str, count: int, label: str) -> tuple[float, ...]:
    fields = line.split()
    wanted = prefix.split()
    if fields[: len(wanted)] != wanted or len(fields) != len(wanted) + count:
        raise EvidenceError(f"malformed {label} summary record")
    return tuple(
        as_float(field, f"{label} field {index}")
        for index, field in enumerate(fields[len(wanted) :], 1)
    )


def parse_pair(line: str, name: str) -> Pair:
    values = parse_values(line, f"RAWFEEDBACK {name}", 10, name)
    pair = Pair(*values)
    if (
        min(pair.rrho, pair.rleak, pair.rphi, pair.res2) < 0.0
        or pair.nc2 <= 0.0
        or pair.np2 <= 0.0
        or pair.leak_delta < 0.0
        or pair.leak_scale < 0.0
    ):
        raise EvidenceError(f"{name} contains an invalid norm or residual")
    exact(pair.scale, pair.dot / pair.np2, f"{name} global scale")
    exact(pair.rphi, math.sqrt(pair.res2 / pair.nc2), f"{name} Rphi")
    expected_rleak = (
        0.0 if pair.leak_scale == 0.0 else pair.leak_delta / pair.leak_scale
    )
    exact(pair.rleak, expected_rleak, f"{name} Rleak")
    return pair


def parse_summary(path: Path) -> Summary:
    lines = canonical_text(path, "summary").splitlines()
    if len(lines) != 7 or any(not line for line in lines):
        raise EvidenceError("summary must contain exactly seven nonempty records")

    dims_fields = lines[0].split()
    if dims_fields[:2] != ["RAWFEEDBACK", "DIMS"] or len(dims_fields) != 6:
        raise EvidenceError("malformed DIMS summary record")
    dims = tuple(
        as_int(field, f"DIMS field {index}")
        for index, field in enumerate(dims_fields[2:], 1)
    )
    if dims != (3, 370, 8, 8880):
        raise EvidenceError(f"unexpected frozen dimensions: {dims}")

    k = parse_values(lines[1], "RAWFEEDBACK K", 3, "K")
    if min(k) <= 0.0:
        raise EvidenceError("summary contains a nonpositive eigenvalue")
    pair78 = parse_pair(lines[2], "PAIR78")
    pair89 = parse_pair(lines[3], "PAIR89")
    exact(pair78.rrho, abs(1.0 / k[1] - 1.0 / k[0]), "PAIR78 Rrho")
    exact(pair89.rrho, abs(1.0 / k[2] - 1.0 / k[1]), "PAIR89 Rrho")

    rebound = parse_values(lines[4], "RAWFEEDBACK REBOUND", 5, "REBOUND")
    if rebound[0] < 0.0 or rebound[1] < 0.0 or rebound[3] < 0.0 or rebound[4] > 0.0:
        raise EvidenceError("summary contains an invalid signed rebound")
    exact(rebound[2], rebound[1] - rebound[0], "REBOUND delta")

    lag = parse_values(lines[5], "RAWFEEDBACK LAG78-89", 7, "LAG78-89")
    if min(lag[1], lag[2], lag[4], lag[5], lag[6]) < 0.0:
        raise EvidenceError("summary contains an invalid lag norm or class energy")
    if lag[1] == 0.0 or lag[2] == 0.0:
        raise EvidenceError("summary lag cosine has a zero norm")
    exact(lag[3], lag[0] / math.sqrt(lag[1] * lag[2]), "lag cosine")
    if not -1.0 <= lag[3] <= 1.0:
        raise EvidenceError("summary lag cosine lies outside [-1,1]")

    if lines[6] != "RAWFEEDBACK COMPLETE":
        raise EvidenceError("summary has no exact completion record")
    return Summary(dims, k, pair78, pair89, rebound, lag)


def parse_cell_rows(path: Path) -> list[dict[str, int | float]]:
    text = canonical_text(path, "cells")
    records = list(csv.reader(text.splitlines(), delimiter="\t", strict=True))
    if not records or tuple(records[0]) != CELL_HEADER:
        raise EvidenceError("cells header differs from the locked schema")
    if len(records) != 8881:
        raise EvidenceError(f"cells has {len(records) - 1} data rows instead of 8880")

    rows: list[dict[str, int | float]] = []
    for line_number, fields in enumerate(records[1:], 2):
        if len(fields) != len(CELL_HEADER):
            raise EvidenceError(f"cells line {line_number} has the wrong field count")
        row: dict[str, int | float] = {}
        for name, field in zip(CELL_HEADER, fields):
            if name in INTEGER_FIELDS:
                row[name] = as_int(field, f"cells line {line_number} {name}")
            else:
                row[name] = as_float(field, f"cells line {line_number} {name}")
        rows.append(row)
    return rows


def floating(row: dict[str, int | float], name: str) -> float:
    value = row[name]
    if isinstance(value, int):
        raise EvidenceError(f"internal field-type error for {name}")
    return value


def integer(row: dict[str, int | float], name: str) -> int:
    value = row[name]
    if not isinstance(value, int):
        raise EvidenceError(f"internal field-type error for {name}")
    return value


def validate_cells(rows: list[dict[str, int | float]], summary: Summary) -> tuple[Totals, list[Totals]]:
    expected_keys = [
        (plane, group, region)
        for plane in range(1, 4)
        for group in range(1, 371)
        for region in range(1, 9)
    ]
    actual_keys = [
        (integer(row, "plane"), integer(row, "group"), integer(row, "region"))
        for row in rows
    ]
    if actual_keys != expected_keys:
        raise EvidenceError("cells is not the ordered 3 x 370 x 8 Cartesian table")

    geometry: dict[tuple[int, int], tuple[int, float]] = {}
    leakage: dict[tuple[int, int], tuple[float, float, float]] = {}
    global_totals = Totals()
    planes = [Totals() for _ in range(3)]
    leak_delta78 = 0.0
    leak_scale78 = 0.0
    leak_delta89 = 0.0
    leak_scale89 = 0.0

    for line_number, row in enumerate(rows, 2):
        plane = integer(row, "plane")
        group = integer(row, "group")
        region = integer(row, "region")
        material = integer(row, "material")
        volume = floating(row, "volume")
        phi7 = floating(row, "phi7")
        phi8 = floating(row, "phi8")
        phi9 = floating(row, "phi9")
        leak7 = floating(row, "leak7")
        leak8 = floating(row, "leak8")
        leak9 = floating(row, "leak9")
        if material <= 0 or volume <= 0.0 or min(phi7, phi8, phi9) <= 0.0:
            raise EvidenceError(f"cells line {line_number} has nonpositive active data")

        geometry_value = (material, volume)
        old_geometry = geometry.setdefault((plane, region), geometry_value)
        if geometry_value != old_geometry:
            raise EvidenceError(f"cells line {line_number} changes frozen geometry")
        leakage_value = (leak7, leak8, leak9)
        old_leakage = leakage.setdefault((plane, group), leakage_value)
        if leakage_value != old_leakage:
            raise EvidenceError(f"cells line {line_number} changes leakage across regions")

        e78 = phi8 - summary.pair78.scale * phi7
        e89 = phi9 - summary.pair89.scale * phi8
        q8 = volume * (e78 * e78) / summary.pair78.nc2
        q9 = volume * (e89 * e89) / summary.pair89.nc2
        rebound = q9 - q8
        dl78 = leak8 - leak7
        dl89 = leak9 - leak8
        lag_product = (volume * dl78) * e89
        lag_dl2 = volume * (dl78 * dl78)
        lag_e2 = volume * (e89 * e89)
        if lag_product > 0.0:
            same_energy, opposite_energy, zero_energy = q9, 0.0, 0.0
        elif lag_product < 0.0:
            same_energy, opposite_energy, zero_energy = 0.0, q9, 0.0
        else:
            same_energy, opposite_energy, zero_energy = 0.0, 0.0, q9

        derived = {
            "e78": e78,
            "e89": e89,
            "q8": q8,
            "q9": q9,
            "rebound": rebound,
            "dl78": dl78,
            "dl89": dl89,
            "lag_product": lag_product,
            "lag_dl2": lag_dl2,
            "lag_e2": lag_e2,
            "same_energy": same_energy,
            "opposite_energy": opposite_energy,
            "zero_energy": zero_energy,
        }
        for name, value in derived.items():
            exact(floating(row, name), value, f"cells line {line_number} {name}")

        values = dict(
            volume=volume,
            phi7=phi7,
            phi8=phi8,
            phi9=phi9,
            e78=e78,
            e89=e89,
            q8=q8,
            q9=q9,
            rebound=rebound,
            lag_product=lag_product,
            lag_dl2=lag_dl2,
            lag_e2=lag_e2,
        )
        global_totals.add(**values)
        planes[plane - 1].add(**values)

        if region == 1:
            leak_delta78 = max(leak_delta78, abs(dl78))
            leak_scale78 = max(leak_scale78, abs(leak7), abs(leak8))
            leak_delta89 = max(leak_delta89, abs(dl89))
            leak_scale89 = max(leak_scale89, abs(leak8), abs(leak9))

    if global_totals.count != summary.dims[3] or any(
        plane.count != 2960 for plane in planes
    ):
        raise EvidenceError("cell counts do not close by plane")

    pair_checks = (
        (global_totals.dot78, summary.pair78.dot, "PAIR78 dot"),
        (global_totals.np2_78, summary.pair78.np2, "PAIR78 previous norm"),
        (global_totals.nc2_8, summary.pair78.nc2, "PAIR78 current norm"),
        (global_totals.res2_8, summary.pair78.res2, "PAIR78 residual norm"),
        (global_totals.dot89, summary.pair89.dot, "PAIR89 dot"),
        (global_totals.np2_89, summary.pair89.np2, "PAIR89 previous norm"),
        (global_totals.nc2_9, summary.pair89.nc2, "PAIR89 current norm"),
        (global_totals.res2_9, summary.pair89.res2, "PAIR89 residual norm"),
        (leak_delta78, summary.pair78.leak_delta, "PAIR78 leakage difference"),
        (leak_scale78, summary.pair78.leak_scale, "PAIR78 leakage scale"),
        (leak_delta89, summary.pair89.leak_delta, "PAIR89 leakage difference"),
        (leak_scale89, summary.pair89.leak_scale, "PAIR89 leakage scale"),
    )
    for actual, expected, label in pair_checks:
        exact(actual, expected, label)

    rebound_checks = (
        global_totals.cell_q8,
        global_totals.cell_q9,
        global_totals.cell_q9 - global_totals.cell_q8,
        global_totals.rebound_plus,
        global_totals.rebound_minus,
    )
    for index, (actual, expected) in enumerate(zip(rebound_checks, summary.rebound), 1):
        exact(actual, expected, f"REBOUND field {index}")

    lag_checks = (
        global_totals.lag_product,
        global_totals.lag_dl2,
        global_totals.e2_9,
        global_totals.q9_same,
        global_totals.q9_opposite,
        global_totals.q9_zero,
    )
    for index, (actual, expected) in enumerate(
        zip(lag_checks, (summary.lag[0], summary.lag[1], summary.lag[2], *summary.lag[4:])),
        1,
    ):
        exact(actual, expected, f"LAG field {index}")
    exact(global_totals.e2_9, summary.pair89.res2, "lag/residual energy identity")
    return global_totals, planes


def parse_energy(path: Path) -> list[float]:
    require_regular(path, "mgx")
    try:
        stream = path.open("rb")
    except OSError as exc:
        raise EvidenceError(f"cannot open mgx: {path}") from exc
    with stream:
        header: list[str] = []
        for line_number in range(1, 4):
            raw = stream.readline()
            if not raw.endswith(b"\n") or b"\r" in raw:
                raise EvidenceError(f"mgx line {line_number} is not a canonical LF record")
            try:
                header.append(raw[:-1].decode("ascii", errors="strict"))
            except UnicodeDecodeError as exc:
                raise EvidenceError(f"mgx line {line_number} is not ASCII") from exc
        if header[0].split() != ["MGXEXP", "1"]:
            raise EvidenceError("mgx has an unexpected format declaration")
        dims = header[1].split()
        if len(dims) != 5 or dims[0] != "DIM" or any(
            INTEGER.fullmatch(field) is None for field in dims[1:]
        ):
            raise EvidenceError("mgx has a malformed DIM record")
        if int(dims[1]) != 370:
            raise EvidenceError("mgx is not a 370-group export")
        if header[2] != "ENERGY_EV_DESCENDING":
            raise EvidenceError("mgx has no leading ENERGY_EV_DESCENDING block")

        edges: list[float] = []
        line_number = 3
        section_found = False
        for raw in stream:
            line_number += 1
            if not raw.endswith(b"\n") or b"\r" in raw:
                raise EvidenceError(f"mgx line {line_number} is not a canonical LF record")
            try:
                line = raw[:-1].decode("ascii", errors="strict")
            except UnicodeDecodeError as exc:
                raise EvidenceError(f"mgx line {line_number} is not ASCII") from exc
            tokens = line.split()
            if not tokens:
                raise EvidenceError("mgx energy block contains an empty record")
            if any(NUMBER.fullmatch(token) is None for token in tokens):
                section_found = True
                break
            edges.extend(as_float(token, f"mgx edge {len(edges) + 1}") for token in tokens)
            if len(edges) > 371:
                raise EvidenceError("mgx energy block contains more than 371 edges")

    if not section_found or len(edges) != 371:
        raise EvidenceError(f"mgx energy block contains {len(edges)} edges instead of 371")
    if any(edge <= 0.0 for edge in edges):
        raise EvidenceError("mgx energy grid contains a nonpositive edge")
    if any(upper <= lower for upper, lower in zip(edges, edges[1:])):
        raise EvidenceError("mgx energy edges are not strictly descending")
    return edges


def f(value: float) -> str:
    if not math.isfinite(value):
        raise EvidenceError("attempted to emit a non-finite value")
    return f"{value:.17E}"


def write_table(path: Path, header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    with path.open("x", encoding="ascii", newline="\n") as stream:
        stream.write("\t".join(header) + "\n")
        for row in rows:
            if len(row) != len(header):
                raise EvidenceError(f"internal row-width error for {path.name}")
            stream.write("\t".join(row) + "\n")


def derive_rows(
    summary: Summary, planes: list[Totals], edges: list[float]
) -> tuple[list[tuple[str, ...]], list[tuple[str, ...]], list[tuple[str, ...]]]:
    global_q8 = summary.pair78.res2 / summary.pair78.nc2
    global_q9 = summary.pair89.res2 / summary.pair89.nc2
    global_rebound = global_q9 - global_q8
    if global_q8 <= 0.0 or global_q9 <= 0.0 or global_rebound == 0.0:
        raise EvidenceError("global plane normalizers are not defined")

    closure_rows: list[tuple[str, ...]] = []
    lag_rows: list[tuple[str, ...]] = []
    for plane_number, plane in enumerate(planes, 1):
        if (
            plane.nc2_8 <= 0.0
            or plane.nc2_9 <= 0.0
            or plane.res2_8 <= 0.0
            or plane.res2_9 <= 0.0
            or plane.lag_dl2 <= 0.0
            or plane.e2_9 <= 0.0
        ):
            raise EvidenceError(f"plane {plane_number} has an undefined norm")
        q8 = plane.res2_8 / summary.pair78.nc2
        q9 = plane.res2_9 / summary.pair89.nc2
        rebound = q9 - q8
        lag_cosine = plane.lag_product / math.sqrt(plane.lag_dl2 * plane.e2_9)
        if not -1.0 <= lag_cosine <= 1.0:
            raise EvidenceError(f"plane {plane_number} lag cosine lies outside [-1,1]")
        closure_rows.append(
            (
                str(plane_number),
                str(plane.count),
                f(plane.nc2_8),
                f(plane.nc2_8 / summary.pair78.nc2),
                f(plane.res2_8),
                f(q8),
                f(q8 / global_q8),
                f(math.sqrt(plane.res2_8 / plane.nc2_8)),
                f(plane.nc2_9),
                f(plane.nc2_9 / summary.pair89.nc2),
                f(plane.res2_9),
                f(q9),
                f(q9 / global_q9),
                f(math.sqrt(plane.res2_9 / plane.nc2_9)),
                f(rebound),
                f(rebound / global_rebound),
            )
        )
        lag_rows.append(
            (
                str(plane_number),
                str(plane.count),
                f(plane.lag_product),
                f(plane.lag_dl2),
                f(plane.e2_9),
                f(lag_cosine),
                f(plane.q9_same),
                f(plane.q9_opposite),
                f(plane.q9_zero),
                f(plane.q9_same / q9),
                f(plane.q9_opposite / q9),
                f(plane.q9_zero / q9),
            )
        )

    energy_rows = [
        (str(group), f(edges[group - 1]), f(edges[group]))
        for group in range(1, 371)
    ]
    return closure_rows, lag_rows, energy_rows


def prepare_output(path: Path) -> None:
    if path.is_symlink() or not path.is_dir():
        raise EvidenceError(f"output must be a pre-existing regular directory: {path}")
    entries = list(path.iterdir())
    if entries:
        raise EvidenceError(f"output directory is not empty: {path}")


def emit_summary(
    summary: Summary,
    planes: list[Totals],
    edges: list[float],
) -> None:
    global_q8 = summary.pair78.res2 / summary.pair78.nc2
    global_q9 = summary.pair89.res2 / summary.pair89.nc2
    print("PLANEENERGY DIMS 3 370 8 8880")
    print(
        "PLANEENERGY GLOBAL"
        f" {f(summary.pair78.scale)} {f(summary.pair89.scale)}"
        f" {f(summary.pair78.nc2)} {f(summary.pair78.res2)}"
        f" {f(summary.pair89.nc2)} {f(summary.pair89.res2)}"
        f" {f(global_q9 - global_q8)}"
    )
    for plane_number, plane in enumerate(planes, 1):
        q8 = plane.res2_8 / summary.pair78.nc2
        q9 = plane.res2_9 / summary.pair89.nc2
        cosine = plane.lag_product / math.sqrt(plane.lag_dl2 * plane.e2_9)
        print(
            f"PLANEENERGY PLANE {plane_number} {plane.count}"
            f" {f(q8)} {f(q9)} {f(q9 - q8)} {f(cosine)}"
        )
    for group in (20, 80, 322, 323):
        print(
            f"PLANEENERGY TARGET {group}"
            f" {f(edges[group - 1])} {f(edges[group])}"
        )
    print("PLANEENERGY COMPLETE")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Derive no-solve plane closure and formal energy bounds."
    )
    parser.add_argument("--cells", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--mgx", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def run(args: argparse.Namespace) -> None:
    prepare_output(args.output)
    summary = parse_summary(args.summary)
    rows = parse_cell_rows(args.cells)
    _, planes = validate_cells(rows, summary)
    edges = parse_energy(args.mgx)
    closure_rows, lag_rows, energy_rows = derive_rows(summary, planes, edges)
    write_table(args.output / OUTPUT_NAMES[0], PLANE_CLOSURE_HEADER, closure_rows)
    write_table(args.output / OUTPUT_NAMES[1], PLANE_LAG_HEADER, lag_rows)
    write_table(args.output / OUTPUT_NAMES[2], ENERGY_HEADER, energy_rows)

    entries = sorted(entry.name for entry in args.output.iterdir())
    if entries != sorted(OUTPUT_NAMES) or any(
        (args.output / name).is_symlink() or not (args.output / name).is_file()
        for name in OUTPUT_NAMES
    ):
        raise EvidenceError("output census differs from the three locked tables")
    emit_summary(summary, planes, edges)


def main() -> int:
    try:
        run(parse_args())
    except (EvidenceError, OSError, csv.Error) as exc:
        print(f"feedback_plane_energy.py: ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
