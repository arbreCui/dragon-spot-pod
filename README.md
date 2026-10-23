# SPOT: Synthesis Proper Orthogonal Decomposition

SPOT implements an iterative **2D/1D + POD neutron-transport method**: online
2D radial fixed-source transport, a reduced 1D axial solve, and axial-leakage
feedback. The target is a self-consistent, independently validated solution.
The current release target is one D4-A component case, not an IRENA full core.

项目输入、最终结果和精简保留范围见
[SPOT 输入与最终结果](INPUTS_AND_RESULTS.md)。该文档按实验主线汇总，
无需从逐次运行和清理记录中查找最终结论。
当前环境、快速测试、保存证据和 Host 只读核验入口统一列在
[验证入口表](validation/README.md#current-entry-points)。
最新277—279诊断复用十份初始化输入，在仅本轮批准的3.125 GiB磁盘额度及原20秒/512 MiB/300秒Host/单线程限制下，完成唯一一次实际工程短测：30个完整块、690条新记录，墙钟停止，采样峰值RSS 220.59375 MiB。首次入口在执行声明前因回执包装字段错误被拒；修复并获得用户额外授权后才启动这一次工程。19项构建测试、68项Host/读取器测试、完整快速回归、保存态分析和独立科学复核通过。状态仍为`STOPPED_NO_RETRY`，第30次范数0.7405127513未达约5e-8，末条为第31次`SWEEP_BEGIN`，没有轴向最终解。

实际29→30输入变化中，277的RAW源下降全部来自外部，主导为276、275；MODAL投影以273为首。九条供给合计解释280/281/282的RAW源下降99.83397%/0.25627%/0.000993%，对应MODAL为89.86206%/32.01232%/14.16080%；两者分母不同。十二条283/284反馈的实际RAW/MODAL贡献均为零。旧十四流9,004条共同非时钟记录一致。**10月24日修复后的完整保存态核验通过：482.28125 MiB、57.61999秒，保持原上限。** 显式派生入口只调整对象释放时机，原三次拒绝和两次修复拒绝均保留；没有重跑输运，科学结论不变。详见[结果文档](INPUTS_AND_RESULTS.md)及[本轮证据说明](runtime/a1b2a3/README.md#upstream279-bounded-observation-2026-10-23)。

10月24日，旧81轮合成测试的内存问题也已修复：原68项加21项相关回归全部通过，共31.95秒，父子进程峰值的保守合计475.05 MiB；原300秒/512 MiB上限及完整覆盖保持。当前纯测试入口为 `sh script/spot-env.sh python3 -B validation/axial_material/run_a1b2a3_synthetic_memory.py`，详见[同一份结果文档](INPUTS_AND_RESULTS.md#81轮合成测试内存修复2026-10-24)。未重跑输运。

Earlier axial-material progress record (2026-10-11):
[SPOT progress report](validation/axial_material/SPOT_CURRENT_PROGRESS_20261011_2250.txt).

**Validation in progress — not a validated production release.** The repaired
implementation has completed nine 12-cell coupled maps (and preserves a separate
old three-cell chain). The original convergence gate and final-output replay pass;
the independent CE k-accuracy comparison fails. Old maps 1–11 and their MET result
cannot validate the repaired scattering implementation.

The complete-chain replay PASS records the original verification. Following
the documented retention cleanup, some intermediate fields required by those
old manifests are retired. For current saved-result checks, use
`sh script/spot-env.sh make spot-evidence`; the
[D4 guide](validation/iterative/D4A_CORRECTED_QUICKSTART.md) separates this
supported entry from historical full-replay commands.

## Method

The [validation plan](SPOT_doc/validation_plan.md) defines a finite sequence of
error-isolation and accuracy/cost experiments. The [saved-evidence report](validation/d4_reference/d4a_evidence_report.md)
puts completed-map convergence, CE differences and total cost side by side;
inspect it with `sh script/spot-env.sh make spot-evidence` without compilation or transport.
The original execution history remains in the [D4 handoff](validation/iterative/d4a_final_validation_handoff.md).

For each energy group, form one volume-weighted radial POD basis from offline
snapshots and keep it fixed during the convergence study:

$$
W^{1/2}P_g=U_g\Sigma_g Z_g^T,\qquad
B_g=W^{-1/2}U_{g,1:r_g},\qquad M_g=B_g^TWB_g.
$$

The rank $r_g$ is the number of retained radial modes, a discretization order.
The implementation retains the full Gram matrix $M_g$; it does not assume
stored finite-precision basis vectors are exactly orthonormal.

Each outer step has three operations:

1. Reconstruct the current flux and solve the online radial fixed-source problems.
2. Assemble and solve the axial problem in the same fixed POD space.
3. Return the new modal flux, eigenvalue and signed axial leakage.

The validation iteration is direct Picard, $x^{m+1}=G(x^m)$ (`alpha=1`). There
is no fitted closure, empirical coupling coefficient, damping, clipping, flux
floor or added CMFD correction. Negative layer leakage means net inflow and
is retained. See the [concise derivation](SPOT_doc/rederivation.md) for the
equations and approximation boundaries. Historical acceleration experiments
are not the active D4-A validation method.

## Convergence contract

The three separate coupled defects must all satisfy the original gate:

$$
R_\rho\le 5\times10^{-7},\qquad
R_L\le 5\times10^{-7},\qquad
R_a\le 5\times10^{-7}.
$$

Here the code's $\rho=1/k$; $R_L$ is the relative leakage change and $R_a$
the volume/Gram-weighted relative modal-flux change. An inner solver reaching
its iteration cap without passing its terminal test is rejected. A completed
map (`CLOSED/n`) is not necessarily a fixed point (`VALID_MET`). Neither a
MET result nor passing software tests alone establishes physical accuracy.

## D4-A status

Status checked **2026-09-29: CLOSED/9 independently verified VALID_MET; complete final-output replay PASS, independent CE k comparison FAIL.**
The current case has 370 energy groups, 132 radial regions representing a 217-pin
symmetric assembly, twelve axial numerical cells across three 50 cm physical
zones, fixed rank 2, SN 8 and declared SCAT 3. The old three-cell chain is preserved
separately and must not be spliced into the fine-mesh chain.

| Requirement | Evidence / remaining work |
| --- | --- |
| Corrected scattering implementation | Source repair, clean build and short regression/readback checks passed. |
| New initial state | Three repaired radial responses completed; CLOSED/0 admitted. |
| Online radial–axial coupling | Nine 12-cell maps independently replayed; CLOSED/9 is the first **VALID_MET**. |
| Coupled convergence | Map-9 defects are `2.91194e-8 / 2.98318e-7 / 3.64179e-7`; all satisfy the unchanged `5e-7` AND gate. Rrho increased but still passes; leakage/flux defects decreased 72.22%/59.76%. |
| Final outputs | Saved CLOSED/9 k and normalized nu-fission outputs sealed; full nine-map lineage/output replay PASS. No new transport solve. |
| Independent accuracy | CLOSED/9 differs from existing CE by −1095.56180 pcm, outside the unchanged 558.65111 pcm allowance. Same-state leakage excess +1.49629 percentage points; pin-zone nu-fission max/RMS differences 2.04726%/0.90509%, descriptive only. |
| Reproducible delivery | Real map-1 standalone copy/replay verified; complete release assets not yet published. |

In the preserved old three-cell chain, map 2 defects are `Rrho=1.12978e-5`, `Rleak=6.54934e-4`,
`Ra=5.83029e-5`: decreases of 79.2%, 86.3% and 74.6% from map 1, but all remain
above the gate. Map 2 completed in 5 h 3 min, within its approved caps.
No retry or map 3 occurred; the completed-run monitor is paused.

Saved-state diagnostics on repaired map 1 find source-normalized axial leakage
8.992% versus the existing CE reference's 6.230%; pin/floor production shape
differences have also been reported. These are **NOT_MET diagnostics**, not a
mesh-error decomposition or accuracy PASS. After an initial 90 s six-cell
timeout, a separately authorized fresh six-cell solve completed in **97.35 s**,
within its 300 s cap. With the same frozen radial response, the 3-to-6-cell
physical reactivity shift is **+784.49 pcm**. A subsequently authorized 12-cell
solve completed in **351.97 s**; the 6-to-12 shift is **+156.82 pcm**, about
20% of the preceding increment. Grid sensitivity is material and decreasing
in this study, but a mesh-error bound remains unproven; coupled convergence was subsequently established for the 12-cell route below.
The independent checker's old-reference axial storage-size coupling has now
been fixed in source, with 49 synthetic cases and unchanged real map-1/2
replays. It is now copied into a separately sealed 12-cell runtime; the old
runtime is unchanged. The 12-cell seed package was
prepared and checked without transport (4.07 s). The user subsequently approved
one three-plane radial refresh, started at **17:00:55 Asia/Shanghai on Sep 25**:
32400 s radial cap, followed by a shared 60 s sealing/check phase; no retry or
next Picard map. It completed at **19:11:05**: radial 7807.36 s and postprocessing
3.12 s. All 29 result entries and 15 inputs verify, and independent B2I/B2J
replay produces byte-identical logs and outputs. A genuine fine-mesh CLOSED/0
is now available. Its runtime/bootstrap pair passes transport-free preflight;
cross-mesh inputs are rejected before execution. The user separately approved
one complete fine-mesh map: it started at **21:27:52**, with a total deadline
of **Sep 26 06:39:52**, radial/axial caps of 32400/600 s and 120 s reserved for
checks. It completed at **Sep 26 01:54:13** in **4 h 26 min**, with
`k64=1.2839459587336686` and defects `2.04333e-3 / 1.13691e-1 / 7.19513e-3`.
All three remain above `5e-7`; independent checker/gate replay is byte-identical
and all original manifests verify. Saved-state pin-zone/current diagnostics
are reported, not final accuracy acceptance. The user subsequently approved
exactly one second fine-mesh map with the same 32400/600/120 s caps. It started
at **Sep 26 02:27:05 Asia/Shanghai**, with total deadline **11:39:05**;
CLOSED/2 completed at **06:32:28** in **4 h 5 min**, with k64=1.2850014862263228
and defects `6.39763e-4 / 1.49518e-2 / 1.76808e-3`. Independent checker/gate
replay is byte-identical and all checked manifests remain unchanged. The
managed session exited normally; final OS process-tree verification is limited
by denied process-inspection permission, and the monitor remains paused.
The user subsequently approved exactly one third map with the same caps. It
started at **Sep 26 20:01:50**, with total deadline **Sep 27 05:13:50**. The
CLOSED/3 completed at **Sep 27 00:11:03** in **4 h 9 min**, with
`k64=1.2846693106401121` and defects `2.01221e-4 / 1.84426e-3 / 5.72090e-4`.
All three remain above `5e-7`. Independent checker/gate replay is byte-identical,
all checked manifests pass, and the three-map lineage replays. Final acceptance
correctly refuses NOT_MET. Known tracked process IDs/groups are absent and a
complete process census contained no Dragon at that completed-run checkpoint.
The user then explicitly approved one fourth map: it started at **Sep 27
01:08:47 Asia/Shanghai**, with the same 32400/600/120 s caps and total deadline
**10:20:47**. It completed at **05:13:37**, in **4 h 4 min 50 s**, with
`k64=1.2847632870991244` and defects `5.69383e-5 / 3.72527e-4 / 1.84938e-4`.
CLOSED/4 is independently verified NOT_MET: all checked manifests pass,
checker/gate replay is byte-identical and the four-map lineage replays.
The user then separately approved one fifth map with the same caps. It ran at
**Sep 27 16:55:29–21:01:11 Asia/Shanghai**, taking **4 h 5 min 42 s**.
CLOSED/5 is independently verified NOT_MET, with `k64=1.2847435747721441`
and defects `1.19426e-5 / 5.49844e-5 / 6.04892e-5`. Five-map lineage,
sealed-input checks and byte-identical checker/gate replays pass. All defects
remain above `5e-7`. The user separately approved one sixth map with the same
32400/600/120 s caps. It started at **Sep 27 22:57:58 Asia/Shanghai**, with total
deadline **Sep 28 08:09:58**. It completed at **Sep 28 03:00:54** in
**4 h 2 min 56 s**, with `k64=1.2847427149054287` and defects
`5.20953e-7 / 1.63844e-5 / 1.96005e-5`. CLOSED/6 is independently verified
NOT_MET; all checked manifests and six-map lineage pass, and checker/gate
replays are byte-identical. That attempt did not retry or automatically start map 7.
The user subsequently approved exactly one seventh map with the same
32400/600/120 s caps. It started at **Sep 28 03:43:21 Asia/Shanghai**, with total
deadline **12:55:21**. It completed at **07:53:17** in **4 h 9 min 56 s**, with
`k64=1.2847437189313020` and defects `6.08292e-7 / 2.90850e-6 / 5.46714e-6`.
CLOSED/7 is independently verified NOT_MET; sealed inputs, seven-map lineage
and byte-identical checker/gate replay pass. That run stopped without a retry or
automatic eighth map. Leakage and flux defects decrease, but Rrho increases;
this is neither monotone three-defect convergence nor final accuracy acceptance.
The user then separately approved map 8 with the same 32400/600/120 s caps.
It started **Sep 28 14:56:15 Asia/Shanghai**, with total deadline **Sep 29 00:08:15**.
It completed at **Sep 28 19:02:56** in **4 h 6 min 41 s**, with
`k64=1.2847437095912226` and defects `5.65871e-9 / 1.07395e-6 / 9.04997e-7`.
CLOSED/8 is independently verified NOT_MET: eight-map lineage, input checks
and byte-identical checker/gate replay pass. That attempt stopped without retry
or automatic continuation. The user subsequently approved one ninth map with
the same 32400/600/120 s caps. It started **Sep 28 21:23:56 Asia/Shanghai**;
the total deadline was **Sep 29 06:35:56**. It completed at **Sep 29 01:33:41**
in **4 h 9 min 45 s**, with `k64=1.2847437576547476`. CLOSED/9 is independently
verified VALID_MET. All nine map lineages, sealed inputs and byte-identical
checker/gate replays pass. Subsequently authorized saved-output extraction and
complete final replay pass; the existing CE k criterion fails. Monitoring is paused;
no retry or automatic tenth map is authorized.
The runtime, rank, closure, alpha=1 and thresholds remain unchanged. See the
[final output and CE comparison](validation/iterative/d4a_mesh12_map9_final_comparison_result.md),
[fine-mesh map-9 result](validation/iterative/d4a_scattering_mesh12_picard_map9_result.md),
[fine-mesh map-8 result](validation/iterative/d4a_scattering_mesh12_picard_map8_result.md),
[fine-mesh map-7 result](validation/iterative/d4a_scattering_mesh12_picard_map7_result.md),
[fine-mesh map-6 result](validation/iterative/d4a_scattering_mesh12_picard_map6_result.md),
[fine-mesh map-5 result](validation/iterative/d4a_scattering_mesh12_picard_map5_result.md),
[fine-mesh map-4 result](validation/iterative/d4a_scattering_mesh12_picard_map4_result.md),
[fine-mesh map-3 result](validation/iterative/d4a_scattering_mesh12_picard_map3_result.md),
[fine-mesh map-2 result](validation/iterative/d4a_scattering_mesh12_picard_map2_result.md),
[fine-mesh map-1 result](validation/iterative/d4a_scattering_mesh12_picard_map1_result.md) and
[bootstrap result](validation/iterative/d4a_scattering_mesh12_bootstrap_result.md).
No physical closure changed; see the
[mesh-attempt result](validation/iterative/d4a_scattering_axial_mesh_result.md).

Read the [repaired map-2 result](validation/iterative/d4a_scattering_picard_map2_result.md),
[D4 execution history](validation/iterative/d4a_final_validation_handoff.md), and
[acceptance matrix](validation/iterative/d4a_corrected_acceptance_matrix.md).
Nu-fission fractions are not absolute thermal power. Mesh/rank accuracy,
multi-assembly coupling and IRENA full-core validation remain unestablished.

## Build and use

Use the [current validation entry table](validation/README.md#current-entry-points)
to choose between saved-evidence checks and short execution tests.
For the restored macOS workspace, use the project environment entry point.
It selects Python 3.12 and GNU Fortran 15.2 from the sibling `_tools` directory
(override its location with `SPOT_TOOLS_ROOT`), keeps caches local, and uses
one thread for the software tests:

```sh
sh script/spot-env.sh python3 -B script/check_spot_environment.py
sh script/spot-env.sh make spot-fast
```

The environment check imports NumPy/SciPy/h5py/OpenMC, compiles and runs a
tiny Fortran program, checks Dragon with an ECHO-only deck, and creates a
synthetic route contract. It performs no transport solve. `spot-fast` uses
temporary working directories for Python regressions and short compiled/native
component tests; it is not a read-only command. Python 3.10 or
newer is required by these tests. The recovered Python environment is suitable
for software regression; it does not certify the pinned historical numerical
replay environment.

The current A1/B2/A3 source-built successor uses the
[2026-10-21 rebuilt binding](validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json)
and the separate [rebuilt Host entry](validation/axial_material/a1b2a3_rebuilt_host.py).
See the [dedicated runtime guide](runtime/a1b2a3/README.md) for its complete
source build, candidate staging, independent Host admission and read-only checks.
Building or staging a candidate does not replace the predecessor runtime or
grant the successor Host admission.

The deployed candidate passed
[19 paired runtime comparisons](validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/runtime_comparison/COMPARISON.json)
(38 bounded child executions). These cover exported symbol/type sets, loader
records, actual module registration, the original PACK/RCON inputs through
read-only descriptors 101/102/103, a small REAL64/LCM persistence check, and
complete route/white records with rejection controls. Only the declared system
SDK current-version difference is permitted. This is limited interface and
fixed-input compatibility, not proof of complete physical numerical equivalence
or of the production train/initial/axial stages. The successor's separate
[Host admission](validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/HOST_ADMISSION.json)
and [three short probes](validation/artifacts/a1b2a3-rebuilt-host-admission-20261021/SMOKE_RESULT.json)
have also passed. Read-only revalidation remains required before any later use;
admission does not start engineering work.

The [read-only successor checks](runtime/a1b2a3/README.md#read-only-successor-checks)
give the exact comparison, sealed-binding and saved Host-admission commands.
They verify full hashes, current filesystem identities, ordered input
roles and saved bounded-execution evidence. They do not create an execution
claim or start engineering stages. The dated candidate/comparison paths are
already used evidence locations; do not delete them to repeat preparation or
comparison. The prepared decks retain 48 cells, SN32, rank 1 and the original
tolerances. Both `validation/artifacts/a1b2a3-engineering-next-local` and
`validation/artifacts/a1b2a3-engineering-rebuilt-next-local` remain absent.

A subsequent, separately bounded engineering trial used
[its own plan](validation/artifacts/a1b2a3-bounded-plan-20261021/PLAN.json) and
[output directory](validation/artifacts/a1b2a3-bounded-engineering-20261021/RESULT.json).
Train, rank, white tracking, route construction and initialization passed,
including complete scientific readback. Axial exited 1 before iteration because
the initialization stored `MACRO`/`AXTRACK` while the axial deck uses
`MACROLIB3`/`TRACK_AX`. The overall result is `STOPPED_NO_RETRY`; no axial output
or full coupled solution was produced. The run took 30.142 seconds under a
300-second total limit, 20/60-second stage limits and the original 512 MiB
sampled RSS guard. No cap was relaxed and no retry or long transport was started.
See [inputs and results](INPUTS_AND_RESULTS.md) and the
[runtime guide](runtime/a1b2a3/README.md) for the retained initial state,
limitations and read-only verification. The dated trial directory cannot be
reused; any correction requires a new binding and must preserve this failure.

The [alias-corrected successor](validation/artifacts/a1b2a3-axial-alias-plan-20261021/PLAN.json)
now changes only eight identifier tokens and checks the initial producer, saved
system links and all three axial consumers before execution. It reuses verified
copies of the ten successful inputs without rerunning the first five stages.
Its one axial trial reached the original 20-second wall budget: actual child
time 19.998 s, SIGTERM return −15, sampled peak RSS 181.984 MiB under the unchanged
512 MiB rule. The [saved result](validation/artifacts/a1b2a3-axial-alias-test-20261021/RESULT.json)
remains `STOPPED_NO_RETRY`; no axial result file or terminal convergence evidence
was produced. No retry, added time or long transport was started. The guide
provides read-only verification of this outcome; the new output path is also
consumed and must not be reused.

The 2026-10-22 [progress diagnostic trial](validation/artifacts/a1b2a3-axial-progress-test-20261022/RESULT.json)
reused the same initialization and deck with an independently built runtime
that only adds flushed progress calls. Its 37 native markers reached
`FLU2DR64`, outer iteration 1 and inner iteration 25's completion boundary.
Iterations 26–49 are unsampled; no inner-50 entry or outer completion was
observed. The unchanged 20 s budget triggered termination: observed child
duration 20.014 s including stop latency, sampled peak RSS 183.484 MiB.
The result remains `STOPPED_NO_RETRY`, without an axial final solution.
Thirty-one new pure tests and the full fast suite passed. No retry or long
transport was started. See [the updated report](INPUTS_AND_RESULTS.md) and
[runtime guide](runtime/a1b2a3/README.md) for limits and read-only verification.

The subsequent [continuous residual diagnostic](validation/artifacts/a1b2a3-axial-residual-test-20261022/RESULT.json)
reused those inputs under the same limits. Its 286 records show inner iterations
1–38 completing and iteration 39 entering its sweep before the wall-cap stop.
The actual inner flux-update norm at iteration 38 was 0.4745036879, about
9.49 million times the original tolerance. No outer iteration or final axial
solution completed; the result remains `STOPPED_NO_RETRY`. The 37 new pure
tests, full fast suite and saved-evidence verification passed. See the
[residual guide](runtime/a1b2a3/README.md#inner-iteration-and-residual-diagnostics-2026-10-22)
for the quantity's meaning and read-only checks. No retry or long transport
was started.

The preceding [grouped diagnostic](validation/artifacts/a1b2a3-axial-grouped-test-20261022/RESULT.json)
resolves that value to group 313 (1.381–1.410 eV): its maximum update is
1.2524603023e-9 divided by maximum new flux 2.6395164767e-9, both at
A1 axial cell 10/radial region 2. The same group's absolute update and flux
scale both fell strongly since iteration 25, while their ratio remains large;
neighboring groups also exceed 0.47. This is not a zero-denominator error or
proof of a local physical hotspot. All 38 measured norms match the preceding
trial exactly. The unchanged wall cap stopped this trial at inner-39 entry,
without a sweep-entry marker or final axial solution. The 37 new pure tests,
full fast suite and saved-result verification passed. See the
[grouped guide](runtime/a1b2a3/README.md#grouped-residual-and-region-diagnostics-2026-10-22)
and [same result document](INPUTS_AND_RESULTS.md) for evidence and limitations.
No retry, extended budget or long transport was started.

The preceding [source-term diagnostic](validation/artifacts/a1b2a3-axial-sourceterm-test-20261022/RESULT.json)
reuses initialization and completes inner iterations 1–40 within the original
20-second trial, then stops during inner 41. At group 313 / A1 cell 10,
the iteration-38 local scattering source falls 32.82% from iteration 37,
while flux falls 32.18%. The fixed projected fission source contributes about
0.0199% of that iteration's projected total source; measured B² is zero, so
the SIGS RHS correction is zero. Radial and axial leakage actions are recorded
separately in the actual reduced angular equation. The original operator
coefficients and all overlapping first-38 observations match saved evidence.
These observations locate the changing source without establishing a unique
physical cause or a convergence-time estimate. Forty new pure tests, the full
fast suite and saved-evidence verification pass; execution remains
`STOPPED_NO_RETRY`, with no final axial solution. See the
[source-term guide](runtime/a1b2a3/README.md#source-term-and-leakage-diagnostics-2026-10-22)
and [same result document](INPUTS_AND_RESULTS.md). No retry or long transport
was started.

The preceding [donor-flow trial](validation/artifacts/a1b2a3-axial-donorflow-test-20261022/RESULT.json)
completed 40 inner iterations and entered the inner-41 sweep before the original
20-second wall limit stopped its sole attempt. The user approved a 2.125 GiB
disk working-set allowance for this profile only; the 512 MiB sampled RSS,
single-thread and 300-second Host limits stayed unchanged. Between iterations
37 and 38, the measured flux decreases in groups 311, 312 and 310 account for
70.03% of group 313's local scattering-source decrease. Their own external
supplies also fall; this is observed numerical propagation, not a complete
physical explanation or convergence result. The full fast suite and 46 pure
source-review tests passed. Execution remains `STOPPED_NO_RETRY`, without a
final axial solution, retry or long transport. See the
[donor-flow guide](runtime/a1b2a3/README.md#donor-flow-diagnostics-2026-10-22)
and [same result document](INPUTS_AND_RESULTS.md) for evidence and limits.

The preceding upstream diagnostic for groups 307/308/309 and their nine transfers
to 310/311/312 ran once after approval of a profile-only 2.25 GiB disk allowance.
It recorded 40 complete observation blocks (680 events), then stopped at the
wall-time limit with `STOPPED_NO_RETRY`. No final axial solution or convergence
was obtained. Its 20-second wall/CPU, 512 MiB sampled RSS and 300-second Host
limits remained unchanged; no retry or long transport was performed.
The build, 44 pure tests and full fast suite passed, and the complete saved
evidence verifier returned `PASS_SAVED_UPSTREAM_EVIDENCE` while preserving the
stopped execution status. See the [read-only upstream verification](runtime/a1b2a3/README.md#upstream-diagnostics-2026-10-22)
and [result document](INPUTS_AND_RESULTS.md) for the observations and their limits.

The preceding `upstream306` trial observes groups 304/305/306, their nine transfers
to 307/308/309, and twelve feedback transfers from 310/311 into all six groups.
After explicit approval of its own 2.375 GiB disk allowance, it ran once and
recorded 32 complete blocks (736 events). It stopped at the wall-time limit
with `STOPPED_NO_RETRY`, without a final axial solution or convergence.
The adjacent-step attribution in this trial is for inner iterations 31→32.
All 2,919 common non-clock records from the preceding five streams matched
the previous trial exactly. The 49 new pure tests and full fast suite passed;
the 32 relevant tests passed again after the disk-budget change.
The complete saved verifier returned `PASS_SAVED_UPSTREAM306_EVIDENCE` and
retained the stopped status. See the [read-only upstream306 verification](runtime/a1b2a3/README.md#upstream306-diagnostics-2026-10-22)
and [result document](INPUTS_AND_RESULTS.md). No retry or long transport ran.

The preceding `upstream303` trial observes groups 301/302/303, their nine transfers
to 304/305/306 and six feedback transfers from group 307. After separate
approval of this profile's 2.375 GiB disk allowance, its only attempt recorded
40 complete blocks (920 events) and stopped at the original wall-time limit.
The saved result remains `STOPPED_NO_RETRY`, with no final axial solution.
Its adjacent-step analysis uses inner iterations 39→40; all 3,655 common
non-clock records from the preceding six streams match the earlier trial.
The build, 51 new pure tests (17+34) and full fast suite passed; the 34 relevant
tests passed again after the budget change. Time, memory and no-retry limits
were unchanged.

The original Host CLI exited **1** after saving the result: its generic
16 MiB JSON reader refused the 20,752,975-byte `RESULT.json`. That failure is
preserved. A separate exact-file, read-only recovery verifier passed all
saved-evidence checks with `PASS_SAVED_UPSTREAM303_EVIDENCE_RECOVERY`, retaining
the stopped execution status. It changes only that result's bounded read to
32 MiB and leaves the sealed Host, PLAN, result and other checks unchanged;
14 focused recovery tests passed. See the
[saved-only upstream303 verification](runtime/a1b2a3/README.md#upstream303-diagnostics-2026-10-22)
and [result document](INPUTS_AND_RESULTS.md). No retry or long transport ran.

The preceding executed profile is **upstream300 (2026-10-23)**, for groups
298/299/300, their nine transfers to 301/302/303 and twelve feedback transfers
from 304/305 into those six groups. Feedback remains a subset of the external
source. The user separately approved **2.5 GiB for this profile's disk working
set only**; the limits remain 20-second wall/CPU, 512 MiB sampled RSS,
300-second Host, one thread, one attempt, no retry, 128 MiB output and 32 MiB
log. The ten saved inputs are reused without rerunning initialization.

The new Host has a strict 32 MiB reader only for its fixed `RESULT.json` and
the exact saved upstream303 result; the shared metadata reader remains at
16 MiB. The original upstream303 CLI failure and saved-only recovery are
unchanged. The sole trial saved 39 complete captures (897 events), then
stopped at its wall-time limit with `STOPPED_NO_RETRY`; its original CLI
returned 2 and read the saved result normally. The last observed phase was
inner 40 `SWEEP_BEGIN`. Inner 39's scalar-flux update norm was
`0.43944452656712574`, above the original approximately `5e-8` threshold.
No final axial solution or convergence was obtained. All 5,493 common
non-clock records from the preceding seven streams matched exactly.

The complete saved Host verifier and independent saved-science review both
returned 0 without changing the stopped status. The 61 new pure tests
(18+43), full fast suite and 43 post-budget tests also passed. See the
[upstream300 read-only checks](runtime/a1b2a3/README.md#upstream300-diagnostics-2026-10-23)
and [the result document](INPUTS_AND_RESULTS.md) for actual observations and
limits. No retry or long transport ran.

The latest executed profile is **upstream297 (2026-10-23)**. Its sole trial
reused the ten saved initialization inputs and stopped at the wall-time limit
with `STOPPED_NO_RETRY`. It recorded 36 complete captures (828 events) for
groups 295/296/297, nine transfers to 298/299/300 and twelve feedback transfers
from 301/302 into those six groups. Inner 36's scalar-flux update norm was
`0.5315153620121567`, above the unchanged approximately `5e-8` threshold;
the last observed phase was inner 37 `SWEEP_BEGIN`. No final axial solution
or convergence was produced. All 5,635 common non-clock records from the
preceding eight streams matched exactly.

The user approved **2.5 GiB for this profile's disk working set only**.
The 20-second wall/CPU, 512 MiB sampled RSS, 300-second Host, one-thread,
one-attempt/no-retry, 128 MiB output and 32 MiB total-log limits remain.
The child ran for 19.977965667 s with sampled peak RSS 191.578125 MiB;
the Host took 42.105658834 s. The 18 builder tests, 44 parser/Host/FD tests,
full fast suite and 44 post-budget tests passed. Only this fixed RESULT and
the exact upstream303/upstream300 results use the strict 32 MiB reader;
generic metadata remains limited to 16 MiB.

The first saved Host recheck refused a source-budget excess of 15,330 bytes
over the original 8 MiB cap. The derived analysis was losslessly compressed;
the cap, sealed inputs, PLAN and RESULT were unchanged. A separate attempt
without `spot-env.sh` was also refused and retained. The complete Host
recheck then returned `PASS_SAVED_UPSTREAM297_EVIDENCE` with exit 0 under
the correct environment. The archived-science review also exited 0 with
identical mathematical conclusions; execution remains `STOPPED_NO_RETRY`.
The [compressed analysis](validation/artifacts/a1b2a3-axial-upstream297-plan-20261023/UPSTREAM297_ANALYSIS.json.gz)
retains the local 35→36 attribution; radial leakage is material here, not
negligible. See [upstream297 read-only checks](runtime/a1b2a3/README.md#upstream297-diagnostics-2026-10-23)
and [the result document](INPUTS_AND_RESULTS.md). No retry or long transport ran.

The 2026-10-20 [binding manifest](validation/artifacts/a1b2a3-local-preflight-20261020/local_bindings.json),
[Host admission](validation/artifacts/a1b2a3-local-host-admission-20261020/HOST_ADMISSION.json)
and [three-stage short-test result](validation/artifacts/a1b2a3-local-host-admission-20261020/SMOKE_RESULT.json)
are retained **predecessor records**. Their runtime, sources, seals and historical
failed run remain unchanged. The route-completion marker correction remains in
the [source package](validation/axial_material/small_axial_engineering_context_marker_fix/SOURCE_ONLY_PATCH.json),
with exact executed-marker matching. Neither predecessor nor successor admission
grants physics, AAA/ABA or online BOOT qualification. Host regressions remain
part of `spot-fast`.

The **generic solver and software tests** can be built in a separate, inactive
checkout. Keep builds away from a frozen calculation:

```sh
sh script/spot-env.sh make -C src -j2
sh script/spot-env.sh make -C validation/iterative -j2
sh script/spot-env.sh make spot-fast
```

`SPOT ACTIVE FAST PASS` covers software contracts and algebra, not physical
convergence. The generic `src` build does not include the dedicated
`SPOOPP64:` implementation required by the current A1—B2—A3 initial deck.
For that runtime, use the [dedicated source and build entry](runtime/a1b2a3/README.md).
It builds in a fresh directory from declared sources; rebuilding does not replace
or re-admit the currently bound runtime, and does not start engineering stages.

Use the [D4 saved-result and historical replay guide](validation/iterative/D4A_CORRECTED_QUICKSTART.md)
for the current saved-evidence command and the limits of retained historical
packages. Full old-manifest replay is unavailable where intermediate fields
were retired; this does not change the original convergence or CE accuracy
results. Large scientific inputs and local admission receipts still require the
separate data backup described in [the recovery entry](REINSTALL_RESTORE.txt).

The [development history](HISTORY.md) preserves the earlier experiments and
superseded results without presenting their commands as current instructions.
