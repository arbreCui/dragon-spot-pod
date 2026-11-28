#!/usr/bin/env python3
"""Unit tests for the independent Level-4 refinement checker."""

from __future__ import annotations

from array import array
import importlib.util
from pathlib import Path
import struct
import sys
import tempfile
import unittest


MODULE_PATH = Path(__file__).with_name("check_refinement.py")
SPEC = importlib.util.spec_from_file_location("check_refinement", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


def f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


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


def valid_arm_log(case: object, *, s5: bool = False) -> str:
    assert isinstance(case, checker.Case)
    lines = [
        runtime(
            f"L4-ARM-CONFIG {case.case_no} {case.nsnapshot} {case.rank} "
            f"{case.split} {case.sn} {case.epsilon:.8e}",
            1,
        ),
        runtime(f"L4-ARM-BEGIN {case.case_no}", 2),
        f" SPOASM: modal ranks across  370 groups: min= {case.rank:3d}, "
        f"max= {case.rank:3d} (snapshot count= {case.nsnapshot:3d})\n",
        " SPOASM: max normalized radial balance=  1.0000E-06\n",
        "->@BEGIN MODULE : FLU:\n",
        " FLU2DR-TERM OUTER-GATE=PASS IEXTF=     2 MAXOUT=   500 "
        "KEFF=  1.2500000000000000E+00 EEXT=  1.00000000E-08 "
        f"EPSOUT= {case.epsilon:15.8E} EUNK=  1.00000000E-08 "
        f"EPSUNK= {case.epsilon:15.8E} EUNK-VALID=1\n",
        " FLU2DR-TERM INNER-TERMINAL ITERF=     1 MAXINR=   740 "
        f"EINR=  1.00000000E-08 EPSINR= {case.epsilon:15.8E} "
        "IGDEB=   371 STATE=1 NGRP=   370\n",
        "->@END MODULE   : FLU:\n",
        runtime("SPOD-FINAL-SOURCE-AUDIT 1", 3),
        runtime(
            "L4-ARM-METRICS 1.250000e+00 1.000000e-06 2.000000e-03 "
            "2.000000e-06 1.000000e-03 5.000000e-01 0",
            4,
        ),
    ]
    if s5:
        lines.append(
            "SPORATE NU-FISSION-FRACTIONS  3.00000000E-01 0.00000000E+00 "
            "4.00000000E-01 0.00000000E+00 3.00000000E-01\n"
        )
    else:
        lines.append(
            "SPORATE NU-FISSION-FRACTIONS  3.00000000E-01 "
            "4.00000000E-01 3.00000000E-01\n"
        )
    lines.extend(
        (
            runtime(f"L4-ARM-END {case.case_no}", 5),
            runtime(f"L4-ARM-COMPLETE {case.case_no}", 6),
            " normal end of execution for dragon 5\n",
        )
    )
    return "".join(lines)


class CasesTests(unittest.TestCase):
    def test_exact_frozen_cases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.tsv"
            path.write_text(canonical_cases(), encoding="utf-8")
            self.assertEqual(checker.read_cases(path), list(checker.EXPECTED_CASES))

    def test_changed_arm_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.tsv"
            path.write_text(
                canonical_cases().replace("\t12\t1.25000000e-07", "\t16\t1.25000000e-07", 1),
                encoding="utf-8",
            )
            with self.assertRaises(checker.EvidenceError):
                checker.read_cases(path)

    def test_external_result_path_is_rejected_before_read(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ("state" + "point.1.h5")).write_text("x\n", encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.reject_external_paths(root)


class ArmLogTests(unittest.TestCase):
    def test_s3_arm_log(self) -> None:
        case = checker.EXPECTED_CASES[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(valid_arm_log(case), encoding="utf-8")
            result = checker.parse_arm_log(path, case)
        self.assertTrue(result.equation_pass)
        self.assertEqual(result.fission_fractions, (0.3, 0.4, 0.3))

    def test_s5_uses_only_physical_snapshot_indices(self) -> None:
        case = checker.EXPECTED_CASES[9]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(valid_arm_log(case, s5=True), encoding="utf-8")
            result = checker.parse_arm_log(path, case)
        self.assertEqual(result.fission_fractions, (0.3, 0.4, 0.3))

    def test_duplicate_final_source_audit_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = valid_arm_log(case).replace(
            runtime("SPOD-FINAL-SOURCE-AUDIT 1", 3),
            runtime("SPOD-FINAL-SOURCE-AUDIT 1", 3)
            + runtime("SPOD-FINAL-SOURCE-AUDIT 1", 7),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.parse_arm_log(path, case)

    def test_split_strict_terminal_line_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = valid_arm_log(case).replace("IEXTF=     2", "IEXTF=\n     2", 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.parse_arm_log(path, case)

    def test_extra_malformed_terminal_record_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = valid_arm_log(case).replace(
            "->@END MODULE   : FLU:\n",
            " flu2dr-term forged-extra\n->@END MODULE   : FLU:\n",
            1,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.parse_arm_log(path, case)

    def test_fission_sum_uses_only_the_print_rounding_interval(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = valid_arm_log(case).replace(
            "3.00000000E-01 4.00000000E-01 3.00000000E-01",
            "3.00000001E-01 4.00000000E-01 3.00000000E-01",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            result = checker.parse_arm_log(path, case)
        self.assertTrue(result.equation_pass)

    def test_fission_sum_outside_print_rounding_is_rejected(self) -> None:
        case = checker.EXPECTED_CASES[0]
        text = valid_arm_log(case).replace(
            "3.00000000E-01 4.00000000E-01 3.00000000E-01",
            "3.00000100E-01 4.00000000E-01 3.00000000E-01",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm.log"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.parse_arm_log(path, case)


class FluxTests(unittest.TestCase):
    def field(self, split: int, values: list[float], volume: float = 1.0) -> object:
        case = checker.Case(1, "test", 3, 1, split, 8, 1.0e-7)
        ncell = case.nfloor * checker.NREGION
        self.assertEqual(len(values) % ncell, 0)
        return checker.FluxField(
            case,
            array("d", [f32(volume)] * ncell),
            array("d", [f32(value) for value in values]),
        )

    def test_global_normalization_is_scale_invariant(self) -> None:
        ncell = 3 * checker.NREGION
        left = self.field(1, [float(index + 1) for index in range(ncell)])
        right = self.field(1, [2.0 * float(index + 1) for index in range(ncell)])
        self.assertLess(checker.flux_distance(left, right), 2.0e-16)

    def test_strict_two_to_one_conservative_restriction(self) -> None:
        coarse_cells = 3 * checker.NREGION
        fine_cells = 6 * checker.NREGION
        coarse = self.field(1, [2.0] * coarse_cells, volume=2.0)
        fine = self.field(2, [2.0] * fine_cells, volume=1.0)
        self.assertEqual(checker.flux_distance(coarse, fine), 0.0)

    def test_half_ulp_volume_interval_is_accepted(self) -> None:
        coarse_cells = 3 * checker.NREGION
        fine_cells = 6 * checker.NREGION
        bits = struct.unpack("I", struct.pack("f", 2.0))[0]
        coarse_volume = struct.unpack("f", struct.pack("I", bits + 1))[0]
        coarse = self.field(1, [1.0] * coarse_cells, volume=coarse_volume)
        fine = self.field(2, [1.0] * fine_cells, volume=f32(1.0))
        # The pair is not exactly equal in binary32, but its archived
        # round-to-nearest intervals overlap exactly as required by SPOMESH.
        self.assertEqual(checker.flux_distance(coarse, fine), 0.0)

    def test_flux_tsv_reordered_row_is_rejected(self) -> None:
        case = checker.Case(1, "tiny", 3, 1, 1, 8, 1.0e-7)
        lines = ["group\tfloor\tregion\tvolume\tphi"]
        for group in range(1, 3):
            for floor in range(1, case.nfloor + 1):
                for region in range(1, checker.NREGION + 1):
                    lines.append(f"{group}\t{floor}\t{region}\t1.0\t2.0")
        lines[1], lines[2] = lines[2], lines[1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "raw.tsv"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaises(checker.EvidenceError):
                checker.read_flux_tsv(path, case, ngroup=2)

    def test_fortran_fixed_width_flux_fields_are_accepted(self) -> None:
        case = checker.Case(1, "tiny", 3, 1, 1, 8, 1.0e-7)
        lines = ["group\tfloor\tregion\tvolume\tphi"]
        for floor in range(1, case.nfloor + 1):
            for region in range(1, checker.NREGION + 1):
                lines.append(
                    f"1\t{floor}\t{region}\t 1.00000000000000000E+000"
                    "\t 2.00000000000000000E+000"
                )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "raw.tsv"
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            field = checker.read_flux_tsv(path, case, ngroup=1)
        self.assertEqual(len(field.phi), case.nfloor * checker.NREGION)
        self.assertEqual(min(field.phi), 2.0)


class HeldoutTests(unittest.TestCase):
    def test_exact_nested_weighted_projector(self) -> None:
        b1 = (1.0,) * checker.NREGION
        b2 = (-1.0, -1.0, -1.0, -1.0, 1.0, 1.0, 1.0, 1.0)
        b3 = (1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0)
        off = (1.0, 1.0, -1.0, -1.0, -1.0, -1.0, 1.0, 1.0)
        basis = {
            group: ((1.0,) * checker.NREGION, (b1, b2, b3))
            for group in range(1, checker.NGROUP + 1)
        }
        shape = tuple(
            10.0 + 0.5 * b2[i] + 0.25 * b3[i] + 0.1 * off[i]
            for i in range(checker.NREGION)
        )
        heldout = {
            (snapshot, group): shape
            for snapshot in (2, 4)
            for group in range(1, checker.NGROUP + 1)
        }
        maxima, details, nested = checker.heldout_projection(basis, heldout)
        self.assertTrue(nested)
        self.assertGreater(maxima["H1"], maxima["H2"])
        self.assertGreater(maxima["H2"], maxima["H3"])
        self.assertEqual(len(details), 2 * checker.NGROUP)

    def test_singular_archived_basis_is_rejected(self) -> None:
        mode = (1.0,) * checker.NREGION
        basis = {
            group: ((1.0,) * checker.NREGION, (mode, mode, mode))
            for group in range(1, checker.NGROUP + 1)
        }
        heldout = {
            (snapshot, group): (2.0,) * checker.NREGION
            for snapshot in (2, 4)
            for group in range(1, checker.NGROUP + 1)
        }
        with self.assertRaises(checker.EvidenceError):
            checker.heldout_projection(basis, heldout)


class DecisionTests(unittest.TestCase):
    def contractions(self, passed: bool = True) -> dict[str, dict[str, bool]]:
        return {
            axis: {name: passed for name in ("drho", "dphi", "df")}
            for axis in ("solver", "mesh", "angle")
        }

    def test_smallest_admissible_rank_is_selected(self) -> None:
        status, rank = checker.decide_status(
            True, self.contractions(), True, True, {1: True, 2: True}
        )
        self.assertEqual((status, rank), ("QUALIFIED", 1))

    def test_full_space_status_is_not_qualified(self) -> None:
        status, rank = checker.decide_status(
            True, self.contractions(), True, True, {1: False, 2: False}
        )
        self.assertEqual((status, rank), ("FULL-SPACE-ONLY", 3))

    def test_failed_contraction_is_unresolved(self) -> None:
        contractions = self.contractions()
        contractions["mesh"]["dphi"] = False
        status, rank = checker.decide_status(
            True, contractions, True, True, {1: True, 2: True}
        )
        self.assertEqual((status, rank), ("UNRESOLVED", None))


if __name__ == "__main__":
    unittest.main()
