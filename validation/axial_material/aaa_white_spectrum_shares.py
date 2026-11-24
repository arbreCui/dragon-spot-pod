"""Reconstruct the 48-bin AAA nu-fission share diagnostic from independent fixed-source groups."""

import csv
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

import numpy as np

from aaa_live_white_observables import CORRECTED, reference
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


ART = CORRECTED.parents[1]
CE = ART / "axial-material-ce-qualified-AAA-white-trace-precision-specpin-20261004/AAA"
BASELINE = ART / "axial-material-qualified-AAA-rank1-monitored-input-graph-reference-20261007"


@lru_cache(maxsize=1)
def ce_inputs():
    """Use the archived ten-generation-per-batch reader, checks, mapping and bootstrap."""
    path = BASELINE / "runtime/reference_statistics.py"
    spec = spec_from_file_location("aaa_october_statistics", path)
    stats = module_from_spec(spec)
    spec.loader.exec_module(stats)
    rules = json.loads((BASELINE / "statistical_rules.json").read_text())
    if rules != stats.predeclared_rules(BASELINE / "observation_case_spec.json"):
        raise ValueError("AAA reference code, input or rules disagree with the frozen gate")
    stored = json.loads((BASELINE / "AAA/statistics.json").read_text())
    contract_path = CE / "reference_contract.json"
    csv_path = BASELINE / "observation/observables.regions.csv"
    for file in (contract_path, csv_path):
        original = [v for k, v in stored["input_identities"].items() if Path(k).name == file.name]
        if original != [stats.digest(file)]:
            raise ValueError(f"Qualified CE comparison input differs: {file.name}")
    contract = json.loads(contract_path.read_text())
    batch, k, sigma, history, files = stats.extract_statepoints(CE, contract, rules)
    identities = [(Path(f["path"]).name, f["sha256"]) for f in files]
    if identities != [(Path(f["path"]).name, f["sha256"]) for f in stored["statepoint_identities"]]:
        raise ValueError("Batch identities differ from the original October CE reference")
    mapped = stats.mapped_comparison_inputs(contract, batch["rates"], csv_path)
    if len(files) != 2000 or rules["block_lengths"] != [5, 10] or rules["fuel_fission_max_target"] != .03:
        raise ValueError("Expected the original AAA 2,000-batch 3% share gate")
    return stats, rules, stored, mapped, k, sigma, history


def nu_sigma_f(mats):
    """Recover the exporter’s REAL64 sum over all NUSIGF channels for every local material."""
    with _open_xsm(CORRECTED / "macro.xsm") as macro:
        state = np.frombuffer(macro.record(macro.root, "STATE-VECTOR", 40, 1), "<i4")
        ng, nm, nfis = int(state[0]), int(state[1]), int(state[3])
        if ng != 370 or nm != 24 or nfis <= 0:
            raise ValueError("Unexpected corrected AAA material layout")
        coefficient = np.empty((ng, *mats.shape))
        for g, entry in enumerate(list_handles(macro, macro.root, "GROUP", ng)):
            directory = macro.directory(entry[0])
            data = np.frombuffer(macro.record(directory, "NUSIGF", nm * nfis, 2), "<f4").reshape(nfis, nm)
            if not np.isfinite(data).all() or np.any(data < 0):
                raise ValueError("Invalid nu-fission channel cross sections")
            coefficient[g] = data.sum(axis=0, dtype=float)[mats]
    if np.any(coefficient[:, (0, 1, 2, 7)]) or not np.all(coefficient.sum(axis=0)[3:7] > 0):
        raise ValueError("Unexpected fissile region assignment")
    return coefficient


def integrated_rates(field, scale, volume, coefficients):
    field = np.asarray(field)
    if field.shape != (370, 48, 8) or field.dtype != np.float64 or not np.isfinite(field).all():
        raise ValueError("Expected 370 native P0 fields on the 48 by 8 grid")
    volumetric = (field.transpose(0, 2, 1) * scale) * volume
    # Match the exporter's order of accumulation over ascending energy-group indices.
    totals = np.zeros((8, 48, 2))
    for phi, coefficient in zip(volumetric, coefficients, strict=True):
        totals[..., 0] += phi
        totals[..., 1] += phi * coefficient
    return totals


def gate_result(report, integrated, regions, cells, nonpositive):
    shares = integrated[:, 1] / integrated[:, 1].sum()
    ref = np.asarray(report["reference_nufission_fraction"])
    fuel = np.flatnonzero(np.isin(regions, (4, 5, 6, 7)))
    errors = 100 * (shares[fuel] / ref[fuel] - 1)
    worst = int(fuel[np.argmax(np.abs(errors))])
    point = 100 * report["point_discrepancies"][1]
    np.testing.assert_allclose(abs(errors).max(), point, rtol=0, atol=1e-12)
    target = 100 * report["targets"][1]
    blocks = {str(row["block_length"]): dict(lower_05_percent=100 * row["lower_05"][1],
                                              upper_95_percent=100 * row["upper_95"][1])
              for row in report["block_reports"]}
    upper = 100 * report["conservative_upper_95"][1]
    reasons = list(report["inconclusive_reasons"])
    # The original projection sums nonpositive_group_flux_count across the four fine cells.
    # Its mapped_comparison_inputs rejects any nonzero count before analyzing a production CSV.
    if nonpositive:
        reasons.append("nonpositive_group_scalar_flux")
    result = dict(global_nufission=float(integrated[:, 1].sum()), point_max_percent=point,
                  worst_cell=dict(radial_region=int(regions[worst]), axial_cell=int(cells[worst]),
                                  signed_error_percent=100 * (shares[worst]/ref[worst]-1)),
                  blocks=blocks, upper_gap_pp=upper-target, point_gap_pp=point-target,
                  target_percent=target, reference_statistics_adequate=report["reference_statistics_adequate"],
                  nonpositive_group_scalar_count=int(nonpositive), inconclusive_reasons=reasons,
                  diagnostic_status="INCONCLUSIVE" if reasons else report["checks"]["nu_fission"])
    return result, shares, ref


def evaluate_shares(legacy_scalar, geometric_scalar):
    """Return fixed-source 370-group shapes, with each field's own global nu-fission denominator.

    Both inputs are native regional scalar fields indexed [group, fine axial cell, radial region],
    prior to the archived k/FISOUR scaling. No new eigenvalue is used or inferred.
    """
    k0, fisour, published_total, _, mats, _, volume, _ = reference()
    coefficient = nu_sigma_f(mats)
    stats, rules, stored, mapped, k_ce, sigma, history = ce_inputs()
    batches, volumes, regions, zones, cells, coarse_published, production_volumes = mapped
    np.testing.assert_array_equal(regions, np.repeat(np.arange(1, 9), 12))
    np.testing.assert_array_equal(cells, np.tile(np.arange(1, 13), 8))
    sampled, fields = {}, {}
    for key, field in (("legacy", legacy_scalar), ("geometric", geometric_scalar)):
        fine = integrated_rates(field, k0 / fisour, volume, coefficient)
        coarse = fine.reshape(8, 12, 4, 2).sum(axis=2).reshape(96, 2)
        if key == "legacy":
            baseline_fine = np.full_like(fine, np.nan)
            with (CORRECTED / "observables.regions.csv").open() as f:
                for row in csv.DictReader(f):
                    r, z = int(row["radial_region"])-1, int(row["axial_cell"])-1
                    baseline_fine[r, z] = float(row["integrated_flux"]), float(row["integrated_nufission"])
            np.testing.assert_allclose(fine, baseline_fine, atol=0., rtol=4e-14)
            np.testing.assert_allclose(coarse, coarse_published, atol=0., rtol=4e-14)
            np.testing.assert_allclose(coarse[:, 1].sum(), published_total, rtol=3e-14)
        # The legacy eigenvalue is used solely to satisfy the archival routine's argument list.
        # Extract only the shape, resolution and stability outputs from this fixed-source exercise.
        report = stats.analyze_batches(batches, volumes, regions, zones, cells, coarse, production_volumes,
                                       k_ce, sigma, k0, history, rules)
        if key == "legacy":
            for metric in ("point_discrepancies", "conservative_upper_95", "conservative_lower_05",
                           "reference_nufission_fraction", "reference_flux"):
                np.testing.assert_allclose(report[metric], stored[metric], rtol=2e-12, atol=1e-15)
            for actual, saved in zip(report["block_reports"], stored["block_reports"], strict=True):
                for q in ("lower_05", "upper_95"):
                    np.testing.assert_allclose(actual[q], saved[q], rtol=2e-12, atol=1e-15)
            if not report["reference_statistics_adequate"]:
                raise ValueError("Archived adequate October CE reference no longer reproduces")
        decision, fields[key], ref = gate_result(report, coarse, regions, cells, np.count_nonzero(field <= 0))
        sampled[key] = decision
    bins = []
    for i in np.flatnonzero(np.isin(regions, (4, 5, 6, 7))):
        old, new = fields["legacy"][i], fields["geometric"][i]
        bins.append(dict(radial_region=int(regions[i]), axial_cell=int(cells[i]), ce_share=ref[i],
                         legacy_share=old, geometric_share=new, share_delta_pp=100 * (new-old),
                         legacy_error_percent=100 * (old/ref[i]-1), geometric_error_percent=100 * (new/ref[i]-1),
                         relative_share_change_percent=100 * (new/old-1)))
    ends = {}
    for side, endpoint in (("bottom", 1), ("top", 12)):
        mask = (cells == endpoint) & np.isin(regions, (4, 5, 6, 7))
        old, new, ce = fields["legacy"][mask].sum(), fields["geometric"][mask].sum(), ref[mask].sum()
        ends[side] = dict(ce_share=ce, legacy_share=old, geometric_share=new, share_delta_pp=100 * (new-old),
                          relative_share_change_percent=100 * (new/old-1),
                          legacy_error_percent=100 * (old/ce-1), geometric_error_percent=100 * (new/ce-1))
    return dict(**sampled, fuel_bins=bins, end_layer_fuel=ends,
                global_nufission_change_percent=100 * (sampled["geometric"]["global_nufission"]/
                                                     sampled["legacy"]["global_nufission"]-1),
                verified_legacy_fine_cells=384, verified_october_statepoints=rules["active_batches"],
                replicates_per_block_length=rules["bootstrap_replicates"],
                reference=CE.relative_to(ART).as_posix(), rules_file=(BASELINE/"statistical_rules.json").relative_to(ART).as_posix(),
                scope="Independent fixed-source group solutions, each spectrum uses its own global nu-fission; coupled qualification not evaluated.")
