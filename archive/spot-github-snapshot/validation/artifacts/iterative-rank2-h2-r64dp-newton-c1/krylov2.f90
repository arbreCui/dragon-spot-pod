program krylov2
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: LxA(NL), LGxA(NL), LGy1(NL), H(NS)
  double precision :: v1(NL), q1(NL), v2(NL), eps2, c, betap
  double precision :: n1, n2
  call rd('xA.xsm', LxA); call rd('GxA.xsm', LGxA); call rd('Gy1.xsm', LGy1)
  v1 = LGxA - LxA
  q1 = (LGy1 - LGxA)/0.25d0
  v2 = q1
  n1 = wn(v1); n2 = wn(v2)
  eps2 = 0.25d0*n1/n2
  c = eps2/0.25d0
  betap = -c/(1.0d0-c)
  write(*,'(A,2ES16.8)') 'KRYLOV2 |v1|,|v2|: ', n1, n2
  write(*,'(A,ES24.16)') 'KRYLOV2 EPS2: ', eps2
  write(*,'(A,ES24.16)') 'KRYLOV2 C (=eps2/0.25): ', c
  write(*,'(A,ES24.16)') 'KRYLOV2 BETA_PRIME (n-state): ', betap
  write(*,'(A,ES24.16)') 'KRYLOV2 BETA_OUTER (=c): ', c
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
end program krylov2
