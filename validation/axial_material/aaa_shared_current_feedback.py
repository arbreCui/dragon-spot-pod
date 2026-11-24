"""Read the coupled AAA restart and audit the signed axial loss used by the radial equations."""

import gzip
import json
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile

import h5py
import numpy as np

from aaa_shared_mg_compare_inputs import spot_tables
from aaa_shared_mg_spot import ART, HOST, MACRO, OUT as SPOT, SETUP, SOURCE, digest
from qualified_snapshot_ingestion import list_handles
from reference_statistics import bootstrap_block_means
from snapshot_control_preflight import _open_xsm


def array(xsm, directory, key, dtype, size):
    kind = {"<i4": 1, "<f4": 2, "<f8": 4}[dtype]
    words = size * np.dtype(dtype).itemsize // 4
    return np.frombuffer(xsm.record(directory, key, words, kind), dtype)


def items(xsm, directory, key, count):
    return [xsm.directory(h[0]) for h in list_handles(xsm, directory, key, count)]


def vectors(xsm, handles, dtype, size):
    kind = 4 if dtype == "<f8" else 2
    words = np.dtype(dtype).itemsize // 4 * size
    if any((length, flag) != (words, kind) for _, length, flag in handles):
        raise ValueError("Unexpected vector layout in restart")
    return np.stack([np.frombuffer(xsm.read(offset, words), dtype) for offset, _, _ in handles])


def axial_feedback():
    with _open_xsm(SETUP / "initial_axial_track.xsm") as track, _open_xsm(SPOT / "closed_axial.xsm") as ax:
        tr = track.root
        layout = array(track, tr, "STATE-VECTOR", "<i4", 40)
        ng, nr, nz, zones = 370, int(layout[5]), int(layout[6]), int(layout[7])
        assert (nr, nz, zones) == (8, 48, 3)
        key = array(track, tr, "KEYFLX", "<i4", nr*nz).reshape(nr, nz) - 1
        area = array(track, tr, "AREA2D", "<f4", nr).astype(float)
        dz = array(track, tr, "VOL1D", "<f4", nz).astype(float)
        izone = array(track, tr, "MAT1D", "<i4", nz) - 1
        np.testing.assert_array_equal(izone, np.repeat(np.arange(3), 16))
        u = vectors(ax, list_handles(ax, ax.root, "FLUX64", ng), "<f8", int(layout[1]))
        faces = u[:, layout[10]:layout[10]+layout[11]].reshape(ng, nr, nz+1)
        flux = u[:, key]
        numerator = np.zeros((zones, ng))
        denominator = np.zeros_like(numerator)
        # Keep the native depth-then-region order, with group as the vector dimension.
        for z, p in enumerate(izone):
            for r in range(nr):
                numerator[p] += area[r] * (faces[:, r, z+1] - faces[:, r, z])
                denominator[p] += area[r] * dz[z] * flux[:, r, z]
        assert np.all(denominator > 0)
        calc = numerator / denominator
        returned = array(ax, ax.root, "SPOT-X-L", "<f8", ng*zones).reshape(zones, ng)
        np.testing.assert_array_equal(calc, returned)
        k = float(array(ax, ax.root, "SPOT-KEFF64", "<f8", 1)[0])
        d_leak = float(array(ax, ax.root, "SPOT-X-DLEAK", "<f8", 1)[0])
        return calc, denominator, k, d_leak


def compare_integrated_feedback(spot):
    """Same 50 cm zones and integration measures on the three-dimensional reference."""
    folder = SPOT.parent / "openmc"
    rules_file = ART / "axial-material-qualified-AAA-rank1-monitored-input-graph-reference-20261007/statistical_rules.json"
    rules = json.loads(rules_file.read_text())
    assert rules["active_batches"] == 2000 and rules["inactive_batches"] == 100
    assert rules["block_lengths"] == [5,10]
    cumulative = [np.zeros((3,2))]
    for active in range(5,2001,5):
        batch = active + rules["inactive_batches"]
        with h5py.File(folder / f"statepoint.{batch:04}.h5") as h:
            assert h["energy_mode"][()] == b"multi-group" and h["current_batch"][()] == batch
            assert h["n_realizations"][()] == active
            total_flux = h["tallies/tally 2/results"][:,0,0].reshape(3,4).sum(axis=1)
            j = h["tallies/tally 3/results"][::4,0,0]
            cumulative.append(np.column_stack((np.diff(j),total_flux)))

    def ratio(stats):
        return stats[...,0] / stats[...,1]

    mg = ratio(cumulative[-1])
    estimates = dict(spot_per_cm=spot.tolist(), openmc_per_cm=mg.tolist(),
                     spot_vs_mg_percent=(100*(spot/mg-1)).tolist(), blocks={})
    for length in rules["block_lengths"]:
        blocks = np.diff(cumulative[::length//5],axis=0) / length
        draws, _ = bootstrap_block_means(blocks,rules["bootstrap_replicates"],rules["bootstrap_seed"]+length)
        errors = 100*(spot/ratio(draws)-1)
        intervals = np.quantile(errors,[rules["lower_quantile"],rules["upper_quantile"]],axis=0,
                                method=rules["quantile_method"])
        estimates["blocks"][str(length)] = intervals.T.tolist()
    return estimates


def radial_equation(s, track, plane, system, total, scatter, used, k):
    """Check the plane's *solved* multigroup collision balance using its frozen fission source."""
    volume = array(s, track, "VOLUME", "<f4", 8).astype(float)
    key = array(s, track, "KEYFLX", "<i4", 8)-1
    np.testing.assert_array_equal(array(s, track, "MATCOD", "<i4", 8), np.arange(1,9))
    assert array(s, system, "SPOT-L1-RAW", "<i4", 1)[0] == 1
    authority = s.directory(plane["SPOT-R64"][0])
    flux = vectors(s, list_handles(s, authority, "FLUX", 370), "<f8", 14)[:,key].T
    legacy_list = list_handles(s, plane, "SPOT-QFISS", 1)[0]
    if legacy_list[1:] != (370, 10):
        raise ValueError("Missing immutable radial fission-source mirror")
    source_ptrs = [s.directory(ptr)["***HANDLE***"] for ptr in s.integers(legacy_list[0], 370)]
    fixed = vectors(s, source_ptrs, "<f4", 14)[:,key].T
    groups = items(s, system, "GROUP", 370)
    for g, row in enumerate(groups):
        np.testing.assert_array_equal(array(s,row,"DRAGON-TXSC","<f4",9)[1:], total[:,g])
        np.testing.assert_array_equal(array(s,row,"DRAGON-S0XSC","<f4",9)[1:], scatter[:,g,g])
        np.testing.assert_array_equal(array(s,row,"SPOT-S0-PHYS","<f4",9)[1:], scatter[:,g,g])

    integral = volume[:,None] * flux
    removal = np.sum(integral * total, axis=0)
    supplied = np.einsum("ri,rig->g", integral, scatter)
    fission = fixed.T @ volume
    axial_loss_in_radial_equation = used * integral.sum(axis=0)
    # Original white boundaries have zero net radial leakage on each plane.
    # Sum per-group absolute residuals to retain the effect of alternative L
    # even if subgroup errors have opposite sign.
    results = {}
    for label, factor in {"physical_L":1., "multiply_L_by_k":k, "divide_L_by_k":1/k}.items():
        residual = fission + supplied - removal - factor*axial_loss_in_radial_equation
        results[label] = {
            "sum_abs_group_residual_over_sum_abs_radial_feedback":float(
                abs(residual).sum()/abs(axial_loss_in_radial_equation).sum()
            ),
            "signed_group_residual_sum":float(residual.sum()),
        }
    return results


def audit():
    receipt = json.loads((SPOT / "convergence.json").read_text())
    binary = digest(SOURCE / "runtime/Dragon")
    build = ART / "axial-material-rank1-factor-cache-build-20261007"
    identities = json.loads((build / "runtime/build_identity.json").read_text())
    assert binary == receipt["solver"] == identities["files"]["runtime/Dragon"]
    assert all(digest(HOST/name)==known for name, known in receipt["host_tools"].items())
    assert digest(SPOT/"closed_axial.xsm") == receipt["terminal_sha256"]["closed_axial.xsm"]
    assert digest(SPOT/"closed_snapshots.xsm.gz") == receipt["restart_compressed_sha256"]
    assert receipt["terminal_epoch"] == 25
    parents = (SPOT/"map025/prepare_r64_next_projected.log").read_text()
    assert "CLOSED/24 -> PROJECTED/25" in parents
    assert "CLOSED/25 COMPLETE" in (SPOT/"map025/close_r64_returned.log").read_text()
    parent_log = (SPOT/"map024/picard_axial.log").read_text()
    parent_k = float(re.search(r"^SPOLEAK ITER K\s+([\d.Ee+\-]+)$",parent_log,re.M)[1])
    link = json.loads((build / "build/build_02.watchdog.json").read_text())
    radial_build = ART / "axial-material-AAA-compensated-flight-20261004"
    a8_source = radial_build / "build/SPOR64_A8.f90"
    link_objects = [Path(arg) for arg in link["command"] if arg.endswith(".o")]
    assert any(obj.parts[-3:] == (radial_build.name,"build","SPOR64_A8.o") for obj in link_objects)
    reviewed = json.loads((radial_build / "native_flight_source_review.json").read_text())
    assert digest(a8_source) in [h for path,h in reviewed["files"].items() if path.endswith("/build/SPOR64_A8.f90")]
    returned, integrated_flux, k, defect = axial_feedback()
    _, total, scatter, _, _ = spot_tables(SPOT/MACRO)
    report = []
    with NamedTemporaryFile() as file:
        with gzip.open(SPOT/"closed_snapshots.xsm.gz", "rb") as stream:
            shutil.copyfileobj(stream, file)
        file.flush()
        assert digest(Path(file.name)) == receipt["terminal_sha256"]["closed_snapshots.xsm"]
        with _open_xsm(file.name) as s:
            np.testing.assert_equal(k, array(s,s.root,"SPOT-ITER-K","<f8",1)[0])
            planes, systems, tracks = (items(s,s.root,name,3) for name in ("FLUX","SYSTEM","TRACK"))
            lag = []
            for p, (pl, sys, track) in enumerate(zip(planes,systems,tracks,strict=True)):
                assert array(s, sys, "SPOT-L1-SNAP", "<i4",1)[0] == p+1
                np.testing.assert_equal(array(s,pl,"SPOT-FS-K","<f4",1)[0], np.float32(parent_k))
                used = array(s, pl, "LEAK1D64", "<f8",370)
                fresh32 = array(s, pl, "SPOT-LEAK1D", "<f4",370)
                used32 = array(s, sys, "SPOT-LEAK1D", "<f4",370)
                np.testing.assert_array_equal(fresh32, returned[p].astype(np.float32))
                np.testing.assert_array_equal(used32, used.astype(np.float32))
                lag.append(float(abs(returned[p] - used).max()))
                m = slice(8*p,8*p+8)
                balance = radial_equation(s,track,pl,sys,total[m],scatter[m],used,k)
                metric = "sum_abs_group_residual_over_sum_abs_radial_feedback"
                assert balance["physical_L"][metric] < 1e-5
                for label, expected in (("multiply_L_by_k",k-1), ("divide_L_by_k",1-1/k)):
                    np.testing.assert_allclose(balance[label][metric], expected, rtol=0, atol=1e-5)
                report.append(dict(zone=p+1,closed_feedback_min_max_cm_inverse=[float(returned[p].min()),float(returned[p].max())],
                                   radial_equation=balance))
    np.testing.assert_equal(max(lag), defect)
    return dict(groups=370, radial_zones=3, radial_regions_per_zone=8, cells_per_zone=16,
                radial_input_from_epoch=24, axial_return_epoch=25, solver_sha256=binary,
                historical_radial_kernel_source_sha256=digest(a8_source),
                radial_fixed_fission_source_k_at_epoch24=parent_k,
                radial_fixed_source_header_matches_preceding_k=True,
                radial_restart_sha256=receipt["terminal_sha256"]["closed_snapshots.xsm"],
                k=k, rebuilt_SPOT_X_L_matches_all_REAL64_entries=True,
                rebuilt_return_matches_all_SPOT_LEAK1D_REAL32_entries=True,
                used_L0_matches_radial_SYSTEM_REAL32_entries=True,
                flux_weighted_feedback_in_same_50cm_zones=compare_integrated_feedback(
                    np.sum(returned*integrated_flux,axis=1)/integrated_flux.sum(axis=1)
                ),
                maximum_abs_difference_returned_L1_minus_used_L0_by_zone_cm_inverse=lag,
                saved_unscaled_L1_minus_L0_defect_cm_inverse=defect,
                frozen_source_precision="The returned radial source used REAL64. Its 370 x 8 immutable REAL32 mirror is retained in CLOSED for the independent balance.",
                zones=report)


if __name__ == "__main__":
    data = audit()
    output = SPOT.parent / "current_audit/feedback.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    print(json.dumps(data, indent=2))
