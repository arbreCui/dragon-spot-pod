# SPOT: Synthesis Proper Orthogonal Decomposition

SPOT is an iterative **2D/1D + POD neutron-transport method**. For each energy
group it fixes a volume-weighted radial POD basis built from offline 2D
snapshots, then couples online 2D radial fixed-source transport with a reduced
1D axial solve through axial-leakage feedback, iterating to a self-consistent
eigenvalue. The question it answers: how accurate is a fixed radial POD basis,
and how much computation does it save at equal accuracy once snapshots, basis
and online solve are all counted? The near-term target is the D4-A assembly,
not an IRENA full core.

**Validation in progress; not a validated production release.**

## Main line (2026-12-05)

**Start here: [MAIN_LINE.md](MAIN_LINE.md)** (中文主线说明). It holds the current main line (SPOT rank 3
{b₁, first-order odd shape, constant} with the conservative projected radial action and the coupled wall
factor), the results table (D4-A −2.5 pcm vs CE at 96 layers; IRENA single assembly −1 pcm core case, −48 pcm
with the axial structures), and the step-by-step commands for D4-A and the IRENA single-assembly axial case.
The IRENA-30 full-core two-step comparison is in progress. A map of current vs historical folders and
documents is in [SPOT_doc/REPO_MAP_20261205.md](SPOT_doc/REPO_MAP_20261205.md).

## Status as of 2026-11-26 (superseded by MAIN_LINE.md)

- **D4-A:** SPOT (12 axial layers) converges to −149 pcm against CE. About
  +150 pcm of that comes from a non-conservative radial term, which offsets
  excess axial leakage. A new directional multigroup reference, converged on 96
  axial layers, gives k = 1.3000037 at full rank: −118 pcm against the
  independent 3D reference and −182 pcm against CE. Rank-2 POD truncation costs
  −62 pcm in reactivity.
- **Axial mesh:** the 12-layer reference was −1050 pcm low purely because of
  the axial mesh. A homogeneous check against OpenMC confirmed the cause. SPOT
  production also uses 12 layers.
- **Homogeneous AAA:** converged at map 42; the original 3% CE fission-share
  gate passes. End-face intensities are still 5.7–6.3% low against CE.
- **Heterogeneous A1—B2—A3:** the axial solve now converges (43 outers,
  KEFF 1.4244091858, 1211 s). There is no independent accuracy comparison yet.

## Build and run

The project environment selects Python 3.12 and GNU Fortran from the sibling
`_tools` directory (override with `SPOT_TOOLS_ROOT`), keeps caches local and
uses one thread for the software tests:

```sh
sh script/spot-env.sh python3 -B script/check_spot_environment.py
sh script/spot-env.sh make spot-fast
```

The environment check imports NumPy/SciPy/h5py/OpenMC, compiles a tiny Fortran
program and checks Dragon without running a transport solve. `spot-fast` runs
the Python regressions and short compiled component tests in temporary
directories. To read saved D4-A evidence without compiling or solving, run
`sh script/spot-env.sh make spot-evidence`. The
[A1—B2—A3-era validation entry table](validation/README_A1B2A3_20261026.md#current-entry-points) lists the
other entry points; the A1—B2—A3 runtime has its own
[guide](runtime/a1b2a3/README.md).

## Where things are

- **Results:** [INPUTS_AND_RESULTS.md](INPUTS_AND_RESULTS.md) has the summary
  table, the latest dated section and the full history of results.
- **Method:** [SPOT_doc/rederivation.md](SPOT_doc/rederivation.md) has the
  equations, and [SPOT_doc/validation_plan.md](SPOT_doc/validation_plan.md)
  the validation plan.
- **Earlier README:** the previous long README is kept, text unchanged, in
  [SPOT_doc/README_HISTORY_20261126.md](SPOT_doc/README_HISTORY_20261126.md),
  with its links adjusted to resolve from that folder.
- **Project history:** [HISTORY.md](HISTORY.md).
