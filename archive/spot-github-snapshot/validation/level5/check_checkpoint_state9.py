#!/usr/bin/env python3
"""Validate one strict, direct and unrelaxed Level-5 map from x8 to x9."""

from __future__ import annotations

import argparse
import filecmp
import math
import re
from dataclasses import dataclass
from pathlib import Path

import check_checkpoint_direct_map as base
import check_checkpoint_state8 as previous


NUMBER = base.NUMBER
EPS = base.EPS


@dataclass(frozen=True)
class TextPath:
    """Small read-only Path substitute for strict in-memory template reuse."""

    text: str
    name: str

    def read_text(self, *args: object, **kwargs: object) -> str:
        del args, kwargs
        return self.text


_STATE9_TO_STATE8 = {
    "state8_complete.xsm": "state7_complete.xsm",
    "state8_axial.xsm": "state7_axial.xsm",
    "state9_pre_return.xsm": "state8_pre_return.xsm",
    "state9_complete.xsm": "state8_complete.xsm",
    "state9_axial.xsm": "state8_axial.xsm",
    "LEVEL5-STATE9": "LEVEL5-STATE8",
    "STATE8_ARCH": "STATE7_ARCH",
    "S9PRE_ARCH": "S8PRE_ARCH",
    "STATE9_ARCH": "STATE8_ARCH",
    "AX8_ARCH": "AX7_ARCH",
    "AX9_ARCH": "AX8_ARCH",
    "leak9": "leak8",
    "gbal9": "gbal8",
    "gmax9": "gmax8",
    "pmin9": "pmin8",
    "nmas9": "nmas8",
    "non9": "non8",
    "AX9": "AX8",
    "k8": "k7",
    "k9": "k8",
}


def placeholder_map(text: str, replacements: dict[str, str]) -> str:
    """Apply a simultaneous token map without any AX8/AX9-style cascade."""

    ordered = sorted(replacements, key=len, reverse=True)
    placeholders = {
        token: f"@@SPOT_GENERATION_TOKEN_{index:03d}@@"
        for index, token in enumerate(ordered)
    }
    if any(placeholder in text for placeholder in placeholders.values()):
        raise AssertionError("generation-map placeholder collides with input text")
    pattern = re.compile("|".join(re.escape(token) for token in ordered))
    staged = pattern.sub(lambda match: placeholders[match.group(0)], text)
    for token in ordered:
        staged = staged.replace(placeholders[token], replacements[token])
    return staged


def as_state8(text: str) -> str:
    """Map only generation-specific names onto the accepted state-8 template."""

    return placeholder_map(text, _STATE9_TO_STATE8)


def as_state9(text: str) -> str:
    """Inverse map used to prove that template adaptation loses no text."""

    inverse = {value: key for key, value in _STATE9_TO_STATE8.items()}
    if len(inverse) != len(_STATE9_TO_STATE8):
        raise AssertionError("generation map is not one-to-one")
    return placeholder_map(text, inverse)


def static_contract(probe: Path, compare: Path) -> None:
    """Lock state-nine objects, then replay the complete state-eight contract."""

    probe_text = probe.read_text()
    compare_text = compare.read_text()
    declarations = (
        r"XSM_FILE\s+STATE8_ARCH\s*::\s*FILE\s+'\./state8_complete\.xsm'\s*;",
        r"XSM_FILE\s+AX8_ARCH\s*::\s*FILE\s+'\./state8_axial\.xsm'\s*;",
        r"XSM_FILE\s+TRACK_AX\s*::\s*FILE\s+'\./solver_track\.xsm'\s*;",
        r"XSM_FILE\s+S9PRE_ARCH\s*::\s*FILE\s+'\./state9_pre_return\.xsm'\s*;",
        r"XSM_FILE\s+AX9_ARCH\s*::\s*FILE\s+'\./state9_axial\.xsm'\s*;",
        r"XSM_FILE\s+STATE9_ARCH\s*::\s*FILE\s+'\./state9_complete\.xsm'\s*;",
    )
    direct_requirements = (
        r"SNAP\s*:=\s*RECOVER:\s*STATE8_ARCH\s*::\s*ITEM\s+1\s*;",
        r"SNAP\s*:=\s*SPOPROJ:\s*SNAP\s+AX8_ARCH\s+TRACK_AX\s*::\s*;",
        r"SNAP\s*:=\s*SpotRefFS\s+SNAP\s+TRACK\s+TRACK_f\s*::\s*"
        r"<<k8>>\s+<<solver_eps>>\s*;",
        r"AX9\s*:=\s*FLU:\s*MACROLIB3\s+TRACK_AX\s+SYSTEM_AX\s*::",
        r"AX9\s*:=\s*SPOGBAL:\s*AX9\s+TRACK_AX\s+SYSTEM_AX\s*::\s*;",
        r"S9PRE_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
        r"AX9_ARCH\s*:=\s*AX9\s*;",
        r"SNAP\s*:=\s*SPOLEAK:\s*SNAP\s+AX9_ARCH\s+TRACK_AX\s*::\s*"
        r">>leak9<<\s*;",
        r"SNAP\s*:=\s*SPOCONV:\s*SNAP\s+STATE8_ARCH\s*::\s*;",
        r"STATE9_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
    )
    missing = [
        pattern
        for pattern in (*declarations, *direct_requirements)
        if not re.search(pattern, probe_text, re.IGNORECASE)
    ]
    if missing:
        raise AssertionError(
            f"state-nine deck violates its generation-specific layout: {missing}"
        )
    if any(
        token in probe_text
        for token in ("STATE7_ARCH", "AX7_ARCH", "S8PRE_ARCH", "LEVEL5-STATE8-")
    ):
        raise AssertionError("state-nine deck contains a prior-generation object/marker")
    if 'ECHO "LEVEL5-STATE9-STEP-BEGIN"' not in probe_text or (
        'ECHO "LEVEL5-STATE9-COMPARE-BEGIN"' not in probe_text
    ):
        raise AssertionError("state-nine deck lacks its guarded stage markers")
    executable = previous.executable_source(probe_text)
    if any(
        re.search(pattern, executable, re.IGNORECASE)
        for pattern in (
            r"\bEMPIR\w*\b",
            r"\bCALIBRAT\w*\b",
            r"\bTUN(?:E|ED|ING)\b",
        )
    ):
        raise AssertionError("state-nine deck contains an empirical model control")

    # The simultaneous mapping cannot cascade AX9 -> AX8 -> AX7.  It therefore
    # preserves the input/output distinction while reusing every strict static
    # rule already accepted for x7 -> x8.
    mapped_probe = as_state8(probe_text)
    mapped_compare = as_state8(compare_text)
    if as_state9(mapped_probe) != probe_text or as_state9(mapped_compare) != compare_text:
        raise AssertionError("state-nine/state-eight generation map is not exact")
    previous.static_contract(
        TextPath(mapped_probe, probe.name),
        TextPath(mapped_compare, compare.name),
    )


def check_probe(path: Path, state9_pre: Path, axial9: Path) -> dict[str, object]:
    """Reuse the full four-solve state-eight runtime audit after name mapping."""

    text = path.read_text(errors="replace")
    if "LEVEL5-STATE9-STEP-BEGIN" not in text or "LEVEL5-STATE8-STEP-BEGIN" in text:
        raise AssertionError("probe log is not the state-nine continuation")
    return previous.check_probe(
        TextPath(as_state8(text), path.name), state9_pre, axial9
    )


def parse_compare(path: Path) -> dict[str, object]:
    """Parse one x9 return with the accepted state-eight primitive checker."""

    text = path.read_text(errors="replace")
    if (
        "LEVEL5-STATE9-COMPARE-BEGIN" not in text
        or "LEVEL5-STATE8-COMPARE-BEGIN" in text
    ):
        raise AssertionError(f"{path.name} is not a state-nine comparison")
    parsed = previous.parse_compare(TextPath(as_state8(text), path.name))
    parsed["k9"] = parsed.pop("k8")
    return parsed


def check_previous(
    compare_a: Path,
    compare_b: Path,
    state: Path,
    check_log: Path,
) -> dict[str, object]:
    """Bind canonical x8 to both upstream comparisons and the frozen check."""

    first = previous.parse_compare(compare_a)
    second = previous.parse_compare(compare_b)
    if first != second:
        raise AssertionError("the two upstream x8 comparison outputs differ")
    if not state.is_file() or state.stat().st_size == 0:
        raise AssertionError("the canonical upstream state-eight XSM is missing")
    check_text = check_log.read_text(errors="replace")
    if "LEVEL5 STATE8 PASS (LOCAL DYNAMICS ONLY)" not in check_text:
        raise AssertionError("frozen upstream check is not the accepted state-eight check")
    accepted_hashes = re.findall(
        r"completed archives are byte-identical\s*"
        r"\(sha256=([0-9a-f]{64})\)",
        check_text,
        re.IGNORECASE,
    )
    if len(accepted_hashes) != 1:
        raise AssertionError("upstream state-eight check lacks one accepted x8 hash")
    actual_hash = base.sha256(state)
    if actual_hash.lower() != accepted_hashes[0].lower():
        raise AssertionError(
            "canonical state-eight XSM hash differs from the frozen accepted check"
        )
    return first


def check_final(
    compare_a: Path,
    compare_b: Path,
    state9_a: Path,
    state9_b: Path,
    upstream: dict[str, object],
    probe: dict[str, object],
) -> dict[str, object]:
    """Reconstruct every x9 residual independently from full primitives."""

    first = parse_compare(compare_a)
    second = parse_compare(compare_b)
    if first != second:
        raise AssertionError("the two state-nine comparison outputs differ")
    if not state9_a.is_file() or not state9_b.is_file() or not filecmp.cmp(
        state9_a, state9_b, shallow=False
    ):
        raise AssertionError("the two completed state-nine XSM files differ")

    direct8 = upstream["direct"]
    direct9 = first["direct"]
    k8 = float(upstream["k8"])
    k9 = float(first["k9"])
    if first["result"][0] != base.echo_real(k8):
        raise AssertionError("state-nine comparison does not retain upstream K8")
    if base.f32(float(probe["terminal_keff"])) != k9:
        raise AssertionError("AX9 terminal K and direct-return K differ")

    expected_rho = abs(1.0 / k9 - 1.0 / k8)
    leak_scale = max(
        *(abs(value) for value in direct8[1:]),
        *(abs(value) for value in direct9[1:]),
    )
    expected_leak = 0.0 if leak_scale == 0.0 else direct9[0] / leak_scale
    dot, norm_current2, norm_previous2, residual2, phi_scale = first["primitive"]
    primitives = (dot, norm_current2, norm_previous2, residual2, phi_scale)
    if (
        any(not math.isfinite(value) for value in primitives)
        or norm_current2 <= 0.0
        or norm_previous2 <= 0.0
        or residual2 < 0.0
    ):
        raise AssertionError(f"invalid state-nine SPOCONV primitives: {primitives}")
    if not math.isclose(
        phi_scale, dot / norm_previous2, rel_tol=2.0e-14, abs_tol=1.0e-15
    ):
        raise AssertionError("state-nine global flux scale is inconsistent")
    expected_phi = math.sqrt(residual2 / norm_current2)
    expected = (expected_rho, expected_leak, expected_phi)
    residual = first["residual"]
    if any(
        not math.isclose(value, reconstructed, rel_tol=8.0e-6, abs_tol=1.0e-14)
        for value, reconstructed in zip(residual, expected)
    ):
        raise AssertionError(
            f"independent state-nine residual reconstruction failed: "
            f"{residual}/{expected}"
        )

    previous_residual = upstream["residual"]
    ratios = tuple(
        math.inf if old == 0.0 else new / old
        for new, old in zip(residual, previous_residual)
    )
    return {
        "residual": residual,
        "previous": previous_residual,
        "ratios": ratios,
        "gate_met": max(residual) <= EPS,
        "state9_sha256": base.sha256(state9_a),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate one strict unrelaxed Level-5 x8 -> x9 continuation."
    )
    parser.add_argument("--probe-deck", type=Path, required=True)
    parser.add_argument("--compare-deck", type=Path, required=True)
    parser.add_argument("--previous-compare-a", type=Path, required=True)
    parser.add_argument("--previous-compare-b", type=Path, required=True)
    parser.add_argument("--previous-state", type=Path, required=True)
    parser.add_argument("--previous-check", type=Path, required=True)
    parser.add_argument("--probe-log", type=Path, required=True)
    parser.add_argument("--state9-pre", type=Path, required=True)
    parser.add_argument("--axial9", type=Path, required=True)
    parser.add_argument("--compare-a", type=Path)
    parser.add_argument("--compare-b", type=Path)
    parser.add_argument("--state9-a", type=Path)
    parser.add_argument("--state9-b", type=Path)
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
    upstream = check_previous(
        args.previous_compare_a,
        args.previous_compare_b,
        args.previous_state,
        args.previous_check,
    )
    probe = check_probe(args.probe_log, args.state9_pre, args.axial9)
    if args.stage == "probe":
        terminal = probe["terminal"]
        planes = probe["planes"]
        print(
            "LEVEL5 STATE9 PROBE PASS: the fixed x8 -> x9 direct map used "
            "rank one without relaxation or empirical controls; exactly three "
            "positive radial fixed-source solves and one positive fresh AX9 "
            "solve passed all strict 5e-7 terminal gates; "
            f"radial balance max={max(item[2] for item in planes):.3e}; "
            f"AX9 outer iterations={terminal.outer_iterations}; no x9 leakage "
            "return was executed in probe mode."
        )
        return

    final_paths = required_paths(
        args, ("compare_a", "compare_b", "state9_a", "state9_b")
    )
    result = check_final(*final_paths, upstream, probe)
    residual = result["residual"]
    previous_residual = result["previous"]
    ratios = result["ratios"]
    print(
        "LEVEL5 STATE9 PASS (LOCAL DYNAMICS ONLY): two independent x9 "
        "comparison outputs agree and completed archives are byte-identical "
        f"(sha256={result['state9_sha256']}); x8 residual="
        f"({previous_residual[0]:.9e},{previous_residual[1]:.9e},"
        f"{previous_residual[2]:.9e}); x9 residual=({residual[0]:.9e},"
        f"{residual[1]:.9e},{residual[2]:.9e}); x9/x8 ratios="
        f"({ratios[0]:.6g},{ratios[1]:.6g},{ratios[2]:.6g}); coupled gate="
        f"{'MET' if result['gate_met'] else 'NOT MET'}. This single x8 -> x9 "
        "continuation does not establish convergence, divergence, contraction, "
        "or a two-cycle."
    )


if __name__ == "__main__":
    main()
