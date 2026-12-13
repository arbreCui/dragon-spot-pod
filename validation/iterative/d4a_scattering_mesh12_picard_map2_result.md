# Repaired D4-A: 12-cell second Picard map completed (2026-09-26)

Conclusion: **CLOSED/2, result independently reviewed and passed, VALID_NOT_MET**. All three outer-iteration defects decreased,
but have not yet reached the original gate. The physical closure, rank 2, alpha=1, mesh, cross sections and all tolerances are unchanged.

## Result of this map

Started 2026-09-26 02:27:05.873440 Beijing time, completed 06:32:28.021478;
the controller recorded 14722.078 seconds (4 h 5 min 22 s); managed session 43864 returned exit 0.
The original single-run budget was 32400/600/120 seconds, 33120 seconds in total; no retry, no third map.

| Outer-iteration metric | First map | Second map | Decrease relative to first map |
| --- | ---: | ---: | ---: |
| Rrho | 2.0433254444215398e-3 | 6.3976308164026552e-4 | 68.69% |
| Rleak | 1.1369114295350319e-1 | 1.4951802968240908e-2 | 86.85% |
| Ra | 7.1951290255665157e-3 | 1.7680784094064076e-3 | 75.43% |

The original AND gate is still all three <=5e-7; **none of the three passed in this map**. k64=1.2850014862263228.
With only one ratio between adjacent maps, convergence cannot be guaranteed, an asymptotic rate cannot be fitted, and the number of remaining maps cannot be promised.
Neither the old 3-cell chain nor the old defective maps 1–11 were mixed into the comparison.

The radial planes completed in order 1→2→3; the numbers of linear sub-solves per plane are 14/14/12, all with paired
BEGIN/END and GROUPS=0 termination. The original radial admission passed, but the log does not print the complete
EEXT/EUNK/EINR of each plane, and sub-solve residuals or status codes were not treated as an independent numerical recomputation of these quantities.
The axial log explicitly prints EEXT=3.05293236e-7, EUNK=EINR=1.56423794e-6, satisfying the original 2e-6
inner gate; IEXTF=8, ITERF=1, EUNK-VALID=1, STATE=1.

## Independent review and evidence limits

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map2-20260926`.
Result manifest SHA-256: `f9df698dcedba06db69501e490e550053392d05f0a1b4bb6fee1f13142e5f5a4`.

Review directory: `validation/artifacts/d4a-scattering-mesh12-picard-map2-review-20260926`.
The 48 result entries (no duplicate paths, complete coverage), 12 parent-input entries, 8 input entries, 6 output entries,
two 11-entry runtime manifests, all manifests of the parent map 1, the 29 bootstrap results/15 inputs,
and the 8 CONTROL preparation records were all verified before and after the replay.
The checker used `--continued`; the new checker and gate logs are byte-identical to the originals.
B2J CLOSED/1→PROJECTED/2, wrong-epoch rejection, radial admission and B2W CLOSED/2 records are consistent.
The full-chain provenance/replay of both maps passed, and the final acceptance correctly refused due to NOT_MET; the no-transport
continuation pre-check of CLOSED/2 passed without creating a calculation directory. All new logs were saved separately, without overwriting the controller or original evidence.

The process audit has an explicit limitation: from 03:34 the sandbox refused `ps`, so the final
process tree could not be re-checked independently. Managed-session exit 0, the normal termination log and the controller completion status were all actually obtained, but
it is not claimed that a final OS process-tree cleanup check was completed. Automatic monitoring was paused because of this permission issue and remains PAUSED.
No signal was sent to old PIDs and no calculation was restarted.

No recompilation, re-solve, CE rerun, or change of empirical parameters or thresholds. This step only re-verified the result;
the negative angular-flux/end-face sign warning of the first map's saved state is not lifted by it. k or diagnostics under NOT_MET
are not final accuracy results; mesh/angular-order/POD error and cold/warm reproducibility remain open, and this is still less an IRENA full-core validation.

## Read-only same-state diagnostics (completed during the third map)

Reusing the existing sealed reader, with no compilation, no solve and no CE rerun, the descriptive
ν-fission relative differences of the 651 pin-zones are: max 2.02936%, RMS 0.901710% (first map 2.11097%/0.917338%).
The nine exact rational rounding-bound checks and the independent recomputation of the 651 differences passed; this is not a new physical tolerance,
nor an acceptance of thermal power or scalar-flux accuracy. The distribution difference shrank slightly, but without a normalized CE covariance
these differences cannot be interpreted directly as pure deterministic error.

Same-state source-normalized leakage kL/F=0.0772945570232, 1.499289 percentage points higher than the existing CE;
the first map was 1.482537 percentage points. All 1110 leakage entries are rebuilt bitwise and the 740 coplanar entries are identical; there are still
1642 negative end-face terms, with all original signs retained. A small negative integral does not constitute a new acceptance criterion, and the sign warning is not lifted.
The k reactivity difference relative to CE is -1079.95038 pcm; these are all NOT_MET diagnostics, did not trigger the final observation
or accuracy acceptance, and did not change the running third map.

Evidence: `d4a-mesh12-map2-pin-diagnostic-20260926` and
`d4a-mesh12-map2-current-diagnostic-20260926`. All inputs/results, CE, the reader, and the
preparation/runtime/parent-input manifests of the active third map were verified unchanged before and after.

## Minimal next step (proposed, then separately approved; third map started)

Continue a third map with the same settings, using this CLOSED/2 as the parent state, to check whether the three defects keep decreasing; do not first add
an accelerator, empirical relaxation or a new closure. The recommendation is still a single 32400/600/120-second hard cap, no retry,
no automatic fourth map. When the report was first issued this was only a budget recommendation; the user then separately replied "OK" and
"continue", and the third map started at 2026-09-26 20:01:50; see the [handoff record](d4a_final_validation_handoff.md).
