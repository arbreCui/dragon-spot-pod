#!/usr/bin/env python3
"""Reduce the frozen x8/x9 rank-one trial-space evidence."""

from __future__ import annotations

import csv
from fractions import Fraction
import math
from pathlib import Path
import sys


RHS_HEADER = (
    "plane", "group", "region", "material", "volume",
    "phi_old8", "phi8", "tx8", "s0_8", "leak8_in", "qf8",
    "sour8", "scatter_final8", "phi_old9", "phi9", "tx9", "s0_9",
    "leak9_in", "qf9", "sour9", "scatter_final9",
)
BASIS_HEADER = ("group", "region", "volume", "b8", "b9")
META_HEADER = (
    "group", "nmode8", "nmode9", "nsnap8", "nsnap9",
    "coeff8_1", "coeff8_2", "coeff8_3",
    "coeff9_1", "coeff9_2", "coeff9_3",
    "sigma1_8", "sigma2_8", "sigma3_8",
    "sigma1_9", "sigma2_9", "sigma3_9",
    "rec_err8", "rec_err9", "ortho8", "ortho9",
)
CELL_HEADER = (
    "plane", "group", "region", "volume", "phi8", "phi9", "e89",
    "b8", "b9", "parallel8", "perp8", "parallel9", "perp9",
)
ENERGY_HEADER = (
    "count", "e2",
    "parallel8_2", "perp8_2", "cross8",
    "parallel8_fraction", "perp8_fraction",
    "parallel9_2", "perp9_2", "cross9",
    "parallel9_fraction", "perp9_fraction",
)
PLANE_GROUP_HEADER = (
    "plane", "group", "coefficient8", "coefficient9",
    "basis_norm8_2", "basis_norm9_2", *ENERGY_HEADER,
)
PLANE_HEADER = ("plane", *ENERGY_HEADER)
GROUP_HEADER = ("group", *ENERGY_HEADER)
GLOBAL_HEADER = ("c89", "dot89", "norm8_2", *ENERGY_HEADER)
SUBSPACE_HEADER = (
    "group", "count", "basis_norm8_2", "basis_norm9_2",
    "basis_cross89", "overlap2", "distance2",
)
INTEGER_FIELDS = {
    "plane", "group", "region", "material", "count",
    "nmode8", "nmode9", "nsnap8", "nsnap9",
}
OUTPUTS = (
    "cells.tsv", "plane_group.tsv", "plane.tsv", "group.tsv",
    "global.tsv", "subspace.tsv",
)


def fail(message: str) -> None:
    raise SystemExit(f"reduce_raw_xsm_rank1: {message}")


def require_input(path: Path, label: str) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        fail(f"{label} is not a nonempty regular file")
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        fail(f"{label} has noncanonical line endings")
    return raw


def read_table(
    path: Path, header: tuple[str, ...], label: str
) -> list[dict[str, int | float]]:
    raw = require_input(path, label)
    table = list(csv.reader(
        raw.decode("utf-8", errors="strict").splitlines(),
        delimiter="\t", strict=True,
    ))
    if not table or tuple(table[0]) != header:
        fail(f"{label} header differs from the locked schema")
    rows: list[dict[str, int | float]] = []
    for line, fields in enumerate(table[1:], 2):
        if len(fields) != len(header):
            fail(f"{label}:{line}: wrong field count")
        row: dict[str, int | float] = {}
        for name, field in zip(header, fields):
            try:
                value: int | float
                value = int(field) if name in INTEGER_FIELDS else float(field)
            except ValueError:
                fail(f"{label}:{line}: invalid numeric field {name}")
            if isinstance(value, float) and not math.isfinite(value):
                fail(f"{label}:{line}: non-finite field {name}")
            row[name] = value
        rows.append(row)
    return rows


def real(row: dict[str, int | float], name: str) -> float:
    value = row[name]
    if isinstance(value, int):
        fail(f"{name} unexpectedly has integer type")
    return value


def exact(value: float) -> Fraction:
    return Fraction.from_float(value)


def validate_inputs(
    rhs: list[dict[str, int | float]],
    basis: list[dict[str, int | float]],
    meta: list[dict[str, int | float]],
) -> None:
    expected_cells = [
        (plane, group, region)
        for plane in range(1, 4)
        for group in range(1, 371)
        for region in range(1, 9)
    ]
    actual_cells = [
        (int(row["plane"]), int(row["group"]), int(row["region"]))
        for row in rhs
    ]
    if actual_cells != expected_cells:
        fail("RHS cells are not the complete canonical 3 x 370 x 8 grid")
    expected_basis = [
        (group, region)
        for group in range(1, 371)
        for region in range(1, 9)
    ]
    actual_basis = [
        (int(row["group"]), int(row["region"])) for row in basis
    ]
    if actual_basis != expected_basis:
        fail("basis rows are not the complete canonical 370 x 8 grid")
    if [int(row["group"]) for row in meta] != list(range(1, 371)):
        fail("group metadata are not in complete canonical order")

    basis_map = {
        (int(row["group"]), int(row["region"])): row for row in basis
    }
    volume_by_region: dict[int, float] = {}
    for line, row in enumerate(basis, 2):
        group = int(row["group"])
        region = int(row["region"])
        volume = real(row, "volume")
        if volume <= 0.0:
            fail(f"raw_basis.tsv:{line}: nonpositive volume")
        old = volume_by_region.setdefault(region, volume)
        if old != volume:
            fail(f"raw_basis.tsv:{line}: volume changes across groups")
        if real(row, "b8") == 0.0 and real(row, "b9") == 0.0:
            fail(f"raw_basis.tsv:{line}: both basis entries are zero")
        if (group, region) not in basis_map:
            fail("internal basis key failure")

    for line, row in enumerate(rhs, 2):
        group = int(row["group"])
        region = int(row["region"])
        if int(row["material"]) <= 0:
            fail(f"RHS cells.tsv:{line}: inactive material")
        if real(row, "volume") != real(basis_map[(group, region)], "volume"):
            fail(f"RHS cells.tsv:{line}: volume does not bit-match basis")
        if real(row, "phi8") <= 0.0 or real(row, "phi9") <= 0.0:
            fail(f"RHS cells.tsv:{line}: nonpositive flux")

    for line, row in enumerate(meta, 2):
        if (int(row["nmode8"]), int(row["nmode9"])) != (1, 1):
            fail(f"group_meta.tsv:{line}: retained mode is not one")
        if (int(row["nsnap8"]), int(row["nsnap9"])) != (3, 3):
            fail(f"group_meta.tsv:{line}: snapshot count is not three")
        for state in (8, 9):
            if real(row, f"sigma1_{state}") <= 0.0:
                fail(f"group_meta.tsv:{line}: nonpositive leading singular value")


def scale89(rows: list[dict[str, int | float]]) -> tuple[float, float, float, float]:
    dot = norm8 = 0.0
    for row in rows:
        volume = real(row, "volume")
        phi8 = real(row, "phi8")
        phi9 = real(row, "phi9")
        dot += (volume * phi9) * phi8
        norm8 += volume * phi8 * phi8
    if dot <= 0.0 or norm8 <= 0.0:
        fail("nonpositive global normalization primitive")
    scale = dot / norm8
    e2 = 0.0
    for row in rows:
        e = real(row, "phi9") - scale * real(row, "phi8")
        e2 += real(row, "volume") * e * e
    if scale <= 0.0 or e2 <= 0.0:
        fail("invalid global x8/x9 residual")
    return scale, dot, norm8, e2


def energy_record(cells: list[dict[str, int | float]]) -> dict[str, int | float]:
    result: dict[str, int | float] = {
        "count": 0, "e2": 0.0,
        "parallel8_2": 0.0, "perp8_2": 0.0, "cross8": 0.0,
        "parallel9_2": 0.0, "perp9_2": 0.0, "cross9": 0.0,
    }
    for row in cells:
        volume = real(row, "volume")
        e = real(row, "e89")
        result["count"] = int(result["count"]) + 1
        result["e2"] = float(result["e2"]) + volume * e * e
        for state in (8, 9):
            parallel = real(row, f"parallel{state}")
            perpendicular = real(row, f"perp{state}")
            key_parallel = f"parallel{state}_2"
            key_perp = f"perp{state}_2"
            key_cross = f"cross{state}"
            result[key_parallel] = (
                float(result[key_parallel]) + volume * parallel * parallel
            )
            result[key_perp] = (
                float(result[key_perp]) + volume * perpendicular * perpendicular
            )
            result[key_cross] = (
                float(result[key_cross]) + volume * parallel * perpendicular
            )
    e2 = float(result["e2"])
    for state in (8, 9):
        parallel2 = float(result[f"parallel{state}_2"])
        perp2 = float(result[f"perp{state}_2"])
        if e2 == 0.0:
            result[f"parallel{state}_fraction"] = 0.0
            result[f"perp{state}_fraction"] = 0.0
        else:
            result[f"parallel{state}_fraction"] = parallel2 / e2
            result[f"perp{state}_fraction"] = perp2 / e2
    return result


def derive(
    rhs: list[dict[str, int | float]],
    basis: list[dict[str, int | float]],
    scale: float,
) -> tuple[
    list[dict[str, int | float]],
    list[dict[str, int | float]],
    list[dict[str, int | float]],
]:
    basis_map = {
        (int(row["group"]), int(row["region"])): row for row in basis
    }
    rhs_map = {
        (int(row["plane"]), int(row["group"]), int(row["region"])): row
        for row in rhs
    }
    cells: list[dict[str, int | float]] = []
    plane_groups: list[dict[str, int | float]] = []

    for plane in range(1, 4):
        for group in range(1, 371):
            block = [rhs_map[(plane, group, region)] for region in range(1, 9)]
            coefficients: dict[int, float] = {}
            norms: dict[int, float] = {}
            for state in (8, 9):
                numerator = denominator = 0.0
                for row in block:
                    region = int(row["region"])
                    base = basis_map[(group, region)]
                    volume = real(row, "volume")
                    b = real(base, f"b{state}")
                    e = real(row, "phi9") - scale * real(row, "phi8")
                    numerator += (volume * b) * e
                    denominator += (volume * b) * b
                if denominator <= 0.0:
                    fail(f"plane {plane} group {group}: zero basis norm")
                coefficients[state] = numerator / denominator
                norms[state] = denominator

            block_cells: list[dict[str, int | float]] = []
            for row in block:
                region = int(row["region"])
                base = basis_map[(group, region)]
                e = real(row, "phi9") - scale * real(row, "phi8")
                output: dict[str, int | float] = {
                    "plane": plane,
                    "group": group,
                    "region": region,
                    "volume": real(row, "volume"),
                    "phi8": real(row, "phi8"),
                    "phi9": real(row, "phi9"),
                    "e89": e,
                    "b8": real(base, "b8"),
                    "b9": real(base, "b9"),
                }
                for state in (8, 9):
                    parallel = coefficients[state] * real(base, f"b{state}")
                    output[f"parallel{state}"] = parallel
                    output[f"perp{state}"] = e - parallel
                block_cells.append(output)
                cells.append(output)
            plane_groups.append({
                "plane": plane,
                "group": group,
                "coefficient8": coefficients[8],
                "coefficient9": coefficients[9],
                "basis_norm8_2": norms[8],
                "basis_norm9_2": norms[9],
                **energy_record(block_cells),
            })

    subspace: list[dict[str, int | float]] = []
    for group in range(1, 371):
        norm8 = norm9 = cross = 0.0
        exact_norm8 = exact_norm9 = exact_cross = Fraction(0)
        for region in range(1, 9):
            row = basis_map[(group, region)]
            volume = real(row, "volume")
            b8 = real(row, "b8")
            b9 = real(row, "b9")
            norm8 += (volume * b8) * b8
            norm9 += (volume * b9) * b9
            cross += (volume * b8) * b9
            fv, fb8, fb9 = exact(volume), exact(b8), exact(b9)
            exact_norm8 += fv * fb8 * fb8
            exact_norm9 += fv * fb9 * fb9
            exact_cross += fv * fb8 * fb9
        if norm8 <= 0.0 or norm9 <= 0.0:
            fail(f"group {group}: zero basis norm")
        overlap2 = exact_cross * exact_cross / (exact_norm8 * exact_norm9)
        if overlap2 < 0 or overlap2 > 1:
            fail(f"group {group}: invalid exact subspace overlap")
        subspace.append({
            "group": group,
            "count": 8,
            "basis_norm8_2": norm8,
            "basis_norm9_2": norm9,
            "basis_cross89": cross,
            "overlap2": float(overlap2),
            "distance2": float(1 - overlap2),
        })
    return cells, plane_groups, subspace


def aggregate(
    cells: list[dict[str, int | float]], keys: tuple[str, ...]
) -> list[dict[str, int | float]]:
    order: list[tuple[int, ...]] = []
    grouped: dict[tuple[int, ...], list[dict[str, int | float]]] = {}
    for row in cells:
        key = tuple(int(row[name]) for name in keys)
        if key not in grouped:
            order.append(key)
            grouped[key] = []
        grouped[key].append(row)
    if order != sorted(order):
        fail(f"aggregate {keys}: keys are not canonical")
    return [
        {**dict(zip(keys, key)), **energy_record(grouped[key])}
        for key in order
    ]


def encode(header: tuple[str, ...], rows: list[dict[str, int | float]]) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields: list[str] = []
        for name in header:
            value = row[name]
            fields.append(str(value) if isinstance(value, int) else f"{value:.17e}")
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def write_new(path: Path, payload: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(payload)


def main() -> None:
    if len(sys.argv) != 5:
        fail("four arguments expected: RHS_CELLS RAW_BASIS GROUP_META OUTDIR")
    rhs_path, basis_path, meta_path, outdir = map(Path, sys.argv[1:])
    if outdir.is_symlink() or not outdir.is_dir():
        fail("OUTDIR is not a regular directory")
    if any((outdir / name).exists() for name in OUTPUTS):
        fail("an output table already exists")

    rhs = read_table(rhs_path, RHS_HEADER, "RHS cells.tsv")
    basis = read_table(basis_path, BASIS_HEADER, "raw_basis.tsv")
    meta = read_table(meta_path, META_HEADER, "group_meta.tsv")
    validate_inputs(rhs, basis, meta)
    scale, dot, norm8, anchor_e2 = scale89(rhs)
    cells, plane_groups, subspace = derive(rhs, basis, scale)
    planes = aggregate(cells, ("plane",))
    groups = aggregate(cells, ("group",))
    global_rows = [{
        "c89": scale,
        "dot89": dot,
        "norm8_2": norm8,
        **energy_record(cells),
    }]
    if float(global_rows[0]["e2"]) != anchor_e2:
        fail("global cell-order e2 does not reproduce its normalization anchor")
    tables = {
        "cells.tsv": encode(CELL_HEADER, cells),
        "plane_group.tsv": encode(PLANE_GROUP_HEADER, plane_groups),
        "plane.tsv": encode(PLANE_HEADER, planes),
        "group.tsv": encode(GROUP_HEADER, groups),
        "global.tsv": encode(GLOBAL_HEADER, global_rows),
        "subspace.tsv": encode(SUBSPACE_HEADER, subspace),
    }
    for name in OUTPUTS:
        write_new(outdir / name, tables[name])
    print(
        "RAWRANK1 REDUCE COMPLETE "
        f"cells={len(cells)} plane_group={len(plane_groups)} "
        f"plane={len(planes)} group={len(groups)} "
        f"c89={scale:.17e} e2={anchor_e2:.17e}"
    )


if __name__ == "__main__":
    main()
