# A1/B2/A3 source build

This is the source build entry for the specialized A1/B2/A3 runtime. It creates
new `Dragon`, `white_tracking`, and `make_route_contract` executables in a fresh
external directory. It never replaces the binaries bound by the current Host,
rewrites a historical seal, or grants the new binaries Host admission.

The [current validation entry table](../../validation/README_A1B2A3_20261026.md#current-entry-points)
is the project-wide command index. The latest bounded solver observation reached
inner iteration 60 on November 1. [Saved JT60 result](../../INPUTS_AND_RESULTS.md#a1b2a3-jt60).

The October 23 [upstream279 trial](#upstream279-bounded-observation-2026-10-23) recorded 30 complete blocks,
690 new events and STOPPED_NO_RETRY at the original wall cap. The sole actual
engineering run reused ten initialization inputs under its own approved
3.125 GiB disk cap. Independent saved science passed. The explicit saved-only repair passed on
2026-10-24 at 482.28125 MiB / 57.61999 s under unchanged limits; all three
original Host refusals and two repair refusals remain preserved. The preceding
upstream282 and all earlier observations and failures remain intact.

## Current identity bindings (2026-10-26)

The new `validation/axial_material/rebind_a1b2a3_saved.py` entry separates
historical identity evidence from current file identities. Same-path repair
accepts only a device-number change, with all other identity fields, byte
counts and complete SHA256 unchanged. Historical pins and receipts are not
rewritten. The six exactly recovered temporary files live under
`validation/artifacts/a1b2a3-identity-recovery-20261026/recovered/tmp-evidence/`.
Nine old audit intermediates remain unresolved and are reported as PARTIAL.

The saved certificate and the actual check receipts are in
`validation/artifacts/a1b2a3-identity-recovery-20261026/`. To repeat the read-only
check, read the saved `bindings_pin` from `BINDING_PREPARE.json` with Python
so integer nanoseconds are preserved; do not regenerate it from current files:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json, runpy, sys
from pathlib import Path
root = Path('${SPOT_ROOT}')
receipt = root / 'validation/artifacts/a1b2a3-identity-recovery-20261026/BINDING_PREPARE.json'
assert receipt.stat().st_size < 4096
saved = json.loads(receipt.read_text())
entry = root / 'validation/axial_material/rebind_a1b2a3_saved.py'
sys.argv = [str(entry), 'check', '--bindings-pin', json.dumps(saved['bindings_pin'])]
sys.path.insert(0, str(entry.parent))
runpy.run_path(str(entry), run_name='__main__')
PY
```

`prepare` is a one-time, exclusive certificate creation action and has already
been used. The check enforces the saved scope, complete SHA, current identities,
source pins and preserved-directory inventories within 300 seconds / 512 MiB /
one thread. It prohibits process creation before importing project code.
`PASS_CURRENT_READONLY_BINDINGS` means current file integrity only:
`old_host_verified`, `old_full_history_reproduced`, `scientific_acceptance` and
`transport_authorized` remain false. Historical Host commands later in this
guide can refuse changed identities or missing old temporary files; do not use
them as this machine's current gate or rewrite their old manifests.

Future engineering needs a new PLAN and full admission. The original 20-second
axial, 300-second Host, 512 MiB, single-thread and no-retry limits remain; prior
round-only disk approvals do not transfer. No train, rank, initialization or
transport ran during this repair. See the [results document](../../INPUTS_AND_RESULTS.md)
and [backup entry](../../REINSTALL_RESTORE.txt).

## Upstream276 prepared diagnostics (2026-10-24)

The new sixteenth stream covers core 274/275/276, nine feeds to 277/278/279,
and twelve feedback edges from 280/281. The prior fifteen streams remain
byte-exact. The new candidate has 133 files / 16,401,143 bytes; 19 builder,
12 Host and 31 reader tests passed, together with the full 1,281-test fast suite.
Complete artificial logs passed all sixteen reader layers, including sampled
gaps, frozen rows, zero-RAW/nonzero-MODAL cases and byte/event limits.

As of October 24, this preparation had produced no new Host admission or
engineering trial. The latest observation at that date was upstream279. Static coefficients cannot establish
dynamic causes or convergence. The proposed trial reuses ten inputs and retains
20 seconds / 512 MiB / 300-second Host / one thread / one attempt, plus all original
output, log, source and control bounds; previous disk approval is not inherited.
The original inputs are available in the [static input record](../../validation/artifacts/a1b2a3-axial-upstream276-plan-20261024/UPSTREAM276_INPUTS.json).

## Base runtime source and build commands

The default action only verifies sources. From the repository root on the
restored macOS arm64 machine:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py check
```

The builder's pure regressions are a separate check:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_build.py
```

For an explicitly requested fresh build, compilation and short native probes
are separate actions:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py build \
  --output /private/tmp/spot-a1b2a3-fresh-build --jobs 4
sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py smoke \
  --output /private/tmp/spot-a1b2a3-fresh-build
```

Choose a new output name each time. Existing directories, symlink paths, and
paths inside the source checkout are rejected. `build` compiles and links only.
`smoke` is a separate, bounded action: a parser ECHO, an operand-count rejection
that proves `SPOOPP64:` registration, a synthetic route contract, and a synthetic
white-tracking copy with exact record checks. It does not load scientific inputs
or run transport. Each probe has a 15-second wall limit. No production-run
command is provided.

Equivalent Make entrypoints are `make -C runtime/a1b2a3 check`, `test`,
`build OUT=/absolute/fresh/path JOBS=4`, and `smoke OUT=/absolute/build/path`.
Run them through `script/spot-env.sh` on the restored machine. The Python entry
also accepts an explicit GNU Fortran compiler path with `build --fc /path/to/gfortran`.
Fortran preprocessing defaults to Darwin's `/usr/bin/cpp`, independently of
the activated PATH. An explicit `--cpp /path/to/cpp` must support the existing
Makefiles' `-P -W -traditional input output` interface. Tool invocation names
are preserved when they are symlinks; their resolved paths and target hashes
are recorded separately. This avoids accidentally invoking `clang` in place
of its `cpp` driver mode.
The current recipe supports Darwin arm64 with GNU Fortran, Clang and the macOS SDK,
Make, ar, cpp, otool, install_name_tool, and codesign. Python is only used for
orchestration and source dependency ordering. No NumPy or OpenMC is required.

## Source and provenance boundary

`source_manifest.json` is the complete build input list. Every row fixes the
repository-relative source path, size, SHA-256, staged destination, and role.
The builder stages only those files, then rebuilds Ganlib, Utilib, Trivac and
Dragon archives from source. No pre-existing `.o`, `.mod`, `.a`, private build
tree, or scientific payload is a build input. Five base sources that were
previously ignored are held explicitly in `base_extra/`. Historical overlay
sources are in `overlay/`; the nine overlay objects already supplied by tracked
`src/` files refer to those pinned files directly. White-tracking sources are
in `tools/`; the route-contract source remains in `validation/iterative/`.

The selected Dragon link order comes from the 2026-10-16 complete71 build:
67 explicit objects and four archives. All 67 selected overlay source hashes
match historical content pins. Each row records its original compile command
and the independent source-pin record/JSON pointer. These provenance paths are
informational: the build never opens the historical records. In particular,
`SPOOPP64`, the current `KDRDRV`, `APACKX64`, `B2PLNX64`, and the selected
streaming/BOOT variants are explicit inputs instead of guessed replacements.

The four archives are rebuilt from the **current pinned base sources**. Their
complete source identity at the historical binary's build time is not proven
by this manifest. Current GNU Fortran/SDK, flags, build paths, code signatures
and loader paths can also differ from the original Homebrew build. Therefore
source closure and successful reconstruction do not mean byte-identical or
numerically equivalent historical binaries. Short probes do not establish
physics validity. The existing Host continues to accept only its own sealed
runtime. The source-built successor uses the separate binding and Host described
below; building or staging it does not change the predecessor's admission.

`build_report.json` records source-manifest SHA, toolchain executable hashes,
versions, SDK settings, compiler runtime libraries, every real command/exit/log,
and the final executable/library hashes. The new runtime carries its GNU
runtime dylibs with relative loader paths. `smoke_report.json` records the
separate synthetic checks. Failed commands return failure and retain their
logs; no failure is converted into a historical success.

For a minimal export, copy `runtime/a1b2a3/` plus every unique `sources[].path`
from the manifest into a new source tree, preserving relative paths. Run
`build.py check` there and choose another fresh external output directory.
This export needs no historical artifacts, binary archives, Git object store,
or material libraries. The output directory contains a staged source copy,
objects, logs, and build results; it may be removed when no longer needed.

## Source-built successor and bounded comparison

The 2026-10-21 successor has its own runtime directory:
`validation/artifacts/a1b2a3-rebuilt-preflight-20261021/runtime/`.
`stage_runtime.py` copied seven files from the successful minimal-source export
build: the three runtime programs, `white_fixture`, and three runtime dylibs.
Its `candidate_manifest.json`, copied `build_report.json`, and `runtime.sha256`
bind the copied bytes to that build. Staging grants neither Host admission nor
physics qualification and does not replace the predecessor runtime.

`compare_runtime.py` then compared the **deployed** successor against the
2026-10-20 bound runtime. The fixed report is
`validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/runtime_comparison/COMPARISON.json`.
Its status is `PASS_BOUNDED_INTERFACE_COMPATIBILITY`: 19 paired cases, 38 actual
serial child executions, with 30 successful exits and eight expected native
rejections. Total elapsed time was 14.724 seconds; the longest child took
1.333 seconds and the largest sampled child RSS was 49.328 MiB. Each child had
a 20-second wall/CPU limit, a 512 MiB RSS limit and one thread; the complete
comparison had a 300-second limit. The original guard and actual process-group
closure observations are preserved in the evidence.

The cases cover:

- Complete exported symbol/type sets for the three programs, and loader records.
- Executed ECHO and the genuine `SPOOPP64:` operand-count rejection.
- The original PACK/RCON inputs through fully hashed, read-only FDs 101–103,
  followed by same-PID execution of each Dragon binary.
- A small REAL64 read/arithmetic check and a complete typed-record LCM copy.
- Three route contracts, three white-tracking fixtures with 12/24/48 floors,
  complete typed-record comparisons, and invalid tolerance/cap/scope rejections.

Two loader differences were declared before execution and remain explicit in
the report: Dragon and white-tracking record system `libSystem.B.dylib` current
version 1359.0.0 instead of 1356.0.0. Its system path and compatibility version
are unchanged. No other loader or tested-result differences are allowed.
Symbol agreement is not an exhaustive argument-ABI test. These checks do not
establish POD, production train/initial/axial, transport, or complete physical
numerical equivalence. All physics qualification and engineering-execution
flags remain false.

The successor workflow keeps distinct steps: stage the candidate, compare it,
prepare new bindings, independently review the new Host sources and plan,
exercise the original guard controls and the Host's short probes, then admit
that Host. `a1b2a3_rebuilt_preflight.py` and `a1b2a3_rebuilt_host.py` own this
separate lineage. The Host admission receipt is
`validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/HOST_ADMISSION.json`;
its presence alone is insufficient—the read-only checks below must still pass.
The three Host probes passed in 23.884 seconds including preflight/resource checks,
and the receipt records `PASS_LOCAL_ENGINEERING_HOST_ADMISSION`. The original
positive, timeout and RSS guard controls also passed. Admission does not start
engineering work and does not authorize long transport.

The dated candidate, comparison and Host paths are one-use evidence locations
for this successor. Do not repeat `stage`, comparison `run`, preflight/Host
`prepare`, or Host `smoke` against them. Existing outputs are refused. A later
candidate needs a separately reviewed successor with new bindings and output
paths; deleting these directories to reuse their names would destroy evidence.

## Read-only successor checks

Run from the project root using the same pinned environment. These commands
validate existing evidence; they do not start Dragon, repeat short probes,
create execution claims, or write new admission receipts:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/compare_runtime.py verify
sh script/spot-env.sh python3 -B validation/axial_material/a1b2a3_rebuilt_preflight.py check \
  --manifest-sha256 c0075e482b0f9d12bda566b797167aecbd0fe60c1ac284710b6ea86d5e608e58
```

Comparison verification rechecks full SHA-256/current file identities, actual
commands, watchdogs, executed log markers, read-only FD proofs, logical XSM
records and the paired conclusions. It also probes process-group liveness with
signal zero; a live group or unavailable liveness observation fails closed.
Preflight checks the successor manifest against the declared SHA and its
predecessor, candidate and comparison evidence, without executing a stage.
Use the recorded expected SHA; hashing a changed manifest and supplying its
new hash is not a substitute for the sealed declaration.

Revalidate the saved independent Host admission receipt in memory using its
complete pins. Python preserves the large integer identity
fields without JSON-number rounding:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_rebuilt_host as host
receipt = host.pf.read_json(host.pf.stable_pin(host.BUNDLE / 'HOST_ADMISSION.json'))
result = host.final_admit(*(receipt[key] for key in
    ('plan_pin', 'review_pin', 'review_tools_pin', 'smoke_pin')))
if result['status'] != receipt['status']:
    raise RuntimeError('saved and current Host admission differ')
print(json.dumps({'status': result['status'],
                  'engineering_run_started': result['engineering_run_started']}))
PY
```

`final_admit` revalidates the saved review, input/runtime identities, comparison,
short probes and guard-control evidence. It does not call the execution entry.
Keep both predecessor and successor sealed sources and evidence while these
checks reference them. The build entry remains independent: future builds
still do not replace either bound runtime automatically.

## Bounded engineering trial, 2026-10-21

The separate `a1b2a3_bounded_engineering.py` entry preserves the admitted runtime,
scientific inputs and original guard classes. Its fixed stage limits are train
60 s, rank 20 s, white tracking 20 s, route construction 20 s, initialization
60 s and axial 20 s, with 300 s for the owning Host. The original 512 MiB sampled
own-child RSS limit, single thread and 128 MiB output limit remain in force;
the four Dragon stages also have fixed CPU limits. Full historical resource
scans occur at stage boundaries; live checks cover owner RSS/time, input/source
identities and owned output growth. Sampling does not prove an instantaneous
hard memory ceiling. Workload expiry retains the original five-second process
group cleanup grace, without extending the workload or retrying it.

The one actual trial completed train, rank, white tracking, route construction
and initialization, with full readbacks. Axial exited 1 in 0.386 s at the strict
FLU object-name check: the saved system links are `MACRO`/`AXTRACK`, but the axial
deck passes `MACROLIB3`/`TRACK_AX`. The macro mismatch was observed; the tracking
mismatch was identified by inspecting the saved links and source. No FLU2DR
iteration ran and `ax_current.xsm` does not exist. Overall status is
`STOPPED_NO_RETRY`, actual Host exit 2, total 30.142 s. No timeout or RSS failure
occurred. The largest sampled child RSS was 90.25 MiB; the two roughly 0.116 s
tools had no effective RSS sample, so their zero records are not zero memory.

The retained initialization and necessary inputs are in
`validation/artifacts/a1b2a3-bounded-engineering-20261021/context/`; its
`RESULT.json` binds every output and completed-stage readback. The separate
`validation/artifacts/a1b2a3-bounded-plan-20261021/` contains the fixed plan,
independent source review and actual tool receipts. `prepare` and `run` are
already consumed: do not delete or overwrite either directory to retry.
Only the following saved-evidence check is appropriate for these paths:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_bounded_engineering as host
plan = host.pf.stable_pin(host.PLAN_PATH)
result = host.pf.stable_pin(host.RESULT)
if plan['sha256'] != '14b4652fe673dd88d0052933b551e55796abb51c2c13cf7934fa87fbd966492b':
    raise RuntimeError('bounded plan changed')
if result['sha256'] != 'af5c475796991876a61680bcb5a5caabf93621982716d6295229333479d84476':
    raise RuntimeError('bounded result changed')
print(json.dumps(host.verify(plan, result)))
PY
```

`PASS_SAVED_BOUNDED_EVIDENCE` validates the saved outcome; its accompanying
`execution_status=STOPPED_NO_RETRY` still records the failed engineering chain.
It does not start native code or grant physics/AAA/ABA/online BOOT qualification.
The independently bound correction below unifies both aliases with the saved
initial system and adds a cross-stage name precheck. The original failed trial
and its successful five-stage outputs remain unchanged.

## Alias correction and initialization reuse, 2026-10-21

`a1b2a3_axial_alias.py` and its dedicated FD launcher only allow one axial stage.
`a1b2a3_axial_alias_contract.py` derives a new deck from the sealed predecessor:
four `MACROLIB3` identifiers become `MACRO`, and four `TRACK_AX` identifiers become
`AXTRACK`. All other bytes, numerical inputs and paths are unchanged. The new
648-byte deck is in `validation/artifacts/a1b2a3-axial-alias-plan-20261021/decks/`.
The checker compares the original SPOOPP64 operands, typed saved system links,
XSM declarations and FLU/SPOGBAL/SPOSTATE operands. It rejects partial corrections,
quoted imitations of calls, changed paths or numerical settings.

The plan binds ten successful predecessor files by full hashes, including the
original `initial_system.xsm`; execution copies and verifies them in a fresh
context. Neither initialization nor the other four completed stages is rerun.
The same checks apply before the FD launcher executes Dragon and during saved
evidence verification. The runtime and original Fortran checks remain intact.

The one actual axial trial hit the original 20 s wall budget. Its watchdog cap
after setup was 19.886092 s; observed child duration including stop was
19.998043 s, return −15 (SIGTERM), sampled peak RSS 181.984 MiB. The owning Host
took 34.339916 s with a peak of 160.953 MiB, below its 300 s/512 MiB limits.
CPU limit 20 s, single thread, 512 MiB sampled own-child RSS and 128 MiB output
limits were retained. The group is gone and cleanup recorded no error.
No retry or time extension occurred. Sampling is not proof of a hard
instantaneous memory ceiling.

The result is `STOPPED_NO_RETRY`, actual Host exit 2. `ax_current.xsm` was not
created and no terminal gate or scientific readback was accepted. The log no
longer contains the old name rejection, but it only records input through the
FLU call; it does not establish an iteration count or convergence. Previous
successful inputs remain valid. The new result and control directories are
one-use locations; do not delete them, rerun `prepare`/`run`, or resume the trial.

Recheck the saved outcome without native execution:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_axial_alias as host
plan = host.pf.stable_pin(host.PLAN_PATH)
result = host.pf.stable_pin(host.RESULT)
if plan['sha256'] != '005c4572af38d8e67f1bf3ed7d77fb9eeadefb564d2fef676ee68afeeaeee84b':
    raise RuntimeError('alias plan changed')
if result['sha256'] != 'abe6e78586be21259c262aeca5d52edf100cc304707479405ceedc4f76660d01':
    raise RuntimeError('alias result changed')
print(json.dumps(host.verify(plan, result)))
PY
```

`PASS_SAVED_ALIAS_EVIDENCE` confirms the saved timeout evidence and unchanged
inputs; `execution_status=STOPPED_NO_RETRY` remains the engineering outcome.
Twenty-seven new pure regressions, the full `spot-fast` suite and D4 saved-result
checks passed. No long transport or physics qualification was performed.

## Solver progress diagnostics, 2026-10-22

`progress_build.py` derives an independent diagnostic runtime from the original
source manifest. It inserts 26 calls into four solver sources and adds
`progress_logger.f90`; removing those calls recovers every original byte.
The logger only updates private diagnostic counters, writes a fixed record and
flushes unit 6. Mathematical statements, numerical inputs, convergence tests,
the 67 overlays and the link order are unchanged. A fresh source build is
required; the previously admitted runtime is preserved.

The deployed candidate is
`validation/artifacts/a1b2a3-axial-progress-runtime-20261022/`.
Its manifest, derived sources, complete build report and logs permit pure
verification after deleting the temporary build trees. Three runtime dylibs
match the previous build by SHA; fresh executable bytes differ, including
debug paths and signatures. Source-only insertion proof does not establish
complete numerical or physical equivalence.

These commands only check sources, tests or the saved candidate:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/progress_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_progress_build.py
sh script/spot-env.sh python3 -B runtime/a1b2a3/progress_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-progress-runtime-20261022
sh script/spot-env.sh python3 -B validation/axial_material/test_a1b2a3_axial_progress.py
```

For a fresh rebuild, `progress_build.py build` takes three distinct fresh paths:
`--export` for the source export, `--output` for compiler scratch (both absolute
and outside the checkout), and `--candidate` for the deployed artifact. It uses
the unchanged base builder with a bounded build deadline and runs no transport.
Building a candidate does not admit or launch it.

`a1b2a3_axial_progress.py` binds the candidate separately from the original
scientific bindings and reuses the ten successful initialization inputs.
`a1b2a3_axial_progress_readback.py` validates ordered, flushed native markers.
Markers are sampled at fixed iteration/group positions; counts are observed
lower bounds, and gaps are reported explicitly. The old uninstrumented log
cannot establish its internal stop point. Diagnostic progress never grants a
scientific checkpoint or convergence, and a failure during final validation
clears all scientific-success fields while preserving raw execution evidence.

The single 2026-10-22 trial saved 37 valid records. It reached `FLU2DR64`,
outer iteration 1 and inner iteration 25's completion marker. Only five inner
completion samples (1, 2, 3, 10, 25) were logged; 26–49 remain unsampled.
No inner-50 entry, outer completion, terminal gate or `ax_current.xsm` was
observed. This does not recover the previous uninstrumented trial's stop point.

The original 20 s stage/CPU, 300 s Host, single-thread, 512 MiB sampled RSS and
128 MiB output limits were retained. After setup, the watchdog wall cap was
19.882307 s. Observed child duration was 20.014213 s and stage duration was
20.136990 s, including monitoring and termination latency; this is not a strict
wall-clock ceiling of 20 s. Child peak sampled RSS was 183.484 MiB, Host peak
176.594 MiB, with no memory limit event. Host duration was 35.229529 s.
The child returned −15 after the wall-cap stop; Host exit was 2, status
`STOPPED_NO_RETRY`. No retry, extension or predecessor-stage rerun occurred.
Both the diagnostic plan and output directories are consumed one-use locations.

Recheck the saved evidence without running native code:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_axial_progress as host
plan = host.pf.stable_pin(host.PLAN_PATH)
result = host.pf.stable_pin(host.RESULT)
if plan['sha256'] != '7e99cc0f3f225311bd64a9e2543dead1e45763e84de0027439ccc6c2b6173e2f':
    raise RuntimeError('progress plan changed')
if result['sha256'] != 'fb80412d531cdcc52e86f29825a1d3ddca285c65839b47e1c4bc311737124f50':
    raise RuntimeError('progress result changed')
print(json.dumps(host.verify(plan, result)))
PY
```

`PASS_SAVED_PROGRESS_EVIDENCE` validates the saved stopped trial, progress
records and inputs. It preserves `execution_status=STOPPED_NO_RETRY` and
grants no scientific acceptance. The 24 new parser/Host/FD tests, seven new
build tests, full fast suite and D4 saved-result checks passed. No long
transport was started.

## Inner-iteration and residual diagnostics, 2026-10-22

`residual_build.py` creates a separate candidate from the original source
manifest. It inserts 37 complete CALL statements into four base sources and
adds `residual_logger.f90`. Removing those CALL blocks recovers every original
byte. Mathematical statements, 67 overlays, link order, inputs and convergence
criteria remain unchanged. The earlier progress runtime and evidence remain
sealed. The fresh build completed 117 commands in 107.0442 seconds; the retained
candidate includes its derived sources and logs and verifies without the
temporary build trees. This source proof is not a numerical-equivalence claim.

Every inner iteration now emits entry, sweep entry/exit, check entry, the
measured update norm, its actual PASS/CONTINUE branch and completion. The
8192-record cap covers all 740 inner iterations of the first outer loop; its
last slot is reserved for `TRACE_LIMIT`, which grants no convergence. Each
record is flushed and carries wall time relative to the first record, measured
by a logger-local `SYSTEM_CLOCK`. These timestamps are not CPU time or the
watchdog's authoritative duration.

The inner value is the solver's existing maximum normalized scalar-flux
update: for each active group, maximum absolute old/new difference over valid
regions divided by maximum absolute new flux, then maximum over groups.
`igbeg` is the check's first group; `igdeb` is the next iteration's first group
after any prefix satisfying the original inner criterion is skipped. It is not
an equation residual or coupled 2D/1D defect. The actual REAL32 threshold is
logged after conversion to REAL64; comparison remains strictly `<`.
Outer k-change and raw Picard flux-change diagnostics carry `iunk_eval` so an
unmeasured default zero cannot pass as an observation. The original terminal
conjunction still requires all three tolerances, strict inner success and at
least two outer iterations.

The independent Host and FD entry bind the same ten successful initialization
inputs and byte-identical alias-corrected deck. They retain the 20-second
stage wall/CPU, 300-second Host, single-thread, 512 MiB sampled RSS and 128 MiB
output limits, with one attempt and no predecessor-stage rerun. Readback checks
continuous inner numbering, phase ordering, finite values, exact thresholds,
branch consistency and nondecreasing timestamps. Diagnostics never grant a
scientific result by themselves.

Source, pure regression and saved-candidate checks:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/residual_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_residual_build.py
sh script/spot-env.sh python3 -B runtime/a1b2a3/residual_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-residual-runtime-20261022
sh script/spot-env.sh python3 -B validation/axial_material/test_a1b2a3_axial_residual.py
```

For another source build, use `residual_build.py build` with three distinct
fresh absolute paths: `--export`, `--output` (both outside the checkout) and
`--candidate`. Building does not admit or launch the solver. The dated runtime,
plan and trial locations below are single-use evidence, not replay destinations.

The single trial saved 286 complete records: inner iterations 1–38 completed,
all taking `INNER_CONTINUE`; iteration 39 reached `SWEEP_BEGIN`, without a
matching completion. Iteration 25's measured update norm was 0.8088286537404298;
iteration 38's was 0.4745036878554243, still about 9.49 million times the actual
threshold `5.000000058430487e-8`. The active-group start advanced from 32 at
iteration 25 to 56 at iteration 38 and 58 at iteration 39. This changing scope
and short observation cannot predict convergence time or final k. No outer
check, completed outer iteration, terminal pass or `ax_current.xsm` was observed.

The last logger timestamp was 17.843004 seconds after its first record. The
watchdog measured child duration 19.997543 seconds against a 19.882276-second
wall cap after setup; stage duration was 20.120317 seconds including stop
latency, and Host duration was 35.450210 seconds. Sampled child RSS peaked at
180.422 MiB and the Host's recorded peak was 187.547 MiB. The original wall cap
stopped the child with −15; Host exit 2 and `STOPPED_NO_RETRY` remain the final
execution status. There was no retry, extension, initialization rerun or long
transport. RSS monitoring remains a sampled stopping rule, not an instantaneous
hard memory ceiling.

The nine build tests and 28 parser/Host/FD tests passed, as did the full fast
suite and D4 saved-result checks. A compiled logger-only fixture exercised all
740 inner iterations in the first outer loop and the 8192-record trace cap;
it was not a transport solve. Recheck the saved stopped trial without native
execution:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_axial_residual as host
plan = host.pf.stable_pin(host.PLAN_PATH)
result = host.pf.stable_pin(host.RESULT)
if plan['sha256'] != 'e4db1393c24c43ec0fc5ad343cc9ea031fa5d100782ed79c70fcb8fa9c29d89d':
    raise RuntimeError('residual plan changed')
if result['sha256'] != '839455a27838ec91165e1b04b286d29e7da54bf9b09b08c8e6df7668ca296936':
    raise RuntimeError('residual result changed')
checked = host.verify(plan, result)
print(json.dumps({key: checked[key] for key in
    ('status', 'execution_status', 'completed_stages', 'native_started')}))
PY
```

`PASS_SAVED_RESIDUAL_EVIDENCE` checks the saved records, input identities and
diagnostic consistency; it preserves `execution_status=STOPPED_NO_RETRY` and
grants no scientific acceptance. The latest observations are summarized in
[INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md), alongside the unchanged
historical outcomes and the earlier backup's explicit scope.

## Grouped residual and region diagnostics, 2026-10-22

`grouped_build.py` derives a separate runtime with 41 input-only diagnostic
CALLs in four base sources and `grouped_logger.f90`. Erasing the added blocks
recovers the original bytes; the 67 overlays, mathematics and link order are
unchanged. The fresh build passed all 117 commands in 89.6964 seconds. Its
132-file candidate (15,412,246 bytes) includes the derived source and build
logs, and verifies after removing 150,070,242 bytes of temporary build/export
trees. Building does not run transport or grant numerical equivalence.

The phase stream retains `SPOT_RESIDUAL_V1` and its unchanged, pinned parser.
An independent `SPOT_GROUPED_V1` stream captures the original numerator and
denominator before the old flux is overwritten, the actual post-division
ratio, both extrema's region/index and old/new values, negative-value counts,
finite/zero-denominator checks and the actual acceleration branch. Each stream
has an 8192-record ceiling. Every active group participates in native capture
and maximum checks; outer-1 inner iterations 1, 25 and 38 print all active
groups, while other checks print the top three (lowest group wins a tie).
Readback recomputes each printed difference and ratio exactly, validates
KEYFLX and cross-checks the maximum against the original `INNER_CHECK`.
FULL samples also support independent reduction over every active group.
Truncation or invalid diagnostics never grant convergence or scientific success.

The complete synthetic logger-only run emits two 8192-record streams totaling
5,475,412 bytes and covers all 740 inner iterations of outer 1. The grouped
parser caps the combined log at 16 MiB; stripping the separate group records
preserves line numbers for the original phase parser and its 8 MiB cap. The
Host output cap remains 128 MiB. Eleven new builder tests, 26 parser/Host/FD
tests, the full fast suite, D4 saved-result checks and independent source
review passed. Pure checks and saved-candidate verification:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/grouped_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_grouped_build.py
sh script/spot-env.sh python3 -B runtime/a1b2a3/grouped_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-grouped-runtime-20261022
sh script/spot-env.sh python3 -B validation/axial_material/test_a1b2a3_axial_grouped.py
```

Another build uses `grouped_build.py build` with fresh `--export`, `--output`
(both outside the checkout) and `--candidate` paths. The dated candidate,
plan and output below are consumed evidence, not reusable execution targets.

The single bounded trial reused the exact ten original initialization inputs
and alias-corrected deck. It saved 285 phase records and 1205 group records,
completing inner 1–38 with FULL samples of 370, 339 and 315 active groups.
All first-38 measured norms, active-group transitions and inner states match
the preceding residual trial exactly; this does not prove full-field numerical
equivalence. This trial's final marker is only inner-39 `INNER_BEGIN`, at
17.851440 seconds relative to its first marker; no sweep entry was observed.
The preceding trial's later marker cannot be borrowed to extend this boundary.

At iteration 38, group 313 (1.380980968–1.410007000 eV) has the largest update:
1.252460302347841e-9 / 2.6395164766969123e-9 = 0.4745036878554243.
Both extrema are IR58 / scalar KEYFLX172: A1 cell 10, radial local region 2,
z=28.125–31.25 cm. The old value is 3.891976779044753e-9, so the point falls
32.18% relative to its old value; the original criterion divides by the new
value. Neighboring groups 312 and 314 also exceed 0.47. For group 313 alone,
iteration 25→38 reduces the numerator about 1070.55-fold and denominator
628.42-fold; the ratio decreases 41.30%. The numerator's argmax moves from
IR87 to IR58, so this is a group-norm comparison, not one point's trajectory.
The smallest denominator belongs to group 370 but its ratio is only 0.06933;
315 active groups are finite/nonzero, and 313 still fail the original tolerance.
Group 95 has denominator 0.02136 and ratio 0.40035, so low flux magnitude
does not explain every large update in the active spectrum.

The typed saved track has 384 regions (8 radial × 48 axial), NUNKNO1800 and
scalar KEYFLX(IR)=3IR−2. Region ordering is radial-major. The energy grid is
read from the actual macro and matches all three PACK macros. Current axial
`ACCE 3 0` gives NCPTM4/NCTOT3, and every observed check reports accel0/ZMU1.
INSB1 selects the vector source-update branch. These source facts do not
identify a particular scattering term as the cause of slow convergence.
With fixed rank 1, physical flux is a radial basis times an axial coefficient;
an extrema location can reflect the basis amplitude and is not evidence of a
material-specific physical hotspot. This remains a flux-update norm, not an
equation residual, coupled defect or qualified physical error.

The original 20-second stage wall/CPU, 300-second Host, single-thread and
512 MiB sampled RSS limits were retained. Watchdog wall cap after setup was
19.871173 seconds, child duration 19.987627 seconds and stage duration
20.121533 seconds including stop latency; Host duration was 36.469505 seconds.
Sampled child RSS peaked at 169.125 MiB; the Host's recorded peak was
185.531 MiB. The wall cap stopped the child with −15 and the Host exited 2.
`STOPPED_NO_RETRY`, empty completed/scientific fields and no `ax_current.xsm`
remain the outcome. There was no retry, extra time, initialization rerun or
long transport. Sampled RSS does not establish an instantaneous hard ceiling.

Recheck the saved outcome without native execution (compact output):

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_axial_grouped as host
plan = host.pf.stable_pin(host.PLAN_PATH)
result = host.pf.stable_pin(host.RESULT)
if plan['sha256'] != '04e1abd7324b72635407afb7be8d7b8b9ece7b3448370202d9411d567eb0c52a':
    raise RuntimeError('grouped plan changed')
if result['sha256'] != 'b42ca3d48ab8f0b3555a2b57229ceffce439aa4fb5bb8cab584a1ea9aca094eb':
    raise RuntimeError('grouped result changed')
checked = host.verify(plan, result)
print(json.dumps({key: checked[key] for key in
    ('status', 'execution_status', 'completed_stages', 'native_started')}))
PY
```

`PASS_SAVED_GROUPED_EVIDENCE` verifies the recorded diagnostics and identities
while preserving the stopped status. See [INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md)
for exact mapped extrema, same-group comparisons, the original result and
independent audit. The earlier supplemental backup excludes the later
residual, grouped and source-term profiles; its archived contents were not changed here.

## Source term and leakage diagnostics, 2026-10-22

`sourceterm_build.py` derives four base sources and the actual
`overlay/SPOT1P64.f90`, inserting 49 read-only CALLs. Erasing the complete
insertions recovers every original byte. The other 66 overlays, mathematical
statements and link order remain unchanged. The separate source logger
preserves the sealed phase/group protocols and their readers. All 117 build
commands passed in 88.3464 seconds; the candidate contains 133 files totaling
15,486,527 bytes. Building does not execute transport.

The new `SPOT_SOURCETERM_V1` stream observes the actual outer fission source,
pre/post-scatter RHS, SIGS-corrected door input, all three raw moments and their
signed rank-one projections. P0 donor records exclude self-scattering and give
lower/higher group-number totals and the three largest absolute contributions.
The real reduced angular operator supplies collision, within-group scattering,
radial action and axial face-current differences, using its actual angular
weights. Original coefficients, scalar flux and reconstruction discrepancies
are retained. Region IR58/floor10 is always sampled alongside a distinct
current argmax. Group 313 is observed every inner check; reference groups
95/312/314/370 are observed at outer-1 inner 1/25/38 while active.

The source cap is 16384 records; each old stream retains its 8192 cap.
A compiled logger-only fixture emits 11,512,312 bytes and covers all 740
first-outer core checks before eventual capping. Readback enforces 32 MiB
before reading the log; stripped grouped/phase streams retain their original
16/8 MiB limits. The Host output cap remains 128 MiB. Thirteen builder tests,
27 parser/Host/FD tests, full `spot-fast`, D4 saved checks and independent
source review passed. Pure source/candidate checks:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/sourceterm_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_sourceterm_build.py
sh script/spot-env.sh python3 -B runtime/a1b2a3/sourceterm_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-sourceterm-runtime-20261022
sh script/spot-env.sh python3 -B validation/axial_material/test_a1b2a3_axial_sourceterm.py
```

The dated plan and output have been consumed. Another build requires fresh
`--export`, `--output` and `--candidate` paths; another execution requires
a separately reviewed binding. Do not replay `prepare` or `run` into them.

The single trial reused all ten saved inputs and the exact alias-corrected
deck, without retraining or initialization. It completed inner 1–40 and
stopped during inner-41 sweep entry under the original 20-second wall/CPU,
512 MiB sampled child RSS, single-thread and 300-second Host limits. Peak
child RSS was 191.516 MiB; the child returned −15 and Host returned 2 with
`STOPPED_NO_RETRY`. Stage time 20.118751 seconds includes stop/monitor latency.
No retry, extension, final axial result or long transport occurred.

At group313/IR58 in iteration38, the raw P0 RHS is entirely intergroup
scattering, 3.6055168848e-9. It fell 32.82% from iteration37; the same point's
flux fell 32.18%. Donors311/312/310 supply 32.2864%/18.6937%/17.9635% of that
raw source. Local fission is zero, but its radial projection is nonzero and
fixed: −3.2752360674e-13, or 0.01991% of projected total source at iteration38.
The negative modal sign follows the basis sign. Actual B² is zero, so SIGS
adds no RHS correction; radial and axial operator actions remain nonzero.
Five selected groups' observed floor10 operator coefficients exactly match
independent typed saved-input projection and remain constant across their
observed iterations. All first-38 checks and 1129 overlapping grouped rows
match the preceding trial. These local source and equation observations do
not prove a unique physical cause, spectral convergence rate or global
physical balance. The original update criterion remains unchanged.

Revalidate saved evidence without native execution:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import json
import sys
sys.path.insert(0, 'validation/axial_material')
import a1b2a3_axial_sourceterm as host
plan = host.pf.stable_pin(host.PLAN_PATH)
result = host.pf.stable_pin(host.RESULT)
if plan['sha256'] != '4a91bc7077c68860e9419216fd071a9e2298b6f36b057b375a356bce04039ad6':
    raise RuntimeError('source-term plan changed')
if result['sha256'] != 'a022026a210e2a03301acf02f4b29d70ccb0fdd7fde91484c2b2047ff561b370':
    raise RuntimeError('source-term result changed')
checked = host.verify(plan, result)
print(json.dumps({key: checked[key] for key in
    ('status', 'execution_status', 'completed_stages', 'native_started')}))
PY
```

`PASS_SAVED_SOURCETERM_EVIDENCE` validates recorded evidence and preserves the
stopped execution status. The same [result document](../../INPUTS_AND_RESULTS.md)
contains signed source tables, donor contributions, leakage terms, observed
progress and preservation audit. The earlier supplemental backup excludes
this profile and remains unchanged.

## Donor-flow diagnostics, 2026-10-22

`donorflow_build.py` adds an independent fourth stream for groups 310, 311,
312 and 313 at IR58 / axial cell 10. It captures the actual previous-inner
flux multiplied by the fixed macroscopic scattering coefficient, post-sweep
flux, internal and external source splits, signed modal projections and the
original discrete operator terms. A predicted next contribution is confirmed
only by the following actual source capture. The initial flat P0 flux need
not lie in the rank-one basis; its fit error remains explicit.

The 57 inserted input-only CALLs can be erased to recover all five original
sources byte for byte. The preceding three-stream logger is an exact prefix.
All 117 build commands passed in 89.4063 seconds; the 133-file candidate is
15,527,336 bytes. Fourteen builder tests, 32 parser/Host/FD tests, the full fast
suite and saved D4 checks passed. Logger-only synthetic tests cover 740 first
outer-loop iterations, all four caps and frozen groups; the 27,329,986-byte
combined log remains below the unchanged 32 MiB cap. Independent angular
reductions retain their actual rounding differences as comparison records,
without claiming a tight unavailable error bound or scientific acceptance.

Read-only and software checks, without launching engineering transport:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/donorflow_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/donorflow_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-donorflow-runtime-20261022
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_donorflow_build.py
sh script/spot-env.sh python3 -B validation/axial_material/test_a1b2a3_axial_donorflow.py
```

The first `prepare` exited 1 / `REFUSED`: the actual fresh disk account was
2,151,278,207 bytes against the original strict 2,147,483,648-byte limit.
There is no duplicate-root or open-unlinked-file charge to remove. Copying
the ten successful inputs would add another 36,524,992 bytes. The failed
preparation receipt is preserved in
`validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/PREPARE_FIRST_TOOLS.json`.
That refused preparation produced no PLAN, SOURCE_REVIEW or engineering output
directory and did not consume the single axial attempt.

The user subsequently approved **2.125 GiB (2,281,701,376 bytes) for this
profile's disk working set only**. The revised resource contract preserves
the original accounting scope and all reservations; it does not change older
profiles. The 20-second wall/CPU, 512 MiB sampled RSS, 300-second Host,
single-thread, 128 MiB output and no-retry constraints remain unchanged.
The new plan is `28c8fb9cadfcfff15bb835d29fac892180266390f3ff67e740ed44f598c7b898`.
The full fast suite and 46 pure tests in independent source review passed
before the single trial.

The [saved result](../../validation/artifacts/a1b2a3-axial-donorflow-test-20261022/RESULT.json)
is `STOPPED_NO_RETRY`: 40 inner iterations completed, 720 donor-flow records
were saved, and inner 41 entered its sweep. The watchdog stopped the child at
its original wall budget; Host exit was 2 and child exit was -15. Stage time
was 20.119647 seconds including monitor/stop latency, observed own-child time
19.983893 seconds and Host time 36.640996 seconds. Sampled child RSS peaked at
193.125 MiB. Diagnostic parsing reported no error, cleanup reported no error,
and no final `ax_current.xsm` was produced. No retry or long transport ran.

All non-clock tokens of the preceding phase/group/source streams match the
source-term trial. At the same IR58 point, groups 311, 312 and 310 decrease
33.1271%, 33.4499% and 32.9259% from inner 37 to 38; their measured transfers
explain 70.0253% of group 313's local scattering-source decrease, leaving
29.9747% from other groups. External donors account for 81.1624% of group
310's own source decrease (led by 309/308/307), 47.9119% for group 311 (the
same three), and 28.9473% for group 312 (309/314/308). These are bounded
observations of numerical source propagation. Local shares and signed modal
projections do not establish a complete physical cause, convergence or
scientific acceptance.

To recheck the saved evidence without executing a native stage:

```sh
sh script/spot-env.sh python3 -B \
  validation/artifacts/a1b2a3-axial-donorflow-plan-20261022/VERIFY_SAVED_COMPACT.py
```

This helper runs the full read-only Host verifier with fixed PLAN and RESULT
hashes, and prints a compact receipt; it does not omit diagnostic checks.
A verification PASS preserves the stopped execution status. The dated
candidate, plan and output are evidence, not reusable execution destinations.
See [INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md) for the full analysis,
verification records and unchanged historical outcomes.

## Upstream diagnostics, 2026-10-22

`upstream_build.py` adds a fifth independent stream for 307/308/309 and their
nine scattering transfers to 310/311/312. It records each upstream group's
own source, old/new flux, internal network, 367 outside groups and operator
terms, separating raw and recipient-modal quantities. The preceding four
streams remain unchanged. The first 64 inner iterations are printed densely;
later observations are adjacent pairs every 16 iterations, with explicit gaps.
Only adjacent printed captures confirm next-to-actual propagation.

The 117-command build passed in 97.9275 seconds, producing 133 candidate files
(15,571,658 bytes). Sixteen build tests, 28 parser/Host/FD tests and the full
fast suite passed. The synthetic five-stream log is 31,088,005 bytes, below
the original 32 MiB limit; the fifth stream also has its own 4 MiB/4096-event
cap. These checks did not execute engineering transport.

The user approved a **profile-only 2.25 GiB disk allowance**, followed by a
new PLAN and independent source review. One axial trial reused the ten saved
inputs without rerunning initialization. It recorded 40 complete upstream
blocks (680 events), then ended `STOPPED_NO_RETRY` at the wall-time limit.
The watchdog observed 19.993251 seconds and a sampled peak of 189.40625 MiB;
the Host took 37.179085 seconds. No `ax_current.xsm`, final axial solution or
convergence claim was produced, and no diagnostic or cleanup error occurred.

All 3,077 non-time records from the preceding four streams matched the
donor-flow trial exactly. This supports comparison of the observed numerical
updates; it does not establish a complete physical cause or convergence.
The configured 20-second wall/CPU, 512 MiB sampled RSS, 300-second Host,
single-thread, 128 MiB output and no-retry limits remained unchanged. Sampled
RSS is not a proof of an instantaneous hard memory ceiling.

The complete read-only verifier returned `PASS_SAVED_UPSTREAM_EVIDENCE` with
execution status still `STOPPED_NO_RETRY`. To recheck the saved evidence from
the repository root, without executing a native stage:

```sh
sh script/spot-env.sh python3 -B \
  validation/artifacts/a1b2a3-axial-upstream-plan-20261022/VERIFY_SAVED_COMPACT.py
```

The helper runs the full pinned Host verifier and prints a compact receipt;
all diagnostic checks still run. Its PLAN and RESULT hashes are fixed, and
the full diagnostic remains in `RESULT.json`. The dated candidate, plan and
output are retained evidence, not reusable execution destinations.
See [INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md) for the coefficient
readback, upstream analysis and actual execution and verification receipts.

## Upstream306 diagnostics, 2026-10-22

`upstream306_build.py` adds a sixth diagnostic stream for the own sources and
flux updates of groups 304/305/306, nine transfers to 307/308/309, and twelve
feedback transfers from 310/311 into 304–309. Feedback is already included in
the 367-group external source and must not be added twice. Raw and recipient-modal
quantities remain separate. The preceding five streams are preserved, and
only adjacent printed observations confirm next-to-actual propagation.

The separate `a1b2a3_axial_upstream306.py` Host used the
`a1b2a3-axial-upstream306-{runtime,plan,test}-20261022` directories. The user
approved a **profile-only 2.375 GiB disk allowance**. The original 20-second
wall/CPU, 512 MiB sampled RSS, 300-second Host, single-thread, 128 MiB output,
32 MiB total log and one-attempt limits remained unchanged. Seventeen build
tests, 32 parser/Host/FD tests and the full fast suite passed; the 32 relevant
tests passed again after the budget change.

One trial reused the ten saved inputs without rerunning initialization. Its
[saved result](../../validation/artifacts/a1b2a3-axial-upstream306-test-20261022/RESULT.json)
is `STOPPED_NO_RETRY`: 32 complete upstream306 blocks (736 events) were saved,
and the last recorded sweep start was inner 33. The inner-32 scalar-flux
update norm was `0.6674221375815141`; this is not an equation residual or a
convergence result. The watchdog observed 19.982682 seconds and a sampled
RSS peak of 187.515625 MiB; the Host took 40.59605 seconds. No final
`ax_current.xsm` was produced. No retry or long transport ran, and sampled
RSS does not prove an instantaneous hard memory ceiling.

All 2,919 common non-clock records from the preceding five streams matched
the prior upstream trial exactly. The adjacent-step attribution for this
trial uses inner 31→32. These observations describe numerical source
propagation and feedback; they do not establish a unique physical cause or
scientific acceptance.

The complete saved verifier returned `PASS_SAVED_UPSTREAM306_EVIDENCE` while
preserving `STOPPED_NO_RETRY`. From the repository root, recheck the saved
evidence without executing a native stage:

```sh
sh script/spot-env.sh python3 -B \
  validation/artifacts/a1b2a3-axial-upstream306-plan-20261022/VERIFY_SAVED_COMPACT.py
```

The helper runs the full pinned Host verifier and prints compact stdout;
it retains all diagnostic checks and binds the exact saved PLAN and RESULT.
These dated runtime, plan and output paths are already used evidence, not
replay destinations. See [INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md)
for the actual analysis and execution receipts.

## Upstream303 diagnostics, 2026-10-22

`upstream303_build.py` adds a seventh diagnostic stream for groups 301/302/303,
their nine source transfers to 304/305/306, and six feedback transfers from
group 307 into 301–306. Feedback remains part of the 367-group external
source and is not added twice. The preceding six streams remain unchanged;
the actual group-307 flux witness comes from the fifth stream. Raw and modal
quantities remain separate, and unprinted intervals are not inferred.

The 117-command build passed in 90.862 seconds and produced 133 candidate
files totaling 15,711,261 bytes. Seventeen builder tests, 34 parser/Host/FD
tests and the full fast suite passed. The fast suite includes short native
component regressions. The 34 relevant tests passed again after the user
separately approved this profile's **2.375 GiB disk allowance** on 2026-10-23;
the preceding trial's permission was not inherited.

The only axial attempt reused the ten saved inputs without rerunning
initialization. Its [saved result](../../validation/artifacts/a1b2a3-axial-upstream303-test-20261022/RESULT.json)
is `STOPPED_NO_RETRY`: 40 complete blocks (920 events) were recorded before
the wall-time stop, with no final `ax_current.xsm` or convergence. The watchdog
observed 19.978169 seconds and a sampled peak of 188.171875 MiB; the saved Host
elapsed time is 39.341153 seconds. The configured 20-second wall/CPU, 512 MiB
sampled RSS, 300-second Host, single-thread, 128 MiB output, 32 MiB log and
one-attempt limits were unchanged. Sampling and termination add latency;
sampled RSS does not establish an instantaneous hard memory ceiling.

All 3,655 overlapping non-clock records from the preceding six streams match
the upstream306 trial exactly. That trial's adjacent-step attribution uses
inner 39→40 at IR58/floor10. Group-307 feedback is already contained in the
external source; the remaining-source change is a derived difference that
includes reduction rounding. These numerical observations do not establish
a unique physical cause, convergence time or scientific acceptance.

The original Host CLI saved the full 20,752,975-byte result, then exited **1**
with `metadata too large`: its generic metadata reader accepts less than
16 MiB. The original `run` and `verify` CLI readback still has this limit.
The failure and original result are retained without a retry or source edit.

The separate [saved-only recovery verifier](../../validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/VERIFY_SAVED_METADATA_RECOVERY.py)
returned `PASS_SAVED_UPSTREAM303_EVIDENCE_RECOVERY`; execution remains
`STOPPED_NO_RETRY`. Its exact-path/fullpin/SHA/length loader permits only this
sealed result under a 32 MiB bound. An AST comparison proves that this single
read point is the only change to the original verifier body; all other
metadata, source, input, output, diagnostic, process-group and resource checks
remain. It does not patch the original Host or preflight globals. Fourteen
focused tests passed, including a real JSON file just above 16 MiB that the
new bounded loader accepts and the unchanged default loader rejects.

The [actual recovery receipt](../../validation/artifacts/a1b2a3-axial-upstream303-plan-20261022/VERIFICATION.json)
records a complete saved-evidence check in 39.488086 seconds, with a sampled
Host peak of 343,900,160 bytes and no native stage. It also records the real
platform probe performed before all further process launches are prohibited.
The canonical verifier is retained in the control directory. Its identical
temporary execution copy is separately pinned and charged to the original
resource limits, while the repository import-dependency check stays intact.

From the repository root, the following command makes that temporary source
copy, computes all three full pins in Python, and performs only saved-evidence
verification. It removes its temporary copy after the check:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

root = Path.cwd().resolve()
control = root / 'validation/artifacts/a1b2a3-axial-upstream303-plan-20261022'
output = root / 'validation/artifacts/a1b2a3-axial-upstream303-test-20261022'
source = control / 'VERIFY_SAVED_METADATA_RECOVERY.py'

def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]

def pin(path):
    before = path.lstat()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            digest.update(block)
    assert identity(path.lstat()) == identity(before)
    return dict(path=str(path), sha256=digest.hexdigest(),
                size_bytes=before.st_size, identity=identity(before))

source_pin = pin(source)
assert source_pin['sha256'] == '40ecb8a9ded20f6ec59ecb7c7ad0601242555d0bea8e489b5355f52e9cce16a3'
with tempfile.TemporaryDirectory(prefix='spot-upstream303-saved-', dir='/private/tmp') as folder:
    copy = Path(folder) / 'verify-saved-metadata-recovery.py'
    shutil.copyfile(source, copy)
    subprocess.run([sys.executable, '-B', str(copy),
        '--plan-pin', json.dumps(pin(control / 'PLAN.json')),
        '--result-pin', json.dumps(pin(output / 'RESULT.json')),
        '--recovery-source-pin', json.dumps(source_pin)], check=True)
PY
```

From the repository root, these commands only inspect the source derivation
and the retained candidate:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream303_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream303_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream303-runtime-20261022
```

Candidate or saved-evidence verification does not grant scientific acceptance.
These dated runtime, plan and output directories are already used evidence;
do not replay preparation or execution into them. See
[INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md) for the analysis, original
CLI failure, recovery evidence and unchanged historical outcomes.

## Upstream300 diagnostics, 2026-10-23

`upstream300_build.py` adds an eighth diagnostic stream for the own sources
and flux updates of groups 298/299/300, nine transfers to 301/302/303 and
twelve feedback transfers from 304/305 into all six groups. Feedback is
already included in the 367-group external source and must not be added
twice. The actual feedback flux witnesses come from the preserved sixth
stream. Raw and recipient-modal quantities remain separate; only adjacent
printed observations confirm next-to-actual propagation.

The previous seven-stream logger is an exact byte prefix. Erasing the eight
new CALLs restores the preceding derived sources; erasing all 89 diagnostic
CALLs restores the five original mathematical sources. All 117 compiler
commands succeeded, but the original build CLI exited **1** during staging
because of a misspelled provenance variable. That failure is preserved.
After correcting only the new builder typo, a fresh stage reused the verified
compiled files without recompiling, and separate stage and candidate-verify
invocations each exited 0. The candidate contains 133 files totaling
15,804,090 bytes. Eighteen builder tests, 43 parser/Host/FD tests and the full
fast suite passed; the 43 relevant tests passed again after the budget change.
The fast suite includes short native component regressions, not this
engineering transport trial.

The new `a1b2a3_axial_upstream300.py` Host has its own
[prepared PLAN](../../validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/PLAN.json)
and `a1b2a3-axial-upstream300-{runtime,plan,test}-20261023` paths. The user
explicitly approved **2.5 GiB (2,684,354,560 bytes) for this profile's disk
working set only**. All original accounting roots and reservations remain.
The 20-second wall/CPU, 512 MiB sampled child RSS, 300-second Host, one-thread,
one-attempt/no-retry, 128 MiB output and 32 MiB total-log limits are unchanged.
The eighth stream also has its own 4 MiB/4096-event cap. These caps do not
promise that every stream can simultaneously exhaust its allowance.

Only this profile's fixed `RESULT.json` and the exact saved upstream303
result use a strict **less-than-32-MiB** reader. Both require full identity,
SHA, size, no-symlink and same-FD checks. The generic metadata reader remains
at less than 16 MiB, and the sealed upstream303 sources, result and original
CLI exit 1 remain unchanged. Its independent saved-only recovery exit 0 is
retained as predecessor evidence. The new PLAN and independent review must
bind this narrow result-reading policy explicitly.

The sole engineering trial reused the ten verified saved inputs without
repeating initialization. Its
[saved result](../../validation/artifacts/a1b2a3-axial-upstream300-test-20261023/RESULT.json)
is `STOPPED_NO_RETRY`: 39 complete upstream300 captures (897 events) were
recorded, and the last observed phase was inner 40 `SWEEP_BEGIN`. Inner 39's
scalar-flux update norm was `0.43944452656712574`, above the actual stored
threshold `5.000000058430487e-8`. This update norm is not an equation residual
or a physical-accuracy measure. No final `ax_current.xsm`, completed axial
solution or convergence was produced, and no retry or long transport ran.

The watchdog observed 19.974187 seconds and a sampled child RSS peak of
194.8125 MiB; Host elapsed time was 40.179458 seconds. The original CLI
returned **2**, saving and reading the 25,352,813-byte result normally under
its fixed-result bound. All 5,493 common non-clock records from the preceding
seven streams matched the earlier trial exactly. Diagnostic parsing reported
no error. Sampling and termination can add latency; sampled RSS is not an
instantaneous hard memory guarantee.

The [complete saved Host verification](../../validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/VERIFICATION.json)
returned `PASS_SAVED_UPSTREAM300_EVIDENCE` with actual exit 0 and execution
status still `STOPPED_NO_RETRY`. An independent
[saved-science review](../../validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/SCIENCE_REVIEW.json)
also exited 0. These checks validate observations and preserved numerical
relations; they grant no convergence, unique physical cause or scientific
qualification. The separate
[final preservation audit](../../validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/FINAL_INDEPENDENT_CHECK.json)
also returned 0: 6,127 protected identities, 3,739 targeted full hashes, 32
old trees and 148 backup metadata entries were unchanged; the old and current
native process groups and this Host's group were absent. It did not hash
the entire project or enlarge the existing backup.

To recheck the saved evidence without a native stage:

```sh
sh script/spot-env.sh python3 -B \
  validation/artifacts/a1b2a3-axial-upstream300-plan-20261023/VERIFY_SAVED_COMPACT.py
```

This fixed-PLAN/RESULT helper launches the complete pinned Host `verify` CLI
in a separate Python process. The child verifies all saved inputs, outputs
and diagnostic data; only stdout is shortened. The full diagnostic remains
in `RESULT.json`, and the receipt records the full child stdout's length and
SHA. This entry does not repeat the used engineering attempt.

From the repository root, these commands only inspect the source derivation
and retained candidate; they do not run engineering transport:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream300_build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream300_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream300-runtime-20261023
```

Candidate verification does not grant execution admission or scientific
acceptance. Preserve the dated paths; they are not replay destinations.
The [result document](../../INPUTS_AND_RESULTS.md) records the actual execution,
source-flow analysis and saved-verification outcomes separately.

## Upstream297 diagnostics, 2026-10-23

This profile adds the ninth independent stream, `SPOT_UPSTREAM297_V1`, for
the sources and old/new fluxes of groups 295/296/297, their nine transfers to
298/299/300 and twelve feedback transfers from 301/302 into all six groups.
Feedback is already included in the 367-group external-source partition and
must not be added again. Raw and recipient-modal quantities remain separate.
The preceding eight streams and readers are preserved. Sampling covers the
first 64 inner iterations, then adjacent pairs every 16 iterations; only
observed adjacent pairs confirm next-source propagation across iterations.

The user explicitly approved **2.5 GiB (2,684,354,560 bytes) for this profile's
disk working set only**. All accounting roots and reservations remain. The
20-second wall/CPU, 512 MiB sampled child RSS, 300-second Host, one-thread,
one-attempt/no-retry and 128 MiB output limits are unchanged. The total log
remains bounded by 32 MiB; the ninth stream separately has 4 MiB and
4096-event caps. Only three fixed RESULT paths use the strict
**less-than-32-MiB** reader: this profile's own result and the exact saved
upstream303 and upstream300 results. Each requires the expected path, size,
full identity and SHA with no-symlink/same-FD checks. The generic metadata
reader remains at less than 16 MiB. The 18 builder tests, 44 parser/Host/FD
tests, full fast suite and 44 post-budget tests passed; the fast suite
includes short native component regressions, separately from this trial.

The [PLAN](../../validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/PLAN.json)
reuses the ten verified saved inputs without repeating initialization. Its
sole engineering trial saved
[RESULT.json](../../validation/artifacts/a1b2a3-axial-upstream297-test-20261023/RESULT.json)
with `STOPPED_NO_RETRY`: 36 complete captures (828 events), and the last
observed phase at inner 37 `SWEEP_BEGIN`. Inner 36's scalar-flux update norm
was `0.5315153620121567`, above the actual threshold
`5.000000058430487e-8`. This norm is not an equation residual or a physical
accuracy measure. No final `ax_current.xsm`, completed axial solution or
convergence was produced. No retry or long transport ran.

The child ran for 19.977965667 s with sampled peak RSS 191.578125 MiB; the
Host took 42.105658834 s. All 5,635 common non-clock records from the
preceding eight streams matched exactly. Sampling and termination can add
latency; sampled RSS is not an instantaneous hard memory guarantee.

The [saved analysis](../../validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/UPSTREAM297_ANALYSIS.json.gz)
is retained as a 232,067-byte gzip file. Decompression yields the exact
1,367,540-byte original JSON with SHA256
`904ccea74205eda66c7fc84bd11709b1639eb1a8013f17e02ea8f655ccd5c631`.
The original plain derived copy was retired without changing the RESULT or
analysis values. At inner 36, `(|streaming| + |radial|) / |rhs|` is
approximately 23.43686%, 16.17397% and 9.07893% for groups 295, 296 and 297
in the same modal equation. These operator contributions are material;
these percentages are not global neutron-leakage fractions. The adjacent local attribution
covers 35→36 at IR58/floor10, keeps raw and modal coordinates separate, and
does not establish a global neutron balance, unique physical cause or
future convergence time.

The first complete saved Host recheck refused a 15,330-byte excess over the
unchanged 8 MiB source budget. Lossless compression of the derived analysis
removed that excess. Another invocation omitted `spot-env.sh` and was
refused by the environment gate; both actual refusals are retained.
The [complete saved Host verification](../../validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/VERIFICATION.json)
then returned `PASS_SAVED_UPSTREAM297_EVIDENCE` with actual exit 0 through
the correctly bound environment. No limit, frozen code, PLAN or RESULT was
changed, and the native trial was not rerun.

The [archived-science review](../../validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/SCIENCE_REVIEW_ARCHIVE.json)
also returned actual exit 0 and reproduced every original mathematical
conclusion from the exact decompressed analysis. Both checks retain
`STOPPED_NO_RETRY` and grant no convergence or physical qualification.
The archived-science generator has already written its output exclusively;
its saved receipt is the review entry, not a command to overwrite it.

The fixed saved-evidence entry is:

```sh
sh ${SPOT_ROOT}/script/spot-env.sh python3 -B \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/VERIFY_SAVED_COMPACT.py
```

This helper invokes the complete pinned Host `verify` CLI in a separate
Python process. All saved inputs, outputs and diagnostics are checked;
only stdout is shortened. It does not start a native stage or rerun the
trial. Its status remains subject to the unchanged resource and identity
gates. The used `prepare` and `run` paths are not replay destinations.

These absolute-path commands only check source derivation and the retained
candidate; they do not build or start a native stage:

```sh
sh ${SPOT_ROOT}/script/spot-env.sh python3 -B \
  ${SPOT_ROOT}/runtime/a1b2a3/upstream297_build.py check
sh ${SPOT_ROOT}/script/spot-env.sh python3 -B \
  ${SPOT_ROOT}/runtime/a1b2a3/upstream297_build.py verify \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream297-runtime-20261023
```

Candidate or saved-evidence verification does not grant scientific
acceptance. See [INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md) for the
scientific conclusions and the separate execution/verification outcomes.

## Upstream294 diagnostics: stopped before solver execution (2026-10-23)

The tenth stream is designed to observe 292/293/294, their nine transfers to
295/296/297 and twelve feedback edges from 298/299. All nine preceding
streams and the mathematical source are preserved after removal of logging
calls (105 total). The 18 builder tests, 47 reader/Host/FD tests, full fast
suite, synthetic checks and normal 117-command build passed. The verified
candidate has 133 files and 15,916,101 bytes; preparation and source review
also passed.

The user explicitly approved **2.625 GiB for this round's disk working set
only**. All original limits remain: 20-second axial wall/CPU, 512 MiB sampled
RSS, 300-second Host, one thread, one attempt, no retry, 128 MiB output,
32 MiB total log and 8 MiB source/control budget. The tenth stream keeps its
4 MiB/4096-event cap. The analysis writer is prepared to retain all fields
as bounded single-member gzip; this failed attempt produced no new scientific
analysis or observations.

The sole attempt saved
[RESULT.json](../../validation/artifacts/a1b2a3-axial-upstream294-test-20261023/RESULT.json)
as `STOPPED_NO_RETRY` after `/bin/ps` monitoring raised `PermissionError`.
The Python FD child (PID 22753) was created and then terminated with return
code −15. Its mandatory `FD_before_exec` receipt was absent; the sealed FD
code writes and fsyncs that receipt before its only solver `execve`.
Therefore the solver did not execute. The axial log is empty, all ten
streams have zero events, and no `ax_current.xsm` exists. No claim about
292–294 source propagation, convergence or physical accuracy follows.

The watchdog observed 0.286031 s, the stage 0.460788 s and the Host
23.559545 s. All ten copied inputs (36,524,992 bytes) and three original
read-only FD inputs retained their full hashes and identities. The child
PID/process group is absent. This dated plan was not retried; the separately
authorized attempt is recorded below. Upstream297 was the latest profile with
solver observations at this refusal. The subsequent upstream279 observation is recorded below.

A separate harmless Python-child preflight reproduced the RSS permission
failure in the default sandbox and successfully sampled 1504 KiB in an
explicitly permitted execution scope. Both children were reaped; this
isolated the monitoring permission issue without running the Host or Dragon
or retrying the attempt. The actual receipts are retained in
[RSS_PERMISSION_PREFLIGHT_TOOLS.json](../../validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/RSS_PERMISSION_PREFLIGHT_TOOLS.json).

The complete original Host saved verifier returned actual exit 0,
`PASS_SAVED_UPSTREAM294_EVIDENCE`, with execution still `STOPPED_NO_RETRY`,
`native_started=false` and no physical qualification. This PASS verifies
the failed execution evidence; it does not turn the attempt into a solver
success. The saved-evidence entry is read-only:

```sh
sh ${SPOT_ROOT}/script/spot-env.sh python3 -B \
  ${SPOT_ROOT}/validation/artifacts/a1b2a3-axial-upstream294-plan-20261023/VERIFY_SAVED_COMPACT.py
```

The helper executes the complete pinned Host verifier and shortens only
stdout. It does not run the solver. The dated plan/output paths are already
used and must not be replayed. See [INPUTS_AND_RESULTS.md](../../INPUTS_AND_RESULTS.md)
for the retained failure and unchanged preceding scientific conclusions.


## Upstream294 additional authorized attempt: stopped at FD validation (2026-10-23)

The user explicitly authorized one additional attempt while retaining the
original permission failure. Fresh `upstream294-permission` plan/output
paths reused the original upstream294 runtime and initialization. All
limits stayed unchanged: 2.625 GiB disk, 20-second axial wall/CPU,
512 MiB sampled RSS, 300-second Host, one thread, one attempt without retry,
128 MiB output, 32 MiB log and 8 MiB source/control budget.

The new same-Host harmless RSS probe passed, sampling **6816 KiB** and
reaping its own child before the execution claim. The original monitoring
permission failure was resolved for this attempt. However, the engineering
FD child (PID 33352) returned **1** before solver execution. Its 66-byte log
contains only `FD_REFUSED: OWNED_REGULAR_FILE_REQUIRED`: the newly declared
root-owned system `/bin/ps` support file is incompatible with the original
FD check requiring user-owned ordinary files. This is a new validation-code
compatibility failure, not a transport or convergence result.

The saved [RESULT.json](../../validation/artifacts/a1b2a3-axial-upstream294-permission-test-20261023/RESULT.json)
is **`STOPPED_NO_RETRY`** (78,894 bytes; SHA256
`40fa8a8177c32bf9589df9bbcda4f9dbde7498ab179859279c40a72af3debce4`).
The watchdog observed **0.800679 s** and **43.59375 MiB** sampled child RSS;
the stage lasted **0.956551 s** and the Host **23.077295 s**. The mandatory
`FD_before_exec` receipt and `ax_current.xsm` are absent, all ten diagnostic
streams have zero events, `scientific_readback` is null and
`cleanup_errors` is empty. The solver did not execute.

No dynamic source analysis, analysis gzip or scientific review was produced.
The existing static catalogue remains valid but does not establish dynamic
292–294 flux, nine supply-edge contributions or twelve feedback-edge
contributions. The added permission check's PASS is not scientific
acceptance. This additional authorization was consumed. A later explicit
authorization created a separate systemps trial, described below; these used
permission paths must not be replayed. Both failed records remain intact.

The complete saved-failure verifier returned 0. Recheck only the retained
failure with the following command; it does not execute transport:

```sh
sh script/spot-env.sh python3 -B validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/VERIFY_SAVED_COMPACT.py
```

At this failure closeout, the root-owned-tool repair was an unapplied candidate with 12 passing real
OS/FD tests and a passing offline stage check. That offline check explicitly
uses the historical parent PID as a fixture; it is not admission of a new
live parent. See the [repair evidence](../../validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023/repair/README.md).
The final independent preservation audit passed without changing the two
failed attempts or granting another run.


## Upstream294 systemps bounded observation (2026-10-23)

The user authorized one further attempt with the same limits and both failed
records retained. The separate `systemps` Host/FD bindings apply the tested
root-owned `/bin/ps` role check; ordinary input ownership, full SHA/current7,
read-only FD checks and the original watchdog remain unchanged. The existing
133-file runtime and ten initialization files were reused. The 47 profile
tests, full fast suite, candidate verification, new plan and source review
passed before this attempt. The original 2.625 GiB disk, 20-second axial,
512 MiB sampled RSS, 300-second Host, one-thread and no-retry limits remain.

The actual same-Host RSS probe sampled 6976 KiB and reaped its child. The
mandatory pre-exec receipt exists and Dragon recorded **37 complete inner
blocks / 851 new-stream events**, then entered inner 38 `SWEEP_BEGIN`.
The watchdog stopped its own process group after **19.966587 s**, with
**201.75 MiB** sampled child RSS; the Host took **42.830222 s**. The last
inner update norm is **0.5045893853**, above `5e-8`. The result remains
`STOPPED_NO_RETRY`, with no completed axial stage or `ax_current.xsm`.
All three actual process groups are absent. No long transport was started.

The original Host CLI exited **1 after saving RESULT**, because the file is
33,603,523 bytes, 49,091 bytes over its 32 MiB metadata gate. That original
failure is preserved. A saved-only recovery reader accepts only the exact
RESULT path, SHA and current7, verifies all original bytes through one
read-only FD, and removes only JSON whitespace outside strings. Its payload
is 18,065,923 bytes, below the unchanged 32 MiB limit; it does not overwrite
RESULT or change the live reader. Twelve focused reader tests passed.

The separate full saved verifier returned actual **0**, status
`PASS_SAVED_UPSTREAM294_SYSTEMPS_EVIDENCE_RECOVERY`. It reuses the original
verify code object and every original check, replacing only this exact
RESULT read in a separate globals dictionary. The first read-only check
was stopped by the process ban at Python's standard platform/uname query;
its source and true failure receipt are retained. The successful check
performed that real OS identity query before the complete process ban and
before project imports; no engineering child was started. This platform
probe is the explicit exception to the helper's original “no child” prose.
The original CLI exit 1 is not rewritten as a successful CLI execution.

The existing temporary execution copies can be checked again with:

```sh
sh script/spot-env.sh python3 -B /private/tmp/spot-axial-upstream294-systemps-20261023/VERIFY_SAVED_RECOVERY.py
```

If those temporary files have been removed, recreate only the two identical
copies from `validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/VERIFY_SAVED_RECOVERY.py`
and `validation/axial_material/a1b2a3_systemps_saved_result.py` in that temporary
directory. The verifier checks both canonical/copy hashes and explicitly
charges them. Do not run the used `RUN_ONCE.py`, Host `run` or FD entry again.
The saved verifier performs no new transport or scientific acceptance.

Source attribution and its independent checks are recorded in
[the same inputs/results document](../../INPUTS_AND_RESULTS.md).
Authoritative evidence: [RESULT](../../validation/artifacts/a1b2a3-axial-upstream294-systemps-test-20261023/RESULT.json),
[original run tools](../../validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/RUN_TOOLS.json),
[saved verification](../../validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/VERIFICATION.json).

The independent scientific recomputation and final preservation audit both
returned actual 0. The latter rehashed 4,494 protected files, retained all
6,922 protected identities and both failed trials, and checked the unchanged
backup boundary. Its conservative closing disk/source envelopes remain below
2.625 GiB/8 MiB with all original reserves. See
[science review](../../validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/SCIENCE_REVIEW.json)
and [final audit](../../validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023/FINAL_INDEPENDENT_CHECK.json).


## Upstream291 bounded observation (2026-10-23)

The new profile observes groups 289–291, nine transfers into 292–294 and twelve
feedback edges from 295/296 into all six groups. The original ten diagnostic
streams and numerical code remain unchanged. The independently built candidate
contains 133 files (16,028,509 bytes). Nineteen builder tests, 41 Host/reader tests,
synthetic numerical checks and the complete active fast suite passed.

The current source-only entry is:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream291_build.py check
```

The user approved **2.75 GiB for this profile only**. The original 20-second
wall/CPU, 512-MiB sampled RSS, 300-second Host, one-thread and one-attempt/no-retry
limits remain. Admission, the actual-scope RSS permission probe and independent
source review passed before the sole engineering attempt. All ten initialization
files were reused. There were 34 complete captures and 782 new events; the
watchdog stopped the child at the wall limit, with 190.421875 MiB sampled peak
RSS. Stage monitoring/cleanup elapsed 20.1277 seconds and Host elapsed 44.3073
seconds. The last phase was inner 35 sweep entry, after inner 34's update norm
`0.5905585724070497`, still above approximately `5e-8`.

The CLI returned **2**, the expected stopped-result status. Its complete compact
RESULT is 18,955,112 bytes, below the unchanged strict 32 MiB result gate; the
generic metadata gate remains 16 MiB. No final axial field or completed outer
iteration exists. Complete original `host.verify` and independent saved-science
review passed. The verifier ran without replacing its code, globals or loaders;
its 37.0611 seconds and 443.25 MiB sampled peak stayed within the Host limits.
The saved execution status remains `STOPPED_NO_RETRY` and physics is unqualified.

At IR58/floor10, actual inner 33→34 input flux decreases are 31.6959%, 32.6969%
and 33.6186% for 289/290/291. External supply explains 86.2878% of group 289's
RAW source decrease, principally from 288/287/286; internal supply explains
95.6105%/95.0205% for 290/291. Their nine edges explain 93.9011%/86.7095%/82.7985%
of the RAW source decreases in 292/293/294. Feedback from 295/296 is included
within external supply and explains 0.000182%–4.36948% across the six groups;
it is not counted twice. Common decrease starts at the third observed update,
not the first. These are local numerical-iteration observations, not a global
causal proof or physical-time decay. RAW and recipient-modal measures are kept
separate; see [the common results document](../../INPUTS_AND_RESULTS.md).

Authoritative records: [PLAN](../../validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/PLAN.json),
[RESULT](../../validation/artifacts/a1b2a3-axial-upstream291-test-20261023/RESULT.json),
[actual run tools](../../validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/RUN_TOOLS.json),
[complete saved verification](../../validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/VERIFICATION.json),
[independent science review](../../validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/SCIENCE_REVIEW.json)
and [final preservation audit](../../validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/FINAL_INDEPENDENT_CHECK.json).

To recheck saved evidence from the repository root, call the original verifier
and print only its status. This reads the pins sealed in the checked receipt;
it neither prepares nor runs an engineering stage and writes no evidence:

```sh
sh script/spot-env.sh python3 -B - <<'PY'
import hashlib, json, platform, sys
from pathlib import Path
platform.platform()  # Resolve actual OS identity before forbidding processes.
def forbid(event, args):
    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.system')) or event in {'os.fork', 'os.forkpty', 'os.posix_spawn'}:
        raise RuntimeError('saved verification forbids process execution')
sys.addaudithook(forbid)
sys.path.insert(0, str(Path('validation/axial_material').resolve()))
import a1b2a3_axial_upstream291 as host
raw = Path('validation/artifacts/a1b2a3-axial-upstream291-plan-20261023/VERIFICATION.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == 'e7c83638b518fb3b1aabb97cb82b91f48e8e323587da1b6473e8dc014c3dad2b'
receipt = json.loads(raw)
value = host.verify(receipt['plan_pin'], receipt['result_pin'])
print(json.dumps({k: value[k] for k in ('status', 'execution_status', 'native_started', 'physics_qualified')}))
PY
```

The archived `VERIFY_SAVED_COMPACT.py` records the original one-time resource
boundary and requires its redirected output to be empty. Do not replay that
wrapper or overwrite its receipt. The command above uses the original full
verifier without that output-file lifecycle. The used PLAN/claim cannot be
rerun; no extra attempt or long transport was performed.

## Upstream288 bounded observation (2026-10-23)

The twelfth stream observes 286/287/288, nine transfers into 289/290/291 and
twelve feedback edges from 292/293 into all six groups. The preceding eleven
streams remain byte-exact; all 7,335 common nonclock runtime records agree.
Erasing the eight added calls restores upstream291; erasing all 121 diagnostic
calls restores the original numerical sources.

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream288_build.py check
```

The candidate contains 133 files / 16,076,306 bytes. All 117 compile commands,
19 builder tests, 44 Host/reader tests and the complete fast suite passed.
The original ten initialization files and corrected deck were reused unchanged.
Only the round's disk allowance changed to 2.875 GiB; 20-second stage wall/CPU,
512 MiB sampled RSS, 300-second Host, one thread, one attempt, no retry, and all
metadata/output/source/control bounds remain unchanged.

The sole native attempt stopped at the wall cap: 32 complete blocks, 736 events,
no gaps, truncation, diagnostic errors or cleanup errors. Host time was 47.44 s;
last INNER_CHECK was 0.6674221376 and the last phase was inner-33 SWEEP_BEGIN.
There is no completed outer iteration or final axial solution. The original CLI
returned 2 and retained the complete 20,058,301-byte RESULT.

At inner 31→32, RAW local flux declined by 32.70%/33.33%/34.14%. External group
285 (then 284) dominates the change entering 286; within-triplet coupling
explains most of the 287/288 source decline. The nine transfers explain
85.25%/3.35%/0.12% of the RAW source change in 289/290/291. Feedback292/293
explains 0.00184%/0.35718%/3.21484% there and is already included in external
source totals. Modal and RAW coordinates have different denominators. Inner
iterations are not physical time, and this is a local observation, not proof
of a unique global cause or eventual convergence.

The complete original Host saved verification passed in 39.62 s (457.78125 MiB
sampled owner RSS), with its original functions and metadata bounds unchanged.
The independent saved science review also passed. Use the retained
[verification receipt](../../validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/VERIFICATION.json)
and [actual tool record](../../validation/artifacts/a1b2a3-axial-upstream288-plan-20261023/VERIFY_TOOLS.json)
to inspect its outcome. The one-use RUN_ONCE entry and receipt-producing helpers
must not be replayed against their used output paths. The gzip-backed science
and final-audit entries verify exact compressed and uncompressed source bytes;
the full science report is retained losslessly alongside its compact summary.
See [the common results document](../../INPUTS_AND_RESULTS.md) for all nine
transfers, twelve feedback terms, retained failures and scope limitations.

## Upstream285 bounded observation (2026-10-23)

The thirteenth stream observes 283/284/285, nine transfers into 286/287/288,
and twelve feedback edges from 289/290 into all six groups. The preceding
twelve logger streams retain their exact byte prefix; all 7,177 common nonclock
runtime records match. Erasing the eight added calls restores upstream288;
erasing all 129 diagnostic calls restores the original numerical sources.

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream285_build.py check
```

The candidate has 133 files / 16,124,096 bytes. All 117 compile commands,
19 builder tests, 52 Host/reader tests, thirteen-stream synthetic checks and
the complete fast suite passed. The original ten initialization files and
alias-corrected deck were reused. Only this round's disk cap was approved at
2.875 GiB; original 20-second stage wall/CPU, 512 MiB sampled RSS, 300-second
Host, one thread, one attempt/no retry and all original resource gates remain.
The new PLAN uses complete compact JSON with exclusive creation, fsync and
full identity/SHA checks; it retains all fields under the original 2 MiB
control bound. Earlier profiles and the shared metadata loader are unchanged.

The sole engineering attempt stopped at the wall cap: 28 complete blocks,
644 events, no gaps, truncation, diagnostic errors or cleanup errors. Child
budget was 19.8203 s; elapsed including cleanup was 19.9357 s; Host elapsed was
48.7294 s. Last INNER_CHECK was 0.7879378222241868 versus approximately 5e-8,
and the last phase was inner-29 SWEEP_BEGIN. There is no completed outer
iteration or final axial field. CLI exit 2 retained the complete
19,522,589-byte RESULT under the original strict 32 MiB gate.

At inner 27→28, RAW local flux declined by 37.43%/38.01%/38.15%. Group283's
two internal transfer coefficients are zero in all eight radial regions;
external282/281 account for 82.84%/16.94% of its RAW source decrease. Group284
has a 67.64% external share, while group285 has a 63.45% internal share.
The nine transfers account for 79.80%/32.68%/0.11% of the RAW source changes
in 286/287/288. Feedback289/290 accounts for 0.05444%/1.12418%/16.99177%
there, already within external source totals; feedback into288 is material.
290→283 is zero at IR58 in RAW space but has nonzero radial/MODAL coupling.
The first update of285 rises from 1 to 1.2577340159; the common downward
sequence begins at update2. These are local inner-iteration observations,
not physical time decay or proof of a unique global cause or convergence.

Independent saved science review passed. Its complete report is retained
losslessly beside its compact summary. The initial review passed numerical
checks but hit a 40 KiB presentation assertion; its failure and original
wrapper remain archived. A 48 KiB local presentation envelope accommodates
41,040 bytes without changing any scientific or engineering resource gate.
The complete original Host saved verification also passed, in 43.8704 s with
489.65625 MiB sampled owner RSS. No verifier function, global or loader was
replaced; STOPPED_NO_RETRY and all nonqualification flags remain.

Inspect the retained [verification receipt](../../validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/VERIFICATION.json),
[actual tool record](../../validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/VERIFY_TOOLS.json),
[independent science summary](../../validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/SCIENCE_REVIEW.json)
and [final preservation audit](../../validation/artifacts/a1b2a3-axial-upstream285-plan-20261023/FINAL_INDEPENDENT_CHECK.json).
The one-use RUN_ONCE and receipt-producing helpers must not be replayed
against their used paths. The final audit checks 7,586 prior identities,
5,125 complete SHA hashes, 51 old trees and the full original closing reserves;
this is a defined evidence scope, not a whole-project/large-backup byte audit.
All nine transfer and twelve feedback values are in the
[common results document](../../INPUTS_AND_RESULTS.md). No engineering retry or
long transport was performed.


## Upstream282 bounded observation (2026-10-23)

The fourteenth stream observes 280/281/282, nine transfers into 283/284/285,
and twelve feedback edges from 286/287 into all six groups. The preceding
thirteen streams retain their exact logger byte prefix; all 7,821 common
nonclock records match. Erasing the eight added calls restores upstream285;
erasing all 137 diagnostic calls restores the original numerical sources.

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/upstream282_build.py check
```

The candidate has 133 files / 16,188,323 bytes. All 117 compile commands,
19 builder tests, 58 Host/reader tests, fourteen-stream synthetic checks and
the complete fast suite passed. The original ten initialization files and
alias-corrected deck were reused. The current round alone received a 3 GiB
disk allowance. Original 20-second stage wall/CPU, 512 MiB sampled RSS,
300-second Host, one thread, one attempt/no retry and other caps remain.
Full PLAN validation, actual-scope monitoring preflight and independent
source admission passed before the sole engineering attempt.

The attempt stopped at the wall cap: 31 complete blocks, 713 events, no gaps,
truncation, trace caps, diagnostic errors or cleanup errors. Child budget was
19.8197443 s; elapsed including cleanup was 19.9499964 s; Host elapsed was
49.3273788 s. Last INNER_CHECK was 0.7060159953158722 versus approximately
5e-8; the last observed phase was inner32 SWEEP_BEGIN. No outer iteration or
final axial field completed. CLI exit 2 retained the complete 23,531,036-byte
RESULT under the original strict 32 MiB exact-result gate.

At inner30→31, RAW local flux declined by 32.08%/31.91%/31.89%. Group280 has
zero internal coupling from281/282 in all eight radial regions; external279
and278 account for 93.58% and6.05% of its RAW source decrease. Groups281/282
have internal shares of 99.48%/99.80% (64.94%/84.09% in MODAL space). The nine
transfers account for 99.71%/68.56%/18.77% of the RAW source decreases in
283/284/285. Feedback286/287 accounts for 0.14368%/0.77309%/18.27150% there,
already within external source totals. Group285 feedback is material.
280→285 has zero local RAW but nonzero MODAL coupling. All31 updates of the
three observed groups decline from the initial flat guess. These are local
inner-iteration observations, not physical time decay, unique global cause
or convergence. The final inner31 predictions lack a completed inner32 STATE.

Independent saved science review passed, with complete analysis and review
losslessly retained. The 42,839-byte local presentation package is under
48 KiB; scientific checks and engineering resource gates are unchanged.
The first two complete original Host saved checks (default and libc malloc
allocators) refused the original elapsed/RSS gate. Both failure receipts and
empty stdout files are retained; those combined refusals did not record an
exact peak. The new LEAN wrapper defers its duplicate plan/bindings load until
the full original return has been hashed and released. Actual function-origin
checks and complete original Host verification passed: 48.1460322 s and
506.78125 MiB peak, with the default Python allocator. Original functions,
code, globals, generic reader and every resource cap remain unchanged. No
derived verifier or streaming-comparison replacement was used. Both earlier
refusals were read-only checks, not engineering retries.

Inspect the [complete original Host verification](../../validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFICATION.json),
[actual tool return](../../validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/VERIFY_TOOLS.json)
and [final preservation/resource audit](../../validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/FINAL_INDEPENDENT_CHECK.json).
Final accounting includes both retained execution wrappers and preserves all
original reserves, including 128 KiB closing, 2 MiB control and 128 MiB output.

Inspect the [original result](../../validation/artifacts/a1b2a3-axial-upstream282-test-20261023/RESULT.json),
[analysis](../../validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/UPSTREAM282_ANALYSIS.json.gz)
and [independent science review](../../validation/artifacts/a1b2a3-axial-upstream282-plan-20261023/SCIENCE_REVIEW.json).
The one-use RUN_ONCE and receipt-producing helpers must not overwrite their
used paths. The preservation boundary comprises 7,847 immutable prior
identities, 5,374 complete hashes, 54 old trees, 23 old process groups, 148
backup metadata items and six small backup anchors. This is a defined scope,
not a whole-project or large-backup payload byte audit. All transfers,
feedback and limitations are in the [common results document](../../INPUTS_AND_RESULTS.md).
No engineering retry or long transport was performed.


## Upstream279 bounded observation (2026-10-23)

The fifteenth stream observes 277/278/279, nine feeds into 280/281/282 and
twelve feedback edges from 283/284 into all six groups. The original fourteen
logger streams retain their byte prefix; all 9,004 common nonclock records
match. The candidate has 133 files / 16,252,497 bytes. Its 117 compile commands,
19 builder tests, 68 Host/reader tests, synthetic checks and complete fast suite
passed. Ten original initialization inputs were reused; no initialization or
long transport was rerun.

The first entry failed before any execution claim, input copy or solver start
because the source-review tool receipt used incompatible wrapper field names.
Its original receipt and exit 1 remain preserved. After receipt correction and
explicit authorization for one additional entry, the sole actual engineering
run used the unchanged 20-second wall/CPU, 512 MiB RSS, 300-second Host,
one-thread limits and round-only 3.125 GiB disk allowance. That run exited 2,
STOPPED_NO_RETRY, at the wall cap: 30 complete blocks / 690 events, no gaps,
truncation or trace cap, about 19.9647 seconds child time, 220.59375 MiB sampled
RSS and 50.006 seconds Host time. INNER_CHECK30 was 0.7405127512975279 against
approximately 5e-8. The last phase is SWEEP_BEGIN31; no completed STATE31,
outer completion or final axial field exists. No engineering retry followed.

All thirty observed updates decrease the three groups' flux. Attribution uses
actual input29 to input30, the latter equal to update29, rather than output29
to output30. RAW local flux decreased 33.2861% / 33.0331% / 32.6298%; RAW
intergroup source decreased 32.9127% / 32.8828% / 32.6943%. Group277's RAW source
change is entirely external, led by 276 then 275; its MODAL external change is
led by 273. The internal RAW shares for 278/279 are 92.7631% / 99.8252%, versus
47.8850% / 76.8810% in MODAL space. Nine feeds account for 99.83397% / 0.25627% /
0.000993% of RAW source decreases in 280/281/282, versus 89.86206% / 32.01232% /
14.16080% of their MODAL changes. Each percentage uses its own coordinate's
recipient-source change. RAW zero coupling does not imply MODAL zero. All
twelve feedback edges have actual zero RAW and MODAL contributions and changes;
feedback remains a subset of external source, never an extra summand. Last-inner
next values are unconfirmed predictions. These are local fixed-coefficient
iteration observations, not convergence, physical-time decay or proof of a
unique global cause.

Saved analysis and independent reparsing/arithmetic review passed. Complete
analysis, scientific source and scientific report are retained losslessly;
the small summary only projects the complete report. All 35 input pins remain
in that full report. The original full Host verifier then refused all three
read-only configurations at its unchanged 512 MiB RSS gate: default allocator
524.390625 MiB, malloc 522.53125 MiB and standard GC 540.90625 MiB. Original
functions, code and namespaces were preserved; these checks launched no solver.
These are the original 2026-10-23 outcomes. The explicit memory repair below
subsequently passed full saved verification; original receipts stay unchanged.

Inspect the [actual result](../../validation/artifacts/a1b2a3-axial-upstream279-test-20261023/RESULT.json),
[analysis](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/UPSTREAM279_ANALYSIS.json.gz),
[independent summary](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SCIENCE_REVIEW.json)
and [complete scientific report](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/SCIENCE_REVIEW.full.json.gz).
The [default](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/VERIFY_INITIAL_FAILURE_TOOLS.json),
[malloc](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/VERIFY_MALLOC_FAILURE_TOOLS.json)
and [GC](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/VERIFY_GC_FAILURE_TOOLS.json)
refusals and the initial preclaim failure remain retained. Used run and
receipt-producing paths are not replay instructions. Full numerical tables
and limits are in the [results document](../../INPUTS_AND_RESULTS.md).
The separate [limited preservation check](../../validation/artifacts/a1b2a3-axial-upstream279-plan-20261023/PRESERVATION_CLOSURE.json)
is not a replacement for original final admission; its receipt defines its
specific coverage and outcome.

### Upstream279 saved-memory repair (2026-10-24)

The [repaired full check](../../validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/VERIFICATION.json)
exited 0: 482.28125 MiB, 57.61999 s, no transport. It derives 14 parsers to
release dead line buffers and releases the parsed diagnostic after exact
comparison. AST reversal preserves every original gate. Original functions
and globals remain unchanged; direct_original_verify_called is false.
Inspect the saved report and its VERIFY_TOOLS.json.xz; the sealed
MANIFEST.json binds canonical sources and real temporary execution copies.
The receipt-producing command is already used and is not a replay command.
Run the new pure regressions with:

    sh script/spot-env.sh python3 -B validation/axial_material/test_a1b2a3_saved_readback_liveness.py

No new convergence or final axial field is implied. The original oversized
81-inner refusal is retained; the current replacement entry is below.

### Upstream279 synthetic-memory repair (2026-10-24)

Run the complete bounded pure suite with:

    sh script/spot-env.sh python3 -B validation/axial_material/run_a1b2a3_synthetic_memory.py

All 89 tests passed in 31.95047 seconds: the full 81-inner case, the other
67 original tests, and 21 equivalence/refusal regressions. The original
81-inner input, four sampling assertions, all boundary sizes and original
mock targets are preserved. Its child peaked at 456.375 MiB; the conservative
parent-plus-child peak was 475.046875 MiB. Three sequential fresh Python
processes share one 300-second deadline, with 32 MiB reserved for the parent
and 480 MiB for the active child, preserving the aggregate 512 MiB ceiling.

Explicit fixture derivation releases dead parsed results after extracting
checks and retains all base-log transformations. The original source files,
saved engineering result and prior Host-repair bundle remain unchanged.
The [suite report](../../validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/SUITE.json)
and [actual tool return](../../validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/SUITE_TOOL_RETURN.json)
bind the successful run. Both same-process repair failures are retained.
The fast entry now calls this suite; the native-containing full fast suite
was not rerun. No transport or complete Host verification was started.
