"""Time only the original and OpenMP group sweep on two actual D4-A batches."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from d4a_wall_p1_build import CASE, LIBS, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, choices=range(2, 9), required=True)
    n = parser.parse_args().threads
    out = CASE / "radial_group_sweep"
    build = json.loads((out / "build.json").read_text())
    pilot = CASE / "radial_response_pilot"
    proof = pilot / "plane1.check"
    native = np.fromfile(proof, dtype="<f8").reshape(2, 370, 144)[1]
    refs = json.loads((pilot / "ready.json").read_text())
    if digest(proof) != refs["planes"]["1"]["proof_sha256"] or refs["tracks"] != 200:
        raise ValueError("Unexpected D4-A signed native holdout")
    repeats = 32
    timings = {}
    cached = CASE / "radial_cached_groups"
    group_object = cached / "MCGFCF.o"
    actual_build = json.loads((cached / "build.json").read_text())
    if digest(group_object) != actual_build["openmp_object_sha256"] or actual_build["openmp_source_sha256"] != build["source_sha256"]["MCGFCF.f"]:
        raise ValueError("Production sweep object mismatch")
    with tempfile.TemporaryDirectory(prefix="d4a-sweep-bench-") as tmp:
        tmp = Path(tmp)
        compiler = build["compiler"]
        driver = Path(__file__).resolve().with_suffix(".f90")
        for name, objects in [("original", []), ("candidate", [group_object])]:
            subprocess.run([compiler, "-O2", "-ffp-contract=off", "-fopenmp", driver,
                            *objects, *LIBS, "-lc++", "-o", name], cwd=tmp, check=True)
        for binary, threads in [("original", 1), ("candidate", 1), ("candidate", n)]:
            name = f"{binary}_{threads}"
            env = {**os.environ, "OMP_NUM_THREADS": str(threads), "OMP_THREAD_LIMIT": str(threads),
                   "OMP_DYNAMIC": "FALSE", "OMP_MAX_ACTIVE_LEVELS": "1", "OPENBLAS_NUM_THREADS": "1",
                   "VECLIB_MAXIMUM_THREADS": "1", "MKL_NUM_THREADS": "1", "BLIS_NUM_THREADS": "1"}
            measured = subprocess.check_output([tmp / binary, pilot, name + ".bin", str(repeats)],
                                               cwd=tmp, env=env, text=True)
            team, seconds = measured.splitlines()[-1].split()
            values = np.fromfile(tmp / (name + ".bin"), dtype="<f8").reshape(370, 144)
            if not np.isfinite(values).all() or int(team) != threads:
                raise ValueError("Invalid timing or output")
            timings[name] = {"seconds": float(seconds), "team_size": int(team),
                             "unequal_uint64": int((native.view("u8") != values.view("u8")).sum()),
                             "max_abs_diff": float(abs(values - native).max())}
    data = {"source_sha256": build["source_sha256"]["MCGFCF.f"], "radial_binary_sha256": build["runtime_sha256"],
            "native_signed_holdout_sha256": digest(proof), "sampled_rays_sha256": digest(pilot / "sampled_rays.bin"),
            "driver_sha256": digest(driver), "native_tracks": 200, "active_groups": 370,
            "compared_binary64_values_per_run": 370*144, "timed_repetitions": repeats, "results": timings,
            "original_1_over_candidate_multi": timings["original_1"]["seconds"]/timings[f"candidate_{n}"]["seconds"],
            "candidate_1_over_candidate_multi": timings["candidate_1"]["seconds"]/timings[f"candidate_{n}"]["seconds"]}
    data.update(linked_object_sha256=digest(group_object), cached_candidate_sha256=actual_build["runtime_sha256"])
    with (out / f"signed_subset_1_vs_{n}.json").open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(data, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
