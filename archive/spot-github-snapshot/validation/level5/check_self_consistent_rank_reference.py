#!/usr/bin/env python3
"""Independent replay and exact-table checker for the frozen rank reference."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import importlib
import io
import math
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET


CELL_RATE_NAMES = tuple(
    f"cell_rate_{floor}_{cell}" for floor in range(1, 4) for cell in range(1, 5)
)
CELL_FRACTION_NAMES = tuple(
    f"cell_fraction_{floor}_{cell}"
    for floor in range(1, 4) for cell in range(1, 5)
)


def paired(names: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(item for name in names for item in (name, f"{name}_f64_hex"))


SPOD_HEADER = (
    "keff", "keff_f32_hex", "global_balance", "global_balance_f32_hex",
    "global_balance_max", "global_balance_max_f32_hex", "phi_min",
    "phi_min_f32_hex", "negative_mass", "negative_mass_f32_hex",
    "nonpositive_count", "active_scalar_count", "fission_group_count",
    "min_active_flux", "min_active_flux_f32_hex", "total_rate",
    "total_rate_f64_hex", "rate1", "rate1_f64_hex", "rate2",
    "rate2_f64_hex", "rate3", "rate3_f64_hex", "fraction1",
    "fraction1_f64_hex", "fraction2", "fraction2_f64_hex", "fraction3",
    "fraction3_f64_hex", "cell_total_rate", "cell_total_rate_f64_hex",
) + paired(CELL_RATE_NAMES) + paired(CELL_FRACTION_NAMES)
REFERENCE_HEADER = (
    "keff", "keff_f64_hex", "keff_std", "keff_std_f64_hex",
    "sigma_rho_pcm", "sigma_rho_pcm_f64_hex", "total_rate",
    "total_rate_f64_hex", "rate1", "rate1_f64_hex", "rate2",
    "rate2_f64_hex", "rate3", "rate3_f64_hex", "fraction1",
    "fraction1_f64_hex", "fraction2", "fraction2_f64_hex", "fraction3",
    "fraction3_f64_hex", "cell_total_rate", "cell_total_rate_f64_hex",
) + paired(CELL_RATE_NAMES) + paired(CELL_FRACTION_NAMES)
RESULT_FILES = (
    "reference_observables.tsv", "candidate_observables.tsv",
    "comparison.tsv", "fuel_cell_observables.tsv",
    "fuel_cell_comparison.tsv", "classification.tsv",
)

# Duplicated deliberately rather than imported from the runner, protocol,
# extractor, or reducer.  The independent checker binds every scientific byte
# in the Level-4 parent before interpreting any XML or statepoint value.
LEVEL4_SHA256 = {
    "dragon370.mgx": (
        "d561c4862b112764e6aae841744f07d287dce5683dc428ec2bdef9b3ed73a9af"
    ),
    "export.err": (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    ),
    "export.log": (
        "45969a0d62cbcccfd8e91fe55824b35ab2fb87997c3cbca9b501552f228969c8"
    ),
    "openmc/geometry.xml": (
        "90b9314234159946d197ae25b8a18cbc1a0fe3130169fb4ea22d4526935f0530"
    ),
    "openmc/level4_summary.json": (
        "2bc03ba7f3a89543eee0dcde6979c9f3a21be50d50c33c144330fc7a84b66e67"
    ),
    "openmc/materials.xml": (
        "837829e1d9d4fe19160242fc716cfcbb28614cf844be69dbc4a599e10b1e69d8"
    ),
    "openmc/mgxs.h5": (
        "39295149dc2f819f1a62d799a6f6d5f7d08fe6abefc42d48908c3fd5227ccc56"
    ),
    "openmc/settings.xml": (
        "126d7f8b235e3313cc2b93347f806244e4877015170b82f57b7b61a488c034a8"
    ),
    "openmc/statepoint.200.h5": (
        "97517e81043e15e39d15d5e9bdaa44f698a2f4cef2f021948623a2c3105d1b89"
    ),
    "openmc/summary.h5": (
        "9482123e065d97f6421daf41015e49725c69ae3e900c0bcc7f40f08a1f00358f"
    ),
    "openmc/tallies.out": (
        "68e6e1275ec4cffae125ce6810e50a0ed0ad5c5db20fd5eab42fd7e2955fb680"
    ),
    "openmc/tallies.xml": (
        "f3559beec27f220effa4575562b5bcc6b1fb1622df2f46c716d2db9e01c938af"
    ),
    "openmc/transfer_audit.json": (
        "254a85b9bc04e440ed1b8212bbd0c35053545e563ba4404bb279fb0a51d37309"
    ),
}
OPENMC_TALLIES = (
    (1, "floor1_nu_fission", (2, 3, 4, 5)),
    (2, "floor2_nu_fission", (10, 11, 12, 13)),
    (3, "floor3_nu_fission", (18, 19, 20, 21)),
)
OPENMC_STATEPOINT_VERSION = (0, 15, 4)
OPENMC_RUN = {
    "n_particles": 20000,
    "n_batches": 200,
    "n_inactive": 50,
    "current_batch": 200,
    "n_realizations": 150,
    "generations_per_batch": 1,
    "seed": 731942,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_level4_sha256(reference_dir: Path) -> None:
    """Independently bind the complete 13-file frozen Level-4 parent."""
    level4 = reference_dir.parent
    if (reference_dir.name != "openmc" or not reference_dir.is_dir()
            or reference_dir.is_symlink() or not level4.is_dir()
            or level4.is_symlink()):
        raise ValueError("invalid Level-4 reference directory")
    actual: list[str] = []
    for path in level4.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Level-4 reference contains a symlink: {path}")
        if path.is_file():
            actual.append(path.relative_to(level4).as_posix())
    expected = sorted(LEVEL4_SHA256)
    if sorted(actual) != expected:
        raise ValueError("Level-4 reference must contain exactly 13 fixed files")
    for relative, expected_digest in LEVEL4_SHA256.items():
        path = level4 / relative
        if sha256(path) != expected_digest:
            raise ValueError(f"Level-4 SHA-256 mismatch: {relative}")


def xml_root(path: Path, expected_tag: str) -> ET.Element:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as error:
        raise ValueError(f"cannot parse frozen XML: {path}") from error
    if root.tag != expected_tag or root.attrib:
        raise ValueError(f"unexpected frozen XML root: {path}")
    return root


def single_child(parent: ET.Element, tag: str, owner: str) -> ET.Element:
    children = parent.findall(tag)
    if len(children) != 1:
        raise ValueError(f"exactly one {tag} expected in {owner}")
    return children[0]


def child_text(parent: ET.Element, tag: str, owner: str) -> str:
    child = single_child(parent, tag, owner)
    if child.attrib or list(child):
        raise ValueError(f"plain {tag} value expected in {owner}")
    return (child.text or "").strip()


def float_tokens(token: str, owner: str) -> tuple[float, ...]:
    try:
        values = tuple(float(value) for value in token.split())
    except ValueError as error:
        raise ValueError(f"invalid floating coefficients in {owner}") from error
    if not values or any(not math.isfinite(value) for value in values):
        raise ValueError(f"invalid floating coefficients in {owner}")
    return values


def integer_tokens(token: str, owner: str) -> tuple[int, ...]:
    try:
        values = tuple(int(value) for value in token.split())
    except ValueError as error:
        raise ValueError(f"invalid region expression in {owner}") from error
    if not values:
        raise ValueError(f"empty region expression in {owner}")
    return values


def verify_openmc_xml(reference_dir: Path) -> None:
    """Bind the physical map without using OpenMC or extractor code."""
    settings = xml_root(reference_dir / "settings.xml", "settings")
    expected_settings = {
        "run_mode": "eigenvalue",
        "particles": "20000",
        "batches": "200",
        "inactive": "50",
        "energy_mode": "multi-group",
        "max_order": "2",
        "seed": "731942",
        "survival_biasing": "true",
    }
    tags = Counter(child.tag for child in settings)
    for tag, expected in expected_settings.items():
        if tags[tag] != 1 or child_text(settings, tag, "settings") != expected:
            raise ValueError(f"frozen OpenMC setting changed: {tag}")

    geometry = xml_root(reference_dir / "geometry.xml", "geometry")
    cells = geometry.findall("cell")
    surfaces = geometry.findall("surface")
    if len(cells) != 24 or len(surfaces) != 17:
        raise ValueError("frozen geometry must contain 24 cells and 17 surfaces")
    try:
        cell_by_id = {int(cell.attrib["id"]): cell for cell in cells}
        surface_by_id = {
            int(surface.attrib["id"]): surface for surface in surfaces
        }
    except (KeyError, ValueError) as error:
        raise ValueError("invalid frozen geometry identifier") from error
    if (len(cell_by_id) != 24 or tuple(sorted(cell_by_id)) != tuple(range(1, 25))
            or len(surface_by_id) != 17
            or tuple(sorted(surface_by_id)) != tuple(range(1, 18))):
        raise ValueError("frozen geometry identifiers changed")

    # OpenMC names regions from the centre outward.  The selected fuel rings
    # are regions 2..5, whereas SPOD numbers them 7..4 from the outside in.
    hex_halfspaces = (-1, 2, -3, -6, 4, 5)
    for floor in range(1, 4):
        for region in range(2, 6):
            cell_id = (floor - 1) * 8 + region
            material_id = (floor - 1) * 8 + (9 - region)
            cell = cell_by_id[cell_id]
            expected_region = (
                13 + floor, -(14 + floor), region + 5, -(region + 6),
                *hex_halfspaces,
            )
            if (set(cell.attrib) != {
                    "id", "name", "material", "region", "universe"}):
                raise ValueError(f"cell attributes changed for {cell_id}")
            if (cell.get("name") != f"floor{floor}_region{region}"
                    or cell.get("material") != str(material_id)
                    or cell.get("universe") != "1"
                    or integer_tokens(cell.get("region") or "", f"cell {cell_id}")
                    != expected_region):
                raise ValueError(f"fuel-cell geometry meaning changed: {cell_id}")

    reflective_surfaces = {
        1: ("y-plane", (0.5350000017035589,)),
        2: ("y-plane", (-0.5350000017035589,)),
        3: ("plane", (1.7320508075688772, 1.0, 0.0,
                      1.0700000034071178)),
        4: ("plane", (-1.7320508075688772, 1.0, 0.0,
                      -1.0700000034071178)),
        5: ("plane", (1.7320508075688772, 1.0, 0.0,
                      -1.0700000034071178)),
        6: ("plane", (-1.7320508075688772, 1.0, 0.0,
                      1.0700000034071178)),
    }
    for surface_id, (kind, coefficients) in reflective_surfaces.items():
        surface = surface_by_id[surface_id]
        if (set(surface.attrib) != {"id", "type", "boundary", "coeffs"}
                or surface.get("type") != kind
                or surface.get("boundary") != "reflective"
                or float_tokens(surface.get("coeffs") or "",
                                f"surface {surface_id}") != coefficients):
            raise ValueError(f"reflective radial surface changed: {surface_id}")

    radii = (0.11, 0.308712, 0.381084, 0.412536, 0.4225, 0.435, 0.485)
    for surface_id, radius in zip(range(7, 14), radii, strict=True):
        surface = surface_by_id[surface_id]
        if (set(surface.attrib) != {"id", "type", "coeffs"}
                or surface.get("type") != "z-cylinder"
                or float_tokens(surface.get("coeffs") or "",
                                f"surface {surface_id}") != (0.0, 0.0, radius)):
            raise ValueError(f"cylindrical radial surface changed: {surface_id}")
    for surface_id, height in zip(
            range(14, 18), (0.0, 50.0, 100.0, 150.0), strict=True):
        surface = surface_by_id[surface_id]
        boundary = "vacuum" if surface_id in (14, 17) else None
        keys = {"id", "type", "coeffs"}
        if boundary is not None:
            keys.add("boundary")
        if (set(surface.attrib) != keys or surface.get("type") != "z-plane"
                or surface.get("boundary") != boundary
                or float_tokens(surface.get("coeffs") or "",
                                f"surface {surface_id}") != (height,)):
            raise ValueError(f"axial surface changed: {surface_id}")

    materials_root = xml_root(reference_dir / "materials.xml", "materials")
    materials = materials_root.findall("material")
    if len(materials) != 24:
        raise ValueError("frozen materials must contain 24 mixtures")
    try:
        material_by_id = {
            int(material.attrib["id"]): material for material in materials
        }
    except (KeyError, ValueError) as error:
        raise ValueError("invalid frozen material identifier") from error
    if (len(material_by_id) != 24
            or tuple(sorted(material_by_id)) != tuple(range(1, 25))):
        raise ValueError("frozen material identifiers changed")
    for material_id, material in material_by_id.items():
        floor = (material_id - 1) // 8 + 1
        mixture = (material_id - 1) % 8 + 1
        name = f"s{floor}_m{mixture}"
        if set(material.attrib) != {"id", "name"} or material.get("name") != name:
            raise ValueError(f"material name meaning changed: {material_id}")
        if Counter(child.tag for child in material) != {
                "density": 1, "macroscopic": 1}:
            raise ValueError(f"material structure changed: {material_id}")
        density = single_child(material, "density", f"material {material_id}")
        macroscopic = single_child(
            material, "macroscopic", f"material {material_id}")
        if (density.attrib != {"value": "1.0", "units": "macro"}
                or macroscopic.attrib != {"name": name}
                or list(density) or list(macroscopic)):
            raise ValueError(f"material data meaning changed: {material_id}")


def bits64(value: float) -> str:
    return struct.pack(">d", value).hex().upper()


def bits32_value(token: str) -> float:
    try:
        raw = bytes.fromhex(token)
    except ValueError as error:
        raise ValueError("invalid binary32 hexadecimal token") from error
    if len(raw) != 4:
        raise ValueError("binary32 token must contain four bytes")
    return float(struct.unpack(">f", raw)[0])


def decimal(value: float) -> str:
    return f"{value:.17e}"


def add_left(values: list[float]) -> float:
    total = 0.0
    for value in values:
        total += value
    return total


def one_row(path: Path, header: tuple[str, ...]) -> dict[str, str]:
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if tuple(reader.fieldnames or ()) != header:
            raise ValueError(f"unexpected header in {path}")
        rows = list(reader)
    if len(rows) != 1 or None in rows[0]:
        raise ValueError(f"one complete row expected in {path}")
    return rows[0]


def number(row: dict[str, str], name: str) -> float:
    try:
        value = float(row[name])
    except (KeyError, ValueError) as error:
        raise ValueError(f"invalid {name}") from error
    if not math.isfinite(value):
        raise ValueError(f"non-finite {name}")
    return value


def integer(row: dict[str, str], name: str) -> int:
    try:
        value = int(row[name])
    except (KeyError, ValueError) as error:
        raise ValueError(f"invalid integer {name}") from error
    if row[name] != str(value):
        raise ValueError(f"non-canonical integer {name}")
    return value


def f64(row: dict[str, str], name: str) -> float:
    value = number(row, name)
    if bits64(value) != row[f"{name}_f64_hex"]:
        raise ValueError(f"binary64 mismatch for {name}")
    return value


def f32(row: dict[str, str], name: str) -> float:
    value = number(row, name)
    if bits32_value(row[f"{name}_f32_hex"]) != value:
        raise ValueError(f"binary32 mismatch for {name}")
    return value


def read_candidate(path: Path) -> dict[str, object]:
    row = one_row(path, SPOD_HEADER)
    values = {name: f32(row, name) for name in (
        "keff", "global_balance", "global_balance_max", "phi_min",
        "negative_mass", "min_active_flux")}
    rates = [f64(row, f"rate{index}") for index in range(1, 4)]
    fractions = [f64(row, f"fraction{index}") for index in range(1, 4)]
    total = f64(row, "total_rate")
    cell_rates = [f64(row, name) for name in CELL_RATE_NAMES]
    cell_fractions = [f64(row, name) for name in CELL_FRACTION_NAMES]
    cell_total = f64(row, "cell_total_rate")
    if (integer(row, "nonpositive_count") != 0
            or integer(row, "active_scalar_count") != 177600
            or integer(row, "fission_group_count") != 370):
        raise ValueError("candidate census or positivity record changed")
    if (values["keff"] <= 0.0 or values["global_balance"] < 0.0
            or values["global_balance_max"] < 0.0
            or values["phi_min"] <= 0.0 or values["negative_mass"] != 0.0
            or values["min_active_flux"] <= 0.0
            or total <= 0.0 or cell_total <= 0.0
            or any(value <= 0.0 for value in
                   rates + fractions + cell_rates + cell_fractions)):
        raise ValueError("invalid candidate physical value")
    if bits64((rates[0] + rates[1]) + rates[2]) != bits64(total):
        raise ValueError("candidate rates do not close")
    if any(bits64(rate / total) != bits64(fraction)
           for rate, fraction in zip(rates, fractions, strict=True)):
        raise ValueError("candidate fractions do not close")
    if bits64(add_left(cell_rates)) != bits64(cell_total):
        raise ValueError("candidate fuel-cell rates do not close")
    if any(bits64(rate / cell_total) != bits64(fraction)
           for rate, fraction in zip(cell_rates, cell_fractions, strict=True)):
        raise ValueError("candidate fuel-cell fractions do not close")
    return {**values, "rates": rates, "fractions": fractions,
            "total_rate": total, "cell_rates": cell_rates,
            "cell_fractions": cell_fractions, "cell_total_rate": cell_total}


def read_reference(path: Path) -> dict[str, object]:
    row = one_row(path, REFERENCE_HEADER)
    values = {name: f64(row, name) for name in
              ("keff", "keff_std", "sigma_rho_pcm", "total_rate")}
    rates = [f64(row, f"rate{index}") for index in range(1, 4)]
    fractions = [f64(row, f"fraction{index}") for index in range(1, 4)]
    cell_rates = [f64(row, name) for name in CELL_RATE_NAMES]
    cell_fractions = [f64(row, name) for name in CELL_FRACTION_NAMES]
    cell_total = f64(row, "cell_total_rate")
    if (values["keff"] <= 0.0 or values["keff_std"] < 0.0
            or values["sigma_rho_pcm"] < 0.0
            or values["total_rate"] <= 0.0 or cell_total <= 0.0
            or any(value <= 0.0 for value in
                   rates + fractions + cell_rates + cell_fractions)):
        raise ValueError("invalid reference physical value")
    if bits64((rates[0] + rates[1]) + rates[2]) != bits64(values["total_rate"]):
        raise ValueError("reference rates do not close")
    if any(bits64(rate / values["total_rate"]) != bits64(fraction)
           for rate, fraction in zip(rates, fractions, strict=True)):
        raise ValueError("reference fractions do not close")
    if bits64(add_left(cell_rates)) != bits64(cell_total):
        raise ValueError("reference fuel-cell rates do not close")
    if any(bits64(rate / cell_total) != bits64(fraction)
           for rate, fraction in zip(cell_rates, cell_fractions, strict=True)):
        raise ValueError("reference fuel-cell fractions do not close")
    sigma = 1.0e5 * values["keff_std"] / (values["keff"] * values["keff"])
    if bits64(sigma) != bits64(values["sigma_rho_pcm"]):
        raise ValueError("reference reactivity sigma does not close")
    return {**values, "rates": rates, "fractions": fractions,
            "cell_rates": cell_rates, "cell_fractions": cell_fractions,
            "cell_total_rate": cell_total}


def require_same_f64(actual: float, expected: float, owner: str) -> None:
    if bits64(actual) != bits64(expected):
        raise ValueError(f"statepoint/reference raw binary64 mismatch: {owner}")


def verify_openmc_statepoint(openmc: object, reference_dir: Path,
                             reference_raw: Path) -> None:
    """Rebuild the reference directly, without importing either producer."""
    reference = read_reference(reference_raw)
    statepoint_factory = getattr(openmc, "StatePoint", None)
    cell_filter_type = getattr(openmc, "CellFilter", None)
    if statepoint_factory is None or cell_filter_type is None:
        raise ValueError("incomplete OpenMC Python API")
    statepoint_path = reference_dir / "statepoint.200.h5"
    with statepoint_factory(statepoint_path, autolink=False) as statepoint:
        try:
            version = tuple(int(value) for value in statepoint.version)
            run = {
                name: int(getattr(statepoint, name))
                for name in OPENMC_RUN
            }
        except (AttributeError, TypeError, ValueError) as error:
            raise ValueError("invalid frozen statepoint metadata") from error
        if version != OPENMC_STATEPOINT_VERSION:
            raise ValueError("frozen statepoint version changed")
        if run != OPENMC_RUN or statepoint.run_mode != "eigenvalue":
            raise ValueError("frozen statepoint run controls changed")
        try:
            generations = tuple(float(value) for value in statepoint.k_generation)
        except (AttributeError, TypeError, ValueError) as error:
            raise ValueError("invalid frozen statepoint generation history") from error
        if (len(generations) != OPENMC_RUN["n_batches"]
                or any(not math.isfinite(value) or value <= 0.0
                       for value in generations)):
            raise ValueError("frozen statepoint generation history changed")

        tallies = list(statepoint.tallies.values())
        if len(tallies) != 3:
            raise ValueError("exactly three frozen statepoint tallies expected")
        try:
            tally_by_id = {int(tally.id): tally for tally in tallies}
        except (AttributeError, TypeError, ValueError) as error:
            raise ValueError("invalid frozen statepoint tally identifier") from error
        if len(tally_by_id) != 3 or tuple(sorted(tally_by_id)) != (1, 2, 3):
            raise ValueError("frozen statepoint tally identifiers changed")

        rates: list[float] = []
        cell_rates: list[float] = []
        for tally_id, name, cell_ids in OPENMC_TALLIES:
            tally = tally_by_id[tally_id]
            filters = list(tally.filters)
            if (tally.name != name or tally.estimator != "tracklength"
                    or list(tally.nuclides) != ["total"]
                    or list(tally.scores) != ["nu-fission"]
                    or len(filters) != 1
                    or not isinstance(filters[0], cell_filter_type)
                    or tuple(int(value) for value in filters[0].bins) != cell_ids
                    or int(tally.num_realizations)
                    != OPENMC_RUN["n_realizations"]):
                raise ValueError(f"statepoint tally semantics changed: {name}")
            mean = tally.mean
            if tuple(int(value) for value in mean.shape) != (4, 1, 1):
                raise ValueError(f"statepoint tally shape changed: {name}")
            values = [float(value) for value in mean.reshape(-1)]
            if (len(values) != 4
                    or any(not math.isfinite(value) or value <= 0.0
                           for value in values)):
                raise ValueError(f"invalid statepoint tally values: {name}")
            cell_rates.extend(values)
            rates.append(add_left(values))

        keff = float(statepoint.keff.nominal_value)
        keff_std = float(statepoint.keff.std_dev)
        if (not math.isfinite(keff) or keff <= 0.0
                or not math.isfinite(keff_std) or keff_std < 0.0):
            raise ValueError("invalid statepoint eigenvalue")

    total_rate = add_left(rates)
    fractions = [rate / total_rate for rate in rates]
    cell_total_rate = add_left(cell_rates)
    cell_fractions = [rate / cell_total_rate for rate in cell_rates]
    sigma_rho_pcm = 1.0e5 * keff_std / (keff * keff)

    require_same_f64(keff, float(reference["keff"]), "keff")
    require_same_f64(keff_std, float(reference["keff_std"]), "keff_std")
    require_same_f64(
        sigma_rho_pcm, float(reference["sigma_rho_pcm"]), "sigma_rho_pcm")
    require_same_f64(
        total_rate, float(reference["total_rate"]), "total_rate")
    require_same_f64(
        cell_total_rate, float(reference["cell_total_rate"]), "cell_total_rate")
    for index, (actual, expected) in enumerate(zip(
            rates, list(reference["rates"]), strict=True), start=1):
        require_same_f64(actual, float(expected), f"rate{index}")
    for index, (actual, expected) in enumerate(zip(
            fractions, list(reference["fractions"]), strict=True), start=1):
        require_same_f64(actual, float(expected), f"fraction{index}")
    for name, actual, expected in zip(
            CELL_RATE_NAMES, cell_rates, list(reference["cell_rates"]),
            strict=True):
        require_same_f64(actual, float(expected), name)
    for name, actual, expected in zip(
            CELL_FRACTION_NAMES, cell_fractions,
            list(reference["cell_fractions"]), strict=True):
        require_same_f64(actual, float(expected), name)


def classify(first: tuple[float, ...], second: tuple[float, ...]) -> str:
    if first == second:
        return "RANK2-CENTRAL-EQUAL"
    if all(right <= left for left, right in zip(first, second, strict=True)):
        return "RANK2-CENTRAL-PARETO-IMPROVES"
    if all(right >= left for left, right in zip(first, second, strict=True)):
        return "RANK2-CENTRAL-PARETO-WORSE"
    return "RANK2-CENTRAL-TRADEOFF"


def table_bytes(header: list[str], rows: list[list[str]]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode()


def expected_tables(reference_path: Path, rank1_path: Path,
                    rank2_path: Path) -> dict[str, bytes]:
    reference = read_reference(reference_path)
    candidates = {1: read_candidate(rank1_path), 2: read_candidate(rank2_path)}
    ref_rates = list(reference["rates"])
    ref_fractions = list(reference["fractions"])
    ref_cell_rates = list(reference["cell_rates"])
    ref_cell_fractions = list(reference["cell_fractions"])
    reference_row = [decimal(float(reference[name])) for name in
                     ("keff", "keff_std", "sigma_rho_pcm", "total_rate",
                      "cell_total_rate")]
    reference_row.extend(decimal(value) for value in ref_rates)
    reference_row.extend(decimal(value) for value in ref_fractions)
    tables = {"reference_observables.tsv": table_bytes([
        "keff", "keff_standard_deviation", "reactivity_sigma_pcm",
        "total_rate", "fuel_cell_total_rate", "floor1_rate", "floor2_rate", "floor3_rate",
        "floor1_fraction", "floor2_fraction", "floor3_fraction",
    ], [reference_row])}

    candidate_rows: list[list[str]] = []
    comparison_rows: list[list[str]] = []
    cell_observable_rows: list[list[str]] = []
    cell_comparison_rows: list[list[str]] = []
    errors: dict[int, tuple[float, float, float]] = {}
    for offset, (rate, fraction) in enumerate(zip(
            ref_cell_rates, ref_cell_fractions, strict=True)):
        cell_observable_rows.append([
            "openmc", "NA", str(offset // 4 + 1), str(offset % 4 + 1),
            decimal(rate), decimal(fraction),
        ])
    for rank, data in candidates.items():
        rates = list(data["rates"])
        fractions = list(data["fractions"])
        cell_rates = list(data["cell_rates"])
        cell_fractions = list(data["cell_fractions"])
        candidate_rows.append([
            str(rank), decimal(float(data["keff"])),
            decimal(float(data["global_balance"])),
            decimal(float(data["global_balance_max"])),
            decimal(float(data["phi_min"])),
            decimal(float(data["min_active_flux"])),
            decimal(float(data["total_rate"])),
            decimal(float(data["cell_total_rate"])),
            *(decimal(value) for value in rates),
            *(decimal(value) for value in fractions),
        ])
        delta_rho = 1.0e5 * (1.0 / float(reference["keff"])
                             - 1.0 / float(data["keff"]))
        floor_delta = [value - ref for value, ref in
                       zip(fractions, ref_fractions, strict=True)]
        cell_delta = [value - ref for value, ref in
                      zip(cell_fractions, ref_cell_fractions, strict=True)]
        errors[rank] = (
            abs(delta_rho), max(abs(value) for value in floor_delta),
            max(abs(value) for value in cell_delta),
        )
        comparison_rows.append([
            str(rank), decimal(delta_rho), decimal(abs(delta_rho)),
            *(decimal(value) for value in floor_delta),
            decimal(errors[rank][1]), decimal(errors[rank][2]),
        ])
        for offset, (rate, fraction, difference) in enumerate(zip(
                cell_rates, cell_fractions, cell_delta, strict=True)):
            floor = offset // 4 + 1
            cell = offset % 4 + 1
            cell_observable_rows.append([
                "spod", str(rank), str(floor), str(cell), decimal(rate),
                decimal(fraction),
            ])
            cell_comparison_rows.append([
                str(rank), str(floor), str(cell), decimal(difference),
            ])
    tables["candidate_observables.tsv"] = table_bytes([
        "rank", "keff", "global_balance", "global_balance_max", "phi_min",
        "min_active_flux", "total_rate", "fuel_cell_total_rate", "floor1_rate", "floor2_rate",
        "floor3_rate", "floor1_fraction", "floor2_fraction",
        "floor3_fraction",
    ], candidate_rows)
    tables["comparison.tsv"] = table_bytes([
        "rank", "reactivity_difference_pcm", "reactivity_absolute_error_pcm",
        "floor1_fraction_difference", "floor2_fraction_difference",
        "floor3_fraction_difference", "maximum_floor_fraction_absolute_error",
        "maximum_fuel_cell_fraction_absolute_error",
    ], comparison_rows)
    tables["fuel_cell_observables.tsv"] = table_bytes([
        "source", "rank", "floor", "fuel_cell", "raw_rate",
        "normalized_fraction",
    ], cell_observable_rows)
    tables["fuel_cell_comparison.tsv"] = table_bytes([
        "rank", "floor", "fuel_cell", "normalized_fraction_difference",
    ], cell_comparison_rows)
    tables["classification.tsv"] = table_bytes([
        "classification", "accuracy_gate", "weights", "fitted_parameters",
    ], [[classify(errors[1], errors[2]), "NONE", "NONE", "NONE"]])
    return tables


def verify_protocol(protocol: Path, lock: Path) -> None:
    tokens = lock.read_text().splitlines()
    if len(tokens) != 1:
        raise ValueError("protocol lock must contain exactly one line")
    parts = tokens[0].split()
    if len(parts) != 2 or parts[1] != (
            "validation/level5/self_consistent_rank_reference_protocol.md"):
        raise ValueError("protocol lock path changed")
    if parts[0] != sha256(protocol):
        raise ValueError("protocol lock mismatch")


def verify_static_contract(source: Path, sporate_source: Path,
                           extractor: Path, reducer: Path) -> None:
    source_text = source.read_text()
    if re.search(r"\b(?:LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|"
                 r"LCMDEL|LCMEXP|REDPUT)\s*\(", source_text, re.IGNORECASE):
        raise ValueError("Ganlib reader contains a mutation call")
    if re.search(r"^\s*(?:call\s+)?(?:SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU|"
                 r"DRAGON)\s*[:(]", source_text, re.IGNORECASE | re.MULTILINE):
        raise ValueError("Ganlib reader contains a solver call")
    for token in ("expected_groups=370", "expected_regions=480",
                  "expected_unknowns=1992", "expected_fission_components=32",
                  "expected_fuel_cells=4", "jcell=8-irad",
                  "ibm/=(isnap-1)*expected_regions_2d+irad",
                  "doigr=1,expected_groups", "doireg=1,expected_regions",
                  "doifis=1,expected_fission_components",
                  "rate(isnap)=rate(isnap)+",
                  "total_rate=total_rate+rate(isnap)",
                  "cell_total_rate=cell_total_rate+cell_rate(isnap,jcell)"):
        if token not in source_text.replace(" ", ""):
            raise ValueError(f"Ganlib reader contract token missing: {token}")
    production = sporate_source.read_text().replace(" ", "").lower()
    for token in ("doigr=1,ngrp", "doireg=1,nreg", "doifis=1,nfis",
                  "nusigf=nusigf+real(nufis((ifis-1)*nmix+ibm),dp)",
                  "rate(isnap)=rate(isnap)+real(volume(ireg),dp)*",
                  "total_rate=total_rate+rate(isnap)"):
        if token not in production:
            raise ValueError(f"production SPORATE contract token missing: {token}")
    extractor_text = extractor.read_text()
    if "openmc.StatePoint" not in extractor_text:
        raise ValueError("OpenMC extractor must read a frozen StatePoint")
    if re.search(r"\b(?:openmc\.run|model\.run|Model\.run|subprocess\.)",
                 extractor_text, re.IGNORECASE):
        raise ValueError("OpenMC extractor contains a run or subprocess call")
    code = extractor_text + "\n" + reducer.read_text()
    forbidden = ("PREDECLARED_REACTIVITY_ACCEPTANCE", "ACCEPTANCE_LIMIT",
                 "UNCERTAINTY_MULTIPLIER", "ERROR_WEIGHT", "FITTED_CUTOFF")
    if any(token in code.upper() for token in forbidden):
        raise ValueError("comparison code contains a forbidden accuracy control")


def run_checked(command: list[str], cwd: Path | None = None) -> None:
    result = subprocess.run(command, cwd=cwd, check=False,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise ValueError(
            f"command failed ({result.returncode}): {' '.join(command)}\n"
            + result.stdout.decode(errors="replace")
            + result.stderr.decode(errors="replace"))


def compare_file(actual: Path, expected: bytes, owner: str) -> None:
    if actual.read_bytes() != expected:
        raise ValueError(f"{owner} is not byte-identical to independent rebuild")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--sporate-source", type=Path, required=True)
    parser.add_argument("--extractor", type=Path, required=True)
    parser.add_argument("--reducer", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-lock", type=Path, required=True)
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--reference-raw", type=Path, required=True)
    for branch in ("rank1-a", "rank1-b", "rank2-a", "rank2-b"):
        parser.add_argument(f"--{branch}-dir", type=Path, required=True)
        parser.add_argument(f"--{branch}-raw", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()

    verify_protocol(args.protocol, args.protocol_lock)
    verify_static_contract(
        args.source, args.sporate_source, args.extractor, args.reducer)
    verify_level4_sha256(args.reference_dir)
    verify_openmc_xml(args.reference_dir)
    try:
        openmc = importlib.import_module("openmc")
    except ImportError as error:
        raise ValueError("OpenMC is required for the formal statepoint check") from error
    verify_openmc_statepoint(openmc, args.reference_dir, args.reference_raw)
    branch_names = ("rank1_a", "rank1_b", "rank2_a", "rank2_b")
    branch_dirs = [getattr(args, f"{name}_dir") for name in branch_names]
    raw_paths = [getattr(args, f"{name}_raw") for name in branch_names]
    for directory in branch_dirs:
        for name in ("state9_axial.xsm", "initial_axial_track.xsm",
                     "initial_axial_macrolib.xsm"):
            if not (directory / name).is_file():
                raise ValueError(f"missing branch input {directory / name}")
    if ((branch_dirs[0] / "state9_axial.xsm").read_bytes()
            != (branch_dirs[1] / "state9_axial.xsm").read_bytes()
            or (branch_dirs[2] / "state9_axial.xsm").read_bytes()
            != (branch_dirs[3] / "state9_axial.xsm").read_bytes()):
        raise ValueError("within-rank state9 axial replicas differ")
    for name in ("initial_axial_track.xsm", "initial_axial_macrolib.xsm"):
        first = (branch_dirs[0] / name).read_bytes()
        if any((directory / name).read_bytes() != first
               for directory in branch_dirs[1:]):
            raise ValueError(f"common {name} differs across branches")
    if raw_paths[0].read_bytes() != raw_paths[1].read_bytes():
        raise ValueError("rank-1 raw A/B tables differ")
    if raw_paths[2].read_bytes() != raw_paths[3].read_bytes():
        raise ValueError("rank-2 raw A/B tables differ")

    tables = expected_tables(args.reference_raw, raw_paths[0], raw_paths[2])
    for name, expected in tables.items():
        compare_file(args.results / name, expected, name)

    with tempfile.TemporaryDirectory(prefix="rank-reference-check-") as tmp:
        temp = Path(tmp)
        replay_raw: list[Path] = []
        for name, directory, archived in zip(
                branch_names, branch_dirs, raw_paths, strict=True):
            output = temp / f"{name}.tsv"
            run_checked([
                str(args.verifier.resolve()), "state9_axial.xsm",
                "initial_axial_track.xsm", "initial_axial_macrolib.xsm",
                str(output),
            ], cwd=directory)
            if output.read_bytes() != archived.read_bytes():
                raise ValueError(f"live Ganlib replay changed for {name}")
            replay_raw.append(output)
        reference_replay = temp / "openmc.tsv"
        run_checked([
            sys.executable, "-B", str(args.extractor.resolve()),
            str(args.reference_dir.resolve()), str(reference_replay),
        ])
        if reference_replay.read_bytes() != args.reference_raw.read_bytes():
            raise ValueError("live OpenMC statepoint extraction changed")
        replay_output = temp / "reduced"
        run_checked([
            sys.executable, "-B", str(args.reducer.resolve()),
            "--reference", str(reference_replay),
            "--rank1-a", str(replay_raw[0]), "--rank1-b", str(replay_raw[1]),
            "--rank2-a", str(replay_raw[2]), "--rank2-b", str(replay_raw[3]),
            "--output", str(replay_output),
        ])
        for name in RESULT_FILES:
            if ((replay_output / name).read_bytes()
                    != (args.results / name).read_bytes()):
                raise ValueError(f"live reducer replay changed for {name}")
    print("SELF-CONSISTENT RANK REFERENCE CHECK PASS")


if __name__ == "__main__":
    main()
