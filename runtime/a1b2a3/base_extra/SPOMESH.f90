!DECK SPOMESH
subroutine SPOMESH(nentry,hentry,ientry,jentry,kentry)
  ! Compare a coarse SPOT scalar flux with the volume restriction of a
  ! strictly nested 2:1 fine SPOT scalar flux.
  !
  !   AXFLUX := SPOMESH: AXFLUX TRKAX AXFLUX_FINE TRKAX_FINE :: ;
  !
  ! The first flux object is modified only by adding diagnostic records.
  ! No fitted normalization, acceptance threshold, or flux correction is
  ! applied.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  implicit none

  integer, parameter :: nstate=40
  integer, intent(in) :: nentry,ientry(nentry),jentry(nentry)
  character(len=12), intent(in) :: hentry(nentry)
  type(c_ptr), intent(in) :: kentry(nentry)

  integer :: ifluxc(nstate),ifluxf(nstate),itrackc(nstate),itrackf(nstate)
  integer :: ngrp,nunkc,nunkf,nregc,nregf,nreg2d,nfloorc,nfloorf
  integer :: nsnap,ielem,ischm,iscat,ll4c,ll4f,ll5c,ll5f,nlf
  integer :: igr,i,ifloor,iregc,iregf1,iregf2,iunkc,iunkf1,iunkf2
  integer :: ilong,itylcm,indic,nitma,mat_mismatch,key_mismatch
  integer :: coarse_nonpositive,pair_nonpositive,worst_group
  integer :: pair_min_group,pair_min_region,pair_min_radial,pair_min_floor
  integer :: mesh_ratio
  integer, allocatable :: mat1dc(:),mat1df(:),matc(:),matf(:)
  integer, allocatable :: keyc(:),keyf(:)
  integer :: ncodec(2),ncodef(2),icodec(2),icodef(2)
  real, allocatable :: dzc(:),dzf(:),areac(:),areaf(:)
  real, allocatable :: volc(:),volf(:),phic(:),phif(:)
  real, allocatable :: uc(:),uf(:),wqc(:),wqf(:),plc(:),plf(:)
  real, allocatable :: l1_group(:)
  real :: zcodec(2),zcodef(2),epsc(5),epsf(5)
  double precision, allocatable :: group_mass(:),group_difference(:)
  double precision :: coarse_mass,fine_mass,pair_mass,total_difference
  double precision :: coarse_negative_mass,pair_negative_mass
  double precision :: pair_value,coarse_value,weightc,weightf1,weightf2
  double precision :: coarse_term,pair_term,difference_term
  double precision :: dz_pair_res,dz_half_res,vol_pair_res,vol_half_res
  double precision :: dz_pair_bound,vol_pair_bound
  double precision :: dz_pair_max,dz_half_max,vol_pair_max,vol_half_max
  double precision :: relative_l1,mass_ratio,pair_mass_ratio
  double precision :: coarse_negative_fraction
  double precision :: pair_negative_fraction,worst_group_weight
  double precision :: pair_minimum,group_relative
  double precision :: dflott
  real :: flott,out_dzr,out_dzh,out_vlr,out_vlh,out_l1,out_nrm
  real :: out_prm,out_wgt,out_cng,out_png,out_pmn
  character(len=4) :: text4,optionc,optionf
  character(len=12) :: signature,track_type
  type(c_ptr) :: jpfluxc,jpfluxf

  if (nentry /= 4) call XABORT('SPOMESH: FOUR ENTRIES EXPECTED.')
  if (any((ientry /= 1).and.(ientry /= 2))) &
    call XABORT('SPOMESH: LCM ENTRIES EXPECTED.')
  if ((jentry(1) /= 1).or.any(jentry(2:4) /= 2)) &
    call XABORT('SPOMESH: MODIFIABLE COARSE FLUX AND THREE INPUTS EXPECTED.')

  call require_record(kentry(1),'SIGNATURE',3,3,'COARSE FLUX')
  call LCMGTC(kentry(1),'SIGNATURE',12,signature)
  if (signature /= 'L_FLUX') &
    call XABORT('SPOMESH: INVALID COARSE FLUX '//trim(hentry(1))//'.')
  call require_record(kentry(2),'SIGNATURE',3,3,'COARSE TRACK')
  call LCMGTC(kentry(2),'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call XABORT('SPOMESH: COARSE L_TRACK EXPECTED.')
  call require_record(kentry(2),'TRACK-TYPE',3,3,'COARSE TRACK')
  call LCMGTC(kentry(2),'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call XABORT('SPOMESH: COARSE SPOT TRACK EXPECTED.')
  call require_record(kentry(3),'SIGNATURE',3,3,'FINE FLUX')
  call LCMGTC(kentry(3),'SIGNATURE',12,signature)
  if (signature /= 'L_FLUX') &
    call XABORT('SPOMESH: INVALID FINE FLUX '//trim(hentry(3))//'.')
  call require_record(kentry(4),'SIGNATURE',3,3,'FINE TRACK')
  call LCMGTC(kentry(4),'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call XABORT('SPOMESH: FINE L_TRACK EXPECTED.')
  call require_record(kentry(4),'TRACK-TYPE',3,3,'FINE TRACK')
  call LCMGTC(kentry(4),'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call XABORT('SPOMESH: FINE SPOT TRACK EXPECTED.')

  call require_record(kentry(1),'STATE-VECTOR',nstate,1,'COARSE FLUX')
  call LCMGET(kentry(1),'STATE-VECTOR',ifluxc)
  call require_record(kentry(2),'STATE-VECTOR',nstate,1,'COARSE TRACK')
  call LCMGET(kentry(2),'STATE-VECTOR',itrackc)
  call require_record(kentry(3),'STATE-VECTOR',nstate,1,'FINE FLUX')
  call LCMGET(kentry(3),'STATE-VECTOR',ifluxf)
  call require_record(kentry(4),'STATE-VECTOR',nstate,1,'FINE TRACK')
  call LCMGET(kentry(4),'STATE-VECTOR',itrackf)
  ngrp=ifluxc(1)
  nunkc=ifluxc(2)
  nunkf=ifluxf(2)
  nregc=itrackc(1)
  nregf=itrackf(1)
  nreg2d=itrackc(6)
  nfloorc=itrackc(7)
  nfloorf=itrackf(7)
  nsnap=itrackc(8)
  ielem=itrackc(9)
  ischm=itrackc(10)
  ll4c=itrackc(11)
  ll4f=itrackf(11)
  ll5c=itrackc(12)
  ll5f=itrackf(12)
  nlf=itrackc(15)
  iscat=itrackc(16)
  mesh_ratio=2

  if ((ngrp <= 0).or.(nunkc <= 0).or.(nunkf <= 0).or. &
      (nreg2d <= 0).or.(nfloorc <= 0).or.(nfloorf <= 0).or. &
      (nsnap <= 0).or.(iscat <= 0).or.(iscat > nlf).or.(nlf <= 0).or. &
      (mod(nlf,2) /= 0)) &
    call XABORT('SPOMESH: INVALID COARSE DIMENSIONS.')
  if ((ielem /= 1).or.(ischm /= 1)) &
    call XABORT('SPOMESH: IELEM=1 AND ISCHM=1 ARE REQUIRED.')
  if (ifluxf(1) /= ngrp) call XABORT('SPOMESH: ENERGY GROUP MISMATCH.')
  do i=1,nstate
    if (i == 2) cycle
    if (ifluxf(i) /= ifluxc(i)) &
      call XABORT('SPOMESH: FLUX STATE-VECTORS DIFFER EXCEPT FOR NUN.')
  enddo
  if (nfloorf /= mesh_ratio*nfloorc) &
    call XABORT('SPOMESH: FINE TRACK IS NOT A 2:1 AXIAL REFINEMENT.')
  do i=1,nstate
    select case(i)
    case(1,2,7,11,12)
      cycle
    case default
      if (itrackf(i) /= itrackc(i)) &
        call XABORT('SPOMESH: NON-MESH TRACK STATE-VECTORS DIFFER.')
    end select
  enddo
  if ((nregc /= nreg2d*nfloorc).or.(nregf /= nreg2d*nfloorf)) &
    call XABORT('SPOMESH: INVALID REGION LAYOUT.')
  if ((ll4c /= nreg2d*iscat*ielem*nfloorc).or. &
      (ll4f /= nreg2d*iscat*ielem*nfloorf).or. &
      (ll5c /= nreg2d*(nfloorc+1)).or. &
      (ll5f /= nreg2d*(nfloorf+1))) &
    call XABORT('SPOMESH: INVALID SPOT UNKNOWN OFFSETS.')
  if ((nunkc /= itrackc(2)).or.(nunkf /= itrackf(2)).or. &
      (nunkc /= nreg2d*(iscat*ielem*nfloorc+nfloorc+1+nlf)).or. &
      (nunkf /= nreg2d*(iscat*ielem*nfloorf+nfloorf+1+nlf))) &
    call XABORT('SPOMESH: INVALID SPOT UNKNOWN COUNTS.')

  call require_record(kentry(2),'NCODE',2,1,'COARSE TRACK')
  call LCMGET(kentry(2),'NCODE',ncodec)
  call require_record(kentry(4),'NCODE',2,1,'FINE TRACK')
  call LCMGET(kentry(4),'NCODE',ncodef)
  call require_record(kentry(2),'ICODE',2,1,'COARSE TRACK')
  call LCMGET(kentry(2),'ICODE',icodec)
  call require_record(kentry(4),'ICODE',2,1,'FINE TRACK')
  call LCMGET(kentry(4),'ICODE',icodef)
  call require_record(kentry(2),'ZCODE',2,2,'COARSE TRACK')
  call LCMGET(kentry(2),'ZCODE',zcodec)
  call require_record(kentry(4),'ZCODE',2,2,'FINE TRACK')
  call LCMGET(kentry(4),'ZCODE',zcodef)
  if (any(.not.ieee_is_finite(zcodec)).or. &
      any(.not.ieee_is_finite(zcodef))) &
    call XABORT('SPOMESH: NON-FINITE TRACK BOUNDARY COEFFICIENT.')
  if (any(ncodec /= ncodef).or.any(icodec /= icodef).or. &
      (.not.same_real_bits(zcodec,zcodef))) &
    call XABORT('SPOMESH: TRACK BOUNDARY DATA DIFFER.')

  allocate(uc(nlf),uf(nlf),wqc(nlf),wqf(nlf))
  allocate(plc(iscat*nlf),plf(iscat*nlf))
  call require_record(kentry(2),'U',nlf,2,'COARSE TRACK')
  call LCMGET(kentry(2),'U',uc)
  call require_record(kentry(4),'U',nlf,2,'FINE TRACK')
  call LCMGET(kentry(4),'U',uf)
  call require_record(kentry(2),'W',nlf,2,'COARSE TRACK')
  call LCMGET(kentry(2),'W',wqc)
  call require_record(kentry(4),'W',nlf,2,'FINE TRACK')
  call LCMGET(kentry(4),'W',wqf)
  call require_record(kentry(2),'PL',iscat*nlf,2,'COARSE TRACK')
  call LCMGET(kentry(2),'PL',plc)
  call require_record(kentry(4),'PL',iscat*nlf,2,'FINE TRACK')
  call LCMGET(kentry(4),'PL',plf)
  if (any(.not.ieee_is_finite(uc)).or.any(.not.ieee_is_finite(uf)).or. &
      any(.not.ieee_is_finite(wqc)).or.any(.not.ieee_is_finite(wqf)).or. &
      any(.not.ieee_is_finite(plc)).or.any(.not.ieee_is_finite(plf))) &
    call XABORT('SPOMESH: NON-FINITE TRACK QUADRATURE DATA.')
  if ((.not.same_real_bits(uc,uf)).or. &
      (.not.same_real_bits(wqc,wqf)).or. &
      (.not.same_real_bits(plc,plf))) &
    call XABORT('SPOMESH: TRACK QUADRATURE DATA DIFFER.')
  deallocate(plf,plc,wqf,wqc,uf,uc)

  call require_record(kentry(1),'OPTION',1,3,'COARSE FLUX')
  call LCMGTC(kentry(1),'OPTION',4,optionc)
  call require_record(kentry(3),'OPTION',1,3,'FINE FLUX')
  call LCMGTC(kentry(3),'OPTION',4,optionf)
  call require_record(kentry(1),'EPS-CONVERGE',5,2,'COARSE FLUX')
  call LCMGET(kentry(1),'EPS-CONVERGE',epsc)
  call require_record(kentry(3),'EPS-CONVERGE',5,2,'FINE FLUX')
  call LCMGET(kentry(3),'EPS-CONVERGE',epsf)
  if (any(.not.ieee_is_finite(epsc)).or. &
      any(.not.ieee_is_finite(epsf))) &
    call XABORT('SPOMESH: NON-FINITE FLUX CONVERGENCE DATA.')
  if ((optionc /= optionf).or.(.not.same_real_bits(epsc,epsf))) &
    call XABORT('SPOMESH: FLUX SOLUTION CONVENTIONS DIFFER.')

  allocate(mat1dc(nfloorc),mat1df(nfloorf),dzc(nfloorc),dzf(nfloorf))
  allocate(matc(nregc),matf(nregf),keyc(nregc),keyf(nregf))
  allocate(areac(nreg2d),areaf(nreg2d))
  allocate(volc(nregc),volf(nregf),phic(nunkc),phif(nunkf))
  allocate(l1_group(ngrp),group_mass(ngrp),group_difference(ngrp))
  call require_record(kentry(2),'MAT1D',nfloorc,1,'COARSE TRACK')
  call LCMGET(kentry(2),'MAT1D',mat1dc)
  call require_record(kentry(4),'MAT1D',nfloorf,1,'FINE TRACK')
  call LCMGET(kentry(4),'MAT1D',mat1df)
  call require_record(kentry(2),'VOL1D',nfloorc,2,'COARSE TRACK')
  call LCMGET(kentry(2),'VOL1D',dzc)
  call require_record(kentry(4),'VOL1D',nfloorf,2,'FINE TRACK')
  call LCMGET(kentry(4),'VOL1D',dzf)
  call require_record(kentry(2),'AREA2D',nreg2d,2,'COARSE TRACK')
  call LCMGET(kentry(2),'AREA2D',areac)
  call require_record(kentry(4),'AREA2D',nreg2d,2,'FINE TRACK')
  call LCMGET(kentry(4),'AREA2D',areaf)
  call require_record(kentry(2),'MATCOD',nregc,1,'COARSE TRACK')
  call LCMGET(kentry(2),'MATCOD',matc)
  call require_record(kentry(4),'MATCOD',nregf,1,'FINE TRACK')
  call LCMGET(kentry(4),'MATCOD',matf)
  call require_record(kentry(2),'KEYFLX',nregc,1,'COARSE TRACK')
  call LCMGET(kentry(2),'KEYFLX',keyc)
  call require_record(kentry(4),'KEYFLX',nregf,1,'FINE TRACK')
  call LCMGET(kentry(4),'KEYFLX',keyf)
  call require_record(kentry(2),'VOLUME',nregc,2,'COARSE TRACK')
  call LCMGET(kentry(2),'VOLUME',volc)
  call require_record(kentry(4),'VOLUME',nregf,2,'FINE TRACK')
  call LCMGET(kentry(4),'VOLUME',volf)
  if (any(.not.ieee_is_finite(areac)).or. &
      any(.not.ieee_is_finite(areaf)).or. &
      any(areac <= 0.0).or.any(areaf <= 0.0)) &
    call XABORT('SPOMESH: NON-FINITE OR NONPOSITIVE AREA2D.')
  if (.not.same_real_bits(areac,areaf)) &
    call XABORT('SPOMESH: COARSE/FINE AREA2D STORED BITS DIFFER.')
  if (any(.not.ieee_is_finite(dzc)).or. &
      any(.not.ieee_is_finite(dzf)).or. &
      any(.not.ieee_is_finite(volc)).or. &
      any(.not.ieee_is_finite(volf))) &
    call XABORT('SPOMESH: NON-FINITE FLOOR WIDTH OR VOLUME.')
  if (any(dzc <= 0.0).or.any(dzf <= 0.0).or. &
      any(volc <= 0.0).or.any(volf <= 0.0)) &
    call XABORT('SPOMESH: NONPOSITIVE FLOOR WIDTH OR VOLUME.')
  if (any(mat1dc < 1).or.any(mat1dc > nsnap).or. &
      any(mat1df < 1).or.any(mat1df > nsnap)) &
    call XABORT('SPOMESH: INVALID SNAPSHOT FLOOR MAP.')

  dz_pair_max=0.0d0
  dz_half_max=0.0d0
  do ifloor=1,nfloorc
    if ((mat1df(2*ifloor-1) /= mat1dc(ifloor)).or. &
        (mat1df(2*ifloor) /= mat1dc(ifloor))) &
      call XABORT('SPOMESH: SNAPSHOT FLOOR MAP IS NOT STRICTLY NESTED.')
    ! A stored single x encloses its round-to-nearest source value in
    ! [x-0.5*SPACING(x),x+0.5*SPACING(x)].  Pair conservation is
    ! admissible exactly when the coarse interval overlaps the sum of
    ! the two fine intervals; no empirical tolerance is used.
    dz_pair_res=abs(dble(dzf(2*ifloor-1))+dble(dzf(2*ifloor))- &
      dble(dzc(ifloor)))
    dz_pair_bound=0.5d0*(dble(spacing(dzc(ifloor)))+ &
      dble(spacing(dzf(2*ifloor-1)))+ &
      dble(spacing(dzf(2*ifloor))))
    if (dz_pair_res > dz_pair_bound) &
      call XABORT('SPOMESH: FLOOR WIDTH PAIR IS NOT CONSERVATIVE.')
    dz_pair_res=dz_pair_res/dble(dzc(ifloor))
    dz_half_res=abs(dble(dzf(2*ifloor-1))-dble(dzf(2*ifloor)))/ &
      dble(dzc(ifloor))
    dz_pair_max=max(dz_pair_max,dz_pair_res)
    dz_half_max=max(dz_half_max,dz_half_res)
  enddo

  mat_mismatch=0
  key_mismatch=0
  vol_pair_max=0.0d0
  vol_half_max=0.0d0
  do i=1,nreg2d
    do ifloor=1,nfloorc
      iregc=(i-1)*nfloorc+ifloor
      iregf1=(i-1)*nfloorf+2*ifloor-1
      iregf2=iregf1+1
      if ((matf(iregf1) /= matc(iregc)).or. &
          (matf(iregf2) /= matc(iregc))) mat_mismatch=mat_mismatch+1
      if ((keyc(iregc) /= 1+(iregc-1)*ielem*iscat).or. &
          (keyf(iregf1) /= 1+(iregf1-1)*ielem*iscat).or. &
          (keyf(iregf2) /= 1+(iregf2-1)*ielem*iscat)) &
        key_mismatch=key_mismatch+1
      vol_pair_res=abs(dble(volf(iregf1))+dble(volf(iregf2))- &
        dble(volc(iregc)))
      vol_pair_bound=0.5d0*(dble(spacing(volc(iregc)))+ &
        dble(spacing(volf(iregf1)))+dble(spacing(volf(iregf2))))
      if (vol_pair_res > vol_pair_bound) &
        call XABORT('SPOMESH: VOLUME PAIR IS NOT CONSERVATIVE.')
      vol_pair_res=vol_pair_res/dble(volc(iregc))
      vol_half_res=abs(dble(volf(iregf1))-dble(volf(iregf2)))/ &
        dble(volc(iregc))
      vol_pair_max=max(vol_pair_max,vol_pair_res)
      vol_half_max=max(vol_half_max,vol_half_res)
    enddo
  enddo
  if (mat_mismatch /= 0) call XABORT('SPOMESH: MATERIAL MAP MISMATCH.')
  if (key_mismatch /= 0) call XABORT('SPOMESH: SCALAR KEY LAYOUT MISMATCH.')

  jpfluxc=LCMGID(kentry(1),'FLUX')
  jpfluxf=LCMGID(kentry(3),'FLUX')
  coarse_mass=0.0d0
  fine_mass=0.0d0
  pair_mass=0.0d0
  total_difference=0.0d0
  coarse_negative_mass=0.0d0
  pair_negative_mass=0.0d0
  coarse_nonpositive=0
  pair_nonpositive=0
  pair_minimum=huge(pair_minimum)
  pair_min_group=0
  pair_min_region=0
  pair_min_radial=0
  pair_min_floor=0
  group_mass=0.0d0
  group_difference=0.0d0

  do igr=1,ngrp
    call LCMLEL(jpfluxc,igr,ilong,itylcm)
    if ((ilong /= nunkc).or.(itylcm /= 2)) &
      call XABORT('SPOMESH: INVALID COARSE GROUP FLUX.')
    call LCMLEL(jpfluxf,igr,ilong,itylcm)
    if ((ilong /= nunkf).or.(itylcm /= 2)) &
      call XABORT('SPOMESH: INVALID FINE GROUP FLUX.')
    call LCMGDL(jpfluxc,igr,phic)
    call LCMGDL(jpfluxf,igr,phif)
    if (any(.not.ieee_is_finite(phic)).or. &
        any(.not.ieee_is_finite(phif))) &
      call XABORT('SPOMESH: NON-FINITE FLUX.')

    do i=1,nreg2d
      do ifloor=1,nfloorc
        iregc=(i-1)*nfloorc+ifloor
        if (matc(iregc) <= 0) cycle
        iregf1=(i-1)*nfloorf+2*ifloor-1
        iregf2=iregf1+1
        iunkc=keyc(iregc)
        iunkf1=keyf(iregf1)
        iunkf2=keyf(iregf2)
        if ((iunkc <= 0).or.(iunkc > nunkc).or. &
            (iunkf1 <= 0).or.(iunkf1 > nunkf).or. &
            (iunkf2 <= 0).or.(iunkf2 > nunkf)) &
          call XABORT('SPOMESH: SCALAR FLUX KEY OVERFLOW.')
        weightc=dble(volc(iregc))
        weightf1=dble(volf(iregf1))
        weightf2=dble(volf(iregf2))
        coarse_value=dble(phic(iunkc))
        pair_value=(weightf1*dble(phif(iunkf1))+ &
          weightf2*dble(phif(iunkf2)))/(weightf1+weightf2)

        coarse_term=weightc*abs(coarse_value)
        pair_term=weightc*abs(pair_value)
        difference_term=weightc*abs(pair_value-coarse_value)
        group_mass(igr)=group_mass(igr)+coarse_term
        group_difference(igr)=group_difference(igr)+difference_term
        coarse_mass=coarse_mass+coarse_term
        pair_mass=pair_mass+pair_term
        total_difference=total_difference+difference_term
        fine_mass=fine_mass+weightf1*abs(dble(phif(iunkf1)))+ &
          weightf2*abs(dble(phif(iunkf2)))
        if (coarse_value <= 0.0d0) then
          coarse_nonpositive=coarse_nonpositive+1
          coarse_negative_mass=coarse_negative_mass+ &
            weightc*abs(coarse_value)
        endif
        if (pair_value <= 0.0d0) then
          pair_nonpositive=pair_nonpositive+1
          pair_negative_mass=pair_negative_mass+weightc*abs(pair_value)
        endif
        if (pair_value < pair_minimum) then
          pair_minimum=pair_value
          pair_min_group=igr
          pair_min_region=iregc
          pair_min_radial=i
          pair_min_floor=ifloor
        endif
      enddo
    enddo
  enddo

  if (.not.ieee_is_finite(coarse_mass).or. &
      .not.ieee_is_finite(fine_mass).or. &
      .not.ieee_is_finite(pair_mass).or. &
      .not.ieee_is_finite(total_difference).or. &
      .not.ieee_is_finite(coarse_negative_mass).or. &
      .not.ieee_is_finite(pair_negative_mass).or. &
      any(.not.ieee_is_finite(group_mass)).or. &
      any(.not.ieee_is_finite(group_difference))) &
    call XABORT('SPOMESH: NON-FINITE FLUX MASS ACCUMULATION.')
  if ((coarse_mass <= 0.0d0).or.(fine_mass <= 0.0d0).or. &
      (pair_mass <= 0.0d0)) &
    call XABORT('SPOMESH: ZERO FLUX L1 MASS.')
  if (any(group_mass <= 0.0d0)) &
    call XABORT('SPOMESH: ZERO COARSE GROUP L1 MASS.')
  if (pair_min_group == 0) call XABORT('SPOMESH: NO ACTIVE FLUX CELL.')
  ! The reported masses permit the mathematical check
  ! |PAIR/COARSE-1| <= REL-L1.  It is not used as a floating-point gate:
  ! independently accumulated sums can differ by their rounding errors.

  worst_group=1
  do igr=1,ngrp
    group_relative=group_difference(igr)/group_mass(igr)
    l1_group(igr)=real(group_relative)
    if (group_relative > group_difference(worst_group)/ &
        group_mass(worst_group)) worst_group=igr
  enddo
  relative_l1=total_difference/coarse_mass
  mass_ratio=fine_mass/coarse_mass
  pair_mass_ratio=pair_mass/coarse_mass
  coarse_negative_fraction=coarse_negative_mass/coarse_mass
  pair_negative_fraction=pair_negative_mass/pair_mass
  worst_group_weight=group_mass(worst_group)/coarse_mass
  if (.not.ieee_is_finite(relative_l1).or. &
      .not.ieee_is_finite(mass_ratio).or. &
      .not.ieee_is_finite(pair_mass_ratio).or. &
      .not.ieee_is_finite(coarse_negative_fraction).or. &
      .not.ieee_is_finite(pair_negative_fraction).or. &
      .not.ieee_is_finite(pair_minimum).or. &
      .not.ieee_is_finite(worst_group_weight).or. &
      .not.ieee_is_finite(dz_pair_max).or. &
      .not.ieee_is_finite(dz_half_max).or. &
      .not.ieee_is_finite(vol_pair_max).or. &
      .not.ieee_is_finite(vol_half_max)) &
    call XABORT('SPOMESH: NON-FINITE DIAGNOSTIC.')

  out_dzr=real(dz_pair_max)
  out_dzh=real(dz_half_max)
  out_vlr=real(vol_pair_max)
  out_vlh=real(vol_half_max)
  out_l1=real(relative_l1)
  out_nrm=real(mass_ratio)
  out_prm=real(pair_mass_ratio)
  out_wgt=real(worst_group_weight)
  out_cng=real(coarse_negative_fraction)
  out_png=real(pair_negative_fraction)
  out_pmn=real(pair_minimum)
  if (.not.ieee_is_finite(out_dzr).or. &
      .not.ieee_is_finite(out_dzh).or. &
      .not.ieee_is_finite(out_vlr).or. &
      .not.ieee_is_finite(out_vlh).or. &
      .not.ieee_is_finite(out_l1).or. &
      .not.ieee_is_finite(out_nrm).or. &
      .not.ieee_is_finite(out_prm).or. &
      .not.ieee_is_finite(out_wgt).or. &
      .not.ieee_is_finite(out_cng).or. &
      .not.ieee_is_finite(out_png).or. &
      .not.ieee_is_finite(out_pmn).or. &
      any(.not.ieee_is_finite(l1_group))) &
    call XABORT('SPOMESH: NON-FINITE SINGLE-PRECISION OUTPUT.')
  call LCMPUT(kentry(1),'SPOT-MSH-RAT',1,1,mesh_ratio)
  call LCMPUT(kentry(1),'SPOT-MSH-MAT',1,1,mat_mismatch)
  call LCMPUT(kentry(1),'SPOT-MSH-KEY',1,1,key_mismatch)
  call LCMPUT(kentry(1),'SPOT-MSH-DZR',1,2,out_dzr)
  call LCMPUT(kentry(1),'SPOT-MSH-DZH',1,2,out_dzh)
  call LCMPUT(kentry(1),'SPOT-MSH-VLR',1,2,out_vlr)
  call LCMPUT(kentry(1),'SPOT-MSH-VLH',1,2,out_vlh)
  call LCMPUT(kentry(1),'SPOT-MSH-L1',1,2,out_l1)
  call LCMPUT(kentry(1),'SPOT-MSH-L1G',ngrp,2,l1_group)
  call LCMPUT(kentry(1),'SPOT-MSH-WGR',1,1,worst_group)
  call LCMPUT(kentry(1),'SPOT-MSH-WGT',1,2,out_wgt)
  call LCMPUT(kentry(1),'SPOT-MSH-NRM',1,2,out_nrm)
  call LCMPUT(kentry(1),'SPOT-MSH-PRM',1,2,out_prm)
  call LCMPUT(kentry(1),'SPOT-MSH-CNP',1,1,coarse_nonpositive)
  call LCMPUT(kentry(1),'SPOT-MSH-PNP',1,1,pair_nonpositive)
  call LCMPUT(kentry(1),'SPOT-MSH-CNG',1,2,out_cng)
  call LCMPUT(kentry(1),'SPOT-MSH-PNG',1,2,out_png)
  call LCMPUT(kentry(1),'SPOT-MSH-PMN',1,2,out_pmn)
  call LCMPUT(kentry(1),'SPOT-MSH-PMG',1,1,pair_min_group)
  call LCMPUT(kentry(1),'SPOT-MSH-PMR',1,1,pair_min_region)
  call LCMPUT(kentry(1),'SPOT-MSH-PRI',1,1,pair_min_radial)
  call LCMPUT(kentry(1),'SPOT-MSH-PFL',1,1,pair_min_floor)

  write(6,'(A,2I8,2I6)') 'SPOMESH MAP NFLOOR-C/F MAT/KEY ', &
    nfloorc,nfloorf,mat_mismatch,key_mismatch
  write(6,'(A,1P,4E13.5)') 'SPOMESH MAP DZR/DZH/VLR/VLH ', &
    out_dzr,out_dzh,out_vlr,out_vlh
  write(6,'(A,1P,3E13.5,I7,1P,E13.5)') &
    'SPOMESH REL-L1/FINE-MASS/WORST-L1 G/WEIGHT ',out_l1,out_nrm, &
    l1_group(worst_group),worst_group,out_wgt
  write(6,'(A,1P,E13.5)') 'SPOMESH PAIR/COARSE-L1-MASS ',out_prm
  write(6,'(A,2I9,1P,2E13.5)') &
    'SPOMESH POS CNP/PNP CNEG/PNEG ',coarse_nonpositive, &
    pair_nonpositive,out_cng,out_png
  write(6,'(A,1P,E13.5,0P,4I8)') &
    'SPOMESH PAIR-MIN G/FLAT/RAD/FLOOR ',out_pmn,pair_min_group, &
    pair_min_region,pair_min_radial,pair_min_floor

  call REDGET(indic,nitma,flott,text4,dflott)
  if ((indic /= 3).or.(text4 /= ';')) &
    call XABORT('SPOMESH: ; CHARACTER EXPECTED.')
  deallocate(group_difference,group_mass,l1_group,phif,phic,volf,volc)
  deallocate(areaf,areac,keyf,keyc,matf,matc,dzf,dzc,mat1df,mat1dc)

contains

  subroutine require_record(ip,name,expected_length,expected_type,owner)
    implicit none
    type(c_ptr), intent(in) :: ip
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: expected_length,expected_type
    integer :: actual_length,actual_type

    call LCMLEN(ip,name,actual_length,actual_type)
    if ((actual_length /= expected_length).or. &
        (actual_type /= expected_type)) &
      call XABORT('SPOMESH: INVALID '//trim(owner)//' '// &
        trim(name)//' RECORD.')
  end subroutine require_record

  logical function same_real_bits(left,right)
    implicit none
    real, intent(in) :: left(:),right(:)

    if (size(left) /= size(right)) then
      same_real_bits=.false.
    else
      same_real_bits=all(transfer(left,0,size(left)) == &
        transfer(right,0,size(right)))
    endif
  end function same_real_bits

end subroutine SPOMESH
