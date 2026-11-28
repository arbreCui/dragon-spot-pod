#!/usr/bin/env python3
"""Strict runtime contract for one Level-3 rank-tolerance case."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
import struct


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"


def as_float(value: str) -> float:
    """Parse either E- or Fortran D-exponent output."""

    return float(value.replace("D", "E").replace("d", "e"))


def as_single(value: float) -> float:
    """Round as the default REAL used by the validated Dragon build."""

    return struct.unpack("f", struct.pack("f", value))[0]


def as_echo_real(value: float) -> float:
    """Reproduce CLE-2000 ECHO's six-decimal scientific REAL output."""

    return float(f"{as_single(value):.6e}")


def runtime_records(source: str) -> list[tuple[str, int]]:
    """Return joined runtime ECHO payloads and their character positions."""

    physical: list[tuple[int, str, int]] = []
    previous_was_echo = False
    offset = 0
    for line in source.splitlines(keepends=True):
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


@dataclass(frozen=True)
class FluTerminal:
    label: str
    outer_iterations: int
    maxout: int
    keff: float
    eext: float
    epsout: float
    eunk: float
    epsunk: float
    eunk_valid: int
    inner_iterations: int
    maxinr: int
    einr: float
    epsinr: float
    first_unconverged_group: int
    inner_state: int
    groups: int


def terminal_records(scope: str) -> tuple[list[re.Match[str]], list[re.Match[str]]]:
    outer = list(
        re.finditer(
            rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
            rf"MAXOUT=\s*(\d+) KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) "
            rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) "
            rf"EPSUNK=\s*({NUMBER}) EUNK-VALID=(\d+)\s*$",
            scope,
            re.MULTILINE,
        )
    )
    inner = list(
        re.finditer(
            rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
            rf"MAXINR=\s*(\d+) EINR=\s*({NUMBER}) "
            rf"EPSINR=\s*({NUMBER}) IGDEB=\s*(\d+) "
            rf"STATE=(\d+) NGRP=\s*(\d+)\s*$",
            scope,
            re.MULTILINE,
        )
    )
    return outer, inner


def build_terminal(
    outer: re.Match[str],
    inner: re.Match[str],
    label: str,
    expected_epsilon: float,
    expected_maxout: int = 500,
) -> FluTerminal:
    outer_values = outer.groups()
    inner_values = inner.groups()
    terminal = FluTerminal(
        label=label,
        outer_iterations=int(outer_values[0]),
        maxout=int(outer_values[1]),
        keff=as_float(outer_values[2]),
        eext=as_float(outer_values[3]),
        epsout=as_float(outer_values[4]),
        eunk=as_float(outer_values[5]),
        epsunk=as_float(outer_values[6]),
        eunk_valid=int(outer_values[7]),
        inner_iterations=int(inner_values[0]),
        maxinr=int(inner_values[1]),
        einr=as_float(inner_values[2]),
        epsinr=as_float(inner_values[3]),
        first_unconverged_group=int(inner_values[4]),
        inner_state=int(inner_values[5]),
        groups=int(inner_values[6]),
    )
    residual_values = (
        terminal.keff,
        terminal.eext,
        terminal.epsout,
        terminal.eunk,
        terminal.epsunk,
        terminal.einr,
        terminal.epsinr,
    )
    if any(not math.isfinite(value) or value < 0.0 for value in residual_values):
        raise AssertionError(f"{label} has invalid terminal values: {terminal}")
    if (
        terminal.keff <= 0.0
        or terminal.maxout != expected_maxout
        or not 2 <= terminal.outer_iterations <= terminal.maxout
        or terminal.maxinr != 740
        or not 1 <= terminal.inner_iterations <= terminal.maxinr
        or terminal.eunk_valid != 1
        or terminal.inner_state != 1
        or terminal.groups != 370
        or terminal.first_unconverged_group != 371
    ):
        raise AssertionError(f"{label} is not a strict 370-group solve: {terminal}")
    expected_single = as_single(expected_epsilon)
    tolerances = (terminal.epsout, terminal.epsunk, terminal.epsinr)
    if any(as_single(value) != expected_single for value in tolerances):
        raise AssertionError(
            f"{label} terminal tolerances differ from {expected_epsilon}: "
            f"{tolerances}"
        )
    # PASS and STATE=1 come from exact '<' branches. Printed REAL values are
    # rounded corroboration and may therefore appear equal to their targets.
    if (
        terminal.eext > terminal.epsout
        or terminal.eunk > terminal.epsunk
        or terminal.einr > terminal.epsinr
    ):
        raise AssertionError(f"{label} printed residual contradicts PASS: {terminal}")
    return terminal


def _indexed_markers(
    records: list[tuple[str, int]], label: str
) -> list[tuple[int, int]]:
    pattern = re.compile(rf"{re.escape(label)}\s+(\d+)")
    return [
        (int(match.group(1)), position)
        for payload, position in records
        if (match := pattern.fullmatch(payload))
    ]


def reject_failed_or_truncated_log(text: str, completion_position: int) -> None:
    normal_ends = list(
        re.finditer(
            r"^[ \t]*normal end of execution for dragon 5\b",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
    )
    if len(normal_ends) != 1 or completion_position >= normal_ends[0].start():
        raise AssertionError(
            "rank case must have one Dragon normal end after completion"
        )
    lowered = text.lower()
    forbidden = (
        "xabort",
        "kernel error",
        "convergence not reached",
        "flu2dr-diag",
    )
    if any(marker in lowered for marker in forbidden):
        raise AssertionError("rank case contains a Dragon/FLU failure marker")
    for line in text.splitlines():
        if "warning" in line.lower() and line.strip().lower() != (
            "check for warning in listing"
        ):
            raise AssertionError(f"rank case contains a warning: {line.strip()}")


def audit_rank_case(text: str, expected_epsilon: float) -> list[FluTerminal]:
    """Require six uniquely scoped strict FLU calls and one complete run."""

    if not math.isfinite(expected_epsilon) or expected_epsilon <= 0.0:
        raise AssertionError(f"invalid expected epsilon: {expected_epsilon}")
    records = runtime_records(text)

    control_pattern = re.compile(
        rf"RANK-TOL-SOLVER-EPS-OUT/UNK/THER\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    controls = [
        tuple(as_float(value) for value in match.groups())
        for payload, _ in records
        if (match := control_pattern.fullmatch(payload))
    ]
    if controls != [(expected_epsilon,) * 3]:
        raise AssertionError(f"unexpected executed solver controls: {controls}")

    module_begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
    )
    module_ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE)
    )
    global_outer, global_inner = terminal_records(text)
    counts = (
        len(module_begins),
        len(module_ends),
        len(global_outer),
        len(global_inner),
    )
    if counts != (6, 6, 6, 6):
        raise AssertionError(
            "rank case must contain six FLU modules and six terminal pairs: "
            f"{counts}"
        )

    labels = [
        "snapshot 1 (650 C)",
        "snapshot 2 (750 C)",
        "snapshot 3 (850 C)",
        "axial rank 1",
        "axial rank 2",
        "axial rank 3",
    ]
    terminals: list[FluTerminal] = []
    for index, (begin, end, label) in enumerate(
        zip(module_begins, module_ends, labels)
    ):
        if begin.start() >= end.start() or (
            index and module_ends[index - 1].end() >= begin.start()
        ):
            raise AssertionError(f"overlapping or reversed FLU module: {label}")
        scope = text[begin.start() : end.end()]
        outer, inner = terminal_records(scope)
        if len(outer) != 1 or len(inner) != 1:
            raise AssertionError(f"{label} lacks one terminal outer/inner pair")
        if not (
            0 < outer[0].start() < inner[0].start() < end.start() - begin.start()
        ):
            raise AssertionError(f"invalid terminal ordering for {label}")
        terminals.append(
            build_terminal(outer[0], inner[0], label, expected_epsilon)
        )

    def require_scope(
        label: str,
        marker_begin: int,
        marker_end: int,
        module_index: int,
    ) -> None:
        previous_boundary = module_ends[module_index - 1].end() if module_index else 0
        next_boundary = (
            module_begins[module_index + 1].start()
            if module_index + 1 < len(module_begins)
            else len(text)
        )
        if not (
            previous_boundary
            < marker_begin
            < module_begins[module_index].start()
            < module_ends[module_index].end()
            < marker_end
            < next_boundary
        ):
            raise AssertionError(f"{label} markers do not uniquely bind its FLU call")

    snapshot_begins = _indexed_markers(records, "RANK-TOL-SNAPSHOT-BEGIN")
    snapshot_ends = _indexed_markers(records, "RANK-TOL-SNAPSHOT-END")
    if [item[0] for item in snapshot_begins] != [1, 2, 3] or [
        item[0] for item in snapshot_ends
    ] != [1, 2, 3]:
        raise AssertionError(
            f"invalid snapshot marker sequence: {snapshot_begins}, {snapshot_ends}"
        )

    natural_begins = [
        position
        for payload, position in records
        if payload == "SpotSnapBld: FLU TYPE K (no buckling)"
    ]
    natural_ends: list[tuple[float, float, int]] = []
    snapshot_end_pattern = re.compile(
        rf"SpotSnapBld: snap K_TYPEK_radial =\s*({NUMBER})\s*"
        rf"\(T_comb=\s*({NUMBER}) C\)"
    )
    for payload, position in records:
        match = snapshot_end_pattern.fullmatch(payload)
        if match:
            natural_ends.append(
                (as_float(match.group(1)), as_float(match.group(2)), position)
            )
    if len(natural_begins) != 3 or len(natural_ends) != 3:
        raise AssertionError("missing natural SpotSnapBld FLU boundaries")
    for index in range(3):
        marker_begin = snapshot_begins[index][1]
        marker_end = snapshot_ends[index][1]
        require_scope(labels[index], marker_begin, marker_end, index)
        snapshot_k, temperature, natural_end = natural_ends[index]
        if not (
            marker_begin
            < natural_begins[index]
            < module_begins[index].start()
            < module_ends[index].end()
            < natural_end
            < marker_end
        ):
            raise AssertionError(f"mis-scoped natural snapshot {index + 1} markers")
        if temperature != (650.0, 750.0, 850.0)[index]:
            raise AssertionError(f"unexpected snapshot temperature: {temperature}")
        if as_echo_real(terminals[index].keff) != snapshot_k:
            raise AssertionError(
                f"snapshot {index + 1} terminal/ECHO k mismatch: "
                f"{terminals[index].keff}, {snapshot_k}"
            )

    axial_begins = _indexed_markers(records, "RANK-TOL-AXIAL-FLU-BEGIN")
    axial_ends = _indexed_markers(records, "RANK-TOL-AXIAL-FLU-END")
    if [item[0] for item in axial_begins] != [1, 2, 3] or [
        item[0] for item in axial_ends
    ] != [1, 2, 3]:
        raise AssertionError(
            f"invalid axial marker sequence: {axial_begins}, {axial_ends}"
        )

    result_pattern = re.compile(
        rf"RANK-TOL-RESULT\s+(\d+)\s+({NUMBER})\s+({NUMBER})\s+"
        rf"({NUMBER})\s+(\d+)"
    )
    results = [
        (int(match.group(1)), as_float(match.group(2)), position)
        for payload, position in records
        if (match := result_pattern.fullmatch(payload))
    ]
    if [item[0] for item in results] != [1, 2, 3]:
        raise AssertionError(f"invalid runtime rank-result sequence: {results}")

    rank_matches = list(
        re.finditer(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    )
    actual_ranks = [tuple(int(value) for value in match.groups()) for match in rank_matches]
    if actual_ranks != [(1, 1, 3), (2, 2, 3), (3, 3, 3)]:
        raise AssertionError(f"unexpected retained-rank sequence: {actual_ranks}")

    for offset, rank in enumerate((1, 2, 3)):
        module_index = rank + 2
        marker_begin = axial_begins[offset][1]
        marker_end = axial_ends[offset][1]
        require_scope(labels[module_index], marker_begin, marker_end, module_index)
        previous_module_end = module_ends[module_index - 1].end()
        if not previous_module_end < rank_matches[offset].start() < marker_begin:
            raise AssertionError(f"rank-{rank} SPOASM audit is not bound to its FLU")
        marker_scope = text[marker_begin:marker_end]
        assignments = re.findall(
            rf"^<\|FLX_R{rank} := FLU: MACROLIB3 TRKAX SYS_R{rank} ::",
            marker_scope,
            re.MULTILINE,
        )
        if len(assignments) != 1:
            raise AssertionError(f"rank-{rank} marker lacks its FLU assignment")
        next_result_boundary = (
            axial_begins[offset + 1][1] if offset < 2 else len(text)
        )
        if not marker_end < results[offset][2] < next_result_boundary:
            raise AssertionError(f"rank-{rank} result is outside its FLU scope")
        if as_echo_real(terminals[module_index].keff) != results[offset][1]:
            raise AssertionError(
                f"rank-{rank} terminal/result k mismatch: "
                f"{terminals[module_index].keff}, {results[offset][1]}"
            )

    completion_pattern = re.compile(
        rf"RANK-TOL-COMPLETE\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    completions = [
        (tuple(as_float(value) for value in match.groups()), position)
        for payload, position in records
        if (match := completion_pattern.fullmatch(payload))
    ]
    if len(completions) != 1:
        raise AssertionError(f"expected one runtime completion: {completions}")
    result_k = tuple(result[1] for result in results)
    if completions[0][0] != result_k or results[-1][2] >= completions[0][1]:
        raise AssertionError(
            f"completion/results mismatch: {completions[0][0]} != {result_k}"
        )
    reject_failed_or_truncated_log(text, completions[0][1])
    return terminals
