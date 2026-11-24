"""Independent pure readback for frontier-only restarts; no native authority."""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import process_topology_evidence as frozen
import process_frontier_observer as observer
Refusal=frozen.Refusal
SCHEMA=observer.SCHEMA
need,canonical,same,integer=frozen.need,frozen.canonical,frozen.same,frozen.integer


def omitted(value,owner,pgid,direct,gone):
    """Independent raw-call consistency and known relation deficits."""
    frozen.frame(value)
    need(value['complete'],'all raw task and list reads completed')
    rows,children,group=value['rows'],value['children'],value['group']
    need(str(owner) in rows and set(rows)==set(children),'original owner and every filtered parent list')
    need(all(str(pid) in rows and rows[str(pid)]['ppid']==int(ppid)
         for ppid,ids in children.items() for pid in ids),'every listed child relation is truthful')
    need(all(str(pid) in rows and rows[str(pid)]['pgid']==pgid for pid in group),'every listed group relation is truthful')
    if direct is not None:
        need(str(direct) in rows or str(direct) in gone,'direct owner independently retained or reaped')
        if str(direct) in rows:need(rows[str(direct)]['ppid']==owner and rows[str(direct)]['pgid']==pgid,'direct relationship unchanged')
    selected={owner}|set(group)
    while True:
        expanded=selected|{row['pid'] for row in rows.values() if row['ppid'] in selected}
        if expanded==selected:break
        selected=expanded
    need(selected=={int(k) for k in rows},'all rows really belong to the owned traversal')
    holes=[]
    for key,row in sorted(rows.items(),key=lambda item:int(item[0])):
        if pgid is not None and row['pgid']==pgid and row['pid'] not in group:holes.append(['group',pgid,row['pid']])
        if row['pid']!=owner and str(row['ppid']) in rows and row['pid'] not in children[str(row['ppid'])]:
            holes.append(['child',row['ppid'],row['pid']])
    return holes


def frontier_relations(before,after,*,owner_pid,pgid,direct_pid,gone):
    """Recompute strict progress without calling the production predicate."""
    old_missing=omitted(before,owner_pid,pgid,direct_pid,gone)
    new_missing=omitted(after,owner_pid,pgid,direct_pid,gone)
    need(old_missing and new_missing,'frontier is explicitly not a closed observation')
    a,b=before['rows'],after['rows'];new_ids={int(k) for k in set(b)-set(a)}
    need(set(a)<=set(b) and set(before['children'])<=set(after['children']) and
         set(before['group'])<=set(after['group']),'no removed previous task, parent or group entry')
    need(all(frozen.membership(row)==frozen.membership(b[key]) for key,row in a.items()),'all old PID identities and relations unchanged')
    need(all(set(ids)<=set(after['children'][key]) for key,ids in before['children'].items()),'no child-list contraction')
    need(new_ids and all(hole[2] in new_ids for hole in new_missing),'remaining deficits concern newly read PIDs only')
    found=[['group',pgid,pid] for pid in sorted(set(after['group'])-set(before['group']))]
    for key,ids in sorted(after['children'].items(),key=lambda item:int(item[0])):
        found.extend(['child',int(key),pid] for pid in sorted(set(ids)-set(before['children'].get(key,[]))))
    need(found and all(hole in found and hole not in new_missing for hole in old_missing),
         'all prior omissions were actually supplied, no repeated unresolved gap')
    need(new_ids<={relation[2] for relation in found},'every newly read PID comes from a new real filter relation')
    return dict(added_relations=found,holes_before=old_missing,holes_after=new_missing,new_pids=sorted(new_ids),
                complete_observation=False)


def projection(value):
    base=deepcopy(value);base.pop('frontier_protocol',None)
    need(type(base.get('metrics')) is dict and 'proven_frontier_repairs' in base['metrics'],'explicit independent frontier metric')
    count=integer(base['metrics'].pop('proven_frontier_repairs'))
    if base.get('schema')==SCHEMA:base['schema']=frozen.SCHEMA
    if base.get('status')=='REFUSED_EVIDENCE_CAPACITY':
        # The inherited capacity reader checks only omitted-count arithmetic.
        # Keep separate new-class counts in the original; this projection is
        # never published as an actual closed-addition observation.
        base['proven_addition_repairs']+=count
        return base
    kept=[];mapping={}
    for event in base['topology_evidence']:
        if event['decision']=='PROVEN_FRONTIER':continue
        mapping[event['seq']]=len(kept)+1;event['seq']=len(kept)+1;kept.append(event)
    base['topology_evidence']=kept
    records=[]
    for row in base['topology_repair_records']:
        if row['event_seq'] in mapping:row['event_seq']=mapping[row['event_seq']];records.append(row)
    base['topology_repair_records']=records
    return base


def validate_frontiers(value,*,owner_pid,direct_pid,pgid,gone,observed,rss):
    events=value['topology_evidence'];records=value['topology_repair_records'];metrics=value['metrics']
    need(len(events)+len(value['exit_boundary_evidence'])<=16 and
         len(canonical({k:value[k] for k in ('exit_boundary_evidence','repair_records','topology_evidence','topology_repair_records')}))<=65536,
         'same shared sixteen boundaries and64KiB')
    expected=[];tokens=set();count=0;last_batch=0;last_time=-1
    for seq,event in enumerate(events,1):
        need(type(event) is dict and set(event)==frozen.EVENT and type(event['seq']) is int and event['seq']==seq,
             'exact original ordered boundary fields')
        need(type(event['batch']) is int and last_batch<=event['batch']<=metrics['batches'] and event['batch']>=1,'ordered actual batches')
        last_batch=event['batch']
        start,end=event['started_monotonic'],event['finished_monotonic']
        need(frozen.finite(start) and frozen.finite(end) and last_time<=start<=end,'actual ordered boundary clocks');last_time=start
        decision=event['decision']
        if decision not in ('PROVEN_ADDITION','PROVEN_FRONTIER'):continue
        expected.append(dict(event_seq=seq,batch=event['batch'],restart_from='first_closure'))
        after=event['after'];need(type(after) is dict,'fresh actual task frame for every credited restart')
        if decision=='PROVEN_FRONTIER':
            count+=1
            need(event['stage'] in observer.STAGES and type(event['reason']) is str and event['reason'] and event['interruption'] is None,
                 'completed raw frontier, never interrupted or closed')
            proof=frontier_relations(event['before'],after,owner_pid=owner_pid,pgid=pgid,direct_pid=direct_pid,gone=gone)
            need(same(event['added_relations'],proof['added_relations']),'independently recomputed frontier progress')
            part=frozen.frozen._partial(event['partial_observed'])
            need(part['rss_bytes']<=rss,'frontier RSS cannot be discarded')
            owner=observed.get(str(owner_pid));need(type(owner) is dict,'actual owner task proof retained')
            for frame in (event['before'],after):
                for key,row in frame['rows'].items():
                    actual=observed.get(key)
                    need(type(actual) is dict and same(actual['identity'],frozen.identity(row)) and
                         actual['identity'][1:3]==owner['identity'][1:3] and
                         row['resident_bytes'] in actual['rss_observed_bytes'],'all frontier task values are actual retained reads')
            for key,item in part['identities'].items():
                actual=observed.get(key)
                need(type(actual) is dict and same(actual['identity'],item['identity']) and
                     actual['charged_bytes']>=item['charged_bytes'] and
                     actual['rss_observed_bytes'][:len(item['rss_observed_bytes'])]==item['rss_observed_bytes'],
                     'every earlier frontier RSS reading remains charged')
        for relation in event['added_relations']:
            row=after['rows'].get(str(relation[2]));need(type(row) is dict,'credited task row retained')
            token=tuple(relation+frozen.identity(row))
            need(token not in tokens,'one actual increment cannot buy two frontier/closed restarts');tokens.add(token)
    need(same(records,expected) and integer(metrics['proven_frontier_repairs'])==count,'all distinct frontier and closed repairs accounted')
    return count


def validate_snapshot(value,*,owner_pid,direct_pid=None,uid=None,ruid=None):
    need(type(value) is dict and value.get('frontier_protocol')==SCHEMA,'explicit frontier source protocol')
    base=projection(value)
    checked=frozen.validate_snapshot(base,owner_pid=owner_pid,direct_pid=direct_pid,uid=uid,ruid=ruid)
    count=validate_frontiers(value,owner_pid=owner_pid,direct_pid=direct_pid,pgid=value['active_pgid'],
        gone=value['gone_evidence'],observed=value['observed_identities'],rss=value['rss_bytes'])
    return dict(checked,status='PASS_STORED_FRONTIER_SNAPSHOT',proven_frontier_repairs=count,
        frontier_is_a_complete_observation=False,complete_pass_still_required=True,
        native_authenticated=False,execution_admitted=False,all_sampling_history_replayed=False)


def validate_refusal_evidence(value,*,owner_pid=None,direct_pid=None,pgid=None):
    need(type(value) is dict and value.get('schema')==value.get('frontier_protocol')==SCHEMA and
         value.get('complete') is False,'explicit incomplete frontier refusal')
    need(len(canonical(value))<=65536,'original bounded refusal is at most64KiB before projection')
    count=integer(value['metrics']['proven_frontier_repairs'])
    base=projection(value)
    checked=frozen.validate_refusal_evidence(base,owner_pid=owner_pid,direct_pid=direct_pid,pgid=pgid)
    if value['status']=='REFUSED_EVIDENCE_CAPACITY':
        closed=integer(value['proven_addition_repairs']);repairs=integer(value['topology_repair_records_count'])
        need(count<=repairs<=16 and closed+count==repairs,
             'separate frontier/closed counts preserved when original rows cannot fit')
        return dict(checked,proven_frontier_repairs=count,frontier_evidence_complete=False,
                    native_authenticated=False,execution_admitted=False)
    actual=validate_frontiers(value,owner_pid=value['owner_pid'],direct_pid=value['direct_pid'],pgid=value['active_pgid'],
        gone=value['gone_evidence'],observed=value['partial_observed']['identities'],rss=value['partial_observed']['rss_bytes'])
    return dict(checked,proven_frontier_repairs=actual,native_authenticated=False,execution_admitted=False)
