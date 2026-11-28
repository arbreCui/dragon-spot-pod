#!/usr/bin/env python3
"""Independently audit the frozen dual rank-one SPOD projections."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
EXPECTED_C89 = float("9.99999073889533130e-01")
EXPECTED_E2 = float("9.11304043292239820e-13")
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
HEADERS = {
    "cells.tsv": CELL_HEADER,
    "plane_group.tsv": (
        "plane", "group", "coefficient8", "coefficient9",
        "basis_norm8_2", "basis_norm9_2", *ENERGY_HEADER,
    ),
    "plane.tsv": ("plane", *ENERGY_HEADER),
    "group.tsv": ("group", *ENERGY_HEADER),
    "global.tsv": ("c89", "dot89", "norm8_2", *ENERGY_HEADER),
    "subspace.tsv": (
        "group", "count", "basis_norm8_2", "basis_norm9_2",
        "basis_cross89", "overlap2", "distance2",
    ),
}
READER_TABLES = ("raw_basis.tsv", "group_meta.tsv")
OUTPUT_TABLES = tuple(HEADERS)
ALL_TABLES = (*READER_TABLES, *OUTPUT_TABLES)
INTEGER_FIELDS = {
    "plane", "group", "region", "material", "count",
    "nmode8", "nmode9", "nsnap8", "nsnap9",
}


def number(text: str) -> float:
    if not re.fullmatch(NUMBER, text.strip()):
        raise AssertionError(f"invalid floating field {text!r}")
    value = float(text.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"non-finite floating field {text!r}")
    return value


def integer(text: str) -> int:
    if not re.fullmatch(r"[-+]?\d+", text.strip()):
        raise AssertionError(f"invalid integer field {text!r}")
    return int(text)


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_table(
    path: Path, header: tuple[str, ...]
) -> list[dict[str, int | float]]:
    require_regular(path, path.name)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{path.name}: noncanonical line endings")
    table = list(csv.reader(
        raw.decode("utf-8", errors="strict").splitlines(),
        delimiter="\t", strict=True,
    ))
    if not table or tuple(table[0]) != header:
        raise AssertionError(f"{path.name}: header differs from locked schema")
    result: list[dict[str, int | float]] = []
    for line, fields in enumerate(table[1:], 2):
        if len(fields) != len(header):
            raise AssertionError(f"{path.name}:{line}: wrong field count")
        row: dict[str, int | float] = {}
        for name, field in zip(header, fields):
            value: int | float
            value = integer(field) if name in INTEGER_FIELDS else number(field)
            row[name] = value
        result.append(row)
    return result


def real(row: dict[str, int | float], name: str) -> float:
    value = row[name]
    if isinstance(value, int):
        raise AssertionError(f"{name} unexpectedly has integer type")
    return value


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def executable_source(source: str) -> str:
    return "\n".join(line.split("!", 1)[0] for line in source.splitlines())


def reader_source_contract(path: Path) -> None:
    require_regular(path, "rank-one reader source")
    source = path.read_text(encoding="utf-8", errors="strict")
    executable = executable_source(source)
    one(
        r"^\s*program\s+raw_xsm_rank1\s*$", executable,
        "raw rank-one program", re.IGNORECASE | re.MULTILINE,
    )
    uses = [
        " ".join(line.strip().lower().split())
        for line in executable.splitlines()
        if line.lstrip().lower().startswith("use")
    ]
    if not uses or uses[0] != "use ganlib":
        raise AssertionError("reader does not use Ganlib directly")
    if any(
        not (entry == "use ganlib" or entry.startswith("use, intrinsic ::"))
        for entry in uses
    ):
        raise AssertionError(f"reader has an unexpected module dependency: {uses}")
    for mutation in (
        "LCMPUT", "LCMPDL", "LCMPPD", "LCMPPL", "LCMPTC", "LCMPLC",
        "LCMEQU", "LCMDEL", "LCMEXP", "REDPUT",
    ):
        if re.search(rf"\b{mutation}\s*\(", executable, re.IGNORECASE):
            raise AssertionError(f"reader contains forbidden LCM mutation {mutation}")
    calls = re.findall(r"\bcall\s+LCMOP\b", executable, re.IGNORECASE)
    readonly = re.findall(
        r"\bcall\s+LCMOP\s*\(.{0,300}?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        executable, re.IGNORECASE | re.DOTALL,
    )
    if len(calls) != 1 or len(readonly) != 1:
        raise AssertionError("reader must have one reusable read-only LCMOP call site")
    closes = re.findall(
        r"\bcall\s+LCMCL\s*\(.{0,120}?,\s*1\s*\)",
        executable, re.IGNORECASE | re.DOTALL,
    )
    if len(closes) != 1:
        raise AssertionError("reader must keep each system at its LCMCL call site")
    if re.search(
        r"^\s*(?:call\s+)?(?:flu|asm|spoleak|spoproj|spoconv|spofsrc|spot)\b",
        executable, re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError("reader calls a transport or SPOT implementation")
    for token in ("raw_basis.tsv", "group_meta.tsv", "POD-BASIS", "POD-NMODE"):
        if token not in source:
            raise AssertionError(f"reader source lacks required token {token}")


def reader_binary_contract(path: Path) -> None:
    require_regular(path, "rank-one reader executable")
    if not path.stat().st_mode & 0o111:
        raise AssertionError("rank-one reader is not executable")
    result = subprocess.run(
        ["nm", str(path)], capture_output=True, text=True, check=True, timeout=30,
    )
    if not re.search(r"lcmop", result.stdout, re.IGNORECASE):
        raise AssertionError("reader binary has no Ganlib LCMOP symbol")
    if re.search(
        r"spoleak|spoproj|spoconv|spofsrc|spotreffs|spot_leakage|\bdragon\b",
        result.stdout, re.IGNORECASE,
    ):
        raise AssertionError("reader binary contains a forbidden SPOT symbol")


def reducer_source_contract(path: Path) -> None:
    require_regular(path, "rank-one reducer")
    source = path.read_text(encoding="utf-8", errors="strict")
    if "Fraction.from_float" not in source:
        raise AssertionError("reducer lacks exact binary-rational conversion")
    for token in (*OUTPUT_TABLES, "c89", "basis_norm8_2", "basis_norm9_2"):
        if token not in source:
            raise AssertionError(f"reducer source lacks required token {token}")
    executable = executable_source(source)
    if re.search(r"\b(?:requests|urllib|socket|subprocess)\b", executable):
        raise AssertionError("reducer contains an external execution dependency")
def parse_reader_log(raw: bytes, label: str) -> None:
    text = raw.decode("utf-8", errors="strict")
    records = [line for line in text.splitlines() if line]
    if len(records) != 3 or any(not line.startswith("RAWRANK1 ") for line in records):
        raise AssertionError(f"{label}: reader stdout must contain exactly three records")
    dims = tuple(int(value) for value in one(
        r"^RAWRANK1 DIMS\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$",
        text, f"{label} dimensions", re.MULTILINE,
    ).groups())
    if dims != (370, 8, 2960, 370):
        raise AssertionError(f"{label}: unexpected reader dimensions {dims}")
    ranks = tuple(int(value) for value in one(
        r"^RAWRANK1 NMODE/NSNAP\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$",
        text, f"{label} rank metadata", re.MULTILINE,
    ).groups())
    if ranks != (1, 3, 1, 3):
        raise AssertionError(f"{label}: unexpected rank metadata {ranks}")
    if records[-1] != "RAWRANK1 COMPLETE":
        raise AssertionError(f"{label}: missing reader completion record")


def parse_reducer_log(raw: bytes, label: str) -> tuple[float, float]:
    text = raw.decode("utf-8", errors="strict")
    match = one(
        rf"^RAWRANK1 REDUCE COMPLETE cells=8880 plane_group=1110 "
        rf"plane=3 group=370 c89=({NUMBER}) e2=({NUMBER})\s*$",
        text, f"{label} reducer completion", re.MULTILINE,
    )
    if len([line for line in text.splitlines() if line]) != 1:
        raise AssertionError(f"{label}: reducer stdout must contain one record")
    scale, e2 = (number(value) for value in match.groups())
    if scale != EXPECTED_C89 or e2 != EXPECTED_E2:
        raise AssertionError(f"{label}: reducer anchors changed: {scale}, {e2}")
    return scale, e2


def validate_directory(
    path: Path, label: str, reduced: bool, *, archived_systems: bool = False
) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory")
    expected = set(ALL_TABLES if reduced else READER_TABLES)
    if archived_systems:
        expected.update(("basis8_system.xsm", "basis9_system.xsm"))
    names = {entry.name for entry in path.iterdir()}
    if names != expected:
        raise AssertionError(f"{label}: table census differs: {sorted(names)}")
    for name in expected:
        require_regular(path / name, f"{label}/{name}")


def compare(left: Path, right: Path, label: str) -> None:
    if left.read_bytes() != right.read_bytes():
        raise AssertionError(f"byte mismatch: {label}")


def run_live(
    verifier: Path,
    reducer: Path,
    rhs_cells: Path,
    sys8: Path,
    sys9: Path,
    output: Path,
) -> tuple[bytes, bytes]:
    if sys8.resolve().parent != sys9.resolve().parent:
        raise AssertionError("each live SYS8/SYS9 pair must share one directory")
    output.mkdir()
    reader = subprocess.run(
        [str(verifier.resolve()), sys8.name, sys9.name, str(output)],
        cwd=sys8.resolve().parent, capture_output=True, timeout=300,
    )
    if reader.returncode != 0:
        raise AssertionError(
            f"live reader failed ({reader.returncode}): "
            f"{reader.stderr.decode(errors='replace')}"
        )
    if reader.stderr:
        raise AssertionError("live reader wrote to stderr")
    validate_directory(output, "live reader output", reduced=False)
    reduced = subprocess.run(
        [
            sys.executable, str(reducer.resolve()), str(rhs_cells.resolve()),
            str(output / "raw_basis.tsv"), str(output / "group_meta.tsv"),
            str(output),
        ],
        capture_output=True, timeout=300,
    )
    if reduced.returncode != 0:
        raise AssertionError(
            f"live reducer failed ({reduced.returncode}): "
            f"{reduced.stderr.decode(errors='replace')}"
        )
    if reduced.stderr:
        raise AssertionError("live reducer wrote to stderr")
    validate_directory(output, "live reduced output", reduced=True)
    return reader.stdout, reduced.stdout


def replay_contract(args: argparse.Namespace) -> None:
    validate_directory(
        args.run_a, "archived run A", reduced=True, archived_systems=True
    )
    validate_directory(
        args.run_b, "archived run B", reduced=True, archived_systems=True
    )
    for path, label in (
        (args.reader_log_a, "reader log A"),
        (args.reader_log_b, "reader log B"),
        (args.reduce_log_a, "reducer log A"),
        (args.reduce_log_b, "reducer log B"),
    ):
        require_regular(path, label)
    compare(args.sys8_a, args.sys8_b, "independent SYS8 A/B")
    compare(args.sys9_a, args.sys9_b, "independent SYS9 A/B")
    compare(args.reader_log_a, args.reader_log_b, "archived reader stdout A/B")
    compare(args.reduce_log_a, args.reduce_log_b, "archived reducer stdout A/B")
    for name in ALL_TABLES:
        compare(args.run_a / name, args.run_b / name, f"archived {name} A/B")

    parse_reader_log(args.reader_log_a.read_bytes(), "archived run A")
    parse_reducer_log(args.reduce_log_a.read_bytes(), "archived run A")
    protected = (args.rhs_cells, args.sys8_a, args.sys9_a, args.sys8_b, args.sys9_b)
    before = tuple(sha256(path) for path in protected)
    with tempfile.TemporaryDirectory(prefix="spot-raw-rank1-") as temporary:
        root = Path(temporary)
        reader_a, reducer_a = run_live(
            args.verifier, args.reducer, args.rhs_cells,
            args.sys8_a, args.sys9_a, root / "a",
        )
        reader_b, reducer_b = run_live(
            args.verifier, args.reducer, args.rhs_cells,
            args.sys8_b, args.sys9_b, root / "b",
        )
        if reader_a != reader_b or reader_a != args.reader_log_a.read_bytes():
            raise AssertionError("the four reader stdout streams differ bytewise")
        if reducer_a != reducer_b or reducer_a != args.reduce_log_a.read_bytes():
            raise AssertionError("the four reducer stdout streams differ bytewise")
        for name in ALL_TABLES:
            compare(root / "a" / name, root / "b" / name, f"live {name} A/B")
            compare(root / "a" / name, args.run_a / name, f"live/archive {name}")
    after = tuple(sha256(path) for path in protected)
    if before != after:
        raise AssertionError("a frozen input changed during read-only replay")


def validate_primitives(
    rhs: list[dict[str, int | float]],
    basis: list[dict[str, int | float]],
    meta: list[dict[str, int | float]],
) -> None:
    cells = [
        (plane, group, region)
        for plane in range(1, 4)
        for group in range(1, 371)
        for region in range(1, 9)
    ]
    if [
        (int(row["plane"]), int(row["group"]), int(row["region"]))
        for row in rhs
    ] != cells:
        raise AssertionError("RHS cells do not form the canonical 3 x 370 x 8 grid")
    basis_keys = [
        (group, region) for group in range(1, 371) for region in range(1, 9)
    ]
    if [(int(row["group"]), int(row["region"])) for row in basis] != basis_keys:
        raise AssertionError("basis rows do not form the canonical 370 x 8 grid")
    if [int(row["group"]) for row in meta] != list(range(1, 371)):
        raise AssertionError("group metadata are not canonical")
    basis_map = {
        (int(row["group"]), int(row["region"])): row for row in basis
    }
    volume_ref: dict[int, float] = {}
    for row in basis:
        region = int(row["region"])
        volume = real(row, "volume")
        if volume <= 0.0:
            raise AssertionError("basis contains a nonpositive volume")
        if volume_ref.setdefault(region, volume) != volume:
            raise AssertionError("basis volume changes across groups")
    for row in rhs:
        key = (int(row["group"]), int(row["region"]))
        if int(row["material"]) <= 0:
            raise AssertionError("RHS contains an inactive cell")
        if real(row, "volume") != real(basis_map[key], "volume"):
            raise AssertionError("RHS/basis volumes differ")
        if real(row, "phi8") <= 0.0 or real(row, "phi9") <= 0.0:
            raise AssertionError("RHS contains nonpositive flux")
    for row in meta:
        if (int(row["nmode8"]), int(row["nmode9"])) != (1, 1):
            raise AssertionError("metadata do not retain rank one")
        if (int(row["nsnap8"]), int(row["nsnap9"])) != (3, 3):
            raise AssertionError("metadata do not contain three snapshots")
        if real(row, "sigma1_8") <= 0.0 or real(row, "sigma1_9") <= 0.0:
            raise AssertionError("metadata contain a nonpositive leading singular value")


def normalization(
    rhs: list[dict[str, int | float]],
) -> tuple[float, float, float, float]:
    dot = norm8 = 0.0
    for row in rhs:
        volume = real(row, "volume")
        phi8 = real(row, "phi8")
        phi9 = real(row, "phi9")
        dot += (volume * phi9) * phi8
        norm8 += volume * phi8 * phi8
    if dot <= 0.0 or norm8 <= 0.0:
        raise AssertionError("nonpositive normalization primitive")
    scale = dot / norm8
    e2 = 0.0
    for row in rhs:
        e = real(row, "phi9") - scale * real(row, "phi8")
        e2 += real(row, "volume") * e * e
    if scale != EXPECTED_C89 or e2 != EXPECTED_E2:
        raise AssertionError(
            f"frozen c89/e2 anchors changed: {scale:.17e}/{e2:.17e}"
        )
    return scale, dot, norm8, e2


def energy(cells: list[dict[str, int | float]]) -> dict[str, int | float]:
    record: dict[str, int | float] = {
        "count": 0, "e2": 0.0,
        "parallel8_2": 0.0, "perp8_2": 0.0, "cross8": 0.0,
        "parallel9_2": 0.0, "perp9_2": 0.0, "cross9": 0.0,
    }
    for row in cells:
        volume = real(row, "volume")
        e = real(row, "e89")
        record["count"] = int(record["count"]) + 1
        record["e2"] = float(record["e2"]) + volume * e * e
        for state in (8, 9):
            parallel = real(row, f"parallel{state}")
            perp = real(row, f"perp{state}")
            pkey, okey, ckey = (
                f"parallel{state}_2", f"perp{state}_2", f"cross{state}"
            )
            record[pkey] = float(record[pkey]) + volume * parallel * parallel
            record[okey] = float(record[okey]) + volume * perp * perp
            record[ckey] = float(record[ckey]) + volume * parallel * perp
    e2 = float(record["e2"])
    for state in (8, 9):
        if e2 == 0.0:
            record[f"parallel{state}_fraction"] = 0.0
            record[f"perp{state}_fraction"] = 0.0
        else:
            record[f"parallel{state}_fraction"] = (
                float(record[f"parallel{state}_2"]) / e2
            )
            record[f"perp{state}_fraction"] = (
                float(record[f"perp{state}_2"]) / e2
            )
    return record


def independent_tables(
    rhs: list[dict[str, int | float]],
    basis: list[dict[str, int | float]],
    scale: float,
    dot: float,
    norm8: float,
) -> dict[str, bytes]:
    basis_map = {
        (int(row["group"]), int(row["region"])): row for row in basis
    }
    rhs_map = {
        (int(row["plane"]), int(row["group"]), int(row["region"])): row
        for row in rhs
    }
    cells: list[dict[str, int | float]] = []
    plane_group: list[dict[str, int | float]] = []
    for plane in range(1, 4):
        for group in range(1, 371):
            source = [rhs_map[(plane, group, region)] for region in range(1, 9)]
            coefficient: dict[int, float] = {}
            basis_norm: dict[int, float] = {}
            for state in (8, 9):
                numerator = denominator = 0.0
                for row in source:
                    region = int(row["region"])
                    b = real(basis_map[(group, region)], f"b{state}")
                    volume = real(row, "volume")
                    e = real(row, "phi9") - scale * real(row, "phi8")
                    numerator += (volume * b) * e
                    denominator += (volume * b) * b
                if denominator <= 0.0:
                    raise AssertionError("zero basis norm in independent projection")
                coefficient[state] = numerator / denominator
                basis_norm[state] = denominator
            block: list[dict[str, int | float]] = []
            for row in source:
                region = int(row["region"])
                e = real(row, "phi9") - scale * real(row, "phi8")
                item: dict[str, int | float] = {
                    "plane": plane, "group": group, "region": region,
                    "volume": real(row, "volume"),
                    "phi8": real(row, "phi8"), "phi9": real(row, "phi9"),
                    "e89": e,
                    "b8": real(basis_map[(group, region)], "b8"),
                    "b9": real(basis_map[(group, region)], "b9"),
                }
                for state in (8, 9):
                    parallel = coefficient[state] * real(item, f"b{state}")
                    item[f"parallel{state}"] = parallel
                    item[f"perp{state}"] = e - parallel
                block.append(item)
                cells.append(item)
            plane_group.append({
                "plane": plane, "group": group,
                "coefficient8": coefficient[8], "coefficient9": coefficient[9],
                "basis_norm8_2": basis_norm[8],
                "basis_norm9_2": basis_norm[9],
                **energy(block),
            })

    def grouped(keys: tuple[str, ...]) -> list[dict[str, int | float]]:
        order: list[tuple[int, ...]] = []
        buckets: dict[tuple[int, ...], list[dict[str, int | float]]] = {}
        for row in cells:
            key = tuple(int(row[name]) for name in keys)
            if key not in buckets:
                order.append(key)
                buckets[key] = []
            buckets[key].append(row)
        if order != sorted(order):
            raise AssertionError("independent aggregate order is not canonical")
        return [
            {**dict(zip(keys, key)), **energy(buckets[key])} for key in order
        ]

    subspace: list[dict[str, int | float]] = []
    for group in range(1, 371):
        norm_b8 = norm_b9 = cross = 0.0
        q8 = q9 = qcross = Fraction(0)
        for region in range(1, 9):
            row = basis_map[(group, region)]
            volume, b8, b9 = (
                real(row, "volume"), real(row, "b8"), real(row, "b9")
            )
            norm_b8 += (volume * b8) * b8
            norm_b9 += (volume * b9) * b9
            cross += (volume * b8) * b9
            fv = Fraction.from_float(volume)
            fb8 = Fraction.from_float(b8)
            fb9 = Fraction.from_float(b9)
            q8 += fv * fb8 * fb8
            q9 += fv * fb9 * fb9
            qcross += fv * fb8 * fb9
        overlap2 = qcross * qcross / (q8 * q9)
        if overlap2 < 0 or overlap2 > 1:
            raise AssertionError("exact subspace overlap is outside [0,1]")
        subspace.append({
            "group": group, "count": 8,
            "basis_norm8_2": norm_b8, "basis_norm9_2": norm_b9,
            "basis_cross89": cross, "overlap2": float(overlap2),
            "distance2": float(1 - overlap2),
        })
    tables = {
        "cells.tsv": cells,
        "plane_group.tsv": plane_group,
        "plane.tsv": grouped(("plane",)),
        "group.tsv": grouped(("group",)),
        "global.tsv": [{
            "c89": scale, "dot89": dot, "norm8_2": norm8, **energy(cells),
        }],
        "subspace.tsv": subspace,
    }
    expected = {
        "cells.tsv": 8880, "plane_group.tsv": 1110, "plane.tsv": 3,
        "group.tsv": 370, "global.tsv": 1, "subspace.tsv": 370,
    }
    if {name: len(rows) for name, rows in tables.items()} != expected:
        raise AssertionError("independent output row census failed")
    return {
        name: encode(HEADERS[name], rows) for name, rows in tables.items()
    }


def encode(header: tuple[str, ...], rows: list[dict[str, int | float]]) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields = [
            str(row[name]) if isinstance(row[name], int) else f"{row[name]:.17e}"
            for name in header
        ]
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def exact_projection_audit(
    rhs: list[dict[str, int | float]],
    basis: list[dict[str, int | float]],
    scale: float,
) -> tuple[dict[int, Fraction], Fraction, Fraction]:
    # The archived REAL32 primitives, the frozen binary64 c89, and each
    # actually rounded binary64 e89 are lifted to exact dyadic rationals.
    # Projection arithmetic after that lift is intentionally unrounded.  The
    # separately generated TSV tables retain their specified binary64 loop
    # arithmetic and are checked byte-for-byte above.
    basis_map = {
        (int(row["group"]), int(row["region"])): row for row in basis
    }
    rhs_map = {
        (int(row["plane"]), int(row["group"]), int(row["region"])): row
        for row in rhs
    }
    global_e2 = Fraction(0)
    global_parallel = {8: Fraction(0), 9: Fraction(0)}
    global_perp = {8: Fraction(0), 9: Fraction(0)}
    plane_energy = {
        (state, plane): [Fraction(0), Fraction(0), Fraction(0)]
        for state in (8, 9) for plane in range(1, 4)
    }
    group_energy = {
        (state, group): [Fraction(0), Fraction(0), Fraction(0)]
        for state in (8, 9) for group in range(1, 371)
    }
    overlap2_by_group: dict[int, Fraction] = {}

    for group in range(1, 371):
        qnorm: dict[int, Fraction] = {8: Fraction(0), 9: Fraction(0)}
        qcross = Fraction(0)
        for region in range(1, 9):
            base = basis_map[(group, region)]
            v = Fraction.from_float(real(base, "volume"))
            b8 = Fraction.from_float(real(base, "b8"))
            b9 = Fraction.from_float(real(base, "b9"))
            qnorm[8] += v * b8 * b8
            qnorm[9] += v * b9 * b9
            qcross += v * b8 * b9
        if qnorm[8] <= 0 or qnorm[9] <= 0:
            raise AssertionError("exact basis norm is nonpositive")
        overlap2 = qcross * qcross / (qnorm[8] * qnorm[9])
        if overlap2 < 0 or overlap2 > 1:
            raise AssertionError("exact Cauchy bound failed")
        overlap2_by_group[group] = overlap2

        for plane in range(1, 4):
            vectors: dict[int, list[tuple[Fraction, Fraction, Fraction]]] = {
                8: [], 9: [],
            }
            for region in range(1, 9):
                row = rhs_map[(plane, group, region)]
                base = basis_map[(group, region)]
                volume = Fraction.from_float(real(row, "volume"))
                e_float = real(row, "phi9") - scale * real(row, "phi8")
                e = Fraction.from_float(e_float)
                for state in (8, 9):
                    b = Fraction.from_float(real(base, f"b{state}"))
                    vectors[state].append((volume, b, e))
            block_e2: Fraction | None = None
            for state in (8, 9):
                denominator = sum((v * b * b for v, b, _ in vectors[state]), Fraction(0))
                numerator = sum((v * b * e for v, b, e in vectors[state]), Fraction(0))
                if denominator <= 0:
                    raise AssertionError("exact projection denominator is nonpositive")
                coefficient = numerator / denominator
                e2 = parallel2 = perp2 = cross = orthogonal = Fraction(0)
                for volume, b, e in vectors[state]:
                    parallel = coefficient * b
                    perpendicular = e - parallel
                    if parallel + perpendicular != e:
                        raise AssertionError("exact cell decomposition failed")
                    e2 += volume * e * e
                    parallel2 += volume * parallel * parallel
                    perp2 += volume * perpendicular * perpendicular
                    cross += volume * parallel * perpendicular
                    orthogonal += volume * b * perpendicular
                if orthogonal != 0 or cross != 0:
                    raise AssertionError("exact W-orthogonality failed")
                if e2 != parallel2 + perp2 or e2 != parallel2 + perp2 + 2 * cross:
                    raise AssertionError("exact Pythagorean identity failed")
                if block_e2 is None:
                    block_e2 = e2
                elif block_e2 != e2:
                    raise AssertionError("B8/B9 use different exact residual norms")
                global_parallel[state] += parallel2
                global_perp[state] += perp2
                for bucket in (
                    plane_energy[(state, plane)], group_energy[(state, group)]
                ):
                    bucket[0] += e2
                    bucket[1] += parallel2
                    bucket[2] += perp2
            if block_e2 is None:
                raise AssertionError("empty exact plane-group block")
            global_e2 += block_e2

    for buckets in (plane_energy, group_energy):
        for e2, parallel2, perp2 in buckets.values():
            if e2 != parallel2 + perp2:
                raise AssertionError("exact aggregate Pythagorean identity failed")
    for state in (8, 9):
        if global_e2 != global_parallel[state] + global_perp[state]:
            raise AssertionError("exact global Pythagorean identity failed")
    if global_e2 <= 0:
        raise AssertionError("exact global residual norm is nonpositive")
    return (
        overlap2_by_group,
        global_perp[8] / global_e2,
        global_perp[9] / global_e2,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit the frozen x8/x9 dual rank-one trial spaces."
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--reducer", type=Path, required=True)
    parser.add_argument("--rhs-cells", type=Path, required=True)
    parser.add_argument("--sys8-a", type=Path, required=True)
    parser.add_argument("--sys9-a", type=Path, required=True)
    parser.add_argument("--sys8-b", type=Path, required=True)
    parser.add_argument("--sys9-b", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    parser.add_argument("--reader-log-a", type=Path, required=True)
    parser.add_argument("--reader-log-b", type=Path, required=True)
    parser.add_argument("--reduce-log-a", type=Path, required=True)
    parser.add_argument("--reduce-log-b", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    reader_source_contract(args.source)
    reader_binary_contract(args.verifier)
    reducer_source_contract(args.reducer)
    for path, label in (
        (args.rhs_cells, "frozen RHS cells"),
        (args.sys8_a, "SYS8 A"), (args.sys9_a, "SYS9 A"),
        (args.sys8_b, "SYS8 B"), (args.sys9_b, "SYS9 B"),
    ):
        require_regular(path, label)
    replay_contract(args)

    rhs = read_table(args.rhs_cells, RHS_HEADER)
    basis = read_table(args.run_a / "raw_basis.tsv", BASIS_HEADER)
    meta = read_table(args.run_a / "group_meta.tsv", META_HEADER)
    validate_primitives(rhs, basis, meta)
    scale, dot, norm8, e2 = normalization(rhs)
    generated = independent_tables(rhs, basis, scale, dot, norm8)
    for name, payload in generated.items():
        if (args.run_a / name).read_bytes() != payload:
            raise AssertionError(f"{name} is not independently reconstructible")
        if (args.run_b / name).read_bytes() != payload:
            raise AssertionError(f"run B {name} differs from independent reconstruction")

    overlaps, fraction8, fraction9 = exact_projection_audit(rhs, basis, scale)
    overlap_min = min(overlaps.values())
    overlap_max = max(overlaps.values())
    print(
        "LEVEL5 RAW-XSM RANK1 PASS: two archived and two live reader/reducer "
        "executions are byte-identical; independent reconstruction closes "
        "8880 cells, 1110 plane-group blocks, 3 planes and 370 groups. "
        "Exact binary-rational projection proves cell decomposition, "
        "W-orthogonality and Pythagorean closure for both frozen bases. "
        f"c89={scale:.17e}; e89^2={e2:.17e}; "
        f"B8/B9 off-space energy fractions={float(fraction8):.17e}/"
        f"{float(fraction9):.17e}; per-group overlap^2 min/max="
        f"{float(overlap_min):.17e}/{float(overlap_max):.17e}. "
        "These values describe frozen trial-space geometry only; they add no "
        "transport solve, x10 step, empirical coefficient, rank-sufficiency, "
        "cause-and-effect, accuracy, or convergence conclusion."
    )


if __name__ == "__main__":
    main()
