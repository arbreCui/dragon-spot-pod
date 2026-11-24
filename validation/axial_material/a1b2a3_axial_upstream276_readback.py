#!/usr/bin/env python3
"""Read the sixteenth upstream/feedback stream without scientific acceptance.

The original fifteen streams are delegated unchanged. Feedback is a labelled
subset of the 367-group external source, never an additional source term.
"""
from __future__ import annotations
import math
import re
import a1b2a3_axial_upstream279_readback as upstream279
donorflow = upstream279.donorflow

SCHEMA = 'A1B2A3_AXIAL_UPSTREAM276_READBACK_V1'
MAX_BYTES, MAX_LINE_BYTES, MAX_LINES = 32*2**20, 4096, 100000
MAX_EVENTS, MAX_STREAM_BYTES = 4096, 4*2**20
GROUPS, RECIPIENTS = (274,275,276), (277,278,279)
FEEDBACK_TARGETS, FEEDBACK_DONORS = GROUPS+RECIPIENTS, (280,281)
HEAD, GHEAD = donorflow.HEAD, donorflow.GHEAD
NETWORK_FIELDS = tuple('j'+str(j)+'_'+k for j in (1,2) for k in
    ('g','xs','oldflux','newflux','old','next','k','mold','mnext','old_k_error','new_k_error'))
FIELDS = {
 'BEGIN':HEAD+('igbeg','nreg','nunk','ngrp','nfloor','nreg2d','insb','lscal','source_slot','pre_sweep','post_accel',
    'active_count','has_previous','recipient_active_count','feedback_active_count','external_groups','sampling','previous_printed_it',
    'previous_printed_jt','printed_consecutive','skipped_first','skipped_last'),
 'STATE':donorflow.FIELDS['STATE'],
 'NETWORK':GHEAD+NETWORK_FIELDS,
 'EXTERNAL':donorflow.FIELDS['EXTERNAL'],
 'FEED':GHEAD+('ir','index','floor')+donorflow.NETWORK_FIELDS,
 'FEEDBACK':GHEAD+('ir','index','floor')+tuple('j'+str(j)+'_'+k for j in (1,2) for k in
    ('g','xs','oldflux','newflux','old','next','k','mold','mnext','old_k_error','new_k_error')),
 'FEEDBACK_FROZEN':GHEAD+('ir','index','floor','active','source_built'),
 'FROZEN':donorflow.FIELDS['FROZEN'],
 'FEED_FROZEN':GHEAD+('ir','index','floor','active','source_built'),
 'END':HEAD+('groups','feed_groups','feedback_groups','active_count','recipient_active_count','feedback_active_count','coefficient_unchanged','capture_ok','old_matches_previous_new','elapsed'),
 'TRACE_LIMIT':HEAD+('reason',),
 'ERROR':HEAD+('code',),
}
TEXT_FIELDS={'event','space','sampling','reason'}
INT_FIELDS=donorflow.INT_FIELDS|{'feedback_active_count','feedback_groups','recipient_active_count','external_groups','previous_printed_it','previous_printed_jt',
    'printed_consecutive','skipped_first','skipped_last','feed_groups'}
REAL_FIELDS={k for fields in FIELDS.values() for k in fields}-TEXT_FIELDS-INT_FIELDS
TOKENS={k:donorflow.source.grouped.residual.REAL if k in REAL_FIELDS else r'[A-Z_0-9]+' if k in TEXT_FIELDS
    else donorflow.source.grouped.residual.INTEGER for fields in FIELDS.values() for k in fields}
PATTERNS={event:re.compile('^SPOT_UPSTREAM276_V1 '+' '.join(k+r'=[ ]*('+(event if k=='event' else TOKENS[k])+')' for k in fields)+'$')
    for event,fields in FIELDS.items()}
log_size,read_log=donorflow.log_size,donorflow.read_log

class Upstream276Refusal(ValueError): pass

def need(value,message):
    if not value:raise Upstream276Refusal(message)

def sampled(jt):return jt<=64 or jt%16 in (0,1)

def typed(values,line):
    row={k:v if k in TEXT_FIELDS else float(v) if k in REAL_FIELDS else int(v) for k,v in values.items()}
    row['line']=line
    for key in REAL_FIELDS & row.keys():need(math.isfinite(row[key]),'finite signed upstream276 field: '+key)
    caps=dict(seq=MAX_EVENTS,it=500,jt=740,ig=370,igbeg=371,nreg=384,nunk=1800,ngrp=370,nfloor=48,nreg2d=8,
        insb=1,lscal=1,source_slot=7,pre_sweep=1,post_accel=1,active_count=3,recipient_active_count=3,feedback_active_count=6,feedback_groups=6,has_previous=1,
        external_groups=367,previous_printed_it=500,previous_printed_jt=740,printed_consecutive=1,
        skipped_first=740,skipped_last=740,ir=384,index=1800,floor=48,active=1,source_built=1,groups=3,feed_groups=3,
        coefficient_unchanged=1,capture_ok=1,old_matches_previous_new=1,code=99)
    caps.update({k:370 for k in INT_FIELDS if k.endswith('_g')})
    for key,cap in caps.items():
        if key in row:need(0<=row[key]<=cap,'upstream276 integer range: '+key)
    if 'space' in row:need(row['space'] in ('RAW','MODAL'),'upstream276 coordinate')
    if 'elapsed' in row:need(row['elapsed']>=0,'nonnegative upstream276 clock')
    return row

def cut_prefix(line,event):
    head='SPOT_UPSTREAM276_V1 '
    if head.startswith(line):return {}
    if not line.startswith(head):return None
    rest,values=line[len(head):],{}
    for i,key in enumerate(FIELDS[event]):
        label=key+'='
        if label.startswith(rest):return values
        if not rest.startswith(label):return None
        rest=rest[len(label):].lstrip(' ')
        if not rest:return values
        token,sep,after=rest.partition(' ')
        choices=(event,) if key=='event' else ('RAW','MODAL') if key=='space' else ('DENSE64_PAIR16',) if key=='sampling' else ('EVENT_CAP','BYTE_CAP') if key=='reason' else None
        if choices and token not in choices:return values if not sep and any(x.startswith(token) for x in choices) else None
        if re.fullmatch(TOKENS[key],token):
            values[key]=token
            if not sep:return values
            if i==len(FIELDS[event])-1:return None
            rest=after
        elif not sep and key in REAL_FIELDS:
            if re.fullmatch(r'[+-]?',token) or re.fullmatch(r'[+-]?[0-9](?:\.[0-9]{0,16})?',token):return values
            if re.fullmatch(r'[+-]?[0-9]\.[0-9]{16}E(?:[+-][0-9]{0,2})?',token):return values
            return None
        else:return None
    return values

def parse(text, *, predecessor_parse=None):
    need(type(text) is str,'upstream276 log must be text')
    try:size=len(text.encode('utf-8',errors='strict'))
    except UnicodeError as exc:raise Upstream276Refusal('invalid upstream276 encoding') from exc
    need(size<=MAX_BYTES,'upstream276 total log byte limit')
    lines=text.split('\n');need(len(lines)<=MAX_LINES,'upstream276 total line limit')
    rows,base_lines,cut,stream_bytes=[],[],None,0
    for i,raw in enumerate(lines):
        nbytes=len(raw.encode('utf-8'));need(nbytes<=MAX_LINE_BYTES,'upstream276 line byte limit')
        line=raw.rstrip('\r').lstrip(' \t')
        partial_head=i==len(lines)-1 and not text.endswith('\n') and bool(line) and 'SPOT_UPSTREAM276_V1 '.startswith(line)
        if not line.startswith('SPOT_UPSTREAM276_') and not partial_head:base_lines.append(raw);continue
        stream_bytes+=nbytes+int(i<len(lines)-1);need(stream_bytes<=MAX_STREAM_BYTES,'upstream276 stream byte limit')
        base_lines.append('')
        if i==len(lines)-1 and not text.endswith('\n'):
            choices=[cut_prefix(line,e) for e in FIELDS];choices=[x for x in choices if x is not None]
            need(choices,'malformed cut upstream276 record');visible=typed(max(choices,key=len),i+1)
            need('seq' not in visible or visible['seq']==len(rows)+1,'cut upstream276 sequence')
            cut=dict(line=i+1,text=line,visible_fields=visible,completed_event=False);continue
        matches=[(e,p.fullmatch(line)) for e,p in PATTERNS.items()];matches=[(e,m) for e,m in matches if m]
        need(len(matches)==1,'malformed upstream276 record line '+str(i+1))
        event,match=matches[0];row=typed(dict(zip(FIELDS[event],match.groups())),i+1)
        need(row['seq']==len(rows)+1,'continuous upstream276 sequence');rows.append(row)
    # Host callers may supply a source-pinned lifetime-only derivation.
    # The default continues to delegate to the unchanged original reader.
    chosen_predecessor = upstream279.parse if predecessor_parse is None else predecessor_parse
    need(callable(chosen_predecessor), 'explicit predecessor parser must be callable')
    input_holder = ['\n'.join(base_lines)]
    del text, lines, base_lines
    base = chosen_predecessor(input_holder.pop())
    del input_holder
    fourteenth=base['upstream282_diagnostic'];thirteenth=fourteenth['upstream285_diagnostic'];twelfth=thirteenth['upstream288_diagnostic'];eleventh=twelfth['upstream291_diagnostic'];tenth=eleventh['upstream294_diagnostic'];ninth=tenth['upstream297_diagnostic'];eighth=ninth['upstream300_diagnostic'];seventh=eighth['upstream303_diagnostic'];sixth=seventh['upstream306_diagnostic'];fifth=sixth['upstream_diagnostic'];fourth=fifth['donorflow_diagnostic'];source=fourth['sourceterm_diagnostic'];grouped=source['grouped_diagnostic'];phases=grouped['residual_diagnostic']['events']
    begins={(p['it'],p['jt']):p for p in phases if p['event']=='CHECK_BEGIN'}
    checks={(p['it'],p['jt']):p for p in phases if p['event']=='INNER_CHECK'}
    phase_cap=next((p for p in phases if p['event']=='TRACE_LIMIT'),None)
    prior_blocks={(b['begin']['it'],b['begin']['jt']):b for b in base['upstream279_blocks']}
    prior_cap=next((r for r in base['upstream279_events'] if r['event']=='TRACE_LIMIT'),None)
    donor_blocks={(b['begin']['it'],b['begin']['jt']):b for b in fourteenth['upstream282_blocks']}
    group_blocks={(b['begin']['it'],b['begin']['jt']):b for b in grouped['grouped_blocks']}
    active=None;blocks=[];limited=False;last_clock=0.;coefficients={};cross=[];gaps=[]
    for row in rows:
        need(not limited,'upstream276 after trace limit');event=row['event'];key=(row['it'],row['jt']);phase=begins.get(key)
        need(phase is not None and phase['line']<row['line'] or phase_cap is not None and phase_cap['line']<row['line'],
            'upstream276 requires actual check phase or observed phase cap')
        if phase:need(not any(phase['line']<p['line']<row['line'] for p in phases),'upstream276 before next original event')
        if event=='TRACE_LIMIT':
            need(row['reason'] in ('EVENT_CAP','BYTE_CAP'),'explicit upstream276 cap reason')
            need(row['reason']!='EVENT_CAP' or row['seq']==MAX_EVENTS,'event cap uses final slot')
            limited=True;continue
        need(row['seq']<MAX_EVENTS,'last upstream276 event reserved');need(event!='ERROR','native upstream276 capture error')
        if event=='BEGIN':
            need(active is None,'nested upstream276 block')
            need(tuple(row[k] for k in ('nreg','nunk','ngrp','nfloor','nreg2d','insb','lscal','source_slot','pre_sweep','post_accel'))==
                (384,1800,370,48,8,1,0,7,1,1),'exact upstream276 dimensions and vector old-inner capture')
            need(1<=row['igbeg']<=371 and row['active_count']==sum(g>=row['igbeg'] for g in GROUPS) and
                row['recipient_active_count']==sum(g>=row['igbeg'] for g in RECIPIENTS) and
                row['feedback_active_count']==sum(g>=row['igbeg'] for g in FEEDBACK_TARGETS),'exact upstream276 active ranges')
            need(row['external_groups']==367 and row['sampling']=='DENSE64_PAIR16' and sampled(row['jt']),'exact upstream276 sampling and external scope')
            need(phase is None or phase['igdeb']==row['igbeg'],'upstream276 active range and phase agree')
            need(row['has_previous']==int(row['jt']>1),'honest private actual predecessor witness')
            previous=blocks[-1] if blocks else None
            pk=tuple(previous['begin'][k] for k in ('it','jt')) if previous else (0,0)
            need((row['previous_printed_it'],row['previous_printed_jt'])==pk,'actual previous printed identity')
            consecutive=pk[0]==key[0] and pk[1]+1==key[1]
            need(row['printed_consecutive']==int(consecutive),'printed adjacency is explicit')
            skipped=(pk[1]+1,key[1]-1) if pk[0]==key[0] and key[1]>pk[1]+1 else (0,0)
            need((row['skipped_first'],row['skipped_last'])==skipped,'exact unprinted interval')
            if previous:
                if pk[0]==key[0]:
                    scheduled=[j for j in range(pk[1]+1,741) if sampled(j)]
                    need(scheduled and key[1]==scheduled[0],'next scheduled upstream276 iteration')
                else:need(key==(pk[0]+1,1),'next observed outer begins at first inner')
            else:need(key==(1,1),'upstream276 starts first inner')
            if skipped!=(0,0):gaps.append(dict(outer=key[0],first=skipped[0],last=skipped[1],unobserved=True))
            prior=prior_blocks.get(key)
            need(prior is not None and prior['end']['line']<row['line'] or prior_cap is not None and prior_cap['line']<row['line'],
                'upstream276 follows fifteenth stream block or its explicit cap')
            sequence=[]
            for g in GROUPS:sequence.extend([(g,'STATE',None),(g,'NETWORK',None),(g,'EXTERNAL','RAW'),(g,'EXTERNAL','MODAL')]
                if g>=row['igbeg'] else [(g,'FROZEN',None)])
            sequence.extend((g,'FEED' if g>=row['igbeg'] else 'FEED_FROZEN',None) for g in RECIPIENTS)
            sequence.extend((g,'FEEDBACK' if g>=row['igbeg'] else 'FEEDBACK_FROZEN',None) for g in FEEDBACK_TARGETS)
            active=dict(begin=row,rows=[],sequence=sequence,arithmetic_checks=[],phase_begin=phase)
        elif event=='END':
            need(active is not None and key==tuple(active['begin'][k] for k in ('it','jt')),'matching upstream276 END')
            need(len(active['rows'])==len(active['sequence']) and row['groups']==row['feed_groups']==3 and row['feedback_groups']==6 and
                row['active_count']==active['begin']['active_count'] and row['recipient_active_count']==active['begin']['recipient_active_count'] and row['feedback_active_count']==active['begin']['feedback_active_count'] and
                row['coefficient_unchanged']==row['capture_ok']==row['old_matches_previous_new']==1,'complete unchanged upstream276 capture')
            need(row['elapsed']>=max(last_clock,phase['elapsed'] if phase else 0.),'upstream276 clock order')
            finish_block(active,prior_blocks.get(key),donor_blocks.get(key),group_blocks.get(key),coefficients,blocks[-1] if blocks else None,cross)
            active['end']=row;blocks.append(active);active=None;last_clock=row['elapsed']
        else:
            need(active is not None and len(active['rows'])<len(active['sequence']),'upstream276 row within block')
            need(key==tuple(active['begin'][k] for k in ('it','jt')) and
                (row['ig'],event,row.get('space'))==active['sequence'][len(active['rows'])],'exact upstream276 group/phase/space order')
            if event in ('STATE','FROZEN','FEED','FEED_FROZEN','FEEDBACK','FEEDBACK_FROZEN'):need((row['ir'],row['index'],row['floor'])==(58,172,10),'fixed upstream276 coordinate')
            if event=='STATE':need(row['old_fit_error']>=0 and row['new_fit_error']>=0 and row['h']>0,'fit error and width')
            if event in ('FROZEN','FEED_FROZEN','FEEDBACK_FROZEN'):need(row['active']==row['source_built']==0,'inactive upstream276 object has no source')
            if event=='FROZEN':need(row['old']==row['new'],'inactive upstream276 flux frozen')
            active['rows'].append(row)
    for key,check in checks.items():
        if not sampled(key[1]):continue
        block=next((b for b in blocks if tuple(b['begin'][k] for k in ('it','jt'))==key),None)
        need(block is not None or limited and rows[-1]['line']<check['line'],'sampled completed inner lacks upstream276 block')
        if block:
            need(block['end']['line']<check['line'] and block['end']['elapsed']<=check['elapsed'],'upstream276 before inner check');block['inner_check']=check
    for block in blocks:
        if 'inner_check' not in block:
            need(phase_cap is not None or not any(p['line']>block['end']['line'] for p in phases),'unmatched upstream276 block before later phase')
            block['phase_check_unavailable']=True
    if active is not None:need(limited or not any(p['line']>active['begin']['line'] for p in phases),'incomplete upstream276 block before later phase')
    need(not limited or cut is None,'cut after upstream276 cap')
    returned=base['status']=='OBSERVED_SOLVER_RETURN' and not limited and cut is None and active is None and all('inner_check' in b for b in blocks)
    return dict(schema=SCHEMA,status='OBSERVED_SOLVER_RETURN' if returned else 'OBSERVED_PARTIAL_UPSTREAM276' if phases or rows else 'NO_UPSTREAM276_MARKERS',
        diagnostic_only=True,scientific_readback_granted=False,physics_qualified=False,causal_explanation_proven=False,
        equation_residual_qualified=False,neutron_balance_qualified=False,event_count=len(rows),upstream276_events=rows,upstream276_blocks=blocks,
        completed_upstream276_blocks=sum('inner_check' in b for b in blocks),last_upstream276_block=blocks[-1] if blocks else None,
        incomplete_upstream276_block=active,upstream276_trace_limit_observed=limited,truncated_final_record=cut,
        consecutive_printed_inner_checks=cross,unobserved_intervals=gaps,upstream279_diagnostic=base,
        feedback_scope='Explicit feedback edges are already contained in external sources; never add them a second time.',
        sampling='All first 64 inners, then JT mod 16 in {0,1}. Private capture is not an independently visible unprinted trace.',
        prediction_scope='Only adjacent printed captures independently confirm next-to-actual contributions. No propagation across an unprinted interval is inferred.',
        causal_scope='Selected upstream276 and downstream coordinates do not establish the complete iteration operator, physical cause, convergence time or neutron balance.',
        limits=dict(log_bytes=MAX_BYTES,line_bytes=MAX_LINE_BYTES,lines=MAX_LINES,upstream276_events=MAX_EVENTS,upstream276_stream_bytes=MAX_STREAM_BYTES),
        observed_upstream276_stream_bytes=stream_bytes)

def finish_block(block,prior_block,donor_block,group_block,coefficients,previous,cross):
    begin=block['begin'];key=tuple(begin[k] for k in ('it','jt'))
    states={r['ig']:r for r in block['rows'] if r['event'] in ('STATE','FROZEN')}
    networks={r['ig']:r for r in block['rows'] if r['event']=='NETWORK'}
    feeds={r['ig']:r for r in block['rows'] if r['event']=='FEED'}
    feedback={r['ig']:r for r in block['rows'] if r['event']=='FEEDBACK'}
    donor_states={r['ig']:r for r in donor_block['rows'] if r['event'] in ('STATE','FROZEN')} if donor_block else {}
    externals={(r['ig'],r['space']):r for r in block['rows'] if r['event']=='EXTERNAL'}
    prior_states={r['ig']:r for r in prior_block['rows'] if r['event'] in ('STATE','FROZEN')} if prior_block else {}
    prior_external={(r['ig'],r['space']):r for r in prior_block['rows'] if r['event']=='EXTERNAL'} if prior_block else {}
    proofs=block['arithmetic_checks']
    def identity(observed,expected,operands,label):
        try:proofs.append(donorflow.arithmetic(observed,expected,operands,label))
        except donorflow.DonorflowRefusal as exc:raise Upstream276Refusal(str(exc)) from exc
    def compare(observed,recomposed,label):
        proofs.append(dict(label=label,observed=observed,recomposed=recomposed,difference=observed-recomposed,
            comparison_only=True,scientific_tolerance=False,scope='Independent signed reduction; no missing-addend roundoff or physical bound claimed.'))
    feedback_matches=[]
    for g,net in feedback.items():
        for j,d in enumerate(FEEDBACK_DONORS,1):
            pref='j'+str(j)+'_';need(net[pref+'g']==d,'exact feedback donor order')
            need(d in donor_states,'feedback requires actual fourteenth-stream donor capture')
            state=donor_states[d];sigma=net[pref+'xs']
            need(donorflow.float32(sigma),'feedback macroscopic XS REAL32')
            need(net[pref+'oldflux']==state['old'] and net[pref+'newflux']==state['new'],
                'feedback shares actual fourteenth-stream old and new flux')
            for output,flux in [('old','oldflux'),('next','newflux')]:
                need(net[pref+output]==sigma*net[pref+flux],'exact feedback raw XS product')
            for tag,modal in [('old','modal_old'),('new','modal_new')]:
                need(modal in state,'active feedback donor has actual modal witness')
                actual=net[pref+('mold' if tag=='old' else 'mnext')];product=net[pref+'k']*state[modal]
                identity(net[pref+tag+'_k_error'],actual-product,(actual,product),'feedback modal K fit difference')
            ck=(g,d,'feedback');value=(sigma,net[pref+'k'])
            need(ck not in coefficients or coefficients[ck]==value,'feedback coefficients changed');coefficients[ck]=value
            for space in ('RAW','MODAL'):
                ext=(externals if g in GROUPS else prior_external).get((g,space))
                if ext is None:continue
                for rank in (1,2,3):
                    p='top'+str(rank)+'_'
                    if ext[p+'g']!=d:continue
                    need(ext[p+'raw_xs']==sigma and ext[p+'raw_old']==state['old'] and ext[p+'raw_new']==state['new'],
                        'feedback has same external source input')
                    need(ext[p+'old']==net[pref+('old' if space=='RAW' else 'mold')] and
                        ext[p+'next']==net[pref+('next' if space=='RAW' else 'mnext')],
                        'feedback is an already included external contribution')
                    feedback_matches.append(dict(recipient=g,donor=d,space=space,already_in_external=True))
    block['feedback_external_top_witnesses']=feedback_matches
    for g,net in [*networks.items(),*feeds.items()]:
        donors=[d for d in GROUPS if d!=g] if g in GROUPS else GROUPS
        for j,d in enumerate(donors,1):
            pref='j'+str(j)+'_';need(net[pref+'g']==d,'exact upstream276 donor order')
            sigma=net[pref+'xs'];need(donorflow.float32(sigma),'upstream276 macroscopic XS REAL32')
            need(net[pref+'oldflux']==states[d]['old'] and net[pref+'newflux']==states[d]['new'],'actual upstream276 flux shared across edges')
            for output,flux in [('old','oldflux'),('next','newflux')]:need(net[pref+output]==sigma*net[pref+flux],'exact upstream276 raw XS product')
            for tag,modal in [('old','modal_old'),('new','modal_new')]:
                if modal in states[d]:
                    actual=net[pref+('mold' if tag=='old' else 'mnext')];product=net[pref+'k']*states[d][modal]
                    identity(net[pref+tag+'_k_error'],actual-product,(actual,product),'modal K fit difference')
            ck=(g,d);value=(sigma,net[pref+'k'])
            need(ck not in coefficients or coefficients[ck]==value,'upstream276 coefficients changed');coefficients[ck]=value
            if g in RECIPIENTS:
                for space in ('RAW','MODAL'):
                    ext=prior_external.get((g,space))
                    if ext:
                        for rank in (1,2,3):
                            p='top'+str(rank)+'_'
                            if ext[p+'g']==d:
                                need(ext[p+'raw_xs']==sigma and ext[p+'raw_old']==states[d]['old'] and ext[p+'raw_new']==states[d]['new'],
                                    'same downstream source input as fifteenth stream')
                                need(ext[p+'old']==net[pref+('old' if space=='RAW' else 'mold')] and
                                    ext[p+'next']==net[pref+('next' if space=='RAW' else 'mnext')],'same actual downstream contribution as fifteenth stream')
    for g,state in states.items():
        if state['event']=='FROZEN':continue
        net=networks[g];fixed=tuple(state[k] for k in ('mass','total','scat1','scat2','scat3','radial_coefficient','h'))
        ck=(g,'operator');need(ck not in coefficients or coefficients[ck]==fixed,'upstream276 operator changed');coefficients[ck]=fixed
        for prefix in ('','m_'):
            terms=[state[prefix+k] for k in ('fixed','self_adjust','intergroup','sigs')]
            identity(state[prefix+'door'],sum(terms[:2])+terms[2]+terms[3],(*terms,state[prefix+'door']),'source components')
            components=[net['j'+str(j)+('_old' if not prefix else '_mold')] for j in (1,2)]
            identity(state[prefix+'network_old'],components[0]+components[1],components,'upstream276 network source sum')
            compare(state[prefix+'intergroup'],state[prefix+'network_old']+state[prefix+'outside_old'],'upstream276 network plus outside source')
        terms=[state[k] for k in ('streaming','collision','self_scatter','radial','rhs')]
        identity(state['closure'],(((terms[0]+terms[1])-terms[2])+terms[3])-terms[4],terms,'upstream276 modal equation arithmetic')
        for space in ('RAW','MODAL'):
            ext=externals[g,space];prefix='' if space=='RAW' else 'm_'
            identity(ext['old_total'],state[prefix+'outside_old'],(ext['old_total'],state[prefix+'outside_old']),'same upstream276 outside coordinate')
            for time in ('old','next'):compare(ext[time+'_total'],ext['lower_'+time]+ext['higher_'+time],'upstream276 outside direction sum')
            identity(ext['delta'],ext['next_total']-ext['old_total'],(ext['next_total'],ext['old_total']),'upstream276 outside change')
            ids=[];order=[]
            for j in (1,2,3):
                p='top'+str(j)+'_';d=ext[p+'g'];ids.append(d)
                need(d not in GROUPS and 1<=d<=370,'outside upstream276 network')
                identity(ext[p+'delta'],ext[p+'next']-ext[p+'old'],(ext[p+'next'],ext[p+'old']),'upstream276 top change')
                order.append((-abs(ext[p+'delta']),d));need(donorflow.float32(ext[p+'raw_xs']),'upstream276 external XS REAL32')
                if space=='RAW':
                    for output,flux in [('old','raw_old'),('next','raw_new')]:need(ext[p+output]==ext[p+'raw_xs']*ext[p+flux],'exact upstream276 external raw product')
                shared=prior_states.get(d,donor_states.get(d))
                if shared:need(ext[p+'raw_old']==shared['old'] and ext[p+'raw_new']==shared['new'],'shared earlier-stream donor point')
                ck=(g,d,'external_xs');need(ck not in coefficients or coefficients[ck]==ext[p+'raw_xs'],'upstream276 outside XS changed');coefficients[ck]=ext[p+'raw_xs']
            need(len(set(ids))==3 and order==sorted(order),'distinct upstream276 outside donors ranked by absolute change')
        witness=next((r for r in group_block['rows'] if r['ig']==g),None) if group_block else None
        if witness:
            need(abs(state['old']-state['new'])<=witness['numer'] and abs(state['new'])<=witness['denom'],'upstream276 point bounded by actual group maxima')
            if witness['diff_region']==58:need(state['old']==witness['old'] and state['new']==witness['new'],'upstream276 difference witness')
            if witness['den_region']==58:need(state['new']==witness['den_new'],'upstream276 denominator witness')
    if begin['printed_consecutive']:
        prior_states={r['ig']:r for r in previous['rows'] if r['event'] in ('STATE','FROZEN')}
        for g,state in states.items():need(state['old']==prior_states[g]['new'],'adjacent printed actual old equals previous new')
        pn={(r['ig'],r['event']):r for r in previous['rows'] if r['event'] in ('NETWORK','FEED','FEEDBACK')}
        confirmed=[]
        for g,net in [*networks.items(),*feeds.items()]:
            old=pn.get((g,net['event']))
            if old is None:continue
            for j in range(1,3 if g in GROUPS else 4):
                p='j'+str(j)+'_';need(net[p+'old']==old[p+'next'] and net[p+'mold']==old[p+'mnext'],'upstream276 predicted contribution equals next actual')
            confirmed.append(g)
        confirmed_feedback=[]
        for g,net in feedback.items():
            old=pn.get((g,'FEEDBACK'))
            if old is None:continue
            for j in range(1,len(FEEDBACK_DONORS)+1):
                p='j'+str(j)+'_'
                need(net[p+'old']==old[p+'next'] and net[p+'mold']==old[p+'mnext'],
                    'feedback predicted contribution equals next actual')
            confirmed_feedback.append(g)
        pe={(r['ig'],r['space']):r for r in previous['rows'] if r['event']=='EXTERNAL'}
        for k,ext in externals.items():
            if k in pe:need(ext['old_total']==pe[k]['next_total'] and ext['lower_old']==pe[k]['lower_next'] and
                ext['higher_old']==pe[k]['higher_next'],'upstream276 predicted outside equals next actual')
        cross.append(dict(outer=key[0],previous_inner=key[1]-1,inner=key[1],old_flux_matches_previous_new=True,
            confirmed_next_contribution_groups=confirmed,confirmed_next_feedback_targets=confirmed_feedback,
            scope='Adjacent printed iterations only; feedback is not added to the external source again.'))
