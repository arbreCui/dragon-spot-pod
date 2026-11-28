#!/usr/bin/env python3
"""Independently check the frozen rank-one scalar physical ledger.

The checker does not import the reducer.  It lifts every input binary64 value
to ``Fraction`` and reconstructs the public tables with moment identities,
without explicitly forming the reducer's pointwise perpendicular vectors:

    ||Q v||_W^2 = <v,v>_W - <b,v>_W^2 / <b,b>_W
    <Q d,Q c>_W = <d,c>_W
                    - <b,d>_W <b,c>_W / <b,b>_W.

The seventh, nonphysical ``arithmetic`` entry is the exact remainder between
the archived solve-used residual and the six analytic physical entries.  It
is kept separate so no floating-point reconstruction error can be hidden in
a physical term.  All identities are exact; public decimal formatting occurs
only after one final conversion of a Fraction to binary64.
"""

from __future__ import annotations

import argparse
import ast
import csv
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile


STATES = (8, 9)
VECTORS = (
    "residual", "local", "radial", "axial", "scatter", "fission",
    "source_delta", "arithmetic",
)
COMPONENTS = VECTORS[1:]
NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?")

CELL_REQUIRED = (
    "state", "floor", "group", "region", "volume", "balance_used",
    "q_used", "q_consistent", "q_scatter_consistent",
    "q_fission_consistent", "phi", "tx", "s0", "d_radial",
    "current_left", "current_right",
)
BASIS_REQUIRED = ("state", "group", "region", "volume", "basis")
INTEGER_COLUMNS = {"state", "floor", "group", "region"}

BLOCK_HEADER = (
    "state", "floor", "group", "vector", "count", "basis_norm2",
    "coefficient", "perp_norm2", "signed_power",
)
FLOOR_HEADER = (
    "state", "floor", "vector", "block_count", "count", "perp_norm2",
    "signed_power",
)
GROUP_HEADER = (
    "state", "group", "vector", "block_count", "count", "perp_norm2",
    "signed_power",
)
GLOBAL_HEADER = (
    "state", "vector", "block_count", "count", "perp_norm2",
    "signed_power",
)
HEADERS = {
    "block.tsv": BLOCK_HEADER,
    "floor.tsv": FLOOR_HEADER,
    "group.tsv": GROUP_HEADER,
    "global.tsv": GLOBAL_HEADER,
}


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")
    final = b""
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            if b"\r" in chunk:
                raise AssertionError(f"{label} has noncanonical line endings")
            final = chunk[-1:]
    if final != b"\n":
        raise AssertionError(f"{label} has noncanonical line endings")


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def integer(text: str, label: str) -> int:
    token = text.strip()
    if re.fullmatch(r"[-+]?\d+", token) is None:
        raise AssertionError(f"{label} is not an integer: {text!r}")
    return int(token)


def exact_number(text: str, label: str) -> Fraction:
    token = text.strip()
    if NUMBER.fullmatch(token) is None:
        raise AssertionError(f"{label} is not a floating value: {text!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label} is non-finite")
    return Fraction.from_float(value)


def resolve_header(
    header: list[str], required: tuple[str, ...], label: str,
) -> dict[str, int]:
    if not header or any(not name for name in header):
        raise AssertionError(f"{label} has an empty header field")
    if len(header) != len(set(header)):
        raise AssertionError(f"{label} has duplicate header fields")
    positions = {name: index for index, name in enumerate(header)}
    missing = [name for name in required if name not in positions]
    if missing:
        raise AssertionError(f"{label} lacks required columns: {missing}")
    return {name: positions[name] for name in required}


def read_basis(
    path: Path, groups: int, regions: int,
) -> dict[tuple[int, int, int], tuple[Fraction, Fraction]]:
    require_regular(path, "raw rank-one basis")
    result: dict[tuple[int, int, int], tuple[Fraction, Fraction]] = {}
    with path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise AssertionError("raw rank-one basis is empty") from exc
        columns = resolve_header(header, BASIS_REQUIRED, "raw rank-one basis")
        line = 1
        for state in STATES:
            for group in range(1, groups + 1):
                nonzero = False
                for region in range(1, regions + 1):
                    try:
                        fields = next(reader)
                    except StopIteration as exc:
                        raise AssertionError(
                            "raw rank-one basis ended before its declared census"
                        ) from exc
                    line += 1
                    if len(fields) != len(header):
                        raise AssertionError(
                            f"raw rank-one basis:{line}: wrong field count"
                        )
                    actual = tuple(integer(
                        fields[columns[name]],
                        f"raw rank-one basis:{line}:{name}",
                    ) for name in ("state", "group", "region"))
                    expected = (state, group, region)
                    if actual != expected:
                        raise AssertionError(
                            f"raw rank-one basis:{line}: expected key {expected}, "
                            f"got {actual}"
                        )
                    area = exact_number(
                        fields[columns["volume"]],
                        f"raw rank-one basis:{line}:volume",
                    )
                    basis = exact_number(
                        fields[columns["basis"]],
                        f"raw rank-one basis:{line}:basis",
                    )
                    if area <= 0:
                        raise AssertionError(
                            f"raw rank-one basis:{line}: nonpositive area"
                        )
                    nonzero = nonzero or basis != 0
                    result[expected] = (area, basis)
                if not nonzero:
                    raise AssertionError(
                        f"state {state} group {group} has a zero basis"
                    )
        try:
            extra = next(reader)
        except StopIteration:
            extra = None
        if extra is not None:
            raise AssertionError(
                f"raw rank-one basis:{line + 1}: row exceeds declared census"
            )
    return result


def zero_vector() -> dict[str, Fraction]:
    return {name: Fraction(0) for name in VECTORS}


def new_summary() -> dict[str, int | Fraction]:
    return {
        "block_count": 0, "count": 0,
        "perp_norm2": Fraction(0), "signed_power": Fraction(0),
    }


def add_summary(
    table: dict[tuple[int, ...], dict[str, dict[str, int | Fraction]]],
    key: tuple[int, ...], vector: str, count: int,
    perp_norm2: Fraction, signed_power: Fraction,
) -> None:
    vectors = table.setdefault(key, {name: new_summary() for name in VECTORS})
    row = vectors[vector]
    row["block_count"] = int(row["block_count"]) + 1
    row["count"] = int(row["count"]) + count
    row["perp_norm2"] = Fraction(row["perp_norm2"]) + perp_norm2
    row["signed_power"] = Fraction(row["signed_power"]) + signed_power


def output_number(value: Fraction) -> str:
    try:
        result = float(value)
    except OverflowError as exc:
        raise AssertionError(
            "an exact public result does not fit in binary64"
        ) from exc
    if not math.isfinite(result):
        raise AssertionError("an exact public result does not fit in binary64")
    return f"{result:.17e}"


def write_line(stream, values: tuple[int | str | Fraction, ...]) -> None:
    fields: list[str] = []
    for value in values:
        if isinstance(value, Fraction):
            fields.append(output_number(value))
        else:
            fields.append(str(value))
    stream.write("\t".join(fields) + "\n")


def construct_expected(
    cells_path: Path,
    basis: dict[tuple[int, int, int], tuple[Fraction, Fraction]],
    output: Path,
    floors: int,
    groups: int,
    regions: int,
) -> None:
    """Stream cells and independently reconstruct all four public tables."""
    require_regular(cells_path, "raw scalar cells")
    output.mkdir()
    floor_sums: dict[
        tuple[int, ...], dict[str, dict[str, int | Fraction]]
    ] = {}
    group_sums: dict[
        tuple[int, ...], dict[str, dict[str, int | Fraction]]
    ] = {}
    global_sums: dict[
        tuple[int, ...], dict[str, dict[str, int | Fraction]]
    ] = {}
    volume_reference: dict[tuple[int, int], Fraction] = {}

    block_path = output / "block.tsv"
    with cells_path.open("r", encoding="ascii", newline="") as cells_stream, \
            block_path.open("x", encoding="ascii", newline="") as block_stream:
        reader = csv.reader(cells_stream, delimiter="\t", strict=True)
        try:
            header = next(reader)
        except StopIteration as exc:
            raise AssertionError("raw scalar cells is empty") from exc
        columns = resolve_header(header, CELL_REQUIRED, "raw scalar cells")
        block_stream.write("\t".join(BLOCK_HEADER) + "\n")
        line = 1

        for state in STATES:
            for group in range(1, groups + 1):
                basis_norm = [Fraction(0) for _ in range(floors)]
                basis_dot = [zero_vector() for _ in range(floors)]
                self_dot = [zero_vector() for _ in range(floors)]
                residual_dot = [zero_vector() for _ in range(floors)]

                for region in range(1, regions + 1):
                    area, b = basis[(state, group, region)]
                    for floor in range(1, floors + 1):
                        try:
                            fields = next(reader)
                        except StopIteration as exc:
                            raise AssertionError(
                                "raw scalar cells ended before its declared census"
                            ) from exc
                        line += 1
                        if len(fields) != len(header):
                            raise AssertionError(
                                f"raw scalar cells:{line}: wrong field count"
                            )
                        actual = tuple(integer(
                            fields[columns[name]],
                            f"raw scalar cells:{line}:{name}",
                        ) for name in ("state", "floor", "group", "region"))
                        expected = (state, floor, group, region)
                        if actual != expected:
                            raise AssertionError(
                                f"raw scalar cells:{line}: expected key {expected}, "
                                f"got {actual}"
                            )

                        value = {
                            name: exact_number(
                                fields[columns[name]],
                                f"raw scalar cells:{line}:{name}",
                            )
                            for name in CELL_REQUIRED
                            if name not in INTEGER_COLUMNS
                        }
                        volume = value["volume"]
                        if volume <= 0:
                            raise AssertionError(
                                f"raw scalar cells:{line}: nonpositive volume"
                            )
                        geometry_key = (floor, region)
                        previous_volume = volume_reference.setdefault(
                            geometry_key, volume
                        )
                        if previous_volume != volume:
                            raise AssertionError(
                                f"physical volume changes at floor/region "
                                f"{geometry_key}"
                            )

                        residual = value["balance_used"] / volume
                        local = (value["tx"] - value["s0"]) * value["phi"]
                        radial = value["d_radial"] * value["phi"]
                        axial = area * (
                            value["current_right"] - value["current_left"]
                        ) / volume
                        scatter = -value["q_scatter_consistent"]
                        fission = -value["q_fission_consistent"]
                        source_delta = (
                            value["q_consistent"] - value["q_used"]
                        )
                        physical = (
                            local, radial, axial, scatter, fission, source_delta
                        )
                        arithmetic = residual - sum(physical, Fraction(0))
                        vectors = dict(zip(
                            VECTORS,
                            (residual, *physical, arithmetic),
                            strict=True,
                        ))
                        if residual != sum(
                            (vectors[name] for name in COMPONENTS), Fraction(0)
                        ):
                            raise AssertionError(
                                f"raw scalar cells:{line}: exact ledger closure failed"
                            )

                        index = floor - 1
                        wb = volume * b
                        basis_norm[index] += wb * b
                        for name, item in vectors.items():
                            basis_dot[index][name] += wb * item
                            self_dot[index][name] += volume * item * item
                            residual_dot[index][name] += (
                                volume * residual * item
                            )

                for floor in range(1, floors + 1):
                    index = floor - 1
                    denominator = basis_norm[index]
                    if denominator <= 0:
                        raise AssertionError(
                            f"state {state} floor {floor} group {group}: "
                            "nonpositive exact basis norm"
                        )
                    bd = basis_dot[index]["residual"]
                    residual_perp = (
                        self_dot[index]["residual"] - bd * bd / denominator
                    )
                    if residual_perp < 0:
                        raise AssertionError("negative exact residual norm")
                    results: dict[
                        str, tuple[Fraction, Fraction, Fraction]
                    ] = {}
                    for name in VECTORS:
                        bv = basis_dot[index][name]
                        coefficient = bv / denominator
                        perp_norm = self_dot[index][name] - bv * bv / denominator
                        signed_power = (
                            residual_dot[index][name] - bd * bv / denominator
                        )
                        if perp_norm < 0:
                            raise AssertionError(
                                f"negative exact perpendicular norm for {name}"
                            )
                        results[name] = (
                            coefficient, perp_norm, signed_power
                        )

                    if results["residual"][1] != residual_perp:
                        raise AssertionError("residual moment identity failed")
                    if results["residual"][2] != residual_perp:
                        raise AssertionError("residual signed-power identity failed")
                    if sum(
                        (results[name][0] for name in COMPONENTS), Fraction(0)
                    ) != results["residual"][0]:
                        raise AssertionError("exact coefficient linearity failed")
                    if sum(
                        (results[name][2] for name in COMPONENTS), Fraction(0)
                    ) != residual_perp:
                        raise AssertionError(
                            "exact seven-entry signed-power closure failed"
                        )
                    if sum(
                        (basis_dot[index][name] for name in COMPONENTS),
                        Fraction(0),
                    ) != bd:
                        raise AssertionError("exact raw projected-moment closure failed")
                    if sum(
                        (residual_dot[index][name] for name in COMPONENTS),
                        Fraction(0),
                    ) != self_dot[index]["residual"]:
                        raise AssertionError("exact raw power-moment closure failed")

                    for name in VECTORS:
                        coefficient, perp_norm, signed_power = results[name]
                        write_line(block_stream, (
                            state, floor, group, name, regions, denominator,
                            coefficient, perp_norm, signed_power,
                        ))
                        add_summary(
                            floor_sums, (state, floor), name, regions,
                            perp_norm, signed_power,
                        )
                        add_summary(
                            group_sums, (state, group), name, regions,
                            perp_norm, signed_power,
                        )
                        add_summary(
                            global_sums, (state,), name, regions,
                            perp_norm, signed_power,
                        )

        try:
            extra = next(reader)
        except StopIteration:
            extra = None
        if extra is not None:
            raise AssertionError(
                f"raw scalar cells:{line + 1}: row exceeds declared census"
            )

    write_aggregate(
        output / "floor.tsv", FLOOR_HEADER, floor_sums,
        ((state, floor) for state in STATES for floor in range(1, floors + 1)),
    )
    write_aggregate(
        output / "group.tsv", GROUP_HEADER, group_sums,
        ((state, group) for state in STATES for group in range(1, groups + 1)),
    )
    write_aggregate(
        output / "global.tsv", GLOBAL_HEADER, global_sums,
        ((state,) for state in STATES),
    )


def write_aggregate(
    path: Path,
    header: tuple[str, ...],
    summaries: dict[tuple[int, ...], dict[str, dict[str, int | Fraction]]],
    keys,
) -> None:
    with path.open("x", encoding="ascii", newline="") as stream:
        stream.write("\t".join(header) + "\n")
        for key in keys:
            if key not in summaries:
                raise AssertionError(f"missing independent aggregate key {key}")
            for name in VECTORS:
                row = summaries[key][name]
                write_line(stream, (
                    *key, name, int(row["block_count"]), int(row["count"]),
                    Fraction(row["perp_norm2"]),
                    Fraction(row["signed_power"]),
                ))


def compare_files(expected: Path, actual: Path, label: str) -> None:
    require_regular(actual, label)
    with expected.open("rb") as left, actual.open("rb") as right:
        line = 0
        while True:
            expected_record = left.readline()
            actual_record = right.readline()
            if not expected_record and not actual_record:
                return
            line += 1
            if expected_record != actual_record:
                raise AssertionError(
                    f"{label}:{line}: differs from independent exact replay"
                )


def verify_directory(path: Path, expected: Path, label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory: {path}")
    for name in HEADERS:
        compare_files(expected / name, path / name, f"{label}/{name}")


def compare_directories(left: Path, right: Path, label: str) -> None:
    for name in HEADERS:
        compare_files(left / name, right / name, f"{label}/{name}")


def imported_modules(tree: ast.AST) -> set[str]:
    result: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            result.add(node.module or "")
    return result


def terminal_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def source_contract(reducer: Path) -> None:
    require_regular(reducer, "ledger reducer source")
    source = reducer.read_text(encoding="ascii", errors="strict")
    tree = ast.parse(source, filename=str(reducer))
    imports = {name.split(".", 1)[0] for name in imported_modules(tree)}
    network_or_process = {
        "requests", "urllib", "socket", "http", "ftplib", "subprocess",
    }
    forbidden_imports = imports & network_or_process
    if forbidden_imports:
        raise AssertionError(
            f"ledger reducer has external dependencies: "
            f"{sorted(forbidden_imports)}"
        )

    forbidden_controls = {
        "tol", "atol", "rtol", "tolerance", "alpha", "omega", "epsilon",
        "threshold", "cutoff", "fit", "fitted", "damping", "relaxation",
        "empirical", "calibration", "calibrate", "tuning",
    }
    identifiers: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            identifiers.add(node.id.lower())
        elif isinstance(node, ast.Attribute):
            identifiers.add(node.attr.lower())
        elif isinstance(node, ast.arg):
            identifiers.add(node.arg.lower())
        elif isinstance(node, ast.keyword) and node.arg is not None:
            identifiers.add(node.arg.lower())
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            identifiers.add(node.name.lower())
        elif isinstance(node, ast.Call):
            name = terminal_name(node.func)
            if name in {"isclose", "allclose"}:
                raise AssertionError(
                    f"ledger reducer calls forbidden comparison {name}()"
                )
            if isinstance(node.func, ast.Name) and name in {
                "eval", "exec", "compile",
            }:
                raise AssertionError(f"ledger reducer calls forbidden {name}()")
    controls = identifiers & forbidden_controls
    if controls:
        raise AssertionError(
            f"ledger reducer contains forbidden control identifiers: "
            f"{sorted(controls)}"
        )

    required_tokens = (
        "Fraction", "balance_used", "q_used", "q_consistent",
        "q_scatter_consistent", "q_fission_consistent", "current_left",
        "current_right", "arithmetic", "source_delta", "signed_power",
        *HEADERS,
    )
    for token in required_tokens:
        if token not in source:
            raise AssertionError(
                f"ledger reducer source lacks locked token {token!r}"
            )

    checker_source = Path(__file__).read_text(encoding="ascii", errors="strict")
    checker_tree = ast.parse(checker_source, filename=__file__)
    checker_imports = imported_modules(checker_tree)
    if any("reduce_frozen_scalar_ledger" in name for name in checker_imports):
        raise AssertionError("checker imports the ledger reducer")


def run_reducer(
    reducer: Path, cells: Path, basis: Path, outdir: Path,
) -> bytes:
    outdir.mkdir()
    result = subprocess.run(
        [
            sys.executable, str(reducer.resolve()), str(cells.resolve()),
            str(basis.resolve()), str(outdir.resolve()),
        ],
        capture_output=True,
        timeout=600,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"live ledger reducer failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError("live ledger reducer wrote to stderr")
    try:
        stdout = result.stdout.decode("ascii", errors="strict")
    except UnicodeDecodeError as exc:
        raise AssertionError("live ledger reducer stdout is not ASCII") from exc
    if not stdout.endswith("\n") or "\r" in stdout:
        raise AssertionError("live ledger reducer stdout is not canonical")
    records = stdout.splitlines()
    if len(records) != 1 or re.fullmatch(
        r"FROZEN-SCALAR LEDGER COMPLETE states=2 floors=\d+ "
        r"groups=\d+ regions=\d+ blocks=\d+ vectors=8",
        records[0],
    ) is None:
        raise AssertionError(f"unexpected live ledger reducer stdout: {records}")
    return result.stdout


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit the frozen exact scalar physical ledger."
    )
    parser.add_argument("--cells", type=Path, required=True)
    parser.add_argument("--basis", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    parser.add_argument("--reducer", type=Path, required=True)
    parser.add_argument("--expected-floors", type=int, default=60)
    parser.add_argument("--expected-groups", type=int, default=370)
    parser.add_argument("--expected-regions", type=int, default=8)
    return parser.parse_args()


def main() -> None:
    args = arguments()
    dimensions = (
        args.expected_floors, args.expected_groups, args.expected_regions
    )
    if any(value <= 0 for value in dimensions):
        raise AssertionError(f"invalid declared dimensions: {dimensions}")
    for path, label in (
        (args.cells, "raw scalar cells"),
        (args.basis, "raw rank-one basis"),
        (args.reducer, "ledger reducer source"),
    ):
        require_regular(path, label)
    protected = (args.cells, args.basis, args.reducer)
    before = tuple(digest(path) for path in protected)
    source_contract(args.reducer)
    floors, groups, regions = dimensions
    basis = read_basis(args.basis, groups, regions)

    with tempfile.TemporaryDirectory(prefix="spot-frozen-scalar-ledger-") as tmp:
        root = Path(tmp)
        expected = root / "expected"
        construct_expected(
            args.cells, basis, expected, floors, groups, regions
        )
        verify_directory(args.run_a, expected, "run A")
        verify_directory(args.run_b, expected, "run B")
        compare_directories(args.run_a, args.run_b, "archived A/B")

        stdout_a = run_reducer(
            args.reducer, args.cells, args.basis, root / "live_a"
        )
        stdout_b = run_reducer(
            args.reducer, args.cells, args.basis, root / "live_b"
        )
        if stdout_a != stdout_b:
            raise AssertionError("two live ledger reducer stdout streams differ")
        verify_directory(root / "live_a", expected, "live run A")
        verify_directory(root / "live_b", expected, "live run B")
        compare_directories(root / "live_a", root / "live_b", "live A/B")

    after = tuple(digest(path) for path in protected)
    if before != after:
        raise AssertionError("a frozen ledger input changed during checking")
    print(
        "FROZEN SCALAR LEDGER CHECK PASS: "
        f"states=8,9 floors={floors} groups={groups} regions={regions}; "
        "exact raw seven-entry closure, coefficient linearity, moment-identity "
        "perpendicular norms and signed-power closure; archived and live A/B "
        "byte-identical"
    )


if __name__ == "__main__":
    main()
