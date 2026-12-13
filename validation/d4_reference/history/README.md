# d4_reference/history (archived 2026-12-06)

Moved only, nothing deleted. This holds the D4-A scripts that static analysis shows are not dependencies of the SPOT main line (material/temperature audits, old CE production and pin power, superseded diagnostics,
performance experiments, 3D reference helpers) and the September-October material audit documents. The main-line dependencies were obtained by import and path closure over the commands in section 4 of `SPOT_doc/MAIN_LINE_DETAILS.md`, `Makefile`/`run_fast.sh`
and all scripts in `irena_axial`/`irena_core3d`.

Mechanical fixes made during the move: `ROOT = …parents[2]` changed to `parents[3]`; `sys.path` now adds both this directory and `d4_reference/`
(these scripts still import modules left one level up); three `HERE` now point back to `d4_reference/`; the ROOT in `run_material_epoch_audit.sh` goes up one more level.
These scripts have not been rerun; before reusing one, first run its own `test_*`.
