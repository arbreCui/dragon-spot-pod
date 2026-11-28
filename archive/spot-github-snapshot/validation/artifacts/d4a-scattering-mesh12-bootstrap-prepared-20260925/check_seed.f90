program check_seed
  use GANLIB
  use, intrinsic :: iso_fortran_env, only: real32,real64,int32,int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  type(c_ptr) :: seed,raw,ax,sg,rg,s,r,sf,rf
  integer :: ns,n,t,g,p,st(40),rt(40),len,typ
  real(real64) :: k,kax,leak(370,3)
  real(real32) :: mirror(370)
  real(real32),allocatable :: a(:),b(:)
  call LCMOP(seed,'d4a_seed_snapshots.xsm',2,2,0)
  call LCMOP(raw,'d4a_snapshots.xsm',2,2,0)
  call LCMOP(ax,'d4a_seed_axial.xsm',2,2,0)
  call LCMLEN(ax,'SPOT-X-STATE',n,t)
  if(n/=0) error stop 'axial seed already lifecycle tagged'
  call LCMGET(seed,'LISTDIM',ns)
  if(ns/=3) error stop 'planes'
  call LCMLEN(seed,'SPOT-R64',n,t)
  if(n/=0) error stop 'archive has old authority'
  call LCMGET(seed,'SPOT-ITER-K',k)
  call LCMGET(ax,'SPOT-X-KEFF',kax)
  if(.not.ieee_is_finite(k).or.k<=0) error stop 'k'
  if(transfer(k,0_int64)/=transfer(kax,0_int64)) error stop 'k authority'
  call LCMLEN(ax,'SPOT-X-L',n,t)
  if(n/=1110.or.t/=4) error stop 'leak layout'
  call LCMGET(ax,'SPOT-X-L',leak)
  if(any(.not.ieee_is_finite(leak))) error stop 'leak finite'
  sg=LCMGID(seed,'FLUX'); rg=LCMGID(raw,'FLUX')
  do p=1,3
    s=LCMGIL(sg,p); r=LCMGIL(rg,p)
    call LCMGET(s,'STATE-VECTOR',st); call LCMGET(r,'STATE-VECTOR',rt)
    if(any(st/=rt).or.st(1)/=370.or.st(6)/=2) error stop 'TYPE-K guess not preserved'
    call LCMLEN(s,'SPOT-R64',n,t)
    if(n/=0) error stop 'plane has old authority'
    call LCMLEN(s,'SPOT-LEAK1D',n,t)
    if(n/=370.or.t/=2) error stop 'leak mirror shape'
    call LCMGET(s,'SPOT-LEAK1D',mirror)
    if(any(transfer(mirror,0_int32,370)/= &
        transfer(real(leak(:,p),real32),0_int32,370))) error stop 'leak mismatch'
    sf=LCMGID(s,'FLUX'); rf=LCMGID(r,'FLUX')
    do g=1,370
      call LCMLEL(sf,g,n,t); call LCMLEL(rf,g,len,typ)
      if(n/=st(2).or.t/=2.or.n/=len.or.t/=typ) error stop 'FLUX shape'
      allocate(a(n),b(n)); call LCMGDL(sf,g,a); call LCMGDL(rf,g,b)
      if(any(.not.ieee_is_finite(a))) error stop 'nonfinite guess'
      if(any(transfer(a,0_int32,n)/=transfer(b,0_int32,n))) error stop 'guess changed'
      deallocate(a,b)
    enddo
  enddo
  call LCMCL(ax,1); call LCMCL(raw,1); call LCMCL(seed,1)
  write(*,'(A,ES24.16)') 'SEED K64 BINDING PASS ',k
  write(*,'(A)') '1110 LEAKAGE MIRRORS BITWISE PASS'
  write(*,'(A)') '1110 RAW TYPE-K FLUX VECTORS UNCHANGED; NO R64 AUTHORITY'
  write(*,'(A)') 'PREPARED ONLY; NOT CLOSED/0; THREE TYPE-S RESPONSES STILL REQUIRED'
end program
