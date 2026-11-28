#!/usr/bin/env python3
"""Audit the predeclared frozen-x9 rank-1/rank-2 online response."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import filecmp
import hashlib
import math
from pathlib import Path
import re

import check_checkpoint_direct_map as base
import check_checkpoint_solver as solver
import check_checkpoint_state8 as state8
import check_checkpoint_state9 as state9


EPS = base.EPS
RANK_LINE_1 = "INTEGER selected_rnk := 1 ;"
RANK_LINE_2 = "INTEGER selected_rnk := 2 ;"
MODE_LINE_0 = "INTEGER compare_mode := 0 ;"
MODE_LINE_1 = "INTEGER compare_mode := 1 ;"
RANKS = (1, 2)
REPLICATES = ("a", "b")
FROZEN_HASHES = {
    "pre-return": "653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9",
    "state8": "269723248e7d87f4134341b499064d5634b86259b0b1d34f60e1d3bda319d14c",
    "axial8": "bc6d0536ba9847b0ebc034df79b6bc9b403d451e573fe28e17d5f155a39e55c4",
    "track": "101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7",
    "macrolib": "97a3923efefd8621cebd23b6f887d797228daa6335d52179b8533f8fa7bd4b24",
    "Dragon": "b383bac0fd95e240258b0d9ea633bdd7e8cc2358e716e45aa358539a616465e3",
    "canonical-system":
        "0dbbc3462f4c0a865f428bf7d0ccfe66cec6b0c6b4d2da9b6088ccc4650995ca",
    "canonical-axial":
        "0819ebacd58358ec3d5cac0724757c683f2fe1cfcd863a2a8d44f2bb0532752f",
    "canonical-state":
        "e0445048375a1474d541718589cdff2aca743c86334698ab8ebead86cb4fdd12",
    "checkpoint-input-manifest":
        "d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be",
    "checkpoint-artifact-manifest":
        "d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf",
    "scalar-input-manifest":
        "387e5d58f0776be2a513b6a97e14740c8faf6848d818aff207cd34fa51453a82",
    "scalar-artifact-manifest":
        "8984fbd196670b20ebb49c4516bff4ed6103cf9eb5b84772e611b020ef445aaa",
    "nested-input-manifest":
        "5b066bfab513f8f4e5c7f19c6f6de8adcd1311c8a0081e9622cc486fb925d362",
    "nested-artifact-manifest":
        "7e9dc126b86dde05e9f6fd10b3aa7ed3a14779ab87dfad590eb252f2b2cf83c0",
}


@dataclass(frozen=True)
class Probe:
    rank: int
    terminal: solver.TerminalAudit
    terminal_keff: float
    k9: float
    gbal: float
    gmax: float
    phi_min: float
    negative_mass: float
    nonpositive: int
    system_sha256: str
    axial_sha256: str


@dataclass(frozen=True)
class Run:
    rank: int
    replicate: str
    probe: Probe
    returned: dict[str, object]
    residual: tuple[float, float, float]
    state_sha256: str


def sha256(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def require_canonical_system_payload(actual: Path, canonical: Path) -> None:
    """Require exact system bytes apart from the sealed object-name header."""

    actual_bytes = actual.read_bytes()
    canonical_bytes = canonical.read_bytes()
    production_name = b"MACROLIB3   "
    diagnostic_name = b"MACROLIB9   "
    if (
        actual_bytes.count(production_name) != 1
        or actual_bytes.count(diagnostic_name) != 0
        or canonical_bytes.count(production_name) != 0
        or canonical_bytes.count(diagnostic_name) != 1
    ):
        raise AssertionError("rank-1 system provenance labels differ")
    normalized = actual_bytes.replace(production_name, diagnostic_name, 1)
    if normalized != canonical_bytes:
        raise AssertionError("rank-1 system numerical payload differs from canonical")


def verify_frozen_paths(args: argparse.Namespace) -> list[Path]:
    """Verify every predeclared scientific input and parent-manifest hash."""

    paths = {
        "Dragon": args.dragon,
        "pre-return": args.pre_return,
        "state8": args.previous_state,
        "axial8": args.axial8,
        "track": args.track,
        "macrolib": args.macrolib,
        "canonical-system": args.canonical_system,
        "canonical-axial": args.canonical_axial,
        "canonical-state": args.canonical_state,
        "checkpoint-input-manifest": args.checkpoint_input_manifest,
        "checkpoint-artifact-manifest": args.checkpoint_artifact_manifest,
        "scalar-input-manifest": args.scalar_input_manifest,
        "scalar-artifact-manifest": args.scalar_artifact_manifest,
        "nested-input-manifest": args.nested_input_manifest,
        "nested-artifact-manifest": args.nested_artifact_manifest,
    }
    for label, path in paths.items():
        require_file(path, f"frozen {label}")
        actual = sha256(path)
        expected = FROZEN_HASHES[label]
        if actual != expected:
            raise AssertionError(
                f"frozen {label} hash differs: {actual} != {expected}"
            )
    return list(paths.values())


def require_file(path: Path, label: str, *, empty_ok: bool = False) -> None:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"{label} is not a regular file: {path}")
    if not empty_ok and path.stat().st_size == 0:
        raise AssertionError(f"{label} is empty: {path}")


def require_text(path: Path, label: str) -> str:
    require_file(path, label)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{label} has noncanonical line endings")
    return raw.decode("ascii", errors="strict")


def executable_source(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines()
        if not line.lstrip().startswith("*")
    )


def protocol_contract(path: Path) -> None:
    text = require_text(path, "rank-response protocol")
    for digest in FROZEN_HASHES.values():
        if text.count(digest) != 1:
            raise AssertionError(f"protocol does not lock hash {digest}")
    for token in (
        "RANK2-NONADMISSIBLE", "RANK2-PARETO-IMPROVES", "RANK2-EQUAL",
        "RANK2-PARETO-WORSE", "RANK2-TRADEOFF", "No weighted scalar",
        "does not authorize rank 3 or x10", "EXPERIMENT-INVALID",
    ):
        if token not in text:
            raise AssertionError(f"protocol lacks locked token {token!r}")


def deck_contract(
    source: Path,
    rank1_probe: Path,
    rank1_return: Path,
    rank2_probe: Path,
    rank2_return: Path,
) -> None:
    base_text = require_text(source, "rank-response source deck")
    texts = {
        "rank1 probe": require_text(rank1_probe, "rank1 probe deck"),
        "rank1 return": require_text(rank1_return, "rank1 return deck"),
        "rank2 probe": require_text(rank2_probe, "rank2 probe deck"),
        "rank2 return": require_text(rank2_return, "rank2 return deck"),
    }
    if base_text.count(RANK_LINE_1) != 1 or RANK_LINE_2 in base_text:
        raise AssertionError("base deck does not contain exactly one rank-1 literal")
    if base_text.count(MODE_LINE_0) != 1 or MODE_LINE_1 in base_text:
        raise AssertionError("base deck does not contain exactly one probe literal")
    expected = {
        "rank1 probe": base_text,
        "rank1 return": base_text.replace(MODE_LINE_0, MODE_LINE_1),
        "rank2 probe": base_text.replace(RANK_LINE_1, RANK_LINE_2),
        "rank2 return": base_text.replace(RANK_LINE_1, RANK_LINE_2).replace(
            MODE_LINE_0, MODE_LINE_1
        ),
    }
    if texts != expected:
        bad = [name for name in texts if texts[name] != expected[name]]
        raise AssertionError(f"derived deck differs beyond locked literals: {bad}")

    executable = executable_source(base_text)
    declarations = (
        "state8_complete.xsm", "state8_axial.xsm", "solver_track.xsm",
        "state9_pre_return.xsm", "basis9_macrolib.xsm",
        "state9_system.xsm", "state9_axial.xsm", "state9_complete.xsm",
    )
    if any(base_text.count(name) != 1 for name in declarations):
        raise AssertionError("rank-response deck XSM declarations differ")
    required = (
        r"SNAP\s*:=\s*RECOVER:\s*S9PRE_ARCH\s*::\s*ITEM\s+1\s*;",
        r"SYSTEM_AX\s*:=\s*ASM:\s*MACROLIB3\s+TRACK_AX\s+SNAP\s*::\s*"
        r"EDIT\s+1\s+SPOD\s+<<selected_rnk>>\s*;",
        r"AX9\s*:=\s*FLU:\s*MACROLIB3\s+TRACK_AX\s+SYSTEM_AX\s*::\s*"
        r"EDIT\s+-3\s+TYPE\s+K\s+B1\s+SIGS\s+EXTE\s+500\s+"
        r"<<solver_eps>>\s+UNKT\s+<<solver_eps>>\s+THER\s+"
        r"<<solver_eps>>\s*;",
        r"AX9\s*:=\s*SPOGBAL:\s*AX9\s+TRACK_AX\s+SYSTEM_AX\s*::\s*;",
        r"SYS9_ARCH\s*:=\s*SYSTEM_AX\s*;",
        r"AX9_ARCH\s*:=\s*AX9\s*;",
        r"SNAP\s*:=\s*SPOLEAK:\s*SNAP\s+AX9_ARCH\s+TRACK_AX\s*::\s*"
        r">>leak9<<\s*;",
        r"SNAP\s*:=\s*SPOCONV:\s*SNAP\s+STATE8_ARCH\s*::\s*;",
        r"STATE9_ARCH\s*:=\s*BACKUP:\s*SNAP\s*::\s*LIST\s+1\s+ITEM\s+1\s*;",
    )
    missing = [pattern for pattern in required if not re.search(
        pattern, executable, re.IGNORECASE | re.DOTALL
    )]
    if missing:
        raise AssertionError(f"rank-response deck lacks locked calls: {missing}")
    if len(re.findall(r"\bSPOD\b", executable, re.IGNORECASE)) != 1:
        raise AssertionError("rank-response deck must contain one SPOD call site")
    forbidden = (
        "SPOLIB", "SPOPROJ", "SPOPHYS", "SPOFSRC", "SPOFCHK",
        "SPOTREFRESH", "NFIX", "ALPHA", "OMEGA", "RELAX", "DAMP",
        "EMPIR", "CALIBRAT", "CUTOFF", "SPOD 0", "SPOD 3", "X10",
    )
    hits = [token for token in forbidden if re.search(
        rf"\b{re.escape(token)}\w*\b", executable, re.IGNORECASE
    )]
    if hits:
        raise AssertionError(f"rank-response deck contains forbidden control: {hits}")


def map_return_log(path: Path) -> state9.TextPath:
    text = require_text(path, f"return log {path}")
    replacements = {
        "LEVEL5-RANK-RESPONSE-RETURN-BEGIN": "LEVEL5-STATE9-COMPARE-BEGIN",
        "LEVEL5-RANK-RESPONSE-RESULT": "LEVEL5-STATE9-RESULT",
        "LEVEL5-RANK-RESPONSE-RETURN-COMPLETE":
            "LEVEL5-STATE9-COMPARE-COMPLETE",
        "LEVEL5-RANK-RESPONSE-SELECTED-RANK":
            "LEVEL5-STATE9-SELECTED-RANK",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return state9.TextPath(text, path.name)


def parse_probe(path: Path, expected_rank: int, system: Path, axial: Path) -> Probe:
    text = require_text(path, f"rank-{expected_rank} probe log")
    base.normal_log(text, f"rank-{expected_rank} probe")
    if "CONVERGENCE NOT REACHED" in text or "FLU2DR-DIAG" in text:
        raise AssertionError(f"rank-{expected_rank} probe has a failed solver exit")
    modules = base.module_census(text)
    for module, expected in (
        ("RECOVER", 1), ("ASM", 1), ("FLU", 1), ("SPOGBAL", 1),
    ):
        if modules.count(module) != expected:
            raise AssertionError(
                f"rank-{expected_rank} {module} census={modules.count(module)}"
            )
    for forbidden in (
        "SPOLIB", "SPOPROJ", "SPOLEAK", "SPOCONV", "SPOFSRC",
        "SPOFCHK", "SPOPHYS",
    ):
        if modules.count(forbidden):
            raise AssertionError(f"rank-{expected_rank} probe ran {forbidden}")
    core = [
        name for name, _ in base.module_trace(text)
        if name in ("RECOVER", "ASM", "FLU", "SPOGBAL")
    ]
    if core != ["RECOVER", "ASM", "FLU", "SPOGBAL"]:
        raise AssertionError(f"rank-{expected_rank} probe order differs: {core}")

    records = solver.runtime_records(text)
    solver.parse_control(
        records, "LEVEL5-RANK-RESPONSE-SOLVER-EPS-OUT/UNK/THER", EPS
    )
    selected, _ = base.one_echo(
        records, "LEVEL5-RANK-RESPONSE-SELECTED-RANK", 1
    )
    if selected != (float(expected_rank),):
        raise AssertionError(f"probe selected rank differs: {selected}")
    begin = solver.one_record(records, "LEVEL5-RANK-RESPONSE-PROBE-BEGIN")[1]
    axial_begin = solver.one_record(
        records, "LEVEL5-RANK-RESPONSE-AXIAL-BEGIN"
    )[1]
    axial_flu_end = solver.one_record(
        records, "LEVEL5-RANK-RESPONSE-AXIAL-FLU-END"
    )[1]
    axial_values, axial_end = base.one_echo(
        records, "LEVEL5-RANK-RESPONSE-AXIAL-END", 7
    )
    complete = solver.one_record(
        records, "LEVEL5-RANK-RESPONSE-PROBE-COMPLETE"
    )[1]
    if not begin < axial_begin < axial_flu_end < axial_end < complete:
        raise AssertionError(f"rank-{expected_rank} probe marker order differs")

    scope = text[axial_begin:axial_flu_end]
    scope = scope.replace(
        "AX9 := FLU: MACROLIB3 TRACK_AX SYSTEM_AX ::",
        "AX8 := FLU: MACROLIB3 TRACK_AX SYSTEM_AX ::",
    )
    terminal, terminal_keff = state8.parse_axial_terminal(scope)
    if terminal.outer_iterations >= 500 or terminal.inner_iterations >= 740:
        raise AssertionError(
            f"rank-{expected_rank} axial solve reached a fixed iteration cap"
        )
    base.require_printed_strict_terminals(
        text, 1, f"rank-{expected_rank} axial probe"
    )
    modal = [
        tuple(int(value) for value in match)
        for match in re.findall(
            r"SPOASM: modal ranks across\s+370 groups: min=\s*(\d+), "
            r"max=\s*(\d+) \(snapshot count=\s*(\d+)\)",
            text,
        )
    ]
    if modal != [(expected_rank, expected_rank, 3)]:
        raise AssertionError(f"rank-{expected_rank} actual modal ranks differ: {modal}")

    rank_value, k9, gbal, gmax, phi_min, negative_mass, nonpositive = axial_values
    values = (k9, gbal, gmax, phi_min, negative_mass, nonpositive)
    if (
        rank_value != float(expected_rank)
        or any(not math.isfinite(value) for value in values)
        or k9 <= 0.0
        or gbal < 0.0
        or gmax < 0.0
        or phi_min <= 0.0
        or negative_mass != 0.0
        or nonpositive != 0.0
        or k9 != base.echo_real(terminal_keff)
    ):
        raise AssertionError(f"rank-{expected_rank} axial safety gate differs: {values}")
    require_file(system, f"rank-{expected_rank} SPOD system")
    require_file(axial, f"rank-{expected_rank} AX9")
    return Probe(
        rank=expected_rank,
        terminal=terminal,
        terminal_keff=terminal_keff,
        k9=k9,
        gbal=gbal,
        gmax=gmax,
        phi_min=phi_min,
        negative_mass=negative_mass,
        nonpositive=int(nonpositive),
        system_sha256=sha256(system),
        axial_sha256=sha256(axial),
    )


def parse_selected_return(path: Path, expected_rank: int) -> dict[str, object]:
    original = require_text(path, f"rank-{expected_rank} return log")
    records = solver.runtime_records(original)
    selected, _ = base.one_echo(
        records, "LEVEL5-RANK-RESPONSE-SELECTED-RANK", 1
    )
    if selected != (float(expected_rank),):
        raise AssertionError(f"return selected rank differs: {selected}")
    return state9.parse_compare(map_return_log(path))


def branch_paths(root: Path, *, include_return: bool) -> dict[str, Path]:
    if root.is_symlink() or not root.is_dir():
        raise AssertionError(f"branch is not a regular directory: {root}")
    result = {
        "probe_log": root / "probe.log",
        "probe_err": root / "probe.err",
        "probe_status": root / "probe.status",
        "system": root / "state9_system.xsm",
        "axial": root / "state9_axial.xsm",
    }
    if include_return:
        result.update({
            "return_log": root / "return.log",
            "return_err": root / "return.err",
            "return_status": root / "return.status",
            "state": root / "state9_complete.xsm",
        })
    for key, path in result.items():
        require_file(path, f"{root.name}/{key}", empty_ok=key.endswith("err"))
    error_paths = [path for key, path in result.items() if key.endswith("err")]
    if any(path.stat().st_size for path in error_paths):
        raise AssertionError(f"branch {root.name} wrote to stderr")
    return result


def require_zero_status(path: Path, label: str) -> None:
    raw = path.read_bytes()
    if not re.fullmatch(rb"(?:0|[1-9][0-9]*)\n", raw):
        raise AssertionError(f"{label} is not a canonical process status")
    status = int(raw)
    if status != 0:
        raise AssertionError(f"{label} process exited with status {status}")


def classify(control: tuple[float, ...], treatment: tuple[float, ...]) -> str:
    if len(control) != 3 or len(treatment) != 3:
        raise AssertionError("classification requires three residual components")
    if any(not math.isfinite(value) or value < 0.0 for value in (*control, *treatment)):
        raise AssertionError("classification residual is invalid")
    if treatment == control:
        return "RANK2-EQUAL"
    if all(new <= old for old, new in zip(control, treatment)):
        return "RANK2-PARETO-IMPROVES"
    if all(new >= old for old, new in zip(control, treatment)):
        return "RANK2-PARETO-WORSE"
    return "RANK2-TRADEOFF"


def write_tables(output: Path, runs: list[Run], classification: str) -> None:
    output.mkdir()
    response_header = (
        "rank", "replicate", "system_sha256", "axial_sha256", "state_sha256",
        "outer_iterations", "inner_iterations", "terminal_eigenvalue",
        "terminal_outer_flux", "terminal_inner_flux", "k9", "gbal", "gmax",
        "phi_min", "negative_mass", "nonpositive", "direct_leakage",
        "r_rho", "r_leak", "r_phi", "r_max", "coupled_gate",
    )
    with (output / "response.tsv").open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(response_header)
        for run in runs:
            terminal = run.probe.terminal
            direct_leakage = float(run.returned["result"][2])
            residual = run.residual
            writer.writerow((
                run.rank, run.replicate, run.probe.system_sha256,
                run.probe.axial_sha256, run.state_sha256,
                terminal.outer_iterations, terminal.inner_iterations,
                f"{terminal.eigenvalue_residual:.17e}",
                f"{terminal.outer_flux_residual:.17e}",
                f"{terminal.inner_flux_residual:.17e}",
                f"{run.probe.k9:.17e}", f"{run.probe.gbal:.17e}",
                f"{run.probe.gmax:.17e}", f"{run.probe.phi_min:.17e}",
                f"{run.probe.negative_mass:.17e}", run.probe.nonpositive,
                f"{direct_leakage:.17e}",
                *(f"{value:.17e}" for value in residual),
                f"{max(residual):.17e}", int(max(residual) <= EPS),
            ))

    control = next(run.residual for run in runs if run.rank == 1)
    treatment = next(run.residual for run in runs if run.rank == 2)
    deltas = tuple(new - old for old, new in zip(control, treatment))
    ratios = tuple(
        math.inf if old == 0.0 else new / old
        for old, new in zip(control, treatment)
    )
    comparison_header = (
        "classification", "rank1_coupled_gate", "rank2_coupled_gate",
        "rank1_r_rho", "rank2_r_rho", "delta_r_rho", "ratio_r_rho",
        "rank1_r_leak", "rank2_r_leak", "delta_r_leak", "ratio_r_leak",
        "rank1_r_phi", "rank2_r_phi", "delta_r_phi", "ratio_r_phi",
        "rank1_r_max", "rank2_r_max", "delta_r_max", "ratio_r_max",
    )
    row: list[object] = [
        classification, int(max(control) <= EPS), int(max(treatment) <= EPS),
    ]
    for old, new, delta, ratio in zip(control, treatment, deltas, ratios):
        row.extend(f"{value:.17e}" for value in (old, new, delta, ratio))
    old_max, new_max = max(control), max(treatment)
    max_ratio = math.inf if old_max == 0.0 else new_max / old_max
    row.extend(f"{value:.17e}" for value in (
        old_max, new_max, new_max - old_max, max_ratio
    ))
    with (output / "comparison.tsv").open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(comparison_header)
        writer.writerow(row)


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit the frozen x9 rank-1/rank-2 local online response."
    )
    parser.add_argument(
        "--stage",
        choices=(
            "preflight", "rank1-probe", "rank1-final", "rank2-probe",
            "rank2-final", "final"
        ),
        required=True,
    )
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--source-deck", type=Path, required=True)
    parser.add_argument("--rank1-probe-deck", type=Path, required=True)
    parser.add_argument("--rank1-return-deck", type=Path, required=True)
    parser.add_argument("--rank2-probe-deck", type=Path, required=True)
    parser.add_argument("--rank2-return-deck", type=Path, required=True)
    parser.add_argument("--previous-compare-a", type=Path, required=True)
    parser.add_argument("--previous-compare-b", type=Path, required=True)
    parser.add_argument("--previous-state", type=Path, required=True)
    parser.add_argument("--previous-check", type=Path, required=True)
    parser.add_argument("--dragon", type=Path, required=True)
    parser.add_argument("--pre-return", type=Path, required=True)
    parser.add_argument("--axial8", type=Path, required=True)
    parser.add_argument("--track", type=Path, required=True)
    parser.add_argument("--macrolib", type=Path, required=True)
    parser.add_argument("--canonical-system", type=Path, required=True)
    parser.add_argument("--canonical-axial", type=Path, required=True)
    parser.add_argument("--canonical-state", type=Path, required=True)
    parser.add_argument("--checkpoint-input-manifest", type=Path, required=True)
    parser.add_argument("--checkpoint-artifact-manifest", type=Path, required=True)
    parser.add_argument("--scalar-input-manifest", type=Path, required=True)
    parser.add_argument("--scalar-artifact-manifest", type=Path, required=True)
    parser.add_argument("--nested-input-manifest", type=Path, required=True)
    parser.add_argument("--nested-artifact-manifest", type=Path, required=True)
    for rank in RANKS:
        for replicate in REPLICATES:
            parser.add_argument(
                f"--rank{rank}-{replicate}", type=Path
            )
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def require_argument(args: argparse.Namespace, name: str) -> Path:
    value = getattr(args, name)
    if value is None:
        raise AssertionError(f"stage {args.stage} requires --{name.replace('_', '-')}")
    return value


def verify_unchanged(before: dict[Path, str]) -> None:
    after = {path: sha256(path) for path in before}
    if before != after:
        changed = [str(path) for path in before if before[path] != after[path]]
        raise AssertionError(f"checker changed protected evidence: {changed}")


def seal_rank2_nonadmissible(
    args: argparse.Namespace,
    error: AssertionError,
    before: dict[Path, str] | None = None,
) -> None:
    """Publish the predeclared treatment-only failure without tuning the run."""

    if before is not None:
        verify_unchanged(before)
    output = require_argument(args, "output")
    if output.exists():
        raise AssertionError(f"nonadmissible output already exists: {output}")
    output.mkdir()
    (output / "classification.txt").write_text(
        "RANK2-NONADMISSIBLE\n", encoding="ascii"
    )
    reason = (str(error) + "\n").encode("ascii", errors="backslashreplace")
    (output / "failure.txt").write_bytes(reason)
    print(
        "RANK2-NONADMISSIBLE: the frozen treatment failed a predeclared "
        f"admissibility/reproducibility gate: {error}"
    )
    raise SystemExit(3)


def main() -> None:
    args = arguments()
    protocol_contract(args.protocol)
    deck_contract(
        args.source_deck, args.rank1_probe_deck, args.rank1_return_deck,
        args.rank2_probe_deck, args.rank2_return_deck,
    )
    upstream = state9.check_previous(
        args.previous_compare_a, args.previous_compare_b,
        args.previous_state, args.previous_check,
    )
    frozen_paths = verify_frozen_paths(args)

    protected = [
        args.protocol, args.source_deck, args.rank1_probe_deck,
        args.rank1_return_deck, args.rank2_probe_deck, args.rank2_return_deck,
        args.previous_compare_a, args.previous_compare_b, args.previous_state,
        args.previous_check, args.canonical_system, args.canonical_axial,
        args.canonical_state,
    ]
    protected.extend(frozen_paths)
    common_before = {path: sha256(path) for path in protected}

    if args.stage == "preflight":
        verify_unchanged(common_before)
        print(
            "RANK2 ONLINE RESPONSE PREFLIGHT PASS: protocol, four exact "
            "derived decks, all frozen scientific inputs, three canonical "
            "objects, and six parent-manifest hashes are locked; no Dragon "
            "execution was inspected"
        )
        return

    if args.stage in ("rank1-probe", "rank1-final"):
        selected_ranks = (1,)
    elif args.stage in ("rank2-probe", "rank2-final"):
        selected_ranks = (2,)
    else:
        selected_ranks = RANKS
    include_return = args.stage in ("rank1-final", "rank2-final", "final")

    branches: dict[tuple[int, str], dict[str, Path]] = {}
    seen_roots: set[Path] = set()
    for rank in selected_ranks:
        for replicate in REPLICATES:
            root = require_argument(args, f"rank{rank}_{replicate}")
            resolved = root.resolve()
            if resolved in seen_roots:
                raise AssertionError("rank-response branches are not independent")
            seen_roots.add(resolved)
            try:
                branch = branch_paths(root, include_return=include_return)
            except AssertionError as error:
                if args.stage in ("rank2-probe", "rank2-final"):
                    seal_rank2_nonadmissible(args, error, common_before)
                raise
            branches[(rank, replicate)] = branch
            protected.extend(branch.values())
    before = {path: sha256(path) for path in protected}

    probes: dict[tuple[int, str], Probe] = {}
    for rank in selected_ranks:
        try:
            for replicate in REPLICATES:
                branch = branches[(rank, replicate)]
                require_zero_status(
                    branch["probe_status"],
                    f"rank-{rank} probe {replicate}",
                )
                probes[(rank, replicate)] = parse_probe(
                    branch["probe_log"], rank, branch["system"], branch["axial"]
                )
            if probes[(rank, "a")] != probes[(rank, "b")]:
                raise AssertionError(f"rank-{rank} probe A/B audited records differ")
            for name in ("system", "axial"):
                if not filecmp.cmp(
                    branches[(rank, "a")][name], branches[(rank, "b")][name],
                    shallow=False,
                ):
                    raise AssertionError(f"rank-{rank} {name} A/B bytes differ")
        except AssertionError as error:
            if args.stage in ("rank2-probe", "rank2-final"):
                seal_rank2_nonadmissible(args, error, before)
            raise

    if 1 in selected_ranks:
        control = branches[(1, "a")]
        require_canonical_system_payload(
            control["system"], args.canonical_system
        )
        if not filecmp.cmp(
            control["axial"], args.canonical_axial, shallow=False
        ):
            raise AssertionError(
                "rank-1 AX9 does not reproduce sealed canonical bytes"
            )

    if not include_return:
        verify_unchanged(before)
        rank = selected_ranks[0]
        terminal = probes[(rank, "a")].terminal
        label = "CONTROL" if rank == 1 else "TREATMENT"
        print(
            f"RANK{rank} ONLINE RESPONSE {label} PROBE PASS: full A/B exact; "
            f"actual group rank={rank}; axial outer iterations="
            f"{terminal.outer_iterations}; all strict solver and positivity "
            "gates passed; no direct return was executed"
        )
        return

    returned: dict[tuple[int, str], dict[str, object]] = {}
    for rank in selected_ranks:
        try:
            for replicate in REPLICATES:
                branch = branches[(rank, replicate)]
                require_zero_status(
                    branch["return_status"],
                    f"rank-{rank} return {replicate}",
                )
                returned[(rank, replicate)] = parse_selected_return(
                    branch["return_log"], rank
                )
            if returned[(rank, "a")] != returned[(rank, "b")]:
                raise AssertionError(f"rank-{rank} return A/B audited records differ")
            if not filecmp.cmp(
                branches[(rank, "a")]["state"],
                branches[(rank, "b")]["state"],
                shallow=False,
            ):
                raise AssertionError(f"rank-{rank} state A/B bytes differ")
        except AssertionError as error:
            if args.stage == "rank2-final":
                seal_rank2_nonadmissible(args, error, before)
            raise

    runs: list[Run] = []
    results_by_rank: dict[int, dict[str, object]] = {}
    for rank in selected_ranks:
        try:
            mapped_a = map_return_log(branches[(rank, "a")]["return_log"])
            mapped_b = map_return_log(branches[(rank, "b")]["return_log"])
            result = state9.check_final(
                mapped_a, mapped_b,
                branches[(rank, "a")]["state"],
                branches[(rank, "b")]["state"],
                upstream, {"terminal_keff": probes[(rank, "a")].terminal_keff},
            )
        except AssertionError as error:
            if args.stage == "rank2-final":
                seal_rank2_nonadmissible(args, error, before)
            raise
        results_by_rank[rank] = result
        for replicate in REPLICATES:
            runs.append(Run(
                rank=rank,
                replicate=replicate,
                probe=probes[(rank, replicate)],
                returned=returned[(rank, replicate)],
                residual=tuple(float(value) for value in result["residual"]),
                state_sha256=sha256(branches[(rank, replicate)]["state"]),
            ))

    if 1 in selected_ranks:
        control = branches[(1, "a")]
        if not filecmp.cmp(
            control["state"], args.canonical_state, shallow=False
        ):
            raise AssertionError(
                "rank-1 x9 does not reproduce sealed canonical bytes"
            )

    if args.stage == "rank1-final":
        verify_unchanged(before)
        residual = tuple(
            float(value) for value in results_by_rank[1]["residual"]
        )
        print(
            "RANK1 ONLINE RESPONSE CONTROL FINAL PASS: full A/B exact; "
            "canonical system payload, AX9, and completed x9 reproduced; "
            f"residual=({residual[0]:.9e},{residual[1]:.9e},"
            f"{residual[2]:.9e}); rank-2 is now authorized"
        )
        return

    if args.stage == "rank2-final":
        verify_unchanged(before)
        residual = tuple(
            float(value) for value in results_by_rank[2]["residual"]
        )
        print(
            "RANK2 ONLINE RESPONSE TREATMENT FINAL PASS: full A/B exact; "
            "one no-solve direct return per replicate passed all finite "
            f"primitive gates; residual=({residual[0]:.9e},"
            f"{residual[1]:.9e},{residual[2]:.9e}); final comparison is "
            "authorized"
        )
        return

    classification = classify(
        tuple(float(value) for value in results_by_rank[1]["residual"]),
        tuple(float(value) for value in results_by_rank[2]["residual"]),
    )
    output = require_argument(args, "output")
    write_tables(output, runs, classification)
    verify_unchanged(before)
    print(
        "RANK2 ONLINE RESPONSE CHECK PASS: frozen x9 pre-return; "
        "rank1/rank2 full A/B exact; canonical rank1 payload/AX/state exact; "
        f"classification={classification}; no radial solve, relaxation, or x10"
    )


if __name__ == "__main__":
    main()
