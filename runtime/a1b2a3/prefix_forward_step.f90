! Candidate-only source layer.  The disabled source plan does not link or call
! this routine.  No original solver source, fixed q or outer state is changed.
subroutine SPOT_PF_FORWARD(ipmacr,jpsys,iptrk,it,jt,cxdoor,insb,lscal,itypec,itpij,ileak,b2, &
    ncptm,nctot,lrebal,igdeb,ndim,nanis,nlf,ngrp,nmat,nreg,nun,nlin,nfunl,iprt,nmerg, &
    mat,vol,key,title,imerg,difhet,external,fixed,old,rhs,work,npsys)
  use GANLIB
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  type(c_ptr),intent(in) :: ipmacr,jpsys,iptrk
  integer,intent(in) :: it,jt,insb,itypec,itpij,ileak,ncptm,nctot,igdeb,ndim,nanis,nlf
  integer,intent(in) :: ngrp,nmat,nreg,nun,nlin,nfunl,iprt,nmerg,mat(nreg)
  integer,intent(in) :: key(nreg,nlin,nfunl),imerg(nmat)
  logical,intent(in) :: lscal,lrebal
  character(len=12),intent(in) :: cxdoor
  character(len=72),intent(in) :: title
  real,intent(in) :: b2(4),vol(nreg),difhet(nmerg,ngrp)
  double precision,intent(in) :: external(nun,ngrp),fixed(nun,ngrp),old(nun,ngrp)
  double precision,intent(inout) :: rhs(nun,ngrp),work(nun,ngrp)
  integer,intent(out) :: npsys(ngrp)
  logical,save :: used=.false.
  type(c_ptr) :: groups,group
  integer :: g,l,r,m,j,d,ind,n,t,pass
  integer :: nj(nmat),ij(nmat),ipos(nmat)
  real,allocatable :: xs(:)
  character(len=2) :: suffix

  call require(.not.used,'duplicate forward sweep')
  call require(it==1.and.jt==1.and.igdeb==1,'only cold IT1 JT1 full active range')
  call require(cxdoor=='SPOT'.and.insb==1.and..not.lscal,'SPOT vector branch required')
  call require(itypec==3.and.itpij==1.and.ileak==3.and.b2(4)==0.0,'unsupported physical branch')
  call require(.not.lrebal.and.nctot>0.and.ncptm>=nctot,'acceleration or rebalancing forbidden')
  call require(ngrp==370.and.nmat==24.and.nreg==384.and.nun==1800,'candidate dimensions')
  call require(ndim==1.and.nlin==1.and.nfunl==3.and.min(nlf-1,nanis)==2,'physical moment layout')
  call require(c_associated(ipmacr).and.c_associated(jpsys).and.c_associated(iptrk),'missing LCM object')
  call require(all(mat>=1).and.all(mat<=nmat),'material mapping')
  call require(all(key>=1).and.all(key<=nun),'physical key bounds')
  call require(all(ieee_is_finite(old)).and.all(ieee_is_finite(fixed)),'nonfinite input')
  call require(all(ieee_is_finite(rhs)).and.all(work==old),'old RHS or working state invalid')
  groups=LCMGID(ipmacr,'GROUP')

  ! Pass 1 proves the entire raw prefix topology before any solve or write.
  ! Pass 2 repeats the checked reads without retaining a second XS library.
  ! Only prefix RHS columns are reset or written; loop RHS stays fully old.
  do pass=1,2
    do g=1,278
      group=LCMGIL(groups,g)
      if(pass==2) rhs(:,g)=fixed(:,g)
      do l=1,3
        write(suffix,'(I2.2)') l-1
        call LCMLEN(group,'NJJS'//suffix,n,t)
        call require(n==nmat.and.t==1,'NJJS type or extent')
        call LCMGET(group,'NJJS'//suffix,nj)
        call LCMLEN(group,'IJJS'//suffix,n,t)
        call require(n==nmat.and.t==1,'IJJS type or extent')
        call LCMGET(group,'IJJS'//suffix,ij)
        call LCMLEN(group,'IPOS'//suffix,n,t)
        call require(n==nmat.and.t==1,'IPOS type or extent')
        call LCMGET(group,'IPOS'//suffix,ipos)
        call LCMLEN(group,'SCAT'//suffix,n,t)
        call require(n>=0.and.n<=nmat*ngrp.and.t==2,'SCAT type or extent')
        allocate(xs(n))
        if(n>0) call LCMGET(group,'SCAT'//suffix,xs)
        call require(all(ieee_is_finite(xs)),'nonfinite scattering')
        do m=1,nmat
          call require(nj(m)>=0.and.nj(m)<=ngrp,'SCAT row length')
          do j=1,nj(m)
            d=ij(m)-j+1
            call require(d>=1.and.d<=ngrp,'SCAT donor bounds')
            call require(ipos(m)+j-1>=1.and.ipos(m)+j-1<=n,'SCAT offset bounds')
            if(d>g) call require(xs(ipos(m)+j-1)==0.0,'nontriangular prefix donor')
          enddo
        enddo
        if(pass==2) then
          ! This is the original NDIM=1 source loop in the same l/r/d order.
          ! Work contains reconstructed physical moments, never modal donors.
          do r=1,nreg
            m=mat(r); ind=key(r,1,l)
            do j=1,nj(m)
              d=ij(m)-j+1
              if(d/=g) rhs(ind,g)=rhs(ind,g)+xs(ipos(m)+j-1)*work(ind,d)
            enddo
          enddo
        endif
        deallocate(xs)
      enddo
      if(pass==2) then
        call require(all(ieee_is_finite(rhs(:,g))),'nonfinite prefix RHS')
        npsys=0; npsys(g)=g
        call FLUSP64(jpsys,npsys,iptrk,iprt,ngrp,nmat,nreg,nun,mat,vol,key,title, &
          ileak,b2,nmerg,imerg,difhet,external,rhs,work)
      endif
    enddo
  enddo
  ! The original batch must not solve any prefix group for a second time.
  npsys=0
  do g=279,ngrp
    npsys(g)=g
  enddo
  used=.true.
contains
  subroutine require(ok,message)
    logical,intent(in) :: ok
    character(len=*),intent(in) :: message
    if(ok) return
    call XABORT('SPOT PREFIX FORWARD: '//message)
    error stop 'SPOT PREFIX FORWARD FAILED'
  end subroutine
end subroutine SPOT_PF_FORWARD
