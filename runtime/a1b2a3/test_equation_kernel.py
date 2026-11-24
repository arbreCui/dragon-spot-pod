#!/usr/bin/env python3
"""Compile/run only synthetic operator multiplication; never link a solver.

The independent reference assembles the final face-column matrix with Decimal,
then multiplies it. Production code contracts rows directly. Compilation and
all children share a 300 s / 512 MiB recorded budget; no production executable,
cross section, saved flux, or transport subroutine is loaded.
"""
from __future__ import annotations

import argparse
import copy
from decimal import Decimal, localcontext
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'equation_kernel.f90'
START = time.monotonic()
COMMANDS: list[dict] = []
CAP_SECONDS = 300
CAP_BYTES = 512 * 2**20


def peak_bytes():
    factor = 1 if sys.platform == 'darwin' else 1024
    # Peak process RSS, not a sum of historical maxima. Children are serial.
    return max(resource.getrusage(x).ru_maxrss for x in
               (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) * factor


def budget():
    left = CAP_SECONDS - (time.monotonic() - START)
    if left <= 0 or peak_bytes() > CAP_BYTES:
        raise RuntimeError('synthetic kernel test resource cap exceeded')
    return left


def run(command, *, cwd, input_text=None):
    env = dict(os.environ)
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        env[name] = '1'
    started = time.monotonic()
    result = subprocess.run(command, cwd=cwd, input=input_text, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=budget(), env=env)
    COMMANDS.append(dict(command=[str(x) for x in command], returncode=result.returncode,
                         elapsed_seconds=time.monotonic()-started,
                         stdout_bytes=len(result.stdout.encode()),
                         stdout_sha256=hashlib.sha256(result.stdout.encode()).hexdigest(),
                         stderr=result.stderr, peak_bytes=peak_bytes()))
    budget()
    if result.returncode:
        raise AssertionError(result.stderr + result.stdout)
    return result.stdout


DRIVER = '''program synthetic_operator_only
  use SPOT_EQUATION_KERNEL_MOD
  implicit none
  integer :: nq,nm,nz,nl,tr,badshape,info
  integer,allocatable :: opposite(:)
  double precision :: albedo(2)
  double precision,allocatable :: h(:),du(:),mass(:,:),total(:,:,:),scat(:,:,:,:)
  double precision,allocatable :: radial(:,:,:),mn(:,:),dn(:,:),cell(:,:,:),face(:,:,:)
  double precision,allocatable :: dx(:,:,:),ax(:,:,:),diamond(:,:,:),ds(:,:,:),bc(:,:,:),bs(:,:,:)
  read(*,*) nq,nm,nz,nl,tr,badshape
  allocate(h(nz),du(nq),opposite(nq),mass(nm,nm),total(nm,nm,nz))
  allocate(scat(nm,nm,nl,nz),radial(nm,nm,nz),mn(nq,nl),dn(nl,nq))
  allocate(cell(nq,nm,nz),face(nq,nm,nz+1),dx(nq+badshape,nm,nz),ax(nq,nm,nz))
  allocate(diamond(nq,nm,nz),ds(nq,nm,nz),bc(nq,nm,2),bs(nq,nm,2))
  read(*,*) h
  read(*,*) du
  read(*,*) opposite
  read(*,*) albedo
  read(*,*) mass
  read(*,*) total
  read(*,*) scat
  read(*,*) radial
  read(*,*) mn
  read(*,*) dn
  read(*,*) cell
  read(*,*) face
  call SPOT_EQ_APPLY(h,du,opposite,tr/=0,albedo,mass,total,scat,radial,mn,dn, &
    cell,face,dx,ax,diamond,ds,bc,bs,info)
  write(*,'(i0)') info
  if (info==0) then
    write(*,'(*(es25.17e3,1x))') dx
    write(*,'(*(es25.17e3,1x))') ax
    write(*,'(*(es25.17e3,1x))') diamond
    write(*,'(*(es25.17e3,1x))') ds
    write(*,'(*(es25.17e3,1x))') bc
    write(*,'(*(es25.17e3,1x))') bs
  endif
end program
'''


def index(shape, *indices):
    result, stride = 0, 1
    for width, i in zip(shape, indices):
        result += stride * i
        stride *= width
    return result


def fixture(nq=4, nm=2, nz=3, nl=3):
    shape = (nq, nm, nz)
    du = ([-1., 1.] if nq == 2 else [(2*n+1-nq)/nq for n in range(nq)])
    data = dict(nq=nq, nm=nm, nz=nz, nl=nl, tr=0, badshape=0,
                h=[(z+1)/2 for z in range(nz)], du=du,
                opposite=list(range(nq, 0, -1)), albedo=[.5, .25],
                mass=[(1.+a/2 if a == b else .125) for b in range(nm) for a in range(nm)],
                total=[(2.+z/4+a/8 if a == b else .25) for z in range(nz)
                       for b in range(nm) for a in range(nm)],
                radial=[(-.125 if a == b else .0625) for z in range(nz)
                        for b in range(nm) for a in range(nm)],
                scat=[(.5/(l+1) if a == b else -.125/(l+1)) for z in range(nz)
                      for l in range(nl) for b in range(nm) for a in range(nm)])
    pl = [[1., u, (3*u*u-1)/2][:nl] for u in du]
    data['mn'] = [.5*(2*l+1)*pl[n][l] for l in range(nl) for n in range(nq)]
    data['dn'] = [(2/nq)*pl[n][l] for n in range(nq) for l in range(nl)]
    data['face'] = [((n+3*a+5*z) % 11-4)/8 for z in range(nz+1)
                    for a in range(nm) for n in range(nq)]
    data['cell'] = [(.5*(data['face'][index((nq,nm,nz+1),n,a,z)] +
                            data['face'][index((nq,nm,nz+1),n,a,z+1)]))
                    for z in range(nz) for a in range(nm) for n in range(nq)]
    return data


def reference(data):
    """80-digit final-column matrix assembly, not the Fortran row algorithm."""
    nq,nm,nz,nl = (data[x] for x in ('nq','nm','nz','nl'))
    def get(name, shape, *where):
        return Decimal.from_float(float(data[name][index(shape, *where)]))
    def d(name, i):
        return Decimal.from_float(float(data[name][i]))
    half = Decimal('.5')
    with localcontext() as ctx:
        ctx.prec=80
        width=nq*nm*(nz+1)
        matrix=[[Decimal(0)]*width for _ in range(nq*nm*nz)]
        for z in range(nz):
            for a in range(nm):
                for n in range(nq):
                    row=index((nq,nm,nz),n,a,z)
                    for b in range(nm):
                        for j in range(nq):
                            # Source/angular matrices are contracted independently.
                            angular = sum((get('mn',(nq,nl),n,l)*get('scat',(nm,nm,nl,nz),a,b,l,z)*
                                           get('dn',(nl,nq),l,j) for l in range(nl)), Decimal(0))
                            k = (get('total',(nm,nm,nz),a,b,z) if n==j else Decimal(0))-angular
                            k += get('mn',(nq,nl),n,0)*get('radial',(nm,nm,nz),a,b,z)*get('dn',(nl,nq),0,j)
                            stream=d('du',n)*get('mass',(nm,nm),a,b) if n==j else Decimal(0)
                            matrix[row][index((nq,nm,nz+1),j,b,z)] = half*d('h',z)*k-stream
                            matrix[row][index((nq,nm,nz+1),j,b,z+1)] = half*d('h',z)*k+stream
        vector=[Decimal.from_float(x) for x in data['face']]
        dx=[sum((a*x for a,x in zip(row,vector)),Decimal(0)) for row in matrix]
        ax=[sum((abs(a*x) for a,x in zip(row,vector)),Decimal(0)) for row in matrix]
        return [float(x) for x in dx], [float(x) for x in ax]


class EquationKernelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source_hash=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        cls.temp=tempfile.TemporaryDirectory(prefix='spot-equation-math-')
        cls.directory=Path(cls.temp.name)
        cls.addClassCleanup(cls.temp.cleanup)
        driver=cls.directory/'synthetic_operator_only.f90'
        driver.write_text(DRIVER)
        cls.executable=cls.directory/'synthetic_operator_only'
        fc=os.environ.get('FC') or shutil.which('gfortran')
        if not fc:
            raise RuntimeError('use sh script/spot-env.sh: Fortran compiler required')
        run([fc,'-std=f2008','-O2','-fcheck=all','-ffp-contract=off','-fno-fast-math',
             '-J',str(cls.directory),str(SOURCE),str(driver),'-o',str(cls.executable)],cwd=cls.directory)

    @classmethod
    def tearDownClass(cls):
        if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=cls.source_hash:
            raise AssertionError('kernel source changed during synthetic tests')

    def evaluate(self,data):
        fields=['h','du','opposite','albedo','mass','total','scat','radial','mn','dn','cell','face']
        header=' '.join(str(data[x]) for x in ('nq','nm','nz','nl','tr','badshape'))
        text=header+'\n'+'\n'.join(' '.join(str(x) for x in data[field]) for field in fields)+'\n'
        output=run([str(self.executable)],cwd=self.directory,input_text=text).splitlines()
        info=int(output[0])
        arrays=[[float(x) for x in line.split()] for line in output[1:]]
        return info,arrays

    def assert_reference(self,data):
        info,arrays=self.evaluate(data)
        self.assertEqual(info,0)
        expected,scale=reference(data)
        for actual,ref,s in zip(arrays[0],expected,scale):
            self.assertLessEqual(abs(actual-ref),64*sys.float_info.epsilon*max(s,abs(ref),1e-300))
        for actual,ref in zip(arrays[1],scale):
            self.assertLessEqual(abs(actual-ref),64*sys.float_info.epsilon*max(ref,1e-300))
        return arrays

    def test_dense_multimode_all_moments_matches_decimal_matrix(self):
        data=fixture()
        arrays=self.assert_reference(data)
        self.assertEqual(arrays[2],[0.]*24)

    def test_actual_angular_and_floor_shape_uses_one_group_at_a_time(self):
        # Real angular/floor/moment shape; production-sized matrix is never formed.
        data=fixture(nq=32,nm=1,nz=48,nl=3)
        arrays=self.assert_reference(data)
        self.assertEqual(len(arrays[0]),1536)

    def test_final_column_cancellation_is_not_mechanism_abs_sum(self):
        data=fixture(2,1,1,1)
        data.update(h=[1.],mass=[1.],total=[2.],scat=[0.],radial=[0.],
                    face=[0.,99.,0.,0.],cell=[0.,49.5])
        arrays=self.assert_reference(data)
        self.assertEqual(arrays[0],[0.,0.])
        self.assertEqual(arrays[1],[0.,0.])

    def test_manufactured_reflective_exact_state_and_source(self):
        data=fixture(2,1,2,1)
        data.update(h=[1.,2.],mass=[1.],total=[2.,2.],scat=[.5,.5],radial=[.25,.25],
                    face=[2.]*6,cell=[2.]*4,albedo=[1.,1.])
        arrays=self.assert_reference(data)
        self.assertEqual(arrays[0],[3.5,3.5,7.,7.])
        self.assertEqual(arrays[2],[0.]*4)
        self.assertEqual(arrays[4],[0.]*4)

    def test_cell_perturbation_is_seen_by_diamond_not_hidden(self):
        data=fixture()
        original=self.evaluate(data)[1]
        data['cell'][7]+=.125
        changed=self.evaluate(data)[1]
        self.assertEqual(changed[0],original[0])
        self.assertEqual(changed[2][7],.125)

    def test_vacuum_incoming_rows_and_outgoing_structural_zeros(self):
        data=fixture(2,1,1,1)
        data.update(face=[3.,4.,5.,6.],cell=[4.,5.],albedo=[0.,0.])
        info,arrays=self.evaluate(data)
        self.assertEqual(info,0)
        self.assertEqual(arrays[4],[0.,4.,5.,0.])
        self.assertEqual(arrays[5],[0.,4.,5.,0.])

    def test_reflection_and_translation_use_different_columns(self):
        data=fixture(2,1,1,1)
        data.update(face=[3.,4.,5.,6.],cell=[4.,5.],albedo=[.5,.25])
        ref=self.evaluate(data)[1]
        self.assertEqual(ref[4],[0.,2.5,3.5,0.])
        data['tr']=1
        trans=self.evaluate(data)[1]
        self.assertEqual(trans[4],[0.,1.,4.25,0.])
        self.assertEqual(trans[5],[0.,7.,5.75,0.])

    def test_nonfinite_inputs_refused(self):
        for field in ('h','du','albedo','mass','total','scat','radial','mn','dn','cell','face'):
            with self.subTest(field=field):
                data=fixture()
                data[field][0]=float('nan')
                self.assertEqual(self.evaluate(data)[0],2)

    def test_invalid_opposite_and_width_refused(self):
        data=fixture(); data['opposite']=[1,2,3,4]
        self.assertEqual(self.evaluate(data)[0],4)
        data=fixture(); data['opposite'][0]=5
        self.assertEqual(self.evaluate(data)[0],4)
        data=fixture(); data['h'][0]=0.
        self.assertEqual(self.evaluate(data)[0],3)
        data=fixture(); data['du'][0]=0.
        self.assertEqual(self.evaluate(data)[0],3)

    def test_shape_mismatch_refused(self):
        data=fixture(); data['badshape']=1
        self.assertEqual(self.evaluate(data)[0],1)

    def test_finite_input_overflow_is_not_a_valid_zero_residual(self):
        data=fixture(); data['total'][0]=1e308; data['face'][0]=1e308
        self.assertEqual(self.evaluate(data)[0],5)


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(EquationKernelTests))
    report=dict(schema='SPOT_EQUATION_KERNEL_SYNTHETIC_TEST_V1',
                status='PASS_PURE_OPERATOR_MATH_NO_TRANSPORT' if result.wasSuccessful() else 'FAIL',
                tests_run=result.testsRun,failures=[(str(test),trace) for test,trace in result.failures],
                errors=[(str(test),trace) for test,trace in result.errors],
                transport_executed=False,linear_solve_executed=False,
                elapsed_seconds=time.monotonic()-START,peak_bytes=peak_bytes(),
                caps=dict(seconds=CAP_SECONDS,rss_bytes=CAP_BYTES,threads=1),
                source=dict(path=str(SOURCE),sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest()),
                test_source=dict(path=str(Path(__file__).resolve()),sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
                commands=COMMANDS)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        with args.report.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
            stream.write('\n')
    print(json.dumps({k:report[k] for k in ('status','tests_run','elapsed_seconds','peak_bytes')}))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':
    raise SystemExit(main())
