#!/usr/bin/env python3
"""Read the frozen OpenMC statepoint without running OpenMC."""

from __future__ import annotations

import argparse
import csv
import json
import math
import struct
from pathlib import Path
import xml.etree.ElementTree as ET

import openmc


EXPECTED_RUN = {"particles": 20000, "batches": 200, "inactive": 50}
EXPECTED_STATEPOINT_VERSION = (0, 15, 4)
EXPECTED_SEED = 731942
EXPECTED_RADII_CM = (0.11, 0.308712, 0.381084, 0.412536,
                     0.4225, 0.435, 0.485)
EXPECTED_AUDIT = {
    "groups": 370,
    "mixtures": 24,
    "legendre_orders": 3,
    "fission_components": 32,
    "source_sha256": (
        "d561c4862b112764e6aae841744f07d287dce5683dc428ec2bdef9b3ed73a9af"
    ),
    "z_edges_cm": [0.0, 50.0, 100.0, 150.0],
}
TALLIES = (
    ("floor1_nu_fission", (2, 3, 4, 5)),
    ("floor2_nu_fission", (10, 11, 12, 13)),
    ("floor3_nu_fission", (18, 19, 20, 21)),
)


def bits64(value: float) -> str:
    return struct.pack(">d", value).hex().upper()


def decimal(value: float) -> str:
    return f"{value:.17e}"


def add_left(values: list[float]) -> float:
    total = 0.0
    for value in values:
        total += value
    return total


def require_finite_positive(values: list[float], owner: str) -> None:
    if not values or any(not math.isfinite(value) or value <= 0.0 for value in values):
        raise ValueError(f"{owner} must contain finite positive values")


def verify_xml_semantics(directory: Path) -> None:
    settings = ET.parse(directory / "settings.xml").getroot()
    expected_settings = {
        "run_mode": "eigenvalue",
        "particles": str(EXPECTED_RUN["particles"]),
        "batches": str(EXPECTED_RUN["batches"]),
        "inactive": str(EXPECTED_RUN["inactive"]),
        "energy_mode": "multi-group",
        "max_order": "2",
        "seed": str(EXPECTED_SEED),
        "survival_biasing": "true",
    }
    for tag, expected in expected_settings.items():
        if settings.findtext(tag) != expected:
            raise ValueError(f"frozen OpenMC setting changed: {tag}")
    if settings.findtext("tabular_legendre/enable") != "false":
        raise ValueError("frozen tabular-Legendre setting changed")
    source = settings.find("source")
    source_space = None if source is None else source.find("space")
    source_parameters = () if source_space is None else tuple(
        float(value) for value in
        (source_space.findtext("parameters") or "").split()
    )
    if (source is None or source.get("type") != "independent"
            or source.get("strength") != "1.0"
            or source.get("particle") != "neutron" or source_space is None
            or source_space.get("type") != "box"
            or source_parameters
            != (-0.61776479, -0.535, 0.0, 0.61776479, 0.535, 150.0)):
        raise ValueError("frozen OpenMC source setting changed")

    geometry = ET.parse(directory / "geometry.xml").getroot()
    cells = {int(item.attrib["id"]): item for item in geometry.findall("cell")}
    if tuple(sorted(cells)) != tuple(range(1, 25)):
        raise ValueError("exactly the 24 frozen geometry cells are required")
    for floor in range(1, 4):
        for region_index in range(1, 9):
            cell_id = (floor - 1) * 8 + region_index
            expected_material = (floor - 1) * 8 + 9 - region_index
            cell = cells[cell_id]
            tokens = tuple((cell.get("region") or "").split())
            axial_prefix = (str(13 + floor), str(-(14 + floor)))
            if region_index == 1:
                expected_prefix = axial_prefix + ("-7",)
            elif region_index == 8:
                expected_prefix = axial_prefix + ("13",)
            else:
                expected_prefix = axial_prefix + (
                    str(region_index + 5), str(-(region_index + 6)),
                )
            if (cell.get("name") != f"floor{floor}_region{region_index}"
                    or cell.get("material") != str(expected_material)
                    or cell.get("universe") != "1"
                    or tokens[:len(expected_prefix)] != expected_prefix):
                raise ValueError(f"geometry meaning changed for cell {cell_id}")
    for floor, (_, cell_ids) in enumerate(TALLIES, start=1):
        for offset, cell_id in enumerate(cell_ids):
            region_index = offset + 2
            spod_radial_index = 7 - offset
            expected_material = (floor - 1) * 8 + spod_radial_index
            cell = cells[cell_id]
            expected_prefix = (
                str(13 + floor), str(-(14 + floor)),
                str(region_index + 5), str(-(region_index + 6)),
            )
            if (cell.get("name") != f"floor{floor}_region{region_index}"
                    or cell.get("material") != str(expected_material)
                    or cell.get("universe") != "1"
                    or tuple((cell.get("region") or "").split()[:4])
                    != expected_prefix):
                raise ValueError(f"geometry meaning changed for cell {cell_id}")

    surfaces = {
        int(item.attrib["id"]): item for item in geometry.findall("surface")
    }
    if tuple(sorted(surfaces)) != tuple(range(1, 18)):
        raise ValueError("exactly the 17 frozen geometry surfaces are required")
    for surface_id in range(1, 7):
        surface = surfaces[surface_id]
        expected_type = "y-plane" if surface_id in (1, 2) else "plane"
        if (surface.get("type") != expected_type
                or surface.get("boundary") != "reflective"):
            raise ValueError(f"reflective radial surface {surface_id} changed")
    for surface_id, radius in zip(range(7, 14), EXPECTED_RADII_CM, strict=True):
        surface = surfaces.get(surface_id)
        if (surface is None or surface.get("type") != "z-cylinder"
                or tuple(float(value) for value in
                         (surface.get("coeffs") or "").split())
                != (0.0, 0.0, radius)):
            raise ValueError(f"radial surface {surface_id} changed")
    for surface_id, height in zip(range(14, 18), (0.0, 50.0, 100.0, 150.0),
                                  strict=True):
        surface = surfaces.get(surface_id)
        expected_boundary = "vacuum" if surface_id in (14, 17) else None
        if (surface is None or surface.get("type") != "z-plane"
                or surface.get("boundary") != expected_boundary
                or tuple(float(value) for value in
                         (surface.get("coeffs") or "").split()) != (height,)):
            raise ValueError(f"axial surface {surface_id} changed")

    materials_root = ET.parse(directory / "materials.xml").getroot()
    cross_sections = materials_root.findtext("cross_sections") or ""
    if Path(cross_sections).name != "mgxs.h5":
        raise ValueError("frozen multigroup cross-section binding changed")
    materials = {
        int(item.attrib["id"]): item
        for item in materials_root.findall("material")
    }
    if tuple(sorted(materials)) != tuple(range(1, 25)):
        raise ValueError("exactly the 24 frozen materials are required")
    for material_id, material in materials.items():
        floor = (material_id - 1) // 8 + 1
        radial = (material_id - 1) % 8 + 1
        expected_name = f"s{floor}_m{radial}"
        density = material.find("density")
        macroscopic = material.find("macroscopic")
        if (material.get("name") != expected_name or density is None
                or density.get("value") != "1.0"
                or density.get("units") != "macro" or macroscopic is None
                or macroscopic.get("name") != expected_name):
            raise ValueError(f"material semantics changed for {material_id}")

    tallies_root = ET.parse(directory / "tallies.xml").getroot()
    filters = {
        int(item.attrib["id"]): item for item in tallies_root.findall("filter")
    }
    tallies = {
        int(item.attrib["id"]): item for item in tallies_root.findall("tally")
    }
    if tuple(sorted(filters)) != (1, 2, 3) or tuple(sorted(tallies)) != (1, 2, 3):
        raise ValueError("exactly three frozen tally definitions are required")
    for tally_id, (name, cell_ids) in enumerate(TALLIES, start=1):
        cell_filter = filters[tally_id]
        tally = tallies[tally_id]
        if (cell_filter.get("type") != "cell"
                or tuple(int(value) for value in
                         (cell_filter.findtext("bins") or "").split()) != cell_ids
                or tally.get("name") != name
                or tally.findtext("filters") != str(tally_id)
                or tally.findtext("scores") != "nu-fission"):
            raise ValueError(f"tally XML semantics changed for {name}")


def read_reference(directory: Path) -> dict[str, float | list[float]]:
    audit = json.loads((directory / "transfer_audit.json").read_text())
    for key, expected in EXPECTED_RUN.items():
        if audit.get(key) != expected:
            raise ValueError(f"frozen OpenMC run field changed: {key}")
    for key, expected in EXPECTED_AUDIT.items():
        if audit.get(key) != expected:
            raise ValueError(f"frozen transfer field changed: {key}")
    verify_xml_semantics(directory)

    statepoint_path = directory / f"statepoint.{EXPECTED_RUN['batches']}.h5"
    with openmc.StatePoint(statepoint_path, autolink=False) as statepoint:
        statepoint_run = {
            "particles": int(statepoint.n_particles),
            "batches": int(statepoint.n_batches),
            "inactive": int(statepoint.n_inactive),
        }
        if statepoint_run != EXPECTED_RUN:
            raise ValueError("frozen statepoint run controls changed")
        if (tuple(int(value) for value in statepoint.version)
                != EXPECTED_STATEPOINT_VERSION
                or int(statepoint.current_batch) != EXPECTED_RUN["batches"]
                or int(statepoint.n_realizations)
                != EXPECTED_RUN["batches"] - EXPECTED_RUN["inactive"]
                or int(statepoint.generations_per_batch) != 1
                or int(statepoint.seed) != EXPECTED_SEED
                or statepoint.run_mode != "eigenvalue"):
            raise ValueError("incomplete or non-eigenvalue statepoint")
        if len(statepoint.tallies) != len(TALLIES):
            raise ValueError("exactly three frozen OpenMC tallies expected")
        keff = float(statepoint.keff.nominal_value)
        keff_std = float(statepoint.keff.std_dev)
        rates: list[float] = []
        cell_rates: list[float] = []
        for name, cell_ids in TALLIES:
            tally = statepoint.get_tally(name=name)
            if (tally.estimator != "tracklength"
                    or tally.nuclides != ["total"]
                    or tally.scores != ["nu-fission"]):
                raise ValueError(f"unexpected score for {name}")
            if len(tally.filters) != 1 or not isinstance(
                    tally.filters[0], openmc.CellFilter):
                raise ValueError(f"one cell filter expected for {name}")
            bins = tuple(int(value) for value in tally.filters[0].bins)
            if bins != cell_ids:
                raise ValueError(f"cell bins changed for {name}: {bins}")
            values = [float(value) for value in tally.mean.reshape(-1)]
            if len(values) != len(cell_ids):
                raise ValueError(f"four cell rates expected for {name}")
            require_finite_positive(values, f"{name} cell rates")
            cell_rates.extend(values)
            rates.append(add_left(values))

    require_finite_positive([keff], "OpenMC eigenvalue")
    if not math.isfinite(keff_std) or keff_std < 0.0:
        raise ValueError("OpenMC eigenvalue standard deviation is invalid")
    require_finite_positive(rates, "OpenMC floor rates")
    total_rate = add_left(rates)
    fractions = [value / total_rate for value in rates]
    require_finite_positive(fractions, "OpenMC floor fractions")
    cell_total_rate = add_left(cell_rates)
    cell_fractions = [value / cell_total_rate for value in cell_rates]
    require_finite_positive(cell_fractions, "OpenMC fuel-cell fractions")
    sigma_rho_pcm = 1.0e5 * keff_std / (keff * keff)

    old = json.loads((directory / "level4_summary.json").read_text())
    old_reference = old.get("openmc_reference", {})
    if float(old_reference.get("keff", math.nan)) != keff:
        raise ValueError("old Level-4 summary eigenvalue changed")
    if float(old_reference.get("keff_standard_deviation", math.nan)) != keff_std:
        raise ValueError("old Level-4 summary eigenvalue deviation changed")
    old_fractions = [float(value) for value in
                     old_reference.get("floor_nu_fission_fractions", [])]
    if old_fractions != fractions:
        raise ValueError("old Level-4 summary floor fractions changed")

    return {
        "keff": keff,
        "keff_std": keff_std,
        "sigma_rho_pcm": sigma_rho_pcm,
        "total_rate": total_rate,
        "cell_total_rate": cell_total_rate,
        "rates": rates,
        "fractions": fractions,
        "cell_rates": cell_rates,
        "cell_fractions": cell_fractions,
    }


def write_table(path: Path, data: dict[str, float | list[float]]) -> None:
    scalar_names = ("keff", "keff_std", "sigma_rho_pcm", "total_rate")
    header: list[str] = []
    row: list[str] = []
    for name in scalar_names:
        value = float(data[name])
        header.extend((name, f"{name}_f64_hex"))
        row.extend((decimal(value), bits64(value)))
    for stem in ("rates", "fractions"):
        for index, item in enumerate(data[stem], start=1):  # type: ignore[index]
            value = float(item)
            name = f"{stem[:-1]}{index}"
            header.extend((name, f"{name}_f64_hex"))
            row.extend((decimal(value), bits64(value)))
    value = float(data["cell_total_rate"])
    header.extend(("cell_total_rate", "cell_total_rate_f64_hex"))
    row.extend((decimal(value), bits64(value)))
    for stem in ("cell_rates", "cell_fractions"):
        for offset, item in enumerate(data[stem]):  # type: ignore[index]
            floor = offset // 4 + 1
            cell = offset % 4 + 1
            value = float(item)
            name = f"{stem[:-1]}_{floor}_{cell}"
            header.extend((name, f"{name}_f64_hex"))
            row.extend((decimal(value), bits64(value)))
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_table(args.output, read_reference(args.directory))
    print("RAWOPENMCREF COMPLETE 370 24 3")


if __name__ == "__main__":
    main()
