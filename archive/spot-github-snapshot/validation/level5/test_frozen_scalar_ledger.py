#!/usr/bin/env python3
"""Isolation and tamper tests for the frozen scalar physical ledger."""

from __future__ import annotations

import csv
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
REDUCER = HERE / "reduce_frozen_scalar_ledger.py"
CHECKER = HERE / "check_frozen_scalar_ledger.py"
TABLES = ("block.tsv", "floor.tsv", "group.tsv", "global.tsv")


def real(value: float) -> str:
    return f"{value:.17e}"


def write_tsv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def fixture(root: Path) -> tuple[Path, Path]:
    states = (8, 9)
    groups = (1, 2)
    regions = (1, 2, 3)
    floors = (1, 2)
    areas = {1: 1.0, 2: 1.5, 3: 2.0}
    dz = {1: 2.0, 2: 3.0}

    basis_rows: list[list[str]] = []
    for state in states:
        for group in groups:
            for region in regions:
                value = (
                    0.3 + 0.07 * region + 0.02 * group
                    + 0.01 * (state - 8) * (region - 2)
                )
                basis_rows.append([
                    str(state), str(group), str(region), real(areas[region]),
                    real(value),
                ])
    basis = root / "raw_basis.tsv"
    write_tsv(
        basis, ["state", "group", "region", "volume", "basis"], basis_rows
    )

    cell_rows: list[list[str]] = []
    for state in states:
        for group in groups:
            for region in regions:
                for floor in floors:
                    volume = areas[region] * dz[floor]
                    phi = (
                        0.4 + 0.03 * group + 0.02 * region
                        + 0.015 * floor + 0.004 * (state - 8)
                    )
                    tx = 0.31 + 0.01 * group + 0.002 * (state - 8)
                    s0 = 0.08 + 0.005 * group + 0.001 * region
                    d_radial = -0.19 + 0.011 * region - 0.003 * group
                    current_left = (
                        -0.025 + 0.002 * floor + 0.001 * region
                        + 0.0003 * group
                    )
                    current_right = current_left + (
                        0.0015 + 0.0002 * region - 0.0001 * floor
                    )
                    q_scatter = 0.012 + 0.001 * group + 0.0004 * region
                    q_fission = 0.021 + 0.0007 * floor + 0.0002 * (state - 8)
                    q_consistent = q_scatter + q_fission
                    q_used = q_consistent + (
                        0.0003 * (region - 2) - 0.00015 * (floor - 1)
                    )
                    local = (tx - s0) * phi
                    radial = d_radial * phi
                    axial = areas[region] * (
                        current_right - current_left
                    ) / volume
                    residual = (
                        local + radial + axial - q_scatter - q_fission
                        + q_consistent - q_used
                        + 1.0e-10 * (state + group + region + floor)
                    )
                    balance_used = volume * residual
                    cell_rows.append([
                        str(state), str(floor), str(group), str(region),
                        real(volume), real(balance_used), real(q_used),
                        real(q_consistent), real(q_scatter), real(q_fission),
                        real(phi), real(tx), real(s0), real(d_radial),
                        real(current_left), real(current_right),
                    ])
    cells = root / "raw_cells.tsv"
    write_tsv(cells, [
        "state", "floor", "group", "region", "volume", "balance_used",
        "q_used", "q_consistent", "q_scatter_consistent",
        "q_fission_consistent", "phi", "tx", "s0", "d_radial",
        "current_left", "current_right",
    ], cell_rows)
    return cells, basis


def isolation_fixture(root: Path) -> tuple[Path, Path]:
    """Nonuniform two-cell ledger with analytically known signed powers."""
    areas = {1: 2.0, 2: 3.0}
    volumes = {1: 1.0, 2: 3.0}
    basis_rows = [
        [str(state), "1", str(region), real(areas[region]), real(1.0)]
        for state in (8, 9) for region in (1, 2)
    ]
    basis = root / "raw_basis.tsv"
    write_tsv(
        basis, ["state", "group", "region", "volume", "basis"], basis_rows
    )
    # Across regions, component differences are respectively
    # +1, -2, +3, -4, +5, +6.  With d=(4,0), W=diag(1,3), and
    # b=(1,1), <Qd,Qc>=3*(c1-c2).  Arithmetic has difference -5.
    # Nonunit area, volume, and flux independently lock d=balance/V,
    # W=volume, local/radial flux products, and axial=area*dJ/volume.
    primitives = {
        1: {
            "balance": 4.0, "q_used": 3.0, "q_consistent": 10.0,
            "q_scatter": 9.0, "q_fission": 1.0, "phi": 2.0,
            "tx": 0.5, "s0": 0.0, "d_radial": 0.0,
            "left": 0.0, "right": 2.0,
        },
        2: {
            "balance": 0.0, "q_used": 10.0, "q_consistent": 11.0,
            "q_scatter": 5.0, "q_fission": 6.0, "phi": 4.0,
            "tx": 0.0, "s0": 0.0, "d_radial": 0.5,
            "left": 0.0, "right": 1.0,
        },
    }
    rows: list[list[str]] = []
    for state in (8, 9):
        for region in (1, 2):
            item = primitives[region]
            rows.append([
                str(state), "1", "1", str(region), real(volumes[region]),
                real(item["balance"]), real(item["q_used"]),
                real(item["q_consistent"]), real(item["q_scatter"]),
                real(item["q_fission"]), real(item["phi"]), real(item["tx"]),
                real(item["s0"]), real(item["d_radial"]), real(item["left"]),
                real(item["right"]),
            ])
    cells = root / "raw_cells.tsv"
    write_tsv(cells, [
        "state", "floor", "group", "region", "volume", "balance_used",
        "q_used", "q_consistent", "q_scatter_consistent",
        "q_fission_consistent", "phi", "tx", "s0", "d_radial",
        "current_left", "current_right",
    ], rows)
    return cells, basis


def environment() -> dict[str, str]:
    result = os.environ.copy()
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    return result


def reduce(cells: Path, basis: Path, output: Path, *, ok: bool = True):
    output.mkdir()
    result = subprocess.run(
        [sys.executable, str(REDUCER), str(cells), str(basis), str(output)],
        text=True, capture_output=True, env=environment(), check=False,
    )
    if ok and result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    if not ok and result.returncode == 0:
        raise AssertionError("reducer unexpectedly accepted a malformed fixture")
    return result


def check(cells: Path, basis: Path, run_a: Path, run_b: Path, *, ok: bool = True):
    result = subprocess.run([
        sys.executable, str(CHECKER),
        "--cells", str(cells), "--basis", str(basis),
        "--run-a", str(run_a), "--run-b", str(run_b),
        "--reducer", str(REDUCER),
        "--expected-floors", "2", "--expected-groups", "2",
        "--expected-regions", "3",
    ], text=True, capture_output=True, env=environment(), check=False)
    if ok and result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    if not ok and result.returncode == 0:
        raise AssertionError("checker unexpectedly accepted a tampered artifact")
    return result


def replace_numeric_field(path: Path, column: str, row_index: int = 0) -> None:
    with path.open("r", encoding="ascii", newline="") as stream:
        rows = list(csv.reader(stream, delimiter="\t", strict=True))
    index = rows[0].index(column)
    value = float(rows[row_index + 1][index])
    rows[row_index + 1][index] = real(math.nextafter(value, math.inf))
    write_tsv(path, rows[0], rows[1:])


class FrozenScalarLedgerTest(unittest.TestCase):
    def test_hand_isolation_locks_all_six_signs_and_arithmetic(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis = isolation_fixture(root)
            output = root / "output"
            reduce(cells, basis, output)
            with (output / "block.tsv").open(
                "r", encoding="ascii", newline=""
            ) as stream:
                rows = list(csv.DictReader(stream, delimiter="\t"))
            expected_power = {
                "residual": 12.0,
                "local": 3.0,
                "radial": -6.0,
                "axial": 9.0,
                "scatter": -12.0,
                "fission": 15.0,
                "source_delta": 18.0,
                "arithmetic": -15.0,
            }
            self.assertEqual(len(rows), 16)
            for row in rows:
                self.assertEqual(
                    float(row["signed_power"]), expected_power[row["vector"]]
                )
                if row["vector"] == "residual":
                    self.assertEqual(float(row["perp_norm2"]), 12.0)

    def test_independent_checker_and_byte_reproduction(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis = fixture(root)
            run_a = root / "run_a"
            run_b = root / "run_b"
            first = reduce(cells, basis, run_a)
            second = reduce(cells, basis, run_b)
            self.assertEqual(first.stdout, second.stdout)
            for name in TABLES:
                self.assertEqual((run_a / name).read_bytes(), (run_b / name).read_bytes())
            result = check(cells, basis, run_a, run_b)
            self.assertIn("FROZEN SCALAR LEDGER CHECK PASS:", result.stdout)

    def test_checker_rejects_derived_one_ulp_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis = fixture(root)
            run_a = root / "run_a"
            run_b = root / "run_b"
            reduce(cells, basis, run_a)
            reduce(cells, basis, run_b)
            replace_numeric_field(run_b / "block.tsv", "signed_power", 7)
            check(cells, basis, run_a, run_b, ok=False)

    def test_checker_rejects_primitive_one_ulp_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis = fixture(root)
            run_a = root / "run_a"
            run_b = root / "run_b"
            reduce(cells, basis, run_a)
            reduce(cells, basis, run_b)
            replace_numeric_field(cells, "q_scatter_consistent", 5)
            check(cells, basis, run_a, run_b, ok=False)

    def test_basis_scaling_preserves_projected_observables(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis = fixture(root)
            original = root / "original"
            scaled = root / "scaled"
            reduce(cells, basis, original)
            with basis.open("r", encoding="ascii", newline="") as stream:
                rows = list(csv.reader(stream, delimiter="\t", strict=True))
            basis_column = rows[0].index("basis")
            for row in rows[1:]:
                row[basis_column] = real(2.0 * float(row[basis_column]))
            scaled_basis = root / "scaled_basis.tsv"
            write_tsv(scaled_basis, rows[0], rows[1:])
            reduce(cells, scaled_basis, scaled)
            for name in ("floor.tsv", "group.tsv", "global.tsv"):
                self.assertEqual((original / name).read_bytes(), (scaled / name).read_bytes())
            with (
                (original / "block.tsv").open("r", encoding="ascii") as left_stream,
                (scaled / "block.tsv").open("r", encoding="ascii") as right_stream,
            ):
                for left, right in zip(
                    csv.DictReader(left_stream, delimiter="\t"),
                    csv.DictReader(right_stream, delimiter="\t"),
                    strict=True,
                ):
                    self.assertEqual(left["perp_norm2"], right["perp_norm2"])
                    self.assertEqual(left["signed_power"], right["signed_power"])
                    self.assertEqual(
                        float(right["basis_norm2"]),
                        4.0 * float(left["basis_norm2"]),
                    )
                    self.assertEqual(
                        float(right["coefficient"]),
                        0.5 * float(left["coefficient"]),
                    )

    def test_reducer_rejects_noncanonical_cell_product(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis = fixture(root)
            with cells.open("r", encoding="ascii", newline="") as stream:
                rows = list(csv.reader(stream, delimiter="\t", strict=True))
            rows[2] = list(rows[1])
            write_tsv(cells, rows[0], rows[1:])
            reduce(cells, basis, root / "bad", ok=False)


if __name__ == "__main__":
    unittest.main()
