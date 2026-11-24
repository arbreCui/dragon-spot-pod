"""Single-group AAA comparison of recorded diagonal leakage and native radial MOC exchange."""
import csv
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.linalg.lapack import dgbtrf, dgbtrs

from aaa_full_radial_audit import _bands, regional_equation
from aaa_white_return_binding import ARCHIVE, NG, NA, NZ, read_group
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


ART = ARCHIVE.parents[1]
PROJECT = ART.parent.parent
OUTPUT = ART / "aaa-helium-exchange-20261118"
FROZEN = ART / "aaa-original-wall-full-radial-20261118" / "fields.npz"
INPUTS = ART / "axial-material-AAA-white-trace-refined-native-odd-response-20261005" / "inputs"
GROUP = 80
NR = 8


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def vector(obj, entry, dtype):
    return np.frombuffer(obj.read(*entry[:2]), dtype=dtype).copy()


def verify_inputs(f):
    """Verify every primitive TRACK word and selected-group SYSTEM record against this capture."""
    path = ARCHIVE / "candidate_radial.xsm"
    rays = path.resolve().parent / "initial_radial_track.bin"
    assert digest(rays) == digest(INPUTS / "rays.bin")
    reference, sources, leak, sigma_used = [], [], [], []
    with _open_xsm(path) as archive, _open_xsm(INPUTS/"track.xsm") as track, _open_xsm(INPUTS/"system.xsm") as system:
        def plane(name, plane_id):
            return archive.directory(list_handles(archive, archive.root, name, 3)[plane_id][0])
        def group(obj, directory):
            return obj.directory(list_handles(obj, directory, "GROUP", NG)[GROUP-1][0])
        def match(obj, native, original):
            keys = {k for k, v in original.items() if v[2] in (1,2,3,4)}
            assert keys == {k for k, v in native.items() if v[2] in (1,2,3,4)}
            for k in keys:
                assert original[k][1:] == native[k][1:]
                assert archive.read(*original[k][:2]) == obj.read(*native[k][:2]), k
            return len(keys)

        for i in range(3):
            tr, sy, fl = (plane(n, i) for n in ("TRACK", "SYSTEM", "FLUX"))
            assert archive.read(*sy["STATE-VECTOR"][:2]) == system.read(*system.root["STATE-VECTOR"][:2])
            groups = group(archive, sy)
            track_keys = match(track, track.root, tr)
            group_keys = match(system, group(system,system.root), groups)
            authority = archive.directory(fl["SPOT-R64"][0])
            for key, dest in (("FLUX", reference), ("SOUR", sources)):
                entry = list_handles(archive, authority, key, NG)[GROUP-1]
                value = vector(archive, entry, "<f8")
                assert value.shape == (14,)
                dest.append(value)
            leak.append(vector(archive, fl["LEAK1D64"], "<f8")[GROUP-1])
            tot = vector(archive, groups["DRAGON-TXSC"], "<f4")[1:]
            self_phys = vector(archive, groups["SPOT-S0-PHYS"], "<f4")[1:]
            sigma_used.append(vector(archive, groups["DRAGON-S0XSC"], "<f4")[1:])
            mix = f["mat"][16*i]
            np.testing.assert_array_equal(tot, f["total"][mix])
            np.testing.assert_array_equal(self_phys, f["sgas"][mix,0])
            np.testing.assert_array_equal(sigma_used[-1], self_phys)
            np.testing.assert_array_equal(vector(archive,tr["ALBEDO"],"<f4"), np.ones(6))
            np.testing.assert_array_equal(vector(archive,tr["BC-REFL+TRAN"],"<i4"), np.arange(1,7))
            assert vector(archive,sy["SPOT-L1-RAW"],"<i4").item()==1
    return (np.array(reference), np.array(sources), np.array(leak),
            dict(track_records_each_plane=track_keys, system_group_records_each_plane=group_keys, planes=3,
                 archived_raw_system=True, self_scatter_matches_physical=True,
                 input_sha256={str(p.relative_to(PROJECT)): digest(p) for p in
                               (path, INPUTS/"track.xsm", INPUTS/"system.xsm", INPUTS/"rays.bin")}))


def compile_probe(tmp):
    src = PROJECT/"validation/iterative/probe_native_radial_response.f90"
    adapter = PROJECT/"src/MCGFFIR64_RANK_ADAPTER.f90"
    libs = [PROJECT/sub/"lib/Darwin_arm64"/("lib"+lib+".a")
            for sub,lib in (("", "Dragon"), ("Trivac","Trivac"), ("Utilib","Utilib"), ("Ganlib","Ganlib"))]
    exe = tmp/"group_probe"
    fc = os.environ["FC"]
    flags = ["-O2", "-ffp-contract=off", "-fcheck=all"]
    subprocess.run([fc,*flags,"-I"+str(libs[-1].parent/"modules"),src,adapter,*libs,
                    "-framework","Accelerate","-o",exe], check=True, cwd=tmp, timeout=30, capture_output=True)
    return exe, dict(compiler=fc, flags=flags, files_sha256={str(p.relative_to(PROJECT)):digest(p)
                                                              for p in (src,adapter,*libs)})


def sweep(exe, tag, ports):
    """Fresh raw native MOC sweeps. Inputs and outputs are in physical region/surface order."""
    inputs, output, meta = [exe.parent/(tag+ext) for ext in (".txt",".csv","_metadata.csv")]
    if ports.shape[1]!=14 or not np.isfinite(ports).all():
        raise ValueError("Expected 14 source/face amplitudes for each independent native sweep")
    with inputs.open("w") as stream:
        stream.write(f"{len(ports)}\n")
        for row in ports:
            stream.write(f"{GROUP} "+" ".join(format(x,".17e") for x in row)+"\n")
    subprocess.run([exe, inputs, output, meta], cwd=INPUTS,check=True,capture_output=True,timeout=30)
    with output.open() as stream:
        rows = list(csv.DictReader(stream))
    with meta.open() as stream:
        metadata = list(csv.DictReader(stream))
    values = np.array([float(r["response"]) for r in rows]).reshape(-1,14)
    np.testing.assert_array_equal([int(r["slot"]) for r in rows],np.tile(np.arange(1,15),len(ports)))
    np.testing.assert_array_equal([int(r["probe"]) for r in rows],np.repeat(np.arange(1,len(ports)+1),14))
    np.testing.assert_array_equal([float(r["source"]) for r in rows],ports.ravel())
    assert all(int(r["group"])==GROUP for r in rows+metadata)
    assert len(rows)==len(metadata)==ports.size
    weights = np.array([float(r["weight"]) for r in metadata[:14]])
    totals = np.array([float(r["total"]) for r in metadata[:8]])
    return values, weights, totals


def relative(diff, reference):
    return float(abs(diff).max()/abs(reference).max())


def native_response(exe, f):
    ports = np.vstack((np.eye(14), np.linspace(.2,1.2,14), np.linspace(-1.75,.5,14), np.arange(14)%3))
    output, weights, totals = sweep(exe,"ports",ports)
    t = output[:14].T
    np.testing.assert_array_equal(totals,f["total"][f["mat"][0]])
    np.testing.assert_array_equal(weights[:8], f["vol2d"])
    holdout = relative(ports[14:] @ t.T-output[14:], output[14:])
    assert holdout < 1e-12
    j = np.linalg.solve(np.eye(6)-t[8:,8:], t[8:,:8])
    r = t[:8,:8]+t[:8,8:]@j
    h = np.linalg.solve(r, np.eye(8))
    c = h - np.diag(totals)
    summary = dict(open_holdout_relative=holdout, response_condition=float(np.linalg.cond(r)),
                   boundary_matrix_condition=float(np.linalg.cond(np.eye(6)-t[8:,8:])),
                   volume_weighted_exchange_row=(weights[:8]@c).tolist())
    return h,c,j,weights,summary


def unit_source_maps(f):
    """Factor the eight archived uncoupled columns. Retain all angles and vacuum end rows."""
    placement = _bands(f["mu"])
    kl,ku,il,ir,vacuum = placement
    mu = f["mu"]
    h = f["vol1d"].astype(float)
    faces = []
    maps = []
    for r in range(NR):
        left,right,q = regional_equation(f,r)
        ab = np.zeros((2*kl+ku+1,NA*(NZ+1)),order="F")
        ab[il], ab[ir], ab[kl+ku,vacuum] = left, right, 1.
        lu,piv,info = dgbtrf(ab,kl,ku,overwrite_ab=1)
        assert info==0
        rhs = np.zeros((NZ+1,NA,NZ+1))
        cells = np.arange(NZ)[:,None]
        dirs = np.arange(NA)[None,:]
        face = cells + (mu[None,:]>0)
        rhs[face,dirs,0] = q
        rhs[face,dirs,cells+1] = h[:,None]*f["mn"][:,0]
        x,info = dgbtrs(lu,kl,ku,rhs.reshape(-1,NZ+1),piv)
        assert info==0 and np.isfinite(x).all()
        columns = x.reshape(NZ+1,NA,NZ+1).transpose(1,0,2)
        faces.append(columns[:,:,0])
        maps.append(columns[:,:,1:])
    return np.stack(faces,axis=2), np.stack(maps,axis=0)


def solve_exchange(f, frozen, maps, c):
    """Exact elimination onto 384 scalars of the single-group angular diamond equations."""
    dn = f["dn"][0]
    def scalar(x):
        return np.einsum("a,azr->zr",dn,(x[:,1:]+x[:,:-1])*.5)
    base = scalar(frozen)
    d = f["radial2d"][:, f["mat1d"]-1].T
    delta = np.broadcast_to(c,(NZ,NR,NR)).copy()
    idx = np.arange(NR)
    delta[:,idx,idx] -= d
    response = np.einsum("a,razk->rzk",dn,.5*(maps[:,:,1:]+maps[:,:,:-1]))
    schur = np.einsum("rzs,srk->zrsk",response,delta).reshape(NZ*NR,NZ*NR)+np.eye(NZ*NR)
    phi = np.linalg.solve(schur,base.ravel()).reshape(NZ,NR)
    extra = np.einsum("zrs,zs->zr",delta,phi)
    new = frozen-np.einsum("razk,kr->azr",maps,extra)
    check = relative(scalar(new)-phi,phi)
    errors=[]
    for r in range(NR):
        left,right,rhs = regional_equation(f,r)
        x = new[:,:,r].T
        correction=f["vol1d"][:,None]*extra[:,r,None]*f["mn"][None,:,0]
        lhs=(np.einsum("zab,zb->za",left,x[:-1])+np.einsum("zab,zb->za",right,x[1:])+correction)
        errors.append(relative(lhs-rhs,rhs))
    assert max(check,*errors) < 2e-10
    vacuum = max(abs(new[f["mu"]>0,0]).max(), abs(new[f["mu"]<0,-1]).max()) / abs(new).max()
    assert vacuum < 1e-13
    return new,phi,dict(scalar_reconstruction_relative=check, angular_residual_over_source_peak=max(errors),
                        vacuum_residual_over_peak=float(vacuum), schur_condition=float(np.linalg.cond(schur)), minimum_cell_scalar=float(phi.min()),
                        negative_cell_scalars=int((phi<0).sum()),minimum_face_angle=float(new.min()),
                        negative_outgoing_angles=[int((new[f["mu"]<0,0]<0).sum()),
                                                  int((new[f["mu"]>0,-1]<0).sum())])


def main():
    group=read_group(GROUP)
    f=group.field
    anchor,source,leak,inputs = verify_inputs(f)
    with TemporaryDirectory(prefix="aaa-helium-") as tmp:
        exe,compiler = compile_probe(Path(tmp))
        h,c,j,w,native = native_response(exe,f)
        with np.load(FROZEN,allow_pickle=False) as prior:
            assert prior["group"][GROUP-1]==GROUP
            frozen=prior["full_face"][GROUP-1]
            old_scalar=prior["full_scalar"][GROUP-1]
        independent,maps=unit_source_maps(f)
        rollback=relative(independent-frozen,frozen)
        assert rollback < 1e-11
        updated,phi,checks=solve_exchange(f,independent,maps,c)
        diagonal = (f["radial2d"][:, f["mat1d"]-1].T[:,:,None] * np.eye(NR))
        reverted, reverted_scalar, _ = solve_exchange(f, independent, maps, diagonal)
        checks["switch_back_relative_to_saved"] = dict(
            face=relative(reverted-frozen,frozen), scalar=relative(reverted_scalar-old_scalar,old_scalar))
        assert max(checks["switch_back_relative_to_saved"].values()) < 1e-11
        checks["outgoing_negative_over_signed"] = {}
        for name, face in (("frozen", frozen), ("updated", updated)):
            fractions = []
            for outgoing, z in ((f["mu"] < 0, 0), (f["mu"] > 0, -1)):
                trace = face[outgoing, z]
                angular_area = f["w"][outgoing,None].astype(float) * w[None,:8]
                fractions.append(float((np.minimum(trace,0)*angular_area).sum()/(trace*angular_area).sum()))
            checks["outgoing_negative_over_signed"][name] = fractions
        q=phi@h.T
        incoming=q@j.T
        actual,_,_=sweep(exe,"solved",np.column_stack((q,incoming)))
        closed = dict(flux_relative=relative(actual[:,:8]-phi,phi),
                      white_boundary_relative=relative(actual[:,8:]-incoming,incoming))
        assert max(closed.values()) < 1e-10
        reference_phi = anchor[:,:8]
        frozen_anchor=f["radial2d"].T*reference_phi
        exchange_anchor=reference_phi@c.T
        scalar_source = source[:,:8]+(f["sgas"][f["mat"][0],0][None,:]-leak[:,None])*reference_phi
        diag_identity = scalar_source-(f["total"][f["mat"][0]]*reference_phi+frozen_anchor)
        response_anchor = scalar_source-reference_phi@h.T
        full_check = dict(frozen_anchor_equation_relative=relative(diag_identity,scalar_source),
                          observed_source_vs_native_Hphi_relative=relative(response_anchor,scalar_source),
                          Cphi_minus_frozen_Dphi_over_radial_term_peak=relative(exchange_anchor-frozen_anchor,frozen_anchor),
                          helium_anchor_relative_by_plane=(
                              (exchange_anchor[:,[2,7]] - frozen_anchor[:,[2,7]]) /
                              frozen_anchor[:,[2,7]]).tolist(),
                          native_exchange_minus_frozen_by_plane=(exchange_anchor-frozen_anchor).tolist(),
                          reconstructed_MOC_source_max=float(q.max()), reconstructed_MOC_source_min=float(q.min()),
                          white_net_radial_exchange_over_volume_source_peak=float(
                              abs((phi@c.T)@w[:8]).max() / (abs(q)@w[:8]).max()))
    OUTPUT.mkdir(exist_ok=True)
    np.savez_compressed(OUTPUT/"exchange_fields.npz", group=GROUP, frozen_face=frozen, updated_face=updated,
                        frozen_scalar=old_scalar, updated_scalar=phi, radial_H=h, radial_C=c,
                        white_outgoing_from_source=j, reference_phi=reference_phi, reference_source=source[:,:8],
                        axial_leakage=leak, updated_MOC_source=q, updated_MOC_boundary=incoming)
    report=dict(group=GROUP, capture_sha256=group.field_sha256, frozen_fields_sha256=digest(FROZEN),
                exchange_fields_sha256=digest(OUTPUT/"exchange_fields.npz"), inputs=inputs, compiler=compiler,
                raw_response=native, archived_anchor=full_check, updated_native_holdout=closed,
                independent_frozen_rollback_over_global_peak=rollback, updated_angular_solve=checks,
                self_scattering="Original axial P0-P2 updated within group; no self scatter in radial collision sweeps",
                closure="In the eight-coordinate axial equations only, replace frozen diag(d) phi with C phi. "
                        "C=R^-1-diag(total), using the archived two-dimensional MOC collision and unit white return. "
                        "Other energies, axial external qext, and original axial angular white trace are frozen.")
    (OUTPUT/"exchange_solver.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
