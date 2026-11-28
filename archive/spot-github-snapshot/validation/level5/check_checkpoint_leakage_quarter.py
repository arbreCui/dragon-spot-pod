#!/usr/bin/env python3
"""Check the fixed-operator 5e-7 -> 2.5e-7 LEAK1D audit.

The numerical comparison is diagnostic only.  A smaller second span is
reported as contraction and every other result as noncontraction; neither
classification is promoted to a convergence proof.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re

import check_checkpoint_leakage_audit as leakage
import check_checkpoint_solver as solver


NUMBER = solver.NUMBER
EXPECTED_UNREACHABLE = 10
NEW_SOLVERS = ("FLUX_5E7", "FLUX_25E8")
BEGIN_MARKER = "LEVEL5-QUARTER-LEAKAGE-BEGIN"
COMPLETE_MARKER = "LEVEL5-QUARTER-LEAKAGE-COMPLETE"
CALL_ENTRIES = ("SNAP", "FLUX_5E7", "FLUX_25E8", "TRACK_ARCH")


def as_float(value: str) -> float:
    return solver.as_float(value)


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def normalized_statement(text: str, lhs: str, module: str) -> str:
    match = one(
        rf"^\s*{re.escape(lhs)}\s*:=\s*{re.escape(module)}:\s*"
        rf"(.*?)\s*;\s*$",
        text,
        f"{lhs} := {module} statement",
        re.MULTILINE | re.DOTALL,
    )
    return " ".join(match.group(1).split())


def static_contract(source_path: Path, deck_path: Path, reference_deck: Path) -> None:
    """Require the production read-only kernel and the reference operator."""

    source = source_path.read_text(errors="replace")
    deck = deck_path.read_text(errors="replace")
    reference = reference_deck.read_text(errors="replace")

    one(
        r"^subroutine\s+SPOLEQA\s*\(",
        source,
        "SPOLEQA subroutine",
        re.IGNORECASE | re.MULTILINE,
    )
    if not re.search(
        r"use\s+SPOT_LEAKAGE\s*,\s*only\s*:\s*SPOLE1",
        source,
        re.IGNORECASE,
    ):
        raise AssertionError("SPOLEQA does not call production SPOLE1")
    one(
        r"^[ \t]*call[ \t]+SPOLE1[ \t]*\(",
        source,
        "executable production SPOLE1 call",
        re.IGNORECASE | re.MULTILINE,
    )
    if not re.search(r"any\s*\(\s*jentry\s*/=\s*2\s*\)", source, re.IGNORECASE):
        raise AssertionError("SPOLEQA does not enforce read-only entries")
    for mutation in ("LCMPUT", "LCMPDL", "LCMEQU", "LCMSIX", "REDPUT"):
        if re.search(rf"\b{mutation}\s*\(", source, re.IGNORECASE):
            raise AssertionError(f"SPOLEQA contains forbidden mutation {mutation}")
    if re.search(r"\bCALL\s+(?:SPOLEAK|SPOCONV)\s*\(", source, re.IGNORECASE):
        raise AssertionError("SPOLEQA calls a state-changing formal module")

    # These five statements define the recovered state and rank-one operator.
    # They must be textually identical after whitespace normalization to the
    # already audited checkpoint_solver deck.
    for lhs, module in (
        ("SNAP", "RECOVER"),
        ("MACROLIB3", "SPOLIB"),
        ("GEOM_AX", "GEO"),
        ("TRKAX", "SPOT"),
        ("SYSTEM_AX", "ASM"),
    ):
        actual = normalized_statement(deck, lhs, module)
        expected = normalized_statement(reference, lhs, module)
        if actual != expected:
            raise AssertionError(
                f"quarter deck changes checkpoint_solver operator statement {lhs}"
            )

    one(
        r"^INTEGER\s+compare_mode\s*:=\s*0\s*;\s*$",
        deck,
        "probe-mode default",
        re.MULTILINE,
    )
    one(
        r"^REAL\s+eps_half\s*:=\s*5\.0E-7\s*;\s*$",
        deck,
        "5e-7 tolerance",
        re.MULTILINE,
    )
    one(
        r"^REAL\s+eps_quarter\s*:=\s*2\.5E-7\s*;\s*$",
        deck,
        "2.5e-7 tolerance",
        re.MULTILINE,
    )
    half_flu = normalized_statement(deck, "FLUX_HALF", "FLU")
    quarter_flu = normalized_statement(deck, "FLUX_QUARTER", "FLU")
    expected_half = (
        "MACROLIB3 TRKAX SYSTEM_AX :: EDIT 1 TYPE K B1 SIGS EXTE 500 "
        "<<eps_half>> UNKT <<eps_half>> THER <<eps_half>>"
    )
    expected_quarter = (
        "MACROLIB3 TRKAX SYSTEM_AX :: EDIT 1 TYPE K B1 SIGS EXTE 500 "
        "<<eps_quarter>> UNKT <<eps_quarter>> THER <<eps_quarter>>"
    )
    if half_flu != expected_half or quarter_flu != expected_quarter:
        raise AssertionError("fresh FLU calls do not expose all three exact controls")
    if len(re.findall(r"^\s*\w+\s*:=\s*FLU:", deck, re.MULTILINE)) != 2:
        raise AssertionError("quarter deck must contain exactly two fresh FLU calls")
    for pattern, label in (
        (r"^\s*FLUX_5E7\s*:=\s*FLUX_HALF\s*;\s*$", "5e-7 archive"),
        (r"^\s*FLUX_25E8\s*:=\s*FLUX_QUARTER\s*;\s*$", "2.5e-7 archive"),
        (r"^\s*TRACK_ARCH\s*:=\s*TRKAX\s*;\s*$", "track archive"),
        (
            r"^\s*SPOLEQA:\s+SNAP\s+FLUX_5E7\s+FLUX_25E8\s+"
            r"TRACK_ARCH\s*;\s*$",
            "read-only SPOLEQA call",
        ),
    ):
        one(pattern, deck, label, re.MULTILINE)
    if re.search(r":=\s*SPOLEQA\s*:", deck):
        raise AssertionError("SPOLEQA is incorrectly used as a mutating assignment")
    for forbidden in ("SPOLEAK", "SPOCONV", "SPOPROJ"):
        if re.search(rf"\b{forbidden}\s*:", deck):
            raise AssertionError(f"quarter deck contains forbidden module {forbidden}")
    for empirical in (r"\bALPHA\b", r"\bRELA\b", r"\bDAMP", r"\bCLIP"):
        if re.search(empirical, deck, re.IGNORECASE):
            raise AssertionError(f"quarter deck contains empirical control {empirical}")


def validate_unreachable_scope(
    scope: str,
    expected_object: str = "FLUX_QUARTER",
    tolerance: float = 2.5e-7,
    label: str = "2.5e-7 rank-one",
) -> None:
    """Accept only one standard EXTE-cap failure of the requested solve."""

    contract = solver.validate_flu_scope(
        scope,
        label,
        expected_object,
        tolerance,
    )
    module_text = scope[contract.module_begin : contract.module_end]
    warnings = list(
        re.finditer(
            r"^\s*\*\*\* FLU2DR: CONVERGENCE NOT REACHED \*\*\*\s*$",
            module_text,
            re.MULTILINE,
        )
    )
    if len(warnings) != 3 or any(
        module_text[left.end() : right.start()].strip()
        for left, right in zip(warnings, warnings[1:])
    ):
        raise AssertionError(f"{label} failure is not one standard warning triplet")

    outer = one(
        rf"^\s*FLU2DR-DIAG OUTER IEXTF=\s*(\d+) MAXOUT=\s*(\d+) "
        rf"KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) EPSOUT=\s*({NUMBER}) "
        rf"EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) EUNK-VALID=(\d+)\s*$",
        module_text,
        f"{label} failure outer diagnostic",
        re.MULTILINE,
    )
    inner = one(
        rf"^\s*FLU2DR-DIAG INNER ITERF=\s*(\d+) MAXINR=\s*(\d+) "
        rf"EINR=\s*({NUMBER}) EPSINR=\s*({NUMBER}) IGDEB=\s*(\d+) "
        rf"STATE=(\d+) NGRP=\s*(\d+)\s*$",
        module_text,
        f"{label} failure inner diagnostic",
        re.MULTILINE,
    )
    iextf, maxout = map(int, outer.groups()[:2])
    keff, eext, epsout, eunk, epsunk = map(as_float, outer.groups()[2:7])
    eunk_valid = int(outer.group(8))
    iterf, maxinr = map(int, inner.groups()[:2])
    einr, epsinr = map(as_float, inner.groups()[2:4])
    igdeb, state, ngrp = map(int, inner.groups()[4:7])
    values = (keff, eext, epsout, eunk, epsunk, einr, epsinr)
    if any(not math.isfinite(value) or value < 0.0 for value in values):
        raise AssertionError(f"non-finite {label} failure diagnostic")
    if (
        iextf != contract.outer_cap
        or maxout != contract.outer_cap
        or maxinr != contract.inner_cap
        or not 1 <= iterf <= contract.inner_cap
        or ngrp != contract.groups
        or eunk_valid != 1
        or keff <= 0.0
        or tuple(
            value.replace("D", "E").replace("d", "E").upper()
            for value in (outer.group(5), outer.group(7), inner.group(4))
        )
        != (f"{leakage.f32(tolerance):.8E}",) * 3
    ):
        raise AssertionError(f"invalid {label} EXTE-cap diagnostic identity")
    strict_gate = (
        eext < epsout
        and eunk < epsunk
        and einr < epsinr
        and state == 1
        and igdeb == contract.groups + 1
    )
    if strict_gate:
        raise AssertionError(f"{label} diagnostic satisfies the strict gate")
    if "FLU2DR-TERM " in module_text:
        raise AssertionError(f"failed {label} solve contains a success terminal record")
    failure_footer = one(
        r"^\s*FLU2DR: CPU TIME=\s*\d+\.\s+EXTERNAL CONVERGENCE\s+"
        r"\*NOT\*\s+REACHED AFTER\s+(\d+) ITERATIONS\.\s*$",
        module_text,
        f"{label} EXTE-cap failure footer",
        re.MULTILINE,
    )
    if int(failure_footer.group(1)) != contract.outer_cap:
        raise AssertionError(f"{label} failure footer is not at EXTE cap")

    out_records = list(
        re.finditer(r"^\s*OUT\(\s*(\d+)\)\s+(EIG|FLX):", module_text, re.MULTILINE)
    )
    expected_tail = [
        (contract.outer_cap - 1, "EIG"),
        (contract.outer_cap - 1, "FLX"),
        (contract.outer_cap, "EIG"),
        (contract.outer_cap, "FLX"),
    ]
    if [
        (int(record.group(1)), record.group(2)) for record in out_records[-4:]
    ] != expected_tail:
        raise AssertionError(f"{label} warning is not attached to the EXTE-cap OUT block")
    outer_pos = contract.module_begin + outer.start()
    inner_pos = contract.module_begin + inner.start()
    warning_pos = contract.module_begin + warnings[0].start()
    if not (
        contract.module_begin
        < out_records[-1].start() + contract.module_begin
        < outer_pos
        < inner_pos
        < warning_pos
        < contract.module_begin + warnings[-1].end()
        < contract.module_begin + failure_footer.start()
        < contract.module_end
    ):
        raise AssertionError(f"invalid {label} failure control-flow ordering")
    if list(solver.SOLVER_RECORD.finditer(module_text, failure_footer.end())):
        raise AssertionError(f"failed {label} solve has solver records after its footer")


def validate_success_terminal_records(
    scope: str,
    label: str,
    tolerance: float,
    terminal: solver.TerminalAudit,
) -> None:
    """Bind a strict solve to the authoritative FLU2DR-TERM state records."""

    outer = one(
        rf"^\s*FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
        rf"MAXOUT=\s*(\d+) KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) "
        rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) "
        rf"EUNK-VALID=(\d+)\s*$",
        scope,
        f"{label} authoritative outer terminal",
        re.MULTILINE,
    )
    inner = one(
        rf"^\s*FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
        rf"MAXINR=\s*(\d+) EINR=\s*({NUMBER}) EPSINR=\s*({NUMBER}) "
        rf"IGDEB=\s*(\d+) STATE=(\d+) NGRP=\s*(\d+)\s*$",
        scope,
        f"{label} authoritative inner terminal",
        re.MULTILINE,
    )
    iextf, maxout = map(int, outer.groups()[:2])
    keff, eext, epsout, eunk, epsunk = map(as_float, outer.groups()[2:7])
    valid = int(outer.group(8))
    iterf, maxinr = map(int, inner.groups()[:2])
    einr, epsinr = map(as_float, inner.groups()[2:4])
    igdeb, state, ngrp = map(int, inner.groups()[4:7])
    values = (keff, eext, epsout, eunk, epsunk, einr, epsinr)
    expected_tolerance = f"{leakage.f32(tolerance):.8E}"
    printed_tolerances = tuple(
        value.replace("D", "E").replace("d", "E").upper()
        for value in (outer.group(5), outer.group(7), inner.group(4))
    )
    if any(not math.isfinite(value) or value < 0.0 for value in values):
        raise AssertionError(f"non-finite {label} authoritative terminal")
    if (
        not outer.start() < inner.start()
        or iextf != terminal.outer_iterations
        or maxout != 500
        or iterf != terminal.inner_iterations
        or maxinr != 740
        or valid != 1
        or keff <= 0.0
        or printed_tolerances != (expected_tolerance,) * 3
        or not (eext < epsout and eunk < epsunk and einr < epsinr)
        or igdeb != 371
        or state != 1
        or ngrp != 370
    ):
        raise AssertionError(f"{label} authoritative terminal is not strict STATE=1")
    if "FLU2DR-DIAG " in scope:
        raise AssertionError(f"strict {label} scope contains a failure diagnostic")


def check_probe(path: Path) -> tuple[
    str,
    tuple[float, ...],
    tuple[float, ...],
    solver.TerminalAudit,
    solver.TerminalAudit | None,
]:
    text = path.read_text(errors="replace")
    records = solver.runtime_records(text)
    for forbidden in ("kernel error", "XABORT", "INVALID PROJECTED FLUX"):
        if forbidden in text:
            raise AssertionError(f"quarter probe contains {forbidden}")
    if any(payload == COMPLETE_MARKER for payload, _ in records):
        raise AssertionError("probe executed the read-only leakage comparison")
    if len(re.findall(r"^->@BEGIN MODULE : FLU:\s*$", text, re.MULTILINE)) != 2:
        raise AssertionError("probe did not execute exactly two FLU modules")
    if re.search(r"^->@BEGIN MODULE : SPOLEQA:\s*$", text, re.MULTILINE):
        raise AssertionError("probe executed SPOLEQA before strict acceptance")

    ranks = [
        int(match.group(1))
        for payload, _ in records
        if (match := re.fullmatch(r"LEVEL5-QUARTER-SELECTED-RANK\s+(\d+)", payload))
    ]
    actual_ranks = [
        tuple(map(int, values))
        for values in re.findall(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    ]
    if ranks != [1] or actual_ranks != [(1, 1, 3)]:
        raise AssertionError(f"probe is not one rank-one assembly: {ranks}/{actual_ranks}")
    solver.parse_control(records, "LEVEL5-QUARTER-HALF-EPS-OUT/UNK/INR", 5.0e-7)
    solver.parse_control(records, "LEVEL5-QUARTER-EPS-OUT/UNK/INR", 2.5e-7)

    half_begin = solver.one_record(records, "LEVEL5-QUARTER-HALF-BEGIN")[1]
    half_flu_end = solver.one_record(records, "LEVEL5-QUARTER-HALF-FLU-END")[1]
    quarter_begin = solver.one_record(records, "LEVEL5-QUARTER-BEGIN")[1]
    quarter_flu_end = solver.one_record(records, "LEVEL5-QUARTER-FLU-END")[1]
    probe_end = solver.one_record(records, "LEVEL5-QUARTER-PROBE-COMPLETE")[1]
    half_audit_positions = [
        position for payload, position in records if payload.startswith("LEVEL5-QUARTER-HALF-END ")
    ]
    quarter_audit_positions = [
        position for payload, position in records if payload.startswith("LEVEL5-QUARTER-END ")
    ]
    if len(half_audit_positions) != 1 or len(quarter_audit_positions) != 1:
        raise AssertionError("missing unique probe solution audit markers")
    if not (
        half_begin
        < half_flu_end
        < half_audit_positions[0]
        < quarter_begin
        < quarter_flu_end
        < quarter_audit_positions[0]
        < probe_end
    ):
        raise AssertionError("invalid quarter probe stage ordering")
    normal_end = list(
        re.finditer(
            r"^\s*normal end of execution for dragon\b",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
    )
    if len(normal_end) != 1 or normal_end[0].start() <= probe_end:
        raise AssertionError("quarter probe is truncated or lacks one normal end")

    half_scope = text[half_begin:half_flu_end]
    quarter_scope = text[quarter_begin:quarter_flu_end]
    warnings = [match.start() for match in re.finditer("CONVERGENCE NOT REACHED", text)]
    half_warnings = [position for position in warnings if half_begin < position < half_flu_end]
    quarter_warnings = [
        position for position in warnings if quarter_begin < position < quarter_flu_end
    ]
    outside = [
        position
        for position in warnings
        if position not in half_warnings and position not in quarter_warnings
    ]
    if half_warnings or outside:
        raise AssertionError(
            f"warning outside the possible 2.5e-7 failure: {half_warnings}/{outside}"
        )

    half_terminal = solver.parse_terminal_strict(
        half_scope,
        "fresh 5e-7 rank-one",
        "FLUX_HALF",
        5.0e-7,
    )
    validate_success_terminal_records(
        half_scope,
        "fresh 5e-7 rank-one",
        5.0e-7,
        half_terminal,
    )
    half = solver.parse_audit(records, "LEVEL5-QUARTER-HALF-END")
    quarter = solver.parse_audit(records, "LEVEL5-QUARTER-END")
    if quarter_warnings:
        if len(quarter_warnings) != 3:
            raise AssertionError("2.5e-7 failure does not have three warning records")
        validate_unreachable_scope(quarter_scope)
        return "unreachable", half, quarter, half_terminal, None
    quarter_terminal = solver.parse_terminal_strict(
        quarter_scope,
        "fresh 2.5e-7 rank-one",
        "FLUX_QUARTER",
        2.5e-7,
    )
    validate_success_terminal_records(
        quarter_scope,
        "fresh 2.5e-7 rank-one",
        2.5e-7,
        quarter_terminal,
    )
    return "reachable", half, quarter, half_terminal, quarter_terminal


def validate_reference(args: argparse.Namespace) -> dict[str, object]:
    """Revalidate the already published formal/solver/leakage chain."""

    leakage.static_contract(args.source, args.reference_audit_deck)
    reference_status, _, reference_half, _, reference_half_terminal = solver.check_probe(
        args.reference_solver_probe
    )
    if reference_status != "reachable" or reference_half_terminal is None:
        raise AssertionError("published 5e-7 reference solve is not strictly reachable")
    solver.check_compare(args.reference_solver_compare)
    audit_a = leakage.validate_log(
        args.reference_audit_a.read_text(errors="replace"), "reference audit A"
    )
    audit_b = leakage.validate_log(
        args.reference_audit_b.read_text(errors="replace"), "reference audit B"
    )
    if audit_a["canonical"] != audit_b["canonical"]:
        raise AssertionError("published leakage audit processes are not exact")
    formal_text = args.formal.read_text(errors="replace")
    reference_solver_text = args.reference_solver_probe.read_text(errors="replace")
    leakage.bind_formal(audit_a, formal_text, reference_solver_text)
    return {"audit": audit_a, "half": reference_half}


def bind_probe(
    half: tuple[float, ...],
    reference: dict[str, object],
    args: argparse.Namespace,
) -> None:
    if half != reference["half"]:
        raise AssertionError("fresh 5e-7 solution audit differs from published reference")
    if args.new_track.read_bytes() != args.reference_track.read_bytes():
        raise AssertionError("fresh operator track is not byte-identical to reference")
    if args.new_half_flux.read_bytes() != args.reference_half_flux.read_bytes():
        raise AssertionError("fresh 5e-7 L_FLUX is not byte-identical to reference")


def check_comparisons(
    paths: list[Path],
    probe_half: tuple[float, ...],
    probe_quarter: tuple[float, ...],
    reference: dict[str, object],
    args: argparse.Namespace,
) -> list[tuple[str, float, float]]:
    results = [
        leakage.validate_log(
            path.read_text(errors="replace"),
            f"quarter leakage audit {label}",
            solvers=NEW_SOLVERS,
            begin_marker=BEGIN_MARKER,
            complete_marker=COMPLETE_MARKER,
            call_entries=CALL_ENTRIES,
        )
        for path, label in zip(paths, ("A", "B"))
    ]
    if results[0]["canonical"] != results[1]["canonical"]:
        raise AssertionError("quarter SPOLEQA outputs differ across processes")
    current = results[0]
    published = reference["audit"]
    if f'{current["k"]["FLUX_5E7"]:.6e}' != f"{probe_half[0]:.6e}":
        raise AssertionError("SPOLEQA 5e-7 K contradicts the rounded probe K")
    if f'{current["k"]["FLUX_25E8"]:.6e}' != f"{probe_quarter[0]:.6e}":
        raise AssertionError("SPOLEQA 2.5e-7 K contradicts the rounded probe K")
    if current["k"]["FLUX_5E7"] != published["k"]["FLUX_5E7"]:
        raise AssertionError("fresh and published 5e-7 SPOLEQA K values differ")
    for key in ("direct", "telescope", "global_telescope"):
        if current[key]["FLUX_5E7"] != published[key]["FLUX_5E7"]:
            raise AssertionError(f"fresh 5e-7 {key} audit differs from published audit")
    for method in leakage.METHODS:
        if current["methods"][("FLUX_5E7", method)] != published["methods"][
            ("FLUX_5E7", method)
        ]:
            raise AssertionError(
                f"fresh 5e-7 {method} arithmetic differs from published audit"
            )

    classifications: list[tuple[str, float, float]] = []
    for method in leakage.METHODS:
        previous_span = published["spans"][method][2]
        quarter_span = current["spans"][method][2]
        classification = "CONTRACTION" if quarter_span < previous_span else "NONCONTRACTION"
        classifications.append((classification, previous_span, quarter_span))
    return classifications


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--formal", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--deck", type=Path, required=True)
    parser.add_argument("--reference-deck", type=Path, required=True)
    parser.add_argument("--reference-audit-deck", type=Path, required=True)
    parser.add_argument("--reference-solver-probe", type=Path, required=True)
    parser.add_argument("--reference-solver-compare", type=Path, required=True)
    parser.add_argument("--reference-audit-a", type=Path, required=True)
    parser.add_argument("--reference-audit-b", type=Path, required=True)
    parser.add_argument("--reference-track", type=Path, required=True)
    parser.add_argument("--reference-half-flux", type=Path, required=True)
    parser.add_argument("--new-track", type=Path, required=True)
    parser.add_argument("--new-half-flux", type=Path, required=True)
    parser.add_argument("--probe-only", action="store_true")
    parser.add_argument("probe_log", type=Path)
    parser.add_argument("compare_logs", type=Path, nargs="*")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    static_contract(args.source, args.deck, args.reference_deck)
    reference = validate_reference(args)
    status, half, quarter, half_terminal, quarter_terminal = check_probe(args.probe_log)
    bind_probe(half, reference, args)

    if args.probe_only:
        if args.compare_logs:
            raise AssertionError("probe-only invocation received comparison logs")
        if status == "unreachable":
            print(
                "LEVEL5 QUARTER LEAKAGE UNREACHABLE: fresh 5e-7 solve is "
                "strict and positive with finite nonnegative balance diagnostics, "
                "and is exactly bound to the published "
                "formal/audit chain; fresh 2.5e-7 solve reached EXTE=500 without "
                "satisfying the strict three-control gate. No SPOLEQA comparison "
                "is accepted."
            )
            raise SystemExit(EXPECTED_UNREACHABLE)
        if quarter_terminal is None:
            raise AssertionError("reachable probe lacks its 2.5e-7 terminal audit")
        print(
            "LEVEL5 QUARTER LEAKAGE PROBE REACHABLE: same checkpoint/operator and "
            "two fresh positive solves; terminal state STRICT/STRICT; "
            f"k 5e-7/2.5e-7={half[0]:.9f}/{quarter[0]:.9f}; "
            f"balance={half[1]:.3e}/{quarter[1]:.3e}; outer iterations="
            f"{half_terminal.outer_iterations}/{quarter_terminal.outer_iterations}"
        )
        return

    if status != "reachable" or quarter_terminal is None:
        raise AssertionError("SPOLEQA comparison is forbidden after an unreachable probe")
    if len(args.compare_logs) != 2:
        raise AssertionError("reachable audit requires two independent SPOLEQA logs")
    classifications = check_comparisons(
        args.compare_logs, half, quarter, reference, args
    )
    fields = "; ".join(
        f"{method} {classification} {previous:.17e}->{current:.17e}"
        for method, (classification, previous, current) in zip(
            leakage.METHODS, classifications
        )
    )
    print(
        "LEVEL5 QUARTER LEAKAGE AUDIT PASS: 81/81 SPOLEQA records complete and "
        f"exact across two processes; {fields}. These span classifications are "
        "fixed-operator diagnostics, not a convergence proof or acceptance gate."
    )


if __name__ == "__main__":
    main()
