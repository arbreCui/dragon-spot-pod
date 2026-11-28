program raw_xsm_leak_span
  ! Independent, read-only recomputation of a LEAK1D tolerance span.
  !
  ! This validation executable links only Ganlib for XSM access.  It does
  ! not import or call any SPOT/Dragon leakage routine.  The three command
  ! line arguments are:
  !
  !   raw_xsm_leak_span TRACK.xsm FLUX_A.xsm FLUX_B.xsm
  !   raw_xsm_leak_span --hotspot TRACK.xsm FLUX_A.xsm FLUX_B.xsm
  !
  ! All arithmetic below is written out locally from the discrete balance.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  type(c_ptr) :: iptrack,ipflux_a,ipflux_b
  character(len=1024) :: track_path,flux_a_path,flux_b_path
  character(len=32) :: mode
  character(len=12) :: signature,track_type
  integer :: state_track(nstate),state_a(nstate),state_b(nstate)
  integer :: ngrp,nunk,nreg,nreg2d,nfloor,nsnap,ll4,ll5
  integer :: r,z,reg,argument_offset,sp_max_s,sp_max_g,sp_ties
  integer, allocatable :: keyflx(:),mat1d(:),snapshot_counts(:)
  real(real32) :: keff_a,keff_b
  real(real32), allocatable :: dz(:),area(:),volume(:)
  real(real32), allocatable :: leak_sp_a(:,:),leak_sp_b(:,:)
  real(real64), allocatable :: leak_dp_a(:,:),leak_dp_b(:,:)
  real(real64), allocatable :: leak_tel_a(:,:),leak_tel_b(:,:)
  real(real64) :: expected_volume,volume_bound
  logical :: hotspot_mode

  hotspot_mode=.false.
  argument_offset=0
  if (command_argument_count() == 4) then
    call get_command_argument(1,mode)
    if (trim(mode) /= '--hotspot') &
      call fail('ONLY --hotspot IS ACCEPTED IN FOUR-ARGUMENT MODE.')
    hotspot_mode=.true.
    argument_offset=1
  else if (command_argument_count() /= 3) then
    call fail('EXPECTED [--hotspot] TRACK, FLUX_A, FLUX_B.')
  endif
  call get_command_argument(1+argument_offset,track_path)
  call get_command_argument(2+argument_offset,flux_a_path)
  call get_command_argument(3+argument_offset,flux_b_path)
  if ((len_trim(track_path) == 0).or.(len_trim(flux_a_path) == 0).or. &
      (len_trim(flux_b_path) == 0)) call fail('EMPTY XSM PATH ARGUMENT.')

  call LCMOP(iptrack,trim(track_path),2,2,0)
  call LCMOP(ipflux_a,trim(flux_a_path),2,2,0)
  call LCMOP(ipflux_b,trim(flux_b_path),2,2,0)

  call require_record(iptrack,'SIGNATURE',3,3,'TRACK')
  call LCMGTC(iptrack,'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call fail('L_TRACK SIGNATURE EXPECTED.')
  call require_record(iptrack,'TRACK-TYPE',3,3,'TRACK')
  call LCMGTC(iptrack,'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call fail('SPOT TRACK TYPE EXPECTED.')
  call require_record(iptrack,'STATE-VECTOR',nstate,1,'TRACK')
  call LCMGET(iptrack,'STATE-VECTOR',state_track)

  call validate_flux_header(ipflux_a,state_a,keff_a,'FLUX A')
  call validate_flux_header(ipflux_b,state_b,keff_b,'FLUX B')
  if (any(state_a /= state_b)) call fail('FLUX STATE VECTORS DIFFER.')

  ngrp=state_a(1)
  nunk=state_a(2)
  nreg=state_track(1)
  nreg2d=state_track(6)
  nfloor=state_track(7)
  nsnap=state_track(8)
  ll4=state_track(11)
  ll5=state_track(12)
  if ((ngrp <= 0).or.(nunk <= 0).or.(nunk /= state_track(2)).or. &
      (nreg <= 0).or.(nreg2d <= 0).or.(nfloor <= 0).or. &
      (nsnap <= 0).or.(nreg /= nreg2d*nfloor).or.(ll4 < 0).or. &
      (ll5 /= nreg2d*(nfloor+1)).or.(ll4+ll5 > nunk)) &
    call fail('INCONSISTENT FLUX/TRACK DIMENSIONS.')
  call require_record(ipflux_a,'FLUX',ngrp,10,'FLUX A')
  call require_record(ipflux_b,'FLUX',ngrp,10,'FLUX B')

  allocate(keyflx(nreg),mat1d(nfloor),snapshot_counts(nsnap))
  allocate(dz(nfloor),area(nreg2d),volume(nreg))
  call require_record(iptrack,'KEYFLX',nreg,1,'TRACK')
  call require_record(iptrack,'MAT1D',nfloor,1,'TRACK')
  call require_record(iptrack,'VOL1D',nfloor,2,'TRACK')
  call require_record(iptrack,'AREA2D',nreg2d,2,'TRACK')
  call require_record(iptrack,'VOLUME',nreg,2,'TRACK')
  call LCMGET(iptrack,'KEYFLX',keyflx)
  call LCMGET(iptrack,'MAT1D',mat1d)
  call LCMGET(iptrack,'VOL1D',dz)
  call LCMGET(iptrack,'AREA2D',area)
  call LCMGET(iptrack,'VOLUME',volume)
  if (any(keyflx < 0).or.any(keyflx > nunk)) &
    call fail('INVALID KEYFLX INDEX.')
  if (any(mat1d < 1).or.any(mat1d > nsnap)) &
    call fail('INVALID SNAPSHOT/FLOOR MAP.')
  if (any(.not.ieee_is_finite(dz)).or.any(dz <= 0.0_real32).or. &
      any(.not.ieee_is_finite(area)).or.any(area <= 0.0_real32).or. &
      any(.not.ieee_is_finite(volume)).or.any(volume <= 0.0_real32)) &
    call fail('INVALID EXTRUDED GEOMETRY.')
  do r=1,nreg2d
    do z=1,nfloor
      reg=(r-1)*nfloor+z
      expected_volume=real(area(r),real64)*real(dz(z),real64)
      volume_bound=0.5_real64*real(spacing(volume(reg)),real64)
      if (abs(real(volume(reg),real64)-expected_volume) > volume_bound) &
        call fail('INCONSISTENT EXTRUDED VOLUME.')
    enddo
  enddo
  snapshot_counts=0
  do z=1,nfloor
    snapshot_counts(mat1d(z))=snapshot_counts(mat1d(z))+1
  enddo
  if (any(snapshot_counts <= 0)) call fail('EMPTY SNAPSHOT FLOOR SET.')

  allocate(leak_sp_a(nsnap,ngrp),leak_sp_b(nsnap,ngrp))
  allocate(leak_dp_a(nsnap,ngrp),leak_dp_b(nsnap,ngrp))
  allocate(leak_tel_a(nsnap,ngrp),leak_tel_b(nsnap,ngrp))
  call compute_leakage(ipflux_a,ngrp,nunk,nreg2d,nfloor,nsnap, &
    ll4,keyflx,mat1d,dz,area,leak_sp_a,leak_dp_a,leak_tel_a)
  call compute_leakage(ipflux_b,ngrp,nunk,nreg2d,nfloor,nsnap, &
    ll4,keyflx,mat1d,dz,area,leak_sp_b,leak_dp_b,leak_tel_b)

  write(6,'(A,8(1X,I0))') 'RAWXSM DIMS',ngrp,nunk,nreg,nreg2d, &
    nfloor,nsnap,ll4,ll5
  write(6,'(A,1X,A,1X,ES24.16E3)') 'RAWXSM K','A',real(keff_a,real64)
  write(6,'(A,1X,A,1X,ES24.16E3)') 'RAWXSM K','B',real(keff_b,real64)
  call emit_span_sp('SP32',leak_sp_a,leak_sp_b, &
    sp_max_s,sp_max_g,sp_ties)
  call emit_span_dp('DP64',leak_dp_a,leak_dp_b)
  call emit_span_dp('TEL64',leak_tel_a,leak_tel_b)
  if (hotspot_mode) call emit_hotspot(ipflux_a,ipflux_b, &
    sp_max_s,sp_max_g,sp_ties,ngrp,nunk,nreg2d,nfloor,nsnap,ll4, &
    keyflx,mat1d,dz,area,leak_sp_a,leak_sp_b)
  write(6,'(A)') 'RAWXSM COMPLETE'

  call LCMCL(ipflux_b,1)
  call LCMCL(ipflux_a,1)
  call LCMCL(iptrack,1)
  deallocate(leak_tel_b,leak_tel_a,leak_dp_b,leak_dp_a)
  deallocate(leak_sp_b,leak_sp_a,volume,area,dz)
  deallocate(snapshot_counts,mat1d,keyflx)

contains

  subroutine validate_flux_header(ipflux,state,keff,owner)
    type(c_ptr), intent(in) :: ipflux
    integer, intent(out) :: state(nstate)
    real(real32), intent(out) :: keff
    character(len=*), intent(in) :: owner
    character(len=12) :: local_signature

    call require_record(ipflux,'SIGNATURE',3,3,owner)
    call LCMGTC(ipflux,'SIGNATURE',12,local_signature)
    if (local_signature /= 'L_FLUX') call fail(trim(owner)// &
      ' L_FLUX SIGNATURE EXPECTED.')
    call require_record(ipflux,'STATE-VECTOR',nstate,1,owner)
    call require_record(ipflux,'K-EFFECTIVE',1,2,owner)
    call LCMGET(ipflux,'STATE-VECTOR',state)
    call LCMGET(ipflux,'K-EFFECTIVE',keff)
    if ((.not.ieee_is_finite(keff)).or.(keff <= 0.0_real32)) &
      call fail(trim(owner)//' INVALID K-EFFECTIVE.')
  end subroutine validate_flux_header


  subroutine compute_leakage(ipflux,ng,nun,nr,nz,ns,l4,key,map, &
                             height,ar,leak_sp,leak_dp,leak_tel)
    type(c_ptr), intent(in) :: ipflux
    integer, intent(in) :: ng,nun,nr,nz,ns,l4
    integer, intent(in) :: key(nr*nz),map(nz)
    real(real32), intent(in) :: height(nz),ar(nr)
    real(real32), intent(out) :: leak_sp(ns,ng)
    real(real64), intent(out) :: leak_dp(ns,ng),leak_tel(ns,ng)
    integer :: g,r0,z0,s,reg0,left_index,right_index
    integer :: first,last,length_found,type_found
    real(real32), allocatable :: unknown(:)
    real(real32) :: phi32,jleft32,jright32,diff32,term32
    real(real32) :: numerator32(ns),denominator32(ns)
    real(real64) :: phi64,jleft64,jright64,diff64,term64,a64
    real(real64) :: numerator64(ns),denominator64(ns),telescope64(ns)
    type(c_ptr) :: jpflux

    allocate(unknown(nun))
    jpflux=LCMGID(ipflux,'FLUX')
    do g=1,ng
      call LCMLEL(jpflux,g,length_found,type_found)
      if ((length_found /= nun).or.(type_found /= 2)) &
        call fail('INVALID AXIAL FLUX LIST ITEM.')
      call LCMGDL(jpflux,g,unknown)
      if (any(.not.ieee_is_finite(unknown))) &
        call fail('NON-FINITE AXIAL FLUX UNKNOWN.')

      numerator32=0.0_real32
      denominator32=0.0_real32
      numerator64=0.0_real64
      denominator64=0.0_real64
      do z0=1,nz
        s=map(z0)
        do r0=1,nr
          reg0=(r0-1)*nz+z0
          if (key(reg0) > 0) then
            phi32=unknown(key(reg0))
          else
            phi32=0.0_real32
          endif
          left_index=l4+(r0-1)*(nz+1)+z0
          right_index=left_index+1
          jleft32=unknown(left_index)
          jright32=unknown(right_index)

          ! Explicit binary32 operations reproduce the production ordering
          ! without importing the production implementation.
          diff32=jright32-jleft32
          term32=ar(r0)*diff32
          numerator32(s)=numerator32(s)+term32
          term32=ar(r0)*height(z0)
          term32=term32*phi32
          denominator32(s)=denominator32(s)+term32

          ! Independent binary64 evaluation from the archived binary32 data.
          a64=real(ar(r0),real64)
          phi64=real(phi32,real64)
          jleft64=real(jleft32,real64)
          jright64=real(jright32,real64)
          diff64=jright64-jleft64
          term64=a64*diff64
          numerator64(s)=numerator64(s)+term64
          term64=a64*real(height(z0),real64)
          term64=term64*phi64
          denominator64(s)=denominator64(s)+term64
        enddo
      enddo
      do s=1,ns
        if ((denominator32(s) <= 0.0_real32).or. &
            (denominator64(s) <= 0.0_real64)) &
          call fail('NONPOSITIVE LEAKAGE DENOMINATOR.')
        leak_sp(s,g)=numerator32(s)/denominator32(s)
        leak_dp(s,g)=numerator64(s)/denominator64(s)
      enddo

      ! A second numerator path telescopes every contiguous snapshot run.
      telescope64=0.0_real64
      do r0=1,nr
        first=1
        do while(first <= nz)
          s=map(first)
          last=first
          do
            if (last >= nz) exit
            if (map(last+1) /= s) exit
            last=last+1
          enddo
          left_index=l4+(r0-1)*(nz+1)+first
          right_index=l4+(r0-1)*(nz+1)+last+1
          jleft64=real(unknown(left_index),real64)
          jright64=real(unknown(right_index),real64)
          diff64=jright64-jleft64
          term64=real(ar(r0),real64)*diff64
          telescope64(s)=telescope64(s)+term64
          first=last+1
        enddo
      enddo
      do s=1,ns
        leak_tel(s,g)=telescope64(s)/denominator64(s)
      enddo
    enddo
    deallocate(unknown)
  end subroutine compute_leakage


  subroutine emit_span_sp(method,left,right,max_s,max_g,ties)
    character(len=*), intent(in) :: method
    real(real32), intent(in) :: left(:,:),right(:,:)
    integer, intent(out) :: max_s,max_g,ties
    integer :: s,g
    real(real64) :: value_left,value_right,delta,max_delta

    max_delta=-1.0_real64
    max_s=0
    max_g=0
    ties=0
    do s=1,size(left,1)
      do g=1,size(left,2)
        value_left=real(left(s,g),real64)
        value_right=real(right(s,g),real64)
        delta=abs(value_left-value_right)
        if (delta > max_delta) then
          max_delta=delta
          max_s=s
          max_g=g
          ties=1
        else if (transfer(delta,0_int64) == transfer(max_delta,0_int64)) then
          ties=ties+1
        endif
      enddo
    enddo
    write(6,'(A,1X,A,3(1X,I0))') 'RAWXSM SPAN-MAXLOC',trim(method), &
      max_s,max_g,ties
    write(6,'(A,1X,A,3(1X,ES24.16E3))') 'RAWXSM SPAN-VALUES',trim(method), &
      real(left(max_s,max_g),real64),real(right(max_s,max_g),real64), &
      max_delta
  end subroutine emit_span_sp


  subroutine emit_hotspot(ipflux_a,ipflux_b,s,g,ties,ng,nun,nr,nz, &
      ns,l4,key,map,height,ar,leak_a,leak_b)
    type(c_ptr), intent(in) :: ipflux_a,ipflux_b
    integer, intent(in) :: s,g,ties,ng,nun,nr,nz,ns,l4
    integer, intent(in) :: key(nr*nz),map(nz)
    real(real32), intent(in) :: height(nz),ar(nr)
    real(real32), intent(in) :: leak_a(ns,ng),leak_b(ns,ng)
    real(real32) :: n32(2),d32(2),l32(2)
    real(real64) :: c_low(2),c_high(2),n64(2),rounding(2)
    real(real64) :: delta_low,delta_high,delta_n

    call verify_canonical_leakage(ipflux_a,ng,ns,leak_a,'FLUX A')
    call verify_canonical_leakage(ipflux_b,ng,ns,leak_b,'FLUX B')
    call hotspot_terms(ipflux_a,s,g,nun,nr,nz,l4,key,map,height,ar, &
      n32(1),d32(1),l32(1),c_low(1),c_high(1),n64(1))
    call hotspot_terms(ipflux_b,s,g,nun,nr,nz,l4,key,map,height,ar, &
      n32(2),d32(2),l32(2),c_low(2),c_high(2),n64(2))
    if ((real32_bits(l32(1)) /= real32_bits(leak_a(s,g))).or. &
        (real32_bits(l32(2)) /= real32_bits(leak_b(s,g)))) &
      call fail('HOTSPOT LEAKAGE DOES NOT REPRODUCE SP32 FIELD.')

    rounding=n64-real(n32,real64)
    delta_low=c_low(2)-c_low(1)
    delta_high=c_high(2)-c_high(1)
    delta_n=n64(2)-n64(1)
    write(6,'(A,3(1X,I0))') 'RAWXSM HOTSPOT FIRST-PLANE/GROUP/TIES', &
      s,g,ties
    write(6,'(A)') 'RAWXSM HOTSPOT CANONICAL-SP32 BITWISE PASS'
    call emit_hotspot_state('A',c_low(1),c_high(1),n64(1), &
      n32(1),d32(1),l32(1),rounding(1))
    call emit_hotspot_state('B',c_low(2),c_high(2),n64(2), &
      n32(2),d32(2),l32(2),rounding(2))
    write(6,'(A,3(1X,ES24.16E3))') &
      'RAWXSM HOTSPOT DELTA FACE-CONTRIB64',delta_low,delta_high,delta_n
    write(6,'(A,3(1X,ES24.16E3))') &
      'RAWXSM HOTSPOT DELTA CELLWISE-SP32', &
      real(n32(2),real64)-real(n32(1),real64), &
      real(d32(2),real64)-real(d32(1),real64), &
      real(l32(2),real64)-real(l32(1),real64)
    write(6,'(A,3(1X,ES24.16E3))') &
      'RAWXSM HOTSPOT RELATIVE-DELTA CELLWISE-SP32', &
      (real(n32(2),real64)-real(n32(1),real64))/real(n32(1),real64), &
      (real(d32(2),real64)-real(d32(1),real64))/real(d32(1),real64), &
      (real(l32(2),real64)-real(l32(1),real64))/real(l32(1),real64)
    if (abs(delta_high) > abs(delta_low)) then
      write(6,'(A)') 'RAWXSM HOTSPOT NUMERATOR-CHANGE HIGH-Z-FACE-DOMINANT'
    else if (abs(delta_low) > abs(delta_high)) then
      write(6,'(A)') 'RAWXSM HOTSPOT NUMERATOR-CHANGE LOW-Z-FACE-DOMINANT'
    else
      write(6,'(A)') 'RAWXSM HOTSPOT NUMERATOR-CHANGE EQUAL-FACE-MAGNITUDE'
    endif
    write(6,'(A)') 'RAWXSM HOTSPOT COMPLETE'
  end subroutine emit_hotspot


  subroutine emit_hotspot_state(label,c_low,c_high,n64,n32,d32,l32,roundoff)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: c_low,c_high,n64,roundoff
    real(real32), intent(in) :: n32,d32,l32

    write(6,'(A,1X,A,3(1X,ES24.16E3))') &
      'RAWXSM HOTSPOT STATE',trim(label),c_low,c_high,n64
    write(6,'(A,1X,A,3(1X,ES24.16E3))') &
      'RAWXSM HOTSPOT CELLWISE-SP32',trim(label),real(n32,real64), &
      real(d32,real64),real(l32,real64)
    write(6,'(A,1X,A,1X,ES24.16E3)') &
      'RAWXSM HOTSPOT TELESCOPE-MINUS-SP32',trim(label),roundoff
  end subroutine emit_hotspot_state


  subroutine verify_canonical_leakage(ipflux,ng,ns,leak,owner)
    type(c_ptr), intent(in) :: ipflux
    integer, intent(in) :: ng,ns
    real(real32), intent(in) :: leak(ns,ng)
    character(len=*), intent(in) :: owner
    integer :: g,s,index0
    real(real64), allocatable :: canonical(:)

    allocate(canonical(ng*ns))
    call require_record(ipflux,'SPOT-X-L',ng*ns,4,owner)
    call LCMGET(ipflux,'SPOT-X-L',canonical)
    do s=1,ns
      do g=1,ng
        index0=(s-1)*ng+g
        if (transfer(canonical(index0),0_int64) /= &
            transfer(real(leak(s,g),real64),0_int64)) &
          call fail(trim(owner)//' CANONICAL LEAKAGE BITS DIFFER.')
      enddo
    enddo
    deallocate(canonical)
  end subroutine verify_canonical_leakage


  subroutine hotspot_terms(ipflux,s,g,nun,nr,nz,l4,key,map,height,ar, &
      n32,d32,l32,c_low,c_high,n64)
    type(c_ptr), intent(in) :: ipflux
    integer, intent(in) :: s,g,nun,nr,nz,l4
    integer, intent(in) :: key(nr*nz),map(nz)
    real(real32), intent(in) :: height(nz),ar(nr)
    real(real32), intent(out) :: n32,d32,l32
    real(real64), intent(out) :: c_low,c_high,n64
    integer :: r0,z0,reg0,left_index,right_index,first,last,run_s
    integer :: length_found,type_found
    real(real32), allocatable :: unknown(:)
    real(real32) :: phi32,diff32,term32
    type(c_ptr) :: jpflux

    allocate(unknown(nun))
    jpflux=LCMGID(ipflux,'FLUX')
    call LCMLEL(jpflux,g,length_found,type_found)
    if ((length_found /= nun).or.(type_found /= 2)) &
      call fail('INVALID HOTSPOT AXIAL FLUX ITEM.')
    call LCMGDL(jpflux,g,unknown)
    if (any(.not.ieee_is_finite(unknown))) &
      call fail('NON-FINITE HOTSPOT AXIAL FIELD.')

    n32=0.0_real32
    d32=0.0_real32
    do z0=1,nz
      if (map(z0) /= s) cycle
      do r0=1,nr
        reg0=(r0-1)*nz+z0
        if (key(reg0) > 0) then
          phi32=unknown(key(reg0))
        else
          phi32=0.0_real32
        endif
        left_index=l4+(r0-1)*(nz+1)+z0
        right_index=left_index+1
        diff32=unknown(right_index)-unknown(left_index)
        term32=ar(r0)*diff32
        n32=n32+term32
        term32=ar(r0)*height(z0)
        term32=term32*phi32
        d32=d32+term32
      enddo
    enddo
    if (d32 <= 0.0_real32) call fail('NONPOSITIVE HOTSPOT DENOMINATOR.')
    l32=n32/d32

    ! Face contributions retain the common signed +z current convention:
    ! C_LOW=-sum(A*J_low), C_HIGH=+sum(A*J_high), N=C_LOW+C_HIGH.
    c_low=0.0_real64
    c_high=0.0_real64
    do r0=1,nr
      first=1
      do while(first <= nz)
        run_s=map(first)
        last=first
        do
          if (last >= nz) exit
          if (map(last+1) /= run_s) exit
          last=last+1
        enddo
        if (run_s == s) then
          left_index=l4+(r0-1)*(nz+1)+first
          right_index=l4+(r0-1)*(nz+1)+last+1
          c_low=c_low-real(ar(r0),real64)* &
            real(unknown(left_index),real64)
          c_high=c_high+real(ar(r0),real64)* &
            real(unknown(right_index),real64)
        endif
        first=last+1
      enddo
    enddo
    n64=c_low+c_high
    deallocate(unknown)
  end subroutine hotspot_terms


  pure elemental integer(int32) function real32_bits(value)
    real(real32), intent(in) :: value

    real32_bits=transfer(value,real32_bits)
  end function real32_bits


  subroutine emit_span_dp(method,left,right)
    character(len=*), intent(in) :: method
    real(real64), intent(in) :: left(:,:),right(:,:)
    integer :: s,g,max_s,max_g,ties
    real(real64) :: delta,max_delta

    max_delta=-1.0_real64
    max_s=0
    max_g=0
    ties=0
    do s=1,size(left,1)
      do g=1,size(left,2)
        delta=abs(left(s,g)-right(s,g))
        if (delta > max_delta) then
          max_delta=delta
          max_s=s
          max_g=g
          ties=1
        else if (transfer(delta,0_int64) == transfer(max_delta,0_int64)) then
          ties=ties+1
        endif
      enddo
    enddo
    write(6,'(A,1X,A,3(1X,I0))') 'RAWXSM SPAN-MAXLOC',trim(method), &
      max_s,max_g,ties
    write(6,'(A,1X,A,3(1X,ES24.16E3))') 'RAWXSM SPAN-VALUES',trim(method), &
      left(max_s,max_g),right(max_s,max_g),max_delta
  end subroutine emit_span_dp


  subroutine require_record(ip,name,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: ip
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: expected_length,expected_type
    integer :: length_found,type_found
    character(len=256) :: message

    call LCMLEN(ip,name,length_found,type_found)
    if ((length_found /= expected_length).or. &
        (type_found /= expected_type)) then
      write(message,'(A,1X,A,1X,A,1X,I0,A,I0,A,I0,A,I0)') &
        'INVALID',trim(owner),trim(name),length_found,'/',type_found, &
        '; EXPECTED ',expected_length,'/',expected_type
      call fail(trim(message))
    endif
  end subroutine require_record


  subroutine fail(message)
    character(len=*), intent(in) :: message
    write(0,'(A,1X,A)') 'RAWXSM ERROR:',trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_leak_span
