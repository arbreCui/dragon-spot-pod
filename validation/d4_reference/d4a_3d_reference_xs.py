"""Exact D4-A CLOSED/9 physical macrolib for an independent 3-D reference.

Energy decreases along both group indices. scatter[m, incoming, outgoing, l]
contains *integral* Legendre moments. fission[m, incoming, outgoing] includes
all 32 (nu-sigma-f, chi) pairs. No transfer, spectrum or multiplicity is
clipped, normalized, refitted or transport corrected.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from d4a_map9_leakage import ART, FINAL, MAP, _open_xsm, list_handles, manifest_hash

GROUPS, MIXTURES, COMPONENTS = 370, 18, 32
MACRO = FINAL / "initial_axial_macrolib.xsm"
RADIAL = MAP / "candidate_radial.xsm"
AXIAL_SYSTEM = ART / "d4a-map9-frozen-sn-20261121/sn8/system.xsm"


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, manifest, name):
    digest = file_hash(path)
    if digest != manifest_hash(manifest, name):
        raise ValueError(f"Unexpected archive hash for {path}")
    return digest


def vector(xsm, directory, key, expected_kind=2):
    offset, length, kind = directory[key]
    if kind != expected_kind:
        raise ValueError(f"Invalid type for {key}")
    return np.frombuffer(xsm.read(offset, length), {1: "<i4", 2: "<f4"}[kind])


def directories(xsm, directory, key, count):
    return [xsm.directory(offset) for offset, _, _ in list_handles(xsm, directory, key, count)]


def fission_rates():
    """Raw nu-fission production tally. The archived chi sums retain REAL32 roundoff."""
    verify(MACRO, MAP / "input_manifest.sha256", MACRO.name)
    with _open_xsm(MACRO) as xsm:
        rates = np.stack([vector(xsm, g, "NUSIGF").reshape(COMPONENTS, MIXTURES).sum(axis=0, dtype="f8")
                          for g in directories(xsm, xsm.root, "GROUP", GROUPS)], axis=1)
    return rates


def original_xs():
    """Return total, scatter, fission and JSON-serializable identities."""
    digest = verify(MACRO, MAP / "input_manifest.sha256", MACRO.name)
    total = np.empty((MIXTURES, GROUPS))
    scatter = np.zeros((MIXTURES, GROUPS, GROUPS, 3))
    nu = np.empty((MIXTURES, GROUPS, COMPONENTS))
    chi = np.empty_like(nu)
    with _open_xsm(MACRO) as xsm:
        state = vector(xsm, xsm.root, "STATE-VECTOR", 1)
        np.testing.assert_array_equal(state[:4], [GROUPS, MIXTURES, 3, COMPONENTS])
        edges = vector(xsm, xsm.root, "ENERGY")
        if edges.shape != (GROUPS+1,) or not (np.diff(edges) < 0).all():
            raise ValueError("Invalid group edges")
        for dst, group in enumerate(directories(xsm, xsm.root, "GROUP", GROUPS)):
            total[:, dst] = vector(xsm, group, "NTOT0")
            nu[:, dst] = vector(xsm, group, "NUSIGF").reshape(COMPONENTS, MIXTURES).T
            chi[:, dst] = vector(xsm, group, "CHI").reshape(COMPONENTS, MIXTURES).T
            for ell in range(3):
                suffix = f"{ell:02}"
                packed = vector(xsm, group, "SCAT"+suffix)
                count, high, offset = [vector(xsm, group, key+suffix, 1)
                                       for key in ("NJJS", "IJJS", "IPOS")]
                for mix, (n, last, position) in enumerate(zip(count, high, offset, strict=True)):
                    if not n:
                        continue
                    if not (0 < n <= last <= GROUPS and 0 < position <= packed.size-n+1):
                        raise ValueError(f"Invalid transfer band: {dst}, {ell}, {mix}")
                    scatter[mix, last-n:last, dst, ell] = packed[position-1:position-1+n][::-1]
                np.testing.assert_array_equal(scatter[:, dst, dst, ell], vector(xsm, group, "SIGW"+suffix))
    fission = nu @ chi.swapaxes(1, 2)
    # Reproduce the native fission source applied in two stages on a
    # nonconstant incident spectrum. This distinguishes incident and exit axes.
    probe = np.linspace(0.1, 1.3, GROUPS)
    np.testing.assert_allclose(probe @ fission, np.einsum("mc,mgc->mg", probe @ nu, chi), rtol=4e-14)
    if (not (total > 0).all() or not np.isfinite(scatter).all() or not (fission >= 0).all()):
        raise ValueError("Invalid physical material data")
    if np.count_nonzero(scatter[..., 2]):
        raise ValueError("Unexpected P2 moment in this archived library")
    hashes = {name: hashlib.sha256(a.astype("<f8", copy=False).tobytes()).hexdigest()
              for name, a in (("total", total), ("scatter", scatter), ("fission", fission))}
    identity = dict(macro_sha256=digest, array_sha256_little_endian_f64_C=hashes,
                    energy_eV_descending=edges.tolist(), fissile_materials_one_based=(
                        np.flatnonzero(fission.any(axis=(1, 2)))+1).tolist(),
                    fission_components=COMPONENTS, scatter_l_max=2)
    return total, scatter, fission, identity


def physical_checks(total, scatter):
    """Compare the physical library against the actual axial and radial assembly."""
    verify(RADIAL, MAP/"result.sha256", RADIAL.name)
    receipt = json.loads((AXIAL_SYSTEM.parent/"assemble.json").read_text())
    if file_hash(AXIAL_SYSTEM) != receipt["outputs"]["system.xsm"]:
        raise ValueError("Unrecognized reassembled axial system")
    max_correction = 0.
    with _open_xsm(AXIAL_SYSTEM) as axial, _open_xsm(RADIAL) as radial, _open_xsm(MACRO) as mac:
        axial_groups = directories(axial, axial.root, "GROUP", GROUPS)
        radial_groups = [directories(radial, p, "GROUP", GROUPS)
                         for p in directories(radial, radial.root, "SYSTEM", 3)]
        for g, row in enumerate(directories(mac, mac.root, "GROUP", GROUPS)):
            corr = vector(mac, row, "TRANC")
            max_correction = max(max_correction, float(abs(corr).max()))
            np.testing.assert_array_equal(vector(axial, axial_groups[g], "DRAGON-TXSC")[1:], total[:, g])
            diag = vector(axial, axial_groups[g], "DRAGON-S0XSC").reshape(3, MIXTURES+1)[:, 1:]
            np.testing.assert_array_equal(diag.T, scatter[:, g, g])
            for z, groups in enumerate(radial_groups):
                block = slice(z*6, (z+1)*6)
                expect_total = total[block,g].astype("f4")-corr[block]
                expect_diag = scatter[block,g,g,0].astype("f4")-corr[block]
                np.testing.assert_array_equal(vector(radial, groups[g], "DRAGON-TXSC")[1:], expect_total)
                for key in ("SPOT-S0-PHYS", "DRAGON-S0XSC"):
                    np.testing.assert_array_equal(vector(radial, groups[g], key)[1:], expect_diag)
    # This archived, independently produced MGX export records both sums.
    # They test outgoing vs incident orientation for every material/group.
    csv_path = ART / "d4a-scattering-data-audit-20260928/group_balance.csv"
    verify(csv_path, csv_path.parent/"result.sha256", csv_path.name)
    sums = np.full((MIXTURES, GROUPS, 2), np.nan)
    with csv_path.open() as handle:
        for row in csv.DictReader(handle):
            index = int(row["material"])-1, int(row["source_group"])-1
            sums[index] = [float(row["p0_outgoing_sum"]), float(row["p0_incoming_sum"])]
    expected = np.stack([scatter[..., 0].sum(axis=2), scatter[..., 0].sum(axis=1)], axis=2)
    np.testing.assert_allclose(expected, sums, atol=0., rtol=6e-14, equal_nan=False)
    return dict(axial_total_and_three_self_moments_match_raw=True,
                radial_total_and_P0_self_match_APOL=True, material_groups=GROUPS*MIXTURES,
                independent_P0_row_and_column_sum_max_abs_cm_inverse=float(np.abs(expected-sums).max()),
                max_abs_TRANC_cm_inverse=max_correction)


def sign_audit(total, scatter):
    # In this exact library P2=0. The differential kernel integrated over
    # azimuth is (a+b*mu)/2. Integrate its absolute value analytically.
    a, b = scatter[...,0], 3*scatter[...,1]
    aa, bb = np.abs(a), np.abs(b)
    absolute = aa.copy()
    crossing = bb > aa
    absolute[crossing] = (aa[crossing]**2+bb[crossing]**2)/(2*bb[crossing])
    negative = (absolute-a)/2
    abs_ratio = absolute.sum(axis=2)/total
    neg_ratio = negative.sum(axis=2)/total
    worst = np.unravel_index(np.argmax(neg_ratio), neg_ratio.shape)
    return dict(negative_S0_transfers=int((a < 0).sum()),
                transitions_changing_sign_with_angle=int(crossing.sum()),
                transitions_with_negative_angular_density=int((negative > 0).sum()),
                positive_S0_with_abs_S1_above_S0=int(((a > 0) & (bb/3 > a)).sum()),
                nonzero_P2=int(np.count_nonzero(scatter[...,2])),
                min_P0_transfer_cm_inverse=float(a.min()),
                range_absolute_scattering_production_over_total=[
                    float(abs_ratio.min()), float(abs_ratio.max())],
                max_negative_scattering_production_over_total=float(neg_ratio[worst]),
                max_negative_material_and_incident_group_one_based=[int(z+1) for z in worst],
                angular_law="dSigma/dmu=(S0+3*S1*mu)/2; integral_abs equals abs(S0) "
                            "without a zero crossing, (S0^2+(3*S1)^2)/(6*abs(S1)) with one.")


def material_audit(total, scatter, fission, rates, identity):
    return {**identity, "physical_assembly": physical_checks(total, scatter),
            "signed_scattering": sign_audit(total, scatter),
            "max_relative_nu_rate_vs_birth_sum": float(np.max(np.abs(
                (fission.sum(axis=2)-rates)/np.where(rates > 0, rates, 1))))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Save the checked material audit as JSON")
    args = parser.parse_args()
    t, s, f, identities = original_xs()
    data = json.dumps(material_audit(t, s, f, fission_rates(), identities), indent=2, allow_nan=False)+"\n"
    if args.output:
        args.output.write_text(data)
    else:
        print(data, end="")
