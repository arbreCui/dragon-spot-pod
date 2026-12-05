! Compare the native MCGFCF calls on the archived signed holdout and SAL tracks.
program d4a_radial_sweep_bench
  use iso_fortran_env, only: int32, int64, real32, real64
  use omp_lib, only: omp_get_num_threads
  implicit none
  integer, parameter :: ng=370, nr=132, nb=12, nu=144, nm=6, nmu=4, nang=48
  integer(int32) :: header(11), key(nr), cur(nb), zone(nu), isgn(4,1), keyani(1)
  integer :: f,rays,i,repetitions,team
  integer(int64) :: start,finish,ticks
  real(real32) :: cpo(nmu),zmu(nmu),wzmu(nmu),sigal(-6:nm,ng)
  real(real64) :: caz0(nang),caz1(nang),caz2(nang),src(nu,ng),flux(nu,ng),xsi(nb)
  logical :: nconv(ng)
  character(512) :: path
  external MCGFFIR64_RANK_ADAPTER, MCGFFAR, MCGFFAL, MCGSCA
  call get_command_argument(1,path)
  open(newunit=f,file=trim(path)//'/plane1.input',status='old',form='unformatted',access='stream')
  read(f) header,key,cur,zone,cpo,zmu,wzmu,caz1,caz2,sigal
  close(f)
  if(any(header/=[1,ng,nu,nr,nm,nmu,200,144,100,nang,0])) error stop 'not the two native batches'
  open(newunit=f,file=trim(path)//'/plane1.check',status='old',form='unformatted',access='stream')
  read(f) src
  close(f)
  open(newunit=rays,file=trim(path)//'/sampled_rays.bin',status='old',form='unformatted')
  nconv=.true.; caz0=0; xsi=0
  call MOCIK3(0,1,4,isgn,keyani)
  call XDRTA2()
  call get_command_argument(3,path)
  read(path,*) repetitions
!$omp parallel
!$omp single
  team=omp_get_num_threads()
!$omp end single
!$omp end parallel
  call sweep()
  call system_clock(start,ticks)
  do i=1,repetitions
    call sweep()
  end do
  call system_clock(finish)
  print '(I0,1X,F12.6)',team,real(finish-start,real64)/ticks
  close(rays)
  call get_command_argument(2,path)
  open(newunit=f,file=trim(path),status='new',form='unformatted',access='stream')
  write(f) flux
  close(f)
contains
  subroutine sweep()
    rewind(rays)
    call MCGFCF(MCGFFIR64_RANK_ADAPTER,MCGFFAR,MCGFFAL,MCGSCA, &
      rays,header(7),header(8),2,nu,nu,nr,nm,ng,nang,nmu,1,1,4,1,1,1,key,cur,zone,nconv, &
      caz0,caz1,caz2,cpo,zmu,wzmu,src,sigal,isgn,0,nb,header(9),xsi,flux)
  end subroutine
end program
