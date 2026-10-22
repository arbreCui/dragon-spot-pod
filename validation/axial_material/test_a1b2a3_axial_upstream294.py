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
import a1b2a3_axial_upstream294_readback as upstream294
import test_a1b2a3_axial_donorflow as old_fixture
import test_a1b2a3_axial_upstream297 as previous_fixture
import test_a1b2a3_axial_grouped as fixture
import test_a1b2a3_axial_sourceterm as source_fixture
import a1b2a3_axial_upstream294 as driver
import a1b2a3_axial_upstream294_fd as fd



phase, prefix, inner, complete, pin = fixture.phase, fixture.prefix, fixture.inner, fixture.complete, fixture.pin
NoExecution = fixture.NoExecution


def upstream294_line(row,seq):
    values=dict(row,seq=seq);parts=[]
    for key in upstream294.FIELDS[row['event']]:
        value=values[key]
        if key in upstream294.REAL_FIELDS:
            mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
        parts.append(key+'='+str(value))
    return 'SPOT_UPSTREAM294_V1 '+' '.join(parts)+'\n'

def base_log(events):
    return previous_fixture.source_log(events)


def upstream294_bundle(check,previous):
    it,jt,start=check['it'],check['jt'],check['igbeg'];head=dict(it=it,jt=jt)
    skipped=(previous[1]+1,jt-1) if previous[0]==it and previous[1]+1<jt else (0,0)
    rows=[dict(head,event='BEGIN',igbeg=start,nreg=384,nunk=1800,ngrp=370,nfloor=48,nreg2d=8,
        insb=1,lscal=0,source_slot=7,pre_sweep=1,post_accel=1,active_count=sum(g>=start for g in upstream294.GROUPS),
        has_previous=int(jt>1),recipient_active_count=sum(g>=start for g in upstream294.RECIPIENTS),
        feedback_active_count=sum(g>=start for g in upstream294.FEEDBACK_TARGETS),external_groups=367,
        sampling='DENSE64_PAIR16',previous_printed_it=previous[0],previous_printed_jt=previous[1],
        printed_consecutive=int(previous==(it,jt-1)),skipped_first=skipped[0],skipped_last=skipped[1])]
    template=old_fixture.donor_bundle(dict(check,igbeg=1))
    for g in upstream294.GROUPS:
        gh=dict(head,ig=g)
        if g<start:
            rows.append(dict(gh,event='FROZEN',ir=58,index=172,floor=10,old=0.,new=0.,active=0,source_built=0));continue
        state=copy.deepcopy(next(r for r in template if r['event']=='STATE'));state.update(gh,old=0.,new=0.);rows.append(state)
        net=dict(gh,event='NETWORK')
        for j,d in enumerate([d for d in upstream294.GROUPS if d!=g],1):
            net.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(net)
        for space in ('RAW','MODAL'):
            ext=copy.deepcopy(next(r for r in template if r['event']=='EXTERNAL' and r['space']==space));ext.update(gh);rows.append(ext)
    for g in upstream294.RECIPIENTS:
        gh=dict(head,ig=g,ir=58,index=172,floor=10)
        if g<start:rows.append(dict(gh,event='FEED_FROZEN',active=0,source_built=0));continue
        feed=dict(gh,event='FEED')
        for j,d in enumerate(upstream294.GROUPS,1):
            feed.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(feed)
    for g in upstream294.FEEDBACK_TARGETS:
        gh=dict(head,ig=g,ir=58,index=172,floor=10)
        if g<start:rows.append(dict(gh,event='FEEDBACK_FROZEN',active=0,source_built=0));continue
        feed=dict(gh,event='FEEDBACK')
        for j,d in enumerate(upstream294.FEEDBACK_DONORS,1):
            feed.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(feed)
    rows.append(dict(head,event='END',groups=3,feed_groups=3,feedback_groups=6,feedback_active_count=sum(g>=start for g in upstream294.FEEDBACK_TARGETS),active_count=sum(g>=start for g in upstream294.GROUPS),
        recipient_active_count=sum(g>=start for g in upstream294.RECIPIENTS),coefficient_unchanged=1,capture_ok=1,
        old_matches_previous_new=1,elapsed=check['elapsed']-.00001))
    return rows

def source_log(events,mutate=lambda rows:None):
    base=base_log(events);parsed=upstream294.upstream297.parse(base)
    checks={p['line']:p for p in parsed['upstream300_diagnostic']['upstream303_diagnostic']['upstream306_diagnostic']['upstream_diagnostic']['donorflow_diagnostic']['sourceterm_diagnostic']['grouped_diagnostic']['residual_diagnostic']['events']
        if p['event']=='INNER_CHECK' and upstream294.sampled(p['jt'])}
    mixed,rows=[],[];previous=(0,0)
    for i,line in enumerate(base.splitlines(keepends=True),1):
        if i in checks:
            check=checks[i];part=upstream294_bundle(check,previous);previous=(check['it'],check['jt'])
            rows.extend(part);mixed.extend(part)
        mixed.append(line)
    mutate(rows);seq=0;out=[]
    for row in mixed:
        if isinstance(row,str):out.append(row)
        else:seq+=1;out.append(upstream294_line(row,seq))
    return ''.join(out)

def point_change(rows,jt,old,new):
    for r in rows:
        if r['jt']!=jt:continue
        if r['event']=='STATE':r['old']=old;r['new']=new
        if r['event'] in ('NETWORK','FEED'):
            for j in range(1,3 if r['event']=='NETWORK' else 4):r['j'+str(j)+'_oldflux']=old;r['j'+str(j)+'_newflux']=new

def feedback_log(events):
    """Nonzero feedback with equal consecutive actual flux and signed modal data."""
    def mutate(rows):
        for row in rows:
            if row['event']=='FEEDBACK':
                row.update(j1_xs=1.,j1_old=1.,j1_next=1.,j1_mold=-1.,j1_mnext=-1.,
                    j1_old_k_error=-1.,j1_new_k_error=-1.,
                    j2_xs=.5,j2_old=.5,j2_next=.5,j2_mold=-.5,j2_mnext=-.5,j2_old_k_error=-.5,j2_new_k_error=-.5)
            if row['event']=='EXTERNAL':
                row.update(top2_g=298,top3_g=299,top3_raw_xs=.5)
                sign=1. if row['space']=='RAW' else -1.
                row.update(old_total=3.5*sign,next_total=3.5*sign,lower_old=3.5*sign,lower_next=3.5*sign,
                    top3_old=.5*sign,top3_next=.5*sign)
            if row['event']=='STATE':
                row.update(intergroup=3.5,outside_old=3.5,door=5.25,m_intergroup=-3.5,m_outside_old=-3.5,m_door=-5.25,rhs=-5.25,closure=7.)
    lines=[]
    for line in source_log(events,mutate).splitlines(keepends=True):
        keys=[]
        if line.startswith(('SPOT_DONORFLOW','SPOT_UPSTREAM')):
            if 'event=STATE ' in line:keys=['old','new']
            elif any('event='+event+' ' in line for event in ('NETWORK','FEED','FEEDBACK')):
                keys=re.findall(r'\b(j\d+_(?:oldflux|newflux))=',line)
            elif line.startswith('SPOT_UPSTREAM294') and 'event=EXTERNAL ' in line:
                keys=['top2_raw_old','top2_raw_new','top3_raw_old','top3_raw_new']
        elif line.startswith('SPOT_SOURCETERM') and 'event=RAW ' in line and 'loc=FIXED ' in line and 'moment=1 ' in line:
            keys=['old','new']
        for key in keys:line=re.sub(r' '+key+r'=[^\s]+',' '+key+'=1.0000000000000000E+000',line)
        lines.append(line)
    return ''.join(lines)

def edit_tenth(text,event,key,value,*,jt=1,ig=None):
    lines=text.splitlines(keepends=True)
    index=next(i for i,line in enumerate(lines) if line.startswith('SPOT_UPSTREAM294_V1 ') and
        'event='+event+' ' in line and ' jt='+str(jt)+' ' in line and (ig is None or ' ig='+str(ig)+' ' in line))
    old=lines[index]
    if key in upstream294.REAL_FIELDS:
        mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
    lines[index]=re.sub(r' '+key+r'=[^\s]+',' '+key+'='+str(value),old)
    return ''.join(lines)

class ParserTests(NoExecution):
    def test_feedback_is_external_subset_with_actual_old_and_next_not_added_twice(self):
        report=upstream294.parse(feedback_log(fixture.continuing()))
        self.assertEqual(len(report['consecutive_printed_inner_checks']),1)
        self.assertEqual(report['consecutive_printed_inner_checks'][0]['confirmed_next_feedback_targets'],list(upstream294.FEEDBACK_TARGETS))
        block=report['upstream294_blocks'][0]
        self.assertTrue(block['feedback_external_top_witnesses'])
        for row in block['rows']:
            if row['event']=='STATE':self.assertEqual(row['outside_old'],3.5)
            if row['event']=='FEEDBACK':
                self.assertEqual(row['j1_old'],1.);self.assertEqual(row['j1_mold'],-1.)
        self.assertIn('never add',report['feedback_scope'])
        self.assertFalse(report['scientific_readback_granted'])

    def test_feedback_298_299_witness_is_eighth_not_ninth_or_seventh(self):
        text=feedback_log(fixture.continuing());report=upstream294.parse(text)
        nested=copy.deepcopy(report['upstream297_diagnostic'])
        eighth=nested['upstream300_diagnostic'];seventh=eighth['upstream303_diagnostic']
        for collection in (nested['upstream297_blocks'],seventh['upstream303_blocks']):
            for block in collection:
                for row in block['rows']:
                    if row['event']=='STATE':row['old']=row['new']=9.
        with mock.patch.object(upstream294.upstream297,'parse',return_value=nested):
            self.assertEqual(upstream294.parse(text)['completed_upstream294_blocks'],2)
        for donor in (298,299):
            bad=copy.deepcopy(nested)
            for block in bad['upstream300_diagnostic']['upstream300_blocks']:
                for row in block['rows']:
                    if row['event']=='STATE' and row['ig']==donor:row['old']=2.
            with mock.patch.object(upstream294.upstream297,'parse',return_value=bad):
                with self.assertRaisesRegex(upstream294.Upstream294Refusal,'eighth-stream old and new'):
                    upstream294.parse(text)

    def test_feedback_exact_two_donors_rejects_missing_or_third_fields(self):
        text=feedback_log(fixture.continuing());lines=text.splitlines(keepends=True)
        i=next(i for i,line in enumerate(lines) if line.startswith('SPOT_UPSTREAM294_V1 ') and 'event=FEEDBACK ' in line)
        for changed in (re.sub(r' j2_[^\s]+','',lines[i]),lines[i].rstrip('\n')+' j3_g=300\n'):
            bad=list(lines);bad[i]=changed
            with self.assertRaisesRegex(upstream294.Upstream294Refusal,'malformed upstream294'):
                upstream294.parse(''.join(bad))
        self.assertEqual(upstream294.FEEDBACK_DONORS,(298,299))
        self.assertEqual(sum(k.endswith('_g') for k in upstream294.FIELDS['FEEDBACK']),2)

    def test_feedback_raw_products_shared_donor_and_donor_order_are_strict(self):
        text=feedback_log(fixture.continuing())
        for key,value in [('j1_g',299),('j1_g',301),('j2_g',298),('j2_oldflux',2.),('j2_newflux',2.),('j2_old',math.nextafter(.5,1.)),('j2_next',math.nextafter(.5,1.)),('j2_old_k_error',0.),('j2_new_k_error',0.),('j1_oldflux',2.),('j1_newflux',2.),
                ('j1_old',math.nextafter(1.,2.)),('j1_next',math.nextafter(1.,2.)),
                ('j1_xs',.1),('j1_old_k_error',0.),('j1_new_k_error',0.)]:
            with self.subTest(key=key),self.assertRaises(upstream294.Upstream294Refusal):
                upstream294.parse(edit_tenth(text,'FEEDBACK',key,value))

    def test_feedback_external_membership_coefficients_and_adjacent_modal_are_checked(self):
        text=feedback_log(fixture.continuing())
        bad=edit_tenth(text,'FEEDBACK','j1_xs',2.)
        for key in ('j1_old','j1_next'):bad=edit_tenth(bad,'FEEDBACK',key,2.)
        with self.assertRaisesRegex(upstream294.Upstream294Refusal,'same external source input'):upstream294.parse(bad)
        bad=text
        for key,value in [('j1_mold',-2.),('j1_old_k_error',-2.)]:bad=edit_tenth(bad,'FEEDBACK',key,value,jt=2,ig=295)
        with self.assertRaisesRegex(upstream294.Upstream294Refusal,'feedback predicted'):upstream294.parse(bad)
        bad=edit_tenth(text,'FEEDBACK','j1_k',1.,jt=2,ig=295)
        bad=edit_tenth(bad,'FEEDBACK','j1_old_k_error',-2.,jt=2,ig=295)
        bad=edit_tenth(bad,'FEEDBACK','j1_new_k_error',0.,jt=2,ig=295)
        with self.assertRaisesRegex(upstream294.Upstream294Refusal,'feedback coefficients changed'):upstream294.parse(bad)

    def test_feedback_count_and_inactive_targets_fail_closed(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=297,end=297)
        report=upstream294.parse(source_log(events))
        self.assertEqual(sum(r['event']=='FEEDBACK_FROZEN' for r in report['upstream294_events']),5)
        self.assertEqual(sum(r['event']=='FEEDBACK' for r in report['upstream294_events']),1)
        for event,key,value in [('BEGIN','feedback_active_count',2),('END','feedback_groups',5),
                ('END','feedback_active_count',2),('FEEDBACK_FROZEN','active',1),('FEEDBACK_FROZEN','source_built',1)]:
            with self.subTest(event=event,key=key),self.assertRaises(upstream294.Upstream294Refusal):
                upstream294.parse(edit_tenth(source_log(events),event,key,value))

    def test_complete_observer_is_never_science_or_full_causal_proof(self):
        r=upstream294.parse(source_log(complete()))
        self.assertEqual(r['status'],'OBSERVED_SOLVER_RETURN');self.assertEqual(r['completed_upstream294_blocks'],2)
        for key in ('scientific_readback_granted','physics_qualified','causal_explanation_proven','equation_residual_qualified','neutron_balance_qualified'):
            self.assertFalse(r[key])
        self.assertTrue(any(x.get('old_fit_error',0)>0 for x in r['upstream294_events']))

    def test_sampling_gap_has_no_claimed_cross_gap_propagation(self):
        def mutate(rows):
            point_change(rows,80,1.,1.);point_change(rows,81,1.,1.)
        r=upstream294.parse(source_log(fixture.continuing(81),mutate))
        self.assertEqual(len(r['upstream294_blocks']),67)
        self.assertEqual(r['unobserved_intervals'],[dict(outer=1,first=66,last=79,unobserved=True)])
        self.assertFalse(any(x['inner']==80 for x in r['consecutive_printed_inner_checks']))
        self.assertTrue(any(x['previous_inner']==80 and x['inner']==81 for x in r['consecutive_printed_inner_checks']))

    def test_observable_adjacent_old_new_and_contribution_identity(self):
        r=upstream294.parse(source_log(fixture.continuing()))
        self.assertEqual(len(r['consecutive_printed_inner_checks']),1)
        def mutate(rows):point_change(rows,2,1.,1.)
        with self.assertRaisesRegex(upstream294.Upstream294Refusal,'adjacent printed'):upstream294.parse(source_log(fixture.continuing(),mutate))

    def test_sampling_previous_fields_and_dimensions_refused(self):
        for key,value in [('sampling','ALL'),('external_groups',366),('printed_consecutive',1),('previous_printed_jt',1),
            ('skipped_first',1),('has_previous',1),('source_slot',6),('active_count',2),('recipient_active_count',2),('nreg',383)]:
            def mutate(rows):rows[0][key]=value
            with self.subTest(key=key),self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(source_log(complete(),mutate))

    def test_missing_or_duplicate_frames_and_rows_fail_closed(self):
        text=source_log(fixture.continuing());lines=text.splitlines(keepends=True)
        for event in ('STATE','NETWORK','EXTERNAL','FEED','FEEDBACK','END'):
            bad=list(lines);i=next(i for i,l in enumerate(bad) if l.startswith('SPOT_UPSTREAM294') and 'event='+event+' ' in l);del bad[i]
            seq=0
            for i,l in enumerate(bad):
                if l.startswith('SPOT_UPSTREAM294'):seq+=1;bad[i]=re.sub(r'seq=\d+','seq='+str(seq),l,1)
            with self.subTest(event=event),self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(''.join(bad))
        with self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(base_log(complete()))

    def test_raw_edges_are_exact_not_one_ulp_tolerant(self):
        for event,key,value in [('FEED','j1_old',math.nextafter(0.,1.)),('NETWORK','j1_next',math.nextafter(0.,1.)),
            ('FEED','j1_xs',.1),('NETWORK','j1_g',310),('FEED','j1_oldflux',1.),('FEED','j1_old_k_error',1.)]:
            def mutate(rows):next(r for r in rows if r['event']==event)[key]=value
            with self.subTest(event=event,key=key),self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(source_log(complete(),mutate))

    def test_coefficients_cannot_change_between_captures(self):
        for key in ('mass','total','scat1','scat2','scat3','radial_coefficient','h'):
            def mutate(rows):next(r for r in rows if r['event']=='STATE' and r['it']==2)[key]+=1.
            with self.subTest(key=key),self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(source_log(complete(),mutate))

    def test_external_scope_order_products_and_signed_modal(self):
        r=upstream294.parse(source_log(complete()))
        ext=next(x for x in r['upstream294_events'] if x['event']=='EXTERNAL' and x['space']=='MODAL')
        self.assertNotEqual(ext['top1_old'],ext['top1_raw_xs']*ext['top1_raw_old'])
        for key,value in [('top1_g',292),('top2_g',1),('top1_old',math.nextafter(2.,3.)),('top1_delta',1.),('old_total',4.)]:
            def mutate(rows):next(x for x in rows if x['event']=='EXTERNAL' and x['space']=='RAW')[key]=value
            with self.subTest(key=key),self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(source_log(complete(),mutate))

    def test_feeds_cross_check_visible_ninth_stream_input(self):
        lines=[]
        for line in source_log(complete()).splitlines(keepends=True):
            if line.startswith('SPOT_UPSTREAM297_V1') and 'event=EXTERNAL ' in line and ' ig=295 ' in line:
                for j in (1,2,3):line=re.sub('top'+str(j)+r'_g=\d+','top'+str(j)+'_g='+str(291+j),line)
            lines.append(line)
        with self.assertRaisesRegex(upstream294.Upstream294Refusal,'same downstream source input'):upstream294.parse(''.join(lines))

    def test_inactive_upstream294_and_recipients_have_no_fabricated_source(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=297,end=297)
        r=upstream294.parse(source_log(events))
        self.assertEqual(sum(x['event']=='FROZEN' for x in r['upstream294_events']),3)
        self.assertEqual(sum(x['event']=='FEED_FROZEN' for x in r['upstream294_events']),2)
        def mutate(rows):next(x for x in rows if x['event']=='FEED_FROZEN')['source_built']=1
        with self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(source_log(events,mutate))

    def test_nonfinite_unknown_fields_and_listing_are_not_capture(self):
        text=source_log(complete())
        start=text.index('SPOT_UPSTREAM294_V1 seq=2 ')
        nonfinite=text[:start]+text[start:].replace('modal_old=1.0000000000000000E+000','modal_old=NaN',1)
        unknown=text[:start]+text[start:].replace('event=FEED ','event=FAKE ',1)
        for bad in (text.replace('SPOT_UPSTREAM294_V1','SPOT_UPSTREAM294_V2',1),nonfinite,unknown):
            with self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(bad)
        line=next(l for l in text.splitlines() if l.startswith('SPOT_UPSTREAM294'))
        self.assertEqual(upstream294.parse('0001 '+line+'\n')['event_count'],0)

    def test_partial_tail_and_both_caps_never_grant_science(self):
        text=source_log(fixture.continuing());start=text.index('SPOT_UPSTREAM294_V1 seq=2 ')
        partial=upstream294.parse(text[:start]+'SPOT_UPSTREAM294_V1 seq=2 event=STA')
        self.assertIsNotNone(partial['truncated_final_record']);self.assertFalse(partial['physics_qualified'])
        short=upstream294.parse(source_log(complete())+'SPOT_UPS')
        self.assertIsNotNone(short['truncated_final_record']);self.assertEqual(short['status'],'OBSERVED_PARTIAL_UPSTREAM294')
        for reason in ('BYTE_CAP','EVENT_CAP'):
            cap=text[:start]+'SPOT_UPSTREAM294_V1 seq=2 event=TRACE_LIMIT it=1 jt=1 reason='+reason+'\n'
            with mock.patch.object(upstream294,'MAX_EVENTS',2):r=upstream294.parse(cap)
            self.assertTrue(r['upstream294_trace_limit_observed']);self.assertFalse(r['scientific_readback_granted'])
            if reason=='EVENT_CAP':
                with self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(cap)

    def test_preallocation_total_and_independent_stream_limits(self):
        self.assertEqual(upstream294.MAX_BYTES,32*2**20);self.assertEqual(upstream294.MAX_STREAM_BYTES,4*2**20)
        with self.assertRaisesRegex(upstream294.Upstream294Refusal, 'total log byte limit'):
            upstream294.parse(' '*(upstream294.MAX_BYTES+1))
        text=source_log(complete());r=upstream294.parse(text)
        with mock.patch.object(upstream294,'MAX_STREAM_BYTES',r['observed_upstream294_stream_bytes']-1):
            with self.assertRaises(upstream294.Upstream294Refusal):upstream294.parse(text)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'large.log'
            with p.open('wb') as f:f.truncate(upstream294.MAX_BYTES+1)
            with mock.patch('os.open',side_effect=AssertionError('must refuse before opening')):
                with self.assertRaises(upstream294.donorflow.source.SourcetermRefusal):upstream294.read_log(p)

def policy():
    original, corrected = pin('/old/axial.x2m'), pin(driver.BUNDLE/'decks/axial.x2m')
    bindings = {'prepared_inputs': {'axial.x2m': {'prepared': original}},
        'runtime': {'executable_roles': {'Dragon': pin('/old/Dragon')}},
        'inputs': {'readonly_fd_inputs': []}}
    runtime = {'Dragon': pin(driver.DIAGNOSTIC_RUNTIME/'Dragon', 2),
               'candidate_manifest.json': pin(driver.DIAGNOSTIC_RUNTIME/'candidate_manifest.json', 3)}
    plan = dict(schema=driver.SCHEMA, bundle=str(driver.BUNDLE), engineering_output=str(driver.OUT),
        engineering_stages=['axial'], stage_caps={'axial': 20}, whole_seconds=300, fresh_budget_bytes=driver.FRESH_BUDGET_BYTES, no_retry=True,
        result_metadata_bound_bytes=driver.RESULT_METADATA_BOUND,
        run_automatically=False, workload_budget=1, caps=copy.deepcopy(driver.pf.CAPS),
        production_config=copy.deepcopy(driver.pf.CONFIG), qualification=dict(driver.QUALIFICATION),
        resource_policy=dict(driver.RESOURCE_POLICY), diagnostic_runtime_pins=runtime,
        prior_upstream300_plan_pin=dict(pin(driver.UPSTREAM300_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM300_PLAN_SHA),
        prior_upstream300_result_pin=dict(pin(driver.UPSTREAM300_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM300_RESULT_SHA,size_bytes=driver.UPSTREAM300_RESULT_BYTES),
        prior_upstream297_plan_pin=dict(pin(driver.UPSTREAM297_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM297_PLAN_SHA),
        prior_upstream297_result_pin=dict(pin(driver.UPSTREAM297_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM297_RESULT_SHA,size_bytes=driver.UPSTREAM297_RESULT_BYTES),
        prior_upstream303_plan_pin=dict(pin(driver.UPSTREAM303_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM303_PLAN_SHA),
        prior_upstream303_result_pin=dict(pin(driver.UPSTREAM303_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM303_RESULT_SHA,size_bytes=driver.UPSTREAM303_RESULT_BYTES),
        prior_upstream306_plan_pin=dict(pin(driver.UPSTREAM306_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM306_PLAN_SHA),
        prior_upstream306_result_pin=dict(pin(driver.UPSTREAM306_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM306_RESULT_SHA),
        prior_upstream_plan_pin=dict(pin(driver.UPSTREAM_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM_PLAN_SHA),
        prior_upstream_result_pin=dict(pin(driver.UPSTREAM_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM_RESULT_SHA),
        prior_donorflow_plan_pin=dict(pin(driver.DONORFLOW_CONTROL/'PLAN.json'),sha256=driver.DONORFLOW_PLAN_SHA),
        prior_donorflow_result_pin=dict(pin(driver.DONORFLOW_OUTPUT/'RESULT.json'),sha256=driver.DONORFLOW_RESULT_SHA),
        prior_sourceterm_plan_pin=dict(pin(driver.SOURCETERM_CONTROL/'PLAN.json'),sha256=driver.SOURCETERM_PLAN_SHA),
        prior_sourceterm_result_pin=dict(pin(driver.SOURCETERM_OUTPUT/'RESULT.json'),sha256=driver.SOURCETERM_RESULT_SHA),
        prior_grouped_plan_pin=dict(pin(driver.GROUPED_CONTROL/'PLAN.json'),sha256=driver.GROUPED_PLAN_SHA),
        prior_grouped_result_pin=dict(pin(driver.GROUPED_OUTPUT/'RESULT.json'),sha256=driver.GROUPED_RESULT_SHA),
        prior_residual_plan_pin=dict(pin(driver.RESIDUAL_CONTROL/'PLAN.json'), sha256=driver.RESIDUAL_PLAN_SHA),
        prior_residual_result_pin=dict(pin(driver.RESIDUAL_OUTPUT/'RESULT.json'), sha256=driver.RESIDUAL_RESULT_SHA),
        support_pins={'upstream297_readback':dict(pin(driver.UPSTREAM297_READBACK),sha256=driver.UPSTREAM297_READBACK_SHA),
            'upstream300_readback':dict(pin(driver.UPSTREAM300_READBACK),sha256=driver.UPSTREAM300_READBACK_SHA),
            'upstream303_readback':dict(pin(driver.UPSTREAM303_READBACK),sha256=driver.UPSTREAM303_READBACK_SHA),
            'upstream306_readback':dict(pin(driver.UPSTREAM306_READBACK),sha256=driver.UPSTREAM306_READBACK_SHA),
            'upstream_readback':dict(pin(driver.UPSTREAM_READBACK),sha256=driver.UPSTREAM_READBACK_SHA),
            'donorflow_readback':dict(pin(driver.DONORFLOW_READBACK),sha256=driver.DONORFLOW_READBACK_SHA),
            'residual_readback':dict(pin(driver.RESIDUAL_READBACK),sha256=driver.RESIDUAL_READBACK_SHA),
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
    result = dict(schema=driver.RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_UPSTREAM294_READBACK' if success else 'STOPPED_NO_RETRY',
        completed_stages=['axial'] if success else [], no_retry=True, stage_caps={'axial': 20}, whole_seconds=300, fresh_budget_bytes=driver.FRESH_BUDGET_BYTES,
        elapsed_seconds=21., actual_stages=[{'label': 'context/axial'}],
        partial_outputs_are_not_scientific_checkpoints=not success, failure=None if success else 'wall cap', cleanup_errors=[],
        stage_evidence={} if success else None, scientific_readback={} if success else None,
        axial_output_pin=axial if success else None, output_pins=outputs, copied_input_pins=copied,
        upstream294_diagnostic=upstream294.parse(source_log(complete() if success else prefix())), diagnostic_error=None,
        upstream294_is_not_scientific_acceptance=True, **driver.QUALIFICATION)
    return result, plan, {path: value['identity'] for path, value in outputs.items()}


class DriverTests(NoExecution):
    def test_original_caps_and_all_legacy_roots_remain(self):
        self.assertEqual(driver.pf.CAPS['fresh_bytes'], 2**31)
        self.assertIs(type(driver.FRESH_BUDGET_BYTES), int)
        self.assertEqual(fd.FRESH_BUDGET_BYTES, driver.FRESH_BUDGET_BYTES)
        self.assertEqual(driver.STAGE_CAPS, {'axial': 20})
        self.assertEqual(driver.WHOLE_SECONDS, 300)
        plan, bindings = policy()
        roots = [Path('/synthetic/root'+str(i)) for i in range(87)]
        fake = types.SimpleNamespace(roots=roots, extra_roots=[driver.BUNDLE], external={})
        with mock.patch.object(driver.previous, 'resource_contract', return_value=fake), \
             mock.patch.object(driver.pf, 'read_json', return_value={}), \
             mock.patch.object(driver, 'LiveResources', side_effect=lambda x:x):
            driver.make_resources(plan, {'historical_plan':{}}, 0.)
        for old in ('PROGRESS','RESIDUAL','GROUPED','SOURCETERM','DONORFLOW','UPSTREAM','UPSTREAM306','UPSTREAM303','UPSTREAM300','UPSTREAM297'):
            for kind in ('CONTROL','OUTPUT','RUNTIME'):
                self.assertIn(getattr(driver, old+'_'+kind), fake.all_roots)
        self.assertEqual(fake.roots, roots)

    def prior297_metadata(self):
        pp=dict(pin(driver.UPSTREAM297_CONTROL/'PLAN.json'),sha256=driver.UPSTREAM297_PLAN_SHA)
        rp=dict(pin(driver.UPSTREAM297_OUTPUT/'RESULT.json'),sha256=driver.UPSTREAM297_RESULT_SHA,size_bytes=driver.UPSTREAM297_RESULT_BYTES)
        vp=dict(pin(driver.UPSTREAM297_CONTROL/'VERIFICATION.json'),sha256='7677753eff8e041c8dbc76860f855439b0f7a51fc0d879dcc281ab1624caed22')
        tp=dict(pin(driver.UPSTREAM297_CONTROL/'VERIFY_TOOLS.json'),sha256='a269e40ee2ba686106dad07756f8b8624db941117c0f15f758df748928e9a36b')
        code=dict(pin(driver.UPSTREAM297_CONTROL/'VERIFY_SAVED_COMPACT.py'),sha256='3faa875239347fa20692da21730b75c8e19ed26087f07324a5c867e29d53e60e')
        unexpected=pin(driver.UPSTREAM297_RUNTIME/'nested/support-with-no-special-role.dat')
        evidence=pin(driver.UPSTREAM297_CONTROL/'SOURCE_REVIEW.json')
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,source_review_pin=evidence)
        verification=dict(status='PASS_SAVED_UPSTREAM297_EVIDENCE',execution_status='STOPPED_NO_RETRY',native_started=False,
            stdout_mode='full_readonly_verification_compact_stdout',actual_verifier_process={'returncode':0},
            plan_pin=pp,result_pin=rp,verifier_helper_pin=code)
        actual=dict(exit_code=0,output=json.dumps(verification))
        tools=dict(observed_closed=True,original_integer_exit_code=0,actual_terminal_return=actual,actual_tool_returns=[copy.deepcopy(actual)])
        metadata={pp['path']:{'any_nested_role':{'pin':unexpected}},vp['path']:verification,tp['path']:tools}
        pins={r['path']:r for r in (pp,rp,vp,tp,code,unexpected,evidence)}
        return metadata,pins,result,tools,verification,unexpected,evidence

    def check_prior297(self, mutate=lambda *x:None):
        metadata,pins,result,tools,verification,unexpected,evidence=self.prior297_metadata()
        mutate(pins,result,tools,verification)
        verified=[]
        with mock.patch.object(driver.pf,'stable_pin',side_effect=lambda path,expected=None:pins[str(path)]), \
             mock.patch.object(driver.pf,'read_json',side_effect=lambda p:metadata[p['path']]), \
             mock.patch.object(driver,'read_result',return_value=result), \
             mock.patch.object(driver.pf,'verify_pins',side_effect=lambda p:verified.extend(p)):
            pp,rp,support=driver.prior_upstream297_pins()
        return {v['path']:v for v in support.values()},verified,unexpected,evidence

    def test_prior297_closure_includes_arbitrary_nested_dependency_and_source_review(self):
        support,verified,unexpected,evidence=self.check_prior297()
        self.assertEqual(support[unexpected['path']],unexpected)
        self.assertEqual(support[evidence['path']],evidence)
        self.assertEqual({r['path'] for r in verified},set(support))
        self.assertEqual(len(support),7)

    def test_prior297_rejects_forged_status_tool_exit_and_helper(self):
        def change(key):
            def mutate(pins,result,tools,verification):
                if key=='science':result['scientific_readback']={'status':'PASS'}
                elif key=='stopped':result['status']='PASS'
                elif key=='closed':tools['observed_closed']=False
                elif key=='bool_exit':tools['original_integer_exit_code']=True
                elif key=='terminal':tools['actual_terminal_return']['exit_code']=1
                elif key=='child':verification['actual_verifier_process']['returncode']=1
                elif key=='helper':verification['verifier_helper_pin']['path']='/decoy/VERIFY_SAVED_COMPACT.py'
                else:verification['result_pin']=dict(verification['result_pin'],sha256='f'*64)
            return mutate
        for key in ('science','stopped','closed','bool_exit','terminal','child','helper','result'):
            with self.subTest(key=key),self.assertRaises(driver.pf.Refusal):self.check_prior297(change(key))

    def test_result_only_metadata_limit_is_exact_and_typed(self):
        for value in (True, float(driver.RESULT_METADATA_BOUND), driver.RESULT_METADATA_BOUND-1,
                      driver.RESULT_METADATA_BOUND+1, None):
            plan, bindings = policy(); plan['result_metadata_bound_bytes'] = value
            with self.subTest(value=value), self.assertRaises(driver.pf.Refusal):
                driver.validate_policy(plan, bindings)

    def test_prior_donorflow_binding_and_explicit_disk_budget_required(self):
        for role in ('prior_upstream297_plan_pin','prior_upstream297_result_pin','prior_upstream300_plan_pin','prior_upstream300_result_pin','upstream297_readback','upstream300_readback','prior_upstream303_plan_pin','prior_upstream303_result_pin','prior_upstream306_plan_pin','prior_upstream306_result_pin','upstream303_readback','upstream306_readback','prior_upstream_plan_pin','prior_upstream_result_pin','upstream_readback','prior_donorflow_plan_pin','prior_donorflow_result_pin','donorflow_readback'):
            plan,bindings=policy()
            row=plan['support_pins'][role] if role.endswith('_readback') else plan[role]
            row['sha256']='f'*64
            with self.subTest(role=role),self.assertRaises(driver.pf.Refusal):driver.validate_policy(plan,bindings)
        for value in (True,float(driver.FRESH_BUDGET_BYTES),driver.FRESH_BUDGET_BYTES-1,driver.FRESH_BUDGET_BYTES+1,None):
            plan,bindings=policy();plan['fresh_budget_bytes']=value
            with self.subTest(value=value),self.assertRaises(driver.pf.Refusal):driver.validate_policy(plan,bindings)
        self.assertEqual(driver.pf.CAPS['fresh_bytes'],2**31)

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
            elif key == 'source': bad['source_pins']['upstream294']['path'] = '/other/parser.py'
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

    def test_stopped_upstream294_never_authorizes_scientific_claims(self):
        result, plan, entries = result_fixture()
        driver.validate_result(result, plan, entries)
        for key in ('completed_stages', 'scientific_readback', 'stage_evidence', 'axial_output_pin', 'physics_qualified', 'upstream294_is_not_scientific_acceptance'):
            bad = copy.deepcopy(result)
            bad[key] = ['axial'] if key == 'completed_stages' else True if key == 'physics_qualified' else False if key == 'upstream294_is_not_scientific_acceptance' else {'status': 'PASS'}
            with self.subTest(key=key), self.assertRaises(driver.pf.Refusal): driver.validate_result(bad, plan, entries)

    def test_claimed_success_requires_actual_return_and_complete_science(self):
        result, plan, entries = result_fixture(True)
        driver.validate_result(result, plan, entries)
        for key in ('upstream294', 'diagnostic_error', 'record', 'failure', 'readback', 'whole', 'retry'):
            bad = copy.deepcopy(result)
            if key == 'upstream294': bad['upstream294_diagnostic'] = upstream294.parse(source_log(prefix()))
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
        with tempfile.TemporaryDirectory(prefix='spot-upstream294-pure-') as temporary:
            base = Path(temporary).resolve(); source = base/'old'; source.mkdir()
            inputs = {}
            for name in driver.INPUT_NAMES:
                path = source/name; path.write_bytes(('old scientific input '+name).encode())
                inputs[name] = driver.pf.stable_pin(path)
            out = base/'new'; context = out/'context'; calls = []
            plan = dict(input_pins=inputs, original_deck_pin={}, corrected_deck_pin={}, alias_contract={}, predecessor_result_pin={})
            runner = types.SimpleNamespace(records=[])
            text = source_log(complete() if after_readback else prefix())
            if malformed: text += 'SPOT_UPSTREAM294_V1 seq=999 event=FAKE it=0 jt=0 ig=0\n'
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

    def test_timeout_keeps_upstream294_but_never_retries_or_reruns_initialization(self):
        result, calls = self.synthetic_run()
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['status'], 'STOPPED_NO_RETRY')
        self.assertEqual(result['upstream294_diagnostic']['status'], 'OBSERVED_PARTIAL_UPSTREAM294')
        self.assertIsNone(result['scientific_readback'])
        self.assertEqual(result['completed_stages'], [])

    def test_malformed_upstream294_is_preserved_as_error_and_never_science(self):
        result, calls = self.synthetic_run(malformed=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertIsNone(result['upstream294_diagnostic'])
        self.assertIn('Upstream294Refusal', result['diagnostic_error'])
        self.assertEqual(result['completed_stages'], [])

    def test_postreadback_resource_failure_discards_every_scientific_claim(self):
        result, calls = self.synthetic_run(after_readback=True)
        self.assertEqual(calls, [('axial', 20)])
        self.assertEqual(result['upstream294_diagnostic']['status'], 'OBSERVED_SOLVER_RETURN')
        for key in ('stage_evidence', 'scientific_readback', 'axial_output_pin'): self.assertIsNone(result[key])
        self.assertEqual(result['completed_stages'], [])


class ResultMetadataTests(NoExecution):
    def setUp(self):
        super().setUp()
        self.directory = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-upstream294-result-'))).resolve()
        self.path = self.directory/'RESULT.json'
        self.stack.enter_context(mock.patch.object(driver, 'RESULT', self.path))

    def write(self, raw=b'{"saved":true}'):
        self.path.write_bytes(raw)
        return driver.pf.stable_pin(self.path)

    def test_real_result_above_sixteen_mib_reads_without_changing_generic_loader(self):
        original = driver.pf.read_json
        row = self.write(b'{"saved":true}'+b' '*(16*2**20))
        self.assertGreater(row['size_bytes'], 16*2**20)
        self.assertEqual(driver.read_result(row), {'saved': True})
        self.assertIs(driver.pf.read_json, original)
        with self.assertRaisesRegex(driver.pf.Refusal, 'metadata too large'):
            original(row)

    def test_only_fixed_result_path_is_allowed_even_with_valid_content(self):
        row = self.write()
        other = self.directory/'PLAN.json'; other.write_bytes(self.path.read_bytes())
        with self.assertRaisesRegex(driver.pf.Refusal, 'fixed saved-result path'):
            driver.read_result(driver.pf.stable_pin(other))
        self.assertEqual(driver.read_result(row), {'saved': True})

    def test_bound_is_strict_and_refuses_before_open(self):
        row = self.write()
        for size in (True, 0, -1, float(row['size_bytes']), driver.RESULT_METADATA_BOUND,
                     driver.RESULT_METADATA_BOUND+1):
            with self.subTest(size=size), mock.patch.object(os, 'open', side_effect=AssertionError('must refuse before open')):
                with self.assertRaisesRegex(driver.pf.Refusal, 'bounded saved-result metadata size'):
                    driver.read_result(dict(row, size_bytes=size))

    def test_three_exact_prior_results_require_original_sha_and_length(self):
        row = self.write()
        for role in ('UPSTREAM303', 'UPSTREAM300', 'UPSTREAM297'):
            prior = self.directory/role; prior.mkdir()
            path = prior/'RESULT.json'; path.write_bytes(self.path.read_bytes())
            saved = driver.pf.stable_pin(path)
            with self.subTest(role=role), mock.patch.object(driver, role+'_OUTPUT', prior):
                with self.assertRaisesRegex(driver.pf.Refusal, 'exact prior saved result bytes'):
                    driver.read_result(saved)
                for bad in (dict(saved, sha256=getattr(driver,role+'_RESULT_SHA')),
                            dict(saved, size_bytes=getattr(driver,role+'_RESULT_BYTES'))):
                    with self.assertRaisesRegex(driver.pf.Refusal, 'exact prior saved result bytes'):
                        driver.read_result(bad)

    def test_three_prior_reader_routes_accept_exact_synthetic_large_pins(self):
        # Pure fixture: substitute only this module's three constants for each
        # predecessor; no historical input or shared loader is changed.
        row = self.write(b'{"saved":true}'+b' '*(16*2**20))
        generic_loader = driver.pf.read_json
        for role in ('UPSTREAM303', 'UPSTREAM300', 'UPSTREAM297'):
            with self.subTest(role=role), contextlib.ExitStack() as stack:
                stack.enter_context(mock.patch.object(driver, 'RESULT', self.directory/'unused.json'))
                stack.enter_context(mock.patch.object(driver, role+'_OUTPUT', self.directory))
                stack.enter_context(mock.patch.object(driver, role+'_RESULT_SHA', row['sha256']))
                stack.enter_context(mock.patch.object(driver, role+'_RESULT_BYTES', row['size_bytes']))
                self.assertEqual(driver.read_result(row), {'saved': True})
                self.assertIs(driver.pf.read_json, generic_loader)
                with self.assertRaisesRegex(driver.pf.Refusal, 'metadata too large'):
                    generic_loader(row)

    def test_current_identity_length_hash_and_symlink_are_required(self):
        row = self.write()
        variants = [dict(row, sha256='f'*64), dict(row, size_bytes=row['size_bytes']+1)]
        changed = copy.deepcopy(row); changed['identity'][-1] += 1; variants.append(changed)
        for bad in variants:
            with self.subTest(pin=bad), self.assertRaises(driver.pf.Refusal): driver.read_result(bad)
        self.path.unlink(); target=self.directory/'target.json'; target.write_bytes(b'{"saved":true}')
        self.path.symlink_to(target)
        with self.assertRaisesRegex(driver.pf.Refusal, 'symlink'): driver.read_result(row)

    def test_second_open_identity_is_checked_independently(self):
        row = self.write()
        # The initial stable-pin hash cannot replace the bounded read's own FD checks.
        with mock.patch.object(driver.pf, 'stable_pin', return_value=row):
            other = self.directory/'replacement'; other.write_bytes(b'{"saved":false}')
            other.replace(self.path)
            with self.assertRaisesRegex(driver.pf.Refusal, 'result metadata open changed'):
                driver.read_result(row)

    def test_bounded_reread_checks_eof_identity_and_sha_again(self):
        row = self.write(); changed = list(row['identity']); changed[-1] += 1
        with mock.patch.object(driver.pf, 'stable_pin', return_value=row), \
             mock.patch.object(driver.pf, 'identity', side_effect=[row['identity'], changed]):
            with self.assertRaisesRegex(driver.pf.Refusal, 'result metadata EOF changed'):
                driver.read_result(row)
        bad = dict(row, sha256='f'*64)
        with mock.patch.object(driver.pf, 'stable_pin', return_value=bad):
            with self.assertRaisesRegex(driver.pf.Refusal, 'result metadata changed'):
                driver.read_result(bad)


class FDTests(NoExecution):
    def setUp(self):
        super().setUp()
        temporary = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot-upstream294-fd-'))
        self.context = Path(temporary).resolve()/'context'; self.context.mkdir()
        self.stack.enter_context(mock.patch.object(fd, 'CONTEXT', self.context))
        self.stack.enter_context(mock.patch.dict(os.environ, fd.ENVIRONMENT, clear=True))
        self.stack.enter_context(mock.patch.object(sys, 'dont_write_bytecode', True))
        self.stack.enter_context(mock.patch.object(fd, 'verify'))
        self.stack.enter_context(mock.patch.object(fd, 'check_current'))
        pp, rp = pin(fd.PREDECESSOR_CONTROL/'PLAN.json'), pin(fd.PREDECESSOR_OUTPUT/'RESULT.json')
        pp['sha256'], rp['sha256'] = fd.PREDECESSOR_PLAN_SHA, fd.PREDECESSOR_RESULT_SHA
        vp, tp = pin(fd.VERIFICATION_CONTROL/'PREDECESSOR_VERIFICATION.json'), pin(fd.VERIFICATION_CONTROL/'PREDECESSOR_VERIFICATION_TOOLS.json')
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
        self.manifest = dict(schema='A1B2A3_AXIAL_UPSTREAM294_FD_STAGE_V1', stage_label='axial', upstream294_plan_pin=planpin,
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
        self.review = dict(schema='A1B2A3_AXIAL_UPSTREAM294_SOURCE_REVIEW_V1', status='PASS_SOURCE_ONLY', source_only=True,
            native_started=False, failure=None, plan_pin=planpin,
            **{key: copy.deepcopy(self.plan[key]) for key in ('source_pins','caps','resource_policy','qualification','fresh_budget_bytes','result_metadata_bound_bytes')})
        self.reviewtools = dict(schema='A1B2A3_AXIAL_UPSTREAM294_SOURCE_REVIEW_TOOLS_V1', observed_closed=True, original_integer_exit_code=0,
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

    def test_result_only_metadata_limit_and_source_review_must_agree(self):
        for value in (True, float(fd.RESULT_METADATA_BOUND), fd.RESULT_METADATA_BOUND-1,
                      fd.RESULT_METADATA_BOUND+1, None):
            self.plan['result_metadata_bound_bytes'] = value
            with self.subTest(value=value), self.assertRaises(fd.FDRefusal): self.check()
        self.plan['result_metadata_bound_bytes'] = fd.RESULT_METADATA_BOUND
        self.review['result_metadata_bound_bytes'] = 16*2**20
        with self.assertRaises(fd.FDRefusal): self.check()
        self.review.pop('result_metadata_bound_bytes')
        with self.assertRaises(fd.FDRefusal): self.check()

    def test_prior_donorflow_and_reused_original_receipt_cannot_be_relabelled(self):
        self.assertEqual(fd.VERIFICATION_CONTROL,fd.DONORFLOW_CONTROL)
        for role in ('prior_upstream297_plan_pin','prior_upstream297_result_pin','prior_upstream300_plan_pin','prior_upstream300_result_pin','prior_upstream303_plan_pin','prior_upstream303_result_pin','prior_upstream306_plan_pin','prior_upstream306_result_pin','prior_upstream_plan_pin','prior_upstream_result_pin','prior_donorflow_plan_pin','prior_donorflow_result_pin'):
            original=copy.deepcopy(self.plan[role]);self.plan[role]['sha256']='f'*64
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):self.check()
            self.plan[role]=original
        for role in ('upstream297_readback','upstream300_readback','upstream303_readback','upstream306_readback','upstream_readback','donorflow_readback'):
            original=self.plan['support_pins'][role]['sha256']
            self.plan['support_pins'][role]['sha256']='f'*64
            with self.subTest(role=role),self.assertRaises(fd.FDRefusal):self.check()
            self.plan['support_pins'][role]['sha256']=original
        self.tools['schema']='A1B2A3_AXIAL_UPSTREAM294_PREDECESSOR_VERIFICATION_TOOLS_V1'
        with self.assertRaises(fd.FDRefusal):self.check()
        self.tools['schema']='A1B2A3_AXIAL_DONORFLOW_PREDECESSOR_VERIFICATION_TOOLS_V1'
        self.plan['predecessor_verification_pin']['path']=str(fd.BUNDLE/'PREDECESSOR_VERIFICATION.json')
        with self.assertRaises(fd.FDRefusal):self.check()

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
            elif key == 'path': self.manifest['upstream294_plan_pin']['path'] = str(driver.ALIAS_CONTROL/'PLAN.json')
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
