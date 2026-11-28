#!/usr/bin/env python3
"""Parse MGXEXP data, audit it, and build the independent OpenMC model."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import openmc


RADII_CM = [0.1100000, 0.3087120, 0.3810840, 0.4125360,
            0.4225000, 0.4350000, 0.4850000]
HEX_EDGE_CM = 0.61776479
Z_EDGES_CM = [0.0, 50.0, 100.0, 150.0]
REGION_TO_MIXTURE = [8, 7, 6, 5, 4, 3, 2, 1]


class TextReader:
    def __init__(self, path: Path):
        self.handle = path.open()

    def line(self) -> str:
        value = self.handle.readline()
        if not value:
            raise ValueError("unexpected end of MGXEXP file")
        return value.strip()

    def expect(self, expected: str) -> None:
        actual = self.line()
        if actual != expected:
            raise ValueError(f"expected {expected!r}, found {actual!r}")

    def values(self, count: int) -> np.ndarray:
        result: list[float] = []
        while len(result) < count:
            result.extend(float(item) for item in self.line().split())
        if len(result) != count:
            raise ValueError(f"expected {count} values, found {len(result)}")
        return np.asarray(result)


def parse_mgxexp(path: Path) -> tuple[np.ndarray, list[dict], dict]:
    reader = TextReader(path)
    reader.expect("MGXEXP 1")
    dim = reader.line().split()
    if len(dim) != 5 or dim[0] != "DIM":
        raise ValueError("invalid MGXEXP dimension record")
    groups, mixtures, orders, fission_components = map(int, dim[1:])
    reader.expect("ENERGY_EV_DESCENDING")
    energy_descending = reader.values(groups + 1)

    materials: list[dict] = []
    max_scatter_abs_error = 0.0
    max_scatter_rel_error = 0.0
    max_chi_error = 0.0
    min_absorption = float("inf")
    min_p0 = float("inf")
    negative_p0_count = 0
    negative_p0_mass = 0.0
    positive_p0_mass = 0.0
    maximum_scatter_projection = 0.0
    maximum_absorption_projection = 0.0

    for expected_material in range(1, mixtures + 1):
        marker = reader.line().split()
        if marker != ["MATERIAL", str(expected_material)]:
            raise ValueError(f"invalid material marker: {marker}")
        vectors = {}
        for name in ("TOTAL", "ABSORPTION", "SCATTER_SUM",
                     "EXCESS_MULTIPLICITY"):
            reader.expect(name)
            vectors[name.lower()] = reader.values(groups)

        nu_sigf = np.zeros((fission_components, groups))
        chi = np.zeros((fission_components, groups))
        for component in range(fission_components):
            marker = reader.line().split()
            if marker != ["FISSION_COMPONENT", str(component + 1)]:
                raise ValueError(f"invalid fission marker: {marker}")
            reader.expect("NU_SIGF")
            nu_sigf[component] = reader.values(groups)
            reader.expect("CHI")
            chi[component] = reader.values(groups)

        scatter = np.zeros((groups, groups, orders))
        for order in range(orders):
            marker = reader.line().split()
            if marker != ["SCATTER", str(order)]:
                raise ValueError(f"invalid scattering marker: {marker}")
            while True:
                record = reader.line()
                if record == "END_SCATTER":
                    break
                source, destination, value = record.split()
                scatter[int(source) - 1, int(destination) - 1, order] = float(value)
        reader.expect("END_MATERIAL")

        p0_sum = scatter[:, :, 0].sum(axis=1)
        scatter_abs_error = np.max(np.abs(p0_sum - vectors["scatter_sum"]))
        scatter_scale = np.maximum(np.abs(vectors["scatter_sum"]), 1.0e-12)
        scatter_rel_error = np.max(np.abs(p0_sum - vectors["scatter_sum"]) /
                                   scatter_scale)
        max_scatter_abs_error = max(max_scatter_abs_error, float(scatter_abs_error))
        max_scatter_rel_error = max(max_scatter_rel_error, float(scatter_rel_error))
        min_absorption = min(min_absorption, float(vectors["absorption"].min()))
        min_p0 = min(min_p0, float(scatter[:, :, 0].min()))
        p0 = scatter[:, :, 0]
        negative_p0_count += int(np.count_nonzero(p0 < 0.0))
        negative_p0_mass += float(-p0[p0 < 0.0].sum())
        positive_p0_mass += float(p0[p0 > 0.0].sum())

        # Some evaluated-library mixtures contain tiny negative P0 entries.
        # A Monte Carlo transition probability cannot be negative.  Project
        # those channels to zero, including their higher moments, and apply
        # one common factor per incident group so the P0 production sum stays
        # exactly equal to the source MACROLIB value SIGS00.
        raw_scatter = scatter.copy()
        scatter[p0 <= 0.0, :] = 0.0
        projected_sum = scatter[:, :, 0].sum(axis=1)
        target_sum = np.maximum(vectors["scatter_sum"], 0.0)
        if np.any((target_sum > 1.0e-14) & (projected_sum <= 0.0)):
            raise ValueError(
                f"material {expected_material} has no positive P0 channel")
        scale = np.ones(groups)
        rows = projected_sum > 0.0
        scale[rows] = target_sum[rows] / projected_sum[rows]
        scatter *= scale[:, None, None]
        maximum_scatter_projection = max(
            maximum_scatter_projection,
            float(np.max(np.abs(scatter - raw_scatter))))

        raw_absorption = vectors["absorption"]
        projected_absorption = np.maximum(raw_absorption, 0.0)
        maximum_absorption_projection = max(
            maximum_absorption_projection,
            float(np.max(np.abs(projected_absorption - raw_absorption))))

        active = np.max(np.abs(nu_sigf), axis=1) > 0.0
        if np.any(active):
            chi_error = np.max(np.abs(chi[active].sum(axis=1) - 1.0))
            max_chi_error = max(max_chi_error, float(chi_error))

        fission_matrix = nu_sigf.T @ chi
        physical_scatter = vectors["total"] - projected_absorption
        if np.min(physical_scatter) < -1.0e-7:
            raise ValueError(
                f"material {expected_material} has negative physical scattering")
        physical_scatter = np.maximum(physical_scatter, 0.0)
        row_multiplicity = np.ones(groups)
        nonzero = physical_scatter > 1.0e-14
        row_multiplicity[nonzero] = vectors["scatter_sum"][nonzero] / physical_scatter[nonzero]
        if np.any(nonzero) and np.min(row_multiplicity[nonzero]) < 1.0 - 1.0e-5:
            raise ValueError(f"material {expected_material} has multiplicity below one")
        multiplicity = np.broadcast_to(row_multiplicity[:, None], (groups, groups)).copy()

        materials.append({
            "total": vectors["total"],
            "absorption": projected_absorption,
            "scatter": scatter,
            "multiplicity": multiplicity,
            "fission_matrix": fission_matrix,
            "active_fission_components": int(active.sum()),
            "maximum_multiplicity": float(row_multiplicity.max()),
        })

    reader.expect("END_MGXEXP")
    if not np.all(np.diff(energy_descending) < 0.0):
        raise ValueError("energy boundaries are not strictly descending")
    if min_absorption < -2.0e-7 or min_p0 < -1.0e-5:
        raise ValueError(
            "negative MGXEXP data exceed the frozen projection tolerance: "
            f"min_absorption={min_absorption:.8e}, min_p0={min_p0:.8e}")
    if max_scatter_rel_error > 2.0e-5 and max_scatter_abs_error > 2.0e-7:
        raise ValueError("compressed scattering matrix does not match SIGS00")
    if max_chi_error > 2.0e-6:
        raise ValueError("active fission spectrum is not normalized")

    audit = {
        "groups": groups,
        "mixtures": mixtures,
        "legendre_orders": orders,
        "fission_components": fission_components,
        "maximum_scatter_absolute_error": max_scatter_abs_error,
        "maximum_scatter_relative_error": max_scatter_rel_error,
        "maximum_active_chi_normalization_error": max_chi_error,
        "minimum_absorption": min_absorption,
        "minimum_p0_scattering_entry": min_p0,
        "negative_p0_entry_count": negative_p0_count,
        "negative_to_positive_p0_mass": (
            negative_p0_mass / max(positive_p0_mass, 1.0e-300)),
        "maximum_scatter_projection": maximum_scatter_projection,
        "maximum_absorption_projection": maximum_absorption_projection,
        "active_fission_components_by_mixture": [
            item["active_fission_components"] for item in materials],
        "maximum_scatter_multiplicity": max(
            item["maximum_multiplicity"] for item in materials),
    }
    return energy_descending[::-1], materials, audit


def build_model(energy_edges: np.ndarray, data: list[dict], output: Path,
                particles: int, batches: int, inactive: int) -> None:
    groups = openmc.mgxs.EnergyGroups(group_edges=energy_edges)
    library = openmc.MGXSLibrary(groups)
    openmc_materials: list[openmc.Material] = []

    for index, item in enumerate(data, start=1):
        name = f"s{(index - 1) // 8 + 1}_m{(index - 1) % 8 + 1}"
        xsdata = openmc.XSdata(name, groups)
        xsdata.order = item["scatter"].shape[2] - 1
        xsdata.set_total(item["total"])
        xsdata.set_absorption(item["absorption"])
        xsdata.set_scatter_matrix(item["scatter"])
        xsdata.set_multiplicity_matrix(item["multiplicity"])
        if np.any(item["fission_matrix"] > 0.0):
            xsdata.set_nu_fission(item["fission_matrix"])
        library.add_xsdata(xsdata)

        material = openmc.Material(name=name)
        material.set_density("macro", 1.0)
        material.add_macroscopic(openmc.Macroscopic(name))
        openmc_materials.append(material)

    library.export_to_hdf5(output / "mgxs.h5")
    materials_xml = openmc.Materials(openmc_materials)
    materials_xml.cross_sections = str((output / "mgxs.h5").resolve())

    hex_prism = openmc.model.HexagonalPrism(
        edge_length=HEX_EDGE_CM, orientation="x", boundary_type="reflective")
    cylinders = [openmc.ZCylinder(r=radius) for radius in RADII_CM]
    zplanes = [openmc.ZPlane(z0=value,
                             boundary_type="vacuum" if index in (0, 3)
                             else "transmission")
               for index, value in enumerate(Z_EDGES_CM)]

    cells: list[openmc.Cell] = []
    fuel_cells_by_floor: list[list[openmc.Cell]] = [[], [], []]
    for floor in range(3):
        axial = +zplanes[floor] & -zplanes[floor + 1]
        radial_regions = [-cylinders[0]]
        radial_regions.extend(+cylinders[i - 1] & -cylinders[i]
                              for i in range(1, len(cylinders)))
        radial_regions.append(+cylinders[-1] & -hex_prism)
        for radial, (region, mixture) in enumerate(
                zip(radial_regions, REGION_TO_MIXTURE), start=1):
            material_index = floor * 8 + mixture - 1
            cell = openmc.Cell(
                name=f"floor{floor + 1}_region{radial}",
                fill=openmc_materials[material_index],
                region=axial & region & -hex_prism,
            )
            cells.append(cell)
            if mixture in (4, 5, 6, 7):
                fuel_cells_by_floor[floor].append(cell)

    geometry = openmc.Geometry(cells)
    settings = openmc.Settings()
    settings.run_mode = "eigenvalue"
    settings.energy_mode = "multi-group"
    settings.particles = particles
    settings.batches = batches
    settings.inactive = inactive
    settings.seed = 731942
    settings.max_order = 2
    settings.survival_biasing = True
    settings.tabular_legendre = {"enable": False}
    settings.source = openmc.IndependentSource(
        space=openmc.stats.Box(
            [-HEX_EDGE_CM, -0.535, 0.0],
            [HEX_EDGE_CM, 0.535, 150.0]))

    tallies = openmc.Tallies()
    for floor, fuel_cells in enumerate(fuel_cells_by_floor, start=1):
        tally = openmc.Tally(name=f"floor{floor}_nu_fission")
        tally.filters = [openmc.CellFilter(fuel_cells)]
        tally.scores = ["nu-fission"]
        tallies.append(tally)

    model = openmc.Model(geometry, materials_xml, settings, tallies)
    model.export_to_xml(directory=output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("."))
    parser.add_argument("--particles", type=int, default=20000)
    parser.add_argument("--batches", type=int, default=200)
    parser.add_argument("--inactive", type=int, default=50)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    energy, materials, audit = parse_mgxexp(args.input)
    audit.update({
        "source_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "particles": args.particles,
        "batches": args.batches,
        "inactive": args.inactive,
        "hex_edge_cm": HEX_EDGE_CM,
        "radii_cm": RADII_CM,
        "z_edges_cm": Z_EDGES_CM,
    })
    (args.output / "transfer_audit.json").write_text(
        json.dumps(audit, indent=2) + "\n")
    build_model(energy, materials, args.output,
                args.particles, args.batches, args.inactive)
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
