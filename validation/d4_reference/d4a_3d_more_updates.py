"""Further independent fission-source updates of the D4-A 3-D multigroup reference (2026-11-29).

Starts from the archived once-updated finest source (reference_source.npz update_2, grid 96:25:4:2) and applies
successive full (gain 1) updates with fresh, independent histories, using the archived kernel and update law
(d4a_3d_iterations.action / update).  Each generation runs R replicas of n histories with distinct seeds; the
replica tallies are averaged before the update, and the replica spread gives the generation's k / leakage
uncertainty.  Source convergence diagnostics per generation: Shannon entropy of the axial source, L1 change
of the source and of its axial profile.  Checkpoints after every generation; resumable.

  python3 d4a_3d_more_updates.py --physics DIR --kernel BIN --out DIR --generations 4 --replicas 8 --n 200000
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_3d_iterations import action, metrics, parse_grid, source_law, update  # noqa: E402
from d4a_3d_prepare import OUT  # noqa: E402

GRID = "96:25:4:2"


def entropy(p, mesh):
    z = np.abs(p.sum(axis=1).reshape(mesh)).sum(axis=(1, 2, 3))
    z = z / z.sum()
    return float(-(z[z > 0] * np.log2(z[z > 0])).sum()), z


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--physics", type=Path, required=True)
    ap.add_argument("--kernel", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--generations", type=int, default=4)
    ap.add_argument("--replicas", type=int, default=8)
    ap.add_argument("--n", type=int, default=200000)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=29112026)
    ap.add_argument("--budget-min", type=float, default=50)
    ap.add_argument("--start", type=Path, default=None, help="2026-12-01: npz (key --start-key) to start from instead of reference_source update_2")
    ap.add_argument("--start-key", default="source")
    ap.add_argument("--save-sources", action="store_true", help="2026-12-01: save every generation's source to OUT/sources/gen###.npz")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    mesh = parse_grid(GRID)
    with np.load(a.physics / "physics.npz") as f:
        q, spectrum = f["q"], f["fspectrum"]
    law = source_law(mesh, q, json.loads((OUT / "geometry.json").read_text())["pin_orbit_multiplicities"])
    ck = a.out / "state.npz"
    if ck.exists():
        with np.load(ck, allow_pickle=False) as z:
            state = z["source"].copy()
            log = json.loads(z["log"].item())
    else:
        if a.start is not None:
            with np.load(a.start) as z:
                state = z[a.start_key].copy()
        else:
            with np.load(OUT / "reference_source.npz") as z:
                state = z["update_2"].copy()
        log = []
    for gen in range(len(log), a.generations):
        if (time.time() - t0) / 60 > a.budget_min:
            print("budget reached before generation", gen + 1, flush=True)
            break
        seeds = [int(np.random.SeedSequence([a.seed, gen, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(a.replicas)]

        def one(seed):
            (inc, tal), = action(a.kernel, a.physics, [mesh], [state], [law], seed, a.n, a.out)
            return inc, tal
        tg = time.time()
        with ThreadPoolExecutor(a.workers) as pool:
            outs = list(pool.map(one, seeds))
        inc = np.mean([o[0] for o in outs], axis=0)
        tal = np.mean([o[1] for o in outs], axis=0)
        # per-replica metrics (k from controlled production, leakage = bottom + top)
        reps = []
        for i_, t_ in outs:
            _, r_ = update(state, i_, t_, spectrum, law, mesh, 1.0)
            reps.append(metrics(np.array(r_["controlled"])))
        reps = np.array(reps)
        new, rec = update(state, inc, tal, spectrum, law, mesh, 1.0)
        m = metrics(np.array(rec["controlled"]))
        h_old, z_old = entropy(state, mesh)
        h_new, z_new = entropy(new, mesh)
        entry = dict(generation=gen + 1, histories=a.n * a.replicas, seeds=seeds, seconds=time.time() - tg,
                     k=1e5 / m[0], leakage_pct=100 * m[1], shares_pct=(100 * m[2:]).tolist(),
                     k_replica_sd=float(np.std(1e5 / reps[:, 0], ddof=1)), leak_replica_sd_pct=float(100 * np.std(reps[:, 1], ddof=1)),
                     k_se=float(np.std(1e5 / reps[:, 0], ddof=1) / np.sqrt(len(reps))),
                     leak_se_pct=float(100 * np.std(reps[:, 1], ddof=1) / np.sqrt(len(reps))),
                     entropy_bits_before=h_old, entropy_bits_after=h_new,
                     source_L1_change=float(np.abs(new - state).sum()), axial_L1_change=float(np.abs(z_new - z_old).sum()),
                     negative_mass=rec["negative_mass"])
        log.append(entry)
        state = new
        tmp = a.out / "state.tmp.npz"
        np.savez_compressed(tmp, source=state, log=json.dumps(log))
        tmp.replace(ck)
        if a.save_sources:
            (a.out / "sources").mkdir(exist_ok=True)
            np.savez(a.out / "sources" / f"gen{gen + 1:03d}.npz", source=state)
        print(json.dumps({k: v for k, v in entry.items() if k != "seeds"}), flush=True)
    (a.out / "log.json").write_text(json.dumps(log, indent=1) + "\n")


if __name__ == "__main__":
    main()
