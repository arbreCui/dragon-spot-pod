"""Signed differences and independent-seed uncertainty for the D4-A 3D reference.

A case has a pooled/central estimate and independent seeds (k, leakage per
source and three zone_shares). Optional paired grids must reuse the same seeds.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

ART = Path(__file__).resolve().parents[1]/"artifacts"
LABELS = ("reactivity_pcm", "total_leakage_percentage_points", "lower_share_percentage_points",
          "middle_share_percentage_points", "upper_share_percentage_points")
PRODUCTION_FIELDS = ("inv_k_pcm","leak_fraction","lower_nu_fraction","middle_nu_fraction","upper_nu_fraction")


def values(row):
    return np.array([1e5*(1-1/row["k"]), 100*row["leakage"], *[100*x for x in row["zone_shares"]]])


def reference():
    archive = ART/"d4a-map9-reassessment-20261121"
    old = json.loads((archive/"comparison.json").read_text())
    leak = json.loads((archive/"leakage.json").read_text())["ce"]
    ce = json.loads((ART/"d4a-corrected-ce-production-20260923/reference_result.json").read_text())
    rows = {}
    for label in ("spot","ce"):
        rows[label] = values(dict(k=old["balance"][label+"_k"],
                                  leakage=old["balance"][label+"_leakage_per_source"],
                                  zone_shares=old["shape"][label+"_zone_fractions"]))
    sigma = [1e5*ce["keff_standard_deviation"]/leak["k"]**2, 100*leak["total_leakage_sem"], None, None, None]
    return rows["spot"], rows["ce"], sigma, leak["active_batches"]


def sem(arr):
    return arr.std(axis=0,ddof=1)/np.sqrt(len(arr))


def interval(center, se3, se_ce, n, n_ce, confidence=.95):
    # A conservative t-factor is appropriate when the MC standard error is estimated.
    df = min(n-1, n_ce-1) if se_ce else n-1
    width = t.ppf((1+confidence)/2,df)*np.hypot(se3,se_ce)
    return [float(center-width),float(center+width)]


def samples(case):
    replicas = case["replicas"]
    if len(replicas)<2 or any(row.get("status","solved") != "solved" for row in replicas):
        raise ValueError("At least two completed independent estimates are needed for uncertainty")
    return np.stack([row.get("uncertainty_vector",values(row)) for row in replicas])


def analyze(case,paired=None):
    spot, ce, ce_sem, n_ce = reference()
    center = values(case["pooled"])
    reps = samples(case)
    measured = np.stack([values(r) for r in case["replicas"]])
    n = len(reps)
    se = sem(reps)
    estimates = {}
    for i,name in enumerate(LABELS):
        sc = ce_sem[i]
        first = center[i]-ce[i]
        second = spot[i]-center[i]
        # Positive margin if the SPOT-to-3D distance is the larger one.
        orient = float(np.sign(ce[i]-spot[i]))
        margin = orient*(center[i]-(spot[i]+ce[i])/2)
        marginal_ci = interval(margin,se[i],sc/2 if sc is not None else 0.,n,n_ce)
        estimates[name] = dict(
            independent_3d=float(center[i]),ce=float(ce[i]),spot=float(spot[i]),
            three_d_minus_ce=float(first),spot_minus_three_d=float(second),spot_minus_ce=float(second+first),
            independent_3d_95=interval(center[i],se[i],0.,n,n_ce),
            three_d_minus_ce_95=interval(first,se[i],sc,n,n_ce) if sc is not None else None,
            three_d_minus_fixed_ce_mean_reference_only_95=interval(first,se[i],0.,n,n_ce),
            spot_minus_three_d_95=interval(second,se[i],0.,n,n_ce),reference_mc_standard_error=float(se[i]),
            ce_standard_error=sc,signed_split_covariance=float(-se[i]**2),
            dominance_margin=float(margin),dominance_margin_95=marginal_ci if sc is not None else None,
            dominance_vs_fixed_ce_mean_reference_only_95=interval(margin,se[i],0.,n,n_ce),
            includes_ce_uncertainty=sc is not None,
            seed_mean_minus_pooled=float(measured[:,i].mean()-center[i]))
        src = case.get("terminal_source")
        if src is not None:
            shape_se = src["estimated_SE_of_equal_chain_source_mean"][i]
            nc = src["terminal_source_count"]
            joint_se = float(np.hypot(se[i],shape_se))
            # Independent scoring histories were drawn after the terminal source
            # population. A zero de-noised variance component is a point estimate.
            joint_n = min(n,nc)
            estimates[name].update(
                terminal_source_standard_error_estimate=shape_se,
                reference_se_including_terminal_source=joint_se,
                independent_3d_95_including_terminal_source_delta_method=(
                    interval(center[i],joint_se,0.,joint_n,n_ce)),
                signed_split_covariance_including_terminal_source=-joint_se**2,
                three_d_minus_ce_95_including_terminal_source_delta_method=(
                    interval(first,joint_se,sc,joint_n,n_ce) if sc is not None else None),
                spot_minus_three_d_95_including_terminal_source_delta_method=(
                    interval(second,joint_se,0.,joint_n,n_ce)),
                dominance_margin_95_including_terminal_source_delta_method=(
                    interval(margin,joint_se,sc/2,joint_n,n_ce) if sc is not None else None))
    answer = dict(independent_seed_count=n,independent_3d_k=case["pooled"]["k"],estimands=estimates,
                  convention="Positive dominance margin means that |SPOT-3D| > |3D-CE|. "
                  "Historical CE shares lack covariance; full comparison intervals are unavailable. "
                  "Separate reference-only intervals condition on the published CE means. "
                  "Statistical intervals omit numerical discretization and source-iteration systematics.")
    if paired is not None:
        # Match identities rather than assuming the two ensemble arrays are in the same order.
        def select(c):
            m = {}
            for row in c["replicas"]:
                key = row.get("seed",row.get("seed_file"))
                if key is None or key in m:
                    raise ValueError("Missing or repeated seed identity in paired comparison")
                m[key] = row.get("uncertainty_vector",values(row))
            return m
        fine, coarse = select(case),select(paired)
        if set(fine)!=set(coarse):
            raise ValueError("Paired grids have different seed identities")
        difference = np.stack([v-coarse[key] for key,v in fine.items()])
        pooled_delta = center-values(paired["pooled"])
        answer["paired_fine_minus_coarse"] = {name:dict(
            point=float(pooled_delta[i]), seed_mean=float(difference[:,i].mean()),
            standard_error=float(sem(difference)[i]),
            ci95=interval(pooled_delta[i],sem(difference)[i],0.,n,n_ce))
            for i,name in enumerate(LABELS)}
        # Confidence at two tested grids with a Bonferroni family-wise error of at most 5%.
        # Excludes unresolved spatial bias beyond these two grids.
        coarse_center = values(paired["pooled"])
        coarse_se = sem(samples(paired))
        robust = {}
        for i,name in enumerate(LABELS):
            if ce_sem[i] is None:
                robust[name] = None
                continue
            direction = np.sign(ce[i]-spot[i])
            midpoint = (ce[i]+spot[i])/2
            cis = [interval(direction*(val-midpoint),std,ce_sem[i]/2,n,n_ce,.975)
                   for val,std in ((center[i],se[i]),(coarse_center[i],coarse_se[i]))]
            same_side = ("SPOT_to_3D" if min(ci[0] for ci in cis)>0 else
                         "3D_to_CE" if max(ci[1] for ci in cis)<0 else "unresolved")
            robust[name] = dict(fine_margin_ci=cis[0],coarse_margin_ci=cis[1],
                                dominant_on_both_tested_grids=same_side)
        answer["two_tested_grids_simultaneous_95"] = robust
    return answer


def production_metrics(values):
    if isinstance(values,dict):
        values = [values[key] for key in PRODUCTION_FIELDS]
    values = np.asarray(values, dtype=float)
    if values.shape != (5,) or not np.isfinite(values).all() or values[0] <= 0:
        raise ValueError("Invalid independent 3D metrics")
    np.testing.assert_allclose(values[2:].sum(),1.,atol=1e-10,rtol=0)
    return dict(k=1e5/values[0],leakage=float(values[1]),zone_shares=values[2:].tolist())


def from_tallies(v):
    return dict(k=float(v[0]),leakage=float(v[1]+v[2]),zone_shares=(v[3:6]/v[3:6].sum()).tolist())


def case_from_document(value,key):
    if "pooled" in value:
        return value
    if "cases" in value:
        row = value["cases"][key]
        central = production_metrics(row["metrics"])
        if "chain_metrics" in row:
            run_seed = value["config"]["seed"]
            namespace = value["config"].get("warm_start",{}).get("seed_namespace_tag","cold")
            samples = [dict(seed=f"chain-{run_seed}-{namespace}-{i}",**production_metrics(data))
                       for i,data in enumerate(row["chain_metrics"])]
        else:
            ids = value.get("replicas",row.get("replicas"))
            if ids is None:
                raise ValueError("Frozen-source results are missing independent seed identities")
            samples = [dict(seed=rep["seed"],**production_metrics(data))
                       for rep,data in zip(ids,row["replica_metrics"],strict=True)]
            raw = np.array([r["cases"][key]["controlled"] for r in ids])
            n = len(raw)
            np.testing.assert_allclose(values(central),values(from_tallies(raw.mean(axis=0))),
                                       rtol=2e-13,atol=2e-10)
            jack = np.stack([values(from_tallies((raw.sum(axis=0)-v)/(n-1))) for v in raw])
            for rep,v,j in zip(samples,raw,jack,strict=True):
                np.testing.assert_allclose(values(rep),values(from_tallies(v)),rtol=2e-13,atol=2e-10)
                rep["uncertainty_vector"] = n*values(central)-(n-1)*j
        src=value.get("source_observable_uncertainty_from_chains",{}).get(key)
        return {"pooled":central,"replicas":samples,"terminal_source":src}
    if key is None and len(value)==1:
        return next(iter(value.values()))
    return value[key]


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("--key")
    p.add_argument("--paired-input",type=Path)
    p.add_argument("--paired-key")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    data = json.loads(a.input.read_text())
    if "cases" in data and a.key is None and not a.paired_input:
        result = {}
        base=data.get("base_grids",list(data["cases"]))
        for suffix in (""," updated"):
            previous = None
            for base_name in base:
                name=base_name+suffix
                if name not in data["cases"]:
                    continue
                current = case_from_document(data,name)
                result[name] = analyze(current,previous)
                if previous is not None:
                    result[name]["paired_coarser_case"] = previous_name
                previous, previous_name = current,name
                if suffix:
                    shift=analyze(current,case_from_document(data,base_name))["paired_fine_minus_coarse"]
                    result[name]["paired_one_update_minus_original"] = shift
    else:
        paired = case_from_document(json.loads(a.paired_input.read_text()),a.paired_key) if a.paired_input else None
        result = analyze(case_from_document(data,a.key),paired)
    output=json.dumps(result,indent=2,allow_nan=False)+"\n"
    if a.output:
        a.output.write_text(output)
    else:
        print(output,end="")
