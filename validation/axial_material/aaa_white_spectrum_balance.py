"""Verify each frozen-external-source solution on its signed, final regional emission."""

from contextlib import contextmanager
import csv
from hashlib import sha256
from io import BytesIO
from tempfile import TemporaryDirectory

import numpy as np

from aaa_live_white_balance import geometry_wall, independent_flight, ledger, regional_fields
from aaa_white_positive import PositiveScorer, compile_scorer
from aaa_white_return_batch import ROOT, one_grid
from aaa_white_return_binding import read_group


def peak_difference(actual, reference):
    absolute = float(np.max(np.abs(actual-reference)))
    peak = float(np.max(np.abs(reference)))
    if peak:
        return absolute / peak
    if absolute:
        raise ValueError("A zero reference has a nonzero reconstruction")
    return 0.


def projected_and_constant(field, face, terms, weak):
    basis = field["basis"][:, 0].astype(float)
    projected = ledger(field, face, terms, weak, basis)
    constant = ledger(field, face, terms, weak/basis[field["white_row"].item()-1], np.ones(8))
    errors = (projected["max_angular_row_relative"], projected["max_layer_defect_over_external"],
              abs(projected["signed_global_defect_over_external"]))
    if not all(np.isfinite(x) and x < 1e-10 for x in errors):
        raise ValueError(f"Single-group projected equation does not close: {errors}")
    return {"projected": projected, "constant_test": constant}


class SpectrumAuditor:
    """One original track inventory, two quadrature orders, and group-specific opacities."""

    def __init__(self, scorer):
        self.scorer = scorer
        with (ROOT/"group_checks.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        if [int(row["group"]) for row in rows] != list(range(1, 371)):
            raise ValueError("Response catalog must cover all 370 groups in original order")
        self.rows = rows

    def check(self, number, legacy_face, geometric_face, rollback_face, geometric_amplitude):
        group = read_group(number)
        field = group.field
        grid = one_grid(self.scorer.grid, number)
        item = self.rows[number-1]
        payload = (ROOT/item["response_path"]).read_bytes()
        digest = sha256(payload).hexdigest()
        if digest != item["response_sha256"] or item["group_signature"] != grid.group_signature:
            raise ValueError(f"G{number}: mismatched qualified port catalog")
        with np.load(BytesIO(payload), allow_pickle=False) as saved:
            if (saved["group"].item() != number or saved["group_signature"].item() != grid.group_signature
                    or saved["schema"].item() != "AAA-first-layer-directed-v1"):
                raise ValueError(f"G{number}: response grid mismatch")
            np.testing.assert_array_equal(saved["measure"], grid.measure)
            kernel = saved["kernel"]

        # Reconstruct from the actual fields. No positivity clipping of higher-moment
        # or signed radial leakage sources. Both particle and face scales sum absolute weights.
        old_cell, old_terms = regional_fields(field, legacy_face)
        _, new_terms = regional_fields(field, geometric_face)
        back_cell, back_terms = regional_fields(field, rollback_face)
        old_wall = field["white_mode"].item() * field["white_angle"]
        old_source, frozen = geometry_wall(field, grid, kernel, old_terms)
        new_source, solved = geometry_wall(field, grid, kernel, new_terms)
        np.testing.assert_array_equal(new_terms["external"], old_terms["external"])
        np.testing.assert_array_equal(back_terms["external"], old_terms["external"])

        native_amp = np.asarray(geometric_amplitude)
        if native_amp.shape != (6,48) or not np.isfinite(native_amp).all():
            raise ValueError(f"G{number}: invalid native return amplitude")
        amp_error = peak_difference(native_amp, solved["amplitude"])
        if amp_error >= 5e-12:
            raise ValueError(f"G{number}: native and independently closed amplitudes differ: {amp_error}")
        # The independent flight audit should receive the actual native wall amplitudes.
        # Compare its outgoing distribution to the separately solved geometric reference.
        native_in = grid.measure*native_amp
        actual_closed = dict(amplitude=native_amp, incoming=native_in, outgoing=solved["outgoing"])
        flight = independent_flight(number, grid, new_source, actual_closed, self.scorer)

        old_saved = field["face"][:, 0]
        back_source = (back_terms["external"]+back_terms["scatter"]-back_terms["radial"]).transpose(0, 2, 1)
        rollback = dict(legacy_face_vs_capture=peak_difference(legacy_face, old_saved),
                        rollback_face_vs_capture=peak_difference(rollback_face, old_saved),
                        rollback_scatter_vs_legacy=peak_difference(back_terms["scatter"], old_terms["scatter"]),
                        rollback_effective_source_vs_legacy=peak_difference(back_source, old_source))
        if max(rollback.values()) >= 1e-10:
            raise ValueError(f"G{number}: original wall switchback mismatch: {rollback}")

        absolute_emission = grid.volume_measure * np.abs(new_source)
        signed_source = dict(negative_samples=int(np.count_nonzero(new_source < 0)),
                             minimum=float(new_source.min()), maximum=float(new_source.max()),
                             absolute_negative_fraction=float(absolute_emission[new_source < 0].sum()
                                                              / absolute_emission.sum()))
        return dict(
            group=number, field_sha256=group.field_sha256, response_sha256=digest,
            frozen_external_sha256=sha256(field["qext"].tobytes()).hexdigest(),
            legacy=projected_and_constant(field, legacy_face, old_terms, old_wall@old_cell),
            geometric=projected_and_constant(field, geometric_face, new_terms, solved["weak_wall"]),
            rollback=projected_and_constant(field, rollback_face, back_terms, old_wall@back_cell),
            rollback_relative_to_reference_peak=rollback, independent_geometric_flights=flight,
            native_amplitude_relative_to_independent=amp_error, signed_effective_source=signed_source,
            updated_drives=dict(regional_scatter_max_change_over_old_peak=peak_difference(new_terms["scatter"],old_terms["scatter"]),
                                effective_source_max_change_over_old_peak=peak_difference(new_source,old_source),
                                amplitude_max_change_over_frozen_geometric_peak=peak_difference(solved["amplitude"],frozen["amplitude"]),
                                minimum_actual_effective_source=signed_source["minimum"],
                                compression_face_layer_relative=solved["balance_relative"]))


@contextmanager
def spectrum_scorer():
    """Reuse the verified common grid and the compiled single-threaded ray scorer."""
    with TemporaryDirectory(prefix="aaa-white-flight-") as folder:
        yield SpectrumAuditor(PositiveScorer(compile_scorer(folder)))


def summarize(checks):
    """Report the magnitudes together with their group numbers and signed values."""
    def values_at(*path):
        values = []
        for record in checks:
            value = record
            for key in path:
                value = value[key]
            if not np.isfinite(value):
                raise ValueError(f"Nonfinite balance measurement in {path}")
            values.append(float(value))
        return np.asarray(values)

    def worst(*path):
        vals = values_at(*path)
        index = int(np.argmax(np.abs(vals)))
        return dict(group=checks[index]["group"], value=vals[index].item())

    def extent(*path):
        vals = values_at(*path)
        low, high = int(np.argmin(vals)), int(np.argmax(vals))
        return dict(minimum=dict(group=checks[low]["group"], value=vals[low].item()),
                    maximum=dict(group=checks[high]["group"], value=vals[high].item()))

    tally_keys = ("max_directional_relative", "max_face_layer_relative", "particle_relative", "open_relative",
                  "birth_relative", "incoming_relative", "outgoing_order_relative", "tallies_order_relative_to_birth")
    worst_flights = {}
    for order in ("16", "32"):
        available = checks[0]["independent_geometric_flights"][order]
        worst_flights[order] = {key: worst("independent_geometric_flights", order, key)
                                for key in tally_keys if key in available}

    row_keys = ("max_angular_row_relative", "max_layer_defect_over_external", "signed_global_defect_over_external")
    projected = {state: {key: worst(state, "projected", key) for key in row_keys}
                 for state in ("legacy", "geometric", "rollback")}
    constant = {state: {key: extent(state, "constant_test", key) for key in row_keys}
                for state in ("legacy", "geometric", "rollback")}
    negative = values_at("signed_effective_source", "negative_samples")
    return dict(groups=len(checks), face_layer_count=len(checks)*6*48,
                projected_worst=projected, constant_test_ranges=constant,
                flight_worst=worst_flights,
                native_amplitude_worst=worst("native_amplitude_relative_to_independent"),
                closed_face_layer_worst=worst("updated_drives", "compression_face_layer_relative"),
                rollback_peak_difference_worst={key: worst("rollback_relative_to_reference_peak", key)
                                                for key in checks[0]["rollback_relative_to_reference_peak"]},
                updated_drives_ranges={key: extent("updated_drives", key) for key in
                                       ("regional_scatter_max_change_over_old_peak",
                                        "effective_source_max_change_over_old_peak",
                                        "amplitude_max_change_over_frozen_geometric_peak")},
                signed_effective_sources=dict(
                    groups_with_negative=int(np.count_nonzero(negative)), negative_samples=int(negative.sum()),
                    groups=[row["group"] for row in checks if row["signed_effective_source"]["negative_samples"]],
                    minimum=extent("signed_effective_source", "minimum")["minimum"],
                    worst_negative_absolute_fraction=worst("signed_effective_source", "absolute_negative_fraction")))


def audit_spectrum(output):
    """Read the saved 370-group single-group comparisons, then publish their flight and balance audit."""
    import json
    import os
    from pathlib import Path
    from tempfile import NamedTemporaryFile
    import time
    from aaa_white_spectrum import digest, load_fields

    output = Path(output).resolve()
    fields_sha = digest(output/"fields.npz")
    source_sha = digest(output/"group_inputs.csv")
    target = output/"balance.json"
    if target.exists():
        saved = json.loads(target.read_text())
        if (saved["fields_sha256"] != fields_sha or saved["group_inputs_sha256"] != source_sha or
                saved["schema"] != "AAA-frozen-source-group-balance-v1" or
                [row["group"] for row in saved["checks"]] != list(range(1,371)) or
                summarize(saved["checks"]) != saved["summary"]):
            raise ValueError("The existing conservation report does not match these native group results")
        return saved
    old, new, _, _, amp = load_fields(output)
    with (output/"group_inputs.csv").open(newline="") as stream:
        identities = list(csv.DictReader(stream))
    checks = []
    start = time.monotonic()
    with spectrum_scorer() as auditor:
        for i, row in enumerate(identities):
            # load_fields verified every old and rolled-back word against the
            # original capture; their shared face field is the lossless representation.
            n = i+1
            record = auditor.check(n, old[i], new[i], old[i], amp[i])
            if (int(row["group"]) != n or row["field_sha256"] != record["field_sha256"] or
                    row["response_sha256"] != record["response_sha256"] or
                    row["qext_sha256"] != record["frozen_external_sha256"]):
                raise ValueError(f"G{n}: audit input differs from native input")
            checks.append(record)
            if n in (1,370) or n % 25 == 0:
                print(f"Independently checked flights and balances for {n}/370 groups, "
                      f"{time.monotonic()-start:.1f} s", flush=True)
    if len(checks) != 370:
        raise ValueError("Incomplete conservation audit group coverage")
    report = dict(schema="AAA-frozen-source-group-balance-v1", fields_sha256=fields_sha,
                  group_inputs_sha256=source_sha, flight_orders=[16,32],
                  max_face_layer_threshold=5e-12, max_particle_balance_threshold=1e-10,
                  summary=summarize(checks), checks=checks)
    with NamedTemporaryFile(dir=output, prefix=".balance-", mode="w", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_text(json.dumps(report, allow_nan=False, indent=2)+"\n")
        os.replace(temporary,target)
    finally:
        temporary.unlink(missing_ok=True)
    return report


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    from aaa_white_spectrum import OUTPUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    result = audit_spectrum(args.output)
    print(result["summary"]["flight_worst"]["32"], flush=True)
