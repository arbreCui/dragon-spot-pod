program l1dver
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  character(len=40) :: fn(4)
  double precision :: o(24,4)
  real :: sphys(25), sused(25)
  integer :: k, i, ig, nbad
  type(c_ptr) :: ax, l, g
  fn(1)='/tmp/r64nb0.0/candidate_system.xsm'
  fn(2)='/tmp/r64nb0.0625/candidate_system.xsm'
  fn(3)='/tmp/r64nb0.125/candidate_system.xsm'
  fn(4)='/tmp/r64nb0.25/candidate_system.xsm'
  do k=1,4
    call LCMOP(ax,trim(fn(k)),2,2,0)
    l = LCMGID(ax,'GROUP')
    g = LCMGIL(l,132)
    call LCMGET(g,'RADIAL-OP64',o(1,k))
    call LCMCL(ax,1)
  enddo
  write(*,'(A)') 'RADIAL-OP64 g132 elem 9 (affine expected):'
  do k=1,4
    write(*,'(2X,I0,ES24.16)') k, o(9,k)
  enddo
  write(*,'(A,2ES14.6)') 'affinity d2/d4, d3/d4: ', &
    (o(9,2)-o(9,1))/(o(9,4)-o(9,1)), (o(9,3)-o(9,1))/(o(9,4)-o(9,1))
  ! unreduced check: SPOT-S0-PHYS vs DRAGON-S0XSC bitwise (mixes 1..24)
  call LCMOP(ax,trim(fn(1)),2,2,0)
  l = LCMGID(ax,'GROUP')
  nbad = 0
  do ig=1,370
    g = LCMGIL(l,ig)
    call LCMGET(g,'SPOT-S0-PHYS',sphys)
    call LCMGET(g,'DRAGON-S0XSC',sused)
    do i=2,25
      if (transfer(sused(i),0) /= transfer(sphys(i),0)) nbad = nbad+1
    enddo
  enddo
  write(*,'(A,I6)') 'UNREDUCED-SYSTEM MISMATCHES (want 0): ', nbad
  call LCMCL(ax,1)
end program l1dver
