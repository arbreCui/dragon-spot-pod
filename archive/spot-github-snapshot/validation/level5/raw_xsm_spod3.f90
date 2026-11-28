program raw_xsm_spod3
  ! Ganlib-only, read-only extraction of two frozen three-mode SPOD systems.
  !
  !   raw_xsm_spod3 SYS8 SYS9 OUTDIR
  !
  ! SYS8 and SYS9 are assembly-only L_PIJ systems rebuilt from the frozen
  ! x8/x9 pre-return archives.  This reader never mutates an LCM/XSM object
  ! and calls no Dragon, FLU, SPOT, or transport implementation.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_states=2
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_regions=8
  integer, parameter :: expected_snapshots=3
  integer, parameter :: expected_modes=3
  integer, parameter :: expected_axial_unknowns=1992
  integer, parameter :: max_xsm_path=72
  character(len=1), parameter :: tab=achar(9)

  type :: system_data
    integer :: state_id=0
    integer :: ngroup=0
    integer :: nreg=0
    integer :: nsnap=0
    integer :: state(nstate)=0
    integer, allocatable :: nmode(:)
    real(real32), allocatable :: volume(:)
    real(real32), allocatable :: basis(:,:,:)
    real(real32), allocatable :: coeff(:,:,:)
    real(real64), allocatable :: sigma(:,:)
    real(real64), allocatable :: rec_err(:)
    real(real64), allocatable :: ortho(:)
  end type system_data

  character(len=1024) :: sys8_path,sys9_path,outdir
  type(system_data) :: systems(expected_states)
  integer :: basis_unit,meta_unit,ios
  integer :: s,g,r,a,k
  integer(int64) :: basis_rows,meta_rows
  character(len=2048) :: iomsg

  if (command_argument_count() /= 3) &
    call fail('THREE ARGUMENTS EXPECTED: SYS8 SYS9 OUTDIR.')
  call get_command_argument(1,sys8_path)
  call get_command_argument(2,sys9_path)
  call get_command_argument(3,outdir)
  if ((len_trim(sys8_path) == 0).or.(len_trim(sys9_path) == 0).or. &
      (len_trim(outdir) == 0)) call fail('EMPTY COMMAND-LINE ARGUMENT.')
  if ((len_trim(sys8_path) > max_xsm_path).or. &
      (len_trim(sys9_path) > max_xsm_path)) &
    call fail('XSM PATH ARGUMENT EXCEEDS GANLIB LIMIT.')

  call load_system(trim(sys8_path),8,systems(1),'SYS8')
  call load_system(trim(sys9_path),9,systems(2),'SYS9')
  call compare_system_layout(systems(1),systems(2))

  call open_table(basis_unit,trim(outdir)//'/raw_basis3.tsv',iomsg)
  write(basis_unit,'(A)') &
    'state'//tab//'group'//tab//'region'//tab//'volume'//tab// &
    'b1'//tab//'b2'//tab//'b3'
  basis_rows=0_int64
  do s=1,expected_states
    do g=1,expected_groups
      do r=1,expected_regions
        write(basis_unit,'(I0,A,I0,A,I0,4(A,ES25.17E3))') &
          systems(s)%state_id,tab,g,tab,r, &
          tab,real(systems(s)%volume(r),real64), &
          tab,real(systems(s)%basis(r,1,g),real64), &
          tab,real(systems(s)%basis(r,2,g),real64), &
          tab,real(systems(s)%basis(r,3,g),real64)
        basis_rows=basis_rows+1_int64
      enddo
    enddo
  enddo
  close(basis_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE raw_basis3.tsv.')

  call open_table(meta_unit,trim(outdir)//'/group_meta3.tsv',iomsg)
  write(meta_unit,'(A)') &
    'state'//tab//'group'//tab//'nmode'//tab//'nsnap'//tab// &
    'coeff_1_1'//tab//'coeff_1_2'//tab//'coeff_1_3'//tab// &
    'coeff_2_1'//tab//'coeff_2_2'//tab//'coeff_2_3'//tab// &
    'coeff_3_1'//tab//'coeff_3_2'//tab//'coeff_3_3'//tab// &
    'sigma1'//tab//'sigma2'//tab//'sigma3'//tab// &
    'rec_err'//tab//'ortho'
  meta_rows=0_int64
  do s=1,expected_states
    do g=1,expected_groups
      write(meta_unit,'(I0,A,I0,2(A,I0))',advance='no') &
        systems(s)%state_id,tab,g,tab,systems(s)%nmode(g), &
        tab,systems(s)%nsnap
      do a=1,expected_modes
        do k=1,expected_snapshots
          write(meta_unit,'(A,ES25.17E3)',advance='no') &
            tab,real(systems(s)%coeff(a,k,g),real64)
        enddo
      enddo
      do a=1,expected_snapshots
        write(meta_unit,'(A,ES25.17E3)',advance='no') &
          tab,systems(s)%sigma(a,g)
      enddo
      write(meta_unit,'(2(A,ES25.17E3))',advance='no') &
        tab,systems(s)%rec_err(g),tab,systems(s)%ortho(g)
      write(meta_unit,'()')
      meta_rows=meta_rows+1_int64
    enddo
  enddo
  close(meta_unit,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE group_meta3.tsv.')

  if (basis_rows /= int(expected_states*expected_groups* &
      expected_regions,int64)) &
    call fail('UNEXPECTED raw_basis3.tsv ROW COUNT.')
  if (meta_rows /= int(expected_states*expected_groups,int64)) &
    call fail('UNEXPECTED group_meta3.tsv ROW COUNT.')

  write(6,'(A,5(1X,I0))') 'RAWSPOD3 DIMS',expected_states, &
    expected_groups,expected_regions,basis_rows,meta_rows
  write(6,'(A,4(1X,I0))') 'RAWSPOD3 NMODE/NSNAP', &
    minval(systems(1)%nmode),systems(1)%nsnap, &
    minval(systems(2)%nmode),systems(2)%nsnap
  write(6,'(A)') 'RAWSPOD3 COMPLETE'

contains

  subroutine load_system(path,state_id,data,owner)
    character(len=*), intent(in) :: path,owner
    integer, intent(in) :: state_id
    type(system_data), intent(out) :: data
    type(c_ptr) :: root,groups,group_ptr
    integer :: g0,a0,nreg0,nsnap0,nmode0
    integer, allocatable :: nmode_root(:)
    real(real32), allocatable :: volume_work(:)
    real(real32), allocatable :: basis_work(:,:),coeff_work(:,:)
    real(real64), allocatable :: sigma_work(:),sigma_root(:,:)
    real(real64) :: rec0,ortho0,basis_norm
    character(len=12) :: signature
    character(len=80) :: label

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,owner)
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_PIJ') call fail(trim(owner)//' L_PIJ EXPECTED.')
    call require_absent(root,'SPOT-PHYS',owner)
    call require_absent(root,'POD-RANK-OLD',owner)
    call require_absent(root,'SPOT-BTYPE',owner)
    call require_record(root,'STATE-VECTOR',nstate,1,owner)
    call LCMGET(root,'STATE-VECTOR',data%state)
    data%state_id=state_id
    data%ngroup=data%state(8)
    if ((data%ngroup /= expected_groups).or. &
        (data%state(9) /= expected_axial_unknowns).or. &
        (data%state(14) /= 1)) &
      call fail(trim(owner)//' INVALID SPOD SYSTEM STATE.')

    data%nreg=expected_regions
    data%nsnap=expected_snapshots
    call require_record(root,'POD-RANK-G',data%ngroup,1,owner)
    call require_record(root,'POD-SIGMA-G',data%nsnap*data%ngroup,4,owner)
    call require_record(root,'GROUP',data%ngroup,10,owner)
    allocate(nmode_root(data%ngroup))
    allocate(sigma_root(data%nsnap,data%ngroup))
    call LCMGET(root,'POD-RANK-G',nmode_root)
    call LCMGET(root,'POD-SIGMA-G',sigma_root)
    if (any(nmode_root /= expected_modes)) &
      call fail(trim(owner)//' ROOT NMODE IS NOT THREE.')
    if (any(.not.ieee_is_finite(sigma_root)).or. &
        any(sigma_root <= 0.0_real64)) &
      call fail(trim(owner)//' INVALID ROOT SINGULAR VALUES.')

    allocate(data%nmode(data%ngroup),data%volume(data%nreg))
    allocate(data%basis(data%nreg,expected_modes,data%ngroup))
    allocate(data%coeff(expected_modes,data%nsnap,data%ngroup))
    allocate(data%sigma(data%nsnap,data%ngroup))
    allocate(data%rec_err(data%ngroup),data%ortho(data%ngroup))
    allocate(volume_work(data%nreg))
    allocate(basis_work(data%nreg,expected_modes))
    allocate(coeff_work(expected_modes,data%nsnap))
    allocate(sigma_work(data%nsnap))
    groups=LCMGID(root,'GROUP')

    do g0=1,data%ngroup
      write(label,'(A,1X,I0)') trim(owner)//' GROUP',g0
      call require_directory_item(groups,g0,label)
      group_ptr=LCMGIL(groups,g0)
      call require_record(group_ptr,'NREG2D',1,1,label)
      call require_record(group_ptr,'NSNAP',1,1,label)
      call require_record(group_ptr,'POD-NMODE',1,1,label)
      call LCMGET(group_ptr,'NREG2D',nreg0)
      call LCMGET(group_ptr,'NSNAP',nsnap0)
      call LCMGET(group_ptr,'POD-NMODE',nmode0)
      if ((nreg0 /= data%nreg).or.(nsnap0 /= data%nsnap).or. &
          (nmode0 /= expected_modes).or.(nmode_root(g0) /= nmode0)) &
        call fail(trim(label)//' INVALID THREE-MODE DIMENSIONS.')

      call require_record(group_ptr,'VOL2D',data%nreg,2,label)
      call require_record(group_ptr,'POD-BASIS', &
        data%nreg*expected_modes,2,label)
      call require_record(group_ptr,'POD-COEFF', &
        expected_modes*data%nsnap,2,label)
      call require_record(group_ptr,'POD-SIGMA',data%nsnap,4,label)
      call require_record(group_ptr,'POD-REC-ERR',1,4,label)
      call require_record(group_ptr,'POD-ORTHO',1,4,label)
      call LCMGET(group_ptr,'VOL2D',volume_work)
      call LCMGET(group_ptr,'POD-BASIS',basis_work)
      call LCMGET(group_ptr,'POD-COEFF',coeff_work)
      call LCMGET(group_ptr,'POD-SIGMA',sigma_work)
      call LCMGET(group_ptr,'POD-REC-ERR',rec0)
      call LCMGET(group_ptr,'POD-ORTHO',ortho0)

      if (any(.not.ieee_is_finite(volume_work)).or. &
          any(volume_work <= 0.0_real32).or. &
          any(.not.ieee_is_finite(basis_work)).or. &
          any(.not.ieee_is_finite(coeff_work)).or. &
          any(.not.ieee_is_finite(sigma_work)).or. &
          any(sigma_work <= 0.0_real64).or. &
          (.not.ieee_is_finite(rec0)).or.(rec0 < 0.0_real64).or. &
          (.not.ieee_is_finite(ortho0)).or.(ortho0 < 0.0_real64)) &
        call fail(trim(label)//' INVALID POD RECORD.')
      do a0=1,expected_modes
        basis_norm=sum(real(volume_work,real64)* &
          real(basis_work(:,a0),real64)**2)
        if ((.not.ieee_is_finite(basis_norm)).or. &
            (basis_norm <= 0.0_real64)) &
          call fail(trim(label)//' ZERO OR INVALID BASIS MODE.')
      enddo
      if (any(real64_bits(sigma_work) /= &
              real64_bits(sigma_root(:,g0)))) &
        call fail(trim(label)//' GROUP/ROOT SINGULAR VALUES DIFFER.')

      if (g0 == 1) then
        data%volume=volume_work
      else if (any(real32_bits(volume_work) /= &
                   real32_bits(data%volume))) then
        call fail(trim(owner)//' VOL2D CHANGES BY GROUP.')
      endif
      data%nmode(g0)=nmode0
      data%basis(:,:,g0)=basis_work
      data%coeff(:,:,g0)=coeff_work
      data%sigma(:,g0)=sigma_work
      data%rec_err(g0)=rec0
      data%ortho(g0)=ortho0
    enddo

    deallocate(sigma_work,coeff_work,basis_work,volume_work)
    deallocate(sigma_root,nmode_root)
    call LCMCL(root,1)
  end subroutine load_system


  subroutine compare_system_layout(left,right)
    type(system_data), intent(in) :: left,right

    if ((left%ngroup /= right%ngroup).or.(left%nreg /= right%nreg).or. &
        (left%nsnap /= right%nsnap).or. &
        any(left%state /= right%state).or. &
        any(left%nmode /= right%nmode).or. &
        any(real32_bits(left%volume) /= real32_bits(right%volume))) &
      call fail('SYS8/SYS9 SPOD LAYOUTS DIFFER.')
  end subroutine compare_system_layout


  subroutine open_table(unit0,path,iomsg0)
    integer, intent(out) :: unit0
    character(len=*), intent(in) :: path
    character(len=*), intent(out) :: iomsg0
    integer :: ios0

    open(newunit=unit0,file=path,status='new',action='write', &
      form='formatted',iostat=ios0,iomsg=iomsg0)
    if (ios0 /= 0) call fail('CANNOT OPEN '//trim(path)//': '//trim(iomsg0))
  end subroutine open_table


  subroutine require_record(ptr,name,length_expected,type_expected,owner)
    type(c_ptr), intent(in) :: ptr
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: length_expected,type_expected
    integer :: length_found,type_found

    call LCMLEN(ptr,name,length_found,type_found)
    if ((length_found /= length_expected).or. &
        (type_found /= type_expected)) then
      write(0,'(A,1X,A,4(1X,I0))') trim(owner)//' INVALID RECORD', &
        trim(name),length_found,type_found,length_expected,type_expected
      call fail('RECORD CONTRACT FAILURE.')
    endif
  end subroutine require_record


  subroutine require_absent(ptr,name,owner)
    type(c_ptr), intent(in) :: ptr
    character(len=*), intent(in) :: name,owner
    integer :: length_found,type_found

    call LCMLEN(ptr,name,length_found,type_found)
    if (length_found /= 0) &
      call fail(trim(owner)//' FORBIDDEN RECORD '//trim(name)//' IS PRESENT.')
  end subroutine require_absent


  subroutine require_directory_item(list_ptr,index0,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail(trim(owner)//' LIST ITEM IS NOT A DIRECTORY.')
  end subroutine require_directory_item


  pure elemental integer(int32) function real32_bits(value)
    real(real32), intent(in) :: value

    real32_bits=transfer(value,0_int32)
  end function real32_bits


  pure elemental integer(int64) function real64_bits(value)
    real(real64), intent(in) :: value

    real64_bits=transfer(value,0_int64)
  end function real64_bits


  subroutine fail(message)
    character(len=*), intent(in) :: message

    write(0,'(A)') 'RAWSPOD3 ERROR: '//trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_spod3
