program poison
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: ax
  integer :: v
  v = 1
  call LCMOP(ax,'candidate_system.xsm',1,2,0)
  call LCMPUT(ax,'SPOT-L1-RAW',1,1,v)
  call LCMCL(ax,1)
  write(*,'(A)') 'marker injected into the axial SPOD system'
end program poison
