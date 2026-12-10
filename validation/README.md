# SPOT validation

当前主线（D4-A 秩 3、IRENA 单组件真实轴向、IRENA-30 全堆两步法）的结果见根目录
[MAIN_LINE.md](../MAIN_LINE.md)（英文简介），运行步骤见 [SPOT_doc/MAIN_LINE_ZH.md](../SPOT_doc/MAIN_LINE_ZH.md)；目录和文档的现行/历史标注见 [SPOT_doc/REPO_MAP_20261205.md](../SPOT_doc/REPO_MAP_20261205.md)。

| 目录 | 内容 |
|---|---|
| `d4_reference/` | D4-A 主线脚本、参考与检验工具；`history/` 是不在主线依赖里的旧脚本和 9–10 月材料审计文档 |
| `irena_axial/` | IRENA 单组件真实轴向验证 |
| `irena_core3d/` | IRENA-30 全堆两步法（DRAGON → DONJON，SPOT 轴向截面） |
| `artifacts/` | 各轮计算结果（大多不进 git） |
| `axial_material/`, `iterative/`, `level1/`, `level2/`, `a1b2a3_reference/` | AAA / A1—B2—A3 时期的代码与记录（历史） |

原来 1577 行的验证入口表（10 月 A1—B2—A3 的 Host/upstream 检查）原文保留在
[README_A1B2A3_20261026.md](README_A1B2A3_20261026.md)，更早的快照在 [README_HISTORY.md](README_HISTORY.md)。
