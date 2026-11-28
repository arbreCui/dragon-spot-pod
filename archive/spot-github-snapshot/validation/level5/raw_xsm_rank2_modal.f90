program raw_xsm_rank2_modal
  ! Read-only Ganlib export for the frozen-x9 rank-1/rank-2 modal audit.
  !
  ! raw_xsm_rank2_modal TRACK SYS1 AX1 STATE1 SYS2 AX2 STATE2 PREV OUTDIR
  !
  ! The program opens every XSM object read-only.  It calls no Dragon or
  ! SPOT routine and never mutates an LCM/XSM object.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_unknowns=1992
  integer, parameter :: expected_cells=480
  integer, parameter :: expected_radial=8
  integer, parameter :: expected_floors=60
  integer, parameter :: expected_snapshots=3
  integer, parameter :: expected_mixtures=24
  integer, parameter :: expected_anisotropy=3
  integer, parameter :: expected_moments=1440
  integer, parameter :: expected_currents=488
  integer, parameter :: expected_boundary=64
  integer, parameter :: expected_radial_unknowns=14
  character(len=1), parameter :: tab=achar(9)

  type :: track_data
    integer :: state(nstate)=0
    integer, allocatable :: key(:),material(:),snapshot(:)
    real(real32), allocatable :: area(:),dz(:),volume(:)
  end type track_data

  type :: system_data
    integer :: state(nstate)=0
    integer :: expected_rank=0
    integer, allocatable :: nmode(:)
    real(real32), allocatable :: txsc(:,:),s0xsc(:,:,:)
    real(real32), allocatable :: radial(:,:,:),basis(:,:,:),coeff(:,:,:)
    real(real64), allocatable :: sigma(:,:),rec_err(:),ortho(:)
  end type system_data

  type :: axial_data
    integer :: state(nstate)=0
    integer :: nonpositive=0
    real(real32) :: keff=0.0_real32
    real(real32) :: gbal=0.0_real32,gmax=0.0_real32
    real(real32) :: phi_min=0.0_real32,negative_mass=0.0_real32
    real(real32), allocatable :: flux(:,:),source(:,:)
  end type axial_data

  type :: archive_data
    real(real64) :: iter_k=0.0_real64
    real(real64) :: r_rho=0.0_real64,r_leak=0.0_real64
    real(real64) :: r_phi=0.0_real64
    integer, allocatable :: material(:,:),key(:,:)
    real(real32), allocatable :: volume(:,:),phi(:,:,:),leak(:,:)
  end type archive_data

  type :: output_units
    integer :: geometry=0,basis=0,pod_meta=0,system_common=0
    integer :: unknowns=0,archive_cells=0,leakage=0,anchors=0
  end type output_units

  character(len=1024) :: track_path,sys1_path,ax1_path,state1_path
  character(len=1024) :: sys2_path,ax2_path,state2_path,prev_path,outdir
  type(track_data) :: track
  type(system_data) :: sys1,sys2
  type(axial_data) :: ax1,ax2
  type(archive_data) :: state1,state2,previous
  type(output_units) :: outs
  integer(int64) :: rows_geometry,rows_basis,rows_pod,rows_system
  integer(int64) :: rows_unknowns,rows_archive,rows_leakage,rows_anchors

  if (command_argument_count() /= 9) call fail( &
    'NINE ARGUMENTS EXPECTED: TRACK SYS1 AX1 STATE1 SYS2 AX2 STATE2 PREV OUTDIR.')
  call get_command_argument(1,track_path)
  call get_command_argument(2,sys1_path)
  call get_command_argument(3,ax1_path)
  call get_command_argument(4,state1_path)
  call get_command_argument(5,sys2_path)
  call get_command_argument(6,ax2_path)
  call get_command_argument(7,state2_path)
  call get_command_argument(8,prev_path)
  call get_command_argument(9,outdir)
  if ((len_trim(track_path) == 0).or.(len_trim(sys1_path) == 0).or. &
      (len_trim(ax1_path) == 0).or.(len_trim(state1_path) == 0).or. &
      (len_trim(sys2_path) == 0).or.(len_trim(ax2_path) == 0).or. &
      (len_trim(state2_path) == 0).or.(len_trim(prev_path) == 0).or. &
      (len_trim(outdir) == 0)) call fail('EMPTY COMMAND-LINE ARGUMENT.')

  call load_track(trim(track_path),track)
  call load_system(trim(sys1_path),1,track,sys1,'RANK1 SYSTEM')
  call load_system(trim(sys2_path),2,track,sys2,'RANK2 SYSTEM')
  call compare_system_layout(sys1,sys2)
  call load_axial(trim(ax1_path),track,ax1,'RANK1 AXIAL')
  call load_axial(trim(ax2_path),track,ax2,'RANK2 AXIAL')
  call load_archive(trim(state1_path),state1,'RANK1 STATE9')
  call load_archive(trim(state2_path),state2,'RANK2 STATE9')
  call load_archive(trim(prev_path),previous,'PREVIOUS STATE8')
  call compare_archive_layout(previous,state1,'PREVIOUS/RANK1')
  call compare_archive_layout(state1,state2,'RANK1/RANK2')
  if (any(real32_bits(state1%phi) /= real32_bits(state2%phi))) &
    call fail('RANK1/RANK2 COMPLETED RADIAL FLUXES DIFFER.')
  call require_archive_area(previous,track,'PREVIOUS STATE8')
  call require_archive_area(state1,track,'RANK1 STATE9')
  call require_archive_area(state2,track,'RANK2 STATE9')

  call open_outputs(trim(outdir),outs)
  call write_geometry(outs%geometry,track,rows_geometry)
  call write_basis(outs%basis,track,sys1,sys2,rows_basis)
  call write_pod_meta(outs%pod_meta,sys1,sys2,rows_pod)
  call write_system_common(outs%system_common,sys1,sys2,rows_system)
  call write_unknowns(outs%unknowns,ax1,ax2,rows_unknowns)
  call write_archive_cells(outs%archive_cells,previous,state1,state2, &
    rows_archive)
  call write_leakage(outs%leakage,previous,state1,state2,rows_leakage)
  call write_anchors(outs%anchors,previous,state1,state2,ax1,ax2, &
    rows_anchors)
  call close_outputs(outs)

  if (rows_geometry /= 480_int64) call fail('GEOMETRY ROW CENSUS FAILED.')
  if (rows_basis /= 2960_int64) call fail('BASIS ROW CENSUS FAILED.')
  if (rows_pod /= 370_int64) call fail('POD META ROW CENSUS FAILED.')
  if (rows_system /= 45880_int64) call fail('SYSTEM ROW CENSUS FAILED.')
  if (rows_unknowns /= 737040_int64) call fail('UNKNOWN ROW CENSUS FAILED.')
  if (rows_archive /= 8880_int64) call fail('ARCHIVE ROW CENSUS FAILED.')
  if (rows_leakage /= 1110_int64) call fail('LEAKAGE ROW CENSUS FAILED.')
  if (rows_anchors /= 21_int64) call fail('ANCHOR ROW CENSUS FAILED.')
  write(6,'(A,8(1X,I0))') 'RAWRANK2MODAL ROWS',rows_geometry, &
    rows_basis,rows_pod,rows_system,rows_unknowns,rows_archive, &
    rows_leakage,rows_anchors
  write(6,'(A)') 'RAWRANK2MODAL COMPLETE'

contains

  subroutine open_outputs(path,units)
    character(len=*), intent(in) :: path
    type(output_units), intent(out) :: units

    call open_table(units%geometry,path//'/geometry.tsv')
    call open_table(units%basis,path//'/basis.tsv')
    call open_table(units%pod_meta,path//'/pod_meta.tsv')
    call open_table(units%system_common,path//'/system_common.tsv')
    call open_table(units%unknowns,path//'/unknowns.tsv')
    call open_table(units%archive_cells,path//'/archive_cells.tsv')
    call open_table(units%leakage,path//'/leakage.tsv')
    call open_table(units%anchors,path//'/anchors.tsv')
  end subroutine open_outputs


  subroutine close_outputs(units)
    type(output_units), intent(inout) :: units

    call close_table(units%geometry,'geometry.tsv')
    call close_table(units%basis,'basis.tsv')
    call close_table(units%pod_meta,'pod_meta.tsv')
    call close_table(units%system_common,'system_common.tsv')
    call close_table(units%unknowns,'unknowns.tsv')
    call close_table(units%archive_cells,'archive_cells.tsv')
    call close_table(units%leakage,'leakage.tsv')
    call close_table(units%anchors,'anchors.tsv')
  end subroutine close_outputs


  subroutine write_geometry(unit0,data,rows)
    integer, intent(in) :: unit0
    type(track_data), intent(in) :: data
    integer(int64), intent(out) :: rows
    integer :: region,radial,floor

    write(unit0,'(A)') 'region'//tab//'radial'//tab//'floor'//tab// &
      'key'//tab//'material'//tab//'snapshot'//tab//'area'//tab// &
      'dz'//tab//'volume'
    rows=0_int64
    do region=1,expected_cells
      radial=(region-1)/expected_floors+1
      floor=mod(region-1,expected_floors)+1
      write(unit0,'(6(I0,A),2(ES25.17E3,A),ES25.17E3)') &
        region,tab,radial,tab,floor,tab,data%key(region),tab, &
        data%material(region),tab,data%snapshot(floor),tab, &
        real(data%area(radial),real64),tab, &
        real(data%dz(floor),real64),tab,real(data%volume(region),real64)
      rows=rows+1_int64
    enddo
  end subroutine write_geometry


  subroutine write_basis(unit0,track,rank1,rank2,rows)
    integer, intent(in) :: unit0
    type(track_data), intent(in) :: track
    type(system_data), intent(in) :: rank1,rank2
    integer(int64), intent(out) :: rows
    integer :: g,r

    write(unit0,'(A)') 'group'//tab//'region'//tab//'area'//tab// &
      'b1_rank1'//tab//'b1_rank2'//tab//'b2_rank2'
    rows=0_int64
    do g=1,expected_groups
      do r=1,expected_radial
        write(unit0,'(2(I0,A),3(ES25.17E3,A),ES25.17E3)') &
          g,tab,r,tab,real(track%area(r),real64),tab, &
          real(rank1%basis(r,1,g),real64),tab, &
          real(rank2%basis(r,1,g),real64),tab, &
          real(rank2%basis(r,2,g),real64)
        rows=rows+1_int64
      enddo
    enddo
  end subroutine write_basis


  subroutine write_pod_meta(unit0,rank1,rank2,rows)
    integer, intent(in) :: unit0
    type(system_data), intent(in) :: rank1,rank2
    integer(int64), intent(out) :: rows
    integer :: g,s,a

    write(unit0,'(A)') 'group'//tab//'nmode_rank1'//tab// &
      'nmode_rank2'//tab//'coeff_rank1_1'//tab//'coeff_rank1_2'//tab// &
      'coeff_rank1_3'//tab//'coeff_rank2_1_1'//tab// &
      'coeff_rank2_1_2'//tab//'coeff_rank2_1_3'//tab// &
      'coeff_rank2_2_1'//tab//'coeff_rank2_2_2'//tab// &
      'coeff_rank2_2_3'//tab//'sigma_rank1_1'//tab// &
      'sigma_rank1_2'//tab//'sigma_rank1_3'//tab// &
      'sigma_rank2_1'//tab//'sigma_rank2_2'//tab//'sigma_rank2_3'//tab// &
      'rec_err_rank1'//tab//'rec_err_rank2'//tab//'ortho_rank1'//tab// &
      'ortho_rank2'
    rows=0_int64
    do g=1,expected_groups
      write(unit0,'(I0,A,I0,A,I0)',advance='no') &
        g,tab,rank1%nmode(g),tab,rank2%nmode(g)
      do s=1,expected_snapshots
        call append_real32(unit0,rank1%coeff(1,s,g))
      enddo
      do a=1,2
        do s=1,expected_snapshots
          call append_real32(unit0,rank2%coeff(a,s,g))
        enddo
      enddo
      do s=1,expected_snapshots
        call append_real64(unit0,rank1%sigma(s,g))
      enddo
      do s=1,expected_snapshots
        call append_real64(unit0,rank2%sigma(s,g))
      enddo
      call append_real64(unit0,rank1%rec_err(g))
      call append_real64(unit0,rank2%rec_err(g))
      call append_real64(unit0,rank1%ortho(g))
      call append_real64(unit0,rank2%ortho(g))
      write(unit0,'()')
      rows=rows+1_int64
    enddo
  end subroutine write_pod_meta


  subroutine write_system_common(unit0,rank1,rank2,rows)
    integer, intent(in) :: unit0
    type(system_data), intent(in) :: rank1,rank2
    integer(int64), intent(out) :: rows
    integer :: g,m,l,r,s

    write(unit0,'(A)') 'group'//tab//'record'//tab//'index1'//tab// &
      'index2'//tab//'rank1'//tab//'rank2'
    rows=0_int64
    do g=1,expected_groups
      do m=0,expected_mixtures
        call write_system_row(unit0,g,'txsc',m,0,rank1%txsc(m,g), &
          rank2%txsc(m,g))
        rows=rows+1_int64
      enddo
      do m=0,expected_mixtures
        do l=1,expected_anisotropy
          call write_system_row(unit0,g,'s0xsc',m,l, &
            rank1%s0xsc(m,l,g),rank2%s0xsc(m,l,g))
          rows=rows+1_int64
        enddo
      enddo
      do r=1,expected_radial
        do s=1,expected_snapshots
          call write_system_row(unit0,g,'radial',r,s, &
            rank1%radial(r,s,g),rank2%radial(r,s,g))
          rows=rows+1_int64
        enddo
      enddo
    enddo
  end subroutine write_system_common


  subroutine write_system_row(unit0,g,record,index1,index2,left,right)
    integer, intent(in) :: unit0,g,index1,index2
    character(len=*), intent(in) :: record
    real(real32), intent(in) :: left,right

    write(unit0,'(I0,A,A,A,I0,A,I0,A,ES25.17E3,A,ES25.17E3)') &
      g,tab,trim(record),tab,index1,tab,index2,tab, &
      real(left,real64),tab,real(right,real64)
  end subroutine write_system_row


  subroutine write_unknowns(unit0,rank1,rank2,rows)
    integer, intent(in) :: unit0
    type(axial_data), intent(in) :: rank1,rank2
    integer(int64), intent(out) :: rows
    integer :: g,u,local
    character(len=8) :: segment

    write(unit0,'(A)') 'group'//tab//'unknown'//tab//'segment'//tab// &
      'local'//tab//'flux_rank1'//tab//'flux_rank2'//tab// &
      'source_rank1'//tab//'source_rank2'
    rows=0_int64
    do g=1,expected_groups
      do u=1,expected_unknowns
        if (u <= expected_moments) then
          segment='moment'
          local=u
        else if (u <= expected_moments+expected_currents) then
          segment='current'
          local=u-expected_moments
        else
          segment='boundary'
          local=u-expected_moments-expected_currents
        endif
        write(unit0,'(I0,A,I0,A,A,A,I0,A,3(ES25.17E3,A),ES25.17E3)') &
          g,tab,u,tab,trim(segment),tab,local,tab, &
          real(rank1%flux(u,g),real64),tab, &
          real(rank2%flux(u,g),real64),tab, &
          real(rank1%source(u,g),real64),tab, &
          real(rank2%source(u,g),real64)
        rows=rows+1_int64
      enddo
    enddo
  end subroutine write_unknowns


  subroutine write_archive_cells(unit0,prev,rank1,rank2,rows)
    integer, intent(in) :: unit0
    type(archive_data), intent(in) :: prev,rank1,rank2
    integer(int64), intent(out) :: rows
    integer :: s,g,r

    write(unit0,'(A)') 'snapshot'//tab//'group'//tab//'region'//tab// &
      'volume'//tab//'previous_phi'//tab//'rank1_phi'//tab//'rank2_phi'
    rows=0_int64
    do s=1,expected_snapshots
      do g=1,expected_groups
        do r=1,expected_radial
          write(unit0,'(3(I0,A),3(ES25.17E3,A),ES25.17E3)') &
            s,tab,g,tab,r,tab,real(prev%volume(r,s),real64),tab, &
            real(prev%phi(r,g,s),real64),tab, &
            real(rank1%phi(r,g,s),real64),tab, &
            real(rank2%phi(r,g,s),real64)
          rows=rows+1_int64
        enddo
      enddo
    enddo
  end subroutine write_archive_cells


  subroutine write_leakage(unit0,prev,rank1,rank2,rows)
    integer, intent(in) :: unit0
    type(archive_data), intent(in) :: prev,rank1,rank2
    integer(int64), intent(out) :: rows
    integer :: s,g

    write(unit0,'(A)') 'snapshot'//tab//'group'//tab//'previous'//tab// &
      'rank1'//tab//'rank2'
    rows=0_int64
    do s=1,expected_snapshots
      do g=1,expected_groups
        write(unit0,'(2(I0,A),2(ES25.17E3,A),ES25.17E3)') &
          s,tab,g,tab,real(prev%leak(s,g),real64),tab, &
          real(rank1%leak(s,g),real64),tab, &
          real(rank2%leak(s,g),real64)
        rows=rows+1_int64
      enddo
    enddo
  end subroutine write_leakage


  subroutine write_anchors(unit0,prev,rank1,rank2,axial1,axial2,rows)
    integer, intent(in) :: unit0
    type(archive_data), intent(in) :: prev,rank1,rank2
    type(axial_data), intent(in) :: axial1,axial2
    integer(int64), intent(out) :: rows

    write(unit0,'(A)') 'branch'//tab//'record'//tab//'storage'//tab//'value'
    rows=0_int64
    call anchor_f64(unit0,'previous','iter_k',prev%iter_k,rows)
    call branch_anchors(unit0,'rank1',rank1,axial1,rows)
    call branch_anchors(unit0,'rank2',rank2,axial2,rows)
  end subroutine write_anchors


  subroutine branch_anchors(unit0,name,state,axial,rows)
    integer, intent(in) :: unit0
    character(len=*), intent(in) :: name
    type(archive_data), intent(in) :: state
    type(axial_data), intent(in) :: axial
    integer(int64), intent(inout) :: rows

    call anchor_f64(unit0,name,'iter_k',state%iter_k,rows)
    call anchor_f32(unit0,name,'axial_k',axial%keff,rows)
    call anchor_f32(unit0,name,'gbal',axial%gbal,rows)
    call anchor_f32(unit0,name,'gbal_max',axial%gmax,rows)
    call anchor_f32(unit0,name,'phi_min',axial%phi_min,rows)
    call anchor_f32(unit0,name,'negative_mass',axial%negative_mass,rows)
    call anchor_i32(unit0,name,'nonpositive',axial%nonpositive,rows)
    call anchor_f64(unit0,name,'r_rho',state%r_rho,rows)
    call anchor_f64(unit0,name,'r_leak',state%r_leak,rows)
    call anchor_f64(unit0,name,'r_phi',state%r_phi,rows)
  end subroutine branch_anchors


  subroutine anchor_f32(unit0,branch,record,value,rows)
    integer, intent(in) :: unit0
    character(len=*), intent(in) :: branch,record
    real(real32), intent(in) :: value
    integer(int64), intent(inout) :: rows

    write(unit0,'(A,A,A,A,A,A,ES25.17E3)') trim(branch),tab, &
      trim(record),tab,'f32',tab,real(value,real64)
    rows=rows+1_int64
  end subroutine anchor_f32


  subroutine anchor_f64(unit0,branch,record,value,rows)
    integer, intent(in) :: unit0
    character(len=*), intent(in) :: branch,record
    real(real64), intent(in) :: value
    integer(int64), intent(inout) :: rows

    write(unit0,'(A,A,A,A,A,A,ES25.17E3)') trim(branch),tab, &
      trim(record),tab,'f64',tab,value
    rows=rows+1_int64
  end subroutine anchor_f64


  subroutine anchor_i32(unit0,branch,record,value,rows)
    integer, intent(in) :: unit0,value
    character(len=*), intent(in) :: branch,record
    integer(int64), intent(inout) :: rows

    write(unit0,'(A,A,A,A,A,A,I0)') trim(branch),tab,trim(record),tab, &
      'i32',tab,value
    rows=rows+1_int64
  end subroutine anchor_i32


  subroutine append_real32(unit0,value)
    integer, intent(in) :: unit0
    real(real32), intent(in) :: value

    write(unit0,'(A,ES25.17E3)',advance='no') tab,real(value,real64)
  end subroutine append_real32


  subroutine append_real64(unit0,value)
    integer, intent(in) :: unit0
    real(real64), intent(in) :: value

    write(unit0,'(A,ES25.17E3)',advance='no') tab,value
  end subroutine append_real64


  subroutine load_track(path,data)
    character(len=*), intent(in) :: path
    type(track_data), intent(out) :: data
    type(c_ptr) :: root
    character(len=12) :: signature,track_type
    integer :: region,radial,floor
    real(real64) :: expected_volume,volume_bound

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'TRACK')
    call require_record(root,'TRACK-TYPE',3,3,'TRACK')
    call LCMGTC(root,'SIGNATURE',12,signature)
    call LCMGTC(root,'TRACK-TYPE',12,track_type)
    if (signature /= 'L_TRACK') call fail('TRACK L_TRACK EXPECTED.')
    if (track_type /= 'SPOT') call fail('TRACK SPOT TYPE EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'TRACK')
    call LCMGET(root,'STATE-VECTOR',data%state)
    if ((data%state(1) /= expected_cells).or. &
        (data%state(2) /= expected_unknowns).or. &
        (data%state(6) /= expected_radial).or. &
        (data%state(7) /= expected_floors).or. &
        (data%state(8) /= expected_snapshots).or. &
        (data%state(9) /= 1).or. &
        (data%state(10) /= 1).or. &
        (data%state(11) /= expected_moments).or. &
        (data%state(12) /= expected_currents).or. &
        (data%state(15)*expected_radial /= expected_boundary).or. &
        (data%state(16) /= expected_anisotropy).or. &
        (data%state(11)+data%state(12)+expected_boundary /= &
         expected_unknowns)) call fail('TRACK DIMENSIONS OR SEGMENTS CHANGED.')

    call require_record(root,'KEYFLX',expected_cells,1,'TRACK')
    call require_record(root,'MATCOD',expected_cells,1,'TRACK')
    call require_record(root,'MAT1D',expected_floors,1,'TRACK')
    call require_record(root,'AREA2D',expected_radial,2,'TRACK')
    call require_record(root,'VOL1D',expected_floors,2,'TRACK')
    call require_record(root,'VOLUME',expected_cells,2,'TRACK')
    allocate(data%key(expected_cells),data%material(expected_cells))
    allocate(data%snapshot(expected_floors),data%area(expected_radial))
    allocate(data%dz(expected_floors),data%volume(expected_cells))
    call LCMGET(root,'KEYFLX',data%key)
    call LCMGET(root,'MATCOD',data%material)
    call LCMGET(root,'MAT1D',data%snapshot)
    call LCMGET(root,'AREA2D',data%area)
    call LCMGET(root,'VOL1D',data%dz)
    call LCMGET(root,'VOLUME',data%volume)
    if (any(data%key < 1).or.any(data%key > expected_unknowns).or. &
        any(data%material < 1).or. &
        any(data%material > expected_mixtures).or. &
        any(data%snapshot < 1).or. &
        any(data%snapshot > expected_snapshots)) &
      call fail('INVALID TRACK INTEGER MAP.')
    if (any(.not.ieee_is_finite(data%area)).or. &
        any(.not.ieee_is_finite(data%dz)).or. &
        any(.not.ieee_is_finite(data%volume)).or. &
        any(data%area <= 0.0_real32).or. &
        any(data%dz <= 0.0_real32).or. &
        any(data%volume <= 0.0_real32)) &
      call fail('INVALID TRACK GEOMETRY.')
    do region=1,expected_cells
      radial=(region-1)/expected_floors+1
      floor=mod(region-1,expected_floors)+1
      expected_volume=real(data%area(radial),real64)* &
        real(data%dz(floor),real64)
      volume_bound=0.5_real64*real(spacing(data%volume(region)),real64)
      if (abs(real(data%volume(region),real64)-expected_volume) > &
          volume_bound) call fail('TRACK VOLUME FAILS HALF-ULP EXTRUSION.')
    enddo
    call LCMCL(root,1)
  end subroutine load_track


  subroutine load_system(path,expected_rank,track,data,owner)
    character(len=*), intent(in) :: path,owner
    integer, intent(in) :: expected_rank
    type(track_data), intent(in) :: track
    type(system_data), intent(out) :: data
    type(c_ptr) :: root,groups,group_ptr
    character(len=12) :: signature
    character(len=96) :: label
    integer :: g,a,nreg0,nsnap0,nmode0,length_found,type_found
    integer, allocatable :: rank_root(:)
    real(real32), allocatable :: area_work(:),basis_work(:,:)
    real(real32), allocatable :: coeff_work(:,:)
    real(real64), allocatable :: sigma_root(:,:),sigma_work(:)
    real(real64) :: rec0,ortho0,norm0

    data%expected_rank=expected_rank
    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,owner)
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_PIJ') call fail(trim(owner)//' L_PIJ EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,owner)
    call LCMGET(root,'STATE-VECTOR',data%state)
    if ((data%state(8) /= expected_groups).or. &
        (data%state(9) /= expected_unknowns).or. &
        (data%state(10) /= expected_mixtures).or. &
        (data%state(11) /= expected_anisotropy).or. &
        (data%state(14) /= 1)) call fail(trim(owner)// &
      ' STATE VECTOR CHANGED.')
    call require_record(root,'POD-RANK-G',expected_groups,1,owner)
    call require_record(root,'POD-SIGMA-G', &
      expected_snapshots*expected_groups,4,owner)
    call require_record(root,'GROUP',expected_groups,10,owner)
    call require_record(root,'SPOT-RBAL',1,4,owner)
    call require_record(root,'SPOT-REM-MIN',1,2,owner)
    call require_record(root,'SPOT-REM-SNP',1,1,owner)
    call require_record(root,'SPOT-REM-GRP',1,1,owner)
    call require_record(root,'SPOT-REM-MIX',1,1,owner)

    allocate(rank_root(expected_groups))
    allocate(sigma_root(expected_snapshots,expected_groups))
    call LCMGET(root,'POD-RANK-G',rank_root)
    call LCMGET(root,'POD-SIGMA-G',sigma_root)
    if (any(rank_root /= expected_rank)) call fail(trim(owner)// &
      ' ROOT POD RANK CHANGED.')
    if (any(.not.ieee_is_finite(sigma_root)).or. &
        any(sigma_root < 0.0_real64)) call fail(trim(owner)// &
      ' INVALID ROOT POD SIGMA.')

    allocate(data%nmode(expected_groups))
    allocate(data%txsc(0:expected_mixtures,expected_groups))
    allocate(data%s0xsc(0:expected_mixtures,expected_anisotropy, &
      expected_groups))
    allocate(data%radial(expected_radial,expected_snapshots, &
      expected_groups))
    allocate(data%basis(expected_radial,expected_rank,expected_groups))
    allocate(data%coeff(expected_rank,expected_snapshots,expected_groups))
    allocate(data%sigma(expected_snapshots,expected_groups))
    allocate(data%rec_err(expected_groups),data%ortho(expected_groups))
    allocate(area_work(expected_radial))
    allocate(basis_work(expected_radial,expected_rank))
    allocate(coeff_work(expected_rank,expected_snapshots))
    allocate(sigma_work(expected_snapshots))
    groups=LCMGID(root,'GROUP')

    do g=1,expected_groups
      write(label,'(A,1X,I0)') trim(owner)//' GROUP',g
      call require_directory_item(groups,g,label)
      group_ptr=LCMGIL(groups,g)
      call require_record(group_ptr,'DRAGON-TXSC', &
        expected_mixtures+1,2,label)
      call LCMLEN(group_ptr,'DRAGON-S0XSC',length_found,type_found)
      if ((length_found /= (expected_mixtures+1)*expected_anisotropy).or. &
          (type_found /= 2)) call fail(trim(label)//' INVALID S0XSC.')
      call require_record(group_ptr,'NREG2D',1,1,label)
      call require_record(group_ptr,'NSNAP',1,1,label)
      call require_record(group_ptr,'POD-NMODE',1,1,label)
      call LCMGET(group_ptr,'NREG2D',nreg0)
      call LCMGET(group_ptr,'NSNAP',nsnap0)
      call LCMGET(group_ptr,'POD-NMODE',nmode0)
      if ((nreg0 /= expected_radial).or. &
          (nsnap0 /= expected_snapshots).or. &
          (nmode0 /= expected_rank).or.(rank_root(g) /= nmode0)) &
        call fail(trim(label)//' POD DIMENSIONS CHANGED.')
      data%nmode(g)=nmode0
      call require_record(group_ptr,'VOL2D',expected_radial,2,label)
      call require_record(group_ptr,'POD-BASIS', &
        expected_radial*expected_rank,2,label)
      call require_record(group_ptr,'POD-COEFF', &
        expected_rank*expected_snapshots,2,label)
      call require_record(group_ptr,'RADIAL-OP', &
        expected_radial*expected_snapshots,2,label)
      call require_record(group_ptr,'POD-SIGMA',expected_snapshots,4,label)
      call require_record(group_ptr,'POD-REC-ERR',1,4,label)
      call require_record(group_ptr,'POD-ORTHO',1,4,label)
      call LCMGET(group_ptr,'DRAGON-TXSC',data%txsc(:,g))
      call LCMGET(group_ptr,'DRAGON-S0XSC',data%s0xsc(:,:,g))
      call LCMGET(group_ptr,'VOL2D',area_work)
      call LCMGET(group_ptr,'POD-BASIS',basis_work)
      call LCMGET(group_ptr,'POD-COEFF',coeff_work)
      call LCMGET(group_ptr,'RADIAL-OP',data%radial(:,:,g))
      call LCMGET(group_ptr,'POD-SIGMA',sigma_work)
      call LCMGET(group_ptr,'POD-REC-ERR',rec0)
      call LCMGET(group_ptr,'POD-ORTHO',ortho0)
      if (any(real32_bits(area_work) /= real32_bits(track%area))) &
        call fail(trim(label)//' VOL2D/AREA2D DO NOT BIT-MATCH.')
      if (any(.not.ieee_is_finite(data%txsc(:,g))).or. &
          any(.not.ieee_is_finite(data%s0xsc(:,:,g))).or. &
          any(.not.ieee_is_finite(data%radial(:,:,g))).or. &
          any(.not.ieee_is_finite(basis_work)).or. &
          any(.not.ieee_is_finite(coeff_work)).or. &
          any(.not.ieee_is_finite(sigma_work)).or. &
          any(sigma_work < 0.0_real64).or. &
          (.not.ieee_is_finite(rec0)).or.(rec0 < 0.0_real64).or. &
          (.not.ieee_is_finite(ortho0)).or.(ortho0 < 0.0_real64)) &
        call fail(trim(label)//' NON-FINITE OR INVALID SYSTEM RECORD.')
      do a=1,expected_rank
        norm0=sum(real(track%area,real64)* &
          real(basis_work(:,a),real64)**2)
        if ((.not.ieee_is_finite(norm0)).or.(norm0 <= 0.0_real64)) &
          call fail(trim(label)//' INVALID BASIS COLUMN.')
      enddo
      if (any(real64_bits(sigma_work) /= &
              real64_bits(sigma_root(:,g)))) &
        call fail(trim(label)//' ROOT/GROUP SIGMA DO NOT BIT-MATCH.')
      data%basis(:,:,g)=basis_work
      data%coeff(:,:,g)=coeff_work
      data%sigma(:,g)=sigma_work
      data%rec_err(g)=rec0
      data%ortho(g)=ortho0
    enddo
    deallocate(sigma_work,coeff_work,basis_work,area_work)
    deallocate(sigma_root,rank_root)
    call LCMCL(root,1)
  end subroutine load_system


  subroutine compare_system_layout(left,right)
    type(system_data), intent(in) :: left,right

    if ((left%state(8) /= right%state(8)).or. &
        (left%state(9) /= right%state(9)).or. &
        (left%state(10) /= right%state(10)).or. &
        (left%state(11) /= right%state(11)).or. &
        any(left%nmode /= 1).or.any(right%nmode /= 2)) &
      call fail('RANK1/RANK2 SYSTEM LAYOUTS CHANGED.')
  end subroutine compare_system_layout


  subroutine load_axial(path,track,data,owner)
    character(len=*), intent(in) :: path,owner
    type(track_data), intent(in) :: track
    type(axial_data), intent(out) :: data
    type(c_ptr) :: root,flux_list,source_list
    character(len=12) :: signature
    integer :: g

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,owner)
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') call fail(trim(owner)//' L_FLUX EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,owner)
    call LCMGET(root,'STATE-VECTOR',data%state)
    if ((data%state(1) /= expected_groups).or. &
        (data%state(2) /= expected_unknowns).or. &
        (data%state(2) /= track%state(2))) call fail(trim(owner)// &
      ' DIMENSIONS CHANGED.')
    call require_record(root,'K-EFFECTIVE',1,2,owner)
    call require_record(root,'SPOT-GBAL',1,2,owner)
    call require_record(root,'SPOT-GBAL-MA',1,2,owner)
    call require_record(root,'SPOT-PHI-MIN',1,2,owner)
    call require_record(root,'SPOT-NEG-MAS',1,2,owner)
    call require_record(root,'SPOT-PHI-NON',1,1,owner)
    call LCMGET(root,'K-EFFECTIVE',data%keff)
    call LCMGET(root,'SPOT-GBAL',data%gbal)
    call LCMGET(root,'SPOT-GBAL-MA',data%gmax)
    call LCMGET(root,'SPOT-PHI-MIN',data%phi_min)
    call LCMGET(root,'SPOT-NEG-MAS',data%negative_mass)
    call LCMGET(root,'SPOT-PHI-NON',data%nonpositive)
    if ((.not.ieee_is_finite(data%keff)).or.(data%keff <= 0.0_real32).or. &
        (.not.ieee_is_finite(data%gbal)).or.(data%gbal < 0.0_real32).or. &
        (.not.ieee_is_finite(data%gmax)).or.(data%gmax < 0.0_real32).or. &
        (.not.ieee_is_finite(data%phi_min)).or. &
        (data%phi_min <= 0.0_real32).or. &
        (.not.ieee_is_finite(data%negative_mass)).or. &
        (data%negative_mass < 0.0_real32).or.(data%nonpositive < 0)) &
      call fail(trim(owner)//' INVALID AXIAL ANCHOR.')
    call require_record(root,'FLUX',expected_groups,10,owner)
    call require_record(root,'SOUR',expected_groups,10,owner)
    flux_list=LCMGID(root,'FLUX')
    source_list=LCMGID(root,'SOUR')
    allocate(data%flux(expected_unknowns,expected_groups))
    allocate(data%source(expected_unknowns,expected_groups))
    do g=1,expected_groups
      call require_list_item(flux_list,g,expected_unknowns,2,owner)
      call require_list_item(source_list,g,expected_unknowns,2,owner)
      call LCMGDL(flux_list,g,data%flux(:,g))
      call LCMGDL(source_list,g,data%source(:,g))
    enddo
    if (any(.not.ieee_is_finite(data%flux)).or. &
        any(.not.ieee_is_finite(data%source))) &
      call fail(trim(owner)//' NON-FINITE FLUX OR SOURCE.')
    call LCMCL(root,1)
  end subroutine load_axial


  subroutine load_archive(path,data,owner)
    character(len=*), intent(in) :: path,owner
    type(archive_data), intent(out) :: data
    type(c_ptr) :: root,snap_list,archive,tracks,fluxes,systems,libraries
    type(c_ptr) :: track_ptr,flux_ptr,flux_list
    character(len=12) :: signature
    character(len=96) :: label
    integer :: listdim,s,g,r,iunk
    integer :: track_state(nstate),flux_state(nstate)
    real(real32), allocatable :: unknown(:),leak_work(:)

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,owner)
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') call fail(trim(owner)// &
      ' OUTER L_ARCHIVE EXPECTED.')
    call require_record(root,'SNAP',1,10,owner)
    snap_list=LCMGID(root,'SNAP')
    call require_directory_item(snap_list,1,trim(owner)//' SNAP[1]')
    archive=LCMGIL(snap_list,1)
    call require_record(archive,'SIGNATURE',3,3,owner)
    call LCMGTC(archive,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') call fail(trim(owner)// &
      ' INNER L_ARCHIVE EXPECTED.')
    call require_record(archive,'LISTDIM',1,1,owner)
    call LCMGET(archive,'LISTDIM',listdim)
    if (listdim /= expected_snapshots) call fail(trim(owner)// &
      ' THREE SNAPSHOTS EXPECTED.')
    call require_record(archive,'TRACK',expected_snapshots,10,owner)
    call require_record(archive,'FLUX',expected_snapshots,10,owner)
    call require_record(archive,'SYSTEM',expected_snapshots,10,owner)
    call require_record(archive,'MICROLIB2',expected_snapshots,10,owner)
    call require_record(archive,'SPOT-ITER-K',1,4,owner)
    call require_record(archive,'SPOT-R-RHO',1,4,owner)
    call require_record(archive,'SPOT-R-LEAK',1,4,owner)
    call require_record(archive,'SPOT-R-PHI',1,4,owner)
    call LCMGET(archive,'SPOT-ITER-K',data%iter_k)
    call LCMGET(archive,'SPOT-R-RHO',data%r_rho)
    call LCMGET(archive,'SPOT-R-LEAK',data%r_leak)
    call LCMGET(archive,'SPOT-R-PHI',data%r_phi)
    if ((.not.ieee_is_finite(data%iter_k)).or. &
        (data%iter_k <= 0.0_real64).or. &
        (.not.ieee_is_finite(data%r_rho)).or. &
        (.not.ieee_is_finite(data%r_leak)).or. &
        (.not.ieee_is_finite(data%r_phi)).or. &
        (data%r_rho < 0.0_real64).or. &
        (data%r_leak < 0.0_real64).or. &
        (data%r_phi < 0.0_real64)) call fail(trim(owner)// &
      ' INVALID ARCHIVED SCALAR.')

    tracks=LCMGID(archive,'TRACK')
    fluxes=LCMGID(archive,'FLUX')
    systems=LCMGID(archive,'SYSTEM')
    libraries=LCMGID(archive,'MICROLIB2')
    allocate(data%material(expected_radial,expected_snapshots))
    allocate(data%key(expected_radial,expected_snapshots))
    allocate(data%volume(expected_radial,expected_snapshots))
    allocate(data%phi(expected_radial,expected_groups,expected_snapshots))
    allocate(data%leak(expected_snapshots,expected_groups))
    allocate(unknown(expected_radial_unknowns),leak_work(expected_groups))

    do s=1,expected_snapshots
      write(label,'(A,1X,I0)') trim(owner)//' SNAPSHOT',s
      call require_directory_item(tracks,s,trim(label)//' TRACK')
      call require_directory_item(fluxes,s,trim(label)//' FLUX')
      call require_directory_item(systems,s,trim(label)//' SYSTEM')
      call require_directory_item(libraries,s,trim(label)//' MICROLIB2')
      track_ptr=LCMGIL(tracks,s)
      flux_ptr=LCMGIL(fluxes,s)

      call require_record(track_ptr,'SIGNATURE',3,3,label)
      call LCMGTC(track_ptr,'SIGNATURE',12,signature)
      if (signature /= 'L_TRACK') call fail(trim(label)// &
        ' L_TRACK EXPECTED.')
      call require_record(track_ptr,'STATE-VECTOR',nstate,1,label)
      call LCMGET(track_ptr,'STATE-VECTOR',track_state)
      if ((track_state(1) /= expected_radial).or. &
          (track_state(2) /= expected_radial_unknowns)) &
        call fail(trim(label)//' RADIAL TRACK DIMENSIONS CHANGED.')
      call require_record(track_ptr,'MATCOD',expected_radial,1,label)
      call require_record(track_ptr,'KEYFLX',expected_radial,1,label)
      call require_record(track_ptr,'VOLUME',expected_radial,2,label)
      call LCMGET(track_ptr,'MATCOD',data%material(:,s))
      call LCMGET(track_ptr,'KEYFLX',data%key(:,s))
      call LCMGET(track_ptr,'VOLUME',data%volume(:,s))
      if (any(data%material(:,s) < 1).or. &
          any(data%material(:,s) > expected_mixtures).or. &
          any(data%key(:,s) < 1).or. &
          any(data%key(:,s) > expected_radial_unknowns).or. &
          any(.not.ieee_is_finite(data%volume(:,s))).or. &
          any(data%volume(:,s) <= 0.0_real32)) call fail(trim(label)// &
        ' INVALID RADIAL TRACK MAP.')

      call require_record(flux_ptr,'SIGNATURE',3,3,label)
      call LCMGTC(flux_ptr,'SIGNATURE',12,signature)
      if (signature /= 'L_FLUX') call fail(trim(label)// &
        ' L_FLUX EXPECTED.')
      call require_record(flux_ptr,'STATE-VECTOR',nstate,1,label)
      call LCMGET(flux_ptr,'STATE-VECTOR',flux_state)
      if ((flux_state(1) /= expected_groups).or. &
          (flux_state(2) /= expected_radial_unknowns)) &
        call fail(trim(label)//' RADIAL FLUX DIMENSIONS CHANGED.')
      call require_record(flux_ptr,'SPOT-LEAK1D',expected_groups,2,label)
      call require_record(flux_ptr,'FLUX',expected_groups,10,label)
      call LCMGET(flux_ptr,'SPOT-LEAK1D',leak_work)
      if (any(.not.ieee_is_finite(leak_work))) call fail(trim(label)// &
        ' NON-FINITE DIRECT LEAKAGE.')
      data%leak(s,:)=leak_work
      flux_list=LCMGID(flux_ptr,'FLUX')
      do g=1,expected_groups
        call require_list_item(flux_list,g,expected_radial_unknowns,2,label)
        call LCMGDL(flux_list,g,unknown)
        if (any(.not.ieee_is_finite(unknown))) call fail(trim(label)// &
          ' NON-FINITE RADIAL FLUX UNKNOWN.')
        do r=1,expected_radial
          iunk=data%key(r,s)
          data%phi(r,g,s)=unknown(iunk)
        enddo
      enddo
    enddo
    deallocate(leak_work,unknown)
    call LCMCL(root,1)
  end subroutine load_archive


  subroutine compare_archive_layout(left,right,owner)
    type(archive_data), intent(in) :: left,right
    character(len=*), intent(in) :: owner

    if (any(left%material /= right%material).or. &
        any(left%key /= right%key).or. &
        any(real32_bits(left%volume) /= real32_bits(right%volume))) &
      call fail(trim(owner)//' ARCHIVE LAYOUTS DO NOT BIT-MATCH.')
  end subroutine compare_archive_layout


  subroutine require_archive_area(data,track,owner)
    type(archive_data), intent(in) :: data
    type(track_data), intent(in) :: track
    character(len=*), intent(in) :: owner
    integer :: s

    do s=1,expected_snapshots
      if (any(real32_bits(data%volume(:,s)) /= &
              real32_bits(track%area))) call fail(trim(owner)// &
        ' RADIAL VOLUME/AREA2D DO NOT BIT-MATCH.')
    enddo
  end subroutine require_archive_area


  subroutine open_table(unit0,path)
    integer, intent(out) :: unit0
    character(len=*), intent(in) :: path
    integer :: status0
    character(len=512) :: message

    open(newunit=unit0,file=path,status='new',action='write', &
      form='formatted',iostat=status0,iomsg=message)
    if (status0 /= 0) call fail('CANNOT CREATE '//trim(path)//': '// &
      trim(message))
  end subroutine open_table


  subroutine close_table(unit0,name)
    integer, intent(inout) :: unit0
    character(len=*), intent(in) :: name
    integer :: status0
    character(len=512) :: message

    close(unit0,iostat=status0,iomsg=message)
    if (status0 /= 0) call fail('CANNOT CLOSE '//trim(name)//': '// &
      trim(message))
    unit0=0
  end subroutine close_table


  subroutine require_record(ptr,name,length_expected,type_expected,owner)
    type(c_ptr), intent(in) :: ptr
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: length_expected,type_expected
    integer :: length_found,type_found
    character(len=512) :: message

    call LCMLEN(ptr,name,length_found,type_found)
    if ((length_found /= length_expected).or. &
        (type_found /= type_expected)) then
      write(message,'(A,1X,A,1X,A,1X,I0,A,I0,A,I0,A,I0)') &
        'INVALID',trim(owner),trim(name),length_found,'/',type_found, &
        '; EXPECTED ',length_expected,'/',type_expected
      call fail(trim(message))
    endif
  end subroutine require_record


  subroutine require_directory_item(list_ptr,index0,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) call fail(trim(owner)// &
      ' LIST ITEM IS NOT A DIRECTORY.')
  end subroutine require_directory_item


  subroutine require_list_item(list_ptr,index0,length_expected, &
      type_expected,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0,length_expected,type_expected
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= length_expected).or. &
        (type_found /= type_expected)) call fail(trim(owner)// &
      ' INVALID LIST ITEM.')
  end subroutine require_list_item


  pure elemental integer(int32) function real32_bits(value)
    real(real32), intent(in) :: value

    real32_bits=transfer(value,real32_bits)
  end function real32_bits


  pure elemental integer(int64) function real64_bits(value)
    real(real64), intent(in) :: value

    real64_bits=transfer(value,real64_bits)
  end function real64_bits


  subroutine fail(message)
    character(len=*), intent(in) :: message

    write(0,'(A,1X,A)') 'RAWRANK2MODAL ERROR:',trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_rank2_modal
