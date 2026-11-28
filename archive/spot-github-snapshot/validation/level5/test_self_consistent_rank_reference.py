#!/usr/bin/env python3
"""Pure-local tests for the frozen rank/OpenMC reference comparison.

The fixtures are complete one-row tables, but deliberately tiny in meaning:
three floors and four fuel cells per floor.  No test starts OpenMC, Dragon, or
the Ganlib verifier.
"""

from __future__ import annotations

import csv
import importlib.util
import io
from pathlib import Path
import struct
import sys
import tempfile
import types
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import check_self_consistent_rank_reference as checker
import reduce_self_consistent_rank_reference as reducer


SOURCE = HERE / "raw_xsm_rank_reference.f90"
SPORATE_SOURCE = HERE.parents[1] / "src" / "SPORATE.f90"
EXTRACTOR = HERE / "extract_openmc_rank_reference.py"
REDUCER = HERE / "reduce_self_consistent_rank_reference.py"


def f32(value: float) -> float:
    return float(struct.unpack(">f", struct.pack(">f", value))[0])


def bits32(value: float) -> str:
    return struct.pack(">f", f32(value)).hex().upper()


def bits64(value: float) -> str:
    return struct.pack(">d", value).hex().upper()


def decimal(value: float) -> str:
    return f"{value:.17e}"


def add_left(values: list[float]) -> float:
    total = 0.0
    for value in values:
        total += value
    return total


def encode_row(header: tuple[str, ...], row: dict[str, str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(header)
    writer.writerow([row[name] for name in header])
    return stream.getvalue().encode("ascii")


def put_f32(row: dict[str, str], name: str, value: float) -> None:
    rounded = f32(value)
    row[name] = decimal(rounded)
    row[f"{name}_f32_hex"] = bits32(rounded)


def put_f64(row: dict[str, str], name: str, value: float) -> None:
    row[name] = decimal(value)
    row[f"{name}_f64_hex"] = bits64(value)


def floor_rates(cell_rates: list[float]) -> list[float]:
    return [
        ((cell_rates[offset] + cell_rates[offset + 1])
         + cell_rates[offset + 2]) + cell_rates[offset + 3]
        for offset in (0, 4, 8)
    ]


def spod_table(*, keff: float,
               cells: tuple[float, ...] = tuple(range(1, 13))) -> bytes:
    if len(cells) != 12:
        raise ValueError("fixture requires twelve cells")
    cell_rates = [float(value) for value in cells]
    rates = floor_rates(cell_rates)
    total = (rates[0] + rates[1]) + rates[2]
    cell_total = add_left(cell_rates)
    row: dict[str, str] = {}
    for name, value in (
        ("keff", keff),
        ("global_balance", 2.0e-7),
        ("global_balance_max", 4.0e-7),
        ("phi_min", 0.125),
        ("negative_mass", 0.0),
        ("min_active_flux", 0.0625),
    ):
        put_f32(row, name, value)
    row.update({
        "nonpositive_count": "0",
        "active_scalar_count": "177600",
        "fission_group_count": "370",
    })
    put_f64(row, "total_rate", total)
    for index, rate in enumerate(rates, start=1):
        put_f64(row, f"rate{index}", rate)
        put_f64(row, f"fraction{index}", rate / total)
    put_f64(row, "cell_total_rate", cell_total)
    for name, rate in zip(reducer.CELL_RATE_NAMES, cell_rates, strict=True):
        put_f64(row, name, rate)
    for name, rate in zip(
            reducer.CELL_FRACTION_NAMES, cell_rates, strict=True):
        put_f64(row, name, rate / cell_total)
    return encode_row(reducer.SPOD_HEADER, row)


def reference_table(
        *, cells: tuple[float, ...] = tuple(2 * value for value in range(1, 13)),
        keff: float = 1.25, keff_std: float = 0.001) -> bytes:
    if len(cells) != 12:
        raise ValueError("fixture requires twelve cells")
    cell_rates = [float(value) for value in cells]
    rates = floor_rates(cell_rates)
    total = (rates[0] + rates[1]) + rates[2]
    cell_total = add_left(cell_rates)
    sigma = 1.0e5 * keff_std / (keff * keff)
    row: dict[str, str] = {}
    for name, value in (
        ("keff", keff),
        ("keff_std", keff_std),
        ("sigma_rho_pcm", sigma),
        ("total_rate", total),
    ):
        put_f64(row, name, value)
    for index, rate in enumerate(rates, start=1):
        put_f64(row, f"rate{index}", rate)
        put_f64(row, f"fraction{index}", rate / total)
    put_f64(row, "cell_total_rate", cell_total)
    for name, rate in zip(reducer.CELL_RATE_NAMES, cell_rates, strict=True):
        put_f64(row, name, rate)
    for name, rate in zip(
            reducer.CELL_FRACTION_NAMES, cell_rates, strict=True):
        put_f64(row, name, rate / cell_total)
    return encode_row(reducer.REFERENCE_HEADER, row)


def mutate(raw: bytes, column: str, value: str) -> bytes:
    records = list(csv.reader(raw.decode("ascii").splitlines(), delimiter="\t"))
    records[1][records[0].index(column)] = value
    return ("\n".join("\t".join(record) for record in records) + "\n").encode(
        "ascii"
    )


def mutate_f64(raw: bytes, column: str, value: float) -> bytes:
    changed = mutate(raw, column, decimal(value))
    return mutate(changed, f"{column}_f64_hex", bits64(value))


def write_inputs(root: Path) -> dict[str, Path]:
    paths = {
        "reference": root / "reference.tsv",
        "rank1_a": root / "rank1_a.tsv",
        "rank1_b": root / "rank1_b.tsv",
        "rank2_a": root / "rank2_a.tsv",
        "rank2_b": root / "rank2_b.tsv",
    }
    paths["reference"].write_bytes(reference_table())
    rank1 = spod_table(keff=1.20)
    rank2 = spod_table(keff=1.30, cells=tuple(range(12, 0, -1)))
    paths["rank1_a"].write_bytes(rank1)
    paths["rank1_b"].write_bytes(rank1)
    paths["rank2_a"].write_bytes(rank2)
    paths["rank2_b"].write_bytes(rank2)
    return paths


def reduce_fixture(paths: dict[str, Path], output: Path) -> None:
    reducer.reduce(
        paths["reference"], paths["rank1_a"], paths["rank1_b"],
        paths["rank2_a"], paths["rank2_b"], output,
    )


def load_extractor_without_openmc() -> types.ModuleType:
    """Load the extractor with a harmless import stub for pure writer tests."""
    stub = types.ModuleType("openmc")
    stub.CellFilter = type("CellFilter", (), {})
    spec = importlib.util.spec_from_file_location(
        "_rank_reference_extractor_test", EXTRACTOR
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load extractor module")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"openmc": stub}):
        spec.loader.exec_module(module)
    return module


class SelfConsistentRankReferenceTest(unittest.TestCase):
    def test_happy_path_six_tables_are_byte_identical(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-happy-") as tmp:
            root = Path(tmp)
            paths = write_inputs(root)
            output = root / "results"
            reduce_fixture(paths, output)
            expected = checker.expected_tables(
                paths["reference"], paths["rank1_a"], paths["rank2_a"]
            )
            self.assertEqual(set(expected), set(checker.RESULT_FILES))
            self.assertEqual(
                {path.name for path in output.iterdir()}, set(checker.RESULT_FILES)
            )
            for name in checker.RESULT_FILES:
                with self.subTest(table=name):
                    self.assertEqual((output / name).read_bytes(), expected[name])

    def test_a_b_mismatch_is_rejected_before_reduction(self) -> None:
        for branch, message in (
            ("rank1_b", "rank-1 A/B extracted observables differ"),
            ("rank2_b", "rank-2 A/B extracted observables differ"),
        ):
            with self.subTest(branch=branch), tempfile.TemporaryDirectory(
                    prefix="spot-rank-reference-replica-") as tmp:
                root = Path(tmp)
                paths = write_inputs(root)
                paths[branch].write_bytes(paths[branch].read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, message):
                    reduce_fixture(paths, root / "results")
                self.assertFalse((root / "results").exists())

    def test_nan_and_infinity_are_rejected(self) -> None:
        cases = (
            ("candidate NaN", spod_table(keff=1.20), "phi_min", "nan",
             reducer.load_spod, checker.read_candidate),
            ("reference infinity", reference_table(), "cell_rate_2_3", "inf",
             reducer.load_reference, checker.read_reference),
        )
        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-finite-") as tmp:
            root = Path(tmp)
            for label, raw, column, poison, first, second in cases:
                with self.subTest(case=label):
                    path = root / f"{label.replace(' ', '_')}.tsv"
                    path.write_bytes(mutate(raw, column, poison))
                    for loader in (first, second):
                        with self.subTest(loader=loader.__module__):
                            with self.assertRaisesRegex(ValueError, "non-finite"):
                                loader(path)

    def test_binary32_and_binary64_hex_tampering_is_rejected(self) -> None:
        cases = (
            ("binary32", spod_table(keff=1.20), "keff_f32_hex", "00000000",
             reducer.load_spod, checker.read_candidate),
            ("binary64", reference_table(), "cell_rate_3_4_f64_hex",
             "0000000000000000", reducer.load_reference,
             checker.read_reference),
        )
        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-hex-") as tmp:
            root = Path(tmp)
            for label, raw, column, poison, first, second in cases:
                path = root / f"{label}.tsv"
                path.write_bytes(mutate(raw, column, poison))
                for loader in (first, second):
                    with self.subTest(case=label, loader=loader.__module__):
                        with self.assertRaisesRegex(
                                ValueError, "mismatch|decimal/binary"):
                            loader(path)

    def test_census_and_fixed_order_closure_are_enforced(self) -> None:
        cases = (
            ("active census", mutate(
                spod_table(keff=1.20), "active_scalar_count", "177599"),
             reducer.load_spod, checker.read_candidate, "census|active scalar"),
            ("floor add3", mutate_f64(
                spod_table(keff=1.20), "total_rate", 79.0),
             reducer.load_spod, checker.read_candidate, "total rate|rates do not close"),
            ("cell add12", mutate_f64(
                reference_table(), "cell_total_rate", 157.0),
             reducer.load_reference, checker.read_reference,
             "fuel-cell total|fuel-cell rates do not close"),
            ("sigma closure", mutate_f64(
                reference_table(), "sigma_rho_pcm", 65.0),
             reducer.load_reference, checker.read_reference, "sigma"),
        )
        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-closure-") as tmp:
            root = Path(tmp)
            for label, raw, first, second, message in cases:
                path = root / f"{label.replace(' ', '_')}.tsv"
                path.write_bytes(raw)
                for loader in (first, second):
                    with self.subTest(case=label, loader=loader.__module__):
                        with self.assertRaisesRegex(ValueError, message):
                            loader(path)

    def test_three_by_four_cell_ordering_is_floor_major(self) -> None:
        extractor = load_extractor_without_openmc()
        cells = [float(100 * floor + cell)
                 for floor in range(1, 4) for cell in range(1, 5)]
        rates = floor_rates(cells)
        total = (rates[0] + rates[1]) + rates[2]
        cell_total = add_left(cells)
        data = {
            "keff": 1.25,
            "keff_std": 0.001,
            "sigma_rho_pcm": 64.0,
            "total_rate": total,
            "cell_total_rate": cell_total,
            "rates": rates,
            "fractions": [value / total for value in rates],
            "cell_rates": cells,
            "cell_fractions": [value / cell_total for value in cells],
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-order-") as tmp:
            root = Path(tmp)
            extracted = root / "openmc.tsv"
            extractor.write_table(extracted, data)
            records = list(csv.reader(
                extracted.read_text().splitlines(), delimiter="\t"
            ))
            header, row = records
            self.assertEqual(tuple(header), reducer.REFERENCE_HEADER)
            rate_columns = tuple(name for name in header
                                 if name.startswith("cell_rate_")
                                 and not name.endswith("_f64_hex"))
            self.assertEqual(rate_columns, reducer.CELL_RATE_NAMES)
            self.assertEqual(
                [float(row[header.index(name)]) for name in rate_columns], cells
            )

            paths = write_inputs(root)
            output = root / "results"
            reduce_fixture(paths, output)
            observations = list(csv.DictReader(
                (output / "fuel_cell_observables.tsv").read_text().splitlines(),
                delimiter="\t",
            ))
            expected_coordinates = [
                (source, rank, str(floor), str(cell))
                for source, rank in (("openmc", "NA"), ("spod", "1"),
                                     ("spod", "2"))
                for floor in range(1, 4) for cell in range(1, 5)
            ]
            actual_coordinates = [
                (row0["source"], row0["rank"], row0["floor"],
                 row0["fuel_cell"]) for row0 in observations
            ]
            self.assertEqual(actual_coordinates, expected_coordinates)

    def test_all_four_pareto_classifications(self) -> None:
        cases = (
            ((1.0, 2.0, 3.0), (1.0, 2.0, 3.0), "RANK2-CENTRAL-EQUAL"),
            ((3.0, 3.0, 3.0), (2.0, 3.0, 1.0),
             "RANK2-CENTRAL-PARETO-IMPROVES"),
            ((1.0, 2.0, 1.0), (2.0, 2.0, 3.0),
             "RANK2-CENTRAL-PARETO-WORSE"),
            ((1.0, 2.0, 3.0), (0.5, 3.0, 2.0),
             "RANK2-CENTRAL-TRADEOFF"),
        )
        for first, second, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(reducer.classification(first, second), expected)
                self.assertEqual(checker.classify(first, second), expected)

    def test_each_published_result_table_detects_byte_tampering(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-results-") as tmp:
            root = Path(tmp)
            paths = write_inputs(root)
            output = root / "results"
            reduce_fixture(paths, output)
            expected = checker.expected_tables(
                paths["reference"], paths["rank1_a"], paths["rank2_a"]
            )
            for name in checker.RESULT_FILES:
                with self.subTest(table=name):
                    path = output / name
                    original = path.read_bytes()
                    path.write_bytes(original + b"#tamper\n")
                    with self.assertRaisesRegex(ValueError, "not byte-identical"):
                        checker.compare_file(path, expected[name], name)
                    path.write_bytes(original)
                    checker.compare_file(path, expected[name], name)

    def test_static_no_threshold_no_solver_no_mutation_contract(self) -> None:
        checker.verify_static_contract(
            SOURCE, SPORATE_SOURCE, EXTRACTOR, REDUCER
        )
        source_text = SOURCE.read_text(encoding="utf-8", errors="strict")
        sporate_text = SPORATE_SOURCE.read_text(
            encoding="utf-8", errors="strict"
        )
        extractor_text = EXTRACTOR.read_text(encoding="utf-8", errors="strict")
        reducer_text = REDUCER.read_text(encoding="utf-8", errors="strict")
        self.assertIn("openmc.StatePoint", extractor_text)
        for token in (
            "autolink=False", "verify_xml_semantics(directory)",
            "statepoint.n_realizations", "statepoint.seed",
            'tally.estimator != "tracklength"',
            'tally.nuclides != ["total"]',
        ):
            self.assertIn(token, extractor_text)
        self.assertIn(
            "total_rate=total_rate+rate(isnap)",
            source_text.replace(" ", ""),
        )
        self.assertIn(
            "total_rate=total_rate+rate(isnap)",
            sporate_text.replace(" ", ""),
        )
        self.assertNotIn("openmc.run", extractor_text.lower())
        self.assertNotIn("subprocess", extractor_text.lower())
        self.assertNotIn("subprocess", reducer_text.lower())

        with tempfile.TemporaryDirectory(prefix="spot-rank-reference-static-") as tmp:
            root = Path(tmp)
            bad_threshold = root / "extractor_threshold.py"
            bad_threshold.write_text(
                extractor_text + "\nERROR_WEIGHT = 1.0e-3\n", encoding="utf-8"
            )
            bad_openmc_run = root / "extractor_run.py"
            bad_openmc_run.write_text(
                extractor_text + "\nopenmc.run()\n", encoding="utf-8"
            )
            bad_solver = root / "source_solver.f90"
            bad_solver.write_text(
                source_text + "\ncall SPOLEAK(dummy)\n", encoding="utf-8"
            )
            bad_mutation = root / "source_mutation.f90"
            bad_mutation.write_text(
                source_text + "\ncall LCMPUT(dummy)\n", encoding="utf-8"
            )
            bad_sporate = root / "SPORATE_missing_loop.f90"
            bad_sporate.write_text(
                sporate_text.replace("do igr=1,ngrp", "do igr=2,ngrp", 1),
                encoding="utf-8",
            )
            mutations = (
                ("threshold", SOURCE, SPORATE_SOURCE, bad_threshold, REDUCER,
                 "accuracy control"),
                ("OpenMC run", SOURCE, SPORATE_SOURCE, bad_openmc_run, REDUCER,
                 "run or subprocess"),
                ("solver", bad_solver, SPORATE_SOURCE, EXTRACTOR, REDUCER,
                 "solver call"),
                ("mutation", bad_mutation, SPORATE_SOURCE, EXTRACTOR, REDUCER,
                 "mutation call"),
                ("SPORATE order", SOURCE, bad_sporate, EXTRACTOR, REDUCER,
                 "production SPORATE contract token missing"),
            )
            for label, source, sporate, extractor, reduce_source, message in mutations:
                with self.subTest(forbidden=label):
                    with self.assertRaisesRegex(ValueError, message):
                        checker.verify_static_contract(
                            source, sporate, extractor, reduce_source
                        )


if __name__ == "__main__":
    unittest.main()
