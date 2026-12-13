# D4 three-cell cold/warm start: review of existing evidence

This review only parsed saved logs, compared file bytes and read source code; nothing was compiled, no solve was run, and no run package was modified. The conclusion does not replace acceptance of the current 12-cell coupled calculation.

## Evidence and input consistency

All paths are relative to `${SPOT_ROOT}`:

- Warm start: `validation/artifacts/d4a-scattering-picard-map1-20260924/axial.log`, `axial.x2m`; the initial state is `parent_axial_closed.xsm` in the same directory, and the output is `candidate_axial.xsm`.
- Cold start: `validation/artifacts/d4a-scattering-axial-mesh-run-20260925/case3/solve.log`, `probe.x2m`, `mesh_check.log`, `axial.xsm`.
- Re-compared byte by byte: the warm-directory `initial_axial_track.xsm` / `initial_axial_macrolib.xsm` / `candidate_radial.xsm` are identical to the cold-directory `track.xsm` / `macro.xsm` / `radial.xsm` respectively.
- The warm `candidate_system.xsm` and the cold `system.xsm` are both 3054272 bytes and differ in only 16 bytes, located inside three LINK names at zero-based offsets 779–808; these are not numerical coefficient differences. This does not justify claiming that all parser-inherited state has been read out independently.

Warm final state `k64=1.2719027660185727`, cold final state `k64=1.2719105545187395`; the absolute inverse-k difference is `4.814413082976365e-6`, i.e. `0.4814413083 pcm`. Both pass the original three inner-solve gates of `2e-6`, but this difference is about 9.63 times the outer Rrho gate of `5e-7`; it is not a mesh error or a measured accuracy floor.

## Cold-start per-iteration record

The table is taken directly from the cold log `OUT(...)` and the last `IN(...)` preceding it. The first 12 iterations are limited by the original log print precision; iteration 13 uses the full terminal record. Each iteration ends with `IGDEB=371`. EUNK is evaluated only after EEXT passes; an empty entry is not zero.

| Outer iteration | Inner iterations | EEXT | EUNK | Last EINR |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 155 | 5.44e6 | not evaluated | 1.91e-6 |
| 2 | 116 | 5.99e-2 | not evaluated | 1.96e-6 |
| 3 | 110 | 1.15e-2 | not evaluated | 1.73e-6 |
| 4 | 100 | 2.13e-3 | not evaluated | 1.53e-6 |
| 5 | 65 | 9.39e-6 | not evaluated | 1.85e-6 |
| 6 | 29 | 3.01e-7 | 1.65e-4 | 1.88e-6 |
| 7 | 33 | 4.72e-7 | 7.08e-5 | 1.87e-6 |
| 8 | 15 | 2.01e-7 | 2.99e-5 | 1.68e-6 |
| 9 | 12 | 7.21e-8 | 1.90e-5 | 1.98e-6 |
| 10 | 13 | 4.55e-8 | 1.36e-5 | 1.79e-6 |
| 11 | 20 | 5.69e-8 | 2.05e-5 | 1.94e-6 |
| 12 | 2 | 2.65e-8 | 4.93e-6 | 1.81e-6 |
| 13 | 1 | 1.06019038e-8 | 1.90528769e-6 | 1.90528769e-6 |

The k gate is passed at iteration 6; iteration continues because the flux-shape defect has not passed. EUNK is non-monotonic, so total error cannot be inferred from the last step. The warm log is `EDIT -3` and gives only the terminal state at lines 111–112: 6 iterations, `EEXT=2.92894077e-7`, `EUNK=EINR=1.63279224e-6`; the intermediate trajectory cannot be reconstructed. The full cold terminal record is at lines 363754–363755.

## Stopping semantics and accuracy limits

- `src/FLU2DR64.f:1303–1345`: EEXT compares the raw output k with the actual input k (including any previous variational update); EUNK is the relative scalar-flux defect between raw input/output. Termination requires all three to pass strictly, a successful inner solve and `IT>=2`, and happens before this iteration's acceleration. **`IT>=2` does not mean an AND pass on two consecutive iterations.**
- `src/FLU2DR64.f:1090–1128`: EINR likewise checks the per-group scalar flux, not the equation residual of all angular moments/all unknowns. No different normalization formula or stopping gate was found between the cold and warm paths.
- `src/FLU2DR64.f:364–373`: a restart reads from the REAL32 `FLUX` and promotes it to REAL64, rather than initializing from `FLUX64`.
- **Addition missed by the earlier audit**: `src/FLU2DR64.f:1207–1215` converts the current flux to `FLX32` in every TYPE-K outer iteration and passes it to `FLUKEF` to update k; in `src/FLUKEF.f:69–72,101` the input flux and some products are REAL32 before entering REAL64 accumulation. It should therefore be stated as "the flux iteration and termination norms are REAL64, while the k update still has a REAL32 boundary"; it cannot be claimed that the whole k-iteration chain is REAL64 throughout.

The two source files above are byte-identical to the corresponding files in `/private/tmp/spot-cf469c8-clean.xZIfZa/src/`. SHA-256:

- FLU2DR64.f: `df3cfcb6c320f62afe91b6c63563173e4b510d1b142afb9baa2594d80d18db67`
- FLUKEF.f: `5579931ae9b006019a2f4215af93e446c74193616077d85921032e7a76c49a42`

This evidence cannot separate restart quantization, in-iteration quantization and finite stopping error, and still less prove that REAL32 is the sole cause of the difference. The current physical runtime, gates, closure or rank are not modified on this basis.

## Minimal follow-up experiment (not authorized, not executed)

After the current run finishes and an independent budget is obtained, a single fixed-operator re-solve could be done: restart from the final axial state of the original warm-start map1, reuse the same binary and the original SYSTEM/TRACK/MACRO, keep the three `2e-6` gates, `ACCE 3 3`, and EXTE/MAXINR unchanged; only raise to `EDIT 1` to save the per-iteration log. No radial response, no re-ASM, no entry into the Picard outer loop.

Compare k, normalized coefficients and leakage of the re-solve against the original warm final state, and list the differences from the original cold final state. If the same already-passed final state still moves noticeably, this confirms that a single PASS is not enough to guarantee restart reproducibility; if it is stable, that still does not prove that different starting points converge to within the same accuracy. This single experiment tests final-state stability and does not promise to independently identify all sources of quantization and truncation error.
