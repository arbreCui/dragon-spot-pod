program probe_real
  ! Read the real full-rank axial artifacts and drive SPOT1P64 directly.
  use GANLIB
  use SPOT1P64_CACHE_MOD, only : SPOT1P64_CACHE_BEGIN,SPOT1P64_CACHE_CLEAR
  implicit none
  integer, parameter :: nstate=40
  type(c_ptr) :: iptrk,ipsys,ipflux,jpsys,kpsys,jpflux64,jpsour
  integer :: ipar(nstate)
  integer :: nreg,nun,nreg2d,nfloor,nsnap,ielem,ischm,ll4,ll5,nlf,iscat
  integer :: ngrp,nmat,ilong,itylcm,ig,i,iz,l,igsel
  integer :: ncode(2)
  real :: zcode(2)
  integer, allocatable :: mat1d(:),matcod(:),keyflx(:)
  real, allocatable :: vol1d(:),du(:),w(:),pl(:)
  real, allocatable :: txsc(:),s0xsc(:,:),basis(:,:),vol2d(:),radial32(:,:)
  double precision, allocatable :: radial64(:,:)
  double precision, allocatable :: flux64(:),sour64(:)
  real, allocatable :: sour32(:)
  double precision, allocatable :: qext(:,:,:,:),fout(:,:,:,:)
  double precision, allocatable :: cour(:,:),xnei(:,:)
  integer :: nmode,nani
  character(len=64) :: arg

  igsel=1
  if (command_argument_count() >= 1) then
    call get_command_argument(1,arg)
    read(arg,*) igsel
  endif

  call open_xsm('./initial_axial_track.xsm',iptrk)
  call open_xsm('./candidate_system.xsm',ipsys)
  call open_xsm('./candidate_axial.xsm',ipflux)

  call LCMGET(iptrk,'STATE-VECTOR',ipar)
  nreg=ipar(1); nun=ipar(2); nreg2d=ipar(6); nfloor=ipar(7)
  nsnap=ipar(8); ielem=ipar(9); ischm=ipar(10); ll4=ipar(11)
  ll5=ipar(12); nlf=ipar(15); iscat=ipar(16)
  write(*,'(A,10I8)') 'track: nreg,nun,nreg2d,nfloor,nsnap,ielem,ischm,ll4,ll5,nlf=', &
    nreg,nun,nreg2d,nfloor,nsnap,ielem,ischm,ll4,ll5,nlf
  write(*,'(A,I4)') 'iscat=',iscat

  allocate(mat1d(nfloor),vol1d(nfloor),matcod(nreg),keyflx(nreg))
  allocate(du(nlf),w(nlf),pl(iscat*nlf))
  call LCMGET(iptrk,'MAT1D',mat1d)
  call LCMGET(iptrk,'VOL1D',vol1d)
  call LCMGET(iptrk,'MATCOD',matcod)
  call LCMGET(iptrk,'KEYFLX',keyflx)
  call LCMGET(iptrk,'NCODE',ncode)
  call LCMGET(iptrk,'ZCODE',zcode)
  call LCMGET(iptrk,'U',du)
  call LCMGET(iptrk,'W',w)
  call LCMGET(iptrk,'PL',pl)
  write(*,'(A,2I4,2X,2F8.4)') 'ncode,zcode=',ncode,zcode
  write(*,'(A,60I3)') 'mat1d=',mat1d
  write(*,'(A)') 'matcod as mat(ifloor,i): floors where mat==0 per region:'
  do i=1,nreg2d
    write(*,'(A,I3,A,60I4)') ' region',i,': ',(matcod((i-1)*nfloor+iz),iz=1,nfloor)
  enddo

  ! system object, group list
  call LCMLEN(ipsys,'GROUP',ngrp,itylcm)
  write(*,'(A,I5)') 'ngrp=',ngrp
  jpsys=LCMGID(ipsys,'GROUP')

  ! flux object lists
  jpflux64=LCMGID(ipflux,'FLUX64')
  call LCMLEN(ipflux,'SOUR',ilong,itylcm)
  write(*,'(A,I9,I4)') 'SOUR list len/type:',ilong,itylcm
  jpsour=LCMGID(ipflux,'SOUR')

  ! ---- survey converged flux for the wall, all groups ----
  allocate(flux64(nun))
  write(*,'(A)') 'converged FLUX64 scalar flux: count of exact zeros per floor (over groups x regions):'
  call survey_wall()

  ! ---- pick group igsel, load operators, replay the solve ----
  kpsys=LCMGIL(jpsys,igsel)
  call LCMLEN(kpsys,'DRAGON-TXSC',ilong,itylcm)
  nmat=ilong-1
  call LCMLEN(kpsys,'DRAGON-S0XSC',ilong,itylcm)
  nani=ilong/(nmat+1)
  call LCMGET(kpsys,'POD-NMODE',nmode)
  write(*,'(A,3I6)') 'group operators: nmat,nani,nmode=',nmat,nani,nmode
  allocate(txsc(0:nmat),s0xsc(0:nmat,max(nani,iscat)))
  s0xsc=0.0
  allocate(basis(nreg2d,nmode),vol2d(nreg2d),radial32(nreg2d,nsnap))
  allocate(radial64(nreg2d,nsnap))
  call LCMGET(kpsys,'DRAGON-TXSC',txsc)
  call LCMGET(kpsys,'DRAGON-S0XSC',s0xsc)
  call LCMGET(kpsys,'POD-BASIS',basis)
  call LCMGET(kpsys,'VOL2D',vol2d)
  call LCMGET(kpsys,'RADIAL-OP',radial32)
  call LCMLEN(kpsys,'RADIAL-OP64',ilong,itylcm)
  if (ilong /= 0) then
    call LCMGET(kpsys,'RADIAL-OP64',radial64)
  else
    radial64=dble(radial32)
  endif
  write(*,'(A,8E12.4)') 'basis diag: ',(basis(i,min(i,nmode)),i=1,nreg2d)

  ! converged source of group igsel
  allocate(sour32(nun),sour64(nun))
  call LCMGDL(jpsour,igsel,sour32)
  sour64=dble(sour32)
  call LCMGDL(jpflux64,igsel,flux64)

  allocate(qext(ielem,iscat,nfloor,nreg2d))
  allocate(fout(ielem,iscat,nfloor,nreg2d))
  allocate(cour(nfloor+1,nreg2d),xnei(nlf,nreg2d))

  ! qext from the stored source vector (layout = first LL4 unknowns)
  qext=reshape(sour64(1:ll4),[ielem,iscat,nfloor,nreg2d])

  write(*,'(A)') '--- replay with converged source, cache OFF ---'
  call SPOT1P64_CACHE_BEGIN(ngrp,.false.)
  call SPOT1P64(igsel,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,nlf,iscat, &
    .false.,mat1d,vol1d,reshape(matcod,[nfloor,nreg2d]),txsc,s0xsc(0:,1:iscat), &
    basis,vol2d,radial64,ncode,zcode,qext,du,w,pl,fout,cour,xnei)
  call report('replay-conv-src',fout,flux64)

  write(*,'(A)') '--- uniform source = 1 everywhere (l=1 only), cache OFF ---'
  qext=0.0d0
  qext(1,1,:,:)=1.0d0
  call SPOT1P64(igsel,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,nlf,iscat, &
    .false.,mat1d,vol1d,reshape(matcod,[nfloor,nreg2d]),txsc,s0xsc(0:,1:iscat), &
    basis,vol2d,radial64,ncode,zcode,qext,du,w,pl,fout,cour,xnei)
  call report('uniform-src',fout,flux64)

  write(*,'(A)') '--- source only in floors 30-35, cache OFF ---'
  qext=0.0d0
  qext(1,1,30:35,:)=1.0d0
  call SPOT1P64(igsel,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,nlf,iscat, &
    .false.,mat1d,vol1d,reshape(matcod,[nfloor,nreg2d]),txsc,s0xsc(0:,1:iscat), &
    basis,vol2d,radial64,ncode,zcode,qext,du,w,pl,fout,cour,xnei)
  call report('mid-src',fout,flux64)

  call SPOT1P64_CACHE_CLEAR()
contains

  subroutine open_xsm(path,iplcm)
    character(len=*), intent(in) :: path
    type(c_ptr), intent(out) :: iplcm
    integer :: ier
    character(len=72) :: nm
    nm=path
    call LCMOP(iplcm,nm,2,2,0)
    ier=0
  end subroutine open_xsm

  subroutine survey_wall()
    integer :: jg,jz,jr,ind,nz
    double precision :: v
    integer :: zerocount(nfloor)
    double precision :: minabs(nfloor)
    zerocount=0
    minabs=huge(1.0d0)
    do jg=1,ngrp
      call LCMGDL(jpflux64,jg,flux64)
      do jr=1,nreg2d
        do jz=1,nfloor
          ind=keyflx((jr-1)*nfloor+jz)
          if (ind == 0) cycle
          v=flux64(ind)
          if (v == 0.0d0) zerocount(jz)=zerocount(jz)+1
          if (abs(v) < minabs(jz)) minabs(jz)=abs(v)
        enddo
      enddo
    enddo
    nz=ngrp*nreg2d
    do jz=1,nfloor
      write(*,'(A,I3,A,I5,A,I5,A,1P,E12.4)') ' floor',jz,': zeros ',zerocount(jz), &
        ' of ',nz,'  min|flux| = ',minabs(jz)
    enddo
  end subroutine survey_wall

  subroutine report(tag,f,ref)
    character(len=*), intent(in) :: tag
    double precision, intent(in) :: f(ielem,iscat,nfloor,nreg2d)
    double precision, intent(in) :: ref(nun)
    integer :: jz,jr,nzero
    double precision :: rowmax,refval
    write(*,'(2A)') ' profile (max over regions of |scalar flux|) : ',tag
    do jz=1,nfloor
      rowmax=0.0d0
      nzero=0
      do jr=1,nreg2d
        if (abs(f(1,1,jz,jr)) > rowmax) rowmax=abs(f(1,1,jz,jr))
        if (f(1,1,jz,jr) == 0.0d0) nzero=nzero+1
      enddo
      refval=ref(keyflx((1-1)*nfloor+jz))
      write(*,'(I4,1P,E14.5,A,I2,A,E14.5)') jz,rowmax,'  zeros:',nzero, &
        '  ref(conv,reg1):',refval
    enddo
  end subroutine report

end program probe_real
