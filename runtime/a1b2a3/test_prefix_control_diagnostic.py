"""Full-size manufactured controller; no transport or linear solver linked.

All compilation and executable calls require the parent's monitored callback.
Angular states are assigned by a formula independent of the requested source.
Consequently these fixtures certify instrumentation, never a physical response.
"""
from fractions import Fraction
import math
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import test_equation_diagnostic as old
from test_prefix_control_kernel import outward_bound

HERE = Path(__file__).resolve().parent
RUN_COMMAND = None
METRICS = ('original_residual_inf', 'original_residual_L1', 'control_residual_inf',
    'control_residual_L1', 'feed_bias_inf', 'feed_bias_L1', 'requested_injection_inf',
    'requested_injection_L1', 'actual_injection_inf', 'actual_injection_L1',
    'injection_gap_inf', 'control_assembly_gap_inf', 'original_assembly_gap_inf',
    'actual_solve_defect_inf', 'original_v1_residual_inf', 'original_v1_residual_L1',
    'source_formation_gap_inf')


def run(command, cwd, input_text=None, expected_success=True):
    if not callable(RUN_COMMAND):
        raise RuntimeError('explicit bounded RUN_COMMAND callback required')
    return RUN_COMMAND(command, cwd, input_text=input_text, expected_success=expected_success)


def driver(control):
    text = old.DRIVER
    text = text.replace("  call get_command_argument(1,mode); fixture_mode=mode",
                        "  call get_command_argument(1,mode); fixture_mode='normal'")
    text = text.replace('buckling=0.0; ncptm=3; steps=1', 'buckling=0.0; ncptm=3; steps=30')
    text = text[:text.index("  if(mode=='normal'.or.mode=='early_outer') then")] + 'end program\n'
    text = text.replace('    if(jt>1) first=279', "    if(mode=='loop_freeze'.and.jt==12) first=280")
    text = text.replace('    call equation_begin(c_null_ptr,1,jt',
        "    if(mode=='q_change'.and.jt==12) fixed(1,1)=fixed(1,1)+1.0d-5\n"
        "    if(mode=='jt11_bad'.and.jt==11) old(key(1,1,1),278)=old(key(1,1,1),278)+1.0d-5\n"
        '    call equation_begin(c_null_ptr,1,jt', 1)
    if control:
        text = text.replace('    call equation_begin(c_null_ptr,1,jt,ng,nr,nun,24,1,nl,key,mat,first,1,.false.,3,1,3, &',
            "    call equation_begin(c_null_ptr,merge(2,1,mode=='wrong_outer'),merge(31,jt,mode=='jt31'), &\n"
            '      ng,nr,nun,24,1,nl,key,mat,first,1,.false.,3,1,3, &', 1)
        text = text.replace('  do jt=1,steps',
            "  if(mode/='disabled') call control_configure(.true.)\n  do jt=1,steps", 1)
        anchor = '      call equation_capture(g,ni,nz,1,24,3,1,1,nq,nl,.false.,.false.,mat1d,height,mat2,weight,basis, &'
        hook = '''      if(.not.(mode=='missing_inject'.and.jt==12.and.g==279)) &
        call control_inject(g,ni,nz,1,nl,source)
      if(mode=='duplicate_inject'.and.jt==12.and.g==279) call control_inject(g,ni,nz,1,nl,source)
      if(mode=='operator_change'.and.jt==12) total=2.01d0
      if(mode=='projection_change'.and.jt==12) weight=0.126d0
'''
        if text.count(anchor) != 1:
            raise AssertionError('frozen fixture capture anchor changed')
        text = text.replace(anchor, hook+anchor)
        text = text.replace('    call equation_end(nun,ng,new)\n    old=new',
            "    call equation_end(nun,ng,new)\n"
            "    if(mode=='early'.and.jt==11) call control_it1_end(1,jt)\n"
            "    call control_finish()\n    old=new")
    return text


def fields(line, prefix='SPOT_PREFIX_CONTROL_V1'):
    pieces = line.split()
    if pieces[0] != prefix:
        raise AssertionError('unexpected record')
    answer = {}; index = 1
    while index < len(pieces):
        key, value = pieces[index].split('=', 1)
        if not value:
            index += 1; value = pieces[index]
        if key in answer:
            raise AssertionError('duplicate field')
        answer[key] = value; index += 1
    return answer


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='prefix-control-manufactured-')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        (cls.directory/'ganlib_fixture.f90').write_text(old.STUB)
        (cls.directory/'reference.f90').write_text(driver(False))
        (cls.directory/'controlled.f90').write_text(driver(True))
        fc = os.environ.get('FC') or shutil.which('gfortran')
        if not fc:
            raise RuntimeError('Fortran compiler required through bounded runner')
        flags = [fc, '-O2', '-g0', '-ffp-contract=off', '-fno-fast-math', '-fcheck=all',
                 '-ffree-line-length-none', str(cls.directory/'ganlib_fixture.f90'), str(HERE/'equation_kernel.f90')]
        cls.reference = cls.directory/'manufactured_old_equation'
        cls.exe = cls.directory/'manufactured_prefix_control'
        run(flags+[str(HERE/'equation_diagnostic.f90'), str(cls.directory/'reference.f90'),
                   '-o', str(cls.reference)], cls.directory)
        run(flags+[str(HERE/'prefix_control_kernel.f90'), str(HERE/'prefix_control_diagnostic.f90'),
                   str(cls.directory/'controlled.f90'), '-o', str(cls.exe)], cls.directory)
        cls.reference_output = run([str(cls.reference), 'disabled'], cls.directory).stdout
        cls.disabled_output = run([str(cls.exe), 'disabled'], cls.directory).stdout
        cls.output = run([str(cls.exe), 'enabled'], cls.directory).stdout
        cls.records = [fields(x) for x in cls.output.splitlines() if x.startswith('SPOT_PREFIX_CONTROL_V1 ')]
        cls.v1 = [fields(x, 'SPOT_EQUATION_V1') for x in cls.output.splitlines() if x.startswith('SPOT_EQUATION_V1 ')]
        cls.baseline = [fields(x, 'SPOT_EQUATION_V1') for x in cls.reference_output.splitlines()
                        if x.startswith('SPOT_EQUATION_V1 ')]

    def groups(self, jt):
        return [x for x in self.records if x['event'] == 'GROUP' and int(x['jt']) == jt]

    def test_disabled_complete_v1_output_is_byte_identical(self):
        self.assertEqual(self.disabled_output, self.reference_output)
        self.assertNotIn('SPOT_PREFIX_CONTROL_V1', self.disabled_output)

    def test_preanchor_v1_scientific_fields_remain_identical(self):
        self.assertEqual([x for x in self.v1 if int(x['jt']) <= 10],
                         [x for x in self.baseline if int(x['jt']) <= 10])

    def test_prefix_natural_trajectory_and_masks_are_untouched(self):
        select = lambda rows: [x for x in rows if x['event'] == 'GROUP' and int(x['group']) <= 278]
        self.assertEqual(select(self.v1), select(self.baseline))
        self.assertTrue(all(x['solved_this_sweep'] == '1' for x in select(self.v1)))

    def test_complete_bounded_control_sequence_and_explicit_stop(self):
        self.assertEqual([int(x['seq']) for x in self.records], list(range(1, len(self.records)+1)))
        self.assertEqual([int(x['jt']) for x in self.records if x['event'] == 'CHECKPOINT'], [10, 11, 20, 30])
        for jt in (10, 11, 20, 30):
            self.assertEqual([int(x['group']) for x in self.groups(jt)], list(range(279, 371)))
        self.assertEqual(self.records[-2]['event'], 'WINDOW_END')
        self.assertEqual(self.records[-1]['reason'], 'window_complete')
        self.assertLess(len(self.records)+len(self.v1), 4096)
        self.assertLess(len(self.output.encode()), 4*2**20)
        self.assertEqual(self.records[0]['source_formation_screen'], 'not_certified')

    def test_end10_new_anchor_and_jt11_exact_zero_injection(self):
        anchors = [x for x in self.records if x['event'] == 'ANCHOR']
        self.assertEqual([(x['jt'], x['anchor_kind']) for x in anchors], [('10', 'new')])
        natural_anchor = next(x for x in self.v1 if x['event'] == 'GROUP' and x['jt'] == '10' and x['group'] == '279')
        self.assertGreater(float(natural_anchor['prefix_to_loop_change_inf']), 0.)
        for row in self.groups(10):
            self.assertEqual(float(row['feed_bias_inf']), 0.)
            self.assertEqual(float(row['witness_anchor']), float(row['witness_p_new']))
        for jt in (10, 11):
            checkpoint = next(x for x in self.records if x['event'] == 'CHECKPOINT' and int(x['jt']) == jt)
            self.assertEqual(checkpoint['zero_injection_groups'], '92')
            for row in self.groups(jt):
                self.assertEqual(row['zero_requested_modal'], '1')
                self.assertEqual(float(row['requested_injection_inf']), 0.)
                self.assertEqual(float(row['actual_injection_inf']), 0.)

    def test_later_source_bias_is_measured_without_relabeling_v1_gap(self):
        for jt in (20, 30):
            row = self.groups(jt)[0]
            self.assertGreater(float(row['requested_injection_inf']), 0.)
            self.assertGreater(float(row['feed_bias_inf']), 0.)
            self.assertGreater(float(row['original_assembly_gap_inf']), float(row['control_assembly_gap_inf']))
            v1 = next(x for x in self.v1 if x['event'] == 'GROUP' and int(x['jt']) == jt and x['group'] == '279')
            self.assertEqual(float(row['original_assembly_gap_inf']), float(v1['rhs_assembly_gap_inf']))

    def test_signed_witness_order_and_outward_bound_are_independently_replayed(self):
        for row in (x for x in self.records if x['event'] == 'GROUP'):
            f = lambda key: float(row['witness_'+key])
            a, p, c, dx = (f(k) for k in ('a', 'p_new', 'anchor', 'dx'))
            ro, rc, dp, gap = (f(k) for k in ('r_original', 'r_control', 'dp', 'g'))
            self.assertEqual(a, f('q')+f('ll_new'))
            self.assertEqual((ro, rc, dp, gap), ((a+p)-dx, (a+c)-dx, p-c, (ro-rc)-dp))
            self.assertEqual(f('bound'), outward_bound([a, p, c, dx, ro, rc, dp]))
            exact_gamma = 64*Fraction(1, 2**53)/(1-64*Fraction(1, 2**53))
            exact = exact_gamma*sum(abs(Fraction(x)) for x in (a, p, c, dx, ro, rc, dp))+128*Fraction(1, 2**1074)
            self.assertLessEqual(abs(Fraction(gap)), exact)
            self.assertEqual(f('v1_residual'), (f('q')+f('total_new'))-dx)
            self.assertEqual(f('formation_gap'), (a+p)-(f('q')+f('total_new')))
            self.assertEqual(row['checked_rows'], '1536')
            self.assertEqual(row['cancellation_violations'], '0')

    def test_block_reductions_use_same_group_order(self):
        for jt in (10, 11, 20, 30):
            groups = self.groups(jt)
            block = next(x for x in self.records if x['event'] == 'BLOCK' and int(x['jt']) == jt)
            for key in METRICS:
                values = [float(x[key]) for x in groups]
                expected = max(values)
                if key.endswith('_L1'):
                    expected = 0.
                    for value in values:
                        expected += value
                self.assertEqual(float(block[key]), expected)

    def test_v1_residual_mapping_preserves_original_arithmetic(self):
        for jt in (10, 20, 30):
            for row in self.groups(jt):
                v1 = next(x for x in self.v1 if x['event'] == 'GROUP' and x['jt'] == str(jt) and x['group'] == row['group'])
                self.assertEqual(float(row['original_v1_residual_inf']), float(v1['residual_inf']))
                self.assertEqual(float(row['original_v1_residual_L1']), float(v1['residual_L1']))

    def test_fixed_q_operator_projection_and_loop_mask_changes_refused(self):
        for mode in ('q_change', 'operator_change', 'projection_change', 'loop_freeze', 'wrong_outer', 'jt31'):
            with self.subTest(mode=mode):
                result = run([str(self.exe), mode], self.directory, expected_success=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('event=ERROR', result.stdout)
                self.assertNotIn('reason=window_complete', result.stdout)

    def test_missing_duplicate_and_nonzero_jt11_injections_refused(self):
        for mode in ('missing_inject', 'duplicate_inject', 'jt11_bad'):
            with self.subTest(mode=mode):
                result = run([str(self.exe), mode], self.directory, expected_success=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('event=ERROR', result.stdout)

    def test_early_it1_stop_is_incomplete_not_convergence(self):
        result = run([str(self.exe), 'early'], self.directory)
        self.assertIn('reason=it1_end', result.stdout)
        self.assertNotIn('event=WINDOW_END', result.stdout)
        self.assertNotIn('reason=window_complete', result.stdout)


if __name__ == '__main__':
    unittest.main()
