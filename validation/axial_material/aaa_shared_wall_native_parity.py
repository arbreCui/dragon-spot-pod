"""Exercise the production AAA group object on the saved map025 RHS, without an eigen solve."""
import ctypes
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from aaa_live_white_native import CALLER
from aaa_shared_current_field import (
    NA, NG, NR, NZ, SETUP, SPOT, _open_xsm, digest, list_handles, read_array, track_data,
)
from aaa_shared_mg_spot import ROOT
from aaa_shared_momentum_report import write_atomically
from aaa_shared_wall_amplitude_control import FaceEquations, load, solve_positive_layers, wall_kernels
from aaa_shared_wall_native_build import FLAGS, LIBRARIES, OLD_KERNEL, verify_runtime
from aaa_shared_wall_source_arm import read_gains


OUT = SPOT.parent / "wall_native"
RUNTIME = OUT / "runtime"
AMPLITUDE = SPOT.parent / "wall_amplitude_control/control.json"
DIRECTION = SPOT.parent / "wall_direction_source/direction.json"
BANDS = DIRECTION.with_name("direction_bands.json")

# The wrapper only transports arguments to the group's unmodified Fortran ABI and
# reads the actual returned arrays. It supplies no source update or wall algorithm.
OBSERVE = """
subroutine aaa_observe() bind(c)
  use aaa_wall_reconstruction, only: aaa_wall_capture
  aaa_wall_capture = .true.
end subroutine
subroutine aaa_read_group(face,cell,gain,counts) bind(c)
  use iso_c_binding
  use aaa_wall_reconstruction, only: aaa_wall_face,aaa_wall_cell,aaa_wall_gain
  use spot1p64_cache_mod, only: spot1p64_rank1_stats
  real(c_double), intent(out) :: face(32,49),cell(32,48),gain(48)
  integer(c_int64_t),intent(out) :: counts(6)
  face=aaa_wall_face
  cell=aaa_wall_cell
  gain=aaa_wall_gain
  call spot1p64_rank1_stats(counts(1),counts(2),counts(3),counts(4),counts(5),counts(6))
end subroutine
"""


def library(folder):
    obj = RUNTIME / "objects"
    objects = [obj / (n + ".o") for n in ("SPOT1P64", "aaa_wall_reconstruction", "axmat_white_trace_model")]
    verify_runtime(RUNTIME)
    linkmap = (RUNTIME / "Dragon.linkmap").read_text()
    native_object = re.search(r"^\[\s*(\d+)\] [^\n]*/objects/SPOT1P64\.o$", linkmap, re.MULTILINE)
    if not native_object or not re.search(
            rf"^0x\w+\s+0x\w+\s+\[\s*{native_object[1]}\] _spot1p64_$", linkmap, re.MULTILINE):
        raise ValueError("The deployed group symbol does not come from the verified parity object")
    compiler = str(ROOT.parent / "_tools/envs/fortran-build/bin/gfortran")
    sources = folder / "call_group.f90"
    sources.write_text(CALLER + OBSERVE)
    output = folder / "map025_group.dylib"
    link = [*map(str, LIBRARIES), "-framework", "Accelerate"]
    subprocess.run([compiler, *FLAGS, "-dynamiclib", "-I", str(obj), str(sources), *map(str, objects),
                    *link, "-o", str(output)], check=True, cwd=folder)
    lib = ctypes.CDLL(str(output))
    legacy_src = folder / "legacy_caller.f90"
    legacy_src.write_text(CALLER)
    legacy_lib = folder / "legacy_group.dylib"
    subprocess.run([compiler, *FLAGS, "-dynamiclib", "-I", str(obj), str(OLD_KERNEL), str(legacy_src),
                    str(objects[-1]), *link, "-o", str(legacy_lib)], check=True, cwd=folder)
    legacy = ctypes.CDLL(str(legacy_lib))
    for name, scalar, pointers in (("aaa_start", [ctypes.c_double], 0),
                                   ("aaa_run_group", [ctypes.c_int], 17),
                                   ("aaa_read_group", [], 4), ("aaa_finish", [], 0), ("aaa_observe", [], 0)):
        f = getattr(lib, name)
        f.argtypes = scalar + [ctypes.c_void_p] * pointers
        f.restype = None
        if name in ("aaa_start", "aaa_run_group", "aaa_finish"):
            func = getattr(legacy, name)
            func.argtypes, func.restype = f.argtypes, None
    lib.aaa_observe()
    return lib, legacy, {p.name: digest(p) for p in objects}, digest(sources)


class Inputs:
    """Read native signed POD basis and unprojected regional SOUR with original array layout."""
    def __init__(self):
        track = SETUP / "initial_axial_track.xsm"
        key, _, _, _, _, _, _, _ = track_data(track)
        with _open_xsm(track) as x:
            def get(name, shape, kind=2):
                return read_array(x, x.root, name, shape, kind)
            self.mat1d = get("MAT1D", NZ, 1)
            self.dz = get("VOL1D", NZ)
            self.mat = get("MATCOD", (NR, NZ), 1)
            self.area = get("AREA2D", NR)
            self.ncode = get("NCODE", 2, 1)
            self.zcode = get("ZCODE", 2)
            self.mu, self.w, self.pl = get("U", NA), get("W", NA), get("PL", (NA, 3))
        with _open_xsm(SPOT / "candidate_system.xsm") as x:
            groups = [x.directory(p) for p, _, _ in list_handles(x, x.root, "GROUP", NG)]
            def table(name, shape, kind=2):
                return np.stack([read_array(x, g, name, shape, kind) for g in groups])
            self.basis = table("POD-BASIS", NR)
            self.total = table("DRAGON-TXSC", 25)
            self.sgas = table("DRAGON-S0XSC", (3, 25))
            self.radial = table("RADIAL-OP64", (3, NR), 4)
        with _open_xsm(SPOT / "closed_axial.xsm") as x:
            self.q = np.stack([np.frombuffer(x.read(p, n), "<f4")[key].transpose(1, 2, 0)
                               for p, n, _ in list_handles(x, x.root, "SOUR", NG)]).astype("<f8")

    def solve(self, lib, g, switch, q=None, capture=True):
        os.environ["SPOT_AAA_WALL_TRACE"] = switch
        in_arrays = [self.mat1d, self.dz, self.mat, self.total[g], self.sgas[g], self.basis[g],
                     self.area, self.radial[g], self.ncode, self.zcode, self.q[g] if q is None else q,
                     self.mu, self.w, self.pl]
        outputs = [np.empty(shape) for shape in ((NR, NZ, 3), (NR, NZ+1), (NR, NA))]
        in_arrays = [np.ascontiguousarray(a) for a in in_arrays]
        lib.aaa_run_group(g + 1, *[a.ctypes.data for a in in_arrays + outputs])
        result = dict(flux=outputs[0].transpose(2, 0, 1), current=outputs[1], lower=outputs[2])
        if not capture:
            return result
        face, cell, gain = [np.empty(shape) for shape in ((NZ+1, NA), (NZ, NA), (NZ,))]
        stats = np.empty(6, dtype="i8")
        lib.aaa_read_group(*[a.ctypes.data for a in (face, cell, gain, stats)])
        return dict(**result, face=face*np.sign(self.basis[g, 0]), cell=cell*np.sign(self.basis[g, 0]),
                    gain=gain, stats=stats)


def put_max(ledger, name, value, group, bound):
    value = float(value)
    if not np.isfinite(value) or abs(value) > bound:
        raise ValueError(f"{name} exceeds {bound} in group {group+1}: {value}")
    if name not in ledger or value > ledger[name]["value"]:
        ledger[name] = {"value": value, "group": group+1, "bound": bound}


def compare(d, g, actual, reference_gain, scale, source, equations, ledger, min_values):
    mu, w, dz = d["mu"], d["w"], d["dz"]
    sine = np.sqrt(1 - mu**2)
    original, _, _ = wall_kernels(mu, w, 1.)
    odd = (np.eye(NA) - np.eye(NA)[::-1]) / 2
    weight = d["perimeter"] / (np.pi*d["area"].sum()) * d["basis"][g, 0]**2 / d["mass"][g]
    bulk = d["sigma"][g, :, None, None] * np.eye(NA) + .5*d["bulk"][g, :, None, None]*w
    wall = scale * weight * (original + (reference_gain-1)[:, None, None] * sine[:, None] * odd)
    ref = equations.solve(bulk + wall, source, dz)
    ref_cell = (ref[:-1]+ref[1:])/2
    peak, q_peak = abs(ref_cell).max(), abs(source).max()
    face, cell, gain = (actual[k] for k in ("face", "cell", "gain"))
    def check(name, value, bound=2.e-10):
        put_max(ledger, name, value, g, bound)
    check("face_vs_independent_over_group_peak", abs(face-ref).max()/peak)
    check("cell_vs_independent_over_group_peak", abs(cell-ref_cell).max()/peak)
    check("gain_vs_independent", abs(gain-reference_gain).max(), 1e-9)
    check("cell_equals_adjacent_face_mean", abs(cell-(face[:-1]+face[1:])/2).max()/peak)
    std = cell @ (w[:, None] * d["pl"])
    check("native_output_moments", abs(actual["flux"] - std.T[:, None, :]*d["basis"][g, :, None]).max()/peak)
    check("native_output_face_current", abs(actual["current"] - d["basis"][g, :, None]*(face@(w*mu))).max()/peak)
    check("native_output_lower_trace", abs(actual["lower"] - d["basis"][g, :, None]*face[0]).max()/peak)
    incidence = cell + (gain-1)[:, None] * ((cell-cell[:, ::-1])/2)
    loss = scale * weight * sine * incidence
    returned = (loss @ w)[:, None] * sine / (sine@w)
    wall_effect = loss - returned
    ref_effect = np.einsum("znm,zm->zn", wall, ref_cell)
    # The actual wall action is also fixed by the other terms of the native
    # directional equation. This control does not use its internal wall matrix.
    stream = mu*np.diff(face, axis=0)/dz[:, None]
    balance_without_wall = source[:, None]/2 - stream - np.einsum("znm,zm->zn", bulk, cell)
    check("applied_wall_vs_reference_over_group_source",
          abs(balance_without_wall-ref_effect).max()/q_peak)
    check("angular_equation_over_group_source",abs(balance_without_wall-wall_effect).max()/q_peak)
    check("layer_wall_number_defect_over_group_source", abs(wall_effect@w).max()/q_peak)
    check("layer_wall_number_defect_over_own_incident_rate", (abs(wall_effect@w)/(loss@w)).max())
    check("layer_particle_balance_over_group_source", abs(balance_without_wall@w).max()/q_peak)
    true_cell = cell*d["basis"][g, 0]
    nonvac = np.concatenate((face[0, mu<0], face[1:-1].ravel(), face[-1, mu>0]))*d["basis"][g, 0]
    for name, arr in (("sodium_cell", true_cell), ("wall_incidence", incidence*d["basis"][g, 0]),
                      ("nonvacuum_face", nonvac), ("region_p0", actual["flux"][0])):
        if not np.isfinite(arr).all() or arr.min() < 0:
            raise ValueError(f"Negative {name} in group {g+1}: {arr.min()}")
        min_values[name] = min(min_values.get(name, np.inf), float(arr.min()))
    check("vacuum_inflow_over_group_peak", max(abs(face[0, mu>0]).max(),abs(face[-1, mu<0]).max())/peak)
    return std[:, 0], abs(balance_without_wall-ref_effect).max(axis=1)/q_peak


def stress_rhs(lib, inputs, d, g, equations, multiplier, scale):
    # Explicitly perturb only the first raw layer of one actually limited group
    # to move the realizability limit, then restore the exact saved RHS.
    factor = np.ones(NZ)
    factor[0] = 1.08
    source = d["source"][g] * factor
    changed = inputs.solve(lib, g, "reconstructed", inputs.q[g]*factor[None, :, None])
    mu, w = d["mu"], d["w"]
    sine = np.sqrt(1-mu**2)
    odd = (np.eye(NA)-np.eye(NA)[::-1])/2
    _, uniform, _ = wall_kernels(mu, w, multiplier)
    weight = d["perimeter"]/(np.pi*d["area"].sum())*d["basis"][g,0]**2/d["mass"][g]
    bulk = d["sigma"][g,:,None,None]*np.eye(NA)+.5*d["bulk"][g,:,None,None]*w
    _, _, _, _, gain, _ = solve_positive_layers(
        equations, bulk+weight*uniform, weight*sine[:,None]*odd, source, d["dz"], multiplier)
    verify, minima = {}, {}
    compare(d, g, changed, gain, scale, source, equations, verify, minima)
    return changed["gain"], {"group": g+1, "first_layer_rhs_factor": factor[0],
                             "source_updates": 0, "checks": verify, "minima": minima}


def check_azimuth_bands(native_t, mu, direction):
    archive = json.loads(BANDS.read_bytes())
    if archive["direction_sha256"] != digest(DIRECTION):
        raise ValueError("The three-band fit refers to a different direction control")
    fit = archive["equivalent_band_fit"]
    probability = np.asarray(fit["normalized_probability_by_band_ordinate"])
    if probability.shape != (3, NA) or not np.all(probability >= 0):
        raise ValueError("Invalid conditional azimuth distribution")
    np.testing.assert_allclose(probability.sum(axis=0), 1., rtol=0, atol=2e-14)
    reference = np.asarray(archive["direction"]["signed_T_by_ordinate_layer"])
    t_error = np.max(abs(native_t-reference)) / np.max(abs(reference))
    # T already includes the signed axial cosine, its weight and the half-perimeter.
    # The white collision loss supplies one additional wall-normal cosine.
    wall_momentum = fit["bound_normal_mean"] * np.sqrt(1-mu**2) @ native_t
    expected = np.asarray(direction["direction_profiles"]["signed_layer"]["E"])
    loss_error = np.max(abs(wall_momentum-expected)) / np.max(abs(expected))
    np.testing.assert_array_less([t_error, loss_error], 2e-10)
    band_t = probability @ native_t
    np.testing.assert_allclose(band_t.sum(axis=0), native_t.sum(axis=0), atol=1e-14, rtol=1e-12)
    fractions = {}
    outward = np.sign(np.arange(12)-5.5)
    for region, layers in (("bottom", slice(0,2)), ("middle", slice(2,10)), ("top", slice(10,12))):
        signed = band_t[:,layers] @ outward[layers]
        fraction = signed / signed.sum()
        np.testing.assert_allclose(fraction, fit["signed_T_fraction"][region], rtol=2e-10)
        fractions[region] = fraction.tolist()
    return dict(verified_band_fit_sha256=digest(BANDS), signed_T_peak_relative_error=t_error,
                incident_wall_momentum_peak_relative_error=loss_error,
                normal_cosine_edges=archive["normal_cosine_edges"], signed_T_fraction=fractions)


def run():
    d, inputs = load(), Inputs()
    equations = FaceEquations(d["mu"])
    amplitude = json.loads(AMPLITUDE.read_bytes())
    direction = json.loads(DIRECTION.read_bytes())
    if digest(AMPLITUDE) != direction["baseline_control_sha256"]:
        raise ValueError("Direction experiment refers to another amplitude state")
    gains = read_gains(amplitude, d)
    scale = direction["fit"]["normal_scale"]
    hit_group = int(np.where(np.any(gains<amplitude["multiplier"]-1e-10, axis=1))[0][0])
    new_stats, old_stats, new_min, old_min = {}, {}, {}, {}
    field = np.empty((NG, NZ))
    ordinate_T = np.zeros((NA, NZ))
    limited_group_layers = 0
    worst = (0., 0, 0)
    rollback = 0
    cache_hits = 0
    parity_hash = {}
    with TemporaryDirectory(prefix="aaa-map025-wall-") as tmp:
        lib, legacy, objects, driver_digest = library(Path(tmp))
        for g in range(NG):
            lib.aaa_start(d["perimeter"])
            legacy.aaa_start(d["perimeter"])
            historical = inputs.solve(legacy, g, "original", capture=False)
            old = inputs.solve(lib, g, "original")
            for key, values in historical.items():
                np.testing.assert_array_equal(old[key], values)
            compare(d, g, old, np.ones(NZ), 1., d["source"][g], equations, old_stats, old_min)
            p0_peak = np.max(np.abs(d["field"][g, 0]))
            put_max(old_stats, "archived_FLUX64_moments_over_group_peak_P0",
                    abs(old["flux"]-d["field"][g]).max()/p0_peak, g, 3e-7)
            put_max(old_stats, "archived_FLUX64_lower_over_group_peak",
                    abs(old["lower"]-d["lower"][g]).max()/abs(d["lower"][g]).max(), g, 1e-5)
            new = inputs.solve(lib, g, "reconstructed")
            field[g], layer_error = compare(d, g, new, gains[g], scale, d["source"][g], equations, new_stats, new_min)
            polar = new["cell"]
            incident = polar + (new["gain"]-1)[:, None]*(polar-polar[:, ::-1])/2
            ordinate_T += d["perimeter"]/2*d["basis"][g,0]*(d["w"]*d["mu"])[:,None]*incident.T
            limited_group_layers += int(np.count_nonzero(new["gain"] < amplitude["multiplier"]-2e-12))
            z = int(np.argmax(layer_error))
            if layer_error[z]>worst[0]:
                worst = float(layer_error[z]), g+1, z+1
            if not np.array_equal(old["stats"], new["stats"]):
                raise ValueError("Reconstructed solve touched old rank-one factor state")
            if g==hit_group:
                changed_gain, stress = stress_rhs(lib, inputs, d, g, equations, amplitude["multiplier"], scale)
                delta = abs(changed_gain - new["gain"]).max()
                if delta<1e-5:
                    raise ValueError("Perturbed source did not move a layer constraint")
                stress.update(maximum_gain_change=float(delta))
                recovered = inputs.solve(lib, g, "reconstructed")
                if any(not np.array_equal(recovered[k], new[k]) for k in ("face","cell","gain","flux","current","lower")):
                    raise ValueError("Reusing the original saved RHS failed after the perturbation")
                stress["original_rhs_restored_bitwise"] = True
            restored = inputs.solve(lib, g, "original")
            if any(not np.array_equal(restored[k], old[k]) for k in ("face","cell","gain","flux","current","lower")):
                raise ValueError(f"Switchback failed in group {g+1}")
            if restored["stats"][2] != old["stats"][2]+1:
                raise ValueError("Switchback did not verify and reuse the original cache")
            cache_hits += int(restored["stats"][2]-old["stats"][2])
            rollback += 1
        lib.aaa_finish()
        legacy.aaa_finish()
    physical = d["basis"][:,:,None] * field[:,None,:]
    for name, val in (("integrated_flux",physical.sum(axis=0)*d["volume"]),
                      ("integrated_nufission",(physical*d["nu"]).sum(axis=0)*d["volume"])):
        archived = np.array(direction["arm"][name])
        np.testing.assert_allclose(val, archived, atol=3e-16*archived.max(), rtol=2e-12)
        parity_hash[name+"_max_relative_on_nonzero"] = float(np.max(abs((val[archived>0]/archived[archived>0])-1)))
    ordinate_T = ordinate_T.reshape(NA,12,4).mean(axis=2)
    np.testing.assert_allclose(ordinate_T.sum(axis=0), direction["direction_profiles"]["signed_layer"]["T"],
                               atol=1e-14, rtol=1e-12)
    return dict(groups=NG, layers=NZ, ordinates=NA, group_layers=NG*NZ,
                group_layer_directions=NG*NZ*NA, source="Exact promotion of archived REAL32 regional SOUR to double; no source refresh.",
                input_sha256=d["inputs"], offline_reference_sha256={"amplitude":digest(AMPLITUDE), "direction":digest(DIRECTION)},
                dragon_sha256=digest(RUNTIME/"Dragon"), build_receipt_sha256=digest(RUNTIME/"build.json"),
                production_object_sha256=objects, verification_wrapper_sha256=driver_digest,
                checks={"original":old_stats,"reconstructed":new_stats}, minima={"original":old_min,"reconstructed":new_min},
                limited_group_layers=limited_group_layers, signed_T_by_ordinate_layer=ordinate_T.tolist(),
                projected_azimuth_bands=check_azimuth_bands(ordinate_T, d["mu"], direction),
                original_reconstructed_original_bitwise_groups=rollback, original_cache_verified_hits_after_switchback=cache_hits,
                independent_original_source_sha256=digest(OLD_KERNEL), original_kernel_bitwise_output_groups=NG,
                original_cache_counters_unchanged_during_new_solve=True,
                regional_replay=parity_hash, perturbation=stress,
                worst_wall_action={"value":worst[0],"group":worst[1],"fine_layer":worst[2]},
                outer_iterations=0, source_updates=0, radial_updates=0)


if __name__ == "__main__":
    previous = os.environ.get("SPOT_AAA_WALL_TRACE")
    try:
        data = run()
    finally:
        if previous is None:
            os.environ.pop("SPOT_AAA_WALL_TRACE",None)
        else:
            os.environ["SPOT_AAA_WALL_TRACE"] = previous
    write_atomically(OUT/"map025_parity.json",json.dumps(data,indent=2,allow_nan=False)+"\n")
    print(OUT/"map025_parity.json")
