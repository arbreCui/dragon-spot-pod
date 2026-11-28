#!/usr/bin/env python3
"""Read-only runtime audit for the frozen rank-1/rank-2 trajectory.

This checker never starts Dragon and never classifies the rank response.  It
accepts only already completed branch directories, proves the frozen static
contract and execution binding, audits the printed runtime evidence, and
emits one deterministic JSON object.  The raw-XSM binary64 reconstruction is
an intentionally separate later gate.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from decimal import Decimal, localcontext
import filecmp
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
from types import SimpleNamespace
from typing import Iterable

import check_self_consistent_rank_trajectory as static_checker
import check_self_consistent_seed as seed_checker
import check_xsm_semantic_identity as xsm_checker


FORMAT = "spot-self-consistent-rank-trajectory-runtime-v1"
BINDING_SHA256 = (
    "236d58eddf3dc668837b7b91c9db62ccd342867032c6380d2cd9c9a6117f0ca4"
)
STATIC_CHECKER_SHA256 = (
    "22cbede88c17598314521963b9a3ab2b12af4f5b13988adeec947dcb156d54b6"
)
SEMANTIC_CHECKER_SHA256 = (
    "1f7d6a965193b0756fac9a05ff5306af9a0ce10f508d2a7a00f4f06ea5067afe"
)
SOLVER_EPS = 5.0e-7
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"

SEED_FILES = (
    "initial_axial_macrolib.xsm",
    "initial_axial_track.xsm",
    "initial_radial_track.bin",
    "initial_snapshots.xsm",
)
SEED_SHA256 = {
    "initial_axial_macrolib.xsm":
        "2e01e806683ce25b5771af055112dc86dcf147245abc5a5c3dceac4d9939373a",
    "initial_axial_track.xsm":
        "101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7",
    "initial_radial_track.bin":
        "f7b27cb4a5d37f903b93e49610e2daa2290d55c164e2ca0e73ccb8d22fe486b8",
    "initial_snapshots.xsm":
        "37656f3269c59db9a5df59ac3686a6da65bc07afa051e2473ffbefadcb2c2b95",
}
OUTPUT_FILES = (
    "trajectory_trace.xsm",
    "state6_complete.xsm",
    "state7_axial.xsm",
    "state8_pre_return.xsm",
    "state8_axial.xsm",
    "state9_pre_return.xsm",
    "state9_system.xsm",
    "state9_axial.xsm",
    "state9_complete.xsm",
)
RANK1_RAW_OUTPUT_SHA256 = {
    "state7_axial.xsm":
        "1c675b4bbd32d30aeae56edbe3a65a46fa9369f0391183e2637716e061657c56",
    "state8_axial.xsm":
        "bc6d0536ba9847b0ebc034df79b6bc9b403d451e573fe28e17d5f155a39e55c4",
    "state9_system.xsm":
        "9f4997157c58722e945b926920214021cfd5d863b36b6ffa7696d82c7c8661d5",
    "state9_axial.xsm":
        "0819ebacd58358ec3d5cac0724757c683f2fe1cfcd863a2a8d44f2bb0532752f",
}
RANK1_SEMANTIC_OUTPUT = {
    "state6_complete.xsm":
        "e3e8699543ed548f0d8033c9ad39aa26ca86e8f1f517e72a900b8721e50993c6",
    "state8_pre_return.xsm":
        "b72ff6ab480dc9ea5969137f736bec3289f5cdc99cef50ce89426fdd6121d46e",
    "state9_pre_return.xsm":
        "28aa8a6cf3a9d9248474a1d3ec35d7b4272d74cc13f848fa8581c2ab685aa6bf",
    "state9_complete.xsm":
        "3bfa20532eca8be16c67fa382d67c950d213bd571cc4d0d5a9f2681d5e341b66",
}
RANK1_SEMANTIC_WORDS = 56_943_607
RANK1_SEMANTIC_NODES = 91_964
RANK1_SEMANTIC_RECORDS = 87_283
RANK1_SEMANTIC_VALUE_BYTES = 218_693_652
RANK1_CONTROL_PATHS = {
    "state6_complete.xsm":
        "validation/artifacts/level5-checkpoint-direct-map/state6_a/"
        "state6_complete.xsm",
    "state7_axial.xsm":
        "validation/artifacts/level5-checkpoint-direct-map/state7_axial.xsm",
    "state8_pre_return.xsm":
        "validation/artifacts/level5-checkpoint-state8/state8_pre_return.xsm",
    "state8_axial.xsm":
        "validation/artifacts/level5-checkpoint-state8/state8_axial.xsm",
    "state9_pre_return.xsm":
        "validation/artifacts/level5-checkpoint-state9/state9_pre_return.xsm",
    "state9_system.xsm":
        "validation/artifacts/level5-rank2-online-response/rank1_a/"
        "state9_system.xsm",
    "state9_axial.xsm":
        "validation/artifacts/level5-checkpoint-state9/state9_axial.xsm",
    "state9_complete.xsm":
        "validation/artifacts/level5-checkpoint-state9/compare_a/"
        "state9_complete.xsm",
}
PUBLICATION_LOG_PATHS = {
    "formal": "validation/artifacts/level5/level5.log",
    "state7_probe":
        "validation/artifacts/level5-checkpoint-direct-map/direct_map_probe.log",
    "state7_compare":
        "validation/artifacts/level5-checkpoint-direct-map/compare_a.log",
    "state8_probe":
        "validation/artifacts/level5-checkpoint-state8/state8_probe.log",
    "state8_compare":
        "validation/artifacts/level5-checkpoint-state8/compare_a.log",
    "state9_probe":
        "validation/artifacts/level5-checkpoint-state9/state9_probe.log",
    "state9_compare":
        "validation/artifacts/level5-checkpoint-state9/compare_a.log",
}

EXPECTED_MODULE_COUNTS = Counter({
    "ASM": 37,
    "FLU": 37,
    "SPOGBAL": 10,
    "SPOPROJ": 9,
    "SPOFSRC": 27,
    "SPOFCHK": 27,
    "SPOLEAK": 10,
    "SPOCONV": 9,
    "RECOVER": 83,
    "GREP": 259,
    # The revision-4 diagnostic publication adds one explicit BACKUP at x8
    # and two direct object assignments (EQU) at x7/x8.  All physical calls
    # and their counts are unchanged.
    "BACKUP": 88,
    "EQU": 31,
})
SCIENCE_MODULES = {
    "ASM", "FLU", "SPOGBAL", "SPOPROJ", "SPOFSRC", "SPOFCHK",
    "SPOLEAK", "SPOCONV",
}

OUTER_RE = re.compile(
    rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
    rf"MAXOUT=\s*(\d+) KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) "
    rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) "
    rf"EUNK-VALID=(\d+)\s*$",
    re.MULTILINE,
)
INNER_RE = re.compile(
    rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
    rf"MAXINR=\s*(\d+) EINR=\s*({NUMBER}) EPSINR=\s*({NUMBER}) "
    rf"IGDEB=\s*(\d+) STATE=(\d+) NGRP=\s*(\d+)\s*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Terminal:
    role: str
    outer_iterations: int
    inner_iterations: int
    keff: float
    eext: float
    eunk: float
    einr: float


@dataclass(frozen=True)
class StateRecord:
    state: int
    keff: float
    global_balance: float
    group_balance: float
    phi_min: float
    negative_mass: float
    nonpositive: int
    direct_error: float


@dataclass(frozen=True)
class BranchAudit:
    rank: int
    normalized_log_sha256: str
    outputs: tuple[tuple[str, str], ...]
    states: tuple[StateRecord, ...]
    residuals: tuple[tuple[int, float, float, float], ...]
    axial_outer_iterations: tuple[int, ...]
    axial_inner_iterations: tuple[int, ...]
    semantic_controls: tuple[tuple[str, dict[str, object]], ...]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def require_file(path: Path, label: str, *, allow_empty: bool = False) -> None:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"{label} is not a regular file: {path}")
    if not allow_empty and path.stat().st_size == 0:
        raise AssertionError(f"{label} is empty: {path}")


def require_directory(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory: {path}")


def require_ascii(path: Path, label: str, *, allow_empty: bool = False) -> str:
    require_file(path, label, allow_empty=allow_empty)
    raw = path.read_bytes()
    if b"\r" in raw or (raw and not raw.endswith(b"\n")):
        raise AssertionError(f"{label} has noncanonical line endings")
    try:
        return raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"{label} is not ASCII") from exc


def as_float(token: str, label: str) -> float:
    if not re.fullmatch(NUMBER, token):
        raise AssertionError(f"{label} is not numeric: {token!r}")
    value = float(token.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label} is not finite")
    return value


def f32(value: float) -> float:
    return struct.unpack(">f", struct.pack(">f", value))[0]


def echo_real(value: float) -> float:
    return float(f"{f32(value):.6e}")


def printed_close(precise: float, printed: float, digits: int = 5) -> bool:
    """Test whether ``precise`` lies in ``printed``'s rounding interval.

    ``digits`` is the number of digits after the decimal point in a scaled
    Fortran E edit descriptor.  The admissible cell is bounded by the
    midpoints to adjacent displayed decimals.  This matters at decade
    boundaries, where the two spacings differ.
    """

    precise_decimal = Decimal(str(precise))
    printed_decimal = Decimal(str(printed))
    if printed_decimal.is_zero():
        return precise_decimal.is_zero()
    with localcontext() as context:
        context.prec = digits + 1
        displayed = +printed_decimal
        if displayed != printed_decimal:
            raise AssertionError("displayed operand exceeds declared precision")
        previous_display = displayed.next_minus(context)
        next_display = displayed.next_plus(context)
    if precise_decimal == printed_decimal:
        return True
    lower = (previous_display + displayed) / Decimal(2)
    upper = (displayed + next_display) / Decimal(2)
    return lower <= precise_decimal <= upper


def e15_display_matches(precise: float, token: str) -> bool:
    """Require the canonical 15-decimal E display of a finite binary64.

    CLE-2000 prints the DOUBLE values used by the trajectory ECHO records
    with one leading digit and fifteen digits after the decimal point.  The
    token is therefore a decimal display, not a lossless binary64 transport.
    Compare the original token with the declared display projection before
    any decimal-to-binary conversion can erase that distinction.
    """

    if not math.isfinite(precise) or re.fullmatch(NUMBER, token) is None:
        return False
    return token == f"{precise:.15E}"


def no_symlink_components(root: Path, relative: PurePosixPath) -> None:
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise AssertionError(f"path traverses a symlink: {relative}")


def parse_sha_manifest(path: Path, label: str) -> list[tuple[str, str]]:
    text = require_ascii(path, label)
    parsed: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.+/-]+)", line)
        if match is None:
            raise AssertionError(f"{label} has noncanonical GNU-SHA grammar")
        digest, name = match.groups()
        relative = PurePosixPath(name)
        if (
            relative.is_absolute() or not relative.parts
            or any(part in ("", ".", "..") for part in relative.parts)
            or name in seen
        ):
            raise AssertionError(f"{label} has invalid/duplicate path: {name}")
        seen.add(name)
        parsed.append((digest, name))
    if not parsed:
        raise AssertionError(f"{label} is empty")
    return parsed


def verify_binding(path: Path, root: Path) -> dict[str, Path]:
    require_directory(root, "execution-binding root")
    if sha256(path) != BINDING_SHA256:
        raise AssertionError("execution-binding SHA-256 differs")
    parsed = parse_sha_manifest(path, "execution binding")
    if len(parsed) != 65:
        raise AssertionError(f"execution binding has {len(parsed)} entries, expected 65")
    result: dict[str, Path] = {}
    for digest, name in parsed:
        relative = PurePosixPath(name)
        no_symlink_components(root, relative)
        target = root.joinpath(*relative.parts)
        require_file(target, f"bound input {name}")
        if target.stat().st_nlink != 1:
            raise AssertionError(f"bound input is hard-linked: {name}")
        if sha256(target) != digest:
            raise AssertionError(f"execution-binding hash differs for {name}")
        result[name] = target
    return result


def verify_input_manifest(
    manifest: Path,
    lock: Path,
    required: Iterable[Path],
) -> None:
    parsed = parse_sha_manifest(manifest, "trajectory input manifest")
    names = [name for _, name in parsed]
    if names != sorted(names):
        raise AssertionError("trajectory input manifest is not path-sorted")
    base = manifest.parent
    for digest, name in parsed:
        relative = PurePosixPath(name)
        no_symlink_components(base, relative)
        target = base.joinpath(*relative.parts)
        require_file(target, f"manifest input {name}")
        if target.stat().st_nlink != 1:
            raise AssertionError(f"manifest input is hard-linked: {name}")
        if sha256(target) != digest:
            raise AssertionError(f"input-manifest hash differs for {name}")

    inputs = base / "inputs"
    require_directory(inputs, "trajectory inputs tree")
    inventory: list[str] = []
    for candidate in inputs.rglob("*"):
        if candidate.is_symlink():
            raise AssertionError(f"trajectory inputs contain a symlink: {candidate}")
        if candidate.is_dir():
            continue
        require_file(candidate, f"trajectory input {candidate}")
        inventory.append(candidate.relative_to(base).as_posix())
    if names != sorted(inventory):
        raise AssertionError("input manifest does not exactly cover inputs/")

    expected_lock = f"{sha256(manifest)}  input_manifest.sha256\n"
    if require_ascii(lock, "trajectory input-manifest lock") != expected_lock:
        raise AssertionError("input-manifest lock grammar or digest differs")

    by_basename: dict[str, list[str]] = {}
    for digest, name in parsed:
        by_basename.setdefault(PurePosixPath(name).name, []).append(digest)
    for path in required:
        matches = by_basename.get(path.name, [])
        expected = sha256(path)
        if matches != [expected]:
            raise AssertionError(
                f"input manifest does not bind one exact {path.name}: {matches}"
            )


def invoke_static_checker(args: argparse.Namespace) -> None:
    actual = sha256(Path(static_checker.__file__))
    if actual != STATIC_CHECKER_SHA256:
        raise AssertionError(f"static checker hash differs: {actual}")
    static_checker.static_contract(SimpleNamespace(
        protocol=args.protocol,
        protocol_lock=args.protocol_lock,
        deck=args.deck,
        rank1_deck=args.rank1_deck,
        rank2_deck=args.rank2_deck,
        spot_ref_fs=args.spot_ref_fs,
        spot_plane_fs=args.spot_plane_fs,
    ))


def semantic_identity_control(
    generated: Path,
    accepted: Path,
    label: str,
    expected: dict[str, object | None],
) -> dict[str, object]:
    actual_source = sha256(Path(xsm_checker.__file__))
    if actual_source != SEMANTIC_CHECKER_SHA256:
        raise AssertionError(f"semantic XSM checker hash differs: {actual_source}")
    try:
        accepted_reader = xsm_checker.XsmReader(accepted, "accepted")
        generated_reader = xsm_checker.XsmReader(generated, "generated")
        accepted_reader.parse()
        generated_reader.parse()
    except xsm_checker.XsmError as exc:
        raise AssertionError(f"{label} has invalid XSM input: {exc}") from exc
    result = xsm_checker.evaluate(
        accepted_reader,
        generated_reader,
        require_clean_packed=True,
        expected=expected,
    )
    if not result["ok"]:
        raise AssertionError(f"rank1 accepted semantic control differs: {label}")
    return result


def exact_one(records: list[tuple[str, int]], label: str) -> int:
    matches = [position for payload, position in records if payload == label]
    if len(matches) != 1:
        raise AssertionError(f"expected one runtime {label}: {matches}")
    return matches[0]


def indexed_record_tokens(
    records: list[tuple[str, int]], label: str, count: int
) -> list[tuple[int, tuple[str, ...], int]]:
    pattern = re.compile(
        rf"{re.escape(label)}\s+(\d+)" + rf"\s+({NUMBER})" * count
    )
    result: list[tuple[int, tuple[str, ...], int]] = []
    for payload, position in records:
        match = pattern.fullmatch(payload)
        if match:
            result.append((
                int(match.group(1)),
                tuple(match.groups()[1:]),
                position,
            ))
    return result


def indexed_records(
    records: list[tuple[str, int]], label: str, count: int
) -> list[tuple[int, tuple[float, ...], int]]:
    return [
        (
            state,
            tuple(as_float(value, label) for value in values),
            position,
        )
        for state, values, position in indexed_record_tokens(
            records, label, count
        )
    ]


def indexed_markers(
    records: list[tuple[str, int]], label: str
) -> list[tuple[int, int]]:
    pattern = re.compile(rf"{re.escape(label)}\s+(\d+)")
    return [
        (int(match.group(1)), position)
        for payload, position in records
        if (match := pattern.fullmatch(payload))
    ]


def expected_science_trace() -> list[str]:
    result = ["ASM", "FLU", "SPOGBAL", "SPOLEAK"]
    for _ in range(1, 10):
        result.append("SPOPROJ")
        result.extend(["SPOFSRC", "ASM", "FLU", "SPOFCHK"] * 3)
        result.extend(["ASM", "FLU", "SPOGBAL", "SPOLEAK", "SPOCONV"])
    return result


def expected_module_trace() -> list[str]:
    """Expand the revision-4 deck and its two procedures into call order."""

    result = ["RECOVER", "RECOVER", "GREP"]
    result.extend(
        ["ASM", "FLU", "SPOGBAL", *(["GREP"] * 6),
         "BACKUP", "SPOLEAK", "BACKUP", "BACKUP"]
    )
    for state in range(1, 10):
        result.extend(["SPOPROJ", "GREP"])
        for _ in range(3):
            result.extend([
                "RECOVER", "RECOVER", "EQU", "SPOFSRC", "ASM", "FLU",
                "SPOFCHK", "GREP", "GREP", "BACKUP", "BACKUP",
            ])
        for _ in range(3):
            result.extend(["RECOVER", *(["GREP"] * 4)])
        result.extend(
            ["ASM", "FLU", "SPOGBAL", *(["GREP"] * 6), "BACKUP"]
        )
        if state == 7:
            result.append("EQU")
        elif state == 8:
            result.extend(["BACKUP", "EQU"])
        elif state == 9:
            result.extend(["BACKUP", "EQU", "EQU"])
        result.append("SPOLEAK")
        if state == 6:
            result.append("BACKUP")
        result.extend(["SPOCONV", *(["GREP"] * 3), "BACKUP", "BACKUP"])
        if state == 9:
            result.append("BACKUP")
    return result


def module_trace(text: str) -> list[tuple[str, int]]:
    return [
        (match.group(1).upper(), match.start())
        for match in re.finditer(
            r"^->@BEGIN MODULE :\s*([A-Za-z0-9]+):[ \t]*$",
            text,
            re.MULTILINE,
        )
    ]


def parse_terminals(text: str) -> tuple[Terminal, ...]:
    begins = list(re.finditer(r"^->@BEGIN MODULE :\s*FLU:[ \t]*$", text, re.M))
    ends = list(re.finditer(r"^->@END MODULE\s+:\s*FLU:[ \t]*$", text, re.M))
    if len(begins) != 37 or len(ends) != 37:
        raise AssertionError("trajectory lacks 37 complete FLU module scopes")
    roles = ["axial-x0"]
    for state in range(1, 10):
        roles.extend([f"radial-x{state}-p{plane}" for plane in range(1, 4)])
        roles.append(f"axial-x{state}")
    result: list[Terminal] = []
    expected_eps = f32(SOLVER_EPS)
    for index, (begin, end, role) in enumerate(zip(begins, ends, roles), 1):
        if begin.start() >= end.start() or (index > 1 and ends[index - 2].start() >= begin.start()):
            raise AssertionError(f"FLU scope {index} overlaps or is reversed")
        scope = text[begin.start():end.end()]
        outer = list(OUTER_RE.finditer(scope))
        inner = list(INNER_RE.finditer(scope))
        if len(outer) != 1 or len(inner) != 1 or outer[0].start() >= inner[0].start():
            raise AssertionError(f"{role} lacks one ordered terminal pair")
        out = outer[0].groups()
        inn = inner[0].groups()
        outer_it, maxout = int(out[0]), int(out[1])
        keff = as_float(out[2], f"{role} KEFF")
        eext, epsout = as_float(out[3], role), as_float(out[4], role)
        eunk, epsunk = as_float(out[5], role), as_float(out[6], role)
        inner_it, maxinr = int(inn[0]), int(inn[1])
        einr, epsinr = as_float(inn[2], role), as_float(inn[3], role)
        if (
            not 1 <= outer_it < 500 or maxout != 500
            or not 1 <= inner_it < 740 or maxinr != 740
            or keff <= 0.0 or int(out[7]) != 1
            or int(inn[4]) != 371 or int(inn[5]) != 1 or int(inn[6]) != 370
            or any(f32(value) != expected_eps for value in (epsout, epsunk, epsinr))
            or not (0.0 <= eext < epsout)
            or not (0.0 <= eunk < epsunk)
            or not (0.0 <= einr < epsinr)
            or (role.startswith("radial") and keff != 1.0)
        ):
            raise AssertionError(f"{role} failed a strict terminal gate")
        if "FLU2DR-DIAG" in scope or "CONVERGENCE NOT REACHED" in scope:
            raise AssertionError(f"{role} contains a solver failure diagnostic")
        result.append(Terminal(role, outer_it, inner_it, keff, eext, eunk, einr))
    return tuple(result)


def parse_states(
    text: str,
    records: list[tuple[str, int]],
    terminals: tuple[Terminal, ...],
) -> tuple[StateRecord, ...]:
    balance = indexed_records(records, "LEVEL5-TRAJECTORY-AXIAL-BALANCE", 3)
    positivity = indexed_records(records, "LEVEL5-TRAJECTORY-AXIAL-POSITIVITY", 3)
    direct = indexed_records(records, "LEVEL5-TRAJECTORY-DIRECT-RETURN", 1)
    states = indexed_records(records, "LEVEL5-STATE", 4)
    endings = indexed_records(records, "LEVEL5-TRAJECTORY-STATE-END", 7)
    expected = list(range(10))
    for label, values in (
        ("balance", balance), ("positivity", positivity), ("direct", direct),
        ("state", states), ("state-end", endings),
    ):
        if [item[0] for item in values] != expected:
            raise AssertionError(f"trajectory {label} sequence differs")

    axial = [terminals[0], *(terminals[4 * state] for state in range(1, 10))]
    module_balance = [
        tuple(as_float(value, "SPOGBAL balance") for value in match)
        for match in re.findall(
            rf"^SPOGBAL GLOBAL/MAX-GROUP\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    module_positivity = [
        (as_float(minimum, "SPOGBAL minimum"), int(nonpositive))
        for minimum, nonpositive in re.findall(
            rf"^SPOGBAL PHI MIN/MAX/WORST-RATIO "
            rf"NONPOS/WORST-G/WORST-R\s+({NUMBER})\s+{NUMBER}\s+"
            rf"{NUMBER}\s+(\d+)\s+\d+\s+\d+\s*$",
            text,
            re.MULTILINE,
        )
    ]
    module_negative_mass = [
        as_float(value, "SPOGBAL negative mass")
        for value in re.findall(
            rf"^SPOGBAL PHI NEG-MASS/WORST-GROUP-MASS/WORST-GROUP-NEG\s+"
            rf"({NUMBER})\s+{NUMBER}\s+{NUMBER}\s*$",
            text,
            re.MULTILINE,
        )
    ]
    if not (
        len(module_balance) == len(module_positivity)
        == len(module_negative_mass) == 10
    ):
        raise AssertionError("SPOGBAL balance/positivity primitive census differs")
    result: list[StateRecord] = []
    for state in expected:
        k, gbal, gmax = balance[state][1]
        pmin, nmas, non_raw = positivity[state][1]
        leak = direct[state][1][0]
        nonpositive = int(non_raw)
        if non_raw != float(nonpositive):
            raise AssertionError(f"state {state} nonpositive count is not integral")
        values = (k, gbal, gmax, pmin, nmas, leak)
        if (
            any(not math.isfinite(value) for value in values)
            or k <= 0.0 or gbal < 0.0 or gmax < 0.0
            or pmin <= 0.0 or nmas != 0.0 or nonpositive != 0 or leak < 0.0
        ):
            raise AssertionError(f"invalid axial/direct state {state}: {values}")
        if k != echo_real(axial[state].keff):
            raise AssertionError(f"state {state} terminal/ECHO eigenvalue differs")
        if states[state][1] != (k, gbal, gmax, leak):
            raise AssertionError(f"LEVEL5-STATE {state} disagrees with primitives")
        if endings[state][1] != (k, gbal, gmax, pmin, nmas, non_raw, leak):
            raise AssertionError(f"state-end {state} disagrees with primitives")
        raw_gbal, raw_gmax = module_balance[state]
        raw_pmin, raw_nonpositive = module_positivity[state]
        if (
            not printed_close(gbal, raw_gbal)
            or not printed_close(gmax, raw_gmax)
            or not printed_close(pmin, raw_pmin)
            or not printed_close(nmas, module_negative_mass[state])
            or nonpositive != raw_nonpositive
        ):
            raise AssertionError(f"SPOGBAL/ECHO mismatch at x{state}")
        result.append(StateRecord(
            state, k, gbal, gmax, pmin, nmas, nonpositive, leak
        ))
    return tuple(result)


def parse_rank_and_removal(text: str, rank: int) -> None:
    actual = [
        tuple(int(value) for value in match)
        for match in re.findall(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    ]
    if actual != [(rank, rank, 3)] * 10:
        raise AssertionError(f"actual modal-rank sequence differs for rank {rank}")
    removal = [
        (as_float(value, "effective removal"), int(snap), int(group), int(mix))
        for value, snap, group, mix in re.findall(
            rf"SPOASM: min effective removal=\s*({NUMBER})\s+"
            r"at snapshot/group/mixture=\s*(\d+)\s+(\d+)\s+(\d+)",
            text,
        )
    ]
    if len(removal) != 10 or any(
        value <= 0.0 or not 1 <= snap <= 3 or not 1 <= group <= 370
        or not 1 <= mix <= 24
        for value, snap, group, mix in removal
    ):
        raise AssertionError(f"invalid effective-removal audit: {removal}")


def parse_radial(
    text: str,
    records: list[tuple[str, int]],
    states: tuple[StateRecord, ...],
) -> None:
    planes = indexed_records(records, "LEVEL5-TRAJECTORY-RADIAL-PLANE", 5)
    expected_keys = [(state, plane) for state in range(1, 10) for plane in range(1, 4)]
    keys: list[tuple[int, int]] = []
    for state, values, _ in planes:
        plane_raw, l2, rbal, minimum, qsum = values
        plane = int(plane_raw)
        if plane_raw != float(plane):
            raise AssertionError("radial plane index is not integral")
        keys.append((state, plane))
        if l2 < 0.0 or rbal < 0.0 or minimum <= 0.0 or qsum <= 0.0:
            raise AssertionError(f"invalid radial result at x{state}/p{plane}")
    if keys != expected_keys:
        raise AssertionError(f"radial plane sequence differs: {keys}")

    refresh = [
        (int(plane), as_float(l2, "refresh L2"), as_float(rbal, "refresh RBAL"))
        for plane, l2, rbal in re.findall(
            rf"SPOT-REFRESH-FS-RESULT\s+(\d+)\s+({NUMBER})\s+({NUMBER})",
            text,
        )
    ]
    checks = [
        tuple(as_float(value, "SPOFCHK") for value in match)
        for match in re.findall(
            rf"^SPOFCHK L2/MAX/RBAL/MIN/QSUM\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    sources = [
        tuple(as_float(value, "SPOFSRC") for value in match)
        for match in re.findall(
            rf"^SPOFSRC KEFF/QSUM/QMIN/QMAX\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    if len(refresh) != 27 or [item[0] for item in refresh] != [1, 2, 3] * 9:
        raise AssertionError("SPOT-REFRESH fixed-source sequence differs")
    if len(checks) != 27 or len(sources) != 27:
        raise AssertionError("SPOFCHK/SPOFSRC audit census differs")
    for offset, ((state, values, _), refreshed, checked, source) in enumerate(
        zip(planes, refresh, checks, sources)
    ):
        _, l2, rbal, minimum, qsum = values
        check_l2, check_max, check_rbal, check_min, check_qsum = checked
        source_k, source_qsum, source_min, source_max = source
        if (
            min(check_l2, check_max, check_rbal) < 0.0
            or check_min <= 0.0 or check_qsum <= 0.0
            or source_k <= 0.0 or source_qsum <= 0.0
            or source_min > source_max
            or not printed_close(l2, check_l2)
            or not printed_close(rbal, check_rbal)
            or not printed_close(minimum, check_min)
            or not printed_close(qsum, check_qsum)
            or refreshed[0] != offset % 3 + 1
            or not printed_close(l2, refreshed[1], 6)
            or not printed_close(rbal, refreshed[2], 6)
            or not printed_close(source_qsum, check_qsum)
            or not printed_close(states[state - 1].keff, source_k)
        ):
            raise AssertionError(f"radial/source corroboration failed at x{state}")


def parse_direct_and_residuals(
    text: str,
    records: list[tuple[str, int]],
    states: tuple[StateRecord, ...],
) -> tuple[tuple[int, float, float, float], ...]:
    direct = [
        tuple(as_float(value, "SPOLEAK direct") for value in match)
        for match in re.findall(
            rf"^SPOLEAK DIRECT ERROR/MIN/MAX\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    stored_k = [
        as_float(value, "SPOLEAK ITER K")
        for value in re.findall(rf"^SPOLEAK ITER K\s+({NUMBER})\s*$", text, re.M)
    ]
    if len(direct) != 10 or len(stored_k) != 10:
        raise AssertionError("SPOLEAK primitive census differs")
    for state, (error, minimum, maximum), k in zip(states, direct, stored_k):
        if error < 0.0 or minimum > maximum or k <= 0.0:
            raise AssertionError(f"invalid SPOLEAK primitive at x{state.state}")
        if (
            not printed_close(error, state.direct_error, 6)
            or echo_real(k) != state.keff
        ):
            raise AssertionError(f"SPOLEAK/ECHO mismatch at x{state.state}")

    outer_tokens = indexed_record_tokens(
        records, "LEVEL5-TRAJECTORY-RESIDUAL", 3
    )
    public_tokens = indexed_record_tokens(records, "LEVEL5-RESIDUAL", 3)
    outer = indexed_records(records, "LEVEL5-TRAJECTORY-RESIDUAL", 3)
    public = indexed_records(records, "LEVEL5-RESIDUAL", 3)
    if (
        [item[0] for item in outer] != list(range(1, 10))
        or [(state, values) for state, values, _ in outer]
        != [(state, values) for state, values, _ in public]
        or [(state, values) for state, values, _ in outer_tokens]
        != [(state, values) for state, values, _ in public_tokens]
    ):
        raise AssertionError("trajectory/public residual sequence differs")
    module = [
        tuple(as_float(value, "SPOCONV residual") for value in match)
        for match in re.findall(
            rf"^SPOCONV RRHO/RLEAK/RPHI\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    primitives = [
        tuple(as_float(value, "SPOCONV primitive") for value in match)
        for match in re.findall(
            rf"^SPOCONV PHI DOT/NC2/NP2/RES2/SCALE\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    if len(module) != 9 or len(primitives) != 9:
        raise AssertionError("SPOCONV residual/primitive census differs")
    result: list[tuple[int, float, float, float]] = []
    for (
        (state, values, _),
        (_, display_tokens, _),
        summary,
        primitive,
    ) in zip(outer, outer_tokens, module, primitives):
        if any(value < 0.0 for value in values) or any(value < 0.0 for value in summary):
            raise AssertionError(f"negative residual at x{state}")
        # SPOCONV prints this summary with E13.5 while the ECHO retains the
        # binary64 values; corroborate at that declared display precision.
        if any(
            not printed_close(value, printed)
            for value, printed in zip(values, summary)
        ):
            raise AssertionError(f"ECHO/SPOCONV residual mismatch at x{state}")
        dot, nc2, np2, res2, scale = primitive
        if dot <= 0.0 or nc2 <= 0.0 or np2 <= 0.0 or res2 < 0.0:
            raise AssertionError(f"invalid SPOCONV flux primitive at x{state}")
        expected_scale = dot / np2
        if abs(scale - expected_scale) > math.ulp(expected_scale):
            raise AssertionError(f"SPOCONV scale identity failed at x{state}")
        expected_phi = math.sqrt(res2 / nc2)
        if not e15_display_matches(expected_phi, display_tokens[2]):
            raise AssertionError(
                f"SPOCONV Rphi decimal-display corroboration failed at x{state}"
            )
        result.append((state, *values))
    return tuple(result)


def audit_log(path: Path, rank: int, label: str) -> BranchAudit:
    text = require_ascii(path, f"{label} log")
    lowered = text.lower()
    forbidden = (
        "xabort", "kernel error", "convergence not reached", "flu2dr-diag",
        "spoproj: invalid projected flux",
    )
    if any(token in lowered for token in forbidden):
        raise AssertionError(f"{label} log contains a failure diagnostic")
    normal_ends = list(seed_checker.NORMAL_END_RE.finditer(text))
    cpu_records = list(seed_checker.CPU_RE.finditer(text))
    if len(normal_ends) != 1:
        raise AssertionError(f"{label} lacks one normal Dragon termination")
    if (
        len(cpu_records) != 1
        or cpu_records[0].start() >= normal_ends[0].start()
        or text[cpu_records[0].end():normal_ends[0].start()].strip()
    ):
        raise AssertionError(f"{label} has a noncanonical CPU/normal-end epilogue")

    modules = seed_checker.module_census(text)
    if Counter(modules) != EXPECTED_MODULE_COUNTS:
        raise AssertionError(
            f"{label} module census differs: {Counter(modules)}"
        )
    seed_checker.telemetry_census(text, modules, label)
    if modules != expected_module_trace():
        raise AssertionError(f"{label} complete module order differs")
    science = [name for name in modules if name in SCIENCE_MODULES]
    if science != expected_science_trace():
        raise AssertionError(f"{label} scientific module order differs")

    records = seed_checker.runtime_records(text)
    invalid_radial_label = "LEVEL5-TRAJECTORY-INVALID-RADIAL-COUNT"
    if any(
        payload == invalid_radial_label
        or payload.startswith(f"{invalid_radial_label} ")
        for payload, _ in records
    ):
        raise AssertionError(
            f"{label} log contains an executed invalid-radial-count record"
        )
    exact_one(records, "LEVEL5-TRAJECTORY-BEGIN")
    exact_one(records, "LEVEL5-TRAJECTORY-X6-COMPLETE-SAVED")
    exact_one(records, "LEVEL5-TRAJECTORY-X7-AXIAL-SAVED")
    exact_one(records, "LEVEL5-TRAJECTORY-X8-PRE-RETURN-SAVED")
    exact_one(records, "LEVEL5-TRAJECTORY-X9-PRE-RETURN-SAVED")
    exact_one(records, "LEVEL5-TRAJECTORY-X9-COMPLETE-SAVED")
    complete = indexed_markers(records, "LEVEL5-TRAJECTORY-WINDOW-COMPLETE")
    if len(complete) != 1 or complete[0][0] != 9:
        raise AssertionError("trajectory completion marker differs")
    control_pattern = re.compile(
        rf"LEVEL5-TRAJECTORY-SOLVER-EPS-OUT/UNK/THER\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    control_values = [
        tuple(as_float(value, "trajectory solver control") for value in match.groups())
        for payload, _ in records
        if (match := control_pattern.fullmatch(payload))
    ]
    if control_values != [(SOLVER_EPS,) * 3]:
        raise AssertionError("trajectory solver control differs")
    selected = indexed_markers(records, "LEVEL5-TRAJECTORY-SELECTED-RANK")
    window = indexed_records(records, "LEVEL5-TRAJECTORY-FIXED-WINDOW", 1)
    radial_count = indexed_markers(records, "LEVEL5-TRAJECTORY-RADIAL-COUNT")
    if [item[0] for item in selected] != [rank] or [item[0] for item in radial_count] != [3]:
        raise AssertionError(f"{label} selected rank/snapshot count differs")
    if len(window) != 1 or window[0][0] != 0 or window[0][1] != (9.0,):
        raise AssertionError("fixed trajectory window is not 0 through 9")

    begins = indexed_markers(records, "LEVEL5-TRAJECTORY-STATE-BEGIN")
    ends = indexed_records(records, "LEVEL5-TRAJECTORY-STATE-END", 7)
    axial_begins = indexed_markers(records, "LEVEL5-TRAJECTORY-AXIAL-FLU-BEGIN")
    axial_ends = indexed_markers(records, "LEVEL5-TRAJECTORY-AXIAL-FLU-END")
    radial_begins = indexed_markers(records, "LEVEL5-TRAJECTORY-RADIAL-BEGIN")
    radial_ends = indexed_markers(records, "LEVEL5-TRAJECTORY-RADIAL-END")
    if [value for value, _ in begins] != list(range(10)):
        raise AssertionError("state-begin sequence differs")
    if [value for value, _, _ in ends] != list(range(10)):
        raise AssertionError("state-end sequence differs")
    if [value for value, _ in axial_begins] != list(range(10)) or [value for value, _ in axial_ends] != list(range(10)):
        raise AssertionError("axial marker sequence differs")
    if [value for value, _ in radial_begins] != list(range(1, 10)) or [value for value, _ in radial_ends] != list(range(1, 10)):
        raise AssertionError("radial marker sequence differs")
    for state in range(10):
        if not begins[state][1] < axial_begins[state][1] < axial_ends[state][1] < ends[state][2]:
            raise AssertionError(f"x{state} axial/state marker order differs")
        if state and not begins[state][1] < radial_begins[state - 1][1] < radial_ends[state - 1][1] < axial_begins[state][1]:
            raise AssertionError(f"x{state} radial/axial marker order differs")
    if not complete[0][1] > ends[-1][2]:
        raise AssertionError("trajectory completion marker precedes x9 completion")
    if complete[0][1] >= cpu_records[0].start():
        raise AssertionError("trajectory completion marker is after the CPU epilogue")

    terminals = parse_terminals(text)
    states = parse_states(text, records, terminals)
    parse_rank_and_removal(text, rank)
    parse_radial(text, records, states)
    residuals = parse_direct_and_residuals(text, records, states)

    # Bind each state's filtered scientific calls to its explicit marker scope.
    trace = module_trace(text)
    for state in range(10):
        scoped = [
            name for name, position in trace
            if begins[state][1] < position < ends[state][2] and name in SCIENCE_MODULES
        ]
        expected = ["ASM", "FLU", "SPOGBAL", "SPOLEAK"] if state == 0 else [
            "SPOPROJ", *(["SPOFSRC", "ASM", "FLU", "SPOFCHK"] * 3),
            "ASM", "FLU", "SPOGBAL", "SPOLEAK", "SPOCONV",
        ]
        if scoped != expected:
            raise AssertionError(f"x{state} scientific module scope differs")

    normalized = seed_checker.normalize_log(text)
    axial = [terminal for terminal in terminals if terminal.role.startswith("axial")]
    return BranchAudit(
        rank=rank,
        normalized_log_sha256=text_sha256(normalized),
        outputs=(),
        states=states,
        residuals=residuals,
        axial_outer_iterations=tuple(item.outer_iterations for item in axial),
        axial_inner_iterations=tuple(item.inner_iterations for item in axial),
        semantic_controls=(),
    )


def seed_lock_text() -> str:
    return "".join(f"{SEED_SHA256[name]}  {name}\n" for name in SEED_FILES)


def branch_paths(root: Path, label: str) -> dict[str, Path]:
    require_directory(root, label)
    names = (
        "run.status", "run.err", "run.log", "seed_before.sha256",
        "seed_after.sha256", *SEED_FILES, *OUTPUT_FILES,
    )
    result = {name: root / name for name in names}
    for name, path in result.items():
        require_file(path, f"{label} {name}", allow_empty=name == "run.err")
        if path.stat().st_nlink != 1:
            raise AssertionError(f"{label} {name} is hard-linked")
    if result["run.status"].read_bytes() != b"0\n":
        raise AssertionError(f"{label} process status is not canonical zero")
    if result["run.err"].stat().st_size != 0:
        raise AssertionError(f"{label} stderr is not empty")
    expected_lock = seed_lock_text()
    for phase in ("before", "after"):
        if require_ascii(result[f"seed_{phase}.sha256"], f"{label} seed {phase}") != expected_lock:
            raise AssertionError(f"{label} seed {phase} lock differs")
    for name in SEED_FILES:
        if sha256(result[name]) != SEED_SHA256[name]:
            raise AssertionError(f"{label} changed frozen seed {name}")
    return result


def distinct_paths(roots: Iterable[Path], paths: Iterable[dict[str, Path]]) -> None:
    resolved = [root.resolve(strict=True) for root in roots]
    if len(resolved) != len(set(resolved)):
        raise AssertionError("trajectory branch directories alias")
    for index, left in enumerate(resolved):
        for right in resolved[index + 1:]:
            if left in right.parents or right in left.parents:
                raise AssertionError("trajectory branch directories are nested")
    dictionaries = list(paths)
    for name in ("run.status", "run.err", "run.log", *SEED_FILES, *OUTPUT_FILES):
        identities = [
            (mapping[name].stat().st_dev, mapping[name].stat().st_ino)
            for mapping in dictionaries
        ]
        if len(identities) != len(set(identities)):
            raise AssertionError(f"branch {name} files alias/hard-link")


def distinct_branch_roots(roots: Iterable[Path]) -> None:
    resolved = [root.resolve(strict=True) for root in roots]
    if len(resolved) != len(set(resolved)):
        raise AssertionError("trajectory branch directories alias")
    for index, left in enumerate(resolved):
        for right in resolved[index + 1:]:
            if left in right.parents or right in left.parents:
                raise AssertionError("trajectory branch directories are nested")


def audit_pair(
    root_a: Path,
    root_b: Path,
    rank: int,
    binding: dict[str, Path],
) -> BranchAudit:
    paths_a = branch_paths(root_a, f"rank{rank} A")
    paths_b = branch_paths(root_b, f"rank{rank} B")
    distinct_paths((root_a, root_b), (paths_a, paths_b))
    audit_a = audit_log(paths_a["run.log"], rank, f"rank{rank} A")
    audit_b = audit_log(paths_b["run.log"], rank, f"rank{rank} B")
    normalized_a = seed_checker.normalize_log(
        require_ascii(paths_a["run.log"], f"rank{rank} A log")
    )
    normalized_b = seed_checker.normalize_log(
        require_ascii(paths_b["run.log"], f"rank{rank} B log")
    )
    if normalized_a != normalized_b or audit_a != audit_b:
        raise AssertionError(f"rank{rank} A/B logs differ beyond frozen telemetry")

    outputs: list[tuple[str, str]] = []
    for name in OUTPUT_FILES:
        if not filecmp.cmp(paths_a[name], paths_b[name], shallow=False):
            raise AssertionError(f"rank{rank} A/B raw output differs: {name}")
        outputs.append((name, sha256(paths_a[name])))

    semantic_controls: list[tuple[str, dict[str, object]]] = []
    if rank == 1:
        for name, expected in RANK1_RAW_OUTPUT_SHA256.items():
            actual = sha256(paths_a[name])
            control = binding[RANK1_CONTROL_PATHS[name]]
            if actual != expected or not filecmp.cmp(paths_a[name], control, shallow=False):
                raise AssertionError(f"rank1 accepted raw control differs: {name}")
        for name, canonical in RANK1_SEMANTIC_OUTPUT.items():
            semantic_controls.append((
                name,
                semantic_identity_control(
                    paths_a[name],
                    binding[RANK1_CONTROL_PATHS[name]],
                    name,
                    {
                        "words": RANK1_SEMANTIC_WORDS,
                        "nodes": RANK1_SEMANTIC_NODES,
                        "records": RANK1_SEMANTIC_RECORDS,
                        "value_bytes": RANK1_SEMANTIC_VALUE_BYTES,
                        "canonical_sha256": canonical,
                    },
                ),
            ))
        expected_states, expected_residuals = publication_signature(binding)
        actual_states = tuple(
            (item.state, item.keff, item.global_balance, item.group_balance, item.direct_error)
            for item in audit_a.states
        )
        if actual_states != expected_states or audit_a.residuals != expected_residuals:
            raise AssertionError("rank1 publication signature differs")

    return BranchAudit(
        rank=audit_a.rank,
        normalized_log_sha256=audit_a.normalized_log_sha256,
        outputs=tuple(outputs),
        states=audit_a.states,
        residuals=audit_a.residuals,
        axial_outer_iterations=audit_a.axial_outer_iterations,
        axial_inner_iterations=audit_a.axial_inner_iterations,
        semantic_controls=tuple(semantic_controls),
    )


def echo_values(path: Path, label: str, count: int) -> tuple[float, ...]:
    records = seed_checker.runtime_records(require_ascii(path, path.name))
    pattern = re.compile(rf"{re.escape(label)}" + rf"\s+({NUMBER})" * count)
    matches = [
        tuple(as_float(value, label) for value in match.groups())
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(f"accepted log lacks one {label}: {matches}")
    return matches[0]


def publication_signature(
    binding: dict[str, Path],
) -> tuple[
    tuple[tuple[int, float, float, float, float], ...],
    tuple[tuple[int, float, float, float], ...],
]:
    formal = seed_checker.runtime_records(
        require_ascii(binding[PUBLICATION_LOG_PATHS["formal"]], "formal publication log")
    )
    states = indexed_records(formal, "LEVEL5-STATE", 4)
    residuals = indexed_records(formal, "LEVEL5-RESIDUAL", 3)
    if [item[0] for item in states] != list(range(7)) or [item[0] for item in residuals] != list(range(1, 7)):
        raise AssertionError("formal publication prefix differs")
    state_values: list[tuple[int, float, float, float, float]] = [
        (state, *values) for state, values, _ in states
    ]
    residual_values: list[tuple[int, float, float, float]] = [
        (state, *values) for state, values, _ in residuals
    ]
    for state in (7, 8, 9):
        prefix = "state7" if state == 7 else f"state{state}"
        if state == 7:
            axial_label = "LEVEL5-DIRECT-MAP-AXIAL-END"
            result_label = "LEVEL5-DIRECT-MAP-RESULT"
        else:
            axial_label = f"LEVEL5-STATE{state}-AXIAL-END"
            result_label = f"LEVEL5-STATE{state}-RESULT"
        axial = echo_values(binding[PUBLICATION_LOG_PATHS[f"{prefix}_probe"]], axial_label, 6)
        result = echo_values(binding[PUBLICATION_LOG_PATHS[f"{prefix}_compare"]], result_label, 6)
        k, gbal, gmax = axial[:3]
        state_values.append((state, k, gbal, gmax, result[2]))
        residual_values.append((state, *result[3:]))
    return tuple(state_values), tuple(residual_values)


def audit_to_json(audit: BranchAudit) -> dict[str, object]:
    return {
        "rank": audit.rank,
        "normalized_log_sha256": audit.normalized_log_sha256,
        "outputs": dict(audit.outputs),
        "states": [asdict(item) for item in audit.states],
        "residuals": [
            {"state": state, "r_rho": rho, "r_leak": leak, "r_phi": phi}
            for state, rho, leak, phi in audit.residuals
        ],
        "axial_outer_iterations": list(audit.axial_outer_iterations),
        "axial_inner_iterations": list(audit.axial_inner_iterations),
        "semantic_controls": dict(audit.semantic_controls),
    }


def arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="read-only runtime audit of frozen rank trajectories"
    )
    parser.add_argument("--stage", choices=("rank1", "final"), required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-lock", type=Path, required=True)
    parser.add_argument("--deck", type=Path, required=True)
    parser.add_argument("--rank1-deck", type=Path, required=True)
    parser.add_argument("--rank2-deck", type=Path, required=True)
    parser.add_argument("--spot-ref-fs", type=Path, required=True)
    parser.add_argument("--spot-plane-fs", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--binding-root", type=Path, required=True)
    parser.add_argument("--input-manifest", type=Path, required=True)
    parser.add_argument("--input-manifest-lock", type=Path, required=True)
    parser.add_argument("--rank1-a", type=Path, required=True)
    parser.add_argument("--rank1-b", type=Path, required=True)
    parser.add_argument("--rank2-a", type=Path)
    parser.add_argument("--rank2-b", type=Path)
    args = parser.parse_args(argv)
    if args.stage == "final" and (args.rank2_a is None or args.rank2_b is None):
        parser.error("--stage final requires --rank2-a and --rank2-b")
    if args.stage == "rank1" and (args.rank2_a is not None or args.rank2_b is not None):
        parser.error("--stage rank1 does not accept rank2 branches")
    return args


def run(args: argparse.Namespace) -> dict[str, object]:
    invoke_static_checker(args)
    binding = verify_binding(args.binding, args.binding_root)
    required_inputs = (
        args.protocol, args.protocol_lock, args.deck, args.rank1_deck,
        args.rank2_deck, args.spot_ref_fs, args.spot_plane_fs, args.binding,
        Path(__file__), Path(static_checker.__file__), Path(seed_checker.__file__),
        Path(xsm_checker.__file__),
    )
    verify_input_manifest(args.input_manifest, args.input_manifest_lock, required_inputs)

    roots = [args.rank1_a, args.rank1_b]
    if args.stage == "final":
        roots.extend((args.rank2_a, args.rank2_b))
    distinct_branch_roots(roots)
    if args.stage == "final":
        all_paths = [
            branch_paths(root, label)
            for root, label in zip(
                roots, ("rank1 A", "rank1 B", "rank2 A", "rank2 B")
            )
        ]
        distinct_paths(roots, all_paths)

    rank1 = audit_pair(args.rank1_a, args.rank1_b, 1, binding)
    result: dict[str, object] = {
        "format": FORMAT,
        "stage": args.stage,
        "status": "pass",
        "binding_sha256": BINDING_SHA256,
        "rank1": audit_to_json(rank1),
        "raw_binary64_classification": "pending",
    }
    if args.stage == "final":
        rank2 = audit_pair(args.rank2_a, args.rank2_b, 2, binding)
        result["rank2"] = audit_to_json(rank2)
    return result


def main(argv: list[str] | None = None) -> int:
    args = arguments(argv)
    result = run(args)
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
