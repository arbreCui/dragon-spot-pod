#!/usr/bin/env python3
"""Audit four read-only reconstructions of rank-1/rank-2 trajectories."""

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
from typing import Callable, Iterable


GATE = float("5e-7")
EXPECTED_STATES = 10
EXPECTED_PAIRS = 9
EXPECTED_SNAPSHOTS = 3
EXPECTED_GROUPS = 370
EXPECTED_REGIONS = 8
EXPECTED_UNKNOWNS = 14
EXPECTED_ACTIVE_CELLS = 24
TABLE_NAME = "trajectory_residuals.tsv"
FLOAT_FIELDS = (
    "k_current",
    "k_previous",
    "leak_delta",
    "leak_scale_current",
    "leak_scale_previous",
    "leak_scale",
    "dot_cp",
    "norm_current2",
    "norm_previous2",
    "scale_current",
    "residual2",
    "stored_r_rho",
    "rebuilt_r_rho",
    "stored_r_leak",
    "rebuilt_r_leak",
    "stored_r_phi",
    "rebuilt_r_phi",
)
TABLE_HEADER = (
    "state_from",
    "state_to",
    "active_cells",
    *(item for name in FLOAT_FIELDS for item in (f"{name}_decimal", f"{name}_hex")),
)
COMPONENTS = ("rho", "leak", "phi")
COMPARISON_HEADER = (
    "state",
    *(f"rank1_r_{name}" for name in COMPONENTS),
    *(f"rank2_r_{name}" for name in COMPONENTS),
    *(f"delta_rank2_minus_rank1_r_{name}" for name in COMPONENTS),
    *(f"ratio_rank2_over_rank1_r_{name}" for name in COMPONENTS),
    "rank1_state_max",
    "rank2_state_max",
    "rank1_gate",
    "rank2_gate",
    "rank2_componentwise_relation",
)
SUMMARY_HEADER = (
    "gate_decimal",
    "gate_hex",
    "rank1_gate_bits",
    "rank2_gate_bits",
    "rank1_gate_hitting_time",
    "rank2_gate_hitting_time",
    "window_status",
    "full_window_pareto",
    "x9_pareto",
)
PARETO_LABELS = {
    "RANK2-TRAJECTORY-PARETO-IMPROVES",
    "RANK2-TRAJECTORY-EQUAL",
    "RANK2-TRAJECTORY-PARETO-WORSE",
    "RANK2-TRAJECTORY-TRADEOFF",
    "RANK2-X9-PARETO-IMPROVES",
    "RANK2-X9-EQUAL",
    "RANK2-X9-PARETO-WORSE",
    "RANK2-X9-TRADEOFF",
}
RELATIONS = {"IMPROVES", "EQUAL", "WORSE", "TRADEOFF"}
RIGHT_CENSORED = "GATE-HITTING-TIME-RIGHT-CENSORED-AT-X9"
WINDOW_COMPLETE = "TRAJECTORY-WINDOW-COMPLETE"
PROTOCOL_LOCK_PATH = "validation/level5/self_consistent_rank_trajectory_protocol.md"
PROTOCOL_SHA256 = "56700d272847cc784a07213c234d0bf94d8eae8ae48105862a712786b87e27df"
NUMBER = re.compile(
    r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?\Z"
)
HEX64 = re.compile(r"[0-9A-F]{16}\Z")


@dataclass(frozen=True)
class ExactFloat:
    decimal: str
    value: float
    bits: int
    hexadecimal: str


@dataclass(frozen=True)
class PairRow:
    state_from: int
    state_to: int
    active_cells: int
    fields: dict[str, ExactFloat]

    def vector(self) -> tuple[float, float, float]:
        return tuple(
            self.fields[f"stored_r_{name}"].value for name in COMPONENTS
        )  # type: ignore[return-value]


@dataclass(frozen=True)
class ReaderEvidence:
    rows: tuple[PairRow, ...]
    stdout: bytes
    table: bytes


def require_regular(path: Path, label: str, *, executable: bool = False) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")
    if executable and not path.stat().st_mode & 0o111:
        raise AssertionError(f"{label} is not executable: {path}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def protocol_contract(protocol: Path, protocol_lock: Path) -> None:
    require_regular(protocol, "trajectory protocol")
    require_regular(protocol_lock, "trajectory protocol lock")
    protocol_raw = protocol.read_bytes()
    lock_raw = protocol_lock.read_bytes()
    if b"\r" in protocol_raw or not protocol_raw.endswith(b"\n"):
        raise AssertionError("trajectory protocol has noncanonical line endings")
    try:
        protocol_raw.decode("ascii")
        lock = lock_raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AssertionError("trajectory protocol or lock is not ASCII") from exc
    match = re.fullmatch(
        rf"([0-9a-f]{{64}})  {re.escape(PROTOCOL_LOCK_PATH)}\n", lock
    )
    if match is None:
        raise AssertionError("trajectory protocol lock grammar differs")
    actual = hashlib.sha256(protocol_raw).hexdigest()
    if match.group(1) != PROTOCOL_SHA256 or actual != PROTOCOL_SHA256:
        raise AssertionError("trajectory protocol or lock differs from the frozen hash")


def byte_identical(left: Path, right: Path, label: str) -> None:
    require_regular(left, f"{label} A")
    require_regular(right, f"{label} B")
    if left.stat().st_size != right.stat().st_size:
        raise AssertionError(f"{label} A/B sizes differ")
    with left.open("rb") as stream_left, right.open("rb") as stream_right:
        while True:
            block_left = stream_left.read(1024 * 1024)
            block_right = stream_right.read(1024 * 1024)
            if block_left != block_right:
                raise AssertionError(f"{label} A/B are not raw-byte identical")
            if not block_left:
                break


def executable_fortran(source: str) -> str:
    return "\n".join(line.split("!", 1)[0] for line in source.splitlines())


def compact_fortran(source: str) -> str:
    without_continuations = executable_fortran(source).replace("&", " ")
    return re.sub(r"\s+", " ", without_continuations).strip().lower()


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def require_order(text: str, needles: Iterable[str], label: str) -> None:
    cursor = -1
    for needle in needles:
        positions: list[int] = []
        start = 0
        while True:
            position = text.find(needle, start)
            if position < 0:
                break
            positions.append(position)
            start = position + len(needle)
        following = [position for position in positions if position > cursor]
        if not following:
            raise AssertionError(f"{label}: missing or reordered {needle!r}")
        cursor = following[0]


def reader_source_contract(path: Path) -> None:
    require_regular(path, "raw trajectory reader source")
    source = path.read_text(encoding="ascii", errors="strict")
    executable = executable_fortran(source)
    compact = compact_fortran(source)
    one(
        r"^\s*program\s+raw_xsm_trajectory\s*$",
        executable,
        "raw trajectory program",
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
        raise AssertionError(f"reader has an unexpected module dependency: {uses}")

    for mutation in (
        "LCMPUT",
        "LCMPDL",
        "LCMPPD",
        "LCMPPL",
        "LCMPTC",
        "LCMPLC",
        "LCMEQU",
        "LCMDEL",
        "LCMEXP",
        "REDPUT",
    ):
        if re.search(rf"\b{mutation}\s*\(", executable, re.IGNORECASE):
            raise AssertionError(f"reader contains forbidden XSM mutation {mutation}")
    if re.search(
        r"^\s*(?:call\s+)?(?:flu|asm|spoleak|spoproj|spoconv|spofsrc|"
        r"spofchk|spotreffs|spot_leakage|dragon)\b",
        executable,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError("reader calls a SPOT/Dragon transport routine")
    lcmop = re.findall(r"\bcall\s+lcmop\b", executable, re.IGNORECASE)
    readonly = re.findall(
        r"\bcall\s+lcmop\s*\(.{0,200}?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        executable,
        re.IGNORECASE | re.DOTALL,
    )
    if len(lcmop) != 1 or len(readonly) != 1:
        raise AssertionError("reader must have one explicit read-only LCMOP call")
    lcmcl = re.findall(
        r"\bcall\s+lcmcl\s*\(.{0,80}?,\s*1\s*\)",
        executable,
        re.IGNORECASE | re.DOTALL,
    )
    if len(lcmcl) != 1:
        raise AssertionError("reader must keep the trace at its sole LCMCL call")

    forbidden_analysis = re.compile(
        r"\b(?:gate|pareto|ratio|dominates?|tradeoff|rank1|rank2|alpha|omega|"
        r"relax\w*|damp\w*|empir\w*|calibrat\w*|cutoff|tolerance)\b",
        re.IGNORECASE,
    )
    if forbidden_analysis.search(executable):
        raise AssertionError("raw reader contains classification or empirical logic")
    for declaration in (
        "integer, parameter :: expected_states=10",
        "integer, parameter :: expected_pairs=9",
        "integer, parameter :: expected_snapshots=3",
        "integer, parameter :: expected_groups=370",
        "integer, parameter :: expected_regions=8",
        "integer, parameter :: expected_unknowns=14",
        "integer, parameter :: expected_active_cells=24",
        "real(real32), allocatable :: volume_c(:),volume_p(:)",
        "real(real32), allocatable :: phi_c(:),phi_p(:)",
        "real(real32), allocatable :: leak_c(:),leak_p(:)",
        "real(real64) :: value_c,value_p,weight",
    ):
        if declaration not in compact:
            raise AssertionError(f"reader precision/dimension declaration differs: {declaration}")
    for token in (
        "trajectory_residuals.tsv",
        "spot-r-rho",
        "spot-r-leak",
        "spot-r-phi",
        "es25.17e3",
        "z16.16",
        "real64_bits(data%stored) /= real64_bits(data%rebuilt)",
        "nreg /= expected_regions",
        "nunk /= expected_unknowns",
        "snapshot_active_cells /= expected_regions",
        "active_cells /= expected_active_cells",
    ):
        if token not in compact:
            raise AssertionError(f"reader lacks required exact-output token {token}")

    require_order(
        compact,
        (
            "leak_delta=0.0_real64",
            "leak_scale_c=0.0_real64",
            "leak_scale_p=0.0_real64",
            "dot_cp=0.0_real64",
            "norm_c2=0.0_real64",
            "norm_p2=0.0_real64",
            "active_cells=0",
            "do isnap=1,nsnap_c",
            "do igr=1,expected_groups leak_delta=max(leak_delta, abs(dble(leak_c(igr))-dble(leak_p(igr))))",
            "leak_scale_c=max(leak_scale_c,abs(dble(leak_c(igr))))",
            "leak_scale_p=max(leak_scale_p,abs(dble(leak_p(igr))))",
            "do igr=1,expected_groups call require_list_item",
            "weight=dble(volume_c(ireg))",
            "value_c=dble(phi_c(iunk))",
            "value_p=dble(phi_p(iunk))",
            "dot_cp=dot_cp+weight*value_c*value_p",
            "norm_c2=norm_c2+weight*value_c*value_c",
            "norm_p2=norm_p2+weight*value_p*value_p",
            "scale_c=dot_cp/norm_p2",
            "residual2=0.0_real64",
            "do isnap=1,nsnap_c",
            "residual2=residual2+dble(volume_c(ireg))* (value_c-scale_c*value_p)**2",
            "leak_scale=max(leak_scale_c,leak_scale_p)",
            "r_leak=leak_delta/leak_scale",
            "r_rho=abs(1.0_real64/k_c-1.0_real64/k_p)",
            "r_phi=sqrt(residual2/norm_c2)",
        ),
        "reader SPOCONV kernel",
    )


def spoconv_source_contract(path: Path) -> None:
    require_regular(path, "SPOCONV source")
    source = path.read_text(encoding="ascii", errors="strict")
    compact = compact_fortran(source)
    one(
        r"^\s*subroutine\s+SPOCONV\s*\(",
        executable_fortran(source),
        "SPOCONV subroutine",
        re.IGNORECASE | re.MULTILINE,
    )
    require_order(
        compact,
        (
            "leak_delta=0.0d0",
            "leak_scale_c=0.0d0",
            "leak_scale_p=0.0d0",
            "dot_cp=0.0d0",
            "norm_c2=0.0d0",
            "norm_p2=0.0d0",
            "active_cells=0",
            "do isnap=1,nsnap_c",
            "do igr=1,expected_groups leak_delta=max(leak_delta, abs(dble(leak_c(igr))-dble(leak_p(igr))))",
            "weight=dble(volume_c(ireg))",
            "value_c=dble(phi_c(iunk))",
            "value_p=dble(phi_p(iunk))",
            "dot_cp=dot_cp+weight*value_c*value_p",
            "norm_c2=norm_c2+weight*value_c*value_c",
            "norm_p2=norm_p2+weight*value_p*value_p",
            "scale_c=dot_cp/norm_p2",
            "residual2=0.0d0",
            "do isnap=1,nsnap_c",
            "residual2=residual2+dble(volume_c(ireg))* (value_c-scale_c*value_p)**2",
            "leak_scale=max(leak_scale_c,leak_scale_p)",
            "r_leak=leak_delta/leak_scale",
            "r_rho=abs(1.0d0/k_c-1.0d0/k_p)",
            "r_phi=sqrt(residual2/norm_c2)",
            "call lcmput(kentry(1),'spot-r-rho',1,4,r_rho)",
            "call lcmput(kentry(1),'spot-r-leak',1,4,r_leak)",
            "call lcmput(kentry(1),'spot-r-phi',1,4,r_phi)",
        ),
        "frozen SPOCONV kernel",
    )


def reader_binary_contract(path: Path) -> None:
    require_regular(path, "raw trajectory reader executable", executable=True)
    result = subprocess.run(
        ["nm", str(path)],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if not re.search(r"lcmop", result.stdout, re.IGNORECASE):
        raise AssertionError("reader binary has no Ganlib LCMOP symbol")
    if re.search(
        r"spoleak|spoproj|spoconv|spofsrc|spofchk|spotreffs|"
        r"spot_leakage|\bdragon\b",
        result.stdout,
        re.IGNORECASE,
    ):
        raise AssertionError("reader binary contains a forbidden SPOT/Dragon symbol")


def bits_of(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def exact_float(decimal: str, hexadecimal: str, label: str) -> ExactFloat:
    stripped = decimal.strip()
    if not NUMBER.fullmatch(stripped):
        raise AssertionError(f"{label}: invalid decimal {decimal!r}")
    value = float(stripped.replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise AssertionError(f"{label}: non-finite decimal")
    if not HEX64.fullmatch(hexadecimal):
        raise AssertionError(f"{label}: noncanonical binary64 hex")
    bits = bits_of(value)
    if f"{bits:016X}" != hexadecimal:
        raise AssertionError(f"{label}: decimal does not round-trip to its hex bits")
    return ExactFloat(decimal, value, bits, hexadecimal)


def require_same_bits(actual: float, expected: ExactFloat, label: str) -> None:
    if bits_of(actual) != expected.bits:
        raise AssertionError(f"{label}: primitive formula differs in binary64")


def parse_table(raw: bytes, label: str) -> tuple[PairRow, ...]:
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise AssertionError(f"{label}: noncanonical table line endings")
    text = raw.decode("ascii", errors="strict")
    records = list(csv.reader(text.splitlines(), delimiter="\t", strict=True))
    if not records or tuple(records[0]) != TABLE_HEADER:
        raise AssertionError(f"{label}: table header differs")
    if len(records) != EXPECTED_PAIRS + 1:
        raise AssertionError(f"{label}: expected nine reconstructed pairs")
    rows: list[PairRow] = []
    for index, fields in enumerate(records[1:], 1):
        if len(fields) != len(TABLE_HEADER):
            raise AssertionError(f"{label}: row {index} field count differs")
        if not all(re.fullmatch(r"\d+", field) for field in fields[:3]):
            raise AssertionError(f"{label}: invalid integer field at row {index}")
        state_from, state_to, active_cells = map(int, fields[:3])
        if (state_from, state_to) != (index - 1, index):
            raise AssertionError(f"{label}: noncanonical state pair at row {index}")
        if active_cells != EXPECTED_ACTIVE_CELLS:
            raise AssertionError(
                f"{label}: active-cell count {active_cells} is not "
                f"{EXPECTED_ACTIVE_CELLS}"
            )
        parsed: dict[str, ExactFloat] = {}
        cursor = 3
        for name in FLOAT_FIELDS:
            parsed[name] = exact_float(
                fields[cursor], fields[cursor + 1], f"{label} row {index} {name}"
            )
            cursor += 2
        row = PairRow(state_from, state_to, active_cells, parsed)
        validate_pair(row, f"{label} row {index}")
        rows.append(row)
    if len({row.active_cells for row in rows}) != 1:
        raise AssertionError(f"{label}: active-cell count changes by state")
    for previous, current in zip(rows, rows[1:]):
        if previous.fields["k_current"].bits != current.fields["k_previous"].bits:
            raise AssertionError(f"{label}: adjacent eigenvalue chain is broken")
    return tuple(rows)


def validate_pair(row: PairRow, label: str) -> None:
    field = row.fields
    if field["k_current"].value <= 0.0 or field["k_previous"].value <= 0.0:
        raise AssertionError(f"{label}: nonpositive eigenvalue")
    nonnegative = (
        "leak_delta",
        "leak_scale_current",
        "leak_scale_previous",
        "leak_scale",
        "norm_current2",
        "norm_previous2",
        "residual2",
        "stored_r_rho",
        "rebuilt_r_rho",
        "stored_r_leak",
        "rebuilt_r_leak",
        "stored_r_phi",
        "rebuilt_r_phi",
    )
    if any(field[name].value < 0.0 for name in nonnegative):
        raise AssertionError(f"{label}: negative norm, scale, or residual")
    if field["norm_current2"].value <= 0.0 or field["norm_previous2"].value <= 0.0:
        raise AssertionError(f"{label}: zero flux norm")
    require_same_bits(
        max(
            field["leak_scale_current"].value,
            field["leak_scale_previous"].value,
        ),
        field["leak_scale"],
        f"{label} leakage scale",
    )
    require_same_bits(
        field["dot_cp"].value / field["norm_previous2"].value,
        field["scale_current"],
        f"{label} flux scale",
    )
    leak_scale = field["leak_scale"].value
    if leak_scale == 0.0:
        if field["leak_delta"].value != 0.0:
            raise AssertionError(f"{label}: zero leakage scale with nonzero delta")
        rebuilt_leak = 0.0
    else:
        rebuilt_leak = field["leak_delta"].value / leak_scale
    formulas = {
        "rebuilt_r_rho": abs(
            1.0 / field["k_current"].value
            - 1.0 / field["k_previous"].value
        ),
        "rebuilt_r_leak": rebuilt_leak,
        "rebuilt_r_phi": math.sqrt(
            field["residual2"].value / field["norm_current2"].value
        ),
    }
    for name, rebuilt in formulas.items():
        require_same_bits(rebuilt, field[name], f"{label} {name}")
    for component in COMPONENTS:
        stored = field[f"stored_r_{component}"]
        rebuilt = field[f"rebuilt_r_{component}"]
        if stored.bits != rebuilt.bits:
            raise AssertionError(f"{label}: stored/rebuilt {component} bits differ")


def parse_reader_evidence(stdout: bytes, table: bytes, label: str) -> ReaderEvidence:
    rows = parse_table(table, label)
    if not stdout.endswith(b"\n") or b"\r" in stdout:
        raise AssertionError(f"{label}: noncanonical stdout line endings")
    text = stdout.decode("ascii", errors="strict")
    lines = text.splitlines()
    if len(lines) != EXPECTED_PAIRS + 2:
        raise AssertionError(f"{label}: stdout record census differs")
    if lines[0] != "RAWTRAJECTORY DIMS 10 9 3 370":
        raise AssertionError(f"{label}: stdout dimensions differ")
    if lines[-1] != "RAWTRAJECTORY COMPLETE":
        raise AssertionError(f"{label}: missing completion record")
    table_lines = table.decode("ascii", errors="strict").splitlines()[1:]
    expected_rows = [f"RAWTRAJECTORY ROW\t{line}" for line in table_lines]
    if lines[1:-1] != expected_rows:
        raise AssertionError(f"{label}: stdout rows differ from the table")
    return ReaderEvidence(rows, stdout, table)


def run_reader(verifier: Path, trace: Path, output: Path, label: str) -> ReaderEvidence:
    output.mkdir()
    verifier_path = verifier.resolve(strict=True)
    trace_path = trace.resolve(strict=True)
    output_path = output.resolve(strict=True)
    # Ganlib's legacy LCMOP character interface accepts at most 72 filename
    # bytes.  Keep the trace read-only in its own directory and pass only its
    # basename; resolving the full evidence path here would truncate it before
    # the XSM open.  The output path is handled by ordinary Fortran I/O and is
    # not subject to that Ganlib interface limit.
    try:
        trace_name = trace_path.name.encode("ascii", errors="strict")
    except UnicodeEncodeError as exc:
        raise AssertionError(f"{label}: trace basename is not ASCII") from exc
    if not trace_name or len(trace_name) > 72:
        raise AssertionError(f"{label}: trace basename exceeds Ganlib's limit")
    completed = subprocess.run(
        [str(verifier_path), trace_path.name, str(output_path)],
        cwd=trace_path.parent,
        check=False,
        capture_output=True,
        timeout=600,
    )
    if completed.returncode != 0:
        raise AssertionError(
            f"{label}: reader failed ({completed.returncode}): "
            f"{completed.stderr.decode(errors='replace')}"
        )
    if completed.stderr:
        raise AssertionError(f"{label}: reader wrote to stderr")
    names = {entry.name for entry in output.iterdir()}
    if names != {TABLE_NAME}:
        raise AssertionError(f"{label}: reader output census differs")
    table_path = output / TABLE_NAME
    require_regular(table_path, f"{label} table")
    return parse_reader_evidence(completed.stdout, table_path.read_bytes(), label)


def format_float(value: float) -> str:
    if not math.isfinite(value):
        raise AssertionError("derived value is non-finite")
    result = format(value, ".17e")
    if bits_of(float(result)) != bits_of(value):
        raise AssertionError("derived decimal does not round-trip in binary64")
    return result


def pareto_relation(rank1: Iterable[float], rank2: Iterable[float]) -> str:
    left = tuple(rank1)
    right = tuple(rank2)
    if not left or len(left) != len(right):
        raise AssertionError("invalid Pareto vectors")
    rank1_no_worse = all(a <= b for a, b in zip(left, right))
    rank2_no_worse = all(b <= a for a, b in zip(left, right))
    if rank1_no_worse and rank2_no_worse:
        return "EQUAL"
    if rank2_no_worse:
        return "IMPROVES"
    if rank1_no_worse:
        return "WORSE"
    return "TRADEOFF"


def pareto_label(
    rank1: Iterable[float], rank2: Iterable[float], *, scope: str
) -> str:
    relation = pareto_relation(rank1, rank2)
    if scope == "full-window":
        labels = {
            "IMPROVES": "RANK2-TRAJECTORY-PARETO-IMPROVES",
            "EQUAL": "RANK2-TRAJECTORY-EQUAL",
            "WORSE": "RANK2-TRAJECTORY-PARETO-WORSE",
            "TRADEOFF": "RANK2-TRAJECTORY-TRADEOFF",
        }
    elif scope == "x9":
        labels = {
            "IMPROVES": "RANK2-X9-PARETO-IMPROVES",
            "EQUAL": "RANK2-X9-EQUAL",
            "WORSE": "RANK2-X9-PARETO-WORSE",
            "TRADEOFF": "RANK2-X9-TRADEOFF",
        }
    else:
        raise AssertionError(f"unsupported Pareto scope: {scope}")
    return labels[relation]


def gate_hitting_time(bits: list[int]) -> str:
    return next(
        (str(index) for index, bit in enumerate(bits, 1) if bit),
        RIGHT_CENSORED,
    )


def build_publication(
    rank1: tuple[PairRow, ...], rank2: tuple[PairRow, ...]
) -> tuple[bytes, bytes, str, str]:
    if len(rank1) != EXPECTED_PAIRS or len(rank2) != EXPECTED_PAIRS:
        raise AssertionError("publication requires exactly eighteen vectors")
    rows: list[list[str]] = []
    rank1_bits: list[int] = []
    rank2_bits: list[int] = []
    flat1: list[float] = []
    flat2: list[float] = []
    for state, (left, right) in enumerate(zip(rank1, rank2), 1):
        if left.state_to != state or right.state_to != state:
            raise AssertionError("publication state order differs")
        vector1 = left.vector()
        vector2 = right.vector()
        flat1.extend(vector1)
        flat2.extend(vector2)
        deltas = tuple(b - a for a, b in zip(vector1, vector2))
        ratios = tuple(None if a == 0.0 else b / a for a, b in zip(vector1, vector2))
        maximum1 = max(vector1)
        maximum2 = max(vector2)
        gate1 = int(maximum1 <= GATE)
        gate2 = int(maximum2 <= GATE)
        state_relation = pareto_relation(vector1, vector2)
        if state_relation not in RELATIONS:
            raise AssertionError("internal state relation failure")
        rank1_bits.append(gate1)
        rank2_bits.append(gate2)
        rows.append(
            [
                str(state),
                *(format_float(value) for value in vector1),
                *(format_float(value) for value in vector2),
                *(format_float(value) for value in deltas),
                *("NA" if value is None else format_float(value) for value in ratios),
                format_float(maximum1),
                format_float(maximum2),
                str(gate1),
                str(gate2),
                state_relation,
            ]
        )
    full_pareto = pareto_label(flat1, flat2, scope="full-window")
    x9_pareto = pareto_label(
        rank1[-1].vector(), rank2[-1].vector(), scope="x9"
    )
    if full_pareto not in PARETO_LABELS or x9_pareto not in PARETO_LABELS:
        raise AssertionError("internal Pareto label failure")
    comparison = encode_tsv(COMPARISON_HEADER, rows)
    summary = encode_tsv(
        SUMMARY_HEADER,
        [[
            format_float(GATE),
            f"{bits_of(GATE):016X}",
            "".join(str(bit) for bit in rank1_bits),
            "".join(str(bit) for bit in rank2_bits),
            gate_hitting_time(rank1_bits),
            gate_hitting_time(rank2_bits),
            WINDOW_COMPLETE,
            full_pareto,
            x9_pareto,
        ]],
    )
    return comparison, summary, full_pareto, x9_pareto


def encode_tsv(header: tuple[str, ...], rows: list[list[str]]) -> bytes:
    lines = ["\t".join(header)]
    for row in rows:
        if len(row) != len(header):
            raise AssertionError("internal TSV field-count failure")
        if any("\t" in value or "\n" in value or "\r" in value for value in row):
            raise AssertionError("internal TSV field contains a delimiter")
        lines.append("\t".join(row))
    return ("\n".join(lines) + "\n").encode("ascii")


def audit_contract(
    args: argparse.Namespace,
    *,
    runner: Callable[[Path, Path, Path, str], ReaderEvidence] = run_reader,
) -> tuple[str, str]:
    protocol_contract(args.protocol, args.protocol_lock)
    reader_source_contract(args.source)
    spoconv_source_contract(args.spoconv_source)
    reader_binary_contract(args.verifier)
    traces = {
        "rank1_a": args.rank1_a,
        "rank1_b": args.rank1_b,
        "rank2_a": args.rank2_a,
        "rank2_b": args.rank2_b,
    }
    for label, path in traces.items():
        require_regular(path, label)
    byte_identical(args.rank1_a, args.rank1_b, "rank-1 trace")
    byte_identical(args.rank2_a, args.rank2_b, "rank-2 trace")
    if args.output.exists() or args.output.is_symlink():
        raise AssertionError("publication output path already exists")
    protected = (args.rank1_a, args.rank1_b, args.rank2_a, args.rank2_b)
    before = tuple(sha256(path) for path in protected)
    with tempfile.TemporaryDirectory(prefix="spot-raw-trajectory-") as temporary:
        root = Path(temporary)
        evidence = {
            label: runner(args.verifier, path, root / label, label)
            for label, path in traces.items()
        }
        if sum(len(item.rows) for item in evidence.values()) != 36:
            raise AssertionError("reader did not complete all 36 reconstructions")
        for rank in ("rank1", "rank2"):
            left = evidence[f"{rank}_a"]
            right = evidence[f"{rank}_b"]
            if left.stdout != right.stdout or left.table != right.table:
                raise AssertionError(f"{rank} reader A/B evidence differs bytewise")
        after = tuple(sha256(path) for path in protected)
        if before != after:
            raise AssertionError("a trace changed during read-only reconstruction")
        comparison, summary, full_pareto, x9_pareto = build_publication(
            evidence["rank1_a"].rows,
            evidence["rank2_a"].rows,
        )
        args.output.mkdir()
        for label, item in evidence.items():
            (args.output / f"{label}.stdout").write_bytes(item.stdout)
            (args.output / f"{label}.tsv").write_bytes(item.table)
        (args.output / "trajectory_comparison.tsv").write_bytes(comparison)
        (args.output / "trajectory_summary.tsv").write_bytes(summary)
    return full_pareto, x9_pareto


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(
        description="read-only bit-exact audit of four trajectory traces"
    )
    result.add_argument("--static-only", action="store_true")
    result.add_argument("--source", type=Path)
    result.add_argument("--spoconv-source", type=Path)
    result.add_argument("--protocol", type=Path)
    result.add_argument("--protocol-lock", type=Path)
    result.add_argument("--verifier", type=Path)
    result.add_argument("--rank1-a", type=Path)
    result.add_argument("--rank1-b", type=Path)
    result.add_argument("--rank2-a", type=Path)
    result.add_argument("--rank2-b", type=Path)
    result.add_argument("--output", type=Path)
    return result


def main() -> int:
    args = parser().parse_args()
    static_required = ("source", "spoconv_source", "protocol", "protocol_lock")
    missing_static = [name for name in static_required if getattr(args, name) is None]
    if missing_static:
        raise SystemExit(f"missing static arguments: {', '.join(missing_static)}")
    if args.static_only:
        protocol_contract(args.protocol, args.protocol_lock)
        reader_source_contract(args.source)
        spoconv_source_contract(args.spoconv_source)
        print("RAW-XSM-TRAJECTORY-STATIC PASS")
        return 0
    live_required = (
        "verifier",
        "rank1_a",
        "rank1_b",
        "rank2_a",
        "rank2_b",
        "output",
    )
    missing_live = [name for name in live_required if getattr(args, name) is None]
    if missing_live:
        raise SystemExit(f"missing live arguments: {', '.join(missing_live)}")
    full_pareto, x9_pareto = audit_contract(args)
    print(
        "RAW-XSM-TRAJECTORY PASS: reconstructions=36 vectors=18 deltas=27 "
        f"gate={format_float(GATE)} full={full_pareto} x9={x9_pareto}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
