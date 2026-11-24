"""Pure source, inverse, topology and terminal-protocol tests; no native work."""
import contextlib
import copy
import io
import os
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import prefix_forward_terminal_recipe as recipe


class TerminalRecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent_manifest,cls.parent_changed,_=recipe.parent.source_plan(recipe.parent.ON)
        cls.manifest,cls.changed,cls.proof=recipe.source_plan(recipe.ON)
        cls.tools={name:'/tools/'+name for name in recipe.TOOLS}
        cls.build='/private/tmp/terminal-recipe-readonly-fixture'
        cls.flu=cls.changed[recipe.FLU].decode('ascii')
        cls.diag=cls.changed[recipe.DIAGNOSTIC].decode('ascii')
        cls.kernel=cls.changed[recipe.KERNEL].decode('ascii')

    def test_new_scope_is_source_only_and_never_inherits_execution_rights(self):
        self.assertEqual(self.manifest[recipe.FIELD]['protocol'],recipe.protocol(recipe.ON))
        self.assertEqual(self.manifest[recipe.PARENT_FIELD],self.parent_manifest[recipe.parent.FIELD])
        self.assertNotIn(recipe.parent.FIELD,self.manifest)
        for key in ('compilation_executed','initialization_executed','transport_executed',
                    'execution_admitted','physics_qualified','native_equivalence_verified',
                    'numeric_equivalence_claimed','real_inner_gate_witness_executed',
                    'terminal_snapshot_compiled','terminal_snapshot_executed','native_equivalence_claimed'):
            self.assertIs(recipe.QUALIFICATION[key],False,key)
        for value in (None,True,recipe.parent.ON,recipe.parent.parent.ON,'hold-prefix'):
            with self.subTest(value=value),self.assertRaises(RuntimeError):recipe.mode(value)

    def test_only_three_pinned_sources_change_and_no_native_source_is_added(self):
        self.assertEqual(set(self.proof),set(recipe.SELECTED))
        self.assertEqual(set(self.changed),set(self.parent_changed))
        self.assertEqual(len(self.manifest['sources']),1487)
        self.assertEqual(len({r['path'] for r in self.manifest['sources']}),1478)
        for name,raw in self.changed.items():
            if name in recipe.SELECTED:self.assertNotEqual(raw,self.parent_changed[name])
            else:self.assertEqual(raw,self.parent_changed[name],name)
        for before,after in zip(self.parent_manifest['sources'],self.manifest['sources']):
            if before['path'] not in recipe.SELECTED:self.assertEqual(before,after)
            else:
                raw=self.changed[after['path']]
                self.assertEqual((after['sha256'],after['size_bytes']),(recipe.sha_bytes(raw),len(raw)))

    def test_complete_inverse_proves_each_actual_parent_byte(self):
        for name in recipe.SELECTED:
            with self.subTest(name=name):
                self.assertEqual(recipe.reverse_terminal(name,self.changed[name]),self.parent_changed[name])
                self.assertEqual(recipe.derive_source(name,self.parent_changed[name]),
                                 (self.changed[name],self.proof[name]))
                self.assertTrue(self.proof[name]['inverse_exact_parent'])
                self.assertFalse(self.proof[name]['original_gate_expression_changed'])
                self.assertFalse(self.proof[name]['compilation_executed'])

    def test_drift_repeated_derivation_and_invalid_inverse_are_rejected(self):
        for name in recipe.SELECTED:
            for data in (self.parent_changed[name]+b'\n',self.changed[name]):
                with self.subTest(name=name),self.assertRaises(RuntimeError):recipe.derive_source(name,data)
            with self.assertRaises(RuntimeError):recipe.reverse_terminal(name,self.changed[name]+b'\n')
        for name,old,new in ((recipe.FLU,b'DBLE(EPSINR)',b'5.0D-8'),
                             (recipe.DIAGNOSTIC,b'jt==80',b'jt==81'),
                             (recipe.KERNEL,b'mixed=q+smix-dx',b'mixed=abs(q)+abs(smix)-abs(dx)')):
            with self.subTest(name=name),self.assertRaises(RuntimeError):
                recipe.reverse_terminal(name,self.changed[name].replace(old,new))

    def test_original_solver_math_and_actual_branch_are_not_replaced(self):
        old=self.parent_changed[recipe.FLU].decode('ascii')
        for expression in ('GINN=GINN/FINN','EINN=MAX(EINN,GINN)','IF(EINN.LT.EPSINR) THEN',
                           'FINN=MAX(FINN,ABS(FLUX(IND,IG,7)))',
                           'GINN=MAX(GINN,ABS(FLUX(IND,IG,6)-FLUX(IND,IG,7)))','EINN,DBLE(EPSINR)'):
            self.assertEqual(self.flu.count(expression),old.count(expression),expression)
        self.assertIn('passed.eqv.(einn<epsilon)',self.diag)
        self.assertIn('state==merge(1,0,passed)',self.diag)
        self.assertNotIn('5.0d-8',self.diag.lower())
        self.assertIn('(IT.GE.2)) THEN',self.flu)

    def test_all_active_dispatch_freeze_lifecycle_bounds_cover_eighty(self):
        for block in (recipe.parent.parent.s.ENTRY_CAP,recipe.parent.parent.s.DISPATCH_ASSERT,
                      recipe.parent.parent.s.FREEZE_IF_NEW):
            self.assertIn(block.replace('30','80'),self.flu)
            self.assertNotIn(block.replace('30','60'),self.flu)
        self.assertEqual(self.kernel.count('jt>80'),2)
        self.assertNotIn('jt>60',self.kernel)
        for text in ('it/=1.or.jt<1.or.jt>80','if(it>1.or.jt>80) then',
                     'jt>=1.and.jt<=80','maxinr>=80','if(jt==80.and..not.passed)',
                     "(reason=='cap'.and.jt==80",'merge(1,0,jt==80)'):
            self.assertIn(text,self.diag)

    def test_snapshot_is_once_after_actual_gate_and_before_both_stop_reasons(self):
        start=self.diag.index('  subroutine inner_gate_stop(')
        stop=self.diag[start:self.diag.index('  end subroutine',start)]
        self.assertEqual(stop.count('call terminal_snapshot(it,jt)'),1)
        self.assertLess(stop.index('call terminal_snapshot'),stop.index('event=STOP'))
        self.assertLess(stop.index('inner gate terminal must follow original branch'),stop.index('call terminal_snapshot'))
        self.assertIn('terminal_sequence==0',recipe.TERMINAL_ROUTINES)
        self.assertIn('terminal_active=.false.; terminal_done=.true.',recipe.TERMINAL_ROUTINES)
        self.assertIn(recipe.parent.NEW_NATURAL,self.diag)
        gate=self.diag.index('    call gate_emit(line)\n    if(jt==80')
        cap=self.diag.index("call inner_gate_stop(it,jt,'cap')",gate)
        self.assertLess(gate,cap)
        self.assertIn('begin_count==jt.and.end_count==jt',recipe.TERMINAL_ROUTINES)

    def test_terminal_record_order_and_global_sequence_are_explicit(self):
        body=recipe.TERMINAL_ROUTINES
        self.assertLess(body.index('event=BEGIN'),body.index('call full_equation_snapshot()'))
        self.assertLess(body.index('call full_equation_snapshot()'),body.index('event=END'))
        self.assertIn('terminal_sequence==TERMINAL_EVENTS-1',body)
        self.assertIn("' records=',TERMINAL_EVENTS,' scientific_admitted=',0",body)
        full=self.diag[self.diag.index('  subroutine full_equation_snapshot()'):]
        full=full[:full.index('  end subroutine')]
        self.assertLess(full.index('      call emit(line)'),full.index('        call forward_group_line'))
        self.assertLess(full.index('call forward_group_line'),full.index('    lo=[1,1,279]; hi=[NG,278,NG]'))
        self.assertLess(full.rindex('      call emit(line)'),full.index('        call forward_block_line'))
        self.assertEqual(1+370*2+3*2+1,748)
        self.assertIn("' active_from=',start_group",body)

    def test_terminal_routing_precedes_old_post30_silence_without_changing_old_counters(self):
        for name,family in (('emit','EQUATION'),('forward_emit','FORWARD')):
            start=self.diag.index('  subroutine '+name+'(line)')
            routine=self.diag[start:self.diag.index('  end subroutine',start)]
            self.assertLess(routine.index('if(terminal_active)'),routine.index('if(current_jt>30) return'))
            self.assertIn("call terminal_route(line,'"+family+"')\n      return",routine)
        self.assertNotIn('sequence=sequence+',recipe.TERMINAL_ROUTINES)
        self.assertNotIn('pf_sequence=',recipe.TERMINAL_ROUTINES)
        self.assertIn("' seq=',terminal_sequence+1,trim(line(it_at:))",recipe.TERMINAL_ROUTINES)

    def test_old_checkpoints_window_and_ordinary_forward_format_are_retained(self):
        checkpoint='if(current_it==1.and.any(current_jt==[1,10,20,30])) call full_equation_snapshot()'
        self.assertEqual(self.diag.count(checkpoint),1)
        self.assertEqual(self.diag.count('if(current_jt>30) return'),2)
        for marker in ('SPOT_EQUATION_V1 event=WINDOW_END','SPOT_PREFIX_FORWARD_V1 event=WINDOW_END'):
            self.assertIn(marker,self.diag)
        for kind in ('group','block'):
            before,after=recipe._forward_routine(kind)
            original=before[before.index('    write(line,'):]
            self.assertTrue(after.endswith(original))
            self.assertIn(after,self.diag)
        self.assertIn('if(current_jt==1.and..not.terminal_active) initial_scale(g)=cold_rhs_inf(g)',self.diag)

    def test_original_dual_kernel_is_byte_identical_and_new_direct_rows_are_separate(self):
        original=self.parent_changed[recipe.KERNEL].decode('ascii')
        start=original.index('  pure subroutine PF_DUAL_ROW(')
        old=original[start:original.index('  end subroutine',start)+len('  end subroutine')]
        self.assertIn(old,self.kernel)
        self.assertIn('mixed=q+smix-dx',recipe.KERNEL_ROUTINE)
        self.assertIn('identity=(q+snew-dx)-mixed-(snew-smix)',recipe.KERNEL_ROUTINE)
        self.assertNotIn('maxval',recipe.KERNEL_ROUTINE)
        self.assertNotIn('sum(',recipe.KERNEL_ROUTINE)
        self.assertIn('if(.not.all(ieee_is_finite([q,snew,smix,dx]))) return',recipe.KERNEL_ROUTINE)
        self.assertIn('if(.not.all(ieee_is_finite([mixed,identity]))) return',recipe.KERNEL_ROUTINE)

    def test_terminal_arithmetic_is_inside_row_loop_and_flag_only(self):
        self.assertEqual(self.diag.count('call PF_TERMINAL_ROW'),1)
        self.assertIn(recipe.ROW_ACCUMULATION,self.diag)
        self.assertTrue(recipe.ROW_ACCUMULATION.startswith('            if(terminal_active) then'))
        self.assertIn('qr,snr,pf_row(10),dx(n,1,z)',recipe.ROW_ACCUMULATION)
        for expression in ('pf_stats(13,g)=max(pf_stats(13,g),abs(pf_mixed))',
                           'pf_stats(14,g)=pf_stats(14,g)+abs(pf_mixed)',
                           'pf_stats(15,g)=max(pf_stats(15,g),abs(pf_dual))'):
            self.assertIn(expression,recipe.ROW_ACCUMULATION)
        self.assertIn('if(terminal_active) pf_v(14)=sum(pf_stats(14,slo:shi))',self.diag)
        self.assertIn('pf_v=maxval(pf_stats(:,slo:shi),dim=2)',self.diag)

    def test_signed_row_examples_show_why_subtracting_norms_is_invalid(self):
        # This is a mathematical contract example, not a claim that Fortran
        # has been compiled or its numerical equivalence has been verified.
        q=[0.,0.];new=[10.,-4.];mixed=[1.,3.];dx=[2.,-1.]
        ro=[q[i]+new[i]-dx[i] for i in range(2)]
        rm=[q[i]+mixed[i]-dx[i] for i in range(2)]
        change=[new[i]-mixed[i] for i in range(2)]
        self.assertEqual([ro[i]-rm[i]-change[i] for i in range(2)],[0.,0.])
        self.assertEqual(max(map(abs,rm)),4.)
        self.assertEqual(sum(map(abs,rm)),5.)
        self.assertNotEqual(max(map(abs,ro))-max(map(abs,change)),max(map(abs,rm)))
        self.assertNotEqual(sum(map(abs,ro))-sum(map(abs,change)),sum(map(abs,rm)))

    def test_frozen_group_current_E_stays_missing_but_both_residuals_are_current(self):
        self.assertIn('if(.not.seen(g)) stats(4:6,g)=-1.0d0',self.diag)
        self.assertIn('if(.not.seen(g)) pf_stats([1,2,4,5,8,9,12],g)=-1.0d0',self.diag)
        self.assertNotIn('13,14,15],g)=-1',self.diag)
        for field in recipe.NEW_REAL_FIELDS:
            self.assertEqual(self.diag.count("' "+field+"='"),2)
        self.assertIn('pf_stats(15,NG),pf_v(15)',self.diag)

    def test_all_four_streams_share_original_byte_event_limits(self):
        p=recipe.protocol(recipe.ON)
        self.assertEqual(p['scalar_event_cap'],84)
        self.assertEqual(p['scalar_byte_cap'],128*1024)
        self.assertEqual(p['combined_event_cap'],4096)
        self.assertEqual(p['combined_byte_cap'],4*1024*1024)
        self.assertEqual(p['maximum_complete_event_count'],3967)
        self.assertIn('GATE_MAX_BYTES=128*1024,GATE_MAX_EVENTS=84',self.diag)
        self.assertEqual(self.diag.count('sequence+pf_sequence+gate_sequence+terminal_sequence>=MAX_EVENTS-1'),2)
        self.assertEqual(self.diag.count('sequence+pf_sequence+gate_sequence+terminal_sequence<MAX_EVENTS-1.and.'),2)
        self.assertEqual(self.diag.count('byte_count+pf_bytes+gate_bytes+terminal_bytes+len_trim(line)+1+512<=MAX_BYTES'),2)
        self.assertEqual(self.diag.count('byte_count+pf_bytes+gate_bytes+terminal_bytes+len_trim(line)+1+256'),2)

    def test_protocol_integer_fields_and_forward_extensions_match_source(self):
        p=recipe.protocol(recipe.ON)
        self.assertEqual(p['begin_fields'],list(recipe.BEGIN_FIELDS))
        self.assertEqual(p['end_fields'],list(recipe.END_FIELDS))
        self.assertEqual(p['events'],list(recipe.EVENTS))
        self.assertEqual(p['forward_added_real_fields'],list(recipe.NEW_REAL_FIELDS))
        for field in set(recipe.BEGIN_FIELDS+recipe.END_FIELDS)-{'event'}:
            self.assertIn("' "+field+"='",recipe.TERMINAL_ROUTINES)
        self.assertIn('old_EARLY_NATURAL_END',p['early_natural_order'])

    def test_new_fixed_and_free_form_text_has_bounded_compiler_width(self):
        for _,after in recipe.replacements(recipe.FLU):
            self.assertTrue(all(len(line)<=72 for line in after.splitlines()))
        for text in (recipe.TERMINAL_STATE,recipe.TERMINAL_ROUTINES,recipe.KERNEL_ROUTINE,recipe.ROW_ACCUMULATION):
            for line in text.splitlines():self.assertLessEqual(len(line),132,line)
        for kind in ('group','block'):
            _,after=recipe._forward_routine(kind)
            self.assertTrue(all(len(line)<=132 for line in after.splitlines()))

    def test_real_dependency_graph_and_all_jobs_remain_parent_equivalent(self):
        value=recipe.plan(self.tools,self.build,self.tools['python'],recipe.ON)
        old=recipe.parent.plan(self.tools,self.build,self.tools['python'],recipe.parent.ON)
        for key in ('topology','metadata_jobs','compilation_jobs','runtime_steps','command_counts','gc_policy'):
            self.assertEqual(value[key],old[key],key)
        self.assertNotEqual(value['source_manifest_sha256'],old['source_manifest_sha256'])
        self.assertEqual(value['source_manifest_sha256'],recipe.sha_bytes(recipe.canonical(self.manifest)))
        self.assertEqual(value['command_counts']['complete_range'],[110,117])
        self.assertEqual(value['command_counts']['actual_executed'],0)
        for field in ('execution_admitted','compilation_executed','transport_started','resource_admitted','identity_binding_created'):
            self.assertIs(value[field],False)
        self.assertEqual(value['limits']['rss_bytes'],512*2**20)
        self.assertEqual(value['limits']['host_seconds'],300)
        self.assertEqual(value['limits']['future_transport_wall_cpu_seconds'],20)
        self.assertEqual(value['limits']['threads'],1)

    def test_topology_rejects_forged_protocol_proof_parent_and_real_bytes(self):
        changes=(lambda m:m.update(prefix_forward_gate_derivation=m[recipe.PARENT_FIELD]),
                 lambda m:m[recipe.FIELD]['protocol'].update(terminal_event_count=747),
                 lambda m:m[recipe.FIELD]['qualification'].update(execution_admitted=True),
                 lambda m:m[recipe.FIELD]['proof'].pop(recipe.KERNEL),
                 lambda m:m[recipe.FIELD]['proof'][recipe.FLU].update(inverse_exact_parent=False),
                 lambda m:m[recipe.PARENT_FIELD]['protocol'].update(enabled=False),
                 lambda m:m[recipe.FIELD]['builder'].update(sha256='0'*64))
        for change in changes:
            manifest=copy.deepcopy(self.manifest);change(manifest)
            with self.subTest(change=change),self.assertRaises(RuntimeError):recipe.topology(manifest,self.changed,recipe.ON)
        for name in recipe.SELECTED:
            changed=dict(self.changed);changed[name]+=b'\n'
            with self.subTest(name=name),self.assertRaises(RuntimeError):recipe.topology(self.manifest,changed,recipe.ON)
            manifest=copy.deepcopy(self.manifest)
            next(r for r in manifest['sources'] if r['path']==name)['size_bytes']+=1
            with self.assertRaises(RuntimeError):recipe.topology(manifest,self.changed,recipe.ON)

    def test_disabled_full_source_bytes_and_selected_rows_are_exact_parent_disabled(self):
        manifest,changed,proof=recipe.source_plan('disabled')
        old_manifest,old_changed,_=recipe.parent.source_plan('disabled')
        self.assertEqual(changed,old_changed)
        self.assertEqual(manifest['sources'],old_manifest['sources'])
        self.assertEqual(manifest['summary'],old_manifest['summary'])
        self.assertEqual(proof,{})
        self.assertFalse(manifest[recipe.FIELD]['protocol']['enabled'])
        self.assertFalse(any(b'PF_TERMINAL_ROW' in value or b'SPOT_TERMINAL_V1' in value for value in changed.values()))
        recipe.topology(manifest,changed,'disabled')

    def test_explicit_tools_and_build_paths_are_checked_without_execution(self):
        for tools,build,python in ((self.tools,'../relative',self.tools['python']),
                                  (self.tools,self.build,'/wrong-python'),
                                  (dict(self.tools,fc='gfortran'),self.build,self.tools['python'])):
            with self.assertRaises(RuntimeError):recipe.plan(tools,build,python,recipe.ON)

    def test_source_plan_and_job_plan_do_not_write_export_or_launch(self):
        old=io.open
        def readonly(path,mode='r',*args,**kwargs):
            self.assertFalse(any(flag in mode for flag in 'wax+'))
            return old(path,mode,*args,**kwargs)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(io,'open',side_effect=readonly))
            for obj,name in ((subprocess,'Popen'),(subprocess,'run'),(os,'system'),(os,'execve'),
                             (Path,'mkdir'),(Path,'write_text'),(Path,'write_bytes')):
                stack.enter_context(mock.patch.object(obj,name,side_effect=AssertionError('pure terminal recipe')))
            value=recipe.plan(self.tools,self.build,self.tools['python'],recipe.ON)
            self.assertEqual(value['status'],recipe.STATUS)


if __name__=='__main__':unittest.main()
