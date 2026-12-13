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
import a1b2a3_axial_upstream279_readback as upstream279
import test_a1b2a3_axial_donorflow as old_fixture
import test_a1b2a3_axial_upstream282 as previous_fixture
import test_a1b2a3_axial_grouped as fixture
import test_a1b2a3_axial_sourceterm as source_fixture



phase, prefix, inner, complete, pin = fixture.phase, fixture.prefix, fixture.inner, fixture.complete, fixture.pin
class NoExecution(fixture.NoExecution):
    def setUp(self):
        super().setUp()
        for name in ('fork', 'forkpty', 'posix_spawn', 'posix_spawnp'):
            if hasattr(os, name):
                self.stack.enter_context(mock.patch.object(os, name, side_effect=AssertionError('process forbidden in upstream279 pure test')))



def upstream279_line(row,seq):
    values=dict(row,seq=seq);parts=[]
    for key in upstream279.FIELDS[row['event']]:
        value=values[key]
        if key in upstream279.REAL_FIELDS:
            mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
        parts.append(key+'='+str(value))
    return 'SPOT_UPSTREAM279_V1 '+' '.join(parts)+'\n'

def base_log(events):
    return previous_fixture.source_log(events)


def upstream279_bundle(check,previous):
    it,jt,start=check['it'],check['jt'],check['igbeg'];head=dict(it=it,jt=jt)
    skipped=(previous[1]+1,jt-1) if previous[0]==it and previous[1]+1<jt else (0,0)
    rows=[dict(head,event='BEGIN',igbeg=start,nreg=384,nunk=1800,ngrp=370,nfloor=48,nreg2d=8,
        insb=1,lscal=0,source_slot=7,pre_sweep=1,post_accel=1,active_count=sum(g>=start for g in upstream279.GROUPS),
        has_previous=int(jt>1),recipient_active_count=sum(g>=start for g in upstream279.RECIPIENTS),
        feedback_active_count=sum(g>=start for g in upstream279.FEEDBACK_TARGETS),external_groups=367,
        sampling='DENSE64_PAIR16',previous_printed_it=previous[0],previous_printed_jt=previous[1],
        printed_consecutive=int(previous==(it,jt-1)),skipped_first=skipped[0],skipped_last=skipped[1])]
    template=old_fixture.donor_bundle(dict(check,igbeg=1))
    for g in upstream279.GROUPS:
        gh=dict(head,ig=g)
        if g<start:
            rows.append(dict(gh,event='FROZEN',ir=58,index=172,floor=10,old=0.,new=0.,active=0,source_built=0));continue
        state=copy.deepcopy(next(r for r in template if r['event']=='STATE'));state.update(gh,old=0.,new=0.);rows.append(state)
        net=dict(gh,event='NETWORK')
        for j,d in enumerate([d for d in upstream279.GROUPS if d!=g],1):
            net.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(net)
        for space in ('RAW','MODAL'):
            ext=copy.deepcopy(next(r for r in template if r['event']=='EXTERNAL' and r['space']==space));ext.update(gh);rows.append(ext)
    for g in upstream279.RECIPIENTS:
        gh=dict(head,ig=g,ir=58,index=172,floor=10)
        if g<start:rows.append(dict(gh,event='FEED_FROZEN',active=0,source_built=0));continue
        feed=dict(gh,event='FEED')
        for j,d in enumerate(upstream279.GROUPS,1):
            feed.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(feed)
    for g in upstream279.FEEDBACK_TARGETS:
        gh=dict(head,ig=g,ir=58,index=172,floor=10)
        if g<start:rows.append(dict(gh,event='FEEDBACK_FROZEN',active=0,source_built=0));continue
        feed=dict(gh,event='FEEDBACK')
        for j,d in enumerate(upstream279.FEEDBACK_DONORS,1):
            feed.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(feed)
    rows.append(dict(head,event='END',groups=3,feed_groups=3,feedback_groups=6,feedback_active_count=sum(g>=start for g in upstream279.FEEDBACK_TARGETS),active_count=sum(g>=start for g in upstream279.GROUPS),
        recipient_active_count=sum(g>=start for g in upstream279.RECIPIENTS),coefficient_unchanged=1,capture_ok=1,
        old_matches_previous_new=1,elapsed=check['elapsed']-.00001))
    return rows

def source_log(events,mutate=lambda rows:None):
    base=base_log(events);parsed=upstream279.upstream282.parse(base)
    checks={p['line']:p for p in parsed['upstream285_diagnostic']['upstream288_diagnostic']['upstream291_diagnostic']['upstream294_diagnostic']['upstream297_diagnostic']['upstream300_diagnostic']['upstream303_diagnostic']['upstream306_diagnostic']['upstream_diagnostic']['donorflow_diagnostic']['sourceterm_diagnostic']['grouped_diagnostic']['residual_diagnostic']['events']
        if p['event']=='INNER_CHECK' and upstream279.sampled(p['jt'])}
    mixed,rows=[],[];previous=(0,0)
    for i,line in enumerate(base.splitlines(keepends=True),1):
        if i in checks:
            check=checks[i];part=upstream279_bundle(check,previous);previous=(check['it'],check['jt'])
            rows.extend(part);mixed.extend(part)
        mixed.append(line)
    mutate(rows);seq=0;out=[]
    for row in mixed:
        if isinstance(row,str):out.append(row)
        else:seq+=1;out.append(upstream279_line(row,seq))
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
                row.update(top2_g=283,top3_g=284,top3_raw_xs=.5)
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
            elif line.startswith('SPOT_UPSTREAM279') and 'event=EXTERNAL ' in line:
                keys=['top2_raw_old','top2_raw_new','top3_raw_old','top3_raw_new']
        elif line.startswith('SPOT_SOURCETERM') and 'event=RAW ' in line and 'loc=FIXED ' in line and 'moment=1 ' in line:
            keys=['old','new']
        for key in keys:line=re.sub(r' '+key+r'=[^\s]+',' '+key+'=1.0000000000000000E+000',line)
        lines.append(line)
    return ''.join(lines)

def edit_twelfth(text,event,key,value,*,jt=1,ig=None):
    lines=text.splitlines(keepends=True)
    index=next(i for i,line in enumerate(lines) if line.startswith('SPOT_UPSTREAM279_V1 ') and
        'event='+event+' ' in line and ' jt='+str(jt)+' ' in line and (ig is None or ' ig='+str(ig)+' ' in line))
    old=lines[index]
    if key in upstream279.REAL_FIELDS:
        mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
    lines[index]=re.sub(r' '+key+r'=[^\s]+',' '+key+'='+str(value),old)
    return ''.join(lines)

class ParserTests(NoExecution):
    def test_feedback_is_external_subset_with_actual_old_and_next_not_added_twice(self):
        report=upstream279.parse(feedback_log(fixture.continuing()))
        self.assertEqual(len(report['consecutive_printed_inner_checks']),1)
        self.assertEqual(report['consecutive_printed_inner_checks'][0]['confirmed_next_feedback_targets'],list(upstream279.FEEDBACK_TARGETS))
        block=report['upstream279_blocks'][0]
        self.assertTrue(block['feedback_external_top_witnesses'])
        for row in block['rows']:
            if row['event']=='STATE':self.assertEqual(row['outside_old'],3.5)
            if row['event']=='FEEDBACK':
                self.assertEqual(row['j1_old'],1.);self.assertEqual(row['j1_mold'],-1.)
        self.assertIn('never add',report['feedback_scope'])
        self.assertFalse(report['scientific_readback_granted'])

    def test_feedback_286_287_witness_is_twelfth_not_thirteenth_or_eleventh(self):
        text=feedback_log(fixture.continuing());report=upstream279.parse(text)
        nested=copy.deepcopy(report['upstream282_diagnostic'])
        tenth=nested['upstream285_diagnostic'];ninth=tenth['upstream288_diagnostic']
        for collection in (nested['upstream282_blocks'],ninth['upstream288_blocks']):
            for block in collection:
                for row in block['rows']:
                    if row['event']=='STATE':row['old']=row['new']=9.
        with mock.patch.object(upstream279.upstream282,'parse',return_value=nested):
            self.assertEqual(upstream279.parse(text)['completed_upstream279_blocks'],2)
        for donor in (283,284):
            bad=copy.deepcopy(nested)
            for block in bad['upstream285_diagnostic']['upstream285_blocks']:
                for row in block['rows']:
                    if row['event']=='STATE' and row['ig']==donor:row['old']=2.
            with mock.patch.object(upstream279.upstream282,'parse',return_value=bad):
                with self.assertRaisesRegex(upstream279.Upstream279Refusal,'thirteenth-stream old and new'):
                    upstream279.parse(text)

    def test_feedback_exact_two_donors_rejects_missing_or_third_fields(self):
        text=feedback_log(fixture.continuing());lines=text.splitlines(keepends=True)
        i=next(i for i,line in enumerate(lines) if line.startswith('SPOT_UPSTREAM279_V1 ') and 'event=FEEDBACK ' in line)
        for changed in (re.sub(r' j2_[^\s]+','',lines[i]),lines[i].rstrip('\n')+' j3_g=300\n'):
            bad=list(lines);bad[i]=changed
            with self.assertRaisesRegex(upstream279.Upstream279Refusal,'malformed upstream279'):
                upstream279.parse(''.join(bad))
        self.assertEqual(upstream279.FEEDBACK_DONORS,(283,284))
        self.assertEqual(sum(k.endswith('_g') for k in upstream279.FIELDS['FEEDBACK']),2)

    def test_feedback_raw_products_shared_donor_and_donor_order_are_strict(self):
        text=feedback_log(fixture.continuing())
        for key,value in [('j1_g',284),('j1_g',301),('j2_g',283),('j2_oldflux',2.),('j2_newflux',2.),('j2_old',math.nextafter(.5,1.)),('j2_next',math.nextafter(.5,1.)),('j2_old_k_error',0.),('j2_new_k_error',0.),('j1_oldflux',2.),('j1_newflux',2.),
                ('j1_old',math.nextafter(1.,2.)),('j1_next',math.nextafter(1.,2.)),
                ('j1_xs',.1),('j1_old_k_error',0.),('j1_new_k_error',0.)]:
            with self.subTest(key=key),self.assertRaises(upstream279.Upstream279Refusal):
                upstream279.parse(edit_twelfth(text,'FEEDBACK',key,value))

    def test_feedback_external_membership_coefficients_and_adjacent_modal_are_checked(self):
        text=feedback_log(fixture.continuing())
        bad=edit_twelfth(text,'FEEDBACK','j1_xs',2.)
        for key in ('j1_old','j1_next'):bad=edit_twelfth(bad,'FEEDBACK',key,2.)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal,'same external source input'):upstream279.parse(bad)
        bad=text
        for key,value in [('j1_mold',-2.),('j1_old_k_error',-2.)]:bad=edit_twelfth(bad,'FEEDBACK',key,value,jt=2,ig=280)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal,'feedback predicted'):upstream279.parse(bad)
        bad=edit_twelfth(text,'FEEDBACK','j1_k',1.,jt=2,ig=280)
        bad=edit_twelfth(bad,'FEEDBACK','j1_old_k_error',-2.,jt=2,ig=280)
        bad=edit_twelfth(bad,'FEEDBACK','j1_new_k_error',0.,jt=2,ig=280)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal,'feedback coefficients changed'):upstream279.parse(bad)

    def test_feedback_count_and_inactive_targets_fail_closed(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=282,end=282)
        report=upstream279.parse(source_log(events))
        self.assertEqual(sum(r['event']=='FEEDBACK_FROZEN' for r in report['upstream279_events']),5)
        self.assertEqual(sum(r['event']=='FEEDBACK' for r in report['upstream279_events']),1)
        for event,key,value in [('BEGIN','feedback_active_count',2),('END','feedback_groups',5),
                ('END','feedback_active_count',2),('FEEDBACK_FROZEN','active',1),('FEEDBACK_FROZEN','source_built',1)]:
            with self.subTest(event=event,key=key),self.assertRaises(upstream279.Upstream279Refusal):
                upstream279.parse(edit_twelfth(source_log(events),event,key,value))

    def test_complete_observer_is_never_science_or_full_causal_proof(self):
        r=upstream279.parse(source_log(complete()))
        self.assertEqual(r['status'],'OBSERVED_SOLVER_RETURN');self.assertEqual(r['completed_upstream279_blocks'],2)
        for key in ('scientific_readback_granted','physics_qualified','causal_explanation_proven','equation_residual_qualified','neutron_balance_qualified'):
            self.assertFalse(r[key])
        self.assertTrue(any(x.get('old_fit_error',0)>0 for x in r['upstream279_events']))

    def test_sampling_gap_has_no_claimed_cross_gap_propagation(self):
        def mutate(rows):
            point_change(rows,80,1.,1.);point_change(rows,81,1.,1.)
        r=upstream279.parse(source_log(fixture.continuing(81),mutate))
        self.assertEqual(len(r['upstream279_blocks']),67)
        self.assertEqual(r['unobserved_intervals'],[dict(outer=1,first=66,last=79,unobserved=True)])
        self.assertFalse(any(x['inner']==80 for x in r['consecutive_printed_inner_checks']))
        self.assertTrue(any(x['previous_inner']==80 and x['inner']==81 for x in r['consecutive_printed_inner_checks']))

    def test_observable_adjacent_old_new_and_contribution_identity(self):
        r=upstream279.parse(source_log(fixture.continuing()))
        self.assertEqual(len(r['consecutive_printed_inner_checks']),1)
        def mutate(rows):point_change(rows,2,1.,1.)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal,'adjacent printed'):upstream279.parse(source_log(fixture.continuing(),mutate))

    def test_sampling_previous_fields_and_dimensions_refused(self):
        for key,value in [('sampling','ALL'),('external_groups',366),('printed_consecutive',1),('previous_printed_jt',1),
            ('skipped_first',1),('has_previous',1),('source_slot',6),('active_count',2),('recipient_active_count',2),('nreg',383)]:
            def mutate(rows):rows[0][key]=value
            with self.subTest(key=key),self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(source_log(complete(),mutate))

    def test_missing_or_duplicate_frames_and_rows_fail_closed(self):
        text=source_log(fixture.continuing());lines=text.splitlines(keepends=True)
        for event in ('STATE','NETWORK','EXTERNAL','FEED','FEEDBACK','END'):
            bad=list(lines);i=next(i for i,l in enumerate(bad) if l.startswith('SPOT_UPSTREAM279') and 'event='+event+' ' in l);del bad[i]
            seq=0
            for i,l in enumerate(bad):
                if l.startswith('SPOT_UPSTREAM279'):seq+=1;bad[i]=re.sub(r'seq=\d+','seq='+str(seq),l,1)
            with self.subTest(event=event),self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(''.join(bad))
        with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(base_log(complete()))

    def test_zero_raw_feed_keeps_nonzero_recipient_modal_contribution(self):
        # A fixed-point zero XS must not erase the other seven radial regions.
        def mutate(rows):
            for row in rows:
                if row['event']=='FEED' and row['ig']==282:
                    state=next(r for r in rows if r['event']=='STATE' and r['ig']==277 and r['jt']==row['jt'] and r['it']==row['it'])
                    row.update(j1_xs=0.,j1_old=0.,j1_next=0.,j1_k=.25,
                        j1_mold=.25,j1_mnext=.25,j1_old_k_error=.25-.25*state['modal_old'],j1_new_k_error=.25-.25*state['modal_new'])
        text=source_log(fixture.continuing(),mutate);report=upstream279.parse(text)
        rows=[r for r in report['upstream279_events'] if r['event']=='FEED' and r['ig']==282]
        self.assertEqual(len(rows),2)
        for row in rows:self.assertEqual(row['j1_old'],0.);self.assertNotEqual(row['j1_mold'],0.)
        self.assertTrue(report['consecutive_printed_inner_checks'])
        bad=edit_twelfth(text,'FEED','j1_old',math.nextafter(0.,1.),ig=282)
        with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(bad)

    def test_zero_raw_feedback_keeps_its_distinct_modal_coordinate(self):
        base=upstream279.upstream282.parse(base_log(fixture.continuing()))
        states={(b['begin']['it'],b['begin']['jt'],r['ig']):r for b in base['upstream285_diagnostic']['upstream285_blocks'] for r in b['rows'] if r['event']=='STATE'}
        def mutate(rows):
            for row in rows:
                if row['event']=='FEEDBACK' and row['ig']==277:
                    state=states[row['it'],row['jt'],283]
                    row.update(j1_xs=0.,j1_old=0.,j1_next=0.,j1_k=.125,
                        j1_mold=.125,j1_mnext=.125,j1_old_k_error=.125-.125*state['modal_old'],j1_new_k_error=.125-.125*state['modal_new'])
        text=source_log(fixture.continuing(),mutate);report=upstream279.parse(text)
        rows=[r for r in report['upstream279_events'] if r['event']=='FEEDBACK' and r['ig']==277]
        for row in rows:self.assertEqual(row['j1_old'],0.);self.assertNotEqual(row['j1_mold'],0.)
        bad=edit_twelfth(text,'FEEDBACK','j1_old_k_error',1.,ig=277)
        with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(bad)

    def test_raw_edges_are_exact_not_one_ulp_tolerant(self):
        for event,key,value in [('FEED','j1_old',math.nextafter(0.,1.)),('NETWORK','j1_next',math.nextafter(0.,1.)),
            ('FEED','j1_xs',.1),('NETWORK','j1_g',310),('FEED','j1_oldflux',1.),('FEED','j1_old_k_error',1.)]:
            def mutate(rows):next(r for r in rows if r['event']==event)[key]=value
            with self.subTest(event=event,key=key),self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(source_log(complete(),mutate))

    def test_coefficients_cannot_change_between_captures(self):
        for key in ('mass','total','scat1','scat2','scat3','radial_coefficient','h'):
            def mutate(rows):next(r for r in rows if r['event']=='STATE' and r['it']==2)[key]+=1.
            with self.subTest(key=key),self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(source_log(complete(),mutate))

    def test_external_scope_order_products_and_signed_modal(self):
        r=upstream279.parse(source_log(complete()))
        ext=next(x for x in r['upstream279_events'] if x['event']=='EXTERNAL' and x['space']=='MODAL')
        self.assertNotEqual(ext['top1_old'],ext['top1_raw_xs']*ext['top1_raw_old'])
        for key,value in [('top1_g',277),('top2_g',1),('top1_old',math.nextafter(2.,3.)),('top1_delta',1.),('old_total',4.)]:
            def mutate(rows):next(x for x in rows if x['event']=='EXTERNAL' and x['space']=='RAW')[key]=value
            with self.subTest(key=key),self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(source_log(complete(),mutate))

    def test_feeds_cross_check_visible_fourteenth_stream_input(self):
        lines=[]
        for line in source_log(complete()).splitlines(keepends=True):
            if line.startswith('SPOT_UPSTREAM282_V1') and 'event=EXTERNAL ' in line and ' ig=280 ' in line:
                for j in (1,2,3):line=re.sub('top'+str(j)+r'_g=\d+','top'+str(j)+'_g='+str(276+j),line)
            lines.append(line)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal,'same downstream source input'):upstream279.parse(''.join(lines))

    def test_inactive_upstream279_and_recipients_have_no_fabricated_source(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=282,end=282)
        r=upstream279.parse(source_log(events))
        self.assertEqual(sum(x['event']=='FROZEN' for x in r['upstream279_events']),3)
        self.assertEqual(sum(x['event']=='FEED_FROZEN' for x in r['upstream279_events']),2)
        def mutate(rows):next(x for x in rows if x['event']=='FEED_FROZEN')['source_built']=1
        with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(source_log(events,mutate))

    def test_nonfinite_unknown_fields_and_listing_are_not_capture(self):
        text=source_log(complete())
        start=text.index('SPOT_UPSTREAM279_V1 seq=2 ')
        nonfinite=text[:start]+text[start:].replace('modal_old=1.0000000000000000E+000','modal_old=NaN',1)
        unknown=text[:start]+text[start:].replace('event=FEED ','event=FAKE ',1)
        for bad in (text.replace('SPOT_UPSTREAM279_V1','SPOT_UPSTREAM279_V2',1),nonfinite,unknown):
            with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(bad)
        line=next(l for l in text.splitlines() if l.startswith('SPOT_UPSTREAM279'))
        self.assertEqual(upstream279.parse('0001 '+line+'\n')['event_count'],0)

    def test_partial_tail_and_both_caps_never_grant_science(self):
        text=source_log(fixture.continuing());start=text.index('SPOT_UPSTREAM279_V1 seq=2 ')
        partial=upstream279.parse(text[:start]+'SPOT_UPSTREAM279_V1 seq=2 event=STA')
        self.assertIsNotNone(partial['truncated_final_record']);self.assertFalse(partial['physics_qualified'])
        short=upstream279.parse(source_log(complete())+'SPOT_UPS')
        self.assertIsNotNone(short['truncated_final_record']);self.assertEqual(short['status'],'OBSERVED_PARTIAL_UPSTREAM279')
        for reason in ('BYTE_CAP','EVENT_CAP'):
            cap=text[:start]+'SPOT_UPSTREAM279_V1 seq=2 event=TRACE_LIMIT it=1 jt=1 reason='+reason+'\n'
            with mock.patch.object(upstream279,'MAX_EVENTS',2):r=upstream279.parse(cap)
            self.assertTrue(r['upstream279_trace_limit_observed']);self.assertFalse(r['scientific_readback_granted'])
            if reason=='EVENT_CAP':
                with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(cap)

    def test_preallocation_total_and_independent_stream_limits(self):
        self.assertEqual(upstream279.MAX_BYTES,32*2**20);self.assertEqual(upstream279.MAX_STREAM_BYTES,4*2**20)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal, 'total log byte limit'):
            upstream279.parse(' '*(upstream279.MAX_BYTES+1))
        text=source_log(complete());r=upstream279.parse(text)
        with mock.patch.object(upstream279,'MAX_STREAM_BYTES',r['observed_upstream279_stream_bytes']-1):
            with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(text)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'large.log'
            with p.open('wb') as f:f.truncate(upstream279.MAX_BYTES+1)
            with mock.patch('os.open',side_effect=AssertionError('must refuse before opening')):
                with self.assertRaises(upstream279.donorflow.source.SourcetermRefusal):upstream279.read_log(p)

class BoundaryTests(NoExecution):
    def test_fifteen_stream_chain_and_two_visible_witness_levels_are_exact(self):
        report=upstream279.parse(source_log(complete()))
        self.assertEqual(upstream279.GROUPS,(277,278,279))
        self.assertEqual(upstream279.RECIPIENTS,(280,281,282))
        self.assertEqual(upstream279.FEEDBACK_DONORS,(283,284))
        prior=report['upstream282_diagnostic']
        self.assertEqual(prior['schema'],'A1B2A3_AXIAL_UPSTREAM282_READBACK_V1')
        self.assertEqual(prior['upstream285_diagnostic']['schema'],'A1B2A3_AXIAL_UPSTREAM285_READBACK_V1')

    def test_parser_limits_accept_boundary_and_reject_plus_one(self):
        for key,cap in [('seq',4096),('it',500),('jt',740),('ig',370),('igbeg',371),
                        ('feedback_groups',6),('external_groups',367),('skipped_last',740)]:
            self.assertEqual(upstream279.typed({key:str(cap)},1)[key],cap)
            for bad in (-1,cap+1):
                with self.subTest(key=key,bad=bad),self.assertRaises(upstream279.Upstream279Refusal):
                    upstream279.typed({key:str(bad)},1)
        with self.assertRaisesRegex(upstream279.Upstream279Refusal,'finite'):
            upstream279.typed({'old':'1e999'},1)

    def test_sequence_unknown_extra_fields_and_duplicate_rows_are_refused(self):
        text=source_log(fixture.continuing())
        needle='SPOT_UPSTREAM279_V1 seq=2 '
        for bad in (text.replace(needle,'SPOT_UPSTREAM279_V1 seq=3 ',1),
                    text.replace(needle,needle+'unknown=1 ',1)):
            with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(bad)
        line=next(l for l in text.splitlines(keepends=True) if l.startswith(needle))
        with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(text.replace(line,line+line,1))

    def test_only_actual_prefix_can_be_reported_as_partial(self):
        text=source_log(fixture.continuing());cut=text.index('SPOT_UPSTREAM279_V1 seq=2 ')
        for tail in ('SPOT_UPSTREAM279_V1 seq=2 event=STATE it=1 jt=1 ig=280 old=NaN',
                     'SPOT_UPSTREAM279_V1 seq=3 event=STA', 'SPOT_UPSTREAM279_V1 seq=2 event=FAKE'):
            with self.assertRaises(upstream279.Upstream279Refusal):upstream279.parse(text[:cut]+tail)
        report=upstream279.parse(text[:cut]+'SPOT_UPSTREAM279_V1 seq=2 event=STA')
        self.assertEqual(report['completed_upstream279_blocks'],0)
        self.assertFalse(report['scientific_readback_granted'])

# New Host persistence/lineage tests use temporary files and read-only system
# metadata. No old Host or engineering runner is ever called.
import a1b2a3_axial_upstream279 as driver
import a1b2a3_axial_upstream279_fd as fd
import test_a1b2a3_axial_upstream294_systemps as system_fixture
import ast


def policy():
    with mock.patch.object(system_fixture,'driver',driver),mock.patch.object(system_fixture,'fd',fd):
        plan,bindings=system_fixture.policy()
    plan.update(result_persistence_policy=copy.deepcopy(driver.RESULT_PERSISTENCE_POLICY),plan_persistence_policy=copy.deepcopy(driver.PLAN_PERSISTENCE_POLICY))
    for role,path,sha in (
        ('prior_systemps_plan_pin',driver.SYSTEMPS_CONTROL/'PLAN.json',driver.SYSTEMPS_PLAN_SHA),
        ('prior_systemps_result_pin',driver.SYSTEMPS_OUTPUT/'RESULT.json',driver.SYSTEMPS_RESULT_SHA),
        ('prior_systemps_claim_pin',driver.SYSTEMPS_OUTPUT/'EXECUTION_CLAIM.json',driver.SYSTEMPS_CLAIM_SHA)):
        plan[role]=dict(pin(path),sha256=sha)
    plan['prior_systemps_result_pin']['size_bytes']=driver.SYSTEMPS_RESULT_BYTES
    for kind in ('plan','result','claim'):
        path=(driver.UPSTREAM291_CONTROL/'PLAN.json' if kind=='plan' else driver.UPSTREAM291_OUTPUT/('RESULT.json' if kind=='result' else 'EXECUTION_CLAIM.json'))
        plan['prior_upstream291_'+kind+'_pin']=dict(pin(path),sha256=getattr(driver,'UPSTREAM291_'+kind.upper()+'_SHA'))
    plan['prior_upstream291_result_pin']['size_bytes']=driver.UPSTREAM291_RESULT_BYTES
    for kind in ('plan','result','claim'):
        path=(driver.UPSTREAM288_CONTROL/'PLAN.json' if kind=='plan' else driver.UPSTREAM288_OUTPUT/('RESULT.json' if kind=='result' else 'EXECUTION_CLAIM.json'))
        plan['prior_upstream288_'+kind+'_pin']=dict(pin(path),sha256=getattr(driver,'UPSTREAM288_'+kind.upper()+'_SHA'))
    plan['prior_upstream288_result_pin']['size_bytes']=driver.UPSTREAM288_RESULT_BYTES
    for kind in ('plan','result','claim'):
        path=(driver.UPSTREAM285_CONTROL/'PLAN.json' if kind=='plan' else driver.UPSTREAM285_OUTPUT/('RESULT.json' if kind=='result' else 'EXECUTION_CLAIM.json'))
        plan['prior_upstream285_'+kind+'_pin']=dict(pin(path),sha256=getattr(driver,'UPSTREAM285_'+kind.upper()+'_SHA'))
    plan['prior_upstream285_result_pin']['size_bytes']=driver.UPSTREAM285_RESULT_BYTES
    for kind in ('plan','result','claim'):
        path=(driver.UPSTREAM282_CONTROL/'PLAN.json' if kind=='plan' else driver.UPSTREAM282_OUTPUT/('RESULT.json' if kind=='result' else 'EXECUTION_CLAIM.json'))
        plan['prior_upstream282_'+kind+'_pin']=dict(pin(path),sha256=getattr(driver,'UPSTREAM282_'+kind.upper()+'_SHA'))
    plan['prior_upstream282_result_pin']['size_bytes']=driver.UPSTREAM282_RESULT_BYTES
    return plan,bindings


def probe(plan,owner=None):
    owner=os.getppid() if owner is None else owner
    with mock.patch.object(system_fixture,'driver',driver):r=system_fixture.probe(plan,owner)
    r['schema']='A1B2A3_UPSTREAM279_RSS_PERMISSION_PREFLIGHT_V1'
    return r


def claim(plan,pp,owner=None):
    owner=os.getppid() if owner is None else owner
    return dict(schema='A1B2A3_UPSTREAM279_EXECUTION_CLAIM_V1',plan_pin=pp,
        authorization_pin=plan['additional_attempt_authorization_pin'],PID=owner,no_retry=True,
        single_stage='axial',stage_cap_seconds=20,whole_seconds=300,started_unix=3.,
        rss_permission_preflight=probe(plan,owner))


class CompactResultTests(NoExecution):
    def setUp(self):
        super().setUp()
        self.out=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-compact-'))).resolve()
        self.result=self.out/'RESULT.json';self.refusal=self.out/'RESULT_PERSISTENCE_REFUSAL.json'
        for key,value in [('OUT',self.out),('RESULT',self.result)]:self.stack.enter_context(mock.patch.object(driver,key,value))

    def test_lossless_all_fields_int64_floats_strings_and_default_loader_unchanged(self):
        report={'status':'STOPPED_NO_RETRY','actual_stages':[{'status':'failed'}],
                'ns':1792701024763817208,'negative':-0.0,'nested':{'false':False,'null':None},
                'text':'[quoted] " \\ newline\n\u4e2d\u6587','array':[1,1e-40,-1e40]}
        original=driver.pf.read_json;calls=[]
        p=driver.write_result_compact(report,checkpoint=lambda:calls.append(True))
        raw=self.result.read_bytes();expected=(json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        self.assertEqual(raw,expected);self.assertEqual(json.loads(raw),report)
        self.assertEqual(p['sha256'],hashlib.sha256(expected).hexdigest());self.assertTrue(calls)
        self.assertEqual(driver.read_result(p),report);self.assertIs(driver.pf.read_json,original)
        self.assertFalse(self.refusal.exists())

    def test_real_strict_32mib_boundary_and_generic_16mib_bound(self):
        bound=32*2**20;self.assertEqual(driver.RESULT_METADATA_BOUND,bound)
        p=driver.write_result_compact({'x':'x'*(bound-10)})
        self.assertEqual(p['size_bytes'],bound-1)
        self.assertEqual(len(driver.read_result(p)['x']),bound-10)
        with self.assertRaises(driver.pf.Refusal):driver.pf.read_json(p)
        self.result.unlink()
        report={'x':'x'*(bound-9)}
        raw=(json.dumps(report,separators=(',',':'))+'\n').encode()
        self.assertEqual(len(raw),bound)
        with self.assertRaises(driver.ResultPersistenceRefusal) as raised:driver.write_result_compact(report)
        saved=json.loads(self.refusal.read_bytes())
        self.assertFalse(self.result.exists());self.assertEqual(saved['encoded_bytes'],bound)
        self.assertEqual(saved['encoded_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertTrue(saved['complete_serialization']);self.assertFalse(saved['scientific_acceptance'])
        self.assertEqual(raised.exception.report_pin,driver.pf.stable_pin(self.refusal))

    def test_complete_large_serialization_hash_even_after_cache_is_discarded(self):
        report={'a':'x'*8192,'z':[1792701024763817208,'end']}
        expected=(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n').encode()
        with mock.patch.object(driver,'RESULT_METADATA_BOUND',1024):
            with self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact(report)
        r=json.loads(self.refusal.read_bytes())
        self.assertEqual(r['encoded_bytes'],len(expected));self.assertEqual(r['encoded_sha256'],hashlib.sha256(expected).hexdigest())
        self.assertFalse(self.result.exists())
        with self.assertRaises(driver.pf.Refusal):driver.write_result_compact({})

    def test_128mib_output_envelope_includes_result_before_creation(self):
        self.assertEqual(driver.OUTPUT_BOUND,128*2**20)
        payload=self.out/'raw.log';report={'ok':True}
        n=len((json.dumps(report,separators=(',',':'))+'\n').encode())
        with payload.open('wb') as f:f.truncate(driver.OUTPUT_BOUND-n-1)
        p=driver.write_result_compact(report);self.assertEqual(p['size_bytes'],n)
        self.result.unlink()
        with payload.open('r+b') as f:f.truncate(driver.OUTPUT_BOUND-n)
        with self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact(report)
        self.assertFalse(self.result.exists())

    def test_nonfinite_checkpoint_and_partial_write_fail_without_result(self):
        for value in (float('nan'),float('inf'),float('-inf')):
            with self.subTest(value=value),self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact({'x':value})
            self.assertFalse(self.result.exists());r=json.loads(self.refusal.read_bytes());self.assertFalse(r['complete_serialization']);self.refusal.unlink()
        def stop():raise TimeoutError('synthetic whole budget exceeded')
        with self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact({'x':'x'*70000},checkpoint=stop)
        self.assertFalse(self.result.exists());self.refusal.unlink()
        real=os.write;count=0
        def interrupted(fdnum,data):
            nonlocal count
            count+=1
            if count==1:return real(fdnum,data[:2])
            raise OSError('synthetic partial write failure')
        with mock.patch.object(os,'write',side_effect=interrupted),self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact({'x':'abc'})
        self.assertFalse(self.result.exists());self.assertIn('partial write',json.loads(self.refusal.read_bytes())['reason'])

    def test_fsync_failure_removes_only_created_result(self):
        actual=os.fsync;count=0
        def fail_once(fdnum):
            nonlocal count
            count+=1
            if count==1:raise OSError('synthetic fsync failure')
            return actual(fdnum)
        with mock.patch.object(os,'fsync',side_effect=fail_once),self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact({'saved':True})
        self.assertFalse(self.result.exists());self.assertTrue(self.refusal.exists())

    def test_existing_result_symlink_or_foreign_inode_never_overwritten(self):
        self.result.write_bytes(b'original')
        with self.assertRaises(driver.pf.Refusal):driver.write_result_compact({})
        self.assertEqual(self.result.read_bytes(),b'original');self.result.unlink()
        target=self.out/'target';target.write_bytes(b'untouched');self.result.symlink_to(target)
        with self.assertRaises(driver.pf.Refusal):driver.write_result_compact({})
        self.assertEqual(target.read_bytes(),b'untouched');self.result.unlink()
        real=os.write
        def replace(fdnum,data):
            real(fdnum,data[:1]);self.result.unlink();self.result.write_bytes(b'foreign');raise OSError('foreign replacement')
        with mock.patch.object(os,'write',side_effect=replace),self.assertRaises(driver.ResultPersistenceRefusal):driver.write_result_compact({'x':'abc'})
        self.assertEqual(self.result.read_bytes(),b'foreign')
        self.assertIn('foreign RESULT identity retained',json.loads(self.refusal.read_bytes())['reason'])


    def test_identical_foreign_replacement_after_close_is_rejected(self):
        real=driver.pf.stable_pin;swapped=False
        def replace(path,expected=None):
            nonlocal swapped
            if Path(path)==self.result and not swapped:
                swapped=True;raw=self.result.read_bytes();self.result.rename(self.out/'owned-original')
                self.result.write_bytes(raw)
            return real(path,expected=expected)
        with mock.patch.object(driver.pf,'stable_pin',side_effect=replace),self.assertRaises(driver.ResultPersistenceRefusal):
            driver.write_result_compact({'saved':'same bytes'})
        self.assertEqual(self.result.read_bytes(),(self.out/'owned-original').read_bytes())
        self.assertIn('foreign RESULT identity retained',json.loads(self.refusal.read_bytes())['reason'])


class NewHostPolicyTests(NoExecution):
    def test_original_caps_new_default_budget_and_all_lineage_roots(self):
        plan,bindings=policy();driver.validate_policy(plan,bindings)
        self.assertEqual(driver.pf.CAPS['fresh_bytes'],2**31)
        self.assertEqual(driver.STAGE_CAPS,{'axial':20});self.assertEqual(driver.WHOLE_SECONDS,300)
        self.assertEqual(driver.FRESH_BUDGET_BYTES,fd.FRESH_BUDGET_BYTES)
        self.assertEqual(driver.RESULT_PERSISTENCE_POLICY,fd.RESULT_PERSISTENCE_POLICY)
        roots=[Path('/synthetic/r'+str(i)) for i in range(87)]
        fake=types.SimpleNamespace(roots=roots,extra_roots=[driver.BUNDLE],external={})
        with mock.patch.object(driver.previous,'resource_contract',return_value=fake),mock.patch.object(driver.pf,'read_json',return_value={}),mock.patch.object(driver,'LiveResources',side_effect=lambda x:x):
            driver.make_resources(plan,{'historical_plan':{}},0.)
        for old in ('PROGRESS','RESIDUAL','GROUPED','SOURCETERM','DONORFLOW','UPSTREAM','UPSTREAM306','UPSTREAM303','UPSTREAM300','UPSTREAM297','SYSTEMPS','UPSTREAM291','UPSTREAM288','UPSTREAM285','UPSTREAM282'):
            for kind in ('CONTROL','OUTPUT','RUNTIME'):self.assertIn(getattr(driver,old+'_'+kind),fake.all_roots)
        for old in ('FAILED','PERMISSION'):
            for kind in ('CONTROL','OUTPUT'):self.assertIn(getattr(driver,old+'_'+kind),fake.all_roots)
        self.assertEqual(fake.roots,roots)

    def test_exact_policy_and_prior_systemps_bindings_refuse_changes(self):
        for key,value in [('fresh_budget_bytes',True),('fresh_budget_bytes',driver.FRESH_BUDGET_BYTES+1),('whole_seconds',301),('result_metadata_bound_bytes',True),('control_bound_bytes',driver.CONTROL_BOUND+1),('no_retry',False),('run_automatically',True),('result_persistence_policy',{})]:
            plan,bindings=policy();plan[key]=value
            with self.subTest(key=key),self.assertRaises((driver.pf.Refusal,fd.FDRefusal)):driver.validate_policy(plan,bindings)
        for family in ('systemps','upstream291','upstream288','upstream285','upstream282'):
            for role in ('plan','result','claim'):
                plan,bindings=policy();plan['prior_'+family+'_'+role+'_pin']['sha256']='f'*64
                with self.subTest(family=family,role=role),self.assertRaises((driver.pf.Refusal,fd.FDRefusal)):driver.validate_policy(plan,bindings)
        plan,bindings=policy();del plan['result_persistence_policy']
        with self.assertRaises((driver.pf.Refusal,fd.FDRefusal)):driver.validate_policy(plan,bindings)

    def test_unsealed_authorization_refuses_before_read_or_execution(self):
        with mock.patch.object(fd,'AUTHORIZATION_SHA',None),mock.patch.object(fd.pf,'stable_pin',side_effect=AssertionError('must fail before file read')):
            with self.assertRaisesRegex(fd.FDRefusal,'NOT_YET_SEALED'):fd.permission_authorization()

    def test_actual_root_ps_explicit_role_both_gates_and_user_owned_gate_unchanged(self):
        ps=driver.pf.stable_pin('/bin/ps');fd.verify_support('rss_ps',ps);fd.check_support('rss_ps',ps)
        self.assertEqual(Path('/bin/ps').stat().st_uid,0)
        with self.assertRaises(fd.FDRefusal):fd.verify(ps)
        with self.assertRaises(fd.FDRefusal):fd.verify_support('another_role',ps)
        bad=copy.deepcopy(ps);bad['identity'][-1]+=1
        with self.assertRaises(fd.FDRefusal):fd.check_support('rss_ps',bad)

    def test_actual_parent_identity_and_completed_probe_precede_claim(self):
        plan,_=policy();pp=pin(driver.PLAN_PATH);record=claim(plan,pp)
        self.assertIs(fd.validate_claim(record,pp,plan,parent_pid=os.getppid()),record)
        with self.assertRaises(fd.FDRefusal):fd.validate_claim(record,pp,plan,parent_pid=os.getppid()+1)
        for key,value in [('owner_pid',record['PID']+1),('rss_kib',0),('child_group_absent',False),('sample_returncode',True),('engineering_native_started',True)]:
            bad=copy.deepcopy(record);bad['rss_permission_preflight'][key]=value
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.validate_claim(bad,pp,plan,parent_pid=os.getppid())
        bad=copy.deepcopy(record);bad['started_unix']=1.
        with self.assertRaises(fd.FDRefusal):fd.validate_claim(bad,pp,plan,parent_pid=os.getppid())

    def test_prepare_verify_unknown_cli_never_runs_engineering(self):
        with mock.patch.object(driver,'prepare',return_value={}),mock.patch.object(driver,'verify',return_value={}),mock.patch.object(driver,'run',side_effect=AssertionError('must not run')),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(driver.main(['prepare']),0);self.assertEqual(driver.main(['verify','--plan-pin','{}','--result-pin','{}']),0)
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):driver.main(['run','--plan-pin','{}','--extend-seconds','60'])

class PriorSystempsClosureTests(NoExecution):
    def synthetic(self,mutate=lambda *x:None):
        # Small real receipt schemas seed a synthetic closure. The oversized
        # predecessor and all nested data are mocked, never loaded or run.
        tree=ast.parse(Path(fd.__file__).read_text())
        fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='prior_systemps_evidence')
        hashes=next(ast.literal_eval(n.value) for n in fun.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pinned')
        pp=dict(pin(fd.SYSTEMPS_CONTROL/'PLAN.json'),sha256=fd.SYSTEMPS_PLAN_SHA)
        rp=dict(pin(fd.SYSTEMPS_OUTPUT/'RESULT.json'),sha256=fd.SYSTEMPS_RESULT_SHA,size_bytes=fd.SYSTEMPS_RESULT_BYTES)
        rp['identity'][4]=rp['size_bytes']
        cp=dict(pin(fd.SYSTEMPS_OUTPUT/'EXECUTION_CLAIM.json'),sha256=fd.SYSTEMPS_CLAIM_SHA)
        reader=dict(pin(fd.SAVED_SYSTEMPS_READER),sha256=fd.SAVED_SYSTEMPS_READER_SHA)
        evidence={name:dict(pin(fd.SYSTEMPS_CONTROL/name),sha256=sha) for name,sha in hashes.items()}
        reports={name:json.loads((fd.SYSTEMPS_CONTROL/name).read_bytes()) for name in hashes}
        unexpected=pin(fd.SYSTEMPS_OUTPUT/'context/arbitrary-nested.bin')
        canonical=pin(fd.SYSTEMPS_CONTROL/'canonical-extra.py')
        old_source=pin(fd.ROOT/'validation/axial_material/a1b2a3_axial_upstream294_systemps.py')
        old={'source_pins':{'driver':old_source},'unknown_nested':{'any_role':unexpected}}
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,
            failure="RuntimeError('own-child wall cap reached')",diagnostic_error=None,
            upstream294_diagnostic={'completed_upstream294_blocks':37,'event_count':851})
        cl={'plan_pin':pp,'no_retry':True}
        reports['VERIFICATION.json'].update(plan_pin=pp,result_pin=rp,recovery_reader_pin=reader)
        reports['FINAL_INDEPENDENT_CHECK.json'].update(plan_pin=pp,result_pin=rp)
        reports['VERIFICATION.json']['saved_read_facts']['input_pin']=rp
        saved_facts=copy.deepcopy(reports['VERIFICATION.json']['saved_read_facts'])
        vt=reports['VERIFY_TOOLS.json'];vt['redirected_stdout_pin']=evidence['VERIFICATION.json']
        reports['SCIENCE_REVIEW_TOOLS.json']['actual_terminal_return']['output']=json.dumps(evidence['SCIENCE_REVIEW.json'])
        reports['FINAL_INDEPENDENT_CHECK_TOOLS.json']['actual_terminal_return']['output']=json.dumps({'report_pin':evidence['FINAL_INDEPENDENT_CHECK.json']})
        for name in ('SCIENCE_REVIEW_TOOLS.json','FINAL_INDEPENDENT_CHECK_TOOLS.json'):
            reports[name]['actual_tool_returns'][-1]=copy.deepcopy(reports[name]['actual_terminal_return'])
        pins={p['path']:p for p in (pp,rp,cp,reader,unexpected,canonical,old_source,*evidence.values())}
        metadata={pp['path']:old,cp['path']:cl,**{p['path']:reports[k] for k,p in evidence.items()}}
        mutate(result,reports,pins)
        def loaded(pin):
            self.assertEqual(pin,rp)
            return result,saved_facts
        loader=types.SimpleNamespace(exec_module=lambda module:setattr(module,'load_saved_result',loaded))
        spec=types.SimpleNamespace(name='a1b2a3_systemps_saved_result',loader=loader)
        verified=[]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(sys.modules))
            stack.enter_context(mock.patch.object(fd.importlib.util,'spec_from_file_location',return_value=spec))
            stack.enter_context(mock.patch.object(fd.importlib.util,'module_from_spec',return_value=types.SimpleNamespace()))
            stack.enter_context(mock.patch.object(fd.pf,'stable_pin',side_effect=lambda path,expected=None:pins[str(path)]))
            stack.enter_context(mock.patch.object(fd,'read_metadata',side_effect=lambda p:metadata[p['path']]))
            stack.enter_context(mock.patch.object(fd.pf,'verify_pins',side_effect=lambda rows:verified.extend(rows)))
            stack.enter_context(mock.patch.object(Path,'rglob',return_value=[Path(canonical['path'])]))
            stack.enter_context(mock.patch.object(Path,'is_file',return_value=True))
            result_tuple=fd.prior_systemps_evidence()
        return result_tuple,verified,unexpected,canonical,old_source

    def test_full_nested_support_canonical_receipts_sources_and_reader_are_retained(self):
        values,verified,unexpected,canonical,old_source=self.synthetic()
        retained={p['path']:p for p in values[3].values()}
        for p in (unexpected,canonical,old_source):self.assertEqual(retained[p['path']],p)
        self.assertIn(str(fd.SAVED_SYSTEMPS_READER),retained)
        self.assertEqual(set(retained),{p['path'] for p in verified})
        self.assertNotIn('/bin/ps',retained)

    def test_exact_old_result_reader_and_closed_tool_identity_fail_closed(self):
        def mutate(key):
            def change(result,reports,pins):
                if key=='reader':pins[str(fd.SAVED_SYSTEMPS_READER)]['sha256']='f'*64
                elif key=='result_sha':pins[str(fd.SYSTEMPS_OUTPUT/'RESULT.json')]['sha256']='f'*64
                elif key=='result_size':pins[str(fd.SYSTEMPS_OUTPUT/'RESULT.json')]['size_bytes']-=1
                elif key=='science':result['scientific_readback']={'status':'PASS'}
                elif key=='count':result['upstream294_diagnostic']['event_count']=850
                elif key=='live_loader':reports['VERIFICATION.json']['original_live_reader_changed']=True
                elif key=='recovery_facts':reports['VERIFICATION.json']['saved_read_facts']['compact_bytes']+=1
                elif key=='reparsed':reports['SCIENCE_REVIEW.json']['readback_reparsed_equal']=False
                elif key=='run_exit':reports['RUN_TOOLS.json']['original_integer_exit_code']=0
                elif key=='bool_exit':reports['VERIFY_TOOLS.json']['original_integer_exit_code']=True
                elif key=='closed':reports['VERIFY_TOOLS.json']['observed_closed']=False
                elif key=='terminal':reports['VERIFY_TOOLS.json']['actual_terminal_return']['exit_code']=1
                elif key=='stdout':reports['VERIFY_TOOLS.json']['actual_terminal_return']['output']='forged'
                elif key=='redirect':reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=dict(reports['VERIFY_TOOLS.json']['redirected_stdout_pin'],path='/decoy/VERIFICATION.json')
                elif key=='final':reports['FINAL_INDEPENDENT_CHECK.json']['both_preceding_failed_attempts_preserved']=False
            return change
        for key in ('reader','result_sha','result_size','science','count','live_loader','recovery_facts','reparsed','run_exit','bool_exit','closed','terminal','stdout','redirect','final'):
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):self.synthetic(mutate(key))




class PriorUpstream291ClosureTests(NoExecution):
    def synthetic(self,mutate=lambda *x:None):
        tree=ast.parse(Path(fd.__file__).read_text())
        fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='prior_upstream291_evidence')
        hashes=next(ast.literal_eval(n.value) for n in fun.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pinned')
        pp=dict(pin(fd.UPSTREAM291_CONTROL/'PLAN.json'),sha256=fd.UPSTREAM291_PLAN_SHA)
        rp=dict(pin(fd.UPSTREAM291_OUTPUT/'RESULT.json'),sha256=fd.UPSTREAM291_RESULT_SHA,size_bytes=fd.UPSTREAM291_RESULT_BYTES);rp['identity'][4]=rp['size_bytes']
        cp=dict(pin(fd.UPSTREAM291_OUTPUT/'EXECUTION_CLAIM.json'),sha256=fd.UPSTREAM291_CLAIM_SHA)
        evidence={name:dict(pin(fd.UPSTREAM291_CONTROL/name),sha256=sha) for name,sha in hashes.items()}
        reports={name:json.loads((fd.UPSTREAM291_CONTROL/name).read_bytes()) for name in hashes}
        nested=pin(fd.UPSTREAM291_OUTPUT/'context/arbitrary-scientific-input.xsm')
        canonical=pin(fd.UPSTREAM291_CONTROL/'nested/retained-tools.json')
        source=pin(fd.ROOT/'validation/axial_material/a1b2a3_axial_upstream291.py')
        old={'source_pins':{'driver':source},'arbitrary_nested':{'required_input':nested}}
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,
            failure="RuntimeError('own-child wall cap reached')",diagnostic_error=None,
            upstream291_diagnostic={'completed_upstream291_blocks':34,'event_count':782})
        claim={'plan_pin':pp,'no_retry':True}
        reports['VERIFICATION.json'].update(plan_pin=pp,result_pin=rp)
        reports['SCIENCE_REVIEW.json']['input_pins'][rp['path']]=rp
        reports['FINAL_INDEPENDENT_CHECK.json'].update(plan_pin=pp,result_pin=rp,verification_pin=evidence['VERIFICATION.json'],science_pin=evidence['SCIENCE_REVIEW.json'])
        reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=evidence['VERIFICATION.json']
        for name,output in [('SCIENCE_REVIEW_TOOLS.json',dict(path=evidence['SCIENCE_REVIEW.json']['path'],sha256=evidence['SCIENCE_REVIEW.json']['sha256'])),
                ('FINAL_CHECK_TOOLS.json',dict(report_pin=evidence['FINAL_INDEPENDENT_CHECK.json'])),
                ('RUN_TOOLS.json',dict(result_pin=rp,status='STOPPED_NO_RETRY',completed_stages=[]))]:
            reports[name]['actual_terminal_return']['output']=json.dumps(output)
            reports[name]['actual_tool_returns'][-1]=copy.deepcopy(reports[name]['actual_terminal_return'])
        pins={x['path']:x for x in (pp,rp,cp,nested,canonical,source,*evidence.values())}
        metadata={pp['path']:old,cp['path']:claim,**{x['path']:reports[name] for name,x in evidence.items()}}
        mutate(result,reports,pins)
        verified=[]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(fd.pf,'stable_pin',side_effect=lambda p,expected=None:pins[str(p)]))
            stack.enter_context(mock.patch.object(fd,'read_metadata',side_effect=lambda p:metadata[p['path']]))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream291_result',side_effect=lambda p:result if p==rp else (_ for _ in ()).throw(AssertionError('wrong predecessor pin'))))
            stack.enter_context(mock.patch.object(fd.pf,'verify_pins',side_effect=lambda values:verified.extend(values)))
            stack.enter_context(mock.patch.object(Path,'rglob',return_value=[Path(canonical['path'])]))
            stack.enter_context(mock.patch.object(Path,'is_file',return_value=True))
            values=fd.prior_upstream291_evidence()
        return values,verified,nested,canonical,source

    def test_complete_prior291_nested_support_canonical_and_actual_receipts(self):
        values,verified,nested,canonical,source=self.synthetic();retained={x['path']:x for x in values[3].values()}
        for x in (nested,canonical,source):self.assertEqual(retained[x['path']],x)
        self.assertEqual(set(retained),{x['path'] for x in verified});self.assertNotIn('/bin/ps',retained)

    def test_prior291_exact_result_no_science_and_true_closed_links_fail_closed(self):
        def mutation(key):
            def alter(result,reports,pins):
                if key=='sha':pins[str(fd.UPSTREAM291_OUTPUT/'RESULT.json')]['sha256']='f'*64
                elif key=='size':pins[str(fd.UPSTREAM291_OUTPUT/'RESULT.json')]['size_bytes']-=1
                elif key=='science':result['scientific_readback']={}
                elif key=='count':result['upstream291_diagnostic']['event_count']=781
                elif key=='direct':reports['VERIFICATION.json']['direct_original_verify_called']=False
                elif key=='live':reports['VERIFICATION.json']['original_live_reader_changed']=True
                elif key=='reparse':reports['SCIENCE_REVIEW.json']['readback_reparsed_equal']=False
                elif key=='final':reports['FINAL_INDEPENDENT_CHECK.json']['earlier_two_failures_and_systemps_preserved']=False
                elif key=='closed':reports['VERIFY_TOOLS.json']['observed_closed']=False
                elif key=='bool':reports['VERIFY_TOOLS.json']['original_integer_exit_code']=True
                elif key=='terminal':reports['VERIFY_TOOLS.json']['actual_terminal_return']['exit_code']=1
                elif key=='sequence':reports['VERIFY_TOOLS.json']['actual_tool_returns'][-1]['output']='wrong'
                elif key=='redirect':reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=dict(reports['VERIFY_TOOLS.json']['redirected_stdout_pin'],path='/decoy/result.json')
                elif key=='run':reports['RUN_TOOLS.json']['engineering_attempts']=2
                elif key=='link':
                    reports['RUN_TOOLS.json']['actual_terminal_return']['output']=json.dumps(dict(result_pin={},status='STOPPED_NO_RETRY',completed_stages=[]))
                    reports['RUN_TOOLS.json']['actual_tool_returns'][-1]=copy.deepcopy(reports['RUN_TOOLS.json']['actual_terminal_return'])
            return alter
        for key in ('sha','size','science','count','direct','live','reparse','final','closed','bool','terminal','sequence','redirect','run','link'):
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):self.synthetic(mutation(key))

    def test_prior291_loader_is_exact_single_path_nofollow_fullhash_and_identity(self):
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-prior-'))).resolve()
        path=root/'RESULT.json';raw=b'{"value":1792706265482970498}\n';path.write_bytes(raw)
        actual=fd.pf.stable_pin(path)
        for key,value in [('UPSTREAM291_OUTPUT',root),('UPSTREAM291_RESULT_SHA',actual['sha256']),('UPSTREAM291_RESULT_BYTES',len(raw))]:self.stack.enter_context(mock.patch.object(fd,key,value))
        self.assertEqual(fd.read_prior_upstream291_result(actual),json.loads(raw))
        for key,value in [('path',str(root/'another.json')),('sha256','f'*64),('size_bytes',len(raw)-1),('size_bytes',True),('identity',actual['identity'][:-1]+[actual['identity'][-1]+1])]:
            bad=copy.deepcopy(actual);bad[key]=value
            with self.subTest(key=key),self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream291_result(bad)
        path.rename(root/'original');path.symlink_to(root/'original')
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream291_result(actual)
        path.unlink();path.write_bytes(raw);actual=fd.pf.stable_pin(path)
        real=fd.pf.stable_pin
        def replace_after_verified(p,expected=None):
            answer=real(p,expected=expected);Path(p).rename(root/'held');Path(p).write_bytes(raw);return answer
        with mock.patch.object(fd.pf,'stable_pin',side_effect=replace_after_verified),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream291_result(actual)

class PriorUpstream288ClosureTests(NoExecution):
    def synthetic(self,mutate=lambda *x:None):
        tree=ast.parse(Path(fd.__file__).read_text())
        fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='prior_upstream288_evidence')
        hashes=next(ast.literal_eval(n.value) for n in fun.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pinned')
        pp=dict(pin(fd.UPSTREAM288_CONTROL/'PLAN.json'),sha256=fd.UPSTREAM288_PLAN_SHA)
        rp=dict(pin(fd.UPSTREAM288_OUTPUT/'RESULT.json'),sha256=fd.UPSTREAM288_RESULT_SHA,size_bytes=fd.UPSTREAM288_RESULT_BYTES);rp['identity'][4]=rp['size_bytes']
        cp=dict(pin(fd.UPSTREAM288_OUTPUT/'EXECUTION_CLAIM.json'),sha256=fd.UPSTREAM288_CLAIM_SHA)
        evidence={name:dict(pin(fd.UPSTREAM288_CONTROL/name),sha256=sha) for name,sha in hashes.items()}
        reports={name:json.loads((fd.UPSTREAM288_CONTROL/name).read_bytes()) for name in hashes}
        nested=pin(fd.UPSTREAM288_OUTPUT/'context/arbitrary-scientific-input.xsm')
        canonical=pin(fd.UPSTREAM288_CONTROL/'nested/retained-tools.json')
        source=pin(fd.ROOT/'validation/axial_material/a1b2a3_axial_upstream288.py')
        old={'source_pins':{'driver':source},'arbitrary_nested':{'required_input':nested}}
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,
            failure="RuntimeError('own-child wall cap reached')",diagnostic_error=None,
            upstream288_diagnostic={'completed_upstream288_blocks':32,'event_count':736})
        claim={'plan_pin':pp,'no_retry':True}
        reports['VERIFICATION.json'].update(plan_pin=pp,result_pin=rp)
        reports['SCIENCE_REVIEW.json']['input_pins'][rp['path']]=rp
        reports['FINAL_INDEPENDENT_CHECK.json'].update(plan_pin=pp,result_pin=rp,verification_pin=evidence['VERIFICATION.json'],science_pin=evidence['SCIENCE_REVIEW.json'])
        reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=evidence['VERIFICATION.json']
        for name,output in [('SCIENCE_REVIEW_TOOLS.json',dict(path=evidence['SCIENCE_REVIEW.json']['path'],sha256=evidence['SCIENCE_REVIEW.json']['sha256'])),
                ('FINAL_CHECK_TOOLS.json',dict(report_pin=evidence['FINAL_INDEPENDENT_CHECK.json'])),
                ('RUN_TOOLS.json',dict(result_pin=rp,status='STOPPED_NO_RETRY',completed_stages=[]))]:
            reports[name]['actual_terminal_return']['output']=json.dumps(output)
            reports[name]['actual_tool_returns'][-1]=copy.deepcopy(reports[name]['actual_terminal_return'])
        pins={x['path']:x for x in (pp,rp,cp,nested,canonical,source,*evidence.values())}
        metadata={pp['path']:old,cp['path']:claim,**{x['path']:reports[name] for name,x in evidence.items()}}
        mutate(result,reports,pins)
        full_science={k:copy.deepcopy(v) for k,v in reports['SCIENCE_REVIEW.json'].items() if k not in ('full_report_archive','full_report_omitted_fields')}
        for k in reports['SCIENCE_REVIEW.json']['full_report_omitted_fields']:full_science[k]={}
        verified=[]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(fd.pf,'stable_pin',side_effect=lambda p,expected=None:pins[str(p)]))
            stack.enter_context(mock.patch.object(fd,'read_metadata',side_effect=lambda p:metadata[p['path']]))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream288_science_archive',return_value=full_science))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream288_result',side_effect=lambda p:result if p==rp else (_ for _ in ()).throw(AssertionError('wrong predecessor pin'))))
            stack.enter_context(mock.patch.object(fd.pf,'verify_pins',side_effect=lambda values:verified.extend(values)))
            stack.enter_context(mock.patch.object(Path,'rglob',return_value=[Path(canonical['path'])]))
            stack.enter_context(mock.patch.object(Path,'is_file',return_value=True))
            values=fd.prior_upstream288_evidence()
        return values,verified,nested,canonical,source

    def test_complete_prior291_nested_support_canonical_and_actual_receipts(self):
        values,verified,nested,canonical,source=self.synthetic();retained={x['path']:x for x in values[3].values()}
        for x in (nested,canonical,source):self.assertEqual(retained[x['path']],x)
        self.assertEqual(set(retained),{x['path'] for x in verified});self.assertNotIn('/bin/ps',retained)

    def test_prior291_exact_result_no_science_and_true_closed_links_fail_closed(self):
        def mutation(key):
            def alter(result,reports,pins):
                if key=='sha':pins[str(fd.UPSTREAM288_OUTPUT/'RESULT.json')]['sha256']='f'*64
                elif key=='size':pins[str(fd.UPSTREAM288_OUTPUT/'RESULT.json')]['size_bytes']-=1
                elif key=='science':result['scientific_readback']={}
                elif key=='count':result['upstream288_diagnostic']['event_count']=735
                elif key=='direct':reports['VERIFICATION.json']['direct_original_verify_called']=False
                elif key=='live':reports['VERIFICATION.json']['original_live_reader_changed']=True
                elif key=='reparse':reports['SCIENCE_REVIEW.json']['readback_reparsed_equal']=False
                elif key=='final':reports['FINAL_INDEPENDENT_CHECK.json']['earlier_two_failures_systemps_and_upstream291_preserved']=False
                elif key=='closed':reports['VERIFY_TOOLS.json']['observed_closed']=False
                elif key=='bool':reports['VERIFY_TOOLS.json']['original_integer_exit_code']=True
                elif key=='terminal':reports['VERIFY_TOOLS.json']['actual_terminal_return']['exit_code']=1
                elif key=='sequence':reports['VERIFY_TOOLS.json']['actual_tool_returns'][-1]['output']='wrong'
                elif key=='redirect':reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=dict(reports['VERIFY_TOOLS.json']['redirected_stdout_pin'],path='/decoy/result.json')
                elif key=='run':reports['RUN_TOOLS.json']['engineering_attempts']=2
                elif key=='link':
                    reports['RUN_TOOLS.json']['actual_terminal_return']['output']=json.dumps(dict(result_pin={},status='STOPPED_NO_RETRY',completed_stages=[]))
                    reports['RUN_TOOLS.json']['actual_tool_returns'][-1]=copy.deepcopy(reports['RUN_TOOLS.json']['actual_terminal_return'])
            return alter
        for key in ('sha','size','science','count','direct','live','reparse','final','closed','bool','terminal','sequence','redirect','run','link'):
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):self.synthetic(mutation(key))

    def test_prior291_loader_is_exact_single_path_nofollow_fullhash_and_identity(self):
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-prior-'))).resolve()
        path=root/'RESULT.json';raw=b'{"value":1792706265482970498}\n';path.write_bytes(raw)
        actual=fd.pf.stable_pin(path)
        for key,value in [('UPSTREAM288_OUTPUT',root),('UPSTREAM288_RESULT_SHA',actual['sha256']),('UPSTREAM288_RESULT_BYTES',len(raw))]:self.stack.enter_context(mock.patch.object(fd,key,value))
        self.assertEqual(fd.read_prior_upstream288_result(actual),json.loads(raw))
        for key,value in [('path',str(root/'another.json')),('sha256','f'*64),('size_bytes',len(raw)-1),('size_bytes',True),('identity',actual['identity'][:-1]+[actual['identity'][-1]+1])]:
            bad=copy.deepcopy(actual);bad[key]=value
            with self.subTest(key=key),self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream288_result(bad)
        path.rename(root/'original');path.symlink_to(root/'original')
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream288_result(actual)
        path.unlink();path.write_bytes(raw);actual=fd.pf.stable_pin(path)
        real=fd.pf.stable_pin
        def replace_after_verified(p,expected=None):
            answer=real(p,expected=expected);Path(p).rename(root/'held');Path(p).write_bytes(raw);return answer
        with mock.patch.object(fd.pf,'stable_pin',side_effect=replace_after_verified),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream288_result(actual)

class PriorUpstream285ClosureTests(NoExecution):
    def synthetic(self,mutate=lambda *x:None):
        tree=ast.parse(Path(fd.__file__).read_text())
        fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='prior_upstream285_evidence')
        hashes=next(ast.literal_eval(n.value) for n in fun.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pinned')
        pp=dict(pin(fd.UPSTREAM285_CONTROL/'PLAN.json'),sha256=fd.UPSTREAM285_PLAN_SHA)
        rp=dict(pin(fd.UPSTREAM285_OUTPUT/'RESULT.json'),sha256=fd.UPSTREAM285_RESULT_SHA,size_bytes=fd.UPSTREAM285_RESULT_BYTES);rp['identity'][4]=rp['size_bytes']
        cp=dict(pin(fd.UPSTREAM285_OUTPUT/'EXECUTION_CLAIM.json'),sha256=fd.UPSTREAM285_CLAIM_SHA)
        evidence={name:dict(pin(fd.UPSTREAM285_CONTROL/name),sha256=sha) for name,sha in hashes.items()}
        reports={name:json.loads((fd.UPSTREAM285_CONTROL/name).read_bytes()) for name in hashes}
        nested=pin(fd.UPSTREAM285_OUTPUT/'context/arbitrary-scientific-input.xsm')
        canonical=pin(fd.UPSTREAM285_CONTROL/'nested/retained-tools.json')
        source=pin(fd.ROOT/'validation/axial_material/a1b2a3_axial_upstream285.py')
        old={'source_pins':{'driver':source},'arbitrary_nested':{'required_input':nested}}
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,
            failure="RuntimeError('own-child wall cap reached')",diagnostic_error=None,
            upstream285_diagnostic={'completed_upstream285_blocks':28,'event_count':644})
        claim={'plan_pin':pp,'no_retry':True}
        reports['VERIFICATION.json'].update(plan_pin=pp,result_pin=rp)
        reports['SCIENCE_REVIEW.json']['input_pins'][rp['path']]=rp
        reports['FINAL_INDEPENDENT_CHECK.json'].update(plan_pin=pp,result_pin=rp,verification_pin=evidence['VERIFICATION.json'],science_pin=evidence['SCIENCE_REVIEW.json'])
        reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=evidence['VERIFICATION.json']
        for name,output in [('SCIENCE_REVIEW_TOOLS.json',dict(path=evidence['SCIENCE_REVIEW.json']['path'],sha256=evidence['SCIENCE_REVIEW.json']['sha256'])),
                ('FINAL_CHECK_TOOLS.json',dict(report_pin=evidence['FINAL_INDEPENDENT_CHECK.json'])),
                ('RUN_TOOLS.json',dict(result_pin=rp,status='STOPPED_NO_RETRY',completed_stages=[]))]:
            reports[name]['actual_terminal_return']['output']=json.dumps(output)
            reports[name]['actual_tool_returns'][-1]=copy.deepcopy(reports[name]['actual_terminal_return'])
        pins={x['path']:x for x in (pp,rp,cp,nested,canonical,source,*evidence.values())}
        metadata={pp['path']:old,cp['path']:claim,**{x['path']:reports[name] for name,x in evidence.items()}}
        mutate(result,reports,pins)
        full_science={k:copy.deepcopy(v) for k,v in reports['SCIENCE_REVIEW.json'].items() if k not in ('full_report_archive','full_report_omitted_fields')}
        for k in reports['SCIENCE_REVIEW.json']['full_report_omitted_fields']:full_science[k]={}
        verified=[]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(fd.pf,'stable_pin',side_effect=lambda p,expected=None:pins[str(p)]))
            stack.enter_context(mock.patch.object(fd,'read_metadata',side_effect=lambda p:metadata[p['path']]))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream285_science_archive',return_value=full_science))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream285_result',side_effect=lambda p:result if p==rp else (_ for _ in ()).throw(AssertionError('wrong predecessor pin'))))
            stack.enter_context(mock.patch.object(fd.pf,'verify_pins',side_effect=lambda values:verified.extend(values)))
            stack.enter_context(mock.patch.object(Path,'rglob',return_value=[Path(canonical['path'])]))
            stack.enter_context(mock.patch.object(Path,'is_file',return_value=True))
            values=fd.prior_upstream285_evidence()
        return values,verified,nested,canonical,source

    def test_complete_prior285_nested_support_canonical_and_actual_receipts(self):
        values,verified,nested,canonical,source=self.synthetic();retained={x['path']:x for x in values[3].values()}
        for x in (nested,canonical,source):self.assertEqual(retained[x['path']],x)
        self.assertEqual(set(retained),{x['path'] for x in verified});self.assertNotIn('/bin/ps',retained)

    def test_prior285_exact_result_no_science_and_true_closed_links_fail_closed(self):
        def mutation(key):
            def alter(result,reports,pins):
                if key=='sha':pins[str(fd.UPSTREAM285_OUTPUT/'RESULT.json')]['sha256']='f'*64
                elif key=='size':pins[str(fd.UPSTREAM285_OUTPUT/'RESULT.json')]['size_bytes']-=1
                elif key=='science':result['scientific_readback']={}
                elif key=='count':result['upstream285_diagnostic']['event_count']=643
                elif key=='direct':reports['VERIFICATION.json']['direct_original_verify_called']=False
                elif key=='live':reports['VERIFICATION.json']['original_live_reader_changed']=True
                elif key=='reparse':reports['SCIENCE_REVIEW.json']['readback_reparsed_equal']=False
                elif key=='final':reports['FINAL_INDEPENDENT_CHECK.json']['earlier_two_failures_systemps_upstream291_and_upstream288_preserved']=False
                elif key=='closed':reports['VERIFY_TOOLS.json']['observed_closed']=False
                elif key=='bool':reports['VERIFY_TOOLS.json']['original_integer_exit_code']=True
                elif key=='terminal':reports['VERIFY_TOOLS.json']['actual_terminal_return']['exit_code']=1
                elif key=='sequence':reports['VERIFY_TOOLS.json']['actual_tool_returns'][-1]['output']='wrong'
                elif key=='redirect':reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=dict(reports['VERIFY_TOOLS.json']['redirected_stdout_pin'],path='/decoy/result.json')
                elif key=='run':reports['RUN_TOOLS.json']['engineering_attempts']=2
                elif key=='link':
                    reports['RUN_TOOLS.json']['actual_terminal_return']['output']=json.dumps(dict(result_pin={},status='STOPPED_NO_RETRY',completed_stages=[]))
                    reports['RUN_TOOLS.json']['actual_tool_returns'][-1]=copy.deepcopy(reports['RUN_TOOLS.json']['actual_terminal_return'])
            return alter
        for key in ('sha','size','science','count','direct','live','reparse','final','closed','bool','terminal','sequence','redirect','run','link'):
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):self.synthetic(mutation(key))

    def test_prior285_loader_is_exact_single_path_nofollow_fullhash_and_identity(self):
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-prior-'))).resolve()
        path=root/'RESULT.json';raw=b'{"value":1792706265482970498}\n';path.write_bytes(raw)
        actual=fd.pf.stable_pin(path)
        for key,value in [('UPSTREAM285_OUTPUT',root),('UPSTREAM285_RESULT_SHA',actual['sha256']),('UPSTREAM285_RESULT_BYTES',len(raw))]:self.stack.enter_context(mock.patch.object(fd,key,value))
        self.assertEqual(fd.read_prior_upstream285_result(actual),json.loads(raw))
        for key,value in [('path',str(root/'another.json')),('sha256','f'*64),('size_bytes',len(raw)-1),('size_bytes',True),('identity',actual['identity'][:-1]+[actual['identity'][-1]+1])]:
            bad=copy.deepcopy(actual);bad[key]=value
            with self.subTest(key=key),self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream285_result(bad)
        path.rename(root/'original');path.symlink_to(root/'original')
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream285_result(actual)
        path.unlink();path.write_bytes(raw);actual=fd.pf.stable_pin(path)
        real=fd.pf.stable_pin
        def replace_after_verified(p,expected=None):
            answer=real(p,expected=expected);Path(p).rename(root/'held');Path(p).write_bytes(raw);return answer
        with mock.patch.object(fd.pf,'stable_pin',side_effect=replace_after_verified),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream285_result(actual)


class PriorUpstream282ClosureTests(NoExecution):
    def synthetic(self,mutate=lambda *x:None):
        tree=ast.parse(Path(fd.__file__).read_text())
        fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='prior_upstream282_evidence')
        hashes=next(ast.literal_eval(n.value) for n in fun.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pinned')
        pp=dict(pin(fd.UPSTREAM282_CONTROL/'PLAN.json'),sha256=fd.UPSTREAM282_PLAN_SHA)
        rp=dict(pin(fd.UPSTREAM282_OUTPUT/'RESULT.json'),sha256=fd.UPSTREAM282_RESULT_SHA,size_bytes=fd.UPSTREAM282_RESULT_BYTES);rp['identity'][4]=rp['size_bytes']
        cp=dict(pin(fd.UPSTREAM282_OUTPUT/'EXECUTION_CLAIM.json'),sha256=fd.UPSTREAM282_CLAIM_SHA)
        evidence={name:dict(pin(fd.UPSTREAM282_CONTROL/name),sha256=sha) for name,sha in hashes.items()}
        reports={name:json.loads((fd.UPSTREAM282_CONTROL/name).read_bytes()) for name in hashes}
        nested=pin(fd.UPSTREAM282_OUTPUT/'context/arbitrary-scientific-input.xsm')
        canonical=pin(fd.UPSTREAM282_CONTROL/'nested/retained-tools.json')
        source=pin(fd.ROOT/'validation/axial_material/a1b2a3_axial_upstream282.py')
        old={'source_pins':{'driver':source},'arbitrary_nested':{'required_input':nested}}
        result=dict(plan_pin=pp,status='STOPPED_NO_RETRY',completed_stages=[],scientific_readback=None,axial_output_pin=None,
            failure="RuntimeError('own-child wall cap reached')",diagnostic_error=None,
            upstream282_diagnostic={'completed_upstream282_blocks':31,'event_count':713})
        claim={'plan_pin':pp,'no_retry':True}
        reports['VERIFICATION.json'].update(plan_pin=pp,result_pin=rp)
        reports['SCIENCE_REVIEW.json']['input_pins'][rp['path']]=rp
        reports['FINAL_INDEPENDENT_CHECK.json'].update(plan_pin=pp,result_pin=rp,verification_pin=evidence['VERIFICATION.json'],science_pin=evidence['SCIENCE_REVIEW.json'])
        reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=evidence['VERIFICATION.json']
        for name,output in [('SCIENCE_REVIEW_TOOLS.json',dict(path=evidence['SCIENCE_REVIEW.json']['path'],sha256=evidence['SCIENCE_REVIEW.json']['sha256'])),
                ('FINAL_INDEPENDENT_CHECK_TOOLS.json',dict(report_pin=evidence['FINAL_INDEPENDENT_CHECK.json'])),
                ('RUN_TOOLS.json',dict(result_pin=rp,status='STOPPED_NO_RETRY',completed_stages=[]))]:
            reports[name]['actual_terminal_return']['output']=json.dumps(output)
            reports[name]['actual_tool_returns'][-1]=copy.deepcopy(reports[name]['actual_terminal_return'])
        pins={x['path']:x for x in (pp,rp,cp,nested,canonical,source,*evidence.values())}
        lean=dict(pin(fd.UPSTREAM282_CONTROL/'VERIFY_SAVED_LEAN.py'),sha256='8639a65627384f9805d34acd6e9e0658ace6329a7bd6cd632d230c5c4c8fe7fb')
        pins[lean['path']]=lean
        reports['VERIFICATION.json']['verifier_helper_pin']=lean
        reports['FINAL_INDEPENDENT_CHECK.json']['successful_verifier_helper_pin']=lean
        for name,empty in (('VERIFY_INITIAL_FAILURE_TOOLS.json','VERIFICATION_INITIAL_EMPTY.json'),('VERIFY_MALLOC_FAILURE_TOOLS.json','VERIFICATION_MALLOC_EMPTY.json')):
            ep=dict(pin(fd.UPSTREAM282_CONTROL/empty),size_bytes=0);ep['identity'][4]=0;pins[ep['path']]=ep
            reports[name]['retained_empty_stdout_pin']=ep
        metadata={pp['path']:old,cp['path']:claim,**{x['path']:reports[name] for name,x in evidence.items()}}
        mutate(result,reports,pins)
        full_science={k:copy.deepcopy(v) for k,v in reports['SCIENCE_REVIEW.json'].items() if k not in ('full_report_archive','full_report_omitted_fields')}
        for k in reports['SCIENCE_REVIEW.json']['full_report_omitted_fields']:full_science[k]={}
        verified=[]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(fd.pf,'stable_pin',side_effect=lambda p,expected=None:pins[str(p)]))
            stack.enter_context(mock.patch.object(fd,'read_metadata',side_effect=lambda p:metadata[p['path']]))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream282_science_archive',return_value=full_science))
            stack.enter_context(mock.patch.object(fd,'read_prior_upstream282_result',side_effect=lambda p:result if p==rp else (_ for _ in ()).throw(AssertionError('wrong predecessor pin'))))
            stack.enter_context(mock.patch.object(fd.pf,'verify_pins',side_effect=lambda values:verified.extend(values)))
            stack.enter_context(mock.patch.object(Path,'rglob',return_value=[Path(canonical['path'])]))
            stack.enter_context(mock.patch.object(Path,'is_file',return_value=True))
            values=fd.prior_upstream282_evidence()
        return values,verified,nested,canonical,source

    def test_complete_prior282_nested_support_canonical_and_actual_receipts(self):
        values,verified,nested,canonical,source=self.synthetic();retained={x['path']:x for x in values[3].values()}
        for x in (nested,canonical,source):self.assertEqual(retained[x['path']],x)
        self.assertEqual(set(retained),{x['path'] for x in verified});self.assertNotIn('/bin/ps',retained)

    def test_prior282_exact_result_no_science_and_true_closed_links_fail_closed(self):
        def mutation(key):
            def alter(result,reports,pins):
                if key=='sha':pins[str(fd.UPSTREAM282_OUTPUT/'RESULT.json')]['sha256']='f'*64
                elif key=='size':pins[str(fd.UPSTREAM282_OUTPUT/'RESULT.json')]['size_bytes']-=1
                elif key=='science':result['scientific_readback']={}
                elif key=='count':result['upstream282_diagnostic']['event_count']=712
                elif key=='failure_exit':reports['VERIFY_INITIAL_FAILURE_TOOLS.json']['actual_terminal_return']['exit_code']=0
                elif key=='failure_native':reports['VERIFY_MALLOC_FAILURE_TOOLS.json']['native_started']=True
                elif key=='lean':reports['VERIFICATION.json']['original_function_objects_code_and_namespaces_unchanged']=False
                elif key=='deferred':reports['VERIFICATION.json']['wrapper_duplicate_plan_bindings_deferred']=False
                elif key=='retention':reports['FINAL_INDEPENDENT_CHECK.json']['readonly_verification_failures_preserved']=1
                elif key=='direct':reports['VERIFICATION.json']['direct_original_verify_called']=False
                elif key=='live':reports['VERIFICATION.json']['original_live_reader_changed']=True
                elif key=='reparse':reports['SCIENCE_REVIEW.json']['readback_reparsed_equal']=False
                elif key=='final':reports['FINAL_INDEPENDENT_CHECK.json']['earlier_two_failures_systemps_upstream291_and_upstream288_preserved']=False
                elif key=='closed':reports['VERIFY_TOOLS.json']['observed_closed']=False
                elif key=='bool':reports['VERIFY_TOOLS.json']['original_integer_exit_code']=True
                elif key=='terminal':reports['VERIFY_TOOLS.json']['actual_terminal_return']['exit_code']=1
                elif key=='sequence':reports['VERIFY_TOOLS.json']['actual_tool_returns'][-1]['output']='wrong'
                elif key=='redirect':reports['VERIFY_TOOLS.json']['redirected_stdout_pin']=dict(reports['VERIFY_TOOLS.json']['redirected_stdout_pin'],path='/decoy/result.json')
                elif key=='run':reports['RUN_TOOLS.json']['engineering_attempts']=2
                elif key=='link':
                    reports['RUN_TOOLS.json']['actual_terminal_return']['output']=json.dumps(dict(result_pin={},status='STOPPED_NO_RETRY',completed_stages=[]))
                    reports['RUN_TOOLS.json']['actual_tool_returns'][-1]=copy.deepcopy(reports['RUN_TOOLS.json']['actual_terminal_return'])
            return alter
        for key in ('sha','size','science','count','direct','live','reparse','final','closed','bool','terminal','sequence','redirect','run','link','failure_exit','failure_native','lean','deferred','retention'):
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):self.synthetic(mutation(key))

    def test_prior282_loader_is_exact_single_path_nofollow_fullhash_and_identity(self):
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-prior-'))).resolve()
        path=root/'RESULT.json';raw=b'{"value":1792706265482970498}\n';path.write_bytes(raw)
        actual=fd.pf.stable_pin(path)
        for key,value in [('UPSTREAM282_OUTPUT',root),('UPSTREAM282_RESULT_SHA',actual['sha256']),('UPSTREAM282_RESULT_BYTES',len(raw))]:self.stack.enter_context(mock.patch.object(fd,key,value))
        self.assertEqual(fd.read_prior_upstream282_result(actual),json.loads(raw))
        for key,value in [('path',str(root/'another.json')),('sha256','f'*64),('size_bytes',len(raw)-1),('size_bytes',True),('identity',actual['identity'][:-1]+[actual['identity'][-1]+1])]:
            bad=copy.deepcopy(actual);bad[key]=value
            with self.subTest(key=key),self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream282_result(bad)
        path.rename(root/'original');path.symlink_to(root/'original')
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream282_result(actual)
        path.unlink();path.write_bytes(raw);actual=fd.pf.stable_pin(path)
        real=fd.pf.stable_pin
        def replace_after_verified(p,expected=None):
            answer=real(p,expected=expected);Path(p).rename(root/'held');Path(p).write_bytes(raw);return answer
        with mock.patch.object(fd.pf,'stable_pin',side_effect=replace_after_verified),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream282_result(actual)


class CompactPlanTests(NoExecution):
    def setUp(self):
        super().setUp()
        self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-plan-'))).resolve()
        self.path=self.root/'PLAN.json'
        self.stack.enter_context(mock.patch.object(driver,'PLAN_PATH',self.path))
        self.stack.enter_context(mock.patch.object(fd,'BUNDLE',self.root))
        self.plan={'plan_persistence_policy':copy.deepcopy(driver.PLAN_PERSISTENCE_POLICY),
                   'ns':1792701024763817208,'nested':{'nullable':None,'flag':False},'text':'\u4e2d\u6587\n"quoted"'}

    def test_complete_compact_plan_roundtrip_exact_bytes_and_shared_policy(self):
        original=driver.pf.write_new_json
        self.assertEqual(driver.PLAN_PERSISTENCE_POLICY,fd.PLAN_PERSISTENCE_POLICY)
        q=driver.write_plan_compact(self.plan)
        expected=(json.dumps(self.plan,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        self.assertEqual(self.path.read_bytes(),expected)
        self.assertEqual(driver.pf.read_json(q),self.plan)
        self.assertEqual(q['sha256'],hashlib.sha256(expected).hexdigest())
        self.assertIs(driver.pf.write_new_json,original)

    def test_actual_two_mib_control_boundary_includes_encoded_plan_before_create(self):
        n=len((json.dumps(self.plan,sort_keys=True,separators=(',',':'))+'\n').encode())
        existing=self.root/'retained.bin'
        with existing.open('wb') as f:f.truncate(fd.CONTROL_BOUND-n)
        driver.write_plan_compact(self.plan)
        self.assertEqual(fd.control_bytes(),2**21)
        self.path.unlink()
        with existing.open('r+b') as f:f.truncate(fd.CONTROL_BOUND-n+1)
        with self.assertRaises(fd.FDRefusal):driver.write_plan_compact(self.plan)
        self.assertFalse(self.path.exists())

    def test_exclusive_symlink_nonfinite_policy_and_fsync_failure_are_closed(self):
        self.path.write_bytes(b'old')
        with self.assertRaises(driver.pf.Refusal):driver.write_plan_compact(self.plan)
        self.assertEqual(self.path.read_bytes(),b'old');self.path.unlink()
        target=self.root/'other';target.write_bytes(b'keep');self.path.symlink_to(target)
        with self.assertRaises(driver.pf.Refusal):driver.write_plan_compact(self.plan)
        self.assertEqual(target.read_bytes(),b'keep');self.path.unlink()
        for bad in ({'plan_persistence_policy':{}},dict(self.plan,bad=float('nan'))):
            with self.assertRaises((driver.pf.Refusal,ValueError)):driver.write_plan_compact(bad)
            self.assertFalse(self.path.exists())
        with mock.patch.object(os,'fsync',side_effect=OSError('synthetic fsync failure')):
            with self.assertRaises(OSError):driver.write_plan_compact(self.plan)
        self.assertFalse(self.path.exists())

    def test_foreign_replacement_never_removed_and_real_report_metadata_is_complete(self):
        real=driver.pf.stable_pin
        def swap(path,expected=None):
            Path(path).rename(self.root/'original');Path(path).write_bytes(b'foreign')
            return real(path,expected=expected)
        with mock.patch.object(driver.pf,'stable_pin',side_effect=swap):
            with self.assertRaises(driver.pf.Refusal):driver.write_plan_compact(self.plan)
        self.assertEqual(self.path.read_bytes(),b'foreign')
        module=ast.parse(Path(driver.__file__).read_text())
        run=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='run')
        verify=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='verify')
        report=next(n.value for n in ast.walk(run) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='report' for t in n.targets))
        written={k.arg for k in report.keywords if k.arg is not None}
        # Extract the real verifier's metadata loops, rather than a duplicate
        # expected list. A missing persisted field must fail this regression.
        required=set()
        validation=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='validate_result')
        self.assertTrue(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='validate_result' for n in ast.walk(verify)))
        for loop in ast.walk(validation):
            if isinstance(loop,ast.For) and isinstance(loop.target,ast.Name) and loop.target.id=='key' and isinstance(loop.iter,ast.Tuple):
                if any(isinstance(n,ast.Subscript) and isinstance(n.value,ast.Name) and n.value.id=='result' and isinstance(n.slice,ast.Name) and n.slice.id=='key' for n in ast.walk(loop)):
                    required.update(ast.literal_eval(loop.iter))
        self.assertIn('plan_persistence_policy',required)
        self.assertFalse(required-written)
        self.assertTrue(required-(written-{'plan_persistence_policy'}))


class PriorUpstream288ArchiveTests(NoExecution):
    def test_archive_real_roundtrip_and_all_framing_and_identity_boundaries(self):
        import gzip
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-science-'))).resolve()
        path=root/'SCIENCE_REVIEW.full.json.gz';raw=b'{"field":[1,1792701024763817208],"science":false}'
        self.stack.enter_context(mock.patch.object(fd,'UPSTREAM288_CONTROL',root))
        def archive(blob):
            path.write_bytes(blob)
            return {'pin':fd.pf.stable_pin(path),'uncompressed_size_bytes':len(raw),
                    'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'gzip_single_member':True}
        row=archive(gzip.compress(raw,mtime=0))
        self.assertEqual(fd.read_prior_upstream288_science_archive(row),json.loads(raw))
        for key,value in [('uncompressed_size_bytes',len(raw)-1),('uncompressed_size_bytes',True),
                          ('uncompressed_sha256','f'*64),('gzip_single_member',False)]:
            bad=copy.deepcopy(row);bad[key]=value
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream288_science_archive(bad)
        for blob in (gzip.compress(raw,mtime=0)+gzip.compress(b'{}',mtime=0),gzip.compress(raw,mtime=0)+b'trailing',gzip.compress(raw,mtime=0)[:-1]):
            with self.assertRaises(fd.FDRefusal):fd.read_prior_upstream288_science_archive(archive(blob))
        row=archive(gzip.compress(raw,mtime=0));row['pin']['identity'][-1]+=1
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream288_science_archive(row)


class PriorUpstream285ArchiveTests(NoExecution):
    def test_archive_real_roundtrip_and_all_framing_and_identity_boundaries(self):
        import gzip
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot285-science-'))).resolve()
        path=root/'SCIENCE_REVIEW.full.json.gz';raw=b'{"field":[1,1792701024763817208],"science":false}'
        self.stack.enter_context(mock.patch.object(fd,'UPSTREAM285_CONTROL',root))
        def archive(blob):
            path.write_bytes(blob)
            return {'pin':fd.pf.stable_pin(path),'uncompressed_size_bytes':len(raw),
                    'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'gzip_single_member':True}
        row=archive(gzip.compress(raw,mtime=0))
        self.assertEqual(fd.read_prior_upstream285_science_archive(row),json.loads(raw))
        for key,value in [('uncompressed_size_bytes',len(raw)-1),('uncompressed_size_bytes',True),
                          ('uncompressed_sha256','f'*64),('gzip_single_member',False)]:
            bad=copy.deepcopy(row);bad[key]=value
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream285_science_archive(bad)
        for blob in (gzip.compress(raw,mtime=0)+gzip.compress(b'{}',mtime=0),gzip.compress(raw,mtime=0)+b'trailing',gzip.compress(raw,mtime=0)[:-1]):
            with self.assertRaises(fd.FDRefusal):fd.read_prior_upstream285_science_archive(archive(blob))
        row=archive(gzip.compress(raw,mtime=0));row['pin']['identity'][-1]+=1
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream285_science_archive(row)



class PriorUpstream282ArchiveTests(NoExecution):
    def test_archive_real_roundtrip_and_all_framing_and_identity_boundaries(self):
        import gzip
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot282-science-'))).resolve()
        path=root/'SCIENCE_REVIEW.full.json.gz';raw=b'{"field":[1,1792701024763817208],"science":false}'
        self.stack.enter_context(mock.patch.object(fd,'UPSTREAM282_CONTROL',root))
        def archive(blob):
            path.write_bytes(blob)
            return {'pin':fd.pf.stable_pin(path),'uncompressed_size_bytes':len(raw),
                    'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'gzip_single_member':True}
        row=archive(gzip.compress(raw,mtime=0))
        self.assertEqual(fd.read_prior_upstream282_science_archive(row),json.loads(raw))
        for key,value in [('uncompressed_size_bytes',len(raw)-1),('uncompressed_size_bytes',True),
                          ('uncompressed_sha256','f'*64),('gzip_single_member',False)]:
            bad=copy.deepcopy(row);bad[key]=value
            with self.subTest(key=key),self.assertRaises(fd.FDRefusal):fd.read_prior_upstream282_science_archive(bad)
        for blob in (gzip.compress(raw,mtime=0)+gzip.compress(b'{}',mtime=0),gzip.compress(raw,mtime=0)+b'trailing',gzip.compress(raw,mtime=0)[:-1]):
            with self.assertRaises(fd.FDRefusal):fd.read_prior_upstream282_science_archive(archive(blob))
        row=archive(gzip.compress(raw,mtime=0));row['pin']['identity'][-1]+=1
        with self.assertRaises((fd.FDRefusal,fd.pf.Refusal)):fd.read_prior_upstream282_science_archive(row)


class SourceReviewGateTests(NoExecution):
    def fixture(self):
        plan,_=policy();pp=pin(driver.PLAN_PATH);rp=pin(driver.BUNDLE/'SOURCE_REVIEW.json');tp=pin(driver.BUNDLE/'SOURCE_REVIEW_TOOLS.json')
        review=dict(copy.deepcopy(plan),schema='A1B2A3_AXIAL_UPSTREAM279_SOURCE_REVIEW_V1',status='PASS_SOURCE_ONLY',source_only=True,native_started=False,failure=None,plan_pin=pp)
        actual={'exit_code':0,'output':json.dumps({'review_pin':rp})}
        tool=dict(schema='A1B2A3_AXIAL_UPSTREAM279_SOURCE_REVIEW_TOOLS_V1',observed_closed=True,original_integer_exit_code=0,actual_terminal_return=actual,actual_tool_returns=[copy.deepcopy(actual)])
        return plan,pp,rp,tp,review,tool

    def check(self,mutate=lambda *x:None):
        plan,pp,rp,tp,review,tool=self.fixture();mutate(review,tool)
        rows={rp['path']:review,tp['path']:tool};pins={p['path']:p for p in (rp,tp)}
        with mock.patch.object(driver.pf,'stable_pin',side_effect=lambda p:pins[str(p)]),mock.patch.object(driver.pf,'read_json',side_effect=lambda p:rows[p['path']]):
            return driver.source_review(pp,plan)

    def test_source_review_must_bind_new_compact_policy_and_systemps_lineage(self):
        self.check()
        for key in ('plan_persistence_policy','prior_upstream282_plan_pin','prior_upstream282_result_pin','prior_upstream282_claim_pin','prior_upstream285_plan_pin','prior_upstream285_result_pin','prior_upstream285_claim_pin','prior_upstream288_plan_pin','prior_upstream288_result_pin','prior_upstream288_claim_pin','result_persistence_policy','prior_systemps_plan_pin','prior_systemps_result_pin','prior_systemps_claim_pin','prior_upstream291_plan_pin','prior_upstream291_result_pin','prior_upstream291_claim_pin'):
            for remove in (True,False):
                def change(review,tool):
                    if remove:review.pop(key)
                    else:review[key]={}
                with self.subTest(key=key,remove=remove),self.assertRaises(driver.pf.Refusal):self.check(change)

    def test_source_review_requires_real_closed_zero_exit_receipt(self):
        for key in ('closed','bool','terminal','sequence'):
            def change(review,tool):
                if key=='closed':tool['observed_closed']=False
                elif key=='bool':tool['original_integer_exit_code']=True
                elif key=='terminal':tool['actual_terminal_return']['exit_code']=1
                else:tool['actual_tool_returns'][-1]['output']='different'
            with self.subTest(key=key),self.assertRaises(driver.pf.Refusal):self.check(change)


class CanonicalStreamingTests(NoExecution):
    def test_exact_old_dumps_semantics_for_types_unicode_escapes_and_signed_zero(self):
        pairs=[(True,1),(False,0),(1,1.0),(0.0,-0.0),({'x':'\u96ea😀\n\"'}, {'x':'\u96ea😀\n\"'}),
               ({'a':1,'b':[None,False,-0.0]}, {'b':[None,False,-0.0],'a':1}),
               ({1:'integer'}, {'1':'integer'}), ([1,2],[1,2,3]), ({'a':1},{'a':1,'b':2})]
        for left,right in pairs:
            with self.subTest(left=left,right=right):
                expected=json.dumps(left,sort_keys=True,allow_nan=False)==json.dumps(right,sort_keys=True,allow_nan=False)
                self.assertEqual(driver.exact_canonical_json_equal(left,right),expected)

    def test_multichunk_token_boundaries_full_eof_and_late_mismatch(self):
        for count in (65535,65536,65537,131073):
            left={'a':['x'*count,'\u5c3e'], 'z':list(range(7))}
            self.assertTrue(driver.exact_canonical_json_equal(left,copy.deepcopy(left)))
            right=copy.deepcopy(left);right['z'].append(8)
            self.assertFalse(driver.exact_canonical_json_equal(left,right))
            self.assertFalse(driver.exact_canonical_json_equal(right,left))
        ticks=[]
        self.assertFalse(driver.exact_canonical_json_equal(['a','x'*200000],['b','x'*200000],lambda:ticks.append(1)))
        self.assertGreaterEqual(len(ticks),16)  # mismatch still consumes both full comparison streams

    def test_complete_left_then_right_validation_does_not_mask_late_invalid(self):
        class Unsupported: pass
        for left,right,kind in [(['different',float('nan')],['x',Unsupported()],ValueError),
                                (['different',Unsupported()],['x',float('nan')],TypeError),
                                (['a'],['b','x'*70000,float('inf')],ValueError),
                                (['a'],['b','x'*70000,Unsupported()],TypeError)]:
            with self.subTest(kind=kind),self.assertRaises(kind):driver.exact_canonical_json_equal(left,right)
        cycle=[];cycle.append(cycle)
        with self.assertRaises(ValueError):driver.exact_canonical_json_equal(cycle,[])
        with self.assertRaises(TypeError):driver.exact_canonical_json_equal({1:0,'x':0},{})

    def test_checkpoint_refusal_propagates_before_result(self):
        for stop in (1,3,9):
            count=[0]
            def checkpoint():
                count[0]+=1
                if count[0]==stop:raise driver.pf.Refusal('synthetic whole budget')
            with self.subTest(stop=stop),self.assertRaisesRegex(driver.pf.Refusal,'whole budget'):
                driver.exact_canonical_json_equal('x'*200000,'x'*200000,checkpoint)

    def test_verify_ast_has_only_exact_diagnostic_comparison_and_added_lineage_delta(self):
        previous=Path(driver.__file__).with_name('a1b2a3_axial_upstream282.py').read_text()
        current=Path(driver.__file__).read_text()
        old=next(n for n in ast.parse(previous).body if isinstance(n,ast.FunctionDef) and n.name=='verify')
        new=next(n for n in ast.parse(current).body if isinstance(n,ast.FunctionDef) and n.name=='verify')
        normalized=ast.unparse(new).replace('upstream279','upstream282').replace('UPSTREAM279','UPSTREAM282')
        node=ast.parse(normalized).body[0]
        class Normalize(ast.NodeTransformer):
            def visit_Tuple(self,n):
                n.elts=[x for x in n.elts if not isinstance(x,ast.Constant) or x.value not in ('prior_upstream282_plan_pin','prior_upstream282_result_pin','prior_upstream282_claim_pin')]
                return self.generic_visit(n)
            def visit_Call(self,n):
                n=self.generic_visit(n)
                if isinstance(n.func,ast.Name) and n.func.id=='exact_canonical_json_equal':
                    self.asserted=True
                    return ast.Call(func=ast.Attribute(value=ast.Name(id='pf',ctx=ast.Load()),attr='same_json',ctx=ast.Load()),args=n.args[:2],keywords=[])
                return n
        normalize=Normalize();node=normalize.visit(node)
        self.assertTrue(normalize.asserted)
        self.assertEqual(ast.dump(node,include_attributes=False),ast.dump(old,include_attributes=False))


class CanonicalHelperTests(NoExecution):
    def test_fixed_roles_current_full_identity_and_prepare_validate_wiring(self):
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix='spot279-helper-'))).resolve()
        self.stack.enter_context(mock.patch.object(driver,'BUNDLE',root))
        for name in ('VALIDATE_PLAN_ONLY.py','VERIFY_SAVED_COMPACT.py'):(root/name).write_text('# immutable CLI entry\n')
        expected=driver.canonical_helper_pins();plan={'support_pins':copy.deepcopy(expected)}
        self.assertEqual(set(expected),{'canonical_plan_preflight','canonical_saved_verifier'})
        driver.validate_canonical_helpers(plan)
        for role in expected:
            for key,value in [('missing',None),('path',str(root/'other.py')),('sha256','f'*64),('size_bytes',1),('identity',[] )]:
                bad=copy.deepcopy(plan)
                if key=='missing':del bad['support_pins'][role]
                else:bad['support_pins'][role][key]=value
                with self.subTest(role=role,key=key),self.assertRaises(driver.pf.Refusal):driver.validate_canonical_helpers(bad)
        path=root/'VERIFY_SAVED_COMPACT.py';path.rename(root/'held');path.write_text('# immutable CLI entry\n')
        with self.assertRaises(driver.pf.Refusal):driver.validate_canonical_helpers(plan)
        path.unlink();path.symlink_to(root/'held')
        with self.assertRaises(driver.pf.Refusal):driver.canonical_helper_pins()
        funcs={n.name:ast.unparse(n) for n in ast.parse(Path(driver.__file__).read_text()).body if isinstance(n,ast.FunctionDef)}
        self.assertIn('support.update(canonical_helper_pins())',funcs['prepare'])
        self.assertLess(funcs['validate_plan'].index('validate_canonical_helpers(plan)'),funcs['validate_plan'].index('predecessor_evidence()'))


if __name__=='__main__':unittest.main()
