# Cleanup candidates (2026-11-28) — LIST ONLY, nothing deleted

Branch `spot/cleanup-20261124`. Prepared for J's decision. No file has been deleted or moved; deletion and push both wait for J's confirmation. Code (.py/.f90/.f/.c/.cpp/.sh/.c2m/.x2m/Makefile) is never on this list. All paths are under the git-ignored `validation/artifacts/` unless stated.

Each entry: size, why it is safe, and references found (INPUTS_AND_RESULTS.md links and tracked files, exact path match). Name-prefix matches against cited siblings (e.g. `ce_interface` vs `ce_interface_run1`) were checked by hand and are not real references.

## D4-A wall-P1 series: mode-3 closure (diverged) — 2.11 GB

Mode-3 coupled maps diverged and were stopped; only the progress summary is cited (kept).

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/d4a-wall-p1-20261121/cons3_map21` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons3_map22` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons3_map23` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons3_map24` | 265.1 | none |

## D4-A wall-P1 series: Aitken acceleration experiments — 8.26 GB

Acceleration experiment states; the outcome is recorded as numbers in INPUTS_AND_RESULTS; the final result comes from act_tight_map22.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc31` | 300.9 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc38` | 300.9 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc38r` | 300.9 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc38` | 300.9 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc38r` | 300.9 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map32` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map33` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map34` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map35` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map36` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map37` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map38` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map39` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map40` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map41` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_map42` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_acc_maps_progress.json` | 0.0 | none |

## D4-A wall-P1 series: action maps at the loose axial tolerance (superseded by act_tight_map21-22) — 4.32 GB

Same operator, under-converged axial solve (2 outers per map); superseded by act_tight_map21-22.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/d4a-wall-p1-20261121/act_map21` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/act_map22` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/act_map23` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/act_map24` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/act_map25` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/act_map26` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/act_map27` | 632.3 | none |

## D4-A wall-P1 series: method-1 maps 21-30 (keep 27 and 31 as cited endpoints) — 5.56 GB

Intermediate maps of the superseded method-1 closure; cons_map27 and cons_map31 kept as cited endpoints.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/d4a-wall-p1-20261121/cons_map21` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map22` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map23` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map24` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map25` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map26` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map28` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map29` | 632.3 | none |
| `validation/artifacts/d4a-wall-p1-20261121/cons_map30` | 632.3 | none |

## D4-A mesh probes: failed / superseded / debug — 0.24 GB

Failed first attempts (missing QFISS, 12-cell wall scope), debug build output, the unstable mode-2 runs, runtime rebuild checks.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz24_r2` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz24_r2.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_dbg` | 15.1 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_dbg.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_on` | 14.8 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_on.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_unset` | 60.2 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2_unset.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2b_on` | 14.8 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c2b_on.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_c2_on` | 18.5 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_c2_on.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c3_unset` | 60.2 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_c3_unset.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_src` | 57.2 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/nz12_src.json` | 0.0 | none |
| `validation/artifacts/d4a-map20-axial-mesh-20261127/runtime_src` | 8.8 | none |

## D4-A closure runtimes superseded (keep runtime_rankscope, runtime_action) — 0.03 GB

Superseded builds of the same kernel file; sources are in git and can be rebuilt.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve` | 8.8 | none |
| `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve2` | 8.8 | none |
| `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve2b` | 8.8 | none |
| `validation/artifacts/d4a-radial-closure-20261128/runtime_conserve3` | 8.8 | none |

## A1-B2-A3 white-trace: capped/failed attempts — 0.03 GB

Runs stopped by the 30 min cap or a wrong path; superseded by warm60_TC/PN.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_TC` | 0.9 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_TC.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_PN` | 0.9 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/whitetrace_PN.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm_TC` | 11.9 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm_TC.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm2_TC` | 11.9 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm2_TC.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/warm2_TC.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/old_runtime_baseline` | 0.0 | none |
| `validation/artifacts/a1b2a3-native-whitetrace-20261126/old_runtime_baseline.json` | 0.0 | none |

## A1-B2-A3 residual: failed setups / empty dirs — 0.10 GB

Failed setups before the library/basis fixes; the cited result is factory_nz24_run4 and ce_kinf_*_run2.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24` | 0.8 | none |
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run2` | 1.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run2.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run3` | 102.9 | none |
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run3.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/factory_nz24_run3.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_A` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_B` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_A.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-residual-20261126/ce_kinf_B.driver.log` | 0.0 | none |

## A1-B2-A3 interface: smoke runs — 0.00 GB

Smoke tests of the CE tally layout; the cited run is ce_interface_run1.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/a1b2a3-interface-20261126/ce_interface` | 0.7 | none |
| `validation/artifacts/a1b2a3-interface-20261126/ce_interface_smoke2` | 0.8 | none |
| `validation/artifacts/a1b2a3-interface-20261126/ce_interface_smoke2.json` | 0.1 | none |

## A1-B2-A3 wall reconstruction: failed/diagnostic runs and superseded runtimes — 0.22 GB

Aborted reconstruction attempts, smoke/bit checks, older runtime copies; final results are recon_seg1-4, recon_zones_*, and runtime_wallrecon6.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/a1b2a3-wallrecon-20261126/recon_TC` | 11.9 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/recon_TC.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/recon_TC.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/recon2_TC` | 11.9 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/recon2_TC.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/recon2_TC.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/diag_recon_PN_180s` | 11.9 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/diag_recon_PN_180s.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/diag_recon_PN_180s.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default` | 24.3 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default_cont` | 35.5 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/segtest2_default_cont.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/segtest_default` | 13.3 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/segtest_default.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt5` | 24.3 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt5.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt5.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt6` | 24.3 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt6.driver.log` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/bitcheck_rt6.json` | 0.0 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon` | 13.5 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon2` | 13.5 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon3` | 13.5 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon4` | 13.5 | none |
| `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon5` | 13.7 | none |

## Wall-gradient model: capped AAA attempts without checkpoint — 0.23 GB

Hit the wall cap before any checkpoint; superseded by aaa_*_r3_seg1-5.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/wall-gradient-model-20261127/aaa_mc_seg1` | 54.9 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_mc_seg1.driver.log` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_mc_seg1.json` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_det_seg1` | 54.7 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_det_seg1.driver.log` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_det_seg1.json` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_mc_r2_seg1` | 55.2 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_mc_r2_seg1.driver.log` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_mc_r2_seg1.json` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_det_r2_seg1` | 54.9 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_det_r2_seg1.driver.log` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_det_r2_seg1.json` | 0.0 | none |
| `validation/artifacts/wall-gradient-model-20261127/aaa_compat_default` | 11.9 | none |

## BBB calibration: smoke — 0.02 GB

Smoke test of the strip tool on the BBB library.

| Path | MB | References |
|---|---:|---|
| `validation/artifacts/bbb-wall-calibration-20261127/smoke_seed1` | 25.0 | none |

**Total of the candidate list: 21.1 GB** (of 75 GB in `validation/artifacts/`).

## Optional trimming inside kept map directories (not on the list above)

Kept D4-A maps (`cons_map27`, `cons_map31`, `act_tight_map21`, `act_tight_map22`, and the earlier production maps) still hold the staging copies `candidate_*.xsm` and `projected_proposal.xsm` that the original driver removes after a map closes (`remove_returned_copies` in `d4a_wall_picard_step.py`). For the four maps named above this is about 1.8 GB. The CLOSED state (`closed_axial.xsm`, `closed_snapshots.xsm`) and logs would stay.

## Outside the repository (build outputs, all rebuildable from git)

| Path | Size |
|---|---:|
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-facediag-build-20261126` | 135 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon-build-20261126` | 135 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon2-build-20261126` | 135 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon3-build-20261126` | 135 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-whiterefl-build-20261126` | 135 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-whitetrace-build-20261126` | 135 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon4-build-20261127` | 136 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon5-build-20261127` | 136 MB |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon6-build-20261127` | 136 MB |

The runtimes actually used are also copied inside the artifact directories (`runtime_wallrecon6`, `runtime_rankscope`, `runtime_action`, ...).

## Keep (cited as final results or needed for reruns)

- `d4a-multigroup-20261124/tracks` (3.3 GB): the 370-group track cache needed to regenerate the projected conservative radial operator (`d4a_projected_action.py`). Keep unless the operator file is accepted as the only input.
- `d4a-wall-p1-20261121/map21_mesh_probe_radial`: radial input of all frozen-radial mesh probes (default in `d4a_map20_axial_mesh_probe.py`).
- `d4a-wall-p1-20261121/act_tight_map21-22`, `cons_map27`, `cons_map31`, `cons3_maps_progress.json`, `cons_maps_progress.json`.
- Everything else linked from INPUTS_AND_RESULTS.md (e.g. `warm60_TC/PN`, `recon_seg1-4`, `recon_zones_*`, `factory_nz24_run4`, `refl_TC`, `ce_kinf_*_run2`, `ce_interface_run1`, `bbb_seed1-7`, `aaa_*_r3_seg1-5`, the `nz*_scope`, `nz*_rank_*`, `*_cons_on`, `*_c3_on`, `*_act_on` probes).

## Experimental kernel switches that are not recommended (code kept, only noted)

- D4-A kernel `validation/d4_reference/d4a_wall_meshscope/SPOT1P64.f90`: `SPOT_D4A_RADIAL_CONSERVE=1` (b1-shape closure; superseded), `=2` (lagged flux-weighted shift; unstable), `=3` (per-zone shift from a file; over-corrects and diverges coupled). Recommended: `SPOT_D4A_RADIAL_ACTION` (see `validation/d4_reference/CONSERVATIVE_RADIAL_ACTION.md`).
- A1-B2-A3 runtime `runtime/a1b2a3/overlay/SPOT1P64.f90`: `SPOT_FACE_DIAG=1` and `SPOT_AXMAT_WHITE_ENDS=REFL` are diagnostics; `SPOT_AAA_WALL_TRACE=reconstructed` and `SPOT_AAA_WALL_ZONES` carry the wall-reconstruction results; `SPOT_AXIAL_CHECKPOINT=1` (`overlay/FLU2DR64_CKPT.f`) is only for segmented continuation.
