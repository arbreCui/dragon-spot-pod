!DECK SPOLEQA
subroutine SPOLEQA(nentry,hentry,ientry,jentry,kentry)
  ! Read-only arithmetic audit of the direct SPOT axial-leakage integral.
  !
  !   SPOLEQA: SNAP FLUX_BASE FLUX_HALF SPOT_TRACK ;
  !
  ! No LCM record is created or changed.  The SP32 result calls the same
  ! SPOLE1 kernel used by SPOLEAK.  The binary64 numerator is evaluated using
  ! both cellwise current differences and contiguous-run boundary telescoping.
  ! TEL64 deliberately reuses the DP64 cellwise denominator so that their
  ! comparison isolates only the two numerator summation paths.
  use GANLIB
  use SPOT_LEAKAGE, only : SPOLE1
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_fortran_env, only : int32,int64
  implicit none

  integer, parameter :: nstate=40,nsolver=2
  integer, intent(in) :: nentry,ientry(nentry),jentry(nentry)
  character(len=12), intent(in) :: hentry(nentry)
  type(c_ptr), intent(in) :: kentry(nentry)

  integer :: iflux(nstate,2),itrack(nstate)
  integer :: ngrp,nunk,nreg,nreg2d,nfloor,nsnap,ll4,ll5
  integer :: isol,isnap,igr,i,ifloor,ireg
  integer :: spmax_snap(2),spmax_group(2)
  integer, allocatable :: keyflx(:),mat1d(:),snapshot_counts(:)
  real :: keff(2)
  real, allocatable :: dz(:),volume(:),area(:),old_group(:),old(:,:)
  real, allocatable :: lsp(:,:,:),nsp(:,:,:),dsp(:,:,:)
  real, allocatable :: lsp_repeat(:,:),nsp_repeat(:,:),dsp_repeat(:,:)
  double precision :: expected_volume,volume_bound
  double precision, allocatable :: ldp(:,:,:),ndp(:,:,:),ddp(:,:,:)
  double precision, allocatable :: ltel(:,:,:),ntel(:,:,:),dtel(:,:,:)
  double precision, allocatable :: cscale(:,:,:)
  double precision, allocatable :: nglobal(:,:)
  double precision, allocatable :: ldp_repeat(:,:),ndp_repeat(:,:)
  double precision, allocatable :: ddp_repeat(:,:),ltel_repeat(:,:)
  double precision, allocatable :: ntel_repeat(:,:),dtel_repeat(:,:)
  double precision, allocatable :: cscale_repeat(:,:)
  double precision, allocatable :: nglobal_repeat(:)
  double precision, allocatable :: work_l(:,:),work_n(:,:),work_d(:,:)
  character(len=12) :: signature,track_type
  type(c_ptr) :: jpsnap,kpsnap

  if (nentry /= 4) call XABORT('SPOLEQA: FOUR READ-ONLY ENTRIES EXPECTED.')
  if (any((ientry /= 1).and.(ientry /= 2)).or.any(jentry /= 2)) &
    call XABORT('SPOLEQA: READ-ONLY LCM ENTRIES EXPECTED.')
  if ((storage_size(0.0) /= 32).or.(storage_size(0.0d0) /= 64)) &
    call XABORT('SPOLEQA: BINARY32/BINARY64 REAL KINDS EXPECTED.')

  call require_record(kentry(1),'SIGNATURE',3,3,'SNAPSHOT ARCHIVE')
  call LCMGTC(kentry(1),'SIGNATURE',12,signature)
  if (signature /= 'L_ARCHIVE') call XABORT('SPOLEQA: L_ARCHIVE EXPECTED.')
  do isol=1,nsolver
    call require_record(kentry(isol+1),'SIGNATURE',3,3,'AXIAL FLUX')
    call LCMGTC(kentry(isol+1),'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') call XABORT('SPOLEQA: L_FLUX EXPECTED.')
    call require_record(kentry(isol+1),'STATE-VECTOR',nstate,1, &
                        'AXIAL FLUX')
    call LCMGET(kentry(isol+1),'STATE-VECTOR',iflux(:,isol))
    call require_record(kentry(isol+1),'K-EFFECTIVE',1,2,'AXIAL FLUX')
    call LCMGET(kentry(isol+1),'K-EFFECTIVE',keff(isol))
    if ((.not.ieee_is_finite(keff(isol))).or.(keff(isol) <= 0.0)) &
      call XABORT('SPOLEQA: INVALID K-EFFECTIVE VALUE.')
  enddo
  call require_record(kentry(4),'SIGNATURE',3,3,'SPOT TRACK')
  call LCMGTC(kentry(4),'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call XABORT('SPOLEQA: L_TRACK EXPECTED.')
  call require_record(kentry(4),'TRACK-TYPE',3,3,'SPOT TRACK')
  call LCMGTC(kentry(4),'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call XABORT('SPOLEQA: SPOT TRACK EXPECTED.')
  call require_record(kentry(4),'STATE-VECTOR',nstate,1,'SPOT TRACK')
  call LCMGET(kentry(4),'STATE-VECTOR',itrack)
  call require_record(kentry(1),'LISTDIM',1,1,'SNAPSHOT ARCHIVE')
  call LCMGET(kentry(1),'LISTDIM',nsnap)

  if (any(iflux(:,1) /= iflux(:,2))) &
    call XABORT('SPOLEQA: AXIAL FLUX STATE VECTORS DIFFER.')
  ngrp=iflux(1,1)
  nunk=iflux(2,1)
  nreg=itrack(1)
  nreg2d=itrack(6)
  nfloor=itrack(7)
  ll4=itrack(11)
  ll5=itrack(12)
  if ((ngrp <= 0).or.(nunk <= 0).or.(nunk /= itrack(2)).or. &
      (nreg2d <= 0).or.(nfloor <= 0).or.(nsnap <= 0).or. &
      (nsnap /= itrack(8)).or.(nreg /= nreg2d*nfloor).or. &
      (ll4 < 0).or.(ll5 /= nreg2d*(nfloor+1)).or. &
      (ll4+ll5 > nunk)) &
    call XABORT('SPOLEQA: INCONSISTENT FLUX/TRACK/ARCHIVE DIMENSIONS.')
  do isol=1,nsolver
    call require_record(kentry(isol+1),'FLUX',ngrp,10,'AXIAL FLUX')
  enddo
  call require_record(kentry(1),'FLUX',nsnap,10,'SNAPSHOT ARCHIVE')

  allocate(keyflx(nreg),mat1d(nfloor),snapshot_counts(nsnap))
  allocate(dz(nfloor),volume(nreg),area(nreg2d))
  call require_record(kentry(4),'KEYFLX',nreg,1,'SPOT TRACK')
  call require_record(kentry(4),'MAT1D',nfloor,1,'SPOT TRACK')
  call require_record(kentry(4),'VOL1D',nfloor,2,'SPOT TRACK')
  call require_record(kentry(4),'VOLUME',nreg,2,'SPOT TRACK')
  call require_record(kentry(4),'AREA2D',nreg2d,2,'SPOT TRACK')
  call LCMGET(kentry(4),'KEYFLX',keyflx)
  call LCMGET(kentry(4),'MAT1D',mat1d)
  call LCMGET(kentry(4),'VOL1D',dz)
  call LCMGET(kentry(4),'VOLUME',volume)
  call LCMGET(kentry(4),'AREA2D',area)
  if (any(keyflx < 0).or.any(keyflx > nunk)) &
    call XABORT('SPOLEQA: INVALID KEYFLX INDEX.')
  if (any(mat1d < 1).or.any(mat1d > nsnap)) &
    call XABORT('SPOLEQA: INVALID SNAPSHOT/FLOOR MAP.')
  if (any(.not.ieee_is_finite(area)).or.any(area <= 0.0).or. &
      any(.not.ieee_is_finite(dz)).or.any(dz <= 0.0).or. &
      any(.not.ieee_is_finite(volume)).or.any(volume <= 0.0)) &
    call XABORT('SPOLEQA: INVALID EXTRUDED GEOMETRY.')
  do i=1,nreg2d
    do ifloor=1,nfloor
      ireg=(i-1)*nfloor+ifloor
      expected_volume=dble(area(i))*dble(dz(ifloor))
      volume_bound=0.5d0*dble(spacing(volume(ireg)))
      if (abs(dble(volume(ireg))-expected_volume) > volume_bound) &
        call XABORT('SPOLEQA: INCONSISTENT EXTRUDED VOLUME.')
    enddo
  enddo
  snapshot_counts=0
  do ifloor=1,nfloor
    snapshot_counts(mat1d(ifloor))=snapshot_counts(mat1d(ifloor))+1
  enddo
  if (any(snapshot_counts(1:nsnap) <= 0)) &
    call XABORT('SPOLEQA: EMPTY SNAPSHOT FLOOR SET.')

  allocate(old_group(ngrp),old(nsnap,ngrp))
  jpsnap=LCMGID(kentry(1),'FLUX')
  do isnap=1,nsnap
    kpsnap=LCMGIL(jpsnap,isnap)
    call require_record(kpsnap,'SPOT-LEAK1D',ngrp,2,'SNAPSHOT FLUX')
    call LCMGET(kpsnap,'SPOT-LEAK1D',old_group)
    if (any(.not.ieee_is_finite(old_group))) &
      call XABORT('SPOLEQA: NON-FINITE STORED LEAK1D.')
    old(isnap,:)=old_group
  enddo
  deallocate(old_group)

  allocate(lsp(nsnap,ngrp,nsolver),nsp(nsnap,ngrp,nsolver))
  allocate(dsp(nsnap,ngrp,nsolver))
  allocate(ldp(nsnap,ngrp,nsolver),ndp(nsnap,ngrp,nsolver))
  allocate(ddp(nsnap,ngrp,nsolver))
  allocate(ltel(nsnap,ngrp,nsolver),ntel(nsnap,ngrp,nsolver))
  allocate(dtel(nsnap,ngrp,nsolver),cscale(nsnap,ngrp,nsolver))
  allocate(nglobal(ngrp,nsolver))
  allocate(lsp_repeat(nsnap,ngrp),nsp_repeat(nsnap,ngrp))
  allocate(dsp_repeat(nsnap,ngrp))
  allocate(ldp_repeat(nsnap,ngrp),ndp_repeat(nsnap,ngrp))
  allocate(ddp_repeat(nsnap,ngrp),ltel_repeat(nsnap,ngrp))
  allocate(ntel_repeat(nsnap,ngrp),dtel_repeat(nsnap,ngrp))
  allocate(cscale_repeat(nsnap,ngrp))
  allocate(nglobal_repeat(ngrp))

  write(6,'(A,8(1X,I0))') 'SPOLEQA DIMS',ngrp,nunk,nreg,nreg2d, &
    nfloor,nsnap,ll4,ll5
  do isol=1,nsolver
    write(6,'(A,1X,A,1X,ES24.16E3)') 'SPOLEQA K', &
      trim(hentry(isol+1)),dble(keff(isol))
  enddo
  call emit_runs(mat1d,nfloor)

  do isol=1,nsolver
    call audit_flux(kentry(isol+1),ngrp,nunk,nreg2d,nfloor,nsnap, &
      ll4,keyflx,mat1d,dz,area,lsp(:,:,isol),nsp(:,:,isol), &
      dsp(:,:,isol),ldp(:,:,isol),ndp(:,:,isol),ddp(:,:,isol), &
      ltel(:,:,isol),ntel(:,:,isol),dtel(:,:,isol),cscale(:,:,isol), &
      nglobal(:,isol))
    call audit_flux(kentry(isol+1),ngrp,nunk,nreg2d,nfloor,nsnap, &
      ll4,keyflx,mat1d,dz,area,lsp_repeat,nsp_repeat,dsp_repeat, &
      ldp_repeat,ndp_repeat,ddp_repeat,ltel_repeat,ntel_repeat, &
      dtel_repeat,cscale_repeat,nglobal_repeat)
    if ((.not.same_r4(lsp(:,:,isol),lsp_repeat)).or. &
        (.not.same_r4(nsp(:,:,isol),nsp_repeat)).or. &
        (.not.same_r4(dsp(:,:,isol),dsp_repeat)).or. &
        (.not.same_r8(ldp(:,:,isol),ldp_repeat)).or. &
        (.not.same_r8(ndp(:,:,isol),ndp_repeat)).or. &
        (.not.same_r8(ddp(:,:,isol),ddp_repeat)).or. &
        (.not.same_r8(ltel(:,:,isol),ltel_repeat)).or. &
        (.not.same_r8(ntel(:,:,isol),ntel_repeat)).or. &
        (.not.same_r8(dtel(:,:,isol),dtel_repeat)).or. &
        (.not.same_r8(cscale(:,:,isol),cscale_repeat)).or. &
        (.not.same_r8_vector(nglobal(:,isol),nglobal_repeat))) &
      call XABORT('SPOLEQA: INTERNAL REPEAT IS NOT BITWISE EXACT.')
    write(6,'(A,1X,A)') 'SPOLEQA REPEAT-EXACT',trim(hentry(isol+1))
  enddo

  allocate(work_l(nsnap,ngrp),work_n(nsnap,ngrp),work_d(nsnap,ngrp))
  do isol=1,nsolver
    work_l=dble(lsp(:,:,isol))
    work_n=dble(nsp(:,:,isol))
    work_d=dble(dsp(:,:,isol))
    call emit_method(trim(hentry(isol+1)),'SP32',old,work_l,work_n, &
      work_d,spmax_snap(isol),spmax_group(isol))
    call emit_direct_sp(trim(hentry(isol+1)),old,lsp(:,:,isol))
    call emit_method(trim(hentry(isol+1)),'DP64',old,ldp(:,:,isol), &
      ndp(:,:,isol),ddp(:,:,isol),isnap,igr)
    call emit_method(trim(hentry(isol+1)),'TEL64',old,ltel(:,:,isol), &
      ntel(:,:,isol),dtel(:,:,isol),isnap,igr)
    call emit_telescope(trim(hentry(isol+1)),spmax_snap(isol), &
      spmax_group(isol),ndp(:,:,isol),ntel(:,:,isol),cscale(:,:,isol))
    call emit_global_telescope(trim(hentry(isol+1)),ntel(:,:,isol), &
      nglobal(:,isol),cscale(:,:,isol))
  enddo
  work_l=dble(lsp(:,:,1))
  work_n=dble(lsp(:,:,2))
  call emit_span('SP32',work_l,work_n)
  call emit_span('DP64',ldp(:,:,1),ldp(:,:,2))
  call emit_span('TEL64',ltel(:,:,1),ltel(:,:,2))
  write(6,'(A)') 'SPOLEQA COMPLETE'

  deallocate(work_d,work_n,work_l)
  deallocate(nglobal_repeat,cscale_repeat,dtel_repeat,ntel_repeat,ltel_repeat)
  deallocate(ddp_repeat,ndp_repeat,ldp_repeat)
  deallocate(dsp_repeat,nsp_repeat,lsp_repeat)
  deallocate(nglobal,cscale,dtel,ntel,ltel,ddp,ndp,ldp,dsp,nsp,lsp)
  deallocate(old,area,volume,dz,snapshot_counts,mat1d,keyflx)
  return

contains

  subroutine audit_flux(ipflux,ng,nun,nr,nz,ns,l4,key,map,height, &
                        ar,l32,n32,d32,l64,n64,d64,lt,nt,dt,scale, &
                        global_boundary)
    type(c_ptr), intent(in) :: ipflux
    integer, intent(in) :: ng,nun,nr,nz,ns,l4
    integer, intent(in) :: key(nr*nz),map(nz)
    real, intent(in) :: height(nz),ar(nr)
    real, intent(out) :: l32(ns,ng),n32(ns,ng),d32(ns,ng)
    double precision, intent(out) :: l64(ns,ng),n64(ns,ng),d64(ns,ng)
    double precision, intent(out) :: lt(ns,ng),nt(ns,ng),dt(ns,ng)
    double precision, intent(out) :: scale(ns,ng)
    double precision, intent(out) :: global_boundary(ng)
    integer :: g,r,z,reg,face,length_found,type_found
    real, allocatable :: unknown(:),phi(:,:),current(:,:)
    real :: leak_tmp(ns),num_tmp(ns),den_tmp(ns)
    type(c_ptr) :: jpflux

    allocate(unknown(nun),phi(nz,nr),current(nz+1,nr))
    jpflux=LCMGID(ipflux,'FLUX')
    do g=1,ng
      call LCMLEL(jpflux,g,length_found,type_found)
      if ((length_found /= nun).or.(type_found /= 2)) &
        call XABORT('SPOLEQA: INVALID AXIAL FLUX LIST ITEM.')
      call LCMGDL(jpflux,g,unknown)
      if (any(.not.ieee_is_finite(unknown))) &
        call XABORT('SPOLEQA: NON-FINITE AXIAL FLUX UNKNOWN.')
      do r=1,nr
        do z=1,nz
          reg=(r-1)*nz+z
          if (key(reg) > 0) then
            phi(z,r)=unknown(key(reg))
          else
            phi(z,r)=0.0
          endif
        enddo
        do face=1,nz+1
          current(face,r)=unknown(l4+(r-1)*(nz+1)+face)
        enddo
      enddo
      call SPOLE1(nr,nz,ns,map,height,ar,phi,current, &
                  leak_tmp,num_tmp,den_tmp)
      if (any(.not.ieee_is_finite(leak_tmp)).or. &
          any(.not.ieee_is_finite(num_tmp)).or. &
          any(.not.ieee_is_finite(den_tmp))) &
        call XABORT('SPOLEQA: NON-FINITE SP32 INTEGRAL.')
      l32(:,g)=leak_tmp
      n32(:,g)=num_tmp
      d32(:,g)=den_tmp
      call integrate_dp(nr,nz,ns,map,height,ar,phi,current, &
                        l64(:,g),n64(:,g),d64(:,g),scale(:,g))
      call integrate_telescope(nr,nz,ns,map,ar,current,d64(:,g), &
                               lt(:,g),nt(:,g),dt(:,g))
      global_boundary(g)=0.0d0
      do r=1,nr
        global_boundary(g)=global_boundary(g)+dble(ar(r))* &
          (dble(current(nz+1,r))-dble(current(1,r)))
      enddo
    enddo
    deallocate(current,phi,unknown)
  end subroutine audit_flux


  subroutine integrate_dp(nr,nz,ns,map,height,ar,phi,current, &
                          leak,num,den,scale)
    integer, intent(in) :: nr,nz,ns,map(nz)
    real, intent(in) :: height(nz),ar(nr),phi(nz,nr),current(nz+1,nr)
    double precision, intent(out) :: leak(ns),num(ns),den(ns),scale(ns)
    integer :: r,z,s
    double precision :: a,jleft,jright

    num=0.0d0
    den=0.0d0
    scale=0.0d0
    do z=1,nz
      s=map(z)
      do r=1,nr
        a=dble(ar(r))
        jleft=dble(current(z,r))
        jright=dble(current(z+1,r))
        num(s)=num(s)+a*(jright-jleft)
        den(s)=den(s)+a*dble(height(z))*dble(phi(z,r))
        scale(s)=scale(s)+a*(abs(jleft)+abs(jright))
      enddo
    enddo
    call form_ratio(ns,num,den,leak,'DP64 CELLWISE')
  end subroutine integrate_dp


  subroutine integrate_telescope(nr,nz,ns,map,ar,current,den_cell, &
                                 leak,num,den)
    integer, intent(in) :: nr,nz,ns,map(nz)
    real, intent(in) :: ar(nr),current(nz+1,nr)
    double precision, intent(in) :: den_cell(ns)
    double precision, intent(out) :: leak(ns),num(ns),den(ns)
    integer :: r,first,last,s

    num=0.0d0
    do r=1,nr
      first=1
      do while(first <= nz)
        s=map(first)
        last=first
        do while((last < nz).and.(map(last+1) == s))
          last=last+1
        enddo
        num(s)=num(s)+dble(ar(r))*(dble(current(last+1,r))- &
          dble(current(first,r)))
        first=last+1
      enddo
    enddo
    den=den_cell
    call form_ratio(ns,num,den,leak,'DP64 TELESCOPE')
  end subroutine integrate_telescope


  subroutine form_ratio(ns,num,den,leak,owner)
    integer, intent(in) :: ns
    double precision, intent(in) :: num(ns),den(ns)
    double precision, intent(out) :: leak(ns)
    character(len=*), intent(in) :: owner
    integer :: s

    if (any(.not.ieee_is_finite(num)).or.any(.not.ieee_is_finite(den))) &
      call XABORT('SPOLEQA: NON-FINITE '//trim(owner)//' INTEGRAL.')
    leak=0.0d0
    do s=1,ns
      if (den(s) > 0.0d0) then
        leak(s)=num(s)/den(s)
      else if (den(s) < 0.0d0) then
        call XABORT('SPOLEQA: NEGATIVE '//trim(owner)//' FLUX INTEGRAL.')
      endif
    enddo
    if (any(.not.ieee_is_finite(leak))) &
      call XABORT('SPOLEQA: NON-FINITE '//trim(owner)//' LEAK1D.')
  end subroutine form_ratio


  subroutine emit_runs(map,nz)
    integer, intent(in) :: nz,map(nz)
    integer :: first,last,s

    first=1
    do while(first <= nz)
      s=map(first)
      last=first
      do while((last < nz).and.(map(last+1) == s))
        last=last+1
      enddo
      write(6,'(A,3(1X,I0))') 'SPOLEQA RUN',s,first,last
      first=last+1
    enddo
  end subroutine emit_runs


  subroutine emit_method(label,method,stored,leak,num,den,max_s,max_g)
    character(len=*), intent(in) :: label,method
    real, intent(in) :: stored(:,:)
    double precision, intent(in) :: leak(:,:),num(:,:),den(:,:)
    integer, intent(out) :: max_s,max_g
    integer :: s,g,ties,min_s,min_g,min_ties
    double precision :: delta,max_delta,scale,rleak,closure,min_den
    double precision :: coupling_closure,delta_times_denominator
    double precision :: rc_num,rc_den,rc

    max_delta=-1.0d0
    max_s=0
    max_g=0
    ties=0
    min_den=huge(0.0d0)
    min_s=0
    min_g=0
    min_ties=0
    rc_num=0.0d0
    rc_den=0.0d0
    do s=1,size(leak,1)
      do g=1,size(leak,2)
        delta=abs(leak(s,g)-dble(stored(s,g)))
        if (delta > max_delta) then
          max_delta=delta
          max_s=s
          max_g=g
          ties=1
        else if (transfer(delta,0_int64) == &
                 transfer(max_delta,0_int64)) then
          ties=ties+1
        endif
        if (den(s,g) < min_den) then
          min_den=den(s,g)
          min_s=s
          min_g=g
          min_ties=1
        else if (transfer(den(s,g),0_int64) == &
                 transfer(min_den,0_int64)) then
          min_ties=min_ties+1
        endif
        coupling_closure=num(s,g)-dble(stored(s,g))*den(s,g)
        rc_num=rc_num+abs(coupling_closure)
        rc_den=rc_den+abs(num(s,g))+abs(dble(stored(s,g))*den(s,g))
      enddo
    enddo
    scale=max(maxval(abs(leak)),maxval(abs(dble(stored))))
    if (scale <= 0.0d0) then
      rleak=0.0d0
    else
      rleak=max_delta/scale
    endif
    if (rc_den <= 0.0d0) then
      rc=0.0d0
    else
      rc=rc_num/rc_den
    endif
    closure=num(max_s,max_g)-leak(max_s,max_g)*den(max_s,max_g)
    coupling_closure=num(max_s,max_g)-dble(stored(max_s,max_g))* &
      den(max_s,max_g)
    delta_times_denominator=(leak(max_s,max_g)- &
      dble(stored(max_s,max_g)))*den(max_s,max_g)
    write(6,'(A,1X,A,1X,A,3(1X,I0))') 'SPOLEQA MAXLOC', &
      trim(label),trim(method),max_s,max_g,ties
    write(6,'(A,1X,A,1X,A,3(1X,ES24.16E3))') &
      'SPOLEQA LOLD/LNEW/DELTA',trim(label),trim(method), &
      dble(stored(max_s,max_g)),leak(max_s,max_g),max_delta
    write(6,'(A,1X,A,1X,A,3(1X,ES24.16E3))') &
      'SPOLEQA N/D/N-LD64',trim(label),trim(method), &
      num(max_s,max_g),den(max_s,max_g),closure
    write(6,'(A,1X,A,1X,A,2(1X,ES24.16E3))') &
      'SPOLEQA COLD/DELTAL-D',trim(label),trim(method), &
      coupling_closure,delta_times_denominator
    write(6,'(A,1X,A,1X,A,2(1X,ES24.16E3))') &
      'SPOLEQA SCALE/RLEAK',trim(label),trim(method),scale,rleak
    write(6,'(A,1X,A,1X,A,3(1X,I0))') 'SPOLEQA DMINLOC', &
      trim(label),trim(method),min_s,min_g,min_ties
    write(6,'(A,1X,A,1X,A,1X,ES24.16E3)') 'SPOLEQA DMIN', &
      trim(label),trim(method),min_den
    write(6,'(A,1X,A,1X,A,3(1X,ES24.16E3))') &
      'SPOLEQA RC-NUM/DEN/R',trim(label),trim(method),rc_num,rc_den,rc
  end subroutine emit_method


  subroutine emit_direct_sp(label,stored,leak)
    character(len=*), intent(in) :: label
    real, intent(in) :: stored(:,:),leak(:,:)
    integer :: s,g,max_s,max_g,ties
    real :: delta,max_delta

    max_delta=-1.0
    max_s=0
    max_g=0
    ties=0
    do s=1,size(leak,1)
      do g=1,size(leak,2)
        delta=abs(leak(s,g)-stored(s,g))
        if (delta > max_delta) then
          max_delta=delta
          max_s=s
          max_g=g
          ties=1
        else if (transfer(delta,0_int32) == &
                 transfer(max_delta,0_int32)) then
          ties=ties+1
        endif
      enddo
    enddo
    write(6,'(A,1X,A,3(1X,I0))') 'SPOLEQA DIRECT-MAX', &
      trim(label),max_s,max_g,ties
    write(6,'(A,1X,A,3(1X,ES24.16E3))') 'SPOLEQA DIRECT-ERROR/MIN/MAX', &
      trim(label),dble(max_delta),dble(minval(leak)),dble(maxval(leak))
  end subroutine emit_direct_sp


  subroutine emit_telescope(label,sp_s,sp_g,ncell,nbound,scale)
    character(len=*), intent(in) :: label
    integer, intent(in) :: sp_s,sp_g
    double precision, intent(in) :: ncell(:,:),nbound(:,:),scale(:,:)
    integer :: s,g,max_s,max_g,ties
    double precision :: closure,relative,max_relative

    closure=ncell(sp_s,sp_g)-nbound(sp_s,sp_g)
    if (scale(sp_s,sp_g) <= 0.0d0) then
      relative=0.0d0
    else
      relative=abs(closure)/scale(sp_s,sp_g)
    endif
    write(6,'(A,1X,A,2(1X,I0),3(1X,ES24.16E3))') &
      'SPOLEQA TEL-AT-SPMAX',trim(label),sp_s,sp_g, &
      ncell(sp_s,sp_g),nbound(sp_s,sp_g),closure
    write(6,'(A,1X,A,2(1X,ES24.16E3))') 'SPOLEQA TEL-SCALE/REL', &
      trim(label),scale(sp_s,sp_g),relative

    max_relative=-1.0d0
    max_s=0
    max_g=0
    ties=0
    do s=1,size(ncell,1)
      do g=1,size(ncell,2)
        closure=ncell(s,g)-nbound(s,g)
        if (scale(s,g) <= 0.0d0) then
          relative=0.0d0
        else
          relative=abs(closure)/scale(s,g)
        endif
        if (relative > max_relative) then
          max_relative=relative
          max_s=s
          max_g=g
          ties=1
        else if (transfer(relative,0_int64) == &
                 transfer(max_relative,0_int64)) then
          ties=ties+1
        endif
      enddo
    enddo
    closure=ncell(max_s,max_g)-nbound(max_s,max_g)
    write(6,'(A,1X,A,3(1X,I0))') 'SPOLEQA TEL-MAXLOC', &
      trim(label),max_s,max_g,ties
    write(6,'(A,1X,A,3(1X,ES24.16E3))') &
      'SPOLEQA TEL-MAXDIFF/SCALE/REL',trim(label),closure, &
      scale(max_s,max_g),max_relative
  end subroutine emit_telescope


  subroutine emit_global_telescope(label,nbound,global_boundary,scale)
    character(len=*), intent(in) :: label
    double precision, intent(in) :: nbound(:,:),global_boundary(:)
    double precision, intent(in) :: scale(:,:)
    integer :: g,max_g,ties
    double precision :: numerator,boundary,difference,normalizer
    double precision :: relative,max_relative

    if ((size(nbound,2) /= size(global_boundary)).or. &
        any(shape(nbound) /= shape(scale))) &
      call XABORT('SPOLEQA: INVALID GLOBAL TELESCOPE SHAPE.')
    max_relative=-1.0d0
    max_g=0
    ties=0
    do g=1,size(nbound,2)
      numerator=sum(nbound(:,g))
      boundary=global_boundary(g)
      difference=numerator-boundary
      normalizer=sum(scale(:,g))
      if (normalizer <= 0.0d0) then
        relative=0.0d0
      else
        relative=abs(difference)/normalizer
      endif
      if (relative > max_relative) then
        max_relative=relative
        max_g=g
        ties=1
      else if (transfer(relative,0_int64) == &
               transfer(max_relative,0_int64)) then
        ties=ties+1
      endif
    enddo
    numerator=sum(nbound(:,max_g))
    boundary=global_boundary(max_g)
    difference=numerator-boundary
    normalizer=sum(scale(:,max_g))
    write(6,'(A,1X,A,2(1X,I0))') 'SPOLEQA GLOBAL-TEL-MAXLOC', &
      trim(label),max_g,ties
    write(6,'(A,1X,A,3(1X,ES24.16E3))') &
      'SPOLEQA GLOBAL-TEL-N/B/DIFF',trim(label),numerator,boundary, &
      difference
    write(6,'(A,1X,A,2(1X,ES24.16E3))') &
      'SPOLEQA GLOBAL-TEL-SCALE/REL',trim(label),normalizer,max_relative
  end subroutine emit_global_telescope


  subroutine emit_span(method,base,half)
    character(len=*), intent(in) :: method
    double precision, intent(in) :: base(:,:),half(:,:)
    integer :: s,g,max_s,max_g,ties
    double precision :: delta,max_delta

    max_delta=-1.0d0
    max_s=0
    max_g=0
    ties=0
    do s=1,size(base,1)
      do g=1,size(base,2)
        delta=abs(base(s,g)-half(s,g))
        if (delta > max_delta) then
          max_delta=delta
          max_s=s
          max_g=g
          ties=1
        else if (transfer(delta,0_int64) == &
                 transfer(max_delta,0_int64)) then
          ties=ties+1
        endif
      enddo
    enddo
    write(6,'(A,1X,A,3(1X,I0))') 'SPOLEQA SPAN-MAXLOC', &
      trim(method),max_s,max_g,ties
    write(6,'(A,1X,A,3(1X,ES24.16E3))') 'SPOLEQA SPAN-VALUES', &
      trim(method),base(max_s,max_g),half(max_s,max_g),max_delta
  end subroutine emit_span


  logical function same_r4(left,right)
    real, intent(in) :: left(:,:),right(:,:)
    integer :: i,j
    same_r4=.false.
    if (any(shape(left) /= shape(right))) return
    do j=1,size(left,2)
      do i=1,size(left,1)
        if (transfer(left(i,j),0_int32) /= &
            transfer(right(i,j),0_int32)) return
      enddo
    enddo
    same_r4=.true.
  end function same_r4


  logical function same_r8(left,right)
    double precision, intent(in) :: left(:,:),right(:,:)
    integer :: i,j
    same_r8=.false.
    if (any(shape(left) /= shape(right))) return
    do j=1,size(left,2)
      do i=1,size(left,1)
        if (transfer(left(i,j),0_int64) /= &
            transfer(right(i,j),0_int64)) return
      enddo
    enddo
    same_r8=.true.
  end function same_r8


  logical function same_r8_vector(left,right)
    double precision, intent(in) :: left(:),right(:)
    integer :: i
    same_r8_vector=.false.
    if (size(left) /= size(right)) return
    do i=1,size(left)
      if (transfer(left(i),0_int64) /= &
          transfer(right(i),0_int64)) return
    enddo
    same_r8_vector=.true.
  end function same_r8_vector


  subroutine require_record(ip,name,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: ip
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: expected_length,expected_type
    integer :: length_found,type_found

    call LCMLEN(ip,name,length_found,type_found)
    if ((length_found /= expected_length).or. &
        (type_found /= expected_type)) &
      call XABORT('SPOLEQA: INVALID '//trim(owner)//' '//trim(name)//'.')
  end subroutine require_record

end subroutine SPOLEQA
