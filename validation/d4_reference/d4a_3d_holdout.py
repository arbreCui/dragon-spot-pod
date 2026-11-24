"""Independent fixed-source validation for the D4-A stochastic power iterations."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.stats import t as student_t

from d4a_3d_iterations import OBS, NG, OUT, action, metrics, parse_grid, source_law
from d4a_3d_prepare import SCRATCH, save_json
from d4a_3d_reference_xs import file_hash
from d4a_3d_fission_matrix import reference_values


SCALE = np.array([-1.,100,100,100,100])
METRIC_NAMES = ["inv_k_pcm","leak_fraction","lower_nu_fraction","middle_nu_fraction","upper_nu_fraction"]


def save_fields(path, fields):
    with NamedTemporaryFile(dir=path.parent,delete=False) as stream:
        tmp=Path(stream.name)
        np.savez_compressed(stream,**fields)
    tmp.replace(path)


def profiles(field, mesh):
    cell=field.sum(axis=1).reshape(mesh)
    return {"axial":cell.sum(axis=(1,2,3)), "radial":cell.sum(axis=(0,2,3)),
            "zone":cell.reshape(3,-1).sum(axis=1)}


def read_chains(directory, wanted):
    paths=sorted(directory.glob("chain-*.npz"))
    if not paths:
        raise ValueError(f"No iteration chain in {directory}")
    identity=None
    states={}
    seeds=set()
    files={}
    for path in paths:
        before=file_hash(path)
        with np.load(path,allow_pickle=False) as data:
            config=json.loads(data["config"].item())
            history=json.loads(data["history"].item())
            layout=(config, [r["n"] for r in history])
            if not history or (identity is not None and layout!=identity):
                raise ValueError("All final sources must share settings and completed generations")
            identity=layout
            used={r["seed"] for r in history}
            if used & seeds:
                raise ValueError("Duplicate random streams across input chains")
            seeds |= used
            for i,grid in enumerate(config["grid"]):
                if not wanted or grid in wanted:
                    field=data[f"s{i}"]
                    np.testing.assert_allclose(field.sum(),1.,atol=5e-13,rtol=0)
                    states.setdefault(grid,[]).append(field)
        if before!=file_hash(path):
            raise RuntimeError(f"Iteration advanced while reading {path}")
        files[path.name]=before
    if wanted and set(states)!=set(wanted):
        raise ValueError("One or more requested grids absent in iteration chain")
    return states, seeds, files, identity


def score_response(prior, incidence, tally, mesh, law, spectra):
    raw=tally[:6]
    cv=tally[6:]
    origin=prior.reshape(3,-1,NG)
    produced=(incidence.reshape(origin.shape) @ spectra)
    raw_k=float(produced.sum())
    for z,denom in enumerate(origin.sum(axis=(1,2))):
        conditional=origin[z]/denom if denom else 3*law.reshape(origin.shape)[z]
        produced[z]+=cv[z+2]*conditional
    field=produced.reshape(prior.shape)
    chosen=np.r_[field.sum(),raw[:5]+cv,raw[5]]
    unadjusted=np.r_[raw_k,raw]
    if not np.isfinite(chosen).all() or not np.isfinite(field).all() or chosen[0]<=0:
        raise ValueError("Unusable signed action result")
    return field, dict(controlled=chosen.tolist(), raw=unadjusted.tolist(), controls=cv.tolist(),
                       updated_profiles={k:v.tolist() for k,v in profiles(field/chosen[0],mesh).items()})


def sem(values):
    return np.std(values,axis=0,ddof=1)/np.sqrt(len(values))


def metric_summary(score_vectors):
    center=metrics(score_vectors.mean(axis=0))
    copies=np.stack([metrics(s) for s in score_vectors])
    # Delete-one covariance respects the shared fission denominator.
    r=len(copies)
    jack=np.stack([metrics((score_vectors.sum(axis=0)-s)/(r-1)) for s in score_vectors])
    std=jack.std(axis=0,ddof=1)*(r-1)/np.sqrt(r)
    return center,copies,jack,std


def source_uncertainty(states, mesh):
    source=np.mean(states,axis=0)
    ps=[profiles(p,mesh) for p in states]
    report={"number_of_chains":len(states),
            "individual_final_L1_to_arithmetic_mean":[float(abs(p-source).sum()) for p in states],
            "mean_source_negative_mass":float(-np.minimum(source,0).sum())}
    for key in ps[0]:
        values=np.asarray([p[key] for p in ps])
        stat={"mean":values.mean(axis=0).tolist()}
        if len(states)>1:
            stat["across_chain_standard_error_of_source_mean"]=sem(values).tolist()
        report[key]=stat
    return source,report


def chain_observable_variance(samples):
    # Conditional MC common random numbers across source inputs. Remove the
    # estimated MC contribution to the *across-target* variance. Delta method
    # for inverse k and normalized rates; also return the uncorrected split.
    nc,nr,_=samples.shape
    values=np.stack([np.stack([metrics(a) for a in row]) for row in samples])
    source_mean=np.stack([metrics(row.mean(0)) for row in samples])
    observed=source_mean.var(axis=0,ddof=1)
    centered=values-values.mean(axis=0,keepdims=True)
    inner=centered.var(axis=1,ddof=1).sum(axis=0)/(nr*(nc-1))
    return dict(terminal_source_count=nc,conditional_replicates=nr,
                units=["pcm","pp","pp","pp","pp"],
                observed_across_source_sd=(np.sqrt(observed)*abs(SCALE)).tolist(),
                common_MC_contrast_noise_sd=(np.sqrt(inner)*abs(SCALE)).tolist(),
                estimated_SE_of_equal_chain_source_mean=(
                    np.sqrt(np.maximum(observed-inner,0)/nc)*abs(SCALE)).tolist(),
                untruncated_source_variance=((observed-inner)*SCALE**2).tolist())


def run(args):
    chains,args.dir=args.chains.resolve(),args.dir.resolve()
    args.dir.mkdir(parents=True,exist_ok=True)
    args.physics_dir=args.physics_dir.resolve()
    args.kernel=args.kernel.resolve()
    report_path=args.dir/f"phase{args.phase}.json"
    field_path=args.dir/f"phase{args.phase}_sources.npz"
    if report_path.exists() or field_path.exists():
        raise FileExistsError("Existing holdout phase; use its saved result or a new directory")
    if args.replicas<2 or args.n<1 or args.workers<1:
        raise ValueError("Require at least two independent replicates and positive history counts")
    states,forbidden,files,layout=read_chains(chains,args.grid)
    cfg,ns=layout
    inputs={p.name:file_hash(p) for p in [args.kernel,*[args.physics_dir/n for n in (
        "physics.npz","physics.bin","adjoint.bin")]]}
    if inputs!=cfg["input_sha256"]:
        raise ValueError("Conditional validation kernel or transport input differs from iteration")
    with np.load(args.physics_dir/"physics.npz",allow_pickle=False) as p:
        q,spectra=p["q"],p["fspectrum"]
    geom=json.loads((OUT/"geometry.json").read_text())
    orbits=geom["pin_orbit_multiplicities"]
    labels=list(states)
    grids=[parse_grid(g) for g in labels]
    laws=[source_law(g,q,orbits) for g in grids]
    prepared=[source_uncertainty(states[g],m) for g,m in zip(labels,grids)]
    old=[a for a,_ in prepared]
    shape_uncertainty={g:stat for g,(_,stat) in zip(labels,prepared)}
    parent={}
    if args.phase==2:
        first=args.dir/"phase1.json"
        src=args.dir/"phase1_sources.npz"
        prior=json.loads(first.read_text())
        if (prior["input_chains_sha256"]!=files or prior["physical_sha256"]!=inputs
                or prior["base_grids"]!=labels or prior["field_sha256"]!=file_hash(src)):
            raise ValueError("Terminal chains, inputs, grid list or first holdout fields have changed")
        forbidden.update(x["seed"] for x in prior["replicas"])
        with np.load(src,allow_pickle=False) as saved:
            new=[saved[f"update_{i}"].copy() for i in range(len(old))]
            for i,p in enumerate(old):
                np.testing.assert_array_equal(p,saved[f"source_{i}"])
        parent={"first_phase_sha256":file_hash(first),"first_source_fields_sha256":file_hash(src)}
    names=list(labels)
    mesh_ids=list(range(len(labels)))
    sources=list(old)
    if args.phase==2:
        names.extend(g+" updated" for g in labels)
        mesh_ids.extend(range(len(labels)))
        sources.extend(new)
    regular=len(names)
    for selected in (args.score_chain_sources or []):
        idx=labels.index(selected)
        if len(states[selected])<2:
            raise ValueError("Chain-source variance needs multiple chains")
        for j,p in enumerate(states[selected]):
            names.append(f"{selected} chain {j}")
            mesh_ids.append(idx)
            sources.append(p)
    meshes=[grids[i] for i in mesh_ids]
    case_laws=[laws[i] for i in mesh_ids]
    seeds=[int(np.random.SeedSequence([args.seed,0xd4a,args.phase,i]).generate_state(
        1,dtype=np.uint64)[0]) for i in range(args.replicas)]
    if len(set(seeds))!=len(seeds) or forbidden.intersection(seeds):
        raise ValueError("Overlap in independent random streams")

    def replicate(i):
        return action(args.kernel,args.physics_dir,meshes,sources,case_laws,seeds[i],args.n,args.dir)

    records=[]
    field_sums=[np.zeros_like(p) for p in sources[:regular]]
    # Only workers-sized waves retain dense per-replicate arrays in RAM.
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for first in range(0,args.replicas,args.workers):
            ids=range(first,min(first+args.workers,args.replicas))
            for i,outputs in zip(ids,pool.map(replicate,ids)):
                entry={"id":i,"seed":seeds[i],"histories":args.n,"cases":{}}
                for j,(incidence,tallies) in enumerate(outputs):
                    response,score=score_response(sources[j],incidence,tallies,meshes[j],case_laws[j],spectra)
                    if j<regular:
                        field_sums[j]+=response
                    entry["cases"][names[j]]=score
                records.append(entry)
                print(f"phase {args.phase} holdout {i+1}/{args.replicas}",flush=True)

    fields={}
    cases={}
    jacks={}
    all_samples={}
    spot,ce=reference_values()
    critical=float(student_t.ppf(.975,args.replicas-1))
    for j,name in enumerate(names):
        controlled=np.array([r["cases"][name]["controlled"] for r in records])
        all_samples[name]=controlled
        raw=np.array([r["cases"][name]["raw"] for r in records])
        center,indiv,jack,std=metric_summary(controlled)
        jacks[name]=jack
        raw_center,_,_,raw_std=metric_summary(raw)
        cases[name]=dict(metrics=dict(zip(METRIC_NAMES,center.tolist())),replica_metrics=indiv.tolist(),
                         mean_controlled_scores=dict(zip(OBS,controlled.mean(0).tolist())),
                         mean_raw_scores=dict(zip(OBS,raw.mean(0).tolist())),
                         raw_metrics=dict(zip(METRIC_NAMES,raw_center.tolist())),
                         raw_ref_only_se_pcm_and_pp=(abs(SCALE)*raw_std).tolist(),
                         ref_only_se_pcm_and_pp=(abs(SCALE)*std).tolist(),
                         ref_only_95pct_halfwidth_pcm_and_pp=(critical*abs(SCALE)*std).tolist(),
                         three_d_minus_ce=((center-ce)*SCALE).tolist(),spot_minus_three_d=((spot-center)*SCALE).tolist())
        if j<regular:
            response=field_sums[j]/args.replicas
            updated=response/response.sum()
            fields[f"source_{j}"]=sources[j]
            fields[f"update_{j}"]=updated
            profiles_old,profiles_new=profiles(sources[j],meshes[j]),profiles(updated,meshes[j])
            profile_se={}
            for k,target in profiles_new.items():
                # Each replica stored a separately normalized shape. Recover
                # its unnormalized response before pooling or deleting it.
                kk=controlled[:,0]
                samples=np.asarray([r["cases"][name]["updated_profiles"][k] for r in records])*kk[:,None]
                np.testing.assert_allclose(samples.sum(0)/kk.sum(),target,atol=2e-13,rtol=1e-12)
                deleted=(samples.sum(0)-samples)/(kk.sum()-kk)[:,None]
                profile_se[k]=(deleted.std(axis=0,ddof=1)*(len(kk)-1)/np.sqrt(len(kk))).tolist()
            cases[name]["source_defect"]=dict(
                normalized_L1=float(abs(updated-sources[j]).sum()),
                source_negative_mass=float(-np.minimum(sources[j],0).sum()),
                updated_negative_mass=float(-np.minimum(updated,0).sum()),
                old={k:v.tolist() for k,v in profiles_old.items()},
                updated={k:v.tolist() for k,v in profiles_new.items()},
                conditional_profile_standard_error=profile_se,
                profile_L1={k:float(abs(profiles_new[k]-v).sum()) for k,v in profiles_old.items()})

    def paired(first,second):
        # Delete-one, paired through all trials, includes covariance between tallies and cases.
        shift=(jacks[second]-jacks[first])*SCALE
        delta=(np.fromiter(cases[second]["metrics"].values(),float)-np.fromiter(
            cases[first]["metrics"].values(),float))*SCALE
        return dict(delta_pcm_and_pp=delta.tolist(),paired_95pct_halfwidth_pcm_and_pp=(
            critical*shift.std(axis=0,ddof=1)*(args.replicas-1)/np.sqrt(args.replicas)).tolist())

    shifts={g:paired(g,g+" updated") for g in labels} if args.phase==2 else {}
    mesh_changes={f"{b} minus {a}":paired(a,b) for a,b in zip(labels,labels[1:])}
    outer={}
    for g in (args.score_chain_sources or []):
        chain_values=np.array([all_samples[f"{g} chain {j}"] for j in range(len(states[g]))])
        outer[g]=chain_observable_variance(chain_values)
    save_fields(field_path,fields)
    report=dict(phase=args.phase,base_grids=labels,cases=cases,paired_one_update_effect=shifts,
                adjacent_paired_mesh_changes=mesh_changes,replicas=records,
                histories_per_replica=args.n,conditional_independent_replicas=args.replicas,
                source_shape_uncertainty_from_chains=shape_uncertainty,
                source_observable_uncertainty_from_chains=outer,
                input_chains_sha256=files,iteration_histories_per_generation=ns,physical_sha256=inputs,
                phase_seed=args.seed,field_sha256=file_hash(field_path),parent=parent,
                frozen_source_note="Arithmetic mean of normalized signed terminal chain sources. Phase 2 conditions "
                "on the first independent holdout update. Conditional intervals exclude uncertainty of that update, "
                "initial converged source, CE reference and source discretization.")
    save_json(report_path,report)
    return report_path


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase",type=int,choices=(1,2),required=True)
    p.add_argument("--chains",type=Path,required=True)
    p.add_argument("--dir",type=Path,required=True)
    p.add_argument("--kernel",type=Path,required=True)
    p.add_argument("--physics-dir",type=Path,default=SCRATCH)
    p.add_argument("--grid",action="append")
    p.add_argument("--score-chain-sources",action="append")
    p.add_argument("--seed",type=int,default=839881)
    p.add_argument("--replicas",type=int,default=8)
    p.add_argument("--n",type=int,default=500000)
    p.add_argument("--workers",type=int,default=4)
    print(run(p.parse_args()))
