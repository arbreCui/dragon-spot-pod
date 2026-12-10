# SPOT main line

Updated 2026-12-10. This page gives the method, the current results and how they are computed.
The step-by-step guide, with every command and run time, is
[SPOT_doc/MAIN_LINE_ZH.md](SPOT_doc/MAIN_LINE_ZH.md) (text in Chinese).

## Method

SPOT couples 2D radial transport with a reduced 1D axial solve in a fixed radial basis, in 370 energy groups with
DRAGON. The current version uses three radial modes per group (rank 3):

1. the first POD mode of the D4-A basis;
2. the radial shape of the first-order odd flux (axial current) of the white-wall problem;
3. a constant.

The radial exchange term is projected on the same basis and conserves neutrons. A wall factor per zone and group
corrects the axial momentum lost at the white wall. The basis was built for D4-A and is used unchanged for the IRENA
cases. The general equations are in [SPOT_doc/rederivation.md](SPOT_doc/rederivation.md).

## Results

The reference is continuous-energy (CE) OpenMC with ENDF/B-VIII.1. All differences are in reactivity,
10⁵ (1/k_CE − 1/k), in pcm.

| Case | CE k | SPOT k | SPOT − CE (pcm) |
|---|---:|---:|---:|
| D4-A: 217-pin assembly, 150 cm, three fuel temperatures; 96 layers, frozen radial | 1.30308 ± 0.00020 | 1.303043 | −2.5 |
| D4-A, coupled 2D/1D iteration, 12 layers | same | 1.302404 | −40 |
| IRENA inner assembly, fissile, fertile and plenum zones, 155 cm | 1.06164 ± 0.00008 | 1.061625 | −1 |
| IRENA inner assembly with axial structures, 217.5 cm | 1.06280 ± 0.00007 | 1.062252 | −48 |

For the IRENA-30 core (91 positions, 245 cm), SPOT only supplies the axial fuel cross sections, one set per 2.5 cm
layer. DONJON then solves the core in 33 groups with SPN3. The conventional run uses one set per material.

| IRENA-30 core, difference from CE | Conventional | SPOT |
|---|---:|---:|
| k, all rods out (CE 0.88934 ± 0.00005) | +955 pcm | +1070 pcm |
| k, rods half inserted (CE 0.85960 ± 0.00004) | +588 pcm | +706 pcm |
| Worth of the half insertion (CE 3890 ± 8 pcm) | +367 pcm | +365 pcm |
| Axial ν-fission shape, all rods out, relative RMS | 2.08 % | 1.63 % |

## What is still open

- **Core k.** SPOT cross sections improve the axial ν-fission shape but not k. The 2D core with conventional cross
  sections is already +657 pcm from CE.
- **Rod worth.** With CE-homogenized cross sections for the non-fuel assemblies, the error falls to about +150 pcm
  for both fuel sets.
- **Lower fissile zone.** Its share of ν-fission is too low, by 0.3 percentage points in the single assembly and 0.4
  in the core. The full-rank assembly solution shows the same, so the POD basis is not the cause. In the core, the main
  cause is axial streaming that homogenized transport misses; an axial-only correction has not been done.
- **Cost.** The gain in computing time at equal accuracy has not been established.

## Running it

Run from the repository root. This command checks the environment (Python, Fortran, OpenMC, DRAGON) without a transport
calculation:

```sh
sh script/spot-env.sh python3 -B script/check_spot_environment.py
```

The calculations also need nuclear data libraries and saved inputs under `validation/artifacts/`. Most of these files
are not in the public repository, so the results cannot be rerun from a fresh clone alone.

| Case | Code | Order of the main steps |
|---|---|---|
| D4-A | [validation/d4_reference/](validation/d4_reference/) | `d4a_rank3_build.py` → `d4a_wall_p1_build.py` → `d4a_map20_axial_mesh_probe.py` (frozen radial) or `d4a_conserve_maps.py` (coupled) |
| IRENA assembly | [validation/irena_axial/](validation/irena_axial/) | `irena_axial_ce.py` (CE); `irena_snapshots.py` → `irena_spot.py macro` → `irena_tracks.py` → `irena_inputs.py` → `irena_spot.py run` → `irena_compare.py` |
| IRENA-30 core | [validation/irena_core3d/](validation/irena_core3d/) | `irena_core3d_ce.py` (CE); `core3d_snapshots.py` → SPOT columns → `core3d_xs.py` → `core3d_donjon.py` → `core3d_compare.py` |

## More detail

- Core results: [validation/irena_core3d/RESULTS.md](validation/irena_core3d/RESULTS.md)
- Lower fissile zone: [validation/irena_fi_deficit/RESULTS.md](validation/irena_fi_deficit/RESULTS.md)
- Conservative radial term: [validation/d4_reference/CONSERVATIVE_RADIAL_ACTION.md](validation/d4_reference/CONSERVATIVE_RADIAL_ACTION.md)
  (written for the earlier rank-2 version)
- Full dated log of results, in Chinese: [INPUTS_AND_RESULTS.md](INPUTS_AND_RESULTS.md)
