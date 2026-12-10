# d4_reference/history（2026-12-06 归档）

只移动，未删除。这里是静态分析下不在 SPOT 主线依赖里的 D4-A 脚本（材料/温度审计、旧 CE 生产与棒功率、被取代的诊断、
性能实验、三维参考辅助）和 9–10 月的材料审计文档。主线依赖用 `SPOT_doc/MAIN_LINE_ZH.md` 第 4 节的命令、`Makefile`/`run_fast.sh`
和 `irena_axial`/`irena_core3d` 全部脚本做导入和路径闭包得到，见 `SPOT_doc/REPO_MAP_20261205.md` 第 3 节。

移动时做的机械修正：`ROOT = …parents[2]` 改为 `parents[3]`；`sys.path` 同时加入本目录和 `d4_reference/`
（这些脚本仍导入留在上一级的模块）；三处 `HERE` 指回 `d4_reference/`；`run_material_epoch_audit.sh` 的 ROOT 多上一级。
这些脚本没有重新运行过；要复用时先跑一遍它自己的 `test_*`。
