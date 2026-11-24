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
    reduction = "缩小" if gain >= 0 else "扩大"
    remaining_gap = abs(data["signed_leakage_difference_from_3d_pp"])
    gap_percent = abs(100 * data["fraction_of_absolute_leakage_gap_removed"])
    change = data["reactivity_change_pcm"]
    error = data["reactivity_minus_ce_pcm"]
    budget = data["original_allowance_pcm"]
    passed = data["inside_ce_allowance_on_this_step"]
    gate_phrase = "进入" if passed else "仍超出"
    converged = data["outer_classification"] == "VALID_MET"
    conv_status = "三项耦合残差均达到原停止标准。" if converged else "该轮未达到原耦合收敛标准。此处给出第一个完整续步的实测值，最终固定点仍未确定。"
    short_status = '耦合外迭代已收敛' if converged else '耦合外迭代尚未收敛'
    result_path = "validation/artifacts/d4a-wall-p1-20261121/map10"
    section = f"""{section_anchor}

### D4-A 从第 9 轮续算一次白侧壁一阶角矩反馈

**本轮两端总泄漏由 {leak['before']:.4f}% 变为 {leak['after']:.4f}%，与三维参考 {leak['independent_3d']:.4f}% 的绝对差{reduction}了 {abs(gain):.4f} 个百分点（{gap_percent:.1f}%），还差 {remaining_gap:.4f} 个百分点。** 按原有起始源归一，保留两端所有带符号群区电流。相对 CE 的反应性从 −1095.56 pcm 变为 **{error:+.2f} pcm**，相对第 9 轮改变 **{change:+.2f} pcm**。第 10 轮点值**{gate_phrase} {budget:.2f} pcm 门槛**。{conv_status}[端流、反应性和门槛复算]({result_path}/comparison.json)・[外迭代回执]({result_path}/gate.log)

使用 CLOSED/9 的轴向通量与径向快照，以原程序完成第 10 轮径向更新，再在原 SN8 轴向方程中接入唯一新增的白壁一阶角矩项。原六面白反射对法向内向半球按余弦律抽样，反射后平均轴向方向余弦为零。壁项由第 127 区外钠随求解更新的角通量估计入射轴向动量，并按正负方向成对投回，一阶矩承受该损失，零阶粒子收支不变。原径向数据缺少按轴向角度分辨的壁面入射通量，此处用外钠平均场近似壁面值，并假设入射场在方位角上均匀。全截面 259.549 cm²，外壁周长 59.970 cm。比较沿用原截面、基底、求积、源更新和 CE 参考。[壁面输入](validation/artifacts/d4a-wall-p1-20261121/wall_input.json)・[求解器实现](src/SPOT1P64.f90)・[续算入口](validation/d4_reference/d4a_wall_picard_step.py)

"""
    rows = doc.splitlines()
    index, = [i for i, line in enumerate(rows) if line.startswith("| D4-A 组件 |")]
    rows[index] = (f"| D4-A 组件 | 第 9 轮原式已收敛，反应性相对 CE 低 1095.56 pcm。"
                   f"只加白侧壁一阶角矩反馈后，完成第 10 轮单步续算 | 总泄漏 "
                   f"{leak['after']:.4f}%（独立三维 {leak['independent_3d']:.4f}%）。"
                   f"相对 CE {error:+.2f} pcm，本轮点值{gate_phrase} {budget:.2f} pcm 门槛，{short_status}。"
                   f"[单步结果](#d4a-wall-p1-step)・[第 9 轮三维归因](#d4a-independent-3d) |")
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
