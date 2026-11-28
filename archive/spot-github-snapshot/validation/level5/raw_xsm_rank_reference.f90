program raw_xsm_rank_reference
  ! Ganlib-only, read-only extraction of the state-x9 SPOD eigenvalue and
  ! axial nu-fission fractions.  The accumulation order is the production
  ! SPORATE group--region--fission-component order.  No transport or SPOT
  ! solver routine is linked or called.
  !
  ! raw_xsm_rank_reference AXIAL TRACK MACROLIB OUTPUT.tsv
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_regions=480
  integer, parameter :: expected_unknowns=1992
  integer, parameter :: expected_regions_2d=8
  integer, parameter :: expected_axial_cells=60
  integer, parameter :: expected_snapshots=3
  integer, parameter :: expected_fuel_cells=4
  integer, parameter :: expected_mixtures=24
  integer, parameter :: expected_fission_components=32
  character(len=1), parameter :: tab=achar(9)

  character(len=1024) :: axial_path,track_path,macro_path,output_path
  character(len=2048) :: iomsg
  character(len=12) :: signature,track_type
  type(c_ptr) :: axial_root,track_root,macro_root,flux_list,group_list,group
  integer :: axial_state(nstate),track_state(nstate),macro_state(nstate)
  integer, allocatable :: mat(:),key(:),mat1d(:)
  real(real32), allocatable :: volume(:),unknown(:),nufis(:)
  real(real32) :: keff,gbal,gbal_max,phi_min,negative_mass,min_active_flux
  real(real64) :: rate(expected_snapshots),fraction(expected_snapshots)
  real(real64) :: cell_rate(expected_snapshots,expected_fuel_cells)
  real(real64) :: cell_fraction(expected_snapshots,expected_fuel_cells)
  real(real64) :: nusigf,total_rate,cell_total_rate,contribution,unmapped_rate
  integer :: nonpositive,igr,ireg,ifis,ibm,iunk,ifloor,isnap,irad,jcell
  integer :: length_found,type_found,fission_groups,active_scalar_count
  integer :: table_unit,ios

  if (command_argument_count() /= 4) &
    call fail('FOUR ARGUMENTS EXPECTED: AXIAL TRACK MACROLIB OUTPUT.')
  call get_command_argument(1,axial_path)
  call get_command_argument(2,track_path)
  call get_command_argument(3,macro_path)
  call get_command_argument(4,output_path)
  if ((len_trim(axial_path) == 0).or.(len_trim(track_path) == 0).or. &
      (len_trim(macro_path) == 0).or.(len_trim(output_path) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')

  call LCMOP(axial_root,trim(axial_path),2,2,0)
  call LCMOP(track_root,trim(track_path),2,2,0)
  call LCMOP(macro_root,trim(macro_path),2,2,0)

  call require_record(axial_root,'SIGNATURE',3,3,'AXIAL')
  call LCMGTC(axial_root,'SIGNATURE',12,signature)
  if (signature /= 'L_FLUX') call fail('AXIAL L_FLUX EXPECTED.')
  call require_record(track_root,'SIGNATURE',3,3,'TRACK')
  call LCMGTC(track_root,'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call fail('AXIAL L_TRACK EXPECTED.')
  call require_record(track_root,'TRACK-TYPE',3,3,'TRACK')
  call LCMGTC(track_root,'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call fail('SPOT TRACK EXPECTED.')
  call require_record(macro_root,'SIGNATURE',3,3,'MACROLIB')
  call LCMGTC(macro_root,'SIGNATURE',12,signature)
  if (signature /= 'L_MACROLIB') call fail('L_MACROLIB EXPECTED.')

  call require_record(axial_root,'STATE-VECTOR',nstate,1,'AXIAL')
  call require_record(track_root,'STATE-VECTOR',nstate,1,'TRACK')
  call require_record(macro_root,'STATE-VECTOR',nstate,1,'MACROLIB')
  call LCMGET(axial_root,'STATE-VECTOR',axial_state)
  call LCMGET(track_root,'STATE-VECTOR',track_state)
  call LCMGET(macro_root,'STATE-VECTOR',macro_state)
  if ((axial_state(1) /= expected_groups).or. &
      (axial_state(2) /= expected_unknowns).or. &
      (track_state(1) /= expected_regions).or. &
      (track_state(2) /= expected_unknowns).or. &
      (track_state(6) /= expected_regions_2d).or. &
      (track_state(7) /= expected_axial_cells).or. &
      (track_state(8) /= expected_snapshots).or. &
      (macro_state(1) /= expected_groups).or. &
      (macro_state(2) /= expected_mixtures).or. &
      (macro_state(4) /= expected_fission_components)) &
    call fail('FROZEN AXIAL DIMENSIONS CHANGED.')

  call require_record(axial_root,'K-EFFECTIVE',1,2,'AXIAL')
  call require_record(axial_root,'SPOT-GBAL',1,2,'AXIAL')
  call require_record(axial_root,'SPOT-GBAL-MA',1,2,'AXIAL')
  call require_record(axial_root,'SPOT-PHI-MIN',1,2,'AXIAL')
  call require_record(axial_root,'SPOT-NEG-MAS',1,2,'AXIAL')
  call require_record(axial_root,'SPOT-PHI-NON',1,1,'AXIAL')
  call LCMGET(axial_root,'K-EFFECTIVE',keff)
  call LCMGET(axial_root,'SPOT-GBAL',gbal)
  call LCMGET(axial_root,'SPOT-GBAL-MA',gbal_max)
  call LCMGET(axial_root,'SPOT-PHI-MIN',phi_min)
  call LCMGET(axial_root,'SPOT-NEG-MAS',negative_mass)
  call LCMGET(axial_root,'SPOT-PHI-NON',nonpositive)
  if ((.not.ieee_is_finite(keff)).or.(keff <= 0.0_real32).or. &
      (.not.ieee_is_finite(gbal)).or.(gbal < 0.0_real32).or. &
      (.not.ieee_is_finite(gbal_max)).or.(gbal_max < 0.0_real32).or. &
      (.not.ieee_is_finite(phi_min)).or.(phi_min <= 0.0_real32).or. &
      (.not.ieee_is_finite(negative_mass)).or. &
      (negative_mass /= 0.0_real32).or.(nonpositive /= 0)) &
    call fail('INVALID AXIAL EIGENVALUE, BALANCE, OR POSITIVITY RECORD.')

  call require_record(track_root,'MATCOD',expected_regions,1,'TRACK')
  call require_record(track_root,'KEYFLX',expected_regions,1,'TRACK')
  call require_record(track_root,'VOLUME',expected_regions,2,'TRACK')
  call require_record(track_root,'MAT1D',expected_axial_cells,1,'TRACK')
  call require_record(axial_root,'FLUX',expected_groups,10,'AXIAL')
  call require_record(macro_root,'GROUP',expected_groups,10,'MACROLIB')
  allocate(mat(expected_regions),key(expected_regions))
  allocate(mat1d(expected_axial_cells),volume(expected_regions))
  allocate(unknown(expected_unknowns))
  allocate(nufis(expected_mixtures*expected_fission_components))
  call LCMGET(track_root,'MATCOD',mat)
  call LCMGET(track_root,'KEYFLX',key)
  call LCMGET(track_root,'VOLUME',volume)
  call LCMGET(track_root,'MAT1D',mat1d)
  if (any((mat1d < 1).or.(mat1d > expected_snapshots))) &
    call fail('INVALID SNAPSHOT/FLOOR MAP.')
  do isnap=1,expected_snapshots
    if (count(mat1d == isnap) /= expected_axial_cells/expected_snapshots) &
      call fail('EACH SNAPSHOT MUST OWN EXACTLY TWENTY AXIAL CELLS.')
  enddo
  if (any(.not.ieee_is_finite(volume)).or. &
      any(volume <= 0.0_real32)) call fail('INVALID AXIAL VOLUMES.')

  flux_list=LCMGID(axial_root,'FLUX')
  group_list=LCMGID(macro_root,'GROUP')
  rate=0.0_real64
  cell_rate=0.0_real64
  unmapped_rate=0.0_real64
  fission_groups=0
  active_scalar_count=0
  min_active_flux=huge(min_active_flux)
  do igr=1,expected_groups
    call require_list_item(flux_list,igr,expected_unknowns,2,'AXIAL FLUX')
    call LCMGDL(flux_list,igr,unknown)
    if (any(.not.ieee_is_finite(unknown))) &
      call fail('NON-FINITE AXIAL FLUX VALUE.')
    group=LCMGIL(group_list,igr)
    call LCMLEN(group,'NUSIGF',length_found,type_found)
    if (length_found == 0) cycle
    if ((length_found /= expected_mixtures*expected_fission_components) &
        .or.(type_found /= 2)) call fail('INVALID NUSIGF RECORD.')
    call LCMGET(group,'NUSIGF',nufis)
    if (any(.not.ieee_is_finite(nufis))) &
      call fail('NON-FINITE NUSIGF VALUE.')
    fission_groups=fission_groups+1
    do ireg=1,expected_regions
      ibm=mat(ireg)
      if (ibm <= 0) cycle
      iunk=key(ireg)
      if ((ibm > expected_mixtures).or.(iunk <= 0).or. &
          (iunk > expected_unknowns)) call fail('INVALID ACTIVE AXIAL CELL.')
      if (unknown(iunk) <= 0.0_real32) &
        call fail('NONPOSITIVE ACTIVE SCALAR FLUX.')
      active_scalar_count=active_scalar_count+1
      min_active_flux=min(min_active_flux,unknown(iunk))
      ifloor=mod(ireg-1,expected_axial_cells)+1
      isnap=mat1d(ifloor)
      irad=(ireg-1)/expected_axial_cells+1
      if (ibm /= (isnap-1)*expected_regions_2d+irad) &
        call fail('AXIAL MATERIAL/RADIAL/FLOOR MAP CHANGED.')
      nusigf=0.0_real64
      do ifis=1,expected_fission_components
        nusigf=nusigf+real(nufis((ifis-1)*expected_mixtures+ibm),real64)
      enddo
      if ((.not.ieee_is_finite(nusigf)).or.(nusigf < 0.0_real64)) &
        call fail('INVALID TOTAL NUSIGF VALUE.')
      contribution=real(volume(ireg),real64)* &
        real(unknown(iunk),real64)*nusigf
      rate(isnap)=rate(isnap)+contribution
      if ((irad >= 4).and.(irad <= 7)) then
        jcell=8-irad
        cell_rate(isnap,jcell)=cell_rate(isnap,jcell)+contribution
      else
        unmapped_rate=unmapped_rate+contribution
      endif
    enddo
  enddo
  if ((fission_groups <= 0).or. &
      (active_scalar_count /= expected_regions*fission_groups).or. &
      (.not.ieee_is_finite(min_active_flux)).or. &
      (min_active_flux <= 0.0_real32).or. &
      any(.not.ieee_is_finite(rate)).or.any(rate <= 0.0_real64)) &
    call fail('INVALID ACTIVE FLUX OR FLOOR FISSION RATE CENSUS.')
  total_rate=0.0_real64
  do isnap=1,expected_snapshots
    total_rate=total_rate+rate(isnap)
  enddo
  if ((.not.ieee_is_finite(total_rate)).or.(total_rate <= 0.0_real64)) &
    call fail('INVALID TOTAL FISSION RATE.')
  fraction=rate/total_rate
  if (any(.not.ieee_is_finite(fraction)).or.any(fraction <= 0.0_real64)) &
    call fail('INVALID FLOOR FISSION FRACTION.')
  if (unmapped_rate /= 0.0_real64) &
    call fail('FISSION RATE EXISTS OUTSIDE THE TWELVE MAPPED FUEL CELLS.')
  if (any(.not.ieee_is_finite(cell_rate)).or. &
      any(cell_rate <= 0.0_real64)) call fail('INVALID FUEL-CELL RATE.')
  cell_total_rate=0.0_real64
  do isnap=1,expected_snapshots
    do jcell=1,expected_fuel_cells
      cell_total_rate=cell_total_rate+cell_rate(isnap,jcell)
    enddo
  enddo
  if ((.not.ieee_is_finite(cell_total_rate)).or. &
      (cell_total_rate <= 0.0_real64)) call fail('INVALID FUEL-CELL TOTAL RATE.')
  cell_fraction=cell_rate/cell_total_rate
  if (any(.not.ieee_is_finite(cell_fraction)).or. &
      any(cell_fraction <= 0.0_real64)) call fail('INVALID FUEL-CELL FRACTION.')

  open(newunit=table_unit,file=trim(output_path),status='replace', &
    action='write',form='formatted',iostat=ios,iomsg=iomsg)
  if (ios /= 0) call fail('CANNOT OPEN OUTPUT TABLE: '//trim(iomsg))
  write(table_unit,'(A)') &
    'keff'//tab//'keff_f32_hex'//tab// &
    'global_balance'//tab//'global_balance_f32_hex'//tab// &
    'global_balance_max'//tab//'global_balance_max_f32_hex'//tab// &
    'phi_min'//tab//'phi_min_f32_hex'//tab// &
    'negative_mass'//tab//'negative_mass_f32_hex'//tab// &
    'nonpositive_count'//tab//'active_scalar_count'//tab// &
    'fission_group_count'//tab//'min_active_flux'//tab// &
    'min_active_flux_f32_hex'//tab//'total_rate'//tab// &
    'total_rate_f64_hex'//tab//'rate1'//tab//'rate1_f64_hex'//tab// &
    'rate2'//tab//'rate2_f64_hex'//tab//'rate3'//tab// &
    'rate3_f64_hex'//tab//'fraction1'//tab//'fraction1_f64_hex'//tab// &
    'fraction2'//tab//'fraction2_f64_hex'//tab//'fraction3'//tab// &
    'fraction3_f64_hex'//tab//'cell_total_rate'//tab// &
    'cell_total_rate_f64_hex'//tab// &
    'cell_rate_1_1'//tab//'cell_rate_1_1_f64_hex'//tab// &
    'cell_rate_1_2'//tab//'cell_rate_1_2_f64_hex'//tab// &
    'cell_rate_1_3'//tab//'cell_rate_1_3_f64_hex'//tab// &
    'cell_rate_1_4'//tab//'cell_rate_1_4_f64_hex'//tab// &
    'cell_rate_2_1'//tab//'cell_rate_2_1_f64_hex'//tab// &
    'cell_rate_2_2'//tab//'cell_rate_2_2_f64_hex'//tab// &
    'cell_rate_2_3'//tab//'cell_rate_2_3_f64_hex'//tab// &
    'cell_rate_2_4'//tab//'cell_rate_2_4_f64_hex'//tab// &
    'cell_rate_3_1'//tab//'cell_rate_3_1_f64_hex'//tab// &
    'cell_rate_3_2'//tab//'cell_rate_3_2_f64_hex'//tab// &
    'cell_rate_3_3'//tab//'cell_rate_3_3_f64_hex'//tab// &
    'cell_rate_3_4'//tab//'cell_rate_3_4_f64_hex'//tab// &
    'cell_fraction_1_1'//tab//'cell_fraction_1_1_f64_hex'//tab// &
    'cell_fraction_1_2'//tab//'cell_fraction_1_2_f64_hex'//tab// &
    'cell_fraction_1_3'//tab//'cell_fraction_1_3_f64_hex'//tab// &
    'cell_fraction_1_4'//tab//'cell_fraction_1_4_f64_hex'//tab// &
    'cell_fraction_2_1'//tab//'cell_fraction_2_1_f64_hex'//tab// &
    'cell_fraction_2_2'//tab//'cell_fraction_2_2_f64_hex'//tab// &
    'cell_fraction_2_3'//tab//'cell_fraction_2_3_f64_hex'//tab// &
    'cell_fraction_2_4'//tab//'cell_fraction_2_4_f64_hex'//tab// &
    'cell_fraction_3_1'//tab//'cell_fraction_3_1_f64_hex'//tab// &
    'cell_fraction_3_2'//tab//'cell_fraction_3_2_f64_hex'//tab// &
    'cell_fraction_3_3'//tab//'cell_fraction_3_3_f64_hex'//tab// &
    'cell_fraction_3_4'//tab//'cell_fraction_3_4_f64_hex'
  write(table_unit,'(ES25.17E3,A,Z8.8)',advance='no') &
    real(keff,real64),tab,bits32(keff)
  call append_f32(table_unit,gbal)
  call append_f32(table_unit,gbal_max)
  call append_f32(table_unit,phi_min)
  call append_f32(table_unit,negative_mass)
  write(table_unit,'(A,I0,A,I0,A,I0)',advance='no') tab,nonpositive, &
    tab,active_scalar_count,tab,fission_groups
  call append_f32(table_unit,min_active_flux)
  call append_f64(table_unit,total_rate)
  do isnap=1,expected_snapshots
    call append_f64(table_unit,rate(isnap))
  enddo
  do isnap=1,expected_snapshots
    call append_f64(table_unit,fraction(isnap))
  enddo
  call append_f64(table_unit,cell_total_rate)
  do isnap=1,expected_snapshots
    do jcell=1,expected_fuel_cells
      call append_f64(table_unit,cell_rate(isnap,jcell))
    enddo
  enddo
  do isnap=1,expected_snapshots
    do jcell=1,expected_fuel_cells
      call append_f64(table_unit,cell_fraction(isnap,jcell))
    enddo
  enddo
  write(table_unit,'()')
  close(table_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE OUTPUT TABLE.')

  deallocate(nufis,unknown,volume,mat1d,key,mat)
  call LCMCL(macro_root,1)
  call LCMCL(track_root,1)
  call LCMCL(axial_root,1)
  write(6,'(A,3(1X,I0))') 'RAWRANKREF COMPLETE',expected_groups, &
    expected_regions,active_scalar_count

contains

  subroutine append_f32(unit0,value0)
    integer, intent(in) :: unit0
    real(real32), intent(in) :: value0
    write(unit0,'(A,ES25.17E3,A,Z8.8)',advance='no') &
      tab,real(value0,real64),tab,bits32(value0)
  end subroutine append_f32


  subroutine append_f64(unit0,value0)
    integer, intent(in) :: unit0
    real(real64), intent(in) :: value0
    write(unit0,'(A,ES25.17E3,A,Z16.16)',advance='no') &
      tab,value0,tab,bits64(value0)
  end subroutine append_f64


  function bits32(value0) result(bits0)
    real(real32), intent(in) :: value0
    integer(int32) :: bits0
    bits0=transfer(value0,bits0)
  end function bits32


  function bits64(value0) result(bits0)
    real(real64), intent(in) :: value0
    integer(int64) :: bits0
    bits0=transfer(value0,bits0)
  end function bits64


  subroutine require_record(ip,name,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: ip
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: expected_length,expected_type
    integer :: found_length,found_type
    character(len=256) :: message
    call LCMLEN(ip,name,found_length,found_type)
    if ((found_length /= expected_length).or.(found_type /= expected_type)) then
      write(message,'(A,1X,A,1X,A,1X,I0,A,I0,A,I0,A,I0)') &
        'INVALID',trim(owner),trim(name),found_length,'/',found_type, &
        '; EXPECTED ',expected_length,'/',expected_type
      call fail(trim(message))
    endif
  end subroutine require_record


  subroutine require_list_item(list,item,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: list
    integer, intent(in) :: item,expected_length,expected_type
    character(len=*), intent(in) :: owner
    integer :: found_length,found_type
    call LCMLEL(list,item,found_length,found_type)
    if ((found_length /= expected_length).or.(found_type /= expected_type)) &
      call fail(trim(owner)//' INVALID LIST ITEM.')
  end subroutine require_list_item


  subroutine fail(message)
    character(len=*), intent(in) :: message
    write(0,'(A,1X,A)') 'RAWRANKREF ERROR:',trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_rank_reference
