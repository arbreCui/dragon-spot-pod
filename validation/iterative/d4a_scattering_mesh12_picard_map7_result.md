# Repaired D4-A: seventh 12-cell pure Picard map (2026-09-28)

**CLOSED/7 independently reviewed, VALID_NOT_MET; this map completed normally but has not yet converged.**
This separately approved map started at 03:43:21 Beijing time and completed at 07:53:17,
elapsed 14995.955 seconds (4 h 9 min 56 s); managed session 58018 exited normally with 0.
The original budget was 32400/600/120 seconds, 33120 seconds in total. No retry or eighth-map calculation;
rank 2, alpha=1, the three physical zones/12 cells, the physical closure and all thresholds are unchanged.

| Outer-iteration defect | Sixth map | Seventh map | Change |
| --- | --- | --- | --- |
| Rrho | 5.209529720939798e-7 | 6.082921861771951e-7 | increased 16.77% |
| Rleak | 1.638438526014234e-5 | 2.908499933596241e-6 | decreased 82.25% |
| Ra | 1.960052329027657e-5 | 5.467138747419887e-6 | decreased 72.11% |

The original criterion is still all three simultaneously <=5e-7; they are currently 1.217, 5.817 and 10.934 times the gate, respectively.
k64=1.2847437189313020. Dleak=4.472870500631804e-9 and
representation=7.478551775772371e-8 are both non-gating diagnostics and cannot replace the original three-term criterion.
The leakage and flux defects keep shrinking markedly, but Rrho is not monotonic; it cannot be claimed that all three decreased or that the next map will converge.

## Independent review

- The 48-entry result manifest has exact coverage, with no duplicates or omissions; the nine authoritative identities, parent inputs, inputs/outputs,
  actual/prepared runtime, control preparation, the previous six maps and the genesis manifest all passed before/after verification.
- The original checker was replayed with `--continued` and the gate was replayed; both new logs are byte-identical to the original logs.
  The provenance chain/replay of all seven maps passed; final acceptance correctly refused due to NOT_MET (exit 1).
- B2J CLOSED/6→PROJECTED/7 and the wrong-epoch rejection passed; B2W CLOSE PASS STATUS=2,
  CLOSED/7; original radial production admission STATUS=3.
- The 14/14/13 linear solves of the three radial planes all ended completely, with zero unconverged groups at the real terminals;
  the maximum linear terminal residuals are 9.99934e-14, 9.99254e-14 and 9.99649e-14 respectively.
  The complete final radial EEXT/EUNK/EINR were not printed and not independently recomputed; the linear terminals are not passed off as them.
- Actual axial termination IEXTF=4, ITERF=1, EUNK-VALID=1, STATE=1:
  EEXT=7.45480517e-9, EUNK=EINR=1.42217303e-6, passing the original 2e-6 inner gate.
- One actual completion and normal end record each for radial/axial; CPU 14954 and 3 seconds respectively.
  A complete 1117-line OS census showed no Dragon or tracked PID/PPID/PGID; no signal was sent.
- The no-transport continuation pre-check passed without creating next-map output. Monitoring was paused via the app and confirmed by reading back the configuration.
  The original controller PENDING_INDEPENDENT_REVIEW state and the sealed evidence were not overwritten.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map7-20260928`.
Result manifest hash: `7a872842564406ad138d11448d06394be10c3568a0084a96fa8e5ba15dcdc498`.
Independent review: `validation/artifacts/d4a-scattering-mesh12-picard-map7-review-20260928`.
10-entry review manifest hash: `2906000e554e432cd635d987626945683e4897bdb8f6955a38ebfdc22ddf50e9`.

## Next step and limits

The next minimal calculation is still an eighth map with the same settings, to test whether the leakage/flux defects keep shrinking and whether
Rrho can enter the original gate at the same time. No new accelerator, empirical parameter, threshold or certification mechanism is added.
The user then separately approved one 32400/600/120-second run, 33120 seconds in total; the eighth map started at
2026-09-28 14:56:15 Beijing time, no retry, no automatic ninth map. See the [current handoff](d4a_final_validation_handoff.md).
Recent maps each took about 4 hours in practice; neither the duration of the next map nor reaching MET can be guaranteed. This document is not a launch authorization.

This map did not redo the full pin/current diagnostics or CE calculation; the sixth-map saved-state values of about −1096 pcm
and leakage +1.496 percentage points remain the most recent complete accuracy diagnostic and must not be relabelled as a complete seventh-map accuracy result.
A subsequent read-only summary directly subtracted the frozen CE k from this map's sealed k: reactivity difference
−1095.56415 pcm, a change of +0.06083 pcm relative to the sixth map; still well beyond the original 558.65111 pcm
comparison budget. Cumulative wall clock for the seven maps is 29.073 hours, excluding snapshots/genesis/early trials.
These are arithmetic diagnostics of saved values, not a final accuracy acceptance; the pin/leakage comparison for this map is explicitly left as not evaluated.
See the [reproducible summary](../d4_reference/d4a_evidence_report.md).
Even if a later map is MET, the independent CE, mesh/angular-order/POD error, cold/warm reproducibility and the negative angular-flux/
end-face sign warning must still be checked. Fixed-point convergence does not guarantee elimination of the accuracy bias; the D4 assembly is not the IRENA full core.
See the [full acceptance matrix](d4a_corrected_acceptance_matrix.md).
