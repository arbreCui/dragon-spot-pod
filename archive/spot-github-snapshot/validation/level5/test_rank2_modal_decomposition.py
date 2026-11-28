#!/usr/bin/env python3
"""Tamper and hand checks for the frozen rank-2 modal audit."""

from __future__ import annotations

import ast
from fractions import Fraction
import importlib.util
import math
from pathlib import Path
import stat
import struct
import sys
import tempfile
import textwrap
import unittest

CHECKER_PATH = Path(__file__).with_name("check_rank2_modal_decomposition.py")
SPEC = importlib.util.spec_from_file_location("rank2_modal_checker", CHECKER_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load rank-2 modal checker")
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


F = Fraction


class ExactProjectorTests(unittest.TestCase):
    def test_hand_nonuniform_three_component_decomposition(self) -> None:
        result = checker.exact_decomposition(
            (F(1), F(2), F(4)),
            (F(1), F(0), F(0)),
            (F(2), F(0), F(0)),
            (F(1), F(1), F(0)),
            (F(3), F(5), F(7)),
        )
        self.assertEqual(result.common, (F(3), F(0), F(0)))
        self.assertEqual(result.added, (F(0), F(5), F(0)))
        self.assertEqual(result.outside, (F(0), F(0), F(7)))
        self.assertEqual(
            (result.total_energy, result.common_energy,
             result.added_energy, result.outside_energy),
            (F(255), F(9), F(50), F(196)),
        )

    def test_sign_scale_and_prefix_transform_invariance(self) -> None:
        weights = (F(1), F(3), F(2), F(5))
        old = (F(1), F(2), F(0), F(-1))
        prefix = tuple(F(-3) * value for value in old)
        second = (F(0), F(1), F(2), F(1))
        delta = (F(5), F(-2), F(7), F(3))
        baseline = checker.exact_decomposition(weights, old, prefix, second, delta)
        transformed = checker.exact_decomposition(
            weights,
            tuple(F(-7) * value for value in old),
            tuple(F(11) * value for value in prefix),
            tuple(F(-5) * second[i] + F(13) * prefix[i] for i in range(4)),
            delta,
        )
        self.assertEqual(baseline.common, transformed.common)
        self.assertEqual(baseline.added, transformed.added)
        self.assertEqual(baseline.outside, transformed.outside)
        self.assertEqual(
            (baseline.common_energy, baseline.added_energy, baseline.outside_energy),
            (transformed.common_energy, transformed.added_energy,
             transformed.outside_energy),
        )

    def test_exact_singular_rank2_gram_is_rejected(self) -> None:
        with self.assertRaisesRegex(AssertionError, "rank-two Gram matrix is singular"):
            checker.exact_decomposition(
                (F(1), F(2), F(3)), (F(1), F(0), F(0)),
                (F(-2), F(0), F(0)), (F(5), F(0), F(0)),
                (F(1), F(2), F(3)),
            )

    def test_positive_near_singular_gram_has_no_cutoff(self) -> None:
        tiny = F(1, 2**180)
        result = checker.exact_decomposition(
            (F(1), F(1), F(1)), (F(1), F(0), F(0)),
            (F(3), F(0), F(0)), (F(1), tiny, F(0)),
            (F(2), F(4), F(8)),
        )
        self.assertGreater(result.gram_det, 0)
        self.assertEqual(result.outside, (F(0), F(0), F(8)))

    def test_one_ulp_offspace_is_not_zero(self) -> None:
        one_ulp = F.from_float(math.nextafter(0.0, 1.0))
        result = checker.exact_decomposition(
            (F(1), F(2), F(3)), (F(1), F(0), F(0)),
            (F(-4), F(0), F(0)), (F(0), F(1), F(0)),
            (F(0), F(0), one_ulp),
        )
        self.assertNotEqual(result.outside, (F(0), F(0), F(0)))
        self.assertGreater(result.outside_energy, 0)


class LeakageTests(unittest.TestCase):
    def test_hand_direct_leakage_identity(self) -> None:
        n1, d1 = F(6), F(4)
        dn = (F(2), F(-1), F(3))
        dd = (F(1), F(2), F(-1))
        n2, d2 = n1 + sum(dn), d1 + sum(dd)
        components = checker.direct_leakage_contributions(
            n1, d1, n2, d2, dn, dd,
        )
        self.assertEqual(n2 / d2 - n1 / d1, sum(components))

    def test_nonpositive_direct_leakage_denominator_is_rejected(self) -> None:
        with self.assertRaisesRegex(AssertionError, "denominator is nonpositive"):
            checker.direct_leakage_contributions(
                F(1), F(0), F(2), F(1),
                (F(1), F(0), F(0)), (F(1), F(0), F(0)),
            )

    def test_binary32_operation_order_is_explicit(self) -> None:
        large = checker.f32(2.0**24)
        step = checker.binary32_add(large, 1.0)
        ordered = checker.binary32_add(step, -large)
        regrouped = checker.binary32_add(large, checker.binary32_add(1.0, -large))
        self.assertEqual(checker.f32_bits(ordered), checker.f32_bits(0.0))
        self.assertEqual(checker.f32_bits(regrouped), checker.f32_bits(1.0))


class SchemaAndTamperTests(unittest.TestCase):
    def _write_table(self, path: Path, header: tuple[str, ...], row: list[str]) -> None:
        path.write_text("\t".join(header) + "\n" + "\t".join(row) + "\n",
                        encoding="ascii", newline="")

    def test_row_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "table.tsv"
            self._write_table(path, ("key", "value"), ["wrong", "1"])
            with self.assertRaisesRegex(AssertionError, "independent exact replay"):
                checker.compare_expected_rows(
                    path, ("key", "value"), [["right", "1"]], "fixture",
                )

    def test_one_ulp_derived_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "table.tsv"
            altered = f"{math.nextafter(1.0, 2.0):.17e}"
            self._write_table(path, ("value",), [altered])
            with self.assertRaisesRegex(AssertionError, "independent exact replay"):
                checker.compare_expected_rows(
                    path, ("value",), [[f"{1.0:.17e}"]], "one-ulp fixture",
                )

    def test_missing_full_unknown_segment_is_rejected(self) -> None:
        full = [
            (1, unknown, *checker.unknown_segment(unknown, 2, 2))
            for unknown in range(1, 7)
        ]
        checker.validate_unknown_layout(
            full, groups=1, unknown_count=6, moment_count=2, current_count=2,
        )
        with self.assertRaisesRegex(AssertionError, "census differs"):
            checker.validate_unknown_layout(
                full[:-2], groups=1, unknown_count=6,
                moment_count=2, current_count=2,
            )

    def test_duplicate_or_reordered_unknown_is_rejected(self) -> None:
        records = [
            (1, unknown, *checker.unknown_segment(unknown, 2, 2))
            for unknown in range(1, 7)
        ]
        records[2], records[3] = records[3], records[2]
        with self.assertRaisesRegex(AssertionError, "not canonical"):
            checker.validate_unknown_layout(
                records, groups=1, unknown_count=6,
                moment_count=2, current_count=2,
            )


class ReplayAndSourceTests(unittest.TestCase):
    def test_fake_reader_receives_short_readonly_copies(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sources: list[Path] = []
            source_dir = root / "sources"
            source_dir.mkdir()
            for index in range(8):
                path = source_dir / ("very_long_original_xsm_name_" + str(index) + ".xsm")
                path.write_bytes(f"sealed-{index}\n".encode("ascii"))
                path.chmod(0o644)
                sources.append(path)
            reader = root / "fake_reader.py"
            reader.write_text(textwrap.dedent("""\
                #!/usr/bin/env python3
                import pathlib
                import sys
                if len(sys.argv) != 10:
                    raise SystemExit(21)
                for name in sys.argv[1:9]:
                    if pathlib.Path(name).name != name or len(name) > 72:
                        raise SystemExit(22)
                    path = pathlib.Path(name)
                    if path.stat().st_mode & 0o222:
                        raise SystemExit(23)
                    if not path.read_bytes().startswith(b"sealed-"):
                        raise SystemExit(24)
                pathlib.Path(sys.argv[9], "marker.txt").write_text(
                    "short-readonly-ok\\n", encoding="ascii"
                )
                print("FAKE READER OK")
            """), encoding="ascii", newline="")
            reader.chmod(reader.stat().st_mode | stat.S_IXUSR)
            replay_root = root / "replay"
            replay_root.mkdir()
            stdout, outdir = checker.run_reader(
                reader, sources, replay_root, "fixture",
            )
            self.assertEqual(stdout, b"FAKE READER OK\n")
            self.assertEqual((outdir / "marker.txt").read_text(encoding="ascii"),
                             "short-readonly-ok\n")
            self.assertTrue(all(path.stat().st_mode & 0o200 for path in sources))

    def test_checker_does_not_import_reducer(self) -> None:
        source = Path(checker.__file__).read_text(encoding="ascii")
        modules = checker.imported_modules(ast.parse(source))
        self.assertFalse(any("reduce_rank2_modal_decomposition" in module
                             for module in modules))

    def test_current_reader_and_reducer_source_contracts(self) -> None:
        directory = Path(__file__).parent
        checker.reader_source_contract(directory / "raw_xsm_rank2_modal.f90")
        checker.reducer_source_contract(
            directory / "reduce_rank2_modal_decomposition.py"
        )

    def test_binary64_one_ulp_is_bit_distinct(self) -> None:
        left = 1.0
        right = math.nextafter(left, 2.0)
        self.assertNotEqual(checker.f64_bits(left), checker.f64_bits(right))
        self.assertEqual(
            struct.unpack(">Q", struct.pack(">d", right))[0]
            - struct.unpack(">Q", struct.pack(">d", left))[0],
            1,
        )


if __name__ == "__main__":
    unittest.main()
