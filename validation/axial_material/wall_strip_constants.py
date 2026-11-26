"""Wall-trace constants from a thin-strip OpenMC run (rewrite of the lost core of
aaa_shared_wall_strip_analysis.py, reconstructed from the archived AAA analysis.json definitions).

Input: strips.tsv written by the archived strip tool (aaa_shared_wall_strip_native; per active batch:
signed incident P1 strip scores S{020,010,005}_g{0,1,2}_<layer>, wall momentum before the white
return Wbefore_<layer>, layer P1 tracklength Jvol_<layer>, ...).

  T_h(layer)  = sum_bins S_h_g(layer) / [h (1 - h/(2a))] / dz      (wall-integrated signed incident P1, per cm)
  T(layer)    = fine linear wall intercept of the two finest exact strip-mean distances
                (weights from the archived analysis: 0, -1.0031744147996808, 2.003174414799681)
  T/J(depth)  = outward mirror-folded adjacent-layer means of T and of Jvol/dz
  T/J central = outward-signed sums over layers 3..10 (25-125 cm)
  E/T central = outward-signed sums of Wbefore/dz and T over layers 3..10
  amplitude   = (T/J central) / (SPOT T/J central)
The SPOT T/J of the AAA shared model is 1.8690987202601526 (archived wall_amplitude_control/trace.json).

  python3 wall_strip_constants.py STRIPS.TSV [--spot-r 1.8690987202601526] [--json OUT]
Validation (AAA, archived strips.tsv): amplitude 1.461890278197467, E/T 0.35794872095482433.
"""
import argparse
import json
from pathlib import Path

import numpy as np

APOTHEM = 0.5350000017035589
WIDTHS = (0.02, 0.01, 0.005)
TAGS = ("020", "010", "005")
FINE_LINEAR = (0.0, -1.0031744147996808, 2.003174414799681)
DZ = 12.5
NL = 12
SPOT_R_AAA = 1.8690987202601526


def load(path):
    header = Path(path).open().readline().lstrip("#").split()
    data = np.loadtxt(path, comments="#", ndmin=2)
    col = lambda name: data[:, header.index(name)]
    series = lambda prefix, n=NL: np.stack([col(f"{prefix}_{i}") for i in range(n)], axis=1)
    return data.shape[0], series


def constants(series, rows=None):
    pick = (lambda a: a) if rows is None else (lambda a: a[rows])
    mean = lambda prefix: pick(series(prefix)).mean(axis=0)
    t_width = [sum(mean(f"S{tag}_g{b}") for b in range(3)) / (h * (1 - h / (2 * APOTHEM))) / DZ
               for tag, h in zip(TAGS, WIDTHS)]
    T = sum(c * t for c, t in zip(FINE_LINEAR, t_width))
    J = mean("Jvol") / DZ
    E = mean("Wbefore") / DZ
    fold = lambda v: np.array([-(v[d - 1] + v[d]) / 2 + (v[NL - 1 - d] + v[NL - d]) / 2 for d in range(1, 6)])
    sign = np.array([-1.0] * 6 + [1.0] * 6)
    mid = slice(2, 10)
    return dict(T_over_J_by_depth=(fold(T) / fold(J)).tolist(),
                T_over_J_central=float((sign * T)[mid].sum() / (sign * J)[mid].sum()),
                E_over_T_central=float((sign * E)[mid].sum() / (sign * T)[mid].sum()),
                T_layer=T.tolist(), Jvol_layer=J.tolist(), Wbefore_layer=E.tolist())


def block_intervals(series, nbatch, spot_r, block, draws=4000, seed=310033):
    rng = np.random.default_rng(seed)
    nblock = nbatch // block
    amp, et = [], []
    for _ in range(draws):
        pick = rng.integers(0, nblock, nblock)
        rows = (pick[:, None] * block + np.arange(block)).ravel()
        c = constants(series, rows)
        amp.append(c["T_over_J_central"] / spot_r)
        et.append(c["E_over_T_central"])
    q = lambda v: np.percentile(v, [5, 95]).tolist()
    return dict(block=block, amplitude_90=q(amp), E_over_T_90=q(et))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("strips", nargs="+", type=Path, help="one or more strips.tsv (pooled by batch)")
    ap.add_argument("--spot-r", type=float, default=SPOT_R_AAA)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--draws", type=int, default=2000)
    a = ap.parse_args()
    loaded = [load(p) for p in a.strips]
    nbatch = sum(n for n, _ in loaded)
    series = lambda prefix, n=NL: np.concatenate([s(prefix, n) for _, s in loaded], axis=0)
    c = constants(series)
    res = dict(inputs=[str(p) for p in a.strips], batches=nbatch, spot_r=a.spot_r,
               amplitude=c["T_over_J_central"] / a.spot_r, **c,
               intervals=[block_intervals(series, nbatch, a.spot_r, b, a.draws) for b in (5, 10)])
    text = json.dumps(res, indent=1)
    if a.json:
        a.json.write_text(text + "\n")
    print(json.dumps({k: v for k, v in res.items() if not k.endswith("_layer")}, indent=1))


if __name__ == "__main__":
    main()
