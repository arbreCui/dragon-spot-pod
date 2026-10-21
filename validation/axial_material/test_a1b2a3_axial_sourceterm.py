"""Pure protocol and new-runtime continuation regressions; never start native."""
from __future__ import annotations
import contextlib
import copy
import hashlib
import io
import importlib.util
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

import a1b2a3_axial_residual_readback as residual
import a1b2a3_axial_grouped_readback as grouped
import a1b2a3_axial_sourceterm_readback as sourceterm
import test_a1b2a3_axial_grouped as fixture
import a1b2a3_axial_sourceterm as driver
import a1b2a3_axial_sourceterm_fd as fd



phase, prefix, inner, complete, pin = fixture.phase, fixture.prefix, fixture.inner, fixture.complete, fixture.pin
NoExecution = fixture.NoExecution

def source_line(row,seq):
    values=dict(row,seq=seq);parts=[]
    for key in sourceterm.FIELDS[row['event']]:
        value=values[key]
        if key in sourceterm.REAL_FIELDS:
            mantissa,exponent=format(value,'.16E').split('E')
            value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
        parts.append(key+'='+str(value))
    return 'SPOT_SOURCETERM_V1 '+' '.join(parts)+'\n'


def source_bundle(check,ig,elapsed,diff_ir=1):
    it,jt,value=(check[k] for k in ('it','jt','einn'))
    head=dict(it=it,jt=jt,ig=ig)
    rows=[dict(head,event='BEGIN',nreg=384,nunk=1800,nfloor=48,nreg2d=8,nlf=32,nsct=3,nmode=1,nifis=32,
        itypec=3,itpij=1,ileak=3,b2=.5,aflnor=.75,locations=1 if diff_ir==58 else 2,diff_ir=diff_ir,diff_index=3*diff_ir-2)]
    for loc,ir in [('FIXED',58)]+([] if diff_ir==58 else [('ARGMAX',diff_ir)]):
        floor=(ir-1)%48+1
        for moment in (1,2,3):
            sigs=-.25 if moment==1 else 0.
            rows.append(dict(head,event='RAW',loc=loc,ir=ir,index=3*(ir-1)+moment,moment=moment,
                fixed=2.,self_adjust=0.,intergroup=3.,sigs=sigs,door=5.+sigs,recompose_error=0.,
                diffhet=.5,outer_flux=1.,sigs_expected=sigs,old=0.,new=value))
        for moment in (1,2,3):
            sigs=.25 if moment==1 else 0.
            rows.append(dict(head,event='PROJECT',loc=loc,floor=floor,moment=moment,fixed=-2.,self_adjust=0.,
                intergroup=-3.,sigs=sigs,actual=-5.+sigs,recompose_error=0.,projection_error=0.))
        ids=[i for i in range(1,371) if i!=ig][:3]
        for space,sign in [('RAW',1.),('MODAL',-1.)]:
            rows.append(dict(head,event='DONOR',loc=loc,space=space,ir=ir,floor=floor,lower=sign,higher=2*sign,total=3*sign,
                top1_ig=ids[0],top1=2*sign,top2_ig=ids[1],top2=sign,top3_ig=ids[2],top3=0.))
        rows.append(dict(head,event='BALANCE',loc=loc,floor=floor,streaming=1.,collision=2.,self_scatter=.5,radial=-.75,rhs=-4.75,
            closure=6.5,mass=1.,total=2.,scat1=.5,scat2=-.25,scat3=.125,radial_coefficient=-.75,modal_phi0=-1.,h=3.125))
    rows.append(dict(head,event='END',locations=1 if diff_ir==58 else 2,finite=1,source_capture_ok=1,elapsed=elapsed))
    return rows


def source_log(events,mutate=lambda rows:None):
    base=fixture.group_log(events);parsed=grouped.parse(base)
    checks={b['inner_check']['line']:b for b in parsed['grouped_blocks'] if 'inner_check' in b}
    mixed,rows=[],[]
    for index,line in enumerate(base.splitlines(keepends=True),1):
        if index in checks:
            block=checks[index];check=block['inner_check'];start=block['begin']['igbeg']
            for ig in sourceterm._expected_groups(check['it'],check['jt'],start):
                part=source_bundle(check,ig,check['elapsed']-.0001)
                rows.extend(part);mixed.extend(part)
        mixed.append(line)
    mutate(rows)
    output=[];seq=0
    for row in mixed:
        if isinstance(row,str):output.append(row)
        else:seq+=1;output.append(source_line(row,seq))
    return ''.join(output)


class ParserTests(NoExecution):
    def test_complete_signed_source_and_modal_rows_never_qualify_science(self):
        report=sourceterm.parse(source_log(complete()))
        self.assertEqual(report['status'],'OBSERVED_SOLVER_RETURN')
        self.assertEqual(report['completed_source_blocks'],6)
        self.assertFalse(report['scientific_readback_granted'])
        self.assertFalse(report['causal_explanation_proven'])
        self.assertFalse(report['equation_residual_qualified'])
        self.assertFalse(report['neutron_balance_qualified'])
        self.assertTrue(any(r.get('actual',0)<0 for r in report['source_events']))
        self.assertTrue(any(r.get('closure',0)!=0 for r in report['source_events']))

    def test_every_active_core_and_exact_reference_sampling(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]
        for jt in range(1,40): events+=inner(1,jt,1.,begin=jt,end=jt+1)
        report=sourceterm.parse(source_log(events))
        core=[b['begin']['jt'] for b in report['source_blocks'] if b['begin']['ig']==313]
        self.assertEqual(core,list(range(1,40)))
        refs=[(b['begin']['jt'],b['begin']['ig']) for b in report['source_blocks'] if b['begin']['ig']!=313]
        self.assertEqual(refs,[(jt,ig) for jt in (1,25,38) for ig in (95,312,314,370)])
        self.assertEqual(report['status'],'OBSERVED_PARTIAL_SOURCETERM')

    def test_missing_core_or_any_required_reference_is_rejected(self):
        text=source_log(fixture.continuing())
        for omitted in (313,95):
            lines=[x for x in text.splitlines(keepends=True) if not (x.startswith('SPOT_SOURCETERM') and re.search(r' ig='+str(omitted)+r'\b',x))]
            count=0
            for i,line in enumerate(lines):
                if line.startswith('SPOT_SOURCETERM'):
                    count+=1;lines[i]=re.sub(r'seq=[0-9]+','seq='+str(count),line,1)
            with self.subTest(ig=omitted),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(''.join(lines))

    def test_metadata_argmax_order_and_physical_coordinate_roles_are_fixed(self):
        changes=[('BEGIN','nifis',18),('BEGIN','itypec',2),('BEGIN','itpij',2),('BEGIN','ileak',0),('BEGIN','nreg',3),
            ('BEGIN','diff_ir',58),('BEGIN','diff_index',2),('BEGIN','locations',1),('RAW','index',2),('RAW','moment',2),
            ('PROJECT','floor',11),('DONOR','ir',1),('DONOR','space','MODAL'),('BALANCE','floor',11)]
        for event,key,value in changes:
            def change(rows):next(r for r in rows if r['event']==event)[key]=value
            with self.subTest(event=event,key=key),self.assertRaises(sourceterm.SourcetermRefusal):
                sourceterm.parse(source_log(fixture.continuing(),change))

    def test_b2_aflnor_may_be_signed_but_cannot_change_within_outer(self):
        for key in ('b2','aflnor'):
            def change(rows):next(r for r in rows if r['event']=='BEGIN' and r['jt']==2)[key]=.625
            with self.subTest(key=key),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(source_log(fixture.continuing(),change))
        def change(rows):
            for row in rows:
                if row['event']=='BEGIN':row['aflnor']=-.75
        self.assertEqual(sourceterm.parse(source_log(fixture.continuing(),change))['status'],'OBSERVED_PARTIAL_SOURCETERM')

    def test_sigs_product_and_actual_stored_source_relation_are_verified(self):
        for key,value in (('sigs_expected',-.5),('outer_flux',2.),('diffhet',1.),('sigs',.25),('door',6.),('recompose_error',1.)):
            def change(rows):next(r for r in rows if r['event']=='RAW')[key]=value
            with self.subTest(key=key),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(source_log(fixture.continuing(),change))

    def test_grouped_actual_old_new_flux_cannot_be_replaced(self):
        for key in ('old','new'):
            def change(rows):next(r for r in rows if r['event']=='RAW' and r['loc']=='ARGMAX' and r['moment']==1)[key]=5.
            with self.subTest(key=key),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(source_log(fixture.continuing(),change))

    def test_donor_absolute_rank_ids_and_raw_sum_checked_without_modal_sign_assumption(self):
        for key,value in (('top1_ig',95),('top2_ig',1),('top1',.5),('total',10.)):
            def change(rows):next(r for r in rows if r['event']=='DONOR')[key]=value
            with self.subTest(key=key),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(source_log(fixture.continuing(),change))
        def change(rows):next(r for r in rows if r['event']=='DONOR' and r['space']=='MODAL')['total']=-3.000000000000001
        report=sourceterm.parse(source_log(fixture.continuing(),change))
        self.assertTrue(any(c.get('comparison_only') for c in report['source_blocks'][0]['arithmetic_checks']))

    def test_balance_is_arithmetic_witness_and_not_convergence_gate(self):
        report=sourceterm.parse(source_log(complete()))
        self.assertEqual(report['status'],'OBSERVED_SOLVER_RETURN')
        for key,value in (('closure',0.),('h',0.)):
            def change(rows):next(r for r in rows if r['event']=='BALANCE')[key]=value
            with self.subTest(key=key),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(source_log(complete(),change))
        self.assertFalse(report['equation_residual_qualified'])

    def test_nan_unknown_false_types_missing_capture_and_clock_refused(self):
        text=source_log(fixture.continuing())
        for old,new in (('fixed=2.0000000000000000E+000','fixed=NaN'),('modal_phi0=-1.0000000000000000E+000','modal_phi0=Infinity'),
          ('nifis=32','nifis=True'),('source_capture_ok=1','source_capture_ok=0'),('finite=1','finite=0'),('SPOT_SOURCETERM_V1','SPOT_SOURCETERM_V2')):
            changed=False;lines=[]
            for line in text.splitlines(keepends=True):
                if not changed and line.startswith('SPOT_SOURCETERM') and old in line:
                    line=line.replace(old,new,1);changed=True
                lines.append(line)
            self.assertTrue(changed)
            with self.subTest(new=new),self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(''.join(lines))
        def change(rows):next(r for r in rows if r['event']=='END')['elapsed']=50.
        with self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(source_log(fixture.continuing(),change))

    def test_cut_tail_and_trace_limit_preserve_only_observation(self):
        lines=source_log(fixture.continuing()).splitlines(keepends=True)
        end=next(i for i,x in enumerate(lines) if 'SPOT_SOURCETERM' in x and 'event=END' in x)
        report=sourceterm.parse(''.join(lines[:end])+lines[end].rstrip('\n'))
        self.assertEqual(report['completed_source_blocks'],0)
        self.assertIsNotNone(report['incomplete_source_block'])
        self.assertFalse(report['truncated_final_record']['completed_event'])
        cap=next(i for i,x in enumerate(lines) if 'SPOT_SOURCETERM' in x and 'seq=4 ' in x)
        after=[x for x in lines[cap+1:] if not x.startswith('SPOT_SOURCETERM')]
        limited=''.join(lines[:cap])+'SPOT_SOURCETERM_V1 seq=4 event=TRACE_LIMIT it=1 jt=1\n'+''.join(after)
        with mock.patch.object(sourceterm,'MAX_EVENTS',4):
            report=sourceterm.parse(limited)
            self.assertTrue(report['source_trace_limit_observed'])
            self.assertEqual(report['status'],'OBSERVED_PARTIAL_SOURCETERM')
        with self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(limited)

    def test_integer_native_error_and_listing_are_distinct(self):
        lines=source_log(fixture.continuing()).splitlines(keepends=True)
        start=next(i for i,x in enumerate(lines) if x.startswith('SPOT_SOURCETERM'))
        with self.assertRaisesRegex(sourceterm.SourcetermRefusal,'native source capture error 2'):
            sourceterm.parse(''.join(lines[:start])+'SPOT_SOURCETERM_V1 seq=1 event=ERROR it=1 jt=1 ig=313 code=2\n')
        self.assertEqual(sourceterm.parse('ECHO "SPOT_SOURCETERM_V1 seq=1";\n')['status'],'NO_SOURCETERM_MARKERS')

    def test_log_bound_before_read_and_sealed_layer_limits_remain(self):
        with tempfile.TemporaryDirectory(prefix='spot-source-log-') as tmp:
            path=Path(tmp).resolve()/'log';path.write_text('bounded\n')
            self.assertEqual(sourceterm.read_log(path),'bounded\n')
            with path.open('wb') as stream:stream.truncate(sourceterm.MAX_BYTES+1)
            with mock.patch.object(sourceterm.os,'open',side_effect=AssertionError('must reject before open')):
                with self.assertRaisesRegex(sourceterm.SourcetermRefusal,'pre-read'):sourceterm.read_log(path)
        self.assertEqual(grouped.MAX_BYTES,16*2**20);self.assertEqual(residual.MAX_BYTES,8*2**20)
        text=source_log(fixture.continuing())
        with mock.patch.object(grouped,'parse',wraps=grouped.parse) as reader:sourceterm.parse(text)
        passed=reader.call_args.args[0]
        self.assertNotIn('SPOT_SOURCETERM',passed)
        self.assertEqual(len(passed.splitlines()),len(text.splitlines()))
        for text in (b'bytes','\ud800','x'*(sourceterm.MAX_LINE_BYTES+1),'\n'*sourceterm.MAX_LINES):
            with self.assertRaises(sourceterm.SourcetermRefusal):sourceterm.parse(text)

    def test_sealed_readers_source_roles_and_source_cap_are_explicit(self):
        for path,digest in ((driver.GROUPED_READBACK,driver.GROUPED_READBACK_SHA),(driver.RESIDUAL_READBACK,driver.RESIDUAL_READBACK_SHA)):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
        self.assertEqual(sourceterm.MAX_EVENTS,16384)
        self.assertLess((740+12)*20,sourceterm.MAX_EVENTS)
        logger=driver.SOURCE_FILES['runtime_logger'].read_text()
        self.assertIn("call add_i('code',2)",logger)
        self.assertIn('MAX_SOURCE_EVENTS=16384',logger.replace(' ',''))
        self.assertIn("call add_r('modal_phi0'",logger)


def policy():
    original, corrected = pin('/old/axial.x2m'), pin(driver.BUNDLE/'decks/axial.x2m')
    bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
        'runtime': {'executable_roles': {'Dragon': pin('/old/Dragon')}},
        'inputs': {'readonly_fd_inputs': []}}
    runtime = {'Dragon': pin(driver.DIAGNOSTIC_RUNTIME/'Dragon', 2),
               'candidate_manifest.json': pin(driver.DIAGNOSTIC_RUNTIME/'candidate_manifest.json', 3)}
    plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
        engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, no_retry=True,
        run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
        production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
        resource_policy=dict(driver.RESOURCE_POLICY), diagnostic_runtime_pins=runtime,
        prior_grouped_plan_pin=dict(pin(driver.GROUPED_CONTROL/'PLAN.json'),sha256=driver.GROUPED_PLAN_SHA),
        prior_grouped_result_pin=dict(pin(driver.GROUPED_OUTPUT/'RESULT.json'),sha256=driver.GROUPED_RESULT_SHA),
        prior_residual_plan_pin=dict(pin(driver.RESIDUAL_CONTROL/'PLAN.json'), sha256=driver.RESIDUAL_PLAN_SHA),
        prior_residual_result_pin=dict(pin(driver.RESIDUAL_OUTPUT/'RESULT.json'), sha256=driver.RESIDUAL_RESULT_SHA),
        support_pins={'residual_readback':dict(pin(driver.RESIDUAL_READBACK),sha256=driver.RESIDUAL_READBACK_SHA),
            'grouped_readback':dict(pin(driver.GROUPED_READBACK),sha256=driver.GROUPED_READBACK_SHA)},
        prior_progress_plan_pin=dict(pin(driver.PROGRESS_CONTROL/'PLAN.json'), sha256=driver.PROGRESS_PLAN_SHA),
        prior_progress_result_pin=dict(pin(driver.PROGRESS_OUTPUT/'RESULT.json'), sha256=driver.PROGRESS_RESULT_SHA),
        source_pins={role: pin(path) for role, path in driver.SOURCE_FILES.items()},
        input_pins={name: pin(driver.PREDECESSOR_OUTPUT/'context'/name, i+10) for i, name in enumerate(driver.INPUT_NAMES)},
        original_deck_pin=original, corrected_deck_pin=corrected,
        fd_stages={'axial': driver.expected_stage(bindings, corrected, runtime['Dragon'])})
    return plan, bindings


def result_fixture(success=False):
    plan, _ = policy()
    copied = {name: dict(value, path=str(driver.CONTEXT/name)) for name, value in plan['input_pins'].items()}
    outputs = {value['path']: value for value in copied.values()}
    axial = pin(driver.CONTEXT/'ax_current.xsm', 50)
    if success: outputs[axial['path']] = axial
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_SOURCETERM_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        sourceterm_diagnostic=sourceterm.parse(source_log(complete() if success else prefix())), diagnostic_error=None,
        sourceterm_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_new_runtime_is_separate_from_unchanged_scientific_binding(self):
        plan, bindings = policy()
        before = copy.deepcopy(bindings)
        driver.validate_policy(plan, bindings)
        self.assertEqual(bindings, before)
        self.assertNotEqual(plan['fd_stages']['axial']['runtime_pin'], bindings['runtime']['executable_roles']['Dragon'])
        for key in ('runtime', 'cap', 'stage', 'whole_bool', 'retry', 'auto', 'math', 'source', 'input', 'prior_plan', 'prior_result', 'residual_plan', 'residual_result', 'sealed_reader', 'grouped_plan', 'grouped_result', 'grouped_reader', 'old_output'):
            bad, bindings = policy()
            if key == 'runtime': bad['fd_stages']['axial']['runtime_pin'] = bindings['runtime']['executable_roles']['Dragon']
            elif key == 'cap': bad['stage_caps']['axial'] = 21
            elif key == 'stage': bad['engineering_stages'] = ['initial', 'axial']
            elif key == 'whole_bool': bad['whole_seconds'] = True
            elif key == 'retry': bad['no_retry'] = False
            elif key == 'auto': bad['run_automatically'] = True
            elif key == 'math': bad['production_config']['eps_axial'] = 5e-6
            elif key == 'source': bad['source_pins']['sourceterm']['path'] = '/other/parser.py'
            elif key == 'input': bad['input_pins']['initial_system.xsm']['path'] = '/other/initial.xsm'
            elif key == 'prior_plan': bad['prior_progress_plan_pin']['sha256'] = 'f'*64
            elif key == 'prior_result': bad['prior_progress_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'residual_plan': bad['prior_residual_plan_pin']['sha256'] = 'f'*64
            elif key == 'residual_result': bad['prior_residual_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'sealed_reader': bad['support_pins']['residual_readback']['sha256'] = 'f'*64
            elif key == 'grouped_plan': bad['prior_grouped_plan_pin']['sha256'] = 'f'*64
            elif key == 'grouped_result': bad['prior_grouped_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'grouped_reader': bad['support_pins']['grouped_readback']['sha256'] = 'f'*64
            else: bad['engineering_output'] = str(driver.ALIAS_OUTPUT)
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_policy(bad, bindings)

    def test_stopped_sourceterm_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'sourceterm_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'sourceterm_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('sourceterm', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'sourceterm': bad['sourceterm_diagnostic'] = sourceterm.parse(source_log(prefix()))
            elif key == 'diagnostic_error': bad['diagnostic_error'] = 'malformed'
            elif key == 'record': bad['actual_stages'] = []
            elif key == 'failure': bad['failure'] = 'stopped'
            elif key == 'readback': bad['scientific_readback'] = None
            elif key == 'whole': bad['elapsed_seconds'] = 300
            else: bad['actual_stages'].append({'label': 'context/axial'})
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_prepare_verify_and_unknown_extensions_do_not_execute(self):
        with mock.patch.object(driver, 'prepare', return_value={}), mock.patch.object(driver, 'verify', return_value={}), \
             mock.patch.object(driver, 'run', side_effect=AssertionError('must not run')), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']), 0)
            self.assertEqual(driver.main(['verify', '--plan-pin', '{}', '--result-pin', '{}']), 0)
        for argv in (['train'], ['initial'], ['run', '--plan-pin', '{}', '--extend-seconds', '60']):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit): driver.main(argv)

    def synthetic_run(self, *, after_readback=False, malformed=False):
        with tempfile.TemporaryDirectory(prefix='spot-sourceterm-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = source_log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_SOURCETERM_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
            def execute(directory, label, command, cap, **kwargs):
                calls.append((label, cap)); (context/'axial.log').write_text(text)
                runner.records.append({'label': 'context/'+label, 'status': 'PASS' if after_readback else 'FAILED'})
                if not after_readback: raise TimeoutError('synthetic 20 second stop')
                (context/'ax_current.xsm').write_bytes(b'synthetic output')
                return text
            runner.execute = execute
            def full(label):
                if after_readback and label == 'after_readback_axial': raise ValueError('postreadback resources changed')
            resources = types.SimpleNamespace(full=full, checkpoint=lambda: None, full_records=[], light_count=0)
            with contextlib.ExitStack() as stack:
                for key, value in (('OUT', out), ('CONTEXT', context), ('RESULT', out/'RESULT.json')):
                    stack.enter_context(mock.patch.object(driver, key, value))
                for owner, key, value in ((driver, 'validate_plan', (plan, {})), (driver, 'source_review', ({}, {})),
                    (driver, 'make_resources', resources), (driver.contract, 'validate', {}),
                    (driver.guard, 'create_runner', runner), (driver.guard, 'runner_proof', {}),
                    (driver, 'stage_command', ['never-executed']), (driver, 'stage_evidence', ({}, text)),
                    (driver.readback, 'verify_stage', {'status': 'synthetic'})):
                    stack.enter_context(mock.patch.object(owner, key, return_value=value))
                result = driver.pf.read_json(driver.run({'path': '/synthetic/PLAN.json'}))
                driver.validate_result(result, plan, driver.inventory(out, exclude=(out/'RESULT.json',)))
                driver.preserved(inputs)
            return result, calls

    def test_timeout_keeps_sourceterm_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['sourceterm_diagnostic']['status'], 'OBSERVED_PARTIAL_SOURCETERM')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_sourceterm_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['sourceterm_diagnostic'])
        self.assertIn('SourcetermRefusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['sourceterm_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-sourceterm-fd-'))
        self.context = Path(temporary).resolve()/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd, 'check_current'))
        pp, rp = pin(fd.PREDECESSOR_CONTROL/'PLAN.json'), pin(fd.PREDECESSOR_OUTPUT/'RESULT.json')
        pp['sha256'], rp['sha256'] = fd.PREDECESSOR_PLAN_SHA, fd.PREDECESSOR_RESULT_SHA
        vp, tp = pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION.json'), pin(fd.BUNDLE/'PREDECESSOR_VERIFICATION_TOOLS.json')
        bp = pin(fd.pins.BINDINGS); bp['sha256'] = fd.pins.BINDING_SHA
        self.plan, self.bindings = policy()
        self.bindings.update(environment={'python': pin(Path(sys.executable).resolve())})
        self.bindings['runtime'].update(files={}, seal=pin('/old/seal'))
        self.bindings['inputs']['readonly_fd_inputs'] = [{'fd': n, 'role': role, 'pin': pin('/input/'+str(n), n)} for n, role in fd.FD_ROLES]
        self.copied = {name: dict(value, path=str(self.context/name)) for name, value in self.plan['input_pins'].items()}
        self.facts = {'status': 'PASS_AXIAL_ALIAS_CONTRACT'}
        self.plan.update(predecessor_plan_pin=pp, predecessor_result_pin=rp,
            predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp, binding_manifest_pin=bp, alias_contract=self.facts)
        stage = driver.expected_stage(self.bindings, self.plan['corrected_deck_pin'], self.plan['diagnostic_runtime_pins']['Dragon'])
        stage.update(cwd=str(self.context), receipt_path=str(self.context/'axial.FD_before_exec.json'))
        self.plan['fd_stages'] = {'axial': stage}; planpin = pin(fd.PLAN_PATH)
        self.manifest = dict(schema='A1B2A3_AXIAL_SOURCETERM_FD_STAGE_V1', stage_label='axial', sourceterm_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied)
        self.manifest_pin = pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train','rank','white_tracking','make_route_contract','initial'],
            stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_SOURCETERM_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
            original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)],
            argv=[self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')), '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))])
        reviewpin, reviewtoolpin = pin(fd.BUNDLE/'SOURCE_REVIEW.json'), pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_SOURCETERM_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins','caps','resource_policy','qualification')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_SOURCETERM_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
            actual_terminal_return={'exit_code': 0, 'output': json.dumps({'review_pin': reviewpin})})
        self.reviewtools['actual_tool_returns'] = [copy.deepcopy(self.reviewtools['actual_terminal_return'])]
        self.metadata = {self.manifest_pin['path']: self.manifest, planpin['path']: self.plan, pp['path']: old,
            rp['path']: old_result, vp['path']: checked, tp['path']: self.tools, bp['path']: self.bindings,
            reviewpin['path']: self.review, reviewtoolpin['path']: self.reviewtools}
        self.stack.enter_context(mock.patch.object(fd, 'read_metadata', side_effect=lambda p: self.metadata[p['path']]))
        self.stack.enter_context(mock.patch.object(fd.pf, 'stable_pin', side_effect=lambda path, expected=None: expected or pin(path)))
        self.stack.enter_context(mock.patch.object(fd.contract, 'validate', return_value=self.facts))
        self.runtime = copy.deepcopy(self.plan['diagnostic_runtime_pins'])
        self.stack.enter_context(mock.patch.object(fd, 'runtime_evidence', side_effect=lambda: self.runtime))

    def check(self): return fd.validate_stage(self.manifest_pin)

    def test_exact_diagnostic_runtime_preserves_original_binding_and_copies(self):
        before = copy.deepcopy(self.bindings)
        self.assertIs(self.check()[0], self.manifest)
        self.assertEqual(self.bindings, before)

    def test_old_runtime_or_changed_diagnostic_current_identity_refused(self):
        self.plan['fd_stages']['axial']['runtime_pin'] = self.bindings['runtime']['executable_roles']['Dragon']
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['fd_stages']['axial']['runtime_pin'] = copy.deepcopy(self.runtime['Dragon'])
        self.runtime['Dragon']['identity'][-1] += 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_caps_schema_plan_path_and_fd_role_swaps_refused(self):
        original = copy.deepcopy(self.manifest)
        for key in ('schema','path','cpu','roles'):
            self.manifest.clear(); self.manifest.update(copy.deepcopy(original))
            if key == 'schema': self.manifest['schema'] = 'A1B2A3_AXIAL_ALIAS_FD_STAGE_V1'
            elif key == 'path': self.manifest['sourceterm_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
            elif key == 'cpu': self.manifest['stage']['cpu_seconds'] = True
            else: self.manifest['stage']['readonly_fd_inputs'][0]['role'] = 'original_plane1_RCON'
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()

    def test_source_review_and_predecessor_actual_closed_tool_required(self):
        for key, bad in (('original_integer_exit_code', True), ('observed_closed', False)):
            old = self.tools[key]; self.tools[key] = bad
            with self.subTest(key=key), self.assertRaises(fd.FDRefusal): self.check()
            self.tools[key] = old
        self.review['native_started'] = True
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_prior_progress_identity_and_actual_review_closure_required(self):
        saved = copy.deepcopy(self.plan['prior_progress_result_pin'])
        self.plan['prior_progress_result_pin']['sha256'] = 'e'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['prior_progress_result_pin'] = saved
        for role in ('prior_residual_plan_pin', 'prior_residual_result_pin', 'prior_grouped_plan_pin', 'prior_grouped_result_pin'):
            saved = copy.deepcopy(self.plan[role])
            self.plan[role]['sha256'] = 'f'*64
            with self.subTest(role=role), self.assertRaises(fd.FDRefusal): self.check()
            self.plan[role] = saved
        saved = copy.deepcopy(self.plan['support_pins']['residual_readback'])
        self.plan['support_pins']['residual_readback']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['support_pins']['residual_readback'] = saved
        saved = copy.deepcopy(self.plan['support_pins']['grouped_readback'])
        self.plan['support_pins']['grouped_readback']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.plan['support_pins']['grouped_readback'] = saved
        self.reviewtools['actual_tool_returns'][-1]['exit_code'] = 1
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_changed_initial_copy_and_loader_environment_refused(self):
        self.copied['initial_system.xsm']['sha256'] = 'f'*64
        with self.assertRaises(fd.FDRefusal): self.check()
        self.copied['initial_system.xsm']['sha256'] = self.plan['input_pins']['initial_system.xsm']['sha256']
        with mock.patch.dict(os.environ, {'DYLD_INSERT_LIBRARIES': '/unbound.dylib'}), self.assertRaises(fd.FDRefusal): self.check()


if __name__ == '__main__':
    unittest.main()
