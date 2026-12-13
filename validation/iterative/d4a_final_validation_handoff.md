# Corrected D4-A: current status and shortest handoff

> Current retained scope (2026-10-21): running
> `sh script/spot-env.sh make spot-evidence` from the project root verifies read-only and summarizes the retained D4 saved results;
> it does not compile, does not run native code or transport, and does not replay the full historical input graph.
> The statuses, full acceptance/freeze commands and PASS results below all belong to the time of recording; after slimming, some intermediate fields
> were retired and the old full manifest is no longer guaranteed to replay completely. Required inputs and final results are still kept per the
> [current retention notes](../../INPUTS_AND_RESULTS.md); the original historical PASS, the CE accuracy FAIL and the
> acceptance gates are unchanged. For the difference between current and historical commands see the [D4 guide](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/D4A_CORRECTED_QUICKSTART.md).

## Current: three actual-temperature material states and independent data review passed (2026-10-03)

Final status `PASS_THREE_MATERIAL_DATA_CHECKS_ONLY`. Completed at Beijing time 2026-10-03
01:50:52.681088, total elapsed 1253.851 s (about 20 min 54 s), below the approved 1800 s
hard limit, zero retries. All three states at 650/750/850°C terminated normally, TONE took 4 iterations each, with final
errors 4.513e-6, 4.458e-6, 4.518e-6 respectively, all meeting the original 1e-5 gate; the native stages
took 341.822, 337.549 and 333.553 s respectively. No recompilation, no replacement of the production library, no entry into
transport/Picard/CE, no new k.

An independent process completed saved-state replay of all three states within the original budget; results matched each state's initial check item by item.
The review window (review.log creation to REVIEW manifest sealing) was about 119.217 s, under 300 s.
Each of the three complete MICROLIBs has 22301 records, 177 microscopic entries and 18 macroscopic mixtures in total: the number of negative entries in the P0 scattering
matrices is 0 everywhere; signed P1 is preserved; checks on thermal-group P0/P1 sources, P0/P1 original-order REAL32
density mixing, high-energy scalar lifecycle and the macroscopic update range all passed. In each state 45 entries go through the candidate
actual-temperature nodes and 14 Mo entries keep the original library and original interpolation; no P0-to-P1 broadcasting or clipping.

The post-completion read-only metadata/hash audit took 6.827 s to verify 433 unique identities, 3 receipts and genuine
termination, and consistency of all inputs/outputs with the three independent per-state results; the preparation/runtime package/private merged library/original production library
and active code identities are unchanged. This audit made no new native call or material numerical replay. Session 51956 exit
code 0; the specific-process and full short process table confirmed that this batch's supervisor, worker and Dragon all exited.
Monitoring for this run is paused; the next batch of computation will not start automatically.

The evidence prefix is `validation/artifacts/d4a-actual-temperature-material-run-20261003`;
the self hash of each directory's `result.sha256`:

- WORK: `06761f9c41f6f40e514fc0fa9de5a85c0a8eae2987d05df182f0af114af41c44`
- CONTROL: `bff0e96539b1e3a26ec4b01480290710cf0f4293138d81d9dc9f97bcd53728eb`
- REVIEW: `e9f91823f1aae8f6fe48353df8a0e2bda153997c3adf9474d4a93fe2b9fd51b3`

`COMPLETE_PENDING_INDEPENDENT_REVIEW` in WORK keeps its sealed original value; the final pass
is given jointly by CONTROL and REVIEW, without overwriting the original evidence. The maximum absolute differences between the P0 column sums and SIGS are
3.86685133e-6, 9.38214362e-6, 3.73460352e-6; for P1 all three states are 1.04308128e-7.
These differences are diagnostics only; no new tolerance is set, and the data-lifecycle replay is not taken to imply that full-group processing physics
or continuous angular-flux positivity has been verified. The historical low-pass GENDF missing limitation remains.

This step proves that, after plugging in the candidate library, the three-state material data qualification and the listed independent consistency checks pass;
**it is not a SPOD accuracy pass or an IRENA full-core pass**. The old CLOSED/9 still only represents the iteration MET of the old material epoch,
with a reactivity difference of −1095.56180284 pcm relative to CE, which cannot be inherited by this candidate material epoch. The next step should
first use the saved states to quantify the old/new material differences and define their scope of impact, then separately set the inputs and budget for transport validation;
this batch authorized no new transport/Picard/CE. rank2, alpha=1, the closure and the original gates are unchanged.

The subsequently delegated 300 s single-thread saved-data comparison is complete: main comparison 24.864 s, zero native calls,
zero material numerical replay; the 67 direct input identity comparisons were identical before and after. Geometry/density/temperature/energy group/CTRA/
ANIS/SHIBA ranges are consistent; the old MGX-source macroscopic XSM and the CLOSED/9 macroscopic XSM hashes are identical.
Old macroscopic P0 negative entries at the three temperatures were 6054/6086/5714, new ones are all 0; signed P1 is preserved. Of the old microscopic data only
the six Fe56 entries are readable; the remaining 171 (including all 42 Mo entries) are explicitly unpaired, and missing data is not written as zero change.
The TOTAL / ABSORPTION as defined by MGXEXP / NUSIGF / CHI / scattering changes of all 18 mixtures are listed in a
1950-row CSV; the difference between P0 column sums and SIGS is not treated as FAIL. This result does not explain the old −1095.56 pcm or produce a new k.
`summary.txt` in the independent analysis directory `d4a-material-saved-comparison-20261003` lists values,
comparability and coverage gaps; the self hash of `result.sha256` is
`446c02210daef3f4e26bc9f2dadd50103c94be8917da856f8a52393c8b5c18d1`.
The old and new sealed material packages are read-only and the production library was not replaced; later native export or transport still requires explicit authorization.

## Launch record: three actual-temperature material states (2026-10-03, historical)

After the 1800 s budget request, the user explicitly replied "approved". The 118-item identity pre-check passed; before launch the disk
had about 94 GiB free, no cleanup. The actual launch was at Beijing time 2026-10-03 01:29:58.823234,
the shared native/initial-check deadline was 01:54:58.823234, the overall deadline 01:59:58.823234; the independent saved-state
review was limited to 300 s and could not exceed the overall deadline. Stop at the first failed state, zero retries, no resume, no added budget.
The production library is not replaced and there is no automatic entry into transport/Picard/CE; the original settings and all gates are kept.

Managed session 51956; initial supervisor 93004, caffeinate 93013, worker 93025,
outer watchdog 93026; for 650°C Dragon 93040, inner watchdog 93041. The real commands,
start times and parent-child relations were verified; the 650°C material state actually entered TONE. PIDs are for historical reference only; later
checks must re-verify identity and must not signal based on old PIDs. The active entry, checker, library and decks are all frozen.
WORK is `validation/artifacts/d4a-actual-temperature-material-run-20261003`,
CONTROL/REVIEW use the same name with a suffix. Currently only RUNNING, not a material data or SPOD accuracy pass.
Approval original hash: `f606a59dddff872ca0aaeb3364b2586d841f52ef8d9b1e53a5895f798613bc8d`;
CONTROL normalized authorization hash:
`b35e88614b57f85522ea5e23fa4ec98c6b0e415c250799591d0d89fffd59fc90`.

The first state, 650°C, terminated normally (log CPU about 341 s), and the control log then recorded
`MATERIAL_DATA_CHECKED 650`; 750°C actually started at Beijing time 01:36:22.156344.
This is still only the first state's initial check, not a three-state independent review pass. The existing `spot-d4-a` monitor was updated to
follow only this 1800 s batch, keeping the original 15-minute period; after one completion/anomaly notification it pauses
and does not start follow-up computation. Task `01a0fd86-bbcb-72f1-b86b-7d14848a90b5` was informed of this batch's
sole executor and frozen boundaries, to avoid duplicate runs or changes to the active entry in the same shared workspace.

## Pre-run preparation record: entry for three actual-temperature material states (2026-10-03, historical)

Added `validation/d4_reference/history/run_d4a_material_candidate.py` and the read-only checker
`check_d4a_material_candidate.py`, reusing the existing process-group supervision/sealing tools; not run by default.
Plans only to run sequentially the three original-setting material states at 650/750/850°C, with no further library merging or nuclear data processing.
Each state copies the verified private candidate and the original production library into an independent directory; the original production library is not a run write target.
28 nuclides use the candidate, 7 Mo species keep the original library and original interpolation; the original density/temperature/geometry/NOTX=3/TONE
MXIT20, EPS1e-5 and the SHIBA update range G25–281 must all be kept. Stop immediately if the first state fails,
do not run later states automatically, no retry, no resume.

The checks cover three complete MICROLIBs, 177 microscopic entries and 18 macroscopic mixtures: dual parsers, two
matrix expansions, actual temperature and library routing, non-negativity of all microscopic/macroscopic P0, thermal-group source of signed P1,
P0/P1 original-order REAL32 density mixing, original lifecycle of high-energy scalars and the macroscopic scalar update range.
Matrix column sums/scalar differences are still reported; no tolerance is introduced and scattering including neutron multiplication is not forced to be bounded by the total cross section.
Even if all these checks pass, only `PASS_THREE_MATERIAL_DATA_CHECKS_ONLY` is recorded, not
full-group processing physics, continuous angular-flux positivity, k/flux accuracy or IRENA full-core acceptance.

During preparation a read-only replay found that the old Mo microscopic entries had no P1 records at all; the checker, following LIBDEN's actual
rule for absent higher-order moments, counts zero contribution, still rejects partially incomplete records, and never broadcasts P0 as P1.
After fixing the read rule, both the P0 and P1 macroscopic mixing of the old saved state replayed bit-for-bit (6.533 s),
without rewriting old products. 11 new short tests passed in 0.204 s, including a full synthetic material round trip, negative P0,
P1 rewriting, scalar source errors, wrong routing/authorization and no continuation after a first native failure; the original 4
preparation tests also passed. No native computation, recompilation or disk cleanup.

The frozen runtime package is `validation/artifacts/d4a-actual-temperature-material-runtime-20261003`:
the self hash of `result.sha256` is
`2ef83dd68a40a4e2aa79e4a0982feafe38ffd2111bf9212f557bd72c08ec91ad`.
Entry hash `c1a93fcb0239a5aac41cf7e783059d598efc7789d0479ec286d79729f399e6fc`;
checker hash `97cf957ad4f8a7fc8919ee7ec14f8ce8299fb11223aa637e9f89851f354f60aa`.
The future WORK is `d4a-actual-temperature-material-run-20261003`, CONTROL/REVIEW
use the same name with a suffix; none were created, and no approval record was generated. After freezing the 118-item identity pre-check passed;
the number of native program launches is 0.

While waiting for authorization, 5 whole-chain checks were completed using an auto-deleted temporary synthetic directory (0.083 s):
after all three states complete, a normal independent review passes; input rewritten, material state source mis-wired, independent replay differing, and
review deadline passed were all rejected in the four cases, with no pass directory generated. Native calls and numerical checks in these
scheduling tests all used synthetic stand-ins, so they are not new material/physics acceptance evidence; the hashes of the real runtime package,
entry, checker and sealed products are unchanged. The 118-item identity check still passes.

**Pending approval for one overall 1800 s (30 min) hard limit**: the three material states and initial checks share at most 1500 s,
and the independent saved-state review at most 300 s without exceeding the overall deadline. The old single-state native measurement of 343.773 s is only a budget
reference and does not guarantee the new three-state runtime; stop on timeout, no added budget. Only material data checks;
no entry into transport/Picard/CE, no replacement of the production library. Automatic goal continuation does not equal authorization of new computation.
This time there is no new material solution or new k; the overall SPOD accuracy goal is still not met.

## Completion record: private merged library and format round-trip independently verified (2026-10-03)

Final status for this run `PASS_PRIVATE_LIBRARY_ROUNDTRIP_ONLY`. Ended at Beijing time
2026-10-03 00:55:53.252287, total elapsed 296.555 s (about 4 min 57 s), under the approved
900 s hard limit, zero retries. All 28 pure DRAGR merges and 2 Dragon format operations terminated normally;
PENDF/GROUPR/TONE/material/transport/Picard/CE were not started, the production library was not replaced and nothing was recompiled.

An independent process completed the saved-state replay: 28 complete nuclide subtrees and 26693 subtree records matched exactly item by item,
the root physics records and the bit patterns of 371 energy group boundaries stayed identical, and signed P1 was not clipped. The independent review window
was about 70.090 s, under the 180 s reserve. The post-completion read-only audit took 5.519 s to re-verify 330 unique
input/output/evidence identities, 30 stage receipts and the genuine termination records, all passing; no native
program was relaunched and no extra numerical replay was done. The original preparation/runtime package/entry were not changed; the approval original and the CONTROL normalized
authorization JSON are semantically consistent. Session 51580 exit code 0; the full short process table and specific-process checks confirmed this batch's
supervisor, worker and native child processes all exited; no new monitoring or follow-up computation was started.

The sealed directory prefix is `validation/artifacts/d4a-actual-temperature-library-run-20261003`;
the self hash of each directory's `result.sha256`:
- WORK: `32143c799d9c6d80a7ae46476d006aa9a12607d67099d271ba53f6d8b366ce42`
- CONTROL (same name plus `-control`): `e2c0527f50be91d945e6b7ae7d706a1dc6940009a5d9205e91aa58623388be04`
- REVIEW (same name plus `-review`): `3263d73fa4df8111bbfdf03bb6d85f974c29fffe400b687f95934238da96aa9e`

The hash of the private candidate `WORK/import/DLIB_370_bin` is
`e78b87094b67bd4d1bcdc3a5dd2beeb168318853a48321473bb9b86df5ba19cc`.
`WORK/completed.json` keeps `COMPLETE_PENDING_INDEPENDENT_REVIEW` as sealed;
the final pass comes from CONTROL and REVIEW, without overwriting the work evidence. About 37 GiB disk free, no cleanup.

**Next actual dependency: validation of the three prepared material states (650/750/850°C)**, which needs a separately and explicitly
approved run budget; check all 177 microscopic entries and 18 macroscopic mixtures, with the 7 Mo species still read directly from the original production library.
A passing candidate-library format round trip does not mean the material physics passes, let alone a new k or SPOD accuracy pass.
The old CLOSED/9 is still iteration MET only, and the reactivity difference relative to CE is still −1095.56180284 pcm; the old
MET cannot be inherited by the new material epoch. rank2, alpha=1, the closure and the original gates are unchanged; the overall goal is not met.

## Launch record: the authorized one-time private library merge/format round trip (2026-10-03, historical)

After the previous 900 s budget request the user explicitly replied "approved". Before launch 81 identity checks passed,
about 50 GiB disk free; neither the runtime package nor the native programs were modified. The actual launch was at Beijing time
2026-10-03 00:50:56.696419, the overall hard deadline 01:05:56.696419, the native/initial-check deadline
01:02:56.696419; the independent review was limited to 180 s and could not exceed the overall deadline. Zero retries, no follow-up computation.
Managed session 51580; initial supervisor 77275, caffeinate 77284, worker 77285, outer watchdog 77286,
native processes changing stage by stage. Real commands, start times and parent-child relations were verified; the 28 merges actually started.
WORK is `d4a-actual-temperature-library-run-20261003`, CONTROL/REVIEW use the same name with a suffix.
Approval file hash `5ea46968bf32760c89ded081a3ab96d8d828eeeb9f66271e7da47953ce48522a`;
normalized JSON authorization hash in CONTROL:
`800b9fc86794bef9dc9d452bf264f57d12a82311e56e339de98f5a0f2ad8e022`.
Currently only RUNNING, not a format acceptance or material/accuracy pass. Active code, libraries, inputs and evidence must not be rewritten.

## Pre-run preparation record: private library merge/format round-trip entry (2026-10-03, historical)

`validation/d4_reference/history/run_d4a_material_candidate_library.py` reuses the existing supervisor
and process-group cleanup to prepare **28 pure DRAGR concatenations + 2 Dragon format imports/independent reopen exports**.
All five nuclear-data input units of DRAGR are 0; no PENDF/GROUPR or cross-section reprocessing; only the 28
references are merged, Mo is not merged into the candidate. All subtrees are exported per nuclide to avoid the memory peak of
dual-parsing the whole library in ASCII. Every record and the complete energy-group bit pattern must match exactly; no new numerical tolerance.

A census of root records found two expected kinds of difference: the historical date text in README, and
`CHI-ENERGY/CHI-LIMITS`, present only in 8 fuels. Following the actual copy semantics of `dragr.f90` and `xsmm.f90`,
all duplicated physics records must match bit for bit; root records take the union and fission spectrum records must not be lost; README
is not ignored either, but must be exactly identical to the text of the last source in the fixed order. Root-record compatibility of the 28 sources
passed a static check by the dual parsers. Source programs and all nuclear data are unchanged.

6 short tests passed (0.062 s): 30-stage synthetic scheduling/parent-library bit-pattern chaining, no retry after first failure,
rejection of 8 kinds of wrong authorization, rejection of root physics record conflicts, rejection of missing records/changed types/P1 clipping, format range
checks. The 81-item static entry identity pre-check passed; no native program was started. The runtime package is at
`validation/artifacts/d4a-actual-temperature-library-runtime-20261003`; all 5 manifest items
passed; the self hash of `result.sha256` is
`bbd234759dc6c398fe6d450a3241582bd0b3e113785cf2a399cae466cdb09dec`.
Entry hash `c55b8669d8fecb7bce9a071a389a22286eeee6afb7cfe4601751a039a8f21bb8`.

While waiting for the budget, 5 additional independent-review synthetic chain checks were added, all passing in 0.337 s: the normal chain passes;
retained input rewritten, merge parent library mis-wired, import mis-wired, and differing independent numerical replay results are all rejected,
and negative cases write no pass directory. The tests ran only inside an auto-deleted temporary synthetic directory, did not call native programs,
and did not modify the runtime package, entry or real sealed evidence. This is not a native library merge/physics validation pass.

**Pending approval for one overall 900 s (15 min) hard limit**: concatenation/import/initial check at most 720 s, independent
saved-state review at most 180 s without exceeding the overall deadline. Stop on failure or timeout, zero retries, no resume,
no entry into TONE/material states/transport/Picard/CE, no replacement of the production library. The authorization must pin both the runtime package above
and the entry identity. The future WORK is `d4a-actual-temperature-library-run-20261003`,
CONTROL/REVIEW use the same name with a suffix; none created yet. Re-check the disk before launch; currently about 50 GiB.
The resource check set from the estimated cumulative ASCII copies and temporary files is 24023531216 bytes (about 22.4 GiB);
it is not a physics parameter, nor a measured native peak or runtime guarantee. Automatic goal continuation is not authorization.
Completion can only be recorded as a private library format round-trip pass, not as a new material state, new k or SPOD accuracy pass.

## Input preparation record: actual-temperature reference plug-in (2026-10-03)

`validation/d4_reference/history/prepare_d4a_material_candidate.py` completed one 27.397 s
static preparation; the 28 independently accepted references were read with dual parsers; the REAL32
bit patterns of the 371 energy group boundaries are identical to those of the three original material states, and all 65 required temperature combinations hit table nodes exactly (the original NOTX=3
weight is a single 1). The 54 source identities actually read were unchanged before and after. Four short tests passed, including rejection of
wrong Mo routing, missing declarations, type/bit-pattern differences and non-finite records. No native program was run.

The plug-in is simplified to **two library files**: the 28 references will later be merged into a private `DLIB_ACTUAL`, and the 7 Mo species still
read directly from the unchanged original binary `DLIB8R1_370`. This replaces the 35-nuclide re-merged library
path proposed historically below; there is no need to re-mint Mo subtrees or infer their equivalence with the original merged library. In each material state 45 entries go through the
candidate and 14 entries through the original Mo; across the three states there are 135 direct-node entries and 42 original-interpolation Mo entries. This
only proves routing/node plug-in; the returned Mo P0 and all material physics still need new material-state validation.

Preparation directory `validation/artifacts/d4a-actual-temperature-material-prepared-20261003`:
contains the 28-source manifest and per-nuclide type/numerical subtree fingerprints, the pure DRAGR merge inputs, format import/export
templates, and the complete MICROLIB export decks for the three states at 650/750/850°C. `D4ActualTone.c2m`, relative to the
original `SpotD4Tone.c2m`, only changes the candidate library name and adds two Mo library switches; everything else is verbatim identical;
density formula, geometry, CTRA APOL and the original TONE gates are unchanged. The 8 preparation manifest checks passed;
the self hash of `result.sha256` is
`563fcab14bb523ec934455ad539fb091b0c95d32b4acaf59e0aa75eecb0d84c0`.
Source ASCII totals 839209517 bytes; the static check time must not be taken as native merge time.

The next three steps focus only on the acceptance gaps:

1. Separately authorize the private 28-reference merge, format import and independent reopen round trip; every nuclide's complete subtree and
   energy-group bit pattern must match exactly, and a non-pass cannot be used for material states. The supervised entry is now prepared but not yet run.
2. Reuse the three prepared material states and check P0, signed P1 and the original scalar/matrix sources of all 177 microscopic entries
   and 18 macroscopic mixtures; keep the original semantics of the high-energy scalar update range, without forcibly smoothing it out.
3. Only after the material checks pass, set a separate budget for coupling under the new data and an accuracy comparison against the same CE reference;
   the old CLOSED/9 MET cannot be inherited as acceptance for the new material epoch, and the data fix cannot be guaranteed to eliminate the k bias.

This time there was no library merge, TONE, transport/Picard, CE or production replacement; no recompilation or disk cleanup either.
Automatic goal continuation does not constitute authorization for the native runs above; the existing monitoring is still paused. The overall SPOD goal is not met.

## Completion record: last four fuel references independently verified (2026-10-02)

Final status for Pu241, Pu242, U235, U238:
`PASS_FINAL_FOUR_FUEL_REFERENCES_ONLY`. Ended at Beijing time Oct 2 23:30:50.247566,
total elapsed 8700.198 s (about 2 h 25 min), within the original 6 h limit, zero retries.
39 new stages (11 PENDF, 14 GROUPR, 14 DRAGR) completed, plus 5 explicitly marked
Pu241 cache-control stages; the cache was not counted as a new run. Managed session 54923 exit code 0; an independent
process table check confirmed this batch's supervisor, worker and native child processes exited.

The in-budget saved-state review passed; all four reports in REVIEW are
`DIRECT_TEMPERATURE_REFERENCE_COMPLETE`. The original five-temperature controls match exactly record by record:
Pu241/Pu242/U235/U238 with 1997/1397/2012/2012 records respectively; the 12 new actual-temperature combinations
keep 18 finite dilution points, P0 is non-negative at all temperatures, and signed P1 is fully preserved. The saved-state low/high-pass
replays are all `GENDF_TO_STORED_SCATTER_EXACT`, without clipping or relaxing gates.
The window from review log creation to controller end was 134.612 s, under the 600 s reserve.

The post-completion read-only independent audit re-verified 1698 unique input/cache/output/evidence identities, the receipts of the 39 new stages
and 5 cache stages and the genuine termination records, all passing, in 20.012 s, without starting native programs or
doing any other numerical replay. The sealed artifacts of the preparation, the isolated checker, the already passed 16+4 species and the old failed batch are unchanged.
The old 8-fuel batch is still `FAILED_NO_RETRY`. WORK's `completed.json` keeps the sealed
`COMPLETE_PENDING_INDEPENDENT_REVIEW`; the final pass comes from REVIEW and CONTROL,
with no write-back or overwrite of sealed evidence.

This batch's directory prefix is `validation/artifacts/d4a-final-four-fuel-temperature-run-20261002`;
the SHA-256 of each directory's own `result.sha256`:

- WORK: `c6cb88874275c903869c8b428165ec66c26b8cdd251933ee43115b9b07fad5c7`
- CONTROL (same name plus `-control`): `4d1277fdc3a9f5c34ecb1f54a007b0a76fa144e55cfc175281f6b8725d2a8000`
- REVIEW (same name plus `-review`): `80e13092ede89ae055090fa94188a54b1736a2577391d6e181478f4053e43421`

The existing `spot-d4-a` monitor is paused and will not enter new computation automatically. The next actual dependency is assembly of the private candidate library
and validation of the three material states, not yet started, requiring separate explicit budget authorization; the production library is not replaced.
This run only completes the data references and does not mean a new material state, new k or SPOD accuracy pass. The historical low-pass GENDF
missing limitation remains; CLOSED/9 is iteration MET only, k=1.2847437576547476, with a reactivity difference relative to CE
still −1095.56180284 pcm. Full accuracy/discretization error/repeatability and IRENA full-core validation are not complete.

## Launch record: one-time reference batch for the last four fuels (2026-10-02, historical)

The user explicitly replied "approved" to the immediately following 6 h budget. Runs only the 39 new native stages for Pu241/Pu242/U235/U238
and 12 new temperature combinations; reuses Pu241's 5 already passed control stages,
and does not recompute the already passed 16 species or the four references Am241/Pu238/Pu239/Pu240. Before launch the 1173
input identity re-checks passed, about 103 GiB disk free; no files deleted and no physics parameters changed.

Driver `validation/d4_reference/history/run_final_four_fuel_temperatures.py`, WORK is
`validation/artifacts/d4a-final-four-fuel-temperature-run-20261002`, CONTROL/
REVIEW use the same name with a suffix appended. The controller's real start was UTC `2026-10-02T13:05:50.005042+00:00`
(Beijing time Oct 2 21:05:50.005042); native/initial-check deadline Oct 3 02:55:50.005042,
overall deadline 03:05:50.005042. 21600 s in total, the last 600 s reserved for independent review; not an expected completion
time. Stop on failure/timeout, no retry, no resume, no automatic entry into material/TONE/transport/Picard/CE
or production library replacement; the old failed batch and all sealed artifacts are kept as they are.

Managed session 54923; initial supervisor 70156, caffeinate 70165, worker 70179,
outer watchdog 70180. After verifying the real commands, start times and parent-child relations, the first
`Pu241/expanded/low/pendf` actually ran at 21:06:06 (NJOY 70228, inner watchdog
70229). Before entering that stage the cached Pu241 controls passed again. PIDs change by stage; liveness must not be
judged from old PIDs, nor signals sent blindly. At launch the native log had a PURR cross-section component consistency message;
the original log is kept in full; no data clipping, no gate modification, and the running state is not treated as a pass.

The hash of the approval record `d4a-final-four-fuel-temperature-approval-20261002.json` is
`5bc7159c31f00d60c826f2a86703aa74d9c69efb700058b726d8588f3d692a59`;
CONTROL's `authorization.json` is
`2a0e21d1e17ea5b6c28bc976c70ed0d4e5553b0a69004bd3f73b5a1ea6db8527`.
The driver, preparation manifest and candidate programs use the fixed hashes below; no recompilation or change to active code.
The existing `spot-d4-a` monitor was updated to this batch's scope and set back to ACTIVE, checking every 15 minutes, silent
when normal and with no actionable change; it notifies once on completion/failure and pauses, without starting follow-up computation.

Only with complete evidence for the 39 new stages and 5 cached ones, the 4 original numerical checks and an in-budget independent saved-state
review can `PASS_FINAL_FOUR_FUEL_REFERENCES_ONLY` be recorded. This is still only a data reference:
the historical low-pass GENDF missing limitation remains, there is no new material state or k yet; CLOSED/9 iteration MET does not equal
an accuracy pass, and the −1095.56 pcm bias and the complete SPOD validation goal are still unresolved.

## Pre-launch preparation record: four saved-state references independently passed (2026-10-02, historical)

Am241, Pu238, Pu239, Pu240 completed an independent saved-state review with the isolated corrected checker:
for each, the five-temperature controls and eight-temperature extensions re-ran the original numerical checks and matched the original initial-check reports exactly
item by item; 44 real stage terminations/receipts were checked individually (39 original new stages, 5 Am241 cached).
The 1159 source identities were unchanged before and after; elapsed 105.558 s. This is an independent partial saved-state review,
not a resumption of the old failed batch, nor a conversion of it into a pass; no native program was started.

The result and the subsequent fixed input graph are saved in
`validation/artifacts/d4a-final-four-fuel-temperature-prepared-20261002`:
`retained_review.json` is `PASS_FOUR_SAVED_FUEL_REFERENCES_ONLY`; the original low-pass
GENDF missing limitation and `production_accepted=false` are kept. All 12 manifest re-checks passed;
the hash of `result.sha256` is
`ced38db2a36f66d42887c2a507c1cce4d02c85e19a0b5c2964f437fc4704de32`.

What follows covers only the 12 actual-temperature combinations of Pu241/Pu242/U235/U238: **39 new native stages**
(11 PENDF, 14 GROUPR, 14 DRAGR), plus reuse of the 5 stages of the Pu241 five-temperature controls.
Pu241 only adds the 6 extended-temperature stages; the others have 11 stages each. The four re-checked fuels and the earlier 16 species are not recomputed.
Three graph negative tests passed: missing stage, wrong high-pass parent library and missing cache identity are all rejected; the high pass only connects to this case's
corresponding low pass, never back to the old defective production library. The original five temperatures, 18 dilution points, P0/P1 and thresholds are unchanged.

The new entry `validation/d4_reference/history/run_final_four_fuel_temperatures.py` reuses the existing
one-time supervisor, adjusting only this case's scope, cache objects and budget; 1173 entry pre-checks passed.
Five tests passed in 33.684 s in total, including 39-stage synthetic scheduling, 5 cached stages not recomputed, no retry after first error,
rejection of eight kinds of invalid authorization, and a real control replay copying Pu241's four existing GENDF/DRAGLIB files into a temporary layout
(600 scattering/1428 non-scattering/900 low-pass records/90 finite tables). The temporary copies are deleted with the
tests and the sealed source files are unchanged; these tests made no NJOY or Dragon calls.
Entry hash `50b2ce6863a98fd12531d3a4f008ea41cd9d975f5f324078d0760f00312643e1`.
`driver_status=NOT_IMPLEMENTED_NOT_AUTHORIZED` in the preparation plan is the
record at generation time; since then the entry has completed the static/short validation above, **but still has no computation authorization for this batch**.

Proposed: one overall 21600 s (6 h), of which the last 600 s is reserved for independent review: native/initial check at most
21000 s, review at most 600 s and bound by the overall deadline; stop on failure/timeout, no retry, no resume.
This time is only a computation budget, not a physics parameter or completion-time guarantee. The future WORK is
`validation/artifacts/d4a-final-four-fuel-temperature-run-20261002`, CONTROL/
REVIEW use the same name with a suffix appended; none created yet. A disk re-check at Beijing time 20:42 showed about 104 GiB free;
the earlier space bottleneck is resolved; still re-check before launch, and sealed artifacts must not be deleted automatically. Monitoring stays paused;
no approval record was created and no batch was launched.
This is still only a data-reference continuation, not including material/TONE/transport/Picard/CE or production library replacement.
No new k; CLOSED/9 is iteration MET only; the −1095.56 pcm accuracy gap and final validation are still unresolved.

### Capacity check: earlier risk and 20:42 update (2026-10-02)

An earlier read-only check found 22.125 GiB free. Using the file sizes of the previous batch's 44 actual stage directories,
together with the sizes of the last four original ENDF/PENDF/GENDF/libraries and the 8/5 temperature node counts as a capacity analogy,
the retained file size for the new 39 stages plus 5 cached is about 21.44–26.25 GiB. **This is a capacity scenario, not
strict lower/upper bounds**: nuclide sparsity may differ, and it excludes native transient peaks and disk growth from other tasks.
No compression, deduplication or deletion of intermediate files is assumed; these analogy ratios do not enter any
physics algorithm, cross section or acceptance gate. Recorded as
`validation/artifacts/d4a-final-four-fuel-capacity-scenario-20261002.json`.

So at that time 22 GiB could not be considered enough space; it was recommended to free about another 15 GiB or provide independent work
space, then re-check before launch; this is only an operational margin recommendation, not a capacity guarantee. Project `lib+bin`
totals only about 33 MiB, `.git` about 0.37 GiB; no huge Git temporary packs like those in the old cleanup were found.
The largest directory seen, a 22.06 GiB oblique native response directory, has complete results and checksum manifests and is not classified as garbage;
no other validation task or sealed artifact was touched. This round deleted 0 files and did not start the 39 stages.

At Beijing time 20:42 another read-only check showed free space had become about 104 GiB; this was not the result of deleting files in this round,
and who freed the space was not verified. Then only the new entry `--check` was run: all 1173 identities
passed, the required inputs of the 39 new stages and 5 cached ones are still complete, and no native program was started.
The earlier capacity-scenario JSON is kept as a historical record, without rewriting its 22 GiB and not-admitted conclusion. Under the current
capacity scenario, space is no longer a launch blocker; native transient peaks and growth from other tasks still need watching.

The next native step now only awaits explicit approval of the new batch's 6 h budget; prior cleanup is no longer required.
The cleanup check only proposed candidates; no deletion authorization was obtained and no deletion was performed. Automatic goal continuation
does not constitute computation or cleanup approval; no approval record was generated, monitoring was not resumed, and the old failed batch's
remaining budget was not reused. All short preparations are complete; the final SPOD goal is not yet reached.

20:48 cleanup re-check: the four earlier cache directories (Homebrew downloads, npm, C/C++ index, pip)
no longer exist; not deleted in this round. Dragon has two new Git temporary packs, of which `tmp_pack_rHeKhH`
is held by a Git staging process started at 20:41 and is still growing, so it cannot be deleted per the old candidate list.
The other temporary pack of about 1.42 GiB is also left alone for now; the repository object directory is not cleaned while concurrent Git operations are running.

## Previous native batch: 8 fuels stopped at the Pu241 checker coverage gap (2026-10-02)

This one-time batch has ended, `FAILED_NO_RETRY`. Started at Beijing time 01:09:59.957682,
exited at 03:32:37.158853, 8557.157 s including cleanup; not a timeout. Managed session 15117 returned
exit=2; the full process list confirmed this batch's supervisor/worker/NJOY all exited; no signals sent,
no retry, no resume. Monitor `spot-d4-a` was paused through the app interface.

44/83 new native stages completed, plus reuse of 5 Am241 control stages. The actual-temperature references of the 4 species Am241, Pu238, Pu239,
Pu240 passed per-nuclide initial checks; for Pu241 only the 5 stages of the five-temperature controls completed normally,
the control check rejected and it did not enter the extended temperatures; Pu242/U235/U238 were not started. The whole-batch independent
numerical review was not executed; the 4 initial checks cannot pass for whole-batch acceptance.

The failure cause has been located from the original files and the DRAGR source: `check_mt51_repair.py:72` requires every
selected MF6 channel to have `NL=2`. In the new Pu241 low/high GENDF and the original historical high GENDF, MT16, MT17,
MT91 are all `NL=1,NZ=1,NG=370`, 3 per temperature, 15 across five temperatures; the first rejection was new high
GENDF line 16501 MT16. The original DRAGR `fmatr` reads by each channel's NL with arrays zeroed first,
and `drasc:1996–2018` only accumulates the orders present in that channel; so mixed P0/P1 orders already exist in the
original production path. This is insufficient checker coverage, not evidence that the new processing lost P1.

The minimal next step only fixes the checker in an **isolated copy** and replays the saved state: keep each channel's real NL,
and when accumulating write only into the corresponding order. One cannot just change `NL==2` to allow 1, because the existing `total += part`
would broadcast a single-order array into P1; the replay must follow the original DRAGR per-order semantics and keep REAL32 bit-for-bit
comparison, P0 non-negativity, complete signed P1 and all original checks. The old failed inputs/checker/outputs are all kept.
This is not yet a Pu241 control pass; there is also no new native processing authorization. The remaining 39 native stages need a separate
budget and cannot automatically reuse the unspent seconds of this run; already completed products should not be recomputed without reason.

Post-failure read-only evidence audit, 7.107 s: 771 input/staging/cache/output identities consistent; for the 44 new
stages and 5 cached ones, genuine termination, returncode=0 and output hash were checked separately; the 5 cached source copies
match exactly. WORK's local 576-item manifest and CONTROL's 3-item manifest all passed; the manifest hashes of the original preparation, the first 16
partial reviews and the Am241 control independent review are unchanged. This is a failure evidence check, not extra
numerical acceptance, an in-budget review or a native run. At this point about 22 GiB disk free; no evidence deleted.

- WORK `result.sha256`:
  `c470a5f1c12db2fd1282ceb02d77ddee14c8334bd9f5c8c3ea4d7ad9d6cc9b59`.
- CONTROL `result.sha256`:
  `2912b4dd6817d4ca1a88c8213df940bf8c1cfa248bdfdd6bbbacebff26592c30`.
- Pu241 new high GENDF:
  `bcbb7b8a396dbd2db927b9b0672061caf436f685fdf0af113b7d7362362ff67d`;
  new low GENDF: `e7b273bcca75297beca4bebbde7c4827f8947a497c6d17d3904131c1b92893e3`;
  original high GENDF: `75dec3538333e14d75de3672e43b5c6ce734abaeaa12f4ada5b6d6a05649e46d`.

No new material state, new k or SPOD accuracy pass; CLOSED/9 is still iteration MET only, and the original −1095.56 pcm
accuracy gap is unresolved. No empirical parameters, no threshold relaxation, no CE rerun.

### Follow-up short validation: the isolated mixed-order checker passed (2026-10-02)

The minimal fix above was completed in the independent directory
`validation/artifacts/d4a-pu241-mixed-order-checker-20261002`, without replacing the original
`validation/d4_reference/check_mt51_repair.py`, the batch module or any native program.
Compared with the original checker there are only four changes: reaction channels may have NL=1 or 2; elastic still requires NL=2; thermal scattering
order must match elastic order; per reaction only the orders actually present are accumulated, and P0-to-P1 broadcasting is forbidden. The original DRAGR
storage constants, REAL32 bit-for-bit comparison, P0 non-negativity, signed P1 and all other gates are unchanged.

8 short synthetic tests passed, covering P0 not polluting P1, the original thermal correction, signed P1, elastic/thermal order
rejection, rejection of unsupported NL/energy groups, and single-bit storage tampering still being rejected. Then using only the saved state
replay, the total elapsed time including input before/after identity checks was 46.740 s, with 1151 source file identities unchanged:

- Pu241 original five-temperature controls: the low/high passes' 600 scattering storage entries in total match bit for bit, 1428
  non-scattering records match the original library exactly, 900 low-pass records are fully kept, and 5 temperatures × 18 finite
  dilution points, 90 weighted tables in total, pass the original checks. Only then is `REPAIRED_FIVE_POINT_CONTROL_PASS` obtained.
- Pu240 regression: control and extended-temperature check results are completely identical item by item with the two reports saved in the failed batch;
  these original reports were not changed, and the other three initial-check results were not automatically promoted to independent acceptance.

All 9 `result.sha256` items in the new directory re-checked successfully; the manifest hash is
`720617bcb23d7746730c63cbdf160e6478aff267ad0549e8f168f01572f94b2b`.
The original checker hash is still
`c1ec0d5b832626b4d26c4f1ec0515fe9400dcc9608bbcddfd39c527701e3d69d`;
the original batch and CONTROL manifest hashes keep the values above, and the status is still `FAILED_NO_RETRY`.
Those 47 s are a saved-state validation of the isolated checker, not an additional review of the original 8 h batch, not
whole-batch independent acceptance, and certainly not new Pu241 temperature data or a new material state. The historical low-pass GENDF missing
limitation remains; this round made no NJOY/Dragon/TONE/transport/Picard/CE calls.

The shortest continuation only adds the 39 native stages not yet executed: 6 Pu241 extended-temperature ones, plus 11 each for Pu242/U235/U238;
the existing 44 new stages and 5 cached ones should not be recomputed. A new independent batch must declare the reuse
lineage, the checker's new identity and a separate budget, and run only after authorization; the old failed batch cannot be resumed.
There is currently no authorization for follow-up native computation, and monitoring stays paused; the production library, physics closure, rank2 and alpha=1
are unchanged, and the −1095.56 pcm accuracy gap is unresolved.

## Historical: remaining 8 fuels approved and launched (2026-10-02)

The user explicitly replied "approved" to the immediately preceding one-time 8 h proposal. Before launch 567 identity checks passed,
about 47 GiB free; after confirming that the new WORK/CONTROL/REVIEW did not exist, it was launched only once.
Actual launch UTC `2026-10-01T17:09:59.957682+00:00`, Beijing time
**Oct 2 01:09:59.957682**; native/initial-check deadline **08:59:59.957682**,
overall hard deadline **09:09:59.957682**. Independent review at most 600 s and not beyond the overall deadline;
total budget 28800 s; cleanup may need a few extra seconds. 20261001 in the directory names is the preparation date.

- WORK: `validation/artifacts/d4a-remaining-fuel-temperature-run-20261001`.
- CONTROL/REVIEW: same name plus `-control`/`-review`; read CONTROL's
  `run_status.json` and `controller.log` first; the driver is `run_remaining_fuel_temperatures.py`.
- Approval record: `validation/artifacts/d4a-remaining-fuel-temperature-approval-20261002.json`,
  hash `04764b755426b6a7303f68225ab548b7fd6ebc3b47dd1d7e1c123a4b46a4cade`;
  CONTROL/authorization.json is semantically identical, hash
  `01a1514deeb8bf5a55f5493ef93ee1afb1705ec4eb017edc517d58589c728f3e`.

Real commands, start times and parent-child relations were verified: supervisor=38750, caffeinate=38759,
worker=38761, outer watchdog=38762. The first stage `Am241/expanded/low/pendf` actually started at
Beijing time 01:10:11.254387, NJOY=38771, inner watchdog=38772; native PIDs
change stage by stage, so signals must not be sent based on old PIDs. Managed session 15117 may be polled briefly; an observation failure does not mean death.
The Am241 cached controls passed the original checks again in this new layout, without native recomputation of the controls.
The existing monitor `spot-d4-a` was updated and enabled: silent when there is no actionable change, notifying once on completion/failure.

Read-only follow-up at about 01:59 Beijing time: Am241's 6 extended-temperature stages and the per-nuclide initial check are complete;
`comparison.json` is `DIRECT_TEMPERATURE_REFERENCE_COMPLETE`, 1392
control records match exactly, the dual parsers agree, P0 is non-negative at all nodes; 8 temperatures × 18 dilution points, 144
finite tables in total, pass; both passes' scattering storage replays exactly, and 1008 low-pass records are kept. Pu238's original five-temperature
controls passed, extended-temperature processing in progress. This is 1/8 per-nuclide initial checks, not a whole-batch independent review pass.

Only 83 new native stages, 5 cached stages, 8 species/24 new temperature combinations. During the run the active
code/decks/checkers/programs/dynamic libraries or original data are not changed; no recompilation, no retry, no resume, no added budget.
No material/TONE/transport/Picard/CE is started and the production library is not replaced. Completion requires independent verification of each directory's manifest,
the genuine termination/receipts of the 83 new stages and 5 cached ones, the 8 control/extended-temperature comparisons and the independent review; the cache does not
pass as new runs; the end state `PASS_EIGHT_FUEL_REFERENCES_ONLY` is not a SPOD accuracy pass either.
**No new k; the −1095.56 pcm bias is still not accepted. Automatic goal continuation is not authorization for the next computation.**

### Plug-in check completed while waiting (Oct 2 02:31)

Read-only static check in 0.377 s, 55 source identities passed; the two parsers read the three old material states consistently:
177 entries, 35 nuclides, 79 unique temperature combinations in total, with no duplicates/omissions. 41 combinations already have independently passed
direct temperature references, 24 combinations belong to this 8-fuel batch and are still uniformly marked as pending independent review; the other 14 combinations
are 7 Mo nuclides, which keep the original library interpolation and do not falsely claim existing direct nodes or new material-state acceptance.
Record: `validation/artifacts/d4a-material-reference-coverage-20261002/coverage.json`;
manifest hash `4b261b5ab86dbf999ad1a3aa337288f24d8752ab203441cacb6346b20a7acfb3`.

Shortest continuation after this batch passes: (1) privately import the selected references and verify the round trip; (2) after obtaining a separate explicit budget,
run the three material states at 650/750/850°C with the existing workflow, keeping the original density/geometry/NOTX=3/TONE settings;
(3) check P0 and signed P1 and the scalar/matrix sources of all 59 microscopic entries and 6 macroscopic materials per state,
including Mo, which still uses the original interpolation; one cannot just apply the checks of the original two Fe56 entries. No new
transport/Picard before the materials qualify. This time no new library was generated, no active file modified, and no native computation executed.

02:40 supplementary read-only interface check: `src/LIBINP.f:94,204–214` sets `MAXLIB=20`,
counted by distinct file names; therefore one cannot attach the 28 new references plus the original library, 29 files in total, per nuclide directly to
the same LIB object, and the source limit is not raised/recompiled for this. The minimal candidate path is to reuse the existing
DRAGR pure merge mode to organize the 28 accepted new references and the 7 original Mo data sets into one **private**
35-nuclide library, then follow the original material process. No merge or material solution has been executed yet.

The original merge input `Fe56/file_data_dcendf_Fe56` is `dragr / 0 0 0 0 0 29 30 0 / stop`;
candidate `dragr.f90:283–307` merges via `xsmequ`, skipping cross-section processing when the five nuclear-data input units are 0.
This is an existing data-organization path, not reprocessing of nuclear data. Its original energy-group consistency
check has a `1e-3` relative tolerance, which **cannot replace this project's exact input/round-trip checks**: in future
all 35 nuclide subtrees, the global energy-group bit pattern, finite dilution tables and P0/P1 must be checked; records must not be lost,
nor may old and new same-name nuclides overwrite each other and be used without verification. The merge and material runs need a separate budget; the 8-fuel
batch budget does not include them. Source hashes: LIBINP
`c13816d1921739233c9c7e4e00dace01c4409401a88de78541fd7b48d099cbd3`;
candidate DRAGR `047ed05e54c54aad2681ce1796bec72f47a0118a2d80295d0d9929e4e42381ac`.

03:09 supplementary read-only energy-group compatibility check: the 20 independently passed references and the 7 original per-nuclide Mo
ASCII libraries, 27 in total, have identical REAL32 bit patterns for all 371 energy group boundaries, strictly decreasing and positive.
The dual parsers agree, and the original file hashes are unchanged before and after; elapsed 10.149 s, no native program started.
The little-endian REAL32 byte hash of the common boundaries is
`a523fa82e777af6f726f497f8a1ba2488b208e1c8be3453aa2e663595b2e0df0`.
Reading reused the existing `strict_xsm` directory-header adapter (hash
`b1ed1d010ba4b780ee7ea11c5d883ef4f14b72a0eca54f5d1d7e7f7fbb450cf7`),
with no change to the parser or library content. This only rules out energy-group incompatibility for these 27; it does not yet cover the
8 fuels being run, does not prove that the per-nuclide Mo files have the same complete subtrees as the production merged library, and does not replace future merged-library
round-trip, material or accuracy acceptance. The first direct use of the LCM parser was rejected by the native XSM directory header;
the check was then completed with the project's existing adapter path; this is not a native computation retry.

## Historical preparation: static inputs and short tests for the remaining 8 fuels (2026-10-01)

The previous round's Am241 comparison is completed substantive progress; this round only does static preparation/short tests, with no NJOY
or Dragon execution. The remaining Am241, Pu238/239/240/241/242, U235/238, 3 actual
temperatures each, 24 new combinations in total; the original five points, 370 groups, P0/P1 and each nuclide's original 18 finite dilution points
are unchanged. Results for the first 16 species are only reused, not recomputed; this Am241 five-temperature comparison is not recomputed either.

The fixed graph has 83 new native stages (23 PENDF, 30 GROUPR, 30 DRAGR), plus explicit reuse of
Am241's 5 completed stages. The 35 new control stages belong only to the other 7 species, and the 48 extended-temperature stages
cover all 8; the high pass always reads the corresponding new low-pass result and can never connect back to the original defective production library.

Preparation directory `validation/artifacts/d4a-remaining-fuel-temperature-prepared-20261001`,
manifest hash `fe53976ce30fcb1da9dc9618a4694ba27192b20e2d43c872aed561bd02447249`.
Static preparation 5.753 s, 562 identity checks passed; 6 graph/reuse negative tests passed in 3.968 s.
Entry `validation/d4_reference/history/run_remaining_fuel_temperatures.py` reuses the original time-limited
supervision and numerical checks, adding no physics algorithm; 4 authorization/synthetic scheduling tests passed in 1.916 s, including
simulated 83 stages, 5 cached stages not recomputed, stop at first error and rejection of 8 kinds of invalid authorization. Synthetic tests are not physics evidence.
Entry read-only pre-check of 567 identities passed; the future WORK/CONTROL/REVIEW were not created.
Entry hash `0cfd6f21b2567981ce17a09de015618bf5d28225a27a179a5a077a56019531dc`.

A supplementary real cache-linkage test passed in 13.363 s: the 4 accepted Am241 GENDF/DRAGLIB files were
copied into a temporary work layout and replayed for real with the unmodified `control_check`, matching the sealed comparison item by item
exactly (600 scattering, 823 non-scattering, 630 low-pass retained, 90 finite dilution tables).
This is not a synthetic numerical test, and no NJOY/Dragon was executed; original inputs and copies were hash-checked,
the temporary copies were cleaned up when the test ended, and the sealed results, the 83-stage preparation manifest and the execution entry were unchanged.
At this point the new batch still had no budget approval, and no actual WORK/CONTROL/REVIEW was created.

**Requesting one overall 28800 s (8 h), of which at most 600 s for independent review; stop on failure/timeout,
no retry.** The native/initial-check deadline is the overall start + 28200 s; the post-check and overall deadline take the earlier.
This is a new budget proposal, not a resume of the old failed 8 h batch or a transfer of its remainder. The historical
CPU of the original five-point PENDF and the Am241 measurement are only for cost explanation and do not promise wall-clock duration; the original DRAGR concat log does not include
complete processing and cannot be used to underestimate the budget. Currently about 50 GiB free; check again before actual launch.
No automatic entry into TONE, material, transport, Picard or CE, and no replacement of the production library. The original SPOD accuracy gap
is unchanged; preparation completion does not equal data or final validation passing. Awaiting approval of this independent budget.

## Current: Am241 four-stage comparison and independent review passed (2026-10-01)

The user explicitly approved the immediately preceding one-time 600 s proposal (including 120 s independent review). Only the 4 stages of the original five-temperature
Am241 low/high GROUPR and DRAGR were executed, reusing the existing PENDF; no retry, no extended temperatures, no
other nuclides/materials/transport. Started at Beijing time 21:51:25.949763, completed at 21:55:41.789513,
255.839 s including cleanup, before the 22:01:25.949763 hard deadline.
Status `PASS_AM241_CONTROL_ONLY`; the production library was not accepted or replaced.

- For the five temperatures of the low/high passes, MF6/MT51 correctly changed from NZ=1 to NZ=10; non-MT51 content and the control
  grid match exactly. Infinite-dilution MT51 changed only in principal group 89, so one must not claim infinite dilution is completely unchanged.
- GENDF-to-DRAGLIB scattering storage of the two passes, 300 entries each and 600 in total, replays exactly; 823
  non-scattering records match exactly; the 630 low-pass finite-dilution records are fully kept in the high-pass final library.
- The 90 reconstructed weighted P0 tables for the original five temperatures × 18 finite dilution points are all non-negative, and signed P1 is fully kept;
  this is a data-table check, not a normalized material-state or transport acceptance. No new empirical parameters or tolerances.
- The low-pass range comparison uses controls rebuilt from the previously sealed original inputs; it does not pass itself off as the missing historical low-pass GENDF.
- An independent process replayed all checks and matched the initial check exactly; then 515 file identities were re-verified read-only,
  and the WORK/CONTROL/REVIEW manifests with 54/4/2 items and the 51-item preparation manifest all passed. The related processes have exited.

Run evidence: `validation/artifacts/d4a-mt51-mf6-control-run-20261001`;
control/review are the same-name `-control`/`-review` directories; the approval record is
`validation/artifacts/d4a-mt51-mf6-control-approval-20261001.json`.
WORK manifest hash `df477bf4790bc08b20d87b523608a26dac7c192f65c8f27b47c79a98b100ff94`;
CONTROL manifest hash `8844e1a1478fbee22bda431fd11e5bbd51955e04941bb95a2bb6d5ba0c74244e`;
REVIEW manifest hash `a34f33befde7386cb4e4fcf4bc0c9700459b3fd7a6d16f8df2151a3a5e4fe1aa`.

The old 24-nuclide failed batch and the independent review evidence of the 16 completed species are kept as they are. The shortest next step is to reuse these
results and this Am241 comparison to prepare the remaining control/actual-temperature processing for the 8 fuels not yet completed;
new native computation must separately declare scope and total budget and obtain approval, and cannot borrow the remaining seconds of this run.
**No new material state or k; CLOSED/9 is still only iteration MET, and the −1095.56 pcm accuracy gap has not passed.**

## New saved-state evidence: independent replay of 16 completed products passed (2026-10-01)

This historical step had no new processing authorization; the read-only independent replay took 30.916 s and started no NJOY/Dragon.
Strictly limited to the 16 completed species and 31 new temperature points, it re-checked 50 native stage terminations and receipts,
and re-ran the dual-parser, original five-point/global record, complete P0 non-negativity and signed P1 checks; for Cr52
the corrected controls, scattering storage and finite dilution checks were also replayed. All results matched the first initial check exactly,
with 2120 control records identical bit for bit in total (Cr52 per the corrected five-temperature comparison, not restoring the defective old values).
Input/program identities were checked before and after the review; the original batch status `FAILED_NO_RETRY` did not change.

Result `PARTIAL_REFERENCE_REPLAY_PASS` only means these 16 data references can be kept for later
staging; it does not automatically replace the production library, nor does it mean the full 24-species batch, material state or SPOD accuracy passed.
At that time Am241 and the other 7 fuels were not yet accepted and the 600 s Am241 control proposal was awaiting approval; the separately approved
comparison validation of the previous section has since been executed, and the actual-temperature extension is still not executed.

Independent evidence: `validation/artifacts/d4a-completed16-temperature-review-20261001`;
`review.py` is the read-only replay entry, `review.json` lists per-nuclide results, and 3 local manifest re-checks passed;
manifest hash `33daf827f7f6b8e5a2e97064469fa99254e6d98f6b66717a5d0ff1d21dc8bc9c`.
This is a read-only partial review done separately after the failure, not an automatic independent full acceptance of the original 8 h batch.

## Historical preparation: mfd=8 minimal candidate compiled/short-tested (new processing not authorized at the time)

In an independent directory the existing candidate's 46 source/build inputs were copied, adding only one line
`if (mfd.eq.8.and.mtd.eq.51) nz=nsigz`; the original mfd=6 patch, integrator and compression are unchanged.
The original integrator already has per-dilution-point loops over flux, cross section and reaction rate; what is added here is the entry dimension selection,
not an empirical correction factor. Incremental patch `validation/d4_reference/history/mt51_mf6_candidate.patch`.

5 short tests passed in 5.837 s: compiling the selection segment extracted from the real source and iterating over 129600 combinations,
only the NZ for internal mfd=8/MT51 changes and all other combinations are unchanged; 9 original evaluation branches checked; the originally failing
Am241 is still strictly rejected; the original repaired Cr52 control still passes. An independent full candidate compile passed in 5.843 s,
linked to its own dynamic library, without executing NJOY/Dragon. This compile test does not replace physics integration validation.
All 355 identities of the old runtime package are still identical; the old failed status, checker and production library were not changed.

Preparation directory: `validation/artifacts/d4a-mt51-mf6-control-prepared-20261001`.
66 original input identities and the 51-item local manifest verified; manifest hash:
`04542c7ffed3810825d0336d04d8748cc7c434474ae430ac4313c87f273eada5`.
`plan.json` gives the 4-stage dependencies, reusing the low-pass PENDF generated in this run and the original high-pass PENDF,
and re-runs only the Am241 low/high GROUPR and DRAGR (original five temperatures, original 18 finite dilution points).
The high pass must import the new low pass; low/high MT51 dimensions, bit-for-bit unchanged non-MT51, unchanged non-scattering, complete
scattering source replay and low-pass retention must all pass; looking only at dimensions or normal program termination is not enough.

**The requested new budget is one 600 s overall limit, including 120 s independent review, no retry.**
The old total of 211.376 s for the same four stages is only a cost reference; after enlarging the MT51 dimension the original runtime is not guaranteed.
No more PENDF/PURR generation, no processing of new temperatures/other nuclides, no automatic entry into the remaining batch or material/
transport. Automatic goal continuation does not equal approval of this item; currently there is only static preparation and compilation, no native stage started.
The previous round was substantive progress (generating local products and locating the missed path), not waiting or restating status;
the final SPOD goal is still not met, and the new short physics validation needs this separate authorization.

## Current: batch stopped after the Am241 control check rejected; the MT51 patch missed the internal mfd=8 path (2026-10-01)

This approved one-time batch has ended with status `FAILED_NO_RETRY`, not a timeout.
Started at Beijing time 04:04:26.647031, stopped at 04:59:33.189670, 3306.530 s including cleanup.
In total 55/138 native stages terminated normally, and 16 nuclides/31 new temperature points passed per-nuclide initial checks;
Am241's low/high five-temperature control processing completed, but the control check rejected, and its new-temperature processing was not started.
The whole-batch independent review was not executed; the 16 initial-check passes cannot be taken as formal acceptance of the 24 references.
No retry, no resume, no added budget; monitor `spot-d4-a` is paused. This run's controller and worker
have both exited; another native-layered task on the machine does not belong to this batch and was not signaled.

Read-only diagnosis has pinned down the rejection cause: the whole-file hashes of Am241's original GENDF and candidate GENDF are both
`565b38a257781a656a9ae1764a1a5671bf5583b685c12615cc7f762381c22231`.
For all five temperatures MF3/MT51 is NZ=10 while MF6/MT51 is still NZ=1. The original evaluation's MT51 is in
ENDF MF6; GROUPR's automatic selection sets it to internal `mfd=8`, and writes it as MF6 on output.
The existing one-line patch only covers internal `mfd=6`, so it did not act on Am241. **One must not change the checker
to accept NZ=1, nor claim Am241 has been fixed.** The same original evaluation branch also includes Pu239, Pu242,
U235; the MT51 of Cr52 and Pu238/Pu240/Pu241/U238 is MF4 → internal mfd=6.

Post-failure read-only verification passed: WORK manifest 653 items, CONTROL manifest 3 items, frozen RUNTIME
355 items, work inputs 356, staged inputs 153, outputs 55, and 55 normal terminations/receipts.
The original production library, programs and all frozen inputs are unchanged. WORK manifest hash:
`80599b4c0041ea27c736ee59b80dfe0a77b07208d4273c06e2b604764925ac79`;
CONTROL manifest hash: `d5c371ddc4ca646bdd43189bcfe998c9d5db07a27f40a53a40ec282a07e06aad`.
Diagnosis record: `validation/artifacts/d4a-remaining-temperature-failure-review-20261001/diagnosis.json`.

Shortest next step: add the MT51 internal mfd=8 branch in the isolated candidate, first run a short control validation using the already generated Am241
PENDF, still requiring bit-for-bit unchanged non-MT51 and exact replay of the scattering storage source; only after passing
prepare the remaining fuel scope. The 16 completed species and the Am241 low-pass PENDF are kept; the whole batch is not redone first.
This authorization ended with the failure; any new native validation/processing needs a separately listed scope and budget and approval.
**Still no new material state or k; CLOSED/9 is iteration MET only, and the −1095.56 pcm accuracy gap still has not passed.**

## Historical: one-time 24-nuclide batch approved and launched (2026-10-01)

The user explicitly replied "approved" to the immediately preceding 8 h proposal. After verifying the frozen runtime package and 355 file identities,
and confirming that WORK/CONTROL/REVIEW did not exist, it was launched only once; managed session 37193.
The controller actually started at UTC `2026-09-30T20:04:26.647031+00:00`, Beijing time
**Oct 1 04:04:26.647031**; overall hard deadline Beijing time **Oct 1 12:04:26.647031**.
Native stages and per-nuclide initial checks end at 11:54:26.647031; the last 600 s are reserved for independent review.
28800 s in total, not a per-nuclide budget; on failure or timeout keep evidence, no retry. Exit cleanup may need a few extra seconds.

- WORK: `validation/artifacts/d4a-remaining-temperature-run-20261001`
- CONTROL: WORK's name plus `-control`; read `run_status.json` and `controller.log` first.
- REVIEW: WORK's name plus `-review`; the existing controller performs an independent replay with no native computation.
- RUNTIME: `validation/artifacts/d4a-remaining-temperature-runtime-prepared-20261001`;
  the hash of `result.sha256` is still `6a64f5d9418e1cec170a10db022593eb04f8cebbade6af804caba989246bef0a`.
- Approval record: `validation/artifacts/d4a-remaining-temperature-approval-20261001.json`,
  hash `96817d000522a2a120828326f4ec1fa644bc38a470d710558853b12ed509322c`.
  The semantically identical authorization copy in CONTROL is sealed independently; differently formatted JSON is not required to be byte-identical.

Actual commands/start times/parent-child relations verified: supervisor=40093, caffeinate=40102,
worker=40103, outer liveness watchdog=40104. NJOY changes PID per stage; the initially observed
groupr=40116 has ended normally; liveness must not be judged, or signals sent, based on old PIDs.
The first C12 PENDF/GROUPR ended normally and DRAGR actually started; this is not a whole-batch pass.

This batch is limited to 24 nuclides, 55 actual temperature combinations and 138 fixed stages, keeping the original five temperature nodes and
the fuels' original two-pass dilution structure; no clipping of negative values, no empirical parameters, no relaxing of bit-for-bit checks. During the run
the frozen scripts, checkers, decks, original data, programs and private dynamic libraries are not modified, and the whole production library is not replaced.
After completion, check the WORK/CONTROL/REVIEW manifests, all stage terminations and the independent review results;
monitoring is silent while running normally with no actionable change, and notifies once on completion or failure, then pauses.
No automatic entry into TONE, material states, transport, Picard or CE, and the completed Fe/Na/O/He are not redone.
**SPOD accuracy acceptance still has not passed: CLOSED/9 iteration MET and the −1095.56 pcm bias are unchanged.**

## Historical: 24-nuclide controlled runtime package frozen while awaiting 8 h authorization (2026-10-01)

The existing bounded process/supervisor and numerical checks were wired up; no new processing. 6 short self-tests passed,
outer 6.194 s (test body 6.086 s): 138-step topology and original file bit patterns, fuel low/high linkage,
rejection of wrong dependencies, no run directory created/no process started without approval, rejection of missing native termination lines,
and exact replay of the 300 original saved scattering records each for Cr52/Am241 plus rejection of single-ULP low-pass record tampering.
The run order is sorted only by independent case cost: 15 ordinary single-pass, Cr52, 8 two-pass fuels;
inputs, temperatures, dilution tables and physics gates were not modified.

The controller allows only one 138-stage run, stopping on failure/timeout with no retry. Of one 28800 s proposal,
28200 s is for native stages/per-nuclide initial checks and the last 600 s is kept for an independent replay without native programs;
control logs, original outputs and the independent review are in separate directories, and sealed outputs are not overwritten. Any next TONE,
transport, Picard, CE or production library replacement is outside the scope of this batch. The fuels' historical missing low-pass GENDF
is written truthfully into the check results; the replay of the regenerated low pass is not passed off as a bit-for-bit comparison with the missing old file.

Runtime package: `validation/artifacts/d4a-remaining-temperature-runtime-prepared-20261001`.
All 4 local manifests passed, and the merged 355 file identities re-checked successfully; the manifest's own hash:
`6a64f5d9418e1cec170a10db022593eb04f8cebbade6af804caba989246bef0a`.
The entry is `validation/d4_reference/run_remaining_temperature_batch.py`:
`--prepare` does static preparation only; `--run` additionally requires a real user approval record binding this manifest/24 species and 55 temperature combinations/
138 stages/28800 s total and no retry; no approval record has been created at present.

The first static preparation rejected a dynamic library path typo before creating directories/starting native programs;
it was located, per the original sealed manifest and the actual link, as `candidate/build/source/libnjoy.dylib`;
the program and dynamic library were unchanged, and no new native budget was used. The final runtime package seals only the corrected version.

**The new budget still has no explicit authorization; nothing was started and there is currently no NJOY/Dragon process to wait for.**
None of the earlier rounds (scope census, two-pass preparation, MT51 qualification and this controlled linkage) obtained this new authorization.
The safety preparation is complete; from here no more repeated audits or background polling are added. Awaiting the user's explicit approval of
one 8 h overall hard limit (including a 10-minute review, no retry, no automatic entry into material/transport).
The complete goal is not met: CLOSED/9 is still only iteration MET, and the −1095.56 pcm accuracy gap still has not passed.

## Latest: MT51 scattering numerical checker completed saved-state qualification test (2026-10-01)

This time, using only the existing Fe56 control/corrected data, an independent storage replay was completed in 8.120 s: the 300
NJJS/IJJS/SCAT records in each of the two paths match bit for bit, and another 346 non-scattering records are bit-for-bit unchanged in both paths.
The original GENDF is completely identical except for MF6/MT51 (ignoring only the sequence-number column); scattering record changes were not exempted as a whole class,
and no numerical tolerance was added. The checker replays the original DRAGR algorithm; the 1e-6 and
1e-8 used by the original compression are existing constants of the audited program, not new SPOD parameters or new acceptance thresholds.

The changes were quantitatively traced to their source: the 990 element changes at infinite dilution are in G27/28 and come from MT51 itself; of the 7038
element changes in the finite-dilution storage, 48 changes in G61/62/73/86/114 are caused only by the original compression,
with values before compression completely identical. All signed P1 is kept; negative correction terms are not clipped. All 7 negative cases were
rejected: P0/P1 single-ULP tampering, non-scattering single-ULP tampering, wrong MAT, wrong temperature, non-MT51 tampering,
missing dilution point. During test development, the "missing point" case once failed because a storage mismatch was triggered later instead of the expected missing-point error;
the complete dilution table check was moved earlier, and the final qualification test passed, with no native rerun.

Tool: `validation/d4_reference/check_mt51_repair.py`; reproducible entry
`qualify_mt51_repair.py --output <new nonexistent directory>`. Frozen evidence directory
`d4a-mt51-storage-checker-review-20261001`, manifest hash:
`d9c644cdbd1e931496ab3d60f44fe4047757dba57531a1c54e5d025f12df823b`.
In addition, a read-only replay of the existing Fe56 seven-temperature GENDF/library matched 420 records bit for bit, confirming the REAL32 node mapping
of the actual temperatures; this extra terminal check is not in the 600-record frozen report above.

**No new processing, material state, transport or k.** The whole original production library and Dragon hashes are unchanged; the CLOSED/9
MET and the −1095.56 pcm accuracy bias are unchanged. This proves data source/storage arithmetic, not that all MT51
integral values or the final SPOD accuracy have passed; the other nuclides and the fuels' two passes still need their own checks.
The next step only reuses the existing controlled driver to wire in this check, without building another framework; the 28800 s proposal for the remaining 24-species batch
still has no explicit authorization; nothing is started and the old budget is not borrowed.

## Current: the fuels' original two-pass inputs restored; 4 h proposal withdrawn, new batch not authorized (2026-10-01)

Preparation found that the previous round's scope census missed the fuels' first pass: the original library of the 8 fuels actually has
18 finite dilution points per temperature, while the saved PENDF/GENDF/last decks contain only the 9 high-dilution points.
The existing Dragon-side manifest and the original PyNJOY source are explicitly low/high two-pass, not a new parameter; this time no Dragon-side task was run
or modified. Simply changing the last DRAGR to build a new library would lose 9 points, so the 90-input
draft was rejected and `DO_NOT_RUN.json` added; there was no native computation failure or production library modification.

The correct batch is still 24 species/55 actual temperature points: 15 ordinary single-pass, Cr52 self-shielded single-pass,
and 8 fuels keeping the original low/high two passes. The low pass builds a library independently, the high pass imports that low-pass
output with the original append card, and both passes use the same complete temperature table; the original five-point old library is not used to insert intermediate temperatures directly.
Of the 9 corrected comparisons only the high-dilution PENDF can be reused; the 8 low-dilution control PENDFs must be rebuilt per the original
low-dilution configuration, and the high-dilution PENDF cannot stand in for them. This makes the whole batch 138 stages, not 90.

14.565 s of static preparation and 5.413 s of saved-state self-tests are complete. The 138 inputs were regenerated and re-checked verbatim;
the old controls of the three sample classes matched exactly with 87/665/1392 records, and single-ULP changes, wrong temperature
and missing fuel low-dilution points were all rejected. The 18-point numerical bit patterns of all 8 fuels at all five temperatures equal the union of the historical
low/high tables, keeping signed P1. The 143-item preparation manifest re-check passed; directory:
`d4a-remaining-temperature-twopass-prepared-20261001`, manifest's own hash:
`94c5373cfce61979fe0270c1b0a0fb386907fea1c9c40a9642a92c0bb1dda656`.

**No new processing started yet; input preparation does not mean the complete checker/runtime package is ready.** The next safe
work is to add the MT51-specific numerical comparison and the controlled execution/independent review entry, reusing existing tools.
The 4 h proposal was withdrawn: the saved CPU record of 3636.1 s missed 8 low passes and excludes DRAGR, so it cannot
justify calling the whole batch a short test. The corrected recommendation is **one overall hard limit of 28800 s (8 h), of which
600 s reserved for post-checks, no retry**; not yet approved, and not a completion-time guarantee. No TONE,
transport, Picard, CE or production replacement. The original CLOSED/9 MET and −1095.56 pcm bias are both unchanged.

## Historical: final-processing scope census of the remaining 24 species (2026-10-01, two-pass omission corrected)

This read-only census took 4.032 s with no new native computation. The remaining 24 species/55 actual temperature points fall into two classes:
15 species with NSIGZ=1 (29 points) can follow the light nuclides' old five-point exact comparison; the other 9 species with NSIGZ=10
(26 points: Cr52, Am241, U235/238, Pu238/239/240/241/242) all have 10 columns in old five-point
MF3/MT51 but only 1 column in MF6/MT51, and are affected by the existing MT51 fix. The latter should use the saved
PENDF to build a five-point comparison of the same corrected version and trace MT51 changes against the old GENDF; one cannot require the
erroneous finite-dilution records to stay unchanged, nor directly exempt any scattering change.

The original PURR of the 8 fuel nuclides actually generates URR tables; Cr52 takes the no-URR copy; the other 15 have no PURR.
The candidate/control PURR sources are identical; seeds/probability-table parameters are not tuned, and randomness is not used as a reason to relax regression.
The old 24-species PENDF+GROUPR already used 3636.1 CPU seconds, excluding DRAGR, new nodes and corrected comparisons.

The next recommended item is **completing the 24 species in one batch, overall hard limit 14400 s, including 600 s post-check reserve, no retry**.
This is a new budget proposal, not approved, not started, and the inputs and checkers are not yet fully prepared; do not borrow
the earlier 600 s authorization. Only nuclear-data references, no entry into TONE/transport/Picard/CE, no production library swap.
The three material states will be validated together afterwards; the original CLOSED/9 MET and the approx. −1095.56 pcm accuracy bias are unchanged.

The source file/manifest re-checks of this census passed; the original XSM and Dragon are unchanged; evidence directory
`d4a-remaining-temperature-scope-20261001`, manifest's own hash:
`4ef73af448e7dfd5f01123a92f73c390d8bac7609acc5324aabcb3447f118731`.
See [the two comparison classes and next batch scope](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/light_nuclide_actual_temperature_plan.md).

## Completed: three-nuclide direct temperature references, independent review passed (2026-10-01 02:25)

This sole 600 s authorization has been used up, no retry. Started 02:17:10.775376, processing/first check completed 02:24:52.661060
(461.885 s); independent review ended 02:25:05.786426, 475.011 s in total,
before the 02:27:10.775376 hard deadline. supervisor/worker/NJOY/watchdog have all exited.

For Na23/O16/He4, P0 is non-negative in all 370 groups at the 8 actual temperature nodes; all 23 new and old nodes were checked.
The original five points and global records, 236 in total, are identical bit for bit (82/102/52). The two expansions agree on the bit patterns of the 6297400 P0/P1
matrix elements across the 23 nodes, and the dual parsers agree; 156 file identity checks passed.
The original production library and Dragon are unchanged; P1 keeps signed values, no empirical coefficients are added, and interpolation rules are not changed.
The thermal-group matrix error of linear interpolation is 6.97–8.79 times that of cubic, so global linearization must not be promoted just to remove negatives.

Run directory `d4a-light-nuclide-actual-temperature-run-20261001` manifest hash:
`5dcaf988f6114a7a4508e61bd8480c4497a53e45d91bdc2341ef18c6ca246f37`;
independent directory `d4a-light-nuclide-actual-temperature-review-20261001` manifest hash:
`76b5f359d61bc00271d4f18168bd3e454eacc302857aa52918792cff3c5ed0ff`.
The run status is not overwritten; the final data-reference conclusion takes the independent review PASS_THREE_NUCLIDE_REFERENCE_ONLY.

No new material state, new k or coupling acceptance; the original CLOSED/9 MET and approx. −1095.56 pcm bias are both unchanged.
The next step is first to organize direct temperature processing of the remaining 24 nuclides by actual cost and confirm whether their original control data
are affected by the existing MT51 fix, then set a new budget; once complete, do the full material validation together.
No automatic entry into new processing/TONE/Picard/CE; local absence of negatives is not taken as a complete physics/accuracy pass.
See [three-nuclide completion results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/light_nuclide_actual_temperature_plan.md).

## Historical: single 600 s three-nuclide reference approved and launched (2026-10-01, ended)

The user's "continue" accepted the immediately preceding 600 s total budget for the three nuclides; launched at 02:17:10.775376 Beijing time,
hard deadline 02:27:10.775376, 120 s reserved for checks, no retry. Run directory
`validation/artifacts/d4a-light-nuclide-actual-temperature-run-20261001/`;
initial supervisor=23392, worker=23402, observation session 25705. Verify real process identities;
do not rely only on these PIDs. The driver runs PENDF/GROUPR/DRAGR per nuclide, and only after the original five-point exact comparison
passes does it move to the next nuclide; any failure stops, without changing the budget or acceptance conditions.
Post-check directory `d4a-light-nuclide-actual-temperature-review-20261001/`, which must not overwrite run evidence.
No recompiling/changing active inputs/swapping the original library; no entry into TONE, transport, Picard or CE.
This only validates the Na/O/He actual temperature nodes, not a complete SPOD accuracy pass.

## Historical: three-nuclide short experiment prepared, once blocked on a new 600 s authorization (2026-09-30)

Over three consecutive goal rounds (budget request and input preparation, saved-state priority analysis, verification before this stop),
the same new processing authorization was still not received. The 12-item preparation directory manifest all passed again; there are only static preparation
and read-only analysis directories, no new processing run directory. The complete untruncated process list and real commands confirm
that the existing Dragon belongs to another Dragon project task; this SPOT experiment has no native process to wait for.
No more repeated preparation is added and the old authorization is not consumed. Recorded as blocked, awaiting the user's explicit approval of the one
three-nuclide 600 s total experiment below; the complete SPOD goal is not met, and the current local validation is not renamed final acceptance.

### Completed preparation and read-only conclusions

A 13.466 s saved-state analysis was completed without starting new native computation. The real temperature requirement of the three planes is 35
nuclides/79 combinations; the 27 nuclides with negative P0 in the previous material state cover 63 of those combinations, so the single-state 43
combinations no longer represent all of D4. Fuel/inner He vary with plane as 923.1500244/1023.1500244/1123.1500244 K;
other materials stay at 748.1500244 or 893.1500244 K.

The mix4/G240 macroscopic column sum vs scalar difference is fully decomposed with exact rationals: total difference
7.651746273040771e-6 = microscopic saved difference 1.1448066906728262e-6 + matrix density accumulation rounding
2.792231814098458e-6 + scalar density accumulation rounding 3.7147077682694873e-6.
The last two terms account for about 85.04%; the original REAL32 density replay of matrix and scalar matches bit for bit. The first term still contains the
microscopic processing path and cannot automatically be called rounding or a physics acceptance pass; no acceptance tolerance was added.
Evidence: `validation/artifacts/d4a-temperature-scope-and-roundoff-20260930/`,
manifest's own hash `3ac992981dbfc42c5e1471d1952befa13b7539cfd552d85662dd9f9ae5179bc8`.

The next item converges to all 8 actual temperature points of the three nuclides Na23/O16/He4, plus the original 15 control points.
9 inputs and static checks are sealed in
`validation/artifacts/d4a-light-nuclide-actual-temperature-prepared-20260930/`;
prepared.sha256's own hash
`ff03adfabb1719b5cd2033c1676dd55f0bd84768a5e467d253ac25c93fe69c61`.
Only temperature tables/counts/number of reaction cards change, and the three DRAGR inputs are byte-identical; the original data, existing NJOY and
private dynamic library identities pass, nothing compiled. Static checks do not mean the original five-point numerical regression has been executed.

**Pending explicit approval: one 600 s total for the three nuclides, including 120 s post-check, no retry. Not approved,
not started.** No entry into TONE/transport/Picard/CE, no production library swap, no extension to the remaining 24 nuclides.
The old 27-nuclide PENDF+GROUPR already took 3677.3 CPU seconds, not yet including DRAGR, so the whole batch cannot pass as a short test.
The previous Fe56 material authorization is used up; automatic goal continuation does not authorize this new computation.

A subsequent 7.603 s saved-state check supports this priority: Na/O/He account for 70.8652% of the density-weighted
sum of absolute values of all microscopic negative entries, and their negative contribution appears in 4491 of the 5844 macroscopic negative entries.
The two expansions agree bit for bit, and the six-material matrices are again reproduced numerically exactly via the original REAL32 density path.
This is not a reaction-rate/power/k error share, nor a prediction that 4491 entries can be eliminated; no flux or
volume weighting was used and no new cross sections were generated. The other 24 nuclides remain within the validation scope.
Evidence `d4a-light-nuclide-priority-audit-20260930/result.sha256`'s own hash
`fd9014027f52e46bc6a2a4be435a96e5de9736d04628455d3d5f6913bc7563c0`.
The budget still has no new authorization; this read-only analysis started no new NJOY/Dragon computation.

The original SPOD CLOSED/9 iteration MET is unchanged; the approx. −1095.56 pcm accuracy bias still has not passed. See
[three-nuclide short experiment](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/light_nuclide_actual_temperature_plan.md) and
[material results and exact decomposition](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/actual_temperature_material_result.md).

## Historical: remaining negative-P0 mechanism and 10 high-energy scalar differences reproduced exactly (2026-09-30 04:26)

Using only the saved state and same-source nuclide ASCII, a 28.960 s read-only analysis was completed, with no new native solve,
nuclear data processing, compilation or production modification. P0 at the temperature nodes of all 35 nuclides is non-negative; the 1942870
G282–370 matrix values of the 59 material entries are all reproduced bit for bit by the original cubic sqrt(T) interpolation.
The remaining 43 negative-P0 entries correspond to 27 nuclides/43 actual temperature combinations; all negative values are in that thermal-group
range and are all reproduced exactly. So the temperature-interpolation mechanism of negative P0 in this material state is located, and it is not just Na.

The 10 SIGS00 differences are not rounding: they are mix2/G1–2, mix4/G1–6, mix6/G1–2.
The LIBDRB finite-dilution branch re-sums over all groups and applies MIN(total), while TONDRV→LIBDEN only updates
the macroscopic scalars of G25–281. The unclipped scalars of the original temperature nodes, after density mixing, reproduce all 144
macroscopic G1–24 values bit for bit; replaying the finite branch reproduces the microscopic G1–24 values of the 59 entries bit for bit. This explains the
two lifecycles behind the 10 differences; one cannot forcibly overwrite the macroscopic values with a final microscopic full-group reconstruction, let alone
uniformly clip high-energy scattering with neutron multiplication to total. This conclusion is not an endorsement of that MIN as a general physics correction.

10 interpolation/rounding helper tests passed. Evidence manifest's own hash:
`bec1508302b7efebe1dffaefcf82718fbe989a4b403697d635fb378ab9df97da`, located in
`validation/artifacts/d4a-saved-temperature-and-scalar-audit-20260930/`.
The nuclide ASCII and the merged runtime library both have fixed identities, but this time nothing was re-exported per nuclide from the merged XSM;
there was no historical runtime branch instrumentation. The rounding decomposition of the macroscopic mix4/G240 column sum vs scalar is still a separate open item.

The next step converges on two things: organize the direct temperature requirements and budget uniformly for the three material states actually run,
to avoid passing the 43 combinations of the single 650°C state off as the full D4 requirement; and complete the exact arithmetic decomposition of G240 from the saved state.
For now no new processing/TONE/Picard/CE may be started, no empirical parameters added, and the global interpolation rule not replaced.
The complete SPOD accuracy still has not passed; iteration MET, local data fixes and final accuracy must be reported separately.

See [material validation results and follow-up source check](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/actual_temperature_material_result.md).

## Historical: actual-temperature Fe56 material validation completed; negative P0 of other nuclides located (2026-09-30 04:17)

This explicitly approved single 600 s validation has ended, with no retry, Picard/CE or production replacement.
Started at Beijing time 04:09:35.240442, driver completed at 04:15:38.108249 (362.866 s),
independent review passed at 04:16:11.556430; saved-state source check ended at 04:17:12.745972,
all before the 04:19:35.240442 hard deadline. The original supervisor, worker, Dragon and watchdog have exited.

- The original TONE gate passed: 4 iterations, error=4.513e-6 <= 1e-5.
- Fe56 at two actual temperature nodes: returned P0 is non-negative in all 370 groups; P0/P1 in G282–370 are bit-for-bit identical to the
  directly processed nodes. The original NOTX=3 is unchanged, and the 59 material identities are kept.
- All 22301 records of the complete MICROLIB are saved and the two parsers agree; the microscopic independent export,
  metadata and macroscopic subtree correspondence checks passed. 77 protected/result files independently verified.
- **The overall material physics acceptance still has not passed**: macroscopic negative P0 is 5844 entries (originally 6054), and the other
  43 nuclide entries still contain negative P0. Replaying with saved densities and REAL32 multiply-add in the original nuclide order,
  all 821400 macroscopic P0 matrix values of the six materials agree; the negative entries are not newly created by macroscopic synthesis.
- The same replay has another 10 group values of SIGS00 inconsistent; the original macroscopic column sum/scalar issue is not closed yet.
  No new empirical tolerance, no clipping of negative entries, and signed P1 is not treated as negative P0.

Shortest next step: use the saved data to check the temperature-interpolation source of the remaining negative P0, starting with the most negative
Na entry (mix1, 748.1500244 K); at the same time locate the actual accumulation path of the 10 scalar differences.
Both are read-only analyses first, without rerunning materials. If new nuclear data processing or coupled computation is needed, the specific scope and budget must first
be declared; the current authorization does not include follow-up new native computation. Solving the local Fe56
problem cannot be described as a complete SPOD accuracy pass, and the existing CLOSED/9 MET cannot be treated as a CE pass.

Evidence, manifests and conclusions are in [this round's material validation results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/actual_temperature_material_result.md).

## Historical: previous material attempt failed early, not retried under the old authorization (2026-09-30 03:17)

After explicit user approval, the sole 600 s attempt started at 03:17:42.774559 and became
`FAILED_NO_RETRY` 0.737762 s later. The library import was normal; the new driver then wrongly verified the temporary `EXPORT` copy that CLE had already
cleaned up normally, raising FileNotFoundError. Neither the round-trip export nor the material solve started.
This was an implementation error in the file check I added, not a physics/cross-section/convergence failure; the remaining budget was not consumed
on an automatic rerun. The 13-item failure evidence manifest and all original inputs re-checked successfully; supervisor/worker have exited.

The minimal corrected version is prepared in
`validation/artifacts/d4a-fe56-actual-temperature-material-retained-input-prepared-20260930/`:
only the import declaration is changed to `SEQ_ASCII EXPORT :: FILE './EXPORT' ;`, explicitly keeping the work copy,
without relaxing the original hash check. Physics and material decks are unchanged; 3 short tests, the static pre-check and the preparation manifest passed.
No new native execution. The next 600 s total/120 s post-check still needs separate approval and must use a new run directory,
with the driver's PREP and manifest hashes pointing to the new preparation; the failed directory is not resumed, no entry into Picard/CE.
Details in [this failure and the minimal fix](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/actual_temperature_material_attempt.md).

## Historical progress status: once blocked on the 600 s material validation authorization (2026-09-30, since approved and executed)

Over three rounds after the actual-temperature references completed (budget request, static preparation, this read-only re-check),
the same new material run authorization was still not received. The six preparation file hashes all passed again; the directory has only
inputs/static checks and manifests, no material computation started. The complete process list and real-command re-check confirmed
that the currently live Dragon belongs to another Dragon project task, and this SPOT experiment has no pending process; no
other task was interfered with. Input preparation is sufficient; no more preparation layers or repeated identical diagnoses. Goal marked
`blocked`, to resume after the user explicitly approves this one 600 s total material validation; the complete SPOD goal is not met.

## Next material validation: minimal inputs prepared, not approved, not started (2026-09-30)

Preparation directory: `validation/artifacts/d4a-fe56-actual-temperature-material-prepared-20260930/`.
The original Fe56 material process and import/export processes are reused byte for byte; the main deck only adds a complete MICROLIB export,
ensuring `microlib.ascii` is saved before the object is deleted. No new driver framework, compilation, TONE or transport.
The identities of the original repaired Dragon, the original whole library, the geometry/material processes and the new Fe56 seven-temperature library were verified.
The original NOTX=3 is kept. A static table lookup confirmed that material item 12 at 893.1500244140625 K hits
node 4 exactly and item 35 at 748.1500244140625 K hits node 3 exactly, both with a single weight of 1.
This is not actual LIB/TONE run evidence; parsers and material convergence still await one approved execution.

The budget pending explicit approval is still a single 600 s total, including import/round-trip verification/one material state/checks,
with 120 s reserved for post-check, no retry, no entry into Picard/CE, no production library replacement. After execution check the
59 material identities, the original TONE gate, the thermal-group columns of the two returned Fe56 P0 against the direct node data, the sign of macroscopic
P0, and keep the complete microscopic object for micro/macro consistency replay; the final accuracy must not be declared passed
merely because negative entries vanish. Automatic goal continuation is not authorization for this new native computation.

## Current: Fe56 actual-temperature reference completed, independent review passed (2026-09-29 20:33)

The sole 600 s experiment that the user explicitly "approved" has completed, with no retry or follow-up native computation.
Started 20:27:03.760383, processing/first comparison completed 20:32:17.185979 (313.425 s);
independent review completed 20:32:46.281751 (342.521 s total), within the 20:37:03 hard deadline.
PENDF/GROUPR/DRAGR all ended normally; the 645 records of the original five temperatures and global invariants are identical bit for bit,
the dual parsers agree, and 65 protected file verifications passed. This run's supervision and native processes have all exited.

The infinite-dilution G282–370 actual reference shows: at 748.15 K the relative L1 of the linear/cubic P0 matrices is
0.816851%/0.0840453%, and at 893.15 K 0.0555968%/0.00481986%.
Cubic has 637/206 negative P0 entries respectively; linear and direct processing both have 0. Although linear is non-negative, it has
9.72/11.53 times the unweighted matrix error of cubic, so global NOTX=1 cannot be promoted on this basis.

The next item narrows to: only Fe56 uses the two actual temperature nodes from this run, keeping the original Dragon/NOTX=3 and
other nuclide and material settings unchanged, running one material state on its own and saving the complete MICROLIB.
Recommended 600 s total including checks, 120 s reserved for post-check, no retry; **not yet approved or started**.
This round had no TONE, transport, Picard, CE, production library replacement or new k; complete SPOD accuracy has not passed.
Results and the frozen manifest are in [actual-temperature results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/actual_temperature_reference_result.md).

## Historical execution status: once blocked on a new 600 s authorization (2026-09-29, now lifted)

The same gap remained for three consecutive goal rounds: actual-temperature reference preparation and budget request, read-only re-check,
and verification before this stop. The three prepared input hashes passed; the directory only has inputs and manifests, no native execution
products; the previous material computation's supervisor/worker/Dragon/watchdog have all exited. There is no pending
computation for this task. No need to keep adding preparation layers; the goal is marked `blocked`, awaiting the user's explicit approval of the
single 600 s Fe56 actual-temperature reference below; automatic goal continuation does not constitute authorization. The complete SPOD goal is not met;
the existing iteration MET cannot replace the still-unpassed CE accuracy, interpolation and complete physics validation.

## Historical preparation: two actual-temperature references for Fe56 (the original wait has ended; see results above)

The verified same-source original library, the corrected MT51 library and the Dragon-side Fe56 P3 archive all only have
293/550/900/1200/2000 K, with no direct reference at the 748.1500244140625 and
893.1500244140625 K used by this material. The existing corrected NJOY executable and private dynamic library are reused;
their identities match the original sealed manifest, so no compilation is needed; another P3 library route cannot be treated as this case's numerical reference.

The minimal three processing inputs are statically prepared in
`validation/artifacts/d4a-fe56-actual-temperature-prepared-20260929/`.
Only the two actual temperatures are added (7 points in total), the temperature count updated and the corresponding GROUPR reaction cards repeated;
DRAGR is byte-identical, and other numerical settings are unchanged. The original BROADR explicitly broadens each from 0 K, not a
per-temperature bootstrap; the original PURR has no unresolved resonance parameters, and the original processing path is kept without bypassing it.
The static input difference check passed; the original five temperatures will serve as regression controls within the same computation.

Requesting a new single 600 s total, including processing and checks, with 120 s reserved for post-check, no retry.
Basis: the original 5-temperature PENDF finished in 15.3 CPU s, and the most recent GROUPR/DRAGR took 17.217/90.100
wall-clock s; this is not a guarantee for the 7-temperature runtime. Scope is only the Fe56 nuclear data temperature reference: no TONE, transport,
Picard, CE, whole-library generation or production replacement. The new temperature accuracy comparison is first limited to infinite-dilution G282–370, where the temperature effect alone
has been proven, and is not passed off as acceptance of all nuclides/complete material/final k accuracy.
Plan in [actual-temperature reference](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/actual_temperature_reference_plan.md).
Currently only preparation; no new native computation executed; the previous 900 s authorization cannot be borrowed for this new experiment.

## Saved-state rounding diagnosis: the difference cannot be closed directly as "about 1.5 ULP" (2026-09-29)

The previous round was substantive progress; this round continues read-only analysis, with no new native computation or production modification.
After restoring ASCII values to the declared REAL32, the largest P0 difference over six materials/370 groups is still at mix4/G240:
the first-order actual floating-point column sum minus scalar is `3087/268435456 = 1.14999711513519e-5`,
relative 1.7666244e-7, equal to 1.50732421875 scalar ULPs; not caused by ASCII printing.
The same kind of difference for the old cubic was 1.3154296875 ULP. The exact rational rounding intervals do not intersect,
so "only the final separate stores to REAL32" is not a sufficient explanation; fixed ascending/descending REAL32 column sums
are also not equal to the saved SIGS00. No summation order was cherry-picked and no new acceptance threshold was established.

LIBDEN lines 368/371 do REAL density-weighted accumulation of scalars/matrices separately; earlier cumulative rounding
may still contribute, but this deck only exported Fe56 and macroscopic data, and the complete MICROLIB was deleted by the original deck.
The worst location is a 9-nuclide MOX fuel mixture containing no Fe56; this run's existing output is insufficient to
replay its mixing path exactly. The old CLOSED/9 microscopic state cannot stand in for this first-order self-consistent state.

6 short tests passed; input/source identities are the same before and after; evidence is in
`validation/artifacts/d4a-linear-material-roundoff-audit-20260929/analysis.json`.
This is a diagnosis that rules out a simple explanation, not a physics admission failure or a new gate for passing.
The next substantive validation should prioritize an independent actual-temperature reference, while keeping the complete microscopic material object for consistency
replay; the same material computation should not be repeated just for a relative difference of about 1e-7. No new native computation is approved yet.

## Current: first-order material comparison and independent review completed, negative P0 vanished, not yet production admission (2026-09-29 16:40)

The user again explicitly "approved"; the new attempt is in
`validation/artifacts/d4a-linear-temperature-namefix-tone650-run-20260929/`.
Started 16:33:51.765406, hard deadline 16:48:51.765406, including private compile/link, one original material state
and post-check, 120 s reserved for post-check, no retry, no entry into transport/Picard/CE.
With the original file name kept, the control program's whole-file hash returned exactly to the repaired version `873ad142…331fef`;
the private candidate compile/link passed, material computation started at 16:33:53 and ended normally at 16:39:33, 341.408 s in total.
TONE converged at iteration 4, ERROR=4.400e-6, meeting the original 1e-5. The negative P0 counts of the two Fe56 entries went
206→0 and 637→0 respectively; negative macroscopic P0 entries across all six materials went 6054→0, all without clipping or scaling.
The identities/densities/temperatures of the 59 nuclides match the original D4, and the strict Fe56 check passed. Signed P1 terms are kept.

The independent review completed at 16:39:50; 129 checks (including repeated protected items) passed before and after, and an independent sparse IPOS
reconstruction agrees with the dense matrix. The 36-item run manifest and 2-item review manifest re-verified; the original 5 processes have exited.
Run manifest hash: `6dbcf7a175ef03f07f73621c1c194eff8d1cf0642f2d9edbdb88f943348e12cf`;
review manifest hash: `51cb02a67359b71ab869ac2aae7856c7d1362b4ed3cd20f12ed8b3f86f500efa`.
Review directory: `validation/artifacts/d4a-linear-temperature-namefix-tone650-review-20260929/`.
The original controller keeps `COMPLETE_PENDING_INDEPENDENT_REVIEW`; the independent conclusion is saved separately, without overwriting evidence.

Still not releasable to production: the P0 column sum minus scalar difference at mix4/G240 is 1.15395e-5, with scalar 65.0957336,
relative about 1.77e-7 (about 1.5 REAL32 ULPs of that scalar). This makes rounding the priority direction to check,
but the error-source proof is not yet complete; no new threshold is added on this basis, nor is it directly judged a new physics defect.
The earlier held-out node check also showed that first-order non-negativity does not mean interpolation accuracy passes; the actual-temperature reference is still missing.
This round only establishes a material diagnosis of the first-order private candidate, without replacing production source/library/runtime; no new k or CE result.
The complete goal is still CLOSED/9 iteration MET, CE accuracy FAIL; no new transport/Picard/CE authorization.
The next step first reuses existing saved data to settle rounding and interpolation accuracy, without directly rerunning nine rounds.
The original failure scene is left untouched; the "awaiting approval" text below is all historical status before this new approval.

## Latest: approved first-order material trial stopped at the build identity check, no new material result (2026-09-29 16:27)

After the user explicitly approved a single 900 s total, it started in the new directory
`validation/artifacts/d4a-linear-temperature-tone650-run-20260929/`
at 16:24:31.087709 and became `FAILED_NO_RETRY` 0.632997 s later. Only the unmodified control was linked;
its whole-file hash differs from the repaired version, so the candidate was not compiled, the material directory was not created,
and there was no TONE or transport/Picard/CE. The original supervisor 40684 and worker 40693 were verified to have exited.

A read-only re-check has established: the 11 code/data segment descriptions and all segments with file payloads are identical bit for bit;
pre-signature differences are limited to the UUID, LINKEDIT length and signature length; the signature identifier contains the output file name.
I named the control `Dragon_control` while the original repaired version was called `Dragon_scattering_probe`,
yet required the two whole-file hashes to be identical; this was a preparation error, not a physics failure.
The minimal fix is to keep the original output file name in a new private directory, still requiring exact whole-file hash equality,
without relaxing admission or changing binary headers/signatures. This run is not resumed, not relinked, and the remaining budget is not borrowed.

Run manifest hash: `065d97e991369d713d385e52967e2acff1decbc84270e3603258e9115e3ec667`;
independent review in `validation/artifacts/d4a-linear-temperature-tone650-review-20260929/review.json`.
84 sealed/source file before/after checks passed, completed at 16:26:59, before the overall deadline 16:39:31; the original failure status
is unchanged, and production source/runtime/nuclear data library were not replaced. The complete goal is not met; no first-order material physics conclusion.
Another attempt needs a new single 900 s approval, still covering the private build, one material state and post-check, no retry,
no entry into transport/CE. The "not yet approved" paragraphs below are historical status before this failure.

The file name fix has been applied in the independent preparation directory
`validation/artifacts/d4a-linear-temperature-namefix-prepared-20260929/`.
Only the two control output names and the preparation notes changed; the candidate LIBDRA is byte-identical to last time; syntax and exact difference
checks passed, and the original whole-file hash admission and 900 s/120 s post-check budget are unchanged. The new copy has no attempt.lock,
build or material directory, and nothing was compiled/linked/run. The new 900 s approval is still absent; automatic continuation does not replace authorization.

## Current execution status: awaiting new material comparison authorization (2026-09-29)

Reproduction of the negative-P0 root cause, the minimal one-line private candidate and the held-out temperature accuracy check are all complete. The new single 900 s
authorization is still absent, for three goal rounds now: static preparation and request, held-out node check, verification before stopping.
The final verification of the two new audit manifests, 5 items in total, all passed; production LIBDRA/LIBLEX are unchanged; the previous material
attempt is still `FAILED_NO_RETRY`, and its supervisor and all original child processes have exited. The complete process list is untruncated;
the only Dragon belongs to another task on the dragon side and is not something this project is waiting on.

No need to add more preparation layers or repeat audits; the current goal is marked `blocked`, awaiting the user's explicit approval of the
[single 900 s private material comparison](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/linear_temperature_material_plan.md).
Automatic goal continuation does not constitute approval. This budget includes private compile/link, one material state and post-check,
no retry, no entry into transport/Picard/CE; the comparison cannot be used directly as production release.
The complete delivery goal is unchanged and not met: CLOSED/9 iteration is MET, CE accuracy still FAIL.

## Latest: Fe56 negative P0 reproduced bit for bit by temperature interpolation (2026-09-29)

The read-only investigation after the material attempt ended is complete. Reusing the existing Dragon-side temperature weight implementation, and independently replaying
the `LIBDRA → LIBLEX` source: the default `NOTX=3` does cubic interpolation in sqrt(T), and
both actual Fe56 temperatures 893.150024/748.150024 K produce negative weights. P0 at the five original library temperature nodes
is entirely non-negative, but the signed-weight combination produces the negative values in the saved state.

All 65,860 matrix elements of G282–370 for the two materials agree bit for bit with the new material output and the old saved state;
all 843 negative elements are reproduced exactly. So this batch of negative P0 comes from the existing temperature interpolation, not newly introduced by this MT51
finite-dilution fix, nor caused by the SPOD outer iteration; the whole CE bias is not attributed on this basis.
4 short unit checks passed, original input and physics source identity checks passed before and after, with no native solve, compilation,
library replacement, clipping or threshold adjustment. The original material controller `FAILED_NO_RETRY` is unchanged.

First-order sqrt(T) interpolation on the same saved data is only an offline candidate observation: the two adjacent node weights are non-negative,
and the thermal-group negative P0 entries above are 0; this is not a validated replacement method. If continued, the minimal next step is to privately validate
that the existing first-order interpolation uses the same set of weights for all reaction data, not just fixing P0; accept the material data first,
then consider transport. New material computation needs a separately approved hard budget and is not executed automatically. The macroscopic mix4/G240 inconsistency,
interpolation accuracy and the D4 CE difference are still unresolved; physics validation is not declared passed just because non-negativity holds.

Evidence: `validation/artifacts/d4a-fe56-temperature-interpolation-audit-20260929/analysis.json`;
detailed values in [Fe56 candidate results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/fe56_mt51_candidate_result.md#root-cause-in-temperature-interpolation-read-only-bit-for-bit-reproduction).
The text "next step: investigate negative P0" below is historical status before this audit.

The minimal comparison is now statically prepared:
`validation/d4_reference/history/libdra_linear_temperature_candidate.patch` only changes NOTX of the private LIBDRA
from 3 to 1; the patch applicability check passed, and the production source files are still unchanged.
The reusable Ganlib candidate, repaired Dragon and original link dependencies were verified; the library is not reprocessed/converted again.
Scope and checks in [single material comparison plan](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/linear_temperature_material_plan.md).
The new recommended budget is one 900 s total (including private compile/link, one material state and post-check; 120 s reserved for post-check),
no retry, no transport/Picard/CE. **Approval for this new experiment has not yet been obtained; nothing compiled or run.**
The original material attempt has ended; the existing Dragon PID 4915 was verified via command/parent-child relation to belong to another task on the dragon side,
and is not treated as a live computation of this task, nor interfered with. The complete delivery goal is still not met.

The subsequent read-only held-out node check is complete: removing one of 550/900/1200 K and rebuilding the known
Fe56 infinite-dilution matrix from the remaining nodes, the thermal-group G282–370 relative L1 errors are, for first order,
3.90134%/2.11268%/2.33948%, and for cubic 0.721994%/0.419399%/0.664746%.
First order has no negative entries in the three cases, cubic still has negative entries. The intervals are wider after holding out, so these errors cannot be passed off as the error
or k contribution at the actual 748.15/893.15 K, and no threshold was added on this basis. This confirms that "non-negative" does not equal
"interpolation accuracy passed": the pending 900 s can only be a private material diagnosis, not directly a production fix acceptance;
an independent actual-temperature reference is still needed before adopting the interpolation change. The evidence is
`validation/artifacts/d4a-fe56-temperature-holdout-20260929/analysis.json`.
No compilation/native computation; original file identities are the same before and after; no new material run was created and no new 900 s authorization was consumed.

## Latest: single-state TONE converged, strict data admission still rejects (2026-09-29 15:48)

The user again explicitly approved one 900 s total. The new directory is
`validation/artifacts/d4a-fe56-ganlib-tone650-run-20260929/`,
started 15:34:05.590651, hard deadline 15:49:05.590651; no retry, no entry into new temperatures, Picard or CE.
The original failure scene is untouched. Dragon import and independent-process reopening actually passed; the numerical bit types of the 646 records
match the candidate ASCII; the two readers agree, and the resulting Ganlib library hash is
`54a86e4a7b9dacfce6c94bf14c1ba506b6a8acaa6663b363c98ba5266e372bbe`.
Only the two Fe56 aliases of the private material input read the candidate; the other nuclides still read the unchanged production library.
The material process completed normally: TONE iteration 4, printed ERROR=4.401e-6, meeting the original EPS=1e-5;
the identities/densities/temperatures/energy groups of all 59 material nuclides match the original D4 saved state, and only the Fe56
aliases 12/35 read the candidate library. Three native processes and the controller took 335.716 s in total, ending at 15:39:41.
The controller post-check strictly rejected on finding negative P0 elements; `FAILED_NO_RETRY` is kept as is.

In the new self-consistent TONE output, at the 4 points mix2/6, G25/26, the maximum absolute matrix column sum minus scalar difference dropped from
0.0102963869891 in the old saved state to 2.265070997e-7 barn, with SIGS00<TOTAL at all four points.
This is a real material solution, no longer an offline prediction on a frozen old background, but there is no new k or CE accuracy result.
The full-range check also found 206 negative P0 elements for AIM1 and 637 for EM10, with positions and values exactly identical to the
old saved state; principal group ranges G287–370 and G286–370 respectively, minimum values
−3.43587132e-8 and −2.48827739e-4 barn. Inheritance does not equal physical acceptability, nor does it prove the root cause.
Macroscopic P0 has 6054 negative elements, minimum −3.20529762e-6; the maximum difference between matrix column sum and scalar is
1.000590002e-5 (mix4/G240), reported as is, with no new tolerance or clipping.

The independent read-only diagnosis completed at 15:47:36, and the 35-item run manifest and diagnosis manifest were verified at 15:48:22, all before
the shared 900 s deadline. Original/staged inputs, the production library and the previous failure scene were unchanged; no recompilation,
no retry of native computation, no Picard/CE started. The original processes 37458/37467/37468/37475/37476 were checked to have exited.
RUN manifest hash: `26770010b089c335a791499e4353b7443c6c3c8b9ac5e5b70a53403e2e330b5f`.
Independent diagnosis in `validation/artifacts/d4a-fe56-ganlib-tone650-review-20260929/diagnosis.json`,
manifest hash: `1ed0cef17ac19bff5879733e92aa7d4a8c89676097c73e45e63b01990381e5f4`.
The diagnosis is classified `NATIVE_MATERIAL_CONVERGED_STRICT_DATA_ACCEPTANCE_BLOCKED`, not a production release.
The next priority is a read-only investigation of where the pre-existing negative P0 comes from in temperature lookup/interpolation/correction; no expanded computation,
original-library node P0 non-negativity is not mistaken for validated post-interpolation P0, and no new coupled chain is started directly.
This new approval has been fully executed; the blocked/awaiting-authorization text below is historical record only.

## Latest material-level attempt: format interface failure, TONE not entered (2026-09-29 15:21)

The user explicitly approved one 900 s total candidate material validation at 650/620/475 C. The sole attempt started at
15:21:35 and stopped 3.866 s later, `FAILED_NO_RETRY`; no retry, no added budget.
The 646 records of the NJOY format round trip were checked consistent by two readers, but its binary header is `$xsm`,
while the repaired Dragon/Ganlib requires `$XSM`, and it was rejected at the LIB entry. This is a format
compatibility check missed in preparation, not a self-shielding non-convergence: only LIB was actually entered, SALT/TONE were not executed, no material output.

The independent review of 35 sealed files and all original/staged input identities passed; the production library was unchanged; no programs
recompiled, no radial/axial solve, snapshot, Picard or CE. The original attempt and status are left untouched:
`validation/artifacts/d4a-fe56-tone650-run-20260929/`, result.sha256 hash
`d629d86d0c2cda13b8a7cce18b81c7a824fe30e8abe4f793f54b694bc9d17290`.
Independent review in `d4a-fe56-tone650-review-20260929/`, manifest hash
`dc13148b91cad41bd449d0b6fa75a15c4b1ed8d422adf8264ec8d7fc5232d7f8`.

The original library's ready-made `${DRAGLIB_ROOT}/shem370_endfb8r1_v5p1/a2b.x2m` has been found:
Dragon's own EQU should import the candidate ASCII, export it and verify record by record, then run the original single-temperature material check;
the binary header must not be edited directly nor the check bypassed, and convert.sh, which would overwrite the production library, must not be run.
The next attempt needs a new directory and a new explicit single 900 s authorization, does not borrow this run's remaining time, and is not executed automatically.
The "900 s still awaiting authorization" text below is the historical preparation record before this approval.
The import fix is now statically prepared in `validation/artifacts/d4a-fe56-ganlib-import-prepared-20260929/`:
the import deck is byte-identical to the original a2b, plus a deck for independent-process reopen/export; after import first check the
Ganlib header, then require a lossless round trip of all 646 records; the NJOY inner loop alone cannot serve as compatibility evidence.
The 5 preparation files are verified; manifest hash
`6513d8d8b1e0b9439a3887aec2fb59af28b05259cd22f3cf8c2ed04c052d8bfd`.
Native launches at this stage: 0; no new library or TONE result generated; the actual cross-program import still awaits new authorization.
The new budget has been absent for three rounds (new budget request after the failure, static fix preparation, this re-check).
The final re-check found the 5 preparation items and the 35-item failure scene unchanged, and the original supervisor/worker exited; this is not waiting on a
live computation. No need to keep adding preparation layers; the goal is now marked blocked, awaiting a new single 900 s authorization.
The complete SPOD delivery goal is neither narrowed nor marked complete; the existing iteration MET does not replace the not-yet-passed accuracy acceptance.

## Current: CLOSED/9 convergence and output acceptance passed, CE accuracy not passed (2026-09-29)

The saved-state post-processing approved by the user after the ninth-round result is complete, with no new transport, no tenth round, no CE rerun,
no compilation or model/gate modification. The complete nine-round source chain and final k/production rate replay are now
`D4A-CORRECTED-ACCEPT OVERALL PASS`; the existing CE static/run/statepoint re-verification passed,
but the k comparison explicitly FAILs per the original criterion: −1095.56180284 pcm, allowed absolute difference 558.65110508 pcm.

All of this is taken from CLOSED/9: leakage 7.72645818% vs CE's 6.23016651%, a difference of +1.49629167 percentage points;
the maximum/RMS relative difference of the 651 pin-zone ν-fission shares is 2.04726203%/0.90509201%, descriptive only,
not a thermal power accuracy acceptance. 1110 leakage items are reproduced bit for bit, and 740 shared faces agree; 1642 negative end-face currents are still kept,
and must not be clipped, nor may the physics problem be considered solved because the global integral is small. The new four output manifests are verified, and the original sealed artifacts are unchanged.
See [final output and CE comparison](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_mesh12_map9_final_comparison_result.md).

**The same-source nuclear data read-only check is complete: the original library's finite-dilution tables and the existing read path exactly reproduce the Fe56 scattering difference.**
The actual D4 library hash matches the run receipt, and all 641 Fe56 records of the original ASCII match; offline replay with CLOSED/9's
temperatures/background cross sections gives 12 rows × 370 scattering elements completely identical in value, and 48 scalar bit types identical.
The difference already appears at some of the original library's finite-dilution nodes; LIBDRB then clips the scalar SIGS to TOTAL while keeping the matrix.
No cross section/physics changes, no transport/TONE/CE rerun, no compilation; 6 short checks passed. See
[same-source scattering data audit](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/d4a_scattering_data_audit.md).
The new audit's 24-item sealed manifest passed item by item; the hash of result.sha256 is
eb3dd8a0a26a1f278d8f1ec4117d2adb7253b72343f618081aefd710857bd0cc;
evidence directory `validation/artifacts/d4a-fe56-library-path-audit-20260929`.

After the user pointed out duplicated work, the Dragon-side 09-07 same-source GENDF audit was found: MF3/MT51 has 10
dilution points, MF6/MT51 has only the infinite-dilution matrix, and DRAGR broadcasts it to each dilution point; the target G25/G26
was already covered. The 7 hashes of GENDF/print/source/audit script/tests/JSON are identical to that report.
**Re-developing the GENDF analysis is cancelled; the existing conclusion is reused directly.** This D4 lookup replay only fills in the link to the saved state,
and the upstream cause is no longer listed as unknown. See the existing-results index newly added to the audit above.
The check of ready-made products is also complete: the D4 original library, the later chain-control P1 library and the 09-10 P3 product, at all
5 temperatures, all have 10 dilution points in MF3/MT51 and only 1 in MF6/MT51; P3 only increases the angular order from 2 terms to 4.
The hashes of the two later GENDFs match their respective preparation/completion receipts, and P3 is still marked production_accepted=false.
So none of these three located 370-group products can be used directly as an MT51-fixed library; no claim is made of exhausting all files on the machine.
No new computation/compilation/processing/replacement. If a fix experiment is done next, it should only, in a private directory, keep the original Fe56/P1 inputs,
restore finite-dilution integration for the MT51 matrix and reuse the existing acceptance; do not repeat the root-cause investigation, and do not treat P3 as the fix.
This single-nuclide processing needs a separately approved hard budget, without automatic library merging, TONE redo or D4; no empirical coefficients.
The user then explicitly approved one 600 s private Fe56 original/candidate comparison; started 09-29 04:47:59,
processing/comparison completed in 232.90 s, independent read-only review completed 299.95 s after launch, no retry or new transport.
The original version exactly reproduces all records of the original library; a one-line MT51 fix restores the five-temperature matrices from 1 dilution point to 10,
with other GENDF content and the total cross section/capture/flux records unchanged. In offline replay on the old D4 background, none of the 12 points
triggers scalar clipping any more, and the maximum matrix minus scalar difference dropped from 1.0303e-2 to 2.3630e-7 barn; this is not a new TONE solution.
When writing the stage receipt at wrap-up, the controller clashed in name with comparison.json; the original FAILED is kept, not overwritten or rerun.
The separately saved independent review confirmed that the four processing runs, data comparison and input identities passed, without claiming the driver is all green.
See [single candidate comparison results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/fe56_mt51_candidate_result.md).
The next step is a separately approved short-budget D4 material-level self-shielding/macroscopic scattering consistency check of the candidate library; this run did not automatically merge libraries,
replace the production library, do TONE or start D4/CE. No k contribution quantified yet; the complete goal is not met.
The subsequent solve-free full-range review covers 18,500 principal-group nodes per version, and the two readers agree on the 646 records;
in the original self-shielding range G25–G281 the candidate's nodes with scattering exceeding total dropped from 50 to 0, complete P0 has no negative elements,
the tail term positions were all verified to lie outside the self-shielding principal-group range, and 8 read-direction/rejection tests passed.
The next recommendation is only the candidate material-level validation at 650/620/475 C, 900 s total, once, no retry;
including format import, LIB/SALT/TONE and data post-check, excluding ASM/FLU/snapshot/Picard/CE.
This new budget is not yet authorized; the old 600 s approval cannot be repurposed as TONE authorization.
Static preparation is complete: `validation/artifacts/d4a-fe56-tone650-prepared-20260929/`.
Relative to the current SpotD4Tone, the candidate process only adds 4 library-selection lines, enclosing the two Fe56 aliases respectively; the other nuclides
continue to read the original library, without rebuilding the whole library. A static check confirmed that the material and LIB/SALT/TONE
blocks of the current TONE and the D4 snapshot agree; the identities of the original library, candidate, private format converter and repaired Dragon are pinned.
The format round trip, one TONE and the post-check must share the new 900 s budget; not executed. The historical 326 s came from an older EM10 recipe at the same temperature
and can only be a budget reference, not a current same-material comparison. No compilation, no new solve.
The condition for the new 900 s authorization has appeared for three consecutive goal rounds: full-range read-only review, static input preparation,
and the re-check before this stop. No new user approval yet; automatic goal continuation does not constitute authorization. The 7-item preparation manifest,
the 5-item full-range audit manifest and all external input identities passed again; this material run directory has not been created yet,
the original Fe56 experiment has terminated, and the FAILED wrap-up record is kept as is. The current Dragon PID 4915 belongs to the
dragon project's existing fourteen_tone_v2_execution task, not this material validation, and was not interfered with.
This route waits here for an explicit single 900 s budget; no more preparation layers, and no solve started on its own.
From round six to nine the reactivity changed by only 0.06318 pcm, while the CE difference is still about 1096 pcm; the difference can no longer be attributed to
the outer iteration not yet meeting its gate. The Fe56 G25/G26 difference has been traced to the original finite-dilution data and read path, but no k contribution is quantified yet.
map10 is not started automatically; mesh/angular order/POD, cold/warm repeatability and IRENA full core are still not validated.

## Completed: round-nine 12-cell independent review VALID_MET (2026-09-29 01:33)

The single approved computation of this round is complete: started 09-28 21:23:56, ended 09-29 01:33:41,
14984.975 s elapsed, managed session 36881 exit 0. The original 32400/600/120 s budget was not increased;
no retry, no automatic tenth round, no compilation or CE rerun; rank2, alpha=1, closure and thresholds unchanged.

CLOSED/9, k64=1.2847437576547476; Rrho/Rleak/Ra are
2.9119411992795108e-8 / 2.9831811496572765e-7 / 3.6417929781414304e-7,
**for the first time all meeting the original 5e-7 AND gate**. Rrho increased 5.146 times over round eight but still passes;
Rleak/Ra dropped 72.22%/59.76%; the three cannot be called monotonically decreasing.

The 48 results are exactly covered, the nine identity pins and all input/parent state/genesis/runtime/control preparation manifests
were checked before and after and passed; checker (--continued)/gate replay is byte-identical. The nine-round source chain and
FINAL-RESIDUALS passed. At the time, the complete output acceptance exited 1 because this round's FINAL-K-POWER sealed artifact was missing;
the independent replay after completing the output is at the top; the original review evidence is not rewritten.
The 14/14/13 linear terminals of the three planes and the actual completion records were verified; the original internal admission is unchanged. The complete radial
EEXT/EUNK/EINR were not printed, and no independent recomputation is falsely claimed. An independent process census confirmed that all tracked
PID/PPID/PGID of this round exited; Dragon 4915 of another process group was not interfered with. spot-d4-a was paused and confirmed by read-back.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map9-20260928`;
result.sha256: 644a99cc7832fbcb9b1efa9b75b56b8cbf9fb430c1b07d245833c79c940ce16c.
REVIEW: `validation/artifacts/d4a-scattering-mesh12-picard-map9-review-20260929`;
9-item review manifest: f5c45c68c215f1ea6d3304de74a4569a0d8885d29b257ddf7f575df9af32d6f3.
The original controller PENDING status and all sealed evidence are kept. See
[round-nine results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map9_result.md).

**The iteration has met its gate; the final physics accuracy has still not passed.** At the time of this round's review the complete round-nine leakage/pin-level output had not yet been extracted;
the next step proposed then has since been approved and completed; see the new record at the top. The historical round-six diagnosis does not stand in for round nine;
the original review started no extra solve, and the later saved-state processing started no transport.

## Completed: round-eight 12-cell independent review NOT_MET (2026-09-28 19:02)

Round eight started at 14:56:15 and completed at 19:02:56, 14801.073 s elapsed; managed session 71078 exited normally with 0.
CLOSED/8, k64=1.2847437095912226; Rrho/Rleak/Ra are
5.6587116104012125e-9 / 1.0739543150392708e-6 / 9.0499711574178797e-7.
Relative to round seven they dropped 99.07% / 63.08% / 83.45%. Rrho meets the gate; the other two are still 2.1479 / 1.8100 times the original 5e-7
AND gate; the conclusion is not yet converged, and passing in the next round cannot be promised.

The 48 results are exactly covered, and all identity/input/parent state/genesis/runtime/control preparation manifests passed before and after.
checker (--continued) and gate independent replays are byte-identical; the eight-round source chain passed, and the final acceptance
correctly rejected NOT_MET. B2J CLOSED/7→PROJECTED/8 and wrong-epoch rejection, B2W CLOSED/8,
the 14/14/13 linear terminals of the three planes and the actual radial/axial completion records were all verified. Axial IEXTF=2,
ITERF=1, EEXT=6.64676941e-9, EUNK=EINR=1.79750334e-6; the original internal gates are unchanged.
The complete 1107-line process census shows no Dragon or tracked PID/PPID/PGID of this round; no signals sent.

WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map8-20260928`;
result manifest hash: 20337979601e98312f7882360cb196908d8752cfbab374aebe4f3562d74399e7.
REVIEW: `validation/artifacts/d4a-scattering-mesh12-picard-map8-review-20260928`;
10-item review manifest hash: c303dd812e71cda511c58542350efac35830b1255e44cc1b02b7f608d70caa53.
The original controller PENDING status and sealed logs are unchanged; the independent conclusion is saved separately. spot-d4-a was paused through the app
and confirmed by read-back; no retry, compilation, runtime replacement, change of physics/rank/alpha/thresholds or CE rerun.

The difference of this round's saved k relative to CE is about −1095.56471 pcm; accuracy still has not passed; the round-six complete leakage diagnosis
is still +1.496 percentage points and cannot be called a round-eight result. Mesh/angular order/POD errors, cold/warm repeatability,
negative angular flux/end-face sign warnings and complete reproducible delivery still need validation; the assembly does not stand in for the IRENA full core.
The next parent state passed a transport-free, output-free pre-check. The user then separately approved round nine; see the top for the actual launch.
See [round-eight results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map8_result.md).

## Completed: round-seven 12-cell, independent review NOT_MET (2026-09-28 07:53)

Round seven started at 03:43:21 and completed at 07:53:17, 14995.955 s elapsed; managed session 58018 exited normally with 0.
CLOSED/7, k64=1.2847437189313020; Rrho/Rleak/Ra are
6.0829218617719505e-7 / 2.9084999335962412e-6 / 5.4671387474198867e-6.
Rrho increased 16.77% over round six, Rleak/Ra dropped 82.25%/72.11%; the three are still 1.217/5.817/10.934 times the original 5e-7
AND gate; convergence or monotonic decrease of all three cannot be claimed.

The 48 results are exactly covered; all identity/parent state/genesis/runtime/control manifests passed before and after; checker
(--continued) and gate independent replays are byte-identical, the seven-round source chain passed, and the final acceptance correctly rejected.
The 14/14/13 linear terminals of the three planes, the original production admission and the actual axial termination passed. The complete 1117-line OS census
shows no Dragon or tracked PID/PPID/PGID; no signals sent. spot-d4-a was paused through the app and confirmed by read-back.
The original controller PENDING status is kept, and the new independent conclusion is saved separately. No retry, compilation, parameter change or CE rerun.

WORK result manifest hash: 7a872842564406ad138d11448d06394be10c3568a0084a96fa8e5ba15dcdc498.
The review directory is `d4a-scattering-mesh12-picard-map7-review-20260928`, 10-item manifest hash:
2906000e554e432cd635d987626945683e4897bdb8f6955a38ebfdc22ddf50e9.
The transport-free parent-state pre-check passed and no next-round output was created; round eight is not yet authorized or started.
Recommend round eight with the same settings, separately approving one 32400/600/120 s, 33120 s total, no retry, no automatic round nine.
See [round-seven results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map7_result.md).
The most recent complete accuracy diagnosis is still round six's approx. −1096 pcm/leakage +1.496 percentage points, not recomputed in this round;
convergence and accuracy are judged separately; the complete delivery goal and IRENA full core are both not met.

The transport-free summary was then wired to round seven: computing the reactivity difference directly from the sealed k and the frozen CE gives −1095.56415 pcm,
a change of +0.06083 pcm from round six; cumulative wall clock over seven rounds 29.073 h (excluding snapshots/genesis/early trials).
Only the optional diagnostic display of the existing report tool was updated: default pin/current columns show not evaluated and JSON is null,
without misusing the previous round's data; declared inputs are still strictly verified, and the complete convergence/identity checks are unchanged. 8 short tests
passed, including default diagnostics, wrong state, fake gate and rejection of missing declared inputs; no new solve or CE rerun.
See [reproducible summary](../d4_reference/d4a_evidence_report.md). Round eight still awaits separate authorization.

Historical authorization-blocked re-check: over three consecutive goal rounds (round-seven independent acceptance, solve-free report update, re-check) there was
no new round-eight authorization. The latest review manifest still passes, the complete 1112-line OS census shows no Dragon or tracked
process of this round, and monitoring is still PAUSED; there is no computation to keep waiting on. The current solve-free wrap-up is complete; further actual
fixed-point/accuracy experiments need a new explicit computation budget, so the goal is marked BLOCKED (awaiting authorization),
not COMPLETE, nor a run failure. Afterwards the user separately gave explicit approval and round eight was launched as recorded at the top;
automatic goal continuation was not treated as authorization, and round seven was not rerun.

## Launch and waiting record: round-seven 12-cell (historical, completed)

The user explicitly replied "approved", authorizing only round seven once with 32400/600/120 s, 33120 s total; no retry,
no automatic round eight. The parent state CLOSED/6 and its independent review and the prepared runtime were all verified; 10 synthetic tests,
default rejection and the real parent-state transport-free pre-check passed. No compilation, change of physics/rank/alpha/thresholds or CE rerun.

CONTROL: `validation/artifacts/d4a-scattering-mesh12-picard-map7-control-20260928`;
WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map7-20260928`.
Managed session 58018; actual launch Beijing time 2026-09-28 03:43:21.716773, overall deadline
12:55:21.716773 the same day (UTC 2026-09-28T04:55:21.716773+00:00).
The runner reserves 120 s for shared post-check, whichever deadline is earlier; exit cleanup may need a few extra seconds.
B2J CLOSED/6→PROJECTED/7 and wrong-epoch rejection passed; the radial program actually ran; no CLOSED/7 yet.

Actual commands/start times/parent-child chain verified: supervisor 58636, caffeinate 58648, runner 58649,
outer watchdog 58650, radial owner 58743, Dragon 58744, inner watchdog 58745; later these must be re-verified,
and signals must not be sent based on old PIDs. All 11 run copies verified. The complete launch record is in CONTROL's
`authorization_and_launch.md`. spot-d4-a was set back to ACTIVE and confirmed by app/config read-back;
silent when normal with no actionable change; after completion, independent review, notify once and pause, no automatic round eight.
The above is the launch-time record; the completed independent review and monitoring pause are at the top.

CONTROL preparation manifest hash: aa25a7680e2030717b40455c3475356e55bf12129e1fe70909a47b4ce530ab50;
controller: f0032033514bc5c8f6be2f3f9ad4c2f1155e8a18ed3ba488f0478361d2bcb9cc;
launcher: a4fcb962f279c508d8fa7e7842bc820f7e764562351e08f10ec09f7a03c14dfb.
Active programs/scripts/decks/contracts/parent state must not be changed, the old default or series must not be called, and CE must not be rerun.
The goal stays complete and in progress; this round does not promise reaching MET or eliminating the existing CE bias.

During the wait the round-six independent review entry was reused to prepare
`validation/artifacts/d4a-scattering-mesh12-picard-map7-review-20260928/verify.sh`;
syntax check passed. Only this round's directory and the CLOSED/6 parent state were changed, and the MAP5 historical manifest added; the original guard that
produces no review log when completed results and independent identity seals are absent is kept. This is a waiting-period preparation record; after completion
review_inputs were determined independently and the replay completed; see the top. No active program, deck or contract was changed.

Also during the wait, a current-epoch reconciliation of the round-six saved radial state was completed, reusing read-only tools, no recompilation,
in 0.202 s: arithmetic recomputation of 1110 rows item by item passed; the cumulative absolute imbalance/frozen source of the three planes is
1.33976e-14, 1.37403e-14, 1.23068e-14, with input hashes identical before and after.
Evidence is `validation/artifacts/d4a-mesh12-map6-radial-balance-20260928`;
see [d4a_radial_balance_result.md](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_radial_balance_result.md).
This only proves saved state/equation consistency; the solver already has group rebalancing, so this cannot stand in for independent physical conservation or
CE accuracy acceptance, and does not change the NOT_MET or remaining-bias judgement.

## Completed: round-six 12-cell, independent review NOT_MET (2026-09-28 03:00)

Historical authorization waiting point: the independent review after round six, saved-state analysis and re-check confirmed three times in a row that there was no
round-seven authorization, and the goal was once marked BLOCKED. Afterwards the user explicitly approved, and round seven was launched as recorded at the top;
automatic continuation was not treated as approval, and round six was not rerun. The historical BLOCKED is neither a run failure nor completion.

This round started 22:57:58 and completed 03:00:54, 14576.428 s elapsed; managed session 44762 exited normally with 0.
CLOSED/6, k64=1.2847427149054287; Rrho/Rleak/Ra are
5.2095297209397984e-7 / 1.6384385260142335e-5 / 1.9600523290276571e-5,
down 95.64%/70.20%/67.60% from round five, but still 1.042/32.77/39.20 times the original 5e-7 AND gate.
No retry, round seven not started; rank2, alpha=1, physics closure and thresholds unchanged; CE not rerun.

The 48 results are exactly covered; the parent state/genesis/actual and prepared runtime/control manifests passed before and after; checker
(--continued) and gate independent replays are byte-identical, the six-round source chain passed, and the final acceptance correctly rejected.
The 14/14/13 linear terminals of the three radial planes, the original production admission and the actual axial termination passed.
No tracked PID/PGID remains, and the complete 1067-line OS census shows no Dragon; monitoring was paused through the app and read back.
The original controller PENDING status is kept, the new independent conclusion saved separately, with no overwriting of original evidence.

WORK result manifest hash: 77c3f6b33cc3d5ccfd72afcef9dc5eca4f3d58dbbe5a16d2ac7a71f2bae40d5b.
The review directory is `d4a-scattering-mesh12-picard-map6-review-20260928`, 10-item manifest hash:
c96d7a39a946b8da9c377752c9af04e767b7c0f3c67f352832a116dcff34d488.
The transport-free parent-state pre-check passed and no next-round output was created. Recommend round seven with the same settings, still requiring separate approval
of one 32400/600/120 s, 33120 s total; no retry, no automatic round eight. Automatic goal continuation is not authorization.
The round-six saved-state short analysis is complete, with no compilation/transport/CE rerun: k reactivity difference −1095.62498 pcm,
descriptive relative difference of nu-fission shares max 2.04715%, RMS 0.90509%; source-normalized leakage is higher than CE by
1.49629309 percentage points, up 0.00008251 percentage points from round five; the accuracy bias is almost unchanged.
The nine exact rounding bounds and the 651 differences passed independent checks, 1110 leakage bit-for-bit/740 coplanar consistent; the 1642
negative end-face entries are still fully kept, and the sign warning cannot be lifted on the basis of a small integral. All original seals are unchanged.
Evidence in `d4a-mesh12-map6-pin-diagnostic-20260928` (23 items, hash
4df9f6985b4d1f53476d6b0a9afbe3c2ce85a02e4bedc53ef0c7e40220a8988d) and
`d4a-mesh12-map6-current-diagnostic-20260928` (19 items, hash
a523fb38fcf6b4795ca16f37d6894ae0402ceb4156b1d0f44b42d6628fc465a8).
Continuing Picard serves to test the fixed point and does not guarantee eliminating the CE bias; round seven was later separately approved and launched; see the top.
See [round-six results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map6_result.md). Final accuracy, discretization error,
sign warnings and repeatability are still open; this is not a pass of the complete goal or the IRENA full-core acceptance.

## Launch and waiting record: round-six 12-cell (historical, completed)

The user explicitly replied "approved", authorizing only round six once with 32400/600/120 s, 33120 s total; no retry,
no automatic round seven. The parent state CLOSED/5 and its independent review and the prepared runtime were all verified; 10 synthetic tests,
default rejection and the real parent-state transport-free pre-check passed. No compilation, change of physics/rank/alpha/thresholds or CE rerun.

CONTROL: `validation/artifacts/d4a-scattering-mesh12-picard-map6-control-20260927`;
WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map6-20260927`.
Managed session 44762; launched Beijing time 2026-09-27 22:57:58.119734, overall deadline
2026-09-28 08:09:58.119734 (UTC 2026-09-28T00:09:58.119734+00:00).
The runner reserves 120 s for post-check, whichever deadline is earlier; exit cleanup may need a few extra seconds.
B2J CLOSED/5→PROJECTED/6 and wrong-epoch rejection passed; radial actually ran; no CLOSED/6 yet.

Real commands/start times/parent-child relations verified: supervisor 49894, caffeinate 49906, runner 49907,
outer watchdog 49908, radial owner 50026, Dragon 50027, inner watchdog 50028. Later these must be re-verified,
and signals must not be sent based on old PIDs. The 11 actual runtime verifications passed. The complete launch record is in CONTROL's
`authorization_and_launch.md`. spot-d4-a was set back to ACTIVE and confirmed by config read-back; after completion, read-only independent
review, notify once and pause, no automatic round seven. The original five rounds' results and CE evidence are unchanged.

2026-09-28 00:55 observation: the same managed session is still running, radial has entered plane 2; axial/closure/gate
have not appeared yet. The actual process chain continues to be verified, without guessing from old PIDs; active inputs were not rerun or modified.
At 01:44:56 the log had entered radial plane 3, and the same session 44762 was still running; no complete CLOSED/6 acceptance result yet.

Short check during the wait (2026-09-28 01:07): in the round-five original log the radial CPU was 14704 s,
of which SPOR64T was 14624 s and the three ASM calls 80 s in total; axial CPU only 8 s. So caching ASM is not the main
speed-up direction. The current source already has a REAL64 initial-guess chain: B2H keeps the seed boundary and projects region fluxes, B2B CONT
reads SPOT-R64, A9 initializes from initial_flux64, and A8 passes phiin into the linear solve, rather than zeroing everything.
This is a source inspection, not an object-by-object provenance proof for the running binary. The old clean directory src no longer has these files, but
commit `cf469c8563494ce929ebae1f9f2459e66fce298f` still exists; the five radial files above and the four fix
files SPOASM/FLU/FLU2DR/FLU2DR64 are all identical to the commit, and the SHA-256 of the four fix files also matches the
original probe's input_identity.json. The historical clean_build/clean_hosts/clean_fast logs are still in
`d4a-scattering-clean-build-20260923`, whose last item retains SPOT ACTIVE FAST PASS; this is not a rebuild in this round
or physics acceptance. The actual MAP6 Dragon hash is still the approved 873ad142…31fef, so there is no need to restore the temporary copy.
This round adds no warm-start branch and does not modify the 1e-13 inner linear threshold or the active runtime. A separate OS query at 01:07 confirmed
that the original command, start time and parent-child chain are still consistent, Dragon is computing, and managed session 44762 continues running.

The round-six independent review entry was reused from round five and passed the syntax check:
`validation/artifacts/d4a-scattering-mesh12-picard-map6-review-20260928/verify.sh`.
Only this round's directory and the CLOSED/5 parent state were updated, and the MAP4 manifest added; no review log is produced while input seals are not ready.
The above is a run-time preparation record; after completion review_inputs were determined independently and verification completed; see the results at the top.

## Completed: round-five 12-cell, independent review NOT_MET (2026-09-27 21:01)

After the user explicitly "approved", only one 32400/600/120 s run was executed, 33120 s total; started 16:55:29,
ended 21:01:11, 14742.366 s elapsed; managed session 58700 exited normally with 0. No retry or round six.
CLOSED/5, k64=1.2847435747721441; Rrho/Rleak/Ra are
1.1942584482560470e-5 / 5.4984434072897466e-5 / 6.0489165178531649e-5,
down 79.03%/85.24%/67.29% from round four, but all above the original 5e-7 AND gate.

The 48 results are covered, and all parent state/input/runtime/genesis/control preparation manifests passed; the independent checker
(--continued) and gate replays are byte-identical, the five-round source chain is complete, and the final acceptance correctly rejected NOT_MET.
The 14/14/13 linear terminals of the three radial planes and the original production admission passed; the actual axial termination passed the original inner gate.
The complete 1064-line OS census shows no Dragon or tracked PID/PGID; spot-d4-a was paused and confirmed by config read-back.
No compilation, parameter change, CE rerun or overwriting of original evidence. The complete goal is still not met and does not pass for final accuracy or full core.

WORK is `validation/artifacts/d4a-scattering-mesh12-picard-map5-20260927`,
result.sha256 hash 75c1167c5c618099f81664be90209680d89274370491cd52a16d8d7c7398f622.
Independent review in `d4a-scattering-mesh12-picard-map5-review-20260927`, 10-item review manifest hash
f7265ba9d074333c16d02fd797bfec8a0a5c86352af017afa9754abc4cbb9fc9.
CONTROL is `d4a-scattering-mesh12-picard-map5-control-20260927`, keeping the actual launch/budget records.
Round six with the same settings was later separately approved and launched; see the record at the top. See
[round-five results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map5_result.md).

The round-five saved-state short analysis then completed, with no compilation/transport/CE rerun: k reactivity difference −1095.57288 pcm,
descriptive relative difference of the nu-fission distribution max 2.04798%, RMS 0.90527%; source-normalized leakage is higher than CE by
1.49621058 percentage points, only 0.00037604 percentage points less than round four. The nine exact rounding bounds and the 651 differences
passed independent checks, 1110 leakage bit-for-bit and 740 coplanar consistent, but the 1642 negative end-face entries are still kept.
All original seals are unchanged. Evidence in `d4a-mesh12-map5-pin-diagnostic-20260927` and
`d4a-mesh12-map5-current-diagnostic-20260927`. A decrease in iteration residuals does not equal elimination of the accuracy bias;
the round-six authorization and launch are at the top; round seven still cannot start automatically.

## Completed: round-four 12-cell, independent review NOT_MET (2026-09-27 05:13)

Managed session 4949 exited normally with 0, elapsed 14690.031 s (4 h 4 min 50 s); no retry or round five.
CLOSED/4, k64=1.2847632870991244; Rrho/Rleak/Ra are
5.6938314862309269e-5 / 3.7252652337907465e-4 / 1.8493829914436143e-4,
down 71.70%/79.80%/67.67% from round three, but none reach the original 5e-7 AND gate.
The 14/14/13 linear terminals of the three planes are complete; the original returned-state admission and the actual axial termination passed.
The 48 results are exactly covered and all related input/parent state/runtime/genesis/preparation manifests passed; independent
checker/gate replays are byte-identical, the four-round source chain replay passed, and the final acceptance correctly rejected NOT_MET.
No tracked PID/PGID remains, and the complete 1051-line OS census shows no Dragon; spot-d4-a was paused and confirmed by config read-back.

WORK is `validation/artifacts/d4a-scattering-mesh12-picard-map4-20260927`,
the hash of result.sha256 is 33e2e5a077f92c38be5185ec9171a9fecd0f0ace0cda56375a3d4cac034b47ef.
Independent evidence in `validation/artifacts/d4a-scattering-mesh12-picard-map4-review-20260927`.
The transport-free continuation pre-check passed; round five was later separately approved and completed; see the record at the top.
No compilation, parameter changes, gate relaxation or CE rerun. The complete goal is still not met; a
residual decrease or a valid CLOSED/4 cannot be taken as a fixed point, final accuracy or IRENA full-core pass.
See [round-four results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map4_result.md).

The round-four saved-state short analysis is complete: pin-zone nu-fission relative difference max 2.04565%, RMS 0.90485%,
k reactivity difference −1094.37862 pcm; source-normalized leakage is higher than CE by 1.49658662 percentage points, a slight
increase of 0.00141628 percentage points over round three. The 1110 leakage bit-for-bit and 740 coplanar checks passed, but the 1642 negative end-face entries
are still kept. The nine exact rounding bounds/651 differences passed independent checks, and the original seals are unchanged. No compilation, transport,
CE rerun, parameter adjustment or new accuracy gate. A decrease in iteration defects does not equal elimination of the physics bias.
Evidence in `d4a-mesh12-map4-pin-diagnostic-20260927` and
`d4a-mesh12-map4-current-diagnostic-20260927`; see the same results document.

## Launch record: round-four 12-cell (completed, see above)

The user explicitly replied "approved", authorizing only round four once with 32400/600/120 s, 33120 s total; no retry,
no automatic round five. Round three's CLOSED/3 is the independently reviewed parent state; 10 synthetic tests, default rejection,
the real parent-state transport-free pre-check and preparation/parent state/runtime identity verification passed; only directory, parent state and epoch number were updated.
No compilation, no empirical coefficients; rank2, alpha=1, the three physics zones/12 cells, closure and thresholds are unchanged.

CONTROL: `validation/artifacts/d4a-scattering-mesh12-picard-map4-control-20260927`;
WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map4-20260927`.
Managed session 4949; actual launch Beijing time 2026-09-27 01:08:47.255683, overall deadline
10:20:47.255683 the same day (UTC 2026-09-27T02:20:47.255683+00:00); the runner reserves
120 s for shared post-check; exit cleanup may need a few extra seconds. B2J passed CLOSED/3→PROJECTED/4 and the wrong-epoch
negative case; radial actually ran; no CLOSED/4 or new convergence result yet.

Verified by real command/start time/parent-child relation: supervisor 20095, caffeinate 20107,
runner 20108, outer watchdog 20109, radial owner 20197, Dragon 20198, inner watchdog 20199.
These must be re-verified later; do not signal based on old PIDs. Preparation manifest hash
1019fbc10fb88654ac0f582969c29c4d77092ed8eefd9784129172aa8eb090ee; controller
cc9ce4d0d876cbe0081270179133e37c4ef094916a54a81d3fbc862a0b584bfc.
spot-d4-a was set back to ACTIVE through the app, continuing the 15-minute silent monitoring; the complete launch record is in CONTROL's
`authorization_and_launch.md`. After completion: independent review, notify once, pause monitoring; any round five
needs a separate explicit budget. Active scripts/programs/decks/contracts/parent state must not be modified; CE is not rerun.

During the wait the final acceptance data were checked read-only: the existing CE tallies.xml and statepoint both have only one
nu-fission tally over the 651 fuel cells (200 realizations), with no flux or heating statistics.
The original result/input seals are unchanged; the acceptance matrix now explicitly states "direct flux/thermal power reference missing", and the existing
fission production rate distribution difference cannot be renamed an accuracy PASS for those quantities. No new solve or empirical conversion was added.

Also completed a rank-2 subspace diagnosis of the repaired CLOSED/3 online radial flux: the global component outside the W-H space is
0.0263292%, the 1110 rows/global summary were independently reproduced, and the original parent-state manifest is unchanged. Reused existing read-only tools,
no compilation/solve; this is not a k error bound or a proof of rank sufficiency. The old maps 6–8 result of 0.0312% has been explicitly
marked as pre-fix history and must not be mixed in. New evidence in `d4a-mesh12-map3-offspace-diagnostic-20260927`.

## Completed: round-three 12-cell, independent review NOT_MET (2026-09-27 00:11)

Managed session 48488 exited normally with 0, elapsed 14953.590 s; no retry, no round four.
CLOSED/3, k64=1.2846693106401121. Rrho/Rleak/Ra are
2.0122073485906444e-4 / 1.8442580747878021e-3 / 5.7209007513588637e-4,
down 68.55%/87.67%/67.64% from round two, but none of the three reach the original 5e-7 AND gate.
The 48 results and input/parent state/runtime/bootstrap/preparation manifests passed; checker/gate independent replays are
byte-identical; the three-round whole-chain source and replay passed, and the final acceptance correctly rejected as NOT_MET.
No tracked process PID/PGID remains, and the complete census shows no Dragon; this run's monitoring is paused.

WORK result manifest hash: 4b2a6d45e3d65998a739252ef694b98c88e8e20b7e1d7bdedc007f2ee8c0917d.
New review directory: `validation/artifacts/d4a-scattering-mesh12-picard-map3-review-20260927`.
The transport-free continuation pre-check passed; round four was then separately approved and launched; see the record at the top; still no automatic round five.
No change to physics, rank, alpha, thresholds or runtime; CE not rerun.
Consecutive residual decreases are not a convergence guarantee; final accuracy, discretization error, sign warnings and repeatability are still open.
See [round-three results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map3_result.md).

The round-three saved-state short analysis is complete, with no compilation/transport/CE rerun: 651 pin-zone ν-fission
descriptive relative difference max 2.05402%, RMS 0.906526%; source-normalized net leakage higher than CE by 1.495170 percentage points,
k reactivity difference −1100.07246 pcm. The distribution difference did not improve monotonically, and the accuracy bias did not drop in step with the iteration defect;
one cannot promise that continuing Picard will eliminate the bias. The 1110 leakage bit-for-bit/740 coplanar checks passed, and the 1641 negative end-face entries
are still kept. The NOT_MET diagnosis does not replace final accuracy acceptance; for the round-four authorization and launch see the record at the top.

## Launch record: round-three 12-cell (completed, see above)

The user replied "OK" and again "continue", accepting round three once with 32400/600/120 s, 33120 s total.
Only the original single-round driver is reused, changing the parent state/directory/epoch number; 10 synthetic tests, default rejection, the real parent-state
transport-free pre-check and all preparation/parent state/runtime identity checks passed. rank2, alpha=1, the three physics zones,
12 cells, closure and the original thresholds are unchanged; no retry, no automatic round four, no CE rerun.

CONTROL: `validation/artifacts/d4a-scattering-mesh12-picard-map3-control-20260926`;
WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map3-20260926`.
Actual launch Beijing time 2026-09-26 20:01:50.261519, overall deadline 2026-09-27
05:13:50.261519 (UTC 2026-09-26T21:13:50.261519+00:00); 120 s reserved for post-check,
the runner's conservative limit is earlier, and exit cleanup may need a few extra seconds. Managed session 48488; B2J completed
CLOSED/2→PROJECTED/3 and the wrong-epoch rejection; the radial program actually ran.

A separately permitted ps command restored the verification capability: by command/start time/parent-child relation confirmed supervisor 9747,
caffeinate 9760, runner 9761, outer watchdog 9762, radial owner 9986, Dragon 9987,
inner watchdog 9988. Later these must still be re-verified; do not blindly trust old PIDs. Compound pipe commands may still be rejected by the sandbox;
use the permitted standalone ps command, filter within the returned content, and confirm the full list is not truncated.
The permission restriction of the old round two is a historical fact; the sealed records were not rewritten.

CONTROL preparation manifest hash 76fb41a5e802faa6c9944555cd28f5fa26f068e77faaf3216e484aa54df25218,
controller 856484f2dc0d266b60a0db43b382061c875b30cd2ee218c4d69b72c7c2df1122.
The parent state is the CLOSED/2 of the next section; runtime is still af7069315a59ae6de9c0bd3edd6f497bf4dcaef1140917b4239c32bcff8da12b.
All 11 run copies verified. spot-d4-a was set back to ACTIVE through the app, keeping the 15-minute silent monitoring;
after completion, independent review and one notification, then pause. Any round four still needs a separately approved budget; automatic goal continuation does not count as approval.
Active scripts/programs/decks/contracts/parent state are not changed; MET also cannot replace complete physics accuracy or IRENA full-core validation.

## Completed: round-two 12-cell, independent review NOT_MET (2026-09-26 06:32)

Read-only supplement during the round-three wait: round two's 651 pin-zone ν-fission descriptive relative difference max 2.02936%,
RMS 0.901710%, slightly smaller than round one; source-normalized net leakage still higher than CE by 1.499289 percentage points, and the 1642
negative end-face entries fully kept. The nine rounding bounds/651 differences, 1110 leakage bit-for-bit and 740 coplanar checks passed,
but none of these is final accuracy or a lifting of the sign warning. Existing readers reused, no compilation/transport/CE rerun; the active
preparation/runtime/parent state are unchanged. Evidence in `d4a-mesh12-map2-pin-diagnostic-20260926/README.md`
and `d4a-mesh12-map2-current-diagnostic-20260926/summary.json`.

Managed session 43864 exited normally with 0; elapsed 14722.078 s (4 h 5 min 22 s), no retry, no round three.
B2W produced CLOSED/2, k64=1.2850014862263228. Rrho/Rleak/Ra are
6.3976308164026552e-4 / 1.4951802968240908e-2 / 1.7680784094064076e-3,
down 68.69%/86.85%/75.43% respectively from round one, but none of the three reach the original 5e-7 AND gate.
This is evidence of a single adjacent residual decrease, not a convergence guarantee or a final physics accuracy pass.

The 48 results, all inputs/outputs, parent state/genesis/runtime/preparation manifests verified before and after; the independent
checker (--continued) and gate replays are byte-identical to the original logs. The two-round whole-chain source/replay
passed, and the final acceptance correctly rejected as NOT_MET. All three planes completed, and the axial termination passed the three original inner gates.
The original controller status/logs were not overwritten; new evidence is in
`validation/artifacts/d4a-scattering-mesh12-picard-map2-review-20260926`.
WORK result manifest hash f9df698dcedba06db69501e490e550053392d05f0a1b4bb6fee1f13142e5f5a4.

Monitoring stays PAUSED. The process permission restriction of the next section still exists: the managed session exit 0 and the complete end
log were observed, but it cannot be claimed that the final OS process tree was independently re-verified. The transport-free continuation pre-check passed; the next step
recommended is round three with the same settings, single 32400/600/120 s, no retry/no automatic round four, **still requiring separate authorization**.
No CE rerun, no change to rank2/alpha=1/closure/gates. See
[round-two results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map2_result.md).

## Monitoring permission restriction (2026-09-26 03:34 Beijing time)

In this read-only check, `run_status.json` was still `RUNNING_ONE_MESH12_PICARD_MAP`;
the radial log continued to advance, and short polling of managed session 43864 still returned running. Axial/closure/gate logs
had not appeared yet. But the current sandbox rejected the `ps` process identity check, with the original error
`zsh:1: operation not permitted: ps`, so this time the command, start time
and parent-child relations could not be independently re-verified; this is not evidence of a computation failure or process death, and no old PID was judged safe to signal.

Per this round's agreement to "notify and pause on insufficient permission", the `spot-d4-a` automatic monitor was changed through the app interface
to PAUSED, with the original prompt, period and target task unchanged. No signals, no stop/restart of the computation,
no modification of active inputs, programs, control state or budget. The existing controller is still responsible for the original single-round limit and exit;
monitoring resumes only after complete process identity check permission is restored. Any round three is still not authorized.

## Launch record: round-two 12-cell Picard (2026-09-26 02:27, now completed)

The user explicitly replied "approved", accepting a single 32400/600/120 s budget, 33120 s total; no retry,
no automatic round three. The existing single-round driver is reused, updating only the parent state, directory and epoch number; the solver is unchanged.
10 methods/48 synthetic scenarios, default rejection and the real parent-state transport-free pre-check passed. The parent state is the independently
reviewed CLOSED/1 of the next section; B2J completed CLOSED/1→PROJECTED/2 and the wrong-epoch rejection, and radial plane 1
is executing. rank2, alpha=1, the three physics zones, 12 numerical cells and the original gates are still kept.

Sole CONTROL: `validation/artifacts/d4a-scattering-mesh12-picard-map2-control-20260926`;
sole WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map2-20260926`.
Managed session 43864; actual launch Beijing time 2026-09-26 02:27:05.873440, overall deadline
2026-09-26 11:39:05.873440 (exit cleanup may need a few extra seconds). The runner conservatively reserves 120 s for post-check.
Verified by command, start time and parent-child relation: supervisor 83964, caffeinate 83975, runner 83976,
outer watchdog 83977, radial owner 84060, Dragon 84061, inner watchdog 84062. Later, liveness cannot
be judged from old PIDs alone. spot-d4-a was set back to 15-minute silent monitoring, notifying once on completion/failure and then pausing.

Control preparation manifest hash 42c74c0cc2181f6cedd9bc783b8e9443c89f8016037452acb2464926a08b1489;
controller 134f85beac0a4e608cef3718afffc9091a96acfc09a744b73696bd4181e73735.
runtime and Dragon reuse the sealed versions below; the 11 actual run copies are verified. During the run the
programs, active decks, contracts and parent state are not changed and nothing is recompiled; CE is not rerun. After completion, in a new review directory replay
checker (--continued) and gate and verify the manifests, reporting the three residuals and their change relative to round one.
VALID_NOT_MET is a valid non-converged result; even MET does not mean final accuracy or IRENA full-core validation.

Read-only check supplement during the wait: the bottom-face angular flux saved in round one has 6012 negative outgoing entries (44 groups);
currents recomputed from the angular flux coincide exactly with the positions of the existing 1285 negative bottom-face currents, and the original saved values are bit-for-bit identical to the independent
GANLIB reader. The maximum absolute value of the 264 non-zero incoming entries is 3.4965e-30; no clipping or
new gate. A simple sign flip in post-processing is ruled out, but the diamond/POD/angular source error sources have not been separated.
Only a 0.814 s record export and a 0.083 s analysis, with no transport, compilation or active modification. Evidence:
`validation/artifacts/d4a-mesh12-map1-bottom-angle-audit-20260926/README.md`.

## Completed: round-one 12-cell Picard, independent review NOT_MET (2026-09-26 01:54)

This round exited normally, elapsed 15980.988 s (4 h 26 min 21 s), no retry, no round two.
Obtained CLOSED/1, k64=1.2839459587336686; Rrho/Rleak/Ra are
2.0433254444215398e-3 / 1.1369114295350319e-1 / 7.1951290255665157e-3,
none reaching the original 5e-7 three-term AND. The complete input/result/runtime/parent state manifests and independent checker/gate
re-verification passed, replay logs byte-identical, original evidence not overwritten; this round's monitoring is paused.
WORK result manifest hash 1834b479020c9ad4f8f9f2e590b7f697ad258e3002f78d5e70fc65d3fa9530fb.

Same-state read-only diagnosis: 651 pin-zone ν-fission descriptive relative difference max 2.11097%, RMS 0.91734%;
source-normalized net leakage 0.07712703597, higher than CE by 1.482537 percentage points. The 1642 negative end-face entries are kept;
a tiny negative integral or conservation checks cannot be taken as an accuracy certificate. This is still not a fixed point; the k/shape/leakage
differences are not attributed purely to POD or purely to discretization error. No compilation, no CE rerun, no change of empirical coefficients or gates.

The next step is round-two Picard with the same settings, to judge whether the defect decreases; recommended 32400/600/120 s single-round limit,
no retry, no automatic round three. This recommendation was then approved and launched; see the top; the continuation transport-free pre-check passed.
See [detailed result](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_picard_map1_result.md).

## Launch record: round-one 12-cell Picard (completed, see above)

The user then explicitly replied "approved", accepting only this one round's 32400/600/120 s budget, 33120 s total,
no retry, no round two. Managed session 36522 started; the control state records the start as Beijing time
2026-09-25 21:27:52.798537 and the overall deadline as 2026-09-26 06:39:52.798537.
The runner also conservatively reserves 120 s for post-check, so it may end earlier; process-group cleanup may take a few extra seconds.
Control directory: `validation/artifacts/d4a-scattering-mesh12-picard-map1-control-20260925`;
sole WORK: `validation/artifacts/d4a-scattering-mesh12-picard-map1-20260925`.
Currently B2J completed CLOSED/0→PROJECTED/1 and the wrong-epoch negative case; radial actually ran.

Verified by real command, start time and parent-child relation: supervisor 51103, caffeinate 51122,
runner 51123, outer watchdog 51124, radial owner 51215, Dragon 51216, inner watchdog 51217.
These PIDs may be stale; later checks cannot look only at PIDs; initial Dragon CPU about 99%. Monitor spot-d4-a
was set back to 15-minute silent follow-up pointing at this run; it notifies only on meaningful change/completion/failure.

Control preparation manifest hash 1282481d5cf404f26b276b9d633442baa1535b008726388727ea33ff763b325c;
controller 8d748020d7e23c03d271ef657e75a5c6d5134c0427dda54729b147c2728068e6;
runner 24f72d4e1d7ce45430f4efabbb168f372f695c7fa7db0133c70b4701b4c4b16b.
Parent state and runtime package identities are in the next section; before launch the 10 control preparation, 29 parent state and 11 runtime items were all verified.
Active programs/decks/contracts/parent state must not be modified or recompiled. After completion, independently re-verify the manifests and replay checker/gate
into a new review directory; MET/NOT_MET are both first PENDING_INDEPENDENT_REVIEW, which does not equal a final
physics accuracy pass. The original 5e-7 three-term AND is unchanged; CE is not rerun and no next round is started.

### Parallel work completed during the wait (2026-09-25)
The independent region fission-rate reader no longer hard-codes 3 numerical cells: it keeps 3 physics zones, integrates the actual
`V*FLUX*nuSigmaF` and then aggregates by MAT1D, still outputting 75 rows and reusing the original 651 pin-zone
expansion/CE comparison. The 17 fixtures for 3/6/12 cells and 3 overwrite rejections passed; the real old 3-cell CSV
is byte-identical, and the geometry, volume and within-rounding-bound conservation checks of the 651 rows of the new 12-cell CLOSED/0 passed.
No change to physics, thresholds or normalization, and the default reader was not replaced by installation; only one
independent read-only post-processing tool was compiled in a temporary directory, and the active solver, program package and input hashes are unchanged before and after.
Evidence and environment interruption record: `validation/artifacts/d4a-mesh12-region-export-check-20260925/README.md`.
The input here is still the initial state, diagnostic only; the fine-mesh axial-current reader was then completed per the next paragraph,
so it cannot be claimed that the complete final spatial distribution/leakage acceptance has been done.

Then the independent fine-mesh current reader was completed: 15 synthetic scenarios and 6 overwrite rejections passed,
3-cell including legitimate MAT1D permutation compatibility, real old CSV byte-identical; for the 12-cell initial state 1110/1110
leakages were rebuilt bit for bit, and 740 coplanar values are identical. The 22 results/11 inputs and the parent state, old map, preparation and
active runtime manifests were double-checked; no solve added, no recompilation, no replacement of active programs.
Evidence: `validation/artifacts/d4a-mesh12-current-check-20260925/README.md`.
**New physics warning**: the 12-cell initial state has 1639 region-groups with negative end-face outflow (the old repaired map1 had 0),
of which the area integrals of bottom-face g199 and g241 are still negative, about -2.4122e-9 and -4.1143e-11 respectively
(unnormalized current quantities). The full-domain net outflow over all groups is still non-negative; internal negative divergence must not be confused with
global non-conservation; but neither can a small algebraic closure error or positive scalar flux remove this vacuum-boundary
sign warning. The magnitude was then quantified read-only (see below); the cause is still undetermined; no clipping, no modification of the active solve.

The negative-outflow magnitude evidence is complete: the absolute sums of the bottom/top negative integrals are 6.0001940420324745e-9 and
3.5525875604667285e-11 respectively, together 7.85414618017371e-8 of the full-domain net outflow.
The same AX saved k/F gives a source-normalized net leakage of 0.07684756278232666, while the old CE is
0.062301665075948254, a difference of 1.4545897706378401 percentage points. The direct integral contribution of the negative values above
is not the bulk of this difference, but its being "small" is not a new acceptance tolerance; the sign warning is kept.
The 15 original fixtures plus 2 trace fixtures passed; the two real CSV sets are unchanged, the 30 results and
15 inputs were independently re-verified, the production reader was not changed again, and no transport was added. Evidence:
`validation/artifacts/d4a-mesh12-end-current-magnitude-20260925/README.md`.
For now the priority is to wait for this round's complete coupled candidate and then re-check the same-state distribution/leakage/boundary sign, rather than building another correction model around
the initial state. The recorded raw currents and source-normalized leakage must not be mixed; CE SEM is not a SPOT error.

The parallel cold/warm audit corrected one accuracy statement: the flux iteration and termination norms are REAL64, but
in `FLU2DR64 -> FLUKEF` the k update of each TYPE-K outer iteration still passes through a REAL32 flux boundary.
In addition, `IT>=2` is not two consecutive AND passes. From round 6 of the cold state the k gate was already passed; what is awaited afterwards is the
flux shape; the existing 0.481441 pcm cold/warm difference cannot be attributed to single precision on this basis, nor is it a measured
error lower bound. See [d4a_cold_warm_saved_evidence.md](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_cold_warm_saved_evidence.md).
No runtime change, no new solve; the minimal fixed-operator restart experiment still needs a separately approved budget after the current run ends.

## Preparation record: 12-cell wiring completed (budget later approved, see above)

The new CLOSED/0 and the independent fine-mesh checker are assembled into a new runtime package:
`validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925`,
runtime.sha256 file hash
`af7069315a59ae6de9c0bd3edd6f497bf4dcaef1140917b4239c32bcff8da12b`.
Of the 11 run files only check_one_map_xsm differs from the original repaired version; Dragon/decks/contracts/physics and
numerical gates are unchanged. The old 3-cell epoch and the original NOT_MET result are kept.

The single-round entry, final observation, acceptance and packaging register old/new paired identities; the single-round entry additionally verifies before execution
TRACK and the genesis/continuation runtime. Pre-checks of the real new CLOSED/0, old CLOSED/0 and old CLOSED/2
all passed; cross-mesh is rejected with no output. The real new initial state passed the source audit, but having no map/MET,
the final acceptance still correctly rejects. Four short synthetic test suites, 74 methods, passed; independent review found no P1/P2.
Evidence: `validation/artifacts/d4a-mesh12-runtime-preflight-20260925`.
For operation see the updated [D4A quickstart](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/D4A_CORRECTED_QUICKSTART.md).

**When preparation completed the 12-cell Picard had not been started; it has since been approved and launched (see above).** The next step is a single complete radial→axial→original three-defect gate,
which needs a separate explicit budget; the 12-cell axial cold solve already took 351.97 s, so the old 180 s limit cannot be inherited.
Recommended single-round radial 32400 s, axial 600 s, post-processing/supervision margin 120 s (33120 s total),
no retry, no automatic next round. This recommendation is not currently an authorization. Fine-mesh coupled convergence, discretization/reduced-order error,
cold/warm repeatability and final CE accuracy acceptance remain open; it cannot be called a complete validated version.

This single-run driver is prepared in `validation/artifacts/d4a-scattering-mesh12-picard-map1-control-20260925`;
both default execution entries reject, with no status file and no real run directory. It reuses the existing runner
and process protection, adding no new solve method; a unified overall deadline with a shared 120 s post-check reserve.
Two pure fake nested-process tests passed (main agent 2.308 s), confirming cleanup of the inner level and watchdog after an outer timeout/supervisor SIGKILL;
10 methods/48 synthetic scenarios passed, covering entry rejection, identity tampering,
abnormal receipts and the shared deadline; success is still only pending independent review. After approval, first check the preparation manifest, then launch once in a managed session and restore
the existing monitoring; monitoring is currently still paused, and an automatic goal continuation message cannot be taken as approval of a new budget.

## Completed: 12-cell trusted initial state (2026-09-25 19:11)

This three-plane radial refresh is complete and independently reviewed: radial 7807.364 s, post-processing 3.117 s,
7810.758 s total; managed session 87959 exited normally, and supervisor/Dragon/watchdog have all gone.
The 29-item result and 15-item original input manifests all passed before and after; B2I CLOSED/0 and the B2J projectable/wrong-epoch negative cases
passed. An independent directory replayed the two hosts; the logs and three XSM outputs are byte-identical to the originals, with no new transport.
Result manifest SHA: 805c06e1ec873809a890be3a90afe1b8c16ec57272c3eaa5c315aa8feb64b32f.
Monitoring is paused, no retry, no next round. STATUS=8 supports passing via the existing strict acceptance path, but the BOOT
log did not print the three complete terminal numbers EEXT/EUNK/EINR, so independent recomputation cannot be falsely claimed. The new CLOSED/0 is not
coupled MET or final accuracy acceptance; identity registration and the transport-free pre-check have since been completed (see above);
any new Picard computation needs a separate budget. See [detailed result](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_mesh12_bootstrap_result.md).

## Launch record: 12-cell three-plane radial bootstrap (2026-09-25 17:00, ended)

The user explicitly replied "OK", approving a single radial 32400 s with 60 s shared for subsequent sealing checks,
no retry, no entry into Picard. Managed session 87959 started the actual computation at 17:00:55: supervisor 15403,
Dragon 15413, liveness 15414, caffeinate 15412; real commands/start times/parent-child relations
verified. The radial deadline was Beijing time 2026-09-26 02:00:55, followed by the shared 60 s;
process-group exit cleanup may take a few extra seconds. The sole WORK is
`validation/artifacts/d4a-scattering-mesh12-bootstrap-run-20260925`,
status at that time RUNNING_RADIAL, now completed. The control directory is `mesh12-bootstrap-control-20260925` with the same prefix.
The first background shell launch did not enter the controller and had no WORK/solve process; the empty launch.log is kept,
and it is not the current control log. The current computation is the only real physics attempt.

The existing spot-d4-a monitor was restored and pointed at this run: silent without changes; after completion verify the 15 original inputs,
the complete result manifest and the three-plane/original gate/B2I/B2J results, notify once and pause. During the run it is forbidden to
recompile or modify programs/decks/contracts/seeds. Seed k64=1.2873232763835052; rank2 and
the three physics zones are unchanged; CLOSED/0 is still not a fixed point. Any next round needs a separate budget.
Launch and identity details in the control directory's `authorization_and_launch.md`.

During the wait the final observation conventions were checked read-only: `SPORATE.f90:42–90` reads NFLOOR and NSNAP separately,
aggregates VOLUME×FLUX×νΣf of the 12 numerical cells into the 3 physics zones by MAT1D, then normalizes globally;
it is not a simple average, and no new 12→3 conversion formula is needed. The existing CE corresponds to the three solid zones at 0/50/100/150 cm.
The final automatic comparison currently only has k and the ν-fission shares of these 3 zones, with shape REPORTED_ONLY,
which cannot pass as accuracy acceptance at the 651 per-pin per-zone points. SPORATE reads the REAL32 flux mirror and accumulates in REAL64,
not an all-REAL64 observation chain. The old runtime/bootstrap identity pins should still reject the new fine-mesh epoch; after
this initial state is independently validated, register new identities and reuse the original observation decks, without relaxing the TRACK consistency check.
This read-only review did not change formulas, source programs, sealed inputs or run files.

## Preparation record: 12-cell seed transport-free preparation (2026-09-25, later launch see above)

In the new directory `validation/artifacts/d4a-scattering-mesh12-bootstrap-prepared-20260925`
the 12-cell AX/TRACK/macro/basis are reused as is, together with the original TYPE-K snapshot, programs and contracts of the old sealed package.
SPOLEAK post-processing and checks took 4.068 s in total, with no FLU/ASM solve; 1110 leakage mirrors and 1110 original
flux vector checks passed, B2I correctly rejected the unsolved guess with no output, and the 15-item input manifest passed.
Status PREPARED_NOT_CLOSED0. No need to recompute the axial seed, but the three-plane TYPE-S responses must be solved
for the new source and new leakage; the old map1 responses cannot be reused as a stand-in; this new computation still awaits a separate budget.
After that, follow the existing B2I/B2J, with no need for newly named tools, genesis branches or physics parameters. No new controller was started.

The single-run driver is prepared in `validation/artifacts/d4a-scattering-mesh12-bootstrap-control-20260925`;
the default entry refuses to launch; 7 methods/26 pure simulation scenarios (main agent rerun 0.167 s) and the existing 6
process protection tests (2.427 s) passed. The plan is to request radial 32400 s, with 60 s shared for subsequent sealing/checks,
no retry, no entry into Picard; this budget is not yet approved, and the real run directory still does not exist. The preparation package is unchanged.

## Latest wiring fix: independent checker passed short tests (2026-09-25)

The axial NUNKN of the old basis carrier is no longer wrongly bound to the new mesh; the other 39 state items and the radial package
check bit for bit unchanged. The actual before and after map states must have the same size as the current SYSTEM, and the length/type of
FLUX and optional FLUX64 are verified per group; an old coarse-mesh parent state cannot be slipped in by relabeling.
All 49 pure synthetic cases (7 methods) passed, including an isolated compile of 9.704 s, and were added to active fast.
The check outputs of the real repaired map1/map2 are byte-identical, and the two 48-item manifests still pass the post-check.
Evidence: `validation/artifacts/d4a-fine-mesh-checker-20260925`.
Dragon and all sealed runtime packages were not changed; this is not complete fine-mesh coupled acceptance.
The next step needs a real fine-mesh initial state and matching sealed tool identities; any new physics computation needs separate authorization.

## Latest progress: 3→6→12 mesh comparison completed (2026-09-25 15:03)

The single 12-cell cold start (600 s limit) that the user subsequently approved is complete: solve 351.970 s,
363.134 s total, no retry. k12=1.2873232763835052; the 6→12 physical reactivity increment
is +156.822169 pcm, 19.99% of the 3→6 increment of 784.493197 pcm. 19 outer iterations
passed the original 2e-6 three-term gate; the independent saved state, input identities and all 21 result manifest items re-verified.
Directory: `validation/artifacts/d4a-scattering-axial-mesh12-run-20260925`.
No new radial/Picard/CE or 24-cell computation. A mesh error bound or final acceptance cannot be declared on this basis.

A parallel read-only check narrowed the fine-mesh reconnection gap to: `check_one_map_xsm.f90:894`'s check that
the old basis reference carrier equals the new SYSTEM's whole STATE-VECTOR includes the old NUNKN,
which is inconsistent with SPOASM already allowing radial bases to be reused across axial meshes. This was then fixed per the previous section with a minimal
explicit size check and short tests, without skipping checks or changing physics or gates. SPOSTATE/SPOLEAK/B2J/B2W
themselves work with dynamic NFLOOR, and NSNAP=3 is still the three physics zones; no rewrite needed.
After that a real fine-mesh CLOSED/0 and new sealed identities still need to be established; just replacing the old parent state's TRACK is not enough.
Further discretization accuracy and cold/warm start repeatability issues remain open; the integration code was not changed this time.
See [complete mesh comparison and minimal wiring gap](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_axial_mesh_result.md).

## Earlier: 3→6 mesh sensitivity (2026-09-25 14:07)

The separately approved single 6-cell cold start (300 s limit) completed normally: solve 97.349 s,
102.618 s total, no automatic retry. k6=1.2847296535189214; compared with the retained same-input
3-cell cold start k3=1.2719105545187395, the physical reactivity change is
`1e5*(1/k3-1/k6)=+784.4931972562 pcm`. 14 outer iterations passed the original 2e-6 three-term
inner solve gate; the saved-state check and a second agent's independent re-verification passed; the new 19-item result manifest and
the old baseline/map1/runtime are all unchanged. Evidence directory:
`validation/artifacts/d4a-scattering-axial-mesh6-run-20260925`.
This is a significant frozen-radial mesh sensitivity, not a complete coupled shift, pure POD error or accuracy acceptance.

At that time a same-input 12-cell single cold start was proposed, 600 s limit, no retry; it was then approved and completed.
First check whether the 6→12 change shrinks, then decide which mesh the coupling uses,
without writing back into the existing three-cell coupled chain on our own. No new map3, radial or CE computation.
The same-mesh cold/warm start difference of 0.48144 pcm must still be resolved before final validation; the original outer gate is unchanged.
See [mesh comparison results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_axial_mesh_result.md).

## Earlier: first 3→6 short test (2026-09-25 04:08, historical)

The explicitly user-approved experiment with one 180 s overall limit and 90 s per case has ended, 134.488 s in total.
The 3-cell cold start completed in 42.118 s, k64=1.2719105545187395, with the original termination gate and independent
saved-state check passed; the 6-cell case was stopped at the 90 s timeout, no retry, no exported final axial state, so
**there is no certifiable mesh difference**. The log shows the 6-cell case was still advancing, which does not mean it was stuck or physically divergent.
The complete 24-item result manifest and the original map1/map2/runtime post-check hashes passed; the coupled chain was not changed.
See [this run's results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_axial_mesh_result.md).
At that time the request was to keep the 3-cell baseline and run another 6-cell cold start with a 300 s limit in a new directory;
that was then approved and completed; results above. The earlier proposals and statuses below are kept as historical record.

## Highest-priority update: scattering implementation defect, old chain acceptance suspended (2026-09-23)

The "acceptance after first MET" workflow below is currently disabled until the repaired version passes short tests and a new chain is established.
The review found that `SPOASM`, after reading a three-column array from radial cross-section records containing only P0, writes out uninitialized
P1/P2; `FLU` treats TRACK spatial fields 9/10 as angular order, missing cross-group high-order scattering.
The axial P1 columns of the real maps 8 and 9 are all zero, whereas all 6660 positive-mixture P1 diagonal entries of the macro library are
non-zero. The source defect predates the frozen binary; the old bit-for-bit audit did not cover physical scattering semantics.
Evidence is in `validation/artifacts/d4a-scattering-audit-20260923`; the input manifest is consistent before and after reading.
The old sealed files and classification are not rewritten, but they no longer qualify as physics validation of the declared SCAT3 method.

Minimal fix: explicit axial anisotropy uses the original macro library NTOT0/SIGW, and the isotropic path keeps the original
radial transport-corrected cross sections; the radial closure still uses the original radial authoritative data, with unchanged formulas.
FLU reads 15/16 and truncates at the declared scattering order; the SPOT cross-group source uses the original Legendre moments,
and `(2l+1)/2` is expanded only once in the axial kernel. No empirical parameters added or thresholds relaxed.
Currently explicit anisotropic `NW>0 / P0_TOTAL` is outside the fix's supported scope and is explicitly rejected rather than guessed.

Passed: SPOASM synthetic round trip with non-zero P1 and negative P2, positive/negative leakage and pre-subtracted/non-subtracted leakage
P0 data; 8 malformed/source negative cases rejected; 32/64 SPOT downscatter/thermal loops, scalar/vector source assembly,
8 cases in total, plus 4 non-SPOT original-behavior regressions. The source tests replace the final solve entry and cannot pass as
actual transport tests. The original level-2 kernel/basis change/closure tests also passed.

2026-09-24 update: the old controller exited on its own after reaching the original gate at map 11,
with Rrho/Rleak/Ra of 2.13684e-9 / 2.32988e-7 / 2.72958e-7 respectively, all below 5e-7.
The old source defect still disqualifies this MET as physics validation of the repaired version; the old sealed receipts are not rewritten.
The old controller/supervisor/Dragon PIDs 17661/74248/74249 no longer exist and must not be operated on.
An earlier stop request was denied by permissions; this time the task ended on its own, not by successfully executing a stop command.
Other project processes do not belong to this thread. Automatic acceptance of the old chain remains suspended.

The repaired isolated axial state has completed persistence and an independent read check; the new radial responses of the three planes are now also complete,
and the new chain's initial state `CLOSED/0` is sealed and passed the projectability check. Neither the old CLOSED/9, the old MET
nor this new initial state is directly taken as repaired coupled convergence.
The original 90 s 6-cell diagnosis still has no reply from the user and is not executed; CE must not be rerun.
The earlier status below is kept only for historical tracking.

The new chain preparation stage started no transport: the repaired programs, the verified axial state, the original snapshots/cross sections/POD bases,
radial tracking and the original contracts were independently copied; SPOLEAK post-processing and the 1110-item bit-level leakage verification passed,
the original TYPE-K flux is unchanged, and the B2I negative case passing off as a TYPE-S response was rejected with no output.
The user-authorized single 3 h hard-limit radial refresh started at 2026-09-24 02:08:41 and
ended normally at 04:24:33 (Beijing time), 8087.3168 s in total; no retry and no new Picard started.
The sole result directory is `validation/artifacts/d4a-scattering-bootstrap-run-20260924`.
All three planes passed the original gates; B2I returned `BOOTSTRAP COMMITTED CLOSED/0`, B2J returned
`CLOSED/0 -> PROJECTED/1` and passed the epoch-mismatch rejection negative test, explicitly `NO-TRANSPORT`.
After completion the 29 results and 15 input hashes were independently verified and all passed; the input manifest is byte-identical to the prepared version,
and the actual processes have all exited; monitor `spot-d4-a` is paused.
Current classification is `CLOSED0_SEALED_PROJECTABLE_NOT_FIXED_POINT`: there is a trusted new initial state,
but no repaired coupled fixed point, final CE accuracy acceptance or IRENA full-core validation yet.
See [new initial state preparation and results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_bootstrap_preparation.md). The old one-map/series
defaults still pin the old binary and cannot be called directly or have their verification bypassed. The single-round script now adds an explicit
`--repaired-runtime` entry; the isolated runtime package, 15 transport-free tests and the real CLOSED/0
pre-check passed. The user then explicitly accepted a budget for only one round: radial hard limit 32400 s, axial 180 s,
no retry, no map 2. That round started at 2026-09-24 15:43:28 Beijing time and ended normally at 20:41:26,
17877.9010 s in total, within budget.
The control directory is `validation/artifacts/d4a-scattering-picard-map1-control-20260924`,
the computation directory is `validation/artifacts/d4a-scattering-picard-map1-20260924`.
B2J projection, radial admission, axial solve and B2W CLOSED/1 all passed. Independent review of the 48 results and the
parent state/input/runtime package manifests passed; the read-only replays of the checker and gate are byte-identical to the sealed logs,
and the complete hash re-verification after replay still passed. Currently **CLOSED/1 / VALID_NOT_MET**:
Rrho/Rleak/Ra = 5.4371895350291410e-5 / 4.7850057108391490e-3 /
2.2933216671981128e-4, none of the three reaching 5e-7; the log's k64=1.2719027660185727
is not the final eigenvalue. The contraction rate cannot be inferred from the first repaired map, nor can the old chain's residuals be used as a baseline.
The actual map 1 computation processes have all exited, and monitoring was paused after completion. See
[repaired map-1 results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_picard_map1_result.md).

**Current: repaired map 2 is complete, independently re-verified CLOSED/2 / VALID_NOT_MET.**
Ended normally at 2026-09-25 03:10:32, elapsed 18183.981 s (5 h 3 min 4 s).
Rrho/Rleak/Ra = 1.1297807610666233e-5 / 6.5493434068397758e-4 /
5.8302936113966324e-5, down 79.2% / 86.3% / 74.6% respectively from map 1,
but none reach the original 5e-7 gate. k64=1.2718844894038088 is not the final eigenvalue.
The before/after manifest re-verification, unchanged parent state, read-only independent checker and byte-identical gate replay all passed.
New evidence in [map-2 results](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_picard_map2_result.md). The original control state was not overwritten,
monitoring is paused, no retry, no map 3. The next priority is the 180 s mesh comparison below, pending authorization,
and then deciding the next round's budget based on its result; the five-hour radial computation is not continued automatically.

Launch record (kept): after the second-round 32400/180 s single-round budget was proposed, the user
asked to keep pushing toward this month's delivery goal. Round two started at 2026-09-24 22:07:28 Beijing time;
overall supervision limit 32580 s, deadline 2026-09-25 07:10:28; process-group cleanup may take a few extra seconds.
Control directory `validation/artifacts/d4a-scattering-picard-map2-control-20260924`,
computation directory `validation/artifacts/d4a-scattering-picard-map2-20260924`.
B2J completed `CLOSED/1 -> PROJECTED/2`, and the final B2W completed CLOSED/2.
Initial identities were supervisor=23127, runner=23140, radial owner=23224, Dragon=23225;
whoever takes over must re-verify command, start time and parent-child relations, not just look at PIDs.
Monitoring was restored for that run and paused after the independent re-verification completed.
No retry, no automatic start of map 3, no change to active solve files or the original physics/numerical gates.

A read-only check at 2026-09-25 00:13 confirmed that the round-two supervisor/radial process identities and parent-child relations were consistent;
the radial log had entered plane 2, with no final defects for this round yet. In addition, an independent 3→6 axial
mesh comparison was prepared, directory `validation/artifacts/d4a-scattering-axial-mesh-prepared-20260925`.
The two decks are identical line by line except for CAR1D/MESHX/MIX; the 3-cell active statements are the same as the completed repaired
short test. It uses the fixed radial responses of repaired map 1, the same cold start and the original solve gates,
with no feedback into the coupled chain. A budget of 180 s total, at most 90 s each, no retry, has been proposed,
**still awaiting the user's explicit reply, not run**; the historical unanswered 6-cell proposal cannot be taken as authorization.

Then a read-only current/leakage diagnosis of the repaired CLOSED/1 was completed (no compilation, no transport): all 1110
leakages are reproduced bit for bit from the REAL64 saved currents. The source-normalized axial leakage kL/F is 0.08992393455,
the existing CE native value is 0.06230166508, a difference of 2.762226947 percentage points; the CE-only validation replay
and the before/after hash re-verification of the original inputs passed. This result is still a diagnosis of a NOT_MET state; it supports prioritizing a check of the
axial mesh, but does not prove a unique cause or the final error. See the last section of the map-1 results document and
`validation/artifacts/d4a-scattering-map1-leakage-diagnostic-20260925`.

The 651 pin/floor fission neutron production shares of the same repaired state have also been compared read-only: the bottom/middle/top layer
total share differences are −0.2077204/−0.0916844/+0.2994048 percentage points; the maximum relative difference per pin per layer is
1.8985919%, and the maximum per-pin relative difference after axial summation is 0.7263850%. No renormalization or
fitted coefficients; still NOT_MET / REPORTED_ONLY; no statistical significance or thermal power acceptance is claimed.
The original geometry, conservative expansion, comparison and hashes are recorded in
`validation/artifacts/d4a-scattering-map1-pin-diagnostic-20260925`.

During the wait a minimal repaired final-observable extraction entry was completed:
`run_d4a_corrected_final_observables.sh --repaired-runtime` explicitly selects the sealed new
bootstrap/runtime, still rejects NOT_MET, starts no transport and does not replace canonical.
12 isolated synthetic tests and the original observable replay tests passed; the real map 1 was also correctly rejected before creating output and starting
processes. No production "final result" was extracted. Then the explicit `--repaired-runtime` / `--repaired-bootstrap` entries of the complete acceptance/CE
were wired up; the original BUILD still only represents
the original snapshot/POD source; this is not a continuation of the old CLOSED. The new branch pins the verified new initial state and runtime package,
keeping the original gates, the first-MET rule and per-round independent replay. 14 synthetic tests and the CE parameter-passing test passed;
the real CLOSED/1's REPAIR-EPOCH/MATERIAL/SNAPSHOTS/RANK2/CLOSED0/MAP-REPLAY
all passed, and it finally exited 1 correctly due to NOT_MET; no Dragon or CE was started. Logs saved in
`validation/artifacts/d4a-repaired-acceptance-check-20260924`.
The independent map packaging gap was then filled: the existing freezer adds an explicit repaired entry; the original 48-item
manifest is saved byte for byte as source_result.sha256, the seven links are copied as real files, and together with the runtime
form a 51-item portable manifest. After moving the real map 1, a replay with the in-package checker matched both logs byte for byte,
the original/new manifests all passed, and the 48 original contents are all independent inodes with zero symlinks. The actual original directory
was not moved (it still serves the running map 2); the "original path unavailable" scenario is covered by synthetic tests.
13 packaging tests and 8 export tests passed. The export layer keeps the original gates and additionally verifies three numerical values,
so fake PASS text or relaxed thresholds cannot get through. The real package is still NEXT_MAP_PARENT_ONLY; the complete
acceptance and final export both correctly reject due to NOT_MET, producing no fake final result.
Evidence: `validation/artifacts/d4a-repaired-packaging-check-20260924`; the complete release package,
real MET and accuracy validation are still not done. See
[current delivery acceptance matrix](d4a_corrected_acceptance_matrix.md).

Update: the isolated repaired version has completed real D4 assembly; the 370-group axial cross sections of each order are bit-for-bit identical to the original macro library,
and the 4070 POD/radial records (including RADIAL-OP64) are bit-for-bit unchanged. But its sole 3-cell
axial trial stopped at the 30 s hard limit, with no valid k/flux, no retry. The single 90 s repaired **3-cell** validation
the user then approved was executed: 14 outer iterations passed the original solve gate,
EEXT=7.69394e-10, EUNK=EINR=1.68567e-6 (threshold 2e-6), log k64
1.2718148126934201. SPOGBAL and SPOSTATE completed; but the diagnostic deck exported
SYS_OUT twice, the process failed at 35.99 s, and AX_OUT was not saved. That deck error belongs to the main thread,
not a solver non-convergence. The complete experiment is still INCOMPLETE, not wired into the coupled chain, no retry.
The user then separately approved a re-run: only the two duplicate exports were removed; it ended normally in 37.4604 s, AX_OUT
was saved successfully, and the termination record is verbatim identical to the previous one. The existing mesh/radial package check and independent GANLIB
read-only flux checks all passed: the 146520 active scalar fluxes are all positive and finite, the FLUX/FLUX64 mirrors
agree bit for bit, k64/rho agree, the fission-source normalization re-integration reproduces bit for bit, and the three layer shares agree.
Complete results are in `validation/artifacts/d4a-scattering-export-fixed-20260924`;
the manifest re-verification passed; status `SAVED_AXIAL_VERIFIED_NOT_COUPLED_FIXED_POINT`.
That axial short-test stage had no new radial responses, feedback or CE run; the separately authorized radial responses
were then completed as described above. No automatic retry is started, and this fixed-radial axial
short test is not passed off as a complete 2D/1D fixed point. The original 6-cell request is still not executed.
See [scattering fix record](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_scattering_fix_result.md). A new actual-kernel manufactured solution has verified
raw P0/P1/P2 normalization under reflective/periodic boundaries; the complete fast regression and this round's short tests passed.

Fix commit `cf469c8` passed an additional clean-source build: exporting files only from Git, building all solver dependencies, Dragon and host tools from scratch in an independent
temporary directory, the complete short regression PASSed again.
No transport started, canonical not replaced; logs are in
`validation/artifacts/d4a-scattering-clean-build-20260923`.

## Below: historical status before the scattering defect was found

2026-09-23 execution-order revision: the user explicitly approved moving the single CE production run earlier, in parallel with the existing Picard continuation. Only the order changes; the frozen model, 20,000 × 300 batches, 100 inactive, seed 731942, 18 threads and 900 s hard limit are kept; no automatic retry on failure. That run completed normally (OpenMC 111.22 s), with products in `validation/artifacts/d4a-corrected-ce-production-20260923`. The first audit rejected it because the statepoint lacked Git attributes; the user then approved a format-compatibility fix limited to that sealed build, and the CE-only replay of the original files now passes; see [CE results and replay record](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/d4a_ce_production_result_20260923.md). The final SPOT–CE comparison must still wait for the first independently accepted corrected `VALID_MET` and complete lineage, and re-verify CE again. The already executed CE production must not be launched again after convergence.

Latest result (2026-09-23): the `$CONT` that the user approved again after fix commit `70039e3` has completed map 9, sealed as `CLOSED/9 / VALID_NOT_MET / NEXT_MAP_PARENT_ONLY`. The complete `result.sha256`, input/output manifests and map-8 parent-state identity verification passed; read-only replays of the existing independent checker and gate are byte-identical to the sealed logs. The solve log's REAL64 `k=1.2721229193478445`, with a reactivity change relative to map 8 of `-0.006742740199516817 pcm`. This is not a final fixed point or independent accuracy acceptance.

| Outer-iteration defect | map 9 | Ratio to the `5e-7` gate | Status |
|---|---:|---:|---|
| Rrho | 6.7427401995168168e-8 | 0.134855 | PASS |
| Rleak | 8.9211010879356053e-7 | 1.784220 | NOT MET |
| Ra | 3.5292261241480969e-6 | 7.058452 | NOT MET |

The three are about `0.06426 / 0.28749 / 0.26928` of the map-8 values respectively; only this one measured decrease is reported, with no extrapolation of a fixed convergence rate or remaining steps. The SHA of map-9 `result.sha256` is `598e517ec7c4f011556ec071b812de0620079105f7939fef5e0d5324fa4d9b7c`. The original continuation controller has started map 10 and entered radial plane 1; the launch itself is not proof of continued liveness afterwards. Still at most maps 9–12, single-round radial 32400 s, axial 180 s; stop at the first MET or any failure, no automatic retry. Both canonical SHA verifications still give the original values; no recompilation, no change of rank, α or thresholds. Whoever takes over should continue verifying the actual session, logs and sealed receipts.

A read-only runtime investigation found no "cold start zeroed every round": `SPOR64_B2H` takes the existing SOLVED flux as its base, replaces the scalar regions with this round's POD projection and keeps the other unknowns; the CONT branch of `SPOR64_B2B` reads the REAL64 FLUX of that PROJECTED state; `SPOR64_A9` uses it as the initial value of the current outer iteration, and `SPOR64_A8` passes in and updates that initial value. What GMRES zeroes is the Krylov work array, not the physical initial value. This static check does not equal a runtime performance profile, nor does it prove the current initial value is optimal; the production solver was not modified, and no caches/parameters were added on this basis.

In the original map-9 log, `cle2000_c: cpu time` is `18021.00 second` for radial and `1.00 second` for axial, i.e. about 5 h CPU time vs 1 s. This is the timing of that one completed call, not wall clock, a guarantee for later rounds or a fine-grained performance profile; the main computational cost is in the radial half-step, and the waiting cannot all be attributed to acceptance work.

Earlier events (kept): maps 1–8 are all `VALID_NOT_MET / NEXT_MAP_PARENT_ONLY`. The old series sealed `map-001.portable` through `map-003.portable` (global maps 6–8), then map 9 was interrupted. The last approved continuation was then actively stopped at radial plane 1: the old one-map runner's implicit build relinked the frozen Dragon, and a hard link changed the release copy at the same time. No new map was completed; this cannot be evidence of numerical non-convergence or a continuation parent state.

The original binary was restored from another frozen copy with an identical SHA, the work/release inodes were separated, and the 38-item release manifest re-verified. The runtime build was removed and replaced with a pre-check of the existing canonical hash and the ready-made host tools; at that time there was no automatic retry. The two incomplete map-9 directories (the old `map-004.raw` and `FAILED_CONT/map-001.raw`) are not used as inputs; continuation still starts from `CLOSED/8`. This page claims no fixed point, final k or CE result.

7 launch pre-check short tests and the existing 10 series short tests passed, none starting transport. The complete map 8 manifest passed again, and the independent check and three-defect gate logs replayed on the current host are byte-identical. The restore source is `validation/artifacts/iterative-d4a-rank2-picard-map8/frozen_runtime/Dragon`, only retrieving the same binary, not adopting that historical physics state. Historical bypasses such as `resume_d4a_rank2_picard_after_radial.sh` are not used for this continuation; the fix scope is limited to the active one-map runner.

## Proactive continuation and accuracy risk (2026-09-23)

The user asked for autonomous progress without waiting for step-by-step instructions. This thread has enabled a 15-minute continuation
`spot-d4-a`: when the actual main line has new results it handles them, and during normal computation without new results it does not repeat notifications.
It does not expand the existing computation budget for maps 9–12, and does not allow automatic retries, modification of the frozen model or relaxation of acceptance.
When new long computations or a substantive change of physics route are needed, the evidence and required authorization must still be stated explicitly.

**Convergence and accuracy must be kept separate.** The saved corrected map 8 is `VALID_NOT_MET`,
with `SPOT-KEFF64=1.2721230284653975`; the independently audited CE is
`1.3030848883933903 ± 0.0003319711641137808` (one standard deviation).
An arithmetic comparison made only for risk screening gives
`1e5*(1/k_CE-1/k_map8)=-1867.7778410161716 pcm`.
The existing accuracy gate is `500+3*sigma_pcm=558.6511050793662 pcm`, corresponding to the
`k_SPOT` interval `[1.293667380384685, 1.3126405150953528]`.
The most recent map-8 change in `rho=1/k` is only `0.104927399302568 pcm`.
This is not a final accuracy rejection or an upper bound on the remaining error, nor a rigorous convergence extrapolation; but it can no longer be assumed
that just waiting for the outer iteration to finish will eliminate the current difference. The final comparator still only accepts the first MET.

A bounded independent source review found no new production boundary/geometry/material mismatch. In particular, the 1/12 symmetry cut of D4
is fully mirror-expanded on SALT's TISO route with the cut elements removed; it is not an extra retained white
boundary (`SAL_GEOMETRY_MOD.f90:237–270,3472–3474,3562–3568`).
The six outer CE faces are white and both ends vacuum, total height 150 cm, and the three temperature layers are in the same order.

Prioritize investigating the following two items, rather than fitting coefficients or just increasing the number of Picard iterations:

1. **Axial discretization.** `d4a_rank2_basis.x2m:18–26` has only three 50 cm numerical cells,
   `SPOT1P64.f90:250–251` only supports constant diamond, and the angular quadrature is SN8.
   Correct three physical temperature layers do not mean the axial spatial/angular discretization is verified converged.
   The minimal next experiment should fix the saved radial operator, POD basis, cross sections, 150 cm total height and temperature interfaces,
   and only apply a pre-declared refinement of the axial mesh; as an isolated sensitivity experiment, it does not write back into the production chain, does not pass as
   a new coupled fixed point, and the mesh is not chosen based on the CE value.
   The minimal static fix is done: the FIXB entry of `SPOASM.f` no longer requires the old axial
   `NUNKN` of the radial basis carrier to equal the target mesh's `NUNKN`; it still checks that the old value is positive, and that group count, radial dimension,
   snapshots, rank and volume agree bit for bit, as well as basis/provenance. The output length always comes from the new TRACK.
   The synthetic 7/14 storage-length double round trip of `run_spophys_smoke.sh` passed, with B/radial operator/cross sections
   unchanged; the three negative tests (invalid old length, group-count mismatch, radial volume mismatch) were all rejected. Two independent reviews
   found no P1/P2. This test is not an actual 3→6 floor geometry or D4 REAL64 transport validation.
   Neither the canonical nor the release binary was rebuilt, and the SHAs are unchanged; the real refinement experiment must use an isolated
   candidate program with objects generated naturally by the new GEOM→SPOT→SYSTEM→FLUX; sealed headers must not be modified, nor
   the old axial flux passed off as the new mesh state. SPOSTATE/SPORATE already support aggregating fine meshes by MAT1D
   into the three temperature layers; the existing three-layer-specific diagnostic cannot be used directly as a fine-mesh checker.
   An isolated short experiment was then done: the 3-cell cold start k64 of canonical/candidate is the same,
   `1.2721209124951036`, and the 370-group radial package is bit-for-bit unchanged; the difference relative to the map 8 warm start is
   `-0.1307531197 pcm`. 6-cell stopped at the pre-declared 30 s limit, with no result and no retry;
   12-cell was not started; **the mesh sensitivity is still not complete**. See [experiment record](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_axial_mesh_probe_result.md).
   This incomplete experiment must not be added to the production lineage, and the continuation task must not rerun it automatically.
   A later read-only comparison against the existing CE native global leakage tally gives the two-end
   leakage per unit fission source: map 8 `k*L/F=0.08964776528619689`, CE
   `0.062301665075948254 +/- 0.00012926235482585316` (standard error of batch means).
   SPOT is higher by about 2.735 percentage points; this gives the axial discretization check a direct physical observable basis,
   but does not prove the mesh is the only cause, nor is it a causal decomposition of the reactivity difference. F uses the existing REAL32
   mirror integral, and map 8 is not yet MET; see [same-state leakage diagnosis](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_axial_current_result.md#saved-ce-leakage-comparison-a-concrete-accuracy-diagnostic).
2. **Nuclear data processing and closure.** The differences between APOL, ANIS3, the TONE/370-group chain and CE continuous-energy temperature interpolation,
   as well as the 2D/1D closure and POD errors, have not yet been separated.
   The DLIB target directory is likewise marked ENDF/B-VIII.1, so one cannot say a different evaluated library has been confirmed, let alone attribute
   the whole difference to POD. First locate using existing frozen evidence, without starting new long multigroup/CE computations.

A parallel review of the delivery chain found no P1/P2 that would currently block post-processing: the canonical/host/deck identities,
continuous global epochs and short XSM paths, fresh output directories and CE's approved format compatibility all connect.
This only means the implementation path is ready; it does not replace an actual MET or the physics accuracy gate.

## Paths and strict order

The following variables are used under `${SPOT_ROOT}`; `<…>` must be replaced by the actual sealed results and cannot be executed as is.

```sh
cd ${SPOT_ROOT}
A=${SPOT_ROOT}/validation/artifacts
BOOT="$A/d4a-corrected-closed0-runtime-release-20260920"
M1="$A/d4a-corrected-material-rank2-map1-portable-detached-20260920"
M2="$A/d4a-corrected-material-rank2-map2-portable-detached-20260920"
M3="$A/d4a-corrected-material-rank2-map3-portable-detached-20260921"
M4="$A/d4a-corrected-material-rank2-map4-portable-detached-20260921"
M5="$A/d4a-corrected-material-rank2-map5-portable-detached-20260922"
SERIES="$A/d4a-corrected-material-rank2-series-from-map5-20260922"
FAILED_CONT="$A/d4a-corrected-material-rank2-series-from-map8-20260923"
CONT="$A/d4a-corrected-material-rank2-series-from-map8-restart-20260923"
FINAL='<full portable path of the actual first VALID_MET>'
OBS='<absolute path of a new, nonexistent observables directory>'
RESULT='<absolute path of a new, nonexistent result-export directory>'
CE="$A/d4a-corrected-ce-production-20260923"
PY=${CONDA_ROOT}/envs/openmc-dev/bin/python
XS=${OPENMC_WORKSPACE}/data/endfb-viii.1-hdf5/cross_sections.xml
OPENMC=${CONDA_ROOT}/envs/openmc-dev/bin/openmc
```

The acceptance arguments must be, in order, **M1, M2, M3, M4, M5, then the current series' maps 6–8 portables, and the complete consecutive portables of the later approved new series, up to and including FINAL, each exactly once**. Use the `epoch`, `portable` and sealed receipts of each `picard_series.tsv` as authoritative; no intermediate map may be omitted, no map after the first MET may be added, and `.raw` may not be substituted.

| Current series local path | Global epoch |
|---|---|
| `$SERIES/map-001.portable` | map 6, sealed, `VALID_NOT_MET` |
| `$SERIES/map-002.portable` | map 7, sealed, `VALID_NOT_MET` |
| `$SERIES/map-003.portable` | map 8, sealed, `VALID_NOT_MET` |
| `$CONT/map-001.portable` | map 9, sealed, `VALID_NOT_MET` |
| actual sealed results from `$CONT/map-002.portable` on | consecutive from map 10 to the first MET, at most map 12; not yet complete, must not be included early |

In the command templates below, `<SERIES_PORTABLES_IN_ORDER_THROUGH_FINAL>` should expand to an item-by-item quoted list of the actual paths above; `<REPEATED_SERIES_SPOT_MAP_ARGS>` writes `--spot-map "absolute path"` for each item of the same list. Do not guess the map number of the first MET; FINAL is not appended again separately.

The current log is `$CONT.runner.log`; completed results are determined by `$CONT/picard_series.tsv` and the actual portable receipts. The earlier stop record is `$FAILED_CONT.runner.log`, whose result table has no completed map. The altered binary is kept as `$FAILED_CONT/interrupted_solver_Dragon` (SHA `0019568a653b81cebeaad742948adedc984a766a2c9ed25629abd1b23f75f67d`); the original canonical SHA is still `2908cf383be163cb0534847fe7115d42c9deed97684c28abdd9c29f24c6722db`, and no receipts were re-signed. The new launch uses an independent directory and does not reuse the failure scene.

## Execution order (run by the main agent once the preconditions hold)

| Order | Operation and pass condition |
|---|---|
| 1 | After the later approved continuation reaches the first frozen `VALID_MET / CONVERGED_MAP` and stops, check each portable's `result.sha256`, classification and consecutive epochs. All three defects must be `<= 5e-7`, with fixed rank 2, α=1 and no empirical coefficients unchanged. |
| 2 | Extract k and the bottom/middle/top globally normalized ν-fission shares from FINAL, then replay the complete lineage; it must yield `D4A-CORRECTED-ACCEPT OVERALL PASS`. Extraction and acceptance call the canonical Dragon's read-only GREP + SPORATE; this is not a new transport solve, but it is still a process launch. |
| 3 | Export `result.json`, `power.csv` and verify `export_result.sha256`; the exporter cannot replace step 2. |
| 4 | Use the products of the single CE production run separately approved and executed early on 2026-09-23; do not launch it again because SPOT has converged. If that run failed or timed out, stop and request a decision, no automatic retry. |
| 5 | The independent CE checker re-verifies the complete SPOT lineage, the CE static model, nuclear data, run identity and the final statepoint; only the successful termination line `D4A SPOT-CE RECEIPT COMPARISON PASS` counts as evidence of passing the existing comparison gate. |
| 6 | For the same FINAL, follow the existing [per-pin read-only extraction steps](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/d4a_pin_diagnostic_result.md) to generate the 75 region rates and 651 pin/temperature-zone ν-fission shares, then compare with the same CE `reference_result.json` using `compare_d4a_pin_rates.py` and freeze the output. Record the FINAL manifest, original inputs and output SHAs; the map-8 diagnosis must not substitute for the final extraction. Per-pin differences are still REPORTED_ONLY; no accuracy threshold is added and no thermal power validation is claimed. |

```sh
# 1: verify each portable in the ordered list separately (P is the current actual path)
(cd "$P" && shasum -a 256 -c result.sha256)
# 2
TIMEOUT_SECONDS=10 sh validation/iterative/run_d4a_corrected_final_observables.sh "$BOOT" "$FINAL" "$OBS"
D4A_OBSERVABLES_DIR="$OBS" sh validation/iterative/check_d4a_corrected_acceptance.sh \
  "$BOOT" "$M1" "$M2" "$M3" "$M4" "$M5" <SERIES_PORTABLES_IN_ORDER_THROUGH_FINAL>
# 3
python3 validation/iterative/export_d4a_corrected_result.py "$FINAL" "$OBS" "$RESULT"
(cd "$RESULT" && shasum -a 256 -c export_result.sha256)
# 4: only verify the single early-approved CE product; rerunning after convergence is forbidden.
(cd "$CE" && shasum -a 256 -c result_receipt.sha256)
# 5
"$PY" validation/d4_reference/check_d4a_spot_ce_receipts.py \
  --corrected-build "$BOOT" --spot-map "$M1" --spot-map "$M2" \
  --spot-map "$M3" --spot-map "$M4" --spot-map "$M5" \
  <REPEATED_SERIES_SPOT_MAP_ARGS> \
  --spot-observables "$OBS" --ce-result "$CE" --cross-sections "$XS" \
  --openmc-exec "$OPENMC"
```

## Stop conditions and the boundary of real power validation

Any failure of a receipt, independent replay, chain, identity or gate immediately stops the handoff; rank, α, model or thresholds are not changed, nothing is compiled and nothing is rerun automatically. A series that reaches its approved step limit without MET (exit 3 / `NO_CONVERGENCE_CLAIM`) is not converged; no competing task may be started. Keep failed/incomplete directories; further handling goes to the main agent.

CE frozen protocol: 20,000 particles per batch, 300 batches, 100 inactive, 200 active, 4,000,000 active histories, seed 731942, 1 MPI, 18 threads, 900 s limit. Timeout, non-zero exit, a non-final statepoint, mismatched realizations or `sigma_pcm = 1e5*sigma_k/k_CE² > 50` are all rejected; results are not spliced, and seeds/sample sizes are not picked based on SPOT values. The reactivity gate is only `1e5*abs(1/k_SPOT - 1/k_CE) <= 500 + 3*sigma_pcm`.

The current main `result.json/power.csv` export only contains the three-layer globally normalized ν-fission shares, not per-pin power or absolute thermal power. The CE checker reconstructs the ν-fission tally of the 651 cell/floor/pin entries to verify receipts, but only reports the three-layer differences and explicitly `status=REPORTED_ONLY`; there is no power-shape acceptance threshold and no per-pin SPOT-vs-CE power pass judgement. Even if the overall comparison PASSes, it must not be written as "pin power validation passed". Real per-pin power validation still needs matching observables of the final fixed point and pre-agreed acceptance criteria; step 6 only delivers a difference report under the existing global normalization/mapping, adding no criteria.

The per-pin post-processing has been rehearsed with real data: the 651 shares of map 8 (NOT_MET) all uniquely match the re-verified CE
production results, with maximum per-pin relative difference 1.8599% and RMS 0.8752%; this is only a transient difference that includes
CE statistical noise and cannot serve as final power acceptance. Step 6 reuses the already implemented mapping,
export and comparison tools, adding no transport or new model; the original three-layer format of the main `result.json/power.csv`
is unchanged, and per-pin files are saved in a separate directory.

The SPOT–CE reactivity difference is the total difference between two computation chains and cannot be attributed entirely to rank-2/SPOD: SPOT uses a multigroup library, APOL transport correction and TONE self-shielding, while CE uses continuous energy and temperature interpolation; separately sealed library identities do not prove that the evaluation and processing chains are fully equivalent. Source inspection found no production-blocking mismatch in geometry, boundaries, material formulas or the three-layer mapping. The new material-only short test reports item by item the 59 material/nuclide densities at each of the three temperatures, keeping the old 750 C anchor; the maximum relative difference between SPOT printed values and CE is `6.02742707e-7`, reported only as a difference, with no tolerance added and no claim of bit-for-bit equality. See [material audit](../d4_reference/material_epoch_audit_result.md).

Basis: [quickstart](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/D4A_CORRECTED_QUICKSTART.md), [CE protocol](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/d4_reference/history/d4a_ce_production_protocol.md), [CE README](../d4_reference/README.md) and the existing scripts above.
