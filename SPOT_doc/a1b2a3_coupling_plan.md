# A1—B2—A3 coupled-iteration plan

Status: plan only, 2026-11-26. No transport was run to write it. Every claim
below cites the file it was read from.

## Goal

Give the heterogeneous A1—B2—A3 case a sealed CLOSED/0 state and a Picard map,
so that the radial and axial halves iterate to the original outer gate
(RRHO/RLEAK/RA < 5e-7). The converged axial-only solve from 2026-11-24/25
(KEFF 1.4244091858, 43 outers, 1211 s;
[summary](../validation/artifacts/a1b2a3-full-run-20261124/SUMMARY.txt)) is not
a coupled solution: its deck has no SPOLEAK, so no leakage reaches the radial
planes ([axial.deck](../validation/artifacts/a1b2a3-gate-test-20261101/context/axial.deck)).

## The D4-A / AAA lifecycle that already works

The D4-A driver ([d4a_wall_picard_step.py](../validation/d4_reference/d4a_wall_picard_step.py))
and the AAA production factory run the same R64 lifecycle:

1. **Bootstrap axial:** FLU TYPE K, then SPOGBAL, SPOSTATE and SPOLEAK. SPOLEAK
   writes the axial leakage into the snapshot list, which becomes
   `seed_snapshots`/`seed_axial`.
2. **Bootstrap radial:** SPOPROJ FIXB, then SpotRefR64/SpotPlaneR64, which does
   three TYPE-S plane solves with the fission source frozen at the seed k.
3. **Seal:** `b2i_seal_bootstrap` gives CLOSED/0
   (`closed_axial.xsm`, `closed_snapshots.xsm`).
4. **Each map:**
   - `prepare_r64_next_projected` (CLOSED/n → PROJECTED/n+1);
   - radial half: SpotStepR64 (three per-plane ASM: ARM LK1D p, then SPOR64T)
     followed by ASM SPOD FIXB;
   - `admit_candidate_radial`;
   - axial half: FLU, SPOGBAL, SPOSTATE, SPOXCONV and SPOLEAK;
   - `close_r64_returned` and `check_convergence_gate`.

The AAA factory decks are
[case_setup](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/decks/case_setup.x2m),
[bootstrap_axial](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/decks/bootstrap_axial.x2m),
[bootstrap_radial](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/decks/bootstrap_radial.x2m),
[picard_radial](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/decks/picard_radial.x2m)
and [picard_axial](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/decks/picard_axial.x2m).
They use 48 axial cells, SN32 and rank 1, and the case_setup header reads
"Run identically in AAA/ABA directories with case-specific snapshots". The
completed AAA run converged in 12 maps (105 stages, 4026 s); its run status is
`WAITING_REFERENCE`
([run_status](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/AAA/run_status.json)).

## Answers to the four questions

### 1. Can SpotRefR64/SpotStepR64 run per plane with plane-specific tracks and materials?

**Yes, with no new code.**

- **Materials:** these procedures already solve each plane separately with that
  plane's own materials. SpotStepR64 recovers item p of PROJECTED (the plane's
  MICROLIB2 and its TRACK object) and assembles plane p with
  `ASM: ... ARM LK1D p`, before SPOR64T combines the three systems.
- **Tracks:** SPOR64T accepts only one binary track file
  ([SPOR64_B2U.f90](../src/SPOR64_B2U.f90), via `SPOR64_B2T_HOST_STEP` in
  [SPOR64_B2T.f90](../src/SPOR64_B2T.f90)). That is not a restriction here:
  A1—B2—A3's `radial1.bin`, `radial2.bin` and `radial3.bin` are byte-identical
  (SHA-256 `f7b27cb4a5d37f903b93…`), and they are also identical to the AAA
  factory's `initial_radial_track.bin`. The three planes differ only in
  material.
- **If a future case needs different tracks per plane:** the successor runtime
  already has three-track entries. They are SPOBOOX64, SPOBVX64 and
  SPOBOOTRUN64 in
  [runtime/a1b2a3/overlay](../runtime/a1b2a3/overlay/), all registered in its
  KDRDRV. A three-track SPOR64T would still have to be written.

### 2. What converts A1—B2—A3's `ax_current.xsm` and `initial_system.xsm` into the objects the R64 hosts expect?

There are two candidate routes.

**Route A (recommended): the factory's own ABA case.**

- The AAA production factory already built the A—B—A case:
  - training snapshots for slots A, B, A;
  - [aba_snapshots.xsm](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/archives/)
    next to `aaa_snapshots.xsm`;
  - a [production_runner](../validation/artifacts/axial-material-production-qualified-AB-source-factor-20261006/runtime/production_runner.py)
    that accepts `run --case ABA`.
- In this route `case_setup` builds the SNAP list, the axial track/macrolib and
  `initial_system` from `case_snapshots`, and `make_route_contract` writes the
  route contract. All later stages are the proven lifecycle above.
- **No bridge module is needed.** The A1—B2—A3 `ax_current.xsm` can be used
  only as a cross-check of the bootstrap axial k, not as an input.
- **Blocker, which is a policy rule and not a code gap:** the runner refuses
  ABA unless it is given an `AAA_REFERENCE_QUALIFIED` receipt from an
  independent continuous-energy OpenMC comparison bound to that same frozen
  experiment (`qualify_aba` in production_runner.py). That AAA experiment's
  status is `WAITING_REFERENCE`. Its documented closeout passed reactivity
  (−294 pcm) and flux L2 (0.585%) but failed the fuel fission-share criterion
  ([INPUTS_AND_RESULTS](../INPUTS_AND_RESULTS.md#aaa-ce-endface-run-20261118)). To start ABA
  there are two options:
  - (a) qualify AAA under that rule; or
  - (b) J decides to run ABA with a new small driver, in the style of
    `d4a_wall_picard_step.py`, that reuses the same hosts and decks but labels
    the result as not reference-qualified.

**Route B: the newer native-producer lineage (SPOOPP64 + PACK + RCON1–3).**

- This lineage built `initial_system` from a PACK archive and per-plane route
  contracts
  ([initial.x2m](../validation/artifacts/a1b2a3-local-preflight-20261020/prepared_inputs/initial.x2m)).
- Its conversion modules exist in the successor runtime:
  - BPROJX64: GLOBAL, AX, AXTRACK, AXSYSTEM, AXMACRO, ARCHIVE and RCON in,
    epoch-0 PROJECTED out;
  - SPOBVX64 / SPOBOOX64: three fresh per-plane ASM systems and three binary
    tracks in, the B2IX seal out as `closed_boot_axial`/`closed_boot_archive`,
    i.e. a CLOSED/0.
- They are not qualified. The October AAA3 trial of exactly this chain
  ([BOOT_diagnostic.x2m](../validation/artifacts/axial-material-new-one-BOOT-first-admission-predicate-diagnostic-20261014-v1/AAA/BOOT_diagnostic.x2m))
  exited with status 1 after 14 s. It failed the BOOTB ingress admission
  predicate (`SPOR64_BOOTB64`, return line 466, plane 1, status 1 where 8 was
  required)
  ([summary](../validation/artifacts/axial-material-new-one-BOOT-first-admission-predicate-diagnostic-20261014-v1/Root_actual_one_BOOT_status_diagnostic_summary.json)).
- It is also unchecked whether the B2IX outputs are accepted by
  `prepare_r64_next_projected`.
- Route B is therefore a debugging project. Use it only if the native-producer
  inputs (rather than the factory's A/B training snapshots) are required for
  the physics claim.

### 3. What axial mesh?

Keep **48 cells × 3.125 cm, SN32, rank 1**. That is what both lineages already
use, so the existing basis and decks apply unchanged.

The D4-A study supports this choice
([INPUTS_AND_RESULTS](../INPUTS_AND_RESULTS.md#update-20261126)). 12.5 cm
layers were the dominant error there. At 3.125 cm the full-rank D4-A k moved
only +72 pcm from 48 to 96 layers, with about +23 pcm more to the extrapolated
mesh limit. SN32 is also finer than D4-A's SN8. Plan one 96-cell axial-only
check after the first converged coupling; it roughly doubles the axial cost.

### 4. What does one map cost?

These are estimates from the AAA analogue on the same geometry, mesh, SN32,
rank 1 and the same 370-group single-thread runtime class.

| Stage | Estimate | Basis |
|---|---|---|
| Training, packing, basis, case_setup | already done for ABA in the factory | archives present |
| Bootstrap axial (cold FLU, 500/740 caps) | about 1200–2500 s | AAA 2534 s; A1—B2—A3 axial-only 1211 s |
| Bootstrap radial (3 TYPE-S plane solves) | about 60 s | AAA 55.6 s |
| B2I seal | about 2 s | AAA 1.9 s |
| One Picard map (prepare, radial, admit, axial, close, gate) | about 2 min (radial about 60–70 s, warm axial about 45–60 s) | AAA 12 maps in about 1430 s after bootstrap |
| Maps to gate | about 12 | AAA reached MET at map 12 |
| **Whole case** | **about 1.0–1.3 h** | the factory caps 43200 s per case |

## First concrete step

A read-only ABA admission dry run, with no transport and under 5 minutes:

1. Verify the AAA factory's prepared/declaration hashes and the ABA archive
   identity. Check that `aba_snapshots.xsm` has slots A, B, A, 370 groups and
   rank 1 for every group.
2. Confirm that the ABA plane materials match A1—B2—A3's plane 1/2/3 materials
   (compare the per-plane MICROLIB2 records with the A1—B2—A3 PACK producers).
3. Confirm the shared radial track hash.
4. Report exactly what `run --case ABA` would refuse today, which is expected
   to be the missing `AAA_REFERENCE_QUALIFIED` receipt.

If J then chooses option 2(b), the next step is a new driver that runs ABA
bootstrap and maps through the same hosts and decks without the qualification
gate. Its first stage is the bootstrap axial solve, about 20–40 min; the
coupling to the gate takes about 1–1.3 h in total. That run is longer than 5
minutes, so it waits for approval.
