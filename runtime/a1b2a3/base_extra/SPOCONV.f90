!DECK SPOCONV
subroutine SPOCONV(nentry,hentry,ientry,jentry,kentry)
  ! Compare two adjacent completed SPOT direct-map states.
  !
  !   SNAP := SPOCONV: SNAP PREV_ARCH :: ;
  !
  ! The three residuals are dimensionless and contain no fitted tolerance:
  ! reactivity distance, relative LEAK1D infinity distance, and one global
  ! volume-weighted scalar-flux least-squares shape distance.  The latter
  ! removes only the single arbitrary normalization of an eigenvector.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  implicit none

  integer, parameter :: nstate=40
  integer, parameter :: expected_snapshots=3,expected_groups=370
  integer, intent(in) :: nentry,ientry(nentry),jentry(nentry)
  character(len=12), intent(in) :: hentry(nentry)
  type(c_ptr), intent(in) :: kentry(nentry)

  integer :: nsnap_c,nsnap_p,isnap,igr,ireg,iunk,nreg,nunk
  integer :: indic,nitma,active_cells,previous_length,previous_type
  integer :: state_tc(nstate),state_tp(nstate)
  integer :: state_fc(nstate),state_fp(nstate)
  integer, allocatable :: mat_c(:),mat_p(:),key_c(:),key_p(:)
  real, allocatable :: volume_c(:),volume_p(:),phi_c(:),phi_p(:)
  real, allocatable :: leak_c(:),leak_p(:)
  real :: flott
  double precision :: dflott,k_c,k_p,r_rho,r_leak,r_phi
  double precision :: leak_delta,leak_scale_c,leak_scale_p,leak_scale
  double precision :: dot_cp,norm_c2,norm_p2,residual2,scale_c
  double precision :: value_c,value_p,weight
  character(len=4) :: text4
  character(len=12) :: signature
  character(len=40) :: owner_c,owner_p
  type(c_ptr) :: tracks_c,tracks_p,fluxes_c,fluxes_p
  type(c_ptr) :: track_c,track_p,flux_c,flux_p,list_c,list_p
  type(c_ptr) :: previous_archive,previous_list

  if (nentry /= 2) call XABORT('SPOCONV: TWO ENTRIES EXPECTED.')
  if (any((ientry /= 1).and.(ientry /= 2))) &
    call XABORT('SPOCONV: LCM ENTRIES EXPECTED.')
  if ((jentry(1) /= 1).or.(jentry(2) /= 2)) &
    call XABORT('SPOCONV: MODIFIABLE CURRENT AND READ-ONLY PREVIOUS EXPECTED.')

  call require_record(kentry(1),'SIGNATURE',3,3,'CURRENT ARCHIVE')
  call LCMGTC(kentry(1),'SIGNATURE',12,signature)
  if (signature /= 'L_ARCHIVE') &
    call XABORT('SPOCONV: CURRENT ENTRY IS NOT L_ARCHIVE.')
  ! BACKUP keeps the saved object name.  PREV_ARCH is therefore a one-item
  ! archive whose SNAP list contains the preceding completed L_ARCHIVE.
  call require_record(kentry(2),'SIGNATURE',3,3,'PREVIOUS BACKUP')
  call LCMGTC(kentry(2),'SIGNATURE',12,signature)
  if (signature /= 'L_ARCHIVE') &
    call XABORT('SPOCONV: PREVIOUS ENTRY IS NOT A BACKUP ARCHIVE.')
  call require_record(kentry(2),'SNAP',1,10,'PREVIOUS BACKUP')
  previous_list=LCMGID(kentry(2),'SNAP')
  call LCMLEL(previous_list,1,previous_length,previous_type)
  if ((previous_length /= -1).or.(previous_type /= 0)) &
    call XABORT('SPOCONV: SAVED SNAP ITEM IS NOT A DIRECTORY.')
  previous_archive=LCMGIL(previous_list,1)
  call require_record(previous_archive,'SIGNATURE',3,3,'PREVIOUS ARCHIVE')
  call LCMGTC(previous_archive,'SIGNATURE',12,signature)
  if (signature /= 'L_ARCHIVE') &
    call XABORT('SPOCONV: SAVED PREVIOUS ENTRY IS NOT L_ARCHIVE.')
  call require_record(kentry(1),'LISTDIM',1,1,'CURRENT ARCHIVE')
  call require_record(previous_archive,'LISTDIM',1,1,'PREVIOUS ARCHIVE')
  call LCMGET(kentry(1),'LISTDIM',nsnap_c)
  call LCMGET(previous_archive,'LISTDIM',nsnap_p)
  if ((nsnap_c /= expected_snapshots).or.(nsnap_p /= nsnap_c)) &
    call XABORT('SPOCONV: EXACTLY THREE MATCHING SNAPSHOTS EXPECTED.')
  call require_record(kentry(1),'TRACK',nsnap_c,10,'CURRENT ARCHIVE')
  call require_record(previous_archive,'TRACK',nsnap_p,10,'PREVIOUS ARCHIVE')
  call require_record(kentry(1),'FLUX',nsnap_c,10,'CURRENT ARCHIVE')
  call require_record(previous_archive,'FLUX',nsnap_p,10,'PREVIOUS ARCHIVE')
  call require_record(kentry(1),'SPOT-ITER-K',1,4,'CURRENT ARCHIVE')
  call require_record(previous_archive,'SPOT-ITER-K',1,4,'PREVIOUS ARCHIVE')
  call LCMGET(kentry(1),'SPOT-ITER-K',k_c)
  call LCMGET(previous_archive,'SPOT-ITER-K',k_p)
  if ((.not.ieee_is_finite(k_c)).or.(k_c <= 0.0d0).or. &
      (.not.ieee_is_finite(k_p)).or.(k_p <= 0.0d0)) &
    call XABORT('SPOCONV: POSITIVE FINITE ITERATION K VALUES EXPECTED.')

  call REDGET(indic,nitma,flott,text4,dflott)
  if ((indic /= 3).or.(text4 /= ';')) &
    call XABORT('SPOCONV: ; CHARACTER EXPECTED.')

  tracks_c=LCMGID(kentry(1),'TRACK')
  tracks_p=LCMGID(previous_archive,'TRACK')
  fluxes_c=LCMGID(kentry(1),'FLUX')
  fluxes_p=LCMGID(previous_archive,'FLUX')
  leak_delta=0.0d0
  leak_scale_c=0.0d0
  leak_scale_p=0.0d0
  dot_cp=0.0d0
  norm_c2=0.0d0
  norm_p2=0.0d0
  active_cells=0

  do isnap=1,nsnap_c
    write(owner_c,'(A,I0)') 'CURRENT SNAPSHOT ',isnap
    write(owner_p,'(A,I0)') 'PREVIOUS SNAPSHOT ',isnap
    track_c=LCMGIL(tracks_c,isnap)
    track_p=LCMGIL(tracks_p,isnap)
    flux_c=LCMGIL(fluxes_c,isnap)
    flux_p=LCMGIL(fluxes_p,isnap)

    call require_record(track_c,'SIGNATURE',3,3,owner_c)
    call LCMGTC(track_c,'SIGNATURE',12,signature)
    if (signature /= 'L_TRACK') &
      call XABORT('SPOCONV: CURRENT SNAPSHOT TRACK IS NOT L_TRACK.')
    call require_record(track_p,'SIGNATURE',3,3,owner_p)
    call LCMGTC(track_p,'SIGNATURE',12,signature)
    if (signature /= 'L_TRACK') &
      call XABORT('SPOCONV: PREVIOUS SNAPSHOT TRACK IS NOT L_TRACK.')
    call require_record(flux_c,'SIGNATURE',3,3,owner_c)
    call LCMGTC(flux_c,'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') &
      call XABORT('SPOCONV: CURRENT SNAPSHOT FLUX IS NOT L_FLUX.')
    call require_record(flux_p,'SIGNATURE',3,3,owner_p)
    call LCMGTC(flux_p,'SIGNATURE',12,signature)
    if (signature /= 'L_FLUX') &
      call XABORT('SPOCONV: PREVIOUS SNAPSHOT FLUX IS NOT L_FLUX.')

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
    if ((nreg <= 0).or.(nunk <= 0).or.any(state_tc /= state_tp).or. &
        (state_fc(1) /= expected_groups).or. &
        (state_fp(1) /= expected_groups).or. &
        (state_fc(2) /= nunk).or.(state_fp(2) /= nunk)) &
      call XABORT('SPOCONV: INCONSISTENT SNAPSHOT FLUX/TRACK LAYOUT.')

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
      call XABORT('SPOCONV: SNAPSHOT GEOMETRY LAYOUT CHANGED.')
    if (any(.not.ieee_is_finite(volume_c)).or. &
        any(.not.ieee_is_finite(leak_c)).or. &
        any(.not.ieee_is_finite(leak_p))) &
      call XABORT('SPOCONV: NON-FINITE VOLUME OR LEAK1D VALUE.')
    do ireg=1,nreg
      if (mat_c(ireg) <= 0) cycle
      if ((key_c(ireg) <= 0).or.(key_c(ireg) > nunk).or. &
          (volume_c(ireg) <= 0.0)) &
        call XABORT('SPOCONV: INVALID ACTIVE RADIAL CELL.')
      active_cells=active_cells+1
    enddo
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
        call XABORT('SPOCONV: NON-FINITE SNAPSHOT FLUX.')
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

  if ((active_cells <= 0).or.(.not.ieee_is_finite(dot_cp)).or. &
      (.not.ieee_is_finite(norm_c2)).or.(norm_c2 <= 0.0d0).or. &
      (.not.ieee_is_finite(norm_p2)).or.(norm_p2 <= 0.0d0)) &
    call XABORT('SPOCONV: INVALID GLOBAL FLUX INNER PRODUCT.')
  scale_c=dot_cp/norm_p2
  if (.not.ieee_is_finite(scale_c)) &
    call XABORT('SPOCONV: NON-FINITE GLOBAL FLUX SCALE.')

  residual2=0.0d0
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
  if (leak_scale == 0.0d0) then
    if (leak_delta /= 0.0d0) &
      call XABORT('SPOCONV: ZERO LEAK SCALE WITH NONZERO DIFFERENCE.')
    r_leak=0.0d0
  else
    r_leak=leak_delta/leak_scale
  endif
  r_rho=abs(1.0d0/k_c-1.0d0/k_p)
  if ((.not.ieee_is_finite(residual2)).or.(residual2 < 0.0d0)) &
    call XABORT('SPOCONV: INVALID GLOBAL FLUX RESIDUAL NORM.')
  r_phi=sqrt(residual2/norm_c2)
  if ((.not.ieee_is_finite(r_rho)).or.(r_rho < 0.0d0).or. &
      (.not.ieee_is_finite(r_leak)).or.(r_leak < 0.0d0).or. &
      (.not.ieee_is_finite(r_phi)).or.(r_phi < 0.0d0)) &
    call XABORT('SPOCONV: NON-FINITE OR NEGATIVE OUTER RESIDUAL.')

  call LCMPUT(kentry(1),'SPOT-R-RHO',1,4,r_rho)
  call LCMPUT(kentry(1),'SPOT-R-LEAK',1,4,r_leak)
  call LCMPUT(kentry(1),'SPOT-R-PHI',1,4,r_phi)
  write(6,'(A,1P,3E13.5)') 'SPOCONV RRHO/RLEAK/RPHI ', &
    r_rho,r_leak,r_phi
  write(6,'(A,1P,5E24.16)') 'SPOCONV PHI DOT/NC2/NP2/RES2/SCALE ', &
    dot_cp,norm_c2,norm_p2,residual2,scale_c

  return

contains

  subroutine require_record(ip,name,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: ip
    character(len=*), intent(in) :: name,owner
    integer, intent(in) :: expected_length,expected_type
    integer :: length_found,type_found
    character(len=131) :: message

    call LCMLEN(ip,name,length_found,type_found)
    if ((length_found /= expected_length).or.(type_found /= expected_type)) then
      write(message,'(A,A,A,A,A,I0,A,I0,A,I0,A,I0)') &
        'SPOCONV: ',trim(owner),' RECORD ',trim(name), &
        ' HAS LENGTH/TYPE ',length_found,'/',type_found, &
        '; EXPECTED ',expected_length,'/',expected_type
      call XABORT(message)
    endif
  end subroutine require_record

  subroutine require_list_item(ip,index,expected_length,expected_type,owner)
    type(c_ptr), intent(in) :: ip
    integer, intent(in) :: index,expected_length,expected_type
    character(len=*), intent(in) :: owner
    integer :: length_found,type_found
    character(len=131) :: message

    call LCMLEL(ip,index,length_found,type_found)
    if ((length_found /= expected_length).or.(type_found /= expected_type)) then
      write(message,'(A,A,A,I0,A,I0,A,I0,A,I0,A,I0)') &
        'SPOCONV: ',trim(owner),' FLUX ITEM ',index, &
        ' HAS LENGTH/TYPE ',length_found,'/',type_found, &
        '; EXPECTED ',expected_length,'/',expected_type
      call XABORT(message)
    endif
  end subroutine require_list_item

end subroutine SPOCONV
