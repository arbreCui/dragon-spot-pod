#!/usr/bin/env python3
"""Read bounded old-inner donor products; never qualify scientific convergence."""
from __future__ import annotations
import math
import re
import struct
import a1b2a3_axial_sourceterm_readback as source

SCHEMA = 'A1B2A3_AXIAL_DONORFLOW_READBACK_V1'
MAX_BYTES, MAX_LINE_BYTES, MAX_LINES, MAX_EVENTS = 32*2**20, 4096, 100000, 16384
GROUPS = (310,311,312,313)
HEAD = ('seq','event','it','jt')
GHEAD = HEAD+('ig',)
NETWORK_FIELDS = tuple('j'+str(j)+'_'+k for j in (1,2,3) for k in
    ('g','xs','oldflux','newflux','old','next','k','mold','mnext','old_k_error','new_k_error'))
TOP_FIELDS = tuple('top'+str(j)+'_'+k for j in (1,2,3) for k in
    ('g','old','next','delta','raw_xs','raw_old','raw_new'))
FIELDS = {
 'BEGIN':HEAD+('igbeg','nreg','nunk','ngrp','nfloor','nreg2d','insb','lscal','source_slot','pre_sweep','post_accel','active_count','has_previous'),
 'STATE':GHEAD+('ir','index','floor','old','new','fixed','self_adjust','intergroup','sigs','door','network_old','outside_old','modal_old','modal_new','old_fit_error','new_fit_error','m_fixed','m_self_adjust','m_intergroup','m_sigs','m_door','m_network_old','m_outside_old','streaming','collision','self_scatter','radial','rhs','closure','mass','total','scat1','scat2','scat3','radial_coefficient','h'),
 'NETWORK':GHEAD+NETWORK_FIELDS,
 'EXTERNAL':GHEAD+('space','old_total','next_total','delta','lower_old','lower_next','higher_old','higher_next')+TOP_FIELDS,
 'FROZEN':GHEAD+('ir','index','floor','old','new','active','source_built'),
 'END':HEAD+('groups','active_count','coefficient_unchanged','capture_ok','old_matches_previous_new','elapsed'),
 'TRACE_LIMIT':HEAD,
 'ERROR':HEAD+('code',),
}
TEXT_FIELDS={'event','space'}
INT_FIELDS={'seq','it','jt','ig','igbeg','nreg','nunk','ngrp','nfloor','nreg2d','insb','lscal','source_slot','pre_sweep','post_accel',
 'active_count','has_previous','ir','index','floor','active','source_built','groups','coefficient_unchanged','capture_ok','old_matches_previous_new','code'}
INT_FIELDS.update('j'+str(j)+'_g' for j in (1,2,3))
INT_FIELDS.update('top'+str(j)+'_g' for j in (1,2,3))
REAL_FIELDS={k for fields in FIELDS.values() for k in fields}-TEXT_FIELDS-INT_FIELDS
TOKENS={k:source.grouped.residual.REAL if k in REAL_FIELDS else r'[A-Z_]+' if k in TEXT_FIELDS else source.grouped.residual.INTEGER
        for fields in FIELDS.values() for k in fields}
PATTERNS={event:re.compile('^SPOT_DONORFLOW_V1 '+' '.join(k+r'=[ ]*('+(event if k=='event' else TOKENS[k])+')' for k in fields)+'$')
          for event,fields in FIELDS.items()}
# The prior reader already enforces the same preallocation, O_NOFOLLOW, single-FD,
# current7 and UTF-8 bounds. Its source remains sealed and unchanged.
log_size,read_log=source.log_size,source.read_log

class DonorflowRefusal(ValueError): pass

def need(value,message):
    if not value: raise DonorflowRefusal(message)


def typed(values,line):
    row={k:v if k in TEXT_FIELDS else float(v) if k in REAL_FIELDS else int(v) for k,v in values.items()}
    row['line']=line
    for k in REAL_FIELDS & row.keys():need(math.isfinite(row[k]),'finite signed donor field: '+k)
    caps=dict(seq=MAX_EVENTS,it=500,jt=740,ig=370,igbeg=371,nreg=384,nunk=1800,ngrp=370,nfloor=48,nreg2d=8,
              insb=1,lscal=1,source_slot=7,pre_sweep=1,post_accel=1,active_count=4,has_previous=1,ir=384,index=1800,floor=48,
              active=1,source_built=1,groups=4,coefficient_unchanged=1,capture_ok=1,old_matches_previous_new=1,code=99)
    caps.update({k:370 for k in INT_FIELDS if k.endswith('_g')})
    for k,cap in caps.items():
        if k in row:need(0<=row[k]<=cap,'donor integer range: '+k)
    if 'space' in row:need(row['space'] in ('RAW','MODAL'),'donor coordinate')
    if 'elapsed' in row:need(row['elapsed']>=0,'nonnegative donor clock')
    return row


def cut_prefix(line,event):
    head='SPOT_DONORFLOW_V1 '
    if head.startswith(line):return {}
    if not line.startswith(head):return None
    rest,values=line[len(head):],{}
    for i,k in enumerate(FIELDS[event]):
        label=k+'='
        if label.startswith(rest):return values
        if not rest.startswith(label):return None
        rest=rest[len(label):].lstrip(' ')
        if not rest:return values
        token,sep,after=rest.partition(' ')
        choices=(event,) if k=='event' else ('RAW','MODAL') if k=='space' else None
        if choices and token not in choices:return values if not sep and any(x.startswith(token) for x in choices) else None
        if re.fullmatch(TOKENS[k],token):
            values[k]=token
            if not sep:return values
            if i==len(FIELDS[event])-1:return None
            rest=after
        elif not sep and k in REAL_FIELDS:
            if re.fullmatch(r'[+-]?',token) or re.fullmatch(r'[+-]?[0-9](?:\.[0-9]{0,16})?',token):return values
            if re.fullmatch(r'[+-]?[0-9]\.[0-9]{16}E(?:[+-][0-9]{0,2})?',token):return values
            return None
        else:return None
    return values


def arithmetic(observed,expected,operands,label):
    need(math.isfinite(expected),'finite recomputed '+label)
    allowance=8*math.fsum(math.ulp(v) for v in (*operands,observed,expected))
    delta=observed-expected
    need(math.isfinite(allowance) and math.isfinite(delta) and abs(delta)<=allowance,'donor arithmetic '+label)
    return dict(label=label,observed=observed,recomputed=expected,difference=delta,roundoff_allowance=allowance,scientific_tolerance=False)


def float32(value):
    try:return struct.unpack('f',struct.pack('f',value))[0]==value
    except (OverflowError,struct.error):return False


def parse(text):
    need(type(text) is str,'donor log must be text')
    try:size=len(text.encode('utf-8',errors='strict'))
    except UnicodeError as exc:raise DonorflowRefusal('invalid donor encoding') from exc
    need(size<=MAX_BYTES,'donor total log byte limit')
    lines=text.split('\n');need(len(lines)<=MAX_LINES,'donor total line limit')
    rows,base_lines,cut=[],[],None
    for i,raw in enumerate(lines):
        need(len(raw.encode('utf-8'))<=MAX_LINE_BYTES,'donor line byte limit')
        line=raw.rstrip('\r').lstrip(' \t')
        if not line.startswith('SPOT_DONORFLOW_'):base_lines.append(raw);continue
        base_lines.append('')
        if i==len(lines)-1 and not text.endswith('\n'):
            choices=[cut_prefix(line,e) for e in FIELDS];choices=[x for x in choices if x is not None]
            need(choices,'malformed cut donor record');visible=typed(max(choices,key=len),i+1)
            need('seq' not in visible or visible['seq']==len(rows)+1,'cut donor sequence')
            cut=dict(line=i+1,text=line,visible_fields=visible,completed_event=False);continue
        matches=[(e,p.fullmatch(line)) for e,p in PATTERNS.items()];matches=[(e,m) for e,m in matches if m]
        need(len(matches)==1,'malformed donor record line '+str(i+1))
        event,match=matches[0];row=typed(dict(zip(FIELDS[event],match.groups())),i+1)
        need(row['seq']==len(rows)+1,'continuous donor sequence');rows.append(row)
    base=source.parse('\n'.join(base_lines))
    phases=base['grouped_diagnostic']['residual_diagnostic']['events']
    begins={(p['it'],p['jt']):p for p in phases if p['event']=='CHECK_BEGIN'}
    checks={(p['it'],p['jt']):p for p in phases if p['event']=='INNER_CHECK'}
    phase_cap=next((p for p in phases if p['event']=='TRACE_LIMIT'),None)
    grouped_blocks={(b['begin']['it'],b['begin']['jt']):b for b in base['grouped_diagnostic']['grouped_blocks']}
    source_blocks={(b['begin']['it'],b['begin']['jt'],b['begin']['ig']):b for b in base['source_blocks']}
    active=None;blocks=[];limited=False;last_clock=0.;coefficients={};cross=[]
    for row in rows:
        need(not limited,'donor after trace limit');event=row['event'];key=(row['it'],row['jt']);phase=begins.get(key)
        need(phase is not None and phase['line']<row['line'] or phase_cap is not None and phase_cap['line']<row['line'],
             'donor requires actual check phase or observed phase cap')
        if phase:
            need(not any(p['line']>phase['line'] and p['line']<row['line'] for p in phases),'donor before next original event')
        if event=='TRACE_LIMIT':need(row['seq']==MAX_EVENTS,'last donor slot only');limited=True;continue
        need(row['seq']<MAX_EVENTS,'donor last slot reserved');need(event!='ERROR','native donor capture error '+str(row.get('code')))
        if event=='BEGIN':
            need(active is None,'nested donor block')
            need(tuple(row[k] for k in ('nreg','nunk','ngrp','nfloor','nreg2d','insb','lscal','source_slot','pre_sweep','post_accel'))==
                 (384,1800,370,48,8,1,0,7,1,1),'exact donor dimensions and vector old-inner capture')
            need(1<=row['igbeg']<=371 and row['active_count']==sum(g>=row['igbeg'] for g in GROUPS),'exact active donor groups')
            need(phase is None or phase['igdeb']==row['igbeg'],'donor active range and original phase agree')
            previous=blocks[-1] if blocks else None
            if previous:
                pk=tuple(previous['begin'][k] for k in ('it','jt'))
                need(key==(pk[0],pk[1]+1) or key==(pk[0]+1,1),'consecutive donor iterations')
            else:need(key==(1,1),'donor starts first inner')
            has_previous=previous is not None and previous['begin']['it']==row['it'] and previous['begin']['jt']+1==row['jt']
            need(row['has_previous']==int(has_previous),'honest same-outer predecessor')
            for b in base['source_blocks']:
                if tuple(b['begin'][k] for k in ('it','jt'))==key:need(b['end']['line']<row['line'],'donor follows source dump')
            sequence=[]
            for g in GROUPS:
                sequence.extend([(g,'STATE',None),(g,'NETWORK',None),(g,'EXTERNAL','RAW'),(g,'EXTERNAL','MODAL')]
                                if g>=row['igbeg'] else [(g,'FROZEN',None)])
            active=dict(begin=row,rows=[],sequence=sequence,arithmetic_checks=[],phase_begin=phase)
        elif event=='END':
            need(active is not None and key==tuple(active['begin'][k] for k in ('it','jt')),'matching donor END')
            need(len(active['rows'])==len(active['sequence']) and row['groups']==4 and row['active_count']==active['begin']['active_count'] and
                 row['coefficient_unchanged']==row['capture_ok']==row['old_matches_previous_new']==1,'complete unchanged donor capture')
            need(row['elapsed']>=max(last_clock,phase['elapsed'] if phase else 0.),'donor clock order')
            finish_block(active,source_blocks,grouped_blocks,coefficients,blocks[-1] if blocks else None,cross)
            active['end']=row;blocks.append(active);active=None;last_clock=row['elapsed']
        else:
            need(active is not None and len(active['rows'])<len(active['sequence']),'donor row within block')
            need(key==tuple(active['begin'][k] for k in ('it','jt')) and
                 (row['ig'],event,row.get('space'))==active['sequence'][len(active['rows'])],'exact donor group/phase/space order')
            if event in ('STATE','FROZEN'):
                need((row['ir'],row['index'],row['floor'])==(58,172,10),'fixed donor coordinate')
            if event=='STATE':need(row['old_fit_error']>=0 and row['new_fit_error']>=0 and row['h']>0,'fit error and width')
            if event=='FROZEN':need(row['active']==row['source_built']==0 and row['old']==row['new'],'inactive donor is frozen without source')
            active['rows'].append(row)
    for key,check in checks.items():
        block=next((b for b in blocks if tuple(b['begin'][k] for k in ('it','jt'))==key),None)
        need(block is not None or limited and rows[-1]['line']<check['line'],'completed inner lacks donor block')
        if block:
            need(block['end']['line']<check['line'] and block['end']['elapsed']<=check['elapsed'],'donor before inner check')
            block['inner_check']=check
    for b in blocks:
        if 'inner_check' not in b:
            need(phase_cap is not None or not any(p['line']>b['end']['line'] for p in phases),'unmatched donor block before later phase')
            b['phase_check_unavailable']=True
    if active is not None:need(limited or not any(p['line']>active['begin']['line'] for p in phases),'incomplete donor block before later phase')
    need(not limited or cut is None,'cut after donor cap')
    returned=base['status']=='OBSERVED_SOLVER_RETURN' and not limited and cut is None and active is None and all('inner_check' in b for b in blocks)
    return dict(schema=SCHEMA,status='OBSERVED_SOLVER_RETURN' if returned else 'OBSERVED_PARTIAL_DONORFLOW' if phases or rows else 'NO_DONORFLOW_MARKERS',
        diagnostic_only=True,scientific_readback_granted=False,physics_qualified=False,causal_explanation_proven=False,
        equation_residual_qualified=False,neutron_balance_qualified=False,event_count=len(rows),donorflow_events=rows,donorflow_blocks=blocks,
        completed_donorflow_blocks=sum('inner_check' in b for b in blocks),last_donorflow_block=blocks[-1] if blocks else None,
        incomplete_donorflow_block=active,donorflow_trace_limit_observed=limited,truncated_final_record=cut,
        consecutive_inner_checks=cross,sourceterm_diagnostic=base,
        quantity='Actual old-inner macroscopic P0 scattering products, four-group and external source splits, and post-acceleration donor flux.',
        prediction_scope='Next values hold the observed coefficients fixed; only a following captured iteration can confirm actual reuse. Fitted old modal values need not represent initial flux exactly.',
        causal_scope='Selected coordinate and four-group observations do not prove a complete causal explanation, spectral convergence rate, equation residual, or global neutron balance.',
        limits=dict(log_bytes=MAX_BYTES,line_bytes=MAX_LINE_BYTES,lines=MAX_LINES,donorflow_events=MAX_EVENTS))


def finish_block(block,source_blocks,grouped_blocks,coefficients,previous,cross):
    begin=block['begin'];key=tuple(begin[k] for k in ('it','jt'))
    states={r['ig']:r for r in block['rows'] if r['event'] in ('STATE','FROZEN')}
    networks={r['ig']:r for r in block['rows'] if r['event']=='NETWORK'}
    externals={(r['ig'],r['space']):r for r in block['rows'] if r['event']=='EXTERNAL'}
    proofs=block['arithmetic_checks']
    def identity(observed,expected,operands,label):proofs.append(arithmetic(observed,expected,operands,label))
    def compare(observed,recomposed,label):
        # Independent JG-ordered sums are regrouped here. Without all signed
        # addends no tight cancellation bound follows from delta-ranked top3.
        proofs.append(dict(label=label,observed=observed,recomposed=recomposed,difference=observed-recomposed,
            comparison_only=True,scientific_tolerance=False,scope='Different summation grouping; no unreported-addend roundoff claim.'))
    for g,state in states.items():
        if state['event']=='FROZEN':continue
        net=networks[g];donors=[x for x in GROUPS if x!=g]
        for j,d in enumerate(donors,1):
            pref='j'+str(j)+'_';need(net[pref+'g']==d,'exact four-group donor order')
            sigma=net[pref+'xs'];need(float32(sigma),'macroscopic XS promoted from REAL32')
            need(net[pref+'oldflux']==states[d]['old'] and net[pref+'newflux']==states[d]['new'],'actual donor flux agrees across recipient rows')
            for observed,flux in [('old','oldflux'),('next','newflux')]:
                need(net[pref+observed]==sigma*net[pref+flux],'exact single raw XS product')
                identity(net[pref+observed],sigma*net[pref+flux],(net[pref+observed],sigma*net[pref+flux]),'raw XS times flux')
            for tag,modal in [('old','modal_old'),('new','modal_new')]:
                if modal in states[d]:
                    actual=net[pref+('mold' if tag=='old' else 'mnext')];product=net[pref+'k']*states[d][modal]
                    identity(net[pref+tag+'_k_error'],actual-product,(actual,product),'modal K fit difference')
            coefficient=(sigma,net[pref+'k'])
            need((g,d) not in coefficients or coefficients[g,d]==coefficient,'network coefficients changed')
            coefficients[g,d]=coefficient
        fixed_coeff=tuple(state[k] for k in ('mass','total','scat1','scat2','scat3','radial_coefficient','h'))
        need((g,'operator') not in coefficients or coefficients[g,'operator']==fixed_coeff,'saved operator coefficients changed')
        coefficients[g,'operator']=fixed_coeff
        for prefix in ('','m_'):
            terms=[state[prefix+k] for k in ('fixed','self_adjust','intergroup','sigs')]
            identity(state[prefix+'door'],sum(terms[:2])+terms[2]+terms[3],(*terms,state[prefix+'door']),'source components')
            components=[net['j'+str(j)+('_old' if not prefix else '_mold')] for j in (1,2,3)]
            identity(state[prefix+'network_old'],sum(components),components,'network source sum')
            compare(state[prefix+'intergroup'],state[prefix+'network_old']+state[prefix+'outside_old'],'network plus outside source')
        terms=[state[k] for k in ('streaming','collision','self_scatter','radial','rhs')]
        identity(state['closure'],(((terms[0]+terms[1])-terms[2])+terms[3])-terms[4],terms,'modal equation arithmetic')
        for space in ('RAW','MODAL'):
            ext=externals[g,space];prefix='' if space=='RAW' else 'm_'
            identity(ext['old_total'],state[prefix+'outside_old'],(ext['old_total'],state[prefix+'outside_old']),'same outside coordinate')
            for time in ('old','next'):
                compare(ext[time+'_total'],ext['lower_'+time]+ext['higher_'+time],'outside direction sum')
            identity(ext['delta'],ext['next_total']-ext['old_total'],(ext['next_total'],ext['old_total']),'outside change')
            order=[];ids=[]
            for j in (1,2,3):
                pref='top'+str(j)+'_';donor=ext[pref+'g'];ids.append(donor)
                need(donor not in GROUPS and 1<=donor<=370,'external donor must be outside network')
                identity(ext[pref+'delta'],ext[pref+'next']-ext[pref+'old'],(ext[pref+'next'],ext[pref+'old']),'top donor change')
                order.append((-abs(ext[pref+'delta']),donor))
                need(float32(ext[pref+'raw_xs']),'external macroscopic XS REAL32')
                if space=='RAW':
                    for time in ('old','next'):
                        product=ext[pref+'raw_xs']*ext[pref+('raw_old' if time=='old' else 'raw_new')]
                        need(ext[pref+time]==product,'exact external raw XS product')
                        identity(ext[pref+time],product,(ext[pref+time],product),'external raw product')
                ck=(g,donor,'external_xs');need(ck not in coefficients or coefficients[ck]==ext[pref+'raw_xs'],'external XS changed');coefficients[ck]=ext[pref+'raw_xs']
            need(len(set(ids))==3 and order==sorted(order),'distinct outside donors ranked by absolute change')
        gb=grouped_blocks.get(key)
        witness=next((r for r in gb['rows'] if r['ig']==g),None) if gb else None
        if witness:
            need(abs(state['old']-state['new'])<=witness['numer'] and abs(state['new'])<=witness['denom'],
                 'fixed-point change and magnitude bounded by actual grouped maxima')
            if witness['diff_region']==58:need(state['old']==witness['old'] and state['new']==witness['new'],'actual grouped difference witness')
            if witness['den_region']==58:need(state['new']==witness['den_new'],'actual grouped denominator witness')
        sb=source_blocks.get((*key,g))
        if sb:
            raw=next(r for r in sb['rows'] if r['event']=='RAW' and r['loc']=='FIXED' and r['moment']==1)
            modal=next(r for r in sb['rows'] if r['event']=='PROJECT' and r['loc']=='FIXED' and r['moment']==1)
            balance=next(r for r in sb['rows'] if r['event']=='BALANCE' and r['loc']=='FIXED')
            need(all(state[k]==raw[k] for k in ('old','new','fixed','self_adjust','intergroup','sigs','door')),'same raw values as sealed source stream')
            need(state['m_door']==modal['actual'],'same actual source_m as sealed source stream')
            for field in ('fixed','self_adjust','intergroup','sigs'):
                compare(state['m_'+field],modal[field],'independent source component projection: '+field)
            need(all(state[k]==balance[k] for k in ('mass','total','scat1','scat2','scat3','radial_coefficient','h')), 'same original modal operator coefficients as sealed source stream')
            # These two observers independently reduce the angular arrays. Their
            # compiled loops can differ by rounding; keep the actual differences,
            # without inventing a bound from unavailable per-angle absolute sums.
            for field in ('streaming','collision','self_scatter','radial','rhs','closure'):
                compare(state[field],balance[field],'independent angular reduction: '+field)
            compare(state['modal_new'],balance['modal_phi0'],'independent angular reduction: modal scalar flux')
            for space in ('RAW','MODAL'):
                old=next(r for r in sb['rows'] if r['event']=='DONOR' and r['loc']=='FIXED' and r['space']==space)
                for j in (1,2,3):
                    d=net['j'+str(j)+'_g']
                    for rank in (1,2,3):
                        if old['top'+str(rank)+'_ig']==d:need(net['j'+str(j)+('_old' if space=='RAW' else '_mold')]==old['top'+str(rank)],'same selected donor contribution as sealed source stream')
    if begin['has_previous']:
        prior={r['ig']:r for r in previous['rows'] if r['event'] in ('STATE','FROZEN')}
        for g,s in states.items():need(s['old']==prior[g]['new'],'consecutive inner actual old equals preceding new')
        pn={r['ig']:r for r in previous['rows'] if r['event']=='NETWORK'}
        pe={(r['ig'],r['space']):r for r in previous['rows'] if r['event']=='EXTERNAL'}
        confirmed=[]
        for g,net in networks.items():
            if g not in pn:continue
            for j in (1,2,3):
                pref='j'+str(j)+'_';need(net[pref+'old']==pn[g][pref+'next'] and net[pref+'mold']==pn[g][pref+'mnext'],'predicted contribution must equal next actual input')
            for space in ('RAW','MODAL'):
                ext=externals[g,space];old=pe[g,space]
                need(ext['old_total']==old['next_total'] and ext['lower_old']==old['lower_next'] and ext['higher_old']==old['higher_next'],'predicted outside input equals next actual')
            confirmed.append(g)
        cross.append(dict(outer=key[0],previous_inner=key[1]-1,inner=key[1],old_flux_matches_previous_new=True,confirmed_next_contribution_groups=confirmed))
