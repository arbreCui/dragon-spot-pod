"""Compare the assembled D4-A SN8 and SN16 inputs without running transport.

Print the audit as JSON. XSM offsets, file allocation and object labels are
separate from record types, lengths and payload words used by the solver.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "validation/axial_material"))
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm

ART = ROOT / "validation/artifacts"
MAP9 = ART / "d4a-scattering-mesh12-picard-map9-20260928"
ARCHIVE = ART / "d4a-scattering-mesh12-map9-final-observables-20260929"
NG, NR, NZ = 370, 132, 12

# Ganlib lengths below are four-byte storage words, including REAL64 payloads.
# These are the 13 records checked by check_d4a_axial_mesh_probe.f90.
GROUP_RECORDS = {
    "NREG2D": (1, 1), "NSNAP": (1, 1), "POD-NMODE": (1, 1),
    "VOL2D": (NR, 2), "POD-BASIS": (NR * 2, 2), "POD-COEFF": (6, 2),
    "RADIAL-OP": (NR * 3, 2), "RADIAL-OP64": (NR * 3 * 2, 4),
    "POD-SIGMA": (6, 4), "POD-REC-ERR": (2, 4), "POD-ORTHO": (2, 4),
    "DRAGON-TXSC": (19, 2), "DRAGON-S0XSC": (19 * 3, 2),
}
BASIS_RECORDS = {
    "NREG2D", "NSNAP", "POD-NMODE", "VOL2D", "POD-BASIS", "POD-COEFF",
    "POD-SIGMA", "POD-REC-ERR", "POD-ORTHO",
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archived_hash(manifest, name):
    for line in manifest.read_text().splitlines():
        expected, filename = line.split(maxsplit=1)
        if filename == name:
            return expected
    raise ValueError(f"Missing archive entry {name} in {manifest}")


def get_record(xsm, name):
    offset, words, kind = xsm.root[name]
    return words, kind, xsm.read(offset, words)


def compare_root(reference, candidate, skip, labels):
    if reference.root.keys() != candidate.root.keys():
        raise ValueError(f"XSM root keys differ: {reference.root.keys() ^ candidate.root.keys()}")
    checked, label_changes = [], {}
    for name in sorted(reference.root.keys() - skip):
        left = get_record(reference, name)
        right = get_record(candidate, name)
        if name in labels:
            if left != right:
                if left[:2] != right[:2] or left[1] != 3:
                    raise ValueError("Invalid XSM label type or length: " + name)
                label_changes[name] = [value[2].decode("ascii").strip() for value in (left, right)]
        elif left != right:
            raise ValueError("XSM root record differs word for word: " + name)
        else:
            checked.append(name)
    return {"identical_physical_records": checked, "object_label_changes": label_changes}


def state(xsm):
    return np.frombuffer(xsm.record(xsm.root, "STATE-VECTOR", 40, 1), "<i4")


def check_track(xsm, archived, order):
    result = compare_root(archived, xsm, {"U", "W", "PL", "STATE-VECTOR"}, {"TITLE", "LINK.GEOM"})
    expected = state(archived).copy()
    # src/SPOT.f packs moments, face currents and then the bottom-face angles.
    unknowns = NR * (NZ * 3 + NZ + 1 + order)
    expected[[1, 14]] = [unknowns, order]
    np.testing.assert_array_equal(state(xsm), expected)
    mu = np.frombuffer(xsm.record(xsm.root, "U", order, 2), "<f4")
    weights = np.frombuffer(xsm.record(xsm.root, "W", order, 2), "<f4")
    pl = np.frombuffer(xsm.record(xsm.root, "PL", order * 3, 2), "<f4").reshape(order, 3)
    nodes, leg_weights = np.polynomial.legendre.leggauss(order)
    legendre_basis = np.polynomial.legendre.legvander(nodes, 2)
    # The native track stores its quadrature and P0..P2 as REAL32.
    np.testing.assert_allclose(mu, nodes, atol=1e-7, rtol=0)
    np.testing.assert_allclose(weights, leg_weights, atol=1e-7, rtol=0)
    np.testing.assert_allclose(pl, legendre_basis, atol=2e-7, rtol=0)
    quadrature_changes = [name for name in ("U", "W", "PL") if get_record(xsm, name) != get_record(archived, name)]
    if order == 8 and quadrature_changes:
        raise ValueError(f"SN8 differs from archived quadrature: {quadrature_changes}")
    result.update(sn=order, unknowns=unknowns, compared_to="archived map9 SN8 track",
                  quadrature_records_changed=quadrature_changes,
                  gauss_legendre_max_absolute_errors={"U": float(abs(mu - nodes).max()),
                                                      "W": float(abs(weights - leg_weights).max()),
                                                      "PL": float(abs(pl - legendre_basis).max())},
                  state_vector_changed_slots_one_based=(np.flatnonzero(state(xsm) != state(archived)) + 1).tolist())
    return result


def groups(xsm):
    handles = list_handles(xsm, xsm.root, "GROUP", NG)
    if any(entry[1:] != (-1, 0) for entry in handles):
        raise ValueError("Expected 370 directory-valued groups")
    return [xsm.directory(offset) for offset, _, _ in handles]


def historic_sn8_system(xsm):
    # These three object names come from the historical map9/radial.x2m ASM call.
    # Restoring them only in a memory copy lets the original whole-file digest
    # check every other byte, including the full assembled solver payload.
    historical_names = {"LINK.MACRO": "MACROLIB3", "LINK.TRACK": "TRACK_AX", "LINK.BASIS": "BASIS_REF"}
    archived = archived_hash(MAP9 / "output_manifest.sha256", "candidate_system.xsm")
    image = bytearray(xsm.data)
    changes = {}
    for key, name in historical_names.items():
        original = xsm.record(xsm.root, key, 3, 3)
        restored = name.encode("ascii").ljust(12)
        if original != restored:
            offset = xsm.root[key][0] * 4
            image[offset:offset + 12] = restored
            changes[key] = [original.decode("ascii").strip(), name]
    actual = hashlib.sha256(image).hexdigest()
    if actual != archived:
        raise ValueError("SN8 system differs from original map9 beyond its three ASM object labels")
    return {"original_map9_sha256": archived, "sha256_after_restoring_object_names_in_memory": actual,
            "object_label_changes": changes}


def compare_systems(sn8, sn16, basis):
    result = compare_root(sn8, sn16, {"GROUP", "STATE-VECTOR"}, {"LINK.MACRO", "LINK.TRACK", "LINK.BASIS"})
    before, after = state(sn8), state(sn16)
    expected = before.copy()
    expected[8] = NR * (3 * NZ + NZ + 1 + 16)
    np.testing.assert_array_equal(before[[7, 8, 9, 10]], [NG, NR * (3 * NZ + NZ + 1 + 8), 18, 3])
    np.testing.assert_array_equal(after, expected)
    np.testing.assert_array_equal(sn8.integers(sn8.root["POD-RANK-G"][0], NG), np.full(NG, 2))
    np.testing.assert_array_equal(sn8.integers(sn8.root["SPOT-FIXB"][0], 1), [1])
    checksum = hashlib.sha256()
    for group, (left, right, fixed) in enumerate(zip(groups(sn8), groups(sn16), groups(basis), strict=True), 1):
        if left.keys() != GROUP_RECORDS.keys() or right.keys() != GROUP_RECORDS.keys():
            raise ValueError(f"Group {group} differs from the native 13-record schema")
        for name, (words, kind) in GROUP_RECORDS.items():
            payload = sn8.record(left, name, words, kind)
            if sn16.record(right, name, words, kind) != payload:
                raise ValueError(f"SN8 and SN16 differ in group {group}, record {name}")
            if name in BASIS_RECORDS and basis.record(fixed, name, words, kind) != payload:
                raise ValueError(f"Frozen basis differs in group {group}, record {name}")
            checksum.update(payload)
        op64 = np.frombuffer(sn8.record(left, "RADIAL-OP64", NR * 3 * 2, 4), "<f8")
        if not np.isfinite(op64).all() or op64.astype("<f4").tobytes() != sn8.record(left, "RADIAL-OP", NR * 3, 2):
            raise ValueError(f"Group {group}: invalid REAL64 operator or REAL32 mirror")
    result.update(groups=NG, record_order=list(GROUP_RECORDS), radial_records_compared=NG * len(GROUP_RECORDS),
                  total_identical_radial_words=NG * sum(words for words, _ in GROUP_RECORDS.values()),
                  raw_group_payload_concatenation_sha256=checksum.hexdigest(),
                  fixed_basis_records_compared_to_archive=NG * len(BASIS_RECORDS),
                  state_vector_changed_slots_one_based=(np.flatnonzero(before != after) + 1).tolist(),
                  unknowns=[int(before[8]), int(after[8])])
    return result


def audit(sn8_track, sn16_track, sn8_system, sn16_system):
    reftrack = ARCHIVE / "initial_axial_track.xsm"
    basis = MAP9 / "basis_reference.xsm"
    manifests = {
        reftrack: "input_manifest.sha256", ARCHIVE / "initial_axial_macrolib.xsm": "input_manifest.sha256",
        basis: "input_manifest.sha256", MAP9 / "candidate_radial.xsm": "output_manifest.sha256",
    }
    archived = {}
    for path, manifest in manifests.items():
        actual = sha256(path)
        if actual != archived_hash(MAP9 / manifest, path.name):
            raise ValueError("Archived map9 input differs from manifest: " + path.name)
        archived[path.name] = actual
    with _open_xsm(reftrack) as ref, _open_xsm(sn8_track) as a, _open_xsm(sn16_track) as b:
        tracks = {str(order): check_track(x, ref, order) for x, order in ((a, 8), (b, 16))}
    with _open_xsm(sn8_system) as a, _open_xsm(sn16_system) as b, _open_xsm(basis) as fixed:
        historical_system = historic_sn8_system(a)
        systems = compare_systems(a, b, fixed)
    candidate_hashes = {name: sha256(path) for name, path in (
        ("sn8_track", sn8_track), ("sn16_track", sn16_track), ("sn8_system", sn8_system), ("sn16_system", sn16_system))}
    return dict(status="PASS", archived_inputs_sha256=archived, input_files_sha256=candidate_hashes,
                historic_sn8_system=historical_system,
                sn8_track_file_matches_historic_bytes=candidate_hashes["sn8_track"] == archived[reftrack.name],
                sn8_system_file_matches_historic_bytes=candidate_hashes["sn8_system"] == historical_system["original_map9_sha256"],
                tracks=tracks, systems=systems)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sn8_track", "sn16_track", "sn8_system", "sn16_system"):
        parser.add_argument(name, type=Path)
    print(json.dumps(audit(**vars(parser.parse_args())), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
