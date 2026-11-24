"""Fixed-source G80 controls for the wall, directional internal exchange and axial closure."""

import json

import numpy as np
from scipy.sparse.linalg import LinearOperator, gmres

from aaa_full_radial_audit import _bands, lapack_check, regional_equation
from aaa_g80_axial_region_receiver import physical_faces
from aaa_g80_geometric_reference import OUT
from aaa_g80_original_wall_gate import OUT as PREVIOUS, shift
from aaa_g80_self_consistent_wall import boundary_solver
from aaa_helium_exchange_solver import OUTPUT as BASELINE, digest
from aaa_live_white_solver import qualified_kernel
from aaa_white_return_binding import read_group
from aaa_white_return_grid import load_group_grid


def relative(difference, reference):
    return float(np.max(abs(difference)) / np.max(abs(reference)))


def center(face):
    return (face[..., 1:] + face[..., :-1]) * .5


def diamond_sweep(rhs, mu, dz, sigma):
    """Vacuum streaming + total cross section, with arithmetic-average axial closure."""
    step = abs(mu)[:, None] / dz
    forward = mu > 0
    faces = np.zeros((32, 8, 49))
    loss = sigma[None, :] / 2
    for sign, layers in ((forward, range(48)), (~forward, range(47, -1, -1))):
        denom = step[sign] + loss
        carry = step[sign] - loss
        for z in layers:
            incoming, outgoing = (z, z+1) if mu[sign][0] > 0 else (z+1, z)
            faces[sign, :, outgoing] = (carry*faces[sign, :, incoming]+rhs[sign, :, z])/denom
    return faces


def internal_divergence(crossing):
    net = crossing[:, :7] - crossing[:, 7:]
    divergence = np.zeros((32, 8, 48))
    divergence[:, :-1] -= net  # the adjacent outer region receives positive outward current
    divergence[:, 1:] += net
    return divergence


def solve_original(f):
    with np.load(BASELINE / "exchange_fields.npz", allow_pickle=False) as saved:
        archived = saved["frozen_face"]
        old_scalar = saved["frozen_scalar"]
    placement = _bands(f["mu"])
    face = np.stack([lapack_check(*regional_equation(f, r), f["mu"], placement)[0].T
                     for r in range(8)], axis=2)
    cell = (face[:, 1:] + face[:, :-1])/2
    scalar = np.einsum("a,azr->zr", f["dn"][0], cell)
    errors = dict(face=relative(face-archived, archived), scalar=relative(scalar-old_scalar, old_scalar))
    if max(errors.values()) > 1e-11:
        raise ValueError(("Original model did not reproduce its archived solution", errors))
    return dict(face=face, scalar=scalar, cell=cell), errors


class Group80Control:
    def __init__(self, f, grid, vol, wall, crossing, axial):
        self.f = f
        self.grid = grid
        self.volume = vol
        self.wall = wall
        self.crossing = crossing
        self.axial = axial
        self.opposite = f["opposite"]-1
        self.white, self.condition, _ = boundary_solver("six_diffuse_faces", vol, wall, grid.measure, None)
        self.qext = np.einsum("al,lzr->arz", f["mn"], f["qext"][0])
        scatter = f["sgas"][f["mat"]]
        if np.any(scatter[..., 1:]) or not np.all(f["vol1d"] == 3.125):
            raise ValueError("The G80 scalar elimination requires zero higher self moments and uniform cells")
        self.self_term = f["mn"][:, 0, None, None] * scatter[None, :, :, 0].transpose(0, 2, 1)
        self.D = f["mn"][:, 0, None, None] * f["radial2d"][:, f["mat1d"]-1][None]
        self.native_measure = (grid.w.astype(float)[:,None,None] / 2 *
                               f["vol2d"].astype(float)[None,:,None] * f["vol1d"][None,None,:])
        self.dz = float(f["vol1d"][0])

    def shift(self, kernel, drive):
        return shift(kernel, drive, self.opposite)

    def state(self, phi, mode, with_external, detail=False):
        grid = self.grid
        q = self.self_term * phi
        if with_external:
            q = q + self.qext
        direct_wall = self.shift(self.wall[..., :8], q)
        white = np.broadcast_to(self.white(None, direct_wall), grid.measure.shape)
        drive = np.concatenate((q, white), axis=1)
        matched = mode.startswith("matched")
        dynamic = mode.endswith("updated")
        measure = grid.volume_measure if matched else self.native_measure
        need_crossing = detail or dynamic or matched
        if need_crossing:
            crossing = self.shift(self.crossing, drive)
            true_loss = internal_divergence(crossing)/measure
        frozen_loss = self.D*phi
        internal = true_loss if dynamic else frozen_loss
        if not matched or detail:
            outgoing = direct_wall+self.shift(self.wall[..., 8:], white)
            wall_loss = np.zeros_like(q)
            wall_loss[:, 0] = (outgoing-white*grid.measure).sum(axis=1)/measure[:, 0]

        if matched:
            # Hold the characteristic volume-minus-face-average closure fixed as an
            # operator of the current driving source. Eliminating that closure leaves
            # a DD vacuum correction driven ONLY by internal-current replacement.
            volume = self.shift(self.volume, drive)
            correction_face = diamond_sweep(true_loss-internal, grid.mu.astype(float), self.dz, grid.sigma)
            cell = volume+center(correction_face)
            if detail:
                characteristic, _ = physical_faces(grid, self.axial, drive, self.opposite)
                face = characteristic.transpose(0, 2, 1)+correction_face
        else:
            face = diamond_sweep(q-wall_loss-internal,grid.mu.astype(float),self.dz,grid.sigma)
            cell = center(face)
        scalar = np.einsum("a,arz->rz", self.f["dn"][0], cell)
        if not detail:
            return scalar

        streaming = grid.mu.astype(float)[:, None, None]*np.diff(face,axis=2)/self.dz
        assert np.isfinite(face).all() and np.isfinite(cell).all()
        resid = streaming + grid.sigma[None,:,None]*cell + wall_loss + internal - q
        qscale = float(np.max(abs(self.qext)))
        gross = (abs(streaming)+abs(grid.sigma[None,:,None]*cell)+abs(wall_loss)+abs(internal)+abs(q))
        white_balance = abs((outgoing-white*grid.measure).sum(axis=0))/(abs(outgoing)+abs(white*grid.measure)).sum(axis=0)
        internal_balance = abs((internal*measure).sum(axis=(0,1)))/np.sum(abs(internal*measure),axis=(0,1))
        frozen_sum = (internal*measure).sum(axis=(0,1))
        fraction = np.divide(abs(resid), gross, out=np.zeros_like(resid), where=gross>0.)
        checks = dict(
            scalar_defect_over_peak=relative(scalar-phi,scalar),
            equation_residual_over_external_peak=float(np.max(abs(resid))/qscale),
            max_equation_defect_over_local_gross=float(fraction.max()),
            max_face_layer_white_net_over_gross=float(white_balance.max()),
            max_internal_signed_loss_over_regional_absolute_sum=float(internal_balance.max()),
            bottom_top_signed_internal_loss_over_regional_absolute_sum=(
                frozen_sum/abs(internal*measure).sum(axis=(0,1)))[[0,-1]].tolist(),
            bottom_top_negative_outgoing=[
                int((face[grid.mu<0,:,0]<0).sum()), int((face[grid.mu>0,:,-1]<0).sum())],
            cell_minimum=float(cell.min()), directional_source_minimum=float(q.min()),
            bottom_top_min_outgoing=[float(face[grid.mu<0,:,0].min()), float(face[grid.mu>0,:,-1].min())],
            vacuum_incoming=float(max(abs(face[grid.mu>0,:,0]).max(), abs(face[grid.mu<0,:,-1]).max())))
        if (max(checks["scalar_defect_over_peak"], checks["equation_residual_over_external_peak"],
                checks["max_equation_defect_over_local_gross"], checks["max_face_layer_white_net_over_gross"],
                checks["vacuum_incoming"])>1e-9 or
                (dynamic and checks["max_internal_signed_loss_over_regional_absolute_sum"]>1e-11)):
            raise ValueError((mode, checks))
        return dict(face=face.transpose(0,2,1), scalar=scalar.T, cell=cell.transpose(0,2,1),
                    drive=drive, crossing=crossing), checks

    def solve(self, mode):
        shape=(8,48)
        rhs=self.state(np.zeros(shape),mode,True).ravel()
        def matvec(x):
            return x-self.state(x.reshape(shape),mode,False).ravel()
        operator=LinearOperator((rhs.size,rhs.size),matvec=matvec,dtype=float)
        history=[]
        x,status=gmres(operator,rhs,rtol=5e-14,atol=0.,restart=64,maxiter=30,
                       callback=history.append,callback_type="pr_norm")
        if status:
            raise ValueError(("Single-group Schur solve failed",mode,status))
        state,checks=self.state(x.reshape(shape),mode,True,detail=True)
        checks.update(gmres_inner_iterations=len(history),gmres_relative_residual=float(history[-1]))
        return state,checks


def main():
    group=read_group(80)
    f=group.field
    grid=load_group_grid(80)
    external,fingerprint=qualified_kernel(80,None,grid)
    internal_path=OUT/"internal_seed.npz"
    vol_path=PREVIOUS/"volume_seed.npz"
    admitted=json.loads((OUT/"internal_receiver_checks.json").read_text())
    if (admitted["internal_seed_sha256"]!=digest(internal_path) or
            admitted["volume_seed_sha256"]!=digest(vol_path) or admitted["wall_kernel_sha256"]!=fingerprint or
            admitted["group_field_sha256"]!=group.field_sha256):
        raise ValueError("G80 source, receiver or external wall identity mismatch")
    with external, np.load(internal_path,allow_pickle=False) as internal, np.load(vol_path,allow_pickle=False) as v:
        model=Group80Control(f,grid,v["kernel"],external["kernel"],internal["crossing"],internal["axial_region"])
    original,rollback=solve_original(f)
    states={"original_frozen":original}
    results={}
    for mode in ("geometric_frozen","geometric_updated","matched_frozen","matched_updated"):
        states[mode],results[mode]=model.solve(mode)
    with np.load(OUT/"reference_state.npz",allow_pickle=False) as reference:
        faces,_=physical_faces(grid,model.axial,reference["drive"],model.opposite)
        matched=states["matched_updated"]
        reference_check=dict(
            face=relative(matched["face"]-faces,faces),
            volume=relative(matched["cell"].transpose(0,2,1)-reference["volume"],reference["volume"]),
            drive=relative(matched["drive"]-reference["drive"],reference["drive"]),
            scalar=relative(matched["scalar"]-reference["scalar"],reference["scalar"]))
        if max(reference_check.values())>2e-11:
            raise ValueError(("Matched updated state differs from independent characteristics",reference_check))
    output=OUT/"arms_fields.npz"
    np.savez_compressed(output, **{name+"_"+key:value for name,state in states.items() for key,value in state.items()})
    report=dict(group=80, external_source="All preserved external P0-P2 source moments of captured group 80",
        self_scattering="The G80 P1/P2 self cross sections are exactly zero. Update its full physical self source from P0.",
        geometric_dd="Native DD in both arms. In the outermost physical region use net angular six-face current / native angular volume. Replace the frozen coefficient times updated P0/2 by seven physical interface current divergences / that same angular volume.",
        matched="Both arms use the same characteristic source-dependent cell/face closure delta=cell_ray(q)-avg(face_ray(q)) and track volumes. At fixed q, add the vacuum-DD response to Ltrue-Lmodel to the characteristic faces and its average to the characteristic cells. No component clipping.",
        original_rollback_over_peak=rollback, matched_updated_vs_independent_reference_over_peak=reference_check,
        native_to_track_angular_volume_max_relative=float(np.max(abs(model.native_measure/grid.volume_measure-1))),
        boundary_condition_number=model.condition,group_capture_sha256=group.field_sha256,
        internal_seed_sha256=digest(internal_path),volume_seed_sha256=digest(vol_path),wall_seed_sha256=fingerprint,
        original_fields_sha256=digest(BASELINE/"exchange_fields.npz"),reference_sha256=digest(OUT/"reference_state.npz"),
        fields_sha256=digest(output),controls=results)
    (OUT/"arms.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"original_rollback":rollback,"matched_trajectory":reference_check,"controls":results}))


if __name__=="__main__":
    main()
