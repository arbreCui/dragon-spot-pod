! Independent diagnostics: private counters and output only, no solver writes.
module SPOT_GROUPED_LOG_MOD
  use iso_fortran_env, only: int64
  implicit none
  private
  integer, parameter :: MAX_EVENTS=8192
  integer, save :: sequence=0, current_outer=0, current_inner=0
  integer, save :: declared_maxout=0, declared_maxinr=0, declared_ngrp=0
  integer(int64), save :: started_count=-1_int64, clock_rate=0_int64
  public :: grouped_emit, grouped_phase, grouped_config, grouped_elapsed
contains
  function grouped_elapsed() result(elapsed)
    double precision :: elapsed
    integer(int64) :: clock_count
    call system_clock(clock_count,clock_rate)
    if(started_count < 0_int64) started_count=clock_count
    elapsed=dble(clock_count-started_count)/dble(clock_rate)
  end function grouped_elapsed

  subroutine grouped_emit(event,it,jt,ig,igdeb,igbeg,state,evaluated,mask,values)
    character(len=*), intent(in) :: event
    integer, intent(in) :: it,jt,ig,igdeb,igbeg,state,evaluated,mask
    double precision, intent(in) :: values(6)
    character(len=64) :: out_event
    integer :: oi,oj,og,od,ob,os,oe,om
    double precision :: v(6), elapsed
    if(sequence >= MAX_EVENTS) return
    out_event=event
    oi=it; oj=jt; og=ig; od=igdeb; ob=igbeg
    os=state; oe=evaluated; om=mask; v=values
    if(sequence == MAX_EVENTS-1) then
      out_event='TRACE_LIMIT'
      oi=current_outer; oj=current_inner; og=0; od=0; ob=0
      os=0; oe=0; om=0; v=0.0D0
    endif
    elapsed=grouped_elapsed()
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
  end subroutine grouped_emit

  subroutine grouped_phase(event,it,jt,ig,igdeb)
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
    call grouped_emit(event,oi,oj,ig,igdeb,0,0,0,0, &
      [0.0D0,0.0D0,0.0D0,0.0D0,0.0D0,0.0D0])
  end subroutine grouped_phase

  subroutine grouped_config(maxout,maxinr,ngrp,epsinr,epsout,epsunk)
    integer, intent(in) :: maxout,maxinr,ngrp
    real, intent(in) :: epsinr,epsout,epsunk
    declared_maxout=maxout; declared_maxinr=maxinr; declared_ngrp=ngrp
    call grouped_emit('SOLVER_CONFIG',0,0,0,0,0,0,0,3, &
      [0.0D0,dble(epsinr),0.0D0,dble(epsout),0.0D0,dble(epsunk)])
  end subroutine grouped_config
end module SPOT_GROUPED_LOG_MOD

subroutine SPOT_GROUPED_EVENT(event,it,jt,ig,igdeb)
  use SPOT_GROUPED_LOG_MOD, only: grouped_phase
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: it,jt,ig,igdeb
  call grouped_phase(event,it,jt,ig,igdeb)
end subroutine SPOT_GROUPED_EVENT

subroutine SPOT_GROUPED_CONFIG(maxout,maxinr,ngrp,epsinr,epsout,epsunk)
  use SPOT_GROUPED_LOG_MOD, only: grouped_config
  implicit none
  integer, intent(in) :: maxout,maxinr,ngrp
  real, intent(in) :: epsinr,epsout,epsunk
  call grouped_config(maxout,maxinr,ngrp,epsinr,epsout,epsunk)
end subroutine SPOT_GROUPED_CONFIG

subroutine SPOT_GROUPED_INNER(event,it,jt,igbeg,igdeb,state,einn,epsinr)
  use SPOT_GROUPED_LOG_MOD, only: grouped_emit
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: it,jt,igbeg,igdeb,state
  double precision, intent(in) :: einn
  real, intent(in) :: epsinr
  call grouped_emit(event,it,jt,0,igdeb,igbeg,state,0,1, &
    [einn,dble(epsinr),0.0D0,0.0D0,0.0D0,0.0D0])
end subroutine SPOT_GROUPED_INNER

subroutine SPOT_GROUPED_OUTER(event,it,jt,igdeb,state,evaluated, &
    einn,epsinr,eext,epsout,eunk,epsunk)
  use SPOT_GROUPED_LOG_MOD, only: grouped_emit
  implicit none
  character(len=*), intent(in) :: event
  integer, intent(in) :: it,jt,igdeb,state,evaluated
  double precision, intent(in) :: einn,eext,eunk
  real, intent(in) :: epsinr,epsout,epsunk
  call grouped_emit(event,it,jt,0,igdeb,0,state,evaluated,2, &
    [einn,dble(epsinr),eext,dble(epsout),eunk,dble(epsunk)])
end subroutine SPOT_GROUPED_OUTER

! Private diagnostic copy of scalar KEYFLX values; never writes solver arrays.
module SPOT_GROUPED_STATS_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer, parameter :: MAX_GROUPS=370, MAX_GROUP_EVENTS=8192, TOP_COUNT=3
  type :: group_record
    double precision :: numer=0D0,denom=0D0,ratio=0D0
    double precision :: old_value=0D0,new_value=0D0,den_new=0D0
    integer :: diff_region=0,diff_index=0,den_region=0,den_index=0
    integer :: neg_old=0,neg_new=0
    logical :: captured=.false.,ratio_set=.false.,finite=.true.,witness=.false.
  end type
  type(group_record), save :: records(MAX_GROUPS)
  integer, save :: group_seq=0,active_it=0,active_jt=0,saved_nreg=0,saved_nunk=0
  integer, save :: saved_ncptm=0,saved_nctot=0,saved_accel=0
  double precision, save :: saved_zmu=0D0
  logical, save :: bad_capture=.false.,halted=.false.
  public :: capture,record_ratio,dump_groups,record_acceleration
contains
  logical function reserve(it,jt)
    integer,intent(in) :: it,jt
    reserve=.false.
    if(halted.or.group_seq>=MAX_GROUP_EVENTS) return
    group_seq=group_seq+1
    if(group_seq==MAX_GROUP_EVENTS) then
      write(6,'(A,I0,A,I0,A,I0)') 'SPOT_GROUPED_V1 seq=',group_seq, &
        ' event=TRACE_LIMIT it=',it,' jt=',jt
      flush(6)
      return
    endif
    reserve=.true.
  end function reserve

  subroutine emit_error(it,jt,code)
    integer,intent(in) :: it,jt
    character(len=*),intent(in) :: code
    if(.not.reserve(it,jt)) return
    write(6,'(A,I0,A,I0,A,I0,A,A)') 'SPOT_GROUPED_V1 seq=',group_seq, &
      ' event=ERROR it=',it,' jt=',jt,' code=',code
    flush(6)
    halted=.true.
  end subroutine emit_error

  subroutine record_acceleration(it,jt,ncptm,nctot,zmu,accelerated)
    integer,intent(in) :: it,jt,ncptm,nctot
    real,intent(in) :: zmu
    logical,intent(in) :: accelerated
    if(halted.or.group_seq>=MAX_GROUP_EVENTS) return
    records=group_record()
    active_it=it;active_jt=jt;saved_nreg=0;saved_nunk=0
    saved_ncptm=ncptm;saved_nctot=nctot;saved_zmu=dble(zmu)
    saved_accel=merge(1,0,accelerated);bad_capture=.false.
  end subroutine record_acceleration

  subroutine capture(it,jt,ig,ngrp,nreg,nunk,key,old,new,numer,denom)
    integer,intent(in) :: it,jt,ig,ngrp,nreg,nunk,key(nreg)
    double precision,intent(in) :: old(nunk),new(nunk),numer,denom
    integer :: ir,ind
    double precision :: diff,maxdiff,maxden
    type(group_record) :: r
    if(halted.or.group_seq>=MAX_GROUP_EVENTS) return
    if(ngrp/=MAX_GROUPS.or.ig<1.or.ig>MAX_GROUPS.or.nreg<1.or.nunk<1) then
      call emit_error(it,jt,'BAD_DIMENSIONS');return
    endif
    if(it/=active_it.or.jt/=active_jt.or.records(ig)%captured) then
      bad_capture=.true.;return
    endif
    if(saved_nreg==0) then
      saved_nreg=nreg;saved_nunk=nunk
    endif
    if(saved_nreg/=nreg.or.saved_nunk/=nunk) then
      bad_capture=.true.;return
    endif
    r=group_record();r%numer=numer;r%denom=denom
    r%finite=ieee_is_finite(numer).and.ieee_is_finite(denom)
    maxdiff=0D0;maxden=0D0
    do ir=1,nreg
      ind=key(ir)
      if(ind==0) cycle
      if(ind<1.or.ind>nunk) then
        bad_capture=.true.;return
      endif
      r%finite=r%finite.and.ieee_is_finite(old(ind)).and.ieee_is_finite(new(ind))
      if(old(ind)<0D0) r%neg_old=r%neg_old+1
      if(new(ind)<0D0) r%neg_new=r%neg_new+1
      diff=abs(old(ind)-new(ind))
      if(r%diff_region==0.or.diff>maxdiff) then
        r%diff_region=ir;r%diff_index=ind;r%old_value=old(ind);r%new_value=new(ind)
      endif
      if(r%den_region==0.or.abs(new(ind))>maxden) then
        r%den_region=ir;r%den_index=ind;r%den_new=new(ind)
      endif
      maxdiff=max(maxdiff,diff);maxden=max(maxden,abs(new(ind)))
    enddo
    r%witness=r%finite.and.maxdiff==numer.and.maxden==denom.and.r%diff_region>0
    r%captured=.true.;records(ig)=r
  end subroutine capture

  subroutine record_ratio(it,jt,ig,ratio)
    integer,intent(in) :: it,jt,ig
    double precision,intent(in) :: ratio
    if(halted.or.group_seq>=MAX_GROUP_EVENTS) return
    if(ig<1.or.ig>MAX_GROUPS) then
      call emit_error(it,jt,'BAD_DIMENSIONS');return
    endif
    if(it/=active_it.or.jt/=active_jt.or..not.records(ig)%captured.or.records(ig)%ratio_set) then
      bad_capture=.true.;return
    endif
    records(ig)%ratio=ratio;records(ig)%ratio_set=.true.
    records(ig)%finite=records(ig)%finite.and.ieee_is_finite(ratio)
  end subroutine record_ratio

  subroutine write_row(it,jt,rank,ig)
    integer,intent(in) :: it,jt,rank,ig
    type(group_record) :: r
    r=records(ig)
    write(6,'(A,I0,A,I0,A,I0,A,I0,A,I0,3(A,ES24.16E3),2(A,I0),'// &
      '2(A,ES24.16E3),2(A,I0),A,ES24.16E3,5(A,I0))') &
      'SPOT_GROUPED_V1 seq=',group_seq,' event=ROW it=',it,' jt=',jt, &
      ' rank=',rank,' ig=',ig,' numer=',r%numer,' denom=',r%denom,' ratio=',r%ratio, &
      ' diff_region=',r%diff_region,' diff_index=',r%diff_index, &
      ' old=',r%old_value,' new=',r%new_value,' den_region=',r%den_region, &
      ' den_index=',r%den_index,' den_new=',r%den_new,' neg_old=',r%neg_old, &
      ' neg_new=',r%neg_new,' zero_den=',merge(1,0,r%denom==0D0), &
      ' finite=',merge(1,0,r%finite),' witness_ok=',merge(1,0,r%witness)
    flush(6)
  end subroutine write_row

  subroutine dump_groups(it,jt,igbeg,ngrp,einn)
    integer,intent(in) :: it,jt,igbeg,ngrp
    double precision,intent(in) :: einn
    integer :: ig,k,total,selected,picks(MAX_GROUPS),best,maxig,ncapture,nratio,nfinite,nzero
    double precision :: maximum,elapsed
    logical :: full,used(MAX_GROUPS),witnesses,reduce_ok
    character(len=4) :: mode
    if(halted.or.group_seq>=MAX_GROUP_EVENTS) return
    if(ngrp/=MAX_GROUPS.or.igbeg<1.or.igbeg>ngrp) then
      call emit_error(it,jt,'BAD_DIMENSIONS');return
    endif
    if(it/=active_it.or.jt/=active_jt.or.bad_capture) then
      call emit_error(it,jt,'BAD_CAPTURE');return
    endif
    total=ngrp-igbeg+1;ncapture=0;nratio=0;nfinite=0;nzero=0
    maximum=0D0;maxig=igbeg;witnesses=.true.
    do ig=igbeg,ngrp
      if(records(ig)%captured) ncapture=ncapture+1
      if(records(ig)%ratio_set) nratio=nratio+1
      if(records(ig)%finite) nfinite=nfinite+1
      if(records(ig)%denom==0D0) nzero=nzero+1
      witnesses=witnesses.and.records(ig)%witness.and.records(ig)%finite
      if(records(ig)%ratio>maximum) maxig=ig
      maximum=max(maximum,records(ig)%ratio)
    enddo
    if(ncapture/=total.or.nratio/=total) then
      call emit_error(it,jt,'BAD_CAPTURE');return
    endif
    reduce_ok=ieee_is_finite(einn).and.ieee_is_finite(maximum).and.maximum==einn
    full=it==1.and.any(jt==[1,25,38])
    mode='TOP';selected=min(TOP_COUNT,total)
    if(full) then
      mode='FULL';selected=total
      do k=1,selected
        picks(k)=igbeg+k-1
      enddo
    else
      used=.false.
      do k=1,selected
        best=0
        do ig=igbeg,ngrp
          if(used(ig)) cycle
          if(best==0) then
            best=ig
          else if(records(ig)%ratio>records(best)%ratio) then
            best=ig
          endif
        enddo
        picks(k)=best;used(best)=.true.
      enddo
    endif
    if(.not.reserve(it,jt)) return
    write(6,'(A,I0,A,I0,A,I0,A,A,6(A,I0))') 'SPOT_GROUPED_V1 seq=',group_seq, &
      ' event=BEGIN it=',it,' jt=',jt,' mode=',trim(mode),' igbeg=',igbeg, &
      ' igend=',ngrp,' total=',total,' selected=',selected,' nreg=',saved_nreg,' nunk=',saved_nunk
    flush(6)
    do k=1,selected
      if(.not.reserve(it,jt)) return
      call write_row(it,jt,k,picks(k))
    enddo
    if(.not.reserve(it,jt)) return
    elapsed=grouped_elapsed()
    write(6,'(A,I0,A,I0,A,I0,6(A,I0),2(A,ES24.16E3),5(A,I0),'// &
      'A,ES24.16E3,A,I0,A,ES24.16E3)') 'SPOT_GROUPED_V1 seq=',group_seq, &
      ' event=END it=',it,' jt=',jt,' count=',selected,' captured=',ncapture, &
      ' ratio_count=',nratio,' finite_count=',nfinite,' zero_den_count=',nzero, &
      ' max_ig=',maxig,' max_ratio=',maximum,' einn=',einn, &
      ' reduce_ok=',merge(1,0,reduce_ok),' witnesses_ok=',merge(1,0,witnesses), &
      ' accel=',saved_accel,' ncptm=',saved_ncptm,' nctot=',saved_nctot, &
      ' zmu=',saved_zmu,' after_inner_accel=',1,' elapsed=',elapsed
    flush(6)
  end subroutine dump_groups
end module SPOT_GROUPED_STATS_MOD

subroutine SPOT_GROUPED_ACCEL(it,jt,ncptm,nctot,zmu,accelerated)
  use SPOT_GROUPED_STATS_MOD, only: record_acceleration
  implicit none
  integer,intent(in) :: it,jt,ncptm,nctot
  real,intent(in) :: zmu
  logical,intent(in) :: accelerated
  call record_acceleration(it,jt,ncptm,nctot,zmu,accelerated)
end subroutine SPOT_GROUPED_ACCEL

subroutine SPOT_GROUPED_CAPTURE(it,jt,ig,ngrp,nreg,nunk,key,old,new,numer,denom)
  use SPOT_GROUPED_STATS_MOD, only: capture
  implicit none
  integer,intent(in) :: it,jt,ig,ngrp,nreg,nunk,key(nreg)
  double precision,intent(in) :: old(nunk),new(nunk),numer,denom
  call capture(it,jt,ig,ngrp,nreg,nunk,key,old,new,numer,denom)
end subroutine SPOT_GROUPED_CAPTURE

subroutine SPOT_GROUPED_RATIO(it,jt,ig,ratio)
  use SPOT_GROUPED_STATS_MOD, only: record_ratio
  implicit none
  integer,intent(in) :: it,jt,ig
  double precision,intent(in) :: ratio
  call record_ratio(it,jt,ig,ratio)
end subroutine SPOT_GROUPED_RATIO

subroutine SPOT_GROUPED_DUMP(it,jt,igbeg,ngrp,einn)
  use SPOT_GROUPED_STATS_MOD, only: dump_groups
  implicit none
  integer,intent(in) :: it,jt,igbeg,ngrp
  double precision,intent(in) :: einn
  call dump_groups(it,jt,igbeg,ngrp,einn)
end subroutine SPOT_GROUPED_DUMP
