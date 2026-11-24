"""Run the corrected AAA native wall comparison on the two selected groups."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from aaa_live_white_balance import audit_group_balance
from aaa_live_white_observables import compare_observables
from aaa_live_white_solver import solve_group
from aaa_white_positive import PositiveScorer, compile_scorer
from aaa_white_return_batch import ROOT
from aaa_white_return_binding import read_group


OUTPUT = ROOT.parent / "aaa-live-white-g080-g020-20261118"
GROUPS = (80, 20)
TOLERANCE = 5e-11
QUANTITIES = ("outgoing_scalar", "fuel_3p125_sum", "fuel_12p5_sum")


def agreement(actual, expected):
    """Compare both signed values and double-precision words, including signed zero."""
    actual, expected = np.asarray(actual), np.asarray(expected)
    if (actual.shape != expected.shape or actual.dtype != np.float64 or
            expected.dtype != np.float64 or not np.isfinite(actual).all()
            or not np.isfinite(expected).all()):
        raise ValueError("Incorrect field shape, type or nonfinite entries in comparison")
    peak = np.max(np.abs(expected))
    difference = np.max(np.abs(actual - expected))
    if difference > TOLERANCE * peak:
        raise ValueError(f"Group field differs by {difference:g} at reference peak {peak:g}")
    return dict(max_difference_over_peak=float(difference / peak) if peak else 0.,
                identical_words=int(np.sum(actual.view(np.uint64) == expected.view(np.uint64))),
                words=actual.size)


def check_native_outputs(result, field):
    """Independently reconstruct every returned regional word from the native face traces."""
    face = result["face"]
    cell = (face[:, 1:] + face[:, :-1]) / 2
    basis = field["basis"][:, 0].astype(float)
    modal_flux = np.zeros((3, 48))
    modal_current = np.zeros(49)
    for j in range(32):
        modal_flux += field["dn"][:, j, None] * cell[j]
        modal_current += float(field["mu"][j]) * float(field["w"][j]) * face[j]
    # The native radial expansion accumulates onto positive zero, including vacuum traces.
    expected = dict(cell=cell, flux=(0. + modal_flux[:, :, None] * basis)[None],
                    current=0. + modal_current[:, None] * basis, xnei=0. + face[:, 0, None] * basis)
    return {key: agreement(result[key], reference) for key, reference in expected.items()}


def compare_group(native, number, scorer, output):
    group = read_group(number)
    field = group.field
    response = ROOT / "responses" / f"g{number:03d}.npz"
    archive = {key: field[key] for key in ("flux", "current", "xnei")}
    archive.update(face=field["face"][:, 0], cell=field["cell"][:, 0])
    states, controls, native_checks, diagnostics = {}, {}, {}, {}
    prior_face = None
    for label, mode in (("legacy", "legacy"), ("geometric", "geometric"), ("rollback", "legacy")):
        selected_response = response if mode == "geometric" else None
        raw = native.solve(number, mode, selected_response)
        names = ("face", "cell", "flux", "current", "xnei", "amplitude") if mode == "geometric" else archive
        result = {key: np.array(raw[key], copy=True) for key in names}
        states[label] = result
        independent = solve_group(number, response=selected_response, mode=mode, initial_face=prior_face)
        prior_face = independent["face"]
        controls[label] = {"face": agreement(result["face"], independent["face"])}
        if mode == "geometric":
            controls[label]["amplitude"] = agreement(result["amplitude"], independent["amplitude"])
        diagnostics[label] = independent["diagnostics"]
        native_checks[label] = dict(reconstruction=check_native_outputs(result, field))
        if mode == "legacy":
            native_checks[label]["saved"] = {key: agreement(result[key], ref) for key, ref in archive.items()}
    native_checks["switchback"] = {key: agreement(states["rollback"][key], states["legacy"][key])
                                   for key in archive}
    faces = {label + "_face": result["face"] for label, result in states.items()}
    observables = compare_observables(number, **faces)
    balance = audit_group_balance(number, faces["legacy_face"], faces["geometric_face"],
                                 faces["rollback_face"], response, scorer=scorer)
    drives = balance["updated_drives"]
    for key in ("regional_scatter_max_change_over_old_peak", "effective_source_max_change_over_old_peak",
                "amplitude_max_change_over_frozen_geometric_peak"):
        if not np.isfinite(drives[key]) or drives[key] <= TOLERANCE:
            raise ValueError(f"Group {number}: unresolved local feedback in {key}")
    hashes = {(run["field_sha256"], run["fixed_qext_sha256"]) for run in diagnostics.values()}
    if (hashes != {(group.field_sha256, balance["frozen_external_sha256"])} or
            diagnostics["geometric"]["response_sha256"] != balance["response_sha256"]):
        raise ValueError(f"Group {number}: solver and balance inputs differ")
    path = output / f"g{number:03d}.npz"
    # The faces suffice to reproduce all observations. Keep the native geometry-specific
    # output and every regional moment/current as independent checks on their reconstruction.
    data = dict(**faces, group=number, geometric_amplitude=states["geometric"]["amplitude"])
    for key in ("cell", "flux", "current", "xnei"):
        data["geometric_" + key] = states["geometric"][key]
    np.savez_compressed(path, **data)
    with np.load(path, allow_pickle=False) as packed:
        for key, value in data.items():
            np.testing.assert_array_equal(packed[key], value)
    return dict(archive=dict(path=path.name, sha256=sha256(path.read_bytes()).hexdigest()),
                native_checks=native_checks, independent_solve=diagnostics,
                independent_agreement=controls, balance=balance, observables=observables)


def run(output):
    from aaa_live_white_native import native_solver, verify_catalog

    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Comparison already exists: {output}. Use --output to verify in a new directory.")
    catalog = verify_catalog()
    if catalog["count"] != 370:
        raise ValueError("Qualified catalog does not cover all 370 groups")
    # All writes are staged on the output filesystem. Publish the whole directory after
    # both independent closures, scientific comparisons and file round trips have passed.
    with TemporaryDirectory(dir=output.parent, prefix=".aaa-white-") as temporary:
        staging = Path(temporary) / "results"
        staging.mkdir()
        scorer = PositiveScorer(compile_scorer(temporary))
        with native_solver() as native:
            groups = {str(g): compare_group(native, g, scorer, staging) for g in GROUPS}
        joint = {}
        for end in ("bottom", "top"):
            joint[end] = {}
            for key in QUANTITIES:
                records = [r["observables"]["ends"][end][key] for r in groups.values()]
                denominator = records[0]["saved_all_energy"]
                if denominator != records[1]["saved_all_energy"]:
                    raise ValueError("Groups use different saved spectrum normalization")
                joint[end][key] = 100 * sum(r["delta"] for r in records) / denominator
        report = dict(schema="AAA-live-white-two-group-comparison-v1", solved_groups=list(GROUPS),
                      catalog=catalog, groups=groups, joint_delta_percent_of_saved_all_energy=joint,
                      normalization="Archived corrected global nu-fission, identical in all comparisons.",
                      joint_interpretation="Arithmetic change with all 368 other saved group fields fixed.",
                      coupled_fission_share_test_performed=False)
        result_path = staging / "result.json"
        result_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        stored = json.loads(result_path.read_text(encoding="utf-8"))
        for group in stored["groups"].values():
            file = group["archive"]
            if sha256((staging / file["path"]).read_bytes()).hexdigest() != file["sha256"]:
                raise ValueError("Published result manifest failed its file hash check")
        if output.exists():
            raise FileExistsError(output)
        staging.rename(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    options = parser.parse_args()
    result = run(options.output)
    print(json.dumps(result["joint_delta_percent_of_saved_all_energy"], indent=2))
