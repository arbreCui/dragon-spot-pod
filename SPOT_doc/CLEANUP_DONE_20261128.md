# Cleanup done (2026-11-28)

Approved by J in the project thread (2026-11-28 09:50 UTC): permanent deletion of the five result groups listed in `SPOT_doc/CLEANUP_CANDIDATES_20261128.md`, non-code files only, keeping the generated `.c2m/.x2m` input decks.

- Files deleted: 1204 (rm, not recoverable).
- Space freed: 20.54 GiB by file size (disk free went from 252.4 GB to 273.9 GB on the data volume).
- Code-extension files kept in place: 132 generated DRAGON decks (`axial.x2m`, `radial.x2m`, `SpotStepR64.c2m`, `segment.x2m`, `probe.x2m`, `initial.x2m`, `case_setup.x2m`, `solve.x2m`, `post.x2m`), 155 KB.
- Nothing tracked by git and nothing cited by `INPUTS_AND_RESULTS.md` was inside (re-checked before deleting). Kept as listed: `cons_map27`, `cons_map31`, `act_tight_map21-22`, `cons3_maps_progress.json`, the optional `candidate_*.xsm` staging files, and the outside-repo build folders.

## Entries (size before deletion)

| Group | Path | MB | Deleted files |
|---|---|---:|---:|
| A1-B2-A3 interface | `validation/artifacts/a1b2a3-interface-20261126/ce_interface` | 0.7 | 8 |
| A1-B2-A3 interface | `validation/artifacts/a1b2a3-interface-20261126/ce_interface_smoke2` | 0.8 | 8 |
| A1-B2-A3 interface | `validation/artifacts/a1b2a3-interface-20261126/ce_interface_smoke2.json` | 0.1 | 1 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_A` | 0.0 | 2 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_A.driver.log` | 0.0 | 1 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_B` | 0.0 | 2 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_B.driver.log` | 0.0 | 1 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24` | 0.8 | 3 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24.json` | 0.0 | 1 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run2` | 1.0 | 4 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run2.json` | 0.0 | 1 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run3` | 102.9 | 10 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run3.driver.log` | 0.0 | 1 |
| A1-B2-A3 residual | `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run3.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt5` | 24.3 | 6 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt5.driver.log` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt5.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt6` | 24.3 | 6 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt6.driver.log` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt6.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/diag_recon_PN_180s` | 11.9 | 13 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/diag_recon_PN_180s.driver.log` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/diag_recon_PN_180s.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/recon2_TC` | 11.9 | 13 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/recon2_TC.driver.log` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/recon2_TC.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/recon_TC` | 11.9 | 13 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/recon_TC.driver.log` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/recon_TC.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon` | 13.5 | 7 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon2` | 13.5 | 7 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon3` | 13.5 | 7 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon4` | 13.5 | 7 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon5` | 13.7 | 7 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default` | 24.3 | 6 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default_cont` | 35.5 | 8 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default_cont.json` | 0.0 | 1 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/segtest_default` | 13.3 | 6 |
| A1-B2-A3 wall reconstruction | `validation/artifacts/a1b2a3-wallrecon-20261126/segtest_default.json` | 0.0 | 1 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/old_runtime_baseline` | 0.0 | 9 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/old_runtime_baseline.json` | 0.0 | 1 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm2_TC` | 11.9 | 13 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm2_TC.driver.log` | 0.0 | 1 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm2_TC.json` | 0.0 | 1 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm_TC` | 11.9 | 13 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm_TC.json` | 0.0 | 1 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_PN` | 0.9 | 12 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_PN.json` | 0.0 | 1 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_TC` | 0.9 | 12 |
| A1-B2-A3 white-trace | `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_TC.json` | 0.0 | 1 |
| BBB calibration | `validation/artifacts/bbb-wall-calibration-20261127/smoke_seed1` | 25.0 | 11 |
| D4-A closure runtimes superseded (keep runtime_rankscope, runtime_action) | `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve` | 8.8 | 2 |
| D4-A closure runtimes superseded (keep runtime_rankscope, runtime_action) | `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve2` | 8.8 | 2 |
| D4-A closure runtimes superseded (keep runtime_rankscope, runtime_action) | `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve2b` | 8.8 | 2 |
| D4-A closure runtimes superseded (keep runtime_rankscope, runtime_action) | `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve3` | 8.8 | 2 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12` | 0.0 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_on` | 14.8 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_on.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_unset` | 60.2 | 7 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_unset.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2b_on` | 14.8 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2b_on.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c3_unset` | 60.2 | 7 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c3_unset.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_dbg` | 15.1 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_dbg.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_src` | 57.2 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_src.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz24_r2` | 0.0 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz24_r2.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_c2_on` | 18.5 | 5 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_c2_on.json` | 0.0 | 1 |
| D4-A mesh probes | `validation/artifacts/d4a-map20-axial-mesh-20261127/runtime_src` | 8.8 | 2 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc31` | 300.9 | 11 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc38` | 300.9 | 11 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc38r` | 300.9 | 11 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map32` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map33` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map34` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map35` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map36` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map37` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map38` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map39` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map40` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map41` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map42` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_acc_maps_progress.json` | 0.0 | 1 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map21` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map22` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map23` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map24` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map25` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map26` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/act_map27` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map21` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map22` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map23` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map24` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map25` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map26` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map28` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map29` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons_map30` | 632.3 | 26 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons3_map21` | 632.3 | 32 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons3_map22` | 632.3 | 32 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons3_map23` | 632.3 | 32 |
| D4-A wall-P1 series | `validation/artifacts/d4a-wall-p1-20261121/cons3_map24` | 265.1 | 27 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_compat_default` | 11.9 | 6 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_det_r2_seg1` | 54.9 | 6 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_det_r2_seg1.driver.log` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_det_r2_seg1.json` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_det_seg1` | 54.7 | 6 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_det_seg1.driver.log` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_det_seg1.json` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_mc_r2_seg1` | 55.2 | 6 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_mc_r2_seg1.driver.log` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_mc_r2_seg1.json` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_mc_seg1` | 54.9 | 6 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_mc_seg1.driver.log` | 0.0 | 1 |
| Wall-gradient model | `validation/artifacts/wall-gradient-model-20261127/aaa_mc_seg1.json` | 0.0 | 1 |

The full list of deleted file paths is in the session log; the per-entry table above is the record kept in git.

## Outside-repo folders (2026-11-28, second deletion)

Approved by J in the project thread (2026-11-28 12:18 UTC): permanent deletion of the deletable group in `SPOT_doc/CODEX_FOLDERS_CANDIDATES_20261128.md`. The code-uniqueness check was re-run right before deleting: every code file in these folders is in the repository (0 unique); both git histories had every commit present. Freed 4.48 GiB (rm, not recoverable).

| Path | KB |
|---|---:|
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-facediag-build-20261126` | 138240 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon-build-20261126` | 138252 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon2-build-20261126` | 138260 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon3-build-20261126` | 138264 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon4-build-20261127` | 138272 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon5-build-20261127` | 138804 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon6-build-20261127` | 138808 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-whiterefl-build-20261126` | 138172 |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-whitetrace-build-20261126` | 138180 |
| `${HOME}/Projects/_recovery/build/spot` | 140164 |
| `${HOME}/Projects/_recovery/build/spot-iterative` | 177744 |
| `${HOME}/Projects/_recovery/restored/spot-git-recovery` | 2879380 |
| `${HOME}/Projects/_recovery/backups/SPOTSupplement-20261026` | 250868 |
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-source-controls` | 56 |

Note: the archived Oct-20 preflight script `validation/artifacts/a1b2a3-local-preflight-20261020/runtime/derive_runtime.py` hard-codes `_recovery/build/spot-iterative/sources/make_route_contract.f90`; the identical file is tracked as `validation/iterative/make_route_contract.f90`.

Kept: the not-deletable backups (SPOT-GitHub, SPOT-supplement, SPOT-priority, SPOTResetBackup-20261016, SPOTSupplement-20261022), `_tools/spot`, `~/.codex`, the iCloud copies, and `~/spot-backups`.

## SPOT-GitHub snapshot (2026-11-28, third deletion)

Approved by J in the project thread (2026-11-28 13:32 UTC). Deleted `${HOME}/Projects/_recovery/backups/GitHub/SPOT-GitHub` (48.71 GiB, rm, not recoverable locally). Before deleting: the local 411 chunks and the whole archive (SHA-256 `2970052a…7386fa`) were verified; its 298 useful unique code files were committed under `archive/spot-github-snapshot/` (19 obsolete ones are in `~/spot-snapshot-extract-20261128`); and the private GitHub release `arbreCui/dragon-reset-backup-20261014` / `spot-snapshot-20261016` was verified (all 438 delivery files match by size and server SHA-256). The GitHub release is now the verified full copy; the iCloud copy `SPOTResetBackup-20261016` remains (not hash-verified). See `SPOT_doc/SPOT_GITHUB_SNAPSHOT_REVIEW_20261128.md`. Free space on the data volume: 279.2 GB to 330.3 GB.

## Small reinstall backups and the snapshot extract (2026-11-28, fourth deletion)

Approved by J in the project thread (2026-11-28 14:35 UTC), noting that SPOTSupplement-20261022 is left only in iCloud and that its upload receipt existed only on this machine. Deleted 2.82 GiB (rm, not recoverable). Free space on the data volume went from 326.8 GB to 329.8 GB.

Checks done before deleting:

- The 9 unique backup and restore scripts were committed under `archive/spot-backup-tools/` (7e11eb35).
- 0 unique code files were left, including the unbundled git pack, the lost-found objects and the bundles.
- SPOT-supplement and SPOT-priority are fully covered by the GitHub release `spot-snapshot-20261016` (SHA-256 on the server).
- SPOTResetBackup-20261016: 9 files are on GitHub; its `BACKUP_MANIFEST.json` and `README.txt` (v1) are identical to the iCloud copies.
- SPOTSupplement-20261022: 17 of its 18 files are identical in iCloud. `DELIVERY_UPLOAD_STATUS.json` (6 KB) existed only here.
- The 19 obsolete code files of the extract folder are in the verified release archive (path and SHA-256 in `CONTENT_MANIFEST.jsonl`).

| Path | KB |
|---|---:|
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-supplement` | 2585200 |
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-priority` | 172660 |
| `${HOME}/Projects/_recovery/backups/SPOTResetBackup-20261016` | 148708 |
| `${HOME}/Projects/_recovery/backups/SPOTSupplement-20261022` | 47380 |
| `${HOME}/spot-snapshot-extract-20261128` | 4028 |

Kept: `_tools/` (including `_tools/spot`), the iCloud copies, `~/spot-backups`, and the DRAGON/OpenMC backups.
