program opdiff2
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: a1, a2, l1, l2, g1, g2
  real :: o1(24), o2(24)
  real, allocatable :: t1(:)
  integer :: i, ilong, itype
  call LCMOP(a1,'/tmp/r64d1campaign/map_1/candidate_system.xsm',2,2,0)
  call LCMOP(a2,'/tmp/r64d1campaign/map_2/candidate_system.xsm',2,2,0)
  l1 = LCMGID(a1,'GROUP'); l2 = LCMGID(a2,'GROUP')
  g1 = LCMGIL(l1,132); g2 = LCMGIL(l2,132)
  call LCMLEN(g1,'DRAGON-TXSC',ilong,itype)
  allocate(t1(ilong))
  call LCMGET(g1,'DRAGON-TXSC',t1)
  write(*,'(A,I3)') 'TXSC LENGTH: ', ilong
  write(*,'(A,8ES13.5)') 'G132 TXSC(0:7): ', t1(1:min(8,ilong))
  call LCMGET(g1,'RADIAL-OP',o1)
  call LCMGET(g2,'RADIAL-OP',o2)
  write(*,'(A)') 'G132 RADIAL-OP (i, map1, map2, reldiff):'
  do i=1,24
    if (o1(i) /= o2(i)) &
      write(*,'(I3,2ES16.8,ES12.4)') i, o1(i), o2(i), &
        abs(dble(o1(i))-dble(o2(i)))/max(abs(dble(o1(i))),1.0d-30)
  enddo
  call LCMCL(a2,1); call LCMCL(a1,1)
end program opdiff2
