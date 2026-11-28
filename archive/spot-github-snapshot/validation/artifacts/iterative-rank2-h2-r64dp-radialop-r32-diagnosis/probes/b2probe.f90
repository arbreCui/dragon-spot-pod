program b2probe
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  call pr('m1/candidate_axial.xsm            (tight A)')
  call pr('m2/candidate_axial.xsm            (tight B)')
  call pr('/tmp/r64d1campaign/map_1/candidate_axial.xsm')
  call pr('/tmp/r64d1campaign/map_2/candidate_axial.xsm')
contains
  subroutine pr(fn)
    character(len=*), intent(in) :: fn
    type(c_ptr) :: ax
    real :: b2
    double precision :: k64
    call LCMOP(ax,trim(fn(1:index(fn,'.xsm')+3)),2,2,0)
    call LCMGET(ax,'B2  B1HOM',b2)
    call LCMGET(ax,'SPOT-KEFF64',k64)
    write(*,'(A,ES16.8,ES24.16)') trim(fn)//'  B2,K64: ', b2, k64
    call LCMCL(ax,1)
  end subroutine pr
end program b2probe
