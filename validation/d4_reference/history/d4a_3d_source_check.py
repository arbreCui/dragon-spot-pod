"""Apply fresh paired flights to the frozen, once-updated and twice-updated finest source."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np
from scipy.stats import t

from d4a_3d_holdout import action, metric_summary, parse_grid, source_law, SCALE
from d4a_3d_prepare import OUT, SCRATCH, save_json
from d4a_3d_reference_xs import file_hash


def run(args):
    first, second = [json.loads((args.holdout/f"phase{i}.json").read_text()) for i in (1, 2)]
    path = args.holdout/"phase2_sources.npz"
    if file_hash(path) != second["field_sha256"] or second["parent"]["first_phase_sha256"] != file_hash(args.holdout/"phase1.json"):
        raise ValueError("Independent update lineage changed")
    label = "96:25:4:2"
    i = second["base_grids"].index(label)
    j = i+len(second["base_grids"])
    with np.load(path) as data:
        states = [data[f"source_{i}"],data[f"source_{j}"],data[f"update_{j}"]]
    mesh = parse_grid(label)
    with np.load(args.physics/"physics.npz") as physics:
        law = source_law(mesh,physics["q"],json.loads((OUT/"geometry.json").read_text())["pin_orbit_multiplicities"])
    seeds = [int(np.random.SeedSequence([932157,3,n]).generate_state(1,dtype=np.uint64)[0])
             for n in range(args.replicas)]
    old = {r["seed"] for doc in (first,second) for r in doc["replicas"]}
    if old.intersection(seeds) or len(set(seeds)) != len(seeds):
        raise ValueError("Repeated validation seed")
    def score(seed):
        outputs = action(args.kernel,args.physics,[mesh]*3,states,[law]*3,seed,args.n,args.holdout)
        rows = []
        for incidence,values in outputs:
            raw,control=values[:6],values[6:]
            k=incidence.sum()+control[2:].sum()
            rows.append([k,*(raw[:5]+control),raw[5]])
        return rows
    with ThreadPoolExecutor(args.workers) as pool:
        scores=np.array(list(pool.map(score,seeds)))
    values=[metric_summary(scores[:,i,:]) for i in range(3)]
    changes=[]
    for idx in (1,2):
        point=(values[idx][0]-values[idx-1][0])*SCALE
        pseudo=values[idx][2]-values[idx-1][2]
        half=t.ppf(.975,len(seeds)-1)*pseudo.std(axis=0,ddof=1)*(len(seeds)-1)/np.sqrt(len(seeds))*abs(SCALE)
        changes.append(dict(point=point.tolist(),ci95=np.stack([point-half,point+half],axis=1).tolist()))
    report=dict(grid=label,units=["reactivity_pcm","leakage_pp","lower_share_pp","middle_share_pp","upper_share_pp"],
                source_order=["frozen","one independent update","two successive independent updates"],
                kernel_sha256=file_hash(args.kernel),phase2_archive_sha256=second["field_sha256"],
                seeds=seeds,histories_per_replica=args.n,scores=scores.tolist(),adjacent_updates=changes,
                scope="Intervals condition on the three fixed sources; common flights across sources.")
    save_json(args.output,report)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--holdout",type=Path,required=True)
    p.add_argument("--physics",type=Path,default=SCRATCH)
    p.add_argument("--kernel",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--replicas",type=int,default=10)
    p.add_argument("--workers",type=int,default=10)
    p.add_argument("--n",type=int,default=160000)
    run(p.parse_args())
