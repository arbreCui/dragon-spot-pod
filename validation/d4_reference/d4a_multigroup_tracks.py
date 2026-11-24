"""Build the D4-A directional track responses for all 370 groups (new cache, never overwrites).

Reuses the group-parameterized build of probe_directional_tracks_timing.py, which is
a copy of d4a_group1_directional_tracks.build(); only the per-plane radial total
cross sections depend on the group. Each group is saved uncompressed so that the
multigroup solver can load all of them quickly.
"""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

import numpy as np

from d4a_group1_directional_tracks import KERNEL
from d4a_map9_leakage import ART, digest
from probe_directional_tracks_timing import FIELDS, build_group, compare_cache, setup

OUT = ART / "d4a-multigroup-20261124"
TRACKS = OUT / "tracks"
NG = 370


def group_path(g):
    return TRACKS / f"group{g:03d}_directional_tracks.npz"


def load_tracks(g):
    with np.load(group_path(g), allow_pickle=False) as saved:
        return {k: saved[k] for k in FIELDS}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--first", type=int, default=1)
    ap.add_argument("--last", type=int, default=NG)
    args = ap.parse_args()
    TRACKS.mkdir(parents=True, exist_ok=True)
    todo = [g for g in range(args.first, args.last + 1) if not group_path(g).exists()]
    t_all = time.perf_counter()
    geo, setup_s = setup()
    log = OUT / f"tracks_build_{args.first}-{args.last}.jsonl"
    with TemporaryDirectory() as directory, log.open("a") as ledger, ThreadPoolExecutor(1) as writer:
        work = Path(directory)
        binary = work / "replay"
        subprocess.run(["c++", "-O3", "-std=c++17", "-ffp-contract=off", str(KERNEL), "-o", str(binary)], check=True)
        pending = None
        for g in todo:
            t0 = time.perf_counter()
            arrays, gates, timing, extra = build_group(g, geo, binary, work, args.threads)
            if not gates["passed"]:
                raise ValueError(f"Group {g} failed the white-table or crossing-balance gates: {gates}")
            entry = dict(group=g, gates=gates, wall_s=time.perf_counter() - t0,
                         kernel_cpu_s=timing["kernel_cpu_sum_s"], radial_total_xs=extra["radial_total_xs"])
            if g == 1:
                entry["matches_group1_cache"] = all(v["identical"] for v in compare_cache(arrays).values())
                if not entry["matches_group1_cache"]:
                    raise ValueError("Group-1 rebuild differs from the archived group-1 cache")
            if pending is not None:
                pending.result()

            def save(path=group_path(g), arrays=arrays):
                tmp = path.with_suffix(".partial.npz")
                np.savez(tmp, **arrays)
                tmp.replace(path)
            pending = writer.submit(save)
            ledger.write(json.dumps(entry) + "\n")
            ledger.flush()
            print(g, f"{entry['wall_s']:.2f}s", flush=True)
        if pending is not None:
            pending.result()
    summary = dict(groups_built=len(todo), range=[args.first, args.last], threads=args.threads,
                   setup_s=setup_s, total_wall_s=time.perf_counter() - t_all, kernel_sha256=digest(KERNEL))
    (OUT / f"tracks_build_{args.first}-{args.last}_summary_{int(time.time())}.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
