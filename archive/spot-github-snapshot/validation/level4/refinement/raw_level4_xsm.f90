program raw_level4_xsm
  ! Ganlib-only, read-only extraction for the frozen Level-4 refinement.
  !
  !   raw_level4_xsm flux FLUX.xsm TRACK.xsm OUT.tsv
  !   raw_level4_xsm heldout SYSTEM_R3.xsm SNAPSHOT5.xsm OUTDIR
  !
  ! The first mode exports a complete axial scalar flux.  The second mode
  ! exports the rank-three S3 basis and the two predeclared S5 held-out
  ! radial fluxes (archive items 2 and 4).  This program evaluates no
  ! acceptance criterion and calls no Dragon, SPOT, or transport routine.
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
  integer, parameter :: expected_modes=3
  integer, parameter :: expected_heldouts=2
  integer, parameter :: heldout_items(expected_heldouts)=[2,4]
  integer, parameter :: max_xsm_path=72
  character(len=1), parameter :: tab=achar(9)

  type :: axial_track_data
    integer :: state(nstate)=0
    integer :: nreg=0,nunk=0,nfloor=0,nsnap=0
    integer, allocatable :: key(:),material(:),snapshot(:)
    real(real32), allocatable :: area(:),dz(:),volume(:)
  end type axial_track_data

  type :: basis_data
    integer :: state(nstate)=0
    real(real32) :: volume(expected_regions)=0.0_real32
    real(real32) :: basis(expected_regions,expected_modes, &
      expected_groups)=0.0_real32
  end type basis_data

  type :: heldout_data
    integer :: key(expected_regions,expected_heldouts)=0
    real(real32) :: volume(expected_regions,expected_heldouts)=0.0_real32
    real(real32) :: phi(expected_regions,expected_groups, &
      expected_heldouts)=0.0_real32
  end type heldout_data

  character(len=32) :: mode
  character(len=1024) :: input1,input2,output
  type(axial_track_data) :: track
  type(basis_data) :: s3
  type(heldout_data) :: heldout

  if (command_argument_count() /= 4) call fail( &
    'FOUR ARGUMENTS EXPECTED: MODE INPUT1 INPUT2 OUTPUT.')
  call get_command_argument(1,mode)
  call get_command_argument(2,input1)
  call get_command_argument(3,input2)
  call get_command_argument(4,output)
  if ((len_trim(mode) == 0).or.(len_trim(input1) == 0).or. &
      (len_trim(input2) == 0).or.(len_trim(output) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')
  if ((len_trim(input1) > max_xsm_path).or. &
      (len_trim(input2) > max_xsm_path)) &
    call fail('XSM PATH ARGUMENT EXCEEDS GANLIB LIMIT.')

  select case (trim(mode))
  case ('flux')
    call load_axial_track(trim(input2),track)
    call write_axial_flux(trim(input1),track,trim(output))
  case ('heldout')
    call load_s3_basis(trim(input1),s3)
    call load_heldouts(trim(input2),s3,heldout)
    call write_heldout_tables(trim(output),s3,heldout)
  case default
    call fail('MODE MUST BE flux OR heldout.')
  end select

contains

  subroutine load_axial_track(path,data)
    character(len=*), intent(in) :: path
    type(axial_track_data), intent(out) :: data
    type(c_ptr) :: root
    character(len=12) :: signature,track_type
    integer :: radial,floor,flat,nmix2d
    real(real64) :: expected_volume,volume_bound

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'AXIAL TRACK')
    call require_record(root,'TRACK-TYPE',3,3,'AXIAL TRACK')
    call LCMGTC(root,'SIGNATURE',12,signature)
    call LCMGTC(root,'TRACK-TYPE',12,track_type)
    if (signature /= 'L_TRACK') call fail('AXIAL L_TRACK EXPECTED.')
    if (track_type /= 'SPOT') call fail('AXIAL SPOT TRACK EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'AXIAL TRACK')
    call LCMGET(root,'STATE-VECTOR',data%state)

    data%nreg=data%state(1)
    data%nunk=data%state(2)
    data%nfloor=data%state(7)
    data%nsnap=data%state(8)
    if ((data%nreg <= 0).or.(data%nunk <= 0).or. &
        (data%nfloor <= 0).or.(data%nsnap <= 0).or. &
        (data%state(4) <= 0).or. &
        (data%state(6) /= expected_regions).or. &
        (data%nreg /= expected_regions*data%nfloor).or. &
        (data%state(9) <= 0).or.(data%state(15) <= 0).or. &
        (data%state(16) <= 0).or. &
        (data%state(11) /= data%nreg*data%state(9)*data%state(16)).or. &
        (data%state(12) /= expected_regions*(data%nfloor+1)).or. &
        (data%nunk /= data%state(11)+data%state(12)+ &
         expected_regions*data%state(15)).or. &
        (mod(data%state(4),data%nsnap) /= 0)) &
      call fail('AXIAL TRACK DIMENSIONS OR SEGMENTS ARE INVALID.')
    nmix2d=data%state(4)/data%nsnap
    if (nmix2d <= 0) call fail('AXIAL TRACK MIXTURE BLOCK IS EMPTY.')

    call require_record(root,'KEYFLX',data%nreg,1,'AXIAL TRACK')
    call require_record(root,'MATCOD',data%nreg,1,'AXIAL TRACK')
    call require_record(root,'MAT1D',data%nfloor,1,'AXIAL TRACK')
    call require_record(root,'AREA2D',expected_regions,2,'AXIAL TRACK')
    call require_record(root,'VOL1D',data%nfloor,2,'AXIAL TRACK')
    call require_record(root,'VOLUME',data%nreg,2,'AXIAL TRACK')
    allocate(data%key(data%nreg),data%material(data%nreg))
    allocate(data%snapshot(data%nfloor),data%area(expected_regions))
    allocate(data%dz(data%nfloor),data%volume(data%nreg))
    call LCMGET(root,'KEYFLX',data%key)
    call LCMGET(root,'MATCOD',data%material)
    call LCMGET(root,'MAT1D',data%snapshot)
    call LCMGET(root,'AREA2D',data%area)
    call LCMGET(root,'VOL1D',data%dz)
    call LCMGET(root,'VOLUME',data%volume)

    if (any(data%snapshot < 1).or.any(data%snapshot > data%nsnap).or. &
        any(.not.ieee_is_finite(data%area)).or. &
        any(.not.ieee_is_finite(data%dz)).or. &
        any(.not.ieee_is_finite(data%volume)).or. &
        any(data%area <= 0.0_real32).or. &
        any(data%dz <= 0.0_real32).or. &
        any(data%volume <= 0.0_real32)) &
      call fail('AXIAL TRACK MAP OR GEOMETRY IS INVALID.')

    do radial=1,expected_regions
      do floor=1,data%nfloor
        flat=(radial-1)*data%nfloor+floor
        if (data%key(flat) /= &
            (flat-1)*data%state(9)*data%state(16)+1) &
          call fail('AXIAL KEYFLX LAYOUT IS INVALID.')
        if ((data%material(flat) < &
             (data%snapshot(floor)-1)*nmix2d+1).or. &
            (data%material(flat) > data%snapshot(floor)*nmix2d)) &
          call fail('AXIAL MATERIAL/SNAPSHOT LAYOUT IS INVALID.')
        expected_volume=real(data%area(radial),real64)* &
          real(data%dz(floor),real64)
        volume_bound=0.5_real64* &
          real(spacing(data%volume(flat)),real64)
        if (abs(real(data%volume(flat),real64)-expected_volume) > &
            volume_bound) &
          call fail('AXIAL VOLUME FAILS HALF-ULP EXTRUSION CHECK.')
      enddo
    enddo
    call LCMCL(root,1)
  end subroutine load_axial_track


  subroutine write_axial_flux(path,data,outpath)
    character(len=*), intent(in) :: path,outpath
    type(axial_track_data), intent(in) :: data
    type(c_ptr) :: root,flux_list
    character(len=12) :: signature
    integer :: state(nstate)
    integer :: unit0,ios,g,floor,radial,flat
    integer(int64) :: rows
    real(real32), allocatable :: unknown(:)
    character(len=512) :: iomsg

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'AXIAL FLUX')
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') call fail('AXIAL L_FLUX EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'AXIAL FLUX')
    call LCMGET(root,'STATE-VECTOR',state)
    if ((state(1) /= expected_groups).or.(state(2) /= data%nunk)) &
      call fail('AXIAL FLUX/TRACK DIMENSIONS DISAGREE.')
    call require_record(root,'FLUX',expected_groups,10,'AXIAL FLUX')
    flux_list=LCMGID(root,'FLUX')
    allocate(unknown(data%nunk))

    call open_table(unit0,outpath,iomsg)
    write(unit0,'(A)') 'group'//tab//'floor'//tab//'region'//tab// &
      'volume'//tab//'phi'
    rows=0_int64
    do g=1,expected_groups
      call require_list_item(flux_list,g,data%nunk,2,'AXIAL FLUX')
      call LCMGDL(flux_list,g,unknown)
      if (any(.not.ieee_is_finite(unknown))) &
        call fail('NON-FINITE AXIAL FLUX UNKNOWN.')
      do floor=1,data%nfloor
        do radial=1,expected_regions
          flat=(radial-1)*data%nfloor+floor
          write(unit0,'(I0,A,I0,A,I0,2(A,ES25.17E3))') &
            g,tab,floor,tab,radial, &
            tab,real(data%volume(flat),real64), &
            tab,real(unknown(data%key(flat)),real64)
          rows=rows+1_int64
        enddo
      enddo
    enddo
    close(unit0,iostat=ios)
    if (ios /= 0) call fail('FAILED TO CLOSE AXIAL FLUX TABLE.')
    call LCMCL(root,1)
    deallocate(unknown)

    if (rows /= int(expected_groups,int64)* &
        int(data%nfloor,int64)*int(expected_regions,int64)) &
      call fail('UNEXPECTED AXIAL FLUX ROW COUNT.')
    write(6,'(A,4(1X,I0))') 'RAWLEVEL4 FLUX DIMS',expected_groups, &
      data%nfloor,expected_regions,rows
    write(6,'(A)') 'RAWLEVEL4 FLUX COMPLETE'
  end subroutine write_axial_flux


  subroutine load_s3_basis(path,data)
    character(len=*), intent(in) :: path
    type(basis_data), intent(out) :: data
    type(c_ptr) :: root,groups,group_ptr
    character(len=12) :: signature
    character(len=96) :: label
    integer :: g,a,nreg0,nsnap0,nmode0
    integer :: rank_root(expected_groups)
    real(real32) :: volume_work(expected_regions)
    real(real32) :: basis_work(expected_regions,expected_modes)
    real(real32) :: coeff_work(expected_modes,expected_s3_snapshots)
    real(real64) :: sigma_root(expected_s3_snapshots,expected_groups)
    real(real64) :: sigma_work(expected_s3_snapshots)
    real(real64) :: rec_err,ortho,basis_norm

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'S3 RANK-3 SYSTEM')
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_PIJ') call fail('S3 L_PIJ SYSTEM EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'S3 RANK-3 SYSTEM')
    call LCMGET(root,'STATE-VECTOR',data%state)
    if ((data%state(8) /= expected_groups).or. &
        (data%state(14) /= 1)) &
      call fail('S3 SYSTEM STATE IS INVALID.')
    call require_record(root,'POD-RANK-G',expected_groups,1, &
      'S3 RANK-3 SYSTEM')
    call require_record(root,'POD-SIGMA-G', &
      expected_s3_snapshots*expected_groups,4,'S3 RANK-3 SYSTEM')
    call require_record(root,'GROUP',expected_groups,10, &
      'S3 RANK-3 SYSTEM')
    call LCMGET(root,'POD-RANK-G',rank_root)
    call LCMGET(root,'POD-SIGMA-G',sigma_root)
    if (any(rank_root /= expected_modes)) &
      call fail('S3 ROOT POD RANK IS NOT THREE.')
    if (any(.not.ieee_is_finite(sigma_root)).or. &
        any(sigma_root <= 0.0_real64)) &
      call fail('S3 ROOT SINGULAR VALUES ARE INVALID.')

    groups=LCMGID(root,'GROUP')
    do g=1,expected_groups
      write(label,'(A,1X,I0)') 'S3 GROUP',g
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
          (nmode0 /= expected_modes).or.(rank_root(g) /= nmode0)) &
        call fail(trim(label)//' DIMENSIONS ARE NOT S3 RANK THREE.')

      call require_record(group_ptr,'VOL2D',expected_regions,2,label)
      call require_record(group_ptr,'POD-BASIS', &
        expected_regions*expected_modes,2,label)
      call require_record(group_ptr,'POD-COEFF', &
        expected_modes*expected_s3_snapshots,2,label)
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
          any(sigma_work <= 0.0_real64).or. &
          (.not.ieee_is_finite(rec_err)).or.(rec_err < 0.0_real64).or. &
          (.not.ieee_is_finite(ortho)).or.(ortho < 0.0_real64)) &
        call fail(trim(label)//' POD RECORD IS INVALID.')
      if (any(real64_bits(sigma_work) /= &
              real64_bits(sigma_root(:,g)))) &
        call fail(trim(label)//' GROUP/ROOT SINGULAR VALUES DIFFER.')
      do a=1,expected_modes
        basis_norm=sum(real(volume_work,real64)* &
          real(basis_work(:,a),real64)**2)
        if ((.not.ieee_is_finite(basis_norm)).or. &
            (basis_norm <= 0.0_real64)) &
          call fail(trim(label)//' BASIS MODE HAS INVALID NORM.')
      enddo

      if (g == 1) then
        data%volume=volume_work
      else if (any(real32_bits(volume_work) /= &
                   real32_bits(data%volume))) then
        call fail('S3 VOL2D CHANGES BY GROUP.')
      endif
      data%basis(:,:,g)=basis_work
    enddo
    call LCMCL(root,1)
  end subroutine load_s3_basis


  subroutine load_heldouts(path,s3,data)
    character(len=*), intent(in) :: path
    type(basis_data), intent(in) :: s3
    type(heldout_data), intent(out) :: data
    type(c_ptr) :: root,tracks,fluxes,microlibs,systems
    type(c_ptr) :: track_ptr,flux_ptr,flux_list
    character(len=12) :: signature
    character(len=96) :: label
    integer :: listdim,h,item,g,r
    integer :: track_state(nstate),flux_state(nstate)
    integer :: material(expected_regions)
    real(real32), allocatable :: unknown(:)

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'S5 SNAPSHOT ARCHIVE')
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') &
      call fail('DIRECT S5 L_ARCHIVE EXPECTED.')
    call require_record(root,'LISTDIM',1,1,'S5 SNAPSHOT ARCHIVE')
    call LCMGET(root,'LISTDIM',listdim)
    if (listdim /= expected_s5_snapshots) &
      call fail('S5 ARCHIVE MUST CONTAIN FIVE SNAPSHOTS.')
    call require_record(root,'TRACK',expected_s5_snapshots,10, &
      'S5 SNAPSHOT ARCHIVE')
    call require_record(root,'MICROLIB2',expected_s5_snapshots,10, &
      'S5 SNAPSHOT ARCHIVE')
    call require_record(root,'SYSTEM',expected_s5_snapshots,10, &
      'S5 SNAPSHOT ARCHIVE')
    call require_record(root,'FLUX',expected_s5_snapshots,10, &
      'S5 SNAPSHOT ARCHIVE')
    tracks=LCMGID(root,'TRACK')
    microlibs=LCMGID(root,'MICROLIB2')
    systems=LCMGID(root,'SYSTEM')
    fluxes=LCMGID(root,'FLUX')
    do item=1,expected_s5_snapshots
      write(label,'(A,1X,I0)') 'S5 SNAPSHOT',item
      call require_directory_item(tracks,item,trim(label)//' TRACK')
      call require_directory_item(microlibs,item, &
        trim(label)//' MICROLIB2')
      call require_directory_item(systems,item,trim(label)//' SYSTEM')
      call require_directory_item(fluxes,item,trim(label)//' FLUX')
    enddo

    do h=1,expected_heldouts
      item=heldout_items(h)
      write(label,'(A,1X,I0)') 'S5 HELD-OUT SNAPSHOT',item
      track_ptr=LCMGIL(tracks,item)
      flux_ptr=LCMGIL(fluxes,item)
      call require_record(track_ptr,'SIGNATURE',3,3,label)
      call LCMGTC(track_ptr,'SIGNATURE',12,signature)
      if (signature /= 'L_TRACK') &
        call fail(trim(label)//' L_TRACK EXPECTED.')
      call require_record(track_ptr,'STATE-VECTOR',nstate,1,label)
      call LCMGET(track_ptr,'STATE-VECTOR',track_state)
      if ((track_state(1) /= expected_regions).or. &
          (track_state(2) <= 0).or.(track_state(4) <= 0)) &
        call fail(trim(label)//' TRACK DIMENSIONS ARE INVALID.')
      call require_record(track_ptr,'MATCOD',expected_regions,1,label)
      call require_record(track_ptr,'KEYFLX',expected_regions,1,label)
      call require_record(track_ptr,'VOLUME',expected_regions,2,label)
      call LCMGET(track_ptr,'MATCOD',material)
      call LCMGET(track_ptr,'KEYFLX',data%key(:,h))
      call LCMGET(track_ptr,'VOLUME',data%volume(:,h))
      if (any(material < 1).or.any(material > track_state(4)).or. &
          any(data%key(:,h) < 1).or. &
          any(data%key(:,h) > track_state(2)).or. &
          any(.not.ieee_is_finite(data%volume(:,h))).or. &
          any(data%volume(:,h) <= 0.0_real32)) &
        call fail(trim(label)//' TRACK MAP OR VOLUME IS INVALID.')
      call require_unique_keys(data%key(:,h),label)
      if (any(real32_bits(data%volume(:,h)) /= &
              real32_bits(s3%volume))) &
        call fail(trim(label)//' VOLUME DOES NOT MATCH S3 VOL2D.')

      call require_record(flux_ptr,'SIGNATURE',3,3,label)
      call LCMGTC(flux_ptr,'SIGNATURE',12,signature)
      if (signature /= 'L_FLUX') &
        call fail(trim(label)//' L_FLUX EXPECTED.')
      call require_record(flux_ptr,'STATE-VECTOR',nstate,1,label)
      call LCMGET(flux_ptr,'STATE-VECTOR',flux_state)
      if ((flux_state(1) /= expected_groups).or. &
          (flux_state(2) /= track_state(2))) &
        call fail(trim(label)//' FLUX/TRACK DIMENSIONS DISAGREE.')
      call require_record(flux_ptr,'FLUX',expected_groups,10,label)
      flux_list=LCMGID(flux_ptr,'FLUX')
      allocate(unknown(track_state(2)))
      do g=1,expected_groups
        call require_list_item(flux_list,g,track_state(2),2,label)
        call LCMGDL(flux_list,g,unknown)
        if (any(.not.ieee_is_finite(unknown))) &
          call fail(trim(label)//' HAS NON-FINITE FLUX UNKNOWN.')
        do r=1,expected_regions
          data%phi(r,g,h)=unknown(data%key(r,h))
        enddo
      enddo
      deallocate(unknown)
    enddo
    if (any(data%key(:,1) /= data%key(:,2))) &
      call fail('HELD-OUT KEYFLX LAYOUTS DIFFER.')
    if (any(real32_bits(data%volume(:,1)) /= &
            real32_bits(data%volume(:,2)))) &
      call fail('HELD-OUT VOLUMES DIFFER.')
    call LCMCL(root,1)
  end subroutine load_heldouts


  subroutine write_heldout_tables(outdir,s3,data)
    character(len=*), intent(in) :: outdir
    type(basis_data), intent(in) :: s3
    type(heldout_data), intent(in) :: data
    integer :: basis_unit,heldout_unit,ios,g,r,h
    integer(int64) :: basis_rows,heldout_rows
    character(len=512) :: iomsg

    call open_table(basis_unit,trim(outdir)//'/basis.tsv',iomsg)
    write(basis_unit,'(A)') &
      'group'//tab//'region'//tab//'volume'//tab// &
      'b1'//tab//'b2'//tab//'b3'
    basis_rows=0_int64
    do g=1,expected_groups
      do r=1,expected_regions
        write(basis_unit,'(I0,A,I0,4(A,ES25.17E3))') &
          g,tab,r,tab,real(s3%volume(r),real64), &
          tab,real(s3%basis(r,1,g),real64), &
          tab,real(s3%basis(r,2,g),real64), &
          tab,real(s3%basis(r,3,g),real64)
        basis_rows=basis_rows+1_int64
      enddo
    enddo
    close(basis_unit,iostat=ios)
    if (ios /= 0) call fail('FAILED TO CLOSE basis.tsv.')

    call open_table(heldout_unit,trim(outdir)//'/heldout.tsv',iomsg)
    write(heldout_unit,'(A)') &
      'snapshot'//tab//'group'//tab//'region'//tab//'phi'
    heldout_rows=0_int64
    do h=1,expected_heldouts
      do g=1,expected_groups
        do r=1,expected_regions
          write(heldout_unit,'(I0,A,I0,A,I0,A,ES25.17E3)') &
            heldout_items(h),tab,g,tab,r,tab, &
            real(data%phi(r,g,h),real64)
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
    write(6,'(A,4(1X,I0))') 'RAWLEVEL4 HELDOUT DIMS', &
      expected_groups,expected_regions,basis_rows,heldout_rows
    write(6,'(A)') 'RAWLEVEL4 HELDOUT COMPLETE'
  end subroutine write_heldout_tables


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

    write(0,'(A)') 'RAWLEVEL4 ERROR: '//trim(message)
    error stop 2
  end subroutine fail

end program raw_level4_xsm
