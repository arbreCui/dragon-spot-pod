program raw_rank1_heldout_xsm
  ! Ganlib-only, read-only extraction for the fixed-rank-one Level-4 study.
  !
  !   raw_rank1_heldout_xsm SYSTEM_R1 SNAPSHOT3 SNAPSHOT5 OUTDIR
  !
  ! The S3 training snapshots must be bit-identical to S5 items 1, 3,
  ! and 5 before the rank-one basis or held-out S5 items 2 and 4 are
  ! exported.  This program evaluates no scientific acceptance criterion
  ! and calls no Dragon, SPOT, or transport routine.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_regions=8
  integer, parameter :: expected_s3_snapshots=3
  integer, parameter :: expected_s5_snapshots=5
  integer, parameter :: expected_rank=1
  integer, parameter :: expected_heldouts=2
  integer, parameter :: s3_to_s5(expected_s3_snapshots)=[1,3,5]
  integer, parameter :: heldout_items(expected_heldouts)=[2,4]
  integer, parameter :: max_xsm_path=72
  character(len=1), parameter :: tab=achar(9)

  type :: basis_data
    integer :: state(nstate)=0
    real(real32) :: volume(expected_regions)=0.0_real32
    real(real32) :: basis(expected_regions,expected_groups)=0.0_real32
  end type basis_data

  type :: archive_data
    integer :: nsnap=0
    integer, allocatable :: nunk(:)
    integer, allocatable :: key(:,:)
    real(real32), allocatable :: volume(:,:)
    real(real32), allocatable :: phi(:,:,:)
  end type archive_data

  character(len=1024) :: system_path,snapshot3_path,snapshot5_path,outdir
  type(basis_data) :: s3_basis
  type(archive_data) :: s3_archive,s5_archive

  if (command_argument_count() /= 4) call fail( &
    'FOUR ARGUMENTS EXPECTED: SYSTEM_R1 SNAPSHOT3 SNAPSHOT5 OUTDIR.')
  call get_command_argument(1,system_path)
  call get_command_argument(2,snapshot3_path)
  call get_command_argument(3,snapshot5_path)
  call get_command_argument(4,outdir)
  if ((len_trim(system_path) == 0).or. &
      (len_trim(snapshot3_path) == 0).or. &
      (len_trim(snapshot5_path) == 0).or.(len_trim(outdir) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')
  if ((len_trim(system_path) > max_xsm_path).or. &
      (len_trim(snapshot3_path) > max_xsm_path).or. &
      (len_trim(snapshot5_path) > max_xsm_path)) &
    call fail('XSM PATH ARGUMENT EXCEEDS GANLIB LIMIT.')

  call load_rank1_basis(trim(system_path),s3_basis)
  call load_archive(trim(snapshot3_path),expected_s3_snapshots, &
    s3_basis,s3_archive,'S3 ARCHIVE')
  call load_archive(trim(snapshot5_path),expected_s5_snapshots, &
    s3_basis,s5_archive,'S5 ARCHIVE')
  call require_training_equivalence(s3_archive,s5_archive)
  call write_tables(trim(outdir),s3_basis,s5_archive)

contains

  subroutine load_rank1_basis(path,data)
    character(len=*), intent(in) :: path
    type(basis_data), intent(out) :: data
    type(c_ptr) :: root,groups,group_ptr
    character(len=12) :: signature
    character(len=96) :: label
    integer :: g,nreg0,nsnap0,nmode0
    integer :: rank_root(expected_groups)
    real(real32) :: volume_work(expected_regions)
    real(real32) :: basis_work(expected_regions)
    real(real32) :: coeff_work(expected_s3_snapshots)
    real(real64) :: sigma_root(expected_s3_snapshots,expected_groups)
    real(real64) :: sigma_work(expected_s3_snapshots)
    real(real64) :: rec_err,ortho,basis_norm

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'S3 RANK-1 SYSTEM')
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_PIJ') call fail('S3 L_PIJ SYSTEM EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'S3 RANK-1 SYSTEM')
    call LCMGET(root,'STATE-VECTOR',data%state)
    if ((data%state(8) /= expected_groups).or. &
        (data%state(14) /= 1)) &
      call fail('S3 RANK-1 SYSTEM STATE IS INVALID.')
    call require_record(root,'POD-RANK-G',expected_groups,1, &
      'S3 RANK-1 SYSTEM')
    call require_record(root,'POD-SIGMA-G', &
      expected_s3_snapshots*expected_groups,4,'S3 RANK-1 SYSTEM')
    call require_record(root,'GROUP',expected_groups,10, &
      'S3 RANK-1 SYSTEM')
    call LCMGET(root,'POD-RANK-G',rank_root)
    call LCMGET(root,'POD-SIGMA-G',sigma_root)
    if (any(rank_root /= expected_rank)) &
      call fail('S3 ROOT POD RANK IS NOT ONE.')
    if (any(.not.ieee_is_finite(sigma_root)).or. &
        any(sigma_root < 0.0_real64).or. &
        any(sigma_root(1,:) <= 0.0_real64)) &
      call fail('S3 ROOT SINGULAR VALUES ARE INVALID.')

    groups=LCMGID(root,'GROUP')
    do g=1,expected_groups
      write(label,'(A,1X,I0)') 'S3 RANK-1 GROUP',g
      call require_directory_item(groups,g,label)
      group_ptr=LCMGIL(groups,g)
      call require_record(group_ptr,'NREG2D',1,1,label)
      call require_record(group_ptr,'NSNAP',1,1,label)
      call require_record(group_ptr,'POD-NMODE',1,1,label)
      call LCMGET(group_ptr,'NREG2D',nreg0)
      call LCMGET(group_ptr,'NSNAP',nsnap0)
      call LCMGET(group_ptr,'POD-NMODE',nmode0)
      if ((nreg0 /= expected_regions).or. &
          (nsnap0 /= expected_s3_snapshots).or. &
          (nmode0 /= expected_rank).or.(rank_root(g) /= nmode0)) &
        call fail(trim(label)//' DIMENSIONS ARE NOT S3 RANK ONE.')

      call require_record(group_ptr,'VOL2D',expected_regions,2,label)
      call require_record(group_ptr,'POD-BASIS',expected_regions,2,label)
      call require_record(group_ptr,'POD-COEFF', &
        expected_s3_snapshots,2,label)
      call require_record(group_ptr,'POD-SIGMA', &
        expected_s3_snapshots,4,label)
      call require_record(group_ptr,'POD-REC-ERR',1,4,label)
      call require_record(group_ptr,'POD-ORTHO',1,4,label)
      call LCMGET(group_ptr,'VOL2D',volume_work)
      call LCMGET(group_ptr,'POD-BASIS',basis_work)
      call LCMGET(group_ptr,'POD-COEFF',coeff_work)
      call LCMGET(group_ptr,'POD-SIGMA',sigma_work)
      call LCMGET(group_ptr,'POD-REC-ERR',rec_err)
      call LCMGET(group_ptr,'POD-ORTHO',ortho)
      if (any(.not.ieee_is_finite(volume_work)).or. &
          any(volume_work <= 0.0_real32).or. &
          any(.not.ieee_is_finite(basis_work)).or. &
          any(.not.ieee_is_finite(coeff_work)).or. &
          any(.not.ieee_is_finite(sigma_work)).or. &
          any(sigma_work < 0.0_real64).or. &
          (sigma_work(1) <= 0.0_real64).or. &
          (.not.ieee_is_finite(rec_err)).or.(rec_err < 0.0_real64).or. &
          (.not.ieee_is_finite(ortho)).or.(ortho < 0.0_real64)) &
        call fail(trim(label)//' POD RECORD IS INVALID.')
      if (any(real64_bits(sigma_work) /= &
              real64_bits(sigma_root(:,g)))) &
        call fail(trim(label)//' GROUP/ROOT SINGULAR VALUES DIFFER.')
      basis_norm=sum(real(volume_work,real64)* &
        real(basis_work,real64)**2)
      if ((.not.ieee_is_finite(basis_norm)).or. &
          (basis_norm <= 0.0_real64)) &
        call fail(trim(label)//' BASIS HAS INVALID NORM.')

      if (g == 1) then
        data%volume=volume_work
      else if (any(real32_bits(volume_work) /= &
                   real32_bits(data%volume))) then
        call fail('S3 VOL2D CHANGES BY GROUP.')
      endif
      data%basis(:,g)=basis_work
    enddo
    call LCMCL(root,1)
  end subroutine load_rank1_basis


  subroutine load_archive(path,expected_snapshots,basis,data,owner)
    character(len=*), intent(in) :: path,owner
    integer, intent(in) :: expected_snapshots
    type(basis_data), intent(in) :: basis
    type(archive_data), intent(out) :: data
    type(c_ptr) :: root,tracks,fluxes,microlibs,systems
    type(c_ptr) :: track_ptr,flux_ptr,flux_list
    character(len=12) :: signature
    character(len=96) :: label
    integer :: listdim,item,g,r
    integer :: track_state(nstate),flux_state(nstate)
    integer :: material(expected_regions)
    real(real32), allocatable :: unknown(:)

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,owner)
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') &
      call fail(trim(owner)//' DIRECT L_ARCHIVE EXPECTED.')
    call require_record(root,'LISTDIM',1,1,owner)
    call LCMGET(root,'LISTDIM',listdim)
    if (listdim /= expected_snapshots) &
      call fail(trim(owner)//' SNAPSHOT COUNT IS INVALID.')
    call require_record(root,'TRACK',expected_snapshots,10,owner)
    call require_record(root,'MICROLIB2',expected_snapshots,10,owner)
    call require_record(root,'SYSTEM',expected_snapshots,10,owner)
    call require_record(root,'FLUX',expected_snapshots,10,owner)
    tracks=LCMGID(root,'TRACK')
    microlibs=LCMGID(root,'MICROLIB2')
    systems=LCMGID(root,'SYSTEM')
    fluxes=LCMGID(root,'FLUX')

    data%nsnap=expected_snapshots
    allocate(data%nunk(data%nsnap))
    allocate(data%key(expected_regions,data%nsnap))
    allocate(data%volume(expected_regions,data%nsnap))
    allocate(data%phi(expected_regions,expected_groups,data%nsnap))

    do item=1,data%nsnap
      write(label,'(A,1X,I0)') trim(owner)//' SNAPSHOT',item
      call require_directory_item(tracks,item,trim(label)//' TRACK')
      call require_directory_item(microlibs,item, &
        trim(label)//' MICROLIB2')
      call require_directory_item(systems,item,trim(label)//' SYSTEM')
      call require_directory_item(fluxes,item,trim(label)//' FLUX')
      track_ptr=LCMGIL(tracks,item)
      flux_ptr=LCMGIL(fluxes,item)

      call require_record(track_ptr,'SIGNATURE',3,3,label)
      call LCMGTC(track_ptr,'SIGNATURE',12,signature)
      if (signature /= 'L_TRACK') &
        call fail(trim(label)//' L_TRACK EXPECTED.')
      call require_record(track_ptr,'STATE-VECTOR',nstate,1,label)
      call LCMGET(track_ptr,'STATE-VECTOR',track_state)
      data%nunk(item)=track_state(2)
      if ((track_state(1) /= expected_regions).or. &
          (data%nunk(item) <= 0).or.(track_state(4) <= 0)) &
        call fail(trim(label)//' TRACK DIMENSIONS ARE INVALID.')
      call require_record(track_ptr,'MATCOD',expected_regions,1,label)
      call require_record(track_ptr,'KEYFLX',expected_regions,1,label)
      call require_record(track_ptr,'VOLUME',expected_regions,2,label)
      call LCMGET(track_ptr,'MATCOD',material)
      call LCMGET(track_ptr,'KEYFLX',data%key(:,item))
      call LCMGET(track_ptr,'VOLUME',data%volume(:,item))
      if (any(material < 1).or.any(material > track_state(4)).or. &
          any(data%key(:,item) < 1).or. &
          any(data%key(:,item) > data%nunk(item)).or. &
          any(.not.ieee_is_finite(data%volume(:,item))).or. &
          any(data%volume(:,item) <= 0.0_real32)) &
        call fail(trim(label)//' TRACK MAP OR VOLUME IS INVALID.')
      call require_unique_keys(data%key(:,item),label)
      if (any(real32_bits(data%volume(:,item)) /= &
              real32_bits(basis%volume))) &
        call fail(trim(label)//' VOLUME DOES NOT MATCH S3 VOL2D.')

      call require_record(flux_ptr,'SIGNATURE',3,3,label)
      call LCMGTC(flux_ptr,'SIGNATURE',12,signature)
      if (signature /= 'L_FLUX') &
        call fail(trim(label)//' L_FLUX EXPECTED.')
      call require_record(flux_ptr,'STATE-VECTOR',nstate,1,label)
      call LCMGET(flux_ptr,'STATE-VECTOR',flux_state)
      if ((flux_state(1) /= expected_groups).or. &
          (flux_state(2) /= data%nunk(item))) &
        call fail(trim(label)//' FLUX/TRACK DIMENSIONS DISAGREE.')
      call require_record(flux_ptr,'FLUX',expected_groups,10,label)
      flux_list=LCMGID(flux_ptr,'FLUX')
      allocate(unknown(data%nunk(item)))
      do g=1,expected_groups
        call require_list_item(flux_list,g,data%nunk(item),2,label)
        call LCMGDL(flux_list,g,unknown)
        if (any(.not.ieee_is_finite(unknown))) &
          call fail(trim(label)//' HAS NON-FINITE FLUX UNKNOWN.')
        do r=1,expected_regions
          data%phi(r,g,item)=unknown(data%key(r,item))
        enddo
      enddo
      deallocate(unknown)
    enddo
    call LCMCL(root,1)
  end subroutine load_archive


  subroutine require_training_equivalence(s3,s5)
    type(archive_data), intent(in) :: s3,s5
    integer :: item3,item5
    character(len=96) :: label

    if ((s3%nsnap /= expected_s3_snapshots).or. &
        (s5%nsnap /= expected_s5_snapshots)) &
      call fail('TRAINING ARCHIVE COUNTS ARE INVALID.')
    do item3=1,expected_s3_snapshots
      item5=s3_to_s5(item3)
      write(label,'(A,I0,A,I0)') 'S3 ITEM ',item3,' / S5 ITEM ',item5
      if (s3%nunk(item3) /= s5%nunk(item5)) &
        call fail(trim(label)//' UNKNOWN COUNTS DIFFER.')
      if (any(s3%key(:,item3) /= s5%key(:,item5))) &
        call fail(trim(label)//' KEYFLX VALUES DIFFER.')
      if (any(real32_bits(s3%volume(:,item3)) /= &
              real32_bits(s5%volume(:,item5)))) &
        call fail(trim(label)//' VOLUME VALUES DIFFER.')
      if (any(real32_bits(s3%phi(:,:,item3)) /= &
              real32_bits(s5%phi(:,:,item5)))) &
        call fail(trim(label)//' SCALAR FLUX VALUES DIFFER.')
    enddo
  end subroutine require_training_equivalence


  subroutine write_tables(output_dir,basis,s5)
    character(len=*), intent(in) :: output_dir
    type(basis_data), intent(in) :: basis
    type(archive_data), intent(in) :: s5
    integer :: basis_unit,heldout_unit,ios,g,r,h,item
    integer(int64) :: basis_rows,heldout_rows
    character(len=512) :: iomsg

    call open_table(basis_unit,trim(output_dir)//'/basis.tsv',iomsg)
    write(basis_unit,'(A)') &
      'group'//tab//'region'//tab//'volume'//tab//'b1'
    basis_rows=0_int64
    do g=1,expected_groups
      do r=1,expected_regions
        write(basis_unit,'(I0,A,I0,2(A,ES25.17E3))') &
          g,tab,r,tab,real(basis%volume(r),real64), &
          tab,real(basis%basis(r,g),real64)
        basis_rows=basis_rows+1_int64
      enddo
    enddo
    close(basis_unit,iostat=ios)
    if (ios /= 0) call fail('FAILED TO CLOSE basis.tsv.')

    call open_table(heldout_unit,trim(output_dir)//'/heldout.tsv',iomsg)
    write(heldout_unit,'(A)') &
      'snapshot'//tab//'group'//tab//'region'//tab//'phi'
    heldout_rows=0_int64
    do h=1,expected_heldouts
      item=heldout_items(h)
      do g=1,expected_groups
        do r=1,expected_regions
          write(heldout_unit,'(I0,A,I0,A,I0,A,ES25.17E3)') &
            item,tab,g,tab,r,tab,real(s5%phi(r,g,item),real64)
          heldout_rows=heldout_rows+1_int64
        enddo
      enddo
    enddo
    close(heldout_unit,iostat=ios)
    if (ios /= 0) call fail('FAILED TO CLOSE heldout.tsv.')

    if (basis_rows /= int(expected_groups*expected_regions,int64)) &
      call fail('UNEXPECTED basis.tsv ROW COUNT.')
    if (heldout_rows /= int(expected_heldouts*expected_groups* &
        expected_regions,int64)) &
      call fail('UNEXPECTED heldout.tsv ROW COUNT.')
    write(6,'(A,4(1X,I0))') 'RAWRANK1HELDOUT DIMS', &
      expected_groups,expected_regions,basis_rows,heldout_rows
    write(6,'(A,3(1X,I0))') 'RAWRANK1HELDOUT TRAINING-EQUIVALENCE', &
      expected_s3_snapshots,expected_groups,expected_regions
    write(6,'(A)') 'RAWRANK1HELDOUT COMPLETE'
  end subroutine write_tables


  subroutine require_unique_keys(keys,owner)
    integer, intent(in) :: keys(:)
    character(len=*), intent(in) :: owner
    integer :: left,right

    do left=1,size(keys)-1
      do right=left+1,size(keys)
        if (keys(left) == keys(right)) &
          call fail(trim(owner)//' KEYFLX VALUES ARE NOT UNIQUE.')
      enddo
    enddo
  end subroutine require_unique_keys


  subroutine open_table(unit0,path,iomsg0)
    integer, intent(out) :: unit0
    character(len=*), intent(in) :: path
    character(len=*), intent(out) :: iomsg0
    integer :: ios0

    open(newunit=unit0,file=path,status='new',action='write', &
      form='formatted',iostat=ios0,iomsg=iomsg0)
    if (ios0 /= 0) &
      call fail('CANNOT CREATE '//trim(path)//': '//trim(iomsg0))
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


  subroutine require_directory_item(list_ptr,index0,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail(trim(owner)//' LIST ITEM IS NOT A DIRECTORY.')
  end subroutine require_directory_item


  subroutine require_list_item(list_ptr,index0,length_expected, &
      type_expected,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0,length_expected,type_expected
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= length_expected).or. &
        (type_found /= type_expected)) then
      write(0,'(A,1X,I0,4(1X,I0))') &
        trim(owner)//' INVALID LIST ITEM',index0,length_found,type_found, &
        length_expected,type_expected
      call fail('LIST ITEM CONTRACT FAILURE.')
    endif
  end subroutine require_list_item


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

    write(0,'(A)') 'RAWRANK1HELDOUT ERROR: '//trim(message)
    error stop 2
  end subroutine fail

end program raw_rank1_heldout_xsm
