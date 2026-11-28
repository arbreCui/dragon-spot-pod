program fmeas
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: A(NL), B(NL), H(NS)
  call rd('xn.xsm',A); call rd('Gxn.xsm',B)
  write(*,'(A,ES16.8)') 'FMEAS |F(xnew)|_L: ', wn(B-A)
  call rd('y1s.xsm',A); call rd('Gy1s.xsm',B)
  write(*,'(A,ES16.8)') 'FMEAS |F(y1)|_L: ', wn(B-A)
contains
  subroutine rd(fn, lk)
    character(len=*), intent(in) :: fn
    double precision, intent(out) :: lk(NL)
    type(c_ptr) :: ax
    call LCMOP(ax,fn,2,2,0)
    call LCMGET(ax,'SPOT-X-L',lk)
    call LCMGET(ax,'SPOT-X-H',H)
    call LCMCL(ax,1)
  end subroutine rd
  double precision function wn(a)
    double precision, intent(in) :: a(NL)
    integer :: is, ig
    wn = 0.0d0
    do is=1,NS
      do ig=1,NG
        wn = wn + H(is)*a((is-1)*NG+ig)**2
      enddo
    enddo
    wn = sqrt(wn)
  end function wn
end program fmeas
