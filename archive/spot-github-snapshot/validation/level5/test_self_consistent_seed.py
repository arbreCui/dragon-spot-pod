#!/usr/bin/env python3
"""Focused tests for the frozen common-seed checker."""

from __future__ import annotations

from argparse import Namespace
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import check_self_consistent_seed as target


HERE = Path(__file__).resolve().parent
DECK = HERE / "self_consistent_seed.x2m"
PROTOCOL = HERE / "self_consistent_rank_trajectory_protocol.md"
PROTOCOL_LOCK = HERE / "self_consistent_rank_trajectory_protocol.sha256"
XSM_SEMANTIC_CHECKER = HERE / "check_xsm_semantic_identity.py"
REVISION2_FAILURE_MANIFEST = (
    HERE / "upstream/revision2_failure_artifact_manifest.sha256"
)
if not REVISION2_FAILURE_MANIFEST.is_file():
    REVISION2_FAILURE_MANIFEST = (
        HERE.parent
        / "artifacts/level5-self-consistent-seed-revision2-control-failure"
        / "artifact_manifest.sha256"
    )


def digest_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def echo(payload: str, line: int) -> str:
    return f">|{payload}|>{line:04d}\n"


def module(name: str, time: str, memory: str) -> str:
    return (
        f"->@BEGIN MODULE : {name}:\n"
        f"->@END MODULE   : {name}:\n"
        f"-->>MODULE {name}: : TIME SPENT={time} MEMORY USAGE={memory}\n"
    )


def semantic_side(file_sha256: str) -> dict[str, object]:
    return {
        "bytes": 4 * target.MACROLIB_PHYSICAL_WORDS,
        "canonical_sha256": target.MACROLIB_CANONICAL_SHA256,
        "directory_extent_count": target.MACROLIB_DIRECTORY_EXTENTS,
        "file_sha256": file_sha256,
        "highest_address_words": target.MACROLIB_PHYSICAL_WORDS,
        "logical_kind_counts": target.MACROLIB_KIND_COUNTS,
        "logical_nodes": target.MACROLIB_LOGICAL_NODES,
        "physical_coverage": {
            "clean_packed": True,
            "first_gaps": [],
            "first_overlaps": [],
            "full_nonoverlapping_logical_coverage": True,
            "gap_count": 0,
            "gap_words": 0,
            "overlap_count": 0,
            "overlap_words": 0,
            "owned_words_with_multiplicity": target.MACROLIB_PHYSICAL_WORDS,
            "trailing_words_after_highest": 0,
        },
        "physical_words": target.MACROLIB_PHYSICAL_WORDS,
        "record_type_counts": target.MACROLIB_TYPE_COUNTS,
        "record_value_bytes": target.MACROLIB_RECORD_VALUE_BYTES,
    }


def semantic_report(left_sha256: str, right_sha256: str) -> bytes:
    requested = {
        "canonical_sha256": target.MACROLIB_CANONICAL_SHA256,
        "nodes": target.MACROLIB_LOGICAL_NODES,
        "records": target.MACROLIB_RECORDS,
        "value_bytes": target.MACROLIB_RECORD_VALUE_BYTES,
        "words": target.MACROLIB_PHYSICAL_WORDS,
    }
    passed = {key: True for key in requested}
    result = {
        "checks": {
            "clean_packed": {
                "left": True,
                "passed": True,
                "required": True,
                "right": True,
            },
            "expected": {
                "left": passed,
                "passed": True,
                "requested": requested,
                "right": passed,
            },
            "semantic_identity": {"passed": True},
        },
        "comparison": {
            "bitwise_equal_record_count": target.MACROLIB_RECORDS,
            "bitwise_equal_record_value_bytes": (
                target.MACROLIB_RECORD_VALUE_BYTES
            ),
            "metadata_difference_count": 0,
            "metadata_difference_output_truncated": False,
            "metadata_differences": [],
            "only_left": [],
            "only_left_count": 0,
            "only_right": [],
            "only_right_count": 0,
            "path_difference_output_truncated": False,
            "path_sets_equal": True,
            "semantic_bitwise_equal": True,
            "value_difference_count": 0,
            "value_difference_output_truncated": False,
            "value_differences": [],
        },
        "format": target.XSM_SEMANTIC_FORMAT,
        "left": semantic_side(left_sha256),
        "ok": True,
        "right": semantic_side(right_sha256),
        "status": "pass",
    }
    return (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")


def synthetic_log(
    *, telemetry: str = "1.000", memory: str = "2.000E+03",
    cpu: str = "9.00", keff: str = "1.2345678901234567E+00",
) -> str:
    pieces = [echo("LEVEL5-SEED-BEGIN", 20)]
    pieces.append(
        echo(
            "LEVEL5-SEED-SOLVER-EPS-OUT/UNK/THER  "
            "5.000000e-07  5.000000e-07  5.000000e-07",
            21,
        )
    )
    source_line = 30
    for index, temperature in target.SNAPSHOTS:
        rendered = f"{temperature:.6e}"
        pieces.append(
            echo(
                f"LEVEL5-SEED-SNAPSHOT-BEGIN {index} {rendered}",
                source_line,
            )
        )
        pieces.append(
            echo(
                f"SpotSnapBld: T_comb=  {rendered} C  "
                f"T_comb_K=  {temperature + 273.15:.6e}",
                80,
            )
        )
        for name in ("LIB", "SALT", "TONE", "SALT", "MCCGT", "ASM"):
            pieces.append(module(name, telemetry, memory))
        pieces.append(echo("SpotSnapBld: FLU TYPE K (no buckling)", 159))
        pieces.append("->@BEGIN MODULE : FLU:\n")
        pieces.append(
            " FLU2DR-TERM OUTER-GATE=PASS IEXTF=     8 MAXOUT=   500 "
            f"KEFF=  {keff} EEXT=  1.00000000E-08 "
            "EPSOUT=  4.99999999E-07 EUNK=  4.00000000E-07 "
            "EPSUNK=  4.99999999E-07 EUNK-VALID=1\n"
        )
        pieces.append(
            " FLU2DR-TERM INNER-TERMINAL ITERF=     1 MAXINR=   740 "
            "EINR=  3.00000000E-07 EPSINR=  4.99999999E-07 "
            "IGDEB=   371 STATE=1 NGRP=   370\n"
        )
        pieces.append("->@END MODULE   : FLU:\n")
        pieces.append(
            f"-->>MODULE FLU: : TIME SPENT={telemetry} "
            f"MEMORY USAGE={memory}\n"
        )
        pieces.append(module("GREP", telemetry, memory))
        pieces.append(
            echo(
                f"SpotSnapBld: snap K_TYPEK_radial =  1.234568e+00  "
                f"(T_comb=  {rendered} C)",
                165,
            )
        )
        for _ in range(4):
            pieces.append(module("BACKUP", telemetry, memory))
        pieces.append(
            echo(
                f"LEVEL5-SEED-SNAPSHOT-END {index} {rendered}",
                source_line + 1,
            )
        )
        source_line += 10

    pieces.append(echo("LEVEL5-SEED-RADIAL-TRACK-BOUND", 68))
    pieces.append(echo("LEVEL5-SEED-AXIAL-TRACK-BEGIN", 70))
    pieces.append(module("GEO", telemetry, memory))
    pieces.append(module("SPOT", telemetry, memory))
    pieces.append(echo("LEVEL5-SEED-AXIAL-TRACK-END", 80))
    pieces.append(echo("LEVEL5-SEED-AXIAL-MACROLIB-BEGIN", 81))
    pieces.append(module("SPOLIB", telemetry, memory))
    pieces.append(echo("LEVEL5-SEED-AXIAL-MACROLIB-END", 83))
    pieces.append(echo("LEVEL5-SEED-OUTPUT-BEGIN", 84))
    pieces.append(module("BACKUP", telemetry, memory))
    pieces.append(module("EQU", telemetry, memory))
    pieces.append(module("EQU", telemetry, memory))
    pieces.append(echo("LEVEL5-SEED-OUTPUT-END", 88))
    pieces.append(echo("LEVEL5-SEED-COMPLETE", 89))
    pieces.append(f"cle2000_c: cpu time= {cpu} second\n\n")
    pieces.append(" normal end of execution for dragon 5  Version 5.1.0\n")
    pieces.append(" check for warning in listing\n")
    pieces.append(" before assuming your run was successful\n")
    return "".join(pieces)


def make_final_fixture(root: Path) -> Namespace:
    inputs = root / "inputs"
    accepted = inputs / "accepted"
    upstream = inputs / "upstream"
    run_a = root / "seed_a"
    run_b = root / "seed_b"
    canonical = root / "canonical"
    for directory in (inputs, accepted, upstream, run_a, run_b, canonical):
        directory.mkdir()

    copied = {
        "self_consistent_seed.x2m": DECK,
        "self_consistent_rank_trajectory_protocol.md": PROTOCOL,
        "self_consistent_rank_trajectory_protocol.sha256": PROTOCOL_LOCK,
        "check_self_consistent_seed.py": Path(target.__file__).resolve(),
        "check_xsm_semantic_identity.py": XSM_SEMANTIC_CHECKER,
    }
    for name, source in copied.items():
        shutil.copyfile(source, inputs / name)
    shutil.copyfile(
        REVISION2_FAILURE_MANIFEST,
        upstream / "revision2_failure_artifact_manifest.sha256",
    )

    payload_bytes = {
        "initial_axial_macrolib.xsm": b"synthetic generated axial macrolib\n",
        "initial_axial_track.xsm": b"synthetic accepted axial track\n",
        "initial_radial_track.bin": b"synthetic radial sequential bytes\n",
        "initial_snapshots.xsm": b"synthetic three-snapshot archive\n",
    }
    for directory in (run_a, run_b, canonical):
        for name, payload in payload_bytes.items():
            (directory / name).write_bytes(payload)
    (accepted / "accepted_axial_track.xsm").write_bytes(
        payload_bytes["initial_axial_track.xsm"]
    )
    (accepted / "accepted_axial_macrolib.xsm").write_bytes(
        b"synthetic accepted but differently serialized axial macrolib\n"
    )
    (run_a / "run.log").write_text(
        synthetic_log(telemetry="1.000", memory="2.000E+03", cpu="9.00"),
        encoding="ascii",
    )
    (run_b / "run.log").write_text(
        synthetic_log(telemetry="7.500", memory="8.250E+07", cpu="12.00"),
        encoding="ascii",
    )
    for directory in (run_a, run_b):
        (directory / "run.err").write_bytes(b"")
        (directory / "run.status").write_bytes(b"0\n")

    semantic_report_path = root / "accepted_axial_macrolib.semantic.json"
    semantic_report_path.write_bytes(
        semantic_report(
            digest_bytes(
                (accepted / "accepted_axial_macrolib.xsm").read_bytes()
            ),
            digest_bytes(
                (canonical / "initial_axial_macrolib.xsm").read_bytes()
            ),
        )
    )

    seed_lock = root / "seed_lock.sha256"
    seed_lock.write_text(
        "".join(
            f"{target.sha256(canonical / name)}  canonical/{name}\n"
            for name in target.PAYLOADS
        ),
        encoding="ascii",
    )
    manifest = root / "input_manifest.sha256"
    manifest.write_text(
        "\n".join(
            f"{target.sha256(path)}  {path.relative_to(root).as_posix()}"
            for path in sorted(
                (item for item in inputs.rglob("*") if item.is_file()),
                key=lambda item: item.relative_to(root).as_posix(),
            )
        )
        + "\n",
        encoding="ascii",
    )
    manifest_lock = root / "input_manifest_lock.sha256"
    manifest_lock.write_text(
        f"{target.sha256(manifest)}  input_manifest.sha256\n",
        encoding="ascii",
    )
    return Namespace(
        deck=inputs / "self_consistent_seed.x2m",
        protocol=inputs / "self_consistent_rank_trajectory_protocol.md",
        protocol_lock=(
            inputs / "self_consistent_rank_trajectory_protocol.sha256"
        ),
        run_a=run_a,
        run_b=run_b,
        canonical=canonical,
        seed_lock=seed_lock,
        accepted_track=accepted / "accepted_axial_track.xsm",
        accepted_macrolib=accepted / "accepted_axial_macrolib.xsm",
        xsm_semantic_checker=inputs / "check_xsm_semantic_identity.py",
        macrolib_semantic_report=semantic_report_path,
        input_manifest=manifest,
        input_manifest_lock=manifest_lock,
    )


def accepted_hash_patch(args: Namespace):
    return patch.multiple(
        target,
        ACCEPTED_AXIAL_TRACK_SHA256=target.sha256(args.accepted_track),
        ACCEPTED_AXIAL_MACROLIB_RAW_SHA256=target.sha256(
            args.accepted_macrolib
        ),
    )


def semantic_replay_patch(
    args: Namespace, *, returncode: int = 0, stderr: bytes = b"",
    stdout: bytes | None = None,
):
    if stdout is None:
        stdout = args.macrolib_semantic_report.read_bytes()
    completed = target.subprocess.CompletedProcess(
        args=(), returncode=returncode, stdout=stdout, stderr=stderr
    )
    return patch.object(target.subprocess, "run", return_value=completed)


def rewrite_input_manifest(args: Namespace) -> None:
    root = args.input_manifest.parent
    inputs = root / "inputs"
    args.input_manifest.write_text(
        "\n".join(
            f"{target.sha256(path)}  {path.relative_to(root).as_posix()}"
            for path in sorted(
                (item for item in inputs.rglob("*") if item.is_file()),
                key=lambda item: item.relative_to(root).as_posix(),
            )
        )
        + "\n",
        encoding="ascii",
    )
    args.input_manifest_lock.write_text(
        f"{target.sha256(args.input_manifest)}  input_manifest.sha256\n",
        encoding="ascii",
    )


class SelfConsistentSeedTest(unittest.TestCase):
    def test_frozen_protocol_and_static_deck_pass(self) -> None:
        target.protocol_contract(PROTOCOL, PROTOCOL_LOCK)
        target.deck_contract(DECK)

    def test_static_axial_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tampered = Path(temporary) / "self_consistent_seed.x2m"
            text = DECK.read_text(encoding="ascii")
            tampered.write_text(
                text.replace(
                    "MACRO_SEED := MACROLIB3 ;",
                    "MACRO_SEED := MACROLIB3 ;\n"
                    "MODULE ASM: ;\n"
                    "SYS := ASM: MACROLIB3 TRKAX SNAP :: "
                    "SPOD selected_rank ;",
                ),
                encoding="ascii",
            )
            with self.assertRaises(AssertionError):
                target.deck_contract(tampered)

    def test_static_track_binding_tamper_is_rejected(self) -> None:
        original = DECK.read_text(encoding="ascii")
        temporary_declaration = "SEQ_BINARY TRACK_f ;"
        persistent_declaration = "SEQ_BINARY TRACK_f :: FILE './TRACK_f' ;"
        early = (
            original.replace(temporary_declaration, "__TEMP__", 1)
            .replace(persistent_declaration, temporary_declaration, 1)
            .replace("__TEMP__", persistent_declaration, 1)
        )
        mutations = {
            "missing-late": original.replace(persistent_declaration, "", 1),
            "early-late-swap": early,
            "extra-path": original.replace(
                'ECHO "LEVEL5-SEED-BEGIN" ;',
                "SEQ_BINARY TRACK_f :: FILE './other_track' ;\n"
                'ECHO "LEVEL5-SEED-BEGIN" ;',
                1,
            ),
            "extra-delete": original.replace(
                persistent_declaration,
                "TRACK := DELETE: TRACK ;\n" + persistent_declaration,
                1,
            ),
            "extra-multiline-binding": original.replace(
                'ECHO "LEVEL5-SEED-BEGIN" ;',
                "SEQ_BINARY TRACK_f ::\n FILE './EARLY_TRACK_f' ;\n"
                'ECHO "LEVEL5-SEED-BEGIN" ;',
                1,
            ),
            "extra-inline-binding": original.replace(
                persistent_declaration,
                persistent_declaration
                + " SEQ_BINARY TRACK_f :: FILE './inline_track' ;",
                1,
            ),
        }
        with tempfile.TemporaryDirectory() as temporary:
            for label, text in mutations.items():
                with self.subTest(label=label):
                    path = Path(temporary) / f"{label}.x2m"
                    path.write_text(text, encoding="ascii")
                    with self.assertRaises(AssertionError):
                        target.deck_contract(path)

    def test_valid_synthetic_log_and_telemetry_normalization(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            log_a = root / "a.log"
            log_b = root / "b.log"
            text_a = synthetic_log(
                telemetry="1.000", memory="2.000E+03", cpu="9.00"
            )
            text_b = synthetic_log(
                telemetry="8.000", memory="7.125E+08", cpu="99.25"
            )
            log_a.write_text(text_a, encoding="ascii")
            log_b.write_text(text_b, encoding="ascii")
            self.assertEqual(len(target.audit_seed_log(log_a, "A")), 3)
            self.assertEqual(len(target.audit_seed_log(log_b, "B")), 3)
            self.assertNotEqual(text_a, text_b)
            self.assertEqual(
                target.normalize_log(text_a), target.normalize_log(text_b)
            )

    def test_normalizer_does_not_hide_physical_change(self) -> None:
        original = synthetic_log()
        changed = synthetic_log(keff="1.3345678901234567E+00")
        self.assertNotEqual(
            target.normalize_log(original), target.normalize_log(changed)
        )

    def test_malformed_missing_or_duplicate_telemetry_is_rejected(self) -> None:
        original = synthetic_log()
        telemetry = (
            "-->>MODULE LIB: : TIME SPENT=1.000 "
            "MEMORY USAGE=2.000E+03\n"
        )
        mutations = {
            "nan": original.replace("TIME SPENT=1.000", "TIME SPENT=NaN", 1),
            "missing": original.replace(telemetry, "", 1),
            "duplicate": original.replace(telemetry, telemetry * 2, 1),
        }
        with tempfile.TemporaryDirectory() as temporary:
            for label, text in mutations.items():
                with self.subTest(label=label):
                    log = Path(temporary) / f"{label}.log"
                    log.write_text(text, encoding="ascii")
                    with self.assertRaises(AssertionError):
                        target.audit_seed_log(log, label)

    def test_content_after_normal_end_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "tail.log"
            log.write_text(
                synthetic_log() + "POST-NORMAL-GARBAGE\n", encoding="ascii"
            )
            with self.assertRaises(AssertionError):
                target.audit_seed_log(log, "tail")

    def test_normal_end_requires_exact_dragon_epilogue(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "epilogue.log"
            log.write_text(
                synthetic_log().replace(
                    "check for warning in listing",
                    "check for warnings in listing",
                ),
                encoding="ascii",
            )
            with self.assertRaises(AssertionError):
                target.audit_seed_log(log, "epilogue")

    def test_failed_or_tampered_terminal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "bad.log"
            text = synthetic_log().replace(
                "EEXT=  1.00000000E-08", "EEXT=  9.00000000E-07", 1
            )
            log.write_text(text, encoding="ascii")
            with self.assertRaises(AssertionError):
                target.audit_seed_log(log, "tampered")

    def test_terminal_equal_to_tolerance_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "equal.log"
            text = synthetic_log().replace(
                "EEXT=  1.00000000E-08", "EEXT=  4.99999999E-07", 1
            )
            log.write_text(text, encoding="ascii")
            with self.assertRaises(AssertionError):
                target.audit_seed_log(log, "equal-threshold")

    def test_input_manifest_must_be_path_sorted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            lines = args.input_manifest.read_text(encoding="ascii").splitlines()
            args.input_manifest.write_text(
                "\n".join(reversed(lines)) + "\n", encoding="ascii"
            )
            with self.assertRaises(AssertionError):
                target.input_manifest_contract(
                    args.input_manifest,
                    args.deck,
                    args.protocol,
                    args.protocol_lock,
                    args.xsm_semantic_checker,
                )

    def test_final_synthetic_ab_contract_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            self.assertFalse(
                target.raw_equal(
                    args.accepted_macrolib,
                    args.canonical / "initial_axial_macrolib.xsm",
                )
            )
            with accepted_hash_patch(args), semantic_replay_patch(args):
                target.protocol_contract(args.protocol, args.protocol_lock)
                target.deck_contract(args.deck)
                target.final_contract(args)

    def test_semantic_subprocess_operand_direction_is_frozen(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            with accepted_hash_patch(args), semantic_replay_patch(args) as replay:
                target.final_contract(args)
            command = replay.call_args.args[0]
            self.assertEqual(command[2], str(args.accepted_macrolib))
            self.assertEqual(
                command[3],
                str(args.canonical / "initial_axial_macrolib.xsm"),
            )

    def test_semantic_report_replay_and_strict_census_are_required(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            original = args.macrolib_semantic_report.read_bytes()
            changed = json.loads(original.decode("ascii"))
            changed["left"]["logical_nodes"] += 1
            args.macrolib_semantic_report.write_text(
                json.dumps(changed, indent=2, sort_keys=True) + "\n",
                encoding="ascii",
            )
            with accepted_hash_patch(args), semantic_replay_patch(args):
                with self.assertRaises(AssertionError):
                    target.final_contract(args)

            args.macrolib_semantic_report.write_bytes(original + b" \n")
            with accepted_hash_patch(args), semantic_replay_patch(
                args, stdout=original
            ):
                with self.assertRaises(AssertionError):
                    target.final_contract(args)

    def test_semantic_checker_nonzero_or_stderr_is_rejected(self) -> None:
        for label, returncode, stderr in (
            ("nonzero", 1, b""),
            ("stderr", 0, b"unexpected diagnostic\n"),
        ):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as temporary:
                args = make_final_fixture(Path(temporary))
                with accepted_hash_patch(args), semantic_replay_patch(
                    args, returncode=returncode, stderr=stderr
                ):
                    with self.assertRaises(AssertionError):
                        target.final_contract(args)

    def test_input_manifest_is_checked_before_semantic_checker_runs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            args.input_manifest_lock.write_text(
                f"{'0' * 64}  input_manifest.sha256\n", encoding="ascii"
            )
            with semantic_replay_patch(args) as replay:
                with self.assertRaises(AssertionError):
                    target.final_contract(args)
                replay.assert_not_called()

    def test_mac_ab_raw_and_accepted_track_raw_remain_strict(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            mac = args.run_b / "initial_axial_macrolib.xsm"
            mac.write_bytes(mac.read_bytes() + b"tamper")
            with self.assertRaises(AssertionError):
                target.final_contract(args)

        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            args.accepted_track.write_bytes(b"different accepted track bytes\n")
            rewrite_input_manifest(args)
            with accepted_hash_patch(args), semantic_replay_patch(args) as replay:
                with self.assertRaises(AssertionError):
                    target.final_contract(args)
                replay.assert_not_called()

    def test_final_physical_log_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            (args.run_b / "run.log").write_text(
                synthetic_log(
                    telemetry="7.500",
                    memory="8.250E+07",
                    cpu="12.00",
                    keff="1.3345678901234567E+00",
                ),
                encoding="ascii",
            )
            with self.assertRaises(AssertionError):
                target.final_contract(args)

    def test_final_directories_must_be_disjoint(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            args.run_b = args.run_a
            with self.assertRaises(AssertionError):
                target.final_contract(args)

    def test_final_payload_and_stderr_tamper_are_rejected(self) -> None:
        for mutation in ("payload", "stderr"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                args = make_final_fixture(Path(temporary))
                if mutation == "payload":
                    path = args.run_b / "initial_snapshots.xsm"
                    path.write_bytes(path.read_bytes() + b"tamper")
                else:
                    (args.run_b / "run.err").write_bytes(b"unexpected stderr\n")
                with self.assertRaises(AssertionError):
                    target.final_contract(args)

    def test_input_manifest_must_cover_entire_inputs_tree(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            (args.input_manifest.parent / "inputs" / "Dragon").write_bytes(
                b"unlisted executable\n"
            )
            with self.assertRaises(AssertionError):
                target.input_manifest_contract(
                    args.input_manifest,
                    args.deck,
                    args.protocol,
                    args.protocol_lock,
                    args.xsm_semantic_checker,
                )

    def test_revision2_failure_manifest_is_frozen(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            failure_manifest = (
                args.input_manifest.parent
                / "inputs/upstream/revision2_failure_artifact_manifest.sha256"
            )
            failure_manifest.write_bytes(
                failure_manifest.read_bytes() + b"tamper\n"
            )
            rewrite_input_manifest(args)
            with self.assertRaises(AssertionError):
                target.input_manifest_contract(
                    args.input_manifest,
                    args.deck,
                    args.protocol,
                    args.protocol_lock,
                    args.xsm_semantic_checker,
                )

    def test_revision2_failure_manifest_exact_path_is_frozen(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            inputs = args.input_manifest.parent / "inputs"
            source = (
                inputs
                / "upstream/revision2_failure_artifact_manifest.sha256"
            )
            source.rename(inputs / source.name)
            rewrite_input_manifest(args)
            with self.assertRaisesRegex(
                AssertionError, "frozen revision-2 failure artifact"
            ):
                target.input_manifest_contract(
                    args.input_manifest,
                    args.deck,
                    args.protocol,
                    args.protocol_lock,
                    args.xsm_semantic_checker,
                )

    def test_accepted_track_historical_hash_is_frozen(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            with patch.object(
                target,
                "ACCEPTED_AXIAL_MACROLIB_RAW_SHA256",
                target.sha256(args.accepted_macrolib),
            ), semantic_replay_patch(args) as replay:
                with self.assertRaisesRegex(
                    AssertionError, "accepted axial-track raw hash differs"
                ):
                    target.final_contract(args)
                replay.assert_not_called()

    def test_semantic_checker_tamper_survives_manifest_rewrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            args.xsm_semantic_checker.write_bytes(
                args.xsm_semantic_checker.read_bytes() + b"\n# tamper\n"
            )
            rewrite_input_manifest(args)
            with accepted_hash_patch(args), semantic_replay_patch(args) as replay:
                with self.assertRaisesRegex(
                    AssertionError, "semantic-checker hash differs"
                ):
                    target.final_contract(args)
                replay.assert_not_called()

    def test_input_manifest_lock_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            args.input_manifest_lock.write_text(
                f"{'0' * 64}  input_manifest.sha256\n", encoding="ascii"
            )
            with self.assertRaises(AssertionError):
                target.input_manifest_lock_contract(
                    args.input_manifest_lock, args.input_manifest
                )

    def test_seed_lock_hash_order_and_duplicate_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            canonical = target.payload_paths(args.canonical, "canonical")
            original = args.seed_lock.read_text(encoding="ascii").splitlines()
            mutations = {
                "hash": [f"{'0' * 64}{original[0][64:]}"] + original[1:],
                "order": list(reversed(original)),
                "duplicate": original + [original[0]],
            }
            for label, lines in mutations.items():
                with self.subTest(label=label):
                    args.seed_lock.write_text(
                        "\n".join(lines) + "\n", encoding="ascii"
                    )
                    with self.assertRaises(AssertionError):
                        target.seed_lock_contract(args.seed_lock, canonical)

    def test_manifest_hash_duplicate_and_omission_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            original = args.input_manifest.read_text(
                encoding="ascii"
            ).splitlines()
            mutations = {
                "hash": [f"{'0' * 64}{original[0][64:]}"] + original[1:],
                "duplicate": original + [original[-1]],
                "omission": original[:-1],
            }
            for label, lines in mutations.items():
                with self.subTest(label=label):
                    args.input_manifest.write_text(
                        "\n".join(lines) + "\n", encoding="ascii"
                    )
                    with self.assertRaises(AssertionError):
                        target.input_manifest_contract(
                            args.input_manifest,
                            args.deck,
                            args.protocol,
                            args.protocol_lock,
                            args.xsm_semantic_checker,
                        )

    def test_status_payload_and_seed_lock_tamper_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            args = make_final_fixture(Path(temporary))
            (args.run_b / "run.status").write_bytes(b"00\n")
            with self.assertRaises(AssertionError):
                target.require_zero_status(args.run_b / "run.status", "seed B")
            (args.run_b / "run.status").write_bytes(b"0\n")
            (args.seed_lock).write_text(
                args.seed_lock.read_text(encoding="ascii").replace(
                    "canonical/initial_axial_track.xsm",
                    "initial_axial_track.xsm",
                ),
                encoding="ascii",
            )
            with self.assertRaises(AssertionError):
                target.seed_lock_contract(
                    args.seed_lock, target.payload_paths(args.canonical, "canonical")
                )


if __name__ == "__main__":
    unittest.main()
