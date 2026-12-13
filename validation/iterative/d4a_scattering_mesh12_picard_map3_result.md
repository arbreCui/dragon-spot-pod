# Repaired D4-A: 12-cell third Picard map completed (2026-09-27)

Conclusion: **CLOSED/3, independent review passed, VALID_NOT_MET**. All three outer-iteration defects continued to decrease,
but none reached the original 5e-7 AND gate. Rank 2, alpha=1, mesh, closure, cross sections and tolerances are unchanged.

Started 2026-09-26 20:01:50.261519 Beijing time, completed 2026-09-27 00:11:03.945880,
elapsed 14953.590 seconds (4 h 9 min 14 s); managed session 48488 exited normally with 0.
The original single-map budget was 32400/600/120 seconds, 33120 seconds in total; no retry, no fourth map.

| Outer-iteration metric | Second map | Third map | Decrease relative to second map |
| --- | ---: | ---: | ---: |
| Rrho | 6.3976308164026552e-4 | 2.0122073485906444e-4 | 68.55% |
| Rleak | 1.4951802968240908e-2 | 1.8442580747878021e-3 | 87.67% |
| Ra | 1.7680784094064076e-3 | 5.7209007513588637e-4 | 67.64% |

k64=1.2846693106401121. The three terms are still about 402, 3689 and 1144 times the gate, respectively.
This is evidence of two consecutive decreases in adjacent residuals, not a convergence guarantee, and cannot guarantee the number of remaining maps or the final accuracy.
The old 3-cell chain and the voided maps 1–11 are not mixed into this chain.

## Independent review

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map3-20260926`.
Result manifest SHA-256: `4b2a6d45e3d65998a739252ef694b98c88e8e20b7e1d7bdedc007f2ee8c0917d`.
Review: `validation/artifacts/d4a-scattering-mesh12-picard-map3-review-20260927`.

The 48 result paths have no duplicates and complete coverage; the 12 parent-input, 8 input and 6 output entries,
two 11-entry runtime manifests, and the preparation manifests of parent map 2, map 1, bootstrap and CONTROL were all verified.
The original manifests were unchanged before and after the independent replay, and the eight pre-fixed identity hashes match.
The checker used `--continued`; the new checker/gate logs are byte-identical to the originals.
B2J CLOSED/2→PROJECTED/3, wrong-epoch rejection, radial admission and B2W CLOSED/3 are consistent.
Full-chain provenance and replay of all three maps passed, and the final acceptance correctly refused due to NOT_MET.
The no-transport continuation pre-check of CLOSED/3 passed without creating a solve directory. The original controller state and logs were not overwritten.

Radial planes completed in order 1→2→3, with 14/14/13 linear sub-solves, all ending in pairs with GROUPS=0.
The original radial admission passed, but the complete terminal EEXT/EUNK/EINR were not printed, so it cannot be claimed that these quantities were recomputed independently.
Axial EEXT=3.30936813e-7, EUNK=EINR=1.63558517e-6, satisfying the original 2e-6 inner gate;
IEXTF=6, ITERF=1, EUNK-VALID=1, STATE=1. Both radial and axial have normal end records.

This map allowed independent process queries while running; after completion no tracked PID/PGID remained, and a complete, untruncated
process census showed no Dragon. No process signal was sent. The existing monitoring was paused as agreed.
One log-matching regex in the review wrapper omitted `PASS:`, so it exited 4 after the full-chain check had normally returned the expected refusal;
only the assertion on the saved log was fixed, without rerunning transport or the full-chain check; the record is kept in review.json.

## Read-only same-state diagnostics (2026-09-27)

Reused the sealed reader, changing only the CLOSED/3 path, identity hash and epoch number, and keeping the 10-second cap on each extraction/check
subprocess. No compilation, transport, CE rerun, clipping or normalization change.
The 75 fuel track/physical-zone records expand to 651 pin-zones; the nine exact rational rounding bounds,
651 track divisions and the CE differences were independently recomputed and passed. This is the ν-fission production rate, not thermal power.

| Same-state descriptive metric | Second map | Third map |
| --- | ---: | ---: |
| pin-zone max relative difference | 2.02936% | 2.05402% |
| pin-zone unweighted RMS relative difference | 0.901710% | 0.906526% |
| SPOT−CE source-normalized net leakage difference | +1.499289 percentage points | +1.495170 percentage points |
| Reactivity difference corresponding to k | −1079.95038 pcm | −1100.07246 pcm |

Third-map kL/F=0.0772533685323, existing CE=0.0623016650759.
The distribution difference did not improve monotonically, and the leakage difference did not decrease in step with the outer-iteration defects; it cannot currently be asserted that continuing
Picard will eliminate the accuracy bias, nor can it be attributed to any single error type under NOT_MET.
The CE normalized covariance is unavailable; these comparisons are all REPORTED_ONLY, not a final accuracy acceptance.

All 1110 leakage entries are rebuilt bitwise and 740 coplanar entries agree; there are 1641 negative end-face terms (bottom 1284, top 357),
with original signs fully retained and a negative-integral magnitude of about 5.99946e-9. "Small" was not used as a new acceptance criterion,
and the sign warning is still not lifted. Currents are REAL64; distribution/fission normalization uses REAL32 flux with REAL64 accumulation.

Evidence directories are `d4a-mesh12-map3-pin-diagnostic-20260927` (23-entry manifest hash
`58223ba85c42fdddc4908b43e03249575cd26d3be91b9148db6902c892494cf4`) and
`d4a-mesh12-map3-current-diagnostic-20260927` (19-entry manifest hash
`54aa2565bc768bc5ab6e4f4b672326a85defd55b05727e7e1ca30217c748ba61`).
All diagnostic/input manifests and the original third-map independent review seal were verified again; the original evidence is unchanged.

## Repaired radial-subspace diagnostic (read-only)

Using the unmodified Ganlib read-only tools, the real online REAL64 radial flux of this map was projected directly, without using the physical data of the old maps
6–8 and without self-projecting the axially reconstructed field. Under the full BᵀWB and volume–height weighted norm, the
component outside the rank-2 space is 2.6329186838974539e-4, i.e. **0.0263292%**; for the lower/middle/upper planes
it is 0.0254528% / 0.0271471% / 0.0242275% respectively. The largest single-group relative value, 2.22612%, is in
bottom group 363, but that term accounts for only 2.06673e-25 of the global squared flux norm and cannot represent the global error.

Seven synthetic tests passed; the 1110 ratios and the per-plane/global summaries were independently reproduced bitwise. The original 48-entry manifest
passed before reading/after reading/at review, and the candidate/closed radial authority, REAL32 mirror and Gram checks passed.
One Python summary was rejected because the built-in sum uses a different order of operations; after switching to explicit ordered addition only the
saved output was re-checked, without repeating extraction or solve or adding a tolerance. Evidence:
`validation/artifacts/d4a-mesh12-map3-offspace-diagnostic-20260927`.
This is not an upper bound on k or reaction-rate error, does not prove rank 2 is sufficient, and is not to be compared with the 5e-7 outer-iteration gate.

## Next step and limits

The minimal next step is a fourth pure Picard map with the same settings, using this CLOSED/3 as the parent state; the recommendation is still a single
32400/600/120-second run, no retry, no automatic fifth map. The user then explicitly replied "approved", and the fourth map
started at 2026-09-27 01:08:47 Beijing time with a deadline of 10:20:47; for the launch handoff see the current status document.
No relaxation, empirical coefficients, accelerator or new closure is added first.

This map involved no recompilation, CE rerun or threshold relaxation. A decrease in numerical defects does not mean physical accuracy passes;
the existing CE comparison, the negative angular-flux/end-face sign warning, mesh/angular-order/POD error and cold/warm reproducibility remain to be resolved.
This is not a complete validated version, and still less an IRENA full-core validation.
