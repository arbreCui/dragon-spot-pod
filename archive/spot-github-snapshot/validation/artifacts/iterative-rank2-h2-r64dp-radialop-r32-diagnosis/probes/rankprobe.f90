program rankprobe
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer :: r1(370), r2(370), i, ndiff
  call rdsys('/tmp/r64d1campaign/map_1/candidate_axial.xsm',r1)
  call rdsys('/tmp/r64d1campaign/map_2/candidate_axial.xsm',r2)
  ndiff = 0
  do i=1,370
    if (r1(i) /= r2(i)) then
      ndiff = ndiff + 1
      write(*,'(A,I4,A,I2,A,I2)') 'GROUP ',i,' RANK map1=',r1(i),' map2=',r2(i)
    endif
  enddo
  write(*,'(A,I4)') 'TOTAL RANK DIFFS: ', ndiff
  write(*,'(A,2I3)') 'RANK AT G132: ', r1(132), r2(132)
contains
  subroutine rdsys(fn,r)
    character(len=*), intent(in) :: fn
    integer, intent(out) :: r(370)
    type(c_ptr) :: ax
    call LCMOP(ax,fn,2,2,0)
    call LCMGET(ax,'SPOT-X-RANK',r)
    call LCMCL(ax,1)
  end subroutine rdsys
end program rankprobe
