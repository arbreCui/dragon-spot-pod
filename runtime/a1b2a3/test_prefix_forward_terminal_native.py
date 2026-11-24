"""Pure tests for terminal80 manufactured sources and native evidence checks.

No compiler, executable, process or transport runs here. Small command doubles
write only ordinary fixture bytes in the owner's charged temporary directory.
"""
from __future__ import annotations

import ast
import copy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import prefix_forward_terminal_native as n
import prefix_forward_terminal_recipe as recipe

WORK_DIRECTORY = None


def helper_stdout():
    lines = []
    for index, values in enumerate(n.HELPER_EXPECTED, 1):
        lines.append('TERMINAL_ROW case='+str(index)+' info=0 original_bits='+n.bits(values[0])+
            ' mixed_bits='+n.bits(values[1])+' identity_bits='+n.bits(values[2]))
    return '\n'.join(lines+['TERMINAL_REJECT case=9 info=1','TERMINAL_REJECT case=10 info=2'])+'\n'


def physical_stdout(state, commits=None):
    lines = ['GATE_FIXTURE transport_started=false','GATE_FIXTURE physics_qualified=false']
    if commits is None: commits = len(state['rows'])
    for jt, bits in state['rows']:
        lines.append('GATE_FIXTURE_PHYSICAL jt='+str(jt)+' bits='+bits)
        if jt <= commits: lines.append('GATE_FIXTURE_COMMIT jt='+str(jt))
    return '\n'.join(lines)+'\n'


def synthetic_snapshot(state, active_from=279):
    """Verifier fixture, not a simulated Fortran observation or scientific proof."""
    import a1b2a3_terminal_readback as r
    values = n.snapshot_oracle(state,active_from)
    snapshot = {k:copy.deepcopy(values[k]) for k in ('equation_groups','forward_groups')}
    for key in ('equation_groups','forward_groups'):
        for group,row in enumerate(snapshot[key],1): row['group'] = group
    snapshot.update(equation_blocks=[],forward_blocks=[])
    for lo,hi in r.eq.BLOCKS:
        for family,blockkey,sums in (
            ('equation_groups','equation_blocks',set(r.eq.SUM_FIELDS)),
            ('forward_groups','forward_blocks',set(r.old.SUM_FIELDS)|set(r.EXTRA_SUM))):
            subset = values[family][lo-1:hi]; block = dict(first=lo,last=hi)
            for key in subset[0]:
                vector = [row[key] for row in subset]
                if key == 'mixed_assembly_gap_L1': vector = [x for x in vector if x >= 0]
                block[key] = sum(vector) if key in sums else max(vector)
            if family == 'equation_groups':
                for arg,field in r.eq.ARGMAX_FIELDS.items():
                    vector = [row[field] for row in subset]
                    block[arg] = lo+vector.index(max(vector))
            snapshot[blockkey].append(block)
    return snapshot


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent,cls.terminal,cls.disabled,cls.pins,cls.proof = n.source_states()
        cls.bundle = n.source_bundle(cls.parent,cls.terminal,cls.disabled)

    def test_complete_literal_units_and_exact_three_source_inverse(self):
        for tag, sources in (('parent',self.parent),('terminal',self.terminal)):
            self.assertEqual(self.bundle[tag+'_diagnostic.f90'],sources[recipe.DIAGNOSTIC])
            self.assertEqual(self.bundle[tag+'_kernel.f90'],sources[recipe.KERNEL])
            self.assertEqual(self.bundle[tag+'_dispatch.f'],sources[recipe.FLU].split(b'*DECK FLUSP64\n')[1])
        self.assertEqual(self.bundle['parent_dispatch.f'],self.bundle['terminal_dispatch.f'])
        self.assertEqual(self.bundle['equation_kernel.f90'],self.parent['src/equation_kernel.f90'])
        for name in recipe.SELECTED:
            self.assertEqual(recipe.reverse_terminal(name,self.terminal[name]),self.parent[name])
            self.assertEqual(self.pins[name]['terminal_sha256'],n.sha(self.terminal[name]))

    def test_disabled_identity_claim_is_complete_source_but_only_diagnostic_object(self):
        self.assertTrue(self.proof['all_source_rows_equal'])
        self.assertTrue(self.proof['all_generated_bytes_equal'])
        self.assertGreater(self.proof['source_rows'],1000)
        self.assertNotIn(recipe.KERNEL,self.disabled)
        self.assertEqual(self.bundle['disabled_diagnostic.f90'],self.disabled[recipe.DIAGNOSTIC])
        self.assertEqual(n.sha(self.bundle['disabled_diagnostic.f90']),self.proof['complete_diagnostic_sha256'])
        self.assertIs(self.proof['complete_FLU_object_equivalence_claimed'],False)
        self.assertIs(self.proof['runtime_equivalence_claimed'],False)

    def test_actual_gate_math_and_commit_tokens_are_literal_for_each_variant(self):
        added = ('      CALL FIXTURE_COMMIT(JT,FLUX(1,1,5),FLUX(1,1,6),\n'
                 '     & FLUX(1,1,7))\n')
        for tag, sources in (('parent',self.parent),('terminal',self.terminal)):
            actual = n.fragment(sources[recipe.FLU].decode(),
                '      EINN=0.0\n      ICHAR=ICHAR+1\n',
                '  280 CALL SPOT_PF_IT1_END(IT,JT)\n',include_stop=True)
            source = self.bundle[tag+'_driver.f'].decode()
            observed = n.fragment(source,'      EINN=0.0\n      ICHAR=ICHAR+1\n',
                '  280 CALL SPOT_PF_IT1_END(IT,JT)\n',include_stop=True)
            self.assertEqual(observed.replace(added,''),actual)
            for expression in ('GINN=GINN/FINN','EINN=MAX(EINN,GINN)','IF(EINN.LT.EPSINR)',
                               'EINN,DBLE(EPSINR)','FLUX(:NUNKNO,IG,6)=FLUX(:NUNKNO,IG,7)'):
                self.assertEqual(observed.count(expression),actual.count(expression))
            self.assertIn('MAXINR=740',source)
            self.assertIn('EPSINR=5.0E-8',source)
            self.assertIn("CALL XABORT('FIXTURE REACHED SECOND OUTER WORK')",source)

    def test_original_driver_is_only_extended_by_exact_cap_replacements(self):
        parent = self.bundle['parent_driver.f'].decode()
        expected = parent
        for old,new in recipe.replacements(recipe.FLU):
            self.assertEqual(expected.count(old),1)
            expected = expected.replace(old,new)
        self.assertEqual(expected,self.bundle['terminal_driver.f'].decode())
        step = (n.HERE/'prefix_forward_step.f90').read_bytes()
        with self.assertRaises(RuntimeError):
            n.driver(self.terminal[recipe.FLU]+b'\n',step,terminal=True)
        with self.assertRaises(RuntimeError): n.replace_one('twice twice','twice','new')

    def test_fixed_rhs_reaches_real_slot4_but_cold_old_new_remain_unit(self):
        for tag in ('parent','terminal'):
            source = self.bundle[tag+'_driver.f'].decode()
            self.assertIn('FLUX(KEYFLX(IR,1,1),279,4)=FIXED_VALUE(279,Z)',source)
            self.assertIn('FLUX(KEYFLX(IR,1,1),:,5)=1.0D0',source)
            self.assertIn('FLUX(KEYFLX(IR,1,1),:,6)=1.0D0',source)
            self.assertNotIn('279,5)',source)
            self.assertNotIn('279,6)',source)
            for stop in (1,29,30,31,60,80):
                self.assertIn("IF(SCENARIO.EQ.'natural"+str(stop)+"') STOP_AT="+str(stop),source)

    def test_legal_sparse_scatter_has_per_group_pointer_and_material_offset(self):
        source = self.bundle['ganlib.f90'].decode()
        for token in ('integer(c_int),target,save :: group_ids(370)',
            'value=c_loc(group_ids(index))','call c_f_pointer(object,g)',
            "edge=g==279.and.name(5:6)=='00'",'if(present_edge) n=24',
            'if(present_edge) values=1','if(present_edge) values=280','values(m)=m',
            'values=0.5','fixed_value=0.5d0','fixed_value=-1.25d0','fixed_value=-0.25d0'):
            self.assertIn(token,source)
        self.assertIn('n=0; t=2',source)
        self.assertIn('if(size(values)/=0) stop 95',source)
        self.assertNotIn('current_group',source)

    def test_manufactured_handle_roles_are_initialized_before_real_dispatch(self):
        ganlib = self.bundle['ganlib.f90'].decode()
        for token in ('integer(c_int),target,save :: system_ids(370)',
            'macro_id=-1,group_list_id=-2,system_list_id=-3,track_id=-4',
            'logical,save :: handles_ready=.false.', 'if(handles_ready) stop 90',
            'group_ids(g)=g; system_ids(g)=g', 'handles_ready=.true.',
            'macro=c_loc(macro_id)', 'systems=c_loc(system_list_id)', 'tracking=c_loc(track_id)'):
            self.assertIn(token,ganlib)
        for tag in ('parent','terminal'):
            source = self.bundle[tag+'_driver.f'].decode()
            self.assertEqual(source.count('CALL FIXTURE_OBJECTS(IPMACR,JPSYS,IPTRK)'),1)
            self.assertIn('TYPE(C_PTR) IPMACR,JPSYS,IPTRK',source)
            self.assertNotIn('IPMACR=C_NULL_PTR',source)
            self.assertNotIn('CALL FLUSP64(IPMACR,NPSYS,IPMACR',source)
            self.assertEqual(source.count('CALL FLUSP64(JPSYS,NPSYS,IPTRK'),2)
            self.assertLess(source.index('CALL FIXTURE_OBJECTS('),source.index('CALL SPOT_EQ_BEGIN('))
            dispatch = self.bundle[tag+'_dispatch.f'].decode()
            self.assertIn('KPSYS(JJ)=LCMGIL(JPSYS,NPSYS(IG))',dispatch)
            self.assertIn('CALL SPOF64(KPSYS,IPTRK',dispatch)
        manufactured = self.bundle['manufactured.f90'].decode()
        self.assertIn('if(.not.handles_ready.or..not.c_associated(iptrk,c_loc(track_id))) stop 96',manufactured)
        self.assertIn('if(.not.c_associated(kpsys(j),c_loc(system_ids(g)))) stop 97',manufactured)

    def test_null_foreign_and_wrong_role_handles_remain_rejected(self):
        source = self.bundle['ganlib.f90'].decode()
        macro = n.fragment(source,'  function LCMGID(', '  function LCMGIL(')
        self.assertIn("if(.not.handles_ready.or.name/='GROUP') stop 91",macro)
        self.assertIn('if(.not.c_associated(object,c_loc(macro_id))) stop 91',macro)
        self.assertIn('value=c_loc(group_list_id)',macro)
        groups = n.fragment(source,'  function LCMGIL(', '  logical function edge(')
        self.assertIn('if(.not.handles_ready.or.index<1.or.index>370) stop 92',groups)
        self.assertIn('if(c_associated(object,c_loc(group_list_id))) then',groups)
        self.assertIn('value=c_loc(group_ids(index))',groups)
        self.assertIn('else if(c_associated(object,c_loc(system_list_id))) then',groups)
        self.assertIn('value=c_loc(system_ids(index))',groups)
        self.assertIn('    else\n      stop 92\n',groups)
        edge = n.fragment(source,'  logical function edge(', '  subroutine LCMLEN(')
        self.assertIn('if(.not.handles_ready.or..not.c_associated(object).or.len(name)/=6) stop 93',edge)
        self.assertIn('if(c_associated(object,c_loc(group_ids(index)))) then',edge)
        self.assertLess(edge.index('if(.not.known) stop 93'),edge.index('call c_f_pointer(object,g)'))
        self.assertIn('if(g/=index) stop 93',edge)
        self.assertNotIn('c_loc(system_ids(',edge)

    def test_manufactured_source_uses_old_donor_and_exact_physical_projection(self):
        source = self.bundle['manufactured.f90'].decode()
        start = source.index('    value=f2(1,j)')
        end = source.index('    source=0.0d0',start)
        update = source[start:end]
        self.assertIn('if(stop_at==0.or.fixture_jt<stop_at) then',update)
        self.assertIn('if(g==279) value=0.5d0',update)
        self.assertIn('if(g==280) value=1.0d0+dble(mod(fixture_jt,2))',update)
        self.assertIn('if(g>=281)',update)
        self.assertIn('source(1,z,1)=fixed_value(g,z)',source)
        self.assertIn('source(1,z,1)+0.5d0*expected_old(280)',source)
        self.assertIn('modal=modal+dn(1,n)*cell(n,1,1)',source)
        self.assertIn('expected_new(g)=dble(basis(1,1))*modal',source)
        self.assertIn('transfer(field(k,g),0_int64)',source)
        self.assertIn('do k=1,1800',source)
        self.assertIn('if(omit_capture.and.fixture_jt==31.and.g==289) cycle',source)

    def test_full_terminal_routing_and_direct_math_are_not_substituted(self):
        source = self.bundle['terminal_diagnostic.f90'].decode()
        for token in ('call terminal_snapshot(it,jt)','call full_equation_snapshot()',
            'call PF_TERMINAL_ROW(qr,snr,pf_row(10),dx(n,1,z)',
            'terminal_sequence==TERMINAL_EVENTS-1','TERMINAL_EVENTS=748',
            'if(current_it==1.and.any(current_jt==[1,10,20,30]))',
            'call SPOT_EQ_APPLY(','call equation_project_sources(g,q,so,sn,ao,an,po,pn)',
            'if(current_jt==1.and..not.terminal_active) initial_scale(g)=cold_rhs_inf(g)'):
            self.assertIn(token,source)
        kernel = self.bundle['terminal_kernel.f90'].decode()
        self.assertIn('mixed=q+smix-dx',kernel)
        self.assertIn('identity=(q+snew-dx)-mixed-(snew-smix)',kernel)
        self.assertNotIn('manufactured',source.lower())

    def test_explicit_source_form_widths_and_complete_generated_source_bound(self):
        self.assertLessEqual(sum(map(len,self.bundle.values())),n.SOURCE_LIMIT)
        for name,raw in self.bundle.items():
            n.validate_source_width(name,raw)
            if name.endswith('.f'):
                for line in raw.splitlines():
                    if line[:1] not in (b'*',b'!',b'C'): self.assertLessEqual(len(line),72,(name,line))
        self.assertEqual(n.WORK_LIMIT,4*1024*1024)
        self.assertEqual(n.FLAGS,('-O0','-g0','-ffp-contract=off','-fno-fast-math','-fcheck=all',
                                  '-ffree-line-length-none'))

    def test_literal_long_terminal_budget_lines_require_free_form_flag(self):
        raw = self.bundle['terminal_diagnostic.f90']
        long_code = [line for line in raw.splitlines()
                     if len(line)>132 and not line.lstrip().startswith(b'!')]
        self.assertTrue(long_code)
        self.assertTrue(all(b'terminal_sequence' in line and b'terminal_bytes' in line
                            for line in long_code))
        self.assertEqual(raw,self.terminal[recipe.DIAGNOSTIC])
        n.validate_source_width('terminal_diagnostic.f90',raw)
        with self.assertRaises(RuntimeError):
            n.validate_source_width('terminal_diagnostic.f90',raw,n.previous.FLAGS)
        with self.assertRaises(RuntimeError):
            n.validate_source_width('driver.f',b'      '+b'x'*67+b'\n')
        for command in n.expected_commands('/synthetic/work','/synthetic/compiler')[:20]:
            self.assertIn('-ffree-line-length-none',command['argv'])

    def test_no_native_launch_fallback_or_source_deletion(self):
        source = Path(n.__file__).read_text()
        tree = ast.parse(source)
        imported = set()
        for row in ast.walk(tree):
            if isinstance(row,ast.Import): imported.update(v.name for v in row.names)
            if isinstance(row,ast.ImportFrom): imported.add(row.module)
        self.assertFalse(imported & {'subprocess','os','shutil'})
        for row in ast.walk(tree):
            if isinstance(row,ast.Call) and isinstance(row.func,ast.Attribute):
                self.assertNotIn(row.func.attr,('unlink','rmdir','remove','rmtree','system','Popen'))


class ArithmeticTests(unittest.TestCase):
    def test_natural1_keeps_all_cold_units_and_pass_is_negative_control(self):
        state = n.prescribed_states(1,1)
        self.assertEqual(state['old'],[1.0]*370)
        self.assertEqual(state['new'],[1.0]*370)
        self.assertEqual(state['cell'],[1.0]*370)
        e,f,signed = n.group_oracle(279,state,1)
        self.assertEqual([r['original'] for r in signed],[0.0,-1.75,-0.75])
        self.assertEqual([r['mixed'] for r in signed],[0.0,-1.75,-0.75])
        self.assertEqual(e['residual_inf'],1.75)
        self.assertEqual(e['residual_L1'],1280.0)
        self.assertEqual(e['initial_cold_rhs_scale'],1.0)
        self.assertGreater(e['residual_inf'],0.01*e['initial_cold_rhs_scale'])
        self.assertEqual(f['mixed_equation_residual_L1'],1280.0)

    def test_cap80_nonzero_same_row_residuals_have_opposite_sign_equal_L1(self):
        state = n.prescribed_states(80)
        self.assertEqual((state['old'][279],state['new'][279],state['cell'][278]),(2.,1.,.5))
        e,f,signed = n.group_oracle(279,state,279)
        self.assertEqual([r['original'] for r in signed],[.5,-1.25,-.25])
        self.assertEqual([r['mixed'] for r in signed],[1.,-.75,.25])
        self.assertEqual(e['residual_inf'],1.25)
        self.assertEqual(f['mixed_equation_residual_inf'],1.)
        self.assertEqual(e['residual_L1'],1024.)
        self.assertEqual(f['mixed_equation_residual_L1'],1024.)
        self.assertEqual(f['dual_residual_identity_gap_inf'],0.)
        self.assertEqual(f['mixed_source_change_inf'],.5)
        self.assertNotEqual(e['residual_inf']-f['mixed_source_change_inf'],f['mixed_equation_residual_inf'])
        self.assertNotEqual(e['residual_L1']-f['mixed_equation_residual_L1'],f['mixed_source_change_inf'])

    def test_all_natural_scenarios_keep_280_old_value_instead_of_hard_cut(self):
        for stop in (1,29,30,31,60,80):
            with self.subTest(stop=stop):
                state = n.prescribed_states(stop,stop)
                self.assertEqual(state['cell'],state['old'])
                self.assertEqual(state['old'][279],state['new'][279])
                e,f,_ = n.group_oracle(279,state,1 if stop == 1 else 279)
                self.assertEqual(e['source_change_inf'],0.)
                self.assertEqual(e['residual_inf'],f['mixed_equation_residual_inf'])
                self.assertEqual(e['residual_L1'],f['mixed_equation_residual_L1'])
        self.assertEqual(n.prescribed_states(30,30)['new'][279],2.)

    def test_physical_projection_has_expected_rounding_instead_of_direct_value(self):
        state = n.prescribed_states(10)
        differences = [i for i in range(280,370) if n.bits(state['cell'][i]) != n.bits(state['new'][i])]
        self.assertTrue(differences)
        for i in differences:
            value = 0.
            for _ in range(32): value += state['cell'][i]/32.
            self.assertEqual(n.bits(value),n.bits(state['new'][i]))
        self.assertEqual(state['rows'][:1],n.prescribed_states(1)['rows'])

    def test_frozen_prefix_preserves_current_equations_but_not_current_solve_fields(self):
        state = n.prescribed_states(80)
        e,f,_ = n.group_oracle(100,state,279)
        self.assertEqual(e['residual_inf'],0.)
        self.assertEqual(f['mixed_equation_residual_inf'],0.)
        self.assertEqual(f['dual_residual_identity_gap_inf'],0.)
        for key in ('actual_solve_defect_inf','rhs_assembly_gap_inf','identity_gap_inf'):
            self.assertEqual(e[key],-1.)
        for key in ('actual_solve_defect_inf','mixed_assembly_gap_inf','mixed_identity_gap_inf',
                    'physical_assembly_gap_inf','projection_order_gap_inf','mixed_assembly_gap_L1'):
            self.assertEqual(f[key],-1.)

    def test_all_group_oracle_checks_and_three_block_reductions(self):
        state = n.prescribed_states(80)
        snapshot = synthetic_snapshot(state)
        calls = []
        result = n.validate_snapshot(snapshot,state,279,check=lambda:calls.append(1))
        self.assertEqual((result['groups_checked'],result['blocks_checked']),(370,3))
        self.assertGreater(result['numeric_fields_checked'],12000)
        self.assertGreater(len(calls),1000)
        self.assertTrue(result['all_group_fields_bit_equal'])

    def test_direct_residual_scale_sentinel_and_block_mutations_are_rejected(self):
        state = n.prescribed_states(1,1)
        snapshot = synthetic_snapshot(state,1)
        cases = [('forward_groups',278,k) for k in recipe.NEW_REAL_FIELDS]
        cases += [('equation_groups',278,'residual_inf'),('equation_groups',0,'initial_cold_rhs_scale'),
                  ('equation_blocks',0,'residual_argmax_group'),('forward_blocks',2,'mixed_equation_residual_L1')]
        for family,index,key in cases:
            altered = copy.deepcopy(snapshot); altered[family][index][key] += 1
            with self.subTest(family=family,key=key),self.assertRaises(RuntimeError):
                n.validate_snapshot(altered,state,1)

    def test_invalid_recurrence_oracle_ranges_rejected(self):
        for count,stop in ((0,0),(81,0),(True,0),(1,-1),(1,81),(1,False)):
            with self.subTest(count=count,stop=stop),self.assertRaises(RuntimeError):
                n.prescribed_states(count,stop)
        state = n.prescribed_states(1)
        for g,first in ((0,1),(371,1),(1,280)):
            with self.assertRaises(RuntimeError): n.group_oracle(g,state,first)


class HelperTests(unittest.TestCase):
    def test_signed_helper_positive_exact_bits_and_two_rejection_statuses(self):
        calls = []
        result = n.validate_helper(SimpleNamespace(returncode=0,stdout=helper_stdout()),check=lambda:calls.append(1))
        self.assertEqual((result['rows'],result['rejections']),(8,2))
        self.assertEqual(result['stdout_sha256'],n.sha(helper_stdout().encode()))
        self.assertTrue(result['direct_signed_bits_verified'])
        self.assertTrue(result['nonfinite_result_rejected'])
        self.assertFalse(result['native_transport_equivalence_verified'])
        self.assertEqual(len(calls),10)

    def test_helper_rejects_failed_exit_wrong_sign_missing_duplicate_extra_and_nonfinite_status(self):
        text = helper_stdout()
        variants = (text.replace('original_bits=BFF','original_bits=3FF',1),
            text.replace('mixed_bits=3FF','mixed_bits=000',1),
            '\n'.join(text.splitlines()[1:])+'\n',text+text.splitlines()[0]+'\n',
            text.replace('case=9 info=1','case=9 info=0'),
            text.replace('case=10 info=2','case=10 info=1'),text.replace('case=8','case=7'))
        for value in variants:
            with self.assertRaises(RuntimeError): n.validate_helper(SimpleNamespace(returncode=0,stdout=value))
        with self.assertRaises(RuntimeError): n.validate_helper(SimpleNamespace(returncode=17,stdout=text))


class EvidenceTests(unittest.TestCase):
    def test_original_comparison_preserves_line_endings_and_ignores_only_other_streams(self):
        text = ('noise\nSPOT_EQUATION_V1 event=BEGIN x=1\r\n'
                'SPOT_INNER_GATE_V1 event=GATE\nSPOT_TERMINAL_V1 event=BEGIN\n'
                'SPOT_PREFIX_FORWARD_V1 event=STAGE x=2\n')
        actual = n.original_bytes(text)
        self.assertEqual(actual,b'SPOT_EQUATION_V1 event=BEGIN x=1\r\nSPOT_PREFIX_FORWARD_V1 event=STAGE x=2\n')
        self.assertNotEqual(actual,n.original_bytes(text.replace('\r\n','\n')))

    def test_prescribed_case_names_and_exact_thirty_command_contract(self):
        self.assertEqual(n.CASES,(('parent','cap',60,'cap'),('terminal','cap',80,'cap'),
            ('terminal','natural1',1,'natural_inner'),('terminal','natural29',29,'natural_inner'),
            ('terminal','natural30',30,'natural_inner'),('terminal','natural31',31,'natural_inner'),
            ('terminal','natural60',60,'natural_inner'),('terminal','natural80',80,'natural_inner'),
            ('terminal','missing-capture31',30,'refusal')))
        commands = n.expected_commands('/charged/work','/bound/gfortran')
        self.assertEqual(len(commands),30)
        self.assertEqual([c['kind'] for c in commands],['compiler']*20+['fixture']*10)
        self.assertEqual([c['returncode'] for c in commands],[0]*28+[17,0])
        self.assertEqual(commands[18]['argv'][:-1],commands[19]['argv'][:-1])
        self.assertIn('/charged/work/disabled_diagnostic.f90',commands[18]['argv'])
        self.assertEqual(commands[-1]['argv'],['/charged/work/terminal/terminal_row_fixture'])
        self.assertEqual(len(set(n.CHECKS)),len(n.CHECKS))

    def test_real_stdout_physical_bits_must_match_before_reader(self):
        state = n.prescribed_states(1,1)
        text = physical_stdout(state).replace('3FF0000000000000','3FE0000000000000',1)
        with self.assertRaisesRegex(RuntimeError,'prescribed physical'):
            n.validate_case('terminal','natural1',1,'natural_inner',SimpleNamespace(returncode=0,stdout=text))
        with self.assertRaises(RuntimeError):
            n.validate_case('terminal','unknown',1,'natural_inner',SimpleNamespace(returncode=0,stdout=text))

    def test_reader_boundary_pairs_and_primary_exception_survive_after_refusal(self):
        order = []
        def boundary(tag,scenario,phase):
            order.append((tag,scenario,phase))
            if phase == 'after': raise RuntimeError('late boundary')
        primary = ValueError('first protocol error')
        with mock.patch.object(n,'validate_case',side_effect=primary):
            with self.assertRaises(ValueError) as raised:
                n.validate_case_bounded('terminal','cap',80,'cap',None,read_check=lambda:None,read_boundary=boundary)
        self.assertIs(raised.exception,primary)
        self.assertEqual(order,[('terminal','cap','before'),('terminal','cap','after')])
        self.assertIn('late boundary',' '.join(primary.__notes__))

    def test_reader_before_refusal_still_has_exact_matching_after(self):
        order = []
        def boundary(tag,scenario,phase):
            order.append(phase)
            if phase == 'before': raise RuntimeError('before')
        with mock.patch.object(n,'validate_case') as parse:
            with self.assertRaisesRegex(RuntimeError,'before'):
                n.validate_case_bounded('terminal','cap',80,'cap',None,read_check=lambda:None,read_boundary=boundary)
            parse.assert_not_called()
        self.assertEqual(order,['before','after'])

    def test_logical_work_limit_rejects_oversize_without_allocating_it(self):
        file = mock.Mock()
        file.is_symlink.return_value = False; file.is_file.return_value = True
        file.stat.return_value = SimpleNamespace(st_size=n.WORK_LIMIT)
        work = mock.Mock(); work.rglob.return_value = [file]
        self.assertEqual(n._work_size(work),n.WORK_LIMIT)
        file.stat.return_value = SimpleNamespace(st_size=n.WORK_LIMIT+1)
        with self.assertRaises(RuntimeError): n._work_size(work)
        file.stat.return_value = SimpleNamespace(st_size=1); file.is_symlink.return_value = True
        with self.assertRaises(RuntimeError): n._work_size(work)

    def test_mock_orchestration_executes_exact_contract_and_never_overwrites(self):
        invoked = []; registered = []; boundaries = []; writes = []
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as temp:
            work = Path(temp)
            bundle = {name:b'fixture\n' for name in (
                'ganlib.f90','manufactured.f90','equation_kernel.f90','terminal_row_driver.f90',
                'disabled_diagnostic.f90','parent_driver.f','parent_dispatch.f','parent_diagnostic.f90',
                'parent_kernel.f90','terminal_driver.f','terminal_dispatch.f','terminal_diagnostic.f90',
                'terminal_kernel.f90')}
            def run(argv,cwd,**kwargs):
                invoked.append(dict(argv=argv,cwd=str(cwd),kwargs=kwargs))
                if '-o' in argv:
                    output = Path(argv[argv.index('-o')+1])
                    with output.open('xb') as stream: stream.write(b'object')
                    return SimpleNamespace(returncode=0,stdout='')
                if len(argv) == 1: return SimpleNamespace(returncode=0,stdout=helper_stdout())
                return SimpleNamespace(returncode=17 if argv[-1] == 'missing-capture31' else 0,stdout='')
            def validate(tag,scenario,count,reason,result,*,check):
                return dict(tag=tag,scenario=scenario,returncode=result.returncode),list(range(count))
            proof = dict(all_source_rows_equal=True,all_generated_bytes_equal=True,
                         complete_FLU_object_equivalence_claimed=False,runtime_equivalence_claimed=False)
            with mock.patch.object(n,'source_states',return_value=({}, {}, {}, {}, proof)), \
                 mock.patch.object(n,'source_bundle',return_value=bundle), \
                 mock.patch.object(n,'validate_case',side_effect=validate):
                report = n.run_suite(run,lambda path,**kw:registered.append((str(path),kw)),
                    writes.append,work,compiler='/bound/gfortran',read_check=lambda:None,
                    read_boundary=lambda *args:boundaries.append(args))
            expected = n.expected_commands(work,'/bound/gfortran')
            self.assertEqual([(r['argv'],r['cwd']) for r in invoked],[(r['argv'],r['cwd']) for r in expected])
            self.assertEqual(len(report['commands']),20)
            self.assertEqual(len(report['cases']),9)
            self.assertEqual(boundaries,[(t,s,p) for t,s,_,_ in n.CASES for p in ('before','after')])
            self.assertEqual(report['tests']['executed'],list(n.CHECKS))
            self.assertEqual(report['tests']['count'],len(n.CHECKS))
            self.assertTrue(report['disabled_objects']['object_byte_equal'])
            self.assertEqual(len(registered),13)
            self.assertTrue(all(row[1] == {'role':'manufactured-terminal-fixture'} for row in registered))
            self.assertFalse(report['transport_started'])
            self.assertFalse(report['physics_qualified'])
            self.assertFalse(report['native_transport_equivalence_verified'])
            self.assertEqual(invoked[-2]['kwargs'],{'expected_success':False})
            self.assertEqual(invoked[-1]['kwargs'],{})
            with self.assertRaisesRegex(RuntimeError,'exclusive empty'):
                n.run_suite(run,lambda *a,**kw:None,lambda x:None,work,compiler='/bound/gfortran',
                    read_check=lambda:None,read_boundary=lambda *a:None)

    def test_written_generated_bytes_are_checked_before_registration_or_command(self):
        called = []; registered = []
        with tempfile.TemporaryDirectory(dir=WORK_DIRECTORY) as temp:
            with mock.patch.object(n,'source_states',return_value=({}, {}, {}, {}, {})), \
                 mock.patch.object(n,'source_bundle',return_value={'ganlib.f90':b'original\n'}), \
                 mock.patch.object(Path,'read_bytes',return_value=b'changed\n'):
                with self.assertRaisesRegex(RuntimeError,'declared generated bytes'):
                    n.run_suite(lambda *a,**kw:called.append(a),lambda *a,**kw:registered.append(a),
                        lambda size:None,Path(temp),compiler='/bound/gfortran',
                        read_check=lambda:None,read_boundary=lambda *a:None)
            self.assertEqual(called,[])
            self.assertEqual(registered,[])


if __name__ == '__main__':
    unittest.main()
