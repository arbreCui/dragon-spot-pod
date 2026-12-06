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

## Rods half inserted (2026-12-06; CSD absorber bottom 160 cm = middle of the INT fissile column)

| | k half | k - k_CE | rod worth (pcm) | worth - CE |
|---|---|---|---|---|
| CE | 0.859601 +- 4 pcm | | 3890 +- 8 | |
| DONJON conventional | 0.863964 | +436 | 4257 | +367 (+9.4 %) |
| DONJON SPOT | 0.864846 | +525 | 4254 | +365 (+9.4 %) |

2-D control (rods in vs out, conventional): worth 4313 vs CE 4092 (+221 pcm, +5.4 %); the rod (CSD) XS come from the
group's compo33 and are common to both sets, so the worth error is not an XS-set difference.

Zone shares, half inserted, DONJON - CE (pp of core nu-fission; CE: INT FI 25.26, INT FS 42.91, EXT 29.20):
conventional FI +0.04, FS +0.05, IFP +0.12, EXT -0.27; SPOT FI +0.05, FS +0.12, IFP +0.10, EXT -0.31.
Rod-induced shift error (half - aro): FI +0.45 / +0.45, FS -0.35 / -0.34, EXT -0.15 / -0.15 (conv / SPOT): both
models push too much power downward and into the rodded INT region, i.e. the rod is too strong, which here
cancels the all-rods-out FI deficit (validation/irena_fi_deficit/RESULTS.md).
Axial shape RMS (max) half inserted: INT conv 4.35 % (7.9), SPOT 3.38 % (6.2); EXT conv 3.12 %, SPOT 2.44 %.
Position share RMS (max): conv 0.78 % (1.69), SPOT 0.90 % (1.87).  compare_half.json, core3d_half.py.
