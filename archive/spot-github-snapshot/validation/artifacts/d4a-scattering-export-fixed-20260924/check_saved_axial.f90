program check_saved_axial
  ! GANLIB-only readback: no transport, state mutation, or fitted tolerance.
  use GANLIB
  use, intrinsic :: iso_fortran_env, only: int32,int64,real32,real64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  type(c_ptr) :: ax,trk,mac,fl,fl64,mg,m
  integer :: fs(40),ts(40),ms(40),dims(4),g,r,j,n,t,nunk,nreg,nm,nfis,ng,ix,zone
  integer :: checked,neg
  integer,allocatable :: mat(:),key(:),mat1d(:)
  real(real32),allocatable :: u(:),vol(:),nus(:)
  real(real64),allocatable :: u64(:)
  real(real32) :: k32
  real(real64) :: k,kstate,rho,norm,savednorm,rate(3),prod,term,minphi
  call LCMOP(ax,'axial.xsm',2,2,0)
  call LCMOP(trk,'track.xsm',2,2,0)
  call LCMOP(mac,'macro.xsm',2,2,0)
  call require(ax,'STATE-VECTOR',40,1); call LCMGET(ax,'STATE-VECTOR',fs)
  call require(trk,'STATE-VECTOR',40,1); call LCMGET(trk,'STATE-VECTOR',ts)
  call require(mac,'STATE-VECTOR',40,1); call LCMGET(mac,'STATE-VECTOR',ms)
  ng=fs(1); nunk=fs(2); nreg=ts(1); nm=ms(2); nfis=ms(4)
  if(ng/=370.or.nunk/=ts(2).or.ng/=ms(1)) error stop 'flux dimensions'
  if(nreg/=396.or.ts(6)/=132.or.ts(7)/=3.or.ts(8)/=3) error stop 'D4 geometry'
  if(nm/=18.or.nfis<=0.or.ts(15)/=8.or.ts(16)/=3) error stop 'macro/angular dimensions'
  call require(ax,'SPOT-X-DIMS',4,1); call LCMGET(ax,'SPOT-X-DIMS',dims)
  if(any(dims/=[1,370,3,2220])) error stop 'canonical dimensions'
  call require(ax,'SPOT-KEFF64',1,4); call LCMGET(ax,'SPOT-KEFF64',k)
  call require(ax,'SPOT-X-KEFF',1,4); call LCMGET(ax,'SPOT-X-KEFF',kstate)
  call require(ax,'K-EFFECTIVE',1,2); call LCMGET(ax,'K-EFFECTIVE',k32)
  call require(ax,'SPOT-X-RHO',1,4); call LCMGET(ax,'SPOT-X-RHO',rho)
  if(.not.ieee_is_finite(k).or.k<=0) error stop 'invalid k'
  if(transfer(k,0_int64)/=transfer(kstate,0_int64)) error stop 'k state mismatch'
  if(transfer(real(k,real32),0_int32)/=transfer(k32,0_int32)) error stop 'k mirror mismatch'
  if(transfer(rho,0_int64)/=transfer(1.0_real64/k,0_int64)) error stop 'rho mismatch'
  call require(ax,'SPOT-X-NORM',1,4); call LCMGET(ax,'SPOT-X-NORM',savednorm)
  call finite_record(ax,'SPOT-X-A',2220)
  call finite_record(ax,'SPOT-X-L',1110)
  call finite_record(ax,'SPOT-X-PERP',1110)
  allocate(mat(nreg),key(nreg),mat1d(3),vol(nreg),u(nunk),u64(nunk),nus(nm*nfis))
  call require(trk,'MATCOD',nreg,1); call LCMGET(trk,'MATCOD',mat)
  call require(trk,'KEYFLX',nreg,1); call LCMGET(trk,'KEYFLX',key)
  call require(trk,'MAT1D',3,1); call LCMGET(trk,'MAT1D',mat1d)
  call require(trk,'VOLUME',nreg,2); call LCMGET(trk,'VOLUME',vol)
  if(any(mat<0).or.any(mat>nm).or.any(key<0).or.any(key>nunk)) error stop 'region map'
  if(any(mat1d/=[1,2,3]).or.any(.not.ieee_is_finite(vol)).or.any(vol<=0)) error stop 'volume'
  call require(ax,'FLUX',ng,10); fl=LCMGID(ax,'FLUX')
  call require(ax,'FLUX64',ng,10); fl64=LCMGID(ax,'FLUX64')
  call require(mac,'GROUP',ng,10); mg=LCMGID(mac,'GROUP')
  norm=0; rate=0; checked=0; neg=0; minphi=huge(1.0_real64)
  do g=1,ng
    call LCMLEL(fl,g,n,t)
    if(n/=nunk.or.t/=2) error stop 'FLUX shape'
    call LCMGDL(fl,g,u)
    call LCMLEL(fl64,g,n,t)
    if(n/=nunk.or.t/=4) error stop 'FLUX64 shape'
    call LCMGDL(fl64,g,u64)
    if(any(.not.ieee_is_finite(u)).or.any(.not.ieee_is_finite(u64))) error stop 'nonfinite flux'
    if(any(transfer(real(u64,real32),0_int32,nunk)/=transfer(u,0_int32,nunk))) error stop 'flux mirror'
    m=LCMGIL(mg,g); call LCMLEN(m,'NUSIGF',n,t); nus=0
    if(n/=0) then
      if(n/=nm*nfis.or.t/=2) error stop 'NUSIGF shape'
      call LCMGET(m,'NUSIGF',nus)
      if(any(.not.ieee_is_finite(nus))) error stop 'nonfinite NUSIGF'
    endif
    do r=1,nreg
      if(mat(r)<=0.or.key(r)<=0) cycle
      ix=key(r); checked=checked+1
      if(u(ix)<=0.or.u64(ix)<=0) neg=neg+1
      minphi=min(minphi,u64(ix))
      prod=0
      do j=1,nfis
        prod=prod+real(nus((j-1)*nm+mat(r)),real64)
      enddo
      term=real(vol(r),real64)*real(u(ix),real64)*prod
      norm=norm+term
      zone=mat1d(mod(r-1,3)+1); rate(zone)=rate(zone)+term
    enddo
  enddo
  if(neg/=0) error stop 'nonpositive active scalar flux'
  if(norm<=0.or.transfer(norm,0_int64)/=transfer(savednorm,0_int64)) error stop 'production norm mismatch'
  write(*,'(A,ES24.16)') 'SAVED-K64 ',k
  write(*,'(A,2(I0,1X),ES24.16)') 'SCALAR CHECKED/NONPOSITIVE/MIN ',checked,neg,minphi
  write(*,'(A,ES24.16)') 'NU-FISSION-NORM BITWISE PASS ',norm
  write(*,'(A,3ES16.8)') 'NU-FISSION-FRACTIONS ',rate/sum(rate)
  call LCMCL(ax,1); call LCMCL(trk,1); call LCMCL(mac,1)
  write(*,'(A)') 'SAVED-AXIAL READBACK PASS; NOT A COUPLED FIXED POINT'
contains
  subroutine require(p,name,wantn,wantt)
    type(c_ptr),intent(in) :: p
    character(*),intent(in) :: name
    integer,intent(in) :: wantn,wantt
    integer :: gotn,gott
    call LCMLEN(p,name,gotn,gott)
    if(gotn/=wantn.or.gott/=wantt) error stop 'record shape/type'
  end subroutine
  subroutine finite_record(p,name,length)
    type(c_ptr),intent(in) :: p
    character(*),intent(in) :: name
    integer,intent(in) :: length
    real(real64),allocatable :: values(:)
    call require(p,name,length,4)
    allocate(values(length)); call LCMGET(p,name,values)
    if(any(.not.ieee_is_finite(values))) error stop 'nonfinite state'
  end subroutine
end program
