#!/usr/bin/env python3
"""Independently audit the frozen plane-closure and energy-boundary tables."""

from __future__ import annotations

import argparse
import ast
import csv
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile


NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")
CELL_HEADER = (
    "plane", "group", "region", "material", "volume",
    "phi7", "phi8", "phi9", "leak7", "leak8", "leak9",
    "e78", "e89", "q8", "q9", "rebound", "dl78", "dl89",
    "lag_product", "lag_dl2", "lag_e2", "same_energy",
    "opposite_energy", "zero_energy",
)
CLOSURE_HEADER = (
    "plane", "count", "nc2_8", "nc2_8_share", "res2_8", "q8",
    "q8_share", "local_rphi8", "nc2_9", "nc2_9_share", "res2_9",
    "q9", "q9_share", "local_rphi9", "rebound", "rebound_share",
)
LAG_HEADER = (
    "plane", "count", "lag_product", "lag_dl2", "e2_9", "lag_cosine",
    "q9_same", "q9_opposite", "q9_zero", "same_share",
    "opposite_share", "zero_share",
)
ENERGY_HEADER = ("group", "upper_ev", "lower_ev")
TABLE_NAMES = ("plane_closure.tsv", "plane_lag.tsv", "energy_groups.tsv")
INTEGER_CELL_FIELDS = {"plane", "group", "region", "material"}
EXPECTED_MGX_SHA256 = (
    "d561c4862b112764e6aae841744f07d287dce5683dc428ec2bdef9b3ed73a9af"
)
ALLOWED_GENERATOR_IMPORTS = {
    "__future__", "argparse", "csv", "dataclasses", "math", "pathlib",
    "re", "sys",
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


@dataclass
class Plane:
    count: int = 0
    nc2_8: float = 0.0
    res2_8: float = 0.0
    nc2_9: float = 0.0
    res2_9: float = 0.0
    lag_product: float = 0.0
    lag_dl2: float = 0.0
    e2_9: float = 0.0
    q9_same: float = 0.0
    q9_opposite: float = 0.0
    q9_zero: float = 0.0


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")


def canonical_text(path: Path, label: str) -> str:
    require_regular(path, label)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{label} does not use canonical LF records")
    return raw.decode("ascii", errors="strict")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def as_float(field: str, label: str) -> float:
    token = field.strip()
    if NUMBER.fullmatch(token) is None:
        raise AssertionError(f"{label} is not a floating value: {field!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label} is non-finite")
    return value


def as_int(field: str, label: str) -> int:
    if re.fullmatch(r"\d+", field) is None:
        raise AssertionError(f"{label} is not an unsigned decimal integer")
    return int(field)


def close(
    actual: float,
    expected: float,
    label: str,
    *,
    rel_tol: float = 8.0e-12,
    abs_tol: float = 1.0e-30,
) -> None:
    # Zero is a data class in the exact-sign partition, not a small-number
    # category.  Preserve it exactly; numerical closeness is only for
    # independently reordered nonzero floating-point reductions.
    if expected == 0.0:
        if actual != 0.0:
            raise AssertionError(f"{label}: {actual:.17e} != exact zero")
        return
    if not math.isfinite(actual) or not math.isclose(
        actual, expected, rel_tol=rel_tol, abs_tol=abs_tol
    ):
        raise AssertionError(f"{label}: {actual:.17e} != {expected:.17e}")


def parse_values(line: str, prefix: str, count: int, label: str) -> tuple[float, ...]:
    fields = line.split()
    head = prefix.split()
    if fields[: len(head)] != head or len(fields) != len(head) + count:
        raise AssertionError(f"malformed {label} record")
    return tuple(
        as_float(field, f"{label} field {index}")
        for index, field in enumerate(fields[len(head) :], 1)
    )


def parse_pair(line: str, name: str) -> Pair:
    pair = Pair(*parse_values(line, f"RAWFEEDBACK {name}", 10, name))
    if (
        min(pair.rrho, pair.rleak, pair.rphi, pair.res2) < 0.0
        or pair.scale <= 0.0
        or pair.dot <= 0.0
        or pair.nc2 <= 0.0
        or pair.np2 <= 0.0
        or pair.leak_delta < 0.0
        or pair.leak_scale < 0.0
    ):
        raise AssertionError(f"{name} has an invalid primitive")
    close(pair.scale, pair.dot / pair.np2, f"{name} scale", rel_tol=2.0e-15)
    close(pair.rphi, math.sqrt(pair.res2 / pair.nc2), f"{name} Rphi")
    expected_leak = 0.0 if pair.leak_scale == 0.0 else pair.leak_delta / pair.leak_scale
    close(pair.rleak, expected_leak, f"{name} Rleak")
    return pair


def parse_summary(path: Path) -> Summary:
    lines = canonical_text(path, "raw-feedback summary").splitlines()
    if len(lines) != 7 or lines[-1] != "RAWFEEDBACK COMPLETE":
        raise AssertionError("raw-feedback summary does not have seven locked records")
    fields = lines[0].split()
    if fields[:2] != ["RAWFEEDBACK", "DIMS"] or len(fields) != 6:
        raise AssertionError("malformed RAWFEEDBACK DIMS record")
    dims = tuple(as_int(value, "dimension") for value in fields[2:])
    if dims != (3, 370, 8, 8880):
        raise AssertionError(f"unexpected raw-feedback dimensions: {dims}")
    k = parse_values(lines[1], "RAWFEEDBACK K", 3, "K")
    if min(k) <= 0.0:
        raise AssertionError("nonpositive eigenvalue in raw-feedback summary")
    pair78 = parse_pair(lines[2], "PAIR78")
    pair89 = parse_pair(lines[3], "PAIR89")
    close(pair78.rrho, abs(1.0 / k[1] - 1.0 / k[0]), "PAIR78 Rrho")
    close(pair89.rrho, abs(1.0 / k[2] - 1.0 / k[1]), "PAIR89 Rrho")
    rebound = parse_values(lines[4], "RAWFEEDBACK REBOUND", 5, "REBOUND")
    close(rebound[2], rebound[1] - rebound[0], "rebound delta")
    close(rebound[2], rebound[3] + rebound[4], "signed rebound closure")
    lag = parse_values(lines[5], "RAWFEEDBACK LAG78-89", 7, "LAG78-89")
    close(lag[3], lag[0] / math.sqrt(lag[1] * lag[2]), "global lag cosine")
    close(lag[4] + lag[5] + lag[6], rebound[1], "global exact-sign partition")
    return Summary(dims, k, pair78, pair89, rebound, lag)


def static_generator_contract(path: Path) -> None:
    source = canonical_text(path, "generator source")
    tree = ast.parse(source, filename=str(path))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add((node.module or "").split(".", 1)[0])
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec", "compile"}:
                raise AssertionError(f"generator calls forbidden {node.func.id}()")
    unexpected = imports - ALLOWED_GENERATOR_IMPORTS
    if unexpected:
        raise AssertionError(f"unexpected generator imports: {sorted(unexpected)}")
    lowered = source.lower()
    forbidden = (
        "numpy", "scipy", "subprocess", "os.system", "alpha", "omega",
        "damping", "relaxation", "empirical", "calibrate", "tuning",
        "epsilon", "threshold", "plane_scale", "plane-wise scale",
        "spole1", "spoleak", "spoconv", "spofsrc", "dragon(",
    )
    hits = [term for term in forbidden if term in lowered]
    if hits:
        raise AssertionError(f"generator contains forbidden controls/calls: {hits}")
    for token in (
        "--cells", "--summary", "--mgx", "--output",
        "plane_closure.tsv", "plane_lag.tsv", "energy_groups.tsv",
        "PLANEENERGY COMPLETE",
    ):
        if token not in source:
            raise AssertionError(f"generator omits locked token {token!r}")


def parse_cells(path: Path, summary: Summary) -> list[Plane]:
    rows = list(csv.reader(canonical_text(path, "cells").splitlines(), delimiter="\t", strict=True))
    if not rows or tuple(rows[0]) != CELL_HEADER or len(rows) != 8881:
        raise AssertionError("cells table differs from the locked 8880-row schema")
    planes = [Plane(), Plane(), Plane()]
    global_nc8 = global_res8 = global_nc9 = global_res9 = 0.0
    global_lag = global_dl2 = global_e2 = 0.0
    global_same = global_opposite = global_zero = 0.0
    for offset, fields in enumerate(rows[1:]):
        line = offset + 2
        if len(fields) != len(CELL_HEADER):
            raise AssertionError(f"cells:{line}: wrong field count")
        parsed: dict[str, int | float] = {}
        for name, field in zip(CELL_HEADER, fields):
            parsed[name] = (
                as_int(field, f"cells:{line} {name}")
                if name in INTEGER_CELL_FIELDS
                else as_float(field, f"cells:{line} {name}")
            )
        plane = int(parsed["plane"])
        group = int(parsed["group"])
        region = int(parsed["region"])
        expected = (
            offset // (370 * 8) + 1,
            (offset // 8) % 370 + 1,
            offset % 8 + 1,
        )
        if (plane, group, region) != expected:
            raise AssertionError(f"cells:{line}: incomplete Cartesian order")
        volume = float(parsed["volume"])
        phi7 = float(parsed["phi7"])
        phi8 = float(parsed["phi8"])
        phi9 = float(parsed["phi9"])
        leak7 = float(parsed["leak7"])
        leak8 = float(parsed["leak8"])
        leak9 = float(parsed["leak9"])
        if volume <= 0.0 or min(phi7, phi8, phi9) <= 0.0:
            raise AssertionError(f"cells:{line}: nonpositive active value")
        e78 = phi8 - summary.pair78.scale * phi7
        e89 = phi9 - summary.pair89.scale * phi8
        q8 = volume * e78 * e78 / summary.pair78.nc2
        q9 = volume * e89 * e89 / summary.pair89.nc2
        dl78 = leak8 - leak7
        dl89 = leak9 - leak8
        product = volume * dl78 * e89
        dl2 = volume * dl78 * dl78
        e2 = volume * e89 * e89
        derived = {
            "e78": e78, "e89": e89, "q8": q8, "q9": q9,
            "rebound": q9 - q8, "dl78": dl78, "dl89": dl89,
            "lag_product": product, "lag_dl2": dl2, "lag_e2": e2,
            "same_energy": q9 if product > 0.0 else 0.0,
            "opposite_energy": q9 if product < 0.0 else 0.0,
            "zero_energy": q9 if product == 0.0 else 0.0,
        }
        for name, expected_value in derived.items():
            close(float(parsed[name]), expected_value, f"cells:{line} {name}", rel_tol=2.0e-14)

        item = planes[plane - 1]
        item.count += 1
        item.nc2_8 += volume * phi8 * phi8
        item.res2_8 += volume * e78 * e78
        item.nc2_9 += volume * phi9 * phi9
        item.res2_9 += volume * e89 * e89
        item.lag_product += product
        item.lag_dl2 += dl2
        item.e2_9 += e2
        if product > 0.0:
            item.q9_same += q9
        elif product < 0.0:
            item.q9_opposite += q9
        else:
            item.q9_zero += q9
        global_nc8 += volume * phi8 * phi8
        global_res8 += volume * e78 * e78
        global_nc9 += volume * phi9 * phi9
        global_res9 += volume * e89 * e89
        global_lag += product
        global_dl2 += dl2
        global_e2 += e2
        global_same += derived["same_energy"]
        global_opposite += derived["opposite_energy"]
        global_zero += derived["zero_energy"]

    if any(item.count != 2960 for item in planes):
        raise AssertionError("per-plane cell census does not close")
    for actual, expected, label in (
        (global_nc8, summary.pair78.nc2, "x8 norm"),
        (global_res8, summary.pair78.res2, "x8 residual energy"),
        (global_nc9, summary.pair89.nc2, "x9 norm"),
        (global_res9, summary.pair89.res2, "x9 residual energy"),
        (global_lag, summary.lag[0], "lag product"),
        (global_dl2, summary.lag[1], "lag leakage energy"),
        (global_e2, summary.lag[2], "lag shape energy"),
        (global_same, summary.lag[4], "same-sign energy"),
        (global_opposite, summary.lag[5], "opposite-sign energy"),
        (global_zero, summary.lag[6], "zero-sign energy"),
    ):
        close(actual, expected, f"cells->{label}")
    return planes


def parse_energy(path: Path) -> list[float]:
    if sha256(path) != EXPECTED_MGX_SHA256:
        raise AssertionError("formal MGX SHA-256 differs from the frozen value")
    with path.open("rb") as stream:
        first = stream.readline().decode("ascii", errors="strict").split()
        second = stream.readline().decode("ascii", errors="strict").split()
        third = stream.readline().decode("ascii", errors="strict").strip()
        if first != ["MGXEXP", "1"] or second != ["DIM", "370", "24", "3", "32"]:
            raise AssertionError("formal MGX header differs from the locked export")
        if third != "ENERGY_EV_DESCENDING":
            raise AssertionError("formal MGX does not declare descending energy")
        edges: list[float] = []
        for raw in stream:
            line = raw.decode("ascii", errors="strict")
            fields = line.split()
            if not fields or any(NUMBER.fullmatch(field) is None for field in fields):
                break
            edges.extend(as_float(field, "MGX edge") for field in fields)
            if len(edges) > 371:
                raise AssertionError("formal MGX has too many energy edges")
    if len(edges) != 371 or any(a <= b for a, b in zip(edges, edges[1:])):
        raise AssertionError("formal MGX does not contain 371 descending edges")
    return edges


def validate_transfer(path: Path, mgx: Path) -> None:
    require_regular(path, "transfer audit")
    data = json.loads(path.read_text(encoding="utf-8", errors="strict"))
    if not isinstance(data, dict) or data.get("groups") != 370:
        raise AssertionError("transfer audit does not declare 370 groups")
    if data.get("source_sha256") != sha256(mgx):
        raise AssertionError("transfer audit does not anchor the formal MGX")


def read_table(path: Path, header: tuple[str, ...]) -> list[dict[str, int | float]]:
    rows = list(csv.reader(canonical_text(path, path.name).splitlines(), delimiter="\t", strict=True))
    if not rows or tuple(rows[0]) != header:
        raise AssertionError(f"{path.name}: header differs from the locked schema")
    parsed: list[dict[str, int | float]] = []
    for line, fields in enumerate(rows[1:], 2):
        if len(fields) != len(header):
            raise AssertionError(f"{path.name}:{line}: wrong field count")
        row: dict[str, int | float] = {}
        for name, field in zip(header, fields):
            row[name] = as_int(field, f"{path.name}:{line} {name}") if name in {"plane", "group", "count"} else as_float(field, f"{path.name}:{line} {name}")
        parsed.append(row)
    return parsed


def validate_tables(output: Path, planes: list[Plane], summary: Summary, edges: list[float]) -> None:
    if output.is_symlink() or not output.is_dir():
        raise AssertionError(f"output is not a regular directory: {output}")
    entries = list(output.iterdir())
    if {entry.name for entry in entries} != set(TABLE_NAMES):
        raise AssertionError("output census differs from the three locked tables")
    if any(entry.is_symlink() or not entry.is_file() for entry in entries):
        raise AssertionError("output contains a non-regular table")
    closure = read_table(output / TABLE_NAMES[0], CLOSURE_HEADER)
    lag = read_table(output / TABLE_NAMES[1], LAG_HEADER)
    energy = read_table(output / TABLE_NAMES[2], ENERGY_HEADER)
    if len(closure) != 3 or len(lag) != 3 or len(energy) != 370:
        raise AssertionError("derived table row census is incomplete")
    global_q8 = summary.pair78.res2 / summary.pair78.nc2
    global_q9 = summary.pair89.res2 / summary.pair89.nc2
    global_rebound = global_q9 - global_q8
    for index, item in enumerate(planes, 1):
        crow = closure[index - 1]
        lrow = lag[index - 1]
        if int(crow["plane"]) != index or int(lrow["plane"]) != index:
            raise AssertionError("plane rows are not in canonical order")
        q8 = item.res2_8 / summary.pair78.nc2
        q9 = item.res2_9 / summary.pair89.nc2
        expected_closure = {
            "count": item.count,
            "nc2_8": item.nc2_8,
            "nc2_8_share": item.nc2_8 / summary.pair78.nc2,
            "res2_8": item.res2_8,
            "q8": q8,
            "q8_share": q8 / global_q8,
            "local_rphi8": math.sqrt(item.res2_8 / item.nc2_8),
            "nc2_9": item.nc2_9,
            "nc2_9_share": item.nc2_9 / summary.pair89.nc2,
            "res2_9": item.res2_9,
            "q9": q9,
            "q9_share": q9 / global_q9,
            "local_rphi9": math.sqrt(item.res2_9 / item.nc2_9),
            "rebound": q9 - q8,
            "rebound_share": (q9 - q8) / global_rebound,
        }
        for name, expected in expected_closure.items():
            if name == "count":
                if int(crow[name]) != expected:
                    raise AssertionError(f"plane {index} count does not close")
            else:
                close(float(crow[name]), float(expected), f"plane {index} {name}")
        cosine = item.lag_product / math.sqrt(item.lag_dl2 * item.e2_9)
        expected_lag = {
            "count": item.count,
            "lag_product": item.lag_product,
            "lag_dl2": item.lag_dl2,
            "e2_9": item.e2_9,
            "lag_cosine": cosine,
            "q9_same": item.q9_same,
            "q9_opposite": item.q9_opposite,
            "q9_zero": item.q9_zero,
            "same_share": item.q9_same / q9,
            "opposite_share": item.q9_opposite / q9,
            "zero_share": item.q9_zero / q9,
        }
        for name, expected in expected_lag.items():
            if name == "count":
                if int(lrow[name]) != expected:
                    raise AssertionError(f"plane {index} lag count does not close")
            else:
                close(float(lrow[name]), float(expected), f"plane {index} {name}")
        close(float(lrow["e2_9"]), float(crow["res2_9"]), f"plane {index} lag/residual identity")
    for group, row in enumerate(energy, 1):
        if int(row["group"]) != group:
            raise AssertionError("energy groups are not numbered 1 through 370")
        close(float(row["upper_ev"]), edges[group - 1], f"group {group} upper edge", rel_tol=0.0)
        close(float(row["lower_ev"]), edges[group], f"group {group} lower edge", rel_tol=0.0)


def validate_log(data: bytes, summary: Summary, planes: list[Plane], edges: list[float]) -> None:
    text = data.decode("ascii", errors="strict")
    if not text.endswith("\n") or "\r" in text:
        raise AssertionError("generator stdout is not canonical text")
    lines = text.splitlines()
    if len(lines) != 10 or lines[0] != "PLANEENERGY DIMS 3 370 8 8880" or lines[-1] != "PLANEENERGY COMPLETE":
        raise AssertionError("generator stdout does not have ten locked records")
    global_values = parse_values(lines[1], "PLANEENERGY GLOBAL", 7, "derived global")
    expected_global = (
        summary.pair78.scale, summary.pair89.scale,
        summary.pair78.nc2, summary.pair78.res2,
        summary.pair89.nc2, summary.pair89.res2,
        summary.pair89.res2 / summary.pair89.nc2 - summary.pair78.res2 / summary.pair78.nc2,
    )
    for index, (actual, expected) in enumerate(zip(global_values, expected_global), 1):
        close(actual, expected, f"stdout global {index}")
    for index, item in enumerate(planes, 1):
        fields = lines[index + 1].split()
        if fields[:3] != ["PLANEENERGY", "PLANE", str(index)] or len(fields) != 8:
            raise AssertionError(f"malformed stdout plane {index}")
        if as_int(fields[3], "stdout count") != item.count:
            raise AssertionError(f"stdout plane {index} count mismatch")
        q8 = item.res2_8 / summary.pair78.nc2
        q9 = item.res2_9 / summary.pair89.nc2
        expected = (q8, q9, q9 - q8, item.lag_product / math.sqrt(item.lag_dl2 * item.e2_9))
        for field, wanted, name in zip(fields[4:], expected, ("q8", "q9", "rebound", "cosine")):
            close(as_float(field, f"stdout plane {index} {name}"), wanted, f"stdout plane {index} {name}")
    for offset, group in enumerate((20, 80, 322, 323), 5):
        fields = lines[offset].split()
        if fields[:3] != ["PLANEENERGY", "TARGET", str(group)] or len(fields) != 5:
            raise AssertionError(f"malformed stdout target group {group}")
        close(as_float(fields[3], "target upper"), edges[group - 1], f"target {group} upper", rel_tol=0.0)
        close(as_float(fields[4], "target lower"), edges[group], f"target {group} lower", rel_tol=0.0)


def compare(left: Path, right: Path, label: str) -> None:
    if left.read_bytes() != right.read_bytes():
        raise AssertionError(f"byte mismatch: {label}")


def live_replay(
    generator: Path,
    cells: Path,
    summary_path: Path,
    mgx: Path,
    archived_a: Path,
    archived_b: Path,
    log_a: Path,
    log_b: Path,
) -> None:
    compare(log_a, log_b, "archived stdout A/B")
    for name in TABLE_NAMES:
        compare(archived_a / name, archived_b / name, f"archived {name} A/B")
    frozen = (generator, cells, summary_path, mgx)
    before = tuple(sha256(path) for path in frozen)
    with tempfile.TemporaryDirectory(prefix="spot-plane-energy-") as temporary:
        root = Path(temporary)
        outputs: list[bytes] = []
        for branch in ("a", "b"):
            output = root / branch
            output.mkdir()
            result = subprocess.run(
                [
                    sys.executable, str(generator.resolve()),
                    "--cells", str(cells.resolve()),
                    "--summary", str(summary_path.resolve()),
                    "--mgx", str(mgx.resolve()),
                    "--output", str(output.resolve()),
                ],
                capture_output=True,
                timeout=120,
                check=False,
            )
            if result.returncode != 0 or result.stderr:
                raise AssertionError(
                    f"live generator failed ({result.returncode}): "
                    f"{result.stderr.decode(errors='replace')}"
                )
            outputs.append(result.stdout)
            for name in TABLE_NAMES:
                compare(output / name, archived_a / name, f"live/archive {name}")
        if outputs[0] != outputs[1] or outputs[0] != log_a.read_bytes():
            raise AssertionError("live/archived generator stdout differs bytewise")
    after = tuple(sha256(path) for path in frozen)
    if before != after:
        raise AssertionError("live replay changed a frozen input")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit frozen plane/energy closure evidence.")
    parser.add_argument("--generator", type=Path, required=True)
    parser.add_argument("--cells", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--mgx", type=Path, required=True)
    parser.add_argument("--transfer-audit", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    parser.add_argument("--log-a", type=Path, required=True)
    parser.add_argument("--log-b", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    static_generator_contract(args.generator)
    summary = parse_summary(args.summary)
    planes = parse_cells(args.cells, summary)
    edges = parse_energy(args.mgx)
    validate_transfer(args.transfer_audit, args.mgx)
    validate_tables(args.run_a, planes, summary, edges)
    validate_tables(args.run_b, planes, summary, edges)
    validate_log(args.log_a.read_bytes(), summary, planes, edges)
    validate_log(args.log_b.read_bytes(), summary, planes, edges)
    live_replay(
        args.generator, args.cells, args.summary, args.mgx,
        args.run_a, args.run_b, args.log_a, args.log_b,
    )
    q9 = [item.res2_9 / summary.pair89.nc2 for item in planes]
    total_q9 = sum(q9)
    print(
        "LEVEL5 FEEDBACK PLANE-ENERGY PASS: all 8880 cells independently "
        "close the three global-scale plane residuals and exact-sign lag "
        "partitions; all 370 descending formal energy groups are anchored "
        f"to MGX {EXPECTED_MGX_SHA256[:12]}; archived and two live no-solve "
        "generator executions agree bytewise. "
        f"x9 plane shares=({100.0*q9[0]/total_q9:.6f}%,"
        f"{100.0*q9[1]/total_q9:.6f}%,{100.0*q9[2]/total_q9:.6f}%). "
        "No plane-wise fit, relaxation, empirical coefficient, transport "
        "solve, causal claim, or Level-5 gate change is introduced."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
