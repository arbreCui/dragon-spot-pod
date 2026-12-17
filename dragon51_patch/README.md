# SPOT 2D/1D POD door for DRAGON 5.1 — patch notes

`spot_dragon51.patch` applies to DRAGON 5.1 (GitLab `main`, commit `cdbd449`)
with `git apply` (or `patch -p1`) from the top of the source tree. It adds the SPOT
(Synthesis Proper Orthogonal Decomposition) 2D/1D method: snapshots from
2D transport calculations give a radial POD basis, and an axial 1D SN
problem is solved in that basis.

## 1. Changes to existing 5.1 routines

The patch touches four existing source files. Every change is gated by
`'SPOT'`, so no other door is affected. FLU2DR.f, B1DIF, B1HOM and the
rest of 5.1 are unchanged.

| File | Change |
|---|---|
| `Dragon/src/KDRDRV.F` | registers the modules `SPOT:` and `SPOLIB:` (+4 lines) |
| `Dragon/src/ASM.f` | if `TRACK-TYPE='SPOT'`, call `SPOASM` and return (+7 lines) |
| `Dragon/src/FLU.f` | `NLF`/`NANI` and `NFUNL`/`NLIN` for the SPOT door; `KEYFLX$ANIS` is read as for MCCG/SN/GN (+10/−2 lines) |
| `Dragon/src/FLUDRV.f` | SPOT door calls `SPOFLU` instead of `FLU2DR`, with the same argument list (+14/−5 lines) |

`Dragon/Makefile` gets one line, `spot.x2m` in the `tests` target.
`Dragon/src/Makefile` needs no change (sources are picked up by `ls`, and
module dependencies by `make_depend.py`).

## 2. New files (8 Fortran sources and the test case)

| File | Role |
|---|---|
| `SPOT.f` | `SPOT:` module: 1D axial tracking (CAR1D) on top of a snapshot archive (A. Hebert's original, unsupported options removed) |
| `SPOLIB.f90` | `SPOLIB:` module: macrolib with one mixture block per snapshot (lossless copy) |
| `SPOASM.f` | SPOT door of `ASM:`: radial POD basis per group, projected radial operators, optional closure records |
| `SPOPOD.f90` | thin SVD of the volume-weighted snapshots (uses `ALSVDF`) |
| `SPOT_LEAKAGE.f90` | local radial leakage coefficients of the 2D snapshots |
| `SPOFLU.f` | SPOT door of `FLU:`: reduced copy of FLU2DR (type K, no DB2 leakage, all groups together, double precision iterates); `SPOACC` = FLU2AC formula in double precision |
| `SPOF.f` | reads the per-group L_PIJ records and calls the kernel |
| `SPOT1P.f90` | axial kernel: projected SN equations, diamond scheme, block-tridiagonal direct solve (`ALSBD`), optional radial action and white-wall P1 closure |
| `data/spot_proc/spot_closure.py` | writes an L_SPOTCLO object (closure data) in LCM ASCII export format |
| `data/spot.x2m`, `data/spot.access`, other files in `data/spot_proc/` | test case (section 7) |

`SPOFLU` keeps the iterates in double precision, which is why it is a
separate routine: FLU2DR stays untouched. In a test on the IRENA case,
storing the iterates in single precision changed k by about −0.1 pcm.

## 3. User input

```
TRK := SPOT: GEOM SNAP :: [ EDIT n ] [ TITL 'title' ] [ MAXR n ]
       [ ONEG | ALLG ] [ DIAM 0 ] [ SCHM 1 ] SN nlf [ SCAT iscat ] ;
MAC := SPOLIB: SNAP ;
SYS := ASM: MAC TRK SNAP [ CLO ] :: [ EDIT n ] SPOD rank ;
FLX := FLU: MAC TRK SYS :: TYPE K REBA OFF ... ;
```

`SNAP` is an L_ARCHIVE object (TRACK, SYSTEM, FLUX and MICROLIB2 lists,
one item per snapshot). `GEOM` is a CAR1D geometry whose mixture index in
each axial cell is the snapshot number.

`SPOFLU` requires a converged thermal iteration and at least two outer
iterations before it accepts the outer convergence, and aborts if
`EXTE` is reached without convergence. The double precision eigenvalue
is stored in `SPOT-KEFF64` beside `K-EFFECTIVE`.

## 4. Closure object L_SPOTCLO (optional 5th entry of ASM:)

All sizes come from the data; nothing is hard-coded (number of groups,
of radial regions, of zones, wall region, SN order).

| Record | Type | Size | Content |
|---|---|---|---|
| `SIGNATURE` | char | | `L_SPOTCLO` |
| `STATE-VECTOR` | int | 40 | NGRP, NREG2D, NMODE, NZONE, NPQ, IBASIS, IRACT, IWALL, IWFAC |
| `POD-BASIS` | real | NREG2D·NMODE·NGRP | radial basis replacing the SVD basis |
| `SPOT-RACT` | double | NPQ·NMODE·NPQ·NMODE·NZONE·NGRP | projected directional radial action (replaces RADIAL-OP) |
| `SPOT-WPER` | double | 1 | perimeter of the wall region IWALL |
| `SPOT-WFAC` | double | (NPQ/2)·NZONE·NGRP | white-wall factors per positive cosine and zone |

A zone is a snapshot (the mixture index of the axial cell). SPOASM
copies these records into each group of the L_PIJ object, so FLU needs
no extra argument. The previous research code read the same data from
files named by environment variables; these are gone.

`spot_closure.py` copies the numbers token by token, and the 5.1 ASCII
import reads them back bit for bit.

## 5. Question: STATE-VECTOR slot of the L_PIJ object

SPOASM sets `STATE-VECTOR(15)=1` in the L_PIJ object to say that the SPOD
records are present; SPOFLU aborts with "MISSING SPOD INFORMATION" if it
is not set. Slot 15 is unused by the other doors as far as we can see.
**Is slot 15 acceptable, or would you prefer another slot or a named
record?**

## 6. Non-regression

| Case | Reference (research code) | This patch |
|---|---|---|
| IRENA axial, rank 3, 370 groups, 62 cells | k = 1.0616396784819482 | same k; all 12,551,880 flux values bit-identical; 1075 s CPU instead of 1696 s |
| IRENA axial, rank 3, without `CLO` | k = 1.0268463374334167 | same k; all 12,551,880 flux values bit-identical; 1871 s CPU instead of 3138 s |
| D4-A, 96 axial cells, rank 3 | k = 1.3030429128978775 | same k; all 19,194,120 flux values bit-identical; 1460 s CPU instead of 2387 s |
| `iaea2d.x2m` (5.1 test) | | 4/4 asserts pass |
| `tgn.x2m` (5.1 test) | | 160/160 asserts pass |

Unless noted, the SPOT cases use a closure object with all its records.
Without `CLO`, the SVD basis and the local radial coefficients are used;
on IRENA this gives a much lower k than with the closure (1.02685 instead
of 1.06164), so the closure data matter for accuracy. The tools that compute the radial action
and the wall factors of IRENA and D4-A are not part of the patch.

The IRENA and D4-A cases need large inputs (snapshot archives of about
130 MB and a closure file of 18 MB), so they are not in the patch.

## 7. Test case `spot.x2m`

```
./rdragon -q spot.x2m
```

It runs in about 11 s, needs no nuclear data library and is added to
`make tests`. `git apply` keeps the executable bit of `spot.access`;
some versions of `patch` do not, and then `chmod +x Dragon/data/spot.access`
is needed.

The case is a reflected 15 cm × 15 cm lattice with a channel, 60 cm high,
in two groups. The channel holds core medium (0–20 cm), reflector medium
(20–40 cm), then is empty (40–60 cm). The deck computes a 3D SN reference
on the same mesh (S8, 6×6×24 cells), three 2D SN snapshots, and two SPOT
solutions:

| Solution | k | SPOT − 3D SN (pcm, in reactivity) |
|---|---:|---:|
| 3D SN | 1.488706 | |
| SPOT rank 1, without `CLO` | 1.532185 | +1906 |
| SPOT rank 3, with `CLO` (radial action) | 1.489239 | +24 |

Rank 1 without `CLO` is a regression check of that code path only, not an
accuracy result.

Five asserts check the three k and one thermal flux value of each SPOT
solution. At rank 3 with `CLO`, doubling the number of axial cells gives
+25 pcm. The 3D SN k is 1.488732 with twice as many axial cells and
1.488708 with S16.

Effect of the rank, the radial term and the basis (SPOT − 3D SN, pcm):

| Rank | without `CLO` (snapshot coefficients, POD basis) | radial action, POD basis | radial action, basis starting with a constant (`spot_closure.txt` at rank 3) |
|---:|---:|---:|---:|
| 1 | +1906 | −53 | +4399 |
| 2 | +8839 | −329 | +964 |
| 3 | +5928 | −213 | +24 |

With the same single POD mode, the radial action alone changes the
difference from +1906 to −53 pcm. The convergence with the rank is not
monotonic with the POD basis, so the smallest values include some error
compensation. The thermal flux ratio between the channel and the core cells
is 0.96 in the lower layer, 3.77 in the reflector layer and 1.17 in the empty
layer (3D SN).

Without `CLO`, the snapshot coefficients do not couple the radial regions
to each other. A rank above 1 is then not meaningful in this lattice, so
only rank 1 is tested. This comes from the method, not from the port to 5.1.

Origin of the numbers:

| Data | Origin |
|---|---|
| Cross sections of the three media | copied from `Dragon/data/tmacro_proc/TCM63.c2m` (mixtures 1 to 3: core, reflector, empty-void case 1 of the first Takeda benchmark) |
| Geometry, meshes, SN orders, tolerances | chosen for this test |
| Reference values of the asserts | computed with this patch |
| `spot_closure.txt` | computed by `spot_action.py` from the POD basis and total cross sections exported by the deck |

The closure file `spot_proc/spot_closure.txt` (24 kB) is produced by
`spot_action.py` (needs numpy) and `spot_closure.py`; the commands are at
the end of `spot.x2m`. `spot_action.py` is written for this small square
lattice only. The white-wall records (`SPOT-WPER`, `SPOT-WFAC`) are not
covered by this case; they are covered by IRENA and D4-A.

## 8. Open points

1. Slot 15 of the L_PIJ state vector (section 5).
2. Authors: `SPOT.f` credits A. Hebert and B. Cui; `SPOFLU.f` credits R. Roy (FLU2DR)
   and B. Cui; `SPOF.f` credits A. Hebert and B. Cui; the other new files are
   B. Cui. Please correct this if needed.
