# Fe56 actual-temperature reference: complete, not production admission

On 2026-09-29 the single user-approved 600 s experiment was run; no retry, compilation, TONE, transport,
Picard, CE or production-library replacement. The original solver and physics closure were left completely untouched.

## Validity

Started at 20:27:03.760383 Beijing time, hard deadline 20:37:03.760383.
Processing and the first comparison ended at 313.425 s; the independent review finished at 20:32:46.281751,
342.521 s after start, within the original budget. Three native steps ended normally: PENDF 20.515 s, GROUPR
23.541 s, DRAGR 262.456 s. Supervisor, worker, NJOY and its watchdog have all exited.

The two independent parsers agree; the five temperature subtrees at 293/550/900/1200/2000 K plus the global invariants, in total
**645 records, are bit-identical with zero differences**. This includes the original compressed structure, finite-dilution data and fine-group records,
not just the total cross section. All 65 protected file identities passed re-verification.
The REAL32 temperature bit patterns of the new 748.1500244140625/893.1500244140625 K records are correct;
the original LIBLEX cubic entry returns, on the new table, a single node weight of 1 for both points and 0 for the rest.

## Actual-temperature comparison

Below: infinite-dilution scattering matrix, incident groups G282-370, all 370 outgoing groups.
Relative L1 is defined as `sum(abs(interpolated-direct))/sum(abs(direct))`, without flux weighting;
it is not a reaction-rate, power or k error, and not a new acceptance gate.

| Temperature/K | Linear P0 relative L1 | Cubic P0 relative L1 | Linear/cubic/direct-processing P0 negative entries |
| --- | ---: | ---: | ---: |
| 748.1500244140625 | 0.816851% | 0.0840453% | 0 / 637 / 0 |
| 893.1500244140625 | 0.0555968% | 0.00481986% | 0 / 206 / 0 |

The linear errors are 9.72 and 11.53 times the cubic ones. Therefore "no negative entries" is not enough to support
changing NOTX from 3 to 1 globally. Cubic is more accurate overall but still produces unphysical negative P0 entries; this direct
processing has no negative P0 at either point, with no clipping or normalization.

P1 relative L1 (linear/cubic) is 1.59280%/0.212073% and
0.110072%/0.0139285%, respectively; signed P1 values are kept in full and cannot serve as a P0 negativity criterion.
The maximum absolute P0 element errors (linear/cubic) are 0.0491996/0.00612354 barn and
0.00334024/0.000346422 barn. The full 370 groups, total/elastic/capture cross sections, column-sum errors
and the observations at the nine finite-dilution nodes are all in `comparison.json`. The finite-dilution reconstruction is a weighted-table
observation, not a new self-consistent material solution; the direct weighted P0 tables at both points also show no negative values.

## Shortest next step

After a separate approval next time, replace only the Fe56 private candidate library with this seven-temperature library, using the original repaired
Dragon and the original NOTX=3; other nuclides, material densities, temperatures, TONE gates and physics settings unchanged.
Run one original material state and save the full MICROLIB, verifying that both Fe56 entries really take the actual-temperature nodes,
original material convergence, P0 signs and micro/macro consistency. Do not continue promoting a global linear replacement.

Suggested single run of 600 s total (import, material state and checks combined), with 120 s reserved for post-checks, no retry.
This is based on the previous similar material experiment's total of 341.408 s, but it is not a guarantee of this run's time.
**This next item has not been started and is not authorized in this round**; Picard or CE is not entered automatically.

On 2026-09-30 the minimal static preparation was completed:
`validation/artifacts/d4a-fe56-actual-temperature-material-prepared-20260930/`.
It reuses the original material procedure and format-conversion decks, adding only a full MICROLIB export; the identities of the original program/whole library and
material input pass. A table lookup confirms that material entries 12/35 exactly hit the 893.1500244140625/
748.1500244140625 K nodes, respectively. This check started no native program and does not replace a material run.

This is nuclear-data evidence limited to the two Fe56 actual temperatures. There is no new k yet, and it cannot explain or remove the existing
deviation of about −1095.56 pcm; the original CLOSED/9 still proves only that the iteration gate passed. Full D4 accuracy,
mesh/angular-order/POD errors, cold/warm repeatability and the IRENA full-core goal are still not done.

## Frozen evidence

- Run: `validation/artifacts/d4a-fe56-actual-temperature-run-20260929/`
  `result.sha256` hash: `49c886b4e8c1e8c7f1b4dc34b90d8945b04c67b13e0cc08284f295efe44b9327`
- Independent review: `validation/artifacts/d4a-fe56-actual-temperature-review-20260929/`
  `result.sha256` hash: `f36fd2066ffeec239686a984b1da964ad3ad3ccb6d7760e842be22f456e96f26`
- Seven-temperature ASCII library `dragr/tape30` hash:
  `75e1593937b74a01daed885efdf91a3b14ba2e68bf35952a7dd53b75f38a3e29`

The controller's original status `COMPLETE_PENDING_INDEPENDENT_REVIEW` is kept; the independent conclusion is stored separately as
`REFERENCE_REVIEW_PASS_NOT_PRODUCTION_ACCEPTANCE`, without overwriting the original sealed evidence.
