# A1/B2/A3 source build

This is the source build entry for the specialized A1/B2/A3 runtime. It creates
new `Dragon`, `white_tracking`, and `make_route_contract` executables in a fresh
external directory. It never replaces the binaries bound by the current Host,
rewrites a historical seal, or grants the new binaries Host admission.

The [current validation entry table](../../validation/README.md#current-entry-points)
is the project-wide command index. For existing evidence, use the
[read-only successor checks](#read-only-successor-checks) or the
[latest saved progress verification](#solver-progress-diagnostics-2026-10-22).
The latter verifies a stopped diagnostic trial, not a completed axial solution.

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
