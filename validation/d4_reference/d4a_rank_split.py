"""Split a reactivity difference between two D4-A eigen states into leakage and absorption parts (2026-12-01).

From the balance identity 1/k = (L + A)/P (end leakage L, net absorption A, nu-fission production P, all from one
consistent balance pass, d4a_multigroup_balance_pass.py), the reactivity difference of state B against state A is
  rho_B - rho_A = -(L_B/P_B - L_A/P_A) - sum_{g,seg} (A_B,g,seg/P_B - A_A,g,seg/P_A)        (exact, pcm below),
reported by end, by 12.5 cm segment, by broad energy range and by temperature zone.  Production shares by segment
and energy range are listed too (they move the absorption terms through the normalization).
  python3 d4a_rank_split.py A.npz B.npz
"""
import json
import sys

import numpy as np

RANGES = [(0, 50), (50, 100), (100, 150), (150, 200), (200, 290), (290, 370)]


def load(path):
    z = np.load(path)
    P = float(z["production"])
    return dict(Lb=z["leak_bottom"] / P, Lt=z["leak_top"] / P, A=z["absorption_seg"] / P, Az=z["absorption_zone"] / P,
                Pseg=z["production_seg"] / z["production_seg"].sum(), k=float(z["k"]), kb=P / float(z["losses"]))


def main(a, b):
    A, B = load(a), load(b)
    pcm = lambda x: float(-1e5 * x)  # noqa: E731
    out = dict(k=[A["k"], B["k"]], k_balance=[A["kb"], B["kb"]],
               total_pcm=pcm((B["Lb"].sum() + B["Lt"].sum() + B["A"].sum()) - (A["Lb"].sum() + A["Lt"].sum() + A["A"].sum())),
               rho_from_k_pcm=1e5 * (1 / A["kb"] - 1 / B["kb"]),
               leak_bottom_pcm=pcm(B["Lb"].sum() - A["Lb"].sum()), leak_top_pcm=pcm(B["Lt"].sum() - A["Lt"].sum()),
               absorption_pcm=pcm(B["A"].sum() - A["A"].sum()),
               absorption_by_segment_pcm=[pcm(B["A"][:, s].sum() - A["A"][:, s].sum()) for s in range(12)],
               absorption_by_zone_pcm=[pcm(B["Az"][:, z].sum() - A["Az"][:, z].sum()) for z in range(3)],
               absorption_by_range_pcm=[pcm(B["A"][x:y].sum() - A["A"][x:y].sum()) for x, y in RANGES],
               leakage_by_range_pcm=[pcm((B["Lb"] + B["Lt"])[x:y].sum() - (A["Lb"] + A["Lt"])[x:y].sum()) for x, y in RANGES],
               production_share_change_by_segment_pct=(100 * (B["Pseg"].sum(0) / A["Pseg"].sum(0) - 1)).tolist(),
               production_share_change_by_range_pct=[float(100 * (B["Pseg"][x:y].sum() / A["Pseg"][x:y].sum() - 1)) for x, y in RANGES],
               ranges=RANGES)
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main(*sys.argv[1:3])
