# Repaired D4-A: eighth 12-cell pure Picard map (2026-09-28)

**CLOSED/8 independently reviewed, VALID_NOT_MET; this map completed normally but has not yet reached simultaneous convergence of all three terms.**
Started 14:56:15 Beijing time, completed 19:02:56, elapsed 14801.073 seconds (4 h 6 min 41 s).
Managed session 71078 exited normally with 0; the budget was still 32400 s radial, 600 s axial, 120 s post-processing,
33120 seconds in total. No retry, automatic ninth map, compilation or CE rerun; rank 2, alpha=1,
the three physical zones/12 numerical cells, closure and all thresholds remain unchanged.

| Outer-iteration defect | Seventh map | Eighth map | Change in this map |
| --- | --- | --- | --- |
| Rrho | 6.082921861771951e-7 | 5.658711610401213e-9 | decreased 99.07%, meets gate |
| Rleak | 2.908499933596241e-6 | 1.073954315039271e-6 | decreased 63.08%, does not meet gate |
| Ra | 5.467138747419887e-6 | 9.049971157417880e-7 | decreased 83.45%, does not meet gate |

The original criterion is still all three simultaneously <=5e-7; they are currently 0.0113, 2.1479 and 1.8100 times the gate, respectively.
k64=1.2847437095912226. Dleak=1.6515886818975825e-9 and
representation=9.3047219348143736e-8 are both non-gating diagnostics and cannot replace the three-term criterion.
All three decreased in this map; this does not mean convergence has been reached, nor does it guarantee that the next map will pass.

## Independent review

- The 48 result files/links have exact coverage with no duplicates; the nine independent identity pins, all inputs, parent state,
  genesis, control preparation and runtime manifests were verified before and after the checks.
- The original checker (`--continued`) and gate were replayed only in the new review directory; byte-identical to the original logs.
  B2J CLOSED/7→PROJECTED/8, wrong-epoch rejection and B2W CLOSED/8 were all verified.
- The actual numbers of linear terminals of the three planes are 14/14/13, all GROUPS=0; the original radial production admission passed.
  The complete radial EEXT/EUNK/EINR were not printed, and it is not claimed that these norms were recomputed independently.
- Actual axial termination IEXTF=2, ITERF=1; EEXT=6.64676941e-9,
  EUNK=EINR=1.79750334e-6, all satisfying the original inner 2e-6 gate.
- The provenance chain of all eight maps and the independent log replay passed; final acceptance correctly refused NOT_MET. The next-parent pre-check passed,
  creating no output and running no solve. A complete 1107-line process census showed no Dragon or PID/PPID/PGID of this map.
- Monitoring was paused via the app and confirmed by readback; the original controller PENDING state and sealed evidence are unchanged.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map8-20260928`;
result manifest SHA-256: `20337979601e98312f7882360cb196908d8752cfbab374aebe4f3562d74399e7`.
REVIEW: `validation/artifacts/d4a-scattering-mesh12-picard-map8-review-20260928`;
10-entry review manifest SHA-256: `c303dd812e71cda511c58542350efac35830b1255e44cc1b02b7f608d70caa53`.

## Accuracy and next-step limits

The reactivity difference of this map's saved k relative to the existing CE is about −1095.56471 pcm, almost unchanged from the seventh map;
this is not an accuracy pass. This map did not re-extract pin/leakage diagnostics; the latest complete leakage difference still comes from the sixth map,
about +1.496 percentage points, and cannot be relabelled as eighth-map data. Mesh, angular-order and POD error, cold/warm reproducibility and
the negative angular-flux/end-face sign issue still cannot be validated by residual decrease; the D4 assembly is not the IRENA full core.

The authorization for this map has been fully executed. If a ninth map is to continue, a single-map budget must be explicitly approved separately; no automatic continuation.

The user later separately approved the ninth map, which started at 2026-09-28 21:23:56; for its status see the
[current handoff](d4a_final_validation_handoff.md). This does not change the sealed NOT_MET conclusion of this map.
