"""Report the first converged D4-A wall-P1 field after the CLOSED/10 restart."""

import argparse
import json
from pathlib import Path

from d4a_frozen_sn_scores import score
from d4a_map9_leakage import ART, ROOT, write_atomically


def final_result(series):
    epoch = 11
    while True:
        work = series / f"map{epoch}"
        gate = (work / "gate.log").read_text().splitlines()
        if "SPOT-GATE COMPLETE" not in gate:
            raise ValueError(f"Incomplete convergence receipt at map {epoch}")
        if "CLASSIFICATION=VALID_MET" in gate:
            break
        if "CLASSIFICATION=VALID_NOT_MET" not in gate:
            raise ValueError(f"Unrecognized convergence receipt at map {epoch}")
        epoch += 1
    values = {line.split()[1]: float(line.split()[2]) for line in gate
              if line.startswith("SPOT-GATE ") and
              line.split()[1] in {"THRESHOLD", "RRHO", "RLEAK", "RA"}}
    threshold = values.pop("THRESHOLD")
    if threshold != 5e-7 or any(not 0 <= values[key] <= threshold for key in ("RRHO", "RLEAK", "RA")):
        raise ValueError("Final field did not meet the original coupled stopping standard")
    field = score(work / "initial_axial_track.xsm", work / "closed_axial.xsm", expected_sn=8)
    start = json.loads((series / "map10/comparison.json").read_text())
    baseline = json.loads((ART / "d4a-independent-3d-20261121/final_attribution.json").read_text())
    scores = baseline["cases"]["96:25:4:2"]["controlled_scores"]
    reference = 100 * (scores["leak_bottom"] + scores["leak_top"])
    leakage = 100 * field["total_outward_current"]
    ce = field["vs_ce"]
    execution = []
    for index in range(11, epoch + 1):
        step = series / f"map{index}"
        receipt = step / "radial_bindings.json"
        radial = json.loads(receipt.read_text()) if receipt.is_file() else {"mode": "original", "threads": 1}
        elapsed = (step / "gate.log").stat().st_mtime - (step / "prepare.log").stat().st_mtime
        execution.append({"epoch": index, "radial_mode": radial["mode"], "radial_threads": radial["threads"],
                          "elapsed_seconds": elapsed})
    return {"restart_epoch": 10, "converged_epoch": epoch,
            "coupled_residuals": values, "coupled_threshold": threshold, "keff": field["k"],
            "leakage_percent": leakage, "reference_3d_leakage_percent": reference,
            "leakage_minus_3d_pp": leakage - reference,
            "reactivity_minus_ce_pcm": ce["reactivity_difference_pcm"],
            "original_allowance_pcm": ce["allowance_pcm"],
            "inside_ce_allowance": ce["inside_k_allowance"],
            "map10_leakage_percent": start["total_leakage_percent"]["after"],
            "map10_reactivity_minus_ce_pcm": start["reactivity_minus_ce_pcm"],
            "execution": execution,
            "inputs": field["inputs"]}


def publish(series, result):
    path = ROOT / "INPUTS_AND_RESULTS.md"
    doc = path.read_text()
    parent = '<a id="d4a-wall-p1-step"></a>'
    anchor = '<a id="d4a-wall-p1-converged"></a>'
    epoch = result["converged_epoch"]
    evidence = (series / f"map{epoch}").relative_to(ROOT)
    residuals = result["coupled_residuals"]
    gap = result["leakage_minus_3d_pp"]
    verdict = "within" if result["inside_ce_allowance"] else "outside"
    bound = "" if result["inside_ce_allowance"] else ""
    verdict_text = f"{verdict} the original {result['original_allowance_pcm']:.2f} pcm gate{bound}"
    speed = ""
    optimized = [run for run in result["execution"] if run["radial_mode"] == "cached"]
    if optimized:
        first = optimized[0]
        prior = result["execution"][result["execution"].index(first) - 1]
        threads = max(run["radial_threads"] for run in optimized)
        speed = (f"From epoch {first['epoch']} on, the radial solve reuses the fixed track responses of the three temperature zones. Source and leakage are still updated every epoch, "
                 f"and before each energy group exits its iteration the original track-by-track solver re-checks the residual. Only the radial track sweep may use up to {threads} threads; "
                 f"axial and matrix operations stay single-threaded. Epochs {prior['epoch']} and {first['epoch']} took "
                 f"{prior['elapsed_seconds']/60:.1f} and {first['elapsed_seconds']/60:.1f} minutes, respectively, from preparation to closure. "
                 f"[Radial run record]({series.relative_to(ROOT)}/map{first['epoch']}/radial_bindings.json)\n\n")
        if threads > 1:
            parity_path = series / "radial_group_sweep" / f"signed_subset_1_vs_{threads}.json"
            parity = json.loads(parity_path.read_text())
            speed += (f"In a short test on the same input, the original single-threaded and the {threads}-thread radial sweeps gave "
                      f"{parity['compared_binary64_values_per_run']:,} identical double-precision outputs, value by value, "
                      f"and the sweep time dropped to 1/{parity['original_1_over_candidate_multi']:.2f} of the original. "
                      f"[Same-input timing and output comparison]({parity_path.relative_to(ROOT)})\n\n")
    section = f"""{anchor}

### D4-A final converged result with white side-wall first angular moment feedback

Continued from the saved fields of epoch 10; epoch **{epoch}** converged by the original criterion. The epoch-10 white side-wall first angular moment feedback, cross sections, basis, mesh and source-update algorithm are kept. The three coupled residuals for reactivity, leakage and modal flux are {residuals['RRHO']:.5e}, {residuals['RLEAK']:.5e} and {residuals['RA']:.5e}, all reaching 5×10⁻⁷. [Convergence receipt]({evidence}/gate.log)

Total leakage through both ends went from {result['map10_leakage_percent']:.4f}% at epoch 10 to **{result['leakage_percent']:.4f}%**. Normalized to the starting source, the signed difference from the independent 3D reference **{result['reference_3d_leakage_percent']:.4f}%** is **{gap:+.4f} percentage points**. The final k is {result['keff']:.8f}; the reactivity deviation from continuous-energy OpenMC went from {result['map10_reactivity_minus_ce_pcm']:+.2f} pcm at epoch 10 to **{result['reactivity_minus_ce_pcm']:+.2f} pcm**, {verdict_text}. [Converged-field scores]({evidence}/comparison.json) · [Independent 3D reference](#d4a-independent-3d)

{speed}"""
    row = (f"| D4-A assembly | Epoch-10 white side-wall first angular moment feedback kept; epoch {epoch} converged by the original criterion | "
           f"Total leakage {result['leakage_percent']:.4f}%, {gap:+.4f} percentage points from the independent 3D reference. "
           f"Reactivity vs CE {result['reactivity_minus_ce_pcm']:+.2f} pcm, {verdict_text}. "
           f"[Final result](#d4a-wall-p1-converged) · [3D reference](#d4a-independent-3d) |")
    if anchor in doc:
        if section in doc and row in doc.splitlines():
            return
        raise ValueError("The published results section has been edited")
    old_row, = [line for line in doc.splitlines() if line.startswith("| D4-A assembly |")]
    if doc.count(parent) != 1:
        raise ValueError("Cannot locate the D4-A results section")
    write_atomically(path, doc.replace(old_row, row, 1).replace(parent, section + parent, 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("series", nargs="?", type=Path, default=ART / "d4a-wall-p1-20261121")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    series = args.series.resolve()
    data = final_result(series)
    payload = json.dumps(data, indent=2, allow_nan=False) + "\n"
    write_atomically(series / f"map{data['converged_epoch']}/comparison.json", payload)
    if args.publish:
        publish(series, data)
    print(payload, end="")
