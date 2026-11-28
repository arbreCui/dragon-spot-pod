#!/usr/bin/env python3
"""Validate and summarize the Level-5 fission-source consistency audit."""

import math
import re
import sys
from pathlib import Path


text = Path(sys.argv[1]).read_text(errors="replace")
if "CONVERGENCE NOT REACHED" in text:
    raise AssertionError("a source-audit FLU solve reached its iteration limit")
if "XABORT" in text or not re.search(
    r">\|LEVEL5-SOURCE-AUDIT-COMPLETE", text
):
    raise AssertionError("source-consistency audit did not complete")

number = r"([-+0-9.Ee]+)"
expected_solver_epsilon = 5.0e-7
control = re.findall(
    rf"LEVEL5-SOURCE-SOLVER-EPS-OUT/UNK/THER\s+"
    rf"{number}\s+{number}\s+{number}",
    text,
)
if len(control) != 1:
    raise AssertionError(f"expected one source-audit solver control: {control}")
control = tuple(float(value) for value in control[0])
if control != (expected_solver_epsilon,) * 3:
    raise AssertionError(f"unexpected source-audit FLU controls: {control}")
selected_rank = [
    int(value)
    for value in re.findall(r"LEVEL5-SOURCE-SELECTED-RANK\s+(\d+)", text)
]
if selected_rank != [1]:
    raise AssertionError(f"unexpected source-audit selected rank: {selected_rank}")
actual_ranks = [
    (int(minimum), int(maximum), int(snapshots))
    for minimum, maximum, snapshots in re.findall(
        r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
        r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
        text,
    )
]
if actual_ranks != [(1, 1, 3)]:
    raise AssertionError(
        f"source audit did not retain selected rank one: {actual_ranks}"
    )

values = [
    (int(snapshot), float(l2), float(maximum))
    for snapshot, l2, maximum in re.findall(
        rf"SPOFDEV SNAP/L2/MAX\s+(\d+)\s+{number}\s+{number}", text
    )
]
if [item[0] for item in values] != [1, 2, 3, 1, 2, 3]:
    raise AssertionError(f"expected pre/post source audits: {values}")
if any(
    not math.isfinite(l2)
    or l2 < 0.0
    or not math.isfinite(maximum)
    or maximum < 0.0
    for _, l2, maximum in values
):
    raise AssertionError(f"invalid source deviations: {values}")
pre = values[:3]
post = values[3:]
if max(l2 for _, l2, _ in post) > expected_solver_epsilon:
    raise AssertionError(f"global-to-plane projection is not exact: {post}")

balance = re.search(
    rf"SPOGBAL GLOBAL/MAX-GROUP\s+{number}\s+{number}", text
)
if not balance:
    raise AssertionError("missing global balance audit")
global_balance = float(balance.group(1))
if not math.isfinite(global_balance) or global_balance < 0.0:
    raise AssertionError(f"invalid global balance diagnostic: {global_balance}")

print(
    "LEVEL5 SOURCE AUDIT PASS: selected rank=1; solver eps=5.0e-7; "
    "pre-projection Fphi L2="
    + "/".join(f"{l2:.4e}" for _, l2, _ in pre)
    + "; post="
    + "/".join(f"{l2:.2e}" for _, l2, _ in post)
    + "; pre max="
    + "/".join(f"{maximum:.4e}" for _, _, maximum in pre)
    + f"; global balance={global_balance:.3e}"
)
