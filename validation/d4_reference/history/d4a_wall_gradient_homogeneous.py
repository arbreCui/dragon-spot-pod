"""Homogeneous one-group check of the D4-A white-wall P1 factor (2026-11-28).

Same manufactured case as d4a_homogeneous_check.py (actual D4-A tracks, sigma_t 0.3177, c 0.9786, 150 cm,
uniform isotropic source, white side wall, vacuum ends; OpenMC 3-D white 13.200%, reflective 13.964%
leakage).  Runs the directional 2D/1D solve with the wall-P1 term scaled by C at fine axial meshes.
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_n] = "8"
import json
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from d4a_group1_directional_exchange import close_white  # noqa: E402
from d4a_group1_directional_tracks import KERNEL  # noqa: E402
from d4a_group1_fixed_source import load_group1  # noqa: E402
from d4a_homogeneous_check import homogeneous_data, kernel_response, leakage, trace_for  # noqa: E402
from d4a_reference_diagnosis import exponential_weights, solve_with_weights, split_layers  # noqa: E402
from probe_directional_tracks_timing import setup  # noqa: E402

OUT = Path(__file__).resolve().parents[3] / "validation/artifacts/d4a-wall-gradient-20261128/homogeneous"
TOTAL, SCATTER = 0.3177160444021162, 0.3109079676883125


def main(scales, splits, order=8):
    OUT.mkdir(parents=True, exist_ok=True)
    base = load_group1()
    geo, _ = setup()
    data = homogeneous_data(base, order, TOTAL, SCATTER)
    mu_pos = data.mu[data.mu > 0]
    w_pos = data.angle_weight[data.mu > 0]
    with TemporaryDirectory() as d:
        binary = Path(d) / "replay"
        subprocess.run(["c++", "-O3", "-std=c++17", "-ffp-contract=off", str(KERNEL), "-o", str(binary)], check=True)
        raw, sin = kernel_response(binary, geo, Path(d), mu_pos, TOTAL)
    trace = trace_for(raw, sin, w_pos, geo["data"].area, geo["surface"], "native")
    trace.mu_abs = mu_pos
    action = close_white(data, trace).action
    res = {}
    for split in splits:
        for c in scales:
            dc = replace(data, wall_angles=data.wall_angles * c) if c > 0 else replace(data, wall_perimeter_cm=0.0)
            fine = split_layers(dc, split)
            r = leakage(fine, *solve_with_weights(fine, action, exponential_weights(fine)))
            res[f"sn{order}_layers{12*split}_C{c}"] = r["leakage_fraction"]
            print(order, 12 * split, c, r["leakage_fraction"], flush=True)
    path = OUT / ("wall_scale_leakage.json" if order == 8 and splits == [32] else f"wall_scale_leakage_sn{order}_{'-'.join(str(12*x) for x in splits)}.json")
    path.write_text(json.dumps(dict(results=res, openmc_white=0.13199754, openmc_reflective=0.13964240), indent=1) + "\n")


if __name__ == "__main__":
    main([float(x) for x in sys.argv[1].split(",")], [int(x) for x in sys.argv[2].split(",")],
         int(sys.argv[3]) if len(sys.argv) > 3 else 8)
