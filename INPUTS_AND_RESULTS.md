# SPOT 输入与最终结果

更新日期：2026 年 10 月 24 日。项目位置：`${SPOT_ROOT}`。

当前环境、快速测试、保存结果与 Host 只读核验统一见[验证入口表](${SPOT_ROOT}/validation/README.md#current-entry-points)；最新补充备份与恢复入口见[恢复说明](${SPOT_ROOT}/REINSTALL_RESTORE.txt)。

SPOT 研究二维径向输运、一维轴向求解与 POD 降阶的耦合方法。归档以**必要代码、每个算例的一组输入、最终数据和最终结论**为单位，不再以每次尝试的完整工作目录为单位。失败或未完成也是需要保留的最终结论，但无需因此永久保留全部编译副本、逐轮中间场和调试现场。

当前结论：D4-A 已数值收敛，但独立 CE 精度未通过；AAA 的端部裂变率误差仍超过原门槛；A1—B2—A3 已完成前五阶段及别名修复。最新277—279诊断复用原十份初始化文件，在仅本轮授权的 **3.125 GiB** 磁盘额度下，经过首次执行声明前的回执拒绝和用户额外授权，完成 **唯一一次实际工程短测**：**30个完整块、690条新流记录**，按原20秒墙钟上限停止，采样峰值RSS **220.59375 MiB**，Host约 **50.006秒**。512 MiB RSS、300秒Host、单线程限制保持，未启动长时间输运。

实际29→30相邻输入，在IR58/第10轴向层，277/278/279通量下降 **33.2861%/33.0331%/32.6298%**，RAW跨群散射源下降 **32.9127%/32.8828%/32.6943%**。277的RAW源变化全部来自三群之外，主导供给为276、275；MODAL投影的外源变化则以273为首。九条供给合计解释280/281/282的RAW源降幅 **99.83397%/0.25627%/0.000993%**，对应MODAL为 **89.86206%/32.01232%/14.16080%**，两个空间使用各自的源变化作分母。十二条283/284反馈的实际RAW和MODAL贡献均为零。这是局部内迭代归因，不是物理时间衰变或唯一全局原因。

状态仍为 `STOPPED_NO_RETRY`：第30次更新范数 **0.7405127513** 高于约 `5e-8`，末尾只观察到第31次 `SWEEP_BEGIN`，没有外循环完成或轴向最终解。RESULT完整保存为24,632,599字节，工程CLI退出2；19项构建测试、68项Host/读取器测试、完整快速回归、保存态分析及独立科学复核通过，旧十四流共同 **9,004条**非时钟记录逐项一致。**10月24日修复后的完整保存态核验通过：482.28125 MiB、57.61999秒，原512 MiB/300秒上限不变。** 使用明确标识的派生核验入口；原入口三次拒绝及修复过程失败均保留。没有重跑工程，科学结论不变，详见文末内存修复记录。

文件精简与恢复记录：第六轮复查发现前几轮误删了部分必要输入和独立实验的最终状态，已补回 **18 份 GENDF、54 份 XSM 及 17 条被删输入链接**，另修复 **4 个更早就缺失的输入入口**。当时 `validation` 由 **39.12 GiB** 回升至约 **44.39 GiB**；XSM 约 **21.00 GiB**，NPZ **5.88 GiB**，BIN **3.36 GiB**。后续工程验证新增目录的大小在对应结果中单列。必要数据的正确性优先于继续缩小目录。后续定向扩查仍未找到另外 4 个历史缺项的精确副本：D4 两项的诊断通量仍保存在 closed 快照中，rank2 两项的完整旧父态尚无替代来源。它们在本次清理前已缺失；其中 rank2 两项有 9 月 29 日的删除记录，D4 两项目标的确切删除日期尚未确定。当前 Host 与最终结果不受这 4 个缺项影响；本轮未恢复或删除历史科学数据，详见文末。

## 保留什么

| 类别 | 保留内容 | 精简原则 |
| --- | --- | --- |
| 代码与方法 | 当前源码、构建与运行入口、必要测试、方程和参数说明 | 同一版本保留一份；不为每次实验复制完整工程 |
| 科学输入 | 几何、材料与核数据、初始快照或 PACK、边界/路由契约、求解 deck、关键参数 | 同一内容保留一个规范副本；输入清单记录来源和 SHA256 |
| 最终科学结果 | 最后一个有效状态的通量、反应率、电流或快照，最终比较 CSV/JSON | 每个科学算例保留一组；不同物理条件和最终失败结论不能混作同一结果 |
| 结果说明 | 本文、最终指标、原验收门槛、通过/失败/未完成状态 | 将多次尝试压缩为实验主线的结论，不继续累加流水账 |
| 继续运行所需环境 | 一套当前运行程序及依赖、环境版本和重建说明 | 不保留每次构建产生的整套相同对象与库 |
| 可退出长期归档的材料 | 已替代的 candidate/projected 场、临时副本、旧构建缓存、逐帧监控、重复审查与清理材料 | 先排除独有输入、最终输出与当前运行的实际依赖，再清理 |

只保留文档中的数值会失去重新绘图、统计分析和检查最终场的能力，因此最终 CSV/JSON 与最后一组科学数据仍应保留。原始核数据和独立参考输入不应按“运行产物”一并删除。

## 当前主线的输入

### A1—B2—A3 后继流程

顺序为 A、B、A，三个物理段各 50 cm，总高 150 cm。当前工程配置为每段 16 个数值单元，共 48 个单元，SN32，固定 rank 1。径向、轴向、MCCG 容差分别为 `2.5e-7`、`5e-8`、`2.5e-8`，`maxout=500`、`maxinr=740`。这套配置与 D4-A 的 12 单元、rank 2 算例不同。

| 输入 | 当前规范位置 | 用途 |
| --- | --- | --- |
| 完整 A1—B2—A3 PACK | [initial_pack.xsm](${SPOT_ROOT}/validation/artifacts/axial-material-current-A1-B2-A3-complete18-PACK-readonly-FD-20261016-v1/pack/initial_pack.xsm) | 470,641,008 字节，含完整 18 棵树；继续运行的核心科学输入 |
| 第一、二层路由契约 | [PACK 目录](${SPOT_ROOT}/validation/artifacts/axial-material-current-A1-B2-A3-complete18-PACK-readonly-FD-20261016-v1/pack)中的 `plane1_rcon.xsm`、`plane2_rcon.xsm` | 与真实 A1、B2 层对应 |
| 第三层契约与三个径向输入 | [prepared_inputs](${SPOT_ROOT}/validation/artifacts/a1b2a3-local-preflight-20261020/prepared_inputs)中的 `plane3_rcon.xsm`、`radial1.bin`、`radial2.bin`、`radial3.bin` | 已在新机绑定的后继输入 |
| 原运行 deck | 同一 [prepared_inputs](${SPOT_ROOT}/validation/artifacts/a1b2a3-local-preflight-20261020/prepared_inputs)目录中的 `train.x2m`、`rank.x2m`、`initial.x2m` | 已通过的训练、固定基检查和初始化；同目录原 `axial.x2m` 保留为旧失败版本 |
| 当前轴向 deck | [最近实际观测计划 axial.x2m](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/decks/axial.x2m) | 与别名修正版逐字节相同；两组名称为 `MACRO`、`AXTRACK`，原数值和文件路径不变 |
| 基准专用运行程序 | [重建 runtime](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-preflight-20261021/runtime) | 前五阶段和别名短测对应的运行时，保留原绑定 |
| 最近实际观测的诊断运行程序 | [上游279诊断 runtime](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream279-runtime-20261023) | 十五流独立运行时，133文件、16,252,497字节；构建与唯一实际短测完成，修复后完整保存态核验通过，无轴向最终解 |
| 专用运行时源码与构建 | [源码及构建说明](${SPOT_ROOT}/runtime/a1b2a3/README.md) | 显式源码清单、专用替换源码和独立目录构建入口；新构建不自动替换现有 Host 绑定 |
| 输入与运行时清单 | [重建后绑定](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json) | 当前文件路径、SHA256、身份、有序角色与新旧运行时比较依据；科学输入沿用原规范路径 |
| 环境与 Host 入口 | [spot-env.sh](${SPOT_ROOT}/script/spot-env.sh)、[a1b2a3_rebuilt_host.py](${SPOT_ROOT}/validation/axial_material/a1b2a3_rebuilt_host.py) | 新机环境与重建运行时的独立 Host 入口 |
| 前五阶段及初始化来源 | [受限入口](${SPOT_ROOT}/validation/axial_material/a1b2a3_bounded_engineering.py)、[原六阶段计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-bounded-plan-20261021/PLAN.json) | 五阶段成功、旧轴向名称拒绝；原目录已使用，后续仅可只读复核 |
| 别名修复受限绑定 | [别名入口](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_alias.py)、[别名计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-plan-20261021/PLAN.json) | 保留 2026-10-21 的 20 秒停止证据 |
| 最近实际观测的诊断绑定 | [upstream279入口](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_upstream279.py)、[诊断计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PLAN.json) | 30块/690条新流记录，20秒停止；原CLI退出2，三次完整保存态Host核验均被512 MiB门拒绝，已用计划不可重跑 |

PACK 的 SHA256 为 `e2ec2a195f680d630f21aa521c142732dd178249fc32358d72d3563e80f33d09`。PACK、FD RCON、8 个 prepared inputs 与新专用 runtime 及其三份部署/构建清单合计 21 文件、491,718,146 字节，约 468.9 MiB；其中运行载荷为 7 文件、14,091,152 字节。另外还需 Host/读回源码、Python 环境、原绑定证据和必要最终凭证。这是后继工程阶段的核心集合，不是现行 Host 的完整依赖包，也不包含从原始核数据重新生产全部快照的输入。

当前别名修正版另绑定 **648 字节新 deck** 和前五阶段的 **10 份成功输入/产物，共 36,524,992 字节**；它们通过完整 SHA 校验后复制到独立上下文，没有重算初始化或覆盖原成功结果。

上述输入路径应保持可用；若进行迁移或去重，需要更新当前入口的绑定，不能只移动文件后沿用旧准入回执。

通用 `make -C src` 不包含当前 A1—B2—A3 初始化所需的专用模块，应使用上表的独立构建入口。

### D4-A 与独立参考

D4-A 使用 370 群、132 个径向区域、217 棒对称组件、三个各 50 cm 的物理区、12 个轴向数值单元、固定 rank 2、SN8、SCAT3，外迭代为直接 Picard，`alpha=1`。

当前保存结果检查使用 `sh script/spot-env.sh make spot-evidence`。[D4 指南](${SPOT_ROOT}/validation/iterative/D4A_CORRECTED_QUICKSTART.md)已将需要已退役中间场的完整回放、提取和冻结命令标为历史流程；原历史 PASS 与独立精度 FAIL 的含义不变。

| 输入或最后状态 | 当前位置 | 保留目的 |
| --- | --- | --- |
| 原始快照与 POD 输入来源 | [d4a-corrected-closed0-runtime-release-20260920](${SPOT_ROOT}/validation/artifacts/d4a-corrected-closed0-runtime-release-20260920) | 保存输入来源，不把旧散射运行结果当作修复后结果 |
| 修复后的 12 单元初态 | [d4a-scattering-mesh12-bootstrap-run-20260925](${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-bootstrap-run-20260925) | CLOSED/0 初始状态 |
| 对应运行时 | [d4a-scattering-mesh12-picard-runtime-20260925](${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925) | 历史结果对应的可执行程序、源码与配置 |
| 最终状态 CLOSED/9 | [d4a-scattering-mesh12-picard-map9-20260928](${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-picard-map9-20260928) | 重点保留 `closed_axial.xsm`、`closed_snapshots.xsm` 与最终状态说明 |
| 最终可观测量与比较 | [最终输出](${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-map9-final-observables-20260929)、[最终比较](${SPOT_ROOT}/validation/artifacts/d4a-mesh12-map9-final-comparison-20260929) | k、裂变率份额、泄漏、独立参考差异及最后结果清单 |
| CE 参考与其输入入口 | [CE 最终结果说明](${SPOT_ROOT}/validation/d4_reference/d4a_ce_production_result_20260923.md) | 保留已有独立参考，不为文档整理重跑 CE |

核数据库、外部科学数据及其恢复入口另见 [恢复说明](${SPOT_ROOT}/REINSTALL_RESTORE.txt)。这些外部依赖不包含在项目内 `validation` 的空间统计中。

## 最终结果

### D4-A 收敛与精度

| 指标 | 最终值或判定 |
| --- | --- |
| 最后完成状态 | 修复后 12 单元链 CLOSED/9，历史收敛检查 `VALID_MET` |
| 三项外迭代残差 | `Rrho=2.91194120e-8`、`Rleak=2.98318115e-7`、`Ra=3.64179298e-7`，均小于原门槛 `5e-7` |
| SPOT k / CE k | `1.2847437576547476` / `1.3030848883933903` |
| 独立 k 精度 | 反应性差 `−1095.56180284 pcm`，超过原允许绝对值 `558.65110508 pcm`，**FAIL** |
| 源归一化泄漏 | SPOT `0.0772645818067`，CE `0.0623016650759`，相差 `+1.49629167308` 个百分点 |
| 651 个棒区裂变率份额 | 最大/RMS 相对差异 `2.04726203% / 0.90509201%`，属于形状诊断，不是热功率资格 |
| 完成九轮的累计耗时 | `37.347 h`，不含快照、初态和此前研究 |

最终结论：继续增加 Picard 迭代不能据现有结果消除独立参考偏差；项目仍需数据、模型与离散误差分析。最终结果依据 [CLOSED/9 比较报告](${SPOT_ROOT}/validation/iterative/d4a_mesh12_map9_final_comparison_result.md)和[九轮指标汇总](${SPOT_ROOT}/validation/d4_reference/d4a_evidence_report.md)。

### AAA 精度与网格角度研究

AAA 是三个 A 材料段的 150 cm 算例。最终精细设置为 48 单元、SN32、rank 1。A/B 的 Pu/U 配比分别为 `0.21/0.79`、`0.2436/0.7564`，保持同温、同几何、370 群。

| 必要输入或最终数据 | 具体位置 |
| --- | --- |
| A 快照输入与最终快照 | [A 输入目录](${SPOT_ROOT}/validation/artifacts/axial-material-r64-system-normalization-20261003/A)：`snapshot.x2m`、`material.xsm`、`geometry.dat`、`radial_track.bin`、`snapshot_A.xsm` |
| B 快照输入与最终快照 | [B 输入目录](${SPOT_ROOT}/validation/artifacts/axial-material-r64-snapshot-B-dependencyfix-20261004/B)：对应输入与 `snapshot_B.xsm` |
| AAA 物理与验收协议 | [case_spec.json](${SPOT_ROOT}/validation/artifacts/axial-material-qualified-AB-white-trace-admission-20261004/case_spec.json) |
| 独立参考输入与统计 | [CE 参考目录](${SPOT_ROOT}/validation/artifacts/axial-material-ce-qualified-AAA-white-trace-precision-specpin-20261004/AAA)，包括 `settings.xml`、原始统计与最后参考结果 |
| 精细耦合配置 | [prepared.json](${SPOT_ROOT}/validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/prepared.json)及对应初始输入 |
| 精细耦合最后状态 | [map012](${SPOT_ROOT}/validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/AAA/map012)：`closed_axial.xsm`、`closed_snapshots.xsm` 与最终状态说明 |

各初始输入保留对应径向算子、公共基底和边界设置；不能只留下 `map012` 的目录名而丢失它引用的科学数据。

| 实验 | 最终结果 | 判定 |
| --- | --- | --- |
| A/B 双精度快照 | A、B 生产与全 370 群严格读回完成 | 输入生产检查通过，不代表 AAA/ABA 物理精度通过 |
| 轴向网格 12→24→48 | 冷态反应性增量依次 `+8.341302`、`+2.124176 pcm` | 网格变化减小；固定径向研究，不是完整耦合精度证明 |
| 固定 48 单元的 SN8→16→32 | 冷态反应性增量依次 `−17.380004`、`−3.388571 pcm` | 角度变化减小，但端部裂变率偏差仍在 |
| 48 单元/SN32 完整 AAA | 12 个 map、105 个步骤完成，三项残差均小于 `5e-7`；耦合耗时 `4026.208 s` | 数值收敛通过 |
| AAA 独立 k 精度 | `−294.072 pcm`，允许值 `507.951 pcm` | PASS |
| AAA 通量 L2 | 点估计 `0.5854%`，95% 上界 `0.7401%`，门槛 `1%` | PASS |
| AAA 燃料裂变率份额 | 最大偏差 `3.9525%`，区间 `[3.6802%, 4.6964%]`，门槛 `3%` | **FAIL**，八项原精度门槛为 7 PASS、1 FAIL |
| ABA 完整物理验证 | AAA 未完整合格 | 尚未准入，没有最终 ABA 物理解 |

保留的结果入口：[A 快照](${SPOT_ROOT}/validation/artifacts/axial-material-r64-A-qualified-20261003/REPORT.txt)、[B 快照](${SPOT_ROOT}/validation/artifacts/axial-material-r64-B-qualified-20261004/REPORT.txt)、[网格研究](${SPOT_ROOT}/validation/artifacts/axial-material-AAA-white-trace-mesh-closeout-20261005/result.json)、[角度研究](${SPOT_ROOT}/validation/artifacts/axial-material-AAA-white-trace-angular-closeout-20261005/result.json)、[精细耦合最终结果](${SPOT_ROOT}/validation/artifacts/axial-material-AAA-white-trace-refined-closeout-20261005/result.json)、[96 单元比较 CSV](${SPOT_ROOT}/validation/artifacts/axial-material-AAA-white-trace-refined-closeout-20261005/region_cell_differences.csv)。

### 材料数据与基底质量

原始材料输入保留 [DLIB_ACTUAL](${SPOT_ROOT}/validation/artifacts/axial-material-inputs-20261003/A/DLIB_ACTUAL)、[DLIB8R1_370](${SPOT_ROOT}/validation/artifacts/axial-material-inputs-20261003/A/DLIB8R1_370)，以及各最终生产计划对应的原 ASCII/压缩核数据和温度、稀释路由。

| 研究 | 最后结果 | 最终记录 |
| --- | --- | --- |
| 全 34 核素无限稀释 P0 | 234 个温度、702 条记录、10,741,939 个原字零差异；便利索引列表仍有元数据限制 | [全 34 核结果](${SPOT_ROOT}/validation/axial_material/root64_epoch_recovery_20261011/current_all34_original_ASCII_infinite_SCAT_producer_source_v1_20261015/SPOT_ALL34_INFINITE_SCAT_RESULT_20261015.txt) |
| 八燃料有限 18 点 P0 | 1,152 个节点、3,456 条记录、4,368,102 个字零差异 | [八燃料结果](${SPOT_ROOT}/validation/axial_material/root64_epoch_recovery_20261011/current_eight_fuel_finite18_SCAT_producer_source_v1_20261015/SPOT_EIGHT_FUEL_FINITE18_P0_RESULT_20261015.txt) |
| Cr52/Fe56 有限 9 点 P0 | 126 个节点、378 条记录、471,655 个字零差异 | [结构核素结果](${SPOT_ROOT}/validation/axial_material/root64_epoch_recovery_20261011/current_eight_fuel_finite18_SCAT_producer_source_v1_20261015/SPOT_CR52_FE56_FINITE9_P0_VERIFIED_RESULT_20261015.txt) |
| A/B 当前材料六阶段构造 | 每种材料 55 个上下文、19,249 个字段、1,829,421 个已知元素，差异为 0；evidence-only 子程序原退出码 2 和 runner FAILED 保持 | [A 最终汇总](${SPOT_ROOT}/validation/artifacts/axial-material-current-A-full-aggregate-after-actual-OVERV-control-20261015-v2/Root_actual_current_A_aggregate_after_OVERV_control_summary.json)、[B 最终汇总](${SPOT_ROOT}/validation/artifacts/axial-material-current-B-complete-sixphase-aggregate-after-B55-and-exactB4-retirement-20261015-v1/Root_actual_current_B_complete_aggregate_summary.json) |
| 统一 rank 2 / ROOT64 | 原门槛下 353/370 群通过，前 17 群未准入；接通双精度没有消除第二方向质量缺口 | [弱方向最终报告](${SPOT_ROOT}/validation/artifacts/axial-material-real64-rank2-saved-weak-direction-diagnostic-20261011-a3cdi73t/REPORT.txt) |

这些结果分别说明生产数据一致性、字段构造和输入质量；不覆盖完整反应、多重性、温度插值与独立耦合精度。后继 rank 1 工程准入不覆盖原 rank 2 的失败结论。

### A1—B2—A3 数据与新机运行准备

| 项目 | 最后状态 |
| --- | --- |
| 真实 A1—B2—A3 输入包 | 完整 18 棵树、三份 RCON 与双精度科学读回通过；中层为规范 B 快照 |
| 2026-10-16 小工程尝试 | train、rank、white_tracking 通过；路由工具返回 0，但 Host 日志标记检查失败；initial、axial 未运行。该尝试整体仍为失败 |
| 新机环境与标记/固定基修复 | 环境恢复，精确完整行标记和固定基检查已修复；相关检查通过 |
| 新机 Host 准入 | 输入、运行时身份、只读 FD 和原监督器已绑定；`PASS_LOCAL_ENGINEERING_HOST_ADMISSION` |
| 新机短测与回归 | 59 项相关回归、3 项真实短测、3 项监督器控制通过；三项真实短测合计约 19.13 秒 |
| 专用运行时源码重建（2026-10-21） | 1,474 个唯一源码输入、67 个历史替换对象和四个从源码重建的基础库；从 Git 暂存内容导出的最小源码树构建成功，14 项构建入口回归和 6 步非输运短检查通过 |
| 新 Host 受限工程链（2026-10-21） | 五阶段及完整读回通过；轴向因宏截面对象名不匹配退出，整体 `STOPPED_NO_RETRY`，详见下节 |
| 轴向别名修正与复用短测（2026-10-21） | 两组别名及跨阶段预检通过；新绑定复用初始化，唯一轴向执行约 19.998 秒后因 wall 上限停止，无轴向最终结果 |
| 轴向进度诊断短测（2026-10-22） | 37 条标记定位到第 1 外循环的内迭代 25 完成边界；原 20 秒预算触发停止，子进程观测 20.014 秒（含停止延迟），未取得轴向最终解 |
| 完整后继输运 | 未启动；两份原计划的工程输出目录仍不存在。各次独立受限目录均没有轴向最终解或物理资格 |

专用源码、构建入口、新机脚本及 Host 必要代码已纳入本地版本管理，二进制、科学输入和大型历史台账仍按原保留方案管理。上述最小源码导出不含旧 `.o`、`.a` 或实验数据；通过新机环境入口完成四库及专用程序的全量构建约用 89 秒。`spot-fast`、D4 保存结果及其测试、当前 Host 只读准入均通过，D4 保存结果报告的 SHA256 未变。该轮新构建独立保存在外部目录，当时尚未替换 Host 绑定；四个基础库使用当前清单固定的源码。下一轮有限一致性验证及独立 Host 重新绑定见下文；这些短检查不证明完整输运数值等价，也不改变原物理精度结论。

10 月 16 日的小工程输出仍在[历史 context](${SPOT_ROOT}/validation/artifacts/axial-material-current-A1-B2-A3-small-axial-engineering-context-20261016-v1/context)，包括共享基底 `basis.xsm`、宏观库 `axial_macro.xsm` 和轨迹文件；该次失败结论保留。当前新机五阶段产物见下面的受限工程目录，两次均不能写作完整输运成功。

10 月 20 日的 [Host 准入](${SPOT_ROOT}/validation/artifacts/a1b2a3-local-host-admission-20261020/HOST_ADMISSION.json)、[短测](${SPOT_ROOT}/validation/artifacts/a1b2a3-local-host-admission-20261020/SMOKE_RESULT.json)和[独立核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-local-host-admission-20261020/FINAL_INDEPENDENT_CHECK.json)作为原运行时的前任凭证保留。当前重建运行时使用下面的独立绑定和准入。软件准入和短测不改变上面的科学精度结论。


### 重建运行时一致性与 Host 重新绑定（2026-10-21）

新运行时的有限一致性验证及 Host 重新绑定已完成。当前依据为[比较报告](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/runtime_comparison/COMPARISON.json)、[新绑定](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json)、[Host 短测](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/SMOKE_RESULT.json)和[最终准入](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/HOST_ADMISSION.json)。旧目录、运行时及原失败记录继续保留，没有改签为新构建的证据。

| 检查 | 实际结果与边界 |
| --- | --- |
| 新旧程序比较 | 19 对、38 次固定短执行全部符合预期，状态 `PASS_BOUNDED_INTERFACE_COMPATIBILITY`；30 次退出 0，8 次为预期拒绝、实际退出 1。总耗时 14.724 秒，最长单例 1.333 秒 |
| 接口和加载依赖 | Dragon、white_tracking、make_route_contract 的全部导出符号及类型集合分别为 2,339、208、215 项，无增删；仅保留执行前声明的 Dragon/white 系统库 current version `1356.0.0 → 1359.0.0` 差异，路径与 compatibility version 一致 |
| 实际输入与微型数值检查 | 原 PACK/RCON 通过完整 SHA、固定只读 FD 101/102/103 与同 PID 执行核验；REAL64 小算术、LCM 全树持久化、三组路由以及 12/24/48 层 white 输出的全部 typed 记录逐项一致；非法参数真实拒绝 |
| 新 Host 源码与输入绑定 | 独立源码审查及预检通过；输入、48 单元/SN32/rank 1、容差和原资源上限不变，新运行时及完整来源单独绑定。新旧证据目录均计入资源检查 |
| 新 Host 真实短测 | 只读 PACK/RCON、white_tracking、make_route_contract 三项均退出 0；包含预检和资源核验的流程共 23.884 秒，每项 wall 上限 20 秒，RSS 上限 512 MiB，单线程 |
| 监督器与最终准入 | 原监督器的正向、超时、内存上限三项控制通过；子进程组清理已核验。最终状态 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`，五项资源检查全部通过 |
| 软件与保存结果检查 | 新增 62 项回归（部署 5、比较 17、Host 40）通过；完整 `spot-fast` 通过，最后的审查路径修正后 40 项 Host 回归再次通过；`spot-evidence` 与其测试通过 |

新绑定 SHA256 为 `c0075e482b0f9d12bda566b797167aecbd0fe60c1ac284710b6ea86d5e608e58`；比较报告 SHA256 为 `59557997583d9c60ae3109acff3e7f4a27b37f0b6a1867c29f2478bfe4358b96`；最终 Host 准入 SHA256 为 `d85f2c0d47da5492262796cb0ecb1e5e9cda3fa254435ea524ac28fea4a73205`。只读复核命令见[专用运行时说明](${SPOT_ROOT}/runtime/a1b2a3/README.md)，不需要再次生成短测产物。

本轮保留两次基础设施检查的原拒绝事实：最初监督器控制因沙箱禁止 `ps` 而失败，随后在允许监控自有子进程的独立目录中通过；Host 首版源码审查因实际解析器路径与历史路径不同而拒绝。后者只对已固定的两份解析器进行完整身份、相同 SHA/大小验证，再明确记录这一处导入路径变化；其他依赖仍要求精确一致，首版未准入计划和源码已保存。独立 source-check 的诊断收据另用 `SOURCE_CHECK_ONLY.json` 保留，以避开本机大小写不敏感文件系统上的短测收据同名冲突；它不替代短测自己生成的源准入凭证。

[最终独立核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/FINAL_INDEPENDENT_CHECK.json)通过：2,565 条基线记录没有意外变化，2,250 个保护文件身份全部不变；原 365 项完整 SHA 中，363 个非文档文件（合计 1,365,621,948 字节）重新哈希通过，另两项为本轮授权更新的文档。旧两份绑定/Host 目录清单原样保留，新旧 Host 的只读准入复验均正常退出。38 次比较、3 项 Host 短测及3项已通过的监督器控制的进程组均已消失。比较及 Host 依赖的 1,503 个源码路径已全部纳入本地 Git；新增代码、测试和三份说明文档一并版本管理。

**上述运行时一致性与重新准入阶段不证明完整输运或物理数值等价。** 当时未执行生产 train、rank、initial、axial，也未计算新基底或最终输运解；POD、完整物理等价及 AAA/ABA 等资格保持未通过/未授予。原 `a1b2a3-engineering-next-local` 与新 `a1b2a3-engineering-rebuilt-next-local` 均不存在，准入不会自动启动后继计算。随后独立授权的受限工程尝试及失败边界如下；两阶段均未启动长时间输运计算或删除科学输入、最终结果。

### 新 Host 受限工程链验证（2026-10-21）

**train、rank、轨迹、路由和初始化通过；轴向短测实际失败，整体为 `STOPPED_NO_RETRY`。** 本次仅执行一次，Host 实际退出 2，总用时 **30.142 秒**，六个子步骤累计 **3.824 秒**。最终依据为 [RESULT.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-bounded-engineering-20261021/RESULT.json)和[原始工具回执](${SPOT_ROOT}/validation/artifacts/a1b2a3-bounded-plan-20261021/RUN_TOOLS.json)，结果 SHA256 为 `af5c475796991876a61680bcb5a5caabf93621982716d6295229333479d84476`。

| 阶段 | wall 上限（秒） | 实际耗时（秒） | 实际退出码 | 采样峰值 RSS（MiB） | 结果 |
| --- | ---: | ---: | ---: | ---: | --- |
| train | 60 | 1.035 | 0 | 90.250 | 370 群 rank 1 基底、宏观库、48 单元轨迹完整读回通过 |
| rank | 20 | 0.444 | 0 | 49.516 | 全 370 群 `VALID_RANK_INPUT_PRECISION` |
| white_tracking | 20 | 0.116 | 0 | 未采到有效样本 | 仅新增两项 white 标记，18 项继承记录不变 |
| make_route_contract | 20 | 0.116 | 0 | 未采到有效样本 | 原容差、CAPS 500/740 和路由字段通过 |
| initial | 60 | 1.727 | 0 | 48.641 | 固定基与初始系统完整读回通过 |
| axial | 20 | 0.386 | 1 | 44.109 | FLU 对象名契约拒绝；未进入轴向迭代 |

采用独立受限入口和输出目录，原两份计划及其尚不存在的未来输出路径未动。固定总限 **300 秒**、单线程、原 **512 MiB 自有子进程 RSS 采样停止规则**及 **128 MiB 输出上限**，四项 Dragon 执行另有同值 CPU 硬限。48 单元、SN32、rank 1、全部数学输入和原容差不变。原监督器类没有改写；每阶段前后完整检查资源，运行中检查当前输入身份和输出增长，避免大目录扫描阻塞短进程采样。18 次完整资源检查、27 次轻量检查通过，Host 自身峰值 **168.641 MiB**。RSS 是周期采样值，两个极短工具记录的 0 不代表实际零内存，也不能证明瞬时硬内存上界。没有限额触发，六个自有进程组均已消失，清理错误为 0。

初始化的 `initial_system.xsm` 已完整保存：370 群固定基与训练输出逐字节一致，370 群 REAL64 径向算子镜像通过，含 371 个目录、4,826 个叶记录；`SPOT-RBAL=1.2062138374702498e-13`、`SPOT-Q-L2=1.3399796897804591e-12`、`SPOT-Q-MAX=3.673062587336705e-12`。这些是初始化一致性诊断，不能当作耦合收敛或独立物理精度指标。宏观库与原 PACK 的 6,791,326 个原始字、三段材料映射也完整核对通过。

轴向失败定位到既有 deck 的跨阶段对象别名：初始化使用 `MACRO`、`AXTRACK`，[SPOOPP64](${SPOT_ROOT}/runtime/a1b2a3/overlay/SPOOPP64.f90:68)将它们写入 `LINK.MACRO`、`LINK.TRACK`；[轴向 deck](${SPOT_ROOT}/validation/artifacts/a1b2a3-local-preflight-20261020/prepared_inputs/axial.x2m)却使用 `MACROLIB3`、`TRACK_AX`。[FLU 的严格名称检查](${SPOT_ROOT}/src/FLU.f:251)因此立即报告 `INVALID MACROLIB OBJECT NAME`。第二项 tracking 名称也不一致，是源码及保存态核查发现的后续问题，本次尚未执行到该检查。没有进入 FLU2DR 求解、没有收敛终止门，也没有生成 `ax_current.xsm`；这次不是收敛失败或时间、内存超限。

必要产物保存在[本次 context](${SPOT_ROOT}/validation/artifacts/a1b2a3-bounded-engineering-20261021/context)：`basis.xsm`、`axial_macro.xsm`、`axial_track.xsm`、`global_rcon.xsm`、`initial_system.xsm`，以及所绑定的局部输入和小型日志。输出目录含结果回执共 **37,914,189 字节，约 36.16 MiB**。这一轮最终状态是成功初始化及轴向名称拒绝，没有新的轴向通量、k 或完整耦合结果。随后在独立版本中统一名称、增加跨阶段预检并复用初始化的结果见下节；原数学参数、Fortran 检查和失败记录保留。**这一轮未改写封存输入、未重试、未加时。**

新增 33 项无 native 的回归通过，完整 `spot-fast`、`spot-evidence` 及其 8 项测试通过。独立源码审查通过后才实际执行；保存结果的 [只读复验](${SPOT_ROOT}/validation/artifacts/a1b2a3-bounded-plan-20261021/VERIFICATION.json)实际退出 0、状态 `PASS_SAVED_BOUNDED_EVIDENCE`，并明确保留 `execution_status=STOPPED_NO_RETRY`，不能把它改写为六阶段成功。独立复核再次逐项重读五阶段科学内容，38 个输出与 10 个成功输入/产物的完整 SHA 和当前文件身份均通过。文档中的只读复验命令也已实际通过。

[独立保护复核](${SPOT_ROOT}/validation/artifacts/a1b2a3-bounded-plan-20261021/FINAL_INDEPENDENT_CHECK.json)实际退出 0：4,390 个非文档路径身份、2,096 个定向文件的完整 SHA（合计 1,401,493,087 字节）、2,250 个原保护文件及四份原绑定/Host 目录清单均无意外变化；这不是对全部约 44 GiB 文件的逐字节重哈希。本轮入口、只读 FD 启动器、科学读回、回归测试与说明纳入本地版本管理。完整输运、AAA/ABA、物理等价与在线 BOOT 资格均未授予；没有启动长时间输运计算。

### 轴向别名修正、初始化复用与限时短测（2026-10-21）

**两组对象别名已修正，跨阶段预检和新版本绑定通过；唯一轴向短测因原时间上限停止，整体仍为 `STOPPED_NO_RETRY`。** [新 deck](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-plan-20261021/decks/axial.x2m)只把 `MACROLIB3 → MACRO`、`TRACK_AX → AXTRACK` 各替换 4 个语法标识符，包括声明及 FLU/SPOGBAL/SPOSTATE 调用。其他字节不变，长度由 668 降至 648 字节，SHA256 为 `1eae9c20d69099e077418d8d6e86774940b4ae97a359c944f20c64f99693cb05`。没有改动 Fortran 名称检查、运行时、网格、阶数、容差或迭代上限。

[跨阶段名称预检](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_alias_contract.py)同时检查原初始化 deck 的生产者实参、保存态中带类型的 12 字符 `LINK.MACRO`/`LINK.TRACK`、新 deck 的文件声明和三次消费者调用。字符串或注释不能替代实际标识符；只改一组名称、顺序错误、路径或数值改动均拒绝。计划准备、执行前的新副本、同 PID FD 启动前以及保存结果复验都会检查该契约。

新 [PLAN.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-plan-20261021/PLAN.json)的 SHA256 为 `005c4572af38d8e67f1bf3ed7d77fb9eeadefb564d2fef676ee68afeeaeee84b`，明确绑定原五阶段成功结果、新 deck、原 runtime、只读 FD 101/102/103 和独立源码审查。10 份复用文件均完整哈希复制到[新 context](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-test-20261021/context)，执行前后与原成功产物字节一致；`initial_system.xsm` 的 SHA256 仍为 `8e0e10b5d35fe51ee0c5e02afdb7d1e6cf038fba6246412fc44ad34f42e212e9`。本次没有再次运行 train、rank、white_tracking、路由或初始化。

| 检查或限额 | 实际结果 |
| --- | --- |
| 唯一执行阶段 | `axial`，Host 实际退出 2；无重试 |
| 原时间约束 | stage wall/CPU 均 20 秒，Host 总限 300 秒；扣除监控准备后 watchdog wall 为 19.886092 秒 |
| 实际停止 | 子进程观测耗时 **19.998043 秒**，因 `own-child wall cap reached` 收到 SIGTERM，返回 **−15**；包含复制、校验和清理的 Host 总耗时 **34.339916 秒** |
| 原内存与线程约束 | 512 MiB RSS 采样停止规则、单线程；子进程采样峰值 **181.984 MiB**，Host 自身峰值 **160.953 MiB**，未触发内存限额 |
| 资源和清理 | 4 次完整资源检查、7 次轻量检查通过；128 MiB 输出上限及其他原资源上限不变，自有进程组已消失，清理错误为 0 |
| 科学输出 | `ax_current.xsm` 不存在，没有收敛终止门或可接受的轴向读回；`completed_stages=[]`、`scientific_readback=null` |

时间停止由原监督器执行，没有延长预算或再试。RSS 仍是周期采样，不证明瞬时硬内存上界。日志没有再出现原名称拒绝，保存输出仅记录到 FLU 调用输入；本轮不能由此推断已完成多少次内部迭代，也不报告轴向 k、通量或收敛指标。SPOGBAL/SPOSTATE 的最终结果未取得，原五阶段成功状态继续有效。

正式结果在 [RESULT.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-test-20261021/RESULT.json)，SHA256 `abe6e78586be21259c262aeca5d52edf100cc304707479405ceedc4f76660d01`；[原始工具回执](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-plan-20261021/RUN_TOOLS.json)保留真实退出码。新输出目录含结果回执共 **36,608,686 字节，约 34.91 MiB**，主要是复用输入副本；本轮没有新增轴向最终科学场。后续只能使用新版本和新输出位置开展另行受限工作，不能覆盖此超时结果或自动续跑。

新增 **27 项纯回归**、完整 `spot-fast`、`spot-evidence` 及其 8 项测试通过。独立源码审查实际通过后才执行；[只读复验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-plan-20261021/VERIFICATION.json)实际退出 0、状态 `PASS_SAVED_ALIAS_EVIDENCE`，保留 `execution_status=STOPPED_NO_RETRY`，并非轴向求解通过。[最终独立核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-alias-plan-20261021/FINAL_INDEPENDENT_CHECK.json)确认：4,450 个非文档路径身份、2,151 个定向文件完整 SHA（1,439,650,832 字节）、2,250 个原保护文件及六份历史目录清单均无意外变化；10 份输入副本和 19 个输出完整哈希通过，新旧已记录的七个进程组均已结束。没有重新计算前五阶段、重建 runtime、删除旧输入或结果，也没有启动长时间输运计算；物理、AAA/ABA 和在线 BOOT 资格保持未授予。

### 轴向求解进度诊断（2026-10-22）

上轮低输出级别（`EDIT -3`）日志不能还原内部停点：完整 CLE listing 是程序清单，实际输入回显只到 FLU 参数；两者均不能证明完成了内部迭代。本轮采用独立诊断运行时，以实际刷出的标记定位新短测已到达的代码边界，不能倒推上一次执行的精确位置。

[诊断构建入口](${SPOT_ROOT}/runtime/a1b2a3/progress_build.py)从原源码清单派生新版本，只向 `FLU.f`、`FLUDRV.f`、`FLU2DR64.f`、`SPOF64.f` 插入 26 条日志调用，并添加独立 [日志输出器](${SPOT_ROOT}/runtime/a1b2a3/progress_logger.f90)。去掉新增调用后，四个原源文件逐字节一致；原 67 个 overlay 及链接顺序不变。日志输出器只维护私有计数、输出和刷新，不改求解参数或收敛门槛。全源码构建约 90.33 秒、117 条构建命令通过；正式[诊断运行时](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-runtime-20261022)共 132 个文件、15,356,709 字节。原运行时和历史结果保留。

[进度解析器](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_progress_readback.py)检查标记的序号、阶段顺序、进入/完成配对及整数范围。外循环、内循环和首轮能群使用固定采样点；只报告实际观测到的边界及未采样区间，不将最后一个样本当作精确当前迭代，也不将进度当作收敛或科学验收。合成日志检查的 503 条标记通过，新增 24 项解析/Host/FD 测试和 7 项构建测试通过，完整 `spot-fast`、D4 保存结果检查及其 8 项测试通过。

本轮[固定计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-plan-20261022/PLAN.json) SHA256 为 `7e99cc0f3f225311bd64a9e2543dead1e45763e84de0027439ccc6c2b6173e2f`。它沿用同字节的别名修正版 deck、原科学绑定和十份成功输入，以新 runtime 的完整哈希和独立审查重新准入；仍只允许一次轴向短测，stage wall/CPU 20 秒、Host 300 秒、512 MiB RSS 采样停止规则、单线程、128 MiB 输出限额。任何最终检查失败都会撤销科学成功字段，保留原始执行记录和诊断信息。

**本轮唯一短测确实进入轴向求解，并记录到第 1 外循环中编号 25 的内迭代完成边界；整体仍是 `STOPPED_NO_RETRY`，没有轴向最终结果。** [原始日志](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-test-20261022/context/axial.log:101)共有 37 条连续标记，解析无错误、无截断。具体观测如下：

| 观察项 | 本轮真实结果 |
| --- | --- |
| 已进入的调用链 | `FLU → FLUDRV → FLU2DR64`；参数处理、截面准备均有完成标记 |
| 首轮扫群 | 第 1 外循环、第 1 内迭代中，群 1/100/200/370 的进入与完成样本均存在，随后有 `SWEEP_END` |
| 内迭代进度 | `INNER_END` 的编号为 1、2、3、10、25，共 5 个采样点；最后一条为 `it=1,jt=25`，位于日志第 101 行 |
| 停点范围 | 尚未观察到内迭代 50 的入口或第 1 外循环结束；26–49 是未采样区间，不能确定其中哪些步骤已执行，也不能指定精确停于某一轮 |
| 时间停止 | 原 requested wall/CPU 为 20 秒；扣除准备后的 child watchdog cap 为 **19.882307 秒**。子进程观测 **20.014213 秒**，整个 stage **20.136990 秒**，Host 总计 **35.229529 秒**；监督器因 `own-child wall cap reached` 终止子进程，返回 **−15**，Host 实际退出 **2** |
| 内存与资源 | 子进程采样峰值 **183.484 MiB**，Host 峰值 **176.594 MiB**；4 次完整、7 次轻量资源检查通过，清理错误为 0 |
| 科学结果 | 没有 terminal 门、solver/FLU 返回或 `ax_current.xsm`；`completed_stages=[]`、`scientific_readback=null` |

上述 wall 观测包含原监督器的采样和终止延迟，不能宣称严格墙钟耗时不超过 20 秒；本轮没有放宽预算、加时、重试或重跑前五阶段。512 MiB 仍是周期 RSS 采样停止规则，不证明瞬时硬上界。日志证实已推进到求解内部，但没有提供残差数值或后续未采样迭代记录，不能据此断言收敛速度、完整收敛或物理有效性。

正式 [RESULT.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-test-20261022/RESULT.json) 的 SHA256 为 `fb80412d531cdcc52e86f29825a1d3ddca285c65839b47e1c4bc311737124f50`，与[实际工具回执](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-plan-20261022/RUN_TOOLS.json)一同保留。新输出目录共 **36,623,742 字节（约 34.93 MiB）**，主要是十份已校验输入副本；原初始化 SHA256 仍为 `8e0e10b5d35fe51ee0c5e02afdb7d1e6cf038fba6246412fc44ad34f42e212e9`。[只读复验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-plan-20261022/VERIFICATION.json)实际退出 0，`PASS_SAVED_PROGRESS_EVIDENCE` 保留 `execution_status=STOPPED_NO_RETRY`；这表示记录一致，不表示轴向求解完成。没有启动长时间输运计算。

[最终独立审计](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：4,493 个非文档路径身份、2,188 项定向完整 SHA（1,476,454,177 字节）、2,250 项原保护及八份历史目录清单均无意外变化；本轮十份输入副本、19 项输出和 132 份诊断 runtime 文件均核验一致，八个已记录进程组全部消失。原两处完整工程输出目录仍不存在。这里的 PASS 仅指保存证据与保护检查通过，工程结论仍为停止且未完成。

本轮自有临时源码导出与编译缓存已清理，共 149,757,449 字节表观大小；正式运行时、完整构建日志、源码和必要凭证保留，清理后再次通过不读取临时目录的候选核验。

### 连续内迭代、实际残差与第 25 次之后的进度（2026-10-22）

**已消除此前 26—49 的采样空档：本次内迭代 26—38 全部完成，第 39 次已进入扫掠，未见扫掠结束便触发原时间上限。** 新[原始日志](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-test-20261022/context/axial.log:350)保存 286 条完整、连续标记，无截断或日志封顶。最后一条是 `seq=286 / SWEEP_BEGIN / it=1 / jt=39`；此前第 38 次完成标记为 `seq=284`。这是本次新诊断运行的观测边界，不能反推上一轮稀疏日志的精确停点，也不能声称第 39 次已完成。

新[构建入口](${SPOT_ROOT}/runtime/a1b2a3/residual_build.py)从原清单派生四份基础源码，插入 **37 个完整 CALL** 并新增独立日志器；擦除新增 CALL 块可逐字节还原四份原源码。原数学语句、67 项专用替换源码、链接顺序和迭代上限不变。全源码构建的 117 条命令全部成功，耗时 **107.0442 秒**，未用构建步骤运行输运。原进度版本及证据保持封存；新候选 132 文件、15,366,960 字节，含派生源码、清单、构建报告和日志。自有临时源码与编译树 **149,807,838 字节**已清理，清后候选纯校验通过。源码插入证明不等于完整数值或物理等价证明。

每次内迭代连续记录 `INNER_BEGIN → SWEEP_BEGIN/END → CHECK_BEGIN → INNER_CHECK → INNER_PASS/CONTINUE → INNER_END`，另记录实际内/外迭代封顶与终止分支。8192 条日志上限足够覆盖首个外循环全部 740 次内迭代，达到上限只产生 `TRACE_LIMIT`，不会授权科学成功。每条记录立即 flush，并附日志器自身 `SYSTEM_CLOCK` 的相对墙钟时间；它不是 CPU 时间，也不代替监督器计时。

这里的内残差是求解器原有的**归一化标量通量更新范数**：对本轮参与计算的每个能群，在有效区域上计算 `max|φ_new−φ_old| / max|φ_new|`，再跨能群取最大值。它在本轮内加速之后计算，既不是输运方程代数残差，也不是完整 2D/1D 耦合缺陷。日志保留原 `EPSINR` 的真实 REAL32 值转成 REAL64 后的 **`5.000000058430487e-8`**，实际判断仍为严格 `<`；`igbeg/igdeb` 记录参与群范围的起点和已满足原门槛的前缀推进。

| 内迭代 | 实际内更新范数 | 本轮起始群 → 下一轮起始群 | 检查时刻：首条日志之后（秒） | 实际分支 |
| --- | ---: | ---: | ---: | --- |
| 25 | 0.8088286537404298 | 32 → 34 | 12.104442 | `INNER_CONTINUE`，本轮完成 |
| 26 | 0.8042785949820831 | 34 → 36 | 12.569465 | `INNER_CONTINUE`，本轮完成 |
| 30 | 0.7405127512975279 | 40 → 42 | 14.375493 | `INNER_CONTINUE`，本轮完成 |
| 35 | 0.5584438402758379 | 50 → 51 | 16.555911 | `INNER_CONTINUE`，本轮完成 |
| 38 | 0.4745036878554243 | 56 → 58 | 17.803326 | `INNER_CONTINUE`，17.803354 秒完成 |
| 39 | 未观察到检查记录 | 从群 58 开始 | 17.843004 为扫掠入口时刻 | 无 `SWEEP_END` 或 `INNER_CHECK` |

观测到的 38 个范数逐次下降；第 25 到 38 次下降约 **41.33%**，但第 38 次仍约为门槛的 **9,490,074 倍**。第 26—38 次共 13 个完整内迭代，各轮入口到结束的日志时间为 **0.414—0.468 秒**。同时活动能群范围在变化，不能据这一小段下降率外推收敛轮数、剩余时间或最终 k。全部已完成内迭代均走 `INNER_CONTINUE`，没有 `INNER_PASS`、外层残差检查或外循环完成。外层 k 变化与 raw Picard 通量差的日志机制已补齐，但本次尚未执行到；`iunk_eval=0` 的默认零不会当作已测量的外层残差。

[本次计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-plan-20261022/PLAN.json) SHA256 为 `e4db1393c24c43ec0fc5ad343cc9ea031fa5d100782ed79c70fcb8fa9c29d89d`。仍复用原十份成功输入、原科学绑定及同字节别名修正版 deck；`initial_system.xsm` SHA256 保持 `8e0e10b5d35fe51ee0c5e02afdb7d1e6cf038fba6246412fc44ad34f42e212e9`。没有重跑 train、rank、轨迹、路由或初始化。独立源码审查和绑定核验通过后只启动一次 axial。

| 原限额与实际资源 | 本次结果 |
| --- | --- |
| 时间与执行次数 | stage wall/CPU 20 秒、Host 300 秒、一次不重试；扣除准备后 watchdog wall 为 19.882276 秒 |
| 实际停止 | child 19.997543 秒、stage 20.120317 秒、Host 35.450210 秒；`own-child wall cap reached`，子进程返回 −15，Host 实际退出 2 |
| 内存与输出 | 保留 512 MiB 自有子进程 RSS 采样规则、单线程、128 MiB 输出上限；子进程峰值 180.422 MiB，Host 检查记录峰值 187.547 MiB，未触发内存限额 |
| 保护与清理 | 4 次完整、7 次轻量资源检查通过，清理错误为 0；未加时、未重试 |
| 最终状态 | `STOPPED_NO_RETRY`，`completed_stages=[]`，科学读回与轴向输出 pin 均为空，`ax_current.xsm` 不存在 |

stage 时间包括原监督器的采样与停止延迟，不能表述为严格墙钟不超过 20 秒；512 MiB 仍是采样停止规则，不证明瞬时硬内存上界。日志输出也可能影响耗时。本次没有最终轴向通量、k 或完整耦合解，没有启动长时间输运计算。

[正式结果](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-test-20261022/RESULT.json) SHA256 为 `839455a27838ec91165e1b04b286d29e7da54bf9b09b08c8e6df7668ca296936`，原始执行工具回执完整保存在[RUN_TOOLS.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-plan-20261022/RUN_TOOLS.json)。输出共 **36,905,248 字节（约 35.20 MiB）**，主要为原十份必要输入副本。新增 **9 项构建测试、28 项解析/Host/FD 测试**、完整 `spot-fast` 和 D4 保存结果检查通过。合成 Fortran 日志完整验证了首轮 740 次内迭代及 8192 条封顶。保存结果[只读复验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-plan-20261022/VERIFICATION.json)实际退出 0，`PASS_SAVED_RESIDUAL_EVIDENCE` 只确认记录一致，明确保留 `execution_status=STOPPED_NO_RETRY`。

[最终独立复核](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：**4,681 个非文档路径身份、2,367 份定向完整 SHA（1,528,920,650 字节）及 11 份旧目录清单**没有意外变化；原 2,250 项保护中，2,249 项仍符合旧身份，上一轮已授权更新的 `REINSTALL_RESTORE.txt` 按本轮基线核对且未再修改。十份复用输入、19 份新输出、132 份新运行时文件及计划/结果内 419 个唯一 pin 均通过完整核验，九个已记录进程组全部消失。原未来输出与旧轴向最终文件仍不存在；这不是重新哈希全部约 44 GiB。新源码、测试、快速测试入口与说明纳入本地版本管理，原科学数据和 `RETENTION.json` 未改写。

### 第 38 次 0.4745 的分群来源与主导区域（2026-10-22）

**第 38 次的最大值来自第 313 能群（1.380980968—1.410007000 eV），是仍在衰减的群通量所产生的大相对更新。** 本轮[原始日志第 1492 行](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-test-20261022/context/axial.log:1492)记录了原运算的分子、分母和两个最大值所在位置，可直接重算：

`|3.891976779044753e-9 − 2.6395164766969123e-9| / 2.6395164766969123e-9 = 0.4745036878554243`。

这里的数值是求解器内部通量尺度，没有换算为物理通量单位。两处最大值恰好同在 `IR=58 / KEYFLX=172`，对应 **A1、径向局部区 2、轴向第 10 单元、z=28.125—31.25 cm、材料码 2**。该点的新值比旧值下降约 **32.18%**；原判据除以新值，因此得到 **47.45%**。这直接解释了绝对变化已经很小而残差仍大；没有改用绝对容差或放宽原门槛。

| 第 38 次排序 | 能群与能区（eV） | 原分子：最大绝对更新 | 原分母：最大新通量绝对值 | 原比值 | 分子区域 / 分母区域 |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | 313，1.380981—1.410007 | 1.2524603023e-9 | 2.6395164767e-9 | 0.4745036879 | IR58 / IR58 |
| 2 | 312，1.410007—1.443967 | 1.6867439003e-9 | 3.5688194880e-9 | 0.4726335714 | IR58 / IR87 |
| 3 | 314，1.330952—1.380981 | 1.6192218021e-9 | 3.4310938905e-9 | 0.4719258213 | IR58 / IR59 |

IR87 是 A3 第 39 单元（118.75—121.875 cm）、同一径向局部区 2；IR59 是 A1 第 11 单元（31.25—34.375 cm）。分子和分母可来自不同位置，不能把每一群的原比值都解释为某一点的局部相对误差。[映射依据](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-plan-20261022/SCIENTIFIC_MAPPING.json)通过 typed XSM 读回核实 `NREG=384=8×48`、`NUNKNO=1800`、标量 `KEYFLX(IR)=3IR−2`；区域顺序为径向区在外、轴向单元在内，能区来自实际宏观库的 371 个降序 REAL32 能量边界，且与三份 PACK 宏观库一致。

同群对照揭示了变化来源，避免将“最大群变了”误作收敛趋势：

| 第 313 群 | 第 25 次 | 第 38 次 | 变化 |
| --- | ---: | ---: | --- |
| 最大绝对更新量 | 1.3408234599e-6 | 1.2524603023e-9 | 缩小约 1070.55 倍 |
| 新通量最大绝对值 | 1.6587283706e-6 | 2.6395164767e-9 | 缩小约 628.42 倍 |
| 群内归一化更新 | 0.8083442013 | 0.4745036879 | 下降约 41.30%，仍未达门槛 |

第 25 次全局最大群是 312，第 38 次是 313；但同一群 313 的比值也确实下降。第 25 次该群分子在 IR87、分母在 IR58，第 38 次才都在 IR58，表内对比是群范数的变化，不能当成同一个空间点的连续轨迹。第 38 次 315 个活动群中 **313 个仍不满足原容差，174 个比值至少 0.1，24 个至少 0.4**。分母最小的是第 370 群，约 `2.7550e-14`，其比值却只有 `0.06933`；第 95 群的分母为 `0.02136`、分子为 `0.008551`，比值仍达 `0.40035`。所以既不能仅用“谁的分母最小”解释最大值，也不能把所有高比值归为低幅值现象。完整活动群均有限、无零分母，所有保存的旧/新标量值均非负；未见这些异常导致的虚假最大值。

已确定的算法条件是：本轴向 deck 实际为 **`ACCE 3 0`**，对应 `NCPTM=4 / NCTOT=3`；38 次诊断均记录 `accel=0 / ZMU=1`，本次更新未被内加速放大。实际 `INSB=1` 走向量更新：先用上一内迭代通量准备各活动群源，再调用扫掠。这提供跨群更新仍在继续的算法背景，但本轮没有分解散射源或估计迭代算子的收敛因子，不能进一步宣称某个散射项、材料或物理区域已经被证明是根因。

固定 rank 1 重建为 `φ_g(i,z)=B_g(i,1)A_g(z,1)`；同一固定基作用于旧/新值，径向最大位置也受基底幅值控制。因此“径向区 2 主导”只是最大值的位置证据，不证明该材料导致慢收敛或存在局部物理热点。该量仍是活动能群上的通量更新范数，不能等同于输运方程残差、完整耦合误差或最终物理精度。完整数值分析及生成器保存在[分群分析](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-plan-20261022/GROUPED_ANALYSIS.json)。

新增 [grouped 构建入口](${SPOT_ROOT}/runtime/a1b2a3/grouped_build.py)在四份原源码中插入 **41 个完整 CALL**；删除新增块可逐字节恢复原源码，原 67 个专用替换源码和数学语句不变。记录真实除法前的分子/分母、覆盖前的旧/新通量、除法后的原比值及加速状态。阶段流沿用封存的 `SPOT_RESIDUAL_V1` 解析器，新增独立 `SPOT_GROUPED_V1`：首个外循环第 1、25、38 次保留全部活动群，其余保留前三群；每流最多 8192 条。每次原生归约核对全部活动群，解析器再核对选中行的差值、比值、索引及跨流原 `EINN`，完整样本可独立重算全部最大值。诊断错误、截断或封顶均不授予科学成功。

全源码构建 **117 条命令、89.6964 秒**通过，候选 **132 文件、15,412,246 字节**；构建不执行输运。合成日志器验证首轮 740 次内迭代与两流封顶，实际日志 **5,475,412 字节**；解析总上限 16 MiB、原阶段解析器仍为 8 MiB，整体输出上限仍为 128 MiB。**11 项构建测试、26 项解析/Host/FD 测试**、完整 `spot-fast`、D4 保存结果检查及独立执行前源码审查均通过。

[本次计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-plan-20261022/PLAN.json) SHA256 为 `04e1abd7324b72635407afb7be8d7b8b9ece7b3448370202d9411d567eb0c52a`。仍复用原十份输入（36,524,992 字节）和同字节别名修正版 deck，初始化 SHA256 保持 `8e0e10b5d35fe51ee0c5e02afdb7d1e6cf038fba6246412fc44ad34f42e212e9`，没有重算前五阶段。唯一短测保存 **285 条阶段标记、1205 条分群标记**，完整样本分别为 370、339、315 群；无日志截断、封顶或诊断错误。新旧两次运行的前 38 次原残差、活动范围及内状态逐值完全一致。这是已观测量的一致性，不是完整通量场或所有运行状态的数值等价证明。

本次第 38 次 `INNER_END` 已完成，第 39 次最后仅见 **`INNER_BEGIN`**（第 1554 行，日志相对时刻 17.851440 秒），没有 `SWEEP_BEGIN`。上一轮见到第 39 次扫掠入口的结论仍只属于上一轮；本次不能借用它补全停点。没有内循环 PASS、外层检查、最终通量或 `ax_current.xsm`。

| 原限额与本次观测 | 结果 |
| --- | --- |
| 原限制 | stage wall/CPU 20 秒、Host 300 秒、512 MiB 自有子进程 RSS 采样规则、单线程、128 MiB 输出、一次无重试 |
| 停止与时长 | watchdog wall 19.871173 秒；child 19.987627 秒、stage 20.121533 秒、Host 36.469505 秒；原 wall cap 触发，child −15、Host 退出 2 |
| 内存与检查 | 子进程峰值 169.125 MiB；Host 检查记录峰值 185.531 MiB；4 次完整、7 次轻量检查通过，清理错误 0 |
| 最终状态 | `STOPPED_NO_RETRY`、`completed_stages=[]`，科学读回与轴向最终文件 pin 为空 |

stage 时长包含采样与终止延迟；512 MiB 是周期采样停止规则，不证明瞬时硬上界。本轮没有加时、重试或启动长时间输运计算。

[正式结果](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-test-20261022/RESULT.json) SHA256 为 `b42ca3d48ab8f0b3555a2b57229ceffce439aa4fb5bb8cab584a1ea9aca094eb`，输出目录 **39,150,164 字节（约 37.34 MiB）**，其中原始轴向日志 525,665 字节。实际退出 2 的回执保存在 [RUN_TOOLS.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-plan-20261022/RUN_TOOLS.json)。[只读复验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-plan-20261022/VERIFICATION.json)实际退出 0、`PASS_SAVED_GROUPED_EVIDENCE`，保留停止状态且不启动 native；完整标准输出原字节保存，回执未用截断工具显示代替。自有临时源码导出与编译树 **150,070,242 字节**已精确清理，候选清后核验通过。原输入、历史结果及 `RETENTION.json` 未改写。

[最终独立复核](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：**4,869 个非文档路径身份、2,545 份定向完整 SHA（1,582,049,294 字节）及 14 份旧目录清单**没有意外变化；原 2,250 项保护中 2,249 项保持旧身份，前轮授权修改的恢复说明按本轮基线核验且未再改动。新计划和结果中的 **578 个唯一 pin（672,289,433 字节）**、10 份输入副本、19 项输出及 132 份运行时文件均核验通过，旧九个及本轮一个进程组全部消失。审计还独立复算了分群分析、空间映射和新旧 38 次观测的一致性；PASS 只表示证据及保护检查通过，执行仍停止。审计后删除本轮自有合成测试缓存与已保存的标准输出临时副本，共 **13 文件、6,925,799 字节**，小型测试源、结果和实际工具回执保留；清理后候选与文档中的只读复验入口仍通过。

### 第 313 能群的散射、裂变与泄漏源诊断（2026-10-22）

**第 38 次的大相对更新对应跨群散射供源仍在快速衰减，尚未到固定点。** 本次在原 20 秒限制下完整观察到内迭代 1—40，第 41 次仅到 `SWEEP_BEGIN`。前 38 次的原更新范数、群范围和全部可对照的 1129 条分群数值与上一轮逐值相同。第 38 次仍是群 313、IR58（A1、轴向第 10 单元、径向局部区 2），没有通过改容差、数值参数或初始化来改变原问题。

以下比较始终使用同一位置 IR58 / 第 10 单元。原始区域源和 rank 1 投影源分别比较，数值仍是求解器内部尺度：

| 观测量 | 第 37 次 | 第 38 次 |
| --- | ---: | ---: |
| IR58 的 P0 跨群散射源 / 门输入源 | 5.3668380531e-9 | 3.6055168848e-9 |
| IR58 的新标量通量 | 3.8919767790e-9 | 2.6395164767e-9 |
| 第 10 单元的投影跨群散射源 | −2.4251305036e-9 | −1.6446392318e-9 |
| 同坐标的投影裂变源 | −3.2752360674e-13 | −3.2752360674e-13 |
| 同坐标的投影总源 | −2.4254580272e-9 | −1.6449667554e-9 |
| 原全局内更新范数 | 0.5045893853 | 0.4745036879 |

这一轮间隔内，区域散射源下降 **32.82%**，投影散射源幅值下降 **32.1835%**，同点通量下降 **32.1806%**。原判据除以新通量，因而得到 `0.4745036878554243`。第 25→38 次，同点区域散射源缩小约 **668.16 倍**，通量缩小约 **628.42 倍**；这次比较不依赖变化的 argmax 位置。固定算子下，当前外循环的裂变源不随内迭代变化，变化的右端源来自跨群散射更新。观测支持这一数值来源定位，但不构成完整多群迭代谱分析、唯一物理根因或未来收敛速度的证明。

第 38 次该区域的 P0 跨群散射源中，来自更高能量（组号小于 313）的份额为 **85.0169%**，更低能量侧为 **14.9831%**。前三个实际供给群如下，分母均为该区域的跨群散射源，不是更新误差：

| 供给群 | P0 源贡献 | 区域散射源份额 |
| --- | ---: | ---: |
| 311 | 1.1640918171e-9 | 32.2864% |
| 312 | 6.7400370010e-10 | 18.6937% |
| 310 | 6.4767857868e-10 | 17.9635% |

投影后前三群仍为 311、312、310，但份额分别为 **25.4362%、19.2883%、12.3435%**；不能套用原区域份额。诊断同时保存两侧总贡献及前三供给群，未列出的供给群不是零。P1/P2 原矩源也已捕获，但供给群明细仅分解 P0。

裂变和泄漏的具体结论是：IR58 的局部裂变源确为零，而跨八个径向区投影后的裂变源非零，在第 38 次占投影总源幅度 **0.0199107%**，散射占 **99.9800893%**。投影源为负来自本群全负的基底符号，不意味着物理负源。实际 `ITYPEC=3 / ITPIJ=1 / ILEAK=3`；RHS 没有额外自散射修正，同群散射保留在算子内。`DIFHET(IR58)=0.4498212934`，但实际 **`B²=0`**，所以 `−DIFHET×B²×外循环通量` 的 SIGS 源修正为零。不能把“SIGS 为零”说成全部泄漏为零。

真实轴向求解器中，按实际角权重求和后的同一模态离散方程，第 38 次分量为：

| 第 10 单元模态方程项 | 带符号值 |
| --- | ---: |
| 轴向流出与流入之差 / 单元宽度（含质量矩阵） | −1.3469043316e-12 |
| 总碰撞项 | −1.8231988969e-9 |
| 同群散射项（在方程中被减去） | −1.9037665064e-10 |
| 径向算子作用 | −1.0797597162e-11 |
| 按实际角权重求和的右端源 | −1.6449667478e-9 |

按原离散式计算“轴向项 + 碰撞项 − 同群散射项 + 径向项 − RHS”，差为 **2.0679515314e-25**。径向项和轴向项的幅度分别约为 RHS 的 **0.6564%** 和 **0.08188%**；这些是当前解的算子响应幅度，不是对更新误差的因果份额。日志使用实际 `w/mn/dn`，不假定 REAL32 角权重满足精确正交；角求和 RHS 因而与上表未角求和的投影 P0 源略有差别。这一局部离散式检查不是全局物理中子平衡，也不是原通量更新判据。

原初始化的独立 typed 读回与 native 日志中五个选定群的第 10 单元算子系数逐值一致，并在各自已观测迭代中保持不变。群 313 的 `mass=0.9999999523`、`total=0.7141691496`、`scat0=0.07457284642`、`radial=0.004229549958`；这些摘要不能当作完整矩阵的条件数或谱半径。依据见[原算子读回](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022/OPERATOR_INPUTS.json)及[源项分析与生成器](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022/SOURCE_ANALYSIS.json)。第 38 次原始记录位于[日志第 2329 行起](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-test-20261022/context/axial.log:2329)。

后续实际全局范数继续降至第 39 次 **0.4394445266**、第 40 次 **0.4015131263**，均未达到原 `5.000000058430487e-8` 门槛，仍为 `accel=0 / ZMU=1`。这两次分母最大位置已分别移到 IR86、IR59；第 40 次 IR58 的局部比值为 `0.4037697217`，不能与全局范数混称。最后仅观察到第 41 次扫掠入口（日志第 2421 行，相对首条标记 **17.724493 秒**），没有本次的扫掠结束、内检查、外循环完成或最终轴向文件。

新增 [sourceterm 构建入口](${SPOT_ROOT}/runtime/a1b2a3/sourceterm_build.py)在四份基础源码及实际使用的 `overlay/SPOT1P64.f90` 中插入 **49 个只读 CALL**；删除完整新增块可恢复原字节。其余 **66 份 overlay** 不变，原数学语句、link 顺序和源文件均未改写。诊断分开记录真实 RHS 各阶段、P0 供给群、带符号投影、原通量和实际离散算子项；群 313 每轮采样，95/312/314/370 只在首个外循环的 1/25/38 次采样，固定 IR58 与当期不同的 argmax 同时保留。原阶段/分群解析器保持封存，新流上限 16384 条，旧两流各 8192 条。合成日志 **11,512,312 字节**覆盖首轮 740 次并验证封顶；日志读取前上限 32 MiB，总输出上限仍为 128 MiB。

**13 项构建纯测试、27 项解析/Host/FD 纯测试、完整 `spot-fast`、D4 保存结果检查和独立执行前审查均通过。** 全源码构建 117 条命令、**88.3464 秒**，候选 **133 文件 / 15,486,527 字节**；构建与合成日志测试不执行输运。[计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022/PLAN.json) SHA256 为 `4a91bc7077c68860e9419216fd071a9e2298b6f36b057b375a356bce04039ad6`，仍复制原十份输入（36,524,992 字节）；初始化 SHA256 为 `8e0e10b5d35fe51ee0c5e02afdb7d1e6cf038fba6246412fc44ad34f42e212e9`，deck 与原别名修正版逐字节相同，前五阶段未重跑。

| 原限额与唯一短测 | 实际结果 |
| --- | --- |
| 时间 | stage wall/CPU 20 秒、Host 300 秒；扣除准备后的 watchdog wall 19.877511 秒 |
| 停止 | child 19.991027 秒、stage 20.118751 秒、Host 35.692808 秒；wall cap 触发，child −15、Host 退出 2 |
| 内存与输出 | 原 512 MiB 自有子进程 RSS 采样规则、单线程、128 MiB 输出；子进程峰值 **191.516 MiB**，Host 检查峰值 **186.016 MiB** |
| 检查与观测 | 4 次完整、7 次轻量检查通过，清理错误 0；300 条阶段、1215 条分群、842 条源项标记，52 个完整源项块，无截断、封顶或诊断错误 |
| 最终状态 | `STOPPED_NO_RETRY`，完成的 axial 阶段为空，科学读回、最终文件 pin 均为空，`ax_current.xsm` 不存在 |

stage 时长包含采样和终止延迟，512 MiB 是采样停止规则；没有加时、重试或启动长时间输运计算。[正式结果](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-test-20261022/RESULT.json) SHA256 为 `a022026a210e2a03301acf02f4b29d70ccb0fdd7fde91484c2b2047ff561b370`，输出 **40,769,148 字节（约 38.88 MiB）**，其中原始日志 840,172 字节。[只读复验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022/VERIFICATION.json)实际退出 0、`PASS_SAVED_SOURCETERM_EVIDENCE`，保留停止状态；完整标准输出与原始工具回执分别封存，未用截断显示替代结果。新入口与复验命令统一见[构建及验证说明](${SPOT_ROOT}/runtime/a1b2a3/README.md#source-term-and-leakage-diagnostics-2026-10-22)。

[最终独立复核](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：**5065 个非文档路径身份、2731 份定向完整 SHA（1,638,513,359 字节）、17 份旧目录清单**均保持基线；原 2250 项保护中 2249 项保持旧身份，前轮授权修改的恢复说明按本轮基线核对且未再改变。新计划/结果中的 **738 个唯一 pin（727,717,479 字节）**、十份复用输入、19 份输出及 133 份候选文件全部核验，十个旧进程组和本次进程组均已消失。这是定向检查，不是重新哈希全部约 44 GiB。

审计后仅清理本轮自有源码导出、编译、合成测试缓存和已保存标准输出的临时副本，共 **4730 文件、163,919,775 字节（约 156.33 MiB）**；小型合成测试源码、结果、实际工具回执与候选运行时保留。候选及十份原输入在清理后复核通过，文档中的只读复验命令也实际退出 0，详见[临时文件清理记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022/TEMPORARY_CLEANUP.json)。原科学数据、历史失败记录、`RETENTION.json`、恢复说明及封存备份未改写。

### 供给群通量传播诊断与受限短测（2026-10-22）

本轮新增 [donorflow 构建入口](${SPOT_ROOT}/runtime/a1b2a3/donorflow_build.py)及[专用 Host](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_donorflow.py)，完成一次 20 秒轴向短测，直接观察 310、311、312、313 四群的旧/新通量、相互散射及四群之外的供给。每轮区分实际组源所用的旧通量与用本轮新通量计算的下一轮贡献预测，只有后续实际记录匹配才确认传播。前三条诊断流保留原语义；第四流同时记录原区域与 rank 1 投影量、外部供给变化最大的三个能群，以及四群各自的原离散算子项。

源码与本次原生记录共同确认：`INSB=1` 的向量路径先以各群上一内迭代通量组装所有活动群的源，随后统一扫掠；同轮新通量不会立即用于其他群组源。轴向 deck 新建 `LINKED_LIST AX_CURRENT`，`FLUGPI` 选择 `INITFL=0`，`FLUDRV` 对 SPOT 各群的映射 P0 通量赋 1、其他矩赋 0。首轮四群记录的旧 P0 通量均为 1；第 1→40 次之间的 156 项跨轮通量传递、936 项核心边原区域/模态贡献传递均严格一致。因此复用 `initial_system.xsm` 是复用算子，并非从一个已收敛的轴向能谱继续。最后第 40 次的下一轮贡献尚无完整第 41 次记录确认，仍属预测。

下表原先由旧日志和固定宏观散射系数推算，现已由本次四群原生记录逐值确认。位置仍为 IR58 / A1 第 10 单元；比较第 37、38 次组源实际使用的旧通量：

| 向 313 供给的能群 | 固定 P0 系数 | 从第 37 到 38 次的贡献下降 | 占 313 总散射源下降的份额 |
| --- | ---: | ---: | ---: |
| 311 | 0.088359862566 | 33.1271% | 32.7402% |
| 312 | 0.128245756030 | 33.4499% | 19.2340% |
| 310 | 0.046126723289 | 32.9259% | 18.0511% |

三群合计解释这一轮间隔内 **70.0253% 的区域散射源下降**，其他供给群占余下约 29.9747%。313 的区域散射源从 `5.36683805312007e-9` 降至 `3.6055168847980247e-9`，下降 32.8186%。311、312、310 的实际供给通量分别由 `1.9700703487515425e-8`、`7.897151611170852e-9`、`2.0933995429674624e-8` 降至 `1.3174441236851812e-8`、`5.255563388303265e-9`、`1.4041287403348747e-8`。固定截面乘旧通量与实际源贡献严格相等，确认是供给通量逐轮衰减传入 313，未发现截面改变或同轮新旧通量混用。这不同于第 38 次三群占总源 68.9436% 的静态份额。

三供给群本身也收到下降的跨群散射源，其上游同时含四群内部互馈与其他 366 群。以下份额以各接受群第 37→38 次的**区域源下降量**为分母，不能解释为物理因果占比或源总量占比：

| 接受群 | 自身跨群源下降 | 四群内部贡献占下降量 | 四群之外贡献占下降量 | 外部贡献变化最大的三群 |
| --- | ---: | ---: | ---: | --- |
| 310 | 32.1786% | 18.8376% | **81.1624%** | 309、308、307 |
| 311 | 32.4579% | 52.0881% | **47.9119%** | 309、308、307 |
| 312 | 32.7225% | 71.0527% | **28.9473%** | 309、314、308 |

因此，现有证据把 313 的持续衰减追到了更广的旧通量迭代传播链：310 的源下降尤其依赖四群外的 309/308/307，311 与 312 同时接受明显的四群互馈。第 38 次四群固定裂变源占各自模态右端仅约 0.0191%–0.0215%，`SIGS` 与 self-adjust 均为零；它们没有随这些内迭代衰减。原生流项、碰撞、自散射和径向项也已保存，但不能用其非零值分摊“衰减原因”。这仍是固定位置、有限迭代的数值传播诊断，不能证明唯一物理根因、全谱收敛率或最终收敛时间。

独立 [FEEDER_INPUTS.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/FEEDER_INPUTS.json) 保存四群的真实稀疏系数、八径向点投影及算子读回。初始常量 1 并不完全位于各群 rank 1 空间，日志保留拟合误差；不能把第一轮真实投影直接替换成四群耦合矩阵乘拟合幅度。该四群矩阵也不等于完整迭代矩阵。

诊断通过 **57 个只读 CALL** 插入五份实际源码，删除新增块可逐字节恢复原文件；数学语句与原始源码未改。全源码构建 **117 条命令 / 89.4063 秒**通过，候选 **133 文件 / 15,527,336 字节**，manifest SHA256 为 `c238d46efebddaba4d59ff64bed237c500371e1a17560ed3ee507ce60450f10f`。**14 项构建测试、27 项解析/Host/FD 测试、完整 `spot-fast` 和 D4 保存结果检查通过**。仅链接日志器的合成试验为 27,329,986 字节，低于原 32 MiB 日志上限，覆盖首外循环 740 次及四流封顶；另有已冻结群的独立夹具。两套诊断代码独立归约角量时出现的舍入差保留为比较记录，不作为科学验收门，也未放宽原求解容差。

本轮首次 `prepare` 实际退出 **1 / REFUSED**，见 [PREPARE_FIRST_TOOLS.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/PREPARE_FIRST_TOOLS.json)。原准入按路径计入 87 个既有根、新旧诊断根、根外依赖及固定预留，核算如下：

| 磁盘工作集项 | 字节数 |
| --- | ---: |
| 原 87 个根 | 1,509,077,401 |
| 后继与诊断目录 | 358,116,728 |
| 根外依赖 | 140,429,166 |
| 固定输出、源码及回执预留 | 143,654,912 |
| 合计 | **2,151,278,207** |
| 原 fresh 上限（严格小于） | **2,147,483,648** |

没有重复根或未关闭的已删除文件可去重；临时编译树不在此账内，删除它们不能修复准入。后续复制十份输入还将增加 36,524,992 字节，故也不能只清出当时约 3.62 MiB 的超额。其余 history/source/output/free 检查通过，Host 当时峰值 RSS 为 169,197,568 字节。首次拒绝时没有生成 PLAN 或输出目录，没有消耗轴向执行额度。

用户随后明确批准“仅本轮磁盘上限改为 2.125 GiB，继续短测”，见 [BUDGET_AUTHORIZATION.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/BUDGET_AUTHORIZATION.json)。现已应用**本轮 fresh 上限 2.125 GiB（2,281,701,376 字节）**；保留原 `pf.CAPS`、全部计费范围和其他门，history/free 的 fresh 预留也按新值计入。20 秒 wall/CPU、512 MiB RSS 采样停止、300 秒 Host、单线程、128 MiB 输出、32 MiB 日志和一次不重试保持原约束。没有重算 train、rank 或初始化，没有启动长时间输运。原始输入、历史结果、`RETENTION.json` 和封存备份保持不变。

原[提案补丁](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/proposed_disk_budget/PROPOSED.patch)作为批准前历史证据原样保留，补丁现已应用到新 Host/FD/测试。应用后 **32 项解析/Host/FD 测试、14 项构建测试及完整 `spot-fast` 通过**；新的 prepare 实际退出 0，独立源码审查退出 0。新 PLAN SHA256 为 `28c8fb9cadfcfff15bb835d29fac892180266390f3ff67e740ed44f598c7b898`，SOURCE_REVIEW 为 `e8c0f6ace8c00d76c6113d06d0a7e91b31ed167160aa1ce72496e70460a92fd8`。

[独立结案核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/PRE_NATIVE_INDEPENDENT_CHECK.json)实际退出 0，确认 **5,269 个非授权修改路径身份、2,925 份定向完整 SHA（1,697,687,389 字节）、20 份旧目录清单**及 133 份候选文件保持一致，11 个历史进程组全部消失；原 2,249 项保护未变，恢复说明仍符合前轮已授权基线。它确认保护与准入失败的真实性，**不是执行前准入 PASS 或科学通过**。审计后仅移除本轮自有编译、导出、合成日志临时树及已保存的标准输出副本，共 **4,743 文件 / 178,717,857 字节（约 170.44 MiB）**；候选、十份原输入、夹具源码、小型结果和工具回执均保留并复核，见[清理记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/TEMPORARY_CLEANUP.json)。这项清理不改变上述 fresh 计费或准入结论。

本次唯一轴向执行见 [RESULT.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-test-20261022/RESULT.json)，SHA256 为 `aebc56d10ad6de4a0993dd7c649e0c8d9da1b73ca54d19f3486b8e865138aaf9`。Host 退出 **2 / STOPPED_NO_RETRY**，原因仍是自有子进程 wall 上限；子进程退出 −15、运行 **19.983893 秒**，含停止处理的 stage 为 **20.119647 秒**，整个 Host 为 **36.640996 秒**。采样峰值 RSS **193.125 MiB**；它是周期采样停止规则，不宣称瞬时硬内存上限。结束边界全部资源门通过，fresh 含预留为 2,189,963,789 字节；保存后的完整 verify 也通过。本轮十份输入仅复制复用，无重新训练/求秩/初始化，未重试、未延时。

日志 **1,534,658 字节**，四群流完整捕获 **40 次内迭代 / 720 条标记**，最后原进度记录为第 41 次 `SWEEP_BEGIN`（日志内 elapsed=17.782501 秒）。前三流的 **300 / 1,215 / 842** 条记录除时间与新增行号外与前轮保存结果逐值一致。第 38/39/40 次原生更新范数仍为 `0.4745036878554243 / 0.43944452656712574 / 0.401513126349402`，未满足原 `EPSINR≈5e-8`；无外循环完成、无 `TERMINAL_PASS`、无 `ax_current.xsm`。诊断解析无错误、无封顶/截断，清理无错误；仍未获得轴向科学验收或完整物理等价结论。

只读[传播分析](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/DONORFLOW_ANALYSIS.json)实际退出 0，含 **3,040 项静态系数检查、1,404 项跨轮传播检查**及原区域/模态分开的轨迹。首版后处理曾因 Python 3.12 `sum` 与 Fortran 顺序累加的末位差异退出 1；原分析器、FEEDER 报告与实际失败回执全部保留。[V2](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/DONORFLOW_ANALYSIS_V2.py)从同一组已固定身份的 XSM 读取操作数，按原 Fortran 运算顺序重算，七项算子仍采用严格相等校验，没有放宽误差门。28 项静态系数中 10 项原归约差异为 1–11 ULP，重算后全部与原生记录一致。313 的模态源下降量中四群内部份额为 59.7481%，与原区域的 70.0253% 分开解释；负模态系数来自所选基的符号，不代表负物理通量。

[完整保存结果验证](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/VERIFICATION.json)及真实工具回执实际退出 0。当前入口为 `sh script/spot-env.sh python3 -B validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/VERIFY_SAVED_COMPACT.py`：展示脚本调用已封存 Host 的原 `verify` CLI，执行全部原检查，只缩减输出展示并保留完整 stdout 的 SHA/字节数。首版展示脚本直接作为 Host 外的本地模块进入检查，曾被正确拒绝为 `undeclared local import`；首版源码与失败回执保留，后继入口使用独立的原 Host 进程，未修改准入门或已封存运行源码。此后所有工作均为只读复核与文档更新，无新增输运。

最终[独立保护与证据审计](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 **0 / PASS_INDEPENDENT_EVIDENCE_AND_PRESERVATION_CHECK**：5,269 项非文档路径身份、2,925 份完整 SHA（1,697,687,389 字节）、20 份旧目录、133 份候选文件及十份复用输入均一致；本次与历史共 12 个记录进程组均已消失。审计重新解析四流、重算 V2 分析，并独立重构原 Host 完整验证 stdout，与保存的 SHA/字节数完全一致。此为所列范围的保护与证据核查，不是对全项目所有字节重哈希，也不改变 `STOPPED_NO_RETRY` 或物理资格。

### 309、308、307 上游通量与九条散射供给短测（2026-10-22）

本轮已完成诊断、独立源码审查、唯一短测与完整保存态核验。[RESULT.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-test-20261022/RESULT.json) 的状态为 **`STOPPED_NO_RETRY`**：沿用原 20 秒 wall/CPU、512 MiB RSS 采样停止、300 秒 Host、单线程、128 MiB 输出及一次不重试，复用原十份初始化相关输入，没有重跑 train、rank 或初始化。用户明确授权“本轮磁盘设为 2.25 GiB，继续短测”；[授权记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/BUDGET_AUTHORIZATION.json)和 Host/FD 的两行修改仅适用于本轮，全部历史根、固定预留和其它限额保持不变，前次 2.125 GiB 例外仍仅属于 donorflow。

本轮子进程实际约 **19.9933 秒**、采样峰值 RSS **189.40625 MiB**；含监护开销的阶段记录为 20.1250 秒，Host 总计 37.1791 秒。停止原因是原 wall cap，子进程返回 `-15`，Host 返回 `2`；清理无错误。完整完成内迭代 **1—40**，最后阶段标记为第 **41** 次 `SWEEP_BEGIN`，未观测到其完成；第 40 次更新范数为 `0.401513126349402`，原内迭代阈值为约 `5e-8`。无外迭代完成、`ax_current.xsm` 或最终科学读回，未启动长时间输运。

新增 [upstream 构建入口](${SPOT_ROOT}/runtime/a1b2a3/upstream_build.py)、[Host](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_upstream.py)和独立第五条 `SPOT_UPSTREAM_V1` 流，记录 307/308/309 的旧/新通量、固定裂变源、跨群源、SIGS 与离散算子项，以及向 310/311/312 的九条散射供给。三上游群的内部相互供给与其余 **367 群**分开；原区域量与接受群模态量分开。前 64 次内迭代连续打印，之后每 16 次打印相邻一对；本次 **40 块 / 680 条**全部连续、完整，无采样缺口、冻结、截断或上限标记。第五流为 **624,881 字节**，总日志 **2,159,539 字节**，均低于原 4 MiB/4,096 条及 32 MiB 上限。

[只读分析结果](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/UPSTREAM_ANALYSIS.json)将固定输入、原始日志、保存的类型化记录及下一轮真实输入逐项对齐。40 轮中核对 **1,920 个原始乘积、1,200 个 XS/模态 K、840 个算子系数、117 次旧通量承接、1,170 个原始/模态边传递及 702 个外部源总量传递**，全部精确成立。原四流 **300 + 1,215 + 842 + 720 = 3,077 条**记录的所有非时钟字段与前次 donorflow 一致。完整 [Host 保存态核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/VERIFICATION.json)通过，保留未收敛结论。

**观察到的衰减机制。** [FLUDRV.f](${SPOT_ROOT}/src/FLUDRV.f:238)在这条初始化路径将标量通量初猜设为 1；[FLU2DR64.f](${SPOT_ROOT}/src/FLU2DR64.f:713)每次内迭代保存旧通量后组装散射源。本轮三群第一条旧通量都严格为 `1`，第 40 次新通量分别为 `9.54948004e-9`、`9.01493344e-9`、`6.32525125e-9`。307 第一轮先升到 `1.0884044`，因此不能称三群从第一步起全程单调下降。后段观测支持平坦初猜通过固定群间耦合大幅调整；内迭代不是物理时间。

固定位置 **IR58 / 第 10 层**，第 37→38 次的源变化如下。通量一栏比较第 37 次输入和第 38 次输入，后者已确认严格等于第 37 次更新值；“组内/外部”均指 307/308/309 三群网络。

| 能群 | 旧通量 → 下一轮实际输入 | 通量下降 | 原区域跨群源下降 | 源降幅来自组内 | 源降幅来自外部 |
| --- | --- | ---: | ---: | ---: | ---: |
| 307 | `3.70101539e-8 → 2.53468039e-8` | 31.5139% | 30.7151% | 21.7362% | 78.2638% |
| 308 | `3.63349007e-8 → 2.46868074e-8` | 32.0576% | 31.2951% | 71.5019% | 28.4981% |
| 309 | `2.65013686e-8 → 1.78667586e-8` | 32.5818% | 31.8068% | 72.4862% | 27.5138% |

307 的最大外部供给变化来自 **306、305、304**；308 来自 **306、305、310**；309 来自 **310、306、311**。308/309 的源下降主要由三群内部传递解释，307 则主要由外部供给解释；存在 310/311 的反馈，不能画成单向不断追溯到更小编号能群的原因树。

这 40 轮固定点的原区域裂变固定项、额外自散射调整和 SIGS 均为零；模态裂变固定项非零且恒定，37 轮占各自总模态源的 **0.018535% / 0.016745% / 0.014301%**。原始量为零不代表全空间裂变为零。七项算子系数逐值恒定、内加速未启用，37→38 的模态新通量/总源响应比仅从约 `3.21893/3.10173/2.65475` 变为 `3.21882/3.10162/2.65466`；源减小伴随碰撞、隐式自散射、径向及轴向算子作用共同缩小。该局部加权角方程中，轴向项绝对值加径向项绝对值约为 RHS 绝对值的 **0.35%—0.36%**，这不是全局泄漏份额；SIGS 为零也不代表泄漏为零。模态量带基函数符号，不能与原区域物理源混用。

**九条下游供给。** [固定输入读回](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/UPSTREAM_INPUTS.json)已独立确认第 10 层 `MAT1D=1`（快照索引）；该快照内 IR58 的径向宏观材料索引为 2。宏观 P0 散射系数乘的是上一内迭代通量，不额外乘密度或体积：

| 接受群 | 来自 307 的 XS | 来自 308 的 XS | 来自 309 的 XS |
| --- | ---: | ---: | ---: |
| 310 | 0.030702594668 | 0.105574421585 | 0.222260639071 |
| 311 | 0.011486051604 | 0.053205672652 | 0.141744524240 |
| 312 | 0.001736256760 | 0.010543680750 | 0.034923892468 |

九条边的 `XS × 旧/新通量` 与打印贡献精确相等，第 37 次预测贡献也全部成为第 38 次实际输入。因系数固定，这部分供给减少直接来自被乘通量变小。下表前三列和原区域合计，均以**接受群自身原区域跨群源下降量**为分母；最后一列以接受群模态源下降量为分母，不能混加。

| 接受群 | 307 的贡献降幅占比 | 308 的贡献降幅占比 | 309 的贡献降幅占比 | 三群原区域合计 | 三群模态合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 310 | 8.0085% | 27.5020% | 42.9196% | **78.4301%** | 70.3793% |
| 311 | 2.9684% | 13.7323% | 27.1193% | **43.8199%** | 40.4483% |
| 312 | 0.9247% | 5.6079% | 13.7695% | **20.3021%** | 23.3792% |

这些观测闭合了当前局部通量与散射源的传播链，也显示初猜尚在明显调整；尚未建立完整迭代算子的谱性质、唯一全局原因、最终收敛时间或全局中子平衡。不能据此修改原收敛阈值或把超时结果作为最终轴向解。

构建和检查方面，65 处只读 CALL 可精确擦除回原始五份源码；仅擦除新增八处恢复前版派生源，旧四流日志器保持逐字节前缀。**117 条构建命令 / 97.9275 秒、16 项构建测试、28 项解析/Host/FD 测试及完整 `spot-fast` 通过**；预算两行修改后 28 项相关测试再次通过。候选为 133 文件 / 15,571,658 字节，manifest SHA256 `8ed6241da33015ac54e3b1c8f7a27a635455ee6ee8ab215da447a77eba52ac83`。构建及合成检查阶段没有运行工程输运；本段记录的工程短测仅执行一次。

关键凭证：[PLAN](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/PLAN.json) SHA256 `71f980d59e7a12bbd733174456e2c60deb1920ea4168c5619b2e8fe6b9f4571c`；RESULT SHA256 `9ba047f75878c4ff091976b80836339382eddba65c2cff5092d1a9dd0e699472`；分析报告 SHA256 `1914693bb95e7a8d2eda5da01559ab78a5d8d9569f271dad0d62dd39f0b1232e`。[RUN_TOOLS](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/RUN_TOOLS.json)、[VERIFY_TOOLS](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/VERIFY_TOOLS.json)及 [ANALYSIS_TOOLS](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/ANALYSIS_TOOLS.json)保留实际闭合回执。当前运行和只读检查入口已同步到主 README、运行时说明和验证入口表；已用 PLAN 不可重放。

此前[执行前保护审计](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/PRE_NATIVE_INDEPENDENT_CHECK.json)核对了 5,493 项旧基线、23 棵历史文件树及 148 项本地备份元数据；该预备阶段结果不单独授予资源准入或科学成功。按[精确清理台账](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/TEMPORARY_CLEANUP.json)已删除本轮七个可重建临时路径，共 183,061,242 字节（174.58 MiB），候选、输入和检查证据保留。清理后绝对路径候选核验通过；首次相对路径调用被拒绝的[真实回执](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/POST_CLEANUP_CANDIDATE_TOOLS.json)也保留。临时清理没有改变正式磁盘计费范围。原 `RETENTION.json`、历史科学结果与既有备份未改，本轮未声称已新增备份。

短测后的[最终独立核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：复核 5,488 项受保护文件身份、3,133 份定向完整 SHA、23 棵旧树、148 项备份元数据、133 份候选文件，以及十份原输入和副本的相同内容；无意外变更。12 个历史进程组和本轮子进程组均已退出；实际 RUN / VERIFY / ANALYSIS 回执及唯一执行额度核对通过，原时间、RSS、输出、单线程及不重试限制未变。输出目录含最终 RESULT 和复用输入副本共 **50,193,830 字节**，属于本轮保存证据。核查报告 SHA256 为 `9bf911766ae27d1a3477aa602648a2c77cdad7cc695be1fbb82aae4e40c0b7a7`；未对整个约 44 GiB 项目或大型备份载荷做全量哈希，也未新建备份。

### 306、305、304 上游源与 310、311 反馈短测（2026-10-22）

本轮完成源码构建、准入、唯一一次短测和完整保存态核验。[RESULT.json](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-test-20261022/RESULT.json) 为 **`STOPPED_NO_RETRY`**。原十份输入经校验后复用，没有重算 train、rank 或初始化；原 deck、容差、截面和求解公式不变。用户明确授权“本轮磁盘设为 2.375 GiB，继续短测”，[授权记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/BUDGET_AUTHORIZATION.json)仅适用于新 Host/FD 的磁盘上限两行修改。原计费根、历史文件及固定预留均保留，20 秒 wall/CPU、512 MiB RSS 采样、300 秒 Host、单线程、128 MiB 输出、32 MiB 日志和一次不重试不变。

独立第六条 `SPOT_UPSTREAM306_V1` 流记录 304/305/306 的自身通量与源项、三群内部耦合和其余 367 群供源、向 307/308/309 的九条散射供给，以及 310/311 向 304—309 的十二条反馈。反馈已经包含在外部源中，分析不重复相加。原五条诊断流字节前缀保留，新增调用只读取求解数据；擦除诊断 CALL 后原求解源码逐字节一致。

**实际覆盖范围。** 本轮取得 **32 个完整块 / 736 条新记录**，最后观测为第 33 次 `SWEEP_BEGIN`。watchdog 在 **19.982682 秒**停止子进程，采样峰值 RSS **187.515625 MiB**；阶段总耗时 20.134347 秒包含停止清理，Host 共 40.596049 秒。子进程退出 −15，Host 退出 2，无清理错误；没有重试。第六流 653,169 字节，总日志 2,351,657 字节，无冻结、截断、采样缺口或上限标记。第 32 次更新范数 **0.6674221375815141**，容差约 `5e-8`，外循环尚未完成，没有 `ax_current.xsm` 或最终轴向解。此次没有观测第 37—38 次，以下归因采用实际相邻的 **31→32**；不同轮次在相同限时下完成的迭代数不能直接用来判定收敛性能变化。

**为什么 304—306 仍在下降。** 固定位置 IR58 / 第 10 层的实际输入通量和跨群源如下。通量比较第 31 次输入与第 32 次输入，后者严格等于第 31 次更新值；“三群内部”指另两个 304/305/306 群。

| 能群 | 第 31 次输入 → 第 32 次输入 | 通量降幅 | RAW 跨群源降幅 | 降幅来自三群内部 / 其余 367 群 |
| --- | --- | ---: | ---: | ---: |
| 304 | `2.73344753e-7 → 1.77424156e-7` | 35.0914% | 35.0941% | 27.0309% / 72.9691% |
| 305 | `2.90920969e-7 → 1.88200960e-7` | 35.3086% | 35.1787% | 61.8510% / 38.1490% |
| 306 | `3.25421070e-7 → 2.09382673e-7` | 35.6579% | 35.3774% | 61.6898% / 38.3102% |

三群最初的原区域通量均为 1；304 首次更新为 1.08589，之后才持续下降，不能称为从第一步开始单调衰减。固定裂变源、自群修正、SIGS 和七项离散算子系数在全部 32 次捕获中不变。RAW 固定裂变项在该位置为零，投影后的固定裂变项非零且恒定，第 31 次分别仅占对应模态源入口约 **0.001904% / 0.001602% / 0.001495%**。局部 streaming 与 radial 项绝对值之和约为 RHS 的 **0.2561% / 0.2662% / 0.2968%**，该比例不代表全局泄漏份额。因而观测支持：平坦初猜通过固定散射耦合调整，供给群通量下降使下一次散射源同步下降；不是截面或裂变输入在迭代中不断减小。

外部 RAW 源变化的前三个贡献群分别为 **304←303、302、301；305←303、302、307；306←307、303、302**。这说明三群之外的更小群号供源仍重要，同时 307 对 306 的回馈也明显；当前观测不足以将完整原因归结为单向上游链。这里只确认离散内迭代的局部传播，不解释为物理时间上的中子衰减，也未证明全局迭代谱或最终收敛时间。

**向 307—309 的九条供给。** 使用原宏观 P0 散射系数乘上一内迭代通量，不额外乘密度或体积。下表为各条供给变化占接受群 RAW 跨群源总降幅的比例，分母均取第 31→32 次的实际源变化。

| 接受群 | 来自 304 | 来自 305 | 来自 306 | 三条合计 RAW | 三条合计模态 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 307 | 9.0990% | 20.3752% | 42.6412% | **72.1154%** | 64.2051% |
| 308 | 1.7478% | 5.2018% | 15.2242% | **22.1737%** | 23.5781% |
| 309 | 0.2418% | 0.9342% | 3.8859% | **5.0619%** | 10.7762% |

**310、311 的反馈。** 两个供给群的第 31→32 次输入分别从 `3.14212256e-7` 降至 `1.92547695e-7`、从 `3.06874841e-7` 降至 `1.86178578e-7`。固定反馈系数使其源贡献一起下降。十二条边已对照原 donorflow 流中的真实 310/311 通量，并确认相邻下一次实际贡献等于此前预测。

| 接受群 | 310+311 占 RAW 源降幅 | 310+311 占模态源变化 |
| --- | ---: | ---: |
| 304 | 0.00014683% | 0.00984645% |
| 305 | 0.00145033% | 0.02886268% |
| 306 | 0.01757936% | 0.09849589% |
| 307 | 0.356838% | 0.567209% |
| 308 | 4.408203% | 3.916057% |
| 309 | **23.058466%** | **23.200168%** |

所以 310/311 对 304—306 此时的直接下降贡献很小，对 309 则不可忽略。RAW 与模态是不同坐标下的量，比例分别计算，不能混加。分析将总源变化拆为“304—306 已测贡献、310/311 已测反馈、余项”三个互斥部分；**余项是总变化减去前两项的差额，包含归约舍入差，不是对其余所有群的独立逐项捕获**。对 307—309，余项还包含它们三群之间的相互供源，并非全部来自更小编号的群。最后第 32 次记录的 next 值仍只是第 33 次供源预测，不能当作第 33 次真实捕获。

**核验与保留。** [保存态分析](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/UPSTREAM306_ANALYSIS.json)与[固定输入读回](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/UPSTREAM306_INPUTS.json)对齐原始日志、类型化记录和真实下一次输入；其中 1,536 个 RAW 乘积、960 个 XS/K、672 个算子系数、93 次通量承接、930 个边传递及 558 个外部源传递均通过。新增反馈还核对了各 768 个系数/乘积/供给通量见证及 744 个相邻 RAW/模态传播。原五流 **244+863+692+576+544=2,919 条**共同记录的全部非时钟字段与前次 upstream 一致。

新增构建测试 17 项、读取与 Host 测试 32 项及完整 `spot-fast` 通过；预算两行修改后再次通过 32 项相关测试。独立源码构建的 117 条命令全部成功，候选为 133 文件、15,643,324 字节。[完整 Host 只读核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/VERIFICATION.json)实际退出 0，状态为 `PASS_SAVED_UPSTREAM306_EVIDENCE`，不改变短测停止或未收敛结论。构建、源码审查、RUN、ANALYSIS 和 VERIFY 的真实工具回执均保存在同一计划目录；未启动长时间输运计算。

关键凭证：[PLAN](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/PLAN.json) SHA256 `c28b910f13607561e85719531de50d3f62e06995f8f4d24061673ab8c57bd7d6`；RESULT SHA256 `79b6a2ad5e462779eb32066c6b22418ae6a7b180e30d7e3383a38d143880c399`；分析报告 SHA256 `1e1b31b68b4a630367b8bcaf3fda107837902d70bc22ececc9a3014ffd21087a`。运行与只读检查入口已同步到三个 README；已用 PLAN 不可原地重跑。

[独立科学读回](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/SCIENCE_REVIEW.json)实际退出 0，重新解析完整日志并独立复算供源、反馈和互斥分区，确认上述结果及边界。其 SHA256 为 `2c345e927862386782b32fd0a12daf01f8a51cb234abda8d239f2d6f8a635073`。按[临时清理记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/TEMPORARY_CLEANUP.json)已移除本轮五个可重建的 `/private/tmp` 编译及合成测试目录，共 **183,378,885 字节（174.88 MiB）**。首次清理因临时目录多出一份 4,857 字节的审计模板生成器而在删除前拒绝，核对新增文件后才清理，原拒绝回执保留。清理后绝对路径候选核验再次退出 0，正式候选、输入、输出和证据身份未变，磁盘计费范围未缩减。本轮输出含 RESULT 和十份输入副本共 **51,766,023 字节**；未新建备份。

最终[独立保留核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：5,701 项基线中 5,696 项受保护文件身份、3,330 份定向完整 SHA、26 棵旧树、2,249 项原科学输入保护记录和 148 项备份元数据均保持一致；其余五项是本轮获准更新的文档与快速测试入口。133 份候选文件、十份原输入及其副本、1,214 个 PLAN/RESULT 唯一文件绑定核验通过，13 个历史进程组及本轮子进程组均已退出，无意外变更。原 `RETENTION.json` 和既有备份未改，未对整个约 44 GiB 项目或大型备份载荷做全量哈希。最终核查 SHA256：`4e5bcf14a015c04ffb669e6ca68b1c977d20e657b0c8151df3982d0062cebc00`。

### 303、302、301 上游供源与 307 反馈短测（2026-10-23）

本轮复用原十份成功输入，未重跑 train、rank 或初始化。用户单独批准本轮 **2.375 GiB** 磁盘上限后，只应用新 Host/FD 的两行预算补丁；保留原 87 个计费根、历次后继目录、外部依赖与预留。20 秒轴向、512 MiB 采样 RSS、300 秒 Host、单线程、一次不重试及 128 MiB 输出上限保持不变。独立源码准入通过后执行了一次短测：子进程 **19.978169 秒**、采样峰值 **188.171875 MiB**，Host 保存结果前累计 **39.341153 秒**，因自有子进程时间上限停止。

新增独立 [upstream303 构建入口](${SPOT_ROOT}/runtime/a1b2a3/upstream303_build.py)、[Host](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_upstream303.py)及第七条 `SPOT_UPSTREAM303_V1` 流，捕获 301/302/303 自身通量与源项、向 304/305/306 的九条供给，以及 307 向这六群的六条反馈。307 通量见证取自原第五流，反馈只有 `j1` 字段，且已计入外部源。新增 81 个 CALL 可擦除恢复原数学源码；截面、初始化和容差未修改。

**实际进度与边界。** 本轮完整记录内迭代 1—40，新流 **920 条事件、733,042 字节**，无缺块、截断或追踪上限。第 40 次更新范数 **0.401513126349402**，仍远高于 `5e-8`；最后可见边界是第 41 次 `INNER_BEGIN`。没有第 41 次完整更新、外循环完成或 `ax_current.xsm`，结果仍为 `STOPPED_NO_RETRY`。以下采用实际相邻的 **第 39 次输入→第 40 次输入**，即第 39 次更新的传播；第 40 次记录中的 next 尚未得到第 41 次真实输入确认。

**301—303 为何持续下降。** 三群在固定位置 IR58、第 10 轴向单元从 P0=1 的平坦初猜出发，首轮即降至 0.61217、0.67788、0.75736；40 次已观测更新均下降。固定裂变项、截面与算子系数保持不变；第 39 次模态固定裂变仅占求解入口源幅度约 0.04571%、0.04183%、0.03903%。模态通量/入口源响应比在第 39、40 次间分别保持约 2.735、2.813、2.898；局部 streaming 与 radial 项绝对值之和仅约为 RHS 的 0.2483%、0.2690%、0.2883%。这些证据支持固定耦合下输入源的持续调整，并非截面漂移或本地泄漏项突然增大。

| 群 | 输入通量降幅 | RAW 跨群源降幅 | 模态跨群源幅度降幅 | 三群内部供源占 RAW 源降幅 | 三群外部供源占 RAW 源降幅 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 301 | 23.9008% | 23.1025% | 21.8875% | 28.0440% | 71.9560% |
| 302 | 24.5974% | 23.6241% | 22.5332% | 46.2832% | 53.7168% |
| 303 | 25.2339% | 24.1784% | 23.1362% | 44.8793% | 55.1207% |

对 301，外部 RAW 源变化最大的供给群为 **300、299、304**；对 302 为 **300、304、299**；对 303 为 **304、300、305**。模态排序分别为 300/290/299、300/304/290、304/300/305。供给群通量降低，固定散射系数将其传播到下一次实际源项；这里包含双向回路，不能解释成单向的编号链。原初猜不是收敛谱，内迭代也不是物理时间；这仍是局部源传播解释，未建立全局唯一根因、全局中子平衡或最终收敛时间。

**向 304—306 的供源及 307 反馈。** 下表均为各条已测边对接受群第 39→40 次 RAW 总跨群源降幅的贡献，三群供源与 307 反馈互斥：

| 接受群 | 来自 301 | 来自 302 | 来自 303 | 三群合计 | 来自 307 反馈 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 304 | 11.1185% | 18.2854% | 30.4211% | **59.8250%** | 0.8601% |
| 305 | 4.6206% | 8.6466% | 16.2395% | **29.5067%** | 4.2435% |
| 306 | 1.6394% | 3.5384% | 7.6244% | **12.8023%** | **20.7033%** |

三群供源在模态坐标下的合计贡献分别为 **51.5205%、23.3720%、13.3449%**；307 反馈分别为 0.9097%、3.5829%、**21.0723%**。307 对 301/302/303 的 RAW 源降幅贡献仅为 **0.00986%、0.03809%、0.14609%**，模态贡献为 0.05693%、0.11685%、0.26082%；它对核心三群此时很小，对 306 则不可忽略。RAW 与模态比例不能混加；反馈是已有 external 的子集，不能再次加到总源上。其余源变化按总变化减去这两组已测边计算，含归约舍入差，并非独立捕获所有剩余群；对 304—306 还包括它们之间的相互供源。

**测试与独立复核。** 17 项构建测试、34 项读取器/Host/FD 测试及完整 `spot-fast` 通过，预算修改后再次通过 34 项。快速检查含原有短程 native 回归组件。七流合成日志 29,873,703 字节低于 32 MiB 上限；独立源码构建 117 条命令全部成功，新候选为 133 文件、15,711,261 字节。固定输入读回及[保存态分析](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/UPSTREAM303_ANALYSIS.json)验证 1,920 个 RAW 乘积、1,200 个 XS/K、840 个算子系数、117 次通量承接、1,170 个边传播和 702 个外部源承接；反馈另外各有 480 个系数、乘积、供给通量见证及 468 个相邻传播检查。原六条流的 **244+863+692+576+544+736=3,655 条**共同记录非时钟字段逐值一致；不把旧轮次没有捕获的第 33—40 次说成旧证据。[独立科学读回](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/SCIENCE_REVIEW.json)实际退出 0，重新解析日志、复算供源与反馈，确认这些结论。

**本次回读兼容问题与修复。** 原始日志为 3,708,778 字节，但展开诊断结构后的 RESULT 为 20,752,975 字节。原 Host 已先保存 `STOPPED_NO_RETRY`，随后在末尾 `pf.read_json` 的旧 16 MiB 门处拒绝，真实 CLI 退出 **1**，不能称作正常退出 2。保留全部原始文件后，新增[专用只读恢复入口](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/VERIFY_SAVED_METADATA_RECOVERY.py)：只为本次精确路径、完整身份、SHA 和字节数的 RESULT 使用 32 MiB 上限；AST 逆变换确认仅替换原 `verify` 的一个 RESULT 读取点，其余检查及默认元数据门不变。平台信息真实探测后禁止子进程，审计副本显式计费，不修改原 Host/pf 全局或 PLAN。14 项短测试覆盖真实超过 16 MiB 的 JSON、错误路径/身份/摘要/大小、链接、上限和进程拒绝。

[完整保存态恢复核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/VERIFICATION.json)真实退出 0，状态 `PASS_SAVED_UPSTREAM303_EVIDENCE_RECOVERY`，耗时 39.488086 秒，审计进程 RSS 高水位 343,900,160 字节（327.97 MiB）。含额外审计副本的磁盘计费为 2,414,575,265 字节，低于本轮上限 2,550,136,832 字节。其 SHA256 为 `8bc15cc3d5867b832988c865de7aa1913c7e5d837709679ad57bb23aa5acf16c`；原 CLI 的 16 MiB 限制仍在，应使用 README 的专用保存态入口，不可重跑已用 PLAN。该核验没有重启 native，不授予科学验收。

关键凭证：[PLAN](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/PLAN.json) SHA256 `c488b03a2cf1237d04ba41dcd6e5602044c6c44fe17178773a8846430c83d3fc`；[RESULT](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-test-20261022/RESULT.json) SHA256 `dbd9cc1cbb05439faecbb12e7bf27648fa7139f18c81474b49f7ccfe0e732c58`；分析 SHA256 `ad48f1c5c86b8f9d04a8721275803032be7ce8bba78f31b9f99d5a1f343f45f1`；独立科学读回 SHA256 `cb716a5fc35cf0745c45e399d3eceb28a7eca87270d528c35276b1e520e2d037`。目录名保留准备日期 20261022，本文实际执行归档为 2026-10-23。

本轮输出含 RESULT 与十份输入副本共 **61,019,392 字节**。五个可重建临时构建与合成测试目录已在准入前按[清理记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/TEMPORARY_CLEANUP.json)删除，共 186,345,247 字节（177.71 MiB）；清理后正式候选验证通过。本轮未删除历史输入或结果，未改 `RETENTION.json` 或既有备份，未新建备份，未启动长时间输运。

最终[独立保留核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/FINAL_INDEPENDENT_CHECK.json)实际退出 0：5,911 项基线中 5,906 项受保护文件身份、3,529 份定向完整 SHA（1,898,219,879 字节）、29 棵旧树、2,249 项原科学输入保护记录和 148 项备份元数据均保持一致；另五项为允许更新的文档与快速测试入口。133 份候选文件、十份原输入及副本、1,372 个 PLAN/RESULT 唯一绑定核验通过，14 个旧进程组及本轮子进程组均已退出，无意外变更。该检查没有对整个约 44 GiB 项目或大型备份载荷做全量哈希。最终报告 SHA256：`32ec1c5701216e264db6c855881812ca873c89a6d3fa38bb66f27c3f70d31920`。

### 300、299、298 上游供源与 304、305 反馈短测（2026-10-23）

本轮复用原 **10 份、36,524,992 字节**的成功输入，没有重跑 train、rank 或初始化。用户明确批准仅本轮 **2.5 GiB（2,684,354,560 字节）**磁盘工作集；原 87 个计费根、历次后继目录、外部依赖与预留继续计入。20 秒轴向、512 MiB 采样 RSS、300 秒 Host、单线程、一次不重试、128 MiB 输出及 32 MiB 日志限制不变。独立源码准入通过后，仅执行一次短测：自有子进程 **19.974187 秒、194.8125 MiB** 采样峰值 RSS，Host 保存结果前累计 **40.179458 秒**，因子进程墙钟上限停止。采样 RSS 不等同于瞬时硬内存上限。

新增 [upstream300 构建入口](${SPOT_ROOT}/runtime/a1b2a3/upstream300_build.py)、[Host](${SPOT_ROOT}/validation/axial_material/a1b2a3_axial_upstream300.py)和第八条 `SPOT_UPSTREAM300_V1` 流。它捕获 298/299/300 的通量、内部与外部散射源，向 301/302/303 的九条供给，以及 304/305 向这六群的十二条反馈。反馈供给通量取自原第六流的实际 STATE；每条反馈只有 `j1/j2` 两个供给字段。五份数学源码共有 89 个日志 CALL，擦除本轮新增的八个恢复前轮派生源码，擦除全部恢复原数学源码；原七流 logger 是逐字节前缀。科学 deck、初始化、截面与容差不变。

**实际进度。** 完整记录第 1—39 次内迭代，新流 **897 条事件、795,936 字节**，无截断、缺块或追踪上限。第 39 次更新范数 **0.43944452656712574**，仍高于实际阈值 `5.000000058430487e-8`；最后可见边界为第 40 次 `SWEEP_BEGIN`。没有第 40 次完整更新、外循环完成或 `ax_current.xsm`。以下比较实际相邻的 **第 38 次输入→第 39 次输入**，即第 38 次更新的供源传播；第 39 次记录中的 next 只是对未捕获的第 40 次输入的预测。

**三群下降的直接机制。** IR58、第 10 轴向单元的初始 P0 都为 1，首轮新值分别为 **0.405443、1.120945、1.831133**。298 在全部 39 次观测更新中下降；299、300 首轮上升，此后第 2—39 次下降。三群跨群散射源在相邻观测间均下降。全部观测中的固定裂变项、静态算子系数与散射系数保持不变，内加速标记为 0。第 38 次模态固定裂变只占求解入口源幅度 **0.03837%/0.04563%/0.05150%**；真实下一次输入逐值承接上一轮新通量，固定散射系数乘以变小的供给通量，得到变小的散射供给。

| 群 | 输入通量降幅 | RAW 跨群源降幅 | 模态跨群源幅度降幅 | 三群内部供源占 RAW 源降幅 | 三群外部供源占 RAW 源降幅 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 298 | 24.5373% | 23.7844% | 22.4574% | 24.8794% | 75.1206% |
| 299 | 24.4388% | 23.9269% | 22.3566% | 38.2177% | 61.7823% |
| 300 | 24.7537% | 24.4584% | 22.6488% | 42.1475% | 57.8525% |

298、299 外部 RAW 源下降最大的供给群都是 **291、290、295**；300 则是 **301、302、291**，其中 301、302 合占 300 总 RAW 源降幅约 **26.37%**。模态排序分别为 290/291/289、290/289/291、290/301/289。源变化存在双向耦合，不能当作单向群编号链。局部模态 `(|streaming|+|radial|)/|rhs|` 在第 38 次分别约 **2.3029%、0.1882%、0.2629%**；泄漏项并非零，也不能把该比值解释为全局中子损失份额。这些记录支持平坦初猜在固定耦合下持续调整的局部机制，尚未确定全局唯一根因、最终能谱或剩余收敛时间。

**向 301—303 供源及 304、305 反馈。** 下表以各接受群自身的第 38→39 次 RAW 总跨群源降幅为分母：

| 接受群 | 来自 298 | 来自 299 | 来自 300 | 三群供源合计 | 来自 304+305 反馈 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 301 | 1.9553% | 10.7667% | 47.3682% | **60.0902%** | 4.8688% |
| 302 | 0.9611% | 5.8682% | 30.1255% | **36.9547%** | 12.0722% |
| 303 | 0.4280% | 2.9323% | 17.9177% | **21.2780%** | **29.7822%** |

模态坐标下三群供源合计占 **47.9004%、27.7977%、17.2459%**，304+305 反馈占 **3.6260%、9.5968%、28.6861%**。两供给群自身通量也下降，反馈继续减弱。反馈对核心 298/299/300 的 RAW 源降幅贡献仅为 **0.01490%、0.09125%、1.53663%**，模态贡献为 **0.05809%、0.17318%、1.23396%**；对 303 则不可忽略。RAW 与模态比例分开核算，模态符号还受 POD 基底符号影响。反馈已经是 external 的子集，不能重复加到总源；其余源变化由总变化减去两组互斥贡献得到，含归约舍入差，并非独立捕获所有剩余供给群。

**构建和相关检查。** 18 项构建测试、43 项读取器/Host/FD 测试及完整 `spot-fast` 通过；应用已批准预算后，43 项再次通过。快速回归包含原有短程 native 组件。八流合成日志 **32,912,732 字节**低于 32 MiB，总新流 3,039,029 字节、149 块/3,427 事件，另验证冻结群与显式采样间隔。117 条编译命令全部成功，但最初整体构建 CLI 在封存阶段因拼写错误退出 **1**；修正新构建器并补测试后，验证已编译产物与派生源码一致，重新封存和独立候选核验均退出 **0**，未重新编译或掩盖原失败回执。正式候选为 **133 文件、15,804,090 字节**，见 [BUILD_TOOLS](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/BUILD_TOOLS.json)。

[保存态分析](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/UPSTREAM300_ANALYSIS.json)验证 1,872 个 RAW 乘积、1,170 个 XS/K、819 个静态算子项、114 次通量承接、1,140 个相邻边传播和 684 个外部源承接；反馈另有各 936 个系数、乘积和供给通量见证，以及 912 个相邻传播检查。[独立科学复算](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/SCIENCE_REVIEW.json)重新解析日志并核对这些量，实际退出 0。原七流 **293+1,210+831+702+663+897+897=5,493 条**共同记录的全部非时钟字段与 upstream303 一致；不使用上一轮多出的第 40 次完整记录填补本轮观测。

**RESULT 读取问题已在新入口修复。** 新 Host 使用路径、完整身份、SHA、长度、`O_NOFOLLOW` 和前后 FD 身份检查，仅允许读取当前固定 RESULT 或精确绑定的旧 upstream303 RESULT，上限严格小于 32 MiB。其他元数据仍使用原 16 MiB 门，旧源码与失败记录不变。本轮 **25,352,813 字节** RESULT 正常保存和读回，原 CLI 按 `STOPPED_NO_RETRY` 退出 **2**。[完整 Host 保存态核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/VERIFICATION.json)退出 0；[展示入口](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/VERIFY_SAVED_COMPACT.py)实际调用原 Host 独立子进程检查全部数据，只缩略标准输出，不替代检查。没有再次启动输运。

关键凭证：[PLAN](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/PLAN.json) SHA256 `dfc7fbf4ba805e0add75456238da394cfa76c272006fc63c55dc8cddf5851eed`；[RESULT](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-test-20261023/RESULT.json) SHA256 `b71d3e2c2c0f8903ab996c81cbededbf5137039f2fc415e286c76979dfa97d82`；分析 `50c8e43a00622aacb6887da42102fa08f1c280ac18da08ddb13fea12911e7294`；完整保存态核验 `a656d185075410e400e4dc2007567efc8c8f8d79599209ba9ec12d4ef97a5f72`；独立科学复算 `bee925cc6c00a507247e89ac22dbec3649052eb487ea0032de2213d57f109b0c`。

本轮输出含 RESULT 与十份输入副本共 **66,335,877 字节**，低于 128 MiB。已仅清理本轮五个自建临时构建/合成测试目标，共 **169,071,925 字节（161.24 MiB）**；[清理结果](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/OWNED_TEMP_CLEANUP_RESULT.json)确认正式候选全部 SHA 与身份不变、清理前后核验通过。原始工具失败回执、必要合成测试源码和结果均保留。未删除历史输入或结果，未改 `RETENTION.json` 或既有备份，未新建备份，未启动长时间输运。

最终[独立保留核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/FINAL_INDEPENDENT_CHECK.json)实际退出 0：6,132 项基线中 6,127 项受保护身份、3,739 份定向完整 SHA（1,977,701,377 字节）、32 棵旧树、2,249 项原科学输入保护记录及 148 项备份元数据均一致；五项例外为本轮文档与快速检查入口。133 份候选文件、十份原输入及副本、1,533 个 PLAN/RESULT 唯一绑定核验通过，15 个旧进程组、本轮子进程组和 Host 进程组均已退出，无意外变更。该检查没有全量哈希约 44 GiB 项目或大型备份载荷，也不扩张既有备份范围。报告 SHA256：`de2ea98b5963f6f1557c1d1c649a0f5b75b76882775a103726522026e03f66f7`。

### 297、296、295 上游供源与 301、302 反馈短测（2026-10-23）

本轮复用原 **10 份、36,524,992 字节**的成功输入，没有重跑 train、rank 或初始化。用户批准仅本轮 **2.5 GiB（2,684,354,560 字节）**磁盘工作集；新 Host/FD 只应用两行预算修改，原 87 个根、全部后继目录、外部依赖和预留完整计入。20 秒轴向、512 MiB 采样 RSS、300 秒 Host、单线程、一次不重试、128 MiB 输出、32 MiB 日志及 8 MiB 源码/控制文件限制均不变。源码准入通过后，只执行一次短测：自有子进程 **19.977966 秒、191.578125 MiB** 采样峰值 RSS，Host 保存结果前累计 **42.105659 秒**，因墙钟上限停止。采样 RSS 不等同于瞬时硬内存上限。

新增独立第九条 `SPOT_UPSTREAM297_V1` 诊断，覆盖 295/296/297 自身源项、向 298/299/300 的九条供给及 301/302 向六群的十二条反馈。原八流逐字节保留；反馈通量取原第七流实际 STATE，接受群状态取原第八流。新流限额仍为 4 MiB/4,096 事件。五份数学源码共 97 个日志 CALL；移除本轮八个恢复 upstream300 派生源码，移除全部恢复原数学源码。deck、初始化、截面和容差未变。

**实际进度。** 完整记录第 1—36 次内迭代，新流 **828 条事件、734,819 字节**，没有截断、缺块、采样间隔或追踪上限。第 36 次更新范数 **0.5315153620121567**，高于实际阈值 `5.000000058430487e-8`；最后可见为第 37 次 `SWEEP_BEGIN`，没有外循环完成或 `ax_current.xsm`。原 CLI 按 `STOPPED_NO_RETRY` 正常退出 **2**。以下只比较实际相邻的 **第 35 次输入→第 36 次输入**；第 36 次记录中的 next 是对未完整捕获第 37 次输入的预测，不借用前轮 upstream300 的后续记录。

**持续衰减的直接机制。** IR58、第 10 轴向单元的初始 P0 均为 1，三群首轮新值分别为 **0.287351、0.110215、0.208932**，第 1—36 次更新全部下降。初始八径向区域的 rank 1 拟合最大绝对误差分别约 **0.581727、0.445695、0.266709**，平坦初猜不是已收敛能谱。全部观测中的散射系数、七项静态算子系数和固定裂变项保持不变，内加速标记为 0；实际下一次输入逐值承接上一轮新通量，较小的供给通量乘以固定散射系数，形成较小的下一次散射供给。

| 群 | 输入通量降幅 | RAW 跨群源降幅 | 模态跨群源幅度降幅 | 内部两群占 RAW 源降幅 | 外部供源占 RAW 源降幅 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 295 | 30.7850% | 29.4453% | 28.9057% | 3.0486% | 96.9514% |
| 296 | 30.8256% | 29.5815% | 28.9166% | 10.8360% | 89.1640% |
| 297 | 30.7616% | 29.6381% | 28.8252% | 10.2958% | 89.7042% |

295、296 的外部 RAW 源降幅前三供给群均为 **290、291、292**，297 为 **290、291、299**；模态前三均为 **290、291、289**。290+291 合计解释三群总 RAW 源降幅的约 **74.134%、61.897%、55.389%**，模态为 **62.508%、51.472%、46.416%**。因此本轮三群的持续下降主要随更上游供源下降传播，尚未证明 290、291 持续下降的全局根因。

RAW IR58 的 fixed/self_adjust/SIGS 均为零，但模态固定裂变非零且保持不变，第 35 次只占求解入口源幅度约 **0.00863%、0.01057%、0.01281%**。本轮泄漏项不能忽略：第 35 次局部模态 `(|streaming|+|radial|)/|rhs|` 分别约 **23.43605%、16.17312%、9.07803%**，不能沿用前轮的小泄漏结论，也不能把这个局部比值当作全局中子损失份额。当前证据支持固定耦合下的局部迭代传播，不代表物理时间衰减、唯一全局原因、最终能谱或剩余收敛时间。

**向 298—300 的供源和 301、302 的反馈。** 下表以接受群自身第 35→36 次 RAW 总跨群源降幅为分母：

| 接受群 | 来自 295 | 来自 296 | 来自 297 | 三群供源合计 | 来自 301+302 反馈 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 298 | 7.1622% | 2.7407% | 5.1313% | **15.0342%** | 0.6640% |
| 299 | 6.5387% | 2.6098% | 5.0209% | **14.1693%** | 2.9599% |
| 300 | 3.3915% | 1.4700% | 2.9947% | **7.8562%** | 28.1775% |

模态下三群供源合计占 **13.1847%、8.7281%、4.0526%**，301+302 反馈占 **0.5807%、1.9610%、22.2219%**。反馈对核心 295/296/297 的 RAW 源降幅仅占 **0.05757%、0.14875%、0.28293%**，模态占 **0.08779%、0.18338%、0.30409%**；对接受群 300 则不可忽略（RAW **28.1775%**）。两反馈群自身通量也下降。反馈本来就是 external 的子集，采用互斥分解，不能再叠加到外部总源。其余贡献用总变化减去已观测贡献得到，包含归约舍入差，不是独立捕获所有剩余供给群。

**构建和相关检查。** 18 项构建测试、44 项读取器/Host/FD 测试和完整 `spot-fast` 均通过；应用已批准预算后，44 项再次通过。快速回归包含原有短程 native 组件。九流合成主日志 9,703,198 字节、68 完整块/1,564 事件，含两个明确采样间隔；冻结群、独立字节上限及超过总 32 MiB 的拒绝检查通过。117 条编译命令、完整构建封存和独立候选核验均正常退出 0，正式候选 **133 文件、15,851,908 字节**。

独立源码审查首次因沿用前轮合成检查计数而退出 1；只修正审查脚本中的计数为本轮 68 块、65 对相邻采样（RAW 乘积 3,672、反馈见证 1,632、传播边 1,755），原科学源码、限制和合成日志未改，重新冻结后审查退出 0，随后才执行唯一短测。原失败回执保留。

保存态分析核对 **1,728** 个 RAW 乘积、**1,080** 个 XS/K、**756** 个静态算子项、**648** 个外部 XS、**105** 次通量承接、**1,050** 个相邻边传播和 **630** 个外部源承接；反馈另有各 **864** 个系数、乘积和通量见证，以及 **840** 个相邻传播检查。原八流 **272+883+736+648+612+828+828+828=5,635 条**共同记录的全部非时钟字段与 upstream300 一致。独立科学复算重新解析原始日志并逐项验证以上结果，退出 0。

**保存态核验与无损归档。** 第一遍完整 Host 保存态核验因源码/控制文件计费 **8,403,938 字节**、超原 8 MiB 限额 **15,330 字节**而拒绝；总磁盘、输出和其他门均通过。只将本轮未被冻结的派生分析 JSON 从 **1,367,540** 字节无损 gzip 为 **232,067** 字节，严格限长、单成员、EOF、无尾随数据并逐字节及 SHA 验证后，退休唯一冗余 plain 副本。原始 RESULT、日志、冻结 PLAN、生成器和首次科学审查均未变。随后一次只读核验因未通过 `spot-env.sh` 加载原环境而拒绝，失败回执也保留；通过原环境入口重跑完整 Host 核验退出 0，归档格式下的独立科学复算亦退出 0。没有放宽 8 MiB 或任何运行限制，没有重跑输运。

归档分析：[UPSTREAM297_ANALYSIS.json.gz](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/UPSTREAM297_ANALYSIS.json.gz)；原解压内容 SHA256 `904ccea74205eda66c7fc84bd11709b1639eb1a8013f17e02ea8f655ccd5c631`，gzip SHA256 `2c0d599126660d0c5e8a0d2f675ecf03fa86c3d8428797435cf173957d067561`。[无损归档凭证](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/ANALYSIS_ARCHIVE.json)记录唯一退休路径；[归档科学复算](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/SCIENCE_REVIEW_ARCHIVE.json)绑定当前 gzip 与原完整内容；[完整 Host 核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/VERIFICATION.json)由原 Host 独立进程完成，展示入口只缩略 stdout。原科学复算的 plain 文件身份仅代表归档前历史状态。

关键凭证：[PLAN](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/PLAN.json) SHA256 `36676fb2e46163645ca443e724ccfed6948cb042aebed8fbd99ed7b48944ef07`；[RESULT](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-test-20261023/RESULT.json) SHA256 `e2674ba0c1da2d827c3c7f5c41fb694e402ee1bce3b72be1b6becfcbc0d0730a`（27,742,705 字节）；候选 manifest SHA256 `d64b4f982e792b5bfca3f818bf9cb4c08cc5cd25518e76f3c5387f98509a3ef5`。当前、精确旧 upstream300、精确旧 upstream303 三份固定 RESULT 使用严格小于 32 MiB 的有界读取，其余元数据仍用原 16 MiB 门。

本轮输出含 RESULT 与十份输入副本共 **69,026,447 字节**，低于 128 MiB，原始轴向日志 **4,726,103 字节**。正式候选和 23 份必要构建/合成证据封存后，仅清理本轮四个自建临时目标（build、export、fixture、bytecap），共 **4,748 文件、153,817,898 字节**；[清理记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/TEMPORARY_CLEANUP.json)确认候选 133 文件完整 SHA 与身份前后不变。旧输入、历史结果和原始工具失败回执保留，未改 `RETENTION.json` 或既有备份，未启动长时间输运。

最终[独立保留核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/FINAL_INDEPENDENT_CHECK.json)实际退出 0：6,364 项基线中的 **6,359 项受保护身份**、**3,960 份定向完整 SHA（2,065,137,947 字节）**、35 棵旧树、2,249 项原科学输入保护记录、148 项备份元数据和 6 份小型备份 SHA 锚均一致；五项例外仅为允许更新的文档与快速测试入口。133 份候选文件、十份原输入及副本、1,694 个 PLAN/RESULT 唯一绑定通过，16 个旧进程组及本轮子进程组和 Host 进程组均已退出，无意外变更。精确复核分析 gzip 与原内容的无损关系，并保留首次源码审查失败、两次保存态核验拒绝及后续真实成功。报告 SHA256：`598ec1de1c3faab99ee4b38efcc4d4b3175e01ae812f65052ecb5fad342bc59b`。本核查未全量哈希约 44 GiB 项目或大型备份载荷；既有冻结备份没有自动包含本轮及其他尚未补备的后继结果。

### 294、293、292 上游供源与 298、299 反馈：准入通过，监视权限失败（2026-10-23）

已补齐独立第十条 `SPOT_UPSTREAM294_V1` 诊断源码，覆盖 292/293/294 自身源项、向 295/296/297 的九条供给及 298/299 向六群的十二条反馈。接受群实际 STATE 取原第九流，反馈供给通量取原第八流；原九流 logger 是完整字节前缀。五份数学源码共有 **105 个日志 CALL**，擦除本轮八个恢复 upstream297 派生源码，擦除全部恢复原数学源码。新流 4 MiB/4,096 事件、总日志 32 MiB、输出 128 MiB 的限制保持不变。

**构建和检查已通过。** 18 项构建测试、47 项读取器/Host/FD 测试和完整 `spot-fast` 均退出 0。Host 测试首次沿用旧流编号的夹具使一项负例失败；修正为第九流实际接受群并补齐三项前序闭包/伪回执/计费根检查后，47 项通过，原失败凭证保留，未削弱读取器断言。主十流合成日志 **11,088,679 字节**，含 68 完整块/1,564 事件和两个明确采样间隔；冻结分支、独立字节上限和事件上限通过。合成算术核对 3,672 个 RAW 乘积、195 次相邻通量承接、1,755 个相邻 RAW/模态供给边。117 条编译和链接命令全 0，完整构建 CLI 与独立候选核验均正常退出 0，耗时 **98.1648 秒**，没有执行工程输运。

[正式候选](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-runtime-20261023)为 **133 文件、15,916,101 字节**，manifest SHA256 `c4c257aea2cda4b832d5873bb089ae2f275931d74771d5097fb3d14522db770d`。实际构建/合成回执和必要源码见 [BUILD_TOOLS](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/BUILD_TOOLS.json)；从原初始化读回 292—299 的类型、截面和算子已通过，见 [静态输入报告](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/UPSTREAM294_INPUTS.json)。新 Host 已核对前序 297 的 160 项完整绑定及其真实保存态核验回执；既有 gzip 分析是事后科学证据，不将已经退休的 plain 文件伪装为运行依赖。三份旧 RESULT 和当前固定 RESULT 的读取均严格小于 32 MiB，通用元数据仍保持原 16 MiB 门。

为避免重现前轮控制文件额度超限，新分析器将直接独占写出无损 gzip，并提供限长、单成员、EOF、无尾随数据和解压内容 SHA 检查；不会删减分析字段或放宽原 **8 MiB** 源码/控制文件限额。正式候选和 24 份必要构建/合成凭证封存后，仅清理本轮四个自建临时目标（build/export/fixture/bytecap），共 **4,751 文件、154,354,603 字节**；[清理记录](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/TEMPORARY_CLEANUP.json)确认 133 候选文件完整 SHA 和身份前后相同、清前后独立验证通过。原输入、历史结果、旧归档、`RETENTION.json` 和备份未修改。

**本轮额度已获授权并应用。** 用户明确同意仅本轮 **2.625 GiB（2,818,572,288 字节）**；新 Host/FD 的两行预算补丁已应用，47 项相关测试再次通过。[核账](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/RESOURCE_ESTIMATE.json)保留原 87 个根、全部 125 个当前计费根、外部依赖和原预留；完整包络为 **2,765,441,470 字节（2.57552 GiB）**。实际 prepare 和独立正式源码审查均退出 0：[PLAN](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/PLAN.json) SHA256 `0c75775cb6eb6d76d285eb1a6397e72937cc910711c9b4d34c0be375df4a560a`；[SOURCE_REVIEW](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/SOURCE_REVIEW.json) SHA256 `e3fff775164be5515f2edfd32002cbecb53f906121b19b4dff67915e6292898c`。20 秒轴向、512 MiB 采样 RSS、300 秒 Host、单线程、一次不重试及全部原预留均未放宽。

**唯一尝试在监视程序处失败，未取得求解观测。** [RESULT](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-test-20261023/RESULT.json) 为 `STOPPED_NO_RETRY`，Host 实际退出 2；SHA256 `34f9dbd239300079f74eab0f1f7c84550c4f1954e09d93b855e3ebfc6daab05d`，73,200 字节。Python FD 子进程 PID 22753 已创建，但监督器首次执行 `/bin/ps -o rss= -p 22753` 即得到 `PermissionError: Operation not permitted`，随后终止自有进程组，子进程返回 −15。监督器约 **0.2860 秒**、阶段约 **0.4608 秒**、整次 Host 约 **23.5595 秒**；这是执行权限失败，不是达到 20 秒求解上限。RSS 字段 0 表示没有取得采样，不能解释为实际零内存。

原封存 FD 代码必须先写入并 `fsync` 执行前回执，再通过唯一 `execve` 进入 Dragon；实际 `axial.FD_before_exec.json` 不存在、`axial.log` 为 **0 字节**、`ax_current.xsm` 不存在。因此正常封存路径未到 Dragon 执行，十条诊断流均无事件，不能判断 292—294 的衰减、九条供给或十二条反馈。没有运行本轮科学分析和科学审查，也没有生成分析 gzip；最新实际科学结论仍限于上一节 upstream297。没有重试或长时间输运。

**失败证据与输入核验通过。** 原 Host 完整只读保存态核验退出 0；[VERIFICATION](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/VERIFICATION.json) 的 `PASS_SAVED_UPSTREAM294_EVIDENCE` 仅确认失败证据一致，执行状态仍为 `STOPPED_NO_RETRY`、科学资格标志均为 false。[原始工具回执](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/VERIFY_TOOLS.json)保留第二次只读核验的真实退出码和原样重定向 stdout，不将该文件伪装为工具终端输出。十份复制输入共 **36,524,992 字节**，与原输入的完整 SHA 和文件身份相符；三份原 FD 只读输入也完整核验。Host 与子进程组均已退出，`cleanup_errors` 为空。四次完整资源边界检查均通过，最后记录总工作集连预留 **2,642,139,594 字节**、源码/控制文件连预留 **7,210,929 字节**，没有因失败而调高任何限制。

**权限根因已独立复现。** [权限预检](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/RSS_PERMISSION_PREFLIGHT_TOOLS.json)仅创建无害 Python 子进程，沿用监视器的精确 `ps` 参数：默认执行沙箱拒绝，明确允许的执行作用域正常采到 RSS；两次子进程均立即回收，没有调用 Host、FD 或 Dragon。这证明可用的监视权限路径，但不补算一次成功短测。原 PLAN、RESULT 和执行 claim 保留；由于本轮“一次、不重试”已使用，再次短测需另获一次尝试授权，建立新计划及输出目录，并在消耗新 claim 前完成权限和全部资源准入。

最终[独立保留核查](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/FINAL_INDEPENDENT_CHECK.json)实际退出 0：**6,601 项受保护身份、4,191 份定向完整 SHA（2,152,246,485 字节）**、38 棵旧树、2,249 项原科学输入保护记录、148 项备份元数据及 6 份小型备份 SHA 锚一致，无意外变更。133 份候选文件、十份原输入与副本、1,853 个 PLAN/RESULT 唯一绑定均通过；17 个旧进程组、本轮子进程组和 Host 组已退出。本轮输出连 RESULT 为 **18 文件、36,616,460 字节**。报告 SHA256 `19d580680bb23484809bc337da2ddf47d055eff9929b728a4435d7e0fe6f7aa5`；该 PASS 仅确认失败证据及保留范围，动态科学诊断仍未完成。没有全量哈希约 44 GiB 项目或大型备份载荷，既有冻结备份未自动纳入本轮后继产物。

前次收尾时的[额外一次短测方案](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/ADDITIONAL_ATTEMPT_PROPOSAL.json)当时尚未授权或执行；此后用户已另行批准，实际执行见下节。该方案使用独立 `upstream294-permission` 计划和输出目录，复用当前 133 文件候选与原初始化，完整保留本次失败记录。只读重新核账保留全部 **128 个当前计费根**，再计入新输出 128 MiB、控制文件 8 MiB 和源码 1 MiB 的完整包络，预计 **2,785,928,184 字节（约 2.59460 GiB）**，低于本轮已批准 2.625 GiB，余量 **32,644,104 字节**。此估计不是准入；只有另获一次尝试授权、完成新绑定/源码审查、并在同一执行作用域先通过 RSS 权限预检及全部原资源门后才能运行，其他时间、内存、线程和一次不重试限制不变。

### 292—294 额外授权尝试：RSS 权限通过，FD 所有权校验拒绝（2026-10-23）

用户另行明确批准“授权额外一次短测，限制不变”。原294计划、权限失败的 RESULT、执行 claim 和核验记录全部保留；新增 `upstream294-permission` 独立计划与输出，复用原133文件候选与成功初始化。20 秒轴向 wall/CPU、512 MiB 采样 RSS、300 秒 Host、单线程、一次不重试、2.625 GiB 磁盘、128 MiB 输出、32 MiB 日志和8 MiB源码/控制文件上限均未放宽。

[新计划](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/PLAN.json) SHA256 `1ed5c85067a4825159d9f31740558e50e1066875d66f1676468ec44b8a7d00b5`；同一 Host PID 33322 在新 claim 前完成无害 RSS 权限预检，子进程 PID 33331 实际采到 **6816 KiB**，约0.0092秒后回收，状态 `PASS_SAME_SCOPE_RSS_PREFLIGHT`。首次失败的监视权限问题在这次执行作用域中已解决，这项 PASS 不代表工程或科学结果成功。

**额外尝试仍在求解器执行前失败。** 新工程 FD 子进程 PID 33352 返回 **1**，66字节 `axial.log` 只有 `FD_REFUSED: OWNED_REGULAR_FILE_REQUIRED`。新增 support 依赖 `/bin/ps` 是 root 所有的系统程序，而原 FD 的通用普通文件校验要求当前用户所有；这项新代码兼容问题导致拒绝，既不是20秒输运超时，也不是数值失败。[RESULT](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-permission-test-20261023/RESULT.json) 为 **`STOPPED_NO_RETRY`**，78,894字节，SHA256 `40fa8a8177c32bf9589df9bbcda4f9dbde7498ab179859279c40a72af3debce4`。监督器观测约 **0.800679秒**、子进程采样峰值 **43.59375 MiB**，阶段约 **0.956551秒**，Host约 **23.077295秒**；`cleanup_errors=[]`。

`axial.FD_before_exec.json` 和 `ax_current.xsm` 均不存在。封存 FD 必须先写入并fsync执行前回执，才可通过唯一execve进入Dragon，因此正常路径没有执行求解器。十条诊断流均为 **0事件**，没有292—294新动态观测，`completed_stages=[]`、`scientific_readback=null`、`axial_output_pin=null`。本轮没有运行动态源项分析或独立科学复算，也没有生成分析gzip；不能填写通量衰减、九条供给、十二条反馈或泄漏份额，更不能将上一轮297科学结果延伸到本轮。

**构建复用、检查与保存态核验。** 原133文件、15,916,101字节诊断候选完整核验通过，本次没有重建。新增40项Host/FD/预检测试、完整快速回归、新PLAN prepare和正式源码审查均实际退出0；但这批测试对文件校验使用了模拟，未覆盖新增系统工具的真实root所有权，不能据此认定实际FD执行前校验必然通过。额外尝试暴露的代码缺陷已如实保留。

原新Host的完整只读 [保存态核验](${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/VERIFICATION.json) 实际退出0，`PASS_SAVED_UPSTREAM294_PERMISSION_EVIDENCE`仅确认失败证据有效，执行状态、零事件和所有科学资格false不变。四次完整资源边界均通过；最后工作集连原预留为 **2,680,030,038字节**，源码/控制连预留为 **6,907,535字节**，Host采样峰值约 **361.81 MiB**。输出连RESULT共 **18文件、36,626,150字节**。Host33322、预检子进程33331、FD子进程33352的进程组均已退出。原静态输入报告和九项依赖身份复核通过，十份原初始化输入继续复用。

**根因复现与修复候选。** [只读证明](validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/repair/ROOT_CAUSE_AND_OFFLINE_REPAIR_PROOF.json)真实复现了原校验器拒绝同一个 `/bin/ps` 绑定。最小修复仅为明确的 `rss_ps` 角色及精确 `/bin/ps` 路径建立系统工具检查：要求 root 所有、普通可执行文件、单链接、不可组写或其他用户写，并保留完整 SHA、文件身份、无符号链接和只读 FD 校验。普通科学输入及其他支持文件仍沿用原用户所有权要求；阶段准入和执行前末次检查均使用同一分派。修复候选的 **12 项真实 OS/FD 回归退出0**，完整离线阶段校验也退出0；后者明确以历史 Host PID 作为 parent fixture，**不表示通过了新进程的实际父子身份准入**。补丁、候选和真实工具回执保存在 [repair](validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/repair/README.md)，未覆盖本次封存源码或 PLAN，未再次启动求解器。

随后将修复整理为[可复现最小代码包](validation/axial_material/repairs/upstream294_system_ps/README.md)，6文件共33,325字节，不重复存放完整Host/FD。生成器校验封存源码及补丁SHA，只在内存中严格应用补丁；原12项回归加2项补丁/源码反例共 **14项通过**。新的完整离线校验在导入项目前即禁止所有子进程及exec，实际退出0，仍明确保留历史parent fixture边界。[最终证明与原始工具回执](validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/repair/versioned/PROOF_STRICT_PROCESS_BAN.json)另存，没有改写前一份证明。

最终[独立保留核查](validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/FINAL_INDEPENDENT_CHECK.json)实际退出0：**6,835 项受保护身份、4,414 份完整 SHA（2,206,781,711字节）**、41 棵旧树及148项备份元数据保持一致，133份候选完整校验通过；18个历史进程组及本次Host、预检、FD进程组均已退出。五项允许变更为本文、三份README和快速检查入口。报告 SHA256 `3d473a7cccb6041216c28a40f595854439444f25fbafdc328b4bbd74d70122a3`。该PASS确认失败证据及历史保留范围，不补发科学结果；没有对整个项目或大型备份载荷做全量哈希。

前次收尾时额外一次授权已使用，两次失败的 PLAN、RESULT、claim、源文件和原监督器保持不变。其后用户再次明确授权一次短测，采用新的身份、计划和输出目录；实际结果见下一节。没有自动重试或长时间输运。

再次尝试的[只读预算方案](validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/NEXT_ATTEMPT_BUDGET_PROPOSAL.json)保留全部历史计费根、两次失败输出及原预留，另完整计入128 MiB新输出、2 MiB新增控制资料包络、具体新源码/测试及收尾增长，保守总量约 **2.624 GiB**，仍在已批准2.625 GiB内。2 MiB仅约束新增控制资料估算，没有减少原8 MiB源码/控制门或其他预留；余量约1.4 MiB，**这不是新准入通过**。实际新绑定及完整资源门须重新验证，若超限则停止，不自动扩额度或删除历史记录。

### 292—294 systemps 受限观测：固定散射耦合传播与反馈（2026-10-23）

用户明确授权“授权再做一次短测，限制不变”。两次执行前失败的计划、结果、claim及源码完整保留；新Host/FD采用独立 `systemps` 命名空间，只对精确 `rss_ps` 角色的 `/bin/ps` 应用root所有的系统工具校验。普通输入所有权、完整SHA、文件身份、只读FD及原监督器不变。复用133文件运行时和十份初始化输入，未重跑train、rank或初始化；新47项Host/FD测试、完整快速回归、候选校验、准备及正式源码审查均通过后才执行。首次源码审查因比较基线选错而拒绝，其原脚本和真实回执保留；仅修正审查基线，没有修改数学源码或放宽准入。

**一次实际短测。** 同一Host的RSS预检采到6976 KiB并回收预检子进程，实际父子身份和执行前FD回执均通过。原20秒轴向wall/CPU、512 MiB采样RSS、300秒Host、单线程和一次不重试限制保持；磁盘沿用本次已批准2.625 GiB，原128 MiB输出、32 MiB日志、8 MiB源码/控制及全部预留不减。新增控制目录另设更严格的2 MiB门。监督器在 **19.966587秒** 停止自有进程组，采样峰值 **201.75 MiB**；阶段约20.123655秒含监督开销，Host约42.830222秒。Host、预检、求解进程组46233/46262/46283均已退出，`cleanup_errors=[]`。

本次完成第1—37次内迭代，新流 **851事件/37完整块**，无截断记录或trace-limit。最后INNER_CHECK更新范数 **0.5045893853235708**，门槛约 `5.000000058e-8`；最后边界为第38次 `SWEEP_BEGIN`。状态仍是 **`STOPPED_NO_RETRY`**，`completed_stages=[]`、`scientific_readback=null`，无`ax_current.xsm`，不能宣称轴向收敛或物理验收通过。

**292—294为何下降。** 以下使用确实观察到的第36→37次输入变化，位置为 **IR58/第10轴向层**。供给群的旧输入等于前次实际新通量，九条供给和十二条反馈的下一次预测均与下一次实际输入乘积核对；第37次以后未完成的下一步仍只是预测。

| 群 | 输入通量36→37 | 通量降幅 | RAW跨群散射源降幅 | 三群以外供源占RAW源降幅 |
| --- | --- | --- | --- | --- |
| 292 | 3.69221839e-09 → 2.62857712e-09 | 28.8076% | 27.4195% | 97.2009% |
| 293 | 1.60682750e-09 → 1.14211814e-09 | 28.9209% | 27.4998% | 92.2311% |
| 294 | 1.26617907e-09 → 8.99407046e-10 | 28.9668% | 27.5360% | 90.8695% |

截面与固定算子保持一致，三群之外的源变化由290、291供给下降主导，289次之；292—294互供分别只解释2.80%/7.77%/9.13%的RAW源降幅。散射贡献按固定截面乘实际供给通量变化传播，表中的通量下降不是截面或算子漂移。初始P0通量为1的平坦猜测并非收敛能谱；观测支持“初始猜测调整和跨群源传播”，不能单凭这一局部轨迹确定唯一全局原因或将内迭代解释为物理时间。

**向295—297的九条供给。** 下表各项为对应接受群局部RAW总散射源降幅中的份额；所有九条边的实际贡献都随供给通量下降。逐边系数、旧/新通量及RAW、MODAL乘积完整保存在分析gzip中。

| 接受群 | 来自292 | 来自293 | 来自294 | 三群合计 |
| --- | --- | --- | --- | --- |
| 295 | 6.5404% | 3.1635% | 2.6725% | 12.3764% |
| 296 | 6.1367% | 3.0275% | 2.5935% | 11.7577% |
| 297 | 5.8913% | 2.9445% | 2.5461% | 11.3819% |

**298、299的十二条反馈。** 下表同样以各接受群RAW总源降幅为分母。它们已包含在外部源中，归因分区只扣出其份额，没有重复相加。

| 接受群 | 来自298 | 来自299 | 两群合计 |
| --- | --- | --- | --- |
| 292 | 0.2736% | 0.3514% | 0.6251% |
| 293 | 0.4829% | 0.6357% | 1.1186% |
| 294 | 0.7475% | 1.0024% | 1.7499% |
| 295 | 1.8633% | 2.5983% | 4.4615% |
| 296 | 3.8606% | 5.5464% | 9.4071% |
| 297 | 6.2709% | 9.1937% | 15.4646% |

对292—294反馈占比低于1.75%；对297则达15.46%，高于292—294合计的11.38%，因此不能一概忽略反馈。其余源项为总变化减去两组已测贡献的差值，包含归约舍入；对295—297还包含接受三群之间互供，不能全部称为“更上游供给”。RAW与接受群MODAL坐标分别计算，负模态系数不代表负的物理通量。

第37次局部算子分解闭合到舍入精度。径向项绝对值占MODAL右端约 **8.56%/16.08%/20.98%**，轴向streaming项约0.030%/0.022%/0.017%；裂变项约0.0166%/0.0155%/0.0148%。因此固定裂变源很小，但径向泄漏项不可视为零。这是局部代数核对，不等于全局中子平衡或物理精度证明。

**保存结果恢复与检查。** 原CLI实际退出 **1**：RESULT已保存为33,603,523字节，超过原32 MiB元数据门49,091字节。原文件、原退出码和拒绝记录不变。新增保存态读取器只接受此精确path/SHA/current7，通过同一只读FD校验原字节，仅去掉字符串外JSON空白，得到18,065,923字节载荷，严格小于原32 MiB门；没有改动live loader、其他文件读取门或输出上限。12项针对读取器的回归通过。完整原Host核验代码仅在独立globals中替换此精确RESULT读取，实际退出0，状态为 `PASS_SAVED_UPSTREAM294_SYSTEMPS_EVIDENCE_RECOVERY`。初次只读核验被标准platform/uname探测的进程禁令拒绝，原脚本和回执保留；后续先真实读取OS身份，再在任何项目导入前禁止进程，未执行工程阶段。保存态核验约48.23秒、采样峰值436.375 MiB，没有消耗新短测授权。

派生分析直接无损gzip保存，233,766字节、解压1,399,636字节，没有复制大份plain报告。原九流 **6,463条共同记录** 的非时钟字段与upstream297完全一致；本轮多出的一次完整迭代没有用旧数据补齐。科学分析和[独立科学复算](validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/SCIENCE_REVIEW.json)均实际退出0；独立复算重新解析原日志、核对静态系数、算子分解、相邻输入与全部供给/反馈边，只读取保存文件，不产生新的求解输出。

最终[独立保留核查](validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/FINAL_INDEPENDENT_CHECK.json)实际退出0：**6,922项受保护文件身份、4,494份完整SHA（2,252,060,919字节）**、43棵旧目录树及148项备份元数据均一致，六份小型备份SHA锚保持；133份运行时、十份原输入与副本、两次失败记录及所有实际执行证据通过核查。19个历史进程组和本次自有进程组均已退出。本轮完整输出连RESULT为 **75,767,302字节**。将新增控制目录完整计至2 MiB、额外审查源码和128 KiB收尾空间均计入后，保守工作集 **2,758,861,732字节**，源码/控制 **8,369,349字节**，仍低于2.625 GiB和8 MiB原上限；未删除历史文件或减少预留。此PASS证明证据及保留范围，不能改变未收敛状态。未全量哈希整个项目或大型备份载荷，原备份也未自动收录本轮新结果。

关键证据：[PLAN](validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/PLAN.json)、[RESULT](validation/artifacts/a1b2a3-axial-upstream294-systemps-test-20261023/RESULT.json)、[原始运行回执](validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/RUN_TOOLS.json)、[完整保存态核验](validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/VERIFICATION.json)、[无损分析](validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/UPSTREAM294_ANALYSIS.json.gz)。PLAN SHA256 `a65231d62a5384320ced0afa563614872472c9da53c7acd369ab5de8fff724ed`；RESULT SHA256 `c8f2bd211fb286ee55a5ec8629a857cc6d8dcd11284b068333b29134ae2d4543`。只读核验入口见[运行时指南](runtime/a1b2a3/README.md#upstream294-systemps-bounded-observation-2026-10-23)。本次新增授权已使用；没有自动再次尝试或启动长时间输运。

## 第一轮文件精简

2026-10-20 已按“保留输入、最终结果和必要代码”实际删除 **4,726 个中间文件、47 条过时父状态链接**。删除文件合计 **33,821,248,745 字节，约 31.50 GiB**；`validation` 的表观大小从 **141.98 GiB** 降至约 **110.49 GiB**，含新增的一份清理台账。执行结束时系统可用空间较执行前增加约 26.70 GiB；APFS 实际释放量与文件表观大小不同。

| 实际删除内容 | 文件数 | 字节数 | 保留内容 |
| --- | ---: | ---: | --- |
| 三组 AAA 早期轮次及 D4 map6–8 的中间工作场 | 136 | 14,004,405,880 | 三组完整 `map012`、所需 `map011` closed 父态；D4 最终状态及 map6 的 radial/system 研究输入 |
| 三组 AAA 更早的 closed 中间状态 | 47 | 4,391,700,904 | 最终状态与直接父输入；同时移除只为这些退役状态服务的 47 条链接 |
| 斜向实验汇总前的逐轨迹 NPZ | 4,416 | 11,701,027,955 | 全部最终 Green 矩阵、固定场、white 场、552 份批次结果 JSON、最坏案例明细、输入与代码 |
| 旧 PENDF/GROUPR 材料中间恢复包 | 89 | 2,546,524,057 | 原材料输入、53 份最终 DRAGR、28 份最终源及最终 merged/private 核数据库 |
| D4 map1–5 的旧中间文件恢复包 | 30 | 1,155,035,285 | 输入、closed 状态、最终比较、逐轮数值汇总和原失败结论 |
| 旧目录身份与 SHA 清单恢复包 | 8 | 22,554,664 | 最终清理结论及当前输入/结果清单 |

**第一轮没有删除分段算子实验的 2,897 个 analysis 文件（约 2.44 GiB）**：它们是最终端点和矩阵响应。当前 Host、运行环境、必要代码及当时明确保护的输入和最终状态均保留；材料原始输入的保留判断有下述第五、六轮更正。第一轮删除前后对照确认，其余 225,390 个既有普通文件的大小和文件身份未变，保留链接没有新增断链。第二轮对其中完全相同的数据按下文方式共享，最终路径与内容仍保留。

第五轮更正：上表被清理的材料中间恢复包中，有 **31 份原始 GENDF gzip** 实际仍是后续材料生产研究的必要输入，不能由最终 DRAGR 替代。第一轮将它们列为可退役中间物的判断不正确；第五轮已从本地 Git 精确恢复，并核对压缩文件及原 ASCII 的完整 SHA。第六轮另恢复 18 份不同 control/expanded、low/high 条件的原 GENDF，合计 49 份，不用最终 DRAGR 替代原 GENDF。

斜向实验的最终结论仍为三群制造零梯度作用检查通过，完整原坐标算子最大相对差异约 `8.35e-15`；这不是物理轴向边界资格。分段算子实验的最终结论仍为严格等价检查失败，最大相对变化 `2.96177e-5`，超过原 `5e-12` 门槛。结果分别见[斜向最终报告](${SPOT_ROOT}/validation/artifacts/native-oblique-full-response-20260930/report.md)和[分段最终报告](${SPOT_ROOT}/validation/artifacts/native-segment-composition-compact-20260929/report.md)。

### 保留范围与重放边界

当前 A1—B2—A3 绑定所需的历史文件、原 87 个资源目录、运行时、源码和 guard/短测凭证均未删除或迁移。本次采用精确删除清单，没有改写旧准入或科学判定。

清理后原 Host 的 `admit` 只读复验正常退出，状态仍为 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`；完整输入哈希、当前身份、原短测凭证与资源检查继续通过。复验没有重新执行短测或输运阶段。

旧逐轮中间链、逐轨迹原始重审，以及被删除恢复包对应的中间字节恢复已退出保留范围。历史 `OVERALL PASS` 记录保留其原时点含义，不能再用于声称这些旧完整文件清单此刻仍可全部重放。D4 九轮指标所用的 91 个小文件仍保留，清理后已用原只读汇总程序重新生成九轮指标并正常退出；这项保存态诊断不代表原全链验收重放。

精确删除路径、原 SHA256、分类和保留核验统一记录在 [RETENTION.json](${SPOT_ROOT}/validation/RETENTION.json)，不新增逐实验审查目录。日后继续以每个算例的一组输入和最终结果为归档单位，必要代码和共享数据库集中保留。本次没有启动输运计算。

## 第二轮文件精简与剩余空间

同日继续核查了剩余的 110.49 GiB。第二轮实际删除 **8,086 个中间文件、24 条过时父状态链接**；另将 **2,022 个完全相同的科学数据副本**改为相对链接，共享 705 个保留实体。删除文件为 **17,861,161,420 字节（16.63 GiB）**，重复实体减少 **32,421,348,644 字节（30.19 GiB）**，合计 **46.83 GiB**。加入更新台账后，`validation` 约 **63.67 GiB**；两轮累计减少的文件实体为 **78.33 GiB**。

| 第二轮精简内容 | 文件数 | 减少的 GiB | 保留内容 |
| --- | ---: | ---: | --- |
| 相同 XSM、轨迹、NPZ 和核数据副本共享 | 2,022 | 30.19 | 每组一份完整 SHA256 一致的实体及原读取路径；不同内容不合并 |
| AAA/D4 已完成 bootstrap 及更早轮次工作场 | 74 | 5.26 | 各独立算例最后状态、直接父输入、底部角度研究和 map6 研究输入 |
| NJOY 临时 tape 与冗长阶段输出 | 386 | 4.69 | 原始核数据、生成 deck、最终 DRAGR、现存 ASCII GENDF、最终合并库及结论 |
| 历史完整审计图、原始监控、反汇编和旧库存记录 | 181 | 3.85 | 必要源码、当前 Host 证据、历史最终报告和判定 |
| 两组分层实验汇总前的批次 NPZ | 4,680 | 2.63 | 全部最终 verification 矩阵、独立 trace、white 结果及后继角度研究输入 |
| 历史编译对象、模块和静态构建库 | 2,765 | 0.19 | 源码、构建入口、运行程序、当前环境与必要测试输入 |

第二轮前后的空间构成如下。统计普通文件的表观字节，链接指向的内容只在实体位置计一次；不同文件类型仅用于解释空间，不能据此批量判断是否可删。

| 类型 | 第二轮前 GiB | 第二轮后 GiB | 主要保留用途 |
| --- | ---: | ---: | --- |
| XSM 状态与快照 | 63.52 | 34.58 | 独立算例的输入、最终状态、必要父态和研究场 |
| 核数据与材料文件 | 12.06 | 7.22 | 原始输入、最终生产库和必要科学参考 |
| NPZ 矩阵与数组 | 9.82 | 6.35 | 最终算子、端点、响应与诊断数组 |
| JSON 配置、结果与保留记录 | 9.49 | 6.15 | 输入契约、最终指标、当前准入和必要溯源 |
| BIN 轨迹与采样数组 | 8.25 | 5.38 | 几何轨迹、角度捕获和后继研究直接输入 |
| 代码、运行程序与构建依赖 | 2.29 | 2.09 | 代码、可执行程序、当前库及测试所需依赖 |
| 其他输入、输出、日志与文档 | 5.06 | 1.90 | 其余格式的科学数据、输入说明和结果文档 |

这次只共享静态科学数据，没有将运行程序、源码脚本、JSON 描述文件或 HDF5 文件通用改成链接。共享路径应按**只读历史数据**使用；未来重跑需先复制必要输入到新的工作目录，再写入，避免通过一个别名修改多个实验共同引用的内容。当前 2,109 个受保护文件、当前两个 Host/预检包及外部环境均未改变文件身份。

清理前，用保存的 1,260 批数据按原顺序求和，确认与 28 个最终分层矩阵逐元素完全相同，再删除已汇总批次。清理后，原 Host `admit` 实际退出 0，仍为 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`；独立核验确认 4,050 个重要最终路径、705 个实体与 2,022 个相对链接可用，D4 最终清单和 28 个分层最终矩阵的完整 SHA 校验通过。D4 九轮保存态指标也重新汇总成功。没有启动 native solver、短测或长时间输运。

本轮进一步退出旧全量审计图、逐批原始数据、编译目录封存身份及已共享文件旧 inode 的重放范围；不改变历史科学结论。剩余大文件中仍有不同物理条件、不同独立研究和失败分支的最终状态，不能因文件名相似继续合并。精确删除项、共享实体映射、SHA256 及验证结果继续保存在同一份 `RETENTION.json` 的 `rounds` 记录中。

## 第三轮：XSM 状态与快照

**第六轮更正：本节记录当时的删除动作，其中“历史中间状态”的范围过宽。已恢复本轮误删的 51 个 XSM、第二轮误删的 3 个 XSM，以及 17 条输入链接。独立停止实验的返回状态、仍被诊断读取的场，以及最终 map 的直接输入不能仅因有后续算法而退役。当前保留范围以第六轮为准。**

同日重点核查剩余的 911 个普通 XSM。按生成代码、最终结论、当前入口和研究消费者逐组核对后，实际删除 **226 个单链接 XSM、68 条旧工作场链接**，共 **20,063,935,548 字节（18.69 GiB）**。剩余 **685 个普通 XSM，17,065,555,692 字节（15.89 GiB）**；`validation` 连同台账约 **44.98 GiB**。三轮累计减少的文件实体约 **97.01 GiB**。

| 第三轮清理范围 | XSM 数 | 减少的 GiB | 保留边界 |
| --- | ---: | ---: | --- |
| 旧 rank1/rank2 迭代与修复前调试链 | 93 | 8.36 | 原始 seed/basis/track、rank1 的 x7/x8、独立 rank2 敏感性结果及 staging、修复后的 gate/fixedpoint、原结论与方法勘误 |
| AAA 已提交的 PROJECT/RETURNED 工作场、旧父态及未完成资源失败档 | 43 | 5.87 | 各保留主线最终 CLOSED、真实 A/B 输入、研究所用径向场与系统、捕获结果；当前 Host 完整输入不变 |
| D4 早期 closed 链、已闭合候选镜像和投影/检查工作场 | 87 | 4.01 | 各主线最终 closed 对、map9 独有最终径向场及可观测量、map6 研究输入、必要初始包和独立网格研究输入 |
| strict-LEAK1D64 clean replay 的三个未闭合工作场 | 3 | 0.44 | 接受的 CLOSED/69 最终对、实际 projected/parent 初始输入、系统与参考比较、源码和原记录 |

这轮按科学主线保留最终结果，不再为每次旧尝试保留整个状态目录。旧 rank1 的前六轮、被后续数值修复替代的 rank2 调试链，以及已提交 CLOSED 的临时场退出长期保存；原日志、最终数值和失败结论继续保留，不将旧失败改写为成功。

`CLOSED` 提交会复制通量、材料库、轨迹及系统载荷；候选 axial 则先整体复制再改闭合标记。因此部分临时场不必与最终闭合场长期并存。不过，闭合会移除 transition-only `QFISS` 和误差记录，退役候选场**不是宣称两个 XSM 逐字节相同**，也不再支持该过渡阶段的全部原始审计。D4 map9 的最终径向原场保留，用于仍需这些信息的科学结果检查。

两个容易误删的消费者已特别保留：D4 map6 的完整 closed 对及 radial/system 研究输入；AAA refined `map012/candidate_axial.xsm` 及它的两个共享别名，仍供独立源项相位诊断读取。当前 `current_parent.tsv` 绑定的 x7 也保留。旧 v16/v18 的 PROJECT 场已退出，但 v18 的已提交 CLOSED/0、真实输入、源码和原工程结论仍在；这不增加任何物理资格声明。

剩余 XSM 的用途分布如下；按普通文件表观大小统计，共享软链接不重复计量，少量既有硬链接仍保留原路径。

| 剩余用途 | 普通 XSM 数 | GiB |
| --- | ---: | ---: |
| 材料、AAA 输入与最终状态、必要研究场 | 377 | 5.63 |
| D4 输入、各主线最终状态与研究场 | 148 | 5.44 |
| 旧 rank1/rank2 最终对照与必要输入 | 64 | 2.29 |
| 当前明确保护的科学输入（含 Host 与研究输入） | 32 | 1.60 |
| 其他独立输入与最终结果 | 64 | 0.94 |

清理前读取了全部 911 个 XSM 的完整 SHA256；清理后再次读取并核对全部 685 个保留 XSM，内容完全不变。其余保留文件的身份、保留链接的文本与存活状态均一致，没有新增断链。本轮不新增共享链接，只删除精确列出的工作场及相应旧别名。前两轮记录保留各自执行时的含义，其中 24 个共享实体及其 30 条旧工作别名在本轮经重新审查后退役，当前范围以 `RETENTION.json` 最新轮次为准。

清理后原 Host `admit` 再次实际退出 0，状态为 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`；D4 九轮保存态指标汇总也实际退出 0。没有重新执行短测、native solver 或输运。

额外核查发现，旧 `run_d4a_axial_mesh_probe.py` 所指 map-003 的 `candidate_radial.xsm` 在第二轮和第三轮开始前的库存中就已缺失；该路径不在本次各轮删除项中。研究自己的 [radial.xsm](${SPOT_ROOT}/validation/artifacts/d4a-frozen-radial-axial-mesh-probe-20260923/inputs/radial.xsm) 仍完整保留，其 SHA256 为 `0416c7449fa3c75430542c7573f8123870798cdfe1b928415430d63cc22c06b4`，与原 map-003 结果清单精确一致。科学输入仍在，该旧脚本的直接重放仍受既有源路径缺失限制。

本轮原先关于必要输入与最终数据均已保留的判断并不完整，已按第六轮更正。恢复必要直接输入后，更早完整迭代链的逐轮字节重放和已退役过程审查仍不属于归档能力。重跑旧算例应从原始输入在新目录重建初态；当前已绑定的 A1—B2—A3 后继入口不受这些旧链退役影响。本轮没有启动输运计算。

## 第四轮：JSON、日志与历史审查

同日继续核查剩余的配置、结果、日志和旧审查记录。实际删除 **7,287 个普通文件，2,316,518,423 字节（2.16 GiB）**，不删除或新增链接。计入更新后的同一份台账，`validation` 从 **44.98 GiB** 降至 **42.84 GiB**；四轮累计删除或共享的文件实体约 **99.17 GiB**。这里统计文件表观字节，不将系统可用空间波动等同于本轮 APFS 实际释放量。

| 第四轮精简范围 | 文件数 | 减少的 GiB | 保留内容 |
| --- | ---: | ---: | --- |
| 实验目录中的阶段清单、旧机器身份图、发布前记录、准入 stdout 和临时释放回执 | 1,642 | 1.261 | 正式输入配置、最终结果与失败结论、科学求解日志、独立源码和当前 Host 证据 |
| 历史源码审查与索引目录中的相同元数据副本、旧全量库存和原始审查输出 | 4,893 | 0.686 | 每组相同内容的一份完整文件、唯一源码逆变换记录、必要索引、独立科学比较与最终报告 |
| 旧空间清理目录中的重复审查、逐文件库存、过程日志及过时文档快照 | 752 | 0.210 | 最终清理结论、全部源码、当前生产程序仍读取的两份 R9 索引和独有恢复材料 |

按格式计，本轮删除 6,901 个 JSON、14 个 JSONL、365 个日志/stdout/stderr 和 7 个压缩审查明细。JSON/JSONL 合计由 **6.15 GiB** 降至 **4.12 GiB**；常规日志及文本（`.log/.txt/.stdout/.stderr/.out`）由 **0.43 GiB** 降至 **0.31 GiB**。没有按扩展名批量清空文件。

剩余 JSON 包含 `input_specs`、`case_spec` 等正式输入描述，最终数值与材料比较、失败结果、当前 Host 绑定与准入，以及必要的来源契约。部分输入描述虽然字节相同，但读取程序对路径及绑定有要求，因此继续保留原文件，不通用改为链接。原始求解日志和未被最终结果覆盖的独有证据保留。相同历史元数据删去的是重复位置；每组至少保留一份完整内容，任何内嵌源码也有保留副本或经 SHA 核实的独立源码。

清理前观察原 Host 的实际只读准入：读取 **2,027 个项目文件，其中 1,087 个 JSON/JSONL**，全部位于保护范围。删除前后核对 **2,219 个明确保护文件、24,888 个代码文件和 2,127 个保留证据锚点**；锚点完整 SHA 一致。独立后验确认其余 **207,769 个普通文件**的身份、大小和修改时间完全不变（台账自身单独计），**2,616 条链接**的身份、文本、解析结果与存活状态一致，既有悬空链接未增加。全部 **685 个 XSM**、BIN、NPZ、HDF5 等科学数据未改动。

清理后，原 Host `admit` 实际退出 0，仍为 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`；D4 九轮保存态汇总实际退出 0，完整输出与第三轮后的汇总一致，91 个读取文件的 SHA 均保持一致。这些检查只读既有结果，没有重新运行短测、native solver 或输运计算。

本轮进一步退出被删位置的完整历史审查、旧机器封存身份、发布前逐阶段记录及原始监控重放。最终报告保留原时点含义，不能据此声称旧完整审计链现在仍能重放；第三轮记载的既有 map-003 源路径缺失已于第六轮用精确同 SHA 的现存副本修复；其他历史缺项见第六轮。精确删除路径、原 SHA、保留锚点及核验结论已追加到同一份 [RETENTION.json](${SPOT_ROOT}/validation/RETENTION.json)，本轮未增加实验审查目录。

## 第五轮：NPZ、BIN 与核数据

同日继续核查剩余的 42.84 GiB，实际删除 **14,057 个普通文件，4,338,369,753 字节（4.04 GiB）**，不删除或新增链接。同时恢复前轮误删的 31 份必要 GENDF 压缩输入，共 **304,751,812 字节（0.28 GiB）**。计入恢复输入与同一份台账的更新，`validation` 降至 **39.12 GiB**，本轮目录表观大小净减少约 **3.72 GiB**。没有改写科学结果或源码。

| 第五轮精简内容 | 文件数 | 减少的 GiB | 保留依据 |
| --- | ---: | ---: | --- |
| 同一算例的重复 NPZ 重放副本 | 8,675 | 0.133 | 每份与保留 primary 的完整 SHA、大小一致，独立物理条件与完整数组仍在 |
| 早期内存超限尝试的 group51 NPZ 分块 | 61 | 0.330 | 3,416 个数组的 dtype、shape 和原始字节逐项等于保留 compact 最终分块的对应数据；原失败状态保留 |
| 七组 cache/sender 控制的 dense/decoded BIN 展开副本 | 5,292 | 2.014 | 从保留 packed 和 original 字段独立重建全部 2,646 对文件，包含文件头和计数，逐字节完全一致 |
| 最终私有核数据库的合并 ASCII 与回读 ASCII 副本 | 29 | 1.563 | 保留各核素源 DRAGR、最终二进制库、输入 deck 和完整 roundtrip 结果；源文件与收据 SHA、逐核素 typed 摘要匹配 |

NPZ 现保留 **55,056 个普通文件、5.88 GiB**。其中 compact 分段端点与矩阵约 2.39 GiB、独立角度/分层算例的完整响应、失败校准和材料检查数组继续保留，不能用报告中的几个指标替代。61 个旧分块保留的是全部数组内容及分块对应关系，不宣称重新打包后的 NPZ ZIP 容器必然具有原文件 SHA。

BIN 现保留 **57,029 个普通文件、3.36 GiB**。当前 Host 的径向输入、几何轨迹、AAA 全 370 群原始角度捕获、源项相位研究输入、材料 typed/原始值载荷及最终字段不变。被删控制展开副本的 packed 行图、块字典、original 字段、数学输入和生成代码都保留；按 Fortran 顺序展开并重建文件头即可恢复其完整字节。逐对输入映射、头部公式和原 SHA 已写入台账。v13 原构建仍为失败，本轮字节等价核对不把它改成通过。

核数据方面，保留所有现存原 ENDF/PENDF/GENDF、DRAGR、必要压缩原件、最终生产库，以及仍被 `material_audit.py` 完整读取的 A/B `microlib.ascii`。12 份 MODER 二进制曾进入审查，但 high/low 分支的原 PENDF 并不全部相同，不能证明都被现存 ASCII 覆盖，因此全部保留。最终库合并/回读副本的退役不代表原 GENDF 可以由 DRAGR 逆向恢复。

### 必要原始输入的恢复更正

检查 all34 infinite-SCAT、eight-fuel finite18 和 Cr52/Fe56 finite9 三个历史生产计划时，发现它们共引用 **42 个不同原输入路径**：11 个原本存在且 SHA 匹配，另 31 份 GENDF gzip 已在第一轮清理中被删除。这 31 份输入对应 **1,270,806,570 字节原 ASCII GENDF**；最终 DRAGR 和 typed 结果不能代替完整原字节。

本轮从**本地已存在的 Git blob**找回这 31 个压缩文件，逐一核对 gzip 文件 SHA/大小，以及完整解压后的原 ASCII SHA/大小，再补回原项目路径。恢复后重新检查，按新机路径映射的 42 个原输入均有字节完全匹配的文件；没有联网、触发云下载或解包整套实验备份。精确恢复路径、Git 对象编号与双 SHA 记录在同一份 `RETENTION.json` 的 `input_recovery_events` 中。

这次恢复的是必要科学输入字节，没有恢复旧 inode，也没有重新绑定或执行那些历史生产程序。旧机器路径、完整旧审计链和第三轮记录的 map-003 缺失入口仍各有原来的重放边界，不能因为补回 GENDF 就声称所有旧入口已重新准入。

### 清理后的核验

删除前后完整核对 **2,250 个保护文件（含恢复的 31 份 GENDF）、24,888 个代码文件和 17,453 个保留锚点**。独立后验确认 **193,743 个保留普通文件**身份不变（台账自身除外），**2,616 条链接**的身份、目标文本、解析结果和存活状态不变，没有新增断链。全部 685 个 XSM、未选 NPZ/BIN、HDF5、核数据和其余结果保持原样；保留锚点 SHA 及 31 份恢复输入的双 SHA 再次通过。

原 Host `admit` 实际退出 0，状态仍为 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`。D4 九轮保存态汇总也实际退出 0，完整输出与第四轮后相同，91 个读取文件的 SHA 不变。上述检查及 NPZ/BIN 的等价核对只读取保存数据；**本轮没有重新运行短测、NJOY、native solver 或输运计算**。精确删除项、数组对应关系、BIN 无损展开方法、恢复记录和核验结果均追加到同一份 `RETENTION.json`，没有新增实验审查目录。

## 第六轮：全面复查与误删恢复

本轮复查前五轮 **34,382 条普通文件删除记录、139 条链接退役记录，以及 2,022 条共享路径**，按原输入、独立实验的最终状态和实际读取代码重新判断。发现误删后先恢复，不继续扩大删除范围。原删除台账保留事实，另追加恢复事件，不把误删记录抹去。

| 本轮实际恢复 | 数量 | 表观字节 | 来源与原因 |
| --- | ---: | ---: | --- |
| 原始 GENDF gzip | 18 | 175,471,270 | 本地 Git；压缩文件与原 ASCII 双 SHA 完全一致，保留不同 control/expanded、low/high 条件 |
| 独立最终状态与必要直接输入 XSM | 54 | 5,482,822,964 | 已在本机的重装备份；原路径和完整 SHA 匹配，包括 rank1/rank2 独立实验、精度诊断、AAA 最后 map 的父态和 D4 读取输入 |
| 前轮被删的输入链接 | 17 | 不重复计载荷 | 恢复原目标；包括已有共享实体的入口 |
| 更早就缺失的 D4 输入入口 | 4 | 不增加载荷 | 用已验证同 SHA 的现存数据建立相对链接；不归因于这五轮清理 |

本轮合计补回 **72 个普通文件、21 条链接，5,658,294,234 字节（5.27 GiB）**。加上第五轮恢复的 31 份 GENDF，第一轮误删的原 GENDF 已恢复 **49 份**。恢复后的文件具有新文件身份；这不重签旧机器准入，也不改变原科学结论。

核数据再审还确认：40 份归档 PENDF 与 4 份原始 PENDF 均有对应的原 ENDF、各自完整参数 deck、原成功收据及原 NJOY 程序/库。它们继续作为可再生中间件退役，**没有为本次检查重算，也没有声称已复现其字节**。其中 40 份归档仍有本地 Git 精确恢复证明。原 ENDF、各核最终 DRAGR 和必要最终库未发现误删。

### 复核结果与剩余空间

- 21,889 条保留记录、4,855 份重复元数据的保留副本、17 份源码反向恢复依据均通过核对；24,888 份代码身份不变。31 份已删声明的实际原文已重新检查，关键科学参数、输入副本和生成源码仍完整保留。
- 数组复核覆盖 23,660 个保留路径。8,675 份 replay NPZ 有同实验、同 SHA 的保留副本；61 个早期 NPZ 分块的 3,416 个数组仍由最终分块覆盖；5,292 份 BIN 从保留的 packed/original 数据重新展开后，包含文件头的完整 SHA 全部一致。不同精度、失败分支及其最终结果继续保留。
- 恢复后，既有 193,743 个普通文件（不含本次更新的台账）、2,616 条既有链接、2,250 个受保护文件均未发生意外变化。全部新恢复文件和链接通过完整 SHA 检查。
- 原 Host 的只读 `admit` 实际退出 0，仍为 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`；D4 九轮保存态汇总实际退出 0，输出与第五轮后完全相同。当前后继计算输出目录仍不存在。

目前 `validation` 约 **44.39 GiB**，其中 XSM **739 个、21.00 GiB**，NPZ **5.88 GiB**，BIN **3.36 GiB**，其余约 **14.14 GiB** 包括核数据、最终 JSON/CSV/HDF5、必要代码与运行程序。现有大项仍承载输入、独立结果或当前依赖；本轮未找到新的可安全删除大项，因此**新增项目删除为 0**。临时提取的备份副本在核验后清除，原本机重装备份保留。

### 仍存在的历史缺项

还有 **4 个输入在这五轮清理前就已缺失**：D4 旧 offspace 诊断的 epoch6/7 两个 `candidate_radial.xsm`，以及 qv 实验直接父态的 `candidate_axial.xsm`、`candidate_snapshots.xsm`。后两项有 2026-09-29 的明确删除记录；前两项的确切删除日期尚未定位，9 月 26 日记录只证明同内容的 `.raw` 副本已删、当时 `.portable` 仍保留。现存 XSM、本地完整备份内容索引，以及本地 Git 的 **19,040 个数据对象和 118 个 gzip 解码内容**均未找到它们的精确 SHA 副本。具体原路径、SHA 和引用依据已写入同一份台账；没有用近似或不同条件的数据代替。缺失原文件不等于其中全部科学字段都已丢失，具体区分见下面的定向复查。

因此，已修复本次审计确认的前五轮必要文件误删，但不能声称所有历史实验和旧完整审计链都可重放。当前 A1—B2—A3 Host 准入、D4/AAA 最终保存结果及原失败/未完成结论不变。**本轮没有运行短测、NJOY、native solver 或长时间输运计算。**

## 四个历史缺项的定向复查

2026-10-20 扩查其他本地工程、恢复目录、补充归档、独立 Git 历史和已落地的云备份清单后，**仍未找到这 4 个原文件的精确 SHA256 副本，新增恢复为 0**。原文件身份如下；完整路径及 64 位 SHA 保存在同一份 [RETENTION.json](${SPOT_ROOT}/validation/RETENTION.json) 的 `historical_input_followup_audits` 中。

| 缺失原文件（相对 `validation/artifacts`） | 原字节数 | SHA256 前 12 位 | 原删除日期或证据边界 |
| --- | ---: | --- | --- |
| `d4a-corrected-material-rank2-series-from-map5-20260922/map-001.portable/candidate_radial.xsm` | 146,714,248 | `1f05ec6d5dd8` | 日期未确定；9 月 26 日仍有保留校验记录 |
| 同一系列 `map-002.portable/candidate_radial.xsm` | 146,714,248 | `5ba84e649812` | 日期未确定；9 月 26 日仍有保留校验记录 |
| `iterative-rank2-latest-modal-aa1-recovery-map/candidate_axial.xsm` | 6,539,012 | `0842ea931a0b` | 2026-09-29 |
| 同一目录 `candidate_snapshots.xsm` | 228,676,500 | `a701f41dfc42` | 2026-09-29 |

大小与历史事件来自原 [9 月 26 日清理记录](${SPOT_ROOT}/validation/artifacts/disk-cleanup-approved-20260926/spot-raw-cleanup.json)和 [9 月 29 日清理清单](${SPOT_ROOT}/validation/artifacts/disk-cleanup-20260929T204515/manifest.json)，与原结果 SHA 清单交叉核对。9 月 26 日事件删的是 `.raw` 重复目录，不能当作 `.portable` 的删除时间。结合本次清理前库存，这 4 项均不是本次各轮精简造成的新缺失。

### 扩查了哪些来源

- 其他工程、恢复工作副本及本项目 `validation` 之外共检查 339,714 个普通文件；按原精确大小、文件头和内容寻找，不只依赖名称或 `.xsm` 后缀。150 个实际 XSM 全量 SHA 均不匹配；223 个 gzip/tgz 的文件头及相关归档目录、181 个 ZIP 目录也未提供恢复源。
- 本机备份目录检查 18,177 份元数据，并完整校验 6 份补充归档中的 40,604 个文件成员，以及 1,837 个内嵌解码成员。Dragon、OpenMC、NJOY 和最终输入的大型数据归档按其逐文件完整 SHA 清单排除，没有为此重复解包全部核数据。
- SPOT 的两个独立恢复 Git 历史及补充对象没有超出此前已查对象；Dragon 历史另外提供 2,804 个 blob，完整 SHA 仍无匹配。raw lost-found 中两份外观接近的 XSM 因大小和 SHA 不同被排除。
- iCloud SPOT 的 28 个分片与本机 411 个分片对应同一份归档，内容清单完全一致；iCloud Dragon 清单也与本机一致，均不构成更早的独立数据版本。未触发云占位文件下载。

本机没有可用的 Time Machine 本地快照；已挂载的 `Recovery` 是系统恢复内容，没有发现项目备份。结论限于已访问来源：废纸篓受系统隐私权限限制，GitHub CLI 未登录，无法据此排除废纸篓、尚未挂载的磁盘或其他远端版本中仍有副本。原备份保持不变，本次临时导入的 Git 库已清除。

### 对历史重放与最终结果的影响

| 范围 | 当前保留情况 | 受限能力 |
| --- | --- | --- |
| D4 旧 epoch6/7 offspace 诊断 | 两组 `closed_axial.xsm`、`closed_snapshots.xsm`、各 1,110 行诊断 CSV 和汇总均在；当前 closed 完整 SHA 与原清单一致 | 两个原 candidate 容器缺失，原脚本的 candidate/closed 双源校验不能原样重跑 |
| rank2 旧父态 v 与 qv/AA1 历史 | 旧结果报告、输入描述、已恢复的 qv/vwx 最后状态及相关已生成候选仍在 | 未发现完整 v 场的等价载荷，依赖 v 的 qv 直接父态重放、历史残差与 qv/qsvw/vwx AA1 候选重新生成受限 |
| 当前 A1—B2—A3 与 AAA/D4 最终结果 | 当前输入绑定和读取入口不依赖这 4 个原文件；保留的最终数据与报告未变 | 这些历史缺项不增加当前主线的运行障碍，也不改变已有精度失败或未完成结论 |

D4 的“诊断通量仍在”有明确依据：[map6 汇总](${SPOT_ROOT}/validation/artifacts/d4a-radial-offspace-diagnostic-20260923/map6_summary.txt)和 [map7 汇总](${SPOT_ROOT}/validation/artifacts/d4a-radial-offspace-diagnostic-20260923/map7_summary.txt)记录原 candidate 与 closed 的 REAL64 通量逐位一致、REAL32 镜像一致；对应读取源码确实比较每个平面、每群的所有通量字。当前保留载荷与当时清单的完整 SHA 一致，支持这些诊断字段仍完整保留。此次还用纯 Python 复算两份 CSV 的比值，全部一致；**没有重跑原双源 native 比较，也不宣称 closed 文件等于缺失 candidate 的完整容器字节**。这组旧 epoch6/7 不同于修复后 12 单元链的最终 CLOSED/9。

rank2 的情况更严格：曾复制完整 v 场的旧 qv proposal 也已在 9 月 29 日退役，不能用其历史存在来证明场仍在。当前可保留和分析已有下游最终状态，但无法从报告中的系数或汇总反推出缺失的完整父场。

### 本次核验

原 Host 只读 `admit` 再次实际退出 0，保持 `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`；D4 九轮保存态汇总实际退出 0，输出 SHA 与上一轮完全一致。完整保留检查通过：193,743 个既有普通文件、2,616 条既有链接、24,888 份代码及 2,250 个保护文件未发生意外变化；此前恢复的 72 个文件和 21 条链接再次通过完整 SHA 核对。另核实 21 个 AAA/D4 最终结果入口身份未变，8 个相关下游状态或候选的完整 SHA 正确。

本次只更新本文与同一份台账，**科学数据恢复 0、删除 0**，`validation` 仍约 **44.39 GiB**。没有启动短测、NJOY、native solver 或长时间输运计算，没有生成新的最终输运解。

## 当前入口统一与补充备份（2026-10-22）

本节是上述连续残差、分群、源项及供给群诊断之前完成的备份，代码截止提交 `6c89c78bd5f9721f7676ca8312f963a66a27dc29`。其 11 个数据目录包含 progress 版本，不包含后来 residual、grouped、sourceterm、donorflow 的目录或对应新增源码；这些诊断轮次没有改写这份封存备份。

已修正两处过时说明：[validation 导航](${SPOT_ROOT}/validation/README.md)的当前 Host 改指 10 月 21 日 rebuilt 准入，并单列 10 月 22 日轴向进度结果；10 月 20 日记录保留为前代。[D4 参考说明](${SPOT_ROOT}/validation/d4_reference/README.md)更新为修复后 `CLOSED/9 / VALID_MET`、原最终输出回放 PASS、独立 CE 精度 FAIL，原 CLOSED/0、早期 CE 与完整旧回放命令明确标为历史。

当前命令统一索引在 `validation/README.md`，根 README 和专用运行时指南互相指向该表。环境检查和 `spot-fast` 包含短程 native 组件；`spot-evidence`、专用 `build.py check` 及保存 Host/进度结果的核验不启动输运。已使用的 `prepare/run/smoke` 目录不能原地重跑，普通 Dragon 构建也不能代替 A1—B2—A3 专用运行时。本轮源码闭包检查、D4 保存结果检查和最新进度结果只读复验均实际退出 0，后者仍为 `STOPPED_NO_RETRY`，没有改写科学结论。

新增独立补充备份，原 10 月 16 日基线、科学输入和所有封存结果均保持原样：

| 内容 | 备份范围 |
| --- | --- |
| 本地补充包 | `${HOME}/Projects/_recovery/backups/SPOTSupplement-20261022` |
| 第二份副本 | `iCloud Drive / SPOTSupplement-20261022`；本机读回与系统上传状态分别记录于数据压缩归档之外的 `DELIVERY.json` |
| 统一保留台账 | `validation/RETENTION.json`，74,387,316 字节，完整原文；SHA256 `2f2781d5c83f09668b18618690f74bf436e7279ac15aa7409d4414fd18f6882f` |
| 最近输入与结果 | 11 个完整 `validation/artifacts/a1b2a3-*` 目录，636 文件、174,196,287 字节；包括输入、三轮 context、成功初始化、两套 preflight/binding、Host 比较与准入、诊断 runtime、PLAN/RESULT、构建日志和真实工具回执 |
| 数据归档 | 合计 637 文件、248,583,603 字节；压缩包 `payload.tar.gz` 为 42,819,016 字节（约 40.84 MiB），SHA256 `1da20eb5600a0b4e480a212ce1232a6eb33ecc5582c9d610ca113c0f80ded158` |
| 逐文件清单 | `MANIFEST.json`，SHA256 `3b8d61183dfdd1aafb09dc2819ab757d7280dbf303e1c5e29dbc59bb0d3feafd`；记录全部相对路径、大小、完整 SHA、权限及修改时间 |
| 当前代码与文档 | `code.bundle` 含从 `3ebafd653ea42ba11341107ecff7d69643aff765` 到本次文档提交的实际 Git 增量对象；目标提交、tree 和包 SHA 见 `CODE_BUNDLE.json`，不是只记录提交号 |
| 恢复工具与证据 | `verify_restore.py`、`RESTORE.md`、`SHA256SUMS`、完整数据恢复核验和代码恢复核验回执；最终交付状态以 `DELIVERY.json` 为准 |

范围复核覆盖当前计划与两份 binding 的 3,906 个项目内完整 pin 引用：470 个在新目录，1,866 个由当前 Git 源码提供，其余 1,570 个在原备份索引中有精确内容。此前恢复的 49 份 GENDF 与 54 份 XSM 均有原备份同 SHA/大小记录；对象去重不丢失原路径，因此未重复新增约 5.6 GiB 载荷。`SCOPE_REVIEW.json` 保存这次比对。上述范围判断不是再次逐字节读取旧备份全部 51.7 GB。

本包是**原完整备份加当前补充内容**的恢复方案，不是独立全项目镜像，也不自动执行 RETENTION 中的删除记录。本机原基线为 `_recovery/backups/GitHub/SPOT-GitHub`：411 片均存在且大小匹配；其 `BACKUP_MANIFEST.json` SHA256 为 `84b91547cd291c743ab07ab3c0a1e718c120d08fb36e5a4f01be129f66bbf62d`。旧 iCloud 28 片与 GitHub 411 片不可混用。本轮没有新增 GitHub 发布；新补充包的第二份副本使用 iCloud。

数据归档按成员完整 SHA 核验，并实际恢复到新的临时目录后再次核对；工具拒绝路径穿越、链接成员、重复成员、内容不符及已有目标目录。代码包从只含基线分支的独立浅克隆中实际导入，并核对恢复提交、tree 和当前源码。验证记录随补充包保存。`RETENTION.json` 保留原文件身份与字节，仓库内通过本文和恢复说明固定其完整 SHA，没有将大型私有清理台账推送到公开仓库。

恢复后的路径、inode 和 ctime 不等于原运行身份；外部核数据及 Python/Fortran 环境仍需原恢复流程，后续执行必须重新绑定、准入并使用新输出目录。此次没有删除科学数据、重算初始化、重建求解运行时或启动任何输运计算。


### 289—291 受限观测：外部供给向内部耦合传播（2026-10-23）

新入口为 [upstream291 Host](validation/axial_material/a1b2a3_axial_upstream291.py)，独立候选为 [upstream291 runtime](validation/artifacts/a1b2a3-axial-upstream291-runtime-20261023)。沿用原成功初始化的十份文件与同字节别名修正版 deck，没有重算 train、rank 或初始化。第十一条日志流观察 289/290/291 自身通量及源项、向 292/293/294 的九条供给，以及 295/296 向六群的十二条反馈。

新构建的 117 条编译命令均成功，133 个候选文件合计 16,028,509 字节，独立候选校验通过。19 项构建测试、41 项 Host/读取器测试和完整 `make spot-fast` 均通过；合成日志的冻结分支、独立事件/字节上限、相邻供给及严格读回通过。去掉新增八处诊断调用后，逐字节恢复 upstream294 派生源码；去掉全部 113 处诊断调用后，逐字节恢复原数值源码。已有十条诊断流不变。此前 systemps 原始 RESULT 与 CLI 退出 1 保持原样，只通过其精确保存态读取器读回。

[静态输入读回](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/UPSTREAM291_INPUTS.json)提取初始化系统、轴向宏截面和追踪文件中 289—296 八个群的系数、基底及算子。用户批准“本轮磁盘设为 2.75 GiB，继续短测”，授权已封存；Host/FD 仅本轮磁盘额度变为 2,952,790,016 字节，其他限制不变。准入保留原 87 个根、全部后继和失败记录，共 135 个计费根，并保留原输出、源码及回执预留。新绑定、实际执行作用域的 RSS 权限预检、全部准入和独立源码审查通过后才运行。

**实际停止位置。** 唯一一次短测得到 34 个完整捕获块、782 条第十一流事件，最后为第35次 `SWEEP_BEGIN`。第34次更新范数为 `0.5905585724070497`，阈值为 `5.000000058430487e-8`。监督器按墙钟上限终止自有子进程；阶段含监控和清理耗时 20.1277 秒，Host 总耗时 44.3073 秒，求解子进程采样峰值 RSS 190.421875 MiB。没有外迭代完成，没有 `ax_current.xsm` 或最终轴向场，状态为 `STOPPED_NO_RETRY`；没有重试。

**为何下降。** 以下归因使用实际连续的第 **33→34** 次输入，位置为 **IR58/第10轴向层**。RAW 是局部量；MODAL 是接受群的八径向投影，两者分开计算。前两列降幅分别以第33次输入通量、跨群源为分母；后两列贡献份额以对应群 RAW 跨群源的带符号变化量为分母。本表所列变化均为下降。

| 群 | RAW 输入通量降幅 | RAW 跨群散射源降幅 | 三群内部互供占源降幅 | 三群以外供给占源降幅 |
| --- | --- | --- | --- | --- |
| 289 | 31.6959% | 30.8679% | 13.7122% | 86.2878% |
| 290 | 32.6969% | 31.4934% | 95.6105% | 4.3895% |
| 291 | 33.6186% | 32.3526% | 95.0205% | 4.9795% |

289 的外部源下降由 288、287、286 主导（MODAL 排序为 288、287、285）；290 主要承接 289、其次 291 的下降；291 主要承接 290、其次 289 的下降。固定截面与算子逐项核对一致，下降通过“固定散射系数 × 实际供给通量”传递。观测支持局部的外部供给下降向 289，再经三群内部耦合向下游传播；它不证明全局唯一原因。初始 P0 通量为 1 的平坦猜测不是收敛能谱。

也不能说三群从第一步起都持续下降：289 首次更新从 1 增至 2.01439878，290 第2次更新增加，291 的34次更新均下降；三群共同连续下降的已观测区间从第3次到第34次。

**九条供给。** 下表为 289/290/291 对接受群 RAW 跨群源降幅的贡献占比；各条边的相对降幅分别与上表供给群通量降幅相同。

| 接受群 | 来自289 | 来自290 | 来自291 | 三群合计 |
| --- | --- | --- | --- | --- |
| 292 | 7.0304% | 52.3337% | 34.5369% | 93.9011% |
| 293 | 5.5152% | 47.4885% | 33.7059% | 86.7095% |
| 294 | 4.6561% | 44.6565% | 33.4859% | 82.7985% |

接受群 MODAL 坐标中的三群合计占比分别为 89.4579%、81.6959%、78.4243%；不能与 RAW 份额混算。

**十二条反馈。** 295、296 的供给通量分别下降 34.1731%、34.2085%，其 RAW 边贡献按固定截面同步下降。下表是它们占六个接受群 RAW 源降幅的比例。

| 接受群 | 来自295 | 来自296 | 反馈合计 |
| --- | --- | --- | --- |
| 289 | 0.00016614% | 0.00001588% | 0.00018202% |
| 290 | 0.04923% | 0.00638% | 0.05561% |
| 291 | 0.53618% | 0.07908% | 0.61526% |
| 292 | 1.51734% | 0.23608% | 1.75341% |
| 293 | 2.53008% | 0.40270% | 2.93278% |
| 294 | 3.76095% | 0.60853% | 4.36948% |

本位置和相邻轮次中，反馈均不是主要下降来源。295、296 已属于外部 367 群，不能再与外部总量相加。例如 289 的外部份额 86.287809% 包含反馈 0.000182%，扣除反馈后的差额为 86.287627%。总变化减去三群和反馈后的差额包含其余供给及浮点归约差异，不是对剩余群的独立逐项求和。MODAL 负系数也不代表负的物理通量。

**其他源项与观测边界。** 单独考察末次第34轮，289/290/291 的 `(绝对streaming + 绝对radial) / 绝对rhs` 分别约 0.5003%、0.4136%、1.3324%；投影固定裂变项占 door 源约 0.01439%、0.01027%、0.00723%。这些是局部算子比例，不是全局泄漏或裂变因果份额。已完成相邻捕获中，旧输入等于前次实际更新，供给和反馈的下一轮预测与下一次实际输入核对一致；第34轮的 next 源没有第35轮完整 STATE 确认，仍只作预测。未收敛的内迭代不能解释为物理时间衰变。

**保存与检查。** 新 RESULT 为 18,955,112 字节，原 CLI 以预期停止状态退出 2，完整字段均保留且严格低于原 32 MiB 门；通用 16 MiB 元数据门不变。旧十流共有 **6,945 条**非时钟记录与前轮逐项一致。无损分析 gzip 为 224,290 字节（解压 1,306,060 字节），直接从实际日志生成；独立科学复算重新解析十一流、静态系数和相邻源乘积，实际退出 0。完整原 Host 保存态核验直接调用原函数，没有替换代码、globals 或 loader，实际退出 0，耗时 37.0611 秒、采样峰值 RSS 443.25 MiB；状态为 `PASS_SAVED_UPSTREAM291_EVIDENCE`，仍不授予收敛或物理资格。

本轮输出共 61,389,677 字节。临时构建及合成测试的四个自有目录在候选和必要证据全 SHA/current7 复核后清理，共 171,955,415 字节；未删除历史科学输入或结果。最终历史保留、133份运行时、十份初始化输入、进程退出、5份允许修改文件的最终身份与完整收尾计费见[独立保留核查](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/FINAL_INDEPENDENT_CHECK.json)。核查范围为 7,012 项旧身份、4,577 份完整 SHA（2,330,081,525 字节）、45 棵旧树及 148 项备份元数据、6 份小型备份锚；不等于全项目或大型备份载荷全量哈希。原备份不自动收录本轮新结果。

关键证据：[PLAN](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/PLAN.json)、[RESULT](validation/artifacts/a1b2a3-axial-upstream291-test-20261023/RESULT.json)、[原始运行回执](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/RUN_TOOLS.json)、[完整保存态核验](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/VERIFICATION.json)、[无损分析](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/UPSTREAM291_ANALYSIS.json.gz)、[独立科学复算](validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/SCIENCE_REVIEW.json)。PLAN SHA256 `0c544fada00de464566f828552b2f746ecbee984bb72e7d0d7d4dcdf7bf04848`；RESULT SHA256 `4e7652b8f891d0754222faad6e854fecb340e0c96edeafa950d73629080bb220`。当前只读核验入口见[运行时指南](runtime/a1b2a3/README.md#upstream291-bounded-observation-2026-10-23)。本轮授权已使用，未启动长时间输运。

### 286—288 受限观测：285 外部供给与三群内部耦合（2026-10-23）

本轮专用运行时新增第十二条诊断流：286/287/288 的通量、固定裂变源、散射源及算子项，向 289/290/291 的九条供给，以及 292/293 向六群的十二条反馈。独立候选为 133 文件、16,076,306 字节；117 条构建命令、19 项构建测试、44 项 Host/读取器测试和完整快速回归通过。删去新增八处诊断调用恢复上一版，删去全部 121 处调用恢复原数值源码；旧十一流前缀不变。复用原十份初始化输入与同字节别名修正版 deck，不重算 train、rank 或初始化。

实际授权仅本轮磁盘 2.875 GiB。新绑定、实际 `/bin/ps` 权限预检、完整只读计划预检及源码准入通过后，仅执行一次轴向短测。阶段共享 20 秒预算，子进程实际获约 19.81 秒，含退出清理耗时约 19.94 秒；采样 RSS 峰值 185.21875 MiB，Host 总耗时 47.44 秒。原 CPU 20 秒、512 MiB 采样 RSS、300 秒 Host、单线程、不重试及输出/日志/源码/控制目录上限全部保留。32 个完整块、736 条新记录，无截断、采样缺口或流限额触发；最后只有第33轮开始，不能说完成第33轮。最终更新范数 0.6674221376，尚远高于 5e-8，没有最终轴向场或物理准入。

以下比较**第31轮实际输入→第32轮实际输入**；后者逐项等于第31轮已完成更新。最后第32轮给出的下一轮源项仍为预测，不能当成第33轮实际输入。RAW 是 IR58/第10层原空间；MODAL 是接受群的八径向基底投影，两种分母不能混用。

| 能群 | 输入通量 old→next actual | 通量降幅 | RAW 跨群源降幅 | RAW 内部两群份额 | RAW 外部份额 |
| --- | --- | --- | --- | --- | --- |
| 286 | 2.003218291e-07 → 1.348201001e-07 | 32.6982% | 31.8971% | 19.7321% | 80.2679% |
| 287 | 3.328679490e-07 → 2.219292900e-07 | 33.3281% | 32.4540% | 65.5303% | 34.4697% |
| 288 | 3.790845997e-07 → 2.496614693e-07 | 34.1410% | 33.1869% | 81.4193% | 18.5807% |

286 的外部变化主导群为 285、284、109，其中 285 和 284 分别解释其 RAW 总源降幅的约 74.63% 和 5.25%；MODAL 外部排序则为 285、281、282。287 的内部下降主要来自 286，其次 288；288 主要来自 287，其次 286。288 的较小外部分量又主要来自 289 的回传。因而不能把所有下降都解释成单向向更小群号追溯，也不能用 RAW 某区域系数为零否定 MODAL 在其他径向区域的贡献。

三群在已观测的32次局部更新中均为 `new < old`。截面、固定裂变源与算子逐项不变，实际相邻通量和“固定散射系数×供给通量”严格衔接；初始 P0=1 的平坦猜测并非收敛能谱。末32轮固定裂变源仅占相应模态门口源约 0.00531%—0.00609%，局部 `(|streaming|+|radial|)/|rhs|` 约 0.257%—0.320%。这些证据支持供给下降与局部耦合传播的解释，不能证明全局唯一根因、完整迭代谱或未来收敛时间。

九条供给在第31→32轮的逐边结果如下；份额均以**接受群的总跨群源变化**为分母：

| 供给→接受 | RAW 源变化 | RAW 份额 | MODAL 份额 |
| --- | --- | --- | --- |
| 286→289 | -4.189394020e-09 | 4.143823% | 7.236072% |
| 287→289 | -2.077403460e-08 | 20.548060% | 19.711009% |
| 288→289 | -6.122159820e-08 | 60.555644% | 49.058130% |
| 286→290 | -2.500330987e-11 | 0.025909% | 1.864850% |
| 287→290 | -3.132924094e-10 | 0.324647% | 4.645327% |
| 288→290 | -2.894478655e-09 | 2.999380% | 8.583537% |
| 286→291 | -3.428654877e-13 | 0.000583% | 0.629425% |
| 287→291 | -3.834656152e-12 | 0.006518% | 1.720925% |
| 288→291 | -6.907041128e-11 | 0.117405% | 3.266524% |

三群供给对 289/290/291 的合计 RAW 份额分别为 85.2475%/3.3499%/0.1245%，MODAL 为 76.0052%/15.0937%/5.6169%。289 大部分下降已被直接供给解释；290、291 的“其余”还含它们与 289 的内部互供，不能误称全部来自更上游外部能群。

292/293 的反馈已包含在 367 群外部源中。以下以互斥分区计算其总份额，不再与外部源相加：

| 接受群 | 两反馈群 RAW 份额 | 两反馈群 MODAL 份额 |
| --- | --- | --- |
| 286 | 7.1894836e-11% | 5.5865701e-07% |
| 287 | 1.5779182e-09% | 3.073801e-06% |
| 288 | 1.6318889e-07% | 2.4777477e-05% |
| 289 | 0.0018419483% | 0.0036014524% |
| 290 | 0.35717636% | 0.27922607% |
| 291 | 3.2148369% | 3.8071409% |

向 286/287/288 的反馈不是本轮局部衰减主因；对 291 的反馈可量化但也非主导。对 291，292 与 293 分别占 RAW 源降幅约 2.51369% 与 0.70115%。剩余项按总变化减去两类已观测互斥贡献计算，含归约舍入差，不能当作逐个剩余供给群的独立和。

保存态分析逐项核对 672 个静态算子值、960 个散射/投影系数、1,536 个 RAW 乘积、93 个相邻通量、930 个相邻边贡献及 558 个外部源衔接；反馈另核对 768 个系数、乘积及实际供给见证与 744 个相邻贡献。旧十一流共 7,335 条共同非时钟记录一致。独立科学审查重新解析原日志并独立复算，完整报告和源码以单成员 gzip 无损保存，短摘要只引用完整内容，不删检查。

完整原 Host 保存态核验实际退出 0，耗时 39.62 秒、峰值 457.78125 MiB，保留 `STOPPED_NO_RETRY` 和全部未准入标记。构建/测试夹具初败、误用默认 Python 的准备拒绝，以及只读审查的回执字段/呈现容量初败均保留；这些没有创建额外工程尝试。唯一工程尝试已正常以 `STOPPED_NO_RETRY`、CLI 2 收尾，未重试、未启动长时间输运。

保留原138个计费根（含87原根）和全部固定预留，补齐临时源码与补丁计费后，启动前保守磁盘为 2,991,194,118 字节，源码计费 8,349,062 字节，分别低于本轮2.875 GiB及原8 MiB。完整128 MiB输出与2 MiB控制目录包络不变。本轮完成的临时副本共27份无损gzip归档，节省130,204字节；原输入、源码、历史结果与失败记录保留。规范结果源码、完整科学报告和最终审计采用带双SHA、尺寸及单成员检查的压缩入口，避免重复明文占用。

收尾首次只读核账发现：完整计入原128 KiB收尾预留后，源码包络超限523字节。保留该拒绝及冻结记录，将本轮已用的838字节分析命令元数据无损归档为控制目录内的426字节gzip，退役其唯一临时明文副本；控制目录仍按完整2 MiB计费，源码上限及原预留均不变。此调整不改求解、分析或核验源码，也不增加工程尝试。[核账拒绝与归档回执](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/FINAL_CHECK_INITIAL_FAILURE_TOOLS.json.gz)保留了原始字节身份和完整工具返回。

核查边界为 7,281 份历史文件身份、4,833 份完整SHA、48个旧目录树、21个旧进程组、148个备份元数据与6个备份锚点；五个当前入口/结果文档允许更新。最终完整保留与资源核账见下列独立回执，不能将部分范围核查说成整个项目所有字节已重哈希。

证据：[授权](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/ADDITIONAL_ATTEMPT_AUTHORIZATION.json)、[新计划](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/PLAN.json)、[唯一尝试](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/RUN_TOOLS.json)、[原始结果](validation/artifacts/a1b2a3-axial-upstream288-test-20261023/RESULT.json)、[完整分析](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/UPSTREAM288_ANALYSIS.json.gz)、[科学摘要及完整报告入口](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/SCIENCE_REVIEW.json)、[完整Host核验](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/VERIFICATION.json)、[最终保留审计](validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/FINAL_INDEPENDENT_CHECK.json)。

### 283—285 受限观测：282、281 外部供给与可量化反馈（2026-10-23）

新增第十三条独立诊断流，观察283/284/285的通量及源项、向286/287/288的九条散射供给，以及289/290向这六群的十二条反馈。前十二流完整字节前缀保留；新增八处调用后共129处，擦除新调用精确恢复288版，擦除全部诊断调用精确恢复原数值源码。候选133文件、16,124,096字节，117条编译命令全部成功，19项构建测试、52项Host/读取器测试、十三层合成解析与完整快速回归均实际通过。复用原十份初始化输入，不重新运行train、rank或初始化。

用户明确批准仅本轮磁盘为2.875 GiB。新绑定、实际进程监测权限预检、完整只读计划预检及独立源码准入均通过后，仅执行一次轴向短测。阶段共享20秒，子进程实际获19.8203秒，含退出清理耗时19.9357秒；采样RSS峰值195.640625 MiB，Host总耗时48.7294秒。原CPU20秒、512 MiB采样RSS、300秒Host、单线程、一次不重试及输出/日志/源码/控制目录上限均保留。28个完整块、644条新记录，无截断、采样缺口、流限额触发、诊断或清理错误。末次INNER_CHECK为0.7879378222241868，实际EPS为5.000000058430487e-8；最后仅第29轮SWEEP_BEGIN，没有第29轮完成、外循环完成或轴向最终解。

以下比较**第27轮实际输入→第28轮实际输入**；后者逐项等于第27轮已完成更新。第28轮给出的下一轮源项仍为预测，未获得第29轮完整STATE确认。RAW是IR58/第10层原空间，MODAL是接受群的八径向基底投影；不能混用分母，也不能用负的模态系数推断负物理通量。

| 能群 | 输入通量 old→next actual | 通量降幅 | RAW跨群源降幅 | RAW内部两群份额 | RAW外部份额 |
| --- | --- | --- | --- | --- | --- |
| 283 | 4.533062704e-07 → 2.836515946e-07 | 37.4261% | 35.5724% | 0% | 100% |
| 284 | 3.757396545e-07 → 2.329120650e-07 | 38.0124% | 36.3291% | 32.3567% | 67.6433% |
| 285 | 1.489225314e-06 → 9.210136151e-07 | 38.1549% | 37.3909% | 63.4490% | 36.5510% |

**三群下降的局部来源。** 284→283、285→283在IR58与全部八径向区域的截面均为零，MODAL耦合也为零。283的源降幅全部来自三群之外，RAW主要由282贡献82.8418%、281贡献16.9442%；MODAL排序为282、281、280，分别占62.5322%、20.6149%、10.0513%。284主要受到外部282下降影响（RAW总降幅的66.5381%），内部贡献来自283；285→284的RAW系数为零。285的内部283、284合计解释63.4490%，其外部主要为282、286、287，分别解释17.0795%、15.9827%、3.1741%。因此更大群号回传也参与本地变化。MODAL空间三群内部份额为0%/32.7898%/38.4656%；285在MODAL空间仍以外部变化为主，不能照搬RAW空间的内部主导结论。

283、284的全部28次观测更新均下降；285第1次由1升至1.2577340159，此后第2—28次下降，所以三群共同持续下降从第2次开始。固定截面、固定裂变源和算子不变；相邻实际通量及固定散射系数乘供给通量逐项衔接。初始P0=1是平坦猜测，并非收敛能谱。末28轮固定裂变项占对应模态门口源约0.00150%/0.00154%/0.00181%，局部`(|streaming|+|radial|)/|rhs|`约0.8762%/1.3919%/0.1866%。这些是局部项比例，不能等同全局泄漏或裂变因果份额，也不能据此证明唯一根因、全局迭代谱或最终收敛时间。

**九条下游供给。** 第27→28轮逐边结果如下，份额以各接受群总跨群源变化为分母。

| 供给→接受 | RAW源变化 | RAW份额 | MODAL份额 |
| --- | --- | --- | --- |
| 283→286 | -1.169899658e-10 | 0.044025% | 2.652440% |
| 284→286 | -1.358327309e-08 | 5.111592% | 4.451215% |
| 285→286 | -1.983512869e-07 | 74.642606% | 53.343172% |
| 283→287 | -8.600901843e-11 | 0.025049% | 2.644770% |
| 284→287 | -1.111931144e-10 | 0.032384% | 2.238675% |
| 285→287 | -1.120184274e-07 | 32.624349% | 22.347185% |
| 283→288 | 0 | 0% | 1.915686% |
| 284→288 | -1.504660103e-11 | 0.003917% | 1.802474% |
| 285→288 | -4.113611491e-10 | 0.107099% | 8.276397% |

三群合计解释286/287/288的RAW源降幅79.7982%/32.6818%/0.1110%，MODAL为60.4468%/27.2306%/11.9946%。283→288的RAW零贡献不能推出其MODAL贡献为零。后三群的剩余项包含它们自身的互供，不能全部称为更上游外部供源。

**289、290反馈。** 下表RAW各列以接受群的总RAW跨群源变化为分母，最后一列MODAL合计以对应接受群的总MODAL跨群源变化为分母。

| 接受群 | 来自289 RAW份额 | 来自290 RAW份额 | 两群RAW合计 | 两群MODAL合计 |
| --- | --- | --- | --- | --- |
| 283 | 0.0000283048% | 0% | 0.0000283048% | 0.0005886435% |
| 284 | 0.0000767680% | 0.0000000508% | 0.0000768188% | 0.0018575786% |
| 285 | 0.0047954804% | 0.0000006453% | 0.0047961257% | 0.0206629965% |
| 286 | 0.0544322913% | 0.0000077100% | 0.0544400012% | 0.0998891634% |
| 287 | 1.1239349561% | 0.0002470064% | 1.1241819625% | 1.0228641134% |
| 288 | 16.9806096713% | 0.0111593323% | 16.9917690035% | 17.6762483909% |

289、290对283—285的反馈很小；对288的约17%反馈已不可忽略，主要来自289。290→283在IR58的RAW截面为零，但径向4—7区域为2.9087152686457785e-9、区域8为3.723964747681663e-10，MODAL系数为1.5080863108710533e-9，反馈并非处处为零。反馈属于三群之外的367群源，不再与外部总量相加。采用互斥分区后，285的63.44896%内部、0.004796%反馈和36.54625%其余合计为总变化；“其余”是总量减去已观测贡献，含浮点归约差异，不是剩余各群的独立逐项和。

**保存与核查。** 保存态分析核对588个静态算子、840个散射/投影系数、1,344个RAW乘积、81个相邻通量、810个相邻边贡献及486个外部源衔接；反馈另核对672个系数、乘积与实际供给见证、648个相邻边贡献。旧十二流共有7,177条非时钟记录与前轮逐项一致。分析以183,782字节单成员gzip完整保存（解压1,096,206字节）；独立科学复算重新解析十三流并逐项复核，实际退出0。完整科学报告无损保留，摘要只作字段投影。第一次独立科学复算在数值检查结束后被继承的40 KiB局部呈现断言拒绝；保留真实失败及原包装器后，将本轮呈现包络设为48 KiB，实际41,040字节通过。该调整只影响审查输出呈现，不改变工程任何资源门或科学检查，也没有新增工程尝试。

新Host补齐前轮288版的完整保存证据闭合；新PLAN采用完整紧凑JSON专用写入，保留全部字段、独占创建、fsync、身份和SHA校验。PLAN为1,005,881字节；RESULT为19,522,589字节，原CLI以STOPPED_NO_RETRY正常退出2，通用16 MiB元数据门和精确RESULT的32 MiB门保持。完整原Host保存态核验直接调用原函数，未替换代码、globals或读取器，实际退出0，耗时43.8704秒、峰值489.65625 MiB，状态为PASS_SAVED_UPSTREAM285_EVIDENCE；仍保留STOPPED_NO_RETRY和全部未准入标记。最终历史保留、进程退出、资源包络与五份可修改文件最终身份见下列独立审计。

保留141个计费根（含原87根）、全部历史结果和固定预留；启动前完整计入128 MiB输出、2 MiB控制目录及原128 KiB收尾预留，保守磁盘为3,072,657,440字节，源码为8,317,643字节，低于本轮2.875 GiB和原8 MiB。必要证据封存后，仅清理本轮临时构建/合成测试的四个自有目录，共4,780文件、175,920,689字节；未删除旧科学输入、最终结果或失败记录。

历史核查范围为7,586项旧身份、5,125份完整SHA（2,492,126,551字节）、51个旧目录树、22个旧进程组、148项备份元数据及6份小型备份锚；五份当前入口/结果文档允许更新。此范围不等于全项目或大型备份载荷全量哈希；原备份不自动包含本轮新增结果。

证据：[授权](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/ADDITIONAL_ATTEMPT_AUTHORIZATION.json)、[新计划](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/PLAN.json)、[唯一尝试](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/RUN_TOOLS.json)、[原始结果](validation/artifacts/a1b2a3-axial-upstream285-test-20261023/RESULT.json)、[完整分析](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/UPSTREAM285_ANALYSIS.json.gz)、[独立科学复算](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/SCIENCE_REVIEW.json)、[完整Host核验](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/VERIFICATION.json)、[最终保留审计](validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/FINAL_INDEPENDENT_CHECK.json)。PLAN SHA256为`d20b3dd9df9522aa10cac4b7abc420b1cf40454e31632354c272f4ea8d3fa0a6`，RESULT SHA256为`bc085ecda41351b8a88cd943abd7e562963c5017f989ce05a0b8d5bbdc4f6256`。本轮授权已经使用，未重试、未启动长时间输运。

### 280—282 受限观测：279、278 外部供给与向下游传播（2026-10-23）

本轮新增第十四条诊断流，观察280/281/282的通量与源项、向283/284/285的九条散射供给，以及286/287向这六群的十二条反馈。旧十三流完整字节前缀保留；新增八处诊断调用，总计137处，擦除新增调用恢复285版，擦除全部调用恢复原数值源码。候选为133文件、16,188,323字节，117条编译命令、19项构建测试、58项Host/读取器测试、十四层合成读取及完整快速回归均已通过。求解公式、容差和原十份初始化输入均不变。

静态读取及实际日志分别确认：281→280、282→280、282→281在全部八径向区域的散射系数及MODAL耦合均为零；280→281以及280/281→282存在非零供给。280→285在IR58的RAW系数为零，MODAL系数却为0.015864081997093788，两种坐标不能互相替代。新静态报告同时校正了继承说明中的过时组号；旧285静态报告那一句说明的组号有误，但实际计算组号和已验证数值正确，旧证据保持原样。

本轮已建立历史保留基线：7,847项不可修改身份、5,374份完整SHA（2,572,852,554字节）、54棵旧目录树、23个旧进程组，另有148项备份元数据与6份小型备份锚。五份当前文档和入口允许更新；这些检查不代表大型备份载荷或整个项目所有字节已重新哈希。

用户明确批准仅本轮磁盘为3 GiB后，新Host/FD身份、完整只读计划预检、实际作用域进程监测预检及独立源码准入均通过，仅执行一次轴向短测。阶段共享20秒，子进程实际获19.8197443秒，含退出清理耗时19.9499964秒；采样RSS峰值197.21875 MiB，Host总耗时49.3273788秒。原CPU20秒、512 MiB采样RSS、300秒Host、单线程、一次不重试及所有输出/日志/源码/控制目录上限不变。31个完整块、713条新记录，无缺口、截断、流限额触发、诊断或清理错误。末次INNER_CHECK为0.7060159953158722，实际EPS为5.000000058430487e-8；最后仅第32轮SWEEP_BEGIN，没有第32轮完成、外循环完成或轴向最终解。原CLI正常退出2，完整RESULT为23,531,036字节，低于原32 MiB精确结果门。

保留全部144个计费根（含原87根）、历史文件和固定预留，启动前完整计入128 MiB未来输出、2 MiB控制目录及原128 KiB收尾预留后，保守磁盘为3,153,248,985字节，源码为8,330,899字节，分别低于3 GiB及原8 MiB。后续保存态核验及收尾源码另按完整清单计费，不能沿用启动前数值冒充最终核账。

以下比较**第30轮实际输入→第31轮实际输入**；后者逐项等于第30轮已完成更新。第31轮给出的下一轮源项仍为预测，没有第32轮完整STATE确认。RAW为IR58/第10层原空间，MODAL为接受群的八径向基底投影，各份额使用同一接受群、同一坐标的总源变化作分母。

| 能群 | 输入通量 old→next actual | 通量降幅 | RAW跨群源降幅 | RAW内部份额 | RAW外部份额 |
| --- | --- | --- | --- | --- | --- |
| 280 | 5.139030757e-07 → 3.490388003e-07 | 32.0808% | 31.8913% | 0% | 100% |
| 281 | 5.548087962e-07 → 3.777701795e-07 | 31.9098% | 31.6379% | 99.4750% | 0.5250% |
| 282 | 3.655504448e-07 → 2.489683292e-07 | 31.8922% | 31.6150% | 99.8029% | 0.1971% |

**三群下降的局部来源。** 280的源变化全部来自三群之外，RAW主要由279、278解释93.5786%、6.05175%，109占0.33015%；MODAL前三项为279、278、277，分别占59.0457%、18.1857%、12.5830%。281内部下降全部来自280，282内部下降来自280和281。它们在MODAL空间的内部份额为64.9361%、84.0860%，与RAW近乎全部内部主导的比例不同。固定散射系数乘实际供给通量与下一轮源项逐项衔接，支持外部供给经280、281向后传播的局部解释；尚未独立归因279等更上游群自身的全部变化。

三群各31次观测更新均下降，首轮从平坦猜测1分别降至0.9643634981、0.7989045237、0.4714274063。固定截面、算子和裂变源未变；末31轮固定裂变项占模态门口源约0.010173%/0.008297%/0.006201%，局部`(|streaming|+|radial|)/|rhs|`约0.30194%/0.30668%/0.45777%。这些是局部项比例，不能等同全局泄漏或裂变因果份额；负模态系数不代表负物理通量，迭代变化也不是物理时间衰变。此短测不能证明唯一全局根因、全局迭代谱或最终收敛时间。

**九条下游供给。** 第30→31轮的实际逐边变化如下。

| 供给→接受 | RAW源变化 | RAW份额 | MODAL份额 |
| --- | --- | --- | --- |
| 280→283 | -1.264722184e-11 | 0.034056% | 11.113928% |
| 281→283 | -6.761371834e-09 | 18.206524% | 21.507412% |
| 282→283 | -3.025618560e-08 | 81.471627% | 59.711818% |
| 280→284 | -3.349652782e-13 | 0.000983% | 10.748192% |
| 281→284 | -8.390271208e-11 | 0.246276% | 14.458204% |
| 282→284 | -2.327372807e-08 | 68.314441% | 38.994967% |
| 280→285 | 0 | 0% | 10.288460% |
| 281→285 | -5.888120456e-11 | 0.091805% | 16.392630% |
| 282→285 | -1.198103639e-08 | 18.680260% | 18.646092% |

三群合计解释283/284/285的RAW源降幅99.7122%/68.5617%/18.7721%，MODAL为92.3332%/64.2014%/45.3272%。280→285的RAW零贡献不能推出MODAL零贡献。后三群的剩余项含其自身互供，不能全部称为更上游外部供给。

**286、287反馈。** RAW各列以接受群总RAW源变化作分母，末列以其总MODAL源变化作分母。

| 接受群 | 来自286 RAW份额 | 来自287 RAW份额 | 两群RAW合计 | 两群MODAL合计 |
| --- | --- | --- | --- | --- |
| 280 | 0.00000573058% | 0.000000728792% | 0.00000645937% | 0.00003340806% |
| 281 | 0.00013346728% | 0.00003812081% | 0.00017158809% | 0.00140545063% |
| 282 | 0.01312241995% | 0.00135533475% | 0.01447775470% | 0.02938032540% |
| 283 | 0.12775632045% | 0.01592574266% | 0.14368206311% | 0.16172627982% |
| 284 | 0.67355100669% | 0.09953651330% | 0.77308752000% | 0.67280035145% |
| 285 | 15.17102187447% | 3.10048183284% | 18.27150370730% | 16.56719118317% |

反馈对280—282很小，但对285的约18.27%不可忽略，主要来自286。反馈原已属于三群之外的367群源，不再与外部总量相加。285的互斥分区为18.77207%本轮三群供给、18.27150%两群反馈和62.95643%其余；“其余”为总量减去已观测贡献，含归约舍入差，并非其余所有群的独立逐项和。

**保存态分析。** 核对651个静态算子值、930个散射/投影系数、1,488个RAW乘积、90个相邻通量、900个相邻边贡献及540个外部源衔接；反馈另核对744个系数、乘积和实际供给见证，以及720个相邻边贡献。旧十三流共7,821条共同非时钟记录精确一致。完整分析单成员gzip为200,201字节（解压1,193,821字节）；独立科学复算重新解析原日志并逐项重算，实际退出0。完整科学报告和源码无损保存，42,839字节局部展示包低于48 KiB，不改变工程资源门。

**完整Host核验与收尾。** 原包装器的默认分配器及标准malloc两次只读检查均在原elapsed/RSS合并门拒绝，失败回执未记录精确峰值，原失败、完整stderr、空stdout及原包装器均保留。随后仅将包装器自身重复plan/bindings数据的加载延后到原核验返回并释放完整诊断之后，全部原Host函数、代码、globals、通用读取器、32 MiB结果门及资源上限保持。新包装器真实函数归属预检通过；完整原`host.verify`实际退出0，耗时48.1460322秒、峰值506.78125 MiB，低于原512 MiB，默认Python分配器。返回保留STOPPED_NO_RETRY及全部未准入标记。没有采用派生验证函数、流式比较替代或额外工程尝试。核验结果及其真实工具回执见下方链接。

最终审计绑定本轮实际运行、原始结果、完整科学报告、成功核验及两次只读失败，对上述历史保留边界、原十份输入、133份运行时文件、全部实际输出、进程退出及五份允许修改文件逐项复核。磁盘与源码计费保留原完整128 KiB收尾预留、2 MiB控制目录、128 MiB输出及所有原固定预留，并补计新旧核验执行副本；最终数值以独立回执为准。大型备份载荷没有全量重哈希，旧备份也不自动包含本轮新增结果。

合成测试覆盖主日志68块、冻结分支4块、零截面分支4块，以及108条RAW为零但MODAL非零的边；流上限、断尾与完整日志超限拒绝均通过。新增零截面用例最初因测试夹具相邻状态不一致失败，修正夹具后58项全部通过，首败回执保留。一次源码身份摘要发生纳秒整数呈现舍入，原摘要保留且未作准入依据，另由Python完整重读产生精确身份回执，源码SHA与字节未变。独立保留核查通过；候选及必要日志完整归档后，仅精简本轮四个自有临时构建/测试目录，共4,776文件、178,972,914字节，旧科学输入与结果均未删除。

构建与准备证据：[构建](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/build-evidence/BUILD_TOOLS.json)、[静态输入](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/UPSTREAM282_INPUTS.json)、[十四流合成读取](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/PARSER_SYNTHETIC_CHECK.json)、[完整快速回归](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/FAST_CHECK.json)、[历史保留核查](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/PREPARATION_PRESERVATION.json)、[完整资源估计](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/RESOURCE_ESTIMATE.json.gz)、[本轮已批准的两行磁盘补丁](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/proposed_disk_budget.patch)。


本轮实际证据：[授权](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/ADDITIONAL_ATTEMPT_AUTHORIZATION.json)、[新计划](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/PLAN.json)、[唯一工程尝试](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/RUN_TOOLS.json)、[原始结果](validation/artifacts/a1b2a3-axial-upstream282-test-20261023/RESULT.json)、[完整分析](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/UPSTREAM282_ANALYSIS.json.gz)、[独立科学复算](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/SCIENCE_REVIEW.json)、[完整原Host核验](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFICATION.json)、[核验真实工具回执](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFY_TOOLS.json)、[首次只读拒绝](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFY_INITIAL_FAILURE_TOOLS.json)、[malloc只读拒绝](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFY_MALLOC_FAILURE_TOOLS.json)、[最终保留审计](validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/FINAL_INDEPENDENT_CHECK.json)。PLAN SHA256为`611fafd3a329b7a7f634fe3b2bb0e609d0fb42e6b65f152c15a360a2a16b981f`，RESULT SHA256为`c7b92de95bac7539c53f80d97d0e4d8f050faf1a7a57f9553a01ffb356dcee9c`。本轮工程授权已用，未重试、未启动长时间输运。

### 277—279受限观测：局部供给已复核，完整Host核验未通过（2026-10-23）

本轮已补充第十五条诊断流，观察277/278/279的通量与源项、它们向280/281/282的九条散射供给，以及283/284向这六群的十二条反馈。旧十四流保持完整字节前缀，新增八处诊断调用，总计145处；擦除新增调用恢复282版，擦除全部调用恢复原数值源码。候选运行时133文件、16,252,497字节，117条编译命令、19项构建测试、68项Host/读取器测试、十五流合成读取及完整快速回归均已通过。仍复用原十份初始化输入，未重新初始化。

静态输入确认：283/284向277—282的十二条反馈在全部八径向区域的散射系数和MODAL耦合均为零；278/279→277、279→278也为零。277→281、277→282、278→282在IR58的RAW系数为零，但MODAL耦合分别约为0.0167831、0.000245606、0.0109738，不能将局部RAW零项当作全空间零贡献。后续实际日志和独立复核分别验证了这些零项及非零投影，动态归因见下表。

新Host补齐前轮282的243份唯一保存证据（86,025,689字节），包括成功核验和两次只读核验失败。为降低新诊断嵌套结果的比较内存，仅将新279版`verify`的一处完整诊断JSON比较改为精确分块比较：先完整编码验证左、右两侧，再以64 KiB字符块比较直到双方EOF，保持原有限数值、排序和编码语义，不以摘要替代内容。单个JSON字符串token仍可能超过块长，整个Host的512 MiB门保持。类型差异、Unicode、边界、晚到非法值、完整EOF及预算拒绝测试均通过；独立AST反向检查确认其余核验逻辑保持。旧Host、共享读取器、全部工程资源门和数值求解代码均未修改。

合成日志验证68个主块、冻结及零截面分支各4块、108条RAW零但MODAL非零的边，及4,096事件上限、断尾和完整日志超限拒绝。必要日志无损归档后，仅清理本轮四个临时构建/测试目录，共4,780文件、181,053,995字节。测试夹具、归档包装和CLI参数适配中发生的首次失败均保存真实回执，未产生工程尝试。

历史保留核查通过：8,112项不可修改身份、5,627份完整SHA（2,659,073,078字节）、57棵旧目录树、24个旧进程组、148项备份元数据及6份小型备份锚保持完整。五份当前文档和入口允许更新；此范围不代表全项目或大型备份载荷全量重新哈希，原备份也不自动包含本轮新增文件。

资源估算保留147个计费根（含原87根）、全部历史结果、原固定预留，并完整计入128 MiB未来输出、2 MiB控制目录和128 KiB收尾预留。实际源码准入完整核账为3,239,386,128字节（约3.01691 GiB），低于本轮批准的3.125 GiB（3,355,443,200字节），余116,057,072字节；保守源码为8,386,995字节，原8 MiB门尚余1,613字节；源码、历史空间和空闲空间检查均通过。新PLAN预检与保存态核验助手采用C内固定源码，以CLI参数接收完整身份，prepare将二者的完整pin登记在PLAN support中，validate_plan逐项核对当前身份。这样可直接运行唯一源码而不绕开原本地依赖守卫，也不再保留临时源码副本。新增缺失、错路径、SHA、大小、身份和软链拒绝测试通过，修订版68项测试与完整快速回归均通过；初版67项测试的源码及真实回执另行无损保留。上述准备检查不替代完整原Host保存态核验，其实际拒绝结果见下文。独立源码草案检查曾因不同Python版本的AST摘要表示差异拒绝，改为固定同一函数的精确源码摘要后通过，原失败与原草案保留，Host本身未改。

用户已明确批准本轮3.125 GiB，Host/FD仅绑定本轮磁盘常量和授权摘要。授权后68项测试、完整PLAN预检、实际作用域RSS权限预检及独立源码审查通过。PLAN SHA256为`d89a5d16268fe941253c47c2c43065f8df362344ca645714e89c0ac5816e3a46`。源码审查首次因临时清理工具回执字段读取错误停止，修正审查脚本后通过；原脚本、原冻结清单及失败真实回执均保留，未发生工程调用。

首次`RUN_ONCE.py`入口调用以真实退出码1拒绝：`KeyError('actual_terminal_return')`。原因是成功源码审查的工具回执包装字段误写为`terminal/closed/exit_code`，而Host和FD要求`actual_terminal_return/observed_closed/original_integer_exit_code`。失败发生在Host的`source_review()`，早于同进程RSS预检、输出目录、执行声明、输入复制及Dragon启动。这次入口调用未启动工程、没有求解日志或RESULT。原错误回执已逐字节无损归档，原实际终态和全部工具返回未改，只修正包装字段。

修复后在禁止创建子进程的作用域调用原`source_review()`，2个正例和12个错误回执拒绝用例全部通过；完整原`validate_plan()`再次通过，耗时9.11985秒、采样峰值367,329,280字节。用户随后明确额外授权一次短测，原源码、PLAN、初始化、运行时和资源限额均未变。新授权及额外入口准入另行保存，原执行入口和argv记录保留。合计执行入口调用两次，其中首次在声明前被拒，实际Dragon工程仅启动一次；授权后的实际工程没有重试、没有延时。20秒、512 MiB RSS、300秒Host、单线程以及仅本轮3.125 GiB磁盘上限保持。

额外工程启动前的独立完整核账再次通过：保守磁盘3,239,388,438字节（约3.01692 GiB），保守源码仍为8,386,995字节；2 MiB控制目录、128 MiB未来输出及全部原预留保持。84份冻结控制文件和7份源码身份/SHA未变，8,112项旧身份与5,627份完整SHA、57棵旧树、24个旧进程组及148项备份元数据再次核对通过。

本轮7份准备期JSON报告已单成员gzip无损归档，原始完整pin、SHA和字节数与归档映射保存在`REPORT_ARCHIVES.json`；这只减少本轮控制目录重复载荷，没有删除旧实验文件。完整2 MiB控制目录和所有原预留仍计入上述包络。

**实际工程与独立科学复核。** 唯一实际短测按自有子进程墙钟上限停止，工程CLI退出2，RESULT为`STOPPED_NO_RETRY`，SHA256 `321c049ffa189c910c2979052a86caa9a19699b6ba6705fc81e4c735797c03ea`，24,632,599字节。得到30个完整块、690条第十五流事件，无断尾、采样缺段或trace cap；子进程约19.9647秒，采样峰值RSS 220.59375 MiB，Host约50.006秒。第30次`INNER_CHECK`为0.7405127512975279，阈值为5.000000058430487e-8；最后记录是第31次`SWEEP_BEGIN`，没有第31次完成STATE、外循环完成或`ax_current.xsm`。旧十四流共同9,004条非时钟记录完全一致。

保存态分析及独立重新解析、逐边乘积和跨轮衔接复核均实际退出0。完整分析以135,515字节单成员gzip保存，解析后的原canonical JSON为1,041,513字节；没有改键序或数值。完整科学报告和完整科学源码也保留gzip，2,413字节摘要仅省略展示字段，所有35个输入完整pin和全部数值检查仍在完整报告中，完整科学呈现包为30,843字节。这些PASS不替代下面尚未通过的完整Host核验。

**实际29→30的时间与分母。** 下表通量比较第29次输入与第30次实际输入，后者等于第29次更新输出；源项比较两次实际输入所使用的源。它不是第29次输出到第30次输出，也不是物理时间间隔。三群全部30次已观测更新均有`new < old`，但末次`next`源仍是预测，不能借第31次扫掠入口认定已兑现。RAW指IR58/第10轴向层局部值，MODAL指八径向区域的投影；各比例分别除以同一空间、同一接受群的源变化，不能交叉代入分母。

| 核心群 | 实际输入通量下降 | RAW跨群源下降 | RAW内部 / 外部占源下降 | MODAL内部 / 外部占源变化 |
| --- | ---: | ---: | ---: | ---: |
| 277 | 33.286107% | 32.912724% | 0% / 100% | 0% / 100% |
| 278 | 33.033066% | 32.882751% | 92.763135% / 7.236865% | 47.884976% / 52.115024% |
| 279 | 32.629789% | 32.694290% | 99.825167% / 0.174833% | 76.880955% / 23.119045% |

277的RAW外源下降由276、275主导；MODAL外源变化的首项是273，其后为276、274。273的局部RAW系数为零，但投影贡献非零，不能沿用RAW排序解释MODAL。278的RAW内部下降来自277，279来自277和278；固定系数与实际供给通量及下一轮源项的衔接均逐项相等。这支持所观测局部传播关系，不证明更上游的唯一根因或全局收敛。

**九条供给。** 表中每项分别占接受群在29→30的RAW源下降或MODAL有符号源变化；例如277→281的RAW为零，而MODAL占6.810289%。

| 接受群 | 供给群 | RAW占比 | MODAL占比 |
| --- | --- | ---: | ---: |
| 280 | 277 | 0.039293% | 12.757135% |
| 280 | 278 | 6.118846% | 18.294918% |
| 280 | 279 | 93.675832% | 58.810004% |
| 280 | 三群合计 | 99.833970% | 89.862057% |
| 281 | 277 | 0% | 6.810289% |
| 281 | 278 | 0.010622% | 11.708556% |
| 281 | 279 | 0.245649% | 13.493478% |
| 281 | 三群合计 | 0.256270% | 32.012323% |
| 282 | 277 | 0% | 0.108666% |
| 282 | 278 | 0% | 5.324408% |
| 282 | 279 | 0.000993% | 8.727725% |
| 282 | 三群合计 | 0.000993% | 14.160799% |

**十二条反馈。** 283、284各自向277、278、279、280、281、282的实际RAW与MODAL旧贡献、下一轮预测贡献及29→30变化全部为零；静态八径向系数与投影耦合也为零。反馈仍按外部源的子集处理，没有重复相加。其余贡献按总源变化减去互斥的上游供给和反馈得到，含归约舍入差，不能冒称独立求和的全部外源。第30次局部`(|streaming|+|radial|)/|rhs|`为277/278/279的0.107089%/0.172563%/0.247782%，这是局部算子项比值，不是全局泄漏份额。

**完整Host核验与收尾状态。** 三次保存态调用都执行原Host完整核验，且都因峰值超过原512 MiB而退出1：默认分配器524.390625 MiB，`PYTHONMALLOC=malloc`为522.53125 MiB，标准GC配置为540.90625 MiB。函数、代码、命名空间和资源限额未替换或放宽，三次均无工程启动。所有真实拒绝回执保留，不再尝试核验配置；因此完整Host保存态核验和完整收尾准入未通过，不能声称最终审计通过。工程的受限观测与独立科学复核各自成立，但没有轴向最终解或物理合格结论。

实际观测证据：[额外一次授权](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/RECEIPT_FIX_EXTRA_AUTHORIZATION.json)、[唯一实际工程回执](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/RUN_TOOLS.json)、[RESULT](validation/artifacts/a1b2a3-axial-upstream279-test-20261023/RESULT.json)、[完整分析](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/UPSTREAM279_ANALYSIS.json.gz)、[独立科学摘要](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SCIENCE_REVIEW.json)、[完整科学报告](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SCIENCE_REVIEW.full.json.gz)、[默认分配器拒绝](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/VERIFY_INITIAL_FAILURE_TOOLS.json)、[malloc拒绝](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/VERIFY_MALLOC_FAILURE_TOOLS.json)、[GC配置拒绝](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/VERIFY_GC_FAILURE_TOOLS.json)。已使用入口不可原地重放，所有历史证据和首次声明前失败保持保留。

准备证据：[构建](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/build-evidence/BUILD_TOOLS.json)、[静态输入](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/UPSTREAM279_INPUTS.json)、[十五流读取](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PARSER_SYNTHETIC_CHECK.json)、[完整快速回归](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/FAST_REVISED_CHECK.json.gz)、[历史保留](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PREPARATION_PRESERVATION.json)、[资源估算](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/RESOURCE_ESTIMATE_REVISED.json.gz)、[本轮已批准的两行补丁](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/proposed_disk_budget.patch)。

本轮实际与修复证据：[授权](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/ADDITIONAL_ATTEMPT_AUTHORIZATION.json)、[冻结计划](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PLAN.json)、[独立源码准入](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SOURCE_REVIEW.json)、[执行前失败真实回执](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/RUN_INITIAL_FAILURE_TOOLS.json)、[原回执归档与修正映射](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SOURCE_RECEIPT_CORRECTION.json)、[修复只读核验](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SOURCE_RECEIPT_RECHECK.json)、[再次完整计划预检](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PLAN_POSTCORRECTION_PREFLIGHT.json)、[已用额外授权入口](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/RUN_AFTER_RECEIPT_FIX.py)、[无损报告归档映射](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/REPORT_ARCHIVES.json)、[修复后完整保留与资源核查](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/RECEIPT_FIX_PREPARATION.json)。

本轮另行进行的[有限保留与短测文件完整性检查](validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PRESERVATION_CLOSURE.json)不替代原最终准入；具体覆盖与结果以该回执为准，不将其表述为完整Host核验或最终审计通过。

### 277—279完整保存态核验内存修复（2026-10-24）

复用上述原PLAN、24,632,599字节RESULT及全部初始化输入，未重跑输运。修复后的完整核验实际退出0，状态为PASS_REPAIRED_FULL_SAVED_VERIFICATION；峰值505,708,544字节（482.28125 MiB），含追加资源实扫共57.61999秒。原300秒、512 MiB、单线程、磁盘与源码上限及固定预留均保持。

峰值来自两处对象存活重叠：14层日志解析器递归时保留已不再使用的文本/行列表；精确比较完成后，解析出的整份诊断仍与保存态结果共同存活，进入XSM别名检查。显式派生读取器提前释放第一类缓冲，核验入口在比较成功后立即释放第二份诊断。逐层AST反向还原与原完整核验AST检查通过；20个原模块、229个原函数及其globals身份不变。全部输入身份、完整诊断比较、声明、别名、阶段、资源实扫与最终RESULT检查仍执行；并非直接调用未修复的原verify。

新9项解析等价/拒绝测试通过；新增7项AST反例及5条模拟路径验证释放时机和原检查顺序。原68项功能断言通过，分批后67项满足资源门；单独81轮合成夹具仍以632.48 MiB被拒，该拒绝后未再执行旧夹具，也未重跑含native探针的完整快速套件。统一快速入口已加入新测试。

修复中两次只读拒绝保留：仅共享字典时514.03125 MiB；仅释放解析缓冲时512.96875 MiB。它们和原三次拒绝均未改成PASS。新任务的失败源码、完整命令及回执采用无损归档；差分源码可由本轮最终源码精确重构并核对完整SHA。所有新证据、真实临时执行副本、代码和文档增长共同计入既有128 KiB收尾额度。

[完整核验报告](validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/VERIFICATION.json)、[真实退出回执](validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/VERIFY_TOOLS.json.xz)、[检查回执](validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/CHECK_TOOLS.json.xz)、[本轮保留核查](validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/FINAL_CLOSURE.json.xz)分别记录核验与保留范围。此前限于保留性的收尾记录仍保留原状态；本次不宣称全项目或大型备份载荷全量审计。

原30块、690条事件及STOPPED_NO_RETRY不变；没有第31轮完成状态、轴向最终解、收敛或物理合格结论。

### 81轮合成测试内存修复（2026-10-24）

完整81轮用例及全部相关检查已通过，未重跑输运或调用完整Host核验。新纯测试入口实际退出0，89项无跳过、预期失败或错误：原68项完整保留，另含4项入口/等价检查、8项夹具工厂回归和9项既有读取器回归。三段合用原300秒期限，实际31.95047秒；父进程限制32 MiB、唯一活动子进程限制480 MiB，单线程，合计仍受原512 MiB约束。实际父进程峰值18.671875 MiB，与最大子进程峰值相加的保守上界为475.046875 MiB。

| 检查段 | 实际项数 | 子进程峰值 | 耗时 |
| --- | ---: | ---: | ---: |
| 完整81轮及原采样断言 | 1 | 456.375 MiB | 8.72742秒 |
| 其余原测试，含完整32 MiB边界及原mock | 67 | 283.90625 MiB | 14.97008秒 |
| 等价、身份、拒绝与源码保持回归 | 21 | 126.78125 MiB | 8.15326秒 |

根因是13层夹具生成函数在提取checks之后仍持有完整parsed结果，叠加14层解析器的无用文本缓冲；大夹具结束后，同一Python进程的内存残留又会与后续大边界测试重叠。新工厂在提取checks后释放parsed，并复用已验证的读取器释放逻辑；11个base_log的全部原转换（含固定点归零）也保留。逐函数AST逆还原和小夹具逐字节/完整读回等价均通过。81轮原方法仅绑定新的夹具与读取器调用，四条原断言不变；其余67项仍用原方法、原读取器和原mock。三个测试进程严格顺序执行，用独立进程释放测试间残留，并不缩小输入或边界数据。

81轮实际生成17,288,718字节、21,958行完整夹具，SHA256为`eb1487d9804e46c141f969b715d685e086502626ce013f72f9d8cd595c47ff8d`。原断言确认67个采样块、唯一66—79缺口、不得声称跨缺口传播到80、必须确认80→81相邻传播。大夹具不另存重复副本，保留可复现代码、输入身份与结果摘要。

当前入口：`sh script/spot-env.sh python3 -B validation/axial_material/run_a1b2a3_synthetic_memory.py`。`run_fast.sh`已用此89项入口替换旧68项和9项入口；本轮只验证其shell语法，没有重跑包含native组件的完整spot-fast。旧源码和旧632.484375 MiB拒绝保持原样。修复中两次同进程拒绝也保留：先执行81轮后32 MiB边界达到556.703125 MiB；恢复原顺序并逐项GC仍达到512.4375 MiB。这两份失败报告不作为通过证据。

[最终89项报告](validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/SUITE.json)、[完整81轮报告](validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/GAP.json)、[真实工具退出回执](validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/SUITE_TOOL_RETURN.json)及[保留核查](validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/PRESERVATION.json)记录验收范围。384份原文件、四个历史目录集合及两份上次执行源码副本均通过完整SHA/身份检查；原PLAN、RESULT、初始化和既有失败证据不变。此项是软件测试修复，原30块/690事件、STOPPED_NO_RETRY及无轴向最终解的科学结论不变。
