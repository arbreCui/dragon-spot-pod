"""Axial shape diagnostics of 3-D fission-source states along the source-update chain (2026-12-01).

For each 96:25:4:2 source state (sum over orbits, rings, azimuths and groups -> 96 axial bins of 1.5625 cm):
Shannon entropy (bits), bottom / top 12.5 cm fractions, first axial moment (cm from the bottom, centre 75),
and the end asymmetry (top - bottom fraction).  Chain order: archived update_2 (start of the 9-update run),
its final state (source_after_gen9), then the saved generations of the fine-grid run (base grid) and of the
base-only continuation.
  python3 d4a_3d_source_shape.py
"""
import glob
import json
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from d4a_3d_prepare import OUT  # noqa: E402

DZ = 150.0 / 96


def shape(src):
    z = src.reshape(96, -1).sum(axis=1)
    z = z / z.sum()
    p = np.abs(z) / np.abs(z).sum()
    ent = float(-(p[p > 0] * np.log2(p[p > 0])).sum())
    mid = (np.arange(96) + 0.5) * DZ
    return dict(entropy_bits=ent, bottom_frac=float(z[:8].sum()), top_frac=float(z[-8:].sum()),
                first_moment_cm=float((z * mid).sum()), asymmetry=float(z[-8:].sum() - z[:8].sum()))


def main():
    rows = []
    with np.load(OUT / "reference_source.npz") as f:
        rows.append(("archived update_2 (old gen 0)", shape(f["update_2"])))
    with np.load(OUT / "more-updates-20261129" / "source_after_gen9.npz") as f:
        rows.append(("old gen 9", shape(f["source"])))
    for path in sorted(glob.glob(str(OUT / "finegrid-20261201" / "sources" / "gen*.npz"))):
        with np.load(path) as f:
            rows.append((f"fine-grid run base gen {int(Path(path).stem[3:])} (chain gen {9 + int(Path(path).stem[3:])})", shape(f["base"])))
    cont = sorted(glob.glob(str(OUT / "more-updates-cont-20261201" / "sources" / "gen*.npz")))
    nfine = len(glob.glob(str(OUT / "finegrid-20261201" / "sources" / "gen*.npz")))
    for path in cont:
        g = int(Path(path).stem[3:])
        with np.load(path) as f:
            rows.append((f"continuation gen {g} (chain gen {9 + nfine + g})", shape(f["source"])))
    for name, r in rows:
        print(f"{name:52s} H {r['entropy_bits']:.5f}  bottom {100*r['bottom_frac']:.4f}%  top {100*r['top_frac']:.4f}%  "
              f"z1 {r['first_moment_cm']:.4f} cm  top-bottom {100*r['asymmetry']:+.4f}%")
    (OUT / "source_shape_chain_20261201.json").write_text(json.dumps([dict(name=n, **r) for n, r in rows], indent=1) + "\n")


if __name__ == "__main__":
    main()
