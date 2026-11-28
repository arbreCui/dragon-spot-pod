#!/usr/bin/env python3
"""Validate the fresh one-shot rank-1 Galerkin-SPOD baseline."""

from __future__ import annotations

import math
from pathlib import Path
import re
import sys

from rank_case_contract import (
    NUMBER,
    as_echo_real,
    as_float,
    build_terminal,
    reject_failed_or_truncated_log,
    runtime_records,
    terminal_records,
)


if len(sys.argv) != 2:
    raise SystemExit("usage: check_level3_oneshot.py LEVEL3_LOG")

text = Path(sys.argv[1]).read_text(errors="replace")
records = runtime_records(text)


def one_runtime(pattern: str, description: str) -> tuple[re.Match[str], int]:
    compiled = re.compile(pattern)
    matches = [
        (match, position)
        for payload, position in records
        if (match := compiled.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(
            f"expected one {description}, found {len(matches)}"
        )
    return matches[0]


completion, completion_position = one_runtime(
    rf"LEVEL3-ONESHOT-COMPLETE\s+({NUMBER})",
    "one-shot completion marker",
)
reject_failed_or_truncated_log(text, completion_position)

for module in ("SPOLEAK:", "SPOFSRC:", "SPOPROJ:", "SPOCONV:"):
    if re.search(
        rf"^->@BEGIN MODULE : {re.escape(module)}[ \t]*$",
        text,
        re.MULTILINE,
    ):
        raise AssertionError(f"one-shot log executed forbidden {module}")
for marker in ("SPOT-REFRESH", "LEVEL3-LEAK1D", "LEVEL3-R1-RETURN"):
    if marker in text:
        raise AssertionError(f"one-shot log contains feedback marker {marker}")

control, _ = one_runtime(
    rf"LEVEL3-ONESHOT-SOLVER-EPS-OUT/UNK/THER\s+"
    rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})",
    "explicit solver controls",
)
solver_tolerances = tuple(as_float(value) for value in control.groups())
if any(
    not math.isfinite(value)
    or not math.isclose(value, 5.0e-7, rel_tol=0.0, abs_tol=1.0e-15)
    for value in solver_tolerances
):
    raise AssertionError(f"unexpected solver controls: {solver_tolerances}")

balance_limit_record, _ = one_runtime(
    rf"LEVEL3-ONESHOT-BALANCE-LIMIT\s+({NUMBER})",
    "predeclared balance limit",
)
balance_limit = as_float(balance_limit_record.group(1))
if not math.isclose(balance_limit, 5.0e-4, rel_tol=0.0, abs_tol=1.0e-15):
    raise AssertionError(f"unexpected balance limit: {balance_limit}")

module_begins = list(
    re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
)
module_ends = list(
    re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE)
)
outer_records, inner_records = terminal_records(text)
counts = (
    len(module_begins),
    len(module_ends),
    len(outer_records),
    len(inner_records),
)
if counts != (4, 4, 4, 4):
    raise AssertionError(
        "one-shot Level 3 requires three snapshot solves and one axial "
        f"solve, found {counts}"
    )

labels = [
    "snapshot 1 (650 C)",
    "snapshot 2 (750 C)",
    "snapshot 3 (850 C)",
    "rank-1 axial eigenproblem",
]
terminals = []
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
        raise AssertionError(f"{label} lacks one strict terminal pair")
    terminals.append(
        build_terminal(
            outer[0], inner[0], label, solver_tolerances[0], expected_maxout=500
        )
    )


def indexed_runtime(label: str) -> list[tuple[int, int]]:
    pattern = re.compile(rf"{re.escape(label)}\s+(\d+)")
    return [
        (int(match.group(1)), position)
        for payload, position in records
        if (match := pattern.fullmatch(payload))
    ]


def require_scope(begin_position: int, end_position: int, module_index: int) -> None:
    previous = module_ends[module_index - 1].end() if module_index else 0
    following = (
        module_begins[module_index + 1].start()
        if module_index + 1 < len(module_begins)
        else len(text)
    )
    if not (
        previous
        < begin_position
        < module_begins[module_index].start()
        < module_ends[module_index].end()
        < end_position
        < following
    ):
        raise AssertionError(f"invalid scope for {labels[module_index]}")


snapshot_begins = indexed_runtime("LEVEL3-ONESHOT-SNAPSHOT-BEGIN")
snapshot_ends = indexed_runtime("LEVEL3-ONESHOT-SNAPSHOT-END")
if [value for value, _ in snapshot_begins] != [1, 2, 3] or [
    value for value, _ in snapshot_ends
] != [1, 2, 3]:
    raise AssertionError("invalid one-shot snapshot marker sequence")
for index in range(3):
    require_scope(snapshot_begins[index][1], snapshot_ends[index][1], index)

axial_begin, axial_begin_position = one_runtime(
    r"LEVEL3-ONESHOT-AXIAL-BEGIN", "axial begin marker"
)
axial_end, axial_end_position = one_runtime(
    r"LEVEL3-ONESHOT-AXIAL-END", "axial end marker"
)
del axial_begin, axial_end
require_scope(axial_begin_position, axial_end_position, 3)

final_source_audit, final_source_audit_position = one_runtime(
    r"SPOD-FINAL-SOURCE-AUDIT\s+1",
    "final-state physical-source audit marker",
)
del final_source_audit
if not (
    module_ends[3].end()
    < final_source_audit_position
    < axial_end_position
):
    raise AssertionError(
        "final-state physical-source audit did not complete inside "
        "the axial solve after its FLU call"
    )

natural_snapshot = [
    (as_float(match.group(1)), as_float(match.group(2)), position)
    for payload, position in records
    if (
        match := re.fullmatch(
            rf"SpotSnapBld: snap K_TYPEK_radial =\s*({NUMBER})\s*"
            rf"\(T_comb=\s*({NUMBER}) C\)",
            payload,
        )
    )
]
if len(natural_snapshot) != 3:
    raise AssertionError(f"expected three snapshot eigenvalues: {natural_snapshot}")
for index, (snapshot_k, temperature, position) in enumerate(natural_snapshot):
    if temperature != (650.0, 750.0, 850.0)[index]:
        raise AssertionError(f"unexpected snapshot temperature: {temperature}")
    if not module_ends[index].end() < position < snapshot_ends[index][1]:
        raise AssertionError(f"snapshot {index + 1} result is outside its scope")
    if as_echo_real(terminals[index].keff) != snapshot_k:
        raise AssertionError(f"snapshot {index + 1} terminal/result k mismatch")

rank_records = [
    tuple(int(value) for value in match)
    for match in re.findall(
        r"SPOASM: modal ranks across\s+(\d+)\s+groups:\s+"
        r"min=\s*(\d+), max=\s*(\d+)\s+"
        r"\(snapshot count=\s*(\d+)\)",
        text,
    )
]
if rank_records != [(370, 1, 1, 3)]:
    raise AssertionError(f"unexpected modal rank record: {rank_records}")

k_marker, k_marker_position = one_runtime(
    rf"LEVEL3-R1-END\s+({NUMBER})", "rank-1 eigenvalue marker"
)
if not final_source_audit_position < axial_end_position < k_marker_position:
    raise AssertionError(
        "final-state physical-source audit must precede LEVEL3-R1-END"
    )
k_r1 = as_float(k_marker.group(1))
if not math.isfinite(k_r1) or k_r1 <= 0.0:
    raise AssertionError(f"invalid rank-1 eigenvalue: {k_r1}")
if as_echo_real(terminals[3].keff) != k_r1:
    raise AssertionError("axial terminal/result eigenvalues differ")
if as_float(completion.group(1)) != k_r1:
    raise AssertionError("completion/result eigenvalues differ")

solve_marker, _ = one_runtime(
    rf"SPOD-ONESHOT MODES=\s*1 K=\s*({NUMBER})",
    "SpotSolve one-shot marker",
)
if as_float(solve_marker.group(1)) != k_r1:
    raise AssertionError("SpotSolve/result eigenvalues differ")

balance, _ = one_runtime(
    rf"LEVEL3-ONESHOT-BALANCE\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})",
    "reconstructed and Galerkin balance marker",
)
global_balance, group_balance, modal_balance = (
    as_float(value) for value in balance.groups()
)
if (
    not math.isfinite(global_balance)
    or global_balance < 0.0
    or global_balance > balance_limit
    or not math.isfinite(group_balance)
    or group_balance < 0.0
    or not math.isfinite(modal_balance)
    or modal_balance < 0.0
    or modal_balance > balance_limit
):
    raise AssertionError(
        "invalid one-shot reconstructed/Galerkin balance: "
        f"global={global_balance}, physical-group={group_balance}, "
        f"Galerkin={modal_balance}, limit={balance_limit}"
    )

modal_records = re.findall(
    rf"SPOGBAL GALERKIN-MAX G/M/F SIGNED/RATIO\s+"
    rf"(\d+)\s+(\d+)\s+(\d+)\s+({NUMBER})\s+({NUMBER})",
    text,
)
if len(modal_records) != 1:
    raise AssertionError(f"expected one Galerkin residual record: {modal_records}")
modal_group, modal_mode, modal_floor, modal_signed, modal_reported = (
    int(modal_records[0][0]),
    int(modal_records[0][1]),
    int(modal_records[0][2]),
    as_float(modal_records[0][3]),
    as_float(modal_records[0][4]),
)
if not (1 <= modal_group <= 370 and modal_mode == 1 and 1 <= modal_floor <= 60):
    raise AssertionError(
        f"invalid worst Galerkin residual location: {modal_records[0]}"
    )
if not math.isclose(
    abs(modal_signed), modal_reported, rel_tol=5.0e-5, abs_tol=1.0e-12
):
    raise AssertionError("signed and absolute Galerkin residuals disagree")
if not math.isclose(
    modal_reported, modal_balance, rel_tol=5.0e-5, abs_tol=1.0e-12
):
    raise AssertionError("stored and printed Galerkin residuals disagree")

positivity, _ = one_runtime(
    rf"LEVEL3-ONESHOT-POS\s+({NUMBER})\s+({NUMBER})\s+(\d+)",
    "positivity marker",
)
minimum_flux = as_float(positivity.group(1))
flux_ratio = as_float(positivity.group(2))
nonpositive = int(positivity.group(3))
if (
    not math.isfinite(minimum_flux)
    or not math.isfinite(flux_ratio)
    or minimum_flux <= 0.0
    or flux_ratio <= 0.0
    or nonpositive != 0
):
    raise AssertionError(
        f"nonphysical reconstructed flux: {minimum_flux}, "
        f"{flux_ratio}, {nonpositive}"
    )

radial_balances = [
    as_float(value)
    for value in re.findall(
        rf"SPOASM: max normalized radial balance=\s*({NUMBER})", text
    )
]
if len(radial_balances) != 1 or not (
    math.isfinite(radial_balances[0])
    and 0.0 <= radial_balances[0] <= balance_limit
):
    raise AssertionError(f"invalid offline radial balance: {radial_balances}")

source_lags = [
    tuple(as_float(value) for value in match)
    for match in re.findall(
        rf"SPOASM: saved-RHS lag from q_final L2/max=\s*"
        rf"({NUMBER})\s+({NUMBER})",
        text,
    )
]
if len(source_lags) != 1 or any(
    not math.isfinite(value) or value < 0.0 or value > balance_limit
    for value in source_lags[0]
):
    raise AssertionError(f"invalid saved-RHS/q_final lag: {source_lags}")

rate_records = [
    tuple(as_float(value) for value in match)
    for match in re.findall(
        rf"SPORATE NU-FISSION-FRACTIONS\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})",
        text,
    )
]
if len(rate_records) != 1:
    raise AssertionError(f"expected one axial fission-rate record: {rate_records}")
fractions = rate_records[0]
if any(not math.isfinite(value) or value <= 0.0 for value in fractions):
    raise AssertionError(f"invalid axial fission fractions: {fractions}")
if abs(sum(fractions) - 1.0) > 1.0e-6:
    raise AssertionError(f"axial fission fractions do not sum to one: {fractions}")

print(
    "LEVEL3 ONESHOT PASS: "
    f"rank=1; k={k_r1:.8f}; strict FLU calls=4/4; "
    f"global/physical-group/Galerkin balance="
    f"{global_balance:.3e}/{group_balance:.3e}/{modal_balance:.3e}; "
    f"minimum flux={minimum_flux:.3e}; nonpositive cells={nonpositive}; "
    f"radial balance={radial_balances[0]:.3e}; "
    f"saved-RHS lag L2/max={source_lags[0][0]:.3e}/{source_lags[0][1]:.3e}; "
    f"axial nu-fission="
    + "/".join(f"{value:.9f}" for value in fractions)
)
