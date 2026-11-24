"""Verify the completed OpenMC momentum run against its archived prefix and publish the comparison."""

import argparse
import json
import os
import tempfile
from pathlib import Path
from xml.etree import ElementTree

import h5py
import numpy as np

from aaa_shared_momentum_compare import (
    AFTER, BEFORE, COMPONENTS, J, JVOL, K, MATERIAL, NU, PHI, RUN, WIDTH, mc_profile,
)
from reference_statistics import digest

PROJECT = Path(__file__).resolve().parents[2]
HEADING = "### 同模型三维补测的逐层轴向动量收支"
ANCHOR = "### 给定局部通量时"
NAMES = dict(face_to_layer="面与邻层的电流比", moment_gradient="二阶角矩梯度",
             material="材料碰撞", white_wall="白壁动量交换", balance_residual="收支余项")
ATOL, RTOL = 3e-12, 2e-13


def load(path):
    return json.loads(path.read_text())


def same(first, second, label):
    first, second = np.asarray(first), np.asarray(second)
    if first.shape != second.shape or not np.all(np.isfinite(first)) or not np.all(np.isfinite(second)):
        raise ValueError(f"Invalid shape or nonfinite scores for {label}")
    np.testing.assert_allclose(first, second, rtol=RTOL, atol=ATOL, err_msg=label)
    return float(np.max(np.abs(first - second)))


def xml_tree(node):
    return node.tag, sorted(node.attrib.items()), (node.text or "").strip(), [xml_tree(ch) for ch in node]


def statepoints(directory):
    files = {}
    for path in directory.glob("statepoint.*.h5"):
        batch = int(path.name.split(".")[1])
        if batch in files:
            raise ValueError(f"Duplicate statepoint for batch {batch} in {directory}")
        files[batch] = path
    return files


def verify(run, original, comparison):
    receipt = load(run / "native_exit.json")
    if receipt["returncode"] != 0:
        raise ValueError("The native run has not exited successfully")
    old_hash = load(original / "prepared.json")["input_sha256"]
    prepared = load(run / "prepared.json")
    if (receipt["prepared_sha256"] != digest(run / "prepared.json") or receipt["threads"] != 1 or
            receipt["driver_sha256"] != digest(run / "momentum_native") or
            receipt["driver_sha256"] != prepared["driver_sha256"] or
            prepared["driver_source_sha256"] != digest(Path(__file__).with_name("aaa_shared_momentum_native.cpp")) or
            prepared["library_sha256"] != load(original / "native_group_check.json")["shared_library_sha256"] or
            prepared["reference_input_sha256"] != old_hash):
        raise ValueError("The run identity differs from the prepared model or original OpenMC library")
    for name, value in old_hash.items():
        if digest(original / name) != value or digest(run / name) != prepared["input_sha256"][name]:
            raise ValueError(f"Model file differs from its receipt: {name}")
    for name in ("mgxs.h5", "materials.xml", "geometry.xml"):
        if digest(run / name) != old_hash[name]:
            raise ValueError(f"New and archived physical input differ: {name}")
    settings = ElementTree.parse(run / "settings.xml").getroot()
    frozen = ElementTree.parse(original / "settings.xml").getroot()

    def physics(root):
        return {el.tag: xml_tree(el) for el in root
                if el.tag not in ("batches", "state_point", "source_point", "verbosity", "output")}

    if physics(settings) != physics(frozen):
        raise ValueError("New and archived physical settings differ")
    inactive, last = (int(settings.findtext(key)) for key in ("inactive", "batches"))
    count = last - inactive
    if count < 200 or any(m != count for m in (
            comparison["active_batches"], receipt["active_batches"], prepared["active_batches"],
    )):
        raise ValueError("Incomplete active-batch sample")

    header = ["#batch"]
    for group, size in (("K", 13), ("M", 12), ("Wbefore", 12), ("Wafter", 12), ("J", 13), ("Phi", 12)):
        header.extend(f"{group}{i}" for i in range(size))
    header.extend(["nu", *(f"Jvol{i}" for i in range(12))])
    path = run / "batches.tsv"
    with path.open() as handle:
        if handle.readline().split() != header:
            raise ValueError("Unexpected batch column labels or order")
        raw = np.loadtxt(handle, ndmin=2)
    if raw.shape != (count, len(header)) or not np.all(np.isfinite(raw)):
        raise ValueError("Missing or invalid active batch")
    np.testing.assert_array_equal(raw[:, 0], np.arange(inactive + 1, last + 1))
    rows = raw[:, 1:]
    for name in ("batches.tsv", "settings.xml"):
        if comparison["input_sha256"][name] != digest(run / name):
            raise ValueError(f"The comparison and this run use different {name}")
    for key, values in mc_profile(rows.mean(axis=0)).items():
        same(values, comparison["openmc"][key], f"documented {key} profile")

    old_files = statepoints(original)
    final = statepoints(run)[last]
    peak = dict(J=0.0, Phi=0.0, nu=0.0)
    current_prev = np.zeros(13)
    rates_prev = np.zeros((12, 2))
    for batch, row in zip(range(inactive + 1, last + 1), rows, strict=True):
        with h5py.File(old_files[batch]) as archive:
            if archive["current_batch"][()] != batch or archive["n_realizations"][()] != batch - inactive:
                raise ValueError(f"Invalid archived statepoint for batch {batch}")
            current = archive["tallies/tally 3/results"][:, 0, 0]
            rates = archive["tallies/tally 2/results"][:, :, 0]
        delta = rates - rates_prev
        for key, measured, old in (("J", row[J], current - current_prev),
                                   ("Phi", row[PHI], delta[:, 0]), ("nu", row[NU], delta[:, 1].sum())):
            peak[key] = max(peak[key], same(measured, old, f"{key} at active batch {batch - inactive}"))
        rates_prev, current_prev = rates, current

    final_checks = {}
    with h5py.File(final) as latest, h5py.File(old_files[last]) as archive:
        if latest["n_batches"][()] != last or latest["n_realizations"][()] != count:
            raise ValueError("The statepoint does not cover the scheduled run")
        for name in ("current_batch", "n_particles", "n_inactive", "generations_per_batch", "seed",
                     "stride", "run_mode", "energy_mode", "n_realizations"):
            np.testing.assert_array_equal(latest[name][()], archive[name][()], err_msg=name)
        for name in ("k_generation", "entropy", "global_tallies", "k_combined"):
            final_checks[name] = same(latest[name][()], archive[name][()], name)
        if len(latest["k_generation"]) != last * int(settings.findtext("generations_per_batch")):
            raise ValueError("Incomplete generation history")
        for i in range(1, 5):
            key = f"tallies/tally {i}/results"
            final_checks[f"original_tally_{i}"] = same(latest[key][:], archive[key][:], key)
        face = latest["tallies/tally 5/results"][:].reshape(13, 4, 1, 2)
        volume = latest["tallies/tally 6/results"][:].reshape(12, 4, 2, 2)
        for name, col, record in (("K", K, face[:, 2, 0]), ("material", MATERIAL, volume[:, 2, 0]),
                                  ("Jvol", JVOL, volume[:, 2, 1]), ("J_Y00", J, face[:, 0, 0]),
                                  ("Phi_Y00", PHI, volume[:, 0, 1])):
            for i, expected in enumerate((rows[:, col].sum(axis=0), (rows[:, col] ** 2).sum(axis=0))):
                final_checks[name + ("_sum", "_sum_sq")[i]] = same(record[:, i], expected, name)

    measured = comparison["openmc"]
    same(np.asarray(measured["Wbefore"]) - measured["Wafter"], measured["W"], "wall difference")
    term = comparison["terms_pp"]
    same(np.sum([term[k] for k in COMPONENTS], axis=0), term["total"], "five additive components")
    candidates = [k for k in COMPONENTS[:-1] if all(
        comparison["blocks"][b]["dominance_margin_pp"][k][0] > 0 for b in ("5", "10"))]
    closed = {b: comparison["blocks"][b]["residual_joint_band"]["zero_inside_all"] for b in ("5", "10")}
    if len(candidates) > 1:
        raise ValueError("Multiple mutually exclusive dominant terms")
    return dict(active_batches=count, inactive_batches=inactive, seed=int(settings.findtext("seed")),
                particles_per_generation=int(settings.findtext("particles")),
                generations_per_batch=int(settings.findtext("generations_per_batch")),
                batch_witness_max_abs_error=peak, final_statepoint_max_abs_error=final_checks,
                absolute_tolerance=ATOL, relative_tolerance=RTOL,
                joint_balance_covers_zero=closed,
                dominant_component=candidates[0] if candidates and all(closed.values()) else None,
                sha256={f.name: digest(f) for f in (final, path, run / "native_exit.json", run / "comparison.json")},
                matching_archived_final_sha256=digest(old_files[last]))


def render(report, verified, folder):
    link = lambda name: (folder / name).as_posix()
    n = verified["active_batches"]
    terms = report["terms_pp"]
    blocks = report["blocks"]
    pairs = report["paired_depth_cm"]
    measured, spot = report["openmc"], report["spot"]
    dominant = verified["dominant_component"]
    lohi = lambda iv, i: f"[{iv[0][i]:+.2f}, {iv[1][i]:+.2f}]"
    lead = ("两种分块下，12 层同时区间均覆盖收支零点。" if all(
        verified["joint_balance_covers_zero"].values()) else "逐层收支尚未通过两种分块的联合零点检验。")
    if dominant:
        lead += f"五对内部面的主要差异来自**{NAMES[dominant]}**。"
        lead += {
            "white_wall": "按同一层内净电流比较，SPOT 白壁带走的轴向动量较少。",
            "material": "按同一层内净电流比较，SPOT 材料碰撞移除的轴向动量较少。",
            "moment_gradient": "在相同标量通量梯度下，SPOT 的二阶角矩驱动力更大。",
            "face_to_layer": "按相同层内轴向净电流比较，SPOT 的面净电流更大。",
        }[dominant]
        if dominant == "white_wall":
            model = report["spot_factors"]["white_wall"][0]
            measured_wall = report["openmc_factors"]["white_wall"][0]
            low, high = (v[0] for v in blocks["10"]["factors"]["white_wall"])
            lead += (f"以距端 12.5 cm 的第一对内面为例，将相邻层的壁面动量损失除以层内净电流，SPOT 为 "
                     f"{model:.3f} cm⁻¹，三维值为 {measured_wall:.3f} cm⁻¹（10 批分块 90% 区间 ["
                     f"{low:.3f}, {high:.3f}]），SPOT 低 "
                     f"{100 * (1 - model / measured_wall):.1f}%。两侧采用相同的白壁反射规律。"
                     "本次定位到 SPOT 的有效壁项，壁面入射角分布和径向投影各贡献多少仍待区分。")
        primary = dominant
    else:
        lead += "现有统计无法按预定条件认定同一项在五对内部面上都占主导。"
        primary = max(COMPONENTS, key=lambda k: float(np.mean(np.abs(terms[k]))))
    range_row = lambda xs: f"{min(xs):+.2f}% 至 {max(xs):+.2f}%"
    lines = [HEADING, "", f"本次补测得到的净电流／通量梯度偏差为 **{range_row(terms['total'])}**。{lead}"
             f"沿用 370 群同模型输入、种子 {verified['seed']}、{verified['inactive_batches']} 个非活跃批，单线程完成 "
             f"{n} 个有效批，每批 {verified['generations_per_batch']} 代、每代 "
             f"{verified['particles_per_generation']:,} 个源粒子。逐批面流、层通量和总 ν 裂变产生与原三维计算的同段历史一致，末态的逐代本征值、熵及四项原计分也通过核对。这 "
             f"{n} 批与原计算共享历史。[回执和同历史核验]("
             f"{link('verification.json')})", "",
             "将每对面镜像合并，按相邻整层的标量通量差计算梯度。下表中间五列为对总偏差的有符号贡献，单位为百分点，每行五项之和等于总偏差。"
             "正贡献扩大 SPOT 的净流／梯度比。最后两列是所列分量的 90% 区间。所有计分及归一化分母共同按连续 5 或 10 批重采样。",
             "",
             "| 距端 cm | 总偏差 | 面／层电流 | 角矩梯度 | 材料碰撞 | 白壁 | 收支余项 | " +
             NAMES[primary] + " 5 批区间 | 10 批区间 |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for i, z in enumerate(pairs):
        parts = [f"{terms[k][i]:+.2f}" for k in COMPONENTS]
        lines.append(" | ".join([f"| {z:g}", f"{terms['total'][i]:+.2f}%", *parts,
                                 *(lohi(blocks[b]["terms_pp"][primary], i) for b in ("5", "10"))]) + " |")
    lines.extend(["",
                  "逐层采用向上为正，驱动力 $D=-(K_{上}-K_{下})/12.5$，材料移除项为 $C$，白壁项 $W$ 用同次反射前、后的轴向动量之差。"
                  "三维三项各自计分并保留统计相关性，SPOT 壁项来自其原投影方程余额。下表各项均乘 $10^3$，按层厚及全域 ν 裂变产生归一。"
                  "每格按 SPOT／OpenMC 顺序列出。末列是 OpenMC 收支余项的 10 批分块、12 层同时 90% 区间。",
                  "", "| 高度 cm | 驱动力 D | 材料 C | 白壁 W | OpenMC 余项 D−C−W（同时区间） |",
                  "|---:|---:|---:|---:|---:|"])
    band = blocks["10"]["residual_joint_band"]["intervals"]
    for i, z in enumerate(report["z_cm"][:-1]):
        values = [f"{1000 * spot[k][i]:+.3f}／{1000 * measured[k][i]:+.3f}" for k in ("D", "C", "W")]
        lines.append(" | ".join([f"| {z:g}–{z + WIDTH:g}", *values,
                                 f"{1000 * measured['residual'][i]:+.3f} ["
                                 f"{1000 * band[0][i]:+.3f}, {1000 * band[1][i]:+.3f}]"]) + " |")
    lines.append("")
    wall = ["下端", "上端"]
    wb = ["Wbefore", "Wafter"]
    pieces = []
    for i, name in zip((0, -1), wall):
        vals = []
        for k in wb:
            low, high = (1000 * x[i] for x in blocks["10"]["openmc"][k])
            vals.append(f"{1000 * measured[k][i]:+.3f} [{low:+.3f}, {high:+.3f}]")
        pieces.append(f"{name}层为 " + "／".join(vals))
    zero_text = "，".join(f"{b} 批{'覆盖' if passed else '未覆盖'}全部 12 层"
                         for b, passed in verified["joint_balance_covers_zero"].items())
    lines.extend(["白壁反射前／后的带符号动量取同一单位，括号内为 10 批逐层区间。" + "。".join(pieces)
                  + f"。收支零点的同时检验中，{zero_text}。13 面 $K$、12 层的反射前后量、材料项及全部 "
                  + f"5／10 批区间见[逐层结果与分解]({link('comparison.json')})。该分解比较两套已求得的场。"
                  + "原 3% 燃料裂变率份额门槛仍使用原精度检验结果。", ""])
    return "\n".join(lines) + "\n"


def replace_section(original, section):
    if original.count(ANCHOR) != 1 or original.count(HEADING) > 1:
        raise ValueError("Cannot identify a unique AAA analysis section")
    end = original.index(ANCHOR)
    start = original.index(HEADING) if HEADING in original else end
    if start > end or "\n### " in original[start:end].rstrip():
        raise ValueError("Unexpected intervening documentation section")
    return original[:start] + section + original[end:]


def write_atomically(path, text):
    if path.is_file() and path.read_text() == text:
        return
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            stream.write(text)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    try:
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--document", type=Path, default=PROJECT / "INPUTS_AND_RESULTS.md")
    args = parser.parse_args()
    run, doc = args.run.resolve(), args.document.resolve()
    comparison = load(run / "comparison.json")
    verified = verify(run, run.parent / "openmc", comparison)
    section = render(comparison, verified, Path(os.path.relpath(run, doc.parent)))
    updated = replace_section(doc.read_text(), section)
    write_atomically(run / "verification.json", json.dumps(verified, indent=2, allow_nan=False) + "\n")
    write_atomically(doc, updated)


if __name__ == "__main__":
    main()

# ---------------------------------------------------------------------------
# RECONSTRUCTED SOURCE. The original aaa_shared_momentum_report.py was untracked and was deleted
# in the 2026-11-24 cleanup of validation/axial_material/. It was rebuilt
# on 2026-11-25 by hand from __pycache__/aaa_shared_momentum_report.cpython-312.pyc
# (dated 2026-11-23). Compiling it with CPython 3.12 reproduces that file's
# bytecode, constants, names, exception tables and line-number tables exactly.
# Original comments and the layout inside multi-line expressions could not be
# recovered; former comment-only lines are left blank.
