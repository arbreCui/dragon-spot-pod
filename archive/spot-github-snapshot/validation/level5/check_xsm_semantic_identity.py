#!/usr/bin/env python3
"""Read-only, full-tree semantic identity checker for GANLIB XSM files.

The canonical form contains every live logical path and, for each path, its
node kind, XSM type code, semantic element count, and exact record payload
bytes.  It deliberately excludes physical addresses, directory-entry and
extent allocation order, directory serialization headers, list address
vectors, and unused directory slots.  ``--require-clean-packed`` separately
proves that those physical allocations cover the complete file exactly once.

The program never writes a file.  It emits one deterministic JSON document on
stdout and returns 0 only when semantic identity and every requested physical
or expected-census check pass.  A completed comparison that fails a check
returns 1; an unreadable or structurally invalid XSM input returns 2.
"""

from __future__ import annotations

import argparse
import collections
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
from typing import Sequence


IOFMAX = 30
ROOT_OFFSET = 3
DIRECTORY_HEADER_WORDS = 8
DIRECTORY_WORDS = DIRECTORY_HEADER_WORDS + 6 * IOFMAX
FORMAT = "ganlib-xsm-semantic-identity-v1"
CANONICAL_DOMAIN = b"GANLIB-XSM-CANONICAL-LOGICAL-V1\0"
DIFFERENCE_OUTPUT_LIMIT = 100


class XsmError(RuntimeError):
    """An input is not a structurally valid, supported GANLIB XSM file."""


@dataclass(frozen=True)
class LogicalNode:
    kind: str
    type_code: int
    semantic_length: int
    raw: bytes = b""


def escaped_component(name: bytes) -> str:
    """Return an injective, readable rendering of a 12-byte XSM name."""

    safe = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-*"
    return "".join(
        chr(value) if value in safe else f"%{value:02X}" for value in name
    )


class XsmReader:
    """Parse one XSM without invoking GANLIB or modifying the input."""

    def __init__(self, path: Path, side: str):
        self.path = path
        self.side = side
        self.data = self._read_regular_file()
        if len(self.data) % 4:
            raise XsmError(f"{side}: byte length is not a multiple of four")
        if self.data[:4] != b"$XSM":
            raise XsmError(f"{side}: missing $XSM header")
        self.nwords = len(self.data) // 4
        self.endian = "<"
        self.highest = self.word(1)
        self.root = self.word(2)
        if self.root != ROOT_OFFSET:
            raise XsmError(f"{side}: unexpected root offset {self.root}")
        if not (
            ROOT_OFFSET + DIRECTORY_WORDS <= self.highest <= self.nwords
        ):
            raise XsmError(
                f"{side}: invalid highest address {self.highest} "
                f"for {self.nwords} physical words"
            )
        self.nodes: dict[str, LogicalNode] = {}
        self.directory_owners: dict[int, str] = {}
        self.payload_ranges: list[tuple[int, int, str]] = []

    def _read_regular_file(self) -> bytes:
        if self.path.is_symlink():
            raise XsmError(f"{self.side}: input is a symbolic link")
        try:
            with self.path.open("rb") as stream:
                before = os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise XsmError(f"{self.side}: input is not a regular file")
                data = stream.read()
                after = os.fstat(stream.fileno())
        except XsmError:
            raise
        except OSError as exc:
            raise XsmError(
                f"{self.side}: unable to read input ({type(exc).__name__})"
            ) from exc
        stable = (
            before.st_dev == after.st_dev
            and before.st_ino == after.st_ino
            and before.st_size == after.st_size == len(data)
            and before.st_mtime_ns == after.st_mtime_ns
        )
        if not stable:
            raise XsmError(f"{self.side}: input changed while it was read")
        return data

    def word(self, offset: int) -> int:
        if not 0 <= offset < self.nwords:
            raise XsmError(f"{self.side}: word offset out of bounds: {offset}")
        return struct.unpack_from(self.endian + "i", self.data, 4 * offset)[0]

    def words(self, offset: int, count: int, owner: str) -> tuple[int, ...]:
        self._require_logical_range(offset, count, owner)
        if count == 0:
            return ()
        return struct.unpack_from(
            self.endian + f"{count}i", self.data, 4 * offset
        )

    def raw_words(self, offset: int, count: int, owner: str) -> bytes:
        self._require_logical_range(offset, count, owner)
        return self.data[4 * offset : 4 * (offset + count)]

    def _require_logical_range(
        self, offset: int, count: int, owner: str
    ) -> None:
        if count < 0 or offset < 0 or offset + count > self.highest:
            raise XsmError(
                f"{self.side}: logical word range out of bounds for "
                f"{owner}: {offset}+{count}"
            )

    def name12(self, raw: bytes, owner: str) -> bytes:
        if len(raw) != 12:
            raise AssertionError(len(raw))
        name = raw.rstrip(b" ")
        if not name:
            raise XsmError(f"{self.side}: empty live name in {owner}")
        return name

    def directory_entries(
        self, first_offset: int, logical_owner: str
    ) -> list[tuple[bytes, int, int, int]]:
        entries: list[tuple[bytes, int, int, int]] = []
        visited: set[int] = set()
        offset = first_offset
        while True:
            if offset in visited:
                raise XsmError(
                    f"{self.side}: directory extent cycle for {logical_owner} "
                    f"does not return to its first extent"
                )
            previous_owner = self.directory_owners.get(offset)
            if previous_owner is not None:
                raise XsmError(
                    f"{self.side}: directory extent {offset} is shared by "
                    f"{previous_owner} and {logical_owner}"
                )
            self._require_logical_range(
                offset, DIRECTORY_WORDS, f"directory {logical_owner}"
            )
            visited.add(offset)
            self.directory_owners[offset] = logical_owner
            base = 4 * offset
            if self.data[base : base + 4] != b"$$$$":
                raise XsmError(
                    f"{self.side}: missing $$$$ at directory extent {offset}"
                )
            iofmax = self.word(offset + 1)
            nmt = self.word(offset + 2)
            link = self.word(offset + 3)
            if iofmax != IOFMAX or not 0 <= nmt <= IOFMAX:
                raise XsmError(
                    f"{self.side}: invalid directory dimensions at {offset}: "
                    f"iofmax={iofmax}, nmt={nmt}"
                )
            table = offset + DIRECTORY_HEADER_WORDS
            all_words = self.words(
                table, 6 * IOFMAX, f"directory table {logical_owner}"
            )
            offsets = all_words[0:IOFMAX]
            lengths = all_words[IOFMAX : 2 * IOFMAX]
            types = all_words[2 * IOFMAX : 3 * IOFMAX]
            for index in range(nmt):
                name_start = 4 * (table + 3 * IOFMAX + 3 * index)
                raw_name = self.data[name_start : name_start + 12]
                name = raw_name.rstrip(b" ")
                deleted_name = name == b"***DEL***"
                deleted_type = types[index] == 98
                if deleted_name != deleted_type:
                    raise XsmError(
                        f"{self.side}: inconsistent deleted entry at "
                        f"directory extent {offset}, slot {index + 1}"
                    )
                if deleted_name:
                    continue
                name = self.name12(raw_name, f"directory extent {offset}")
                entries.append(
                    (name, offsets[index], lengths[index], types[index])
                )
            if link == first_offset:
                break
            if link == offset:
                raise XsmError(
                    f"{self.side}: noninitial directory extent {offset} "
                    "links to itself"
                )
            if link in visited:
                raise XsmError(
                    f"{self.side}: invalid directory extent cycle via {link}"
                )
            offset = link

        names = [entry[0] for entry in entries]
        duplicates = sorted(
            name
            for name, count in collections.Counter(names).items()
            if count > 1
        )
        if duplicates:
            rendered = [escaped_component(name) for name in duplicates]
            raise XsmError(
                f"{self.side}: duplicate names in {logical_owner}: {rendered}"
            )
        return entries

    def add_node(self, path: str, node: LogicalNode) -> None:
        if path in self.nodes:
            raise XsmError(f"{self.side}: duplicate logical path {path}")
        self.nodes[path] = node

    def parse_record(
        self,
        path: str,
        offset: int,
        stored_length: int,
        type_code: int,
    ) -> None:
        if type_code == 0:
            if stored_length != -1:
                raise XsmError(
                    f"{self.side}: table {path} has stored length "
                    f"{stored_length}, not -1"
                )
            self.add_node(path, LogicalNode("table", 0, -1))
            self.parse_table(path, offset)
        elif type_code == 10:
            if stored_length <= 0:
                raise XsmError(
                    f"{self.side}: list {path} has nonpositive length "
                    f"{stored_length}"
                )
            self.add_node(path, LogicalNode("list", 10, stored_length))
            list_offsets = self.words(
                offset, stored_length, f"list address vector {path}"
            )
            self.payload_ranges.append(
                (offset, stored_length, path + "::<list-address-vector>")
            )
            for index, item_offset in enumerate(list_offsets, 1):
                self.parse_list_item(f"{path}[{index}]", item_offset)
        elif 1 <= type_code <= 7:
            if stored_length <= 0:
                raise XsmError(
                    f"{self.side}: record {path} has nonpositive stored "
                    f"length {stored_length}"
                )
            if type_code in (4, 6):
                if stored_length % 2:
                    raise XsmError(
                        f"{self.side}: type-{type_code} record {path} "
                        f"has odd stored word length {stored_length}"
                    )
                semantic_length = stored_length // 2
            else:
                semantic_length = stored_length
            raw = self.raw_words(offset, stored_length, f"record {path}")
            self.payload_ranges.append((offset, stored_length, path))
            self.add_node(
                path,
                LogicalNode("record", type_code, semantic_length, raw),
            )
        else:
            raise XsmError(
                f"{self.side}: unsupported live type {type_code} at {path}"
            )

    def parse_table(self, path: str, directory_offset: int) -> None:
        entries = self.directory_entries(directory_offset, path)
        for name, offset, stored_length, type_code in entries:
            if name == b"***HANDLE***":
                raise XsmError(
                    f"{self.side}: reserved list handle appears in table {path}"
                )
            component = escaped_component(name)
            child = "/" + component if path == "/" else path + "/" + component
            self.parse_record(child, offset, stored_length, type_code)

    def parse_list_item(self, path: str, directory_offset: int) -> None:
        entries = self.directory_entries(directory_offset, path)
        if not entries:
            self.add_node(path, LogicalNode("empty", 99, 0))
            return
        if len(entries) != 1 or entries[0][0] != b"***HANDLE***":
            names = [escaped_component(entry[0]) for entry in entries]
            raise XsmError(
                f"{self.side}: list element {path} does not contain exactly "
                f"one ***HANDLE*** entry: {names}"
            )
        _, offset, stored_length, type_code = entries[0]
        self.parse_record(path, offset, stored_length, type_code)

    def parse(self) -> dict[str, LogicalNode]:
        self.add_node("/", LogicalNode("table", 0, -1))
        self.parse_table("/", self.root)
        return self.nodes

    def coverage(self) -> dict[str, object]:
        ranges = [(0, ROOT_OFFSET, "<xsm-header>")]
        ranges.extend(
            (offset, DIRECTORY_WORDS, f"<directory@{offset}>")
            for offset in self.directory_owners
        )
        ranges.extend(self.payload_ranges)
        ordered = sorted(ranges, key=lambda item: (item[0], item[1], item[2]))
        cursor = 0
        gaps: list[tuple[int, int]] = []
        overlaps: list[tuple[int, int, str]] = []
        owned_words = 0
        for offset, count, owner in ordered:
            owned_words += count
            end = offset + count
            if offset > cursor:
                gaps.append((cursor, offset))
            elif offset < cursor:
                overlaps.append((offset, min(cursor, end), owner))
            cursor = max(cursor, end)
        if cursor < self.highest:
            gaps.append((cursor, self.highest))
        elif cursor > self.highest:
            overlaps.append(
                (self.highest, cursor, "<past-highest-address>")
            )
        gap_words = sum(end - start for start, end in gaps)
        overlap_words = sum(end - start for start, end, _ in overlaps)
        full = not gaps and not overlaps and owned_words == self.highest
        trailing_words = self.nwords - self.highest
        return {
            "clean_packed": full and trailing_words == 0,
            "full_nonoverlapping_logical_coverage": full,
            "gap_count": len(gaps),
            "gap_words": gap_words,
            "overlap_count": len(overlaps),
            "overlap_words": overlap_words,
            "trailing_words_after_highest": trailing_words,
            "owned_words_with_multiplicity": owned_words,
            "first_gaps": gaps[:DIFFERENCE_OUTPUT_LIMIT],
            "first_overlaps": overlaps[:DIFFERENCE_OUTPUT_LIMIT],
        }


def canonical_digest(nodes: dict[str, LogicalNode]) -> str:
    digest = hashlib.sha256()
    digest.update(CANONICAL_DOMAIN)
    for path in sorted(nodes):
        node = nodes[path]
        fields = (
            path.encode("utf-8"),
            node.kind.encode("ascii"),
            str(node.type_code).encode("ascii"),
            str(node.semantic_length).encode("ascii"),
            node.raw,
        )
        for field in fields:
            digest.update(struct.pack(">Q", len(field)))
            digest.update(field)
    return digest.hexdigest()


def reader_summary(reader: XsmReader) -> dict[str, object]:
    kinds = collections.Counter(node.kind for node in reader.nodes.values())
    types = collections.Counter(
        str(node.type_code)
        for node in reader.nodes.values()
        if node.kind == "record"
    )
    value_bytes = sum(len(node.raw) for node in reader.nodes.values())
    return {
        "bytes": len(reader.data),
        "file_sha256": hashlib.sha256(reader.data).hexdigest(),
        "highest_address_words": reader.highest,
        "physical_words": reader.nwords,
        "logical_nodes": len(reader.nodes),
        "logical_kind_counts": dict(sorted(kinds.items())),
        "record_type_counts": dict(sorted(types.items())),
        "record_value_bytes": value_bytes,
        "directory_extent_count": len(reader.directory_owners),
        "physical_coverage": reader.coverage(),
        "canonical_sha256": canonical_digest(reader.nodes),
    }


def first_raw_difference(left: bytes, right: bytes) -> int | None:
    for index, (left_byte, right_byte) in enumerate(zip(left, right)):
        if left_byte != right_byte:
            return index
    if len(left) != len(right):
        return min(len(left), len(right))
    return None


def compare_nodes(
    left: dict[str, LogicalNode], right: dict[str, LogicalNode]
) -> dict[str, object]:
    left_paths = set(left)
    right_paths = set(right)
    only_left = sorted(left_paths - right_paths)
    only_right = sorted(right_paths - left_paths)
    metadata_differences: list[dict[str, object]] = []
    value_differences: list[dict[str, object]] = []
    equal_records = 0
    equal_value_bytes = 0
    for path in sorted(left_paths & right_paths):
        left_node = left[path]
        right_node = right[path]
        left_metadata = (
            left_node.kind,
            left_node.type_code,
            left_node.semantic_length,
        )
        right_metadata = (
            right_node.kind,
            right_node.type_code,
            right_node.semantic_length,
        )
        if left_metadata != right_metadata:
            metadata_differences.append(
                {
                    "path": path,
                    "left": {
                        "kind": left_node.kind,
                        "semantic_length": left_node.semantic_length,
                        "type_code": left_node.type_code,
                    },
                    "right": {
                        "kind": right_node.kind,
                        "semantic_length": right_node.semantic_length,
                        "type_code": right_node.type_code,
                    },
                }
            )
            continue
        if left_node.raw != right_node.raw:
            value_differences.append(
                {
                    "path": path,
                    "type_code": left_node.type_code,
                    "semantic_length": left_node.semantic_length,
                    "first_differing_byte": first_raw_difference(
                        left_node.raw, right_node.raw
                    ),
                    "left_value_sha256": hashlib.sha256(
                        left_node.raw
                    ).hexdigest(),
                    "right_value_sha256": hashlib.sha256(
                        right_node.raw
                    ).hexdigest(),
                }
            )
        elif left_node.kind == "record":
            equal_records += 1
            equal_value_bytes += len(left_node.raw)

    equal = (
        not only_left
        and not only_right
        and not metadata_differences
        and not value_differences
    )
    return {
        "semantic_bitwise_equal": equal,
        "path_sets_equal": not only_left and not only_right,
        "only_left_count": len(only_left),
        "only_right_count": len(only_right),
        "only_left": only_left[:DIFFERENCE_OUTPUT_LIMIT],
        "only_right": only_right[:DIFFERENCE_OUTPUT_LIMIT],
        "path_difference_output_truncated": (
            len(only_left) > DIFFERENCE_OUTPUT_LIMIT
            or len(only_right) > DIFFERENCE_OUTPUT_LIMIT
        ),
        "metadata_difference_count": len(metadata_differences),
        "metadata_differences": metadata_differences[
            :DIFFERENCE_OUTPUT_LIMIT
        ],
        "metadata_difference_output_truncated": (
            len(metadata_differences) > DIFFERENCE_OUTPUT_LIMIT
        ),
        "value_difference_count": len(value_differences),
        "value_differences": value_differences[:DIFFERENCE_OUTPUT_LIMIT],
        "value_difference_output_truncated": (
            len(value_differences) > DIFFERENCE_OUTPUT_LIMIT
        ),
        "bitwise_equal_record_count": equal_records,
        "bitwise_equal_record_value_bytes": equal_value_bytes,
    }


def side_expected_checks(
    summary: dict[str, object], expected: dict[str, object | None]
) -> dict[str, bool]:
    kinds = summary["logical_kind_counts"]
    assert isinstance(kinds, dict)
    expected_words = expected["words"]
    expected_nodes = expected["nodes"]
    expected_records = expected["records"]
    expected_value_bytes = expected["value_bytes"]
    expected_canonical = expected["canonical_sha256"]
    return {
        "words": expected_words is None
        or (
            summary["highest_address_words"] == expected_words
            and summary["physical_words"] == expected_words
        ),
        "nodes": expected_nodes is None
        or summary["logical_nodes"] == expected_nodes,
        "records": expected_records is None
        or kinds.get("record", 0) == expected_records,
        "value_bytes": expected_value_bytes is None
        or summary["record_value_bytes"] == expected_value_bytes,
        "canonical_sha256": expected_canonical is None
        or summary["canonical_sha256"] == expected_canonical,
    }


def evaluate(
    left_reader: XsmReader,
    right_reader: XsmReader,
    *,
    require_clean_packed: bool,
    expected: dict[str, object | None],
) -> dict[str, object]:
    left_summary = reader_summary(left_reader)
    right_summary = reader_summary(right_reader)
    comparison = compare_nodes(left_reader.nodes, right_reader.nodes)
    left_clean = bool(
        left_summary["physical_coverage"]["clean_packed"]  # type: ignore[index]
    )
    right_clean = bool(
        right_summary["physical_coverage"]["clean_packed"]  # type: ignore[index]
    )
    clean_passed = not require_clean_packed or (left_clean and right_clean)
    left_expected = side_expected_checks(left_summary, expected)
    right_expected = side_expected_checks(right_summary, expected)
    expected_passed = all(left_expected.values()) and all(
        right_expected.values()
    )
    semantic_passed = bool(comparison["semantic_bitwise_equal"])
    ok = semantic_passed and clean_passed and expected_passed
    return {
        "format": FORMAT,
        "status": "pass" if ok else "fail",
        "ok": ok,
        "left": left_summary,
        "right": right_summary,
        "comparison": comparison,
        "checks": {
            "semantic_identity": {
                "passed": semantic_passed,
            },
            "clean_packed": {
                "required": require_clean_packed,
                "left": left_clean,
                "right": right_clean,
                "passed": clean_passed,
            },
            "expected": {
                "requested": expected,
                "left": left_expected,
                "right": right_expected,
                "passed": expected_passed,
            },
        },
    }


def nonnegative_integer(token: str) -> int:
    try:
        value = int(token, 10)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a base-10 integer") from exc
    if value < 0:
        raise argparse.ArgumentTypeError("expected a nonnegative integer")
    return value


def sha256_digest(token: str) -> str:
    value = token.lower()
    if re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise argparse.ArgumentTypeError("expected exactly 64 hexadecimal digits")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Compare complete logical XSM trees and optionally enforce a "
            "clean packed layout and frozen census. JSON is written only "
            "to stdout."
        )
    )
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--require-clean-packed", action="store_true")
    parser.add_argument("--expected-words", type=nonnegative_integer)
    parser.add_argument("--expected-nodes", type=nonnegative_integer)
    parser.add_argument("--expected-records", type=nonnegative_integer)
    parser.add_argument("--expected-value-bytes", type=nonnegative_integer)
    parser.add_argument(
        "--expected-canonical-sha256", type=sha256_digest
    )
    return parser


def render_json(result: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(result, indent=2, sort_keys=True) + "\n")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        left_reader = XsmReader(args.left, "left")
        right_reader = XsmReader(args.right, "right")
        left_reader.parse()
        right_reader.parse()
    except XsmError as exc:
        render_json(
            {
                "format": FORMAT,
                "status": "error",
                "ok": False,
                "error": {
                    "kind": "invalid-xsm-input",
                    "message": str(exc),
                },
            }
        )
        return 2

    expected: dict[str, object | None] = {
        "words": args.expected_words,
        "nodes": args.expected_nodes,
        "records": args.expected_records,
        "value_bytes": args.expected_value_bytes,
        "canonical_sha256": args.expected_canonical_sha256,
    }
    result = evaluate(
        left_reader,
        right_reader,
        require_clean_packed=args.require_clean_packed,
        expected=expected,
    )
    render_json(result)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
