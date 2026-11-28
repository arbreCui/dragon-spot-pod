#!/usr/bin/env python3
"""Fast tests for the read-only Level-5A checker."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

import check_selected_reference as checker


VALID_LOG = """\
 FLU2DR-TERM OUTER-GATE=PASS IEXTF=1 MAXOUT=500 KEFF= 1.2500000000000000E+00 EEXT=1E-9
>|SPOD-FINAL-SOURCE-AUDIT 1 |>1
SPORATE NU-FISSION-FRACTIONS 2.00000000E-01 3.00000000E-01 5.00000000E-01
>|L4-ARM-END 7 |>2
"""


class CheckerTests(unittest.TestCase):
    def test_reactivity_sign_and_value(self) -> None:
        value = checker.reactivity_difference_pcm(1.3641998679857024,
                                                  1.3656532819148872)
        self.assertEqual(value, -78.01369752602483)

    def test_candidate_log_contract(self) -> None:
        k, fractions = checker.parse_candidate_log(VALID_LOG)
        self.assertEqual(k, 1.25)
        self.assertEqual(fractions, [0.2, 0.3, 0.5])

    def test_duplicate_terminal_is_invalid(self) -> None:
        with self.assertRaises(checker.InvalidEvidence):
            checker.parse_candidate_log(VALID_LOG.replace(
                ">|SPOD-FINAL", VALID_LOG.splitlines()[0] + "\n>|SPOD-FINAL"))

    def test_multiline_keff_is_invalid(self) -> None:
        with self.assertRaises(checker.InvalidEvidence):
            checker.parse_candidate_log(
                VALID_LOG.replace("KEFF= ", "KEFF=\n "))

    def test_multiline_fractions_are_invalid(self) -> None:
        with self.assertRaises(checker.InvalidEvidence):
            checker.parse_candidate_log(VALID_LOG.replace(
                "2.00000000E-01 3.00000000E-01 5.00000000E-01",
                "2.00000000E-01\n3.00000000E-01\n5.00000000E-01",
            ))

    def test_marker_order_is_invalid(self) -> None:
        bad = VALID_LOG.replace(
            ">|SPOD-FINAL-SOURCE-AUDIT 1 |>1\n"
            "SPORATE NU-FISSION-FRACTIONS "
            "2.00000000E-01 3.00000000E-01 5.00000000E-01\n",
            "SPORATE NU-FISSION-FRACTIONS "
            "2.00000000E-01 3.00000000E-01 5.00000000E-01\n"
            ">|SPOD-FINAL-SOURCE-AUDIT 1 |>1\n",
        )
        with self.assertRaises(checker.InvalidEvidence):
            checker.parse_candidate_log(bad)

    def test_fraction_normalization_is_exact(self) -> None:
        self.assertEqual(
            checker.require_fraction_vector([0.2, 0.3, 0.5], "fractions"),
            [0.2, 0.3, 0.5],
        )
        with self.assertRaises(checker.InvalidEvidence):
            checker.require_fraction_vector(
                [0.2, 0.3, 0.500000001], "fractions")

    def test_manifest_verification_and_tamper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = root / "payload.txt"
            payload.write_bytes(b"fixed\n")
            digest = hashlib.sha256(payload.read_bytes()).hexdigest()
            manifest = root / "manifest.sha256"
            manifest.write_text(f"{digest}  ./payload.txt\n")
            self.assertEqual(checker.verify_manifest(root, manifest), 1)
            payload.write_bytes(b"tampered\n")
            with self.assertRaises(checker.InvalidEvidence):
                checker.verify_manifest(root, manifest)

    def test_manifest_traversal_is_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "manifest.sha256"
            manifest.write_text(f"{'0' * 64}  ../outside\n")
            with self.assertRaises(checker.InvalidEvidence):
                checker.verify_manifest(root, manifest)

    def test_candidate_case_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases = root / "cases.tsv"
            cases.write_text(
                "case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon\n"
                "7\ts3_e2_m40_s12_r1\t3\t1\t40\t12\t5.0E-7\n"
            )
            checker.verify_candidate_case(cases, checker.EXPECTED_SELECTION)
            cases.write_text(cases.read_text().replace("\t12\t", "\t8\t"))
            with self.assertRaises(checker.InvalidEvidence):
                checker.verify_candidate_case(
                    cases, checker.EXPECTED_SELECTION)


if __name__ == "__main__":
    unittest.main()
