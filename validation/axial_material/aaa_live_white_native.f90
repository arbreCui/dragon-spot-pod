! Single-group response for the qualified 150 cm, 48-layer rank-one AAA grid.
! The original SPOT1P64 owns the projected coefficients and reconstructs its
! usual flux and current outputs. This branch owns no inter-group state.
module aaa_live_white
  use iso_c_binding, only: c_int, c_float, c_double
  use ieee_arithmetic, only: ieee_is_finite
  implicit none
  private
  public :: bind_white, set_mode, solve_measured, save_face
  integer, parameter :: na=32, nz=48, nr=8, nf=6, nl=3, nface=na*(nz+1), nsys=nface+nf*nz
  integer, protected, public, save :: measured_group=0
  integer, save :: bound_group=0
  real(c_double), save :: ports(na,nf,nz,nr+nf), measure(na,nf,nz)
  real(c_float), save :: bound_sigma(nr), bound_basis(nr), bound_mu(na), bound_w(na), bound_area(nr), bound_pl(nl,na)
  real(c_double), save :: captured_face(na,nz+1), amplitude(nf,nz)
  logical, save :: capture_face=.false.
contains
  subroutine bind_white(group,kernel,inmeasure,sigma,basis,mu,w,area,pl) bind(c,name='aaa_bind_response')
    integer(c_int), value :: group
    real(c_double), intent(in) :: kernel(na,nf,nz,nr+nf), inmeasure(na,nf,nz)
    real(c_float), intent(in) :: sigma(nr),basis(nr),mu(na),w(na),area(nr),pl(nl,na)
    if (group<1 .or. group>370) error stop 'Invalid AAA response group'
    if (.not.all(ieee_is_finite(kernel)) .or. any(kernel<0) .or. &
        .not.all(ieee_is_finite(inmeasure)) .or. any(inmeasure<=0)) error stop 'Invalid AAA wall ports'
    measured_group=0
    bound_group=group
    ports=kernel
    measure=inmeasure
    bound_sigma=sigma
    bound_basis=basis
    bound_mu=mu
    bound_w=w
    bound_area=area
    bound_pl=pl
  end subroutine

  subroutine set_mode(group) bind(c,name='aaa_set_wall_mode')
    integer(c_int),value :: group
    if (group/=0 .and. (group/=bound_group .or. bound_group==0)) error stop 'AAA wall/group did not match'
    measured_group=group
  end subroutine

  subroutine capture(enabled) bind(c,name='aaa_capture')
    integer(c_int),value :: enabled
    capture_face=(enabled/=0)
  end subroutine

  subroutine save_face(face)
    real(c_double),intent(in) :: face(:,:,:)
    if (.not.capture_face) return
    if (any(shape(face)/=[na,1,nz+1])) error stop 'Unexpected AAA capture shape'
    captured_face=face(:,1,:)
  end subroutine

  subroutine get_state(face,amp) bind(c,name='aaa_read_wall_state')
    real(c_double),intent(out) :: face(na,nz+1),amp(nf,nz)
    face=captured_face
    amp=0
    if (measured_group/=0) amp=amplitude
  end subroutine

  subroutine solve_measured(group,white_on,white_row,mat1d,h,mat,total,sgas,basis,areas,radial,ncode,zcode,qext, &
                            mu,w,pl,mass,total_m,radial_m,scat_m,source_m,mn,dn,opposite,face,cell)
    integer,intent(in) :: group,white_row,mat1d(:),mat(:,:),ncode(:),opposite(:)
    logical,intent(in) :: white_on
    real(c_float),intent(in) :: h(:),total(0:),sgas(0:,:),basis(:,:),areas(:),zcode(:),mu(:),w(:),pl(:,:)
    real(c_double),intent(in) :: radial(:,:),qext(:,:,:,:),mass(:,:),total_m(:,:,:),radial_m(:,:,:)
    real(c_double),intent(in) :: scat_m(:,:,:,:),source_m(:,:,:),mn(:,:),dn(:,:)
    real(c_double),intent(out) :: face(:,:,:),cell(:,:,:)
    real(c_double),allocatable :: matrix(:,:),rhs(:)
    real(c_double) :: external(nr),feedback(nr,na),direct(nf),driven(nf,na),bulk(na),gain
    integer :: emission,received,s,t,r,f,angle,lag,last_lag,row,wall_row,left,right,wall_col,vac,info,pivot(nsys)
    if (group/=bound_group .or. group/=measured_group .or. .not.white_on .or. white_row/=1) &
      error stop 'AAA geometric response bound to a different input'
    if (any(shape(face)/=[na,1,nz+1]) .or. any(shape(qext)/=[1,nl,nz,nr])) error stop 'Unexpected AAA grid'
    if (any(h/=3.125) .or. any(ncode/=1) .or. any(zcode/=0.) .or. any(mu/=bound_mu) .or. &
        any(w/=bound_w) .or. any(pl/=bound_pl) .or. any(areas/=bound_area) .or. any(basis(:,1)/=bound_basis)) &
      error stop 'AAA white response incompatible with current geometry'
    do r=1,nr
      if (any(total(mat(:,r))/=bound_sigma(r))) error stop 'AAA white attenuation mismatch'
    enddo
    allocate(matrix(nsys,nsys),rhs(nsys))
    matrix=0
    rhs=0
    last_lag=0
    do lag=1,nz-1
      if (any(ports(:,:,lag+1,:)/=0)) last_lag=lag
    enddo
    do emission=1,nz
      left=na*(emission-1)
      right=left+na
      wall_col=nface+nf*(emission-1)
      do f=1,nf
        matrix(wall_col+f,wall_col+f)=matrix(wall_col+f,wall_col+f)+sum(measure(:,f,emission))
      enddo
      do s=1,na
        row=left+s
        ! Native DD streaming, collision, radial leakage and P0-P2 self-scatter.
        bulk=mn(s,1)*radial_m(1,1,emission)*dn(1,:) &
             -matmul(mn(s,:)*scat_m(1,1,:,emission),dn)
        bulk(s)=bulk(s)+total_m(1,1,emission)
        matrix(row,left+1:right)=matrix(row,left+1:right)+0.5d0*h(emission)*bulk
        matrix(row,right+1:right+na)=matrix(row,right+1:right+na)+0.5d0*h(emission)*bulk
        matrix(row,left+s)=matrix(row,left+s)-mu(s)*mass(1,1)
        matrix(row,right+s)=matrix(row,right+s)+mu(s)*mass(1,1)
        rhs(row)=rhs(row)+h(emission)*dot_product(mn(s,:),source_m(:,emission,1))
        gain=basis(white_row,1)/(0.5d0*w(s)*sum(real(areas,c_double)))
        matrix(row,wall_col+1:wall_col+nf)=matrix(row,wall_col+1:wall_col+nf)-gain*measure(s,:,emission)
        do r=1,nr
          external(r)=dot_product(mn(s,:),qext(1,:,emission,r))
          feedback(r,:)=real(basis(r,1),c_double)*(matmul(mn(s,:)*sgas(mat(emission,r),:),dn) &
                        -mn(s,1)*radial(r,mat1d(emission))*dn(1,:))
        enddo
        ! Shift the measured open-flight port columns from emission to reception.
        ! A downward shift uses the opposite seed ordinate and the actual driving ordinate.
        do received=max(1,emission-last_lag),min(nz,emission+last_lag)
          lag=abs(received-emission)+1
          angle=merge(s,opposite(s),received>=emission)
          row=na*(received-1)+s
          wall_row=nface+nf*(received-1)
          direct=matmul(ports(angle,:,lag,:nr),external)
          driven=matmul(ports(angle,:,lag,:nr),feedback)
          ! Couple the regional drive and all six incident amplitudes to h*W.
          rhs(row)=rhs(row)-gain*sum(direct)
          bulk=0.5d0*gain*sum(driven,dim=1)
          matrix(row,left+1:right)=matrix(row,left+1:right)+bulk
          matrix(row,right+1:right+na)=matrix(row,right+1:right+na)+bulk
          matrix(row,wall_col+1:wall_col+nf)=matrix(row,wall_col+1:wall_col+nf)+gain*sum(ports(angle,:,lag,nr+1:),dim=1)
          ! White return on each receiving face: sum_s(in_s - out_s) = 0.
          rhs(wall_row+1:wall_row+nf)=rhs(wall_row+1:wall_row+nf)+direct
          do t=1,na
            matrix(wall_row+1:wall_row+nf,left+t)=matrix(wall_row+1:wall_row+nf,left+t)-0.5d0*driven(:,t)
            matrix(wall_row+1:wall_row+nf,right+t)=matrix(wall_row+1:wall_row+nf,right+t)-0.5d0*driven(:,t)
          enddo
          matrix(wall_row+1:wall_row+nf,wall_col+1:wall_col+nf)= &
            matrix(wall_row+1:wall_row+nf,wall_col+1:wall_col+nf)-ports(angle,:,lag,nr+1:)
        enddo
      enddo
    enddo
    do s=1,na
      vac=merge(s,na*nz+s,mu(s)>0)
      matrix(:,vac)=0
      matrix(na*nz+s,vac)=1
    enddo
    call dgesv(nsys,1,matrix,nsys,pivot,rhs,nsys,info)
    if (info/=0 .or. .not.all(ieee_is_finite(rhs))) error stop 'AAA white group system failed'
    face(:,1,:)=reshape(rhs(:nface),[na,nz+1])
    cell(:,1,:)=0.5d0*(face(:,1,1:nz)+face(:,1,2:nz+1))
    amplitude=reshape(rhs(nface+1:),[nf,nz])
  end subroutine
end module
