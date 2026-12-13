# Repaired D4-A: 12-cell first Picard map completed (2026-09-26)

Conclusion: **CLOSED/1, independent review PASS, VALID_NOT_MET**. This is a real online radial–axial
coupled result, not a fixed point or final accuracy acceptance. The original physical closure, rank 2, alpha=1 and all thresholds are unchanged.

## Result of this map

Started 2026-09-25 21:27:52 Beijing time, completed 2026-09-26 01:54:13,
total elapsed 15980.988 seconds (4 h 26 min 21 s); managed session 36522 exited normally.
The original budget was 32400 s radial, 600 s axial, 120 s shared post-processing, 33120 s in total.
No retry or second map; the original supervisor/solver/monitor processes have all exited; monitoring for this map is paused.

| Original outer-iteration metric | Measured value | Three-term AND gate |
| --- | ---: | ---: |
| Rrho | 2.0433254444215398e-3 | <=5e-7, not passed |
| Rleak | 1.1369114295350319e-1 | <=5e-7, not passed |
| Ra | 7.1951290255665157e-3 | <=5e-7, not passed |

k64=1.2839459587336686. The reactivity change relative to this chain's CLOSED/0 is -204.332544 pcm.
Only one map was completed, so no convergence rate can be fitted, no convergence or divergence can be claimed, and the old 3-cell maps 1/2 cannot be spliced into a trend.

The axial termination log explicitly gives EEXT=1.17611064e-7, EUNK=EINR=1.48453418e-6,
all satisfying the original 2e-6 inner gate; IEXTF=11. The three radial planes completed in order 1→2→3 and passed the original admission,
but the log does not print the complete three terminal residuals of each plane, so STATUS or linear sub-solve residuals
cannot be passed off as an independent numerical recomputation of them.

## Independent review

Sole WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map1-20260925`.
SHA-256 of its `result.sha256`:
`1834b479020c9ad4f8f9f2e590b7f697ad258e3002f78d5e70fc65d3fa9530fb`.

The 48 result entries, 12 parent-input entries, 8 input entries, 6 output entries, two 11-entry runtime manifests,
29 bootstrap result and 15 input entries, and the 10 pre-launch sealed CONTROL items were all re-verified.
CONTROL's post-launch status/logs are not claimed to belong to the pre-launch manifest. The B2J, radial admission and full B2W logs are consistent.
The main agent replayed the one-map checker and gate read-only; the output is byte-identical to the original logs and the original manifests are unchanged before and after;
another agent independently reviewed provenance, layout and the actual termination records. The original controller state and evidence were not overwritten.
The provenance/single-map replay of the full-chain acceptance passed, but the final acceptance correctly refused due to NOT_MET; the refusal was not bypassed.

Review directory: `validation/artifacts/d4a-scattering-mesh12-picard-map1-review-20260926`.

## Diagnostics of the same final state (not an accuracy PASS)

Extracted read-only with existing tools: no compilation, no re-solve, no CE rerun, no empirical tolerance or clipping added:

- The 75 region records expand to 651 pin-zones; all nine summary conservation checks pass.
  The ν-fission shares of the three physical zones are 0.261886904312 / 0.481674882155 / 0.256438213533.
  Descriptive relative difference of the 651 points vs CE: max 2.11097%, RMS 0.91734%.
  This is the ν-fission production rate, not thermal power or direct scalar-flux accuracy; no new shape acceptance threshold was set.
- All 1110 leakage entries are rebuilt bitwise and 740 coplanar entries agree. There are 1642 negative end-face terms, with absolute sum of negative integrals
  5.9956682e-9, about 7.77376e-8 of the net outflow; the original signs are fully retained, and the small magnitude does not exempt the physical warning.
- Same-state kL/F=0.0771270359688, existing CE=0.0623016650759, a difference of 1.482537 percentage points.
  The k reactivity difference is about -1143.9267 pcm. Since no fixed point has been reached, these differences cannot all be attributed to discretization or POD error.

The diagnostic directories are `d4a-mesh12-map1-pin-diagnostic-20260926` (23 sealed results) and
`d4a-mesh12-map1-current-diagnostic-20260926` (19); input identity verification passed before and after reading.
The final observation/accuracy acceptance was not launched by bypassing NOT_MET.

The existing axial log also gives SPOGBAL GLOBAL=4.55231e-7, MAX-GROUP=2.99846e-3,
GALERKIN-MAX=8.54206e-7 (at log print precision). These are not the three outer-iteration residuals.
A read-only source check confirms that SPOGBAL reads REAL32 copies of `FLUX`, `K-EFFECTIVE` and `RADIAL-OP`
and then accumulates in REAL64; it does not read the corresponding authoritative REAL64 records. GLOBAL is moreover
a ratio after summing signed residuals across groups, so it cannot be interpreted as every group and every region reaching that magnitude.
The maximum group ratio is in group 362, whose weight is only 6.98839e-13; conversely, the maximum ratio alone cannot be used
to assert the overall physical error. This diagnostic does not modify the solution or set an acceptance threshold, and cannot pass as an independent REAL64
equation acceptance or a complete 3D neutron conservation verification. The inspected `src/SPOGBAL.f90` is bitwise identical to the repair commit
`cf469c8`; no source code or active program was modified.

## Next step

The minimal advance is to use this CLOSED/1 as-is as the parent state and run one more Picard map with the same settings, comparing the three defects,
without changing rank, alpha, closure, mesh or gates. The recommended single budget remains 32400/600/120 seconds,
no retry, no automatic third map. When the report was first issued this was not yet authorized; the user subsequently approved it independently,
and the second map started at 2026-09-26 02:27; for current status see the
[handoff record](d4a_final_validation_handoff.md). The no-transport continuation pre-check passed.
Mesh/angular-order/POD error, cold/warm-start reproducibility and the final CE accuracy acceptance remain incomplete; this is not an IRENA full-core validation.
