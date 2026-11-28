#!/usr/bin/env python3
"""Validate one strict, direct and unrelaxed Level-5 map from x7 to x8."""

from __future__ import annotations

import argparse
import filecmp
import math
import re
from pathlib import Path

import check_checkpoint_direct_map as base
import check_checkpoint_radial_solver as radial
import check_checkpoint_solver as solver


NUMBER = base.NUMBER
EPS = base.EPS


def executable_source(text: str) -> str:
    """Drop CLE-2000 comment lines before checking forbidden controls."""

    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("*")
    )


def static_contract(probe: Path, compare: Path) -> None:
    """Bind both decks to one fixed x7 -> x8 direct-map implementation."""

    probe_text = probe.read_text()
    compare_text = compare.read_text()
    mode_zero = "INTEGER compare_mode := 0 ;"
    mode_one = "INTEGER compare_mode := 1 ;"
    if probe_text.count(mode_zero) != 1 or mode_one in probe_text:
        raise AssertionError("state-eight probe must contain one compare_mode=0")
    expected_compare = probe_text.replace(mode_zero, mode_one)
    if compare_text != expected_compare:
        raise AssertionError(
            "state-eight compare deck differs by more than compare_mode 0 -> 1"
        )

    declarations = (
        r"XSM_FILE\s+STATE7_ARCH\s*::\s*FILE\s+'\./state7_complete\.xsm'\s*;",
        r"XSM_FILE\s+AX7_ARCH\s*::\s*FILE\s+'\./state7_axial\.xsm'\s*;",
        r"XSM_FILE\s+TRACK_AX\s*::\s*FILE\s+'\./solver_track\.xsm'\s*;",
        r"XSM_FILE\s+S8PRE_ARCH\s*::\s*FILE\s+'\./state8_pre_return\.xsm'\s*;",
        r"XSM_FILE\s+AX8_ARCH\s*::\s*FILE\s+'\./state8_axial\.xsm'\s*;",
        r"XSM_FILE\s+STATE8_ARCH\s*::\s*FILE\s+'\./state8_complete\.xsm'\s*;",
    )
    requirements = (
        r"REAL\s+solver_eps\s*:=\s*5\.0E-7\s*;",
        r'ECHO\s+"LEVEL5-STATE8-SELECTED-RANK"\s+1\s*;',
        r"SNAP\s*:=\s*RECOVER:\s*STATE7_ARCH\s*::\s*ITEM\s+1\s*;",
        r"GREP:\s*AX7_ARCH\s*::\s*GETVAL\s+'K-EFFECTIVE'\s+1\s+>>k7<<\s*;",
        r"MACROLIB3\s*:=\s*SPOLIB:\s*SNAP\s*::\s*;",
        r"GREP:\s*SNAP\s*::\s*GETVAL\s+'LISTDIM'\s+1\s+>>nsnap<<\s*;",
        r"IF\s+nsnap\s+3\s+=\s+THEN",
        r"SNAP\s*:=\s*SPOPROJ:\s*SNAP\s+AX7_ARCH\s+TRACK_AX\s*::\s*;",
        r"TRACK\s*:=\s*RECOVER:\s*SNAP\s*::\s*ITEM\s+3\s*;",
        r"TRACK_NEW\s+TRACK_f\s*:=\s*SALT:\s*glow_rnr\s*::\s*"
        r"EDIT\s+0\s+ANIS\s+1\s+TISO\s+48\s+100\.0\s+LONG\s*;",
        r"TRACK_NEW\s*:=\s*MCCGT:\s*TRACK_NEW\s+TRACK_f\s*::\s*"
        r"EDIT\s+0\s+GAUS\s+4\s+AAC\s+80\s+TMT\s+STIS\s+1\s+"
        r"EPSI\s+1E-5\s+MCU\s+10000\s*;",
        r"SNAP\s*:=\s*SpotRefFS\s+SNAP\s+TRACK\s+TRACK_f\s*::\s*"
        r"<<k7>>\s+<<solver_eps>>\s*;",
        r"WHILE\s+isnap\s+3\s+<\s+DO",
        r"SYSTEM_AX\s*:=\s*ASM:\s*MACROLIB3\s+TRACK_AX\s+SNAP\s*::\s*"
        r"EDIT\s+1\s+SPOD\s+1\s*;",
        r"AX8\s*:=\s*FLU:\s*MACROLIB3\s+TRACK_AX\s+SYSTEM_AX\s*::"
        r"[\s\S]*?TYPE\s+K\s+B1\s+SIGS\s+EXTE\s+500\s+<<solver_eps>>"
        r"[\s\S]*?UNKT\s+<<solver_eps>>\s+THER\s+<<solver_eps>>\s*;",
        r"AX8\s*:=\s*SPOGBAL:\s*AX8\s+TRACK_AX\s+SYSTEM_AX\s*::\s*;",
        r"S8PRE_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
        r"AX8_ARCH\s*:=\s*AX8\s*;",
        r"SNAP\s*:=\s*RECOVER:\s*S8PRE_ARCH\s*::\s*ITEM\s+1\s*;",
        r"SNAP\s*:=\s*SPOLEAK:\s*SNAP\s+AX8_ARCH\s+TRACK_AX\s*::\s*"
        r">>leak8<<\s*;",
        r"SNAP\s*:=\s*SPOCONV:\s*SNAP\s+STATE7_ARCH\s*::\s*;",
        r"STATE8_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
    )
    missing = [
        pattern
        for pattern in (*declarations, *requirements)
        if not re.search(pattern, probe_text, re.IGNORECASE)
    ]
    if missing:
        raise AssertionError(
            f"state-eight deck violates its fixed object/call contract: {missing}"
        )

    ordered_calls = (
        r"MACROLIB3\s*:=\s*SPOLIB:",
        r"SNAP\s*:=\s*SPOPROJ:",
        r"TRACK\s*:=\s*RECOVER:",
        r"TRACK_NEW\s+TRACK_f\s*:=\s*SALT:",
        r"TRACK_NEW\s*:=\s*MCCGT:",
        r"SNAP\s*:=\s*SpotRefFS",
        r"SYSTEM_AX\s*:=\s*ASM:",
        r"AX8\s*:=\s*FLU:",
        r"AX8\s*:=\s*SPOGBAL:",
        r"S8PRE_ARCH\s*:=\s*BACKUP:",
        r"AX8_ARCH\s*:=\s*AX8\s*;",
        r"SNAP\s*:=\s*SPOLEAK:",
        r"SNAP\s*:=\s*SPOCONV:",
        r"STATE8_ARCH\s*:=\s*BACKUP:",
    )
    positions = [
        re.search(pattern, probe_text, re.IGNORECASE).start()
        for pattern in ordered_calls
    ]
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        raise AssertionError("state-eight source call ordering is not x7 -> x8")

    if len(re.findall(r"\bSPOD\s+1\b", executable_source(probe_text), re.I)) != 1:
        raise AssertionError("state-eight probe must assemble rank one exactly once")
    if re.search(r"\bSPOD\s+(?!1\b)\d+", executable_source(probe_text), re.I):
        raise AssertionError("state-eight deck contains a non-rank-one assembly")
    if len(
        re.findall(
            r"^\s*SNAP\s*:=\s*SpotRefFS\b",
            executable_source(probe_text),
            re.IGNORECASE | re.MULTILINE,
        )
    ) != 1:
        raise AssertionError("state-eight deck must call SpotRefFS exactly once")
    if len(
        re.findall(
            r"^\s*AX8\s*:=\s*FLU:",
            executable_source(probe_text),
            re.IGNORECASE | re.MULTILINE,
        )
    ) != 1:
        raise AssertionError("state-eight deck must create exactly one fresh AX8 solve")

    compare_marker = probe_text.find('ECHO "LEVEL5-STATE8-COMPARE-BEGIN"')
    if compare_marker < 0:
        raise AssertionError("state-eight deck lacks the guarded compare branch")
    probe_branch = executable_source(probe_text[:compare_marker])
    compare_branch = executable_source(probe_text[compare_marker:])
    call = lambda name, scope: re.findall(  # noqa: E731
        rf"^\s*(?:[A-Za-z0-9_]+(?:\s+[A-Za-z0-9_]+)*\s*:=\s*)?{name}:",
        scope,
        re.IGNORECASE | re.MULTILINE,
    )
    if call("SPOLEAK", probe_branch) or call("SPOCONV", probe_branch):
        raise AssertionError("state-eight probe branch contains a direct return")
    if not (
        len(call("SPOLEAK", compare_branch))
        == len(call("SPOCONV", compare_branch))
        == len(call("BACKUP", compare_branch))
        == 1
    ):
        raise AssertionError("state-eight compare must contain one return/compare/backup")
    for forbidden_call in (
        "SPOLIB",
        "SPOPROJ",
        "SALT",
        "MCCGT",
        "ASM",
        "FLU",
        "SPOGBAL",
    ):
        if call(forbidden_call, compare_branch):
            raise AssertionError(
                f"state-eight compare reruns forbidden module {forbidden_call}"
            )
    if re.search(r"\bSpotRefFS\b", compare_branch, re.IGNORECASE):
        raise AssertionError("state-eight compare reruns radial fixed-source transport")

    forbidden_controls = (
        r"\bALPHA\b",
        r"\bOMEGA\b",
        r"\bDAMP\w*\b",
        r"\bRELAX\w*\b",
        r"\bFITT?ED\b",
        r"3\.125\s*[EeDd]?\s*-\s*0?8",
    )
    executable = executable_source(probe_text)
    if any(re.search(pattern, executable, re.I) for pattern in forbidden_controls):
        raise AssertionError(
            "state-eight deck contains relaxation, fitting, or the forbidden 3.125e-8 control"
        )


def parse_radial_planes(
    records: list[tuple[str, int]],
) -> list[tuple[int, float, float, float]]:
    pattern = re.compile(
        rf"LEVEL5-STATE8-RADIAL-PLANE\s+(\d+)\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    planes = [
        (
            int(match.group(1)),
            base.as_float(match.group(2)),
            base.as_float(match.group(3)),
            base.as_float(match.group(4)),
        )
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if [plane[0] for plane in planes] != [1, 2, 3]:
        raise AssertionError(f"state-eight radial plane order is not 1/2/3: {planes}")
    if any(
        not math.isfinite(value)
        for plane in planes
        for value in plane[1:]
    ) or any(
        l2 < 0.0 or balance < 0.0 or minimum <= 0.0
        for _, l2, balance, minimum in planes
    ):
        raise AssertionError(f"invalid state-eight radial result: {planes}")
    return planes


def parse_axial_terminal(scope: str) -> tuple[solver.TerminalAudit, float]:
    """Validate the fresh formal-style AX8 solve from full-precision records."""

    assignments = list(
        re.finditer(
            r"^<\|AX8 := FLU: MACROLIB3 TRACK_AX SYSTEM_AX ::",
            scope,
            re.MULTILINE,
        )
    )
    begins = list(re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", scope, re.M))
    ends = list(re.finditer(r"^->@END MODULE\s+: FLU:[ \t]*$", scope, re.M))
    outer = list(
        re.finditer(
            rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
            rf"MAXOUT=\s*(\d+) KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) "
            rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) "
            rf"EUNK-VALID=(\d+)\s*$",
            scope,
            re.MULTILINE,
        )
    )
    inner = list(
        re.finditer(
            rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
            rf"MAXINR=\s*(\d+) EINR=\s*({NUMBER}) EPSINR=\s*({NUMBER}) "
            rf"IGDEB=\s*(\d+) STATE=(\d+) NGRP=\s*(\d+)\s*$",
            scope,
            re.MULTILINE,
        )
    )
    if not (
        len(assignments) == len(begins) == len(ends) == len(outer) == len(inner) == 1
        and assignments[0].start()
        < begins[0].start()
        < outer[0].start()
        < inner[0].start()
        < ends[0].start()
    ):
        raise AssertionError("AX8 FLU scope is incomplete or misordered")
    if "CONVERGENCE NOT REACHED" in scope or "FLU2DR-DIAG" in scope:
        raise AssertionError("AX8 FLU scope contains a failure exit")

    out = outer[0].groups()
    inn = inner[0].groups()
    outer_iterations = int(out[0])
    inner_iterations = int(inn[0])
    keff = base.as_float(out[2])
    eext, epsout = base.as_float(out[3]), base.as_float(out[4])
    eunk, epsunk = base.as_float(out[5]), base.as_float(out[6])
    einr, epsinr = base.as_float(inn[2]), base.as_float(inn[3])
    values = (keff, eext, epsout, eunk, epsunk, einr, epsinr)
    if any(not math.isfinite(value) or value < 0.0 for value in values):
        raise AssertionError(f"invalid AX8 terminal values: {values}")
    if (
        not 2 <= outer_iterations <= 500
        or int(out[1]) != 500
        or keff <= 0.0
        or int(out[7]) != 1
        or not 1 <= inner_iterations <= 740
        or int(inn[1]) != 740
        or int(inn[4]) != 371
        or int(inn[5]) != 1
        or int(inn[6]) != 370
        or any(base.f32(value) != base.f32(EPS) for value in (epsout, epsunk, epsinr))
        or eext >= epsout
        or eunk >= epsunk
        or einr >= epsinr
    ):
        raise AssertionError("AX8 FLU did not satisfy all three strict 5e-7 gates")
    return (
        solver.TerminalAudit(
            outer_iterations=outer_iterations,
            inner_iterations=inner_iterations,
            eigenvalue_residual=eext,
            outer_flux_residual=eunk,
            inner_flux_residual=einr,
            tolerance=EPS,
            first_unconverged_group=int(inn[4]),
        ),
        keff,
    )


def check_probe(path: Path, state8_pre: Path, axial8: Path) -> dict[str, object]:
    text = path.read_text(errors="replace")
    base.normal_log(text, "state-eight probe")
    if "CONVERGENCE NOT REACHED" in text or "FLU2DR-DIAG" in text:
        raise AssertionError("state-eight probe contains an unaccepted solve")
    modules = base.module_census(text)
    expected_counts = {
        "FLU": 4,
        "ASM": 4,
        "SPOLIB": 1,
        "SPOPROJ": 1,
        "SALT": 1,
        "MCCGT": 1,
        "SPOFSRC": 3,
        "SPOFCHK": 3,
        "SPOGBAL": 1,
    }
    for module, expected in expected_counts.items():
        if modules.count(module) != expected:
            raise AssertionError(
                f"state-eight probe {module} census={modules.count(module)}, "
                f"expected={expected}"
            )
    if modules.count("SPOLEAK") or modules.count("SPOCONV"):
        raise AssertionError("state-eight probe executed its guarded direct return")

    records = solver.runtime_records(text)
    solver.parse_control(records, "LEVEL5-STATE8-SOLVER-EPS-OUT/UNK/THER", EPS)
    rank, _ = base.one_echo(records, "LEVEL5-STATE8-SELECTED-RANK", 1)
    count, _ = base.one_echo(records, "LEVEL5-STATE8-RADIAL-COUNT", 1)
    if rank != (1.0,) or count != (3.0,):
        raise AssertionError(f"unexpected state-eight rank/plane count: {rank}/{count}")

    step = solver.one_record(records, "LEVEL5-STATE8-STEP-BEGIN")[1]
    radial_begin = solver.one_record(records, "LEVEL5-STATE8-RADIAL-BEGIN")[1]
    radial_end = solver.one_record(records, "LEVEL5-STATE8-RADIAL-END")[1]
    axial_begin = solver.one_record(records, "LEVEL5-STATE8-AXIAL-BEGIN")[1]
    axial_flu_end = solver.one_record(records, "LEVEL5-STATE8-AXIAL-FLU-END")[1]
    _, axial_end = base.one_echo(records, "LEVEL5-STATE8-AXIAL-END", 6)
    complete = solver.one_record(records, "LEVEL5-STATE8-PROBE-COMPLETE")[1]
    if not (
        step
        < radial_begin
        < radial_end
        < axial_begin
        < axial_flu_end
        < axial_end
        < complete
    ):
        raise AssertionError("state-eight probe marker order is invalid")

    trace = base.module_trace(text)
    singleton = {
        module: [position for name, position in trace if name == module]
        for module in ("SPOLIB", "SPOPROJ", "SALT", "MCCGT", "SPOGBAL")
    }
    if any(len(positions) != 1 for positions in singleton.values()):
        raise AssertionError(f"invalid state-eight singleton trace: {singleton}")
    track_recover = [
        position
        for name, position in trace
        if name == "RECOVER"
        and singleton["SPOPROJ"][0] < position < singleton["SALT"][0]
    ]
    if len(track_recover) != 1 or not (
        step
        < singleton["SPOLIB"][0]
        < singleton["SPOPROJ"][0]
        < track_recover[0]
        < singleton["SALT"][0]
        < singleton["MCCGT"][0]
        < radial_begin
    ):
        raise AssertionError("state-eight projection/track recovery order is invalid")

    radial_core = [
        name
        for name, position in trace
        if radial_begin < position < radial_end
        and name in ("SPOFSRC", "ASM", "FLU", "SPOFCHK")
    ]
    if radial_core != ["SPOFSRC", "ASM", "FLU", "SPOFCHK"] * 3:
        raise AssertionError(f"state-eight radial module order is invalid: {radial_core}")
    axial_asm = [
        position for name, position in trace if name == "ASM" and position > radial_end
    ]
    axial_flu = [
        position for name, position in trace if name == "FLU" and position > radial_end
    ]
    pre_backups = [
        position
        for name, position in trace
        if name == "BACKUP" and axial_end < position < complete
    ]
    if not (
        len(axial_asm) == len(axial_flu) == len(pre_backups) == 1
        and radial_end
        < axial_asm[0]
        < axial_begin
        < axial_flu[0]
        < axial_flu_end
        < singleton["SPOGBAL"][0]
        < axial_end
        < pre_backups[0]
        < complete
    ):
        raise AssertionError("state-eight axial/archive module order is invalid")

    radial.check_terminal_scope(
        text, radial_begin, radial_end, "state7-to-state8 radial branch", EPS
    )
    base.require_printed_strict_terminals(
        text[radial_begin:radial_end], 3, "state7-to-state8 radial branch"
    )
    planes = parse_radial_planes(records)
    if len(re.findall(r"^SPOFCHK L2/MAX/RBAL/MIN/QSUM", text, re.M)) != 3:
        raise AssertionError("state-eight probe lacks exactly three SPOFCHK audits")

    terminal, terminal_keff = parse_axial_terminal(text[axial_begin:axial_flu_end])
    base.require_printed_strict_terminals(text, 4, "state-eight four-solve probe")
    modal_ranks = [
        tuple(int(value) for value in match)
        for match in re.findall(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    ]
    if modal_ranks != [(1, 1, 3)]:
        raise AssertionError(f"AX8 operator is not rank one: {modal_ranks}")
    axial, _ = base.one_echo(records, "LEVEL5-STATE8-AXIAL-END", 6)
    k8, gbal, gmax, pmin, nmas, nonpositive = axial
    if (
        any(not math.isfinite(value) for value in axial)
        or k8 <= 0.0
        or min(gbal, gmax, nmas) < 0.0
        or pmin <= 0.0
        or nonpositive != 0.0
        or k8 != base.echo_real(terminal_keff)
    ):
        raise AssertionError(f"invalid AX8 positivity/balance audit: {axial}")

    for output in (state8_pre, axial8):
        if not output.is_file() or output.stat().st_size == 0:
            raise AssertionError(f"missing state-eight probe output: {output}")
    return {
        "planes": planes,
        "terminal": terminal,
        "terminal_keff": terminal_keff,
        "axial": axial,
    }


def parse_compare(path: Path) -> dict[str, object]:
    text = path.read_text(errors="replace")
    base.normal_log(text, f"state-eight comparison {path.name}")
    if "CONVERGENCE NOT REACHED" in text or "FLU2DR-DIAG" in text:
        raise AssertionError("state-eight comparison contains a solver diagnostic")
    modules = base.module_census(text)
    if modules.count("SPOLEAK") != 1 or modules.count("SPOCONV") != 1:
        raise AssertionError(f"state-eight comparison lacks one direct map: {modules}")
    if any(
        modules.count(module)
        for module in (
            "FLU",
            "ASM",
            "SPOLIB",
            "SPOPROJ",
            "SALT",
            "MCCGT",
            "SPOGBAL",
            "SPOFSRC",
            "SPOFCHK",
        )
    ):
        raise AssertionError(f"state-eight comparison reran a guarded solve: {modules}")
    if [
        module for module in modules if module in ("SPOLEAK", "SPOCONV", "BACKUP")
    ] != ["SPOLEAK", "SPOCONV", "BACKUP"]:
        raise AssertionError("state-eight comparison module order is invalid")

    records = solver.runtime_records(text)
    begin = solver.one_record(records, "LEVEL5-STATE8-COMPARE-BEGIN")[1]
    result, result_pos = base.one_echo(records, "LEVEL5-STATE8-RESULT", 6)
    complete = solver.one_record(records, "LEVEL5-STATE8-COMPARE-COMPLETE")[1]
    if not begin < result_pos < complete:
        raise AssertionError("state-eight comparison marker order is invalid")

    direct, stored_k = base.direct_records(text)
    module_residual = [
        tuple(base.as_float(value) for value in match)
        for match in re.findall(
            rf"SPOCONV RRHO/RLEAK/RPHI\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})",
            text,
        )
    ]
    primitives = [
        tuple(base.as_float(value) for value in match)
        for match in re.findall(
            rf"SPOCONV PHI DOT/NC2/NP2/RES2/SCALE\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})",
            text,
        )
    ]
    if len(module_residual) != 1 or len(primitives) != 1:
        raise AssertionError("state-eight comparison lacks SPOCONV primitives")
    k7_echo, k8_echo, leak_echo, *echo_residual = result
    if (
        any(not math.isfinite(value) for value in result)
        or min(k7_echo, k8_echo) <= 0.0
        or leak_echo < 0.0
        or any(value < 0.0 for value in echo_residual)
        or k8_echo != base.echo_real(stored_k)
        or not math.isclose(
            leak_echo, direct[0], rel_tol=6.0e-6, abs_tol=5.0e-15
        )
    ):
        raise AssertionError("state-eight result disagrees with SPOLEAK primitives")
    if any(
        not math.isclose(value, module, rel_tol=6.0e-6, abs_tol=1.0e-15)
        for value, module in zip(echo_residual, module_residual[0])
    ):
        raise AssertionError("state-eight echoed/module residuals differ")
    return {
        "result": result,
        "direct": direct,
        "k8": stored_k,
        "residual": tuple(echo_residual),
        "module_residual": module_residual[0],
        "primitive": primitives[0],
    }


def check_final(
    compare_a: Path,
    compare_b: Path,
    state8_a: Path,
    state8_b: Path,
    previous: dict[str, object],
    probe: dict[str, object],
) -> dict[str, object]:
    first = parse_compare(compare_a)
    second = parse_compare(compare_b)
    if first != second:
        raise AssertionError("the two state-eight comparison outputs differ")
    if not state8_a.is_file() or not state8_b.is_file() or not filecmp.cmp(
        state8_a, state8_b, shallow=False
    ):
        raise AssertionError("the two completed state-eight XSM files differ")

    direct7 = previous["direct"]
    direct8 = first["direct"]
    k7 = float(previous["k7"])
    k8 = float(first["k8"])
    if first["result"][0] != base.echo_real(k7):
        raise AssertionError("state-eight comparison does not retain upstream K7")
    if base.f32(float(probe["terminal_keff"])) != k8:
        raise AssertionError("AX8 terminal K and state-eight direct-return K differ")

    expected_rho = abs(1.0 / k8 - 1.0 / k7)
    leak_scale = max(
        *(abs(value) for value in direct7[1:]),
        *(abs(value) for value in direct8[1:]),
    )
    expected_leak = 0.0 if leak_scale == 0.0 else direct8[0] / leak_scale
    dot, norm_current2, norm_previous2, residual2, phi_scale = first["primitive"]
    primitive_values = (dot, norm_current2, norm_previous2, residual2, phi_scale)
    if (
        any(not math.isfinite(value) for value in primitive_values)
        or norm_current2 <= 0.0
        or norm_previous2 <= 0.0
        or residual2 < 0.0
    ):
        raise AssertionError(f"invalid state-eight SPOCONV primitives: {primitive_values}")
    if not math.isclose(
        phi_scale, dot / norm_previous2, rel_tol=2.0e-14, abs_tol=1.0e-15
    ):
        raise AssertionError("state-eight global flux scale is inconsistent")
    expected_phi = math.sqrt(residual2 / norm_current2)
    expected = (expected_rho, expected_leak, expected_phi)
    residual = first["residual"]
    if any(
        not math.isclose(value, reconstructed, rel_tol=8.0e-6, abs_tol=1.0e-14)
        for value, reconstructed in zip(residual, expected)
    ):
        raise AssertionError(
            f"independent state-eight residual reconstruction failed: "
            f"{residual}/{expected}"
        )

    previous_residual = previous["residual"]
    ratios = tuple(
        math.inf if old == 0.0 else new / old
        for new, old in zip(residual, previous_residual)
    )
    return {
        "residual": residual,
        "previous": previous_residual,
        "ratios": ratios,
        "gate_met": max(residual) <= EPS,
        "state8_sha256": base.sha256(state8_a),
    }


def check_previous(
    compare_a: Path,
    compare_b: Path,
    state: Path,
    check_log: Path,
) -> dict[str, object]:
    """Bind the canonical x7 input to both comparisons and its accepted check."""

    first = base.parse_compare(compare_a)
    second = base.parse_compare(compare_b)
    if first != second:
        raise AssertionError("the two upstream x7 comparison outputs differ")
    if not state.is_file() or state.stat().st_size == 0:
        raise AssertionError("the canonical upstream state-seven XSM is missing")
    check_text = check_log.read_text(errors="replace")
    accepted_hashes = re.findall(
        r"completed x7 archives are byte-identical\s*"
        r"\(sha256=([0-9a-f]{64})\)",
        check_text,
        re.IGNORECASE,
    )
    if len(accepted_hashes) != 1:
        raise AssertionError("upstream direct-map check lacks one accepted x7 hash")
    actual_hash = base.sha256(state)
    if actual_hash.lower() != accepted_hashes[0].lower():
        raise AssertionError(
            "canonical state-seven XSM hash differs from the accepted upstream check"
        )
    return first


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate one strict unrelaxed Level-5 x7 -> x8 continuation."
    )
    parser.add_argument("--probe-deck", type=Path, required=True)
    parser.add_argument("--compare-deck", type=Path, required=True)
    parser.add_argument("--previous-compare-a", type=Path, required=True)
    parser.add_argument("--previous-compare-b", type=Path, required=True)
    parser.add_argument("--previous-state", type=Path, required=True)
    parser.add_argument("--previous-check", type=Path, required=True)
    parser.add_argument("--probe-log", type=Path, required=True)
    parser.add_argument("--state8-pre", type=Path, required=True)
    parser.add_argument("--axial8", type=Path, required=True)
    parser.add_argument("--compare-a", type=Path)
    parser.add_argument("--compare-b", type=Path)
    parser.add_argument("--state8-a", type=Path)
    parser.add_argument("--state8-b", type=Path)
    parser.add_argument("--stage", choices=("probe", "final"), required=True)
    return parser.parse_args()


def required_paths(args: argparse.Namespace, names: tuple[str, ...]) -> list[Path]:
    paths = [getattr(args, name) for name in names]
    if any(path is None for path in paths):
        raise AssertionError(f"stage {args.stage} lacks required arguments: {names}")
    return paths


def main() -> None:
    args = parse_args()
    static_contract(args.probe_deck, args.compare_deck)
    previous = check_previous(
        args.previous_compare_a,
        args.previous_compare_b,
        args.previous_state,
        args.previous_check,
    )
    probe = check_probe(args.probe_log, args.state8_pre, args.axial8)
    if args.stage == "probe":
        terminal = probe["terminal"]
        planes = probe["planes"]
        print(
            "LEVEL5 STATE8 PROBE PASS: the fixed x7 -> x8 direct map used "
            "rank one and no relaxation; exactly three positive radial "
            "fixed-source solves and one positive fresh axial solve passed "
            "all strict 5e-7 terminal gates; "
            f"radial balance max={max(item[2] for item in planes):.3e}; "
            f"AX8 outer iterations={terminal.outer_iterations}; no x8 leakage "
            "return was executed in probe mode."
        )
        return

    final_paths = required_paths(
        args, ("compare_a", "compare_b", "state8_a", "state8_b")
    )
    result = check_final(*final_paths, previous, probe)
    residual = result["residual"]
    previous = result["previous"]
    ratios = result["ratios"]
    print(
        "LEVEL5 STATE8 PASS (LOCAL DYNAMICS ONLY): two independent x8 "
        "comparison outputs agree and completed archives are byte-identical "
        f"(sha256={result['state8_sha256']}); x7 residual="
        f"({previous[0]:.9e},{previous[1]:.9e},{previous[2]:.9e}); "
        f"x8 residual=({residual[0]:.9e},{residual[1]:.9e},"
        f"{residual[2]:.9e}); x8/x7 ratios=({ratios[0]:.6g},"
        f"{ratios[1]:.6g},{ratios[2]:.6g}); coupled gate="
        f"{'MET' if result['gate_met'] else 'NOT MET'}. This single additional "
        "continuation does not establish convergence, divergence, or contraction."
    )


if __name__ == "__main__":
    main()
