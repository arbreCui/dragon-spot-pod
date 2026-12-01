"""Bracketing summary of the 3-D source convergence (2026-12-01).

Chain A: the archived 9-update chain (generations 1-9), continued by the fine-grid run (base grid, generations
10-19) and the base-only continuation (20-...), all starting from the old, flatter source.
Chain B: a fresh chain from the old generation-9 source rescaled axially to the full-rank 96-layer chain-eigen
profile (bracket-chainshape-20261201).
Per generation: k, leakage, axial entropy (96 bins) of the source after the update.  For each chain: pooled
values over the last N generations with the error inflated by the lag-1 autocorrelation, and the slope over
those generations.  Then chain A - chain B.
  python3 d4a_3d_bracket_summary.py [--last 8]
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_3d_prepare import OUT  # noqa: E402


def entropy(src):
    z = src.reshape(96, -1).sum(axis=1); z = np.abs(z) / np.abs(z).sum()
    return float(-(z[z > 0] * np.log2(z[z > 0])).sum())


def pooled(x):
    x = np.asarray(x, float); n = len(x)
    sd = x.std(ddof=1); r = float(np.corrcoef(x[:-1], x[1:])[0, 1]) if n > 3 else 0.0
    infl = np.sqrt((1 + r) / (1 - r)) if 0 < r < 1 else 1.0
    fit = stats.linregress(np.arange(n), x)
    return dict(mean=float(x.mean()), se=float(sd / np.sqrt(n) * infl), lag1=r, slope_per_gen=float(fit.slope),
                slope_se=float(fit.stderr), slope_p=float(fit.pvalue), n=n)


def log_of(d):
    """Per-generation log from the checkpoint (updated every generation); log.json is written only at segment ends."""
    if (d / "state.npz").exists():
        return json.loads(np.load(d / "state.npz")["log"].item())
    return json.loads((d / "log.json").read_text())


def chain_a():
    rows = []
    for e in json.loads((OUT / "more-updates-20261129" / "log.json").read_text()):
        rows.append((float(e["k"]), float(e["leakage_pct"]), float(e["entropy_bits_after"])))
    fg = OUT / "finegrid-20261201"
    for e in log_of(fg):
        g = e["generation"]
        with np.load(fg / "sources" / f"gen{g:03d}.npz") as f:
            rows.append((e["base"]["k"], e["base"]["leakage_pct"], entropy(f["base"])))
    cont = OUT / "more-updates-cont-20261201"
    if (cont / "state.npz").exists():
        for e in log_of(cont):
            rows.append((float(e["k"]), float(e["leakage_pct"]), float(e["entropy_bits_after"])))
    return np.array(rows)


def chain_b():
    d = OUT / "bracket-chainshape-20261201"
    if not (d / "state.npz").exists():
        return np.zeros((0, 3))
    return np.array([(float(e["k"]), float(e["leakage_pct"]), float(e["entropy_bits_after"])) for e in log_of(d)])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--last", type=int, default=8)
    a = ap.parse_args()
    out = {}
    for name, rows in (("A_from_old_source", chain_a()), ("B_from_chain_shape", chain_b())):
        if len(rows) == 0:
            continue
        tail = rows[-a.last:]
        out[name] = dict(generations=len(rows), per_generation=rows.tolist(),
                         k=pooled(tail[:, 0]), leakage_pct=pooled(tail[:, 1]), entropy_bits=pooled(tail[:, 2]))
    if len(out) == 2:
        A, B = out["A_from_old_source"], out["B_from_chain_shape"]
        out["A_minus_B"] = {q: dict(diff=A[q]["mean"] - B[q]["mean"], se=float(np.hypot(A[q]["se"], B[q]["se"])))
                            for q in ("k", "leakage_pct", "entropy_bits")}
    (OUT / "bracket_summary_20261201.json").write_text(json.dumps(out, indent=1) + "\n")
    for name, v in out.items():
        if name == "A_minus_B":
            print(name, json.dumps(v))
            continue
        print(name, "generations", v["generations"])
        for q in ("k", "leakage_pct", "entropy_bits"):
            s = v[q]
            print(f"  {q:12s} last {s['n']}: {s['mean']:.6f} +- {s['se']:.6f} (lag1 {s['lag1']:+.2f}); slope {s['slope_per_gen']:+.2e} +- {s['slope_se']:.1e} /gen (p {s['slope_p']:.2f})")


if __name__ == "__main__":
    main()
