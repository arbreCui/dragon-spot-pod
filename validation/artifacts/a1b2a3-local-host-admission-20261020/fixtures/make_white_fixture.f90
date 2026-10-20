! Synthetic record-copy fixture only: no rays, cross sections, or transport.
program make_white_fixture
  use GANLIB
  implicit none
  type(c_ptr) :: output
  integer :: state(40)
  integer :: ncode(2)
  real :: zcode(2)
  character(len=12) :: signature
  logical :: exists

  inquire(file='white_input.xsm',exist=exists)
  if (exists) error stop 'fixture output already exists'
  state=0
  state(6)=8
  state(7)=48
  state(8)=3
  state(9)=1
  state(15)=32
  state(16)=3
  ncode=[1,1]
  zcode=[0.0,0.0]
  signature='L_TRACK'
  call LCMOP(output,'white_input.xsm',0,2,0)
  call LCMPTC(output,'SIGNATURE',12,signature)
  call LCMPUT(output,'STATE-VECTOR',40,1,state)
  call LCMPUT(output,'NCODE',2,1,ncode)
  call LCMPUT(output,'ZCODE',2,2,zcode)
  call LCMCL(output,1)
  write(*,'(A)') 'SYNTHETIC-WHITE-FIXTURE-COMPLETE'
end program make_white_fixture
