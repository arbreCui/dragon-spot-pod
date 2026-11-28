program probe_real2
  ! Structure survey of the converged full-rank axial flux.
  use GANLIB
  implicit none
  integer, parameter :: nstate=40
  type(c_ptr) :: iptrk,ipflux,jpflux64,jpsour
  integer :: ipar(nstate)
  integer :: nreg,nun,nreg2d,nfloor,nsnap,ielem,ischm,ll4,ll5,nlf,iscat
  integer :: ngrp,ilong,itylcm,jg,jr,jz,ind
  integer, allocatable :: keyflx(:)
  double precision, allocatable :: flux64(:)
  real, allocatable :: sour32(:)
  integer, allocatable :: alive(:,:)       ! (ngrp,nreg2d) floors alive
  integer, allocatable :: fl_lo(:,:),fl_hi(:,:)
  integer :: nalive
  character(len=16) :: pat

  call LCMOP(iptrk,'./initial_axial_track.xsm',2,2,0)
  call LCMOP(ipflux,'./candidate_axial.xsm',2,2,0)
  call LCMGET(iptrk,'STATE-VECTOR',ipar)
  nreg=ipar(1); nun=ipar(2); nreg2d=ipar(6); nfloor=ipar(7)
  nsnap=ipar(8); ielem=ipar(9); ischm=ipar(10); ll4=ipar(11)
  ll5=ipar(12); nlf=ipar(15); iscat=ipar(16)
  allocate(keyflx(nreg),flux64(nun),sour32(nun))
  call LCMGET(iptrk,'KEYFLX',keyflx)
  call LCMLEN(ipflux,'FLUX64',ngrp,itylcm)
  jpflux64=LCMGID(ipflux,'FLUX64')
  jpsour=LCMGID(ipflux,'SOUR')

  allocate(alive(ngrp,nreg2d),fl_lo(ngrp,nreg2d),fl_hi(ngrp,nreg2d))
  alive=0; fl_lo=0; fl_hi=0
  do jg=1,ngrp
    call LCMGDL(jpflux64,jg,flux64)
    do jr=1,nreg2d
      do jz=1,nfloor
        ind=keyflx((jr-1)*nfloor+jz)
        if (flux64(ind) /= 0.0d0) then
          alive(jg,jr)=alive(jg,jr)+1
          if (fl_lo(jg,jr) == 0) fl_lo(jg,jr)=jz
          fl_hi(jg,jr)=jz
        endif
      enddo
    enddo
  enddo

  write(*,'(A)') 'per-group alive-region pattern (1=any nonzero floor), lo-hi floor range of nonzeros:'
  do jg=1,ngrp,37
    pat=''
    do jr=1,nreg2d
      if (alive(jg,jr) > 0) then
        pat(jr:jr)='X'
      else
        pat(jr:jr)='.'
      endif
    enddo
    write(*,'(A,I4,2A,8(2X,I2,A,I2))') 'g',jg,' regions:',pat(1:nreg2d), &
      (fl_lo(jg,jr),'-',fl_hi(jg,jr),jr=1,nreg2d)
  enddo

  ! aggregate: which regions are ever alive
  write(*,'(A,8I8)') 'total alive floors per region over all groups:', &
    (sum(alive(:,jr)),jr=1,nreg2d)
  nalive=count(alive > 0)
  write(*,'(A,I8,A,I8)') 'alive (group,region) pairs:',nalive,' of ',ngrp*nreg2d

  ! floor-range histogram over alive pairs
  write(*,'(A)') 'distinct (lo,hi) nonzero floor windows among alive pairs, with counts:'
  call window_hist()

  ! detailed profile: group with max total flux, all regions
  call detail_group(185)
  call detail_group(1)
  call detail_group(370)

contains

  subroutine window_hist()
    integer :: cl(61,61),i1,i2
    cl=0
    do jg=1,ngrp
      do jr=1,nreg2d
        if (alive(jg,jr) > 0) then
          cl(fl_lo(jg,jr),fl_hi(jg,jr))=cl(fl_lo(jg,jr),fl_hi(jg,jr))+1
        endif
      enddo
    enddo
    do i1=1,nfloor
      do i2=1,nfloor
        if (cl(i1,i2) > 0) write(*,'(A,I3,A,I3,A,I8)') '  window ',i1,' ..',i2,'  count',cl(i1,i2)
      enddo
    enddo
  end subroutine window_hist

  subroutine detail_group(g)
    integer, intent(in) :: g
    integer :: kz,kr
    call LCMGDL(jpflux64,g,flux64)
    call LCMGDL(jpsour,g,sour32)
    write(*,'(A,I4,A)') '--- group ',g,' converged flux (rows=floor, cols=region) ---'
    do kz=1,nfloor
      write(*,'(I3,1P,8E10.2)') kz,(flux64(keyflx((kr-1)*nfloor+kz)),kr=1,nreg2d)
    enddo
    write(*,'(A,I4,A)') '--- group ',g,' stored source (l=1 moment) ---'
    do kz=1,nfloor,6
      write(*,'(I3,1P,8E10.2)') kz,(sour32(keyflx((kr-1)*nfloor+kz)),kr=1,nreg2d)
    enddo
  end subroutine detail_group

end program probe_real2
