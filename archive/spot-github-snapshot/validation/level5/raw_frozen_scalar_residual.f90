program raw_frozen_scalar_residual
  ! Read-only Ganlib export for the frozen x8/x9 SPOD balance audit.
  !
  ! raw_frozen_scalar_residual TRACK AX8 AX9 MAC8 SYS8 MAC9 SYS9 OUTDIR
  !
  ! No Dragon/SPOT operator is called and no LCM/XSM object is modified.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  use, intrinsic :: iso_c_binding, only : c_ptr
  use, intrinsic :: iso_fortran_env, only : int32,int64,real32,real64
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_groups=370
  integer, parameter :: expected_unknowns=1992
  integer, parameter :: expected_regions=480
  integer, parameter :: expected_radial=8
  integer, parameter :: expected_floors=60
  integer, parameter :: expected_snapshots=3
  integer, parameter :: expected_mixtures=24
  integer, parameter :: expected_fission_families=32
  character(len=1), parameter :: tab=achar(9)

  type :: track_data
    integer :: state(nstate)=0
    integer :: nreg=0,nunk=0,nreg2d=0,nfloor=0,nsnap=0,ll4=0,ll5=0
    integer, allocatable :: mat(:),key(:),mat1d(:)
    real(real32), allocatable :: volume(:),dz(:),area(:)
  end type track_data

  type :: output_units
    integer :: state_meta=0,geometry=0,flux_source=0,currents=0
    integer :: operator_xs=0,radial=0,basis=0,pod=0,fission=0
    integer :: scatter_map=0,scatter_values=0,consistent=0,balance=0
  end type output_units

  character(len=1024) :: track_path,ax8_path,ax9_path
  character(len=1024) :: mac8_path,sys8_path,mac9_path,sys9_path,outdir
  type(track_data) :: track
  type(output_units) :: units

  if (command_argument_count() /= 8) call fail( &
    'EIGHT ARGUMENTS EXPECTED: TRACK AX8 AX9 MAC8 SYS8 MAC9 SYS9 OUTDIR.')
  call get_command_argument(1,track_path)
  call get_command_argument(2,ax8_path)
  call get_command_argument(3,ax9_path)
  call get_command_argument(4,mac8_path)
  call get_command_argument(5,sys8_path)
  call get_command_argument(6,mac9_path)
  call get_command_argument(7,sys9_path)
  call get_command_argument(8,outdir)
  if ((len_trim(track_path) == 0).or.(len_trim(ax8_path) == 0).or. &
      (len_trim(ax9_path) == 0).or.(len_trim(mac8_path) == 0).or. &
      (len_trim(sys8_path) == 0).or.(len_trim(mac9_path) == 0).or. &
      (len_trim(sys9_path) == 0).or.(len_trim(outdir) == 0)) &
    call fail('EMPTY COMMAND-LINE ARGUMENT.')

  call load_track(trim(track_path),track)
  call open_outputs(trim(outdir),units)
  call write_geometry(track,units%geometry)
  call process_state(8,trim(ax8_path),trim(mac8_path),trim(sys8_path), &
    track,units)
  call process_state(9,trim(ax9_path),trim(mac9_path),trim(sys9_path), &
    track,units)
  call close_outputs(units)
  write(6,'(A,7(1X,I0))') 'RAWFROZEN DIMS',expected_groups, &
    expected_regions,expected_radial,expected_floors,expected_snapshots, &
    expected_mixtures,expected_fission_families
  write(6,'(A)') 'RAWFROZEN COMPLETE'

contains

  subroutine load_track(path,data)
    character(len=*), intent(in) :: path
    type(track_data), intent(out) :: data
    type(c_ptr) :: root
    character(len=12) :: signature,track_type
    integer :: i,f,r
    real(real64) :: expected_volume,volume_bound

    call LCMOP(root,path,2,2,0)
    call require_record(root,'SIGNATURE',3,3,'TRACK')
    call require_record(root,'TRACK-TYPE',3,3,'TRACK')
    call LCMGTC(root,'SIGNATURE',12,signature)
    call LCMGTC(root,'TRACK-TYPE',12,track_type)
    if (signature /= 'L_TRACK') call fail('TRACK L_TRACK EXPECTED.')
    if (track_type /= 'SPOT') call fail('TRACK SPOT EXPECTED.')
    call require_record(root,'STATE-VECTOR',nstate,1,'TRACK')
    call LCMGET(root,'STATE-VECTOR',data%state)
    data%nreg=data%state(1)
    data%nunk=data%state(2)
    data%nreg2d=data%state(6)
    data%nfloor=data%state(7)
    data%nsnap=data%state(8)
    data%ll4=data%state(11)
    data%ll5=data%state(12)
    if ((data%nreg /= expected_regions).or. &
        (data%nunk /= expected_unknowns).or. &
        (data%nreg2d /= expected_radial).or. &
        (data%nfloor /= expected_floors).or. &
        (data%nsnap /= expected_snapshots).or. &
        (data%nreg /= data%nreg2d*data%nfloor).or. &
        (data%ll5 /= data%nreg2d*(data%nfloor+1)).or. &
        (data%ll4+data%ll5 > data%nunk)) &
      call fail('TRACK DIMENSIONS CHANGED.')

    call require_record(root,'MATCOD',data%nreg,1,'TRACK')
    call require_record(root,'KEYFLX',data%nreg,1,'TRACK')
    call require_record(root,'MAT1D',data%nfloor,1,'TRACK')
    call require_record(root,'VOLUME',data%nreg,2,'TRACK')
    call require_record(root,'VOL1D',data%nfloor,2,'TRACK')
    call require_record(root,'AREA2D',data%nreg2d,2,'TRACK')
    allocate(data%mat(data%nreg),data%key(data%nreg))
    allocate(data%mat1d(data%nfloor),data%volume(data%nreg))
    allocate(data%dz(data%nfloor),data%area(data%nreg2d))
    call LCMGET(root,'MATCOD',data%mat)
    call LCMGET(root,'KEYFLX',data%key)
    call LCMGET(root,'MAT1D',data%mat1d)
    call LCMGET(root,'VOLUME',data%volume)
    call LCMGET(root,'VOL1D',data%dz)
    call LCMGET(root,'AREA2D',data%area)
    if (any(data%mat < 1).or.any(data%mat > expected_mixtures).or. &
        any(data%key < 1).or.any(data%key > data%nunk).or. &
        any(data%mat1d < 1).or.any(data%mat1d > data%nsnap).or. &
        any(.not.ieee_is_finite(data%volume)).or. &
        any(.not.ieee_is_finite(data%dz)).or. &
        any(.not.ieee_is_finite(data%area)).or. &
        any(data%volume <= 0.0_real32).or. &
        any(data%dz <= 0.0_real32).or. &
        any(data%area <= 0.0_real32)) call fail('INVALID TRACK MAP.')
    do i=1,data%nreg2d
      do f=1,data%nfloor
        r=(i-1)*data%nfloor+f
        expected_volume=real(data%area(i),real64)*real(data%dz(f),real64)
        volume_bound=0.5_real64*real(spacing(data%volume(r)),real64)
        if (abs(real(data%volume(r),real64)-expected_volume) > &
            volume_bound) call fail('TRACK VOLUME FAILS HALF-ULP EXTRUSION.')
      enddo
    enddo
    call LCMCL(root,1)
  end subroutine load_track


  subroutine process_state(state_id,ax_path,mac_path,sys_path,track,outs)
    integer, intent(in) :: state_id
    character(len=*), intent(in) :: ax_path,mac_path,sys_path
    type(track_data), intent(in) :: track
    type(output_units), intent(in) :: outs
    type(c_ptr) :: ax,macro,system,axflux,axsour,macro_groups
    type(c_ptr) :: system_groups,macro_group,system_group
    character(len=12) :: signature
    character(len=80) :: label
    character(len=8) :: xs_relation
    integer :: astate(nstate),mstate(nstate),sstate(nstate)
    integer :: g,jg,r,i,j,f,face,ibm,ifis,jnd,nmix,nfis
    integer :: s0_len,s0_type,scat_len,type_found,max_scat,nmode,nsnap
    integer :: relation_mode
    integer, allocatable :: rank_root(:),njj(:,:),ijj(:,:),ipos(:,:)
    integer, allocatable :: scat_lengths(:)
    real(real32) :: keff,gbal_stored,gmax_stored,gbal_calc,gmax_calc
    real(real32) :: fis32,term32,signed_group
    real(real32), allocatable :: phi(:,:),q_used(:,:),tx(:,:),s0(:,:)
    real(real32), allocatable :: radial(:,:,:),volume2d(:)
    real(real32), allocatable :: coeff(:),s0_all(:),basis_work(:)
    real(real32), allocatable :: ntot(:),sigw(:),tranc(:)
    real(real32), allocatable :: chi(:,:,:),nufis(:,:,:),scat(:,:)
    real(real32), allocatable :: qfis(:,:),qscat(:,:),qconsistent(:,:)
    real(real64), allocatable :: qfis_dp(:,:),qscat_dp(:,:),qconsistent_dp(:,:)
    real(real64), allocatable :: sigma_root(:,:)
    real(real64) :: sigma(expected_snapshots)
    real(real64) :: rec_err,ortho,basis_norm,fis64
    real(real64) :: cell,cell_scale,left_current,right_current
    real(real64) :: cell_integral,axial,residual,scale,total_res,total_scale
    real(real64) :: balance_lhs,balance_used,balance_consistent
    real(real64) :: balance_with_qconsistent_sp32,mismatch
    logical :: direct_ok,corrected_ok,has_tranc

    write(label,'(A,I0)') 'STATE',state_id
    call LCMOP(ax,ax_path,2,2,0)

    call require_record(ax,'SIGNATURE',3,3,label)
    call LCMGTC(ax,'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') call fail(trim(label)//' AX L_FLUX EXPECTED.')
    call require_record(ax,'STATE-VECTOR',nstate,1,label)
    call LCMGET(ax,'STATE-VECTOR',astate)
    if ((astate(1) /= expected_groups).or. &
        (astate(2) /= track%nunk)) call fail(trim(label)//' AX DIMS CHANGED.')
    call require_record(ax,'K-EFFECTIVE',1,2,label)
    call require_record(ax,'SPOT-GBAL',1,2,label)
    ! LCM keys are 12 characters: the production literal
    ! SPOT-GBAL-MAX is archived as its first 12 characters.
    call require_record(ax,'SPOT-GBAL-MA',1,2,label)
    call LCMGET(ax,'K-EFFECTIVE',keff)
    call LCMGET(ax,'SPOT-GBAL',gbal_stored)
    call LCMGET(ax,'SPOT-GBAL-MA',gmax_stored)
    if ((.not.ieee_is_finite(keff)).or.(keff <= 0.0_real32).or. &
        (.not.ieee_is_finite(gbal_stored)).or.(gbal_stored < 0.0_real32).or. &
        (.not.ieee_is_finite(gmax_stored)).or.(gmax_stored < 0.0_real32)) &
      call fail(trim(label)//' INVALID AX ANCHOR.')
    call require_record(ax,'FLUX',expected_groups,10,label)
    call require_record(ax,'SOUR',expected_groups,10,label)
    axflux=LCMGID(ax,'FLUX')
    axsour=LCMGID(ax,'SOUR')
    allocate(phi(track%nunk,expected_groups))
    allocate(q_used(track%nunk,expected_groups))
    do g=1,expected_groups
      call require_list_item(axflux,g,track%nunk,2,label)
      call require_list_item(axsour,g,track%nunk,2,label)
      call LCMGDL(axflux,g,phi(:,g))
      call LCMGDL(axsour,g,q_used(:,g))
    enddo
    if (any(.not.ieee_is_finite(phi)).or. &
        any(.not.ieee_is_finite(q_used))) &
      call fail(trim(label)//' NON-FINITE FLUX/SOURCE.')
    call LCMCL(ax,1)

    call LCMOP(macro,mac_path,2,2,0)
    call require_record(macro,'SIGNATURE',3,3,label)
    call LCMGTC(macro,'SIGNATURE',12,signature)
    if (signature /= 'L_MACROLIB') &
      call fail(trim(label)//' L_MACROLIB EXPECTED.')
    call require_record(macro,'STATE-VECTOR',nstate,1,label)
    call LCMGET(macro,'STATE-VECTOR',mstate)
    nmix=mstate(2)
    nfis=mstate(4)
    if ((mstate(1) /= expected_groups).or. &
        (nmix /= expected_mixtures).or. &
        (nfis /= expected_fission_families)) &
      call fail(trim(label)//' MACROLIB DIMS CHANGED.')
    call require_record(macro,'GROUP',expected_groups,10,label)
    macro_groups=LCMGID(macro,'GROUP')
    call LCMCL(macro,1)

    call LCMOP(system,sys_path,2,2,0)
    call require_record(system,'SIGNATURE',3,3,label)
    call LCMGTC(system,'SIGNATURE',12,signature)
    if (signature /= 'L_PIJ') call fail(trim(label)//' L_PIJ EXPECTED.')
    call require_absent(system,'SPOT-PHYS',label)
    call require_absent(system,'POD-RANK-OLD',label)
    call require_absent(system,'SPOT-BTYPE',label)
    call require_record(system,'STATE-VECTOR',nstate,1,label)
    call LCMGET(system,'STATE-VECTOR',sstate)
    if ((sstate(8) /= expected_groups).or.(sstate(9) /= track%nunk).or. &
        (sstate(10) /= nmix).or.(sstate(14) /= 1)) &
      call fail(trim(label)//' SYSTEM DIMS CHANGED.')
    call require_record(system,'POD-RANK-G',expected_groups,1,label)
    call require_record(system,'POD-SIGMA-G', &
      expected_groups*expected_snapshots,4,label)
    call require_record(system,'GROUP',expected_groups,10,label)
    allocate(rank_root(expected_groups))
    allocate(sigma_root(track%nsnap,expected_groups))
    call LCMGET(system,'POD-RANK-G',rank_root)
    call LCMGET(system,'POD-SIGMA-G',sigma_root)
    if (any(rank_root /= 1)) call fail(trim(label)//' SYSTEM IS NOT RANK ONE.')
    if (any(.not.ieee_is_finite(sigma_root)).or. &
        any(sigma_root < 0.0_real64)) &
      call fail(trim(label)//' INVALID ROOT SINGULAR VALUES.')
    system_groups=LCMGID(system,'GROUP')
    allocate(tx(0:nmix,expected_groups),s0(0:nmix,expected_groups))
    allocate(radial(track%nreg2d,track%nsnap,expected_groups))
    allocate(volume2d(track%nreg2d))
    allocate(basis_work(track%nreg2d),coeff(track%nsnap))
    do g=1,expected_groups
      write(label,'(A,I0,A,I0)') 'STATE',state_id,' SYSTEM GROUP ',g
      call require_directory_item(system_groups,g,label)
      system_group=LCMGIL(system_groups,g)
      call require_absent(system_group,'SPOT-PHYS',label)
      call require_absent(system_group,'POD-RANK-OLD',label)
      call require_absent(system_group,'SPOT-BTYPE',label)
      call require_record(system_group,'DRAGON-TXSC',nmix+1,2,label)
      call LCMLEN(system_group,'DRAGON-S0XSC',s0_len,s0_type)
      if ((s0_len < nmix+1).or.(mod(s0_len,nmix+1) /= 0).or. &
          (s0_type /= 2)) call fail(trim(label)//' INVALID S0 RECORD.')
      allocate(s0_all(s0_len))
      call LCMGET(system_group,'DRAGON-TXSC',tx(:,g))
      call LCMGET(system_group,'DRAGON-S0XSC',s0_all)
      s0(:,g)=s0_all(:nmix+1)
      deallocate(s0_all)
      call require_record(system_group,'NREG2D',1,1,label)
      call require_record(system_group,'NSNAP',1,1,label)
      call require_record(system_group,'POD-NMODE',1,1,label)
      call LCMGET(system_group,'NREG2D',i)
      call LCMGET(system_group,'NSNAP',nsnap)
      call LCMGET(system_group,'POD-NMODE',nmode)
      if ((i /= track%nreg2d).or.(nsnap /= track%nsnap).or. &
          (nmode /= 1).or.(rank_root(g) /= nmode)) &
        call fail(trim(label)//' INVALID POD DIMS.')
      call require_record(system_group,'VOL2D',track%nreg2d,2,label)
      call require_record(system_group,'POD-BASIS',track%nreg2d,2,label)
      call require_record(system_group,'POD-COEFF',track%nsnap,2,label)
      call require_record(system_group,'RADIAL-OP', &
        track%nreg2d*track%nsnap,2,label)
      call require_record(system_group,'POD-SIGMA',track%nsnap,4,label)
      call require_record(system_group,'POD-REC-ERR',1,4,label)
      call require_record(system_group,'POD-ORTHO',1,4,label)
      call LCMGET(system_group,'VOL2D',volume2d)
      call LCMGET(system_group,'POD-BASIS',basis_work)
      call LCMGET(system_group,'POD-COEFF',coeff)
      call LCMGET(system_group,'RADIAL-OP',radial(:,:,g))
      call LCMGET(system_group,'POD-SIGMA',sigma)
      call LCMGET(system_group,'POD-REC-ERR',rec_err)
      call LCMGET(system_group,'POD-ORTHO',ortho)
      if (any(real32_bits(volume2d) /= real32_bits(track%area))) &
        call fail(trim(label)//' VOL2D/AREA2D DO NOT BIT-MATCH.')
      if (any(.not.ieee_is_finite(basis_work)).or. &
          any(.not.ieee_is_finite(coeff)).or. &
          any(.not.ieee_is_finite(radial(:,:,g))).or. &
          any(.not.ieee_is_finite(sigma)).or. &
          any(sigma < 0.0_real64).or.(sigma(1) <= 0.0_real64).or. &
          (.not.ieee_is_finite(rec_err)).or.(rec_err < 0.0_real64).or. &
          (.not.ieee_is_finite(ortho)).or.(ortho < 0.0_real64)) &
        call fail(trim(label)//' INVALID POD PRIMITIVE.')
      basis_norm=sum(real(volume2d,real64)*real(basis_work,real64)**2)
      if ((.not.ieee_is_finite(basis_norm)).or.(basis_norm <= 0.0_real64)) &
        call fail(trim(label)//' ZERO OR INVALID BASIS NORM.')
      if (any(real64_bits(sigma) /= real64_bits(sigma_root(:,g)))) &
        call fail(trim(label)//' ROOT/GROUP SINGULAR VALUES DIFFER.')
      do i=1,track%nreg2d
        write(outs%basis,'(3(I0,A),ES25.17E3,A,ES25.17E3)') &
          state_id,tab,g,tab,i,tab,real(volume2d(i),real64),tab, &
          real(basis_work(i),real64)
      enddo
      call write_pod_row(outs%pod,state_id,g,nmode,nsnap,coeff,sigma, &
        rec_err,ortho)
      do i=1,track%nreg2d
        do jg=1,track%nsnap
          write(outs%radial,'(4(I0,A),ES25.17E3)') &
            state_id,tab,g,tab,i,tab,jg,tab, &
            real(radial(i,jg,g),real64)
        enddo
      enddo
    enddo
    deallocate(coeff,basis_work,volume2d,sigma_root,rank_root)
    if (any(.not.ieee_is_finite(tx)).or.any(.not.ieee_is_finite(s0))) &
      call fail('NON-FINITE SYSTEM CROSS SECTION.')
    call LCMCL(system,1)

    call LCMOP(macro,mac_path,2,2,0)
    call require_record(macro,'GROUP',expected_groups,10,label)
    macro_groups=LCMGID(macro,'GROUP')

    allocate(njj(nmix,expected_groups),ijj(nmix,expected_groups))
    allocate(ipos(nmix,expected_groups),scat_lengths(expected_groups))
    max_scat=0
    do g=1,expected_groups
      macro_group=LCMGIL(macro_groups,g)
      call LCMLEN(macro_group,'SCAT00',scat_len,type_found)
      if ((scat_len <= 0).or.(type_found /= 2)) &
        call fail('INVALID MACRO SCAT00.')
      scat_lengths(g)=scat_len
      max_scat=max(max_scat,scat_len)
    enddo
    allocate(scat(max_scat,expected_groups))
    allocate(chi(nmix,nfis,expected_groups))
    allocate(nufis(nmix,nfis,expected_groups))
    allocate(ntot(nmix),sigw(nmix),tranc(nmix))
    scat=0.0_real32
    relation_mode=0
    do g=1,expected_groups
      write(label,'(A,I0,A,I0)') 'STATE',state_id,' MACRO GROUP ',g
      call require_directory_item(macro_groups,g,label)
      macro_group=LCMGIL(macro_groups,g)
      call require_record(macro_group,'CHI',nmix*nfis,2,label)
      call require_record(macro_group,'NUSIGF',nmix*nfis,2,label)
      call require_record(macro_group,'NJJS00',nmix,1,label)
      call require_record(macro_group,'IJJS00',nmix,1,label)
      call require_record(macro_group,'IPOS00',nmix,1,label)
      call require_record(macro_group,'NTOT0',nmix,2,label)
      call require_record(macro_group,'SIGW00',nmix,2,label)
      call LCMGET(macro_group,'CHI',chi(:,:,g))
      call LCMGET(macro_group,'NUSIGF',nufis(:,:,g))
      call LCMGET(macro_group,'NJJS00',njj(:,g))
      call LCMGET(macro_group,'IJJS00',ijj(:,g))
      call LCMGET(macro_group,'IPOS00',ipos(:,g))
      call LCMGET(macro_group,'SCAT00',scat(:scat_lengths(g),g))
      call LCMGET(macro_group,'NTOT0',ntot)
      call LCMGET(macro_group,'SIGW00',sigw)
      call LCMLEN(macro_group,'TRANC',scat_len,type_found)
      has_tranc=(scat_len /= 0)
      if (has_tranc) then
        if ((scat_len /= nmix).or.(type_found /= 2)) &
          call fail(trim(label)//' INVALID TRANC RECORD.')
        call LCMGET(macro_group,'TRANC',tranc)
      else
        tranc=0.0_real32
      endif
      if (any(.not.ieee_is_finite(chi(:,:,g))).or. &
          any(.not.ieee_is_finite(nufis(:,:,g))).or. &
          any(.not.ieee_is_finite(scat(:scat_lengths(g),g))).or. &
          any(.not.ieee_is_finite(ntot)).or. &
          any(.not.ieee_is_finite(sigw)).or. &
          any(.not.ieee_is_finite(tranc))) &
        call fail(trim(label)//' NON-FINITE MACRO PRIMITIVE.')
      direct_ok=all(real32_bits(tx(1:nmix,g)) == real32_bits(ntot)).and. &
        all(real32_bits(s0(1:nmix,g)) == real32_bits(sigw))
      corrected_ok=has_tranc.and. &
        all(real32_bits(tx(1:nmix,g)) == real32_bits(ntot-tranc)).and. &
        all(real32_bits(s0(1:nmix,g)) == real32_bits(sigw-tranc))
      if (relation_mode == 0) then
        if (direct_ok) then
          relation_mode=1
        else if (corrected_ok) then
          relation_mode=2
        else
          call fail(trim(label)//' SYSTEM/MACRO XS RELATION FAILED.')
        endif
      else if (((relation_mode == 1).and.(.not.direct_ok)).or. &
               ((relation_mode == 2).and.(.not.corrected_ok))) then
        call fail(trim(label)//' SYSTEM/MACRO XS RELATION CHANGED.')
      endif
      if ((real32_bits(tx(0,g)) /= real32_bits(0.0_real32)).or. &
          (real32_bits(s0(0,g)) /= real32_bits(0.0_real32))) &
        call fail(trim(label)//' NONZERO VOID CROSS SECTION.')
      do ibm=1,nmix
        if ((njj(ibm,g) < 0).or. &
            ((njj(ibm,g) > 0).and.((ijj(ibm,g) > expected_groups).or. &
             (ijj(ibm,g)-njj(ibm,g)+1 < 1).or. &
             (ipos(ibm,g) < 1).or. &
             (ipos(ibm,g)+njj(ibm,g)-1 > scat_lengths(g))))) &
          call fail(trim(label)//' COMPRESSED SCATTER MAP OVERFLOW.')
        write(outs%operator_xs,'(3(I0,A),4(ES25.17E3,A),ES25.17E3)') &
          state_id,tab,g,tab,ibm,tab,real(tx(ibm,g),real64),tab, &
          real(s0(ibm,g),real64),tab,real(ntot(ibm),real64),tab, &
          real(sigw(ibm),real64),tab,real(tranc(ibm),real64)
        write(outs%scatter_map,'(3(I0,A),2(I0,A),I0)') &
          state_id,tab,g,tab,ibm,tab,njj(ibm,g),tab,ijj(ibm,g),tab, &
          ipos(ibm,g)
        do ifis=1,nfis
          write(outs%fission,'(4(I0,A),ES25.17E3,A,ES25.17E3)') &
            state_id,tab,g,tab,ibm,tab,ifis,tab, &
            real(chi(ibm,ifis,g),real64),tab, &
            real(nufis(ibm,ifis,g),real64)
        enddo
      enddo
      do i=1,scat_lengths(g)
        write(outs%scatter_values,'(3(I0,A),ES25.17E3)') &
          state_id,tab,g,tab,i,tab,real(scat(i,g),real64)
      enddo
    enddo
    deallocate(tranc,sigw,ntot)
    if (relation_mode == 1) then
      xs_relation='DIRECT'
    else if (relation_mode == 2) then
      xs_relation='TRANC'
    else
      call fail('UNRESOLVED SYSTEM/MACRO XS RELATION.')
    endif

    allocate(qfis(track%nreg,expected_groups))
    allocate(qscat(track%nreg,expected_groups))
    allocate(qconsistent(track%nreg,expected_groups))
    allocate(qfis_dp(track%nreg,expected_groups))
    allocate(qscat_dp(track%nreg,expected_groups))
    allocate(qconsistent_dp(track%nreg,expected_groups))
    qfis=0.0_real32
    do r=1,track%nreg
      ibm=track%mat(r)
      do ifis=1,nfis
        fis64=0.0_real64
        do jg=1,expected_groups
          term32=nufis(ibm,ifis,jg)*phi(track%key(r),jg)
          fis64=fis64+real(term32,real64)
        enddo
        fis64=fis64/real(keff,real64)
        fis32=real(fis64,real32)
        do g=1,expected_groups
          qfis(r,g)=qfis(r,g)+chi(ibm,ifis,g)*fis32
        enddo
      enddo
    enddo
    qscat=0.0_real32
    qconsistent=qfis
    do g=1,expected_groups
      do r=1,track%nreg
        ibm=track%mat(r)
        jg=ijj(ibm,g)
        do jnd=1,njj(ibm,g)
          if (jg /= g) then
            term32=scat(ipos(ibm,g)+jnd-1,g)*phi(track%key(r),jg)
            qscat(r,g)=qscat(r,g)+term32
            qconsistent(r,g)=qconsistent(r,g)+term32
          endif
          jg=jg-1
        enddo
      enddo
    enddo
    qfis_dp=0.0_real64
    do r=1,track%nreg
      ibm=track%mat(r)
      do ifis=1,nfis
        fis64=0.0_real64
        do jg=1,expected_groups
          fis64=fis64+real(nufis(ibm,ifis,jg),real64)* &
            real(phi(track%key(r),jg),real64)
        enddo
        fis64=fis64/real(keff,real64)
        do g=1,expected_groups
          qfis_dp(r,g)=qfis_dp(r,g)+ &
            real(chi(ibm,ifis,g),real64)*fis64
        enddo
      enddo
    enddo
    qscat_dp=0.0_real64
    do g=1,expected_groups
      do r=1,track%nreg
        ibm=track%mat(r)
        jg=ijj(ibm,g)
        do jnd=1,njj(ibm,g)
          if (jg /= g) qscat_dp(r,g)=qscat_dp(r,g)+ &
            real(scat(ipos(ibm,g)+jnd-1,g),real64)* &
            real(phi(track%key(r),jg),real64)
          jg=jg-1
        enddo
      enddo
    enddo
    qconsistent_dp=qfis_dp+qscat_dp
    if (any(.not.ieee_is_finite(qfis)).or. &
        any(.not.ieee_is_finite(qscat)).or. &
        any(.not.ieee_is_finite(qconsistent)).or. &
        any(.not.ieee_is_finite(qfis_dp)).or. &
        any(.not.ieee_is_finite(qscat_dp)).or. &
        any(.not.ieee_is_finite(qconsistent_dp))) &
      call fail('NON-FINITE CONSISTENT SOURCE.')

    do g=1,expected_groups
      do r=1,track%nreg
        i=(r-1)/track%nfloor+1
        f=mod(r-1,track%nfloor)+1
        write(outs%flux_source,'(3(I0,A),ES25.17E3,A,ES25.17E3)') &
          state_id,tab,g,tab,r,tab,real(phi(track%key(r),g),real64),tab, &
          real(q_used(track%key(r),g),real64)
        left_current=real(phi(track%ll4+(i-1)*(track%nfloor+1)+f,g),real64)
        right_current=real(phi(track%ll4+(i-1)*(track%nfloor+1)+f+1,g), &
          real64)
        balance_lhs=real(track%volume(r),real64)*( &
          real(tx(track%mat(r),g),real64)- &
          real(s0(track%mat(r),g),real64)+ &
          real(radial(i,track%mat1d(f),g),real64))* &
          real(phi(track%key(r),g),real64)+real(track%area(i),real64)* &
          (right_current-left_current)
        ! Preserve the physical cell-balance parenthesization used by
        ! SPOGBAL: V*((Sigma_t-Sigma_s0+D)*phi-q)+A*(J_R-J_L).
        ! balance_lhs is retained only as an independently reconstructable
        ! operator diagnostic; none of the residual columns is derived from
        ! a differently rounded balance_lhs-V*q expression.
        balance_used=real(track%volume(r),real64)*( &
          (real(tx(track%mat(r),g),real64)- &
          real(s0(track%mat(r),g),real64)+ &
          real(radial(i,track%mat1d(f),g),real64))* &
          real(phi(track%key(r),g),real64)- &
          real(q_used(track%key(r),g),real64))+ &
          real(track%area(i),real64)*(right_current-left_current)
        balance_consistent=real(track%volume(r),real64)*( &
          (real(tx(track%mat(r),g),real64)- &
          real(s0(track%mat(r),g),real64)+ &
          real(radial(i,track%mat1d(f),g),real64))* &
          real(phi(track%key(r),g),real64)-qconsistent_dp(r,g))+ &
          real(track%area(i),real64)*(right_current-left_current)
        balance_with_qconsistent_sp32=real(track%volume(r),real64)*( &
          (real(tx(track%mat(r),g),real64)- &
          real(s0(track%mat(r),g),real64)+ &
          real(radial(i,track%mat1d(f),g),real64))* &
          real(phi(track%key(r),g),real64)- &
          real(qconsistent(r,g),real64))+ &
          real(track%area(i),real64)*(right_current-left_current)
        mismatch=real(q_used(track%key(r),g),real64)- &
          qconsistent_dp(r,g)
        call write_cell_row(outs%consistent,state_id,f,g,i, &
          real(track%volume(r),real64),balance_lhs, &
          real(q_used(track%key(r),g),real64),qconsistent_dp(r,g), &
          balance_used,balance_consistent,qscat_dp(r,g),qfis_dp(r,g), &
          real(qconsistent(r,g),real64),balance_with_qconsistent_sp32, &
          mismatch, &
          real(phi(track%key(r),g),real64),track%mat(r),track%mat1d(f), &
          real(tx(track%mat(r),g),real64), &
          real(s0(track%mat(r),g),real64), &
          real(radial(i,track%mat1d(f),g),real64),left_current,right_current)
      enddo
      do i=1,track%nreg2d
        do face=1,track%nfloor+1
          j=(track%ll4+(i-1)*(track%nfloor+1)+face)
          write(outs%currents,'(4(I0,A),I0,A,ES25.17E3)') &
            state_id,tab,g,tab,i,tab,face,tab,j,tab,real(phi(j,g),real64)
        enddo
      enddo
    enddo

    total_res=0.0_real64
    total_scale=0.0_real64
    gmax_calc=0.0_real32
    do g=1,expected_groups
      cell_integral=0.0_real64
      scale=0.0_real64
      do i=1,track%nreg2d
        do f=1,track%nfloor
          r=(i-1)*track%nfloor+f
          ibm=track%mat(r)
          cell=(real(tx(ibm,g),real64)-real(s0(ibm,g),real64)+ &
            real(radial(i,track%mat1d(f),g),real64))* &
            real(phi(track%key(r),g),real64)- &
            real(q_used(track%key(r),g),real64)
          cell_integral=cell_integral+real(track%volume(r),real64)*cell
          left_current=real(phi(track%ll4+(i-1)*(track%nfloor+1)+f,g), &
            real64)
          right_current=real(phi(track%ll4+(i-1)*(track%nfloor+1)+f+1,g), &
            real64)
          cell_scale=real(track%volume(r),real64)*( &
            abs(real(tx(ibm,g),real64)*real(phi(track%key(r),g),real64))+ &
            abs(real(s0(ibm,g),real64)*real(phi(track%key(r),g),real64))+ &
            abs(real(radial(i,track%mat1d(f),g),real64)* &
              real(phi(track%key(r),g),real64))+ &
            abs(real(q_used(track%key(r),g),real64)))
          scale=scale+cell_scale
        enddo
      enddo
      axial=0.0_real64
      do i=1,track%nreg2d
        axial=axial+real(track%area(i),real64)*( &
          real(phi(track%ll4+(i-1)*(track%nfloor+1)+track%nfloor+1,g), &
            real64)- &
          real(phi(track%ll4+(i-1)*(track%nfloor+1)+1,g),real64))
      enddo
      residual=cell_integral+axial
      scale=scale+abs(axial)
      if (scale <= 0.0_real64) call fail('ZERO GROUP BALANCE SCALE.')
      signed_group=real(residual/scale,real32)
      gmax_calc=max(gmax_calc,abs(signed_group))
      total_res=total_res+residual
      total_scale=total_scale+scale
      write(outs%balance,'(2(I0,A),5(ES25.17E3,A),ES25.17E3)') &
        state_id,tab,g,tab,cell_integral,tab,axial,tab,residual,tab,scale,tab, &
        real(signed_group,real64),tab,abs(residual)
    enddo
    if (total_scale <= 0.0_real64) call fail('ZERO TOTAL BALANCE SCALE.')
    gbal_calc=real(abs(total_res)/total_scale,real32)
    write(label,'(A,I0)') 'REBUILT SPOT-GBAL STATE ',state_id
    call require_float_bits(gbal_calc,gbal_stored,label)
    write(label,'(A,I0)') 'REBUILT SPOT-GBAL-MAX STATE ',state_id
    call require_float_bits(gmax_calc,gmax_stored,label)
    call write_state_meta(outs%state_meta,state_id,keff,track,nmix,nfis, &
      xs_relation,gbal_stored,gbal_calc,gmax_stored,gmax_calc)

    deallocate(qconsistent_dp,qscat_dp,qfis_dp,qconsistent,qscat,qfis)
    deallocate(scat_lengths,ipos,ijj,njj,scat,nufis,chi)
    deallocate(radial,s0,tx,q_used,phi)
    call LCMCL(macro,1)
    write(6,'(A,1X,I0,4(1X,ES25.17E3),1X,A)') &
      'RAWFROZEN STATE',state_id,real(gbal_stored,real64), &
      real(gbal_calc,real64),real(gmax_stored,real64), &
      real(gmax_calc,real64),trim(xs_relation)
  end subroutine process_state


  subroutine write_cell_row(unit0,state_id,floor0,group0,region0,volume, &
      balance_lhs,q_used,q_consistent,balance_used,balance_consistent, &
      qscatter,qfission,qconsistent_sp32,balance_with_qconsistent_sp32, &
      source_mismatch,phi,material,snapshot,tx,s0,d_radial,current_left, &
      current_right)
    integer, intent(in) :: unit0,state_id,floor0,group0,region0
    integer, intent(in) :: material,snapshot
    real(real64), intent(in) :: volume,balance_lhs,q_used,q_consistent
    real(real64), intent(in) :: balance_used,balance_consistent
    real(real64), intent(in) :: qscatter,qfission,qconsistent_sp32
    real(real64), intent(in) :: balance_with_qconsistent_sp32
    real(real64), intent(in) :: source_mismatch,phi
    real(real64), intent(in) :: tx,s0,d_radial,current_left,current_right

    write(unit0,'(4(I0,A),12(ES25.17E3,A),2(I0,A),4(ES25.17E3,A),'// &
      'ES25.17E3)') state_id,tab,floor0,tab,group0,tab,region0,tab, &
      volume,tab,balance_lhs,tab,q_used,tab,q_consistent,tab, &
      balance_used,tab,balance_consistent,tab,qscatter,tab,qfission,tab, &
      qconsistent_sp32,tab,balance_with_qconsistent_sp32,tab, &
      source_mismatch,tab, &
      phi,tab,material,tab,snapshot,tab,tx,tab,s0,tab,d_radial,tab, &
      current_left,tab,current_right
  end subroutine write_cell_row


  subroutine open_outputs(outdir,outs)
    character(len=*), intent(in) :: outdir
    type(output_units), intent(out) :: outs

    call open_table(outs%state_meta,outdir//'/state_meta.tsv')
    call open_table(outs%geometry,outdir//'/geometry.tsv')
    call open_table(outs%flux_source,outdir//'/flux_source.tsv')
    call open_table(outs%currents,outdir//'/currents.tsv')
    call open_table(outs%operator_xs,outdir//'/operator_xs.tsv')
    call open_table(outs%radial,outdir//'/radial_operator.tsv')
    call open_table(outs%basis,outdir//'/raw_basis.tsv')
    call open_table(outs%pod,outdir//'/pod_meta.tsv')
    call open_table(outs%fission,outdir//'/fission_xs.tsv')
    call open_table(outs%scatter_map,outdir//'/scatter_map.tsv')
    call open_table(outs%scatter_values,outdir//'/scatter_values.tsv')
    call open_table(outs%consistent,outdir//'/raw_cells.tsv')
    call open_table(outs%balance,outdir//'/group_balance.tsv')
    write(outs%state_meta,'(A)') 'state'//tab//'keff'//tab//'ngroup'//tab// &
      'nunk'//tab//'nreg'//tab//'nreg2d'//tab//'nfloor'//tab//'nsnap'//tab// &
      'll4'//tab//'ll5'//tab//'nmix'//tab//'nfis'//tab//'xs_relation'//tab// &
      'gbal_stored'//tab//'gbal_rebuilt'//tab//'gbal_max_stored'//tab// &
      'gbal_max_rebuilt'
    write(outs%geometry,'(A)') 'region'//tab//'radial'//tab//'floor'//tab// &
      'snapshot'//tab//'material'//tab//'key'//tab//'volume'//tab//'area'// &
      tab//'dz'
    write(outs%flux_source,'(A)') &
      'state'//tab//'group'//tab//'region'//tab//'phi'//tab//'q_used'
    write(outs%currents,'(A)') 'state'//tab//'group'//tab//'radial'//tab// &
      'face'//tab//'unknown'//tab//'current'
    write(outs%operator_xs,'(A)') 'state'//tab//'group'//tab//'material'// &
      tab//'tx'//tab//'s0'//tab//'macro_ntot0'//tab//'macro_sigw00'//tab// &
      'macro_tranc'
    write(outs%radial,'(A)') 'state'//tab//'group'//tab//'radial'//tab// &
      'snapshot'//tab//'d_radial'
    write(outs%basis,'(A)') 'state'//tab//'group'//tab//'region'//tab// &
      'volume'//tab//'basis'
    write(outs%pod,'(A)') 'state'//tab//'group'//tab//'nmode'//tab// &
      'nsnap'//tab//'coeff_1'//tab//'coeff_2'//tab//'coeff_3'//tab// &
      'sigma_1'//tab//'sigma_2'//tab//'sigma_3'//tab//'rec_err'//tab//'ortho'
    write(outs%fission,'(A)') 'state'//tab//'group'//tab//'material'//tab// &
      'family'//tab//'chi'//tab//'nusigf'
    write(outs%scatter_map,'(A)') 'state'//tab//'group'//tab//'material'// &
      tab//'njj'//tab//'ijj'//tab//'ipos'
    write(outs%scatter_values,'(A)') &
      'state'//tab//'group'//tab//'offset'//tab//'scat00'
    write(outs%consistent,'(A)') 'state'//tab//'floor'//tab//'group'//tab// &
      'region'//tab//'volume'//tab//'balance_lhs'//tab//'q_used'//tab// &
      'q_consistent'//tab//'balance_used'//tab//'balance_consistent'//tab// &
      'q_scatter_consistent'//tab//'q_fission_consistent'//tab// &
      'q_consistent_sp32'//tab//'balance_with_q_consistent_sp32'//tab// &
      'source_mismatch'//tab//'phi'//tab//'material'//tab//'snapshot'//tab// &
      'tx'//tab//'s0'//tab//'d_radial'//tab//'current_left'//tab// &
      'current_right'
    write(outs%balance,'(A)') 'state'//tab//'group'//tab//'cell_integral'// &
      tab//'axial'//tab//'residual'//tab//'scale'//tab//'signed_normalized'// &
      tab//'abs_residual'
  end subroutine open_outputs


  subroutine close_outputs(outs)
    type(output_units), intent(in) :: outs
    integer :: ios

    close(outs%state_meta,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%geometry,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%flux_source,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%currents,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%operator_xs,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%radial,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%basis,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%pod,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%fission,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%scatter_map,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%scatter_values,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%consistent,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
    close(outs%balance,iostat=ios); if (ios /= 0) call fail('CLOSE FAILED.')
  end subroutine close_outputs


  subroutine write_geometry(track,unit0)
    type(track_data), intent(in) :: track
    integer, intent(in) :: unit0
    integer :: r,i,f

    do r=1,track%nreg
      i=(r-1)/track%nfloor+1
      f=mod(r-1,track%nfloor)+1
      write(unit0,'(6(I0,A),2(ES25.17E3,A),ES25.17E3)') &
        r,tab,i,tab,f,tab,track%mat1d(f),tab,track%mat(r),tab, &
        track%key(r),tab,real(track%volume(r),real64),tab, &
        real(track%area(i),real64),tab,real(track%dz(f),real64)
    enddo
  end subroutine write_geometry


  subroutine write_pod_row(unit0,state_id,g,nmode,nsnap,coeff,sigma, &
      rec_err,ortho)
    integer, intent(in) :: unit0,state_id,g,nmode,nsnap
    real(real32), intent(in) :: coeff(:)
    real(real64), intent(in) :: sigma(:),rec_err,ortho

    write(unit0,'(4(I0,A),7(ES25.17E3,A),ES25.17E3)') &
      state_id,tab,g,tab,nmode,tab,nsnap,tab, &
      real(coeff(1),real64),tab,real(coeff(2),real64),tab, &
      real(coeff(3),real64),tab,sigma(1),tab,sigma(2),tab,sigma(3),tab, &
      rec_err,tab,ortho
  end subroutine write_pod_row


  subroutine write_state_meta(unit0,state_id,keff,track,nmix,nfis, &
      xs_relation,gbal_stored,gbal_calc,gmax_stored,gmax_calc)
    integer, intent(in) :: unit0,state_id,nmix,nfis
    real(real32), intent(in) :: keff,gbal_stored,gbal_calc
    real(real32), intent(in) :: gmax_stored,gmax_calc
    type(track_data), intent(in) :: track
    character(len=*), intent(in) :: xs_relation

    write(unit0,'(I0,A,ES25.17E3,A,10(I0,A),A,A,3(ES25.17E3,A),ES25.17E3)') &
      state_id,tab,real(keff,real64),tab,expected_groups,tab,track%nunk,tab, &
      track%nreg,tab,track%nreg2d,tab,track%nfloor,tab,track%nsnap,tab, &
      track%ll4,tab,track%ll5,tab,nmix,tab,nfis,tab,trim(xs_relation),tab, &
      real(gbal_stored,real64),tab,real(gbal_calc,real64),tab, &
      real(gmax_stored,real64),tab,real(gmax_calc,real64)
  end subroutine write_state_meta


  subroutine open_table(unit0,path)
    integer, intent(out) :: unit0
    character(len=*), intent(in) :: path
    integer :: ios
    character(len=2048) :: iomsg

    open(newunit=unit0,file=path,status='replace',action='write', &
      form='formatted',iostat=ios,iomsg=iomsg)
    if (ios /= 0) call fail('CANNOT OPEN '//trim(path)//': '//trim(iomsg))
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
      call fail(trim(owner)//' FORBIDDEN RECORD '//trim(name)//' PRESENT.')
  end subroutine require_absent


  subroutine require_directory_item(list_ptr,index0,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= -1).or.(type_found /= 0)) &
      call fail(trim(owner)//' ITEM IS NOT A DIRECTORY.')
  end subroutine require_directory_item


  subroutine require_list_item(list_ptr,index0,length_expected, &
      type_expected,owner)
    type(c_ptr), intent(in) :: list_ptr
    integer, intent(in) :: index0,length_expected,type_expected
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found

    call LCMLEL(list_ptr,index0,length_found,type_found)
    if ((length_found /= length_expected).or. &
        (type_found /= type_expected)) &
      call fail(trim(owner)//' INVALID LIST ITEM.')
  end subroutine require_list_item


  subroutine require_float_bits(actual,expected,owner)
    real(real32), intent(in) :: actual,expected
    character(len=*), intent(in) :: owner

    if (real32_bits(actual) /= real32_bits(expected)) then
      write(0,'(A,2(1X,ES25.17E3),2(1X,Z8.8))') trim(owner), &
        real(actual,real64),real(expected,real64), &
        real32_bits(actual),real32_bits(expected)
      call fail(trim(owner)//' DOES NOT BIT-MATCH.')
    endif
  end subroutine require_float_bits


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

    write(0,'(A)') 'RAWFROZEN ERROR: '//trim(message)
    error stop 2
  end subroutine fail

end program raw_frozen_scalar_residual
