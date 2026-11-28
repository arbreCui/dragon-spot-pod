#!/usr/bin/env python3
"""Static contract for the frozen self-consistent rank trajectory.

This first-stage checker is deliberately source-only.  It validates the
revision-7 protocol, the common trajectory deck, the concrete rank-1/rank-2
deck pair, and the complete SpotRefFS -> SpotPlaneFS procedure chain.  It does
not execute Dragon and makes no claim about runtime call counts or numerical
termination.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
from typing import Iterable


PROTOCOL_SHA256 = (
    "56700d272847cc784a07213c234d0bf94d8eae8ae48105862a712786b87e27df"
)
PROTOCOL_LOCK_PATH = (
    "validation/level5/self_consistent_rank_trajectory_protocol.md"
)
CONTROL_LITERAL = "INTEGER spod_rank := 1 ;"
TREATMENT_LITERAL = "INTEGER spod_rank := 2 ;"
CLE_IDENTIFIER_LIMIT = 12
CLE_LINE_LIMIT = 120
CLE_IDENTIFIER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_]*(?![A-Za-z0-9_])"
)

SEED_FILES = {
    "SNAP_SEED": "./initial_snapshots.xsm",
    "TRACK_AX": "./initial_axial_track.xsm",
    "MACROLIB3": "./initial_axial_macrolib.xsm",
}
OUTPUT_FILES = {
    "TRACE_ARCH": "./trajectory_trace.xsm",
    "STATE6_ARCH": "./state6_complete.xsm",
    "AX7_ARCH": "./state7_axial.xsm",
    "S8PRE_ARCH": "./state8_pre_return.xsm",
    "AX8_ARCH": "./state8_axial.xsm",
    "S9PRE_ARCH": "./state9_pre_return.xsm",
    "SYS9_ARCH": "./state9_system.xsm",
    "AX9_ARCH": "./state9_axial.xsm",
    "STATE9_ARCH": "./state9_complete.xsm",
}

MAIN_LINKED_LISTS = {
    "SNAP",
    "TRACK",
    "SYSTEM_AX",
    "AXFLUX",
    "FLUX",
    "PRE_RETURN",
    "PREV_ARCH",
}
MAIN_MODULES = {
    "ASM",
    "FLU",
    "SPOLEAK",
    "SPOGBAL",
    "SPOPROJ",
    "SPOCONV",
    "BACKUP",
    "RECOVER",
    "GREP",
    "DELETE",
    "ABORT",
    "END",
}
REF_LOCAL_LINKED_LISTS = {"MICROLIB2", "SYSTEM", "FLUX", "FLUX_OLD"}
REF_MODULES = {"BACKUP", "RECOVER", "DELETE", "GREP", "END"}
PLANE_LOCAL_LINKED_LISTS = {"MACRO0", "FSOURCE"}
PLANE_MODULES = {"SPOFSRC", "ASM", "FLU", "SPOFCHK", "DELETE", "END"}

AXIAL_ASM = (
    "SYSTEM_AX := ASM: MACROLIB3 TRACK_AX SNAP :: "
    "EDIT 1 SPOD <<spod_rank>> ;"
)
AXIAL_FLU = (
    "AXFLUX := FLU: MACROLIB3 TRACK_AX SYSTEM_AX :: "
    "EDIT -3 TYPE K B1 SIGS EXTE 500 <<solver_eps>> "
    "UNKT <<solver_eps>> THER <<solver_eps>> ;"
)
AXIAL_GBAL = "AXFLUX := SPOGBAL: AXFLUX TRACK_AX SYSTEM_AX :: ;"
DIRECT_RETURN = (
    "SNAP := SPOLEAK: SNAP AXFLUX TRACK_AX :: >>leak_error<< ;"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_ascii(path: Path, label: str) -> str:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"{label} is not a regular file: {path}")
    raw = path.read_bytes()
    if not raw:
        raise AssertionError(f"{label} is empty: {path}")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AssertionError(f"{label} has noncanonical line endings")
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"{label} is not ASCII") from exc


def executable_source(text: str) -> str:
    """Remove CLE-2000 comments from source used by static contracts."""

    lines: list[str] = []
    for line in text.splitlines():
        if line.startswith("*"):
            continue
        line = line.split("!", 1)[0]
        line = re.sub(r"\(\*.*?\*\)", " ", line)
        lines.append(line)
    return "\n".join(lines)


def compact(text: str) -> str:
    return re.sub(r"\s+", " ", executable_source(text)).strip()


def without_quoted(text: str) -> str:
    return re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"", " ", text)


def cle_identifier_length_contract(text: str, label: str) -> None:
    """Enforce the CLE-2000 twelve-character executable-word limit."""

    bare = without_quoted(executable_source(text))
    too_long = sorted(
        {
            token
            for token in CLE_IDENTIFIER_PATTERN.findall(bare)
            if len(token) > CLE_IDENTIFIER_LIMIT
        },
        key=lambda token: (token.lower(), token),
    )
    if too_long:
        details = ", ".join(f"{token} ({len(token)})" for token in too_long)
        raise AssertionError(
            f"{label} has CLE-2000 identifiers longer than "
            f"{CLE_IDENTIFIER_LIMIT} characters: {details}"
        )


def cle_source_grammar_contract(text: str, label: str) -> None:
    """Enforce source-record rules that CLE-2000 checks before execution."""

    control = [
        (index, ord(character))
        for index, character in enumerate(text)
        if character != "\n" and not (" " <= character <= "~")
    ]
    if control:
        raise AssertionError(
            f"{label} contains a nonprinting CLE-2000 source byte: {control[0]}"
        )
    long_lines = [
        (number, len(line))
        for number, line in enumerate(text.splitlines(), 1)
        if len(line) > CLE_LINE_LIMIT
    ]
    if long_lines:
        raise AssertionError(
            f"{label} has CLE-2000 records beyond {CLE_LINE_LIMIT} columns: "
            f"{long_lines}"
        )
    indented_comments = [
        number
        for number, line in enumerate(text.splitlines(), 1)
        if line.lstrip().startswith("*") and not line.startswith("*")
    ]
    if indented_comments:
        raise AssertionError(
            f"{label} has indented CLE-2000 '*' comments on lines: "
            f"{indented_comments}"
        )
    cle_identifier_length_contract(text, label)


def require_count(text: str, needle: str, count: int, label: str) -> None:
    actual = text.count(needle)
    if actual != count:
        raise AssertionError(f"{label} count differs: {actual} != {count}")


def require_regex_count(
    text: str, pattern: str, count: int, label: str, *, flags: int = 0
) -> list[re.Match[str]]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != count:
        raise AssertionError(f"{label} count differs: {len(matches)} != {count}")
    return matches


def require_order(items: Iterable[tuple[str, int]]) -> None:
    ordered = list(items)
    for (left_label, left), (right_label, right) in zip(ordered, ordered[1:]):
        if left >= right:
            raise AssertionError(
                f"source order differs: {left_label} ({left}) must precede "
                f"{right_label} ({right})"
            )


def positions(text: str, needle: str, expected: int, label: str) -> list[int]:
    result: list[int] = []
    start = 0
    while True:
        position = text.find(needle, start)
        if position < 0:
            break
        result.append(position)
        start = position + len(needle)
    if len(result) != expected:
        raise AssertionError(f"{label} count differs: {len(result)} != {expected}")
    return result


def parse_named_block(code: str, keyword: str, label: str) -> set[str]:
    matches = require_regex_count(
        code,
        rf"^\s*{re.escape(keyword)}\b\s+(.+?)\s*;",
        1,
        label,
        flags=re.IGNORECASE | re.DOTALL | re.MULTILINE,
    )
    return set(re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", matches[0].group(1)))


def parse_modules(code: str, label: str) -> set[str]:
    matches = require_regex_count(
        code,
        r"\bMODULE\s+(.+?)\s*;",
        1,
        label,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return set(re.findall(r"\b([A-Za-z][A-Za-z0-9_]*)\s*:", matches[0].group(1)))


def parse_procedures(code: str, label: str) -> set[str]:
    matches = list(
        re.finditer(
            r"\bPROCEDURE\s+(.+?)\s*;",
            code,
            re.IGNORECASE | re.DOTALL,
        )
    )
    if not matches:
        return set()
    if len(matches) != 1:
        raise AssertionError(f"{label} declaration count differs: {len(matches)}")
    return set(
        re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", matches[0].group(1))
    )


def assignment_call_count(code: str, name: str, *, module: bool = True) -> int:
    suffix = r"\s*:" if module else r"\b"
    return len(
        re.findall(
            rf":=\s*{re.escape(name)}{suffix}", code, re.IGNORECASE
        )
    )


def protocol_contract(protocol: Path, protocol_lock: Path) -> None:
    require_ascii(protocol, "self-consistent trajectory protocol")
    lock = require_ascii(protocol_lock, "self-consistent trajectory protocol lock")
    expected_lock = f"{PROTOCOL_SHA256}  {PROTOCOL_LOCK_PATH}\n"
    if lock != expected_lock:
        raise AssertionError("trajectory protocol lock grammar or digest differs")
    actual = sha256(protocol)
    if actual != PROTOCOL_SHA256:
        raise AssertionError(
            f"trajectory protocol hash differs: {actual} != {PROTOCOL_SHA256}"
        )


def file_declaration_contract(code: str) -> None:
    sequence = re.findall(
        r"^\s*SEQ_BINARY\s+([A-Za-z][A-Za-z0-9_]*)\s*::\s*"
        r"FILE\s+'([^']+)'\s*;\s*$",
        code,
        re.IGNORECASE | re.MULTILINE,
    )
    if sequence != [("TRACK_f", "./initial_radial_track.bin")]:
        raise AssertionError(f"trajectory sequential-file declaration differs: {sequence}")
    if re.search(r"^\s*SEQ_ASCII\b", code, re.IGNORECASE | re.MULTILINE):
        raise AssertionError("trajectory deck contains a SEQ_ASCII input")

    xsm = re.findall(
        r"^\s*XSM_FILE\s+([A-Za-z][A-Za-z0-9_]*)\s*::\s*"
        r"FILE\s+'([^']+)'\s*;\s*$",
        code,
        re.IGNORECASE | re.MULTILINE,
    )
    actual = dict(xsm)
    expected = {**SEED_FILES, **OUTPUT_FILES}
    if len(xsm) != len(actual) or actual != expected:
        raise AssertionError(f"trajectory XSM-file declarations differ: {xsm}")
    paths = list(actual.values()) + [sequence[0][1]]
    if len(paths) != len(set(paths)):
        raise AssertionError("trajectory file paths are not pairwise distinct")


def rank_literal_contract(text: str, expected_rank: int) -> None:
    code = executable_source(text)
    normalized = compact(text)
    expected_literal = (
        CONTROL_LITERAL if expected_rank == 1 else TREATMENT_LITERAL
    )
    require_count(normalized, expected_literal, 1, "selected-rank initialization")
    other_literal = (
        TREATMENT_LITERAL if expected_rank == 1 else CONTROL_LITERAL
    )
    require_count(normalized, other_literal, 0, "opposite-rank initialization")
    require_regex_count(
        code,
        r"\bspod_rank\b",
        4,
        "spod_rank executable references",
        flags=re.IGNORECASE,
    )
    spod_arguments = re.findall(
        r"\bSPOD\s+(<<[A-Za-z_][A-Za-z0-9_]*>>|[-+]?\d+)",
        code,
        re.IGNORECASE,
    )
    if spod_arguments != ["<<spod_rank>>", "<<spod_rank>>"]:
        raise AssertionError(f"trajectory SPOD controls differ: {spod_arguments}")
    identifier_source = without_quoted(code)
    rank_identifiers = {
        token.lower()
        for token in re.findall(
            r"\b[A-Za-z_][A-Za-z0-9_]*rank[A-Za-z0-9_]*\b",
            identifier_source,
            re.IGNORECASE,
        )
    }
    if rank_identifiers != {"spod_rank"}:
        raise AssertionError(
            f"trajectory contains another rank control: {sorted(rank_identifiers)}"
        )


def flow_contract(text: str) -> None:
    code = executable_source(text)
    normalized = compact(text)
    require_count(
        normalized,
        "INTEGER iter max_returns := 0 9 ;",
        1,
        "fixed-window initialization",
    )
    require_count(
        normalized,
        "WHILE iter max_returns < DO",
        1,
        "outer fixed-window loop",
    )
    require_count(
        normalized,
        "WHILE isnap 3 < DO",
        1,
        "three-plane audit loop",
    )
    require_regex_count(
        code, r"\bWHILE\b", 2, "WHILE statements", flags=re.IGNORECASE
    )
    require_regex_count(
        code, r"\bENDWHILE\b", 2, "ENDWHILE statements", flags=re.IGNORECASE
    )
    require_count(
        normalized,
        "EVALUATE iter := iter 1 + ;",
        1,
        "outer-loop increment",
    )
    if re.search(r"\bEVALUATE\s+max_returns\b", code, re.IGNORECASE):
        raise AssertionError("max_returns is modified after initialization")
    iter_writes = re.findall(
        r"\bEVALUATE\s+iter\s*:=", code, re.IGNORECASE
    )
    if len(iter_writes) != 1:
        raise AssertionError(f"iter update count differs: {len(iter_writes)}")

    expected_if_counts = {
        "IF nsnap 3 = THEN": 1,
        "IF iter 7 = THEN": 1,
        "IF iter 8 = THEN": 1,
        "IF iter 9 = THEN": 2,
        "IF iter 6 = THEN": 1,
    }
    for statement, expected in expected_if_counts.items():
        require_count(normalized, statement, expected, statement)
    require_regex_count(code, r"\bIF\b", 6, "IF statements", flags=re.IGNORECASE)
    require_regex_count(
        code, r"\bENDIF\b", 6, "ENDIF statements", flags=re.IGNORECASE
    )
    require_regex_count(code, r"\bELSE\b", 1, "ELSE statements", flags=re.IGNORECASE)
    require_regex_count(
        code,
        r"^\s*ABORT\s*:\s*;\s*$",
        1,
        "executable ABORT statements",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    bare = without_quoted(code)
    forbidden_flow = re.findall(
        r"\b(BREAK|EXIT|GOTO|RETURN|STOP|REPEAT|UNTIL)\b",
        bare,
        re.IGNORECASE,
    )
    if forbidden_flow:
        raise AssertionError(f"trajectory contains forbidden flow: {forbidden_flow}")
    if not normalized.endswith('END: ; QUIT "LIST" .'):
        raise AssertionError("trajectory does not end with the canonical END/QUIT tail")


def call_and_order_contract(text: str) -> None:
    code = executable_source(text)
    normalized = compact(text)
    expected_calls = {
        "ASM": 2,
        "FLU": 2,
        "SPOGBAL": 2,
        "SPOLEAK": 2,
        "SPOPROJ": 1,
        "SPOCONV": 1,
        "BACKUP": 10,
        "RECOVER": 3,
        "DELETE": 2,
    }
    for name, expected in expected_calls.items():
        actual = assignment_call_count(code, name)
        if actual != expected:
            raise AssertionError(f"trajectory {name} call-site count differs: {actual}")
    if assignment_call_count(code, "SpotRefFS", module=False) != 1:
        raise AssertionError("trajectory SpotRefFS call-site count differs")

    asm = positions(normalized, AXIAL_ASM, 2, "rank-selected axial ASM")
    flu = positions(normalized, AXIAL_FLU, 2, "axial TYPE-K FLU")
    gbal = positions(normalized, AXIAL_GBAL, 2, "axial SPOGBAL")
    leak = positions(normalized, DIRECT_RETURN, 2, "direct SPOLEAK")
    recover_seed = positions(
        normalized,
        "SNAP := RECOVER: SNAP_SEED :: ITEM 1 ;",
        1,
        "seed SNAP recovery",
    )[0]
    recover_track = positions(
        normalized,
        "TRACK := RECOVER: SNAP :: ITEM 3 ;",
        1,
        "seed TRACK recovery",
    )[0]
    radial_gate = positions(
        normalized,
        'IF nsnap 3 = THEN ECHO "LEVEL5-TRAJECTORY-RADIAL-COUNT" nsnap ; '
        'ELSE ECHO "LEVEL5-TRAJECTORY-INVALID-RADIAL-COUNT" nsnap ; '
        "ABORT: ; ENDIF ;",
        1,
        "rank-neutral three-snapshot gate",
    )[0]
    pre0 = positions(
        normalized,
        "PRE_RETURN := BACKUP: SNAP :: LIST 1 ITEM 1 ;",
        1,
        "x0 pre-return checkpoint",
    )[0]
    trace0 = positions(
        normalized,
        "TRACE_ARCH := BACKUP: SNAP :: LIST 10 ITEM 1 ;",
        1,
        "x0 trace archive",
    )[0]
    previous0 = positions(
        normalized,
        "PREV_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ;",
        1,
        "x0 previous-state archive",
    )[0]
    outer_start = positions(
        normalized,
        "WHILE iter max_returns < DO",
        1,
        "outer loop",
    )[0]
    require_order(
        (
            ("recover common SNAP", recover_seed),
            ("recover common radial TRACK", recover_track),
            ("three-snapshot gate", radial_gate),
            ("x0 ASM", asm[0]),
            ("x0 FLU", flu[0]),
            ("x0 SPOGBAL", gbal[0]),
            ("x0 pre-return checkpoint", pre0),
            ("x0 SPOLEAK", leak[0]),
            ("x0 trace item 1", trace0),
            ("x0 independent previous state", previous0),
            ("outer loop", outer_start),
        )
    )

    increment = positions(
        normalized,
        "EVALUATE iter := iter 1 + ;",
        1,
        "outer increment",
    )[0]
    project = positions(
        normalized,
        "SNAP := SPOPROJ: SNAP AXFLUX TRACK_AX :: ;",
        1,
        "loop SPOPROJ",
    )[0]
    radial = positions(
        normalized,
        "SNAP := SpotRefFS SNAP TRACK TRACK_f :: <<keff>> <<solver_eps>> ;",
        1,
        "loop SpotRefFS",
    )[0]
    audit_loop = positions(
        normalized,
        "EVALUATE isnap := 0 ; WHILE isnap 3 < DO",
        1,
        "loop radial audit",
    )[0]
    delete_axial = positions(
        normalized,
        "SYSTEM_AX AXFLUX := DELETE: SYSTEM_AX AXFLUX ;",
        1,
        "old axial deletion",
    )[0]
    pre_update = positions(
        normalized,
        "PRE_RETURN := BACKUP: PRE_RETURN SNAP :: ITEM 1 ;",
        1,
        "loop pre-return checkpoint",
    )[0]
    axial7 = positions(
        normalized,
        "IF iter 7 = THEN AX7_ARCH := AXFLUX ; "
        'ECHO "LEVEL5-TRAJECTORY-X7-AXIAL-SAVED" ; ENDIF ;',
        1,
        "x7 axial archive block",
    )[0]
    pre8 = positions(
        normalized,
        "IF iter 8 = THEN S8PRE_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ; "
        "AX8_ARCH := AXFLUX ; "
        'ECHO "LEVEL5-TRAJECTORY-X8-PRE-RETURN-SAVED" ; ENDIF ;',
        1,
        "x8 pre-return archive block",
    )[0]
    pre9 = positions(
        normalized,
        "IF iter 9 = THEN S9PRE_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ; "
        "SYS9_ARCH := SYSTEM_AX ; AX9_ARCH := AXFLUX ; "
        'ECHO "LEVEL5-TRAJECTORY-X9-PRE-RETURN-SAVED" ; ENDIF ;',
        1,
        "x9 pre-return archive block",
    )[0]
    state6 = positions(
        normalized,
        "IF iter 6 = THEN STATE6_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ; "
        'ECHO "LEVEL5-TRAJECTORY-X6-COMPLETE-SAVED" ; ENDIF ;',
        1,
        "x6 completed-state block",
    )[0]
    conv = positions(
        normalized,
        "SNAP := SPOCONV: SNAP PREV_ARCH :: ;",
        1,
        "loop SPOCONV",
    )[0]
    residual_rho = positions(
        normalized,
        "GREP: SNAP :: GETVAL 'SPOT-R-RHO' 1 >>res_rho<< ;",
        1,
        "Rrho recovery",
    )[0]
    residual_leak = positions(
        normalized,
        "GREP: SNAP :: GETVAL 'SPOT-R-LEAK' 1 >>res_leak<< ;",
        1,
        "Rleak recovery",
    )[0]
    residual_phi = positions(
        normalized,
        "GREP: SNAP :: GETVAL 'SPOT-R-PHI' 1 >>res_phi<< ;",
        1,
        "Rphi recovery",
    )[0]
    residual_record = positions(
        normalized,
        'ECHO "LEVEL5-RESIDUAL" iter res_rho res_leak res_phi ;',
        1,
        "binary64 residual record",
    )[0]
    trace_index = positions(
        normalized,
        "EVALUATE trace_item := iter 1 + ;",
        1,
        "trace index",
    )[0]
    trace_update = positions(
        normalized,
        "TRACE_ARCH := BACKUP: TRACE_ARCH SNAP :: ITEM <<trace_item>> ;",
        1,
        "trace update",
    )[0]
    previous_update = positions(
        normalized,
        "PREV_ARCH := BACKUP: PREV_ARCH SNAP :: ITEM 1 ;",
        1,
        "previous-state replacement",
    )[0]
    state9 = positions(
        normalized,
        "IF iter 9 = THEN STATE9_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ; "
        'ECHO "LEVEL5-TRAJECTORY-X9-COMPLETE-SAVED" ; ENDIF ;',
        1,
        "x9 completed-state block",
    )[0]
    outer_end = normalized.rfind("ENDWHILE ;")
    if outer_end < 0:
        raise AssertionError("outer ENDWHILE is missing")
    require_order(
        (
            ("outer loop", outer_start),
            ("loop increment", increment),
            ("projection", project),
            ("radial fixed-source return", radial),
            ("three-plane audit", audit_loop),
            ("old axial deletion", delete_axial),
            ("loop axial ASM", asm[1]),
            ("loop axial FLU", flu[1]),
            ("loop SPOGBAL", gbal[1]),
            ("loop pre-return checkpoint", pre_update),
            ("x7 axial archive", axial7),
            ("x8 pre-return archive", pre8),
            ("x9 pre-return archive", pre9),
            ("loop direct SPOLEAK", leak[1]),
            ("x6 completed archive", state6),
            ("SPOCONV", conv),
            ("Rrho", residual_rho),
            ("Rleak", residual_leak),
            ("Rphi", residual_phi),
            ("published residual", residual_record),
            ("trace index", trace_index),
            ("trace update", trace_update),
            ("previous-state replacement", previous_update),
            ("x9 completed archive", state9),
            ("outer ENDWHILE", outer_end),
        )
    )


def forbidden_main_contract(text: str) -> None:
    code = executable_source(text)
    bare = without_quoted(code)
    forbidden_words = re.findall(
        r"\b(alpha|omega|relax(?:ation)?|damp(?:ing)?|blend|response[_-]?correction)\b",
        bare,
        re.IGNORECASE,
    )
    if forbidden_words:
        raise AssertionError(f"trajectory contains relaxation/control terms: {forbidden_words}")
    if re.search(r"\bTYPE\s+S\b", code, re.IGNORECASE):
        raise AssertionError("main trajectory deck contains a radial TYPE-S solve")
    require_regex_count(
        code,
        r"\bTYPE\s+K\s+B1\s+SIGS\b",
        2,
        "axial TYPE-K solve sites",
        flags=re.IGNORECASE,
    )
    forbidden_calls = {
        "LIB",
        "SALT",
        "TONE",
        "MCCGT",
        "GEO",
        "SPOT",
        "SPOLIB",
        "SpotSnapBld",
        "SpotLibrary",
    }
    for name in forbidden_calls:
        if re.search(rf"\b{re.escape(name)}\b", bare, re.IGNORECASE):
            raise AssertionError(f"trajectory contains seed-building token {name}")
    for name in SEED_FILES:
        if re.search(rf"\b{re.escape(name)}\s*:=", code, re.IGNORECASE):
            raise AssertionError(f"trajectory writes seed input {name}")
    if re.search(r"\bTRACK_f\s*:=", code, re.IGNORECASE):
        raise AssertionError("trajectory writes the frozen sequential track")


def main_deck_contract(path: Path, *, expected_rank: int) -> None:
    if expected_rank not in (1, 2):
        raise AssertionError(f"unsupported trajectory rank: {expected_rank}")
    text = require_ascii(path, f"rank-{expected_rank} trajectory deck")
    cle_source_grammar_contract(text, f"rank-{expected_rank} trajectory deck")
    code = executable_source(text)
    file_declaration_contract(code)
    if parse_named_block(code, "LINKED_LIST", "main LINKED_LIST") != MAIN_LINKED_LISTS:
        raise AssertionError("main trajectory LINKED_LIST object set differs")
    if parse_modules(code, "main MODULE") != MAIN_MODULES:
        raise AssertionError("main trajectory MODULE set differs")
    if parse_procedures(code, "main PROCEDURE") != {"SpotRefFS"}:
        raise AssertionError("main trajectory PROCEDURE set differs")
    rank_literal_contract(text, expected_rank)
    flow_contract(text)
    call_and_order_contract(text)
    forbidden_main_contract(text)


def rank_pair_contract(
    template: Path, rank1_deck: Path, rank2_deck: Path
) -> None:
    template_text = require_ascii(template, "common trajectory template")
    rank1_text = require_ascii(rank1_deck, "rank-1 trajectory deck")
    rank2_text = require_ascii(rank2_deck, "rank-2 trajectory deck")
    if template_text.count(CONTROL_LITERAL) != 1:
        raise AssertionError("common trajectory template has no unique rank-1 literal")
    if rank1_text != template_text:
        raise AssertionError("rank-1 deck is not byte-identical to the common template")
    expected_rank2 = template_text.replace(
        CONTROL_LITERAL, TREATMENT_LITERAL, 1
    )
    if rank2_text != expected_rank2:
        raise AssertionError("rank-2 deck differs by more than the one rank literal")
    main_deck_contract(rank1_deck, expected_rank=1)
    main_deck_contract(rank2_deck, expected_rank=2)


def procedure_forbidden_contract(text: str, label: str) -> None:
    code = executable_source(text)
    bare = without_quoted(code)
    forbidden = re.findall(
        r"\b(alpha|omega|relax(?:ation)?|damp(?:ing)?|blend|"
        r"response[_-]?correction|SpotSnapBld|SpotLibrary|LIB|SALT|TONE|"
        r"MCCGT|GEO|SPOT|SPOLIB|SPOLEAK|SPOPROJ|SPOCONV)\b",
        bare,
        re.IGNORECASE,
    )
    if forbidden:
        raise AssertionError(f"{label} contains forbidden model/control tokens: {forbidden}")
    if re.search(r"\bSPOD\b", bare, re.IGNORECASE):
        raise AssertionError(f"{label} contains a rank-selected SPOD assembly")
    if re.search(r"\bTYPE\s+K\b", bare, re.IGNORECASE):
        raise AssertionError(f"{label} contains an online radial eigenvalue solve")


def spot_ref_fs_contract(path: Path) -> None:
    text = require_ascii(path, "SpotRefFS procedure")
    cle_source_grammar_contract(text, "SpotRefFS procedure")
    code = executable_source(text)
    normalized = compact(text)
    parameter = positions(
        normalized,
        "PARAMETER SNAP TRACK TRACK_f :: ::: LINKED_LIST SNAP TRACK ; "
        "::: SEQ_BINARY TRACK_f ; ;",
        1,
        "SpotRefFS parameter contract",
    )[0]
    if parameter != 0:
        raise AssertionError("SpotRefFS parameter contract is not first")
    if parse_named_block(code, "LINKED_LIST", "SpotRefFS local LINKED_LIST") != REF_LOCAL_LINKED_LISTS:
        raise AssertionError("SpotRefFS local LINKED_LIST set differs")
    if parse_modules(code, "SpotRefFS MODULE") != REF_MODULES:
        raise AssertionError("SpotRefFS MODULE set differs")
    if parse_procedures(code, "SpotRefFS PROCEDURE") != {"SpotPlaneFS"}:
        raise AssertionError("SpotRefFS transitive PROCEDURE set differs")
    require_count(normalized, "REAL keff flu_eps fs_l2 fs_rbal ;", 1, "SpotRefFS real controls")
    require_count(normalized, ":: >>keff<< >>flu_eps<< ;", 1, "SpotRefFS input controls")
    require_count(
        normalized,
        "GREP: SNAP :: GETVAL 'LISTDIM' 1 >>nsnap<< ;",
        1,
        "SpotRefFS LISTDIM recovery",
    )
    require_count(normalized, "WHILE isnap nsnap < DO", 1, "SpotRefFS snapshot loop")
    require_regex_count(code, r"\bWHILE\b", 1, "SpotRefFS WHILE", flags=re.IGNORECASE)
    require_regex_count(code, r"\bIF\b", 0, "SpotRefFS IF", flags=re.IGNORECASE)
    if assignment_call_count(code, "SpotPlaneFS", module=False) != 1:
        raise AssertionError("SpotRefFS SpotPlaneFS call-site count differs")
    expected_counts = {"RECOVER": 2, "BACKUP": 2, "DELETE": 2}
    for name, expected in expected_counts.items():
        actual = assignment_call_count(code, name)
        if actual != expected:
            raise AssertionError(f"SpotRefFS {name} call-site count differs: {actual}")
    anchors = [
        ("loop start", "WHILE isnap nsnap < DO"),
        ("loop increment", "EVALUATE isnap := isnap 1 + ;"),
        ("microlib recovery", "MICROLIB2 := RECOVER: SNAP :: ITEM <<isnap>> ;"),
        ("old flux recovery", "FLUX := RECOVER: SNAP :: ITEM <<isnap>> ;"),
        ("preserve old flux", "FLUX_OLD := FLUX ;"),
        ("remove temporary FLUX handle", "FLUX := DELETE: FLUX ;"),
        (
            "one fixed-source plane solve",
            "SYSTEM FLUX := SpotPlaneFS SNAP MICROLIB2 TRACK TRACK_f FLUX_OLD :: "
            "<<isnap>> <<keff>> <<flu_eps>> ;",
        ),
        ("save radial system", "SNAP := BACKUP: SNAP SYSTEM :: ITEM <<isnap>> ;"),
        ("save radial flux", "SNAP := BACKUP: SNAP FLUX :: ITEM <<isnap>> ;"),
        (
            "delete plane temporaries",
            "MICROLIB2 SYSTEM FLUX FLUX_OLD := DELETE: "
            "MICROLIB2 SYSTEM FLUX FLUX_OLD ;",
        ),
    ]
    require_order(
        (label, positions(normalized, needle, 1, label)[0])
        for label, needle in anchors
    )
    procedure_forbidden_contract(text, "SpotRefFS")
    if re.search(r"\bTYPE\s+[KS]\b", code, re.IGNORECASE):
        raise AssertionError("SpotRefFS directly contains a transport solve")


def spot_plane_fs_contract(path: Path) -> None:
    text = require_ascii(path, "SpotPlaneFS procedure")
    cle_source_grammar_contract(text, "SpotPlaneFS procedure")
    code = executable_source(text)
    normalized = compact(text)
    parameter = positions(
        normalized,
        "PARAMETER SYSTEM FLUX SNAP MICROLIB2 TRACK TRACK_f FLUX_OLD :: "
        "::: LINKED_LIST SYSTEM FLUX SNAP MICROLIB2 TRACK FLUX_OLD ; "
        "::: SEQ_BINARY TRACK_f ; ;",
        1,
        "SpotPlaneFS parameter contract",
    )[0]
    if parameter != 0:
        raise AssertionError("SpotPlaneFS parameter contract is not first")
    if parse_named_block(code, "LINKED_LIST", "SpotPlaneFS local LINKED_LIST") != PLANE_LOCAL_LINKED_LISTS:
        raise AssertionError("SpotPlaneFS local LINKED_LIST set differs")
    if parse_modules(code, "SpotPlaneFS MODULE") != PLANE_MODULES:
        raise AssertionError("SpotPlaneFS MODULE set differs")
    if parse_procedures(code, "SpotPlaneFS PROCEDURE"):
        raise AssertionError("SpotPlaneFS unexpectedly calls another procedure")
    require_count(normalized, "INTEGER isnap ;", 1, "SpotPlaneFS plane index")
    require_count(normalized, "REAL keff flu_eps ;", 1, "SpotPlaneFS real controls")
    require_count(
        normalized,
        ":: >>isnap<< >>keff<< >>flu_eps<< ;",
        1,
        "SpotPlaneFS input controls",
    )
    source = (
        "MACRO0 FSOURCE := SPOFSRC: MICROLIB2 TRACK FLUX_OLD :: "
        "KEFF <<keff>> ;"
    )
    assembly = (
        "SYSTEM := ASM: MACRO0 TRACK TRACK_f SNAP :: "
        "EDIT 0 ARM LK1D <<isnap>> ;"
    )
    solve = (
        "FLUX := FLU: MACRO0 TRACK TRACK_f SYSTEM FSOURCE :: "
        "EDIT 0 TYPE S EXTE 500 <<flu_eps>> "
        "UNKT <<flu_eps>> THER <<flu_eps>> ;"
    )
    audit = "FLUX := SPOFCHK: FLUX FLUX_OLD TRACK SYSTEM FSOURCE :: ;"
    cleanup = "MACRO0 FSOURCE := DELETE: MACRO0 FSOURCE ;"
    require_order(
        (
            ("frozen fission source", positions(normalized, source, 1, "SPOFSRC")[0]),
            ("radial ARM assembly", positions(normalized, assembly, 1, "radial ASM")[0]),
            ("radial TYPE-S solve", positions(normalized, solve, 1, "TYPE-S FLU")[0]),
            ("fixed-source audit", positions(normalized, audit, 1, "SPOFCHK")[0]),
            ("source cleanup", positions(normalized, cleanup, 1, "source cleanup")[0]),
        )
    )
    expected_calls = {"SPOFSRC": 1, "ASM": 1, "FLU": 1, "SPOFCHK": 1, "DELETE": 1}
    for name, expected in expected_calls.items():
        actual = assignment_call_count(code, name)
        if actual != expected:
            raise AssertionError(f"SpotPlaneFS {name} call-site count differs: {actual}")
    require_regex_count(
        code, r"\bTYPE\s+S\b", 1, "SpotPlaneFS TYPE-S", flags=re.IGNORECASE
    )
    require_regex_count(code, r"\bWHILE\b", 0, "SpotPlaneFS WHILE", flags=re.IGNORECASE)
    require_regex_count(code, r"\bIF\b", 0, "SpotPlaneFS IF", flags=re.IGNORECASE)
    procedure_forbidden_contract(text, "SpotPlaneFS")


def static_contract(args: argparse.Namespace) -> None:
    protocol_contract(args.protocol, args.protocol_lock)
    main_deck_contract(args.deck, expected_rank=1)
    rank_pair_contract(args.deck, args.rank1_deck, args.rank2_deck)
    spot_ref_fs_contract(args.spot_ref_fs)
    spot_plane_fs_contract(args.spot_plane_fs)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="static audit of the frozen rank-1/rank-2 trajectory"
    )
    result.add_argument("--static-only", action="store_true")
    result.add_argument("--protocol", type=Path)
    result.add_argument("--protocol-lock", type=Path)
    result.add_argument("--deck", type=Path)
    result.add_argument("--rank1-deck", type=Path)
    result.add_argument("--rank2-deck", type=Path)
    result.add_argument("--spot-ref-fs", type=Path)
    result.add_argument("--spot-plane-fs", type=Path)
    return result


def main() -> int:
    args = parser().parse_args()
    if not args.static_only:
        raise SystemExit("only --static-only is implemented")
    required = (
        "protocol",
        "protocol_lock",
        "deck",
        "rank1_deck",
        "rank2_deck",
        "spot_ref_fs",
        "spot_plane_fs",
    )
    missing = [name for name in required if getattr(args, name) is None]
    if missing:
        raise SystemExit(f"missing --static-only arguments: {', '.join(missing)}")
    static_contract(args)
    print("SELF-CONSISTENT-RANK-TRAJECTORY-STATIC PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
