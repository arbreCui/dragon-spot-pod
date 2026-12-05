"""Summary of the paired 3-D base/fine birth-grid run (2026-12-01).

* Base-grid k per generation of this run (continuing the archived 9-update chain from its final state) pooled
  with an inter-generation error (sample sd / sqrt(n), inflated by the lag-1 autocorrelation factor
  sqrt((1+r)/(1-r)) when r > 0), and compared with the archived 9 updates (Welch t) and a linear trend over
  the whole chain (old generations 1-9, new generations 10-19).
* Paired fine - base reactivity and leakage differences pooled over generations (sample sd / sqrt(n)).
* Generation-averaged base source (generations FIRST..last of this run) written for frozen comparisons.
  python3 d4a_3d_finegrid_summary.py [--first 3]
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy import stats

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from d4a_3d_prepare import OUT  # noqa: E402

RUN = OUT / "finegrid-20261201"
OLD = OUT / "more-updates-20261129" / "log.json"
K_CE, K_FULL96, K_SPOT_R3_96 = 1.303084888393, 1.302912013396907, 1.30304291289785
K_R3_96, K_R3_192 = 1.3029031582915502, 1.303027                      # rank-3 reference eigen, 96 / 192 layers
K_FULL_MESH_LIMIT = K_R3_192 + (K_R3_192 - K_R3_96) / 3              # second-order extrapolation (ratio 4)


def pooled(x):
    x = np.asarray(x, float); n = len(x)
    sd = x.std(ddof=1); r = float(np.corrcoef(x[:-1], x[1:])[0, 1]) if n > 3 else 0.0
    infl = np.sqrt((1 + r) / (1 - r)) if 0 < r < 1 else 1.0
    return float(x.mean()), float(sd / np.sqrt(n)), float(sd / np.sqrt(n) * infl), r


def rho(a, b):
    return 1e5 * (1 / a - 1 / b)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--first", type=int, default=3, help="first generation of this run used for pooling and the averaged source")
    a = ap.parse_args()
    log = json.loads((RUN / "log.json").read_text()) if (RUN / "log.json").exists() else \
        json.loads(np.load(RUN / "state.npz")["log"].item())
    old = json.loads(OLD.read_text())
    k_old = np.array([float(e["k"]) for e in old])
    k_new = np.array([e["base"]["k"] for e in log])
    l_new = np.array([e["base"]["leakage_pct"] for e in log]); l_old = np.array([float(e["leakage_pct"]) for e in old])
    sel = slice(a.first - 1, None)
    m_new, se_new, se_new_ac, r_new = pooled(k_new[sel])
    m_old, se_old, se_old_ac, r_old = pooled(k_old)
    t = stats.ttest_ind(k_new[sel], k_old, equal_var=False)
    gens = np.r_[np.arange(1, 10), np.arange(10, 10 + len(k_new))]
    kk = np.r_[k_old, k_new]
    fit = stats.linregress(gens, kk)
    d = np.array([e["fine_minus_base"]["rho_pcm"] for e in log])[sel]
    dl = np.array([e["fine_minus_base"]["leak_pp"] for e in log])[sel]
    lm, lse, _, _ = pooled(l_new[sel])
    res = dict(
        generations_new=len(k_new), pooled_from=a.first,
        base_k_new=dict(mean=m_new, se=se_new, se_autocorr=se_new_ac, lag1=r_new, per_generation=k_new.tolist()),
        base_k_old=dict(mean=m_old, se=se_old, se_autocorr=se_old_ac, lag1=r_old, archived_pooled=1.301982),
        new_minus_old_pcm=rho(m_old, m_new), new_minus_old_se_pcm=1e5 * np.hypot(se_new_ac, se_old_ac) / m_new**2,
        welch_t=float(t.statistic), welch_p=float(t.pvalue),
        trend_over_chain=dict(slope_pcm_per_generation=1e5 * fit.slope / kk.mean()**2, slope_se=1e5 * fit.stderr / kk.mean()**2, p=float(fit.pvalue)),
        leakage_new=dict(mean_pct=lm, se_pct=lse), leakage_old_mean_pct=float(l_old.mean()),
        fine_minus_base=dict(rho_pcm=float(d.mean()), rho_se_pcm=float(d.std(ddof=1) / np.sqrt(len(d))),
                             leak_pp=float(dl.mean()), leak_se_pp=float(dl.std(ddof=1) / np.sqrt(len(dl)))),
        recomputed_vs_new_3d_pcm=dict(full_rank_96=rho(m_new, K_FULL96), spot_rank3_96=rho(m_new, K_SPOT_R3_96),
                                      full_rank_mesh_limit=rho(m_new, K_FULL_MESH_LIMIT), new_3d_vs_ce=rho(K_CE, m_new)))
    # generation-averaged base source for frozen comparisons
    srcs = [np.load(RUN / "sources" / f"gen{g:03d}.npz")["base"] for g in range(a.first, len(k_new) + 1)]
    avg = np.mean(srcs, axis=0); avg /= avg.sum()
    np.savez(RUN / f"base_source_avg_gen{a.first:03d}_{len(k_new):03d}.npz", source=avg)
    res["averaged_source"] = str(RUN / f"base_source_avg_gen{a.first:03d}_{len(k_new):03d}.npz")
    (RUN / "summary.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
