# Why the lower fissile zone (FI) gets too little power in every deterministic solution (2026-12-06)

Question: in the IRENA-30 3-D two-step comparison both XS sets (conventional, SPOT) put ~0.4 pp of core nu-fission
too little into INT FI (120-145 cm) and ~0.4 pp too much into INT FS (165-200 cm) vs CE.  The single-assembly
SPOT case (155 cm, white radial wall) showed the same sign (-0.31 pp), also at full rank.

k differences are reactivity differences, 1e5 (1/k_ref - 1/k) (changed 2026-12-10; before: dk x 1e5).

## Tools
- `ce_mgxs.py`: CE single assembly with 33-group layer XS tallies (2.5 cm layers; total, nu-fission matrix,
  nu-scatter P0-P3).  Two runs: white radial wall (k 1.06184) and reflective radial wall (= infinite lattice, the
  core-like condition, k 1.01391).
- `slab.py`: 1-D 33-group S_N proxy (P1 scattering, optional white-wall pseudo-scattering term).  With SPOT XS and
  the wall term it reproduces SPOT (k -216 pcm, FI +0.08 pp).
- `attribution.py`, `attribution2.py`, `angular.py`: zone / reaction swaps and S4 (= SP3 in slab) vs S32.
- `corr.py` + `core3d_donjon.py run convce`: DONJON 3-D with conventional XS shifted by the CE - DRAGON difference.

## Findings
1. XS data (DRAGON vs CE homogenized 33-group XS) are a minor part.
   DRAGON Sigma_t is 0.3-1 % high in groups 3-20 in every material (Na plenum up to 3.5 %), most likely infinite-
   dilution light/structural nuclides (Na, Fe, O) in the 370-group data.  Proxy: -0.15 pp of FI (IFP -0.07,
   plenum -0.06, FS -0.04).  Core DONJON with the CE-corrected XS: FI -0.417 -> -0.357 pp, k -132 pcm.
2. SPN3 angular order is not it: S4 vs S32 changes FI by 0.01 pp.
3. Main cause: homogenized transport misses axial streaming.  With the exact CE-homogenized XS of the reflective
   (lattice) assembly, the homogeneous proxy gives FI 26.47 % vs CE 27.51 % (-1.04 pp) and k +539 pcm.  P3 does not
   help.  Flux-weighted 33-group Sigma_t over-estimates the resistance to axial streaming (Na channels between the
   pins, Na plenum, cross-section windows of Na/Fe/O), so the model leaks too little through the plenum above FS:
   FS gains, FI loses, k is high.  The white radial wall of the single-assembly models isotropizes the flux and
   hides most of this (proxy error only -0.05 pp there), which is why the single-assembly deficit was smaller.
4. Confirmation in the core: lowering Sigma_tr by 7 % (an isotropic stand-in for axial streaming) in DONJON
   brings the INT column axial split back to CE (FI fraction of the INT column: CE 32.42 %, conv 31.75 %, corrected
   32.43 %), but because it also acts radially it shifts power INT -> EXT (EXT +0.34 pp) and k is -755 pcm vs CE.
   A directional (axial-only) correction is needed, e.g. TIBERE / Benoist directional diffusion coefficients.

| DONJON 3-D (pp of core nu-fission vs CE) | k vs CE (pcm) | INT FI | INT FS | EXT |
|---|---|---|---|---|
| conventional | +955 | -0.417 | +0.407 | -0.119 |
| SPOT | +1070 | -0.400 | +0.466 | -0.165 |
| conventional + CE XS delta | +823 | -0.357 | +0.329 | -0.079 |
| ... + Sigma_tr -7 % (isotropic) | -755 | -0.111 | -0.421 | +0.342 |

Artifacts: validation/artifacts/irena-fi-deficit-20261206/ (PROGRESS.md, ce_mgxs, ce_mgxs_refl, attribution*.json,
angular.json, donjon_convce*_3d).
