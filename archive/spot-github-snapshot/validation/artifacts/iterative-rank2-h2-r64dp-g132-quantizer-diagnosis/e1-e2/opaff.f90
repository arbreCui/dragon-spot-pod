program opaff
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  character(len=48) :: fn(4)
  double precision :: o(24,4)
  integer :: k
  fn(1)='/tmp/r64e1_1/candidate_system.xsm'
  fn(2)='/tmp/r64e1_2/candidate_system.xsm'
  fn(3)='/tmp/r64e1_3/candidate_system.xsm'
  fn(4)='/tmp/r64e1_4/candidate_system.xsm'
  do k=1,4
    call rd(trim(fn(k)),o(:,k))
  enddo
  write(*,'(A)') 'RADIAL-OP64 g132: rel diff vs state1 (expect 1:2:4 if affine)'
  do k=2,4
    write(*,'(A,I0,A,ES14.6)') '  state',k,': maxrel ', &
      maxval(abs(o(:,k)-o(:,1))/max(abs(o(:,1)),1.0d-30))
  enddo
  write(*,'(A)') 'elem 9 values:'
  do k=1,4
    write(*,'(2X,I0,ES24.16)') k, o(9,k)
  enddo
  write(*,'(A,2ES14.6)') 'ratio d2/d4, d3/d4 at elem 9: ', &
    (o(9,2)-o(9,1))/(o(9,4)-o(9,1)), (o(9,3)-o(9,1))/(o(9,4)-o(9,1))
contains
  subroutine rd(path,oo)
    character(len=*), intent(in) :: path
    double precision, intent(out) :: oo(24)
    type(c_ptr) :: ax, l, g
    call LCMOP(ax,path,2,2,0)
    l = LCMGID(ax,'GROUP')
    g = LCMGIL(l,132)
    call LCMGET(g,'RADIAL-OP64',oo)
    call LCMCL(ax,1)
  end subroutine rd
end program opaff
