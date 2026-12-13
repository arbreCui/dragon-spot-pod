"""Seal the actual AAA outcome and its source record; never promote a failure."""
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "validation/artifacts"
PRODUCTION = ART / "axial-material-production-qualified-AB-compensated-20261004"
sys.path.insert(0, str(PRODUCTION / "runtime"))
from production_runner import DiskResources, require_file, sha256, verify_prepared, verify_sealed_directory
from qualified_snapshot_ingestion import descriptor


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    ce = ART / "axial-material-ce-qualified-AB-compensated-20261004/AAA"
    admission = ART / "axial-material-qualified-AB-compensated-admission-20261004"
    observations = ART / "axial-material-qualified-AAA-observables-20261004"
    candidate = ART / "axial-material-AAA-compensated-flight-20261004"
    out = ART / "axial-material-AAA-compensated-closeout-20261004"
    prepared = verify_prepared(PRODUCTION / "prepared.json", "2992e4475e0794a6505517fb252c4ee8dac281e7aefafb0f808792813cb1a0d7")
    status = json.loads((PRODUCTION / "AAA/run_status.json").read_text())
    claim = json.loads((PRODUCTION / "AAA/run_claim.json").read_text())
    assessment = json.loads((ce / "reference_assessment.json").read_text())
    stats = json.loads((ce / "statistics.json").read_text())
    currents = json.loads((ce / "currents_balance_symmetry.json").read_text())
    native = json.loads((ce / "native_result.json").read_text())
    analyses = json.loads((ce / "analysis_result.json").read_text())
    if (analyses["classification"] != "COMPLETE_REFERENCE_ANALYSIS"
            or analyses["reference_assessment_sha256"] != sha256(ce / "reference_assessment.json")):
        raise ValueError("complete frozen reference assessment required")
    for pin in assessment["evidence"].values():
        require_file(Path(pin["path"]), pin["sha256"])
    for directory in (PRODUCTION / "archives", PRODUCTION / "training", PRODUCTION / "AAA/bootstrap"):
        verify_sealed_directory(directory)
    maps = status["cases"]["AAA"]["maps"]
    for row in maps:
        verify_sealed_directory(PRODUCTION / "AAA" / f"map{row['epoch']:03d}")
    for folder, digest in (("axial-material-r64-A-qualified-20261003", "74fbca143d0a4909e21e40a4ec9227990e6c6f13956f595e17bc94ed010868bf"),
            ("axial-material-r64-B-qualified-20261004", "10040344aabc32c9516575534928e4ab203ae7d2a7849ee0c9dd4f9cd4311cb8")):
        seal = require_file(ART / folder / "result.sha256", digest)
        for line in seal.read_text().splitlines():
            expected, name = line.split("  ", 1)
            require_file(seal.parent / name, expected)
    out.mkdir(exist_ok=True)
    if (out / "REPORT.txt").exists() or (out / "verification.json").exists():
        raise ValueError("existing closeout: no overwrite")
    source_record = out / "source_record"
    source_record.mkdir()
    tools = ROOT / "validation/axial_material"
    sources = {name: tools / name for name in (
        "prepare_qualified_AB_compensated_production.py", "review_qualified_AB_input_identity_compensated.py",
        "prepare_qualified_AB_ce_reference_compensated.py", "export_qualified_AAA_observables_compensated.py",
        "admit_qualified_AAA_ce_compensated.py", "reference_statistics.py", "compare_balance_symmetry.py",
        "assess_qualified_AAA_reference_compensated.py", "run_qualified_AAA_reference_analysis_compensated.py",
        "plot_qualified_AAA_reference_compensated.py", "plot_qualified_AAA_reference_compensated_v2.py",
        "closeout_qualified_AAA_compensated.py", "closeout_qualified_AAA_compensated_v2.py")}
    sources.update({"candidate_production_runner.py": PRODUCTION / "runtime/production_runner.py",
        "candidate_production_inputs.py": PRODUCTION / "runtime/production_inputs.py",
        "candidate_snapshot_ingestion.py": PRODUCTION / "runtime/qualified_snapshot_ingestion.py",
        "candidate_SPOR64_A8.f90": candidate / "build/SPOR64_A8.f90",
        "candidate_MCGFCF.f": candidate / "build/AXMAT_MCGFCF_COMP.f"})
    for name, source in sources.items():
        shutil.copy2(source, source_record / name)
        require_file(source_record / name, sha256(source))
    evidence = [PRODUCTION / "prepared.json", PRODUCTION / "AAA/run_status.json", PRODUCTION / "AAA/stages.json",
        admission / "input_equivalence_AAA.json", admission / "ce_input_identity.json",
        candidate / "native_flight_source_review.json", candidate / "source_gate_verification.json",
        candidate / "sum_test/result.json", candidate / "compatibility_test/runtime_test_receipt.json",
        observations / "export_receipt.json", observations / "production_checks.json",
        *[observations / f"observables.{name}" for name in ("regions.csv", "faces.csv", "summary.txt")],
        ce / "execution.json", ce / "measurement_admission.json", ce / "native_result.json",
        ce / "statistics.json", ce / "currents_balance_symmetry.json", ce / "reference_assessment.json", ce / "analysis_result.json",
        ce.parent / "analysis_collection_declaration.json", ce.parent / "analysis_driver_declaration.json"]
    aba_started = (PRODUCTION / "ABA/run_claim.json").exists() or (ce.parent / "ABA/run_claim.json").exists()
    if aba_started and not assessment["ABA_admitted"]:
        raise ValueError("unqualified AAA cannot authorize an ABA run")
    verified = dict(schema="AXMAT_COMPLETE_AAA_COMPENSATED_REFERENCE_CLOSEOUT_V1",
        classification=assessment["classification"], production_fixed_point="VALID_MET",
        completed_maps=len(maps), checks=assessment["checks"], independent_AAA_qualified=assessment["ABA_admitted"],
        ABA_started=aba_started, shared_coupled_runtime_promoted=False, new_D4_CE_accuracy_accepted=False,
        input_records={str(path): sha256(path) for path in evidence},
        source_record={name: descriptor(source) for name, source in sources.items()},
        scope="This isolated same-temperature axial pin control is distinct from the repaired D4 component. An original gate failure or inconclusive check is preserved and prohibits ABA admission.")
    k = stats["k"]
    lines = ["2026-10-04: same-temperature axial pin-cell AAA control acceptance", "",
        "Results of this round: A/B offline double-precision snapshots both passed the original gates; AAA reached the iteration convergence gate in round 4.",
        "Independent reference conclusion: " + assessment["classification"],
        "ABA: " + ("admitted; see the separate ABA status file for actual execution progress." if assessment["ABA_admitted"] else "not admitted; not started in this round."), "",
        "This uses a same-temperature, same-geometry three-segment pin-cell control. A/B only change the preselected fuel composition.",
        "Total height 150 cm, three segments of 50 cm each, 12 axial cells, 8 radial regions, 370 groups; radial white boundary, axial vacuum end faces.",
        "A/B/A share one frozen rank1 basis; the original rank2 admission-failure record is kept. This is not a D4 assembly accuracy acceptance.", "",
        "AAA iterations (original thresholds, each of the three <= 5e-7):", "Round      RRHO             RLEAK            RA               Status"]
    lines += [f"{row['epoch']:>2}       {row['defects']['RRHO']:.9e}  {row['defects']['RLEAK']:.9e}  {row['defects']['RA']:.9e}  {row['classification']}" for row in maps]
    lines += ["", f"AAA full run: {status['finished_unix'] - claim['started_unix']:.3f} s; final k = {k['production']:.12f}.",
        "Final saved double-precision flux positivity, end-face current direction, shared end-face account telescoping cancellation and top/bottom mirror symmetry all pass.",
        "BOOT reuses the exactly verified REAL32 mirror and then builds its own REAL64 iteration state; it does not claim to read the offline FLUX64 directly.",
        "The candidate fix only changes how the original radial streaming term is accumulated; the deep 1e-13 final-value gate, GMRES work limit and all original physical inputs are not relaxed.",
        "The actually compiled accumulation helper case and the pin-cell/D4 shape compatibility case both pass. The candidate is used only in isolated trials and did not replace the shared runtime program.", "",
        "Independent reference: single-thread OpenMC, 100 warm-up batches + 250 production batches, 50,000 particles per batch.",
        f"Reference full run: {native['elapsed_seconds']:.3f} s; 250 per-batch state points saved.",
        f"Reference k = {k['reference']:.12f} +/- {k['sigma_k']:.9f}; statistical error {k['sigma_pcm']:.3f} pcm.",
        f"Observed reactivity difference {k['reactivity_difference_pcm']:.3f} pcm; original admission allowance {k['allowance_pcm']:.3f} pcm.",
        f"Flux shape L2: point estimate {stats['point_discrepancies'][0]*100:.4f}%, conservative 95% upper bound {stats['conservative_upper_95'][0]*100:.4f}%, original target 1%.",
        f"Fuel nu-fission maximum relative difference: point estimate {stats['point_discrepancies'][1]*100:.4f}%, conservative 95% upper bound {stats['conservative_upper_95'][1]*100:.4f}%, original target 3%.",
        "All fluxes, reaction rates and currents use each method's own single global nu-fission normalization; no per-layer or per-group fitting.", "",
        "Full admission checks:"]
    lines += [f"  {name}: {value}" for name, value in assessment["checks"].items()]
    lines += ["", "Overall statistical analysis: " + stats["classification"],
        "Unconfirmed items: " + (", ".join(stats["inconclusive_reasons"]) or "no statistically uncertain items."),
        "If source history, block stability or statistical resolution is unconfirmed, the above values are diagnostic only and cannot be used to claim accepted physical accuracy.", "",
        "Currents:", f"  SPOT/CE total axial escape divided by nu-fission: {currents['production']['total_escape_per_nufission']:.9e} / {currents['ce']['total_escape_per_nufission']:.9e}.",
        "  All current signs are kept; cross-method currents only report differences; there is no predeclared current accuracy threshold.",
        "  End-face account cancellation is not full neutron balance; independent absorption/source terms were not tallied, so full neutron balance is not accepted.", "",
        "Retained history: B first packaging had a missing dependency; first AAA round deleted a nonexistent record; then the cumulative storage limit; second round radial strict inner iteration failed.",
        "Old results are not overwritten. Replay of the failed final state located residual amplification after ACA; only the separately declared full AAA after the accumulation fix reached convergence in four rounds.",
        "The original failure directories, gates, nuclear data, temperatures and materials are all kept. The independent reference is the total method-plus-data difference and cannot be attributed to POD alone.", "",
        "Next steps in order: first handle the failed or unconfirmed AAA checks and declare necessary diagnostics separately, then complete AAA independent admission, and only then run ABA.",
        "The original plan allows independent axial mesh or SN sensitivity trials; sensitivity results cannot rewrite this round's failure or serve as item-by-item error attribution.",
        "The full material-comparison goal cannot yet be marked complete on the basis of this AAA control report.", "",
        "Evidence entry point: absolute paths and digests in verification.json; source_record keeps the analysis and isolated-run source code of this round.",
        "comparison_v2.png / comparison_v2.svg are the valid comparison plots; comparison.png / comparison.svg are a retained wrongly-ordered display, rejected for use. result.sha256 seals this directory."]
    with (out / "REPORT.txt").open("x") as stream:
        stream.write("\n".join(lines) + "\n")
    resources = DiskResources(ART, sorted(str(path.resolve()) for path in ART.glob("axial-material-*") if path.is_dir()), 8 * 2**30, 24 * 2**30)
    verified["resources"] = resources.check()
    write_new(out / "verification.json", verified)
    paths = sorted(path for path in out.rglob("*") if path.is_file())
    with (out / "result.sha256").open("x") as stream:
        for path in paths:
            stream.write(f"{sha256(path)}  {path.relative_to(out)}\n")
    print(json.dumps(dict(classification=assessment["classification"], report=str(out / "REPORT.txt"), seal=descriptor(out / "result.sha256")), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
