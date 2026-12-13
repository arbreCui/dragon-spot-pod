> 2026-12-05: this document has been merged into [SPOT_doc/MAIN_LINE_DETAILS.md](../../SPOT_doc/MAIN_LINE_DETAILS.md) (Section 4), which takes precedence; the text below is kept unchanged.
> 2026-12-13: the `d4a_wall_meshscope/SPOT1P64.f90` mentioned below has been merged into `src/SPOT1P64.f90`; simply drop `--kernel` from the build command.

# D4-A main line (since 2026-12-02): SPOT rank 3 {b₁, first-order odd shape, constant}

SPOT represents each group's radial shape with three fixed modes: b₁ (first mode of the CLOSED/20 SPOT basis),
the radial shape of the first-order odd (axial-current) flux of the group-coupled white-wall problem, and a
constant. Plain Galerkin with this basis conserves neutrons over the cross-section and carries the wall-peaked
current shape; the conservative projected radial action and the group-coupled wall factor are matched to it.
Results and the reasoning are in `INPUTS_AND_RESULTS.md` (sections of 1–2 December 2026).

| 96 layers, frozen radial | k | vs CE | vs converged 3-D (1.302596 ± 0.000120) |
|---|---:|---:|---:|
| SPOT rank 3 (main line) | 1.3030429 | −2.5 pcm | +26 pcm |
| directional reference, full rank | 1.3029120 | −10.2 pcm | +19 pcm |
| SPOT rank 2 + coupled factor (previous default) | 1.3013972 | −99.5 pcm | −71 pcm |

## Inputs (validation/artifacts/d4a-wall-gradient-20261128/)

| File | Switch / use |
|---|---|
| `basis_rank3_b1_odd_const.txt` | `SPOT_POD_BASIS_FILE` (SPOD 3 without FIXB; frozen-radial probes) |
| `basis_rank3_object.xsm` | FIXB basis object of the same rank-3 space (coupled Picard chain: `SPOD 3 FIXB`) |
| `projected_action_rank3_b1_odd_const.txt` | `SPOT_D4A_RADIAL_ACTION` |
| `wall_factor_chain_rank3_b1_odd_const_coupled.txt` | `SPOT_D4A_WALL_FACTOR` |
| `runtime_rank3/Dragon` | D4-A runtime (production sources + the meshscope `SPOT1P64.f90` and `SPOASM.f`) |
| `d4a-wall-p1-20261121/wall_p1.dat` | `SPOT_D4A_WALL_P1` (unchanged) |

All switches are opt-in: with them unset, `runtime_rank3` reproduces the production 12-layer probe bit for bit.
The A1–B2–A3 and AAA runtimes and decks are not affected (separate sources, nothing set by default).

## Commands

Rebuild the rank-3 inputs (about 20 min; `--verify` compares byte for byte with the files above):

    python3 validation/d4_reference/d4a_rank3_build.py --out DIR --verify

Rebuild the runtime:

    python3 validation/d4_reference/d4a_wall_p1_build.py --kernel validation/d4_reference/d4a_wall_meshscope/SPOT1P64.f90 \
        --spoasm validation/d4_reference/d4a_wall_meshscope/SPOASM.f --output DIR

Frozen-radial probe (default preset `rank3`; `--basis fixb2` gives the previous production path):

    python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py 96            # ~40 min, ~2.1 GB
    python3 validation/d4_reference/d4a_map20_axial_mesh_probe.py 12 --label _x # ~4 min; k = 1.302404792906982
    python3 validation/d4_reference/d4a_probe_balance.py validation/artifacts/d4a-map20-axial-mesh-20261127/nz96_<label>

Coupled Picard maps from CLOSED/20 (rank-3 basis object through FIXB, rank-3 action and factor):

    python3 validation/d4_reference/d4a_conserve_maps.py --runtime validation/artifacts/d4a-wall-gradient-20261128/runtime_rank3/Dragon \
        --mode action --rank3 --axial-eps 5.0E-9 --first 21 --last 26

## Reference and validation tools

- Directional reference: `d4a_multigroup_mesh.py --rank rank2 --basis-npy …/basis_rank3_b1_odd_const.npy
  --wall-factor …/wall_factor_chain_basis_rank3_b1_odd_const_coupled.npy` (rank-3 reference) or `--rank full
  --wall-factor …/wall_factor_chain_coupled.npy`; balance: `d4a_multigroup_balance_pass.py`.
- Frozen 3-D source comparison: `d4a_frozen_source_compare.py mc|chain [--source …] [--basis-npy …]`.
- 3-D reference: `d4a_3d_more_updates.py`, `d4a_3d_bracket_summary.py`; physics pack in
  `validation/artifacts/d4a-independent-3d-20261121/pack-20261129/` (`d4a_3d_pack.py`).
