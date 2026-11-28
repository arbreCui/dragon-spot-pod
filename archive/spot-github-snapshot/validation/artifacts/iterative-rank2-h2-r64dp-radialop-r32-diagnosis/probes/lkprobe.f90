program lkprobe
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: w1(NL), gw1(NL), w2(NL), gw2(NL)
  double precision :: z1(NL), gz1(NL), z2(NL), gz2(NL), aff(NL)
  double precision :: H(NS)
  call rd('map_1/proposal_axial.xsm',w1)
  call rd('map_1/candidate_axial.xsm',gw1)
  call rd('map_2/proposal_axial.xsm',w2)
  call rd('map_2/candidate_axial.xsm',gw2)
  call rd('/tmp/r64nc2/z1_axial.xsm',z1)
  call rd('/tmp/r64nc2/Gz1.xsm',gz1)
  call rd('/tmp/r64nc2/z2_axial.xsm',z2)
  call rd('/tmp/r64nc2/Gz2.xsm',gz2)
  aff = 0.75d0*z1 + 0.25d0*gz1
  write(*,'(A,2ES16.8)') 'W1 AFFINE-PUB DIFF (w2n,max): ', wn(w1-aff), mx(w1-aff)
  aff = 0.75d0*w1 + 0.25d0*gw1
  write(*,'(A,2ES16.8)') 'W2 AFFINE-PUB DIFF (w2n,max): ', wn(w2-aff), mx(w2-aff)
  write(*,'(A,2ES16.8)') '|L(w2)-L(z2)| (w2n,max): ', wn(w2-z2), mx(w2-z2)
  write(*,'(A,2ES16.8)') '|L(Gw2)-L(Gz2)| (w2n,max): ', wn(gw2-gz2), mx(gw2-gz2)
  write(*,'(A,ES16.8)') '|F(w1)|_L: ', wn(gw1-w1)
  write(*,'(A,ES16.8)') '|F(w2)|_L: ', wn(gw2-w2)
  write(*,'(A,ES16.8)') '|F(z2)|_L: ', wn(gz2-z2)
  write(*,'(A,3ES16.8)') 'NORMS L(w1),L(w2),L(z2): ', wn(w1), wn(w2), wn(z2)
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
  double precision function mx(a)
    double precision, intent(in) :: a(NL)
    mx = maxval(abs(a))
  end function mx
end program lkprobe
