# Na23, O16, He4 actual-temperature reference: completed results and original plan

## Current run: minimal supplementary processing of the remaining 8 fuels (approved 2026-10-02)

The user explicitly approved one run with an 8-hour total cap. Started at 01:09:59.957682 Beijing time on October 2,
native/initial-check deadline 08:59:59.957682, overall deadline 09:09:59.957682; independent review at most 600 s.
WORK is `d4a-remaining-fuel-temperature-run-20261001`, control/review are the `-control`/`-review` directories
of the same name; the date is the preparation date. 567 identity checks passed before start,
the Am241 reused control passed again, and the low-pass PENDF for the new temperatures actually started; this batch is not yet accepted.
Failure/timeout means no retry and no automatic entry into material or transport; see the current handoff record and run status.

The following is the approved static preparation record, no longer awaiting authorization:

Sealed `d4a-remaining-fuel-temperature-prepared-20261001`, manifest hash
`fe53976ce30fcb1da9dc9618a4694ba27192b20e2d43c872aed561bd02447249`.
Only the 24 new temperature combinations of the 8 fuels are added: 83 new stages, 5 Am241 cached stages; the 16
nuclides with completed actual-temperature results are not recomputed. Low/high double pass, all 18 finite-dilution points and the original checks are unchanged.
6 static graph tests and 4 single-dispatch tests pass, 567 entry pre-checks pass, and the number of native executions is zero.

The approved scope is a single 8-hour total hard cap, including at most 10 minutes of independent review; only data references are processed,
failure/timeout means stop, no retry, no automatic entry into material or transport. Execution entry point and detailed boundaries are in
the latest handoff record; this is an independent new budget and does not use the remaining time of earlier finished batches.

## Latest: original five-temperature comparison of the missed Am241 branch passes (2026-10-01)

The independently approved single 600 s validation has finished: 21:51:25.949763 to
21:55:41.789513 Beijing time, 255.839 s including independent review/cleanup, no retry.
Only the 4 stages of low/high GROUPR and DRAGR, reusing the original PENDF; no new temperatures or other nuclides processed.
Status `PASS_AM241_CONTROL_ONLY`; this is not acceptance of the remaining 8 fuels or of a production library.

The fix to the internal mfd=8/MT51 changes NZ from 1 to 10 at all five low/high temperatures; non-MT51 content and the grid
agree exactly; the 600 scattering storage records of the two passes are replayed exactly, the 823 non-scattering records are unchanged, and the
630 finite-dilution records of the low pass are retained. The 90 reconstructed weighted P0 tables at the original five temperatures × 18 finite-dilution points
are all non-negative, and P1 keeps its signs. The infinite-dilution MT51 main group 89 also changed, so it cannot be claimed that nothing else changed.
The low-pass range comparison still applies only to the reconstruction control of the sealed original input; the limitation of the missing historical low-pass GENDF is unchanged.

Independent review directory `d4a-mt51-mf6-control-run-20261001-review`, manifest hash
`a34f33befde7386cb4e4fcf4bc0c9700459b3fd7a6d16f8df2151a3a5e4fe1aa`;
515 file identities re-verified, and the original production library, programs and the evidence of the 16 earlier completed nuclides are unchanged.
Next step: reuse the completed data and only prepare the remaining fuel scope; new processing must get separate budget approval.
No material state/transport/Picard/CE or new k; SPOD's −1095.56 pcm accuracy gap has not yet passed.
The "awaiting approval" wording below is kept as the proposal history of that time; this section and the latest handoff record take precedence.

## Result: independent review passed, limited to the three-nuclide data reference

On 2026-10-01 processing/first check completed at 02:24:52.661060 Beijing time, taking 461.885 s;
the independent review completed at 02:25:05.786426, 475.011 s after the 02:17:10.775376 start, before
the 02:27:10.775376 hard deadline. No retry; all native/supervisor processes have exited.

- 236 records of the original five points plus global invariants of the three nuclides are bit-identical: Na23 82, O16 102, He4 52.
- The full 370-group P0 of the 8 new actual-temperature points has no negative entries; all 23 new and old nodes pass as well.
- The two parsers agree, and two independent matrix unfoldings agree in bit pattern on all 6297400 P0/P1 elements of the 23 nodes.
- 156 input/program/result files independently verified; the original production whole library and Dragon keep their original hashes.
- Signed P1 data are fully preserved; no truncation, global linearization, fitted coefficients or new tolerances.

Thermal-group G282-370 matrix comparison against the direct nodes (relative L1 without flux/volume/adjoint weighting):

| Nuclide | Temperature K (displayed) | Negative P0 count, original cubic interpolation | Negative P0 count, direct node | Linear interpolation relative L1 | Cubic interpolation relative L1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Na23 | 748.1500244 | 876 | 0 | 0.890995% | 0.107733% |
| O16 | 923.1500244 | 1343 | 0 | 0.112033% | 0.0127433% |
| O16 | 1023.1500244 | 1353 | 0 | 0.351686% | 0.0417525% |
| O16 | 1123.1500244 | 1188 | 0 | 0.257477% | 0.0314635% |
| He4 | 893.1500244 | 482 | 0 | 0.0600398% | 0.00758613% |
| He4 | 923.1500244 | 1817 | 0 | 0.117477% | 0.0158725% |
| He4 | 1023.1500244 | 1841 | 0 | 0.370659% | 0.0513408% |
| He4 | 1123.1500244 | 1632 | 0 | 0.271714% | 0.0389676% |

Although linear interpolation also has no negative entries, its matrix error is 6.97-8.79 times that of cubic; the results do not support changing
the global interpolation just to remove negative entries. The direct nodes provide an independent data reference at this batch's actual temperatures, and no
error acceptance gate is added. The matrix errors here cannot be converted into k, power or reaction-rate errors.

Actual wall-clock seconds per stage: Na23 8.902/7.033/103.842, O16 11.247/11.311/138.744,
He4 11.350/9.312/156.098 (PENDF/GROUPR/DRAGR in order). DRAGR clearly dominates,
so in future the whole-batch processing budget cannot be estimated from the CPU records of the first two stages alone.

Frozen run manifest's own hash:
`5dcaf988f6114a7a4508e61bd8480c4497a53e45d91bdc2341ef18c6ca246f37`.
Independent review manifest's own hash:
`76b5f359d61bc00271d4f18168bd3e454eacc302857aa52918792cff3c5ed0ff`.
Each manifest is verified relative to its own directory; the run directory still keeps the original PENDING_INDEPENDENT_REVIEW status,
sealed files are not overwritten, and the final judgment comes from the independent directory's PASS_THREE_NUCLIDE_REFERENCE_ONLY.

No TONE, transport, Picard, CE recomputation or new k. The other 24 nuclides found to have negative P0 still await
actual-temperature treatment; afterwards the data should be completed and a full material validation done together, without passing off the three-nuclide local reference
as material acceptance. New computation needs its own scope and total budget and cannot reuse this finished 600 s.

## Latest correction: fuels were originally double-pass, the 18 finite-dilution points must be kept

The original 4-hour proposal in the next section has been withdrawn, not to relax physics requirements, but because the cost and input scope
missed the first pass of the 8 fuels. The original PyNJOY and the existing capture lists on the Dragon side both use low/high passes:
9 finite-dilution points per pass, 18 points in the end; the saved directory keeps only the PENDF/GENDF/decks of the last pass.
The two pass configurations differ only in the dilution table; the other physics processing is identical. Manifest hash
`1e90549faead3c541c173d2713250db16be1dba28c0bc02be64e6b237b12367f`,
original production script hash `0aeed226da53967957fd4309a92336deee9c808f8b790baa0410e44e3cf24177`;
these facts were used read-only; PyNJOY was not imported or executed and the Dragon task was not changed.

The original 90 single-pass drafts cannot be run: if the 8 fuels built independent libraries from only the last GENDF, the other
set of 9 points would be lost. The drafts are kept and marked with `DO_NOT_RUN.json`; no new native attempt took place.
The correct configuration is: the low pass builds a new library and the high pass appends to the low-pass output, with identical temperature tables in both passes;
no DRAGR code change is needed, and the original dilution tables, PURR seeds, orders and processing thresholds are not changed.
The floating-point bit patterns of the 18 points at all five old temperatures of the 8 fuels have been checked bit for bit against the union of the two original input tables.

The corrected input is saved in `d4a-remaining-temperature-twopass-prepared-20261001`:
45 stages for 15 ordinary single-pass nuclides, 5 stages for the Cr52 extended-temperature/five-point comparison, 88 stages for the original double-pass
extended temperatures and full five-point comparison of the 8 fuels, 138 in total. The old high-dilution PENDF is reused; the missing low-
dilution control PENDF must be rebuilt as is and cannot pass for the high-dilution one; the completed Fe/Na/O/He are not redone.

14.565 s of static preparation and 5.413 s of saved-state self-test pass. The 138 inputs replay consistently; the old controls of the three sample types C12,
Cr52 and Am241 match exactly on 87/665/1392 records; negative cases with a single-ULP change, wrong temperature and
missing low-dilution points are rejected. 143 manifest items re-verified, manifest's own hash:
`94c5373cfce61979fe0270c1b0a0fb386907fea1c9c40a9642a92c0bb1dda656`.
These do not qualify a full native batch; the controlled driver is now statically wired, and the limited qualification of the MT51 checker is in the next section.

The saved CPU total of 3636.1 s counts only the last retained logs, still misses 8 low passes, and excludes DRAGR,
new temperatures and independent comparisons. The corrected suggestion for the next batch is **a single total hard cap of 28800 s (8 hours),
including 600 s reserved for post-checks, no retry**. Not yet approved, not started, and completion within this cap is not guaranteed;
failure or timeout stops and keeps evidence. No automatic entry into material, transport, Picard, CE or production replacement.

## MT51 numerical checker: Fe56 saved-state qualification passes, does not replace acceptance of the other nuclides

`check_mt51_repair.py` independently replays, from the original ASCII GENDF, the original DRAGR reaction accumulation, finite-dilution
flux ratios and matrix compression/REAL32 storage, without calling native programs.
`qualify_mt51_repair.py` completed, in 8.120 s, a bit-for-bit check of 300 records each for the old/fixed Fe56 paths;
the 346 non-scattering records are unchanged. The original compression constants are replayed as is; they are not a new acceptance tolerance.
7 negative cases are rejected (single ULP in two scattering moments, single ULP in non-scattering, wrong MAT/temperature, non-MT51 change,
missing dilution point); signed P1 and finite-dilution corrections are kept, and data are not clipped.

The non-MF6/MT51 GENDF content is identical. The 990 infinite-dilution changes at G27/28 come directly from MT51;
48 of the 7038 finite-dilution storage changes are at G61/62/73/86/114, where the pre-compression data are identical,
so they are caused by the original compression; this is not a whitelist allowing arbitrary scattering changes.
Evidence directory `d4a-mt51-storage-checker-review-20261001`, manifest hash:
`d9c644cdbd1e931496ab3d60f44fe4047757dba57531a1c54e5d025f12df823b`.

The original production library/Dragon are unchanged, no new material solution or k. This qualifies the Fe56 data chain; it does not mean the other
9 self-shielded nuclides have passed, nor does it prove the MT51 integral error or SPOD accuracy passes.
The new 28800 s batch is still not authorized. The existing driver and checks have been statically connected; see the next section.

## Controlled batch prepared, not started

`remaining_temperature_batch.py` connects the original 138 inputs and the numerical gates;
`run_remaining_temperature_batch.py` reuses the existing supervision/timeout cleanup without a new scheduling framework.
The fuel high pass only takes the matching low-pass output; the old high-pass PENDF is reused, and the low pass must be regenerated with the original configuration.
Stop on control failure, and stop if the five-point regression of the actual-temperature library fails; the run and the independent review both check
the original records, provenance and P0, keeping signed P1. The new batch processing has not happened yet; this does not mean all numbers pass.

6 short self-tests pass (6.194 s), including the 138-step original input/dependency check, rejection of wrong dependencies,
rejection of start without authorization, native termination integrity, and 300 saved-state replay records each for Cr52/Am241.
The 4 preparation manifests and the merged 355 identities pass; manifest hash of the runtime package
`d4a-remaining-temperature-runtime-prepared-20261001`:
`6a64f5d9418e1cec170a10db022593eb04f8cebbade6af804caba989246bef0a`.
One path typo during preparation was caught by the static check and fixed, with no native computation/retry.

The total budget is still the 28800 s awaiting approval: 28200 s native/initial check, 600 s independent replay; completion
within the cap is not guaranteed, and on timeout evidence is kept and the run stops. There is no approval record, so nothing is started and nothing waits in the background.
The next step awaits only explicit user authorization; no automatic TONE, transport, Picard, CE or production-library replacement.

## History: last-pass scope survey of the remaining 24 nuclides (the cost/single-pass assumptions below were corrected in the section above)

A 4.032 s read-only check completed: per nuclide, the original processing decks, the MF1/MF3-MT51/MF6-MT51 headers of the GENDF at all five temperatures
and the PURR logs were checked; the original production XSM and Dragon identities are unchanged.
55 actual-temperature combinations remain, plus 120 old control nodes. Not all 24 nuclides can copy the light-nuclide route:

| Comparison category | Nuclides | New temperature combinations | Facts of the original data |
| --- | ---: | ---: | --- |
| Strict bit-for-bit comparison at the original five points | 15 | 29 | NSIGZ=1, the MT51 fix does not change the dilution dimension; no PURR |
| First build a five-point comparison with the same fixed version | 9 | 26 | NSIGZ=10; at the five points MF3/MT51 has 10 columns, while MF6/MT51 has only 1 |

Category 1: C12, Cr50/53/54, Fe54/57/58, Mn55, Ni58/60/61/62/64, Si28, Ti48.
Category 2: Cr52, Am241, U235/238, Pu238/239/240/241/242.
The original PURR for Cr52 actually takes "no unresolved resonances, copy as is"; the other 8 fuel nuclides actually generate
URR probability tables, so the original input, fixed algorithm and original seeds must be kept; seeds must not be tuned to get a bit-for-bit pass.
The candidate and control PURR sources are byte-identical. The source's random energy grid/resonance ladder generation lies outside the temperature
loop, so differences at old temperatures cannot be blamed on randomness in advance to relax the check; the old-point regression must still be measured.

Further work is arranged as one batch of 24 nuclides, no longer requesting small trials per nuclide. The two categories use different legitimate comparisons:

1. Category 1 directly reuses the already-passed exact check of the old five points/global invariants.
2. Category 2 uses the **saved original PENDF** and builds a five-point comparison with the existing fixed GROUPR/DRAGR,
   without redoing the PENDF/PURR for this comparison; the old GENDF content except MF6/MT51 must stay identical,
   the MT51 dilution dimension and the corresponding finite-dilution changes must be checked against their direct source, and arbitrary scattering changes
   must not be accepted by whitelist. Then the original five points of the extended-temperature products must match this fixed-version comparison bit for bit.
3. Both categories check the temperature identity, finiteness, full-group P0 and full signed P1 of all new nodes,
   with agreement between the two parsers/independent unfoldings, and unchanged original input and production library. Stop on any unexplained control difference,
   add no tolerance, and do not freeze old defects in as the "right answer".

The CPU total of the old 24-nuclide PENDF/GROUPR is 3636.1 s (3099.3+536.8), excluding DRAGR,
the new nodes and the 9 fixed-version comparisons; the 9 self-shielded nuclides account for 3290.3 s. Given the measured DRAGR
dominance, **the suggested single total cap for the next batch is 14400 s (4 hours), including 600 s reserved for post-checks**.
This is the hard cap to be requested, not a guaranteed completion time, and not yet authorized. Any failure/timeout
keeps all evidence and stops, with no retry and no automatic budget extension. Input/checker preparation is still to be completed;
this budget excludes TONE, transport, Picard or CE, does not replace the production library, and does not recompute the completed Fe/Na/O/He.

Survey evidence: `validation/artifacts/d4a-remaining-temperature-scope-20261001/`,
manifest's own hash `4ef73af448e7dfd5f01123a92f73c390d8bac7609acc5324aabcb3447f118731`.
This only confirms the processing scope and the old data structure; no new cross sections, material states or k were generated, so it cannot be used to claim
that the MT51 fix has passed numerical acceptance for other nuclides, nor that −1095.56 pcm is resolved.

## Closing record of the remaining-24 batch (2026-10-01, stopped after rejection)

Supplementary read-only independent replay: after the failure, `d4a-completed16-temperature-review-20261001` was built separately;
in 30.916 s it re-checked 16 nuclides/31 new nodes and 50 termination receipts, 2120 control records agree exactly,
and the P0 non-negativity, signed P1 and dual-parser checks were reproduced. Status `PARTIAL_REFERENCE_REPLAY_PASS`;
it does not change the original failed batch, does not accept the unfinished 8 nuclides, and does not accept production/material/transport.
The 16 completed references need not be discarded or all redone first because the whole batch failed.

Subsequent static preparation is complete: `d4a-mt51-mf6-control-prepared-20261001` only adds
the NZ selection for the internal mfd=8/MT51; 5 short tests and an isolated build pass, and no nuclear-data processing was executed.
Suggested first step: only the four-stage five-temperature low/high control for Am241, reusing the existing PENDF; request one 600 s
total cap (including 120 s independent review), no retry, no automatic continuation to the remaining fuels or transport.
This new budget is not yet approved, and the remaining 8-hour allowance of the failed batch cannot be diverted to it.

Ended at 04:59:33.189670 Beijing time, 3306.530 s including cleanup, status `FAILED_NO_RETRY`.
55/138 stages terminated normally, and the first 16 nuclides/31 new temperature points passed the initial check; the Am241 low/high control
was rejected after processing with `MT51 width not repaired`, and its new-temperature processing did not start.
The full-batch independent review was not executed, so the 24-nuclide reference cannot be claimed to pass. No retry/resume/material/transport;
monitoring is paused and all generated products are kept.

Read-only verification confirmed that the Am241 candidate GENDF is byte-identical to the original GENDF as a whole file: MF3/MT51
has 10 dilution points, MF6/MT51 still 1. The original ENDF MF6 goes through `mfd=8` inside GROUPR
and is only written as MF6 on output; the patch covered only the internal `mfd=6`. This is not a problem that relaxing the checker could accept.
The same path also involves Pu239, Pu242 and U235. Next, the missed branch should first get an isolated short validation,
without redoing the 16 nuclides that passed the initial check, and without automatically starting the remaining fuels. A new native budget needs separate approval.
Details in the handoff record and `d4a-remaining-temperature-failure-review-20261001/diagnosis.json`.

## Start record of the remaining-24 batch (2026-10-01, historical)

The user explicitly approved the single 8-hour proposal after the double-pass correction. After 355 static identity checks passed,
it started at 04:04:26.647031 Beijing time, hard deadline 12:04:26.647031; the native stages/per-nuclide
initial checks get at most 28200 s, and the remaining 600 s go to the independent replay. The old 4-hour proposal no longer applies.
WORK is `validation/artifacts/d4a-remaining-temperature-run-20261001`,
control/review are the `-control`/`-review` directories of the same name; managed session 37193.
The frozen RUNTIME manifest hash is
`6a64f5d9418e1cec170a10db022593eb04f8cebbade6af804caba989246bef0a`.
The PENDF/GROUPR of the first nuclide, C12, ended normally and DRAGR actually started; the whole batch is not yet accepted.

Only the planned 138 stages, 24 nuclides/55 actual-temperature combinations are executed; no retry, no production-library change,
no automatic entry into TONE/material state/transport/Picard/CE. Fe/Na/O/He are complete and not reprocessed.
There is still no new k or evidence of SPOD accuracy passing; monitoring and post-checks are read-only and do not change active inputs.

## Execution record of the three light nuclides (2026-10-01, finished)

The user replied "continue", so this run executed once under the explicit budget immediately preceding: 600 s total for the three nuclides,
120 s reserved for post-checks, no retry. Started at 02:17:10.775376 Beijing time, hard deadline 02:27:10.775376.
Run directory `validation/artifacts/d4a-light-nuclide-actual-temperature-run-20261001/`;
independent checks are written to the adjacent `d4a-light-nuclide-actual-temperature-review-20261001/`.
The preparation manifest and the 22-item static input check pass; tests pass for self-comparison of the three nuclides' original data, rejection of single-ULP tampering,
rejection of a wrong temperature, and the check path for synthetic new nodes (synthetic data are not physical evidence).
A pre-start self-test found and fixed the checker's handling of empty keys in directory records, completed before any native stage started.

Reuses the existing NJOY, private dynamic library and time-limited supervision; no compilation, no production-library replacement, no transport.
The "awaiting approval" wording below is the original proposal history of this item; this run does not divert the previous Fe56 material authorization.

## Why these three first

The saved state has proven bit for bit that the original non-negative nodes produce negative P0 through cubic sqrt(T) interpolation. The material validation of the Fe56 direct
temperature nodes has passed, but other nuclides still have negative entries. A metadata inventory of the three planes shows that
the 27 nuclides affected in this material state cover 63 actual-temperature combinations of D4, not the 43 of the original single state.
The old PENDF/GROUPR CPU records of these 27 total 3677.3 s, still excluding the full DRAGR and the new temperatures,
so processing the whole batch cannot be treated as a short test. First, three low-cost infinite-dilution nuclides are combined to validate the route.

Supplementary quantitative check of the saved state: 7.603 s of analysis, the two matrix unfoldings agree bit for bit, and the original six materials'
821400 macroscopic P0 values are again reproduced exactly from the original densities and REAL32 accumulation. Na/O/He correspond to
4 of the 43 entries with negative values, accounting for 70.8652% of the sum of absolute density-weighted values of all microscopic negative entries.
4491 of the 5844 macroscopic negative entries contain negative contributions from these three nuclides; this is not a prediction that new processing will
remove 4491 entries, let alone a 70.9% reaction-rate, power or k error; the statistics carry no flux/volume weighting.
The other 24 nuclides such as Cr52/Pu240/Fe54 still need later validation and cannot be exempted by batch priority.

This analysis changed no scattering value and did not construct a candidate that "sets negative entries to zero". Evidence directory
`validation/artifacts/d4a-light-nuclide-priority-audit-20260930/`, manifest's own hash
`fd9014027f52e46bc6a2a4be435a96e5de9736d04628455d3d5f6913bc7563c0`.
Currently only the 650°C fuel material state is quantified; the actual material solves of the last two planes have not been executed.

| Nuclide | New actual temperatures K | Total nodes including the original five points |
| --- | --- | ---: |
| Na23 | 748.1500244140625 | 6 |
| O16 | 923.1500244140625, 1023.1500244140625, 1123.1500244140625 | 8 |
| He4 | 893.1500244140625, 923.1500244140625, 1023.1500244140625, 1123.1500244140625 | 9 |

Temperatures are taken from the actual saved REAL32 values and represent the three material states exactly; no separately rounded temperatures are chosen.
Each nuclide keeps 293/550/900/1200/2000 K, for 15 original control points and 8 new points in total.

## Scope of changes and validation

Prepared directory: `validation/artifacts/d4a-light-nuclide-actual-temperature-prepared-20260930/`.
Only the temperature tables, counts and corresponding repeated reaction cards of the original PENDF/GROUPR are changed; whitespace formatting is excluded from
the input semantic comparison, and the three DRAGR decks are byte-identical to the originals. The original ENDF, 370 groups, P0/P1,
spectral weights, error control, thermal treatment and compression settings are unchanged; no PURR stage that did not exist before is added.
The original GROUPR of all three has NSIGZ=1, only 1e10 infinite dilution, and the original branch is kept.

Input, program and original control library identities are verified before and after execution. After execution it is required that:

1. Every stage ends normally and the two parsers agree; all original five-temperature subtrees and global
   physical invariants of the three nuclides match exactly, with exact structural fields and exact REAL32 bit patterns. Renumbering of nodes
   and the change in the number of temperatures do not count as physical differences; any actual difference in control data is rejected.
2. For the 8 new points, check temperatures and finiteness of all data, and the full-group P0 sign; save the full P0/P1.
   Report the thermal-group G282-370 differences between the direct nodes and the original cubic/linear interpolation; report other groups separately.
   P1 may have physically signed values; P0 or P1 is not truncated, and no fitted parameters or acceptance tolerances are added.
3. Raw outputs and results are sealed and independently reviewed. This is only a nuclear-data reference, not a TONE material state,
   a new k or evidence that the −1095.56 pcm deviation is fixed, and still less can it be used to replace the library lineage of the old CLOSED/9.

## Historical proposal budget (approved and executed in this round)

Suggested **600 s total for the three nuclides, including checks, with 120 s reserved for post-checks**, not 600 s each.
Executed sequentially with one shared deadline; any failure or timeout stops immediately and keeps evidence, no retry.
The old PENDF/GROUPR CPU for the three were 7.4/5.8, 7.8/7.9 and 6.8/5.5 s; these neither include
the full DRAGR nor are a wall-clock guarantee. The Fe56 seven-temperature processing once finished in 313.425 s, for scale reference only.

No entry into TONE, transport, Picard or CE, no automatic extension to the other 24 nuclides, no writes to the original library.
If this item passes, budgets for the remaining actual-temperature data and the three-material-state validation will be proposed based on the actual cost;
this item itself does not guarantee that all material negative P0 entries vanish or that final SPOD accuracy is met.
