"""Exact manufactured first-sweep regressions; no real operator or process."""
from __future__ import annotations

import copy
from fractions import Fraction as F
import json
import math
import resource
import signal
import sys
import time
import unittest

import a1b2a3_prefix_forward_model as model


def signed_system():
    return dict(prefix=2,D=[[[2]],[[3]],[[1]]],q=[[4],[3],[5]],
        C=[[None,None,None],[[[-6]],None,None],[[[-1]],[[2]],None]])


def moment_system():
    return dict(prefix=2,D=[[[2,1],[1,3]],[[1,2],[3,1]],[[2,-1],[1,2]]],
        q=[[5,7],[1,-1],[1,2]],
        C=[[None,None,None],[[[1,-1],[2,1]],None,None],
           [[[1,0],[0,-1]],[[1,1],[-1,2]],None]])


def cascade():
    return dict(prefix=3,D=[[[1]],[[1]],[[1]],[[1]]],q=[[1],[0],[0],[2]],
        C=[[None,None,None,None],[[[10]],None,None,None],
           [None,[[10]],None,None],[None,None,[[F(1,10)]],None]])


def prefix_norm(system,state):
    return max(abs(x) for row in model.residual(system,state)[:system['prefix']] for x in row)


class ValidationTests(unittest.TestCase):
    def test_normalization_is_exact_and_does_not_alias_input(self):
        system=signed_system(); before=copy.deepcopy(system)
        normalized=model.validate(system)
        self.assertEqual(system,before)
        self.assertIs(type(normalized['D'][0][0][0]),F)
        normalized['q'][0][0]=99
        self.assertEqual(system['q'][0][0],4)
        system['q'][0][0]=.1
        self.assertEqual(model.validate(system)['q'][0][0],F(.1))
        self.assertNotEqual(model.validate(system)['q'][0][0],F(1,10))

    def test_reverse_prefix_edges_are_refused(self):
        system=signed_system();system['C'][0][1]=[[1]]
        with self.assertRaisesRegex(model.ModelError,'donor-before-recipient'):model.validate(system)

    def test_loop_feedback_to_prefix_is_refused(self):
        system=signed_system();system['C'][1][2]=[[-1]]
        with self.assertRaisesRegex(model.ModelError,'loop feedback'):model.validate(system)

    def test_nonzero_self_terms_are_refused_for_prefix_and_loop(self):
        for index in (0,2):
            system=signed_system();system['C'][index][index]=[[1]]
            with self.subTest(group=index),self.assertRaisesRegex(model.ModelError,'self scattering'):
                model.validate(system)
        system=signed_system();system['C'][0][2]=[[0]];system['C'][2][2]=[[0]]
        normalized=model.validate(system)
        self.assertIsNone(normalized['C'][0][2]);self.assertIsNone(normalized['C'][2][2])

    def test_singular_group_operator_is_refused_but_zero_diagonal_pivot_is_not(self):
        system=moment_system();system['D'][0]=[[1,2],[2,4]]
        with self.assertRaisesRegex(model.ModelError,'singular'):model.validate(system)
        system=moment_system();system['D'][0]=[[0,1],[1,0]]
        result=model.forward_first(system,[[0,0],[0,0],[0,0]])
        self.assertEqual(result[0],[F(7),F(5)])
        self.assertEqual(prefix_norm(system,result),0)

    def test_full_dense_singularity_does_not_masquerade_as_a_unique_fixed_point(self):
        system=dict(prefix=1,D=[[[1]],[[1]],[[1]]],q=[[1],[0],[0]],
            C=[[None,None,None],[None,None,[[1]]],[None,[[1]],None]])
        model.validate(system)
        with self.assertRaisesRegex(model.ModelError,'singular'):model.dense_oracle(system)

    def test_real_system_sizes_and_invalid_prefix_are_refused(self):
        for count in (0,9,370):
            system=dict(prefix=1,D=[[[1]]]*count,q=[[0]]*count,C=[])
            with self.subTest(groups=count),self.assertRaises(model.ModelError):model.validate(system)
        system=signed_system();system['D'][0]=[[1]*4 for _ in range(4)]
        with self.assertRaisesRegex(model.ModelError,'one to three'):model.validate(system)
        for prefix in (0,4,True,1.0):
            system=signed_system();system['prefix']=prefix
            with self.subTest(prefix=prefix),self.assertRaises(model.ModelError):model.validate(system)

    def test_nonfinite_float_and_boolean_coefficients_are_refused(self):
        for value in (math.inf,-math.inf,math.nan,True):
            for field in ('D','q','C','state'):
                system=signed_system();old=[[0],[0],[0]]
                if field=='D':system['D'][0][0][0]=value
                elif field=='q':system['q'][0][0]=value
                elif field=='C':system['C'][1][0][0][0]=value
                else:old[0][0]=value
                with self.subTest(value=value,field=field),self.assertRaises(model.ModelError):
                    model.forward_first(system,old)

    def test_shape_and_coefficient_size_guards_are_effective(self):
        malformed=[]
        system=signed_system();system['q'][0]=[1,2];malformed.append(system)
        system=signed_system();system['C'][1][0]=[[1,2]];malformed.append(system)
        system=signed_system();system['D'][1]=[[1,0]];malformed.append(system)
        system=signed_system();system['runtime_path']='real-operator';malformed.append(system)
        system=signed_system();system['q'][0][0]=2**4096;malformed.append(system)
        system=signed_system();system['q'][0][0]=F(1,2**4096);malformed.append(system)
        for system in malformed:
            with self.assertRaises(model.ModelError):model.validate(system)
        with self.assertRaises(model.ModelError):model.jacobi(signed_system(),[[0],[0]])


class ForwardEquationTests(unittest.TestCase):
    def test_signed_scalar_forward_solution_matches_hand_elimination(self):
        system=signed_system();old=[[7],[11],[13]]
        first=model.forward_first(system,old)
        self.assertEqual(first,[[F(2)],[F(-3)],[F(20)]])
        self.assertEqual(model.residual(system,first)[:2],[[0],[0]])
        self.assertEqual(model.dense_oracle(system),[[F(2)],[F(-3)],[F(-3)]])

    def test_loop_reads_the_entire_old_snapshot_not_new_prefix_values(self):
        system=signed_system();old=[[7],[11],[13]]
        first=model.forward_first(system,old);natural=model.jacobi(system,old)
        self.assertEqual(first[2:],natural[2:])
        self.assertEqual(first[2],[F(20)])
        self.assertNotEqual(first[2],model.dense_oracle(system)[2])
        self.assertNotEqual(first[:2],natural[:2])

    def test_two_moment_nondiagonal_blocks_match_independent_hand_values(self):
        system=moment_system();old=[[1,-2],[-3,4],[5,6]]
        first=model.forward_first(system,old)
        self.assertEqual(first[0],[F(8,5),F(9,5)])
        self.assertEqual(first[1],[F(36,25),F(-8,25)])
        self.assertEqual(first[2],[F(21,5),F(27,5)])
        self.assertEqual(prefix_norm(system,first),0)
        dense=model.dense_oracle(system)
        self.assertEqual(first[:2],dense[:2])
        self.assertTrue(all(x==0 for row in model.residual(system,dense) for x in row))

    def test_prefix_solution_is_independent_of_initial_state(self):
        for system in (signed_system(),moment_system(),model._coupled()):
            expected=model.dense_oracle(system)[:system['prefix']]
            for offset in (-19,0,23):
                old=[[F(offset+g+i,3) for i in range(len(block))] for g,block in enumerate(system['D'])]
                with self.subTest(offset=offset,groups=len(system['D'])):
                    first=model.forward_first(system,old)
                    self.assertEqual(first[:system['prefix']],expected)
                    self.assertEqual(first[system['prefix']:],model.jacobi(system,old)[system['prefix']:])

    def test_natural_jacobi_reaches_prefix_exactly_in_at_most_prefix_group_count(self):
        for system in (cascade(),moment_system(),model._coupled()):
            state=[[F(-3+g) for _ in block] for g,block in enumerate(system['D'])]
            for _ in range(system['prefix']):state=model.jacobi(system,state)
            self.assertEqual(state[:system['prefix']],model.dense_oracle(system)[:system['prefix']])
            self.assertEqual(prefix_norm(system,state),0)

    def test_natural_prefix_residual_can_grow_before_exact_finite_termination(self):
        system=cascade();state=[[0],[0],[0],[0]];norms=[]
        for _ in range(4):
            norms.append(prefix_norm(system,state));state=model.jacobi(system,state)
        self.assertEqual(norms,list(map(F,(1,10,100,0))))
        self.assertEqual(prefix_norm(system,model.forward_first(system,[[0],[0],[0],[0]])),0)

    def test_forward_is_used_once_then_original_jacobi_preserves_solved_prefix(self):
        system=model._coupled();first=model.forward_first(system,[[0]]*5)
        later=first
        for _ in range(4):
            later=model.jacobi(system,later)
            self.assertEqual(later[:3],first[:3])
            self.assertEqual(prefix_norm(system,later),0)
        self.assertNotEqual(first[3:],later[3:])

    def test_dense_fixed_point_is_unchanged_for_both_sweep_rules(self):
        for system in (signed_system(),moment_system(),model._coupled(),model._moments()):
            exact=model.dense_oracle(system)
            self.assertEqual(model.jacobi(system,exact),exact)
            self.assertEqual(model.forward_first(system,exact),exact)

    def test_preserving_fixed_point_does_not_imply_loop_convergence(self):
        system=dict(prefix=1,D=[[[1]],[[1]],[[1]]],q=[[1],[1],[1]],
            C=[[None,None,None],[[[1]],None,[[2]]],[None,[[2]],None]])
        fixed=model.dense_oracle(system)
        self.assertEqual(fixed,[[F(1)],[F(-4,3)],[F(-5,3)]])
        self.assertEqual(model.forward_first(system,fixed),fixed)
        state=model.forward_first(system,[[0],[0],[0]])
        initial=sum(abs(state[g][0]-fixed[g][0]) for g in (1,2))
        for _ in range(4):state=model.jacobi(system,state)
        self.assertGreater(sum(abs(state[g][0]-fixed[g][0]) for g in (1,2)),initial)

    def test_outer_source_change_requires_a_new_first_sweep(self):
        system=cascade();old_fixed=model.dense_oracle(system)
        changed=copy.deepcopy(system);changed['q'][0][0]=2
        new_fixed=model.dense_oracle(changed)
        self.assertNotEqual(model.jacobi(changed,old_fixed)[:3],new_fixed[:3])
        refreshed=model.forward_first(changed,old_fixed)
        self.assertEqual(refreshed[:3],new_fixed[:3])
        self.assertEqual(refreshed[3:],model.jacobi(changed,old_fixed)[3:])
        self.assertEqual(prefix_norm(changed,refreshed),0)
        self.assertGreater(prefix_norm(changed,old_fixed),0)

    def test_full_prefix_and_three_component_block_are_supported_within_limits(self):
        system=dict(prefix=1,D=[[[2,1,0],[0,3,1],[0,0,4]]],q=[[4],[0]],C=[[None]])
        system['q']=[[4,7,8]]
        result=model.forward_first(system,[[99,-3,4]])
        self.assertEqual(result,[[F(7,6),F(5,3),F(2)]])
        self.assertEqual(result,model.dense_oracle(system))

    def test_sweeps_do_not_mutate_system_or_old_state(self):
        system=moment_system();old=[[1,2],[3,4],[5,6]]
        before,old_before=copy.deepcopy(system),copy.deepcopy(old)
        for step in (model.jacobi,model.forward_first):
            result=step(system,old);result[0][0]=999
            self.assertEqual(system,before);self.assertEqual(old,old_before)

    def test_report_is_json_safe_and_retains_manufactured_only_qualification(self):
        report=model.manufactured_report()
        decoded=json.loads(json.dumps(report,allow_nan=False))
        self.assertEqual(decoded,report)
        self.assertTrue(all(report['checks'].values()))
        self.assertEqual(report['initial_state_cases'],9)
        self.assertEqual(report['natural_prefix_residual_example'],['1','10','100','0'])
        for key in ('real_operator_loaded','transport_started','native_compilation_started',
                    'real_spot_convergence_proven','real_spot_speedup_proven','physical_acceptance'):
            self.assertIs(report['qualification'][key],False)


class OfflineEnvironmentTests(unittest.TestCase):
    def setUp(self):
        # Local import prevents the design's complete regression list from
        # creating an import cycle while this test module is being discovered.
        from a1b2a3_prefix_forward_design import offline_environment
        self.review=offline_environment
        self.expected=dict(python_executable='/manufactured/bin/python3.12',
            python_version='3.12.7 manufactured',uid=501,euid=501,
            uname=['Darwin','old-host','25.1.0','Darwin Kernel Version manufactured','arm64'],
            threads={name:'1' for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')})

    def test_identical_environment_stays_offline_and_does_not_admit_execution(self):
        before=copy.deepcopy(self.expected)
        result=self.review(self.expected,copy.deepcopy(self.expected))
        self.assertTrue(result['same_frozen_host'])
        self.assertEqual(result['changed_uname_indices'],[])
        self.assertFalse(result['execution_host_rebind_required'])
        self.assertIs(result['execution_admitted'],False)
        self.assertIs(result['current_execution_host_binding_verified'],False)
        self.assertTrue(result['historical_host_receipt_unchanged'])
        self.assertTrue(result['original_strict_host_check_unchanged'])
        self.assertEqual(result['scope'],'offline saved-data analysis only')
        self.assertEqual(self.expected,before)

    def test_only_nodename_change_is_recorded_with_mandatory_future_rebind(self):
        actual=copy.deepcopy(self.expected);actual['uname'][1]='new-host'
        before=copy.deepcopy(actual)
        result=self.review(self.expected,actual)
        self.assertFalse(result['same_frozen_host'])
        self.assertEqual(result['changed_uname_indices'],[1])
        self.assertTrue(result['execution_host_rebind_required'])
        self.assertIs(result['execution_admitted'],False)
        self.assertIs(result['current_execution_host_binding_verified'],False)
        self.assertTrue(result['historical_host_receipt_unchanged'])
        self.assertTrue(result['original_strict_host_check_unchanged'])
        self.assertEqual(result['expected']['uname'][1],'old-host')
        self.assertEqual(result['actual']['uname'][1],'new-host')
        self.assertEqual(actual,before)

    def test_all_other_uname_changes_refuse_even_with_a_hostname_change(self):
        for index in (0,2,3,4):
            for also_hostname in (False,True):
                actual=copy.deepcopy(self.expected);actual['uname'][index]+='-changed'
                if also_hostname:actual['uname'][1]='new-host'
                with self.subTest(index=index,hostname=also_hostname),self.assertRaises(ValueError):
                    self.review(self.expected,actual)

    def test_python_owner_and_thread_changes_refuse(self):
        for key,value in (('python_executable','/other/bin/python3.12'),
                          ('python_version','3.12.8 manufactured'),('uid',502),('euid',502)):
            actual=copy.deepcopy(self.expected);actual[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):self.review(self.expected,actual)
        actual=copy.deepcopy(self.expected);actual['threads']['OMP_NUM_THREADS']='2'
        with self.assertRaises(ValueError):self.review(self.expected,actual)

    def test_missing_extra_or_nonmapping_environment_refuses(self):
        for side in ('expected','actual'):
            for key in self.expected:
                expected=copy.deepcopy(self.expected);actual=copy.deepcopy(self.expected)
                del (expected if side=='expected' else actual)[key]
                with self.subTest(side=side,missing=key),self.assertRaises(ValueError):self.review(expected,actual)
            expected=copy.deepcopy(self.expected);actual=copy.deepcopy(self.expected)
            (expected if side=='expected' else actual)['extra']='unplanned'
            with self.subTest(side=side,extra=True),self.assertRaises(ValueError):self.review(expected,actual)
        for malformed in (None,[],tuple(self.expected)):
            with self.assertRaises(ValueError):self.review(malformed,self.expected)
            with self.assertRaises(ValueError):self.review(self.expected,malformed)

    def test_uname_requires_exactly_five_nonempty_strings_in_a_list(self):
        base=self.expected['uname']
        bad=[tuple(base),None,base[:4],base+['extra']]
        for index in range(5):
            for value in ('',None,1):
                item=list(base);item[index]=value;bad.append(item)
        for value in bad:
            expected=copy.deepcopy(self.expected);expected['uname']=value
            with self.subTest(uname=value),self.assertRaises(ValueError):
                self.review(expected,copy.deepcopy(expected))

    def test_thread_names_must_be_the_exact_five_numerical_controls(self):
        original=self.expected['threads']
        bad=[{str(i):'1' for i in range(5)},None,list(original)]
        for key in original:
            item=dict(original);del item[key];bad.append(item)
        item=dict(original);item['UNKNOWN_THREAD_LIMIT']='1';bad.append(item)
        item=dict(original);item['UNRELATED']=item.pop('OMP_NUM_THREADS');bad.append(item)
        for value in bad:
            expected=copy.deepcopy(self.expected);expected['threads']=value
            with self.subTest(threads=value),self.assertRaises(ValueError):
                self.review(expected,copy.deepcopy(expected))

    def test_thread_values_require_literal_single_thread_not_coercion(self):
        for key in self.expected['threads']:
            for value in ('2','0','01',1,True,None):
                expected=copy.deepcopy(self.expected);expected['threads'][key]=value
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                    self.review(expected,copy.deepcopy(expected))

    def test_owner_ids_require_nonnegative_integers_without_numeric_equality_bypass(self):
        for key in ('uid','euid'):
            actual=copy.deepcopy(self.expected);actual[key]=501.
            with self.subTest(key=key,same_numeric_value=True),self.assertRaises(ValueError):
                self.review(self.expected,actual)
            for value in (-1,True,'501',None):
                expected=copy.deepcopy(self.expected);expected[key]=value
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                    self.review(expected,copy.deepcopy(expected))

    def test_python_identity_fields_cannot_be_empty_nonstrings_or_relative_paths(self):
        for key in ('python_executable','python_version'):
            for value in ('',None,1,True):
                expected=copy.deepcopy(self.expected);expected[key]=value
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                    self.review(expected,copy.deepcopy(expected))
        expected=copy.deepcopy(self.expected);expected['python_executable']='bin/python3.12'
        with self.assertRaises(ValueError):self.review(expected,copy.deepcopy(expected))


def deny_process(event,args):
    if event.startswith(('subprocess.','os.exec','os.spawn','os.fork','os.posix_spawn')) or event in ('os.system','os.kill','os.killpg'):
        raise RuntimeError('manufactured exact tests prohibit real processes')


if __name__=='__main__':
    sys.addaudithook(deny_process)
    started=time.monotonic()
    def deadline(*unused):raise TimeoutError('300 second manufactured-test limit')
    signal.signal(signal.SIGALRM,deadline);signal.setitimer(signal.ITIMER_REAL,300)
    try:
        result=unittest.main(exit=False)
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
        if peak>=512*2**20 or time.monotonic()-started>=300:raise RuntimeError('manufactured-test resource limit')
        raise SystemExit(0 if result.result.wasSuccessful() else 1)
    finally:signal.setitimer(signal.ITIMER_REAL,0)
