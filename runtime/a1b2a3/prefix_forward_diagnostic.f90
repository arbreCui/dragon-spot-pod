! Read-only full-energy equation diagnostics.  No transport solve is performed
! here: real physical old/new moments and actual angular states are copied.
module SPOT_EQUATION_DIAGNOSTIC_MOD
  use GANLIB
  use iso_fortran_env, only: int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_EQUATION_KERNEL_MOD, only: SPOT_EQ_APPLY
  use SPOT_PREFIX_FORWARD_KERNEL_MOD
  implicit none
  private
  integer, parameter :: NG=370, NR=384, NM=24, NL=3, NZ=48, NI=8, NQ=32
  integer, parameter :: MAX_BYTES=4*1024*1024, MAX_EVENTS=4096
  integer, parameter :: MAX_SCATTER_ITEMS=2600000
  type :: scatter_row
    integer :: nj(NM)=0, ij(NM)=0, ip(NM)=0
    real, allocatable :: xs(:)
  end type
  type(scatter_row), save :: scat_rows(NG,NL)
  double precision, allocatable, save :: old_phi(:,:,:),new_phi(:,:,:),fixed_phi(:,:,:)
  double precision, allocatable, save :: cells(:,:,:),faces(:,:,:),actual_source(:,:,:)
  double precision, allocatable, save :: mass(:),total(:,:),self_scat(:,:,:),radial(:,:)
  double precision, save :: wb(NI,NG)=0.0d0, height(NZ)=0.0d0, directions(NQ)=0.0d0
  double precision, save :: radial_basis(NI,NG)=0.0d0
  double precision, save :: moment_to_angle(NQ,NL)=0.0d0,angle_to_moment(NL,NQ)=0.0d0
  double precision, save :: albedos(2)=0.0d0,initial_scale(NG)=0.0d0
  integer, save :: opposite_angles(NQ)=0,keys(NR,NL)=0,materials(NR)=0
  integer, save :: capture_it(NG)=0,capture_jt(NG)=0,current_it=0,current_jt=0,start_group=0
  integer, save :: sequence=0,byte_count=0,scatter_items=0,begin_count=0,end_count=0
  logical, save :: ready=.false.,in_sweep=.false.,seen(NG)=.false.,geometry_ready=.false.
  logical, save :: diagnostics_enabled=.true.
  ! The replacement is inert unless explicitly configured before first BEGIN.
  type(PF_STATE), save :: forward_state
  integer,save :: pf_sequence=0,pf_bytes=0
  public :: forward_configure,forward_stage,forward_it1_end
  public :: equation_begin,equation_capture,equation_end,equation_project_sources
contains
  subroutine require(ok,message)
    logical,intent(in) :: ok
    character(len=*),intent(in) :: message
    if(ok) return
    write(6,'(A,A)') 'SPOT_EQUATION_V1 event=ERROR reason=',trim(message)
    flush(6)
    call XABORT('SPOT EQUATION DIAGNOSTIC: '//message)
    error stop 'SPOT EQUATION DIAGNOSTIC FAILED'
  end subroutine

  subroutine emit(line)
    character(len=*),intent(in) :: line
    character(len=256) :: terminal
    if(.not.diagnostics_enabled) return
    ! Resource exhaustion invalidates this diagnostic stream, never the
    ! physical iteration. Reserve one terminal event and its full byte space.
    if(sequence+pf_sequence>=MAX_EVENTS-1.or.byte_count+pf_bytes+len_trim(line)+1+256>MAX_BYTES) then
      if(forward_state%enabled) call forward_fail('trace_limit_v1')
      sequence=sequence+1
      write(terminal,'(A,3(A,I0),A)') 'SPOT_EQUATION_V1 event=TRACE_LIMIT', &
        ' seq=',sequence,' it=',current_it,' jt=',current_jt,' reason=output_limit'
      byte_count=byte_count+len_trim(terminal)+1
      write(6,'(A)') trim(terminal)
      flush(6)
      diagnostics_enabled=.false.; in_sweep=.false.
      return
    endif
    sequence=sequence+1
    byte_count=byte_count+len_trim(line)+1
    write(6,'(A)') trim(line)
    flush(6)
  end subroutine

  subroutine forward_configure()
    integer :: info
    call require(.not.ready.and.begin_count==0.and.end_count==0,'PF late configuration')
    call PF_CONFIGURE_STATE(forward_state,info)
    call require(info==0,'PF duplicate configuration')
  end subroutine

  subroutine forward_fail(reason)
    character(len=*),intent(in) :: reason
    character(len=256) :: line
    write(line,'(A,3(A,I0),A,A)') 'SPOT_PREFIX_FORWARD_V1 event=ERROR', &
      ' seq=',pf_sequence+1,' it=',current_it,' jt=',current_jt,' reason=',trim(reason)
    write(6,'(A)') trim(line)
    flush(6)
    call XABORT('SPOT PREFIX FORWARD: '//reason)
    error stop 'SPOT PREFIX FORWARD DIAGNOSTIC FAILED'
  end subroutine

  subroutine forward_it1_end(it,jt)
    integer,intent(in) :: it,jt
    integer :: info
    character(len=512) :: line
    if(.not.forward_state%enabled) return
    call PF_IT1_END_STATE(forward_state,it,jt,info)
    if(info/=0.or.in_sweep.or.end_count/=begin_count.or.end_count/=jt) &
      call forward_fail('invalid_or_incomplete_outer_end')
    if(jt>=30) call forward_fail('window_stop_was_bypassed')
    write(line,'(A,3(A,I0),A)') 'SPOT_PREFIX_FORWARD_V1 event=EARLY_NATURAL_END', &
      ' seq=',pf_sequence+1,' it=',it,' jt=',jt, &
      ' window_complete=0 scientific_admitted=0 reason=natural_IT1_exit'
    call forward_emit(line)
    stop 0
  end subroutine

  subroutine forward_stage(it,jt,stage)
    integer,intent(in) :: it,jt,stage
    integer :: info
    character(len=512) :: line
    call require(diagnostics_enabled.and.in_sweep,'PF stage without diagnostic BEGIN')
    call PF_STAGE_STATE(forward_state,it,jt,stage,info)
    call require(info==0,'PF first-sweep stage order')
    write(line,'(A,4(A,I0),A)') 'SPOT_PREFIX_FORWARD_V1 event=STAGE', &
      ' seq=',pf_sequence+1,' it=',it,' jt=',jt,' stage=',stage, &
      ' scheme=first_forward_prefix old_assembly_semantics=descriptive_only'
    call forward_emit(line)
  end subroutine

  subroutine forward_emit(line)
    character(len=*),intent(in) :: line
    character(len=256) :: terminal
    if(.not.forward_state%enabled.or..not.diagnostics_enabled) return
    if(sequence+pf_sequence>=MAX_EVENTS-1.or.byte_count+pf_bytes+len_trim(line)+1+256>MAX_BYTES) then
      call forward_fail('trace_limit_forward')
      pf_sequence=pf_sequence+1
      write(terminal,'(A,3(A,I0),A)') 'SPOT_PREFIX_FORWARD_V1 event=TRACE_LIMIT', &
        ' seq=',pf_sequence,' it=',current_it,' jt=',current_jt,' reason=output_limit'
      pf_bytes=pf_bytes+len_trim(terminal)+1
      write(6,'(A)') trim(terminal)
      flush(6)
      diagnostics_enabled=.false.; in_sweep=.false.
      return
    endif
    pf_sequence=pf_sequence+1; pf_bytes=pf_bytes+len_trim(line)+1
    write(6,'(A)') trim(line)
    flush(6)
  end subroutine

  subroutine read_scattering(ipmacr)
    type(c_ptr),intent(in) :: ipmacr
    type(c_ptr) :: groups,group
    integer :: g,l,m,n,t,j,donor
    character(len=2) :: suffix
    groups=LCMGID(ipmacr,'GROUP')
    do g=1,NG
      group=LCMGIL(groups,g)
      do l=1,NL
        write(suffix,'(I2.2)') l-1
        call LCMLEN(group,'NJJS'//suffix,n,t)
        call require(n==NM.and.t==1,'NJJS type or extent')
        call LCMGET(group,'NJJS'//suffix,scat_rows(g,l)%nj)
        call LCMLEN(group,'IJJS'//suffix,n,t)
        call require(n==NM.and.t==1,'IJJS type or extent')
        call LCMGET(group,'IJJS'//suffix,scat_rows(g,l)%ij)
        call LCMLEN(group,'IPOS'//suffix,n,t)
        call require(n==NM.and.t==1,'IPOS type or extent')
        call LCMGET(group,'IPOS'//suffix,scat_rows(g,l)%ip)
        call LCMLEN(group,'SCAT'//suffix,n,t)
        call require(n>=0.and.n<=NM*NG.and.t==2,'SCAT type or extent')
        scatter_items=scatter_items+n
        call require(scatter_items<=MAX_SCATTER_ITEMS,'SCAT storage cap')
        allocate(scat_rows(g,l)%xs(n))
        call LCMGET(group,'SCAT'//suffix,scat_rows(g,l)%xs)
        call require(all(ieee_is_finite(scat_rows(g,l)%xs)),'nonfinite SCAT')
        do m=1,NM
          call require(scat_rows(g,l)%nj(m)>=0,'negative SCAT length')
          do j=1,scat_rows(g,l)%nj(m)
            donor=scat_rows(g,l)%ij(m)-j+1
            call require(donor>=1.and.donor<=NG,'SCAT donor index')
            call require(scat_rows(g,l)%ip(m)+j-1>=1.and. &
              scat_rows(g,l)%ip(m)+j-1<=n,'SCAT record index')
            if(forward_state%enabled) call require(PF_EDGE_VALID(g,donor,278,NG, &
              dble(scat_rows(g,l)%xs(scat_rows(g,l)%ip(m)+j-1))), 'PF nontriangular prefix edge')
            if(g<=278.and.donor>278) call require( &
              scat_rows(g,l)%xs(scat_rows(g,l)%ip(m)+j-1)==0.0,'loop to prefix edge')
          enddo
        enddo
      enddo
    enddo
  end subroutine

  subroutine equation_begin(ipmacr,it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key,mat, &
      igdeb,insb,lscal,itypec,itpij,ileak,b2,ncptm,nctot,lrebal,old,fixed)
    type(c_ptr),intent(in) :: ipmacr
    integer,intent(in) :: it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key(nreg,nlin,nfunl),mat(nreg)
    integer,intent(in) :: igdeb,insb,itypec,itpij,ileak,ncptm,nctot
    logical,intent(in) :: lscal,lrebal
    real,intent(in) :: b2
    double precision,intent(in) :: old(nun,ngrp),fixed(nun,ngrp)
    integer :: r,l,g,ind,z,i,pf_info
    character(len=512) :: line
    if(.not.diagnostics_enabled) return
    if(forward_state%enabled.and.(it/=1.or.jt<1.or.jt>30)) &
      call forward_fail('unsupported_outer_or_inner_iteration')
    if(it>1.or.jt>30) then
      diagnostics_enabled=.false.; in_sweep=.false.
      return
    endif
    call require(.not.in_sweep,'nested BEGIN')
    call require(ngrp==NG.and.nreg==NR.and.nun==1800.and.nmat==NM,'BEGIN dimensions')
    call require(nlin==1.and.nfunl==NL,'BEGIN physical moments')
    call require(insb==1.and..not.lscal.and.itypec==3.and.itpij==1,'BEGIN solver branch')
    call require(ileak==3.and.b2==0.0.and..not.lrebal,'BEGIN leakage or rebalancing')
    call require(ncptm>=nctot.and.nctot>0,'BEGIN acceleration must be disabled')
    call require(igdeb>=1.and.igdeb<=NG+1,'BEGIN active range')
    call require(it>=1.and.jt>=1,'BEGIN iteration index')
    call PF_BEGIN_STATE(forward_state,it,jt,NG,278,pf_info)
    call require(pf_info==0,'PF BEGIN order')
    if(.not.ready) then
      call require(it==1.and.jt==1.and.igdeb==1,'first BEGIN must be cold full sweep')
      keys=key(:,1,:); materials=mat
      call require(all(materials>=1).and.all(materials<=NM),'material mapping')
      call require(all(keys>=1).and.all(keys<=nun),'KEYFLX mapping')
      do i=1,NI
        do z=1,NZ
          r=(i-1)*NZ+z
          do l=1,NL
            call require(keys(r,l)==l+NL*(z-1)+NL*NZ*(i-1),'KEYFLX layout')
          enddo
        enddo
      enddo
      allocate(old_phi(NR,NL,NG),new_phi(NR,NL,NG),fixed_phi(NR,NL,NG))
      allocate(cells(NQ,NZ,NG),faces(NQ,NZ+1,NG),actual_source(NL,NZ,NG))
      allocate(mass(NG),total(NZ,NG),self_scat(NL,NZ,NG),radial(NZ,NG))
      call read_scattering(ipmacr)
      ready=.true.
    else
      call require(all(keys==key(:,1,:)).and.all(materials==mat),'mapping changed')
      call require((it==current_it.and.jt==current_jt+1).or. &
        (it==current_it+1.and.jt==1.and.igdeb==1),'nonsequential BEGIN')
    endif
    do g=1,NG
      do l=1,NL
        do r=1,NR
          ind=keys(r,l)
          old_phi(r,l,g)=old(ind,g)
          if(jt>1) call require(fixed_phi(r,l,g)==fixed(ind,g),'fixed source changed within inner loop')
          fixed_phi(r,l,g)=fixed(ind,g)
        enddo
      enddo
    enddo
    call require(all(ieee_is_finite(old_phi)).and.all(ieee_is_finite(fixed_phi)),'nonfinite BEGIN field')
    if(it==1.and.jt==1) call require(all(old_phi(:,1,:)==1.0d0).and. &
      all(old_phi(:,2:NL,:)==0.0d0),'cold physical field is not unit P0')
    current_it=it; current_jt=jt; start_group=igdeb; seen=.false.; in_sweep=.true.
    begin_count=begin_count+1
    write(line,'(A,7(A,I0))') 'SPOT_EQUATION_V1 event=BEGIN', &
      ' seq=',sequence+1,' it=',it,' jt=',jt,' active_from=',igdeb, &
      ' expected_captures=',max(0,NG-igdeb+1),' begins=',begin_count,' ends=',end_count
    call emit(line)
  end subroutine

  subroutine equation_capture(g,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct, &
      lfixup,translation,mat1d,vol1d,mat,weight,basis,du,opposite,left,right, &
      mass_m,total_m,scat_m,radial_m,mn,dn,source_m,cell,face)
    integer,intent(in) :: g,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct
    integer,intent(in) :: mat1d(nfloor),mat(nfloor,nreg2d),opposite(npq)
    logical,intent(in) :: lfixup,translation
    real,intent(in) :: vol1d(nfloor),basis(nreg2d,nmode),du(npq)
    double precision,intent(in) :: weight(nreg2d),left,right,mass_m(nmode,nmode)
    double precision,intent(in) :: total_m(nmode,nmode,nfloor),scat_m(nmode,nmode,nsct,nfloor)
    double precision,intent(in) :: radial_m(nmode,nmode,nfloor),mn(npq,nsct),dn(nsct,npq)
    double precision,intent(in) :: source_m(nsct,nfloor,nmode),cell(npq,nmode,nfloor),face(npq,nmode,nfloor+1)
    integer :: r,z,i,pf_info
    if(.not.diagnostics_enabled) return
    call require(in_sweep,'CAPTURE without BEGIN')
    call require(g>=start_group.and.g<=NG,'CAPTURE group outside active range')
    call require(.not.seen(g),'duplicate CAPTURE')
    call PF_CAPTURE_STATE(forward_state,g,pf_info)
    call require(pf_info==0,'PF capture stage or order')
    call require(nreg2d==NI.and.nfloor==NZ.and.ielem==1.and.nmat==NM.and.nsnap==3,'CAPTURE geometry')
    call require(nmode==1.and.ischm==1.and.npq==NQ.and.nsct==NL,'CAPTURE equation dimensions')
    call require(.not.lfixup.and..not.translation,'CAPTURE unsupported solver mode')
    call require(all(mat1d==[(1+(z-1)/16,z=1,NZ)]),'snapshot mapping')
    do i=1,NI
      do z=1,NZ
        r=(i-1)*NZ+z
        call require(mat(z,i)==materials(r),'CAPTURE material mapping')
      enddo
    enddo
    if(.not.geometry_ready) then
      height=dble(vol1d); directions=dble(du); opposite_angles=opposite
      albedos=[left,right]; moment_to_angle=mn; angle_to_moment=dn
      geometry_ready=.true.
    else
      call require(all(height==dble(vol1d)).and.all(directions==dble(du)), 'geometry changed')
      call require(all(opposite_angles==opposite).and.all(albedos==[left,right]),'boundary changed')
      call require(all(moment_to_angle==mn).and.all(angle_to_moment==dn),'angular transform changed')
    endif
    if(capture_it(g)>0) then
      call require(all(wb(:,g)==weight*dble(basis(:,1))), 'projection changed')
      call require(mass(g)==mass_m(1,1).and.all(total(:,g)==total_m(1,1,:)), 'total operator changed')
      call require(all(radial(:,g)==radial_m(1,1,:)).and. &
        all(self_scat(:,:,g)==scat_m(1,1,:,:)),'scatter or radial operator changed')
    endif
    wb(:,g)=weight*dble(basis(:,1)); radial_basis(:,g)=dble(basis(:,1)); mass(g)=mass_m(1,1)
    total(:,g)=total_m(1,1,:); self_scat(:,:,g)=scat_m(1,1,:,:); radial(:,g)=radial_m(1,1,:)
    cells(:,:,g)=cell(:,1,:); faces(:,:,g)=face(:,1,:); actual_source(:,:,g)=source_m(:,:,1)
    call require(all(ieee_is_finite(cells(:,:,g))).and.all(ieee_is_finite(faces(:,:,g))), 'nonfinite state')
    call require(all(ieee_is_finite(actual_source(:,:,g))).and.all(ieee_is_finite(wb(:,g))), 'nonfinite source')
    capture_it(g)=current_it; capture_jt(g)=current_jt; seen(g)=.true.
  end subroutine

  ! Project the true physical fields, including cold unit P0.  No donor modal
  ! reconstruction is substituted.  ABSOLD/ABSNEW are expanded physical-column
  ! source scales, not an assembled modal/angle matrix backward-error norm.
  subroutine equation_project_sources(g,q,so,sn,absold,absnew,po,pn)
    integer,intent(in) :: g
    double precision,intent(out) :: q(NL,NZ),so(NL,NZ),sn(NL,NZ),absold(NL,NZ),absnew(NL,NZ)
    double precision,intent(out) :: po(NL,NZ),pn(NL,NZ)
    double precision :: vo,vn,ao,an,pvo,pvn,x,coeff
    integer :: l,i,z,r,m,j,d,ix
    q=0.0d0; so=0.0d0; sn=0.0d0; absold=0.0d0; absnew=0.0d0; po=0.0d0; pn=0.0d0
    do l=1,NL
      do z=1,NZ
        do i=1,NI
          r=(i-1)*NZ+z; m=materials(r)
          vo=0.0d0; vn=0.0d0; ao=0.0d0; an=0.0d0; pvo=0.0d0; pvn=0.0d0
          do j=1,scat_rows(g,l)%nj(m)
            d=scat_rows(g,l)%ij(m)-j+1
            if(d==g) cycle
            ix=scat_rows(g,l)%ip(m)+j-1
            x=dble(scat_rows(g,l)%xs(ix))
            if(x==0.0d0) cycle
            vo=vo+x*old_phi(r,l,d); vn=vn+x*new_phi(r,l,d)
            coeff=wb(i,g)*x
            ao=ao+abs(coeff*old_phi(r,l,d)); an=an+abs(coeff*new_phi(r,l,d))
            if(d<=278) then
              pvo=pvo+x*old_phi(r,l,d); pvn=pvn+x*new_phi(r,l,d)
            endif
          enddo
          q(l,z)=q(l,z)+wb(i,g)*fixed_phi(r,l,g)
          so(l,z)=so(l,z)+wb(i,g)*vo; sn(l,z)=sn(l,z)+wb(i,g)*vn
          absold(l,z)=absold(l,z)+ao; absnew(l,z)=absnew(l,z)+an
          po(l,z)=po(l,z)+wb(i,g)*pvo; pn(l,z)=pn(l,z)+wb(i,g)*pvn
        enddo
      enddo
    enddo
    call require(all(ieee_is_finite(q)).and.all(ieee_is_finite(so)).and.all(ieee_is_finite(sn)), &
      'nonfinite projected physical source')
    call require(all(ieee_is_finite(absold)).and.all(ieee_is_finite(absnew)).and. &
      all(ieee_is_finite(po)).and.all(ieee_is_finite(pn)), 'nonfinite expanded source scale')
  end subroutine

  ! Separate source projection preserves V1's original accumulation exactly.
  ! FORMED follows q + scatter in physical space before modal projection. Its
  ! difference from separately projected q+smix is measured, never hidden by a
  ! fitted tolerance. The angular/height projection is then identical to V1.
  subroutine forward_project_formed(g,formed)
    integer,intent(in) :: g
    double precision,intent(out) :: formed(NL,NZ)
    double precision :: source,combined,x
    integer :: l,z,i,r,m,j,d,ix,info
    logical :: first
    formed=0.0d0; first=current_it==1.and.current_jt==1
    do l=1,NL
      do z=1,NZ
        do i=1,NI
          r=(i-1)*NZ+z; m=materials(r)
          source=0.0d0; combined=fixed_phi(r,l,g)
          do j=1,scat_rows(g,l)%nj(m)
            d=scat_rows(g,l)%ij(m)-j+1
            ix=scat_rows(g,l)%ip(m)+j-1; x=dble(scat_rows(g,l)%xs(ix))
            call PF_SOURCE_TERM(first,g,d,278,NG,x,old_phi(r,l,d),new_phi(r,l,d),source,combined,info)
            call require(info==0,'PF mixed source formation failed')
          enddo
          formed(l,z)=formed(l,z)+wb(i,g)*combined
        enddo
      enddo
    enddo
    call require(all(ieee_is_finite(formed)),'PF nonfinite formed source')
  end subroutine

  function ratio(numerator,denominator) result(value)
    double precision,intent(in) :: numerator,denominator
    double precision :: value
    value=-1.0d0
    if(denominator>0.0d0) value=numerator/denominator
    if(denominator==0.0d0.and.numerator==0.0d0) value=0.0d0
  end function

  subroutine equation_end(nun,ngrp,flux)
    integer,intent(in) :: nun,ngrp
    double precision,intent(in) :: flux(nun,ngrp)
    double precision :: update(NG),denom(NG),err(NG),maxerr,modal
    integer :: g,l,r,b,lo(3),hi(3),neg(NG),invalid,captures,i,z,n,pf_info
    character(len=2048) :: line
    if(.not.diagnostics_enabled) return
    call require(in_sweep,'END without BEGIN')
    call require(nun==1800.and.ngrp==NG,'END dimensions')
    call require(all(seen(start_group:NG)),'missing active group CAPTURE')
    call require(all(capture_it==current_it),'missing or prior-outer group state')
    call PF_END_STATE(forward_state,pf_info)
    call require(pf_info==0,'PF END before complete first sweep')
    do g=1,NG
      do l=1,NL
        do r=1,NR
          new_phi(r,l,g)=flux(keys(r,l),g)
        enddo
      enddo
    enddo
    call require(all(ieee_is_finite(new_phi)),'nonfinite new physical flux')
    do g=1,NG
      do z=1,NZ
        do l=1,NL
          modal=0.0d0
          do n=1,NQ
            modal=modal+angle_to_moment(l,n)*cells(n,z,g)
          enddo
          do i=1,NI
            r=(i-1)*NZ+z
            call require(new_phi(r,l,g)==radial_basis(i,g)*modal,'physical/angular reconstruction mismatch')
          enddo
        enddo
      enddo
    enddo
    do g=1,NG
      if(g<start_group) call require(all(new_phi(:,:,g)==old_phi(:,:,g)),'frozen group changed')
      update(g)=maxval(abs(new_phi(:,1,g)-old_phi(:,1,g)))
      denom(g)=maxval(abs(new_phi(:,1,g)))
      err(g)=ratio(update(g),denom(g)); neg(g)=count(new_phi(:,1,g)<0.0d0)
    enddo
    lo=[1,1,279]; hi=[NG,278,NG]; captures=count(seen)
    do b=1,3
      invalid=count(err(lo(b):hi(b))<0.0d0)
      maxerr=maxval(err(lo(b):hi(b)))
      write(line,'(A,13(A,I0),4(A,ES24.16E3))') 'SPOT_EQUATION_V1 event=UPDATE', &
        ' seq=',sequence+1,' it=',current_it,' jt=',current_jt,' first=',lo(b),' last=',hi(b), &
        ' groups=',hi(b)-lo(b)+1,' solved=',count(seen(lo(b):hi(b))), &
        ' frozen=',count(.not.seen(lo(b):hi(b))),' negative_P0=',sum(neg(lo(b):hi(b))), &
        ' zero_denominator_nonzero_update=',invalid, &
        ' update_argmax_group=',lo(b)-1+maxloc(update(lo(b):hi(b)),dim=1), &
        ' flux_argmax_group=',lo(b)-1+maxloc(denom(lo(b):hi(b)),dim=1), &
        ' relative_update_argmax_group=',lo(b)-1+maxloc(err(lo(b):hi(b)),dim=1), &
        ' update_inf=',maxval(update(lo(b):hi(b))),' flux_inf=',maxval(denom(lo(b):hi(b))), &
        ' max_group_relative_update=',maxerr,' whole_block_relative_update=', &
        ratio(maxval(update(lo(b):hi(b))),maxval(denom(lo(b):hi(b))))
      call emit(line)
      if(.not.diagnostics_enabled) return
    enddo
    if(current_it==1.and.any(current_jt==[1,10,20,30])) call full_equation_snapshot()
    if(.not.diagnostics_enabled) return
    end_count=end_count+1
    write(line,'(A,7(A,I0))') 'SPOT_EQUATION_V1 event=END', &
      ' seq=',sequence+1,' it=',current_it,' jt=',current_jt,' captured=',captures, &
      ' retained_frozen=',NG-captures,' begins=',begin_count,' ends=',end_count
    call emit(line)
    in_sweep=.false.
    if(.not.diagnostics_enabled) return
    if(current_it==1.and.current_jt==30) then
      write(line,'(A,7(A,I0),A)') 'SPOT_EQUATION_V1 event=WINDOW_END', &
        ' seq=',sequence+1,' it=',current_it,' jt=',current_jt,' begins=',begin_count, &
        ' ends=',end_count,' checkpoints=',4,' groups=',NG,' scope=diagnostic_window'
      call emit(line)
      if(forward_state%enabled) then
        if(.not.diagnostics_enabled) call forward_fail('incomplete_window_output')
        write(line,'(A,3(A,I0),A)') 'SPOT_PREFIX_FORWARD_V1 event=WINDOW_END', &
          ' seq=',pf_sequence+1,' it=',current_it,' jt=',current_jt, &
          ' window_complete=1 scientific_admitted=0 reason=diagnostic_window_complete'
        call forward_emit(line)
        stop 0
      endif
      diagnostics_enabled=.false.
    endif
  end subroutine

  subroutine full_equation_snapshot()
    double precision :: q(NL,NZ),so(NL,NZ),sn(NL,NZ),ao(NL,NZ),an(NL,NZ),po(NL,NZ),pn(NL,NZ)
    double precision :: dx(NQ,1,NZ),ad(NQ,1,NZ),diamond(NQ,1,NZ),ds(NQ,1,NZ)
    double precision :: boundary(NQ,1,2),bs(NQ,1,2),cm(NQ,1,NZ),fm(NQ,1,NZ+1)
    double precision :: tm(1,1,NZ),sm(1,1,NL,NZ),rm(1,1,NZ),mm(1,1)
    double precision :: qr,sor,snr,actual,asold,asnew,por,pnr,delta,residual,gap,identity,scale
    ! Metrics: r_inf,r_L1,current_defect,solve_defect,assembly_gap,identity,
    ! source_change_inf,prefix_change_inf,expanded_scaled_r,diamond,boundary,
    ! old_source_inf,new_source_inf,prefix_old_inf,prefix_new_inf,fixed_rhs_inf.
    double precision :: stats(16,NG),v(16),fixed(NG),fixed_ratio,prefix_l1(NG),source_l1(NG)
    double precision :: cold_rhs_inf(NG)
    double precision :: pf_formed(NL,NZ),pf_formed_row,pf_row(10),pf_stats(12,NG),pf_v(12)
    logical :: pf_first
    integer :: g,z,n,l,info,b,lo(3),hi(3),slo,shi,zero_rows(NG),zero_fixed,pf_info
    character(len=4096) :: line
    stats=0.0d0; prefix_l1=0.0d0; source_l1=0.0d0; zero_rows=0; cold_rhs_inf=0.0d0
    pf_stats=0.0d0; pf_first=current_it==1.and.current_jt==1
    do g=1,NG
      call equation_project_sources(g,q,so,sn,ao,an,po,pn)
      if(forward_state%enabled) call forward_project_formed(g,pf_formed)
      cm(:,1,:)=cells(:,:,g); fm(:,1,:)=faces(:,:,g)
      mm(1,1)=mass(g); tm(1,1,:)=total(:,g); sm(1,1,:,:)=self_scat(:,:,g); rm(1,1,:)=radial(:,g)
      call SPOT_EQ_APPLY(height,directions,opposite_angles,.false.,albedos,mm,tm,sm,rm, &
        moment_to_angle,angle_to_moment,cm,fm,dx,ad,diamond,ds,boundary,bs,info)
      call require(info==0,'kernel row application failed')
      do z=1,NZ
        do n=1,NQ
          qr=0.0d0; sor=0.0d0; snr=0.0d0; actual=0.0d0
          asold=0.0d0; asnew=0.0d0; por=0.0d0; pnr=0.0d0
          do l=1,NL
            qr=qr+moment_to_angle(n,l)*q(l,z)
            sor=sor+moment_to_angle(n,l)*so(l,z)
            snr=snr+moment_to_angle(n,l)*sn(l,z)
            actual=actual+moment_to_angle(n,l)*actual_source(l,z,g)
            asold=asold+abs(moment_to_angle(n,l))*ao(l,z)
            asnew=asnew+abs(moment_to_angle(n,l))*an(l,z)
            por=por+moment_to_angle(n,l)*po(l,z); pnr=pnr+moment_to_angle(n,l)*pn(l,z)
          enddo
          qr=height(z)*qr; sor=height(z)*sor; snr=height(z)*snr; actual=height(z)*actual
          asold=height(z)*asold; asnew=height(z)*asnew; por=height(z)*por; pnr=height(z)*pnr
          call require(all(ieee_is_finite([qr,sor,snr,actual,asold,asnew,por,pnr])), 'nonfinite angular source')
          delta=dx(n,1,z)-actual; residual=qr+snr-dx(n,1,z); gap=actual-qr-sor
          identity=residual-((snr-sor)-delta-gap)
          call require(all(ieee_is_finite([delta,residual,gap,identity])), 'nonfinite equation row')
          if(forward_state%enabled) then
            pf_formed_row=0.0d0
            do l=1,NL
              pf_formed_row=pf_formed_row+moment_to_angle(n,l)*pf_formed(l,z)
            enddo
            pf_formed_row=height(z)*pf_formed_row
            call PF_DUAL_ROW(pf_first,g,278,qr,sor,snr,actual,dx(n,1,z),pf_formed_row,pf_row,pf_info)
            call require(pf_info==0,'PF nonfinite dual equation row')
            pf_stats(1:10,g)=max(pf_stats(1:10,g),abs(pf_row))
            pf_stats(11,g)=pf_stats(11,g)+abs(pf_row(3))
            pf_stats(12,g)=pf_stats(12,g)+abs(pf_row(2))
          endif
          stats(1,g)=max(stats(1,g),abs(residual)); stats(2,g)=stats(2,g)+abs(residual)
          stats(3,g)=max(stats(3,g),abs(dx(n,1,z)-qr-sor))
          if(seen(g)) then
            stats(4,g)=max(stats(4,g),abs(delta)); stats(5,g)=max(stats(5,g),abs(gap))
            stats(6,g)=max(stats(6,g),abs(identity))
          endif
          stats(7,g)=max(stats(7,g),abs(snr-sor)); source_l1(g)=source_l1(g)+abs(snr-sor)
          if(g>=279) then
            stats(8,g)=max(stats(8,g),abs(pnr-por)); prefix_l1(g)=prefix_l1(g)+abs(pnr-por)
          endif
          scale=ad(n,1,z)+abs(qr)+asnew
          call require(ieee_is_finite(scale),'nonfinite expanded scale')
          if(scale==0.0d0.and.residual/=0.0d0) zero_rows(g)=zero_rows(g)+1
          stats(9,g)=max(stats(9,g),ratio(abs(residual),scale))
          stats(10,g)=max(stats(10,g),ratio(abs(diamond(n,1,z)),ds(n,1,z)))
          stats(12,g)=max(stats(12,g),abs(sor)); stats(13,g)=max(stats(13,g),abs(snr))
          stats(14,g)=max(stats(14,g),abs(por)); stats(15,g)=max(stats(15,g),abs(pnr))
          stats(16,g)=max(stats(16,g),abs(qr)); cold_rhs_inf(g)=max(cold_rhs_inf(g),abs(qr+sor))
        enddo
      enddo
      do z=1,2
        do n=1,NQ
          stats(11,g)=max(stats(11,g),ratio(abs(boundary(n,1,z)),bs(n,1,z)))
        enddo
      enddo
      if(current_jt==1) initial_scale(g)=cold_rhs_inf(g)
      if(.not.seen(g)) stats(4:6,g)=-1.0d0
      fixed(g)=initial_scale(g)
      call require(all(ieee_is_finite(stats(:,g))).and.ieee_is_finite(fixed(g)), 'nonfinite equation statistic')
      fixed_ratio=ratio(stats(1,g),fixed(g))
      write(line,'(A,8(A,I0),20(A,ES24.16E3))') 'SPOT_EQUATION_V1 event=GROUP', &
        ' seq=',sequence+1,' it=',current_it,' jt=',current_jt,' group=',g, &
        ' solved_this_sweep=',merge(1,0,seen(g)),' capture_it=',capture_it(g),' capture_jt=',capture_jt(g), &
        ' zero_expanded_scale_nonzero_residual=',zero_rows(g), &
        ' residual_inf=',stats(1,g),' residual_L1=',stats(2,g),' current_defect_inf=',stats(3,g), &
        ' actual_solve_defect_inf=',stats(4,g),' rhs_assembly_gap_inf=',stats(5,g),' identity_gap_inf=',stats(6,g), &
        ' source_change_inf=',stats(7,g),' prefix_to_loop_change_inf=',stats(8,g), &
        ' expanded_scaled_residual=',stats(9,g),' diamond_scaled=',stats(10,g),' boundary_scaled=',stats(11,g), &
        ' old_source_inf=',stats(12,g),' new_source_inf=',stats(13,g), &
        ' prefix_old_inf=',stats(14,g),' prefix_new_inf=',stats(15,g),' fixed_rhs_inf=',stats(16,g), &
        ' initial_cold_rhs_scale=',fixed(g),' initial_scaled_residual=',fixed_ratio, &
        ' source_change_L1=',source_l1(g),' prefix_to_loop_change_L1=',prefix_l1(g)
      call emit(line)
      if(.not.diagnostics_enabled) return
      if(forward_state%enabled) then
        ! A frozen group's actual source belongs to its capture sweep, not to
        ! this mixed reference; retain residual/source diagnostics only.
        if(.not.seen(g)) pf_stats([1,2,4,5,8,9,12],g)=-1.0d0
        call require(all(ieee_is_finite(pf_stats(:,g))),'PF nonfinite group statistic')
        call forward_group_line(g,pf_stats(:,g))
        if(.not.diagnostics_enabled) return
      endif
    enddo
    lo=[1,1,279]; hi=[NG,278,NG]
    do b=1,3
      slo=lo(b); shi=hi(b); v=maxval(stats(:,slo:shi),dim=2); v(2)=sum(stats(2,slo:shi))
      zero_fixed=count(fixed(slo:shi)==0.0d0)
      write(line,'(A,16(A,I0),20(A,ES24.16E3))') 'SPOT_EQUATION_V1 event=BLOCK', &
        ' seq=',sequence+1,' it=',current_it,' jt=',current_jt,' first=',slo,' last=',shi, &
        ' groups=',shi-slo+1,' solved=',count(seen(slo:shi)),' frozen=',count(.not.seen(slo:shi)), &
        ' zero_initial_scales=',zero_fixed,' zero_expanded_scale_nonzero_residual=',sum(zero_rows(slo:shi)), &
        ' residual_argmax_group=',slo-1+maxloc(stats(1,slo:shi),dim=1), &
        ' current_defect_argmax_group=',slo-1+maxloc(stats(3,slo:shi),dim=1), &
        ' actual_solve_defect_argmax_group=',slo-1+maxloc(stats(4,slo:shi),dim=1), &
        ' source_change_argmax_group=',slo-1+maxloc(stats(7,slo:shi),dim=1), &
        ' prefix_change_argmax_group=',slo-1+maxloc(stats(8,slo:shi),dim=1), &
        ' expanded_scaled_argmax_group=',slo-1+maxloc(stats(9,slo:shi),dim=1), &
        ' residual_inf=',v(1),' residual_L1=',v(2),' current_defect_inf=',v(3), &
        ' actual_solve_defect_inf=',v(4),' rhs_assembly_gap_inf=',v(5),' identity_gap_inf=',v(6), &
        ' source_change_inf=',v(7),' prefix_to_loop_change_inf=',v(8), &
        ' expanded_scaled_residual=',v(9),' diamond_scaled=',v(10),' boundary_scaled=',v(11), &
        ' old_source_inf=',v(12),' new_source_inf=',v(13), &
        ' prefix_old_inf=',v(14),' prefix_new_inf=',v(15),' fixed_rhs_inf=',v(16), &
        ' initial_cold_rhs_scale=',maxval(fixed(slo:shi)), &
        ' initial_scaled_residual=',ratio(v(1),maxval(fixed(slo:shi))), &
        ' source_change_L1=',sum(source_l1(slo:shi)), &
        ' prefix_to_loop_change_L1=',sum(prefix_l1(slo:shi))
      call emit(line)
      if(.not.diagnostics_enabled) return
      if(forward_state%enabled) then
        pf_v=maxval(pf_stats(:,slo:shi),dim=2)
        pf_v(11)=sum(pf_stats(11,slo:shi))
        pf_v(12)=sum(pf_stats(12,slo:shi),mask=seen(slo:shi))
        call forward_block_line(slo,shi,pf_v)
        if(.not.diagnostics_enabled) return
      endif
    enddo
  end subroutine

  subroutine forward_group_line(g,v)
    integer,intent(in) :: g
    double precision,intent(in) :: v(12)
    character(len=4096) :: line
    write(line,'(A,7(A,I0),12(A,ES24.16E3),A)') 'SPOT_PREFIX_FORWARD_V1 event=GROUP', &
      ' seq=',pf_sequence+1,' it=',current_it,' jt=',current_jt,' group=',g, &
      ' solved_this_sweep=',merge(1,0,seen(g)), &
      ' first_forward=',merge(1,0,current_it==1.and.current_jt==1.and.g<=278),' rows=',NQ*NZ, &
      ' actual_solve_defect_inf=',v(1),' mixed_assembly_gap_inf=',v(2),' original_residual_inf=',v(3), &
      ' mixed_identity_gap_inf=',v(4),' old_assembly_descriptive_inf=',v(5), &
      ' synchronous_source_change_inf=',v(6),' mixed_source_change_inf=',v(7), &
      ' physical_assembly_gap_inf=',v(8),' projection_order_gap_inf=',v(9),' mixed_source_inf=',v(10), &
      ' original_residual_L1=',v(11),' mixed_assembly_gap_L1=',v(12), &
      ' reference=first_prefix_new_other_old old_assembly_gate=0'
    call forward_emit(line)
  end subroutine

  subroutine forward_block_line(lo,hi,v)
    integer,intent(in) :: lo,hi
    double precision,intent(in) :: v(12)
    character(len=4096) :: line
    write(line,'(A,8(A,I0),12(A,ES24.16E3),A)') 'SPOT_PREFIX_FORWARD_V1 event=BLOCK', &
      ' seq=',pf_sequence+1,' it=',current_it,' jt=',current_jt,' first=',lo,' last=',hi, &
      ' groups=',hi-lo+1,' solved=',count(seen(lo:hi)),' rows=',NQ*NZ*(hi-lo+1), &
      ' actual_solve_defect_inf=',v(1),' mixed_assembly_gap_inf=',v(2),' original_residual_inf=',v(3), &
      ' mixed_identity_gap_inf=',v(4),' old_assembly_descriptive_inf=',v(5), &
      ' synchronous_source_change_inf=',v(6),' mixed_source_change_inf=',v(7), &
      ' physical_assembly_gap_inf=',v(8),' projection_order_gap_inf=',v(9),' mixed_source_inf=',v(10), &
      ' original_residual_L1=',v(11),' mixed_assembly_gap_L1=',v(12), &
      ' reference=first_prefix_new_other_old old_assembly_gate=0'
    call forward_emit(line)
  end subroutine
end module SPOT_EQUATION_DIAGNOSTIC_MOD

subroutine SPOT_EQ_BEGIN(ipmacr,it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key,mat, &
    igdeb,insb,lscal,itypec,itpij,ileak,b2,ncptm,nctot,lrebal,old,fixed)
  use GANLIB
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: equation_begin
  implicit none
  type(c_ptr),intent(in) :: ipmacr
  integer,intent(in) :: it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key(nreg,nlin,nfunl),mat(nreg)
  integer,intent(in) :: igdeb,insb,itypec,itpij,ileak,ncptm,nctot
  logical,intent(in) :: lscal,lrebal
  real,intent(in) :: b2
  double precision,intent(in) :: old(nun,ngrp),fixed(nun,ngrp)
  call equation_begin(ipmacr,it,jt,ngrp,nreg,nun,nmat,nlin,nfunl,key,mat, &
    igdeb,insb,lscal,itypec,itpij,ileak,b2,ncptm,nctot,lrebal,old,fixed)
end subroutine

subroutine SPOT_EQ_CAPTURE(g,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct, &
    lfixup,translation,mat1d,vol1d,mat,weight,basis,du,opposite,left,right, &
    mass_m,total_m,scat_m,radial_m,mn,dn,source_m,cell,face)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: equation_capture
  implicit none
  integer,intent(in) :: g,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct
  integer,intent(in) :: mat1d(nfloor),mat(nfloor,nreg2d),opposite(npq)
  logical,intent(in) :: lfixup,translation
  real,intent(in) :: vol1d(nfloor),basis(nreg2d,nmode),du(npq)
  double precision,intent(in) :: weight(nreg2d),left,right,mass_m(nmode,nmode)
  double precision,intent(in) :: total_m(nmode,nmode,nfloor),scat_m(nmode,nmode,nsct,nfloor)
  double precision,intent(in) :: radial_m(nmode,nmode,nfloor),mn(npq,nsct),dn(nsct,npq)
  double precision,intent(in) :: source_m(nsct,nfloor,nmode),cell(npq,nmode,nfloor),face(npq,nmode,nfloor+1)
  call equation_capture(g,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct, &
    lfixup,translation,mat1d,vol1d,mat,weight,basis,du,opposite,left,right, &
    mass_m,total_m,scat_m,radial_m,mn,dn,source_m,cell,face)
end subroutine

subroutine SPOT_EQ_END(nun,ngrp,flux)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: equation_end
  implicit none
  integer,intent(in) :: nun,ngrp
  double precision,intent(in) :: flux(nun,ngrp)
  call equation_end(nun,ngrp,flux)
end subroutine

! Only the explicitly enabled source derivation inserts these hooks.
subroutine SPOT_PF_CONFIGURE()
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: forward_configure
  implicit none
  call forward_configure()
end subroutine

subroutine SPOT_PF_STAGE(it,jt,stage)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: forward_stage
  implicit none
  integer,intent(in) :: it,jt,stage
  call forward_stage(it,jt,stage)
end subroutine

subroutine SPOT_PF_IT1_END(it,jt)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: forward_it1_end
  implicit none
  integer,intent(in) :: it,jt
  call forward_it1_end(it,jt)
end subroutine
