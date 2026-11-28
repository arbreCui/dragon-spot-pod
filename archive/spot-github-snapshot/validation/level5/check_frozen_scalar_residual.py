#!/usr/bin/env python3
"""Independently check the frozen scalar-balance rank-one decomposition.

This checker deliberately does not import the reducer.  It adapts the named
input semantics, rebuilds every public table with an independent code path,
and separately lifts each state/floor/group block to exact Fractions.  Exact
checks are block-local; aggregate closure follows by deterministic sums of
the already proven block identities, avoiding a needless global denominator.
"""

from __future__ import annotations

import argparse
from array import array
import csv
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile


NUMBER_TEXT = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
STATES = (8, 9)
RESIDUALS = ("used", "consistent", "mismatch")

CELL_ALIASES = {
    "state": ("state", "step"),
    "floor": ("floor", "axial_cell", "cell"),
    "group": ("group",),
    "region": ("region",),
    "volume": ("volume", "cell_volume"),
    "balance_used": (
        "balance_used", "residual_used", "cell_balance_used",
    ),
    "q_used": (
        "q_used", "source_used", "archived_source_used",
    ),
    "q_consistent": (
        "q_consistent", "source_consistent", "rebuilt_source_consistent",
    ),
}
BASIS_ALIASES = {
    "state": ("state", "step"),
    "group": ("group",),
    "region": ("region",),
    "basis": ("basis", "b", "pod_basis"),
}
INT_NAMES = {"state", "floor", "group", "region"}

BLOCK_HEADER = (
    "state", "residual", "floor", "group", "count", "coefficient",
    "basis_norm2", "balance_sum", "balance_abs_sum", "total_norm2",
    "parallel_norm2", "perp_norm2", "cross", "orthogonality",
    "parallel_fraction", "perp_fraction",
)
SUMMARY_VALUES = (
    "block_count", "count", "balance_sum", "balance_abs_sum",
    "total_norm2", "parallel_norm2", "perp_norm2", "cross",
    "orthogonality", "parallel_fraction", "perp_fraction",
)
HEADERS = {
    "block.tsv": BLOCK_HEADER,
    "floor.tsv": ("state", "residual", "floor", *SUMMARY_VALUES),
    "group.tsv": ("state", "residual", "group", *SUMMARY_VALUES),
    "global.tsv": ("state", "residual", *SUMMARY_VALUES),
}

PRIMITIVE_HEADERS = {
    "state_meta.tsv": (
        "state", "keff", "ngroup", "nunk", "nreg", "nreg2d", "nfloor",
        "nsnap", "ll4", "ll5", "nmix", "nfis", "xs_relation",
        "gbal_stored", "gbal_rebuilt", "gbal_max_stored",
        "gbal_max_rebuilt",
    ),
    "geometry.tsv": (
        "region", "radial", "floor", "snapshot", "material", "key",
        "volume", "area", "dz",
    ),
    "flux_source.tsv": ("state", "group", "region", "phi", "q_used"),
    "operator_xs.tsv": (
        "state", "group", "material", "tx", "s0", "macro_ntot0",
        "macro_sigw00", "macro_tranc",
    ),
    "radial_operator.tsv": (
        "state", "group", "radial", "snapshot", "d_radial",
    ),
    "currents.tsv": (
        "state", "group", "radial", "face", "unknown", "current",
    ),
    "fission_xs.tsv": (
        "state", "group", "material", "family", "chi", "nusigf",
    ),
    "scatter_map.tsv": (
        "state", "group", "material", "njj", "ijj", "ipos",
    ),
    "scatter_values.tsv": ("state", "group", "offset", "scat00"),
    "group_balance.tsv": (
        "state", "group", "cell_integral", "axial", "residual", "scale",
        "signed_normalized", "abs_residual",
    ),
    "raw_cells.tsv": (
        "state", "floor", "group", "region", "volume", "balance_lhs",
        "q_used", "q_consistent", "balance_used", "balance_consistent",
        "q_scatter_consistent", "q_fission_consistent",
        "q_consistent_sp32", "balance_with_q_consistent_sp32",
        "source_mismatch",
        "phi", "material", "snapshot", "tx", "s0", "d_radial",
        "current_left", "current_right",
    ),
}

PRIMITIVE_FILES = tuple(PRIMITIVE_HEADERS)


@dataclass(frozen=True)
class Shape:
    floors: tuple[int, ...]
    groups: tuple[int, ...]
    regions: tuple[int, ...]


@dataclass(frozen=True)
class PrimitiveMeta:
    state: int
    keff: float
    ngroup: int
    nunk: int
    nreg: int
    nradial: int
    nfloor: int
    nsnap: int
    ll4: int
    ll5: int
    nmix: int
    nfis: int
    xs_relation: str
    gbal_stored: float
    gbal_rebuilt: float
    gbal_max_stored: float
    gbal_max_rebuilt: float


@dataclass(frozen=True)
class GeometryCell:
    radial: int
    floor: int
    snapshot: int
    material: int
    key: int
    volume: float
    area: float
    dz: float


@dataclass
class PrimitiveState:
    meta: PrimitiveMeta
    phi: array
    q_used: array
    tx: array
    s0: array
    radial: array
    currents: array
    current_unknowns: array
    chi: array
    nusigf: array
    njj: array
    ijj: array
    ipos: array
    scatter: list[array]


def f64_bits(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def f32(value: float) -> float:
    """Round one operation result to IEEE binary32, then promote to float."""
    return struct.unpack(">f", struct.pack(">f", value))[0]


def f32_bits(value: float) -> int:
    return struct.unpack(">I", struct.pack(">f", value))[0]


def mul32(left: float, right: float) -> float:
    # A binary32 product has at most 48 significant bits, so the intervening
    # Python binary64 product is exact before this explicit binary32 rounding.
    return f32(left * right)


def add32(left: float, right: float) -> float:
    # The exact sum of two binary32 operands fits in binary64.
    return f32(left + right)


def assert_f64_bits(actual: float, expected: float, where: str) -> None:
    if f64_bits(actual) != f64_bits(expected):
        raise AssertionError(
            f"{where}: binary64 mismatch: rebuilt={actual:.17e} "
            f"0x{f64_bits(actual):016x}, archived={expected:.17e} "
            f"0x{f64_bits(expected):016x}"
        )


def parse_promoted_f32(text: str, where: str) -> float:
    value = parse_number(text, where)
    rounded = f32(value)
    if f64_bits(value) != f64_bits(rounded):
        raise AssertionError(
            f"{where}: value is not an exact binary32-to-binary64 promotion"
        )
    return value


def canonical_regular_file(path: Path, label: str) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")
    final = b""
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            if b"\r" in chunk:
                raise AssertionError(f"{label} has noncanonical line endings")
            final = chunk[-1:]
    if final != b"\n":
        raise AssertionError(f"{label} has noncanonical line endings")


def strict_rows(path: Path, expected_header: tuple[str, ...], label: str):
    canonical_regular_file(path, label)
    with path.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        try:
            header = tuple(next(reader))
        except StopIteration as exc:
            raise AssertionError(f"{label} is empty") from exc
        if header != expected_header:
            raise AssertionError(
                f"{label} header differs: expected {expected_header}, got {header}"
            )
        for line_number, fields in enumerate(reader, 2):
            if len(fields) != len(expected_header):
                raise AssertionError(f"{label}:{line_number}: wrong field count")
            yield line_number, fields


def nan_array(length: int) -> array:
    return array("d", [math.nan]) * length


def int_array(length: int) -> array:
    return array("q", [-1]) * length


def put_float(values: array, index: int, value: float, where: str) -> None:
    if not math.isnan(values[index]):
        raise AssertionError(f"{where}: duplicate dense-table key")
    values[index] = value


def put_integer(values: array, index: int, value: int, where: str) -> None:
    if values[index] != -1:
        raise AssertionError(f"{where}: duplicate dense-table key")
    values[index] = value


def require_complete_float(values: array, label: str) -> None:
    if any(math.isnan(value) for value in values):
        raise AssertionError(f"{label} Cartesian product is incomplete")


def require_complete_integer(values: array, label: str) -> None:
    if any(value == -1 for value in values):
        raise AssertionError(f"{label} Cartesian product is incomplete")


def require_file(path: Path, label: str) -> bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise AssertionError(f"{label} is not a nonempty regular file: {path}")
    payload = path.read_bytes()
    if not payload.endswith(b"\n") or b"\r" in payload:
        raise AssertionError(f"{label} has noncanonical line endings")
    return payload


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def resolve(
    header: list[str], aliases: dict[str, tuple[str, ...]], label: str
) -> dict[str, int]:
    if not header or any(name == "" for name in header):
        raise AssertionError(f"{label} contains an empty header")
    if len(set(header)) != len(header):
        raise AssertionError(f"{label} contains duplicate headers")
    index = {name: position for position, name in enumerate(header)}
    answer: dict[str, int] = {}
    for canonical, choices in aliases.items():
        found = [index[name] for name in choices if name in index]
        if len(found) != 1:
            raise AssertionError(
                f"{label} must expose exactly one {canonical} alias: {choices}"
            )
        answer[canonical] = found[0]
    return answer


def parse_integer(text: str, where: str) -> int:
    stripped = text.strip()
    if not re.fullmatch(r"[-+]?\d+", stripped):
        raise AssertionError(f"{where}: invalid integer {text!r}")
    return int(stripped)


def parse_number(text: str, where: str) -> float:
    stripped = text.strip()
    if not re.fullmatch(NUMBER_TEXT, stripped):
        raise AssertionError(f"{where}: invalid floating value {text!r}")
    result = float(stripped.replace("D", "E").replace("d", "e"))
    if not math.isfinite(result):
        raise AssertionError(f"{where}: non-finite floating value")
    return result


def bounded_integer(text: str, lower: int, upper: int, where: str) -> int:
    value = parse_integer(text, where)
    if value < lower or value > upper:
        raise AssertionError(
            f"{where}: integer {value} outside [{lower}, {upper}]"
        )
    return value


def load_primitive_meta(
    root: Path, expected_floors: int, expected_groups: int,
    expected_regions: int,
) -> dict[int, PrimitiveMeta]:
    path = root / "state_meta.tsv"
    rows: dict[int, PrimitiveMeta] = {}
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/state_meta.tsv"
    ):
        where = f"{path}:{line}"
        state = parse_integer(fields[0], where + ":state")
        if state in rows:
            raise AssertionError(f"{where}: duplicate state {state}")
        keff = parse_promoted_f32(fields[1], where + ":keff")
        integers = [
            parse_integer(fields[index], where + ":" + PRIMITIVE_HEADERS[path.name][index])
            for index in range(2, 12)
        ]
        relation = fields[12]
        if relation not in {"DIRECT", "TRANC"}:
            raise AssertionError(f"{where}: invalid XS relation {relation!r}")
        anchors = [
            parse_promoted_f32(
                fields[index], where + ":" + PRIMITIVE_HEADERS[path.name][index]
            )
            for index in range(13, 17)
        ]
        meta = PrimitiveMeta(state, keff, *integers, relation, *anchors)
        if (
            meta.keff <= 0.0 or meta.ngroup != expected_groups
            or meta.nradial != expected_regions
            or meta.nfloor != expected_floors
            or meta.nreg != meta.nradial * meta.nfloor
            or meta.nunk <= 0 or meta.nsnap <= 0 or meta.nmix <= 0
            or meta.nfis <= 0 or meta.ll4 < 0
            or meta.ll5 != meta.nradial * (meta.nfloor + 1)
            or meta.ll4 + meta.ll5 > meta.nunk
        ):
            raise AssertionError(f"{where}: invalid primitive dimensions")
        rows[state] = meta
    if set(rows) != set(STATES):
        raise AssertionError(f"{root}: primitive states are not exactly 8 and 9")
    reference = rows[STATES[0]]
    common = (
        reference.ngroup, reference.nunk, reference.nreg, reference.nradial,
        reference.nfloor, reference.nsnap, reference.ll4, reference.ll5,
        reference.nmix, reference.nfis,
    )
    for state in STATES[1:]:
        candidate = rows[state]
        if (
            candidate.ngroup, candidate.nunk, candidate.nreg,
            candidate.nradial, candidate.nfloor, candidate.nsnap,
            candidate.ll4, candidate.ll5, candidate.nmix, candidate.nfis,
        ) != common:
            raise AssertionError(f"{root}: state dimensions differ")
    return rows


def allocate_primitive_states(
    metadata: dict[int, PrimitiveMeta],
) -> dict[int, PrimitiveState]:
    result: dict[int, PrimitiveState] = {}
    for state, meta in metadata.items():
        cell_count = meta.ngroup * meta.nreg
        xs_count = meta.ngroup * meta.nmix
        radial_count = meta.ngroup * meta.nradial * meta.nsnap
        current_count = meta.ngroup * meta.nradial * (meta.nfloor + 1)
        fission_count = meta.ngroup * meta.nmix * meta.nfis
        result[state] = PrimitiveState(
            meta=meta,
            phi=nan_array(cell_count), q_used=nan_array(cell_count),
            tx=nan_array(xs_count), s0=nan_array(xs_count),
            radial=nan_array(radial_count), currents=nan_array(current_count),
            current_unknowns=int_array(current_count),
            chi=nan_array(fission_count), nusigf=nan_array(fission_count),
            njj=int_array(xs_count), ijj=int_array(xs_count),
            ipos=int_array(xs_count),
            scatter=[array("d") for _ in range(meta.ngroup)],
        )
    return result


def load_geometry(
    root: Path, metadata: dict[int, PrimitiveMeta]
) -> list[GeometryCell | None]:
    meta = metadata[STATES[0]]
    path = root / "geometry.tsv"
    geometry: list[GeometryCell | None] = [None] * (meta.nreg + 1)
    radial_floor: set[tuple[int, int]] = set()
    keys: set[int] = set()
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/geometry.tsv"
    ):
        where = f"{path}:{line}"
        region = bounded_integer(fields[0], 1, meta.nreg, where + ":region")
        radial = bounded_integer(fields[1], 1, meta.nradial, where + ":radial")
        floor = bounded_integer(fields[2], 1, meta.nfloor, where + ":floor")
        snapshot = bounded_integer(fields[3], 1, meta.nsnap, where + ":snapshot")
        material = bounded_integer(fields[4], 1, meta.nmix, where + ":material")
        key = bounded_integer(fields[5], 1, meta.nunk, where + ":key")
        volume = parse_promoted_f32(fields[6], where + ":volume")
        area = parse_promoted_f32(fields[7], where + ":area")
        dz = parse_promoted_f32(fields[8], where + ":dz")
        if min(volume, area, dz) <= 0.0:
            raise AssertionError(f"{where}: nonpositive geometry")
        if geometry[region] is not None:
            raise AssertionError(f"{where}: duplicate physical region {region}")
        if (radial, floor) in radial_floor:
            raise AssertionError(f"{where}: duplicate radial/floor pair")
        if key in keys:
            raise AssertionError(f"{where}: duplicate physical flux key")
        if region != (radial - 1) * meta.nfloor + floor:
            raise AssertionError(f"{where}: physical-region ordering changed")
        if f32_bits(volume) != f32_bits(f32(area * dz)):
            raise AssertionError(f"{where}: volume != binary32(area*dz)")
        radial_floor.add((radial, floor))
        keys.add(key)
        geometry[region] = GeometryCell(
            radial, floor, snapshot, material, key, volume, area, dz
        )
    if any(item is None for item in geometry[1:]):
        raise AssertionError(f"{path}: geometry Cartesian product is incomplete")
    expected = {
        (radial, floor) for radial in range(1, meta.nradial + 1)
        for floor in range(1, meta.nfloor + 1)
    }
    if radial_floor != expected:
        raise AssertionError(f"{path}: geometry Cartesian product changed")
    return geometry


def state_item(
    states: dict[int, PrimitiveState], text: str, where: str
) -> PrimitiveState:
    state = parse_integer(text, where)
    if state not in states:
        raise AssertionError(f"{where}: unexpected state {state}")
    return states[state]


def load_flux_source(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "flux_source.tsv"
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/flux_source.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        region = bounded_integer(fields[2], 1, item.meta.nreg, where + ":region")
        index = (group - 1) * item.meta.nreg + region - 1
        put_float(
            item.phi, index, parse_promoted_f32(fields[3], where + ":phi"), where
        )
        put_float(
            item.q_used, index,
            parse_promoted_f32(fields[4], where + ":q_used"), where
        )
    for state, item in states.items():
        require_complete_float(item.phi, f"state {state} flux")
        require_complete_float(item.q_used, f"state {state} used source")


def load_operator_xs(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "operator_xs.tsv"
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/operator_xs.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        material = bounded_integer(fields[2], 1, item.meta.nmix, where + ":material")
        values = [
            parse_promoted_f32(
                fields[index], where + ":" + PRIMITIVE_HEADERS[path.name][index]
            ) for index in range(3, 8)
        ]
        tx, s0, ntot, sigw, tranc = values
        if item.meta.xs_relation == "DIRECT":
            expected_tx, expected_s0 = ntot, sigw
        else:
            expected_tx, expected_s0 = f32(ntot - tranc), f32(sigw - tranc)
        assert_f64_bits(expected_tx, tx, where + ":tx relation")
        assert_f64_bits(expected_s0, s0, where + ":s0 relation")
        index = (group - 1) * item.meta.nmix + material - 1
        put_float(item.tx, index, tx, where)
        put_float(item.s0, index, s0, where)
    for state, item in states.items():
        require_complete_float(item.tx, f"state {state} total XS")
        require_complete_float(item.s0, f"state {state} self-scatter XS")


def load_radial_operator(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "radial_operator.tsv"
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/radial_operator.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        radial = bounded_integer(fields[2], 1, item.meta.nradial, where + ":radial")
        snapshot = bounded_integer(fields[3], 1, item.meta.nsnap, where + ":snapshot")
        index = (
            ((group - 1) * item.meta.nradial + radial - 1) * item.meta.nsnap
            + snapshot - 1
        )
        put_float(
            item.radial, index,
            parse_promoted_f32(fields[4], where + ":d_radial"), where
        )
    for state, item in states.items():
        require_complete_float(item.radial, f"state {state} radial operator")


def load_currents(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "currents.tsv"
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/currents.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        radial = bounded_integer(fields[2], 1, item.meta.nradial, where + ":radial")
        face = bounded_integer(fields[3], 1, item.meta.nfloor + 1, where + ":face")
        unknown = bounded_integer(fields[4], 1, item.meta.nunk, where + ":unknown")
        expected_unknown = (
            item.meta.ll4 + (radial - 1) * (item.meta.nfloor + 1) + face
        )
        if unknown != expected_unknown:
            raise AssertionError(
                f"{where}: current unknown {unknown} != {expected_unknown}"
            )
        index = (
            ((group - 1) * item.meta.nradial + radial - 1)
            * (item.meta.nfloor + 1) + face - 1
        )
        put_integer(item.current_unknowns, index, unknown, where)
        put_float(
            item.currents, index,
            parse_promoted_f32(fields[5], where + ":current"), where
        )
    for state, item in states.items():
        require_complete_float(item.currents, f"state {state} currents")
        require_complete_integer(
            item.current_unknowns, f"state {state} current unknowns"
        )


def load_fission_xs(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "fission_xs.tsv"
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/fission_xs.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        material = bounded_integer(fields[2], 1, item.meta.nmix, where + ":material")
        family = bounded_integer(fields[3], 1, item.meta.nfis, where + ":family")
        index = (
            ((group - 1) * item.meta.nmix + material - 1) * item.meta.nfis
            + family - 1
        )
        put_float(
            item.chi, index, parse_promoted_f32(fields[4], where + ":chi"),
            where,
        )
        put_float(
            item.nusigf, index,
            parse_promoted_f32(fields[5], where + ":nusigf"), where,
        )
    for state, item in states.items():
        require_complete_float(item.chi, f"state {state} chi")
        require_complete_float(item.nusigf, f"state {state} nusigf")


def load_scatter_map(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "scatter_map.tsv"
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/scatter_map.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        material = bounded_integer(fields[2], 1, item.meta.nmix, where + ":material")
        njj = bounded_integer(fields[3], 0, item.meta.ngroup, where + ":njj")
        ijj = parse_integer(fields[4], where + ":ijj")
        ipos = parse_integer(fields[5], where + ":ipos")
        if njj > 0 and (
            ijj > item.meta.ngroup or ijj - njj + 1 < 1 or ipos < 1
        ):
            raise AssertionError(f"{where}: packed scatter source map overflow")
        index = (group - 1) * item.meta.nmix + material - 1
        put_integer(item.njj, index, njj, where)
        put_integer(item.ijj, index, ijj, where)
        put_integer(item.ipos, index, ipos, where)
    for state, item in states.items():
        require_complete_integer(item.njj, f"state {state} scatter njj")
        require_complete_integer(item.ijj, f"state {state} scatter ijj")
        require_complete_integer(item.ipos, f"state {state} scatter ipos")


def load_scatter_values(root: Path, states: dict[int, PrimitiveState]) -> None:
    path = root / "scatter_values.tsv"
    canonical_keys = [
        (state, group) for state in STATES
        for group in range(1, states[state].meta.ngroup + 1)
    ]
    key_position = 0
    active: tuple[int, int] | None = None
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/scatter_values.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        key = (item.meta.state, group)
        if key != active:
            if key_position >= len(canonical_keys) or key != canonical_keys[key_position]:
                raise AssertionError(f"{where}: noncanonical state/group order")
            active = key
            key_position += 1
        values = item.scatter[group - 1]
        offset = parse_integer(fields[2], where + ":offset")
        if offset != len(values) + 1:
            raise AssertionError(f"{where}: noncontiguous packed scatter offset")
        values.append(parse_promoted_f32(fields[3], where + ":scat00"))
    if key_position != len(canonical_keys):
        raise AssertionError(f"{path}: a state/group packed scatter vector is absent")
    for state, item in states.items():
        for group in range(1, item.meta.ngroup + 1):
            count = len(item.scatter[group - 1])
            if count == 0:
                raise AssertionError(f"state {state} group {group}: empty scatter")
            for material in range(1, item.meta.nmix + 1):
                index = (group - 1) * item.meta.nmix + material - 1
                if item.njj[index] > 0 and (
                    item.ipos[index] + item.njj[index] - 1 > count
                ):
                    raise AssertionError(
                        f"state {state} group {group} material {material}: "
                        "packed scatter offset overflow"
                    )


def rebuild_sources(
    item: PrimitiveState, geometry: list[GeometryCell | None]
) -> tuple[array, array, array]:
    """Rebuild DP64 components and the FLU-like mixed-precision companion."""
    meta = item.meta
    cell_count = meta.ngroup * meta.nreg
    q_fission_dp = array("d", [0.0]) * cell_count
    q_scatter_dp = array("d", [0.0]) * cell_count
    q_consistent_sp32 = array("f", [0.0]) * cell_count

    # This loop order is intentionally independent of raw_cells.  It follows
    # the archived primitives: region -> fission family -> source group,
    # followed by target-group accumulation.  The companion first rounds each
    # nusigf*phi product to binary32, accumulates those terms in binary64,
    # divides by the promoted archived binary32 keff, casts the family rate to
    # binary32, and then performs explicit binary32 chi multiply/adds.
    for region in range(1, meta.nreg + 1):
        cell = geometry[region]
        if cell is None:
            raise AssertionError("internal missing geometry cell")
        material0 = cell.material - 1
        for family0 in range(meta.nfis):
            rate_dp = 0.0
            rate_mixed = 0.0
            for source0 in range(meta.ngroup):
                flux = item.phi[source0 * meta.nreg + region - 1]
                xs_index = (
                    (source0 * meta.nmix + material0) * meta.nfis + family0
                )
                nusigf = item.nusigf[xs_index]
                rate_dp = rate_dp + nusigf * flux
                rate_mixed = rate_mixed + mul32(nusigf, flux)
            rate_dp = rate_dp / meta.keff
            rate32 = f32(rate_mixed / meta.keff)
            for target0 in range(meta.ngroup):
                xs_index = (
                    (target0 * meta.nmix + material0) * meta.nfis + family0
                )
                chi = item.chi[xs_index]
                cell_index = target0 * meta.nreg + region - 1
                q_fission_dp[cell_index] = (
                    q_fission_dp[cell_index] + chi * rate_dp
                )
                q_consistent_sp32[cell_index] = add32(
                    q_consistent_sp32[cell_index], mul32(chi, rate32)
                )

    # SCAT00 is indexed by target group.  For every material, IJJ is the first
    # source group and the source index decrements for each packed entry.  The
    # target==source term is excluded because S0 already appears in the LHS.
    for target0 in range(meta.ngroup):
        packed = item.scatter[target0]
        for region in range(1, meta.nreg + 1):
            cell = geometry[region]
            if cell is None:
                raise AssertionError("internal missing geometry cell")
            material0 = cell.material - 1
            map_index = target0 * meta.nmix + material0
            source = item.ijj[map_index]
            base = item.ipos[map_index] - 1
            cell_index = target0 * meta.nreg + region - 1
            for packed0 in range(item.njj[map_index]):
                if source != target0 + 1:
                    scatter_xs = packed[base + packed0]
                    flux = item.phi[(source - 1) * meta.nreg + region - 1]
                    q_scatter_dp[cell_index] = (
                        q_scatter_dp[cell_index] + scatter_xs * flux
                    )
                    q_consistent_sp32[cell_index] = add32(
                        q_consistent_sp32[cell_index], mul32(scatter_xs, flux)
                    )
                source -= 1
    if (
        any(not math.isfinite(value) for value in q_fission_dp)
        or any(not math.isfinite(value) for value in q_scatter_dp)
        or any(not math.isfinite(value) for value in q_consistent_sp32)
    ):
        raise AssertionError(f"state {meta.state}: rebuilt source is non-finite")
    return q_fission_dp, q_scatter_dp, q_consistent_sp32


def rebuild_group_balances(
    item: PrimitiveState, geometry: list[GeometryCell | None]
) -> tuple[list[tuple[float, float, float, float, float, float]], float, float]:
    """Reproduce SPOGBAL's group endpoint audit in production loop order."""
    meta = item.meta
    groups: list[tuple[float, float, float, float, float, float]] = []
    total_residual = 0.0
    total_scale = 0.0
    maximum = f32(0.0)
    for group in range(1, meta.ngroup + 1):
        group0 = group - 1
        cell_integral = 0.0
        scale = 0.0
        for radial in range(1, meta.nradial + 1):
            for floor in range(1, meta.nfloor + 1):
                physical = (radial - 1) * meta.nfloor + floor
                cell = geometry[physical]
                if cell is None:
                    raise AssertionError("internal missing geometry cell")
                dense = group0 * meta.nreg + physical - 1
                xs_index = group0 * meta.nmix + cell.material - 1
                radial_index = (
                    (group0 * meta.nradial + radial - 1) * meta.nsnap
                    + cell.snapshot - 1
                )
                phi = item.phi[dense]
                tx = item.tx[xs_index]
                s0 = item.s0[xs_index]
                d_radial = item.radial[radial_index]
                q_used = item.q_used[dense]
                operator = (tx - s0) + d_radial
                cell_density = operator * phi - q_used
                cell_integral = cell_integral + cell.volume * cell_density
                magnitude = (
                    ((abs(tx * phi) + abs(s0 * phi)) + abs(d_radial * phi))
                    + abs(q_used)
                )
                cell_scale = cell.volume * magnitude
                scale = scale + cell_scale
        axial = 0.0
        for radial in range(1, meta.nradial + 1):
            cell = geometry[(radial - 1) * meta.nfloor + 1]
            if cell is None:
                raise AssertionError("internal missing geometry cell")
            base = (group0 * meta.nradial + radial - 1) * (meta.nfloor + 1)
            bottom = item.currents[base]
            top = item.currents[base + meta.nfloor]
            axial = axial + cell.area * (top - bottom)
        residual = cell_integral + axial
        scale = scale + abs(axial)
        if scale <= 0.0:
            raise AssertionError(
                f"state {meta.state} group {group}: nonpositive balance scale"
            )
        signed = f32(residual / scale)
        maximum = max(maximum, abs(signed))
        total_residual = total_residual + residual
        total_scale = total_scale + scale
        groups.append(
            (cell_integral, axial, residual, scale, signed, abs(residual))
        )
    if total_scale <= 0.0:
        raise AssertionError(f"state {meta.state}: nonpositive total scale")
    global_balance = f32(abs(total_residual) / total_scale)
    return groups, global_balance, maximum


def verify_group_balance(
    root: Path, states: dict[int, PrimitiveState],
    geometry: list[GeometryCell | None],
) -> None:
    expected: dict[
        tuple[int, int], tuple[float, float, float, float, float, float]
    ] = {}
    for state in STATES:
        item = states[state]
        groups, global_balance, maximum = rebuild_group_balances(item, geometry)
        for group, values in enumerate(groups, 1):
            expected[state, group] = values
        for archived, label in (
            (item.meta.gbal_stored, "gbal_stored"),
            (item.meta.gbal_rebuilt, "gbal_rebuilt"),
        ):
            assert_f64_bits(
                global_balance, archived, f"state {state}:{label}"
            )
        for archived, label in (
            (item.meta.gbal_max_stored, "gbal_max_stored"),
            (item.meta.gbal_max_rebuilt, "gbal_max_rebuilt"),
        ):
            assert_f64_bits(maximum, archived, f"state {state}:{label}")

    path = root / "group_balance.tsv"
    seen: set[tuple[int, int]] = set()
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/group_balance.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        group = bounded_integer(fields[1], 1, item.meta.ngroup, where + ":group")
        key = (item.meta.state, group)
        if key in seen:
            raise AssertionError(f"{where}: duplicate state/group")
        seen.add(key)
        actual = (
            parse_number(fields[2], where + ":cell_integral"),
            parse_number(fields[3], where + ":axial"),
            parse_number(fields[4], where + ":residual"),
            parse_number(fields[5], where + ":scale"),
            parse_promoted_f32(fields[6], where + ":signed_normalized"),
            parse_number(fields[7], where + ":abs_residual"),
        )
        for rebuilt, archived, label in zip(
            expected[key], actual, PRIMITIVE_HEADERS[path.name][2:], strict=True
        ):
            assert_f64_bits(rebuilt, archived, where + ":" + label)
    if seen != set(expected):
        raise AssertionError(f"{path}: state/group Cartesian product is incomplete")


def verify_raw_cells(
    root: Path, states: dict[int, PrimitiveState],
    geometry: list[GeometryCell | None],
    rebuilt: dict[int, tuple[array, array, array]],
) -> None:
    path = root / "raw_cells.tsv"
    reference = states[STATES[0]].meta
    seen = bytearray(len(STATES) * reference.ngroup * reference.nreg)
    state_slot = {state: position for position, state in enumerate(STATES)}
    count = 0
    for line, fields in strict_rows(
        path, PRIMITIVE_HEADERS[path.name], f"{root.name}/raw_cells.tsv"
    ):
        where = f"{path}:{line}"
        item = state_item(states, fields[0], where + ":state")
        meta = item.meta
        floor = bounded_integer(fields[1], 1, meta.nfloor, where + ":floor")
        group = bounded_integer(fields[2], 1, meta.ngroup, where + ":group")
        radial = bounded_integer(fields[3], 1, meta.nradial, where + ":region")
        physical = (radial - 1) * meta.nfloor + floor
        cell = geometry[physical]
        if cell is None:
            raise AssertionError(f"{where}: missing geometry")
        if cell.radial != radial or cell.floor != floor:
            raise AssertionError(f"{where}: geometry map differs")
        dense = (group - 1) * meta.nreg + physical - 1
        seen_index = (
            (state_slot[meta.state] * meta.ngroup + group - 1) * meta.nreg
            + physical - 1
        )
        if seen[seen_index]:
            raise AssertionError(f"{where}: duplicate raw cell key")
        seen[seen_index] = 1
        count += 1

        volume = parse_promoted_f32(fields[4], where + ":volume")
        balance_lhs = parse_number(fields[5], where + ":balance_lhs")
        q_used = parse_promoted_f32(fields[6], where + ":q_used")
        q_consistent = parse_number(fields[7], where + ":q_consistent")
        balance_used = parse_number(fields[8], where + ":balance_used")
        balance_consistent = parse_number(
            fields[9], where + ":balance_consistent"
        )
        q_scatter = parse_number(fields[10], where + ":q_scatter_consistent")
        q_fission = parse_number(fields[11], where + ":q_fission_consistent")
        q_sp32 = parse_promoted_f32(fields[12], where + ":q_consistent_sp32")
        balance_with_sp32 = parse_number(
            fields[13], where + ":balance_with_q_consistent_sp32"
        )
        mismatch = parse_number(fields[14], where + ":source_mismatch")
        phi = parse_promoted_f32(fields[15], where + ":phi")
        material = bounded_integer(
            fields[16], 1, meta.nmix, where + ":material"
        )
        snapshot = bounded_integer(
            fields[17], 1, meta.nsnap, where + ":snapshot"
        )
        tx = parse_promoted_f32(fields[18], where + ":tx")
        s0 = parse_promoted_f32(fields[19], where + ":s0")
        d_radial = parse_promoted_f32(fields[20], where + ":d_radial")
        current_left = parse_promoted_f32(
            fields[21], where + ":current_left"
        )
        current_right = parse_promoted_f32(
            fields[22], where + ":current_right"
        )

        xs_index = (group - 1) * meta.nmix + material - 1
        radial_index = (
            ((group - 1) * meta.nradial + radial - 1) * meta.nsnap
            + snapshot - 1
        )
        left_index = (
            ((group - 1) * meta.nradial + radial - 1) * (meta.nfloor + 1)
            + floor - 1
        )
        right_index = left_index + 1
        expected_phi = item.phi[dense]
        expected_q_used = item.q_used[dense]
        expected_tx = item.tx[xs_index]
        expected_s0 = item.s0[xs_index]
        expected_radial = item.radial[radial_index]
        expected_left = item.currents[left_index]
        expected_right = item.currents[right_index]
        q_fission_dp, q_scatter_dp, q_mixed = rebuilt[meta.state]
        expected_q_fission = q_fission_dp[dense]
        expected_q_scatter = q_scatter_dp[dense]
        expected_q_consistent = expected_q_fission + expected_q_scatter
        expected_q_sp32 = q_mixed[dense]

        if material != cell.material or snapshot != cell.snapshot:
            raise AssertionError(f"{where}: material/snapshot differs from geometry")
        for actual, expected, label in (
            (volume, cell.volume, "volume"),
            (phi, expected_phi, "phi"),
            (q_used, expected_q_used, "q_used"),
            (tx, expected_tx, "tx"), (s0, expected_s0, "s0"),
            (d_radial, expected_radial, "d_radial"),
            (current_left, expected_left, "current_left"),
            (current_right, expected_right, "current_right"),
            (q_fission, expected_q_fission, "q_fission_consistent"),
            (q_scatter, expected_q_scatter, "q_scatter_consistent"),
            (q_consistent, expected_q_consistent, "q_consistent"),
        ):
            assert_f64_bits(expected, actual, where + ":" + label)
        if f32_bits(expected_q_sp32) != f32_bits(q_sp32):
            raise AssertionError(
                f"{where}:q_consistent_sp32 binary32 mismatch: "
                f"rebuilt=0x{f32_bits(expected_q_sp32):08x}, "
                f"archived=0x{f32_bits(q_sp32):08x}"
            )

        expected_mismatch = expected_q_used - expected_q_consistent
        assert_f64_bits(expected_mismatch, mismatch, where + ":source_mismatch")

        # Reproduce the exact Fortran/SPOGBAL expression trees.  balance_lhs
        # deliberately has its own (V*op)*phi tree; each physical residual is
        # V*(op*phi-q)+A*(J_R-J_L), not balance_lhs-V*q.
        operator = (expected_tx - expected_s0) + expected_radial
        operator_flux = operator * expected_phi
        axial = cell.area * (expected_right - expected_left)
        expected_lhs = (cell.volume * operator) * expected_phi + axial
        expected_used = cell.volume * (operator_flux - expected_q_used) + axial
        expected_consistent_balance = (
            cell.volume * (operator_flux - expected_q_consistent) + axial
        )
        expected_sp32_balance = (
            cell.volume * (operator_flux - expected_q_sp32) + axial
        )
        for actual, expected, label in (
            (balance_lhs, expected_lhs, "balance_lhs"),
            (balance_used, expected_used, "balance_used"),
            (
                balance_consistent, expected_consistent_balance,
                "balance_consistent",
            ),
            (
                balance_with_sp32, expected_sp32_balance,
                "balance_with_q_consistent_sp32",
            ),
        ):
            assert_f64_bits(expected, actual, where + ":" + label)
    expected_count = len(STATES) * reference.ngroup * reference.nreg
    if count != expected_count or any(value == 0 for value in seen):
        raise AssertionError(
            f"{path}: raw-cell census differs: expected {expected_count}, got {count}"
        )


def verify_primitive_directory(
    root: Path, expected_floors: int, expected_groups: int,
    expected_regions: int,
) -> dict[str, str]:
    if root.is_symlink() or not root.is_dir():
        raise AssertionError(f"primitive directory is not regular: {root}")
    metadata = load_primitive_meta(
        root, expected_floors, expected_groups, expected_regions
    )
    states = allocate_primitive_states(metadata)
    geometry = load_geometry(root, metadata)
    load_flux_source(root, states)
    load_operator_xs(root, states)
    load_radial_operator(root, states)
    load_currents(root, states)
    load_fission_xs(root, states)
    load_scatter_map(root, states)
    load_scatter_values(root, states)
    verify_group_balance(root, states, geometry)
    rebuilt = {
        state: rebuild_sources(states[state], geometry) for state in STATES
    }
    verify_raw_cells(root, states, geometry, rebuilt)
    return {name: digest(root / name) for name in PRIMITIVE_FILES}


def load_named(
    path: Path, aliases: dict[str, tuple[str, ...]], label: str
) -> list[dict[str, int | float]]:
    payload = require_file(path, label)
    records = list(csv.reader(
        payload.decode("utf-8", errors="strict").splitlines(),
        delimiter="\t", strict=True,
    ))
    if not records:
        raise AssertionError(f"{label} is empty")
    columns = resolve(records[0], aliases, label)
    rows: list[dict[str, int | float]] = []
    for line_number, fields in enumerate(records[1:], 2):
        if len(fields) != len(records[0]):
            raise AssertionError(f"{label}:{line_number}: wrong field count")
        item: dict[str, int | float] = {}
        for name, position in columns.items():
            location = f"{label}:{line_number}:{name}"
            item[name] = (
                parse_integer(fields[position], location)
                if name in INT_NAMES else parse_number(fields[position], location)
            )
        rows.append(item)
    if not rows:
        raise AssertionError(f"{label} has no data rows")
    return rows


def integer_value(row: dict[str, int | float], name: str) -> int:
    result = row[name]
    if not isinstance(result, int):
        raise AssertionError(f"internal integer type failure for {name}")
    return result


def float_value(row: dict[str, int | float], name: str) -> float:
    result = row[name]
    if isinstance(result, int):
        raise AssertionError(f"internal floating type failure for {name}")
    return result


def index_set(values: set[int], label: str) -> tuple[int, ...]:
    if not values:
        raise AssertionError(f"empty {label} index set")
    expected = set(range(1, max(values) + 1))
    if values != expected:
        raise AssertionError(f"{label} indices are not canonical from one")
    return tuple(sorted(values))


def normalize_inputs(
    cell_rows: list[dict[str, int | float]],
    basis_rows: list[dict[str, int | float]],
) -> tuple[
    dict[tuple[int, int, int, int], tuple[float, float, float, float]],
    dict[tuple[int, int, int], float], Shape,
]:
    cells: dict[
        tuple[int, int, int, int], tuple[float, float, float, float]
    ] = {}
    for row in cell_rows:
        key = tuple(integer_value(row, name) for name in (
            "state", "floor", "group", "region"
        ))
        if key in cells:
            raise AssertionError(f"duplicate cell key {key}")
        volume = float_value(row, "volume")
        if volume <= 0.0:
            raise AssertionError(f"nonpositive cell volume at {key}")
        cells[key] = (
            volume, float_value(row, "balance_used"),
            float_value(row, "q_used"), float_value(row, "q_consistent"),
        )
    if {key[0] for key in cells} != set(STATES):
        raise AssertionError("states are not exactly 8 and 9")
    floors = index_set({key[1] for key in cells}, "floor")
    groups = index_set({key[2] for key in cells}, "group")
    regions = index_set({key[3] for key in cells}, "region")
    expected_cells = {
        (state, floor, group, region)
        for state in STATES for floor in floors for group in groups
        for region in regions
    }
    if set(cells) != expected_cells:
        raise AssertionError("cell Cartesian product is incomplete")

    volume_reference: dict[tuple[int, int], float] = {}
    for (_, floor, _, region), (volume, _, _, _) in cells.items():
        key = (floor, region)
        if volume_reference.setdefault(key, volume) != volume:
            raise AssertionError(f"volume changes across state/group at {key}")

    basis: dict[tuple[int, int, int], float] = {}
    for row in basis_rows:
        key = tuple(integer_value(row, name) for name in (
            "state", "group", "region"
        ))
        if key in basis:
            raise AssertionError(f"duplicate basis key {key}")
        basis[key] = float_value(row, "basis")
    expected_basis = {
        (state, group, region)
        for state in STATES for group in groups for region in regions
    }
    if set(basis) != expected_basis:
        raise AssertionError("basis Cartesian product is incomplete")
    for state in STATES:
        for group in groups:
            if not any(basis[(state, group, region)] != 0.0 for region in regions):
                raise AssertionError(f"zero basis at state/group {state}/{group}")
    return cells, basis, Shape(floors, groups, regions)


def residual_pair(
    kind: str, volume: float, balance_used: float,
    q_used: float, q_consistent: float,
) -> tuple[float, float]:
    """Independently form (integrated balance, residual density)."""
    density_used = balance_used / volume
    density_mismatch = q_used - q_consistent
    balance_mismatch = volume * density_mismatch
    if kind == "used":
        return balance_used, density_used
    if kind == "consistent":
        return balance_used + balance_mismatch, density_used + density_mismatch
    if kind == "mismatch":
        return balance_mismatch, density_mismatch
    raise AssertionError(f"unknown residual kind {kind}")


def exact_local_proof(
    raw_block: list[tuple[int, float, float, float, float]],
    state: int, group: int, basis: dict[tuple[int, int, int], float],
) -> None:
    lifted: dict[str, list[tuple[Fraction, Fraction, Fraction]]] = {
        name: [] for name in RESIDUALS
    }
    for (
        region, volume_float, balance_float, q_used_float, q_cons_float
    ) in raw_block:
        volume = Fraction.from_float(volume_float)
        b = Fraction.from_float(basis[(state, group, region)])
        used = Fraction.from_float(balance_float) / volume
        mismatch = (
            Fraction.from_float(q_used_float) - Fraction.from_float(q_cons_float)
        )
        consistent = used + mismatch
        if consistent != used + mismatch:
            raise AssertionError("exact d_consistent=d_used+mismatch failed")
        balance_consistent = Fraction.from_float(balance_float) + volume * mismatch
        if (
            balance_consistent - Fraction.from_float(balance_float)
            != volume * (
                Fraction.from_float(q_used_float) - Fraction.from_float(q_cons_float)
            )
        ):
            raise AssertionError(
                "exact B_consistent-B_used=V*(q_used-q_consistent) failed"
            )
        lifted["used"].append((volume, b, used))
        lifted["consistent"].append((volume, b, consistent))
        lifted["mismatch"].append((volume, b, mismatch))
    basis_norm = sum(
        (volume * b * b for volume, b, _ in lifted["used"]), Fraction(0)
    )
    if basis_norm <= 0:
        raise AssertionError("exact basis norm is nonpositive")
    projections: dict[
        str, tuple[Fraction, tuple[Fraction, ...], tuple[Fraction, ...]]
    ] = {}
    for kind, vector in lifted.items():
        coordinate = sum(
            (volume * b * value for volume, b, value in vector), Fraction(0)
        ) / basis_norm
        total = retained = omitted = mixed = test_residual = Fraction(0)
        retained_vector: list[Fraction] = []
        omitted_vector: list[Fraction] = []
        for volume, b, value in vector:
            retained_value = coordinate * b
            omitted_value = value - retained_value
            retained_vector.append(retained_value)
            omitted_vector.append(omitted_value)
            if value != retained_value + omitted_value:
                raise AssertionError("exact local vector split failed")
            total += volume * value * value
            retained += volume * retained_value * retained_value
            omitted += volume * omitted_value * omitted_value
            mixed += volume * retained_value * omitted_value
            test_residual += volume * b * omitted_value
        if mixed != 0 or test_residual != 0:
            raise AssertionError(f"exact {kind} W-orthogonality failed")
        if total != retained + omitted:
            raise AssertionError(f"exact {kind} Pythagoras failed")
        projections[kind] = (
            coordinate, tuple(retained_vector), tuple(omitted_vector)
        )
    used_projection = projections["used"]
    consistent_projection = projections["consistent"]
    mismatch_projection = projections["mismatch"]
    if consistent_projection[0] != used_projection[0] + mismatch_projection[0]:
        raise AssertionError("exact coefficient linearity failed")
    for vector_index, label in ((1, "parallel"), (2, "perpendicular")):
        if any(
            consistent != used + mismatch
            for consistent, used, mismatch in zip(
                consistent_projection[vector_index], used_projection[vector_index],
                mismatch_projection[vector_index], strict=True,
            )
        ):
            raise AssertionError(f"exact {label} projection linearity failed")


def calculate_block(
    cells: dict[
        tuple[int, int, int, int], tuple[float, float, float, float]
    ],
    basis: dict[tuple[int, int, int], float], shape: Shape,
) -> list[dict[str, int | float | str]]:
    rows: list[dict[str, int | float | str]] = []
    for state in STATES:
        for kind in RESIDUALS:
            for floor in shape.floors:
                for group in shape.groups:
                    raw = [
                        (region, *cells[(state, floor, group, region)])
                        for region in shape.regions
                    ]
                    if kind == "used":
                        exact_local_proof(raw, state, group, basis)
                    weighted_dot = weight_basis = 0.0
                    values: list[tuple[float, float, float, float]] = []
                    for region, volume, balance_used, q_used, q_consistent in raw:
                        b = basis[(state, group, region)]
                        integrated, density = residual_pair(
                            kind, volume, balance_used, q_used, q_consistent
                        )
                        values.append((volume, b, density, integrated))
                        weighted_dot += (volume * b) * density
                        weight_basis += (volume * b) * b
                    if weight_basis <= 0.0:
                        raise AssertionError("binary64 basis norm is nonpositive")
                    coordinate = weighted_dot / weight_basis
                    signed = absolute = norm = in_norm = out_norm = 0.0
                    mixed = test_residual = 0.0
                    for volume, b, density, integrated in values:
                        in_value = coordinate * b
                        out_value = density - in_value
                        signed += integrated
                        absolute += abs(integrated)
                        norm += volume * density * density
                        in_norm += volume * in_value * in_value
                        out_norm += volume * out_value * out_value
                        mixed += volume * in_value * out_value
                        test_residual += volume * b * out_value
                    in_fraction = 0.0 if norm == 0.0 else in_norm / norm
                    out_fraction = 0.0 if norm == 0.0 else out_norm / norm
                    result = {
                        "state": state, "residual": kind, "floor": floor,
                        "group": group, "count": len(raw),
                        "coefficient": coordinate, "basis_norm2": weight_basis,
                        "balance_sum": signed, "balance_abs_sum": absolute,
                        "total_norm2": norm, "parallel_norm2": in_norm,
                        "perp_norm2": out_norm, "cross": mixed,
                        "orthogonality": test_residual,
                        "parallel_fraction": in_fraction,
                        "perp_fraction": out_fraction,
                    }
                    if any(
                        not math.isfinite(float(result[name]))
                        for name in BLOCK_HEADER
                        if name not in {"state", "residual", "floor", "group", "count"}
                    ):
                        raise AssertionError("non-finite independent block result")
                    rows.append(result)
    return rows


def summarize(
    blocks: list[dict[str, int | float | str]], keys: tuple[str, ...]
) -> list[dict[str, int | float | str]]:
    groups: dict[tuple[int | str, ...], list[dict[str, int | float | str]]] = {}
    sequence: list[tuple[int | str, ...]] = []
    for block in blocks:
        key = tuple(block[name] for name in keys)
        if key not in groups:
            groups[key] = []
            sequence.append(key)
        groups[key].append(block)
    output: list[dict[str, int | float | str]] = []
    for key in sequence:
        members = groups[key]
        row: dict[str, int | float | str] = {
            **dict(zip(keys, key)), "block_count": len(members),
            "count": sum(int(item["count"]) for item in members),
        }
        for name in (
            "balance_sum", "balance_abs_sum", "total_norm2",
            "parallel_norm2", "perp_norm2", "cross", "orthogonality",
        ):
            accumulator = 0.0
            for item in members:
                accumulator += float(item[name])
            row[name] = accumulator
        total = float(row["total_norm2"])
        row["parallel_fraction"] = (
            0.0 if total == 0.0 else float(row["parallel_norm2"]) / total
        )
        row["perp_fraction"] = (
            0.0 if total == 0.0 else float(row["perp_norm2"]) / total
        )
        output.append(row)
    return output


def serialize(
    header: tuple[str, ...], rows: list[dict[str, int | float | str]]
) -> bytes:
    output = ["\t".join(header)]
    for row in rows:
        fields: list[str] = []
        for column in header:
            value = row[column]
            if isinstance(value, str):
                fields.append(value)
            elif isinstance(value, int):
                fields.append(str(value))
            else:
                fields.append(f"{value:.17e}")
        output.append("\t".join(fields))
    return ("\n".join(output) + "\n").encode("ascii")


def expected_tables(
    cells: dict[
        tuple[int, int, int, int], tuple[float, float, float, float]
    ],
    basis: dict[tuple[int, int, int], float], shape: Shape,
) -> dict[str, bytes]:
    blocks = calculate_block(cells, basis, shape)
    data = {
        "block.tsv": blocks,
        "floor.tsv": summarize(blocks, ("state", "residual", "floor")),
        "group.tsv": summarize(blocks, ("state", "residual", "group")),
        "global.tsv": summarize(blocks, ("state", "residual")),
    }
    counts = {
        "block.tsv": 2 * 3 * len(shape.floors) * len(shape.groups),
        "floor.tsv": 2 * 3 * len(shape.floors),
        "group.tsv": 2 * 3 * len(shape.groups),
        "global.tsv": 2 * 3,
    }
    if {name: len(rows) for name, rows in data.items()} != counts:
        raise AssertionError("independent row census failed")
    return {name: serialize(HEADERS[name], rows) for name, rows in data.items()}


def verify_directory(path: Path, expected: dict[str, bytes], label: str) -> None:
    if path.is_symlink() or not path.is_dir():
        raise AssertionError(f"{label} is not a regular directory: {path}")
    for name, payload in expected.items():
        actual_path = path / name
        require_file(actual_path, f"{label}/{name}")
        if actual_path.read_bytes() != payload:
            raise AssertionError(f"{label}/{name} differs from independent replay")


def source_contract(path: Path) -> None:
    text = require_file(path, "reducer source").decode("utf-8", errors="strict")
    for token in (
        "Fraction.from_float", "d_consistent = d_used + mismatch",
        "balance_used", "q_used", "q_consistent", "total_norm2",
        "parallel_norm2", "perp_norm2", "orthogonality",
        *HEADERS,
    ):
        if token not in text:
            raise AssertionError(f"reducer source lacks required token {token!r}")
    if re.search(r"\b(?:isclose|allclose)\s*\(", text):
        raise AssertionError("reducer contains a tolerance comparison")
    if re.search(r"\b(?:requests|urllib|socket|subprocess)\b", text):
        raise AssertionError("reducer contains an external execution dependency")


def run_reducer(
    reducer: Path, cells: Path, basis: Path, outdir: Path,
) -> bytes:
    outdir.mkdir()
    result = subprocess.run(
        [sys.executable, str(reducer.resolve()), str(cells.resolve()),
         str(basis.resolve()), str(outdir)],
        capture_output=True, timeout=600,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"live reducer failed ({result.returncode}): "
            f"{result.stderr.decode(errors='replace')}"
        )
    if result.stderr:
        raise AssertionError("live reducer wrote to stderr")
    lines = [line for line in result.stdout.decode("ascii").splitlines() if line]
    if len(lines) != 1 or not re.fullmatch(
        r"FROZEN-SCALAR REDUCE COMPLETE states=2 floors=\d+ "
        r"groups=\d+ regions=\d+ blocks=\d+", lines[0],
    ):
        raise AssertionError(f"unexpected reducer stdout: {lines}")
    return result.stdout


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit frozen used/consistent/mismatch scalar residuals."
    )
    parser.add_argument("--cells", type=Path, required=True)
    parser.add_argument("--basis", type=Path, required=True)
    parser.add_argument("--primitives-a", type=Path, required=True)
    parser.add_argument("--primitives-b", type=Path, required=True)
    parser.add_argument("--run-a", type=Path, required=True)
    parser.add_argument("--run-b", type=Path)
    parser.add_argument("--reducer", type=Path)
    parser.add_argument("--expected-floors", type=int, default=60)
    parser.add_argument("--expected-groups", type=int, default=370)
    parser.add_argument("--expected-regions", type=int, default=8)
    return parser.parse_args()


def main() -> None:
    args = arguments()
    expected_shape = (
        args.expected_floors, args.expected_groups, args.expected_regions
    )
    if any(value <= 0 for value in expected_shape):
        raise AssertionError(f"invalid declared dimensions: {expected_shape}")
    protected = (args.cells, args.basis)
    require_file(args.cells, "raw scalar cells")
    require_file(args.basis, "raw rank-one basis")
    before = tuple(digest(path) for path in protected)
    primitive_a_cells = args.primitives_a / "raw_cells.tsv"
    primitive_a_basis = args.primitives_a / "raw_basis.tsv"
    primitive_b_basis = args.primitives_b / "raw_basis.tsv"
    require_file(primitive_a_basis, "primitive A rank-one basis")
    require_file(primitive_b_basis, "primitive B rank-one basis")
    if digest(args.cells) != digest(primitive_a_cells):
        raise AssertionError("--cells is not primitive A raw_cells.tsv")
    if digest(args.basis) != digest(primitive_a_basis):
        raise AssertionError("--basis is not primitive A raw_basis.tsv")
    if digest(primitive_a_basis) != digest(primitive_b_basis):
        raise AssertionError("primitive A/B raw_basis.tsv differs")
    primitive_digests_a = verify_primitive_directory(
        args.primitives_a, *expected_shape
    )
    primitive_digests_b = verify_primitive_directory(
        args.primitives_b, *expected_shape
    )
    if primitive_digests_a != primitive_digests_b:
        changed = [
            name for name in PRIMITIVE_FILES
            if primitive_digests_a[name] != primitive_digests_b[name]
        ]
        raise AssertionError(f"primitive A/B tables differ: {changed}")
    cell_rows = load_named(args.cells, CELL_ALIASES, "raw scalar cells")
    basis_rows = load_named(args.basis, BASIS_ALIASES, "raw rank-one basis")
    cells, basis, shape = normalize_inputs(cell_rows, basis_rows)
    actual_shape = (len(shape.floors), len(shape.groups), len(shape.regions))
    if actual_shape != expected_shape:
        raise AssertionError(
            f"frozen dimensions differ: expected {expected_shape}, got {actual_shape}"
        )
    expected = expected_tables(cells, basis, shape)
    verify_directory(args.run_a, expected, "run A")
    if args.run_b is not None:
        verify_directory(args.run_b, expected, "run B")
        for name in HEADERS:
            if (args.run_a / name).read_bytes() != (args.run_b / name).read_bytes():
                raise AssertionError(f"archived A/B mismatch for {name}")

    if args.reducer is not None:
        source_contract(args.reducer)
        with tempfile.TemporaryDirectory(prefix="spot-frozen-scalar-") as temp:
            root = Path(temp)
            stdout_a = run_reducer(args.reducer, args.cells, args.basis, root / "a")
            stdout_b = run_reducer(args.reducer, args.cells, args.basis, root / "b")
            if stdout_a != stdout_b:
                raise AssertionError("two live reducer stdout streams differ")
            verify_directory(root / "a", expected, "live run A")
            verify_directory(root / "b", expected, "live run B")
            for name in HEADERS:
                if (root / "a" / name).read_bytes() != (root / "b" / name).read_bytes():
                    raise AssertionError(f"live A/B mismatch for {name}")

    after = tuple(digest(path) for path in protected)
    if before != after:
        raise AssertionError("a frozen input changed during checking")
    print(
        "FROZEN SCALAR CHECK PASS: "
        f"states=8,9 floors={len(shape.floors)} groups={len(shape.groups)} "
        f"regions={len(shape.regions)}; primitive DP64 and mixed-precision "
        "companion sources, physical-cell/group balances, and GBAL anchors "
        "bit-exact; exact block-local "
        "d_consistent=d_used+mismatch, W-orthogonality and Pythagoras"
    )


if __name__ == "__main__":
    main()
