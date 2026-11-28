program probe
  use SPOT1P64_CACHE_MOD, only : SPOT1P64_CACHE_BEGIN,SPOT1P64_CACHE_CLEAR
  implicit none
  integer, parameter :: dp=kind(1.0d0)
  integer, parameter :: nreg2d=2,nfloor=12,npq=4,nsct=1,nmat=2,nsnap=1
  integer, parameter :: ielem=1,ischm=1,nmode=2
  integer :: mat1d(nfloor),mat(nfloor,nreg2d),ncode(2)
  real :: vol1d(nfloor),total(0:nmat),sgas(0:nmat,nsct)
  real :: basis(nreg2d,nmode),vol2d(nreg2d),zcode(2)
  double precision :: radial2d(nreg2d,nsnap)
  double precision :: qext(ielem,nsct,nfloor,nreg2d)
  real :: du(npq),w(npq),pl(nsct,npq)
  double precision :: flux(ielem,nsct,nfloor,nreg2d)
  double precision :: cour(nfloor+1,nreg2d),xnei(npq,nreg2d)
  double precision :: fref(nfloor,nreg2d)
  double precision :: fa(nfloor,nreg2d),fb(nfloor,nreg2d),fc(nfloor,nreg2d)
  integer :: i,iz,n,ibc

  mat1d=1
  do iz=1,nfloor
    do i=1,nreg2d
      if (iz <= 7) then
        mat(iz,i)=1
      else
        mat(iz,i)=2
      endif
    enddo
  enddo
  vol1d=1.0
  total=[0.0,1.0,1.2]
  sgas(0,1)=0.0; sgas(1,1)=0.5; sgas(2,1)=0.6
  basis=0.0
  basis(1,1)=1.0
  basis(2,2)=0.7
  vol2d=[1.0,1.5]
  radial2d(1,1)=0.05d0
  radial2d(2,1)=0.08d0
  qext=0.0d0
  do iz=8,nfloor
    do i=1,nreg2d
      qext(1,1,iz,i)=1.0d0
    enddo
  enddo
  du=[-0.8611363115940526,-0.3399810435848563, &
       0.3399810435848563, 0.8611363115940526]
  w =[ 0.3478548451374538, 0.6521451548625461, &
       0.6521451548625461, 0.3478548451374538]
  pl=1.0

  do ibc=1,2
    if (ibc == 1) then
      ncode=[1,1]; zcode=[0.0,0.0]
      write(*,'(A)') '=== VACUUM/VACUUM ==='
    else
      ncode=[2,1]; zcode=[1.0,0.0]
      write(*,'(A)') '=== REFL/VACUUM ==='
    endif

    call dense_reference(fref)

    call SPOT1P64_CACHE_BEGIN(1,.false.)
    call SPOT1P64(1,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct, &
      .false.,mat1d,vol1d,mat,total,sgas,basis,vol2d,radial2d,ncode,zcode, &
      qext,du,w,pl,flux,cour,xnei)
    fa=flux(1,1,:,:)

    call SPOT1P64_CACHE_BEGIN(1,.true.)
    call SPOT1P64(1,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct, &
      .false.,mat1d,vol1d,mat,total,sgas,basis,vol2d,radial2d,ncode,zcode, &
      qext,du,w,pl,flux,cour,xnei)
    fb=flux(1,1,:,:)
    call SPOT1P64(1,nreg2d,nfloor,ielem,nmat,nsnap,nmode,ischm,npq,nsct, &
      .false.,mat1d,vol1d,mat,total,sgas,basis,vol2d,radial2d,ncode,zcode, &
      qext,du,w,pl,flux,cour,xnei)
    fc=flux(1,1,:,:)
    call SPOT1P64_CACHE_CLEAR()

    write(*,'(A)') ' iz    reference        uncached        cache-build     cache-replay   (region 1)'
    do iz=1,nfloor
      write(*,'(I3,1P,4E17.8)') iz,fref(iz,1),fa(iz,1),fb(iz,1),fc(iz,1)
    enddo
    write(*,'(A,1P,E12.4)') ' max|uncached-ref|/max|ref| = ', &
      maxval(abs(fa-fref))/maxval(abs(fref))
    write(*,'(A,1P,E12.4)') ' max|build   -ref|/max|ref| = ', &
      maxval(abs(fb-fref))/maxval(abs(fref))
    write(*,'(A,1P,E12.4)') ' max|replay  -ref|/max|ref| = ', &
      maxval(abs(fc-fref))/maxval(abs(fref))
  enddo

contains

  subroutine dense_reference(fout)
    double precision, intent(out) :: fout(nfloor,nreg2d)
    integer, parameter :: ndim=(nfloor+1)*npq
    double precision :: amat(ndim,ndim+1)
    double precision :: weight(nreg2d),vtot
    double precision :: tot_m,sc_m,rad_m,src_m,mass_a,albL,albR
    double precision :: h,kv,sv,mn1(npq),dn1(npq)
    double precision :: face_r(npq,nfloor+1),cellv(npq,nfloor)
    double precision :: modal(nfloor,nmode)
    integer :: a,nn,jn,izz,r,c,info,opp(npq),m2

    vtot=sum(real(vol2d,dp))
    weight=real(vol2d,dp)/vtot
    do nn=1,npq
      mn1(nn)=0.5d0*real(pl(1,nn),dp)
      dn1(nn)=real(w(nn),dp)*real(pl(1,nn),dp)
      opp(nn)=0
      do jn=1,npq
        if (du(jn) == -du(nn)) opp(nn)=jn
      enddo
    enddo
    if (ncode(1) == 2) then
      albL=1.0d0
    else
      albL=real(zcode(1),dp)
    endif
    if (ncode(2) == 2) then
      albR=1.0d0
    else
      albR=real(zcode(2),dp)
    endif

    modal=0.0d0
    do a=1,nmode
      mass_a=weight(a)*real(basis(a,a),dp)**2
      amat=0.0d0
      ! BC rows
      do nn=1,npq
        if (du(nn) > 0.0) then
          r=nn                                  ! face 1 block
          amat(r,nn)=1.0d0
          amat(r,opp(nn))=amat(r,opp(nn))-albL
        else
          r=nfloor*npq+nn                       ! face nfloor+1 block
          amat(r,nfloor*npq+nn)=1.0d0
          amat(r,nfloor*npq+opp(nn))=amat(r,nfloor*npq+opp(nn))-albR
        endif
      enddo
      ! cell balance rows
      do izz=1,nfloor
        h=real(vol1d(izz),dp)
        m2=mat(izz,a)
        tot_m=weight(a)*real(basis(a,a),dp)**2*real(total(m2),dp)
        sc_m =weight(a)*real(basis(a,a),dp)**2*real(sgas(m2,1),dp)
        rad_m=weight(a)*real(basis(a,a),dp)**2*radial2d(a,mat1d(izz))
        src_m=weight(a)*real(basis(a,a),dp)*qext(1,1,izz,a)
        do nn=1,npq
          if (du(nn) > 0.0) then
            r=izz*npq+nn          ! block izz+1
          else
            r=(izz-1)*npq+nn      ! block izz
          endif
          sv=mn1(nn)*src_m
          amat(r,ndim+1)=h*sv
          do jn=1,npq
            kv=0.0d0
            if (nn == jn) kv=kv+tot_m
            kv=kv-mn1(nn)*sc_m*dn1(jn)
            kv=kv+mn1(nn)*rad_m*dn1(jn)
            c=(izz-1)*npq+jn
            amat(r,c)=amat(r,c)+0.5d0*h*kv
            c=izz*npq+jn
            amat(r,c)=amat(r,c)+0.5d0*h*kv
          enddo
          c=(izz-1)*npq+nn
          amat(r,c)=amat(r,c)-real(du(nn),dp)*mass_a
          c=izz*npq+nn
          amat(r,c)=amat(r,c)+real(du(nn),dp)*mass_a
        enddo
      enddo
      call ALSBD(ndim,1,amat,info,ndim)
      if (info /= 0) stop 'reference singular'
      do izz=1,nfloor+1
        do nn=1,npq
          face_r(nn,izz)=amat((izz-1)*npq+nn,ndim+1)
        enddo
      enddo
      do izz=1,nfloor
        cellv(:,izz)=0.5d0*(face_r(:,izz)+face_r(:,izz+1))
        do nn=1,npq
          modal(izz,a)=modal(izz,a)+dn1(nn)*cellv(nn,izz)
        enddo
      enddo
    enddo
    fout=0.0d0
    do izz=1,nfloor
      do a=1,nmode
        fout(izz,1)=fout(izz,1)+real(basis(1,a),dp)*modal(izz,a)
        fout(izz,2)=fout(izz,2)+real(basis(2,a),dp)*modal(izz,a)
      enddo
    enddo
  end subroutine dense_reference

end program probe
