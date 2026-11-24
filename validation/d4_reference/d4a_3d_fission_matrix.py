"""Estimate the signed spatial/energy fission operator from independent 3D fixed-source flights.

Each input file is one independent random seed. Only fission sites are binned;
collisions, interfaces, white walls and vacuum leakage are scored on the native trajectories.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import ArpackNoConvergence, LinearOperator, eigs
from scipy.stats import t as student_t

NG = 370
ART = Path(__file__).resolve().parents[1] / "artifacts"
RECORD = np.dtype([(name, dtype) for names, dtype in [
    (("g0", "g1"), "<u2"), (("ring0", "ring1", "orbit0", "orbit1"), "u1"),
    (("z0", "z1", "area0", "area1"), "<f4"),
    (("birth", "leak_bottom", "leak_top", "rate0", "rate1", "rate2", "removal"), "<f8"),
] for name in names], align=False)
TALLIES = ("leak_bottom", "leak_top", "rate0", "rate1", "rate2", "removal")
assert RECORD.itemsize == 80
SITE = np.dtype([("history","<u4"),("bin","<u2"),("g1","<u2"),("c","<f8"),("b","<f8")])
assert SITE.itemsize == 24
ORBIT_RING = np.searchsorted([(ring+1)**2//4 for ring in range(9)], np.arange(25), side="right")-1
NR = {"all":1,"ring":9,"orbit":25}


def spectra(physics):
    with np.load(physics) as data:
        q = np.asarray(data["q"], dtype=float)
        f = np.asarray(data["fspectrum"], dtype=float)
    if q.shape != (3, NG) or f.shape != (3, NG, NG) or np.any(q < 0) or np.any(f < 0):
        raise ValueError("Invalid source or conditional fission spectrum")
    np.testing.assert_allclose(q.sum(axis=1), 1., atol=2e-12, rtol=0)
    np.testing.assert_allclose(f.sum(axis=2), 1., atol=2e-12, rtol=0)
    if np.any((q[:, None, :] == 0) & (f != 0)):
        raise ValueError("A physical fission spectrum is outside proposal support")
    # Ratio before factorization preserves the actual history importance weights even in small tails.
    ratio = np.divide(f, q[:, None, :], out=np.zeros_like(f), where=q[:, None, :] > 0)
    factors = []
    for zone in range(3):
        block = ratio[zone] - (q[zone]>0)
        u, s, vt = np.linalg.svd(block, full_matrices=False)
        rank = int(np.sum(s > s[0]*np.finfo(float).eps*NG))
        left = u[:, :rank]*np.sqrt(s[:rank])
        right = np.sqrt(s[:rank, None])*vt[:rank]
        np.testing.assert_allclose(left@right, block, rtol=3e-11, atol=2e-11)
        factors.append((left, right))
    return q, factors


def grid(spec):
    z, label, a = spec.split(":")
    z, a = int(z), int(a)
    if z < 3 or z % 3 or z > 192 or label not in NR or a not in (1, 2, 4, 8):
        raise ValueError("Grid format is a multiple-of-three axial count:all/ring/orbit:area count")
    return z, label, a


def cell_group(record, end, mesh):
    nz, label, na = mesh
    nr = NR[label]
    z, a, g = (record[k+end] for k in ("z", "area", "g"))
    r = np.zeros(len(z),np.int32) if label=="all" else record[label+end]
    if (not np.isfinite(z).all() or not np.isfinite(a).all() or np.any(z < 0) or
            np.any(z > 150) or np.any(a < 0) or np.any(a > 1) or np.any(r >= nr) or np.any(g >= NG)):
        raise ValueError(f"Invalid {end} fission-site coordinates")
    iz = np.minimum((z.astype(float)*(nz/150.)).astype(np.int32), nz-1)
    ia = np.minimum((a.astype(float)*na).astype(np.int32), na-1)
    return (iz*nr + r)*na + ia, g


def accumulate(path, mesh, q):
    nz, label, na = mesh
    nc = nz*NR[label]*na
    nstate = nc*NG
    count = np.zeros(nc, dtype=np.int64)
    record_bytes = path.stat().st_size
    if not record_bytes or record_bytes % RECORD.itemsize:
        raise ValueError(f"Incomplete history file: {path}")
    all_records = np.memmap(path, dtype=RECORD, mode="r")
    combined = None
    face_hits = np.zeros((2, 4), dtype=np.int64)
    sites_path = path.with_suffix(".sites")
    full_sites = sites_path.is_file()
    if full_sites and (48 % nz or na > 2):
        raise ValueError("All-collision sites support axial divisors of 48 and one or two area bins")
    dimensions = (nstate+nc+len(TALLIES), nstate)
    source_ids = np.empty(len(all_records),dtype=np.int32) if full_sites else None
    for first in range(0, len(all_records), 500_000):
        rec = all_records[first:first+500_000]
        cell0, g0 = cell_group(rec, "0", mesh)
        level = cell0 // (nc//3)
        if np.any(q[level, g0] <= 0):
            raise ValueError("History emitted in a group with zero sampling probability")
        count += np.bincount(cell0, minlength=nc)
        src = cell0*NG + g0
        if full_sites:
            source_ids[first:first+len(rec)] = src
        active = rec["birth"] != 0
        sites = rec[active]
        cell1, g1 = cell_group(sites, "1", mesh)
        for end, points in enumerate((rec, sites)):
            z = points["z"+str(end)]
            for j, height in enumerate((50., 100., 150.)):
                face_hits[end,j] += np.count_nonzero(z == height)
            face_hits[end,3] += np.count_nonzero(points["area"+str(end)] == 1.)
        rows = [] if full_sites else [cell1*NG + g1,nstate+cell1]
        cols = [] if full_sites else [src[active],src[active]]
        vals = [] if full_sites else [rec["birth"][active],rec["birth"][active]]
        # Many histories share the same source state. Sum each observable once per state.
        present, inverse = np.unique(src, return_inverse=True)
        for i, name in enumerate(TALLIES):
            summed = np.bincount(inverse, weights=rec[name], minlength=len(present))
            nonzero = summed != 0
            rows.append(np.full(nonzero.sum(), nstate+nc+i, dtype=np.int32))
            cols.append(present[nonzero])
            vals.append(summed[nonzero])
        values = np.concatenate(vals)
        if not np.isfinite(values).all():
            raise ValueError("Nonfinite score")
        block = sparse.coo_matrix((values, (np.concatenate(rows), np.concatenate(cols))),shape=dimensions).tocsr()
        combined = block if combined is None else combined+block
    if full_sites:
        if not sites_path.stat().st_size or sites_path.stat().st_size % SITE.itemsize:
            raise ValueError(f"Incomplete collision-site file: {sites_path}")
        deposits = np.memmap(sites_path,dtype=SITE,mode="r")
        expected = np.column_stack([all_records[key] for key in TALLIES[2:5]]).ravel()
        measured = np.zeros_like(expected)
        magnitudes = np.zeros_like(expected)
        nr = NR[label]
        dense = np.zeros(dimensions[0]*dimensions[1]) if nstate<=2250 else None
        levels = []
        for first in range(0,len(deposits),500_000):
            items = deposits[first:first+500_000]
            h, fine, g = items["history"], items["bin"].astype(np.int32), items["g1"]
            c, b = items["c"], items["b"]
            if np.any(h >= len(all_records)) or np.any(fine >= 48*25*2) or np.any(g >= NG):
                raise ValueError("Invalid site history, position or group")
            if not (np.isfinite(c).all() and np.isfinite(b).all()) or np.any(abs(c)>abs(b)*(1+1e-11)+1e-13):
                raise ValueError("Signed bin-integrated fission exceeds its absolute production")
            z, orbit, area = fine//50, (fine//2)%25, fine%2
            radial = 0 if label=="all" else (ORBIT_RING[orbit] if label=="ring" else orbit)
            cell = ((z//(48//nz))*nr + radial)*na + area//(2//na)
            indices = source_ids[h]
            # Conditional on a complete flight, each bin contributes c*q + b*(f[g]-q).
            # The exact score c has no extra reservoir variance; the residual spectrum
            # is sampled with its original signed weights.
            row = np.concatenate((cell*NG+g,nstate+cell))
            col = np.tile(indices,2)
            value = np.concatenate((b,c))
            if dense is not None:
                dense += np.bincount(row.astype(np.int64)*nstate+col,weights=value,minlength=dense.size)
            else:
                piece = sparse.coo_matrix((value,(row,col)),shape=dimensions).tocsr()
                # Merge similarly sized blocks. Repeatedly copying a cumulative 370-group
                # matrix per chunk is quadratic in the number of histories.
                level = 0
                while level < len(levels) and levels[level] is not None:
                    piece += levels[level]
                    levels[level] = None
                    level += 1
                if level == len(levels):
                    levels.append(piece)
                else:
                    levels[level] = piece
            hzone = 3*h + z//16
            np.add.at(measured,hzone,c)
            np.add.at(magnitudes,hzone,abs(b))
        # Raw nu-fission and summed production differ by archived chi roundoff.
        if np.any(abs(measured-expected) > 1e-7*magnitudes+1e-10):
            raise ValueError("All-collision sites do not reproduce each flight's independent nu-fission tally")
        if dense is not None:
            combined += sparse.csr_matrix(dense.reshape(dimensions))
        for level,piece in enumerate(levels):
            if piece is not None:
                combined += piece
                levels[level] = None
    return combined, count, face_hits


def solve(raw, count, q, factors, face_hits):
    nc = len(count)
    result = dict(histories=int(count.sum()), min_histories_per_cell=int(count.min()),
                  median_histories_per_cell=float(np.median(count)), empty_cells=int((count == 0).sum()),
                  cells_under_50=int((count < 50).sum()), source_cells=nc,
                  float32_exact_boundary_counts=dict(
                      columns=["z50", "z100", "z150", "area1"], source=face_hits[0].tolist(),
                      collision_with_birth=face_hits[1].tolist()))
    if np.any(count == 0):
        return dict(**result, status="empty_source_cells")
    inv_count = 1./count.reshape(3, nc//3, 1)
    rank = max(left.shape[1] for left, _ in factors)+1
    left = np.zeros((3,NG,rank))
    right = np.zeros((3,rank,NG))
    for zone, (a,b) in enumerate(factors):
        left[zone,:,:a.shape[1]] = a
        right[zone,:b.shape[0]] = b
    right[:,-1,:] = q>0
    shape = (3, nc//3, rank)
    applications = 0

    def apply(coef, include_scores=False):
        nonlocal applications
        applications += 1
        ratio = coef.reshape(shape) @ right
        outcome = raw @ (ratio*inv_count).ravel()
        birth_incident = outcome[:nc*NG].reshape(3,nc//3,NG)
        new_coef = birth_incident @ left
        new_coef[:,:,-1] = outcome[nc*NG:nc*(NG+1)].reshape(3,nc//3)
        return (new_coef, outcome[-len(TALLIES):], ratio) if include_scores else new_coef.ravel()

    # Seek the largest-real eigenmode. Track signs explicitly in the source and in every tally.
    n = nc*rank
    op = LinearOperator((n,n), matvec=apply, dtype=np.float64)
    start = np.repeat(left.mean(axis=1)[:,None,:], nc//3, axis=1).ravel()
    start.reshape(shape)[:,:,-1] = 1.
    try:
        w, v = eigs(op, k=1, which="LR", v0=start, tol=2e-10, maxiter=1000)
    except ArpackNoConvergence:
        return dict(**result, status="no_converged_dominant_mode", matvecs=applications)
    if abs(w[0].imag) > 1e-8 or abs(v[:,0].imag).max() > 1e-8:
        return dict(**result, status="complex_dominant_mode", real_k=float(w[0].real),
                    imaginary_k=float(w[0].imag), matvecs=applications)
    k = float(w[0].real)
    coef = v[:,0].real.copy().reshape(shape)
    norm = ((coef @ right)*q[:,None,:]).sum()
    if not np.isfinite(norm) or norm == 0 or not k > 0:
        return dict(**result, status="invalid_fission_normalization", k=k,
                    source_integral=float(norm), matvecs=applications)
    coef /= norm
    updated, scores, ratio = apply(coef, True)
    p = ratio*q[:,None,:]
    computed = (updated @ right)*q[:,None,:]
    deficit = computed - k*p
    residual = float(np.abs(deficit).sum()/np.abs(k*p).sum())
    if residual > 2e-8:
        raise ValueError(f"Unresolved source, relative L1 residual {residual:g}")
    rates = scores[2:5]
    if rates.sum() <= 0:
        return dict(**result, status="nonpositive_nu_fission", k=k, nu_fission_total=float(rates.sum()),
                    integrated_birth=float(computed.sum()), source_negative_mass=float(-np.minimum(p,0.).sum()),
                    eigen_source_relative_l1_defect=residual, matvecs=applications)
    shares = rates/rates.sum()
    return dict(**result, status="solved", k=k, inv_k_pcm=1e5/k,
                leakage=float(scores[0]+scores[1]), leak_bottom=float(scores[0]), leak_top=float(scores[1]),
                removal=float(scores[5]), independent_balance_defect=float(scores[5]+scores[:2].sum()-1),
                nu_fission_rate=rates.tolist(), nu_fission_total=float(rates.sum()),
                raw_nu_fission_minus_k=float(rates.sum()-k), zone_shares=shares.tolist(),
                integrated_birth=float(computed.sum()), eigen_source_relative_l1_defect=residual,
                largest_abs_source_bin_defect=float(np.abs(deficit).max()),
                source_negative_mass=float(-np.minimum(p,0.).sum()),
                negative_spatial_source_bins=int(np.count_nonzero(p.sum(axis=2)<0)),
                matvecs=applications, retained_fission_spectrum_ranks=[m[0].shape[1] for m in factors])


def reference_values():
    d = json.loads((ART/"d4a-map9-reassessment-20261121/comparison.json").read_text())
    b, s = d["balance"], d["shape"]
    return [np.array([1e5/b[key+"_k"], b[key+"_leakage_per_source"], *s[key+"_zone_fractions"]])
            for key in ("spot","ce")]


def compare(central, replicas):
    spot, ce = reference_values()
    vec = lambda r: np.array([r["inv_k_pcm"], r["leakage"], *r["zone_shares"]])
    center = vec(central)
    scale = np.array([-1,100,100,100,100])
    d3, ds = (center-ce)*scale, (spot-center)*scale
    np.testing.assert_allclose(d3+ds, (spot-ce)*scale, rtol=0, atol=1e-9)
    out = dict(order=["reactivity_pcm","leakage_pp","lower_share_pp","middle_share_pp","upper_share_pp"],
               three_d_minus_ce=d3.tolist(), spot_minus_three_d=ds.tolist(), spot_minus_ce=((spot-ce)*scale).tolist())
    solved = [r for r in replicas if r["status"]=="solved"]
    if len(solved) > 1:
        vs = np.stack([vec(r) for r in solved])
        sem = vs.std(axis=0,ddof=1)/np.sqrt(len(solved))
        half = sem*student_t.ppf(.975,len(solved)-1)
        out.update(independent_seeds=len(solved), reference_only_standard_error=(sem*abs(scale)).tolist(),
                   reference_only_95pct_half_width=(half*abs(scale)).tolist(),
                   pooled_minus_mean_separate_solves=((center-vs.mean(axis=0))*scale).tolist())
        for key in ("k", "nu_fission_total", "raw_nu_fission_minus_k", "independent_balance_defect"):
            estimates = np.array([r[key] for r in solved])
            out[key+"_seed_standard_error"] = float(estimates.std(ddof=1)/np.sqrt(len(estimates)))
    return out


def run(files, cases, physics, pooled_only=False):
    q, factors = spectra(physics)
    full_sites = [p.with_suffix(".sites").is_file() for p in files]
    if any(full_sites) and not all(full_sites):
        raise ValueError("Cannot mix binned all-collision data and single-reservoir data")
    out = {}
    for name in cases:
        mesh = grid(name)
        merged = counts = None
        pooled_faces = np.zeros((2,4), dtype=np.int64)
        replicas = []
        for path in files:
            raw,n,faces = accumulate(path, mesh, q)
            if not pooled_only and len(files)>1:
                replicas.append(dict(seed_file=path.name, **solve(raw,n,q,factors,faces)))
            merged = raw if merged is None else merged+raw
            counts = n if counts is None else counts+n
            pooled_faces += faces
        central = solve(merged,counts,q,factors,pooled_faces)
        row = {"pooled":central,"replicas":replicas,
               "fission_estimator":"all_collisions_binned_spectral_residual" if all(full_sites) else "one_signed_reservoir"}
        if central["status"]=="solved":
            row["comparison"] = compare(central,replicas)
        out[name]=row
        print(name, central["status"], central.get("k"), flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--physics",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--case",action="append",dest="cases",help="e.g. 12:ring:1, repeat for refinement")
    parser.add_argument("--pooled-only",action="store_true")
    parser.add_argument("files",nargs="+",type=Path)
    args=parser.parse_args()
    if len({f.resolve() for f in args.files}) != len(args.files):
        parser.error("Repeated history file")
    cases = args.cases or ["12:ring:1","24:ring:1","48:ring:1","48:orbit:1","48:orbit:2"]
    result = run(args.files,cases,args.physics,args.pooled_only)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
