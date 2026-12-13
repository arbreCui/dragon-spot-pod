# D4-A short axial-mesh diagnostic with a fixed radial response (2026-09-23)

Result: **the original-mesh baseline passed; the 6-cell case stopped at the pre-declared 30 s cap, and the 12-cell case was not started.**
This run gives no mesh-convergence conclusion, no new coupled fixed point, and no SPOT–CE accuracy PASS.

## Fixed items and minimal changes

Inputs were copied read-only from the corrected map 8 portable `candidate_radial.xsm`,
`basis_reference.xsm`, `initial_axial_macrolib.xsm` and `candidate_system.xsm`.
Fixed: rank 2, radial response and cross sections, three 50 cm temperature zones, 150 cm total height, vacuum at both ends,
SN8/constant diamond/SCAT3. Only the axial cell counts 3, 6 and 12 were pre-declared; nothing was tuned against CE.
Each case was generated naturally by a new GEO→SPOT→ASM FIXB→FLU, without modifying the sealed header.
All cold start, EXTE 500, EXTE/UNKT/THER all 2e-6, REBA OFF, ACCE 3 3.
No SPOLEAK, radial feedback, relaxation or empirical coefficients.

The candidate program only links the modified SPOASM separately ahead of the existing static library. No make was invoked,
the main library was not modified, and the running canonical Dragon was not replaced. Before and after the experiment, the SHAs of
canonical, the build inputs, the four original XSMs and their copies were checked and matched.

## Actual execution

| case | k64 | wall clock | conclusion |
|---|---:|---:|---|
| canonical, 3 cells | 1.2721209124951036 | 23.83 s | completed |
| candidate, 3 cells | 1.2721209124951036 | 25.05 s | completed, k64 and three-zone rates identical |
| candidate, 6 cells | no valid result | 30 s cap | stopped, no retry |
| candidate, 12 cells | none | not started | no result may be inferred |

The globally normalized ν-fission shares of the three temperature zones in both 3-cell cases are identically
`0.259753302, 0.484196691, 0.256050007`. This is the existing REAL32 mirror observable of SPORATE
and its print precision, not a claim that the whole FLUX64 field is bitwise identical.
Actual termination of the original-mesh cold solve: outer iteration 13, EEXT=3.21947690e-10,
EUNK=EINR=1.72943430e-6, all completed under the original solver gates.

An independent read-only checker compared, for each completed case, the 13 radial records over all 370 groups element by element:
NREG2D, NSNAP, POD-NMODE, VOL2D, POD-BASIS, POD-COEFF, RADIAL-OP,
RADIAL-OP64, POD-SIGMA, POD-REC-ERR, POD-ORTHO, DRAGON-TXSC,
DRAGON-S0XSC; all are bitwise identical to the original map 8 system. The new track's MAT1D/VOL1D
and the k64/state-k consistency checks also passed. This pass cannot be extended to the unfinished 6/12-cell cases.

Original map 8 warm-start k=1.2721230284653975; the reactivity difference of this run's 3-cell cold start with the same radial input
relative to it is `1e5*(1/k_warm - 1/k_cold)=-0.1307531197 pcm`.
This is a measurement of the cold/warm-start difference in this run, not an upper bound on residual iteration error; the termination gates were not changed.
It cannot explain the earlier transient total SPOT–CE difference of about −1868 pcm.

## Scope and follow-up

This run only rules out "the FIXB interface fix changed the original-mesh k/radial package" and a large cold/warm-start
k difference in this run. **Whether axial refinement improves accuracy is still unanswered.** The 6-cell case timed out inside FLU and exported no
new axial state; the normal main Picard process is unaffected, and the existing maps 9–12 budget remains unchanged.
This diagnostic must not be relaunched automatically, and the preset cap must not be treated as physical non-convergence. If a later independent mesh experiment
with an explicit budget is needed, this failed state should be preserved, without reusing partial results or changing physical gates.

Entry points: [run_d4a_axial_mesh_probe.py](run_d4a_axial_mesh_probe.py),
[deck](d4a_axial_mesh_probe.x2m), [read-only checker](check_d4a_axial_mesh_probe.f90).
Run directory: `validation/artifacts/d4a-frozen-radial-axial-mesh-probe-20260923`.
`results.json` contains only the two completed 3-cell cases; `experiment_status.json` states explicitly that the whole
mesh experiment is incomplete. This directory is not a production map, parent, or final acceptance input.

A development pre-check once raised a KeyError because of the `./` path prefix in the manifest; at that time no output directory had been created,
nothing compiled and no solve started. After fixing path normalization the single experiment above was executed; it is not a transport retry.
