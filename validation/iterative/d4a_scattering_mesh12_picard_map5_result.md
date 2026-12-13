# Repaired D4-A: fifth 12-cell pure Picard map (2026-09-27)

**CLOSED/5 independently reviewed, VALID_NOT_MET; not a calculation failure, and not yet a fixed point.**
The single user-approved calculation started at 16:55:29 Beijing time and completed at 21:01:11, elapsed
14742.366 seconds (4 h 5 min 42 s); managed session 58700 exited normally with 0.
It kept 32400 s radial, 600 s axial and 120 s shared post-processing, 33120 s in total; no retry
or automatic sixth map. Rank 2, alpha=1, the three physical zones/12 cells and the original gates are all unchanged.

| Outer-iteration defect | Fourth map | Fifth map | Decrease |
| --- | --- | --- | --- |
| Rrho | 5.693831486230927e-5 | 1.194258448256047e-5 | 79.03% |
| Rleak | 3.725265233790747e-4 | 5.498443407289747e-5 | 85.24% |
| Ra | 1.849382991443614e-4 | 6.048916517853165e-5 | 67.29% |

The original gate is still all three simultaneously <=5e-7; the fifth map is 23.89, 109.97 and 120.98 times the gate, respectively.
k64=1.2847435747721441. Consecutive decreases are favourable evidence, not a guarantee of final convergence.
Dleak=8.456293260723433e-8 and representation=9.691390483476049e-8
are both non-gating diagnostics and cannot replace the three-term AND criterion.

## Independent verification

- The 48-entry result manifest exactly covers files and symlinks, with no duplicates or omissions; parent inputs, inputs/outputs,
  the actual and prepared runtime, the control preparation manifest, the previous four maps and the genesis seal passed before and after.
- The checker was replayed with `--continued` and the gate was replayed independently; the new logs are byte-identical to the original logs;
  full-chain provenance/replay of all five maps passed, and final acceptance correctly refused due to NOT_MET (exit 1).
- B2J CLOSED/4→PROJECTED/5 and the wrong-epoch rejection passed; B2W CLOSE PASS STATUS=2, CLOSED/5.
- The linear-solve BEGIN/END/zero-group terminal counts of the three radial planes are 14/14/13, and the original production admission passed.
  The complete final radial EEXT/EUNK/EINR were not printed and not independently recomputed; the linear terminals are not passed off as that evidence.
- Actual axial termination IEXTF=5, ITERF=1, EUNK-VALID=1, STATE=1:
  EEXT=2.90298761e-7, EUNK=EINR=1.54199418e-6, all passing the original 2e-6 inner gate.
- One normal end record and actual completion record each for radial/axial. Tracked PIDs/PGIDs are all gone, and a complete
  1064-line OS census showed no Dragon; no signal was sent. The read-only continuation pre-check passed without creating new output.
- Monitoring for this map is paused, confirmed by reading back the configuration. The original controller state still retains
  PENDING_INDEPENDENT_REVIEW; the independent conclusion is stored separately and does not overwrite the original record.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map5-20260927`.
Result manifest hash: `75c1167c5c618099f81664be90209680d89274370491cd52a16d8d7c7398f622`.
Independent review: `validation/artifacts/d4a-scattering-mesh12-picard-map5-review-20260927`.
10-entry review manifest hash: `f7265ba9d074333c16d02fd797bfec8a0a5c86352af017afa9754abc4cbb9fc9`.

## Short saved-state analysis (no new solve)

Reused the existing read-only reader, with no compilation, transport or CE rerun; the original fifth-map, parent-state, runtime,
reader and CE manifests are unchanged before and after. The nine exact binary-fraction division rounding-bound checks and
the independent recomputation of the 651 pin-zone differences all passed, with no renormalization, clipping or new error gate.

- k reactivity difference vs the frozen CE **−1095.57288 pcm**, versus −1094.37862 pcm for the fourth map.
- Descriptive relative difference of the normalized nu-fission shares: max **2.04798%**, RMS **0.90527%**;
  the fourth map was 2.04565% and 0.90485%, respectively. Without the share covariance, no statistical-significance judgement is made.
- Source-normalized net leakage kL/F=0.07726377086370986, CE=0.062301665075948254,
  a difference of **+1.49621058 percentage points**, only 0.00037604 percentage points less than the fourth map.
- All 1110 saved leakage entries agree bitwise and the 740 coplanar currents agree; scalar non-positive terms and negative denominators are both zero.
  There are still 1642 negative end-face terms (bottom 1284, top 358) and 3 negative zone-group divergences;
  all are retained, and the sign warning cannot be lifted automatically because the negative-term integral is small.

Flux comes from the REAL32 scalar mirror, while accumulation and currents are REAL64; nu-fission is not thermal power.
These NOT_MET saved-state results do not separate mesh, angular-order, energy-group or POD error, do not prove that continuing
Picard will eliminate the accuracy bias, and are not an independent 3D reaction balance or final accuracy acceptance.

Evidence manifests:

- `validation/artifacts/d4a-mesh12-map5-pin-diagnostic-20260927`, 23 entries, hash
  `5a06d5582ed6f660695cf172488441c236354a3a6b1a7a540e21fb67b22009ba`.
- `validation/artifacts/d4a-mesh12-map5-current-diagnostic-20260927`, 19 entries, hash
  `81a978e2fb630f544db107eda30c9b095dce7d852370739ee36c6ad0fbf3cd5e`.

## Next step and limits

A sixth map with the same settings was later separately approved and started at 2026-09-27 22:57:58 Beijing time, with a single budget of
32400/600/120 seconds and an overall deadline of Sep 28 08:09:58; no retry, no automatic seventh map.
For its progress see the [current handoff](d4a_final_validation_handoff.md). This step involved no compilation, CE rerun,
closure change or empirical parameters, and convergence was not claimed on the basis of a small Dleak.

Final accuracy, mesh/angular-order/POD error, cold/warm reproducibility and the negative angular-flux/end-face sign warning remain open.
The fifth-map CE comparison above is only a saved-state diagnostic and cannot replace the final fixed-point accuracy acceptance.
The existing CE nu-fission cannot be relabelled as a direct flux or thermal power validation. The D4 assembly is not the IRENA full core.
See the [full acceptance matrix](d4a_corrected_acceptance_matrix.md).
