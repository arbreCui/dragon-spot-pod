#!/usr/bin/env python3
"""Check and summarize the direct Level-5 iteration sequence."""

from dataclasses import dataclass
import math
import re
import struct
import sys
from pathlib import Path


text = Path(sys.argv[1]).read_text(errors="replace")
normal_ends = list(
    re.finditer(r"^ normal end of execution for dragon 5\b", text, re.MULTILINE)
)
if len(normal_ends) != 1:
    raise AssertionError(
        f"formal Level-5 lacks one normal Dragon termination: {len(normal_ends)}"
    )
lower_text = text.lower()
if "xabort" in lower_text or "kernel error" in lower_text:
    raise AssertionError("formal Level-5 contains a Dragon abort")
if "CONVERGENCE NOT REACHED" in text:
    raise AssertionError("a Level-5 FLU solve reached its iteration limit")
if "SPOPROJ: INVALID PROJECTED FLUX." in text:
    raise AssertionError("formal Level-5 stopped at the projection gate")

number = r"([-+0-9.Ee]+)"
expected_solver_epsilon = 5.0e-7


def as_single(value: float) -> float:
    """Round as the default REAL used by this validated Dragon build."""

    return struct.unpack("f", struct.pack("f", value))[0]


def as_echo_real(value: float) -> float:
    """Reproduce CLE-2000 ECHO's six-decimal scientific REAL rendering."""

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
class AxialTerminal:
    state: int
    outer_iterations: int
    inner_iterations: int
    keff: float
    eext: float
    epsout: float
    eunk: float
    epsunk: float
    einr: float
    epsinr: float
    first_unconverged_group: int
    inner_state: int
    groups: int

    @property
    def inner_strict(self) -> bool:
        # STATE=1 is emitted only from FLU2DR's exact EINR<EPSINR branch.
        # The printed REAL values are rounded corroboration and may be equal.
        return (
            self.inner_state == 1
            and self.einr <= self.epsinr
            and self.first_unconverged_group == self.groups + 1
        )


def terminal_records(
    scope: str,
) -> tuple[list[re.Match[str]], list[re.Match[str]]]:
    """Return success-terminal outer and inner records in one scope."""

    outer = list(
        re.finditer(
            rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
            rf"MAXOUT=\s*(\d+) KEFF=\s*{number} EEXT=\s*{number} "
            rf"EPSOUT=\s*{number} EUNK=\s*{number} EPSUNK=\s*{number} "
            rf"EUNK-VALID=(\d+)\s*$",
            scope,
            re.MULTILINE,
        )
    )
    inner = list(
        re.finditer(
            rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
            rf"MAXINR=\s*(\d+) EINR=\s*{number} EPSINR=\s*{number} "
            rf"IGDEB=\s*(\d+) STATE=(\d+) NGRP=\s*(\d+)\s*$",
            scope,
            re.MULTILINE,
        )
    )
    return outer, inner


def build_terminal(
    outer: re.Match[str],
    inner: re.Match[str],
    index: int,
    expected_maxout: int,
) -> AxialTerminal:
    """Validate and construct one FLU success-terminal audit."""

    outer_values = outer.groups()
    inner_values = inner.groups()
    audit = AxialTerminal(
        state=index,
        outer_iterations=int(outer_values[0]),
        inner_iterations=int(inner_values[0]),
        keff=float(outer_values[2]),
        eext=float(outer_values[3]),
        epsout=float(outer_values[4]),
        eunk=float(outer_values[5]),
        epsunk=float(outer_values[6]),
        einr=float(inner_values[2]),
        epsinr=float(inner_values[3]),
        first_unconverged_group=int(inner_values[4]),
        inner_state=int(inner_values[5]),
        groups=int(inner_values[6]),
    )
    eunk_valid = int(outer_values[7])
    values = (
        audit.keff,
        audit.eext,
        audit.epsout,
        audit.eunk,
        audit.epsunk,
        audit.einr,
        audit.epsinr,
    )
    if any(not math.isfinite(value) or value < 0.0 for value in values):
        raise AssertionError(f"invalid FLU call-{index} terminal values: {values}")
    if (
        audit.keff <= 0.0
        or not 2 <= audit.outer_iterations <= expected_maxout
        or not 1 <= audit.inner_iterations <= 740
        or int(outer_values[1]) != expected_maxout
        or int(inner_values[1]) != 740
        or audit.groups != 370
        or eunk_valid != 1
    ):
        raise AssertionError(f"invalid FLU call-{index} structure: {audit}")
    expected_single = as_single(expected_solver_epsilon)
    printed_tolerances = (audit.epsout, audit.epsunk, audit.epsinr)
    if any(as_single(value) != expected_single for value in printed_tolerances):
        raise AssertionError(
            f"FLU call {index} terminal tolerances differ: {printed_tolerances}"
        )
    # OUTER-GATE=PASS is emitted only from the exact EEXT/EUNK success branch.
    # The printed REAL values are rounded corroboration and may equal a target.
    if audit.eext > audit.epsout or audit.eunk > audit.epsunk:
        raise AssertionError(
            f"FLU call {index} rounded outer residual contradicts PASS: {audit}"
        )
    return audit


def parse_axial_terminal(scope: str, state: int) -> AxialTerminal:
    """Parse one explicitly marked formal rank-one axial FLU call."""

    assignments = list(
        re.finditer(
            r"^<\|AXFLUX := FLU: MACROLIB3 TRKAX SYSTEM_AX ::",
            scope,
            re.MULTILINE,
        )
    )
    module_begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", scope, re.MULTILINE)
    )
    module_ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", scope, re.MULTILINE)
    )
    if len(assignments) != 1 or len(module_begins) != 1 or len(module_ends) != 1:
        raise AssertionError(
            f"state {state} is not one complete formal axial FLU scope"
        )
    outer, inner = terminal_records(scope)
    if len(outer) != 1 or len(inner) != 1:
        raise AssertionError(
            f"state {state} lacks one terminal outer/inner audit pair"
        )
    if not (
        assignments[0].start()
        < module_begins[0].start()
        < outer[0].start()
        < inner[0].start()
        < module_ends[0].start()
    ):
        raise AssertionError(f"invalid state-{state} terminal audit ordering")
    if "FLU2DR-DIAG" in scope:
        raise AssertionError(f"state {state} axial FLU took the failure exit")
    return build_terminal(outer[0], inner[0], state, 500)


controls = re.findall(
    rf"LEVEL5-SOLVER-EPS-OUT/UNK/THER\s+"
    rf"{number}\s+{number}\s+{number}",
    text,
)
if len(controls) != 1:
    raise AssertionError(f"expected one Level-5 solver-control record: {controls}")
controls = tuple(float(value) for value in controls[0])
if controls != (expected_solver_epsilon,) * 3:
    raise AssertionError(f"unexpected Level-5 FLU controls: {controls}")
selected_ranks = [
    int(value)
    for value in re.findall(r"LEVEL5-SELECTED-RANK\s+(\d+)", text)
]
if selected_ranks != [1]:
    raise AssertionError(f"unexpected selected-rank record: {selected_ranks}")

states = [
    (int(index), *(float(value) for value in values))
    for index, *values in re.findall(
        rf"LEVEL5-STATE\s+(\d+)\s+{number}\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if not states:
    raise AssertionError("missing Level-5 state records")
completed_returns = len(states) - 1
last_state = states[-1][0]
if [state[0] for state in states] != list(range(last_state + 1)):
    raise AssertionError(f"expected consecutive states from zero; got {states}")
if completed_returns != last_state:
    raise AssertionError(f"state count/index mismatch: {states}")

records = runtime_records(text)


def indexed_markers(label: str) -> list[tuple[int, int]]:
    pattern = re.compile(rf"{re.escape(label)}\s+(\d+)")
    return [
        (int(match.group(1)), position)
        for payload, position in records
        if (match := pattern.fullmatch(payload))
    ]


axial_begins = indexed_markers("LEVEL5-AXIAL-FLU-BEGIN")
axial_ends = indexed_markers("LEVEL5-AXIAL-FLU-END")
expected_axial_states = list(range(last_state + 1))
if expected_axial_states != list(range(7)):
    raise AssertionError(
        f"formal Level-5 must retain states 0 through 6: {expected_axial_states}"
    )
if [item[0] for item in axial_begins] != expected_axial_states:
    raise AssertionError(f"invalid axial FLU begin markers: {axial_begins}")
if [item[0] for item in axial_ends] != expected_axial_states:
    raise AssertionError(f"invalid axial FLU end markers: {axial_ends}")
for offset, (begin, end) in enumerate(zip(axial_begins, axial_ends)):
    if begin[1] >= end[1] or (offset and axial_ends[offset - 1][1] >= begin[1]):
        raise AssertionError(
            f"overlapping or reversed axial FLU scope at state {begin[0]}"
        )

axial_terminals = [
    parse_axial_terminal(text[begin[1] : end[1]], begin[0])
    for begin, end in zip(axial_begins, axial_ends)
]
for audit, state_record in zip(axial_terminals, states):
    if as_echo_real(audit.keff) != state_record[1]:
        raise AssertionError(
            f"state {audit.state} terminal/state k mismatch: "
            f"{audit.keff}, {state_record[1]}"
        )

flu_call_labels = [
    "snapshot 1",
    "snapshot 2",
    "snapshot 3",
    "axial state 0",
]
for return_index in range(1, 7):
    flu_call_labels.extend(
        [
            f"radial return {return_index} plane 1",
            f"radial return {return_index} plane 2",
            f"radial return {return_index} plane 3",
            f"axial state {return_index}",
        ]
    )
expected_flu_maxout = [500] * len(flu_call_labels)
flu_module_begins = list(
    re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
)
flu_module_ends = list(
    re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE)
)
global_outer_records, global_inner_records = terminal_records(text)
expected_flu_calls = len(flu_call_labels)
if (
    len(flu_module_begins) != expected_flu_calls
    or len(flu_module_ends) != expected_flu_calls
    or len(global_outer_records) != expected_flu_calls
    or len(global_inner_records) != expected_flu_calls
):
    raise AssertionError(
        "formal Level-5 must contain 28 complete FLU success calls: "
        f"begins={len(flu_module_begins)}, ends={len(flu_module_ends)}, "
        f"outer={len(global_outer_records)}, inner={len(global_inner_records)}"
    )


def require_call_markers(
    label: str, begin_position: int, end_position: int, module_index: int
) -> None:
    """Bind exactly one nonoverlapping marker scope to one global FLU call."""

    previous_boundary = (
        flu_module_ends[module_index - 1].end() if module_index else 0
    )
    next_boundary = (
        flu_module_begins[module_index + 1].start()
        if module_index + 1 < expected_flu_calls
        else len(text)
    )
    if not (
        previous_boundary
        < begin_position
        < flu_module_begins[module_index].start()
        < flu_module_ends[module_index].end()
        < end_position
        < next_boundary
    ):
        raise AssertionError(
            f"{label} markers do not uniquely enclose FLU call {module_index + 1}"
        )

flu_terminals = []
for call_index, (begin, end, maxout) in enumerate(
    zip(flu_module_begins, flu_module_ends, expected_flu_maxout), start=1
):
    previous_end = flu_module_ends[call_index - 2] if call_index > 1 else None
    if begin.start() >= end.start() or (
        previous_end is not None and previous_end.start() >= begin.start()
    ):
        raise AssertionError(
            f"overlapping or reversed FLU module at call {call_index}"
        )
    scope = text[begin.start() : end.end()]
    outer, inner = terminal_records(scope)
    if len(outer) != 1 or len(inner) != 1:
        raise AssertionError(
            f"FLU call {call_index} lacks one terminal outer/inner audit pair"
        )
    if not (
        0 < outer[0].start() < inner[0].start() < end.start() - begin.start()
    ):
        raise AssertionError(f"invalid terminal ordering in FLU call {call_index}")
    if "FLU2DR-DIAG" in scope:
        raise AssertionError(f"FLU call {call_index} took the failure exit")
    flu_terminals.append(
        build_terminal(outer[0], inner[0], call_index, maxout)
    )

snapshot_begins = [
    position
    for payload, position in records
    if payload == "SpotSnapBld: FLU TYPE K (no buckling)"
]
snapshot_ends = [
    position
    for payload, position in records
    if re.fullmatch(
        r"SpotSnapBld: snap K_TYPEK_radial =\s*[-+0-9.Ee]+\s*"
        r"\(T_comb=\s*[-+0-9.Ee]+ C\)",
        payload,
    )
]
if len(snapshot_begins) != 3 or len(snapshot_ends) != 3:
    raise AssertionError(
        "formal Level-5 lacks three bounded snapshot FLU calls: "
        f"begins={len(snapshot_begins)}, ends={len(snapshot_ends)}"
    )
for snapshot, (begin_position, end_position) in enumerate(
    zip(snapshot_begins, snapshot_ends), start=1
):
    module_index = snapshot - 1
    require_call_markers(
        f"snapshot {snapshot}", begin_position, end_position, module_index
    )

radial_begins = []
radial_ends = []
for payload, position in records:
    begin_match = re.fullmatch(
        r"SPOT-REFRESH-FS-PLANE\s+(\d+)\s+OF\s+(\d+)", payload
    )
    if begin_match:
        radial_begins.append(
            (int(begin_match.group(1)), int(begin_match.group(2)), position)
        )
    end_match = re.fullmatch(
        r"SPOT-REFRESH-FS-RESULT\s+(\d+)\s+"
        r"[-+0-9.Ee]+\s+[-+0-9.Ee]+",
        payload,
    )
    if end_match:
        radial_ends.append((int(end_match.group(1)), position))
expected_radial_planes = [1, 2, 3] * 6
if (
    [plane for plane, total, _ in radial_begins] != expected_radial_planes
    or any(total != 3 for _, total, _ in radial_begins)
    or [plane for plane, _ in radial_ends] != expected_radial_planes
):
    raise AssertionError(
        "radial fixed-source marker sequence is incomplete: "
        f"begins={radial_begins}, ends={radial_ends}"
    )
radial_global_indices = [
    4 + 4 * return_index + plane_index
    for return_index in range(6)
    for plane_index in range(3)
]
for offset, (begin_record, end_record, global_index) in enumerate(
    zip(radial_begins, radial_ends, radial_global_indices)
):
    plane, _, begin_position = begin_record
    end_plane, end_position = end_record
    if plane != end_plane:
        raise AssertionError(
            f"radial marker {offset + 1} begin/end plane mismatch"
        )
    require_call_markers(
        f"radial marker {offset + 1}",
        begin_position,
        end_position,
        global_index,
    )


def terminal_signature(audit: AxialTerminal) -> tuple[object, ...]:
    """Return all terminal fields except its context-specific index."""

    return (
        audit.outer_iterations,
        audit.inner_iterations,
        audit.keff,
        audit.eext,
        audit.epsout,
        audit.eunk,
        audit.epsunk,
        audit.einr,
        audit.epsinr,
        audit.first_unconverged_group,
        audit.inner_state,
        audit.groups,
    )


axial_global_indices = [3 + 4 * state for state in expected_axial_states]
global_axial_terminals = [flu_terminals[index] for index in axial_global_indices]
rank_matches = list(
    re.finditer(
        r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
        r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
        text,
    )
)
actual_ranks = [tuple(int(value) for value in match.groups()) for match in rank_matches]
if actual_ranks != [(1, 1, 3)] * len(expected_axial_states):
    raise AssertionError(
        "Level-5 axial solves did not all retain the selected rank one: "
        f"{actual_ranks}"
    )
for state, global_index in enumerate(axial_global_indices):
    previous_flu_end = flu_module_ends[global_index - 1].end()
    if not (
        previous_flu_end
        < rank_matches[state].start()
        < axial_begins[state][1]
    ):
        raise AssertionError(
            f"rank-one audit is not bound to axial state {state}"
        )
    require_call_markers(
        f"axial state {state}",
        axial_begins[state][1],
        axial_ends[state][1],
        global_index,
    )
if [terminal_signature(audit) for audit in global_axial_terminals] != [
    terminal_signature(audit) for audit in axial_terminals
]:
    raise AssertionError(
        "explicit axial scopes disagree with calls 4/8/12/16/20/24/28"
    )

nonstrict_terminals = [
    (label, audit)
    for label, audit in zip(flu_call_labels, flu_terminals)
    if not audit.inner_strict
]

outer_residuals = [
    (int(index), *(float(value) for value in values))
    for index, *values in re.findall(
        rf"LEVEL5-RESIDUAL\s+(\d+)\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if [item[0] for item in outer_residuals] != list(range(1, last_state + 1)):
    raise AssertionError(
        "outer-residual history must cover every completed return exactly: "
        f"{outer_residuals}"
    )
for residual in outer_residuals:
    if any(not math.isfinite(value) or value < 0.0 for value in residual[1:]):
        raise AssertionError(f"invalid outer residual: {residual}")

module_residuals = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOCONV RRHO/RLEAK/RPHI\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(module_residuals) != completed_returns:
    raise AssertionError(
        f"expected {completed_returns} SPOCONV records, got {module_residuals}"
    )
for echoed, module in zip(outer_residuals, module_residuals):
    if any(
        not math.isclose(value, printed, rel_tol=6.0e-6, abs_tol=1.0e-15)
        for value, printed in zip(echoed[1:], module)
    ):
        raise AssertionError(
            f"LEVEL5/SPOCONV residual mismatch: {echoed}, {module}"
        )

phi_primitives = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOCONV PHI DOT/NC2/NP2/RES2/SCALE\s+"
        rf"{number}\s+{number}\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(phi_primitives) != completed_returns:
    raise AssertionError(
        f"expected {completed_returns} primitive R_phi records, "
        f"got {phi_primitives}"
    )
for residual, primitive in zip(outer_residuals, phi_primitives):
    dot_cp, norm_current2, norm_previous2, residual2, scale = primitive
    if (
        any(not math.isfinite(value) for value in primitive)
        or norm_current2 <= 0.0
        or norm_previous2 <= 0.0
        or residual2 < 0.0
    ):
        raise AssertionError(f"invalid primitive R_phi record: {primitive}")
    expected_scale = dot_cp / norm_previous2
    expected_phi = math.sqrt(residual2 / norm_current2)
    if not math.isclose(scale, expected_scale, rel_tol=2.0e-14, abs_tol=1.0e-15):
        raise AssertionError(
            f"global least-squares flux scale is inconsistent: "
            f"{scale}, expected {expected_scale}"
        )
    if not math.isclose(
        residual[3], expected_phi, rel_tol=8.0e-6, abs_tol=1.0e-14
    ):
        raise AssertionError(
            f"independent R_phi reconstruction failed: "
            f"{residual[3]}, expected {expected_phi}"
        )

checkpoints = [
    int(value) for value in re.findall(r"LEVEL5-CHECKPOINT\s+(\d+)", text)
]
iteration_begins = [
    int(value) for value in re.findall(r"LEVEL5-ITER-BEGIN\s+(\d+)", text)
]
iteration_ends = [
    int(value) for value in re.findall(r"LEVEL5-ITER-END\s+(\d+)", text)
]
completion = [
    int(value)
    for value in re.findall(r">\|LEVEL5-UNRELAXED-COMPLETE\s+(\d+)", text)
]
if checkpoints != list(range(last_state + 1)):
    raise AssertionError(
        f"checkpoint history does not match completed states: {checkpoints}"
    )
if iteration_ends != list(range(1, last_state + 1)):
    raise AssertionError(
        f"completed iteration history does not match states: {iteration_ends}"
    )
if completion != [last_state]:
    raise AssertionError(
        "formal Level-5 must complete exactly at its last state: "
        f"states={last_state}, completion={completion}"
    )
if iteration_begins != list(range(1, last_state + 1)):
    raise AssertionError(
        f"iteration begin history does not match states: {iteration_begins}"
    )
audit_count = len(states)

for index, keff, global_balance, group_balance, leakage_change in states:
    values = (keff, global_balance, group_balance, leakage_change)
    if any(not math.isfinite(value) for value in values):
        raise AssertionError(f"non-finite state {index}: {values}")
    if keff <= 0.0:
        raise AssertionError(f"invalid k-effective at state {index}: {keff}")
    if global_balance < 0.0 or group_balance < 0.0:
        raise AssertionError(
            f"invalid balance diagnostic at state {index}: "
            f"{global_balance}, {group_balance}"
        )
    if leakage_change < 0.0:
        raise AssertionError(
            f"invalid leakage change at state {index}: {leakage_change}"
        )

refresh = [
    (int(plane), float(response), float(balance))
    for plane, response, balance in re.findall(
        rf"SPOT-REFRESH-FS-RESULT\s+(\d+)\s+{number}\s+{number}", text
    )
]
if len(refresh) != 3 * completed_returns:
    raise AssertionError(
        f"expected {3 * completed_returns} radial updates, got {refresh}"
    )
for offset in range(0, len(refresh), 3):
    block = refresh[offset : offset + 3]
    if [item[0] for item in block] != [1, 2, 3]:
        raise AssertionError(f"radial update is not synchronous by plane: {block}")
    if any(
        not math.isfinite(response)
        or response < 0.0
        or not math.isfinite(balance)
        or balance < 0.0
        for _, response, balance in block
    ):
        raise AssertionError(f"invalid radial fixed-source update: {block}")

direct_updates = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOLEAK DIRECT ERROR/MIN/MAX\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(direct_updates) != len(states):
    raise AssertionError(
        f"expected {len(states)} direct leakage updates, got {direct_updates}"
    )
if any(
    abs(state[4] - update[0]) > 5.0e-9
    for state, update in zip(states, direct_updates)
):
    raise AssertionError(
        f"state/update leakage diagnostics disagree: {states}, {direct_updates}"
    )

# Independently reconstruct R_rho and R_leak from primitive values printed by
# SPOLEAK.  This catches a same-state archive or a mistaken normalization even
# if SPOCONV's stored records and its own summary line agree with each other.
iteration_keff = [
    float(value) for value in re.findall(rf"SPOLEAK ITER K\s+{number}", text)
]
if len(iteration_keff) != len(states):
    raise AssertionError(
        f"expected {len(states)} primitive iteration-k records, "
        f"got {iteration_keff}"
    )
if any(not math.isfinite(value) or value <= 0.0 for value in iteration_keff):
    raise AssertionError(f"invalid primitive iteration k values: {iteration_keff}")
for audit, state, primitive in zip(axial_terminals, states, iteration_keff):
    if as_single(audit.keff) != primitive:
        raise AssertionError(
            "terminal/stored iteration-k mismatch: "
            f"{audit.keff}, {primitive}"
        )
    if state[1] != as_echo_real(primitive):
        raise AssertionError(
            f"state/primitive iteration-k mismatch: {state[1]}, {primitive}"
        )

for offset, (_, residual_rho, residual_leak, _) in enumerate(
    outer_residuals, start=1
):
    expected_rho = abs(
        1.0 / iteration_keff[offset] - 1.0 / iteration_keff[offset - 1]
    )
    previous_update = direct_updates[offset - 1]
    current_update = direct_updates[offset]
    leak_scale = max(
        abs(previous_update[1]),
        abs(previous_update[2]),
        abs(current_update[1]),
        abs(current_update[2]),
    )
    if leak_scale == 0.0:
        expected_leak = 0.0
    else:
        expected_leak = current_update[0] / leak_scale
    if not math.isclose(
        residual_rho, expected_rho, rel_tol=8.0e-6, abs_tol=1.0e-14
    ):
        raise AssertionError(
            f"independent R_rho reconstruction failed at return {offset}: "
            f"{residual_rho}, expected {expected_rho}"
        )
    if not math.isclose(
        residual_leak, expected_leak, rel_tol=8.0e-6, abs_tol=1.0e-14
    ):
        raise AssertionError(
            f"independent R_leak reconstruction failed at return {offset}: "
            f"{residual_leak}, expected {expected_leak}"
        )

phi_audits = [
    (
        float(minimum),
        float(maximum),
        float(worst_ratio),
        int(nonpositive),
        int(group),
        int(region),
    )
    for minimum, maximum, worst_ratio, nonpositive, group, region in re.findall(
        rf"SPOGBAL PHI MIN/MAX/WORST-RATIO NONPOS/WORST-G/WORST-R\s+"
        rf"{number}\s+{number}\s+{number}\s+(\d+)\s+(\d+)\s+(\d+)",
        text,
    )
]
if len(phi_audits) != audit_count:
    raise AssertionError(
        f"expected {audit_count} axial positivity audits, got {phi_audits}"
    )
for audit in phi_audits:
    minimum, maximum, worst_ratio, nonpositive, group, region = audit
    if (
        any(not math.isfinite(value) for value in audit[:3])
        or maximum <= 0.0
        or nonpositive < 0
        or group <= 0
        or region <= 0
    ):
        raise AssertionError(f"invalid axial positivity audit: {audit}")
global_min_locations = [
    (float(minimum), int(group), int(region))
    for minimum, group, region in re.findall(
        rf"SPOGBAL PHI GLOBAL-MIN G/R\s+{number}\s+(\d+)\s+(\d+)",
        text,
    )
]
if len(global_min_locations) != audit_count:
    raise AssertionError(
        f"expected {audit_count} global-minimum locations, "
        f"got {global_min_locations}"
    )
if any(
    not math.isfinite(minimum) or group <= 0 or region <= 0
    for minimum, group, region in global_min_locations
):
    raise AssertionError(f"invalid global-minimum locations: {global_min_locations}")

dominant_negative_groups = [
    (int(group), *(float(value) for value in values))
    for group, *values in re.findall(
        rf"SPOGBAL PHI DOM-NEG G/NEG-MASS/GROUP-MASS/GROUP-NEG\s+"
        rf"(\d+)\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(dominant_negative_groups) != audit_count:
    raise AssertionError(
        f"expected {audit_count} dominant-negative-group audits, "
        f"got {dominant_negative_groups}"
    )
for audit in dominant_negative_groups:
    group, negative_weight, group_weight, within_group = audit
    if (
        group <= 0
        or any(
            not math.isfinite(value) or not 0.0 <= value <= 1.0
            for value in audit[1:]
        )
        or negative_weight > group_weight * 1.0001 + 1.0e-15
    ):
        raise AssertionError(f"invalid dominant-negative-group audit: {audit}")

minimum_cell_balances = [
    (*(float(value) for value in values), int(group), int(region))
    for *values, group, region in re.findall(
        rf"SPOGBAL PHI MIN-CELL RES/SCALE/REL G/R\s+"
        rf"{number}\s+{number}\s+{number}\s+(\d+)\s+(\d+)",
        text,
    )
]
if len(minimum_cell_balances) != audit_count:
    raise AssertionError(
        f"expected {audit_count} minimum-cell balance audits, "
        f"got {minimum_cell_balances}"
    )
for residual, scale, relative, group, region in minimum_cell_balances:
    if (
        any(not math.isfinite(value) for value in (residual, scale, relative))
        or scale < 0.0
        or relative < 0.0
        or relative > 1.0001
        or group <= 0
        or region <= 0
    ):
        raise AssertionError(
            f"invalid minimum-cell balance audit: "
            f"{(residual, scale, relative, group, region)}"
        )
    if scale == 0.0:
        if residual != 0.0 or relative != 0.0:
            raise AssertionError("zero-scale minimum cell has a nonzero residual")
    elif not math.isclose(
        relative, abs(residual) / scale, rel_tol=2.0e-5, abs_tol=1.0e-12
    ):
        raise AssertionError(
            f"minimum-cell relative residual is inconsistent: "
            f"{(residual, scale, relative)}"
        )
for location, cell in zip(global_min_locations, minimum_cell_balances):
    if location[1:] != cell[3:]:
        raise AssertionError(
            f"global-minimum/cell location mismatch: {location}, {cell}"
        )
for phi_audit, location in zip(phi_audits, global_min_locations):
    if phi_audit[0] != location[0]:
        raise AssertionError(
            f"global-minimum value mismatch: {phi_audit}, {location}"
        )
    if (phi_audit[0] <= 0.0) != (phi_audit[3] > 0):
        raise AssertionError(
            f"minimum sign/nonpositive count mismatch: {phi_audit}"
        )

negative_cell_balances = [
    (float(absolute), float(relative), *(int(value) for value in locations))
    for absolute, relative, *locations in re.findall(
        rf"SPOGBAL PHI NONPOS-CELL MAX-ABS/TOTAL MAX-REL AG/AR/RG/RR\s+"
        rf"{number}\s+{number}\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
        text,
    )
]
if len(negative_cell_balances) != audit_count:
    raise AssertionError(
        f"expected {audit_count} negative-cell balance audits, "
        f"got {negative_cell_balances}"
    )
for phi_audit, cell_audit in zip(phi_audits, negative_cell_balances):
    absolute, relative, *locations = cell_audit
    if (
        not math.isfinite(absolute)
        or not math.isfinite(relative)
        or absolute < 0.0
        or relative < 0.0
        or relative > 1.0001
    ):
        raise AssertionError(f"invalid negative-cell balance audit: {cell_audit}")
    if phi_audit[3] == 0 and (absolute != 0.0 or relative != 0.0 or any(locations)):
        raise AssertionError(
            f"negative-cell audit exists without nonpositive flux: {cell_audit}"
        )
    if phi_audit[3] > 0 and any(location <= 0 for location in locations[:2]):
        raise AssertionError(
            f"negative-cell audit lacks a valid location: {cell_audit}"
        )
    if relative > 0.0 and any(location <= 0 for location in locations[2:]):
        raise AssertionError(
            f"relative nonpositive-cell audit lacks a valid location: {cell_audit}"
        )

balance_audits = [
    (int(group), *(float(value) for value in values))
    for group, *values in re.findall(
        rf"SPOGBAL WORST-GROUP SIGNED/CELL/AXIAL/SCALE/WEIGHT\s+"
        rf"(\d+)\s+{number}\s+{number}\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(balance_audits) != audit_count:
    raise AssertionError(
        f"expected {audit_count} weighted group-balance audits, got {balance_audits}"
    )
for audit in balance_audits:
    group, signed, cell, axial, scale, weight = audit
    if (
        group <= 0
        or any(not math.isfinite(value) for value in audit[1:])
        or scale <= 0.0
        or not 0.0 <= weight <= 1.0
    ):
        raise AssertionError(f"invalid weighted group-balance audit: {audit}")

absolute_group_balance = [
    (int(group), float(residual), float(normalized), float(scale))
    for group, residual, normalized, scale in re.findall(
        rf"SPOGBAL MAX-ABS-GROUP RES/TOTAL-SCALE/GROUP-SCALE\s+"
        rf"(\d+)\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(absolute_group_balance) != audit_count:
    raise AssertionError(
        f"expected {audit_count} absolute group-balance audits, "
        f"got {absolute_group_balance}"
    )
if any(
    group <= 0
    or any(not math.isfinite(value) or value < 0.0 for value in values)
    for group, *values in absolute_group_balance
):
    raise AssertionError(f"invalid absolute group balances: {absolute_group_balance}")

sum_absolute_group_balance = [
    (float(residual), float(normalized))
    for residual, normalized in re.findall(
        rf"SPOGBAL SUM-ABS-GROUP/TOTAL-SCALE\s+{number}\s+{number}",
        text,
    )
]
if len(sum_absolute_group_balance) != audit_count:
    raise AssertionError(
        f"expected {audit_count} summed absolute group-balance audits, "
        f"got {sum_absolute_group_balance}"
    )
if any(
    any(not math.isfinite(value) or value < 0.0 for value in audit)
    for audit in sum_absolute_group_balance
):
    raise AssertionError(
        f"invalid summed absolute group balances: {sum_absolute_group_balance}"
    )
if any(
    maximum[2] > summed[1] * 1.0001 + 1.0e-15
    for maximum, summed in zip(absolute_group_balance, sum_absolute_group_balance)
):
    raise AssertionError(
        "maximum absolute group residual exceeds the summed absolute residual"
    )

telescope_audits = [
    (float(residual), float(normalized))
    for residual, normalized in re.findall(
        rf"SPOGBAL CELL-TELESCOPE/TOTAL-SCALE\s+{number}\s+{number}",
        text,
    )
]
if len(telescope_audits) != audit_count:
    raise AssertionError(
        f"expected {audit_count} cell-telescoping audits, got {telescope_audits}"
    )
if any(
    any(not math.isfinite(value) or value < 0.0 for value in audit)
    for audit in telescope_audits
):
    raise AssertionError(f"invalid cell-telescoping audits: {telescope_audits}")

mass_audits = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOGBAL PHI NEG-MASS/WORST-GROUP-MASS/WORST-GROUP-NEG\s+"
        rf"{number}\s+{number}\s+{number}",
        text,
    )
]
if len(mass_audits) != audit_count:
    raise AssertionError(
        f"expected {audit_count} flux-mass audits, got {mass_audits}"
    )
if any(
    any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in audit)
    for audit in mass_audits
):
    raise AssertionError(f"invalid flux-mass audits: {mass_audits}")
for dominant, total in zip(dominant_negative_groups, mass_audits):
    _, negative_weight, group_weight, within_group = dominant
    if not math.isclose(
        negative_weight,
        group_weight * within_group,
        rel_tol=3.0e-5,
        abs_tol=1.0e-15,
    ):
        raise AssertionError(f"dominant negative-group identity failed: {dominant}")
    if negative_weight > total[0] * 1.0001 + 1.0e-15:
        raise AssertionError(
            f"dominant negative group exceeds total negative mass: "
            f"{dominant}, {total}"
        )
    if total[1] * total[2] > total[0] * 1.0001 + 1.0e-15:
        raise AssertionError(
            f"worst-ratio group exceeds total negative mass: {total}"
        )

removal_audits = [
    (float(value), int(snapshot), int(group), int(mixture))
    for value, snapshot, group, mixture in re.findall(
        rf"SPOASM: min effective removal=\s*{number}\s+"
        rf"at snapshot/group/mixture=\s*(\d+)\s+(\d+)\s+(\d+)",
        text,
    )
]
if len(removal_audits) != audit_count:
    raise AssertionError(
        f"expected {audit_count} effective-removal audits, got {removal_audits}"
    )
if any(
    not math.isfinite(value)
    or value <= 0.0
    or min(snapshot, group, mixture) <= 0
    for value, snapshot, group, mixture in removal_audits
):
    raise AssertionError(
        f"radial operator lost positive effective removal: {removal_audits}"
    )

global_balance_sequence = [state[2] for state in states]
if any(
    global_balance > summed[1] * 1.0001 + 1.0e-15
    for global_balance, summed in zip(
        global_balance_sequence, sum_absolute_group_balance
    )
):
    raise AssertionError(
        "signed global residual exceeds the sum of absolute group residuals"
    )

projection_matches = re.findall(
    rf"SPOPROJ INVALID G/SNAP/REG AVG/MIN/MAX/REL\s+"
    rf"(\d+)\s+(\d+)\s+(\d+)\s+{number}\s+{number}\s+{number}\s+{number}",
    text,
)
if projection_matches:
    raise AssertionError(
        "formal Level-5 contains a rejected projection diagnostic: "
        f"{projection_matches}"
    )
termination_text = (
    f"diagnostic horizon reached at state {last_state} without projection "
    "rejection (this is not a convergence proof)"
)

k_values = [state[1] for state in states]
k_changes = [abs(new - old) for old, new in zip(k_values, k_values[1:])]
leakage_changes = [state[4] for state in states]
plane_max = [
    max(response for _, response, _ in refresh[offset : offset + 3])
    for offset in range(0, len(refresh), 3)
]

first_nonpositive = next(
    (index for index, audit in enumerate(phi_audits) if audit[3] > 0), None
)
dk_text = "/".join(f"{value:.3e}" for value in k_changes) or "none"
plane_text = "/".join(f"{value:.3e}" for value in plane_max) or "none"
residual_text = (
    "/".join(
        f"({rho:.3e},{leak:.3e},{phi:.3e})"
        for _, rho, leak, phi in outer_residuals
    )
    or "none"
)
last_residual_max = max(outer_residuals[-1][1:]) if outer_residuals else math.inf
residual_gate = last_residual_max <= expected_solver_epsilon
if nonstrict_terminals:
    details = "; ".join(
        f"{label}: STATE={audit.inner_state}, "
        f"EINR/EPSINR={audit.einr:.8e}/{audit.epsinr:.8e}, "
        f"IGDEB/NGRP={audit.first_unconverged_group}/{audit.groups}"
        for label, audit in nonstrict_terminals
    )
    raise AssertionError(
        "formal Level-5 FLU terminal inner controls are not all strict "
        f"({len(flu_terminals) - len(nonstrict_terminals)}/"
        f"{len(flu_terminals)}): {details}"
    )
print(
    "LEVEL5 EVIDENCE CHECK PASS (COUPLED SOLUTION NOT ACCEPTED): "
    "selected rank=1; solver eps=5.0e-7; "
    "direct map has no relaxation coefficient; axial terminal gates="
    + f"STRICT {len(axial_terminals)}/{len(axial_terminals)}"
    + "; all FLU terminal gates="
    + f"STRICT {len(flu_terminals)}/{len(flu_terminals)}"
    + "; axial outer iterations="
    + "/".join(str(audit.outer_iterations) for audit in axial_terminals)
    + "; axial inner iterations="
    + "/".join(str(audit.inner_iterations) for audit in axial_terminals)
    + "; k="
    + " -> ".join(f"{value:.8f}" for value in k_values)
    + "; |dk|=" + dk_text
    + "; dL1="
    + "/".join(f"{value:.3e}" for value in leakage_changes)
    + "; max plane response=" + plane_text
    + "; outer residuals (rho,LEAK1D,radial-flux shape)=" + residual_text
    + "; final coupled-residual gate="
    + ("MET" if residual_gate else "NOT MET")
    + f" (max={last_residual_max:.3e}, required<={expected_solver_epsilon:.1e})"
    + "; max global balance="
    + f"{max(state[2] for state in states):.3e}"
    + "; max group balance="
    + f"{max(state[3] for state in states):.3e}"
    + f"; last completed state={last_state}"
    + "; " + termination_text
    + f"; first nonpositive state={first_nonpositive}"
    + f"; volume-weighted negative L1 fraction={mass_audits[-1][0]:.3e}"
    + f" (worst-relative-group L1 weight={mass_audits[-1][1]:.3e})"
    + "; max absolute group balance="
    + f"{max(item[2] for item in absolute_group_balance):.3e}"
    + "; summed absolute group balance="
    + f"{max(item[1] for item in sum_absolute_group_balance):.3e}"
    + "; max cell-telescoping error="
    + f"{max(item[1] for item in telescope_audits):.3e}"
    + f"; min effective removal={min(item[0] for item in removal_audits):.3e}"
    + "; last global-min g/r="
    + f"{global_min_locations[-1][1]}/{global_min_locations[-1][2]}"
    + f"; last dominant-negative g={dominant_negative_groups[-1][0]}"
    + "; last min-cell local-relative residual="
    + f"{minimum_cell_balances[-1][2]:.3e}"
    + "; last max-nonpositive-cell local-relative residual="
    + f"{negative_cell_balances[-1][1]:.3e}"
)
