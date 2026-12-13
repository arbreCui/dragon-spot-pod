# SPOT 主线说明（详细版）

更新于 2026 年 12 月 10 日。根目录的 [MAIN_LINE.md](../MAIN_LINE.md) 是英文简介；本文是复现和继续工作的详细说明：主线是什么、结果在哪、按什么顺序重跑。
文中路径都相对于仓库根目录。
它合并了 `validation/d4_reference/D4A_MAIN_LINE.md`（D4-A 秩 3 主线）和 IRENA 单组件真实轴向验证的运行步骤
（原先只在 `validation/artifacts/irena-axial-20261202/PROGRESS.md` 和脚本头注释里）。
详细的推导与历次结果仍在 `INPUTS_AND_RESULTS.md`，这里不重复。仓库里哪些目录和文档是主线、哪些是历史，见
[SPOT_doc/REPO_MAP_20261205.md](REPO_MAP_20261205.md)。

## 1. 主线一句话

**SPOT 秩 3**：每个能群的径向形状用三个固定模式 {b₁（CLOSED/20 SPOT 基底的第一模），群耦合白壁问题一阶奇（轴向流）通量的径向形状，常数}；
普通 Galerkin，配上投影到同一基底的守恒径向作用（`SPOT_D4A_RADIAL_ACTION`）和群耦合链匹配的壁面 P1 因子（`SPOT_D4A_WALL_FACTOR`）。
同一个基底文件（D4-A 生成）不改动地用于 IRENA 单组件和 IRENA-30 全堆的轴向截面。

## 2. 结果总表

| 算例 | 参考 | SPOT 秩 3 | 偏差 | 备注 |
|---|---|---:|---:|---|
| D4-A，96 层冻结径向 | CE；收敛三维 1.302596 ± 0.000120 | 1.3030429 | 相对 CE −2.5 pcm，相对三维 +26 pcm | 全秩方向参考 1.3029120（−10.2 pcm）；旧默认秩 2 −99.5 pcm |
| D4-A，12 层耦合 Picard | CE | 1.3024045 | −40.1 pcm | 12 层网格误差为主 |
| IRENA 内区组件，核心段 155 cm（LF/FI/IFP/FS/腔室，真空端） | CE ce_prod 1.06164 ± 8 pcm（种子 2：1.06162 ± 7） | 1.061625（dz 2.5） | −1 pcm（dz 1.25：+25 pcm） | 全秩 +7 pcm；所有确定论解 FI 份额 −0.31 pp、FS +0.28 pp（全秩也一样，不是 POD 截断） |
| IRENA 内区组件，截断全长 217.5 cm（加 LS/US/PNS 结构，8 区） | CE ce_trunc 1.06280 ± 7 pcm | 1.062252（dz 2.5） | −48 pcm | 全秩 −30 pcm（未完全收敛）；445 cm 全长 CE 比截断高 +17 pcm；PNS 有 7% 负通量格点 |
| IRENA-30 全堆两步法，全部棒提出（DRAGON→DONJON，SPOT 轴向截面） | CE 3D 0.88934 ± 0.00005 | 0.897883 | +1070 pcm；轴向增量 +413 pcm | 常规截面 +955 pcm，增量 +297 pcm；SPOT 轴向形状更好（RMS 1.63% 对 2.08%），k 没有改善 |
| 同上，控制棒半插 | CE 3D 0.85960 ± 0.00004 | 0.864846 | +706 pcm；棒价值误差 +365 pcm | 常规 +588 pcm，棒价值误差 +367 pcm；非燃料换成 CE 均匀化截面后，棒价值误差降到约 +150 pcm |

本文的 pcm 都是反应性差 (1/k_参考 − 1/k)×10⁵。全堆在 12 月 10 日前用的是 Δk×10⁵，两者不能混用，见第 6 节。

J 的判据（2026-12-04）：与 CE 偏差小于 100 pcm 即算成功，不再追查。D4-A 和 IRENA 单组件达到，全堆没有达到。

## 3. 环境

所有命令从仓库根目录运行，经 `script/spot-env.sh`（选 `_tools` 下的 Python 3.12 和 GNU Fortran）：

    sh script/spot-env.sh python3 -B script/check_spot_environment.py   # 环境自检，不跑输运
    sh script/spot-env.sh make spot-fast                                # 软件回归，短
    sh script/spot-env.sh make spot-evidence                            # 只读已存 D4-A 证据

运行开关全部是 opt-in：不设任何 `SPOT_*` 环境变量时，各 runtime 与生产版逐位一致。不要在共享 shell 或
AAA / A1—B2—A3 的启动脚本里设这些变量。

| 开关 | 作用 |
|---|---|
| `SPOT_POD_BASIS_FILE` | 替换 POD 试探空间（`SPOD 3`，不带 FIXB） |
| `SPOT_D4A_RADIAL_ACTION` | 守恒投影径向作用 |
| `SPOT_D4A_WALL_FACTOR` | 每（区，群）壁面因子 |
| `SPOT_D4A_WALL_P1` | 白壁 P1 几何项（`d4a-wall-p1-20261121/wall_p1.dat`，不变） |

## 4. D4-A 主线

输入在 `validation/artifacts/d4a-wall-gradient-20261128/`（IRENA 单组件和全堆也读这里的基底，不要移动）：

| 文件 | 用途 |
|---|---|
| `basis_rank3_b1_odd_const.txt` / `.npy` | `SPOT_POD_BASIS_FILE`；`.npy` 给 Python 参考和 IRENA 输入生成 |
| `basis_rank3_object.xsm` | 同一秩 3 空间的 FIXB 对象（耦合 Picard 链 `SPOD 3 FIXB`） |
| `projected_action_rank3_b1_odd_const.txt` | `SPOT_D4A_RADIAL_ACTION` |
| `wall_factor_chain_rank3_b1_odd_const_coupled.txt` | `SPOT_D4A_WALL_FACTOR` |
| `runtime_rank3/Dragon` | D4-A runtime（生产源码 + 当时的 `d4a_wall_meshscope/SPOT1P64.f90` 和 `SPOASM.f`；该内核已于 2026-12-13 并入 `src/SPOT1P64.f90`） |

重建秩 3 输入（约 20 分钟；`--verify` 与上表文件逐字节比较）：

    python3 validation/d4_reference/d4a_rank3_build.py --out DIR --verify

重建 runtime（内核默认取 `src/SPOT1P64.f90`）：

    python3 validation/d4_reference/d4a_wall_p1_build.py \
        --spoasm validation/d4_reference/d4a_wall_meshscope/SPOASM.f --output DIR

冻结径向探针（默认预设 `rank3`；`--basis fixb2` 是旧生产路径）：

    python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py 96             # 约 40 分钟，约 2.1 GB
    python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py 12 --label _x  # 约 4 分钟；k = 1.302404792906982
    python3 validation/d4_reference/d4a_probe_balance.py validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_<label>

从 CLOSED/20 起的耦合 Picard 映射：

    python3 validation/d4_reference/d4a_conserve_maps.py \
        --runtime validation/artifacts/d4a-wall-gradient-20261128/runtime_rank3/Dragon \
        --mode action --rank3 --axial-eps 5.0E-9 --first 21 --last 26

参考与检验工具：方向分辨参考 `d4a_multigroup_mesh.py`（`--rank rank2 --basis-npy …rank3…npy` 或 `--rank full`），
平衡 `d4a_multigroup_balance_pass.py`；冻结三维源比较 `d4a_frozen_source_compare.py`；三维参考
`d4a_3d_more_updates.py`、`d4a_3d_bracket_summary.py`，物理包在 `d4a-independent-3d-20261121/pack-20261129/`。
守恒径向作用的原理见 `validation/d4_reference/CONSERVATIVE_RADIAL_ACTION.md`。

## 5. IRENA 单组件真实轴向验证

### 5.1 算例

217 棒 IRENA 内区燃料组件，径向白边界，两端真空；温度全程燃料 750 °C、包壳 620 °C、钠/EM10 475 °C（同 D4-A 平面 2）。
材料与栅格函数直接复用 D4-A CE 参考（`build_d4a_ce_reference.py`）。轴向按 IGE-407 Fig. 3 / Fig. 50：

| 布局 `IRENA_LAYOUT` | 区（z, cm） |
|---|---|
| `core`（默认，155 cm，5 区） | LF 0–30 增殖 · FI 30–55 易裂变 · IFP 55–75 内增殖板 · FS 75–110 易裂变 · PL 110–155 钠腔室（仅 EM10 盒壁） |
| `trunc`（217.5 cm，8 区） | LS 0–30 · LF 30–60 · FI 60–85 · IFP 85–105 · FS 105–140 · US 140–147.5 · PL 147.5–187.5 · PNS 187.5–217.5 |
| `c3int` / `c3ext` | 全堆用的 245 cm 柱（IRENA-30 的 INT/EXT 燃料），属于第 6 节 |

快照：1 易裂变、2 增殖、3 腔室（trunc 另加 LS、US、PNS）。腔室没有裂变，其快照径向通量取自含 1e-6 MOX 痕量的格子
（SPOASM 需要正的快照通量），存档的 MICROLIB2 是无痕量的；所有快照再用 1e-12 痕量补齐成相同的裂变组分和 GROUP 记录
（SPOLIB 要求，否则 macro 失败）。

代码 `validation/irena_axial/`，输出 `validation/artifacts/irena-axial-20261202/`（下文简写 `A/`），基底
`B=validation/artifacts/d4a-wall-gradient-20261128/basis_rank3_b1_odd_const`。所有命令加前缀 `sh script/spot-env.sh`。
长任务用 `nohup` 后台跑，每步完成后更新 `A/PROGRESS.md`。

### 5.2 运行步骤（core 布局）

| # | 步骤 | 命令 | 产物 | 耗时参考 |
|---|---|---|---|---|
| 0 | runtime（任意高度/区数的秩 3 内核） | `python3 validation/d4_reference/d4a_wall_p1_build.py --spoasm validation/d4_reference/d4a_wall_meshscope/SPOASM.f --output A/runtime_irena_nz` | `A/runtime_irena_nz/Dragon/Dragon`（`build.json` 记录源码哈希） | 内核默认取 `src/SPOT1P64.f90`（2026-12-13 由 `SPOT1P64_irena.f90` 原样并入），在 D4-A 12 层探针上逐位复现 1.302404792906982 |
| 1 | CE 参考 | `python3 validation/irena_axial/irena_axial_ce.py A/ce_prod --particles 200000 --inactive 200 --batches 600` | `A/ce_prod/`（k、分区份额、1.25 cm 层 × 棒 ν 裂变） | 约 1 小时（16 线程，3780 s） |
| 2 | DRAGON 快照 | `python3 validation/irena_axial/irena_snapshots.py prepare`，然后 `run fissile`、`run fertile`、`run plenum` | `A/snap_<kind>/` | 每个约 3 小时，单线程，可并行 |
| 3 | 补齐痕量并合并 | `irena_snapshots.py pad fertile`、`pad plenum`、`combine` | `A/snapshots_padded.xsm` | 短 |
| 4 | 宏观库 | `python3 validation/irena_axial/irena_spot.py macro` | `A/macro/macro.xsm` | 短 |
| 5 | 方向径向迹响应（370 群） | `python3 validation/irena_axial/irena_tracks.py A/macro/macro.xsm A/tracks --threads 8` | `A/tracks/` | 约 11 分钟（8 线程） |
| 6 | 秩 3 opt-in 输入 | `irena_inputs.py action A/macro/macro.xsm A/tracks $B.npy A/action_rank3_d4abasis.txt`；`irena_inputs.py wall A/macro/macro.xsm A/tracks $B.npy A/snapshots_padded.xsm A/wall_rank3_d4abasis` | 作用 `.txt`；壁面因子 `.npy`/`.txt` | 作用 10 秒，壁面因子 16 分钟 |
| 7 | SPOT 求解 | `irena_spot.py run r3_d4abasis_dz2p5 --dz 2.5 --basis-txt $B.txt --action A/action_rank3_d4abasis.txt --wall A/wall_rank3_d4abasis.txt`，再 `irena_spot.py fields r3_d4abasis_dz2p5` | `A/spot_r3_d4abasis_dz2p5/`（`result.json`、`fields.npz`） | 约 42 分钟（dz 2.5） |
| 8 | 全秩参考（可选） | `irena_inputs.py wall … full A/snapshots_padded.xsm A/wall_full`；`irena_eigen.py full_dz2p5 --macro A/macro/macro.xsm --tracks A/tracks --wall-factor A/wall_full.npy --dz 2.5` | `A/eigen/full_dz2p5.json/.npz` | 全秩壁面因子 22 分钟；本征数小时，`--budget-min` 到时保存，`--start` 续算 |
| 9 | 比较 | `irena_compare.py A/ce_prod --spot r3_d4abasis_dz2p5 --eigen full_dz2p5 --out A/compare_core.json` | k 偏差（pcm）、分区份额、轴向分布、界面附近棒环形状 | 短 |

第 5 步的四个迹响应目录（`A/tracks`、`A/tracks_trunc`、`A/tracks_c3int`、`A/tracks_c3ext`）已于 2026-12-10 删除。它们只是第 6、8 步的
输入，需要重跑这两步时先用第 5 步的命令重建（实测约 11、43、18、20 分钟）；第 6 步的产物都还在，SPOT 求解不受影响。

Python 秩 3 参考（与 SPOT 同一 Galerkin 空间）：`irena_eigen.py r3_d4abasis_dz2p5 … --basis $B.npy --wall-factor A/wall_rank3_d4abasis.npy`。

### 5.3 trunc 布局

所有脚本前设 `export IRENA_LAYOUT=trunc`（产物带 `_trunc` 后缀）。在第 2 步之后加结构快照
`irena_snapshots_struct.py prepare`、`run LS|US|PNS`、`combine`（得 `A/snapshots_padded_trunc.xsm`），其余同上。
CE：`irena_full_ce.py trunc A/ce_trunc …`（`full` 为 445 cm 全长，用于截断检验）。
完整的命令链在 `A/trunc_pipeline.sh` 和 `A/trunc_full.sh`（含本机绝对路径，只在本地用）。

## 6. IRENA-30 全堆两步法（12 月 5—8 日完成）

91 位置堆芯 + IGE-407 Fig. 50 轴向布局；CE 3D 参考，对比 DONJON 3D（33 群 SPN3）两次：常规按材料截面，SPOT 每 2.5 cm 一层截面，
两次的非燃料截面相同。代码 `validation/irena_core3d/`（`irena_core3d_ce.py` → `core3d_snapshots.py` → `c3int/c3ext` SPOT 柱 → `core3d_xs.py`
→ `core3d_donjon.py` → `core3d_compare.py`，半插棒用 `core3d_half.py`，非燃料 CE 截面用 `nonfuel_ce_xs.py`），
运行记录在 `validation/artifacts/irena-core3d-20261205/PROGRESS.md`，完整结果在
[validation/irena_core3d/RESULTS.md](../validation/irena_core3d/RESULTS.md)。目前没有后台任务。

| 相对 CE（pcm） | 常规 | SPOT |
|---|---:|---:|
| 二维，棒提出（径向对照，只有常规截面） | +657 | — |
| 三维，棒提出 | +955 | +1070 |
| 轴向增量（三维 − 二维） | +297 | +413 |
| 三维，棒半插 | +588 | +706 |
| 半插棒价值误差（CE 3890） | +367 | +365 |
| 三维棒提出，非燃料用 CE 截面 | +701 | +813 |
| 轴向增量，非燃料用 CE 截面 | +69 | +181 |
| 半插棒价值误差，非燃料用 CE 截面 | +152 | +149 |

- **k 与形状。** SPOT 截面改善轴向功率形状（全堆 RMS 1.63% 对 2.08%，INT 柱 2.72% 对 3.51%），但三维 k 比常规截面再高约 115 pcm。
- **pcm 定义。** 12 月 10 日前这里用 Δk×10⁵，二维为 +958，增量为常规 −197、SPOT −104。二维 k 约 1.20、三维约 0.89，换定义会改变增量的符号和排序，
  所以统一用反应性差。`compare.json` 里存的仍是 Δk×10⁵。
- **控制棒截面（12 月 8 日）。** 组里 compo33 的 CSD、DSDF 截面与 CE 均匀化截面相差较大（CSD 总截面在多数群高 5—20%），约占三维棒价值误差的 60%；
  剩下约 150 pcm 在三维效应里（棒端、轴向穿流），两套燃料截面都有。
- **下部易裂变区（FI）份额偏低约 0.4 个百分点。** 两套截面都有，主因是均匀化输运缺少轴向穿流，截面数据和 SPN3 阶数都是次要因素；
  需要只作用于轴向的修正（如 TIBERE / Benoist 方向扩散系数），还没有做。见
  [validation/irena_fi_deficit/RESULTS.md](../validation/irena_fi_deficit/RESULTS.md)，结果在 `validation/artifacts/irena-fi-deficit-20261206/`。

## 7. 规则

- IGE-407（IRENA 规格书）PDF 是受保护材料：只在会话 scratchpad 里渲染页面，绝不进仓库、不推送（尺寸、体积份额和 EM10 质量份额可以公开）。
- 删除只删结果文件，从不删代码；删除和推送都要 J 打字确认；清理前先提交。
- 本地分支 `spot/cleanup-20261124` 含真实路径，绝不推送。推送走 spot-main 的文件级重放流程
  （路径规则见 `SPOT_doc/D4A_ARCHIVE_AND_PUSH_PROPOSAL_20261202.md` 第 2 节，作者 arbreCui noreply）。
