"""Sixteenth-stream pure regressions; never start native or a Host.

The previous 68 Host/reader cases remain covered by their existing bounded
89-test entry. This suite owns only the new protocol and its fixture. The
81-inner case uses the frozen lifetime-derived old fixture/readers explicitly;
it does not patch an old module or recreate the old high-memory path.
"""
from __future__ import annotations
import copy
import hashlib
import json
import gc
import stat
import math
import os
import re
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import a1b2a3_saved_readback_liveness as reader_liveness
import a1b2a3_synthetic_liveness as fixture_liveness
import a1b2a3_axial_residual_readback as residual
import a1b2a3_axial_grouped_readback as grouped
import a1b2a3_axial_upstream276_readback as upstream276
import test_a1b2a3_axial_donorflow as old_fixture
import test_a1b2a3_axial_upstream279 as previous_fixture
import test_a1b2a3_axial_grouped as fixture
import test_a1b2a3_axial_sourceterm as source_fixture



phase, prefix, inner, complete, pin = fixture.phase, fixture.prefix, fixture.inner, fixture.complete, fixture.pin
class NoExecution(fixture.NoExecution):
    def setUp(self):
        # Reclaim cycles left by the preceding case's mock cleanup before
        # generating another complete nested fixture. Cleanup runs LIFO.
        gc.collect()
        self.addCleanup(gc.collect)
        super().setUp()
        for name in ('fork', 'forkpty', 'posix_spawn', 'posix_spawnp'):
            if hasattr(os, name):
                self.stack.enter_context(mock.patch.object(os, name, side_effect=AssertionError('process forbidden in upstream276 pure test')))

    def tearDown(self):
        super().tearDown()
        gc.collect()



def upstream276_line(row,seq):
    values=dict(row,seq=seq);parts=[]
    for key in upstream276.FIELDS[row['event']]:
        value=values[key]
        if key in upstream276.REAL_FIELDS:
            mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
        parts.append(key+'='+str(value))
    return 'SPOT_UPSTREAM276_V1 '+' '.join(parts)+'\n'

_DERIVED_PREDECESSOR = None


def predecessor_tools():
    """Pin and derive the sealed old chain; no reader/fixture runs here."""
    global _DERIVED_PREDECESSOR
    if _DERIVED_PREDECESSOR is None:
        paths = [reader_liveness.ROOT / ('a1b2a3_axial_' + name + '_readback.py')
                 for name in reader_liveness.CHAIN]
        paths += [reader_liveness.ROOT / ('test_a1b2a3_axial_' + name + '.py')
                  for name in (*fixture_liveness.FIXTURES, 'grouped')]
        pins = {}
        for path in paths:
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
                before = os.fstat(stream.fileno())
                data = stream.read(262145)
                assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and len(data) < 262144
                identity = reader_liveness._identity(before)
                assert identity == reader_liveness._identity(os.fstat(stream.fileno())) == reader_liveness._identity(path.stat())
            pins[str(path)] = dict(path=str(path), size_bytes=len(data),
                                   sha256=hashlib.sha256(data).hexdigest(), identity=identity)
        _DERIVED_PREDECESSOR = fixture_liveness.derive_fixture(previous_fixture, pins)
    return _DERIVED_PREDECESSOR


def base_log(events):
    return predecessor_tools()[0](events)


def upstream276_bundle(check,previous):
    it,jt,start=check['it'],check['jt'],check['igbeg'];head=dict(it=it,jt=jt)
    skipped=(previous[1]+1,jt-1) if previous[0]==it and previous[1]+1<jt else (0,0)
    rows=[dict(head,event='BEGIN',igbeg=start,nreg=384,nunk=1800,ngrp=370,nfloor=48,nreg2d=8,
        insb=1,lscal=0,source_slot=7,pre_sweep=1,post_accel=1,active_count=sum(g>=start for g in upstream276.GROUPS),
        has_previous=int(jt>1),recipient_active_count=sum(g>=start for g in upstream276.RECIPIENTS),
        feedback_active_count=sum(g>=start for g in upstream276.FEEDBACK_TARGETS),external_groups=367,
        sampling='DENSE64_PAIR16',previous_printed_it=previous[0],previous_printed_jt=previous[1],
        printed_consecutive=int(previous==(it,jt-1)),skipped_first=skipped[0],skipped_last=skipped[1])]
    template=old_fixture.donor_bundle(dict(check,igbeg=1))
    for g in upstream276.GROUPS:
        gh=dict(head,ig=g)
        if g<start:
            rows.append(dict(gh,event='FROZEN',ir=58,index=172,floor=10,old=0.,new=0.,active=0,source_built=0));continue
        state=copy.deepcopy(next(r for r in template if r['event']=='STATE'));state.update(gh,old=0.,new=0.);rows.append(state)
        net=dict(gh,event='NETWORK')
        for j,d in enumerate([d for d in upstream276.GROUPS if d!=g],1):
            net.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(net)
        for space in ('RAW','MODAL'):
            ext=copy.deepcopy(next(r for r in template if r['event']=='EXTERNAL' and r['space']==space));ext.update(gh);rows.append(ext)
    for g in upstream276.RECIPIENTS:
        gh=dict(head,ig=g,ir=58,index=172,floor=10)
        if g<start:rows.append(dict(gh,event='FEED_FROZEN',active=0,source_built=0));continue
        feed=dict(gh,event='FEED')
        for j,d in enumerate(upstream276.GROUPS,1):
            feed.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(feed)
    for g in upstream276.FEEDBACK_TARGETS:
        gh=dict(head,ig=g,ir=58,index=172,floor=10)
        if g<start:rows.append(dict(gh,event='FEEDBACK_FROZEN',active=0,source_built=0));continue
        feed=dict(gh,event='FEEDBACK')
        for j,d in enumerate(upstream276.FEEDBACK_DONORS,1):
            feed.update({'j'+str(j)+'_'+k:v for k,v in dict(g=d,xs=0.,oldflux=0.,newflux=0.,old=0.,next=0.,k=0.,mold=0.,mnext=0.,old_k_error=0.,new_k_error=0.).items()})
        rows.append(feed)
    rows.append(dict(head,event='END',groups=3,feed_groups=3,feedback_groups=6,feedback_active_count=sum(g>=start for g in upstream276.FEEDBACK_TARGETS),active_count=sum(g>=start for g in upstream276.GROUPS),
        recipient_active_count=sum(g>=start for g in upstream276.RECIPIENTS),coefficient_unchanged=1,capture_ok=1,
        old_matches_previous_new=1,elapsed=check['elapsed']-.00001))
    return rows

def source_log(events,mutate=lambda rows:None):
    base=base_log(events);parsed=predecessor_tools()[1](base)
    checks={p['line']:p for p in parsed['upstream282_diagnostic']['upstream285_diagnostic']['upstream288_diagnostic']['upstream291_diagnostic']['upstream294_diagnostic']['upstream297_diagnostic']['upstream300_diagnostic']['upstream303_diagnostic']['upstream306_diagnostic']['upstream_diagnostic']['donorflow_diagnostic']['sourceterm_diagnostic']['grouped_diagnostic']['residual_diagnostic']['events']
        if p['event']=='INNER_CHECK' and upstream276.sampled(p['jt'])}
    del parsed
    gc.collect()
    mixed,rows=[],[];previous=(0,0)
    for i,line in enumerate(base.splitlines(keepends=True),1):
        if i in checks:
            check=checks[i];part=upstream276_bundle(check,previous);previous=(check['it'],check['jt'])
            rows.extend(part);mixed.extend(part)
        mixed.append(line)
    # The split lines now own the old text; retain neither the original
    # complete string nor the projected predecessor records while encoding.
    del base, checks
    gc.collect()
    mutate(rows);seq=0;out=[]
    for row in mixed:
        if isinstance(row,str):out.append(row)
        else:seq+=1;out.append(upstream276_line(row,seq))
    del mixed, rows
    gc.collect()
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
                row.update(top2_g=280,top3_g=281,top3_raw_xs=.5)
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
            elif line.startswith('SPOT_UPSTREAM276') and 'event=EXTERNAL ' in line:
                keys=['top2_raw_old','top2_raw_new','top3_raw_old','top3_raw_new']
        elif line.startswith('SPOT_SOURCETERM') and 'event=RAW ' in line and 'loc=FIXED ' in line and 'moment=1 ' in line:
            keys=['old','new']
        for key in keys:line=re.sub(r' '+key+r'=[^\s]+',' '+key+'=1.0000000000000000E+000',line)
        lines.append(line)
    return ''.join(lines)

def edit_sixteenth(text,event,key,value,*,jt=1,ig=None):
    lines=text.splitlines(keepends=True)
    index=next(i for i,line in enumerate(lines) if line.startswith('SPOT_UPSTREAM276_V1 ') and
        'event='+event+' ' in line and ' jt='+str(jt)+' ' in line and (ig is None or ' ig='+str(ig)+' ' in line))
    old=lines[index]
    if key in upstream276.REAL_FIELDS:
        mantissa,exponent=format(value,'.16E').split('E');value=mantissa+'E'+exponent[0]+exponent[1:].zfill(3)
    lines[index]=re.sub(r' '+key+r'=[^\s]+',' '+key+'='+str(value),old)
    return ''.join(lines)

def gap_fixture():
    def mutate(rows):
        point_change(rows,80,1.,1.);point_change(rows,81,1.,1.)
    return source_log(fixture.continuing(81),mutate)


class ParserTests(NoExecution):
    gap_fixture_provider = staticmethod(gap_fixture)
    def test_feedback_is_external_subset_with_actual_old_and_next_not_added_twice(self):
        report=upstream276.parse(feedback_log(fixture.continuing()))
        self.assertEqual(len(report['consecutive_printed_inner_checks']),1)
        self.assertEqual(report['consecutive_printed_inner_checks'][0]['confirmed_next_feedback_targets'],list(upstream276.FEEDBACK_TARGETS))
        block=report['upstream276_blocks'][0]
        self.assertTrue(block['feedback_external_top_witnesses'])
        for row in block['rows']:
            if row['event']=='STATE':self.assertEqual(row['outside_old'],3.5)
            if row['event']=='FEEDBACK':
                self.assertEqual(row['j1_old'],1.);self.assertEqual(row['j1_mold'],-1.)
        self.assertIn('never add',report['feedback_scope'])
        self.assertFalse(report['scientific_readback_granted'])

    def test_feedback_280_281_witness_is_fourteenth_not_fifteenth_or_thirteenth(self):
        text=feedback_log(fixture.continuing());report=upstream276.parse(text)
        nested=copy.deepcopy(report['upstream279_diagnostic'])
        fourteenth=nested['upstream282_diagnostic'];thirteenth=fourteenth['upstream285_diagnostic']
        for collection in (nested['upstream279_blocks'],thirteenth['upstream285_blocks']):
            for block in collection:
                for row in block['rows']:
                    if row['event']=='STATE':row['old']=row['new']=9.
        with mock.patch.object(upstream276.upstream279,'parse',return_value=nested):
            self.assertEqual(upstream276.parse(text)['completed_upstream276_blocks'],2)
        for donor in (280,281):
            bad=copy.deepcopy(nested)
            for block in bad['upstream282_diagnostic']['upstream282_blocks']:
                for row in block['rows']:
                    if row['event']=='STATE' and row['ig']==donor:row['old']=2.
            with mock.patch.object(upstream276.upstream279,'parse',return_value=bad):
                with self.assertRaisesRegex(upstream276.Upstream276Refusal,'fourteenth-stream old and new'):
                    upstream276.parse(text)

    def test_feedback_exact_two_donors_rejects_missing_or_third_fields(self):
        text=feedback_log(fixture.continuing());lines=text.splitlines(keepends=True)
        i=next(i for i,line in enumerate(lines) if line.startswith('SPOT_UPSTREAM276_V1 ') and 'event=FEEDBACK ' in line)
        for changed in (re.sub(r' j2_[^\s]+','',lines[i]),lines[i].rstrip('\n')+' j3_g=300\n'):
            bad=list(lines);bad[i]=changed
            with self.assertRaisesRegex(upstream276.Upstream276Refusal,'malformed upstream276'):
                upstream276.parse(''.join(bad))
        self.assertEqual(upstream276.FEEDBACK_DONORS,(280,281))
        self.assertEqual(sum(k.endswith('_g') for k in upstream276.FIELDS['FEEDBACK']),2)

    def test_feedback_raw_products_shared_donor_and_donor_order_are_strict(self):
        text=feedback_log(fixture.continuing())
        for key,value in [('j1_g',281),('j1_g',301),('j2_g',280),('j2_oldflux',2.),('j2_newflux',2.),('j2_old',math.nextafter(.5,1.)),('j2_next',math.nextafter(.5,1.)),('j2_old_k_error',0.),('j2_new_k_error',0.),('j1_oldflux',2.),('j1_newflux',2.),
                ('j1_old',math.nextafter(1.,2.)),('j1_next',math.nextafter(1.,2.)),
                ('j1_xs',.1),('j1_old_k_error',0.),('j1_new_k_error',0.)]:
            with self.subTest(key=key),self.assertRaises(upstream276.Upstream276Refusal):
                upstream276.parse(edit_sixteenth(text,'FEEDBACK',key,value))

    def test_feedback_external_membership_coefficients_and_adjacent_modal_are_checked(self):
        text=feedback_log(fixture.continuing())
        bad=edit_sixteenth(text,'FEEDBACK','j1_xs',2.)
        for key in ('j1_old','j1_next'):bad=edit_sixteenth(bad,'FEEDBACK',key,2.)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal,'same external source input'):upstream276.parse(bad)
        bad=text
        for key,value in [('j1_mold',-2.),('j1_old_k_error',-2.)]:bad=edit_sixteenth(bad,'FEEDBACK',key,value,jt=2,ig=277)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal,'feedback predicted'):upstream276.parse(bad)
        bad=edit_sixteenth(text,'FEEDBACK','j1_k',1.,jt=2,ig=277)
        bad=edit_sixteenth(bad,'FEEDBACK','j1_old_k_error',-2.,jt=2,ig=277)
        bad=edit_sixteenth(bad,'FEEDBACK','j1_new_k_error',0.,jt=2,ig=277)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal,'feedback coefficients changed'):upstream276.parse(bad)

    def test_feedback_count_and_inactive_targets_fail_closed(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=279,end=279)
        report=upstream276.parse(source_log(events))
        self.assertEqual(sum(r['event']=='FEEDBACK_FROZEN' for r in report['upstream276_events']),5)
        self.assertEqual(sum(r['event']=='FEEDBACK' for r in report['upstream276_events']),1)
        for event,key,value in [('BEGIN','feedback_active_count',2),('END','feedback_groups',5),
                ('END','feedback_active_count',2),('FEEDBACK_FROZEN','active',1),('FEEDBACK_FROZEN','source_built',1)]:
            with self.subTest(event=event,key=key),self.assertRaises(upstream276.Upstream276Refusal):
                upstream276.parse(edit_sixteenth(source_log(events),event,key,value))

    def test_complete_observer_is_never_science_or_full_causal_proof(self):
        r=upstream276.parse(source_log(complete()))
        self.assertEqual(r['status'],'OBSERVED_SOLVER_RETURN');self.assertEqual(r['completed_upstream276_blocks'],2)
        for key in ('scientific_readback_granted','physics_qualified','causal_explanation_proven','equation_residual_qualified','neutron_balance_qualified'):
            self.assertFalse(r[key])
        self.assertTrue(any(x.get('old_fit_error',0)>0 for x in r['upstream276_events']))

    def test_sampling_gap_has_no_claimed_cross_gap_propagation(self):
        holder=[self.gap_fixture_provider()]
        gc.collect()
        r=upstream276.parse(holder.pop(), predecessor_parse=predecessor_tools()[1])
        del holder
        self.assertEqual(len(r['upstream276_blocks']),67)
        self.assertEqual(r['unobserved_intervals'],[dict(outer=1,first=66,last=79,unobserved=True)])
        self.assertFalse(any(x['inner']==80 for x in r['consecutive_printed_inner_checks']))
        self.assertTrue(any(x['previous_inner']==80 and x['inner']==81 for x in r['consecutive_printed_inner_checks']))

    def test_observable_adjacent_old_new_and_contribution_identity(self):
        r=upstream276.parse(source_log(fixture.continuing()))
        self.assertEqual(len(r['consecutive_printed_inner_checks']),1)
        def mutate(rows):point_change(rows,2,1.,1.)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal,'adjacent printed'):upstream276.parse(source_log(fixture.continuing(),mutate))

    def test_sampling_previous_fields_and_dimensions_refused(self):
        for key,value in [('sampling','ALL'),('external_groups',366),('printed_consecutive',1),('previous_printed_jt',1),
            ('skipped_first',1),('has_previous',1),('source_slot',6),('active_count',2),('recipient_active_count',2),('nreg',383)]:
            def mutate(rows):rows[0][key]=value
            with self.subTest(key=key),self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(source_log(complete(),mutate))

    def test_missing_or_duplicate_frames_and_rows_fail_closed(self):
        text=source_log(fixture.continuing());lines=text.splitlines(keepends=True)
        for event in ('STATE','NETWORK','EXTERNAL','FEED','FEEDBACK','END'):
            bad=list(lines);i=next(i for i,l in enumerate(bad) if l.startswith('SPOT_UPSTREAM276') and 'event='+event+' ' in l);del bad[i]
            seq=0
            for i,l in enumerate(bad):
                if l.startswith('SPOT_UPSTREAM276'):seq+=1;bad[i]=re.sub(r'seq=\d+','seq='+str(seq),l,1)
            with self.subTest(event=event),self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(''.join(bad))
        with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(base_log(complete()))

    def test_zero_raw_feed_keeps_nonzero_recipient_modal_contribution(self):
        # A fixed-point zero XS must not erase the other seven radial regions.
        def mutate(rows):
            for row in rows:
                if row['event']=='FEED' and row['ig']==279:
                    state=next(r for r in rows if r['event']=='STATE' and r['ig']==274 and r['jt']==row['jt'] and r['it']==row['it'])
                    row.update(j1_xs=0.,j1_old=0.,j1_next=0.,j1_k=.25,
                        j1_mold=.25,j1_mnext=.25,j1_old_k_error=.25-.25*state['modal_old'],j1_new_k_error=.25-.25*state['modal_new'])
        text=source_log(fixture.continuing(),mutate);report=upstream276.parse(text)
        rows=[r for r in report['upstream276_events'] if r['event']=='FEED' and r['ig']==279]
        self.assertEqual(len(rows),2)
        for row in rows:self.assertEqual(row['j1_old'],0.);self.assertNotEqual(row['j1_mold'],0.)
        self.assertTrue(report['consecutive_printed_inner_checks'])
        bad=edit_sixteenth(text,'FEED','j1_old',math.nextafter(0.,1.),ig=279)
        with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(bad)

    def test_zero_raw_feedback_keeps_its_distinct_modal_coordinate(self):
        base=upstream276.upstream279.parse(base_log(fixture.continuing()))
        states={(b['begin']['it'],b['begin']['jt'],r['ig']):r for b in base['upstream282_diagnostic']['upstream282_blocks'] for r in b['rows'] if r['event']=='STATE'}
        def mutate(rows):
            for row in rows:
                if row['event']=='FEEDBACK' and row['ig']==274:
                    state=states[row['it'],row['jt'],280]
                    row.update(j1_xs=0.,j1_old=0.,j1_next=0.,j1_k=.125,
                        j1_mold=.125,j1_mnext=.125,j1_old_k_error=.125-.125*state['modal_old'],j1_new_k_error=.125-.125*state['modal_new'])
        text=source_log(fixture.continuing(),mutate);report=upstream276.parse(text)
        rows=[r for r in report['upstream276_events'] if r['event']=='FEEDBACK' and r['ig']==274]
        for row in rows:self.assertEqual(row['j1_old'],0.);self.assertNotEqual(row['j1_mold'],0.)
        bad=edit_sixteenth(text,'FEEDBACK','j1_old_k_error',1.,ig=274)
        with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(bad)

    def test_raw_edges_are_exact_not_one_ulp_tolerant(self):
        for event,key,value in [('FEED','j1_old',math.nextafter(0.,1.)),('NETWORK','j1_next',math.nextafter(0.,1.)),
            ('FEED','j1_xs',.1),('NETWORK','j1_g',310),('FEED','j1_oldflux',1.),('FEED','j1_old_k_error',1.)]:
            def mutate(rows):next(r for r in rows if r['event']==event)[key]=value
            with self.subTest(event=event,key=key),self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(source_log(complete(),mutate))

    def test_coefficients_cannot_change_between_captures(self):
        for key in ('mass','total','scat1','scat2','scat3','radial_coefficient','h'):
            def mutate(rows):next(r for r in rows if r['event']=='STATE' and r['it']==2)[key]+=1.
            with self.subTest(key=key),self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(source_log(complete(),mutate))

    def test_external_scope_order_products_and_signed_modal(self):
        r=upstream276.parse(source_log(complete()))
        ext=next(x for x in r['upstream276_events'] if x['event']=='EXTERNAL' and x['space']=='MODAL')
        self.assertNotEqual(ext['top1_old'],ext['top1_raw_xs']*ext['top1_raw_old'])
        for key,value in [('top1_g',274),('top2_g',1),('top1_old',math.nextafter(2.,3.)),('top1_delta',1.),('old_total',4.)]:
            def mutate(rows):next(x for x in rows if x['event']=='EXTERNAL' and x['space']=='RAW')[key]=value
            with self.subTest(key=key),self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(source_log(complete(),mutate))

    def test_feeds_cross_check_visible_fifteenth_stream_input(self):
        lines=[]
        for line in source_log(complete()).splitlines(keepends=True):
            if line.startswith('SPOT_UPSTREAM279_V1') and 'event=EXTERNAL ' in line and ' ig=277 ' in line:
                for j in (1,2,3):line=re.sub('top'+str(j)+r'_g=\d+','top'+str(j)+'_g='+str(273+j),line)
            lines.append(line)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal,'same downstream source input'):upstream276.parse(''.join(lines))

    def test_inactive_upstream276_and_recipients_have_no_fabricated_source(self):
        events=prefix()+[phase('OUTER_BEGIN',1)]+inner(1,1,1.,begin=279,end=279)
        r=upstream276.parse(source_log(events))
        self.assertEqual(sum(x['event']=='FROZEN' for x in r['upstream276_events']),3)
        self.assertEqual(sum(x['event']=='FEED_FROZEN' for x in r['upstream276_events']),2)
        def mutate(rows):next(x for x in rows if x['event']=='FEED_FROZEN')['source_built']=1
        with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(source_log(events,mutate))

    def test_nonfinite_unknown_fields_and_listing_are_not_capture(self):
        text=source_log(complete())
        start=text.index('SPOT_UPSTREAM276_V1 seq=2 ')
        nonfinite=text[:start]+text[start:].replace('modal_old=1.0000000000000000E+000','modal_old=NaN',1)
        unknown=text[:start]+text[start:].replace('event=FEED ','event=FAKE ',1)
        for bad in (text.replace('SPOT_UPSTREAM276_V1','SPOT_UPSTREAM276_V2',1),nonfinite,unknown):
            with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(bad)
        line=next(l for l in text.splitlines() if l.startswith('SPOT_UPSTREAM276'))
        self.assertEqual(upstream276.parse('0001 '+line+'\n')['event_count'],0)

    def test_partial_tail_and_both_caps_never_grant_science(self):
        text=source_log(fixture.continuing());start=text.index('SPOT_UPSTREAM276_V1 seq=2 ')
        partial=upstream276.parse(text[:start]+'SPOT_UPSTREAM276_V1 seq=2 event=STA')
        self.assertIsNotNone(partial['truncated_final_record']);self.assertFalse(partial['physics_qualified'])
        short=upstream276.parse(source_log(complete())+'SPOT_UPS')
        self.assertIsNotNone(short['truncated_final_record']);self.assertEqual(short['status'],'OBSERVED_PARTIAL_UPSTREAM276')
        for reason in ('BYTE_CAP','EVENT_CAP'):
            cap=text[:start]+'SPOT_UPSTREAM276_V1 seq=2 event=TRACE_LIMIT it=1 jt=1 reason='+reason+'\n'
            with mock.patch.object(upstream276,'MAX_EVENTS',2):r=upstream276.parse(cap)
            self.assertTrue(r['upstream276_trace_limit_observed']);self.assertFalse(r['scientific_readback_granted'])
            if reason=='EVENT_CAP':
                with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(cap)

    def test_preallocation_total_and_independent_stream_limits(self):
        self.assertEqual(upstream276.MAX_BYTES,32*2**20);self.assertEqual(upstream276.MAX_STREAM_BYTES,4*2**20)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal, 'total log byte limit'):
            upstream276.parse(' '*(upstream276.MAX_BYTES+1))
        text=source_log(complete());r=upstream276.parse(text)
        with mock.patch.object(upstream276,'MAX_STREAM_BYTES',r['observed_upstream276_stream_bytes']-1):
            with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(text)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'large.log'
            with p.open('wb') as f:f.truncate(upstream276.MAX_BYTES+1)
            with mock.patch('os.open',side_effect=AssertionError('must refuse before opening')):
                with self.assertRaises(upstream276.donorflow.source.SourcetermRefusal):upstream276.read_log(p)

class BoundaryTests(NoExecution):
    def test_sixteen_stream_chain_and_two_visible_witness_levels_are_exact(self):
        report=upstream276.parse(source_log(complete()))
        self.assertEqual(upstream276.GROUPS,(274,275,276))
        self.assertEqual(upstream276.RECIPIENTS,(277,278,279))
        self.assertEqual(upstream276.FEEDBACK_DONORS,(280,281))
        prior=report['upstream279_diagnostic']
        self.assertEqual(prior['schema'],'A1B2A3_AXIAL_UPSTREAM279_READBACK_V1')
        self.assertEqual(prior['upstream282_diagnostic']['schema'],'A1B2A3_AXIAL_UPSTREAM282_READBACK_V1')

    def test_parser_limits_accept_boundary_and_reject_plus_one(self):
        for key,cap in [('seq',4096),('it',500),('jt',740),('ig',370),('igbeg',371),
                        ('feedback_groups',6),('external_groups',367),('skipped_last',740)]:
            self.assertEqual(upstream276.typed({key:str(cap)},1)[key],cap)
            for bad in (-1,cap+1):
                with self.subTest(key=key,bad=bad),self.assertRaises(upstream276.Upstream276Refusal):
                    upstream276.typed({key:str(bad)},1)
        with self.assertRaisesRegex(upstream276.Upstream276Refusal,'finite'):
            upstream276.typed({'old':'1e999'},1)

    def test_sequence_unknown_extra_fields_and_duplicate_rows_are_refused(self):
        text=source_log(fixture.continuing())
        needle='SPOT_UPSTREAM276_V1 seq=2 '
        for bad in (text.replace(needle,'SPOT_UPSTREAM276_V1 seq=3 ',1),
                    text.replace(needle,needle+'unknown=1 ',1)):
            with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(bad)
        line=next(l for l in text.splitlines(keepends=True) if l.startswith(needle))
        with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(text.replace(line,line+line,1))

    def test_only_actual_prefix_can_be_reported_as_partial(self):
        text=source_log(fixture.continuing());cut=text.index('SPOT_UPSTREAM276_V1 seq=2 ')
        for tail in ('SPOT_UPSTREAM276_V1 seq=2 event=STATE it=1 jt=1 ig=277 old=NaN',
                     'SPOT_UPSTREAM276_V1 seq=3 event=STA', 'SPOT_UPSTREAM276_V1 seq=2 event=FAKE'):
            with self.assertRaises(upstream276.Upstream276Refusal):upstream276.parse(text[:cut]+tail)
        report=upstream276.parse(text[:cut]+'SPOT_UPSTREAM276_V1 seq=2 event=STA')
        self.assertEqual(report['completed_upstream276_blocks'],0)
        self.assertFalse(report['scientific_readback_granted'])


class DelegationTests(NoExecution):
    def test_small_fixture_matches_original_previous_bytes(self):
        events = fixture.continuing(2)
        self.assertEqual(base_log(events), previous_fixture.source_log(events))
        proof = predecessor_tools()[2]
        self.assertEqual(proof['transformed_fixture_layers'], 13)
        self.assertEqual(proof['reader_derivation']['transformed_layers'], 14)
        self.assertTrue(all(item['reverse_ast_exact'] for item in proof['layers']))
        self.assertTrue(all(item['reverse_ast_exact'] for item in proof['reader_derivation']['layers']))

    def test_default_and_explicit_predecessor_preserve_all_report_values(self):
        text = source_log(fixture.continuing(2))
        expected = upstream276.parse(text)
        actual = upstream276.parse(text, predecessor_parse=predecessor_tools()[1])
        self.assertEqual(actual, expected)
        self.assertEqual(actual['event_count'], 46)
        self.assertEqual(actual['schema'], 'A1B2A3_AXIAL_UPSTREAM276_READBACK_V1')

    def test_explicit_predecessor_receives_all_old_lines_in_original_positions(self):
        text = source_log(fixture.continuing(2))
        received = []
        parse = predecessor_tools()[1]
        def observe(value):
            received.append(value)
            return parse(value)
        report = upstream276.parse(text, predecessor_parse=observe)
        expected = '\n'.join('' if line.startswith('SPOT_UPSTREAM276_') else line
                             for line in text.split('\n'))
        self.assertEqual(received, [expected])
        self.assertEqual(report['upstream279_diagnostic'], parse(expected))

    def test_old_semantic_refusal_propagates_through_both_entry_paths(self):
        text = source_log(fixture.continuing(2))
        bad = text.replace('SPOT_UPSTREAM279_V1 seq=2 ',
                           'SPOT_UPSTREAM279_V1 seq=3 ', 1)
        for predecessor in (None, predecessor_tools()[1]):
            with self.subTest(explicit=predecessor is not None):
                with self.assertRaises(upstream276.upstream279.Upstream279Refusal):
                    upstream276.parse(bad, predecessor_parse=predecessor)

    def test_explicit_predecessor_cannot_grant_science_or_replace_original_globals(self):
        modules = [sys.modules['a1b2a3_axial_' + name + '_readback']
                   for name in reader_liveness.CHAIN]
        snapshots = [(module, dict(module.__dict__)) for module in modules]
        report = upstream276.parse(source_log(complete()), predecessor_parse=predecessor_tools()[1])
        self.assertFalse(report['scientific_readback_granted'])
        for module, before in snapshots:
            self.assertEqual(set(module.__dict__), set(before), module.__name__)
            self.assertTrue(all(module.__dict__[key] is value for key, value in before.items()), module.__name__)

    def test_noncallable_explicit_predecessor_is_rejected(self):
        with self.assertRaisesRegex(upstream276.Upstream276Refusal, 'must be callable'):
            upstream276.parse('', predecessor_parse=False)


if __name__ == '__main__':
    unittest.main()
