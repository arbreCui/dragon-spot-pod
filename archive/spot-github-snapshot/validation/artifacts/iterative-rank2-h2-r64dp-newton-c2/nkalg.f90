program nkalg
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: LA(NL), LGA(NL), LG1(NL), LG2(NL), H(NS)
  double precision :: F0(NL), v1(NL), q1(NL), v2(NL), q2(NL)
  double precision :: w1(NL), w2(NL), r(NL)
  double precision :: eps2, c, betap, a11, a12, a22, b1, b2, det
  double precision :: al1, al2, u, bp
  character(len=16) :: stage
  call get_command_argument(1,stage)
  call rd('anchor.xsm',LA); call rd('Ganchor.xsm',LGA)
  F0 = LGA - LA
  v1 = F0
  write(*,'(A,ES16.8)') 'NK |F(anchor)|_L: ', wn(F0)
  if (trim(stage) == 'dir2') then
    call rd('Gz1.xsm',LG1)
    q1 = (LG1 - LGA)/0.25d0
    v2 = q1
    eps2 = 0.25d0*wn(v1)/wn(v2)
    c = eps2/0.25d0
    betap = -c/(1.0d0-c)
    write(*,'(A,ES24.16)') 'NK EPS2: ', eps2
    write(*,'(A,ES24.16)') 'NK BETA_INNER: ', betap
    write(*,'(A,ES24.16)') 'NK BETA_OUTER: ', c
  else if (trim(stage) == 'solve') then
    call rd('Gz1.xsm',LG1); call rd('Gz2.xsm',LG2)
    q1 = (LG1 - LGA)/0.25d0
    v2 = q1
    eps2 = 0.25d0*wn(v1)/wn(v2)
    q2 = (LG2 - LGA)/eps2
    w1 = q1 - v1
    w2 = q2 - v2
    a11 = wd(w1,w1); a12 = wd(w1,w2); a22 = wd(w2,w2)
    b1 = -wd(w1,F0); b2 = -wd(w2,F0)
    det = a11*a22 - a12*a12
    al1 = ( a22*b1 - a12*b2)/det
    al2 = (-a12*b1 + a11*b2)/det
    r = F0 + al1*w1 + al2*w2
    u = al2/0.25d0
    bp = 1.0d0 - (1.0d0-al1)/(1.0d0-u)
    write(*,'(A,2ES24.16)') 'NK ALPHA: ', al1, al2
    write(*,'(A,ES16.8)') 'NK PREDICTED |F|_L: ', wn(r)
    write(*,'(A,ES24.16)') 'NK ITER BETA_INNER: ', bp
    write(*,'(A,ES24.16)') 'NK ITER BETA_OUTER: ', u
    write(*,'(A,3ES16.8)') 'NK COMBO anchor/Ganchor/Gz1: ', &
      1.0d0-al1, al1-u, u
  else if (trim(stage) == 'meas') then
    call rd('iter.xsm',LG1); call rd('Giter.xsm',LG2)
    write(*,'(A,ES16.8)') 'NK MEASURED |F(iter)|_L: ', wn(LG2-LG1)
  endif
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
end program nkalg
