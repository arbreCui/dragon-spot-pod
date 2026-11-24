"""Small in-memory terminal records; no files, compiler, child or transport."""
import copy
import hashlib
import io
import math
import unittest
from unittest.mock import patch

import a1b2a3_terminal_readback as rb
import test_a1b2a3_gate_readback as gate_fixture
import test_a1b2a3_prefix_forward_readback as fixture


def terminal_groups(jt, active=279):
    originals = []; forwards = []
    for g in range(1, 371):
        solved = g >= active; first = jt == 1 and g <= 278
        residual = 1e-6 if solved else 1e-12
        mixed = residual if first or not solved else 1e-8
        change = residual-mixed
        r = fixture.fixture.group(g, 1 if jt == 1 else 30)
        r.update(jt=jt, solved_this_sweep=int(solved),capture_it=1,capture_jt=jt if solved else 1,
            residual_inf=residual,residual_L1=residual*1536,current_defect_inf=mixed,
            source_change_inf=change,source_change_L1=change*1536,
            prefix_to_loop_change_inf=0.,prefix_to_loop_change_L1=0.,
            old_source_inf=1.,new_source_inf=1.+change,prefix_old_inf=1.,prefix_new_inf=1.,
            initial_scaled_residual=residual/2.,expanded_scaled_residual=residual/4.,
            actual_solve_defect_inf=mixed if solved else -1.,rhs_assembly_gap_inf=0. if solved else -1.,
            identity_gap_inf=0. if solved else -1.)
        f = dict(event='FORWARD_GROUP',seq=0,it=1,jt=jt,group=g,
            solved_this_sweep=int(solved),first_forward=int(first),rows=1536,
            reference='first_prefix_new_other_old',old_assembly_gate=0)
        f.update({key:0. for key in rb.old.METRICS})
        f.update(actual_solve_defect_inf=r['actual_solve_defect_inf'],
            mixed_assembly_gap_inf=0.,mixed_identity_gap_inf=0.,
            old_assembly_descriptive_inf=r['rhs_assembly_gap_inf'],
            original_residual_inf=residual,original_residual_L1=residual*1536,
            synchronous_source_change_inf=change,mixed_source_change_inf=change,
            mixed_source_inf=r['new_source_inf' if first else 'old_source_inf'],
            mixed_equation_residual_inf=mixed,mixed_equation_residual_L1=mixed*1536,
            dual_residual_identity_gap_inf=0.)
        if not solved: f.update({key:-1. for key in rb.old.SENTINELS})
        r['event'] = 'EQUATION_GROUP'; originals.append(r); forwards.append(f)
    return originals, forwards


def terminal_rows(jt, active=279, groups=None):
    originals, forwards = terminal_groups(jt,active) if groups is None else copy.deepcopy(groups)
    rows = [dict(event='BEGIN',seq=1,it=1,jt=jt,active_from=active,groups=370,blocks=3)]
    for r,f in zip(originals,forwards): rows.extend((r,f))
    for lo,hi in rb.eq.BLOCKS:
        subset=originals[lo-1:hi]; paired=forwards[lo-1:hi]
        solved=sum(r['solved_this_sweep'] for r in subset)
        r=dict(event='EQUATION_BLOCK',seq=0,it=1,jt=jt,first=lo,last=hi,groups=hi-lo+1,
            solved=solved,frozen=hi-lo+1-solved,
            zero_initial_scales=sum(x['initial_cold_rhs_scale']==0 for x in subset),
            zero_expanded_scale_nonzero_residual=sum(x['zero_expanded_scale_nonzero_residual'] for x in subset))
        r.update({key:max(x[key] for x in subset) for key in rb.eq.MAX_FIELDS})
        r.update({key:math.fsum(x[key] for x in subset) for key in rb.eq.SUM_FIELDS})
        r.update({key:max(subset,key=lambda x:x[metric])['group'] for key,metric in rb.eq.ARGMAX_FIELDS.items()})
        r['initial_scaled_residual']=rb.eq.ratio(r['residual_inf'],r['initial_cold_rhs_scale'])
        f=dict(event='FORWARD_BLOCK',seq=0,it=1,jt=jt,first=lo,last=hi,groups=hi-lo+1,
            solved=solved,rows=1536*(hi-lo+1),reference='first_prefix_new_other_old',old_assembly_gate=0)
        f.update({key:max(x[key] for x in paired) for key in rb.old.INF_FIELDS+rb.EXTRA_INF})
        f.update({key:math.fsum(x[key] for x in paired if key!='mixed_assembly_gap_L1' or x['solved_this_sweep'])
            for key in rb.old.SUM_FIELDS+rb.EXTRA_SUM})
        rows.extend((r,f))
    rows.append(dict(event='END',seq=748,it=1,jt=jt,groups=370,blocks=3,records=748,scientific_admitted=0))
    for seq,row in enumerate(rows,1): row['seq']=seq
    return [(rb.PREFIX,row) for row in rows]


def records(last=80, passed=False, *, paired=None, terminal=None):
    rows=gate_fixture.records(last,passed=passed,paired=paired)
    rows[-1][1]['window_complete']=int(last==rb.LAST)
    active=1 if last==1 else 279
    if terminal is None and last in rb.eq.TARGETS:
        originals=[copy.deepcopy(r) for p,r in rows if p==rb.eq.PREFIX and r['event']=='GROUP' and r['jt']==last]
        forwards=[copy.deepcopy(r) for p,r in rows if p==rb.old.PREFIX and r['event']=='GROUP' and r['jt']==last]
        for r,f in zip(originals,forwards):
            r['event']='EQUATION_GROUP';f['event']='FORWARD_GROUP'
            mixed=r['residual_inf'] if f['first_forward'] or not r['solved_this_sweep'] else 0.
            f.update(mixed_equation_residual_inf=mixed,mixed_equation_residual_L1=mixed*1536,
                dual_residual_identity_gap_inf=0.)
        terminal=terminal_rows(last,active,(originals,forwards))
    return rows[:-1]+(terminal_rows(last,active) if terminal is None else terminal)+rows[-1:]


def find(rows,event,group=None,prefix=rb.PREFIX):
    return next(i for i,(p,r) in enumerate(rows) if p==prefix and r['event']==event and
        (group is None or r.get('group')==group))


class TerminalReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paired=fixture.forward_records()
        cls.rows=records(paired=cls.paired)
        cls.raw=fixture.encode(cls.rows)

    def read(self,rows=None,**kwargs):
        return rb.read_stream(io.BytesIO(self.raw if rows is None else fixture.encode(rows)),**kwargs)

    def mutated(self,event,field,value,group=None,prefix=rb.PREFIX):
        rows=copy.deepcopy(self.rows); rows[find(rows,event,group,prefix)][1][field]=value
        return rows

    def test_cap80_complete_snapshot_keeps_three_independent_axes(self):
        got=self.read(); snap=got['terminal_snapshot']
        self.assertEqual(got['terminal_class'],'COMPLETE_CAP80_INNER_NOT_PASSED')
        self.assertTrue(got['original_window_complete'] and got['terminal_snapshot_complete'])
        self.assertTrue(got['terminal_witness_complete'] and got['observation_cap_reached'])
        self.assertEqual((got['completed_sweeps'],got['loop_group_solves']),(80,7360))
        self.assertFalse(got['actual_inner_passed'])
        self.assertEqual(len(snap['equation_groups']),370)
        self.assertEqual(len(snap['forward_groups']),370)
        self.assertEqual(len(snap['equation_blocks']),3)
        self.assertTrue(snap['engineering']['qualified'])
        self.assertEqual(snap['engineering']['frozen_groups_without_current_solve'],278)
        self.assertFalse(got['native_evidence_authenticated'])
        self.assertEqual(got['scientific_acceptance'],'INDETERMINATE')

    def test_natural_1_10_20_29_30_31_60_80_and_original_early_marker(self):
        for last in (1,10,20,29,30,31,60,80):
            with self.subTest(last=last):
                got=self.read(records(last,True,paired=self.paired))
                self.assertTrue(got['actual_inner_passed'] and got['finite_gate_pass'])
                self.assertEqual(got['terminal_class'],'NATIVE_AUTHENTICATION_REQUIRED')
                self.assertEqual(got['original_window_complete'],last>=30)
                self.assertEqual(got['observation_cap_reached'],last==80)
                self.assertEqual(got['stop']['reason'],'natural_inner')
                self.assertEqual(got['terminal_snapshot']['begin']['jt'],last)

    def test_old_window_and_gate60_do_not_gain_new_terminal_qualification(self):
        old=gate_fixture.records(paired=self.paired)
        # Old STOP belongs to the old protocol, not a valid new terminal result.
        with self.assertRaises(rb.Refusal): self.read(old)
        got=self.read(old[:-1],require_complete=False)
        self.assertTrue(got['original_window_complete'])
        self.assertFalse(got['terminal_snapshot_complete'] or got['terminal_witness_complete'])

    def test_snapshot_end_without_stop_and_gate_without_snapshot_stay_incomplete(self):
        end=find(self.rows,'END')
        begin=find(self.rows,'BEGIN')
        for rows in (self.rows[:end+1],self.rows[:begin]):
            with self.subTest(length=len(rows)):
                got=self.read(rows,require_complete=False)
                self.assertEqual(got['terminal_class'],'OBSERVATION_INCOMPLETE')
                self.assertFalse(got['terminal_witness_complete'])
        with self.assertRaises(rb.Refusal): self.read(self.rows[:end+1])

    def test_stop_cannot_precede_terminal_end_or_claim_science(self):
        rows=copy.deepcopy(self.rows); del rows[find(rows,'END')]
        with self.assertRaises(rb.Refusal): self.read(rows)
        for event,field,value in (('END','records',747),('END','scientific_admitted',1),
            ('BEGIN','groups',369),('BEGIN','blocks',2),('BEGIN','active_from',280)):
            with self.subTest(event=event,field=field),self.assertRaises(rb.Refusal):
                self.read(self.mutated(event,field,value))

    def test_missing_duplicate_reordered_or_cross_sweep_terminal_group(self):
        for action in ('delete','duplicate','swap','jt'):
            rows=copy.deepcopy(self.rows); i=find(rows,'EQUATION_GROUP',17)
            if action=='delete': del rows[i:i+2]
            elif action=='duplicate': rows[i:i]=copy.deepcopy(rows[i:i+2])
            elif action=='swap': rows[i:i+2],rows[i+2:i+4]=rows[i+2:i+4],rows[i:i+2]
            else: rows[i][1]['jt']=79
            seq=0
            for p,r in rows:
                if p==rb.PREFIX: seq+=1; r['seq']=seq
            with self.subTest(action=action),self.assertRaises(rb.Refusal): self.read(rows)

    def test_capture_stamps_frozen_witnesses_and_initial_scale_bits(self):
        for event,field,value,g in (('EQUATION_GROUP','capture_jt',79,279),
            ('EQUATION_GROUP','capture_jt',80,1),('EQUATION_GROUP','solved_this_sweep',0,279),
            ('EQUATION_GROUP','actual_solve_defect_inf',0.,1),
            ('FORWARD_GROUP','mixed_assembly_gap_inf',0.,1),
            ('EQUATION_GROUP','initial_cold_rhs_scale',math.nextafter(2.,3.),279)):
            with self.subTest(field=field,g=g),self.assertRaises(rb.Refusal):
                self.read(self.mutated(event,field,value,g))

    def test_each_new_forward_field_is_aggregated_and_finite(self):
        for key in rb.EXTRA:
            with self.subTest(field=key),self.assertRaises(rb.Refusal):
                self.read(self.mutated('FORWARD_BLOCK',key,1000.))
            for bad in (-1.,float('nan'),float('inf')):
                with self.subTest(field=key,bad=bad),self.assertRaises(rb.Refusal):
                    self.read(self.mutated('FORWARD_GROUP',key,bad,279))

    def test_original_block_and_paired_forward_drift_refused(self):
        for event,field,value in (('EQUATION_BLOCK','residual_inf',1.),
            ('EQUATION_BLOCK','residual_argmax_group',370),('EQUATION_BLOCK','solved',370),
            ('FORWARD_GROUP','original_residual_inf',1.),('FORWARD_GROUP','first_forward',1),
            ('FORWARD_GROUP','mixed_source_inf',2.)):
            group=279 if event=='FORWARD_GROUP' else None
            with self.subTest(event=event,field=field),self.assertRaises(rb.Refusal):
                self.read(self.mutated(event,field,value,group))

    def test_gate80_strict_equality_and_range_failures(self):
        rows=copy.deepcopy(self.rows)
        row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
        row.update(einn=rb.gate.REQUESTED_EPS,max_group_relative_update=rb.gate.REQUESTED_EPS,
            update_inf=rb.gate.REQUESTED_EPS,whole_active_relative_update=rb.gate.REQUESTED_EPS)
        got=self.read(rows); self.assertFalse(got['actual_inner_passed'])
        for key,value in (('branch','pass'),('maxinr',80),('epsilon_actual',5e-8),
            ('loop_solved',91),('active_before',280),('jt',81),('state',1)):
            bad=copy.deepcopy(rows)
            next(r for p,r in bad if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)[key]=value
            with self.subTest(key=key),self.assertRaises(rb.Refusal): self.read(bad)

    def test_finite_whole_ratio_cannot_exceed_every_group_ratio(self):
        rows=copy.deepcopy(self.rows)
        row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
        row.update(einn=.0001,max_group_relative_update=.0001)
        with self.assertRaises(rb.Refusal):self.read(rows)

    def test_finite_norm_relation_uses_four_ulp_of_recomputed_ratio_once(self):
        for steps,allowed in ((4,True),(5,False)):
            rows=copy.deepcopy(self.rows)
            row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
            whole=1.
            for _ in range(steps):whole=math.nextafter(whole,math.inf)
            row.update(einn=1.,max_group_relative_update=1.,update_inf=whole,flux_inf=1.,
                whole_active_relative_update=whole)
            with self.subTest(steps=steps):
                if allowed:self.assertTrue(self.read(rows)['finite_gate_qualified'])
                else:
                    with self.assertRaises(rb.Refusal):self.read(rows)
        # A separately rounded reported whole ratio cannot create an eight-ulp gap.
        row['whole_active_relative_update']=math.nextafter(whole,-math.inf)
        with self.assertRaises(rb.Refusal):self.read(rows)

    def test_zero_flux_norm_cannot_claim_all_original_divisions_finite(self):
        rows=records(80,True,paired=self.paired)
        row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
        row.update(einn=0.,max_group_relative_update=0.,update_inf=0.,flux_inf=0.,whole_active_relative_update=0.)
        with self.assertRaises(rb.Refusal):self.read(rows)

    def test_zero_zero_hidden_by_native_max_never_finite_qualifies(self):
        rows=records(80,True,paired=self.paired)
        row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
        row.update(zero_zero=1,nonfinite_ratio=1)
        got=self.read(rows)
        self.assertTrue(got['actual_inner_passed'])
        self.assertFalse(got['finite_gate_qualified'] or got['finite_gate_pass'])
        self.assertEqual(got['terminal_class'],'NONFINITE_DIVISIONS_NOT_QUALIFIED')

    def test_nonzero_over_zero_and_nonfinite_aggregate_are_described(self):
        rows=copy.deepcopy(self.rows)
        row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
        row.update(zero_nonzero=1,nonfinite_ratio=1,nonfinite_einn=1,einn=-1.)
        got=self.read(rows);self.assertFalse(got['finite_gate_qualified'])
        row['zero_nonzero']=-1
        with self.assertRaises(rb.Refusal):self.read(rows)

    def test_individual_negative_counters_cannot_cancel_in_sum(self):
        for a,b in ((-1,1),(1,-1)):
            rows=copy.deepcopy(self.rows)
            row=next(r for p,r in rows if p==rb.gate.PREFIX and r['event']=='GATE' and r['jt']==80)
            row.update(zero_zero=a,zero_nonzero=b,nonfinite_ratio=0)
            with self.subTest(a=a,b=b),self.assertRaises(rb.Refusal):self.read(rows)

    def test_terminal_same_sweep_checkpoint_must_match_old_bits(self):
        rows=records(30,True,paired=self.paired)
        row=rows[find(rows,'EQUATION_GROUP',279)][1]
        row['residual_inf']=math.nextafter(row['residual_inf'],math.inf)
        with self.assertRaises(rb.Refusal):self.read(rows)

    def test_early_marker_missing_late_or_terminal_at_non_endpoint(self):
        rows=records(29,True,paired=self.paired)
        early=find(rows,'EARLY_NATURAL_END',prefix=rb.old.PREFIX)
        missing=rows[:early]+rows[early+1:]
        with self.assertRaises(rb.Refusal): self.read(missing)
        late=copy.deepcopy(rows); marker=late.pop(early); late.insert(find(late,'BEGIN')+1,marker)
        with self.assertRaises(rb.Refusal): self.read(late)
        with self.assertRaises(rb.Refusal): self.read(records(60,False,paired=self.paired))

    def test_unknown_duplicate_fields_and_protocol_versions(self):
        text=fixture.encode([self.rows[find(self.rows,'BEGIN')]]).decode().strip()
        for bad in (text+' groups=370',text+' extra=0',text.replace('SPOT_TERMINAL_V1','SPOT_TERMINAL_V2')):
            with self.subTest(bad=bad),self.assertRaises(rb.Refusal):rb.parse_record(bad)
        with self.assertRaises(rb.Refusal):
            rb.read_stream(io.BytesIO(b' SPOT_TERMINAL_V2 event=BEGIN\n'),require_complete=False)

    def test_raw_hash_eof_partial_and_post_stop_diagnostics(self):
        begin=find(self.rows,'BEGIN'); raw=fixture.encode(self.rows[:begin+2])[:-7]
        got=rb.read_stream(io.BytesIO(raw),require_complete=False)
        self.assertEqual(got['log_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertTrue(got['trailing_partial_line'])
        self.assertFalse(got['terminal_snapshot_complete'])
        self.assertEqual(bytes.fromhex(got['partial_terminal']['raw_hex']),raw.splitlines()[-1])
        for tail in (b'SPOT_TERMINAL_V1 event=BEGIN',fixture.encode([self.rows[begin]])):
            with self.subTest(tail=tail[:40]),self.assertRaises(rb.Refusal):
                rb.read_stream(io.BytesIO(self.raw+tail),require_complete=False)
        with self.assertRaises(rb.Refusal):
            rb.read_stream(io.BytesIO(raw+b'\nSPOT_TERMINAL_V1 event=END\n'),require_complete=False)

    def test_missing_last_newline_does_not_invent_stop_and_empty_is_partial(self):
        got=rb.read_stream(io.BytesIO(self.raw[:-1]),require_complete=False)
        self.assertTrue(got['terminal_snapshot_complete'])
        self.assertFalse(got['terminal_witness_complete'])
        empty=rb.read_stream(io.BytesIO(b''),require_complete=False)
        self.assertEqual(empty['completed_sweeps'],0)
        self.assertIsNone(empty['actual_branch_observed'])

    def test_callback_and_bounded_event_budget_and_no_process_access(self):
        calls=[]
        with patch('subprocess.Popen',side_effect=AssertionError('no process')),\
             patch('builtins.open',side_effect=AssertionError('no files')):
            got=self.read(check=lambda:calls.append(1))
        self.assertGreater(len(calls),got['diagnostic_events'])
        self.assertLessEqual(got['diagnostic_events'],rb.eq.MAX_EVENTS)
        self.assertEqual(got['diagnostic_events'],3138+81+748)
        self.assertLessEqual(got['terminal_bytes'],rb.MAX_STREAM_BYTES)
        self.assertLessEqual(got['diagnostic_bytes'],rb.eq.MAX_STREAM_BYTES)
        with patch.object(rb,'MAX_STREAM_BYTES',10),self.assertRaises(rb.Refusal):self.read()

    def test_producer_protocol_matches_exact_terminal_fields_and_bounds(self):
        import prefix_forward_terminal_recipe as recipe
        policy=recipe.protocol(recipe.ON)
        self.assertEqual(set(policy['begin_fields']),rb.FIELDS['BEGIN'])
        self.assertEqual(set(policy['end_fields']),rb.FIELDS['END'])
        self.assertEqual(set(policy['events']),set(rb.FIELDS))
        self.assertEqual(set(policy['forward_added_real_fields']),rb.EXTRA)
        self.assertEqual(policy['terminal_event_count'],rb.TERMINAL_EVENTS)
        self.assertEqual(policy['active_window']['inner_last'],rb.LAST)
        self.assertEqual(policy['scalar_event_cap'],rb.MAX_GATE_EVENTS)
        self.assertEqual(policy['combined_byte_cap'],rb.MAX_STREAM_BYTES)
        self.assertEqual(policy['combined_event_cap'],rb.eq.MAX_EVENTS)


class TerminalEngineeringTests(unittest.TestCase):
    def groups(self):return terminal_groups(80)
    def screen(self,groups=None):return rb.terminal_screen(*(self.groups() if groups is None else groups))

    def test_zero_residual_with_nonzero_small_error_is_fixed_scale_only(self):
        rows,fw=self.groups();r,f=rows[278],fw[278]
        r.update(residual_inf=0.,residual_L1=0.,source_change_inf=0.,source_change_L1=0.,
            actual_solve_defect_inf=1e-12,initial_scaled_residual=0.)
        f.update(original_residual_inf=0.,original_residual_L1=0.,mixed_equation_residual_inf=0.,
            mixed_equation_residual_L1=0.,mixed_source_change_inf=0.,synchronous_source_change_inf=0.,
            actual_solve_defect_inf=1e-12)
        got=self.screen((rows,fw));one=got['group_screens'][278]
        self.assertTrue(got['qualified'] and one['current_error_fixed_scale_qualified'])
        self.assertFalse(one['residual_relative_error_qualified'])
        self.assertGreater(one['current_error_upper'],0)

    def test_small_residual_does_not_require_error_relative_to_residual(self):
        rows,fw=self.groups();r,f=rows[278],fw[278]
        r.update(residual_inf=1e-14,actual_solve_defect_inf=1e-12)
        f.update(original_residual_inf=1e-14,mixed_equation_residual_inf=1e-14,
            mixed_source_change_inf=0.,actual_solve_defect_inf=1e-12)
        one=self.screen((rows,fw))['group_screens'][278]
        self.assertTrue(one['residuals_fixed_scale_small'] and one['current_error_fixed_scale_qualified'])
        self.assertFalse(one['residual_relative_error_qualified'])

    def test_zero_fixed_scale_never_qualifies_and_has_no_floor(self):
        for residual in (0.,1e-12):
            rows,fw=self.groups();r,f=rows[278],fw[278]
            r.update(initial_cold_rhs_scale=0.,residual_inf=residual)
            f.update(original_residual_inf=residual,mixed_equation_residual_inf=residual,mixed_source_change_inf=0.)
            got=self.screen((rows,fw));one=got['group_screens'][278]
            self.assertFalse(got['qualified'] or one['positive_fixed_scale'])
            self.assertIsNone(one['original_fixed_scale']['value'])

    def test_each_group_scale_and_both_residuals_are_independent(self):
        for which in ('original','mixed'):
            rows,fw=self.groups();r,f=rows[278],fw[278]
            if which=='original':r['residual_inf']=.03;f['original_residual_inf']=.03
            else:f['mixed_equation_residual_inf']=.03
            got=self.screen((rows,fw))
            self.assertFalse(got['qualified'])
            self.assertFalse(got['group_screens'][278]['residuals_fixed_scale_small'])
        rows,fw=self.groups();rows[278]['initial_cold_rhs_scale']=1e-8
        self.assertFalse(self.screen((rows,fw))['qualified'])

    def test_current_error_and_geometry_identity_guards_are_retained(self):
        for key,value,where in (('actual_solve_defect_inf',.03,'f'),
            ('mixed_identity_gap_inf',1e-5,'f'),('dual_residual_identity_gap_inf',1e-5,'f'),
            ('diamond_scaled',1.,'r'),('boundary_scaled',1.,'r'),
            ('zero_expanded_scale_nonzero_residual',1,'r')):
            rows,fw=self.groups();(rows if where=='r' else fw)[278][key]=value
            with self.subTest(key=key):self.assertFalse(self.screen((rows,fw))['qualified'])

    def test_norms_cannot_recover_signed_residual_or_hide_triangle_violation(self):
        rows,fw=self.groups();r,f=rows[278],fw[278]
        # Equal defect/gap norms allow both cancellation and reinforcement.
        r.update(residual_inf=0.,source_change_inf=0.)
        f.update(original_residual_inf=0.,mixed_equation_residual_inf=0.,mixed_source_change_inf=0.,
            actual_solve_defect_inf=1e-6,mixed_assembly_gap_inf=1e-6)
        self.assertTrue(self.screen((rows,fw))['group_screens'][278]['dual_identity_qualified'])
        f['mixed_equation_residual_inf']=.01
        self.assertFalse(self.screen((rows,fw))['group_screens'][278]['dual_identity_qualified'])

    def test_frozen_prefix_has_current_residuals_but_no_current_solve(self):
        got=self.screen();prefix=got['group_screens'][0]
        self.assertTrue(prefix['residuals_fixed_scale_small'])
        self.assertFalse(prefix['current_solve'])
        self.assertIsNone(prefix['current_error_upper'])
        self.assertIsNone(prefix['current_error_fixed_scale_qualified'])
        self.assertEqual(got['current_solve_groups'],92)
        rows,fw=self.groups();rows[278]['solved_this_sweep']=0
        self.assertFalse(self.screen((rows,fw))['loop_current_error_qualified'])

    def test_contract_is_fresh_and_does_not_substitute_epsilon(self):
        value=rb.contract();value['engineering_fraction']=1.
        self.assertEqual(rb.contract()['engineering_fraction'],.01)
        self.assertNotEqual(rb.contract()['epsilon_actual'],.01)
        self.assertEqual(len(rb.contract_sha256()),64)
        self.assertEqual(rb.contract()['scientific_acceptance'],'INDETERMINATE')


class TerminalParentComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.paired=fixture.forward_records()

    def analyze(self,rows=None,parent=None,baseline=None):
        return rb.analyze_streams(io.BytesIO(fixture.encode(records(paired=self.paired) if rows is None else rows)),
            io.BytesIO(fixture.encode(self.paired) if parent is None else parent),
            None if baseline is None else io.BytesIO(baseline))

    def test_parent_3138_exact_bits_and_original_bytes(self):
        got=self.analyze()
        self.assertEqual(got['parent_comparison']['compared_records'],3138)
        self.assertTrue(got['parent_comparison']['matched'] and got['parent_raw_common_prefix_match'])
        self.assertFalse(got['parent_comparison']['physical_equivalence_claimed'])

    def test_one_ulp_parent_drift_and_role_swap_rejected(self):
        parent=copy.deepcopy(self.paired)
        row=next(r for p,r in parent if p==rb.old.PREFIX and r['event']=='GROUP')
        row['mixed_source_inf']=math.nextafter(row['mixed_source_inf'],math.inf)
        got=self.analyze(parent=fixture.encode(parent))
        self.assertFalse(got['parent_comparison']['matched'])
        self.assertEqual(got['terminal_class'],'PROTOCOL_OR_PARENT_COMPARABILITY_FAILED')
        baseline=fixture.fixture.encode(fixture.fixture.synthetic_records())
        with self.assertRaises((rb.Refusal, rb.comparison.Refusal)): self.analyze(parent=baseline)

    def test_equal_parsed_values_with_changed_parent_bytes_are_distinct(self):
        parent=fixture.encode(self.paired).replace(b' event=',b'  event=',1)
        got=self.analyze(parent=parent)
        self.assertTrue(got['parent_comparison']['matched'])
        self.assertFalse(got['parent_raw_common_prefix_match'])

    def test_early_natural_only_compares_observed_prefix_and_old_classification_is_incomplete(self):
        rows=records(29,True,paired=self.paired)
        # Natural manufactured update must also occur in the common parent prefix.
        parent=copy.deepcopy(self.paired)
        for p,r in parent:
            if r['jt']==29 and r['event']=='UPDATE' and r['solved']:
                r.update(update_inf=rb.gate.REQUESTED_EPS/2,max_group_relative_update=rb.gate.REQUESTED_EPS/2,
                    whole_block_relative_update=rb.gate.REQUESTED_EPS/2)
        baseline=fixture.fixture.encode(fixture.fixture.synthetic_records())
        got=self.analyze(rows,fixture.encode(parent),baseline)
        self.assertTrue(got['parent_comparison']['matched'])
        self.assertFalse(got['parent_comparison']['full_parent_window_compared'])
        self.assertTrue(got['parent_raw_common_prefix_match'])
        self.assertIsNone(got['conditional_response'])
        self.assertIn('INCOMPLETE',got['conditional_response_status'])

    def test_original_complete_window_criteria_keeps_its_own_baseline(self):
        baseline=fixture.fixture.encode(fixture.fixture.synthetic_records())
        got=self.analyze(baseline=baseline)
        direct=rb.criteria.evaluate_stream(io.BytesIO(fixture.encode(self.paired)),io.BytesIO(baseline))
        self.assertEqual(got['conditional_response'],direct['conditional_window_response'])
        self.assertEqual(got['old_window_comparison'],direct)
        self.assertFalse(got['native_evidence_authenticated'])

    def test_empty_observation_does_not_claim_parent_match(self):
        got=rb.analyze_streams(io.BytesIO(b''),io.BytesIO(fixture.encode(self.paired)))
        self.assertFalse(got['parent_comparison']['matched'] or got['parent_raw_common_prefix_match'])


if __name__ == '__main__':
    unittest.main()
