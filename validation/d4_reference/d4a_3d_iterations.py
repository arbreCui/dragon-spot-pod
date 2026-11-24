"""Independent fresh-history power iterations for the signed 3-D D4-A fission source."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory

import numpy as np
from scipy.stats import t as student_t

from d4a_3d_prepare import OUT, SCRATCH, save_json
from d4a_3d_reference_xs import file_hash
from d4a_3d_fission_matrix import reference_values

NG = 370
OBS = ["k", "leak_bottom", "leak_top", "rate_lower", "rate_middle", "rate_upper", "removal"]


def parse_grid(text):
    dims = tuple(map(int, text.split(":")))
    if (len(dims) != 4 or dims[0]<3 or dims[0]%3 or dims[1] not in (1,9,25)
            or not all(x>0 for x in dims)):
        raise ValueError("Grid must be nz:nr:na:nphi with 3|nz and nr=1,9,25")
    return dims


def schedule(text):
    items = []
    for stage in text.split(","):
        generations, n = map(int, stage.lower().split("x"))
        if generations < 1 or n < 1:
            raise ValueError("Schedule entries must be positive")
        items.extend([n]*generations)
    return items


def source_law(grid, q, orbits):
    nz, nr, na, nphi = grid
    rods = {1:[217], 9:[1,*range(6,49,6)], 25:orbits}[nr]
    spatial = np.broadcast_to(np.asarray(rods)[None,:,None,None]/(217*nz*na*nphi),
                              grid).ravel()
    zone = np.repeat(np.arange(3), len(spatial)//3)
    law = spatial[:,None]*q[zone]
    np.testing.assert_allclose(law.sum(),1.,rtol=1e-12)
    return law


def initial(grid, proposal, flat):
    nz, nr, na, nphi = grid
    if flat:
        return proposal.copy()
    # Cell integrals of sin(pi*z/H), not its point values.
    shape = np.repeat(-np.diff(np.cos(np.pi*np.arange(nz+1)/nz)),nr*na*nphi)
    p = proposal*shape[:,None]
    return p/p.sum()


def refined_source(source, coarse, fine, coarse_law, fine_law):
    factors=tuple(b//a for a,b in zip(coarse,fine))
    if fine[1]!=coarse[1] or any(b<a or b%a for a,b in zip(coarse,fine)):
        raise ValueError(f"Need identical radial set and integer refinement in z/area/azimuth: {coarse} to {fine}")
    z,r,a,p=coarse
    dz,_,da,dp=factors
    copies=dz*da*dp
    source=source.reshape(*coarse,NG)
    mass=np.empty((z,dz,r,a,da,p,dp,NG))
    np.divide(source[:,None,:,:,None,:,None,:],copies,out=mass)
    # Cell partition used by C++: (((iz*nr + radial)*na + ia)*nphi + iphi).
    # Check every child at every energy, including signed bins and source tails.
    # Limit verification temporaries to a single original axial layer.
    coarse_law=coarse_law.reshape(*coarse,NG)
    fine_law=fine_law.reshape(mass.shape)
    max_merge,max_weight=0.,0.
    for k in range(z):
        merged=mass[k].sum(axis=(0,3,5))
        np.testing.assert_allclose(merged,source[k],rtol=8e-14,atol=0.)
        max_merge=max(max_merge,float(np.max(np.abs(merged-source[k]))))
        if np.any((coarse_law[k]==0)&(source[k]!=0)):
            raise ValueError("Parent source has nonzero mass outside the birth proposal")
        wc=np.divide(source[k],coarse_law[k],out=np.zeros_like(source[k]),where=coarse_law[k]!=0)
        wf=np.divide(mass[k],fine_law[k],out=np.zeros_like(mass[k]),where=fine_law[k]!=0)
        expected=np.broadcast_to(wc[None,:,:,None,:,None,:],wf.shape)
        np.testing.assert_allclose(wf,expected,rtol=8e-14,atol=0.)
        max_weight=max(max_weight,float(np.max(np.abs(wf-expected))))
    return mass.reshape(-1,NG), dict(subcells_per_parent=copies,
                                     max_abs_merge_error=max_merge,max_abs_importance_error=max_weight)


def parent_sources(index, args, config, meshes, laws, q, orbits):
    parent=config["warm_start"]
    coarse=parse_grid(parent["grid"])
    original_law=source_law(coarse,q,orbits)
    path=args.initial_chains/f"chain-{index:03}.npz"
    if file_hash(path)!=parent["checkpoint_sha256"][path.name]:
        raise ValueError(f"Changed parent checkpoint: {path}")
    with np.load(path,allow_pickle=False) as data:
        cfg=json.loads(data["config"].item())
        for name in ("physics.bin","physics.npz","adjoint.bin"):
            if cfg["input_sha256"][name]!=config["input_sha256"][name]:
                raise ValueError(f"Parent physics mismatch in {name}")
        position=cfg["grid"].index(parent["grid"])
        source=data[f"s{position}"]
        history=json.loads(data["history"].item())
        if not history:
            raise ValueError("Missing parent generations")
        np.testing.assert_allclose(source.sum(),1.,rtol=0,atol=5e-13)
        states,checks=zip(*[refined_source(source,coarse,g,original_law,p)
                            for g,p in zip(meshes,laws,strict=True)],strict=True)
    return list(states),dict(parent_chain=index,parent_generations=len(history),
                             parent_terminal_seed=history[-1]["seed"],refinement_checks=list(checks))


def update(prior, incidence, tallies, spectrum, proposal, mesh, gain):
    nc = prior.shape[0]
    raw, controls = tallies[:6], tallies[6:]
    grouped = incidence.reshape(3,nc//3,NG)
    produced = (grouped @ spectrum).reshape(prior.shape)
    raw_k = float(produced.sum())
    birth_by_zone = grouped.sum(axis=(1,2))
    # The count definition uses 32 unrenormalized, positive native chi spectra.
    # Comparing signed totals at a strict relative tol may fail after
    # cancellation; the absolute comparison is diagnostic rather than a gate.
    previous = prior.reshape(3,nc//3,NG)
    conditional = np.empty_like(previous)
    for z in range(3):
        denom = previous[z].sum()
        conditional[z] = previous[z]/denom if denom != 0 else 3*proposal.reshape(previous.shape)[z]
    produced += (controls[2:,None,None]*conditional).reshape(prior.shape)
    k = produced.sum()
    if not np.isfinite(produced).all() or not np.isfinite(tallies).all() or k<=0:
        raise ValueError(f"Invalid signed batch, integrated production {k}")
    target = produced/k
    updated = (1-gain)*prior + gain*target
    updated /= updated.sum()
    delta = target-prior
    nz,nr,na,nphi = mesh
    cell = updated.sum(axis=1).reshape(mesh)
    defect = delta.sum(axis=1).reshape(mesh)
    measured = (raw[:5]+controls).tolist()+[raw[5]]
    record = dict(raw=[raw_k,*raw.tolist()], controlled=[float(k),*measured],
                  controls=controls.tolist(), gain=gain,
                  Frow_minus_raw_nu=(birth_by_zone-raw[2:5]).tolist(),
                  negative_mass=float(-np.minimum(updated,0).sum()),
                  target_negative_mass=float(-np.minimum(target,0).sum()),
                  relative_L1_input_to_target=float(abs(delta).sum()),
                  z_L1_input_to_target=float(abs(defect.sum(axis=(1,2,3))).sum()),
                  radial_L1_input_to_target=float(abs(defect.sum(axis=(0,2,3))).sum()),
                  zone_L1_input_to_target=float(abs(defect.reshape(3,-1).sum(axis=1)).sum()),
                  z_source=cell.sum(axis=(1,2,3)).tolist(), radial_source=cell.sum(axis=(0,2,3)).tolist(),
                  max_abs_source_bin_update=float(abs(updated-prior).max()))
    return updated, record


def action(exe, physics, meshes, sources, laws, generation_seed, histories, directory):
    with TemporaryDirectory(prefix="generation-",dir=directory) as tmp:
        ip, op = Path(tmp)/"in.bin", Path(tmp)/"out.bin"
        with ip.open("wb") as stream:
            stream.write(struct.pack("<i",len(meshes)))
            for mesh, p, law in zip(meshes,sources,laws,strict=True):
                stream.write(struct.pack("<4i",*mesh))
                if np.any((law==0)&(p!=0)):
                    raise ValueError("Source lacks proposal support")
                np.divide(p,law,out=np.zeros_like(p),where=law!=0).astype("<f8",copy=False).tofile(stream)
        cmd = [str(exe),"--action",str(physics/"physics.bin"),str(physics/"adjoint.bin"),
               str(generation_seed),str(histories),str(ip),str(op)]
        subprocess.run(cmd,check=True)
        results = []
        with op.open("rb") as stream:
            for p in sources:
                a = np.fromfile(stream,"<f8",p.size).reshape(p.shape)
                t = np.fromfile(stream,"<f8",11)
                if len(t)!=11:
                    raise ValueError("Incomplete action score")
                results.append((a/histories,t/histories))
            if stream.read(1):
                raise ValueError("Unexpected bytes after action scores")
    return results


def checkpoint(path, config, log, states):
    with NamedTemporaryFile(dir=path.parent,delete=False) as stream:
        tmp = Path(stream.name)
        np.savez_compressed(stream, config=json.dumps(config), history=json.dumps(log,allow_nan=False),
                            **{f"s{i}":p for i,p in enumerate(states)})
    tmp.replace(path)


def chain(index, args, config, counts, meshes, laws, spectrum, q, orbits):
    path = args.dir/f"chain-{index:03}.npz"
    if path.exists():
        with np.load(path,allow_pickle=False) as loaded:
            if json.loads(loaded["config"].item())!=config:
                raise ValueError("Checkpoint settings or physical input identities changed")
            history = json.loads(loaded["history"].item())
            states = [loaded[f"s{i}"].copy() for i in range(len(meshes))]
        if [r["n"] for r in history]!=counts[:len(history)]:
            raise ValueError("Cannot change completed generations in schedule")
    else:
        history=[]
        if "warm_start" in config:
            states,start=parent_sources(index,args,config,meshes,laws,q,orbits)
        else:
            states=[initial(g,p,flat=(index%2==1)) for g,p in zip(meshes,laws,strict=True)]
            start={"initial_shape":"flat" if index%2 else "sine"}
    for j in range(len(history),len(counts)):
        # Distinct reproducible streams across independent chains and generations.
        namespace=[args.seed,0xD4AF,index,j] if "warm_start" in config else [args.seed,index,j]
        seed = int(np.random.SeedSequence(namespace).generate_state(1,dtype=np.uint64)[0])
        gain = args.step
        if args.decay_after and j+1>args.decay_after:
            gain*= (args.decay_after/(j+1))**args.decay
        outcomes = action(args.kernel,args.physics_dir,meshes,states,laws,seed,counts[j],args.dir)
        records=[]
        for i,(incidence,tallies) in enumerate(outcomes):
            states[i],r=update(states[i],incidence,tallies,spectrum,laws[i],meshes[i],gain)
            records.append(r)
        entry=dict(generation=j+1,n=counts[j],seed=seed,cases=records)
        if j==0:
            entry["start"]=start
        history.append(entry)
        checkpoint(path,config,history,states)
        print(f"chain {index} generation {j+1}/{len(counts)}: k={records[0]['controlled'][0]:.7f}",flush=True)
    return history


def metrics(vector):
    k, b, t, lower, middle, upper, removal=vector
    nu=lower+middle+upper
    if k<=0 or nu<=0:
        raise ValueError("Invalid source normalization in reported averages")
    return np.array([1e5/k,b+t,lower/nu,middle/nu,upper/nu])


def summary(directory,burn):
    data=[]
    config=None
    for path in sorted(directory.glob("chain-*.npz")):
        with np.load(path,allow_pickle=False) as loaded:
            cfg=json.loads(loaded["config"].item())
            if config is not None and cfg!=config:
                raise ValueError("Attempted to pool incompatible chains")
            config=cfg
            data.append(json.loads(loaded["history"].item()))
    if not data:
        raise ValueError("No chain checkpoints")
    stop=min(map(len,data))
    if not 0<=burn<stop:
        raise ValueError("No post-burn-in generations in common")
    if any([r["n"] for r in chain[:stop]] != [r["n"] for r in data[0][:stop]] for chain in data):
        raise ValueError("Inconsistent history counts across chains")
    used=[chain[burn:stop] for chain in data]
    spot,ce=reference_values()
    scale=np.array([-1,100,100,100,100])
    c=len(used)
    cases,draws={},{}
    def sem(a):
        return a.std(axis=0,ddof=1)/np.sqrt(len(a))
    for i,name in enumerate(config["grid"]):
        full=np.array([[r["cases"][i]["controlled"] for r in chain] for chain in used])
        raw=np.array([[r["cases"][i]["raw"] for r in chain] for chain in used])
        weights=np.array([r["n"] for r in used[0]])
        each=np.average(full,axis=1,weights=weights)
        raw_each=np.average(raw,axis=1,weights=weights)
        center=each.mean(axis=0)
        value=metrics(center)
        draws[name]=np.stack([metrics(v) for v in each])
        units=["inv_k_pcm","leak_fraction","lower_nu_fraction","middle_nu_fraction","upper_nu_fraction"]
        item=dict(controlled_scores=dict(zip(OBS,center.tolist())),raw_scores=dict(zip(OBS,raw_each.mean(axis=0).tolist())),
                  metrics=dict(zip(units,value.tolist())), chain_metrics=[metrics(a).tolist() for a in each],
                  three_d_minus_ce=((value-ce)*scale).tolist(),spot_minus_three_d=((spot-value)*scale).tolist(),
                  independent_balance_defect=float(center[1]+center[2]+center[6]-1),
                  postburn_max_negative_source_mass=max(r["cases"][i]["negative_mass"] for chain in used for r in chain),
                  last_generation=[chain[-1]["cases"][i] for chain in used])
        if c>=2:
            sigma=sem(np.array([metrics(v) for v in each]))*abs(scale)
            item["ref_only_se_pcm_and_pp"]=sigma.tolist()
            item["ref_only_95pct_halfwidth_pcm_and_pp"]=(sigma*student_t.ppf(.975,c-1)).tolist()
            item["raw_ref_only_se_pcm_and_pp"]=(sem(np.array([metrics(v) for v in raw_each]))*abs(scale)).tolist()
        if len(weights)>=2:
            split=len(weights)//2
            first=np.average(full[:,:split,:],axis=1,weights=weights[:split])
            last=np.average(full[:,split:,:],axis=1,weights=weights[split:])
            item["later_minus_earlier_half_pcm_and_pp"]=((metrics(last.mean(0))-metrics(first.mean(0)))*scale).tolist()
            if c>=2:
                moves=np.stack([(metrics(b)-metrics(a))*scale for a,b in zip(first,last)])
                item["later_minus_earlier_half_se_pcm_and_pp"]=sem(moves).tolist()
            for key in ("z_source","radial_source"):
                parts=np.array([[r["cases"][i][key] for r in chain] for chain in used]).mean(axis=0)
                shape_move=(np.average(parts[split:],axis=0,weights=weights[split:])-
                            np.average(parts[:split],axis=0,weights=weights[:split]))
                item[f"later_minus_earlier_half_{key}_l1"]=float(abs(shape_move).sum())
        if c>=2:
            parity_label=("odd_minus_even_parent_chain_means_pcm_and_pp" if "warm_start" in config
                          else "flat_minus_sine_initial_chain_means_pcm_and_pp")
            item[parity_label]=(
                (metrics(each[1::2].mean(axis=0))-metrics(each[::2].mean(axis=0)))*scale).tolist()
        cases[name]=item
    differences={}
    names=list(cases)
    for old,new in zip(names,names[1:]):
        # Grid cases within each chain use identical histories. Their differences
        # are paired; independent error propagation would lose that covariance.
        moved=(draws[new]-draws[old])*scale
        pair=dict(change_pcm_and_pp=((
            np.fromiter(cases[new]["metrics"].values(),dtype=float)-
            np.fromiter(cases[old]["metrics"].values(),dtype=float))*scale).tolist())
        if c>=2:
            pair["paired_95pct_halfwidth_pcm_and_pp"]=(sem(moved)*student_t.ppf(.975,c-1)).tolist()
        differences[f"{new} minus {old}"]=pair
    return dict(config=config,chains=c,burn_in=burn,common_generations=stop,
                total_active_histories=c*sum(r["n"] for r in used[0]),
                comparison_units=["reactivity_pcm","leakage_pp","lower_share_pp","middle_share_pp","upper_share_pp"],
                cases=cases,adjacent_paired_mesh_changes=differences)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=["run","summary"])
    p.add_argument("--dir",type=Path,required=True)
    p.add_argument("--physics-dir",type=Path,default=SCRATCH)
    p.add_argument("--kernel",type=Path)
    p.add_argument("--grid",action="append")
    p.add_argument("--initial-chains",type=Path,help="Frozen parent checkpoints for the same indexed chains")
    p.add_argument("--initial-grid",help="Grid in each parent checkpoint to split by exact subcell volumes")
    p.add_argument("--schedule",default="12x40000")
    p.add_argument("--chains",type=int,default=4)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--seed",type=int,default=628041)
    p.add_argument("--step",type=float,default=1.)
    p.add_argument("--decay-after",type=int,default=0)
    p.add_argument("--decay",type=float,default=.7)
    p.add_argument("--burn-in",type=int,default=6)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    args.dir=args.dir.resolve()
    if args.mode=="run":
        args.kernel=args.kernel.resolve() if args.kernel else (args.physics_dir/"histories_action").resolve()
        args.physics_dir=args.physics_dir.resolve()
        args.dir.mkdir(parents=True,exist_ok=True)
        labels=args.grid or ["12:9:1:1"]
        meshes=list(map(parse_grid,labels))
        counts=schedule(args.schedule)
        if not (0<args.step<=1 and args.decay>=0 and args.decay_after>=0 and args.chains>0
                and args.workers>0 and 0<=args.burn_in<len(counts) and len(labels)==len(set(labels))):
            raise ValueError("Invalid iteration settings")
        files=[args.kernel,*[args.physics_dir/n for n in ("physics.bin","physics.npz","adjoint.bin")]]
        config=dict(grid=labels,step=args.step,decay_after=args.decay_after,decay=args.decay,seed=args.seed,
                    input_sha256={file.name:file_hash(file) for file in files})
        if bool(args.initial_chains)!=bool(args.initial_grid):
            raise ValueError("--initial-chains and --initial-grid must be supplied together")
        if args.initial_chains:
            args.initial_chains=args.initial_chains.resolve()
            if args.initial_chains==args.dir:
                raise ValueError("A warm-start run must write outside the frozen parent directory")
            parent_paths=sorted(args.initial_chains.glob("chain-*.npz"))
            hashes={f.name:file_hash(f) for f in parent_paths}
            if any(f"chain-{i:03}.npz" not in hashes for i in range(args.chains)):
                raise ValueError("A requested chain has no matching parent terminal field")
            new_seeds={int(np.random.SeedSequence([args.seed,0xD4AF,i,j]).generate_state(1,dtype=np.uint64)[0])
                       for i in range(args.chains) for j in range(len(counts))}
            for f in parent_paths:
                with np.load(f,allow_pickle=False) as data:
                    if new_seeds.intersection(r["seed"] for r in json.loads(data["history"].item())):
                        raise ValueError("Warm start would reuse a parent generation stream")
            config["warm_start"]=dict(grid=args.initial_grid,parent_directory=str(args.initial_chains),
                                      checkpoint_sha256=hashes,seed_namespace_tag=0xD4AF,
                                      method="indexed parent source split uniformly over equal-volume child bins")
        with np.load(args.physics_dir/"physics.npz",allow_pickle=False) as f:
            q,fspectrum=f["q"],f["fspectrum"]
        orbits=json.loads((OUT/"geometry.json").read_text())["pin_orbit_multiplicities"]
        laws=[source_law(g,q,orbits) for g in meshes]
        with ThreadPoolExecutor(max_workers=min(args.workers,args.chains)) as pool:
            list(pool.map(lambda i:chain(i,args,config,counts,meshes,laws,fspectrum,q,orbits),range(args.chains)))
    result=summary(args.dir,args.burn_in)
    save_json(args.output or args.dir/"summary.json",result)
    print(f"Summarized {result['chains']} chains, {result['total_active_histories']} active histories.")


if __name__=="__main__":
    main()
