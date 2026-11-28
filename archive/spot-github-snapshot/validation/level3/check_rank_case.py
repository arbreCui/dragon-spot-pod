#!/usr/bin/env python3
"""Check one explicit-tolerance SPOD rank-screening run."""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

from rank_case_contract import audit_rank_case


if len(sys.argv) != 3:
    raise SystemExit("usage: check_rank_case.py LOG EXPECTED_EPSILON")

text = Path(sys.argv[1]).read_text(errors="replace")
expected_epsilon = float(sys.argv[2])
number = r"([-+0-9.Ee]+)"
terminals = audit_rank_case(text, expected_epsilon)

if "CONVERGENCE NOT REACHED" in text:
    raise AssertionError("a rank-screening FLU solve reached its iteration limit")
if not re.search(
    rf">\|RANK-TOL-COMPLETE\s+{number}\s+{number}\s+{number}", text
):
    raise AssertionError("rank-screening run did not complete")

control = re.search(
    rf"RANK-TOL-SOLVER-EPS-OUT/UNK/THER\s+"
    rf"{number}\s+{number}\s+{number}",
    text,
)
if not control:
    raise AssertionError("missing explicit rank-screening FLU controls")
controls = tuple(float(value) for value in control.groups())
if controls != (expected_epsilon,) * 3:
    raise AssertionError(f"unexpected FLU controls: {controls}")

records = [
    (int(rank), float(k), float(minimum), float(ratio), int(nonpositive))
    for rank, k, minimum, ratio, nonpositive in re.findall(
        rf"RANK-TOL-RESULT\s+(\d+)\s+{number}\s+{number}\s+{number}\s+(\d+)",
        text,
    )
]
if len(records) != 3:
    raise AssertionError(f"expected exactly three rank results: {records}")
if [record[0] for record in records] != [1, 2, 3]:
    raise AssertionError(f"expected rank 1/2/3 results: {records}")
for record in records:
    rank, k, minimum, ratio, nonpositive = record
    if (
        not math.isfinite(k)
        or k <= 0.0
        or not math.isfinite(minimum)
        or not math.isfinite(ratio)
        or minimum <= 0.0
        or ratio <= 0.0
        or nonpositive != 0
    ):
        raise AssertionError(f"invalid rank-{rank} solution: {record}")

actual_ranks = [
    (int(minimum), int(maximum), int(snapshots))
    for minimum, maximum, snapshots in re.findall(
        r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
        r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
        text,
    )
]
if actual_ranks != [(1, 1, 3), (2, 2, 3), (3, 3, 3)]:
    raise AssertionError(
        "requested rank labels do not match the retained groupwise ranks: "
        f"{actual_ranks}"
    )

spectra = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOPOD: singular values\s+{number}\s+{number}\s+{number}", text
    )
]
group_records = [
    (int(group), int(modes), int(numerical_rank))
    for group, modes, numerical_rank in re.findall(
        r"SPOPOD: group\s+(\d+) modes=\s*(\d+)/\s*(\d+)", text
    )
]
if group_records != [(group, 3, 3) for group in range(1, 371)]:
    raise AssertionError(
        "full-rank POD group spectrum is incomplete or mislabelled"
    )
if len(spectra) != 370:
    raise AssertionError(f"expected 370 three-value POD spectra, got {len(spectra)}")
if any(
    any(not math.isfinite(value) or value < 0.0 for value in spectrum)
    or not spectrum[0] >= spectrum[1] >= spectrum[2]
    for spectrum in spectra
):
    raise AssertionError("invalid or unordered POD singular values")

print(
    "RANK TOLERANCE CASE PASS: eps="
    f"{expected_epsilon:.1e}; k="
    + "/".join(f"{record[1]:.8f}" for record in records)
    + "; strict FLU terminals=6/6; outer iterations="
    + "/".join(str(terminal.outer_iterations) for terminal in terminals)
    + "; all three frozen-radial fields are positive; POD spectra=370"
)
