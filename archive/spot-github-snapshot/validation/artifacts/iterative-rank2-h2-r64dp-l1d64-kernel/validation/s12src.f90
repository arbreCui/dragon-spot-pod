program s12src
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  integer, parameter :: NU=14
  double precision :: q11(NU), q12(NU), f11(NU), f12(NU)
  call rd('/tmp/r64c2/map_11/candidate_radial.xsm',2,q11,f11)
  call rd('/tmp/r64c2/map_12/candidate_radial.xsm',2,q12,f12)
  write(*,'(A)') 'plane2 g132: QFISS relmax, FLUX relmax (map11->map12):'
  write(*,'(2ES14.6)') maxval(abs(q12-q11)/max(abs(q11),1.0d-30)), &
                       maxval(abs(f12-f11)/max(abs(f11),1.0d-30))
  write(*,'(A,4ES20.12)') 'q elem1-2: ', q11(1),q12(1),q11(2),q12(2)
  write(*,'(A,4ES20.12)') 'f elem1-2: ', f11(1),f12(1),f11(2),f12(2)
contains
  subroutine rd(fn,ip,qq,ff)
    character(len=*), intent(in) :: fn
    integer, intent(in) :: ip
    double precision, intent(out) :: qq(NU), ff(NU)
    type(c_ptr) :: ax, jf, kf, r64, jq, jfl
    call LCMOP(ax,fn,2,2,0)
    jf = LCMGID(ax,'FLUX')
    kf = LCMGIL(jf,ip)
    r64 = LCMGID(kf,'SPOT-R64')
    jq = LCMGID(r64,'QFISS')
    call LCMGDL(jq,132,qq)
    jfl = LCMGID(r64,'FLUX')
    call LCMGDL(jfl,132,ff)
    call LCMCL(ax,1)
  end subroutine rd
end program s12src
