program fp4
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  character(len=64) :: fn(4)
  character(len=8) :: lab(4)
  double precision :: L(NL,4), H(NS)
  integer :: k, e, i
  integer :: idx(3)
  fn(1)='/tmp/r64d1campaign/map_1/proposal_axial.xsm'; lab(1)='b0.0'
  fn(2)='/tmp/r64seg/seg_0.0625_ax.xsm';               lab(2)='b0.0625'
  fn(3)='/tmp/r64seg/seg_0.125_ax.xsm';                lab(3)='b0.125'
  fn(4)='/tmp/r64d1campaign/map_2/proposal_axial.xsm'; lab(4)='b0.25'
  do k=1,4
    call rd(trim(fn(k)),L(:,k))
  enddo
  idx = [132, 502, 872]
  do e=1,3
    i = idx(e)
    write(*,'(A,I4)') 'SPOT-X-L element ', i
    do k=1,4
      write(*,'(2X,A8,ES24.16)') lab(k), L(i,k)
    enddo
  enddo
  ! affinity check: L(b) - L(0) should scale as b/0.25 * (L(0.25)-L(0))
  do e=1,3
    i = idx(e)
    write(*,'(A,I4,A,3ES14.6)') 'elem ',i,' d(b)/d(0.25): ', &
      (L(i,2)-L(i,1))/(L(i,4)-L(i,1)), &
      (L(i,3)-L(i,1))/(L(i,4)-L(i,1)), 1.0d0
  enddo
contains
  subroutine rd(path,lk)
    character(len=*), intent(in) :: path
    double precision, intent(out) :: lk(NL)
    type(c_ptr) :: ax
    call LCMOP(ax,path,2,2,0)
    call LCMGET(ax,'SPOT-X-L',lk)
    call LCMGET(ax,'SPOT-X-H',H)
    call LCMCL(ax,1)
  end subroutine rd
end program fp4
