#!/usr/bin/env python3
"""Full-size manufactured state/source checks, with no transport solver linked.

The GANLIB fixture supplies deterministic sparse coefficients, and angular
states are assigned explicitly.  No linear system is solved.  A real compiler
is used to execute the exact diagnostic controller and kernel under the
original 300 s / 512 MiB serial-check budget.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest

HERE=Path(__file__).resolve().parent
START=time.monotonic()
COMMANDS=[]
CAP_SECONDS=300
CAP_BYTES=512*2**20

def peak():
    factor=1 if sys.platform=='darwin' else 1024
    return max(resource.getrusage(who).ru_maxrss for who in
        (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN))*factor

def budget():
    left=CAP_SECONDS-(time.monotonic()-START)
    if left<=0 or peak()>CAP_BYTES:
        raise RuntimeError('synthetic controller test resource cap exceeded')
    return left

def run(command,cwd,expected_success=True):
    env=dict(os.environ)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
        env[key]='1'
    start=time.monotonic()
    p=subprocess.run(command,cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        timeout=budget(),env=env)
    COMMANDS.append(dict(command=[str(x) for x in command],returncode=p.returncode,
        elapsed_seconds=time.monotonic()-start,stdout_bytes=len(p.stdout.encode()),
        stdout_sha256=hashlib.sha256(p.stdout.encode()).hexdigest(),stderr=p.stderr,peak_bytes=peak()))
    budget()
    if expected_success and p.returncode:
        raise AssertionError(p.stderr+'\n'+p.stdout[-4000:])
    return p

STUB=r'''module GANLIB
  use iso_c_binding
  implicit none
  integer :: fixture_group=1
  character(len=32) :: fixture_mode='normal'
  interface LCMGET
    module procedure get_int,get_real
  end interface
contains
  function LCMGID(p,name) result(q)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    type(c_ptr) :: q
    q=c_null_ptr
  end function
  function LCMGIL(p,g) result(q)
    type(c_ptr),intent(in) :: p
    integer,intent(in) :: g
    type(c_ptr) :: q
    fixture_group=g; q=c_null_ptr
  end function
  function donor_top() result(k)
    integer :: k
    k=fixture_group
    if(fixture_group>=279) k=min(370,fixture_group+1)
    if(fixture_mode=='loopback'.and.fixture_group==1) k=279
  end function
  subroutine LCMLEN(p,name,n,t)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    integer,intent(out) :: n,t
    n=24; t=1
    if(name(:4)=='SCAT') then
      n=24*min(100,donor_top()); t=2
    endif
  end subroutine
  subroutine get_int(p,name,x)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    integer,intent(out) :: x(*)
    integer :: m,k
    k=min(100,donor_top())
    do m=1,24
      if(name(:4)=='NJJS') x(m)=k
      if(name(:4)=='IJJS') x(m)=donor_top()
      if(name(:4)=='IPOS') x(m)=(m-1)*k+1
    enddo
  end subroutine
  subroutine get_real(p,name,x)
    type(c_ptr),intent(in) :: p
    character(len=*),intent(in) :: name
    real,intent(out) :: x(*)
    integer :: m,j,k,l
    k=min(100,donor_top()); read(name(5:6),*) l
    do m=1,24
      do j=1,k
        x((m-1)*k+j)=0.0
        if(j<=3) x((m-1)*k+j)=0.01*real(l+1)
      enddo
    enddo
  end subroutine
end module
subroutine XABORT(message)
  implicit none
  character(len=*),intent(in) :: message
  write(*,'(A)') trim(message)
  stop 91
end subroutine
'''

DRIVER=r'''program manufactured_equations_only
  use GANLIB
  use SPOT_EQUATION_DIAGNOSTIC_MOD
  use, intrinsic :: ieee_arithmetic
  implicit none
  integer,parameter :: ng=370,nr=384,nun=1800,nl=3,nz=48,ni=8,nq=32
  double precision,allocatable :: old(:,:),new(:,:),fixed(:,:)
  integer :: key(nr,1,nl),mat(nr),mat2(nz,ni),mat1d(nz),opposite(nq)
  real :: height(nz),basis(ni,1),du(nq),buckling
  double precision :: weight(ni),mass(1,1),total(1,1,nz),scat(1,1,nl,nz),radial(1,1,nz)
  double precision :: mn(nq,nl),dn(nl,nq),source(nl,nz,1),cell(nq,1,nz),face(nq,1,nz+1)
  double precision :: q(nl,nz),so(nl,nz),sn(nl,nz),ao(nl,nz),an(nl,nz),po(nl,nz),pn(nl,nz)
  double precision :: value,modal(nl),source_value,checksum
  integer :: g,l,z,i,r,n,jt,steps,first,ncptm,top,j,d
  character(len=32) :: mode
  call get_command_argument(1,mode); fixture_mode=mode
  allocate(old(nun,ng),new(nun,ng),fixed(nun,ng))
  old=0.0d0; new=0.0d0; fixed=0.0d0
  do i=1,ni
    basis(i,1)=1.0+0.01*real(i)
    if(mode=='signed_basis') basis(i,1)=real((-1)**i)
    do z=1,nz
      r=(i-1)*nz+z; mat(r)=i+8*((z-1)/16); mat2(z,i)=mat(r)
      do l=1,nl
        key(r,1,l)=l+nl*(z-1)+nl*nz*(i-1)
      enddo
      old(key(r,1,1),:)=1.0d0
      do g=1,ng
        fixed(key(r,1,1),g)=0.001d0*dble(g)
      enddo
    enddo
  enddo
  weight=0.125d0; height=2.0; mat1d=[(1+(z-1)/16,z=1,nz)]
  do n=1,nq
    du(n)=real(2*n-33)/32.0; opposite(n)=33-n
    mn(n,:)=[0.5d0,dble(du(n)),dble(du(n))**2-1.0d0/3.0d0]
    dn(:,n)=[1.0d0,dble(du(n)),dble(du(n))**2-1.0d0/3.0d0]/32.0d0
  enddo
  mass=1.0d0; total=2.0d0; scat=0.0d0; radial=0.0d0
  buckling=0.0; ncptm=3; steps=1
  if(mode=='normal'.or.mode=='frozen_change') steps=30
  if(mode=='bad_accel') ncptm=2
  if(mode=='bad_b2') buckling=1.0
  if(mode=='bad_cold') old(key(1,1,1),1)=0.0d0
  if(mode=='bad_key') key(2,1,1)=key(1,1,1)
  if(mode=='overflow') fixed=huge(1.0d0)
  do jt=1,steps
    first=1
    if(jt>1) first=279
    call equation_begin(c_null_ptr,1,jt,ng,nr,nun,24,1,nl,key,mat,first,1,.false.,3,1,3, &
      buckling,ncptm,3,.false.,old,fixed)
    if(mode=='nested') call equation_begin(c_null_ptr,1,jt,ng,nr,nun,24,1,nl,key,mat,first,1, &
      .false.,3,1,3,buckling,ncptm,3,.false.,old,fixed)
    new=old
    do g=first,ng
      if(mode=='missing'.and.g==370) cycle
      value=0.01d0*dble(g)+0.001d0*dble(jt)
      cell=value; face=value
      source=0.0d0
      do l=1,nl
        modal(l)=0.0d0
        do n=1,nq
          modal(l)=modal(l)+dn(l,n)*value
        enddo
      enddo
      do z=1,nz
        do i=1,ni
          r=(i-1)*nz+z
          do l=1,nl
            new(key(r,1,l),g)=dble(basis(i,1))*modal(l)
            source_value=fixed(key(r,1,l),g)
            top=g
            if(g>=279) top=min(370,g+1)
            do j=1,min(3,top)
              d=top-j+1
              if(d==g) cycle
              source_value=source_value+dble(0.01*real(l))*old(key(r,1,l),d)
            enddo
            source(l,z,1)=source(l,z,1)+weight(i)*dble(basis(i,1))*source_value
          enddo
        enddo
      enddo
      if(mode=='nan_source'.and.g==370) source(1,1,1)=ieee_value(1.0d0,ieee_quiet_nan)
      call equation_capture(g,ni,nz,1,24,3,1,1,nq,nl,.false.,.false.,mat1d,height,mat2,weight,basis, &
        du,opposite,0.0d0,0.0d0,mass,total,scat,radial,mn,dn,source,cell,face)
      if(mode=='duplicate'.and.g==1) call equation_capture(g,ni,nz,1,24,3,1,1,nq,nl, &
        .false.,.false.,mat1d,height,mat2,weight,basis,du,opposite,0.0d0,0.0d0, &
        mass,total,scat,radial,mn,dn,source,cell,face)
    enddo
    if(mode=='bad_reconstruction') new(key(1,1,1),370)=new(key(1,1,1),370)+1.0d-8
    if(mode=='frozen_change'.and.jt==2) new(key(1,1,1),1)=new(key(1,1,1),1)+1.0d-8
    call equation_end(nun,ng,new)
    old=new
  enddo
  if(mode=='normal'.or.mode=='early_outer') then
    checksum=sum(new)
    ! These deliberately unsupported parameters must never be inspected once
    ! the declared diagnostic window has ended. Arrays remain read-only.
    do jt=merge(1,2,mode=='normal'),2
      call equation_begin(c_null_ptr,jt,merge(31,1,jt==1),ng,nr,nun,24,1,nl,key,mat,1,1, &
        .false.,3,1,3,1.0,0,3,.false.,old,fixed)
      call equation_capture(1,ni,nz,1,24,3,1,1,nq,nl,.true.,.true.,mat1d,height,mat2,weight,basis, &
        du,opposite,0.0d0,0.0d0,mass,total,scat,radial,mn,dn,source,cell,face)
      call equation_end(nun,ng,new)
    enddo
    if(sum(new)/=checksum) stop 93
    write(*,'(A)') 'MANUFACTURED_AFTER_WINDOW_UNCHANGED=1'
  endif
  if(mode=='stale_end') call equation_end(nun,ng,new)
  call equation_project_sources(279,q,so,sn,ao,an,po,pn)
  write(*,'(A,7(1X,ES24.16E3))') 'MANUFACTURED_SOURCES',q(1,1),so(1,1),sn(1,1),ao(1,1),an(1,1),po(1,1),pn(1,1)
  checksum=sum(new)
  write(*,'(A,ES24.16E3)') 'MANUFACTURED_STATE_CHECKSUM=',checksum
end program
'''

def fields(line):
    if not line.startswith('SPOT_EQUATION_V1 '):
        raise AssertionError('unexpected diagnostic line')
    pieces=line.split()
    # Fortran ES emits blanks after '=': join adjacent numeric fragments.
    result={}
    i=1
    while i<len(pieces):
        key,value=pieces[i].split('=',1)
        if not value:
            i+=1; value=pieces[i]
        result[key]=value
        i+=1
    return result

def f32(v):
    return struct.unpack('f',struct.pack('f',v))[0]

class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='spot-equation-manufactured-')
        cls.directory=Path(cls.tmp.name)
        cls.addClassCleanup(cls.tmp.cleanup)
        (cls.directory/'ganlib_fixture.f90').write_text(STUB)
        (cls.directory/'driver.f90').write_text(DRIVER)
        fc=os.environ.get('FC') or shutil.which('gfortran')
        if not fc: raise RuntimeError('use sh script/spot-env.sh: Fortran compiler required')
        cls.exe=cls.directory/'manufactured_state_only'
        run([fc,'-O2','-ffp-contract=off','-fno-fast-math','-fcheck=all','-ffree-line-length-none',str(cls.directory/'ganlib_fixture.f90'),
            str(HERE/'equation_kernel.f90'),str(HERE/'equation_diagnostic.f90'),str(cls.directory/'driver.f90'),
            '-o',str(cls.exe)],cls.directory)
        cls.output=run([str(cls.exe),'normal'],cls.directory).stdout
        cls.records=[fields(line) for line in cls.output.splitlines() if line.startswith('SPOT_EQUATION_V1 ')]
        # Lower only the diagnostic event cap in a temporary copy, to force
        # the same production fallback branch without thousands of solves.
        original=(HERE/'equation_diagnostic.f90').read_text()
        assert original.count('MAX_EVENTS=4096')==1
        capped=original.replace('MAX_EVENTS=4096','MAX_EVENTS=20')
        cls.cap_source_sha256=hashlib.sha256(capped.encode()).hexdigest()
        (cls.directory/'cap_diagnostic.f90').write_text(capped)
        cls.cap_exe=cls.directory/'manufactured_forced_trace_cap'
        run([fc,'-O2','-ffp-contract=off','-fno-fast-math','-fcheck=all','-ffree-line-length-none',str(cls.directory/'ganlib_fixture.f90'),
            str(HERE/'equation_kernel.f90'),str(cls.directory/'cap_diagnostic.f90'),str(cls.directory/'driver.f90'),
            '-o',str(cls.cap_exe)],cls.directory)

    def test_complete_370_group_checkpoints_and_serial_lifecycle(self):
        self.assertEqual([int(r['seq']) for r in self.records],list(range(1,len(self.records)+1)))
        self.assertEqual(len([r for r in self.records if r['event']=='BEGIN']),30)
        self.assertEqual(len([r for r in self.records if r['event']=='END']),30)
        for jt in (1,10,20,30):
            groups=[r for r in self.records if r['event']=='GROUP' and int(r['jt'])==jt]
            self.assertEqual([int(r['group']) for r in groups],list(range(1,371)))
        self.assertEqual(len([r for r in self.records if r['event']=='GROUP']),1480)
        self.assertLess(len(self.records),4096)
        self.assertLess(len(self.output.encode()),4*2**20)

    def test_declared_window_closes_and_later_hooks_are_noops(self):
        self.assertEqual(self.records[-1]['event'],'WINDOW_END')
        self.assertEqual(self.records[-1]['scope'],'diagnostic_window')
        self.assertEqual(self.records[-1]['jt'],'30')
        self.assertEqual(self.records[-1]['checkpoints'],'4')
        self.assertIn('MANUFACTURED_AFTER_WINDOW_UNCHANGED=1',self.output)
        self.assertEqual(len(self.records),1643)

    def test_forced_trace_cap_stops_only_diagnostics_not_physical_state(self):
        p=run([str(self.cap_exe),'normal'],self.directory)
        records=[fields(line) for line in p.stdout.splitlines() if line.startswith('SPOT_EQUATION_V1 ')]
        self.assertEqual(len(records),20)
        self.assertEqual(records[-1]['event'],'TRACE_LIMIT')
        self.assertEqual(records[-1]['reason'],'output_limit')
        self.assertNotIn('event=ERROR',p.stdout)
        self.assertNotIn('event=WINDOW_END',p.stdout)
        checksum=lambda text: next(x for x in text.splitlines() if x.startswith('MANUFACTURED_STATE_CHECKSUM='))
        self.assertEqual(checksum(p.stdout),checksum(self.output))

    def test_new_outer_before_jt30_disables_hooks_without_false_window_completion(self):
        p=run([str(self.exe),'early_outer'],self.directory)
        records=[fields(line) for line in p.stdout.splitlines() if line.startswith('SPOT_EQUATION_V1 ')]
        self.assertEqual(records[-1]['event'],'END')
        self.assertEqual(records[-1]['jt'],'1')
        self.assertEqual(len(records),378)
        self.assertNotIn('event=WINDOW_END',p.stdout)
        self.assertNotIn('event=ERROR',p.stdout)
        self.assertIn('MANUFACTURED_AFTER_WINDOW_UNCHANGED=1',p.stdout)

    def test_frozen_group_is_not_zeroed_or_claimed_solved(self):
        r=next(r for r in self.records if r['event']=='GROUP' and r['jt']=='10' and r['group']=='1')
        self.assertEqual(r['solved_this_sweep'],'0'); self.assertEqual(r['capture_jt'],'1')
        self.assertGreater(float(r['residual_inf']),0)
        self.assertEqual(float(r['actual_solve_defect_inf']),-1)
        b=next(r for r in self.records if r['event']=='BLOCK' and r['jt']=='10' and r['last']=='278')
        self.assertEqual(b['solved'],'0'); self.assertEqual(b['frozen'],'278')
        self.assertEqual(float(b['actual_solve_defect_inf']),-1)

    def test_prefix_feed_is_distinct_from_loop_internal_change(self):
        b=next(r for r in self.records if r['event']=='BLOCK' and r['jt']=='10' and r['first']=='279')
        self.assertEqual(float(b['prefix_to_loop_change_inf']),0)
        self.assertGreater(float(b['source_change_inf']),0)
        b1=next(r for r in self.records if r['event']=='BLOCK' and r['jt']=='1' and r['first']=='279')
        self.assertGreater(float(b1['prefix_to_loop_change_inf']),0)

    def test_source_projection_matches_independent_physical_sum(self):
        line=next(x for x in self.output.splitlines() if x.startswith('MANUFACTURED_SOURCES '))
        actual=[float(v) for v in line.split()[1:]]
        basis=[f32(1.0+f32(f32(.01)*i)) for i in range(1,9)]
        c=f32(.01)
        q=sum(.125*b*.279 for b in basis)
        # The prefix has been frozen since JT1; group280 changes at JT30.
        old=[b*(2.8+.029) for b in basis]; new=[b*(2.8+.030) for b in basis]
        prefix=[b*(2.78+.001) for b in basis]
        po=sum(.125*b*c*p for b,p in zip(basis,prefix))
        so=sum(.125*b*c*(o+p) for b,o,p in zip(basis,old,prefix))
        sn=sum(.125*b*c*(n+p) for b,n,p in zip(basis,new,prefix))
        for a,e in zip(actual,(q,so,sn,so,sn,po,po)):
            self.assertAlmostEqual(a,e,delta=2e-14*max(1,abs(e)))

    def test_actual_rhs_identity_and_exact_physical_reconstruction(self):
        rows=[r for r in self.records if r['event']=='GROUP' and r['solved_this_sweep']=='1']
        self.assertTrue(all(float(r['identity_gap_inf'])<2e-14 for r in rows))
        self.assertTrue(all(float(r['rhs_assembly_gap_inf'])<2e-14 for r in rows))
        self.assertTrue(all(float(r['diamond_scaled'])==0 for r in rows))
        self.assertTrue(any(float(r['boundary_scaled'])>0 for r in rows))

    def test_fixed_scale_is_from_cold_source_and_never_rebased(self):
        for group in ('1','279','370'):
            rows=[r for r in self.records if r['event']=='GROUP' and r['group']==group]
            self.assertEqual(len({r['initial_cold_rhs_scale'] for r in rows}),1)

    def test_signed_basis_cancellation_preserves_true_cold_field_and_zero_scale(self):
        p=run([str(self.exe),'signed_basis'],self.directory)
        rows=[fields(line) for line in p.stdout.splitlines() if line.startswith('SPOT_EQUATION_V1 ')]
        g=next(r for r in rows if r['event']=='GROUP' and r['group']=='279')
        self.assertEqual(float(g['initial_cold_rhs_scale']),0)
        self.assertEqual(float(g['old_source_inf']),0)
        self.assertGreater(float(g['new_source_inf']),0)
        self.assertGreater(float(g['residual_inf']),0)
        self.assertEqual(float(g['initial_scaled_residual']),-1)
        self.assertGreater(float(g['expanded_scaled_residual']),0)

    def test_wrong_scope_bad_lifecycle_and_state_mismatch_are_rejected(self):
        for mode,reason in [('bad_accel','acceleration'),('bad_b2','leakage'),('bad_cold','cold physical'),
            ('bad_key','KEYFLX layout'),('nested','nested BEGIN'),('loopback','loop to prefix'),
            ('missing','missing active'),('duplicate','duplicate CAPTURE'),('nan_source','nonfinite source'),
            ('bad_reconstruction','reconstruction mismatch'),('stale_end','END without BEGIN'),
            ('frozen_change','reconstruction mismatch'),('overflow','nonfinite')]:
            with self.subTest(mode=mode):
                p=run([str(self.exe),mode],self.directory,False)
                self.assertNotEqual(p.returncode,0)
                self.assertIn('event=ERROR',p.stdout)
                self.assertIn(reason,p.stdout)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path)
    parser.add_argument('--fixture-output',type=Path)
    args=parser.parse_args()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(ControllerTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    report=dict(schema='SPOT_EQUATION_CONTROLLER_MANUFACTURED_TEST_V1',
        status='PASS_MANUFACTURED_NO_SOLVER' if result.wasSuccessful() else 'FAIL',
        tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
        transport_executed=False,linear_system_solved=False,existing_results_recomputed=False,
        scope='Manufactured state, sparse source projection, lifecycle and rejection checks only',
        resource=dict(elapsed_seconds=time.monotonic()-START,peak_bytes=peak(),wall_cap_seconds=CAP_SECONDS,
            rss_cap_bytes=CAP_BYTES,single_threaded=True),commands=COMMANDS,
        source_pins={p.name:dict(size_bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            for p in (Path(__file__),HERE/'equation_kernel.f90',HERE/'equation_diagnostic.f90')})
    if hasattr(ControllerTests,'cap_source_sha256'):
        report['forced_cap_mutation']=dict(change='temporary copy MAX_EVENTS=4096 -> MAX_EVENTS=20 only',
            source_sha256=ControllerTests.cap_source_sha256,repository_source_modified=False)
    if args.fixture_output and hasattr(ControllerTests,'output'):
        raw=ControllerTests.output.encode()
        with args.fixture_output.open('xb') as out:
            with gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0) as z:
                z.write(raw)
        report['manufactured_fixture']=dict(path=str(args.fixture_output.resolve()),raw_size_bytes=len(raw),
            raw_sha256=hashlib.sha256(raw).hexdigest(),gzip_size_bytes=args.fixture_output.stat().st_size,
            gzip_sha256=hashlib.sha256(args.fixture_output.read_bytes()).hexdigest(),
            transport_executed=False,artificial_state=True)
    if args.output:
        with args.output.open('x') as f: json.dump(report,f,sort_keys=True,indent=2)
    print(json.dumps({k:v for k,v in report.items() if k not in ('commands','source_pins')},sort_keys=True))
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':
    raise SystemExit(main())
