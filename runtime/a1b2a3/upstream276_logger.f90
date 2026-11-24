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

! All arguments of these observers are read-only. Private copies are diagnostics.
! The measured RHS and discrete angular component sum are not acceptance gates.
module SPOT_SOURCE_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer, parameter :: NG=370,NR=384,NU=1800,NF=48,NS=3,NSEL=5,MAX_SOURCE_EVENTS=16384
  integer, parameter :: groups(NSEL)=[95,312,313,314,370]
  integer, save :: source_seq=0,outer=0,inner=0,begin_group=0
  integer, save :: typ=0,pij=0,leak=0,nfis=0,key(NR,NS)=0,argmax(NSEL)=0
  logical, save :: active(NSEL)=.false.,pre_ok(NSEL)=.false.,post_ok(NSEL)=.false.
  logical, save :: door_ok(NSEL)=.false.,modal_ok(NSEL)=.false.,donor_ok(NSEL)=.false.
  double precision, save :: buckling=0.0d0,afl=0.0d0
  double precision, save :: values(NU,NSEL,4)=0.0d0,donors(NG,NR,NSEL)=0.0d0
  double precision, save :: projected(NS,NF,NSEL,4)=0.0d0,actual(NS,NF,NSEL)=0.0d0
  double precision, save :: projected_donors(NG,NF,NSEL)=0.0d0,balance(6,NF,NSEL)=0.0d0
  double precision, save :: dh(NR,NSEL)=0.0d0,outer_flux(NR,NSEL)=0.0d0
  double precision,save :: observed_old(NU,NSEL)=0.0d0,observed_new(NU,NSEL)=0.0d0
  double precision,save :: operator_values(8,NF,NSEL)=0.0d0
  character(len=4096),save :: line=''
  public :: start,pre,post,scatter,door,modal,find_argmax,dump
contains
  integer function slot(ig)
    integer,intent(in) :: ig
    integer :: k
    slot=0
    if(source_seq>=MAX_SOURCE_EVENTS) return
    do k=1,NSEL
      if(groups(k)==ig.and.active(k)) slot=k
    enddo
  end function
  subroutine add_i(name,value)
    character(len=*),intent(in) :: name
    integer,intent(in) :: value
    character(len=32) :: tmp
    write(tmp,'(I0)') value
    line=trim(line)//' '//name//'='//trim(tmp)
  end subroutine
  subroutine add_r(name,value)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: value
    character(len=32) :: tmp
    write(tmp,'(ES24.16E3)') value
    line=trim(line)//' '//name//'='//trim(adjustl(tmp))
  end subroutine
  subroutine add_s(name,value)
    character(len=*),intent(in) :: name,value
    line=trim(line)//' '//name//'='//value
  end subroutine
  logical function begin_line(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    begin_line=.false.
    if(source_seq>=MAX_SOURCE_EVENTS) return
    source_seq=source_seq+1
    line='SPOT_SOURCETERM_V1'
    call add_i('seq',source_seq)
    if(source_seq==MAX_SOURCE_EVENTS) then
      call add_s('event','TRACE_LIMIT')
      call add_i('it',outer);call add_i('jt',inner)
      write(6,'(A)') trim(line);flush(6)
      return
    endif
    call add_s('event',event)
    call add_i('it',outer);call add_i('jt',inner);call add_i('ig',ig)
    begin_line=.true.
  end function
  subroutine emit()
    write(6,'(A)') trim(line)
    flush(6)
  end subroutine
  subroutine start(it,jt,ngrp,nreg,nunk,nlin,nfunl,keys,igbeg,itypec,itpij,ileak,nifis,b2,aflnor,fixed)
    integer,intent(in) :: it,jt,ngrp,nreg,nunk,nlin,nfunl,keys(nreg,nlin,nfunl)
    integer,intent(in) :: igbeg,itypec,itpij,ileak,nifis
    real,intent(in) :: b2
    double precision,intent(in) :: aflnor,fixed(nunk,ngrp)
    integer :: k,l
    if(source_seq>=MAX_SOURCE_EVENTS) return
    outer=it;inner=jt;begin_group=igbeg;active=.false.
    pre_ok=.false.;post_ok=.false.;door_ok=.false.;modal_ok=.false.;donor_ok=.false.;argmax=0
    if(ngrp/=NG.or.nreg/=NR.or.nunk/=NU.or.nlin/=1.or.nfunl<NS) then
      if(begin_line('ERROR',0)) then
        call add_i('code',1);call emit()
      endif
      return
    endif
    do l=1,NS
      key(:,l)=keys(:,1,l)
    enddo
    if(any(key<1).or.any(key>NU)) return
    typ=itypec;pij=itpij;leak=ileak;nfis=nifis;buckling=dble(b2);afl=aflnor
    do k=1,NSEL
      active(k)=groups(k)>=igbeg.and.(groups(k)==313.or.(it==1.and.any(jt==[1,25,38])))
      if(.not.active(k)) cycle
      values(:,k,1)=fixed(:,groups(k))
      donors(:,:,k)=0.0d0
    enddo
  end subroutine
  subroutine pre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k
    k=slot(ig);if(k==0.or.nunk/=NU) return
    values(:,k,2)=source;pre_ok(k)=.true.
  end subroutine
  subroutine post(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: k
    if(nunk/=NU.or.ngrp/=NG) return
    do k=1,NSEL
      if(.not.active(k)) cycle
      values(:,k,3)=source(:,groups(k));post_ok(k)=.true.
    enddo
  end subroutine
  subroutine scatter(ig,ial,nreg,nunk,ngrp,nmat,nlin,nfunl,keys,mat,njj,ijj,ipos,xs,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,nlin,nfunl
    integer,intent(in) :: keys(nreg,nlin,nfunl),mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xs(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,ir,ibm,ind,jg,jnd,ix
    k=slot(ig);if(k==0.or.ial/=0) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1) return
    do ir=1,nreg
      ibm=mat(ir);ind=keys(ir,1,1)
      if(ibm<=0) cycle
      if(ibm>nmat.or.ind<1.or.ind>nunk) return
      jg=ijj(ibm)
      do jnd=1,njj(ibm)
        ix=ipos(ibm)+jnd-1
        if(jg<1.or.jg>ngrp.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) donors(jg,ir,k)=dble(xs(ix))*flux(ind,jg)
        jg=jg-1
      enddo
    enddo
    donor_ok(k)=.true.
  end subroutine
  subroutine door(nunk,ngrp,ngeff,ngind,nreg,nmat,nmerg,mat,imerg,difhet,old,sun,s2)
    integer,intent(in) :: nunk,ngrp,ngeff,ngind(ngeff),nreg,nmat,nmerg,mat(nreg),imerg(nmat)
    real,intent(in) :: difhet(nmerg,ngrp)
    double precision,intent(in) :: old(nunk,ngrp),sun(nunk,ngrp),s2(nunk,ngeff)
    integer :: jj,k,ig,ir,ibm,inm
    if(nunk/=NU.or.ngrp/=NG.or.nreg/=NR) return
    do jj=1,ngeff
      ig=ngind(jj);k=slot(ig);if(k==0) cycle
      values(:,k,4)=s2(:,jj)
      door_ok(k)=all(sun(:,ig)==values(:,k,3))
      dh(:,k)=0.0d0
      do ir=1,nreg
        outer_flux(ir,k)=old(key(ir,1),ig)
        ibm=mat(ir);if(ibm<=0.or.ibm>nmat) cycle
        inm=imerg(ibm);if(inm<=0.or.inm>nmerg) cycle
        dh(ir,k)=dble(difhet(inm,ig))
      enddo
    enddo
  end subroutine
  subroutine modal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,z,l,n,jg,ir,ix,c
    double precision :: factor,mm(NS),v(6),term
    k=slot(ig);if(k==0) return
    if(nreg2d/=8.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=NS.or.npq/=32) return
    projected(:,:,k,:)=0.0d0;projected_donors(:,:,k)=0.0d0
    actual(:,:,k)=source_m(:,:,1)
    do i=1,nreg2d
      factor=weight(i)*dble(basis(i,1))
      do z=1,nfloor
        ir=(i-1)*nfloor+z
        do l=1,nsct
          ix=key(ir,l)
          if(qext(1,l,z,i)/=values(ix,k,4)) return
          do c=1,4
            projected(l,z,k,c)=projected(l,z,k,c)+factor*values(ix,k,c)
          enddo
        enddo
        do jg=1,NG
          projected_donors(jg,z,k)=projected_donors(jg,z,k)+factor*donors(jg,ir,k)
        enddo
      enddo
    enddo
    do z=1,nfloor
      mm=0.0d0
      do l=1,nsct
        do n=1,npq
          mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
        enddo
      enddo
      v=0.0d0
      do n=1,npq
        v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
        v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
        term=0.0d0
        do l=1,nsct
          term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
        enddo
        v(3)=v(3)+dble(w(n))*term
        v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
        term=0.0d0
        do l=1,nsct
          term=term+mn(n,l)*source_m(l,z,1)
        enddo
        v(5)=v(5)+dble(w(n))*term
      enddo
      v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
      balance(:,z,k)=v
      operator_values(:,z,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z), &
        scat_m(1,1,2,z),scat_m(1,1,3,z),radial_m(1,1,z),mm(1),dble(vol1d(z))]
    enddo
    modal_ok(k)=.true.
  end subroutine
  subroutine find_argmax(ig,nreg,nunk,keys,old,new)
    integer,intent(in) :: ig,nreg,nunk,keys(nreg)
    double precision,intent(in) :: old(nunk),new(nunk)
    integer :: k,ir,ind,best
    double precision :: maximum,diff
    k=slot(ig);if(k==0.or.nreg/=NR.or.nunk/=NU) return
    observed_old(:,k)=old;observed_new(:,k)=new
    maximum=-1.0d0;best=0
    do ir=1,nreg
      ind=keys(ir);if(ind<1.or.ind>nunk) return
      diff=abs(old(ind)-new(ind))
      if(diff>maximum) then
        maximum=diff;best=ir
      endif
    enddo
    argmax(k)=best
  end subroutine
  subroutine donor_line(k,ig,loc,ir,z,space,x)
    integer,intent(in) :: k,ig,ir,z
    character(len=*),intent(in) :: loc,space
    double precision,intent(in) :: x(NG)
    double precision :: lower,higher,total
    integer :: top(3),j,r,best
    logical :: used(NG)
    lower=0.0d0;higher=0.0d0;total=0.0d0
    do j=NG,1,-1
      total=total+x(j)
      if(j<ig) lower=lower+x(j)
      if(j>ig) higher=higher+x(j)
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.j==ig) cycle
        if(best==0) then
          best=j
        else if(abs(x(j))>abs(x(best))) then
          best=j
        endif
      enddo
      top(r)=best;used(best)=.true.
    enddo
    if(.not.begin_line('DONOR',ig)) return
    call add_s('loc',loc);call add_s('space',space);call add_i('ir',ir);call add_i('floor',z)
    call add_r('lower',lower);call add_r('higher',higher);call add_r('total',total)
    call add_i('top1_ig',top(1));call add_r('top1',x(top(1)))
    call add_i('top2_ig',top(2));call add_r('top2',x(top(2)))
    call add_i('top3_ig',top(3));call add_r('top3',x(top(3)));call emit()
  end subroutine
  subroutine dump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,ig,nloc,which,ir,z,l,ix
    double precision :: v(4),err,sexpect
    character(len=6) :: loc
    logical :: finite,okay
    if(it/=outer.or.jt/=inner) return
    do k=1,NSEL
      if(.not.active(k)) cycle
      ig=groups(k);nloc=1
      if(argmax(k)/=58) nloc=2
      okay=pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.donor_ok(k).and.argmax(k)>0
      if(.not.okay) then
        if(begin_line('ERROR',ig)) then
          call add_i('code',2);call emit()
        endif
        cycle
      endif
      finite=all(ieee_is_finite(values(:,k,:))).and.all(ieee_is_finite(projected(:,:,k,:))).and. &
        all(ieee_is_finite(actual(:,:,k))).and.all(ieee_is_finite(balance(:,:,k))).and. &
        all(ieee_is_finite(donors(:,:,k))).and.all(ieee_is_finite(projected_donors(:,:,k)))
      if(.not.begin_line('BEGIN',ig)) return
      call add_i('nreg',NR);call add_i('nunk',NU);call add_i('nfloor',NF);call add_i('nreg2d',8)
      call add_i('nlf',32);call add_i('nsct',NS);call add_i('nmode',1);call add_i('nifis',nfis)
      call add_i('itypec',typ);call add_i('itpij',pij);call add_i('ileak',leak)
      call add_r('b2',buckling);call add_r('aflnor',afl);call add_i('locations',nloc)
      call add_i('diff_ir',argmax(k));call add_i('diff_index',key(argmax(k),1));call emit()
      do which=1,nloc
        ir=58;loc='FIXED'
        if(which==2) then
          ir=argmax(k);loc='ARGMAX'
        endif
        z=mod(ir-1,NF)+1
        do l=1,NS
          ix=key(ir,l)
          v=[values(ix,k,1),values(ix,k,2)-values(ix,k,1),values(ix,k,3)-values(ix,k,2), &
             values(ix,k,4)-values(ix,k,3)]
          err=(((v(1)+v(2))+v(3))+v(4))-values(ix,k,4)
          sexpect=0.0d0
          if(l==1.and.leak==3.and.buckling/=0.0d0) sexpect=-dh(ir,k)*buckling*outer_flux(ir,k)
          if(.not.begin_line('RAW',ig)) return
          call add_s('loc',trim(loc));call add_i('ir',ir);call add_i('index',ix);call add_i('moment',l)
          call add_r('fixed',v(1));call add_r('self_adjust',v(2));call add_r('intergroup',v(3))
          call add_r('sigs',v(4));call add_r('door',values(ix,k,4));call add_r('recompose_error',err)
          call add_r('diffhet',dh(ir,k));call add_r('outer_flux',outer_flux(ir,k))
          call add_r('sigs_expected',sexpect)
          call add_r('old',observed_old(ix,k));call add_r('new',observed_new(ix,k));call emit()
        enddo
        do l=1,NS
          v=[projected(l,z,k,1),projected(l,z,k,2)-projected(l,z,k,1), &
             projected(l,z,k,3)-projected(l,z,k,2),projected(l,z,k,4)-projected(l,z,k,3)]
          err=(((v(1)+v(2))+v(3))+v(4))-actual(l,z,k)
          if(.not.begin_line('PROJECT',ig)) return
          call add_s('loc',trim(loc));call add_i('floor',z);call add_i('moment',l)
          call add_r('fixed',v(1));call add_r('self_adjust',v(2));call add_r('intergroup',v(3))
          call add_r('sigs',v(4));call add_r('actual',actual(l,z,k));call add_r('recompose_error',err)
          call add_r('projection_error',projected(l,z,k,4)-actual(l,z,k));call emit()
        enddo
        call donor_line(k,ig,trim(loc),ir,z,'RAW',donors(:,ir,k))
        call donor_line(k,ig,trim(loc),ir,z,'MODAL',projected_donors(:,z,k))
        if(.not.begin_line('BALANCE',ig)) return
        call add_s('loc',trim(loc));call add_i('floor',z)
        call add_r('streaming',balance(1,z,k));call add_r('collision',balance(2,z,k))
        call add_r('self_scatter',balance(3,z,k));call add_r('radial',balance(4,z,k))
        call add_r('rhs',balance(5,z,k));call add_r('closure',balance(6,z,k))
        call add_r('mass',operator_values(1,z,k));call add_r('total',operator_values(2,z,k))
        call add_r('scat1',operator_values(3,z,k));call add_r('scat2',operator_values(4,z,k))
        call add_r('scat3',operator_values(5,z,k));call add_r('radial_coefficient',operator_values(6,z,k))
        call add_r('modal_phi0',operator_values(7,z,k));call add_r('h',operator_values(8,z,k));call emit()
      enddo
      if(.not.begin_line('END',ig)) return
      call add_i('locations',nloc);call add_i('finite',merge(1,0,finite))
      call add_i('source_capture_ok',merge(1,0,okay));call add_r('elapsed',grouped_elapsed());call emit()
    enddo
  end subroutine
end module SPOT_SOURCE_MOD

subroutine SPOT_SOURCE_START(it,jt,ngrp,nreg,nunk,nlin,nfunl,key,igbeg,itypec,itpij,ileak,nifis,b2,aflnor,fixed)
  use SPOT_SOURCE_MOD, only: start
  implicit none
  integer,intent(in) :: it,jt,ngrp,nreg,nunk,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,itypec,itpij,ileak,nifis
  real,intent(in) :: b2
  double precision,intent(in) :: aflnor,fixed(nunk,ngrp)
  call start(it,jt,ngrp,nreg,nunk,nlin,nfunl,key,igbeg,itypec,itpij,ileak,nifis,b2,aflnor,fixed)
end subroutine
subroutine SPOT_SOURCE_PRE(ig,nunk,source)
  use SPOT_SOURCE_MOD, only: pre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call pre(ig,nunk,source)
end subroutine
subroutine SPOT_SOURCE_POST(nunk,ngrp,source)
  use SPOT_SOURCE_MOD, only: post
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call post(nunk,ngrp,source)
end subroutine
subroutine SPOT_SOURCE_DONORS(ig,ial,nreg,nunk,ngrp,nmat,nlin,nfunl,key,mat,njj,ijj,ipos,xs,flux)
  use SPOT_SOURCE_MOD, only: scatter
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,nlin,nfunl,key(nreg,nlin,nfunl)
  integer,intent(in) :: mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call scatter(ig,ial,nreg,nunk,ngrp,nmat,nlin,nfunl,key,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_SOURCE_DOOR(nunk,ngrp,ngeff,ngind,nreg,nmat,nmerg,mat,imerg,difhet,old,sun,s2)
  use SPOT_SOURCE_MOD, only: door
  implicit none
  integer,intent(in) :: nunk,ngrp,ngeff,ngind(ngeff),nreg,nmat,nmerg,mat(nreg),imerg(nmat)
  real,intent(in) :: difhet(nmerg,ngrp)
  double precision,intent(in) :: old(nunk,ngrp),sun(nunk,ngrp),s2(nunk,ngeff)
  call door(nunk,ngrp,ngeff,ngind,nreg,nmat,nmerg,mat,imerg,difhet,old,sun,s2)
end subroutine
subroutine SPOT_SOURCE_ARGMAX(ig,nreg,nunk,key,old,new)
  use SPOT_SOURCE_MOD, only: find_argmax
  implicit none
  integer,intent(in) :: ig,nreg,nunk,key(nreg)
  double precision,intent(in) :: old(nunk),new(nunk)
  call find_argmax(ig,nreg,nunk,key,old,new)
end subroutine
subroutine SPOT_SOURCE_DUMP(it,jt)
  use SPOT_SOURCE_MOD, only: dump
  implicit none
  integer,intent(in) :: it,jt
  call dump(it,jt)
end subroutine
subroutine SPOT_SOURCE_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_SOURCE_MOD, only: modal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call modal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine

! Fourth stream: fixed-coordinate, read-only source transfer witnesses.
! 'next' means same-coefficient potential from actual post-sweep flux.
module SPOT_DFLOW_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=4,CAP=16384
  integer,parameter :: group(NN)=[310,311,312,313],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(seq>=CAP) return
    seq=seq+1;line='SPOT_DONORFLOW_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0);call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay
    character(len=16) :: prefix
    if(seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    na=count(active)
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous));call emit()
    do k=1,NN
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NN
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NN);call ai('active_count',na);call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
  end subroutine
end module SPOT_DFLOW_MOD

subroutine SPOT_DFLOW_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_DFLOW_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_DFLOW_PRE(ig,nunk,source)
  use SPOT_DFLOW_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_DFLOW_POST(nunk,ngrp,source)
  use SPOT_DFLOW_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_DFLOW_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_DFLOW_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_DFLOW_DOOR(nunk,ngeff,ngind,source)
  use SPOT_DFLOW_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_DFLOW_AFTER(nunk,ngrp,flux)
  use SPOT_DFLOW_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_DFLOW_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_DFLOW_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_DFLOW_DUMP(it,jt)
  use SPOT_DFLOW_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine

! Fifth stream: fixed-coordinate, read-only source transfer witnesses.
! 'next' means same-coefficient potential from actual post-sweep flux.
module SPOT_UPSTR_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=6,NC=3,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[307,308,309,310,311,312],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NN
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NN-NC);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UPSTR_MOD

subroutine SPOT_UPSTR_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UPSTR_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UPSTR_PRE(ig,nunk,source)
  use SPOT_UPSTR_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UPSTR_POST(nunk,ngrp,source)
  use SPOT_UPSTR_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UPSTR_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UPSTR_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UPSTR_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UPSTR_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UPSTR_AFTER(nunk,ngrp,flux)
  use SPOT_UPSTR_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UPSTR_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UPSTR_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UPSTR_DUMP(it,jt)
  use SPOT_UPSTR_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine


! Sixth stream: fixed-coordinate, read-only source transfer witnesses.
! 'next' means same-coefficient potential from actual post-sweep flux.
module SPOT_UP306_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[304,305,306,307,308,309,310,311],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM306_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM306_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP306_MOD

subroutine SPOT_UP306_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP306_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP306_PRE(ig,nunk,source)
  use SPOT_UP306_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP306_POST(nunk,ngrp,source)
  use SPOT_UP306_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP306_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP306_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP306_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP306_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP306_AFTER(nunk,ngrp,flux)
  use SPOT_UP306_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP306_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP306_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP306_DUMP(it,jt)
  use SPOT_UP306_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine


! Seventh stream: fixed-coordinate, read-only source transfer witnesses.
! 'next' means same-coefficient potential from actual post-sweep flux.
module SPOT_UP303_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=7,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[301,302,303,304,305,306,307],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM303_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM303_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP303_MOD

subroutine SPOT_UP303_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP303_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP303_PRE(ig,nunk,source)
  use SPOT_UP303_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP303_POST(nunk,ngrp,source)
  use SPOT_UP303_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP303_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP303_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP303_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP303_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP303_AFTER(nunk,ngrp,flux)
  use SPOT_UP303_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP303_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP303_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP303_DUMP(it,jt)
  use SPOT_UP303_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine

! Eighth stream: source and feedback witnesses, separate from the preceding seven.
module SPOT_UP300_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[298,299,300,301,302,303,304,305],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM300_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM300_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP300_MOD

subroutine SPOT_UP300_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP300_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP300_PRE(ig,nunk,source)
  use SPOT_UP300_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP300_POST(nunk,ngrp,source)
  use SPOT_UP300_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP300_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP300_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP300_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP300_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP300_AFTER(nunk,ngrp,flux)
  use SPOT_UP300_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP300_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP300_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP300_DUMP(it,jt)
  use SPOT_UP300_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP297_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[295,296,297,298,299,300,301,302],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM297_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM297_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP297_MOD

subroutine SPOT_UP297_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP297_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP297_PRE(ig,nunk,source)
  use SPOT_UP297_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP297_POST(nunk,ngrp,source)
  use SPOT_UP297_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP297_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP297_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP297_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP297_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP297_AFTER(nunk,ngrp,flux)
  use SPOT_UP297_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP297_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP297_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP297_DUMP(it,jt)
  use SPOT_UP297_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP294_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[292,293,294,295,296,297,298,299],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM294_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM294_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP294_MOD

subroutine SPOT_UP294_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP294_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP294_PRE(ig,nunk,source)
  use SPOT_UP294_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP294_POST(nunk,ngrp,source)
  use SPOT_UP294_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP294_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP294_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP294_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP294_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP294_AFTER(nunk,ngrp,flux)
  use SPOT_UP294_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP294_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP294_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP294_DUMP(it,jt)
  use SPOT_UP294_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP291_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[289,290,291,292,293,294,295,296],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM291_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM291_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP291_MOD

subroutine SPOT_UP291_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP291_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP291_PRE(ig,nunk,source)
  use SPOT_UP291_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP291_POST(nunk,ngrp,source)
  use SPOT_UP291_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP291_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP291_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP291_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP291_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP291_AFTER(nunk,ngrp,flux)
  use SPOT_UP291_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP291_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP291_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP291_DUMP(it,jt)
  use SPOT_UP291_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP288_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[286,287,288,289,290,291,292,293],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM288_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM288_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP288_MOD

subroutine SPOT_UP288_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP288_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP288_PRE(ig,nunk,source)
  use SPOT_UP288_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP288_POST(nunk,ngrp,source)
  use SPOT_UP288_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP288_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP288_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP288_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP288_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP288_AFTER(nunk,ngrp,flux)
  use SPOT_UP288_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP288_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP288_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP288_DUMP(it,jt)
  use SPOT_UP288_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP285_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[283,284,285,286,287,288,289,290],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM285_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM285_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP285_MOD

subroutine SPOT_UP285_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP285_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP285_PRE(ig,nunk,source)
  use SPOT_UP285_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP285_POST(nunk,ngrp,source)
  use SPOT_UP285_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP285_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP285_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP285_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP285_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP285_AFTER(nunk,ngrp,flux)
  use SPOT_UP285_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP285_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP285_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP285_DUMP(it,jt)
  use SPOT_UP285_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP282_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[280,281,282,283,284,285,286,287],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM282_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM282_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP282_MOD

subroutine SPOT_UP282_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP282_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP282_PRE(ig,nunk,source)
  use SPOT_UP282_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP282_POST(nunk,ngrp,source)
  use SPOT_UP282_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP282_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP282_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP282_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP282_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP282_AFTER(nunk,ngrp,flux)
  use SPOT_UP282_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP282_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP282_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP282_DUMP(it,jt)
  use SPOT_UP282_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP279_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[277,278,279,280,281,282,283,284],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM279_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM279_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP279_MOD

subroutine SPOT_UP279_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP279_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP279_PRE(ig,nunk,source)
  use SPOT_UP279_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP279_POST(nunk,ngrp,source)
  use SPOT_UP279_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP279_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP279_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP279_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP279_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP279_AFTER(nunk,ngrp,flux)
  use SPOT_UP279_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP279_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP279_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP279_DUMP(it,jt)
  use SPOT_UP279_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
module SPOT_UP276_MOD
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_GROUPED_LOG_MOD, only: grouped_elapsed
  implicit none
  private
  integer,parameter :: NG=370,NR=384,NU=1800,NF=48,NI=8,NN=8,NC=3,NREC=3,NTARGET=6,CAP=4096,MAX_BYTES=4194304
  integer,parameter :: group(NN)=[274,275,276,277,278,279,280,281],floor10=10
  integer,save :: seq=0,it0=0,jt0=0,igbeg0=0,last_it=0,last_jt=0,keys(NI)=0,insb0=0,lscal0=0
  logical,save :: active(NN)=.false.,has_basis(NN)=.false.,has_xs(NN)=.false.
  logical,save :: pre_ok(NN)=.false.,post_ok(NN)=.false.,door_ok(NN)=.false.,modal_ok(NN)=.false.
  logical,save :: scat_ok(NN)=.false.,started=.false.,after_ok=.false.,previous_ok=.false.,has_previous=.false.
  logical,save :: input_match=.true.,coefficient_same=.true.,previous_match=.true.
  double precision,save :: old(NI,NG)=0d0,new(NI,NG)=0d0,previous(NI,NG)=0d0
  double precision,save :: xs(NG,NI,NN)=0d0,q(NI,NN,4)=0d0,b(NI,NN)=0d0,wgt(NI,NN)=0d0
  double precision,save :: coeff(8,NN)=0d0,terms(6,NN)=0d0,qactual(NN)=0d0,newmodal(NN)=0d0
  double precision,save :: oldmodal(NN)=0d0,fitold(NN)=0d0,fitnew(NN)=0d0
  integer,save :: byte_count=0,printed_it=0,printed_jt=0
  logical,save :: limited=.false.
  character(len=4096),save :: line=''
  public :: dstart,dpre,dpost,dscat,ddoor,dmodal,dafter,ddump
contains
  integer function find(ig)
    integer,intent(in) :: ig
    integer :: k
    find=0
    if(limited.or.seq>=CAP) return
    do k=1,NN
      if(group(k)==ig) find=k
    enddo
  end function
  subroutine ai(name,val)
    character(len=*),intent(in) :: name
    integer,intent(in) :: val
    character(len=32) :: s
    write(s,'(I0)') val
    line=trim(line)//' '//name//'='//trim(s)
  end subroutine
  subroutine ar(name,val)
    character(len=*),intent(in) :: name
    double precision,intent(in) :: val
    character(len=32) :: s
    write(s,'(ES24.16E3)') val
    line=trim(line)//' '//name//'='//trim(adjustl(s))
  end subroutine
  subroutine ac(name,val)
    character(len=*),intent(in) :: name,val
    line=trim(line)//' '//name//'='//val
  end subroutine
  subroutine emit()
    ! Reserve 256 ASCII bytes for the terminal record, including its newline.
    if(byte_count+len_trim(line)+1+256>MAX_BYTES) then
      line='SPOT_UPSTREAM276_V1'
      call ai('seq',seq);call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','BYTE_CAP');limited=.true.
    endif
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line);flush(6)
  end subroutine
  logical function fresh(event,ig)
    character(len=*),intent(in) :: event
    integer,intent(in) :: ig
    fresh=.false.
    if(limited.or.seq>=CAP) return
    seq=seq+1;line='SPOT_UPSTREAM276_V1'
    call ai('seq',seq)
    if(seq==CAP) then
      call ac('event','TRACE_LIMIT');call ai('it',it0);call ai('jt',jt0)
      call ac('reason','EVENT_CAP');limited=.true.;call emit();return
    endif
    call ac('event',event);call ai('it',it0);call ai('jt',jt0)
    if(ig>0) call ai('ig',ig)
    fresh=.true.
  end function
  subroutine dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
    integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
    logical,intent(in) :: lscal
    double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
    integer :: i,k,ir
    if(limited.or.seq>=CAP) return
    it0=it;jt0=jt;igbeg0=igbeg;insb0=insb;lscal0=merge(1,0,lscal)
    started=.false.;after_ok=.false.;pre_ok=.false.;post_ok=.false.;door_ok=.false.
    modal_ok=.false.;scat_ok=.false.;input_match=.true.;coefficient_same=.true.
    has_previous=previous_ok.and.it==last_it.and.jt==last_jt+1
    previous_match=.true.
    active=group>=igbeg
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG.or.nlin/=1.or.nfunl<1) return
    do i=1,NI
      ir=(i-1)*NF+floor10;keys(i)=key(ir,1,1)
      if(keys(i)<1.or.keys(i)>NU) return
      old(i,:)=flux(keys(i),:)
      do k=1,NN
        q(i,k,1)=fixed(keys(i),group(k))
      enddo
    enddo
    if(has_previous) previous_match=all(old==previous)
    started=.true.
  end subroutine
  subroutine dpre(ig,nunk,source)
    integer,intent(in) :: ig,nunk
    double precision,intent(in) :: source(nunk)
    integer :: k,i
    k=find(ig);if(k==0.or..not.started.or.nunk/=NU) return
    do i=1,NI
      q(i,k,2)=source(keys(i))
    enddo
    pre_ok(k)=.true.
  end subroutine
  subroutine dpost(nunk,ngrp,source)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: source(nunk,ngrp)
    integer :: i,k
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do k=1,NN
      if(.not.active(k)) cycle
      do i=1,NI
        q(i,k,3)=source(keys(i),group(k))
      enddo
      post_ok(k)=.true.
    enddo
  end subroutine
  subroutine dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xscat,flux)
    integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
    real,intent(in) :: xscat(0:nmat*ngrp)
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: k,i,ir,ibm,jg,j,ix
    double precision :: current(NG,NI)
    k=find(ig);if(k==0.or.ial/=0.or..not.started) return
    if(nreg/=NR.or.nunk/=NU.or.ngrp/=NG) return
    current=0d0
    do i=1,NI
      ir=(i-1)*NF+floor10;ibm=mat(ir)
      if(.not.all(flux(keys(i),:)==old(i,:))) input_match=.false.
      if(ibm<=0) cycle
      if(ibm>nmat) return
      jg=ijj(ibm)
      do j=1,njj(ibm)
        ix=ipos(ibm)+j-1
        if(jg<1.or.jg>NG.or.ix<0.or.ix>nmat*ngrp) return
        if(jg/=ig) current(jg,i)=dble(xscat(ix))
        jg=jg-1
      enddo
    enddo
    if(has_xs(k)) coefficient_same=coefficient_same.and.all(current==xs(:,:,k))
    xs(:,:,k)=current;has_xs(k)=.true.;scat_ok(k)=.true.
  end subroutine
  subroutine ddoor(nunk,ngeff,ngind,source)
    integer,intent(in) :: nunk,ngeff,ngind(ngeff)
    double precision,intent(in) :: source(nunk,ngeff)
    integer :: j,k,i
    if(.not.started.or.nunk/=NU) return
    do j=1,ngeff
      k=find(ngind(j));if(k==0) cycle
      do i=1,NI
        q(i,k,4)=source(keys(i),j)
      enddo
      door_ok(k)=.true.
    enddo
  end subroutine
  subroutine dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
      mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
    integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
    real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
    double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
    double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
    double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
    double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
    integer :: k,i,n,l,z
    double precision :: mm(3),v(6),term
    k=find(ig);if(k==0.or..not.started) return
    if(nreg2d/=NI.or.nfloor/=NF.or.ielem/=1.or.nmode/=1.or.nsct/=3.or.npq/=32) return
    z=floor10
    do i=1,NI
      if(qext(1,1,z,i)/=q(i,k,4)) return
    enddo
    if(has_basis(k)) coefficient_same=coefficient_same.and.all(b(:,k)==dble(basis(:,1))).and.all(wgt(:,k)==weight)
    b(:,k)=dble(basis(:,1));wgt(:,k)=weight;has_basis(k)=.true.
    mm=0d0
    do l=1,3
      do n=1,npq
        mm(l)=mm(l)+dn(l,n)*cell(n,1,z)
      enddo
    enddo
    v=0d0
    do n=1,npq
      v(1)=v(1)+dble(w(n))*dble(du(n))*mass_m(1,1)*(face(n,1,z+1)-face(n,1,z))/dble(vol1d(z))
      v(2)=v(2)+dble(w(n))*total_m(1,1,z)*cell(n,1,z)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*scat_m(1,1,l,z)*mm(l)
      enddo
      v(3)=v(3)+dble(w(n))*term
      v(4)=v(4)+dble(w(n))*mn(n,1)*radial_m(1,1,z)*mm(1)
      term=0d0
      do l=1,3
        term=term+mn(n,l)*source_m(l,z,1)
      enddo
      v(5)=v(5)+dble(w(n))*term
    enddo
    v(6)=(((v(1)+v(2))-v(3))+v(4))-v(5)
    terms(:,k)=v;newmodal(k)=mm(1);qactual(k)=source_m(1,z,1)
    coeff(:,k)=[mass_m(1,1),total_m(1,1,z),scat_m(1,1,1,z),scat_m(1,1,2,z), &
      scat_m(1,1,3,z),radial_m(1,1,z),dble(vol1d(z)),0d0]
    modal_ok(k)=.true.
  end subroutine
  subroutine dafter(nunk,ngrp,flux)
    integer,intent(in) :: nunk,ngrp
    double precision,intent(in) :: flux(nunk,ngrp)
    integer :: i
    if(.not.started.or.nunk/=NU.or.ngrp/=NG) return
    do i=1,NI
      new(i,:)=flux(keys(i),:)
    enddo
    after_ok=.true.
  end subroutine
  subroutine contributions(k,rawold,rawnext,mold,mnext)
    integer,intent(in) :: k
    double precision,intent(out) :: rawold(NG),rawnext(NG),mold(NG),mnext(NG)
    integer :: i,j
    double precision :: f
    rawold=xs(:,2,k)*old(2,:);rawnext=xs(:,2,k)*new(2,:);mold=0d0;mnext=0d0
    do i=1,NI
      f=wgt(i,k)*b(i,k)
      do j=1,NG
        mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))
        mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))
      enddo
    enddo
  end subroutine
  subroutine external_line(k,space,a,z)
    integer,intent(in) :: k
    character(len=*),intent(in) :: space
    double precision,intent(in) :: a(NG),z(NG)
    double precision :: ao,zo,al,zl,ah,zh
    integer :: j,r,best,picks(3)
    logical :: used(NG)
    character(len=16) :: prefix
    ao=0d0;zo=0d0;al=0d0;zl=0d0;ah=0d0;zh=0d0
    do j=NG,1,-1
      if(any(group(:NC)==j)) cycle
      ao=ao+a(j);zo=zo+z(j)
      if(j<group(k)) then
        al=al+a(j);zl=zl+z(j)
      else if(j>group(k)) then
        ah=ah+a(j);zh=zh+z(j)
      endif
    enddo
    used=.false.
    do r=1,3
      best=0
      do j=1,NG
        if(used(j).or.any(group(:NC)==j)) cycle
        if(best==0) then
          best=j
        else if(abs(z(j)-a(j))>abs(z(best)-a(best))) then
          best=j
        endif
      enddo
      picks(r)=best;used(best)=.true.
    enddo
    if(.not.fresh('EXTERNAL',group(k))) return
    call ac('space',space);call ar('old_total',ao);call ar('next_total',zo);call ar('delta',zo-ao)
    call ar('lower_old',al);call ar('lower_next',zl);call ar('higher_old',ah);call ar('higher_next',zh)
    do r=1,3
      j=picks(r);write(prefix,'(A,I0,A)') 'top',r,'_'
      call ai(trim(prefix)//'g',j);call ar(trim(prefix)//'old',a(j));call ar(trim(prefix)//'next',z(j))
      call ar(trim(prefix)//'delta',z(j)-a(j));call ar(trim(prefix)//'raw_xs',xs(j,2,k))
      call ar(trim(prefix)//'raw_old',old(2,j));call ar(trim(prefix)//'raw_new',new(2,j))
    enddo
    call emit()
  end subroutine
  subroutine ddump(it,jt)
    integer,intent(in) :: it,jt
    integer :: k,j,i,r,na,nr_active,nf_active,skip_first,skip_last
    double precision :: po(NG),pn(NG),mo(NG),mnx(NG),ro,eo,mro,meo,mq(4),f,coupling
    logical :: okay,printed_consecutive
    character(len=16) :: prefix
    if(limited.or.seq>=CAP) return
    okay=started.and.after_ok.and.it==it0.and.jt==jt0.and.all(has_basis).and.all(has_xs)
    okay=okay.and.input_match.and.previous_match.and.coefficient_same
    okay=okay.and.all(ieee_is_finite(old)).and.all(ieee_is_finite(new))
    do k=1,NN
      if(active(k)) okay=okay.and.pre_ok(k).and.post_ok(k).and.door_ok(k).and.modal_ok(k).and.scat_ok(k)
    enddo
    if(.not.okay) then
      if(fresh('ERROR',0)) then
        call ai('code',1);call emit()
      endif
      previous_ok=.false.;return
    endif
    do k=1,NN
      oldmodal(k)=0d0
      do i=1,NI
        oldmodal(k)=oldmodal(k)+wgt(i,k)*b(i,k)*old(i,group(k))
      enddo
      oldmodal(k)=oldmodal(k)/coeff(1,k)
      fitold(k)=maxval(abs(old(:,group(k))-b(:,k)*oldmodal(k)))
      fitnew(k)=maxval(abs(new(:,group(k))-b(:,k)*newmodal(k)))
    enddo
    ! Every actual iteration is checked; only declared samples are printed.
    if(.not.(jt<=64.or.mod(jt,16)==0.or.mod(jt,16)==1)) then
      previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.;return
    endif
    na=count(active(:NC));nr_active=count(active(NC+1:NTARGET));nf_active=count(active(:NTARGET))
    printed_consecutive=printed_it==it.and.printed_jt+1==jt
    skip_first=0;skip_last=0
    if(printed_it==it.and.printed_jt+1<jt) then
      skip_first=printed_jt+1;skip_last=jt-1
    endif
    if(.not.fresh('BEGIN',0)) return
    call ai('igbeg',igbeg0);call ai('nreg',NR);call ai('nunk',NU);call ai('ngrp',NG)
    call ai('nfloor',NF);call ai('nreg2d',NI);call ai('insb',insb0);call ai('lscal',lscal0)
    call ai('source_slot',7);call ai('pre_sweep',1);call ai('post_accel',1)
    call ai('active_count',na);call ai('has_previous',merge(1,0,has_previous))
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('external_groups',NG-NC)
    call ac('sampling','DENSE64_PAIR16');call ai('previous_printed_it',printed_it)
    call ai('previous_printed_jt',printed_jt);call ai('printed_consecutive',merge(1,0,printed_consecutive))
    call ai('skipped_first',skip_first);call ai('skipped_last',skip_last);call emit()
    do k=1,NC
      if(.not.active(k)) then
        if(.not.fresh('FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      ro=0d0;eo=0d0;mro=0d0;meo=0d0
      do j=NG,1,-1
        if(any(group(:NC)==j)) then
          ro=ro+po(j);mro=mro+mo(j)
        else
          eo=eo+po(j);meo=meo+mo(j)
        endif
      enddo
      mq=0d0
      do i=1,NI
        f=wgt(i,k)*b(i,k)
        mq=mq+f*q(i,k,:)
      enddo
      if(.not.fresh('STATE',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      call ar('old',old(2,group(k)));call ar('new',new(2,group(k)))
      call ar('fixed',q(2,k,1));call ar('self_adjust',q(2,k,2)-q(2,k,1))
      call ar('intergroup',q(2,k,3)-q(2,k,2));call ar('sigs',q(2,k,4)-q(2,k,3));call ar('door',q(2,k,4))
      call ar('network_old',ro);call ar('outside_old',eo)
      call ar('modal_old',oldmodal(k));call ar('modal_new',newmodal(k))
      call ar('old_fit_error',fitold(k));call ar('new_fit_error',fitnew(k))
      call ar('m_fixed',mq(1));call ar('m_self_adjust',mq(2)-mq(1));call ar('m_intergroup',mq(3)-mq(2))
      call ar('m_sigs',mq(4)-mq(3));call ar('m_door',qactual(k));call ar('m_network_old',mro);call ar('m_outside_old',meo)
      call ar('streaming',terms(1,k));call ar('collision',terms(2,k));call ar('self_scatter',terms(3,k))
      call ar('radial',terms(4,k));call ar('rhs',terms(5,k));call ar('closure',terms(6,k))
      call ar('mass',coeff(1,k));call ar('total',coeff(2,k));call ar('scat1',coeff(3,k));call ar('scat2',coeff(4,k))
      call ar('scat3',coeff(5,k));call ar('radial_coefficient',coeff(6,k));call ar('h',coeff(7,k));call emit()
      if(.not.fresh('NETWORK',group(k))) return
      r=0
      do j=1,NC
        if(j==k) cycle
        r=r+1;write(prefix,'(A,I0,A)') 'j',r,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      call external_line(k,'RAW',po,pn);call external_line(k,'MODAL',mo,mnx)
      if(limited.or.seq>=CAP) return
    enddo
    do k=NC+1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEED_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEED',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=1,NC
        write(prefix,'(A,I0,A)') 'j',j,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    ! Feedback is already part of the 367-group external source for the
    ! three core recipients; it must not be added a second time.
    do k=1,NTARGET
      if(.not.active(k)) then
        if(.not.fresh('FEEDBACK_FROZEN',group(k))) return
        call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
        call ai('active',0);call ai('source_built',0);call emit();cycle
      endif
      call contributions(k,po,pn,mo,mnx)
      if(.not.fresh('FEEDBACK',group(k))) return
      call ai('ir',58);call ai('index',keys(2));call ai('floor',floor10)
      do j=NTARGET+1,NN
        write(prefix,'(A,I0,A)') 'j',j-NTARGET,'_'
        coupling=0d0
        do i=1,NI
          coupling=coupling+wgt(i,k)*b(i,k)*xs(group(j),i,k)*b(i,j)
        enddo
        call ai(trim(prefix)//'g',group(j));call ar(trim(prefix)//'xs',xs(group(j),2,k))
        call ar(trim(prefix)//'oldflux',old(2,group(j)));call ar(trim(prefix)//'newflux',new(2,group(j)))
        call ar(trim(prefix)//'old',po(group(j)));call ar(trim(prefix)//'next',pn(group(j)))
        call ar(trim(prefix)//'k',coupling);call ar(trim(prefix)//'mold',mo(group(j)));call ar(trim(prefix)//'mnext',mnx(group(j)))
        call ar(trim(prefix)//'old_k_error',mo(group(j))-coupling*oldmodal(j))
        call ar(trim(prefix)//'new_k_error',mnx(group(j))-coupling*newmodal(j))
      enddo
      call emit()
      if(limited.or.seq>=CAP) return
    enddo
    if(.not.fresh('END',0)) return
    call ai('groups',NC);call ai('feed_groups',NREC);call ai('feedback_groups',NTARGET);call ai('active_count',na)
    call ai('recipient_active_count',nr_active);call ai('feedback_active_count',nf_active)
    call ai('coefficient_unchanged',merge(1,0,coefficient_same))
    call ai('capture_ok',merge(1,0,okay));call ai('old_matches_previous_new',merge(1,0,previous_match))
    call ar('elapsed',grouped_elapsed());call emit()
    previous=new;last_it=it0;last_jt=jt0;previous_ok=.true.
    printed_it=it0;printed_jt=jt0
  end subroutine
end module SPOT_UP276_MOD

subroutine SPOT_UP276_START(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
  use SPOT_UP276_MOD,only: dstart
  implicit none
  integer,intent(in) :: it,jt,nreg,nunk,ngrp,nlin,nfunl,key(nreg,nlin,nfunl),igbeg,insb
  logical,intent(in) :: lscal
  double precision,intent(in) :: flux(nunk,ngrp),fixed(nunk,ngrp)
  call dstart(it,jt,nreg,nunk,ngrp,nlin,nfunl,key,igbeg,insb,lscal,flux,fixed)
end subroutine
subroutine SPOT_UP276_PRE(ig,nunk,source)
  use SPOT_UP276_MOD,only: dpre
  implicit none
  integer,intent(in) :: ig,nunk
  double precision,intent(in) :: source(nunk)
  call dpre(ig,nunk,source)
end subroutine
subroutine SPOT_UP276_POST(nunk,ngrp,source)
  use SPOT_UP276_MOD,only: dpost
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: source(nunk,ngrp)
  call dpost(nunk,ngrp,source)
end subroutine
subroutine SPOT_UP276_SCAT(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
  use SPOT_UP276_MOD,only: dscat
  implicit none
  integer,intent(in) :: ig,ial,nreg,nunk,ngrp,nmat,mat(nreg),njj(0:nmat),ijj(0:nmat),ipos(0:nmat)
  real,intent(in) :: xs(0:nmat*ngrp)
  double precision,intent(in) :: flux(nunk,ngrp)
  call dscat(ig,ial,nreg,nunk,ngrp,nmat,mat,njj,ijj,ipos,xs,flux)
end subroutine
subroutine SPOT_UP276_DOOR(nunk,ngeff,ngind,source)
  use SPOT_UP276_MOD,only: ddoor
  implicit none
  integer,intent(in) :: nunk,ngeff,ngind(ngeff)
  double precision,intent(in) :: source(nunk,ngeff)
  call ddoor(nunk,ngeff,ngind,source)
end subroutine
subroutine SPOT_UP276_AFTER(nunk,ngrp,flux)
  use SPOT_UP276_MOD,only: dafter
  implicit none
  integer,intent(in) :: nunk,ngrp
  double precision,intent(in) :: flux(nunk,ngrp)
  call dafter(nunk,ngrp,flux)
end subroutine
subroutine SPOT_UP276_MODAL(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
  use SPOT_UP276_MOD,only: dmodal
  implicit none
  integer,intent(in) :: ig,nreg2d,nfloor,ielem,nmode,npq,nsct
  real,intent(in) :: basis(nreg2d,nmode),vol1d(nfloor),du(npq),w(npq)
  double precision,intent(in) :: weight(nreg2d),qext(ielem,nsct,nfloor,nreg2d),source_m(nsct,nfloor,nmode)
  double precision,intent(in) :: mass_m(nmode,nmode),total_m(nmode,nmode,nfloor)
  double precision,intent(in) :: scat_m(nmode,nmode,nsct,nfloor),radial_m(nmode,nmode,nfloor)
  double precision,intent(in) :: mn(npq,nsct),dn(nsct,npq),face(npq,nmode,nfloor+1),cell(npq,nmode,nfloor)
  call dmodal(ig,nreg2d,nfloor,ielem,nmode,npq,nsct,basis,weight,qext,source_m, &
    mass_m,total_m,scat_m,radial_m,mn,dn,face,cell,vol1d,du,w)
end subroutine
subroutine SPOT_UP276_DUMP(it,jt)
  use SPOT_UP276_MOD,only: ddump
  implicit none
  integer,intent(in) :: it,jt
  call ddump(it,jt)
end subroutine
