"""Score the converged reconstructed-wall AAA continuation against the frozen CE and MG runs."""

import json

import numpy as np

from aaa_full_radial_observables import serialise
from aaa_shared_mg_results import RUN, compare, end_dict, end_scores, error, read_spot, shares
from aaa_shared_mg_spot import digest, gate, select_runtime
from aaa_shared_momentum_report import write_atomically


CANDIDATE = RUN / "wall_native/coupled"
DESTINATION = CANDIDATE / "comparison.json"


def verify_continuation():
    receipt = json.loads((CANDIDATE / "convergence.json").read_text())
    start = json.loads((RUN / "spot/convergence.json").read_text())
    native = select_runtime("reconstructed")
    if receipt["native_restart"] != native or receipt["solver"] != native["solver"]:
        raise ValueError("Continuation solver or map025 restart identity mismatch")
    common = ("model", "basis", "host_tools", "shared_axial_macro", "shared_material_sha256")
    if any(receipt[k] != start[k] for k in common) or not receipt["common_input_readback"]:
        raise ValueError("Map025 and the continuation did not use the same inputs")
    maps = receipt["maps"]
    if (receipt["converged"] is not True or receipt["seed_epoch"] != 25 or not maps
            or [m["epoch"] for m in maps] != list(range(26, receipt["terminal_epoch"] + 1))):
        raise ValueError("Missing maps or final convergence receipt")
    for m in maps:
        directory = CANDIDATE / f'map{m["epoch"]:03}'
        recorded = gate(directory / "check_convergence_gate.log")
        expected = "VALID_MET" if m["epoch"] == receipt["terminal_epoch"] else "VALID_NOT_MET"
        if recorded["classification"] != expected or any(m[k] != v for k, v in recorded.items()):
            raise ValueError(f'Native convergence classification mismatch in {directory.name}')
        axial = (directory / "picard_axial.log").read_text().splitlines()
        if (sum(line.strip() == "AAA-WALL-RECONSTRUCTED ACTIVE" for line in axial) != 1
                or not any("FLU2DR-TERM OUTER-GATE=PASS" in line for line in axial)):
            raise ValueError(f'Missing wall or native eigenstate evidence in {directory.name}')
    exports = {
        **receipt["output_sha256"],
        "closed_axial.xsm": receipt["terminal_sha256"]["closed_axial.xsm"],
        "closed_snapshots.xsm.gz": receipt["restart_compressed_sha256"],
        "candidate_system.xsm": receipt["assembled_system_sha256"],
    }
    for name, expected in exports.items():
        if digest(CANDIDATE / name) != expected:
            raise ValueError(f"Terminal export identity mismatch in {name}")
    return receipt


def score():
    receipt = verify_continuation()
    archive = json.loads((RUN / "comparison.json").read_text())
    result = compare(CANDIDATE, RUN / "openmc")
    for key in ("original_input_sha256", "final_mg_statepoint_sha256", "verified_mg_statepoints"):
        if result[key] != archive[key]:
            raise ValueError(f"Reference differs from the map025 comparison in {key}")
    mg_exit = json.loads((RUN / "openmc/native_exit.json").read_text())
    if (mg_exit["returncode"], mg_exit["threads"], mg_exit["seed"], mg_exit["statepoints"]) != (
            0, 1, result["independent_mg_seed"], result["verified_mg_statepoints"]):
        raise ValueError("Saved same-model Monte Carlo run does not match the reference receipt")
    seed = read_spot(RUN / "spot")
    field = read_spot(CANDIDATE)
    bins = result["fuel_bins"]
    if len(bins) != 48 or digest(RUN / "spot/observables.regions.csv") != archive["spot_observables_sha256"]:
        raise ValueError("Seed export changed or not all 48 fuel bins were scored")
    seed_shares = shares(seed["rates"])
    np.testing.assert_allclose(seed_shares, [row["common_spot"] for row in archive["fuel_bins"]],
                               rtol=1e-13, atol=0)
    seed_ends = end_scores(seed["rates"])
    final_ends = end_scores(field["rates"])
    report = dict(
        original_rule=result["original_rule"], units=result["units"], native_restart=receipt["native_restart"],
        terminal_map=receipt["maps"][-1], spot_fixed_point=result["spot_fixed_point"],
        spot_observables_sha256=result["spot_observables_sha256"], original_rule_sha256=result["original_input_sha256"],
        final_mg_statepoint_sha256=result["final_mg_statepoint_sha256"],
        verified_mg_statepoints=result["verified_mg_statepoints"], seed_comparison_sha256=digest(RUN / "comparison.json"),
        endpoints=dict(map025=end_dict(seed_ends), candidate=end_dict(final_ends),
                       change_from_map025_percent=end_dict(error(final_ends, seed_ends))),
        fuel_bins=[
            dict(region=row["region"], layer=row["layer"], map025=initial, candidate=row["common_spot"],
                 original_ce=row["ce"], same_model_mg=row["common_mg"],
                 vs_ce_percent=error(row["common_spot"], row["ce"]), vs_mg_percent=error(row["common_spot"], row["common_mg"]))
            for row, initial in zip(bins, seed_shares, strict=True)
        ],
        references={},
    )
    for key, label, gate_key, bias_key in (
        ("original_ce", "continuous_energy", "common_spot_vs_original_ce", "common_spot_vs_ce_percent"),
        ("same_model_mg", "common_mg", "common_spot_vs_common_mg", "common_spot_vs_mg_percent"),
    ):
        report["references"][key] = dict(
            gate=result[gate_key], map025_gate=archive[gate_key], end_scores=result["end_scores"][label],
            end_bias_percent=result[bias_key],
            end_bias_90_percent_intervals={length: row[bias_key] for length, row in result["blocks"].items()},
        )
    return report


if __name__ == "__main__":
    report = score()
    write_atomically(DESTINATION, json.dumps(serialise(report), indent=2, allow_nan=False) + "\n")
    for key, reference in report["references"].items():
        gate_data = reference["gate"]
        print(key, gate_data["diagnostic_status"], gate_data["point_max_percent"], gate_data["blocks"])
