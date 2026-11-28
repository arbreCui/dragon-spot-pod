program newton1d
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: L(8,NL), H(NS), F0(NL), FB(NL), FA(NL), FQ(NL)
  double precision :: q1(NL), q2(NL), q3(NL), D(NL)
  double precision :: beta_pts(4), nrm(4), bstar, num, den
  integer :: k
  character(len=12) :: names(8)
  names = ['g_ax.xsm   ','h_ax.xsm   ','xB_ax.xsm  ','GxB_ax.xsm ', &
           'xA_ax.xsm  ','GxA_ax.xsm ','q_ax.xsm   ','i_ax.xsm   ']
  do k=1,8
    call rd(trim(names(k)), L(k,:), H)
  enddo
  F0 = L(2,:)-L(1,:)
  FB = L(4,:)-L(3,:)
  FA = L(6,:)-L(5,:)
  FQ = L(8,:)-L(7,:)
  beta_pts = [0.0d0, 0.25d0, 0.5d0, 0.9162535838878114d0]
  nrm(1)=wn(F0); nrm(2)=wn(FB); nrm(3)=wn(FA); nrm(4)=wn(FQ)
  write(*,'(A,4ES16.8)') 'NEWTON1D |F|_L AT BETA 0/.25/.5/.916: ', nrm
  q1 = (FB-F0)/0.25d0
  q2 = (FA-FB)/0.25d0
  q3 = (FQ-FA)/(0.9162535838878114d0-0.5d0)
  write(*,'(A,3ES16.8)') 'NEWTON1D |dF/dbeta| SEGMENTS: ', wn(q1), wn(q2), wn(q3)
  write(*,'(A,ES16.8)') 'NEWTON1D CURVATURE |q2-q1|/|q1|: ', wn(q2-q1)/wn(q1)
  write(*,'(A,ES16.8)') 'NEWTON1D CURVATURE |q3-q2|/|q2|: ', wn(q3-q2)/wn(q2)
  D = q1
  num = -wd(D,F0); den = wd(D,D)
  bstar = num/den
  write(*,'(A,ES24.16)') 'NEWTON1D BETA* (q1 model): ', bstar
  write(*,'(A,ES16.8)') 'NEWTON1D PREDICTED |F(beta*)|_L: ', wn(F0+bstar*D)
  D = 0.5d0*(q1+q2)
  num = -wd(D,F0); den = wd(D,D)
  write(*,'(A,ES24.16)') 'NEWTON1D BETA* (mid model): ', num/den
  write(*,'(A,ES16.8)') 'NEWTON1D PRED |F| (mid): ', wn(F0+(num/den)*D)
contains
  subroutine rd(fn, lk, hh)
    character(len=*), intent(in) :: fn
    double precision, intent(out) :: lk(NL), hh(NS)
    type(c_ptr) :: ax
    call LCMOP(ax,fn,2,2,0)
    call LCMGET(ax,'SPOT-X-L',lk)
    call LCMGET(ax,'SPOT-X-H',hh)
    call LCMCL(ax,1)
    H = hh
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
end program newton1d
