# Repaired D4-A: sixth 12-cell pure Picard map (2026-09-28)

**CLOSED/6 independently reviewed, VALID_NOT_MET; not a run failure, and not yet a coupled fixed point.**
This separately approved map started at 2026-09-27 22:57:58 Beijing time and completed on September 28 at
03:00:54, elapsed 14576.428 seconds (4 h 2 min 56 s); managed session 44762
exited normally with 0. No retry, no seventh map started. The original budget was 32400/600/120 seconds, 33120 seconds in total;
rank 2, alpha=1, the three physical zones/12 cells, closure and thresholds are all unchanged.

| Outer-iteration defect | Fifth map | Sixth map | Decrease |
| --- | --- | --- | --- |
| Rrho | 1.194258448256047e-5 | 5.209529720939798e-7 | 95.64% |
| Rleak | 5.498443407289747e-5 | 1.638438526014234e-5 | 70.20% |
| Ra | 6.048916517853165e-5 | 1.960052329027657e-5 | 67.60% |

The original criterion is still all three simultaneously <=5e-7; they are currently 1.042, 32.77 and 39.20 times the gate, respectively.
k64=1.2847427149054287. Dleak=2.519691771505836e-8 and
representation=8.645122352822712e-8 are both non-gating diagnostics and cannot replace the three-defect criterion.
Consecutive decreases show that this stretch of iterations is approaching a fixed point; they are not a guarantee of later convergence or accuracy.

## Independent review

- The 48-entry result manifest has exact coverage, with no duplicates or omissions; the nine authoritative identities, parent inputs, inputs/outputs,
  actual/prepared runtime, control preparation, the previous five maps and the genesis manifest all passed before/after verification.
- The checker with `--continued` and the gate were replayed read-only; the new logs are byte-identical to the original logs.
  Full-chain provenance/replay of all six maps passed; final acceptance correctly refused due to NOT_MET (exit 1).
- B2J CLOSED/5→PROJECTED/6 and the wrong-epoch/empty-output negative case passed; B2W CLOSE PASS
  STATUS=2, CLOSED/6; original radial production admission STATUS=3.
- The 14/14/13 linear solves of the three radial planes all ended completely, with zero unconverged groups at the real terminals;
  the maximum linear terminal residuals are 9.99948e-14, 9.98700e-14 and 9.99919e-14 respectively.
  The complete final radial EEXT/EUNK/EINR were not printed and not independently recomputed; the linear terminals are not passed off as them.
- Actual axial termination IEXTF=5, ITERF=1, EUNK-VALID=1, STATE=1:
  EEXT=1.09956615e-7, EUNK=EINR=1.59509843e-6, passing the original 2e-6 inner gate.
- One actual completion and normal end record each for radial/axial; CPU 14535 and 5 seconds respectively.
  Tracked PIDs/PGIDs are all gone, and a complete 1067-line OS census showed no Dragon; no signal was sent.
- The no-transport continuation pre-check passed without creating next-map output. Monitoring was paused via the app and confirmed by readback.
  The original controller PENDING_INDEPENDENT_REVIEW state was not overwritten; the independent conclusion is stored separately.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map6-20260927`.
Result manifest hash: `77c3f6b33cc3d5ccfd72afcef9dc5eca4f3d58dbbe5a16d2ac7a71f2bae40d5b`.
Independent review: `validation/artifacts/d4a-scattering-mesh12-picard-map6-review-20260928`.
10-entry review manifest hash: `c96d7a39a946b8da9c377752c9af04e767b7c0f3c67f352832a116dcff34d488`.

## Short saved-state analysis (no new solve)

Reused the sealed reader and the fifth-map analysis entry point, changing only the sixth-map directory, parent state, epoch number and result identity;
no compilation, solve or CE rerun. Each of the two analyses completed before/after verification of the original state, parent state, runtime, reader and CE
manifests. The nine exact-rational division rounding-bound checks and the independent recomputation of the 651 differences all passed.

| Saved-state diagnostic | Fifth map | Sixth map |
| --- | --- | --- |
| k reactivity difference vs frozen CE | −1095.57288 pcm | −1095.62498 pcm |
| pin-zone nu-fission share max relative difference | 2.04798% | 2.04715% |
| RMS of the same relative difference | 0.90527% | 0.90509% |
| Source-normalized net leakage above CE | 1.49621058 percentage points | 1.49629309 percentage points |

Sixth-map kL/F=0.07726459601240246, CE=0.062301665075948254; the leakage difference increased by
0.00008251 percentage points relative to the fifth map. The nu-fission shares of the three physical zones are
0.26191243363068023 / 0.4816468728477982 / 0.2564406935215135,
summing to 0.9999999999999919, with no forced renormalization.

All 1110 saved leakage entries agree bitwise and the 740 coplanar currents agree; scalar non-positive terms and negative denominators are both zero.
There are still 1642 negative end-face terms (bottom 1284, top 358) and 3 negative zone-group divergences;
the absolute sum of the negative end-face integrals is 5.999895879020682e-9; all are retained, and the sign warning is not lifted because of their small magnitude.
Flux comes from the REAL32 mirror; reaction-rate accumulation and currents are REAL64. nu-fission is not thermal power;
without the normalized-share covariance, no statistical-significance or pin-power accuracy PASS is determined.

Conclusion: the iteration defects in this stretch keep decreasing, but the existing CE bias is almost unchanged. Continuing Picard serves to confirm
the fixed point; it cannot replace the mesh/angular-order/POD error checks, nor can it promise to eliminate that bias.
These are NOT_MET saved-state diagnostics, not an independent 3D reaction balance or final accuracy acceptance.

Evidence manifests:

- `validation/artifacts/d4a-mesh12-map6-pin-diagnostic-20260928`, 23 entries, hash
  `4df9f6985b4d1f53476d6b0a9afbe3c2ce85a02e4bedc53ef0c7e40220a8988d`.
- `validation/artifacts/d4a-mesh12-map6-current-diagnostic-20260928`, 19 entries, hash
  `a523fb38fcf6b4795ca16f37d6894ae0402ceb4156b1d0f44b42d6628fc465a8`.

## Next step and limits

A seventh map keeping the same settings was later separately approved and started at 2026-09-28 03:43:21 Beijing time;
a single 32400/600/120-second run, 33120 seconds in total, no retry, no automatic eighth map. For its progress see the
[current handoff](d4a_final_validation_handoff.md). No accelerator, empirical parameter or new certification layer was added.
This map still serves to test directly whether the residuals keep decreasing, with no promise that the next map will converge.

The sixth-map saved-state analysis above does not replace the final fixed-point accuracy acceptance.
Even if a later map is MET, the existing CE, mesh/angular-order/POD error, cold/warm reproducibility and the negative angular-flux/
end-face sign warning must still be checked; a decrease in residuals cannot be equated with elimination of the bias. Nothing was compiled, CE was not rerun and the original evidence was not modified.
The D4 assembly is not the IRENA full core. See the [full acceptance matrix](d4a_corrected_acceptance_matrix.md).
