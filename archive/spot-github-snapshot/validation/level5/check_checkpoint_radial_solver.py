#!/usr/bin/env python3
"""Classify the state-six radial fixed-source tolerance diagnostic."""

from __future__ import annotations

import math
import re
import struct
import sys
from pathlib import Path


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
EXPECTED_UNREACHABLE = 10


def as_float(value: str) -> float:
    return float(value.replace("D", "E").replace("d", "e"))


def as_single(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def runtime_records(text: str) -> list[tuple[str, int]]:
    """Join wrapped runtime ECHO records and retain byte positions."""

    physical: list[tuple[int, str, int]] = []
    previous_was_echo = False
    offset = 0
    for line in text.splitlines(keepends=True):
        match = re.match(r"^\s*>\|(.*?)\|>(\d+)\s*$", line)
        if not match:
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


def one_record(records: list[tuple[str, int]], label: str) -> tuple[str, int]:
    matches = [item for item in records if item[0] == label]
    if len(matches) != 1:
        raise AssertionError(f"expected one runtime {label} record: {matches}")
    return matches[0]


def parse_controls(
    records: list[tuple[str, int]], label: str, expected: float
) -> None:
    pattern = re.compile(
        rf"{re.escape(label)}\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    matches = [
        match.groups()
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one {label} control: {matches}")
    values = tuple(as_float(value) for value in matches[0])
    if values != (expected,) * 3:
        raise AssertionError(f"unexpected {label} controls: {values}")


def parse_planes(
    records: list[tuple[str, int]], label: str
) -> list[tuple[int, float, float, float]]:
    pattern = re.compile(
        rf"{re.escape(label)}\s+(\d+)\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    values = [
        (
            int(match.group(1)),
            as_float(match.group(2)),
            as_float(match.group(3)),
            as_float(match.group(4)),
        )
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if [item[0] for item in values] != [1, 2, 3]:
        raise AssertionError(f"expected exactly three ordered {label} records: {values}")
    if any(
        not math.isfinite(value)
        for item in values
        for value in item[1:]
    ):
        raise AssertionError(f"non-finite {label} result: {values}")
    if any(l2 < 0.0 or balance < 0.0 or minimum <= 0.0 for _, l2, balance, minimum in values):
        raise AssertionError(f"invalid or nonpositive {label} result: {values}")
    return values


def parse_triplet(
    records: list[tuple[str, int]], label: str
) -> tuple[float, float, float]:
    pattern = re.compile(
        rf"{re.escape(label)}\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    matches = [
        tuple(as_float(value) for value in match.groups())
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one {label} triplet: {matches}")
    if any(not math.isfinite(value) or value < 0.0 for value in matches[0]):
        raise AssertionError(f"invalid {label} triplet: {matches[0]}")
    return matches[0]


def check_terminal_scope(
    text: str, begin: int, end: int, label: str, expected_eps: float
) -> None:
    """Require three complete, strictly accepted radial FLU calls."""

    scope = text[begin:end]
    module_begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", scope, re.MULTILINE)
    )
    module_ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", scope, re.MULTILINE)
    )
    outer_pattern = re.compile(
        rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(?P<iter>\d+) "
        rf"MAXOUT=\s*(?P<maxout>\d+) KEFF=\s*(?P<keff>{NUMBER}) "
        rf"EEXT=\s*(?P<eext>{NUMBER}) EPSOUT=\s*(?P<epsout>{NUMBER}) "
        rf"EUNK=\s*(?P<eunk>{NUMBER}) EPSUNK=\s*(?P<epsunk>{NUMBER}) "
        rf"EUNK-VALID=(?P<valid>\d+)\s*$",
        re.MULTILINE,
    )
    inner_pattern = re.compile(
        rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(?P<iter>\d+) "
        rf"MAXINR=\s*(?P<maxinr>\d+) EINR=\s*(?P<einr>{NUMBER}) "
        rf"EPSINR=\s*(?P<epsinr>{NUMBER}) IGDEB=\s*(?P<igdeb>\d+) "
        rf"STATE=(?P<state>\d+) NGRP=\s*(?P<ngrp>\d+)\s*$",
        re.MULTILINE,
    )
    outer = list(outer_pattern.finditer(scope))
    inner = list(inner_pattern.finditer(scope))
    if not (
        len(module_begins) == len(module_ends) == len(outer) == len(inner) == 3
    ):
        raise AssertionError(
            f"{label} lacks three complete FLU terminal scopes: "
            f"modules={len(module_begins)}/{len(module_ends)}, "
            f"terminal={len(outer)}/{len(inner)}"
        )
    if "FLU2DR-DIAG" in scope:
        raise AssertionError(f"{label} contains a FLU failure diagnostic")
    expected_printed_eps = as_single(expected_eps)
    for plane, (module_begin, module_end, outer_record, inner_record) in enumerate(
        zip(module_begins, module_ends, outer, inner), start=1
    ):
        if not (
            module_begin.start()
            < outer_record.start()
            < inner_record.start()
            < module_end.start()
        ):
            raise AssertionError(f"{label} plane {plane} terminal ordering failed")
        out = outer_record.groupdict()
        inn = inner_record.groupdict()
        eext = as_float(out["eext"])
        epsout = as_float(out["epsout"])
        eunk = as_float(out["eunk"])
        epsunk = as_float(out["epsunk"])
        einr = as_float(inn["einr"])
        epsinr = as_float(inn["epsinr"])
        if (
            not 2 <= int(out["iter"]) <= 500
            or int(out["maxout"]) != 500
            or as_float(out["keff"]) != 1.0
            or int(out["valid"]) != 1
            or not 1 <= int(inn["iter"]) <= 740
            or int(inn["maxinr"]) != 740
            or int(inn["state"]) != 1
            or int(inn["igdeb"]) != 371
            or int(inn["ngrp"]) != 370
            or any(
                as_single(value) != expected_printed_eps
                for value in (epsout, epsunk, epsinr)
            )
            or eext > epsout
            or eunk > epsunk
            or einr > epsinr
        ):
            raise AssertionError(
                f"{label} plane {plane} terminal is not strictly accepted"
            )


def check_probe(
    path: Path,
) -> tuple[str, list[tuple[int, float, float, float]], list[tuple[int, float, float, float]]]:
    text = path.read_text(errors="replace")
    records = runtime_records(text)
    if any(marker in text for marker in ("kernel error", "XABORT")):
        raise AssertionError("radial probe contains an abort")
    if len(re.findall(r"^ normal end of execution for dragon 5\b", text, re.MULTILINE)) != 1:
        raise AssertionError("radial probe lacks one normal Dragon termination")
    if any(
        payload == "LEVEL5-CHECKPOINT-RADIAL-SOLVER-COMPLETE"
        for payload, _ in records
    ):
        raise AssertionError("probe executed the comparison completion marker")

    parse_controls(records, "LEVEL5-RADIAL-BASE-EPS-OUT/UNK/THER", 1.0e-6)
    parse_controls(records, "LEVEL5-RADIAL-HALF-EPS-OUT/UNK/THER", 5.0e-7)

    source_pattern = re.compile(
        rf"LEVEL5-RADIAL-COMMON-SOURCE\s+({NUMBER})\s+({NUMBER})"
    )
    source = [
        tuple(as_float(value) for value in match.groups())
        for payload, _ in records
        if (match := source_pattern.fullmatch(payload))
    ]
    if len(source) != 1 or any(not math.isfinite(value) for value in source[0]):
        raise AssertionError(f"invalid common projected source record: {source}")
    if source[0][0] <= 0.0 or source[0][1] < 0.0:
        raise AssertionError(f"invalid common-source k/leakage return: {source[0]}")

    clone = parse_triplet(records, "LEVEL5-RADIAL-CLONE")
    if clone != (0.0, 0.0, 0.0):
        raise AssertionError(f"fresh projected SNAP clones differ: {clone}")
    clone_modules = re.findall(
        rf"SPOCONV RRHO/RLEAK/RPHI\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})",
        text,
    )
    if len(clone_modules) != 1:
        raise AssertionError(f"expected one clone SPOCONV audit: {clone_modules}")
    if tuple(as_float(value) for value in clone_modules[0]) != clone:
        raise AssertionError("clone runtime record and SPOCONV summary differ")

    base_begin = one_record(records, "LEVEL5-RADIAL-BASE-BEGIN")[1]
    base_end = one_record(records, "LEVEL5-RADIAL-BASE-END")[1]
    half_begin = one_record(records, "LEVEL5-RADIAL-HALF-BEGIN")[1]
    half_end = one_record(records, "LEVEL5-RADIAL-HALF-END")[1]
    probe_end = one_record(records, "LEVEL5-RADIAL-PROBE-COMPLETE")[1]
    if not base_begin < base_end < half_begin < half_end < probe_end:
        raise AssertionError("invalid radial probe stage ordering")

    base = parse_planes(records, "LEVEL5-RADIAL-BASE-PLANE")
    half = parse_planes(records, "LEVEL5-RADIAL-HALF-PLANE")
    if len(re.findall(r"SPOFCHK L2/MAX/RBAL/MIN/QSUM", text)) != 6:
        raise AssertionError("the probe did not execute exactly six SPOFCHK audits")

    warnings = [
        match.start()
        for match in re.finditer(r"FLU2DR: CONVERGENCE NOT REACHED", text)
    ]
    base_warnings = [pos for pos in warnings if base_begin < pos < base_end]
    half_warnings = [pos for pos in warnings if half_begin < pos < half_end]
    outside_warnings = [
        pos for pos in warnings
        if pos not in base_warnings and pos not in half_warnings
    ]
    if base_warnings or outside_warnings:
        raise AssertionError(
            "a radial FLU warning occurred outside the 5e-7 branch: "
            f"base={base_warnings}, outside={outside_warnings}"
        )
    if half_warnings:
        return "unreachable", base, half
    check_terminal_scope(text, base_begin, base_end, "1e-6 branch", 1.0e-6)
    check_terminal_scope(text, half_begin, half_end, "5e-7 branch", 5.0e-7)
    return "reachable", base, half


def check_compare(path: Path) -> tuple[float, float, float]:
    text = path.read_text(errors="replace")
    records = runtime_records(text)
    if any(marker in text for marker in ("CONVERGENCE NOT REACHED", "kernel error", "XABORT")):
        raise AssertionError("accepted radial comparison contains a solver failure")
    normal_ends = list(
        re.finditer(
            r"^ normal end of execution for dragon 5\b", text, re.MULTILINE
        )
    )
    if len(normal_ends) != 1:
        raise AssertionError("radial comparison lacks one normal Dragon termination")
    begin = one_record(records, "LEVEL5-RADIAL-COMPARE-BEGIN")[1]
    complete = one_record(
        records, "LEVEL5-CHECKPOINT-RADIAL-SOLVER-COMPLETE"
    )[1]
    if begin >= complete:
        raise AssertionError("invalid radial comparison stage ordering")

    result = parse_triplet(records, "LEVEL5-RADIAL-COMPARE")
    module = list(re.finditer(
        rf"SPOCONV RRHO/RLEAK/RPHI\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})",
        text,
    ))
    if len(module) != 1:
        raise AssertionError(f"expected one comparison SPOCONV audit: {module}")
    module_begins = list(
        re.finditer(r"^->@BEGIN MODULE : SPOCONV:[ \t]*$", text, re.MULTILINE)
    )
    module_ends = list(
        re.finditer(r"^->@END MODULE   : SPOCONV:[ \t]*$", text, re.MULTILINE)
    )
    result_pattern = re.compile(
        rf"LEVEL5-RADIAL-COMPARE\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    result_positions = [
        position
        for payload, position in records
        if result_pattern.fullmatch(payload)
    ]
    if not (
        len(module_begins) == len(module_ends) == len(result_positions) == 1
        and begin
        < module_begins[0].start()
        < module[0].start()
        < module_ends[0].end()
        < result_positions[0]
        < complete
        < normal_ends[0].start()
    ):
        raise AssertionError("radial comparison evidence is not fully ordered")
    printed = tuple(as_float(value) for value in module[0].groups())
    if any(
        not math.isclose(value, summary, rel_tol=6.0e-6, abs_tol=1.0e-30)
        for value, summary in zip(result, printed)
    ):
        raise AssertionError(f"comparison runtime/module mismatch: {result}, {printed}")
    if result[0] != 0.0 or result[1] != 0.0:
        raise AssertionError(
            "the two radial branches did not preserve the common k/leakage source: "
            f"{result}"
        )
    return result


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--probe":
        status, base, half = check_probe(Path(sys.argv[2]))
        if status == "unreachable":
            print(
                "LEVEL5 RADIAL SOLVER UNREACHABLE: the common projected "
                "state-six source and 1e-6 three-plane fixed-source branch "
                "are valid and positive; at least one 5e-7 radial FLU solve "
                "reached its iteration limit; no complete-field acceptance "
                "comparison was run"
            )
            raise SystemExit(EXPECTED_UNREACHABLE)
        print(
            "LEVEL5 RADIAL SOLVER PROBE REACHABLE: exact fresh-source clones; "
            "all three 1e-6 and all three 5e-7 fixed-source solves completed "
            "with positive active-cell flux"
        )
        return

    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: check_checkpoint_radial_solver.py --probe PROBE_LOG | "
            "check_checkpoint_radial_solver.py PROBE_LOG COMPARE_LOG"
        )
    status, base, half = check_probe(Path(sys.argv[1]))
    if status != "reachable":
        raise AssertionError("comparison must not run after an unreachable probe")
    _, _, shape = check_compare(Path(sys.argv[2]))
    base_bal = max(item[2] for item in base)
    half_bal = max(item[2] for item in half)
    if half_bal > base_bal:
        raise AssertionError(
            "5e-7 is reachable but the maximum radial balance residual did not "
            f"contract: {base_bal:.8e} -> {half_bal:.8e}"
        )
    print(
        "LEVEL5 RADIAL SOLVER PASS: identical projected state-six SNAP/source "
        "and fresh-start paths; all six radial solves positive; max radial "
        f"balance contracted {base_bal:.3e}->{half_bal:.3e}; complete "
        f"3-plane x 370-group x active-cell global-scale shape span={shape:.3e}; "
        "no model coefficient or fitted acceptance threshold was used."
    )


if __name__ == "__main__":
    main()
