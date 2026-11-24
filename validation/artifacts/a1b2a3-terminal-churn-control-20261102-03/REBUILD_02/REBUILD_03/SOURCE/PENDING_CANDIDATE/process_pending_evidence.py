"""Independent readback of one real post-yield existence check.

A confirmed absence can restart the original batch; it never supplies a
complete process snapshot. This module authenticates neither system calls nor
execution authority. Saved failures remain failures under their original
frontier protocol.
"""
from __future__ import annotations
from copy import deepcopy
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
FRONTIER=HERE.parents[2]/'SOURCE/FRONTIER_CANDIDATE'
sys.path.insert(0,str(FRONTIER))
import process_frontier_evidence as frozen
Refusal=frozen.Refusal
need,canonical,same,integer=frozen.need,frozen.canonical,frozen.same,frozen.integer
PROTOCOL='SPOT_PROCESS_PENDING_SETTLEMENT_V1'
REQUEST_SECONDS=.002
MAX_EVENTS=16
MAX_BYTES=65536
METRICS={'pending_yield_requests','pending_second_checks','pending_settled_exits',
         'pending_requested_yield_seconds','pending_observed_yield_seconds'}
RECORD={'event_seq','batch','pid','sleep_requested_seconds','sleep_started_monotonic',
        'sleep_finished_monotonic','sleep_completed','check_started_monotonic',
        'check_finished_monotonic','check_result','outcome'}
STREAMS=('exit_boundary_evidence','repair_records','topology_evidence','topology_repair_records','pending_rechecks')
CAPACITY_FIELDS={'pending_rechecks_complete','pending_rechecks_count','pending_rechecks_sha256'}


def finite(value):return type(value) in (int,float) and math.isfinite(value)


def eligible(event,owner,direct):
    return (event['pid'] not in (owner,direct) and event['batch']<3 and
        event['operation']!={'api':'list_ids','kind':2} and event['kill0'] and
        event['kill0'][0]=={'state':'EXISTS','errno':None})


def validate_metrics(metrics,*,records=None):
    need(type(metrics) is dict and METRICS<=set(metrics),'all new settlement counters explicit')
    for key in ('pending_yield_requests','pending_second_checks','pending_settled_exits'):
        integer(metrics[key]);need(metrics[key]<=MAX_EVENTS,'bounded settlement counter')
    need(metrics['pending_settled_exits']<=metrics['pending_second_checks']<=metrics['pending_yield_requests'],
         'settled exits require one requested yield and one attempted second check')
    for key in ('pending_requested_yield_seconds','pending_observed_yield_seconds'):
        need(finite(metrics[key]) and metrics[key]>=0,'finite actual/requested yield accounting')
    need(abs(metrics['pending_requested_yield_seconds']-REQUEST_SECONDS*metrics['pending_yield_requests'])<=1e-12,
         'exactly one original2ms request per eligible boundary')
    if records is not None:
        need(metrics['pending_yield_requests']==sum(row['sleep_started_monotonic'] is not None for row in records) and
             metrics['pending_second_checks']==sum(row['check_started_monotonic'] is not None for row in records) and
             metrics['pending_settled_exits']==sum(row['outcome']=='CONFIRMED_GONE' for row in records),
             'each settlement attempt and result independently counted')
        actual=sum(row['sleep_finished_monotonic']-row['sleep_started_monotonic'] for row in records
                   if row['sleep_finished_monotonic'] is not None)
        need(abs(metrics['pending_observed_yield_seconds']-actual)<=1e-12,'actual observed wait intervals retained')


def validate_rechecks(value,*,owner_pid,direct_pid,complete):
    events=value['exit_boundary_evidence'];records=value['pending_rechecks'];metrics=value['metrics']
    need(type(records) is list and len(records)<=MAX_EVENTS and
         len(events)+len(value['topology_evidence'])<=MAX_EVENTS,'same shared sixteen boundaries')
    need(len(canonical({key:value[key] for key in STREAMS}))<=MAX_BYTES,'same complete64KiB boundary evidence')
    calls=sum(len(event['kill0']) for event in events)
    actual=integer(metrics['kill0_checks'])
    if complete:need(actual==calls,'all actual kill0 calls including second probes are exactly counted')
    else:
        need(calls<=actual<=calls+1,'failed observation may retain only its final unreturned kill0 attempt')
        if actual!=calls:need(events and events[-1]['decision']=='REFUSED','unreturned existence call can only end in refusal')
    want=[event['seq'] for event in events if eligible(event,owner_pid,direct_pid)]
    for event in events:
        if event['pid'] not in (owner_pid,direct_pid) and event['batch']==3 and event['kill0'] and event['kill0'][0]=={'state':'EXISTS','errno':None}:
            need(len(event['kill0'])==1,'third batch never adds a wait or second probe')
        if event['pid']==direct_pid and len(event['kill0'])==2:
            need(type(event['raw_exit']) is dict and event['raw_exit'].get('reaped') is True,
                 'unchanged direct second probe requires actual raw reaping')
            if complete or event['decision']=='CONFIRMED_GONE':
                need(event['kill0'][-1]=={'state':'ABSENT','errno':3},
                     'direct success requires independent absence after raw reaping')
            else:need(event['decision']=='REFUSED','still-existing/error direct probe remains an original refusal')
    seen=[];last_end=-1.
    for row in records:
        need(type(row) is dict and set(row)==RECORD,'exact one-yield one-probe record')
        seq=integer(row['event_seq'],1)
        need(seq<=len(events) and seq not in seen and (not seen or seq>seen[-1]),'unique ordered original exit lineage')
        seen.append(seq);event=events[seq-1]
        need(event['seq']==seq and eligible(event,owner_pid,direct_pid) and
             type(row['batch']) is int and row['batch']==event['batch'] and
             type(row['pid']) is int and row['pid']==event['pid'],'same eligible indirect original boundary')
        need(type(row['sleep_completed']) is bool and
             finite(row['sleep_requested_seconds']) and row['sleep_requested_seconds']==REQUEST_SECONDS,
             'one explicit original2ms yield, never another wait')
        a,z=row['sleep_started_monotonic'],row['sleep_finished_monotonic']
        ca,cz=row['check_started_monotonic'],row['check_finished_monotonic']
        if a is None:
            need(z is None and row['sleep_completed'] is False and ca is None and cz is None and
                 row['check_result'] is None and row['outcome']=='REFUSED',
                 'pre-yield resource/deadline refusal cannot invent a wait or probe')
        else:
            need(finite(a) and max(last_end,event['started_monotonic'])<=a<=event['finished_monotonic'],
                 'yield starts inside its actual original boundary')
            need(z is None or finite(z) and a<=z<=event['finished_monotonic'],'actual wait interval is ordered')
        if row['sleep_completed']:need(z is not None,'completed wait has its actual end')
        if not row['sleep_completed']:
            need(ca is None and cz is None and row['check_result'] is None and row['outcome']=='REFUSED',
                 'failed wait cannot issue an independent check')
        if ca is None:
            need(cz is None and row['check_result'] is None and row['outcome']=='REFUSED',
                 'no invented second probe after interruption')
        else:
            need(row['sleep_completed'] and finite(ca) and z<=ca<=event['finished_monotonic'] and
                 (cz is None or finite(cz) and ca<=cz<=event['finished_monotonic']),
                 'only one second check after completed original wait')
        result=row['check_result']
        if result is None:
            need(row['outcome']=='REFUSED' and len(event['kill0'])==1,'missing probe result grants no absence or retry credit')
        else:
            need(ca is not None and cz is not None and type(result) is dict and set(result)=={'state','errno'} and
                 len(event['kill0'])==2 and same(event['kill0'][1],result),'exact second actual kill0 result, not a cache or third probe')
            need((result['state']=='ABSENT' and result['errno']==3) or
                 (result['state']=='EXISTS' and result['errno'] is None) or
                 (result['state']=='ERROR' and type(result['errno']) is int and result['errno']>0 and result['errno']!=3),
                 'exact independently returned existence status')
            if row['outcome']=='REFUSED':
                need(not complete and event['decision']=='REFUSED','interrupted postcheck grants no settlement credit')
            elif result['state']=='ABSENT':
                need(result['errno']==3 and row['outcome']=='CONFIRMED_GONE' and event['decision']=='CONFIRMED_GONE' and
                     event['raw_exit'] is None and event['resolution'] is not None and
                     event['resolution']['kind']=='CONFIRMED_GONE' and
                     cz<=event['resolution']['monotonic']<=event['finished_monotonic'],
                     'only independent absence can settle this indirect boundary')
            elif result['state']=='EXISTS':
                need(result['errno'] is None and row['outcome']=='PENDING_RESCAN' and event['decision']=='PENDING_RESCAN',
                     'still-existing PID consumes the original uncertain batch')
            else:
                need(result['state']=='ERROR' and type(result['errno']) is int and result['errno']!=3 and
                     row['outcome']=='REFUSED','permission/unknown probe failure is never absence')
        need(row['outcome'] in ('CONFIRMED_GONE','PENDING_RESCAN','REFUSED'),'explicit settlement outcome')
        if complete:need(row['outcome']!='REFUSED' and row['sleep_completed'] and result is not None,'complete snapshot cannot hide interrupted probe')
        last_end=event['finished_monotonic']
    need(seen==want,'every eligible boundary retains exactly one post-yield check record')
    validate_metrics(metrics,records=records)
    return dict(records=len(records),requests=metrics['pending_yield_requests'],second_checks=metrics['pending_second_checks'],
        settled_exits=metrics['pending_settled_exits'],requested_seconds=metrics['pending_requested_yield_seconds'],
        observed_seconds=metrics['pending_observed_yield_seconds'])



def validate_refused_pending(value):
    """Retain newly interrupted pending registrations without calling them gone."""
    events=value['exit_boundary_evidence'];pending=value['pending_pids']
    need(type(pending) is list and all(type(pid) is int and pid>0 for pid in pending) and
         pending==sorted(set(pending)),'ordered complete unresolved PID set')
    original={event['pid'] for event in events
              if event['decision']=='PENDING_RESCAN' and event['resolution'] is None}
    interrupted=set()
    for row in value['pending_rechecks']:
        if row['outcome']!='REFUSED':continue
        event=events[row['event_seq']-1]
        need(event['seq']==len(events) and event['decision']=='REFUSED' and
             event['resolution'] is None and event['raw_exit'] is None,
             'final interrupted registered indirect PID stays unresolved, never absent or readable')
        interrupted.add(event['pid'])
    need(pending==sorted(original|interrupted),'all unresolved original and interrupted pending PIDs remain explicit')
    return dict(original_pending_pids=sorted(original),interrupted_pending_pids=sorted(interrupted))

def project(value):
    """Explicit compatibility projection, never published as native evidence."""
    result=deepcopy(value)
    result.pop('pending_protocol');result.pop('pending_rechecks',None)
    for key in CAPACITY_FIELDS:result.pop(key,None)
    metrics=result['metrics'];settled=metrics['pending_settled_exits']
    for key in METRICS:metrics.pop(key)
    if 'exit_boundary_yield_seconds' in metrics:
        # Gone-after-wait is no longer a PENDING_RESCAN. The original reader
        # accounts the still-pending/direct yields; validate_rechecks above
        # separately proves every new completed yield and its raw interval.
        metrics['exit_boundary_yield_seconds']-=REQUEST_SECONDS*settled
    return result


def validate_snapshot(value,*,owner_pid,direct_pid=None,uid=None,ruid=None):
    need(type(value) is dict and value.get('pending_protocol')==PROTOCOL,'explicit pending-settlement source protocol')
    need(not (CAPACITY_FIELDS & set(value)) and len(canonical(value))<=MAX_BYTES,
         'complete original pending snapshot fits64KiB without capacity-only fields')
    proof=validate_rechecks(value,owner_pid=owner_pid,direct_pid=direct_pid,complete=True)
    metrics=value['metrics'];old_pending=sum(e['decision']=='PENDING_RESCAN' and e['batch']<3 for e in value['exit_boundary_evidence'])
    need(finite(metrics['exit_boundary_yield_seconds']) and
         abs(metrics['exit_boundary_yield_seconds']-REQUEST_SECONDS*(old_pending+proof['settled_exits']))<=1e-12,
         'confirmed-gone waits remain in complete observer yield accounting')
    checked=frozen.validate_snapshot(project(value),owner_pid=owner_pid,direct_pid=direct_pid,uid=uid,ruid=ruid)
    return dict(checked,status='PASS_STORED_PENDING_SETTLEMENT_SNAPSHOT',pending_settlement=proof,
        original_three_uncertain_batches=True,complete_double_closure_still_required=True,
        native_authenticated=False,execution_admitted=False,all_sampling_history_replayed=False)


def validate_refusal_evidence(value,*,owner_pid=None,direct_pid=None,pgid=None):
    need(type(value) is dict and value.get('pending_protocol')==PROTOCOL and value.get('complete') is False,
         'new pending-settlement refusal remains explicitly incomplete')
    need(len(canonical(value))<=MAX_BYTES,'original full refusal fits64KiB before projection')
    metrics=value['metrics'];validate_metrics(metrics)
    if value.get('status')=='REFUSED_EVIDENCE_CAPACITY':
        need('pending_rechecks' not in value and CAPACITY_FIELDS<=set(value) and
             value['pending_rechecks_complete'] is False and
             type(value['pending_rechecks_count']) is int and
             metrics['pending_yield_requests']<=value['pending_rechecks_count']<=MAX_EVENTS,
             'capacity summary never claims the omitted check sequence is complete')
        sha=value['pending_rechecks_sha256']
        need(type(sha) is str and len(sha)==64 and all(c in '0123456789abcdef' for c in sha),'omitted recheck stream digest')
        result=frozen.validate_refusal_evidence(project(value),owner_pid=owner_pid,direct_pid=direct_pid,pgid=pgid)
        return dict(result,pending_rechecks_complete=False,pending_settlement_counts={k:metrics[k] for k in METRICS},
            settlement_records_replayed=False,native_authenticated=False,execution_admitted=False)
    need(not (CAPACITY_FIELDS & set(value)),'full refusal cannot hide capacity-only fields in projection')
    proof=validate_rechecks(value,owner_pid=value['owner_pid'],direct_pid=value['direct_pid'],complete=False)
    pending=validate_refused_pending(value)
    projected=project(value)
    # The frozen contract knows only PENDING_RESCAN registrations. The original
    # REFUSED record and actual unknown PID set remain unchanged and are checked
    # above; this compatibility view is never a successful or native observation.
    projected['pending_pids']=pending['original_pending_pids']
    result=frozen.validate_refusal_evidence(projected,owner_pid=owner_pid,direct_pid=direct_pid,pgid=pgid)
    return dict(result,pending_settlement=proof,pending_pids=list(value['pending_pids']),
        interrupted_pending_pids=pending['interrupted_pending_pids'],
        refusal_pending_projection_applied=bool(pending['interrupted_pending_pids']),
        native_authenticated=False,execution_admitted=False)


def validate_saved_frontier_refusal(value,*,owner_pid=None,direct_pid=None,pgid=None):
    """Read an old actual failure only under its unchanged original contract."""
    need(type(value) is dict and 'pending_protocol' not in value and 'pending_rechecks' not in value,
         'old saved refusal must not acquire new hypothetical evidence')
    checked=frozen.validate_refusal_evidence(value,owner_pid=owner_pid,direct_pid=direct_pid,pgid=pgid)
    return dict(checked,status='PASS_ORIGINAL_FRONTIER_REFUSAL_PRESERVED',saved_outcome='REFUSED',
        post_yield_check_observed=False,hypothetical_success_claimed=False,
        native_authenticated=False,execution_admitted=False)
