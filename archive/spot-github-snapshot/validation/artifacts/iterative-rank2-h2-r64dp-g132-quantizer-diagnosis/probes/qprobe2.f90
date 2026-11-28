program qprobe2
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NU=14
  character(len=64) :: fn(4)
  double precision :: f(NU,4,3)
  integer :: k, ip, i, neq
  fn(1)='/tmp/r64d1campaign/map_1/projected_proposal.xsm'
  fn(2)='/tmp/r64seg/m0.0625/projected_proposal.xsm'
  fn(3)='/tmp/r64seg/m0.125/projected_proposal.xsm'
  fn(4)='/tmp/r64d1campaign/map_2/projected_proposal.xsm'
  do k=1,4
    call rd(trim(fn(k)),f(:,k,:))
  enddo
  do ip=1,3
    write(*,'(A,I0)') 'PLANE ',ip
    do k=2,4
      neq=0
      do i=1,NU
        if (transfer(f(i,k,ip),0_8) == transfer(f(i,1,ip),0_8)) neq=neq+1
      enddo
      write(*,'(A,I0,A,I0,A,ES12.4)') '  SEED g132: state',k, &
        ' biteq-vs-1 ',neq,'/14  maxrel ', &
        maxval(abs(f(:,k,ip)-f(:,1,ip))/max(abs(f(:,1,ip)),1.0d-30))
    enddo
  enddo
contains
  subroutine rd(path,ff)
    character(len=*), intent(in) :: path
    double precision, intent(out) :: ff(NU,3)
    type(c_ptr) :: ax, jf, kf, r64, jfl
    integer :: ipp
    call LCMOP(ax,path,2,2,0)
    jf = LCMGID(ax,'FLUX')
    do ipp=1,3
      kf = LCMGIL(jf,ipp)
      r64 = LCMGID(kf,'SPOT-R64')
      jfl = LCMGID(r64,'FLUX')
      call LCMGDL(jfl,132,ff(1,ipp))
    enddo
    call LCMCL(ax,1)
  end subroutine rd
end program qprobe2
