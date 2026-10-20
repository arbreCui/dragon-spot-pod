!DECK SPOFDEV
subroutine SPOFDEV(nentry,hentry,ientry,jentry,kentry)
  ! Compare the archived radial fission source with the source obtained by
  ! restricting the current global axial flux to each snapshot plane.
  ! Both sources are normalized by one scalar per plane, so this audit tests
  ! their multigroup spatial shape rather than the arbitrary flux amplitude.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  implicit none

  integer, parameter :: nstate=40
  integer, intent(in) :: nentry,ientry(nentry),jentry(nentry)
  character(len=12), intent(in) :: hentry(nentry)
  type(c_ptr), intent(in) :: kentry(nentry)

  integer :: iflux(nstate),itrack(nstate),imacro(nstate),itrack2d(nstate)
  integer :: ngrp,nreg,nunk,nreg2d,nfloor,nsnap,nmix,nmix2d,nfis
  integer :: nunk2d,igr,jgr,ireg,i,ifloor,isnap,ibm,ifis
  integer :: ilong,itylcm,indic,nitma
  integer, allocatable :: key3d(:),mat3d(:),mat1d(:)
  integer, allocatable :: key2d(:),mat2d(:)
  real, allocatable :: volume3d(:),volume2d(:),u3d(:),u2d(:)
  real, allocatable :: phi2d(:,:),phiax(:,:),q2d(:,:),qax(:,:)
  real, allocatable :: chi(:,:,:),nufis(:,:,:),dev_l2(:),dev_max(:)
  real :: flott,fis2d,fisax,weight
  real(kind=dp) :: norm2d,normax,dnum,dden,dmax,dref
  double precision :: dflott
  character(len=4) :: text4
  character(len=12) :: signature,track_type
  type(c_ptr) :: jpax,jptracks,jpfluxes,jpmacro
  type(c_ptr) :: kptrack,kpflux,jpplane,kpmacro

  if (nentry /= 4) call XABORT('SPOFDEV: FOUR ENTRIES EXPECTED.')
  if (any((ientry /= 1).and.(ientry /= 2))) &
    call XABORT('SPOFDEV: LCM ENTRIES EXPECTED.')
  if ((jentry(1) /= 1).or.any(jentry(2:4) /= 2)) &
    call XABORT('SPOFDEV: MODIFIABLE FLUX AND THREE INPUTS EXPECTED.')

  call LCMGTC(kentry(1),'SIGNATURE',12,signature)
  if (signature /= 'L_FLUX') call XABORT('SPOFDEV: L_FLUX EXPECTED.')
  call LCMGTC(kentry(2),'SIGNATURE',12,signature)
  if (signature /= 'L_ARCHIVE') call XABORT('SPOFDEV: L_ARCHIVE EXPECTED.')
  call LCMGTC(kentry(3),'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call XABORT('SPOFDEV: L_TRACK EXPECTED.')
  call LCMGTC(kentry(3),'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call XABORT('SPOFDEV: SPOT TRACK EXPECTED.')
  call LCMGTC(kentry(4),'SIGNATURE',12,signature)
  if (signature /= 'L_MACROLIB') &
    call XABORT('SPOFDEV: L_MACROLIB EXPECTED.')

  call LCMGET(kentry(1),'STATE-VECTOR',iflux)
  call LCMGET(kentry(3),'STATE-VECTOR',itrack)
  call LCMGET(kentry(4),'STATE-VECTOR',imacro)
  call LCMGET(kentry(2),'LISTDIM',nsnap)
  ngrp=iflux(1)
  nunk=iflux(2)
  nreg=itrack(1)
  nreg2d=itrack(6)
  nfloor=itrack(7)
  nmix=imacro(2)
  nfis=imacro(4)
  if ((ngrp <= 0).or.(ngrp /= imacro(1)).or.(nunk /= itrack(2)).or. &
      (nreg /= nreg2d*nfloor).or.(nsnap /= itrack(8)).or. &
      (nsnap <= 0).or.(mod(nmix,nsnap) /= 0).or.(nfis <= 0)) &
    call XABORT('SPOFDEV: INCONSISTENT GLOBAL DIMENSIONS.')
  nmix2d=nmix/nsnap

  allocate(key3d(nreg),mat3d(nreg),mat1d(nfloor),volume3d(nreg))
  allocate(u3d(nunk),chi(nmix,nfis,ngrp),nufis(nmix,nfis,ngrp))
  allocate(dev_l2(nsnap),dev_max(nsnap))
  call LCMGET(kentry(3),'KEYFLX',key3d)
  call LCMGET(kentry(3),'MATCOD',mat3d)
  call LCMGET(kentry(3),'MAT1D',mat1d)
  call LCMGET(kentry(3),'VOLUME',volume3d)
  jpax=LCMGID(kentry(1),'FLUX')
  jptracks=LCMGID(kentry(2),'TRACK')
  jpfluxes=LCMGID(kentry(2),'FLUX')
  jpmacro=LCMGID(kentry(4),'GROUP')

  do igr=1,ngrp
    kpmacro=LCMGIL(jpmacro,igr)
    call LCMLEN(kpmacro,'CHI',ilong,itylcm)
    if (ilong /= nmix*nfis) call XABORT('SPOFDEV: INVALID CHI LENGTH.')
    call LCMLEN(kpmacro,'NUSIGF',ilong,itylcm)
    if (ilong /= nmix*nfis) &
      call XABORT('SPOFDEV: INVALID NUSIGF LENGTH.')
    call LCMGET(kpmacro,'CHI',chi(:,:,igr))
    call LCMGET(kpmacro,'NUSIGF',nufis(:,:,igr))
  enddo

  do isnap=1,nsnap
    kptrack=LCMGIL(jptracks,isnap)
    call LCMGET(kptrack,'STATE-VECTOR',itrack2d)
    nunk2d=itrack2d(2)
    if ((itrack2d(1) /= nreg2d).or.(nunk2d <= 0).or. &
        (itrack2d(4) /= nmix2d)) &
      call XABORT('SPOFDEV: INCONSISTENT RADIAL TRACKING.')
    allocate(key2d(nreg2d),mat2d(nreg2d),volume2d(nreg2d),u2d(nunk2d))
    allocate(phi2d(nreg2d,ngrp),phiax(nreg2d,ngrp))
    allocate(q2d(nreg2d,ngrp),qax(nreg2d,ngrp))
    call LCMGET(kptrack,'KEYFLX',key2d)
    call LCMGET(kptrack,'MATCOD',mat2d)
    call LCMGET(kptrack,'VOLUME',volume2d)
    kpflux=LCMGIL(jpfluxes,isnap)
    jpplane=LCMGID(kpflux,'FLUX')

    phi2d=0.0
    phiax=0.0
    do igr=1,ngrp
      call LCMGDL(jpplane,igr,u2d)
      call LCMGDL(jpax,igr,u3d)
      do i=1,nreg2d
        if (key2d(i) > 0) phi2d(i,igr)=u2d(key2d(i))
        weight=0.0
        do ifloor=1,nfloor
          if (mat1d(ifloor) /= isnap) cycle
          ireg=(i-1)*nfloor+ifloor
          if (key3d(ireg) <= 0) cycle
          phiax(i,igr)=phiax(i,igr)+volume3d(ireg)*u3d(key3d(ireg))
          weight=weight+volume3d(ireg)
          if (mat2d(i) > 0) then
            ibm=(isnap-1)*nmix2d+mat2d(i)
            if (mat3d(ireg) /= ibm) &
              call XABORT('SPOFDEV: INCONSISTENT MATERIAL MAP.')
          endif
        enddo
        if (weight > 0.0) phiax(i,igr)=phiax(i,igr)/weight
      enddo
    enddo

    q2d=0.0
    qax=0.0
    do i=1,nreg2d
      if (mat2d(i) <= 0) cycle
      ibm=(isnap-1)*nmix2d+mat2d(i)
      do ifis=1,nfis
        fis2d=0.0
        fisax=0.0
        do jgr=1,ngrp
          fis2d=fis2d+nufis(ibm,ifis,jgr)*phi2d(i,jgr)
          fisax=fisax+nufis(ibm,ifis,jgr)*phiax(i,jgr)
        enddo
        do igr=1,ngrp
          q2d(i,igr)=q2d(i,igr)+chi(ibm,ifis,igr)*fis2d
          qax(i,igr)=qax(i,igr)+chi(ibm,ifis,igr)*fisax
        enddo
      enddo
    enddo

    norm2d=0.0_dp
    normax=0.0_dp
    do igr=1,ngrp
      do i=1,nreg2d
        norm2d=norm2d+real(volume2d(i),dp)*real(q2d(i,igr),dp)
        normax=normax+real(volume2d(i),dp)*real(qax(i,igr),dp)
      enddo
    enddo
    if ((norm2d <= 0.0_dp).or.(normax <= 0.0_dp)) &
      call XABORT('SPOFDEV: NONPOSITIVE FISSION SOURCE.')

    dnum=0.0_dp
    dden=0.0_dp
    dmax=0.0_dp
    dref=0.0_dp
    do igr=1,ngrp
      do i=1,nreg2d
        dnum=dnum+real(volume2d(i),dp)*( &
          real(q2d(i,igr),dp)/norm2d-real(qax(i,igr),dp)/normax)**2
        dden=dden+real(volume2d(i),dp)*(real(qax(i,igr),dp)/normax)**2
        dmax=max(dmax,abs(real(q2d(i,igr),dp)/norm2d- &
          real(qax(i,igr),dp)/normax))
        dref=max(dref,abs(real(qax(i,igr),dp)/normax))
      enddo
    enddo
    if ((dden <= 0.0_dp).or.(dref <= 0.0_dp)) &
      call XABORT('SPOFDEV: INVALID SOURCE NORM.')
    dev_l2(isnap)=real(sqrt(dnum/dden))
    dev_max(isnap)=real(dmax/dref)
    if ((.not.ieee_is_finite(dev_l2(isnap))).or. &
        (.not.ieee_is_finite(dev_max(isnap)))) &
      call XABORT('SPOFDEV: NON-FINITE SOURCE DEVIATION.')
    write(6,'(A,I4,1P,2E13.5)') 'SPOFDEV SNAP/L2/MAX ',isnap, &
      dev_l2(isnap),dev_max(isnap)

    deallocate(qax,q2d,phiax,phi2d,u2d,volume2d,mat2d,key2d)
  enddo

  call LCMPUT(kentry(1),'SPOT-FSRC-L2',nsnap,2,dev_l2)
  call LCMPUT(kentry(1),'SPOT-FSRC-MX',nsnap,2,dev_max)
  call REDGET(indic,nitma,flott,text4,dflott)
  if ((indic /= 3).or.(text4 /= ';')) &
    call XABORT('SPOFDEV: ; CHARACTER EXPECTED.')

  deallocate(dev_max,dev_l2,nufis,chi,u3d,volume3d,mat1d,mat3d,key3d)
end subroutine SPOFDEV
