#!/usr/bin/env python3
"""Evaluate the frozen Level-4 OpenMC/rank-1 SPOD comparison."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
import openmc


FROZEN_RUN = {"particles": 20000, "batches": 200, "inactive": 50}
MAX_OPENMC_REACTIVITY_SIGMA_PCM = 50.0
PREDECLARED_REACTIVITY_ACCEPTANCE_PCM = 500.0
MONTE_CARLO_UNCERTAINTY_MULTIPLIER = 3.0
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?"


def reactivity_difference_pcm(candidate: float, reference: float) -> float:
    """Return rho(candidate) - rho(reference), in pcm."""
    return (1.0 / reference - 1.0 / candidate) * 1.0e5


def read_rank1_result(path: Path) -> tuple[float, np.ndarray]:
    """Read the rank-1 one-shot baseline and its first axial-rate record."""
    text = path.read_text(errors="replace")
    corrected_contract = list(re.finditer(
        rf"^\s*>\|LEVEL3-ONESHOT-BALANCE-LIMIT\s+({NUMBER})\b.*\|>\d*\s*$",
        text,
        flags=re.MULTILINE,
    ))
    if len(corrected_contract) != 1 or not math.isclose(
            float(corrected_contract[0].group(1)), 5.0e-4,
            rel_tol=0.0, abs_tol=1.0e-15):
        raise ValueError(
            "SPOD log lacks the corrected Level-3 contract; "
            "the pre-fix one-shot artifact is withdrawn")
    final_source_audits = list(re.finditer(
        r"^\s*>\|SPOD-FINAL-SOURCE-AUDIT\s+1\s*\|>\d+\s*$",
        text,
        flags=re.MULTILINE,
    ))
    if len(final_source_audits) != 1:
        raise ValueError(
            "SPOD log lacks the v3 final-state physical-source audit; "
            "the v2 one-shot artifact is not accepted equation evidence")
    k_records = list(re.finditer(
        rf"^\s*>\|LEVEL3-R1-END\s+({NUMBER})\b.*\|>\d*\s*$",
        text,
        flags=re.MULTILINE,
    ))
    if len(k_records) != 1:
        raise ValueError(
            "expected exactly one runtime LEVEL3-R1-END eigenvalue, "
            f"found {len(k_records)}")
    if not (
        corrected_contract[0].end()
        < final_source_audits[0].start()
        < k_records[0].start()
    ):
        raise ValueError(
            "v3 final-state physical-source audit is outside its runtime scope")

    rate_records = list(re.finditer(
        rf"^SPORATE NU-FISSION-FRACTIONS\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
        text,
        flags=re.MULTILINE,
    ))
    rate_records = [
        record for record in rate_records if record.start() > k_records[0].end()
    ]
    if not rate_records:
        raise ValueError(
            "missing SPORATE NU-FISSION-FRACTIONS after LEVEL3-R1-END")

    rank1_keff = float(k_records[0].group(1))
    floor_fractions = np.asarray(
        [float(value) for value in rate_records[0].groups()], dtype=float)
    if not math.isfinite(rank1_keff) or rank1_keff <= 0.0:
        raise ValueError("LEVEL3-R1-END eigenvalue must be finite and positive")
    if (not np.all(np.isfinite(floor_fractions))
            or np.any(floor_fractions < 0.0)
            or floor_fractions.sum() <= 0.0):
        raise ValueError("SPORATE fractions must be finite and nonnegative")
    return rank1_keff, floor_fractions


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--spod-log", type=Path,
        default=Path(__file__).resolve().parents[1]
        / "artifacts/level3-oneshot-v3/level3.log")
    parser.add_argument(
        "--report-only", action="store_true",
        help="write and print the PASS/FAIL report without a failing exit status")
    args = parser.parse_args()

    audit_path = args.directory / "transfer_audit.json"
    audit = json.loads(audit_path.read_text())
    protocol_ok = all(audit.get(key) == value
                      for key, value in FROZEN_RUN.items())
    transfer_ok = (
        audit["groups"] == 370
        and audit["mixtures"] == 24
        and audit["legendre_orders"] == 3
        and audit["fission_components"] == 32
        and audit["maximum_scatter_relative_error"] <= 1.0e-6
        and audit["negative_to_positive_p0_mass"] <= 1.0e-6
        and audit["maximum_scatter_projection"] <= 2.0e-5
        and audit["maximum_absorption_projection"] <= 2.0e-7
    )

    statepoint_path = args.directory / f"statepoint.{audit['batches']}.h5"
    with openmc.StatePoint(statepoint_path) as statepoint:
        keff = float(statepoint.keff.nominal_value)
        keff_std = float(statepoint.keff.std_dev)
        floor_rates = np.asarray([
            statepoint.get_tally(name=f"floor{floor}_nu_fission").mean.sum()
            for floor in range(1, 4)
        ])

    if not math.isfinite(keff) or keff <= 0.0:
        raise ValueError("OpenMC eigenvalue must be finite and positive")
    if not math.isfinite(keff_std) or keff_std < 0.0:
        raise ValueError("OpenMC eigenvalue uncertainty must be finite and nonnegative")
    if (not np.all(np.isfinite(floor_rates))
            or np.any(floor_rates < 0.0)
            or floor_rates.sum() <= 0.0):
        raise ValueError("OpenMC axial nu-fission rates must be finite and nonnegative")

    floor_fractions = floor_rates / floor_rates.sum()
    rank1_keff, spod_floor_fractions = read_rank1_result(args.spod_log)
    floor_difference = spod_floor_fractions - floor_fractions
    floor_relative_difference = floor_difference / floor_fractions

    sigma_pcm = keff_std / keff**2 * 1.0e5
    rank1_difference_pcm = reactivity_difference_pcm(rank1_keff, keff)
    acceptance_limit_pcm = (
        PREDECLARED_REACTIVITY_ACCEPTANCE_PCM
        + MONTE_CARLO_UNCERTAINTY_MULTIPLIER * sigma_pcm)
    statistics_ok = sigma_pcm <= MAX_OPENMC_REACTIVITY_SIGMA_PCM
    rank1_reactivity_ok = abs(rank1_difference_pcm) <= acceptance_limit_pcm
    passed = protocol_ok and transfer_ok and statistics_ok and rank1_reactivity_ok

    result = {
        "status": "PASS" if passed else "FAIL",
        "spod_rank": 1,
        "comparison_role": "rank-1 one-shot baseline",
        "all_validation_gates_passed": passed,
        "validation_gates": {
            "frozen_openmc_protocol_passed": protocol_ok,
            "transfer_audit_passed": transfer_ok,
            "openmc_statistics_passed": statistics_ok,
            "rank1_reactivity_acceptance_passed": rank1_reactivity_ok,
        },
        "openmc_reference": {
            "keff": keff,
            "keff_standard_deviation": keff_std,
            "reactivity_sigma_pcm": sigma_pcm,
            "maximum_allowed_reactivity_sigma_pcm": (
                MAX_OPENMC_REACTIVITY_SIGMA_PCM),
            "floor_nu_fission_fractions": floor_fractions.tolist(),
        },
        "spod_rank1": {
            "keff": rank1_keff,
            "floor_nu_fission_fractions": spod_floor_fractions.tolist(),
        },
        "rank1_minus_openmc": {
            "reactivity_pcm": rank1_difference_pcm,
            "floor_fraction": floor_difference.tolist(),
            "floor_fraction_relative": floor_relative_difference.tolist(),
            "maximum_floor_fraction_absolute_difference": float(
                np.max(np.abs(floor_difference))),
            "maximum_floor_fraction_relative_difference": float(
                np.max(np.abs(floor_relative_difference))),
        },
        "reactivity_validation_acceptance": {
            "predeclared_base_limit_pcm": (
                PREDECLARED_REACTIVITY_ACCEPTANCE_PCM),
            "monte_carlo_uncertainty_multiplier": (
                MONTE_CARLO_UNCERTAINTY_MULTIPLIER),
            "evaluated_limit_pcm": acceptance_limit_pcm,
            "role": (
                "validation acceptance gate only; not a SPOD physical, "
                "numerical, fitted, or calibration coefficient"),
        },
    }
    output_path = args.directory / "level4_summary.json"
    output_path.write_text(json.dumps(result, indent=2) + "\n")

    print(
        f"LEVEL4 {result['status']}: one-shot baseline rank=1; "
        f"OpenMC k={keff:.8f} +/- {keff_std:.8f}; "
        f"sigma={sigma_pcm:.2f} pcm; SPOD k={rank1_keff:.8f}; "
        f"delta-rho={rank1_difference_pcm:.2f} pcm; "
        f"predeclared validation limit={acceptance_limit_pcm:.2f} pcm")
    print("OpenMC axial nu-fission fractions: " + " ".join(
        f"{value:.8f}" for value in floor_fractions))
    print("rank-1 SPOD axial nu-fission fractions: " + " ".join(
        f"{value:.8f}" for value in spod_floor_fractions))
    print(
        "maximum axial fraction difference: "
        f"{np.max(np.abs(floor_difference)):.8f} absolute, "
        f"{100.0*np.max(np.abs(floor_relative_difference)):.3f}% relative")
    if not passed and not args.report_only:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
