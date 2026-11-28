#!/usr/bin/env python3
"""Hand calculation and tamper tests for frozen nested SPOD spaces."""

from __future__ import annotations

import csv
from fractions import Fraction
import importlib.util
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
REDUCER = HERE / "reduce_frozen_nested_space.py"
CHECKER = HERE / "check_frozen_nested_space.py"
DECK = HERE / "rebuild_frozen_spod3_basis.x2m"
CHECKER_SPEC = importlib.util.spec_from_file_location(
    "frozen_nested_checker", CHECKER
)
if CHECKER_SPEC is None or CHECKER_SPEC.loader is None:
    raise RuntimeError("cannot load frozen nested-space checker")
CHECKER_MODULE = importlib.util.module_from_spec(CHECKER_SPEC)
CHECKER_SPEC.loader.exec_module(CHECKER_MODULE)
DERIVED = (
    "basis_equivalence.tsv", "block.tsv", "floor.tsv", "group.tsv",
    "global.tsv",
)
BASIS3_HEADER = (
    "state", "group", "region", "volume", "b1", "b2", "b3",
)
META3_HEADER = (
    "state", "group", "nmode", "nsnap",
    "coeff_1_1", "coeff_1_2", "coeff_1_3",
    "coeff_2_1", "coeff_2_2", "coeff_2_3",
    "coeff_3_1", "coeff_3_2", "coeff_3_3",
    "sigma1", "sigma2", "sigma3", "rec_err", "ortho",
)
ARCHIVED_META_HEADER = (
    "state", "group", "nmode", "nsnap", "coeff_1", "coeff_2",
    "coeff_3", "sigma_1", "sigma_2", "sigma_3", "rec_err", "ortho",
)


def real(value: int | float | Fraction) -> str:
    return f"{float(value):.17e}"


def write_tsv(path: Path, header: tuple[str, ...], rows: list[list[str]]) -> None:
    with path.open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def environment() -> dict[str, str]:
    result = os.environ.copy()
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    return result


def fixture(root: Path) -> tuple[Path, Path, Path, Path, Path]:
    weights = (1, 2, 3, 4)
    residual = (2, -1, 3, 0)
    b1 = (1, 1, 1, 1)
    b2 = (0, 1, 0, -1)
    b3 = (1, 0, -1, 0)

    basis1_rows: list[list[str]] = []
    basis3_rows: list[list[str]] = []
    cell_rows: list[list[str]] = []
    meta3_rows: list[list[str]] = []
    archived_meta_rows: list[list[str]] = []
    for state in (8, 9):
        for region, (weight, value_d, value1, value2, value3) in enumerate(
            zip(weights, residual, b1, b2, b3, strict=True), 1
        ):
            # The archived vector is deliberately sign- and scale-different.
            basis1_rows.append([
                str(state), "1", str(region), real(weight), real(-2 * value1),
            ])
            basis3_rows.append([
                str(state), "1", str(region), real(weight), real(value1),
                real(value2), real(value3),
            ])
            cell_rows.append([
                str(state), "1", "1", str(region), real(weight),
                real(weight * value_d),
            ])
        meta3_rows.append([
            str(state), "1", "3", "3",
            real(1), real(0), real(0),
            real(0), real(1), real(0),
            real(0), real(0), real(1),
            real(3), real(2), real(1), real(0), real(0),
        ])
        archived_meta_rows.append([
            str(state), "1", "1", "3", real(-2), real(0), real(0),
            real(3), real(2), real(1), real(0), real(0),
        ])

    cells = root / "raw_cells.tsv"
    basis1 = root / "archived_basis1.tsv"
    basis3 = root / "raw_basis3.tsv"
    meta3 = root / "group_meta3.tsv"
    archived_meta = root / "archived_pod_meta.tsv"
    write_tsv(cells, (
        "state", "floor", "group", "region", "volume", "balance_used",
    ), cell_rows)
    write_tsv(basis1, (
        "state", "group", "region", "volume", "basis",
    ), basis1_rows)
    write_tsv(basis3, BASIS3_HEADER, basis3_rows)
    write_tsv(meta3, META3_HEADER, meta3_rows)
    write_tsv(archived_meta, ARCHIVED_META_HEADER, archived_meta_rows)
    return cells, basis1, basis3, meta3, archived_meta


def reduce(
    cells: Path, basis1: Path, basis3: Path, meta3: Path, output: Path,
    *, ok: bool = True,
) -> subprocess.CompletedProcess[str]:
    output.mkdir()
    shutil.copyfile(basis3, output / "raw_basis3.tsv")
    shutil.copyfile(meta3, output / "group_meta3.tsv")
    result = subprocess.run(
        [
            sys.executable, str(REDUCER), str(cells), str(basis1),
            str(basis3), str(meta3), str(output),
        ],
        text=True, capture_output=True, check=False, env=environment(),
    )
    if ok and result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    if not ok and result.returncode == 0:
        raise AssertionError("reducer unexpectedly accepted an invalid fixture")
    return result


def check(
    cells: Path, basis1: Path, archived_meta: Path,
    run_a: Path, run_b: Path, *, ok: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [
            sys.executable, str(CHECKER),
            "--reducer", str(REDUCER), "--deck", str(DECK),
            "--cells", str(cells),
            "--basis1", str(basis1), "--archived-meta", str(archived_meta),
            "--run-a", str(run_a), "--run-b", str(run_b),
            "--expected-floors", "1", "--expected-groups", "1",
            "--expected-regions", "4",
        ],
        text=True, capture_output=True, check=False, env=environment(),
    )
    if ok and result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    if not ok and result.returncode == 0:
        raise AssertionError("checker unexpectedly accepted a tampered fixture")
    return result


def rows(path: Path) -> list[list[str]]:
    with path.open("r", encoding="ascii", newline="") as stream:
        return list(csv.reader(stream, delimiter="\t", strict=True))


def replace_numeric(path: Path, column: str, row_index: int = 0) -> None:
    table = rows(path)
    position = table[0].index(column)
    value = float(table[row_index + 1][position])
    table[row_index + 1][position] = real(math.nextafter(value, math.inf))
    write_tsv(path, tuple(table[0]), table[1:])


class FrozenNestedSpaceTest(unittest.TestCase):
    def test_reader_replay_uses_short_xsm_basenames(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            system_dir = root / ("long_artifact_root_" + "x" * 96)
            system_dir.mkdir()
            sys8 = system_dir / "basis8_spod3_system.xsm"
            sys9 = system_dir / "basis9_spod3_system.xsm"
            sys8.write_bytes(b"state-eight\n")
            sys9.write_bytes(b"state-nine\n")
            verifier = root / "fake_reader.py"
            verifier.write_text(
                "#!/usr/bin/env python3\n"
                "from pathlib import Path\n"
                "import sys\n"
                "if any(Path(v).is_absolute() or len(v) > 72 "
                "for v in sys.argv[1:3]):\n"
                "    raise SystemExit(9)\n"
                "if Path(sys.argv[1]).read_bytes() != b'state-eight\\n':\n"
                "    raise SystemExit(10)\n"
                "if Path(sys.argv[2]).read_bytes() != b'state-nine\\n':\n"
                "    raise SystemExit(11)\n"
                "out = Path(sys.argv[3])\n"
                "(out / 'seen.tsv').write_text("
                "sys.argv[1] + '\\t' + sys.argv[2] + '\\n', "
                "encoding='ascii')\n"
                "print('SHORT XSM PATHS')\n",
                encoding="ascii",
            )
            verifier.chmod(0o755)
            outdir = root / "reader_output"
            stdout = CHECKER_MODULE.run_reader(
                verifier, sys8, sys9, outdir
            )
            self.assertEqual(stdout, b"SHORT XSM PATHS\n")
            self.assertEqual(
                (outdir / "seen.tsv").read_text(encoding="ascii"),
                "basis8_spod3_system.xsm\tbasis9_spod3_system.xsm\n",
            )
            self.assertEqual(sys8.read_bytes(), b"state-eight\n")
            self.assertEqual(sys9.read_bytes(), b"state-nine\n")

    def test_nonuniform_hand_energy_sign_scale_and_checker(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, archived_meta = fixture(root)
            run_a, run_b = root / "run_a", root / "run_b"
            first = reduce(cells, basis1, basis3, meta3, run_a)
            second = reduce(cells, basis1, basis3, meta3, run_b)
            self.assertEqual(first.stdout, second.stdout)
            for name in (*DERIVED, "raw_basis3.tsv", "group_meta3.tsv"):
                self.assertEqual(
                    (run_a / name).read_bytes(), (run_b / name).read_bytes()
                )

            with (run_a / "block.tsv").open(
                "r", encoding="ascii", newline=""
            ) as stream:
                block = list(csv.DictReader(stream, delimiter="\t"))
            self.assertEqual(len(block), 2)
            expected = {
                "total_norm2": Fraction(33),
                "in_b1_norm2": Fraction(81, 10),
                "added_b2_norm2": Fraction(1, 140),
                "added_b3_norm2": Fraction(5329, 700),
                "outside_b3_norm2": Fraction(432, 25),
            }
            for row in block:
                for name, value in expected.items():
                    self.assertEqual(row[name], real(value))
            checked = check(cells, basis1, archived_meta, run_a, run_b)
            self.assertTrue(
                checked.stdout.startswith("FROZEN NESTED SPACE CHECK PASS:")
            )

    def test_span_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, _ = fixture(root)
            table = rows(basis1)
            position = table[0].index("basis")
            table[2][position] = real(-3)
            write_tsv(basis1, tuple(table[0]), table[1:])
            reduce(cells, basis1, basis3, meta3, root / "bad", ok=False)

    def test_singular_exact_gram_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, _ = fixture(root)
            table = rows(basis3)
            b1 = table[0].index("b1")
            b2 = table[0].index("b2")
            b3 = table[0].index("b3")
            for row in table[1:]:
                row[b3] = real(float(row[b1]) + float(row[b2]))
            write_tsv(basis3, tuple(table[0]), table[1:])
            reduce(cells, basis1, basis3, meta3, root / "bad", ok=False)

    def test_checker_rejects_derived_one_ulp_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, archived_meta = fixture(root)
            run_a, run_b = root / "run_a", root / "run_b"
            reduce(cells, basis1, basis3, meta3, run_a)
            reduce(cells, basis1, basis3, meta3, run_b)
            replace_numeric(run_a / "block.tsv", "added_b3_norm2")
            replace_numeric(run_b / "block.tsv", "added_b3_norm2")
            check(cells, basis1, archived_meta, run_a, run_b, ok=False)

    def test_checker_rejects_two_sided_valid_real32_basis_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, archived_meta = fixture(root)
            run_a, run_b = root / "run_a", root / "run_b"
            reduce(cells, basis1, basis3, meta3, run_a)
            reduce(cells, basis1, basis3, meta3, run_b)
            for run in (run_a, run_b):
                table = rows(run / "raw_basis3.tsv")
                position = table[0].index("b2")
                table[1][position] = real(1.0)
                write_tsv(
                    run / "raw_basis3.tsv", tuple(table[0]), table[1:]
                )
            check(cells, basis1, archived_meta, run_a, run_b, ok=False)

    def test_checker_rejects_archived_sigma_bit_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, archived_meta = fixture(root)
            run_a, run_b = root / "run_a", root / "run_b"
            reduce(cells, basis1, basis3, meta3, run_a)
            reduce(cells, basis1, basis3, meta3, run_b)
            replace_numeric(archived_meta, "sigma_3")
            check(cells, basis1, archived_meta, run_a, run_b, ok=False)

    def test_prefix_preserving_basis_transform_is_invariant(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cells, basis1, basis3, meta3, archived_meta = fixture(root)
            original = root / "original"
            reduce(cells, basis1, basis3, meta3, original)

            table = rows(basis3)
            column1 = table[0].index("b1")
            column2 = table[0].index("b2")
            column3 = table[0].index("b3")
            for row in table[1:]:
                b1 = float(row[column1])
                b2 = float(row[column2])
                b3 = float(row[column3])
                # This upper-triangular change preserves span(B1),
                # span(B1,B2), and span(B1,B2,B3) exactly.
                row[column2] = real(b1 + 2.0 * b2)
                row[column3] = real(b1 + b2 - 3.0 * b3)
            transformed_basis = root / "transformed_basis3.tsv"
            write_tsv(transformed_basis, tuple(table[0]), table[1:])

            transformed_a = root / "transformed_a"
            transformed_b = root / "transformed_b"
            reduce(cells, basis1, transformed_basis, meta3, transformed_a)
            reduce(cells, basis1, transformed_basis, meta3, transformed_b)
            for name in DERIVED:
                self.assertEqual(
                    (original / name).read_bytes(),
                    (transformed_a / name).read_bytes(),
                )
            checked = check(
                cells, basis1, archived_meta, transformed_a, transformed_b
            )
            self.assertTrue(
                checked.stdout.startswith("FROZEN NESTED SPACE CHECK PASS:")
            )


if __name__ == "__main__":
    unittest.main()
