"""Project archived production and candidate material rates onto the same D4-A CLOSED/9 field."""

import csv
import hashlib
import json
from pathlib import Path
import runpy
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
AXIAL = ROOT / "validation/axial_material"
sys.path.insert(0, str(AXIAL))
from aaa_shared_momentum_report import write_atomically
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm

ART = ROOT / "validation/artifacts"
OBS = ART / "d4a-scattering-mesh12-map9-final-observables-20260929"
PINS = ART / "d4a-mesh12-map9-pin-diagnostic-20260929"
CAND = ART / "d4a-actual-temperature-material-run-20261003"
OUT = ART / "d4a-map9-reassessment-20261121/frozen_material.json"
# The retained generic LCM ASCII decoder also implements the checked native
# descending-source sparse scattering layout used by both material formats.
NATIVE = (AXIAL / "complete_history_root_index_source_v15_20261010"
          / "actual_complete_native_AB_persisted_XSM_ASCII_v22_sources/ORIGINAL_FIXED_HOST_BINDER_SOURCE"
          / "PARENT_NATIVE_SOURCE/SOURCE_PROVENANCE/33_native_records.py")
NG = 370


def checked(folder, name, manifest, identities):
    expected = {line.split(maxsplit=1)[1]: line.split()[0] for line in
                (folder / manifest).read_text().splitlines()}[name]
    path = folder / name
    with path.open("rb") as stream:
        observed = hashlib.file_digest(stream, "sha256").hexdigest()
    if observed != expected:
        raise ValueError(f"Changed archived input: {path}")
    identities[str(path.relative_to(ROOT))] = observed
    return path


def array(archive, directory, name, kind):
    location, length, actual = directory[name]
    if actual != kind or kind not in (1, 2):
        raise ValueError(f"Unexpected record type for {name}")
    return np.frombuffer(archive.read(location, length), "<i4" if kind == 1 else "<f4")


def field_weights(axial, track):
    with _open_xsm(track) as x:
        key = array(x, x.root, "KEYFLX", 1) - 1
        mats = array(x, x.root, "MATCOD", 1) - 1
        volume = array(x, x.root, "VOLUME", 2).astype(float)
        plane = array(x, x.root, "MAT1D", 1)
        np.testing.assert_array_equal(plane, np.repeat([1, 2, 3], 4))
        np.testing.assert_array_equal(mats.reshape(132, 12)//6, np.tile(plane-1, (132, 1)))
        nunk = int(array(x, x.root, "STATE-VECTOR", 1)[1])
    if key.min() < 0 or key.max() >= nunk or len(np.unique(key)) != 1584 or np.any(volume <= 0):
        raise ValueError("Invalid CLOSED/9 scalar indices or region volumes")
    # Match the actual SPORATE normalization: FLUX real32, arithmetic real64.
    with _open_xsm(axial) as x:
        region_weight = np.empty((NG, len(volume)))
        for group, (loc, size, kind) in enumerate(list_handles(x, x.root, "FLUX", NG)):
            if (kind, size) != (2, nunk):
                raise ValueError("Invalid FLUX record")
            region_weight[group] = volume * np.frombuffer(x.read(loc, size), "<f4")[key]
    if not np.isfinite(region_weight).all():
        raise ValueError("Nonfinite weighted flux")
    return region_weight, mats


def angular_checks(p0, p1, p2):
    """SCAT01/SCAT00 is E[mu]. A signed first moment alone is permissible."""
    checks = []
    offdiagonal = ~np.eye(NG, dtype=bool)
    for offset in range(0, len(p0), 6):
        s0, s1, s2 = (field[offset:offset+6] for field in (p0, p1, p2))
        positive = s0 > 0
        excess = np.abs(s1) - s0
        violates = positive & (excess > 0)
        zero_nonzero = (s0 == 0) & (s1 != 0)
        second = (s0 + 2*s2)/3
        impossible = positive & ((second > s0) | (s0*second < s1*s1))
        distinct = violates & offdiagonal[None, :, :]
        entry = dict(negative_p0=int((s0 < 0).sum()), zero_p0_nonzero_p1=int(zero_nonzero.sum()),
                     nonzero_p2=int(np.count_nonzero(s2)), positive_p0=int(positive.sum()),
                     positive_p0_first_moment_violations=int(violates.sum()),
                     offdiagonal_positive_p0_first_moment_violations=int(distinct.sum()),
                     positive_p0_second_moment_violations=int(impossible.sum()))
        if np.any(distinct):
            m, dest, source = np.unravel_index(np.argmax(np.where(distinct, excess, -np.inf)), excess.shape)
            entry["largest_absolute_offdiagonal_first_moment_violation"] = dict(
                local_material=int(m+1), from_group=int(source+1), to_group=int(dest+1),
                s0=float(s0[m,dest,source]), s1=float(s1[m,dest,source]),
                s2=float(s2[m,dest,source]), implied_mean_cosine=float(s1[m,dest,source]/s0[m,dest,source]))
        checks.append(entry)
    return checks


def material_tables(parsed, scatter):
    nm = parsed["mixtures"]
    total = np.stack([row["NTOT0"] for row in parsed["rows"].values()], axis=1).astype("f4").astype(float)
    production = np.stack([np.asarray(row.get("NUSIGF", np.zeros(32*nm)), dtype="f4")
                           .reshape(32, nm).sum(axis=0, dtype=float)
                           for row in parsed["rows"].values()], axis=1)
    # All three new ASCII macros are exports of real32 native records. Round
    # each entry to native precision before summing over outgoing groups.
    p0, p1, p2 = [scatter(parsed, ell).astype("f4").astype(float) for ell in range(3)]
    outgoing = p0.sum(axis=1)
    return np.stack([total, outgoing, production]), angular_checks(p0, p1, p2)


def native_tables(macro, scatter):
    rows = {}
    with _open_xsm(macro) as x:
        state = array(x, x.root, "STATE-VECTOR", 1)
        np.testing.assert_array_equal(state[:4], [NG, 18, 3, 32])
        energy = array(x, x.root, "ENERGY", 2)
        for g, (loc, _, _) in enumerate(list_handles(x, x.root, "GROUP", NG), start=1):
            row = x.directory(loc)
            fields = ("NTOT0",) + tuple(f"{prefix}{ell:02}" for ell in range(3)
                                         for prefix in ("NJJS", "IJJS", "IPOS", "SCAT"))
            if "NUSIGF" in row:
                fields += ("NUSIGF",)
            rows[g] = {name:array(x, row, name, row[name][2]).tolist() for name in fields}
    parsed = dict(rows=rows, groups=NG, mixtures=18)
    tables, checks = material_tables(parsed, scatter)
    return tables, checks, energy


def summarize(rates):
    total, outgoing, production = rates
    return dict(total=total, outgoing_p0=outgoing, net_removal=total-outgoing,
                nu_fission=production)


def check_scattering_columns(old, new, identities):
    # The saved independent MGX text export distinguishes source columns from
    # destination rows. Reproduce its totals before weighting by the field.
    path = checked(ART/"d4a-scattering-data-audit-20260928", "group_balance.csv", "result.sha256", identities)
    reference = np.full((18, NG), np.nan)
    with path.open() as stream:
        for row in csv.DictReader(stream):
            reference[int(row["material"])-1, int(row["source_group"])-1] = float(row["p0_outgoing_sum"])
    np.testing.assert_allclose(old[1], reference, rtol=5e-14, atol=0, equal_nan=False)
    path = checked(ART/"d4a-material-saved-comparison-20261003", "comparison.csv", "result.sha256", identities)
    seen = []
    with path.open() as stream:
        for row in csv.DictReader(stream):
            if row["scope"] == "macro" and row["field"] == "P0_COLUMN_SUM":
                mix = ((int(row["fuel_temperature_C"])-650)//100)*6 + int(row["mixture"])-1
                seen.append(mix)
                delta = new[1, mix] - old[1, mix]
                np.testing.assert_allclose(abs(delta).max(), float(row["delta_max_abs"]), rtol=1e-9)
                np.testing.assert_allclose(abs(delta).sum(), float(row["delta_abs_sum"]), rtol=1e-9)
    np.testing.assert_array_equal(sorted(seen), np.arange(18))
    return float(np.max(abs(old[1]-reference)))


def main():
    ids = {}
    track, axial, macro = [checked(OBS, name, "observables.sha256", ids)
                           for name in ("initial_axial_track.xsm", "closed_axial.xsm", "initial_axial_macrolib.xsm")]
    nr = runpy.run_path(str(NATIVE))
    old, old_angular, energy = native_tables(macro, nr["scatter"])
    new = []
    new_angular = []
    for temperature in (650, 750, 850):
        path = checked(CAND, f"material{temperature}/macro.ascii", "result.sha256", ids)
        parsed = nr["macro"](path.read_bytes(), NG, 6)
        np.testing.assert_array_equal(np.asarray(parsed["root"]["ENERGY"], dtype="f4"), energy)
        np.testing.assert_array_equal(parsed["root"]["STATE-VECTOR"][:4], [NG, 6, 3, 32])
        tables, checks = material_tables(parsed, nr["scatter"])
        new.append(tables)
        new_angular.extend(checks)
        del parsed
    new = np.concatenate(new, axis=1)
    column_error = check_scattering_columns(old, new, ids)
    region_weight, mats = field_weights(axial, track)
    weight = np.array([np.bincount(mats, weights=row, minlength=18) for row in region_weight]).T
    # Independently replay all 25 fuel regions in all three physical zones.
    old_region = (old[2][mats].T * region_weight).sum(axis=0).reshape(132, 3, 4).sum(axis=2)
    archived = np.zeros((132, 3))
    with checked(PINS, "region_rates.csv", "result.sha256", ids).open() as stream:
        for row in csv.DictReader(stream):
            archived[int(row["radial_region"])-1, int(row["floor"])-1] = float(row["nu_fission_rate"])
    np.testing.assert_allclose(old_region, archived, rtol=2e-13, atol=0)
    reference_f = archived.sum()
    before, after = old*weight, new*weight
    np.testing.assert_allclose(before[2].sum(), reference_f, rtol=2e-13)
    delta = (new-old) * weight
    original = summarize(before.sum(axis=(1, 2)))
    candidate = summarize(after.sum(axis=(1, 2)))
    change = summarize(delta.sum(axis=(1, 2)))
    np.testing.assert_allclose(list(change.values()), [candidate[k]-v for k, v in original.items()],
                               rtol=1e-8, atol=1e-13)
    result = dict(scope="CLOSED/9 scalar flux held fixed; raw NTOT0, signed P0 production and sum of nu-fission "
                        "components. No flux, angular moments, leakage feedback, adjoint or eigenvalue update.",
                  axes="Groups 1-370 in descending energy. Outgoing P0 summed for each fixed source group. "
                       "Material numbers 1-6 in each of three physical zones.",
                  inputs_sha256=ids, old_75_region_max_abs_rate_difference=float(abs(old_region-archived).max()),
                  old_6660_p0_columns_max_abs_difference=column_error, checked_candidate_p0_delta_summaries=18,
                  raw_legendre_checks=dict(temperatures_c=[650, 750, 850], old=old_angular, candidate=new_angular,
                      convention="SCAT00,01,02 are the integral moments of P0,P1,P2. The (2l+1)/2 "
                                 "angular reconstruction factor is separate. For S0>0 a nonnegative kernel "
                                 "requires abs(S1)<=S0 and (S1/S0)^2<=(1+2*S2/S0)/3<=1."),
                  old=original, candidate=candidate, candidate_minus_old=change,
                  delta_percent_of_old_observable={k:100*v/original[k] for k,v in change.items()},
                  delta_percent_of_old_total_nu_fission={k:100*v/reference_f for k,v in change.items()},
                  by_zone_delta=[summarize(zone.sum(axis=(1, 2))) for zone in np.split(delta, 3, axis=1)],
                  by_material_delta=[summarize(zone.sum(axis=(1, 2))) for zone in np.split(delta, 18, axis=1)],
                  steel_groups_25_26_delta=summarize(delta[:, [1,5,7,11,13,17], 24:26].sum(axis=(1, 2))))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(OUT, json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
