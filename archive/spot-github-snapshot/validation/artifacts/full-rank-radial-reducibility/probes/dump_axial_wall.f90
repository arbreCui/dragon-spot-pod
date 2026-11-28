program dump_axial_wall
  ! Read-only diagnostic: dump the converged FLUX64 of one SPOT axial
  ! state over (floor, radial region) for selected groups, and count
  ! exact zeros per floor.  Also dump RADIAL-OP64 per snapshot and the
  ! effective removal TXSC-S0XSC+DB2 structure for the same groups.
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : real64
  implicit none

  integer, parameter :: nstate=40
  type(c_ptr) :: ipflux,iptrk,ipsys,jpflux64,jpsys,kpsys
  integer :: ist(nstate),tst(nstate)
  integer :: ngrp,nreg,nunkn,nreg2d,nfloor,nsnap,ielem,iscat
  integer :: ig,ifl,j,iof,ind,ilong,itylcm,nz,igsel
  integer, allocatable :: keyflx(:),mat1d(:),matcod(:)
  real(real64), allocatable :: fun(:),radop(:,:)
  real(real64) :: v,fmax
  integer :: gsel(3)
  character(len=64) :: path

  call LCMOP(ipflux,'candidate_axial.xsm',2,2,0)
  call LCMOP(iptrk,'initial_axial_track.xsm',2,2,0)
  call LCMOP(ipsys,'candidate_system.xsm',2,2,0)

  call LCMGET(iptrk,'STATE-VECTOR',tst)
  nreg=tst(1)
  nunkn=tst(2)
  nreg2d=tst(6)
  nfloor=tst(7)
  nsnap=tst(8)
  ielem=tst(9)
  iscat=tst(16)
  write(6,'(A,7I8)') 'TRACK NREG/NUNKN/NREG2D/NFLOOR/NSNAP/IELEM/ISCAT', &
    nreg,nunkn,nreg2d,nfloor,nsnap,ielem,iscat

  call LCMGET(ipflux,'STATE-VECTOR',ist)
  ngrp=ist(1)
  write(6,'(A,I8)') 'FLUX NGRP',ngrp

  allocate(keyflx(nreg),mat1d(nfloor),matcod(nreg))
  call LCMGET(iptrk,'KEYFLX',keyflx)
  call LCMGET(iptrk,'MAT1D',mat1d)
  call LCMGET(iptrk,'MATCOD',matcod)
  write(6,'(A)') 'MAT1D (floor -> snapshot):'
  write(6,'(30I3)') mat1d

  jpflux64=LCMGID(ipflux,'FLUX64')
  allocate(fun(nunkn))

  gsel=(/1,80,370/)
  do igsel=1,3
    ig=gsel(igsel)
    call LCMLEL(jpflux64,ig,ilong,itylcm)
    if (ilong /= nunkn .or. itylcm /= 4) then
      write(6,'(A,3I10)') 'BAD FLUX64 ITEM',ig,ilong,itylcm
      cycle
    endif
    call LCMGDL(jpflux64,ig,fun)
    fmax=maxval(abs(fun(1:nreg2d*iscat*ielem*nfloor)))
    write(6,'(A,I5,A,1P,E12.4)') 'GROUP',ig,' MAXABS',fmax
    write(6,'(A)') ' floor  nz  flux(j=1..8) scalar P0'
    do ifl=1,nfloor
      nz=0
      do j=1,nreg2d
        iof=(j-1)*nfloor+ifl
        ind=keyflx(iof)
        if (fun(ind) == 0.0d0) nz=nz+1
      enddo
      write(6,'(I5,I4,1P,8E11.3)') ifl,nz, &
        (fun(keyflx((j-1)*nfloor+ifl)),j=1,nreg2d)
    enddo
  enddo

  ! Frozen radial operator per snapshot for the selected groups.
  jpsys=LCMGID(ipsys,'GROUP')
  allocate(radop(nreg2d,nsnap))
  do igsel=1,3
    ig=gsel(igsel)
    kpsys=LCMGIL(jpsys,ig)
    call LCMLEN(kpsys,'RADIAL-OP64',ilong,itylcm)
    if (ilong /= nreg2d*nsnap) then
      write(6,'(A,2I8)') 'BAD RADIAL-OP64',ig,ilong
      cycle
    endif
    call LCMGET(kpsys,'RADIAL-OP64',radop)
    write(6,'(A,I5)') 'RADIAL-OP64 GROUP',ig
    do j=1,nreg2d
      write(6,'(I4,1P,3E14.5)') j,radop(j,1:nsnap)
    enddo
  enddo

  call LCMCL(ipsys,1)
  call LCMCL(iptrk,1)
  call LCMCL(ipflux,1)
  path='done'
  write(6,'(A)') trim(path)
end program dump_axial_wall
