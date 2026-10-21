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
import a1b2a3_axial_donorflow_readback as donorflow
import test_a1b2a3_axial_grouped as fixture
import test_a1b2a3_axial_sourceterm as source_fixture
import a1b2a3_axial_donorflow as driver
import a1b2a3_axial_donorflow_fd as fd



phase, prefix, inner, complete, pin = fixture.phase, fixture.prefix, fixture.inner, fixture.complete, fixture.pin
NoExecution = fixture.NoExecution


def donor_line(row,seq):
    values=dict(row,seq=seq);parts=[]
    for key in donorflow.FIELDS[row['event']]:
        value=values[key]
        if key in donorflow.REAL_FIELDS:
            mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
        parts.append(key+'='+str(value))
    return 'SPOT_DONORFLOW_V1 '+' '.join(parts)+'\n'


def donor_bundle(check):
    it,jt,start=check['it'],check['jt'],check['igbeg'];head=dict(it=it,jt=jt)
    rows=[dict(head,event='BEGIN',igbeg=start,nreg=384,nunk=1800,ngrp=370,nfloor=48,nreg2d=8,
               insb=1,lscal=0,source_slot=7,pre_sweep=1,post_accel=1,active_count=sum(g>=start for g in donorflow.GROUPS),has_previous=int(jt>1))]
    for g in donorflow.GROUPS:
        gh=dict(head,ig=g)
        if g<start:
            rows.append(dict(gh,event='FROZEN',ir=58,index=172,floor=10,old=0.,new=0.,active=0,source_built=0));continue
        row=dict(gh,event='STATE',ir=58,index=172,floor=10,old=0.,new=check['einn'],fixed=2.,self_adjust=0.,intergroup=3.,sigs=-.25,door=4.75,
                 network_old=0.,outside_old=3.,modal_old=1.,modal_new=-1.,old_fit_error=2.,new_fit_error=0.,
                 m_fixed=-2.,m_self_adjust=0.,m_intergroup=-3.,m_sigs=.25,m_door=-4.75,m_network_old=0.,m_outside_old=-3.,
                 streaming=1.,collision=2.,self_scatter=.5,radial=-.75,rhs=-4.75,closure=6.5,
                 mass=1.,total=2.,scat1=.5,scat2=-.25,scat3=.125,radial_coefficient=-.75,h=3.125)
        rows.append(row)
        net=dict(gh,event='NETWORK')
        for j,d in enumerate([x for x in donorflow.GROUPS if x!=g],1):
            net.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=check['einn'] if d>=start else 0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(net)
        for space,sign in [('RAW',1.),('MODAL',-1.)]:
            ext=dict(gh,event='EXTERNAL',space=space,old_total=3*sign,next_total=3*sign,delta=0.,
                     lower_old=3*sign,lower_next=3*sign,higher_old=0.,higher_next=0.)
            for j in (1,2,3):
                value=3.-j
                ext.update({'top'+str(j)+'_'+k:v for k,v in dict(g=j,old=sign*value,next=sign*value,delta=0.,raw_xs=1.,raw_old=value,raw_new=value).items()})
            rows.append(ext)
    rows.append(dict(head,event='END',groups=4,active_count=sum(g>=start for g in donorflow.GROUPS),coefficient_unchanged=1,
                     capture_ok=1,old_matches_previous_new=1,elapsed=check['elapsed']-.00005))
    return rows


def source_log(events,mutate=lambda rows:None):
    base=source_fixture.source_log(events);parsed=donorflow.source.parse(base)
    checks={p['line']:p for p in parsed['grouped_diagnostic']['residual_diagnostic']['events'] if p['event']=='INNER_CHECK'}
    mixed,rows=[],[]
    for i,line in enumerate(base.splitlines(keepends=True),1):
        if i in checks:
            part=donor_bundle(checks[i]);rows.extend(part);mixed.extend(part)
        mixed.append(line)
    mutate(rows);seq=0;output=[]
    for row in mixed:
        if isinstance(row,str):output.append(row)
        else:seq+=1;output.append(donor_line(row,seq))
    return ''.join(output)


class ParserTests(NoExecution):
    def test_complete_diagnostic_retains_old_fit_error_and_never_grants_science(self):
        report=donorflow.parse(source_log(complete()))
        self.assertEqual(report['status'],'OBSERVED_SOLVER_RETURN');self.assertEqual(report['completed_donorflow_blocks'],2)
        self.assertFalse(report['physics_qualified']);self.assertFalse(report['causal_explanation_proven'])
        self.assertFalse(report['scientific_readback_granted'])
        self.assertTrue(any(r.get('old_fit_error',0)>0 for r in report['donorflow_events']))
        self.assertTrue(any(r.get('closure',0)!=0 for r in report['donorflow_events']))

    def test_missing_reordered_or_duplicate_donor_group_refused(self):
        text=source_log(fixture.continuing())
        lines=text.splitlines(keepends=True)
        for kind in ('STATE','NETWORK','EXTERNAL','END'):
            bad=list(lines);idx=next(i for i,l in enumerate(bad) if l.startswith('SPOT_DONORFLOW') and 'event='+kind+' ' in l)
            del bad[idx];seq=0
            for i,l in enumerate(bad):
                if l.startswith('SPOT_DONORFLOW'):seq+=1;bad[i]=re.sub(r'seq=\d+','seq='+str(seq),l,1)
            with self.subTest(kind=kind),self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(''.join(bad))

    def test_branch_flags_capture_and_previous_identity_refused(self):
        for event,key,value in [('BEGIN','lscal',1),('BEGIN','insb',0),('BEGIN','source_slot',6),('BEGIN','pre_sweep',0),
          ('BEGIN','post_accel',0),('BEGIN','has_previous',1),('BEGIN','active_count',3),('STATE','ir',59),
          ('END','coefficient_unchanged',0),('END','capture_ok',0),('END','old_matches_previous_new',0)]:
            def mutate(rows):next(r for r in rows if r['event']==event)[key]=value
            with self.subTest(event=event,key=key),self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(source_log(complete(),mutate))

    def test_network_actual_products_and_cross_recipient_flux_refused(self):
        for key,value in [('j1_g',310),('j1_oldflux',4.),('j1_newflux',4.),('j1_old',1.),('j1_next',1.),('j1_old',math.nextafter(0.,1.)),('j1_xs',.1),('j1_old_k_error',1.)]:
            def mutate(rows):next(r for r in rows if r['event']=='NETWORK')[key]=value
            with self.subTest(key=key),self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(source_log(complete(),mutate))

    def test_external_product_ids_delta_and_change_order_refused(self):
        for key,value in [('top1_g',313),('top2_g',1),('top1_old',5.),('top1_old',math.nextafter(2.,3.)),('top1_raw_old',5.),('top1_delta',1.),('top1_raw_xs',.1),('old_total',4.)]:
            def mutate(rows):next(r for r in rows if r['event']=='EXTERNAL' and r['space']=='RAW')[key]=value
            with self.subTest(key=key),self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(source_log(complete(),mutate))

    def test_source_stream_actual_values_and_operator_witness_are_cross_checked(self):
        for key in ('old','new','fixed','intergroup','m_door','mass','total'):
            def mutate(rows):next(r for r in rows if r['event']=='STATE' and r['ig']==313)[key]+=1.
            with self.subTest(key=key),self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(source_log(complete(),mutate))

    def test_cross_outer_does_not_invent_previous_input_but_same_outer_requires_it(self):
        self.assertTrue(all(b['begin']['has_previous']==0 for b in donorflow.parse(source_log(complete()))['donorflow_blocks']))
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.)+inner(1,2,.5)
        with self.assertRaisesRegex(donorflow.DonorflowRefusal,'preceding new'):donorflow.parse(source_log(events))

    def test_next_contribution_is_confirmed_only_by_next_actual_capture(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.)+inner(1,2,.5)
        text=source_log(events);lines=[]
        for line in text.splitlines(keepends=True):
            keys=[]
            if line.startswith('SPOT_DONORFLOW'):
                if 'event=STATE ' in line:keys=['old','new']
                elif 'event=NETWORK ' in line:keys=['j'+str(j)+'_'+k for j in (1,2,3) for k in ('oldflux','newflux')]
            elif line.startswith('SPOT_SOURCETERM') and 'event=RAW ' in line and 'loc=FIXED ' in line and 'moment=1 ' in line:keys=['old','new']
            for key in keys:line=re.sub(r' '+key+r'=[^\s]+', ' '+key+'=1.0000000000000000E+000',line)
            lines.append(line)
        text=''.join(lines);report=donorflow.parse(text)
        self.assertEqual(len(report['consecutive_inner_checks']),1)
        self.assertEqual(report['consecutive_inner_checks'][0]['confirmed_next_contribution_groups'],[310,311,312,313])
        self.assertFalse(report['causal_explanation_proven'])

    def test_modal_external_contributions_are_not_raw_products(self):
        report=donorflow.parse(source_log(complete()))
        row=next(r for r in report['donorflow_events'] if r['event']=='EXTERNAL' and r['space']=='MODAL')
        self.assertNotEqual(row['top1_old'],row['top1_raw_xs']*row['top1_raw_old'])
        checks=report['donorflow_blocks'][0]['arithmetic_checks']
        self.assertTrue(any(r.get('comparison_only') and r['label']=='outside direction sum' for r in checks))

    def test_independent_angular_comparison_is_observation_even_for_large_difference(self):
        def mutate(rows):
            for r in rows:
                if r['event']=='STATE':r['streaming']+=1e9;r['closure']+=1e9
        report=donorflow.parse(source_log(complete(),mutate))
        differences=[p for b in report['donorflow_blocks'] for p in b['arithmetic_checks'] if p['label']=='independent angular reduction: streaming']
        self.assertTrue(any(p['difference']==1e9 and p['comparison_only'] for p in differences))
        self.assertFalse(report['scientific_readback_granted']);self.assertFalse(report['physics_qualified'])
        self.assertFalse(report['equation_residual_qualified']);self.assertFalse(report['causal_explanation_proven'])

    def test_inactive_recipients_are_frozen_and_have_no_source(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=312,end=312)
        report=donorflow.parse(source_log(events))
        frozen=[r for r in report['donorflow_events'] if r['event']=='FROZEN']
        self.assertEqual([r['ig'] for r in frozen],[310,311])
        def mutate(rows):next(r for r in rows if r['event']=='FROZEN')['source_built']=1
        with self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(source_log(events,mutate))

    def test_nonfinite_missing_stream_malformed_listing_and_unknown_event(self):
        text=source_log(complete())
        for bad in (text.replace('event=STATE','event=FORGED',1),text.replace('modal_old=1.0000000000000000E+000','modal_old=NaN',1),
                    ''.join(l for l in text.splitlines(keepends=True) if not l.startswith('SPOT_DONORFLOW'))):
            with self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(bad)
        # A CLE listing does not supply a real marker.
        listing='0001 '+next(l for l in text.splitlines() if l.startswith('SPOT_DONORFLOW'))+'\n'
        self.assertEqual(donorflow.parse(listing)['event_count'],0)

    def test_partial_final_line_and_cap_never_authorize_science(self):
        text=source_log(fixture.continuing());start=text.index('SPOT_DONORFLOW_V1 seq=2 ')
        partial=donorflow.parse(text[:start]+'SPOT_DONORFLOW_V1 seq=2 event=STA')
        self.assertEqual(partial['status'],'OBSERVED_PARTIAL_DONORFLOW');self.assertIsNotNone(partial['truncated_final_record'])
        capped=text[:start]+'SPOT_DONORFLOW_V1 seq=2 event=TRACE_LIMIT it=1 jt=1\n'
        with mock.patch.object(donorflow,'MAX_EVENTS',2):report=donorflow.parse(capped)
        self.assertTrue(report['donorflow_trace_limit_observed']);self.assertFalse(report['scientific_readback_granted'])
        with self.assertRaises(donorflow.DonorflowRefusal):donorflow.parse(capped)

    def test_preserved_streams_and_preallocation_log_limit(self):
        self.assertEqual(donorflow.MAX_BYTES,32*2**20);self.assertEqual(donorflow.source.MAX_BYTES,32*2**20)
        self.assertEqual(donorflow.source.grouped.MAX_BYTES,16*2**20)
        with tempfile.TemporaryDirectory(prefix='spot-donor-log-') as temporary:
            p=Path(temporary)/'too-big.log'
            with p.open('wb') as f:f.truncate(donorflow.MAX_BYTES+1)
            with mock.patch('os.open',side_effect=AssertionError('must refuse before open')):
                with self.assertRaises(donorflow.source.SourcetermRefusal):donorflow.read_log(p)


def policy():
    original, corrected = pin('/old/axial.x2m'), pin(driver.BUNDLE/'decks/axial.x2m')
    bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
        'runtime': {'executable_roles': {'Dragon': pin('/old/Dragon')}},
        'inputs': {'readonly_fd_inputs': []}}
    runtime = {'Dragon': pin(driver.DIAGNOSTIC_RUNTIME/'Dragon', 2),
               'candidate_manifest.json': pin(driver.DIAGNOSTIC_RUNTIME/'candidate_manifest.json', 3)}
    plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
        engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, fresh_budget_bytes=driver.FRESH_BUDGET_BYTES, no_retry=True,
        run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
        production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
        resource_policy=dict(driver.RESOURCE_POLICY), diagnostic_runtime_pins=runtime,
        prior_sourceterm_plan_pin=dict(pin(driver.SOURCETERM_CONTROL/'PLAN.json'),sha256=driver.SOURCETERM_PLAN_SHA),
        prior_sourceterm_result_pin=dict(pin(driver.SOURCETERM_OUTPUT/'RESULT.json'),sha256=driver.SOURCETERM_RESULT_SHA),
        prior_grouped_plan_pin=dict(pin(driver.GROUPED_CONTROL/'PLAN.json'),sha256=driver.GROUPED_PLAN_SHA),
        prior_grouped_result_pin=dict(pin(driver.GROUPED_OUTPUT/'RESULT.json'),sha256=driver.GROUPED_RESULT_SHA),
        prior_residual_plan_pin=dict(pin(driver.RESIDUAL_CONTROL/'PLAN.json'), sha256=driver.RESIDUAL_PLAN_SHA),
        prior_residual_result_pin=dict(pin(driver.RESIDUAL_OUTPUT/'RESULT.json'), sha256=driver.RESIDUAL_RESULT_SHA),
        support_pins={'residual_readback':dict(pin(driver.RESIDUAL_READBACK),sha256=driver.RESIDUAL_READBACK_SHA),
            'sourceterm_readback':dict(pin(driver.SOURCETERM_READBACK),sha256=driver.SOURCETERM_READBACK_SHA),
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
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_DONORFLOW_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300, fresh_budget_bytes=driver.FRESH_BUDGET_BYTES,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        donorflow_diagnostic=donorflow.parse(source_log(complete() if success else prefix())), diagnostic_error=None,
        donorflow_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_new_runtime_is_separate_from_unchanged_scientific_binding(self):
        plan, bindings = policy()
        before = copy.deepcopy(bindings)
        driver.validate_policy(plan, bindings)
        self.assertEqual(bindings, before)
        self.assertNotEqual(plan['fd_stages']['axial']['runtime_pin'], bindings['runtime']['executable_roles']['Dragon'])
        for key in ('runtime', 'cap', 'stage', 'whole_bool', 'retry', 'auto', 'math', 'source', 'input', 'prior_plan', 'prior_result', 'residual_plan', 'residual_result', 'sealed_reader', 'grouped_plan', 'grouped_result', 'grouped_reader', 'source_plan', 'source_result', 'source_reader', 'old_output'):
            bad, bindings = policy()
            if key == 'runtime': bad['fd_stages']['axial']['runtime_pin'] = bindings['runtime']['executable_roles']['Dragon']
            elif key == 'cap': bad['stage_caps']['axial'] = 21
            elif key == 'stage': bad['engineering_stages'] = ['initial', 'axial']
            elif key == 'whole_bool': bad['whole_seconds'] = True
            elif key == 'retry': bad['no_retry'] = False
            elif key == 'auto': bad['run_automatically'] = True
            elif key == 'math': bad['production_config']['eps_axial'] = 5e-6
            elif key == 'source': bad['source_pins']['donorflow']['path'] = '/other/parser.py'
            elif key == 'input': bad['input_pins']['initial_system.xsm']['path'] = '/other/initial.xsm'
            elif key == 'prior_plan': bad['prior_progress_plan_pin']['sha256'] = 'f'*64
            elif key == 'prior_result': bad['prior_progress_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'residual_plan': bad['prior_residual_plan_pin']['sha256'] = 'f'*64
            elif key == 'residual_result': bad['prior_residual_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'sealed_reader': bad['support_pins']['residual_readback']['sha256'] = 'f'*64
            elif key == 'grouped_plan': bad['prior_grouped_plan_pin']['sha256'] = 'f'*64
            elif key == 'grouped_result': bad['prior_grouped_result_pin']['path'] = '/other/RESULT.json'
            elif key == 'grouped_reader': bad['support_pins']['grouped_readback']['sha256'] = 'f'*64
            elif key == 'source_plan': bad['prior_sourceterm_plan_pin']['sha256']='f'*64
            elif key == 'source_result': bad['prior_sourceterm_result_pin']['path']='/other/RESULT.json'
            elif key == 'source_reader': bad['support_pins']['sourceterm_readback']['sha256']='f'*64
            else: bad['engineering_output'] = str(driver.ALIAS_OUTPUT)
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_policy(bad, bindings)

    def test_stopped_donorflow_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'donorflow_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'donorflow_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('donorflow', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'donorflow': bad['donorflow_diagnostic'] = donorflow.parse(source_log(prefix()))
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
        with tempfile.TemporaryDirectory(prefix='spot-donorflow-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = source_log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_DONORFLOW_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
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

    def test_timeout_keeps_donorflow_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['donorflow_diagnostic']['status'], 'OBSERVED_PARTIAL_DONORFLOW')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_donorflow_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['donorflow_diagnostic'])
        self.assertIn('DonorflowRefusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['donorflow_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-donorflow-fd-'))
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
        self.manifest = dict(schema='A1B2A3_AXIAL_DONORFLOW_FD_STAGE_V1', stage_label='axial', donorflow_plan_pin=planpin,
            predecessor_result_pin=rp, stage=stage, copied_input_pins=self.copied)
        self.manifest_pin = pin(self.context/'axial.FD_manifest.json')
        old_result = dict(status='STOPPED_NO_RETRY', completed_stages=['train','rank','white_tracking','make_route_contract','initial'],
            stopped_stage='axial', plan_pin=pp, successful_output_pins=self.plan['input_pins'])
        checked = dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1', status='PASS_SAVED_BOUNDED_EVIDENCE',
            plan_pin=pp, result_pin=rp, completed_stages=old_result['completed_stages'], execution_status='STOPPED_NO_RETRY', new_native_process_started=False)
        old = {'binding_manifest_pin': bp, 'source_pins': {'driver': pin(fd.ROOT/'validation/axial_material/a1b2a3_bounded_engineering.py')}}
        actual = {'exit_code': 0, 'output': json.dumps(checked)}
        self.tools = dict(schema='A1B2A3_AXIAL_DONORFLOW_PREDECESSOR_VERIFICATION_TOOLS_V1', observed_closed=True,
            original_integer_exit_code=0, actual_terminal_return=actual, actual_tool_returns=[copy.deepcopy(actual)],
            argv=[self.bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
                '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')), '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))])
        reviewpin, reviewtoolpin = pin(fd.BUNDLE/'SOURCE_REVIEW.json'), pin(fd.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        self.review = dict(schema='A1B2A3_AXIAL_DONORFLOW_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins','caps','resource_policy','qualification','fresh_budget_bytes')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_DONORFLOW_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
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
            elif key == 'path': self.manifest['donorflow_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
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


class FreshBudgetTests(NoExecution):
    def test_explicit_budget_required_and_old_caps_unchanged(self):
        plan,bindings=policy();old=copy.deepcopy(driver.pf.CAPS)
        driver.validate_policy(plan,bindings)
        self.assertEqual(driver.FRESH_BUDGET_BYTES,2281701376)
        self.assertEqual(driver.pf.CAPS['fresh_bytes'],2147483648)
        for value in (True,2281701376.,2147483648,2281701377,None):
            bad=copy.deepcopy(plan);bad['fresh_budget_bytes']=value
            with self.subTest(value=value),self.assertRaises(driver.pf.Refusal):driver.validate_policy(bad,bindings)
        self.assertEqual(driver.pf.CAPS,old)

    def full_fixture(self,fresh,*,output=0,source_bytes=0,free_delta=0,history=0,peak=0,elapsed=0):
        temporary=self.stack.enter_context(tempfile.TemporaryDirectory(prefix='donorflow-budget-'))
        root=Path(temporary).resolve();(root/'validation/artifacts').mkdir(parents=True)
        binding=root/'binding.json';binding.write_text('{}');bp=driver.pf.stable_pin(binding)
        old,bundle,future=root/'old',root/'control',root/'out'
        base=types.SimpleNamespace(started=0.,whole_seconds=300,plan={'fresh_budget_bytes':driver.FRESH_BUDGET_BYTES,
             'source_pins':{},'binding_manifest_pin':bp},dependencies=[],bindings={'history':[],'runtime':{'files':{}}},
             roots=[root/'joint'],extra_roots=[old,bundle,future],external=set(),old_bundle=old,bundle=bundle,future=future,work=future,sources=set())
        reserve=driver.OUTPUT_BOUND+driver.SOURCE_BOUND+driver.RECEIPT_RESERVE
        def scan(roots,**kwargs):
            paths=list(roots)
            value=0
            if paths==base.roots:value=fresh-reserve
            elif paths==[future]:value=output
            elif paths==[old,bundle]:value=source_bytes
            elif isinstance(roots,set) and paths:value=history
            return {'bytes':value,'regular_files':0,'ignored_symlinks':0}
        self.stack.enter_context(mock.patch.object(driver,'scan',side_effect=scan))
        self.stack.enter_context(mock.patch.object(driver.pf,'ROOT',root))
        self.stack.enter_context(mock.patch.object(driver.time,'monotonic',return_value=elapsed))
        self.stack.enter_context(mock.patch.object(driver.resource,'getrusage',return_value=types.SimpleNamespace(ru_maxrss=peak)))
        self.stack.enter_context(mock.patch.object(driver.os,'listdir',return_value=[]))
        free=driver.pf.CAPS['cold_reserve_bytes']+driver.FRESH_BUDGET_BYTES+driver.RECEIPT_RESERVE+driver.pf.CAPS['free_floor_bytes']+free_delta
        self.stack.enter_context(mock.patch.object(driver.shutil,'disk_usage',return_value=types.SimpleNamespace(free=free)))
        return base

    def test_full_fresh_exact_boundary_and_explicit_reserves(self):
        for offset in (-1,0):
            with self.subTest(offset=offset),contextlib.ExitStack() as scope:
                original_stack=self.stack;self.stack=scope
                try:
                    base=self.full_fixture(driver.FRESH_BUDGET_BYTES+offset)
                    if offset==0:
                        with self.assertRaises(driver.pf.Refusal):driver.profile_resource_snapshot(base)
                    else:
                        snap=driver.profile_resource_snapshot(base)
                        self.assertEqual(snap['values']['fresh_reserved_bytes'],driver.FRESH_BUDGET_BYTES-1)
                        self.assertEqual(snap['values']['free_after_reserves_bytes'],driver.pf.CAPS['free_floor_bytes'])
                        self.assertEqual(snap['fresh_budget_bytes'],driver.FRESH_BUDGET_BYTES)
                        self.assertEqual(snap['original_fresh_budget_bytes'],2**31)
                finally:self.stack=original_stack

    def test_unrelated_full_resource_failures_are_never_caught_or_waived(self):
        failures=[{'output':driver.OUTPUT_BOUND},{'source_bytes':driver.SOURCE_BOUND-driver.RECEIPT_RESERVE},
                  {'free_delta':-1},{'history':driver.pf.CAPS['history_bytes']},{'peak':512*2**20},{'elapsed':300}]
        for values in failures:
            with self.subTest(values=values),contextlib.ExitStack() as scope:
                original_stack=self.stack;self.stack=scope
                try:
                    base=self.full_fixture(driver.FRESH_BUDGET_BYTES-1,**values)
                    with self.assertRaises(driver.pf.Refusal):driver.profile_resource_snapshot(base)
                finally:self.stack=original_stack

    def test_fd_rejects_missing_old_or_boolean_disk_budget(self):
        # Reuse exact synthetic FD contracts with every process launch prohibited.
        case=FDTests(methodName='test_exact_diagnostic_runtime_preserves_original_binding_and_copies')
        case.setUp()
        try:
            for value in (None,True,2**31,driver.FRESH_BUDGET_BYTES+1):
                case.plan['fresh_budget_bytes']=value
                with self.subTest(value=value),self.assertRaises(fd.FDRefusal):case.check()
        finally:case.doCleanups()

    def test_live_growth_reaches_budget_and_identity_still_refuses(self):
        base=self.full_fixture(driver.FRESH_BUDGET_BYTES-1)
        base.bindings['runtime']['seal']=base.plan['binding_manifest_pin']
        snapshot=driver.profile_resource_snapshot(base)
        self.stack.enter_context(mock.patch.object(driver,'owner_budget',return_value=(0.,0)))
        self.stack.enter_context(mock.patch.object(driver,'future_absent'))
        entries={}
        self.stack.enter_context(mock.patch.object(driver,'inventory',side_effect=lambda p:entries if p==driver.OUT else {}))
        live=driver.LiveResources(base);live.last_full=snapshot
        self.assertTrue(live.check()['checks']['fresh'])
        entries['synthetic-output']=[0,0,0,0,1,0,0]
        with self.assertRaises(driver.pf.Refusal):live.check()
        entries.clear()
        Path(base.plan['binding_manifest_pin']['path']).write_text('[]')
        with self.assertRaises(driver.pf.Refusal):live.check()


if __name__ == '__main__':
    unittest.main()
