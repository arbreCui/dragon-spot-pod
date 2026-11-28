program opdiff
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: a1, a2, l1, l2, g1, g2
  real :: o1(24), o2(24), t1(4), t2(4)
  double precision :: rmax, worst(370)
  integer :: ig, i, nbad
  call LCMOP(a1,'/tmp/r64d1campaign/map_1/candidate_system.xsm',2,2,0)
  call LCMOP(a2,'/tmp/r64d1campaign/map_2/candidate_system.xsm',2,2,0)
  l1 = LCMGID(a1,'GROUP'); l2 = LCMGID(a2,'GROUP')
  nbad = 0
  do ig=1,370
    g1 = LCMGIL(l1,ig); g2 = LCMGIL(l2,ig)
    call LCMGET(g1,'RADIAL-OP',o1)
    call LCMGET(g2,'RADIAL-OP',o2)
    rmax = 0.0d0
    do i=1,24
      rmax = max(rmax, abs(dble(o1(i))-dble(o2(i)))/max(abs(dble(o1(i))),1.0d-30))
    enddo
    worst(ig) = rmax
    if (rmax > 1.0d-5) nbad = nbad + 1
  enddo
  write(*,'(A,I5)') 'GROUPS WITH RADIAL-OP REL DIFF > 1e-5: ', nbad
  do ig=1,370
    if (worst(ig) > 1.0d-5) write(*,'(A,I4,ES14.6)') '  group ',ig, worst(ig)
  enddo
  g1 = LCMGIL(l1,132); g2 = LCMGIL(l2,132)
  call LCMGET(g1,'RADIAL-OP',o1)
  call LCMGET(g2,'RADIAL-OP',o2)
  call LCMGET(g1,'DRAGON-TXSC',t1)
  call LCMGET(g2,'DRAGON-TXSC',t2)
  write(*,'(A,4ES14.6)') 'G132 TXSC map1: ', t1
  write(*,'(A)') 'G132 RADIAL-OP (map1 | map2 | absdiff):'
  do i=1,24
    if (abs(o1(i)-o2(i)) > 0.0) &
      write(*,'(I3,3ES16.8)') i, o1(i), o2(i), abs(o1(i)-o2(i))
  enddo
  call LCMCL(a2,1); call LCMCL(a1,1)
end program opdiff
