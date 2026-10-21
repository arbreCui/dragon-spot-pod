#!/usr/bin/env python3
"""Read signed source diagnostics; no physical balance or causal qualification."""
from __future__ import annotations
import math
import os
from pathlib import Path
import re
import stat
import a1b2a3_axial_grouped_readback as grouped

SCHEMA = 'A1B2A3_AXIAL_SOURCETERM_READBACK_V1'
MAX_BYTES, MAX_LINE_BYTES, MAX_LINES, MAX_EVENTS = 32*2**20, 4096, 100000, 16384
CORE_GROUP, REFERENCE_GROUPS, FULL_INNERS = 313, (95,312,314,370), (1,25,38)
FIXED_IR, NFLOOR, NREG, NUNK = 58,48,384,1800
HEAD = ('seq','event','it','jt','ig')
FIELDS = {
 'BEGIN':HEAD+('nreg','nunk','nfloor','nreg2d','nlf','nsct','nmode','nifis','itypec','itpij','ileak','b2','aflnor','locations','diff_ir','diff_index'),
 'RAW':HEAD+('loc','ir','index','moment','fixed','self_adjust','intergroup','sigs','door','recompose_error','diffhet','outer_flux','sigs_expected','old','new'),
 'PROJECT':HEAD+('loc','floor','moment','fixed','self_adjust','intergroup','sigs','actual','recompose_error','projection_error'),
 'DONOR':HEAD+('loc','space','ir','floor','lower','higher','total','top1_ig','top1','top2_ig','top2','top3_ig','top3'),
 'BALANCE':HEAD+('loc','floor','streaming','collision','self_scatter','radial','rhs','closure','mass','total','scat1','scat2','scat3','radial_coefficient','modal_phi0','h'),
 'END':HEAD+('locations','finite','source_capture_ok','elapsed'),
 'TRACE_LIMIT':HEAD[:-1],
 'ERROR':HEAD+('code',),
}
REAL_FIELDS = {'b2','aflnor','fixed','self_adjust','intergroup','sigs','door','recompose_error','diffhet','outer_flux','sigs_expected',
 'actual','projection_error','lower','higher','total','top1','top2','top3','streaming','collision','self_scatter','radial','rhs','closure','elapsed',
 'old','new','mass','scat1','scat2','scat3','radial_coefficient','modal_phi0','h'}
TEXT_FIELDS = {'event','loc','space'}
TOKENS = {key: grouped.residual.REAL if key in REAL_FIELDS else r'[A-Z_]+' if key in TEXT_FIELDS else grouped.residual.INTEGER
          for fields in FIELDS.values() for key in fields}
PATTERNS = {event:re.compile('^SPOT_SOURCETERM_V1 '+' '.join(key+r'=[ ]*('+(event if key=='event' else TOKENS[key])+')' for key in fields)+'$')
            for event,fields in FIELDS.items()}

class SourcetermRefusal(ValueError): pass

def need(value,message):
    if not value: raise SourcetermRefusal(message)


def log_size(path):
    path=Path(path)
    need(not any(part.is_symlink() for part in (path,*path.parents)),'ordinary source log path')
    value=path.stat()
    need(stat.S_ISREG(value.st_mode) and value.st_nlink==1 and value.st_size<=MAX_BYTES,'source log pre-read byte limit')
    return value


def read_log(path):
    """Enforce the stream bound before allocation, on the same read-only FD."""
    before=log_size(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        opened=os.fstat(stream.fileno())
        identity=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(identity(opened)==identity(before),'source log changed at open')
        raw=stream.read(MAX_BYTES+1)
        need(len(raw)<=MAX_BYTES and identity(os.fstat(stream.fileno()))==identity(opened),'source log bounded stable read')
    need(identity(log_size(path))==identity(before),'source log changed after read')
    try: return raw.decode('utf-8',errors='strict')
    except UnicodeError as exc: raise SourcetermRefusal('invalid source log encoding') from exc


def _typed(values,line):
    row={key:value if key in TEXT_FIELDS else float(value) if key in REAL_FIELDS else int(value) for key,value in values.items()}
    row['line']=line
    for key in REAL_FIELDS & row.keys(): need(math.isfinite(row[key]),'finite signed source field: '+key)
    if 'elapsed' in row: need(row['elapsed']>=0,'nonnegative source elapsed')
    for key,cap in dict(seq=MAX_EVENTS,it=500,jt=740,ig=370,nreg=384,nunk=1800,nfloor=48,nreg2d=8,nlf=32,nsct=3,nmode=1,
       nifis=32,itypec=3,itpij=1,ileak=3,locations=2,diff_ir=384,diff_index=1800,ir=384,index=1800,moment=3,floor=48,
       top1_ig=370,top2_ig=370,top3_ig=370,finite=1,source_capture_ok=1).items():
        if key in row: need(0<=row[key]<=cap,'source integer bound: '+key)
    if 'loc' in row: need(row['loc'] in ('FIXED','ARGMAX'),'source location token')
    if 'space' in row: need(row['space'] in ('RAW','MODAL'),'source donor coordinate token')
    return row


def _cut_prefix(line,event):
    head='SPOT_SOURCETERM_V1 '
    if head.startswith(line): return {}
    if not line.startswith(head): return None
    rest,values=line[len(head):],{}
    fields=FIELDS[event]
    for index,key in enumerate(fields):
        label=key+'='
        if label.startswith(rest): return values
        if not rest.startswith(label): return None
        rest=rest[len(label):].lstrip(' ')
        if not rest: return values
        token,sep,after=rest.partition(' ')
        choices = (event,) if key=='event' else ('FIXED','ARGMAX') if key=='loc' else ('RAW','MODAL') if key=='space' else None
        if choices and token not in choices: return values if not sep and any(x.startswith(token) for x in choices) else None
        if re.fullmatch(TOKENS[key],token):
            values[key]=token
            if not sep: return values
            if index==len(fields)-1: return None
            rest=after
        elif not sep and key in REAL_FIELDS:
            if re.fullmatch(r'[+-]?',token) or re.fullmatch(r'[+-]?[0-9](?:\.[0-9]{0,16})?',token): return values
            if re.fullmatch(r'[+-]?[0-9]\.[0-9]{16}E(?:[+-][0-9]{0,2})?',token): return values
            return None
        else: return None
    return values


def _arithmetic(observed,expected,operands,label):
    """Only a rounding identity, never an equation-residual tolerance.

    At most four arithmetic operations and the stored subtraction contribute.
    Eight ulps per participating value bounds the two evaluation paths without
    introducing an absolute physical error threshold. Every actual discrepancy
    and this numerical allowance are retained.
    """
    need(math.isfinite(expected),'finite recomputed '+label)
    allowance=8*math.fsum(math.ulp(value) for value in (*operands,observed,expected))
    need(math.isfinite(allowance),'finite rounding allowance '+label)
    delta=observed-expected
    need(math.isfinite(delta) and abs(delta)<=allowance,'source arithmetic identity '+label)
    return dict(observed=observed,recomputed=expected,difference=delta,roundoff_allowance=allowance,scientific_tolerance=False)


def _expected_groups(it,jt,start):
    selected={CORE_GROUP}
    if it==1 and jt in FULL_INNERS: selected.update(REFERENCE_GROUPS)
    return sorted(ig for ig in selected if ig>=start)


def _raw_donor_identity(row,raw):
    # Each raw P0 donor is one rounded product. Both sums use at most 370
    # additions, one starting at the pre-scatter source. TOP1 bounds every
    # addend's magnitude. This is an arithmetic bound, not a physical gate.
    eps=2.**-52;operations=2*370+8;gamma=operations*eps/(1-operations*eps)
    scale=370*abs(row['top1'])+abs(raw['fixed'])+abs(raw['self_adjust'])+abs(raw['intergroup'])
    allowance=gamma*scale+8*math.ulp(row['total'])
    delta=row['total']-raw['intergroup']
    need(math.isfinite(allowance) and math.isfinite(delta) and abs(delta)<=allowance,'raw donor sum differs from captured P0 intergroup source')
    return dict(donor_total=row['total'],stored_intergroup=raw['intergroup'],difference=delta,
        roundoff_allowance=allowance,scientific_tolerance=False)


def parse(text):
    need(type(text) is str,'source log must be text')
    try: size=len(text.encode('utf-8',errors='strict'))
    except UnicodeError as exc: raise SourcetermRefusal('invalid source log encoding') from exc
    need(size<=MAX_BYTES,'source log byte limit')
    lines=text.split('\n');need(len(lines)<=MAX_LINES,'source log line limit')
    rows,base_lines,cut=[],[],None
    for index,raw in enumerate(lines):
        need(len(raw.encode('utf-8'))<=MAX_LINE_BYTES,'source log line byte limit')
        line=raw.rstrip('\r').lstrip(' \t')
        if not line.startswith('SPOT_SOURCETERM_'): base_lines.append(raw);continue
        base_lines.append('')
        if index==len(lines)-1 and not text.endswith('\n'):
            choices=[_cut_prefix(line,event) for event in FIELDS];choices=[x for x in choices if x is not None]
            need(choices,'malformed cut source record')
            visible=_typed(max(choices,key=len),index+1)
            need('seq' not in visible or visible['seq']==len(rows)+1,'cut source sequence')
            cut=dict(line=index+1,text=line,completed_event=False,visible_fields=visible);continue
        matches=[(event,regex.fullmatch(line)) for event,regex in PATTERNS.items()]
        matches=[(event,match) for event,match in matches if match]
        need(len(matches)==1,'malformed source record line '+str(index+1))
        event,match=matches[0];row=_typed(dict(zip(FIELDS[event],match.groups())),index+1)
        need(row['seq']==len(rows)+1,'continuous source sequence');rows.append(row)
    # Preserve original line positions and leave both sealed parsers unchanged.
    base=grouped.parse('\n'.join(base_lines));phases=base['residual_diagnostic']['events']
    checks={(r['it'],r['jt']):r for r in phases if r['event']=='CHECK_BEGIN'}
    group_blocks={(b['begin']['it'],b['begin']['jt']):b for b in base['grouped_blocks']}
    active=None;blocks=[];limited=False;last_elapsed=0.;last_key=None;outer_parameters={}
    for row in rows:
        need(not limited,'source record after trace limit')
        event=row['event'];key=(row['it'],row['jt']);phase=checks.get(key)
        need(phase is not None and phase['line']<row['line'],'source requires actual matching CHECK_BEGIN')
        following=[p for p in phases if p['line']>phase['line'] and p['line']<row['line']]
        need(not following,'source record must precede next original phase event')
        if event=='TRACE_LIMIT':
            need(row['seq']==MAX_EVENTS,'last source slot only');limited=True;continue
        need(row['seq']<MAX_EVENTS,'last source slot reserved')
        need(event!='ERROR','native source capture error '+str(row.get('code','unknown')))
        if event=='BEGIN':
            need(active is None,'nested or unfinished source block')
            expected=_expected_groups(*key,phase['igdeb'])
            already=[b['begin']['ig'] for b in blocks if (b['begin']['it'],b['begin']['jt'])==key]
            need(len(already)<len(expected) and row['ig']==expected[len(already)],'exact active source groups and ascending order')
            need(last_key is None or key>=last_key,'source iteration order');last_key=key
            need(tuple(row[k] for k in ('nreg','nunk','nfloor','nreg2d','nlf','nsct','nmode','nifis','itypec','itpij','ileak'))==
                 (384,1800,48,8,32,3,1,32,3,1,3),'exact saved source dimensions and solver branches')
            need(1<=row['diff_ir']<=384 and row['diff_index']==3*row['diff_ir']-2 and
                 row['locations']==(1 if row['diff_ir']==FIXED_IR else 2),'source argmax and location scope')
            params=(row['b2'],row['aflnor'])
            need(row['it'] not in outer_parameters or outer_parameters[row['it']]==params,'outer source parameters changed within inner loop')
            outer_parameters[row['it']]=params
            block=group_blocks.get(key)
            need(block is not None and block['end']['line']<row['line'] or base['grouped_trace_limit_observed'],
                 'source block follows actual grouped summary')
            if block:
                witness=next((r for r in block['rows'] if r['ig']==row['ig']),None)
                need(witness is None or (witness['diff_region'],witness['diff_index'])==(row['diff_ir'],row['diff_index']),
                     'source and grouped argmax differ')
            sequence=[]
            for loc in ('FIXED','ARGMAX')[:row['locations']]:
                sequence.extend((kind,loc,m) for kind in ('RAW','PROJECT') for m in (1,2,3))
                sequence.extend((kind,loc,space) for kind,space in (('DONOR','RAW'),('DONOR','MODAL'),('BALANCE',None)))
            active=dict(begin=row,rows=[],sequence=sequence,arithmetic_checks=[],phase_begin=phase)
        elif event=='END':
            need(active is not None and (row['it'],row['jt'],row['ig'])==tuple(active['begin'][x] for x in ('it','jt','ig')),
                 'matching source end')
            need(len(active['rows'])==len(active['sequence']) and row['locations']==active['begin']['locations'] and
                 row['finite']==row['source_capture_ok']==1,'complete finite source witnesses')
            need(row['elapsed']>=max(last_elapsed,phase['elapsed']),'source elapsed ordering')
            active['end']=row;last_elapsed=row['elapsed'];blocks.append(active);active=None
        else:
            need(active is not None and len(active['rows'])<len(active['sequence']),'source row within block')
            begin=active['begin'];need((row['it'],row['jt'],row['ig'])==tuple(begin[x] for x in ('it','jt','ig')),'source group role')
            wanted=active['sequence'][len(active['rows'])]
            need((event,row['loc'],row.get('moment',row.get('space')))==wanted,'exact source row phase/moment/space order')
            ir=FIXED_IR if row['loc']=='FIXED' else begin['diff_ir'];floor=(ir-1)%48+1
            if 'ir' in row: need(row['ir']==ir,'source location region')
            if 'floor' in row: need(row['floor']==floor,'source location floor')
            if event in ('RAW','PROJECT'):
                terms=tuple(row[k] for k in ('fixed','self_adjust','intergroup','sigs'))
                actual=row['door'] if event=='RAW' else row['actual']
                recomposed=((terms[0]+terms[1])+terms[2])+terms[3]
                active['arithmetic_checks'].append(_arithmetic(row['recompose_error'],recomposed-actual,(*terms,actual),'recompose'))
                if event=='RAW':
                    need(row['index']==3*(ir-1)+row['moment'],'source moment KEYFLX mapping')
                    expected=-row['diffhet']*begin['b2']*row['outer_flux'] if row['moment']==1 and begin['ileak']==3 and begin['b2']!=0 else 0.
                    need(math.isfinite(expected) and abs(row['sigs_expected']-expected)<=4*math.ulp(expected),
                         'SIGS expected product from observed DIFHET B2 and outer flux')
                    active['arithmetic_checks'].append(dict(observed=row['sigs_expected'],recomputed=expected,
                        difference=row['sigs_expected']-expected,roundoff_allowance=4*math.ulp(expected),scientific_tolerance=False))
                    active['arithmetic_checks'].append(_arithmetic(row['sigs'],row['sigs_expected'],(*terms,row['door'],row['sigs_expected']),'SIGS stored subtraction'))
                    block=group_blocks.get(key)
                    witness=next((r for r in block['rows'] if r['ig']==row['ig']),None) if block else None
                    if row['moment']==1 and witness is not None and row['ir']==witness['diff_region']:
                        need(row['old']==witness['old'] and row['new']==witness['new'],'source and grouped actual flux witnesses differ')
            elif event=='DONOR':
                donors=[(row['top'+str(k)+'_ig'],row['top'+str(k)]) for k in (1,2,3)]
                nonzero=[ig for ig,value in donors if ig]
                need(len(nonzero)==3 and len(set(nonzero))==3 and all(ig!=row['ig'] for ig in nonzero),'distinct off-group donor IDs')
                ordered=[(-abs(value),ig if ig else 371) for ig,value in donors]
                need(ordered==sorted(ordered),'absolute donor rank and first-tie order')
                component=next(r for r in active['rows'] if r['event']==('RAW' if row['space']=='RAW' else 'PROJECT') and r['loc']==row['loc'] and r['moment']==1)
                if row['space']=='RAW': active['arithmetic_checks'].append(_raw_donor_identity(row,component))
                else: active['arithmetic_checks'].append(dict(modal_donor_total=row['total'],stored_projected_intergroup=component['intergroup'],
                    difference=row['total']-component['intergroup'],comparison_only=True,scientific_tolerance=False,
                    scope='Different summation/projection order; unreported pre-projection absolute sums prevent an independent tight roundoff bound.'))
            elif event=='BALANCE':
                need(row['h']>0,'positive observed floor width')
                terms=tuple(row[k] for k in ('streaming','collision','self_scatter','radial','rhs'))
                expected=(((terms[0]+terms[1])-terms[2])+terms[3])-terms[4]
                active['arithmetic_checks'].append(_arithmetic(row['closure'],expected,terms,'modal equation arithmetic'))
            active['rows'].append(row)
    for key,block in group_blocks.items():
        if 'inner_check' not in block: continue
        completed=[b for b in blocks if (b['begin']['it'],b['begin']['jt'])==key]
        expected=_expected_groups(*key,block['begin']['igbeg'])
        got=[b['begin']['ig'] for b in completed]
        check=block['inner_check']
        need(got==expected or limited and rows[-1]['line']<check['line'] and got==expected[:len(got)],'completed inner lacks complete source evidence')
        for source in completed:
            need(source['end']['line']<check['line'] and source['end']['elapsed']<=check['elapsed'],'source check precedes matching INNER_CHECK')
            source['inner_check']=check
    for block in blocks:
        if 'inner_check' not in block:
            need(not any(p['line']>block['end']['line'] for p in phases),'source block without later required INNER_CHECK')
            block['phase_check_unavailable']=True
    if active is not None:
        need(limited or not any(p['line']>active['begin']['line'] for p in phases),'incomplete source block before later phase')
    need(not limited or cut is None,'cut after source limit')
    returned=base['status']=='OBSERVED_SOLVER_RETURN' and not limited and cut is None and active is None
    need(not returned or all('inner_check' in b for b in blocks),'unmatched source at solver return')
    status='OBSERVED_SOLVER_RETURN' if returned else 'OBSERVED_PARTIAL_SOURCETERM' if phases or rows else 'NO_SOURCETERM_MARKERS'
    return dict(schema=SCHEMA,status=status,diagnostic_only=True,scientific_readback_granted=False,physics_qualified=False,
        causal_explanation_proven=False,neutron_balance_qualified=False,equation_residual_qualified=False,
        quantity='Signed source construction and same-coordinate modal equation terms; source proportions do not prove the cause of a flux update.',
        source_events=rows,event_count=len(rows),source_blocks=blocks,last_source_block=blocks[-1] if blocks else None,
        incomplete_source_block=active,source_trace_limit_observed=limited,truncated_final_record=cut,
        completed_source_blocks=sum('inner_check' in b for b in blocks),grouped_diagnostic=base,
        selection=dict(core_group=CORE_GROUP,reference_groups=list(REFERENCE_GROUPS),reference_outer=1,reference_inner=list(FULL_INNERS),fixed_ir=FIXED_IR,additional_location='actual per-group update argmax when distinct'),
        projection_scope='Rank-one modal projection mixes all eight radial regions; modal terms are signed. Projection_error is a native independent loop witness, not reconstructed from three reported components.',
        balance_scope='BALANCE is the same modal/angular equation weighted by actual angular weights; closure is retained as a rounding diagnostic and never used as a scientific convergence criterion.',
        limits=dict(log_bytes=MAX_BYTES,line_bytes=MAX_LINE_BYTES,lines=MAX_LINES,source_events=MAX_EVENTS))
