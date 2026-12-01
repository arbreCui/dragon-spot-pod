# D4-A consolidation plan (2026-12-01)

Preparation only. Nothing here has been applied: no default changed, nothing deleted, nothing pushed.
Context: the D4-A work of 28 Nov – 2 Dec (see `INPUTS_AND_RESULTS.md`, sections dated 11 月 28 日 – 12 月 2 日).
Proposed main line: **SPOT rank 3 with the basis {b₁, first-order odd shape, constant}, plain Galerkin, the
conservative projected radial action and the group-coupled wall factor matched to that basis.**
At 96 frozen-radial layers it gives k = 1.3030429 (−2.5 pcm vs CE, +26 pcm vs the converged 3-D reference
1.302596 ± 0.000120), conserves neutrons (balance k = k), and agrees with the full-rank reference within 8 pcm.

## 1. Inventory: switches, options and files

### 1a. Runtime environment switches (SPOT Fortran; all unset by default, unset = bitwise production)

| Switch | Where | Purpose | Main line? |
|---|---|---|---|
| `SPOT_D4A_WALL_P1=wall_p1.dat` | kernel `SPOT1P64.f90` (src and meshscope copy) | white-wall P1 term (production since map 20) | **yes** (unchanged) |
| `SPOT_D4A_RADIAL_ACTION=file` | meshscope `SPOT1P64.f90` | conservative projected radial action; now rank 2 **or 3** | **yes** (rank-3 file) |
| `SPOT_D4A_WALL_FACTOR=file` | meshscope `SPOT1P64.f90` | per (|μ|, zone, group) wall factor | **yes** (rank-3 coupled file) |
| `SPOT_POD_BASIS_FILE=file` | meshscope copy of `SPOASM.f` (SPOD path without FIXB) | replace the POD trial space per group | **yes** (rank-3 basis file) |
| `SPOT_D4A_WALL_SCALE=x` | meshscope `SPOT1P64.f90` | uniform wall factor | diagnostic only |
| `SPOT_D4A_RADIAL_CONSERVE=1/2/3`, `SPOT_D4A_RADIAL_LAMBDA` | meshscope `SPOT1P64.f90` | earlier conservation experiments (shift / λ) | diagnostic only, superseded by the action |

Unset checks done: runtime `runtime_rank3` with no switch reproduces the production 12-layer probe bit for bit
(k = 1.300556082472835); with only the rank-2 action it reproduces the old runtime bit for bit (1.298505101078118).

### 1b. Main-line inputs (artifacts, `validation/artifacts/d4a-wall-gradient-20261128/` unless noted)

| File | Made by | Note |
|---|---|---|
| `basis_rank3_b1_odd_const.txt` (+ `.npy`) | inline construction (see INPUTS 12 月 1 日) from SPOT-X-BASIS b₁, `odd_shapes_zone2.npy`, constant; W-orthonormal (area weights) | needs a small script to regenerate (to write: `d4a_rank3_basis.py`) |
| `odd_shapes_zone2.npy` | `d4a_pod_basis_diagnostic.py` (calls `d4a_wall_coupled.true_coupled`, zone 2) | one shape per group, shared by the 3 zones |
| `projected_action_rank3_b1_odd_const.txt` | `d4a_projected_action.py --basis …npy` | rank-2 regeneration is byte-identical |
| `wall_factor_chain_rank3_b1_odd_const_coupled.txt` (+ `wall_factor_chain_basis_rank3_b1_odd_const_coupled.npy`) | `d4a_wall_chain_factor_coupled.py --basis … --tag _rank3_b1_odd_const` | flux-weighted 1.587 |
| `runtime_rank3/Dragon` (+ `build.json`) | `d4a_wall_p1_build.py --kernel d4a_wall_meshscope/SPOT1P64.f90 --spoasm d4a_wall_meshscope/SPOASM.f` | 8.8 MB |
| `wall_p1.dat` (`d4a-wall-p1-20261121/`) | earlier | unchanged |

### 1c. Code (validation/d4_reference), classification

Main line (needed to rebuild the inputs or the runtime):
- `d4a_wall_meshscope/SPOT1P64.f90`, `d4a_wall_meshscope/SPOASM.f`, `d4a_wall_p1_build.py` (`--kernel`, `--spoasm`)
- `d4a_projected_action.py` (`--basis`)
- `d4a_wall_coupled.py`, `d4a_wall_chain_factor_coupled.py` (`--basis`, `--test-basis`, `--tag`), `d4a_wall_gradient_tracks_p1.cpp`, `d4a_wall_gradient_model.py` (`write_factor`, constants), `d4a_wall_chain_factor_p1.py` (`DT`)
- `d4a_map20_axial_mesh_probe.py` (frozen-radial probe; `--basis spod3` + the three env files), `d4a_probe_balance.py`

Reference / validation tools (keep; not needed to run SPOT):
- directional reference: `d4a_multigroup_mesh.py` (`--basis-npy`, `--test-basis-npy`, `--fission-bin`), `d4a_group1_directional_axial.py` (`TEST_BASES` hook, empty = unchanged), `d4a_multigroup_balance_pass.py`, `d4a_rank_split.py`, `d4a_pod_basis_diagnostic.py`
- fixed-source tests: `d4a_wall_fewgroup_het.py` (`--coupled-factors`, `--tag`), `d4a_wall_fewgroup_zones.py`, `d4a_wall_onegroup_het.py`, `d4a_wall_gradient_homogeneous.py`
- frozen source: `d4a_frozen_source_compare.py` (`--wall-factor`, `--lean`, `--basis-npy`, `--source`, `--source-key`, `--groupwise`, `--no-p1-ends`), `d4a_end_groupwise.py`
- 3-D reference: `d4a_3d_more_updates.py` (`--start`, `--save-sources`), `d4a_3d_finegrid_updates.py`, `d4a_3d_finegrid_summary.py`, `d4a_3d_bracket_summary.py`, `d4a_3d_source_shape.py`

Diagnostic only / superseded (keep in history, candidates for an `archive/` move later):
- `d4a_wall_chain_factor.py` (per-group matching), `d4a_wall_chain_match.py`, `d4a_wall_gradient_tracks.cpp` (non-P1 kernel), `d4a_leak_aitken.py`, `d4a_radial_net.py`, the `SPOT_D4A_RADIAL_CONSERVE` modes
- Petrov–Galerkin option (`--test-basis*`, `testbasis_const_b1.npy`): works (+4 pcm) but has 69 unmatched wall-factor groups and 148k negative angular values; not for the main line.

### 1d. Superseded wall-factor files (diagnostic only)
`wall_factor.npy/.txt` (raw 2-D model), `wall_factor_calibrated`, `wall_factor_homcal`, `wall_factor_model`,
`wall_factor_chain` / `_rank2` (per-group), `_noleak`, `_p1`, `wall_factor_chain_coupled.npy` (full rank;
used by the full-rank reference only), `wall_factor_chain_rank2_coupled` (rank 2 coupled),
`wall_factor_chain_basis_rank3_odd_coupled.npy`, `wall_factor_chain_basis_pg_const_b1_coupled.npy`.

## 2. Making rank 3 + coupled factor the D4-A default

What would change:
1. **Probe / production deck for D4-A:** `ASM: … SPOD 2 FIXB` with `basis_reference.xsm` → `ASM: … SPOD 3` (no FIXB)
   with `SPOT_POD_BASIS_FILE`, `SPOT_D4A_RADIAL_ACTION` (rank-3 file) and `SPOT_D4A_WALL_FACTOR` (rank-3 file).
   In `d4a_map20_axial_mesh_probe.py` that is a new `--basis rank3` preset that sets the three env paths;
   the existing `fixb2` default stays selectable.
2. **Runtime:** D4-A uses `runtime_rank3` (or a rebuilt production runtime that includes the two meshscope files).
3. **Documentation:** CONSERVATIVE_RADIAL_ACTION.md and INPUTS_AND_RESULTS.md main-line table.

Keeping A1–B2–A3 and AAA unchanged:
- All new behaviour is env-gated; with the env unset the code paths are bitwise unchanged (checked on D4-A).
- The meshscope `SPOT1P64.f90` / `SPOASM.f` copies are compiled only into the D4-A runtimes; the A1–B2–A3 and
  AAA runtimes are built by `runtime/a1b2a3/build.py` from their own sources and are not touched.
- If the two files are ever merged into `src/`: keep every D4-A option behind its env switch and its scope
  checks (132 regions, 3 zones, SN8, ≤ 370 groups), and re-run the bitwise regression probes before use:
  D4-A 12-layer probe (1.300556082472835), A1–B2–A3 and AAA reference probes (the archived runtime-comparison
  checks in `runtime/a1b2a3/compare_runtime.py`).
- Do not set the D4-A env variables in shared shells or launch scripts used by the AAA/A1–B2–A3 runs.

## 3. Coupled 12-layer chain at rank 3 (not started)

With the conservative action and a fixed basis the axial eigenproblem does not depend on the radial
snapshots (rank 2: coupled map 22 = frozen 12-layer probe to 1e-7), so the coupled result should equal the
frozen 12-layer probe (1.3024048). The chain (`d4a_wall_picard_step.py`, `d4a_conserve_maps.py`) is bound to
rank 2 in several places; adapting it needs:
1. Radial deck: `ASM SPOD 2 FIXB` → `SPOD 3` + `SPOT_POD_BASIS_FILE`; the cached radial solver
   (`radial_cached_groups/Dragon`) must be relinked with the patched SPOASM, and its signed-sweep parity
   qualification (`signed_subset_1_vs_N.json`) and build/hash bindings re-done.
2. Axial deck and `d4a_conserve_maps.py`: rank-3 action and wall-factor files (currently the rank-2 action
   path is hard-coded) and the `runtime_rank3` binary.
3. Native hosts `prepare_r64_next_projected`, `close_r64_returned`, `check_convergence_gate`,
   `admit_candidate_radial`: check for rank-2 assumptions in the B2I/B2J projections and the route contract;
   rebuild if needed.
4. Start state: the CLOSED/20 parent is rank 2; the first map must re-project it onto the rank-3 basis
   (B2J from the full 132-region field) or start from a cold axial solve.
5. Hash manifests (`result.sha256`, `runtime.sha256`) for the new runtime and inputs.
Estimate about 1–2 days, risk mainly in the native hosts and the cached radial binary qualification.

## 4. Archive / delete candidates (no deletion now; needs J's typed approval)

Regenerable large artifacts (sizes as of 2 Dec):

| Path (validation/artifacts/…) | Size | Keep | Candidate |
|---|---:|---|---|
| `d4a-reference-diagnosis-20261124/mesh/*.npz` (21 states) | 5.0 GB | final states: full-rank 96 coupled (seg3), rank-3 96/192, rank-2 coupled, rank-2 per-group | older segment states (seg1–6, bin96, PG, rank3odd) |
| `d4a-wall-gradient-20261128/fewgroup_het_n370` | 4.6 GB | result_*.json, matched_factors*.json | `action_g*.npy` cache (3.1 GB), chain_*_segment/moments npz |
| `d4a-independent-3d-20261121/finegrid-20261201` | 3.0 GB | log.json, summary.json, state.npz, averaged source | `sources/gen*.npz` (per-generation fine+base) |
| `d4a-wall-gradient-20261128/frozen_source` | 1.9 GB | result_*.json, converged moments for 96/192 | intermediate moments npz, `mc_work` |
| `d4a-map20-axial-mesh-20261127` | 1.5 GB | `*.json`, probe.log/probe.x2m | per-probe `*.xsm` directories |
| `d4a-independent-3d-20261121/more-updates-cont-20261201`, `bracket-chainshape-20261201` | 0.9 / 0.76 GB | logs, state.npz | `sources/gen*.npz` (after the averaged sources are kept) |
| `d4a-wall-gradient-20261128/fewgroup_het_n70`, `_n33`, `fewgroup_het`, `onegroup_het`, `fewgroup_zones` | 0.8 / 0.13 / 0.17 / 0.16 / 0.05 GB | results json | moments npz, physics dirs |
| `d4a-wall-gradient-20261128/runtime_wallfactor` | 8.8 MB | — | superseded by `runtime_rank3` (bitwise equal when the rank-3 switches are unset) |

Outside the repository: the scratchpad (`${TMPDIR}/${SPOT_SCRATCH}`, 7.4 GB) holds test outputs
(`fg_test2`–`fg_test6`, 6 GB) that are deletable, and **the 3-D physics pack `d4a3d/`** (`physics.bin`,
`physics.npz`, `adjoint.bin`, `histories_action`) that several scripts read via a hard-coded scratch path.
That pack must be copied into the repository artifacts (e.g. `d4a-independent-3d-20261121/pack/`) and the
scripts pointed to it (env or constant) **before** any scratch cleanup; a reboot would otherwise lose it.
**Done 2026-12-02:** copied (not moved) to `validation/artifacts/d4a-independent-3d-20261121/pack-20261129/`
(24 files, SHA-256 verified, list in `SHA256SUMS.txt`); `d4a_3d_pack.py` resolves `$SPOT_D4A3D_PACK` → durable copy →
scratch fallback, used by `d4a_frozen_source_compare.py`, `d4a_wall_fewgroup_het.py`, `d4a_wall_onegroup_het.py`; a frozen-source
MC smoke run read the kernel and physics from the durable copy. The scratch original is untouched.

## 5. What would go to spot-main (public, `arbreCui/dragon-spot-pod`)

Commits since the last push (spot-main ≙ `2ea5555b` on this branch): 61 commits, code + docs only
(artifacts are git-ignored). Path cleaning with the existing rules (`git filter-repo --replace-text`,
`--replace-message`, `--mailmap`) on the range after `2ea5555b`, then verify `git log -p` of the range has no
`${HOME}/` or `${TMPDIR}/` strings. New items for the rules:
- `${TMPDIR}/${SPOT_SCRATCH}` → `${SPOT_SCRATCH}` (appears in
  `d4a_frozen_source_compare.py`, `d4a_wall_fewgroup_het.py` and commit messages), better fixed in the code
  first by moving the d4a3d pack (§4);
- a few `${TMPDIR}/<name>.XXXXXX` mktemp patterns in older messages → `${TMPDIR}/…`;
- `${HOME}/Projects` → `${SPOT_ROOT}` parent (already covered by `${SPOT_ROOT}` and
  `${HOME}` rules), `${HOME}/spot-snapshot-extract-20261128` → covered by the `${HOME}` rule.
- Authors: 60 commits `arbreCui@users.noreply.github.com`, 1 `arbreCui@users.noreply.github.com` → the existing mailmap
  (`arbreCui@users.noreply.github.com`).
Exclude from the public push (or review first): `SPOT_doc/STORAGE_*`, `CLEANUP_*`, `CODEX_FOLDERS_*` (they
list local folders and backup locations), as decided for the earlier push.

## Proposed order (after J's decision)
1. Copy the d4a3d pack into artifacts and repoint scripts (no behaviour change).
2. Add `d4a_rank3_basis.py` (regenerates the basis file) and the probe preset `--basis rank3`.
3. Decide on the coupled-chain adaptation (§3) or accept the frozen-radial equivalence.
4. Optional cleanup per §4 with J's typed approval; then the spot-main update per §5 with J's approval.
