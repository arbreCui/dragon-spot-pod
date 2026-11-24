! Candidate fixed-prefix source controller with the frozen V1 diagnostics.
! Enabled control changes only the loop RHS through SPOT_PC_INJECT; no
! transport or linear solve is implemented here. Disabled control is inert.
module SPOT_EQUATION_DIAGNOSTIC_MOD
  use GANLIB
  use iso_fortran_env, only: int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use SPOT_EQUATION_KERNEL_MOD, only: SPOT_EQ_APPLY
  use SPOT_PREFIX_CONTROL_KERNEL_MOD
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
  type(prefix_control_state), save :: control
  double precision, save :: control_before(NL,NZ,92)=0.0d0
  integer, save :: control_injected(92)=0,pc_sequence=0,pc_bytes=0,pc_checkpoints=0
  logical, save :: control_zero(92)=.false.,control_window_complete=.false.
  public :: equation_begin,equation_capture,equation_end,equation_project_sources
  public :: control_configure,control_inject,control_finish,control_it1_end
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
    if(sequence+pc_sequence>=MAX_EVENTS-1.or.byte_count+pc_bytes+len_trim(line)+1+256>MAX_BYTES) then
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
    integer :: r,l,g,ind,z,i
    character(len=512) :: line
    if(control%enabled) then
      call require(diagnostics_enabled,'control BEGIN after incomplete diagnostic stream')
      call require(it==1.and.jt<=30,'control BEGIN outside IT1 JT1:30')
    endif
    if(.not.diagnostics_enabled) return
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
    if(control%enabled) call control_begin(it,jt,igdeb)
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
    integer :: r,z,i
    if(.not.diagnostics_enabled) return
    call require(in_sweep,'CAPTURE without BEGIN')
    call require(g>=start_group.and.g<=NG,'CAPTURE group outside active range')
    call require(.not.seen(g),'duplicate CAPTURE')
    if(control%enabled.and.current_jt>=11.and.g>=279) &
      call require(control_injected(g-278)==current_jt,'missing control INJECT')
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
    integer :: g,l,r,b,lo(3),hi(3),neg(NG),invalid,captures,i,z,n
    character(len=2048) :: line
    if(.not.diagnostics_enabled) return
    call require(in_sweep,'END without BEGIN')
    call require(nun==1800.and.ngrp==NG,'END dimensions')
    call require(all(seen(start_group:NG)),'missing active group CAPTURE')
    call require(all(capture_it==current_it),'missing or prior-outer group state')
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
    if(control%enabled.and.any(current_jt==[10,11,20,30])) call control_checkpoint()
    if(.not.diagnostics_enabled) return
    if(current_it==1.and.current_jt==30) then
      write(line,'(A,7(A,I0),A)') 'SPOT_EQUATION_V1 event=WINDOW_END', &
        ' seq=',sequence+1,' it=',current_it,' jt=',current_jt,' begins=',begin_count, &
        ' ends=',end_count,' checkpoints=',4,' groups=',NG,' scope=diagnostic_window'
      call emit(line)
      diagnostics_enabled=.false.
      if(control%enabled) call control_window_end()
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
    integer :: g,z,n,l,info,b,lo(3),hi(3),slo,shi,zero_rows(NG),zero_fixed
    character(len=4096) :: line
    stats=0.0d0; prefix_l1=0.0d0; source_l1=0.0d0; zero_rows=0; cold_rhs_inf=0.0d0
    do g=1,NG
      call equation_project_sources(g,q,so,sn,ao,an,po,pn)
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
    enddo
  end subroutine
  subroutine pc_emit(line)
    character(len=*),intent(in) :: line
    call require(sequence+pc_sequence<MAX_EVENTS-1,'combined control event cap')
    call require(byte_count+pc_bytes+len_trim(line)+1+256<=MAX_BYTES,'combined control byte cap')
    pc_sequence=pc_sequence+1; pc_bytes=pc_bytes+len_trim(line)+1
    write(6,'(A)') trim(line)
    flush(6)
  end subroutine

  subroutine control_configure(enabled)
    logical,intent(in) :: enabled
    integer :: info
    call require(.not.ready,'control configured after first BEGIN')
    call PC_CONFIGURE(control,enabled,info)
    call require(info==0,'control configuration or floating environment')
  end subroutine

  subroutine control_begin(it,jt,first)
    integer,intent(in) :: it,jt,first
    integer :: info
    character(len=1024) :: line
    call PC_BEGIN(control,it,jt,first<=279,info)
    call require(info==0,'control iteration or loop active mask')
    control_zero=.false.
    if(jt==1) then
      write(line,'(A,9(A,I0),A)') 'SPOT_PREFIX_CONTROL_V1 event=START', &
        ' seq=',pc_sequence+1,' it=',it,' jt=',jt,' enabled=',1,' anchor_jt=',10, &
        ' first_injected_jt=',11,' earliest_difference_jt=',12,' first=',279,' last=',370, &
        ' groups=92 source_formation_screen=not_certified'
      call pc_emit(line)
    endif
  end subroutine

  subroutine control_inject(g,nreg2d,nfloor,nmode,nsct,source)
    integer,intent(in) :: g,nreg2d,nfloor,nmode,nsct
    double precision,intent(inout) :: source(nsct,nfloor,nmode)
    double precision :: q(NL,NZ),so(NL,NZ),sn(NL,NZ),ao(NL,NZ),an(NL,NZ),po(NL,NZ),pn(NL,NZ)
    double precision :: requested(NL,NZ)
    integer :: info
    if(.not.control%enabled) return
    call require(in_sweep.and.control%it==1.and.control%jt==current_jt,'control injection lifecycle')
    call require(g>=start_group.and.g<=NG,'control injection group')
    if(g<=278.or.current_jt<=10) return
    call require(nreg2d==NI.and.nfloor==NZ.and.nmode==1.and.nsct==NL,'control injection dimensions')
    call require(control_injected(g-278)/=current_jt,'duplicate control INJECT')
    ! PN uses the previous saved END here; only PO enters the intervention.
    call equation_project_sources(g,q,so,sn,ao,an,po,pn)
    call PC_INJECT(control,g-278,po,source(:,:,1),control_before(:,:,g-278),requested,info)
    call require(info==0,'control injection nonfinite or JT11 nonzero')
    control_zero(g-278)=all(requested==0.0d0)
    control_injected(g-278)=current_jt
  end subroutine

  subroutine control_loop_sources(g,lo,ln)
    integer,intent(in) :: g
    double precision,intent(out) :: lo(NL,NZ),ln(NL,NZ)
    double precision :: vo,vn,x
    integer :: l,z,i,r,m,j,d,ix
    lo=0.0d0; ln=0.0d0
    do l=1,NL
      do z=1,NZ
        do i=1,NI
          r=(i-1)*NZ+z; m=materials(r); vo=0.0d0; vn=0.0d0
          do j=1,scat_rows(g,l)%nj(m)
            d=scat_rows(g,l)%ij(m)-j+1
            if(d<=278.or.d==g) cycle
            ix=scat_rows(g,l)%ip(m)+j-1; x=dble(scat_rows(g,l)%xs(ix))
            if(x==0.0d0) cycle
            vo=vo+x*old_phi(r,l,d); vn=vn+x*new_phi(r,l,d)
          enddo
          lo(l,z)=lo(l,z)+wb(i,g)*vo; ln(l,z)=ln(l,z)+wb(i,g)*vn
        enddo
      enddo
    enddo
    call require(all(ieee_is_finite(lo)).and.all(ieee_is_finite(ln)),'nonfinite independent loop source')
  end subroutine

  subroutine control_checkpoint()
    double precision :: candidate(NL,NZ,92)
    double precision :: q(NL,NZ),so(NL,NZ),sn(NL,NZ),ao(NL,NZ),an(NL,NZ),po(NL,NZ),pn(NL,NZ)
    double precision :: ll_old(NL,NZ),ll_new(NL,NZ)
    double precision :: dx(NQ,1,NZ),ad(NQ,1,NZ),diamond(NQ,1,NZ),ds(NQ,1,NZ)
    double precision :: boundary(NQ,1,2),bs(NQ,1,2),cm(NQ,1,NZ),fm(NQ,1,NZ+1)
    double precision :: tm(1,1,NZ),sm(1,1,NL,NZ),rm(1,1,NZ),mm(1,1)
    double precision :: qr,sor,snr,por,pnr,cr,lor,lnr,actual,before,requested,observed
    double precision :: a,ro,rc,dp,gap,bound,v1,formation,control_old,inj_gap,delta
    double precision :: stats(17,92),witness(14,92),v(17),worst(92),row(17)
    integer :: g,k,l,z,n,info,angle(92),floor(92),injected,zeros,j
    character(len=4096) :: line
    call require(all(seen(279:370)),'control checkpoint missing loop solve')
    call require(current_it==1.and.control%jt==current_jt,'control checkpoint lifecycle')
    if(current_jt==10) then
      do g=279,370
        call equation_project_sources(g,q,so,sn,ao,an,po,pn)
        candidate(:,:,g-278)=pn
      enddo
      call PC_CAPTURE(control,candidate,info)
      call require(info==0,'control anchor capture')
      write(line,'(A,4(A,I0),A)') 'SPOT_PREFIX_CONTROL_V1 event=ANCHOR', &
        ' seq=',pc_sequence+1,' it=',1,' jt=',10,' groups=',92,' anchor_kind=new'
      call pc_emit(line)
    endif
    call require(control%anchored,'control checkpoint without anchor')
    injected=merge(1,0,current_jt>=11); zeros=92
    if(injected==1) then
      call require(all(control_injected==current_jt),'missing loop injection before checkpoint')
      zeros=count(control_zero)
    endif
    pc_checkpoints=pc_checkpoints+1
    write(line,'(A,13(A,I0))') 'SPOT_PREFIX_CONTROL_V1 event=CHECKPOINT', &
      ' seq=',pc_sequence+1,' it=',1,' jt=',current_jt,' ordinal=',pc_checkpoints, &
      ' first=',279,' last=',370,' groups=',92,' injected=',injected,' zero_injection_groups=',zeros, &
      ' active_from=',start_group,' q_unchanged=',1,' operator_unchanged=',1,' projection_unchanged=',1
    call pc_emit(line)
    stats=0.0d0; witness=0.0d0; worst=-1.0d0; angle=0; floor=0
    do g=279,370
      k=g-278
      call equation_project_sources(g,q,so,sn,ao,an,po,pn)
      call control_loop_sources(g,ll_old,ll_new)
      cm(:,1,:)=cells(:,:,g); fm(:,1,:)=faces(:,:,g)
      mm(1,1)=mass(g); tm(1,1,:)=total(:,g); sm(1,1,:,:)=self_scat(:,:,g); rm(1,1,:)=radial(:,g)
      call SPOT_EQ_APPLY(height,directions,opposite_angles,.false.,albedos,mm,tm,sm,rm, &
        moment_to_angle,angle_to_moment,cm,fm,dx,ad,diamond,ds,boundary,bs,info)
      call require(info==0,'control operator application')
      do z=1,NZ
        do n=1,NQ
          qr=0.0d0; sor=0.0d0; snr=0.0d0; por=0.0d0; pnr=0.0d0
          cr=0.0d0; lor=0.0d0; lnr=0.0d0; actual=0.0d0; before=0.0d0; requested=0.0d0
          do l=1,NL
            qr=qr+moment_to_angle(n,l)*q(l,z)
            sor=sor+moment_to_angle(n,l)*so(l,z); snr=snr+moment_to_angle(n,l)*sn(l,z)
            por=por+moment_to_angle(n,l)*po(l,z); pnr=pnr+moment_to_angle(n,l)*pn(l,z)
            cr=cr+moment_to_angle(n,l)*control%anchor(l,z,k)
            lor=lor+moment_to_angle(n,l)*ll_old(l,z); lnr=lnr+moment_to_angle(n,l)*ll_new(l,z)
            actual=actual+moment_to_angle(n,l)*actual_source(l,z,g)
            if(injected==1) then
              before=before+moment_to_angle(n,l)*control_before(l,z,k)
              requested=requested+moment_to_angle(n,l)*(control%anchor(l,z,k)-po(l,z))
            endif
          enddo
          qr=height(z)*qr; sor=height(z)*sor; snr=height(z)*snr
          por=height(z)*por; pnr=height(z)*pnr; cr=height(z)*cr
          lor=height(z)*lor; lnr=height(z)*lnr; actual=height(z)*actual
          before=height(z)*before; requested=height(z)*requested
          if(injected==0) before=actual
          observed=actual-before; inj_gap=observed-requested
          call PC_DUAL_ROW(qr,lnr,pnr,cr,dx(n,1,z),a,ro,rc,dp,gap,bound,info)
          call require(info==0,'control cancellation row invalid')
          v1=qr+snr-dx(n,1,z)
          formation=(a+pnr)-(qr+snr)
          control_old=qr+lor
          if(injected==1) then
            control_old=control_old+cr
          else
            control_old=control_old+por
          endif
          delta=dx(n,1,z)-actual
          row=[abs(ro),abs(ro),abs(rc),abs(rc),abs(dp),abs(dp),abs(requested),abs(requested), &
            abs(observed),abs(observed),abs(inj_gap),abs(actual-control_old),abs(actual-qr-sor), &
            abs(delta),abs(v1),abs(v1),abs(formation)]
          call require(all(ieee_is_finite(row)),'control nonfinite row statistic')
          do j=1,17
            if(any(j==[2,4,6,8,10,16])) then
              stats(j,k)=stats(j,k)+row(j)
            else
              stats(j,k)=max(stats(j,k),row(j))
            endif
          enddo
          if(abs(gap)>worst(k)) then
            worst(k)=abs(gap); angle(k)=n; floor(k)=z
            witness(:,k)=[a,pnr,cr,dx(n,1,z),ro,rc,dp,gap,bound,qr,lnr,snr,v1,formation]
          endif
        enddo
      enddo
      call require(all(ieee_is_finite(stats(:,k))),'control nonfinite group reduction')
      write(line,'(A,9(A,I0),31(A,ES24.16E3))') 'SPOT_PREFIX_CONTROL_V1 event=GROUP', &
        ' seq=',pc_sequence+1,' it=',1,' jt=',current_jt,' group=',g, &
        ' checked_rows=',NQ*NZ,' cancellation_violations=',0, &
        ' zero_requested_modal=',merge(1,0,injected==0.or.control_zero(k)), &
        ' witness_angle=',angle(k),' witness_height=',floor(k), &
        ' original_residual_inf=',stats(1,k),' original_residual_L1=',stats(2,k), &
        ' control_residual_inf=',stats(3,k),' control_residual_L1=',stats(4,k), &
        ' feed_bias_inf=',stats(5,k),' feed_bias_L1=',stats(6,k), &
        ' requested_injection_inf=',stats(7,k),' requested_injection_L1=',stats(8,k), &
        ' actual_injection_inf=',stats(9,k),' actual_injection_L1=',stats(10,k), &
        ' injection_gap_inf=',stats(11,k),' control_assembly_gap_inf=',stats(12,k), &
        ' original_assembly_gap_inf=',stats(13,k),' actual_solve_defect_inf=',stats(14,k), &
        ' original_v1_residual_inf=',stats(15,k),' original_v1_residual_L1=',stats(16,k), &
        ' source_formation_gap_inf=',stats(17,k), &
        ' witness_a=',witness(1,k),' witness_p_new=',witness(2,k),' witness_anchor=',witness(3,k), &
        ' witness_dx=',witness(4,k),' witness_r_original=',witness(5,k),' witness_r_control=',witness(6,k), &
        ' witness_dp=',witness(7,k),' witness_g=',witness(8,k),' witness_bound=',witness(9,k), &
        ' witness_q=',witness(10,k),' witness_ll_new=',witness(11,k),' witness_total_new=',witness(12,k), &
        ' witness_v1_residual=',witness(13,k),' witness_formation_gap=',witness(14,k)
      call pc_emit(line)
    enddo
    v=0.0d0
    do k=1,92
      do j=1,17
        if(any(j==[2,4,6,8,10,16])) then
          v(j)=v(j)+stats(j,k)
        else
          v(j)=max(v(j),stats(j,k))
        endif
      enddo
    enddo
    call require(all(ieee_is_finite(v)),'control nonfinite block reduction')
    write(line,'(A,8(A,I0),17(A,ES24.16E3))') 'SPOT_PREFIX_CONTROL_V1 event=BLOCK', &
      ' seq=',pc_sequence+1,' it=',1,' jt=',current_jt,' first=',279,' last=',370,' groups=',92, &
      ' checked_rows=',92*NQ*NZ,' cancellation_violations=',0, &
      ' original_residual_inf=',v(1),' original_residual_L1=',v(2), &
      ' control_residual_inf=',v(3),' control_residual_L1=',v(4),' feed_bias_inf=',v(5),' feed_bias_L1=',v(6), &
      ' requested_injection_inf=',v(7),' requested_injection_L1=',v(8), &
      ' actual_injection_inf=',v(9),' actual_injection_L1=',v(10),' injection_gap_inf=',v(11), &
      ' control_assembly_gap_inf=',v(12),' original_assembly_gap_inf=',v(13),' actual_solve_defect_inf=',v(14), &
      ' original_v1_residual_inf=',v(15),' original_v1_residual_L1=',v(16),' source_formation_gap_inf=',v(17)
    call pc_emit(line)
    write(line,'(A,6(A,I0))') 'SPOT_PREFIX_CONTROL_V1 event=END', &
      ' seq=',pc_sequence+1,' it=',1,' jt=',current_jt,' ordinal=',pc_checkpoints, &
      ' groups=',92,' checked_rows=',92*NQ*NZ
    call pc_emit(line)
  end subroutine

  subroutine control_window_end()
    character(len=512) :: line
    call require(pc_checkpoints==4.and.current_it==1.and.current_jt==30,'control incomplete final window')
    write(line,'(A,5(A,I0),A)') 'SPOT_PREFIX_CONTROL_V1 event=WINDOW_END', &
      ' seq=',pc_sequence+1,' it=',1,' jt=',30,' checkpoints=',4,' groups=',92, &
      ' scope=controlled_diagnostic_window'
    call pc_emit(line)
    control_window_complete=.true.
  end subroutine

  subroutine control_finish()
    character(len=512) :: line
    if(.not.control%enabled.or..not.control_window_complete) return
    write(line,'(A,3(A,I0),A)') 'SPOT_PREFIX_CONTROL_V1 event=STOP', &
      ' seq=',pc_sequence+1,' it=',current_it,' jt=',current_jt,' reason=window_complete'
    call pc_emit(line)
    stop 0
  end subroutine

  subroutine control_it1_end(it,jt)
    integer,intent(in) :: it,jt
    character(len=512) :: line
    if(.not.control%enabled) return
    call require(it==1.and.current_it==1.and.current_jt==jt,'control IT1 end identity')
    call control_finish()
    write(line,'(A,3(A,I0),A)') 'SPOT_PREFIX_CONTROL_V1 event=STOP', &
      ' seq=',pc_sequence+1,' it=',it,' jt=',jt,' reason=it1_end'
    call pc_emit(line)
    stop 0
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

subroutine SPOT_PC_CONFIGURE(enabled)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: control_configure
  implicit none
  logical,intent(in) :: enabled
  call control_configure(enabled)
end subroutine

subroutine SPOT_PC_INJECT(g,nreg2d,nfloor,nmode,nsct,source)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: control_inject
  implicit none
  integer,intent(in) :: g,nreg2d,nfloor,nmode,nsct
  double precision,intent(inout) :: source(nsct,nfloor,nmode)
  call control_inject(g,nreg2d,nfloor,nmode,nsct,source)
end subroutine

subroutine SPOT_PC_FINISH()
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: control_finish
  implicit none
  call control_finish()
end subroutine

subroutine SPOT_PC_IT1_END(it,jt)
  use SPOT_EQUATION_DIAGNOSTIC_MOD, only: control_it1_end
  implicit none
  integer,intent(in) :: it,jt
  call control_it1_end(it,jt)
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
