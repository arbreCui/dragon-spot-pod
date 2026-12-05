# IRENA-30 3-D two-step with SPOT axial cross sections (2026-12-05)

Core: the group's 91-position IRENA-30 layout with the IGE-407 Fig. 50 axial layout (245 cm, vacuum ends),
all rods out (absorber bottom 217.5 cm). Same 33-group SPN3 DONJON model for both XS sets; non-fuel assemblies
(CSD, DSDF follower, PNL) use the group's tone_pij compo33 in both runs. Fuel XS from the same DRAGON 370-group
snapshot macrolibs, homogenized with the 2-D snapshot flux (conventional, one set per material) or with the SPOT
rank-3 axial solution of the isolated column (SPOT, one set per 2.5 cm layer; below 67.9 eV conventional rows).

| case | k | vs CE (pcm) |
|---|---:|---:|
| CE 3D (OpenMC, ENDF/B-VIII.1) | 0.889338 +- 5 pcm | |
| CE 2D rods out (radial control) | 1.202560 +- 10 pcm | |
| DONJON 2D rods out, conventional | 1.212142 | +958 |
| DONJON 3D, conventional | 0.896954 | +762 |
| DONJON 3D, SPOT | 0.897883 | +855 |

Axial increment = (3D bias) - (2D bias): conventional -197 pcm, SPOT -104 pcm.

Nu-fission shape vs CE (fuel positions, 2.5 cm layers):

| | conventional | SPOT |
|---|---:|---:|
| core axial shape, rel. RMS | 2.08 % | 1.63 % |
| INT column axial shape, RMS / max | 3.51 / 7.58 % | 2.72 / 5.94 % |
| EXT column axial shape, RMS / max | 2.01 / 4.17 % | 1.64 / 3.72 % |
| assembly share, rel. RMS / max | 0.31 / 0.78 % | 0.42 / 0.93 % |

Zone shares (% of core nu-fission), CE / conventional / SPOT: INT lower fissile 21.89 / 21.47 / 21.49,
INT upper fissile 43.49 / 43.89 / 43.95, EXT fissile 32.27 / 32.15 / 32.11. The ~-0.4 pp lower-fissile deficit is
common to both sets (and to every deterministic single-assembly run, full rank included), so it is not from SPOT.

Other: DONJON 2D rods in, conventional 1.151921 vs the group's 2D CE 1.14616 (+576 pcm).
Files: validation/artifacts/irena-core3d-20261205/ (compare.json, PROGRESS.md); code validation/irena_core3d/.
