program raw_xsm_rhs
  ! Ganlib-only, read-only reconstruction of the frozen radial source/RHS
  ! used by x7->x8 and x8->x9.  This program performs no transport solve,
  ! applies no fitted coefficient, and never mutates an LCM/XSM object.
  !
  ! raw_xsm_rhs AX7 TRACK_AX X8_PRE AX8 X9_PRE OUTDIR
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_planes=3
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_regions=8
  character(len=1), parameter :: tab=achar(9)

  type :: global_track_data
    integer :: nreg=0
    integer :: nunk=0
    integer :: nreg2d=0
    integer :: nfloor=0
    integer :: nsnap=0
    integer, allocatable :: key(:)
    integer, allocatable :: mat1d(:)
    real(real32), allocatable :: volume(:)
  end type global_track_data

  type :: radial_step_data
    integer :: nreg=0
    integer :: nunk=0
    integer :: nmix=0
    integer :: nfis=0
    real(real32) :: keff=0.0_real32
    integer, allocatable :: mat(:,:)
    integer, allocatable :: key(:,:)
    real(real32), allocatable :: volume(:,:)
    real(real32), allocatable :: old(:,:,:)
    real(real32), allocatable :: phi(:,:,:)
    real(real32), allocatable :: tx(:,:,:)
    real(real32), allocatable :: s0(:,:,:)
    real(real32), allocatable :: leak(:,:)
    real(real32), allocatable :: qf(:,:,:)
    real(real32), allocatable :: sour(:,:,:)
    real(real32), allocatable :: scatter_final(:,:,:)
    real(real32) :: stored_l2(expected_planes)=0.0_real32
    real(real32) :: stored_max(expected_planes)=0.0_real32
    real(real32) :: stored_rbal(expected_planes)=0.0_real32
    real(real32) :: stored_min(expected_planes)=0.0_real32
    real(real32) :: stored_qsum(expected_planes)=0.0_real32
    real(real32) :: calc_l2(expected_planes)=0.0_real32
    real(real32) :: calc_max(expected_planes)=0.0_real32
    real(real32) :: calc_rbal(expected_planes)=0.0_real32
    real(real32) :: calc_min(expected_planes)=0.0_real32
    real(real32) :: calc_qsum(expected_planes)=0.0_real32
  end type radial_step_data

  character(len=1024) :: ax7_path,track_path,pre8_path
  character(len=1024) :: ax8_path,pre9_path,outdir
  type(global_track_data) :: track
  type(radial_step_data) :: step8,step9
  integer :: unit_cells,ios,p,g,r,material,index0
  integer(int64) :: rows
  real(real64) :: values(17)
  character(len=2048) :: iomsg

  if (command_argument_count() /= 6) &
    call fail('SIX ARGUMENTS EXPECTED: AX7 TRACK AX8PRE AX8 AX9PRE OUTDIR.')
  call get_command_argument(1,ax7_path)
  call get_command_argument(2,track_path)
  call get_command_argument(3,pre8_path)
  call get_command_argument(4,ax8_path)
  call get_command_argument(5,pre9_path)
  call get_command_argument(6,outdir)
  if ((len_trim(ax7_path) == 0).or.(len_trim(track_path) == 0).or. &
      (len_trim(pre8_path) == 0).or.(len_trim(ax8_path) == 0).or. &
      (len_trim(pre9_path) == 0).or.(len_trim(outdir) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')

  call load_global_track(trim(track_path),track)
  call load_step(trim(ax7_path),trim(pre8_path),track,step8,'STEP8')
  call load_step(trim(ax8_path),trim(pre9_path),track,step9,'STEP9')
  call compare_steps(step8,step9)

  open(newunit=unit_cells,file=trim(outdir)//'/cells.tsv', &
    status='replace',action='write',form='formatted',iostat=ios,iomsg=iomsg)
  if (ios /= 0) call fail('CANNOT OPEN cells.tsv: '//trim(iomsg))
  write(unit_cells,'(A)') &
    'plane'//tab//'group'//tab//'region'//tab//'material'//tab// &
    'volume'//tab//'phi_old8'//tab//'phi8'//tab//'tx8'//tab//'s0_8'// &
    tab//'leak8_in'//tab//'qf8'//tab//'sour8'//tab//'scatter_final8'// &
    tab//'phi_old9'//tab//'phi9'//tab//'tx9'//tab//'s0_9'//tab// &
    'leak9_in'//tab//'qf9'//tab//'sour9'//tab//'scatter_final9'

  rows=0_int64
  do p=1,expected_planes
    do g=1,expected_groups
      do r=1,expected_regions
        material=step8%mat(p,r)
        if (material <= 0) cycle
        values=[ &
          real(step8%volume(p,r),real64), &
          real(step8%old(p,r,g),real64), &
          real(step8%phi(p,r,g),real64), &
          real(step8%tx(p,r,g),real64), &
          real(step8%s0(p,r,g),real64), &
          real(step8%leak(p,g),real64), &
          real(step8%qf(p,r,g),real64), &
          real(step8%sour(p,r,g),real64), &
          real(step8%scatter_final(p,r,g),real64), &
          real(step9%old(p,r,g),real64), &
          real(step9%phi(p,r,g),real64), &
          real(step9%tx(p,r,g),real64), &
          real(step9%s0(p,r,g),real64), &
          real(step9%leak(p,g),real64), &
          real(step9%qf(p,r,g),real64), &
          real(step9%sour(p,r,g),real64), &
          real(step9%scatter_final(p,r,g),real64)]
        write(unit_cells,'(I0,A,I0,A,I0,A,I0)',advance='no') &
          p,tab,g,tab,r,tab,material
        do index0=1,size(values)
          write(unit_cells,'(A,ES25.17E3)',advance='no') tab,values(index0)
        enddo
        write(unit_cells,'()')
        rows=rows+1_int64
      enddo
    enddo
  enddo
  close(unit_cells,iostat=ios)
  if (ios /= 0) call fail('FAILED TO CLOSE cells.tsv.')
  if (rows /= int(expected_planes*expected_regions*expected_groups,int64)) &
    call fail('UNEXPECTED cells.tsv ROW COUNT.')

  write(6,'(A,4(1X,I0))') 'RAWRHS DIMS',expected_planes, &
    expected_groups,expected_regions,rows
  write(6,'(A,2(1X,ES25.17E3))') 'RAWRHS K', &
    real(step8%keff,real64),real(step9%keff,real64)
  call print_anchors(8,step8)
  call print_anchors(9,step9)
  write(6,'(A)') 'RAWRHS COMPLETE'

contains

  subroutine load_global_track(path,data)
    character(len=*), intent(in) :: path
    type(global_track_data), intent(out) :: data
    type(c_ptr) :: root
    integer :: state(nstate)
    character(len=12) :: signature,track_type

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'GLOBAL TRACK')
    call LCMGTC(root,'SIGNATURE',12,signature)
    if (signature /= 'L_TRACK') call fail('GLOBAL L_TRACK EXPECTED.')
    call require_record(root,'TRACK-TYPE',3,3,'GLOBAL TRACK')
    call LCMGTC(root,'TRACK-TYPE',12,track_type)
    if (track_type /= 'SPOT') call fail('GLOBAL SPOT TRACK EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'GLOBAL TRACK')
    call LCMGET(root,'STATE-VECTOR',state)
    data%nreg=state(1)
    data%nunk=state(2)
    data%nreg2d=state(6)
    data%nfloor=state(7)
    data%nsnap=state(8)
    if ((data%nreg /= 480).or.(data%nunk /= 1992).or. &
        (data%nreg2d /= expected_regions).or.(data%nfloor /= 60).or. &
        (data%nsnap /= expected_planes).or. &
        (data%nreg /= data%nreg2d*data%nfloor)) &
      call fail('UNEXPECTED GLOBAL TRACK DIMENSIONS.')
    allocate(data%key(data%nreg),data%mat1d(data%nfloor), &
      data%volume(data%nreg))
    call require_record(root,'KEYFLX',data%nreg,1,'GLOBAL TRACK')
    call require_record(root,'MAT1D',data%nfloor,1,'GLOBAL TRACK')
    call require_record(root,'VOLUME',data%nreg,2,'GLOBAL TRACK')
    call LCMGET(root,'KEYFLX',data%key)
    call LCMGET(root,'MAT1D',data%mat1d)
    call LCMGET(root,'VOLUME',data%volume)
    if (any(.not.ieee_is_finite(data%volume)).or. &
        any(data%volume <= 0.0_real32)) &
      call fail('INVALID GLOBAL TRACK VOLUME.')
    call LCMCL(root,1)
  end subroutine load_global_track


  subroutine load_step(axial_path,pre_path,gtrack,data,owner)
    character(len=*), intent(in) :: axial_path,pre_path,owner
    type(global_track_data), intent(in) :: gtrack
    type(radial_step_data), intent(out) :: data
    type(c_ptr) :: axroot,preroot,outer,archive
    type(c_ptr) :: tracks,fluxes,systems,libraries
    type(c_ptr) :: track3,trackp,fluxp,systemp,libraryp
    type(c_ptr) :: axflux,flux_list,sour_list,groups,sys_groups
    type(c_ptr) :: macro,macro_groups,group_ptr,sys_group
    integer :: axstate(nstate),tstate(nstate),fstate(nstate),mstate(nstate)
    integer :: p0,g0,r0,f0,jg,ifis,ibm,jnd,ireg,iunk
    integer :: length_found,type_found,scat_len
    integer, allocatable :: mat_ref(:),key_ref(:),key_anis_ref(:)
    integer, allocatable :: mat_work(:),key_work(:),key_anis_work(:)
    integer, allocatable :: njj(:),ijj(:),ipos(:)
    real(real32), allocatable :: volume_ref(:),volume_work(:)
    real(real32), allocatable :: uax(:),unknown(:),work_group(:)
    real(real32), allocatable :: txmix(:),s0mix(:),s0xmix(:)
    real(real32), allocatable :: leak_system(:),leak_flux(:),qint(:)
    real(real32), allocatable :: chi(:,:,:),nufis(:,:,:)
    real(real32), allocatable :: scat(:)
    real(real32) :: weight,projected,fis
    character(len=12) :: signature
    character(len=80) :: label

    call LCMOP(preroot,pre_path,2,2,0)
    call require_record(preroot,'SIGNATURE',3,3,owner)
    call LCMGTC(preroot,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') call fail(trim(owner)//' OUTER ARCHIVE EXPECTED.')
    call require_record(preroot,'SNAP',1,10,owner)
    outer=LCMGID(preroot,'SNAP')
    call require_directory_item(outer,1,trim(owner)//' SNAP')
    archive=LCMGIL(outer,1)
    call require_record(archive,'SIGNATURE',3,3,owner)
    call LCMGTC(archive,'SIGNATURE',12,signature)
    if (signature /= 'L_ARCHIVE') call fail(trim(owner)//' INNER ARCHIVE EXPECTED.')
    call require_record(archive,'LISTDIM',1,1,owner)
    call LCMGET(archive,'LISTDIM',length_found)
    if (length_found /= expected_planes) call fail(trim(owner)//' THREE PLANES EXPECTED.')
    call require_record(archive,'TRACK',expected_planes,10,owner)
    call require_record(archive,'FLUX',expected_planes,10,owner)
    call require_record(archive,'SYSTEM',expected_planes,10,owner)
    call require_record(archive,'MICROLIB2',expected_planes,10,owner)
    tracks=LCMGID(archive,'TRACK')
    fluxes=LCMGID(archive,'FLUX')
    systems=LCMGID(archive,'SYSTEM')
    libraries=LCMGID(archive,'MICROLIB2')

    call require_directory_item(tracks,expected_planes,trim(owner)//' TRACK3')
    track3=LCMGIL(tracks,expected_planes)
    call require_record(track3,'STATE-VECTOR',nstate,1,owner)
    call LCMGET(track3,'STATE-VECTOR',tstate)
    data%nreg=tstate(1)
    data%nunk=tstate(2)
    if ((data%nreg /= expected_regions).or.(data%nunk /= 14)) &
      call fail(trim(owner)//' UNEXPECTED RADIAL TRACK DIMENSIONS.')
    allocate(mat_ref(data%nreg),key_ref(data%nreg),key_anis_ref(data%nreg), &
      volume_ref(data%nreg),mat_work(data%nreg),key_work(data%nreg), &
      key_anis_work(data%nreg),volume_work(data%nreg))
    call require_record(track3,'MATCOD',data%nreg,1,owner)
    call require_record(track3,'KEYFLX',data%nreg,1,owner)
    call require_record(track3,'KEYFLX$ANIS',data%nreg,1,owner)
    call require_record(track3,'VOLUME',data%nreg,2,owner)
    call LCMGET(track3,'MATCOD',mat_ref)
    call LCMGET(track3,'KEYFLX',key_ref)
    call LCMGET(track3,'KEYFLX$ANIS',key_anis_ref)
    call LCMGET(track3,'VOLUME',volume_ref)
    if (any(key_ref /= key_anis_ref)) &
      call fail(trim(owner)//' SCALAR KEYFLX MAPS DISAGREE.')
    if (any(mat_ref <= 0).or.any(key_ref <= 0).or. &
        any(key_ref > data%nunk).or.any(.not.ieee_is_finite(volume_ref)).or. &
        any(volume_ref <= 0.0_real32)) &
      call fail(trim(owner)//' INVALID RADIAL TRACK MAP.')

    allocate(data%mat(expected_planes,data%nreg), &
      data%key(expected_planes,data%nreg), &
      data%volume(expected_planes,data%nreg), &
      data%old(expected_planes,data%nreg,expected_groups), &
      data%phi(expected_planes,data%nreg,expected_groups), &
      data%tx(expected_planes,data%nreg,expected_groups), &
      data%s0(expected_planes,data%nreg,expected_groups), &
      data%leak(expected_planes,expected_groups), &
      data%qf(expected_planes,data%nreg,expected_groups), &
      data%sour(expected_planes,data%nreg,expected_groups), &
      data%scatter_final(expected_planes,data%nreg,expected_groups))
    data%old=0.0_real32
    data%phi=0.0_real32
    data%tx=0.0_real32
    data%s0=0.0_real32
    data%leak=0.0_real32
    data%qf=0.0_real32
    data%sour=0.0_real32
    data%scatter_final=0.0_real32

    do p0=1,expected_planes
      call require_directory_item(tracks,p0,trim(owner)//' TRACK')
      trackp=LCMGIL(tracks,p0)
      call require_record(trackp,'STATE-VECTOR',nstate,1,owner)
      call LCMGET(trackp,'STATE-VECTOR',fstate)
      call LCMGET(trackp,'MATCOD',mat_work)
      call LCMGET(trackp,'KEYFLX',key_work)
      call LCMGET(trackp,'KEYFLX$ANIS',key_anis_work)
      call LCMGET(trackp,'VOLUME',volume_work)
      if (any(fstate /= tstate).or.any(mat_work /= mat_ref).or. &
          any(key_work /= key_ref).or.any(key_anis_work /= key_anis_ref).or. &
          any(volume_work /= volume_ref)) &
        call fail(trim(owner)//' TRACK[1:3] GEOMETRY IS NOT IDENTICAL.')
      data%mat(p0,:)=mat_ref
      data%key(p0,:)=key_anis_ref
      data%volume(p0,:)=volume_ref
    enddo

    ! Reproduce SPOPROJ in default REAL (binary32) loop order.
    call LCMOP(axroot,axial_path,2,2,0)
    call require_record(axroot,'SIGNATURE',3,3,owner)
    call LCMGTC(axroot,'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') call fail(trim(owner)//' AXIAL L_FLUX EXPECTED.')
    call require_record(axroot,'STATE-VECTOR',nstate,1,owner)
    call LCMGET(axroot,'STATE-VECTOR',axstate)
    if ((axstate(1) /= expected_groups).or.(axstate(2) /= gtrack%nunk)) &
      call fail(trim(owner)//' AXIAL FLUX DIMENSIONS CHANGED.')
    call require_record(axroot,'K-EFFECTIVE',1,2,owner)
    call LCMGET(axroot,'K-EFFECTIVE',data%keff)
    if ((.not.ieee_is_finite(data%keff)).or.(data%keff <= 0.0_real32)) &
      call fail(trim(owner)//' INVALID PREVIOUS KEFF.')
    call require_record(axroot,'FLUX',expected_groups,10,owner)
    axflux=LCMGID(axroot,'FLUX')
    allocate(uax(gtrack%nunk))
    do p0=1,expected_planes
      do g0=1,expected_groups
        call require_list_item(axflux,g0,gtrack%nunk,2,owner)
        call LCMGDL(axflux,g0,uax)
        do r0=1,data%nreg
          weight=0.0_real32
          projected=0.0_real32
          do f0=1,gtrack%nfloor
            if (gtrack%mat1d(f0) /= p0) cycle
            ireg=(r0-1)*gtrack%nfloor+f0
            if (gtrack%key(ireg) <= 0) cycle
            projected=projected+gtrack%volume(ireg)*uax(gtrack%key(ireg))
            weight=weight+gtrack%volume(ireg)
          enddo
          if (weight <= 0.0_real32) &
            call fail(trim(owner)//' EMPTY SPOPROJ RESTRICTION.')
          projected=projected/weight
          if ((.not.ieee_is_finite(projected)).or. &
              (projected <= 0.0_real32)) &
            call fail(trim(owner)//' INVALID PROJECTED OLD FLUX.')
          data%old(p0,r0,g0)=projected
        enddo
      enddo
    enddo
    deallocate(uax)
    call LCMCL(axroot,1)

    allocate(unknown(data%nunk),work_group(expected_groups))
    do p0=1,expected_planes
      write(label,'(A,1X,I0)') trim(owner)//' PLANE',p0
      call require_directory_item(fluxes,p0,trim(label)//' FLUX')
      call require_directory_item(systems,p0,trim(label)//' SYSTEM')
      call require_directory_item(libraries,p0,trim(label)//' LIBRARY')
      fluxp=LCMGIL(fluxes,p0)
      systemp=LCMGIL(systems,p0)
      libraryp=LCMGIL(libraries,p0)

      call require_record(fluxp,'STATE-VECTOR',nstate,1,label)
      call LCMGET(fluxp,'STATE-VECTOR',fstate)
      if ((fstate(1) /= expected_groups).or.(fstate(2) /= data%nunk)) &
        call fail(trim(label)//' FLUX DIMENSIONS CHANGED.')
      call require_record(fluxp,'FLUX',expected_groups,10,label)
      call require_record(fluxp,'SOUR',expected_groups,10,label)
      flux_list=LCMGID(fluxp,'FLUX')
      sour_list=LCMGID(fluxp,'SOUR')
      do g0=1,expected_groups
        call require_list_item(flux_list,g0,data%nunk,2,label)
        call require_list_item(sour_list,g0,data%nunk,2,label)
        call LCMGDL(flux_list,g0,unknown)
        do r0=1,data%nreg
          iunk=data%key(p0,r0)
          data%phi(p0,r0,g0)=unknown(iunk)
        enddo
        call LCMGDL(sour_list,g0,unknown)
        do r0=1,data%nreg
          iunk=data%key(p0,r0)
          data%sour(p0,r0,g0)=unknown(iunk)
        enddo
      enddo
      if (any(.not.ieee_is_finite(data%phi(p0,:,:))).or. &
          any(data%phi(p0,:,:) <= 0.0_real32).or. &
          any(.not.ieee_is_finite(data%sour(p0,:,:)))) &
        call fail(trim(label)//' INVALID FINAL FLUX OR SOURCE.')

      call require_record(systemp,'SPOT-LEAK1D',expected_groups,2,label)
      allocate(leak_system(expected_groups),leak_flux(expected_groups))
      call LCMGET(systemp,'SPOT-LEAK1D',leak_system)
      data%leak(p0,:)=leak_system
      call require_record(fluxp,'SPOT-LEAK1D',expected_groups,2,label)
      call LCMGET(fluxp,'SPOT-LEAK1D',leak_flux)
      if (any(real_bits(leak_flux) /= real_bits(data%leak(p0,:)))) then
        do g0=1,expected_groups
          if (real_bits_scalar(leak_flux(g0)) /= &
              real_bits_scalar(data%leak(p0,g0))) then
            write(0,'(A,1X,I0,4(1X,ES25.17E3),2(1X,Z8.8))') &
              trim(label)//' SYSTEM/FLUX LEAK MISMATCH GROUP',g0, &
              real(data%leak(p0,g0),real64),real(leak_flux(g0),real64), &
              real(data%leak(p0,g0)-leak_flux(g0),real64), &
              real((data%leak(p0,g0)-leak_flux(g0))/ &
                max(abs(data%leak(p0,g0)),abs(leak_flux(g0))),real64), &
              real_bits_scalar(data%leak(p0,g0)), &
              real_bits_scalar(leak_flux(g0))
            exit
          endif
        enddo
        call fail(trim(label)//' SYSTEM/FLUX LEAKAGE DOES NOT BIT-MATCH.')
      endif
      deallocate(leak_flux,leak_system)
      if (any(.not.ieee_is_finite(data%leak(p0,:)))) &
        call fail(trim(label)//' NON-FINITE SIGNED LEAKAGE.')

      call require_record(systemp,'STATE-VECTOR',nstate,1,label)
      call LCMGET(systemp,'STATE-VECTOR',fstate)
      if ((fstate(8) /= expected_groups).or.(fstate(9) /= data%nunk)) &
        call fail(trim(label)//' SYSTEM DIMENSIONS CHANGED.')
      if (p0 == 1) data%nmix=fstate(10)
      if ((data%nmix /= 8).or.(fstate(10) /= data%nmix)) &
        call fail(trim(label)//' SYSTEM MIX COUNT CHANGED.')
      call require_record(systemp,'GROUP',expected_groups,10,label)
      sys_groups=LCMGID(systemp,'GROUP')
      allocate(txmix(0:data%nmix),s0mix(0:data%nmix),s0xmix(0:data%nmix))
      do g0=1,expected_groups
        call require_directory_item(sys_groups,g0,trim(label)//' SYSTEM GROUP')
        sys_group=LCMGIL(sys_groups,g0)
        call require_record(sys_group,'DRAGON-TXSC',data%nmix+1,2,label)
        call require_record(sys_group,'SPOT-S0-PHYS',data%nmix+1,2,label)
        call require_record(sys_group,'DRAGON-S0XSC',data%nmix+1,2,label)
        call LCMGET(sys_group,'DRAGON-TXSC',txmix)
        call LCMGET(sys_group,'SPOT-S0-PHYS',s0mix)
        call LCMGET(sys_group,'DRAGON-S0XSC',s0xmix)
        do ibm=0,data%nmix
          if (real_bits_scalar(s0xmix(ibm)) /= &
              real_bits_scalar(s0mix(ibm)-data%leak(p0,g0))) &
            call fail(trim(label)//' LEAKAGE WAS NOT APPLIED EXACTLY ONCE.')
        enddo
        do r0=1,data%nreg
          ibm=data%mat(p0,r0)
          data%tx(p0,r0,g0)=txmix(ibm)
          data%s0(p0,r0,g0)=s0mix(ibm)
        enddo
      enddo
      deallocate(s0xmix,s0mix,txmix)

      ! Reproduce SPOFSRC using the projected old scalar flux.
      call require_record(libraryp,'SIGNATURE',3,3,label)
      call LCMGTC(libraryp,'SIGNATURE',12,signature)
      if (signature /= 'L_LIBRARY') call fail(trim(label)//' L_LIBRARY EXPECTED.')
      macro=LCMGID(libraryp,'MACROLIB')
      call require_record(macro,'STATE-VECTOR',nstate,1,label)
      call LCMGET(macro,'STATE-VECTOR',mstate)
      if ((mstate(1) /= expected_groups).or.(mstate(2) /= data%nmix)) &
        call fail(trim(label)//' MACROLIB DIMENSIONS CHANGED.')
      if (p0 == 1) data%nfis=mstate(4)
      if ((data%nfis /= 32).or.(mstate(4) /= data%nfis)) &
        call fail(trim(label)//' FISSION FAMILY COUNT CHANGED.')
      call require_record(macro,'GROUP',expected_groups,10,label)
      macro_groups=LCMGID(macro,'GROUP')
      allocate(chi(data%nmix,data%nfis,expected_groups), &
        nufis(data%nmix,data%nfis,expected_groups),qint(expected_groups))
      do g0=1,expected_groups
        call require_directory_item(macro_groups,g0,trim(label)//' MACRO GROUP')
        group_ptr=LCMGIL(macro_groups,g0)
        call require_record(group_ptr,'CHI',data%nmix*data%nfis,2,label)
        call require_record(group_ptr,'NUSIGF',data%nmix*data%nfis,2,label)
        call LCMGET(group_ptr,'CHI',chi(:,:,g0))
        call LCMGET(group_ptr,'NUSIGF',nufis(:,:,g0))
      enddo
      data%qf(p0,:,:)=0.0_real32
      do r0=1,data%nreg
        ibm=data%mat(p0,r0)
        do ifis=1,data%nfis
          fis=0.0_real32
          do g0=1,expected_groups
            fis=fis+nufis(ibm,ifis,g0)*data%old(p0,r0,g0)
          enddo
          do g0=1,expected_groups
            data%qf(p0,r0,g0)=data%qf(p0,r0,g0)+ &
              chi(ibm,ifis,g0)*fis/data%keff
          enddo
        enddo
      enddo
      qint=0.0_real32
      do r0=1,data%nreg
        do g0=1,expected_groups
          qint(g0)=qint(g0)+data%volume(p0,r0)*data%qf(p0,r0,g0)
        enddo
      enddo
      data%calc_qsum(p0)=sum(qint)

      ! Independent final-flux off-diagonal scattering.  The archived SOUR
      ! used the preceding inner-iteration flux, so no equality is asserted.
      data%scatter_final(p0,:,:)=0.0_real32
      allocate(njj(data%nmix),ijj(data%nmix),ipos(data%nmix))
      do g0=1,expected_groups
        group_ptr=LCMGIL(macro_groups,g0)
        call require_record(group_ptr,'NJJS00',data%nmix,1,label)
        call require_record(group_ptr,'IJJS00',data%nmix,1,label)
        call require_record(group_ptr,'IPOS00',data%nmix,1,label)
        call LCMGET(group_ptr,'NJJS00',njj)
        call LCMGET(group_ptr,'IJJS00',ijj)
        call LCMGET(group_ptr,'IPOS00',ipos)
        call LCMLEN(group_ptr,'SCAT00',scat_len,type_found)
        if ((scat_len <= 0).or.(type_found /= 2)) &
          call fail(trim(label)//' INVALID COMPRESSED SCAT00.')
        allocate(scat(scat_len))
        call LCMGET(group_ptr,'SCAT00',scat)
        do r0=1,data%nreg
          ibm=data%mat(p0,r0)
          jg=ijj(ibm)
          do jnd=1,njj(ibm)
            if ((ipos(ibm)+jnd-1 < 1).or. &
                (ipos(ibm)+jnd-1 > scat_len).or.(jg < 1).or. &
                (jg > expected_groups)) &
              call fail(trim(label)//' COMPRESSED SCATTER MAP OVERFLOW.')
            if (jg /= g0) data%scatter_final(p0,r0,g0)= &
              data%scatter_final(p0,r0,g0)+ &
              scat(ipos(ibm)+jnd-1)*data%phi(p0,r0,jg)
            jg=jg-1
          enddo
        enddo
        deallocate(scat)
      enddo
      deallocate(ipos,ijj,njj,qint,nufis,chi)

      call require_record(fluxp,'SPOT-FS-L2',1,2,label)
      call require_record(fluxp,'SPOT-FS-MAX',1,2,label)
      call require_record(fluxp,'SPOT-FS-RBAL',1,2,label)
      call require_record(fluxp,'SPOT-FS-MIN',1,2,label)
      call require_record(fluxp,'SPOT-FS-QSUM',1,2,label)
      call LCMGET(fluxp,'SPOT-FS-L2',data%stored_l2(p0))
      call LCMGET(fluxp,'SPOT-FS-MAX',data%stored_max(p0))
      call LCMGET(fluxp,'SPOT-FS-RBAL',data%stored_rbal(p0))
      call LCMGET(fluxp,'SPOT-FS-MIN',data%stored_min(p0))
      call LCMGET(fluxp,'SPOT-FS-QSUM',data%stored_qsum(p0))
      call reconstruct_checks(data,p0)
      call require_float_bits(data%calc_l2(p0),data%stored_l2(p0), &
        trim(label)//' SPOT-FS-L2')
      call require_float_bits(data%calc_max(p0),data%stored_max(p0), &
        trim(label)//' SPOT-FS-MAX')
      call require_float_bits(data%calc_rbal(p0),data%stored_rbal(p0), &
        trim(label)//' SPOT-FS-RBAL')
      call require_float_bits(data%calc_min(p0),data%stored_min(p0), &
        trim(label)//' SPOT-FS-MIN')
      call require_float_bits(data%calc_qsum(p0),data%stored_qsum(p0), &
        trim(label)//' SPOT-FS-QSUM')
    enddo
    deallocate(work_group,unknown,volume_work,key_anis_work,key_work, &
      mat_work,volume_ref,key_anis_ref,key_ref,mat_ref)
    call LCMCL(preroot,1)
  end subroutine load_step


  subroutine reconstruct_checks(data,p0)
    type(radial_step_data), intent(inout) :: data
    integer, intent(in) :: p0
    integer :: g0,r0
    real(real32) :: min_phi,ptx,ps0,pleak
    real(real64) :: dnum,dden,dmax,dref,rbal,rscale

    dnum=0.0_real64
    dden=0.0_real64
    dmax=0.0_real64
    dref=0.0_real64
    min_phi=huge(min_phi)
    data%calc_rbal(p0)=0.0_real32
    do g0=1,expected_groups
      rbal=0.0_real64
      rscale=0.0_real64
      do r0=1,data%nreg
        dnum=dnum+real(data%volume(p0,r0),real64)* &
          real(data%phi(p0,r0,g0)-data%old(p0,r0,g0),real64)**2
        dden=dden+real(data%volume(p0,r0),real64)* &
          real(data%old(p0,r0,g0),real64)**2
        dmax=max(dmax,abs(real(data%phi(p0,r0,g0)- &
          data%old(p0,r0,g0),real64)))
        dref=max(dref,abs(real(data%old(p0,r0,g0),real64)))
        min_phi=min(min_phi,data%phi(p0,r0,g0))
        ptx=data%tx(p0,r0,g0)*data%phi(p0,r0,g0)
        ps0=data%s0(p0,r0,g0)*data%phi(p0,r0,g0)
        pleak=data%leak(p0,g0)*data%phi(p0,r0,g0)
        rbal=rbal+real(data%volume(p0,r0),real64)*( &
          -real(ptx,real64)+real(ps0,real64)+ &
          real(data%sour(p0,r0,g0),real64)-real(pleak,real64))
        rscale=rscale+real(data%volume(p0,r0),real64)*( &
          abs(real(ptx,real64))+abs(real(ps0,real64))+ &
          abs(real(data%sour(p0,r0,g0),real64))+abs(real(pleak,real64)))
      enddo
      if (rscale > 0.0_real64) data%calc_rbal(p0)=max( &
        data%calc_rbal(p0),real(abs(rbal)/rscale,real32))
    enddo
    if ((dden <= 0.0_real64).or.(dref <= 0.0_real64)) &
      call fail('INVALID SPOFCHK RECONSTRUCTION NORM.')
    data%calc_l2(p0)=real(sqrt(dnum/dden),real32)
    data%calc_max(p0)=real(dmax/dref,real32)
    data%calc_min(p0)=min_phi
  end subroutine reconstruct_checks


  subroutine compare_steps(left,right)
    type(radial_step_data), intent(in) :: left,right
    if ((left%nreg /= right%nreg).or.(left%nunk /= right%nunk).or. &
        (left%nmix /= right%nmix).or.(left%nfis /= right%nfis).or. &
        any(left%mat /= right%mat).or.any(left%key /= right%key).or. &
        any(left%volume /= right%volume)) &
      call fail('STEP8/STEP9 RADIAL LAYOUT CHANGED.')
  end subroutine compare_steps


  subroutine print_anchors(step,data)
    integer, intent(in) :: step
    type(radial_step_data), intent(in) :: data
    integer :: p0
    do p0=1,expected_planes
      write(6,'(A,2(1X,I0),6(1X,ES25.17E3))') 'RAWRHS ANCHOR',step,p0, &
        real(data%stored_l2(p0),real64),real(data%calc_l2(p0),real64), &
        real(data%stored_rbal(p0),real64),real(data%calc_rbal(p0),real64), &
        real(data%stored_qsum(p0),real64),real(data%calc_qsum(p0),real64)
    enddo
  end subroutine print_anchors


  function real_bits(values0) result(bits0)
    real(real32), intent(in) :: values0(:)
    integer(int32) :: bits0(size(values0))
    bits0=transfer(values0,bits0)
  end function real_bits


  function real_bits_scalar(value0) result(bits0)
    real(real32), intent(in) :: value0
    integer(int32) :: bits0
    bits0=transfer(value0,bits0)
  end function real_bits_scalar


  subroutine require_float_bits(actual,expected,owner)
    real(real32), intent(in) :: actual,expected
    character(len=*), intent(in) :: owner
    character(len=256) :: message
    if (real_bits_scalar(actual) /= real_bits_scalar(expected)) then
      write(message,'(A,2(1X,ES25.17E3),2(1X,Z8.8))') trim(owner), &
        real(actual,real64),real(expected,real64), &
        real_bits_scalar(actual),real_bits_scalar(expected)
      call fail(trim(message)//' DOES NOT BIT-MATCH.')
    endif
  end subroutine require_float_bits


  subroutine require_record(ip,name,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: ip
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: expected_length,expected_type
    integer :: length_found,type_found
    character(len=256) :: message
    call LCMLEN(ip,name,length_found,type_found)
    if ((length_found /= expected_length).or.(type_found /= expected_type)) then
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


  subroutine require_list_item(list,item,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: list
    integer, intent(in) :: item,expected_length,expected_type
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found
    call LCMLEL(list,item,length_found,type_found)
    if ((length_found /= expected_length).or.(type_found /= expected_type)) &
      call fail(trim(owner)//' INVALID LIST ITEM.')
  end subroutine require_list_item


  subroutine fail(message)
    character(len=*), intent(in) :: message
    write(0,'(A,1X,A)') 'RAWRHS ERROR:',trim(message)
    error stop 2
  end subroutine fail

end program raw_xsm_rhs
