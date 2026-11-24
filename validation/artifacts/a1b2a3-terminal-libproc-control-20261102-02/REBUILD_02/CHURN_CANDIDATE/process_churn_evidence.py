"""Independent, process-free readback of the bounded churn candidate.

Stored rows can prove arithmetic and internal consistency, not authenticate
native calls, grant a build attempt, or replay unretained observations.
"""
from __future__ import annotations
import importlib.util
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[5]
FROZEN_SOURCE = ROOT / 'validation/artifacts/a1b2a3-terminal-libproc-control-20261102-02/REBUILD_CANDIDATE_V3/process_exit_observer.py'
_spec = importlib.util.spec_from_file_location('_spot_r3_exit_events_churn_reader', FROZEN_SOURCE)
frozen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = frozen
_spec.loader.exec_module(frozen)
Refusal = frozen.Refusal
RSS_LIMIT, MAX_BATCHES, MAX_EXIT_EVENTS = 512 * 2**20, 3, 16
SCHEMA = 'SPOT_PROCESS_CHURN_BOUNDARY_EVIDENCE_V1'
SOURCE_COUNT = 338
CORE_METRICS = {'list_calls', 'task_calls', 'kill0_checks', 'batches',
                'instability_retries', 'gone_retries', 'confirmed_exit_repairs'}
SUCCESS_METRICS = CORE_METRICS | {'elapsed_seconds', 'exit_boundary_events',
    'exit_boundary_pending_rescans', 'exit_boundary_yield_seconds'}
TASK_FIELDS = {'pid', 'ppid', 'pgid', 'uid', 'ruid', 'start_sec', 'start_usec', 'resident_bytes'}
PROOF_FIELDS = TASK_FIELDS | {'identity', 'rss_observed_bytes', 'charged_bytes', 'charged_kib',
                            'current', 'disappearance_independently_confirmed'}
SNAPSHOT_FIELDS = {'rows', 'identities', 'observed_identities', 'charged_rss_rows', 'metrics',
    'retries', 'retry_reasons', 'confirmed_gone', 'gone_evidence', 'owner_pid', 'active_pgid',
    'direct_pid', 'group_members', 'children', 'rss_bytes', 'current_rows_rss_bytes',
    'rss_raw_max_sum_bytes', 'rss_rounding', 'observation_is_not_atomic',
    'two_complete_closures_verified', 'final_identity_membership_verified',
    'child_process_started', 'group_cleanup_modified', 'execution_admitted',
    'exit_boundary_evidence', 'repair_records'}


def need(condition, message):
    if not condition:
        raise Refusal(message)


def integer(value, minimum=0):
    need(type(value) is int and value >= minimum, 'exact bounded nonnegative integer')
    return value


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    except (TypeError, ValueError) as error:
        raise Refusal('finite JSON evidence required') from error


def same(left, right):
    return canonical(left) == canonical(right)


def _partial(value):
    """Recompute failure/event charges without requiring them below the limit."""
    need(type(value) is dict and set(value) == {'charged_rss_rows', 'identities', 'rss_bytes'},
         'complete partial RSS shape')
    rows, proofs = value['charged_rss_rows'], value['identities']
    need(type(rows) is list and type(proofs) is dict, 'partial rows and identities')
    seen = []
    for row in rows:
        need(type(row) in (list, tuple) and len(row) == 4 and
             all(type(v) is int and v >= 0 for v in row) and row[0] > 0 and row[2] > 0,
             'partial row exact PID/parent/group/KiB')
        pid = row[0]; seen.append(pid)
        proof = proofs.get(str(pid))
        need(type(proof) is dict and set(proof) == {'identity', 'rss_observed_bytes', 'charged_bytes'},
             'partial complete identity/RSS proof')
        identity, readings = proof['identity'], proof['rss_observed_bytes']
        need(type(identity) is list and len(identity) == 5 and identity[0] == pid and
             all(type(v) is int and v >= 0 for v in identity) and identity[4] < 1000000,
             'partial original PID/start identity')
        need(type(readings) is list and readings and
             all(type(v) is int and 0 <= v < 2**64 for v in readings), 'partial exact RSS readings')
        need(type(proof['charged_bytes']) is int and proof['charged_bytes'] == max(readings) and
             row[3] == (max(readings) + 1023)//1024, 'partial conservative ceiling RSS')
    need(seen == sorted(set(seen)) and set(proofs) == {str(pid) for pid in seen},
         'ordered unique complete partial PID map')
    need(type(value['rss_bytes']) is int and value['rss_bytes'] == sum(row[3]*1024 for row in rows),
         'partial RSS exact conservative sum')
    return value


def _events(events, *, complete, owner_pid=None, direct_pid=None):
    # This frozen pure validator authenticates no system calls and imports no
    # resource collector. New batch/repair/identity relationships are below.
    frozen.validate_exit_boundary_evidence(events, complete=complete)
    prior_batch = 0; prior_start = -1; pending_batches = set()
    for event in events:
        start, end = event['started_monotonic'], event['finished_monotonic']
        need(finite(start) and finite(end) and max(0, prior_start) <= start <= end,
             'finite ordered event clock')
        need(prior_batch <= event['batch'], 'ordered event outer batches')
        prior_batch, prior_start = event['batch'], start
        need(owner_pid is None or event['pid'] != owner_pid, 'owner cannot disappear')
        if direct_pid is not None and event['pid'] == direct_pid:
            need(type(event['raw_exit']) is dict, 'direct boundary retains raw wait evidence')
        resolution = event['resolution']
        if resolution is not None:
            need(finite(resolution['monotonic']) and resolution['monotonic'] >= start,
                 'finite resolution clock')
        if event['decision'] == 'PENDING_RESCAN':
            need(event['batch'] not in pending_batches, 'pending boundary consumes an outer batch')
            pending_batches.add(event['batch'])
        _partial(event['partial_observed'])
    return events


def _repairs(metrics, events, records, *, complete):
    need(type(metrics) is dict and set(metrics) == (SUCCESS_METRICS if complete else CORE_METRICS),
         'complete new observer metrics')
    for name in CORE_METRICS:
        integer(metrics[name])
    batches = metrics['batches']
    need((1 <= batches <= MAX_BATCHES if complete else 0 <= batches <= MAX_BATCHES) and
         metrics['gone_retries'] == 0, 'confirmed exits consume no uncertain batch')
    need(all(event['batch'] <= batches for event in events), 'events fit actual outer batches')
    confirmed = [event for event in events if event['decision'] == 'CONFIRMED_GONE']
    expected = [dict(event_seq=e['seq'], batch=e['batch'], pid=e['pid'], restart_from='first_closure')
                for e in confirmed]
    need(type(records) is list and same(records, expected) and
         metrics['confirmed_exit_repairs'] == len(records) <= MAX_EXIT_EVENTS,
         'every confirmed absence has exactly one complete-pass restart record')
    need(metrics['kill0_checks'] >= sum(len(e['kill0']) for e in events),
         'all independent existence operations counted')
    if complete:
        need(metrics['instability_retries'] == batches - 1, 'successful uncertain batch arithmetic')
        pending = sum(e['decision'] == 'PENDING_RESCAN' for e in events)
        yields = sum(e['decision'] == 'PENDING_RESCAN' and e['batch'] < MAX_BATCHES for e in events)
        need(all(e['batch'] < batches for e in events if e['decision'] == 'PENDING_RESCAN'),
             'pending cannot finish in the same uncertain batch')
        need(integer(metrics['exit_boundary_events']) == len(events) and
             integer(metrics['exit_boundary_pending_rescans']) == pending and
             finite(metrics['exit_boundary_yield_seconds']) and
             abs(metrics['exit_boundary_yield_seconds'] - .002*yields) <= 1e-12,
             'exact complete event and bounded-yield accounting')
        need(finite(metrics['elapsed_seconds']) and 0 <= metrics['elapsed_seconds'] < 300,
             'original bounded observation clock')
    else:
        need(metrics['instability_retries'] in ({0} if batches == 0 else {batches-1, batches}),
             'refusal retains unfinished final batch without inventing a pass')
    return confirmed


def validate_snapshot(value, *, owner_pid, direct_pid=None, uid=None, ruid=None):
    """Validate a retained successful snapshot; never confer native authority."""
    integer(owner_pid, 1)
    if direct_pid is not None:
        integer(direct_pid, 1); need(direct_pid != owner_pid, 'distinct direct child')
    need(type(value) is dict and set(value) == SNAPSHOT_FIELDS, 'exact complete churn snapshot')
    need(value['owner_pid'] == owner_pid and type(value['owner_pid']) is int and
         value['direct_pid'] == direct_pid and
         (direct_pid is None or type(value['direct_pid']) is int), 'same owner and direct child')
    for name in ('two_complete_closures_verified', 'final_identity_membership_verified', 'observation_is_not_atomic'):
        need(value[name] is True, 'complete pass qualification: ' + name)
    for name in ('child_process_started', 'group_cleanup_modified', 'execution_admitted'):
        need(value[name] is False, 'readback cannot launch or admit: ' + name)
    need(value['rss_rounding'] == 'ceil_each_process_bytes_to_KiB', 'original per-PID conservative rounding')
    events = _events(value['exit_boundary_evidence'], complete=True, owner_pid=owner_pid, direct_pid=direct_pid)
    confirmed = _repairs(value['metrics'], events, value['repair_records'], complete=True)
    need(integer(value['retries']) == value['metrics']['instability_retries'], 'outer retries exact')
    reasons = value['retry_reasons']
    need(type(reasons) is list and len(reasons) == value['retries'] and
         all(type(r) is dict and set(r) == {'kind', 'message'} and r['kind'] == 'membership_instability' and
             type(r['message']) is str and r['message'] for r in reasons), 'one retained reason per uncertain batch')
    gone = [e['pid'] for e in confirmed]
    need(len(gone) == len(set(gone)) and same(value['confirmed_gone'], gone), 'ordered unique confirmed absences')
    observations, current = value['observed_identities'], value['identities']
    need(type(observations) is dict and type(current) is dict and str(owner_pid) in current and
         set(current) <= set(observations) and len(observations) <= 4096, 'complete bounded current and charged PID maps')
    charged = []; rows = []; raw_total = 0; identities = set()
    for key, proof in observations.items():
        need(type(proof) is dict and set(proof) == PROOF_FIELDS and
             type(key) is str and key == str(proof['pid']), 'exact path-keyed process proof')
        for field in TASK_FIELDS | {'charged_bytes', 'charged_kib'}:
            integer(proof[field])
        need(proof['pid'] > 0 and proof['pgid'] > 0 and proof['start_usec'] < 1000000 and
             proof['resident_bytes'] < 2**64, 'bounded actual task identity')
        ident = [proof[k] for k in ('pid', 'uid', 'ruid', 'start_sec', 'start_usec')]
        need(same(proof['identity'], ident), 'PID start and owner identity immutable')
        if uid is not None: need(type(uid) is int and proof['uid'] == uid, 'bound effective UID')
        if ruid is not None: need(type(ruid) is int and proof['ruid'] == ruid, 'bound real UID')
        identities.add((proof['uid'], proof['ruid']))
        readings = proof['rss_observed_bytes']
        need(type(readings) is list and readings and all(type(v) is int and 0 <= v < 2**64 for v in readings),
             'all original RSS readings retained')
        need(proof['resident_bytes'] == readings[-1] and proof['charged_bytes'] == max(readings) and
             proof['charged_kib'] == (max(readings)+1023)//1024, 'RSS maximum and upward KiB arithmetic')
        active = key in current
        need(proof['current'] is active and proof['disappearance_independently_confirmed'] is (proof['pid'] in gone),
             'current FD set distinct from historical charged observations')
        need(not active or proof['pid'] not in gone, 'confirmed absent PID cannot reappear')
        row = [proof[k] for k in ('pid', 'ppid', 'pgid', 'charged_kib')]
        charged.append(row); raw_total += proof['charged_bytes']
        if active:
            need(same(current[key], proof), 'current proof retained in full charged history'); rows.append(row)
    charged.sort(); rows.sort()
    need(len(identities) == 1 and same(value['rows'], rows) and same(value['charged_rss_rows'], charged),
         'full same-UID current and conservative row sets')
    rss, current_rss = sum(row[3]*1024 for row in charged), sum(row[3]*1024 for row in rows)
    need(integer(value['rss_bytes']) == rss < RSS_LIMIT and integer(value['current_rows_rss_bytes']) == current_rss and
         integer(value['rss_raw_max_sum_bytes']) == raw_total, 'strict 512 MiB full charged union and exact totals')
    for event in events:
        part = event['partial_observed']
        need(part['rss_bytes'] <= rss, 'earlier partial RSS retained')
        prior = event['prior_identity']; observed = observations.get(str(event['pid']))
        if observed is not None and prior is not None:
            need(same(prior, observed['identity']), 'boundary PID identity cannot change')
        for key, proof in part['identities'].items():
            final = observations.get(key)
            need(type(final) is dict and same(proof['identity'], final['identity']) and
                 proof['charged_bytes'] <= final['charged_bytes'] and
                 final['rss_observed_bytes'][:len(proof['rss_observed_bytes'])] == proof['rss_observed_bytes'],
                 'partial identities and every earlier reading remain charged')
        resolution = event['resolution']
        if resolution['kind'] == 'READABLE_TASK':
            need(observed is not None and same(resolution['identity'], observed['identity']),
                 'resolved PID has preserved observed identity')
    pgid = value['active_pgid']
    need(pgid is None or type(pgid) is int and pgid > 0, 'optional owned active group')
    if direct_pid is not None: need(pgid == direct_pid, 'direct launch owns its process group')
    selected = {owner_pid} | {row[0] for row in rows if row[2] == pgid}
    while True:
        expanded = selected | {row[0] for row in rows if row[1] in selected}
        if expanded == selected: break
        selected = expanded
    need(selected == {r[0] for r in rows}, 'complete owner descendants and active-group union')
    need(same(value['group_members'], sorted(r[0] for r in rows if r[2] == pgid)), 'exact active group list')
    children = {str(r[0]): sorted(other[0] for other in rows if other[1] == r[0]) for r in rows}
    need(same(value['children'], children), 'all current PPID relations enumerated')
    raw = value['gone_evidence']
    need(type(raw) is dict and set(raw) <= ({str(direct_pid)} if direct_pid is not None else set()),
         'only actual direct wait can be owned')
    if direct_pid is not None and str(direct_pid) not in current:
        need(direct_pid in gone and str(direct_pid) in raw, 'missing direct PID needs confirmed absence and raw reap')
        frozen.old.validate_reaped(raw[str(direct_pid)], direct_pid)
        matching = [e for e in confirmed if e['pid'] == direct_pid]
        need(len(matching) == 1 and same(matching[0]['raw_exit'], raw[str(direct_pid)]), 'same original direct raw wait')
    elif direct_pid is not None:
        need(current[str(direct_pid)]['ppid'] == owner_pid and not raw, 'live direct belongs to original owner')
    return dict(status='PASS_STORED_CHURN_SNAPSHOT', rss_bytes=rss, current_rss_bytes=current_rss,
        batches=value['metrics']['batches'], confirmed_exit_repairs=len(gone), current_pids=len(rows),
        charged_pids=len(charged), native_authenticated=False, execution_admitted=False,
        all_sampling_history_replayed=False)


def _digest(value):
    need(type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value),
         'lowercase SHA256 digest')


def _capacity(value):
    fields = {'schema', 'status', 'complete', 'cause', 'required_bytes', 'maximum_bytes',
        'exit_boundary_evidence_complete', 'repair_records_complete', 'repair_records_count',
        'pending_pids_count', 'pending_pids_sha256', 'partial_observed', 'metrics'}
    need(set(value) == fields and len(canonical(value)) <= 65536 and
         value['exit_boundary_evidence_complete'] is False and value['repair_records_complete'] is False and
         integer(value['maximum_bytes']) == 65536 and integer(value['required_bytes']) > 65536,
         'capacity failure is explicitly bounded and incomplete')
    cause = value['cause']
    need(type(cause) is dict and set(cause) == {'type','message','message_truncated','message_bytes','message_sha256'} and
         type(cause['type']) is str and cause['type'] and type(cause['message']) is str and
         len(cause['message']) <= 512 and type(cause['message_truncated']) is bool,
         'bounded original cause and full-message digest')
    message = cause['message'].encode('utf-8'); _digest(cause['message_sha256'])
    need(integer(cause['message_bytes']) >= len(message), 'cause original byte count')
    if cause['message_truncated']:
        need(len(cause['message']) == 512 and cause['message_bytes'] > len(message), 'explicitly truncated cause')
    else:
        need(cause['message_bytes'] == len(message) and
             cause['message_sha256'] == hashlib.sha256(message).hexdigest(), 'untruncated cause digest')
    _digest(value['pending_pids_sha256'])
    need(integer(value['pending_pids_count']) <= MAX_EXIT_EVENTS and
         integer(value['repair_records_count']) <= MAX_EXIT_EVENTS, 'bounded omitted PID/repair counts')
    metrics = value['metrics']
    need(type(metrics) is dict and set(metrics) == CORE_METRICS, 'original incomplete metric set')
    for v in metrics.values(): integer(v)
    need(metrics['batches'] <= MAX_BATCHES and metrics['gone_retries'] == 0 and
         metrics['instability_retries'] in ({0} if metrics['batches'] == 0 else
             {metrics['batches']-1, metrics['batches']}) and
         metrics['confirmed_exit_repairs'] == value['repair_records_count'], 'bounded capacity-failure counters')
    part = value['partial_observed']
    need(type(part) is dict and set(part) == {'complete','charged_rows_complete','rss_bytes','charged_rows_count',
         'charged_rows_sha256','identities_count','observed_raw_max_sum_bytes','maximum_observed_process_bytes',
         'confirmed_gone_observed_count','not_confirmed_gone_observed_count','current_scope_complete','current_pid_count'} and
         part['complete'] is False and part['charged_rows_complete'] is False and
         part['current_scope_complete'] is False and part['current_pid_count'] is None,
         'capacity summary never invents a complete current FD set')
    _digest(part['charged_rows_sha256'])
    for key in ('rss_bytes','charged_rows_count','identities_count','observed_raw_max_sum_bytes',
                'maximum_observed_process_bytes','confirmed_gone_observed_count','not_confirmed_gone_observed_count'):
        integer(part[key])
    count, raw, maximum, rss = (part[k] for k in ('charged_rows_count','observed_raw_max_sum_bytes',
                                               'maximum_observed_process_bytes','rss_bytes'))
    need(count == part['identities_count'] == part['confirmed_gone_observed_count'] +
         part['not_confirmed_gone_observed_count'] and maximum <= raw <= maximum*count and
         raw <= rss <= raw + 1023*count and rss % 1024 == 0,
         'conservative RSS scalar, counts and rounding bounds')
    if count == 0:
        need(rss == raw == maximum == 0 and part['charged_rows_sha256'] == hashlib.sha256(b'[]').hexdigest(),
             'empty charged summary is exactly empty')
    if value['pending_pids_count'] == 0:
        need(value['pending_pids_sha256'] == hashlib.sha256(b'[]').hexdigest(), 'empty pending set digest')
    return dict(status='INCOMPLETE_CAPACITY_DIAGNOSTIC_ONLY', partial_rss_bytes=rss,
        rss_rows_recomputed=False, complete_pass_verified=False, current_scope_complete=False,
        native_authenticated=False, execution_admitted=False)


def validate_refusal_evidence(value):
    """Read an incomplete failure without converting it into a successful pass."""
    common = {'schema', 'status', 'complete', 'cause', 'pending_pids'}
    need(type(value) is dict and value.get('schema') == SCHEMA and value.get('complete') is False,
         'new incomplete refusal evidence')
    if value.get('status') == 'REFUSED_EVIDENCE_CAPACITY':
        return _capacity(value)
    cause = value.get('cause')
    need(type(cause) is dict and set(cause) == {'type', 'message'} and
         all(type(v) is str and v for v in cause.values()), 'original refusal cause retained')
    pending = value.get('pending_pids')
    need(type(pending) is list and all(type(p) is int and p > 0 for p in pending) and
         pending == sorted(set(pending)), 'ordered unresolved PID set')
    need(value['status'] == 'REFUSED' and set(value) == common | {'exit_boundary_evidence',
         'partial_observed', 'metrics', 'repair_records'} and len(canonical(value)) <= 65536,
         'bounded original refusal evidence')
    events = _events(value['exit_boundary_evidence'], complete=False)
    confirmed = _repairs(value['metrics'], events, value['repair_records'], complete=False)
    partial = _partial(value['partial_observed'])
    unresolved = sorted({e['pid'] for e in events if e['decision'] == 'PENDING_RESCAN' and e['resolution'] is None})
    need(pending == unresolved, 'all unresolved boundary PIDs remain explicit')
    for event in events:
        need(event['partial_observed']['rss_bytes'] <= partial['rss_bytes'], 'failure cannot erase earlier RSS')
        for key, proof in event['partial_observed']['identities'].items():
            final = partial['identities'].get(key)
            need(type(final) is dict and same(proof['identity'], final['identity']) and
                 final['rss_observed_bytes'][:len(proof['rss_observed_bytes'])] == proof['rss_observed_bytes'],
                 'failure retains earlier identity and readings')
    return dict(status='PASS_STORED_REFUSAL_DIAGNOSTIC_ONLY', partial_rss_bytes=partial['rss_bytes'],
        confirmed_exit_repairs=len(confirmed), pending_pids=pending, native_authenticated=False,
        execution_admitted=False, complete_pass_verified=False)
