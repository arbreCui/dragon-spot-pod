"""Paired 3-D source updates on the reference birth grid and a finer one (2026-12-01).

The D4-A 3-D eigen reference resamples its fission source every generation on the birth grid 96:25:4:2
(axial bins : orbits : equal-area rings : azimuths), flat inside each cell.  Here two source states are
evolved side by side with the SAME histories every generation (one kernel call scores both grids; the kernel
supports several grids and weights each history by each grid's own importance), so the k / leakage difference
between the grids is paired:
  base: 96:25:4:2 from the 9-update state (more-updates-20261129/source_after_gen9.npz),
  fine: e.g. 96:25:8:4, the same state split equally into the finer cells (d4a_3d_iterations.refined_source).
Full updates (gain 1) as in d4a_3d_more_updates.py.  Per generation: k and leakage of both grids and their
paired difference, with replica statistics.  Every generation's sources are saved (sources/gen###.npz) so that
averaged sources can be used later.  The kernel limits nz <= 150, rings <= 8, azimuths <= 12.  Per-replica
metrics are computed from incident-group totals only (no full-size update temporaries; memory).
Resumable from state.npz; stops before a generation when the budget is exceeded.

  python3 d4a_3d_finegrid_updates.py --physics DIR --kernel BIN --out DIR --fine 96:25:8:4 --generations 10
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import threading
import time

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from d4a_3d_iterations import NG, metrics, parse_grid, refined_source, source_law, update  # noqa: E402
from d4a_3d_prepare import OUT  # noqa: E402

BASE = "96:25:4:2"
START = OUT / "more-updates-20261129" / "source_after_gen9.npz"


def lean_action(exe, physics, meshes, sources, laws, generation_seed, histories, directory, acc, lock, chunk_cells=8192):
    """d4a_3d_iterations.action with the same binary protocol, without full-size temporaries: the importance
    (source / proposal) is written in chunks, and the scores are read in chunks and added (scaled by 1/histories)
    into acc[j] under lock.  Returns per grid (zone x incident-group totals of the scaled scores, scaled tallies)."""
    import struct
    import subprocess
    from tempfile import TemporaryDirectory
    out = []
    with TemporaryDirectory(prefix="generation-", dir=directory) as tmp:
        ip, op = Path(tmp) / "in.bin", Path(tmp) / "out.bin"
        with ip.open("wb") as stream:
            stream.write(struct.pack("<i", len(meshes)))
            for mesh, p, law in zip(meshes, sources, laws, strict=True):
                stream.write(struct.pack("<4i", *mesh))
                flat_p, flat_l = p.reshape(-1), law.reshape(-1)
                step = chunk_cells * NG
                for i in range(0, flat_p.size, step):
                    pp, ll = flat_p[i:i + step], flat_l[i:i + step]
                    if np.any((ll == 0) & (pp != 0)):
                        raise ValueError("Source lacks proposal support")
                    np.divide(pp, ll, out=np.zeros_like(pp), where=ll != 0).astype("<f8", copy=False).tofile(stream)
        subprocess.run([str(exe), "--action", str(physics / "physics.bin"), str(physics / "adjoint.bin"),
                        str(generation_seed), str(histories), str(ip), str(op)], check=True)
        with op.open("rb") as stream:
            for j, p in enumerate(sources):
                nc = p.shape[0]; per_zone = nc // 3
                zg = np.zeros((3, NG))
                flat_acc = acc[j].reshape(-1)
                for c0 in range(0, nc, chunk_cells):
                    c1 = min(nc, c0 + chunk_cells)
                    sc = np.fromfile(stream, "<f8", (c1 - c0) * NG)
                    if sc.size != (c1 - c0) * NG:
                        raise ValueError("Incomplete action score")
                    sc /= histories
                    cells = sc.reshape(-1, NG); zone = np.arange(c0, c1) // per_zone
                    for z in np.unique(zone):
                        zg[z] += cells[zone == z].sum(axis=0)
                    with lock:
                        flat_acc[c0 * NG:c1 * NG] += sc
                t = np.fromfile(stream, "<f8", 11)
                if len(t) != 11:
                    raise ValueError("Incomplete action score")
                out.append((zg, t / histories))
            if stream.read(1):
                raise ValueError("Unexpected bytes after action scores")
    return out


def lean_update(prior, incidence, tallies, spectrum, proposal):
    """d4a_3d_iterations.update with gain 1, the same arithmetic in place (one full-size array besides the inputs).
    Returns (updated, record) with the record entries used here: controlled, negative_mass, relative_L1_input_to_target."""
    nc = prior.shape[0]
    raw, controls = tallies[:6], tallies[6:]
    grouped = incidence.reshape(3, nc // 3, NG)
    produced = (grouped @ spectrum).reshape(prior.shape)
    previous = prior.reshape(3, nc // 3, NG)
    pz = produced.reshape(3, nc // 3, NG)
    for z in range(3):
        denom = previous[z].sum()
        if denom != 0:
            pz[z] += controls[2 + z] * (previous[z] / denom)
        else:
            pz[z] += controls[2 + z] * (3 * proposal.reshape(previous.shape)[z])
    k = produced.sum()
    if not np.isfinite(produced).all() or not np.isfinite(tallies).all() or k <= 0:
        raise ValueError(f"Invalid signed batch, integrated production {k}")
    produced /= k                                                         # target
    l1 = float(sum(np.abs(pz[z] - previous[z]).sum() for z in range(3)))
    produced /= produced.sum()                                            # updated (gain 1)
    measured = (raw[:5] + controls).tolist() + [raw[5]]
    rec = dict(controlled=[float(k), *measured], negative_mass=float(-np.minimum(produced, 0).sum()),
               relative_L1_input_to_target=l1)
    return produced, rec


def lean_metrics(grouped, tal, spectrum):
    """metrics() of update()'s controlled vector, from the incident-group totals per zone (exact for the sums)."""
    raw_k = float(sum((grouped[z] @ spectrum[z]).sum() for z in range(3)))
    raw, controls = tal[:6], tal[6:]
    k = raw_k + float(controls[2:].sum())
    controlled = [k, *(raw[:5] + controls).tolist(), raw[5]]
    return metrics(np.array(controlled))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--physics", type=Path, required=True)
    ap.add_argument("--kernel", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fine", default="96:25:8:4")
    ap.add_argument("--generations", type=int, default=10)
    ap.add_argument("--replicas", type=int, default=8)
    ap.add_argument("--n", type=int, default=1000000)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--budget-min", type=float, default=45)
    ap.add_argument("--init-only", action="store_true", help="write the refined starting checkpoint and stop")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True); (a.out / "sources").mkdir(exist_ok=True)
    t0 = time.time()
    meshes = [parse_grid(BASE), parse_grid(a.fine)]
    with np.load(a.physics / "physics.npz") as f:
        q, spectrum = f["q"], f["fspectrum"]
    orbits = json.loads((OUT / "geometry.json").read_text())["pin_orbit_multiplicities"]
    laws = [source_law(m, q, orbits) for m in meshes]
    ck = a.out / "state.npz"
    if ck.exists():
        with np.load(ck, allow_pickle=False) as z:
            states = [z["base"].copy(), z["fine"].copy()]
            log = json.loads(z["log"].item())
    else:
        with np.load(START) as z:
            base = z["source"].copy()
        fine, check = refined_source(base, meshes[0], meshes[1], laws[0], laws[1])
        states, log = [base, fine], []
        (a.out / "refinement_check.json").write_text(json.dumps(check, indent=1) + "\n")
        if a.init_only:                       # write the starting checkpoint in its own process (memory of the refinement)
            np.savez(ck, base=states[0], fine=states[1], log=json.dumps(log))
            print("initial checkpoint written", flush=True)
            return
    for gen in range(len(log), a.generations):
        if (time.time() - t0) / 60 > a.budget_min:
            print("budget reached before generation", gen + 1, flush=True)
            break
        seeds = [int(np.random.SeedSequence([a.seed, gen, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(a.replicas)]
        tg = time.time()
        acc_inc = [np.zeros_like(s) for s in states]; acc_tal = [np.zeros(11), np.zeros(11)]
        lock = threading.Lock()

        def one(seed):
            # scores are added chunk by chunk into acc_inc inside lean_action (no full-size replica arrays)
            res = lean_action(a.kernel, a.physics, meshes, states, laws, seed, a.n, a.out, acc_inc, lock)
            with lock:
                for j, (_, t_) in enumerate(res):
                    acc_tal[j] += t_
            return [lean_metrics(zg, t_, spectrum) for zg, t_ in res]
        with ThreadPoolExecutor(a.workers) as pool:
            reps = np.array(list(pool.map(one, seeds)))                  # (replica, grid, 5)
        entry = dict(generation=gen + 1, histories=a.n * a.replicas, seeds=seeds, seconds=time.time() - tg)
        new_states = []
        for j, name in enumerate(("base", "fine")):
            inc = acc_inc[j]; inc /= a.replicas; tal = acc_tal[j] / a.replicas
            acc_inc[j] = None
            new, rec = lean_update(states[j], inc, tal, spectrum, laws[j])
            states[j] = None
            m = metrics(np.array(rec["controlled"]))
            kk = 1e5 / reps[:, j, 0]; ll = 100 * reps[:, j, 1]
            entry[name] = dict(k=1e5 / m[0], leakage_pct=100 * m[1], shares_pct=(100 * m[2:]).tolist(),
                               k_se=float(kk.std(ddof=1) / np.sqrt(len(kk))), leak_se_pct=float(ll.std(ddof=1) / np.sqrt(len(ll))),
                               negative_mass=rec["negative_mass"])
            new_states.append(new)
            del inc, new
        dk = 1e5 * (1 / (1e5 / reps[:, 0, 0]) - 1 / (1e5 / reps[:, 1, 0]))    # paired reactivity difference fine - base, pcm
        dl = 100 * (reps[:, 1, 1] - reps[:, 0, 1])
        entry["fine_minus_base"] = dict(rho_pcm=float(dk.mean()), rho_se_pcm=float(dk.std(ddof=1) / np.sqrt(len(dk))),
                                        leak_pp=float(dl.mean()), leak_se_pp=float(dl.std(ddof=1) / np.sqrt(len(dl))))
        states = new_states
        del acc_inc
        np.savez(a.out / "sources" / f"gen{gen + 1:03d}.npz", base=states[0], fine=states[1])
        log.append(entry)
        tmp = a.out / "state.tmp.npz"
        np.savez(tmp, base=states[0], fine=states[1], log=json.dumps(log))
        tmp.replace(ck)
        print(json.dumps({k: v for k, v in entry.items() if k != "seeds"}), flush=True)
    (a.out / "log.json").write_text(json.dumps(log, indent=1) + "\n")


if __name__ == "__main__":
    main()
