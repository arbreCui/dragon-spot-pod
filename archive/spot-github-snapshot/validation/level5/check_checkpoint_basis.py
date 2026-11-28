#!/usr/bin/env python3
"""Check the read-only rank-one/full-physical fixed-state diagnostic."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
import sys
from pathlib import Path


if len(sys.argv) != 3:
    raise SystemExit("usage: check_checkpoint_basis.py BASIS_LOG LEVEL5_LOG")

text = Path(sys.argv[1]).read_text(errors="replace")
main_text = Path(sys.argv[2]).read_text(errors="replace")
# CLE-2000 can wrap one ECHO record and insert a repeated source-line marker.
echo_text = re.sub(r"\|>\d{4}\s*\n>\|\s*", " ", text)
main_echo_text = re.sub(r"\|>\d{4}\s*\n>\|\s*", " ", main_text)
number = r"([-+0-9.Ee]+)"

if not re.search(r">\|LEVEL5-CHECKPOINT-BASIS-COMPLETE", text):
    raise AssertionError("checkpoint basis diagnostic did not complete")
if "kernel error" in text.lower() or "XABORT" in text:
    raise AssertionError("fixed-state basis diagnostic contains a solver failure")
if any(
    marker in text
    for marker in ("SPOT-REFRESH-FS-RESULT", "SPOPROJ:", "SPOT-FS-L2")
):
    raise AssertionError("fixed-state basis diagnostic performed a radial update")

# Require the executed call graph, not merely declarations in the input echo.
# This prevents a same-system zero comparison from being accepted as PHYS8.
executed_calls = {
    "rank-one FLU": r"<\|FLX1 := FLU: MACROLIB3 TRK_F SYS1 ::",
    "physical-8D FLU": r"<\|FLX8 := FLU: MACROLIB3 TRK_F SYS8 ::",
    "rank-one balance": r"<\|FLX1 := SPOGBAL: FLX1 TRK_F SYS1 :: ;",
    "physical-8D balance": r"<\|FLX8 := SPOGBAL: FLX8 TRK_F SYS8 :: ;",
    "axial comparison": r"<\|FLX1 := SPOCOMP: FLX1 FLX8 TRK_F :: ;",
    "rank-one induced leakage": r"<\|SNAP := SPOLEAK: SNAP FLX1 TRK_F ::",
    "physical-8D induced leakage": r"<\|SNAP := SPOLEAK: SNAP FLX8 TRK_F ::",
}
for call_label, pattern in executed_calls.items():
    count = len(re.findall(pattern, text))
    if count != 1:
        raise AssertionError(
            f"expected exactly one executed {call_label} call, found {count}"
        )

# FLU2DR intentionally emits the same warning line three times when its outer
# loop exhausts EXTE; the repetitions do not identify three separate controls.
# The complete physical-8D comparison is still a useful formal reachability
# result provided that exact triplet occurs only inside the second FLU call.
# It is never accepted as a physical distance comparison.
warning_marker = "*** FLU2DR: CONVERGENCE NOT REACHED ***"
warning_positions = [
    match.start() for match in re.finditer(re.escape(warning_marker), text)
]
if len(warning_positions) not in (0, 3):
    raise AssertionError(
        f"unexpected FLU2DR convergence-warning count: {warning_positions}"
    )
physical_call = re.search(
    r"<\|FLX8 := FLU: MACROLIB3 TRK_F SYS8 ::", text
)
if physical_call is None:
    raise AssertionError("missing executed physical-8D FLU call")
physical_end = re.search(
    r"->@END MODULE\s+: FLU:", text[physical_call.start() :]
)
if physical_end is None:
    raise AssertionError("missing physical-8D FLU module end")
physical_end_position = physical_call.start() + physical_end.end()
if warning_positions and not all(
    physical_call.start() < position < physical_end_position
    for position in warning_positions
):
    raise AssertionError(
        "FLU2DR convergence warning occurred outside the physical-8D solve"
    )
physical_reachable = not warning_positions
if text.count("SPOLEAK DIRECT ERROR/MIN/MAX") != 2:
    raise AssertionError("expected exactly two disposable induced-leakage audits")

mesh_records = re.findall(
    r">\|LEVEL5-BASIS-MESH-CELLS\s+(\d+)\s+(\d+)\s+(\d+)", text
)
if mesh_records != [("20", "20", "20")]:
    raise AssertionError(f"basis comparison must use the production mesh: {mesh_records}")

rank_match = re.search(
    r"SPOPHYS GROUPS/NREG2D OLD-RANK-MIN/MAX NEW-RANK\s+"
    r"(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
    text,
)
if not rank_match:
    raise AssertionError("missing SPOPHYS rank audit")
ngrp, nreg2d, rank_min, rank_max, rank_new = (
    int(value) for value in rank_match.groups()
)
if (ngrp, nreg2d, rank_min, rank_max, rank_new) != (370, 8, 1, 1, 8):
    raise AssertionError(f"unexpected fixed-state rank audit: {rank_match.groups()}")

selected_rank = [
    int(value)
    for value in re.findall(r"LEVEL5-BASIS-SELECTED-RANK\s+(\d+)", text)
]
if selected_rank != [1]:
    raise AssertionError(f"unexpected basis selected rank: {selected_rank}")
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
        f"basis baseline did not retain selected rank one: {actual_ranks}"
    )

invariant_match = re.search(
    rf"SPOPHYS MAX ORTHO/COMP/SNAPSHOT-EQUIV/EPS\s+"
    rf"{number}\s+{number}\s+{number}\s+{number}",
    text,
)
if not invariant_match:
    raise AssertionError("missing SPOPHYS basis invariants")
ortho_error, complete_error, reexpression_error, machine_epsilon = (
    float(value) for value in invariant_match.groups()
)
if any(
    not math.isfinite(value) or value < 0.0
    for value in (ortho_error, complete_error, reexpression_error)
):
    raise AssertionError(f"invalid SPOPHYS invariant: {invariant_match.groups()}")
if not math.isfinite(machine_epsilon) or machine_epsilon <= 0.0:
    raise AssertionError(f"invalid reported machine epsilon: {machine_epsilon}")
# gamma_n = n*u/(1-n*u) supplies a non-fitted, dimension-scaled arithmetic
# envelope for the weighted identity and completeness checks.  Because the
# coordinates themselves were stored in single precision before those dot
# products, it is not presented as a rigorous end-to-end forward-error bound.
# The retained-rank reconstruction is also re-expressed through stored
# single-precision coordinates; sqrt(u) is used only as an arithmetic sanity
# scale, not as a proof for that multi-step transformation.
gamma_n = nreg2d * machine_epsilon / (1.0 - nreg2d * machine_epsilon)
if max(ortho_error, complete_error) > gamma_n:
    raise AssertionError(
        "SPOPHYS identity/completeness invariants exceed the dimension-scaled "
        f"arithmetic envelope gamma_n={gamma_n}: {invariant_match.groups()}"
    )
if reexpression_error > math.sqrt(machine_epsilon):
    raise AssertionError(
        "SPOPHYS retained-rank reconstruction re-expression is not at the "
        f"machine-arithmetic scale: {reexpression_error}"
    )
if "SPOPHYS PRESERVE RADIAL-OP/XS EXACT" not in text:
    raise AssertionError("SPOPHYS did not confirm exact operator preservation")
if "SPOPHYS BASIS PHYSICAL-ID" not in text:
    raise AssertionError("SPOPHYS physical-basis marker is missing")

flu_match = re.search(
    rf"LEVEL5-BASIS-SOLVER-EPS-OUT/UNK/THER\s+"
    rf"{number}\s+{number}\s+{number}",
    echo_text,
)
if not flu_match:
    raise AssertionError("missing fixed-state FLU convergence inputs")
flu_tolerances = tuple(float(value) for value in flu_match.groups())
if any(not math.isfinite(value) or value <= 0.0 for value in flu_tolerances):
    raise AssertionError(f"invalid FLU convergence inputs: {flu_tolerances}")
if len(set(flu_tolerances)) != 1:
    raise AssertionError(f"FLU stopping controls are not unified: {flu_tolerances}")
if flu_tolerances != (5.0e-7,) * 3:
    raise AssertionError(f"unexpected basis FLU controls: {flu_tolerances}")


@dataclass(frozen=True)
class Audit:
    keff: float
    global_balance: float
    max_abs_group_balance: float
    sum_abs_group_balance: float
    minimum: float
    maximum: float
    worst_ratio: float
    negative_mass: float
    nonpositive: int
    minimum_group: int
    minimum_region: int
    dominant_group: int
    dominant_negative_mass: float
    dominant_group_weight: float
    dominant_group_negative_fraction: float
    max_negative_cell_abs: float
    max_negative_cell_relative: float


def parse_audit(label: str) -> Audit:
    kbal_records = re.findall(
        rf"LEVEL5-BASIS-{label}-KBAL\s+"
        rf"{number}\s+{number}\s+{number}\s+{number}",
        echo_text,
    )
    phi_records = re.findall(
        rf"LEVEL5-BASIS-{label}-PHI\s+"
        rf"{number}\s+{number}\s+{number}\s+{number}\s+"
        rf"(\d+)\s+(\d+)\s+(\d+)",
        echo_text,
    )
    dominant_records = re.findall(
        rf"LEVEL5-BASIS-{label}-DNEG\s+"
        rf"(\d+)\s+{number}\s+{number}\s+{number}\s+{number}\s+{number}",
        echo_text,
    )
    if not (
        len(kbal_records) == len(phi_records) == len(dominant_records) == 1
    ):
        raise AssertionError(
            f"expected one complete {label} fixed-state audit: "
            f"{kbal_records}, {phi_records}, {dominant_records}"
        )
    kbal = kbal_records[0]
    phi = phi_records[0]
    dominant = dominant_records[0]

    audit = Audit(
        *(float(value) for value in kbal),
        *(float(value) for value in phi[:4]),
        *(int(value) for value in phi[4:]),
        int(dominant[0]),
        *(float(value) for value in dominant[1:]),
    )
    scalars = (
        audit.keff,
        audit.global_balance,
        audit.max_abs_group_balance,
        audit.sum_abs_group_balance,
        audit.minimum,
        audit.maximum,
        audit.worst_ratio,
        audit.negative_mass,
        audit.dominant_negative_mass,
        audit.dominant_group_weight,
        audit.dominant_group_negative_fraction,
        audit.max_negative_cell_abs,
        audit.max_negative_cell_relative,
    )
    if any(not math.isfinite(value) for value in scalars):
        raise AssertionError(f"non-finite {label} audit: {audit}")
    if audit.keff <= 0.0:
        raise AssertionError(f"invalid {label} eigenvalue: {audit.keff}")
    if (
        min(
            audit.global_balance,
            audit.max_abs_group_balance,
            audit.sum_abs_group_balance,
            audit.negative_mass,
            audit.dominant_negative_mass,
            audit.dominant_group_weight,
            audit.dominant_group_negative_fraction,
            audit.max_negative_cell_abs,
            audit.max_negative_cell_relative,
        )
        < 0.0
        or audit.maximum <= 0.0
        or audit.minimum > audit.maximum
        or audit.nonpositive < 0
        or not 1 <= audit.minimum_group <= ngrp
        or not 1 <= audit.minimum_region <= nreg2d * 60
        or not 1 <= audit.dominant_group <= ngrp
        or audit.negative_mass > 1.0
        or audit.dominant_negative_mass > 1.0
        or audit.dominant_group_weight > 1.0
        or audit.dominant_group_negative_fraction > 1.0
        or audit.global_balance > 1.0 + machine_epsilon
        or audit.max_abs_group_balance > 1.0 + machine_epsilon
        or audit.sum_abs_group_balance > 1.0 + machine_epsilon
        or audit.max_negative_cell_relative > 1.0 + machine_epsilon
        or not -1.0 - machine_epsilon
        <= audit.worst_ratio
        <= 1.0 + machine_epsilon
    ):
        raise AssertionError(f"invalid {label} diagnostic range: {audit}")
    if (audit.minimum <= 0.0) != (audit.nonpositive > 0):
        raise AssertionError(f"inconsistent {label} minimum/count: {audit}")
    if audit.nonpositive == 0 and any(
        value != 0.0
        for value in (
            audit.negative_mass,
            audit.dominant_negative_mass,
            audit.dominant_group_negative_fraction,
            audit.max_negative_cell_abs,
            audit.max_negative_cell_relative,
        )
    ):
        raise AssertionError(
            f"positive {label} audit has nonzero negative-flux measures: {audit}"
        )
    return audit


pod = parse_audit("POD1")
physical = parse_audit("PHYS8")


def one_echo_record(label: str, fields: int) -> tuple[float, ...]:
    pattern = rf">\|{re.escape(label)}\s+" + r"\s+".join(
        number for _ in range(fields)
    )
    matches = re.findall(pattern, echo_text)
    if len(matches) != 1:
        raise AssertionError(f"expected one {label} record: {matches}")
    values = tuple(float(value) for value in matches[0])
    if any(not math.isfinite(value) for value in values):
        raise AssertionError(f"non-finite {label} record: {values}")
    return values


# The first comparison is between two independently recovered copies of the
# same checkpoint.  Exact zeros are required: a tolerance here could conceal
# an aliasing, recovery, or archive-key error.
clone = one_echo_record("LEVEL5-BASIS-CLONE", 3)
if clone != (0.0, 0.0, 0.0):
    raise AssertionError(f"independent checkpoint clones are not exact: {clone}")

# SPOCOMP reports the complete axial scalar-flux and algebraic-source shapes,
# plus the eigenvalue-derived reactivity distance.  The two normalized L1
# shape distances have the mathematical range [0,2]; no empirical acceptance
# size is imposed.
rho_distance, phi_distance, source_distance = one_echo_record(
    "LEVEL5-BASIS-AXIAL-DIST", 3
)
distance_upper = math.nextafter(2.0, math.inf)
if (
    min(rho_distance, phi_distance, source_distance) < 0.0
    or phi_distance > distance_upper
    or source_distance > distance_upper
):
    raise AssertionError(
        "invalid fixed-state axial distances: "
        f"{rho_distance}, {phi_distance}, {source_distance}"
    )

# The first two values are the direct changes from the common stored leakage;
# the remaining values compare the two newly induced leakage fields.  R_LEAK
# is a max-norm distance divided by the common max magnitude, hence [0,2].
leak_change1, leak_change8, leak_rho, leak_distance, leak_phi = one_echo_record(
    "LEVEL5-BASIS-LEAK-DIST", 5
)
if (
    min(leak_change1, leak_change8, leak_rho, leak_distance, leak_phi) < 0.0
    or leak_distance > distance_upper
):
    raise AssertionError(
        "invalid fixed-state induced-leakage distances: "
        f"{leak_change1}, {leak_change8}, {leak_rho}, "
        f"{leak_distance}, {leak_phi}"
    )
if leak_phi != 0.0:
    raise AssertionError(
        "the two disposable branches changed their common radial flux: "
        f"R_phi={leak_phi}"
    )
if leak_rho != rho_distance:
    raise AssertionError(
        "SPOCOMP and independently archived SPOCONV reactivity distances "
        f"disagree: {rho_distance}, {leak_rho}"
    )

comp_summaries = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOCOMP NORMALIZED-L1 PHI/ALG-SOURCE/RHO\s+"
        rf"{number}\s+{number}\s+{number}",
        text,
    )
]
if len(comp_summaries) != 1:
    raise AssertionError(f"expected exactly one SPOCOMP summary: {comp_summaries}")
if any(
    not math.isclose(value, printed, rel_tol=6.0e-6, abs_tol=1.0e-15)
    for value, printed in zip(
        (phi_distance, source_distance, rho_distance), comp_summaries[0]
    )
):
    raise AssertionError(
        "stored/runtime SPOCOMP diagnostics disagree: "
        f"{(phi_distance, source_distance, rho_distance)}, {comp_summaries[0]}"
    )

conv_summaries = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOCONV RRHO/RLEAK/RPHI\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(conv_summaries) != 2:
    raise AssertionError(f"expected clone/final SPOCONV summaries: {conv_summaries}")
if conv_summaries[0] != (0.0, 0.0, 0.0):
    raise AssertionError(f"module clone comparison is not exact: {conv_summaries[0]}")
if conv_summaries[1][2] != 0.0:
    raise AssertionError(
        f"module final radial-flux distance is not exact: {conv_summaries[1]}"
    )
if any(
    not math.isclose(value, printed, rel_tol=6.0e-6, abs_tol=1.0e-15)
    for value, printed in zip(
        (leak_rho, leak_distance, leak_phi), conv_summaries[1]
    )
):
    raise AssertionError(
        "stored/runtime SPOCONV diagnostics disagree: "
        f"{(leak_rho, leak_distance, leak_phi)}, {conv_summaries[1]}"
    )

direct_updates = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOLEAK DIRECT ERROR/MIN/MAX\s+{number}\s+{number}\s+{number}",
        text,
    )
]
if len(direct_updates) != 2 or any(
    any(not math.isfinite(value) for value in update)
    or update[0] < 0.0
    or update[1] > update[2]
    for update in direct_updates
):
    raise AssertionError(f"invalid direct induced-leakage audits: {direct_updates}")
if any(
    not math.isclose(
        echoed, primitive[0], rel_tol=6.0e-7, abs_tol=1.0e-15
    )
    for echoed, primitive in zip(
        (leak_change1, leak_change8), direct_updates
    )
):
    raise AssertionError(
        "returned/runtime direct leakage changes disagree: "
        f"{(leak_change1, leak_change8)}, {direct_updates}"
    )

main_direct_updates = [
    tuple(float(value) for value in match)
    for match in re.findall(
        rf"SPOLEAK DIRECT ERROR/MIN/MAX\s+{number}\s+{number}\s+{number}",
        main_text,
    )
]
if not main_direct_updates or direct_updates[0] != main_direct_updates[-1]:
    raise AssertionError(
        "rank-one induced leakage does not exactly reproduce Level 5 state 6: "
        f"{direct_updates[0]}, {main_direct_updates[-1:]}"
    )

# A bit-for-bit k match, together with the driver invariants and exact direct
# leakage match above, verifies reproduction of the selected-rank Level 5
# state-6 result.  The k match alone is not treated as proof of path identity.
basis_leak_k = [
    float(value)
    for value in re.findall(rf"^SPOLEAK ITER K\s+{number}\s*$", text, re.MULTILINE)
]
main_leak_k = [
    float(value)
    for value in re.findall(
        rf"^SPOLEAK ITER K\s+{number}\s*$", main_text, re.MULTILINE
    )
]
if len(basis_leak_k) != 2 or not main_leak_k:
    raise AssertionError(
        f"missing primitive iteration-k fingerprints: {basis_leak_k}, {main_leak_k}"
    )
if any(not math.isfinite(value) or value <= 0.0 for value in basis_leak_k):
    raise AssertionError(f"invalid basis iteration-k values: {basis_leak_k}")
if basis_leak_k[0] != main_leak_k[-1]:
    raise AssertionError(
        "rank-one fixed-state solve does not exactly reproduce Level 5 state 6: "
        f"{basis_leak_k[0]}, {main_leak_k[-1]}"
    )
if not math.isclose(pod.keff, basis_leak_k[0], rel_tol=0.0, abs_tol=5.1e-7):
    raise AssertionError(
        f"rank-one audit/SPOLEAK k mismatch: {pod.keff}, {basis_leak_k[0]}"
    )
if not math.isclose(
    physical.keff, basis_leak_k[1], rel_tol=0.0, abs_tol=5.1e-7
):
    raise AssertionError(
        f"physical-8D audit/SPOLEAK k mismatch: {physical.keff}, {basis_leak_k[1]}"
    )
expected_rho = abs(1.0 / basis_leak_k[0] - 1.0 / basis_leak_k[1])
if not math.isclose(
    rho_distance, expected_rho, rel_tol=2.0e-15, abs_tol=1.0e-18
):
    raise AssertionError(
        f"reactivity distance is not reproduced from primitive k: "
        f"{rho_distance}, {expected_rho}"
    )

main_residuals = re.findall(
    rf">\|LEVEL5-RESIDUAL\s+6\s+{number}\s+{number}\s+{number}",
    main_echo_text,
)
if len(main_residuals) != 1:
    raise AssertionError(f"missing Level 5 state-6 residual: {main_residuals}")
outer_leak_residual = float(main_residuals[0][1])
if not math.isfinite(outer_leak_residual) or outer_leak_residual < 0.0:
    raise AssertionError(f"invalid Level 5 leakage residual: {outer_leak_residual}")
leak_to_outer = (
    leak_distance / outer_leak_residual
    if outer_leak_residual > 0.0
    else math.nan
)

# Positivity is necessary but not sufficient.  Conservation is judged against
# the already declared FLU stopping control, not a fitted physical coefficient:
# each normalized global/group residual must be no larger than flu_eps, and the
# sum over groups can be no larger than ngrp*flu_eps.
balance_limit = flu_tolerances[0]
balance_admissible = all(
    audit.global_balance <= balance_limit
    and audit.max_abs_group_balance <= balance_limit
    and audit.sum_abs_group_balance <= ngrp * balance_limit
    for audit in (pod, physical)
)
positive_admissible = all(
    audit.minimum > 0.0
    and audit.nonpositive == 0
    and audit.negative_mass == 0.0
    for audit in (pod, physical)
)
admissible = physical_reachable and positive_admissible and balance_admissible
if admissible:
    status = "VALID DIAGNOSTIC"
    interpretation = (
        "Both fixed-state solutions are positive and conservative at the "
        "declared FLU scale, so the distances may be used to assess the "
        "rank-one radial trial-space restriction; they are not a causal proof "
        "or an outer-convergence validation."
    )
elif not physical_reachable:
    status = "UNREACHABLE DIAGNOSTIC"
    interpretation = (
        "The physical-8D FLU solve reached EXTE 500 with the standard warning "
        "triplet. The experiment and raw outputs are structurally recorded, "
        "but the distances must not be used to assess or attribute the Level "
        "5 residual to the rank-one radial trial-space restriction."
    )
else:
    status = "INADMISSIBLE DIAGNOSTIC"
    interpretation = (
        "At least one fixed-state solution fails positivity or the declared "
        "FLU-scale conservation check; the experiment is structurally valid, "
        "but its distances must not be used to assess or attribute the Level "
        "5 residual to the rank-one radial trial-space restriction."
    )
distance_prefix = "" if admissible else "raw_"
ratio_report = (
    f"D_leak/Level5_R_leak={leak_to_outer:.6e}; " if admissible else ""
)
print(
    f"LEVEL5 CHECKPOINT BASIS {status}: selected rank 1/complete physical "
    f"8D k={basis_leak_k[0]:.16e}/{basis_leak_k[1]:.16e}; "
    f"{distance_prefix}D_rho={rho_distance:.6e}; "
    f"{distance_prefix}D_phi={phi_distance:.6e}; "
    f"{distance_prefix}D_source={source_distance:.6e}; "
    f"{distance_prefix}D_leak={leak_distance:.6e}; "
    f"Level5_R_leak={outer_leak_residual:.6e}; "
    f"{ratio_report}"
    f"nonpositive={pod.nonpositive}/{physical.nonpositive}; "
    f"global_min={pod.minimum:.6e}/{physical.minimum:.6e}; "
    f"global_balance={pod.global_balance:.6e}/{physical.global_balance:.6e}; "
    f"max_group_balance={pod.max_abs_group_balance:.6e}/"
    f"{physical.max_abs_group_balance:.6e}. "
    f"{interpretation} No empirical distance threshold was applied."
)
