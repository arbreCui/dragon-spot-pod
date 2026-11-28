#!/usr/bin/env python3
"""Classify and check the state-six rank-one FLU sensitivity audit."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
import sys
from pathlib import Path


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
EXPECTED_UNREACHABLE = 10
SOLVER_RECORD = re.compile(
    r"^[ \t]*(?:IN\(\s*\d+\)\s+FLX:|OUT\(\s*\d+\)\s+(?:EIG|FLX):|"
    r"FLU2DR: CPU TIME=.*(?:INTERNAL|EXTERNAL) CONVERGENCE)",
    re.MULTILINE,
)


def as_float(value: str) -> float:
    return float(value.replace("D", "E").replace("d", "e"))


@dataclass(frozen=True)
class TerminalAudit:
    outer_iterations: int
    inner_iterations: int
    eigenvalue_residual: float
    outer_flux_residual: float
    inner_flux_residual: float
    tolerance: float
    first_unconverged_group: int


@dataclass(frozen=True)
class FluScope:
    groups: int
    regions: int
    outer_cap: int
    inner_cap: int
    module_begin: int
    module_end: int


def validate_flu_scope(
    scope: str,
    label: str,
    expected_object: str,
    expected_tolerance: float,
) -> FluScope:
    """Validate the executed FLU identity, dimensions, and declared controls."""

    module_begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", scope, re.MULTILINE)
    )
    module_ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", scope, re.MULTILINE)
    )
    if len(module_begins) != 1 or len(module_ends) != 1:
        raise AssertionError(f"{label} scope does not contain one FLU module")
    module_begin = module_begins[0].start()
    module_end = module_ends[0].start()
    if module_begin >= module_end:
        raise AssertionError(f"invalid {label} FLU module ordering")
    assignments = list(
        re.finditer(
            rf"^<\|({re.escape(expected_object)}) := FLU:",
            scope,
            re.MULTILINE,
        )
    )
    if len(assignments) != 1 or assignments[0].start() >= module_begin:
        raise AssertionError(f"expected one executed {label} FLU assignment")
    module_text = scope[module_begin:module_end]
    outside_records = [
        record
        for record in SOLVER_RECORD.finditer(scope)
        if not module_begin < record.start() < module_end
    ]
    if outside_records:
        raise AssertionError(f"{label} has solver records outside its FLU module")

    def one_scalar(pattern: str, field: str) -> float:
        matches = re.findall(pattern, module_text)
        if len(matches) != 1:
            raise AssertionError(f"expected one {label} {field}: {matches}")
        value = as_float(matches[0])
        if not math.isfinite(value) or value < 0.0:
            raise AssertionError(f"invalid {label} {field}: {value}")
        return value

    integer_fields = {
        "groups": r"NB\. OF GROUPS\s+=\s+(\d+)",
        "regions": r"NB\. OF REGIONS\s+=\s+(\d+)",
        "outer cap": r"MAX\. OUTER ITERATIONS\s+=\s+(\d+)",
        "inner cap": r"MAX\. THERMAL ITERATIONS\s+=\s+(\d+)",
    }
    integers: dict[str, int] = {}
    for field, pattern in integer_fields.items():
        matches = re.findall(pattern, module_text)
        if len(matches) != 1:
            raise AssertionError(f"expected one {label} {field}: {matches}")
        integers[field] = int(matches[0])
    if integers != {
        "groups": 370,
        "regions": 480,
        "outer cap": 500,
        "inner cap": 740,
    }:
        raise AssertionError(f"unexpected {label} FLU dimensions: {integers}")
    if (
        len(
            re.findall(
                r"FLUX SOLUTION DOOR\s+= \*\* SPOT\s+\*\*",
                module_text,
            )
        )
        != 1
    ):
        raise AssertionError(f"{label} terminal audit is not a SPOT solve")

    tolerances = (
        one_scalar(
            rf"EIGENVALUE TOLERANCE\s+=\s+({NUMBER})",
            "eigenvalue tolerance",
        ),
        one_scalar(
            rf"UNKNOWN OUTER TOLERANCE\s+=\s+({NUMBER})",
            "outer-flux tolerance",
        ),
        one_scalar(
            rf"UNKNOWN INNER TOLERANCE\s+=\s+({NUMBER})",
            "inner-flux tolerance",
        ),
    )
    if tolerances != (expected_tolerance,) * 3:
        raise AssertionError(
            f"unexpected {label} terminal controls: {tolerances}"
        )
    return FluScope(
        groups=integers["groups"],
        regions=integers["regions"],
        outer_cap=integers["outer cap"],
        inner_cap=integers["inner cap"],
        module_begin=module_begin,
        module_end=module_end,
    )


def parse_terminal_strict(
    scope: str,
    label: str,
    expected_object: str,
    expected_tolerance: float,
) -> TerminalAudit:
    """Require strict satisfaction of all three controls at FLU acceptance."""

    contract = validate_flu_scope(
        scope,
        label,
        expected_object,
        expected_tolerance,
    )
    if "CONVERGENCE NOT REACHED" in scope:
        raise AssertionError(f"{label} strict terminal audit has a FLU warning")
    # FLU's control header prints enough digits to recover the requested
    # value, whereas the iterative OUT/IN records use Fortran E9.2.  Compare
    # those corroborating TAR fields with the value as displayed by E9.2.
    # The unqualified REACHED footer is the control-flow acceptance evidence;
    # newer callers also bind the full-precision FLU2DR-TERM records.
    display_tolerance = float(f"{expected_tolerance:.2E}")

    external = list(
        re.finditer(
            r"^ FLU2DR: CPU TIME=\s*\d+\.\s+EXTERNAL CONVERGENCE "
            r"(.{8}) REACHED AFTER\s+(\d+) ITERATIONS\.\s*$",
            scope,
            re.MULTILINE,
        )
    )
    if len(external) != 1 or external[0].group(1).strip():
        raise AssertionError(f"expected one strict {label} external footer")
    outer_iterations = int(external[0].group(2))
    if not 2 <= outer_iterations <= contract.outer_cap:
        raise AssertionError(
            f"invalid {label} terminal outer iteration: {outer_iterations}"
        )

    prefix = scope[: external[0].start()]
    eig_pattern = re.compile(
        rf"^[ \t]*OUT\(\s*(\d+)\) EIG:\s*PRC=\s*({NUMBER})\s+"
        rf"TAR=\s*({NUMBER})\s+KEFF=\s*({NUMBER})\s+"
        rf"BUCK=\s*({NUMBER})",
        re.MULTILINE,
    )
    flx_pattern = re.compile(
        rf"^[ \t]*OUT\(\s*(\d+)\) FLX:\s*PRC=\s*({NUMBER})\s+"
        rf"TAR=\s*({NUMBER})\s+FNOR=\s*({NUMBER})\s+"
        rf"ACCE=\s*({NUMBER})",
        re.MULTILINE,
    )
    eig_records = list(eig_pattern.finditer(prefix))
    flx_records = list(flx_pattern.finditer(prefix))
    if not eig_records or not flx_records:
        raise AssertionError(f"missing {label} terminal OUT records")
    eig = eig_records[-1]
    flx = flx_records[-1]
    if (
        int(eig.group(1)) != outer_iterations
        or int(flx.group(1)) != outer_iterations
        or not eig.start() < flx.start() < external[0].start()
    ):
        raise AssertionError(f"mis-scoped {label} terminal OUT records")
    if len(re.findall(r"OUT\(\s*0\) EIG:", scope)) != 1:
        raise AssertionError(f"expected one {label} OUT(0) initialization")

    all_out = list(
        re.finditer(
            r"^[ \t]*OUT\(\s*(\d+)\)\s+(EIG|FLX):",
            scope,
            re.MULTILINE,
        )
    )
    if (
        not all_out
        or max(int(record.group(1)) for record in all_out) != outer_iterations
    ):
        raise AssertionError(
            f"{label} terminal iteration is not the maximum OUT index"
        )
    terminal_out = [
        record
        for record in all_out
        if int(record.group(1)) == outer_iterations
    ]
    if (
        len(terminal_out) != 2
        or [record.group(2) for record in terminal_out] != ["EIG", "FLX"]
        or terminal_out != all_out[-2:]
        or not terminal_out[0].start() <= eig.start() < terminal_out[0].end()
        or not terminal_out[1].start() <= flx.start() < terminal_out[1].end()
    ):
        raise AssertionError(f"ambiguous {label} terminal OUT block")
    if (
        sum(
            int(record.group(1)) == outer_iterations
            for record in eig_records
        )
        != 1
        or sum(
            int(record.group(1)) == outer_iterations
            for record in flx_records
        )
        != 1
    ):
        raise AssertionError(f"non-unique numerical {label} terminal OUT records")
    if len(all_out) < 4:
        raise AssertionError(f"missing {label} preceding outer block")
    preceding_out = all_out[-4:-2]
    preceding_signature = [
        (int(record.group(1)), record.group(2)) for record in preceding_out
    ]
    expected_preceding = [
        (outer_iterations - 1, "EIG"),
        (outer_iterations - 1, "FLX"),
    ]
    if preceding_signature != expected_preceding:
        raise AssertionError(
            f"invalid {label} preceding outer boundary: {preceding_signature}"
        )
    outer_boundary = preceding_out[-1].end()

    eext = as_float(eig.group(2))
    eig_target = as_float(eig.group(3))
    keff = as_float(eig.group(4))
    buckling = as_float(eig.group(5))
    eunk = as_float(flx.group(2))
    outer_target = as_float(flx.group(3))
    fnorm = as_float(flx.group(4))
    outer_acceleration = as_float(flx.group(5))
    outer_values = (
        eext,
        eig_target,
        keff,
        buckling,
        eunk,
        outer_target,
        fnorm,
        outer_acceleration,
    )
    if any(not math.isfinite(value) or value < 0.0 for value in outer_values):
        raise AssertionError(f"invalid {label} terminal OUT values: {outer_values}")
    if keff <= 0.0 or fnorm <= 0.0:
        raise AssertionError(f"nonpositive {label} KEFF/FNOR: {keff}, {fnorm}")
    if eig_target != display_tolerance or outer_target != display_tolerance:
        raise AssertionError(
            f"{label} OUT targets differ from the E9.2 tolerance display: "
            f"{eig_target}, {outer_target}"
        )
    # The unqualified REACHED footer is the exact control-flow evidence.  The
    # E9.2 values are its rounded, independently parsed corroboration.
    if eext > eig_target or eunk > outer_target:
        raise AssertionError(
            f"{label} rounded residuals contradict its strict footer: "
            f"{eext}/{eig_target}, {eunk}/{outer_target}"
        )

    internal = list(
        re.finditer(
            r"^ FLU2DR: CPU TIME=\s*\d+\.\s+INTERNAL CONVERGENCE "
            r"(.{8}) REACHED AFTER\s+(\d+) ITERATIONS\.\s*$",
            prefix,
            re.MULTILINE,
        )
    )
    if not internal:
        raise AssertionError(f"missing {label} terminal internal footer")
    final_internal = internal[-1]
    if final_internal.group(1).strip():
        raise AssertionError(
            f"{label} terminal thermal block is not strict: "
            f"{final_internal.group(1).strip()}"
        )
    inner_iterations = int(final_internal.group(2))
    if not 1 <= inner_iterations <= contract.inner_cap:
        raise AssertionError(
            f"invalid {label} terminal inner iteration: {inner_iterations}"
        )

    in_pattern = re.compile(
        rf"^[ \t]*IN\(\s*(\d+)\) FLX:\s*PRC=\s*({NUMBER})\s+"
        rf"TAR=\s*({NUMBER})\s+IGDEB=\s*(\d+)\s+"
        rf"ACCE=\s*({NUMBER})",
        re.MULTILINE,
    )
    in_records = list(in_pattern.finditer(prefix))
    if not in_records:
        raise AssertionError(f"missing {label} terminal IN record")
    inner = in_records[-1]
    inner_residual = as_float(inner.group(2))
    inner_target = as_float(inner.group(3))
    first_unconverged = int(inner.group(4))
    inner_acceleration = as_float(inner.group(5))
    if (
        int(inner.group(1)) != inner_iterations
        or not (
            outer_boundary
            < inner.start()
            < final_internal.start()
            < eig.start()
        )
    ):
        raise AssertionError(f"mis-scoped {label} terminal IN record")
    terminal_internal = [
        record
        for record in internal
        if outer_boundary < record.start() < eig.start()
    ]
    if terminal_internal != [final_internal]:
        raise AssertionError(f"ambiguous {label} terminal internal footer")
    terminal_in = [
        record
        for record in in_records
        if outer_boundary < record.start() < final_internal.start()
    ]
    if (
        not terminal_in
        or terminal_in[-1] != inner
        or [int(record.group(1)) for record in terminal_in]
        != list(range(1, inner_iterations + 1))
    ):
        raise AssertionError(f"ambiguous {label} terminal IN block")
    if (
        not math.isfinite(inner_residual)
        or inner_residual < 0.0
        or not math.isfinite(inner_acceleration)
        or inner_acceleration < 0.0
        or inner_target != display_tolerance
        or inner_residual > inner_target
        or first_unconverged != contract.groups + 1
    ):
        raise AssertionError(
            f"{label} terminal thermal block is not strict: "
            f"{inner_residual}/{inner_target}, IGDEB={first_unconverged}"
        )
    if not (
        contract.module_begin
        < preceding_out[0].start()
        < preceding_out[1].start()
        < terminal_in[0].start()
        <= inner.start()
        < final_internal.start()
        < eig.start()
        < flx.start()
        < external[0].start()
        < contract.module_end
    ):
        raise AssertionError(f"invalid {label} terminal control-flow ordering")
    if list(
        SOLVER_RECORD.finditer(
            scope,
            external[0].end(),
            contract.module_end,
        )
    ):
        raise AssertionError(f"{label} has solver records after its footer")

    return TerminalAudit(
        outer_iterations=outer_iterations,
        inner_iterations=inner_iterations,
        eigenvalue_residual=eext,
        outer_flux_residual=eunk,
        inner_flux_residual=inner_residual,
        tolerance=expected_tolerance,
        first_unconverged_group=first_unconverged,
    )


def runtime_records(text: str) -> list[tuple[str, int]]:
    """Return joined runtime ECHO payloads and their byte positions."""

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


def parse_control(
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
        raise AssertionError(f"expected one {label} control record: {matches}")
    values = tuple(as_float(value) for value in matches[0])
    if values != (expected,) * 3:
        raise AssertionError(f"unexpected {label} controls: {values}")


def parse_audit(
    records: list[tuple[str, int]], label: str
) -> tuple[float, float, float, float, float, int]:
    pattern = re.compile(
        rf"{re.escape(label)}\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+"
        rf"({NUMBER})\s+({NUMBER})\s+(\d+)"
    )
    matches = [
        match.groups()
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one {label} audit record: {matches}")
    values = tuple(as_float(value) for value in matches[0][:5])
    nonpositive = int(matches[0][5])
    k_effective, global_balance, group_balance, minimum, negative_mass = values
    if (
        any(not math.isfinite(value) for value in values)
        or k_effective <= 0.0
        or global_balance < 0.0
        or group_balance < 0.0
        or minimum <= 0.0
        or negative_mass != 0.0
        or nonpositive != 0
    ):
        raise AssertionError(
            f"invalid or nonpositive {label} solution: {matches[0]}"
        )
    return (*values, nonpositive)


def check_probe(
    path: Path,
) -> tuple[
    str,
    tuple[float, ...],
    tuple[float, ...],
    TerminalAudit,
    TerminalAudit | None,
]:
    text = path.read_text(errors="replace")
    records = runtime_records(text)
    if any(
        marker in text
        for marker in (
            "kernel error",
            "XABORT",
            "INVALID PROJECTED FLUX",
        )
    ):
        raise AssertionError("probe contains an abort")
    if any(
        payload == "LEVEL5-CHECKPOINT-SOLVER-COMPLETE"
        for payload, _ in records
    ):
        raise AssertionError("probe executed the comparison completion marker")

    ranks = [
        int(value)
        for payload, _ in records
        if (
            match := re.fullmatch(
                r"LEVEL5-SOLVER-SELECTED-RANK\s+(\d+)", payload
            )
        )
        for value in [match.group(1)]
    ]
    if ranks != [1]:
        raise AssertionError(f"unexpected selected-rank record: {ranks}")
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
            "the common axial operator was not assembled exactly once at "
            f"selected rank one: {actual_ranks}"
        )

    parse_control(records, "LEVEL5-SOLVER-BASE-EPS-OUT/UNK/THER", 1.0e-6)
    parse_control(records, "LEVEL5-SOLVER-HALF-EPS-OUT/UNK/THER", 5.0e-7)
    base_begin = one_record(records, "LEVEL5-SOLVER-BASE-BEGIN")[1]
    base_flu_end = one_record(records, "LEVEL5-SOLVER-BASE-FLU-END")[1]
    half_begin = one_record(records, "LEVEL5-SOLVER-HALF-BEGIN")[1]
    half_flu_end = one_record(records, "LEVEL5-SOLVER-HALF-FLU-END")[1]
    probe_end = one_record(records, "LEVEL5-SOLVER-PROBE-COMPLETE")[1]
    if not base_begin < base_flu_end < half_begin < half_flu_end < probe_end:
        raise AssertionError("invalid probe stage ordering")
    normal_end = list(
        re.finditer(
            r"^[ \t]*normal end of execution for dragon\b",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
    )
    if len(normal_end) != 1 or normal_end[0].start() <= probe_end:
        raise AssertionError("probe is truncated or lacks one Dragon normal end")

    warnings = [
        match.start()
        for match in re.finditer(r"FLU2DR: CONVERGENCE NOT REACHED", text)
    ]
    base_warnings = [pos for pos in warnings if base_begin < pos < base_flu_end]
    half_warnings = [pos for pos in warnings if half_begin < pos < half_flu_end]
    outside_warnings = [
        pos for pos in warnings if pos not in base_warnings and pos not in half_warnings
    ]
    if base_warnings or outside_warnings:
        raise AssertionError(
            "a FLU iteration-limit warning occurred outside the 5e-7 solve: "
            f"base={base_warnings}, outside={outside_warnings}"
        )

    base_scope = text[base_begin:base_flu_end]
    half_scope = text[half_begin:half_flu_end]
    base_terminal = parse_terminal_strict(
        base_scope,
        "1e-6 rank-one",
        "FLUX_BASE",
        1.0e-6,
    )
    base = parse_audit(records, "LEVEL5-SOLVER-BASE-END")
    half = parse_audit(records, "LEVEL5-SOLVER-HALF-END")
    if half_warnings:
        if len(half_warnings) != 3:
            raise AssertionError(
                "the 5e-7 failure is not the single standard FLU2DR warning "
                f"triplet: {half_warnings}"
            )
        half_contract = validate_flu_scope(
            half_scope,
            "5e-7 rank-one",
            "FLUX_HALF",
            5.0e-7,
        )
        local_warnings = list(
            re.finditer(
                r"^[ \t]*\*\*\* FLU2DR: CONVERGENCE NOT REACHED "
                r"\*\*\*[ \t]*$",
                half_scope,
                re.MULTILINE,
            )
        )
        if (
            len(local_warnings) != 3
            or not all(
                half_contract.module_begin
                < warning.start()
                < half_contract.module_end
                for warning in local_warnings
            )
            or any(
                half_scope[left.end() : right.start()].strip()
                for left, right in zip(local_warnings, local_warnings[1:])
            )
        ):
            raise AssertionError(
                "the 5e-7 failure is not one in-module standard warning triplet"
            )
        failure_footer = list(
            re.finditer(
                r"^ FLU2DR: CPU TIME=\s*\d+\.\s+EXTERNAL CONVERGENCE "
                r"(.{8}) REACHED AFTER\s+(\d+) ITERATIONS\.\s*$",
                half_scope,
                re.MULTILINE,
            )
        )
        failure_out = list(
            re.finditer(
                r"^[ \t]*OUT\(\s*(\d+)\)\s+(EIG|FLX):",
                half_scope,
                re.MULTILINE,
            )
        )
        failure_signature = [
            (int(record.group(1)), record.group(2))
            for record in failure_out[-2:]
        ]
        expected_failure = [
            (half_contract.outer_cap, "EIG"),
            (half_contract.outer_cap, "FLX"),
        ]
        failure_terminal = [
            record
            for record in failure_out
            if int(record.group(1)) == half_contract.outer_cap
        ]
        failure_preceding = [
            (int(record.group(1)), record.group(2))
            for record in failure_out[-4:-2]
        ]
        expected_preceding = [
            (half_contract.outer_cap - 1, "EIG"),
            (half_contract.outer_cap - 1, "FLX"),
        ]
        if (
            len(failure_footer) != 1
            or failure_footer[0].group(1).strip() != "*NOT*"
            or int(failure_footer[0].group(2))
            != half_contract.outer_cap
            or not failure_out
            or max(int(record.group(1)) for record in failure_out)
            != half_contract.outer_cap
            or failure_terminal != failure_out[-2:]
            or failure_signature != expected_failure
            or failure_preceding != expected_preceding
            or failure_out[-1].end() >= local_warnings[0].start()
            or local_warnings[-1].end() >= failure_footer[0].start()
            or list(
                SOLVER_RECORD.finditer(
                    half_scope,
                    failure_out[-1].end(),
                    failure_footer[0].start(),
                )
            )
            or failure_footer[0].start() >= half_contract.module_end
            or list(
                SOLVER_RECORD.finditer(
                    half_scope,
                    failure_footer[0].end(),
                    half_contract.module_end,
                )
            )
        ):
            raise AssertionError(
                "the 5e-7 warning triplet lacks its terminal EXTE-cap footer"
            )
        return "unreachable", base, half, base_terminal, None
    half_terminal = parse_terminal_strict(
        half_scope,
        "5e-7 rank-one",
        "FLUX_HALF",
        5.0e-7,
    )
    return "reachable", base, half, base_terminal, half_terminal


def check_compare(path: Path) -> tuple[float, float, float]:
    text = path.read_text(errors="replace")
    records = runtime_records(text)
    if "CONVERGENCE NOT REACHED" in text or "kernel error" in text or "XABORT" in text:
        raise AssertionError("accepted comparison contains a solver failure")
    begin = one_record(records, "LEVEL5-SOLVER-COMPARE-BEGIN")[1]
    complete = one_record(records, "LEVEL5-CHECKPOINT-SOLVER-COMPLETE")[1]
    if begin >= complete:
        raise AssertionError("invalid comparison stage ordering")

    pattern = re.compile(
        rf"LEVEL5-SOLVER-COMPARE\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    matches = [
        match.groups()
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one executed SPOCOMP result: {matches}")
    result = tuple(as_float(value) for value in matches[0])
    if any(not math.isfinite(value) or value < 0.0 for value in result):
        raise AssertionError(f"invalid SPOCOMP result: {result}")

    module = re.findall(
        rf"SPOCOMP NORMALIZED-L1 PHI/ALG-SOURCE/RHO\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})",
        text,
    )
    if len(module) != 1:
        raise AssertionError(f"expected one SPOCOMP module summary: {module}")
    module_result = tuple(as_float(value) for value in module[0])
    if any(
        not math.isclose(value, printed, rel_tol=6.0e-6, abs_tol=1.0e-15)
        for value, printed in zip(result, module_result)
    ):
        raise AssertionError(
            f"runtime/module SPOCOMP mismatch: {result}, {module_result}"
        )
    return result


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--probe":
        status, base, half, base_terminal, half_terminal = check_probe(
            Path(sys.argv[2])
        )
        if status == "unreachable":
            print(
                "LEVEL5 CHECKPOINT SOLVER UNREACHABLE: baseline 1e-6 is "
                "positive and complete; the only iteration-limit warning is "
                "the 5e-7 rank-one axial FLU solve; no SPOCOMP acceptance was run"
            )
            raise SystemExit(EXPECTED_UNREACHABLE)
        if half_terminal is None:
            raise AssertionError("missing reachable 5e-7 terminal audit")
        print(
            "LEVEL5 CHECKPOINT SOLVER PROBE REACHABLE: identical state/operator; "
            f"k 1e-6/5e-7={base[0]:.9f}/{half[0]:.9f}; both positive; "
            "terminal three-control state=STRICT/STRICT; "
            f"outer iterations={base_terminal.outer_iterations}/"
            f"{half_terminal.outer_iterations}"
        )
        return

    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: check_checkpoint_solver.py --probe PROBE_LOG | "
            "check_checkpoint_solver.py PROBE_LOG COMPARE_LOG"
        )
    status, base, half, base_terminal, half_terminal = check_probe(
        Path(sys.argv[1])
    )
    if status != "reachable":
        raise AssertionError("SPOCOMP must not be accepted after an unreachable probe")
    if half_terminal is None:
        raise AssertionError("missing reachable 5e-7 terminal audit")
    phi, source, rho = check_compare(Path(sys.argv[2]))
    print(
        "LEVEL5 CHECKPOINT SOLVER PASS: same pre-return state, track, rank-one "
        "system, and fresh-start path; both 1e-6 and 5e-7 solve positively; "
        f"k={base[0]:.9f}/{half[0]:.9f}; normalized-L1 phi={phi:.3e}; "
        f"algebraic-source={source:.3e}; delta-rho={rho:.3e}. "
        "Both terminal FLU blocks satisfy EPSOUT, EPSUNK, and EPSINR "
        f"strictly at outer iterations {base_terminal.outer_iterations}/"
        f"{half_terminal.outer_iterations}. "
        "This is one fixed-operator sensitivity span, not a convergence proof."
    )


if __name__ == "__main__":
    main()
