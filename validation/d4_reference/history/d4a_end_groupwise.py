"""End-segment fission production by incident group, frozen-source chain field vs 3-D MC (2026-12-01).

Chain: nu-fission production by incident group in the bottom (segment 1) and 11th 12.5 cm segments of a
frozen-source moment field, as a share of the total production.  MC: the groupwise frozen-source tally
(result_mc_groupwise_*.json, raw production by incident group in the same segments, shared by the total).
Ratios chain/MC - 1 by broad energy range, with the MC replica standard error.
  python3 d4a_end_groupwise.py MOMENTS.npz [MOMENTS.npz ...]
"""
import glob
import json
from pathlib import Path
import sys

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from d4a_map9_leakage import ART  # noqa: E402
from d4a_multigroup_directional import Multigroup  # noqa: E402

FS = ART / "d4a-wall-gradient-20261128" / "frozen_source"
RANGES = [(0, 50), (50, 100), (100, 150), (150, 200), (200, 370)]


def main(paths):
    mc = json.loads(Path(sorted(glob.glob(str(FS / "result_mc_groupwise_*.json")))[-1]).read_text())
    tot = mc["total_raw"]
    mg = Multigroup(load_all_tracks=False)
    nusig = mg.fission.sum(axis=2)
    out = {}
    for path in paths:
        mom = np.load(path)["moments"][:, 0]                                 # (G, R, nz)
        nz = mom.shape[-1]; rep = nz // 12
        mats = np.repeat(mg.materials, rep, axis=1); vol = np.repeat(mg.volume, rep, axis=1) / rep
        prod = np.einsum("rzg,grz,rz->gz", nusig[mats], mom, vol)
        P = prod.sum()
        res = {}
        for seg, key in ((0, "seg1"), (10, "seg11")):
            c = prod[:, seg * rep:(seg + 1) * rep].sum(1) / P
            m = np.array(mc[f"{key}_by_group"]) / tot
            reps = np.array(mc[f"{key}_by_group_replicas"]) / tot
            row = []
            for a, b in RANGES + [(0, 370)]:
                r = reps[:, a:b].sum(1); se = r.std(ddof=1) / np.sqrt(len(r)) / m[a:b].sum()
                row.append((round(100 * (c[a:b].sum() / m[a:b].sum() - 1), 2), round(100 * se, 2)))
            res[key] = row
        out[path] = res
        print(Path(path).name, json.dumps(res))
    print("ranges", RANGES + [(0, 370)])
    return out


if __name__ == "__main__":
    main(sys.argv[1:])
