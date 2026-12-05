"""Pool independent evaluations of the identical frozen D4-A fission source."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from d4a_3d_attribution import (
    ART, LABELS, PRODUCTION_FIELDS, analyze, case_from_document, interval, sem,
)
from d4a_3d_prepare import save_json
from d4a_3d_reference_xs import file_hash


SCORES = ("k", "leak_bottom", "leak_top", "nu_lower", "nu_middle", "nu_upper", "removal")


def member_hash(archive, key):
    digest = hashlib.sha256()
    with archive.open(key+".npy") as member:
        for block in iter(lambda: member.read(1<<20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(report_paths, reports, published=None):
    first, second = reports
    if [r["phase"] for r in reports] != [1, 2]:
        raise ValueError("Expected consecutive first and second holdouts")
    for key in ("base_grids", "physical_sha256", "input_chains_sha256", "iteration_histories_per_generation",
                "histories_per_replica"):
        if first[key] != second[key]:
            raise ValueError("Different holdout inputs or history counts: "+key)
    hashes = [file_hash(path) for path in report_paths]
    field_hashes = [r["field_sha256"] for r in reports]
    if second["parent"] != {
        "first_phase_sha256": hashes[0], "first_source_fields_sha256": field_hashes[0]
    }:
        raise ValueError("Holdout source or parent receipt hash mismatch")
    grids = first["base_grids"]
    directory = report_paths[0].parent
    if published is None:
        fields = [directory/f"phase{i}_sources.npz" for i in (1, 2)]
        if [file_hash(path) for path in fields] != field_hashes:
            raise ValueError("Holdout source archive hash mismatch")
        same_source = {}
        with ZipFile(fields[0]) as f1, ZipFile(fields[1]) as f2:
            for i, grid in enumerate(grids):
                original = member_hash(f1,f"source_{i}")
                update = member_hash(f1,f"update_{i}")
                if (original != member_hash(f2,f"source_{i}") or
                        update != member_hash(f2,f"source_{i+len(grids)}")):
                    raise ValueError("Original or updated source field changed: "+grid)
                same_source[grid] = {"frozen_source_npy_sha256": original, "once_updated_source_npy_sha256": update}
    else:
        # The original full-field check bound each array from both physical archives.
        # The compact publication retains physical arrays only for the finest grid.
        same_source = published["grids"]
        i = len(grids)-1
        if list(same_source)!=grids:
            raise ValueError("Published source-grid identities differ from phase reports")
        with ZipFile(directory/"reference_source.npz") as kept:
            if set(kept.namelist()) != {f"source_{i}.npy",f"update_{i}.npy"}:
                raise ValueError("Expected only the two retained finest-grid source fields")
            chosen = dict(frozen_source_npy_sha256=member_hash(kept,f"source_{i}"),
                          once_updated_source_npy_sha256=member_hash(kept,f"update_{i}"))
            if chosen != same_source[grids[i]]:
                raise ValueError("Retained finest source fields differ from their original checksums")
    seeds = set()
    for r in reports:
        rows = r["replicas"]
        if len(rows) != r["conditional_independent_replicas"] or len(rows) < 2:
            raise ValueError("Incomplete independent holdout")
        for i, row in enumerate(rows):
            expected = int(np.random.SeedSequence([r["phase_seed"],0xd4a,r["phase"],i]).generate_state(
                1,dtype=np.uint64)[0])
            if (row["id"] != i or row["seed"] != expected or expected in seeds or
                    row["histories"] != r["histories_per_replica"]):
                raise ValueError("Invalid or repeated replicate seed, count or index")
            seeds.add(expected)
    return dict(phase_json_sha256=hashes, source_archives_sha256=field_hashes, grids=same_source,
                distinct_seed_count=len(seeds), histories_per_seed=first["histories_per_replica"],
                input_chains_sha256=first["input_chains_sha256"], physical_sha256=first["physical_sha256"])


def metric_vector(score):
    k, low, high, a, b, c, _ = score
    return np.r_[1e5/k, low+high, np.array([a,b,c])/(a+b+c)]


def fixed_case(reports, grid):
    records = [r for doc in reports for r in doc["replicas"]]
    raw = np.array([r["cases"][grid]["controlled"] for r in records])
    uncontrolled = np.array([r["cases"][grid]["raw"] for r in records])
    if raw.shape != (len(records), 7) or not np.isfinite([raw, uncontrolled]).all():
        raise ValueError("Incomplete or nonfinite scores")
    # Recompute each input's reported metrics before pooling across phases.
    for doc in reports:
        case_from_document(doc,grid)
    row = {"metrics":dict(zip(PRODUCTION_FIELDS,metric_vector(raw.mean(axis=0)),strict=True)),
           "replica_metrics":[metric_vector(v) for v in raw]}
    source = reports[0]["source_observable_uncertainty_from_chains"].get(grid)
    if source is not None and source["terminal_source_count"] != len(reports[0]["input_chains_sha256"]):
        raise ValueError("Terminal source error and checkpoint count disagree")
    doc = dict(cases={grid:row},replicas=records,source_observable_uncertainty_from_chains={grid:source})
    return case_from_document(doc,grid),raw,uncontrolled


def zone_tables():
    ce = json.loads((ART/"d4a-corrected-ce-production-20260923/reference_result.json").read_text())
    spot_path = ART/"d4a-mesh12-map9-pin-diagnostic-20260929/pin_rates.csv"
    with spot_path.open() as f:
        spot_rows = list(csv.DictReader(f))
    rates = []
    for rows, column in ((ce["bins"],"nu_fission"),(spot_rows,"nu_fission_rate")):
        cells = {(int(r["floor"]),int(r["pin_index"])):float(r[column]) for r in rows}
        if set(cells) != {(z,p) for z in (1,2,3) for p in range(217)} or len(rows)!=len(cells):
            raise ValueError("Incomplete or repeated fuel pin in archived reference")
        rates.append(np.array([sum(cells[z,p] for p in range(217)) for z in (1,2,3)]))
    return rates


def pool(report_paths, published=None):
    reports = [json.loads(p.read_text()) for p in report_paths]
    evidence = verify(report_paths,reports,published)
    base = reports[0]["base_grids"]
    ce_rate,spot_rate = zone_tables()
    result = {}
    previous = None
    for i,grid in enumerate(base):
        fixed,raw,uncontrolled = fixed_case(reports,grid)
        row = analyze(fixed,previous)
        row["paired_coarser_case"] = base[i-1] if i else None
        previous = fixed
        avg = raw.mean(axis=0)
        se = sem(raw)
        n = len(raw)
        row["controlled_scores"] = dict(zip(SCORES,avg.tolist(),strict=True))
        row["controlled_score_conditional_ci95"] = {
            name:interval(mean,err,0,n,n) for name,mean,err in zip(SCORES,avg,se,strict=True)}
        row["uncontrolled_scores"] = dict(zip(SCORES,uncontrolled.mean(axis=0).tolist(),strict=True))
        stats = row["estimands"]
        for metric in stats.values():
            np.testing.assert_allclose(metric["three_d_minus_ce"]+metric["spot_minus_three_d"],
                                       metric["spot"]-metric["ce"], atol=1e-11, rtol=0)
        rows = []
        for z in range(3):
            m = stats[LABELS[z+2]]
            np.testing.assert_allclose(
                [ce_rate[z]/ce_rate.sum(),spot_rate[z]/spot_rate.sum(),avg[z+3]/avg[3:6].sum()],
                np.array([m["ce"],m["spot"],m["independent_3d"]])/100,rtol=1e-11,atol=1e-14)
            rows.append(dict(zone=z+1,ce_archived_nu=float(ce_rate[z]),
                             spot_archived_nu=float(spot_rate[z]),three_d_controlled_nu=float(avg[z+3]),
                             three_d_raw_nu=float(row["uncontrolled_scores"][SCORES[z+3]]),
                             ce_share_percent=m["ce"],spot_share_percent=m["spot"],
                             three_d_share_percent=m["independent_3d"]))
        row["zone_observables"] = rows
        terminal = fixed.get("terminal_source")
        if terminal is not None:
            row["terminal_source_variance_components"] = terminal
            k_shape_se = avg[0]**2/1e5*terminal["estimated_SE_of_equal_chain_source_mean"][0]
            row["k_ci95_including_terminal_source_delta_method"] = interval(
                avg[0], np.hypot(se[0],k_shape_se), 0, min(n,terminal["terminal_source_count"]), n)
        first = case_from_document(reports[1],grid)
        updated = case_from_document(reports[1],grid+" updated")
        row["phase2_paired_one_update_minus_frozen"] = analyze(updated,first)["paired_fine_minus_coarse"]
        # Confirm pairing in the native analysis with independent jackknife pseudovalues.
        paired = row["phase2_paired_one_update_minus_frozen"]
        ref = reports[1]["paired_one_update_effect"][grid]
        np.testing.assert_allclose([paired[k]["point"] for k in LABELS],ref["delta_pcm_and_pp"],atol=1e-10)
        np.testing.assert_allclose([(paired[k]["ci95"][1]-paired[k]["ci95"][0])/2 for k in LABELS],
                                    ref["paired_95pct_halfwidth_pcm_and_pp"],atol=1e-9)
        result[grid] = row
    return dict(primary="Common frozen source; pooled controlled per-history scores from both phases.",
                update_scope="Paired phase-two response to one saved update; interval conditions on that update.",
                source_uncertainty_scope="Additional terminal-source component is estimated from independent "
                "chains; all combined intervals are delta-method estimates and omit finite-mesh bias.",
                zone_rate_scope="CE and SPOT use the archived 217 pin rates per zone. The 3D rates are per "
                "source neutron. Shares divide each three-zone vector by its own tally sum.",
                evidence=evidence,base_grids=base,cases=result)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path,nargs="?",help="Full phase JSON reports and matching source NPZs")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--verify-published",type=Path,metavar="DIR",
                        help="Recompute all estimates and check retained finest-grid fields in a compact publication")
    args=parser.parse_args()
    if args.verify_published:
        if args.directory or args.output:
            parser.error("--verify-published takes only the published result directory")
        archive = args.verify_published
        saved = json.loads((archive/"final_attribution.json").read_text())
        result = pool([archive/f"holdout_phase{i}.json" for i in (1,2)],saved["evidence"])
        if result != saved:
            raise ValueError("Independently recomputed result differs from the published attribution")
        print("All pooled results, paired changes, seed identities and parent receipts agree. "
              "Both retained finest-grid source fields match the original full-field verification. "
              "Other grids are checked against the archived receipts; their arrays can be regenerated.")
    else:
        if not args.directory or not args.output:
            parser.error("full pooling requires DIRECTORY and --output")
        save_json(args.output,pool([args.directory/f"phase{i}.json" for i in (1,2)]))
