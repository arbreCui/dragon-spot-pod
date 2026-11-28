#!/usr/bin/env python3
"""Audit and aggregate the read-only frozen radial source/RHS evidence."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from typing import Iterable


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
READER_TABLES = ("cells.tsv",)
AGGREGATE_TABLES = ("plane_group.tsv", "plane.tsv", "group.tsv")
TABLE_NAMES = (*READER_TABLES, *AGGREGATE_TABLES)
CELL_HEADER = (
    "plane", "group", "region", "material", "volume",
    "phi_old8", "phi8", "tx8", "s0_8", "leak8_in", "qf8",
    "sour8", "scatter_final8", "phi_old9", "phi9", "tx9", "s0_9",
    "leak9_in", "qf9", "sour9", "scatter_final9",
)
BALANCE_TERMS = ("collision", "self", "fission", "scatter_used", "axial")
TERMS = (*BALANCE_TERMS, "radial", "scatter_final", "source_lag")
AGGREGATE_VALUE_HEADER = (
    "count", "e2",
    *(f"integral_{name}" for name in TERMS),
    *(f"projection_{name}" for name in TERMS),
    *(f"cosine_{name}" for name in TERMS),
)
AGGREGATE_HEADERS = {
    "plane_group.tsv": ("plane", "group", *AGGREGATE_VALUE_HEADER),
    "plane.tsv": ("plane", *AGGREGATE_VALUE_HEADER),
    "group.tsv": ("group", *AGGREGATE_VALUE_HEADER),
}
INTEGER_FIELDS = {"plane", "group", "region", "material", "count"}
EXPECTED_SHA256 = {
    "pre8": "c7a8a21863b00051f41b035721a5a2ab65c7ee7a0d18c5c474506551f0b6fb2a",
    "ax7": "1c675b4bbd32d30aeae56edbe3a65a46fa9369f0391183e2637716e061657c56",
    "pre9": "653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9",
    "ax8": "bc6d0536ba9847b0ebc034df79b6bc9b403d451e573fe28e17d5f155a39e55c4",
    "track": "101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7",
}


@dataclass(frozen=True)
class Anchor:
    step: int
    plane: int
    stored_l2: float
    rebuilt_l2: float
    stored_rbal: float
    rebuilt_rbal: float
    stored_qsum: float
    rebuilt_qsum: float


@dataclass(frozen=True)
class Summary:
    dims: tuple[int, int, int, int]
    k: tuple[float, float]
    anchors: dict[tuple[int, int], Anchor]


@dataclass(frozen=True)
class DerivedCell:
    row: dict[str, int | float]
    e: float
    state8: dict[str, float]
    state9: dict[str, float]
    delta: dict[str, float]


def as_float(value: str) -> float:
    if not re.fullmatch(NUMBER, value.strip()):
        raise AssertionError(f"invalid floating field: {value!r}")
    result = float(value.replace("D", "E").replace("d", "e"))
    if not math.isfinite(result):
        raise AssertionError(f"non-finite floating field: {value!r}")
    return result


def as_int(value: str) -> int:
    if not re.fullmatch(r"[-+]?\d+", value.strip()):
        raise AssertionError(f"invalid integer field: {value!r}")
    return int(value)


def f32(value: float) -> float:
    """Round one operation result to the production default REAL kind."""
    return struct.unpack("=f", struct.pack("=f", value))[0]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_regular(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def executable_source(source: str) -> str:
    return "\n".join(line.split("!", 1)[0] for line in source.splitlines())


def static_source_contract(path: Path) -> None:
    source = path.read_text(encoding="utf-8", errors="strict")
    executable = executable_source(source)
    one(
        r"^\s*program\s+raw_xsm_rhs\s*$",
        executable,
        "raw-XSM RHS program",
        re.IGNORECASE | re.MULTILINE,
    )
    uses = [
        " ".join(line.strip().lower().split())
        for line in executable.splitlines()
        if line.lstrip().lower().startswith("use")
    ]
    if not uses or uses[0] != "use ganlib":
        raise AssertionError("reader does not use Ganlib directly")
    if any(
        not (entry == "use ganlib" or entry.startswith("use, intrinsic ::"))
        for entry in uses
    ):
        raise AssertionError(f"unexpected reader module dependency: {uses}")

    for mutation in (
        "LCMPUT", "LCMPDL", "LCMPPD", "LCMPPL", "LCMPTC", "LCMPLC",
        "LCMEQU", "LCMDEL", "LCMEXP", "REDPUT",
    ):
        if re.search(rf"\b{mutation}\s*\(", executable, re.IGNORECASE):
            raise AssertionError(f"reader contains forbidden mutation {mutation}")
    if re.search(
        r"^\s*(?:call\s+)?(?:spole1|spoleqa|spoleak|spoconv|spoproj|"
        r"spofsrc|spofchk|spotreffs|spot_leakage|flu|asm|dragon)\b",
        executable,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError("reader calls a SPOT/Dragon transport routine")

    lcmop_calls = re.findall(r"\bcall\s+LCMOP\b", executable, re.IGNORECASE)
    readonly_opens = re.findall(
        r"\bcall\s+LCMOP\s*\(.{0,400}?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        executable,
        re.IGNORECASE | re.DOTALL,
    )
    if not lcmop_calls or len(readonly_opens) != len(lcmop_calls):
        raise AssertionError("every XSM open must be an explicit read-only LCMOP")
    closes = re.findall(r"\bcall\s+LCMCL\s*\(.{0,160}?,\s*1\s*\)", executable,
                        re.IGNORECASE | re.DOTALL)
    all_closes = re.findall(r"\bcall\s+LCMCL\b", executable, re.IGNORECASE)
    if not all_closes or len(closes) != len(all_closes):
        raise AssertionError("every XSM close must keep its read-only file")

    # SCAT00 is a variable-length packed vector in these frozen macrolibs.
    # Fixed-size storage would be an unsafe, model-specific hidden cutoff.
    if not re.search(r"LCMLEN\s*\([^\n]*['\"]SCAT00['\"]", executable,
                     re.IGNORECASE):
        raise AssertionError("reader does not query each SCAT00 record length")
    if not re.search(r"allocatable[^\n]*scat", executable, re.IGNORECASE):
        raise AssertionError("reader does not declare dynamic scattering storage")
    if not re.search(r"allocate\s*\([^\n]*scat\s*\(\s*scat_len\s*\)", executable,
                     re.IGNORECASE):
        raise AssertionError("reader does not allocate SCAT00 from its queried length")
    if re.search(r"\bscat\w*\s*\(\s*\d+\s*\)", executable, re.IGNORECASE):
        raise AssertionError("reader contains fixed-size scattering storage")

    forbidden_controls = (
        r"\bALPHA\b", r"\bOMEGA\b", r"\bDAMP\w*\b",
        r"\bRELAX\w*\b", r"\bEMPIR\w*\b", r"\bFITT?\w*\b",
        r"\bCALIBRAT\w*\b", r"\bTUN(?:E|ED|ING)\b",
        r"\bEPS(?:ILON)?\b", r"\bTOL(?:ERANCE)?\b", r"\bCUTOFF\b",
        r"\bX10\b", r"\bCAUS(?:E|AL|ATION|ALITY)\w*\b",
    )
    if any(re.search(pattern, executable, re.IGNORECASE)
           for pattern in forbidden_controls):
        raise AssertionError(
            "reader contains an empirical, relaxation, cutoff, x10 or causal control"
        )


def binary_contract(path: Path) -> None:
    require_regular(path, "reader executable")
    if not path.stat().st_mode & 0o111:
        raise AssertionError("reader is not executable")
    result = subprocess.run(
        ["nm", str(path)], capture_output=True, text=True, check=True, timeout=30
    )
    if not re.search(r"lcmop", result.stdout, re.IGNORECASE):
        raise AssertionError("reader binary has no Ganlib LCMOP symbol")
    if re.search(
        r"spole1|spoleqa|spoleak|spoconv|spoproj|spofsrc|spofchk|"
        r"spotreffs|spot_leakage|\bdragon\b",
        result.stdout,
        re.IGNORECASE,
    ):
        raise AssertionError("reader binary contains a forbidden SPOT/Dragon symbol")


def reducer_source_contract(path: Path) -> None:
    require_regular(path, "RHS reducer")
    source = path.read_text(encoding="utf-8", errors="strict")
    if source.count('"plane_group.tsv"') != 1 or source.count('"plane.tsv"') != 1 \
       or source.count('"group.tsv"') != 1:
        raise AssertionError("reducer table census is not locked exactly once")
    if "CELL_HEADER" not in source or "BALANCE_TERMS" not in source:
        raise AssertionError("reducer lacks its locked primitive/balance schemas")
    if re.search(r"\b(?:requests|urllib|socket|subprocess)\b", source):
        raise AssertionError("reducer contains an external execution or network dependency")
    if re.search(
        r"\b(?:alpha|omega|damp\w*|relax\w*|empir\w*|fitt?\w*|"
        r"calibrat\w*|tolerance|cutoff|x10|caus\w*)\b",
        executable_source(source), re.IGNORECASE,
    ):
        raise AssertionError("reducer contains an empirical, relaxation or causal control")


def parse_summary(text: str, label: str) -> Summary:
    records = [line for line in text.splitlines() if line.strip()]
    if len(records) != 9 or any(not line.startswith("RAWRHS ") for line in records):
        raise AssertionError(f"{label}: expected exactly nine RAWRHS records")
    if records[-1] != "RAWRHS COMPLETE":
        raise AssertionError(f"{label}: missing terminal completion record")
    dims = tuple(
        int(value)
        for value in one(
            r"^RAWRHS DIMS\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$",
            text, f"{label} dimensions", re.MULTILINE,
        ).groups()
    )
    if dims != (3, 370, 8, 8880):
        raise AssertionError(f"{label}: unexpected dimensions {dims}")
    k = tuple(
        as_float(value)
        for value in one(
            rf"^RAWRHS K\s+({NUMBER})\s+({NUMBER})\s*$",
            text, f"{label} eigenvalues", re.MULTILINE,
        ).groups()
    )
    if any(value <= 0.0 for value in k):
        raise AssertionError(f"{label}: nonpositive source eigenvalue")

    anchors: dict[tuple[int, int], Anchor] = {}
    pattern = re.compile(
        rf"^RAWRHS ANCHOR\s+(8|9)\s+([1-3])" + rf"\s+({NUMBER})" * 6 + r"\s*$",
        re.MULTILINE,
    )
    for match in pattern.finditer(text):
        step, plane = (int(value) for value in match.groups()[:2])
        values = tuple(as_float(value) for value in match.groups()[2:])
        anchor = Anchor(step, plane, *values)
        if (step, plane) in anchors:
            raise AssertionError(f"{label}: duplicate anchor {(step, plane)}")
        if min(anchor.stored_l2, anchor.rebuilt_l2,
               anchor.stored_rbal, anchor.rebuilt_rbal) < 0.0:
            raise AssertionError(f"{label}: negative closure diagnostic")
        if min(anchor.stored_qsum, anchor.rebuilt_qsum) <= 0.0:
            raise AssertionError(f"{label}: nonpositive frozen fission source")
        # The reader itself requires the reconstructed production REAL32
        # values to match the stored anchors bit-for-bit.
        for stored, rebuilt, name in (
            (anchor.stored_l2, anchor.rebuilt_l2, "L2"),
            (anchor.stored_rbal, anchor.rebuilt_rbal, "RBAL"),
            (anchor.stored_qsum, anchor.rebuilt_qsum, "QSUM"),
        ):
            if stored != rebuilt:
                raise AssertionError(
                    f"{label}: anchor {(step, plane)} {name} is not bit-identical"
                )
        anchors[(step, plane)] = anchor
    expected_keys = {(step, plane) for step in (8, 9) for plane in range(1, 4)}
    if set(anchors) != expected_keys:
        raise AssertionError(f"{label}: incomplete source/RHS anchor census")
    return Summary(dims, k, anchors)


def read_tsv(path: Path, header: tuple[str, ...]) -> list[dict[str, int | float]]:
    require_regular(path, path.name)
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{path.name}: noncanonical line endings")
    rows = list(csv.reader(raw.decode("utf-8", errors="strict").splitlines(),
                           delimiter="\t", strict=True))
    if not rows or tuple(rows[0]) != header:
        raise AssertionError(f"{path.name}: header differs from locked schema")
    parsed: list[dict[str, int | float]] = []
    for line, fields in enumerate(rows[1:], 2):
        if len(fields) != len(header):
            raise AssertionError(f"{path.name}:{line}: wrong field count")
        parsed.append({
            name: as_int(value) if name in INTEGER_FIELDS else as_float(value)
            for name, value in zip(header, fields)
        })
    return parsed


def row_float(row: dict[str, int | float], name: str) -> float:
    value = row[name]
    if isinstance(value, int):
        raise AssertionError(f"{name} unexpectedly parsed as integer")
    return value


def validate_reader_dir(path: Path, label: str, *, allow_aggregates: bool) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory")
    names = {entry.name for entry in path.iterdir()}
    allowed = {"cells.tsv"}
    if allow_aggregates and names == set(TABLE_NAMES):
        allowed = set(TABLE_NAMES)
    if names != allowed:
        raise AssertionError(f"{label}: output census differs from the locked schema")
    for entry in path.iterdir():
        require_regular(entry, f"{label}/{entry.name}")


def compare_bytes(left: Path, right: Path, label: str) -> None:
    if left.read_bytes() != right.read_bytes():
        raise AssertionError(f"byte mismatch: {label}")


def run_live(
    verifier: Path,
    reducer: Path,
    inputs: tuple[Path, Path, Path, Path, Path],
    output: Path,
) -> tuple[bytes, bytes]:
    output.mkdir()
    result = subprocess.run(
        [str(verifier.resolve()), *(path.name for path in inputs), str(output)],
        cwd=inputs[0].parent,
        capture_output=True,
        timeout=600,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"live reader failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError("live reader wrote to stderr")
    validate_reader_dir(output, "live replay", allow_aggregates=False)
    reduced = subprocess.run(
        ["python3", str(reducer.resolve()), str(output / "cells.tsv"), str(output)],
        capture_output=True,
        timeout=300,
    )
    if reduced.returncode != 0:
        raise AssertionError(
            f"live reducer failed ({reduced.returncode}): "
            f"{reduced.stderr.decode(errors='replace')}"
        )
    if reduced.stderr:
        raise AssertionError("live reducer wrote to stderr")
    validate_reader_dir(output, "live reduced replay", allow_aggregates=True)
    return result.stdout, reduced.stdout


def live_double_replay(
    verifier: Path,
    reducer: Path,
    inputs: tuple[Path, Path, Path, Path, Path],
    run_a: Path,
    run_b: Path,
    log_a: Path,
    log_b: Path,
    reduce_log_a: Path,
    reduce_log_b: Path,
) -> None:
    if len({path.resolve().parent for path in inputs}) != 1:
        raise AssertionError("all five frozen XSM roots must share one local directory")
    validate_reader_dir(run_a, "archived run A", allow_aggregates=True)
    validate_reader_dir(run_b, "archived run B", allow_aggregates=True)
    require_regular(log_a, "archived log A")
    require_regular(log_b, "archived log B")
    require_regular(reduce_log_a, "archived reducer log A")
    require_regular(reduce_log_b, "archived reducer log B")
    compare_bytes(log_a, log_b, "archived stdout A/B")
    compare_bytes(reduce_log_a, reduce_log_b, "archived reducer stdout A/B")
    for name in TABLE_NAMES:
        compare_bytes(run_a / name, run_b / name, f"archived {name} A/B")

    before = tuple(sha256(path) for path in inputs)
    with tempfile.TemporaryDirectory(prefix="spot-raw-rhs-") as temporary:
        root = Path(temporary)
        stdout_a, reduce_a = run_live(verifier, reducer, inputs, root / "a")
        stdout_b, reduce_b = run_live(verifier, reducer, inputs, root / "b")
        if stdout_a != stdout_b or stdout_a != log_a.read_bytes():
            raise AssertionError("the four reader stdout streams differ bytewise")
        if reduce_a != reduce_b or reduce_a != reduce_log_a.read_bytes():
            raise AssertionError("the four reducer stdout streams differ bytewise")
        for name in TABLE_NAMES:
            compare_bytes(root / "a" / name, root / "b" / name, f"live {name} A/B")
            compare_bytes(root / "a" / name, run_a / name, f"live/archive {name}")
    after = tuple(sha256(path) for path in inputs)
    if before != after:
        raise AssertionError("read-only live replay changed a frozen XSM input")


def validate_cells(rows: list[dict[str, int | float]], summary: Summary) -> None:
    if len(rows) != summary.dims[3]:
        raise AssertionError(f"cells.tsv: expected {summary.dims[3]} rows, found {len(rows)}")
    expected_keys = [
        (plane, group, region)
        for plane in range(1, 4)
        for group in range(1, 371)
        for region in range(1, 9)
    ]
    actual_keys = [
        (int(row["plane"]), int(row["group"]), int(row["region"]))
        for row in rows
    ]
    if actual_keys != expected_keys:
        raise AssertionError("cells.tsv is not the complete ordered Cartesian grid")

    geometry: dict[tuple[int, int], tuple[int, float]] = {}
    for line, row in enumerate(rows, 2):
        plane, region = int(row["plane"]), int(row["region"])
        material = int(row["material"])
        volume = row_float(row, "volume")
        if material <= 0 or volume <= 0.0:
            raise AssertionError(f"cells.tsv:{line}: inactive cell or nonpositive volume")
        old_geom = geometry.setdefault((plane, region), (material, volume))
        if old_geom != (material, volume):
            raise AssertionError(f"cells.tsv:{line}: geometry changes across groups")
        for name in ("phi_old8", "phi8", "phi_old9", "phi9"):
            if row_float(row, name) <= 0.0:
                raise AssertionError(f"cells.tsv:{line}: nonpositive {name}")
        # Transport correction can make the stored physical within-group
        # scattering coefficient signed. The remaining source primitives
        # below are nonnegative in this frozen problem.
        for name in ("tx8", "tx9", "qf8", "qf9", "sour8", "sour9",
                     "scatter_final8", "scatter_final9"):
            if row_float(row, name) < 0.0:
                raise AssertionError(f"cells.tsv:{line}: negative {name}")
        for step in (8, 9):
            qf = row_float(row, f"qf{step}")
            sour = row_float(row, f"sour{step}")
            scatter_used = sour - qf
            if qf + scatter_used != sour:
                raise AssertionError(
                    f"cells.tsv:{line}: step {step} source split does not close exactly"
                )


def component_state(row: dict[str, int | float], step: int) -> dict[str, float]:
    phi = row_float(row, f"phi{step}")
    qf = row_float(row, f"qf{step}")
    sour = row_float(row, f"sour{step}")
    scatter_used = sour - qf
    if qf + scatter_used != sour:
        raise AssertionError(f"step {step}: source split does not close exactly")
    scatter_final = row_float(row, f"scatter_final{step}")
    collision = -f32(row_float(row, f"tx{step}") * phi)
    self_source = f32(row_float(row, f"s0_{step}") * phi)
    axial = -f32(row_float(row, f"leak{step}_in") * phi)
    result = {
        "collision": collision,
        "self": self_source,
        "fission": qf,
        "scatter_used": scatter_used,
        "axial": axial,
        "scatter_final": scatter_final,
    }
    result["radial"] = sum(result[name] for name in BALANCE_TERMS)
    result["source_lag"] = scatter_used - scatter_final
    return result


def derive_cells(
    rows: list[dict[str, int | float]], scale: float
) -> list[DerivedCell]:
    derived: list[DerivedCell] = []
    for row in rows:
        state8 = component_state(row, 8)
        state9 = component_state(row, 9)
        delta = {
            name: state9[name] - scale * state8[name]
            for name in (*BALANCE_TERMS, "scatter_final", "source_lag")
        }
        delta["radial"] = sum(delta[name] for name in BALANCE_TERMS)
        e = row_float(row, "phi9") - scale * row_float(row, "phi8")
        derived.append(DerivedCell(row, e, state8, state9, delta))
    return derived


def compute_scale(rows: list[dict[str, int | float]]) -> tuple[float, float, float, float]:
    dot = np2 = e2 = 0.0
    for row in rows:
        volume = row_float(row, "volume")
        phi8 = row_float(row, "phi8")
        phi9 = row_float(row, "phi9")
        dot += (volume * phi9) * phi8
        np2 += volume * phi8 * phi8
    if dot <= 0.0 or np2 <= 0.0:
        raise AssertionError("invalid positive-flux normalization primitives")
    scale = dot / np2
    for row in rows:
        e = row_float(row, "phi9") - scale * row_float(row, "phi8")
        e2 += row_float(row, "volume") * e * e
    if scale <= 0.0 or e2 <= 0.0:
        raise AssertionError("invalid x8/x9 shape residual")
    return scale, dot, np2, e2


def aggregate(
    cells: Iterable[DerivedCell], key_names: tuple[str, ...]
) -> list[dict[str, int | float]]:
    order: list[tuple[int, ...]] = []
    accum: dict[tuple[int, ...], dict[str, int | float]] = {}
    norms: dict[tuple[int, ...], dict[str, float]] = {}
    for cell in cells:
        key = tuple(int(cell.row[name]) for name in key_names)
        if key not in accum:
            order.append(key)
            accum[key] = {
                **dict(zip(key_names, key)), "count": 0, "e2": 0.0,
                **{f"integral_{name}": 0.0 for name in TERMS},
                **{f"projection_{name}": 0.0 for name in TERMS},
            }
            norms[key] = {name: 0.0 for name in TERMS}
        item = accum[key]
        item["count"] = int(item["count"]) + 1
        volume = row_float(cell.row, "volume")
        item["e2"] = float(item["e2"]) + volume * cell.e * cell.e
        for name in TERMS:
            delta = cell.delta[name]
            integral = f"integral_{name}"
            projection = f"projection_{name}"
            item[integral] = float(item[integral]) + volume * delta
            item[projection] = float(item[projection]) + volume * cell.e * delta
            norms[key][name] += volume * delta * delta
    if order != sorted(order):
        raise AssertionError(f"aggregate {key_names}: input key order is not canonical")
    result: list[dict[str, int | float]] = []
    for key in order:
        item = accum[key]
        e2 = float(item["e2"])
        for prefix in ("integral", "projection"):
            item[f"{prefix}_radial"] = sum(
                float(item[f"{prefix}_{name}"])
                for name in BALANCE_TERMS
            )
        for name in TERMS:
            norm2 = norms[key][name]
            projection = float(item[f"projection_{name}"])
            cosine = 0.0 if e2 == 0.0 or norm2 == 0.0 else projection / math.sqrt(e2 * norm2)
            if not math.isfinite(cosine) or abs(cosine) > 1.0:
                raise AssertionError(f"aggregate {key}: invalid {name} cosine")
            item[f"cosine_{name}"] = cosine
        result.append(item)
    return result


def canonical_tsv(header: tuple[str, ...], rows: list[dict[str, int | float]]) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        fields: list[str] = []
        for name in header:
            value = row[name]
            fields.append(str(value) if isinstance(value, int) else f"{value:.17e}")
        lines.append("\t".join(fields))
    return ("\n".join(lines) + "\n").encode("ascii")


def aggregate_bytes(derived: list[DerivedCell]) -> dict[str, bytes]:
    tables = {
        "plane_group.tsv": aggregate(derived, ("plane", "group")),
        "plane.tsv": aggregate(derived, ("plane",)),
        "group.tsv": aggregate(derived, ("group",)),
    }
    expected_counts = {"plane_group.tsv": 1110, "plane.tsv": 3, "group.tsv": 370}
    for name, rows in tables.items():
        if len(rows) != expected_counts[name]:
            raise AssertionError(f"{name}: aggregate key census failed")
    return {
        name: canonical_tsv(AGGREGATE_HEADERS[name], rows)
        for name, rows in tables.items()
    }


def check_aggregates(path: Path, generated: dict[str, bytes]) -> None:
    if {entry.name for entry in path.iterdir()} != set(TABLE_NAMES):
        raise AssertionError(f"{path}: reduced table census is incomplete")
    for name in AGGREGATE_TABLES:
        if (path / name).read_bytes() != generated[name]:
            raise AssertionError(
                f"{path.name}/{name}: reducer output is not independently reconstructible"
            )


def reconstruct_anchor(
    rows: list[dict[str, int | float]], step: int, plane: int
) -> tuple[float, float, float]:
    selected = [row for row in rows if int(row["plane"]) == plane]
    if len(selected) != 370 * 8:
        raise AssertionError(f"step {step} plane {plane}: incomplete cell census")
    dnum = dden = 0.0
    for row in selected:
        volume = row_float(row, "volume")
        phi = row_float(row, f"phi{step}")
        old = row_float(row, f"phi_old{step}")
        difference = f32(phi - old)
        dnum += volume * difference * difference
        dden += volume * old * old
    if dden <= 0.0:
        raise AssertionError("nonpositive old-flux norm")
    rel_l2 = f32(math.sqrt(dnum / dden))

    rbal_max = f32(0.0)
    by_group: dict[int, list[dict[str, int | float]]] = {}
    for row in selected:
        by_group.setdefault(int(row["group"]), []).append(row)
    if tuple(by_group) != tuple(range(1, 371)):
        raise AssertionError("incomplete group order in balance reconstruction")
    for group_rows in by_group.values():
        rbal = rscale = 0.0
        for row in group_rows:
            volume = row_float(row, "volume")
            phi = row_float(row, f"phi{step}")
            tx_phi = f32(row_float(row, f"tx{step}") * phi)
            s0_phi = f32(row_float(row, f"s0_{step}") * phi)
            leak_phi = f32(row_float(row, f"leak{step}_in") * phi)
            sour = row_float(row, f"sour{step}")
            rbal += volume * (((-tx_phi + s0_phi) + sour) - leak_phi)
            rscale += volume * (abs(tx_phi) + abs(s0_phi) + abs(sour) + abs(leak_phi))
        if rscale > 0.0:
            rbal_max = max(rbal_max, f32(abs(rbal) / rscale))

    qint = [f32(0.0) for _ in range(370)]
    for row in selected:
        group = int(row["group"]) - 1
        product = f32(row_float(row, "volume") * row_float(row, f"qf{step}"))
        qint[group] = f32(qint[group] + product)
    qsum = f32(0.0)
    for value in qint:
        qsum = f32(qsum + value)
    return rel_l2, rbal_max, qsum


def validate_anchors(rows: list[dict[str, int | float]], summary: Summary) -> None:
    for key, anchor in summary.anchors.items():
        rebuilt = reconstruct_anchor(rows, *key)
        for actual, expected, name in zip(
            rebuilt,
            (anchor.stored_l2, anchor.stored_rbal, anchor.stored_qsum),
            ("L2", "RBAL", "QSUM"),
        ):
            if f32(actual) != f32(expected):
                raise AssertionError(
                    f"anchor {key} {name}: checker REAL32 reconstruction "
                    f"{actual:.17e} != stored {expected:.17e}"
                )


def parse_aggregate_bytes(name: str, raw: bytes) -> list[dict[str, int | float]]:
    with tempfile.TemporaryDirectory(prefix="spot-rhs-table-") as temporary:
        path = Path(temporary) / name
        path.write_bytes(raw)
        return read_tsv(path, AGGREGATE_HEADERS[name])


def result_summary(
    generated: dict[str, bytes], scale: float, dot: float, np2: float, e2: float,
    summary: Summary,
) -> str:
    plane_group = parse_aggregate_bytes("plane_group.tsv", generated["plane_group.tsv"])
    targets: list[str] = []
    for group in (20, 80):
        row = next(
            item for item in plane_group
            if int(item["plane"]) == 3 and int(item["group"]) == group
        )
        projections = {
            name: row_float(row, f"projection_{name}")
            for name in (*BALANCE_TERMS, "source_lag")
        }
        dominant = max(BALANCE_TERMS, key=lambda name: abs(projections[name]))
        targets.append(
            f"P3/G{group} projection(F/G/A)="
            f"{projections['fission']:.17e}/"
            f"{projections['scatter_used']:.17e}/"
            f"{projections['axial']:.17e}, source-lag="
            f"{projections['source_lag']:.17e}, overall-|projection|-max="
            f"{dominant}@{projections[dominant]:.17e}, radial-cosine="
            f"{row_float(row, 'cosine_radial'):.17e}"
        )
    anchors = ", ".join(
        f"x{step}/P{plane}=(L2 {anchor.stored_l2:.9e}, "
        f"RBAL {anchor.stored_rbal:.9e}, QSUM {anchor.stored_qsum:.9e})"
        for (step, plane), anchor in sorted(summary.anchors.items())
    )
    return (
        "LEVEL5 RAW-XSM RHS PASS: the Ganlib-only reader opened AX7, the "
        "shared axial track, x8 pre-return, AX8 and x9 pre-return read-only. "
        "Two archived and two live isolated executions have byte-identical "
        "stdout and complete 8880-row cells.tsv output. Every cell reconstructs "
        "the signed collision, within-group scattering, frozen-fission, "
        "used group-transfer scattering, final-flux scattering, source-lag, "
        "used axial-loss and radial-balance terms; "
        "the checker independently generated and closed all 1110 plane-group, "
        "3 plane and 370 group aggregates. "
        f"c89={scale:.17e} (dot={dot:.17e}, norm8^2={np2:.17e}, "
        f"e89^2={e2:.17e}); {anchors}; {'; '.join(targets)}. "
        "This is a frozen source/RHS decomposition and signed association only; "
        "it adds no transport solve, x10 step, relaxation, empirical coefficient, "
        "response coefficient, convergence claim, or cause-and-effect conclusion."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit and aggregate the frozen x8/x9 radial source/RHS path."
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--reducer", type=Path, required=True)
    parser.add_argument("--pre8", type=Path, required=True)
    parser.add_argument("--ax7", type=Path, required=True)
    parser.add_argument("--pre9", type=Path, required=True)
    parser.add_argument("--ax8", type=Path, required=True)
    parser.add_argument("--track", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path, required=True)
    parser.add_argument("--log-a", type=Path, required=True)
    parser.add_argument("--log-b", type=Path, required=True)
    parser.add_argument("--reduce-log-a", type=Path, required=True)
    parser.add_argument("--reduce-log-b", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    static_source_contract(args.source)
    binary_contract(args.verifier)
    reducer_source_contract(args.reducer)
    paths = {
        "ax7": args.ax7,
        "track": args.track,
        "pre8": args.pre8,
        "ax8": args.ax8,
        "pre9": args.pre9,
    }
    for name, path in paths.items():
        require_regular(path, f"frozen {name} XSM")
        if sha256(path) != EXPECTED_SHA256[name]:
            raise AssertionError(f"{name} differs from its frozen accepted SHA-256")
    inputs = (args.ax7, args.track, args.pre8, args.ax8, args.pre9)
    live_double_replay(
        args.verifier, args.reducer, inputs, args.run_a, args.run_b,
        args.log_a, args.log_b, args.reduce_log_a, args.reduce_log_b,
    )
    summary = parse_summary(
        args.log_a.read_text(encoding="utf-8", errors="strict"), "run A"
    )
    cells = read_tsv(args.run_a / "cells.tsv", CELL_HEADER)
    validate_cells(cells, summary)
    validate_anchors(cells, summary)
    scale, dot, np2, e2 = compute_scale(cells)
    generated = aggregate_bytes(derive_cells(cells, scale))
    check_aggregates(args.run_a, generated)
    check_aggregates(args.run_b, generated)
    for name in AGGREGATE_TABLES:
        compare_bytes(args.run_a / name, args.run_b / name, f"archived {name} A/B")
    print(result_summary(generated, scale, dot, np2, e2, summary))


if __name__ == "__main__":
    main()
