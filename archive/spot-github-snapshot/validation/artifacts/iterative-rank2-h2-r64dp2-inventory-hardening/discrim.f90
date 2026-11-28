program discrim
  use GANLIB
  use, intrinsic :: iso_c_binding, only : c_ptr
  implicit none
  type(c_ptr) :: obj, dir, lst
  character(len=72) :: f
  character(len=12) :: n
  logical :: empty, is_lcm
  integer :: len, v(3)
  v = [1,2,3]

  call LCMOP(obj,'DISCRIM',0,1,0)
  call LCMPUT(obj,'A-RECORD',3,1,v)
  call LCMINF(obj,f,n,empty,len,is_lcm)
  write(*,'(A,L2,I6,A,L2)') 'populated directory : empty=',empty,len, &
    '  -> rejected by guard?',(empty .or. len /= -1)

  dir = LCMDID(obj,'EMPTY-DIR')
  call LCMINF(dir,f,n,empty,len,is_lcm)
  write(*,'(A,L2,I6,A,L2)') 'EMPTY directory     : empty=',empty,len, &
    '  -> rejected by guard?',(empty .or. len /= -1)

  lst = LCMLID(obj,'A-LIST',3)
  call LCMINF(lst,f,n,empty,len,is_lcm)
  write(*,'(A,L2,I6,A,L2)') 'a LIST (not a dir)  : empty=',empty,len, &
    '  -> rejected by guard?',(empty .or. len /= -1)

  call LCMCL(obj,2)
end program discrim
