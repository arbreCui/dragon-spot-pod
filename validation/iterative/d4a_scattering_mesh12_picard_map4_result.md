# Repaired D4-A: fourth 12-cell pure Picard map

Independent conclusion of 2026-09-27: **CLOSED/4, VALID_NOT_MET**. This is a valid and replayable
fourth-map result, not a coupled fixed point, a final accuracy pass, or an IRENA full-core validation.

## Measured results

`k64 = 1.2847632870991244`. All three must simultaneously satisfy the original `<=5e-7` gate:

| Defect | Third map | Fourth map | Decrease vs third map | Result |
|---|---:|---:|---:|---|
| Rrho | 2.0122073485906444e-4 | 5.6938314862309269e-5 | 71.70% | NOT_MET |
| Rleak | 1.8442580747878021e-3 | 3.7252652337907465e-4 | 79.80% | NOT_MET |
| Ra | 5.7209007513588637e-4 | 1.8493829914436143e-4 | 67.67% | NOT_MET |

The fourth map is still 113.88, 745.05 and 369.88 times the gate, respectively. Consecutive decreases support continued observation of
the original Picard route, but do not constitute a convergence guarantee. `Dleak=5.7300201843036788e-7` and
representation `8.7076287500278994e-8` are non-gating diagnostics and do not replace the three-defect AND.

## Run and independent verification

- The user separately approved a single 32400/600/120-second run, 33120 seconds in total; no retry, no automatic fifth map.
- Started 01:08:47.255683 Beijing time, ended 05:13:37.363465; managed session 4949
  exited normally with 0, total elapsed 14690.031 seconds (4 h 4 min 50 s).
- B2J: CLOSED/3→PROJECTED/4; the wrong-epoch negative case was rejected with empty output.
- The linear-solve BEGIN/END/zero-group terminals of the three radial planes correspond one to one, with counts 14/14/13;
  the R64 return state passed the original production admission. The log does not print the complete final radial EEXT/EUNK/EINR;
  these norms were not recomputed independently here, and the linear terminals are not passed off as complete radial termination evidence.
- Actual axial termination: IEXTF=7, ITERF=1, EUNK-VALID=1, STATE=1;
  EEXT=3.10544658e-7, EUNK=EINR=1.78242695e-6, satisfying the original inner gate of 2e-6.
- B2W: CLOSE PASS STATUS=2, CLOSED/4; one normal end record each for radial/axial.
- The 48-entry result manifest exactly covers the actual files, with no duplicates or omissions; the 12 parent-input, 8 input,
  6 output entries, the actual and prepared runtime, the 8-entry control preparation manifest and the parent/genesis manifests passed before and after.
- The new logs of the `--continued` independent checker and gate are byte-identical to the original logs; full-chain
  provenance/replay of all four maps passed, and final acceptance correctly refused due to NOT_MET (exit 1).
- The read-only continuation pre-check passed without creating output or invoking transport. Tracked PIDs/process groups are gone;
  a complete, untruncated 1051-line OS process census showed no Dragon or tracked-chain match. No process signal was sent.
- Monitoring for this map is paused; the original controller logs/status and all sealed evidence were not overwritten.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map4-20260927`.
SHA-256 of its `result.sha256`:
`33e2e5a077f92c38be5185ec9171a9fecd0f0ace0cda56375a3d4cac034b47ef`.
New review directory: `validation/artifacts/d4a-scattering-mesh12-picard-map4-review-20260927`.
SHA-256 of its 10-entry review manifest `result.sha256`:
`6229e0eeaf562ff1095a487c7748b2d1918d914c4385f22f990a6adfa678ab6c`.

## Physical comparison of the saved state (added after 16:06, no new solve)

Reused the sealed read-only reader, with no compilation, transport call or CE rerun. The nu-fission distribution comparison of the 651 pin-zones
is complete; the nine division rounding-bound checks computed with exact binary floating-point fractions
and the independent recomputation of the 651 differences all passed. The original map, parent state, runtime, reader and CE seals are unchanged.

- Descriptive pin-zone distribution relative difference vs CE: max **2.04565%**, RMS **0.90485%**;
  the third map was 2.05402% and 0.90653%, respectively. The largest absolute global-share difference is
  3.844096822733147e-5 (physical zone 2, zero-based pin 16). No normalization patch or clipping.
- The reactivity difference between the current k and the frozen CE is **−1094.37862 pcm**, versus −1100.07246 pcm for the third map.
  This is still a NOT_MET saved-state diagnostic, not a fixed-point error or a final accuracy acceptance.
- Source-normalized net axial leakage `kL/F=0.07726753130081454`, CE is
  0.062301665075948254: a difference of **+1.49658662 percentage points**, an increase of
  0.00141628 percentage points over the third map. The leakage bias did not decrease in step with the iteration defects.
- All 1110 saved leakage entries agree bitwise and the 740 coplanar currents agree; scalar non-positive terms and negative denominators are both zero,
  but there are 1642 negative end-face terms (bottom 1284, top 358) and 3 negative zone-group divergences.
  Negative terms keep their original values; the small share of their integral cannot be used to automatically lift the sign warning.

These results still do not separate POD, spatial, angular, energy-group or other error sources, nor do they prove that more
Picard iterations will eliminate the bias relative to CE. nu-fission is not thermal power; the current F and distribution come from
the REAL32 scalar-flux mirror with REAL64 accumulation, and currents are REAL64; the CE normalized-share covariance is missing,
so no distribution statistical significance or final accuracy PASS is claimed.

Evidence directories and manifest hashes:

- `validation/artifacts/d4a-mesh12-map4-pin-diagnostic-20260927`, 23 entries:
  `d83429a202d0307931a708a327652e1ea7cb3244a4fba95900fd61faaec38e94`.
- `validation/artifacts/d4a-mesh12-map4-current-diagnostic-20260927`, 19 entries:
  `edf19ab6e156e88942b8e2b70004b511921efeb6bea0a1738fecb2580c196a6b`.

## Next step and limits

The fifth map was later separately approved and completed, still NOT_MET; see the [fifth-map result](d4a_scattering_mesh12_picard_map5_result.md).
Its budget was a single 32400/600/120-second run, no retry, no automatic sixth map. Passing a pre-check is not authorization to compute.
This step involved no compilation or CE rerun and no change to rank 2, alpha=1, the three physical zones/12 numerical cells,
scattering, closure or any gate, and introduced no empirical parameters.

Final k/distribution accuracy, mesh/angular-order/POD error, cold/warm reproducibility and the known angular-flux/end-face sign
warning still need to be resolved. The existing CE has only a nu-fission tally and cannot be relabelled as a direct flux or thermal power
validation. The deliverable scope remains the [full acceptance matrix](d4a_corrected_acceptance_matrix.md).
