"""Score the single D4-A white-wall continuation against the original gates."""
import argparse
import json
from pathlib import Path

from d4a_frozen_sn_scores import score
from d4a_map9_leakage import ART, FINAL, ROOT, write_atomically


def compare(work):
    gate_lines = (work / "gate.log").read_text().splitlines()
    classification, = [line.removeprefix("CLASSIFICATION=") for line in gate_lines
                       if line.startswith("CLASSIFICATION=")]
    if classification not in {"VALID_MET", "VALID_NOT_MET"}:
        raise ValueError("Incomplete outer step")
    result = score(FINAL / "initial_axial_track.xsm", work / "closed_axial.xsm", expected_sn=8)
    archived = ART / "d4a-independent-3d-20261121/final_attribution.json"
    three_d = json.loads(archived.read_text())["cases"]["96:25:4:2"]
    totals = three_d["controlled_scores"]
    reference = 100 * (totals["leak_bottom"] + totals["leak_top"])
    original = json.loads((ART / "d4a-map9-reassessment-20261121/leakage.json").read_text())
    old = 100 * sum(row["normalized_outward_current"] for row in original["spot"]["ends"].values())
    new = result["total_outward_current"] * 100
    allowance = result["vs_ce"]["allowance_pcm"]
    error = result["vs_ce"]["reactivity_difference_pcm"]
    return {
        "parent_epoch": 9, "closed_epoch": 10, "outer_steps": 1,
        "outer_classification": classification,
        "keff_before": original["spot"]["k"], "keff_after": result["k"],
        "total_leakage_percent": {"before": old, "after": new, "independent_3d": reference},
        "signed_leakage_difference_from_3d_pp": new - reference,
        "reduction_in_absolute_leakage_gap_pp": abs(old - reference) - abs(new - reference),
        "fraction_of_absolute_leakage_gap_removed": 1 - abs(new - reference) / abs(old - reference),
        "reactivity_change_pcm": result["vs_closed9"]["reactivity_difference_pcm"],
        "reactivity_minus_ce_pcm": error, "original_allowance_pcm": allowance,
        "margin_inside_ce_allowance_pcm": allowance - abs(error),
        "inside_ce_allowance_on_this_step": result["vs_ce"]["inside_k_allowance"],
        "inputs": result["inputs"],
    }


def update_document(data):
    doc_path = ROOT / "INPUTS_AND_RESULTS.md"
    doc = doc_path.read_text()
    anchor = '<a id="d4a-independent-3d"></a>'
    section_anchor = '<a id="d4a-wall-p1-step"></a>'
    if section_anchor in doc or doc.count(anchor) != 1:
        raise ValueError("Missing insertion point or already published")
    leak = data["total_leakage_percent"]
    gain = data["reduction_in_absolute_leakage_gap_pp"]
    reduction = "narrowed" if gain >= 0 else "widened"
    remaining_gap = abs(data["signed_leakage_difference_from_3d_pp"])
    gap_percent = abs(100 * data["fraction_of_absolute_leakage_gap_removed"])
    change = data["reactivity_change_pcm"]
    error = data["reactivity_minus_ce_pcm"]
    budget = data["original_allowance_pcm"]
    passed = data["inside_ce_allowance_on_this_step"]
    gate_phrase = "is within" if passed else "is still outside"
    converged = data["outer_classification"] == "VALID_MET"
    conv_status = "All three coupled residuals reached the original stopping criterion. " if converged else "This epoch did not reach the original coupled convergence criterion. The values here are measured on the first complete continuation step; the final fixed point is still undetermined. "
    short_status = 'coupled outer iteration converged' if converged else 'coupled outer iteration not yet converged'
    result_path = "validation/artifacts/d4a-wall-p1-20261121/map10"
    section = f"""{section_anchor}

### D4-A: one continuation step from epoch 9 with white side-wall first angular moment feedback

**In this epoch the total leakage through both ends went from {leak['before']:.4f}% to {leak['after']:.4f}%; the absolute gap to the 3D reference {leak['independent_3d']:.4f}% {reduction} by {abs(gain):.4f} percentage points ({gap_percent:.1f}%), with {remaining_gap:.4f} percentage points remaining.** Normalized to the original starting source, keeping all signed group-zone currents at both ends. Reactivity vs CE went from −1095.56 pcm to **{error:+.2f} pcm**, a change of **{change:+.2f} pcm** relative to epoch 9. The epoch-10 point value **{gate_phrase} the {budget:.2f} pcm gate**. {conv_status}[End currents, reactivity and gate recomputation]({result_path}/comparison.json) · [Outer-iteration receipt]({result_path}/gate.log)

Using the axial flux and radial snapshots of CLOSED/9, the original program completed the epoch-10 radial update, and then the only new term, the white-wall first angular moment term, was added to the original SN8 axial equation. The original six-face white reflection samples the inward hemisphere about the normal with a cosine law, so the mean axial direction cosine after reflection is zero. The wall term estimates the incoming axial momentum from the angular flux of the outer sodium in zone 127, updated with the solve, and returns it in pairs along the positive and negative directions; the first moment takes this loss and the zeroth-order particle balance is unchanged. The original radial data lack a wall incoming flux resolved by axial angle, so the outer-sodium mean field approximates the wall value here, and the incoming field is assumed uniform in azimuth. Full cross-sectional area 259.549 cm², outer wall perimeter 59.970 cm. The comparison keeps the original cross sections, basis, quadrature, source update and CE reference. [Wall input](validation/artifacts/d4a-wall-p1-20261121/wall_input.json) · [Solver implementation](src/SPOT1P64.f90) · [Continuation entry point](validation/d4_reference/d4a_wall_picard_step.py)

"""
    rows = doc.splitlines()
    index, = [i for i, line in enumerate(rows) if line.startswith("| D4-A assembly |")]
    rows[index] = (f"| D4-A assembly | Epoch 9 converged with the original formulation; reactivity 1095.56 pcm below CE. "
                   f"After adding only the white side-wall first angular moment feedback, one epoch-10 continuation step was completed | Total leakage "
                   f"{leak['after']:.4f}% (independent 3D {leak['independent_3d']:.4f}%). "
                   f"{error:+.2f} pcm vs CE; this epoch's point value {gate_phrase} the {budget:.2f} pcm gate, {short_status}. "
                   f"[Single-step result](#d4a-wall-p1-step) · [Epoch-9 3D attribution](#d4a-independent-3d) |")
    updated = "\n".join(rows) + ("\n" if doc.endswith("\n") else "")
    doc_path.write_text(updated.replace(anchor, section + anchor))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    result = compare(args.work)
    payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
    write_atomically(args.work / "comparison.json", payload)
    if args.publish:
        update_document(result)
    print(payload, end="")
