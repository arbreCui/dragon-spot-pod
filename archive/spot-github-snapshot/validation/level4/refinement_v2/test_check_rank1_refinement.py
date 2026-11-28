#!/usr/bin/env python3
"""Unit tests for the fixed-rank-one Level-4 checker."""

from __future__ import annotations

import importlib.util
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


MODULE_PATH = Path(__file__).with_name("check_rank1_refinement.py")
SPEC = importlib.util.spec_from_file_location("check_rank1_refinement", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


def canonical_cases() -> str:
    rows = ["case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon"]
    for case in checker.EXPECTED_CASES:
        rows.append(
            "\t".join(
                (
                    str(case.case_no),
                    case.case_id,
                    str(case.nsnapshot),
                    str(case.rank),
                    str(case.split),
                    str(case.sn),
                    f"{case.epsilon:.8e}",
                )
            )
        )
    return "\n".join(rows) + "\n"


def runtime(payload: str, line: int) -> str:
    return f">|{payload}|>{line}\n"


def strict_failure_log(case: object) -> str:
    assert isinstance(case, checker.core.Case)
    epsilon = case.epsilon
    return "".join(
        (
            runtime(
                f"L4-ARM-CONFIG {case.case_no} {case.nsnapshot} {case.rank} "
                f"{case.split} {case.sn} {epsilon:.8e}",
                1,
            ),
            runtime(f"L4-ARM-BEGIN {case.case_no}", 2),
            "->@BEGIN MODULE : FLU:\n",
            " FLU2DR-DIAG OUTER IEXTF=   500 MAXOUT=   500 "
            "KEFF=  1.2500000000000000E+00 EEXT=  1.00000000E-08 "
            f"EPSOUT= {epsilon:15.8E} EUNK=  3.00000000E-06 "
            f"EPSUNK= {epsilon:15.8E} EUNK-VALID=1\n",
            " FLU2DR-DIAG INNER ITERF=     1 MAXINR=   740 "
            f"EINR=  3.00000000E-06 EPSINR= {epsilon:15.8E} "
            "IGDEB=     6 STATE=2 NGRP=   370\n",
            " *** FLU2DR: CONVERGENCE NOT REACHED ***\n" * 3,
            "->@END MODULE   : FLU:\n",
            runtime(f"L4-ARM-END {case.case_no}", 3),
            runtime(f"L4-ARM-COMPLETE {case.case_no}", 4),
            " normal end of execution for dragon 5\n",
        )
    )


class CaseTests(unittest.TestCase):
    def test_exact_eight_rank_one_cases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.tsv"
            path.write_text(canonical_cases(), encoding="utf-8")
            self.assertEqual(checker.read_cases(path), list(checker.EXPECTED_CASES))

    def test_rank_change_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.tsv"
            path.write_text(
                canonical_cases().replace("\t1\t20\t8\t", "\t2\t20\t8\t", 1),
                encoding="utf-8",
            )
            with self.assertRaises(checker.EvidenceError):
                checker.read_cases(path)


class BindingTests(unittest.TestCase):
    def test_parent_and_protocol_bindings_are_content_addressed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = root / "inputs"
            for name in ("parent", "rank_screen", "v1"):
                (inputs / name).mkdir(parents=True, exist_ok=True)
            parent = inputs / "parent" / "artifact_manifest.sha256"
            rank = inputs / "rank_screen" / "artifact_manifest.sha256"
            selection = inputs / "rank_screen" / "selection.log"
            v1 = inputs / "v1" / "artifact_manifest.sha256"
            parent.write_text("parent\n", encoding="utf-8")
            rank.write_text("rank\n", encoding="utf-8")
            selection.write_text(
                "LEVEL3 RANK SCREEN PASS: largest admissible rank=1; "
                "admissible=[1]; synthetic\n",
                encoding="utf-8",
            )
            v1.write_text("v1\n", encoding="utf-8")
            (inputs / "v1" / "unresolved_summary.json").write_text(
                json.dumps(
                    {
                        "scientific_status": "UNRESOLVED",
                        "full_protocol_complete": False,
                        "selected_rank": None,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            protocol = inputs / "protocol.md"
            cases = inputs / "cases.tsv"
            protocol.write_text("protocol\n", encoding="utf-8")
            cases.write_text(canonical_cases(), encoding="utf-8")
            root_cases = root / "cases.tsv"
            root_cases.write_bytes(cases.read_bytes())
            digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
            (inputs / "protocol.sha256").write_text(
                f"{digest(protocol)}  protocol.md\n{digest(cases)}  cases.tsv\n",
                encoding="utf-8",
            )
            names = (
                "EXPECTED_PARENT_MANIFEST_SHA256",
                "EXPECTED_RANK_SCREEN_MANIFEST_SHA256",
                "EXPECTED_RANK_SCREEN_SELECTION_SHA256",
                "EXPECTED_V1_MANIFEST_SHA256",
            )
            old = tuple(getattr(checker, name) for name in names)
            try:
                for name, path in zip(names, (parent, rank, selection, v1)):
                    setattr(checker, name, digest(path))
                checker.verify_bindings(root)
                root_cases.write_text(
                    canonical_cases().replace("2.00000000e-06", "2.0e-06", 1),
                    encoding="utf-8",
                )
                with self.assertRaises(checker.EvidenceError):
                    checker.verify_bindings(root)
                root_cases.write_bytes(cases.read_bytes())
                selection.write_text("tampered\n", encoding="utf-8")
                with self.assertRaises(checker.EvidenceError):
                    checker.verify_bindings(root)
            finally:
                for name, value in zip(names, old):
                    setattr(checker, name, value)


class ProjectionTests(unittest.TestCase):
    def test_rank1_reader_fixed_width_tables_are_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            basis_lines = ["group\tregion\tvolume\tb1"]
            for group in range(1, checker.NGROUP + 1):
                for region in range(1, checker.NREGION + 1):
                    basis_lines.append(
                        f"{group}\t{region}\t 1.00000000000000000E+000"
                        "\t 1.25000000000000000E-001"
                    )
            basis_path = root / "basis.tsv"
            basis_path.write_text(
                "\n".join(basis_lines) + "\n", encoding="utf-8"
            )

            heldout_lines = ["snapshot\tgroup\tregion\tphi"]
            for snapshot in (2, 4):
                for group in range(1, checker.NGROUP + 1):
                    for region in range(1, checker.NREGION + 1):
                        heldout_lines.append(
                            f"{snapshot}\t{group}\t{region}"
                            "\t 2.50000000000000000E+000"
                        )
            heldout_path = root / "heldout.tsv"
            heldout_path.write_text(
                "\n".join(heldout_lines) + "\n", encoding="utf-8"
            )

            basis = checker.read_basis1(basis_path)
            heldout = checker.core.read_heldout(heldout_path)
            basis_lines[1] = basis_lines[1].replace("1\t", " 1\t", 1)
            basis_path.write_text(
                "\n".join(basis_lines) + "\n", encoding="utf-8"
            )
            with self.assertRaises(checker.core.EvidenceError):
                checker.read_basis1(basis_path)
        self.assertEqual(basis[1][0][0], 1.0)
        self.assertEqual(basis[1][1][0], 0.125)
        self.assertEqual(heldout[(2, 1)][0], 2.5)

    def test_exact_rank_one_projector_and_pythagorean_closure(self) -> None:
        volumes = (1.0,) * checker.NREGION
        mode = (1.0,) * checker.NREGION
        basis = {
            group: (volumes, mode) for group in range(1, checker.NGROUP + 1)
        }
        shape = (1.0, 2.0, 1.0, 2.0, 1.0, 2.0, 1.0, 2.0)
        heldout = {
            (snapshot, group): shape
            for snapshot in (2, 4)
            for group in range(1, checker.NGROUP + 1)
        }
        maximum, details = checker.heldout_projection1(basis, heldout)
        self.assertGreater(maximum, 0.0)
        self.assertLess(maximum, 1.0)
        self.assertEqual(len(details), 2 * checker.NGROUP)

    def test_zero_basis_is_rejected_without_cutoff(self) -> None:
        volumes = (1.0,) * checker.NREGION
        basis = {
            group: (volumes, (0.0,) * checker.NREGION)
            for group in range(1, checker.NGROUP + 1)
        }
        heldout = {
            (snapshot, group): (1.0,) * checker.NREGION
            for snapshot in (2, 4)
            for group in range(1, checker.NGROUP + 1)
        }
        with self.assertRaises(checker.EvidenceError):
            checker.heldout_projection1(basis, heldout)


class DecisionTests(unittest.TestCase):
    @staticmethod
    def contractions(passed: bool = True) -> dict[str, dict[str, bool]]:
        return {
            axis: {component: passed for component in ("drho", "dphi", "df")}
            for axis in ("solver", "mesh", "angle")
        }

    def test_only_qualified_rank_one_or_unresolved(self) -> None:
        self.assertEqual(
            checker.decide_status(True, self.contractions(), True),
            "QUALIFIED-R1",
        )
        self.assertEqual(
            checker.decide_status(True, self.contractions(False), True),
            "UNRESOLVED",
        )
        self.assertEqual(
            checker.decide_status(True, self.contractions(), False),
            "UNRESOLVED",
        )


class StrictFailureTests(unittest.TestCase):
    def test_generic_normal_strict_failure_is_scientific_evidence(self) -> None:
        case = checker.EXPECTED_CASES[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(strict_failure_log(case), encoding="utf-8")
            failure = checker.parse_strict_failure_log(path, case)
        self.assertEqual(failure.case, case)
        self.assertEqual(failure.failure_marker_count, 3)
        self.assertEqual(failure.diagnostic["IEXTF"], 500)

    def test_diag_that_satisfies_every_strict_gate_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = strict_failure_log(case)
        text = text.replace("EUNK=  3.00000000E-06", "EUNK=  1.00000000E-08")
        text = text.replace(
            "EINR=  3.00000000E-06", "EINR=  1.00000000E-08"
        ).replace("IGDEB=     6 STATE=2", "IGDEB=   371 STATE=1")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.parse_strict_failure_log(path, case)

    def test_term_or_wrong_failure_marker_count_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        terminal = (
            " FLU2DR-TERM OUTER-GATE=PASS IEXTF=     2 MAXOUT=   500 "
            "KEFF=  1.2500000000000000E+00 EEXT=  1.00000000E-08 "
            f"EPSOUT= {case.epsilon:15.8E} EUNK=  1.00000000E-08 "
            f"EPSUNK= {case.epsilon:15.8E} EUNK-VALID=1\n"
        )
        variants = (
            strict_failure_log(case).replace(
                " FLU2DR-DIAG OUTER", terminal + " FLU2DR-DIAG OUTER", 1
            ),
            strict_failure_log(case).replace(
                " *** FLU2DR: CONVERGENCE NOT REACHED ***\n", "", 1
            ),
            strict_failure_log(case).replace(
                " *** FLU2DR: CONVERGENCE NOT REACHED ***\n",
                " *** FLU2DR:\n CONVERGENCE NOT REACHED ***\n",
                1,
            ),
            strict_failure_log(case).replace(
                "IEXTF=   500", "IEXTF=\n   500", 1
            ),
        )
        for text in variants:
            with self.subTest():
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "arm.log"
                    path.write_text(text, encoding="utf-8")
                    with self.assertRaises(checker.EvidenceError):
                        checker.parse_strict_failure_log(path, case)

    def test_impossible_inner_cap_state_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = strict_failure_log(case).replace(
            "ITERF=     1 MAXINR=   740 "
            "EINR=  3.00000000E-06 EPSINR=  2.00000000E-06 "
            "IGDEB=     6 STATE=2",
            "ITERF=   740 MAXINR=   740 "
            "EINR=  3.00000000E-05 EPSINR=  2.00000000E-06 "
            "IGDEB=   371 STATE=3",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.parse_strict_failure_log(path, case)


class PartialStudyTests(unittest.TestCase):
    @staticmethod
    def arm_result(case: object) -> object:
        return SimpleNamespace(
            case=case,
            k=1.25,
            global_balance=1.0e-6,
            full_group_diagnostic=2.0e-3,
            modal_balance=2.0e-6,
            radial_balance=1.0e-6,
            phi_min=1.0e-3,
            phi_ratio=0.5,
            nonpositive=0,
            actual_rank_min=1,
            actual_rank_max=1,
            actual_snapshot_count=case.nsnapshot,
            fission_fractions=(0.3, 0.4, 0.3),
            equation_pass=True,
        )

    def run_partial(self, started_count: int, *, verify_only: bool = False) -> tuple[Path, object]:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "arms").mkdir()
        (root / "raw").mkdir()
        for case in checker.EXPECTED_CASES[:started_count]:
            (root / "arms" / case.case_id).mkdir()
            (root / "raw" / f"{case.case_id}.tsv").touch()
        failed_case = checker.EXPECTED_CASES[started_count - 1]
        failure = checker.StrictFailure(
            failed_case,
            1.24,
            {"IEXTF": 500, "MAXOUT": 500},
            3,
            "0" * 64,
        )

        def classify(_path: Path, case: object) -> tuple[str, object, object]:
            if case == failed_case:
                return "FAIL", None, failure
            return "PASS", self.arm_result(case), None

        patches = (
            mock.patch.object(checker.core, "reject_external_paths"),
            mock.patch.object(checker, "verify_bindings"),
            mock.patch.object(
                checker, "read_cases", return_value=list(checker.EXPECTED_CASES)
            ),
            mock.patch.object(checker, "_require_arm_products", return_value=object()),
            mock.patch.object(checker, "classify_arm_log", side_effect=classify),
            mock.patch.object(
                checker.core, "validate_raw_against_log", return_value=True
            ),
        )
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
            summary = checker.check_study(root, verify_only=verify_only)
        return root, summary

    def test_failure_at_first_middle_or_last_arm_is_unresolved(self) -> None:
        for started_count in (1, 4, 8):
            with self.subTest(started_count=started_count):
                _, summary = self.run_partial(started_count)
                self.assertEqual(summary["status"], "UNRESOLVED")
                self.assertFalse(summary["full_matrix_complete"])
                self.assertEqual(summary["strict_terminal_pass_arms"], started_count - 1)
                self.assertEqual(summary["strict_terminal_fail_arms"], 1)
                self.assertEqual(summary["comparisons"], "NOT_EVALUATED")

    def test_later_arm_after_gap_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "arms").mkdir()
            (root / "raw").mkdir()
            for case in (checker.EXPECTED_CASES[0], checker.EXPECTED_CASES[2]):
                (root / "arms" / case.case_id).mkdir()
                (root / "raw" / f"{case.case_id}.tsv").touch()
            with self.assertRaises(checker.EvidenceError):
                checker._discover_started_prefix(root, checker.EXPECTED_CASES)

    def test_verify_only_rejects_a_tampered_summary(self) -> None:
        root, _ = self.run_partial(2)
        (root / "summary.json").write_text("{}\n", encoding="utf-8")
        with self.assertRaises(checker.EvidenceError):
            # Recreate the same mocked scientific evidence while requiring an
            # exact byte-for-byte replay of both sealed summaries.
            failed_case = checker.EXPECTED_CASES[1]
            failure = checker.StrictFailure(
                failed_case,
                1.24,
                {"IEXTF": 500, "MAXOUT": 500},
                3,
                "0" * 64,
            )

            def classify(_path: Path, case: object) -> tuple[str, object, object]:
                if case == failed_case:
                    return "FAIL", None, failure
                return "PASS", self.arm_result(case), None

            with mock.patch.object(checker.core, "reject_external_paths"), mock.patch.object(
                checker, "verify_bindings"
            ), mock.patch.object(
                checker, "read_cases", return_value=list(checker.EXPECTED_CASES)
            ), mock.patch.object(
                checker, "_require_arm_products", return_value=object()
            ), mock.patch.object(
                checker, "classify_arm_log", side_effect=classify
            ), mock.patch.object(
                checker.core, "validate_raw_against_log", return_value=True
            ):
                checker.check_study(root, verify_only=True)


if __name__ == "__main__":
    unittest.main()
