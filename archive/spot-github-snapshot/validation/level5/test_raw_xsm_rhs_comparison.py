#!/usr/bin/env python3
"""Small, no-Dragon tests for the frozen rank-1/rank-2 RHS comparison.

The fixtures deliberately contain only two matched physical cells.  They are
large enough to give rank 1 and rank 2 different measured x8/x9 alignment
scales, while keeping every expected five-term and cross-rank value directly
auditable in the test.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import check_raw_xsm_rhs_comparison as checker
import reduce_raw_xsm_rhs_comparison as reducer


PROTOCOL = HERE / "self_consistent_rank_rhs_protocol.md"
REDUCER_SOURCE = HERE / "reduce_raw_xsm_rhs_comparison.py"
TRAJECTORY_FLOAT_FIELDS = (
    "k_current", "k_previous", "leak_delta", "leak_scale_current",
    "leak_scale_previous", "leak_scale", "dot_cp", "norm_current2",
    "norm_previous2", "scale_current", "residual2", "stored_r_rho",
    "rebuilt_r_rho", "stored_r_leak", "rebuilt_r_leak",
    "stored_r_phi", "rebuilt_r_phi",
)
TRAJECTORY_HEADER = (
    "state_from", "state_to", "active_cells",
    *(item for name in TRAJECTORY_FLOAT_FIELDS
      for item in (f"{name}_decimal", f"{name}_hex")),
)
FIVE_TERMS = ("collision", "self", "fission", "scatter_used", "axial")
TERMS = (*FIVE_TERMS, "radial")
OUTPUT_NAMES = {
    "arm_scale.tsv", "summary.tsv", "plane.tsv", "group.tsv",
    "plane_group.tsv",
}
VALUE_FIELDS = (
    "count", "projection_rank1", "projection_rank2",
    "x8_delta_integral", "x8_delta_norm2",
    "x9_delta_integral", "x9_delta_norm2",
)


def bits(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def f32(value: float) -> float:
    return struct.unpack("=f", struct.pack("=f", value))[0]


def encode_tsv(header: tuple[str, ...], rows: list[list[str]]) -> bytes:
    return (
        "\n".join(("\t".join(header), *("\t".join(row) for row in rows)))
        + "\n"
    ).encode("ascii")


def cell(
    region: int,
    volume: float,
    *,
    phi8: float,
    phi9: float,
    shift: float,
) -> dict[str, int | float]:
    """Return one finite, positive primitive row with nontrivial five terms."""
    return {
        "plane": 1,
        "group": 1,
        "region": region,
        "material": region,
        "volume": volume,
        "phi_old8": phi8 * 0.95,
        "phi8": phi8,
        "tx8": 2.0 + shift,
        "s0_8": 0.25 + 0.01 * shift,
        "leak8_in": 0.05 + 0.01 * shift,
        "qf8": 0.30 + 0.02 * shift,
        "sour8": 0.70 + 0.03 * shift,
        "scatter_final8": 0.35 + 0.01 * shift,
        "phi_old9": phi9 * 0.94,
        "phi9": phi9,
        "tx9": 2.2 + shift,
        "s0_9": 0.30 + 0.01 * shift,
        "leak9_in": 0.06 + 0.01 * shift,
        "qf9": 0.32 + 0.02 * shift,
        "sour9": 0.75 + 0.03 * shift,
        "scatter_final9": 0.38 + 0.01 * shift,
    }


def fixture_cells() -> tuple[list[dict[str, int | float]], list[dict[str, int | float]]]:
    rank1 = [
        cell(1, 1.0, phi8=1.0, phi9=1.2, shift=0.0),
        cell(2, 2.0, phi8=2.0, phi9=2.1, shift=0.2),
    ]
    rank2 = [
        cell(1, 1.0, phi8=2.0, phi9=2.1, shift=0.4),
        cell(2, 2.0, phi8=1.0, phi9=1.3, shift=0.6),
    ]
    return rank1, rank2


def shape_primitives(rows: list[dict[str, int | float]]) -> dict[str, float]:
    dot = norm_current = norm_previous = 0.0
    for row in rows:
        volume = float(row["volume"])
        current = float(row["phi9"])
        previous = float(row["phi8"])
        dot += volume * current * previous
        norm_current += volume * current * current
        norm_previous += volume * previous * previous
    scale = dot / norm_previous
    residual2 = 0.0
    for row in rows:
        difference = float(row["phi9"]) - scale * float(row["phi8"])
        residual2 += float(row["volume"]) * difference * difference
    return {
        "dot_cp": dot,
        "norm_current2": norm_current,
        "norm_previous2": norm_previous,
        "scale_current": scale,
        "residual2": residual2,
        "stored_r_phi": math.sqrt(residual2 / norm_current),
        "rebuilt_r_phi": math.sqrt(residual2 / norm_current),
    }


def reducer_trajectory(target: object, rows: list[dict[str, int | float]]) -> object:
    values = shape_primitives(rows)
    return target.TrajectoryRow(
        values["dot_cp"],
        values["norm_current2"],
        values["norm_previous2"],
        values["scale_current"],
        values["residual2"],
        values["stored_r_phi"],
    )


def trajectory_table(
    rows: list[dict[str, int | float]],
    *,
    poison_early_scale: float | None = None,
) -> bytes:
    """Build the existing exact decimal/hex nine-pair raw trajectory table."""
    x9 = shape_primitives(rows)
    records: list[list[str]] = []
    for state_to in range(1, 10):
        values = {
            "k_current": 1.0,
            "k_previous": 1.0,
            "leak_delta": 0.0,
            "leak_scale_current": 1.0,
            "leak_scale_previous": 1.0,
            "leak_scale": 1.0,
            "dot_cp": 1.0,
            "norm_current2": 1.0,
            "norm_previous2": 1.0,
            "scale_current": 1.0,
            "residual2": 0.0,
            "stored_r_rho": 0.0,
            "rebuilt_r_rho": 0.0,
            "stored_r_leak": 0.0,
            "rebuilt_r_leak": 0.0,
            "stored_r_phi": 0.0,
            "rebuilt_r_phi": 0.0,
        }
        if state_to == 1 and poison_early_scale is not None:
            values["scale_current"] = poison_early_scale
            values["dot_cp"] = poison_early_scale
        if state_to == 9:
            values.update(x9)
        record = [str(state_to - 1), str(state_to), "24"]
        for name in TRAJECTORY_FLOAT_FIELDS:
            value = values[name]
            record.extend((f"{value:.17e}", f"{bits(value):016X}"))
        records.append(record)
    return encode_tsv(TRAJECTORY_HEADER, records)


def mutate_tsv(raw: bytes, row: int, column: str, value: str) -> bytes:
    records = list(csv.reader(raw.decode("ascii").splitlines(), delimiter="\t"))
    records[row][records[0].index(column)] = value
    return ("\n".join("\t".join(record) for record in records) + "\n").encode(
        "ascii"
    )


def add5(values: dict[str, float]) -> float:
    return ((((values["collision"] + values["self"])
              + values["fission"]) + values["scatter_used"])
            + values["axial"])


def frozen_state(row: dict[str, int | float], step: int) -> dict[str, float]:
    phi = float(row[f"phi{step}"])
    qf = float(row[f"qf{step}"])
    values = {
        "collision": -f32(float(row[f"tx{step}"]) * phi),
        "self": f32(float(row[f"s0_{step}"]) * phi),
        "fission": qf,
        "scatter_used": float(row[f"sour{step}"]) - qf,
        "axial": -f32(float(row[f"leak{step}_in"]) * phi),
    }
    values["radial"] = add5(values)
    return values


def independent_summary(
    rank1: list[dict[str, int | float]],
    rank2: list[dict[str, int | float]],
) -> dict[str, dict[str, int | float]]:
    scale1 = shape_primitives(rank1)["scale_current"]
    scale2 = shape_primitives(rank2)["scale_current"]
    result: dict[str, dict[str, int | float]] = {
        term: {field: 0.0 for field in VALUE_FIELDS if field != "count"}
        for term in TERMS
    }
    for term in TERMS:
        result[term]["count"] = len(rank1)
    for left, right in zip(rank1, rank2):
        volume = float(left["volume"])
        states1 = {step: frozen_state(left, step) for step in (8, 9)}
        states2 = {step: frozen_state(right, step) for step in (8, 9)}
        e1 = float(left["phi9"]) - scale1 * float(left["phi8"])
        e2 = float(right["phi9"]) - scale2 * float(right["phi8"])
        arm1 = {
            term: states1[9][term] - scale1 * states1[8][term]
            for term in FIVE_TERMS
        }
        arm2 = {
            term: states2[9][term] - scale2 * states2[8][term]
            for term in FIVE_TERMS
        }
        arm1["radial"] = add5(arm1)
        arm2["radial"] = add5(arm2)
        for step in (8, 9):
            cross = {
                term: states2[step][term] - states1[step][term]
                for term in FIVE_TERMS
            }
            cross["radial"] = add5(cross)
            for term in TERMS:
                integral = f"x{step}_delta_integral"
                norm2 = f"x{step}_delta_norm2"
                result[term][integral] = (
                    float(result[term][integral]) + volume * cross[term]
                )
                result[term][norm2] = (
                    float(result[term][norm2])
                    + (volume * cross[term]) * cross[term]
                )
        for term in TERMS:
            result[term]["projection_rank1"] = (
                float(result[term]["projection_rank1"])
                + (volume * e1) * arm1[term]
            )
            result[term]["projection_rank2"] = (
                float(result[term]["projection_rank2"])
                + (volume * e2) * arm2[term]
            )
    # The declared public additive identities are applied after aggregation.
    for field in (
        "projection_rank1", "projection_rank2",
        "x8_delta_integral", "x9_delta_integral",
    ):
        result["radial"][field] = add5({
            term: float(result[term][field]) for term in FIVE_TERMS
        })
    return result


class RawRhsComparisonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rank1, cls.rank2 = fixture_cells()

    def test_protocol_api_and_static_no_empirical_contract(self) -> None:
        text = PROTOCOL.read_text(encoding="utf-8", errors="strict")
        normalized = " ".join(text.split())
        required = (
            "For each arm separately, use its own global shape alignment",
            "c_r=",
            "different measured directions e1 and e2",
            "direct matched cross-rank comparison uses only common physical",
            "No magnitude cutoff, fitted weight, scalar score, or ratio",
            "It proves no convergence",
            "The public binary64 radial projection is the explicitly closed "
            "evaluation",
            "`radial` projection field is the declared algebraic sum of five "
            "independently accumulated primitive projections",
            "It is not claimed to be bit-identical to a second floating-point "
            "loop that first rounds a cellwise radial term",
            "The public radial signed integral and the directly evaluated "
            "radial squared norm",
            "Public radial projections and signed integrals apply `add5` only "
            "after those five primitive aggregates",
            "radial squared norms first apply `add5` to the five cellwise "
            "differences and then accumulate `(V * dR) * dR`",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, normalized)

        for target, names in (
            (reducer, ("read_trajectory", "compute_arm", "build_outputs")),
            (checker, (
                "comparison_reducer_source_contract", "parse_trajectory_x9",
                "compute_shape", "reconstruct_publication",
                "validate_comparison_dir", "byte_identical",
            )),
        ):
            for name in names:
                with self.subTest(module=target.__name__, function=name):
                    self.assertTrue(callable(getattr(target, name, None)))

        self.assertEqual(tuple(reducer.OUTPUT_FILES), tuple(checker.OUTPUT_FILES))
        self.assertEqual(tuple(reducer.ARM_HEADER), tuple(checker.ARM_HEADER))
        checker.comparison_reducer_source_contract(REDUCER_SOURCE)
        source = REDUCER_SOURCE.read_text(encoding="utf-8", errors="strict")
        mutations = {
            "empirical tolerance": "\nEMPIRICAL_TOLERANCE = 1.0e-6\n",
            "ratio": "\nrank_ratio = 2.0\n",
            "causal score": "\ncausal_score = 1.0\n",
            "relaxation": "\nrelaxation_alpha = 0.5\n",
        }
        with tempfile.TemporaryDirectory(prefix="spot-rhs-comparison-source-") as tmp:
            for label, suffix in mutations.items():
                with self.subTest(forbidden=label):
                    path = Path(tmp) / f"{label.replace(' ', '_')}.py"
                    path.write_text(source + suffix, encoding="utf-8")
                    with self.assertRaises(AssertionError):
                        checker.comparison_reducer_source_contract(path)

    def test_rank_specific_scales_x9_selection_and_rank_labels(self) -> None:
        primitive1 = shape_primitives(self.rank1)
        primitive2 = shape_primitives(self.rank2)
        self.assertNotEqual(
            bits(primitive1["scale_current"]),
            bits(primitive2["scale_current"]),
        )
        with tempfile.TemporaryDirectory(prefix="spot-rhs-trajectory-") as tmp:
            root = Path(tmp)
            path1 = root / "rank1.tsv"
            path2 = root / "rank2.tsv"
            path1.write_bytes(trajectory_table(self.rank1, poison_early_scale=91.0))
            path2.write_bytes(trajectory_table(self.rank2, poison_early_scale=92.0))
            reducer1 = reducer.read_trajectory(path1, "rank1")
            reducer2 = reducer.read_trajectory(path2, "rank2")
            checker1 = checker.parse_trajectory_x9(path1, "rank1")
            checker2 = checker.parse_trajectory_x9(path2, "rank2")
        for actual, expected in (
            (reducer1.scale, primitive1["scale_current"]),
            (reducer2.scale, primitive2["scale_current"]),
            (checker1.scale, primitive1["scale_current"]),
            (checker2.scale, primitive2["scale_current"]),
        ):
            self.assertEqual(bits(actual), bits(expected))

        publication = reducer.build_outputs(
            self.rank1, self.rank2, reducer1, reducer2
        )
        labels = [
            row["rank"]
            for row in csv.DictReader(
                publication["arm_scale.tsv"].decode("ascii").splitlines(),
                delimiter="\t",
            )
        ]
        self.assertEqual(labels, ["rank1", "rank2"])

        shared = reducer.TrajectoryRow(
            reducer2.dot, reducer2.norm_current, reducer2.norm_previous,
            reducer1.scale, reducer2.residual2, reducer2.rphi,
        )
        with self.assertRaises(SystemExit):
            reducer.build_outputs(self.rank1, self.rank2, reducer1, shared)
        shared_checker = checker.ShapeEvidence(
            checker2.dot, checker2.norm_current2, checker2.norm_previous2,
            checker1.scale, checker2.residual2, checker2.rphi,
        )
        with self.assertRaises(AssertionError):
            checker.bridge_shape(
                checker.compute_shape(self.rank2), shared_checker, "rank2"
            )

    def test_five_term_state_and_radial_addition_order(self) -> None:
        values = (1.0e16, -1.0e16, 1.0, 2.0, 3.0)
        expected = ((((values[0] + values[1]) + values[2]) + values[3])
                    + values[4])
        self.assertEqual(bits(reducer.explicit_five(*values)), bits(expected))
        self.assertEqual(bits(checker.add5(dict(zip(FIVE_TERMS, values)))), bits(expected))
        for rank, rows in (("rank1", self.rank1), ("rank2", self.rank2)):
            for row in rows:
                for step in (8, 9):
                    reference = frozen_state(row, step)
                    reduced = reducer.fixed_state(row, step)
                    checked = checker._state(row, step)
                    for term in TERMS:
                        with self.subTest(rank=rank, region=row["region"], step=step, term=term):
                            self.assertEqual(bits(reduced[term]), bits(reference[term]))
                            self.assertEqual(bits(checked[term]), bits(reference[term]))

    def test_independent_cross_rank_summary_arithmetic(self) -> None:
        output = reducer.build_outputs(
            self.rank1, self.rank2,
            reducer_trajectory(reducer, self.rank1),
            reducer_trajectory(reducer, self.rank2),
        )
        public = {
            row["term"]: row for row in csv.DictReader(
                output["summary.tsv"].decode("ascii").splitlines(),
                delimiter="\t",
            )
        }
        independent = independent_summary(self.rank1, self.rank2)
        self.assertEqual(tuple(public), TERMS)
        for term in TERMS:
            self.assertEqual(int(public[term]["count"]), 2)
            for field in VALUE_FIELDS[1:]:
                with self.subTest(term=term, field=field):
                    self.assertEqual(
                        bits(float(public[term][field])),
                        bits(float(independent[term][field])),
                    )

        # Strong cancellation makes the two mathematically equivalent signed
        # paths observably different in binary64.  Public projections and
        # integrals close after accumulating the five primitive fields; only
        # the radial squared norm uses the direct cellwise add5 values.
        zero = {term: 0.0 for term in FIVE_TERMS}
        cancellation_cells = (
            {
                "collision": 1.0e16,
                "self": 1.0,
                "fission": -1.0e16,
                "scatter_used": 0.0,
                "axial": 0.0,
            },
            {
                "collision": -1.0e16,
                "self": 0.0,
                "fission": 1.0e16,
                "scatter_used": 1.0,
                "axial": 0.0,
            },
        )
        bucket = reducer.Bucket()
        direct_projection = 0.0
        direct_integral = 0.0
        direct_norm2 = 0.0
        for state in cancellation_cells:
            radial = add5(state)
            direct_projection = direct_projection + radial
            direct_integral = direct_integral + radial
            direct_norm2 = direct_norm2 + radial * radial
            reducer.accumulate_cell(
                bucket,
                1.0,
                1.0,
                1.0,
                zero,
                state,
                state,
                state,
                1.0,
                1.0,
            )

        aggregate_projection = add5({
            term: bucket.terms[term]["projection_rank1"]
            for term in FIVE_TERMS
        })
        aggregate_integral = add5({
            term: bucket.terms[term]["x8_delta_integral"]
            for term in FIVE_TERMS
        })
        radial_public = reducer.radial_values(bucket)
        radial_row = reducer.rows_for_table({(): bucket}, ())[5]
        self.assertEqual(radial_row["term"], "radial")

        self.assertNotEqual(bits(direct_projection), bits(aggregate_projection))
        self.assertNotEqual(bits(direct_integral), bits(aggregate_integral))
        self.assertEqual(bits(direct_projection), bits(1.0))
        self.assertEqual(bits(aggregate_projection), bits(2.0))
        self.assertEqual(
            bits(radial_public["projection_rank1"]),
            bits(aggregate_projection),
        )
        self.assertEqual(
            bits(radial_public["x8_delta_integral"]),
            bits(aggregate_integral),
        )
        self.assertEqual(
            bits(radial_public["x8_delta_norm2"]), bits(direct_norm2)
        )
        for field in (
            "projection_rank1", "x8_delta_integral", "x8_delta_norm2"
        ):
            self.assertEqual(
                bits(float(radial_row[field])), bits(radial_public[field])
            )

    def test_geometry_material_volume_order_and_missing_key_gates(self) -> None:
        reducer.validate_geometry(self.rank1, self.rank2)
        checker._geometry_equal(self.rank1, self.rank2)
        cases = {
            "material": [dict(self.rank2[0], material=8), self.rank2[1]],
            "volume": [dict(self.rank2[0], volume=1.5), self.rank2[1]],
            "rank-key order": list(reversed(self.rank2)),
            "missing key": self.rank2[:-1],
        }
        for label, rows in cases.items():
            with self.subTest(label=label, implementation="reducer"):
                with self.assertRaises(SystemExit):
                    reducer.validate_geometry(self.rank1, rows)
            with self.subTest(label=label, implementation="checker"):
                with self.assertRaises(AssertionError):
                    checker._geometry_equal(self.rank1, rows)
        with self.assertRaises(SystemExit):
            reducer.validate_geometry(
                list(reversed(self.rank1)), list(reversed(self.rank2))
            )

    def test_nan_and_infinity_are_rejected_in_cells_and_trajectory(self) -> None:
        trajectory1 = reducer_trajectory(reducer, self.rank1)
        trajectory2 = reducer_trajectory(reducer, self.rank2)
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value, owner="cell"):
                rows = [dict(self.rank2[0], sour9=value), self.rank2[1]]
                with self.assertRaises(SystemExit):
                    reducer.build_outputs(
                        self.rank1, rows, trajectory1, trajectory2
                    )
            with self.subTest(value=value, owner="trajectory object"):
                bad = reducer.TrajectoryRow(
                    trajectory2.dot, trajectory2.norm_current,
                    trajectory2.norm_previous, value,
                    trajectory2.residual2, trajectory2.rphi,
                )
                with self.assertRaises(SystemExit):
                    reducer.build_outputs(self.rank1, self.rank2, trajectory1, bad)

        with tempfile.TemporaryDirectory(prefix="spot-rhs-nonfinite-") as tmp:
            path = Path(tmp) / "trajectory.tsv"
            path.write_bytes(trajectory_table(self.rank1))
            raw = mutate_tsv(
                path.read_bytes(), 9, "scale_current_decimal", "nan"
            )
            path.write_bytes(raw)
            with self.assertRaises(SystemExit):
                reducer.read_trajectory(path, "rank1")
            with self.assertRaises(AssertionError):
                checker.parse_trajectory_x9(path, "rank1")

    def test_five_output_tables_are_canonical_and_noncausal(self) -> None:
        output = reducer.build_outputs(
            self.rank1, self.rank2,
            reducer_trajectory(reducer, self.rank1),
            reducer_trajectory(reducer, self.rank2),
        )
        self.assertEqual(tuple(output), tuple(reducer.OUTPUT_FILES))
        self.assertEqual(set(output), OUTPUT_NAMES)
        for name, raw in output.items():
            with self.subTest(name=name):
                self.assertTrue(raw.endswith(b"\n"))
                self.assertNotIn(b"\r", raw)
                self.assertEqual(raw, raw.decode("ascii").encode("ascii"))
                lower = raw.lower()
                for forbidden in (b"ratio", b"share", b"causal", b"amplification"):
                    self.assertNotIn(forbidden, lower)
        self.assertEqual(
            tuple(output["arm_scale.tsv"].decode("ascii").splitlines()[0].split("\t")),
            tuple(checker.ARM_HEADER),
        )
        for name in ("summary.tsv", "plane.tsv", "group.tsv", "plane_group.tsv"):
            header = tuple(output[name].decode("ascii").splitlines()[0].split("\t"))
            self.assertEqual(header, tuple(checker.LONG_HEADERS[name]))
            rows = list(csv.DictReader(
                output[name].decode("ascii").splitlines(), delimiter="\t"
            ))
            self.assertEqual([row["term"] for row in rows], list(TERMS))

    def test_five_term_radial_delta_nan_and_extra_output_tampering(self) -> None:
        expected = reducer.build_outputs(
            self.rank1, self.rank2,
            reducer_trajectory(reducer, self.rank1),
            reducer_trajectory(reducer, self.rank2),
        )
        with tempfile.TemporaryDirectory(prefix="spot-rhs-publication-") as tmp:
            root = Path(tmp)
            for name, raw in expected.items():
                (root / name).write_bytes(raw)
            checker.validate_comparison_dir(root, expected)

            (root / "extra.tsv").write_text("extra\n", encoding="ascii")
            with self.assertRaises(AssertionError):
                checker.validate_comparison_dir(root, expected)
            (root / "extra.tsv").unlink()

            tamper_cases = (
                # Row 1 is C: a primitive five-term projection tamper.
                ("summary.tsv", 1, "projection_rank1", "9.0"),
                # Row 6 is R: radial must be rebuilt from C,S,F,G,A.
                ("summary.tsv", 6, "projection_rank2", "9.0"),
                # Cross-rank deltas are independently reconstructed.
                ("summary.tsv", 1, "x9_delta_integral", "9.0"),
                ("summary.tsv", 1, "x8_delta_norm2", "nan"),
            )
            for name, row, column, value in tamper_cases:
                with self.subTest(name=name, row=row, column=column):
                    original = expected[name]
                    (root / name).write_bytes(
                        mutate_tsv(original, row, column, value)
                    )
                    with self.assertRaises(AssertionError):
                        checker.validate_comparison_dir(root, expected)
                    (root / name).write_bytes(original)

    def test_ab_byte_mismatch_is_a_hard_gate(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rhs-ab-") as tmp:
            root = Path(tmp)
            left = root / "a.tsv"
            right = root / "b.tsv"
            left.write_bytes(b"same\n")
            right.write_bytes(b"same\n")
            checker.byte_identical(left, right, "rank1 cells")
            right.write_bytes(b"different\n")
            with self.assertRaises(AssertionError):
                checker.byte_identical(left, right, "rank1 cells")


if __name__ == "__main__":
    unittest.main(verbosity=2)
