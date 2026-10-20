! Synthetic I/O-only fixture. No solver, transport, or material data.
program white_fixture
  use GANLIB
  implicit none
  type(c_ptr) :: handle
  integer :: state(40), actual(40), marker(4), n, kind
  double precision :: sentinel(3), got(3), perimeter
  character(len=16) :: mode
  logical :: exists
  call get_command_argument(1,mode)
  state=0
  state(6)=8; state(7)=12; state(8)=3; state(9)=1
  state(15)=8; state(16)=3
  sentinel=[1.0d0,2.0d0,3.0d0]
  if(trim(mode)=='create')then
    inquire(file='white_input.xsm',exist=exists)
    if(exists)error stop 'fixture already exists'
    call LCMOP(handle,'white_input.xsm',0,2,0)
    call LCMPUT(handle,'STATE-VECTOR',40,1,state)
    call LCMPUT(handle,'SENTINEL',3,4,sentinel)
    call LCMCL(handle,1)
  else if(trim(mode)=='verify')then
    call LCMOP(handle,'white_output.xsm',2,2,0)
    call LCMGET(handle,'STATE-VECTOR',actual)
    if(any(actual/=state))error stop 'state changed'
    call LCMGET(handle,'SENTINEL',got)
    if(any(got/=sentinel))error stop 'payload changed'
    call LCMLEN(handle,'AXMAT-WHITE',n,kind)
    if(n/=4.or.kind/=1)error stop 'marker type/length'
    call LCMGET(handle,'AXMAT-WHITE',marker)
    if(any(marker/=[1,1,8,3]))error stop 'marker value'
    call LCMGET(handle,'AXMAT-W-P',perimeter)
    if(perimeter/=6.0d0*0.61776479d0)error stop 'perimeter'
    call LCMCL(handle,1)
    print '(A)','WHITE-FIXTURE-COPY-PASS'
  else
    error stop 'create or verify required'
  endif
end program white_fixture
