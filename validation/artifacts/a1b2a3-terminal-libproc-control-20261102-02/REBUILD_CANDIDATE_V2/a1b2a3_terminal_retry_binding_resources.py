"""Permanent terminal80 compiled proof and current complete resource ledger.

No compiler, probe, initialization or transport entry is exposed. Temporary build
and export names are historical strings; command bytes come from the permanent
candidate, and all owner request/state/audit evidence remains in build control.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct
import math
import stat
import process_exit_observer as observer

import a1b2a3_active_build_binding as shared
import a1b2a3_terminal_retry_preparation as preparation_module
import a1b2a3_terminal_retry_resources as proposal
import prefix_forward_terminal_recipe as recipe
import prefix_forward_terminal_retry_worker as worker

old, historical = shared.old, shared.historical
ROOT, FOLDER, RUNTIME = shared.ROOT, shared.FOLDER, shared.RUNTIME
CONTROL = C = preparation_module.C
PATHS = dict(preparation_module.PATHS)
CAPS, LIMITS = dict(preparation_module.CAPS), dict(preparation_module.LIMITS)
RESOURCE_PATHS = dict(preparation_module.RESOURCE_PATHS)
MODE = recipe.ON
SOURCE_COUNT = proposal.SOURCE_COUNT
GATE_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_RETRY_BUILD_SUPERVISOR_V1'
GATE_STATUS = 'PASS_COMPLETE_BUILD_NO_TRANSPORT'
REQUEST_SCHEMA, BUNDLE_SCHEMA, STATE_SCHEMA = worker.REQUEST_SCHEMA, worker.BUNDLE_SCHEMA, worker.STATE_SCHEMA
WORKER_STATUS = worker.STATUS
CANDIDATE_SCHEMA, CANDIDATE_STATUS = worker.CANDIDATE_SCHEMA, worker.CANDIDATE_STATUS
GC_POLICY = dict(worker.GC_POLICY)
RUNTIME_NAMES = tuple(worker.RUNTIME_NAMES)
SCHEMA = 'SPOT_TERMINAL_RETRY_BINDING_RESOURCE_AUDIT_V1'
STATUS = 'PASS_TERMINAL_BINDING_RESOURCES_READONLY'
need, exact, finite, compact = shared.need, shared.exact, shared.finite, shared.compact
Refusal, Registry, same_pin = shared.Refusal, shared.Registry, shared.same_pin
validate_native_row = shared.validate_native_row
phase_jobs, validate_stage_completion = shared.phase_jobs, shared.validate_stage_completion
validate_environment, environment = shared.validate_environment, shared.environment
pin, read, verify, digest = proposal.pin, proposal.read, proposal.verify, proposal.digest


def current_sources(check=lambda: None):
    base, anchors = proposal.frozen_basis(check)
    sources = proposal.current_sources(base, check)
    need(len(sources) == SOURCE_COUNT, 'complete explicit libproc source closure')
    return sources, {p['path']: p for p in anchors.values()}


def validate_build_terminal(tool, report_pin, gate):
    # Decode the whole actual terminal, not just a convenient final JSON line.
    need(type(tool) is dict and type(tool.get('calls')) is list and tool['calls'], 'actual closed tool sequence')
    end = json.loads(tool['calls'][-1]['output'].strip())
    same_pin(end['report_pin'], report_pin)
    preparation_module.strict_terminal(tool, end['report_pin'], GATE_STATUS)
    return historical.validate_build_terminal(tool, report_pin, gate, schema=GATE_SCHEMA, status=GATE_STATUS)


def validate_accounting_scope(ledger):
    need(type(ledger) is dict and ledger.get('root_count') == 225 and
         len(ledger.get('root_paths', [])) == 225 and len(set(ledger['root_paths'])) == 225 and
         all(path in ledger['root_paths'] for path in RESOURCE_PATHS.values()) and
         exact(ledger.get('physical_envelopes'), proposal.PHYSICAL) and
         exact(ledger.get('source_envelopes'), proposal.SOURCE) and
         ledger.get('external_envelope_bytes') == proposal.EXTERNAL and
         exact(ledger.get('accounting_paths'),proposal.ACCOUNTING_PATHS) and
         exact(ledger.get('execution_paths'),PATHS) and
         not ((set(PATHS.values())-set(RESOURCE_PATHS.values())) & set(ledger['root_paths'])),
         'all retained225 parent roots; execution children never added as reservations')


def validate_historical_pin(value):
    """Pure full-pin shape for an archived temporary path; no live path check."""
    need(type(value) is dict and set(value)==old.PIN_KEYS,'historical full pin shape')
    path=value['path'];size=value['size_bytes'];identity=value['identity'];sha=value['sha256']
    need(type(path) is str and Path(path).is_absolute() and str(Path(path))==path and '..' not in Path(path).parts and
         type(size) is int and size>=0 and type(sha) is str and len(sha)==64 and
         all(c in '0123456789abcdef' for c in sha) and type(identity) is list and len(identity)==7 and
         all(type(v) is int and v>=0 for v in identity) and identity[4]==size and stat.S_ISREG(identity[2]),
         'original historical pathname, size, hash and identity without filesystem lookup')
    return value


def validate_execution_scope(value, preparation):
    """All effective write limits and immutable failure/export identities agree."""
    need(exact(value.get('paths'),PATHS) and
         exact(value.get('accounting_paths'),proposal.ACCOUNTING_PATHS), 'separate execution and accounting paths')
    for key in ('accounting_paths','failure_boundary_pin','readonly_export_pin','source_envelopes','execution_envelopes'):
        need(exact(value.get(key),preparation.get(key)), 'same prepared retry boundary: '+key)
    need(value['failure_boundary_pin']['path']==str(proposal.BASELINE) and
         value['readonly_export_pin']['path']==str(proposal.EXPORT_MANIFEST) and
         value['execution_envelopes']['export']==0, 'old failure immutable and export has no write allowance')
    old.check_pin_shape(value['failure_boundary_pin'])
    validate_historical_pin(value['readonly_export_pin'])
    return value

def validate_supervisor(report, preparation, manifest, *, recipe_rows, expected_workers,
                        overlay_order):
    """Pure validation against independently loaded persistent job plans."""
    need(type(report) is dict and report.get('schema')==GATE_SCHEMA and
         report.get('status')==GATE_STATUS,'complete low-resident supervisor receipt required')
    validate_execution_scope(report,preparation)
    need(exact(report.get('limits'),LIMITS) and exact(report.get('paths'),PATHS) and
         preparation.get('control')==MODE and exact(preparation.get('limits'),LIMITS) and
         exact(preparation.get('paths'),PATHS),'same-round original-limit first-forward-prefix scope required')
    need(report.get('operation')==preparation.get('operation')=='build' and
         exact(report.get('resource_caps'),CAPS) and exact(preparation.get('resource_caps'),CAPS) and
         exact(report.get('gc_qualification_pin'),preparation.get('gc_qualification_pin')) and
         type(report.get('gc_qualification_pin')) is dict,'qualified build-only operation required')
    need(type(preparation.get('copy_qualification_pin')) is dict and
         exact(report.get('copy_qualification_pin'),preparation['copy_qualification_pin']),
         'complete installed-library copy qualification required')
    for field in ('transport_started','initialization_started','execution_admitted'):
        need(report.get(field) is False,'read-only build qualification relabeled: '+field)
    need(report.get('all_children_reaped') is True,'all children must be independently closed')
    started=report.get('owner_started');elapsed=report.get('elapsed_seconds')
    need(finite(started) and started>=0 and finite(elapsed) and 0<elapsed<300,
         'original finite 300 second supervisor clock required')
    for field in ('peak_process_tree_bytes','sampled_tree_peak_bytes','conservative_hwm_sum_bytes'):
        need(type(report.get(field)) is int and 0<report[field]<LIMITS['rss_bytes'],
             'complete original RSS accounting required: '+field)
    need(report['peak_process_tree_bytes']==max(report['sampled_tree_peak_bytes'],
         report['conservative_hwm_sum_bytes']),'RSS aggregate must preserve both conservative and sampled peaks')
    for field in ('source_pins','tool_pins','tool_aliases'):
        need(type(report.get(field)) is dict and report[field] and
             exact(report[field],preparation.get(field)),'preparation identity changed: '+field)
    need(report.get('source_closure_sha256')==preparation.get('source_closure_sha256')==
         hashlib.sha256(old.canonical(preparation['source_pins'])).hexdigest(),
         'complete authorized source closure digest differs')
    rows=report.get('commands');workers=report.get('workers')
    labels=[r['label'] for r in recipe_rows]
    need(110<=len(labels)<=117 and len(set(labels))==len(labels),'complete unique forward command scope')
    need(type(rows) is list and len(rows)==len(recipe_rows) and
         [r.get('label') for r in rows]==labels,'all independent forward commands in exact order required')
    need(type(recipe_rows) is list and 110<=len(recipe_rows)<=117 and
         [r.get('label') for r in recipe_rows]==labels,'persistent recipe must cover the complete forward commands')
    need(type(workers) is list and workers and type(expected_workers) is list and
         len(workers)==len(expected_workers) and
         [r.get('label') for r in workers]==[r.get('label') for r in expected_workers],
         'exact persistent worker plan order required')
    validate_environment(preparation['environment'],report.get('environment'))
    owners=set();intervals=[]
    for kind,actuals,plans in (('command',rows,recipe_rows),('worker',workers,expected_workers)):
        for row,plan in zip(actuals,plans):
            start,end=validate_native_row(row,owner_started=started,worker=kind=='worker')
            owners.add(row['owner_pid'])
            for field in ('label','argv','cwd','original_recipe_argv','plan_pin','plan_index'):
                need(field in plan and exact(row.get(field),plan[field]),'actual native job differs from plan: '+field)
            need(finite(plan.get('timeout_seconds')) and 0<row['timeout_seconds']<=plan['timeout_seconds'],
                 'actual timeout is not within its frozen job limit')
            need(type(row.get('plan_index')) is int and row['plan_index']>=0,'exact plan index required')
            old.check_pin_shape(row['plan_pin'])
            intervals.append((start,end,kind,row['label']))
    need(len(owners)==1,'one original supervisor owner required')
    intervals.sort()
    need(len({(r[2],r[3]) for r in intervals})==len(intervals),'duplicate timeline labels')
    need(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),
         'workers and compilers must be serial after independent cleanup')
    need(intervals[-1][1]<=started+elapsed,'supervisor completed before child cleanup')
    expected_timeline=[dict(kind=kind,label=label) for _,_,kind,label in intervals]
    need(exact(report.get('timeline'),expected_timeline),'actual ordered timeline differs')
    observation=validate_observer_report(report,preparation)
    return dict(process_observation=observation,commands=len(rows),workers=len(workers),all_raw_exits_known=True,all_raw_exits_zero=True,
        all_children_reaped=True,shared_clock_seconds=300,work_deadline_seconds=290,
        worker_seconds_cap=20,serial_cleanup_verified=True,complete_forward_recipe=True)


def validate_exit_events(events):
    try:
        observer.validate_exit_boundary_evidence(events,complete=True)
    except observer.Refusal as error:
        raise Refusal(str(error)) from error
    return events


def validate_exit_counters(counters,events):
    pending=sum(event['decision']=='PENDING_RESCAN' for event in events)
    yields=sum(event['decision']=='PENDING_RESCAN' and event['batch']<observer.MAX_BATCHES for event in events)
    need(type(counters.get('exit_boundary_events')) is int and counters['exit_boundary_events']==len(events) and
         type(counters.get('exit_boundary_pending_rescans')) is int and counters['exit_boundary_pending_rescans']==pending and
         finite(counters.get('exit_boundary_yield_seconds')) and
         abs(counters['exit_boundary_yield_seconds']-observer.RETRY_YIELD_SECONDS*yields)<=1e-12,
         'every exit event and bounded yield is counted without a zero-RSS fallback')


def validate_exit_summary(summary,*,started,finished):
    rows=summary.get('exit_boundary_evidence')
    need(type(rows) is list and len(rows)<=512 and len(old.canonical(rows))<=262144,
         'complete bounded nonpeak exit evidence retained')
    grouped={};previous=0
    for row in rows:
        need(type(row) is dict and set(row)=={'sample_index','event'} and type(row['sample_index']) is int and
             previous<=row['sample_index']<=summary['samples'] and row['sample_index']>0,
             'exit events belong to exact ordered successful observations')
        previous=row['sample_index'];grouped.setdefault(previous,[]).append(row['event'])
    for events in grouped.values():
        validate_exit_events(events)
        for event in events:
            need(started<=event['started_monotonic']<=event['finished_monotonic']<=finished and
                 event['resolution']['monotonic']<=finished, 'exit syscall and resolution within original interval')
    events=[row['event'] for row in rows]
    validate_exit_counters(summary['backend_counters'],events)
    return rows


def validate_observer_snapshot(value, *, owner_pid, direct_pid=None):
    """Recompute one retained peak; never claim replay of omitted observations."""
    need(type(value) is dict and value.get('owner_pid') == owner_pid and
         value.get('direct_pid') == direct_pid, 'same-owner observed process closure')
    validate_exit_events(value.get('exit_boundary_evidence'))
    validate_exit_counters(value.get('metrics',{}),value['exit_boundary_evidence'])
    for field in ('two_complete_closures_verified','final_identity_membership_verified','observation_is_not_atomic'):
        need(value.get(field) is True, 'complete process observation qualification: '+field)
    for field in ('child_process_started','group_cleanup_modified','execution_admitted'):
        need(value.get(field) is False, 'observation cannot launch or admit a child')
    need(value.get('rss_rounding') == 'ceil_each_process_bytes_to_KiB', 'per-PID conservative rounding')
    observations=value.get('observed_identities'); current=value.get('identities')
    need(type(observations) is dict and observations and type(current) is dict and
         str(owner_pid) in current and set(current)<=set(observations), 'complete observed/current PID maps')
    charged=[];rows=[];raw_total=0;uids=set()
    for key,proof in sorted(observations.items(),key=lambda item:int(item[0])):
        need(type(proof) is dict and str(proof.get('pid'))==key, 'path-keyed exact process identity')
        for field in ('pid','ppid','pgid','uid','ruid','start_sec','start_usec','resident_bytes','charged_bytes','charged_kib'):
            need(type(proof.get(field)) is int and proof[field]>=0, 'nonnegative exact process field '+field)
        need(proof['pid']>0 and proof['pgid']>0 and proof['start_usec']<1000000,
             'positive PID/group and bounded start microseconds')
        need(exact(proof.get('identity'),[proof[k] for k in ('pid','uid','ruid','start_sec','start_usec')]),
             'complete PID/start/owner identity')
        samples=proof.get('rss_observed_bytes')
        need(type(samples) is list and samples and all(type(x) is int and 0<=x<2**64 for x in samples),
             'exact RSS samples for retained peak')
        need(proof['charged_bytes']==max(samples) and proof['charged_kib']==(max(samples)+1023)//1024 and
             proof['resident_bytes']==samples[-1], 'all observed readings and ceiling RSS recomputed')
        active=key in current
        need(type(proof.get('current')) is bool and proof['current'] is active and
             type(proof.get('disappearance_independently_confirmed')) is bool, 'exact current/charged scope')
        row=[proof[k] for k in ('pid','ppid','pgid','charged_kib')]
        charged.append(row);raw_total+=proof['charged_bytes'];uids.add((proof['uid'],proof['ruid']))
        if active:
            need(exact(current[key],proof), 'final identity belongs to charged observations');rows.append(row)
    need(len(uids)==1 and exact(value.get('rows'),rows) and exact(value.get('charged_rss_rows'),charged),
         'complete same-UID current rows and conservative historical charges')
    rss=sum(row[3]*1024 for row in charged);now=sum(row[3]*1024 for row in rows)
    need(type(value.get('rss_bytes')) is int and value['rss_bytes']==rss and 0<=now<=rss<LIMITS['rss_bytes'] and
         type(value.get('current_rows_rss_bytes')) is int and value['current_rows_rss_bytes']==now and
         type(value.get('rss_raw_max_sum_bytes')) is int and value['rss_raw_max_sum_bytes']==raw_total,
         'full-tree RSS and both current/conservative totals')
    for event in value['exit_boundary_evidence']:
        need(event['pid']!=owner_pid and event['partial_observed']['rss_bytes']<=rss,
             'exit evidence never omits the owner or earlier partial RSS charges')
        for key,proof in event['partial_observed']['identities'].items():
            final=observations.get(key)
            need(type(final) is dict and exact(proof['identity'],final['identity']) and
                 proof['charged_bytes']<=final['charged_bytes'], 'partial process identity and maximum remain charged')
        if event['pid']==direct_pid:
            need(type(event['raw_exit']) is dict,'direct exit boundary retains original raw wait callback')
    pgid=value.get('active_pgid')
    need(pgid is None or type(pgid) is int and pgid>0, 'optional active owned group')
    selected={owner_pid}|{row[0] for row in rows if row[2]==pgid}
    while True:
        expanded=selected|{row[0] for row in rows if row[1] in selected}
        if expanded==selected:break
        selected=expanded
    need(selected=={row[0] for row in rows}, 'owner descendants plus full active-group closure')
    groups=sorted(row[0] for row in rows if row[2]==pgid)
    need(exact(value.get('group_members'),groups), 'complete active-group membership')
    children=value.get('children')
    need(type(children) is dict and set(children)==set(current) and
         all(exact(children[str(row[0])],sorted(other[0] for other in rows if other[1]==row[0])) for row in rows),
         'every observed parent has exact current children')
    if direct_pid is not None:
        need(type(direct_pid) is int and direct_pid>0 and direct_pid!=owner_pid, 'known distinct direct child')
        if str(direct_pid) in current:
            direct=current[str(direct_pid)]
            need(direct['ppid']==owner_pid and (pgid is None or direct['pgid']==pgid),
                 'direct child original owner/group')
        else:
            raw=value.get('gone_evidence',{}).get(str(direct_pid))
            need(type(raw) is dict and raw.get('pid')==direct_pid and raw.get('state')=='REAPED' and
                 raw.get('reaped') is True and raw.get('exit_status_observed') is True,
                 'missing direct child needs original raw wait evidence')
            status=raw.get('raw_status');rc=raw.get('returncode')
            need(type(status) is int and 0<=status<2**16 and type(rc) is int and
                 (os.WIFEXITED(status) or os.WIFSIGNALED(status)) and os.waitstatus_to_exitcode(status)==rc,
                 'real completed direct child wait and decoded exit')
    return dict(rss_bytes=rss,current_rss_bytes=now,pids=len(observations),
                only_retained_peak_recomputed=True,all_sampling_history_replayed=False)


def validate_observation_summary(summary, *, owner_pid, started, finished, direct_pid=None,
                                 global_scope=False):
    from prefix_forward_terminal_retry_supervisor import new_observation
    need(type(summary) is dict and set(summary)==set(new_observation()), 'exact bounded sampling summary')
    need(summary['all_samples_retained'] is False and
         exact(summary['interval_started_monotonic'],started) and
         finite(summary['interval_finished_monotonic']) and
         started<=summary['interval_finished_monotonic']<=finished, 'original sampling interval and qualified history')
    count=summary['samples'];need(type(count) is int and count>=0, 'exact sampling count')
    counters=summary['backend_counters']
    need(type(counters) is dict and set(counters)==set(new_observation()['backend_counters']) and
         all(type(v) is int and v>=0 for k,v in counters.items() if k!='exit_boundary_yield_seconds') and
         finite(counters['exit_boundary_yield_seconds']) and counters['exit_boundary_yield_seconds']>=0,
         'complete nonnegative backend counters and finite yield seconds')
    validate_exit_summary(summary,started=started,finished=finished)
    for key in ('maximum_finish_to_next_start_seconds','total_observer_seconds','maximum_observer_seconds'):
        need(finite(summary[key]) and 0<=summary[key]<=finished-started, 'bounded sampling timing '+key)
    for key in ('retries','maximum_current_pids','maximum_charged_pids','peak_rss_bytes'):
        need(type(summary[key]) is int and summary[key]>=0, 'exact sampling aggregate '+key)
    need(summary['retries']==counters['instability_retries']+counters['gone_retries'] and
         counters['batches']==count+summary['retries'], 'complete successful observation batches')
    if count==0:
        need(not global_scope and all(v==0 for v in counters.values()) and
             all(summary[k] is None for k in ('first_started_monotonic','last_finished_monotonic',
                 'peak_started_monotonic','peak_finished_monotonic','peak_snapshot',
                 'first_sample_delay_seconds','last_sample_to_close_seconds')) and
             all(summary[k]==0 for k in ('retries','maximum_current_pids','maximum_charged_pids','peak_rss_bytes',
                 'maximum_finish_to_next_start_seconds','total_observer_seconds','maximum_observer_seconds')),
             'unsampled short command retains only actual raw closeout')
        return dict(samples=0,peak_rss_bytes=0,all_sampling_history_replayed=False)
    first,last=summary['first_started_monotonic'],summary['last_finished_monotonic']
    a,b=summary['peak_started_monotonic'],summary['peak_finished_monotonic']
    need(all(finite(v) for v in (first,last,a,b)) and started<=first<=a<=b<=last<=summary['interval_finished_monotonic'],
         'sampling/peak times within original owner interval')
    need(exact(summary['first_sample_delay_seconds'],first-started) and
         exact(summary['last_sample_to_close_seconds'],summary['interval_finished_monotonic']-last),
         'first/last coverage arithmetic')
    need(0<=summary['maximum_observer_seconds']<=summary['total_observer_seconds']<=last-first+1e-9 and
         b-a<=summary['maximum_observer_seconds']+1e-9 and
         (count!=1 or summary['maximum_finish_to_next_start_seconds']==0), 'sampling duration arithmetic')
    peak=summary['peak_snapshot']
    pid=peak.get('direct_pid') if global_scope and type(peak) is dict else direct_pid
    checked=validate_observer_snapshot(peak,owner_pid=owner_pid,direct_pid=pid)
    peak_events=peak['exit_boundary_evidence']
    if peak_events:
        candidates={row['sample_index'] for row in summary['exit_boundary_evidence']
                    if a<=row['event']['started_monotonic']<=row['event']['finished_monotonic']<=b}
        need(any(exact([r['event'] for r in summary['exit_boundary_evidence'] if r['sample_index']==index],peak_events)
                 for index in candidates),'peak exit events also present in complete nonpeak evidence')
    need(summary['peak_rss_bytes']==checked['rss_bytes'] and
         len(peak['rows'])<=summary['maximum_current_pids']<=summary['maximum_charged_pids'] and
         len(peak['charged_rss_rows'])<=summary['maximum_charged_pids'] and
         counters['batches']<=3*count and counters['task_calls']>=3*count,
         'retained peak belongs to bounded complete sampling summary')
    return dict(samples=count,peak_rss_bytes=checked['rss_bytes'],peak_recomputed=checked,
                all_sampling_history_replayed=False)


def validate_observer_report(report, preparation):
    from prefix_forward_terminal_retry_supervisor import OBSERVER_POLICY,OBSERVER_PIN_KEYS,validate_observer
    validate_observer(preparation)
    need(exact(report.get('observer_policy'),OBSERVER_POLICY), 'qualified current libproc observation policy')
    for key in OBSERVER_PIN_KEYS:
        need(exact(report.get(key),preparation[key]), 'actual observer qualification bound to preparation: '+key)
    rows=[*report['commands'],*report['workers']]
    host=report.get('environment')
    need(type(host) is dict and all(type(host.get(k)) is int and host[k]>=0 for k in ('uid','euid')),
         'actual Host real/effective owner identities')
    summaries=[report.get('process_observation'),*(row.get('process_observation') for row in rows)]
    for summary in summaries:
        peak=summary.get('peak_snapshot') if type(summary) is dict else None
        if type(peak) is dict:
            need(all(p['uid']==host['euid'] and p['ruid']==host['uid']
                     for p in peak['observed_identities'].values()), 'observed identity belongs to current Host owner')
            if peak.get('direct_pid') is not None:
                need(peak.get('active_pgid')==peak['direct_pid'], 'isolated direct-child process group')
        if type(summary) is dict:
            for row in summary.get('exit_boundary_evidence',[]):
                event=row['event'];identities=[p['identity'] for p in event['partial_observed']['identities'].values()]
                if event['prior_identity'] is not None:identities.append(event['prior_identity'])
                if event['resolution']['identity'] is not None:identities.append(event['resolution']['identity'])
                need(all(identity[1:3]==[host['euid'],host['uid']] for identity in identities),
                     'all nonpeak exit identities belong to actual Host owner')
    global_summary=validate_observation_summary(report.get('process_observation'),owner_pid=report['owner_pid'],
        started=report['owner_started'],finished=report['finished_monotonic'],global_scope=True)
    total=0
    for row in rows:
        summary=validate_observation_summary(row.get('process_observation'),owner_pid=report['owner_pid'],
            started=row['start_monotonic'],finished=row['end_monotonic'],direct_pid=row['pid'])
        need(summary['peak_rss_bytes']<=global_summary['peak_rss_bytes'],'row peak no greater than full observation peak')
        total+=summary['samples']
    need(global_summary['samples']==total+1 and
         global_summary['peak_rss_bytes']==report['sampled_tree_peak_bytes'],
         'global includes pre-worker observation and exact conservative sampled maximum')
    ordered=sorted(rows,key=lambda row:row['start_monotonic']);offset=1;events=[]
    for row in ordered:
        summary=row['process_observation']
        events.extend(dict(sample_index=offset+item['sample_index'],event=item['event'])
                      for item in summary['exit_boundary_evidence'])
        offset+=summary['samples']
    need(exact(events,report['process_observation']['exit_boundary_evidence']),
         'all global exit events equal original ordered child observations; no omitted nonpeak event')
    peak=report['process_observation']['peak_snapshot']
    need(exact(report['sampled_peak_process_rows'],peak['charged_rss_rows']), 'gate charged peak rows retained exactly')
    return dict(global_summary=global_summary,rows=len(rows),per_row_samples=total,
                all_sampling_history_replayed=False,independent_raw_closeout_validated_separately=True)


def persistent_doc(registry, expected, path=None):
    old.check_pin_shape(expected)
    need(Path(expected['path']).parent==CONTROL and
         (path is None or expected['path']==str(path)), 'same-round fixed control dependency required')
    return registry.doc(expected['path'],expected=expected)


def worker_summary(registry, row, *, operation='build'):
    need(operation in ('probe','build'),'exact worker evidence operation required')
    expected=row.get('log');path=CONTROL/('probe-worker-logs' if operation=='probe' else 'worker-logs')/(row['label']+'.log')
    need(type(expected) is dict and expected.get('path')==str(path),
         'fixed durable worker stdout path required')
    value,pin=registry.doc(path,expected=expected)
    need(pin['size_bytes']<16384 and type(value) is dict,'bounded exact worker stdout required')
    return value,pin


def resource_evidence(registry, gate, preparation, resources):
    operation=gate.get('operation');need(operation in ('probe','build'),'resource evidence operation required')
    claim_key='probe_claim_pin' if operation=='probe' else 'build_claim_pin'
    reports=gate.get('resource_report_pins')
    need(type(reports) is dict and set(reports)=={'before','after'},'both complete resource reports required')
    workers=gate['workers'];expected_workers=[];result={}
    for phase,row in zip(('before','after'),(workers[0],workers[-1])):
        label='resource-'+phase
        need(row.get('label')==label and row.get('role')=='resource-audit' and row.get('stage')==phase,
             'fixed ordered resource audit worker scope required')
        report,pin=persistent_doc(registry,reports[phase],resources.audit_report_path(operation,phase))
        same_pin(row['report_pin'],pin)
        resources.validate_audit_report(report,phase,gate['owner_started'],gate['source_pins'],operation=operation)
        validate_accounting_scope(report['resources'])
        same_pin(report['launch_pin'],gate[claim_key])
        need(exact(report.get('owner_pid'),gate.get('owner_pid')),'resource report build owner differs')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/('RESOURCE_'+operation.upper()+'_'+phase.upper()+'_JOB.json.gz'))
        same_pin(row['request_pin'],jp)
        expected=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(Path(resources.__file__).absolute()),'audit','--phase',phase,'--operation',operation,'--owner-start',repr(gate['owner_started'])],
            cwd=str(CONTROL),timeout_seconds=20)
        need(exact(job,expected),'resource audit job differs from fixed read-only invocation')
        summary,logpin=worker_summary(registry,row,operation=operation)
        need(summary.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and summary.get('phase')==phase and
             exact(summary.get('owner_started'),gate['owner_started']) and
             summary.get('source_closure_sha256')==hashlib.sha256(old.canonical(gate['source_pins'])).hexdigest() and
             exact(summary.get('forecast'),report['resources']['forecast']),
             'actual resource stdout differs from full retained report')
        same_pin(summary['report_pin'],pin)
        same_pin(summary['launch_pin'],gate[claim_key])
        need(summary.get('operation')==operation and exact(summary.get('owner_pid'),gate.get('owner_pid')) and summary.get('transport_started') is False,
             'resource stdout build owner/qualification differs')
        expected_workers.append(dict(**job,original_recipe_argv=job['argv'],plan_pin=row['plan_pin'],plan_index=0))
        result[phase]=dict(report_pin=pin,command_log_pin=logpin,job_pin=jp,
            whole_report_read=True,source_and_budget_checked=True,actual_stdout_bound_to_report=True,
            owner_started=gate['owner_started'],worker_budget=report['budget'])
    return result,expected_workers


def compiler_evidence(registry, gate, preparation, preparation_pin, *, jobs, order):
    """Close every request, completed-command prefix, state and emitted bundle."""
    stages=['prepare','metadata','libraries']+['next']*14+['final']
    workers=gate['workers'][1:-1]
    need(len(workers)==len(stages) and len(gate.get('compiler_bundle_pins',[]))==len(stages) and
         len(gate.get('request_pins',[]))==len(stages),'complete 18-stage build protocol required')
    issued=[];recipe_rows=[];worker_jobs=[];history=[];previous_state_pin=None
    final_state=None;evidence=[]
    for serial,(stage,row,bp,rp) in enumerate(zip(stages,workers,gate['compiler_bundle_pins'],gate['request_pins'])):
        label=f'worker-{serial:02d}-{stage}'
        need(row.get('label')==label and row.get('role')=='build-stage' and row.get('stage')==stage,
             'exact compiler preparation/finalization stage order required')
        request,request_pin=persistent_doc(registry,rp,CONTROL/f'REQUEST_{serial:02d}.json.gz')
        same_pin(row['request_pin'],request_pin)
        need(set(request)=={'schema','stage','owner_start','paths','tools','preparation_pin',
             'build_claim_pin','gc_qualification_pin','copy_qualification_pin','completed_commands_pin',
             'state_pin','bundle_path','state_path'} and
             request.get('schema')==REQUEST_SCHEMA and request.get('stage')==stage and
             exact(request.get('owner_start'),gate['owner_started']) and exact(request.get('paths'),PATHS) and
             exact(request.get('tools'),dict(aliases=preparation['tool_aliases'],pins=preparation['tool_pins'])),
             'request identity, shared clock or source scope differs')
        same_pin(request['preparation_pin'],preparation_pin)
        same_pin(request['build_claim_pin'],gate['build_claim_pin'])
        need(exact(request.get('gc_qualification_pin'),preparation['gc_qualification_pin']),
             'worker request must bind the same GC qualification')
        same_pin(request['copy_qualification_pin'],preparation['copy_qualification_pin'])
        need(exact(request.get('state_pin'),previous_state_pin),'worker state chain is not exact')
        completed,completed_pin=persistent_doc(registry,request['completed_commands_pin'],
            CONTROL/f'COMMANDS_{serial:02d}.json.gz')
        need(exact(completed,gate['commands'][:len(issued)]),'worker did not consume exact completed command prefix')
        need(request.get('bundle_path')==str(CONTROL/f'BUNDLE_{serial:02d}.json.gz') and
             request.get('state_path')==str(CONTROL/f'STATE_{serial:02d}.json.gz'),
             'fixed exclusive bundle/state publication paths required')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/f'WORKER_JOB_{serial:02d}.json.gz')
        expected_job=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(Path(worker.__file__).resolve()),'--request-pin',old.canonical(rp).decode()],
            cwd=str(CONTROL),timeout_seconds=20)
        need(exact(job,expected_job),'worker invocation is not its exact persistent request')
        worker_jobs.append(dict(**job,original_recipe_argv=job['argv'],plan_pin=row['plan_pin'],plan_index=0))
        bundle,bundle_pin=persistent_doc(registry,bp,request['bundle_path'])
        same_pin(row['report_pin'],bundle_pin)
        need(bundle.get('schema')==BUNDLE_SCHEMA and bundle.get('status')==WORKER_STATUS and
             bundle.get('stage')==stage and exact(bundle.get('owner_start'),gate['owner_started']) and
             bundle.get('source_manifest_sha256')==preparation['source_manifest_sha256'],
             'worker output bundle scope or shared clock differs')
        same_pin(bundle['request_pin'],request_pin)
        need(exact(bundle.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(bundle.get('gc_policy'),GC_POLICY),'worker bundle GC qualification/policy differs')
        same_pin(bundle['copy_qualification_pin'],preparation['copy_qualification_pin'])
        summary,logpin=worker_summary(registry,row)
        need(summary.get('status')==WORKER_STATUS and summary.get('stage')==stage and
             exact(summary.get('next_stage'),bundle.get('next_stage')) and
             summary.get('transport_executed') is False and summary.get('initialization_executed') is False,
             'actual build worker stdout differs from complete bundle')
        same_pin(summary['bundle_pin'],bundle_pin)
        need(exact(summary.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(summary.get('gc_policy'),GC_POLICY),'actual worker stdout GC qualification/policy differs')
        same_pin(summary['copy_qualification_pin'],preparation['copy_qualification_pin'])
        new_jobs=bundle.get('jobs')
        need(type(new_jobs) is list and exact(new_jobs,jobs[len(issued):len(issued)+len(new_jobs)]),
             'worker argv does not match independently reconstructed frozen recipe')
        # Exact phase sizes prevent a worker from moving compilation before
        # metadata/resource completion or issuing jobs after finalization.
        need(exact(new_jobs,phase_jobs(jobs)[serial]),'compiler job bundle phase cardinality/order differs')
        for index,planned in enumerate(new_jobs):
            recipe_rows.append(dict(**planned,plan_pin=bp,plan_index=index))
        issued.extend(new_jobs)
        state,state_pin=persistent_doc(registry,bundle['state_pin'],request['state_path'])
        validate_stage_completion(serial,state,bundle)
        history.append(dict(stage=stage,request_pin=rp,completed_commands_pin=request['completed_commands_pin'],
                            previous_state_pin=previous_state_pin))
        need(state.get('schema')==STATE_SCHEMA and type(state.get('owner_pid')) is int and
             state['owner_pid']==gate['owner_pid'] and
             exact(state.get('owner_start'),gate['owner_started']) and exact(state.get('paths'),PATHS) and
             state.get('source_manifest_sha256')==preparation['source_manifest_sha256'] and
             exact(state.get('issued_jobs'),issued) and exact(state.get('stage_history'),history) and
             exact(state.get('order'),order) and exact(state.get('env'),bundle.get('env')) and
             exact(state.get('next_stage'),stages[serial+1] if serial+1<len(stages) else None) and
             exact(bundle.get('next_stage'),state.get('next_stage')),'full worker state chain differs')
        same_pin(state['preparation_pin'],preparation_pin)
        same_pin(state['build_claim_pin'],gate['build_claim_pin'])
        need(exact(state.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(state.get('gc_policy'),GC_POLICY) and
             exact(state['report'].get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(state['report'].get('gc_policy'),GC_POLICY),'state/build-report GC lineage differs')
        for key,value in worker.observer_fields(preparation).items():
            need(exact(state['report'].get(key),value), 'worker state observer qualification: '+key)
        same_pin(state['copy_qualification_pin'],preparation['copy_qualification_pin'])
        same_pin(state['report']['copy_qualification_pin'],preparation['copy_qualification_pin'])
        manifest_pin=state['installed_libraries_pin']
        old.check_pin_shape(manifest_pin)
        need(manifest_pin['path']==preparation['installed_libraries_pin']['path'],
             'fixed actual installed-library manifest required')
        same_pin(state['report']['installed_libraries_pin'],manifest_pin)
        same_pin(bundle['installed_libraries_pin'],manifest_pin)
        same_pin(summary['installed_libraries_pin'],manifest_pin)
        if final_state is not None:same_pin(manifest_pin,final_state['installed_libraries_pin'])
        need(all(state['env'].get(k)=='1' for k in
             ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')),
             'worker emitted a multithread compiler environment')
        if serial==17:
            need(exact(state['report']['commands'],gate['commands']) and state['runtime_index']==7,
                 'final complete worker report differs')
            same_pin(bundle['candidate_manifest_pin'],gate['candidate_manifest_pin'])
            need(exact(gate.get('final_worker_summary'),summary),'final actual worker summary differs')
        previous_state_pin=bundle['state_pin'];final_state=state
        evidence.append(dict(request_pin=request_pin,completed_commands_pin=completed_pin,
            job_pin=jp,bundle_pin=bundle_pin,state_pin=state_pin,command_log_pin=logpin))
    need(exact(issued,jobs),'exact complete independent forward recipe closure required')
    # Prove each worker precedes its own commands and follows every consumed
    # command, in addition to the global no-overlap timeline check.
    for row,entry in zip(workers,evidence):
        completed,_=registry.doc(entry['completed_commands_pin']['path'],expected=entry['completed_commands_pin'])
        if completed:need(completed[-1]['end_monotonic']<=row['start_monotonic'],
                          'worker starts before consumed native command cleanup')
        emitted=[r for r in gate['commands'] if r['plan_pin']['path']==entry['bundle_pin']['path']]
        if emitted:need(row['end_monotonic']<=emitted[0]['start_monotonic'],
                       'compiler starts before heavy worker cleanup')
    return recipe_rows,worker_jobs,evidence,final_state



def independent_recipe(registry, preparation, manifest, changed):
    graph = recipe.topology(manifest, changed, MODE)
    order = [str(Path(PATHS['build'])/'source'/name) for name in graph['overlay_order']]
    tools = preparation['tool_aliases']
    jobs = worker.historical.metadata_jobs(tools, PATHS['build'])
    jobs += worker.historical.compilation_jobs(manifest, tools, PATHS['build'], order, tools['python'])
    for index, name in enumerate(worker.RUNTIME_ORDER):
        job = worker.historical.dependency_job(tools, PATHS['build'], index)
        jobs.append(job)
        path = Path(PATHS['candidate'])/'logs'/(job['label']+'.log')
        expected = registry.add(path)
        need(expected['size_bytes'] < old.MIB, 'bounded permanent otool output')
        raw = path.read_bytes()
        need(hashlib.sha256(raw).hexdigest() == expected['sha256'], 'persistent otool bytes changed')
        jobs.extend(recipe.closure_jobs(tools, PATHS['build'], index, raw.decode('utf-8')))
    phase_jobs(jobs)
    return jobs, order


def runtime_header_role(name, file_size, read_at):
    """Bounded thin/FAT Mach-O arm64 shape; signature/loading stays separate."""
    need(name in RUNTIME_NAMES and type(file_size) is int and file_size >= 32, 'known runtime role and size')
    head = read_at(0, min(file_size, 32))
    need(type(head) is bytes and len(head) >= 8, 'complete runtime magic')
    offset, size = 0, file_size
    magic = struct.unpack('>I', head[:4])[0]
    if magic in (0xcafebabe, 0xcafebabf):
        count = struct.unpack('>I', head[4:8])[0]
        width = 20 if magic == 0xcafebabe else 32
        need(1 <= count <= 16 and 8+width*count <= file_size, 'bounded FAT architecture table')
        table = read_at(8, width*count)
        need(type(table) is bytes and len(table) == width*count, 'complete FAT architecture table')
        slices, arm = [], []
        for index in range(count):
            row = table[index*width:(index+1)*width]
            if width == 20:
                cpu, subtype, start, length, align = struct.unpack('>5I', row)
            else:
                cpu, subtype, start, length, align, reserved = struct.unpack('>IIQQII', row)
                need(reserved == 0, 'FAT64 reserved field')
            need(align <= 31 and start >= 8+width*count and start % (1 << align) == 0 and
                 length >= 32 and start+length <= file_size, 'bounded aligned Mach-O slice')
            slices.append((start, start+length))
            if cpu == 0x0100000c: arm.append((start, length))
        slices.sort()
        need(all(a[1] <= b[0] for a,b in zip(slices,slices[1:])) and len(arm) == 1,
             'one unambiguous nonoverlapping arm64 slice')
        offset, size = arm[0]
    header = read_at(offset, 32)
    need(type(header) is bytes and len(header) == 32, 'complete arm64 Mach-O64 header')
    native_magic, cpu, subtype, kind, commands, command_bytes, flags, reserved = struct.unpack('<8I', header)
    wanted = 6 if name.startswith('lib/') else 2
    need(native_magic == 0xfeedfacf and cpu == 0x0100000c and kind == wanted and reserved == 0 and
         commands > 0 and command_bytes >= 8*commands and 32+command_bytes <= size,
         'actual arm64 dylib/executable role and bounded load commands')
    return dict(role='dylib' if wanted == 6 else 'executable', architecture='arm64',
                container='fat' if offset else 'thin', slice_offset=offset, slice_bytes=size)


def runtime_inventory(registry, candidate):
    rows, headers = {}, {}
    inventory = candidate['inventory']
    for name in RUNTIME_NAMES:
        path = Path(PATHS['candidate'])/name
        expected = inventory[name]
        need(expected['path'] == str(path), 'permanent exact runtime path')
        current = registry.add(path, expected=expected)
        with path.open('rb') as stream:
            def read_at(offset, count):
                stream.seek(offset); raw = stream.read(count); registry.check(); return raw
            headers[name] = runtime_header_role(name, current['size_bytes'], read_at)
        registry.add(path, expected=current)
        rows[name] = current
    return rows, headers


def register_pin_tree(registry, value):
    """Only explicit permanent dependencies; a temporary pin is a refusal."""
    if type(value) is dict:
        if set(value) in (old.PIN_KEYS, old.COMPACT_KEYS):
            registry.add(value['path'], expected=value)
        else:
            for item in value.values(): register_pin_tree(registry, item)
    elif type(value) in (list, tuple):
        for item in value: register_pin_tree(registry, item)


def validate_frozen_boundary(value, sources, bridge, anchors, preparation):
    """Recheck sealed retry boundaries without opening historical temporary files."""
    need(value.get('schema')==preparation_module.BASELINE_SCHEMA and
         value.get('status')==preparation_module.BASELINE_STATUS and
         value.get('transport_started') is False and value.get('compiler_started') is False and
         exact(value.get('source_pins'),sources) and value.get('source_closure_sha256')==digest(sources),
         'persistent complete retry build boundary')
    retained=value.get('bridge_pins')
    need(type(retained) is dict and exact({p['path']:p for p in retained.values()},anchors) and
         exact(value.get('root_paths'),bridge['root_paths']) and len(value['root_paths'])==225,
         'all conserved parent roots and actual clean296 proof')
    need(exact(value.get('failure_boundary_pin'),anchors[str(proposal.BASELINE)]) and
         exact(value.get('accounting_paths'),proposal.ACCOUNTING_PATHS) and
         exact(value.get('paths'),PATHS), 'retained failure and new child execution identity')
    for field in ('authorization_pin','tool_pins','tool_aliases','environment'):
        need(exact(value.get(field),preparation.get(field)), 'build boundary identity: '+field)
    outside=value.get('execution_outside_snapshot')
    need(type(outside) is dict and set(outside)=={'build','control'}, 'both parent source debts')
    for role,row in outside.items():
        need(row['root']==proposal.ACCOUNTING_PATHS[role] and row['mutable_children']==['REBUILD_02'] and
             row['append_only'] is False, 'only one child execution directory may grow')
        for name,p in row['files'].items():
            relative=shared.relative_name(name);validate_historical_pin(p)
            need(p['path']==str(Path(row['root'])/relative) and
                 not Path(relative).is_relative_to('REBUILD_02'), 'original parent source debt is outside new execution child')
    effective=proposal.execution_budget(outside)
    for key,wanted in effective.items():
        need(exact(value.get(key),wanted) and exact(preparation.get(key),wanted), 'exact remaining child envelope '+key)
    original_export=bridge['boundaries']['export']
    relative=str(proposal.EXPORT_MANIFEST.relative_to(Path(PATHS['export'])))
    need(exact(value.get('readonly_export_pin'),original_export['files'][relative]) and
         exact(value['readonly_export_pin'],preparation.get('readonly_export_pin')),
         'readonly export manifest matches sealed original file identity')
    retained_usage=value.get('retained')
    need(type(retained_usage) is dict and retained_usage.get('old_root_count')==225 and
         retained_usage.get('all_original_roots_and_reserves_retained') is True and
         retained_usage.get('readonly_export_unchanged') is True and
         retained_usage.get('failed_boundary_sha256')==digest(bridge['boundaries']) and
         exact(retained_usage.get('original_retained'),bridge['clean_report']['resources']['retained']),
         'complete failure evidence and old reservations retain their original scope')
    validate_execution_scope(value,preparation)
    preparation_module.validate_budget(value['budget'])
    return value

def frozen_evidence(check=lambda: None):
    sources, anchors = current_sources(check)
    registry = Registry(check, forbidden_roots=(PATHS['export'], proposal.ACCOUNTING_PATHS['build']))
    for name, expected in sources.items(): registry.add(name, expected=expected, source=True)
    bridge, bridge_pin = registry.doc(proposal.BASELINE, expected=anchors[str(proposal.BASELINE)])
    registry.doc(proposal.BASELINE_TOOL, expected=anchors[str(proposal.BASELINE_TOOL)])
    for name,p in anchors.items():registry.add(name,expected=p)
    clean=bridge['clean_report']
    for key in ('failure_gate_pin','failure_tool_pin','failure_readback_pin','failure_readback_tool_pin'):
        expected=clean[key];registry.add(expected['path'],expected=expected)
    for role in ('control','backup'):
        for expected in bridge['boundaries'][role]['files'].values():
            registry.add(expected['path'],expected=expected)
    baseline, baseline_pin = registry.doc(preparation_module.BASELINE)
    preparation, preparation_pin = registry.doc(C/'PREPARATION_BUILD.json.gz')
    preparation_module.validate_preparation_shape(preparation)
    need(exact(preparation['source_pins'], sources), 'prepared/source closure identity')
    validate_frozen_boundary(baseline, sources, bridge, anchors, preparation)
    validate_environment(preparation['environment'], environment())
    auth, auth_pin = registry.doc(C/'RESOURCE_AUTHORIZATION.json.gz', expected=preparation['authorization_pin'])
    preparation_module.validate_authorization(auth)
    need(auth['user_statement'].strip() and
         exact(auth['source_pins'], sources), 'actual scoped authority binds current complete implementation')
    prep_resources, prep_resources_pin = registry.doc(preparation_module.operation_path('RESOURCES','build'),
        expected=preparation['resource_report_pin'])
    preparation_module.validate_resources(prep_resources, operation='build', phase='prepare',
        owner_started=preparation['owner_started'], source_pins=sources)
    same_pin(prep_resources['baseline_pin'], baseline_pin)
    need(exact(prep_resources['retained'], baseline['retained']), 'all old225 parent roots unchanged at preparation')
    need(prep_resources['status'] == 'PASS_PREPARATION_RESOURCES' and
         prep_resources['authorization_checked'] is True and exact(prep_resources['authorization_pin'], auth_pin) and
         exact(prep_resources['forecast'], preparation['measured']), 'actual prepared full resource authority')
    qualifications = preparation_module.qualification_evidence(sources, check)
    for key, expected in qualifications.items():
        need(exact(preparation[key], expected) and exact(prep_resources[key], expected), 'same persisted qualification '+key)
    register_pin_tree(registry, qualifications)
    for field in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):
        registry.doc(preparation[field]['path'], expected=preparation[field])
    gate, gate_pin = registry.doc(C/'BUILD_GATE.json.gz')
    tool, tool_pin = registry.doc(C/'BUILD_TOOL_RETURN.json')
    terminal = validate_build_terminal(tool, gate_pin, gate)
    same_pin(gate['preparation_pin'], preparation_pin)
    claim, claim_pin = persistent_doc(registry, gate['build_claim_pin'], C/'BUILD_LAUNCH.json.gz')
    preparation_module.validate_launch(claim, operation='build', owner_started=gate['owner_started'],
        owner_pid=gate['owner_pid'], preparation_pin=preparation_pin)
    validate_execution_scope(claim,preparation)
    need(claim['source_closure_sha256'] == preparation['source_closure_sha256'] and
         exact(claim['environment'], preparation['environment']), 'launch exact source and Host binding')
    directory = Path(PATHS['candidate'])
    candidate, cp = registry.doc(directory/'candidate_manifest.json')
    manifest, changed, proof = recipe.source_plan(MODE)
    need(candidate['schema'] == worker.CANDIDATE_SCHEMA and candidate['status'] == worker.CANDIDATE_STATUS and
         exact(candidate['protocol'], recipe.protocol(MODE)) and exact(candidate['qualification'], worker.QUALIFICATION) and
         exact(candidate['source_derivation'], proof) and exact(candidate['provenance_pins'], sources) and
         candidate['temporary_build_tree_required'] is False and
         candidate['build_report_temporary_paths_are_historical_only'] is True, 'new compiled-only permanent candidate')
    for key,value in worker.observer_fields(preparation).items():
        need(exact(candidate.get(key),value), 'permanent candidate uses the admitted observer: '+key)
    same_pin(gate['candidate_manifest_pin'], cp)
    build, build_pin = registry.doc(directory/'build_report.json', expected=candidate['inventory']['build_report.json'])
    need(build['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and build['mode'] == MODE and
         build['transport_executed'] is False and exact(build['protocol'], candidate['protocol']) and
         build['historical_binary_byte_identical_claim'] is False and build['no_new_cross_path_object_equivalence_claim'] is True and
         exact(build['commands'], [worker.permanent_command(row) for row in gate['commands']]), 'complete actual candidate command report')
    worker.validate_permanent_report(build)
    manifest_digest = recipe.sha_bytes(recipe.canonical(manifest))
    need(gate['source_manifest_sha256'] == preparation['source_manifest_sha256'] ==
         build['source_manifest']['sha256'] == manifest_digest, 'complete actual terminal source manifest')
    for field in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):
        same_pin(build[field], preparation[field])
    need(exact(build['gc_policy'], GC_POLICY), 'qualified compilation GC unchanged')
    for row in gate['commands']:
        archived = row['log']; name = 'logs/'+row['label']+'.log'
        need(archived['path'] == str(Path(PATHS['build'])/'logs'/(row['label']+'.log')), 'historical native log path')
        current = registry.add(directory/name, expected=candidate['inventory'][name])
        need(all(current[k] == archived[k] for k in ('size_bytes','sha256')), 'retained native raw log bytes')
    jobs, order = independent_recipe(registry, preparation, manifest, changed)
    audits, audit_jobs = resource_evidence(registry, gate, preparation, preparation_module)
    recipe_rows, worker_jobs, chain, final_state = compiler_evidence(registry, gate, preparation,
        preparation_pin, jobs=jobs, order=order)
    need(exact(worker.permanent_report(final_state['report']), build), 'final signed state equals exact permanent observation digest projection')
    native = validate_supervisor(gate, preparation, manifest, recipe_rows=recipe_rows,
        expected_workers=[audit_jobs[0], *worker_jobs, audit_jobs[1]], overlay_order=order)
    need(all(row['owner_pid'] == claim['owner_pid'] for row in (*gate['commands'], *gate['workers'])),
         'one original owner for every compiler/worker')
    runtime, headers = runtime_inventory(registry, candidate)
    need(set(build['runtime_files']) == set(runtime), 'seven retained runtime roles')
    for name, expected in build['runtime_files'].items():
        need(expected['path'] == str(Path(PATHS['build'])/'runtime'/name) and
             all(expected[k] == runtime[name][k] for k in ('size_bytes','sha256')), 'runtime raw bytes preserved')
    for role, expected in preparation['tool_pins'].items():
        registry.add(expected['path'], expected=expected, tool=True)
        need(str(Path(preparation['tool_aliases'][role]).resolve(strict=True)) == expected['path'], 'current tool alias')
    registry.recheck()
    compiled = dict(status='PASS_COMPLETE_COMPILED_TERMINAL_PROOF_NO_TRANSPORT',
        actual_build_terminal=terminal, actual_build=native, source_count=SOURCE_COUNT,
        source_rows=len(manifest['sources']), unique_source_files=len({r['path'] for r in manifest['sources']}),
        resource_audits=audits, compiler_evidence=chain, runtime_headers=headers,
        independent_recipe_sha256=digest(jobs), source_manifest_sha256=manifest_digest,
        temporary_build_paths_read=False, execution_admitted=False, transport_authorized=False,
        physical_equivalence_claimed=False, scientific_acceptance='INDETERMINATE')
    return dict(baseline=baseline, baseline_pin=baseline_pin, bridge=bridge,
        bridge_pins={p['path']:p for p in anchors.values()}, qualifications=qualifications,
        preparation=preparation, preparation_pin=preparation_pin,
        build_result=gate, build_result_pin=gate_pin, build_tool=tool, build_tool_pin=tool_pin,
        runtime_inventory=runtime, compiled_proof=compiled, evidence_pins=dict(registry.pins))


def full_resources(check=lambda: None, *, owner_started):
    value = proposal.collect(check, owner_started=owner_started)
    value.update(schema=SCHEMA, status=STATUS)
    return validate_resources(value)


def validate_resources(value):
    need(value.get('schema')==SCHEMA and value.get('status')==STATUS,
         'complete readonly current libproc resource audit')
    underlying=dict(value,schema=proposal.SCHEMA,status=proposal.STATUS)
    proposal.validate_collected(underlying)
    validate_accounting_scope(value)
    return value


def publish(path, value, check=lambda: None):
    path = Path(path)
    allowed = {'HOST_BINDING.json.gz','HOST_BINDING_AUTHORIZATION.json.gz',
        'HOST_BINDING_PREPARE.json.gz','HOST_BINDING_READONLY.json.gz','HOST_BINDING_RESOURCES.json.gz'}
    need(path.parent == C and (path.name in allowed or
         any(path.name.startswith(prefix) and path.name.endswith('.json.gz') for prefix in
             ('HOST_BINDING_TEST_', 'HOST_BINDING_PREPARE_', 'HOST_BINDING_READONLY_', 'HOST_BINDING_FINAL_'))),
         'fixed terminal Host-only evidence publication')
    return preparation_module.publish(path, value, check)

