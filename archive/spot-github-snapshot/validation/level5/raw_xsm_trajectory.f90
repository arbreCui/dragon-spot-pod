program raw_xsm_trajectory
  ! Ganlib-only, read-only reconstruction of every adjacent-state SPOCONV
  ! residual in one ten-item trajectory trace.  This program performs no
  ! classification, transport solve, fitted correction, or XSM mutation.
  !
  !   raw_xsm_trajectory trajectory_trace.xsm OUTDIR
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : error_unit,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_states=10
  integer, parameter :: expected_pairs=9
  integer, parameter :: expected_snapshots=3
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_regions=8
  integer, parameter :: expected_unknowns=14
  integer, parameter :: expected_active_cells=24
  character(len=1), parameter :: tab=achar(9)

  type :: pair_result
    integer :: active_cells=0
    real(real64) :: k_current=0.0_real64
    real(real64) :: k_previous=0.0_real64
    real(real64) :: leak_delta=0.0_real64
    real(real64) :: leak_scale_current=0.0_real64
    real(real64) :: leak_scale_previous=0.0_real64
    real(real64) :: leak_scale=0.0_real64
    real(real64) :: dot_cp=0.0_real64
    real(real64) :: norm_current2=0.0_real64
    real(real64) :: norm_previous2=0.0_real64
    real(real64) :: scale_current=0.0_real64
    real(real64) :: residual2=0.0_real64
    real(real64) :: stored(3)=0.0_real64
    real(real64) :: rebuilt(3)=0.0_real64
  end type pair_result

  character(len=1024) :: trace_path,outdir
  character(len=2048) :: iomsg
  character(len=12) :: signature
  type(c_ptr) :: root,trace,current,previous
  type(pair_result) :: result(expected_pairs)
  integer :: length_found,type_found,pair_index,table_unit,ios

  if (command_argument_count() /= 2) &
    call fail('TWO ARGUMENTS EXPECTED: TRACE OUTDIR.')
  call get_command_argument(1,trace_path)
  call get_command_argument(2,outdir)
  if ((len_trim(trace_path) == 0).or.(len_trim(outdir) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')

  call LCMOP(root,trim(trace_path),2,2,0)
  call require_record(root,'SIGNATURE',3,3,'TRACE ROOT')
  call LCMGTC(root,'SIGNATURE',12,signature)
  if (signature /= 'L_ARCHIVE') &
    call fail('TRACE ROOT IS NOT L_ARCHIVE.')
  call require_record(root,'SNAP',expected_states,10,'TRACE ROOT')
  trace=LCMGID(root,'SNAP')

  do pair_index=1,expected_pairs
    call LCMLEL(trace,pair_index,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail('PREVIOUS TRACE ITEM IS NOT A DIRECTORY.')
    call LCMLEL(trace,pair_index+1,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail('CURRENT TRACE ITEM IS NOT A DIRECTORY.')
    previous=LCMGIL(trace,pair_index)
    current=LCMGIL(trace,pair_index+1)
    call reconstruct_pair(current,previous,result(pair_index))
  enddo
  call LCMCL(root,1)

  open(newunit=table_unit,file=trim(outdir)//'/trajectory_residuals.tsv', &
    status='replace',action='write',form='formatted',iostat=ios,iomsg=iomsg)
  if (ios /= 0) call fail('CANNOT OPEN trajectory_residuals.tsv: '// &
    trim(iomsg))
  call write_header(table_unit)
  do pair_index=1,expected_pairs
    call write_pair_row(table_unit,.false.,pair_index-1,pair_index, &
      result(pair_index))
  enddo
  close(table_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE trajectory_residuals.tsv.')

  write(6,'(A,4(1X,I0))') 'RAWTRAJECTORY DIMS',expected_states, &
    expected_pairs,expected_snapshots,expected_groups
  do pair_index=1,expected_pairs
    call write_pair_row(6,.true.,pair_index-1,pair_index, &
      result(pair_index))
  enddo
  write(6,'(A)') 'RAWTRAJECTORY COMPLETE'

contains

  subroutine reconstruct_pair(current0,previous0,data)
    type(c_ptr), intent(in) :: current0,previous0
    type(pair_result), intent(out) :: data
    integer :: nsnap_c,nsnap_p,isnap,igr,ireg,iunk,nreg,nunk
    integer :: active_cells,snapshot_active_cells
    integer :: state_tc(nstate),state_tp(nstate)
    integer :: state_fc(nstate),state_fp(nstate)
    integer, allocatable :: mat_c(:),mat_p(:),key_c(:),key_p(:)
    real(real32), allocatable :: volume_c(:),volume_p(:)
    real(real32), allocatable :: phi_c(:),phi_p(:)
    real(real32), allocatable :: leak_c(:),leak_p(:)
    real(real64) :: k_c,k_p,r_rho,r_leak,r_phi
    real(real64) :: leak_delta,leak_scale_c,leak_scale_p,leak_scale
    real(real64) :: dot_cp,norm_c2,norm_p2,residual2,scale_c
    real(real64) :: value_c,value_p,weight
    character(len=12) :: signature0
    character(len=40) :: owner_c,owner_p
    type(c_ptr) :: tracks_c,tracks_p,fluxes_c,fluxes_p
    type(c_ptr) :: track_c,track_p,flux_c,flux_p,list_c,list_p

    call require_record(current0,'SIGNATURE',3,3,'CURRENT ARCHIVE')
    call LCMGTC(current0,'SIGNATURE',12,signature0)
    if (signature0 /= 'L_ARCHIVE') &
      call fail('CURRENT TRACE ITEM IS NOT L_ARCHIVE.')
    call require_record(previous0,'SIGNATURE',3,3,'PREVIOUS ARCHIVE')
    call LCMGTC(previous0,'SIGNATURE',12,signature0)
    if (signature0 /= 'L_ARCHIVE') &
      call fail('PREVIOUS TRACE ITEM IS NOT L_ARCHIVE.')
    call require_record(current0,'LISTDIM',1,1,'CURRENT ARCHIVE')
    call require_record(previous0,'LISTDIM',1,1,'PREVIOUS ARCHIVE')
    call LCMGET(current0,'LISTDIM',nsnap_c)
    call LCMGET(previous0,'LISTDIM',nsnap_p)
    if ((nsnap_c /= expected_snapshots).or.(nsnap_p /= nsnap_c)) &
      call fail('EXACTLY THREE MATCHING SNAPSHOTS EXPECTED.')
    call require_record(current0,'TRACK',nsnap_c,10,'CURRENT ARCHIVE')
    call require_record(previous0,'TRACK',nsnap_p,10,'PREVIOUS ARCHIVE')
    call require_record(current0,'FLUX',nsnap_c,10,'CURRENT ARCHIVE')
    call require_record(previous0,'FLUX',nsnap_p,10,'PREVIOUS ARCHIVE')
    call require_record(current0,'SPOT-ITER-K',1,4,'CURRENT ARCHIVE')
    call require_record(previous0,'SPOT-ITER-K',1,4,'PREVIOUS ARCHIVE')
    call require_record(current0,'SPOT-R-RHO',1,4,'CURRENT ARCHIVE')
    call require_record(current0,'SPOT-R-LEAK',1,4,'CURRENT ARCHIVE')
    call require_record(current0,'SPOT-R-PHI',1,4,'CURRENT ARCHIVE')
    call LCMGET(current0,'SPOT-ITER-K',k_c)
    call LCMGET(previous0,'SPOT-ITER-K',k_p)
    call LCMGET(current0,'SPOT-R-RHO',data%stored(1))
    call LCMGET(current0,'SPOT-R-LEAK',data%stored(2))
    call LCMGET(current0,'SPOT-R-PHI',data%stored(3))
    if ((.not.ieee_is_finite(k_c)).or.(k_c <= 0.0_real64).or. &
        (.not.ieee_is_finite(k_p)).or.(k_p <= 0.0_real64)) &
      call fail('POSITIVE FINITE ITERATION K VALUES EXPECTED.')
    if (any(.not.ieee_is_finite(data%stored)).or. &
        any(data%stored < 0.0_real64)) &
      call fail('INVALID STORED SPOCONV RESIDUAL.')

    tracks_c=LCMGID(current0,'TRACK')
    tracks_p=LCMGID(previous0,'TRACK')
    fluxes_c=LCMGID(current0,'FLUX')
    fluxes_p=LCMGID(previous0,'FLUX')
    leak_delta=0.0_real64
    leak_scale_c=0.0_real64
    leak_scale_p=0.0_real64
    dot_cp=0.0_real64
    norm_c2=0.0_real64
    norm_p2=0.0_real64
    active_cells=0

    ! This accumulation order and every binary32-to-binary64 conversion are
    ! intentionally identical to src/SPOCONV.f90.
    do isnap=1,nsnap_c
      write(owner_c,'(A,I0)') 'CURRENT SNAPSHOT ',isnap
      write(owner_p,'(A,I0)') 'PREVIOUS SNAPSHOT ',isnap
      track_c=LCMGIL(tracks_c,isnap)
      track_p=LCMGIL(tracks_p,isnap)
      flux_c=LCMGIL(fluxes_c,isnap)
      flux_p=LCMGIL(fluxes_p,isnap)

      call require_record(track_c,'SIGNATURE',3,3,owner_c)
      call LCMGTC(track_c,'SIGNATURE',12,signature0)
      if (signature0 /= 'L_TRACK') &
        call fail('CURRENT SNAPSHOT TRACK IS NOT L_TRACK.')
      call require_record(track_p,'SIGNATURE',3,3,owner_p)
      call LCMGTC(track_p,'SIGNATURE',12,signature0)
      if (signature0 /= 'L_TRACK') &
        call fail('PREVIOUS SNAPSHOT TRACK IS NOT L_TRACK.')
      call require_record(flux_c,'SIGNATURE',3,3,owner_c)
      call LCMGTC(flux_c,'SIGNATURE',12,signature0)
      if (signature0 /= 'L_FLUX') &
        call fail('CURRENT SNAPSHOT FLUX IS NOT L_FLUX.')
      call require_record(flux_p,'SIGNATURE',3,3,owner_p)
      call LCMGTC(flux_p,'SIGNATURE',12,signature0)
      if (signature0 /= 'L_FLUX') &
        call fail('PREVIOUS SNAPSHOT FLUX IS NOT L_FLUX.')

      call require_record(track_c,'STATE-VECTOR',nstate,1,owner_c)
      call require_record(track_p,'STATE-VECTOR',nstate,1,owner_p)
      call require_record(flux_c,'STATE-VECTOR',nstate,1,owner_c)
      call require_record(flux_p,'STATE-VECTOR',nstate,1,owner_p)
      call LCMGET(track_c,'STATE-VECTOR',state_tc)
      call LCMGET(track_p,'STATE-VECTOR',state_tp)
      call LCMGET(flux_c,'STATE-VECTOR',state_fc)
      call LCMGET(flux_p,'STATE-VECTOR',state_fp)
      nreg=state_tc(1)
      nunk=state_tc(2)
      if ((nreg /= expected_regions).or.(nunk /= expected_unknowns).or. &
          any(state_tc /= state_tp).or. &
          (state_fc(1) /= expected_groups).or. &
          (state_fp(1) /= expected_groups).or. &
          (state_fc(2) /= nunk).or.(state_fp(2) /= nunk)) &
        call fail('INCONSISTENT SNAPSHOT FLUX/TRACK LAYOUT.')

      call require_record(track_c,'MATCOD',nreg,1,owner_c)
      call require_record(track_p,'MATCOD',nreg,1,owner_p)
      call require_record(track_c,'KEYFLX',nreg,1,owner_c)
      call require_record(track_p,'KEYFLX',nreg,1,owner_p)
      call require_record(track_c,'VOLUME',nreg,2,owner_c)
      call require_record(track_p,'VOLUME',nreg,2,owner_p)
      call require_record(flux_c,'FLUX',expected_groups,10,owner_c)
      call require_record(flux_p,'FLUX',expected_groups,10,owner_p)
      call require_record(flux_c,'SPOT-LEAK1D',expected_groups,2,owner_c)
      call require_record(flux_p,'SPOT-LEAK1D',expected_groups,2,owner_p)

      allocate(mat_c(nreg),mat_p(nreg),key_c(nreg),key_p(nreg))
      allocate(volume_c(nreg),volume_p(nreg))
      allocate(phi_c(nunk),phi_p(nunk))
      allocate(leak_c(expected_groups),leak_p(expected_groups))
      call LCMGET(track_c,'MATCOD',mat_c)
      call LCMGET(track_p,'MATCOD',mat_p)
      call LCMGET(track_c,'KEYFLX',key_c)
      call LCMGET(track_p,'KEYFLX',key_p)
      call LCMGET(track_c,'VOLUME',volume_c)
      call LCMGET(track_p,'VOLUME',volume_p)
      call LCMGET(flux_c,'SPOT-LEAK1D',leak_c)
      call LCMGET(flux_p,'SPOT-LEAK1D',leak_p)
      if (any(mat_c /= mat_p).or.any(key_c /= key_p).or. &
          any(volume_c /= volume_p)) &
        call fail('SNAPSHOT GEOMETRY LAYOUT CHANGED.')
      if (any(.not.ieee_is_finite(volume_c)).or. &
          any(.not.ieee_is_finite(leak_c)).or. &
          any(.not.ieee_is_finite(leak_p))) &
        call fail('NON-FINITE VOLUME OR LEAK1D VALUE.')
      snapshot_active_cells=0
      do ireg=1,nreg
        if (mat_c(ireg) <= 0) cycle
        if ((key_c(ireg) <= 0).or.(key_c(ireg) > nunk).or. &
            (volume_c(ireg) <= 0.0_real32)) &
          call fail('INVALID ACTIVE RADIAL CELL.')
        active_cells=active_cells+1
        snapshot_active_cells=snapshot_active_cells+1
      enddo
      if (snapshot_active_cells /= expected_regions) &
        call fail('SNAPSHOT DOES NOT HAVE EXACTLY EIGHT ACTIVE REGIONS.')
      do igr=1,expected_groups
        leak_delta=max(leak_delta, &
          abs(dble(leak_c(igr))-dble(leak_p(igr))))
        leak_scale_c=max(leak_scale_c,abs(dble(leak_c(igr))))
        leak_scale_p=max(leak_scale_p,abs(dble(leak_p(igr))))
      enddo

      list_c=LCMGID(flux_c,'FLUX')
      list_p=LCMGID(flux_p,'FLUX')
      do igr=1,expected_groups
        call require_list_item(list_c,igr,nunk,2,owner_c)
        call require_list_item(list_p,igr,nunk,2,owner_p)
        call LCMGDL(list_c,igr,phi_c)
        call LCMGDL(list_p,igr,phi_p)
        if (any(.not.ieee_is_finite(phi_c)).or. &
            any(.not.ieee_is_finite(phi_p))) &
          call fail('NON-FINITE SNAPSHOT FLUX.')
        do ireg=1,nreg
          if (mat_c(ireg) <= 0) cycle
          iunk=key_c(ireg)
          weight=dble(volume_c(ireg))
          value_c=dble(phi_c(iunk))
          value_p=dble(phi_p(iunk))
          dot_cp=dot_cp+weight*value_c*value_p
          norm_c2=norm_c2+weight*value_c*value_c
          norm_p2=norm_p2+weight*value_p*value_p
        enddo
      enddo
      deallocate(leak_p,leak_c,phi_p,phi_c,volume_p,volume_c)
      deallocate(key_p,key_c,mat_p,mat_c)
    enddo

    if ((active_cells /= expected_active_cells).or. &
        (.not.ieee_is_finite(dot_cp)).or. &
        (.not.ieee_is_finite(norm_c2)).or.(norm_c2 <= 0.0_real64).or. &
        (.not.ieee_is_finite(norm_p2)).or.(norm_p2 <= 0.0_real64)) &
      call fail('INVALID GLOBAL FLUX INNER PRODUCT.')
    scale_c=dot_cp/norm_p2
    if (.not.ieee_is_finite(scale_c)) &
      call fail('NON-FINITE GLOBAL FLUX SCALE.')

    residual2=0.0_real64
    do isnap=1,nsnap_c
      track_c=LCMGIL(tracks_c,isnap)
      flux_c=LCMGIL(fluxes_c,isnap)
      flux_p=LCMGIL(fluxes_p,isnap)
      call LCMGET(track_c,'STATE-VECTOR',state_tc)
      call LCMGET(flux_c,'STATE-VECTOR',state_fc)
      nreg=state_tc(1)
      nunk=state_fc(2)
      allocate(mat_c(nreg),key_c(nreg),volume_c(nreg))
      allocate(phi_c(nunk),phi_p(nunk))
      call LCMGET(track_c,'MATCOD',mat_c)
      call LCMGET(track_c,'KEYFLX',key_c)
      call LCMGET(track_c,'VOLUME',volume_c)
      list_c=LCMGID(flux_c,'FLUX')
      list_p=LCMGID(flux_p,'FLUX')
      do igr=1,expected_groups
        call LCMGDL(list_c,igr,phi_c)
        call LCMGDL(list_p,igr,phi_p)
        do ireg=1,nreg
          if (mat_c(ireg) <= 0) cycle
          iunk=key_c(ireg)
          value_c=dble(phi_c(iunk))
          value_p=dble(phi_p(iunk))
          residual2=residual2+dble(volume_c(ireg))* &
            (value_c-scale_c*value_p)**2
        enddo
      enddo
      deallocate(phi_p,phi_c,volume_c,key_c,mat_c)
    enddo

    leak_scale=max(leak_scale_c,leak_scale_p)
    if (leak_scale == 0.0_real64) then
      if (leak_delta /= 0.0_real64) &
        call fail('ZERO LEAK SCALE WITH NONZERO DIFFERENCE.')
      r_leak=0.0_real64
    else
      r_leak=leak_delta/leak_scale
    endif
    r_rho=abs(1.0_real64/k_c-1.0_real64/k_p)
    if ((.not.ieee_is_finite(residual2)).or. &
        (residual2 < 0.0_real64)) &
      call fail('INVALID GLOBAL FLUX RESIDUAL NORM.')
    r_phi=sqrt(residual2/norm_c2)
    if ((.not.ieee_is_finite(r_rho)).or.(r_rho < 0.0_real64).or. &
        (.not.ieee_is_finite(r_leak)).or.(r_leak < 0.0_real64).or. &
        (.not.ieee_is_finite(r_phi)).or.(r_phi < 0.0_real64)) &
      call fail('NON-FINITE OR NEGATIVE OUTER RESIDUAL.')

    data%active_cells=active_cells
    data%k_current=k_c
    data%k_previous=k_p
    data%leak_delta=leak_delta
    data%leak_scale_current=leak_scale_c
    data%leak_scale_previous=leak_scale_p
    data%leak_scale=leak_scale
    data%dot_cp=dot_cp
    data%norm_current2=norm_c2
    data%norm_previous2=norm_p2
    data%scale_current=scale_c
    data%residual2=residual2
    data%rebuilt=[r_rho,r_leak,r_phi]
    if (any(real64_bits(data%stored) /= real64_bits(data%rebuilt))) &
      call fail('REBUILT RESIDUAL DOES NOT BIT-MATCH STORED SPOCONV VALUE.')
  end subroutine reconstruct_pair


  subroutine write_header(unit0)
    integer, intent(in) :: unit0

    write(unit0,'(A)') &
      'state_from'//tab//'state_to'//tab//'active_cells'//tab// &
      'k_current_decimal'//tab//'k_current_hex'//tab// &
      'k_previous_decimal'//tab//'k_previous_hex'//tab// &
      'leak_delta_decimal'//tab//'leak_delta_hex'//tab// &
      'leak_scale_current_decimal'//tab//'leak_scale_current_hex'//tab// &
      'leak_scale_previous_decimal'//tab//'leak_scale_previous_hex'//tab// &
      'leak_scale_decimal'//tab//'leak_scale_hex'//tab// &
      'dot_cp_decimal'//tab//'dot_cp_hex'//tab// &
      'norm_current2_decimal'//tab//'norm_current2_hex'//tab// &
      'norm_previous2_decimal'//tab//'norm_previous2_hex'//tab// &
      'scale_current_decimal'//tab//'scale_current_hex'//tab// &
      'residual2_decimal'//tab//'residual2_hex'//tab// &
      'stored_r_rho_decimal'//tab//'stored_r_rho_hex'//tab// &
      'rebuilt_r_rho_decimal'//tab//'rebuilt_r_rho_hex'//tab// &
      'stored_r_leak_decimal'//tab//'stored_r_leak_hex'//tab// &
      'rebuilt_r_leak_decimal'//tab//'rebuilt_r_leak_hex'//tab// &
      'stored_r_phi_decimal'//tab//'stored_r_phi_hex'//tab// &
      'rebuilt_r_phi_decimal'//tab//'rebuilt_r_phi_hex'
  end subroutine write_header


  subroutine write_pair_row(unit0,stdout_row,state_from,state_to,data)
    integer, intent(in) :: unit0,state_from,state_to
    logical, intent(in) :: stdout_row
    type(pair_result), intent(in) :: data
    real(real64) :: values(17)
    integer :: index0

    values=[data%k_current,data%k_previous,data%leak_delta, &
      data%leak_scale_current,data%leak_scale_previous, &
      data%leak_scale,data%dot_cp,data%norm_current2, &
      data%norm_previous2,data%scale_current,data%residual2, &
      data%stored(1),data%rebuilt(1),data%stored(2), &
      data%rebuilt(2),data%stored(3),data%rebuilt(3)]
    if (stdout_row) write(unit0,'(A)',advance='no') &
      'RAWTRAJECTORY ROW'//tab
    write(unit0,'(I0,A,I0,A,I0)',advance='no') &
      state_from,tab,state_to,tab,data%active_cells
    do index0=1,size(values)
      write(unit0,'(A,ES25.17E3,A,Z16.16)',advance='no') &
        tab,values(index0),tab,real64_bits(values(index0))
    enddo
    write(unit0,'()')
  end subroutine write_pair_row


  subroutine require_record(ptr,name,length_expected,type_expected,owner)
    type(c_ptr), intent(in) :: ptr
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: length_expected,type_expected
    integer :: length0,type0
    character(len=256) :: message

    call LCMLEN(ptr,name,length0,type0)
    if ((length0 /= length_expected).or.(type0 /= type_expected)) then
      write(message,'(A,1X,A,1X,A,1X,I0,A,I0,A,I0,A,I0)') &
        'INVALID',trim(owner),trim(name),length0,'/',type0, &
        '; EXPECTED ',length_expected,'/',type_expected
      call fail(trim(message))
    endif
  end subroutine require_record


  subroutine require_list_item(list,item,length_expected, &
                               type_expected,owner)
    type(c_ptr), intent(in) :: list
    integer, intent(in) :: item,length_expected,type_expected
    character(len=*), intent(in) :: owner
    integer :: length0,type0
    character(len=256) :: message

    call LCMLEL(list,item,length0,type0)
    if ((length0 /= length_expected).or.(type0 /= type_expected)) then
      write(message,'(A,1X,A,1X,I0,1X,I0,A,I0,A,I0,A,I0)') &
        'INVALID',trim(owner),item,length0,'/',type0, &
        '; EXPECTED ',length_expected,'/',type_expected
      call fail(trim(message))
    endif
  end subroutine require_list_item


  pure elemental integer(int64) function real64_bits(value)
    real(real64), intent(in) :: value

    real64_bits=transfer(value,0_int64)
  end function real64_bits


  subroutine fail(message)
    character(len=*), intent(in) :: message

    write(error_unit,'(A,1X,A)') 'RAWTRAJECTORY ERROR:',trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_trajectory
