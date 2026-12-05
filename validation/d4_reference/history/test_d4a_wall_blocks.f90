! Exercise matrix assembly only. The test ALSBD inspects the input blocks
! and supplies placeholders without solving a transport equation.
module wall_block_fixture
  implicit none
  integer, parameter :: nr=132,nz=12,nq=8,ns=3,nmat=18,iwall=127
  integer :: calls,modes
  logical :: propagate_lower
  double precision :: perimeter
  real :: basis(nr,nr),vol(nr),mu(nq),w(nq),pl(ns,nq)
end module

program test_d4a_wall_blocks
  use wall_block_fixture
  implicit none
  integer :: i,z,pass,unit,wall_index
  integer :: mat(nz,nr),zones(nz)
  real :: dz(nz),total(0:nmat),scat(0:nmat,ns)
  double precision :: radial(nr,ns),source(1,ns,nz,nr)
  double precision :: flux(1,ns,nz,nr),current(nz+1,nr),incoming(nq,nr)
  character(1024) :: config

  call get_environment_variable('SPOT_D4A_WALL_P1',config)
  open(newunit=unit,file=trim(config),status='old',action='read')
  read(unit,*) wall_index,perimeter
  close(unit)
  if (wall_index/=iwall) error stop 'incorrect wall fixture'
  do i=1,nr
    vol(i)=real(1+mod(i,4))
  enddo
  mu=[-.96028984,-.7966665,-.5255324,-.18343464,.18343464,.5255324,.7966665,.96028984]
  w=[.10122854,.22238103,.31370664,.36268377,.36268377,.31370664,.22238103,.10122854]
  pl(1,:)=1.0
  pl(2,:)=mu
  pl(3,:)=(3*mu**2-1)/2
  dz=12.5
  do z=1,nz
    zones(z)=1+(z-1)/4
  enddo
  total=0.0
  scat=0.0
  radial=0.0d0
  source=0.0d0
  mat=1
  ! In rank two the two wall coefficients are both nonzero and their
  ! projected wall block couples the two modes. The physical basis has
  ! a single wall coordinate.
  do pass=1,4
    modes=2
    if (pass>=3) modes=nr
    propagate_lower=mod(pass,2)==0
    basis=0.0
    if (modes==nr) then
      do i=1,nr
        basis(i,i)=real(1.0d0/sqrt(dble(vol(i))/sum(dble(vol))))
      enddo
    else
      basis(iwall-1,1:2)=[1.0,-1.0]
      basis(iwall,1:2)=[2.0,1.0]
    endif
    calls=0
    call SPOT1P64(1,nr,nz,1,nmat,ns,modes,1,nq,ns,.false.,zones,dz, &
      mat,total,scat,basis(:,1:modes),vol,radial,[1,1],[0.0,0.0],source,mu,w,pl,flux,current,incoming)
    if (modes==2.and.calls/=nz+1) error stop 'expected one coupled rank-two block per face'
    if (modes==nr.and.calls/=nr*(nz+1)) error stop 'expected one SN8 block per region and face'
  enddo
  print *, 'PASS: rank-2 and physical rank-132 wall matrices; all lower, diagonal, upper and vacuum blocks'
end program

subroutine ALSBD(n,nrhs,aug,info,ld)
  use wall_block_fixture
  implicit none
  integer :: n,nrhs,info,ld
  double precision :: aug(ld,n+nrhs)
  integer :: face,region,ir,ic,a,b,in,jn
  double precision :: mass,ang,kern,diag,lower,upper
  face=mod(calls,nz+1)
  region=1+calls/(nz+1)
  calls=calls+1
  if (modes==2.and.n/=2*nq) error stop 'wrong rank-two block size'
  if (modes==nr.and.n/=nq) error stop 'wrong physical block size'
  if (nrhs/=n+1.or.ld/=n) error stop 'unexpected linear-solver interface'
  do ir=1,n
    in=1+mod(ir-1,nq)
    a=region+(ir-1)/nq
    do ic=1,n
      jn=1+mod(ic-1,nq)
      b=region+(ic-1)/nq
      if ((face==0.and.mu(in)>0).or.(face==nz.and.mu(in)<0)) then
        diag=merge(1.0d0,0.0d0,ir==ic)
        lower=0.0d0
        upper=0.0d0
      else
        ang=dble(mu(in))*dble(w(jn))*dble(mu(jn))*sqrt(1.0d0-dble(mu(jn))**2) / &
          (acos(-1.0d0)*sum(dble(w)*dble(mu)**2))
        kern=6.25d0*ang*perimeter*dble(basis(iwall,a))*dble(basis(iwall,b))/sum(dble(vol))
        mass=0.0d0
        if (in==jn) mass=abs(dble(mu(in)))*sum(dble(vol)*dble(basis(:,a))*dble(basis(:,b)))/sum(dble(vol))
        diag=kern+mass
        lower=merge(kern-mass,0.0d0,mu(in)>0)
        upper=merge(kern-mass,0.0d0,mu(in)<0)
      endif
      if (propagate_lower.and.face>0) diag=diag-lower
      if (abs(aug(ir,ic)-diag)>2d-12.or.abs(aug(ir,n+ic)-upper)>2d-12) &
        error stop 'assembled matrix differs from the direct white-wall weak form'
    enddo
  enddo
  if (any(aug(:,2*n+1)/=0d0)) error stop 'unexpected source'
  ! For the second pass, Cprime=I makes the next diagonal expose its lower
  ! neighbor as D-L. The first pass uses Cprime=0 to inspect D directly.
  aug=0.0d0
  if (propagate_lower) then
    do ir=1,n
      aug(ir,n+ir)=1.0d0
    enddo
  endif
  info=0
end subroutine

subroutine XABORT(message)
  character(*) :: message
  error stop message
end subroutine
