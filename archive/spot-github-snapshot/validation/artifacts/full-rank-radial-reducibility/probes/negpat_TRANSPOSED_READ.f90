program negpat
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: ax, tr, jf
  integer :: ts(40), nreg, nunk, ngrp, ireg, igr, slot
  integer, allocatable :: mat(:), keyflx(:)
  real, allocatable :: flux(:)
  integer :: tiny_per_slot(8), tot_per_slot(8)
  real :: gmax, val
  call LCMOP(tr,'initial_axial_track.xsm',2,2,0)
  call LCMGET(tr,'STATE-VECTOR',ts)
  nreg=ts(1); nunk=ts(2)
  allocate(mat(nreg),keyflx(nreg))
  call LCMGET(tr,'MATCOD',mat)
  call LCMGET(tr,'KEYFLX',keyflx)
  call LCMCL(tr,1)
  call LCMOP(ax,'candidate_axial.xsm',2,2,0)
  call LCMGET(ax,'STATE-VECTOR',ts)
  ngrp=ts(1)
  allocate(flux(nunk))
  jf=LCMGID(ax,'FLUX')
  tiny_per_slot=0; tot_per_slot=0
  do igr=1,ngrp
    call LCMGDL(jf,igr,flux)
    gmax=0.0
    do ireg=1,nreg
      if ((mat(ireg)>0).and.(keyflx(ireg)>0)) gmax=max(gmax,abs(flux(keyflx(ireg))))
    enddo
    do ireg=1,nreg
      if ((mat(ireg)>0).and.(keyflx(ireg)>0)) then
        slot=mod(ireg-1,8)+1
        tot_per_slot(slot)=tot_per_slot(slot)+1
        val=flux(keyflx(ireg))
        if (abs(val) < 1.0e-5*gmax) tiny_per_slot(slot)=tiny_per_slot(slot)+1
      endif
    enddo
  enddo
  call LCMCL(ax,1)
  write(*,'(A)') '  slot  tiny(<1e-5*gmax)/total'
  do slot=1,8
    write(*,'(2X,I4,I9,A,I8)') slot, tiny_per_slot(slot), ' /', tot_per_slot(slot)
  enddo
  write(*,'(A,2I8)') '  nreg,nunk = ', nreg, nunk
end program negpat
