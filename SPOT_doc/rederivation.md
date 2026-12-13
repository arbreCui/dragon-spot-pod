# Concise derivation of fixed-space Galerkin–SPOD

This document defines the SPOT equations used by the implementation. It keeps
the mathematics deliberately small: one fixed POD space, one online radial
fixed-source problem, one reduced axial problem, and direct Picard iteration.

Sections 1–7 define the default map. Section 8 describes the opt-in operator
of the D4-A rank-3 main line, which replaces parts of sections 1 and 4.

## 1. Fixed radial space

For energy group $g$, collect normalized offline radial snapshots in $P_g$.
With radial region areas (2D volumes) $V_i$, use the normalized weights
$w_i=V_i/\sum_jV_j$ and $W=\operatorname{diag}(w_i)$. Compute

\[
W^{1/2}P_g=U_g\Sigma_gZ_g^T,
\qquad
B_g=W^{-1/2}U_{g,1:r_g}.
\tag{1}
\]

Thus $B_g^TWB_g=I$ in exact arithmetic. Stored finite-precision bases need
not be exactly orthonormal, so the implementation retains the Gram matrix

\[
M_g=B_g^TWB_g.
\tag{2}
\]

All radial inner products in this document use these normalized weights, as
do `SPOPOD`, `SPOSTATE` and `SPOT1P64`. With raw areas, $B_g^TWB_g$ would be
$(\sum_jV_j)I$; every projected matrix would carry the same factor and the
equations would not change.

The rank $r_g$ is a spatial discretization order. The basis and rank remain
fixed during one convergence study. A fixed basis can also be supplied
directly instead of through (1); (2) and everything after it still apply.
Section 8 uses such a basis.

## 2. Coupled state

The index $s$ denotes a snapshot (material/temperature) zone: the set of
axial cells $f$ assigned to snapshot $s$, written $f\mapsto s$. A zone can
contain several axial cells. Let $\mathcal R_s$ be the $\Delta z$-weighted
average of the axial scalar flux over the cells of zone $s$. The POD
coordinates satisfy

\[
M_g a_{s,g}=B_g^TW\mathcal R_s\Phi_g,
\qquad p_{s,g}=B_ga_{s,g}.
\tag{3}
\]

After one global fission-production normalization, define

\[
x=(a,\rho,L),\qquad \rho=1/k.
\tag{4}
\]

$L_{s,g}$ is the signed axial leakage coefficient for zone $s$ and group
$g$; positive $L$ is a net axial loss. No group-wise, zone-wise, or
region-wise rescaling of the state is allowed.

## 3. Online radial problem

Given $x$, reconstruct $p=Ba$. For every zone, solve

\[
[\mathcal A_{\perp,s}(L_s)-\mathcal S_{\perp,s}]u_s^+
=\rho\,\mathcal F_s p_s.
\tag{5}
\]

The right-hand-side fission term is frozen during this solve. Multigroup
scattering is converged, but fission is not reevaluated from $u_s^+$.

The source associated with the final radial field is

\[
q_{s,g}^+
=\sum_{h\ne g}\Sigma_{s0,h\to g}u_{s,h}^+
 +\rho(\mathcal F_s p_s)_g.
\tag{6}
\]

The radial response used by the axial equations is then

\[
d_{\perp,s,g}^+
=-\Sigma_{t,s,g}+\Sigma_{s0,g\to g}
 +\frac{q_{s,g}^+}{u_{s,g}^+}-L_{s,g}.
\tag{7}
\]

Here $L_s$ enters $\mathcal A_{\perp,s}$ as an extra removal $+L_{s,g}u$; the
implementation subtracts it from the physical self scattering. Equation (7)
uses that physical self scattering, so $L$ is subtracted only once. Division
in (7) requires $u_{s,g,i}^+>0$ in every active region; the implementation
stops otherwise. A transport correction changes $\Sigma_t$ and
$\Sigma_{s0,g\to g}$ by the same amount and cancels in (7).

Equations (5)–(7) use the same frozen fission source. Replacing it with
$\mathcal F_su_s^+$ would define a different nonlinear map.

Equation (5) is linear in its right-hand side, so $u^+$ and $q^+$ scale
together with $\rho$ and with the amplitude of $p$. The response $d^+$
therefore depends only on $L$ and on the direction of $a$. The outputs of the
map below do not depend on the input $\rho$ or on the global normalization of
$a$; $\rho$ is carried in $x$ so that (13) measures the change of $k$ between
successive maps.

## 4. Reduced axial problem

Project the radial response into the fixed space:

\[
D_{s,g}^+
=B_g^TW\operatorname{diag}(d_{\perp,s,g}^+)B_g,
\qquad
D_{s,g,ab}^+=\sum_iw_iB_{g,ia}\,d_{\perp,s,g,i}^+\,B_{g,ib}.
\tag{8}
\]

Write the angular approximation as
\(\psi_{g,i}(z,\mu_n)=\sum_a B_{g,ia}A_{g,a,n}(z)\), and its modal
Legendre moments as \(\alpha_{g,\ell}(z)=\sum_n w_nP_\ell(\mu_n)A_{g,n}(z)\).
The quadrature weights satisfy \(\sum_nw_n=2\) (Gauss–Legendre on
\([-1,1]\)), which gives the factors \(1/2\) below.
With \(T_g=B_g^TW\Sigma_{t,g}B_g\),
\(S_{\ell,h\to g}=B_g^TW\Sigma_{s,\ell,h\to g}B_h\) and
\(F_{h\to g}=B_g^TW\chi_g\nu\Sigma_{f,h}B_h\) (summed over fission
components where required), the reduced angular equation is

\[
\mu_n M_g\frac{dA_{g,n}}{dz}+T_gA_{g,n}
+\frac12D^+_{s(z),g}\alpha_{g,0}
=\sum_{h,\ell}\frac{2\ell+1}{2}P_\ell(\mu_n)
 S_{\ell,h\to g}\alpha_{h,\ell}
+\frac{\rho^+}{2}\sum_hF_{h\to g}\alpha_{h,0}.
\tag{8a}
\]

Restricting $\alpha_{g,0}$ to zone $s$ gives the coordinates of (3):
$a_{s,g}=\mathcal R_s\alpha_{g,0}$, up to the global normalization.

The actual within-group solve moves self scattering to the left; off-group
scattering and fission enter its iterated source. The radial response acts
only in the P0 angular moment. `SPOT1P64` forms every matrix above with the
normalized weights of section 1. It retains the full mass/Gram matrix, uses
S_N quadrature and diamond spatial differencing, and solves the end-boundary
problem. D4 has vacuum axial ends. The three physical material/snapshot zones
can contain more than three axial numerical cells; numerical refinement does
not create additional snapshots. Section 8 lists the opt-in terms that change
(8a) on the D4-A main line.

This eigenproblem gives $\Phi^+$, $k^+$, and new coordinates through (3).
The returned leakage is the integrated axial current balance

\[
L_{s,g}^+
=
\frac{\displaystyle
 \sum_{f\mapsto s}\sum_i V_i
 (J^z_{g,i,f+1/2}-J^z_{g,i,f-1/2})}
{\displaystyle
 \sum_{f\mapsto s}\sum_i V_i\Delta z_f\Phi^+_{g,i,f}}.
\tag{9}
\]

Equation (9) is an identity for the saved integrated current and scalar flux.
Using that one coefficient for every radial region of a zone/group
in (5) is a spatial closure approximation. Representing transverse transport
in (8a) by the scalar-balance response acting only on P0 is another closure
approximation. Neither coefficient is empirically fitted.

These approximations are distinct from POD truncation. Increasing to a full
physical radial basis removes the trial-space restriction but retains the
2D/1D closures. Full rank of the snapshot matrix need not be physical full rank.
An outer fixed point therefore establishes consistency of this discrete map,
not equivalence to the full three-dimensional transport equation. Rank, mesh,
angle and same-data 3D comparisons address different error sources.

There is an additional qualification for a **frozen-response** physical-basis
test. With the diagonal coordinate basis, all material, scattering, fission
and frozen radial-response matrices in (8a) are diagonal in radial region.
The axial streaming and vacuum boundary conditions also act within each
region. Thus this particular frozen eigenproblem splits into independent
radial-column blocks:

\[
  [\mathcal A_{z,i}(d_i)-\mathcal S_i]\psi_i
  =\rho\,\mathcal F_i\psi_i,\qquad i=1,\ldots,N_r.
\tag{8b}
\]

The global k, normalization and acceleration couple the numerical iteration,
but do not supply missing off-diagonal physical transport to (8b). A nonzero
solution in several fission-producing blocks requires a common eigenvalue
of those blocks. For a block with zero fission operator, an invertible
left-hand operator implies zero flux; a singular block instead requires a
nullspace analysis. Neither invertibility nor a common block spectrum follows
from the existence of the rank-restricted eigenpair.

This does not invalidate the declared reduced method. It limits the use of
an independently frozen full-coordinate eigenproblem as a physical reference
for it. Numerical rank sensitivity, when a terminal exists, remains a
property of that frozen operator. A coupled full-order reference must also
qualify how radial source exchange, block compatibility and positive active
flux are maintained when the response is updated through (5)–(7).

The later studies of these closures (manufactured coupled references,
conservative network projections, native radial and axial responses, and the
full native oblique-track operator) did not change the
default equations (5)–(9). Section 8 describes the opt-in operator adopted for
the D4-A main line.

## 5. Fixed-point equation

Equations (3)–(9), excluding the test problem (8b), define

\[
G:(a,\rho,L)\mapsto(a^+,\rho^+,L^+).
\tag{10}
\]

The coupled solution satisfies

\[
G(x)-x=0.
\tag{11}
\]

The initial nonlinear method is direct Picard substitution:

\[
x^{m+1}=G(x^m).
\tag{12}
\]

No relaxation factor appears. If direct Picard is later shown not to
converge, another nonlinear solver may be studied against the same raw map;
it must not alter equations (5)–(10).

## 6. Three separate defects

For $x^+=G(x)$, use

\[
R_\rho=|\rho^+-\rho|,
\tag{13}
\]

\[
R_L=
\frac{\|L^+-L\|_\infty}
{\max(\|L^+\|_\infty,\|L\|_\infty)},
\tag{14}
\]

with an exact all-zero leakage branch, and, with $H_s$ the height of zone $s$,

\[
R_a^2=
\frac{\displaystyle
 \sum_{s,g}H_s\Delta a_{s,g}^TM_g\Delta a_{s,g}}
{\displaystyle
 \sum_{s,g}H_s(a_{s,g}^+)^TM_ga_{s,g}^+}.
\tag{15}
\]

The three defects are checked independently. They are not fitted, weighted
together, or used to rescale the state.

## 7. Numerical versus physical choices

Fixed physical/discretization inputs are geometry, materials, tracks,
snapshot set, POD basis, and rank. Updated physical state is $(a,\rho,L)$,
the radial solution, and the radial response.

Inner and outer tolerances define when the discrete equations and fixed point
are considered numerically resolved. An iteration cap is only a safety bound.
If a radial or axial inner solve reaches its cap without satisfying the
declared strict predicate, $G(x)$ has not been evaluated and the program
fails closed.

The generic map is illustrated by [SpotPicard.c2m](../data/SpotPicard.c2m).
The corrected D4-A rank-2 route of September 2026 used
[SpotStepR64.c2m](../data/SpotStepR64.c2m) and the
[D4 axial deck](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/d4a_rank2_picard_axial.x2m); it is
kept for historical replay through the
[D4-A quickstart](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/validation/iterative/D4A_CORRECTED_QUICKSTART.md). The
current D4-A and IRENA main line is described in section 8 and in
[MAIN_LINE.md](../MAIN_LINE.md).

Code locations: (6) and (7) are `SPOQFS`/`SPOQFSD` and `SPOLE2`/`SPOLE2D` in
[SPOT_LEAKAGE.f90](../src/SPOT_LEAKAGE.f90), called from
[SPOASM.f](../src/SPOASM.f); (8) and (8a) are the projected matrices and P0
radial term in [SPOT1P64.f90](../src/SPOT1P64.f90); (3) and (9) are in
[SPOSTATE.f90](../src/SPOSTATE.f90), with (9) evaluated by `SPOLE1D`;
(13)–(15) are in [SPOXCONV.f90](../src/SPOXCONV.f90).

The original leakage-current-density POD variant and this flux-space Galerkin
method are different formulations. The former's constraint-preserving SVD
theorem does not by itself establish the latter's full-space conservation or
physical accuracy. See the [validation plan](https://github.com/arbreCui/dragon-spot-pod/blob/legacy-20261213/SPOT_doc/validation_plan.md) for the
comparisons required by the current formulation.

## 8. D4-A rank-3 main line (opt-in)

Since 2 December 2026 the D4-A main line, and the IRENA axial calculations
that reuse its basis, change three parts of the default map. Each part is
switched on explicitly; with the switches unset the main-line runtime
reproduces the production 12-layer D4-A probe bit for bit. Switches, commands and results are in
[MAIN_LINE.md](../MAIN_LINE.md) and [MAIN_LINE_DETAILS.md](MAIN_LINE_DETAILS.md).

**Basis.** For each group, $B_g$ is the $W$-orthonormalized set
$\{b_{g,1},o_g,\mathbf 1\}$ (Gram–Schmidt with the weights of section 1,
applied twice). Here $b_{g,1}$ is the first mode of the CLOSED/20 SPOT basis;
$o_g$ is the current-weighted regional first-order (odd) angular flux of the
group-coupled white-wall problem of zone 2, used for all three zones; and
$\mathbf 1$ is the constant. The basis is supplied directly, not computed by
(1), so $r_g=3$ is not a truncation order of (1). Because $\mathbf 1$ lies in
the span of $B_g$, the weighted sum of the physical equations is a
combination of the projected ones, so the projected solution keeps the
neutron balance over the cross-section.

**Radial action** (`SPOT_D4A_RADIAL_ACTION`). In (8a) the radial term
$\frac12D^+_{s,g}\alpha_{g,0}$, whose coefficient in row $(n,a)$ and column
$(m,b)$ is $\frac12w_mD^+_{s,g,ab}$, is replaced by

\[
\sum_{b,m}\mathcal P_{s,g}[(n,a),(m,b)]\,A_{g,b,m},
\qquad
\mathcal P_{s,g}[(n,a),(m,b)]
=\sum_{i,j}w_iB_{g,ia}\,\mathcal K_{s,g}[(n,i),(m,j)]\,B_{g,jb}.
\tag{16}
\]

$\mathcal K_{s,g}$ maps regional angular fluxes per axial ordinate to the net
internal radial outflow per unit area in the reference closed-white
directional calculation (370-group tracks, white walls closed, wall term
excluded). Its weighted column sums vanish,
$\sum_nw_n\sum_iw_i\mathcal K_{s,g}[(n,i),(m,j)]=0$, so the net radial
exchange is zero for any flux. Unlike $D^+$, $\mathcal P_{s,g}$ depends on
direction, so the radial exchange no longer acts only on P0. It is fixed per
zone and group and does not use $d^+$. With this option the axial problem no
longer depends on (5)–(7): the outputs $a^+$, $\rho^+$ and $L^+$ of $G$ do not
depend on the input state, so (12) reaches its fixed point after one map and
the next map confirms it.

**White-wall term** (`SPOT_D4A_WALL_P1`, with `SPOT_D4A_WALL_FACTOR`). The
left side of (8a) gains

\[
\frac{\mu_n}{\sum_kw_k\mu_k^2}
\sum_b\mathcal W_{g,ab}
\sum_mw_m\mu_m\frac{\sqrt{1-\mu_m^2}}{\pi}\,f_{s,g}(|\mu_m|)\,A_{g,b,m},
\qquad
\mathcal W_{g,ab}=\frac{P_{\rm wall}}{\sum_jV_j}\,
B_{g,i_{\rm wall}a}B_{g,i_{\rm wall}b},
\tag{17}
\]

where $i_{\rm wall}$ is the region along the white wall and $P_{\rm wall}$ is
the wall perimeter. White reflection returns neutrons with zero mean axial
cosine, so the axial first moment carried into the wall is lost;
$\sqrt{1-\mu^2}/\pi$ is the outward normal direction cosine averaged over
azimuth, counting inward directions as zero. Because $\sum_nw_n\mu_n=0$, (17)
leaves the scalar balance unchanged and acts only on the first moment.
Without `SPOT_D4A_WALL_FACTOR`, $f=1$. The main line uses $f$ per $|\mu|$
node, zone and group, matched group by group in a Gauss–Seidel sweep over
groups, so that the projected rank-3 first-order chain reproduces the
group-coupled first-order white-wall solution
([generator](../validation/d4_reference/d4a_wall_chain_factor_coupled.py)).
$f$ is therefore a matched closure coefficient; it does not follow from
(5)–(9).

**Kernel.** Since 2026-12-13 the production
[SPOT1P64.f90](../src/SPOT1P64.f90) carries all of these options; the D4-A
and IRENA copies that first held them were merged into it. The wall term
requires S8, 132 radial regions and a uniform axial mesh of at least 12
cells; the radial action requires S8, rank 2 or 3 and at most 370 groups.
Runtimes are linked by
[d4a_wall_p1_build.py](../validation/d4_reference/d4a_wall_p1_build.py) with
the `SPOASM.f` copy in `validation/d4_reference/d4a_wall_meshscope/`, which
reads the supplied basis (`SPOT_POD_BASIS_FILE`). The inputs are rebuilt by
[d4a_rank3_build.py](../validation/d4_reference/d4a_rank3_build.py).
