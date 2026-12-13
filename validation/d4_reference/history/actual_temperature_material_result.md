# Fe56 actual-temperature material validation result (2026-09-30)

Conclusion: this single material-state run and its independent review are complete; the Fe56 actual-temperature nodes removed the negative
zeroth-order scattering entries returned for Fe56; the material as a whole still has negative zeroth-order scattering from other nuclides and cannot enter production acceptance.
No global linear interpolation, no truncation of negative entries, no empirical parameters and no new acceptance tolerance are adopted.

## Execution and identity

The only new attempt: `validation/artifacts/d4a-fe56-actual-temperature-material-retained-input-run-20260930/`.
The user approved a 600 s total cap, including checks, with 120 s reserved for post-checks, no retry.
Started at 04:09:35.240442 Beijing time; native material stage 343.773 s, driver total 362.866 s;
the independent review finished at 04:16:11.556430 and the saved-state source diagnosis at 04:17:12.745972,
all before the overall deadline of 04:19:35.240442. All native/supervisor processes of this run have exited.
No compilation, transport, POD/Picard, CE rerun or production-library replacement. The original failed directory was not modified.

Original repaired Dragon SHA-256:
`873ad14272a2f0765d95e6de067194a01708ccf9aa88d58cd782049e6d331fef`.
The original NOTX=3, materials, densities, temperatures, geometry and TONE settings are all kept; only Fe56 uses the new seven-temperature
candidate library. The numerical bit patterns of the 900 imported/independently reopened records agree exactly.

## Measured results

TONE reached the original gate at iteration 4: `4.513e-6 <= 1e-5`.
59 material identity checks pass; the full MICROLIB holds 22301 saved records, the two parsers agree,
and the metadata, MACROLIB subtree and the two independent Fe56 exports all correspond to the full object.

| Fe56 entry | Actual temperature K | Direct node | Negative P0 over all groups | G282-370 returned P0/P1 |
| --- | ---: | ---: | ---: | --- |
| 12, AIM1 | 893.1500244140625 | 4 | 0 | Bit-identical to the direct-node REAL32 |
| 35, EM10 | 748.1500244140625 | 3 | 0 | Bit-identical to the direct-node REAL32 |

A second matrix-unfolding method independently confirms these results; the original signs of P1 are fully preserved.

Macroscopic negative P0 entries fell from the original 6054 to 5844; they did not all vanish. In the full microscopic data the remaining
43 nuclide entries have negative P0. Performing separately rounded REAL32 multiply-adds in the original nuclide order 1-59 with the saved densities,
all `6 × 370 × 370 = 821400` macroscopic P0 values agree with the exported values,
including the position and size of every negative value. This proves that the macroscopic negative entries of this saved state come from the microscopic input,
not from macroscopic synthesis; **this alone does not yet attribute the negative entries of all nuclides to temperature interpolation**.

| Material mix | Number of negative P0 entries |
| --- | ---: |
| 1 | 876 |
| 2 | 276 |
| 3 | 482 |
| 4 | 1320 |
| 5 | 1817 |
| 6 | 1073 |

The most negative entry is Na in mix1: source group 370 → target group 353, macroscopic value
`-3.2052976166596636e-6`. This is a clear target for a priority check of the saved-state temperature source.

In the SIGS00 density replay, another 10 group values differ from the exported values (2/6/2 in mix2/4/6, respectively);
they are not waved through as "small". Macroscopic column-sum/scalar differences are not yet fully explained; the relation between the microscopic transport correction, the different macroscopic
accumulation paths and the saved data needs further read-only checking, and is not closed by guessing at last-step rounding.

## Frozen evidence

Each manifest must be verified with its own directory as root. The independent verification did not write to the original run directory.

- Run directory `d4a-fe56-actual-temperature-material-retained-input-run-20260930`:
  own hash of result.sha256
  `be6ad984d067033e31ba812fa1ffb52a2f54cb48074ada0ca36eece29823828d`.
- Independent review directory `d4a-fe56-actual-temperature-material-retained-input-review-20260930`:
  own hash of result.sha256
  `9dcaee57315996c7e10357c965717503accd4d71708715229000b854c5575e4c`.
- Saved-state localization directory `d4a-fe56-actual-temperature-negative-p0-review-20260930`:
  own hash of result.sha256
  `08004d9a2fa6e26fa20ac96a43243206125fc7972115e3cb2b8b939997ffae11`.

## Next step and boundaries

The follow-up read-only checks below have completed the source of Na and the other nuclides, and the replay of the 10 SIGS00 differences.
The three-plane requirements and the exact decomposition of mix4/G240 are now complete; see the end of this document. The next item has been narrowed to a reference at 8 actual-temperature points
for Na23/O16/He4; static preparation is complete, not yet approved or started. Suggested 600 s total for the three,
including 120 s of post-checks, no retry, no entry into material/transport/coupling. See
[next short experiment](light_nuclide_actual_temperature_plan.md).

There is no new k in this run, so it cannot claim to resolve the deviation of about −1095.56 pcm relative to CE; it is still only
a D4 assembly material diagnosis, not final SPOD accuracy, discretization error, repeatability or IRENA full-core acceptance.

## Follow-up read-only check: source of negative P0 and high-energy scalar lifecycle (04:26)

Saved-data analysis finished in 28.960 s, with no new native computation. Frozen directory
`validation/artifacts/d4a-saved-temperature-and-scalar-audit-20260930/`,
manifest's own SHA-256:
`bec1508302b7efebe1dffaefcf82718fbe989a4b403697d635fb378ab9df97da`.
10 unit tests of the interpolation and rounding helpers pass.

### Temperature mechanism

None of the infinite-dilution temperature nodes read for the 35 nuclides has negative P0. With the original cubic sqrt(T) weights and
the original node-by-node REAL32 accumulation, **all 1942870 G282-370 values of the 59 entries are reproduced bit for bit**.
The 43 entries with negative values correspond to 27 nuclides/43 temperature combinations; all negative values lie in these thermal-group columns,
and their positions and values are all reproduced exactly. This includes the original Na, He, O and structural-material nuclides,
not only Fe56. The negative-weight interpolation mechanism thus has complete saved-state evidence for this material state.

Taking the most negative Na23 entry G370→G353 as an example: the five node weights at 748.1500244 K are
`[-0.0526300706, 0.425575674, 0.743204117, -0.116149731, 0]`;
the original node values are all non-negative, the interpolation returns `-1.4326345990411937e-4`, and after density weighting it is
`-3.2052976166596636e-6`. No values were clipped and no weights were fitted.

### The 10 high-energy SIGS00 differences

They are not rounding errors:

| Material | Energy groups | Source of the original saved macroscopic value |
| --- | --- | --- |
| mix2 | G1-2 | Density mixing of the initial infinite-dilution temperature scalars |
| mix4 | G1-6 | Same as above |
| mix6 | G1-2 | Same as above |

Replaying the original initial scalars is bit-identical to all 144 macroscopic G1-24 values; on the other hand, taking the node MIN(total) of the finite-dilution
branch and then interpolating in temperature is bit-identical to all 1416 microscopic G1-24 values of the 59 entries.
Finite dilution occurs only in other groups, but `LIBDRB.f:602` starts recomputing SIGS for all groups;
`TONDRV.f:335` sets only G25-281 as the macroscopic update range, and `LIBDEN.f:386` saves
SIGS according to that range, so the two kinds of saved data do not belong to the same update range.

For example, for mix6/G1 the saved macroscopic value is `0.23560619354248047`, while the final microscopic remix gives
`0.20158237218856812`; each is reproduced exactly by its own original path, and this is not a difference that allowing a small tolerance
could remove. The macroscopic value must not be overwritten for cosmetic alignment, nor can scattering column sums that include neutron multiplication yields
be generally limited to the total interaction cross section. This run only explains the source; it does not endorse MIN as a general physical rule for all groups,
let alone modify that rule.

### Not yet covered by this conclusion

- The same-source per-nuclide ASCII and the merged-run XSM each have their identities pinned; this run did not re-export
  all temperature tables of the 35 nuclides from the merged XSM. An exact numerical replay is not instrumentation of the historical execution branch.
- The 10 high-energy differences explained here and the microscopic/macroscopic rounding chain of mix4/G240 are two separate problems;
  the latter still needs an exact decomposition and cannot be closed on the strength of this result.
- The 650°C fuel material state is not the full temperature requirement of the three D4 planes; all further new processing still awaits
  a unified list, an explicit budget and user authorization; there is no new k or final accuracy conclusion.

## Follow-up read-only check: three-plane requirements and exact G240 decomposition (04:33)

13.466 s, with no new native computation. The three saved real material states contain 35 nuclides/79 temperature combinations in total;
the 27 nuclides affected by negative P0 in the previous material state need 63 of these combinations. Only the real
temperature requirements of the last two planes are counted here; this cannot pass for the last two planes having completed a new material solution or negative-entry validation.

| Material | Plane 1 / Plane 2 / Plane 3 temperature K |
| --- | --- |
| mix4 fuel, mix5 inner He | 923.1500244140625 / 1023.1500244140625 / 1123.1500244140625 |
| mix2 cladding, mix3 He | 893.1500244140625 for all |
| mix1 Na, mix6 EM10 | 748.1500244140625 for all |

For this Fe56 direct-node material state, the saved REAL32 bit patterns were first restored, and then exact rational arithmetic was used to split
the macroscopic P0 column sum minus SIGS00 for mix4/G240:

| Component | Exact value | Decimal representation |
| --- | --- | ---: |
| Density weighting of the microscopic saved column-sum minus scalar difference | 2639744504589 / 2305843009213693952 | 1.1448066906728262e-6 |
| Rounding in the density-weighted matrix accumulation | 6438448208643 / 2305843009213693952 | 2.792231814098458e-6 |
| Rounding in the density-weighted scalar accumulation | 535345808671 / 144115188075855872 | 3.7147077682694873e-6 |
| Total | 1027 / 134217728 | 7.651746273040771e-6 |

The three terms add up exactly; replaying the densities in the original REAL32 order, the macroscopic matrix and scalar are both bit-identical.
Macroscopic mixing rounding accounts for 85.0386%; this is not a new tolerance or a ruling that "the difference is negligible". The remaining microscopic
component comes mainly from U238, whose own column-sum minus scalar difference is 1/16384; the microscopic last-step rounding
intervals of Pu242 also do not intersect (density-weighted contribution about 6.56e-10), so the whole microscopic difference cannot simply be attributed to
the final REAL32 store. This decomposition closes only the arithmetic attribution of the difference, not the physics of microscopic processing.

The CPU total of the old 27-nuclide PENDF/GROUPR logs is 3121.3+556.0=3677.3 s; it excludes the full DRAGR
and is not a wall-clock budget for processing the new 63 points. Therefore the next item first does three low-cost nuclides; the whole batch is not started directly.

Frozen directory: `validation/artifacts/d4a-temperature-scope-and-roundoff-20260930/`,
own hash of result.sha256
`3ac992981dbfc42c5e1471d1952befa13b7539cfd552d85662dd9f9ae5179bc8`.
The hash of the three-nuclide static preparation manifest is
`ff03adfabb1719b5cd2033c1676dd55f0bd84768a5e467d253ac25c93fe69c61`.
The original five-point numerical control still awaits new processing; NJOY/TONE/transport/Picard/CE were not started, and there is no new k.
