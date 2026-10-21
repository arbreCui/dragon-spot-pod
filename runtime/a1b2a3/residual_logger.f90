! Independent diagnostics: private counters and output only, no solver writes.
module SPOT_RESIDUAL_LOG_MOD
  use iso_fortran_env, only: int64
  implicit none
  private
  integer, parameter :: MAX_EVENTS=8192
  integer, save :: sequence=0, current_outer=0, current_inner=0
  integer, save :: declared_maxout=0, declared_maxinr=0, declared_ngrp=0
  integer(int64), save :: started_count=-1_int64, clock_rate=0_int64
  public :: residual_emit, residual_phase, residual_config
contains
  subroutine residual_emit(event,it,jt,ig,igdeb,igbeg,state,evaluated,mask,values)
    character(len=*), intent(in) :: event
    integer, intent(in) :: it,jt,ig,igdeb,igbeg,state,evaluated,mask
    double precision, intent(in) :: values(6)
    character(len=64) :: out_event
    integer :: oi,oj,og,od,ob,os,oe,om
    double precision :: v(6), elapsed
    integer(int64) :: clock_count
    if(sequence >= MAX_EVENTS) return
    out_event=event
    oi=it; oj=jt; og=ig; od=igdeb; ob=igbeg
    os=state; oe=evaluated; om=mask; v=values
    if(sequence == MAX_EVENTS-1) then
      out_event='TRACE_LIMIT'
      oi=current_outer; oj=current_inner; og=0; od=0; ob=0
      os=0; oe=0; om=0; v=0.0D0
    endif
    call system_clock(clock_count,clock_rate)
    if(started_count < 0_int64) started_count=clock_count
    elapsed=dble(clock_count-started_count)/dble(clock_rate)
    sequence=sequence+1
    write(6,'(A,I0,A,A,11(A,I0),7(A,ES24.16E3))') &
      'SPOT_RESIDUAL_V1 seq=',sequence,' event=',trim(out_event), &
      ' it=',oi,' jt=',oj,' ig=',og,' igdeb=',od,' igbeg=',ob, &
      ' inner_state=',os,' iunk_eval=',oe,' mask=',om, &
      ' maxout=',declared_maxout,' maxinr=',declared_maxinr, &
      ' ngrp=',declared_ngrp,' einn=',v(1),' epsinr=',v(2), &
      ' eext=',v(3),' epsout=',v(4),' eunk=',v(5),' epsunk=',v(6), &
      ' elapsed=',elapsed
    flush(6)
  end subroutine residual_emit

  subroutine residual_phase(event,it,jt,ig,igdeb)
    character(len=*), intent(in) :: event
    integer, intent(in) :: it,jt,ig,igdeb
    integer :: oi,oj
    if(event == 'OUTER_BEGIN') then
      current_outer=it
      current_inner=0
    else if(event == 'INNER_BEGIN') then
      current_inner=jt
    endif
    oi=it; oj=jt
    if(event == 'GROUP_BEGIN' .or. event == 'GROUP_END') then
      if(current_outer /= 1 .or. current_inner /= 1) return
      if(.not.any(ig == [1,100,200,370])) return
      oi=current_outer; oj=current_inner
    endif
    call residual_emit(event,oi,oj,ig,igdeb,0,0,0,0, &
      [0.0D0,0.0D0,0.0D0,0.0D0,0.0D0,0.0D0])
  end subroutine residual_phase

  subroutine residual_config(maxout,maxinr,ngrp,epsinr,epsout,epsunk)
    integer, intent(in) :: maxout,maxinr,ngrp
    real, intent(in) :: epsinr,epsout,epsunk
    declared_maxout=maxout; declared_maxinr=maxinr; declared_ngrp=ngrp
    call residual_emit('SOLVER_CONFIG',0,0,0,0,0,0,0,3, &
      [0.0D0,dble(epsinr),0.0D0,dble(epsout),0.0D0,dble(epsunk)])
  end subroutine residual_config
end module SPOT_RESIDUAL_LOG_MOD

subroutine SPOT_RESIDUAL_EVENT(event,it,jt,ig,igdeb)
  use SPOT_RESIDUAL_LOG_MOD, only: residual_phase
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: it,jt,ig,igdeb
  call residual_phase(event,it,jt,ig,igdeb)
end subroutine SPOT_RESIDUAL_EVENT

subroutine SPOT_RESIDUAL_CONFIG(maxout,maxinr,ngrp,epsinr,epsout,epsunk)
  use SPOT_RESIDUAL_LOG_MOD, only: residual_config
  implicit none
  integer, intent(in) :: maxout,maxinr,ngrp
  real, intent(in) :: epsinr,epsout,epsunk
  call residual_config(maxout,maxinr,ngrp,epsinr,epsout,epsunk)
end subroutine SPOT_RESIDUAL_CONFIG

subroutine SPOT_RESIDUAL_INNER(event,it,jt,igbeg,igdeb,state,einn,epsinr)
  use SPOT_RESIDUAL_LOG_MOD, only: residual_emit
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: it,jt,igbeg,igdeb,state
  double precision, intent(in) :: einn
  real, intent(in) :: epsinr
  call residual_emit(event,it,jt,0,igdeb,igbeg,state,0,1, &
    [einn,dble(epsinr),0.0D0,0.0D0,0.0D0,0.0D0])
end subroutine SPOT_RESIDUAL_INNER

subroutine SPOT_RESIDUAL_OUTER(event,it,jt,igdeb,state,evaluated, &
    einn,epsinr,eext,epsout,eunk,epsunk)
  use SPOT_RESIDUAL_LOG_MOD, only: residual_emit
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: it,jt,igdeb,state,evaluated
  double precision, intent(in) :: einn,eext,eunk
  real, intent(in) :: epsinr,epsout,epsunk
  call residual_emit(event,it,jt,0,igdeb,0,state,evaluated,2, &
    [einn,dble(epsinr),eext,dble(epsout),eunk,dble(epsunk)])
end subroutine SPOT_RESIDUAL_OUTER
