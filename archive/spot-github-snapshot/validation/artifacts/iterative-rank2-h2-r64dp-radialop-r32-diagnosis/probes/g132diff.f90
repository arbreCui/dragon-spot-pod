program g132diff
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: a1, a2, g1, g2
  character(len=12) :: nom, first
  integer :: ilong, itype, ilong2, itype2
  double precision, allocatable :: d1(:), d2(:)
  real, allocatable :: r1(:), r2(:)
  double precision :: rmax
  integer :: i
  call LCMOP(a1,'/tmp/r64d1campaign/map_1/candidate_system.xsm',2,2,0)
  call LCMOP(a2,'/tmp/r64d1campaign/map_2/candidate_system.xsm',2,2,0)
  g1 = LCMGID(a1,'GROUP')
  g2 = LCMGID(a2,'GROUP')
  g1 = LCMGIL(g1,132)
  g2 = LCMGIL(g2,132)
  nom = ' '
  call LCMNXT(g1,nom)
  first = nom
  do
    call LCMLEN(g1,nom,ilong,itype)
    call LCMLEN(g2,nom,ilong2,itype2)
    if (ilong /= ilong2 .or. itype /= itype2) then
      write(*,'(A,A,4I8)') 'SHAPE DIFF: ',nom,ilong,ilong2,itype,itype2
    else if (itype == 4) then
      allocate(d1(ilong),d2(ilong))
      call LCMGET(g1,nom,d1); call LCMGET(g2,nom,d2)
      rmax = 0.0d0
      do i=1,ilong
        rmax = max(rmax, abs(d1(i)-d2(i))/max(abs(d1(i)),1.0d-30))
      enddo
      if (rmax > 0.0d0) write(*,'(A,A,I6,ES14.6)') 'DP  ',nom,ilong,rmax
      deallocate(d1,d2)
    else if (itype == 2) then
      allocate(r1(ilong),r2(ilong))
      call LCMGET(g1,nom,r1); call LCMGET(g2,nom,r2)
      rmax = 0.0d0
      do i=1,ilong
        rmax = max(rmax, abs(dble(r1(i))-dble(r2(i)))/max(abs(dble(r1(i))),1.0d-30))
      enddo
      if (rmax > 0.0d0) write(*,'(A,A,I6,ES14.6)') 'R32 ',nom,ilong,rmax
      deallocate(r1,r2)
    endif
    call LCMNXT(g1,nom)
    if (nom == first) exit
  enddo
  call LCMCL(a2,1); call LCMCL(a1,1)
end program g132diff
