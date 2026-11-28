#!/usr/bin/env python3
"""No-Dragon tests for the raw trajectory reconstruction audit."""

from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import check_raw_xsm_trajectory as target


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECKER = HERE / "check_raw_xsm_trajectory.py"
READER = HERE / "raw_xsm_trajectory.f90"
SPOCONV = ROOT / "src" / "SPOCONV.f90"
PROTOCOL = HERE / "self_consistent_rank_trajectory_protocol.md"
PROTOCOL_LOCK = HERE / "self_consistent_rank_trajectory_protocol.sha256"


def exact(value: float) -> target.ExactFloat:
    decimal = format(value, ".17e")
    bits = target.bits_of(value)
    return target.ExactFloat(decimal, value, bits, f"{bits:016X}")


def reader_fixture() -> tuple[bytes, bytes, tuple[target.PairRow, ...]]:
    values = {
        "k_current": 1.0,
        "k_previous": 1.0,
        "leak_delta": 1.0,
        "leak_scale_current": 2.0,
        "leak_scale_previous": 1.0,
        "leak_scale": 2.0,
        "dot_cp": 4.0,
        "norm_current2": 4.0,
        "norm_previous2": 4.0,
        "scale_current": 1.0,
        "residual2": 1.0,
        "stored_r_rho": 0.0,
        "rebuilt_r_rho": 0.0,
        "stored_r_leak": 0.5,
        "rebuilt_r_leak": 0.5,
        "stored_r_phi": 0.5,
        "rebuilt_r_phi": 0.5,
    }
    text_rows: list[list[str]] = []
    parsed_rows: list[target.PairRow] = []
    for state in range(1, 10):
        fields = {name: exact(values[name]) for name in target.FLOAT_FIELDS}
        parsed_rows.append(target.PairRow(state - 1, state, 24, fields))
        row = [str(state - 1), str(state), "24"]
        for name in target.FLOAT_FIELDS:
            row.extend((fields[name].decimal, fields[name].hexadecimal))
        text_rows.append(row)
    table = target.encode_tsv(target.TABLE_HEADER, text_rows)
    table_lines = table.decode("ascii").splitlines()[1:]
    stdout_lines = ["RAWTRAJECTORY DIMS 10 9 3 370"]
    stdout_lines.extend(f"RAWTRAJECTORY ROW\t{line}" for line in table_lines)
    stdout_lines.append("RAWTRAJECTORY COMPLETE")
    stdout = ("\n".join(stdout_lines) + "\n").encode("ascii")
    return stdout, table, tuple(parsed_rows)


def mutate_table(
    raw: bytes,
    column: str,
    decimal: str,
    hexadecimal: str,
    *,
    row: int = 1,
) -> bytes:
    records = list(csv.reader(raw.decode("ascii").splitlines(), delimiter="\t"))
    index = records[0].index(f"{column}_decimal")
    records[row][index] = decimal
    records[row][index + 1] = hexadecimal
    return ("\n".join("\t".join(record) for record in records) + "\n").encode(
        "ascii"
    )


def mutate_integer(raw: bytes, column: str, value: int, *, row: int = 1) -> bytes:
    records = list(csv.reader(raw.decode("ascii").splitlines(), delimiter="\t"))
    index = records[0].index(column)
    records[row][index] = str(value)
    return ("\n".join("\t".join(record) for record in records) + "\n").encode(
        "ascii"
    )


def publication_row(state: int, vector: tuple[float, float, float]) -> target.PairRow:
    fields = {
        f"stored_r_{component}": exact(value)
        for component, value in zip(target.COMPONENTS, vector)
    }
    return target.PairRow(state - 1, state, 24, fields)


class RawTrajectoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.reader_source = READER.read_text(encoding="ascii")
        cls.spoconv_source = SPOCONV.read_text(encoding="ascii")
        cls.stdout, cls.table, cls.fixture_rows = reader_fixture()

    def test_frozen_sources_and_protocol_pass_static_contract(self) -> None:
        target.protocol_contract(PROTOCOL, PROTOCOL_LOCK)
        target.reader_source_contract(READER)
        target.spoconv_source_contract(SPOCONV)

    def test_static_cli_passes(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-B",
                str(CHECKER),
                "--static-only",
                "--source",
                str(READER),
                "--spoconv-source",
                str(SPOCONV),
                "--protocol",
                str(PROTOCOL),
                "--protocol-lock",
                str(PROTOCOL_LOCK),
            ],
            check=False,
            capture_output=True,
            text=True,
            env={"PYTHONDONTWRITEBYTECODE": "1"},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout, "RAW-XSM-TRAJECTORY-STATIC PASS\n")
        self.assertEqual(completed.stderr, "")

    def test_reader_rejects_write_solve_precision_and_kernel_mutations(self) -> None:
        mutations = {
            "writable LCMOP": self.reader_source.replace(
                "call LCMOP(root,trim(trace_path),2,2,0)",
                "call LCMOP(root,trim(trace_path),1,1,0)",
                1,
            ),
            "XSM mutation": self.reader_source.replace(
                "call LCMCL(root,1)",
                "call LCMPUT(root,'BAD',1,1,pair_index)\n  call LCMCL(root,1)",
                1,
            ),
            "transport call": self.reader_source.replace(
                "call LCMCL(root,1)", "call SPOCONV()\n  call LCMCL(root,1)", 1
            ),
            "binary64 flux input": self.reader_source.replace(
                "real(real32), allocatable :: phi_c(:),phi_p(:)",
                "real(real64), allocatable :: phi_c(:),phi_p(:)",
                1,
            ),
            "changed multiply order": self.reader_source.replace(
                "dot_cp=dot_cp+weight*value_c*value_p",
                "dot_cp=dot_cp+weight*value_p*value_c",
                1,
            ),
            "classification": self.reader_source.replace(
                "implicit none", "implicit none\n  logical :: gate", 1
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-raw-trajectory-source-") as tmp:
            root = Path(tmp)
            for label, source in mutations.items():
                with self.subTest(label=label):
                    path = root / f"{label.replace(' ', '_')}.f90"
                    path.write_text(source, encoding="ascii")
                    with self.assertRaises(AssertionError):
                        target.reader_source_contract(path)

    def test_exact_frozen_geometry_rejects_stable_wrong_dimensions(self) -> None:
        mutations = {
            "seven regions": self.reader_source.replace(
                "expected_regions=8", "expected_regions=7", 1
            ),
            "nine regions": self.reader_source.replace(
                "expected_regions=8", "expected_regions=9", 1
            ),
            "thirteen unknowns": self.reader_source.replace(
                "expected_unknowns=14", "expected_unknowns=13", 1
            ),
            "fifteen unknowns": self.reader_source.replace(
                "expected_unknowns=14", "expected_unknowns=15", 1
            ),
            "twenty-three active": self.reader_source.replace(
                "expected_active_cells=24", "expected_active_cells=23", 1
            ),
            "twenty-five active": self.reader_source.replace(
                "expected_active_cells=24", "expected_active_cells=25", 1
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-raw-geometry-") as tmp:
            root = Path(tmp)
            for label, source in mutations.items():
                with self.subTest(label=label):
                    path = root / f"{label.replace(' ', '_')}.f90"
                    path.write_text(source, encoding="ascii")
                    with self.assertRaises(AssertionError):
                        target.reader_source_contract(path)
        for active in (23, 25):
            with self.subTest(active=active):
                table = mutate_integer(self.table, "active_cells", active)
                with self.assertRaisesRegex(AssertionError, "active-cell count"):
                    target.parse_table(table, f"active-{active}")

    def test_spoconv_reference_kernel_mutation_is_rejected(self) -> None:
        mutation = self.spoconv_source.replace(
            "norm_c2=norm_c2+weight*value_c*value_c",
            "norm_c2=norm_c2+weight*value_c*value_p",
            1,
        )
        with tempfile.TemporaryDirectory(prefix="spot-spoconv-source-") as tmp:
            path = Path(tmp) / "SPOCONV.f90"
            path.write_text(mutation, encoding="ascii")
            with self.assertRaises(AssertionError):
                target.spoconv_source_contract(path)

    def test_protocol_content_and_lock_are_a_pair(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-trajectory-protocol-") as tmp:
            root = Path(tmp)
            protocol = root / "protocol.md"
            lock = root / "protocol.sha256"
            protocol.write_bytes(PROTOCOL.read_bytes())
            lock.write_bytes(PROTOCOL_LOCK.read_bytes())
            target.protocol_contract(protocol, lock)
            protocol.write_bytes(protocol.read_bytes() + b" ")
            with self.assertRaises(AssertionError):
                target.protocol_contract(protocol, lock)
            mutated = PROTOCOL.read_bytes().replace(b"Residual trajectory", b"Residual  trajectory", 1)
            protocol.write_bytes(mutated)
            lock.write_text(
                f"{hashlib.sha256(mutated).hexdigest()}  "
                f"{target.PROTOCOL_LOCK_PATH}\n",
                encoding="ascii",
            )
            with self.assertRaises(AssertionError):
                target.protocol_contract(protocol, lock)

    def test_reader_table_and_stdout_round_trip_exactly(self) -> None:
        evidence = target.parse_reader_evidence(self.stdout, self.table, "fixture")
        self.assertEqual(len(evidence.rows), 9)
        self.assertEqual(evidence.rows, self.fixture_rows)
        for row in evidence.rows:
            for component in target.COMPONENTS:
                self.assertEqual(
                    row.fields[f"stored_r_{component}"].bits,
                    row.fields[f"rebuilt_r_{component}"].bits,
                )

        padded = mutate_table(
            self.table,
            "k_current",
            " " + format(1.0, ".17e"),
            f"{target.bits_of(1.0):016X}",
        )
        self.assertEqual(len(target.parse_table(padded, "padded")), 9)

    def test_decimal_hex_and_stored_rebuilt_mismatches_are_rejected(self) -> None:
        wrong_decimal_bits = mutate_table(
            self.table,
            "k_current",
            format(1.0, ".17e"),
            f"{target.bits_of(2.0):016X}",
        )
        wrong_stored = mutate_table(
            self.table,
            "stored_r_phi",
            format(0.25, ".17e"),
            f"{target.bits_of(0.25):016X}",
        )
        lowercase = self.table.replace(
            f"{target.bits_of(0.5):016X}".encode("ascii"),
            f"{target.bits_of(0.5):016x}".encode("ascii"),
            1,
        )
        for label, table in {
            "decimal/hex": wrong_decimal_bits,
            "stored/rebuilt": wrong_stored,
            "lowercase hex": lowercase,
        }.items():
            with self.subTest(label=label):
                with self.assertRaises(AssertionError):
                    target.parse_table(table, label)

    def test_primitive_formulas_are_rechecked_bitwise(self) -> None:
        wrong_scale = mutate_table(
            self.table,
            "scale_current",
            format(2.0, ".17e"),
            f"{target.bits_of(2.0):016X}",
        )
        wrong_phi = mutate_table(
            self.table,
            "rebuilt_r_phi",
            format(0.25, ".17e"),
            f"{target.bits_of(0.25):016X}",
        )
        for label, table in {"scale": wrong_scale, "shape": wrong_phi}.items():
            with self.subTest(label=label):
                with self.assertRaises(AssertionError):
                    target.parse_table(table, label)

    def test_stdout_must_be_an_exact_projection_of_the_table(self) -> None:
        mutation = self.stdout.replace(
            b"RAWTRAJECTORY ROW\t0\t1", b"RAWTRAJECTORY ROW\t0\t2", 1
        )
        with self.assertRaisesRegex(AssertionError, "stdout rows differ"):
            target.parse_reader_evidence(mutation, self.table, "fixture")
        with self.assertRaisesRegex(AssertionError, "record census"):
            target.parse_reader_evidence(
                self.stdout + b"RAWTRAJECTORY COMPLETE\n", self.table, "fixture"
            )

    def test_ganlib_reader_uses_short_basename_in_the_trace_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-long-trajectory-path-") as tmp:
            root = Path(tmp)
            trace_dir = root / ("nested-evidence-directory-" * 4)
            trace_dir.mkdir()
            trace = trace_dir / "trajectory_trace.xsm"
            trace.write_bytes(b"trace")
            verifier = root / "reader"
            verifier.write_bytes(b"reader")
            verifier.chmod(0o755)
            output = root / "output"

            def fake_run(arguments: list[str], **keywords: object):
                self.assertEqual(arguments[0], str(verifier.resolve()))
                self.assertEqual(arguments[1], trace.name)
                self.assertEqual(arguments[2], str(output.resolve()))
                self.assertEqual(keywords["cwd"], trace_dir.resolve())
                (output / target.TABLE_NAME).write_bytes(self.table)
                return subprocess.CompletedProcess(
                    arguments, 0, stdout=self.stdout, stderr=b""
                )

            with mock.patch.object(target.subprocess, "run", side_effect=fake_run):
                evidence = target.run_reader(verifier, trace, output, "long path")
            self.assertEqual(evidence.rows, self.fixture_rows)

            too_long = trace_dir / ("x" * 73)
            too_long.write_bytes(b"trace")
            with self.assertRaisesRegex(AssertionError, "Ganlib's limit"):
                target.run_reader(verifier, too_long, root / "unused", "long name")

    def test_raw_ab_identity_is_checked_before_scientific_use(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-trajectory-bytes-") as tmp:
            root = Path(tmp)
            left = root / "left.xsm"
            right = root / "right.xsm"
            left.write_bytes(b"trace")
            right.write_bytes(b"trace")
            target.byte_identical(left, right, "trace")
            right.write_bytes(b"tracf")
            with self.assertRaisesRegex(AssertionError, "raw-byte identical"):
                target.byte_identical(left, right, "trace")

    def test_publication_has_vectors_deltas_na_gates_and_pareto(self) -> None:
        rank1_vectors = [
            (0.0, 1.0e-6, 2.0e-6),
            (1.0e-7, 2.0e-7, 3.0e-7),
            (6.0e-7, 1.0e-7, 1.0e-7),
            *((1.0e-7, 1.0e-7, 1.0e-7) for _ in range(5)),
            (1.0e-7, 3.0e-7, 2.0e-7),
        ]
        rank2_vectors = [
            (1.0e-7, 2.0e-6, 1.0e-6),
            (2.0e-7, 1.0e-7, 4.0e-7),
            (5.0e-7, 5.0e-7, 5.0e-7),
            *((1.0e-7, 1.0e-7, 1.0e-7) for _ in range(5)),
            (2.0e-7, 1.0e-7, 2.0e-7),
        ]
        rank1 = tuple(
            publication_row(state, vector)
            for state, vector in enumerate(rank1_vectors, 1)
        )
        rank2 = tuple(
            publication_row(state, vector)
            for state, vector in enumerate(rank2_vectors, 1)
        )
        comparison, summary, full, x9 = target.build_publication(rank1, rank2)
        comparison_rows = list(
            csv.DictReader(comparison.decode("ascii").splitlines(), delimiter="\t")
        )
        summary_rows = list(
            csv.DictReader(summary.decode("ascii").splitlines(), delimiter="\t")
        )
        self.assertEqual(len(comparison_rows), 9)
        self.assertEqual(comparison_rows[0]["ratio_rank2_over_rank1_r_rho"], "NA")
        self.assertEqual(
            float(comparison_rows[0]["delta_rank2_minus_rank1_r_rho"]), 1.0e-7
        )
        self.assertEqual(summary_rows[0]["rank1_gate_bits"], "010111111")
        self.assertEqual(summary_rows[0]["rank2_gate_bits"], "011111111")
        self.assertEqual(summary_rows[0]["rank1_gate_hitting_time"], "2")
        self.assertEqual(summary_rows[0]["rank2_gate_hitting_time"], "2")
        self.assertEqual(
            summary_rows[0]["window_status"], "TRAJECTORY-WINDOW-COMPLETE"
        )
        self.assertEqual(
            comparison_rows[0]["rank2_componentwise_relation"], "TRADEOFF"
        )
        self.assertEqual(full, "RANK2-TRAJECTORY-TRADEOFF")
        self.assertEqual(x9, "RANK2-X9-TRADEOFF")

    def test_all_four_pareto_labels_are_reachable_without_tolerance(self) -> None:
        cases = {
            "IMPROVES": ((2.0, 2.0), (1.0, 2.0)),
            "EQUAL": ((1.0, 2.0), (1.0, 2.0)),
            "WORSE": ((1.0, 1.0), (1.0, 2.0)),
            "TRADEOFF": ((1.0, 2.0), (2.0, 1.0)),
        }
        full_labels = {
            "IMPROVES": "RANK2-TRAJECTORY-PARETO-IMPROVES",
            "EQUAL": "RANK2-TRAJECTORY-EQUAL",
            "WORSE": "RANK2-TRAJECTORY-PARETO-WORSE",
            "TRADEOFF": "RANK2-TRAJECTORY-TRADEOFF",
        }
        x9_labels = {
            "IMPROVES": "RANK2-X9-PARETO-IMPROVES",
            "EQUAL": "RANK2-X9-EQUAL",
            "WORSE": "RANK2-X9-PARETO-WORSE",
            "TRADEOFF": "RANK2-X9-TRADEOFF",
        }
        for relation, vectors in cases.items():
            with self.subTest(relation=relation):
                self.assertEqual(
                    target.pareto_label(*vectors, scope="full-window"),
                    full_labels[relation],
                )
                self.assertEqual(
                    target.pareto_label(*vectors, scope="x9"),
                    x9_labels[relation],
                )

    def test_no_gate_hit_uses_the_exact_right_censor_label(self) -> None:
        rows = tuple(
            publication_row(state, (1.0e-6, 2.0e-6, 3.0e-6))
            for state in range(1, 10)
        )
        _, summary, full, x9 = target.build_publication(rows, rows)
        record = next(
            csv.DictReader(summary.decode("ascii").splitlines(), delimiter="\t")
        )
        self.assertEqual(record["rank1_gate_bits"], "000000000")
        self.assertEqual(record["rank2_gate_bits"], "000000000")
        self.assertEqual(
            record["rank1_gate_hitting_time"],
            "GATE-HITTING-TIME-RIGHT-CENSORED-AT-X9",
        )
        self.assertEqual(
            record["rank2_gate_hitting_time"],
            "GATE-HITTING-TIME-RIGHT-CENSORED-AT-X9",
        )
        self.assertEqual(record["window_status"], "TRAJECTORY-WINDOW-COMPLETE")
        self.assertEqual(full, "RANK2-TRAJECTORY-EQUAL")
        self.assertEqual(x9, "RANK2-X9-EQUAL")

    def test_full_audit_runs_four_readers_and_publishes_only_after_hard_gates(self) -> None:
        evidence = target.parse_reader_evidence(self.stdout, self.table, "fixture")
        with tempfile.TemporaryDirectory(prefix="spot-trajectory-audit-") as tmp:
            root = Path(tmp)
            traces = {}
            for rank, payload in (("rank1", b"rank-one"), ("rank2", b"rank-two")):
                for replica in ("a", "b"):
                    path = root / f"{rank}_{replica}.xsm"
                    path.write_bytes(payload)
                    traces[f"{rank}_{replica}"] = path
            verifier = root / "reader"
            verifier.write_bytes(b"reader")
            output = root / "publication"
            args = argparse.Namespace(
                protocol=PROTOCOL,
                protocol_lock=PROTOCOL_LOCK,
                source=READER,
                spoconv_source=SPOCONV,
                verifier=verifier,
                output=output,
                **traces,
            )
            calls: list[str] = []

            def fake_runner(
                verifier0: Path, trace0: Path, output0: Path, label: str
            ) -> target.ReaderEvidence:
                self.assertEqual(verifier0, verifier)
                self.assertEqual(trace0, traces[label])
                calls.append(label)
                return evidence

            with mock.patch.object(target, "reader_binary_contract"):
                full, x9 = target.audit_contract(args, runner=fake_runner)
            self.assertEqual(calls, ["rank1_a", "rank1_b", "rank2_a", "rank2_b"])
            self.assertEqual(
                (full, x9),
                ("RANK2-TRAJECTORY-EQUAL", "RANK2-X9-EQUAL"),
            )
            self.assertEqual(
                {path.name for path in output.iterdir()},
                {
                    "rank1_a.stdout",
                    "rank1_a.tsv",
                    "rank1_b.stdout",
                    "rank1_b.tsv",
                    "rank2_a.stdout",
                    "rank2_a.tsv",
                    "rank2_b.stdout",
                    "rank2_b.tsv",
                    "trajectory_comparison.tsv",
                    "trajectory_summary.tsv",
                },
            )

    def test_ab_failure_creates_no_publication_and_never_calls_reader(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-trajectory-hard-gate-") as tmp:
            root = Path(tmp)
            paths = {}
            for name, payload in {
                "rank1_a": b"A",
                "rank1_b": b"B",
                "rank2_a": b"C",
                "rank2_b": b"C",
            }.items():
                paths[name] = root / f"{name}.xsm"
                paths[name].write_bytes(payload)
            args = argparse.Namespace(
                protocol=PROTOCOL,
                protocol_lock=PROTOCOL_LOCK,
                source=READER,
                spoconv_source=SPOCONV,
                verifier=root / "reader",
                output=root / "publication",
                **paths,
            )

            def forbidden_runner(*unused: object) -> target.ReaderEvidence:
                raise AssertionError("reader must not run after failed A/B identity")

            with mock.patch.object(target, "reader_binary_contract"):
                with self.assertRaisesRegex(AssertionError, "raw-byte identical"):
                    target.audit_contract(args, runner=forbidden_runner)
            self.assertFalse(args.output.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
