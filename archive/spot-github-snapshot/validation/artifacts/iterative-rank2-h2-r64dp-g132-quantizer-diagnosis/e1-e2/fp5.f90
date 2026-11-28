program fp5
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3, NL=NG*NS
  character(len=64) :: fn(4)
  double precision :: L(NL,4)
  real :: LK(NG,4)
  integer :: k, i, n2, n3, n4, ilong, ityp, nlk
  type(c_ptr) :: ax
  fn(1)='/tmp/r64d1campaign/map_1/proposal_axial.xsm'
  fn(2)='/tmp/r64seg/seg_0.0625_ax.xsm'
  fn(3)='/tmp/r64seg/seg_0.125_ax.xsm'
  fn(4)='/tmp/r64d1campaign/map_2/proposal_axial.xsm'
  nlk=0
  do k=1,4
    call LCMOP(ax,trim(fn(k)),2,2,0)
    call LCMGET(ax,'SPOT-X-L',L(:,k))
    call LCMLEN(ax,'SPOT-LEAK1D',ilong,ityp)
    if (ilong == NG .and. ityp == 2) then
      call LCMGET(ax,'SPOT-LEAK1D',LK(:,k))
      nlk=nlk+1
    endif
    call LCMCL(ax,1)
  enddo
  write(*,'(A,I0,A)') 'proposals with SPOT-LEAK1D record: ',nlk,'/4'
  n2=0; n3=0; n4=0
  do i=1,NL
    if (transfer(L(i,2),0_8) /= transfer(L(i,1),0_8)) n2=n2+1
    if (transfer(L(i,3),0_8) /= transfer(L(i,1),0_8)) n3=n3+1
    if (transfer(L(i,4),0_8) /= transfer(L(i,1),0_8)) n4=n4+1
  enddo
  write(*,'(A,3I6,A,I0)') 'SPOT-X-L elements changed vs beta0: ', &
    n2,n3,n4,'  of ',NL
  if (nlk == 4) then
    n2=0; n3=0; n4=0
    do i=1,NG
      if (transfer(LK(i,2),0) /= transfer(LK(i,1),0)) n2=n2+1
      if (transfer(LK(i,3),0) /= transfer(LK(i,1),0)) n3=n3+1
      if (transfer(LK(i,4),0) /= transfer(LK(i,1),0)) n4=n4+1
    enddo
    write(*,'(A,3I6,A,I0)') 'SPOT-LEAK1D groups changed vs beta0: ', &
      n2,n3,n4,'  of ',NG
  endif
end program fp5
