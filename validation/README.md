# SPOT validation

The project validates a fixed-space, iterative 2D/1D + POD method on the
repaired D4-A component case and records the separate A1/B2/A3 engineering
trials. Passing software or Host checks does not establish physical accuracy.

## Current entry points

Use this table from the repository root. It distinguishes saved-evidence
checks from commands that compile or execute short native programs.

After the device-identity change observed on 2026-10-26, use the new
[current identity check](../runtime/a1b2a3/README.md#current-identity-bindings-2026-10-26)
for A1/B2/A3 file integrity. Historical Host checks below retain their original
identity contracts and may refuse this machine; their saved PASS receipts
describe the original runs. They are not current admission or replay commands.
The new check preserves the nine unresolved historical temporary-file gaps
and never executes a solver. A future engineering run requires a new PLAN,
resource accounting and admission; the upstream276 preparation is still unrun.

| Purpose | Entry | Execution and evidence scope |
| --- | --- | --- |
| Check current A1/B2/A3 identities and durable evidence | [Pinned read-only binding check](../runtime/a1b2a3/README.md#current-identity-bindings-2026-10-26) | Complete SHA and current identity check, exact preserved-directory inventory, 300 s / 512 MiB / one thread, process creation prohibited. Historical Host/scientific/transport admission remains false. |
| Check the restored environment | `sh script/spot-env.sh python3 -B script/check_spot_environment.py` | Imports Python dependencies; compiles/runs a tiny Fortran program, Dragon ECHO and a synthetic route contract in temporary storage. No transport solve. |
| Run active software regressions | `sh script/spot-env.sh make spot-fast` | Python tests plus short compiled/native component tests in temporary working directories. Requires the component build dependencies; not a read-only command or a physical-convergence test. |
| Run bounded upstream279 pure regressions | `sh script/spot-env.sh python3 -B validation/axial_material/run_a1b2a3_synthetic_memory.py` | Full 81-inner case + other 67 original tests + 21 equivalence/refusal checks. All 89 passed in 31.95047 s; conservative parent-plus-child peak 475.046875 MiB. Three sequential Python processes share 300 s and aggregate 512 MiB; no Host or transport execution. This replaces the old upstream279 and saved-reader entries inside spot-fast. |
| Inspect the October 24 upstream276 preparation | [Sixteen-stream preparation](../runtime/a1b2a3/README.md#upstream276-prepared-diagnostics-2026-10-24) | Static XSM and artificial logs exercised the diagnostics. The 19 builder, 12 Host and 31 reader checks and 1,281-test fast suite passed. For the latest actual trial, see the [November 1 JT60 result](../INPUTS_AND_RESULTS.md#a1b2a3-jt60). |
| Run upstream276 pure reader regressions | `sh script/spot-env.sh python3 -B validation/axial_material/run_a1b2a3_upstream276_tests.py` | Complete 81-inner input and all 31 cases; same-PID fixture/gap/rest interpreter phases share 300 seconds / 512 MiB / one thread. Fresh temporary output, no Host or transport. The old 89-test coverage remains in spot-fast. |
| Inspect retained D4 results | `sh script/spot-env.sh make spot-evidence` | Reads saved evidence and its consumed-file hashes; no compilation, native execution or transport. |
| Check the dedicated A1/B2/A3 build inputs | `sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py check` | Verifies the declared source closure; does not build or execute a solver. See the [source build guide](../runtime/a1b2a3/README.md). |
| Revalidate the rebuilt runtime, bindings and Host admission | [Read-only successor checks](../runtime/a1b2a3/README.md#read-only-successor-checks) | Rechecks the 2026-10-21 comparison, sealed binding and saved independent Host admission; no execution claim or native stage. |
| Revalidate the preceding axial donor-flow trial | [Saved donor-flow verification](../runtime/a1b2a3/README.md#donor-flow-diagnostics-2026-10-22) | Runs the complete read-only verifier with compact stdout, including all four diagnostic streams. A verification PASS preserves `STOPPED_NO_RETRY`; it is not axial convergence or scientific acceptance. |
| Revalidate the preceding upstream trial | [Saved upstream verification](../runtime/a1b2a3/README.md#upstream-diagnostics-2026-10-22) | One trial ran with an explicitly approved profile-only 2.25 GiB disk allowance and unchanged time/memory limits. It recorded 40 complete blocks/680 events, then stopped at the wall-time limit without a final axial solution. The complete read-only verifier passed and preserves `STOPPED_NO_RETRY`; it does not establish convergence. |
| Revalidate the preceding upstream306 trial | [Saved upstream306 verification](../runtime/a1b2a3/README.md#upstream306-diagnostics-2026-10-22) | One trial with a profile-only 2.375 GiB disk allowance recorded 32 complete blocks/736 events and stopped at the wall-time limit. It observes 304/305/306 supply and 310/311 feedback; attribution uses inner 31→32. The complete saved verifier returned `PASS_SAVED_UPSTREAM306_EVIDENCE`, preserving `STOPPED_NO_RETRY` and no final axial solution. Original time/memory and one-attempt limits remain unchanged. |
| Revalidate the preceding upstream303 trial | [Saved-only upstream303 recovery verification](../runtime/a1b2a3/README.md#upstream303-diagnostics-2026-10-22) | One trial with its own approved 2.375 GiB disk allowance recorded 40 blocks/920 events; attribution uses inner 39→40. The result is `STOPPED_NO_RETRY`, without a final axial solution. The original Host CLI exited 1 after saving the result because its generic 16 MiB metadata reader rejected it. A separate exact-file bounded loader preserves all original saved-verification checks and returned `PASS_SAVED_UPSTREAM303_EVIDENCE_RECOVERY`. Use the documented temporary-copy entry; do not replay the used run. |
| Revalidate the preceding upstream300 trial | [Upstream300 saved verification](../runtime/a1b2a3/README.md#upstream300-diagnostics-2026-10-23) | Its sole trial with a profile-only 2.5 GiB disk allowance saved 39 complete captures/897 events, then stopped at the original wall-time limit; CLI exit 2 and saved-result readback were normal. The complete pinned Host verifier returned `PASS_SAVED_UPSTREAM300_EVIDENCE`, preserving `STOPPED_NO_RETRY`. The helper verifies the full data and shortens only stdout. Original time/memory/thread/attempt limits and generic 16 MiB metadata bounds remain; only the two fixed RESULT files use the strict 32 MiB reader. |
| Inspect the October 23 upstream279 observation | [Saved evidence and limitations](../runtime/a1b2a3/README.md#upstream279-bounded-observation-2026-10-23) | One actual engineering run after explicit extra authorization reused ten inputs: 30 blocks / 690 events, original wall cap, 220.59375 MiB sampled RSS, round-only 3.125 GiB. STOPPED_NO_RETRY, no final axial field. 19 builder / 68 Host-reader tests, full fast suite and independent science passed. Three original Host checks exceeded 512 MiB. The explicit saved-memory repair passed on 2026-10-24 at 482.28125 MiB / 57.61999 s, preserving all original checks. First preclaim failure and all read-only refusals remain preserved. Do not replay the run. |
| Inspect the preceding upstream282 observation | [Saved evidence and source checks](../runtime/a1b2a3/README.md#upstream282-bounded-observation-2026-10-23) | One authorized 3 GiB attempt reused initialization: 31 complete blocks/713 events, stopped at the original wall cap with 197.21875 MiB sampled RSS. CLI exit 2, STOPPED_NO_RETRY, no final axial field. Build, 19 builder tests, 58 Host/reader tests, full fast suite, independent science review and complete original Host verification passed. The LEAN wrapper defers duplicate plan loading; original functions/caps remain (506.78125 MiB peak). Two earlier read-only refusals are retained; do not replay the one-use run. |
| Inspect the preceding upstream285 observation | [Saved evidence and source checks](../runtime/a1b2a3/README.md#upstream285-bounded-observation-2026-10-23) | One authorized 2.875 GiB attempt reused initialization: 28 complete blocks/644 events, stopped at the original wall cap with 195.640625 MiB sampled RSS. CLI exit 2, STOPPED_NO_RETRY, no final axial field. Build, 19 builder tests, 52 Host/reader tests, full fast suite, complete original saved Host verification and independent science review passed. Inspect saved receipts; do not replay the one-use run. |
| Inspect the preceding upstream288 observation | [Saved evidence and source checks](../runtime/a1b2a3/README.md#upstream288-bounded-observation-2026-10-23) | One authorized 2.875 GiB attempt reused initialization and recorded 32 complete blocks/736 events, stopping at the original wall cap (185.21875 MiB sampled RSS). CLI exit 2, STOPPED_NO_RETRY, no final axial field. Build, 19 builder tests, 44 Host/reader tests, full fast suite, complete original saved Host verification and independent science review passed. Use saved receipts; do not replay the one-use run. |
| Revalidate the preceding upstream291 observation | [Saved-only verification](../runtime/a1b2a3/README.md#upstream291-bounded-observation-2026-10-23) | Its sole attempt, with an approved profile-only 2.75 GiB disk allowance, recorded 34 complete captures/782 new events and stopped at the original wall cap (190.421875 MiB sampled RSS). Original CLI exit 2; complete original saved verification and independent science review passed, retaining STOPPED_NO_RETRY and no final axial solution. Build, 19 builder tests, 41 Host/reader tests and the full fast suite passed. |
| Revalidate the preceding upstream294 systemps observation | [Exact saved-only recovery](../runtime/a1b2a3/README.md#upstream294-systemps-bounded-observation-2026-10-23) | The separately authorized attempt completed 37 inner blocks/851 new events and stopped at the original wall limit (201.75 MiB sampled RSS). No final axial solution. Original CLI exit 1 followed a saved RESULT 49,091 bytes over the 32 MiB metadata gate; an exact-file whitespace-only recovery passed the complete original saved verifier, without changing live limits or retrying transport. |
| Revalidate the preceding upstream294 failed attempt | [Saved permission-attempt check](../runtime/a1b2a3/README.md#upstream294-additional-authorized-attempt-stopped-at-fd-validation-2026-10-23) | Reads the complete pinned failed result; no solver execution. PASS confirms retained failure evidence, with zero diagnostic events and no new scientific result. |
| Revalidate the preceding upstream297 trial | [Upstream297 saved checks](../runtime/a1b2a3/README.md#upstream297-diagnostics-2026-10-23) | Its sole trial, with a separately approved 2.5 GiB disk allowance, saved 36 complete captures/828 events and stopped at the original wall-time limit. `STOPPED_NO_RETRY`, no final axial solution. The first saved Host recheck refused a 15,330-byte excess over the unchanged 8 MiB source cap; the derived analysis was losslessly compressed without changing any cap. A separate invocation without `spot-env.sh` was refused and retained. The complete Host recheck then returned `PASS_SAVED_UPSTREAM297_EVIDENCE` with actual exit 0 under the correct environment; the archived-science review also passed. The helper runs the full pinned verifier and shortens only stdout. |

The October 23 upstream279 observation used the original 20-second / 512-MiB /
300-second Host / single-thread limits and a separately approved 3.125 GiB disk
budget. The initial entry failed at source-review receipt validation before
claim or solver execution; only the subsequently authorized entry ran the
solver, once. All three later full saved Host checks were read-only and failed
the unchanged RSS gate, at 524.390625 / 522.53125 / 540.90625 MiB. These failures
do not invalidate the recorded local arithmetic checks, but those checks cannot
substitute for complete Host admission. The 2026-10-24 explicit memory repair
passed full saved verification; inspect its saved report in the runtime guide.
No transport or engineering replay was performed.
RAW and MODAL proportions use distinct source-change denominators; no completed
result beyond inner30 is inferred.

The preceding upstream291 observation reused the ten original initialization files after all admission gates and the actual-scope RSS preflight passed. Original 20-second wall/CPU, 512 MiB sampled RSS, 300-second Host, single-thread and one-attempt/no-retry limits remain. The compact RESULT retains every field and is 18,955,112 bytes, below the unchanged strict 32 MiB gate. Direct original Host verification passed without code/global/loader substitution; its archived one-time wrapper must not overwrite the existing receipt. The documented saved-only command calls the original verifier and prints compact status.

The earlier upstream294 attempt received a **round-only 2.625 GiB** disk allowance; its 18 builder
and 47 reader/Host/FD tests, full fast suite, build, prepare and source review
passed. Its sole attempt then stopped on `/bin/ps` monitoring permission:
the Python FD child was terminated before the mandatory pre-exec receipt,
so the solver did not execute. The log is empty, all ten streams have zero
events, and no final axial file or new 292–294 observation exists.
`PASS_SAVED_UPSTREAM294_EVIDENCE` (actual verifier exit 0) validates this
failure evidence while preserving `STOPPED_NO_RETRY` and no physical
qualification. Original 20-second/512-MiB/300-second, one-thread and
one-attempt/no-retry limits remain. A harmless Python-child preflight
isolated the default-sandbox RSS permission failure and confirmed sampling
in an explicitly permitted scope; it ran neither the Host nor Dragon and
did not retry the attempt. See the [saved failure and read-only
entry](../runtime/a1b2a3/README.md#upstream294-diagnostics-stopped-before-solver-execution-2026-10-23).

A separately authorized upstream294 attempt used fresh
`upstream294-permission` paths with the same 2.625 GiB and all original
limits. Its same-Host RSS preflight passed (6816 KiB), but the FD child then
exited 1 with `OWNED_REGULAR_FILE_REQUIRED`: the new root-owned `/bin/ps`
support dependency was rejected by the original user-owned-file rule.
The result is `STOPPED_NO_RETRY`, without a pre-exec receipt, solver
execution, final axial field or any tenth-stream observation. No scientific
analysis/gzip/review was produced for that failed attempt. A later explicit
authorization produced the separate systemps observation below. See the [additional-attempt failure](../runtime/a1b2a3/README.md#upstream294-additional-authorized-attempt-stopped-at-fd-validation-2026-10-23).

Upstream297 is an earlier profile with solver observations. Its original 20-second wall/CPU,
512 MiB sampled RSS, 300-second Host, one-thread and one-attempt/no-retry
limits remain unchanged. The strict 32 MiB result reader covers only its
own fixed RESULT and the exact upstream303/upstream300 results; the shared
metadata reader remains at 16 MiB. The 18 builder tests, 44 parser/Host/FD
tests, full fast suite and 44 post-budget tests passed. Software and
saved-evidence checks do not grant convergence or physical qualification.

The completed trials' dated candidate, plan and output directories have already been used.
Their `prepare`, `run` and `smoke` commands are not replay instructions. A later
execution needs a separately reviewed binding and fresh output paths; preserve
the existing evidence. The generic `make -C src` build does not include the
dedicated `SPOOPP64:` implementation required by A1/B2/A3 initialization. Use
the dedicated build guide; rebuilding does not replace an admitted runtime.

The repaired D4 campaign reached `CLOSED/9 / VALID_MET`. Its original final-output
replay passed; the independent CE k-accuracy comparison failed. The current
saved-result command verifies only the files it consumes against their existing
manifests; it does not rerun independent checkers or verify the whole historical graph.
Necessary inputs and final results remain in the
[current retention scope](../INPUTS_AND_RESULTS.md). Retired intermediate fields
mean that the old complete manifests and full-chain replay commands no longer
all work in this workspace. The original replay PASS and CE accuracy FAIL
remain historical results; the current saved-result check does not replace
that full replay or weaken its gates.

| Question | Authoritative document |
| --- | --- |
| Which inputs and final results are retained now? | [Inputs, final results and retention scope](../INPUTS_AND_RESULTS.md) |
| What is currently admitted on this machine? | [2026-10-21 rebuilt A1B2A3 Host admission](artifacts/a1b2a3-rebuilt-host-admission-20261021/HOST_ADMISSION.json); admission, actual engineering execution and physics qualification remain separate |
| What did the October 23 upstream279 trial establish? | [Result](artifacts/a1b2a3-axial-upstream279-test-20261023/RESULT.json): 30 blocks / 690 events, CHECK30=0.7405127512975279, last SWEEP_BEGIN31, no convergence. All 9,004 common nonclock records in the fourteen prior streams match. Actual 29→30 attribution separates local RAW and eight-region MODAL denominators: 277 RAW supply is led by 276/275, MODAL by 273; all twelve 283/284 feedback contributions are zero. [Analysis](artifacts/a1b2a3-axial-upstream279-plan-20261023/UPSTREAM279_ANALYSIS.json.gz) and [independent science](artifacts/a1b2a3-axial-upstream279-plan-20261023/SCIENCE_REVIEW.json) passed. Original Host checks were refused under default/malloc/standard GC. The explicit memory repair subsequently passed full saved verification; original refusals remain unchanged. The [separate limited preservation receipt](artifacts/a1b2a3-axial-upstream279-plan-20261023/PRESERVATION_CLOSURE.json) defines only its own coverage and outcome. |
| What did the preceding upstream282 trial establish? | [Upstream282 result](artifacts/a1b2a3-axial-upstream282-test-20261023/RESULT.json): 31 complete captures/713 events for 280/281/282, nine feeds to 283/284/285 and twelve feedback edges from 286/287. Inner31 update norm is `0.7060159953158722`; last phase is inner32 sweep entry. All 7,821 common nonclock records in the preceding thirteen streams match. [Analysis](artifacts/a1b2a3-axial-upstream282-plan-20261023/UPSTREAM282_ANALYSIS.json.gz) and [independent science review](artifacts/a1b2a3-axial-upstream282-plan-20261023/SCIENCE_REVIEW.json) pass. [Complete original Host verification](artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFICATION.json) passed in 48.15 s/506.78125 MiB; [final preservation audit](artifacts/a1b2a3-axial-upstream282-plan-20261023/FINAL_INDEPENDENT_CHECK.json). STOPPED_NO_RETRY, no final axial solution or physical qualification. |
| What did the preceding upstream285 trial establish? | [Upstream285 result](artifacts/a1b2a3-axial-upstream285-test-20261023/RESULT.json): 28 complete captures/644 events for 283/284/285, nine feeds to 286/287/288 and twelve feedback edges from 289/290. Inner28 update norm is `0.7879378222241868`; last phase is inner29 sweep entry. All 7,177 common nonclock records in the preceding twelve streams match. [Analysis](artifacts/a1b2a3-axial-upstream285-plan-20261023/UPSTREAM285_ANALYSIS.json.gz), [complete saved verification](artifacts/a1b2a3-axial-upstream285-plan-20261023/VERIFICATION.json) and [independent science review](artifacts/a1b2a3-axial-upstream285-plan-20261023/SCIENCE_REVIEW.json) pass. STOPPED_NO_RETRY, no final axial solution or physical qualification; [final preservation audit](artifacts/a1b2a3-axial-upstream285-plan-20261023/FINAL_INDEPENDENT_CHECK.json). |
| What did the preceding upstream288 trial establish? | [Upstream288 result](artifacts/a1b2a3-axial-upstream288-test-20261023/RESULT.json): 32 complete captures/736 events for 286/287/288, nine feeds to 289/290/291 and twelve feedback edges from 292/293. Inner 32 update norm is `0.6674221375815141`; last phase is inner 33 sweep entry. All 7,335 common nonclock records in the preceding eleven streams match. [Analysis](artifacts/a1b2a3-axial-upstream288-plan-20261023/UPSTREAM288_ANALYSIS.json.gz), [complete saved verification](artifacts/a1b2a3-axial-upstream288-plan-20261023/VERIFICATION.json) and [independent science review](artifacts/a1b2a3-axial-upstream288-plan-20261023/SCIENCE_REVIEW.json) pass. STOPPED_NO_RETRY, no axial final solution or physical qualification; [final preservation audit](artifacts/a1b2a3-axial-upstream288-plan-20261023/FINAL_INDEPENDENT_CHECK.json). |
| What did the preceding upstream291 trial establish? | [Upstream291 result](artifacts/a1b2a3-axial-upstream291-test-20261023/RESULT.json): 34 complete captures/782 events for 289/290/291, nine supply edges into 292/293/294 and twelve feedback edges from 295/296. Inner 34 update norm is `0.5905585724070497`; last phase is inner 35 sweep entry. The ten preceding streams have 6,945 identical common non-clock records. [Analysis](artifacts/a1b2a3-axial-upstream291-plan-20261023/UPSTREAM291_ANALYSIS.json.gz) uses local inner 33→34 changes. [Complete saved verification](artifacts/a1b2a3-axial-upstream291-plan-20261023/VERIFICATION.json) and [independent science review](artifacts/a1b2a3-axial-upstream291-plan-20261023/SCIENCE_REVIEW.json) passed; STOPPED_NO_RETRY, no final axial solution or physics qualification. Retention and closing resource evidence are in the [final audit](artifacts/a1b2a3-axial-upstream291-plan-20261023/FINAL_INDEPENDENT_CHECK.json). |
| What did the preceding upstream297 trial establish? | [Upstream297 result](artifacts/a1b2a3-axial-upstream297-test-20261023/RESULT.json): 36 complete captures/828 events for groups 295/296/297, nine transfers to 298/299/300 and twelve feedback edges from 301/302. Inner 36's update norm is `0.5315153620121567`, above approximately `5e-8`; the last phase is inner 37 sweep entry. All 5,635 common non-clock records in the preceding eight streams match. The [losslessly compressed analysis](artifacts/a1b2a3-axial-upstream297-plan-20261023/UPSTREAM297_ANALYSIS.json.gz) covers local 35→36 attribution; at inner 36, the sum of absolute streaming and radial terms divided by the absolute modal RHS is approximately 23.43686%/16.17397%/9.07893% for 295/296/297. These are local operator terms, not global leakage fractions. `STOPPED_NO_RETRY`, no convergence or final axial solution; [complete saved Host verification](artifacts/a1b2a3-axial-upstream297-plan-20261023/VERIFICATION.json) and [archived-science review](artifacts/a1b2a3-axial-upstream297-plan-20261023/SCIENCE_REVIEW_ARCHIVE.json) returned 0 with unchanged limits and mathematical conclusions. |
| What did the preceding upstream300 trial establish? | [Upstream300 result](artifacts/a1b2a3-axial-upstream300-test-20261023/RESULT.json): 39 complete captures/897 events observe 298/299/300, nine transfers to 301/302/303 and twelve feedback edges from 304/305. The last recorded phase is inner 40 sweep entry; inner 39's scalar-flux update norm is `0.43944452656712574`, above the unchanged approximately `5e-8` threshold. All 5,493 common non-clock records from the preceding seven streams match. `STOPPED_NO_RETRY`, no final axial solution; [saved verification](artifacts/a1b2a3-axial-upstream300-plan-20261023/VERIFICATION.json) and [independent saved-science review](artifacts/a1b2a3-axial-upstream300-plan-20261023/SCIENCE_REVIEW.json) pass without granting convergence or physical qualification |
| What did the preceding upstream303 trial establish? | [Upstream303 saved result](artifacts/a1b2a3-axial-upstream303-test-20261022/RESULT.json): 40 complete blocks/920 events measure groups 301/302/303, their nine transfers to 304/305/306 and six feedback edges from 307. Adjacent attribution uses inner 39→40, with raw and modal quantities kept separate. All 3,655 common non-clock records in the preceding six streams match. `STOPPED_NO_RETRY`; the [saved-only recovery receipt](artifacts/a1b2a3-axial-upstream303-plan-20261022/VERIFICATION.json) passes without changing the original CLI exit 1, granting convergence or producing a final axial solution |
| What did the preceding donor-flow trial establish? | [Donor-flow result](artifacts/a1b2a3-axial-donorflow-test-20261022/RESULT.json): inner 1–40 complete, inner 41 sweep entered; measured decreases in groups 311/312/310 account for 70.0253% of group 313's local source decrease from inner 37 to 38. Their external supplies also decline. `STOPPED_NO_RETRY`, no final axial solution or complete physical attribution |
| Which resource change was approved for donor-flow? | [Donor-flow guide](../runtime/a1b2a3/README.md#donor-flow-diagnostics-2026-10-22): the initial 2 GiB disk refusal is preserved; only this profile received a 2.125 GiB disk working-set allowance. Its sole trial retained 20-second wall/CPU, 512 MiB sampled RSS, 300-second Host, one thread and no retry |
| What did the preceding source-term trial establish? | [Source-term result](artifacts/a1b2a3-axial-sourceterm-test-20261022/RESULT.json): inner 1–40 complete, inner 41 sweep entered; projected fission contributes 0.0199% at inner 38 and measured SIGS correction is zero. Its phase/group/source observations match the donor-flow trial apart from clocks; its stopped status is unchanged |
| What did the preceding grouped diagnostic establish? | [Preceding grouped result](artifacts/a1b2a3-axial-grouped-test-20261022/RESULT.json): inner 1–38 complete, inner 39 entered; group 313 (1.381–1.410 eV) dominates the 0.4745 update norm at A1 cell 10/radial region 2. All overlapping 38 checks and 1129 group rows match the source-term trial exactly |
| What did the preceding continuous diagnostic establish? | [Preceding residual result](artifacts/a1b2a3-axial-residual-test-20261022/RESULT.json): 286 phase markers through inner 39 sweep entry; its first 38 measured norms and active-group transitions exactly match the new grouped trial |
| What did the earlier sparse diagnostic establish? | [Preceding progress result](artifacts/a1b2a3-axial-progress-test-20261022/RESULT.json): 37 sampled markers through inner-25 completion; its original 26–49 sampling gap and stopped status remain unchanged |
| Where is the preceding Host record? | [2026-10-20 predecessor admission](artifacts/a1b2a3-local-host-admission-20261020/HOST_ADMISSION.json); retained with its original runtime and evidence |
| What completed in the repaired D4 campaign? | [Historical D4 handoff](iterative/d4a_final_validation_handoff.md) |
| How do I check saved D4 results, and which replay commands are historical? | [Saved-result checks and historical replay](iterative/D4A_CORRECTED_QUICKSTART.md) |
| What still prevents a validated release? | [Acceptance matrix](iterative/d4a_corrected_acceptance_matrix.md) |
| What scientific question does each next experiment answer? | [Validation plan](../SPOT_doc/validation_plan.md) |
| What do the completed maps say about accuracy and cost? | [Saved-evidence report](d4_reference/d4a_evidence_report.md) |
| What equations and approximations are implemented? | [Derivation](../SPOT_doc/rederivation.md) |

## Earlier validation record

The links and narrative below record earlier scientific and engineering
milestones. Their status, inventory counts and replay capabilities describe
those checkpoints; current retained paths and limitations are recorded above.

| Historical question | Evidence |
| --- | --- |
| What is qualified, and what is next for AAA/ABA? | [2026-10-03 qualified REAL64 A snapshot](artifacts/axial-material-r64-A-qualified-20261003/REPORT.txt) |
| What was the axial-material AAA/ABA status on 2026-10-11? | [2026-10-11 status and unresolved scientific gates](axial_material/complete_history_root_index_source_v15_20261010/CURRENT_STATUS.txt) |
| Did the unused terminal cprime cache change pass its controls? | [Actual 40-stage build and three-argument input admission](axial_material/last_cprime_trim_build_review_20261008/REPORT.txt) |
| Has the trim component been qualified in a new combined runtime? | [V7 actual preparation, four passed stages and preserved Python-audit 516.78125 MiB failure](axial_material/last_cprime_trim_combined_live_resource_v7_build_review_20261009/REPORT.txt) |
| What is the preceding source/cache/assembly history? | [Source/cache/assembly closeout, updated 2026-10-07](artifacts/axial-material-AAA-source-factor-closeout-20261006/REPORT.txt) |
| Are both material states ready for the coupled trial? | [2026-10-04 qualified A/B producer and explicit BOOT admission](artifacts/axial-material-r64-B-qualified-20261004/REPORT.txt) |
| Did AAA converge and qualify for ABA? | [2026-10-04 compensated AAA and complete independent reference](artifacts/axial-material-AAA-compensated-closeout-20261004/REPORT.txt) |
| Did weighted source sampling or axial refinement resolve the AAA discrepancy? | [2026-10-04 weighted reference, frozen mesh/angle studies and P0 ledger](artifacts/axial-material-AAA-ufs-closeout-20261004/REPORT.txt) |
| Did the complete precision reference qualify the white-trace AAA case? | [2026-10-05 complete 2000-batch reference and end-cell error localization](artifacts/axial-material-AAA-white-trace-precision-closeout-20261005/REPORT.txt) |
| Does cold axial mesh refinement resolve the remaining fuel-shape discrepancy? | [2026-10-05 completed 12/24/48-cell numerical study](artifacts/axial-material-AAA-white-trace-mesh-closeout-20261005/REPORT.txt) |
| Does cold angular refinement resolve the remaining fuel-shape discrepancy? | [2026-10-05 completed fixed-48-cell SN8/16/32 study](artifacts/axial-material-AAA-white-trace-angular-closeout-20261005/REPORT.txt) |
| Did the complete refined coupled AAA pass the original independent gates? | [2026-10-05 full 48-cell/SN32 coupling and independent precision closeout](artifacts/axial-material-AAA-white-trace-refined-closeout-20261005/REPORT.txt) |
| What do the final actual radial fields and end-cell rate/flux factors show? | [Actual radial off-space diagnostic](artifacts/axial-material-AAA-white-trace-refined-radial-offspace-sequential-20261005/REPORT.txt), [saved-mean rate/flux factors](artifacts/axial-material-AAA-white-trace-refined-rate-flux-diagnostic-20261005/REPORT.txt) |
| Does the conditional white trace reproduce current-data native angular response? | [Same-data native odd-response comparison](artifacts/axial-material-AAA-white-trace-refined-native-odd-response-20261005/REPORT.txt) |
| What does retaining the complete native angular-region response change? | [Complete current-data angular collision response](artifacts/axial-material-AAA-white-trace-refined-native-angular-response-20261005/REPORT.txt) |
| Are the current inputs ready for fresh finite-height native response measurements? | [Current-data finite-height input pilot](artifacts/axial-material-AAA-white-trace-refined-layered-input-pilot-20261005/REPORT.txt) |
| What did the complete finite-height inventory record? | [Full-inventory resource admission](artifacts/axial-material-AAA-white-trace-refined-layered-full-20261005/admission.json), [retained final report](artifacts/axial-material-AAA-white-trace-refined-layered-full-20261005/REPORT.txt); the detailed `AAA/stages.json` was retired |

At the recorded 2026-10-11 checkpoint, the axial-material sequence remained
AAA before ABA. The A/B
double-precision production/readback and four transport components had passed
their stated checks, and ten fresh process-observation controls reached their
expected outcomes. The original uniform-rank2 input gate still rejects 17 of
370 groups; the separate rank1 AAA diagnostic passes 7 of 8 accuracy gates,
with end-cell fission-production error 3.952526% above the 3% limit. Complete
material-context collection, the independent coupled reference and physical
neutron balance remained incomplete. ABA had not started. The following
narrative retains the earlier cache and build milestones.

Both offline
material snapshots and the cold AAA fixed point have completed, but the last
independent accuracy assessment failed the original local fuel-fission target.
The unused terminal cprime cache change has now completed all 40 component
stages, 1,152 bitwise pairs and 378 independent dense comparisons, followed by
a real exit-zero tail and genuine three-argument runtime input admission.
The complete build took 826.53 seconds under the original limits. Its actual
storage shape saves 2.890625 MiB of persistent payload; fresh corrected native
RSS, full cold AAA accuracy and ABA qualification still require actual runs.
The new combined runtime reached four passed link and identity stages, but its
final Python input audit peaked at 524.734375 MiB and failed the original
512-MiB gate. This was not a native transport test. The preserved failure has
no build seal or combined input admission. A reviewed JSON reader now releases
verified byte buffers before parsing and clears temporary value indexes;
its actual memory and new combined execution remain to be measured.
The physical assembly correction has now passed its complete native component
controls and input admission. The lower-row cache correction passed bitwise
unit controls but failed the fresh native 512-MiB RSS gate. The further lossless
block-dictionary correction has passed all 40 component stages and actual input
admission, but its fresh native replay also exceeded 512 MiB. Deferring the
snapshot copy also failed, at 517.453125 MiB; both failure archives remain
frozen. A new independent replay uses an XSM file for the working snapshot.
It has now completed all six stages and the actual final exit-zero tail,
with native sampled peak RSS 450.25 MiB and whole elapsed time 1517.23 seconds.
Independent full-record comparison and all 370 saved matrix ledgers passed;
the original 512-MiB cap and numerical gates were retained. This qualifies
only the current original-operator capture diagnostic. The subsequent combined
runtime build returned a real nonzero exit after 2391.88 seconds, exceeding its
original 1800-second whole budget. Three of five link/metadata stages passed;
the dependency scan and complete binary audit did not start. The failure and
full terminal output are preserved, and the generated binary has no runtime
input admission. The fresh verification design now retains the complete old
input map plus the reached ancestors and failed-history requirements. The latest
actual read-only verification freshly checked 29,117 canonical files (35.27 GB),
71 namespace requirements, four original length maps, 79 negative-case member
sets and the original current path/environment/resource predicates. Its child
completed in 30.11 seconds with sampled RSS 472.77 MiB. The complete actual
Python read trace and all preceding failed measurements are retained in the
[measurement evidence](artifacts/axial-material-complete-historical-input-graph-measurement-evidence-20261007/Root_terminal_return.json).
This proves the measured input verification only. The subsequent new business
PREP first failed because the complete encoded metadata file lacked an explicit
literal owner; that failure remains frozen. A separate owned-specs family has
now completed its actual PREP, all five build/link/metadata/audit stages, final
four tail checks and genuine three-argument runtime INPUT admission. Its full
fresh graph retains 29,141 canonical files (35.31 GB), 75 namespace requirements,
the original length maps, negative-case member sets and all 186 aliases. The
successful build took 233.59 seconds; its audit child sampled 485.31 MiB.
Independent review retained the entire API body and all 29,169 descriptors.

The same actual API also passed in an isolated process under the genuine
1800/600-second, 512-MiB supervisor: whole elapsed time 35.51 seconds and sampled
API-child RSS 484.25 MiB. Its complete combined stdout/stderr stream, watchdog,
stages and actual Root terminal return are preserved in the
[bounded intake evidence](artifacts/axial-material-owned-specs-standalone-bounded-runtime-api-intake-evidence-20261007/Root_terminal_return.json).
This admits runtime inputs and measures API verification. It does not prove
corrected native-transport RSS, a full FLU execution or AAA physical accuracy.
The new cold consumer has passed source and file-identity boundary checks,
including full source inverses and targeted replacement tests. Its
[stopped source review](axial_material/cold_owned_specs_input_intake_stopped_review_20261007/copy_manifest.json)
retains the entire fresh input scope and keeps the old producer's controller
out of the cold process. A separate INPUT-only consumer measurement now passed
under the original supervisor: 33.09 seconds overall and sampled child RSS
440.41 MiB. It freshly checked the complete 29,141-file historical graph and
62 additional success, intake and source inputs, retaining all 196,284 owner
edges and 75 namespaces. The earlier supervisor-source ownership failure and
the separate successful version are both preserved in the
[private consumer evidence](artifacts/axial-material-private-complete-input-consumer-pilot-evidence-20261007/Root_terminal_return.json).
An [independent review](axial_material/private_complete_input_consumer_actual_independent_review_20261007.json)
verified the entire 36-file evidence inventory and consistent actual returns.
This measurement used an unbound initial INPUT context; actual new
cold-controller binding and fixtures remain required. The original 96-GiB history cap remains unchanged; after the selected
history retirement below, the existing 12-map reservation fits with
8.448 GiB remaining. The
[104-GiB storage proposal](axial_material/new_cold_history104_storage_proposal_20261007/current_storage_proposal.json)
remains unapproved and disabled. No corrected full cold AAA accuracy or ABA qualification
is claimed. The linked current closeout
contains the actual success and failure receipts; the paragraphs below retain
the history of preceding experiments.

The [2026-10-08 storage audit](storage_review_20261008/REPORT.txt) measured the
whole project at 251.66 GiB, almost entirely validation artifacts. The reviewed
[cleanup was then executed](storage_cleanup_20261008/REPORT.txt): exactly
24 old intermediate XSM files and 7,539 legacy replay arrays were retired,
reducing artifact allocation by 18.710 GiB. Closed parent states, final states,
complete primary results, reports, logs and historical seals were retained.
The retired old packages can no longer pass their complete raw replay checks;
the separate retirement ledger preserves the original file hashes and exact scope.
Project allocation at that closeout was about 233.01 GiB, including the new cleanup evidence.
A fresh supervised INPUT check subsequently passed for all 29,141 historical
files (35,310,152,108 bytes) and 62 additional inputs in 35.49 seconds, with
427.70 MiB sampled child RSS below the unchanged 512-MiB cap.
Original history accounting fell to 75.928 GiB; the unchanged 96-GiB cap has
0.540 GiB remaining after the existing 19.531-GiB 12-map reservation.
This is INPUT and storage evidence; new cold binding, fixtures, native
transport and AAA/ABA science qualification remain outstanding.

A [second storage cleanup](storage_cleanup_more_20261008/REPORT.txt) then
retired exactly 345 duplicate material-processing tapes (18.902 GiB allocated)
and 115 sealed old intermediate XSM files (20.075 GiB allocated).
Material copies were freshly matched to 211 retained primary files; the old
iterations retain 156 closed/final/axial/system state anchors. All reports,
logs, parameters, source files, final material sources and libraries were kept.
The exact 460-file ledger and independent reviews record the retirement;
old complete intermediate replay packages can no longer be fully verified.
Project allocation at that closeout was about 194.11 GiB. A subsequent complete INPUT read
passed again for the unchanged 29,141 historical files and 62 additional inputs
in 34.45 seconds, with 440.16 MiB sampled child RSS below 512 MiB.
Original history accounting is 68.020 GiB; the existing 19.531-GiB 12-map
reservation fits under the original 96-GiB cap with 8.448 GiB remaining.
No new cold, native transport, AAA accuracy or ABA admission is claimed.

A [third storage cleanup](storage_cleanup_third_20261008/REPORT.txt) retired
389 old material-processing files: 362 working tapes and 27 cumulative merge
versions superseded by the retained final merge. It removed 29.751 GiB of
allocated files, reducing the project from 196.083 GiB to 166.332 GiB.
All 389 contents matched the original seals; 143 retained stage outputs and
28 final material sources were freshly checked. All reports, parameters,
logs, source files, original seals and axial-material artifacts were retained.
Independent verification reproduced the complete nonselected metadata
fingerprint for 169,210 regular files, 687 links and 6,837 directory paths.
Latest v3 source/prepared documents have no selected-path intersection.
The exact ledger records the retired full historical stage replay capability.
This round did not rerun the INPUT API or any physics qualification.

A [fourth storage cleanup](storage_cleanup_fourth_20261008/REPORT.txt) retired
69 exact files (0.623 GiB allocated): 60 old proposal/system/checker work states,
six replay duplicates and three Fe56 material-processing work tapes.
All 69 contents matched their historical hashes, and seven retained primary
files were freshly checked. Forty closed state anchors, all reports, source,
logs and final data remain. The current complete v4 input graph excludes every
selected path; its two largest 12.36-GiB namespaces remain intact.
Independent verification reproduced the unchanged nonselected fingerprint for
175,900 regular files, 687 links and 6,922 directories. Project allocation at
this closeout is about 166.67 GiB. The old 130-file pending count was stale:
100 files remained from that earlier 160-file list before this round, and only
its 60 work files were selected; the 40 closed anchors remain.
Original seals are retained with a separate retirement ledger. No complete
INPUT API or physics run was performed in this round.

A [fifth storage cleanup](storage_cleanup_fifth_20261009/REPORT.txt) retired
30 exact duplicate files: 11 parent snapshots, 10 tracks, one radial input
and eight static libraries. All candidate and retained-primary contents were
freshly checked. The track explicitly named by the three-snapshot origin
record remains, along with all closed results, reports, source, logs, current
inputs and primary data. Independent verification reproduced the unchanged
nonselected fingerprint for 176,223 files, 687 links and 6,955 directory paths.
Project allocation fell from 166.967 to 164.255 GiB (2.712 GiB). The separate
ledger records each retired path and its retained duplicate for restoration;
original manifests are unchanged. No INPUT API or physics run was performed.

A [sixth storage cleanup](storage_cleanup_sixth_20261009/REPORT.txt) retired
24 exact duplicate static libraries from six old build directories (0.184 GiB).
The four primary libraries, signed-host libraries used by the current probe,
unique executables, results, source, logs, parameters and original manifests
remain. Fresh content checks and independent preflight/final verification
passed; the deletion preserved the nonselected fingerprint for 176,384 files,
687 links and 6,963 directory paths. Project allocation is about 164.07 GiB.
Historical whole-manifest replay requires restoring the retired libraries from
the recorded primary paths and checking the original hashes. Current full
input namespaces remain; no INPUT API or physics execution occurred.

A [seventh storage cleanup](storage_cleanup_seventh_20261009/REPORT.txt) retired
1,182 exact old work copies and one reconstructible rehearsal tar (7.118 GiB).
All result documents, logs, source, original seals, current inputs, material
products, closed states and unique scientific main archives remain. The project
measured 157.112 GiB after deletion. Fresh complete candidate/primary content
checks and independent preflight/final review passed; all nonselected identities
and 687 links matched. Explicit restoration maps and the tar's unique headers
preserve exact original bytes. Historical full replay needs restoration first;
the original manifests are unchanged. No solver or INPUT API was executed.

An [eighth storage cleanup](storage_cleanup_eighth_20261009/REPORT.txt) retired
13 exact old copies: ten native replay tracks and three program copies
(0.394 GiB). The project measured 156.730 GiB after deletion. Fresh complete
content checks and independent preflight/final review passed; the nonselected
file fingerprint and all 687 links matched. A source review found 31 old
material/seed paths still read by the next cold preparation, so all 42 such
copies remain. The cleanup now also rejects 6,248 dynamic or explicitly held
paths. Original results, source, logs, current inputs, material products and
unique main data remain. Historical whole replay needs restoration from the
recorded primary files. No business INPUT API or physics run was performed.

A [ninth storage cleanup](storage_cleanup_ninth_20261009/REPORT.txt) retired
265 old payloads: 167 byte-identical work copies, nine early compensated-map
intermediates, and 89 material intermediates after lossless archival. The raw
files occupied 12.028 GiB; their retained gzip backups occupy 2.459 GiB, giving
9.569 GiB nominal net savings before audit documents. The final observed project
size was 149.696 GiB, a net reduction of 7.176 GiB: the application had also
captured the 89 archives into local Git history. A specific ignore rule now
excludes these large untracked backups from future captures; existing history
remains preserved. Full preflight and actual
preservation reviews passed; all current inputs, final material libraries,
closed parent states, results and logs remain. Restore the 89 archived original
files before using earlier duplicate-copy restoration mappings. The nine unique
map intermediates require numerical rebuilding for old whole-stage replay.
All original seals and scientific acceptance thresholds remain unchanged.

A [tenth storage cleanup](storage_cleanup_tenth_20261009/REPORT.txt) retired
22 exact old working copies: ten initial axial libraries and twelve parent axial
state copies (0.458 GiB). The thirteen byte-identical primary files remain.
Independent preflight and actual preservation reviews passed, including full
content checks of all 32,452 result-document paths. Current inputs, default seed,
unique results and all 89 material recovery archives remain. Historical replay
requires restoring the retired paths from their recorded primaries. No business
INPUT API or physics run was performed.

The [V8 combined build attempt](axial_material/last_cprime_trim_combined_live_resource_v8_build_review_20261009/REPORT.txt)
passed full preparation-input review and its first four actual stages, then
failed the Python audit at 516.469 MiB against the original 512 MiB cap. The
independent failure-record review passed; the RUN remains frozen with no seal,
no successful closeout tails, and no native, AAA or ABA qualification.

The subsequent [2026-10-08 cold attempt](axial_material/cold_source_binding_review_20261008/REPORT.txt)
completed its actual declaration, preparation, genuine controller binding and
original positive/oversize memory controls. The controls passed the complete
81.60-second closeout under the original 120-second cap. A fresh AAA run then
returned a real exit code 1 after 200.25 seconds: all three native preparation
stages completed, but the common-basis equality check rejected a changed
`DRAGON-TXSC` record before bootstrap or any map. Independent comparison found
that only 370 total-cross-section and 370 scattering records changed; the
remaining 3,716 leaf records are bitwise identical. The physical assembly fix
intentionally reads the original physical macro cross sections, while the old
comparison basis predates that fix. Independent reconstruction subsequently
matched all 37,000 changed-record words exactly to the same A/B/A snapshot
macro data, including void zeros and packed self-scattering provenance.
That strict comparison still has to be admitted in a new checker. Two short
preparation stages also retained zero RSS samples, which
do not prove complete memory observation. The failed attempt and full actual
receipts remain frozen. AAA accuracy and ABA admission are still outstanding.

The isolated REAL64 A snapshot now passes its original saved-state gate:
370/370 groups pass, with a maximum fresh unaccelerated transport-image defect
of 1.97e-8 against 2.5e-7. It completes in 14.9 seconds. The candidate retains
native rebalancing and the explicitly tighter internal work targets, matches
source-isolation coefficients to the unchanged flight kernel, and preserves
track-derived volume and boundary normalization in binary64 SYSTEM records.
Independent replay of all 11,364 tracks agrees with those records to 1.01e-14.
Material, geometry, track and quadrature remain identical. This qualifies only
the offline A snapshot. B now also passes all 370 original gates, with a
maximum bare-image defect of 1.99e-8. Explicit producer/receiver and exact
mirror checks pass, including five rejection controls. BOOT promotes only the
REAL32 mirror and must establish its own REAL64 authority; direct offline
REAL64 consumption is not claimed. A separately frozen candidate changes only
the summation order of the native radial flight accumulation. After preserving
the earlier cleanup, storage and inner-terminal failures, its fresh AAA trial
reaches `VALID_MET` in four maps at the original 5e-7 three-defect gate. Its
saved REAL64 flux positivity, signed vacuum end currents, telescoping face
accounts and mirror symmetry pass; these checks do not establish physical
accuracy. The full independent CE run completed all 250 active batches in
3641.5 seconds. Its combined k is 1.412622641 +/- 0.000188895, compared with
SPOT's 1.356393154: the observed reactivity difference is -2934.6 pcm against
the original 528.4 pcm allowance. The spatial source-history and statistical
resolution screens remain `INCONCLUSIVE`; the joint statistical mirror check
also remains inconclusive. Raw shape discrepancies are diagnostic, not an
accepted accuracy result. The complete assessment is
`AAA_REFERENCE_NOT_QUALIFIED`, and the actual ABA admission guard rejects it.
ABA was not started. A second complete reference using the predeclared native
weighted UFS mesh also completed all 250 active batches, in 3577.6 seconds,
with physical inputs and original gates unchanged. Its k is 1.412267049 +/-
0.000205264: the observed difference is -2916.8 pcm against a 530.9 pcm
allowance. Spatial source history and resolution remain inconclusive; the
inactive/active entropy bridge now also fails its original drift screen.
The joint mirror check remains inconclusive and the actual ABA guard again
rejects the assessment. These are diagnostic differences, not qualified
accuracy comparisons.

Two separately declared frozen-radial sensitivities completed at the original
axial inner gates. Refining 12 to 24 axial cells changes reactivity by +27.70
pcm; increasing SN8 to SN16 at 12 cells changes it by +1.38 pcm. The original
cold baseline is within -0.0144 pcm of saved map 4. The first 24-cell assembly
was rejected by the reference package's old storage dimension; it is preserved.
The new packaging version adapts only root STATE-VECTOR(9), leaves every other
archive byte unchanged, retains the native guard, and verifies all 3330 frozen
radial/basis records before solving. It reuses the successful baseline and
charges the prior attempt to the original 1440-second total cap. These
one-factor results cannot be subtracted as a quantitative error attribution.
The saved P0 ledger separately reports a transverse ratio contribution of
-1.938e-5 relative to fission source. It does not establish an independent
absorption balance or explain the CE leakage discrepancy.

At that historical stage, reference source history and the physical comparison
remained unqualified before ABA. The shared coupled runtime was not promoted
and no new CE accuracy PASS was obtained. The binary32
mirror is not a qualified inner terminal. The [previous failed A checkpoint](artifacts/axial-material-r64-progress-20261003/REPORT.txt)
and [earlier residual investigation](artifacts/axial-material-residual-closeout-20261003/REPORT.txt)
remain unchanged as historical evidence.

A separately declared longer source-history reference completed in
`artifacts/axial-material-ce-qualified-AAA-long-generations-20261004/`.
It uses the original ordinary OpenMC eigenvalue sampler and independent initial
source, 10,000 particles per generation and ten generations per batch. The
100 inactive and 250 active batches now contain 10 million inactive and
25 million active histories. The 200-generation schema smoke completed in
42.9 seconds and its ten active realizations pass the original tally and
signed-current mapping checks. The formal run has a 10,800-second ceiling,
one thread, no automatic retry and the original 24 GiB artifact budget.
All physical inputs, error targets and statistical numerical thresholds are
unchanged. The sampling protocol and history reader are explicitly different:
the reader checks and retains every raw generation value, then uses exactly
ten successive values per declared batch for k/entropy history tests. Original
5/10-batch joint blocks and the 50-batch inactive/active bridge remain in force.
Before formal transport, a copied collector's project-root path was found
incorrect; rejected copies are retained and corrected v2 copies were frozen
and imported with verified root paths. The formal run completed in 7408.0
seconds with all 250 active statepoints and both 3500-generation histories.
Original source-history, block-stability and signed-current/symmetry checks
now PASS. Reference-only statistical resolution still fails the half-target
screen for both block lengths, so shape accuracy remains INCONCLUSIVE. The
combined k is 1.412237557 +/- 0.000158626: SPOT differs by -2915.32 pcm against
the original 523.86 pcm allowance. AAA remains unqualified and the actual
ABA guard rejects it. The sealed [full report](artifacts/axial-material-AAA-long-generations-closeout-20261004/REPORT.txt)
and visually inspected comparison retain all original classifications. This
native session is terminal; it must not be restarted or polled as a live job.

A separate conditional side-white angular audit is frozen in
`artifacts/axial-material-AAA-white-trace-angular-model-20261004/`; it ran only
after this same CE process ended and passed its declared algebra controls.
Its proposed volume operator assumes a
constant outer-sodium boundary trace and uniform transverse azimuth. These
assumptions are explicit model choices, not a measured heterogeneous trace or
an established explanation of the CE discrepancy. The geometry fixes the
white angular exchange coefficient, with zero scalar loss and no CE fitting.
A subsequent native OFF/ON cold diagnostic was built and executed in
`artifacts/axial-material-AAA-white-trace-cold-control-paths-20261004/`.
The actual compiled SN8 kernel agrees with the independent Python matrix
within 1.11e-16, and all seven malformed-input controls reject. The OFF saved
35520 group scalars, normalized once by global nu-fission, and k reproduce
the previous cold baseline exactly. Both solves retain all 3330 frozen
radial/basis records, common basis and original native inner/outer gates.
The first preparation path-format rejection is retained in its separate
original directory; no compiler or native child was launched by that attempt.
The ON native solve completed at those gates with positive saved scalars and
signed vacuum currents, but its controller rejected a 4.93e-18 normalized
telescoping residual because it mistakenly required exact zero. That FAILED
controller record remains unchanged; no transport solve was repeated.
The separate read-only audit in
`artifacts/axial-material-AAA-white-trace-saved-accounting-20261004/`
directly invokes the unchanged original current parser and 64*eps64 accounting
rule. Both saved states PASS those numerical/sign/mirror checks. The ON raw
exporter residual is 6.94e-18 against the original 1.20e-15 roundoff bound.
Its k is 1.406690856 and escape/nu-fission is 0.01405365. Against the unqualified
reference sample mean, its flux L2 discrepancy is 0.4570%, fuel-fraction maximum
is 3.2724%, and reactivity difference is -279.21 pcm. These are cold frozen-radial
diagnostic means, without a coupled fixed point or qualified shape statistics.
This diagnostic changes a declared approximate angular operator. It cannot
qualify AAA/ABA, promote the shared runtime, or replace a full coupled run.

A fresh full AAA coupling attempt has completed in
`artifacts/axial-material-production-qualified-AB-white-trace-20261004/`.
Its independently verified declaration and prepared runtime pin the conditional
white receiver; the initial A/B snapshots are ingested through the same
explicit REAL32 mirror route and the common basis is built afresh. All inherited
tracking records remain exact, with only the two declared white-model markers
added before bootstrap. The physical generators, native inner tolerances,
three-defect outer gate, rank and strict ABA guard are unchanged. Three malformed
tracking-copy controls reject. This is an explicitly different angular
approximation, with no CE fitting. The new experiment has a declared 40 GiB
total-history storage bound and an 18860-second per-case wall bound; the earlier
sealed caps are preserved. It took 1119.98 seconds and 11 full maps, with all
97 native/host stages passing. The final original three defects are 4.62e-9
(reactivity), 4.96e-7 (leakage) and 5.75e-8 (amplitude), all below 5e-7. The
rebuilt common basis has exactly the previous pinned identity. Its saved REAL64
k is 1.406687825 and all 35520 scalar entries are positive. The read-only evidence
in `artifacts/axial-material-qualified-AAA-white-trace-reference-diagnostic-20261004/`
checks the full fresh fixed point against the complete saved long-generation
reference, retaining the same original thresholds. Source convergence, block
stability, k, physical-input equivalence and signed-current/accounting/symmetry
checks PASS. The reactivity difference is -279.36 pcm against 523.86 pcm allowed.
Flux L2 and fuel-fraction diagnostic means are 0.4570% and 3.2723%, while their
95% upper limits are 1.3200% and 5.3287%. The reference's original half-target
statistical-resolution screen remains INCONCLUSIVE, so both shape requirements
remain INCONCLUSIVE and the actual ABA guard rejects this evidence.
The sealed [AAA stage report](artifacts/axial-material-qualified-AAA-white-trace-reference-diagnostic-20261004/closeout/REPORT.txt)
records these actual results and the still-running next-stage reference;
it is not a completion or physical-accuracy certificate.

A separate formal precision reference has completed in
`artifacts/axial-material-ce-qualified-AAA-white-trace-precision-specpin-20261004/`.
It preserves the native ordinary sampler, independent initial source, seed,
100 inactive batches, 10000 particles per generation and 10 generations per
batch, with an explicitly declared increase from 250 to 2000 active batches.
All 2000 consecutive statepoints and both 21000-generation histories are
required, with the same numerical engineering and statistical gates and no
discarding or automatic retry. The new 210-million-history run has a fixed
64800-second cap, one thread, the 40 GiB history budget and 8 GiB minimum free
space. This is a fresh initial-source run with the original seed; archived
shorter samples are not combined into it. A missing direct CaseSpec file pin
caused an earlier preparation to be rejected before any native claim or
sampler; its frozen files and rejection are retained in the first
`axial-material-ce-qualified-AAA-white-trace-precision-20261004/` directory.
The new version adds that file pin and passed the actual native preflight.
All 2000 consecutive active statepoints and both 21000-generation histories
completed normally in 46758.57 timer seconds, within the unchanged 64800-second
cap. The frozen original-threshold serial analysis completed all three steps
in 41.12 seconds. Source convergence, block stability, statistical resolution,
k, scalar flux, physical-input equivalence and current/accounting/symmetry
checks PASS. Fuel nu-fission accuracy FAILS: its maximum discrepancy is 3.4758%,
with the original conservative block-bootstrap bounds [3.2048%, 4.2162%] against
3%. These engineering bounds remain conditional on the observed stationarity
and the declared block lengths. The scalar-flux L2 is 0.5398%, with a 0.6993%
upper bound against 1%. The reactivity difference is -283.77 pcm against the
original 507.95 pcm allowance.

The separately sealed [complete precision report](artifacts/axial-material-AAA-white-trace-precision-closeout-20261005/REPORT.txt)
reverifies native/analysis output hashes, every active statepoint identity,
the original eight-gate assessment and actual original ABA guard rejection.
The assessment remains `AAA_REFERENCE_NOT_QUALIFIED`; no qualification receipt
or ABA execution directory exists. The maximum saved point discrepancy occurs
in fuel region 7, axial cell 1. All four fuel regions have end-cell excesses
between 3.2034% and 3.4758%; the largest interior point discrepancy is 0.8657%.
This localizes the error but does not prove a numerical or model cause.
Reported total axial escape per nu-fission is 0.01405363 in SPOT and 0.01000432
in CE; this has no separate accuracy gate and is not a complete neutron balance.
The next work is an independently declared axial/angular convergence study
with the same physical inputs and original acceptance thresholds, followed by
any required full coupled and independent-accuracy validation. Numerical
convergence and independent accuracy remain separate admissions. The full
AAA/ABA objective is still incomplete.

A separately declared 12/24/48-cell frozen-radial white-trace mesh study completed
in `artifacts/axial-material-AAA-white-trace-mesh-convergence-20261005/`.
It binds the actual failed precision assessment and the final full white AAA
radial operator, common basis and physical macrolib. Only the isolated native
12/24/48 numerical-layout guards and one fixed-package storage integer change;
the original SN8 angular formula and every other native source word are
preserved. The actual compiled matrix is byte-exact with the previous white
matrix and agrees with its independent Python formula to 1.11e-16. Three valid
layout controls and all seven malformed-input refusals passed. Before each
cold axial solve, all 3330 radial/basis records, actual tracking/storage
dimensions and inherited tracking records passed. Native inner gates,
REAL64 positivity and the original signed-current/accounting/symmetry rules
remain unchanged. Fine-cell rates are summed conservatively into the original
12 comparison cells with one global nu-fission denominator per state. The
5400-second total bound, per-layout solve bounds of 300/1200/3000 seconds,
single thread, no retries, unchanged 40 GiB total-history budget and 8 GiB
minimum free space are predeclared. This is three cold axial solves only;
full coupling and independent original-rule accuracy remain pending. No mesh
is selected to fit CE and no accuracy qualification follows from this study.
All twenty stages passed in 689.077 seconds. The 12-to-24 and 24-to-48
reactivity changes are +8.3413 and +2.1242 pcm; corresponding fuel-fraction
changes are 0.1598% and 0.0855%. Diagnostic maximum differences from the saved
complete CE means are 3.4764%, 3.4886% and 3.4001%, all at fuel region 7,
original axial cell 1. Thus the observed mesh changes decrease, but no cold
mesh has established a qualified full coupled candidate. The separately
sealed [mesh closeout report](artifacts/axial-material-AAA-white-trace-mesh-closeout-20261005/REPORT.txt)
rechecks all 74 declared input pins, 85 output pins, original saved-state
checks, 3330 radial/basis records per case and all conservative original-cell
sums. It preserves the original unqualified AAA assessment.

A new frozen angular-order study completed in
`artifacts/axial-material-AAA-white-trace-angular-convergence-20261005/`.
It fixes the mesh at 48 cells and reuses the actual completed SN8 state without
another transport solve; only SN16 and SN32 cold axial solves are new. The
isolated native SN scope guards admit exactly 8/16/32, while the angular kernel
formula, physical inputs, rank-one boundary trace and original numerical and
accuracy thresholds remain unchanged. Before solving, actual compiled SN8
must reproduce the original matrix byte-for-byte; each compiled grid must
match the same analytic formula and conservative positive-semidefinite model.
All seven original malformed controls plus undeclared SN12 rejection and the
exact declared mesh/order configuration controls are required. The unchanged
radial/basis records, exact tracking-copy admission and one-word storage
adaptation remain mandatory. Its declaration binds the completed mesh outputs
and closeout seal, fixes a 14400-second total cap and 3600/9600-second solve
caps, one thread and child, no retries, 40 GiB total-history storage and 8 GiB
minimum free space. These are numerical convergence diagnostics; full coupling,
all original independent accuracy gates and ABA admission remain pending.
All eighteen stages passed in 3299.228 seconds; the new SN16 and SN32 solves
took 757.940 and 2532.754 seconds. Both saved states retain 142080 strictly
positive scalar group entries and pass all original saved-state numerical,
current/accounting and symmetry rules. The SN8-to-SN16 and SN16-to-SN32
reactivity changes are -17.3800 and -3.3886 pcm; the fuel-fraction changes
decrease from 0.4368% to 0.0976%. Diagnostic maximum differences from the
complete CE means increase from 3.4001% to 3.8517% and 3.9531%, again at
fuel region 7, original cell 1. Coarsening the numerical setting to improve
agreement would not establish convergence or independent accuracy. The
sealed [angular closeout report](artifacts/axial-material-AAA-white-trace-angular-closeout-20261005/REPORT.txt)
rechecks 164 input pins, 74 outputs, all three compiled analytic kernels,
unchanged saved-state rules, 3330 radial/basis records per setting and all
conservative original-cell sums. The original full AAA assessment remains
unqualified. The separately declared complete coupled AAA validation at the
finest studied 48-cell/SN32 setting and all original independent gates have now
completed, as recorded below; the cold point comparisons cannot admit ABA.

The fresh complete 48-cell/SN32 AAA coupling run has completed in
`artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/`.
Its declaration and prepared inventory are separately frozen; the actual fresh
common basis passed byte-exact comparison of all 4456 leaf records against the
admitted SN32 basis. Original material inputs, rank, analytic white formula,
coupling gates and independent accuracy thresholds remain unchanged. This new
trial declares a 43200-second total limit, 4200-second axial-child limits,
one thread and numeric child, no retries, a 96 GiB total-history cap and 8 GiB
minimum free space. The storage forecast includes both fresh cases and a later
independent ABA reference; all previous caps and attempts remain preserved.
The earlier static refined prototype was rejected before any output or
transport: Python 3.12/NumPy 2.4.3 reproduced one diagnostic at a different last
bit. The environment-pinned version retains the original exact comparison and
binds Python 3.14.4/NumPy 2.4.4 plus 430 dependency identities. Both original
A/B replays, actual preflight, preparation and source-equivalence checks passed.
Wrong replay environments and the earlier failed independent AAA assessment
were rejected before a case claim. The completed refined AAA still has no
independent accuracy qualification, and no ABA case has started.
The actual fresh bootstrap axial solve passed in 2533.994 seconds, below its
4200-second cap; the bootstrap radial solve passed in 55.604 seconds and native
B2I initial-state sealing passed in 1.908 seconds. The run completed 12 coupling
maps and 105 passing stages in 4026.208 seconds, first reaching MET at map 12.
All 15 sealed stage directories were
verified. The final RRHO/RLEAK/RA defects are 4.390e-9/4.237e-7/5.723e-8,
each below the unchanged 5e-7 numerical gate. The resulting `VALID_MET` is a
complete numerical fixed point; it does not establish independent accuracy.
The fixed observation projection is separately frozen in the admission root
as `refined_observation_projection_recipe.json`. Its read-only precheck uses
the retained actual cold48_sn32 data: all 96 four-cell sums conserve complete
volume, scalar-flux and nu-fission totals exactly. Missing/duplicate cells,
nonpositive group entries, local normalization and a material change inside
one observation bin are all rejected before any projected output. The actual
completed native export and projection now also passed: all 142080 fine scalar
entries are positive, and complete fine-grid current/positivity/telescoping/
symmetry checks precede the original 96-cell/13-plane observation view. Volume,
scalar-flux and nu-fission integral totals are conserved exactly. No bin is
removed and no local normalization is applied.
The refined saved-MET export is also declared by binding only the new prepared
inventory and output paths into the unchanged export procedure. Its actual
premature invocation against the running AAA was rejected before output or an
export child. A separate physical-review helper checked the actual startup
TRACK: all material owners, original radial areas/vacuum and admitted SN32
quadrature match; every four-cell physical volume sums exactly to its original
cell volume. Its final-review call likewise rejects the running case. These
startup checks did not issue a completed fixed-point input-equivalence report.
The final physical review has now passed against the actual completed export,
MICROLIB material records and original independent reference contract.
The frozen `refined_reference_analysis_recipe.json` binds the complete retained
independent sample and original analysis implementations, with all eight
original gates, every consecutive active statepoint and complete raw/batched
histories required. The corresponding bounded analysis preparer's source
precheck passed. The original statistical/current rule dictionaries match
exactly except the comparison-spec identity; the complete fine rules differ
only by their actual cell count. Original collector report-verification
functions remain identical, and all original scientific conditions and full
statepoint/history checks are retained with the new experiment bindings and
additional fine-data admission. Premature preparation against the then-running
AAA was rejected before output or an analysis child. The first completed-state
analysis attempt failed during executor construction before any analysis child
because the executor was given a case subdirectory instead of its work root;
that source, declaration and failure remain preserved. A separately frozen
`refined-reference-hostpath` analysis corrects only this execution-path binding.
Its actual three analysis steps completed in 43.167 seconds under the original
120-second serial limit, using every original active statepoint and history.

The actual refined assessment is `AAA_REFERENCE_NOT_QUALIFIED`: 7 of 8 original
checks pass and `nu_fission` fails. The reference statistics are adequate.
The normalized scalar-flux L2 point error is 0.5854%, with a conservative 95%
upper bound of 0.7401%, below the original 1% gate. The fuel nu-fission maximum
point error is 3.9525%; its conservative interval is [3.6802%, 4.6964%], above
the original 3% gate. Both predeclared block schemes have lower bounds above
3%. The reactivity difference is -294.072 pcm, within the original 507.951 pcm
allowance. The largest point error is region 7, original axial cell 1; all fuel
end cells are high by 3.6789%-3.9525%, whereas the largest interior-cell error
is 0.8679%. Spatial localization alone does not establish the cause.
The actual unchanged ABA guard rejects this refined assessment before any ABA
directory or transport. The separately sealed [complete refined report](artifacts/axial-material-AAA-white-trace-refined-closeout-20261005/REPORT.txt)
and all-96-cell CSV retain the failed gate. Mesh/angular refinement and full
coupling have not resolved it. Next is a model/reduction/reaction-data audit
with fixed physical inputs and unchanged accuracy gates; the AAA/ABA objective
remains incomplete. Cross-method currents remain report-only, and there is no
complete absorption/source particle-balance qualification.

The separately bounded [actual radial off-space diagnostic](artifacts/axial-material-AAA-white-trace-refined-radial-offspace-sequential-20261005/REPORT.txt)
has completed on all 1110 returned REAL64 radial fields. Their closed-archive
copies and REAL32 mirrors are byte-exact, and every stored common-basis Gram
is reproduced exactly using the native sequential accumulation convention.
Five analytic projection fixtures and five malformed-input rejections pass.
The current-field volume/height-weighted off-space norm is 0.002639%; the three
planes give 0.002632%, 0.002643% and 0.002632%. The largest individual group
ratio is 1.092757% at group 294, plane 3, with an overall squared-norm share of
1.99735e-22. All three singular values are retained: 353 groups have a resolved
second direction under the original REAL32 input-resolution screen; groups
1-17 do not. This is a representation diagnostic for the actual returned
radial fields, not a reaction-rate error bound, rank selection or CE accuracy
qualification. The first diagnostic's noncanonical descriptor rejection and
the second version's different summation-order rejection remain preserved;
the final version keeps exact Gram equality and changes no native input.

The [saved-mean rate/flux diagnostic](artifacts/axial-material-AAA-white-trace-refined-rate-flux-diagnostic-20261005/REPORT.txt)
also retains all 96 cells and the original global normalization. Its
multiplicative identity separates the existing integral-flux ratio from the
effective spectrum-weighted nu-fission coefficient ratio. Fuel end-cell
integral flux is high by 3.4717%-3.7343%, while the effective coefficient is
high by 0.2002%-0.2133%. These are descriptive sample-mean factors without
new confidence intervals or acceptance gates. They prioritize the end-cell
flux and white-boundary closure audit; they do not establish an additive
causal attribution or exclude spectral, data-processing or reduction effects.
The independent fuel nu-fission gate remains failed, and ABA remains unstarted.

The separately sealed [same-data native odd-response comparison](artifacts/axial-material-AAA-white-trace-refined-native-odd-response-20261005/REPORT.txt)
has completed 39 fresh flights on the final AAA first-plane TRACK/SYSTEM and
original rays, with the unchanged signed native host. Groups 51, 61 and 98
retain the prior directional-probe selection. Six native boundary coordinates
measure the common white-return block; fresh positive paired sources at the
solved common inflows independently verify its action, parity and closure to
2.74e-14 or better. The raw collision/white balance is below 2.48e-8, within
the original 1e-6 screen. All 27 sealed files and 472 declared inputs have
been verified. On the identical native angular grid, the conditional
constant-Na-trace model overpredicts the projected odd collision response by
48.9001%, 43.0746% and 13.3310%. Its SN32-versus-matched-grid changes are
2.1454%, 1.7218% and 0.5079%, respectively. This is a zero-gradient collision
response comparison, without scattering/fission iteration or axial
propagation. It identifies a local model discrepancy; it does not attribute
the full CE end-cell error, provide a fitted correction or qualify AAA/ABA.
The next separately sealed [complete current-data angular collision response](artifacts/axial-material-AAA-white-trace-refined-native-angular-response-20261005/REPORT.txt)
has also completed: 438 native flights measure all 64 independent
angular-region source coordinates and six common boundary amplitudes in each
of the same three groups. Fresh flights verify every white-return source
column and six positive holdouts, retaining the complete fields before
projection. Maximum independent action error is 1.73e-14, raw collision
balance is below 7.68e-8, and the original odd response is reproduced to
4.40e-16. All 28 sealed files and 905 declared inputs verify. For fixed-basis
angular source coordinates, the volume/angular-weighted full-field off-space
norms range from 3.8977%-9.5448% in group 51, 4.3944%-11.9865% in group 61,
and 10.5674%-25.5388% in group 98. These response-field norms describe different
inputs from the final scalar radial-field diagnostic; neither bounds the
coupled CE error. The full response and its discarded fields remain saved.
The projected eight-angle response is positive and its algebraic inverse has
nonpositive off-diagonal entries and positive row sums in these groups. These
are local zero-gradient algebraic facts, not a unique axial propagation law.
The separately sealed [current-data finite-height input pilot](artifacts/axial-material-AAA-white-trace-refined-layered-input-pilot-20261005/REPORT.txt)
has completed 1536 physical-source states on 16 original records selected
at equally spaced inventory indices, using 20 cm height, four axial layers,
all four native polar nodes and both planar/axial directions. All 11,364
current geometric ray records, including original weights, region sequences,
lengths and indices, match the sealed prior geometry byte-exactly. The old
cross sections differ from the current group totals by as much as 0.0370,
0.0704 and 0.3401 cm^-1, respectively, so no old physical response is reused.
The sealed exact-exponential kernel receives the current totals in fresh
flights. The complete source, radial/axial input, local field and face
coordinates pass positivity, primitive/cell/global balance, constant-field,
source assembly and 16/32-order checks; maximum full-field order change is
6.46e-15. Two independent decimal rectangle references at orders 64/96
agree with the worker's complete fields to 3.38e-15 or better. The bounded
run finished in 12.106 seconds, and all 15 sealed files plus 1625 declared
inputs verify. The reference adapter pins its existing Python 3.12.13,
NumPy 2.4.3 and SciPy 1.17.1 environment. This establishes the selected
current-data interface pilot only. The complete current-data inventory,
finite-height common-white response, propagation closure and coupled
scattering/fission accuracy still require separate execution and validation.
The [full-inventory current-data finite-height response](artifacts/axial-material-AAA-white-trace-refined-layered-full-20261005/admission.json)
has completed. Its declaration is pinned to
`f032eee5a6dfb9844a57043d1a357a8bfe383f2d6c2c71761841717f3ed6c94b`.
The maximum geometric-work batch, p0/H20/Nz4 at original indices 3840-4095,
completed 6144 physical states and 405504 source-coordinate evaluations. Its
complete local-field order difference is 1.031e-14; all 15 scientific files
are byte-identical on a fresh complete replay. Actual own-child monitoring
records 23.323/22.054 seconds and 210.844/197.281 MiB for primary/replay.
Resource admission passed before the remaining inventory started. The
work-scaled total forecast is 15392.7 seconds including actual preflight time
and remaining-stage reserves, within the declared 21600-second ceiling;
this is an estimate, not completion evidence. The complete same-topology
uncompressed primary bound, new controls and reporting reserves forecast
62612284430 bytes for all tracked history, within the 96-GiB history bound.
The serial schedule retains 180 primary and 180 complete replay batches,
four independent inventory audits with 48 complete-field references, and
geometric white-return verification at the original gates. Current XMU,
all 96 native azimuth pairs and reconstructed MOCCHR harmonic words have
also been independently verified byte-exact before using saved in-plane
current weights. Own-child RSS is monitored during execution at the original
512-MiB cap; a real oversized child was rejected and terminated in an isolated
guard control. The actual full family has completed all 368 stages with
180 primary and 180 independently recomputed byte-replay batches. Its 48
worst-state independent complete-field references have maximum relative
error 1.49214e-14; geometric-white physical/closure maxima are
2.22690e-14/8.47896e-16. The parent completed in 7649.998 seconds and the
maximum sampled child RSS was 438.797 MiB. An independent final read verified
all 4243 sealed files, 1659 pinned inputs and every completed watchdog.
The final seal SHA256 is
`67a1e9e18e180c07f7316181966ed12793f0979c2bdb32b58adcc5407bdd1de0`.
This independently samples 48 worst states; it does not claim independent
integration of every physical state. Completion of this
three-group H20/Nz4 fixed-source family does not qualify 370-group/150-cm
scattering/fission coupling, a local inverse propagation model or AAA/ABA.
AAA remains unqualified and ABA remains unstarted. The subsequent comparison uses
identical source/grid/boundaries to test the conditional trace and a separately
declared zero-gradient-inverse propagation candidate against the completed
finite-height response, preserving every native field before projection.
The new [eight-angle candidate](axial_material/angular_collision_slab_candidate.py),
[independent expanded-equation reference](axial_material/angular_collision_slab_expanded_reference.py),
[mathematical control auditor](axial_material/verify_angular_collision_slab_candidate.py),
and [finite-height comparison helpers](axial_material/compare_refined_AAA_layered_propagation.py)
were frozen for the separately declared comparison family, declaration SHA256
`90231347c490db1526f656eba18bacbd0604a9089ff78a06e5064d4f8ac980d8`.
The candidate solves the explicitly supplied algebraic H with positive
characteristic flight and constant internal-cell coupling sources. It requires
explicit native angular weights and keeps all means, shared faces, signed
currents and end escape. The independent reference retains means and faces as
separate unknowns, with 80-digit Decimal characteristic primitives. Static
review corrected thin-cell mean/restriction underflow and nonfinite accounting
checks before any declaration. Planned mathematical controls include analytic
void/diagonal cases, all 32 coarse angular/layer sources and six positive
holdouts, angular permutation/reflection and independent expanded-equation
checks: 20 case pairs/40 actual solves and 11 required rejection controls,
with 1024-digit independent diagonal/void analytic witnesses. The actual
first mathematical stage completed `void_m1` and `diagonal_m1`, then rejected
the independent expanded solution in `void_m4`: a nonzero characteristic
defect had an exactly zero accounting scale. Five returned solution archives
and both completed control audits are retained in the terminal failed family;
the `void_m4` expanded solve raised before returning. No reference/model stages
executed, and no final comparison seal exists. The comparison preserves all
native angular/region/layer fields before using the unchanged nonunit-Gram
rank1 test, and explicitly permutes the two native state orders. Its preset
internal subdivisions 1/2/4/8/16/32 report discretization changes separately
from native-response differences; neither small equation residuals nor a
zero-gradient response inverse supplies continuous or native propagation,
coupled AAA or ABA qualification. The new
[bounded comparison driver](axial_material/qualify_refined_AAA_layered_propagation.py)
and [complete archive auditor](axial_material/audit_refined_AAA_layered_propagation.py)
were part of that frozen family. The failed family and its six sources remain
unchanged; no in-place retry or threshold relaxation is allowed.
The driver requires the actual completed full-family seal before preparation;
it declares 11 serial stages, a 7200-second total budget, 600 seconds and
512 MiB per child, one numerical child/thread, no retry, and conservative
uncompressed storage admission against all tracked history. Its planned
56 candidate/reference case pairs contain 112 actual mathematical linear
solves and 3800 RHS columns. Three actions of the previously completed native
response are recorded separately. Returned candidate and expanded solutions
are archived before judging their residuals, and the final audit checks the
395 scientific/witness files and every coordinate. Existing numerical solver
modules, their actual BLAS/LAPACK library chain and aliases, and Decimal runtime
are pinned for this separate family. Static peer review and syntax checks do
not count as numerical evidence. The new
[causal expanded reference](axial_material/angular_collision_slab_expanded_reference_causal.py),
[control stage](axial_material/verify_angular_collision_slab_candidate_causal.py),
[comparison helper](axial_material/compare_refined_AAA_layered_propagation_causal.py),
[driver](axial_material/qualify_refined_AAA_layered_propagation_causal.py), and
[auditor](axial_material/audit_refined_AAA_layered_propagation_causal.py)
were frozen for a separate family, declaration SHA256
`f4a9ecd37a8b224a22869f2d8e670c26d7e8d2cb7af28ba63ecfaeb802dd04b2`.
They retain the exact original expanded equations
and pair each equation with its unknown in physical upstream order, with
natural factorization and no numerical pivot/equilibration. Both the original
and actual permuted systems, RHS, solutions, permutations, finite positive
pivots and factorization settings are archived. Exact vacuum/positivity,
zero-scale rejection and all original residual gates remain. The failed
predecessor namespace and its rejection are pinned; no prior solve is counted
toward the new 112 solves. An additional 128-MiB conservative archive reserve
is declared. The actual new mathematical stage passed all 20 case pairs,
40 actual linear solves and 11 rejection controls, including the previously
rejected `void_m4`. All three native reference stages and both group-51 model
comparisons completed. The seventh stage, group-61 trace at subdivision 16,
failed the unchanged local directional-cell residual criterion; the parent
terminated with failure and no final comparison seal or final archive audit.
The returned field at source 27, angle 5, fine cell 51 has a recorded relative
residual 1.22925e-10 above 1e-10. A separate 100-digit calculation using the
actual archived double inputs gives 1.25256e-10, also failing: more precise
summation alone does not resolve the criterion. Both failed families and their
sources remain frozen. For group 51 at subdivision 32, projected-mean native
differences are 3.036--29.109% for trace and 3.197--14.105% for reduced; these
are partial diagnostics from an unsealed failed family, not qualifications or
a rule for choosing a production model. Neither local hypothesis establishes
the native finite-height propagation law. Changing the residual denominator
to sum unnetted collision loss/gain would change acceptance normalization;
any such offline analysis must retain the original FAIL and cannot qualify
AAA or admit ABA. The completed mathematical controls qualify only the
declared program checks.

The actual frozen [production variant](artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/conditional_white_receiver_variant.json)
binds the derived 48-layer/SN32 receiver. Its
[compiled equation source](artifacts/axial-material-AAA-white-trace-angular-convergence-20261005/build/SPOT1P64.f90)
retains the nonunit Gram, total coefficient, Legendre scattering blocks,
radial feedback and signed streaming term `mu*G`. Both comparison hypotheses
omit the production scattering/radial-feedback blocks. Comparison sources
are explicit angular densities lifted as `b_r*q_s`; production external sources
are Legendre moments reconstructed with `(2*l-1)*P_l/2`. For a hypothetical
identical eight-angle pure-P0 rule, `w=2*omega` implies production angular
density is half the native angular density while their physical scalar flux
agrees. This is a convention derivation, not a numerically verified interface
control or permission to rescale the supplied weights/Gram. A subsequent
production repair must retain the full actual source/collision/streaming
contract, first preserve the frozen map012 equation and source behavior, and
then justify any changed closure from the completed response evidence. The
eight-angle inverse cannot be substituted directly into the 370-group/150-cm
coupled calculation or counted as qualified AAA/ABA evidence.

The separately declared [offline native surface-trace analysis](axial_material/analyze_native_white_surface_trace.py)
has completed, declaration SHA256
`af777c910014b6a00b3b04e7b7525bc6e2a431087fe27c666be9bc2e0ce83530`,
output seal SHA256
`fb70194665e13a851744579dfe02bc678a1a53f214e33f06187b1899eb77bd4f`.
It reads the sealed three-group H20/N4 operators and applies all 32 angular/layer
unit sources plus six positive controls, with zero fresh transport flights or
linear solves. Actual outgoing side trace is outgoing angular current divided
by the same geometric incoming measure; it is compared to `b_Na*a_s,z`, with
complete native region fields retained before the frozen `W*b/G` projection.
White closure, scalar and signed-current reconstruction all pass the original
5e-12 gate (maximum 2.947e-15). The local white weak-wall contribution evaluated
on this native volume field differs from the actual side-current contribution
by weighted L2 ranges 33.534--41.363%, 31.562--40.640% and 14.488--35.001% for
groups 51, 61 and 98 respectively. The separate geometric-versus-ideal wall
measure discrepancy is 4.46234e-5. These are diagnostic model differences,
with no model accuracy acceptance gate or coefficient selection; they do not
attribute the production CE error or qualify SN32/48-layer AAA. The parent
completed in 1.568 seconds with sampled child RSS 93.25 MiB; all 14 sealed files
and the terminal watchdog were independently checked. Both earlier propagation
comparisons remain FAILED, AAA remains unqualified and ABA remains unstarted.

The [independent binary review](axial_material/production_source_factor_binary_review.json)
of the pinned production binary and its linked
`FLU2DR64.o` now shows that the executable still contains the old intergroup
scattering-source `(2*IAL+1)` multipliers, despite their removal from current
source. Co-pinning current source is not proof that it produced the linked
object. The older source at Git revision `299546c` has SHA256
`90bedc3f7cc4d320355dbbf43988ca8fb43e59dbee493a7f19fa8c050c42e8a5`;
the actual library object has SHA256
`4ba03f8b762eb1936118b35b5196a3257d151e5564cdb0fe77a41d9b36b6d175`.
The actual sender and receiver both apply the Legendre angular factor: relative
to the declared raw-moment contract, cross-group P1 is multiplied by 3 and P2
by 5 in excess, while P0 is unchanged. This confirms an arithmetic/interface
defect; its contribution to the final AAA discrepancy is not yet quantified.
The separate [capture-only replay](axial_material/prepare_refined_AAA_angular_capture.py)
has completed under declaration SHA256
`6ed345f39f4ddab3299b2845877f10903f38fe89d9f9a5ebf875acadd3d3ce2b`,
output seal SHA256
`16f67ec74e41d3282a7e90fe342e0165c81a8fb97a6cfc1cd72615e6a9ac9c0a`.
It restored the historical sender arithmetic in an isolated build and added
read-only callbacks; every scientific XSM record of map012 is word-exact,
including all 370 groups, all three raw moments, currents and keff. The actual
REAL64 S2/qext, 32-angle means/shared faces, projected coefficients, raw
unfactored blocks and pre/post publication normalization are retained.
All 136 dispatches are archived; every group's last call is the predeclared
outer/inner terminal 3/1. Actual rank1 does not enable the diagonal-coordinate
factor cache: each native block rebuild was retained or compared byte-exact
to its first assembly without changing the computational path. Actual state
metadata confirms ITPIJ=1, NANIS=2, NDIM=1 and INSB=1, so self-scattering source
reduction is inactive. The source and field both reproduce the original one
global normalization operation exactly. The minimum physical angular cell
field is 9.58270e-17 and all physical shared faces are nonnegative; negative
modal coordinates are consistent with the original negative basis orientation
and are not negative physical flux. The maximum original matrix diagnostic
residual is 8.34257e-16. All six bounded stages passed in 65.182 seconds,
maximum sampled child RSS 405.094 MiB; all 1897 sealed files, 1483 raw capture
files and six watchdogs were independently checked. This qualifies archival
replay only. Full coupled AAA validation must still pass the original gates
before ABA can start.

The isolated [source-factor build](axial_material/prepare_qualified_AB_source_factor_production.py)
has completed under declaration SHA256
`a806accf06c8c57b330b89f1f0e9ec3cfa19f0e0c51edc200a38a66da3d18a77`,
seal SHA256
`2a005852d49e4929e05b6835d5b8a51f9ce68afb6f15fc665fb5e7bd7547ed1e`.
Only the two SPOT/NDIM1 intergroup source entries remove the extra Legendre
multiplier; the original self-reduction, non-1D/non-SPOT arithmetic, receiver,
white closure, quadrature and other production objects are retained.
Both literal source entries passed 384 comparison rows (768 old/new scalar
calls); the actual frozen receiver passed 14 synthetic interface calls with
the original signed basis, explicitly nonunit Gram and independent 48-cell
diamond reference. The largest complete field relative error was
2.71197e-15, below the original strict 5e-12 gate. Complete independent field
witnesses and raw controls are saved before the comparison gates. All six
stages passed in 50.419 seconds, sampled child RSS 27.109 MiB; the exact
36-file seal namespace and all hashes were independently verified. This
admits the corrected runtime as a production input only, with AAA accuracy
and ABA admission still false. The separate
[fresh coupled factory](axial_material/prepare_qualified_AB_source_factor_coupling.py)
retains fresh A/B/A training, cold bootstrap, at most 100 maps and 43200
seconds per case, original physical inputs and all eight independent gates.
The original full 2000-batch CE sample must be rebound to the actual new AAA
results before any new accuracy qualification.

The fresh source-factor trial was declared with SHA256
`f8548506e3086a581251ea15860e687a96ee2ca79f27ecbfbeae4f7c17e6fa99`
and prepared with SHA256
`d461ff6f7c7917674ca143c307ebe2a9e70337184e0429d061b156824dfaf761`.
Its complete cold AAA run returned zero: all 105 stages passed and map 12
met the unchanged outer gate (RRHO 4.38957e-9, RLEAK 4.23715e-7,
RA 5.72268e-8). The actual final status SHA256 is
`b7f7abb2c39fe8675d11a88b42fd47698b966cd8df7bbd2018b34b84a4143b10`.
All 391 file entries across the 15 archive/training/bootstrap/map seals were
independently hashed. This is numerical convergence only. The
[reference reassessment factory](axial_material/prepare_qualified_AAA_source_factor_reference_analysis.py)
has now completed under declaration SHA256
`804a232085e8fc0ddc379db7df865302c6bae717171c278196aa5e323b012d9e`
and seal SHA256
`49b927dc3628d5a998373152adbdb7897b695c4f8479c20801c8fe86596daa89`.
Its six stages passed, actual full closeout took 72.466 seconds and maximum
sampled child RSS was 281.594 MiB. All 49 sealed files and the actual external
exit-zero/full-stdout receipt were independently retained and checked.
The reference factory retains the actual fine-state export,
physical identity check, fixed conservative observation projection and all
2000 original active reference statepoints. ABA also requires an external
receipt written after Root observes the actual reference command return zero,
with the complete stdout, final resource/time checks and frozen identities.
The original eight-gate assessment is still `AAA_REFERENCE_NOT_QUALIFIED`:
seven checks pass, but the fuel nu-fission maximum point discrepancy remains
3.952526%, with conservative 95% upper bound 4.696366% and 5% lower bound
3.680246%, above the unchanged 3% target. Scalar-flux L2 is 0.585383%
(95% upper 0.740138%) and reactivity difference is -294.072 pcm, both passing.
No pending or formal qualification receipt exists; ABA remains unstarted.
The actual new and old complete map-12 closed axial files have the identical
SHA256 `fcb6e4144a05d943f5a54637c0124ec59498b7176ca077db295f0878ef60e01a`,
and all fine/projected export files also match byte for byte. The exporter and
statistics commands bind the actual new files and authoritative REAL64 fields.
The separate [compiled-selector review](axial_material/production_moment_order_binary_review.json),
SHA256 `86a1556f5759bb9475ca0cc40b31cd50031fee78f23eb684cb5dd3dc1730c41a`,
found a second stale compiled entry: `FLU`
still reads spatial TRACK slots 9/10 for NLF/NANI, although current source
reads the angular slots 15/16. The actual spatial order is one, making the
intergroup source loops process only order zero, for which the multiplier is
one in both runtimes. Existing capture records NFUNL, not sender NLF; it
cannot establish that the first-order or second-order source entries ran.
The proof binds the actual archive object, executable instructions, selector
argument path and frozen TRACK values. It does not establish whole-file
original compiled-source/Git identity or quantify the independent CE error.
A complete 370-group activity audit has now finished and received actual
external-terminal admission as a read-only diagnostic. Its first metadata-only declaration preflight
refused a 20,475,228-byte forecast against the 16 MiB reservation, before creating
any declaration or starting a diagnostic worker. Before freezing, the source was
revised to retain every original record through lossless compression,
with byte-for-byte decompression checks and the same storage limit.
The next declaration preflight passed that compressed-record forecast, but
refused a newly added whole-project scope of 113,354,742,526 bytes against
96 GiB, again before creating the source root or starting a worker. Independent
review then recovered the original contract: the 96 GiB cap covers this axial
experiment family's explicit history roots; existing material/native jobs
retain their separate budgets. At that preflight the axial family occupied
64,260,336,358 bytes, and unrelated native histories occupy 49,094,406,168 bytes.
The frozen activity retains the complete declared family at its admission time;
the new build and coupling entries retain every declared root and continuously
include every current axial-family root. The 96 GiB family cap, whole-disk
8 GiB free-space floor, read-only native dependency pins and all existing files
remain intact. These are the original family's accounting boundaries, not an
increase in its cap or a deletion of unrelated histories.
The [activity findings](artifacts/axial-material-source-factor-activity-20261006/audit/findings.json)
bind 6,301 losslessly recovered original records and complete scattering and
mapping inventories. They count 925,350 nonzero high-order intergroup entries,
but zero such region operations admitted by the actual old compiled sender.
The entire diagnostic and closeout took 20.233 seconds, with 88.734375 MiB
maximum sampled child RSS and 7,679,866 bytes across source and output roots.
Saved final operands are diagnostic evidence; they do not replay the exact
internal source slot or qualify a coupled result.

The separate [moment-order build](axial_material/prepare_qualified_AB_moment_order_production.py)
completed all six stages and actual external-terminal admission. It recompiles
only the private FLU entry to use angular slots 15/16 and clamp NANIS, retaining
the sealed source-factor object and unchanged physical/scientific inputs.
Its 112 control rows, 224 selector calls, 192 source-unit calls and actual
object/executable instructions pass; the predecessor's receiver controls are
explicitly inherited. Full closeout took 140.532 seconds, maximum sampled child
RSS was 33.21875 MiB, and source plus output occupied 76,696,684 bytes.
This proves runtime-input readiness, not full FLU transport or AAA accuracy.
The new runtime SHA256 is
`a769c215a5a34f471ce1d744080c457cc4e54998256b73f6d081abfd5c63019e`.

The [new cold AAA factory](axial_material/prepare_qualified_AB_moment_order_coupling.py)
was declared and prepared successfully; prepared SHA256 is
`3302555dde11034a8875fa61d3f90ba89ed9c2704df8e80a3ca06e831d61e8a0`.
Its actual command returned exit 1 in the independent
`axial-material-production-qualified-AB-moment-order-20261006` root:
the first axial bootstrap exceeded the original 4200-second cap. Six preceding
stages passed, but bootstrap has no success seal and zero maps were completed.
The actual failed status SHA256 is
`baffb23ffe1299b22f1e609491df6003c3777ef57291e18185550b4c758ddff9`.
The complete terminated log contains the expected selector 32/3/2/3/1,
but its quiet output does not identify the final iteration or prove a stall.
Independent archive/training namespace and output hashes pass; final resource
tail evidence is absent and cannot count as passed. The external actual
exit-one record is retained with SHA256
`4f7475d0a9056794650cb2647bb343dc722f1802aa07601993035f4daa485201`.
The failed source and all outputs remain frozen. The separate
[rank1 factor-cache build](axial_material/prepare_qualified_AB_rank1_cache_production.py)
has now actually passed all 24 guarded stages and external-terminal admission.
Its 1,146 uncached/cached source pairs compare 2,031,912 returned flux, current
and boundary values bitwise; all 14 operator-identity and two preallocation-cap
rejection controls pass. Full closeout took 362.820 seconds, maximum sampled
own-child RSS was 439.9375 MiB, and complete source plus output occupied
138,452,169 bytes under the original 1800/600-second, 512-MiB and 2-GiB limits.
The build seal is
`e86ee99baec88585c5965b67043658a519ebde61bb32d195fc35598970e4b39f`;
the real exit-zero Root receipt is
`c5eecbff0064a9285460c98bc01bad26ab9180a4b4e38a6186be779378ba9d96`.
This proves bounded cache controls and runtime-input readiness. It does not
prove actual full transport performance or scientific accuracy.
The [fresh cold AAA factory](axial_material/prepare_qualified_AB_rank1_cache_coupling.py)
has been declared, prepared and completed its actual fresh cold run under
the same physical inputs, iteration budget, wall caps and eight scientific gates.
Prepared SHA256 is
`7d2154e9c722eab23f4411c9a8588ed8250da658ae880298c24dfb53308656b5`.
Each actual completed axial log must
pass both the angular-selector and exact-identity cache-terminal guards.
The first complete axial bootstrap now passes both full-log guards in
1967.528 seconds under its original 4200-second cap. Radial bootstrap and its
complete seal also pass. Twelve consecutive maps and all 105 stages pass,
with final RRHO/RLEAK/RA respectively 4.4141e-9/4.3170e-7/5.7104e-8 under
the unchanged 5e-7 threshold. The actual command returned zero; elapsed time
from its recorded run claim is 4270.460 seconds under the original 43200 cap.
All 15 sealed stage directories, 391 file entries, 105 complete logs and 13
actual axial selector/cache guard pairs pass independent verification.
The actual final status SHA256 is
`03b68ebd59c7bfff9eca8f02961e1ae528bf4debf815dd23ae0d0a2cdf03051d`;
the external Root exit-zero receipt is
`942532d85e1b38c8eb74e63f9d442e717cc01e4d24ded8fa0ba5ac5be1cbeddc`.
This completes the coupled fixed point. Independent accuracy remains pending;
the separate [original-gate reference reassessment](axial_material/prepare_qualified_AAA_rank1_cache_reference_analysis.py)
was declared and prepared, but its actual analysis returned exit 1 under the
unchanged 120-second whole-run limit. Export and physical audit passed;
the projection child reached its remaining wall limit, and final closeout also
failed the total wall gate. No statistical assessment, pending qualification
or formal qualification was created. The real failed Root terminal receipt is
`6b268ee388687eb354ad56c187563f507be700ac7b8ed314489e3a9dff0abe5f`.
Its source and output remain frozen. A new entry must reduce repeated input
verification without changing actual byte checks, physical formulas, scientific
gates or the original complete-run budget. Its initial declaration precheck
rejected an obsolete provenance-field name before creating any reference root
or starting analysis; the undeclared helper was corrected to require both
actual selector and cache guards, without changing scientific functions.
No new AAA scientific qualification or ABA admission has been issued.
The [fresh input-graph reference entry](axial_material/prepare_qualified_AAA_rank1_cache_graph_reference.py)
retains the original scientific implementations and whole-run limits. Its
[byte/namespace verifier](axial_material/reference_verified_input_graph.py),
[transitive input owners](axial_material/reference_transitive_input_owners.py),
[scientific input owners](axial_material/reference_scientific_input_owners.py)
and [explicit consumer plans](axial_material/reference_consumer_input_owners.py)
passed isolated boundary and source-preservation checks. Lossless owner and
requirement tables preserve the original digests and duplicate typed edges.
Complete global input checks remain mandatory at entry and final closeout;
three children freshly verify their explicit scientific, code and proof inputs
and receive only the fields their unchanged scientific bodies consume.
Live process, environment, namespace, alias and resource checks remain required.
The read-only timing diagnostics took about 64.10 seconds for the five fresh
byte checks; consumer-process peaks were 444.92–457.70 MiB. Those diagnostics
excluded two unresolved old I/O observations and did not qualify science.
The actual declaration subsequently reran the full original admission with an
unfiltered trace, including genuine OS-probe pipe and null-device identities,
and returned exit zero. Its graph binds 21,206 canonical files totaling
49,405,668,224 bytes. The Root declaration receipt is
`53280f75f4ff183277373a14a2ba76b2bea133285ec8c350548f5385b9c56e66`;
actual preparation also returned exit zero.
The actual bounded run returned exit 1: the sandbox denied the unchanged
supervisor's `/bin/ps` memory sampling and process-group cleanup at the first
export stage. No physical audit, statistical assessment or qualification ran.
The final tail passed at 55.066 seconds and 96,669,880 SOURCE-plus-OUT bytes,
which does not override the failed supervision. Its actual failed Root receipt
is `f7f09fa94c8a6bcb07f4e2b336e3b4291022b34d9277001486e6d227d9e68d0c`.
The source and all three experiment roots are frozen, with no retry.
The separate [monitored fresh entry](axial_material/prepare_qualified_AAA_rank1_cache_monitored_graph_reference.py)
subsequently declared and prepared successfully, retaining the same supervisor,
budgets and gates. Its declaration Root receipt is
`3180c00206d95769400941b51b727e9598402128dbdf67b18c9f8b60aa7b828c`.
The actual automatically approved run completed all six supervised stages;
maximum sampled child RSS was 468.4375 MiB below 512 MiB. The inner scientific
assessment passed seven of eight original checks: fuel nu-fission point error
was 3.798223%, with conservative 5% lower bound 3.526347% and 95% upper bound
4.540959%, exceeding the original 3% target with adequate reference statistics.
Scalar-flux L2 was 0.568876% (95% upper 0.724875%) and reactivity difference
was -277.686951 pcm, both passing their original checks.
The complete final tail also exceeded the original 120-second run limit.
Actual tool exit was 1 and classification was publication failure, so those
inner results confer no terminal qualification. There is no pending or formal
qualification and no ABA admission. The real failed Root receipt is
`a6b9196a8f4d7727c6e1968c2326a3f641f388891de19a589d427f108057f47d`.
This factory and all three roots are frozen. Read-only diagnosis now separates
the observed fuel-source discrepancy from execution cost; another input-only
optimization cannot by itself make the observed scientific FAIL pass.
Historical proof bodies cannot supply a new scientific PASS. Independent full
neutron balance remains unassessed.
The [saved-data spatial diagnosis](artifacts/axial-material-AAA-rank1-cache-diagnostic-closeout-20261007/REPORT.txt)
retains all 96 observation bins and a [two-panel residual figure](artifacts/axial-material-AAA-rank1-cache-diagnostic-closeout-20261007/axial_signed_residuals.png).
All four fuel rings share an excess at the axial ends; their whole-height
nu-fission fractions differ by less than 0.017%. The worst bin is ring 7 at
0–12.5 cm. This identifies the shape of the discrepancy, not its physical
cause. The original inner and outer flux-defect checks cover P0; they do not
establish convergence of saved P1/P2. A new all-370-group, zero-solve operator
audit has now completed before choosing a correction. Saved three-moment data
must not be represented as an actual 32-angle field or terminal source replay.
The [operator audit entry](axial_material/prepare_rank1_cache_axial_operator_audit.py)
actually returned exit zero and passed its separate three-argument diagnostic
admission. All 9,269 raw owner records were preserved, decompressed and checked;
the 370-group factorized tensors cover all 18,186,240 floor/direction-pair
coefficients. Full closeout took 8.928 seconds, sampled child RSS peaked at
113.15625 MiB, and complete SOURCE plus OUT occupied 13,313,462 bytes within the
unchanged 120-second, 512-MiB and 16-MiB limits. The actual Root receipt is
`75f49e18a1f4194451b71c41d62a532f3d7aa70e504d3e4546516a3ad135d206`.
Independent byte review passed the 111 owned inputs, complete seal, raw record
offsets and all 370 tensor digests. Gram values remain non-unit; white weighted
conservation and vacuum mapping passed. Total-only optical scales above two
are not proof of negative angular fields or a cause of the accuracy failure.
The stored higher-order self-scattering blocks are zero while the material
macro data contain nonzero values. The actual linked SPOASM object and its
Git source show that a nine-word radial scalar record was read into a
three-moment allocation and copied to the axial system. Its higher-order tail
was not initialized. All 370 groups' macro scattering diagonals agree bitwise
with the corresponding physical self-scattering records; the axial total and
P0 self-scattering instead carry a common transport correction. A proposed
minimal correction will use the physical axial total and all three physical
self-scattering moments for anisotropic assembly, retaining the radial scalar
leakage arithmetic. This identifies an assembly defect; its contribution to
the observed accuracy failure still requires a fresh run. The audit itself
grants no AAA or ABA qualification. The fresh native map012 capture entry
subsequently prepared successfully and passed its four compilation/link
stages. Actual native memory sampling reached 534.921875 MiB, exceeding the
unchanged 512-MiB limit; the supervisor stopped its own child process group.
The real tool returned exit 1. Its 2,224 raw files are incomplete terminal
evidence: there is no success seal, full closeout tail or diagnostic admission.
The actual failed Root receipt is
`648405e5477630afcf9ee7583ebfddfc0315348ae27e11e997c578a050a08d29`.
The factory and all three roots are frozen with no retry. The earlier cache
accounted-byte counter is not a measurement of process RSS. A new independent
storage-only cache correction was independently reviewed: retain the lower
matrix's nonzero rows and recreate the complete matrix before the original
matrix product. Bitwise controls and a fresh measured native run remain
mandatory before another cold AAA calculation.
That isolated memory component has now actually passed all 31 supervised
build/control/audit stages and its complete terminal tail. It reexecuted the
original 1,146 bitwise source pairs plus six angle-permutation pairs, with
378 separately cleared dense-reference calls and all original and added
negative controls. The positive unit child peaked at 377.984375 MiB RSS;
whole elapsed time was 544.496185 seconds and SOURCE+OUT retained 530,321,599
bytes. Root exit-zero receipt
`b0bec2a8c435cc8fba2e2691d399455bb68d410fd889fa82e91c15a84b39b7a7`
binds seal `ff1fc61b7b4094ab93d7403a1862bdd47f6d86ccf0178e87822ef0b5015532e5`
and the retained full stdout/stderr. These unit controls grant no measured
production-transport memory fitness or AAA/ABA accuracy; the separate fresh
native capture remains necessary.
The separate physical-assembly build subsequently declared its inputs, but
its real run returned exit 1 before starting any compiler or assembly control:
the inherited executor required a private runtime helper that the factory had
not copied. The actual failed Root receipt is
`2bd3673caad096f099da6f52b5eb15499c35532d43373b627841737b4c7a6864`.
There is no completed stage, build seal or build admission. Its factory and
three roots are frozen. A new independent guarded factory is being prepared
to copy and pin that real helper and preflight the genuine executor before
declaration; the failed build is retained as input evidence only.
That new guarded declaration and constructor preflight completed successfully.
Its real build then passed all six compilation/link steps, but the first
positive native assembly control exited 1 at the fixed-basis `L_PIJ` signature
check. Root receipt
`cf7e7dfbfee5c6541240019fb398fa923f0fa6ca8edf84e91eed88cf57a349f0`
retains the complete failure output and actual control watchdog. No assembly
comparison, audit, successful seal or build admission completed. This new
factory and its three roots are also frozen; the synthetic input's string ABI
is under source-only investigation.
The subsequent ABI fix explicitly supplies a padded 12-character `L_PIJ`
argument and archives the original signature words before comparison. Its
actual build passed six compilation/link stages and the positive native
control returned zero (25.328125 MiB RSS). The mandatory resource-after check
then rejected a history-root set that changed during observation: Root had
concurrently prepared the new memory-capture family. This is an execution
coordination failure, not a completed guarded assembly stage. Root failure
receipt `89b80c90944d797f3129cedaf461fec3e4f58059dd96a8d8ac4551567e3b419f`
retains all raw evidence; the factory and three roots are frozen, with no
audit, success seal, build admission or AAA/ABA qualification. Further actual
experiments run serially without changing the resource-observation guard.
That independent serial build has now actually passed all 20 supervised
stages and the complete post-seal terminal tail. Five 370-group fixtures
covered 15 native assembly invocations, all 11 negative controls, and all 16
raw signature inputs. The real-material audit compared 26,640 explicitly
stored self-scattering words and the original radial recipes. Whole elapsed
time was 316.378671 seconds, SOURCE+OUT retained 693,721,256 bytes, and the
maximum sampled stage RSS was 93.734375 MiB. Root exit-zero receipt
`16117d4183730050016cf96b9d8b513f596e286ad66a3107d20356e0f6c2f2f1`
binds seal `bad5921e7c7b5a21b9c983b80c74ce0938594200c267e16040242b1bfbf6777d`
and the complete stdout/stderr. This proves the isolated assembly controls;
it grants no full transport memory, cold AAA accuracy or ABA qualification.
The subsequent actual three-argument read-only admission also returned zero,
with Root receipt
`03b5df32d1495866ea5750cbbe5018a80ac7c8116c8fa816356d8f2e2963cd16`.
It admits the runtime as an assembly input only and returns the complete
original cache predecessor equal to the memory component's predecessor.
The new memory capture has actually declared 13,633 input pins, retaining the
original 517,145,800-byte private copies and 2,664,629,448-byte archive cap.
Its actual declaration receipt is
`40768ae702678c3938db5092b5e229e1f7a25b14fcd1934c83e7c2ddc41a98fa`.
The actual replay passed four compilation/link stages but its native child
again exceeded the unchanged 512-MiB limit, reaching 574.78125 MiB sampled
RSS before being stopped. Root exit-one receipt
`3387bf47688456526d1b73a682bab17107572b5417b87f7d45e08f9cbdf6bcff`
retains the complete output and watchdog. Its 1,283 raw capture files are
incomplete; there is no diagnostic audit, success seal or complete terminal
tail. This factory and its three roots are frozen. The lower-row component's
bitwise unit pass does not establish native memory fitness. Further work
examines actual native allocation paths without relaxing the RSS cap or
granting angular-equation or AAA/ABA qualification.
The frozen raw headers establish 228 first-dispatch cache misses and 227
complete fields; the buffered log's last visible group 178 is not the native
stop position. A byte-only survey of all 228 complete lower-block archives
found three or four distinct blocks per group and reconstructed all 49
original blocks exactly. This is partial failed-input evidence for a further
lossless storage design, not an explanation of the measured RSS or proof for
the missing groups or any future case. The original 512-MiB limit remains.
The independent block-dictionary component has now actually passed all 40
supervised stages and all four terminal-tail fields. It reproduced all 1,152
source-pair comparisons (2,042,712 returned values) bitwise and reconstructed
all 378 complete dense lower-matrix archives exactly. The actual controls
included the original operator/cap failures, six row/shape failures, eight
dictionary/accounting failures and new signed-zero and dictionary primitives.
Whole elapsed time was 763.022751 seconds, SOURCE+OUT retained 473,213,642 bytes,
and the largest sampled unit-stage RSS was 315.109375 MiB. Root receipt
`09b904094ecaf1fcc7d9979a02bf95629d26f761c53c06e66a7dd2ce52bd070e`
binds seal `fd63bae4d542d735a8ad363de63c8e978b4318e4baea0176820d93624b39ea61`
and the full stdout/stderr. The actual three-argument input admission also
returned zero, with Root receipt
`91ce8b6bee21b0648cf6ac76b93522a66dd4dc6d47ad5a20364310fcdf88cfbb`.
An independent read-only audit verified the complete sealed namespace, all
raw reconstructions and the complete inherited admissions. This admits the
component only: unit RSS and cache-accounted bytes do not prove full native
memory fitness. Its sources and three roots are frozen. The separately
reviewed fresh capture retains the original 512-MiB gate, full scientific
records and 1e-10 equation diagnostic; it must actually complete before a
combined corrected cold AAA calculation. AAA accuracy and ABA remain pending.
That fresh replay has now actually returned exit 1: all four compilation/link
stages passed, but the native watchdog sampled 563.234375 MiB RSS and stopped
its own process group. Root failure receipt
`95573b54a72171719a3920f166828a10f789c45b6c559d60a79d1f07fdd0cceb`
retains the complete output, declaration, driver and real watchdog. The 1,439
raw files are incomplete failure evidence; there is no audit, successful seal
or complete successful tail. Whole failure closeout took 1,230.834629 seconds
and retained 895,159,729 SOURCE+OUT bytes. This capture source and its three
roots are frozen with no retry. Neither the unit pass nor this partial replay
proves full native memory fitness or scientific accuracy. The remaining native
allocation paths require further evidence before another bounded storage
correction can be proposed.
The next independent capture changes only the lifetime of the original
`SNAP := RADIAL_IN ;` deep copy: it moves the statement after `SPOXCONV` and
before the first `SPOLEAK` use. The entire original deck restores byte-exactly;
all five scientific calls, their arguments and order, Fortran observers,
370-group comparisons, 1e-10 equation gate and 1800/600/512 budgets remain.
GANLIB and cache-clear source evidence supports avoiding logical allocation
co-residence, but does not establish an RSS saving or the previous failure's
cause. Source `cfb8d56ed1f4d185d2931745cfcc276563e3343032328def6dcf4cde858bd42b`
and its persistent failed-input namespace passed independent source review.
Actual preparation returned zero, declaring 21,639 input pins and the original
517,145,800-byte private copy plus 2-GiB reserve. Root declaration receipt
`67e6d60fe06ad7a97ec00d32b5c75ea85d7d5454d9a1a0f8d6497b22ca9c36ab`
binds declaration `4034eb67dbffa4d42468f0a36e78635d805bd728281ef5bb56eff61866895254`.
The actual run returned exit 1, with Root failure receipt
`0346ce641abc8aa010bf44bcda43b3f6bd390b03f92f477ea6815678e6f0da62`.
All four compilation/link stages passed. The native watchdog stopped its own
process group at 517.453125 MiB after 37.210510 seconds. The log confirms
transport, state/leakage updates and axial export, and ends near snapshot
export; the buffered log is not an exact program-counter or RSS-cause proof.
The 2,228 raw files include all group filenames and terminal records, but
there is no successful audit, seal or complete successful tail. Whole failure
closeout took 1,294.888943 seconds and retained 1,193,363,126 SOURCE+OUT bytes
before the driver record. This source and its three roots are frozen, with
no retry or new AAA/ABA qualification. The next storage candidate will be
reviewed against the library's existing file-backed snapshot interface and
must retain the complete scientific record comparisons and original limits.
The independent failed-run reader has now verified all 2,228 raw file hashes,
lengths and final contexts, all 136 source events and 70,554 key events, and
the complete SOURCE/OUT namespace. The persistent failed namespace is
`rank1_memory_dedup_deferred_snapshot_failed_capture_namespace_20261007.json`
(SHA256 `b8204c85bbf39bfacd53c51adff5a52c2480658ef2f3b1471463abd50e102f97`),
with finalized SOURCE+OUT bytes 1,193,399,772. This read-only failure audit does
not substitute for the unexecuted scientific-output or matrix-equation gates;
the 21,639 external dependency payloads were not rehashed in that audit.
The fresh corrected cold case also has a separate known storage-admission
limit: the original 20,971,764,748-byte reservation plus the actually observed
83,140,947,654-byte history already exceeds the unchanged 96-GiB history cap.
No new cold case has been prepared, no frozen evidence has been removed, and
no reservation or cap has been changed.
The separate [progress closeout](artifacts/axial-material-AAA-source-factor-closeout-20261006/REPORT.txt)
retains the actual failed scientific assessment and current next step.
The unexecuted [guarded ABA entry](axial_material/prepare_qualified_ABA_rank1_cache_execution.py)
uses the frozen controller's admitted dynamic history monitor;
the original scientific callables, independent guards and numerical budgets
remain intact. The separate
[future independent ABA reference entry](axial_material/prepare_qualified_ABA_rank1_cache_ce_reference.py)
has passed static review only and remains undeclared and unexecuted. Its
64800-second native budget is inherited; direct native-PID RSS supervision
at 2048 MiB and complete loader pinning are explicitly new resource controls.
Static review of the future entrances does not qualify either case.
The separately bound [moment-order ABA execution entry](axial_material/prepare_qualified_ABA_moment_order_execution.py)
and [moment-order ABA independent reference entry](axial_material/prepare_qualified_ABA_moment_order_ce_reference.py)
have also passed complete independent static review and remain undeclared and
unexecuted. The execution entry uses the actual frozen dynamic resource monitor
directly. The reference retains the original physical, projection, sampling and
eight-gate implementations; it independently verifies every actual ABA axial
selector log. Its final read-only qualification API requires the complete
scientific seal and actual Root analysis exit-zero/full-stdout/four-tail evidence;
the pending scientific receipt cannot qualify the case by itself. Preparing
these guarded sources does not authorize or start ABA before the new AAA's
actual independent eight-gate qualification.

The read-only `native_prefix_schema_readiness_v2.json` audit verifies the actual
first completed active statepoint: batch 101 of 2100, one realization, original
seed 310031, 10000 particles and ten generations per batch. Its 1010 native
k-generation and entropy values are finite. The actual frozen reader, retaining
the full 2000-active-batch rules, rejects a selected immutable one-file prefix
with `missing active statepoint batch: 102`; no analysis or qualification claim
is created. A previous audit receipt failed during JSON serialization of a
NumPy integer; that incomplete file and its write-failure record are preserved.
The valid new receipt converts only metadata integers and leaves the native
run, statistical rules, histories and first statepoint unchanged.

`nuclear_data_coverage_review.json` independently resolves every material
nuclide through the actual frozen neutron-data index. Both current AAA and
the staged ABA material XML use 34 nuclides, all covered by the 34 unchanged
HDF5 files explicitly pinned in the original execution manifest. This checks
input coverage only; the native manifest is unchanged and no transport,
actual ABA result or independent-accuracy qualification is produced.

ABA preparation is now frozen under the saved AAA diagnostic directory. The
`aba_budget/` addendum declares an ABA-only 64 GiB total-history bound, retaining
8 GiB minimum free space, the original 18860-second wall cap and 100-map limit.
The measured fresh AAA occupies 11.2 GiB; all immutable history plus 1.5 times
that size for ABA and 2 GiB for further reference/reporting forecasts 49.9 GiB.
The copied control program's complete execution body remains identical after
removing only the explicit ABA-only restriction and resource reporting fields;
the resource constructor alone implements the new storage exception. The actual
original AAA qualification guard, native inputs, iteration controls and liveness
operations are unchanged. Four negative controls reject a missing qualification,
the unqualified diagnostic, direct use of the unqualified receipt in the copied
control, and attempts to apply this exception to AAA. No ABA/native or wrapper
execution claim was created. The current AAA and CE caps remain frozen.

`aba_reference_inputs/` contains exact copies of the already audited ABA physical
material, geometry and signed-current tally XML, with separately declared
10000-particle, ten-generation, 2000-active-batch sampling and original seed
310033. The 32 original physical-proof input pins were reverified, and all 48
material/geometry records across the actual packed A/B/A initial archive match
their original definition exactly. This is initial input readiness only. An
actual native ABA track, full fixed point, measurement admission and fully bound
CE execution/analysis declarations remain required after AAA accuracy qualifies.

`aba_measurement/` now freezes a conditional saved-state export entry. Its
actual static preflight passes, and two executed negative controls reject a
missing AAA qualification and the existing unqualified diagnostic before any
ABA export directory or numeric child is created. The entry reuses the same
REAL64 exporter and bounded helper, with the declared ABA-only storage scope,
60-second limit, one thread and no retry. Before exporting, it requires the
actual full AAA qualification, guarded ABA execution claim, every ABA stage
PASS, sealed ABA `VALID_MET` gate and the unchanged common basis. No actual ABA
export, native ABA track review or independent ABA accuracy has yet completed.

A separately frozen actual-input-review entry also passes its static preflight
and an executed missing-qualification rejection. It calls the same original
AAA/actual-ABA readiness guards before opening any ABA tracking records or
emitting a physical-input receipt. Its pending review binds the actual
bootstrap's source archive to the sealed 48-record A/B/A proof, requires all
14 geometric/mapping records to match the admitted same-deck AAA construction,
and verifies the white markers preserve inherited records. Both the physical
definition and actual fixed-point evidence remain required. No actual ABA
tracking review or `input_equivalence_ABA.json` has yet been produced.

The conditional independent-ABA reference entry is now frozen in
`aba_measurement/ce_entry_declaration.json`. Its actual static preflight and
two actual prerequisite refusals pass, with all 247 verification input pins
unchanged. No ABA execution directory or transport claim was created. Only
the actual full AAA qualification, guarded ABA fixed point, physical review,
REAL64 export and original saved-state producer checks permit preparation.
The pending positive branch copies the frozen statistical/current readers
byte for byte and freezes execution/analysis before transport. Its rendered
native lifecycle and complete-history/eight-gate numerical decision match
the original code by AST comparison; only case binding, eligibility and the
declared 64 GiB ABA storage scope change. The 18-hour native cap, 120-second
serial analysis cap, one thread and no retry remain explicit. Actual positive
preparation, native ABA reference and independent ABA accuracy are still pending.

A completed map, an outer fixed point, physical accuracy, and reproducible
delivery are separate results. A `VALID_MET` label establishes only the
three-defect iteration gate. Historical D4 maps with superseded materials or
scattering do not validate the repaired case. Rank-1/2 pin-cell results do not
supply a D4 assembly reference.

The software/algebra gate remains `make spot-fast`. Run builds and that gate
in a separate inactive checkout while transport is running. It is not an
accuracy test. The read-only `make spot-evidence` reports a declared set of
completed saved maps, without compiling or launching transport.

| Directory | Scope |
| --- | --- |
| `level1/` | Weighted POD algebra |
| `level2/` | Source, balance and angular-kernel checks |
| `iterative/` | Coupled state, inner terminals, map replay and packaging |
| `d4_reference/` | D4 CE reference, raw-data diagnostics and comparisons |
| `axial_material/` | Declared AAA/ABA pin inputs, guarded execution and snapshot diagnostics |
| `level4/` | Historical pin-cell reference; not a D4 production entry |

The [previous validation overview](README_HISTORY.md) is archived for
provenance. Its current-status statements and continuation commands are
superseded. Use the current saved-result entry at the top of this page;
the quickstart labels its old full-manifest commands as historical capabilities.

A [eleventh storage cleanup](storage_cleanup_eleventh_20261009/REPORT.txt) retired
15 exact old work copies: nine native replay inputs and six coarse-bootstrap
files (0.785 GiB allocated). Seventeen byte-identical primary files remain.
Independent preflight and actual preservation reviews passed, including full
content checks of all 32,585 result-document paths. Current inputs, unique
scientific data, original results and all material recovery archives remain.
Historical whole-directory replay requires restoring the retired paths from
their recorded primaries. No business INPUT API or physics run was performed.

A [twelfth storage review and cleanup](storage_cleanup_twelfth_20261009/REPORT.txt)
removed 64 regenerable cache files (about 1.41 MiB allocated). All result
documents, sources, current inputs and recovery masters remain. Independent
terminal checks passed; no further large-file batch was admitted for deletion.

A [thirteenth storage cleanup](storage_cleanup_thirteenth_20261009/REPORT.txt)
retired two byte-identical program copies from old failed V7/V8 builds
(17.60 MiB allocated). The sealed V9 primary, all result documents and
failure evidence remain. Independent preflight and actual preservation
checks passed; exact-path restoration is available before old binary replay.
No business INPUT API or physics run was performed.

- [2026-10-09: 第十四轮旧文件整理与恢复说明](storage_cleanup_fourteenth_20261009/REPORT.txt)

- [2026-10-09: 第十五轮旧文件复查（无新增安全删除项）](storage_review_fifteenth_20261009/REPORT.txt)
