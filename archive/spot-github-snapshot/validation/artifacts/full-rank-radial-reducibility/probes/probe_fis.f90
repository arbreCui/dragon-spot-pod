program probe_fis
  ! Which materials carry fission, and what does the warm-start parent look like?
  use GANLIB
  implicit none
  integer, parameter :: nstate=40
  type(c_ptr) :: ipmac,jpmac,kpmac,ippar,jp64,iptrk
  integer :: ipar(nstate),ilong,itylcm,ngrp,nmat,ig,im,jr,jz
  integer :: nreg,nun,nreg2d,nfloor
  real, allocatable :: nusigf(:)
  double precision, allocatable :: fismax(:)
  integer, allocatable :: keyflx(:)
  double precision, allocatable :: flux64(:)
  integer :: nfis

  call LCMOP(ipmac,'./initial_axial_macrolib.xsm',2,2,0)
  call LCMGET(ipmac,'STATE-VECTOR',ipar)
  ngrp=ipar(1); nmat=ipar(2)
  write(*,'(A,2I6,A,I3)') 'macrolib ngrp,nmat=',ngrp,nmat,'  nfis=',ipar(4)
  nfis=ipar(4)
  jpmac=LCMGID(ipmac,'GROUP')
  allocate(nusigf(nmat*max(nfis,1)),fismax(nmat))
  fismax=0.0d0
  do ig=1,ngrp
    kpmac=LCMGIL(jpmac,ig)
    call LCMLEN(kpmac,'NUSIGF',ilong,itylcm)
    if (ilong == 0) cycle
    call LCMGET(kpmac,'NUSIGF',nusigf)
    do im=1,nmat
      if (abs(nusigf(im)) > fismax(im)) fismax(im)=abs(nusigf(im))
    enddo
  enddo
  write(*,'(A)') 'max |NUSIGF| over groups per material:'
  do im=1,nmat
    write(*,'(A,I3,1P,E12.4)') '  mat',im,fismax(im)
  enddo

  ! warm start parent structure
  call LCMOP(iptrk,'./initial_axial_track.xsm',2,2,0)
  call LCMGET(iptrk,'STATE-VECTOR',ipar)
  nreg=ipar(1); nun=ipar(2); nreg2d=ipar(6); nfloor=ipar(7)
  allocate(keyflx(nreg),flux64(nun))
  call LCMGET(iptrk,'KEYFLX',keyflx)
  call LCMOP(ippar,'./parent_axial.xsm',2,2,0)
  call LCMLEN(ippar,'FLUX64',ilong,itylcm)
  write(*,'(A,I6)') 'parent FLUX64 list length:',ilong
  jp64=LCMGID(ippar,'FLUX64')
  call LCMGDL(jp64,185,flux64)
  write(*,'(A)') 'parent group 185 flux (floor x region), floors 1,10,30,50,60:'
  do jz=1,nfloor
    if (jz==1.or.jz==10.or.jz==30.or.jz==50.or.jz==60) &
      write(*,'(I3,1P,8E10.2)') jz,(flux64(keyflx((jr-1)*nfloor+jz)),jr=1,nreg2d)
  enddo
end program probe_fis
