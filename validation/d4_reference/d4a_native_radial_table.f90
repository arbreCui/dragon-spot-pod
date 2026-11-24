! Sample the archived SAL operator on coordinate sources, before MCGFST/ACA.
! The final, independent signed source is evaluated by the same native call.
program d4a_native_radial_table
  use iso_fortran_env, only: int32,real32,real64,int64,output_unit
  use ieee_arithmetic, only: ieee_is_finite
  use omp_lib, only: omp_get_max_threads,omp_get_num_threads
  implicit none
  integer, parameter :: ng=370, nr=132, nb=12, nu=nr+nb, nm=6
  integer(int32) :: hdr(9), nang,skip,key(nr),cur(nb),zone(nu),isgn(4,1),keyani(1)
  integer :: nmu,nmax,nbatch,ntrack,i,j,g,rays,inp,out,proof,ios,team
  integer(int64) :: t0,now,rate
  real(real32),allocatable :: cpo(:),zmu(:),wzmu(:)
  real(real32) :: sigal(-6:nm,ng)
  real(real64),allocatable :: caz0(:),caz1(:),caz2(:),matrix(:,:,:)
  real(real64) :: source(nu,ng), response(nu,ng),xsi(nb)
  logical :: nconv(ng)
  character(len=1024) :: inputs,track_path,target,check_path
  external :: MCGFFIR64_RANK_ADAPTER,MCGFFAR,MCGFFAL,MCGSCA

  if(command_argument_count()/=4) error stop 'usage: generator INPUTS RAYS TABLE PROOF'
  call get_command_argument(1,inputs)
  call get_command_argument(2,track_path)
  call get_command_argument(3,target)
  call get_command_argument(4,check_path)
  open(newunit=inp,file=trim(inputs),status='old',form='unformatted',access='stream',action='read')
  read(inp) hdr,nang,skip
  if(any(hdr(2:5)/=[ng,nu,nr,nm])) error stop 'unexpected D4-A size'
  nmu=hdr(6); ntrack=hdr(7); nmax=hdr(8); nbatch=hdr(9)
  if (nang/=48 .or. nmu/=4 .or. nmax/=144 .or. nbatch/=100 .or. ntrack<1) error stop 'unexpected tracking'
  allocate(cpo(nmu),zmu(nmu),wzmu(nmu),caz0(nang),caz1(nang),caz2(nang),matrix(nu,nu,ng))
  read(inp) key,cur,zone,cpo,zmu,wzmu,caz1,caz2,sigal
  close(inp)
  nconv=.true.; caz0=0; xsi=0
  call MOCIK3(0,1,4,isgn,keyani)
  if(any(isgn/=1) .or. keyani(1)/=0) error stop 'wrong angular basis'
  call XDRTA2()
  if (omp_get_max_threads()>8) error stop 'radial sweep capped at eight threads'
  !$omp parallel
  !$omp single
  team=omp_get_num_threads()
  !$omp end single
  !$omp end parallel
  write(output_unit,'(A,I0)') 'radial sweep threads=',team
  open(newunit=rays,file=trim(track_path),status='old',form='unformatted',action='read')
  call system_clock(t0,rate)
  do j=1,nu
    source=0
    source(j,:)=1
    call rewind_tracks()
    call unit_sweep(j)
    matrix(:,j,:)=response
    if (mod(j,12)==0 .or. j==1) then
      call system_clock(now)
      write(output_unit,'(A,I0,A,I0,A,F12.3)') 'plane=',hdr(1),' column=',j,' seconds=',real(now-t0,real64)/rate
      flush(output_unit)
    end if
  end do
  ! Fully populated group-dependent signed source, including boundary slots.
  do g=1,ng
    do i=1,nu
      source(i,g)=real(mod(73*i+29*g+17*i*g,251)-125,real64)/127
    end do
  end do
  call sweep()
  close(rays)
  if(.not.all(ieee_is_finite(matrix)) .or. .not.all(ieee_is_finite(response))) error stop 'nonfinite raw scores'
  open(newunit=out,file=trim(target),status='new',form='unformatted',access='stream',action='write')
  write(out) 'D4TRAW01',hdr,sigal,matrix
  close(out)
  open(newunit=proof,file=trim(check_path),status='new',form='unformatted',access='stream',action='write')
  write(proof) source,response
  close(proof)
contains
  subroutine sweep()
    call rewind_tracks()
    call MCGFCF(MCGFFIR64_RANK_ADAPTER,MCGFFAR,MCGFFAL,MCGSCA, &
      rays,ntrack,nmax,2,nu,nu,nr,nm,ng,nang,nmu,1,1,4,1,1,1,key,cur,zone,nconv, &
      caz0,caz1,caz2,cpo,zmu,wzmu,source,sigal,isgn,0,nb,nbatch,xsi,response)
  end subroutine

  subroutine rewind_tracks()
    integer :: record
    rewind(rays)
    do record=1,skip
      read(rays,iostat=ios)
      if(ios/=0) error stop 'invalid ray header'
    end do
  end subroutine

  subroutine unit_sweep(slot)
    ! Specialize the stored MCGFCF 2-D isotropic, noncyclic branch for
    ! one coordinate input. A ray missing that slot both in its interior
    ! and at its endpoints has identically zero incoming/volume source.
    integer, intent(in) :: slot
    integer :: first,last,iline,nsub,ns,angle,gidx,l,im,active,hit,seg
    integer :: regs(nmax,nbatch),lengths(nbatch),keep(nbatch)
    real(real64) :: h(nmax),hpolar(nmax,nmu,nbatch),weights(nmu,nbatch)
    real(real64) :: w,zm,flux(nu),b(2*nmax),omega(3)
    response=0
    omega=0 ! The MCGFFIR IDIR=0 branch does not use OMEGA2.
    do first=1,ntrack,nbatch
      last=min(ntrack,first+nbatch-1)
      active=0
      do iline=first,last
        l=iline-first+1
        read(rays) nsub,ns,w,angle,(regs(seg,l),seg=1,ns),(h(seg),seg=1,ns)
        if(nsub/=1 .or. ns<2 .or. ns>nmax) error stop 'invalid SAL segment record'
        if(cur(-regs(1,l))/=slot .and. cur(-regs(ns,l))/=slot .and. .not.any(regs(2:ns-1,l)==slot)) cycle
        active=active+1
        keep(active)=l
        lengths(l)=ns
        do im=1,nmu
          zm=real(zmu(im),real64)
          weights(im,l)=w*real(wzmu(im),real64)
          hpolar(2:ns-1,im,l)=h(2:ns-1)*zm
        end do
      end do
      if(active==0) cycle
      !$omp parallel do schedule(static) private(flux,b,l,im,hit)
      do gidx=1,ng
        flux=0
        do hit=1,active
          l=keep(hit)
          do im=1,nmu
            call MCGFFIR64_RANK_ADAPTER(MCGSCA,nu,nu,nm,lengths(l),hpolar(1,im,l),regs(1,l),zone, &
              sigal(0,gidx),source(1,gidx),nr,key,cur,flux,b,weights(im,l),omega,0,nb,xsi)
          end do
        end do
        response(:,gidx)=response(:,gidx)+flux
      end do
      !$omp end parallel do
    end do
  end subroutine
end program
