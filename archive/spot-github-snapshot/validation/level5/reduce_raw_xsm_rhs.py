#!/usr/bin/env python3
"""Deterministically reduce raw radial source/RHS cells to public tables."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import struct
import sys


CELL_HEADER = (
    "plane", "group", "region", "material", "volume",
    "phi_old8", "phi8", "tx8", "s0_8", "leak8_in", "qf8",
    "sour8", "scatter_final8", "phi_old9", "phi9", "tx9", "s0_9",
    "leak9_in", "qf9", "sour9", "scatter_final9",
)
BALANCE_TERMS = ("collision", "self", "fission", "scatter_used", "axial")
TERMS = (*BALANCE_TERMS, "radial", "scatter_final", "source_lag")
VALUE_HEADER = (
    "count", "e2",
    *(f"integral_{name}" for name in TERMS),
    *(f"projection_{name}" for name in TERMS),
    *(f"cosine_{name}" for name in TERMS),
)
TABLES = {
    "plane_group.tsv": ("plane", "group"),
    "plane.tsv": ("plane",),
    "group.tsv": ("group",),
}
INTEGER_FIELDS = {"plane", "group", "region", "material"}


def fail(message: str) -> None:
    raise SystemExit(f"reduce_raw_xsm_rhs: {message}")


def f32(value: float) -> float:
    return struct.unpack("=f", struct.pack("=f", value))[0]


def read_cells(path: Path) -> list[dict[str, int | float]]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        fail("cells.tsv is not a nonempty regular file")
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        fail("cells.tsv has noncanonical line endings")
    table = list(csv.reader(raw.decode("utf-8", errors="strict").splitlines(),
                            delimiter="\t", strict=True))
    if not table or tuple(table[0]) != CELL_HEADER:
        fail("cells.tsv header differs from the locked schema")
    rows: list[dict[str, int | float]] = []
    for line, fields in enumerate(table[1:], 2):
        if len(fields) != len(CELL_HEADER):
            fail(f"cells.tsv:{line}: wrong field count")
        row: dict[str, int | float] = {}
        for name, value in zip(CELL_HEADER, fields):
            try:
                row[name] = int(value) if name in INTEGER_FIELDS else float(value)
            except ValueError:
                fail(f"cells.tsv:{line}: invalid numeric field {name}")
            if isinstance(row[name], float) and not math.isfinite(row[name]):
                fail(f"cells.tsv:{line}: non-finite field {name}")
        rows.append(row)
    if len(rows) != 8880:
        fail(f"expected 8880 cells, found {len(rows)}")
    expected = [
        (plane, group, region)
        for plane in range(1, 4)
        for group in range(1, 371)
        for region in range(1, 9)
    ]
    actual = [
        (int(row["plane"]), int(row["group"]), int(row["region"]))
        for row in rows
    ]
    if actual != expected:
        fail("cell keys are not the complete canonical Cartesian order")
    return rows


def value(row: dict[str, int | float], name: str) -> float:
    result = row[name]
    if isinstance(result, int):
        fail(f"{name} unexpectedly has integer type")
    return result


def scale89(rows: list[dict[str, int | float]]) -> float:
    dot = norm = 0.0
    for row in rows:
        volume = value(row, "volume")
        phi8 = value(row, "phi8")
        phi9 = value(row, "phi9")
        dot += (volume * phi9) * phi8
        norm += volume * phi8 * phi8
    if dot <= 0.0 or norm <= 0.0:
        fail("nonpositive normalization primitive")
    return dot / norm


def state(row: dict[str, int | float], step: int) -> dict[str, float]:
    phi = value(row, f"phi{step}")
    qf = value(row, f"qf{step}")
    sour = value(row, f"sour{step}")
    # Both operands are archived binary32 values represented exactly in
    # binary64. Split the stored source algebraically, with no classification
    # parameter and no additional rounding operation.
    scatter_used = sour - qf
    if qf + scatter_used != sour:
        fail(f"step {step}: fission/scatter source does not close exactly")
    result = {
        "collision": -f32(value(row, f"tx{step}") * phi),
        "self": f32(value(row, f"s0_{step}") * phi),
        "fission": qf,
        "scatter_used": scatter_used,
        "axial": -f32(value(row, f"leak{step}_in") * phi),
        "scatter_final": value(row, f"scatter_final{step}"),
    }
    result["radial"] = sum(result[name] for name in BALANCE_TERMS)
    result["source_lag"] = result["scatter_used"] - result["scatter_final"]
    return result


def aggregate(
    rows: list[dict[str, int | float]], keys: tuple[str, ...], scale: float
) -> list[dict[str, int | float]]:
    order: list[tuple[int, ...]] = []
    sums: dict[tuple[int, ...], dict[str, int | float]] = {}
    norms: dict[tuple[int, ...], dict[str, float]] = {}
    for row in rows:
        key = tuple(int(row[name]) for name in keys)
        if key not in sums:
            order.append(key)
            sums[key] = {
                **dict(zip(keys, key)), "count": 0, "e2": 0.0,
                **{f"integral_{name}": 0.0 for name in TERMS},
                **{f"projection_{name}": 0.0 for name in TERMS},
            }
            norms[key] = {name: 0.0 for name in TERMS}
        current = sums[key]
        current["count"] = int(current["count"]) + 1
        volume = value(row, "volume")
        e = value(row, "phi9") - scale * value(row, "phi8")
        current["e2"] = float(current["e2"]) + volume * e * e
        state8 = state(row, 8)
        state9 = state(row, 9)
        delta = {
            name: state9[name] - scale * state8[name]
            for name in (*BALANCE_TERMS, "scatter_final", "source_lag")
        }
        delta["radial"] = sum(delta[name] for name in BALANCE_TERMS)
        for name in TERMS:
            component = delta[name]
            integral = f"integral_{name}"
            projection = f"projection_{name}"
            current[integral] = float(current[integral]) + volume * component
            current[projection] = float(current[projection]) + volume * e * component
            norms[key][name] += volume * component * component
    if order != sorted(order):
        fail(f"aggregate keys {keys} are not canonical")
    result: list[dict[str, int | float]] = []
    for key in order:
        current = sums[key]
        e2 = float(current["e2"])
        # Define the two additive radial summaries from the same five signed
        # terms. This is the exact table identity used below.
        for prefix in ("integral", "projection"):
            current[f"{prefix}_radial"] = sum(
                float(current[f"{prefix}_{name}"])
                for name in BALANCE_TERMS
            )
        for name in TERMS:
            norm2 = norms[key][name]
            projection = float(current[f"projection_{name}"])
            cosine = 0.0 if e2 == 0.0 or norm2 == 0.0 else projection / math.sqrt(e2 * norm2)
            if not math.isfinite(cosine) or abs(cosine) > 1.0:
                fail(f"aggregate {key}: invalid cosine for {name}")
            current[f"cosine_{name}"] = cosine
        result.append(current)
    return result


def encode(header: tuple[str, ...], rows: list[dict[str, int | float]]) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields = [
            str(row[name]) if isinstance(row[name], int) else f"{row[name]:.17e}"
            for name in header
        ]
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def main() -> None:
    if len(sys.argv) != 3:
        fail("two arguments expected: CELLS.tsv OUTDIR")
    cells_path = Path(sys.argv[1])
    outdir = Path(sys.argv[2])
    if outdir.is_symlink() or not outdir.is_dir():
        fail("OUTDIR is not a regular directory")
    if {entry.name for entry in outdir.iterdir()} != {cells_path.name}:
        fail("OUTDIR must contain only cells.tsv before reduction")
    if cells_path.resolve().parent != outdir.resolve() or cells_path.name != "cells.tsv":
        fail("CELLS.tsv must be OUTDIR/cells.tsv")
    rows = read_cells(cells_path)
    scale = scale89(rows)
    for name, keys in TABLES.items():
        reduced = aggregate(rows, keys, scale)
        header = (*keys, *VALUE_HEADER)
        path = outdir / name
        with path.open("xb") as stream:
            stream.write(encode(header, reduced))
    print(
        "RAWRHS REDUCE COMPLETE "
        f"rows={len(rows)} plane_group=1110 plane=3 group=370 c89={scale:.17e}"
    )


if __name__ == "__main__":
    main()
