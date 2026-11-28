program dumptrc
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: ax, jg, kg
  integer :: s(40), ngrp, nmix, igr, im, u
  real, allocatable :: tr(:)
  call LCMOP(ax,'mac.xsm',2,2,0)
  call LCMGET(ax,'STATE-VECTOR',s)
  ngrp = s(1); nmix = s(2)
  allocate(tr(nmix))
  open(newunit=u,file='tranc.txt',status='replace',action='write')
  write(u,'(A,2I8)') 'TRANC ', nmix, ngrp
  jg = LCMGID(ax,'GROUP')
  do igr = 1, ngrp
    kg = LCMGIL(jg,igr)
    call LCMGET(kg,'TRANC',tr)
    do im = 1, nmix
      write(u,'(2I8,1P,E24.16)') im, igr, tr(im)
    enddo
  enddo
  close(u)
  call LCMCL(ax,1)
  write(*,'(A,I0,A,I0)') '  TRANC dumped: nmix=', nmix, ' ngrp=', ngrp
end program dumptrc
