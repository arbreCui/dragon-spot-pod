#!/usr/bin/env python3
"""Independent, no-Dragon tests for the full-tree XSM identity checker."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import check_xsm_semantic_identity as target


HERE = Path(__file__).resolve().parent
CHECKER = HERE / "check_xsm_semantic_identity.py"


@dataclass(frozen=True)
class FixtureInfo:
    words: int
    offsets: dict[str, int]
    alpha_offset_entry_word: int
    alpha_payload_byte: int


def _directory(
    *,
    offset: int,
    name: bytes,
    entries: list[tuple[bytes, int, int, int]],
    root_offset: int,
) -> bytes:
    if len(name) > 12 or any(len(entry[0]) > 12 for entry in entries):
        raise AssertionError("synthetic XSM name exceeds 12 bytes")
    if len(entries) > target.IOFMAX:
        raise AssertionError("too many synthetic directory entries")
    raw = bytearray(target.DIRECTORY_WORDS * 4)
    raw[0:4] = b"$$$$"
    struct.pack_into("<i", raw, 4, target.IOFMAX)
    struct.pack_into("<i", raw, 8, len(entries))
    struct.pack_into("<i", raw, 12, offset)
    struct.pack_into("<i", raw, 16, -1 if name == b"/" else root_offset)
    raw[20:32] = name.ljust(12, b" ")
    table = target.DIRECTORY_HEADER_WORDS
    for index, (entry_name, entry_offset, stored_length, type_code) in enumerate(
        entries
    ):
        struct.pack_into("<i", raw, 4 * (table + index), entry_offset)
        struct.pack_into(
            "<i", raw, 4 * (table + target.IOFMAX + index), stored_length
        )
        struct.pack_into(
            "<i", raw, 4 * (table + 2 * target.IOFMAX + index), type_code
        )
        name_start = 4 * (table + 3 * target.IOFMAX + 3 * index)
        raw[name_start : name_start + 12] = entry_name.ljust(12, b" ")
    return bytes(raw)


def write_fixture(
    path: Path,
    *,
    layout_variant: int = 0,
    alpha_name: bytes = b"ALPHA",
    beta_type: int = 4,
) -> FixtureInfo:
    """Write a tiny packed XSM containing a table, list, and empty item."""

    lengths = {
        "root": target.DIRECTORY_WORDS,
        "sub": target.DIRECTORY_WORDS,
        "item1": target.DIRECTORY_WORDS,
        "item2": target.DIRECTORY_WORDS,
        "alpha": 2,
        "beta": 2,
        "list_vector": 2,
        "item_value": 1,
    }
    orders = {
        0: (
            "root",
            "sub",
            "item1",
            "item2",
            "alpha",
            "beta",
            "list_vector",
            "item_value",
        ),
        1: (
            "root",
            "alpha",
            "list_vector",
            "item2",
            "item_value",
            "sub",
            "beta",
            "item1",
        ),
    }
    order = orders[layout_variant]
    offsets: dict[str, int] = {}
    cursor = target.ROOT_OFFSET
    for block in order:
        offsets[block] = cursor
        cursor += lengths[block]
    words = cursor
    raw = bytearray(words * 4)
    raw[0:4] = b"$XSM"
    struct.pack_into("<i", raw, 4, words)
    struct.pack_into("<i", raw, 8, target.ROOT_OFFSET)

    root_entries = [
        (alpha_name, offsets["alpha"], 2, 1),
        (b"SUB", offsets["sub"], -1, 0),
        (b"ITEMS", offsets["list_vector"], 2, 10),
    ]
    if layout_variant == 1:
        root_entries.reverse()
    directories = {
        "root": _directory(
            offset=offsets["root"],
            name=b"/",
            entries=root_entries,
            root_offset=offsets["root"],
        ),
        "sub": _directory(
            offset=offsets["sub"],
            name=b"SUB",
            entries=[(b"BETA", offsets["beta"], 2, beta_type)],
            root_offset=offsets["root"],
        ),
        "item1": _directory(
            offset=offsets["item1"],
            name=b"ITEM1",
            entries=[(b"***HANDLE***", offsets["item_value"], 1, 2)],
            root_offset=offsets["root"],
        ),
        "item2": _directory(
            offset=offsets["item2"],
            name=b"ITEM2",
            entries=[],
            root_offset=offsets["root"],
        ),
    }
    for block, payload in directories.items():
        start = 4 * offsets[block]
        raw[start : start + len(payload)] = payload

    alpha = struct.pack("<ii", 0x01020304, -7)
    beta = struct.pack("<d", 1.25)
    list_vector = struct.pack("<ii", offsets["item1"], offsets["item2"])
    item_value = struct.pack("<f", -0.5)
    for block, payload in {
        "alpha": alpha,
        "beta": beta,
        "list_vector": list_vector,
        "item_value": item_value,
    }.items():
        start = 4 * offsets[block]
        raw[start : start + len(payload)] = payload

    path.write_bytes(raw)
    alpha_slot = next(
        index for index, entry in enumerate(root_entries) if entry[0] == alpha_name
    )
    return FixtureInfo(
        words=words,
        offsets=offsets,
        alpha_offset_entry_word=(
            offsets["root"] + target.DIRECTORY_HEADER_WORDS + alpha_slot
        ),
        alpha_payload_byte=4 * offsets["alpha"],
    )


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_checker(left: Path, right: Path, *options: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER), str(left), str(right), *options],
        check=False,
        capture_output=True,
        text=True,
    )


def load_result(completed: subprocess.CompletedProcess[str]) -> dict[str, object]:
    if completed.stderr:
        raise AssertionError(f"unexpected checker stderr: {completed.stderr}")
    if not completed.stdout.endswith("\n") or completed.stdout.endswith("\n\n"):
        raise AssertionError("checker JSON does not have one terminal newline")
    value = json.loads(completed.stdout)
    if not isinstance(value, dict):
        raise AssertionError("checker JSON root is not an object")
    return value


class XsmSemanticIdentityTest(unittest.TestCase):
    def test_reordered_clean_full_tree_passes_with_expected_census(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-xsm-identity-") as temporary:
            root = Path(temporary)
            left = root / "left.xsm"
            right = root / "right.xsm"
            info = write_fixture(left, layout_variant=0)
            write_fixture(right, layout_variant=1)
            reader = target.XsmReader(left, "left")
            reader.parse()
            canonical = target.canonical_digest(reader.nodes)
            before = (file_sha256(left), file_sha256(right))
            options = (
                "--require-clean-packed",
                "--expected-words",
                str(info.words),
                "--expected-nodes",
                "7",
                "--expected-records",
                "3",
                "--expected-value-bytes",
                "20",
                "--expected-canonical-sha256",
                canonical,
            )
            completed = run_checker(left, right, *options)
            result = load_result(completed)
            self.assertEqual(completed.returncode, 0)
            self.assertEqual(result["status"], "pass")
            self.assertTrue(result["ok"])
            self.assertTrue(result["comparison"]["semantic_bitwise_equal"])
            self.assertTrue(result["checks"]["clean_packed"]["passed"])
            self.assertTrue(result["checks"]["expected"]["passed"])
            self.assertNotEqual(
                result["left"]["file_sha256"], result["right"]["file_sha256"]
            )
            self.assertEqual(
                result["left"]["canonical_sha256"],
                result["right"]["canonical_sha256"],
            )
            self.assertEqual(before, (file_sha256(left), file_sha256(right)))
            self.assertNotIn(str(left), completed.stdout)
            self.assertNotIn(str(right), completed.stdout)
            replay = run_checker(left, right, *options)
            self.assertEqual(replay.returncode, 0)
            self.assertEqual(replay.stdout, completed.stdout)

    def test_one_payload_bit_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-xsm-bits-") as temporary:
            root = Path(temporary)
            left = root / "left.xsm"
            right = root / "right.xsm"
            info = write_fixture(left)
            write_fixture(right)
            raw = bytearray(right.read_bytes())
            raw[info.alpha_payload_byte] ^= 0x01
            right.write_bytes(raw)
            completed = run_checker(left, right, "--require-clean-packed")
            result = load_result(completed)
            self.assertEqual(completed.returncode, 1)
            self.assertFalse(result["ok"])
            self.assertEqual(result["comparison"]["value_difference_count"], 1)
            self.assertEqual(
                result["comparison"]["value_differences"][0]["path"],
                "/ALPHA",
            )
            self.assertEqual(
                result["comparison"]["value_differences"][0][
                    "first_differing_byte"
                ],
                0,
            )

    def test_path_and_metadata_mutations_are_rejected(self) -> None:
        mutations = {
            "path": {"alpha_name": b"OMEGA"},
            "metadata": {"beta_type": 6},
        }
        for label, keyword in mutations.items():
            with self.subTest(mutation=label), tempfile.TemporaryDirectory(
                prefix="spot-xsm-meta-"
            ) as temporary:
                root = Path(temporary)
                left = root / "left.xsm"
                right = root / "right.xsm"
                write_fixture(left)
                write_fixture(right, **keyword)
                completed = run_checker(left, right, "--require-clean-packed")
                result = load_result(completed)
                self.assertEqual(completed.returncode, 1)
                self.assertFalse(result["comparison"]["semantic_bitwise_equal"])
                if label == "path":
                    self.assertFalse(result["comparison"]["path_sets_equal"])
                    self.assertEqual(result["comparison"]["only_left_count"], 1)
                    self.assertEqual(result["comparison"]["only_right_count"], 1)
                else:
                    self.assertTrue(result["comparison"]["path_sets_equal"])
                    self.assertEqual(
                        result["comparison"]["metadata_difference_count"], 1
                    )

    def test_trailing_words_are_optional_but_rejected_when_clean_is_required(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-xsm-tail-") as temporary:
            root = Path(temporary)
            left = root / "left.xsm"
            right = root / "right.xsm"
            write_fixture(left)
            write_fixture(right)
            right.write_bytes(right.read_bytes() + b"TAIL")

            semantic_only = run_checker(left, right)
            semantic_result = load_result(semantic_only)
            self.assertEqual(semantic_only.returncode, 0)
            self.assertTrue(
                semantic_result["comparison"]["semantic_bitwise_equal"]
            )
            self.assertFalse(semantic_result["right"]["physical_coverage"]["clean_packed"])
            self.assertEqual(
                semantic_result["right"]["physical_coverage"][
                    "trailing_words_after_highest"
                ],
                1,
            )

            strict = run_checker(left, right, "--require-clean-packed")
            strict_result = load_result(strict)
            self.assertEqual(strict.returncode, 1)
            self.assertFalse(strict_result["checks"]["clean_packed"]["passed"])

    def test_gap_and_overlap_are_rejected_when_clean_is_required(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-xsm-cover-") as temporary:
            root = Path(temporary)
            gap = root / "gap.xsm"
            gap_info = write_fixture(gap)
            gap_raw = bytearray(gap.read_bytes() + b"\0\0\0\0")
            struct.pack_into("<i", gap_raw, 4, gap_info.words + 1)
            gap.write_bytes(gap_raw)
            gap_run = run_checker(gap, gap, "--require-clean-packed")
            gap_result = load_result(gap_run)
            self.assertEqual(gap_run.returncode, 1)
            self.assertEqual(
                gap_result["left"]["physical_coverage"]["gap_count"], 1
            )
            self.assertEqual(
                gap_result["left"]["physical_coverage"]["overlap_count"], 0
            )

            overlap = root / "overlap.xsm"
            overlap_info = write_fixture(overlap)
            overlap_raw = bytearray(overlap.read_bytes())
            struct.pack_into(
                "<i",
                overlap_raw,
                4 * overlap_info.alpha_offset_entry_word,
                overlap_info.offsets["beta"],
            )
            overlap.write_bytes(overlap_raw)
            overlap_run = run_checker(
                overlap, overlap, "--require-clean-packed"
            )
            overlap_result = load_result(overlap_run)
            self.assertEqual(overlap_run.returncode, 1)
            self.assertGreater(
                overlap_result["left"]["physical_coverage"]["overlap_count"],
                0,
            )

    def test_wrong_expected_digest_and_census_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-xsm-expected-") as temporary:
            root = Path(temporary)
            left = root / "left.xsm"
            right = root / "right.xsm"
            info = write_fixture(left)
            write_fixture(right)
            bad_options = {
                "digest": ("--expected-canonical-sha256", "0" * 64),
                "words": ("--expected-words", str(info.words + 1)),
                "nodes": ("--expected-nodes", "8"),
                "records": ("--expected-records", "4"),
                "value-bytes": ("--expected-value-bytes", "21"),
            }
            for label, options in bad_options.items():
                with self.subTest(expected=label):
                    completed = run_checker(left, right, *options)
                    result = load_result(completed)
                    self.assertEqual(completed.returncode, 1)
                    self.assertTrue(
                        result["comparison"]["semantic_bitwise_equal"]
                    )
                    self.assertFalse(result["checks"]["expected"]["passed"])

    def test_structural_error_is_json_and_nonzero(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-xsm-invalid-") as temporary:
            root = Path(temporary)
            left = root / "left.xsm"
            invalid = root / "invalid.xsm"
            write_fixture(left)
            invalid.write_bytes(left.read_bytes() + b"X")
            completed = run_checker(left, invalid)
            result = load_result(completed)
            self.assertEqual(completed.returncode, 2)
            self.assertEqual(result["status"], "error")
            self.assertFalse(result["ok"])
            self.assertNotIn(str(invalid), completed.stdout)


if __name__ == "__main__":
    unittest.main()
