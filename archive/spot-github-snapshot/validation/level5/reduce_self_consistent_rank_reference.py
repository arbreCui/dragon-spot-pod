#!/usr/bin/env python3
"""Build the parameter-free frozen rank/OpenMC central-value comparison."""

from __future__ import annotations

import argparse
import csv
import math
import struct
from pathlib import Path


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


def bits64(value: float) -> str:
    return struct.pack(">d", value).hex().upper()


def bits32_value(hex_value: str) -> float:
    try:
        raw = bytes.fromhex(hex_value)
    except ValueError as error:
        raise ValueError("invalid binary32 hexadecimal value") from error
    if len(raw) != 4:
        raise ValueError("binary32 hexadecimal value must contain four bytes")
    return float(struct.unpack(">f", raw)[0])


def decimal(value: float) -> str:
    return f"{value:.17e}"


def add_left(values: list[float]) -> float:
    total = 0.0
    for value in values:
        total += value
    return total


def read_one_row(path: Path, expected_header: tuple[str, ...]) -> dict[str, str]:
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if tuple(reader.fieldnames or ()) != expected_header:
            raise ValueError(f"unexpected header in {path}")
        rows = list(reader)
    if len(rows) != 1 or None in rows[0]:
        raise ValueError(f"exactly one complete row expected in {path}")
    return rows[0]


def finite(row: dict[str, str], name: str) -> float:
    try:
        value = float(row[name])
    except (KeyError, ValueError) as error:
        raise ValueError(f"invalid {name}") from error
    if not math.isfinite(value):
        raise ValueError(f"non-finite {name}")
    return value


def exact_int(row: dict[str, str], name: str) -> int:
    try:
        value = int(row[name])
    except (KeyError, ValueError) as error:
        raise ValueError(f"invalid integer {name}") from error
    if str(value) != row[name]:
        raise ValueError(f"non-canonical integer {name}")
    return value


def check_f64(row: dict[str, str], name: str) -> float:
    value = finite(row, name)
    if bits64(value) != row[f"{name}_f64_hex"]:
        raise ValueError(f"decimal/hex mismatch for {name}")
    return value


def check_f32(row: dict[str, str], name: str) -> float:
    value = finite(row, name)
    if bits32_value(row[f"{name}_f32_hex"]) != value:
        raise ValueError(f"decimal/binary32 mismatch for {name}")
    return value


def load_spod(path: Path) -> dict[str, float | list[float]]:
    row = read_one_row(path, SPOD_HEADER)
    data: dict[str, float | list[float]] = {
        name: check_f32(row, name)
        for name in ("keff", "global_balance", "global_balance_max",
                     "phi_min", "negative_mass", "min_active_flux")
    }
    rates = [check_f64(row, f"rate{index}") for index in range(1, 4)]
    fractions = [check_f64(row, f"fraction{index}") for index in range(1, 4)]
    total_rate = check_f64(row, "total_rate")
    cell_rates = [check_f64(row, name) for name in CELL_RATE_NAMES]
    cell_fractions = [check_f64(row, name) for name in CELL_FRACTION_NAMES]
    cell_total_rate = check_f64(row, "cell_total_rate")
    if exact_int(row, "nonpositive_count") != 0:
        raise ValueError("SPOD nonpositive count must be zero")
    if exact_int(row, "active_scalar_count") != 177600:
        raise ValueError("SPOD active scalar census changed")
    if exact_int(row, "fission_group_count") != 370:
        raise ValueError("SPOD fission group census changed")
    if (float(data["keff"]) <= 0.0 or float(data["global_balance"]) < 0.0
            or float(data["global_balance_max"]) < 0.0
            or float(data["phi_min"]) <= 0.0
            or float(data["negative_mass"]) != 0.0
            or float(data["min_active_flux"]) <= 0.0
            or any(value <= 0.0 for value in
                   rates + fractions + cell_rates + cell_fractions)):
        raise ValueError("invalid SPOD physical observable")
    rebuilt_total = (rates[0] + rates[1]) + rates[2]
    if bits64(rebuilt_total) != bits64(total_rate):
        raise ValueError("SPOD total rate does not close in fixed add3 order")
    for rate, fraction in zip(rates, fractions, strict=True):
        if bits64(rate / total_rate) != bits64(fraction):
            raise ValueError("SPOD normalized floor fraction does not close")
    if bits64(add_left(cell_rates)) != bits64(cell_total_rate):
        raise ValueError("SPOD fuel-cell total does not close in add12 order")
    for rate, fraction in zip(cell_rates, cell_fractions, strict=True):
        if bits64(rate / cell_total_rate) != bits64(fraction):
            raise ValueError("SPOD normalized fuel-cell fraction does not close")
    data.update({"rates": rates, "fractions": fractions,
                 "total_rate": total_rate, "cell_rates": cell_rates,
                 "cell_fractions": cell_fractions,
                 "cell_total_rate": cell_total_rate})
    return data


def load_reference(path: Path) -> dict[str, float | list[float]]:
    row = read_one_row(path, REFERENCE_HEADER)
    data: dict[str, float | list[float]] = {
        name: check_f64(row, name)
        for name in ("keff", "keff_std", "sigma_rho_pcm", "total_rate")
    }
    rates = [check_f64(row, f"rate{index}") for index in range(1, 4)]
    fractions = [check_f64(row, f"fraction{index}") for index in range(1, 4)]
    cell_rates = [check_f64(row, name) for name in CELL_RATE_NAMES]
    cell_fractions = [check_f64(row, name) for name in CELL_FRACTION_NAMES]
    cell_total_rate = check_f64(row, "cell_total_rate")
    if (float(data["keff"]) <= 0.0 or float(data["keff_std"]) < 0.0
            or float(data["sigma_rho_pcm"]) < 0.0
            or float(data["total_rate"]) <= 0.0
            or cell_total_rate <= 0.0
            or any(value <= 0.0 for value in
                   rates + fractions + cell_rates + cell_fractions)):
        raise ValueError("invalid OpenMC reference observable")
    rebuilt_total = (rates[0] + rates[1]) + rates[2]
    if bits64(rebuilt_total) != bits64(float(data["total_rate"])):
        raise ValueError("OpenMC total rate does not close in fixed add3 order")
    for rate, fraction in zip(rates, fractions, strict=True):
        if bits64(rate / float(data["total_rate"])) != bits64(fraction):
            raise ValueError("OpenMC normalized floor fraction does not close")
    if bits64(add_left(cell_rates)) != bits64(cell_total_rate):
        raise ValueError("OpenMC fuel-cell total does not close in add12 order")
    for rate, fraction in zip(cell_rates, cell_fractions, strict=True):
        if bits64(rate / cell_total_rate) != bits64(fraction):
            raise ValueError("OpenMC normalized fuel-cell fraction does not close")
    rebuilt_sigma = (1.0e5 * float(data["keff_std"])
                     / (float(data["keff"]) * float(data["keff"])))
    if bits64(rebuilt_sigma) != bits64(float(data["sigma_rho_pcm"])):
        raise ValueError("OpenMC reactivity sigma does not close")
    data.update({"rates": rates, "fractions": fractions,
                 "cell_rates": cell_rates, "cell_fractions": cell_fractions,
                 "cell_total_rate": cell_total_rate})
    return data


def classification(rank1: tuple[float, ...],
                   rank2: tuple[float, ...]) -> str:
    if rank2 == rank1:
        return "RANK2-CENTRAL-EQUAL"
    if all(right <= left for left, right in zip(rank1, rank2, strict=True)):
        return "RANK2-CENTRAL-PARETO-IMPROVES"
    if all(right >= left for left, right in zip(rank1, rank2, strict=True)):
        return "RANK2-CENTRAL-PARETO-WORSE"
    return "RANK2-CENTRAL-TRADEOFF"


def write_rows(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def reduce(reference_path: Path, rank1_a_path: Path, rank1_b_path: Path,
           rank2_a_path: Path, rank2_b_path: Path, output: Path) -> None:
    if rank1_a_path.read_bytes() != rank1_b_path.read_bytes():
        raise ValueError("rank-1 A/B extracted observables differ")
    if rank2_a_path.read_bytes() != rank2_b_path.read_bytes():
        raise ValueError("rank-2 A/B extracted observables differ")
    reference = load_reference(reference_path)
    candidates = {1: load_spod(rank1_a_path), 2: load_spod(rank2_a_path)}
    output.mkdir(parents=True, exist_ok=False)

    reference_row = [
        decimal(float(reference[name]))
        for name in ("keff", "keff_std", "sigma_rho_pcm", "total_rate",
                     "cell_total_rate")
    ]
    reference_row.extend(decimal(value) for value in reference["rates"])  # type: ignore[arg-type]
    reference_row.extend(decimal(value) for value in reference["fractions"])  # type: ignore[arg-type]
    write_rows(output / "reference_observables.tsv", [
        "keff", "keff_standard_deviation", "reactivity_sigma_pcm",
        "total_rate", "fuel_cell_total_rate", "floor1_rate", "floor2_rate",
        "floor3_rate",
        "floor1_fraction", "floor2_fraction", "floor3_fraction",
    ], [reference_row])

    candidate_rows: list[list[str]] = []
    comparison_rows: list[list[str]] = []
    cell_observable_rows: list[list[str]] = []
    cell_comparison_rows: list[list[str]] = []
    errors: dict[int, tuple[float, float, float]] = {}
    reference_keff = float(reference["keff"])
    reference_fractions = list(reference["fractions"])  # type: ignore[arg-type]
    reference_cell_rates = list(reference["cell_rates"])  # type: ignore[arg-type]
    reference_cell_fractions = list(reference["cell_fractions"])  # type: ignore[arg-type]
    for offset, (rate, fraction) in enumerate(zip(
            reference_cell_rates, reference_cell_fractions, strict=True)):
        cell_observable_rows.append([
            "openmc", "NA", str(offset // 4 + 1), str(offset % 4 + 1),
            decimal(rate), decimal(fraction),
        ])
    for rank, data in candidates.items():
        rates = list(data["rates"])  # type: ignore[arg-type]
        fractions = list(data["fractions"])  # type: ignore[arg-type]
        cell_rates = list(data["cell_rates"])  # type: ignore[arg-type]
        cell_fractions = list(data["cell_fractions"])  # type: ignore[arg-type]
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
        delta_rho = 1.0e5 * (1.0 / reference_keff - 1.0 / float(data["keff"]))
        floor_delta = [value - ref for value, ref in
                       zip(fractions, reference_fractions, strict=True)]
        cell_delta = [value - ref for value, ref in
                      zip(cell_fractions, reference_cell_fractions, strict=True)]
        error_rho = abs(delta_rho)
        error_floor = max(abs(value) for value in floor_delta)
        error_cell = max(abs(value) for value in cell_delta)
        errors[rank] = (error_rho, error_floor, error_cell)
        comparison_rows.append([
            str(rank), decimal(delta_rho), decimal(error_rho),
            *(decimal(value) for value in floor_delta),
            decimal(error_floor), decimal(error_cell),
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

    write_rows(output / "candidate_observables.tsv", [
        "rank", "keff", "global_balance", "global_balance_max", "phi_min",
        "min_active_flux", "total_rate", "fuel_cell_total_rate", "floor1_rate", "floor2_rate",
        "floor3_rate", "floor1_fraction", "floor2_fraction",
        "floor3_fraction",
    ], candidate_rows)
    write_rows(output / "comparison.tsv", [
        "rank", "reactivity_difference_pcm", "reactivity_absolute_error_pcm",
        "floor1_fraction_difference", "floor2_fraction_difference",
        "floor3_fraction_difference", "maximum_floor_fraction_absolute_error",
        "maximum_fuel_cell_fraction_absolute_error",
    ], comparison_rows)
    write_rows(output / "fuel_cell_observables.tsv", [
        "source", "rank", "floor", "fuel_cell", "raw_rate",
        "normalized_fraction",
    ], cell_observable_rows)
    write_rows(output / "fuel_cell_comparison.tsv", [
        "rank", "floor", "fuel_cell", "normalized_fraction_difference",
    ], cell_comparison_rows)
    write_rows(output / "classification.tsv", [
        "classification", "accuracy_gate", "weights", "fitted_parameters",
    ], [[classification(errors[1], errors[2]), "NONE", "NONE", "NONE"]])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--rank1-a", type=Path, required=True)
    parser.add_argument("--rank1-b", type=Path, required=True)
    parser.add_argument("--rank2-a", type=Path, required=True)
    parser.add_argument("--rank2-b", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reduce(args.reference, args.rank1_a, args.rank1_b, args.rank2_a,
           args.rank2_b, args.output)
    print("RANK-REFERENCE REDUCTION COMPLETE")


if __name__ == "__main__":
    main()
