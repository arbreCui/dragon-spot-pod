program newtonls
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: LxA(NL), LGxA(NL), LGy1(NL), LGy2(NL), H(NS)
  double precision :: F0(NL), v1(NL), v2(NL), q1(NL), q2(NL)
  double precision :: w1(NL), w2(NL), r(NL)
  double precision :: eps2, a11, a12, a22, b1, b2, det, al1, al2, u, bp
  call rd('xA.xsm',LxA); call rd('GxA.xsm',LGxA)
  call rd('Gy1.xsm',LGy1); call rd('Gy2.xsm',LGy2)
  F0 = LGxA - LxA
  v1 = F0
  q1 = (LGy1 - LGxA)/0.25d0
  v2 = q1
  eps2 = 1.2018635466139148d-01
  q2 = (LGy2 - LGxA)/eps2
  w1 = q1 - v1
  w2 = q2 - v2
  a11 = wd(w1,w1); a12 = wd(w1,w2); a22 = wd(w2,w2)
  b1 = -wd(w1,F0); b2 = -wd(w2,F0)
  det = a11*a22 - a12*a12
  al1 = ( a22*b1 - a12*b2)/det
  al2 = (-a12*b1 + a11*b2)/det
  r = F0 + al1*w1 + al2*w2
  write(*,'(A,2ES24.16)') 'NEWTONLS ALPHA1 ALPHA2: ', al1, al2
  write(*,'(A,ES16.8)') 'NEWTONLS |F0|_L: ', wn(F0)
  write(*,'(A,ES16.8)') 'NEWTONLS PREDICTED |F(xnew)|_L: ', wn(r)
  u = al2/0.25d0
  bp = 1.0d0 - (1.0d0-al1)/(1.0d0-u)
  write(*,'(A,ES24.16)') 'NEWTONLS U (outer beta): ', u
  write(*,'(A,ES24.16)') 'NEWTONLS BETA_P (inner): ', bp
  write(*,'(A,3ES16.8)') 'NEWTONLS COMBO COEFFS xA/GxA/Gy1: ', &
    1.0d0-al1, al1-u, u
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
  double precision function wd(a,b)
    double precision, intent(in) :: a(NL), b(NL)
    integer :: is, ig
    wd = 0.0d0
    do is=1,NS
      do ig=1,NG
        wd = wd + H(is)*a((is-1)*NG+ig)*b((is-1)*NG+ig)
      enddo
    enddo
  end function wd
  double precision function wn(a)
    double precision, intent(in) :: a(NL)
    wn = sqrt(wd(a,a))
  end function wn
end program newtonls
