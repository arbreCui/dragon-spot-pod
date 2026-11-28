#!/usr/bin/env python3
"""Check the solved pre-return-state nested-mesh restriction diagnostic."""

import math
import re
import sys
from pathlib import Path


text = Path(sys.argv[1]).read_text(errors="replace")
if "CONVERGENCE NOT REACHED" in text:
    raise AssertionError("a checkpoint-mesh FLU solve reached its iteration limit")
number = r"([-+0-9.Ee]+)"

if not re.search(r">\|LEVEL5-CHECKPOINT-MESH-COMPLETE", text):
    raise AssertionError("checkpoint mesh run did not complete")

expected_solver_epsilon = 5.0e-7
control = re.findall(
    rf"LEVEL5-MESH-SOLVER-EPS-OUT/UNK/THER\s+"
    rf"{number}\s+{number}\s+{number}",
    text,
)
if len(control) != 1:
    raise AssertionError(f"expected one mesh solver-control record: {control}")
control = tuple(float(value) for value in control[0])
if control != (expected_solver_epsilon,) * 3:
    raise AssertionError(f"unexpected mesh FLU controls: {control}")
selected_rank = [
    int(value)
    for value in re.findall(r"LEVEL5-MESH-SELECTED-RANK\s+(\d+)", text)
]
if selected_rank != [1]:
    raise AssertionError(f"unexpected mesh selected rank: {selected_rank}")
actual_ranks = [
    (int(minimum), int(maximum), int(snapshots))
    for minimum, maximum, snapshots in re.findall(
        r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
        r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
        text,
    )
]
if actual_ranks != [(1, 1, 3), (1, 1, 3)]:
    raise AssertionError(
        f"coarse/fine solves did not retain selected rank one: {actual_ranks}"
    )

k_match = re.search(rf"LEVEL5-CHECKPOINT-K\s+{number}\s+{number}", text)
if not k_match:
    raise AssertionError("missing checkpoint coarse/fine eigenvalues")
kc, kf = (float(value) for value in k_match.groups())
if any(not math.isfinite(value) or value <= 0.0 for value in (kc, kf)):
    raise AssertionError(f"invalid checkpoint eigenvalues: {kc}, {kf}")

map_match = re.search(
    r"SPOMESH MAP NFLOOR-C/F MAT/KEY\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
    text,
)
if not map_match:
    raise AssertionError("missing SPOMESH integer map audit")
nfloorc, nfloorf, mat_mismatch, key_mismatch = (
    int(value) for value in map_match.groups()
)
if (nfloorc, nfloorf, mat_mismatch, key_mismatch) != (60, 120, 0, 0):
    raise AssertionError(f"invalid nested integer map: {map_match.groups()}")

geometry_match = re.search(
    rf"SPOMESH MAP DZR/DZH/VLR/VLH\s+"
    rf"{number}\s+{number}\s+{number}\s+{number}",
    text,
)
if not geometry_match:
    raise AssertionError("missing SPOMESH floating geometry audit")
geometry = tuple(float(value) for value in geometry_match.groups())
if any(not math.isfinite(value) or value < 0.0 for value in geometry):
    raise AssertionError(f"invalid floating geometry audit: {geometry}")

l1_match = re.search(
    rf"SPOMESH REL-L1/FINE-MASS/WORST-L1 G/WEIGHT\s+"
    rf"{number}\s+{number}\s+{number}\s+(\d+)\s+{number}",
    text,
)
if not l1_match:
    raise AssertionError("missing SPOMESH L1 comparison")
relative_l1, fine_mass_ratio, worst_l1, worst_group, worst_weight = (
    float(l1_match.group(1)),
    float(l1_match.group(2)),
    float(l1_match.group(3)),
    int(l1_match.group(4)),
    float(l1_match.group(5)),
)
if (
    any(
        not math.isfinite(value) or value < 0.0
        for value in (relative_l1, worst_l1)
    )
    or not math.isfinite(fine_mass_ratio)
    or fine_mass_ratio <= 0.0
    or not 1 <= worst_group <= 370
    or not math.isfinite(worst_weight)
    or not 0.0 <= worst_weight <= 1.0
):
    raise AssertionError(f"invalid SPOMESH L1 comparison: {l1_match.groups()}")

pair_mass_match = re.search(
    rf"SPOMESH PAIR/COARSE-L1-MASS\s+{number}", text
)
if not pair_mass_match:
    raise AssertionError("missing pair-restricted/coarse L1 mass ratio")
pair_mass_ratio = float(pair_mass_match.group(1))
if not math.isfinite(pair_mass_ratio) or pair_mass_ratio <= 0.0:
    raise AssertionError(
        f"invalid pair-restricted/coarse L1 mass ratio: {pair_mass_ratio}"
    )

positivity_match = re.search(
    rf"SPOMESH POS CNP/PNP CNEG/PNEG\s+"
    rf"(\d+)\s+(\d+)\s+{number}\s+{number}",
    text,
)
if not positivity_match:
    raise AssertionError("missing SPOMESH positivity restriction audit")
coarse_nonpositive = int(positivity_match.group(1))
pair_nonpositive = int(positivity_match.group(2))
coarse_negative = float(positivity_match.group(3))
pair_negative = float(positivity_match.group(4))
if (
    min(coarse_nonpositive, pair_nonpositive) < 0
    or any(
        not math.isfinite(value) or not 0.0 <= value <= 1.0
        for value in (coarse_negative, pair_negative)
    )
):
    raise AssertionError(f"invalid SPOMESH positivity audit: {positivity_match.groups()}")

mesh_nonpositive = [
    int(match[-1])
    for match in re.findall(
        rf"SPOGBAL PHI MIN/MAX/WORST-RATIO NONPOS/WORST-G/WORST-R\s+"
        rf"{number}\s+{number}\s+{number}\s+(\d+)\s+\d+\s+\d+",
        text,
    )
]
mesh_negative_l1 = [
    float(match[0])
    for match in re.findall(
        rf"SPOGBAL PHI NEG-MASS/WORST-GROUP-MASS/WORST-GROUP-NEG\s+"
        rf"{number}\s+{number}\s+{number}",
        text,
    )
]
if len(mesh_nonpositive) != 2 or len(mesh_negative_l1) != 2:
    raise AssertionError(
        "expected one coarse and one fine SPOGBAL positivity audit"
    )
if mesh_nonpositive[0] != coarse_nonpositive:
    raise AssertionError(
        "SPOMESH coarse nonpositive count disagrees with SPOGBAL"
    )
if not math.isclose(
    mesh_negative_l1[0], coarse_negative, rel_tol=2.0e-5, abs_tol=1.0e-30
):
    raise AssertionError("SPOMESH coarse negative L1 disagrees with SPOGBAL")
fine_nonpositive = mesh_nonpositive[1]
fine_negative = mesh_negative_l1[1]

minimum_match = re.search(
    rf"SPOMESH PAIR-MIN G/FLAT/RAD/FLOOR\s+"
    rf"{number}\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
    text,
)
if not minimum_match:
    raise AssertionError("missing pair-restricted minimum location")
pair_minimum = float(minimum_match.group(1))
pair_group, pair_region, pair_radial, pair_floor = (
    int(value) for value in minimum_match.groups()[1:]
)
if (
    not math.isfinite(pair_minimum)
    or not 1 <= pair_group <= 370
    or not 1 <= pair_region <= 480
    or not 1 <= pair_radial <= 8
    or not 1 <= pair_floor <= 60
    or pair_region != (pair_radial - 1) * 60 + pair_floor
):
    raise AssertionError(f"invalid pair-minimum location: {minimum_match.groups()}")

if pair_nonpositive == 0:
    classification = "fine negativity vanishes under conservative pair restriction"
elif (
    pair_nonpositive < fine_nonpositive
    and pair_negative < fine_negative
    and pair_nonpositive == coarse_nonpositive
):
    classification = (
        "fine subcell negativity is removed; only the coarse weak-tail "
        "classification remains"
    )
elif pair_negative < fine_negative:
    classification = "pair restriction reduces but does not remove fine negative L1"
else:
    classification = "pair restriction does not reduce fine negative L1"

print(
    "LEVEL5 CHECKPOINT MESH PASS: selected rank=1; solver eps=5.0e-7; "
    "nested map is internally valid; "
    f"k coarse/fine={kc:.8f}/{kf:.8f}; relative L1={relative_l1:.3e}; "
    f"fine/coarse L1 mass={fine_mass_ratio:.9f}; "
    f"pair/coarse L1 mass={pair_mass_ratio:.9f}; "
    f"worst group={worst_group} (L1={worst_l1:.3e}, weight={worst_weight:.3e}); "
    f"coarse/fine/pair nonpositive={coarse_nonpositive}/"
    f"{fine_nonpositive}/{pair_nonpositive}; "
    f"coarse/fine/pair negative L1={coarse_negative:.3e}/"
    f"{fine_negative:.3e}/{pair_negative:.3e}; "
    f"pair min={pair_minimum:.3e} at g/rad/floor="
    f"{pair_group}/{pair_radial}/{pair_floor}; {classification}"
)
