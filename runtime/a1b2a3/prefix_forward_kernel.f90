! Read-only first-forward instrumentation. No solve, fitted tolerance, or floor.
module SPOT_PREFIX_FORWARD_KERNEL_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  private
  type, public :: PF_STATE
    logical :: enabled=.false., begun=.false., first_done=.false.
    integer :: it=0, jt=0, phase=0, next_group=1, groups=0, prefix=0
  end type
  public :: PF_CONFIGURE_STATE,PF_BEGIN_STATE,PF_STAGE_STATE,PF_CAPTURE_STATE,PF_END_STATE
  public :: PF_IT1_END_STATE
  public :: PF_EDGE_VALID,PF_SOURCE_TERM,PF_DUAL_ROW
contains
  pure subroutine PF_CONFIGURE_STATE(s,info)
    type(PF_STATE),intent(inout) :: s
    integer,intent(out) :: info
    info=1
    if(s%enabled.or.s%begun.or.s%first_done) return
    s%enabled=.true.; info=0
  end subroutine

  pure subroutine PF_BEGIN_STATE(s,it,jt,groups,prefix,info)
    type(PF_STATE),intent(inout) :: s
    integer,intent(in) :: it,jt,groups,prefix
    integer,intent(out) :: info
    info=0
    if(.not.s%enabled) return
    info=1
    if(s%begun.or.groups<=1.or.prefix<1.or.prefix>=groups) return
    if(it/=1.or.jt<1.or.jt>30) return
    if(.not.s%first_done) then
      if(it/=1.or.jt/=1.or.s%it/=0.or.s%jt/=0) return
    else
      if(it/=1.or.jt/=s%jt+1.or.groups/=s%groups.or.prefix/=s%prefix) return
    endif
    s%it=it; s%jt=jt; s%groups=groups; s%prefix=prefix
    s%begun=.true.; s%phase=0; s%next_group=1; info=0
  end subroutine

  pure subroutine PF_IT1_END_STATE(s,it,jt,info)
    type(PF_STATE),intent(in) :: s
    integer,intent(in) :: it,jt
    integer,intent(out) :: info
    info=1
    if(.not.s%enabled.or.s%begun.or..not.s%first_done) return
    if(it/=1.or.it/=s%it.or.jt/=s%jt.or.jt<1.or.jt>30) return
    ! A legitimate early natural exit is distinct from a complete window.
    ! The caller records that distinction and stops; neither grants admission.
    info=0
  end subroutine

  pure subroutine PF_STAGE_STATE(s,it,jt,stage,info)
    type(PF_STATE),intent(inout) :: s
    integer,intent(in) :: it,jt,stage
    integer,intent(out) :: info
    info=1
    if(.not.s%enabled.or..not.s%begun.or.s%first_done) return
    if(it/=1.or.jt/=1.or.it/=s%it.or.jt/=s%jt) return
    if(stage==1) then
      if(s%phase/=0.or.s%next_group/=1) return
    else if(stage==2) then
      if(s%phase/=1.or.s%next_group/=s%prefix+1) return
    else
      return
    endif
    s%phase=stage; info=0
  end subroutine

  pure subroutine PF_CAPTURE_STATE(s,g,info)
    type(PF_STATE),intent(inout) :: s
    integer,intent(in) :: g
    integer,intent(out) :: info
    info=0
    if(.not.s%enabled) return
    info=1
    if(.not.s%begun.or.g<1.or.g>s%groups) return
    if(.not.s%first_done) then
      if(g/=s%next_group) return
      if(g<=s%prefix.and.s%phase/=1) return
      if(g>s%prefix.and.s%phase/=2) return
      s%next_group=g+1
    endif
    info=0
  end subroutine

  pure subroutine PF_END_STATE(s,info)
    type(PF_STATE),intent(inout) :: s
    integer,intent(out) :: info
    info=0
    if(.not.s%enabled) return
    info=1
    if(.not.s%begun) return
    if(.not.s%first_done) then
      if(s%phase/=2.or.s%next_group/=s%groups+1) return
      s%first_done=.true.
    endif
    s%begun=.false.; info=0
  end subroutine

  pure logical function PF_EDGE_VALID(recipient,donor,prefix,groups,x) result(valid)
    integer,intent(in) :: recipient,donor,prefix,groups
    double precision,intent(in) :: x
    valid=.false.
    if(groups<=1.or.prefix<1.or.prefix>=groups) return
    if(min(recipient,donor)<1.or.max(recipient,donor)>groups) return
    if(.not.ieee_is_finite(x)) return
    ! A self term belongs to D and is excluded from source accumulation.
    if(recipient<=prefix.and.donor>recipient.and.x/=0.0d0) return
    valid=.true.
  end function

  pure subroutine PF_SOURCE_TERM(first,recipient,donor,prefix,groups,x,old,new,source,combined,info)
    logical,intent(in) :: first
    integer,intent(in) :: recipient,donor,prefix,groups
    double precision,intent(in) :: x,old,new
    double precision,intent(inout) :: source,combined
    integer,intent(out) :: info
    double precision :: value,term
    info=1
    if(.not.PF_EDGE_VALID(recipient,donor,prefix,groups,x)) return
    if(.not.all(ieee_is_finite([old,new,source,combined]))) return
    if(donor==recipient.or.x==0.0d0) then
      info=0; return
    endif
    value=old
    if(first.and.recipient<=prefix) value=new
    term=x*value
    source=source+term; combined=combined+term
    info=2
    if(.not.all(ieee_is_finite([term,source,combined]))) return
    info=0
  end subroutine

  pure subroutine PF_DUAL_ROW(first,g,prefix,q,sold,snew,actual,dx,formed,row,info)
    logical,intent(in) :: first
    integer,intent(in) :: g,prefix
    double precision,intent(in) :: q,sold,snew,actual,dx,formed
    double precision,intent(out) :: row(10)
    integer,intent(out) :: info
    double precision :: smix,d,e,r
    ! row: d,e,r,identity,V1 old assembly, synchronous source change,
    ! mixed source change, physical assembly, projection-order gap, smix.
    ! V1 old assembly is descriptive; it is NOT the mixed assembly gate.
    row=0.0d0; info=1
    if(g<1.or.prefix<1) return
    if(.not.all(ieee_is_finite([q,sold,snew,actual,dx,formed]))) return
    smix=sold
    if(first.and.g<=prefix) smix=snew
    d=dx-actual; e=actual-q-smix; r=q+snew-dx
    row=[d,e,r,r-((snew-smix)-d-e),actual-q-sold,snew-sold, &
      snew-smix,actual-formed,formed-q-smix,smix]
    info=2
    if(.not.all(ieee_is_finite(row))) return
    info=0
  end subroutine
end module SPOT_PREFIX_FORWARD_KERNEL_MOD
