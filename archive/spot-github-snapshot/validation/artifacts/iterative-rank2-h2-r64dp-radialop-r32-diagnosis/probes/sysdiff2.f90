program sysdiff2
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer :: rk1(370), rk2(370), i, nd
  double precision :: s1(1110), s2(1110)
  integer :: snp1, snp2, grp1, grp2, mix1, mix2
  real :: rm1, rm2
  call rds('/tmp/r64d1campaign/map_1/candidate_system.xsm',rk1,s1,rm1,snp1,grp1,mix1)
  call rds('/tmp/r64d1campaign/map_2/candidate_system.xsm',rk2,s2,rm2,snp2,grp2,mix2)
  nd = 0
  do i=1,370
    if (rk1(i) /= rk2(i)) then
      nd = nd + 1
      write(*,'(A,I4,2I3)') 'POD-RANK-G DIFF at group ',i,rk1(i),rk2(i)
    endif
  enddo
  write(*,'(A,I4)') 'RANK DIFF COUNT: ', nd
  write(*,'(A,2I3)') 'POD-RANK-G AT 132: ', rk1(132), rk2(132)
  write(*,'(A,3ES22.14)') 'SIGMA G132 map1: ', s1(132), s1(370+132), s1(740+132)
  write(*,'(A,3ES22.14)') 'SIGMA G132 map2: ', s2(132), s2(370+132), s2(740+132)
  write(*,'(A,2ES16.8)') 'REM-MIN: ', rm1, rm2
  write(*,'(A,2I6,2X,2I6,2X,2I6)') 'REM-SNP/GRP/MIX: ', snp1,snp2, grp1,grp2, mix1,mix2
  nd = 0
  do i=1,1110
    if (abs(s1(i)-s2(i)) > 1.0d-12*max(abs(s1(i)),1.0d-30)) nd = nd + 1
  enddo
  write(*,'(A,I5)') 'SIGMA ELEMENTS DIFFERING >1e-12 rel: ', nd
contains
  subroutine rds(fn,rk,s,rm,snp,grp,mix)
    character(len=*), intent(in) :: fn
    integer, intent(out) :: rk(370), snp, grp, mix
    double precision, intent(out) :: s(1110)
    real, intent(out) :: rm
    type(c_ptr) :: axx
    call LCMOP(axx,fn,2,2,0)
    call LCMGET(axx,'POD-RANK-G',rk)
    call LCMGET(axx,'POD-SIGMA-G',s)
    call LCMGET(axx,'SPOT-REM-MIN',rm)
    call LCMGET(axx,'SPOT-REM-SNP',snp)
    call LCMGET(axx,'SPOT-REM-GRP',grp)
    call LCMGET(axx,'SPOT-REM-MIX',mix)
    call LCMCL(axx,1)
  end subroutine rds
end program sysdiff2
