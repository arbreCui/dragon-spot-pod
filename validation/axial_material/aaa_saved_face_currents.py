"""Compare signed half-range face currents from saved AAA map012 and CE.

Run with sh script/spot-env.sh python3 -B validation/axial_material/aaa_saved_face_currents.py
"""

import csv
import math
import xml.etree.ElementTree as ET

import numpy as np

from prepare_refined_AAA_angular_capture import (
    ART, NA, NG, NR, NZ, OUT as CAPTURE, read, read_capture, require, unpack,
)


REFERENCE = ART / "axial-material-qualified-AAA-white-trace-refined-reference-hostpath-20261005"
CE = ART / "axial-material-ce-qualified-AAA-white-trace-precision-specpin-20261004/AAA"


def ce_planes():
    report = read(REFERENCE / "AAA/analysis_result.json")
    name = "AAA/currents_balance_symmetry.json"
    currents = read(require(REFERENCE / name, report["outputs"][name]))
    contract = read(CE / "reference_contract.json")
    tree = ET.parse(require(CE / "tallies.xml", contract["input_hashes"]["tallies.xml"]))
    filters = {f.get("id"): f for f in tree.findall("filter")}
    surface_tallies = {}
    for tally in tree.findall("tally"):
        selected = [filters[i] for i in tally.findtext("filters").split()]
        if any(f.get("type") == "surface" for f in selected):
            surface_tallies[tally.get("name")] = (tally.findtext("scores"), [f.get("type") for f in selected])
    polar, = [f for f in filters.values() if f.get("type") == "polar"]
    edges = list(map(float, polar.findtext("bins").split()))
    expected = {"axial_plane_net_current": ("current", ["surface"]),
                "axial_plane_directional_current": ("current", ["surface", "polar"])}
    if (edges != [0.0, math.pi / 2, math.pi] or surface_tallies != expected
            or currents["ce"]["directional_bin_order"] != ["negative_z", "positive_z"]):
        raise ValueError("CE half-range tally contract changed")
    return currents


def spot_faces(currents):
    seal = read(CAPTURE / "seal.json")["files"]
    audit = read(require(CAPTURE / "audit/result.json", seal["audit/result.json"]))
    if not all(audit[k] for k in ("complete_production_370_groups",
                                  "original_map012_scientific_records_word_exact",
                                  "all_three_moments_and_currents_byte_exact")):
        raise ValueError("angular capture lacks a matched map012 result")
    pins = read(require(CAPTURE / "raw_capture_receipt.json", seal["raw_capture_receipt.json"]))["files"]
    for g in range(1, NG + 1):
        name = f"AAA/angular_field_g{g:03d}.bin"
        require(CAPTURE / name, pins[name])
    name = "AAA/angular_capture.bin"
    capture = read_capture(require(CAPTURE / name, pins[name]))
    keff, fisour = capture["normalization"]

    # Use the area in the original export and its one whole-case nu-fission integral.
    identities = {path.rsplit("/", 1)[-1]: value for path, value in currents["input_identities"].items()}
    name = "observables.faces.csv"
    with require(REFERENCE / "observation" / name, identities[name]).open() as stream:
        areas = {int(r["radial_region"]): float(r["area_cm2"])
                 for r in csv.DictReader(stream) if int(r["face"]) == 0}
    area = np.array([areas[i] for i in range(1, NR + 1)])
    name = "observables.summary.txt"
    lines = require(REFERENCE / "observation" / name, identities[name]).read_text().splitlines()
    summary = dict(line.split("=", 1) for line in lines if "=" in line)
    denominator = float(summary["global_nufission"])
    if keff != float(summary["k64"]) or not (denominator > 0 and fisour > 0):
        raise ValueError("capture and original export normalization do not match")

    scale = keff / fisour
    half = np.zeros((2, NZ + 1))
    end_scalar = np.zeros(2)
    for group in capture["groups"]:
        data = unpack(group, int(capture["dimensions"][6]))
        face = data["face"][:, 0, :]
        basis = data["basis"][:, 0].astype(float)
        # Accumulate the first moment in native direction order for a separate
        # exact comparison to the published net-current words in every region.
        moment = np.zeros(NZ + 1)
        parts = np.zeros((2, NZ + 1))
        scalar = np.zeros(2)
        for n in range(NA):
            w, mu = float(data["w"][n]), float(data["mu"][n])
            if face[n, 0 if mu > 0 else -1] != 0:
                raise ValueError("captured angular field violates the vacuum boundary")
            directed = (w * mu) * face[n]
            moment += directed
            parts[int(mu > 0)] += directed
            scalar += w * face[n, [0, -1]]
        first = data["flux"].size
        recorded = group["published"][first:first + NR * (NZ + 1)].reshape(NR, NZ + 1)
        if not np.array_equal((basis[:, None] * moment) * scale, recorded):
            raise ValueError(f"published net-current mismatch in group {group['context'][0]}")
        for region in range(NR):
            half += area[region] * ((basis[region] * parts) * scale) / denominator
            end_scalar += area[region] * ((basis[region] * scalar) * scale) / denominator
    return half[:, ::4].T, end_scalar


def main():
    currents = ce_planes()
    spot, scalar = spot_faces(currents)
    ce = np.asarray(currents["ce"]["normalized_signed_partials"])
    comparison = currents["comparison"]
    for partial, original in [(spot, comparison["production_net_plus_z"]),
                              (ce, comparison["ce_net_plus_z"])]:
        if partial.shape != (13, 2) or not np.allclose(partial.sum(axis=1), original, atol=5e-15, rtol=0):
            raise ValueError("half currents do not recover the 13 saved net currents")
        if partial[0, 1] != 0 or partial[-1, 0] != 0:
            raise ValueError("nonzero incoming vacuum-end current")
    gross_change = 100 * (np.abs(spot).sum(axis=1) / np.abs(ce).sum(axis=1) - 1)
    print("z_cm   SPOT_negative SPOT_positive CE_negative CE_positive  gross_change_pct")
    for z, (sn, sp), (cn, cp), change in zip(comparison["z_cm"], spot, ce, gross_change, strict=True):
        print(f"{z:5.1f}  {sn:12.8f} {sp:12.8f} {cn:11.8f} {cp:11.8f}  {change:9.4f}")
    print(f"Recovered {NG * NR * (NZ + 1)} published group/region/face currents.")
    print(f"Interior gross-current change: {gross_change[1:-1].min():.4f}% to {gross_change[1:-1].max():.4f}%")
    # The midplane net current is near zero by reflection symmetry.
    interior = [1, 2, 3, 4, 5, 7, 8, 9, 10, 11]
    net_change = 100 * (spot[interior].sum(axis=1) / ce[interior].sum(axis=1) - 1)
    print(f"Interior noncentral net-current change: {net_change.min():.4f}% to {net_change.max():.4f}%")
    for index, label, face in [(0, "bottom", 0), (1, "top", -1)]:
        mean_mu = abs(spot[face].sum()) / scalar[index]
        print(f"SPOT {label} area-integrated outgoing scalar flux per global nu-fission: "
              f"{scalar[index]:.11f}, flux-weighted mean |mu|: {mean_mu:.10f}")
    print("CE saved two hemispheres of crossing current. It has no surface scalar flux tally.")


if __name__ == "__main__":
    main()
