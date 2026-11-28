program raw_xsm_feedback
  ! Independent, read-only localization of the x7/x8/x9 SPOT feedback.
  !
  ! The executable links only Ganlib.  It opens three frozen one-item BACKUP
  ! archives read-only, reproduces the exact SPOCONV scalar-flux formulas,
  ! and writes a complete signed decomposition.  No transport solve, fitted
  ! coefficient, relaxation factor, numerical threshold, or XSM mutation is
  ! used here.
  !
  !   raw_xsm_feedback STATE7.xsm STATE8.xsm STATE9.xsm OUTDIR
  !
  ! In the direct map, phi9 was obtained with L8 as its leakage input.  The
  ! lagged signed diagnostic therefore pairs dL78=L8-L7 with
  ! e89=phi9-scale89*phi8.  The tabulated dL89=L9-L8 would only be the
  ! leakage input to a hypothetical, deliberately unexecuted x10 step; it
  ! must not be used to explain e89.  This is co-localization, not a causal
  ! estimate.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_snapshots=3
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_active_per_plane=8
  character(len=1), parameter :: tab=achar(9)

  type :: snapshot_data
    integer :: nreg=0
    integer :: nunk=0
    integer :: state_t(nstate)=0
    integer :: state_f(nstate)=0
    integer, allocatable :: mat(:)
    integer, allocatable :: key(:)
    real(real32), allocatable :: volume(:)
    real(real64), allocatable :: leak(:)
    real(real64), allocatable :: phi(:,:)
  end type snapshot_data

  type :: completed_state
    integer :: nsnap=0
    integer :: ngroup=0
    integer :: active_cells=0
    real(real64) :: k=0.0_real64
    real(real64) :: stored_rrho=0.0_real64
    real(real64) :: stored_rleak=0.0_real64
    real(real64) :: stored_rphi=0.0_real64
    type(snapshot_data), allocatable :: snap(:)
  end type completed_state

  type :: pair_data
    real(real64) :: rrho=0.0_real64
    real(real64) :: rleak=0.0_real64
    real(real64) :: rphi=0.0_real64
    real(real64) :: scale=0.0_real64
    real(real64) :: dot=0.0_real64
    real(real64) :: nc2=0.0_real64
    real(real64) :: np2=0.0_real64
    real(real64) :: res2=0.0_real64
    real(real64) :: leak_delta=0.0_real64
    real(real64) :: leak_scale=0.0_real64
  end type pair_data

  type :: cell_metric
    real(real64) :: q8=0.0_real64
    real(real64) :: q9=0.0_real64
    real(real64) :: rebound=0.0_real64
    real(real64) :: lag_product=0.0_real64
    real(real64) :: lag_dl2=0.0_real64
    real(real64) :: lag_e2=0.0_real64
    real(real64) :: same_energy=0.0_real64
    real(real64) :: opposite_energy=0.0_real64
    real(real64) :: zero_energy=0.0_real64
  end type cell_metric

  type :: aggregate_data
    integer(int64) :: count=0_int64
    real(real64) :: q8=0.0_real64
    real(real64) :: q9=0.0_real64
    real(real64) :: rebound=0.0_real64
    real(real64) :: lag_product=0.0_real64
    real(real64) :: lag_dl2=0.0_real64
    real(real64) :: lag_e2=0.0_real64
    real(real64) :: same_energy=0.0_real64
    real(real64) :: opposite_energy=0.0_real64
    real(real64) :: zero_energy=0.0_real64
  end type aggregate_data

  character(len=1024) :: path7,path8,path9,outdir
  type(c_ptr) :: root7,root8,root9
  type(completed_state) :: state7,state8,state9
  type(pair_data) :: pair78,pair89
  type(aggregate_data), allocatable :: plane_group(:,:)
  type(aggregate_data), allocatable :: plane_region(:,:)
  type(aggregate_data), allocatable :: group_total(:)
  type(aggregate_data) :: total
  type(cell_metric) :: metric
  integer :: plane,group,region,maxreg,nrows
  integer :: cells_unit,pg_unit,pr_unit,g_unit,ios
  integer :: material
  integer(int64) :: expected_rows
  real(real64) :: volume,phi7,phi8,phi9
  real(real64) :: leak7,leak8,leak9,e78,e89,dl78,dl89
  real(real64) :: rebound_plus,rebound_minus,rebound_delta
  real(real64) :: lag_cosine
  character(len=2048) :: iomsg

  if (command_argument_count() /= 4) then
    call fail('FOUR ARGUMENTS EXPECTED: X7 X8 X9 OUTDIR.')
  endif
  call get_command_argument(1,path7)
  call get_command_argument(2,path8)
  call get_command_argument(3,path9)
  call get_command_argument(4,outdir)
  if ((len_trim(path7) == 0).or.(len_trim(path8) == 0).or. &
      (len_trim(path9) == 0).or.(len_trim(outdir) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')

  call load_completed(trim(path7),root7,state7,'STATE7')
  call load_completed(trim(path8),root8,state8,'STATE8')
  call load_completed(trim(path9),root9,state9,'STATE9')
  call compare_layout(state7,state8,'STATE7/STATE8')
  call compare_layout(state8,state9,'STATE8/STATE9')

  if ((state7%nsnap /= expected_snapshots).or. &
      (state7%ngroup /= expected_groups).or. &
      (state7%active_cells /= &
       expected_snapshots*expected_active_per_plane)) &
    call fail('UNEXPECTED FROZEN VALIDATION DIMENSIONS.')

  call compute_pair(state7,state8,pair78)
  call compute_pair(state8,state9,pair89)
  call require_stored_pair(state8,pair78,'PAIR78')
  call require_stored_pair(state9,pair89,'PAIR89')

  maxreg=0
  do plane=1,state7%nsnap
    maxreg=max(maxreg,state7%snap(plane)%nreg)
  enddo
  allocate(plane_group(state7%nsnap,state7%ngroup))
  allocate(plane_region(state7%nsnap,maxreg))
  allocate(group_total(state7%ngroup))

  call open_table(cells_unit,trim(outdir)//'/cells.tsv',iomsg)
  call open_table(pg_unit,trim(outdir)//'/plane_group.tsv',iomsg)
  call open_table(pr_unit,trim(outdir)//'/plane_region.tsv',iomsg)
  call open_table(g_unit,trim(outdir)//'/group.tsv',iomsg)
  write(cells_unit,'(A)') &
    'plane'//tab//'group'//tab//'region'//tab//'material'//tab// &
    'volume'//tab//'phi7'//tab//'phi8'//tab//'phi9'//tab// &
    'leak7'//tab//'leak8'//tab//'leak9'//tab//'e78'//tab// &
    'e89'//tab//'q8'//tab//'q9'//tab//'rebound'//tab// &
    'dl78'//tab//'dl89'//tab//'lag_product'//tab//'lag_dl2'//tab// &
    'lag_e2'//tab//'same_energy'//tab//'opposite_energy'//tab// &
    'zero_energy'
  write(pg_unit,'(A)') &
    'plane'//tab//'group'//tab//'count'//tab//'q8'//tab//'q9'//tab// &
    'rebound'//tab//'lag_product'//tab//'lag_dl2'//tab//'lag_e2'// &
    tab//'same_energy'//tab//'opposite_energy'//tab//'zero_energy'
  write(pr_unit,'(A)') &
    'plane'//tab//'region'//tab//'material'//tab//'count'//tab// &
    'q8'//tab//'q9'//tab//'rebound'//tab//'lag_product'//tab// &
    'lag_dl2'//tab//'lag_e2'//tab//'same_energy'//tab// &
    'opposite_energy'//tab//'zero_energy'
  write(g_unit,'(A)') &
    'group'//tab//'count'//tab//'q8'//tab//'q9'//tab//'rebound'// &
    tab//'lag_product'//tab//'lag_dl2'//tab//'lag_e2'//tab// &
    'same_energy'//tab//'opposite_energy'//tab//'zero_energy'

  rebound_plus=0.0_real64
  rebound_minus=0.0_real64
  do plane=1,state7%nsnap
    do group=1,state7%ngroup
      leak7=state7%snap(plane)%leak(group)
      leak8=state8%snap(plane)%leak(group)
      leak9=state9%snap(plane)%leak(group)
      dl78=leak8-leak7
      dl89=leak9-leak8
      do region=1,state7%snap(plane)%nreg
        material=state7%snap(plane)%mat(region)
        if (material <= 0) cycle
        volume=real(state7%snap(plane)%volume(region),real64)
        phi7=state7%snap(plane)%phi(region,group)
        phi8=state8%snap(plane)%phi(region,group)
        phi9=state9%snap(plane)%phi(region,group)
        e78=phi8-pair78%scale*phi7
        e89=phi9-pair89%scale*phi8
        call form_metric(volume,e78,e89,dl78,pair78,pair89,metric)
        call write_cell(cells_unit,plane,group,region,material, &
          volume,phi7,phi8,phi9,leak7,leak8,leak9,e78,e89, &
          dl78,dl89,metric)
        call add_metric(plane_group(plane,group),metric)
        call add_metric(plane_region(plane,region),metric)
        call add_metric(group_total(group),metric)
        call add_metric(total,metric)
        if (metric%rebound > 0.0_real64) then
          rebound_plus=rebound_plus+metric%rebound
        else if (metric%rebound < 0.0_real64) then
          rebound_minus=rebound_minus+metric%rebound
        endif
      enddo
    enddo
  enddo
  close(cells_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE cells.tsv.')

  do plane=1,state7%nsnap
    do group=1,state7%ngroup
      call write_aggregate2(pg_unit,plane,group, &
        plane_group(plane,group))
    enddo
  enddo
  close(pg_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE plane_group.tsv.')

  do plane=1,state7%nsnap
    do region=1,state7%snap(plane)%nreg
      material=state7%snap(plane)%mat(region)
      if (material <= 0) cycle
      call write_aggregate3(pr_unit,plane,region,material, &
        plane_region(plane,region))
    enddo
  enddo
  close(pr_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE plane_region.tsv.')

  do group=1,state7%ngroup
    call write_aggregate1(g_unit,group,group_total(group))
  enddo
  close(g_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE group.tsv.')

  expected_rows=int(state7%active_cells,int64)* &
    int(state7%ngroup,int64)
  if (total%count /= expected_rows) &
    call fail('CELL TABLE ROW COUNT DOES NOT CLOSE.')
  if (expected_rows > int(huge(nrows),int64)) &
    call fail('CELL TABLE ROW COUNT OVERFLOW.')
  nrows=int(expected_rows)
  rebound_delta=total%q9-total%q8
  if ((total%lag_dl2 <= 0.0_real64).or. &
      (total%lag_e2 <= 0.0_real64)) &
    call fail('NONPOSITIVE LAGGED ALIGNMENT NORM.')
  lag_cosine=total%lag_product/ &
    sqrt(total%lag_dl2*total%lag_e2)
  if (.not.ieee_is_finite(lag_cosine)) &
    call fail('NON-FINITE LAGGED ALIGNMENT COSINE.')

  write(6,'(A,4(1X,I0))') 'RAWFEEDBACK DIMS',state7%nsnap, &
    state7%ngroup,expected_active_per_plane,nrows
  write(6,'(A,3(1X,ES25.17E3))') 'RAWFEEDBACK K', &
    state7%k,state8%k,state9%k
  call write_pair('RAWFEEDBACK PAIR78',pair78)
  call write_pair('RAWFEEDBACK PAIR89',pair89)
  write(6,'(A,5(1X,ES25.17E3))') 'RAWFEEDBACK REBOUND', &
    total%q8,total%q9,rebound_delta,rebound_plus,rebound_minus
  write(6,'(A,7(1X,ES25.17E3))') 'RAWFEEDBACK LAG78-89', &
    total%lag_product,total%lag_dl2,total%lag_e2,lag_cosine, &
    total%same_energy,total%opposite_energy,total%zero_energy
  write(6,'(A)') 'RAWFEEDBACK COMPLETE'

  call LCMCL(root9,1)
  call LCMCL(root8,1)
  call LCMCL(root7,1)
  deallocate(group_total,plane_region,plane_group)

contains

  subroutine load_completed(path,root,data,owner)
    character(len=*), intent(in) :: path,owner
    type(c_ptr), intent(out) :: root
    type(completed_state), intent(out) :: data
    type(c_ptr) :: outer_list,archive,tracks,fluxes
    type(c_ptr) :: track,flux,flux_list
    integer :: length_found,type_found,plane0,group0,region0
    integer :: active0
    real(real32), allocatable :: work_r(:),unknown(:)
    character(len=12) :: signature
    character(len=80) :: local_owner

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,owner)
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') &
      call fail(trim(owner)//' OUTER L_ARCHIVE EXPECTED.')
    call require_record(root,'SNAP',1,10,owner)
    outer_list=LCMGID(root,'SNAP')
    call LCMLEL(outer_list,1,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail(trim(owner)//' SNAP ITEM IS NOT A DIRECTORY.')
    archive=LCMGIL(outer_list,1)
    call require_record(archive,'SIGNATURE',3,3,owner)
    call LCMGTC(archive,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') &
      call fail(trim(owner)//' COMPLETED L_ARCHIVE EXPECTED.')
    call require_record(archive,'LISTDIM',1,1,owner)
    call LCMGET(archive,'LISTDIM',data%nsnap)
    if (data%nsnap /= expected_snapshots) &
      call fail(trim(owner)//' THREE SNAPSHOTS EXPECTED.')
    call require_record(archive,'TRACK',data%nsnap,10,owner)
    call require_record(archive,'FLUX',data%nsnap,10,owner)
    call require_record(archive,'SPOT-ITER-K',1,4,owner)
    call require_record(archive,'SPOT-R-RHO',1,4,owner)
    call require_record(archive,'SPOT-R-LEAK',1,4,owner)
    call require_record(archive,'SPOT-R-PHI',1,4,owner)
    call LCMGET(archive,'SPOT-ITER-K',data%k)
    call LCMGET(archive,'SPOT-R-RHO',data%stored_rrho)
    call LCMGET(archive,'SPOT-R-LEAK',data%stored_rleak)
    call LCMGET(archive,'SPOT-R-PHI',data%stored_rphi)
    if ((.not.ieee_is_finite(data%k)).or.(data%k <= 0.0_real64).or. &
        (.not.ieee_is_finite(data%stored_rrho)).or. &
        (.not.ieee_is_finite(data%stored_rleak)).or. &
        (.not.ieee_is_finite(data%stored_rphi)).or. &
        (data%stored_rrho < 0.0_real64).or. &
        (data%stored_rleak < 0.0_real64).or. &
        (data%stored_rphi < 0.0_real64)) &
      call fail(trim(owner)//' INVALID STORED SCALAR.')

    allocate(data%snap(data%nsnap))
    tracks=LCMGID(archive,'TRACK')
    fluxes=LCMGID(archive,'FLUX')
    data%active_cells=0
    data%ngroup=0
    do plane0=1,data%nsnap
      write(local_owner,'(A,1X,I0)') trim(owner)//' PLANE',plane0
      call require_directory_item(tracks,plane0,trim(local_owner)// &
        ' TRACK')
      call require_directory_item(fluxes,plane0,trim(local_owner)// &
        ' FLUX')
      track=LCMGIL(tracks,plane0)
      flux=LCMGIL(fluxes,plane0)
      call require_record(track,'SIGNATURE',3,3,local_owner)
      call LCMGTC(track,'SIGNATURE',12,signature)
      if (signature /= 'L_TRACK') &
        call fail(trim(local_owner)//' L_TRACK EXPECTED.')
      call require_record(flux,'SIGNATURE',3,3,local_owner)
      call LCMGTC(flux,'SIGNATURE',12,signature)
      if (signature /= 'L_FLUX') &
        call fail(trim(local_owner)//' L_FLUX EXPECTED.')
      call require_record(track,'STATE-VECTOR',nstate,1,local_owner)
      call require_record(flux,'STATE-VECTOR',nstate,1,local_owner)
      call LCMGET(track,'STATE-VECTOR',data%snap(plane0)%state_t)
      call LCMGET(flux,'STATE-VECTOR',data%snap(plane0)%state_f)
      data%snap(plane0)%nreg=data%snap(plane0)%state_t(1)
      data%snap(plane0)%nunk=data%snap(plane0)%state_t(2)
      if ((data%snap(plane0)%nreg <= 0).or. &
          (data%snap(plane0)%nunk <= 0).or. &
          (data%snap(plane0)%state_f(1) /= expected_groups).or. &
          (data%snap(plane0)%state_f(2) /= &
           data%snap(plane0)%nunk)) &
        call fail(trim(local_owner)//' INCONSISTENT DIMENSIONS.')
      if (data%ngroup == 0) then
        data%ngroup=data%snap(plane0)%state_f(1)
      else if (data%ngroup /= data%snap(plane0)%state_f(1)) then
        call fail(trim(owner)//' GROUP COUNT CHANGED BY PLANE.')
      endif

      allocate(data%snap(plane0)%mat(data%snap(plane0)%nreg))
      allocate(data%snap(plane0)%key(data%snap(plane0)%nreg))
      allocate(data%snap(plane0)%volume(data%snap(plane0)%nreg))
      allocate(data%snap(plane0)%leak(data%ngroup))
      allocate(data%snap(plane0)%phi(data%snap(plane0)%nreg, &
        data%ngroup))
      call require_record(track,'MATCOD',data%snap(plane0)%nreg,1, &
        local_owner)
      call require_record(track,'KEYFLX',data%snap(plane0)%nreg,1, &
        local_owner)
      call require_record(track,'VOLUME',data%snap(plane0)%nreg,2, &
        local_owner)
      call require_record(flux,'SPOT-LEAK1D',data%ngroup,2, &
        local_owner)
      call require_record(flux,'FLUX',data%ngroup,10,local_owner)
      call LCMGET(track,'MATCOD',data%snap(plane0)%mat)
      call LCMGET(track,'KEYFLX',data%snap(plane0)%key)
      call LCMGET(track,'VOLUME',data%snap(plane0)%volume)
      allocate(work_r(data%ngroup))
      call LCMGET(flux,'SPOT-LEAK1D',work_r)
      data%snap(plane0)%leak=real(work_r,real64)
      deallocate(work_r)
      if (any(.not.ieee_is_finite(data%snap(plane0)%volume)).or. &
          any(.not.ieee_is_finite(data%snap(plane0)%leak))) &
        call fail(trim(local_owner)//' NON-FINITE VOLUME OR LEAKAGE.')
      active0=0
      do region0=1,data%snap(plane0)%nreg
        if (data%snap(plane0)%mat(region0) <= 0) cycle
        if ((data%snap(plane0)%key(region0) <= 0).or. &
            (data%snap(plane0)%key(region0) > &
             data%snap(plane0)%nunk).or. &
            (data%snap(plane0)%volume(region0) <= 0.0_real32)) &
          call fail(trim(local_owner)//' INVALID ACTIVE RADIAL CELL.')
        active0=active0+1
      enddo
      if (active0 /= expected_active_per_plane) &
        call fail(trim(local_owner)//' ACTIVE RADIAL COUNT IS NOT EIGHT.')
      data%active_cells=data%active_cells+active0

      allocate(unknown(data%snap(plane0)%nunk))
      data%snap(plane0)%phi=0.0_real64
      flux_list=LCMGID(flux,'FLUX')
      do group0=1,data%ngroup
        call require_list_item(flux_list,group0, &
          data%snap(plane0)%nunk,2,local_owner)
        call LCMGDL(flux_list,group0,unknown)
        if (any(.not.ieee_is_finite(unknown))) &
          call fail(trim(local_owner)//' NON-FINITE FLUX UNKNOWN.')
        do region0=1,data%snap(plane0)%nreg
          if (data%snap(plane0)%mat(region0) <= 0) cycle
          data%snap(plane0)%phi(region0,group0)= &
            real(unknown(data%snap(plane0)%key(region0)),real64)
        enddo
      enddo
      deallocate(unknown)
    enddo
  end subroutine load_completed


  subroutine compare_layout(left,right,owner)
    type(completed_state), intent(in) :: left,right
    character(len=*), intent(in) :: owner
    integer :: plane0

    if ((left%nsnap /= right%nsnap).or. &
        (left%ngroup /= right%ngroup).or. &
        (left%active_cells /= right%active_cells)) &
      call fail(trim(owner)//' GLOBAL LAYOUT CHANGED.')
    do plane0=1,left%nsnap
      if ((left%snap(plane0)%nreg /= right%snap(plane0)%nreg).or. &
          (left%snap(plane0)%nunk /= right%snap(plane0)%nunk).or. &
          any(left%snap(plane0)%state_t /= &
              right%snap(plane0)%state_t).or. &
          (left%snap(plane0)%state_f(1) /= &
           right%snap(plane0)%state_f(1)).or. &
          (left%snap(plane0)%state_f(2) /= &
           right%snap(plane0)%state_f(2)).or. &
          any(left%snap(plane0)%mat /= right%snap(plane0)%mat).or. &
          any(left%snap(plane0)%key /= right%snap(plane0)%key).or. &
          any(left%snap(plane0)%volume /= &
              right%snap(plane0)%volume)) &
        call fail(trim(owner)//' SNAPSHOT GEOMETRY CHANGED.')
    enddo
  end subroutine compare_layout


  subroutine compute_pair(previous,current,pair)
    type(completed_state), intent(in) :: previous,current
    type(pair_data), intent(out) :: pair
    integer :: plane0,group0,region0
    real(real64) :: value_c,value_p,weight
    real(real64) :: leak_scale_c,leak_scale_p

    pair=pair_data()
    leak_scale_c=0.0_real64
    leak_scale_p=0.0_real64
    do plane0=1,current%nsnap
      do group0=1,current%ngroup
        pair%leak_delta=max(pair%leak_delta, &
          abs(current%snap(plane0)%leak(group0)- &
              previous%snap(plane0)%leak(group0)))
        leak_scale_c=max(leak_scale_c, &
          abs(current%snap(plane0)%leak(group0)))
        leak_scale_p=max(leak_scale_p, &
          abs(previous%snap(plane0)%leak(group0)))
      enddo
      do group0=1,current%ngroup
        do region0=1,current%snap(plane0)%nreg
          if (current%snap(plane0)%mat(region0) <= 0) cycle
          weight=real(current%snap(plane0)%volume(region0),real64)
          value_c=current%snap(plane0)%phi(region0,group0)
          value_p=previous%snap(plane0)%phi(region0,group0)
          pair%dot=pair%dot+weight*value_c*value_p
          pair%nc2=pair%nc2+weight*value_c*value_c
          pair%np2=pair%np2+weight*value_p*value_p
        enddo
      enddo
    enddo
    if ((.not.ieee_is_finite(pair%dot)).or. &
        (.not.ieee_is_finite(pair%nc2)).or.(pair%nc2 <= 0.0_real64).or. &
        (.not.ieee_is_finite(pair%np2)).or.(pair%np2 <= 0.0_real64)) &
      call fail('INVALID GLOBAL FLUX INNER PRODUCT.')
    pair%scale=pair%dot/pair%np2
    if (.not.ieee_is_finite(pair%scale)) &
      call fail('NON-FINITE GLOBAL FLUX SCALE.')

    do plane0=1,current%nsnap
      do group0=1,current%ngroup
        do region0=1,current%snap(plane0)%nreg
          if (current%snap(plane0)%mat(region0) <= 0) cycle
          weight=real(current%snap(plane0)%volume(region0),real64)
          value_c=current%snap(plane0)%phi(region0,group0)
          value_p=previous%snap(plane0)%phi(region0,group0)
          pair%res2=pair%res2+weight* &
            (value_c-pair%scale*value_p)**2
        enddo
      enddo
    enddo
    if ((.not.ieee_is_finite(pair%res2)).or. &
        (pair%res2 < 0.0_real64)) &
      call fail('INVALID GLOBAL FLUX RESIDUAL NORM.')
    pair%leak_scale=max(leak_scale_c,leak_scale_p)
    if (pair%leak_scale == 0.0_real64) then
      if (pair%leak_delta /= 0.0_real64) &
        call fail('ZERO LEAK SCALE WITH NONZERO DIFFERENCE.')
      pair%rleak=0.0_real64
    else
      pair%rleak=pair%leak_delta/pair%leak_scale
    endif
    pair%rrho=abs(1.0_real64/current%k-1.0_real64/previous%k)
    pair%rphi=sqrt(pair%res2/pair%nc2)
  end subroutine compute_pair


  subroutine require_stored_pair(current,pair,owner)
    type(completed_state), intent(in) :: current
    type(pair_data), intent(in) :: pair
    character(len=*), intent(in) :: owner

    if ((transfer(current%stored_rrho,0_int64) /= &
         transfer(pair%rrho,0_int64)).or. &
        (transfer(current%stored_rleak,0_int64) /= &
         transfer(pair%rleak,0_int64)).or. &
        (transfer(current%stored_rphi,0_int64) /= &
         transfer(pair%rphi,0_int64))) &
      call fail(trim(owner)//' DOES NOT BIT-MATCH STORED SPOCONV VALUES.')
  end subroutine require_stored_pair


  subroutine form_metric(weight,e8,e9,dleak,pair8,pair9,metric0)
    real(real64), intent(in) :: weight,e8,e9,dleak
    type(pair_data), intent(in) :: pair8,pair9
    type(cell_metric), intent(out) :: metric0

    metric0=cell_metric()
    metric0%q8=weight*e8**2/pair8%nc2
    metric0%q9=weight*e9**2/pair9%nc2
    metric0%rebound=metric0%q9-metric0%q8
    metric0%lag_product=weight*dleak*e9
    metric0%lag_dl2=weight*dleak**2
    metric0%lag_e2=weight*e9**2
    if (metric0%lag_product > 0.0_real64) then
      metric0%same_energy=metric0%q9
    else if (metric0%lag_product < 0.0_real64) then
      metric0%opposite_energy=metric0%q9
    else
      metric0%zero_energy=metric0%q9
    endif
  end subroutine form_metric


  subroutine add_metric(total0,metric0)
    type(aggregate_data), intent(inout) :: total0
    type(cell_metric), intent(in) :: metric0

    total0%count=total0%count+1_int64
    total0%q8=total0%q8+metric0%q8
    total0%q9=total0%q9+metric0%q9
    total0%rebound=total0%rebound+metric0%rebound
    total0%lag_product=total0%lag_product+metric0%lag_product
    total0%lag_dl2=total0%lag_dl2+metric0%lag_dl2
    total0%lag_e2=total0%lag_e2+metric0%lag_e2
    total0%same_energy=total0%same_energy+metric0%same_energy
    total0%opposite_energy=total0%opposite_energy+ &
      metric0%opposite_energy
    total0%zero_energy=total0%zero_energy+metric0%zero_energy
  end subroutine add_metric


  subroutine write_cell(unit0,plane0,group0,region0,material0, &
                        volume0,phi70,phi80,phi90,leak70,leak80, &
                        leak90,e780,e890,dl780,dl890,metric0)
    integer, intent(in) :: unit0,plane0,group0,region0,material0
    real(real64), intent(in) :: volume0,phi70,phi80,phi90
    real(real64), intent(in) :: leak70,leak80,leak90,e780,e890
    real(real64), intent(in) :: dl780,dl890
    type(cell_metric), intent(in) :: metric0
    real(real64) :: values(20)
    integer :: index0

    values=[volume0,phi70,phi80,phi90,leak70,leak80,leak90, &
      e780,e890,metric0%q8,metric0%q9,metric0%rebound,dl780, &
      dl890,metric0%lag_product,metric0%lag_dl2,metric0%lag_e2, &
      metric0%same_energy,metric0%opposite_energy, &
      metric0%zero_energy]
    write(unit0,'(I0,A,I0,A,I0,A,I0)',advance='no') &
      plane0,tab,group0,tab,region0,tab,material0
    do index0=1,size(values)
      write(unit0,'(A,ES25.17E3)',advance='no') tab,values(index0)
    enddo
    write(unit0,'()')
  end subroutine write_cell


  subroutine write_aggregate_values(unit0,total0)
    integer, intent(in) :: unit0
    type(aggregate_data), intent(in) :: total0
    real(real64) :: values(9)
    integer :: index0

    values=[total0%q8,total0%q9,total0%rebound, &
      total0%lag_product,total0%lag_dl2,total0%lag_e2, &
      total0%same_energy,total0%opposite_energy,total0%zero_energy]
    write(unit0,'(A,I0)',advance='no') tab,total0%count
    do index0=1,size(values)
      write(unit0,'(A,ES25.17E3)',advance='no') tab,values(index0)
    enddo
    write(unit0,'()')
  end subroutine write_aggregate_values


  subroutine write_aggregate1(unit0,key1,total0)
    integer, intent(in) :: unit0,key1
    type(aggregate_data), intent(in) :: total0

    write(unit0,'(I0)',advance='no') key1
    call write_aggregate_values(unit0,total0)
  end subroutine write_aggregate1


  subroutine write_aggregate2(unit0,key1,key2,total0)
    integer, intent(in) :: unit0,key1,key2
    type(aggregate_data), intent(in) :: total0

    write(unit0,'(I0,A,I0)',advance='no') key1,tab,key2
    call write_aggregate_values(unit0,total0)
  end subroutine write_aggregate2


  subroutine write_aggregate3(unit0,key1,key2,key3,total0)
    integer, intent(in) :: unit0,key1,key2,key3
    type(aggregate_data), intent(in) :: total0

    write(unit0,'(I0,A,I0,A,I0)',advance='no') &
      key1,tab,key2,tab,key3
    call write_aggregate_values(unit0,total0)
  end subroutine write_aggregate3


  subroutine write_pair(label,pair)
    character(len=*), intent(in) :: label
    type(pair_data), intent(in) :: pair

    write(6,'(A,10(1X,ES25.17E3))') trim(label),pair%rrho, &
      pair%rleak,pair%rphi,pair%scale,pair%dot,pair%nc2, &
      pair%np2,pair%res2,pair%leak_delta,pair%leak_scale
  end subroutine write_pair


  subroutine open_table(unit0,path,iomsg0)
    integer, intent(out) :: unit0
    character(len=*), intent(in) :: path
    character(len=*), intent(out) :: iomsg0
    integer :: ios0

    open(newunit=unit0,file=path,status='replace',action='write', &
      form='formatted',iostat=ios0,iomsg=iomsg0)
    if (ios0 /= 0) call fail('CANNOT OPEN '//trim(path)//': '// &
      trim(iomsg0))
  end subroutine open_table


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


  subroutine require_directory_item(list,item,owner)
    type(c_ptr), intent(in) :: list
    integer, intent(in) :: item
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list,item,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail(trim(owner)//' LIST ITEM IS NOT A DIRECTORY.')
  end subroutine require_directory_item


  subroutine require_list_item(list,item,expected_length, &
                               expected_type,owner)
    type(c_ptr), intent(in) :: list
    integer, intent(in) :: item,expected_length,expected_type
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found
    character(len=256) :: message

    call LCMLEL(list,item,length_found,type_found)
    if ((length_found /= expected_length).or. &
        (type_found /= expected_type)) then
      write(message,'(A,1X,A,1X,I0,1X,I0,A,I0,A,I0,A,I0)') &
        'INVALID',trim(owner),item,length_found,'/',type_found, &
        '; EXPECTED ',expected_length,'/',expected_type
      call fail(trim(message))
    endif
  end subroutine require_list_item


  subroutine fail(message)
    character(len=*), intent(in) :: message
    write(0,'(A,1X,A)') 'RAWFEEDBACK ERROR:',trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_feedback
