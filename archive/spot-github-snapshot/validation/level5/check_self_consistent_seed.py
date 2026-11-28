#!/usr/bin/env python3
"""Strict audit of the frozen, rank-neutral self-consistent seed.

The checker has two modes.  ``--static-only`` validates the frozen deck and
protocol before Dragon is allowed to run.  The final mode additionally audits
two independent initializer runs and the sealed canonical seed.  It never
calls a transport module.  Seed A/B/canonical payloads and the accepted axial
track are compared as raw bytes; the accepted axial macrolib is checked by a
separately frozen, read-only full-tree XSM semantic checker with bitwise record
values and complete packed-storage coverage.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
from typing import Iterable


PROTOCOL_SHA256 = (
    "539a9fd6240c7d00bfb98774ef223dc897dcea2fb61da367b0ab4d6453a8ed6d"
)
REVISION2_FAILURE_ARTIFACT_SHA256 = (
    "45848bf5f70ad164e2ea7c72b4babf058ffe720e260bec6049c61118b5df9c65"
)
ACCEPTED_AXIAL_TRACK_SHA256 = (
    "101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7"
)
ACCEPTED_AXIAL_MACROLIB_RAW_SHA256 = (
    "97a3923efefd8621cebd23b6f887d797228daa6335d52179b8533f8fa7bd4b24"
)
XSM_SEMANTIC_FORMAT = "ganlib-xsm-semantic-identity-v1"
XSM_SEMANTIC_CHECKER_SHA256 = (
    "1f7d6a965193b0756fac9a05ff5306af9a0ce10f508d2a7a00f4f06ea5067afe"
)
MACROLIB_CANONICAL_SHA256 = (
    "1bd2c9e770bf83297988b2cbb6dc47d57cc131f201dc3b727e7c6dcc9b3c15f0"
)
MACROLIB_PHYSICAL_WORDS = 6_989_281
MACROLIB_LOGICAL_NODES = 19_620
MACROLIB_RECORDS = 19_248
MACROLIB_RECORD_VALUE_BYTES = 27_120_160
MACROLIB_DIRECTORY_EXTENTS = 1_111
MACROLIB_KIND_COUNTS = {"list": 1, "record": 19_248, "table": 371}
MACROLIB_TYPE_COUNTS = {"1": 3_332, "2": 15_914, "3": 2}
SOLVER_EPS = 5.0e-7
SNAPSHOTS = ((1, 650.0), (2, 750.0), (3, 850.0))
PAYLOADS = (
    "initial_axial_macrolib.xsm",
    "initial_axial_track.xsm",
    "initial_radial_track.bin",
    "initial_snapshots.xsm",
)

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
NUMBER_RE = re.compile(NUMBER)
MODULE_BEGIN_RE = re.compile(
    r"^->@BEGIN MODULE :\s*([A-Za-z0-9]+):[ \t]*$", re.MULTILINE
)
MODULE_END_RE = re.compile(
    r"^->@END MODULE\s+:\s*([A-Za-z0-9]+):[ \t]*$", re.MULTILINE
)
TELEMETRY_RE = re.compile(
    rf"^(-->>[Mm][Oo][Dd][Uu][Ll][Ee][ \t]+[A-Za-z0-9]+:[ \t]*:[ \t]*"
    rf"[Tt][Ii][Mm][Ee][ \t]+[Ss][Pp][Ee][Nn][Tt]=[ \t]*)({NUMBER})"
    rf"([ \t]+[Mm][Ee][Mm][Oo][Rr][Yy][ \t]+[Uu][Ss][Aa][Gg][Ee]="
    rf"[ \t]*)({NUMBER})([ \t]*)$",
    re.MULTILINE,
)
MODULE_TELEMETRY_RE = re.compile(
    rf"^-->>module[ \t]+([A-Za-z0-9]+):[ \t]*:[ \t]*"
    rf"time[ \t]+spent=[ \t]*({NUMBER})[ \t]+"
    rf"memory[ \t]+usage=[ \t]*({NUMBER})[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
MODULE_TELEMETRY_LINE_RE = re.compile(
    r"^-->>module[^\r\n]*$", re.IGNORECASE | re.MULTILINE
)
CPU_RE = re.compile(
    rf"^(cle2000_c: cpu time=[ \t]*)({NUMBER})([ \t]+second[ \t]*)$",
    re.MULTILINE,
)
NORMAL_END_RE = re.compile(
    r"^[ \t]*normal end of execution for dragon\b.*$",
    re.IGNORECASE | re.MULTILINE,
)
DRAGON_SUCCESS_EPILOGUE = (
    "\n check for warning in listing\n"
    " before assuming your run was successful\n"
)
OUTER_TERM_RE = re.compile(
    rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
    rf"MAXOUT=\s*(\d+) KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) "
    rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) "
    rf"EUNK-VALID=(\d+)[ \t]*$",
    re.MULTILINE,
)
INNER_TERM_RE = re.compile(
    rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
    rf"MAXINR=\s*(\d+) EINR=\s*({NUMBER}) EPSINR=\s*({NUMBER}) "
    rf"IGDEB=\s*(\d+) STATE=(\d+) NGRP=\s*(\d+)[ \t]*$",
    re.MULTILINE,
)

EXPECTED_MODULE_COUNTS = {
    "LIB": 3,
    "SALT": 6,
    "TONE": 3,
    "MCCGT": 3,
    "ASM": 3,
    "FLU": 3,
    "GREP": 3,
    "BACKUP": 13,
    "GEO": 1,
    "SPOT": 1,
    "SPOLIB": 1,
    "EQU": 2,
}


@dataclass(frozen=True)
class SnapshotTerminal:
    index: int
    temperature: float
    outer_iterations: int
    inner_iterations: int
    keff: float
    eigenvalue_residual: float
    outer_flux_residual: float
    inner_flux_residual: float


def sha256(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def raw_equal(left: Path, right: Path) -> bool:
    """Compare two regular files byte for byte without loading an XSM at once."""

    if left.stat().st_size != right.stat().st_size:
        return False
    with left.open("rb") as left_stream, right.open("rb") as right_stream:
        while True:
            left_block = left_stream.read(1024 * 1024)
            right_block = right_stream.read(1024 * 1024)
            if left_block != right_block:
                return False
            if not left_block:
                return True


def require_file(
    path: Path, label: str, *, allow_empty: bool = False
) -> None:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"{label} is not a regular file: {path}")
    if not allow_empty and path.stat().st_size == 0:
        raise AssertionError(f"{label} is empty: {path}")


def require_directory(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory: {path}")


def require_ascii(
    path: Path, label: str, *, allow_empty: bool = False
) -> str:
    require_file(path, label, allow_empty=allow_empty)
    raw = path.read_bytes()
    if b"\r" in raw or (raw and not raw.endswith(b"\n")):
        raise AssertionError(f"{label} has noncanonical line endings")
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"{label} is not ASCII") from exc


def as_float(token: str, label: str) -> float:
    if NUMBER_RE.fullmatch(token) is None:
        raise AssertionError(f"{label} is not a numeric token: {token!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label} is not finite")
    return value


def same_real32(left: float, right: float) -> bool:
    return struct.pack(">f", left) == struct.pack(">f", right)


def executable_source(text: str) -> str:
    """Remove CLE-2000 comment lines before testing executable controls."""

    return "\n".join(
        line for line in text.splitlines()
        if not line.lstrip().startswith("*")
    )


def protocol_contract(protocol: Path, protocol_lock: Path) -> None:
    require_ascii(protocol, "self-consistent trajectory protocol")
    lock = require_ascii(protocol_lock, "self-consistent protocol lock")
    expected = (
        f"{PROTOCOL_SHA256}  "
        "validation/level5/self_consistent_rank_trajectory_protocol.md\n"
    )
    if lock != expected:
        raise AssertionError("protocol lock grammar or digest differs")
    actual = sha256(protocol)
    if actual != PROTOCOL_SHA256:
        raise AssertionError(
            f"protocol hash differs: {actual} != {PROTOCOL_SHA256}"
        )


def one_position(text: str, pattern: str, label: str) -> int:
    matches = list(re.finditer(pattern, text, re.IGNORECASE | re.DOTALL))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label} in seed deck: {len(matches)}")
    return matches[0].start()


def deck_contract(deck: Path) -> None:
    text = require_ascii(deck, "self-consistent seed deck")
    source = executable_source(text)

    if len(re.findall(r"\bSEQ_BINARY\s+TRACK_f\b", source, re.IGNORECASE)) != 2:
        raise AssertionError("seed deck must contain exactly two TRACK_f declarations")
    track_declarations = [
        match.group(0).strip()
        for match in re.finditer(
            r"(?mi)^\s*SEQ_BINARY\s+TRACK_f\b[^;\r\n]*;[ \t]*$",
            source,
        )
    ]
    if track_declarations != [
        "SEQ_BINARY TRACK_f ;",
        "SEQ_BINARY TRACK_f :: FILE './TRACK_f' ;",
    ]:
        raise AssertionError(
            f"seed TRACK_f declaration/lifetime differs: {track_declarations}"
        )

    literal_requirements = (
        "SEQ_BINARY TRACK_f ;",
        "SEQ_BINARY TRACK_f :: FILE './TRACK_f' ;",
        "XSM_FILE SNAP_SEED :: FILE './initial_snapshots.xsm' ;",
        "XSM_FILE TRACK_SEED :: FILE './initial_axial_track.xsm' ;",
        "XSM_FILE MACRO_SEED :: FILE './initial_axial_macrolib.xsm' ;",
        "MODULE GEO: SPOT: BACKUP: DELETE: END: ;",
        "PROCEDURE SpotSnapBld SpotLibrary rnr_cc rnr_interpol ;",
        "REAL T_clad := 620.0 ;",
        "REAL T_Na := 475.0 ;",
        "REAL solver_eps := 5.0E-7 ;",
        'ECHO "LEVEL5-SEED-BEGIN" ;',
        'ECHO "LEVEL5-SEED-COMPLETE" ;',
        "EDIT 1 MAXR 2500 TITL 'SPOD state-six solver sensitivity'",
        "ALLG DIAM 0 SN 8 SCAT 3 ;",
        "SNAP_SEED := BACKUP: SNAP :: LIST 1 ITEM 1 ;",
        "TRACK_SEED := TRKAX ;",
        "MACRO_SEED := MACROLIB3 ;",
    )
    bad = [item for item in literal_requirements if source.count(item) != 1]
    if bad:
        raise AssertionError(f"seed deck lacks exact locked literals: {bad}")

    for index, temperature in SNAPSHOTS:
        rendered = f"{temperature:.1f}"
        begin = f'ECHO "LEVEL5-SEED-SNAPSHOT-BEGIN" {index} {rendered} ;'
        end = f'ECHO "LEVEL5-SEED-SNAPSHOT-END" {index} {rendered} ;'
        if source.count(begin) != 1 or source.count(end) != 1:
            raise AssertionError(
                f"seed deck snapshot-{index} markers/temperature differ"
            )
        call = re.compile(
            rf"MICROLIB2\s+SYSTEM\s+FLUX\s+TRACK\s+TRACK_f\s*:=\s*"
            rf"SpotSnapBld\s+glow_rnr\s*::\s*{re.escape(rendered)}\s+"
            rf"<<T_clad>>\s+<<T_Na>>\s+<<solver_eps>>\s*;",
            re.IGNORECASE | re.DOTALL,
        )
        if len(call.findall(source)) != 1:
            raise AssertionError(f"snapshot-{index} constructor differs")
        for object_name in ("TRACK", "MICROLIB2", "SYSTEM", "FLUX"):
            if index == 1 and object_name == "TRACK":
                pattern = (
                    rf"SNAP\s*:=\s*BACKUP:\s*TRACK\s*::\s*LIST\s+3\s+"
                    rf"ITEM\s+{index}\s*;"
                )
            else:
                pattern = (
                    rf"SNAP\s*:=\s*BACKUP:\s*SNAP\s+{object_name}\s*::\s*"
                    rf"ITEM\s+{index}\s*;"
                )
            if len(re.findall(pattern, source, re.IGNORECASE)) != 1:
                raise AssertionError(
                    f"snapshot-{index} {object_name} archive differs"
                )

    if len(re.findall(r"\bSpotSnapBld\s+glow_rnr\s*::", source)) != 3:
        raise AssertionError("seed deck must contain exactly three snapshot calls")
    delete_all = re.findall(
        r"MICROLIB2\s+SYSTEM\s+FLUX\s+TRACK\s+TRACK_f\s*:=\s*DELETE:\s*"
        r"MICROLIB2\s+SYSTEM\s+FLUX\s+TRACK\s+TRACK_f\s*;",
        source,
        re.IGNORECASE | re.DOTALL,
    )
    delete_last = re.findall(
        r"MICROLIB2\s+SYSTEM\s+FLUX\s*:=\s*DELETE:\s*"
        r"MICROLIB2\s+SYSTEM\s+FLUX\s*;",
        source,
        re.IGNORECASE | re.DOTALL,
    )
    if len(delete_all) != 2 or len(delete_last) != 1:
        raise AssertionError("snapshot sequential-track lifetime differs")
    if len(re.findall(r"\bDELETE\s*:", source, re.IGNORECASE)) != 4:
        raise AssertionError("seed deck contains an extra/missing DELETE invocation")

    ordered_patterns = (
        r"(?m)^SEQ_BINARY\s+TRACK_f\s*;[ \t]*$",
        r'ECHO\s+"LEVEL5-SEED-BEGIN"',
        r'ECHO\s+"LEVEL5-SEED-SOLVER-EPS-OUT/UNK/THER"',
        r'ECHO\s+"LEVEL5-SEED-SNAPSHOT-BEGIN"\s+1\s+650\.0',
        r'ECHO\s+"LEVEL5-SEED-SNAPSHOT-END"\s+1\s+650\.0',
        r'ECHO\s+"LEVEL5-SEED-SNAPSHOT-BEGIN"\s+2\s+750\.0',
        r'ECHO\s+"LEVEL5-SEED-SNAPSHOT-END"\s+2\s+750\.0',
        r'ECHO\s+"LEVEL5-SEED-SNAPSHOT-BEGIN"\s+3\s+850\.0',
        r'ECHO\s+"LEVEL5-SEED-SNAPSHOT-END"\s+3\s+850\.0',
        r"MICROLIB2\s+SYSTEM\s+FLUX\s*:=\s*DELETE:\s*"
        r"MICROLIB2\s+SYSTEM\s+FLUX\s*;",
        r"(?m)^SEQ_BINARY\s+TRACK_f\s*::\s*FILE\s+'\./TRACK_f'\s*;[ \t]*$",
        r'ECHO\s+"LEVEL5-SEED-RADIAL-TRACK-BOUND"',
        r'ECHO\s+"LEVEL5-SEED-AXIAL-TRACK-BEGIN"',
        r"GEOM_AX\s*:=\s*GEO:",
        r"TRKAX\s*:=\s*SPOT:",
        r'ECHO\s+"LEVEL5-SEED-AXIAL-TRACK-END"',
        r'ECHO\s+"LEVEL5-SEED-AXIAL-MACROLIB-BEGIN"',
        r"MACROLIB3\s*:=\s*SpotLibrary\s+SNAP\s*::\s*;",
        r'ECHO\s+"LEVEL5-SEED-AXIAL-MACROLIB-END"',
        r'ECHO\s+"LEVEL5-SEED-OUTPUT-BEGIN"',
        r"SNAP_SEED\s*:=\s*BACKUP:",
        r"TRACK_SEED\s*:=\s*TRKAX\s*;",
        r"MACRO_SEED\s*:=\s*MACROLIB3\s*;",
        r'ECHO\s+"LEVEL5-SEED-OUTPUT-END"',
        r'ECHO\s+"LEVEL5-SEED-COMPLETE"',
        r"(?m)^END:\s*;[ \t]*$",
    )
    positions = [one_position(source, pattern, pattern) for pattern in ordered_patterns]
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        raise AssertionError("seed deck call/marker ordering differs")

    required_geometry = (
        r"GEOM_AX\s*:=\s*GEO:\s*::\s*CAR1D\s+3\s+"
        r"X-\s+VOID\s+X\+\s+VOID\s+MIX\s+1\s+2\s+3\s+"
        r"MESHX\s+0\.0\s+50\.0\s+100\.0\s+150\.0\s+"
        r"SPLITX\s+20\s+20\s+20\s*;"
    )
    if len(re.findall(required_geometry, source, re.IGNORECASE | re.DOTALL)) != 1:
        raise AssertionError("seed axial geometry differs")

    forbidden = (
        r"\bASM\s*:",
        r"\bFLU\s*:",
        r"\bSPOD\s+[0-9<]",
        r"\bSPO(?:LEAK|GBAL|PROJ|CONV|FSRC|FCHK|PHYS)\s*:",
        r"\bRECOVER\s*:",
        r"\bSpotRefFS\b",
        r"\bTYPE\s+S\b",
        r"\bB1\s+SIGS\b",
        r"\bSYSTEM_AX\b",
        r"\bAXFLUX\b",
        r"\bALPHA\b",
        r"\bOMEGA\b",
        r"\bRELAX\w*\b",
        r"\bDAMP\w*\b",
        r"\bEMPIR\w*\b",
        r"\bCALIBRAT\w*\b",
        r"\bCUTOFF\b",
        r"\bRANK\s*3\b",
        r"\bX10\b",
    )
    hits = [pattern for pattern in forbidden if re.search(
        pattern, source, re.IGNORECASE
    )]
    if hits:
        raise AssertionError(f"seed deck contains prohibited treatment work: {hits}")


def runtime_records(text: str) -> list[tuple[str, int]]:
    """Return joined runtime ECHO payloads and their character positions."""

    physical: list[tuple[int, str, int]] = []
    previous_was_echo = False
    offset = 0
    for line in text.splitlines(keepends=True):
        match = re.match(r"^\s*>\|(.*?)\|>(\d+)\s*$", line)
        if match is None:
            previous_was_echo = False
            offset += len(line)
            continue
        payload = match.group(1).strip()
        source_line = int(match.group(2))
        if previous_was_echo and physical[-1][0] == source_line:
            old_line, old_payload, old_position = physical[-1]
            physical[-1] = (
                old_line,
                f"{old_payload} {payload}".strip(),
                old_position,
            )
        else:
            physical.append((source_line, payload, offset))
        previous_was_echo = True
        offset += len(line)
    return [(payload, position) for _, payload, position in physical]


def one_runtime_record(
    records: list[tuple[str, int]], label: str
) -> tuple[str, int]:
    matches = [item for item in records if item[0] == label]
    if len(matches) != 1:
        raise AssertionError(f"expected one runtime {label} record: {matches}")
    return matches[0]


def indexed_temperature_records(
    records: list[tuple[str, int]], label: str
) -> list[tuple[int, float, int]]:
    pattern = re.compile(rf"{re.escape(label)}\s+(\d+)\s+({NUMBER})")
    result: list[tuple[int, float, int]] = []
    for payload, position in records:
        match = pattern.fullmatch(payload)
        if match is not None:
            result.append(
                (
                    int(match.group(1)),
                    as_float(match.group(2), f"{label} temperature"),
                    position,
                )
            )
    return result


def module_census(text: str) -> list[str]:
    begins = MODULE_BEGIN_RE.findall(text)
    ends = MODULE_END_RE.findall(text)
    if begins != ends:
        raise AssertionError(f"module begin/end trace differs: {begins}/{ends}")
    return [name.upper() for name in begins]


def telemetry_census(text: str, modules: list[str], label: str) -> None:
    raw_lines = MODULE_TELEMETRY_LINE_RE.findall(text)
    records = list(MODULE_TELEMETRY_RE.finditer(text))
    if len(raw_lines) != len(records):
        raise AssertionError(f"{label} has malformed module telemetry")
    names = [record.group(1).upper() for record in records]
    if names != modules:
        raise AssertionError(
            f"{label} module telemetry census/order differs: {names}/{modules}"
        )
    for position, record in enumerate(records, start=1):
        elapsed = as_float(record.group(2), f"{label} telemetry-{position} time")
        memory = as_float(record.group(3), f"{label} telemetry-{position} memory")
        if elapsed < 0.0 or memory < 0.0:
            raise AssertionError(f"{label} has negative module telemetry")


def parse_snapshot_terminal(
    scope: str, index: int, temperature: float
) -> SnapshotTerminal:
    label = f"snapshot-{index}"
    modules = module_census(scope)
    expected_scope_counts = {
        "LIB": 1,
        "SALT": 2,
        "TONE": 1,
        "MCCGT": 1,
        "ASM": 1,
        "FLU": 1,
        "GREP": 1,
        "BACKUP": 4,
    }
    if Counter(modules) != Counter(expected_scope_counts):
        raise AssertionError(f"{label} module census differs: {Counter(modules)}")
    if [name for name in modules if name in ("ASM", "FLU")] != ["ASM", "FLU"]:
        raise AssertionError(f"{label} radial ASM/FLU order differs")

    type_k = list(
        re.finditer(r"SpotSnapBld: FLU TYPE K \(no buckling\)", scope)
    )
    flu_begin = list(
        re.finditer(r"^->@BEGIN MODULE :\s*FLU:[ \t]*$", scope, re.MULTILINE)
    )
    flu_end = list(
        re.finditer(r"^->@END MODULE\s+:\s*FLU:[ \t]*$", scope, re.MULTILINE)
    )
    if len(type_k) != 1 or len(flu_begin) != 1 or len(flu_end) != 1:
        raise AssertionError(f"{label} is not one complete TYPE-K FLU call")

    outer = list(OUTER_TERM_RE.finditer(scope))
    inner = list(INNER_TERM_RE.finditer(scope))
    if len(outer) != 1 or len(inner) != 1:
        raise AssertionError(f"{label} lacks one terminal outer/inner pair")
    if not (
        type_k[0].start()
        < flu_begin[0].start()
        < outer[0].start()
        < inner[0].start()
        < flu_end[0].start()
    ):
        raise AssertionError(f"{label} terminal ordering differs")

    outer_values = outer[0].groups()
    inner_values = inner[0].groups()
    outer_iterations = int(outer_values[0])
    outer_cap = int(outer_values[1])
    keff = as_float(outer_values[2], f"{label} keff")
    eext = as_float(outer_values[3], f"{label} EEXT")
    epsout = as_float(outer_values[4], f"{label} EPSOUT")
    eunk = as_float(outer_values[5], f"{label} EUNK")
    epsunk = as_float(outer_values[6], f"{label} EPSUNK")
    eunk_valid = int(outer_values[7])
    inner_iterations = int(inner_values[0])
    inner_cap = int(inner_values[1])
    einr = as_float(inner_values[2], f"{label} EINR")
    epsinr = as_float(inner_values[3], f"{label} EPSINR")
    first_unconverged = int(inner_values[4])
    inner_state = int(inner_values[5])
    groups = int(inner_values[6])
    numeric = (keff, eext, epsout, eunk, epsunk, einr, epsinr)
    if any(value < 0.0 for value in numeric) or keff <= 0.0:
        raise AssertionError(f"{label} has an invalid terminal primitive: {numeric}")
    if (
        outer_cap != 500
        or not 2 <= outer_iterations < outer_cap
        or inner_cap != 740
        or not 1 <= inner_iterations < inner_cap
        or eunk_valid != 1
        or groups != 370
        or first_unconverged != 371
        or inner_state != 1
    ):
        raise AssertionError(f"{label} terminal structure differs")
    if not all(same_real32(value, SOLVER_EPS) for value in (
        epsout, epsunk, epsinr
    )):
        raise AssertionError(f"{label} terminal tolerances differ")
    if eext >= epsout or eunk >= epsunk or einr >= epsinr:
        raise AssertionError(f"{label} printed residual contradicts PASS")

    starts = [
        as_float(value, f"{label} SpotSnapBld temperature")
        for value in re.findall(
            rf"SpotSnapBld: T_comb=\s*({NUMBER})\s+C\b", scope
        )
    ]
    finished = [
        (
            as_float(k, f"{label} reported K"),
            as_float(t, f"{label} final temperature"),
        )
        for k, t in re.findall(
            rf"SpotSnapBld: snap K_TYPEK_radial\s*=\s*({NUMBER})\s+"
            rf"\(T_comb=\s*({NUMBER})\s+C\)",
            scope,
        )
    ]
    if starts != [temperature] or len(finished) != 1:
        raise AssertionError(f"{label} physical temperature records differ")
    if finished[0][0] <= 0.0 or finished[0][1] != temperature:
        raise AssertionError(f"{label} final physical record is invalid")
    # The procedure's rounded K ECHO is corroborating evidence.  Its reduced
    # precision is intentionally not compared bitwise with the terminal K.

    return SnapshotTerminal(
        index=index,
        temperature=temperature,
        outer_iterations=outer_iterations,
        inner_iterations=inner_iterations,
        keff=keff,
        eigenvalue_residual=eext,
        outer_flux_residual=eunk,
        inner_flux_residual=einr,
    )


def audit_seed_log(path: Path, label: str) -> tuple[SnapshotTerminal, ...]:
    text = require_ascii(path, f"{label} log")
    lowered = text.lower()
    failure_tokens = (
        "xabort",
        "kernel error",
        "convergence not reached",
        "flu2dr-diag",
        "invalid projected flux",
        "maximum number of iterations",
    )
    hits = [token for token in failure_tokens if token in lowered]
    if hits:
        raise AssertionError(f"{label} contains an abort/cap record: {hits}")

    normal_ends = list(NORMAL_END_RE.finditer(text))
    cpu_records = list(CPU_RE.finditer(text))
    if len(normal_ends) != 1 or len(cpu_records) != 1:
        raise AssertionError(f"{label} lacks one final CPU/normal-end record")
    if (
        cpu_records[0].start() >= normal_ends[0].start()
        or text[cpu_records[0].end():normal_ends[0].start()].strip()
    ):
        raise AssertionError(f"{label} CPU record is not the final driver record")
    cpu_seconds = as_float(cpu_records[0].group(2), f"{label} CPU seconds")
    if (
        cpu_seconds < 0.0
        or text[normal_ends[0].end():] != DRAGON_SUCCESS_EPILOGUE
    ):
        raise AssertionError(f"{label} normal end is not the final valid record")

    modules = module_census(text)
    telemetry_census(text, modules, label)
    if Counter(modules) != Counter(EXPECTED_MODULE_COUNTS):
        raise AssertionError(f"{label} module census differs: {Counter(modules)}")
    prohibited_modules = {
        "SPOLEAK", "SPOGBAL", "SPOPROJ", "SPOCONV", "SPOFSRC",
        "SPOFCHK", "SPOPHYS", "RECOVER",
    }
    if prohibited_modules.intersection(modules):
        raise AssertionError(f"{label} ran a trajectory/axial module")

    records = runtime_records(text)
    seed_begin = one_runtime_record(records, "LEVEL5-SEED-BEGIN")[1]
    control_pattern = re.compile(
        rf"LEVEL5-SEED-SOLVER-EPS-OUT/UNK/THER\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    controls = [
        (match.groups(), position)
        for payload, position in records
        if (match := control_pattern.fullmatch(payload))
    ]
    if len(controls) != 1:
        raise AssertionError(f"{label} solver control marker differs")
    control_values = tuple(
        as_float(value, f"{label} solver tolerance")
        for value in controls[0][0]
    )
    if control_values != (SOLVER_EPS,) * 3:
        raise AssertionError(f"{label} solver controls differ: {control_values}")

    begins = indexed_temperature_records(
        records, "LEVEL5-SEED-SNAPSHOT-BEGIN"
    )
    ends = indexed_temperature_records(records, "LEVEL5-SEED-SNAPSHOT-END")
    expected_pairs = list(SNAPSHOTS)
    if [(i, t) for i, t, _ in begins] != expected_pairs:
        raise AssertionError(f"{label} snapshot begin markers differ: {begins}")
    if [(i, t) for i, t, _ in ends] != expected_pairs:
        raise AssertionError(f"{label} snapshot end markers differ: {ends}")

    track_begin = one_runtime_record(
        records, "LEVEL5-SEED-AXIAL-TRACK-BEGIN"
    )[1]
    radial_track_bound = one_runtime_record(
        records, "LEVEL5-SEED-RADIAL-TRACK-BOUND"
    )[1]
    track_end = one_runtime_record(records, "LEVEL5-SEED-AXIAL-TRACK-END")[1]
    macro_begin = one_runtime_record(
        records, "LEVEL5-SEED-AXIAL-MACROLIB-BEGIN"
    )[1]
    macro_end = one_runtime_record(
        records, "LEVEL5-SEED-AXIAL-MACROLIB-END"
    )[1]
    output_begin = one_runtime_record(records, "LEVEL5-SEED-OUTPUT-BEGIN")[1]
    output_end = one_runtime_record(records, "LEVEL5-SEED-OUTPUT-END")[1]
    complete = one_runtime_record(records, "LEVEL5-SEED-COMPLETE")[1]

    order = [seed_begin, controls[0][1]]
    terminals: list[SnapshotTerminal] = []
    for (index, temperature, begin), (_, _, end) in zip(begins, ends):
        if begin >= end:
            raise AssertionError(f"{label} snapshot-{index} scope is reversed")
        order.extend((begin, end))
        terminals.append(
            parse_snapshot_terminal(text[begin:end], index, temperature)
        )
    order.extend(
        (
            radial_track_bound,
            track_begin,
            track_end,
            macro_begin,
            macro_end,
            output_begin,
            output_end,
            complete,
            cpu_records[0].start(),
            normal_ends[0].start(),
        )
    )
    if order != sorted(order) or len(order) != len(set(order)):
        raise AssertionError(f"{label} marker order differs")

    core_trace = [
        (name, position)
        for name, position in (
            (match.group(1).upper(), match.start())
            for match in MODULE_BEGIN_RE.finditer(text)
        )
        if name in ("ASM", "FLU", "GEO", "SPOT", "SPOLIB", "EQU")
    ]
    for name, position in core_trace:
        if name in ("ASM", "FLU") and not any(
            begin < position < end
            for (_, _, begin), (_, _, end) in zip(begins, ends)
        ):
            raise AssertionError(f"{label} has {name} outside a snapshot scope")
        if name in ("GEO", "SPOT") and not track_begin < position < track_end:
            raise AssertionError(f"{label} has {name} outside axial-track scope")
        if name == "SPOLIB" and not macro_begin < position < macro_end:
            raise AssertionError(f"{label} has SPOLIB outside macrolib scope")
        if name == "EQU" and not output_begin < position < output_end:
            raise AssertionError(f"{label} has EQU outside output scope")
    if re.search(r"SPOASM:|\bTYPE\s+S\b|\bB1\s+SIGS\b", text, re.IGNORECASE):
        raise AssertionError(f"{label} contains axial/trajectory solver evidence")
    if complete >= cpu_records[0].start():
        raise AssertionError(f"{label} completion marker is late")
    return tuple(terminals)


def normalize_log(text: str) -> str:
    """Normalize exactly the two passive telemetry fields in the protocol."""

    def telemetry(match: re.Match[str]) -> str:
        return (
            f"{match.group(1)}<TIME>{match.group(3)}"
            f"<MEMORY>{match.group(5)}"
        )

    normalized = TELEMETRY_RE.sub(telemetry, text)
    normal_ends = list(NORMAL_END_RE.finditer(normalized))
    cpu_records = list(CPU_RE.finditer(normalized))
    if len(normal_ends) == 1 and len(cpu_records) == 1:
        cpu = cpu_records[0]
        if (
            cpu.start() < normal_ends[0].start()
            and not normalized[cpu.end():normal_ends[0].start()].strip()
        ):
            normalized = (
                normalized[:cpu.start()]
                + f"{cpu.group(1)}<CPU>{cpu.group(3)}"
                + normalized[cpu.end():]
            )
    return normalized


def require_zero_status(path: Path, label: str) -> None:
    require_file(path, f"{label} status")
    if path.read_bytes() != b"0\n":
        raise AssertionError(f"{label} status is not canonical zero")


def payload_paths(directory: Path, label: str) -> dict[str, Path]:
    require_directory(directory, label)
    result = {name: directory / name for name in PAYLOADS}
    for name, path in result.items():
        require_file(path, f"{label} {name}")
    return result


def distinct_directory_contract(directories: Iterable[Path]) -> None:
    resolved = [directory.resolve(strict=True) for directory in directories]
    for index, left in enumerate(resolved):
        for right in resolved[index + 1:]:
            if left == right or left in right.parents or right in left.parents:
                raise AssertionError(
                    "seed A, seed B, and canonical directories are not disjoint"
                )


def distinct_file_contract(paths: Iterable[Path], label: str) -> None:
    identities = [(path.stat().st_dev, path.stat().st_ino) for path in paths]
    if len(identities) != len(set(identities)):
        raise AssertionError(f"{label} files are aliases/hard links")


def seed_lock_contract(path: Path, canonical: dict[str, Path]) -> None:
    text = require_ascii(path, "seed lock")
    lines = text.splitlines()
    expected_paths = [f"canonical/{name}" for name in PAYLOADS]
    parsed: list[tuple[str, str]] = []
    for line in lines:
        match = re.fullmatch(r"([0-9a-f]{64})  (canonical/[A-Za-z0-9_.-]+)", line)
        if match is None:
            raise AssertionError("seed lock does not use strict GNU-SHA grammar")
        parsed.append((match.group(1), match.group(2)))
    if [name for _, name in parsed] != expected_paths or len(parsed) != 4:
        raise AssertionError("seed lock payload order/set differs")
    for digest, relative in parsed:
        name = PurePosixPath(relative).name
        if digest != sha256(canonical[name]):
            raise AssertionError(f"seed lock hash differs for {name}")


def _no_symlink_components(root: Path, relative: PurePosixPath) -> None:
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise AssertionError(f"manifest path traverses a symlink: {relative}")


def input_manifest_contract(
    path: Path,
    deck: Path,
    protocol: Path,
    protocol_lock: Path,
    xsm_semantic_checker: Path,
) -> None:
    text = require_ascii(path, "seed input manifest")
    lines = text.splitlines()
    if not lines:
        raise AssertionError("seed input manifest is empty")
    parsed: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in lines:
        match = re.fullmatch(
            r"([0-9a-f]{64})  ([A-Za-z0-9_.+/-]+)", line
        )
        if match is None:
            raise AssertionError("seed input manifest has noncanonical grammar")
        digest, relative_text = match.groups()
        relative = PurePosixPath(relative_text)
        if (
            relative.is_absolute()
            or not relative.parts
            or any(part in ("", ".", "..") for part in relative.parts)
            or relative_text in seen
        ):
            raise AssertionError(f"invalid/duplicate manifest path: {relative_text}")
        seen.add(relative_text)
        _no_symlink_components(path.parent, relative)
        target = path.parent.joinpath(*relative.parts)
        require_file(target, f"manifest input {relative_text}")
        if sha256(target) != digest:
            raise AssertionError(f"manifest hash differs for {relative_text}")
        parsed.append((digest, relative_text))

    relative_paths = [relative for _, relative in parsed]
    if relative_paths != sorted(relative_paths):
        raise AssertionError("seed input manifest is not path-sorted")

    inputs_root = path.parent / "inputs"
    require_directory(inputs_root, "seed inputs root")
    inventory: list[str] = []
    for candidate in inputs_root.rglob("*"):
        if candidate.is_symlink():
            raise AssertionError(f"seed inputs contain a symlink: {candidate}")
        if candidate.is_dir():
            continue
        require_file(candidate, f"seed input inventory {candidate}")
        inventory.append(candidate.relative_to(path.parent).as_posix())
    inventory.sort()
    if relative_paths != inventory:
        raise AssertionError(
            "seed input manifest does not exactly cover the inputs tree"
        )

    require_file(xsm_semantic_checker, "frozen XSM semantic checker")
    semantic_checker_digest = sha256(xsm_semantic_checker)
    if semantic_checker_digest != XSM_SEMANTIC_CHECKER_SHA256:
        raise AssertionError(
            "frozen XSM semantic-checker hash differs: "
            f"{semantic_checker_digest} != {XSM_SEMANTIC_CHECKER_SHA256}"
        )
    required = {
        deck.name: sha256(deck),
        protocol.name: sha256(protocol),
        protocol_lock.name: sha256(protocol_lock),
        xsm_semantic_checker.name: semantic_checker_digest,
        Path(__file__).name: sha256(Path(__file__)),
    }
    for basename, digest in required.items():
        matches = [
            actual for actual, relative in parsed
            if PurePosixPath(relative).name == basename
        ]
        if matches != [digest]:
            raise AssertionError(
                f"input manifest does not bind one exact {basename}: {matches}"
            )

    required_relative = {
        "inputs/upstream/revision2_failure_artifact_manifest.sha256": (
            REVISION2_FAILURE_ARTIFACT_SHA256
        ),
    }
    parsed_by_relative = {relative: digest for digest, relative in parsed}
    for relative, digest in required_relative.items():
        if parsed_by_relative.get(relative) != digest:
            raise AssertionError(
                "input manifest does not bind the frozen revision-2 failure "
                f"artifact: {relative}"
            )


def input_manifest_lock_contract(lock: Path, manifest: Path) -> None:
    text = require_ascii(lock, "seed input-manifest lock")
    expected = f"{sha256(manifest)}  input_manifest.sha256\n"
    if text != expected:
        raise AssertionError("seed input-manifest lock grammar or digest differs")


def _json_object_without_duplicates(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise AssertionError(f"semantic report has duplicate JSON key: {key}")
        result[key] = value
    return result


def _require_json_keys(
    value: object, keys: set[str], label: str
) -> dict[str, object]:
    if type(value) is not dict:
        raise AssertionError(f"{label} is not a JSON object")
    result = value
    if set(result) != keys:
        raise AssertionError(
            f"{label} JSON key set differs: {sorted(result)}/{sorted(keys)}"
        )
    return result


def _require_json_value(actual: object, expected: object, label: str) -> None:
    if type(actual) is not type(expected) or actual != expected:
        raise AssertionError(f"{label} differs: {actual!r} != {expected!r}")


def _semantic_side_contract(
    value: object, *, expected_file_sha256: str, label: str
) -> None:
    side = _require_json_keys(
        value,
        {
            "bytes",
            "canonical_sha256",
            "directory_extent_count",
            "file_sha256",
            "highest_address_words",
            "logical_kind_counts",
            "logical_nodes",
            "physical_coverage",
            "physical_words",
            "record_type_counts",
            "record_value_bytes",
        },
        label,
    )
    expected_scalars = {
        "bytes": 4 * MACROLIB_PHYSICAL_WORDS,
        "canonical_sha256": MACROLIB_CANONICAL_SHA256,
        "directory_extent_count": MACROLIB_DIRECTORY_EXTENTS,
        "file_sha256": expected_file_sha256,
        "highest_address_words": MACROLIB_PHYSICAL_WORDS,
        "logical_kind_counts": MACROLIB_KIND_COUNTS,
        "logical_nodes": MACROLIB_LOGICAL_NODES,
        "physical_words": MACROLIB_PHYSICAL_WORDS,
        "record_type_counts": MACROLIB_TYPE_COUNTS,
        "record_value_bytes": MACROLIB_RECORD_VALUE_BYTES,
    }
    for key, expected in expected_scalars.items():
        _require_json_value(side[key], expected, f"{label}.{key}")

    coverage = _require_json_keys(
        side["physical_coverage"],
        {
            "clean_packed",
            "first_gaps",
            "first_overlaps",
            "full_nonoverlapping_logical_coverage",
            "gap_count",
            "gap_words",
            "overlap_count",
            "overlap_words",
            "owned_words_with_multiplicity",
            "trailing_words_after_highest",
        },
        f"{label}.physical_coverage",
    )
    expected_coverage = {
        "clean_packed": True,
        "first_gaps": [],
        "first_overlaps": [],
        "full_nonoverlapping_logical_coverage": True,
        "gap_count": 0,
        "gap_words": 0,
        "overlap_count": 0,
        "overlap_words": 0,
        "owned_words_with_multiplicity": MACROLIB_PHYSICAL_WORDS,
        "trailing_words_after_highest": 0,
    }
    for key, expected in expected_coverage.items():
        _require_json_value(
            coverage[key], expected, f"{label}.physical_coverage.{key}"
        )


def semantic_macrolib_report_contract(
    checker: Path,
    report: Path,
    accepted_macrolib: Path,
    canonical_macrolib: Path,
) -> None:
    """Replay and audit the frozen full-tree, bitwise XSM identity check."""

    require_file(checker, "frozen XSM semantic checker")
    require_file(accepted_macrolib, "accepted axial macrolib")
    require_file(canonical_macrolib, "canonical axial macrolib")
    report_text = require_ascii(report, "axial-macrolib semantic report")
    distinct_file_contract(
        (checker, report, accepted_macrolib, canonical_macrolib),
        "semantic checker/report/macrolibs",
    )

    checker_digest = sha256(checker)
    if checker_digest != XSM_SEMANTIC_CHECKER_SHA256:
        raise AssertionError(
            "executed XSM semantic-checker hash differs: "
            f"{checker_digest} != {XSM_SEMANTIC_CHECKER_SHA256}"
        )

    accepted_digest = sha256(accepted_macrolib)
    if accepted_digest != ACCEPTED_AXIAL_MACROLIB_RAW_SHA256:
        raise AssertionError(
            "accepted axial-macrolib reference raw hash differs: "
            f"{accepted_digest} != {ACCEPTED_AXIAL_MACROLIB_RAW_SHA256}"
        )
    canonical_digest = sha256(canonical_macrolib)
    command = (
        sys.executable,
        str(checker),
        str(accepted_macrolib),
        str(canonical_macrolib),
        "--require-clean-packed",
        "--expected-words",
        str(MACROLIB_PHYSICAL_WORDS),
        "--expected-nodes",
        str(MACROLIB_LOGICAL_NODES),
        "--expected-records",
        str(MACROLIB_RECORDS),
        "--expected-value-bytes",
        str(MACROLIB_RECORD_VALUE_BYTES),
        "--expected-canonical-sha256",
        MACROLIB_CANONICAL_SHA256,
    )
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["LC_ALL"] = "C"
    try:
        replay = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            env=environment,
        )
    except OSError as exc:
        raise AssertionError("unable to execute frozen XSM semantic checker") from exc
    if replay.returncode != 0:
        raise AssertionError(
            f"frozen XSM semantic checker returned {replay.returncode}"
        )
    if replay.stderr != b"":
        raise AssertionError("frozen XSM semantic checker wrote to stderr")
    report_bytes = report_text.encode("ascii")
    if replay.stdout != report_bytes:
        raise AssertionError(
            "sealed axial-macrolib semantic report differs from checker replay"
        )

    try:
        parsed = json.loads(
            report_text, object_pairs_hook=_json_object_without_duplicates
        )
    except json.JSONDecodeError as exc:
        raise AssertionError("semantic report is not valid JSON") from exc
    root = _require_json_keys(
        parsed,
        {"checks", "comparison", "format", "left", "ok", "right", "status"},
        "semantic report",
    )
    _require_json_value(root["format"], XSM_SEMANTIC_FORMAT, "report.format")
    _require_json_value(root["status"], "pass", "report.status")
    _require_json_value(root["ok"], True, "report.ok")
    _semantic_side_contract(
        root["left"],
        expected_file_sha256=accepted_digest,
        label="report.left",
    )
    _semantic_side_contract(
        root["right"],
        expected_file_sha256=canonical_digest,
        label="report.right",
    )

    comparison = _require_json_keys(
        root["comparison"],
        {
            "bitwise_equal_record_count",
            "bitwise_equal_record_value_bytes",
            "metadata_difference_count",
            "metadata_difference_output_truncated",
            "metadata_differences",
            "only_left",
            "only_left_count",
            "only_right",
            "only_right_count",
            "path_difference_output_truncated",
            "path_sets_equal",
            "semantic_bitwise_equal",
            "value_difference_count",
            "value_difference_output_truncated",
            "value_differences",
        },
        "report.comparison",
    )
    expected_comparison = {
        "bitwise_equal_record_count": MACROLIB_RECORDS,
        "bitwise_equal_record_value_bytes": MACROLIB_RECORD_VALUE_BYTES,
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
    }
    for key, expected in expected_comparison.items():
        _require_json_value(
            comparison[key], expected, f"report.comparison.{key}"
        )

    checks = _require_json_keys(
        root["checks"],
        {"clean_packed", "expected", "semantic_identity"},
        "report.checks",
    )
    semantic_identity = _require_json_keys(
        checks["semantic_identity"], {"passed"},
        "report.checks.semantic_identity",
    )
    _require_json_value(
        semantic_identity["passed"], True,
        "report.checks.semantic_identity.passed",
    )
    clean_packed = _require_json_keys(
        checks["clean_packed"], {"left", "passed", "required", "right"},
        "report.checks.clean_packed",
    )
    for key in ("left", "passed", "required", "right"):
        _require_json_value(
            clean_packed[key], True, f"report.checks.clean_packed.{key}"
        )

    expected_checks = _require_json_keys(
        checks["expected"], {"left", "passed", "requested", "right"},
        "report.checks.expected",
    )
    requested = {
        "canonical_sha256": MACROLIB_CANONICAL_SHA256,
        "nodes": MACROLIB_LOGICAL_NODES,
        "records": MACROLIB_RECORDS,
        "value_bytes": MACROLIB_RECORD_VALUE_BYTES,
        "words": MACROLIB_PHYSICAL_WORDS,
    }
    _require_json_value(
        expected_checks["requested"], requested,
        "report.checks.expected.requested",
    )
    _require_json_value(
        expected_checks["passed"], True,
        "report.checks.expected.passed",
    )
    passed_fields = {key: True for key in requested}
    _require_json_value(
        expected_checks["left"], passed_fields,
        "report.checks.expected.left",
    )
    _require_json_value(
        expected_checks["right"], passed_fields,
        "report.checks.expected.right",
    )


def final_contract(args: argparse.Namespace) -> None:
    # The external semantic checker must be proven to be the exact frozen
    # input before it is ever executed.
    input_manifest_contract(
        args.input_manifest,
        args.deck,
        args.protocol,
        args.protocol_lock,
        args.xsm_semantic_checker,
    )
    input_manifest_lock_contract(args.input_manifest_lock, args.input_manifest)

    run_a = payload_paths(args.run_a, "seed A")
    run_b = payload_paths(args.run_b, "seed B")
    canonical = payload_paths(args.canonical, "canonical seed")
    distinct_directory_contract((args.run_a, args.run_b, args.canonical))

    logs: list[str] = []
    audits: list[tuple[SnapshotTerminal, ...]] = []
    for label, directory in (("seed A", args.run_a), ("seed B", args.run_b)):
        status = directory / "run.status"
        stderr = directory / "run.err"
        log = directory / "run.log"
        require_zero_status(status, label)
        require_file(stderr, f"{label} stderr", allow_empty=True)
        if stderr.stat().st_size != 0:
            raise AssertionError(f"{label} stderr is not empty")
        audits.append(audit_seed_log(log, label))
        logs.append(normalize_log(require_ascii(log, f"{label} log")))
    if logs[0] != logs[1]:
        raise AssertionError("seed A/B logs differ beyond locked telemetry fields")
    if audits[0] != audits[1]:
        raise AssertionError("seed A/B physical terminal audits differ")
    for name in ("run.status", "run.err", "run.log"):
        distinct_file_contract(
            (args.run_a / name, args.run_b / name), f"seed A/B {name}"
        )

    for name in PAYLOADS:
        distinct_file_contract(
            (run_a[name], run_b[name], canonical[name]), name
        )
        digest_a = sha256(run_a[name])
        digest_b = sha256(run_b[name])
        digest_canonical = sha256(canonical[name])
        if (
            not digest_a == digest_b == digest_canonical
            or not raw_equal(run_a[name], run_b[name])
            or not raw_equal(run_a[name], canonical[name])
        ):
            raise AssertionError(f"seed A/B/canonical bytes differ for {name}")

    track_name = "initial_axial_track.xsm"
    require_file(args.accepted_track, f"accepted {track_name}")
    accepted_track_digest = sha256(args.accepted_track)
    if accepted_track_digest != ACCEPTED_AXIAL_TRACK_SHA256:
        raise AssertionError(
            "accepted axial-track raw hash differs: "
            f"{accepted_track_digest} != {ACCEPTED_AXIAL_TRACK_SHA256}"
        )
    if sha256(canonical[track_name]) != ACCEPTED_AXIAL_TRACK_SHA256:
        raise AssertionError("canonical axial track differs from accepted raw hash")
    if not raw_equal(args.accepted_track, canonical[track_name]):
        raise AssertionError("accepted/canonical axial-track raw bytes differ")

    semantic_macrolib_report_contract(
        args.xsm_semantic_checker,
        args.macrolib_semantic_report,
        args.accepted_macrolib,
        canonical["initial_axial_macrolib.xsm"],
    )

    seed_lock_contract(args.seed_lock, canonical)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="audit the frozen common self-consistent trajectory seed"
    )
    result.add_argument("--deck", type=Path, required=True)
    result.add_argument("--protocol", type=Path, required=True)
    result.add_argument("--protocol-lock", type=Path, required=True)
    result.add_argument("--static-only", action="store_true")
    result.add_argument("--run-a", type=Path)
    result.add_argument("--run-b", type=Path)
    result.add_argument("--canonical", type=Path)
    result.add_argument("--seed-lock", type=Path)
    result.add_argument("--accepted-track", type=Path)
    result.add_argument("--accepted-macrolib", type=Path)
    result.add_argument("--xsm-semantic-checker", type=Path)
    result.add_argument("--macrolib-semantic-report", type=Path)
    result.add_argument("--input-manifest", type=Path)
    result.add_argument("--input-manifest-lock", type=Path)
    return result


def main(argv: Iterable[str] | None = None) -> None:
    cli = parser()
    args = cli.parse_args(argv)
    protocol_contract(args.protocol, args.protocol_lock)
    deck_contract(args.deck)
    final_names = (
        "run_a", "run_b", "canonical", "seed_lock", "accepted_track",
        "accepted_macrolib", "xsm_semantic_checker",
        "macrolib_semantic_report", "input_manifest",
        "input_manifest_lock",
    )
    if args.static_only:
        supplied = [name for name in final_names if getattr(args, name) is not None]
        if supplied:
            cli.error(f"--static-only does not accept final inputs: {supplied}")
        print(
            "SELF-CONSISTENT SEED STATIC PASS: frozen protocol/deck; "
            "three rank-neutral snapshot calls; no axial SPOD or trajectory map"
        )
        return
    missing = [name for name in final_names if getattr(args, name) is None]
    if missing:
        cli.error(f"final validation requires: {', '.join(missing)}")
    final_contract(args)
    print(
        "SELF-CONSISTENT SEED FINAL PASS: three strict TYPE-K snapshots per "
        "replicate; A/B normalized logs and all raw payloads exact; accepted "
        "axial track raw bytes and axial macrolib full-tree canonical/bitwise/"
        "packed identity, seed lock, statuses, stderr, and input manifest pass"
    )


if __name__ == "__main__":
    main()
