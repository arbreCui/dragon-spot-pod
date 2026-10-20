!DECK SPOCOMP
subroutine SPOCOMP(nentry,hentry,ientry,jentry,kentry)
  ! Compare two multigroup SPOT flux objects on one identical tracking.
  ! Each complete active-cell scalar-flux/algebraic-source field is normalized
  ! by its own volume-weighted L1 norm before the shape distance is formed.
  ! SOUR is the scalar algebraic right-hand side stored by FLU; it is not a
  ! separately reconstructed physical collision or pure-fission source.
  ! Higher angular moments and interface unknowns are intentionally omitted.
  ! No fitted scaling, tolerance, or physical-field modification is applied.
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  implicit none

  integer, parameter :: nstate=40
  integer, intent(in) :: nentry,ientry(nentry),jentry(nentry)
  character(len=12), intent(in) :: hentry(nentry)
  type(c_ptr), intent(in) :: kentry(nentry)

  integer :: state_a(nstate),state_b(nstate),state_t(nstate)
  integer :: ngrp,nunk,nreg,igr,ireg,iunk
  integer :: indic,nitma
  integer, allocatable :: mat(:),keyflx(:)
  real, allocatable :: volume(:),phi_a(:),phi_b(:),src_a(:),src_b(:)
  real :: flott,k_a,k_b
  double precision :: dflott,phi_norm_a,phi_norm_b,src_norm_a,src_norm_b
  double precision :: phi_distance,src_distance,rho_distance
  character(len=4) :: text4
  character(len=12) :: signature,track_type
  type(c_ptr) :: jp_phi_a,jp_phi_b,jp_src_a,jp_src_b

  if (nentry /= 3) call XABORT('SPOCOMP: THREE ENTRIES EXPECTED.')
  if (any((ientry /= 1).and.(ientry /= 2))) &
    call XABORT('SPOCOMP: LCM ENTRIES EXPECTED.')
  if ((jentry(1) /= 1).or.any(jentry(2:3) /= 2)) &
    call XABORT('SPOCOMP: MODIFIABLE FLUX AND TWO INPUTS EXPECTED.')

  call require_record(kentry(1),'SIGNATURE',3,3,'FIRST FLUX')
  call LCMGTC(kentry(1),'SIGNATURE',12,signature)
  if (signature /= 'L_FLUX') &
    call XABORT('SPOCOMP: '//trim(hentry(1))//' IS NOT L_FLUX.')
  call require_record(kentry(2),'SIGNATURE',3,3,'SECOND FLUX')
  call LCMGTC(kentry(2),'SIGNATURE',12,signature)
  if (signature /= 'L_FLUX') &
    call XABORT('SPOCOMP: '//trim(hentry(2))//' IS NOT L_FLUX.')
  call require_record(kentry(3),'SIGNATURE',3,3,'TRACKING')
  call LCMGTC(kentry(3),'SIGNATURE',12,signature)
  if (signature /= 'L_TRACK') call XABORT('SPOCOMP: L_TRACK EXPECTED.')
  call require_record(kentry(3),'TRACK-TYPE',3,3,'TRACKING')
  call LCMGTC(kentry(3),'TRACK-TYPE',12,track_type)
  if (track_type /= 'SPOT') call XABORT('SPOCOMP: SPOT TRACK EXPECTED.')

  call require_record(kentry(1),'STATE-VECTOR',nstate,1,'FIRST FLUX')
  call require_record(kentry(2),'STATE-VECTOR',nstate,1,'SECOND FLUX')
  call require_record(kentry(3),'STATE-VECTOR',nstate,1,'TRACKING')
  call LCMGET(kentry(1),'STATE-VECTOR',state_a)
  call LCMGET(kentry(2),'STATE-VECTOR',state_b)
  call LCMGET(kentry(3),'STATE-VECTOR',state_t)
  ngrp=state_a(1)
  nunk=state_a(2)
  nreg=state_t(1)
  if ((ngrp <= 0).or.(nunk <= 0).or.(nreg <= 0).or. &
      (state_b(1) /= ngrp).or.(state_b(2) /= nunk).or. &
      (state_t(2) /= nunk)) &
    call XABORT('SPOCOMP: INCONSISTENT FLUX/TRACK DIMENSIONS.')

  call require_record(kentry(1),'FLUX',ngrp,10,'FIRST FLUX')
  call require_record(kentry(1),'SOUR',ngrp,10,'FIRST FLUX')
  call require_record(kentry(1),'K-EFFECTIVE',1,2,'FIRST FLUX')
  call require_record(kentry(2),'FLUX',ngrp,10,'SECOND FLUX')
  call require_record(kentry(2),'SOUR',ngrp,10,'SECOND FLUX')
  call require_record(kentry(2),'K-EFFECTIVE',1,2,'SECOND FLUX')
  call require_record(kentry(3),'MATCOD',nreg,1,'TRACKING')
  call require_record(kentry(3),'KEYFLX',nreg,1,'TRACKING')
  call require_record(kentry(3),'VOLUME',nreg,2,'TRACKING')

  allocate(mat(nreg),keyflx(nreg),volume(nreg))
  allocate(phi_a(nunk),phi_b(nunk),src_a(nunk),src_b(nunk))
  call LCMGET(kentry(3),'MATCOD',mat)
  call LCMGET(kentry(3),'KEYFLX',keyflx)
  call LCMGET(kentry(3),'VOLUME',volume)
  call LCMGET(kentry(1),'K-EFFECTIVE',k_a)
  call LCMGET(kentry(2),'K-EFFECTIVE',k_b)
  if (any(.not.ieee_is_finite(volume)).or.any(volume <= 0.0)) &
    call XABORT('SPOCOMP: INVALID TRACK VOLUMES.')
  if ((.not.ieee_is_finite(k_a)).or.(k_a <= 0.0).or. &
      (.not.ieee_is_finite(k_b)).or.(k_b <= 0.0)) &
    call XABORT('SPOCOMP: INVALID K-EFFECTIVE.')
  do ireg=1,nreg
    if ((mat(ireg) > 0).and. &
        ((keyflx(ireg) <= 0).or.(keyflx(ireg) > nunk))) &
      call XABORT('SPOCOMP: INVALID ACTIVE-REGION FLUX KEY.')
  enddo

  ! No option or numerical threshold follows the module call.
  call REDGET(indic,nitma,flott,text4,dflott)
  if ((indic /= 3).or.(text4 /= ';')) &
    call XABORT('SPOCOMP: ; CHARACTER EXPECTED.')

  jp_phi_a=LCMGID(kentry(1),'FLUX')
  jp_src_a=LCMGID(kentry(1),'SOUR')
  jp_phi_b=LCMGID(kentry(2),'FLUX')
  jp_src_b=LCMGID(kentry(2),'SOUR')
  phi_norm_a=0.0d0
  phi_norm_b=0.0d0
  src_norm_a=0.0d0
  src_norm_b=0.0d0
  do igr=1,ngrp
    call require_list_item(jp_phi_a,igr,nunk,2,'FIRST FLUX/FLUX')
    call require_list_item(jp_src_a,igr,nunk,2,'FIRST FLUX/SOUR')
    call require_list_item(jp_phi_b,igr,nunk,2,'SECOND FLUX/FLUX')
    call require_list_item(jp_src_b,igr,nunk,2,'SECOND FLUX/SOUR')
    call LCMGDL(jp_phi_a,igr,phi_a)
    call LCMGDL(jp_src_a,igr,src_a)
    call LCMGDL(jp_phi_b,igr,phi_b)
    call LCMGDL(jp_src_b,igr,src_b)
    if (any(.not.ieee_is_finite(phi_a)).or. &
        any(.not.ieee_is_finite(phi_b)).or. &
        any(.not.ieee_is_finite(src_a)).or. &
        any(.not.ieee_is_finite(src_b))) &
      call XABORT('SPOCOMP: NON-FINITE FLUX OR SOURCE.')
    do ireg=1,nreg
      if (mat(ireg) <= 0) cycle
      iunk=keyflx(ireg)
      phi_norm_a=phi_norm_a+dble(volume(ireg))*abs(dble(phi_a(iunk)))
      phi_norm_b=phi_norm_b+dble(volume(ireg))*abs(dble(phi_b(iunk)))
      src_norm_a=src_norm_a+dble(volume(ireg))*abs(dble(src_a(iunk)))
      src_norm_b=src_norm_b+dble(volume(ireg))*abs(dble(src_b(iunk)))
    enddo
  enddo
  if ((.not.ieee_is_finite(phi_norm_a)).or.(phi_norm_a <= 0.0d0).or. &
      (.not.ieee_is_finite(phi_norm_b)).or.(phi_norm_b <= 0.0d0).or. &
      (.not.ieee_is_finite(src_norm_a)).or.(src_norm_a <= 0.0d0).or. &
      (.not.ieee_is_finite(src_norm_b)).or.(src_norm_b <= 0.0d0)) &
    call XABORT('SPOCOMP: INVALID FLUX OR SOURCE NORM.')

  phi_distance=0.0d0
  src_distance=0.0d0
  do igr=1,ngrp
    call LCMGDL(jp_phi_a,igr,phi_a)
    call LCMGDL(jp_src_a,igr,src_a)
    call LCMGDL(jp_phi_b,igr,phi_b)
    call LCMGDL(jp_src_b,igr,src_b)
    do ireg=1,nreg
      if (mat(ireg) <= 0) cycle
      iunk=keyflx(ireg)
      phi_distance=phi_distance+dble(volume(ireg))*abs( &
        dble(phi_a(iunk))/phi_norm_a-dble(phi_b(iunk))/phi_norm_b)
      src_distance=src_distance+dble(volume(ireg))*abs( &
        dble(src_a(iunk))/src_norm_a-dble(src_b(iunk))/src_norm_b)
    enddo
  enddo
  if ((.not.ieee_is_finite(phi_distance)).or.(phi_distance < 0.0d0).or. &
      (.not.ieee_is_finite(src_distance)).or.(src_distance < 0.0d0)) &
    call XABORT('SPOCOMP: INVALID NORMALIZED DISTANCE.')
  rho_distance=abs(1.0d0/dble(k_a)-1.0d0/dble(k_b))
  if ((.not.ieee_is_finite(rho_distance)).or.(rho_distance < 0.0d0)) &
    call XABORT('SPOCOMP: INVALID REACTIVITY DISTANCE.')

  call LCMPUT(kentry(1),'SPOT-CMP-PHI',1,4,phi_distance)
  call LCMPUT(kentry(1),'SPOT-CMP-SRC',1,4,src_distance)
  call LCMPUT(kentry(1),'SPOT-CMP-RHO',1,4,rho_distance)
  write(6,'(A,1P,3E13.5)') 'SPOCOMP NORMALIZED-L1 PHI/ALG-SOURCE/RHO ', &
    phi_distance,src_distance,rho_distance

  deallocate(src_b,src_a,phi_b,phi_a,volume,keyflx,mat)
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
        'SPOCOMP: ',trim(owner),' RECORD ',trim(name), &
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
        'SPOCOMP: ',trim(owner),' ITEM ',index,' HAS LENGTH/TYPE ', &
        length_found,'/',type_found,'; EXPECTED ',expected_length,'/', &
        expected_type
      call XABORT(message)
    endif
  end subroutine require_list_item

end subroutine SPOCOMP
