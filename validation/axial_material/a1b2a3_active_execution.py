"""Active-loop execution preparation and separately authorized one-shot owner.

Prepare/check/probe never invoke Dragon. Run requires a new, same-PLAN user
authorization; the existing resource/read-only authorization is insufficient.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import argparse
import gzip
import io
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import threading
import unittest

import a1b2a3_active_execution_fd as fd
import a1b2a3_active_execution_resources as accounting
import a1b2a3_active_execution_process as process
import a1b2a3_prefix_forward_execution_analysis as analysis

ROOT,FOLDER,C,OUT,CONTEXT=fd.ROOT,fd.FOLDER,fd.C,fd.OUT,fd.CONTEXT
LIMITS,CAPS=fd.LIMITS,fd.CAPS
need,exact,verify,load=fd.need,fd.exact,fd.verify,fd.load
import a1b2a3_prefix_execution as legacy_owner
import a1b2a3_active_plan as formal
import tempfile
MODE='first-forward-prefix-active-loop'
RESOURCE_AUTH_SCHEMA=fd.RESOURCE_AUTH_SCHEMA
NEW_TEST_MODULES=tuple('test_'+n for n in (
    'a1b2a3_active_execution','a1b2a3_active_execution_fd',
    'a1b2a3_active_execution_process','a1b2a3_active_execution_resources'))
TEST_MODULES=tuple(dict.fromkeys((*formal.checks.TEST_MODULES,*NEW_TEST_MODULES)))


def resource_authorization(check):
    ap=pin(C/'RESOURCE_AUTHORIZATION.json.gz',check)
    auth=load(ap,check,cap=32*2**10)
    fd.validate_resource_authorization(auth)
    check.resources_authorized=True
    return ap


def expected_test_ids():
    def leaves(suite):
        for item in suite:
            if isinstance(item,unittest.TestSuite):yield from leaves(item)
            else:yield item.id()
    suite,_=formal.checks.expected_test_ids()
    for name in NEW_TEST_MODULES:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(__import__(name)))
    ids=list(leaves(suite))
    need(len(ids)==len(set(ids)),'unique complete regression IDs required')
    return suite,ids


def pin(path,check=lambda:None):
    return fd.shared.identity.stable_current_pin(str(path),checkpoint=check,
        allow_tool_hardlink=str(path) in fd.shared.identity.APPROVED_SYSTEM_TOOLS)


def tree_bytes(path):
    if not os.path.lexists(path):return 0
    fd.shared.directory(path);total=0
    for p in Path(path).rglob('*'):
        s=p.lstat();need(not stat.S_ISLNK(s.st_mode),'linked execution artifact')
        if stat.S_ISDIR(s.st_mode):continue
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'ordinary execution file required')
        total+=s.st_size
    return total


def publish(name,value,check=lambda:None):
    need(Path(name).name==name and name.endswith(('.json','.json.gz')),'flat control filename required')
    fd.shared.directory(C)
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    need(len(raw)<16*2**20,'bounded control document')
    data=gzip.compress(raw,mtime=0) if name.endswith('.gz') else raw
    closing=bool(getattr(check,'finalizing',False)) and name=='EXECUTION_RESULT.json.gz'
    checkpoint=check.closing_checkpoint if closing and hasattr(check,'closing_checkpoint') else check
    reserve=0 if closing else accounting.FINAL_RECEIPT_RESERVE_BYTES
    if closing:need(len(data)<=accounting.FINAL_RECEIPT_RESERVE_BYTES,'final receipt slot exceeded')
    need(tree_bytes(C)+len(data)<LIMITS['control_bytes']-reserve,'control envelope and genuine final receipt reserve exceeded')
    if not getattr(check,'resources_authorized',False): accounting.draft_pool_check(len(data),checkpoint)
    checkpoint()
    with os.fdopen(os.open(C/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    need(tree_bytes(C)<LIMITS['control_bytes']-reserve,'published control envelope and closing reserve exceeded')
    if not getattr(check,'resources_authorized',False): accounting.draft_pool_check(0,checkpoint)
    return pin(C/name,checkpoint)


def encoded(value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    return gzip.compress(raw,mtime=0)


def validate_capacity(check,phase,*,resources=None,admission_document=None,additional_bytes=0):
    contract=fd.CONTROL_CAPACITY_CONTRACT
    need(phase in ('before-run','before-claim'),'fixed lifecycle phase required')
    need(type(additional_bytes) is int and additional_bytes>=0,'bounded prospective control bytes')
    current=tree_bytes(C)+additional_bytes
    required=contract['ancillary_bytes']+contract['final_receipt_bytes']
    if phase=='before-run':required+=contract['admission_bytes']
    need(current+required<LIMITS['control_bytes'],'complete remaining control lifecycle exceeds envelope')
    sizing={}
    if resources is not None:
        final_size=len(encoded(dict(final_resources=resources)))
        # Unbounded process error strings are retained in the separately
        # reserved output artifact, never assumed to fit a guessed small slot.
        need(final_size+16*1024<=contract['final_receipt_bytes'],'complete final resources and fixed pin envelope exceed final slot')
        sizing.update(final_resources_bytes=final_size,final_nonresource_reserve_bytes=16*1024)
    if admission_document is not None:
        observed=len(encoded(admission_document))
        need(observed+16*1024<=contract['admission_bytes'],'complete admission evidence exceeds admission slot')
        sizing.update(admission_encoded_bytes=observed,admission_additional_reserve_bytes=16*1024)
    return dict(schema='SPOT_ACTIVE_CONTROL_LIFECYCLE_CHECK_V1',phase=phase,capacity_contract=contract,current_control_bytes=current,remaining_bytes=LIMITS['control_bytes']-current,required_remaining_bytes=required,projected_peak_bytes=current+required,prospective_additional_bytes=additional_bytes,sizing=sizing,admitted=True)


class Budget:
    def __init__(self,started=STARTED):
        self.started=started;self.resource_report=None;self.last_live=None
        self.peak_unlinked=0;self.live_samples=0;self.observed_pids=set();self.finalizing=False
        self.process_evidence_finalizing=False;self.resources_authorized=False
    def host_only(self):
        need(0<=time.monotonic()-self.started<(299 if self.finalizing else 290),'290 second work / 300 second complete Host bound')
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<LIMITS['rss_bytes'],'512 MiB RSS bound')
        need(threading.active_count()==1,'single Python thread required')
    def __call__(self):
        self.host_only()
        if self.resource_report is not None:
            baseline=self.resource_report.get('baseline_open_unlinked_bytes',0)
            need(type(baseline) is int and baseline>=0,'nonnegative full FD baseline required')
            self.peak_unlinked=max(self.peak_unlinked,baseline)
            self.last_live=accounting.light_usage(self.resource_report,output_bytes=tree_bytes(OUT),
                control_bytes=tree_bytes(C),filesystem_free_bytes=shutil.disk_usage(ROOT).free,
                open_unlinked_bytes=self.peak_unlinked,
                log_bytes=(OUT/'axial.log').stat().st_size if (OUT/'axial.log').exists() else 0)
            need(all(self.last_live['gates'].values()),'live resource gate refused')
            if not self.process_evidence_finalizing:
                need(tree_bytes(OUT)+fd.CONTROL_CAPACITY_CONTRACT['process_evidence_bytes']<LIMITS['output_bytes'],
                     'complete process evidence output reserve exhausted')
    def observe_processes(self,snapshot):
        pids=[r['pid'] for r in snapshot['processes'] if r['pid']!=snapshot.get('ps_pid')]
        observed=accounting.owned_open_unlinked(pids,self.host_only)
        self.peak_unlinked=max(self.peak_unlinked,observed['bytes'])
        self.live_samples+=1;self.observed_pids.update(pids);self()
    def facts(self):
        self.host_only()
        return dict(elapsed_seconds=time.monotonic()-self.started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            host_seconds=300,work_seconds=290,rss_bytes=LIMITS['rss_bytes'],threads=1,
            shared_owner_started=self.started,live_samples=self.live_samples,
            peak_open_unlinked_bytes=self.peak_unlinked)

    def closing_checkpoint(self):
        # A recorded output/source/disk refusal must not recursively suppress
        # its failure receipt. Keep the original clock/RSS/thread bounds and
        # the absolute control cap; this grants no new work or execution.
        need(self.finalizing,'closing checkpoint only after workload completion')
        self.host_only()
        need(tree_bytes(C)<LIMITS['control_bytes'],'absolute closing control envelope exceeded')


def sources(check):
    return accounting.current_sources(check)


def full_resources(check,phase):
    previous=check.resource_report;check.resource_report=None
    try:report=accounting.collect_evidence(check,owner_started=check.started,phase=phase)
    finally:check.resource_report=previous
    need(not report['budget_blocks'] and all(report['gates'].values()),'complete resource budget refused')
    return report


def recheck_formal(check):
    # Reauthenticate the frozen data without running its absent-output check or
    # silently adding executor imports to the original 218-source closure.
    basis=accounting.frozen_basis(check);plan=basis['plan'];formal.validate_shape(plan)
    registry=formal.Registry(check)
    value,bp=registry.doc(formal.BINDING)
    need(bp['sha256']==formal.BINDING_SHA and exact(bp,plan['evidence']['binding_pin']),
         'frozen successful forward runtime binding required')
    proof,pp=registry.doc(formal.C/'BINDING_RECHECK.json.gz')
    tool,tp=registry.doc(formal.C/'BINDING_RECHECK_TOOL_RETURN.json')
    formal.checks.validate_clean_binding(proof,formal.terminal(tool),bp,pp)
    need(exact(pp,plan['evidence']['binding_recheck_pin']) and
         exact(tp,plan['evidence']['binding_recheck_terminal_pin']),'clean binding evidence differs')
    for path,p in value['live_dependency_pins'].items():
        need(path==p['path'],'dependency pathname differs')
        registry.add(path,expected=p,tool=not Path(path).is_relative_to(ROOT))
    for row in value['complete_build_toolchain']['alias_resolutions']:
        need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'],'toolchain alias changed')
    formal.frozen.validate_environment(value['environment'],formal.frozen.environment())
    need(exact(value['environment'],plan['evidence']['environment']),'formal Host environment differs')
    formal.checks.inventory_check(value,check)
    tests=plan['evidence']['tests']
    observed=formal.checks.test_evidence(registry,plan['evidence']['source_pins'],
        Path(tests['report_pin']['path']).name,Path(tests['tool_pin']['path']).name)
    need(exact(observed,tests),'frozen complete 446-test evidence differs')
    for path,p in plan['evidence']['source_pins'].items():
        registry.add(path,expected=p,source=True)
    for name,key in (('runtime_pins','runtime_pins'),('original_input_pins','original_input_pins')):
        observed=value['candidate'][name] if name=='runtime_pins' else value[name]
        need(exact(observed,plan['evidence'][key]),'formal scientific binding differs: '+name)
    need(exact(value['deck_pin'],plan['evidence']['deck_pin']),'formal deck differs')
    registry.recheck()
    return basis


def current_host(check):
    basis=recheck_formal(check);current=sources(check)
    report=measure_current_resources(check)
    need(exact(current,report['new_source_pins']),'Host resource/source union differs')
    return dict(status='PASS_CURRENT_ACTIVE_READONLY_HOST_V1',mode=MODE,
        formal_plan_pin=basis['evidence_pins']['readonly_plan'],source_pins=current,
        runtime_dependency_files=2485,formal_original_sources=218,original_sources=218,current_sources=226,
        read_only_host_admitted=True,readonly=True,authorization_checked=False,
        execution_admitted=False,transport_authorized=False,transport_started=False,
        initialization_started=False,compiler_started=False,resource_summary=resource_summary(report))


def resource_summary(report):
    # The final check retains the full ledger. Intermediate identity receipts
    # keep measured values rather than nesting the same 195-root ledger again.
    return dict(schema=report['schema'],phase=report['phase'],values=report['values'],
        gates=report['gates'],budget_blocks=report['budget_blocks'],root_count=len(report['root_paths']),
        source_count=len(report['new_source_pins']),source_closure_sha256=report['source_closure_sha256'])


def validate_fixture_evidence(fixture):
    need(type(fixture) is dict and fixture.get('status')=='PASS_OWNED_EMPTY_FIXTURE_RECLAIMED' and
         fixture.get('path')==str(C/'tests-tmp') and fixture.get('removed_empty_directory') is True and
         fixture.get('all_fixture_bytes_count_as_source') is True and
         fixture.get('no_frozen_build_root_reused') is True and
         fixture.get('full_shared_draft_pool_bytes')==accounting.DRAFT_POOL_BOUND,
         'bounded independently reclaimed new fixture scope required')
    for key in ('total_peak_bytes','nonfixture_bytes','linked_and_unlinked_peak_bytes'):
        need(type(fixture.get(key)) is int and 0<=fixture[key]<accounting.DRAFT_POOL_BOUND,
             'complete fixture peak evidence: '+key)
    need(fixture['total_peak_bytes']==fixture['nonfixture_bytes']+fixture['linked_and_unlinked_peak_bytes'],
         'fixture peak accounting differs')


def test_evidence(check,current):
    rp=pin(C/'EXECUTION_TESTS_CURRENT_02.json.gz',check)
    tp=pin(C/'EXECUTION_TESTS_CURRENT_02_TOOL_RETURN.json',check)
    tool=load(tp,check,cap=2*2**20);fd.closed_tool(tool,rp)
    report=load(rp,check,cap=4*2**20);_,ids=expected_test_ids()
    need(report['status']=='PASS' and exact(report['modules'],list(TEST_MODULES)) and
         exact(report['declared'],ids) and exact(report['executed'],ids) and
         type(report['tests']) is int and report['tests']==len(ids) and
         all(type(report[k]) is int and report[k]==0 for k in ('errors','failures','skipped')) and
         exact(report['source_pins'],current),'complete exact current regression required')
    need(report['transport_started'] is False,'tests cannot run transport')
    validate_fixture_evidence(report.get('fixture_workspace'))
    end=formal.terminal(tool)
    need(end.get('status')=='PASS' and end.get('tests')==len(ids),'actual test terminal differs')
    formal.legacy.validate_budget(report['budget']);formal.legacy.validate_budget(end['budget'])
    formal.legacy.terminal_covers_report(report['budget'],end['budget'])
    return rp,tp


def proposal_resources(check,phase='before-output'):
    accounting.draft_pool_check(0,check)
    report=accounting.collect_evidence(check,owner_started=check.started,phase=phase)
    # Proposal caps are arithmetic, never authority to spend them.
    accounting.draft_pool_check(0,check)
    return report


def measure_current_resources(check):
    phase='staged-inputs' if OUT.exists() else 'before-output'
    if OUT.exists() or os.path.lexists(C/'RESOURCE_AUTHORIZATION.json.gz'):
        resource_authorization(check)
        return full_resources(check,phase)
    return proposal_resources(check,phase)


def draft(check):
    need(not os.path.lexists(OUT),'draft cannot stage or reuse historical output')
    basis=recheck_formal(check);current=sources(check);rp,tp=test_evidence(check,current)
    report=proposal_resources(check)
    capacity=validate_capacity(check,'before-run',resources=report)
    return dict(status='PASS_ACTIVE_EXECUTION_DRAFT_RESOURCE_AUTHORIZATION_REQUIRED',
        mode=MODE,formal_plan_pin=basis['evidence_pins']['readonly_plan'],
        source_pins=current,tests_pin=rp,tests_tool_pin=tp,resources=report,
        proposed_caps=CAPS,limits=LIMITS,context_path=str(CONTEXT),
        contract=plan_contract(),control_lifecycle=capacity,readonly=True,execution_admitted=False,
        transport_authorized=False,transport_started=False,initialization_started=False,
        compiler_started=False,resource_authorization_required=True)


def plan_contract():
    return dict(mode=MODE,criteria_sha256=fd.CRITERIA_SHA,
        old_resource_caps=formal.CAPS,proposed_execution_caps=CAPS,
        output_128_mib_is_current_formal_reservation=True,
        all_history_and_old_reserves_retained=True,initialization_reused=True,
        new_control_bytes=LIMITS['control_bytes'],backup_bytes=accounting.BACKUP_BOUND,external_code_bytes=512*1024,
        control_capacity_contract=fd.CONTROL_CAPACITY_CONTRACT,
        new_explicit_resource_authorization_required=True,
        separate_one_shot_transport_authorization_required=True)


def evidence(check,current):
    test_evidence(check,current)
    paths=dict(tests_pin='EXECUTION_TESTS_CURRENT_02.json.gz',tests_tool_pin='EXECUTION_TESTS_CURRENT_02_TOOL_RETURN.json',
        live_pin='EXECUTION_LIVE_CURRENT.json.gz',live_tool_pin='EXECUTION_LIVE_CURRENT_TOOL_RETURN.json',
        formal_host_pin='CURRENT_HOST_CHECK_01.json.gz',formal_host_tool_pin='CURRENT_HOST_CHECK_01_TOOL_RETURN.json')
    pins={k:pin(C/n,check) for k,n in paths.items()}
    for tool_key,report_key in (('tests_tool_pin','tests_pin'),('live_tool_pin','live_pin'),
                                ('formal_host_tool_pin','formal_host_pin')):
        fd.closed_tool(load(pins[tool_key],check,cap=2*2**20),pins[report_key])
    live=load(pins['live_pin'],check,cap=16*2**20)
    need(live['status']=='PASS_LIVE_NONTRANSPORT_PREFLIGHT' and exact(live['source_pins'],current) and
        live['transport_started'] is False,'current fixed-Python-only live qualification required')
    host=load(pins['formal_host_pin'],check,cap=16*2**20)
    basis=accounting.frozen_basis(check)
    need(host['status']=='PASS_CURRENT_ACTIVE_READONLY_HOST_V1' and host['mode']==MODE and
        host['readonly'] is True and host['execution_admitted'] is False and
        host['transport_authorized'] is False and host['transport_started'] is False and
        exact(host['source_pins'],current) and
        exact(host['formal_plan_pin'],basis['evidence_pins']['readonly_plan']),
        'new complete current Host proof required')
    return pins


def copy_input(original,destination,check):
    verify(original,check);need(not os.path.lexists(destination),'exclusive staging path required')
    with open(original['path'],'rb') as source,os.fdopen(os.open(destination,
        os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as target:
        while chunk:=source.read(2**20):check();target.write(chunk)
        target.flush();os.fsync(target.fileno())
    result=pin(destination,check);verify(original,check)
    need((result['sha256'],result['size_bytes'])==(original['sha256'],original['size_bytes']),'copy bytes differ')
    return result


def publish_analysis(value,check):
    # Full 370-group arrays belong to the already reserved output envelope.
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    need(len(raw)<32*2**20,'bounded analysis document')
    data=gzip.compress(raw,mtime=0)
    need(tree_bytes(OUT)+len(data)<LIMITS['output_bytes'],'analysis exceeds complete output envelope')
    check()
    path=OUT/'ANALYSIS.json.gz'
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    need(tree_bytes(OUT)<LIMITS['output_bytes'],'published output envelope exceeded')
    return pin(path,check)


def observed_transport(interpreted):
    # BEFORE_EXEC plus an empty/partial-only log does not establish exec success.
    count=interpreted['candidate']['original']['events']
    return True if type(count) is int and count>0 else None


def publish_process_evidence(value,check):
    """Retain every process field, including original errors, outside control."""
    limit=fd.CONTROL_CAPACITY_CONTRACT['process_evidence_bytes']
    target=OUT/'EXECUTION_PROCESS_EVIDENCE.json.gz'
    need(not os.path.lexists(target),'exclusive full process evidence artifact required')
    check.process_evidence_finalizing=True
    # Streaming avoids materializing an arbitrarily large error string twice.
    written=0
    with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as raw:
        with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,filename='') as packed:
            encoder=json.JSONEncoder(sort_keys=True,separators=(',',':'),allow_nan=False)
            for piece in encoder.iterencode(value):
                check();packed.write(piece.encode())
                written=raw.tell()
                need(written<limit and tree_bytes(OUT)<LIMITS['output_bytes'],
                     'full process evidence exceeds reserved output slot; partial artifact retained')
            packed.write(b'\n')
        raw.flush();os.fsync(raw.fileno())
    need(target.stat().st_size<=limit and tree_bytes(OUT)<LIMITS['output_bytes'],
         'full process evidence exceeds reserved output slot; artifact retained')
    return pin(target,check)


def close_process_evidence(result,check):
    """Return bounded control fields; original evidence remains byte-complete."""
    summary={k:result[k] for k in ('status','plan_pin','authorization_pin','claim_created',
        'native_attempted','transport_started','retry_performed') if k in result}
    check.process_evidence_finalizing=True
    check.finalizing=True
    try:
        summary['process_evidence_pin']=publish_process_evidence(result,check)
        summary['process_evidence_complete']=True
    except BaseException as error:
        summary.update(status='STOPPED_PROCESS_EVIDENCE_FAILURE_NO_RETRY',process_evidence_complete=False,
                       process_evidence_error_type=type(error).__name__,process_evidence_error=str(error)[:512])
        path=OUT/'EXECUTION_PROCESS_EVIDENCE.json.gz'
        if path.is_file():
            try:
                checkpoint=getattr(check,'closing_checkpoint',lambda:None)
                summary['partial_process_evidence_pin']=pin(path,checkpoint)
            except BaseException as observation_error:
                summary['partial_observation_error']=repr(observation_error)[:512]
    need(len(encoded(summary))<16*1024,'bounded final state and exact process evidence pin required')
    return summary


def prepare(check):
    need(not os.path.lexists(C/'EXECUTION_PLAN.json.gz') and not os.path.lexists(OUT),
         'fresh exclusive active preparation required')
    resource_auth=resource_authorization(check)
    basis=recheck_formal(check);current=sources(check);ev=evidence(check,current)
    before=full_resources(check,'before-output');check.resource_report=before
    python_pin,ps_pin=pin(fd.PYTHON,check),pin('/bin/ps',check)
    # Identity, actual same-Host permission, staging and PLAN publication share
    # this owner clock. The earlier full Python qualification is separate evidence.
    probe=process.preflight_probe(python_pin,ps_pin,C,check.started,check,fd.environment())
    preflight=publish('PREPARATION_PREFLIGHT.json.gz',dict(
        status='PASS_ACTIVE_PREPARATION_PREFLIGHT',mode=MODE,owner_started=check.started,
        formal_plan_pin=basis['evidence_pins']['readonly_plan'],source_pins=current,
        permission_probe=probe,transport_started=False,budget=check.facts()),check)
    data=basis['plan']['evidence'];runtime=data['runtime_pins']
    OUT.mkdir(mode=0o700);CONTEXT.mkdir(mode=0o700)
    staged={name:copy_input(original,CONTEXT/Path(original['path']).name,check)
            for name,original in data['original_input_pins'].items()}
    deck=copy_input(data['deck_pin'],CONTEXT/Path(data['deck_pin']['path']).name,check)
    plan=dict(schema=fd.SCHEMA,mode=MODE,preparation_preflight_pin=preflight,
        control_capacity_contract=fd.CONTROL_CAPACITY_CONTRACT,resource_authorization_pin=resource_auth,
        formal_plan_pin=basis['evidence_pins']['readonly_plan'],limits=LIMITS,caps=CAPS,
        source_pins=current,python_pin=python_pin,ps_pin=ps_pin,
        runtime_pin=runtime['Dragon'],runtime_library_pins={k:p for k,p in runtime.items() if k.startswith('lib/')},
        input_pins=data['original_input_pins'],staged_input_pins=staged,deck_pin=deck,
        context_path=str(CONTEXT),output_path=str(OUT),control_path=str(C),
        claim_path=str(C/'EXECUTION_CLAIM.json'),fd_receipt_path=str(C/'EXECUTION_FD_BEFORE_EXEC.json'),
        run_invocation_path=str(C/'EXECUTION_RUN_INVOCATION.json'),authorization_path=str(C/'EXECUTION_AUTHORIZATION.json.gz'),
        criteria_sha256=fd.CRITERIA_SHA,baseline_log_pin=data['baseline_log_pin'],evidence=ev,
        transport_authorized_by_plan=False,execution_authorization_separate=True)
    fd.validate_shape(plan);fd.verify_preparation_preflight(plan,check);fd.verify_stage(plan,check)
    after=full_resources(check,'staged-inputs')
    need(exact(current,after['new_source_pins']),'complete current source closure differs')
    validate_capacity(check,'before-run',resources=after,additional_bytes=len(encoded(plan)))
    plan_pin=publish('EXECUTION_PLAN.json.gz',plan,check)
    return dict(status='PASS_EXECUTION_PREPARED_AUTHORIZATION_REQUIRED',plan_pin=plan_pin,
        preparation_owner_started=check.started,
        resource_summary=resource_summary(after),source_pins=current,execution_admitted=False,
        transport_authorized=False,transport_started=False)


def check_plan(plan_pin,check,*,require_authorization=False):
    need(plan_pin['path']==str(C/'EXECUTION_PLAN.json.gz'),'fixed preparation PLAN required')
    plan=load(plan_pin,check,cap=2*2**20);fd.validate_shape(plan)
    need(not os.path.lexists(plan['claim_path']) and not os.path.lexists(plan['fd_receipt_path']),'native claim already consumed')
    need(exact(resource_authorization(check),plan['resource_authorization_pin']),'resource authorization changed')
    basis=recheck_formal(check);current=sources(check)
    need(exact(current,plan['source_pins']) and exact(evidence(check,current),plan['evidence']),'current implementation/evidence differs')
    data=basis['plan']['evidence'];runtime=data['runtime_pins']
    need(exact(plan['runtime_pin'],runtime['Dragon']) and exact(plan['runtime_library_pins'],
        {k:p for k,p in runtime.items() if k.startswith('lib/')}) and exact(plan['input_pins'],data['original_input_pins']) and
        exact(plan['baseline_log_pin'],data['baseline_log_pin']) and
        (plan['deck_pin']['sha256'],plan['deck_pin']['size_bytes'])==(data['deck_pin']['sha256'],data['deck_pin']['size_bytes']),
        'unchanged scientific runtime and inputs required')
    fd.verify_preparation_preflight(plan,check);fd.verify_stage(plan,check)
    need({p.name for p in OUT.iterdir()}=={'context'},'output must contain only prepared inputs')
    for key,role in (('python_pin','python'),('ps_pin','ps')):
        verify(plan[key],check,tool=True);fd.shared.tool_contract(plan[key],role)
    auth_pin=None
    if require_authorization:
        auth_pin=pin(plan['authorization_path'],check)
        fd.validate_authorization(load(auth_pin,check,cap=32*2**10),plan_pin)
    report=full_resources(check,'staged-inputs');fd.verify_stage(plan,check)
    need(exact(current,report['new_source_pins']),'resource/source union differs')
    result=dict(status='PASS_EXECUTION_ADMISSION' if require_authorization else 'PASS_READONLY_EXECUTION_READINESS',
        plan_pin=plan_pin,resources=report,source_pins=current,authorization_pin=auth_pin,
        owner_started=check.started,execution_admitted=require_authorization,
        transport_authorized=require_authorization,transport_started=False)
    result['control_lifecycle']=validate_capacity(check,'before-run',resources=report,admission_document=result)
    return result


def run(plan_pin,check):
    # Missing authorization stops before any probe, declaration or process.
    plan=load(plan_pin,check,cap=2*2**20);fd.validate_shape(plan)
    auth_pin=pin(plan['authorization_path'],check)
    fd.validate_authorization(load(auth_pin,check,cap=32*2**10),plan_pin)
    need(exact(sources(check),plan['source_pins']),'run source closure differs')
    need(exact(resource_authorization(check),plan['resource_authorization_pin']),'run resource authorization differs')
    validate_capacity(check,'before-run')
    publish('EXECUTION_RUN_INVOCATION.json',dict(plan_pin=plan_pin,authorization_pin=auth_pin,
        owner_pid=os.getpid(),owner_started=check.started,no_retry=True),check)
    result=dict(status='STOPPED_BEFORE_NATIVE_NO_RETRY',plan_pin=plan_pin,authorization_pin=auth_pin,
        claim_created=False,native_attempted=False,transport_started=False,retry_performed=False)
    try:
        check.resource_report=full_resources(check,'output-present')
        result['permission_probe']=process.preflight_probe(plan['python_pin'],plan['ps_pin'],C,check.started,check,fd.environment())
        args=[fd.PYTHON,'-B','-s','-S',str(Path(__file__).absolute()),'check','--authorize',
            '--owner-start',str(check.started),'--report','EXECUTION_LIVE_ADMISSION.json.gz']
        monitor=process.monitor_bounded(args,C,None,C/'EXECUTION_LIVE_ADMISSION.log',check.started,120,check,fd.environment(),
            python_pin=plan['python_pin'],ps_pin=plan['ps_pin'],role='readonly_check')
        result['admission_monitor']=monitor;process.validate_closed_monitor(monitor,'readonly_check')
        admission_pin=pin(C/'EXECUTION_LIVE_ADMISSION.json.gz',check)
        admission=load(admission_pin,check,cap=16*2**20)
        need(admission['status']=='PASS_EXECUTION_ADMISSION' and exact(admission['plan_pin'],plan_pin) and
            exact(admission['authorization_pin'],auth_pin) and admission['owner_started']==check.started,'same-Host live admission required')
        check.resource_report=admission['resources'];check();fd.verify_stage(plan,check)
        need(time.monotonic()-check.started<250,'reserve full FD/native window and bounded analysis/closeout before claim')
        args=[fd.PYTHON,'-B','-s','-S',str(fd.SELF),'--plan-pin',json.dumps(plan_pin),'--claim-pin','{}']
        process.validate_request(args,CONTEXT,None,OUT/'axial.log',check.started,20,check,fd.environment(),plan['python_pin'],plan['ps_pin'],'native_once')
        capacity=validate_capacity(check,'before-claim',resources=check.resource_report)
        reservation=dict(schema=fd.RESERVATION_SCHEMA,plan_pin=plan_pin,source_pins=plan['source_pins'],capacity_contract=fd.CONTROL_CAPACITY_CONTRACT,phase='before-claim',control_bytes=capacity['current_control_bytes'],remaining_bytes=capacity['remaining_bytes'],required_remaining_bytes=capacity['required_remaining_bytes'])
        # The reservation and claim are already present at FD validation; do
        # not spend the future ancillary slot on these pre-FD publications.
        validate_capacity(check,'before-claim',additional_bytes=len(encoded(reservation))+16*1024)
        need(len(encoded(reservation))+16*1024<=fd.CONTROL_CAPACITY_CONTRACT['ancillary_bytes'],
             'reservation, claim and FD receipt exceed ancillary slot')
        capacity_pin=publish('EXECUTION_CONTROL_RESERVATION.json.gz',reservation,check)
        claim=dict(control_capacity_pin=capacity_pin,schema=fd.CLAIM_SCHEMA,plan_pin=plan_pin,authorization_pin=auth_pin,live_admission_pin=admission_pin,
            owner_pid=os.getpid(),owner_started=check.started,created_monotonic=time.monotonic(),native_attempts_allowed=1,retries=0)
        fd.validate_claim(claim,plan_pin,auth_pin,owner_pid=os.getpid(),now=time.monotonic())
        claim_pin=publish('EXECUTION_CLAIM.json',claim,check);result.update(claim_created=True,claim_pin=claim_pin,live_admission_pin=admission_pin)
        args[-1]=json.dumps(claim_pin)
        result.update(native_attempted=True,transport_started=None)
        monitor=process.monitor_bounded(args,CONTEXT,None,OUT/'axial.log',check.started,20,check,fd.environment(),
            python_pin=plan['python_pin'],ps_pin=plan['ps_pin'],role='native_once')
        result.update(native_monitor=monitor,native_attempted=monitor['native_launcher_attempted'],transport_started=None)
        if (OUT/'axial.log').is_file():result['log_pin']=pin(OUT/'axial.log',check)
        result['closure']=process.validate_closed_monitor(monitor,'native_once')
        receipt_pin=pin(plan['fd_receipt_path'],check);receipt=load(receipt_pin,check,cap=64*2**10)
        need(receipt['PID']==monitor['pid'] and receipt['owner_pid']==os.getpid() and
            exact(receipt['claim_pin'],claim_pin) and exact(receipt['plan_pin'],plan_pin) and
            exact(receipt['runtime_pin'],plan['runtime_pin']) and exact(receipt['stdin_pin'],plan['deck_pin']), 'same-PID FD execution receipt required')
        result['fd_before_exec_pin']=receipt_pin
        logfile=pin(OUT/'axial.log',check);result['log_pin']=logfile
        interpreted=analysis.analyze_paths(logfile['path'],plan['baseline_log_pin']['path'],
            candidate_compression='none',candidate_sha256=logfile['sha256'],baseline_compression='none',
            baseline_sha256=plan['baseline_log_pin']['sha256'],expected_contract_sha256=fd.CRITERIA_SHA,check=check)
        result['analysis_pin']=publish_analysis(interpreted,check)
        result['conditional_response']=interpreted['conditional_response']
        result.update(status='BOUNDED_TRIAL_CLOSED_NO_RETRY',transport_started=observed_transport(interpreted))
        for p in plan['input_pins'].values():verify(p,check)
        result['original_initialization_unchanged']=True
    except BaseException as error:
        result['error']=type(error).__name__+': '+str(error)
        if result['claim_created']:result['status']='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY'
        if isinstance(error,process.ProbeRefusal):result['permission_probe']=error.report
        for key,path in (('fd_before_exec_pin',Path(plan['fd_receipt_path'])),('log_pin',OUT/'axial.log')):
            try:
                if path.is_file():result[key]=pin(path,check)
            except BaseException as observation_error:result[key+'_observation_error']=repr(observation_error)
    result=close_process_evidence(result,check)
    try:
        for p in plan['input_pins'].values():verify(p,check)
        result['original_initialization_unchanged']=True
        result['final_resources']=full_resources(check,'output-present')
    except BaseException as error:
        result['final_resource_error']=repr(error)[:512];result['status']='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY'
    check.finalizing=True
    return result


def ban_process(event,args):
    if event.startswith(('subprocess.','os.exec','os.spawn','os.posix_spawn','os.fork')) or event in ('os.system','os.kill','os.killpg'):
        raise RuntimeError('pure preparation/test checker cannot start processes')


class FixtureScope:
    def __init__(self,check):
        self.check_owner=check
        self.base=accounting.draft_pool_check(0,check)['current_bytes']
        self.path=C/'tests-tmp';need(not os.path.lexists(self.path),'fresh fixture scope required')
        self.path.mkdir(mode=0o700);self.identity=(self.path.stat().st_dev,self.path.stat().st_ino)
        self.peak=0;self.old_tempdir=tempfile.tempdir;self.old_class=tempfile.TemporaryDirectory
        scope=self
        class CountedDirectory(self.old_class):
            def __init__(self,*args,**kwargs):
                need(len(args)<3,'positional tempfile directory refused')
                kwargs['dir']=str(scope.path);super().__init__(*args,**kwargs)
            def cleanup(self):
                scope.check();return super().cleanup()
        tempfile.tempdir=str(self.path);tempfile.TemporaryDirectory=CountedDirectory
    def check(self):
        self.check_owner()
        need((self.path.stat().st_dev,self.path.stat().st_ino)==self.identity,'fixture identity changed')
        linked=formal.checks.fixture_bytes(self.path)
        unlinked=accounting.owned_open_unlinked([os.getpid()],self.check_owner)['bytes']
        self.peak=max(self.peak,linked+unlinked)
        need(self.base+self.peak<accounting.DRAFT_POOL_BOUND,'complete draft plus fixture peak exceeds 2 MiB')
    def close(self):
        tempfile.tempdir=self.old_tempdir;tempfile.TemporaryDirectory=self.old_class
        self.check();need(not any(self.path.iterdir()),'fixture remnants retained');self.path.rmdir()
        return dict(status='PASS_OWNED_EMPTY_FIXTURE_RECLAIMED',path=str(self.path),
            all_fixture_bytes_count_as_source=True,linked_and_unlinked_peak_bytes=self.peak,
            nonfixture_bytes=self.base,total_peak_bytes=self.base+self.peak,
            full_shared_draft_pool_bytes=accounting.DRAFT_POOL_BOUND,
            no_frozen_build_root_reused=True,removed_empty_directory=True)


def tests(check):
    current=sources(check);suite,ids=expected_test_ids();executed=[]
    sys.addaudithook(ban_process);workspace=FixtureScope(check)
    class CheckedResult(unittest.TextTestResult):
        def startTest(self,test):
            workspace.check();executed.append(test.id());super().startTest(test)
        def stopTest(self,test):
            super().stopTest(test);workspace.check()
    stream=io.StringIO()
    try:result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=CheckedResult).run(suite)
    finally:fixture=workspace.close()
    need(exact(current,sources(check)),'sources changed during regression')
    return dict(status='PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',modules=list(TEST_MODULES),
        tests=result.testsRun,declared=ids,executed=executed,failures=len(result.failures),errors=len(result.errors),
        skipped=len(result.skipped),detail=stream.getvalue(),source_pins=current,
        fixture_workspace=fixture,transport_started=False)


def probe(check):
    resource_authorization(check)
    current=sources(check);check.resource_report=full_resources(check,'staged-inputs' if OUT.exists() else 'before-output')
    result=process.run_live(pin(fd.PYTHON,check),pin('/bin/ps',check),C,check.started,check,fd.environment())
    return dict(status='PASS_LIVE_NONTRANSPORT_PREFLIGHT' if result['status']=='PASS_FIXED_PYTHON_PROCESS_PROBES_NO_TRANSPORT' else 'STOPPED_PYTHON_PROBES',
        source_pins=current,probes=result,transport_started=False,resources=check.resource_report)


def preserve_preparation_failure(error,check):
    check.finalizing=True
    class Closing:
        resources_authorized=True
        finalizing=False
        def __call__(self):check.closing_checkpoint()
    value=dict(status='STOPPED_PREPARATION_FAILURE_NO_TRANSPORT',error_type=type(error).__name__,
        error=str(error)[:4096],transport_started=False,initialization_started=False,
        owner_started=check.started,budget=check.facts())
    if isinstance(error,process.ProbeRefusal):value['permission_probe']=error.report
    # This still keeps the future transport final slot; it does not promote
    # a failed preparation to execution or relax the absolute Host/control cap.
    return publish('PREPARATION_FAILURE.json.gz',value,Closing())


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('mode',choices=('tests','resources','current-host','draft','probe','prepare','check','run'))
    parser.add_argument('--report',required=True);parser.add_argument('--owner-start',type=float)
    parser.add_argument('--authorize',action='store_true');args=parser.parse_args()
    need(args.mode!='run' or args.report=='EXECUTION_RESULT.json.gz','fixed final receipt filename required')
    need(args.mode=='check' or not args.authorize,'authorization option is only for same-Host checker')
    need(args.owner_start is None or (args.mode=='check' and 0<args.owner_start<=STARTED),
         'only the internal checker may inherit an earlier owner clock')
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'canonical Python -B -s -S required')
    check=Budget(STARTED if args.owner_start is None else args.owner_start)
    def alarm(*unused):raise TimeoutError('300 second complete Host deadline')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.001,300-(time.monotonic()-check.started)))
    try:
        if args.mode in ('resources','current-host','draft','check'):sys.addaudithook(ban_process)
        if args.mode=='tests':result=tests(check)
        elif args.mode=='resources':result=dict(status='PASS_COMPLETE_RESOURCE_PROPOSAL_NOT_AUTHORIZED',resources=measure_current_resources(check),transport_started=False,execution_admitted=False,resource_authorization_required=True)
        elif args.mode=='current-host':result=current_host(check)
        elif args.mode=='draft':result=draft(check)
        elif args.mode=='probe':result=probe(check)
        elif args.mode=='prepare':result=prepare(check)
        elif args.mode=='check':result=check_plan(pin(C/'EXECUTION_PLAN.json.gz',check),check,require_authorization=args.authorize)
        else:result=run(pin(C/'EXECUTION_PLAN.json.gz',check),check)
        result['budget']=check.facts()
        if args.mode in ('prepare','check'):
            validate_capacity(check,'before-claim' if args.mode=='check' and args.authorize else 'before-run',
                              additional_bytes=len(encoded(result)))
        saved=publish(args.report,result,check)
        print(json.dumps(dict(status=result['status'],report_pin=saved,budget=check.facts(),tests=result.get('tests'))),flush=True)
        return 0 if result['status'].startswith(('PASS','BOUNDED_TRIAL_CLOSED')) else 1
    except BaseException as error:
        refusal=dict(status='REFUSED_NO_RETRY',error=repr(error),transport_retry=False)
        if args.mode in ('prepare','probe') and check.resources_authorized:
            try:refusal['failure_report_pin']=preserve_preparation_failure(error,check)
            except BaseException as close_error:refusal['failure_publication_error']=repr(close_error)
        print(json.dumps(refusal),flush=True);return 1
    finally:signal.setitimer(signal.ITIMER_REAL,0)


if __name__=='__main__':raise SystemExit(main())
