program lkprobe2
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  double precision :: w1(NL), gw1(NL), w2(NL), gw2(NL)
  double precision :: z2(NL), gz2(NL), z1(NL), gz1(NL), rel(NL)
  double precision :: H(NS)
  integer :: i, k, top(5)
  logical :: used(NL)
  call rd('map_1/proposal_axial.xsm',w1)
  call rd('map_1/candidate_axial.xsm',gw1)
  call rd('map_2/proposal_axial.xsm',w2)
  call rd('map_2/candidate_axial.xsm',gw2)
  call rd('/tmp/r64nc2/z1_axial.xsm',z1)
  call rd('/tmp/r64nc2/Gz1.xsm',gz1)
  call rd('/tmp/r64nc2/z2_axial.xsm',z2)
  call rd('/tmp/r64nc2/Gz2.xsm',gz2)
  write(*,'(A,2ES16.8)') '|L(Gw2)-L(Gw1)| (w2n,max):', wn(gw2-gw1), mx(gw2-gw1)
  write(*,'(A,2ES16.8)') '|L(w2)-L(w1)|   (w2n,max):', wn(w2-w1), mx(w2-w1)
  rel = abs(gw2-w2)/max(abs(w2),1.0d-30)
  write(*,'(A,ES16.8)') 'MAXREL |F(w2)|/|w2| :', maxval(rel)
  rel = abs(gw1-w1)/max(abs(w1),1.0d-30)
  write(*,'(A,ES16.8)') 'MAXREL |F(w1)|/|w1| :', maxval(rel)
  rel = abs(gz2-z2)/max(abs(z2),1.0d-30)
  write(*,'(A,ES16.8)') 'MAXREL |F(z2)|/|z2| :', maxval(rel)
  rel = abs(gw2-w2)/max(abs(w2),1.0d-30)
  used = .false.
  do k=1,5
    top(k) = 0
    do i=1,NL
      if (.not.used(i)) then
        if (top(k) == 0) then
          top(k) = i
        else if (rel(i) > rel(top(k))) then
          top(k) = i
        endif
      endif
    enddo
    used(top(k)) = .true.
  enddo
  write(*,'(A)') 'TOP5 rel-defect elements of F(w2): idx  (is,ig)  rel'
  do k=1,5
    i = top(k)
    write(*,'(I6,2X,I2,I5,ES14.6)') i, (i-1)/NG+1, mod(i-1,NG)+1, rel(i)
  enddo
  write(*,'(A)') 'VALUES at TOP5:  w1 / Gw1 / w2 / Gw2 / z2 / Gz2'
  do k=1,5
    i = top(k)
    write(*,'(I6,6ES20.12)') i, w1(i), gw1(i), w2(i), gw2(i), z2(i), gz2(i)
  enddo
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
end program lkprobe2
