program s12probe
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NG=370, NL=NG*3
  double precision :: p11(NL), r11(NL), p12(NL), r12(NL)
  real :: sphys(25), sused(25)
  integer :: i, nbad, ip
  type(c_ptr) :: ax, l, g, sy
  call rd('/tmp/r64c2/map_11/proposal_axial.xsm',p11)
  call rd('/tmp/r64c2/map_11/candidate_axial.xsm',r11)
  call rd('/tmp/r64c2/map_12/proposal_axial.xsm',p12)
  call rd('/tmp/r64c2/map_12/candidate_axial.xsm',r12)
  write(*,'(A,4ES22.14)') 'elem 502 p11,r11,p12,r12: ', &
    p11(502), r11(502), p12(502), r12(502)
  write(*,'(A,2ES14.6)') '|p12-p11|,|r12-r11| at 502: ', &
    abs(p12(502)-p11(502)), abs(r12(502)-r11(502))
  ! reduced-mode check on map_12 radial systems
  call LCMOP(ax,'/tmp/r64c2/map_12/candidate_radial.xsm',2,2,0)
  l = LCMGID(ax,'SYSTEM')
  nbad = 0
  do ip=1,3
    sy = LCMGIL(l,ip)
    g = LCMGID(sy,'GROUP')
    g = LCMGIL(g,132)
    call LCMGET(g,'SPOT-S0-PHYS',sphys)
    call LCMGET(g,'DRAGON-S0XSC',sused)
    do i=2,25
      if (transfer(sused(i),0) /= transfer(sphys(i),0)) nbad=nbad+1
    enddo
  enddo
  write(*,'(A,I4)') 'map_12 g132 REDUCED mismatches (0=unreduced): ',nbad
  call LCMCL(ax,1)
contains
  subroutine rd(fn, lk)
    character(len=*), intent(in) :: fn
    double precision, intent(out) :: lk(NL)
    type(c_ptr) :: axx
    call LCMOP(axx,fn,2,2,0)
    call LCMGET(axx,'SPOT-X-L',lk)
    call LCMCL(axx,1)
  end subroutine rd
end program s12probe
