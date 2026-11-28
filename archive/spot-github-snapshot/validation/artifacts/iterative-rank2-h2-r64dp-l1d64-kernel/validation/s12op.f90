program s12op
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  double precision :: o11(24), o12(24), rmax
  integer :: i
  type(c_ptr) :: ax, l, g
  call LCMOP(ax,'/tmp/r64c2/map_11/candidate_system.xsm',2,2,0)
  l = LCMGID(ax,'GROUP'); g = LCMGIL(l,132)
  call LCMGET(g,'RADIAL-OP64',o11); call LCMCL(ax,1)
  call LCMOP(ax,'/tmp/r64c2/map_12/candidate_system.xsm',2,2,0)
  l = LCMGID(ax,'GROUP'); g = LCMGIL(l,132)
  call LCMGET(g,'RADIAL-OP64',o12); call LCMCL(ax,1)
  rmax = 0.0d0
  do i=1,24
    rmax = max(rmax, abs(o12(i)-o11(i))/max(abs(o11(i)),1.0d-30))
  enddo
  write(*,'(A,ES14.6)') 'RADIAL-OP64 g132 rel diff map11->map12: ', rmax
  write(*,'(A,2ES22.14)') 'elem 9: ', o11(9), o12(9)
end program s12op
