# SPOT validation

Results of the current main line (D4-A rank 3, IRENA single assembly with real axial layout, IRENA-30 full-core two-step) are in the root
[MAIN_LINE.md](../MAIN_LINE.md) (short overview); run steps are in [SPOT_doc/MAIN_LINE_DETAILS.md](../SPOT_doc/MAIN_LINE_DETAILS.md).

| Directory | Contents |
|---|---|
| `d4_reference/` | D4-A main-line scripts, reference and checking tools |
| `irena_axial/` | IRENA single-assembly real-axial validation |
| `irena_core3d/` | IRENA-30 full-core two-step (DRAGON → DONJON, SPOT axial cross sections) |
| `irena_fi_deficit/` | Study of the low lower-fissile (FI) share in the full core |
| `axial_material/`, `iterative/` | Only the earlier modules that the main-line scripts still import |
| `artifacts/` | Computation results (mostly kept locally, not tracked in git) |

On 2026-12-13 everything the main line does not use was removed from the public tree: the October process records
and snapshots, the A1—B2—A3 runtime and material, the earlier D4-A iteration scripts and notes, the level-1/level-2
checks, `d4_reference/history/`, and the old READMEs, plans and logs. It all remains in the git history; the last tree
that contains it is the tag [`legacy-20261213`](https://github.com/arbreCui/dragon-spot-pod/tree/legacy-20261213).
