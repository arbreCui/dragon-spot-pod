! AAA trial-side trace for the shared 370-group, H150, rank-one SN32 model.
! The positive azimuth density is normalized at each axial ordinate. The
! integrated white operator needs only its measured mean horizontal cosine.
module AAA_WALL_RECONSTRUCTION
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  private
  real(8), parameter, public :: AAA_WALL_AMPLITUDE=1.4618902781974712d0
  real(8), parameter, public :: AAA_WALL_DIRECTION=1.1306977099737725d0
  public :: AAA_WALL_SELECTED, AAA_WALL_ODD_KERNEL, AAA_WALL_TARGET_GAINS
  ! Optional observation of the actual converged native modal solution.
  ! No observation arrays are allocated by the production caller.
  logical, public, save :: AAA_WALL_CAPTURE=.false.
  real(8), public, save, allocatable :: AAA_WALL_CELL(:,:), AAA_WALL_FACE(:,:), AAA_WALL_GAIN(:)
  public :: AAA_WALL_OBSERVE
contains
  logical function AAA_WALL_SELECTED(white_enabled) result(selected)
    logical, intent(in) :: white_enabled
    character(32) :: mode
    integer :: status
    selected=.false.
    if (.not.white_enabled) return
    call get_environment_variable('SPOT_AAA_WALL_TRACE',mode,status=status)
    if (status==1) return
    if (status/=0) call XABORT('AAA WHITE: INVALID TRACE SELECTOR.')
    select case(trim(mode))
    case('original')
      return
    case('reconstructed')
      selected=.true.
    case default
      call XABORT('AAA WHITE: EXPECTED original OR reconstructed.')
    end select
  end function

  subroutine AAA_WALL_ODD_KERNEL(mu,opposite,perimeter,area,odd_kernel)
    real, intent(in) :: mu(:)
    integer, intent(in) :: opposite(:)
    real(8), intent(in) :: perimeter,area
    real(8), intent(out) :: odd_kernel(:,:)
    real(8) :: half_loss
    integer :: i
    odd_kernel=0.0d0
    do i=1,size(mu)
      half_loss=(perimeter/(acos(-1.0d0)*area))*sqrt(1.0d0-real(mu(i),8)**2)/2.0d0
      odd_kernel(i,i)=half_loss
      odd_kernel(i,opposite(i))=-half_loss
    enddo
  end subroutine

  ! At fixed group/layer there is a single multiplier for all mirrored
  ! ordinates. Positivity of e +/- g*o requires g <= e/abs(o). The margin
  ! applies only to an active bound and is not a flux floor.
  subroutine AAA_WALL_TARGET_GAINS(cell,trace_basis,opposite,ceiling,gain,target,positive)
    real(8), intent(in) :: cell(:,:),trace_basis,ceiling(:),gain(:)
    integer, intent(in) :: opposite(:)
    real(8), intent(out) :: target(:)
    logical, intent(out) :: positive
    real(8) :: here,mirror,even,odd,bound
    integer :: i,z
    positive=.true.
    do z=1,size(cell,2)
      bound=ceiling(z)
      do i=1,size(cell,1)
        if (opposite(i)<i) cycle
        here=trace_basis*cell(i,z)
        mirror=trace_basis*cell(opposite(i),z)
        if (.not.ieee_is_finite(here) .or. .not.ieee_is_finite(mirror) .or. min(here,mirror)<0.0d0) &
          call XABORT('AAA WHITE: NONPOSITIVE-TRACE RECONSTRUCTION HAS INVALID CELL FIELD.')
        even=0.5d0*(here+mirror)
        odd=0.5d0*abs(here-mirror)
        if (gain(z)*odd>even) positive=.false.
        ! Only divide when the bound is active; isotropic and zero fields are valid.
        if (bound*odd>even) bound=even/odd
      enddo
      target(z)=ceiling(z)
      if (bound<ceiling(z)) target(z)=1.0d0+(bound-1.0d0)*(1.0d0-1.0d-8)
    enddo
  end subroutine

  subroutine AAA_WALL_OBSERVE(cell,face,gain)
    real(8), intent(in) :: cell(:,:),face(:,:),gain(:)
    if (.not.AAA_WALL_CAPTURE) return
    AAA_WALL_CELL=cell
    AAA_WALL_FACE=face
    AAA_WALL_GAIN=gain
  end subroutine
end module
