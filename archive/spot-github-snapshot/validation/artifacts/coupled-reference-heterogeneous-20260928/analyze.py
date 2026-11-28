"""Replay descriptive comparisons from retained states, without solving equations."""
import json
from pathlib import Path
import sys

import numpy as np


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: analyze.py NEW_OUTPUT_JSON")
    here = Path(__file__).resolve().parent / "analysis"
    summary = json.loads((here / "summary.json").read_text())
    boundary = json.loads((here / "boundary_roots.json").read_text())
    if [c["name"] for c in summary["cases"]] != [c["name"] for c in boundary["cases"]]:
        raise ValueError("case inventories do not match")
    rows = []
    for case, zero in zip(summary["cases"], boundary["cases"]):
        ref = case["explicit_exchange"]
        attempt = case["ratio_attempts"][1]
        phi, rphi = np.array(attempt["scalar_flux"]), np.array(ref["scalar_flux"])
        rows.append({
            "name": case["name"],
            "reference_k": ref["k"],
            "reference_minimum_scalar_flux": ref["minimum_scalar_flux"],
            "reference_relative_physical_balance_defect": ref["balance"]["relative_physical_balance_defect"],
            "reference_rank": ref["rank_at_relative_threshold"],
            "center_attempt_k": attempt["k"],
            "center_attempt_relative_volume_flux_error_vs_explicit_exchange": float(np.linalg.norm(phi-rphi)/np.linalg.norm(rphi)),
            "center_attempt_reactivity_difference_pcm": 1e5*(1/ref["k"]-1/attempt["k"]),
            "center_attempt_relative_physical_balance_defect": attempt["balance"]["relative_physical_balance_defect"],
            "center_attempt_minimum_scalar_flux": attempt["minimum_scalar_flux"],
            "center_attempt_rank": attempt["rank_at_relative_threshold"],
            "boundary_maximum_residual": zero["max_abs_residual"],
            "boundary_relative_physical_balance_defect": zero["balance"]["relative_physical_balance_defect"],
            "boundary_rank": zero["rank_at_relative_threshold"],
            "center_attempt_maximum_state_distance_to_boundary": float(np.max(np.abs(np.array(attempt["state"])-np.array(zero["state"])))),
        })
    result = {"normalization": "One common global nu-fission normalization and unit cell volumes; all differences compare distinct closures, not POD truncation.",
              "cases": rows}
    with Path(sys.argv[1]).open("x") as output:
        output.write(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
