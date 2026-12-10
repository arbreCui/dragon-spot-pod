# SPOT: Synthesis Proper Orthogonal Decomposition

SPOT is an iterative **2D/1D + POD neutron-transport method**. For each energy
group it fixes a volume-weighted radial POD basis built from offline 2D
snapshots, then couples online 2D radial fixed-source transport with a reduced
1D axial solve through axial-leakage feedback, iterating to a self-consistent
eigenvalue. The question it answers: how accurate is a fixed radial POD basis,
and how much computation does it save at equal accuracy once snapshots, basis
and online solve are all counted? The D4-A assembly and an IRENA single assembly
with its real axial layout are done; an IRENA-30 full-core two-step comparison
uses SPOT for the axial cross sections.

**Validation in progress; not a validated production release.**

## Main line (2026-12-10)

**Start here: [MAIN_LINE.md](MAIN_LINE.md)**, a short overview. It holds the current main line (SPOT rank 3
{b₁, first-order odd shape, constant} with the conservative projected radial action and the coupled wall
factor), the results table (D4-A −2.5 pcm vs CE at 96 layers; IRENA single assembly −1 pcm core case, −48 pcm
with the axial structures), the open points and the order of the main steps. All commands and run times are in
[SPOT_doc/MAIN_LINE_ZH.md](SPOT_doc/MAIN_LINE_ZH.md) (in Chinese).
In the IRENA-30 full-core two-step comparison SPOT cross sections improve the axial power shape (RMS 1.63 % vs
2.08 %) but not k (+1070 pcm vs CE, conventional +955 pcm); see
[validation/irena_core3d/RESULTS.md](validation/irena_core3d/RESULTS.md). A map of current vs historical folders and
documents is in [SPOT_doc/REPO_MAP_20261205.md](SPOT_doc/REPO_MAP_20261205.md).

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
directories. It needs the compiled DRAGON libraries and saved A1—B2—A3 records
that are not in the public repository, so it does not pass from a fresh clone.
To read saved D4-A evidence without compiling or solving, run
`sh script/spot-env.sh make spot-evidence`. The
[A1—B2—A3-era validation entry table](validation/README_A1B2A3_20261026.md#current-entry-points) lists the
other entry points; the A1—B2—A3 runtime has its own
[guide](runtime/a1b2a3/README.md).

## Where things are

- **Results:** [INPUTS_AND_RESULTS.md](INPUTS_AND_RESULTS.md) has the summary
  table, the latest dated section and the full history of results (in Chinese).
- **Method:** [SPOT_doc/rederivation.md](SPOT_doc/rederivation.md) has the
  equations, and [SPOT_doc/validation_plan.md](SPOT_doc/validation_plan.md)
  the validation plan.
- **Earlier README:** the previous long README is kept, text unchanged, in
  [SPOT_doc/README_HISTORY_20261126.md](SPOT_doc/README_HISTORY_20261126.md),
  with its links adjusted to resolve from that folder.
- **Project history:** [HISTORY.md](HISTORY.md).
