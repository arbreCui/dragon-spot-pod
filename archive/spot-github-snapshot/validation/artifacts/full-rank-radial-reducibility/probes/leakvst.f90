program leakvst
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NS=3
  type(c_ptr) :: ar, js, ks, jm, km
  real :: leak(NG,NS), tx(NG)
  integer :: ip, ig, nneg, nbig
  real :: r, worst
  integer :: wip, wig
  call LCMOP(ar,'cs2.xsm',2,2,0)
  js = LCMGID(ar,'SYSTEM')
  do ip=1,NS
    ks = LCMGIL(js,ip)
    call LCMGET(ks,'SPOT-LEAK1D',leak(1,ip))
  enddo
  call LCMCL(ar,1)
  ! total XS of mix 1 per group from the axial macrolib
  call LCMOP(ar,'initial_axial_macrolib.xsm',2,2,0)
  jm = LCMGID(ar,'GROUP')
  block
    real :: t(64)
    do ig=1,NG
      km = LCMGIL(jm,ig)
      call LCMGET(km,'NTOT0',t)
      tx(ig) = t(1)
    enddo
  end block
  call LCMCL(ar,1)
  nneg=0; nbig=0; worst=0.0; wip=0; wig=0
  do ip=1,NS
    do ig=1,NG
      if (leak(ig,ip) < 0.0) then
        nneg=nneg+1
        r = abs(leak(ig,ip))/max(tx(ig),1e-30)
        if (r > 0.5) nbig=nbig+1
        if (r > worst) then; worst=r; wip=ip; wig=ig; endif
      endif
    enddo
  enddo
  write(*,'(A,I6,A,I6)') '  L1d<0 的(群,层)数: ', nneg, ' / ', NG*NS
  write(*,'(A,I6)') '  |L1d|/NTOT0(mix1) > 0.5 的负项数: ', nbig
  write(*,'(A,ES12.4,A,I4,A,I4)') '  最大比值 ', worst, '  层 ', wip, ' 群 ', wig
end program leakvst
