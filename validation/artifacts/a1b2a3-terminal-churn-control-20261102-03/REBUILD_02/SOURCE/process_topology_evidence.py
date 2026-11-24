"""Independent pure reader for strict topology additions and bounded refusals.

This authenticates no syscall or native run. Frozen churn evidence is projected
without changing its validator; new topology relations and counts are separately
recomputed here from every recorded task and filtered list.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[5]
Q=ROOT/'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02/REBUILD_02/CHURN_CANDIDATE'
sys.path.insert(0,str(Q))
import process_churn_evidence as frozen
import process_topology_observer as observer
Refusal=frozen.Refusal
SCHEMA=observer.SCHEMA
TASK={'pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes'}
EVENT={'seq','batch','stage','reason','before','after','decision','added_relations',
       'started_monotonic','finished_monotonic','interruption','partial_observed'}
REPAIR={'event_seq','batch','restart_from'}
MAX_EVENTS,MAX_BYTES=16,65536


def need(value,message):
    if not value:raise Refusal(message)
def canonical(value):
    try:return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    except (TypeError,ValueError) as error:raise Refusal('finite JSON evidence required') from error
def same(a,b):return canonical(a)==canonical(b)
def integer(value,minimum=0):need(type(value) is int and value>=minimum,'exact nonnegative integer');return value
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def identity(row):return [row[k] for k in ('pid','uid','ruid','start_sec','start_usec')]
def membership(row):return [row[k] for k in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec')]


def frame(value):
    need(type(value) is dict and set(value)=={'rows','children','group','complete'} and
         type(value['complete']) is bool,'exact complete/partial frame shape')
    rows=value['rows'];children=value['children'];group=value['group']
    need(type(rows) is dict and len(rows)<=4096 and type(children) is dict and set(children)<=set(rows),
         'bounded task rows and enumerated parent keys')
    for key,row in rows.items():
        need(type(row) is dict and set(row)==TASK and type(key) is str and key==str(row['pid']), 'exact actual task fields')
        for number in row.values():integer(number)
        need(row['pid']>0 and row['pgid']>0 and row['start_usec']<1000000 and row['resident_bytes']<2**64,
             'bounded PID/start/RSS task')
    for values in [group,*children.values()]:
        need(type(values) is list and len(values)<=4096 and all(type(v) is int and v>0 for v in values) and
             values==sorted(set(values)),'complete ordered unique kernel-filter list')
    if value['complete']:need(set(children)==set(rows),'complete frame has every PPID enumeration')
    return value


def closed(value,owner,pgid,direct,gone):
    if not value['complete']:return False
    rows=value['rows'];children=value['children'];group=value['group']
    if str(owner) not in rows or set(children)!=set(rows):return False
    if any(str(pid) not in rows or rows[str(pid)]['ppid']!=int(parent)
           for parent,ids in children.items() for pid in ids):return False
    if any(str(pid) not in rows or rows[str(pid)]['pgid']!=pgid for pid in group):return False
    for row in rows.values():
        if row['pid']!=owner and str(row['ppid']) in rows and row['pid'] not in children[str(row['ppid'])]:return False
        if pgid is not None and row['pgid']==pgid and row['pid'] not in group:return False
    if direct is not None:
        if str(direct) not in rows and str(direct) not in gone:return False
        if str(direct) in rows and (rows[str(direct)]['ppid']!=owner or rows[str(direct)]['pgid']!=pgid):return False
    selected={owner}|set(group)
    while True:
        expanded=selected|{row['pid'] for row in rows.values() if row['ppid'] in selected}
        if expanded==selected:break
        selected=expanded
    return selected=={int(key) for key in rows}


def additions(before,after,owner,pgid,direct,gone):
    """Independent set/identity calculation; intentionally no observer helper."""
    a,b=before['rows'],after['rows']
    need(before['complete'] and closed(after,owner,pgid,direct,gone),'fresh complete consistent expansion')
    need(set(a)<=set(b) and set(before['children'])<=set(after['children']) and
         set(before['group'])<=set(after['group']),'no missing prior task or group member')
    need(all(membership(row)==membership(b[key]) for key,row in a.items()),'every prior task identity and relationship unchanged')
    for parent,ids in before['children'].items():
        need(set(ids)<=set(after['children'][parent]),'no removed child relation')
        need(all(str(pid) in a and a[str(pid)]['ppid']==int(parent) for pid in ids),'prior listed parent relation must be true')
    need(all(str(pid) in a and a[str(pid)]['pgid']==pgid for pid in before['group']),'prior listed group relation must be true')
    found=[['group',pgid,pid] for pid in sorted(set(after['group'])-set(before['group']))]
    for parent,ids in sorted(after['children'].items(),key=lambda item:int(item[0])):
        found.extend(['child',int(parent),pid] for pid in sorted(set(ids)-set(before['children'].get(parent,[]))))
    need(found and {int(key) for key in set(b)-set(a)}<={row[2] for row in found},'strict actual new relation, never an empty retry credit')
    return found


def topology(value,*,owner_pid,direct_pid,pgid,observed,gone,complete):
    events=value['topology_evidence'];repairs=value['topology_repair_records'];metrics=value['metrics']
    need(type(events) is list and type(repairs) is list and
         len(events)+len(value['exit_boundary_evidence'])<=MAX_EVENTS,'shared sixteen boundaries')
    need(len(canonical({k:value[k] for k in ('exit_boundary_evidence','repair_records','topology_evidence','topology_repair_records')}))<=MAX_BYTES,
         'shared complete64KiB topology/exit evidence')
    wanted=[];uncertain=[];seen=set();lastbatch=0;lasttime=-1
    for seq,event in enumerate(events,1):
        need(type(event) is dict and set(event)==EVENT and event['seq']==seq and type(event['seq']) is int,
             'exact ordered topology boundary')
        integer(event['batch'],1);need(lastbatch<=event['batch']<=metrics['batches'],'monotone actual outer batch')
        lastbatch=event['batch']
        need(event['stage'] in observer.STAGES and type(event['reason']) is str and event['reason'],
             'precise nonempty original boundary reason and stage')
        a,b=event['started_monotonic'],event['finished_monotonic']
        need(finite(a) and finite(b) and lasttime<=a<=b,'ordered finite boundary clock');lasttime=a
        before=frame(event['before']);after=event['after']
        if after is not None:frame(after)
        frozen._partial(event['partial_observed'])
        need(event['partial_observed']['rss_bytes']<=value['rss_bytes'] if complete else
             event['partial_observed']['rss_bytes']<=value['partial_observed']['rss_bytes'], 'all boundary RSS retained')
        for item in (before,after):
            if item is None:continue
            for key,row in item['rows'].items():
                proof=observed.get(key)
                need(type(proof) is dict and same(proof['identity'],identity(row)) and
                     row['resident_bytes'] in proof['rss_observed_bytes'], 'every frame task is an actual retained reading')
        for key,part in event['partial_observed']['identities'].items():
            proof=observed.get(key)
            need(type(proof) is dict and same(proof['identity'],part['identity']) and
                 proof['charged_bytes']>=part['charged_bytes'] and
                 proof['rss_observed_bytes'][:len(part['rss_observed_bytes'])]==part['rss_observed_bytes'],
                 'all earlier frame RSS readings remain in conservative union')
        decision=event['decision']
        if decision=='PROVEN_ADDITION':
            need(after is not None and event['interruption'] is None,'completed pure-addition proof')
            owner=observed.get(str(owner_pid))
            need(type(owner) is dict and all(identity(row)[1:3]==owner['identity'][1:3] for row in after['rows'].values()),
                 'all expansion tasks retain original owner UID/RUID')
            found=additions(before,after,owner_pid,pgid,direct_pid,gone)
            need(same(found,event['added_relations']),'recorded added relations exactly recomputed')
            for relation in found:
                token=tuple(relation+identity(after['rows'][str(relation[2])]))
                need(token not in seen,'one unique addition cannot buy repeated restarts');seen.add(token)
            wanted.append(dict(event_seq=seq,batch=event['batch'],restart_from='first_closure'))
        elif decision=='UNCERTAIN':
            need(not event['added_relations'] and event['interruption'] is None,'uncertain boundary grants no repair')
            need(event['batch'] not in [e['batch'] for e in uncertain],'one uncertain boundary consumes a batch')
            uncertain.append(event)
        else:
            need(decision=='INTERRUPTED' and not event['added_relations'],'interrupted refresh is not qualified')
            interruption=event['interruption']
            need(interruption is None or type(interruption) is dict and set(interruption)=={'type','message'} and
                 all(type(x) is str for x in interruption.values()),'original refresh interruption')
    need(same(repairs,wanted) and integer(metrics['proven_addition_repairs'])==len(wanted), 'exact pure-addition restart count')
    need(len(uncertain)==metrics['instability_retries'],'every consumed uncertain batch has its own full reason')
    reasons=value['retry_reasons']
    need(same(reasons,[dict(kind='membership_instability',message=e['reason']) for e in uncertain]),'original refusal reasons retained in order')
    if complete:need(all(e['batch']<metrics['batches'] for e in uncertain),'uncertain observation never passes its own batch')
    return dict(proven_addition_repairs=len(wanted),uncertain_boundaries=len(uncertain),topology_boundaries=len(events))


def validate_snapshot(value,*,owner_pid,direct_pid=None,uid=None,ruid=None):
    need(type(value) is dict and set(value)==frozen.SNAPSHOT_FIELDS|{'topology_evidence','topology_repair_records'},'exact complete topology snapshot')
    base=deepcopy(value);base.pop('topology_evidence');base.pop('topology_repair_records')
    need('proven_addition_repairs' in base['metrics'],'new repair accounting explicit')
    base['metrics'].pop('proven_addition_repairs')
    checked=frozen.validate_snapshot(base,owner_pid=owner_pid,direct_pid=direct_pid,uid=uid,ruid=ruid)
    new=topology(value,owner_pid=owner_pid,direct_pid=direct_pid,pgid=value['active_pgid'],
        observed=value['observed_identities'],gone=value['gone_evidence'],complete=True)
    return dict(checked,**new,status='PASS_STORED_TOPOLOGY_SNAPSHOT',native_authenticated=False,execution_admitted=False)


def refusal_context(value):
    integer(value['owner_pid'],1)
    pgid,direct=value['active_pgid'],value['direct_pid']
    if pgid is not None:integer(pgid,1)
    if direct is not None:integer(direct,1);need(direct!=value['owner_pid'] and direct==pgid,'isolated direct failure identity')
    raw=value['gone_evidence'];need(type(raw) is dict and set(raw)<=({str(direct)} if direct is not None else set()),'only owned direct raw waits')
    for key,item in raw.items():observer.old.validate_reaped(item,int(key))
    boundary=value['unrecorded_boundary']
    if boundary is not None:
        need(type(boundary) is dict and set(boundary)=={'stage','operation','pid','errno'} and boundary['stage'] in observer.STAGES,
             'explicit unrecorded capacity-boundary identity')
        if boundary['operation'] is None:
            need(boundary['pid'] is None and boundary['errno'] is None,'topology overflow cannot invent syscall')
        else:
            need(type(boundary['operation']) is dict and set(boundary['operation'])=={'api','kind'} and
                 boundary['operation']['api'] in ('task_info','list_ids') and boundary['errno']==3,'exact unrecorded ESRCH')
            integer(boundary['pid'],1)


def validate_refusal_evidence(value,*,owner_pid=None,direct_pid=None,pgid=None):
    need(type(value) is dict and value.get('schema')==SCHEMA and value.get('complete') is False,'new explicit refusal identity')
    refusal_context(value)
    if owner_pid is not None:need(value['owner_pid']==owner_pid,'bound failure owner')
    if direct_pid is not None:need(value['direct_pid']==direct_pid,'bound failure direct PID')
    if pgid is not None:need(value['active_pgid']==pgid,'bound failure group')
    if value.get('status')=='REFUSED_EVIDENCE_CAPACITY':
        extra={'owner_pid','active_pgid','direct_pid','gone_evidence','stage','unrecorded_boundary','topology_evidence_complete','topology_evidence_count','topology_evidence_sha256',
               'topology_repair_records_count','topology_repair_records_sha256','proven_addition_repairs'}
        base={k:deepcopy(v) for k,v in value.items() if k not in extra};base['schema']=frozen.SCHEMA
        result=frozen.validate_refusal_evidence(base)
        need(value['stage'] in observer.STAGES and value['topology_evidence_complete'] is False,'capacity never confers complete topology proof')
        need(integer(value['topology_evidence_count'])<=16,'bounded omitted topology count')
        need(integer(value['topology_repair_records_count'])<=value['topology_evidence_count'],'omitted repairs cannot exceed boundaries')
        need(integer(value['proven_addition_repairs'])==value['topology_repair_records_count']<=16,'bounded recorded repair count')
        for name in ('topology_evidence_sha256','topology_repair_records_sha256'):
            digest=value[name];need(type(digest) is str and len(digest)==64 and all(c in '0123456789abcdef' for c in digest),'omitted stream digest')
        return dict(result,topology_evidence_complete=False)
    expected={'owner_pid','active_pgid','direct_pid','gone_evidence','schema','status','complete','cause','stage','last_frame','unrecorded_boundary',
        'exit_boundary_evidence','repair_records','topology_evidence','topology_repair_records','pending_pids',
        'retry_reasons','partial_observed','metrics'}
    need(set(value)==expected and value['status']=='REFUSED' and value['stage'] in observer.STAGES,'exact complete bounded failure diagnostics')
    frame(value['last_frame']);need(len(canonical(value))<=MAX_BYTES,'bounded full failure diagnostics')
    base={k:deepcopy(value[k]) for k in ('schema','status','complete','cause','exit_boundary_evidence','repair_records',
                                       'pending_pids','partial_observed','metrics')}
    base['schema']=frozen.SCHEMA;base['metrics'].pop('proven_addition_repairs')
    checked=frozen.validate_refusal_evidence(base)
    if owner_pid is not None:need(value['owner_pid']==owner_pid,'bound failure owner')
    if direct_pid is not None:need(value['direct_pid']==direct_pid,'bound failure direct PID')
    if pgid is not None:need(value['active_pgid']==pgid,'bound failure group')
    owner_pid,direct_pid,pgid=value['owner_pid'],value['direct_pid'],value['active_pgid']
    integer(owner_pid,1)
    new=topology(value,owner_pid=owner_pid,direct_pid=direct_pid,pgid=pgid,
        observed=value['partial_observed']['identities'],gone=value['gone_evidence'],complete=False)
    return dict(checked,**new,native_authenticated=False,execution_admitted=False)
