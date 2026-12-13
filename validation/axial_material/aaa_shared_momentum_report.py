"""Verify the completed OpenMC momentum run against its archived prefix and publish the comparison."""

import argparse
import json
import os
import tempfile
from pathlib import Path
from xml.etree import ElementTree

import h5py
import numpy as np

from aaa_shared_momentum_compare import (
    AFTER, BEFORE, COMPONENTS, J, JVOL, K, MATERIAL, NU, PHI, RUN, WIDTH, mc_profile,
)
from reference_statistics import digest

PROJECT = Path(__file__).resolve().parents[2]
HEADING = "### Per-layer axial momentum balance of the same-model 3D supplementary run"
ANCHOR = "### For a given local flux"
NAMES = dict(face_to_layer="face-to-adjacent-layer current ratio", moment_gradient="second angular moment gradient",
             material="material collisions", white_wall="white-wall momentum exchange", balance_residual="balance residual")
ATOL, RTOL = 3e-12, 2e-13


def load(path):
    return json.loads(path.read_text())


def same(first, second, label):
    first, second = np.asarray(first), np.asarray(second)
    if first.shape != second.shape or not np.all(np.isfinite(first)) or not np.all(np.isfinite(second)):
        raise ValueError(f"Invalid shape or nonfinite scores for {label}")
    np.testing.assert_allclose(first, second, rtol=RTOL, atol=ATOL, err_msg=label)
    return float(np.max(np.abs(first - second)))


def xml_tree(node):
    return node.tag, sorted(node.attrib.items()), (node.text or "").strip(), [xml_tree(ch) for ch in node]


def statepoints(directory):
    files = {}
    for path in directory.glob("statepoint.*.h5"):
        batch = int(path.name.split(".")[1])
        if batch in files:
            raise ValueError(f"Duplicate statepoint for batch {batch} in {directory}")
        files[batch] = path
    return files


def verify(run, original, comparison):
    receipt = load(run / "native_exit.json")
    if receipt["returncode"] != 0:
        raise ValueError("The native run has not exited successfully")
    old_hash = load(original / "prepared.json")["input_sha256"]
    prepared = load(run / "prepared.json")
    if (receipt["prepared_sha256"] != digest(run / "prepared.json") or receipt["threads"] != 1 or
            receipt["driver_sha256"] != digest(run / "momentum_native") or
            receipt["driver_sha256"] != prepared["driver_sha256"] or
            prepared["driver_source_sha256"] != digest(Path(__file__).with_name("aaa_shared_momentum_native.cpp")) or
            prepared["library_sha256"] != load(original / "native_group_check.json")["shared_library_sha256"] or
            prepared["reference_input_sha256"] != old_hash):
        raise ValueError("The run identity differs from the prepared model or original OpenMC library")
    for name, value in old_hash.items():
        if digest(original / name) != value or digest(run / name) != prepared["input_sha256"][name]:
            raise ValueError(f"Model file differs from its receipt: {name}")
    for name in ("mgxs.h5", "materials.xml", "geometry.xml"):
        if digest(run / name) != old_hash[name]:
            raise ValueError(f"New and archived physical input differ: {name}")
    settings = ElementTree.parse(run / "settings.xml").getroot()
    frozen = ElementTree.parse(original / "settings.xml").getroot()

    def physics(root):
        return {el.tag: xml_tree(el) for el in root
                if el.tag not in ("batches", "state_point", "source_point", "verbosity", "output")}

    if physics(settings) != physics(frozen):
        raise ValueError("New and archived physical settings differ")
    inactive, last = (int(settings.findtext(key)) for key in ("inactive", "batches"))
    count = last - inactive
    if count < 200 or any(m != count for m in (
            comparison["active_batches"], receipt["active_batches"], prepared["active_batches"],
    )):
        raise ValueError("Incomplete active-batch sample")

    header = ["#batch"]
    for group, size in (("K", 13), ("M", 12), ("Wbefore", 12), ("Wafter", 12), ("J", 13), ("Phi", 12)):
        header.extend(f"{group}{i}" for i in range(size))
    header.extend(["nu", *(f"Jvol{i}" for i in range(12))])
    path = run / "batches.tsv"
    with path.open() as handle:
        if handle.readline().split() != header:
            raise ValueError("Unexpected batch column labels or order")
        raw = np.loadtxt(handle, ndmin=2)
    if raw.shape != (count, len(header)) or not np.all(np.isfinite(raw)):
        raise ValueError("Missing or invalid active batch")
    np.testing.assert_array_equal(raw[:, 0], np.arange(inactive + 1, last + 1))
    rows = raw[:, 1:]
    for name in ("batches.tsv", "settings.xml"):
        if comparison["input_sha256"][name] != digest(run / name):
            raise ValueError(f"The comparison and this run use different {name}")
    for key, values in mc_profile(rows.mean(axis=0)).items():
        same(values, comparison["openmc"][key], f"documented {key} profile")

    old_files = statepoints(original)
    final = statepoints(run)[last]
    peak = dict(J=0.0, Phi=0.0, nu=0.0)
    current_prev = np.zeros(13)
    rates_prev = np.zeros((12, 2))
    for batch, row in zip(range(inactive + 1, last + 1), rows, strict=True):
        with h5py.File(old_files[batch]) as archive:
            if archive["current_batch"][()] != batch or archive["n_realizations"][()] != batch - inactive:
                raise ValueError(f"Invalid archived statepoint for batch {batch}")
            current = archive["tallies/tally 3/results"][:, 0, 0]
            rates = archive["tallies/tally 2/results"][:, :, 0]
        delta = rates - rates_prev
        for key, measured, old in (("J", row[J], current - current_prev),
                                   ("Phi", row[PHI], delta[:, 0]), ("nu", row[NU], delta[:, 1].sum())):
            peak[key] = max(peak[key], same(measured, old, f"{key} at active batch {batch - inactive}"))
        rates_prev, current_prev = rates, current

    final_checks = {}
    with h5py.File(final) as latest, h5py.File(old_files[last]) as archive:
        if latest["n_batches"][()] != last or latest["n_realizations"][()] != count:
            raise ValueError("The statepoint does not cover the scheduled run")
        for name in ("current_batch", "n_particles", "n_inactive", "generations_per_batch", "seed",
                     "stride", "run_mode", "energy_mode", "n_realizations"):
            np.testing.assert_array_equal(latest[name][()], archive[name][()], err_msg=name)
        for name in ("k_generation", "entropy", "global_tallies", "k_combined"):
            final_checks[name] = same(latest[name][()], archive[name][()], name)
        if len(latest["k_generation"]) != last * int(settings.findtext("generations_per_batch")):
            raise ValueError("Incomplete generation history")
        for i in range(1, 5):
            key = f"tallies/tally {i}/results"
            final_checks[f"original_tally_{i}"] = same(latest[key][:], archive[key][:], key)
        face = latest["tallies/tally 5/results"][:].reshape(13, 4, 1, 2)
        volume = latest["tallies/tally 6/results"][:].reshape(12, 4, 2, 2)
        for name, col, record in (("K", K, face[:, 2, 0]), ("material", MATERIAL, volume[:, 2, 0]),
                                  ("Jvol", JVOL, volume[:, 2, 1]), ("J_Y00", J, face[:, 0, 0]),
                                  ("Phi_Y00", PHI, volume[:, 0, 1])):
            for i, expected in enumerate((rows[:, col].sum(axis=0), (rows[:, col] ** 2).sum(axis=0))):
                final_checks[name + ("_sum", "_sum_sq")[i]] = same(record[:, i], expected, name)

    measured = comparison["openmc"]
    same(np.asarray(measured["Wbefore"]) - measured["Wafter"], measured["W"], "wall difference")
    term = comparison["terms_pp"]
    same(np.sum([term[k] for k in COMPONENTS], axis=0), term["total"], "five additive components")
    candidates = [k for k in COMPONENTS[:-1] if all(
        comparison["blocks"][b]["dominance_margin_pp"][k][0] > 0 for b in ("5", "10"))]
    closed = {b: comparison["blocks"][b]["residual_joint_band"]["zero_inside_all"] for b in ("5", "10")}
    if len(candidates) > 1:
        raise ValueError("Multiple mutually exclusive dominant terms")
    return dict(active_batches=count, inactive_batches=inactive, seed=int(settings.findtext("seed")),
                particles_per_generation=int(settings.findtext("particles")),
                generations_per_batch=int(settings.findtext("generations_per_batch")),
                batch_witness_max_abs_error=peak, final_statepoint_max_abs_error=final_checks,
                absolute_tolerance=ATOL, relative_tolerance=RTOL,
                joint_balance_covers_zero=closed,
                dominant_component=candidates[0] if candidates and all(closed.values()) else None,
                sha256={f.name: digest(f) for f in (final, path, run / "native_exit.json", run / "comparison.json")},
                matching_archived_final_sha256=digest(old_files[last]))


def render(report, verified, folder):
    link = lambda name: (folder / name).as_posix()
    n = verified["active_batches"]
    terms = report["terms_pp"]
    blocks = report["blocks"]
    pairs = report["paired_depth_cm"]
    measured, spot = report["openmc"], report["spot"]
    dominant = verified["dominant_component"]
    lohi = lambda iv, i: f"[{iv[0][i]:+.2f}, {iv[1][i]:+.2f}]"
    lead = ("Under both blockings, the 12-layer simultaneous intervals all cover the balance zero. " if all(
        verified["joint_balance_covers_zero"].values()) else "The layer-wise balance has not yet passed the joint zero test under both blockings. ")
    if dominant:
        lead += f"The main difference at the five pairs of interior faces comes from **{NAMES[dominant]}**. "
        lead += {
            "white_wall": "Compared at the same in-layer net current, the SPOT white wall removes less axial momentum. ",
            "material": "Compared at the same in-layer net current, SPOT material collisions remove less axial momentum. ",
            "moment_gradient": "At the same scalar flux gradient, the SPOT second angular moment driving term is larger. ",
            "face_to_layer": "Compared at the same in-layer axial net current, the SPOT face net current is larger. ",
        }[dominant]
        if dominant == "white_wall":
            model = report["spot_factors"]["white_wall"][0]
            measured_wall = report["openmc_factors"]["white_wall"][0]
            low, high = (v[0] for v in blocks["10"]["factors"]["white_wall"])
            lead += (f"Taking the first pair of interior faces 12.5 cm from the end as an example, dividing the wall momentum loss of the adjacent layer by the in-layer net current gives "
                     f"{model:.3f} cm⁻¹ for SPOT and {measured_wall:.3f} cm⁻¹ for 3D (10-batch blocking 90% interval ["
                     f"{low:.3f}, {high:.3f}]); SPOT is lower by "
                     f"{100 * (1 - model / measured_wall):.1f}%. Both sides use the same white-wall reflection law. "
                     "This run localizes the issue to the SPOT effective wall term; the separate contributions of the wall incident-angle distribution and the radial projection remain to be distinguished. ")
        primary = dominant
    else:
        lead += "The available statistics cannot establish, under the predefined conditions, that the same term dominates at all five pairs of interior faces. "
        primary = max(COMPONENTS, key=lambda k: float(np.mean(np.abs(terms[k]))))
    range_row = lambda xs: f"{min(xs):+.2f}% to {max(xs):+.2f}%"
    lines = [HEADING, "", f"The net current / flux gradient deviation from this supplementary run is **{range_row(terms['total'])}**. {lead}"
             f"Using the same 370-group model input, seed {verified['seed']}, {verified['inactive_batches']} inactive batches, single thread, it completed "
             f"{n} active batches, {verified['generations_per_batch']} generations per batch, "
             f"{verified['particles_per_generation']:,} source particles per generation. Per-batch face currents, layer fluxes and total ν-fission production match the same history segment of the original 3D calculation; the final per-generation eigenvalues, entropy and the four original tallies also pass the check. These "
             f"{n} batches share history with the original calculation. [Receipts and same-history verification]("
             f"{link('verification.json')})", "",
             "Each face pair is mirror-merged and the gradient is computed from the scalar flux difference of the adjacent full layers. The middle five columns of the table below are signed contributions to the total deviation, in percentage points; the five terms in each row sum to the total deviation. "
             "A positive contribution increases the SPOT net current / gradient ratio. The last two columns are 90% intervals of the listed component. All tallies and normalization denominators are resampled jointly in consecutive 5 or 10 batches.",
             "",
             "| cm from end | Total deviation | Face/layer current | Angular moment gradient | Material collisions | White wall | Balance residual | " +
             NAMES[primary] + " 5-batch interval | 10-batch interval |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for i, z in enumerate(pairs):
        parts = [f"{terms[k][i]:+.2f}" for k in COMPONENTS]
        lines.append(" | ".join([f"| {z:g}", f"{terms['total'][i]:+.2f}%", *parts,
                                 *(lohi(blocks[b]["terms_pp"][primary], i) for b in ("5", "10"))]) + " |")
    lines.extend(["",
                  "Per layer, upward is positive; driving term $D=-(K_{top}-K_{bottom})/12.5$, material removal term $C$, white-wall term $W$ is the difference in axial momentum before and after the same reflection. "
                  "The three 3D terms are tallied separately with their statistical correlation preserved; the SPOT wall term comes from the balance of its original projected equation. All entries below are multiplied by $10^3$ and normalized by layer thickness and domain-wide ν-fission production. "
                  "Each cell lists SPOT/OpenMC in that order. The last column is the 10-batch-blocking, 12-layer simultaneous 90% interval of the OpenMC balance residual.",
                  "", "| Height cm | Driving D | Material C | White wall W | OpenMC residual D−C−W (simultaneous interval) |",
                  "|---:|---:|---:|---:|---:|"])
    band = blocks["10"]["residual_joint_band"]["intervals"]
    for i, z in enumerate(report["z_cm"][:-1]):
        values = [f"{1000 * spot[k][i]:+.3f}/{1000 * measured[k][i]:+.3f}" for k in ("D", "C", "W")]
        lines.append(" | ".join([f"| {z:g}–{z + WIDTH:g}", *values,
                                 f"{1000 * measured['residual'][i]:+.3f} ["
                                 f"{1000 * band[0][i]:+.3f}, {1000 * band[1][i]:+.3f}]"]) + " |")
    lines.append("")
    wall = ["Bottom end", "Top end"]
    wb = ["Wbefore", "Wafter"]
    pieces = []
    for i, name in zip((0, -1), wall):
        vals = []
        for k in wb:
            low, high = (1000 * x[i] for x in blocks["10"]["openmc"][k])
            vals.append(f"{1000 * measured[k][i]:+.3f} [{low:+.3f}, {high:+.3f}]")
        pieces.append(f"{name} layer: " + "/".join(vals))
    zero_text = ", ".join(f"{b} batches {'cover' if passed else 'do not cover'} all 12 layers"
                         for b, passed in verified["joint_balance_covers_zero"].items())
    lines.extend(["Signed momentum before/after white-wall reflection is in the same unit; values in parentheses are 10-batch per-layer intervals. " + ". ".join(pieces)
                  + f". In the simultaneous test of the balance zero, {zero_text}. The 13-face $K$, the 12-layer before/after-reflection quantities, the material terms and all "
                  + f"5/10-batch intervals are in [layer-wise results and decomposition]({link('comparison.json')}). This decomposition compares two already-solved fields. "
                  + "The original 3% fuel fission-rate fraction gate still uses the original accuracy test result.", ""])
    return "\n".join(lines) + "\n"


def replace_section(original, section):
    if original.count(ANCHOR) != 1 or original.count(HEADING) > 1:
        raise ValueError("Cannot identify a unique AAA analysis section")
    end = original.index(ANCHOR)
    start = original.index(HEADING) if HEADING in original else end
    if start > end or "\n### " in original[start:end].rstrip():
        raise ValueError("Unexpected intervening documentation section")
    return original[:start] + section + original[end:]


def write_atomically(path, text):
    if path.is_file() and path.read_text() == text:
        return
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(text)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    try:
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--document", type=Path, default=PROJECT / "INPUTS_AND_RESULTS.md")
    args = parser.parse_args()
    run, doc = args.run.resolve(), args.document.resolve()
    comparison = load(run / "comparison.json")
    verified = verify(run, run.parent / "openmc", comparison)
    section = render(comparison, verified, Path(os.path.relpath(run, doc.parent)))
    updated = replace_section(doc.read_text(), section)
    write_atomically(run / "verification.json", json.dumps(verified, indent=2, allow_nan=False) + "\n")
    write_atomically(doc, updated)


if __name__ == "__main__":
    main()

# ---------------------------------------------------------------------------
# RECONSTRUCTED SOURCE. The original aaa_shared_momentum_report.py was untracked and was deleted
# in the 2026-11-24 cleanup of validation/axial_material/. It was rebuilt
# on 2026-11-25 by hand from __pycache__/aaa_shared_momentum_report.cpython-312.pyc
# (dated 2026-11-23). Compiling it with CPython 3.12 reproduces that file's
# bytecode, constants, names, exception tables and line-number tables exactly.
# Original comments and the layout inside multi-line expressions could not be
# recovered; former comment-only lines are left blank.
