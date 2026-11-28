#!/usr/bin/env python3
"""Independently audit the frozen four-arm rank source/RHS comparison."""

from __future__ import annotations

import argparse
import ast
import csv
from dataclasses import dataclass
import math
from pathlib import Path
import re
import struct
import tempfile
import tokenize
from io import StringIO

import check_raw_xsm_rhs as single


BRANCHES = ("rank1_a", "rank1_b", "rank2_a", "rank2_b")
INPUT_NAMES = (
    "state7_axial.xsm",
    "initial_axial_track.xsm",
    "state8_pre_return.xsm",
    "state8_axial.xsm",
    "state9_pre_return.xsm",
)
OUTPUT_FILES = (
    "arm_scale.tsv", "summary.tsv", "plane.tsv", "group.tsv",
    "plane_group.tsv",
)
BALANCE_TERMS = ("collision", "self", "fission", "scatter_used", "axial")
PUBLIC_TERMS = (*BALANCE_TERMS, "radial")
VALUE_FIELDS = (
    "count", "projection_rank1", "projection_rank2",
    "x8_delta_integral", "x8_delta_norm2",
    "x9_delta_integral", "x9_delta_norm2",
)
ARM_HEADER = (
    "rank", "dot", "norm_current2", "norm_previous2", "scale",
    "residual2", "rphi",
)
LONG_HEADERS = {
    "summary.tsv": ("term", *VALUE_FIELDS),
    "plane.tsv": ("plane", "term", *VALUE_FIELDS),
    "group.tsv": ("group", "term", *VALUE_FIELDS),
    "plane_group.tsv": ("plane", "group", "term", *VALUE_FIELDS),
}
TRAJECTORY_FLOAT_FIELDS = (
    "k_current", "k_previous", "leak_delta", "leak_scale_current",
    "leak_scale_previous", "leak_scale", "dot_cp", "norm_current2",
    "norm_previous2", "scale_current", "residual2", "stored_r_rho",
    "rebuilt_r_rho", "stored_r_leak", "rebuilt_r_leak",
    "stored_r_phi", "rebuilt_r_phi",
)
TRAJECTORY_HEADER = (
    "state_from", "state_to", "active_cells",
    *(field for name in TRAJECTORY_FLOAT_FIELDS
      for field in (f"{name}_decimal", f"{name}_hex")),
)
HEX64 = re.compile(r"[0-9A-F]{16}\Z")


@dataclass(frozen=True)
class ShapeEvidence:
    dot: float
    norm_current2: float
    norm_previous2: float
    scale: float
    residual2: float
    rphi: float


@dataclass(frozen=True)
class BranchEvidence:
    rows: list[dict[str, int | float]]
    summary: single.Summary
    shape: ShapeEvidence
    generated: dict[str, bytes]


def bits(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def require_same_bits(actual: float, expected: float, label: str) -> None:
    if bits(actual) != bits(expected):
        raise AssertionError(
            f"{label}: binary64 differs: {actual:.17e} != {expected:.17e}"
        )


def add5(values: dict[str, float]) -> float:
    """The frozen C -> S -> F -> G -> A binary64 addition order."""
    return ((((values["collision"] + values["self"])
              + values["fission"]) + values["scatter_used"])
            + values["axial"])


def byte_identical(left: Path, right: Path, label: str) -> None:
    single.require_regular(left, f"{label} left")
    single.require_regular(right, f"{label} right")
    if left.stat().st_size != right.stat().st_size:
        raise AssertionError(f"{label}: byte lengths differ")
    with left.open("rb") as a, right.open("rb") as b:
        while True:
            aa = a.read(1024 * 1024)
            bb = b.read(1024 * 1024)
            if aa != bb:
                raise AssertionError(f"{label}: bytes differ")
            if not aa:
                return


def _python_without_comments(source: str) -> str:
    tokens = tokenize.generate_tokens(StringIO(source).readline)
    kept = [token for token in tokens if token.type != tokenize.COMMENT]
    return tokenize.untokenize(kept)


def comparison_reducer_source_contract(path: Path) -> None:
    single.require_regular(path, "comparison reducer")
    source = path.read_text(encoding="utf-8", errors="strict")
    tree = ast.parse(source, filename=str(path))
    forbidden_modules = {"subprocess", "requests", "urllib", "socket", "http"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = {item.name.split(".", 1)[0] for item in node.names}
            if names & forbidden_modules:
                raise AssertionError("comparison reducer has an external dependency")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".", 1)[0]
            if root in forbidden_modules:
                raise AssertionError("comparison reducer has an external dependency")
    executable = _python_without_comments(source)
    forbidden = re.compile(
        r"\b(?:alpha|omega|damp\w*|relax\w*|empir\w*|fitt?\w*|"
        r"calibrat\w*|tolerance|cutoff|ratio\w*|shares?|caus\w*|"
        r"amplif\w*|x10|dragon|transport[_ -]?solve)\b", re.IGNORECASE,
    )
    if forbidden.search(executable):
        raise AssertionError(
            "comparison reducer contains a forbidden empirical, ratio, causal, "
            "amplification, x10, or solver token"
        )
    identifier_forbidden = re.compile(
        r"(?:alpha|omega|damp\w*|relax\w*|empir\w*|fitt?\w*|"
        r"calibrat\w*|tolerance|cutoff|ratio\w*|shares?|caus\w*|"
        r"amplif\w*|x10)\Z",
        re.IGNORECASE,
    )
    identifiers: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            identifiers.append(node.id)
        elif isinstance(node, ast.arg):
            identifiers.append(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            identifiers.append(node.name)
        elif isinstance(node, ast.Attribute):
            identifiers.append(node.attr)
    if any(
        identifier_forbidden.fullmatch(part)
        for identifier in identifiers
        for part in identifier.split("_")
        if part
    ):
        raise AssertionError("comparison reducer has a forbidden identifier")
    literals = {
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and node.value.endswith(".tsv")
    }
    allowed = set(OUTPUT_FILES) | set(single.TABLE_NAMES)
    if not set(OUTPUT_FILES).issubset(literals) or literals - allowed:
        raise AssertionError("comparison reducer TSV census is not locked")
    if "BALANCE_TERMS" not in source or "radial" not in source:
        raise AssertionError("comparison reducer lacks the five-term schema")


def _trajectory_number(decimal: str, hexadecimal: str, label: str) -> float:
    value = single.as_float(decimal)
    if not HEX64.fullmatch(hexadecimal):
        raise AssertionError(f"{label}: invalid binary64 hexadecimal field")
    if bits(value) != int(hexadecimal, 16):
        raise AssertionError(f"{label}: decimal/hex binary64 pair differs")
    return value


def parse_trajectory_x9(path: Path, label: str) -> ShapeEvidence:
    single.require_regular(path, f"{label} raw trajectory table")
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{label}: noncanonical trajectory line endings")
    records = list(csv.reader(
        raw.decode("ascii", errors="strict").splitlines(),
        delimiter="\t", strict=True,
    ))
    if not records or tuple(records[0]) != TRAJECTORY_HEADER:
        raise AssertionError(f"{label}: trajectory header differs")
    if len(records) != 10:
        raise AssertionError(f"{label}: expected nine trajectory pairs")
    selected: dict[str, float] | None = None
    for index, fields in enumerate(records[1:]):
        if len(fields) != len(TRAJECTORY_HEADER):
            raise AssertionError(f"{label}: trajectory row field count differs")
        try:
            state_from, state_to, active = map(int, fields[:3])
        except ValueError as exc:
            raise AssertionError(f"{label}: invalid trajectory integer") from exc
        if (state_from, state_to, active) != (index, index + 1, 24):
            raise AssertionError(f"{label}: noncanonical trajectory pair {index}")
        parsed: dict[str, float] = {}
        cursor = 3
        for name in TRAJECTORY_FLOAT_FIELDS:
            parsed[name] = _trajectory_number(
                fields[cursor], fields[cursor + 1], f"{label} x{index + 1} {name}"
            )
            cursor += 2
        if index == 8:
            selected = parsed
    if selected is None:
        raise AssertionError(f"{label}: x8-to-x9 trajectory pair is absent")
    for name in ("dot_cp", "norm_current2", "norm_previous2", "scale_current"):
        if selected[name] <= 0.0:
            raise AssertionError(f"{label}: nonpositive x9 {name}")
    if selected["residual2"] < 0.0 or selected["stored_r_phi"] < 0.0:
        raise AssertionError(f"{label}: negative x9 residual")
    require_same_bits(
        selected["dot_cp"] / selected["norm_previous2"],
        selected["scale_current"], f"{label} x9 scale",
    )
    rebuilt = math.sqrt(selected["residual2"] / selected["norm_current2"])
    require_same_bits(rebuilt, selected["stored_r_phi"], f"{label} x9 Rphi")
    require_same_bits(
        selected["stored_r_phi"], selected["rebuilt_r_phi"],
        f"{label} stored/rebuilt x9 Rphi",
    )
    return ShapeEvidence(
        selected["dot_cp"], selected["norm_current2"],
        selected["norm_previous2"], selected["scale_current"],
        selected["residual2"], selected["stored_r_phi"],
    )


def compute_shape(rows: list[dict[str, int | float]]) -> ShapeEvidence:
    dot = norm_current2 = norm_previous2 = 0.0
    for row in rows:
        volume = single.row_float(row, "volume")
        current = single.row_float(row, "phi9")
        previous = single.row_float(row, "phi8")
        dot = dot + (volume * current) * previous
        norm_current2 = norm_current2 + volume * current * current
        norm_previous2 = norm_previous2 + volume * previous * previous
    if min(dot, norm_current2, norm_previous2) <= 0.0:
        raise AssertionError("nonpositive shape primitive")
    scale = dot / norm_previous2
    residual2 = 0.0
    for row in rows:
        residual = (
            single.row_float(row, "phi9")
            - scale * single.row_float(row, "phi8")
        )
        residual2 = residual2 + single.row_float(row, "volume") * residual * residual
    if residual2 < 0.0:
        raise AssertionError("negative shape residual")
    rphi = math.sqrt(residual2 / norm_current2)
    return ShapeEvidence(dot, norm_current2, norm_previous2, scale, residual2, rphi)


def bridge_shape(actual: ShapeEvidence, trajectory: ShapeEvidence, label: str) -> None:
    values = tuple(getattr(trajectory, name) for name in ShapeEvidence.__dataclass_fields__)
    if not all(math.isfinite(value) for value in values):
        raise AssertionError(f"{label}: nonfinite trajectory shape evidence")
    if (
        trajectory.dot <= 0.0
        or trajectory.norm_current2 <= 0.0
        or trajectory.norm_previous2 <= 0.0
        or trajectory.scale <= 0.0
        or trajectory.residual2 < 0.0
        or trajectory.rphi < 0.0
    ):
        raise AssertionError(f"{label}: trajectory shape evidence is outside domain")
    require_same_bits(
        trajectory.dot / trajectory.norm_previous2,
        trajectory.scale,
        f"{label} trajectory scale identity",
    )
    require_same_bits(
        math.sqrt(trajectory.residual2 / trajectory.norm_current2),
        trajectory.rphi,
        f"{label} trajectory Rphi identity",
    )
    # The raw trajectory is authoritative for RES2/Rphi because its accepted
    # accumulation path is not replaced by this diagnostic.  The frozen cell
    # table must independently reproduce DOT/NC2/NP2/SCALE bit for bit.
    for name in ("dot", "norm_current2", "norm_previous2", "scale"):
        require_same_bits(
            getattr(actual, name), getattr(trajectory, name), f"{label} {name} bridge"
        )


def _parse_reducer_log(path: Path, shape: ShapeEvidence, label: str) -> None:
    single.require_regular(path, f"{label} reducer log")
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{label}: noncanonical reducer log")
    match = re.fullmatch(
        rb"RAWRHS REDUCE COMPLETE rows=8880 plane_group=1110 plane=3 "
        rb"group=370 c89=([^\s]+)\n", raw,
    )
    if match is None:
        raise AssertionError(f"{label}: reducer completion record differs")
    scale = single.as_float(match.group(1).decode("ascii"))
    require_same_bits(scale, shape.scale, f"{label} reducer c89")


def validate_branch(path: Path, reader_log: Path, reducer_log: Path,
                    label: str) -> BranchEvidence:
    single.validate_reader_dir(path, label, allow_aggregates=True)
    single.require_regular(reader_log, f"{label} reader log")
    text = reader_log.read_text(encoding="utf-8", errors="strict")
    summary = single.parse_summary(text, label)
    rows = single.read_tsv(path / "cells.tsv", single.CELL_HEADER)
    single.validate_cells(rows, summary)
    single.validate_anchors(rows, summary)
    shape = compute_shape(rows)
    old_scale, old_dot, old_norm, old_residual = single.compute_scale(rows)
    for actual, expected, name in (
        (shape.scale, old_scale, "scale"), (shape.dot, old_dot, "dot"),
        (shape.norm_previous2, old_norm, "norm_previous2"),
        (shape.residual2, old_residual, "residual2"),
    ):
        require_same_bits(actual, expected, f"{label} single-arm {name}")
    generated = single.aggregate_bytes(single.derive_cells(rows, shape.scale))
    single.check_aggregates(path, generated)
    _parse_reducer_log(reducer_log, shape, label)
    return BranchEvidence(rows, summary, shape, generated)


def _state(row: dict[str, int | float], step: int) -> dict[str, float]:
    source = single.component_state(row, step)
    result = {name: source[name] for name in BALANCE_TERMS}
    result["radial"] = add5(result)
    return result


def _geometry_equal(rank1: list[dict[str, int | float]],
                    rank2: list[dict[str, int | float]]) -> None:
    if len(rank1) != len(rank2):
        raise AssertionError("cross-rank cell counts differ")
    for line, (left, right) in enumerate(zip(rank1, rank2), 2):
        left_key = tuple(int(left[name]) for name in ("plane", "group", "region"))
        right_key = tuple(int(right[name]) for name in ("plane", "group", "region"))
        if left_key != right_key:
            raise AssertionError(f"cross-rank coordinate differs at line {line}")
        if int(left["material"]) != int(right["material"]):
            raise AssertionError(f"cross-rank material differs at line {line}")
        if bits(single.row_float(left, "volume")) != bits(single.row_float(right, "volume")):
            raise AssertionError(f"cross-rank volume differs at line {line}")


def _bucket() -> dict[str, object]:
    return {
        "count": 0,
        "terms": {
            term: {field: 0.0 for field in VALUE_FIELDS if field != "count"}
            for term in PUBLIC_TERMS
        },
    }


def _format_table(header: tuple[str, ...], rows: list[dict[str, str | int | float]]) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields: list[str] = []
        for name in header:
            value = row[name]
            if isinstance(value, float):
                if not math.isfinite(value):
                    raise AssertionError(f"nonfinite public field {name}")
                fields.append(f"{value:.17e}")
            else:
                fields.append(str(value))
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def reconstruct_publication(
    rank1_rows: list[dict[str, int | float]],
    rank2_rows: list[dict[str, int | float]],
    rank1_trajectory: ShapeEvidence,
    rank2_trajectory: ShapeEvidence,
) -> dict[str, bytes]:
    _geometry_equal(rank1_rows, rank2_rows)
    shape1 = compute_shape(rank1_rows)
    shape2 = compute_shape(rank2_rows)
    bridge_shape(shape1, rank1_trajectory, "rank1")
    bridge_shape(shape2, rank2_trajectory, "rank2")

    specs = {
        "summary.tsv": (), "plane.tsv": ("plane",),
        "group.tsv": ("group",), "plane_group.tsv": ("plane", "group"),
    }
    stores: dict[str, dict[tuple[int, ...], dict[str, object]]] = {
        name: {} for name in specs
    }
    for left, right in zip(rank1_rows, rank2_rows):
        states1 = {step: _state(left, step) for step in (8, 9)}
        states2 = {step: _state(right, step) for step in (8, 9)}
        e1 = single.row_float(left, "phi9") - shape1.scale * single.row_float(left, "phi8")
        e2 = single.row_float(right, "phi9") - shape2.scale * single.row_float(right, "phi8")
        dproj1 = {
            term: states1[9][term] - shape1.scale * states1[8][term]
            for term in BALANCE_TERMS
        }
        dproj2 = {
            term: states2[9][term] - shape2.scale * states2[8][term]
            for term in BALANCE_TERMS
        }
        dproj1["radial"] = add5(dproj1)
        dproj2["radial"] = add5(dproj2)
        cross: dict[int, dict[str, float]] = {}
        for step in (8, 9):
            cross[step] = {
                term: states2[step][term] - states1[step][term]
                for term in BALANCE_TERMS
            }
            cross[step]["radial"] = add5(cross[step])
        volume = single.row_float(left, "volume")
        contributions: dict[str, dict[str, float]] = {}
        for term in PUBLIC_TERMS:
            d8, d9 = cross[8][term], cross[9][term]
            contributions[term] = {
                "projection_rank1": volume * e1 * dproj1[term],
                "projection_rank2": volume * e2 * dproj2[term],
                "x8_delta_integral": volume * d8,
                "x8_delta_norm2": volume * d8 * d8,
                "x9_delta_integral": volume * d9,
                "x9_delta_norm2": volume * d9 * d9,
            }
        for name, keys in specs.items():
            key = tuple(int(left[field]) for field in keys)
            bucket = stores[name].setdefault(key, _bucket())
            bucket["count"] = int(bucket["count"]) + 1
            term_store = bucket["terms"]
            assert isinstance(term_store, dict)
            for term in PUBLIC_TERMS:
                values = term_store[term]
                assert isinstance(values, dict)
                for field, contribution in contributions[term].items():
                    values[field] = float(values[field]) + contribution

    result: dict[str, bytes] = {}
    for name, keys in specs.items():
        store = stores[name]
        if not store or list(store) != sorted(store):
            raise AssertionError(f"{name}: noncanonical key census")
        rows: list[dict[str, str | int | float]] = []
        for key, bucket in store.items():
            cell_count = int(bucket["count"])
            if cell_count <= 0:
                raise AssertionError(f"{name}: empty aggregate")
            term_store = bucket["terms"]
            assert isinstance(term_store, dict)
            # Additive public R quantities are defined from the five frozen
            # terms after aggregation.  Norms remain direct cellwise norms.
            for field in (
                "projection_rank1", "projection_rank2",
                "x8_delta_integral", "x9_delta_integral",
            ):
                components = {
                    term: float(term_store[term][field]) for term in BALANCE_TERMS
                }
                term_store["radial"][field] = add5(components)
            for term in PUBLIC_TERMS:
                values = term_store[term]
                row: dict[str, str | int | float] = {
                    **dict(zip(keys, key)), "term": term, "count": cell_count,
                }
                row.update({field: float(values[field]) for field in VALUE_FIELDS
                            if field != "count"})
                rows.append(row)
        result[name] = _format_table(LONG_HEADERS[name], rows)

    arm_rows: list[dict[str, str | int | float]] = []
    for rank, shape in (
        ("rank1", rank1_trajectory), ("rank2", rank2_trajectory)
    ):
        arm_rows.append({"rank": rank, **{
            field: getattr(shape, field) for field in ARM_HEADER[1:]
        }})
    result["arm_scale.tsv"] = _format_table(ARM_HEADER, arm_rows)
    return result


def validate_comparison_dir(path: Path, expected: dict[str, bytes]) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError("comparison output is not a regular directory")
    names = {entry.name for entry in path.iterdir()}
    if names != set(OUTPUT_FILES):
        raise AssertionError("comparison output census differs from five files")
    if set(expected) != set(OUTPUT_FILES):
        raise AssertionError("independent comparison census differs")
    for name in OUTPUT_FILES:
        single.require_regular(path / name, f"comparison {name}")
        if (path / name).read_bytes() != expected[name]:
            raise AssertionError(f"comparison {name} is not independently reconstructible")


def _input_dir(path: Path, label: str) -> tuple[Path, ...]:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label}: input directory is not regular")
    if {entry.name for entry in path.iterdir()} != set(INPUT_NAMES):
        raise AssertionError(f"{label}: five-input census differs")
    result: list[Path] = []
    for name in INPUT_NAMES:
        item = path / name
        single.require_regular(item, f"{label}/{name}")
        if item.stat().st_nlink != 1:
            raise AssertionError(f"{label}/{name}: input is hard-linked")
        encoded = name.encode("ascii", errors="strict")
        if len(encoded) > 72:
            raise AssertionError(f"{label}/{name}: Ganlib basename is too long")
        result.append(item)
    return tuple(result)


def _rank_pair_identity(
    left_dir: Path, right_dir: Path, left_log: Path, right_log: Path,
    left_reduce: Path, right_reduce: Path, label: str,
) -> None:
    byte_identical(left_log, right_log, f"{label} reader logs")
    byte_identical(left_reduce, right_reduce, f"{label} reducer logs")
    for name in single.TABLE_NAMES:
        byte_identical(left_dir / name, right_dir / name, f"{label} {name}")


def _live_replay(
    verifier: Path, reducer: Path, input_sets: dict[str, tuple[Path, ...]],
    outputs: dict[str, Path], reader_logs: dict[str, Path],
    reducer_logs: dict[str, Path],
) -> None:
    before = {
        (branch, path.name): single.sha256(path)
        for branch, paths in input_sets.items() for path in paths
    }
    with tempfile.TemporaryDirectory(prefix="spot-rank-rhs-comparison-") as temporary:
        root = Path(temporary)
        for branch in BRANCHES:
            stdout, reduced = single.run_live(
                verifier, reducer, input_sets[branch], root / branch
            )
            if stdout != reader_logs[branch].read_bytes():
                raise AssertionError(f"{branch}: live reader stdout differs")
            if reduced != reducer_logs[branch].read_bytes():
                raise AssertionError(f"{branch}: live reducer stdout differs")
            for name in single.TABLE_NAMES:
                byte_identical(
                    root / branch / name, outputs[branch] / name,
                    f"{branch} live/archive {name}",
                )
    after = {
        (branch, path.name): single.sha256(path)
        for branch, paths in input_sets.items() for path in paths
    }
    if before != after:
        raise AssertionError("live replay changed a frozen XSM input")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit four frozen RHS arms and their matched rank comparison."
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--single-reducer", type=Path, required=True)
    parser.add_argument("--comparison-reducer", type=Path, required=True)
    parser.add_argument("--rank1-trajectory", type=Path, required=True)
    parser.add_argument("--rank2-trajectory", type=Path, required=True)
    parser.add_argument("--comparison-dir", type=Path, required=True)
    for branch in BRANCHES:
        option = branch.replace("_", "-")
        parser.add_argument(f"--{option}", dest=branch, type=Path, required=True)
        parser.add_argument(
            f"--{option}-inputs", dest=f"{branch}_inputs", type=Path, required=True
        )
        parser.add_argument(
            f"--{option}-reader-log", dest=f"{branch}_reader_log",
            type=Path, required=True,
        )
        parser.add_argument(
            f"--{option}-reducer-log", dest=f"{branch}_reducer_log",
            type=Path, required=True,
        )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    single.static_source_contract(args.source)
    single.binary_contract(args.verifier)
    single.reducer_source_contract(args.single_reducer)
    comparison_reducer_source_contract(args.comparison_reducer)
    trajectories = {
        "rank1": parse_trajectory_x9(args.rank1_trajectory, "rank1"),
        "rank2": parse_trajectory_x9(args.rank2_trajectory, "rank2"),
    }
    outputs = {branch: getattr(args, branch) for branch in BRANCHES}
    reader_logs = {
        branch: getattr(args, f"{branch}_reader_log") for branch in BRANCHES
    }
    reducer_logs = {
        branch: getattr(args, f"{branch}_reducer_log") for branch in BRANCHES
    }
    evidence = {
        branch: validate_branch(
            outputs[branch], reader_logs[branch], reducer_logs[branch], branch
        ) for branch in BRANCHES
    }
    _rank_pair_identity(
        outputs["rank1_a"], outputs["rank1_b"],
        reader_logs["rank1_a"], reader_logs["rank1_b"],
        reducer_logs["rank1_a"], reducer_logs["rank1_b"], "rank1 A/B",
    )
    _rank_pair_identity(
        outputs["rank2_a"], outputs["rank2_b"],
        reader_logs["rank2_a"], reader_logs["rank2_b"],
        reducer_logs["rank2_a"], reducer_logs["rank2_b"], "rank2 A/B",
    )
    bridge_shape(evidence["rank1_a"].shape, trajectories["rank1"], "rank1")
    bridge_shape(evidence["rank2_a"].shape, trajectories["rank2"], "rank2")
    expected = reconstruct_publication(
        evidence["rank1_a"].rows, evidence["rank2_a"].rows,
        trajectories["rank1"], trajectories["rank2"],
    )
    validate_comparison_dir(args.comparison_dir, expected)
    input_sets = {
        branch: _input_dir(getattr(args, f"{branch}_inputs"), branch)
        for branch in BRANCHES
    }
    for rank in ("rank1", "rank2"):
        for left, right in zip(input_sets[f"{rank}_a"], input_sets[f"{rank}_b"]):
            byte_identical(left, right, f"{rank} input {left.name}")
    _live_replay(
        args.verifier, args.single_reducer, input_sets, outputs,
        reader_logs, reducer_logs,
    )
    print(
        "LEVEL5 RAW-XSM RHS COMPARISON PASS: four archived arms, four live "
        "read-only replays, 24 anchors, three legacy aggregate families, the "
        "x9 trajectory scale/Rphi bridge, common geometry and all five public "
        "comparison tables are independently reproducible. Public radial "
        "signed fields are the declared add5 of the five primitive aggregates; "
        "radial squared norms are direct cellwise add5 norms. This is signed "
        "frozen algebra only: no "
        "solve, empirical coefficient, ratio, score, response or causal claim."
    )


if __name__ == "__main__":
    main()
