program striptrc
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: ax, jg, kg
  integer :: igr, n, ty, ngrp, s(40), removed
  call LCMOP(ax,'mac_notrc.xsm',1,2,0)
  call LCMGET(ax,'STATE-VECTOR',s)
  ngrp = s(1)
  jg = LCMGID(ax,'GROUP')
  removed = 0
  do igr = 1, ngrp
    kg = LCMGIL(jg,igr)
    call LCMLEN(kg,'TRANC',n,ty)
    if (n > 0) then
      call LCMDEL(kg,'TRANC')
      removed = removed + 1
    end if
  end do
  write(*,'(A,I0,A,I0,A)') '  TRANC removed from ',removed,'/',ngrp,' groups'
  call LCMCL(ax,1)
end program striptrc
