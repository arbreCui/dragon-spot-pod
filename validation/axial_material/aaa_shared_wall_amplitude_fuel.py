"""Score the fixed-source wall-amplitude control on the original AAA fuel mesh."""

import hashlib
import json

import numpy as np

from aaa_full_radial_observables import serialise
from aaa_shared_wall_amplitude_control import load as load_control_inputs, solve_arm, wall_kernels
from aaa_shared_mg_results import (
    BASELINE, FUEL, RUN, block_draws, ce_inputs, end_dict, end_scores, error,
    formal_gate, load_mg, quantiles, read_spot, shares,
)
from aaa_shared_momentum_report import write_atomically


DIRECTORY = RUN / "wall_amplitude_control"


def coarse_arm(arm, saved):
    fine = np.stack([arm["integrated_flux"], arm["integrated_nufission"]], axis=-1)
    if fine.shape != (8, 48, 2) or not np.isfinite(fine).all() or np.min(fine) < 0:
        raise ValueError("Expected finite nonnegative regional integral scores on all 48 fine layers")
    rates = fine.reshape(8, 12, 4, 2).sum(axis=2).reshape(96, 2)
    count = arm["fine_group_region_nonpositive_count"]
    if not isinstance(count, int) or not 0 <= count <= 370 * 48 * 8:
        raise ValueError("Invalid nonpositive fine group scalar count")
    # The October analyzer accepts a k for a separate test. Only its shape output
    # is retained; a fixed-external-source response has no new eigenvalue.
    return dict(rates=rates, volumes=saved["volumes"], k=saved["k"], nonpositive=count)


def shape_gate(stats, rules, reference, field):
    gate = formal_gate(stats, rules, reference, field)
    for name in ("predeclared_checks", "k", "flux_L2_percent"):
        del gate[name]
    return gate


def interval(samples, rules):
    lo, hi = quantiles(samples, rules)
    return {"q05": end_dict(lo), "q95": end_dict(hi)}


def normalization_changes(base, changed):
    old_total, new_total = base[:, 1].sum(), changed[:, 1].sum()
    inverse_total = old_total / new_total

    def split(raw_ratio):
        numerator = 50 * (raw_ratio - 1) * (1 + inverse_total)
        denominator = 50 * (inverse_total - 1) * (1 + raw_ratio)
        np.testing.assert_allclose(numerator + denominator, 100 * (raw_ratio * inverse_total - 1),
                                   rtol=1e-11, atol=2e-12)
        return {"raw_integral_relative_percent": 100 * (raw_ratio - 1),
                "raw_integral_contribution_pp": numerator,
                "global_denominator_contribution_pp": denominator}

    raw_end_ratio = (end_scores(changed) / end_scores(base)) / inverse_total
    fuel_parts = split(changed[FUEL, 1] / base[FUEL, 1])
    return dict(global_nufission_baseline=old_total, global_nufission_control=new_total,
                global_nufission_relative_percent=error(new_total, old_total),
                definition="Symmetric two-factor product split of normalized control/baseline minus one, "
                           "in percent of the baseline, separating the raw bin integral and inverse global total.",
                ends={k: end_dict(v) for k, v in split(raw_end_ratio).items()},
                fuel_bins=[dict(region=(i // 12) + 4, layer=(i % 12) + 1,
                                **{k: v[i] for k, v in fuel_parts.items()}) for i in range(48)])


def score_reference(stats, rules, reference, fields, archived_gate):
    batches, _, regions, _, cells, *_ = reference
    np.testing.assert_array_equal(np.column_stack((regions[FUEL], cells[FUEL])),
                                  [(r, z) for r in range(4, 8) for z in range(1, 13)])
    rates = batches.mean(axis=0)
    ref_end = end_scores(rates)
    ref_share = shares(rates)
    ends = {name: end_scores(field["rates"]) for name, field in fields.items()}
    fuel = {name: shares(field["rates"]) for name, field in fields.items()}
    gates = {name: shape_gate(stats, rules, reference, field) for name, field in fields.items()}
    saved = gates["saved"]
    for key in ("point_max_percent", "upper_gap_pp", "point_gap_pp"):
        np.testing.assert_allclose(saved[key], archived_gate[key], rtol=1e-11, atol=2e-12)
    if saved["diagnostic_status"] != archived_gate["diagnostic_status"]:
        raise ValueError("Frozen reference gate failed to replay")
    base = ends["baseline"]
    variants = ("control", "admissible")
    out = dict(reference_end=end_dict(ref_end), gates=gates,
               signed_end_bias_percent={n: end_dict(error(x, ref_end)) for n, x in ends.items()},
               shift_pp={n: end_dict(100 * (ends[n] - base) / ref_end) for n in variants}, blocks={},
               fuel_bins=[dict(region=int(r), layer=int(z), reference=ref_share[i],
                               signed_error_percent={n: error(x[i], ref_share[i]) for n, x in fuel.items()})
                          for i, (r, z) in enumerate(zip(regions[FUEL], cells[FUEL], strict=True))])
    for length in rules["block_lengths"]:
        draw = block_draws(stats, rules, batches, length)
        sample_end = end_scores(draw)
        sample_share = shares(draw)
        maxima = {n: np.max(np.abs(error(x, sample_share)), axis=1) for n, x in fuel.items()}
        gate_bounds = {n: quantiles(x, rules) for n, x in maxima.items()}
        for n, bounds in gate_bounds.items():
            gate_block = gates[n]["blocks"][str(length)]
            np.testing.assert_allclose(bounds, [gate_block["lower_05_percent"], gate_block["upper_95_percent"]],
                                       rtol=1e-11, atol=2e-12)
        out["blocks"][str(length)] = dict(
            signed_end_bias_percent={n: interval(error(ends[n], sample_end), rules)
                                     for n in ("baseline", *variants)},
            shift_pp={n: interval(100 * (ends[n] - base) / sample_end, rules) for n in variants},
            max_error_shift_pp_q05_q95={n: quantiles(maxima[n] - maxima["baseline"], rules)
                                        for n in variants},
        )
    return out


def score_calibration_endpoints(trace, control, saved, references):
    blocks = trace["blocks"].values()
    limits = [min(b["min_multiplier_17"][0] for b in blocks),
              max(b["max_multiplier_17"][1] for b in blocks)]
    if not limits[0] < control["multiplier"] < limits[1]:
        raise ValueError("The fitted multiplier lies outside the extrapolation envelope")
    inputs = load_control_inputs()
    for name, digest in inputs["inputs"].items():
        if digest != control["input_sha256"][name]:
            raise ValueError(f"Changed control input {name}")
    scores = []
    for multiplier in limits:
        _, wall, transform = wall_kernels(inputs["mu"], inputs["w"], multiplier)
        arm, _ = solve_arm(inputs, wall, transform, admissible=True)
        rates = coarse_arm(arm, saved)["rates"]
        fuel_share = shares(rates)
        scores.append(dict(
            multiplier=multiplier,
            max_fuel_share_bias_percent={
                name: np.max(np.abs(error(fuel_share, reference)))
                for name, reference in references.items()
            },
            end_totals={side: values["sum"] for side, values in end_dict(end_scores(rates)).items()},
            negative_incident_trace_entries=arm["angular_signs"]["wall_incident_cell_negative_count"],
        ))
    return scores


def analyze(control_path):
    payload = control_path.read_bytes()
    control = json.loads(payload)
    if control["rollback_bitwise_equal_all_groups"] is not True:
        raise ValueError("The original wall did not replay identically")
    signs = control["arms"]["admissible"]["angular_signs"]
    if any(signs[key] for key in ("outer_sodium_cell_negative_count",
                                  "nonvacuum_face_negative_count", "wall_incident_cell_negative_count")):
        raise ValueError("The realizable arm contains a negative angular field or wall trace")
    saved = read_spot(RUN / "spot")
    variants = ("control", "admissible")
    fields = {"saved": saved, **{n: coarse_arm(control["arms"][n], saved) for n in ("baseline", *variants)}}
    stats, rules, previous, mapped, k, sigma, history = ce_inputs()
    ce = (*mapped[:5], k, sigma, history)
    mg, mg_files = load_mg(RUN / "openmc", stats, rules)
    comparison_path = RUN / "comparison.json"
    archive = json.loads(comparison_path.read_text())
    trace_path = control_path.with_name("trace.json")
    if stats.digest(trace_path) != control["input_sha256"][trace_path.name]:
        raise ValueError("The calibration and control identify different wall measurements")
    fit_scores = score_calibration_endpoints(
        json.loads(trace_path.read_text()), control, saved,
        {"original_ce": shares(ce[0].mean(axis=0)), "same_model_mg": shares(mg[0].mean(axis=0))})
    if mg_files[-1]["sha256"] != archive["final_mg_statepoint_sha256"] or (
            stats.digest(RUN / "spot/observables.regions.csv") != archive["spot_observables_sha256"]):
        raise ValueError("Original MG reference or saved SPOT identity mismatch")
    ends = {n: end_scores(f["rates"]) for n, f in fields.items()}
    return dict(
        scope="Fixed external source shape response. The CE 48-bin rule is scored conditionally, "
              "without a new coupled solution or eigenvalue.",
        normalization="Each field uses its own all-region global nu-fission. Flux is the sum of "
                      "regional fuel volume integrals per 12.5 cm per global nu-fission.",
        uncertainty="Frozen 4000 block draws per length of 5 or 10 contiguous active batches, with "
                    "normalization and the 48-bin maximum recomputed in each draw. Holds the SPOT "
                    "fields and wall-amplitude coefficient fixed. The MG control uses a calibration "
                    "from a 400-batch subset of the MG reference histories.",
        verified_inputs=dict(
            control_sha256=hashlib.sha256(payload).hexdigest(), common_model_comparison_sha256=stats.digest(comparison_path),
            statistical_rules_sha256=stats.digest(BASELINE / "statistical_rules.json"),
            final_ce_sha256=previous["statepoint_identities"][-1]["sha256"],
            final_mg_sha256=mg_files[-1]["sha256"], active_batches_each=len(ce[0]),
        ),
        end_scores={n: end_dict(x) for n, x in ends.items()},
        baseline_minus_saved_end_relative_percent=end_dict(error(ends["baseline"], ends["saved"])),
        variants=dict(control="Uniform multiplier, signed sensitivity", admissible="Realizable trace control"),
        calibration_envelope_endpoints=fit_scores,
        variant_minus_baseline_end_relative_percent={n: end_dict(error(ends[n], ends["baseline"]))
                                                     for n in variants},
        normalization_changes={n: normalization_changes(fields["baseline"]["rates"], fields[n]["rates"])
                               for n in variants},
        original_ce=score_reference(stats, rules, ce, fields, archive["common_spot_vs_original_ce"]),
        same_model_mg=score_reference(stats, rules, mg, fields, archive["common_spot_vs_common_mg"]),
    )


if __name__ == "__main__":
    output = DIRECTORY / "fuel.json"
    result = analyze(DIRECTORY / "control.json")
    write_atomically(output, json.dumps(serialise(result), indent=2, allow_nan=False) + "\n")
    print(output)
