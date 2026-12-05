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
    verdict = "在" if result["inside_ce_allowance"] else "超出"
    bound = "以内" if result["inside_ce_allowance"] else ""
    verdict_text = f"{verdict}原 {result['original_allowance_pcm']:.2f} pcm 门槛{bound}"
    speed = ""
    optimized = [run for run in result["execution"] if run["radial_mode"] == "cached"]
    if optimized:
        first = optimized[0]
        prior = result["execution"][result["execution"].index(first) - 1]
        threads = max(run["radial_threads"] for run in optimized)
        speed = (f"从第 {first['epoch']} 轮起，径向求解复用三个温区的固定轨迹响应。源和泄漏仍逐轮更新，"
                 f"各群退出迭代前由原逐迹求解器复核残差。仅径向轨迹扫描可用最多 {threads} 线程，"
                 f"轴向与矩阵运算保持单线程。第 {prior['epoch']}、{first['epoch']} 轮从准备到闭合分别用时 "
                 f"{prior['elapsed_seconds']/60:.1f} 和 {first['elapsed_seconds']/60:.1f} 分钟。"
                 f"[径向运行记录]({series.relative_to(ROOT)}/map{first['epoch']}/radial_bindings.json)\n\n")
        if threads > 1:
            parity_path = series / "radial_group_sweep" / f"signed_subset_1_vs_{threads}.json"
            parity = json.loads(parity_path.read_text())
            speed += (f"同一份输入的短测中，原单线程与 {threads} 线程径向扫描的 "
                      f"{parity['compared_binary64_values_per_run']:,} 个双精度输出逐值相同，"
                      f"扫描耗时缩短至原来的 1/{parity['original_1_over_candidate_multi']:.2f}。"
                      f"[同输入计时与输出对照]({parity_path.relative_to(ROOT)})\n\n")
    section = f"""{anchor}

### D4-A 白侧壁一阶角矩反馈的最终收敛结果

从第 10 轮保存场续算，第 **{epoch}** 轮按原标准收敛。沿用第 10 轮的白侧壁一阶角矩反馈、截面、基底、网格与源更新算法。反应性、泄漏和模态通量三项耦合残差分别为 {residuals['RRHO']:.5e}、{residuals['RLEAK']:.5e}、{residuals['RA']:.5e}，均达到 5×10⁻⁷。[收敛回执]({evidence}/gate.log)

两端总泄漏由第 10 轮的 {result['map10_leakage_percent']:.4f}% 变为 **{result['leakage_percent']:.4f}%**。按起始源归一，与独立三维参考 **{result['reference_3d_leakage_percent']:.4f}%** 的有符号差为 **{gap:+.4f} 个百分点**。最终 k 为 {result['keff']:.8f}，相对连续能量 OpenMC 的反应性偏差由第 10 轮的 {result['map10_reactivity_minus_ce_pcm']:+.2f} pcm 变为 **{result['reactivity_minus_ce_pcm']:+.2f} pcm**，{verdict_text}。[收敛场计分]({evidence}/comparison.json)・[独立三维参考](#d4a-independent-3d)

{speed}"""
    row = (f"| D4-A 组件 | 沿用第 10 轮的白侧壁一阶角矩反馈，第 {epoch} 轮按原标准收敛 | "
           f"总泄漏 {result['leakage_percent']:.4f}%，相对独立三维 {gap:+.4f} 个百分点。"
           f"反应性相对 CE {result['reactivity_minus_ce_pcm']:+.2f} pcm，{verdict_text}。"
           f"[最终结果](#d4a-wall-p1-converged)・[三维参考](#d4a-independent-3d) |")
    if anchor in doc:
        if section in doc and row in doc.splitlines():
            return
        raise ValueError("The published results section has been edited")
    old_row, = [line for line in doc.splitlines() if line.startswith("| D4-A 组件 |")]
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
