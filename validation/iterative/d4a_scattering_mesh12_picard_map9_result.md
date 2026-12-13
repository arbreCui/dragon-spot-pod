# Repaired D4-A: ninth 12-cell pure Picard map (2026-09-29)

**CLOSED/9 independently reviewed, VALID_MET: the original three-term simultaneous convergence gate is satisfied for the first time.**
Started 2026-09-28 21:23:56 Beijing time, completed 09-29 01:33:41;
elapsed 14984.975 seconds (4 h 9 min 45 s); managed session 36881 exited normally with 0.
Only the single approved map was executed: no retry, no tenth map started, no compilation or CE rerun.
Rank 2, alpha=1, the three physical zones/12 numerical cells, closure and the original thresholds are unchanged; no empirical parameters.

| Defect | Eighth map | Ninth map | Original gate |
| --- | --- | --- | --- |
| Rrho | 5.658711610401213e-9 | 2.911941199279511e-8 | <=5e-7, PASS |
| Rleak | 1.073954315039271e-6 | 2.983181149657277e-7 | <=5e-7, PASS |
| Ra | 9.049971157417880e-7 | 3.641792978141430e-7 | <=5e-7, PASS |

Rrho increased 5.146-fold in this step but still meets the gate; Rleak and Ra decreased by 72.22% and 59.76% respectively.
A monotonic decrease of all three is not claimed. k64=1.2847437576547476.
Dleak=4.5877074600179923e-10 and representation=7.9015247115357793e-8
are still non-gating diagnostics and do not replace the original criterion.

## Independent review

- The 48 result files/links have exact coverage with no duplicates; the nine identity pins and all result, input, parent-state,
  genesis, control preparation and runtime manifests were verified before and after the checks.
- The original checker (--continued) and gate were replayed only in the new review directory; byte-identical to the sealed logs.
  B2J CLOSED/8→PROJECTED/9, wrong-epoch rejection and B2W CLOSED/9 were all verified.
- The actual linear terminals of the three planes are 14/14/13, all GROUPS=0; radial production admission passed.
  The complete radial EEXT/EUNK/EINR were not printed, and it is not claimed that these norms were recomputed independently.
- Axial IEXTF=2, ITERF=1, EEXT=1.16290046e-8, EUNK=EINR=1.27799791e-6,
  satisfying the original inner 2e-6. The radial/axial actual completion and normal end records are each unique.
- The provenance chain of all nine maps, the independent replay and FINAL-RESIDUALS all PASS; the overall output acceptance still exits 1,
  with FINAL-K-POWER as the only refused item: the sealed final k/normalized fission production rate output of this map is still missing.
- A full process census of 1121 non-empty lines, untruncated, shows that this map's PID/PPID/PGID have exited.
  Dragon 4915 of another process group is still running and was not touched; it is not claimed that there is no Dragon on the machine.
- Monitoring is paused and confirmed by readback. The original controller PENDING state, run evidence and parent-state review artifacts are all retained.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map9-20260928`.
Result manifest: `644a99cc7832fbcb9b1efa9b75b56b8cbf9fb430c1b07d245833c79c940ce16c`.
REVIEW: `validation/artifacts/d4a-scattering-mesh12-picard-map9-review-20260929`.
9-entry review manifest: `f5c45c68c215f1ea6d3304de74a4569a0d8885d29b257ddf7f575df9af32d6f3`.

## Significance and shortest next step

The coupled iteration of the current discrete model has reached the original convergence criterion; this is not a pass of final accuracy or of IRENA full-core validation.
The reactivity difference of the saved k relative to the existing CE is about **−1095.56180 pcm**, still beyond the established
500+3σ range of about 558.65 pcm. The pin/current/leakage of this map were not re-extracted; the latest complete leakage diagnostic
still belongs only to the sixth map (about +1.496 percentage points). Mesh/angular-order/POD, cold/warm reproducibility and the negative angular-flux/
end-face sign warning are still not closed.

The next step should use the existing no-transport extractor to extract and seal the final output from CLOSED/9, then compare against the existing CE
on the same basis, and then localize the accuracy difference; a tenth map should not be launched automatically just to keep iterating.
The monitoring authorization for this run has been fully executed; neither the above extraction nor any new solve was started.
