"""D4-A full-rank chain vs 3-D MC with the same frozen fission source (2026-11-30).

The converged 3-D fission source (9-update pooled reference state, grid 96:25:4:2, cell x birth group) is used
as a fixed external source in both:
  * the 3-D continuous-geometry MC kernel (action mode, archived physics and control variates), and
  * the 96-layer full-rank directional reference with the full-rank chain-matched wall factor (no fission;
    Gauss-Seidel group sweeps with all P0-P2 transfers, iterated until the moments converge).
Orbit o of the 3-D source maps to the SAL fuel region of that orbit (pin crosswalk); rings and azimuths are summed.
If the leakage then agrees, the full-rank gap comes from the eigenvalue source shape; if not, from transport.
  python3 d4a_frozen_source_compare.py mc | chain [--start NPZ] [--budget-min 50]
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_map9_leakage import ART  # noqa: E402

OUT = ART / "d4a-wall-gradient-20261128" / "frozen_source"
SRC = ART / "d4a-independent-3d-20261121" / "more-updates-20261129" / "source_after_gen9.npz"
from d4a_3d_pack import PACK as SCR  # noqa: E402  (2026-12-01: durable 3-D physics pack, scratch path only as fallback)
CROSS = ART / "d4a-mesh12-map9-pin-diagnostic-20260929" / "pin_crosswalk.csv"
NG, NR = 370, 132


def source_state(path=None, key="source"):
    """(96*25*4*2, 370) source on the 3-D reference birth grid, sums to 1.  Default: the 9-update state;
    2026-12-01: any saved state (e.g. a generation-averaged source) via --source/--source-key."""
    with np.load(path or SRC) as z:
        s = z[key].copy()
    if s.shape != (96 * 25 * 4 * 2, NG):
        raise ValueError(f"expected a 96:25:4:2 source, got {s.shape}")
    return s if path is None else s / s.sum()           # default path unchanged (bitwise)


def orbit_regions():
    """3-D orbit index -> SAL region (zero-based), from the pin crosswalk."""
    m = {}
    for row in csv.DictReader(open(CROSS)):
        x, y = float(row["ce_x_cm"]), float(row["ce_y_cm"])
        q = round(x / (1.07 * np.cos(np.pi / 6))); r = round(y / 1.07 - 0.5 * q)
        ring = max(abs(q), abs(r), abs(q + r)); minor = min(abs(q), abs(r), abs(q + r))
        o = (ring + 1) * (ring + 1) // 4 + minor
        reg = int(row["radial_region"]) - 1
        if m.setdefault(o, reg) != reg:
            raise ValueError(f"orbit {o} spans two SAL regions")
    if sorted(m) != list(range(25)):
        raise ValueError("expected 25 orbits")
    return np.array([m[o] for o in range(25)])


def mc(args):
    from d4a_3d_iterations import action, metrics, parse_grid, source_law, update
    from d4a_3d_prepare import OUT as OUT3
    mesh = parse_grid("96:25:4:2")
    with np.load(SCR / "physics.npz") as f:
        q, spec = f["q"], f["fspectrum"]
    law = source_law(mesh, q, json.loads((OUT3 / "geometry.json").read_text())["pin_orbit_multiplicities"])
    state = source_state(args.source, args.source_key)
    seeds = [int(np.random.SeedSequence([20261130, 7 if args.groupwise else 5, r]).generate_state(1, dtype=np.uint64)[0]) for r in range(args.replicas)]
    work = OUT / "mc_work"; work.mkdir(parents=True, exist_ok=True)

    def one(seed):
        (inc, t), = action(SCR / "histories_action", SCR, [mesh], [state], [law], seed, args.histories, work)
        new, rec = update(state, inc, t, spec, law, mesh, 1.0)
        c = rec["controlled"]                          # [k, leak_b, leak_t, rate_l, rate_m, rate_u, removal]
        ax = new.reshape(96, -1).sum(axis=1) * c[0]    # next-generation births per source neutron, by layer
        if args.groupwise:
            # raw fission production by incident group in the bottom and 11th 12.5 cm segments (layers 0-7, 80-87)
            ig = inc.reshape(96, -1, NG)
            return [ig[0:8].sum(axis=(0, 1)), ig[80:88].sum(axis=(0, 1)), float(inc.sum())]
        return [c[1] + c[2], c[3], c[4], c[5], c[0], c[1], c[2], *ax]
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as pool:
        outs = list(pool.map(one, seeds))
    if args.groupwise:
        b = np.array([o[0] for o in outs]); e = np.array([o[1] for o in outs]); tot = np.array([o[2] for o in outs])
        return dict(histories=args.histories * args.replicas, seconds=time.time() - t0, total_raw=float(tot.mean()),
                    seg1_by_group=b.mean(0).tolist(), seg1_by_group_replicas=b.tolist(),
                    seg11_by_group=e.mean(0).tolist(), seg11_by_group_replicas=e.tolist())
    r = np.array(outs)
    m, se = r.mean(axis=0), r.std(axis=0, ddof=1) / np.sqrt(len(r))
    nu = m[1:4].sum()
    return dict(histories=args.histories * args.replicas, seconds=time.time() - t0, leakage=float(m[0]), leakage_se=float(se[0]),
                zone_rate_share=(m[1:4] / nu).tolist(), production_per_source=float(m[4]), production_se=float(se[4]),
                leak_bottom=float(m[5]), leak_bottom_se=float(se[5]), leak_top=float(m[6]), leak_top_se=float(se[6]),
                next_generation_by_layer=m[7:].tolist(), next_generation_by_layer_se=se[7:].tolist())


def chain(args):
    from dataclasses import replace
    from d4a_group1_directional_axial import left_face_weights, solve_directional
    from d4a_wall_fewgroup_het import solve_lean
    from d4a_multigroup_mesh import FineMultigroup
    mg = FineMultigroup(args.parts, args.wall_factor or str(ART / "d4a-wall-gradient-20261128" / "wall_factor_chain.npy"), lazy_tracks=True,
                        basis=args.basis_npy)
    nz = mg.materials.shape[1]
    rep = nz // 96
    if nz % 96:
        raise ValueError("a multiple of 96 layers expected")
    regions = orbit_regions()
    state = source_state(args.source, args.source_key).reshape(96, 25, 4 * 2, NG).sum(axis=2)          # (z, orbit, g)
    state = np.repeat(state, rep, axis=0) / rep                             # equal split into sub-layers
    ext = np.zeros((NG, NR, nz))
    for o, reg in enumerate(regions):
        ext[:, reg, :] = state[:, o, :].T / mg.volume[reg][None, :]       # emission density per cm3
    if args.start:
        with np.load(args.start) as z:
            moments = z["moments"].copy()
        if moments.shape[-1] != nz:
            moments = np.repeat(moments, nz // moments.shape[-1], axis=-1)
    else:
        moments = mg.saved_moments.copy()
    if args.start and "k" in np.load(args.start).files:
        # eigen field: rescale so that its production equals k per unit source (fixed-source normalization)
        kk = float(np.load(args.start)["k"])
        moments *= kk / float(np.sum(mg.volume * mg.production(moments)))
    zero = np.zeros_like(moments)
    log = []
    t0 = time.time()
    for it in range(args.sweeps):
        ts = time.time()
        old0 = moments[:, 0].copy()
        leak = np.zeros(NG); leak_b = np.zeros(NG); leak_t = np.zeros(NG)
        for g in range(NG):
            data = mg.load_group(g, moments, zero, 1.0)                   # off-group scattering only (no fission)
            src = data.source.copy(); src[0] += ext[g]
            if args.no_p1_ends:
                n = args.no_p1_ends * rep                                   # end layers (in 96-layer units)
                src[1:, :, :n] = 0.0; src[1:, :, nz - n:] = 0.0            # drop off-group P1/P2 transfers there
            data = replace(data, source=src)
            if args.basis_npy:                                              # 2026-12-01: Galerkin solve on a replacement basis
                faces, cells = solve_directional(data, mg.action(g), data.basis)
            elif args.lean:                                                 # float32 reflection blocks (192 layers: memory)
                faces, cells = solve_lean(data, mg.action(g), left_face_weights(data))
            else:
                faces, cells = solve_directional(data, mg.action(g), None)
            moments[g] = mg.moments_of(cells)
            cur = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
            leak[g] = -data.area @ cur[0] + data.area @ cur[-1]
            leak_b[g] = -data.area @ cur[0]; leak_t[g] = data.area @ cur[-1]
        prod = mg.production(moments)
        p = mg.volume * prod
        nusig = mg.fission.sum(axis=2)                                       # (mix, incident group)
        segl = nz // 12
        by_g = {}
        for name, sl in (("seg1", slice(0, segl)), ("seg11", slice(10 * segl, 11 * segl)), ("seg12", slice(11 * segl, nz))):
            mats = mg.materials[:, sl]; vol = mg.volume[:, sl]
            by_g[name] = np.einsum("rzg,grz,rz->g", nusig[mats], moments[:, 0, :, sl], vol).tolist()
        zones = np.array([p[:, mg.base.zones == z].sum() for z in range(3)])
        w = mg.volume
        rel = float(np.sqrt(np.sum(w * (moments[:, 0] - old0) ** 2) / np.sum(w * old0 ** 2)))
        phi = moments[:, 0]
        ends = {name: (np.einsum("grz,rz->g", phi[:, :, sl], mg.volume[:, sl]) / mg.volume[:, sl].sum()).tolist()
                for name, sl in (("bottom3", slice(0, 3)), ("middle", slice(46, 50)), ("top3", slice(93, 96)))}
        entry = dict(sweep=it + 1, leakage=float(leak.sum()), leak_bottom=float(leak_b.sum()), leak_top=float(leak_t.sum()),
                     next_generation_by_layer=(mg.volume * prod).sum(axis=0).tolist(), end_group_flux=ends, production_by_group=by_g, production_per_source=float(p.sum()),
                     zone_rate_share=(zones / zones.sum()).tolist(), flux_rel_change=rel, seconds=time.time() - ts)
        log.append(entry)
        print(json.dumps(entry), flush=True)
        np.savez(OUT / f"chain_frozen_moments{args.label}.npz", moments=moments, log=json.dumps(log))
        if rel < 2e-6 or (time.time() - t0) / 60 > args.budget_min:
            break
    return dict(log=log, converged=bool(log[-1]["flux_rel_change"] < 2e-6))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["mc", "chain"])
    ap.add_argument("--start", default=None)
    ap.add_argument("--sweeps", type=int, default=20)
    ap.add_argument("--budget-min", type=float, default=40)
    ap.add_argument("--histories", type=int, default=5000000)
    ap.add_argument("--replicas", type=int, default=6)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--groupwise", action="store_true")
    ap.add_argument("--parts", type=int, default=8, help="sub-layers per 12.5 cm material layer (8 -> 96 layers)")
    ap.add_argument("--no-p1-ends", type=int, default=0, help="zero off-group P1/P2 transfer sources in this many end layers")
    ap.add_argument("--label", default="")
    ap.add_argument("--source", default=None, help="npz with a 96:25:4:2 source (default: the 9-update state)")
    ap.add_argument("--source-key", default="source")
    ap.add_argument("--basis-npy", default=None, help="replacement Galerkin basis (G, R, m), e.g. the rank-3 {b1, odd, const}")
    ap.add_argument("--lean", action="store_true", help="float32 per-layer reflection blocks (d4a_wall_fewgroup_het.solve_lean)")
    ap.add_argument("--wall-factor", default=None, help="wall factor .npy (3, 370); default the per-group full-rank chain-matched one")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    res = mc(args) if args.mode == "mc" else chain(args)
    (OUT / f"result_{args.mode}{'_groupwise' if args.groupwise else ''}{args.label}_{time.strftime('%H%M%S')}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in (res if args.mode == "mc" else res["log"][-1]).items() if not isinstance(v, list)}, indent=1))


if __name__ == "__main__":
    main()
