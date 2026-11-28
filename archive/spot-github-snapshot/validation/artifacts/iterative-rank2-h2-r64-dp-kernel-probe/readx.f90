program readx
  use GANLIB
  implicit none
  type(c_ptr) :: ax
  integer :: ilong, ityl
  double precision :: v(4), k64
  call LCMOP(ax,'candidate_axial.xsm',2,2,0)
  call LCMGET(ax,'SPOT-X-RRHO',v(1))
  call LCMGET(ax,'SPOT-X-RLEAK',v(2))
  call LCMGET(ax,'SPOT-X-DLEAK',v(3))
  call LCMGET(ax,'SPOT-X-RA',v(4))
  write(*,'(A,4ES24.16)') 'DEFECT64 ', v
  call LCMLEN(ax,'SPOT-X-KEFF',ilong,ityl)
  write(*,'(A,2I6)') 'SPOT-X-KEFF len/type ', ilong, ityl
  if (ilong==1) then
    call LCMGET(ax,'SPOT-X-KEFF',k64)
    write(*,'(A,ES24.16)') 'KEFF64 ', k64
  endif
  call LCMLEN(ax,'FLUX64',ilong,ityl)
  write(*,'(A,2I6)') 'FLUX64 len/type ', ilong, ityl
  call LCMCL(ax,1)
end program readx
