# SPOT validation

Results of the current main line (D4-A rank 3, IRENA single assembly with real axial layout, IRENA-30 full-core two-step) are in the root
[MAIN_LINE.md](../MAIN_LINE.md) (short overview); run steps are in [SPOT_doc/MAIN_LINE_DETAILS.md](../SPOT_doc/MAIN_LINE_DETAILS.md).

| Directory | Contents |
|---|---|
| `d4_reference/` | D4-A main-line scripts, reference and checking tools; `history/` holds old scripts that the main line does not depend on and the September–October material audit documents |
| `irena_axial/` | IRENA single-assembly real-axial validation |
| `irena_core3d/` | IRENA-30 full-core two-step (DRAGON → DONJON, SPOT axial cross sections) |
| `artifacts/` | Computation results of the various runs (mostly not tracked in git) |
| `axial_material/`, `iterative/`, `level1/`, `level2/`, `a1b2a3_reference/` | Code and records from the AAA / A1—B2—A3 period (historical) |

The original 1577-line validation entry table (the October A1—B2—A3 Host/upstream checks) is kept verbatim in
[README_A1B2A3_20261026.md](README_A1B2A3_20261026.md); an earlier snapshot is in [README_HISTORY.md](README_HISTORY.md).

On 2026-12-13 the October process records were removed from the public tree: the dated sealed-review
directories and `.txt` progress logs under `axial_material/`, the `archive/axial_material_snapshots/`
snapshots and the `artifacts/` folders that no script uses. Nothing in the main line or the tests depends on
them. They remain in the git history; the last tree that contains them is the tag
[`legacy-20261213`](https://github.com/arbreCui/dragon-spot-pod/tree/legacy-20261213).
