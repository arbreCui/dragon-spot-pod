#!/usr/bin/env python3
"""Audit the read-only x7/x8/x9 signed-feedback decomposition."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Iterable


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
TABLE_NAMES = ("cells.tsv", "plane_group.tsv", "plane_region.tsv", "group.tsv")
CELL_HEADER = (
    "plane", "group", "region", "material", "volume",
    "phi7", "phi8", "phi9", "leak7", "leak8", "leak9",
    "e78", "e89", "q8", "q9", "rebound", "dl78", "dl89",
    "lag_product", "lag_dl2", "lag_e2", "same_energy",
    "opposite_energy", "zero_energy",
)
VALUE_HEADER = (
    "count", "q8", "q9", "rebound", "lag_product", "lag_dl2",
    "lag_e2", "same_energy", "opposite_energy", "zero_energy",
)
AGGREGATE_HEADERS = {
    "plane_group.tsv": ("plane", "group", *VALUE_HEADER),
    "plane_region.tsv": ("plane", "region", "material", *VALUE_HEADER),
    "group.tsv": ("group", *VALUE_HEADER),
}
INTEGER_FIELDS = {"plane", "group", "region", "material", "count"}
SUM_FIELDS = VALUE_HEADER[1:]
EXPECTED_STATE_SHA256 = {
    7: "3826c951231efaa3b01d1e44a2fc9229e52b4034a7b92e4426102bb8f4c53fb8",
    8: "269723248e7d87f4134341b499064d5634b86259b0b1d34f60e1d3bda319d14c",
    9: "e0445048375a1474d541718589cdff2aca743c86334698ab8ebead86cb4fdd12",
}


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


def as_float(value: str) -> float:
    if not re.fullmatch(NUMBER, value.strip()):
        raise AssertionError(f"invalid floating field: {value!r}")
    result = float(value.replace("D", "E").replace("d", "e"))
    if not math.isfinite(result):
        raise AssertionError(f"non-finite floating field: {value!r}")
    return result


def as_int(value: str) -> int:
    if not re.fullmatch(r"[-+]?\d+", value.strip()):
        raise AssertionError(f"invalid integer field: {value!r}")
    return int(value)


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def assert_close(
    actual: float,
    expected: float,
    label: str,
    *,
    rel_tol: float = 2.0e-12,
    abs_tol: float = 1.0e-30,
) -> None:
    if not math.isfinite(actual) or not math.isfinite(expected) or not math.isclose(
        actual, expected, rel_tol=rel_tol, abs_tol=abs_tol
    ):
        raise AssertionError(f"{label}: {actual:.17e} != {expected:.17e}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")


def executable_source(source: str) -> str:
    return "\n".join(
        line.split("!", 1)[0] for line in source.splitlines()
    )


def static_source_contract(path: Path) -> None:
    source = path.read_text(encoding="utf-8", errors="strict")
    executable = executable_source(source)
    one(
        r"^\s*program\s+raw_xsm_feedback\s*$",
        executable,
        "raw-XSM feedback program",
        re.IGNORECASE | re.MULTILINE,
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
        raise AssertionError(f"unexpected reader module dependency: {uses}")

    for mutation in ("LCMPUT", "LCMPDL", "LCMEQU", "LCMSIX", "REDPUT"):
        if re.search(rf"\b{mutation}\s*\(", executable, re.IGNORECASE):
            raise AssertionError(f"reader contains forbidden mutation {mutation}")
    if re.search(
        r"^\s*(?:call\s+)?(?:spole1|spoleqa|spoleak|spoconv|spoproj|"
        r"spofsrc|spofchk|spotreffs|flu|asm|dragon)\b",
        executable,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError("reader calls a SPOT/Dragon transport routine")

    lcmop_calls = re.findall(r"\bcall\s+LCMOP\b", executable, re.IGNORECASE)
    readonly_opens = re.findall(
        r"\bcall\s+LCMOP\s*\(.{0,400}?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        executable,
        re.IGNORECASE | re.DOTALL,
    )
    if len(lcmop_calls) != 1 or len(readonly_opens) != 1:
        raise AssertionError("reader must contain one encapsulated read-only LCMOP")
    loads = re.findall(
        r"^\s*call\s+load_completed\s*\(",
        executable,
        re.IGNORECASE | re.MULTILINE,
    )
    if len(loads) != 3:
        raise AssertionError("reader must load exactly x7, x8 and x9")
    closes = re.findall(
        r"\bcall\s+LCMCL\s*\(.{0,160}?,\s*1\s*\)",
        executable,
        re.IGNORECASE | re.DOTALL,
    )
    if len(closes) != 3:
        raise AssertionError("reader must close exactly three XSM roots read-only")

    forbidden_controls = (
        r"\bALPHA\b", r"\bOMEGA\b", r"\bDAMP\w*\b",
        r"\bRELAX\w*\b", r"\bEMPIR\w*\b", r"\bFITT?\w*\b",
        r"\bCALIBRAT\w*\b", r"\bTUN(?:E|ED|ING)\b",
        r"\bCAUS(?:E|AL|ATION|ALITY)\w*\b",
    )
    if any(re.search(pattern, executable, re.IGNORECASE) for pattern in forbidden_controls):
        raise AssertionError("reader contains a relaxation, fitted, empirical or causal control")


def binary_contract(path: Path) -> None:
    require_regular(path, "reader executable")
    if not path.stat().st_mode & 0o111:
        raise AssertionError("reader is not executable")
    result = subprocess.run(
        ["nm", str(path)], capture_output=True, text=True, check=True, timeout=30
    )
    if not re.search(r"lcmop", result.stdout, re.IGNORECASE):
        raise AssertionError("reader binary has no Ganlib LCMOP symbol")
    if re.search(
        r"spole1|spoleqa|spoleak|spoconv|spoproj|spofsrc|spofchk|"
        r"spotreffs|spot_leakage|\bdragon\b",
        result.stdout,
        re.IGNORECASE,
    ):
        raise AssertionError("reader binary contains a forbidden SPOT/Dragon symbol")


def parse_pair(values: tuple[str, ...], label: str) -> Pair:
    if len(values) != 10:
        raise AssertionError(f"{label}: expected ten values")
    pair = Pair(*(as_float(value) for value in values))
    if (
        pair.rrho < 0.0 or pair.rleak < 0.0 or pair.rphi < 0.0
        or pair.scale <= 0.0 or pair.dot <= 0.0 or pair.nc2 <= 0.0
        or pair.np2 <= 0.0 or pair.res2 < 0.0
        or pair.leak_delta < 0.0 or pair.leak_scale < 0.0
    ):
        raise AssertionError(f"{label}: invalid residual primitive: {pair}")
    assert_close(pair.scale, pair.dot / pair.np2, f"{label} scale")
    assert_close(pair.rphi, math.sqrt(pair.res2 / pair.nc2), f"{label} Rphi")
    expected_leak = 0.0 if pair.leak_scale == 0.0 else pair.leak_delta / pair.leak_scale
    assert_close(pair.rleak, expected_leak, f"{label} Rleak")
    return pair


def parse_summary(text: str, label: str) -> Summary:
    records = [line for line in text.splitlines() if line.strip()]
    if len(records) != 7 or any(not line.startswith("RAWFEEDBACK ") for line in records):
        raise AssertionError(f"{label}: expected exactly seven RAWFEEDBACK records")
    if records[-1] != "RAWFEEDBACK COMPLETE":
        raise AssertionError(f"{label}: missing terminal completion record")
    dims = tuple(
        int(value)
        for value in one(
            r"^RAWFEEDBACK DIMS\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$",
            text,
            f"{label} dimensions",
            re.MULTILINE,
        ).groups()
    )
    if dims != (3, 370, 8, 8880):
        raise AssertionError(f"{label}: unexpected dimensions {dims}")
    k = tuple(
        as_float(value)
        for value in one(
            rf"^RAWFEEDBACK K\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            f"{label} eigenvalues",
            re.MULTILINE,
        ).groups()
    )
    if any(value <= 0.0 for value in k):
        raise AssertionError(f"{label}: nonpositive eigenvalue")
    pairs = {}
    for name in ("PAIR78", "PAIR89"):
        match = one(
            rf"^RAWFEEDBACK {name}" + rf"\s+({NUMBER})" * 10 + r"\s*$",
            text,
            f"{label} {name}",
            re.MULTILINE,
        )
        pairs[name] = parse_pair(match.groups(), f"{label} {name}")
    rebound = tuple(
        as_float(value)
        for value in one(
            r"^RAWFEEDBACK REBOUND" + rf"\s+({NUMBER})" * 5 + r"\s*$",
            text,
            f"{label} rebound",
            re.MULTILINE,
        ).groups()
    )
    lag = tuple(
        as_float(value)
        for value in one(
            r"^RAWFEEDBACK LAG78-89" + rf"\s+({NUMBER})" * 7 + r"\s*$",
            text,
            f"{label} lag association",
            re.MULTILINE,
        ).groups()
    )
    r8sq, r9sq, delta, dplus, dminus = rebound
    if r8sq < 0.0 or r9sq < 0.0 or dplus < 0.0 or dminus > 0.0:
        raise AssertionError(f"{label}: invalid signed rebound summary")
    assert_close(delta, r9sq - r8sq, f"{label} rebound delta")
    assert_close(delta, dplus + dminus, f"{label} signed rebound closure")
    dot, dl2, e2, cosine, same, opposite, zero = lag
    if dl2 < 0.0 or e2 < 0.0 or min(same, opposite, zero) < 0.0:
        raise AssertionError(f"{label}: invalid lag-energy summary")
    expected_cosine = 0.0 if dl2 == 0.0 or e2 == 0.0 else dot / math.sqrt(dl2 * e2)
    assert_close(cosine, expected_cosine, f"{label} lag cosine")
    if abs(cosine) > 1.0 + 2.0e-12:
        raise AssertionError(f"{label}: lag cosine lies outside [-1,1]")
    return Summary(dims, k, pairs["PAIR78"], pairs["PAIR89"], rebound, lag)


def read_tsv(path: Path, header: tuple[str, ...]) -> list[dict[str, int | float]]:
    require_regular(path, path.name)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{path.name}: noncanonical line endings")
    text = raw.decode("utf-8", errors="strict")
    reader = csv.reader(text.splitlines(), delimiter="\t", strict=True)
    rows = list(reader)
    if not rows or tuple(rows[0]) != header:
        raise AssertionError(f"{path.name}: header differs from locked schema")
    parsed: list[dict[str, int | float]] = []
    for line_number, fields in enumerate(rows[1:], 2):
        if len(fields) != len(header):
            raise AssertionError(f"{path.name}:{line_number}: wrong field count")
        row: dict[str, int | float] = {}
        for name, value in zip(header, fields):
            row[name] = as_int(value) if name in INTEGER_FIELDS else as_float(value)
        parsed.append(row)
    return parsed


def compare_bytes(left: Path, right: Path, label: str) -> None:
    if left.read_bytes() != right.read_bytes():
        raise AssertionError(f"byte mismatch: {label}")


def validate_output_dir(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory")
    entries = list(path.iterdir())
    if {entry.name for entry in entries} != set(TABLE_NAMES):
        raise AssertionError(f"{label}: output file census differs from locked schema")
    for entry in entries:
        require_regular(entry, f"{label}/{entry.name}")


def run_live(
    verifier: Path,
    states: tuple[Path, Path, Path],
    output: Path,
) -> bytes:
    output.mkdir()
    result = subprocess.run(
        [str(verifier.resolve()), *(path.name for path in states), str(output)],
        cwd=states[0].parent,
        capture_output=True,
        timeout=600,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"live reader failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError("live reader wrote to stderr")
    validate_output_dir(output, "live replay")
    return result.stdout


def live_double_replay(
    verifier: Path,
    states: tuple[Path, Path, Path],
    run_a: Path,
    run_b: Path,
    log_a: Path,
    log_b: Path,
) -> None:
    if len({path.resolve().parent for path in states}) != 1:
        raise AssertionError("the three frozen XSM states must share one local directory")
    validate_output_dir(run_a, "archived run A")
    validate_output_dir(run_b, "archived run B")
    require_regular(log_a, "archived log A")
    require_regular(log_b, "archived log B")
    compare_bytes(log_a, log_b, "archived stdout A/B")
    for name in TABLE_NAMES:
        compare_bytes(run_a / name, run_b / name, f"archived {name} A/B")

    before = tuple(sha256(path) for path in states)
    with tempfile.TemporaryDirectory(prefix="spot-raw-feedback-") as temporary:
        root = Path(temporary)
        stdout_a = run_live(verifier, states, root / "a")
        stdout_b = run_live(verifier, states, root / "b")
        if stdout_a != stdout_b:
            raise AssertionError("two live reader stdout streams differ bytewise")
        if stdout_a != log_a.read_bytes():
            raise AssertionError("live reader stdout differs from archived stdout")
        for name in TABLE_NAMES:
            compare_bytes(root / "a" / name, root / "b" / name, f"live {name} A/B")
            compare_bytes(root / "a" / name, run_a / name, f"live/archive {name}")
    after = tuple(sha256(path) for path in states)
    if before != after:
        raise AssertionError("read-only live replay changed a frozen XSM input")


def parse_accepted(path: Path, generation: int) -> dict[str, object]:
    require_regular(path, f"accepted state{generation} check")
    text = path.read_text(encoding="utf-8", errors="strict")
    marker = f"LEVEL5 STATE{generation} PASS (LOCAL DYNAMICS ONLY)"
    if text.count(marker) != 1 or "coupled gate=NOT MET" not in text:
        raise AssertionError(f"state{generation} check is not the accepted local-dynamics gate")
    if "does not establish convergence" not in text or "contraction" not in text:
        raise AssertionError(f"state{generation} check lacks its scope disclaimer")
    accepted_hash = one(
        r"completed archives are byte-identical\s*\(sha256=([0-9a-f]{64})\)",
        text,
        f"state{generation} accepted hash",
        re.IGNORECASE,
    ).group(1).lower()
    previous = generation - 1
    match = one(
        rf"x{previous} residual=\(({NUMBER}),({NUMBER}),({NUMBER})\);\s*"
        rf"x{generation} residual=\(({NUMBER}),({NUMBER}),({NUMBER})\)",
        text,
        f"state{generation} accepted residuals",
        re.IGNORECASE,
    )
    values = tuple(as_float(value) for value in match.groups())
    return {"hash": accepted_hash, "previous": values[:3], "current": values[3:]}


def row_value(row: dict[str, int | float], name: str) -> float:
    value = row[name]
    if isinstance(value, int):
        raise AssertionError(f"{name} unexpectedly parsed as an integer")
    return value


def validate_cells(rows: list[dict[str, int | float]], summary: Summary) -> None:
    if len(rows) != summary.dims[3]:
        raise AssertionError(f"cells.tsv: expected {summary.dims[3]} rows, found {len(rows)}")
    active_regions: dict[int, tuple[int, ...]] = {}
    for plane in range(1, 4):
        regions = tuple(
            int(row["region"])
            for row in rows
            if int(row["plane"]) == plane and int(row["group"]) == 1
        )
        if (
            len(regions) != summary.dims[2]
            or regions != tuple(sorted(set(regions)))
            or any(region <= 0 for region in regions)
        ):
            raise AssertionError(
                f"cells.tsv: plane {plane} does not have eight ordered active regions"
            )
        active_regions[plane] = regions
    expected_keys = [
        (plane, group, region)
        for plane in range(1, 4)
        for group in range(1, 371)
        for region in active_regions[plane]
    ]
    actual_keys = [
        (int(row["plane"]), int(row["group"]), int(row["region"]))
        for row in rows
    ]
    if actual_keys != expected_keys:
        raise AssertionError("cells.tsv is not the complete plane/group/region Cartesian order")

    geometry: dict[tuple[int, int], tuple[int, float]] = {}
    leakage: dict[tuple[int, int], tuple[float, ...]] = {}
    for index, row in enumerate(rows, 2):
        plane, group, region = (int(row[name]) for name in ("plane", "group", "region"))
        material = int(row["material"])
        volume = row_value(row, "volume")
        if material <= 0 or volume <= 0.0:
            raise AssertionError(f"cells.tsv:{index}: inactive material or nonpositive volume")
        geom = (material, volume)
        old_geom = geometry.setdefault((plane, region), geom)
        if geom != old_geom:
            raise AssertionError(f"cells.tsv:{index}: geometry changes across groups")

        leak_values = tuple(row_value(row, name) for name in ("leak7", "leak8", "leak9"))
        old_leaks = leakage.setdefault((plane, group), leak_values)
        if leak_values != old_leaks:
            raise AssertionError(f"cells.tsv:{index}: leakage changes across radial regions")

        phi7, phi8, phi9 = (row_value(row, name) for name in ("phi7", "phi8", "phi9"))
        if min(phi7, phi8, phi9) <= 0.0:
            raise AssertionError(f"cells.tsv:{index}: nonpositive active-cell flux")
        e78 = phi8 - summary.pair78.scale * phi7
        e89 = phi9 - summary.pair89.scale * phi8
        q8 = volume * e78 * e78 / summary.pair78.nc2
        q9 = volume * e89 * e89 / summary.pair89.nc2
        rebound = q9 - q8
        dl78 = leak_values[1] - leak_values[0]
        dl89 = leak_values[2] - leak_values[1]
        lag_product = volume * dl78 * e89
        lag_dl2 = volume * dl78 * dl78
        lag_e2 = volume * e89 * e89
        expected = {
            "e78": e78, "e89": e89, "q8": q8, "q9": q9,
            "rebound": rebound, "dl78": dl78, "dl89": dl89,
            "lag_product": lag_product, "lag_dl2": lag_dl2,
            "lag_e2": lag_e2,
        }
        for name, value in expected.items():
            assert_close(row_value(row, name), value, f"cells.tsv:{index} {name}")

        actual_lag = row_value(row, "lag_product")
        classes = {
            "same_energy": q9 if actual_lag > 0.0 else 0.0,
            "opposite_energy": q9 if actual_lag < 0.0 else 0.0,
            "zero_energy": q9 if actual_lag == 0.0 else 0.0,
        }
        for name, value in classes.items():
            assert_close(row_value(row, name), value, f"cells.tsv:{index} {name}")


def sum_rows(
    rows: Iterable[dict[str, int | float]],
    key_names: tuple[str, ...],
) -> tuple[list[tuple[int, ...]], dict[tuple[int, ...], list[float | int]]]:
    order: list[tuple[int, ...]] = []
    sums: dict[tuple[int, ...], list[float | int]] = {}
    for row in rows:
        key = tuple(int(row[name]) for name in key_names)
        if key not in sums:
            order.append(key)
            sums[key] = [0, *(0.0 for _ in SUM_FIELDS)]
        values = sums[key]
        values[0] = int(values[0]) + 1
        for offset, name in enumerate(SUM_FIELDS, 1):
            values[offset] = float(values[offset]) + row_value(row, name)
    return order, sums


def validate_aggregate(
    name: str,
    rows: list[dict[str, int | float]],
    cells: list[dict[str, int | float]],
    key_names: tuple[str, ...],
) -> None:
    expected_order, expected = sum_rows(cells, key_names)
    actual_order = [tuple(int(row[key]) for key in key_names) for row in rows]
    if actual_order != expected_order or actual_order != sorted(actual_order):
        raise AssertionError(f"{name}: key order or key census is incomplete")
    if len(set(actual_order)) != len(actual_order):
        raise AssertionError(f"{name}: duplicate aggregate key")
    for line, (key, row) in enumerate(zip(actual_order, rows), 2):
        values = expected[key]
        if int(row["count"]) != int(values[0]):
            raise AssertionError(f"{name}:{line}: cell count does not close")
        for offset, field in enumerate(SUM_FIELDS, 1):
            assert_close(
                row_value(row, field), float(values[offset]),
                f"{name}:{line} {field}", rel_tol=8.0e-12,
            )


def reconstruct_primitives(
    cells: list[dict[str, int | float]], summary: Summary
) -> None:
    pair_data = (
        (summary.pair78, "phi7", "phi8", "leak7", "leak8", "dl78", "PAIR78"),
        (summary.pair89, "phi8", "phi9", "leak8", "leak9", "dl89", "PAIR89"),
    )
    for pair, previous_name, current_name, leak_previous, leak_current, dl_name, label in pair_data:
        dot = nc2 = np2 = res2 = 0.0
        leak_delta = leak_scale = 0.0
        seen: set[tuple[int, int]] = set()
        for row in cells:
            volume = row_value(row, "volume")
            previous = row_value(row, previous_name)
            current = row_value(row, current_name)
            error = current - pair.scale * previous
            dot += (volume * current) * previous
            nc2 += volume * current * current
            np2 += volume * previous * previous
            res2 += volume * error * error
            key = (int(row["plane"]), int(row["group"]))
            if key not in seen:
                seen.add(key)
                left = row_value(row, leak_previous)
                right = row_value(row, leak_current)
                leak_delta = max(leak_delta, abs(row_value(row, dl_name)))
                leak_scale = max(leak_scale, abs(left), abs(right))
        for field, actual, expected in (
            ("dot", pair.dot, dot), ("nc2", pair.nc2, nc2),
            ("np2", pair.np2, np2), ("res2", pair.res2, res2),
            ("leak_delta", pair.leak_delta, leak_delta),
            ("leak_scale", pair.leak_scale, leak_scale),
        ):
            assert_close(actual, expected, f"{label} cells->{field}", rel_tol=8.0e-12)

    expected_rrho78 = abs(1.0 / summary.k[1] - 1.0 / summary.k[0])
    expected_rrho89 = abs(1.0 / summary.k[2] - 1.0 / summary.k[1])
    assert_close(summary.pair78.rrho, expected_rrho78, "PAIR78 eigenvalue residual")
    assert_close(summary.pair89.rrho, expected_rrho89, "PAIR89 eigenvalue residual")


def reconstruct_summary(cells: list[dict[str, int | float]], summary: Summary) -> None:
    totals = {name: 0.0 for name in SUM_FIELDS}
    dplus = dminus = 0.0
    for row in cells:
        for name in SUM_FIELDS:
            totals[name] += row_value(row, name)
        rebound = row_value(row, "rebound")
        if rebound > 0.0:
            dplus += rebound
        elif rebound < 0.0:
            dminus += rebound

    rebound_expected = (
        totals["q8"], totals["q9"], totals["q9"] - totals["q8"], dplus, dminus
    )
    for name, actual, expected in zip(
        ("r8sq", "r9sq", "delta", "dplus", "dminus"),
        summary.rebound,
        rebound_expected,
    ):
        assert_close(actual, expected, f"REBOUND cells->{name}", rel_tol=8.0e-12)

    lag_expected = (
        totals["lag_product"], totals["lag_dl2"], totals["lag_e2"],
        0.0,
        totals["same_energy"], totals["opposite_energy"], totals["zero_energy"],
    )
    if lag_expected[1] > 0.0 and lag_expected[2] > 0.0:
        lag_expected = (
            *lag_expected[:3],
            lag_expected[0] / math.sqrt(lag_expected[1] * lag_expected[2]),
            *lag_expected[4:],
        )
    for name, actual, expected in zip(
        ("dot", "dl2", "e2", "cosine", "same", "opposite", "zero"),
        summary.lag,
        lag_expected,
    ):
        assert_close(actual, expected, f"LAG cells->{name}", rel_tol=8.0e-12)
    assert_close(
        totals["same_energy"] + totals["opposite_energy"] + totals["zero_energy"],
        totals["q9"],
        "exact-sign q9 partition",
        rel_tol=8.0e-12,
    )
    assert_close(summary.rebound[0], summary.pair78.rphi**2, "PAIR78 q closure")
    assert_close(summary.rebound[1], summary.pair89.rphi**2, "PAIR89 q closure")
    assert_close(summary.lag[2], summary.pair89.res2, "lag e2/res2 closure")


def anchor_accepted(
    state8: Path,
    state9: Path,
    check8: Path,
    check9: Path,
    summary: Summary,
) -> None:
    accepted8 = parse_accepted(check8, 8)
    accepted9 = parse_accepted(check9, 9)
    if sha256(state8) != accepted8["hash"]:
        raise AssertionError("state8 XSM hash differs from its accepted check")
    if sha256(state9) != accepted9["hash"]:
        raise AssertionError("state9 XSM hash differs from its accepted check")
    for first, second, label in zip(
        accepted8["current"], accepted9["previous"], ("Rrho", "Rleak", "Rphi")
    ):
        assert_close(first, second, f"accepted x8 {label} cross-anchor", rel_tol=2.0e-9)
    for pair, accepted, label in (
        (summary.pair78, accepted8["current"], "x8"),
        (summary.pair89, accepted9["current"], "x9"),
    ):
        for actual, expected, residual_name in zip(
            (pair.rrho, pair.rleak, pair.rphi), accepted, ("Rrho", "Rleak", "Rphi")
        ):
            assert_close(actual, expected, f"{label} accepted {residual_name}", rel_tol=2.0e-9)


def max_row(
    rows: list[dict[str, int | float]],
    key_names: tuple[str, ...],
) -> tuple[tuple[int, ...], float]:
    if not rows:
        raise AssertionError("cannot locate a maximum in an empty table")
    row = max(rows, key=lambda item: row_value(item, "rebound"))
    return tuple(int(row[name]) for name in key_names), row_value(row, "rebound")


def leakage_max(
    cells: list[dict[str, int | float]], field: str, expected: float
) -> tuple[int, int, float]:
    first_by_plane_group: dict[tuple[int, int], dict[str, int | float]] = {}
    for row in cells:
        key = (int(row["plane"]), int(row["group"]))
        first_by_plane_group.setdefault(key, row)
    representatives = list(first_by_plane_group.values())
    if len(representatives) != 3 * 370:
        raise AssertionError(f"{field}: plane-group representative census failed")
    row = max(representatives, key=lambda item: abs(row_value(item, field)))
    signed = row_value(row, field)
    assert_close(abs(signed), expected, f"{field} exact maximum")
    return int(row["plane"]), int(row["group"]), signed


def interpretation(
    cells: list[dict[str, int | float]],
    plane_group: list[dict[str, int | float]],
    plane_region: list[dict[str, int | float]],
    groups: list[dict[str, int | float]],
    summary: Summary,
) -> dict[str, object]:
    q9 = summary.rebound[1]
    if q9 <= 0.0:
        raise AssertionError("the x9 residual energy must be positive")
    same_pct = 100.0 * summary.lag[4] / q9
    opposite_pct = 100.0 * summary.lag[5] / q9
    zero_pct = 100.0 * summary.lag[6] / q9
    assert_close(same_pct + opposite_pct + zero_pct, 100.0, "lag sign shares")
    return {
        "same_pct": same_pct,
        "opposite_pct": opposite_pct,
        "zero_pct": zero_pct,
        "cell_max": max_row(cells, ("plane", "group", "region", "material")),
        "plane_group_max": max_row(plane_group, ("plane", "group")),
        "plane_region_max": max_row(
            plane_region, ("plane", "region", "material")
        ),
        "group_max": max_row(groups, ("group",)),
        "leak78_max": leakage_max(cells, "dl78", summary.pair78.leak_delta),
        "leak89_max": leakage_max(cells, "dl89", summary.pair89.leak_delta),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the Ganlib-only x7/x8/x9 signed residual attribution and "
            "lagged leakage/flux association."
        )
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--state7", type=Path, required=True)
    parser.add_argument("--state8", type=Path, required=True)
    parser.add_argument("--state9", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    parser.add_argument("--log-a", type=Path, required=True)
    parser.add_argument("--log-b", type=Path, required=True)
    parser.add_argument("--state8-check", type=Path, required=True)
    parser.add_argument("--state9-check", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    static_source_contract(args.source)
    binary_contract(args.verifier)
    states = (args.state7, args.state8, args.state9)
    for generation, path in zip((7, 8, 9), states):
        require_regular(path, f"frozen state{generation} XSM")
        actual_hash = sha256(path)
        if actual_hash != EXPECTED_STATE_SHA256[generation]:
            raise AssertionError(
                f"state{generation} XSM differs from the frozen accepted SHA-256"
            )

    live_double_replay(
        args.verifier, states, args.run_a, args.run_b, args.log_a, args.log_b
    )
    summary = parse_summary(args.log_a.read_text(encoding="utf-8", errors="strict"), "run A")
    cells = read_tsv(args.run_a / "cells.tsv", CELL_HEADER)
    plane_group = read_tsv(
        args.run_a / "plane_group.tsv", AGGREGATE_HEADERS["plane_group.tsv"]
    )
    plane_region = read_tsv(
        args.run_a / "plane_region.tsv", AGGREGATE_HEADERS["plane_region.tsv"]
    )
    groups = read_tsv(args.run_a / "group.tsv", AGGREGATE_HEADERS["group.tsv"])

    validate_cells(cells, summary)
    validate_aggregate("plane_group.tsv", plane_group, cells, ("plane", "group"))
    validate_aggregate(
        "plane_region.tsv", plane_region, cells, ("plane", "region", "material")
    )
    validate_aggregate("group.tsv", groups, cells, ("group",))
    reconstruct_primitives(cells, summary)
    reconstruct_summary(cells, summary)
    anchor_accepted(
        args.state8, args.state9, args.state8_check, args.state9_check, summary
    )
    result = interpretation(
        cells, plane_group, plane_region, groups, summary
    )
    cell_key, cell_value = result["cell_max"]
    pg_key, pg_value = result["plane_group_max"]
    pr_key, pr_value = result["plane_region_max"]
    group_key, group_value = result["group_max"]
    leak78 = result["leak78_max"]
    leak89 = result["leak89_max"]

    print(
        "LEVEL5 RAW-XSM FEEDBACK PASS: the Ganlib-only reader opened the "
        "accepted x7/x8/x9 archives read-only; two live isolated replays and "
        "their four complete TSV tables agree bytewise; all 8880 active-cell "
        "records reconstruct the plane-group, plane-region, group, residual, "
        "signed-rebound and exact-sign lag summaries. "
        f"Rphi^2=({summary.rebound[0]:.17e},{summary.rebound[1]:.17e}), "
        f"delta={summary.rebound[2]:.17e}; lag cosine={summary.lag[3]:.17e}; "
        f"q9 sign shares same/opposite/zero=("
        f"{result['same_pct']:.12f}%,{result['opposite_pct']:.12f}%,"
        f"{result['zero_pct']:.12f}%); maximum signed rebound cell="
        f"{cell_key}@{cell_value:.17e}, plane-group={pg_key}@{pg_value:.17e}, "
        f"plane-region={pr_key}@{pr_value:.17e}, "
        f"group={group_key}@{group_value:.17e}; "
        f"max-|dL78| plane-group=({leak78[0]},{leak78[1]})@"
        f"{leak78[2]:.17e}, max-|dL89| plane-group=({leak89[0]},"
        f"{leak89[1]})@{leak89[2]:.17e}. The result is residual "
        "attribution and signed lagged association only; it adds no transport "
        "solve, relaxation, empirical coefficient, convergence claim, or "
        "cause-and-effect conclusion."
    )


if __name__ == "__main__":
    main()
