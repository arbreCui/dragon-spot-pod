"""Manufactured native dispatch tests of the exact prefix-forward helper.

GANLIB supplies invented sparse rows.  FLUSP64 records source ownership and
assigns prescribed physical fields; it does not solve transport or any linear
system.  These tests establish scheduling/RHS ownership, not convergence,
physical accuracy, runtime equivalence, or actual group-solver performance.
Compilation/execution are possible only through the owner's bounded callback.
"""
import os
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
RUN_COMMAND = None
REGISTER_SOURCE = None
NATIVE_INPUTS = (HERE/'prefix_forward_step.f90',)


STUB = r'''module GANLIB
  use iso_c_binding
  use iso_fortran_env, only: int64
  use, intrinsic :: ieee_arithmetic
  implicit none
  integer,parameter :: ng=370,nr=384,nu=1800,nm=24,nl=3
  integer(c_int),target :: token=1
  integer :: fixture_group=1,calls=0,solved(ng)=0
  character(len=32) :: fixture_mode='normal'
  logical :: snapshots_ready=.false.
  real(8),allocatable :: saved_old(:,:),saved_fixed(:,:),saved_external(:,:),saved_rhs(:,:)
  interface LCMGET
    module procedure get_int,get_real
  end interface
contains
  function LCMGID(p,name) result(q)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    type(c_ptr) :: q
    q=c_loc(token)
  end function
  function LCMGIL(p,g) result(q)
    type(c_ptr),intent(in) :: p
    integer,intent(in) :: g
    type(c_ptr) :: q
    fixture_group=g; q=c_loc(token)
  end function
  function top() result(k)
    integer :: k
    k=fixture_group
    if(fixture_mode=='backward-prefix'.and.k==120) k=121
    if(fixture_mode=='loop-to-prefix'.and.k==278) k=279
    if(fixture_mode=='zero-backward'.and.k==120) k=121
  end function
  function row_size() result(k)
    integer :: k
    k=min(3,top())
    if(fixture_mode=='zero-backward'.and.fixture_group==120) k=4
  end function
  real function coefficient(g,d,m,l) result(x)
    integer,intent(in) :: g,d,m,l
    x=0.0
    if(d==g) x=0.5*real(l+1)
    if(d==g-1) x=real(1+mod(m,2))*2.0**(-3-l)
    if(d==g-2) x=-2.0**(-5-l)
  end function
  real(8) function assigned(g,k) result(x)
    integer,intent(in) :: g,k
    ! An explicitly prescribed physical field, independent of the input RHS.
    ! This is a dispatch witness, never a surrogate for the SPOT inverse.
    x=64.0d0*g+0.25d0*k
  end function
  logical function same_bits(a,b) result(ok)
    real(8),intent(in) :: a(:,:),b(:,:)
    integer :: i,j
    ok=.false.
    if(any(shape(a)/=shape(b))) return
    do j=1,size(a,2)
      do i=1,size(a,1)
        if(transfer(a(i,j),0_int64)/=transfer(b(i,j),0_int64)) return
      enddo
    enddo
    ok=.true.
  end function
  subroutine LCMLEN(p,name,n,t)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    integer,intent(out) :: n,t
    n=nm; t=1
    if(name(:4)=='SCAT') then
      n=nm*row_size(); t=2
    endif
    if(fixture_mode=='bad-type'.and.fixture_group==278.and.name=='NJJS02') t=2
  end subroutine
  subroutine get_int(p,name,x)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    integer,intent(out) :: x(*)
    integer :: m
    do m=1,nm
      if(name(:4)=='NJJS') x(m)=row_size()
      if(name(:4)=='IJJS') x(m)=top()
      if(name(:4)=='IPOS') x(m)=(m-1)*row_size()+1
    enddo
    if(fixture_group/=278) return
    if(fixture_mode=='bad-offset'.and.name(:4)=='IPOS') x(1)=nm*row_size()+1
    if(fixture_mode=='bad-donor'.and.name(:4)=='IJJS') x(1)=371
    if(fixture_mode=='bad-row-count'.and.name(:4)=='NJJS') x(1)=371
  end subroutine
  subroutine get_real(p,name,x)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    real,intent(out) :: x(*)
    integer :: m,j,l,d
    read(name(5:6),*) l
    do m=1,nm
      do j=1,row_size()
        d=top()-j+1
        x((m-1)*row_size()+j)=coefficient(fixture_group,d,m,l)
        if(d>fixture_group.and.fixture_mode/='zero-backward') x((m-1)*row_size()+j)=0.125
      enddo
    enddo
    if(fixture_mode=='nan-xs'.and.fixture_group==278) x(1)=ieee_value(0.0,ieee_quiet_nan)
  end subroutine
end module

subroutine XABORT(message)
  use GANLIB, only: calls
  implicit none
  character(len=*),intent(in) :: message
  write(*,'(A,I0,2A)') 'PREFIX_STEP_ABORT calls=',calls,' reason=',trim(message)
  flush(6)
  stop 73
end subroutine

subroutine FLUSP64(jpsys,npsys,iptrk,iprt,ngrp,nmat,nreg,nun,mat,vol,key,title, &
    ileak,b2,nmerg,imerg,difhet,external,rhs,work)
  use GANLIB
  implicit none
  type(c_ptr) :: jpsys,iptrk
  integer :: iprt,ngrp,nmat,nreg,nun,ileak,nmerg,npsys(ngrp),mat(nreg),key(nreg)
  integer :: imerg(nmat)
  real :: vol(nreg),b2(4),difhet(nmerg,ngrp)
  character(len=72) :: title
  real(8) :: external(nun,ngrp),rhs(nun,ngrp),work(nun,ngrp),wanted
  integer :: g,r,l,ind,m,k,nselected
  if(.not.snapshots_ready) stop 81
  nselected=count(npsys/=0)
  if(nselected/=1.and.nselected/=92) stop 82
  do g=1,ngrp
    if(npsys(g)==0) cycle
    if(npsys(g)/=g.or.solved(g)/=0) stop 83
    if(g<=278) then
      if(nselected/=1.or.g/=calls+1) stop 84
      do l=1,nl
        do r=1,nr
          ind=3*(r-1)+l; m=mat(r)
          wanted=saved_fixed(ind,g)
          if(g>1) wanted=wanted+coefficient(g,g-1,m,l-1)*assigned(g-1,ind)
          if(g>2) wanted=wanted+coefficient(g,g-2,m,l-1)*assigned(g-2,ind)
          if(transfer(rhs(ind,g),0_int64)/=transfer(wanted,0_int64)) then
            write(*,*) 'BAD FRESH RHS',g,r,l,rhs(ind,g),wanted
            stop 85
          endif
        enddo
      enddo
      if(any(rhs(1153:nu,g)/=saved_fixed(1153:nu,g))) stop 86
    else
      if(nselected/=92.or.any(solved(:278)/=1)) stop 87
      if(.not.same_bits(rhs(:,279:370),saved_rhs(:,279:370))) stop 88
    endif
    if(.not.same_bits(external,saved_external)) stop 89
    do k=1,nun
      work(k,g)=assigned(g,k)
    enddo
    solved(g)=solved(g)+1; calls=calls+1
  enddo
end subroutine
'''


DRIVER = r'''program manufactured_prefix_dispatch
  use GANLIB
  implicit none
  real(8),allocatable :: external(:,:),fixed(:,:),old(:,:),rhs(:,:),work(:,:)
  integer :: mat(nr),key(nr,1,nl),imerg(nm),npsys(ng),g,r,l,k,m,ind
  integer :: it,jt,igdeb,insb,itypec,itpij,ileak,ncptm,nctot,ndim,nanis,nlf
  logical :: lscal,lrebal
  real :: b2(4),vol(nr),difhet(1,ng)
  type(c_ptr) :: object
  character(len=12) :: cxdoor
  character(len=72) :: title
  call get_command_argument(1,fixture_mode)
  allocate(external(nu,ng),fixed(nu,ng),old(nu,ng),rhs(nu,ng),work(nu,ng))
  allocate(saved_external(nu,ng),saved_fixed(nu,ng),saved_old(nu,ng),saved_rhs(nu,ng))
  it=1; jt=1; igdeb=1; insb=1; itypec=3; itpij=1; ileak=3
  ncptm=3; nctot=3; ndim=1; nanis=2; nlf=32
  lscal=.false.; lrebal=.false.; cxdoor='SPOT'; title='manufactured prefix dispatch only'
  object=c_loc(token); b2=0.0; vol=1.0; difhet=0.0; imerg=1
  external=0.0d0; fixed=0.0d0; old=0.0d0
  do r=1,nr
    mat(r)=1+mod(r-1,nm)
    do l=1,nl
      key(r,1,l)=3*(r-1)+l
    enddo
  enddo
  do g=1,ng
    do r=1,nr
      do l=1,nl
        ind=key(r,1,l)
        old(ind,g)=merge(1.0d0,0.0d0,l==1)
        fixed(ind,g)=0.25d0+g*2.0d0**(-10)+l*2.0d0**(-12)
      enddo
    enddo
  enddo
  external=old; work=old
  ! The full original old-field RHS is formed before calling the helper.
  rhs=fixed
  do g=1,ng
    do l=1,nl
      do r=1,nr
        m=mat(r); ind=key(r,1,l)
        if(g>1) rhs(ind,g)=rhs(ind,g)+coefficient(g,g-1,m,l-1)*old(ind,g-1)
        if(g>2) rhs(ind,g)=rhs(ind,g)+coefficient(g,g-2,m,l-1)*old(ind,g-2)
      enddo
    enddo
  enddo
  saved_old=old; saved_fixed=fixed; saved_external=external; saved_rhs=rhs
  snapshots_ready=.true.
  select case(trim(fixture_mode))
  case('wrong-it'); it=2
  case('wrong-jt'); jt=2
  case('wrong-igdeb'); igdeb=2
  case('wrong-door'); cxdoor='SN'
  case('wrong-insb'); insb=0
  case('lscal'); lscal=.true.
  case('wrong-type'); itypec=2
  case('wrong-itpij'); itpij=2
  case('wrong-ileak'); ileak=0
  case('buckling'); b2(4)=0.125
  case('acceleration'); ncptm=2
  case('rebalancing'); lrebal=.true.
  case('wrong-dimension'); ndim=2
  case('wrong-moments'); nanis=1
  case('missing-object'); object=c_null_ptr
  case('bad-material'); mat(nr)=25
  case('bad-key'); key(nr,1,3)=1801
  case('nan-old'); old(1,1)=ieee_value(0.0d0,ieee_quiet_nan)
  case('nan-fixed'); fixed(1,1)=ieee_value(0.0d0,ieee_quiet_nan)
  case('nan-rhs'); rhs(1,1)=ieee_value(0.0d0,ieee_quiet_nan)
  case('changed-work'); work(1,1)=2.0d0
  end select
  call forward()
  if(trim(fixture_mode)=='duplicate') call forward()
  if(calls/=278.or.any(solved(:278)/=1).or.any(solved(279:)/=0)) stop 91
  if(any(npsys(:278)/=0).or.any(npsys(279:)/=[(g,g=279,ng)])) stop 92
  if(.not.same_bits(old,saved_old).or..not.same_bits(fixed,saved_fixed)) stop 93
  if(.not.same_bits(external,saved_external)) stop 94
  if(.not.same_bits(rhs(:,279:),saved_rhs(:,279:))) stop 95
  if(.not.same_bits(work(:,279:),saved_old(:,279:))) stop 96
  call FLUSP64(object,npsys,object,-10,ng,nm,nr,nu,mat,vol,key,title, &
    ileak,b2,1,imerg,difhet,external,rhs,work)
  if(calls/=370.or.any(solved/=1)) stop 97
  write(*,'(A)') 'PREFIX_STEP_V1 PASS prefix_solves=278 loop_solves=92 duplicate_solves=0'
  write(*,'(A)') 'fixed_old_external_loop_rhs_bits=preserved solver=prescribed_field_callback'
  write(*,'(A)') 'transport_executed=false physical_response_verified=false'
contains
  subroutine forward()
    call SPOT_PF_FORWARD(object,object,object,it,jt,cxdoor,insb,lscal,itypec,itpij,ileak,b2, &
      ncptm,nctot,lrebal,igdeb,ndim,nanis,nlf,ng,nm,nr,nu,1,nl,-10,1,mat,vol,key,title, &
      imerg,difhet,external,fixed,old,rhs,work,npsys)
  end subroutine
end program
'''


class PrefixForwardStepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not callable(RUN_COMMAND) or not callable(REGISTER_SOURCE):
            raise RuntimeError('bounded compiler/registration callbacks are mandatory')
        cls.tmp = tempfile.TemporaryDirectory(prefix='prefix-forward-step-')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        files = {'ganlib_fixture.f90': STUB, 'dispatch_fixture.f90': DRIVER,
                 'prefix_forward_step.f90': NATIVE_INPUTS[0].read_text()}
        for name, text in files.items():
            path = cls.directory/name
            path.write_text(text)
            REGISTER_SOURCE(path, role='manufactured-step')
        cls.exe = cls.directory/'prefix_dispatch_fixture'
        RUN_COMMAND([os.environ['FC'], '-O2', '-g0', '-ffp-contract=off', '-fno-fast-math',
            '-fcheck=all', '-ffree-line-length-none', str(cls.directory/'ganlib_fixture.f90'),
            str(cls.directory/'prefix_forward_step.f90'), str(cls.directory/'dispatch_fixture.f90'),
            '-o', str(cls.exe)], cls.directory)

    def accepted(self, mode):
        result = RUN_COMMAND([str(self.exe), mode], self.directory)
        self.assertIn('PREFIX_STEP_V1 PASS prefix_solves=278 loop_solves=92 duplicate_solves=0', result.stdout)
        self.assertIn('fixed_old_external_loop_rhs_bits=preserved', result.stdout)
        self.assertIn('physical_response_verified=false', result.stdout)

    def refused(self, mode, calls=0):
        result = RUN_COMMAND([str(self.exe), mode], self.directory, expected_success=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'PREFIX_STEP_ABORT calls={calls} reason=SPOT PREFIX FORWARD:', result.stdout)
        self.assertNotIn('PREFIX_STEP_V1 PASS', result.stdout)

    def test_original_loop_rhs_and_fresh_prefix_physical_donors(self): self.accepted('normal')
    def test_zero_compressed_backward_slot_is_permitted(self): self.accepted('zero-backward')
    def test_reverse_prefix_edge_rejected_before_any_solve(self): self.refused('backward-prefix')
    def test_last_group_loop_feed_rejected_before_any_solve(self): self.refused('loop-to-prefix')
    def test_duplicate_call_rejected(self): self.refused('duplicate', calls=278)

    def test_bad_scattering_metadata_is_fail_closed(self):
        for mode in ('bad-type', 'bad-offset', 'bad-donor', 'bad-row-count', 'nan-xs'):
            with self.subTest(mode=mode): self.refused(mode)

    def test_wrong_timing_or_solver_branch_is_fail_closed(self):
        for mode in ('wrong-it', 'wrong-jt', 'wrong-igdeb', 'wrong-door', 'wrong-insb', 'lscal',
                     'wrong-type', 'wrong-itpij', 'wrong-ileak', 'buckling', 'acceleration', 'rebalancing'):
            with self.subTest(mode=mode): self.refused(mode)

    def test_wrong_shape_mapping_or_input_state_is_fail_closed(self):
        for mode in ('wrong-dimension', 'wrong-moments', 'missing-object', 'bad-material', 'bad-key',
                     'nan-old', 'nan-fixed', 'nan-rhs', 'changed-work'):
            with self.subTest(mode=mode): self.refused(mode)


if __name__ == '__main__':
    unittest.main()
