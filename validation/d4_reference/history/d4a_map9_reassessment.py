"""Read the D4-A CLOSED/9 state and CE reference to compare losses, shape and angular source."""

import csv
import json

import h5py
import numpy as np

from d4a_frozen_material_rates import (
    ART, NG, OBS, PINS, _open_xsm, array, checked, list_handles, write_atomically,
)


CE = ART / "d4a-corrected-ce-production-20260923"
CURRENT = ART / "d4a-mesh12-map9-current-diagnostic-20260929"
OUTPUT = ART / "d4a-map9-reassessment-20261121"


def source_moments(flux, track, macro):
    with _open_xsm(track) as x:
        key = array(x, x.root, "KEYFLX$ANIS", 1).reshape(3, -1) - 1
        mat = array(x, x.root, "MATCOD", 1) - 1
        np.testing.assert_array_equal(np.sort(key.ravel()), np.arange(132*12*3))
    with _open_xsm(flux) as x:
        k = np.frombuffer(x.record(x.root, "SPOT-KEFF64", 2, 4), "<f8").item()
        fields = []
        for name, dtype in (("FLUX64", "<f8"), ("SOUR", "<f4")):
            vectors = list_handles(x, x.root, name, NG)
            fields.append(np.array([np.frombuffer(x.read(off, n), dtype)[key]
                                    for off, n, _ in vectors]))
    phi, actual = fields
    report = {}
    with _open_xsm(macro) as x:
        materials = [np.flatnonzero(mat == m) for m in range(18)]
        groups = [x.directory(off) for off, _, _ in list_handles(x, x.root, "GROUP", NG)]
        for order in (1, 2):
            suffix = f"{order:02d}"
            expected = np.zeros((NG, mat.size))
            count = 0
            for g, row in enumerate(groups):
                ns, hi, start = [array(x, row, key + suffix, 1) for key in ("NJJS", "IJJS", "IPOS")]
                scat = array(x, row, "SCAT" + suffix, 2)
                for m, bins in enumerate(materials):
                    senders = hi[m] - 1 - np.arange(ns[m])
                    coeff = scat[start[m]-1:start[m]-1+ns[m]].astype(float)
                    use = (senders != g) & (coeff != 0)
                    if use.any():
                        count += int(use.sum())
                        expected[g, bins] = coeff[use] @ phi[senders[use], order][:, bins]
            native = actual[:, order].astype(float)
            record = dict(nonzero_offgroup_coefficients=count,
                          native_nonzero_source_entries=int(np.count_nonzero(native)))
            if count:
                scale = np.linalg.norm(expected)
                record.update(relative_l2_at_unit_factor=float(np.linalg.norm(native-expected)/scale),
                              best_factor=float(np.vdot(native, expected)/np.vdot(expected, expected)))
            elif np.any(native):
                raise ValueError("Nonzero higher-order source without cross-group coefficients")
            report[f"P{order}"] = record
    return k, report


def main():
    identities = {}
    flux, track, macro = [checked(OBS, name, "observables.sha256", identities) for name in
                          ("closed_axial.xsm", "initial_axial_track.xsm", "initial_axial_macrolib.xsm")]
    k, sources = source_moments(flux, track, macro)
    pins = np.full((3, 217), np.nan)
    with checked(PINS, "pin_rates.csv", "result.sha256", identities).open() as stream:
        for row in csv.DictReader(stream):
            ix = int(row["floor"])-1, int(row["pin_index"])
            if np.isfinite(pins[ix]):
                raise ValueError("Duplicate SPOT pin")
            pins[ix] = float(row["nu_fission_rate"])
    reference = json.loads(checked(CE, "reference_result.json", "result_receipt.sha256", identities).read_text())
    with h5py.File(checked(CE, "statepoint.300.h5", "result_receipt.sha256", identities)) as h:
        k_ce, k_sd = h["k_combined"][()]
        n = int(h["n_realizations"][()])
        leakage_ce = h["global_tallies"][3, 1] / n
        tally = h["tallies/tally 1"]
        np.testing.assert_array_equal(tally["score_bins"][()], [b"nu-fission"])
        cells = h["tallies/filters/filter 1/bins"][()]
        rates = dict(zip(cells, tally["results"][:, 0, 0], strict=True))
    ce_pins = np.full_like(pins, np.nan)
    for row in reference["bins"]:
        ce_pins[row["floor"]-1, row["pin_index"]] = rates[row["fuel_cell_id"]]
    if not (np.isfinite([pins, ce_pins]).all() and min(pins.min(), ce_pins.min()) > 0):
        raise ValueError("Missing or nonpositive fuel tally")
    fission = pins.sum()
    spot_share, ce_share = pins/fission, ce_pins/ce_pins.sum()
    spot_zone, ce_zone = spot_share.sum(axis=1), ce_share.sum(axis=1)
    errors = 100*(spot_share/ce_share-1)
    local = 100*((spot_share/spot_zone[:, None])/(ce_share/ce_zone[:, None])-1)
    with checked(CURRENT, "current.csv", "result.sha256", identities).open() as stream:
        rows = list(csv.DictReader(stream))
    ends = [-sum(float(r["low_current"]) for r in rows if r["plane"] == "1"),
            sum(float(r["high_current"]) for r in rows if r["plane"] == "3")]
    ls = k*sum(ends)/fission
    delta_rho = 1e5*(1/k_ce-1/k)
    leak_term = 1e5*(leakage_ce/k_ce-ls/k)
    other = 1e5*((1-leakage_ce)/k_ce-(1-ls)/k)
    np.testing.assert_allclose(leak_term+other, delta_rho, rtol=1e-13)
    budget = dict(spot_k=k, ce_k=k_ce, ce_batches=n, ce_allowance_pcm=500+3e5*k_sd/k_ce**2,
                  reactivity_difference_pcm=delta_rho, spot_leakage_per_source=ls,
                  ce_leakage_per_source=leakage_ce, leakage_term_pcm=leak_term, remainder_pcm=other)
    worst = np.unravel_index(abs(errors).argmax(), errors.shape)
    shape = dict(spot_zone_fractions=spot_zone.tolist(), ce_zone_fractions=ce_zone.tolist(),
                 zone_difference_pp=(100*(spot_zone-ce_zone)).tolist(),
                 max_abs_error_percent=float(abs(errors).max()), worst_floor=int(worst[0])+1,
                 worst_pin_index=int(worst[1]), rms_error_percent=float(np.sqrt(np.mean(errors**2))),
                 within_zone_rms_percent=float(np.sqrt(np.mean(local**2))),
                 positive_cells_by_zone=(errors>0).sum(axis=1).tolist())
    result = dict(balance=budget, shape=shape, offgroup_source=sources, inputs=identities,
                  scope="Leakage and its complement divide the inverse-k difference algebraically. "
                        "No perturbation worth or independent absorption tally. Normalized pin ratios are descriptive.")
    OUTPUT.mkdir(exist_ok=True)
    write_atomically(OUTPUT / "comparison.json", json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
