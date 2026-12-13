# SPOT main line (detailed guide)

Updated 10 December 2026. The root [MAIN_LINE.md](../MAIN_LINE.md) is the short overview; this document is the detailed guide for
reproducing and continuing the work: what the main line is, where the results are, and in which order to rerun things.
All paths are relative to the repository root.
It merges `validation/d4_reference/D4A_MAIN_LINE.md` (the D4-A rank-3 main line) with the run steps of the IRENA single-assembly
real-axial validation (previously only in `validation/artifacts/irena-axial-20261202/PROGRESS.md` and in the script header comments).
The detailed derivations and the full history of results remain in `INPUTS_AND_RESULTS.md` and are not repeated here.

## 1. The main line in one sentence

**SPOT rank 3**: in each energy group the radial shape uses three fixed modes {b₁ (first mode of the CLOSED/20 SPOT basis), the radial
shape of the first-order odd (axial-current) flux of the group-coupled white-wall problem, a constant};
plain Galerkin, together with the conservative radial action projected onto the same basis (`SPOT_D4A_RADIAL_ACTION`) and the
group-coupled, chain-matched wall P1 factor (`SPOT_D4A_WALL_FACTOR`).
The same basis file (generated for D4-A) is used unchanged for the IRENA single assembly and for the axial cross sections of the IRENA-30 full core.

## 2. Summary of results

| Case | Reference | SPOT rank 3 | Deviation | Notes |
|---|---|---:|---:|---|
| D4-A, 96 layers, frozen radial | CE; converged 3D 1.302596 ± 0.000120 | 1.3030429 | −2.5 pcm vs CE, +26 pcm vs 3D | Full-rank directional reference 1.3029120 (−10.2 pcm); old default rank 2 −99.5 pcm |
| D4-A, 12-layer coupled Picard | CE | 1.3024045 | −40.1 pcm | Dominated by the 12-layer mesh error |
| IRENA inner-zone assembly, core section 155 cm (LF/FI/IFP/FS/plenum, vacuum ends) | CE ce_prod 1.06164 ± 8 pcm (seed 2: 1.06162 ± 7) | 1.061625 (dz 2.5) | −1 pcm (dz 1.25: +25 pcm) | Full rank +7 pcm; all deterministic solutions give FI share −0.31 pp and FS +0.28 pp (also at full rank, so not POD truncation) |
| IRENA inner-zone assembly, truncated full length 217.5 cm (plus LS/US/PNS structures, 8 zones) | CE ce_trunc 1.06280 ± 7 pcm | 1.062252 (dz 2.5) | −48 pcm | Full rank −30 pcm (not fully converged); 445 cm full-length CE is +17 pcm above the truncated one; PNS has 7% negative-flux cells |
| IRENA-30 full-core two-step, all rods withdrawn (DRAGON→DONJON, SPOT axial cross sections) | CE 3D 0.88934 ± 0.00005 | 0.897883 | +1070 pcm; axial increment +413 pcm | Conventional cross sections +955 pcm, increment +297 pcm; SPOT gives a better axial shape (RMS 1.63% vs 2.08%) but does not improve k |
| Same, control rods half inserted | CE 3D 0.85960 ± 0.00004 | 0.864846 | +706 pcm; rod-worth error +365 pcm | Conventional +588 pcm, rod-worth error +367 pcm; with CE-homogenized non-fuel cross sections the rod-worth error drops to about +150 pcm |

All pcm values in this document are reactivity differences (1/k_ref − 1/k)×10⁵. Before 10 December the full-core numbers used Δk×10⁵;
the two must not be mixed, see Section 6.

J's criterion (2026-12-04): a deviation from CE below 100 pcm counts as success and is not investigated further. D4-A and the IRENA
single assembly meet it; the full core does not.

## 3. Environment

All commands are run from the repository root through `script/spot-env.sh` (which selects Python 3.12 and GNU Fortran under `_tools`):

    sh script/spot-env.sh python3 -B script/check_spot_environment.py   # environment self-check, no transport
    sh script/spot-env.sh make spot-fast                                # software regressions, short
    sh script/spot-env.sh make spot-evidence                            # read the saved D4-A evidence only

All run switches are opt-in: with no `SPOT_*` environment variable set, every runtime is bit-for-bit identical to production. Do not set
these variables in a shared shell or in the AAA / A1—B2—A3 launch scripts.

| Switch | Effect |
|---|---|
| `SPOT_POD_BASIS_FILE` | Replaces the POD trial space (`SPOD 3`, without FIXB) |
| `SPOT_D4A_RADIAL_ACTION` | Conservative projected radial action |
| `SPOT_D4A_WALL_FACTOR` | Wall factor per (zone, group) |
| `SPOT_D4A_WALL_P1` | White-wall P1 geometry term (`d4a-wall-p1-20261121/wall_p1.dat`, unchanged) |

## 4. D4-A main line

The inputs are in `validation/artifacts/d4a-wall-gradient-20261128/` (the IRENA single assembly and the full core also read the basis
from here; do not move it):

| File | Use |
|---|---|
| `basis_rank3_b1_odd_const.txt` / `.npy` | `SPOT_POD_BASIS_FILE`; the `.npy` is used by the Python reference and the IRENA input generation |
| `basis_rank3_object.xsm` | FIXB object for the same rank-3 space (coupled Picard chain `SPOD 3 FIXB`) |
| `projected_action_rank3_b1_odd_const.txt` | `SPOT_D4A_RADIAL_ACTION` |
| `wall_factor_chain_rank3_b1_odd_const_coupled.txt` | `SPOT_D4A_WALL_FACTOR` |
| `runtime_rank3/Dragon` | D4-A runtime (production sources + the then `d4a_wall_meshscope/SPOT1P64.f90` and `SPOASM.f`; that kernel was merged into `src/SPOT1P64.f90` on 2026-12-13) |

Rebuild the rank-3 inputs (about 20 minutes; `--verify` compares byte by byte with the files in the table):

    python3 validation/d4_reference/d4a_rank3_build.py --out DIR --verify

Rebuild the runtime (the kernel defaults to `src/SPOT1P64.f90`):

    python3 validation/d4_reference/d4a_wall_p1_build.py \
        --spoasm validation/d4_reference/d4a_wall_meshscope/SPOASM.f --output DIR

Frozen-radial probe (default preset `rank3`; `--basis fixb2` is the old production path):

    python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py 96             # about 40 minutes, about 2.1 GB
    python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py 12 --label _x  # about 4 minutes; k = 1.302404792906982
    python3 validation/d4_reference/d4a_probe_balance.py validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_<label>

Coupled Picard maps starting from CLOSED/20:

    python3 validation/d4_reference/d4a_conserve_maps.py \
        --runtime validation/artifacts/d4a-wall-gradient-20261128/runtime_rank3/Dragon \
        --mode action --rank3 --axial-eps 5.0E-9 --first 21 --last 26

Reference and checking tools: direction-resolved reference `d4a_multigroup_mesh.py` (`--rank rank2 --basis-npy …rank3…npy` or `--rank full`),
balance `d4a_multigroup_balance_pass.py`; frozen 3D source comparison `d4a_frozen_source_compare.py`; 3D reference
`d4a_3d_more_updates.py`, `d4a_3d_bracket_summary.py`, with the physics pack in `d4a-independent-3d-20261121/pack-20261129/`.
The principle of the conservative radial action is described in `validation/d4_reference/CONSERVATIVE_RADIAL_ACTION.md`.

## 5. IRENA single-assembly real-axial validation

### 5.1 Case

A 217-pin IRENA inner-zone fuel assembly, white radial boundary, vacuum at both ends; temperatures everywhere are fuel 750 °C,
cladding 620 °C, sodium/EM10 475 °C (same as D4-A plane 2). Materials and lattice functions are reused directly from the D4-A CE
reference (`build_d4a_ce_reference.py`). The axial layout follows IGE-407 Fig. 3 / Fig. 50:

| Layout `IRENA_LAYOUT` | Zones (z, cm) |
|---|---|
| `core` (default, 155 cm, 5 zones) | LF 0–30 fertile · FI 30–55 fissile · IFP 55–75 inner fertile plate · FS 75–110 fissile · PL 110–155 sodium plenum (EM10 wrapper only) |
| `trunc` (217.5 cm, 8 zones) | LS 0–30 · LF 30–60 · FI 60–85 · IFP 85–105 · FS 105–140 · US 140–147.5 · PL 147.5–187.5 · PNS 187.5–217.5 |
| `c3int` / `c3ext` | 245 cm columns used for the full core (IRENA-30 INT/EXT fuel); see Section 6 |

Snapshots: 1 fissile, 2 fertile, 3 plenum (trunc adds LS, US, PNS). The plenum has no fission, so its snapshot radial flux is taken from
a lattice containing a 1e-6 MOX trace (SPOASM needs a positive snapshot flux); the archived MICROLIB2 has no trace. All snapshots are
then padded with a 1e-12 trace to the same fissile composition and GROUP records (required by SPOLIB, otherwise `macro` fails).

Code is in `validation/irena_axial/`, output in `validation/artifacts/irena-axial-20261202/` (written `A/` below), and the basis is
`B=validation/artifacts/d4a-wall-gradient-20261128/basis_rank3_b1_odd_const`. Prefix every command with `sh script/spot-env.sh`.
Run long jobs in the background with `nohup` and update `A/PROGRESS.md` after each step.

### 5.2 Run steps (core layout)

| # | Step | Command | Output | Typical time |
|---|---|---|---|---|
| 0 | Runtime (rank-3 kernel for any height / number of zones) | `python3 validation/d4_reference/d4a_wall_p1_build.py --spoasm validation/d4_reference/d4a_wall_meshscope/SPOASM.f --output A/runtime_irena_nz` | `A/runtime_irena_nz/Dragon/Dragon` (`build.json` records the source hashes) | The kernel defaults to `src/SPOT1P64.f90` (merged unchanged from `SPOT1P64_irena.f90` on 2026-12-13); reproduces 1.302404792906982 bit for bit on the D4-A 12-layer probe |
| 1 | CE reference | `python3 validation/irena_axial/irena_axial_ce.py A/ce_prod --particles 200000 --inactive 200 --batches 600` | `A/ce_prod/` (k, zone shares, ν-fission per 1.25 cm layer × pin) | About 1 hour (16 threads, 3780 s) |
| 2 | DRAGON snapshots | `python3 validation/irena_axial/irena_snapshots.py prepare`, then `run fissile`, `run fertile`, `run plenum` | `A/snap_<kind>/` | About 3 hours each, single thread, can run in parallel |
| 3 | Trace padding and merge | `irena_snapshots.py pad fertile`, `pad plenum`, `combine` | `A/snapshots_padded.xsm` | Short |
| 4 | Macroscopic library | `python3 validation/irena_axial/irena_spot.py macro` | `A/macro/macro.xsm` | Short |
| 5 | Directional radial trace responses (370 groups) | `python3 validation/irena_axial/irena_tracks.py A/macro/macro.xsm A/tracks --threads 8` | `A/tracks/` | About 11 minutes (8 threads) |
| 6 | Rank-3 opt-in inputs | `irena_inputs.py action A/macro/macro.xsm A/tracks $B.npy A/action_rank3_d4abasis.txt`; `irena_inputs.py wall A/macro/macro.xsm A/tracks $B.npy A/snapshots_padded.xsm A/wall_rank3_d4abasis` | Action `.txt`; wall factor `.npy`/`.txt` | Action 10 s, wall factor 16 minutes |
| 7 | SPOT solve | `irena_spot.py run r3_d4abasis_dz2p5 --dz 2.5 --basis-txt $B.txt --action A/action_rank3_d4abasis.txt --wall A/wall_rank3_d4abasis.txt`, then `irena_spot.py fields r3_d4abasis_dz2p5` | `A/spot_r3_d4abasis_dz2p5/` (`result.json`, `fields.npz`) | About 42 minutes (dz 2.5) |
| 8 | Full-rank reference (optional) | `irena_inputs.py wall … full A/snapshots_padded.xsm A/wall_full`; `irena_eigen.py full_dz2p5 --macro A/macro/macro.xsm --tracks A/tracks --wall-factor A/wall_full.npy --dz 2.5` | `A/eigen/full_dz2p5.json/.npz` | Full-rank wall factor 22 minutes; the eigenvalue solve takes hours, saves when `--budget-min` expires, and resumes with `--start` |
| 9 | Comparison | `irena_compare.py A/ce_prod --spot r3_d4abasis_dz2p5 --eigen full_dz2p5 --out A/compare_core.json` | k deviation (pcm), zone shares, axial distribution, pin-ring shapes near interfaces | Short |

The four trace-response directories of step 5 (`A/tracks`, `A/tracks_trunc`, `A/tracks_c3int`, `A/tracks_c3ext`) were deleted on
2026-12-10. They are only inputs to steps 6 and 8; to rerun those steps, first rebuild them with the step-5 command (measured about 11,
43, 18 and 20 minutes). All outputs of step 6 are still present, so the SPOT solve is not affected.

Python rank-3 reference (same Galerkin space as SPOT): `irena_eigen.py r3_d4abasis_dz2p5 … --basis $B.npy --wall-factor A/wall_rank3_d4abasis.npy`.

### 5.3 trunc layout

Set `export IRENA_LAYOUT=trunc` before every script (outputs get a `_trunc` suffix). After step 2 add the structure snapshots
`irena_snapshots_struct.py prepare`, `run LS|US|PNS`, `combine` (giving `A/snapshots_padded_trunc.xsm`); everything else is as above.
CE: `irena_full_ce.py trunc A/ce_trunc …` (`full` is the 445 cm full length, used to check the truncation).
The complete command chains are in `A/trunc_pipeline.sh` and `A/trunc_full.sh` (they contain local absolute paths and are for local use only).

## 6. IRENA-30 full-core two-step (completed 5–8 December)

A 91-position core with the IGE-407 Fig. 50 axial layout; CE 3D reference, compared with DONJON 3D (33-group SPN3) twice: conventional
per-material cross sections, and SPOT cross sections for every 2.5 cm layer, with the same non-fuel cross sections in both.
Code is in `validation/irena_core3d/` (`irena_core3d_ce.py` → `core3d_snapshots.py` → `c3int/c3ext` SPOT columns → `core3d_xs.py`
→ `core3d_donjon.py` → `core3d_compare.py`; half-inserted rods use `core3d_half.py`, CE non-fuel cross sections use `nonfuel_ce_xs.py`).
The run log is in `validation/artifacts/irena-core3d-20261205/PROGRESS.md` and the full results are in
[validation/irena_core3d/RESULTS.md](../validation/irena_core3d/RESULTS.md). No background jobs are running.

| Relative to CE (pcm) | Conventional | SPOT |
|---|---:|---:|
| 2D, rods withdrawn (radial control, conventional cross sections only) | +657 | — |
| 3D, rods withdrawn | +955 | +1070 |
| Axial increment (3D − 2D) | +297 | +413 |
| 3D, rods half inserted | +588 | +706 |
| Half-inserted rod-worth error (CE 3890) | +367 | +365 |
| 3D rods withdrawn, CE non-fuel cross sections | +701 | +813 |
| Axial increment, CE non-fuel cross sections | +69 | +181 |
| Half-inserted rod-worth error, CE non-fuel cross sections | +152 | +149 |

- **k and shape.** SPOT cross sections improve the axial power shape (full-core RMS 1.63% vs 2.08%, INT column 2.72% vs 3.51%), but the
  3D k is about 115 pcm higher than with conventional cross sections.
- **pcm definition.** Before 10 December this section used Δk×10⁵: 2D was +958 and the increments were −197 (conventional) and −104 (SPOT).
  The 2D k is about 1.20 and the 3D k about 0.89, so switching definitions changes the sign and ordering of the increments;
  reactivity differences are used throughout. `compare.json` still stores Δk×10⁵.
- **Control-rod cross sections (8 December).** The group's compo33 CSD and DSDF cross sections differ substantially from the CE-homogenized
  ones (the CSD total cross section is 5–20% higher in most groups), which accounts for about 60% of the 3D rod-worth error;
  the remaining ~150 pcm is in 3D effects (rod tips, axial streaming) and appears with both fuel cross-section sets.
- **The lower fissile zone (FI) share is about 0.4 percentage points low.** It appears with both cross-section sets; the main cause is the
  missing axial streaming in homogenized transport, while cross-section data and SPN3 order are secondary.
  It needs an axial-only correction (such as TIBERE / Benoist directional diffusion coefficients), which has not been done yet. See
  [validation/irena_fi_deficit/RESULTS.md](../validation/irena_fi_deficit/RESULTS.md); results are in `validation/artifacts/irena-fi-deficit-20261206/`.
