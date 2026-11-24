module d4a_cached_sweep
  use, intrinsic :: iso_fortran_env, only : int32, int64, real32, real64
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  implicit none
  private
  public :: apply_d4a_response, force_track_sweep, used_table

  integer, parameter :: ng=370, nu=144, nr=132, nm=6, np=3
  real(real32), save :: reference_xs(-6:nm,ng,np)
  real(real64), allocatable, save :: response(:,:,:,:)
  logical, save :: force_track_sweep=.false., used_table=.false.
contains
  subroutine read_tables(nmu,nbtr,nmax,nbatch)
    integer, intent(in) :: nmu,nbtr,nmax,nbatch
    integer :: length,status,plane,unit
    integer(int32) :: header(9)
    integer(int64) :: file_size,expected_size
    character(len=:), allocatable :: directory
    character(len=1) :: number
    character(len=8) :: magic

    call get_environment_variable('SPOT_D4A_RESPONSE_DIR',length=length,status=status)
    if (status/=0 .or. length==0) error stop 'D4-A response directory is required'
    allocate(character(len=length)::directory)
    call get_environment_variable('SPOT_D4A_RESPONSE_DIR',value=directory,status=status)
    if (status/=0) error stop 'D4-A invalid response directory'
    expected_size=8_int64+9*4+(nm+7)*ng*4+int(nu,int64)*nu*ng*8
    allocate(response(nu,nu,ng,np))
    do plane=1,np
      write(number,'(I1)') plane
      open(newunit=unit,file=directory//'/plane'//number//'.bin',status='old', &
           access='stream',form='unformatted',action='read',iostat=status)
      if (status/=0) error stop 'D4-A missing native response'
      inquire(unit=unit,size=file_size)
      if (file_size/=expected_size) error stop 'D4-A incomplete response'
      read(unit,iostat=status) magic,header
      if (status/=0 .or. magic/='D4TRAW01') error stop 'D4-A wrong response header'
      if (any(header/=[plane,ng,nu,nr,nm,nmu,nbtr,nmax,nbatch])) error stop 'D4-A incompatible track dimensions'
      read(unit,iostat=status) reference_xs(:,:,plane),response(:,:,:,plane)
      close(unit)
      if (status/=0) error stop 'D4-A response read failed'
      if (.not.all(ieee_is_finite(response(:,:,:,plane)))) error stop 'D4-A non-finite response'
      if (.not.all(ieee_is_finite(reference_xs(:,:,plane)))) error stop 'D4-A non-finite cross section'
    enddo
    write(6,'(A)') 'D4A-CACHED-SWEEP ACTIVE: native raw MCGFCF tables; original track sweep on retirement'
  end subroutine

  subroutine apply_d4a_response(nreg,nmix,nmu,nbtr,nmax,nbatch,ngind,xs,active,source,raw)
    integer, intent(in) :: nreg,nmix,nmu,nbtr,nmax,nbatch,ngind(:)
    real(real32), intent(in) :: xs(-6:,:)
    logical, intent(in) :: active(:)
    real(real64), intent(in) :: source(:,:)
    real(real64), intent(inout) :: raw(:,:)
    integer :: plane,p,i,g,matches

    used_table=.false.
    if (force_track_sweep) return
    if (nreg/=nr .or. nmix/=nm .or. size(raw,1)/=nu) error stop 'D4-A incompatible sweep geometry'
    if (.not.allocated(response)) call read_tables(nmu,nbtr,nmax,nbatch)
    matches=0
    plane=0
    do p=1,np
      do i=1,size(ngind)
        if (any(xs(:,i)/=reference_xs(:,ngind(i),p))) exit
      enddo
      if (i>size(ngind)) then
        matches=matches+1
        plane=p
      endif
    enddo
    if (matches==0) error stop 'D4-A live cross sections differ from all tabulated planes'
    ! A shared suffix alone need not identify the material plane. In that
    ! case the caller uses the unmodified track sweep.
    if (matches/=1) return
    do i=1,size(ngind)
      if (.not.active(i)) cycle
      g=ngind(i)
      raw(:,i)=matmul(response(:,:,g,plane),source(:,i))
    enddo
    used_table=.true.
  end subroutine
end module
