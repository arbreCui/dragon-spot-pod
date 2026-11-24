"""Manufactured algebra only, using an injected, resource-bounded runner."""
from fractions import Fraction
import math
import os
from pathlib import Path
import shutil
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
RUN_COMMAND = None


def run(command, cwd, input_text=None, expected_success=True):
    if not callable(RUN_COMMAND):
        raise RuntimeError('explicit bounded RUN_COMMAND callback required')
    return RUN_COMMAND(command, cwd, input_text=input_text, expected_success=expected_success)


DRIVER = r'''program manufactured_prefix_algebra
  use SPOT_PREFIX_CONTROL_KERNEL_MOD
  use, intrinsic :: ieee_arithmetic
  use iso_fortran_env, only: int64
  implicit none
  type(prefix_control_state) :: state,disabled,invalid
  double precision :: anchor(2,2,2),old(2,2),source(2,2),before(2,2),requested(2,2)
  double precision :: q,ll,p,c,dx,a,ro,rc,dp,gap,bound,original(2,2)
  integer :: info,jt,n,i
  character(len=32) :: mode
  call get_command_argument(1,mode)
  if(mode=='rows') then
    read(*,*) n
    do i=1,n
      read(*,*) q,ll,p,c,dx
      call PC_DUAL_ROW(q,ll,p,c,dx,a,ro,rc,dp,gap,bound,info)
      write(*,'(I0,7(1X,ES25.17E3))') info,a,ro,rc,dp,gap,bound,q
    enddo
    stop
  endif
  source=3.0d0; source(1,1)=-0.0d0; original=source; old=2.0d0
  call PC_INJECT(disabled,1,old,source,before,requested,info)
  if(info/=0.or.any(transfer(source,[0_int64,0_int64,0_int64,0_int64])/= &
    transfer(original,[0_int64,0_int64,0_int64,0_int64]))) stop 11
  if(any(requested/=0.0d0)) stop 12
  if(mode=='disabled') then
    write(*,'(A)') 'PASS disabled exact bits'; stop
  endif
  call PC_CONFIGURE(state,.true.,info)
  if(info/=0) stop 13
  do jt=1,10
    call PC_BEGIN(state,1,jt,.true.,info)
    if(info/=0) stop 14
    call PC_INJECT(state,1,old,source,before,requested,info)
    if(info/=0.or.any(source/=original)) stop 15
  enddo
  anchor=2.0d0
  call PC_CAPTURE(state,anchor,info)
  if(info/=0.or..not.state%anchored.or.any(state%anchor/=anchor)) stop 16
  call PC_BEGIN(state,1,11,.true.,info)
  if(info/=0) stop 17
  if(mode=='jt11_reject') old(1,1)=nearest(old(1,1),1.0d0)
  if(mode=='nonfinite') old(1,1)=ieee_value(1.0d0,ieee_quiet_nan)
  call PC_INJECT(state,1,old,source,before,requested,info)
  if(mode=='jt11_reject'.or.mode=='nonfinite') then
    if(info==0.or.any(source/=original)) stop 18
    write(*,'(A)') 'PASS rejection preserved source'; stop
  endif
  if(info/=0.or.any(requested/=0.0d0)) stop 19
  if(any(transfer(source,[0_int64,0_int64,0_int64,0_int64])/= &
    transfer(original,[0_int64,0_int64,0_int64,0_int64]))) stop 20
  if(mode=='jt11') then
    write(*,'(A)') 'PASS JT11 exact zero injection'; stop
  endif
  if(mode=='lifecycle') then
    call PC_BEGIN(state,2,12,.true.,info)
    if(info==0) stop 21
    call PC_BEGIN(state,1,12,.false.,info)
    if(info==0) stop 22
    call PC_CAPTURE(state,anchor,info)
    if(info==0) stop 23
    call PC_CONFIGURE(state,.true.,info)
    if(info==0) stop 24
    call PC_CONFIGURE(invalid,.true.,info)
    call PC_BEGIN(invalid,1,11,.true.,info)
    if(info==0) stop 25
    write(*,'(A)') 'PASS scope and lifecycle rejected'; stop
  endif
  call PC_BEGIN(state,1,12,.true.,info)
  if(info/=0) stop 26
  old=1.5d0
  call PC_INJECT(state,1,old,source,before,requested,info)
  if(info/=0.or.any(requested/=0.5d0).or.any(before/=original).or.any(source/=original+0.5d0)) stop 27
  write(*,'(A)') 'PASS first possible nonzero at JT12'
end program
'''


def outward_bound(values):
    u = 2.0**-53
    gamma = math.nextafter((64*u)/(1-64*u), math.inf)
    value = 0.
    for operand in values:
        term = math.nextafter(gamma*abs(operand), math.inf)
        value = math.nextafter(value+term, math.inf)
    return math.nextafter(value+128*math.ulp(0.), math.inf)


class KernelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='prefix-control-kernel-')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        (cls.directory/'driver.f90').write_text(DRIVER)
        fc = os.environ.get('FC') or shutil.which('gfortran')
        if not fc:
            raise RuntimeError('Fortran compiler required through bounded runner')
        cls.exe = cls.directory/'manufactured_algebra_only'
        run([fc, '-O2', '-g0', '-ffp-contract=off', '-fno-fast-math', '-fcheck=all',
             '-ffree-line-length-none', str(HERE/'prefix_control_kernel.f90'),
             str(cls.directory/'driver.f90'), '-o', str(cls.exe)], cls.directory)

    def mode(self, name):
        return run([str(self.exe), name], self.directory).stdout

    def check_rows(self, values, expected_valid=True):
        stdin = str(len(values))+'\n'+'\n'.join(' '.join(format(x, '.17e') for x in row) for row in values)+'\n'
        result = run([str(self.exe), 'rows'], self.directory, input_text=stdin).stdout.splitlines()
        self.assertEqual(len(result), len(values))
        for original, line in zip(values, result):
            parts = line.split(); info = int(parts[0])
            if not expected_valid:
                self.assertNotEqual(info, 0); continue
            self.assertEqual(info, 0)
            a, ro, rc, dp, gap, bound, _ = map(float, parts[1:])
            q, ll, p, c, dx = original
            self.assertEqual((a, ro, rc, dp, gap), (q+ll, ((q+ll)+p)-dx,
                ((q+ll)+c)-dx, p-c, ((((q+ll)+p)-dx)-(((q+ll)+c)-dx))-(p-c)))
            operands = [a, p, c, dx, ro, rc, dp]
            exact_gamma = 64*Fraction(1, 2**53)/(1-64*Fraction(1, 2**53))
            exact_bound = exact_gamma*sum(abs(Fraction(x)) for x in operands)+128*Fraction(1, 2**1074)
            self.assertLessEqual(abs(Fraction(gap)), exact_bound)
            self.assertGreaterEqual(Fraction(bound), exact_bound)
            self.assertEqual(bound, outward_bound(operands))

    def test_disabled_source_bits_preserved(self):
        self.assertIn('PASS disabled exact bits', self.mode('disabled'))

    def test_anchor_uses_end10_new_and_jt11_zero(self):
        self.assertIn('PASS JT11 exact zero', self.mode('jt11'))

    def test_jt11_mismatch_is_rejected_without_mutation(self):
        self.assertIn('PASS rejection', self.mode('jt11_reject'))

    def test_nonfinite_injection_rejected_without_mutation(self):
        self.assertIn('PASS rejection', self.mode('nonfinite'))

    def test_first_nonzero_injection_at_jt12(self):
        self.assertIn('PASS first possible nonzero at JT12', self.mode('jt12'))

    def test_wrong_outer_masks_duplicate_anchor_and_sequence_rejected(self):
        self.assertIn('PASS scope and lifecycle', self.mode('lifecycle'))

    def test_exact_dyadic_manufactured_rows(self):
        self.check_rows([(1., 2., 4., 5., 3.), (-1., .5, -.25, .125, -2.), (0., 0., 0., 0., 0.)])

    def test_cancellation_and_large_finite_unscaled_sum(self):
        self.check_rows([(1e308, 0., -1e308, -math.nextafter(1e308, 0.), 0.),
                         (1., 2.0**-53, 2.0**-52, -2.0**-53, 1.),
                         (2.0**53, 1., -2.0**53, -2.0**53, 0.)])
        # An independently exact dyadic example separates source formation
        # from the cancellation identity of already-computed operands.
        q, ll, p = 2.0**53, 1., -2.0**53
        exact = Fraction(q)+Fraction(ll)+Fraction(p)
        self.assertEqual(exact, 1)
        self.assertEqual((q+ll)+p, 0.)
        self.assertEqual(q+(ll+p), 1.)

    def test_gradual_underflow_and_zero_terms(self):
        eta = math.ulp(0.)
        self.check_rows([(eta, eta, eta, 0., 2*eta), (-eta, 0., 2*eta, eta, 0.)])

    def test_nonfinite_intermediate_refused(self):
        self.check_rows([(1e308, 1e308, 1., 2., 0.)], expected_valid=False)


if __name__ == '__main__':
    unittest.main()
