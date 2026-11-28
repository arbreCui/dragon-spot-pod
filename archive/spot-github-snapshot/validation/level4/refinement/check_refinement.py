#!/usr/bin/env python3
"""Independent checker for the frozen Level-4 SPOD refinement study.

The checker consumes only the deterministic study ledger described by
``protocol.md``.  Structural or provenance defects are rejected.  A complete
study that fails a frozen scientific gate is still a valid study and is
reported as ``UNRESOLVED``.
"""

from __future__ import annotations

from array import array
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import csv
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
from typing import Iterator, Mapping, Sequence


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
EQUATION_LIMIT = 5.0e-4
NGROUP = 370
NREGION = 8


class EvidenceError(RuntimeError):
    """The supplied study is incomplete, malformed, or not self-contained."""


@dataclass(frozen=True)
class Case:
    case_no: int
    case_id: str
    nsnapshot: int
    rank: int
    split: int
    sn: int
    epsilon: float

    @property
    def nfloor(self) -> int:
        return 3 * self.split


@dataclass(frozen=True)
class ArmResult:
    case: Case
    k: float
    global_balance: float
    full_group_diagnostic: float
    modal_balance: float
    radial_balance: float
    phi_min: float
    phi_ratio: float
    nonpositive: int
    fission_fractions: tuple[float, float, float]
    actual_rank_min: int
    actual_rank_max: int
    actual_snapshot_count: int
    equation_pass: bool


@dataclass
class FluxField:
    case: Case
    volumes: array
    phi: array

    @property
    def ncell(self) -> int:
        return self.case.nfloor * NREGION


@dataclass(frozen=True)
class Distance:
    drho: float
    dphi: float
    df: float

    def add(self, other: "Distance") -> "Distance":
        return Distance(
            self.drho + other.drho,
            self.dphi + other.dphi,
            self.df + other.df,
        )

    def componentwise_le(self, other: "Distance") -> bool:
        return (
            self.drho <= other.drho
            and self.dphi <= other.dphi
            and self.df <= other.df
        )

    def as_dict(self) -> dict[str, float]:
        return {"drho": self.drho, "dphi": self.dphi, "df": self.df}


EXPECTED_CASES = (
    Case(1, "s3_e0_m20_s8_r3", 3, 3, 20, 8, 5.0e-7),
    Case(2, "s3_e1_m20_s8_r3", 3, 3, 20, 8, 2.5e-7),
    Case(3, "s3_e2_m20_s8_r3", 3, 3, 20, 8, 1.25e-7),
    Case(4, "s3_e2_m10_s8_r3", 3, 3, 10, 8, 1.25e-7),
    Case(5, "s3_e2_m40_s8_r3", 3, 3, 40, 8, 1.25e-7),
    Case(6, "s3_e2_m40_s4_r3", 3, 3, 40, 4, 1.25e-7),
    Case(7, "s3_e2_m40_s12_r3", 3, 3, 40, 12, 1.25e-7),
    Case(8, "s3_e2_m40_s12_r1", 3, 1, 40, 12, 1.25e-7),
    Case(9, "s3_e2_m40_s12_r2", 3, 2, 40, 12, 1.25e-7),
    Case(10, "s5_e2_m40_s12_r3", 5, 3, 40, 12, 1.25e-7),
    Case(11, "s5_e2_m40_s12_r5", 5, 5, 40, 12, 1.25e-7),
)


def _require_regular(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise EvidenceError(f"required regular file is absent: {path}")


def _read_canonical_text(path: Path) -> str:
    _require_regular(path)
    data = path.read_bytes()
    if not data or data[-1:] != b"\n" or b"\r" in data or b"\x00" in data:
        raise EvidenceError(f"non-canonical text file: {path}")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise EvidenceError(f"non-UTF-8 text file: {path}") from exc


def reject_external_paths(study_dir: Path) -> None:
    """Reject any path that could expose an external comparison to this run."""

    forbidden = ("open" + "mc", "state" + "point", "refer" + "ence")
    for root, dirs, files in os.walk(study_dir, followlinks=False):
        root_path = Path(root)
        for name in (*dirs, *files):
            relative = (root_path / name).relative_to(study_dir)
            lowered = relative.as_posix().lower()
            if any(token in lowered for token in forbidden):
                raise EvidenceError("study contains a forbidden external-result path")


def _canonical_int(token: str, description: str) -> int:
    if not re.fullmatch(r"0|[1-9]\d*", token):
        raise EvidenceError(f"invalid integer for {description}: {token!r}")
    return int(token)


def _finite_float(token: str, description: str) -> float:
    if not re.fullmatch(NUMBER, token):
        raise EvidenceError(f"invalid real for {description}: {token!r}")
    try:
        value = float(token.replace("D", "E").replace("d", "e"))
    except ValueError as exc:
        raise EvidenceError(f"invalid real for {description}: {token!r}") from exc
    if not math.isfinite(value):
        raise EvidenceError(f"non-finite real for {description}")
    return value


def _printed_decimal_interval(token: str, description: str) -> tuple[Fraction, Fraction]:
    """Return the exact printed value and its decimal round-to-nearest radius."""

    if not re.fullmatch(NUMBER, token):
        raise EvidenceError(f"invalid real for {description}: {token!r}")
    canonical = token.replace("D", "E").replace("d", "e")
    try:
        exact = Fraction(Decimal(canonical))
    except (InvalidOperation, ValueError) as exc:
        raise EvidenceError(f"invalid decimal for {description}: {token!r}") from exc
    mantissa, marker, exponent_token = canonical.lower().partition("e")
    exponent = int(exponent_token) if marker else 0
    unsigned = mantissa.lstrip("+-")
    fractional_digits = len(unsigned.partition(".")[2])
    place = exponent - fractional_digits
    if place >= 0:
        step = Fraction(10**place)
    else:
        step = Fraction(1, 10 ** (-place))
    return exact, step / 2


def _f32(token: str, description: str) -> float:
    value = _finite_float(token, description)
    try:
        rounded = struct.unpack("f", struct.pack("f", value))[0]
    except OverflowError as exc:
        raise EvidenceError(f"REAL32 overflow for {description}") from exc
    if not math.isfinite(rounded):
        raise EvidenceError(f"non-finite REAL32 for {description}")
    return rounded


def _as_f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def _as_echo_real(value: float) -> float:
    return float(f"{_as_f32(value):.6e}")


def _f32_spacing(value: float) -> float:
    """Return Fortran SPACING for a positive finite archived REAL32."""

    rounded = _as_f32(value)
    if rounded <= 0.0 or not math.isfinite(rounded):
        raise EvidenceError("REAL32 spacing requires a positive finite value")
    bits = struct.unpack("I", struct.pack("f", rounded))[0]
    successor = struct.unpack("f", struct.pack("I", bits + 1))[0]
    return float(successor) - float(rounded)


def read_cases(path: Path) -> list[Case]:
    text = _read_canonical_text(path)
    rows = text.splitlines()
    expected_header = "case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon"
    if not rows or rows[0] != expected_header:
        raise EvidenceError("cases.tsv has an unexpected header")
    parsed: list[Case] = []
    for line_no, line in enumerate(rows[1:], 2):
        columns = line.split("\t")
        if len(columns) != 7:
            raise EvidenceError(f"cases.tsv line {line_no} has wrong arity")
        case_no = _canonical_int(columns[0], "case number")
        case_id = columns[1]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", case_id):
            raise EvidenceError(f"invalid case id on line {line_no}")
        parsed.append(
            Case(
                case_no,
                case_id,
                _canonical_int(columns[2], "snapshot count"),
                _canonical_int(columns[3], "rank"),
                _canonical_int(columns[4], "split"),
                _canonical_int(columns[5], "SN order"),
                _finite_float(columns[6], "axial epsilon"),
            )
        )
    if len(parsed) != len(EXPECTED_CASES):
        raise EvidenceError("cases.tsv must contain exactly eleven arms")
    for found, expected in zip(parsed, EXPECTED_CASES):
        if found != expected:
            raise EvidenceError(
                f"case {found.case_no} differs from frozen protocol: {found}"
            )
    return parsed


def runtime_records(text: str) -> list[tuple[str, int]]:
    records: list[tuple[int, str, int]] = []
    previous_echo = False
    offset = 0
    for line in text.splitlines(keepends=True):
        match = re.match(r"^\s*>\|(.*?)\|>(\d+)\s*$", line)
        if not match:
            previous_echo = False
            offset += len(line)
            continue
        payload = match.group(1).strip()
        source_line = int(match.group(2))
        if previous_echo and records[-1][0] == source_line:
            old_line, old_payload, old_offset = records[-1]
            records[-1] = (old_line, f"{old_payload} {payload}".strip(), old_offset)
        else:
            records.append((source_line, payload, offset))
        previous_echo = True
        offset += len(line)
    return [(payload, position) for _, payload, position in records]


def _one_runtime(
    records: Sequence[tuple[str, int]], pattern: str, description: str
) -> tuple[re.Match[str], int]:
    compiled = re.compile(pattern)
    matches = [
        (match, position)
        for payload, position in records
        if (match := compiled.fullmatch(payload))
    ]
    if len(matches) != 1:
        raise EvidenceError(f"expected one {description}, found {len(matches)}")
    return matches[0]


def _one_direct(text: str, pattern: str, description: str) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    if len(matches) != 1:
        raise EvidenceError(f"expected one {description}, found {len(matches)}")
    return matches[0]


OUTER_TERMINAL = re.compile(
    rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=[ \t]*(\d+) "
    rf"MAXOUT=[ \t]*(\d+) KEFF=[ \t]*({NUMBER}) EEXT=[ \t]*({NUMBER}) "
    rf"EPSOUT=[ \t]*({NUMBER}) EUNK=[ \t]*({NUMBER}) "
    rf"EPSUNK=[ \t]*({NUMBER}) EUNK-VALID=(\d+)[ \t]*$",
    re.MULTILINE,
)
INNER_TERMINAL = re.compile(
    rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=[ \t]*(\d+) "
    rf"MAXINR=[ \t]*(\d+) EINR=[ \t]*({NUMBER}) "
    rf"EPSINR=[ \t]*({NUMBER}) IGDEB=[ \t]*(\d+) "
    rf"STATE=(\d+) NGRP=[ \t]*(\d+)[ \t]*$",
    re.MULTILINE,
)


def parse_arm_log(path: Path, case: Case) -> ArmResult:
    text = _read_canonical_text(path)
    records = runtime_records(text)

    lowered = text.lower()
    for marker in ("xabort", "kernel error", "convergence not reached", "flu2dr-diag"):
        if marker in lowered:
            raise EvidenceError(f"{case.case_id} contains a failure marker")
    for line in text.splitlines():
        if "warning" in line.lower() and line.strip().lower() != (
            "check for warning in listing"
        ):
            raise EvidenceError(f"{case.case_id} contains a warning")
    for module in ("SPOLEAK:", "SPOFSRC:", "SPOPROJ:", "SPOCONV:"):
        if re.search(
            rf"^->@BEGIN MODULE : {re.escape(module)}[ \t]*$", text, re.MULTILINE
        ):
            raise EvidenceError(f"{case.case_id} executed a feedback module")

    config, config_pos = _one_runtime(
        records,
        rf"L4-ARM-CONFIG\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+"
        rf"(\d+)\s+({NUMBER})",
        "arm configuration",
    )
    config_values = tuple(int(value) for value in config.groups()[:5])
    if config_values != (
        case.case_no,
        case.nsnapshot,
        case.rank,
        case.split,
        case.sn,
    ) or _finite_float(config.group(6), "executed epsilon") != case.epsilon:
        raise EvidenceError(f"{case.case_id} executed configuration differs")

    begin, begin_pos = _one_runtime(
        records, r"L4-ARM-BEGIN\s+(\d+)", "arm begin marker"
    )
    end, end_pos = _one_runtime(records, r"L4-ARM-END\s+(\d+)", "arm end marker")
    complete, complete_pos = _one_runtime(
        records, r"L4-ARM-COMPLETE\s+(\d+)", "arm completion marker"
    )
    if tuple(int(match.group(1)) for match in (begin, end, complete)) != (
        case.case_no,
        case.case_no,
        case.case_no,
    ):
        raise EvidenceError(f"{case.case_id} has mismatched arm markers")

    source_audit, source_pos = _one_runtime(
        records, r"SPOD-FINAL-SOURCE-AUDIT\s+1", "final-state source audit"
    )
    del source_audit
    metrics, metrics_pos = _one_runtime(
        records,
        rf"L4-ARM-METRICS\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s+(\d+)",
        "arm metrics",
    )
    k, gbal, gbalmax, mbal, phmin, phrat = (
        _finite_float(value, "arm metric") for value in metrics.groups()[:6]
    )
    nnon = int(metrics.group(7))

    flu_begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
    )
    flu_ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE)
    )
    outer = list(OUTER_TERMINAL.finditer(text))
    inner = list(INNER_TERMINAL.finditer(text))
    if tuple(map(len, (flu_begins, flu_ends, outer, inner))) != (1, 1, 1, 1):
        raise EvidenceError(f"{case.case_id} lacks one strict axial FLU terminal")
    if len(re.findall(r"FLU2DR-TERM", text, re.IGNORECASE)) != 2:
        raise EvidenceError(f"{case.case_id} contains an extra FLU terminal record")
    if not (
        config_pos
        < begin_pos
        < flu_begins[0].start()
        < outer[0].start()
        < inner[0].start()
        < flu_ends[0].end()
        < source_pos
        < metrics_pos
        < end_pos
        < complete_pos
    ):
        raise EvidenceError(f"{case.case_id} has invalid execution ordering")

    out = outer[0].groups()
    inn = inner[0].groups()
    out_iter, maxout = int(out[0]), int(out[1])
    terminal_k = _finite_float(out[2], "terminal k")
    eext, epsout, eunk, epsunk = (
        _finite_float(value, "outer terminal value") for value in out[3:7]
    )
    eunk_valid = int(out[7])
    inner_iter, maxinr = int(inn[0]), int(inn[1])
    einr, epsinr = (
        _finite_float(value, "inner terminal value") for value in inn[2:4]
    )
    igdeb, state, groups = map(int, inn[4:7])
    expected_eps = _as_f32(case.epsilon)
    if (
        maxout != 500
        or not 2 <= out_iter <= maxout
        or maxinr != 740
        or not 1 <= inner_iter <= maxinr
        or eunk_valid != 1
        or igdeb != 371
        or state != 1
        or groups != NGROUP
        or any(_as_f32(value) != expected_eps for value in (epsout, epsunk, epsinr))
        or eext > epsout
        or eunk > epsunk
        or einr > epsinr
    ):
        raise EvidenceError(f"{case.case_id} has a non-strict FLU terminal")
    if _as_echo_real(terminal_k) != k:
        raise EvidenceError(f"{case.case_id} terminal and metric k differ")

    normal_ends = list(
        re.finditer(
            r"^[ \t]*normal end of execution for dragon 5\b",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
    )
    if len(normal_ends) != 1 or complete_pos >= normal_ends[0].start():
        raise EvidenceError(f"{case.case_id} is truncated")

    rank_match = _one_direct(
        text,
        r"^ SPOASM: modal ranks across\s+(\d+)\s+groups:\s+"
        r"min=\s*(\d+), max=\s*(\d+)\s+\(snapshot count=\s*(\d+)\)\s*$",
        "actual rank record",
    )
    rank_groups, rank_min, rank_max, rank_snapshots = map(int, rank_match.groups())
    if rank_groups != NGROUP:
        raise EvidenceError(f"{case.case_id} has wrong rank group count")

    radial_match = _one_direct(
        text,
        rf"^ SPOASM: max normalized radial balance=\s*({NUMBER})\s*$",
        "offline radial balance",
    )
    radial = _finite_float(radial_match.group(1), "offline radial balance")

    rate_match = _one_direct(
        text,
        r"^SPORATE NU-FISSION-FRACTIONS\s+(.+?)\s*$",
        "snapshot-indexed fission fractions",
    )
    rate_tokens = rate_match.group(1).split()
    if len(rate_tokens) != case.nsnapshot:
        raise EvidenceError(f"{case.case_id} has the wrong SPORATE arity")
    rates = tuple(_finite_float(value, "fission fraction") for value in rate_tokens)
    printed = tuple(
        _printed_decimal_interval(value, "fission fraction") for value in rate_tokens
    )
    if case.nsnapshot == 3:
        fractions = rates
        physical_printed = printed
    else:
        if rates[1] != 0.0 or rates[3] != 0.0:
            raise EvidenceError(
                f"{case.case_id} assigns production to held-out-only snapshots"
            )
        fractions = (rates[0], rates[2], rates[4])
        physical_printed = (printed[0], printed[2], printed[4])
    exact_sum = sum((value for value, _ in physical_printed), Fraction(0))
    rounding_radius = sum((radius for _, radius in physical_printed), Fraction(0))
    if (
        any(value <= 0.0 for value in fractions)
        or abs(exact_sum - 1) > rounding_radius
    ):
        raise EvidenceError(f"{case.case_id} has invalid fission fractions")
    if not metrics_pos < rate_match.start() < end_pos:
        raise EvidenceError(f"{case.case_id} fission fractions are mis-scoped")

    nonnegative = (gbal, gbalmax, mbal, radial)
    if terminal_k <= 0.0 or k <= 0.0 or any(value < 0.0 for value in nonnegative):
        raise EvidenceError(f"{case.case_id} has invalid physical metrics")
    equation_pass = (
        gbal <= EQUATION_LIMIT
        and mbal <= EQUATION_LIMIT
        and radial <= EQUATION_LIMIT
        and phmin > 0.0
        and phrat > 0.0
        and nnon == 0
        and rank_min == case.rank
        and rank_max == case.rank
        and rank_snapshots == case.nsnapshot
    )
    return ArmResult(
        case,
        terminal_k,
        gbal,
        gbalmax,
        mbal,
        radial,
        phmin,
        phrat,
        nnon,
        fractions,  # type: ignore[arg-type]
        rank_min,
        rank_max,
        rank_snapshots,
        equation_pass,
    )


def read_flux_tsv(
    path: Path, case: Case, *, ngroup: int = NGROUP, nregion: int = NREGION
) -> FluxField:
    text = _read_canonical_text(path)
    lines = text.splitlines()
    if not lines or lines[0] != "group\tfloor\tregion\tvolume\tphi":
        raise EvidenceError(f"unexpected flux TSV header: {path}")
    expected_rows = ngroup * case.nfloor * nregion
    if len(lines) != expected_rows + 1:
        raise EvidenceError(
            f"{case.case_id} flux row count is {len(lines)-1}, expected {expected_rows}"
        )
    volumes = array("d", [0.0]) * (case.nfloor * nregion)
    phi = array("d")
    row_index = 0
    for line_no, line in enumerate(lines[1:], 2):
        columns = line.split("\t")
        if len(columns) != 5:
            raise EvidenceError(f"{path} line {line_no} has wrong arity")
        group = row_index // (case.nfloor * nregion) + 1
        within = row_index % (case.nfloor * nregion)
        floor = within // nregion + 1
        region = within % nregion + 1
        if (
            _canonical_int(columns[0], "flux group") != group
            or _canonical_int(columns[1], "flux floor") != floor
            or _canonical_int(columns[2], "flux region") != region
        ):
            raise EvidenceError(f"{path} has a missing, duplicate, or reordered row")
        volume = _f32(columns[3].strip(), "cell volume")
        value = _f32(columns[4].strip(), "scalar flux")
        if volume <= 0.0:
            raise EvidenceError(f"{path} has a nonpositive volume")
        if group == 1:
            volumes[within] = volume
        elif volumes[within] != volume:
            raise EvidenceError(f"{path} volume varies by energy group")
        phi.append(value)
        row_index += 1
    return FluxField(case, volumes, phi)


def validate_raw_against_log(field: FluxField, arm: ArmResult) -> bool:
    if not field.phi:
        raise EvidenceError(f"empty flux field for {field.case.case_id}")
    raw_min = min(field.phi)
    raw_nonpositive = sum(value <= 0.0 for value in field.phi)
    worst_ratio = math.inf
    ncell = field.ncell
    for group in range(NGROUP):
        values = field.phi[group * ncell : (group + 1) * ncell]
        group_scale = max(abs(value) for value in values)
        if group_scale <= 0.0:
            raise EvidenceError(f"zero group flux scale for {field.case.case_id}")
        worst_ratio = min(worst_ratio, min(values) / group_scale)
    if _as_echo_real(raw_min) != arm.phi_min:
        raise EvidenceError(f"{field.case.case_id} raw/log minimum flux mismatch")
    if _as_echo_real(worst_ratio) != arm.phi_ratio:
        raise EvidenceError(f"{field.case.case_id} raw/log flux-ratio mismatch")
    if raw_nonpositive != arm.nonpositive:
        raise EvidenceError(f"{field.case.case_id} raw/log nonpositive count mismatch")
    return raw_nonpositive == 0 and raw_min > 0.0


def _same_mesh_pair(a: FluxField, b: FluxField) -> Iterator[tuple[float, float, float]]:
    if a.case.split != b.case.split or len(a.phi) != len(b.phi):
        raise EvidenceError("same-mesh comparison received unlike meshes")
    if len(a.volumes) != len(b.volumes):
        raise EvidenceError("same-mesh volume dimensions differ")
    if len(a.phi) % a.ncell or len(b.phi) % b.ncell:
        raise EvidenceError("same-mesh flux dimensions are invalid")
    if len(a.phi) // a.ncell != len(b.phi) // b.ncell:
        raise EvidenceError("same-mesh energy-group dimensions differ")
    for va, vb in zip(a.volumes, b.volumes):
        if va != vb:
            raise EvidenceError("same-mesh cell volumes differ")
    ncell = a.ncell
    for index, (pa, pb) in enumerate(zip(a.phi, b.phi)):
        yield a.volumes[index % ncell], pa, pb


def _coarse_fine_pair(
    coarse: FluxField, fine: FluxField
) -> Iterator[tuple[float, float, float]]:
    if fine.case.split != 2 * coarse.case.split:
        raise EvidenceError("mesh comparison is not a strict 2:1 pair")
    if len(coarse.phi) % coarse.ncell or len(fine.phi) % fine.ncell:
        raise EvidenceError("mesh flux dimensions are invalid")
    coarse_groups = len(coarse.phi) // coarse.ncell
    fine_groups = len(fine.phi) // fine.ncell
    if coarse_groups != fine_groups:
        raise EvidenceError("mesh energy-group dimensions differ")
    for group in range(coarse_groups):
        coarse_base = group * coarse.ncell
        fine_base = group * fine.ncell
        for floor in range(coarse.case.nfloor):
            for region in range(NREGION):
                ci = floor * NREGION + region
                fi1 = (2 * floor) * NREGION + region
                fi2 = (2 * floor + 1) * NREGION + region
                vc = coarse.volumes[ci]
                v1 = fine.volumes[fi1]
                v2 = fine.volumes[fi2]
                pair_residual = abs((v1 + v2) - vc)
                pair_bound = 0.5 * (
                    _f32_spacing(vc) + _f32_spacing(v1) + _f32_spacing(v2)
                )
                if pair_residual > pair_bound:
                    raise EvidenceError(
                        "fine mesh fails the archived REAL32 2:1 volume interval"
                    )
                restricted = (
                    v1 * fine.phi[fine_base + fi1]
                    + v2 * fine.phi[fine_base + fi2]
                ) / (v1 + v2)
                yield vc, coarse.phi[coarse_base + ci], restricted


def flux_distance(a: FluxField, b: FluxField) -> float:
    if a.case.split == b.case.split:
        triples = list(_same_mesh_pair(a, b))
    elif b.case.split == 2 * a.case.split:
        triples = list(_coarse_fine_pair(a, b))
    elif a.case.split == 2 * b.case.split:
        triples = [(v, pb, pa) for v, pa, pb in _coarse_fine_pair(b, a)]
    else:
        raise EvidenceError("flux comparison meshes are neither equal nor strict 2:1")
    norm_a = math.fsum(v * abs(pa) for v, pa, _ in triples)
    norm_b = math.fsum(v * abs(pb) for v, _, pb in triples)
    if not (math.isfinite(norm_a) and math.isfinite(norm_b)) or min(norm_a, norm_b) <= 0:
        raise EvidenceError("invalid global scalar-flux norm")
    distance = math.fsum(
        v * abs(pa / norm_a - pb / norm_b) for v, pa, pb in triples
    )
    if not math.isfinite(distance) or distance < 0.0:
        raise EvidenceError("invalid scalar-flux distance")
    return distance


def compare(
    a: str,
    b: str,
    arms: Mapping[str, ArmResult],
    fields: Mapping[str, FluxField],
) -> Distance:
    arm_a, arm_b = arms[a], arms[b]
    drho = abs(1.0 / arm_a.k - 1.0 / arm_b.k)
    dphi = flux_distance(fields[a], fields[b])
    df = max(
        abs(left - right)
        for left, right in zip(arm_a.fission_fractions, arm_b.fission_fractions)
    )
    return Distance(drho, dphi, df)


def _read_locked_rows(path: Path, header: str) -> list[list[str]]:
    text = _read_canonical_text(path)
    lines = text.splitlines()
    if not lines or lines[0] != header:
        raise EvidenceError(f"unexpected TSV header: {path}")
    rows = [line.split("\t") for line in lines[1:]]
    width = len(header.split("\t"))
    if any(len(row) != width for row in rows):
        raise EvidenceError(f"wrong TSV arity: {path}")
    return rows


def read_basis(path: Path) -> dict[int, tuple[tuple[float, ...], tuple[tuple[float, ...], ...]]]:
    rows = _read_locked_rows(path, "group\tregion\tvolume\tb1\tb2\tb3")
    if len(rows) != NGROUP * NREGION:
        raise EvidenceError("basis.tsv has the wrong row count")
    result: dict[int, tuple[tuple[float, ...], tuple[tuple[float, ...], ...]]] = {}
    common_volumes: tuple[float, ...] | None = None
    for group in range(1, NGROUP + 1):
        volumes: list[float] = []
        vectors = [[], [], []]
        for region in range(1, NREGION + 1):
            row = rows[(group - 1) * NREGION + region - 1]
            if (
                _canonical_int(row[0], "basis group") != group
                or _canonical_int(row[1], "basis region") != region
            ):
                raise EvidenceError("basis.tsv has a missing, duplicate, or reordered row")
            volume = _f32(row[2].strip(), "basis volume")
            if volume <= 0.0:
                raise EvidenceError("basis.tsv has a nonpositive volume")
            volumes.append(volume)
            for mode in range(3):
                vectors[mode].append(_f32(row[3 + mode].strip(), "basis value"))
        volume_tuple = tuple(volumes)
        if common_volumes is None:
            common_volumes = volume_tuple
        elif volume_tuple != common_volumes:
            raise EvidenceError("basis volumes vary by energy group")
        result[group] = (volume_tuple, tuple(tuple(vector) for vector in vectors))
    return result


def read_heldout(path: Path) -> dict[tuple[int, int], tuple[float, ...]]:
    rows = _read_locked_rows(path, "snapshot\tgroup\tregion\tphi")
    if len(rows) != 2 * NGROUP * NREGION:
        raise EvidenceError("heldout.tsv has the wrong row count")
    result: dict[tuple[int, int], tuple[float, ...]] = {}
    row_index = 0
    for snapshot in (2, 4):
        for group in range(1, NGROUP + 1):
            values: list[float] = []
            for region in range(1, NREGION + 1):
                row = rows[row_index]
                row_index += 1
                if (
                    _canonical_int(row[0], "held-out snapshot") != snapshot
                    or _canonical_int(row[1], "held-out group") != group
                    or _canonical_int(row[2], "held-out region") != region
                ):
                    raise EvidenceError(
                        "heldout.tsv has a missing, duplicate, or reordered row"
                    )
                value = _f32(row[3].strip(), "held-out flux")
                if value <= 0.0:
                    raise EvidenceError("heldout.tsv has a nonpositive flux")
                values.append(value)
            result[(snapshot, group)] = tuple(values)
    return result


def _fraction(value: float) -> Fraction:
    return Fraction.from_float(value)


def _solve_fraction(matrix: list[list[Fraction]], rhs: list[Fraction]) -> list[Fraction]:
    n = len(rhs)
    augmented = [row[:] + [value] for row, value in zip(matrix, rhs)]
    for column in range(n):
        pivot = next((row for row in range(column, n) if augmented[row][column]), None)
        if pivot is None:
            raise EvidenceError("held-out POD Gram matrix is singular")
        if pivot != column:
            augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        pivot_value = augmented[column][column]
        augmented[column] = [value / pivot_value for value in augmented[column]]
        for row in range(n):
            if row == column:
                continue
            factor = augmented[row][column]
            if factor:
                augmented[row] = [
                    left - factor * right
                    for left, right in zip(augmented[row], augmented[column])
                ]
    return [augmented[row][-1] for row in range(n)]


def heldout_projection(
    basis: Mapping[int, tuple[tuple[float, ...], tuple[tuple[float, ...], ...]]],
    heldout: Mapping[tuple[int, int], tuple[float, ...]],
) -> tuple[dict[str, float], dict[str, dict[str, float]], bool]:
    """Return H1/H2/H3 and every exact archived-field projection error.

    The shape normalization in the protocol cancels from the relative
    projection error.  Exact rational arithmetic on the archived REAL32
    values gives the unique W-orthogonal projector without a cutoff.
    """

    maxima_sq = {1: Fraction(0), 2: Fraction(0), 3: Fraction(0)}
    details: dict[str, dict[str, float]] = {}
    for snapshot in (2, 4):
        for group in range(1, NGROUP + 1):
            volumes_raw, modes_raw = basis[group]
            phi_raw = heldout[(snapshot, group)]
            volumes = [_fraction(value) for value in volumes_raw]
            modes = [[_fraction(value) for value in mode] for mode in modes_raw]
            phi = [_fraction(value) for value in phi_raw]
            norm = sum(v * value * value for v, value in zip(volumes, phi))
            if norm <= 0:
                raise EvidenceError("held-out flux has nonpositive W norm")
            key = f"snapshot{snapshot}_group{group}"
            detail: dict[str, float] = {}
            for rank in (1, 2, 3):
                gram = [
                    [
                        sum(
                            v * modes[a][i] * modes[b][i]
                            for i, v in enumerate(volumes)
                        )
                        for b in range(rank)
                    ]
                    for a in range(rank)
                ]
                projection_rhs = [
                    sum(v * modes[a][i] * phi[i] for i, v in enumerate(volumes))
                    for a in range(rank)
                ]
                coefficients = _solve_fraction(gram, projection_rhs)
                captured = sum(
                    left * right for left, right in zip(projection_rhs, coefficients)
                )
                residual_sq = norm - captured
                if residual_sq < 0:
                    raise EvidenceError("orthogonal projection has negative residual")
                relative_sq = residual_sq / norm
                maxima_sq[rank] = max(maxima_sq[rank], relative_sq)
                detail[f"h{rank}"] = math.sqrt(float(relative_sq))
            details[key] = detail
    nested = maxima_sq[3] <= maxima_sq[2] <= maxima_sq[1]
    maxima = {f"H{rank}": math.sqrt(float(maxima_sq[rank])) for rank in (1, 2, 3)}
    return maxima, details, nested


def decide_status(
    all_arms_pass: bool,
    contractions: Mapping[str, Mapping[str, bool]],
    snapshot_pass: bool,
    heldout_nested: bool,
    rank_admissible: Mapping[int, bool],
) -> tuple[str, int | None]:
    numerical_pass = all(all(values.values()) for values in contractions.values())
    if not (all_arms_pass and numerical_pass and snapshot_pass and heldout_nested):
        return "UNRESOLVED", None
    if rank_admissible.get(1, False):
        return "QUALIFIED", 1
    if rank_admissible.get(2, False):
        return "QUALIFIED", 2
    return "FULL-SPACE-ONLY", 3


def _distance_pass(distance: Distance, envelope: Distance) -> dict[str, bool]:
    return {
        "drho": distance.drho <= envelope.drho,
        "dphi": distance.dphi <= envelope.dphi,
        "df": distance.df <= envelope.df,
    }


def _write_summaries(study_dir: Path, summary: dict[str, object]) -> None:
    json_path = study_dir / "summary.json"
    tsv_path = study_dir / "summary.tsv"
    json_text = json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + "\n"
    json_path.write_text(json_text, encoding="utf-8", newline="\n")

    rows: list[tuple[str, str, str, str, str, str, str]] = []
    comparisons = summary["comparisons"]
    assert isinstance(comparisons, dict)
    for name, raw in comparisons.items():
        assert isinstance(raw, dict)
        rows.append(
            (
                "comparison",
                name,
                f"{raw['drho']:.17e}",
                f"{raw['dphi']:.17e}",
                f"{raw['df']:.17e}",
                "",
                "",
            )
        )
    envelope = summary["envelope"]
    assert isinstance(envelope, dict)
    rows.append(
        (
            "envelope",
            "resolution",
            f"{envelope['drho']:.17e}",
            f"{envelope['dphi']:.17e}",
            f"{envelope['df']:.17e}",
            "",
            str(summary["numerical_contraction_pass"]).lower(),
        )
    )
    contractions = summary["contractions"]
    assert isinstance(contractions, dict)
    for axis, component in contractions.items():
        assert isinstance(component, dict)
        rows.append(
            (
                "contraction",
                axis,
                "",
                "",
                "",
                "",
                str(all(component.values())).lower(),
            )
        )
    rank_summary = summary["rank"]
    assert isinstance(rank_summary, dict)
    for rank_name, raw in rank_summary.items():
        assert isinstance(raw, dict)
        comparison = comparisons[f"rank{rank_name[1:]}_to_full"]
        assert isinstance(comparison, dict)
        rows.append(
            (
                "rank",
                rank_name,
                f"{comparison['drho']:.17e}",
                f"{comparison['dphi']:.17e}",
                f"{comparison['df']:.17e}",
                "",
                str(raw["admissible"]).lower(),
            )
        )
    snapshot_summary = summary["snapshot"]
    assert isinstance(snapshot_summary, dict)
    snapshot_components = snapshot_summary["component_pass"]
    assert isinstance(snapshot_components, dict)
    for name, component in snapshot_components.items():
        assert isinstance(component, dict)
        comparison = comparisons[name]
        assert isinstance(comparison, dict)
        rows.append(
            (
                "snapshot",
                name,
                f"{comparison['drho']:.17e}",
                f"{comparison['dphi']:.17e}",
                f"{comparison['df']:.17e}",
                "",
                str(all(component.values())).lower(),
            )
        )
    heldout = summary["heldout"]
    assert isinstance(heldout, dict)
    maxima = heldout["maxima"]
    assert isinstance(maxima, dict)
    for rank in (1, 2, 3):
        rows.append(
            (
                "heldout",
                f"H{rank}",
                "",
                "",
                "",
                f"{maxima[f'H{rank}']:.17e}",
                str(heldout["nested"]).lower(),
            )
        )
    per_arm = summary["per_arm"]
    assert isinstance(per_arm, dict)
    for case_id, raw in per_arm.items():
        assert isinstance(raw, dict)
        rows.append(
            (
                "arm",
                case_id,
                "",
                "",
                "",
                f"{raw['k']:.17e}",
                str(raw["equation_pass"] and raw["raw_positivity_pass"]).lower(),
            )
        )
    rows.append(
        (
            "status",
            str(summary["status"]),
            "",
            "",
            "",
            "" if summary["selected_rank"] is None else str(summary["selected_rank"]),
            "",
        )
    )
    with tsv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(("section", "name", "drho", "dphi", "df", "value", "passed"))
        writer.writerows(rows)


def check_study(study_dir: Path) -> dict[str, object]:
    study_dir = study_dir.resolve()
    if not study_dir.is_dir():
        raise EvidenceError(f"study directory is absent: {study_dir}")
    reject_external_paths(study_dir)
    cases = read_cases(study_dir / "cases.tsv")

    arms: dict[str, ArmResult] = {}
    fields: dict[str, FluxField] = {}
    raw_positivity: dict[str, bool] = {}
    for case in cases:
        arm_path = study_dir / "arms" / case.case_id / "arm.log"
        raw_path = study_dir / "raw" / f"{case.case_id}.tsv"
        arm = parse_arm_log(arm_path, case)
        field = read_flux_tsv(raw_path, case)
        arms[case.case_id] = arm
        fields[case.case_id] = field
        raw_positivity[case.case_id] = validate_raw_against_log(field, arm)

    comparison_pairs = {
        "solver_coarse": ("s3_e0_m20_s8_r3", "s3_e1_m20_s8_r3"),
        "solver_fine": ("s3_e1_m20_s8_r3", "s3_e2_m20_s8_r3"),
        "mesh_coarse": ("s3_e2_m10_s8_r3", "s3_e2_m20_s8_r3"),
        "mesh_fine": ("s3_e2_m20_s8_r3", "s3_e2_m40_s8_r3"),
        "angle_coarse": ("s3_e2_m40_s4_r3", "s3_e2_m40_s8_r3"),
        "angle_fine": ("s3_e2_m40_s8_r3", "s3_e2_m40_s12_r3"),
        "rank1_to_full": ("s3_e2_m40_s12_r1", "s3_e2_m40_s12_r3"),
        "rank2_to_full": ("s3_e2_m40_s12_r2", "s3_e2_m40_s12_r3"),
        "snapshot_s3_to_s5_r3": ("s3_e2_m40_s12_r3", "s5_e2_m40_s12_r3"),
        "snapshot_s5_r3_to_r5": ("s5_e2_m40_s12_r3", "s5_e2_m40_s12_r5"),
    }
    distances = {
        name: compare(left, right, arms, fields)
        for name, (left, right) in comparison_pairs.items()
    }
    envelope = (
        distances["solver_fine"]
        .add(distances["mesh_fine"])
        .add(distances["angle_fine"])
    )
    contractions = {
        "solver": {
            key: getattr(distances["solver_fine"], key)
            <= getattr(distances["solver_coarse"], key)
            for key in ("drho", "dphi", "df")
        },
        "mesh": {
            key: getattr(distances["mesh_fine"], key)
            <= getattr(distances["mesh_coarse"], key)
            for key in ("drho", "dphi", "df")
        },
        "angle": {
            key: getattr(distances["angle_fine"], key)
            <= getattr(distances["angle_coarse"], key)
            for key in ("drho", "dphi", "df")
        },
    }
    numerical_pass = all(all(values.values()) for values in contractions.values())

    rank_checks = {
        1: _distance_pass(distances["rank1_to_full"], envelope),
        2: _distance_pass(distances["rank2_to_full"], envelope),
    }
    rank_admissible = {
        rank: all(checks.values())
        and arms[f"s3_e2_m40_s12_r{rank}"].equation_pass
        and raw_positivity[f"s3_e2_m40_s12_r{rank}"]
        for rank, checks in rank_checks.items()
    }

    snapshot_checks = {
        name: _distance_pass(distances[name], envelope)
        for name in ("snapshot_s3_to_s5_r3", "snapshot_s5_r3_to_r5")
    }
    snapshot_pass = all(
        all(component.values()) for component in snapshot_checks.values()
    )

    basis = read_basis(study_dir / "raw" / "basis.tsv")
    heldout_flux = read_heldout(study_dir / "raw" / "heldout.tsv")
    heldout_maxima, heldout_details, heldout_nested = heldout_projection(
        basis, heldout_flux
    )

    all_arms_pass = all(
        arm.equation_pass and raw_positivity[case_id]
        for case_id, arm in arms.items()
    )
    status, selected_rank = decide_status(
        all_arms_pass,
        contractions,
        snapshot_pass,
        heldout_nested,
        rank_admissible,
    )
    summary: dict[str, object] = {
        "protocol_revision": 1,
        "status": status,
        "selected_rank": selected_rank,
        "arm_count": len(cases),
        "all_arms_pass": all_arms_pass,
        "per_arm": {
            case_id: {
                "k": arm.k,
                "global_balance": arm.global_balance,
                "full_group_diagnostic": arm.full_group_diagnostic,
                "modal_balance": arm.modal_balance,
                "radial_balance": arm.radial_balance,
                "phi_min": arm.phi_min,
                "phi_ratio": arm.phi_ratio,
                "nonpositive": arm.nonpositive,
                "actual_rank": [arm.actual_rank_min, arm.actual_rank_max],
                "actual_snapshot_count": arm.actual_snapshot_count,
                "fission_fractions": list(arm.fission_fractions),
                "equation_pass": arm.equation_pass,
                "raw_positivity_pass": raw_positivity[case_id],
            }
            for case_id, arm in arms.items()
        },
        "comparisons": {name: value.as_dict() for name, value in distances.items()},
        "envelope": envelope.as_dict(),
        "contractions": contractions,
        "numerical_contraction_pass": numerical_pass,
        "rank": {
            f"r{rank}": {
                "component_pass": rank_checks[rank],
                "admissible": rank_admissible[rank],
            }
            for rank in (1, 2)
        },
        "snapshot": {
            "component_pass": snapshot_checks,
            "pass": snapshot_pass,
        },
        "heldout": {
            "maxima": heldout_maxima,
            "nested": heldout_nested,
            "values": heldout_details,
        },
    }
    _write_summaries(study_dir, summary)
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) != 1:
        raise SystemExit("usage: check_refinement.py STUDY_DIR")
    try:
        summary = check_study(Path(arguments[0]))
    except EvidenceError as exc:
        print(f"LEVEL4 REFINEMENT EVIDENCE INVALID: {exc}", file=sys.stderr)
        return 2
    print(f"LEVEL4 REFINEMENT STATUS: {summary['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
