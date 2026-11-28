#!/usr/bin/env python3
"""Check the fixed-operator 6.25e-8 -> 3.125e-8 saturation audit."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re

import check_checkpoint_leakage_audit as leakage
import check_checkpoint_leakage_eighth as eighth
import check_checkpoint_leakage_quarter as quarter
import check_checkpoint_leakage_sixteenth as sixteenth
import check_checkpoint_solver as solver


EXPECTED_UNREACHABLE = 10
NEW_SOLVERS = ("FLUX_BASE", "FLUX_FINE")
BEGIN_MARKER = "LEVEL5-SATURATION-LEAKAGE-BEGIN"
COMPLETE_MARKER = "LEVEL5-SATURATION-LEAKAGE-COMPLETE"
CALL_ENTRIES = ("SNAP", "FLUX_BASE", "FLUX_FINE", "TRACK_ARCH")
BASE_BEGIN = "LEVEL5-SATURATION-BASE-BEGIN"
BASE_FLU_END = "LEVEL5-SATURATION-BASE-FLU-END"
FINE_BEGIN = "LEVEL5-SATURATION-FINE-BEGIN"
FINE_FLU_END = "LEVEL5-SATURATION-FINE-FLU-END"


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def _check_cle_tokens(deck: str) -> None:
    """Keep every bare CLE token within the interpreter's 12-character limit."""

    code = "\n".join(
        line for line in deck.splitlines() if not line.lstrip().startswith("*")
    )
    code = re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"", " ", code)
    too_long = sorted(
        {
            token
            for token in re.findall(r"[A-Za-z_][A-Za-z0-9_-]*", code)
            if len(token) > 12
        }
    )
    if too_long:
        raise AssertionError(f"bare CLE tokens exceed 12 characters: {too_long}")


def static_contract(
    source_path: Path,
    deck_path: Path,
    reference_sixteenth_deck: Path,
    reference_eighth_deck: Path,
    reference_quarter_deck: Path,
    reference_operator_deck: Path,
) -> None:
    """Require the published rank-one operator and two fresh controlled solves."""

    sixteenth.static_contract(
        source_path,
        reference_sixteenth_deck,
        reference_eighth_deck,
        reference_quarter_deck,
        reference_operator_deck,
    )
    deck = deck_path.read_text(errors="replace")
    reference = reference_sixteenth_deck.read_text(errors="replace")
    _check_cle_tokens(deck)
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
                f"saturation deck changes the published operator statement {lhs}"
            )

    for pattern, label in (
        (r"^INTEGER\s+compare_mode\s*:=\s*0\s*;\s*$", "probe-mode default"),
        (r"^REAL\s+eps_base\s*:=\s*6\.25E-8\s*;\s*$", "baseline tolerance"),
        (r"^REAL\s+eps_fine\s*:=\s*3\.125E-8\s*;\s*$", "fine tolerance"),
    ):
        one(pattern, deck, label, re.MULTILINE)

    expected_base = (
        "MACROLIB3 TRKAX SYSTEM_AX :: EDIT 1 TYPE K B1 SIGS EXTE 500 "
        "<<eps_base>> UNKT <<eps_base>> THER <<eps_base>>"
    )
    expected_fine = (
        "MACROLIB3 TRKAX SYSTEM_AX :: EDIT 1 TYPE K B1 SIGS EXTE 500 "
        "<<eps_fine>> UNKT <<eps_fine>> THER <<eps_fine>>"
    )
    if (
        quarter.normalized_statement(deck, "BASE_SOLVE", "FLU") != expected_base
        or quarter.normalized_statement(deck, "FINE_SOLVE", "FLU")
        != expected_fine
    ):
        raise AssertionError("fresh FLU calls do not expose all three exact controls")
    if len(re.findall(r"^\s*\w+\s*:=\s*FLU:", deck, re.MULTILINE)) != 2:
        raise AssertionError("saturation deck must contain exactly two fresh FLU calls")

    for pattern, label in (
        (r"^\s*FLUX_BASE\s*:=\s*BASE_SOLVE\s*;\s*$", "baseline archive"),
        (r"^\s*FLUX_FINE\s*:=\s*FINE_SOLVE\s*;\s*$", "fine archive"),
        (r"^\s*TRACK_ARCH\s*:=\s*TRKAX\s*;\s*$", "track archive"),
        (
            r"^\s*SPOLEQA:\s+SNAP\s+FLUX_BASE\s+FLUX_FINE\s+"
            r"TRACK_ARCH\s*;\s*$",
            "read-only SPOLEQA call",
        ),
    ):
        one(pattern, deck, label, re.MULTILINE)
    if re.search(r":=\s*SPOLEQA\s*:", deck):
        raise AssertionError("SPOLEQA is incorrectly used as a mutating assignment")
    for forbidden in ("SPOLEAK", "SPOCONV", "SPOPROJ"):
        if re.search(rf"\b{forbidden}\s*:", deck):
            raise AssertionError(f"saturation deck contains forbidden module {forbidden}")
    for empirical in (r"\bALPHA\b", r"\bRELA\b", r"\bDAMP", r"\bCLIP"):
        if re.search(empirical, deck, re.IGNORECASE):
            raise AssertionError(f"saturation deck contains empirical control {empirical}")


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
            raise AssertionError(f"saturation probe contains {forbidden}")
    if any(payload == COMPLETE_MARKER for payload, _ in records):
        raise AssertionError("probe executed the read-only leakage comparison")
    if len(re.findall(r"^->@BEGIN MODULE : FLU:\s*$", text, re.MULTILINE)) != 2:
        raise AssertionError("probe did not execute exactly two FLU modules")
    if re.search(r"^->@BEGIN MODULE : SPOLEQA:\s*$", text, re.MULTILINE):
        raise AssertionError("probe executed SPOLEQA before strict acceptance")

    ranks = [
        int(match.group(1))
        for payload, _ in records
        if (
            match := re.fullmatch(
                r"LEVEL5-SATURATION-SELECTED-RANK\s+(\d+)", payload
            )
        )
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
        records, "LEVEL5-SATURATION-BASE-EPS-OUT/UNK/INR", 6.25e-8
    )
    solver.parse_control(
        records, "LEVEL5-SATURATION-FINE-EPS-OUT/UNK/INR", 3.125e-8
    )

    base_begin = solver.one_record(records, BASE_BEGIN)[1]
    base_flu_end = solver.one_record(records, BASE_FLU_END)[1]
    fine_begin = solver.one_record(records, FINE_BEGIN)[1]
    fine_flu_end = solver.one_record(records, FINE_FLU_END)[1]
    probe_end = solver.one_record(records, "LEVEL5-SATURATION-PROBE-COMPLETE")[1]
    base_audit_pos = [
        position
        for payload, position in records
        if payload.startswith("LEVEL5-SATURATION-BASE-END ")
    ]
    fine_audit_pos = [
        position
        for payload, position in records
        if payload.startswith("LEVEL5-SATURATION-FINE-END ")
    ]
    if len(base_audit_pos) != 1 or len(fine_audit_pos) != 1:
        raise AssertionError("missing unique probe solution audit markers")
    if not (
        base_begin
        < base_flu_end
        < base_audit_pos[0]
        < fine_begin
        < fine_flu_end
        < fine_audit_pos[0]
        < probe_end
    ):
        raise AssertionError("invalid saturation probe stage ordering")
    normal_end = list(
        re.finditer(
            r"^\s*normal end of execution for dragon\b",
            text,
            re.IGNORECASE | re.MULTILINE,
        )
    )
    if len(normal_end) != 1 or normal_end[0].start() <= probe_end:
        raise AssertionError("saturation probe is truncated or lacks one normal end")

    base_scope = text[base_begin:base_flu_end]
    fine_scope = text[fine_begin:fine_flu_end]
    warnings = [match.start() for match in re.finditer("CONVERGENCE NOT REACHED", text)]
    base_warnings = [p for p in warnings if base_begin < p < base_flu_end]
    fine_warnings = [p for p in warnings if fine_begin < p < fine_flu_end]
    outside = [p for p in warnings if p not in base_warnings and p not in fine_warnings]
    if base_warnings or outside:
        raise AssertionError(
            f"warning outside the possible fine failure: {base_warnings}/{outside}"
        )

    base_terminal = solver.parse_terminal_strict(
        base_scope, "fresh 6.25e-8 rank-one", "BASE_SOLVE", 6.25e-8
    )
    quarter.validate_success_terminal_records(
        base_scope, "fresh 6.25e-8 rank-one", 6.25e-8, base_terminal
    )
    base_audit = solver.parse_audit(records, "LEVEL5-SATURATION-BASE-END")
    fine_audit = solver.parse_audit(records, "LEVEL5-SATURATION-FINE-END")
    if fine_warnings:
        if len(fine_warnings) != 3:
            raise AssertionError("fine failure does not have three warning records")
        quarter.validate_unreachable_scope(
            fine_scope, "FINE_SOLVE", 3.125e-8, "3.125e-8 rank-one"
        )
        return "unreachable", base_audit, fine_audit, base_terminal, None
    fine_terminal = solver.parse_terminal_strict(
        fine_scope, "fresh 3.125e-8 rank-one", "FINE_SOLVE", 3.125e-8
    )
    quarter.validate_success_terminal_records(
        fine_scope, "fresh 3.125e-8 rank-one", 3.125e-8, fine_terminal
    )
    return "reachable", base_audit, fine_audit, base_terminal, fine_terminal


def validate_reference(args: argparse.Namespace) -> dict[str, object]:
    if args.reference_classification.read_text(errors="strict").strip() != "REACHABLE":
        raise AssertionError("published sixteenth artifact is not classified REACHABLE")
    sixteenth.static_contract(
        args.source,
        args.reference_sixteenth_deck,
        args.reference_eighth_deck,
        args.reference_quarter_deck,
        args.reference_operator_deck,
    )
    status, _, base_audit, _, base_terminal = sixteenth.check_probe(
        args.reference_probe
    )
    if status != "reachable" or base_terminal is None:
        raise AssertionError("published 6.25e-8 reference solve is not strict")
    results = [
        leakage.validate_log(
            path.read_text(errors="replace"),
            f"published sixteenth audit {label}",
            solvers=sixteenth.NEW_SOLVERS,
            begin_marker=sixteenth.BEGIN_MARKER,
            complete_marker=sixteenth.COMPLETE_MARKER,
            call_entries=sixteenth.CALL_ENTRIES,
        )
        for path, label in (
            (args.reference_compare_a, "A"),
            (args.reference_compare_b, "B"),
        )
    ]
    if results[0]["canonical"] != results[1]["canonical"]:
        raise AssertionError("published sixteenth SPOLEQA processes are not exact")
    published = results[0]
    if f'{published["k"]["FLUX_625E10"]:.6e}' != f"{base_audit[0]:.6e}":
        raise AssertionError("published sixteenth SPOLEQA K contradicts its probe")
    terminal_k = eighth.terminal_keff(
        args.reference_probe,
        "LEVEL5-SIXTEENTH-BEGIN",
        "LEVEL5-SIXTEENTH-FLU-END",
    )
    if published["k"]["FLUX_625E10"] != leakage.f32(terminal_k):
        raise AssertionError(
            "published sixteenth SPOLEQA K does not equal terminal KEFF in binary32"
        )
    return {"audit": published, "base": base_audit, "terminal": base_terminal}


def bind_probe(
    base_audit: tuple[float, ...],
    base_terminal: solver.TerminalAudit,
    reference: dict[str, object],
    args: argparse.Namespace,
) -> None:
    if base_audit != reference["base"]:
        raise AssertionError("fresh 6.25e-8 audit differs from published sixteenth")
    fresh_records = solver.runtime_records(args.probe_log.read_text(errors="replace"))
    reference_records = solver.runtime_records(
        args.reference_probe.read_text(errors="replace")
    )
    fresh_payloads = [
        payload.removeprefix("LEVEL5-SATURATION-BASE-END").strip()
        for payload, _ in fresh_records
        if payload.startswith("LEVEL5-SATURATION-BASE-END ")
    ]
    reference_payloads = [
        payload.removeprefix("LEVEL5-SIXTEENTH-END").strip()
        for payload, _ in reference_records
        if payload.startswith("LEVEL5-SIXTEENTH-END ")
    ]
    if len(fresh_payloads) != 1 or fresh_payloads != reference_payloads:
        raise AssertionError(
            "fresh 6.25e-8 audit payload is not byte-identical to published sixteenth"
        )
    if base_terminal != reference["terminal"]:
        raise AssertionError("fresh 6.25e-8 terminal audit differs from published sixteenth")
    if args.new_track.read_bytes() != args.reference_track.read_bytes():
        raise AssertionError("fresh operator track is not byte-identical to sixteenth artifact")
    if args.new_base_flux.read_bytes() != args.reference_base_flux.read_bytes():
        raise AssertionError("fresh 6.25e-8 L_FLUX is not byte-identical to sixteenth artifact")


def classify_spans(
    current: dict[str, object],
    published: dict[str, object],
    archive_equal: bool,
) -> tuple[str, list[tuple[str, str, float, float]]]:
    rows: list[tuple[str, str, float, float]] = []
    if archive_equal:
        for method in leakage.METHODS:
            left, right, span = current["spans"][method]
            if left != right or span != 0.0:
                raise AssertionError(
                    f"byte-identical archives have nonzero {method} span: {span!r}"
                )
            rows.append((method, "PRECISION-SATURATED", span, span))
        return "PRECISION-SATURATED", rows

    labels: list[str] = []
    for method in leakage.METHODS:
        previous = published["spans"][method][2]
        current_span = current["spans"][method][2]
        label = (
            "TOLERANCE-SPAN-DECREASES"
            if current_span < previous
            else "TOLERANCE-SPAN-DOES-NOT-DECREASE"
        )
        labels.append(f"{method}:{label}")
        rows.append((method, label, previous, current_span))
    return ";".join(labels), rows


def check_comparisons(
    paths: list[Path],
    probe_base: tuple[float, ...],
    probe_fine: tuple[float, ...],
    terminal_base_k: float,
    terminal_fine_k: float,
    reference: dict[str, object],
    archive_equal: bool,
) -> tuple[str, list[tuple[str, str, float, float]]]:
    results = [
        leakage.validate_log(
            path.read_text(errors="replace"),
            f"saturation leakage audit {label}",
            solvers=NEW_SOLVERS,
            begin_marker=BEGIN_MARKER,
            complete_marker=COMPLETE_MARKER,
            call_entries=CALL_ENTRIES,
        )
        for path, label in zip(paths, ("A", "B"))
    ]
    if results[0]["canonical"] != results[1]["canonical"]:
        raise AssertionError("saturation SPOLEQA outputs differ across processes")
    current = results[0]
    published = reference["audit"]
    for solver_name, audit, terminal_k in (
        ("FLUX_BASE", probe_base, terminal_base_k),
        ("FLUX_FINE", probe_fine, terminal_fine_k),
    ):
        if f'{current["k"][solver_name]:.6e}' != f"{audit[0]:.6e}":
            raise AssertionError(f"SPOLEQA {solver_name} K contradicts the probe")
        if current["k"][solver_name] != leakage.f32(terminal_k):
            raise AssertionError(
                f"SPOLEQA {solver_name} K does not equal terminal KEFF in binary32"
            )

    if current["k"]["FLUX_BASE"] != published["k"]["FLUX_625E10"]:
        raise AssertionError("fresh and published 6.25e-8 SPOLEQA K values differ")
    for key in ("direct", "telescope", "global_telescope"):
        if current[key]["FLUX_BASE"] != published[key]["FLUX_625E10"]:
            raise AssertionError(f"fresh 6.25e-8 {key} differs from published sixteenth")
    for method in leakage.METHODS:
        if current["methods"][("FLUX_BASE", method)] != published["methods"][
            ("FLUX_625E10", method)
        ]:
            raise AssertionError(
                f"fresh 6.25e-8 {method} arithmetic differs from published sixteenth"
            )

    if archive_equal:
        if probe_base != probe_fine or current["k"]["FLUX_BASE"] != current["k"][
            "FLUX_FINE"
        ]:
            raise AssertionError("byte-identical flux archives have different audits")
        for key in ("direct", "telescope", "global_telescope"):
            if current[key]["FLUX_BASE"] != current[key]["FLUX_FINE"]:
                raise AssertionError(f"byte-identical archives differ in {key}")
        for method in leakage.METHODS:
            if current["methods"][("FLUX_BASE", method)] != current["methods"][
                ("FLUX_FINE", method)
            ]:
                raise AssertionError(f"byte-identical archives differ in {method}")
    return classify_spans(current, published, archive_equal)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--deck", type=Path, required=True)
    parser.add_argument("--reference-sixteenth-deck", type=Path, required=True)
    parser.add_argument("--reference-eighth-deck", type=Path, required=True)
    parser.add_argument("--reference-quarter-deck", type=Path, required=True)
    parser.add_argument("--reference-operator-deck", type=Path, required=True)
    parser.add_argument("--reference-probe", type=Path, required=True)
    parser.add_argument("--reference-compare-a", type=Path, required=True)
    parser.add_argument("--reference-compare-b", type=Path, required=True)
    parser.add_argument("--reference-classification", type=Path, required=True)
    parser.add_argument("--reference-track", type=Path, required=True)
    parser.add_argument("--reference-base-flux", type=Path, required=True)
    parser.add_argument("--new-track", type=Path, required=True)
    parser.add_argument("--new-base-flux", type=Path, required=True)
    parser.add_argument("--new-fine-flux", type=Path, required=True)
    parser.add_argument("--probe-only", action="store_true")
    parser.add_argument("probe_log", type=Path)
    parser.add_argument("compare_logs", type=Path, nargs="*")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    static_contract(
        args.source,
        args.deck,
        args.reference_sixteenth_deck,
        args.reference_eighth_deck,
        args.reference_quarter_deck,
        args.reference_operator_deck,
    )
    reference = validate_reference(args)
    status, base_audit, fine_audit, base_terminal, fine_terminal = check_probe(
        args.probe_log
    )
    bind_probe(base_audit, base_terminal, reference, args)

    zero_note = (
        "E=0 means finite-precision monitored-iteration stagnation only; it is "
        "not a zero equation residual or zero physical error."
    )
    if args.probe_only:
        if args.compare_logs:
            raise AssertionError("probe-only invocation received comparison logs")
        if status == "unreachable":
            print(
                "LEVEL5 SATURATION LEAKAGE UNREACHABLE: fresh 6.25e-8 baseline "
                "is strict, STATE=1, positive, balanced, and byte-bound to the "
                "published sixteenth artifact; fresh 3.125e-8 reached EXTE=500 "
                "without satisfying the strict three-control gate. No SPOLEQA "
                f"comparison is accepted. {zero_note}"
            )
            raise SystemExit(EXPECTED_UNREACHABLE)
        if fine_terminal is None:
            raise AssertionError("reachable probe lacks its fine terminal audit")
        relation = (
            "byte-identical"
            if args.new_base_flux.read_bytes() == args.new_fine_flux.read_bytes()
            else "byte-different"
        )
        print(
            "LEVEL5 SATURATION LEAKAGE PROBE REACHABLE: same checkpoint/operator "
            "and two fresh positive solves; terminal state STRICT/STRICT with "
            f"STATE=1; archives are {relation}; outer iterations="
            f"{base_terminal.outer_iterations}/{fine_terminal.outer_iterations}. "
            f"{zero_note}"
        )
        return

    if status != "reachable" or fine_terminal is None:
        raise AssertionError("SPOLEQA comparison is forbidden after an unreachable probe")
    if len(args.compare_logs) != 2:
        raise AssertionError("reachable audit requires two independent SPOLEQA logs")
    archive_equal = args.new_base_flux.read_bytes() == args.new_fine_flux.read_bytes()
    classification, rows = check_comparisons(
        args.compare_logs,
        base_audit,
        fine_audit,
        eighth.terminal_keff(args.probe_log, BASE_BEGIN, BASE_FLU_END),
        eighth.terminal_keff(args.probe_log, FINE_BEGIN, FINE_FLU_END),
        reference,
        archive_equal,
    )
    print(f"CLASSIFICATION={classification}")
    if classification == "PRECISION-SATURATED":
        print(
            "LEVEL5 SATURATION LEAKAGE AUDIT PASS: 81/81 SPOLEQA records are "
            "complete and exact across two processes; baseline and fine XSM "
            "bytes are identical and SP32/DP64/TEL64 spans are exactly zero. "
            "PRECISION-SATURATED is an archive-byte classification only, not a "
            "convergence claim or a zero-physical-error claim."
        )
        return
    fields = "; ".join(
        f"{method} {label} {previous:.17e}->{current:.17e}"
        for method, label, previous, current in rows
    )
    print(
        "LEVEL5 SATURATION LEAKAGE AUDIT PASS: 81/81 SPOLEQA records are "
        f"complete and exact across two processes; {fields}. These are only "
        "fixed-operator tolerance-span classifications, not a convergence, "
        "contraction, or physical-acceptance claim."
    )


if __name__ == "__main__":
    main()
