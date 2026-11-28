#!/usr/bin/env python3
"""No-Dragon tests for the frozen trajectory runtime checker."""

from __future__ import annotations

from collections import Counter
from contextlib import contextmanager, redirect_stderr
import io
import json
import math
from pathlib import Path
import re
from types import SimpleNamespace
import tempfile
import unittest
from unittest import mock

import check_self_consistent_rank_trajectory_runtime as checker
import check_xsm_semantic_identity as semantic_checker
import test_xsm_semantic_identity as semantic_fixtures


ROOT = Path(__file__).resolve().parents[2]
LEVEL5 = ROOT / "validation" / "level5"
BINDING = LEVEL5 / "self_consistent_rank_trajectory_execution_binding.sha256"


class LogBuilder:
    def __init__(self, telemetry_variant: int = 0) -> None:
        self.lines: list[str] = []
        self.source_line = 1000
        self.variant = telemetry_variant

    def echo(self, payload: str) -> None:
        self.lines.append(f">|{payload}|>{self.source_line}\n")
        self.source_line += 1

    def module(self, name: str, *body: str) -> None:
        elapsed = "0.000" if self.variant == 0 else "7.250"
        memory = "0.000E+00" if self.variant == 0 else "9.500E+03"
        self.lines.append(f"->@BEGIN MODULE : {name}:\n")
        self.lines.extend(f"{line}\n" for line in body)
        self.lines.append(
            f"-->>module {name}: : time spent= {elapsed} "
            f"memory usage= {memory}\n"
        )
        self.lines.append(f"->@END MODULE   : {name}:\n")

    def finish(self) -> str:
        cpu = "0.00" if self.variant == 0 else "81.75"
        self.lines.append(f"cle2000_c: cpu time= {cpu} second\n\n")
        self.lines.append(" normal end of execution for dragon 5  Version 5.1.0\n")
        return "".join(self.lines)


def terminal_lines(keff: float) -> tuple[str, str]:
    return (
        " FLU2DR-TERM OUTER-GATE=PASS IEXTF= 1 MAXOUT= 500 "
        f"KEFF= {keff:.16E} EEXT= 1.0000000000000000E-07 "
        "EPSOUT= 5.0000000000000000E-07 "
        "EUNK= 2.0000000000000000E-07 "
        "EPSUNK= 5.0000000000000000E-07 EUNK-VALID=1",
        " FLU2DR-TERM INNER-TERMINAL ITERF= 1 MAXINR= 740 "
        "EINR= 3.0000000000000000E-07 "
        "EPSINR= 5.0000000000000000E-07 "
        "IGDEB= 371 STATE=1 NGRP= 370",
    )


def axial_asm_lines(rank: int) -> tuple[str, str]:
    return (
        "SPOASM: modal ranks across 370 groups: "
        f"min= {rank}, max= {rank} (snapshot count= 3)",
        "SPOASM: min effective removal= 1.0000000000000000E-01 "
        "at snapshot/group/mixture= 1 1 1",
    )


class RuntimeCheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.binding = checker.verify_binding(BINDING, ROOT)
        cls.states, cls.residuals = checker.publication_signature(cls.binding)

    @classmethod
    def full_log(cls, rank: int, telemetry_variant: int = 0) -> str:
        b = LogBuilder(telemetry_variant)
        b.echo("LEVEL5-TRAJECTORY-BEGIN")
        b.echo(
            "LEVEL5-TRAJECTORY-SOLVER-EPS-OUT/UNK/THER "
            "5.0E-7 5.0E-7 5.0E-7"
        )
        b.echo(f"LEVEL5-TRAJECTORY-SELECTED-RANK {rank}")
        b.echo("LEVEL5-TRAJECTORY-FIXED-WINDOW 0 9")
        b.module("RECOVER")
        b.module("RECOVER")
        b.module("GREP")
        b.echo("LEVEL5-TRAJECTORY-RADIAL-COUNT 3")

        for state, k, gbal, gmax, direct_error in cls.states:
            pmin = 1.0e-12
            b.echo(f"LEVEL5-TRAJECTORY-STATE-BEGIN {state}")
            if state:
                b.module("SPOPROJ")
                b.echo(f"LEVEL5-TRAJECTORY-RADIAL-BEGIN {state}")
                b.module("GREP")
                for plane in range(1, 4):
                    b.echo(f"SPOT-REFRESH-FS-PLANE {plane} OF 3")
                    b.module("RECOVER")
                    b.module("RECOVER")
                    b.module("EQU")
                    b.module(
                        "SPOFSRC",
                        "SPOFSRC KEFF/QSUM/QMIN/QMAX "
                        f"{cls.states[state - 1][1]:.5E} "
                        "1.00000E+00 1.00000E-01 2.00000E-01",
                    )
                    b.module("ASM")
                    b.module("FLU", *terminal_lines(1.0))
                    b.module(
                        "SPOFCHK",
                        "SPOFCHK L2/MAX/RBAL/MIN/QSUM "
                        "1.00000E-08 2.00000E-08 1.00000E-09 "
                        "1.00000E-01 1.00000E+00",
                    )
                    b.module("GREP")
                    b.module("GREP")
                    b.echo(
                        f"SPOT-REFRESH-FS-RESULT {plane} 1.0E-8 1.0E-9"
                    )
                    b.module("BACKUP")
                    b.module("BACKUP")
                for plane in range(1, 4):
                    b.module("RECOVER")
                    for _ in range(4):
                        b.module("GREP")
                    b.echo(
                        "LEVEL5-TRAJECTORY-RADIAL-PLANE "
                        f"{state} {plane} 1.0E-8 1.0E-9 1.0E-1 1.0E+0"
                    )
                b.echo(f"LEVEL5-TRAJECTORY-RADIAL-END {state}")

            b.module("ASM", *axial_asm_lines(rank))
            b.echo(f"LEVEL5-TRAJECTORY-AXIAL-FLU-BEGIN {state}")
            b.module("FLU", *terminal_lines(k))
            b.echo(f"LEVEL5-TRAJECTORY-AXIAL-FLU-END {state}")
            b.module(
                "SPOGBAL",
                f"SPOGBAL GLOBAL/MAX-GROUP {gbal:.5E} {gmax:.5E}",
                "SPOGBAL PHI MIN/MAX/WORST-RATIO "
                f"NONPOS/WORST-G/WORST-R {pmin:.5E} 1.00000E-02 "
                "1.00000E-02 0 1 1",
                "SPOGBAL PHI NEG-MASS/WORST-GROUP-MASS/WORST-GROUP-NEG "
                "0.00000E+00 1.00000E-02 0.00000E+00",
            )
            for _ in range(6):
                b.module("GREP")
            b.echo(
                "LEVEL5-TRAJECTORY-AXIAL-BALANCE "
                f"{state} {k!r} {gbal!r} {gmax!r}"
            )
            b.echo(
                "LEVEL5-TRAJECTORY-AXIAL-POSITIVITY "
                f"{state} {pmin:.16E} 0.0 0"
            )
            b.module("BACKUP")
            b.echo(f"LEVEL5-TRAJECTORY-PRE-RETURN {state}")

            if state == 7:
                b.module("EQU")
                b.echo("LEVEL5-TRAJECTORY-X7-AXIAL-SAVED")
            elif state == 8:
                b.module("BACKUP")
                b.module("EQU")
                b.echo("LEVEL5-TRAJECTORY-X8-PRE-RETURN-SAVED")
            elif state == 9:
                b.module("BACKUP")
                b.module("EQU")
                b.module("EQU")
                b.echo("LEVEL5-TRAJECTORY-X9-PRE-RETURN-SAVED")

            b.module(
                "SPOLEAK",
                f"SPOLEAK ITER K {k:.16E}",
                "SPOLEAK DIRECT ERROR/MIN/MAX "
                f"{direct_error:.16E} -1.0000000000000000E-03 "
                "2.0000000000000000E-03",
            )
            b.echo(
                f"LEVEL5-TRAJECTORY-DIRECT-RETURN {state} {direct_error!r}"
            )
            b.echo(
                f"LEVEL5-STATE {state} {k!r} {gbal!r} {gmax!r} "
                f"{direct_error!r}"
            )

            if state == 0:
                b.module("BACKUP")
                b.module("BACKUP")
            else:
                if state == 6:
                    b.module("BACKUP")
                    b.echo("LEVEL5-TRAJECTORY-X6-COMPLETE-SAVED")
                _, rho, leak, phi = cls.residuals[state - 1]
                res2 = phi * phi
                b.module(
                    "SPOCONV",
                    "SPOCONV RRHO/RLEAK/RPHI "
                    f"{rho:.5E} {leak:.5E} {phi:.5E}",
                    "SPOCONV PHI DOT/NC2/NP2/RES2/SCALE "
                    "1.0000000000000000E+00 1.0000000000000000E+00 "
                    f"1.0000000000000000E+00 {res2:.17E} "
                    "1.0000000000000000E+00",
                )
                for _ in range(3):
                    b.module("GREP")
                b.echo(
                    "LEVEL5-TRAJECTORY-RESIDUAL "
                    f"{state} {rho:.15E} {leak:.15E} {phi:.15E}"
                )
                b.echo(
                    "LEVEL5-RESIDUAL "
                    f"{state} {rho:.15E} {leak:.15E} {phi:.15E}"
                )
                b.module("BACKUP")
                b.module("BACKUP")
                if state == 9:
                    b.module("BACKUP")
                    b.echo("LEVEL5-TRAJECTORY-X9-COMPLETE-SAVED")

            b.echo(
                "LEVEL5-TRAJECTORY-STATE-END "
                f"{state} {k!r} {gbal!r} {gmax!r} {pmin:.16E} "
                f"0.0 0 {direct_error!r}"
            )

        b.echo("LEVEL5-TRAJECTORY-WINDOW-COMPLETE 9")
        return b.finish()

    @contextmanager
    def log_file(self, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.log"
            path.write_text(text, encoding="ascii")
            yield path

    def assert_log_rejected(self, text: str, rank: int = 1) -> None:
        with self.log_file(text) as path:
            with self.assertRaises(AssertionError):
                checker.audit_log(path, rank, "negative")

    def test_frozen_binding_publication_and_raw_controls(self) -> None:
        self.assertEqual(len(self.binding), 65)
        self.assertEqual(len(self.states), 10)
        self.assertEqual(len(self.residuals), 9)
        self.assertEqual(len(checker.OUTPUT_FILES), 9)
        self.assertEqual(len(checker.RANK1_RAW_OUTPUT_SHA256), 4)
        self.assertEqual(len(checker.RANK1_SEMANTIC_OUTPUT), 4)
        for name, expected in checker.RANK1_RAW_OUTPUT_SHA256.items():
            path = self.binding[checker.RANK1_CONTROL_PATHS[name]]
            self.assertEqual(checker.sha256(path), expected)
        self.assertEqual(
            set(checker.RANK1_CONTROL_PATHS),
            set(checker.RANK1_RAW_OUTPUT_SHA256)
            | set(checker.RANK1_SEMANTIC_OUTPUT),
        )

    def test_static_checker_is_hash_frozen_and_reused(self) -> None:
        template = LEVEL5 / "self_consistent_rank_trajectory.x2m"
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            rank1 = temp / "rank1.x2m"
            rank2 = temp / "rank2.x2m"
            text = template.read_text(encoding="ascii")
            rank1.write_text(text, encoding="ascii")
            rank2.write_text(
                text.replace(
                    "INTEGER spod_rank := 1 ;",
                    "INTEGER spod_rank := 2 ;",
                    1,
                ),
                encoding="ascii",
            )
            checker.invoke_static_checker(SimpleNamespace(
                protocol=LEVEL5 / "self_consistent_rank_trajectory_protocol.md",
                protocol_lock=LEVEL5 / "self_consistent_rank_trajectory_protocol.sha256",
                deck=template,
                rank1_deck=rank1,
                rank2_deck=rank2,
                spot_ref_fs=ROOT / "data" / "SpotRefFS.c2m",
                spot_plane_fs=ROOT / "data" / "SpotPlaneFS.c2m",
            ))

    def test_semantic_checker_is_hash_frozen_and_record_bitwise(self) -> None:
        self.assertEqual(
            checker.sha256(Path(semantic_checker.__file__)),
            checker.SEMANTIC_CHECKER_SHA256,
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            accepted = root / "accepted.xsm"
            generated = root / "generated.xsm"
            semantic_fixtures.write_fixture(accepted, layout_variant=0)
            info = semantic_fixtures.write_fixture(generated, layout_variant=1)
            reader = semantic_checker.XsmReader(accepted, "expected")
            reader.parse()
            summary = semantic_checker.reader_summary(reader)
            expected = {
                "words": info.words,
                "nodes": summary["logical_nodes"],
                "records": summary["logical_kind_counts"].get("record", 0),
                "value_bytes": summary["record_value_bytes"],
                "canonical_sha256": summary["canonical_sha256"],
            }
            result = checker.semantic_identity_control(
                generated, accepted, "synthetic", expected
            )
            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["left"]["file_sha256"], checker.sha256(accepted))
            self.assertEqual(result["right"]["file_sha256"], checker.sha256(generated))
            self.assertNotEqual(
                result["left"]["file_sha256"], result["right"]["file_sha256"]
            )
            self.assertEqual(
                result["left"]["canonical_sha256"],
                result["right"]["canonical_sha256"],
            )
            self.assertEqual(result["comparison"]["metadata_difference_count"], 0)
            self.assertEqual(result["comparison"]["value_difference_count"], 0)
            self.assertTrue(result["checks"]["clean_packed"]["passed"])
            self.assertTrue(result["checks"]["expected"]["passed"])
            raw = bytearray(generated.read_bytes())
            raw[info.alpha_payload_byte] ^= 1
            generated.write_bytes(raw)
            with self.assertRaisesRegex(AssertionError, "semantic control"):
                checker.semantic_identity_control(
                    generated, accepted, "synthetic mutation", expected
                )

    def test_binding_hash_rejects_a_modified_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binding.sha256"
            raw = BINDING.read_bytes()
            path.write_bytes(b"0" + raw[1:])
            with self.assertRaisesRegex(AssertionError, "binding SHA-256"):
                checker.verify_binding(path, ROOT)

    def test_input_manifest_inventory_hash_and_lock_are_strict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "source"
            inputs = base / "inputs"
            source.mkdir()
            inputs.mkdir()
            required: list[Path] = []
            for name, payload in (("alpha.txt", b"alpha\n"), ("beta.txt", b"beta\n")):
                original = source / name
                original.write_bytes(payload)
                required.append(original)
                (inputs / name).write_bytes(payload)
            manifest = base / "input_manifest.sha256"
            manifest.write_text(
                "".join(
                    f"{checker.sha256(inputs / name)}  inputs/{name}\n"
                    for name in ("alpha.txt", "beta.txt")
                ),
                encoding="ascii",
            )
            lock = base / "input_manifest_lock.sha256"
            lock.write_text(
                f"{checker.sha256(manifest)}  input_manifest.sha256\n",
                encoding="ascii",
            )
            checker.verify_input_manifest(manifest, lock, required)

            lock.write_text(f"{'0' * 64}  input_manifest.sha256\n", encoding="ascii")
            with self.assertRaises(AssertionError):
                checker.verify_input_manifest(manifest, lock, required)
            lock.write_text(
                f"{checker.sha256(manifest)}  input_manifest.sha256\n",
                encoding="ascii",
            )
            (inputs / "extra.txt").write_text("extra\n", encoding="ascii")
            with self.assertRaises(AssertionError):
                checker.verify_input_manifest(manifest, lock, required)
            (inputs / "extra.txt").unlink()
            (inputs / "alpha.txt").write_text("changed\n", encoding="ascii")
            with self.assertRaises(AssertionError):
                checker.verify_input_manifest(manifest, lock, required)

    def test_full_module_expansion_has_revision4_census_and_order(self) -> None:
        trace = checker.expected_module_trace()
        self.assertEqual(len(trace), 627)
        self.assertEqual(Counter(trace), checker.EXPECTED_MODULE_COUNTS)
        self.assertEqual(
            [name for name in trace if name in checker.SCIENCE_MODULES],
            checker.expected_science_trace(),
        )
        self.assertEqual(Counter(trace)["BACKUP"], 88)
        self.assertEqual(Counter(trace)["EQU"], 31)

    def test_complete_rank1_log_passes_all_runtime_audits(self) -> None:
        text = self.full_log(1)
        self.assertEqual(
            checker.seed_checker.module_census(text),
            checker.expected_module_trace(),
        )
        with self.log_file(text) as path:
            audit = checker.audit_log(path, 1, "rank1 synthetic")
        self.assertEqual(audit.rank, 1)
        self.assertEqual(len(audit.states), 10)
        self.assertEqual(len(audit.residuals), 9)
        self.assertEqual(audit.axial_outer_iterations, (1,) * 10)
        self.assertEqual(audit.axial_inner_iterations, (1,) * 10)

    def test_source_listing_is_distinct_from_executed_failure_record(self) -> None:
        text = self.full_log(1)
        unexecuted_source = (
            'ECHO "LEVEL5-TRAJECTORY-INVALID-RADIAL-COUNT" nsnap ;\n'
            '<|ECHO "LEVEL5-TRAJECTORY-INVALID-RADIAL-COUNT" nsnap ; |<0043\n'
        )
        with self.log_file(unexecuted_source + text) as path:
            checker.audit_log(path, 1, "source-listing regression")

        executed = (
            ">|LEVEL5-TRAJECTORY-INVALID-RADIAL-COUNT 2 |>0043\n" + text
        )
        with self.log_file(executed) as path:
            with self.assertRaisesRegex(
                AssertionError, "executed invalid-radial-count"
            ):
                checker.audit_log(path, 1, "executed-failure regression")

        whitespace_wrapped = (
            "   >|LEVEL5-TRAJECTORY-INVALID-RADIAL-COUNT 2 |>0043\n" + text
        )
        with self.log_file(whitespace_wrapped) as path:
            with self.assertRaisesRegex(
                AssertionError, "executed invalid-radial-count"
            ):
                checker.audit_log(path, 1, "whitespace executed-failure regression")

    def test_terminal_cap_and_residual_gates_are_strict(self) -> None:
        text = self.full_log(1)
        # One iteration is admissible; only reaching the declared cap fails.
        with self.log_file(text) as path:
            checker.audit_log(path, 1, "one-iteration terminal")
        self.assert_log_rejected(text.replace("IEXTF= 1", "IEXTF= 500", 1))
        self.assert_log_rejected(text.replace("ITERF= 1", "ITERF= 740", 1))
        self.assert_log_rejected(text.replace(
            "EEXT= 1.0000000000000000E-07",
            "EEXT= 5.0000000000000000E-07",
            1,
        ))

    def test_rank_removal_balance_radial_and_direct_negatives(self) -> None:
        text = self.full_log(1)
        cases = {
            "actual rank": text.replace(
                "min= 1, max= 1 (snapshot count= 3)",
                "min= 2, max= 2 (snapshot count= 3)",
                1,
            ),
            "removal": text.replace(
                "min effective removal= 1.0000000000000000E-01",
                "min effective removal= 0.0000000000000000E+00",
                1,
            ),
            "positivity": text.replace(
                "NONPOS/WORST-G/WORST-R 1.00000E-12",
                "NONPOS/WORST-G/WORST-R -1.00000E-12",
                1,
            ),
            "radial qsum": text.replace(
                "1.00000E+00 1.00000E-01",
                "0.00000E+00 1.00000E-01",
                1,
            ),
            "direct": text.replace(
                "SPOLEAK DIRECT ERROR/MIN/MAX 1.4661810000000000E-03",
                "SPOLEAK DIRECT ERROR/MIN/MAX -1.4661810000000000E-03",
                1,
            ),
        }
        for label, modified in cases.items():
            with self.subTest(label=label):
                self.assert_log_rejected(modified)

    def test_short_spoconv_display_corroborates_binary64_echo(self) -> None:
        text = self.full_log(1)
        first = re.search(
            r"^SPOCONV RRHO/RLEAK/RPHI .*$", text, re.MULTILINE
        )
        self.assertIsNotNone(first)
        # The valid synthetic log deliberately uses E13.5-equivalent summary
        # values beside the longer DOUBLE ECHO values.
        with self.log_file(text) as path:
            checker.audit_log(path, 1, "short SPOCONV display")
        modified = text[:first.start()] + (
            "SPOCONV RRHO/RLEAK/RPHI 9.99999E+00 9.99999E+00 9.99999E+00"
        ) + text[first.end():]
        self.assert_log_rejected(modified)

    def test_e15_echo_is_a_decimal_projection_not_a_binary64_round_trip(self) -> None:
        exact = float.fromhex("0x1.1585dc54d5c81p-10")
        token = "1.058665821991573E-03"
        parsed = float(token)
        self.assertEqual(
            parsed,
            math.nextafter(math.nextafter(exact, math.inf), math.inf),
        )
        self.assertTrue(checker.e15_display_matches(exact, token))
        self.assertFalse(
            checker.e15_display_matches(exact, "1.058665821991572E-03")
        )
        self.assertFalse(
            checker.e15_display_matches(exact, "1.0586658219915730E-03")
        )

    def test_runtime_rphi_gate_preserves_the_original_echo_token(self) -> None:
        text = self.full_log(1)
        phi = self.residuals[0][3]
        canonical = f" {phi:.15E}|>"
        noncanonical = f" {phi:.15E}".replace("E", "0E", 1) + "|>"
        self.assertEqual(text.count(canonical), 2)
        self.assert_log_rejected(text.replace(canonical, noncanonical, 2))

    def test_declared_print_precision_includes_decimal_half_step(self) -> None:
        self.assertTrue(checker.printed_close(3.588425e-3, 3.58842e-3))
        self.assertFalse(checker.printed_close(3.588431e-3, 3.58842e-3))
        # The interval belongs to the displayed operand and is bounded by
        # adjacent display values.  Those two spacings differ at a decade.
        self.assertTrue(checker.printed_close(0.9999994, 0.999999))
        self.assertFalse(checker.printed_close(0.9999996, 0.999999))
        self.assertFalse(checker.printed_close(1.0, 0.999999))
        self.assertTrue(checker.printed_close(0.9999995, 1.00000))
        self.assertFalse(checker.printed_close(0.9999994, 1.00000))
        self.assertTrue(checker.printed_close(1.000005, 1.00000))
        self.assertFalse(checker.printed_close(1.000006, 1.00000))
        self.assertTrue(checker.printed_close(0.0, 0.0))
        self.assertFalse(checker.printed_close(1.0e-99, 0.0))
        with self.assertRaisesRegex(AssertionError, "declared precision"):
            checker.printed_close(1.234567, 1.234567, 5)

    def test_module_order_and_normal_epilogue_are_mandatory(self) -> None:
        text = self.full_log(1)
        self.assert_log_rejected(text.replace(
            "->@BEGIN MODULE : GREP:", "->@BEGIN MODULE : BACKUP:", 1
        ))
        self.assert_log_rejected(text.replace(
            " normal end of execution for dragon 5  Version 5.1.0\n", "", 1
        ))
        self.assert_log_rejected(text.replace(
            "LEVEL5-TRAJECTORY-WINDOW-COMPLETE 9", "", 1
        ))

    def make_small_branch(self, root: Path, rank: int, variant: int) -> None:
        root.mkdir()
        (root / "run.status").write_text("0\n", encoding="ascii")
        (root / "run.err").write_bytes(b"")
        (root / "run.log").write_text(
            self.full_log(rank, variant), encoding="ascii"
        )
        lock = checker.seed_lock_text()
        (root / "seed_before.sha256").write_text(lock, encoding="ascii")
        (root / "seed_after.sha256").write_text(lock, encoding="ascii")
        for name in checker.SEED_FILES:
            (root / name).write_bytes(f"dummy-{name}\n".encode("ascii"))
        for name in checker.OUTPUT_FILES:
            (root / name).write_bytes(f"same-{name}\n".encode("ascii"))

    def test_pair_normalizes_only_telemetry_and_compares_nine_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            left, right = base / "rank2_a", base / "rank2_b"
            self.make_small_branch(left, 2, 0)
            self.make_small_branch(right, 2, 1)
            real_sha256 = checker.sha256

            def test_sha256(path: Path) -> str:
                if path.name in checker.SEED_SHA256:
                    return checker.SEED_SHA256[path.name]
                return real_sha256(path)

            with mock.patch.object(checker, "sha256", side_effect=test_sha256):
                audit = checker.audit_pair(left, right, 2, {})
                self.assertEqual(len(audit.outputs), 9)
                (right / "state8_axial.xsm").write_bytes(b"different\n")
                with self.assertRaisesRegex(AssertionError, "raw output differs"):
                    checker.audit_pair(left, right, 2, {})

    def test_status_seed_locks_and_stage_arguments_reject_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            branch = Path(directory) / "rank2"
            self.make_small_branch(branch, 2, 0)
            real_sha256 = checker.sha256

            def test_sha256(path: Path) -> str:
                if path.name in checker.SEED_SHA256:
                    return checker.SEED_SHA256[path.name]
                return real_sha256(path)

            with mock.patch.object(checker, "sha256", side_effect=test_sha256):
                checker.branch_paths(branch, "rank2")
                (branch / "run.status").write_text("1\n", encoding="ascii")
                with self.assertRaises(AssertionError):
                    checker.branch_paths(branch, "rank2")
                (branch / "run.status").write_text("0\n", encoding="ascii")
                (branch / "seed_after.sha256").write_text(
                    f"{'0' * 64}  wrong\n", encoding="ascii"
                )
                with self.assertRaises(AssertionError):
                    checker.branch_paths(branch, "rank2")

        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            checker.arguments(["--stage", "final"])

    def test_json_is_deterministic_and_leaves_raw_classification_pending(self) -> None:
        text = self.full_log(2)
        with self.log_file(text) as path:
            audit = checker.audit_log(path, 2, "json")
        result = {
            "format": checker.FORMAT,
            "stage": "final",
            "status": "pass",
            "rank2": checker.audit_to_json(audit),
            "raw_binary64_classification": "pending",
        }
        first = json.dumps(result, sort_keys=True, separators=(",", ":"))
        second = json.dumps(result, sort_keys=True, separators=(",", ":"))
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first)["raw_binary64_classification"], "pending")
        self.assertEqual(json.loads(first)["rank2"]["semantic_controls"], {})
        self.assertNotIn("pareto", first.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
