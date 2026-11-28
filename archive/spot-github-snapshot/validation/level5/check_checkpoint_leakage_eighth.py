#!/usr/bin/env python3
"""Check the fixed-operator 2.5e-7 -> 1.25e-7 LEAK1D audit."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re

import check_checkpoint_leakage_audit as leakage
import check_checkpoint_leakage_quarter as quarter
import check_checkpoint_solver as solver


NUMBER = solver.NUMBER
EXPECTED_UNREACHABLE = 10
NEW_SOLVERS = ("FLUX_25E8", "FLUX_125E9")
BEGIN_MARKER = "LEVEL5-EIGHTH-LEAKAGE-BEGIN"
COMPLETE_MARKER = "LEVEL5-EIGHTH-LEAKAGE-COMPLETE"
CALL_ENTRIES = ("SNAP", "FLUX_25E8", "FLUX_125E9", "TRACK_ARCH")


def as_float(value: str) -> float:
    return solver.as_float(value)


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def terminal_keff(path: Path, begin_marker: str, end_marker: str) -> float:
    """Read the full-precision KEFF from one marker-scoped strict FLU terminal."""

    text = path.read_text(errors="replace")
    records = solver.runtime_records(text)
    begin = solver.one_record(records, begin_marker)[1]
    end = solver.one_record(records, end_marker)[1]
    if begin >= end:
        raise AssertionError(f"invalid terminal scope {begin_marker}/{end_marker}")
    match = one(
        rf"^\s*FLU2DR-TERM OUTER-GATE=PASS .*?KEFF=\s*({NUMBER})",
        text[begin:end],
        f"{begin_marker} full-precision terminal KEFF",
        re.MULTILINE,
    )
    value = as_float(match.group(1))
    if not math.isfinite(value) or value <= 0.0:
        raise AssertionError(f"invalid terminal KEFF in {begin_marker}: {value}")
    return value


def static_contract(
    source_path: Path,
    deck_path: Path,
    reference_quarter_deck: Path,
    reference_operator_deck: Path,
) -> None:
    """Require the published operator and exactly two fresh controlled solves."""

    # First revalidate the published quarter deck and read-only SPOLEQA source.
    quarter.static_contract(
        source_path,
        reference_quarter_deck,
        reference_operator_deck,
    )
    deck = deck_path.read_text(errors="replace")
    reference = reference_quarter_deck.read_text(errors="replace")
    for lhs, module in (
        ("SNAP", "RECOVER"),
        ("MACROLIB3", "SPOLIB"),
        ("GEOM_AX", "GEO"),
        ("TRKAX", "SPOT"),
        ("SYSTEM_AX", "ASM"),
    ):
        actual = quarter.normalized_statement(deck, lhs, module)
        expected = quarter.normalized_statement(reference, lhs, module)
        if actual != expected:
            raise AssertionError(
                f"eighth deck changes the published operator statement {lhs}"
            )

    one(
        r"^INTEGER\s+compare_mode\s*:=\s*0\s*;\s*$",
        deck,
        "probe-mode default",
        re.MULTILINE,
    )
    one(
        r"^REAL\s+eps_quarter\s*:=\s*2\.5E-7\s*;\s*$",
        deck,
        "2.5e-7 tolerance",
        re.MULTILINE,
    )
    one(
        r"^REAL\s+eps_eighth\s*:=\s*1\.25E-7\s*;\s*$",
        deck,
        "1.25e-7 tolerance",
        re.MULTILINE,
    )
    expected_quarter = (
        "MACROLIB3 TRKAX SYSTEM_AX :: EDIT 1 TYPE K B1 SIGS EXTE 500 "
        "<<eps_quarter>> UNKT <<eps_quarter>> THER <<eps_quarter>>"
    )
    expected_eighth = (
        "MACROLIB3 TRKAX SYSTEM_AX :: EDIT 1 TYPE K B1 SIGS EXTE 500 "
        "<<eps_eighth>> UNKT <<eps_eighth>> THER <<eps_eighth>>"
    )
    if (
        quarter.normalized_statement(deck, "FLUX_QUARTER", "FLU")
        != expected_quarter
        or quarter.normalized_statement(deck, "FLUX_EIGHTH", "FLU")
        != expected_eighth
    ):
        raise AssertionError("fresh FLU calls do not expose all three exact controls")
    if len(re.findall(r"^\s*\w+\s*:=\s*FLU:", deck, re.MULTILINE)) != 2:
        raise AssertionError("eighth deck must contain exactly two fresh FLU calls")
    for pattern, label in (
        (r"^\s*FLUX_25E8\s*:=\s*FLUX_QUARTER\s*;\s*$", "2.5e-7 archive"),
        (r"^\s*FLUX_125E9\s*:=\s*FLUX_EIGHTH\s*;\s*$", "1.25e-7 archive"),
        (r"^\s*TRACK_ARCH\s*:=\s*TRKAX\s*;\s*$", "track archive"),
        (
            r"^\s*SPOLEQA:\s+SNAP\s+FLUX_25E8\s+FLUX_125E9\s+"
            r"TRACK_ARCH\s*;\s*$",
            "read-only SPOLEQA call",
        ),
    ):
        one(pattern, deck, label, re.MULTILINE)
    if re.search(r":=\s*SPOLEQA\s*:", deck):
        raise AssertionError("SPOLEQA is incorrectly used as a mutating assignment")
    for forbidden in ("SPOLEAK", "SPOCONV", "SPOPROJ"):
        if re.search(rf"\b{forbidden}\s*:", deck):
            raise AssertionError(f"eighth deck contains forbidden module {forbidden}")
    for empirical in (r"\bALPHA\b", r"\bRELA\b", r"\bDAMP", r"\bCLIP"):
        if re.search(empirical, deck, re.IGNORECASE):
            raise AssertionError(f"eighth deck contains empirical control {empirical}")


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
            raise AssertionError(f"eighth probe contains {forbidden}")
    if any(payload == COMPLETE_MARKER for payload, _ in records):
        raise AssertionError("probe executed the read-only leakage comparison")
    if len(re.findall(r"^->@BEGIN MODULE : FLU:\s*$", text, re.MULTILINE)) != 2:
        raise AssertionError("probe did not execute exactly two FLU modules")
    if re.search(r"^->@BEGIN MODULE : SPOLEQA:\s*$", text, re.MULTILINE):
        raise AssertionError("probe executed SPOLEQA before strict acceptance")

    ranks = [
        int(match.group(1))
        for payload, _ in records
        if (match := re.fullmatch(r"LEVEL5-EIGHTH-SELECTED-RANK\s+(\d+)", payload))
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
    solver.parse_control(
        records,
        "LEVEL5-EIGHTH-QUARTER-EPS-OUT/UNK/INR",
        2.5e-7,
    )
    solver.parse_control(records, "LEVEL5-EIGHTH-EPS-OUT/UNK/INR", 1.25e-7)

    q_begin = solver.one_record(records, "LEVEL5-EIGHTH-QUARTER-BEGIN")[1]
    q_flu_end = solver.one_record(records, "LEVEL5-EIGHTH-QUARTER-FLU-END")[1]
    e_begin = solver.one_record(records, "LEVEL5-EIGHTH-BEGIN")[1]
    e_flu_end = solver.one_record(records, "LEVEL5-EIGHTH-FLU-END")[1]
    probe_end = solver.one_record(records, "LEVEL5-EIGHTH-PROBE-COMPLETE")[1]
    q_audit_positions = [
        position
        for payload, position in records
        if payload.startswith("LEVEL5-EIGHTH-QUARTER-END ")
    ]
    e_audit_positions = [
        position
        for payload, position in records
        if payload.startswith("LEVEL5-EIGHTH-END ")
    ]
    if len(q_audit_positions) != 1 or len(e_audit_positions) != 1:
        raise AssertionError("missing unique probe solution audit markers")
    if not (
        q_begin
        < q_flu_end
        < q_audit_positions[0]
        < e_begin
        < e_flu_end
        < e_audit_positions[0]
        < probe_end
    ):
        raise AssertionError("invalid eighth probe stage ordering")
    normal_end = list(
        re.finditer(
            r"^\s*normal end of execution for dragon\b",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
    )
    if len(normal_end) != 1 or normal_end[0].start() <= probe_end:
        raise AssertionError("eighth probe is truncated or lacks one normal end")

    q_scope = text[q_begin:q_flu_end]
    e_scope = text[e_begin:e_flu_end]
    warnings = [match.start() for match in re.finditer("CONVERGENCE NOT REACHED", text)]
    q_warnings = [position for position in warnings if q_begin < position < q_flu_end]
    e_warnings = [position for position in warnings if e_begin < position < e_flu_end]
    outside = [
        position
        for position in warnings
        if position not in q_warnings and position not in e_warnings
    ]
    if q_warnings or outside:
        raise AssertionError(
            f"warning outside the possible 1.25e-7 failure: {q_warnings}/{outside}"
        )

    q_terminal = solver.parse_terminal_strict(
        q_scope,
        "fresh 2.5e-7 rank-one",
        "FLUX_QUARTER",
        2.5e-7,
    )
    quarter.validate_success_terminal_records(
        q_scope,
        "fresh 2.5e-7 rank-one",
        2.5e-7,
        q_terminal,
    )
    q_audit = solver.parse_audit(records, "LEVEL5-EIGHTH-QUARTER-END")
    e_audit = solver.parse_audit(records, "LEVEL5-EIGHTH-END")
    if e_warnings:
        if len(e_warnings) != 3:
            raise AssertionError("1.25e-7 failure does not have three warning records")
        quarter.validate_unreachable_scope(
            e_scope,
            "FLUX_EIGHTH",
            1.25e-7,
            "1.25e-7 rank-one",
        )
        return "unreachable", q_audit, e_audit, q_terminal, None
    e_terminal = solver.parse_terminal_strict(
        e_scope,
        "fresh 1.25e-7 rank-one",
        "FLUX_EIGHTH",
        1.25e-7,
    )
    quarter.validate_success_terminal_records(
        e_scope,
        "fresh 1.25e-7 rank-one",
        1.25e-7,
        e_terminal,
    )
    return "reachable", q_audit, e_audit, q_terminal, e_terminal


def validate_reference(args: argparse.Namespace) -> dict[str, object]:
    if args.reference_classification.read_text(errors="strict").strip() != "REACHABLE":
        raise AssertionError("published quarter artifact is not classified REACHABLE")
    quarter.static_contract(
        args.source,
        args.reference_quarter_deck,
        args.reference_operator_deck,
    )
    status, _, q_audit, _, q_terminal = quarter.check_probe(
        args.reference_probe
    )
    if status != "reachable" or q_terminal is None:
        raise AssertionError("published 2.5e-7 reference solve is not strict")
    results = [
        leakage.validate_log(
            path.read_text(errors="replace"),
            f"published quarter audit {label}",
            solvers=quarter.NEW_SOLVERS,
            begin_marker=quarter.BEGIN_MARKER,
            complete_marker=quarter.COMPLETE_MARKER,
            call_entries=quarter.CALL_ENTRIES,
        )
        for path, label in (
            (args.reference_compare_a, "A"),
            (args.reference_compare_b, "B"),
        )
    ]
    if results[0]["canonical"] != results[1]["canonical"]:
        raise AssertionError("published quarter SPOLEQA processes are not exact")
    published = results[0]
    if f'{published["k"]["FLUX_25E8"]:.6e}' != f"{q_audit[0]:.6e}":
        raise AssertionError("published quarter SPOLEQA K contradicts its probe")
    reference_terminal_k = terminal_keff(
        args.reference_probe,
        "LEVEL5-QUARTER-BEGIN",
        "LEVEL5-QUARTER-FLU-END",
    )
    if published["k"]["FLUX_25E8"] != leakage.f32(reference_terminal_k):
        raise AssertionError(
            "published quarter SPOLEQA K does not equal terminal KEFF in binary32"
        )
    return {"audit": published, "quarter": q_audit}


def bind_probe(
    fresh_quarter: tuple[float, ...],
    reference: dict[str, object],
    args: argparse.Namespace,
) -> None:
    if fresh_quarter != reference["quarter"]:
        raise AssertionError("fresh 2.5e-7 audit differs from published quarter")
    if args.new_track.read_bytes() != args.reference_track.read_bytes():
        raise AssertionError("fresh operator track is not byte-identical to quarter artifact")
    if args.new_quarter_flux.read_bytes() != args.reference_quarter_flux.read_bytes():
        raise AssertionError("fresh 2.5e-7 L_FLUX is not byte-identical to quarter artifact")


def check_comparisons(
    paths: list[Path],
    probe_quarter: tuple[float, ...],
    probe_eighth: tuple[float, ...],
    terminal_quarter_k: float,
    terminal_eighth_k: float,
    reference: dict[str, object],
) -> list[tuple[str, float, float]]:
    results = [
        leakage.validate_log(
            path.read_text(errors="replace"),
            f"eighth leakage audit {label}",
            solvers=NEW_SOLVERS,
            begin_marker=BEGIN_MARKER,
            complete_marker=COMPLETE_MARKER,
            call_entries=CALL_ENTRIES,
        )
        for path, label in zip(paths, ("A", "B"))
    ]
    if results[0]["canonical"] != results[1]["canonical"]:
        raise AssertionError("eighth SPOLEQA outputs differ across processes")
    current = results[0]
    published = reference["audit"]
    if f'{current["k"]["FLUX_25E8"]:.6e}' != f"{probe_quarter[0]:.6e}":
        raise AssertionError("SPOLEQA 2.5e-7 K contradicts the rounded probe K")
    if f'{current["k"]["FLUX_125E9"]:.6e}' != f"{probe_eighth[0]:.6e}":
        raise AssertionError("SPOLEQA 1.25e-7 K contradicts the rounded probe K")
    if current["k"]["FLUX_25E8"] != leakage.f32(terminal_quarter_k):
        raise AssertionError("SPOLEQA 2.5e-7 K does not equal terminal KEFF in binary32")
    if current["k"]["FLUX_125E9"] != leakage.f32(terminal_eighth_k):
        raise AssertionError("SPOLEQA 1.25e-7 K does not equal terminal KEFF in binary32")
    if current["k"]["FLUX_25E8"] != published["k"]["FLUX_25E8"]:
        raise AssertionError("fresh and published 2.5e-7 SPOLEQA K values differ")
    for key in ("direct", "telescope", "global_telescope"):
        if current[key]["FLUX_25E8"] != published[key]["FLUX_25E8"]:
            raise AssertionError(f"fresh 2.5e-7 {key} differs from published quarter")
    for method in leakage.METHODS:
        if current["methods"][("FLUX_25E8", method)] != published["methods"][
            ("FLUX_25E8", method)
        ]:
            raise AssertionError(
                f"fresh 2.5e-7 {method} arithmetic differs from published quarter"
            )

    classifications: list[tuple[str, float, float]] = []
    for method in leakage.METHODS:
        previous_span = published["spans"][method][2]
        current_span = current["spans"][method][2]
        classification = (
            "TOLERANCE-SPAN-DECREASES"
            if current_span < previous_span
            else "TOLERANCE-SPAN-DOES-NOT-DECREASE"
        )
        classifications.append((classification, previous_span, current_span))
    return classifications


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--deck", type=Path, required=True)
    parser.add_argument("--reference-quarter-deck", type=Path, required=True)
    parser.add_argument("--reference-operator-deck", type=Path, required=True)
    parser.add_argument("--reference-probe", type=Path, required=True)
    parser.add_argument("--reference-compare-a", type=Path, required=True)
    parser.add_argument("--reference-compare-b", type=Path, required=True)
    parser.add_argument("--reference-classification", type=Path, required=True)
    parser.add_argument("--reference-track", type=Path, required=True)
    parser.add_argument("--reference-quarter-flux", type=Path, required=True)
    parser.add_argument("--new-track", type=Path, required=True)
    parser.add_argument("--new-quarter-flux", type=Path, required=True)
    parser.add_argument("--probe-only", action="store_true")
    parser.add_argument("probe_log", type=Path)
    parser.add_argument("compare_logs", type=Path, nargs="*")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    static_contract(
        args.source,
        args.deck,
        args.reference_quarter_deck,
        args.reference_operator_deck,
    )
    reference = validate_reference(args)
    status, q_audit, e_audit, q_terminal, e_terminal = check_probe(args.probe_log)
    bind_probe(q_audit, reference, args)

    if args.probe_only:
        if args.compare_logs:
            raise AssertionError("probe-only invocation received comparison logs")
        if status == "unreachable":
            print(
                "LEVEL5 EIGHTH LEAKAGE UNREACHABLE: fresh 2.5e-7 solve is "
                "strict and positive with finite nonnegative balance diagnostics "
                "and is byte-bound to the published quarter artifact; fresh "
                "1.25e-7 solve reached EXTE=500 without satisfying the strict "
                "three-control gate. No SPOLEQA comparison is accepted."
            )
            raise SystemExit(EXPECTED_UNREACHABLE)
        if e_terminal is None:
            raise AssertionError("reachable probe lacks its 1.25e-7 terminal audit")
        print(
            "LEVEL5 EIGHTH LEAKAGE PROBE REACHABLE: same checkpoint/operator and "
            "two fresh positive solves; terminal state STRICT/STRICT; "
            f"k 2.5e-7/1.25e-7={q_audit[0]:.9f}/{e_audit[0]:.9f}; "
            f"balance={q_audit[1]:.3e}/{e_audit[1]:.3e}; outer iterations="
            f"{q_terminal.outer_iterations}/{e_terminal.outer_iterations}"
        )
        return

    if status != "reachable" or e_terminal is None:
        raise AssertionError("SPOLEQA comparison is forbidden after an unreachable probe")
    if len(args.compare_logs) != 2:
        raise AssertionError("reachable audit requires two independent SPOLEQA logs")
    classifications = check_comparisons(
        args.compare_logs,
        q_audit,
        e_audit,
        terminal_keff(
            args.probe_log,
            "LEVEL5-EIGHTH-QUARTER-BEGIN",
            "LEVEL5-EIGHTH-QUARTER-FLU-END",
        ),
        terminal_keff(
            args.probe_log,
            "LEVEL5-EIGHTH-BEGIN",
            "LEVEL5-EIGHTH-FLU-END",
        ),
        reference,
    )
    fields = "; ".join(
        f"{method} {classification} {previous:.17e}->{current:.17e}"
        for method, (classification, previous, current) in zip(
            leakage.METHODS,
            classifications,
        )
    )
    print(
        "LEVEL5 EIGHTH LEAKAGE AUDIT PASS: 81/81 SPOLEQA records complete and "
        f"exact across two processes; {fields}. These fixed-operator tolerance-"
        "span classifications are neither Picard contraction statements nor a "
        "convergence proof or acceptance gate."
    )


if __name__ == "__main__":
    main()
