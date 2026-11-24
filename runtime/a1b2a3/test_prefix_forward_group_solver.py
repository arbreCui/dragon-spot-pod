"""Tiny paired tests of the actual SPOT group kernel, never a project run.

Four invented groups, two radial cells/two slabs, rank one, P0/P1/P2 and
SN4 exercise reconstruction and boundaries.  They are not the 370-group
FLUSP dispatch integration or evidence of physical convergence/speed.
"""
import os
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN_COMMAND = None
REGISTER_SOURCE = None
NATIVE_INPUTS = (HERE/'overlay/SPOT1P64.f90', ROOT/'Utilib/src/ALSBD.f')


def observed_source():
    raw = NATIVE_INPUTS[0].read_text()
    anchor = '  flux=0.0\n'
    if raw.count(anchor) != 1:
        raise RuntimeError('exact untouched reconstruction anchor required')
    hook = '  call PF_FIXTURE_CAPTURE(igroup,npq,nmode,nfloor,nsct,source_m,cell,face)\n'
    observed = raw.replace(anchor, hook+anchor)
    if observed.replace(hook, '') != raw:
        raise RuntimeError('observation must reverse byte-for-byte')
    return observed


DRIVER = r'''module pf_observation
  implicit none
  real(8) :: source(3,2,1,4),cells(4,1,2,4),faces(4,1,3,4)
end module
subroutine PF_FIXTURE_CAPTURE(g,nq,nm,nz,nl,s,c,f)
  use pf_observation
  implicit none
  integer :: g,nq,nm,nz,nl
  real(8) :: s(nl,nz,nm),c(nq,nm,nz),f(nq,nm,nz+1)
  if(nq/=4.or.nm/=1.or.nz/=2.or.nl/=3.or.g<1.or.g>4) stop 91
  source(:,:,:,g)=s;cells(:,:,:,g)=c;faces(:,:,:,g)=f
end subroutine
subroutine XABORT(message)
  implicit none
  character(*) :: message
  print *,message
  stop 99
end subroutine
program paired_group_kernel
  use iso_fortran_env, only:int64
  use pf_observation
  use SPOT1P64_CACHE_MOD, only:SPOT1P64_CACHE_CLEAR
  use SPOT1P64_R1_GENERIC_CACHE_MOD, only:SPOT1P64_R1_CACHE_BEGIN,SPOT1P64_R1_CACHE_CLEAR
  implicit none
  integer,parameter :: ng=4,nr=2,nz=2,nl=3,nq=4
  integer :: g,j,l,i,z,boundary,cache,ncode(2),mat(nz,nr),mat1d(nz)
  real :: h(nz),total(0:2),self(0:2,nl),basis(nr,1),vol(nr),mu(nq),w(nq),pl(nl,nq),zcode(2)
  real(8) :: radial(nr,1),q(1,nl,nz,nr,ng),old(1,nl,nz,nr,ng),new(1,nl,nz,nr,ng)
  real(8) :: rhs(1,nl,nz,nr,ng),kept(1,nl,nz,nr,ng),cc(nl,ng,ng),ref(1,nl,nz,nr,ng)
  real(8) :: cour(nz+1,nr),xnei(nq,nr),refcour(nz+1,nr,ng),refxnei(nq,nr,ng)
  real(8) :: refs(nl,nz,1,ng),refc(nq,1,nz,ng),reff(nq,1,nz+1,ng),synch(1,nl,nz,nr,ng)
  character(10) :: arg
  call get_command_argument(1,arg);read(arg,*) boundary
  call get_command_argument(2,arg);read(arg,*) cache
  if(.not.any(boundary==[1,2,4]).or..not.any(cache==[0,1])) stop 92
  ncode=boundary;zcode=0.0;mat1d=1;mat(:,1)=1;mat(:,2)=2
  h=[1.2,0.8];total=[0.0,1.10,0.82];self=0.0
  self(1,:)=[0.23,0.03,0.01];self(2,:)=[0.11,0.02,0.005]
  vol=[1.0,3.0];radial(:,1)=[0.08d0,-0.03d0]
  mu=[0.86113631,0.33998104,-0.33998104,-0.86113631]
  w=[0.34785485,0.65214515,0.65214515,0.34785485]
  pl(1,:)=1.;pl(2,:)=mu;pl(3,:)=(3.*mu*mu-1.)/2.
  cc=0.0d0
  cc(:,2,1)=[.17d0,-.04d0,.02d0]
  cc(:,3,1)=[.10d0,-.02d0,.01d0];cc(:,3,2)=[.13d0,.03d0,-.01d0]
  cc(:,4,2)=[.12d0,-.03d0,.01d0]
  cc(:,3,4)=[.04d0,.01d0,-.005d0];cc(:,4,3)=[.06d0,-.01d0,.005d0]
  old=0.0d0;old(:,1,:,:,:)=1.0d0
  do g=1,ng
    do i=1,nr
      do z=1,nz
        q(1,1,z,i,g)=.2d0+.03d0*g+.02d0*z+.01d0*i
        q(1,2,z,i,g)=.001d0*(g+z-i)
        q(1,3,z,i,g)=.002d0*(g-z+i)
      enddo
    enddo
  enddo
  call assemble(old,rhs);kept=rhs
  call SPOT1P64_CACHE_CLEAR();call SPOT1P64_R1_CACHE_CLEAR()
  do g=1,ng
    call solve(g,rhs(:,:,:,:,g),ref(:,:,:,:,g))
    refcour(:,:,g)=cour;refxnei(:,:,g)=xnei
  enddo
  refs=source;refc=cells;reff=faces
  call SPOT1P64_CACHE_CLEAR();call SPOT1P64_R1_CACHE_CLEAR()
  if(cache==1) call SPOT1P64_R1_CACHE_BEGIN(ng,1048576_int64)
  new=old
  do g=1,2
    rhs(:,:,:,:,g)=q(:,:,:,:,g)
    do j=1,g-1
      do l=1,nl
        rhs(1,l,:,:,g)=rhs(1,l,:,:,g)+cc(l,g,j)*new(1,l,:,:,j)
      enddo
    enddo
    call solve(g,rhs(:,:,:,:,g),new(:,:,:,:,g))
  enddo
  if(maxval(abs(new(:,:,:,:,2)-ref(:,:,:,:,2)))<1.d-8) stop 93
  do g=3,ng
    if(any(transfer(rhs(:,:,:,:,g),[0_int64],12)/=transfer(kept(:,:,:,:,g),[0_int64],12))) stop 94
    call solve(g,rhs(:,:,:,:,g),new(:,:,:,:,g))
    if(any(transfer(source(:,:,:,g),[0_int64],6)/=transfer(refs(:,:,:,g),[0_int64],6))) stop 95
    if(any(transfer(cells(:,:,:,g),[0_int64],8)/=transfer(refc(:,:,:,g),[0_int64],8))) stop 96
    if(any(transfer(faces(:,:,:,g),[0_int64],12)/=transfer(reff(:,:,:,g),[0_int64],12))) stop 97
    if(any(transfer(new(:,:,:,:,g),[0_int64],12)/=transfer(ref(:,:,:,:,g),[0_int64],12))) stop 98
    if(any(transfer(cour,[0_int64],6)/=transfer(refcour(:,:,g),[0_int64],6))) stop 89
    if(any(transfer(xnei,[0_int64],8)/=transfer(refxnei(:,:,g),[0_int64],8))) stop 88
  enddo
  call assemble(new,synch)
  if(maxval(abs(synch(:,:,:,:,3)-kept(:,:,:,:,3)))<1.d-8) stop 87
  print '(A)', 'PF_GROUP_KERNEL_V1 PASS old_rhs modal_rhs cells faces flux current boundary paired_bitwise'
  print '(A)', 'scope=manufactured_four_groups actual_370_dispatch=not_tested physical_convergence=not_tested'
contains
  subroutine assemble(field,out)
    real(8),intent(in) :: field(1,nl,nz,nr,ng)
    real(8),intent(out) :: out(1,nl,nz,nr,ng)
    integer :: a,b,m
    out=q
    do a=1,ng
      do b=1,ng
        do m=1,nl
          out(1,m,:,:,a)=out(1,m,:,:,a)+cc(m,a,b)*field(1,m,:,:,b)
        enddo
      enddo
    enddo
  end subroutine
  subroutine solve(group,input,output)
    integer,intent(in) :: group
    real(8),intent(in) :: input(1,nl,nz,nr)
    real(8),intent(out) :: output(1,nl,nz,nr)
    basis(:,1)=[0.8+0.03*group,1.1-0.02*group]
    call SPOT1P64(group,nr,nz,1,2,1,1,1,nq,nl,.false.,mat1d,h,mat,total,self,basis,vol, &
      radial,ncode,zcode,input,mu,w,pl,output,cour,xnei)
  end subroutine
end program
'''


class GroupKernelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not callable(RUN_COMMAND) or not callable(REGISTER_SOURCE):
            raise RuntimeError('bounded compiler/registration callbacks are mandatory')
        cls.tmp = tempfile.TemporaryDirectory(prefix='prefix-forward-group-kernel-')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        files = {'observed_group.f90': observed_source(), 'ALSBD.f': NATIVE_INPUTS[1].read_text(),
                 'paired.f90': DRIVER}
        for name, text in files.items():
            path = cls.directory/name
            path.write_text(text)
            REGISTER_SOURCE(path, role='manufactured-group-kernel')
        cls.exe = cls.directory/'paired_group_kernel'
        RUN_COMMAND([os.environ['FC'], '-O2', '-g0', '-ffp-contract=off', '-fno-fast-math',
            '-fcheck=all', '-ffree-line-length-none', str(cls.directory/'observed_group.f90'),
            str(cls.directory/'ALSBD.f'), str(cls.directory/'paired.f90'), '-o', str(cls.exe)], cls.directory)

    def paired(self, boundary, cache):
        result = RUN_COMMAND([str(self.exe), str(boundary), str(cache)], self.directory)
        self.assertIn('PF_GROUP_KERNEL_V1 PASS', result.stdout)
        self.assertIn('actual_370_dispatch=not_tested', result.stdout)

    def test_vacuum_uncached(self): self.paired(1, 0)
    def test_reflecting_uncached(self): self.paired(2, 0)
    def test_translation_uncached(self): self.paired(4, 0)
    def test_vacuum_cached(self): self.paired(1, 1)
    def test_reflecting_cached(self): self.paired(2, 1)
    def test_translation_cached(self): self.paired(4, 1)
