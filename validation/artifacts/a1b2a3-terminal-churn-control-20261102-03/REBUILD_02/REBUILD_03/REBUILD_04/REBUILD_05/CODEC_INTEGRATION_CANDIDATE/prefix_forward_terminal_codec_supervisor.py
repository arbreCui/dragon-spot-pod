#!/usr/bin/env python3
"""Terminal80 post-yield pending observer with original bounded owner and ps recovery."""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys

ROOT = Path('${SPOT_ROOT}')
HERE = Path(__file__).resolve().parent
FROZEN_SOURCE = ROOT/'validation/artifacts/a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05/SOURCE'
CANDIDATE_ONLY = True
RUNTIME = ROOT/'runtime/a1b2a3'
OBSERVER_FOLDER = ROOT/'validation/artifacts/a1b2a3-terminal-churn-control-20261102-03/REBUILD_02/REBUILD_03/SOURCE/PENDING_CANDIDATE'
FOLDER = ROOT/'validation/axial_material'
sys.path[:0] = [str(HERE), str(FROZEN_SOURCE), str(RUNTIME), str(FOLDER), str(OBSERVER_FOLDER)]
import process_evidence_codec_v2 as codec
import prefix_forward_active_supervisor as shared
import process_pending_observer as observer
import process_pending_evidence as observer_evidence

MIB = 2**20
SOURCE_COUNT = 405
FINAL_RECEIPT_RESERVE = 256*1024
LIMITS = dict(shared.LIMITS)
CAPS = dict(fresh_bytes=77*2**27, source_bytes=688*MIB)
ENVELOPES = dict(export=32*MIB,build=512*MIB,candidate=96*MIB,control=103*MIB//4)
SOURCE_ENVELOPES = dict(export=32*MIB,build=64*MIB,candidate=2*MIB,control=103*MIB//4)
ACCOUNTING_CONTROL = ROOT/'validation/artifacts/a1b2a3-terminal-churn-control-20261102-03'
C = ACCOUNTING_CONTROL/'REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05'
HISTORY_SOURCE_PATHS = frozenset(str(C/name) for name in (
    'HISTORY_BRIDGE/historical_evidence_bridge.py',
    'HISTORY_BRIDGE/test_historical_evidence_bridge.py',
    'HISTORICAL_205_FORENSIC_READER_001.py'))
PATHS = dict(export='/private/tmp/a1b2a3-terminal-libproc-export-20261102-02',
    build='/private/tmp/a1b2a3-terminal-churn-build-20261102-03/REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-terminal-runtime-20261102-01'), control=str(C))
OLD_PATHS = tuple(shared.OLD_PATHS)
THREADS = tuple(shared.THREADS)
RUNTIME_NAMES = tuple(shared.RUNTIME_NAMES)
STAGE_SEQUENCE = tuple(shared.STAGE_SEQUENCE)
WORKER = HERE/'prefix_forward_terminal_codec_worker.py'
RESOURCES = FROZEN_SOURCE/'a1b2a3_terminal_audit_preparation.py'
Refusal, need, exact = shared.Refusal, shared.need, shared.exact
raw_json, safe, pin, verify, read = shared.raw_json, shared.safe, shared.pin, shared.verify, shared.read
compact, identity = shared.compact, shared.identity
blocked_alarm, measure = shared.blocked_alarm, shared.measure
cpu_usage, cpu_delta, metric_delta = shared.cpu_usage, shared.cpu_delta, shared.metric_delta
environment, summary_from_log = shared.environment, shared.summary_from_log
reaping = shared.reaping
_BINARY_CACHE = {}
MAX_BINARY_CACHE = shared.MAX_BINARY_CACHE


BACKUP = ROOT/'validation/artifacts/a1b2a3-terminal-churn-backup-20261102-03'
ACCOUNTING_PATHS = dict(PATHS, build='/private/tmp/a1b2a3-terminal-churn-build-20261102-03',control=str(ACCOUNTING_CONTROL),backup=str(BACKUP))
MUTABLE_RELATIVE = 'REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05'
MONITOR_ENVELOPES = dict(ENVELOPES, backup=29*MIB//4)
MONITOR_SOURCE_ENVELOPES = dict(SOURCE_ENVELOPES, backup=29*MIB//4)
LAUNCH_ADDITIONAL_FIELDS = ('accounting_paths','failure_boundary_pin','readonly_export_pin',
    'source_envelopes','execution_envelopes')
ATTESTATION_SCHEMA = 'SPOT_TERMINAL_AUDIT_EXECUTION_ATTESTATION_V1'
ATTESTATION_STATUS = 'PASS_SAME_OWNER_FULL_PREBUILD_AUDIT'
ATTESTATION_PATH = C/'EXECUTION_ATTESTATION.json.gz'

def error_record(error):
    row=shared.error_record(error)
    evidence=getattr(error,'observation_evidence',None)
    if evidence is not None:row['observation_evidence']=evidence
    serialization=getattr(error,'serialization_evidence',None)
    if serialization is not None:row['serialization_evidence']=serialization
    return row

OBSERVER_POLICY = dict(observer.POLICY)

OBSERVER_PIN_KEYS = ('observer_source_pin', 'observer_qualification_pin',
                     'observer_qualification_tool_pin')
OBSERVER_SOURCE = OBSERVER_FOLDER/'process_pending_observer.py'

def observer_fields(preparation):
    return dict(observer_policy=dict(OBSERVER_POLICY),
                **{key:preparation[key] for key in OBSERVER_PIN_KEYS})


def validate_observer(preparation):
    need(exact(preparation.get('observer_policy'),OBSERVER_POLICY),'exact qualified process observer policy')
    for key in OBSERVER_PIN_KEYS:
        value=preparation.get(key)
        need(type(value) is dict and {'path','size_bytes','sha256','identity'} <= set(value),
             'complete observer evidence pin: '+key)
    p=preparation['observer_source_pin']
    need(p['path']==str(OBSERVER_SOURCE) and exact(preparation['source_pins'].get(str(OBSERVER_SOURCE)),p),
         'frozen process observer belongs to complete source closure')
    need(preparation['observer_qualification_pin']['path']==str(HERE/'EXIT_NATIVE_RESULT.json.gz'),
         'fixed successful process observer qualification')
    need(preparation['observer_qualification_tool_pin']['path']==str(HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
         'persistent actual qualification tool receipt')


def new_metadata(started=None):
    return dict(pending_protocol=observer.PENDING_PROTOCOL,
        samples=0, first_started_monotonic=None, last_finished_monotonic=None,
        maximum_finish_to_next_start_seconds=0., total_observer_seconds=0., maximum_observer_seconds=0.,
        backend_counters=dict(list_calls=0,task_calls=0,kill0_checks=0,batches=0,
            instability_retries=0,gone_retries=0,confirmed_exit_repairs=0,proven_addition_repairs=0,
            proven_frontier_repairs=0,exit_boundary_events=0,
            exit_boundary_pending_rescans=0,exit_boundary_yield_seconds=0.,
            pending_yield_requests=0,pending_second_checks=0,pending_settled_exits=0,
            pending_requested_yield_seconds=0.,pending_observed_yield_seconds=0.), retries=0,
        maximum_current_pids=0,maximum_charged_pids=0,peak_rss_bytes=0,
        peak_started_monotonic=None,peak_finished_monotonic=None,peak_snapshot=None,
        interval_started_monotonic=started,interval_finished_monotonic=None,
        first_sample_delay_seconds=None,last_sample_to_close_seconds=None,
        all_samples_retained=False,peak_sample_index=None)


def new_observation(started=None):
    return dict(new_metadata(started),boundary_span=codec.span_wire(codec.empty_span(1)))


def snapshot_evidence(value):
    # Preserve disappeared members charged by earlier batches.
    result={key:value[key] for key in ('rows','identities','observed_identities','charged_rss_rows',
        'rss_bytes','current_rows_rss_bytes','rss_raw_max_sum_bytes','rss_rounding',
        'owner_pid','active_pgid','direct_pid','group_members','children','metrics','retries',
        'retry_reasons','confirmed_gone','gone_evidence','observation_is_not_atomic',
        'two_complete_closures_verified','final_identity_membership_verified',
        'child_process_started','group_cleanup_modified','execution_admitted','exit_boundary_evidence','repair_records',
        'topology_evidence','topology_repair_records','frontier_protocol',
        'pending_protocol','pending_rechecks')}
    # These two native row containers are documented tuples; wire JSON is a list.
    result['rows']=[list(row) for row in result['rows']]
    result['charged_rss_rows']=[list(row) for row in result['charged_rss_rows']]
    return result


def failure_wire_observation(value):
    result=dict(value)
    for key in ('rows','charged_rss_rows'):
        if key in result:result[key]=[list(row) for row in result[key]]
    return result


def validate_repair_accounting(value):
    """Retain every settlement even when it is not the sample's RSS peak.

    The new independent reader checks the fifth stream against original raw
    exit events; the frozen repair/topology checks remain unchanged. Full peak
    replay belongs to permanent readback, not an extra OS sampling operation.
    """
    metrics=value['metrics'];events=value['exit_boundary_evidence']
    need(value.get('pending_protocol')==observer.PENDING_PROTOCOL and
         len(observer.canonical(value))<=observer.MAX_EVIDENCE_BYTES,
         'explicit bounded complete pending-settlement snapshot')
    try:
        proof=observer_evidence.validate_rechecks(value,owner_pid=value['owner_pid'],
            direct_pid=value['direct_pid'],complete=True)
    except observer_evidence.Refusal as error:
        raise Refusal(str(error)) from error
    original_yields=sum(e['decision']=='PENDING_RESCAN' and e['batch']<3 for e in events)
    charged_yield=metrics['exit_boundary_yield_seconds']
    need(type(charged_yield) in (int,float) and math.isfinite(charged_yield) and
         abs(charged_yield-observer.RETRY_YIELD_SECONDS*(original_yields+proof['settled_exits']))<=1e-12,
         'original and settled-exit requested yields remain charged')
    observer.validate_repair_metrics(metrics,events,complete=True)
    expected=[dict(event_seq=e['seq'],batch=e['batch'],pid=e['pid'],restart_from='first_closure')
              for e in events if e['decision']=='CONFIRMED_GONE']
    need(exact(value.get('repair_records'),expected) and type(value.get('retries')) is int and
         value['retries']==metrics['instability_retries']==metrics['batches']-1 and
         metrics['gone_retries']==0,'complete in-batch repair records and uncertain retries')
    observer.validate_topology_accounting(value)


def record_observation(*args, **kwargs):
    raise Refusal('V2 uses one immutable owner-state replacement; no separate global/job mutation')


def completed_command_document(owner):
    manifest=flush_observation_ledger(owner)
    sync_observation_rows(owner)
    return dict(schema='SPOT_CODEC_COMPLETED_COMMANDS_V2',observation_storage=codec.STORAGE,
                observation_manifest_pin=manifest,commands=owner.commands)


def sync_observation_rows(owner):
    for kind,rows in (('command',owner.commands),('worker',owner.workers)):
        for row in rows:
            row['process_observation']=codec.observation(owner.observation_state,kind+':'+row['label'])


def flush_observation_ledger(owner):
    if owner.observation_state.ledger.samples==0:
        return None  # Failed before any accepted sample; never publish an empty successful-looking segment.
    binding=codec.owner_binding(os.getpid(),owner.started,owner.claim_pin['sha256'])
    previous=owner.observation_manifest or codec.empty_manifest(binding)
    if owner.observation_manifest_pin is not None and previous['ledger_header']['samples']==owner.observation_state.ledger.samples:
        return owner.observation_manifest_pin
    segment,description,raw=codec.prepare_segment(owner.observation_state.ledger,previous,binding)
    index=description['sequence']
    segment_pin=owner.publish_codec_bytes(C/f'OBS_SEGMENT_{index:02d}.json',raw)
    manifest=codec.append_manifest(owner.observation_state.ledger,previous,binding,description,segment_pin)
    manifest_pin=owner.publish_codec_bytes(C/f'OBS_MANIFEST_{index:02d}.json',codec.canonical(manifest,codec.MAX_MANIFEST))
    owner.observation_manifest=manifest
    owner.observation_manifest_pin=manifest_pin
    return manifest_pin


def binary_eligible(kind,relative):
    """Only declared binary products in these new owned roots are exempt."""
    path=Path(relative)
    need(not path.is_absolute() and '..' not in path.parts,'safe owned relative member')
    runtime_prefixes=('runtime/','REBUILD_02/runtime/','REBUILD_02/REBUILD_03/runtime/',
        'REBUILD_02/REBUILD_03/REBUILD_04/runtime/',MUTABLE_RELATIVE+'/runtime/')
    return (kind=='candidate' and relative in RUNTIME_NAMES) or (kind=='build' and
        (path.suffix in ('.o','.a') or any(relative.startswith(prefix) and
         relative[len(prefix):] in RUNTIME_NAMES for prefix in runtime_prefixes)))



def scan_roots(paths,retired_paths=(),cache=None):
    """Restat every member; cache headers only under all seven identity fields."""
    for old in retired_paths:need(not os.path.lexists(old),'retired build slot reappeared')
    cache={} if cache is None else cache
    result={};seen=set()
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC
    for kind,value in paths.items():
        root=safe(value);counts=[0,0,0,0]
        def visit(fd,relative):
            with os.scandir(fd) as entries:
                for entry in entries:
                    name=entry.name;rel=relative+'/'+name if relative else name
                    try:s=entry.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        try:os.stat(name,dir_fd=fd,follow_symlinks=False)
                        except FileNotFoundError:counts[3]+=1;continue
                        raise
                    need(not stat.S_ISLNK(s.st_mode),'link in owned tree')
                    if stat.S_ISDIR(s.st_mode):
                        child=os.open(name,flags|os.O_DIRECTORY,dir_fd=fd)
                        try:
                            actual=os.fstat(child)
                            need((actual.st_dev,actual.st_ino,actual.st_mode)==(s.st_dev,s.st_ino,s.st_mode),'directory identity changed')
                            visit(child,rel)
                        finally:os.close(child)
                        continue
                    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'single-link ordinary output required')
                    counts[0]+=s.st_size;counts[2]+=1;binary=False
                    eligible=binary_eligible(kind,rel)
                    if eligible:
                        key=str(root)+'/'+rel;seen.add(key);ident=identity(s);prior=cache.get(key)
                        if prior is not None and prior[0]==ident:binary=prior[1]
                        else:
                            try:
                                item=os.open(name,flags,dir_fd=fd)
                                try:
                                    before=os.fstat(item)
                                    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,'ordinary binary input required')
                                    head=os.read(item,8);after=os.fstat(item)
                                    binary=head.startswith(b'!<arch>\n') or head[:4] in (b'\xcf\xfa\xed\xfe',b'\xce\xfa\xed\xfe',
                                        b'\xfe\xed\xfa\xcf',b'\xfe\xed\xfa\xce',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca')
                                    if ident!=identity(before) or ident!=identity(after):
                                        binary=False;cache.pop(key,None)
                                    elif key in cache or len(cache)<MAX_BINARY_CACHE:
                                        cache[key]=(ident,binary)
                                finally:os.close(item)
                            except FileNotFoundError:
                                cache.pop(key,None)
                                try:os.stat(name,dir_fd=fd,follow_symlinks=False)
                                except FileNotFoundError:counts[3]+=1
                                else:raise
                    if not binary:counts[1]+=s.st_size
        if root.exists():
            fd=os.open(root,flags|os.O_DIRECTORY)
            try:visit(fd,'')
            finally:os.close(fd)
        result[kind]=dict(bytes=counts[0],source_bytes=counts[1],files=counts[2],confirmed_gone_during_scan=counts[3])
    for key in set(cache)-seen:del cache[key]
    return result

def scan_owned():
    return scan_roots(ACCOUNTING_PATHS, OLD_PATHS, _BINARY_CACHE)

def control_bytes():
    total=0
    for p in ACCOUNTING_CONTROL.rglob('*'):
        s=p.lstat();need(not stat.S_ISLNK(s.st_mode),'linked control artifact')
        if stat.S_ISREG(s.st_mode):need(s.st_nlink==1,'hardlinked control artifact');total+=s.st_size
        else:need(stat.S_ISDIR(s.st_mode),'special control artifact')
    return total


class Supervisor(shared.Supervisor):
    def committed_sampled_peak(self):
        state=getattr(self,'observation_state',None)
        return 0 if state is None else json.loads(state.global_summary.metadata)['peak_rss_bytes']

    @property
    def sampled_peak(self):
        return max(self.committed_sampled_peak(),getattr(self,'failure_sampled_peak',0),
                   getattr(self,'_bootstrap_sampled_peak',0))

    @sampled_peak.setter
    def sampled_peak(self,value):
        if not hasattr(self,'observation_state'):
            need(value==0,'only base-owner zero RSS bootstrap')
            self._bootstrap_sampled_peak=0
        else:
            need(type(value) is int and 0<=value<=self.committed_sampled_peak(),
                 'successful RSS changes only with the complete owner state')

    @property
    def peak_rows(self):
        if getattr(self,'failure_sampled_peak',0)>self.committed_sampled_peak():
            return json.loads(getattr(self,'failure_peak_rows',b'[]'))
        state=getattr(self,'observation_state',None)
        raw=None if state is None else state.global_summary.peak_snapshot
        return [] if raw is None else json.loads(raw)['charged_rss_rows']

    @peak_rows.setter
    def peak_rows(self,rows):
        need(not hasattr(self,'observation_state') and rows==[],
             'only base-owner empty row bootstrap; committed rows belong to OwnerState')

    def charge_failed_observation(self,rss,rows):
        if type(rss) is int and rss>getattr(self,'failure_sampled_peak',0):
            self.failure_sampled_peak=rss
            self.failure_peak_rows=codec.canonical([list(row) for row in rows])

    def __init__(self, preparation, preparation_pin, *, started=None):
        super().__init__(preparation, preparation_pin,
                         started=STARTED if started is None else started)
        self.sampling=False
        self.backend=observer.Backend(check=self.check)
        self.observation_state=codec.new_state(self.started,new_metadata)
        self.observation_manifest=None
        self.observation_manifest_pin=None
        self.failure_sampled_peak=0
        self.failure_peak_rows=b'[]'

    def raw_gone(self,pid):
        need(self.active is not None and self.active.pid==pid,'owned direct child raw disappearance')
        return self.active.poll('native_observer_disappearance')

    def native_table(self):
        started=time.monotonic()
        try:
            with measure(self,'libproc_owned_process_observation'):
                value=self.backend.snapshot(os.getpid(),self.active_pgid,
                    self.active.pid if self.active is not None else None,self.raw_gone)
        except BaseException as error:
            evidence=getattr(error,'observation_evidence',None)
            if isinstance(evidence,dict):
                partial=evidence.get('partial_observed',{})
                rss=partial.get('rss_bytes')
                self.charge_failed_observation(rss,partial.get('charged_rss_rows',[]))
            raise
        finished=time.monotonic()
        # All batches count toward RSS; only current members need FD scans.
        try:
            need(max(self.sampled_peak,value['rss_bytes'])<512*MIB,
                 '512MiB conservative libproc complete process RSS')
            replacement=codec.prepare_observation(self.observation_state,value,started,finished,
                validate=validate_repair_accounting,snapshot=snapshot_evidence,check=self.check)
        except BaseException as error:
            self.charge_failed_observation(value['rss_bytes'],value['charged_rss_rows'])
            try:
                error.serialization_evidence=codec.rejected_sample(self.observation_state,failure_wire_observation(value),started,finished)
            except BaseException as serialization_error:
                error.serialization_evidence=codec.incomplete_rejection(self.observation_state,value,error,serialization_error)
            raise
        # One reference store commits all ranges, counters, times and peaks together.
        self.observation_state=replacement
        return value['rows']

    def table(self,deadline=None):
        if self.sampling:return self.native_table()
        return super().table(deadline)

    def sample(self):
        need(not self.sampling,'nonrecursive process sampling')
        self.sampling=True
        try:return super().sample()
        finally:self.sampling=False

    def checkpoint(self,force=False):
        self.check();now=time.monotonic()
        if force or now-self.last_scan>=.25:
            with measure(self,'owned_tree_scan'):self.usage=scan_owned()
            self.last_scan=now
            for kind,row in self.usage.items():
                previous=self.peak_usage.setdefault(kind,dict(bytes=0,source_bytes=0))
                for key in previous:previous[key]=max(previous[key],row[key])
            if self.forecast_free is not None:
                free=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
                adjusted=self.forecast_free+free-self.boundary_free+sum(x['bytes'] for x in self.usage.values())-self.boundary_owned
                need(adjusted>=8*2**30,'live free floor with all retained reserves')
        for kind,row in self.usage.items():
            unlinked=self.unlinked if kind=='build' else 0
            need(row['bytes']+unlinked<MONITOR_ENVELOPES[kind]-(FINAL_RECEIPT_RESERVE if kind=='control' and not self.final_publication else 0),'physical envelope exceeded: '+kind)
            need(row['source_bytes']+unlinked<MONITOR_SOURCE_ENVELOPES[kind],'source envelope exceeded: '+kind)

    def publish(self,path,value):
        path=safe(path);need(path.parent==C and not path.exists(),'exclusive bounded control publication')
        data=raw_json(value)
        if path.suffix=='.gz':data=gzip.compress(data,mtime=0)
        self.checkpoint(force=True)
        need(self.usage['control']['bytes']+len(data)<ENVELOPES['control']-FINAL_RECEIPT_RESERVE,'complete control reserve before write')
        with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        self.checkpoint(force=True);return pin(path)

    def publish_codec_bytes(self,path,data):
        path=safe(path)
        need(path.parent==C and not path.exists() and type(data) is bytes,'exclusive encoded evidence publication')
        self.checkpoint(force=True)
        reserve=0 if self.final_publication else FINAL_RECEIPT_RESERVE
        need(self.usage['control']['bytes']+len(data)<ENVELOPES['control']-reserve,'full encoded evidence charged to control')
        self.check()
        with path.open('xb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        self.checkpoint(force=True);self.check()
        return pin(path)

    def run(self,job,env,*,worker=False,plan_pin=None,plan_index=None):
        need(not CANDIDATE_ONLY,'offline integration candidate: new formal scope not admitted')
        need(self.active is None and self.pending_process is None and not self.sampling,'previous child not closed')
        self.backend=observer.Backend(check=self.check)
        argv=job['argv'];label=job['label'];cwd=safe(job['cwd'])
        need(type(argv) is list and argv and all(type(x) is str for x in argv),'literal command argv required')
        aliases=self.tool_aliases;allowed={aliases['python']} if worker else {v for k,v in aliases.items() if k not in ('python','ps')}
        need(argv[0] in allowed,'command executable not allowlisted')
        role=next(k for k,v in aliases.items() if v==argv[0]);self.verify_tool(role)
        need(all(env.get(k)=='1' for k in THREADS),'single-thread environment required')
        need(cwd==C or cwd.is_relative_to(C) or cwd==Path(PATHS['build']) or cwd.is_relative_to(PATHS['build']), 'child cwd outside owned build/control roots')
        need(env.get('TMPDIR') in (str(Path(PATHS['build'])/'tmp'),str(C/'tmp'),str(C/'probe-tmp')),'uncharged TMPDIR')
        need(Path(label).name==label and label not in ('','.', '..'),'safe unique label')
        log=(C/('probe-worker-logs' if self.operation=='probe' else 'worker-logs') if worker else Path(PATHS['build'])/'logs')/(label+'.log')
        safe(log);need(not log.exists(),'command log already exists')
        self.checkpoint(force=True)
        remaining=self.deadline-(2 if self.finalizing else 10)-time.monotonic()
        wall=min(float(job.get('timeout_seconds',20)),remaining)
        if worker or not label.startswith(('base-','overlay-','compile-','link-')):wall=min(wall,20)
        need(math.isfinite(wall) and wall>0,'bounded command wall time required')
        row_cpu=cpu_usage();row_metrics={k:dict(v) for k,v in self.metrics.items()}
        row=dict(label=label,argv=argv,original_recipe_argv=job.get('original_recipe_argv',argv),cwd=str(cwd),
            owner_pid=os.getpid(),owner_started=self.started,start_monotonic=time.monotonic(),
            returncode=None,raw_status=None,exit_status_observed=False,cleanup=None,error=None,timed_out=False,
            timeout_seconds=wall,launch_attempts=0,plan_pin=plan_pin,plan_index=plan_index)
        observation_scope=('worker:' if worker else 'command:')+label
        self.observation_state=codec.start_job(self.observation_state,observation_scope,row['start_monotonic'],new_metadata)
        (self.workers if worker else self.commands).append(row);self.timeline.append(dict(kind='worker' if worker else 'command',label=label))
        self.active_row=row;self.cleanup_deadline=None;failure=None;child_sigmask=None
        def child_limits():
            if child_sigmask is not None:signal.pthread_sigmask(signal.SIG_SETMASK,child_sigmask)
            cpu=max(1,min(298,int(wall)+1));resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(512*MIB,512*MIB))
        try:
            with log.open('xb') as stream:
                with blocked_alarm() as child_sigmask:
                    row['launch_attempts']=1
                    process=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=stream,
                        stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limits)
                    self.pending_process=process;row['pid']=process.pid;self.active_pgid=process.pid
                    self.active=reaping.OwnedChild(process,'worker' if worker else 'compiler')
                need(self.active.ownership_valid,'isolated child ownership unavailable')
                while True:
                    observed=self.active.poll('supervisor_monitor')
                    if observed['reaped']:break
                    need(observed['state']=='RUNNING','raw child status unavailable')
                    self.sample()
                    if time.monotonic()-row['start_monotonic']>=wall:raise TimeoutError('child wall deadline')
                    time.sleep(.05)
        except BaseException as exc:failure=exc
        finally:
            try:
                if self.active is None and self.pending_process is None and 'pid' not in row:
                    row['cleanup']=dict(cleanup_complete=True,no_child_created=True,exit_status_observed=False)
                    self.active_row=None
                else:self.close_active()
            except BaseException as exc:failure=failure or exc;row['cleanup_error']=error_record(exc)
            finished=time.monotonic()
            try:
                self.observation_state=codec.finish_job(self.observation_state,observation_scope,finished)
                row['process_observation']=codec.observation(self.observation_state,observation_scope)
            except BaseException as exc:failure=failure or exc
            if (worker or self.operation=='probe') and finished-row['start_monotonic']>wall:
                failure=failure or TimeoutError('complete child and cleanup wall deadline')
            row.update(end_monotonic=finished,seconds=finished-row['start_monotonic'],
                timed_out=isinstance(failure,TimeoutError),error=None if failure is None else error_record(failure),
                sampled_preparation_process_tree_peak_bytes=max(self.sampled_peak,self.conservative_peak))
        if log.exists():
            try:row['log']=compact(pin(log))
            except BaseException as exc:failure=failure or exc;row['log_error']=error_record(exc)
        row['cpu_usage']=cpu_delta(cpu_usage(),row_cpu)
        row['supervision_metrics']=metric_delta(self.metrics,row_metrics)
        if failure is not None:raise failure
        need(not row.get('cleanup_helper_error'),'cleanup helper failure retained despite independent recovery')
        need(row['cleanup'] is not None and row['cleanup']['cleanup_complete'] and row['raw_status']==0 and row['returncode']==0,
             'child raw exit/independent closeout is not successful')
        self.check();return row


def validate_scope(preparation):
    """Pure scope check; no authorization, publication or tool execution."""
    need(type(preparation) is dict and preparation.get('schema') ==
         'SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_V1', 'new terminal preparation identity required')
    need(preparation.get('status') == 'PASS_PREPARATION_ONLY' and
         preparation.get('operation') == 'build', 'formal terminal build preparation required')
    for key, expected in dict(paths=PATHS, limits=LIMITS, resource_caps=CAPS,accounting_paths=ACCOUNTING_PATHS).items():
        need(exact(preparation.get(key), expected), 'fixed terminal scope '+key+' differs')
    validate_residual_envelopes(preparation)
    need(preparation.get('failure_boundary_pin',{}).get('path')==str(C/'RETRY_BASELINE_002.json.gz') and
         preparation.get('readonly_export_pin',{}).get('path')==str(Path(PATHS['export'])/'runtime/a1b2a3/source_manifest.json'),
         'current permanent retained baseline and original readonly export')
    sources = preparation.get('source_pins')
    need(type(sources) is dict and len(sources) == SOURCE_COUNT and
         HISTORY_SOURCE_PATHS <= set(sources) and
         all(type(p) is dict and name == p.get('path') for name, p in sources.items()),
         'complete exact 405-source closure required')
    need(preparation.get('source_closure_sha256') == hashlib.sha256(raw_json(sources)).hexdigest(),
         'terminal source closure digest differs')
    for key in ('transport_authorized', 'initialization_authorized', 'execution_admitted'):
        need(preparation.get(key) is False, 'terminal preparation cannot grant transport')
    validate_observer(preparation)
    return preparation


def validate_residual_envelopes(preparation):
    debt=preparation.get('execution_outside_usage')
    need(type(debt) is dict and set(debt)=={'build','control','backup'},'three immutable outside debts')
    for role,row in debt.items():
        need(type(row) is dict and set(row)=={'bytes','source_bytes','files'} and
             all(type(v) is int and v>=0 for v in row.values()) and
             row['source_bytes']<=row['bytes']<MONITOR_ENVELOPES[role] and
             row['source_bytes']<MONITOR_SOURCE_ENVELOPES[role],'bounded physical/source outside debt')
        if role!='build':need(row['bytes']==row['source_bytes'],'control/backup remain entirely source')
    physical={k:ENVELOPES[k]-debt.get(k,{}).get('bytes',0) for k in PATHS}
    source={k:SOURCE_ENVELOPES[k]-debt.get(k,{}).get('source_bytes',0) for k in PATHS}
    storage=dict(zip(('export_bytes','build_tree_bytes','candidate_bytes','control_evidence_bytes'),physical.values()))
    need(physical['control']>FINAL_RECEIPT_RESERVE,'positive child control after complete final reserve')
    need(exact(preparation.get('source_envelopes'),source) and
         exact(preparation.get('execution_envelopes'),dict(physical,export=0)) and
         exact(preparation.get('envelopes'),storage),'complete independently subtracted residual envelopes')
    return preparation


def publish_execution_attestation(owner):
    """Seal the actual completed full audit; never import a heavy worker here."""
    row=owner.workers[-1]
    need(row['label']=='resource-before' and row['stage']=='before' and
         row['returncode']==row['raw_status']==0 and row['exit_status_observed'] is True and
         row['cleanup']['cleanup_complete'] is True and row['error'] is None and
         row['timed_out'] is False and owner.active is None and owner.pending_process is None,
         'full prebuild audit has independently completed before attestation')
    owner.check();value=dict(schema=ATTESTATION_SCHEMA,status=ATTESTATION_STATUS,
        owner_pid=os.getpid(),owner_started=owner.started,created_monotonic=time.monotonic(),
        preparation_pin=owner.preparation_pin,launch_pin=owner.claim_pin,
        source_count=SOURCE_COUNT,source_closure_sha256=owner.preparation['source_closure_sha256'],
        source_manifest_sha256=owner.preparation['source_manifest_sha256'],
        tool_pins_sha256=hashlib.sha256(raw_json(owner.preparation['tool_pins'])).hexdigest(),
        tool_aliases_sha256=hashlib.sha256(raw_json(owner.preparation['tool_aliases'])).hexdigest(),
        environment=owner.preparation['environment'],before_audit_row=row,
        full_historical_audit_verified=True,transport_started=False,execution_admitted=False)
    owner.attestation_pin=owner.publish(ATTESTATION_PATH,value)
    return owner.attestation_pin


def verify_preparation(preparation):
    validate_scope(preparation)
    need(Path(observer.__file__).resolve()==OBSERVER_SOURCE,'fixed loaded process observer source')
    for key in OBSERVER_PIN_KEYS:verify(preparation[key])
    need(preparation.get('schema')=='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_V1','new scope preparation required')
    need(exact(preparation.get('environment'),environment()),'current Host environment differs')
    need(all(v=='1' for v in environment()['threads'].values()),'single numerical thread required')
    for key,value in dict(paths=PATHS,limits=LIMITS,resource_caps=CAPS).items():
        need(exact(preparation[key],value),'exact preparation '+key+' required')
    need(preparation.get('status')=='PASS_PREPARATION_ONLY' and preparation.get('operation') in ('probe','build'),'formal preparation required')
    need(preparation['operation']=='build','packaging supervisor only accepts formal build')
    verify(preparation['gc_qualification_pin']);verify(preparation['copy_qualification_pin'])
    for key in ('transport_authorized','initialization_authorized','execution_admitted'):
        need(preparation.get(key) is False,'preparation cannot authorize transport')
    for p in preparation['source_pins'].values():verify(p)
    need(len(preparation['source_pins'])==SOURCE_COUNT,'complete old and new source closure required')
    need(preparation.get('source_closure_sha256')==hashlib.sha256(raw_json(preparation['source_pins'])).hexdigest(),'complete source closure digest required')
    need(set(preparation['tool_pins'])==set(preparation['tool_aliases'])==
        {'fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python'},'exact complete tool roles')
    for role,p in preparation['tool_pins'].items():
        verify(p,tool=True)
        need(str(Path(preparation['tool_aliases'][role]).resolve())==p['path'],'tool alias changed')
    need(str(Path(sys.executable).resolve())==preparation['tool_pins']['python']['path'],'own Python differs')
    for key in ('build','candidate'):need(not os.path.lexists(PATHS[key]),'exclusive new build path already exists')
    need(Path(PATHS['export']).is_dir(),'retained readonly export required')
    verify(preparation['failure_boundary_pin']);verify(preparation['readonly_export_pin'])
    for old in OLD_PATHS:need(not os.path.lexists(old),'old build slot not retired')


def audit_resources(owner,phase,env):
    operation=owner.operation
    job=dict(label='resource-'+phase,argv=[owner.tool_aliases['python'],'-B','-s','-S',str(RESOURCES),
        'audit','--phase',phase,'--operation',operation,'--owner-start',repr(owner.started)],cwd=str(C),timeout_seconds=20)
    job_pin=owner.publish(C/('RESOURCE_'+operation.upper()+'_'+phase.upper()+'_JOB.json.gz'),job)
    row=owner.run(job,env,worker=True,plan_pin=job_pin,plan_index=0)
    row.update(role='resource-audit',stage=phase,request_pin=job_pin)
    summary=summary_from_log(row)
    need(summary.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and summary.get('phase')==phase and summary.get('operation')==operation,
         'successful complete resource worker required')
    need(summary.get('owner_started')==owner.started and summary.get('owner_pid')==os.getpid() and
         exact(summary.get('launch_pin'),owner.claim_pin),'resource worker clock/launch identity differs')
    rp=summary['report_pin'];need(rp['path']==str(C/('RESOURCE_AUDIT_'+operation.upper()+'_'+phase.upper()+'.json.gz')),'fixed resource report')
    verify(rp);row['report_pin']=rp;owner.resource_report_pins[phase]=rp
    need(summary.get('source_closure_sha256')==hashlib.sha256(raw_json(owner.preparation['source_pins'])).hexdigest(),
         'resource worker source closure differs')
    context_digest=summary.get('context_summary_sha256')
    need(type(context_digest) is str and len(context_digest)==64 and
         all(c in '0123456789abcdef' for c in context_digest),'completed single-phase context digest required')
    row['context_summary_sha256']=context_digest
    forecast=summary['forecast'];need(all(forecast['gates'].values()),'complete resource budget refused')
    owner.forecast_free=forecast['projected_free_after_reserves_bytes']
    owner.boundary_free=summary['filesystem_free_bytes']
    owner.boundary_owned=summary['active_owned_bytes']
    need(all(type(v) is int and v>=0 for v in (owner.boundary_free,owner.boundary_owned)),'audited filesystem boundary required')
    owner.checkpoint(force=True)
    return summary


def run_build():
    need(not CANDIDATE_ONLY,'offline integration candidate: no build, native, or transport admission')
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'Python -B -s -S required')
    prep,pp=read(C/'PREPARATION_BUILD.json.gz')
    owner=Supervisor(prep,pp);failure=None;final_summary=None
    def timeout(*_):raise TimeoutError('original 300 second complete build Host deadline')
    previous=signal.signal(signal.SIGALRM,timeout)
    signal.setitimer(signal.ITIMER_REAL,max(.001,owner.deadline-time.monotonic()))
    try:
        need(prep['operation']=='build','qualified build preparation required')
        verify_preparation(prep);owner.check()
        claim_pin=owner.publish(C/'BUILD_LAUNCH.json.gz',dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_BUILD_LAUNCH_V1',
            owner_started=owner.started,owner_pid=os.getpid(),preparation_pin=pp,limits=LIMITS,paths=PATHS,operation='build',transport_started=False,
            environment=prep['environment'],source_closure_sha256=prep['source_closure_sha256'],**{k:prep[k] for k in LAUNCH_ADDITIONAL_FIELDS},**observer_fields(prep)))
        owner.claim_pin=claim_pin
        for p in (C/'worker-logs',C/'tmp'):
            safe(p);need(not p.exists(),'new worker log/tmp directory required');p.mkdir()
        env=dict(os.environ,TMPDIR=str(C/'tmp'),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
        env.update({k:'1' for k in THREADS})
        owner.sample()
        owner.observation_state=codec.seal_initial(owner.observation_state,time.monotonic())
        audit_resources(owner,'before',env)
        publish_execution_attestation(owner)
        stage='prepare';state_pin=None;serial=0
        while stage is not None:
            need(serial<len(STAGE_SEQUENCE) and stage==STAGE_SEQUENCE[serial],'exact 18 worker stage sequence')
            commands_pin=owner.publish(C/f'COMMANDS_{serial:02d}.json.gz',completed_command_document(owner))
            request=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_BUILD_WORKER_REQUEST_V1',stage=stage,owner_start=owner.started,
                paths=PATHS,tools=dict(aliases=prep['tool_aliases'],pins=prep['tool_pins']),
                preparation_pin=pp,build_claim_pin=claim_pin,gc_qualification_pin=prep['gc_qualification_pin'],copy_qualification_pin=prep['copy_qualification_pin'],completed_commands_pin=commands_pin,state_pin=state_pin,
                bundle_path=str(C/f'BUNDLE_{serial:02d}.json.gz'),state_path=str(C/f'STATE_{serial:02d}.json.gz'))
            request_pin=owner.publish(C/f'REQUEST_{serial:02d}.json.gz',request);owner.requests.append(request_pin)
            job=dict(label=f'worker-{serial:02d}-{stage}',argv=[owner.tool_aliases['python'],'-B','-s','-S',str(WORKER),
                '--request-pin',raw_json(request_pin).decode()],cwd=str(C),timeout_seconds=20)
            job_pin=owner.publish(C/f'WORKER_JOB_{serial:02d}.json.gz',job)
            row=owner.run(job,env,worker=True,plan_pin=job_pin,plan_index=0)
            row.update(role='build-stage',stage=stage,request_pin=request_pin)
            summary=summary_from_log(row)
            need(summary.get('status')=='PASS_PREFIX_FORWARD_BUILD_WORKER' and summary.get('stage')==stage,'successful exact build worker required')
            bp=summary['bundle_pin'];need(bp['path']==request['bundle_path'],'worker bundle path differs')
            verify(bp);bundle,observed=read(bp['path'])
            need(exact(bp,observed if 'identity' in bp else compact(observed)),'bundle changed')
            need(bundle['schema']=='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_BUILD_JOB_BUNDLE_V1' and bundle['stage']==stage and
                bundle['owner_start']==owner.started and exact(bundle['request_pin'],request_pin),'worker request/clock binding differs')
            need(bundle['source_manifest_sha256']==prep['source_manifest_sha256'],'worker source manifest differs')
            row['report_pin']=bp;owner.bundles.append(bp)
            jobs=bundle['jobs'];need(type(jobs) is list and len(jobs)<=80,'bounded exact job bundle')
            state_pin=bundle['state_pin'];verify(state_pin)
            for index,command in enumerate(jobs):owner.run(command,bundle['env'],plan_pin=bp,plan_index=index)
            stage=bundle['next_stage'];serial+=1
            if stage is None:
                need(not jobs and bundle.get('candidate_manifest_pin') is not None,'only final worker may finish')
                owner.candidate_manifest_pin=bundle['candidate_manifest_pin'];verify(owner.candidate_manifest_pin)
                final_summary=summary
            del bundle,jobs
        need(serial==len(STAGE_SEQUENCE),'all 18 build stages required')
        need(110<=len(owner.commands)<=117,'complete dynamic dependency/signing command chain required')
        need(len({row['label'] for row in owner.commands})==len(owner.commands),'unique complete native commands required')
        owner.finalizing=True;audit_resources(owner,'after',env)
        for p in prep['source_pins'].values():verify(p)
        for p in prep['tool_pins'].values():verify(p,tool=True)
        owner.checkpoint(force=True);owner.check()
    except BaseException as error:failure=error
    finally:
        with blocked_alarm():
            try:
                if owner.active is not None or owner.pending_process is not None:owner.close_active()
            except BaseException as error:failure=failure or error
            if signal.SIGALRM in signal.sigpending():
                signal.sigwait({signal.SIGALRM});failure=failure or TimeoutError('deadline during protected cleanup')
    closed=owner.active is None and owner.pending_process is None and all((r.get('cleanup') or {}).get('cleanup_complete') is True for r in (*owner.commands,*owner.workers))
    if not closed:failure=failure or Refusal('unclosed direct child or process group')
    if time.monotonic()>=owner.deadline:failure=failure or TimeoutError('300 second total Host exhausted')
    owner.observation_state=codec.finish_owner(owner.observation_state,time.monotonic())
    publication_error=None
    try:
        sync_observation_rows(owner)
        observation_pin=flush_observation_ledger(owner)
    except BaseException as error:
        failure=failure or error;publication_error=error_record(error);observation_pin=None
    report=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_CODEC_BUILD_SUPERVISOR_V2',status='FAIL_BUILD_RETAINED_NO_TRANSPORT' if failure else 'PASS_COMPLETE_BUILD_NO_TRANSPORT',
        limits=LIMITS,resource_caps=CAPS,paths=PATHS,retired_paths=list(OLD_PATHS),preparation_pin=pp,
        build_claim_pin=locals().get('claim_pin'),gc_qualification_pin=prep.get('gc_qualification_pin'),copy_qualification_pin=prep.get('copy_qualification_pin'),
        operation='build',cpu_usage=cpu_delta(cpu_usage(),owner.cpu_start),supervision_metrics=owner.metrics,
        supervision_metrics_are_inclusive=True,additive_monitor_categories=['owned_tree_scan','owned_fd_scan','process_table_and_tool_identity','libproc_owned_process_observation'],
        observation_storage=codec.STORAGE,observation_policy_id=codec.POLICY_ID,
        observation_manifest_pin=observation_pin,observation_publication_error=publication_error,
        process_observation=codec.observation(owner.observation_state,'global'),
        initial_process_observation=codec.observation(owner.observation_state,'initial'),**observer_fields(prep),
        scanner=dict(method='full-fd-scandir-stable-binary-identity-cache',tree_interval_seconds=.25,
            fd_interval_seconds=.25,process_poll_seconds=.05,cache_entries=len(_BINARY_CACHE),cache_entry_cap=MAX_BINARY_CACHE),
        source_pins=prep['source_pins'],tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],
        environment=prep['environment'],source_closure_sha256=prep['source_closure_sha256'],
        source_manifest_sha256=prep['source_manifest_sha256'],**{k:prep[k] for k in LAUNCH_ADDITIONAL_FIELDS},commands=owner.commands,workers=owner.workers,
        timeline=owner.timeline,compiler_bundle_pins=owner.bundles,request_pins=owner.requests,
        resource_report_pins=owner.resource_report_pins,candidate_manifest_pin=owner.candidate_manifest_pin,
        execution_attestation_pin=getattr(owner,'attestation_pin',None),
        owner_pid=os.getpid(),owner_started=owner.started,finished_monotonic=time.monotonic(),elapsed_seconds=time.monotonic()-owner.started,
        committed_sampled_tree_peak_bytes=owner.committed_sampled_peak(),
        uncommitted_sampled_tree_peak_bytes=owner.failure_sampled_peak,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),sampled_tree_peak_bytes=owner.sampled_peak,
        conservative_hwm_sum_bytes=owner.conservative_peak,sampled_peak_process_rows=owner.peak_rows,
        supervisor_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        final_owned_usage=owner.usage,peak_owned_usage=owner.peak_usage,peak_owned_open_unlinked_bytes=owner.peak_unlinked,
        fd_samples=owner.fd_samples,fd_independent_reap_evidence=owner.fd_reaped,confirmed_gone_fd_processes=owner.departed,
        all_children_reaped=closed,work_deadline_seconds=290,cleanup_and_final_audit_reserve_seconds=10,
        final_worker_summary=final_summary,failure=None if failure is None else error_record(failure),
        transport_started=False,initialization_started=False,execution_admitted=False)
    try:
        terminal,failed=publish_gate(owner,report,failure)
        print(json.dumps(terminal),flush=True)
        return 1 if failed else 0
    finally:
        with blocked_alarm():
            signal.setitimer(signal.ITIMER_REAL,0)
            expired=signal.SIGALRM in signal.sigpending()
            if expired:signal.sigwait({signal.SIGALRM})
            signal.signal(signal.SIGALRM,previous)
        if expired:raise TimeoutError('deadline during terminal publication')


def publish_gate(owner,report,failure):
    """Keep the original alarm armed through the immutable final publication."""
    owner.finalizing=True;owner.final_publication=True
    final_error=None;rp=None;published=False
    try:
        if failure is None:owner.checkpoint(force=True)
        path=C/('PROBE_GATE.json.gz' if owner.operation=='probe' else 'BUILD_GATE.json.gz');need(not path.exists(),'build report already exists')
        wire=gzip.compress(codec.canonical(report,codec.MAX_REPORT),mtime=0)
        need(len(wire)<FINAL_RECEIPT_RESERVE,'terminal report exceeds reserved slot')
        need(control_bytes()+len(wire)<ENVELOPES['control'],'failure report reserve unavailable')
        if failure is None:owner.check()
        with path.open('xb') as f:f.write(wire);f.flush();os.fsync(f.fileno())
        rp=pin(path);published=True
        if failure is None:owner.checkpoint(force=True)
    except BaseException as error:
        final_error=error_record(error);failure=failure or error
    finished=time.monotonic()
    factor=1 if sys.platform=='darwin' else 1024
    own=factor*resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    hwm=own+factor*resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    owner.conservative_peak=max(owner.conservative_peak,hwm)
    if finished>=owner.deadline or max(owner.sampled_peak,owner.conservative_peak)>=512*MIB:
        failure=failure or Refusal('post-publication original time/RSS limit')
        final_error=final_error or error_record(failure)
    terminal=dict(status=('FAIL_GC_PROBE_RETAINED_NO_TRANSPORT' if owner.operation=='probe' else 'FAIL_BUILD_RETAINED_NO_TRANSPORT') if failure else report['status'],
        report_pin=rp,publication_complete=published,finalization_error=final_error,
        owner_started=owner.started,owner_pid=os.getpid(),finished_monotonic=finished,elapsed_seconds=finished-owner.started,
        committed_sampled_tree_peak_bytes=owner.committed_sampled_peak(),
        uncommitted_sampled_tree_peak_bytes=owner.failure_sampled_peak,
        peak_process_tree_bytes=max(owner.sampled_peak,owner.conservative_peak),sampled_tree_peak_bytes=owner.sampled_peak,
        conservative_hwm_sum_bytes=owner.conservative_peak,supervisor_peak_rss_bytes=own,
        cpu_usage=cpu_delta(cpu_usage(),owner.cpu_start),supervision_metrics=owner.metrics,transport_started=False)
    return terminal,failure is not None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('operation', choices=('build',))
    parser.parse_args(argv)
    return run_build()


if __name__ == '__main__': raise SystemExit(main())
