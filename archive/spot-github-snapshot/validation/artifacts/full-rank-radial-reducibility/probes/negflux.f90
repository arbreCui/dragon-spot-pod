program negflux
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: ax, tr, jf
  integer :: ts(40), nreg, nunk, ngrp, ireg, igr, nneg, ntot
  integer, allocatable :: mat(:), keyflx(:)
  real, allocatable :: flux(:), vol(:)
  real :: worst, ref, val
  integer :: wreg, wgrp
  double precision :: possum, negsum
  call LCMOP(tr,'initial_axial_track.xsm',2,2,0)
  call LCMGET(tr,'STATE-VECTOR',ts)
  nreg=ts(1); nunk=ts(2)
  allocate(mat(nreg),keyflx(nreg),vol(nreg))
  call LCMGET(tr,'MATCOD',mat)
  call LCMGET(tr,'KEYFLX',keyflx)
  call LCMGET(tr,'VOLUME',vol)
  call LCMCL(tr,1)
  call LCMOP(ax,'candidate_axial.xsm',2,2,0)
  call LCMGET(ax,'STATE-VECTOR',ts)
  ngrp=ts(1)
  allocate(flux(nunk))
  jf=LCMGID(ax,'FLUX')
  nneg=0; ntot=0; worst=0.0; wreg=0; wgrp=0
  possum=0d0; negsum=0d0
  do igr=1,ngrp
    call LCMGDL(jf,igr,flux)
    do ireg=1,nreg
      if ((mat(ireg)>0).and.(keyflx(ireg)>0)) then
        ntot=ntot+1
        val=flux(keyflx(ireg))
        if (val>0.0) then
          possum=possum+dble(val)*vol(ireg)
        else
          nneg=nneg+1
          negsum=negsum+dble(abs(val))*vol(ireg)
          if (abs(val)>abs(worst)) then
            worst=val; wreg=ireg; wgrp=igr
          endif
        endif
      endif
    enddo
  enddo
  write(*,'(A,2I8)') '  active entries (total, nonpositive): ', ntot, nneg
  write(*,'(A,ES14.6,A,I6,A,I5)') '  worst value ', worst, '  at region ', wreg, ' group ', wgrp
  write(*,'(A,ES14.6)') '  |neg| volume-mass / pos volume-mass = ', real(negsum/max(possum,1d-300))
  ! scale of the worst against its group's flux level
  call LCMGDL(jf,wgrp,flux)
  ref=0.0
  do ireg=1,nreg
    if ((mat(ireg)>0).and.(keyflx(ireg)>0)) ref=max(ref,abs(flux(keyflx(ireg))))
  enddo
  write(*,'(A,ES14.6)') '  worst / max|flux in that group|     = ', worst/ref
  call LCMCL(ax,1)
end program negflux
