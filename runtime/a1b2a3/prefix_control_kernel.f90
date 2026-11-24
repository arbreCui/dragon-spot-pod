! Algebra and explicit lifecycle for a fixed prefix-to-loop source candidate.
! No factorization, sweep, convergence decision, process launch or native I/O.
module SPOT_PREFIX_CONTROL_KERNEL_MOD
  use, intrinsic :: ieee_arithmetic
  implicit none
  private
  type, public :: prefix_control_state
    logical :: enabled=.false.,configured=.false.,anchored=.false.
    integer :: it=0,jt=0
    double precision, allocatable :: anchor(:,:,:)
  end type
  public :: PC_CONFIGURE,PC_BEGIN,PC_CAPTURE,PC_INJECT,PC_DUAL_ROW,PC_CANCEL_BOUND
contains
  subroutine PC_CONFIGURE(state,enabled,info)
    type(prefix_control_state),intent(inout) :: state
    logical,intent(in) :: enabled
    integer,intent(out) :: info
    type(ieee_round_type) :: mode
    info=1
    if(state%configured.or.state%it/=0.or.state%anchored) return
    if(enabled) then
      info=2
      if(radix(1.0d0)/=2.or.digits(1.0d0)/=53) return
      call ieee_get_rounding_mode(mode)
      if(mode/=ieee_nearest) return
      if(tiny(1.0d0)*epsilon(1.0d0)/=nearest(0.0d0,1.0d0)) return
    endif
    state%enabled=enabled; state%configured=.true.; info=0
  end subroutine

  pure subroutine PC_BEGIN(state,it,jt,loop_active,info)
    type(prefix_control_state),intent(inout) :: state
    integer,intent(in) :: it,jt
    logical,intent(in) :: loop_active
    integer,intent(out) :: info
    info=0
    if(.not.state%enabled) return
    info=1
    if(it/=1.or.jt/=state%jt+1.or.jt>30.or..not.loop_active) return
    if(jt>=11.and..not.state%anchored) return
    state%it=it; state%jt=jt; info=0
  end subroutine

  pure subroutine PC_CAPTURE(state,prefix_new,info)
    type(prefix_control_state),intent(inout) :: state
    double precision,intent(in) :: prefix_new(:,:,:)
    integer,intent(out) :: info
    info=0
    if(.not.state%enabled) return
    info=1
    if(state%it/=1.or.state%jt/=10.or.state%anchored) return
    if(any(shape(prefix_new)<=0)) return
    info=2
    if(any(.not.ieee_is_finite(prefix_new))) return
    allocate(state%anchor(size(prefix_new,1),size(prefix_new,2),size(prefix_new,3)))
    state%anchor=prefix_new; state%anchored=.true.; info=0
  end subroutine

  pure subroutine PC_INJECT(state,group,prefix_old,source,before,requested,info)
    type(prefix_control_state),intent(in) :: state
    integer,intent(in) :: group
    double precision,intent(in) :: prefix_old(:,:)
    double precision,intent(inout) :: source(:,:)
    double precision,intent(out) :: before(:,:),requested(:,:)
    integer,intent(out) :: info
    double precision :: candidate(size(source,1),size(source,2))
    integer :: l,z
    info=1; requested=0.0d0
    if(any(shape(before)/=shape(source)).or.any(shape(requested)/=shape(source))) return
    before=source
    info=0
    if(.not.state%enabled.or.state%jt<=10) return
    info=1
    if(.not.state%anchored.or.state%it/=1.or.state%jt>30) return
    if(group<1.or.group>size(state%anchor,3)) return
    if(any(shape(prefix_old)/=shape(source))) return
    if(any(shape(source)/=shape(state%anchor(:,:,group)))) return
    info=2
    if(any(.not.ieee_is_finite(source)).or.any(.not.ieee_is_finite(prefix_old))) return
    requested=state%anchor(:,:,group)-prefix_old
    if(any(.not.ieee_is_finite(requested))) return
    info=3
    if(state%jt==11.and.any(requested/=0.0d0)) return
    candidate=source
    ! Preserve the exact before bits for zero injection, including signed zero.
    do z=1,size(source,2)
      do l=1,size(source,1)
        if(requested(l,z)/=0.0d0) candidate(l,z)=source(l,z)+requested(l,z)
      enddo
    enddo
    info=2
    if(any(.not.ieee_is_finite(candidate))) return
    source=candidate; info=0
  end subroutine

  pure subroutine PC_CANCEL_BOUND(a,p,c,dx,ro,rc,dp,bound,info)
    double precision,intent(in) :: a,p,c,dx,ro,rc,dp
    double precision,intent(out) :: bound
    integer,intent(out) :: info
    double precision :: operands(7),gamma,u,term
    integer :: i
    info=1; bound=0.0d0; operands=[a,p,c,dx,ro,rc,dp]
    if(any(.not.ieee_is_finite(operands))) return
    u=epsilon(1.0d0)/2.0d0
    gamma=nearest((64.0d0*u)/(1.0d0-64.0d0*u),1.0d0)
    ! Scale first. Summing unscaled finite inputs can overflow unnecessarily.
    do i=1,7
      term=nearest(gamma*abs(operands(i)),1.0d0)
      bound=nearest(bound+term,1.0d0)
    enddo
    bound=nearest(bound+128.0d0*nearest(0.0d0,1.0d0),1.0d0)
    if(.not.ieee_is_finite(bound)) return
    info=0
  end subroutine

  pure subroutine PC_DUAL_ROW(q,ll_new,p_new,anchor,dx,a,r_original,r_control, &
      dp,gap,bound,info)
    double precision,intent(in) :: q,ll_new,p_new,anchor,dx
    double precision,intent(out) :: a,r_original,r_control,dp,gap,bound
    integer,intent(out) :: info
    double precision :: original_rhs,control_rhs,difference
    info=1; a=0.0d0; r_original=0.0d0; r_control=0.0d0
    dp=0.0d0; gap=0.0d0; bound=0.0d0
    if(any(.not.ieee_is_finite([q,ll_new,p_new,anchor,dx]))) return
    a=q+ll_new
    original_rhs=a+p_new; control_rhs=a+anchor
    r_original=original_rhs-dx; r_control=control_rhs-dx
    dp=p_new-anchor; difference=r_original-r_control; gap=difference-dp
    if(any(.not.ieee_is_finite([a,original_rhs,control_rhs,r_original,r_control,dp,difference,gap]))) return
    call PC_CANCEL_BOUND(a,p_new,anchor,dx,r_original,r_control,dp,bound,info)
    if(info/=0) return
    info=2
    if(abs(gap)>bound) return
    info=0
  end subroutine
end module SPOT_PREFIX_CONTROL_KERNEL_MOD
