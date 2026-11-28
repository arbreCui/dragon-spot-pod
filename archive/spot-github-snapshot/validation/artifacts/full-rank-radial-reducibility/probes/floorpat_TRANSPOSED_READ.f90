program floorpat
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: ax, tr, jf
  integer :: ts(40), nreg, nunk, ngrp, ireg, igr, ifloor
  integer, allocatable :: mat(:), keyflx(:)
  real, allocatable :: flux(:)
  real :: fsum(60), gmax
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
  fsum=0.0
  do igr=1,ngrp
    call LCMGDL(jf,igr,flux)
    do ireg=1,nreg
      if ((mat(ireg)>0).and.(keyflx(ireg)>0)) then
        ifloor=(ireg-1)/8+1
        fsum(ifloor)=fsum(ifloor)+abs(flux(keyflx(ireg)))
      endif
    enddo
  enddo
  call LCMCL(ax,1)
  gmax=maxval(fsum)
  write(*,'(A)') '  floor profile (|sum| / max, one char per floor: #>0.1, +>1e-3, .>1e-6, 0 else)'
  block
    character(len=60) :: line
    integer :: i
    do i=1,60
      if (fsum(i) > 0.1*gmax) then; line(i:i)='#'
      else if (fsum(i) > 1.0e-3*gmax) then; line(i:i)='+'
      else if (fsum(i) > 1.0e-6*gmax) then; line(i:i)='.'
      else; line(i:i)='0'
      endif
    enddo
    write(*,'(2X,A)') line
    write(*,'(A,3F10.4)') '  zone sums (1-20,21-40,41-60)/total: ', &
      sum(fsum(1:20))/sum(fsum), sum(fsum(21:40))/sum(fsum), sum(fsum(41:60))/sum(fsum)
  end block
end program floorpat
