# IRENA-30 3-D two-step with SPOT axial cross sections (2026-12-05)

Core: the group's 91-position IRENA-30 layout with the IGE-407 Fig. 50 axial layout (245 cm, vacuum ends),
all rods out (absorber bottom 217.5 cm). Same 33-group SPN3 DONJON model for both XS sets; non-fuel assemblies
(CSD, DSDF follower, PNL) use the group's tone_pij compo33 in both runs. Fuel XS from the same DRAGON 370-group
snapshot macrolibs, homogenized with the 2-D snapshot flux (conventional, one set per material) or with the SPOT
rank-3 axial solution of the isolated column (SPOT, one set per 2.5 cm layer; below 67.9 eV conventional rows).

All k biases in this file are reactivity differences, 1e5 (1/k_CE - 1/k), as for D4-A, the IRENA single assembly
and the rod worths (changed 2026-12-10; before, k biases were dk x 1e5). `core3d_compare.py`, `compare.json` and the
`dk_*` fields of `compare_half*.json` still hold dk x 1e5; for the first table
those values are in the last column.

| case | k | vs CE (pcm) | dk x 1e5 |
|---|---:|---:|---:|
| CE 3D (OpenMC, ENDF/B-VIII.1) | 0.889338 +- 5e-5 | | |
| CE 2D rods out (radial control) | 1.202560 +- 10e-5 | | |
| DONJON 2D rods out, conventional | 1.212142 | +657 | +958 |
| DONJON 3D, conventional | 0.896954 | +955 | +762 |
| DONJON 3D, SPOT | 0.897883 | +1070 | +855 |

Axial increment = (3D bias) - (2D bias): **conventional +297 pcm, SPOT +413 pcm**. With dk x 1e5 it is -197 / -104:
k is ~1.20 in 2-D and ~0.89 in 3-D, so the sign and the ranking depend on the definition. The earlier reading
"SPOT has the smaller axial increment" does not hold in reactivity. In both definitions the SPOT 3-D k is higher than
the conventional one (by 115 pcm in reactivity). SPOT improves the axial power shape (below), not k.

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

Other: DONJON 2D rods in, conventional 1.151921 vs the group's 2D CE 1.14616 (+436 pcm; dk x 1e5 +576).
Files: validation/artifacts/irena-core3d-20261205/ (compare.json, PROGRESS.md); code validation/irena_core3d/.

## Rods half inserted (2026-12-06; CSD absorber bottom 160 cm = middle of the INT fissile column)

| | k half | vs CE (pcm) | rod worth (pcm) | worth - CE |
|---|---|---|---|---|
| CE | 0.859601 +- 4e-5 | | 3890 +- 8 | |
| DONJON conventional | 0.863964 | +588 | 4257 | +367 (+9.4 %) |
| DONJON SPOT | 0.864846 | +706 | 4254 | +365 (+9.4 %) |

2-D control (rods in vs out, conventional): worth 4313 vs CE 4092 (+221 pcm, +5.4 %; rods-in CE = the group's
1.14616, the 2026-12-08 section uses our own rods-in run 1.14609, worth 4097); the rod (CSD) XS come from the
group's compo33 and are common to both sets, so the worth error is not an XS-set difference.

Zone shares, half inserted, DONJON - CE (pp of core nu-fission; CE: INT FI 25.26, INT FS 42.91, EXT 29.20):
conventional FI +0.04, FS +0.05, IFP +0.12, EXT -0.27; SPOT FI +0.05, FS +0.12, IFP +0.10, EXT -0.31.
Rod-induced shift error (half - aro): FI +0.45 / +0.45, FS -0.35 / -0.34, EXT -0.15 / -0.15 (conv / SPOT): both
models push too much power downward and into the rodded INT region, i.e. the rod is too strong, which here
cancels the all-rods-out FI deficit (validation/irena_fi_deficit/RESULTS.md).
Axial shape RMS (max) half inserted: INT conv 4.35 % (7.9), SPOT 3.38 % (6.2); EXT conv 3.12 %, SPOT 2.44 %.
Position share RMS (max): conv 0.78 % (1.69), SPOT 0.90 % (1.87).  compare_half.json, core3d_half.py.

## Rod XS check (2026-12-08): CE-homogenized non-fuel XS instead of the group's compo33

ce2d_ari_mgxs (2-D rods in, k 1.14609 +- 6e-5; group CE 1.14616) gives 33-group XS per position;
nonfuel_ce_xs.py averages them per kind.  CE vs compo33: CSD total +5..20 % in most groups, absorption +22 % in
groups 2-3 and -10..-30 % below ~10 keV; DSDF absorption +30..100 %; PNL total/absorption differ strongly at low E.
DONJON with CORE3D_NONFUEL_CE=CSD[,DSDF,PNL] (groups 1-25 from CE, rest compo33):

| | rod worth (pcm) | vs CE |
|---|---|---|
| CE 2-D | 4097 | |
| DONJON 2-D compo33 | 4313 | +216 |
| DONJON 2-D CE CSD | 4155 | +58 |
| DONJON 2-D CE CSD+DSDF+PNL | 4123 | +26 |
| CE 3-D half | 3890 | |
| DONJON 3-D conv / SPOT, compo33 | 4257 / 4254 | +367 / +365 |
| DONJON 3-D conv / SPOT, CE non-fuel | 4042 / 4039 | +152 / +149 |

3-D k with CE non-fuel XS (pcm vs CE): ARO conv 0.894920 (+701), SPOT 0.895818 (+813); half conv 0.863677 (+549),
SPOT 0.864537 (+664).  2-D rods out 1.211777 (+633), so the axial increment is conv +69, SPOT +181 pcm.
Half inserted: INT FI -0.22 / -0.21 pp, FS +0.25 / +0.32, EXT -0.18 / -0.22 (conv / SPOT); axial shape RMS
INT 3.71 % vs SPOT 2.79 %, EXT 2.16 % vs 1.55 %.  compare_half_ceNF.json.
Conclusion: the compo33 rod/follower XS caused ~60 % of the 3-D worth error; the rest (~150 pcm, 3.8 %) is in 3-D
(rod tip / axial streaming), common to both fuel XS sets.
