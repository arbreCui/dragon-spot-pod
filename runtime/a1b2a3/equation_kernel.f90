! Read-only algebra for the constant-diamond SPOT1P64 equations.
! No factorization, transport sweep, state fitting, or source construction.
module SPOT_EQUATION_KERNEL_MOD
  use, intrinsic :: ieee_arithmetic, only : ieee_is_finite
  implicit none
  private
  public :: SPOT_EQ_APPLY
contains
  pure subroutine SPOT_EQ_APPLY(h,du,opposite,translation,albedo, &
      mass,total,scat,radial,mn,dn,cell,face,dx,absdx,diamond, &
      diamond_scale,boundary,boundary_scale,info)
    double precision, intent(in) :: h(:),du(:),albedo(2)
    integer, intent(in) :: opposite(:)
    logical, intent(in) :: translation
    double precision, intent(in) :: mass(:,:),total(:,:,:)
    double precision, intent(in) :: scat(:,:,:,:),radial(:,:,:)
    double precision, intent(in) :: mn(:,:),dn(:,:)
    double precision, intent(in) :: cell(:,:,:),face(:,:,:)
    double precision, intent(out) :: dx(:,:,:),absdx(:,:,:)
    double precision, intent(out) :: diamond(:,:,:),diamond_scale(:,:,:)
    double precision, intent(out) :: boundary(:,:,:),boundary_scale(:,:,:)
    integer, intent(out) :: info
    integer :: nq,nm,nz,nl,n,j,a,b,z,l,other,side
    double precision :: kval,left,right,term_left,term_right,stream

    ! Status: 1 shape, 2 nonfinite input, 3 invalid geometry/direction,
    ! 4 invalid opposite map, 5 nonfinite arithmetic. No partial result is
    ! valid unless INFO=0. In particular, zeroed outputs are not a pass.
    info=1
    dx=0.0d0; absdx=0.0d0; diamond=0.0d0; diamond_scale=0.0d0
    boundary=0.0d0; boundary_scale=0.0d0
    nq=size(du); nz=size(h); nm=size(mass,1); nl=size(mn,2)
    if (min(nq,nz,nm,nl) <= 0) return
    if (any(shape(mass) /= [nm,nm])) return
    if (any(shape(total) /= [nm,nm,nz])) return
    if (any(shape(radial) /= [nm,nm,nz])) return
    if (any(shape(scat) /= [nm,nm,nl,nz])) return
    if (any(shape(mn) /= [nq,nl])) return
    if (any(shape(dn) /= [nl,nq])) return
    if (any(shape(cell) /= [nq,nm,nz])) return
    if (any(shape(face) /= [nq,nm,nz+1])) return
    if (any(shape(dx) /= [nq,nm,nz])) return
    if (any(shape(absdx) /= [nq,nm,nz])) return
    if (any(shape(diamond) /= [nq,nm,nz])) return
    if (any(shape(diamond_scale) /= [nq,nm,nz])) return
    if (any(shape(boundary) /= [nq,nm,2])) return
    if (any(shape(boundary_scale) /= [nq,nm,2])) return
    if (size(opposite) /= nq) return
    info=2
    if (any(.not.ieee_is_finite(h)).or.any(.not.ieee_is_finite(du))) return
    if (any(.not.ieee_is_finite(albedo)).or.any(.not.ieee_is_finite(mass))) return
    if (any(.not.ieee_is_finite(total)).or.any(.not.ieee_is_finite(scat))) return
    if (any(.not.ieee_is_finite(radial)).or.any(.not.ieee_is_finite(mn))) return
    if (any(.not.ieee_is_finite(dn)).or.any(.not.ieee_is_finite(cell))) return
    if (any(.not.ieee_is_finite(face))) return
    info=3
    if (any(h <= 0.0d0).or.any(du == 0.0d0).or.mod(nq,2) /= 0) return
    if (count(du > 0.0d0) /= nq/2.or.count(du < 0.0d0) /= nq/2) return
    info=4
    if (any(opposite < 1).or.any(opposite > nq)) return
    do n=1,nq
      if (opposite(opposite(n)) /= n) return
      if (du(opposite(n)) /= -du(n)) return
      if (count(opposite == n) /= 1) return
    enddo

    ! This is the actual face-eliminated boundary_solve matrix, in its
    ! original units (source is multiplied by h). K is combined before
    ! constructing the two final column coefficients. ABS(D)*ABS(x) is
    ! therefore NOT the absolute value of a reduced balance, nor a sum of
    ! separately absolute collision/scattering/radial mechanism terms.
    do z=1,nz
      do a=1,nm
        do n=1,nq
          do b=1,nm
            do j=1,nq
              kval=0.0d0
              if (n == j) kval=kval+total(a,b,z)
              do l=1,nl
                kval=kval-mn(n,l)*scat(a,b,l,z)*dn(l,j)
              enddo
              kval=kval+mn(n,1)*radial(a,b,z)*dn(1,j)
              left=0.5d0*h(z)*kval
              right=0.5d0*h(z)*kval
              if (n == j) then
                stream=du(n)*mass(a,b)
                left=left-stream
                right=right+stream
              endif
              term_left=left*face(j,b,z)
              term_right=right*face(j,b,z+1)
              dx(n,a,z)=dx(n,a,z)+term_left+term_right
              absdx(n,a,z)=absdx(n,a,z)+abs(term_left)+abs(term_right)
            enddo
          enddo
          diamond(n,a,z)=cell(n,a,z)-0.5d0*(face(n,a,z)+face(n,a,z+1))
          diamond_scale(n,a,z)=abs(cell(n,a,z))+ &
            0.5d0*abs(face(n,a,z))+0.5d0*abs(face(n,a,z+1))
        enddo
      enddo
    enddo

    ! Exactly one incoming boundary row exists per (angle,mode). Other
    ! entries are structural zero, not additional measured boundary rows.
    do a=1,nm
      do n=1,nq
        if (du(n) > 0.0d0) then
          side=1
          if (translation) then
            term_left=face(n,a,1)
            term_right=-albedo(1)*face(n,a,nz+1)
          else
            other=opposite(n)
            term_left=face(n,a,1)
            term_right=-albedo(1)*face(other,a,1)
          endif
        else
          side=2
          if (translation) then
            term_left=face(n,a,nz+1)
            term_right=-albedo(2)*face(n,a,1)
          else
            other=opposite(n)
            term_left=face(n,a,nz+1)
            term_right=-albedo(2)*face(other,a,nz+1)
          endif
        endif
        boundary(n,a,side)=term_left+term_right
        boundary_scale(n,a,side)=abs(term_left)+abs(term_right)
      enddo
    enddo
    info=5
    if (any(.not.ieee_is_finite(dx)).or.any(.not.ieee_is_finite(absdx))) return
    if (any(.not.ieee_is_finite(diamond)).or.any(.not.ieee_is_finite(diamond_scale))) return
    if (any(.not.ieee_is_finite(boundary)).or.any(.not.ieee_is_finite(boundary_scale))) return
    info=0
  end subroutine SPOT_EQ_APPLY
end module SPOT_EQUATION_KERNEL_MOD
