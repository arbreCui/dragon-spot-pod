#!/usr/bin/env python3
"""Validate one deterministic, unrelaxed Level-5 map from state 6 to 7."""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import math
import re
import struct
from pathlib import Path

import check_checkpoint_radial_solver as radial
import check_checkpoint_solver as solver


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
EPS = 5.0e-7


def as_float(value: str) -> float:
    return float(value.replace("D", "E").replace("d", "e"))


def f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def echo_real(value: float) -> float:
    return float(f"{f32(value):.6e}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normal_log(text: str, label: str) -> None:
    lowered = text.lower()
    if any(token in lowered for token in ("xabort", "kernel error")):
        raise AssertionError(f"{label} contains a Dragon abort")
    endings = re.findall(
        r"^[ \t]*normal end of execution for dragon\b",
        text,
        re.IGNORECASE | re.MULTILINE,
    )
    if len(endings) != 1:
        raise AssertionError(f"{label} lacks one normal Dragon termination")


def module_census(text: str) -> list[str]:
    begins = re.findall(
        r"^->@BEGIN MODULE :\s*([A-Za-z0-9]+):[ \t]*$", text, re.MULTILINE
    )
    ends = re.findall(
        r"^->@END MODULE\s+:\s*([A-Za-z0-9]+):[ \t]*$", text, re.MULTILINE
    )
    if begins != ends:
        raise AssertionError(f"module begin/end census differs: {begins}/{ends}")
    return begins


def module_trace(text: str) -> list[tuple[str, int]]:
    return [
        (match.group(1), match.start())
        for match in re.finditer(
            r"^->@BEGIN MODULE :\s*([A-Za-z0-9]+):[ \t]*$",
            text,
            re.MULTILINE,
        )
    ]


def one_echo(
    records: list[tuple[str, int]], label: str, count: int = 0
) -> tuple[tuple[float, ...], int]:
    suffix = "" if count == 0 else rf"\s+" + rf"\s+".join([f"({NUMBER})"] * count)
    pattern = re.compile(rf"{re.escape(label)}{suffix}")
    matches = [
        (tuple(as_float(value) for value in match.groups()), position)
        for payload, position in records
        if (match := pattern.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected one {label} record: {matches}")
    return matches[0]


def direct_records(text: str) -> tuple[tuple[float, float, float], float]:
    direct = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"^SPOLEAK DIRECT ERROR/MIN/MAX\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            re.MULTILINE,
        )
    ]
    stored_k = [
        as_float(value)
        for value in re.findall(
            rf"^SPOLEAK ITER K\s+({NUMBER})\s*$", text, re.MULTILINE
        )
    ]
    if len(direct) != 1 or len(stored_k) != 1:
        raise AssertionError(
            f"expected one SPOLEAK primitive record: {direct}/{stored_k}"
        )
    if (
        any(not math.isfinite(value) for value in (*direct[0], stored_k[0]))
        or direct[0][0] < 0.0
        or stored_k[0] <= 0.0
    ):
        raise AssertionError(f"invalid SPOLEAK primitives: {direct}/{stored_k}")
    return direct[0], stored_k[0]


def static_contract(state6: Path, probe: Path, compare: Path) -> None:
    state6_text = state6.read_text()
    probe_text = probe.read_text()
    compare_text = compare.read_text()

    required_state6 = (
        r"SNAP\s*:=\s*SPOLEAK:\s*SNAP\s+AX6_ARCH\s+TRACK_AX\s*::\s*"
        r">>leak6<<\s*;",
        r"STATE6_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
    )
    if any(not re.search(pattern, state6_text, re.IGNORECASE) for pattern in required_state6):
        raise AssertionError("state-six deck does not contain the direct reconstruction")
    if re.search(r"^\s*(?:\w+\s*:=\s*)?(?:FLU|ASM|SPOPROJ|SPOCONV):", state6_text, re.MULTILINE):
        raise AssertionError("state-six reconstruction contains an outer-map operation")

    if probe_text.count("INTEGER compare_mode := 0 ;") != 1:
        raise AssertionError("direct-map probe must default to compare_mode=0")
    expected_compare = probe_text.replace(
        "INTEGER compare_mode := 0 ;", "INTEGER compare_mode := 1 ;"
    )
    if compare_text != expected_compare:
        raise AssertionError("compare deck differs by more than the guarded mode literal")

    requirements = (
        r"REAL\s+solver_eps\s*:=\s*5\.0E-7\s*;",
        r"MACROLIB3\s*:=\s*SPOLIB:\s*SNAP\s*::\s*;",
        r"SNAP\s*:=\s*SPOPROJ:\s*SNAP\s+AX6_ARCH\s+TRACK_AX\s*::\s*;",
        r"TRACK\s*:=\s*RECOVER:\s*SNAP\s*::\s*ITEM\s+3\s*;",
        r"TRACK_NEW\s+TRACK_f\s*:=\s*SALT:\s*glow_rnr\s*::\s*"
        r"EDIT\s+0\s+ANIS\s+1\s+TISO\s+48\s+100\.0\s+LONG\s*;",
        r"TRACK_NEW\s*:=\s*MCCGT:\s*TRACK_NEW\s+TRACK_f\s*::\s*"
        r"EDIT\s+0\s+GAUS\s+4\s+AAC\s+80\s+TMT\s+STIS\s+1\s+"
        r"EPSI\s+1E-5\s+MCU\s+10000\s*;",
        r"SNAP\s*:=\s*SpotRefFS\s+SNAP\s+TRACK\s+TRACK_f\s*::\s*"
        r"<<k6>>\s+<<solver_eps>>\s*;",
        r"SYSTEM_AX\s*:=\s*ASM:\s*MACROLIB3\s+TRACK_AX\s+SNAP\s*::\s*"
        r"EDIT\s+1\s+SPOD\s+1\s*;",
        r"AX7\s*:=\s*FLU:\s*MACROLIB3\s+TRACK_AX\s+SYSTEM_AX\s*::[\s\S]*?"
        r"EXTE\s+500\s+<<solver_eps>>[\s\S]*?UNKT\s+<<solver_eps>>\s+"
        r"THER\s+<<solver_eps>>\s*;",
        r"SNAP\s*:=\s*SPOLEAK:\s*SNAP\s+AX7_ARCH\s+TRACK_AX\s*::\s*"
        r">>leak7<<\s*;",
        r"SNAP\s*:=\s*SPOCONV:\s*SNAP\s+STATE6_ARCH\s*::\s*;",
        r"S7PRE_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
        r"AX7_ARCH\s*:=\s*AX7\s*;",
    )
    if any(not re.search(pattern, probe_text, re.IGNORECASE) for pattern in requirements):
        raise AssertionError("direct-map deck violates its fixed call sequence")
    ordered_calls = (
        r"MACROLIB3\s*:=\s*SPOLIB:",
        r"SNAP\s*:=\s*SPOPROJ:",
        r"TRACK\s*:=\s*RECOVER:",
        r"TRACK_NEW\s+TRACK_f\s*:=\s*SALT:",
        r"TRACK_NEW\s*:=\s*MCCGT:",
        r"SNAP\s*:=\s*SpotRefFS",
        r"SYSTEM_AX\s*:=\s*ASM:",
        r"AX7\s*:=\s*FLU:",
        r"AX7\s*:=\s*SPOGBAL:",
        r"S7PRE_ARCH\s*:=\s*BACKUP:",
        r"AX7_ARCH\s*:=\s*AX7\s*;",
        r"SNAP\s*:=\s*SPOLEAK:",
        r"SNAP\s*:=\s*SPOCONV:",
        r"STATE7_ARCH\s*:=\s*BACKUP:",
    )
    positions = [
        re.search(pattern, probe_text, re.IGNORECASE).start()
        for pattern in ordered_calls
    ]
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        raise AssertionError("direct-map source call ordering is not the declared map")

    executable = "\n".join(
        line for line in probe_text.splitlines() if not line.lstrip().startswith("*")
    )
    forbidden = (
        r"\bALPHA\b",
        r"\bOMEGA\b",
        r"\bDAMP\w*\b",
        r"\bFITT?ED\b",
        r"3\.125\s*E?-?8",
    )
    if any(re.search(pattern, executable, re.IGNORECASE) for pattern in forbidden):
        raise AssertionError("direct-map deck contains a forbidden model control")


def check_state6(
    log_a: Path,
    log_b: Path,
    xsm_a: Path,
    xsm_b: Path,
    formal_log: Path,
) -> dict[str, object]:
    formal = formal_log.read_text(errors="replace")
    formal_direct_all = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"^SPOLEAK DIRECT ERROR/MIN/MAX\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            formal,
            re.MULTILINE,
        )
    ]
    formal_k_all = [
        as_float(value)
        for value in re.findall(
            rf"^SPOLEAK ITER K\s+({NUMBER})\s*$", formal, re.MULTILINE
        )
    ]
    if not formal_direct_all or not formal_k_all:
        raise AssertionError("formal log lacks its state-six SPOLEAK anchor")
    expected = (formal_direct_all[-1], formal_k_all[-1])

    canonical: list[tuple[object, ...]] = []
    for label, path in (("state6-A", log_a), ("state6-B", log_b)):
        text = path.read_text(errors="replace")
        normal_log(text, label)
        modules = module_census(text)
        if modules.count("SPOLEAK") != 1 or any(
            module in modules for module in ("FLU", "ASM", "SPOPROJ", "SPOCONV")
        ):
            raise AssertionError(f"{label} is not reconstruction-only: {modules}")
        if [module for module in modules if module in ("SPOLEAK", "BACKUP")] != [
            "SPOLEAK",
            "BACKUP",
        ]:
            raise AssertionError(f"{label} reconstruction order is invalid")
        records = solver.runtime_records(text)
        begin = solver.one_record(records, "LEVEL5-DIRECT-MAP-STATE6-BEGIN")[1]
        complete = solver.one_record(
            records, "LEVEL5-DIRECT-MAP-STATE6-COMPLETE"
        )[1]
        values, summary_pos = one_echo(records, "LEVEL5-DIRECT-MAP-STATE6", 2)
        if not begin < summary_pos < complete:
            raise AssertionError(f"{label} state-six marker ordering is invalid")
        direct, stored_k = direct_records(text)
        if (direct, stored_k) != expected:
            raise AssertionError(
                f"{label} does not reproduce formal state six: "
                f"{(direct, stored_k)} != {expected}"
            )
        if values[0] != echo_real(stored_k) or not math.isclose(
            values[1], direct[0], rel_tol=6.0e-6, abs_tol=5.0e-15
        ):
            raise AssertionError(f"{label} echoed reconstruction summary disagrees")
        canonical.append((direct, stored_k, values))

    if canonical[0] != canonical[1]:
        raise AssertionError("the two state-six reconstruction logs differ")
    if not xsm_a.is_file() or not xsm_b.is_file() or not filecmp.cmp(
        xsm_a, xsm_b, shallow=False
    ):
        raise AssertionError("the two reconstructed state-six XSM files differ")
    return {
        "direct": expected[0],
        "k": expected[1],
        "xsm_sha256": sha256(xsm_a),
    }


def parse_radial_planes(
    records: list[tuple[str, int]],
) -> list[tuple[int, float, float, float]]:
    pattern = re.compile(
        rf"LEVEL5-DIRECT-MAP-RADIAL-PLANE\s+(\d+)\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})"
    )
    planes = [
        (
            int(match.group(1)),
            as_float(match.group(2)),
            as_float(match.group(3)),
            as_float(match.group(4)),
        )
        for payload, _ in records
        if (match := pattern.fullmatch(payload))
    ]
    if [item[0] for item in planes] != [1, 2, 3]:
        raise AssertionError(f"radial plane order is not 1/2/3: {planes}")
    if any(
        not math.isfinite(value)
        for plane in planes
        for value in plane[1:]
    ) or any(l2 < 0.0 or balance < 0.0 or minimum <= 0.0 for _, l2, balance, minimum in planes):
        raise AssertionError(f"invalid radial fixed-source result: {planes}")
    return planes


def require_printed_strict_terminals(
    scope: str, expected_count: int, label: str
) -> None:
    """Require the full-precision terminal residuals to be strictly below targets."""

    outer = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"^ FLU2DR-TERM OUTER-GATE=PASS .*?EEXT=\s*({NUMBER}) "
            rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) "
            rf"EUNK-VALID=1\s*$",
            scope,
            re.MULTILINE,
        )
    ]
    inner = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"^ FLU2DR-TERM INNER-TERMINAL .*?EINR=\s*({NUMBER}) "
            rf"EPSINR=\s*({NUMBER}) .*?STATE=1 .*?NGRP=\s*370\s*$",
            scope,
            re.MULTILINE,
        )
    ]
    if len(outer) != expected_count or len(inner) != expected_count:
        raise AssertionError(
            f"{label} lacks {expected_count} full-precision strict terminal pairs"
        )
    if any(not (eext < epsout and eunk < epsunk) for eext, epsout, eunk, epsunk in outer):
        raise AssertionError(f"{label} outer residual is not strictly below target")
    if any(not (einr < epsinr) for einr, epsinr in inner):
        raise AssertionError(f"{label} inner residual is not strictly below target")


def parse_quiet_axial_terminal(
    scope: str,
) -> tuple[solver.TerminalAudit, float]:
    """Validate one formal-style EDIT -3 axial success using full-precision records."""

    assignments = list(
        re.finditer(r"^<\|AX7 := FLU: MACROLIB3 TRACK_AX SYSTEM_AX ::", scope, re.MULTILINE)
    )
    begins = list(re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", scope, re.MULTILINE))
    ends = list(re.finditer(r"^->@END MODULE\s+: FLU:[ \t]*$", scope, re.MULTILINE))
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
        raise AssertionError("state-seven quiet FLU scope is incomplete or misordered")
    if "CONVERGENCE NOT REACHED" in scope or "FLU2DR-DIAG" in scope:
        raise AssertionError("state-seven quiet FLU scope contains a failure exit")

    out = outer[0].groups()
    inn = inner[0].groups()
    outer_iterations = int(out[0])
    inner_iterations = int(inn[0])
    keff = as_float(out[2])
    eext, epsout = as_float(out[3]), as_float(out[4])
    eunk, epsunk = as_float(out[5]), as_float(out[6])
    einr, epsinr = as_float(inn[2]), as_float(inn[3])
    values = (keff, eext, epsout, eunk, epsunk, einr, epsinr)
    if any(not math.isfinite(value) or value < 0.0 for value in values):
        raise AssertionError(f"invalid state-seven terminal values: {values}")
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
        or any(f32(value) != f32(EPS) for value in (epsout, epsunk, epsinr))
        or eext >= epsout
        or eunk >= epsunk
        or einr >= epsinr
    ):
        raise AssertionError("state-seven axial FLU did not satisfy all strict gates")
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


def check_probe(
    path: Path,
    state7_pre: Path,
    axial7: Path,
) -> dict[str, object]:
    text = path.read_text(errors="replace")
    normal_log(text, "direct-map probe")
    if "CONVERGENCE NOT REACHED" in text or "FLU2DR-DIAG" in text:
        raise AssertionError("direct-map probe contains an unaccepted FLU solve")
    modules = module_census(text)
    expected_counts = {
        "FLU": 4,
        "ASM": 4,
        "SPOPROJ": 1,
        "SPOLIB": 1,
        "SPOGBAL": 1,
        "SALT": 1,
        "MCCGT": 1,
        "SPOFSRC": 3,
        "SPOFCHK": 3,
    }
    for module, expected in expected_counts.items():
        if modules.count(module) != expected:
            raise AssertionError(
                f"direct-map probe {module} census={modules.count(module)}, "
                f"expected={expected}"
            )
    if modules.count("SPOLEAK") or modules.count("SPOCONV"):
        raise AssertionError("probe executed the guarded state-seven comparison")

    records = solver.runtime_records(text)
    solver.parse_control(
        records, "LEVEL5-DIRECT-MAP-SOLVER-EPS-OUT/UNK/THER", EPS
    )
    ranks, _ = one_echo(records, "LEVEL5-DIRECT-MAP-SELECTED-RANK", 1)
    count, _ = one_echo(records, "LEVEL5-DIRECT-MAP-RADIAL-COUNT", 1)
    if ranks != (1.0,) or count != (3.0,):
        raise AssertionError(f"unexpected rank/snapshot count: {ranks}/{count}")

    step = solver.one_record(records, "LEVEL5-DIRECT-MAP-STEP-BEGIN")[1]
    radial_begin = solver.one_record(
        records, "LEVEL5-DIRECT-MAP-RADIAL-BEGIN"
    )[1]
    radial_end = solver.one_record(records, "LEVEL5-DIRECT-MAP-RADIAL-END")[1]
    axial_begin = solver.one_record(records, "LEVEL5-DIRECT-MAP-AXIAL-BEGIN")[1]
    axial_flu_end = solver.one_record(
        records, "LEVEL5-DIRECT-MAP-AXIAL-FLU-END"
    )[1]
    _, axial_end = one_echo(records, "LEVEL5-DIRECT-MAP-AXIAL-END", 6)
    complete = solver.one_record(
        records, "LEVEL5-DIRECT-MAP-PROBE-COMPLETE"
    )[1]
    if not (
        step
        < radial_begin
        < radial_end
        < axial_begin
        < axial_flu_end
        < axial_end
        < complete
    ):
        raise AssertionError("direct-map probe stage ordering is invalid")

    trace = module_trace(text)
    singleton_positions = {
        module: [position for name, position in trace if name == module]
        for module in ("SPOLIB", "SPOPROJ", "SALT", "MCCGT", "SPOGBAL")
    }
    if any(len(positions) != 1 for positions in singleton_positions.values()):
        raise AssertionError(f"invalid singleton module trace: {singleton_positions}")
    if not (
        step
        < singleton_positions["SPOLIB"][0]
        < singleton_positions["SPOPROJ"][0]
        < singleton_positions["SALT"][0]
        < singleton_positions["MCCGT"][0]
        < radial_begin
    ):
        raise AssertionError("projection/tracking modules are not ordered before radial solve")
    radial_core = [
        name
        for name, position in trace
        if radial_begin < position < radial_end
        and name in ("SPOFSRC", "ASM", "FLU", "SPOFCHK")
    ]
    if radial_core != ["SPOFSRC", "ASM", "FLU", "SPOFCHK"] * 3:
        raise AssertionError(f"radial core module order is invalid: {radial_core}")
    axial_flu_positions = [
        position for name, position in trace if name == "FLU" and position > radial_end
    ]
    axial_asm_positions = [
        position for name, position in trace if name == "ASM" and position > radial_end
    ]
    if not (
        len(axial_asm_positions) == len(axial_flu_positions) == 1
        and radial_end
        < axial_asm_positions[0]
        < axial_begin
        < axial_flu_positions[0]
        < axial_flu_end
        < singleton_positions["SPOGBAL"][0]
        < axial_end
    ):
        raise AssertionError("state-seven axial module order is invalid")

    radial.check_terminal_scope(
        text, radial_begin, radial_end, "state6-to-state7 radial branch", EPS
    )
    require_printed_strict_terminals(
        text[radial_begin:radial_end], 3, "state6-to-state7 radial branch"
    )
    planes = parse_radial_planes(records)
    if len(re.findall(r"^SPOFCHK L2/MAX/RBAL/MIN/QSUM", text, re.MULTILINE)) != 3:
        raise AssertionError("probe lacks exactly three SPOFCHK audits")

    axial_scope = text[axial_begin:axial_flu_end]
    terminal, terminal_keff = parse_quiet_axial_terminal(axial_scope)
    modal_ranks = [
        tuple(int(value) for value in match)
        for match in re.findall(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    ]
    if modal_ranks != [(1, 1, 3)]:
        raise AssertionError(f"state-seven operator is not rank one: {modal_ranks}")
    axial_values, _ = one_echo(records, "LEVEL5-DIRECT-MAP-AXIAL-END", 6)
    k7, gbal, gmax, pmin, nmas, nonpositive = axial_values
    if (
        any(not math.isfinite(value) for value in axial_values)
        or k7 <= 0.0
        or min(gbal, gmax, nmas) < 0.0
        or pmin <= 0.0
        or nonpositive != 0.0
        or k7 != echo_real(terminal_keff)
    ):
        raise AssertionError(f"invalid state-seven axial audit: {axial_values}")

    for output in (state7_pre, axial7):
        if not output.is_file() or output.stat().st_size == 0:
            raise AssertionError(f"missing direct-map probe output: {output}")
    return {
        "planes": planes,
        "terminal": terminal,
        "terminal_keff": terminal_keff,
        "axial": axial_values,
    }


def parse_compare(path: Path) -> dict[str, object]:
    text = path.read_text(errors="replace")
    normal_log(text, f"direct-map comparison {path.name}")
    if "CONVERGENCE NOT REACHED" in text or "FLU2DR-DIAG" in text:
        raise AssertionError("direct-map comparison contains a solver diagnostic")
    modules = module_census(text)
    if modules.count("SPOLEAK") != 1 or modules.count("SPOCONV") != 1:
        raise AssertionError(f"comparison lacks one direct return/comparison: {modules}")
    if any(modules.count(module) for module in ("FLU", "ASM", "SPOPROJ", "SALT", "MCCGT")):
        raise AssertionError(f"comparison reran a guarded solve: {modules}")
    if [
        module for module in modules if module in ("SPOLEAK", "SPOCONV", "BACKUP")
    ] != ["SPOLEAK", "SPOCONV", "BACKUP"]:
        raise AssertionError("comparison return/archive module order is invalid")
    records = solver.runtime_records(text)
    begin = solver.one_record(records, "LEVEL5-DIRECT-MAP-COMPARE-BEGIN")[1]
    result, result_pos = one_echo(records, "LEVEL5-DIRECT-MAP-RESULT", 6)
    complete = solver.one_record(
        records, "LEVEL5-DIRECT-MAP-COMPARE-COMPLETE"
    )[1]
    if not begin < result_pos < complete:
        raise AssertionError("comparison marker ordering is invalid")
    direct, stored_k = direct_records(text)
    module_residual = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"SPOCONV RRHO/RLEAK/RPHI\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})",
            text,
        )
    ]
    primitive = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"SPOCONV PHI DOT/NC2/NP2/RES2/SCALE\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})",
            text,
        )
    ]
    if len(module_residual) != 1 or len(primitive) != 1:
        raise AssertionError("comparison lacks SPOCONV summary/primitives")
    k6, k7_echo, leak_echo, *echo_residual = result
    if k7_echo != echo_real(stored_k) or not math.isclose(
        leak_echo, direct[0], rel_tol=6.0e-6, abs_tol=5.0e-15
    ):
        raise AssertionError("state-seven echo disagrees with SPOLEAK primitives")
    if any(
        not math.isclose(a, b, rel_tol=6.0e-6, abs_tol=1.0e-15)
        for a, b in zip(echo_residual, module_residual[0])
    ):
        raise AssertionError("runtime and module residual summaries differ")
    return {
        "result": result,
        "direct": direct,
        "k7": stored_k,
        "residual": tuple(echo_residual),
        "module_residual": module_residual[0],
        "primitive": primitive[0],
    }


def check_final(
    compare_a: Path,
    compare_b: Path,
    state7_a: Path,
    state7_b: Path,
    formal_log: Path,
    state6: dict[str, object],
    probe: dict[str, object],
) -> dict[str, object]:
    first = parse_compare(compare_a)
    second = parse_compare(compare_b)
    if first != second:
        raise AssertionError("the two state-seven comparison records differ")
    if not state7_a.is_file() or not state7_b.is_file() or not filecmp.cmp(
        state7_a, state7_b, shallow=False
    ):
        raise AssertionError("the two completed state-seven XSM files differ")

    direct6 = state6["direct"]
    if not isinstance(direct6, tuple):
        raise AssertionError("invalid state-six direct anchor")
    direct7 = first["direct"]
    k6 = float(state6["k"])
    k7 = float(first["k7"])
    if f32(float(probe["terminal_keff"])) != k7:
        raise AssertionError("state-seven terminal and archived K differ")
    if first["result"][0] != echo_real(k6):
        raise AssertionError("state-seven result does not retain the state-six K")
    residual = first["residual"]
    expected_rho = abs(1.0 / k7 - 1.0 / k6)
    scale = max(*(abs(value) for value in direct6[1:]), *(abs(value) for value in direct7[1:]))
    expected_leak = 0.0 if scale == 0.0 else direct7[0] / scale
    dot, norm_current2, norm_previous2, residual2, phi_scale = first["primitive"]
    if min(norm_current2, norm_previous2) <= 0.0 or residual2 < 0.0:
        raise AssertionError("invalid state-seven SPOCONV flux primitives")
    if not math.isclose(
        phi_scale, dot / norm_previous2, rel_tol=2.0e-14, abs_tol=1.0e-15
    ):
        raise AssertionError("state-seven global flux scale is inconsistent")
    expected_phi = math.sqrt(residual2 / norm_current2)
    expected = (expected_rho, expected_leak, expected_phi)
    if any(
        not math.isclose(value, reconstructed, rel_tol=8.0e-6, abs_tol=1.0e-14)
        for value, reconstructed in zip(residual, expected)
    ):
        raise AssertionError(
            f"independent state-seven residual reconstruction failed: "
            f"{residual}/{expected}"
        )

    formal = formal_log.read_text(errors="replace")
    previous = [
        tuple(as_float(value) for value in match)
        for match in re.findall(
            rf"LEVEL5-RESIDUAL\s+6\s+"
            rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})",
            formal,
        )
    ]
    if len(previous) != 1:
        raise AssertionError("formal log lacks one state-six residual")
    ratios = tuple(
        math.inf if old == 0.0 else new / old
        for new, old in zip(residual, previous[0])
    )
    return {
        "residual": residual,
        "previous": previous[0],
        "ratios": ratios,
        "gate_met": max(residual) <= EPS,
        "state7_sha256": sha256(state7_a),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state6-deck", type=Path, required=True)
    parser.add_argument("--probe-deck", type=Path, required=True)
    parser.add_argument("--compare-deck", type=Path, required=True)
    parser.add_argument("--formal", type=Path, required=True)
    parser.add_argument("--state6-log-a", type=Path, required=True)
    parser.add_argument("--state6-log-b", type=Path, required=True)
    parser.add_argument("--state6-xsm-a", type=Path, required=True)
    parser.add_argument("--state6-xsm-b", type=Path, required=True)
    parser.add_argument("--probe-log", type=Path)
    parser.add_argument("--state7-pre", type=Path)
    parser.add_argument("--axial7", type=Path)
    parser.add_argument("--compare-a", type=Path)
    parser.add_argument("--compare-b", type=Path)
    parser.add_argument("--state7-a", type=Path)
    parser.add_argument("--state7-b", type=Path)
    parser.add_argument(
        "--stage", choices=("state6", "probe", "final"), required=True
    )
    return parser.parse_args()


def require_paths(args: argparse.Namespace, names: tuple[str, ...]) -> list[Path]:
    paths = [getattr(args, name) for name in names]
    if any(path is None for path in paths):
        raise AssertionError(f"stage {args.stage} lacks required arguments: {names}")
    return paths


def main() -> None:
    args = parse_args()
    static_contract(args.state6_deck, args.probe_deck, args.compare_deck)
    state6 = check_state6(
        args.state6_log_a,
        args.state6_log_b,
        args.state6_xsm_a,
        args.state6_xsm_b,
        args.formal,
    )
    if args.stage == "state6":
        print(
            "LEVEL5 DIRECT MAP STATE6 PASS: two independent direct "
            f"reconstructions are byte-identical (sha256={state6['xsm_sha256']}); "
            "K and direct leakage primitives reproduce the formal state-six "
            "physical map input; inherited residual-diagnostic fields are not "
            "claimed equivalent; no projection or solve was executed."
        )
        return

    probe_paths = require_paths(
        args,
        ("probe_log", "state7_pre", "axial7"),
    )
    probe = check_probe(*probe_paths)
    if args.stage == "probe":
        terminal = probe["terminal"]
        planes = probe["planes"]
        print(
            "LEVEL5 DIRECT MAP PROBE PASS: the formal radial L_TRACK was "
            "recovered directly and only its sequential companion was rebuilt "
            "with the frozen production settings; three positive 5e-7 radial "
            "solves and one positive rank-one 5e-7 axial solve are "
            f"strict; radial outer balance max={max(item[2] for item in planes):.3e}; "
            f"axial outer iterations={terminal.outer_iterations}."
        )
        return

    final_paths = require_paths(
        args, ("compare_a", "compare_b", "state7_a", "state7_b")
    )
    result = check_final(*final_paths, args.formal, state6, probe)
    residual = result["residual"]
    ratios = result["ratios"]
    print(
        "LEVEL5 DIRECT MAP STATE7 PASS (LOCAL DYNAMICS ONLY): completed x7 "
        f"archives are byte-identical (sha256={result['state7_sha256']}); "
        f"(Rrho,Rleak,Rphi)=({residual[0]:.9e},{residual[1]:.9e},"
        f"{residual[2]:.9e}); ratios to state6=({ratios[0]:.6g},"
        f"{ratios[1]:.6g},{ratios[2]:.6g}); coupled gate="
        f"{'MET' if result['gate_met'] else 'NOT MET'}. One continuation "
        "does not prove convergence, divergence, or contraction."
    )


if __name__ == "__main__":
    main()
