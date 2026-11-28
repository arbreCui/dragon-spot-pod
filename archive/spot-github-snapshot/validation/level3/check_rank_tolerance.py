#!/usr/bin/env python3
"""Screen SPOD ranks by observed contraction across four solver tolerances."""

from __future__ import annotations

import math
import re
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

from rank_case_contract import audit_rank_case, runtime_records


if len(sys.argv) != 6:
    raise SystemExit("usage: check_rank_tolerance.py T4 T5 T6 HALF COMPARE")

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
EXPECTED_EPSILONS = (1.0e-4, 1.0e-5, 1.0e-6, 5.0e-7)
EXPECTED_ACTUAL_RANKS = [(1, 1, 3), (2, 2, 3), (3, 3, 3)]


def as_float(value: str) -> float:
    """Parse either E- or Fortran D-exponent output."""

    return float(value.replace("D", "E").replace("d", "e"))


def executed_echo_records(text: str) -> list[str]:
    """Return executed ECHO payloads, joining Dragon-wrapped records safely.

    Dragon repeats the CLE-2000 source-line number on a wrapped continuation.
    Only consecutive ``>| ... |>NNNN`` physical lines with the same source-line
    number are joined.  Input-deck source listings therefore cannot be mistaken
    for runtime evidence, and separate executions of one source line stay
    separate when intervening output is present.
    """

    records: list[tuple[int, str]] = []
    previous_was_echo = False
    for line in text.splitlines():
        match = re.match(r"^\s*>\|(.*?)\|>(\d+)\s*$", line)
        if not match:
            previous_was_echo = False
            continue
        payload = match.group(1).strip()
        source_line = int(match.group(2))
        if previous_was_echo and records[-1][0] == source_line:
            records[-1] = (source_line, f"{records[-1][1]} {payload}".strip())
        else:
            records.append((source_line, payload))
        previous_was_echo = True
    return [payload for _, payload in records]


@dataclass(frozen=True)
class RankResult:
    rank: int
    k_effective: float
    minimum: float
    peak_ratio: float
    nonpositive: int


@dataclass(frozen=True)
class RankDistance:
    rank: int
    rho45: float
    phi45: float
    source45: float
    rho56: float
    phi56: float
    source56: float
    rho6h: float
    phi6h: float
    source6h: float


def parse_case(path: str, expected_epsilon: float) -> list[RankResult]:
    text = Path(path).read_text(errors="replace")
    audit_rank_case(text, expected_epsilon)
    echo_records = executed_echo_records(text)
    if "CONVERGENCE NOT REACHED" in text:
        raise AssertionError(
            f"a rank-screening FLU solve reached its iteration limit in {path}"
        )

    control_pattern = re.compile(
        rf"RANK-TOL-SOLVER-EPS-OUT/UNK/THER\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    controls = [
        match.groups()
        for record in echo_records
        if (match := control_pattern.fullmatch(record))
    ]
    if len(controls) != 1:
        raise AssertionError(
            f"expected exactly one executed solver-control record in {path}: "
            f"{controls}"
        )
    parsed_controls = tuple(as_float(value) for value in controls[0])
    if parsed_controls != (expected_epsilon,) * 3:
        raise AssertionError(
            f"wrong explicit solver controls in {path}: expected "
            f"{(expected_epsilon,) * 3}, got {parsed_controls}"
        )

    result_pattern = re.compile(
        rf"RANK-TOL-RESULT\s+(\d+)\s+({NUMBER})\s+({NUMBER})\s+"
        rf"({NUMBER})\s+(\d+)"
    )
    raw_results = [
        match.groups()
        for record in echo_records
        if (match := result_pattern.fullmatch(record))
    ]
    results = [
        RankResult(
            int(rank),
            as_float(k_effective),
            as_float(minimum),
            as_float(peak_ratio),
            int(nonpositive),
        )
        for rank, k_effective, minimum, peak_ratio, nonpositive in raw_results
    ]
    if [result.rank for result in results] != [1, 2, 3]:
        raise AssertionError(
            f"executed rank results must be exactly ranks [1, 2, 3] in {path}: "
            f"{results}"
        )
    for result in results:
        if not math.isfinite(result.k_effective) or result.k_effective <= 0.0:
            raise AssertionError(
                f"rank-{result.rank} has an invalid eigenvalue in {path}: "
                f"{result.k_effective}"
            )
        if (
            not math.isfinite(result.minimum)
            or not math.isfinite(result.peak_ratio)
            or result.minimum <= 0.0
            or result.peak_ratio <= 0.0
            or result.nonpositive != 0
        ):
            raise AssertionError(
                f"rank-{result.rank} has an invalid scalar-flux field in "
                f"{path}: {result}"
            )

    completion_pattern = re.compile(
        rf"RANK-TOL-COMPLETE\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    completions = [
        match.groups()
        for record in echo_records
        if (match := completion_pattern.fullmatch(record))
    ]
    if len(completions) != 1:
        raise AssertionError(
            f"expected exactly one executed completion record in {path}: "
            f"{completions}"
        )
    completed_k = tuple(as_float(value) for value in completions[0])
    result_k = tuple(result.k_effective for result in results)
    if completed_k != result_k:
        raise AssertionError(
            f"completion eigenvalues do not match rank results in {path}: "
            f"{completed_k} != {result_k}"
        )

    actual_ranks = [
        (int(minimum), int(maximum), int(snapshots))
        for minimum, maximum, snapshots in re.findall(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    ]
    if actual_ranks != EXPECTED_ACTUAL_RANKS:
        raise AssertionError(
            f"requested labels do not match actual retained ranks in {path}: "
            f"{actual_ranks}"
        )
    return results


def parse_distances(
    path: str, case_results: list[list[RankResult]]
) -> list[RankDistance]:
    text = Path(path).read_text(errors="replace")
    positioned_records = runtime_records(text)
    echo_records = [payload for payload, _ in positioned_records]
    completion_positions = [
        position
        for payload, position in positioned_records
        if payload == "RANK-TOL-DIST-COMPLETE"
    ]
    if len(completion_positions) != 1:
        raise AssertionError(
            "rank-distance comparison must contain exactly one executed "
            f"completion marker in {path}; found {len(completion_positions)}"
        )

    normal_ends = list(
        re.finditer(
            r"^[ \t]*normal end of execution for dragon 5\b",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
    )
    if (
        len(normal_ends) != 1
        or completion_positions[0] >= normal_ends[0].start()
    ):
        raise AssertionError("comparison is truncated or lacks one normal end")
    lowered = text.lower()
    if any(
        marker in lowered
        for marker in (
            "xabort",
            "kernel error",
            "convergence not reached",
            "flu2dr-diag",
        )
    ):
        raise AssertionError("comparison contains a Dragon/FLU failure marker")
    for line in text.splitlines():
        if "warning" in line.lower() and line.strip().lower() != (
            "check for warning in listing"
        ):
            raise AssertionError(f"comparison contains a warning: {line.strip()}")
    if re.search(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE):
        raise AssertionError("rank-distance comparison must not solve FLU")

    input_pattern = re.compile(
        rf"RANK-TOL-INPUT-K\s+(\d+)\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    input_records = [
        (int(match.group(1)), *(as_float(value) for value in match.groups()[1:]))
        for payload in echo_records
        if (match := input_pattern.fullmatch(payload))
    ]
    if [record[0] for record in input_records] != [1, 2, 3]:
        raise AssertionError(f"invalid comparison input-k records: {input_records}")
    for rank_index, record in enumerate(input_records):
        expected_k = tuple(
            case_results[case_index][rank_index].k_effective
            for case_index in range(4)
        )
        if tuple(record[1:]) != expected_k:
            raise AssertionError(
                f"rank-{rank_index + 1} comparison inputs do not match case "
                f"results: {tuple(record[1:])} != {expected_k}"
            )

    distance_pattern = re.compile(
        rf"RANK-TOL-DIST\s+(\d+)\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    raw_positioned_records = [
        (match.groups(), position)
        for payload, position in positioned_records
        if (match := distance_pattern.fullmatch(payload))
    ]
    records = [
        RankDistance(
            int(rank),
            as_float(rho45),
            as_float(phi45),
            as_float(source45),
            as_float(rho56),
            as_float(phi56),
            as_float(source56),
            as_float(rho6h),
            as_float(phi6h),
            as_float(source6h),
        )
        for (
            rank,
            rho45,
            phi45,
            source45,
            rho56,
            phi56,
            source56,
            rho6h,
            phi6h,
            source6h,
        ), _ in raw_positioned_records
    ]
    if [record.rank for record in records] != [1, 2, 3]:
        raise AssertionError(
            "executed rank-distance records must be exactly ranks [1, 2, 3] "
            f"with no duplicates: {records}"
        )
    for record in records:
        distances = (
            record.rho45,
            record.phi45,
            record.source45,
            record.rho56,
            record.phi56,
            record.source56,
            record.rho6h,
            record.phi6h,
            record.source6h,
        )
        if any(not math.isfinite(value) or value < 0.0 for value in distances):
            raise AssertionError(
                f"rank-{record.rank} has invalid comparison distances: {record}"
            )

    expected_assignments = [
        (coarse, fine, rank)
        for rank in (1, 2, 3)
        for coarse, fine in (("T4", "T5"), ("T5", "T6"), ("T6", "H"))
    ]
    assignments: list[re.Match[str]] = []
    for coarse, fine, rank in expected_assignments:
        matches = list(
            re.finditer(
                rf"^<\|{coarse}_R{rank} := SPOCOMP: "
                rf"{coarse}_R{rank} {fine}_R{rank} TRACK ::",
                text,
                re.MULTILINE,
            )
        )
        if len(matches) != 1:
            raise AssertionError(
                f"missing unique SPOCOMP assignment {coarse}->{fine}, rank {rank}"
            )
        assignments.append(matches[0])
    if [match.start() for match in assignments] != sorted(
        match.start() for match in assignments
    ):
        raise AssertionError("SPOCOMP assignments are not in rank/span order")

    module_begins = list(
        re.finditer(r"^->@BEGIN MODULE : SPOCOMP:[ \t]*$", text, re.MULTILINE)
    )
    module_ends = list(
        re.finditer(r"^->@END MODULE   : SPOCOMP:[ \t]*$", text, re.MULTILINE)
    )
    summaries = list(
        re.finditer(
            rf"^SPOCOMP NORMALIZED-L1 PHI/ALG-SOURCE/RHO\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    )
    if (len(module_begins), len(module_ends), len(summaries)) != (9, 9, 9):
        raise AssertionError(
            "comparison must contain nine complete SPOCOMP scopes: "
            f"{len(module_begins)}/{len(module_ends)}/{len(summaries)}"
        )
    for index, (assignment, begin, summary, end) in enumerate(
        zip(assignments, module_begins, summaries, module_ends)
    ):
        if not assignment.start() < begin.start() < summary.start() < end.start():
            raise AssertionError(f"mis-scoped SPOCOMP module {index + 1}")
        if index and module_ends[index - 1].end() >= assignment.start():
            raise AssertionError(f"overlapping SPOCOMP module {index + 1}")

    echoed_triplets: list[tuple[float, float, float]] = []
    for record in records:
        echoed_triplets.extend(
            [
                (record.phi45, record.source45, record.rho45),
                (record.phi56, record.source56, record.rho56),
                (record.phi6h, record.source6h, record.rho6h),
            ]
        )
    summary_triplets = [
        tuple(as_float(value) for value in summary.groups())
        for summary in summaries
    ]
    for index, (echoed, printed) in enumerate(
        zip(echoed_triplets, summary_triplets), start=1
    ):
        if any(
            not math.isclose(value, rounded, rel_tol=6.0e-6, abs_tol=1.0e-15)
            for value, rounded in zip(echoed, printed)
        ):
            raise AssertionError(
                f"SPOCOMP module {index} summary/ECHO mismatch: "
                f"{printed} != {echoed}"
            )

    for rank_index, (_, distance_position) in enumerate(raw_positioned_records):
        last_module = 3 * rank_index + 2
        next_boundary = (
            assignments[last_module + 1].start()
            if last_module + 1 < len(assignments)
            else completion_positions[0]
        )
        if not module_ends[last_module].end() < distance_position < next_boundary:
            raise AssertionError(
                f"rank-{rank_index + 1} distance record is mis-scoped"
            )
    if raw_positioned_records[-1][1] >= completion_positions[0]:
        raise AssertionError("distance completion precedes the last distance")
    return records


def parse_finest_spectrum(path: str) -> tuple[list[float], list[float]]:
    text = Path(path).read_text(errors="replace")
    blocks = re.findall(
        rf"SPOPOD: group\s+(\d+) modes=\s*(\d+)/\s*(\d+)[^\n]*\n"
        rf"\s*SPOPOD: singular values\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})",
        text,
    )
    group_records = [
        (int(group), int(modes), int(numerical_rank))
        for group, modes, numerical_rank, *_ in blocks
    ]
    expected_groups = [(group, 3, 3) for group in range(1, 371)]
    if group_records != expected_groups:
        raise AssertionError(
            "finest-tolerance POD spectrum must contain consecutive groups "
            "1..370 with modes/numerical-rank 3/3"
        )

    spectra = [
        tuple(as_float(value) for value in block[3:]) for block in blocks
    ]
    if any(
        any(not math.isfinite(value) or value < 0.0 for value in spectrum)
        or spectrum[0] <= 0.0
        or not spectrum[0] >= spectrum[1] >= spectrum[2]
        for spectrum in spectra
    ):
        raise AssertionError("invalid or unordered finest-tolerance POD spectrum")
    return (
        [spectrum[1] / spectrum[0] for spectrum in spectra],
        [spectrum[2] / spectrum[0] for spectrum in spectra],
    )


_case_results = [
    parse_case(path, expected_epsilon)
    for path, expected_epsilon in zip(sys.argv[1:5], EXPECTED_EPSILONS)
]
distance_records = parse_distances(sys.argv[5], _case_results)
ratio21, ratio31 = parse_finest_spectrum(sys.argv[4])


def contracts(coarse: float, fine: float) -> bool:
    """Require a strict observed decrease over one adjacent span."""

    return fine < coarse


rank_status: dict[int, tuple[bool, RankDistance]] = {}
for record in distance_records:
    component_status = (
        contracts(record.rho45, record.rho56)
        and contracts(record.rho56, record.rho6h),
        contracts(record.phi45, record.phi56)
        and contracts(record.phi56, record.phi6h),
        contracts(record.source45, record.source56)
        and contracts(record.source56, record.source6h),
    )
    rank_status[record.rank] = (all(component_status), record)

admissible_ranks = [rank for rank in (1, 2, 3) if rank_status[rank][0]]
if not admissible_ranks:
    raise AssertionError(
        "no candidate rank has observed strict contraction in reactivity, "
        "complete scalar flux, and algebraic scalar RHS source over every "
        f"adjacent tolerance span: {rank_status}"
    )
selected_rank = max(admissible_ranks)

details = []
for rank in (1, 2, 3):
    stable, record = rank_status[rank]
    details.append(
        f"r{rank}={'contracting' if stable else 'noncontracting'}"
        f"[d-rho={record.rho45:.3e}->{record.rho56:.3e}"
        f"->{record.rho6h:.3e},"
        f" phi={record.phi45:.3e}->{record.phi56:.3e}"
        f"->{record.phi6h:.3e},"
        " algebraic scalar RHS source="
        f"{record.source45:.3e}->{record.source56:.3e}"
        f"->{record.source6h:.3e}]"
    )

print(
    "LEVEL3 RANK SCREEN PASS: largest admissible rank="
    f"{selected_rank}; admissible={admissible_ranks}; "
    + "; ".join(details)
    + "; observed strict contraction over every adjacent tolerance span, "
    "not proof of numerical convergence and not a singular-value cutoff; "
    "finest-spectrum "
    "sigma2/sigma1 min/median/max="
    f"{min(ratio21):.3e}/{statistics.median(ratio21):.3e}/{max(ratio21):.3e}; "
    "sigma3/sigma1 min/median/max="
    f"{min(ratio31):.3e}/{statistics.median(ratio31):.3e}/{max(ratio31):.3e}"
)
