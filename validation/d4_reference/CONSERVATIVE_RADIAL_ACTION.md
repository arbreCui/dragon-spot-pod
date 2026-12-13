# D4-A conservative radial operator (opt-in production option)

The D4-A axial kernel normally represents radial exchange as *local coefficient × flux*
(RADIAL-OP / radial2d from the per-plane 2D snapshots). With the rank-2 basis this is not
conservative (net radial gain ≈ 0.15 % of production, about +120 pcm). The opt-in option below
replaces that term by the reference closed-white directional radial action projected on the
rank-2 basis; its angular/regional column sums vanish, so the net radial exchange is zero for
any flux. The first-order white-wall term is unchanged. With the switch unset the runtime is
bit-identical to the production runtime (checked on the 12-cell CLOSED/20 probe).

## Pieces

| Piece | File |
|---|---|
| Kernel | `src/SPOT1P64.f90` (the production kernel; the mesh-scope copy `d4a_wall_meshscope/SPOT1P64.f90` that first carried these options was merged into it on 2026-12-13) |
| Runtime build | `python3 validation/d4_reference/d4a_wall_p1_build.py --output DIR` (the kernel defaults to `src/SPOT1P64.f90`) |
| Projected action generator | `python3 validation/d4_reference/d4a_projected_action.py [--work CLOSED_MAP_DIR] [--out FILE]` (≈10 s; needs the 370-group track cache `validation/artifacts/d4a-multigroup-20261124/tracks`) |
| Coupled maps | `python3 validation/d4_reference/d4a_conserve_maps.py --runtime DIR/Dragon --mode action --axial-eps 5.0E-9 --start-parent CLOSED_MAP_DIR --first N --last M` |
| Frozen-radial mesh probe | `python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py NZ --runtime DIR/Dragon` with `SPOT_D4A_RADIAL_ACTION` set |

## Switches

- `SPOT_D4A_RADIAL_ACTION=/abs/path/projected_action.txt` — use the conservative operator
  (scope: SN8, rank 2, three temperature zones). The file layout is `A(n,a,m,b,zone,group)`,
  ordinate index fastest.
- `SPOT_D4A_WALL_P1=wall_p1.dat` — unchanged white-wall input, as in production.
- Axial tolerance: the production Picard deck stops FLU at 2e-6, which lets each map advance only
  2 outer iterations; with the conservative operator the axial problem no longer depends on the
  radial snapshots, so use `--axial-eps 5.0E-9`: the coupled gate is then met in two maps.
- Other experimental options in the same kernel (not recommended): `SPOT_D4A_RADIAL_CONSERVE=1|2|3`.

## Recommended D4-A result (2026-11-28)

| Case | k | vs CE (pcm) |
|---|---:|---:|
| Coupled, 12 layers, conservative operator (gate MET at map 22) | 1.2985050 | −270.7 |
| Frozen radial = coupled axial problem, 96 layers | 1.2991615 | −231.8 |
| Mesh limit (second-order extrapolation, ratio 0.25 as for production) | ≈ 1.29917 | ≈ −231 |
| Rank-2 directional reference, 96 layers | 1.2989622 | −243.6 |

Recommended value: **≈ −231 pcm** (96 layers / mesh limit), inside the original 558.65 pcm allowance.

## Wall factor for the white-wall P1 term (2026-11-29)

- `SPOT_D4A_WALL_FACTOR=/abs/path/wall_factor_homcal.txt` multiplies the incident axial momentum that the
  white-wall P1 term removes (Fortran order `(4 |mu| ascending, 3 zones, 370 groups)`); `SPOT_D4A_WALL_SCALE=x`
  applies one uniform factor instead. Unset: unchanged.
- Factor generation: `python3 validation/d4_reference/d4a_wall_gradient_model.py` (about 2 min). This writes
  `validation/artifacts/d4a-wall-gradient-20261128/wall_factor.npy` (the raw 2-D first-order factor C).
  The homogeneous-calibrated file is `C_eff = 1 + 0.445 (C - 1)` (see INPUTS_AND_RESULTS, 29 November).
- Coupled maps: `SPOT_D4A_WALL_FACTOR=... python3 validation/d4_reference/d4a_conserve_maps.py --runtime DIR/Dragon --mode action --axial-eps 5.0E-9 --prefix wf_map --first 21 --last 26`

| Case | k | vs CE (pcm) |
|---|---:|---:|
| Frozen radial, 96 layers, action + C_eff | 1.3024766 | −35.8 |
| Coupled, 12 layers, action + C_eff (gate MET at map 22) | 1.3018468 | −73.0 |
