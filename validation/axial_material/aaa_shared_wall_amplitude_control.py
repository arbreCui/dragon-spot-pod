"""Compare two rank-one AAA operators with the archived, immutable map025 group sources.

Each group is a single linear boundary-value problem. No call to either transport
runtime, power iteration, other-group update, new radial solve or flux clipping.
"""
import json

import numpy as np
from scipy.linalg import solve_banded

from aaa_shared_current_field import (NA, NG, NR, NZ, SETUP, SPOT, _open_xsm, digest,
    export, list_handles, read_array, read_native_field, recover, track_data)
from aaa_shared_current_moments import read_system
from aaa_shared_mg_compare_inputs import spot_tables


OUT = SPOT.parent / "wall_amplitude_control" / "control.json"
# Ratio of outward T/J pooled on layers 3..10, fine-pair strip extrapolation.
MULTIPLIER = 1.4618902781974712


def group_peak_error(measured, expected):
    axes = tuple(range(1, expected.ndim))
    return float(np.max(np.max(abs(measured - expected), axis=axes)
                        / np.max(abs(expected), axis=axes)))


def load():
    track, system = SETUP/"initial_axial_track.xsm", SPOT/"candidate_system.xsm"
    axial, macro = SPOT/"closed_axial.xsm", SPOT/"initial_axial_macrolib.xsm"
    saved = json.loads((SPOT/"convergence.json").read_text())
    audit = json.loads((SPOT.parent/"current_audit/moments.json").read_text())
    inputs = {p.name:digest(p) for p in (axial, macro, system, track)}
    if (inputs[axial.name] != saved["terminal_sha256"][axial.name]
        or inputs[macro.name] != saved["shared_axial_macro"]
        or inputs[system.name] != saved["assembled_system_sha256"]
        or inputs[track.name] != audit["inputs"][track.name] or saved["terminal_epoch"] != 25):
        raise ValueError("Control requires the verified shared-model map025")
    key, mu, w, pl, area, volume, mat, dz = track_data(track)
    with _open_xsm(track) as x:
        marker = read_array(x, x.root, "AXMAT-WHITE", 4, 1)
        perimeter = read_array(x, x.root, "AXMAT-W-P", 1, 4).item()
    np.testing.assert_array_equal(marker, [1, 1, 8, 3])
    basis, mass, sigma, _ = read_system(area, mat)
    # Flip each basis vector and its modal coordinate together to put flux in
    # a positive coordinate. This leaves every native physical field unchanged.
    basis *= np.sign(basis[:, :1])
    if np.min(basis) <= 0:
        raise ValueError("Expected single-signed rank-one axial basis")
    source_test = basis * (area/area.sum()) / mass[:, None]
    quadratic = basis * source_test
    raw, k = read_native_field(axial)
    field, faces = recover(raw, key, w, pl)
    lower = raw[:, -NR*NA:].reshape(NG, NR, NA)
    with _open_xsm(axial) as x:
        entries = list_handles(x, x.root, "SOUR", NG)
        if any((n,typ) != (1800,2) for _,n,typ in entries):
            raise ValueError("Unknown native external-source format")
        src = np.stack([np.frombuffer(x.read(pos,n), "<f4") for pos,n,_ in entries])
        np.testing.assert_array_equal(src[:,key[1:]], 0.)
        source = np.einsum("gr,grz->gz", source_test, src[:,key[0]])
    with _open_xsm(system) as x:
        groups = [x.directory(ptr) for ptr,_,_ in list_handles(x, x.root, "GROUP", NG)]
        radial = np.stack([read_array(x,g,"RADIAL-OP64",24,4) for g in groups])
        self_xs = np.stack([read_array(x,g,"DRAGON-S0XSC",(3,25),2)[0,1:] for g in groups])
    _, _, transfer, nu, chi = spot_tables(macro)
    np.testing.assert_array_equal(self_xs, np.diagonal(transfer,axis1=1,axis2=2).T)
    bulk = np.einsum("gr,grz->gz", quadratic, (radial - self_xs)[:,mat])
    # Independently reconstruct the physical external source from *other*
    # groups' unchanged scalar flux and all isotopic fission births at saved k.
    physical_source = np.zeros((NG,NR,NZ))
    for r in range(NR):
        for mix in np.unique(mat[r]):
            cells = mat[r] == mix
            scatter = transfer[mix].copy()
            np.fill_diagonal(scatter, 0.)
            flux = field[:,0,r][:,cells]
            physical_source[:,r][:,cells] = (scatter.T@flux +
                                              chi[mix]@(nu[mix].T@flux)/k)
    independent = np.einsum("gr,grz->gz", source_test, physical_source)
    source_error = group_peak_error(source, independent)
    if source_error > 2e-7 or source.min() <= 0:
        raise ValueError("Archived source disagrees with scatter-plus-fission reconstruction")
    return dict(mu=mu,w=w,pl=pl,area=area,volume=volume,material=mat,dz=dz,
                basis=basis,mass=mass,sigma=sigma,bulk=bulk,source=source,inputs=inputs,
                perimeter=perimeter, nu=nu.sum(axis=-1).T[:,mat],field=field,faces=faces,
                lower=lower, source_group_peak_error=source_error)


def wall_kernels(mu, w, multiplier):
    np.testing.assert_array_equal(mu,-mu[::-1])
    np.testing.assert_array_equal(w,w[::-1])
    sine = np.sqrt(1-mu**2)
    eye = np.eye(mu.size)
    odd = (eye-eye[::-1])/2
    original = np.diag(sine)-np.outer(sine,w*sine)/(w@sine)
    correction = (multiplier-1)*sine[:,None]*odd
    new = original + correction
    transform = eye + (multiplier-1)*odd
    np.testing.assert_allclose(original@transform,new,atol=5e-16)
    np.testing.assert_allclose((w*sine)@transform,w*sine,atol=1e-16)
    np.testing.assert_allclose(correction@(eye+eye[::-1]),0,atol=1e-16)
    np.testing.assert_allclose(w@new,0,atol=2e-16)
    np.testing.assert_allclose((w*mu)@new,multiplier*(w*mu)@original,atol=2e-16)
    return original, new, transform


class FaceEquations:
    """Pack the native vacuum/diamond equations by face, then by ordinate."""
    def __init__(self, mu):
        self.bw = 2*NA-1
        self.size = (NZ+1)*NA
        z,n,m = np.ogrid[:NZ,:NA,:NA]
        self.row = (z+(mu[n] > 0))*NA+n
        left = z*NA+m
        self.left = (self.bw+self.row-left, left)
        self.right = (self.bw+self.row-left-NA, left+NA)
        self.boundary = np.concatenate((np.where(mu>0)[0],NZ*NA+np.where(mu<0)[0]))
        self.stream = np.diag(mu)

    def solve(self, kernel, q, dz):
        lhs = np.zeros((2*self.bw+1, self.size), order="F")
        half = (dz/2)[:,None,None]*kernel
        lhs[self.left] = half-self.stream
        lhs[self.right] = half+self.stream
        lhs[self.bw,self.boundary] = 1.
        rhs = np.zeros(self.size)
        rhs[self.row[:,:,0]] = (dz*q/2)[:,None]
        return solve_banded((self.bw,self.bw), lhs, rhs, overwrite_ab=True,
                            overwrite_b=True,check_finite=False).reshape(NZ+1,NA)


def solve_positive_layers(equations, uniform, extra_wall, source, dz, multiplier):
    """Use one multiplier for *all* odd SN components per group/fine cell.

    For a signed pair e ± o, positivity requires gain <= e/abs(o). Re-solve
    for that limit, since changing a wall term also changes the cell field.
    Keep 1e-8 of the available excess above unity as a roundoff margin.
    No angular flux, directional source, or matrix entry is clipped.
    """
    gain = np.full(NZ,multiplier)
    for iteration in range(40):
        interaction = uniform + (gain-multiplier)[:,None,None]*extra_wall
        unchanged = gain == multiplier
        np.testing.assert_array_equal(interaction[unchanged],uniform[unchanged])
        faces = equations.solve(interaction,source,dz)
        cells = (faces[1:]+faces[:-1])/2
        even = (cells+cells[:,::-1])/2
        odd = (cells-cells[:,::-1])/2
        ratio = np.divide(even,abs(odd),out=np.full_like(even,np.inf),where=odd!=0).min(axis=1)
        if np.min(ratio)<1 or not np.isfinite(cells).all():
            raise ValueError("The solved cell angle distribution cannot support unit gain")
        target = np.full(NZ,multiplier)
        limited = ratio < multiplier
        target[limited] = 1+(ratio[limited]-1)*(1-1e-8)
        incident = even+gain[:,None]*odd
        if np.max(abs(gain-target))<2e-12 and np.min(incident)>=0:
            return faces, cells, incident, interaction, gain, iteration+1
        gain = target
    raise ValueError("The positive trace limit did not close on the solved layer field")


def solve_arm(d, wall, trace_transform, admissible=False):
    w, mu, dz = d["w"], d["mu"], d["dz"]
    equations = FaceEquations(mu)
    wall_weight = d["perimeter"]/(np.pi*d["area"].sum())*d["basis"][:,0]**2/d["mass"]
    p0, p1, p2 = (np.zeros((NG,NZ)) for _ in range(3))
    lower = np.empty((NG,NA))
    current = np.empty((NG,NZ+1))
    min_cell = min_trace = min_novac_face = np.inf
    neg_cell = neg_trace = neg_face = zero_trace = 0
    residual = balance = wall_defect = boundary_error = 0.
    trace_end_neg = np.zeros(NZ, dtype=int)
    trace_shape_min = 1.
    incident_p1, current_1d, incident_loss = np.zeros((3,NZ))
    sine = np.sqrt(1-mu**2)
    multiplier = trace_transform[0,0]-trace_transform[0,-1]
    original, _, _ = wall_kernels(mu,w,1.)
    increase = np.diag(sine)@((np.eye(NA)-np.eye(NA)[::-1])/2)
    gains = np.full((NG,NZ),multiplier)
    iterations = []
    face_mask = np.ones((NZ+1,NA),dtype=bool)
    face_mask[0,mu>0] = False
    face_mask[-1,mu<0] = False
    for g in range(NG):
        bulk = (d["sigma"][g,:,None,None]*np.eye(NA)
                + 0.5*d["bulk"][g,:,None,None]*w[None,:])
        source = d["source"][g]
        interaction = bulk + wall_weight[g]*wall
        if admissible:
            f,mid,inc,interaction,gains[g],nsolve = solve_positive_layers(
                equations,interaction,wall_weight[g]*increase,source,dz,multiplier)
            applied_wall = original + (gains[g]-1)[:,None,None]*increase
            iterations.append(nsolve)
        else:
            f = equations.solve(interaction,source,dz)
            mid = (f[1:]+f[:-1])/2
            inc = mid@trace_transform.T
            applied_wall = np.broadcast_to(wall,(NZ,NA,NA))
            iterations.append(1)
        boundary_error = max(boundary_error,float(abs(f[~face_mask]).max()/abs(f).max()))
        stream = mu*np.diff(f,axis=0)/dz[:,None]
        defect = stream + np.einsum("znm,zm->zn",interaction,mid) - source[:,None]/2
        residual = max(residual, float(abs(defect).max()/source.max()))
        phi, j, k2 = (mid@(w*legendre) for legendre in d["pl"].T)
        jface = f@(w*mu)
        # An independent particle balance omits the white operator altogether.
        number = (np.diff(jface)/dz + d["sigma"][g]*phi
                  + (w.sum()/2)*(d["bulk"][g]*phi-source))
        balance = max(balance,float(abs(number).max()/source.max()))
        wall_defect = max(wall_defect,float(np.max(abs(np.einsum("znm,zm->zn",applied_wall,mid)@w))/phi.max()))
        p0[g],p1[g],p2[g],lower[g],current[g] = phi,j,k2,f[0],jface
        incident = inc*d["basis"][g,0]
        actual_mid = mid*d["basis"][g,0]
        actual_faces = f[face_mask]*d["basis"][g,0]
        min_cell = min(min_cell, actual_mid.min())
        min_novac_face = min(min_novac_face, actual_faces.min())
        min_trace = min(min_trace, incident.min())
        trace_shape_min = min(trace_shape_min,np.min(incident)/np.max(actual_mid))
        neg_cell += int(np.count_nonzero(actual_mid<0))
        neg_face += int(np.count_nonzero(actual_faces<0))
        neg_trace += int(np.count_nonzero(incident<0))
        trace_end_neg += np.sum(incident<0,axis=1)
        zero_trace += int(np.count_nonzero(incident==0))
        incident_p1 += (d["perimeter"]/2)*(incident@(w*mu))
        incident_loss += d["perimeter"]/np.pi*(incident@(w*mu*sine))
        current_1d += (d["volume"]*d["basis"][g,:,None]).sum(axis=0)/dz*j
    if residual>1e-9 or balance>1e-9 or wall_defect>1e-12 or boundary_error>1e-12:
        raise ValueError(f"Local balance failed: {residual} {balance} {wall_defect}")
    phi = d["basis"][:,:,None]*p0[:,None,:]
    coarse = lambda x: x.reshape(12,4).mean(axis=1)
    out = np.sign(np.arange(12)-5.5)
    t, j, e = (out*coarse(x) for x in (incident_p1,current_1d,incident_loss))
    result = dict(integrated_flux=(phi.sum(axis=0)*d["volume"]).tolist(),
        integrated_nufission=((phi*d["nu"]).sum(axis=0)*d["volume"]).tolist(),
        fine_group_region_nonpositive_count=int(np.count_nonzero(phi<=0)),
        min_region_p0=float(phi.min()), max_directional_residual_over_group_peak_source=residual,
        max_particle_balance_over_group_peak_source=balance,
        max_abs_angular_white_number_residual_over_group_peak_modal_p0=wall_defect,
        angular_signs=dict(outer_sodium_cell_min=min_cell, outer_sodium_cell_negative_count=neg_cell,
                          nonvacuum_face_min=min_novac_face, nonvacuum_face_negative_count=neg_face,
                          wall_incident_cell_min=min_trace, wall_incident_cell_negative_count=neg_trace,
                          wall_incident_cell_zero_count=zero_trace,
                          worst_wall_cell_min_over_group_peak_angular_flux=trace_shape_min,
                          wall_incident_negative_count_by_fine_cell=trace_end_neg.tolist()),
        max_vacuum_inflow_over_group_peak=boundary_error,
        first_mirror_plane_T_over_J=t[[0,1,10,11]].sum()/j[[0,1,10,11]].sum(),
        first_mirror_plane_E_over_T=e[[0,1,10,11]].sum()/t[[0,1,10,11]].sum(),
        outward_incident_T_over_J_by_layer=(t/j).tolist(), outward_E_over_T_by_layer=(e/t).tolist(),
        outward_incident_T_over_J_pooled_layers_3_to_10=t[2:10].sum()/j[2:10].sum(),
        outward_E_over_T_pooled_layers_3_to_10=e[2:10].sum()/t[2:10].sum())
    active = np.argwhere(gains<multiplier-2e-12)
    result["gain"] = dict(maximum=multiplier, minimum=float(gains.min()),
        limited_group_layer_count=len(active),
        limited_groups=len(np.unique(active[:,0])),
        limiter_operates_only_on_odd_wall=True,
        uniform_matrix_bitwise_preserved_outside_active_layers=True if admissible else None,
        max_solves_one_group=max(iterations), total_direct_solves=sum(iterations),
        limited_layers_1based=[dict(group=int(g+1),fine_layer=int(z+1),gain=gains[g,z])
                               for g,z in active])
    if admissible and (neg_trace or neg_cell or neg_face or np.any(phi<=0)):
        raise ValueError("Positive-trace control produced a negative physical value")
    return result,(p0,p1,p2,lower,current)


def main():
    d = load()
    calibration = OUT.with_name("trace.json")
    frozen = json.loads(calibration.read_text())["point"]["multiplier"]
    if frozen != MULTIPLIER:
        raise ValueError("Independent strip measurement differs from the frozen control")
    d["inputs"][calibration.name] = digest(calibration)
    baseline, modified, transform = wall_kernels(d["mu"],d["w"],MULTIPLIER)
    result, fields = solve_arm(d,baseline,np.eye(NA))
    b = d["basis"][:,0,None]
    native_errors = {f"cell_P{i}":group_peak_error(fields[i]*b,d["field"][:,i,0])
                     for i in range(3)}
    native_errors["lower_SN32"] = group_peak_error(fields[3]*b,d["lower"][:,0])
    native_errors["face_J"] = group_peak_error(fields[4]*b,d["faces"][:,1,0])
    # Check physically integrated regional outputs against the original CSV.
    flux,rate = export(SPOT/"observables.regions.csv","axial_cell",1,NZ,
                       ["integrated_flux","integrated_nufission"])
    for key,observed in (("integrated_flux",flux),("integrated_nufission",rate)):
        got = np.array(result[key])
        np.testing.assert_allclose(got,observed,rtol=2e-6,atol=1e-20)
    # P2 may be thousands of times smaller than P0 in optically thick groups.
    # Also check every saved moment against the common scalar-flux scale.
    reference_scale = np.abs(d["field"][:,0,0]).max(axis=1)
    moment_absolute = [float(np.max(np.abs(fields[i]*b-d["field"][:,i,0]).max(axis=1)
                                     /reference_scale)) for i in range(3)]
    if max(moment_absolute)>2e-7 or max(native_errors.values())>1e-4:
        raise ValueError(f"Unmodified operator failed native replay: {native_errors}")
    control,_ = solve_arm(d,modified,transform)
    admissible,_ = solve_arm(d,modified,transform,admissible=True)
    _,restored,ret = wall_kernels(d["mu"],d["w"],1.)
    np.testing.assert_array_equal(restored,baseline)
    reverted,reverted_fields = solve_arm(d,restored,ret)
    for a,b in zip(fields,reverted_fields,strict=True):
        np.testing.assert_array_equal(a,b)
    if result != reverted:
        raise ValueError("Switching the operator back changed an output")
    result_json = dict(model="AAA common P0 map025; independent group fixed-source solves",
        groups=NG, axial_fine_cells=NZ, sn=NA, input_sha256=d["inputs"],
        source="Same stored SOUR in both arms; scatter from other groups and fission frozen; self-scatter and both sides of the white return implicit.",
        method="SN32 vacuum diamond balance using archived POD-BASIS and RADIAL-OP64. Odd (mu,-mu) pairs alone scaled before original loss and diffuse return; no clipping.",
        multiplier=MULTIPLIER,
        max_projected_saved_source_vs_independent_scatter_fission_group_peak_relative=d["source_group_peak_error"],
        unmodified_vs_saved_moment_errors_over_group_peak_P0=moment_absolute,
        unmodified_vs_saved_max_group_peak_relative=native_errors, rollback_bitwise_equal_all_groups=True,
        positive_control="Each group and fine cell has a common gain for all odd SN32 pairs. The maximal admissible gain is min(measured multiplier, min even/abs(odd)); a 1e-8 relative margin on its excess above one applies only to active constraints. The solved trace and coefficient are iterated to agreement within 2e-12.",
        arms=dict(baseline=result,control=control,admissible=admissible))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result_json,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
