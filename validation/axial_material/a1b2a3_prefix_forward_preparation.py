"""Authorized full-build preparation; independent read-only resource workers.

The previous 182 roots and all reserves survive. New implementation payload
consumes the explicit 1 MiB reserve; new four role trees have independent full
physical/source envelopes. Historical qualifications are provenance only.
No entry here launches a compiler, runtime, initialization or transport.
"""
from __future__ import annotations
import time
STARTED = time.monotonic()
import argparse
import gzip
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[2]
FOLDER, RUNTIME = ROOT/'validation/axial_material', ROOT/'runtime/a1b2a3'
sys.path[:0] = [str(FOLDER), str(RUNTIME)]
import a1b2a3_prefix_packaging_resources as old
import a1b2a3_prefix_plan_resources as plan_resources
import a1b2a3_prefix_execution_resources as execution
import a1b2a3_prefix_forward_resources as forward
import a1b2a3_prefix_forward_build_resources as proposal
import a1b2a3_prefix_forward_build_draft as draft
import prefix_forward_build as builder

need, exact = old.need, old.exact
pin, read, verify = old.pin, old.read, old.verify
raw_json = old.previous.raw_json
MIB = 2**20
PATHS = dict(draft.PATHS)
C = Path(PATHS['control'])
CONTROL_ROOT = C
CAPS = dict(proposal.PROPOSED_CAPS)
LIMITS = dict(old.LIMITS)
PHYSICAL, SOURCE_ENVELOPES = dict(proposal.PHYSICAL), dict(proposal.SOURCE)
ENVELOPES = dict(export_bytes=PHYSICAL['export'],build_tree_bytes=PHYSICAL['build'],
                 candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=PHYSICAL['control'])
FINAL_RECEIPT_RESERVE_BYTES = 128*1024
NORMAL_CONTROL_LIMIT_BYTES = PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES
ROLES, OPERATIONS, PHASES = tuple(PHYSICAL), ('build',), ('prepare','before','after')
THREADS = ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
TOOL_ROLES = set('fc cc cpp make ar otool install_name_tool codesign xcrun ps python'.split())
NEW_SOURCE_NAMES = (
    'validation/axial_material/a1b2a3_prefix_forward_preparation.py',
    'validation/axial_material/test_a1b2a3_prefix_forward_preparation.py',
    'runtime/a1b2a3/prefix_forward_worker.py',
    'runtime/a1b2a3/test_prefix_forward_worker.py',
    'runtime/a1b2a3/prefix_forward_supervisor.py',
    'runtime/a1b2a3/test_prefix_forward_supervisor.py',
    'validation/axial_material/a1b2a3_prefix_forward_binding.py',
    'validation/axial_material/test_a1b2a3_prefix_forward_binding.py')
DRAFT = execution.OUT/'PREFIX_FORWARD_CANDIDATE_BUILD_DRAFT_20261031_03.json.gz'
DRAFT_SHA = 'f75fa3668c2e04010f012ff902ffb3750bd9a972629dd3bcaba58fd6cdf81fe4'
COMPLETION = execution.OUT/'PREFIX_FORWARD_CANDIDATE_BUILD_COMPLETION_20261031.json.gz'
COMPLETION_SHA = 'b36a180d9e4c8cb6f044520fd7d9e22e4ea886ba90d784721c15b7c0fbe436ee'
OLD_SOURCE_SHA = 'ab0b6524f5885818b028f970bbe7aa71b84316352152d96f57f94e7d6fd5cd2e'
RESOURCE_SCHEMA = 'SPOT_PREFIX_FORWARD_PREPARATION_RESOURCES_V1'
PREPARATION_SCHEMA = 'SPOT_PREFIX_FORWARD_PREPARATION_V1'
AUTHORIZATION_SCHEMA = 'SPOT_PREFIX_FORWARD_PREPARATION_AUTHORIZATION_V1'
TEST_SCHEMA = 'SPOT_PREFIX_FORWARD_PREPARATION_PURE_TESTS_V1'
AUDIT_SCHEMA = 'SPOT_PREFIX_FORWARD_PREPARATION_RESOURCE_WORKER_V1'
LAUNCH_SCHEMA = 'SPOT_PREFIX_FORWARD_BUILD_LAUNCH_V1'
LAUNCH_SCHEMAS = {'build':LAUNCH_SCHEMA}
ALLOWED_OPERATIONS = ['prefix-forward-full-build-and-readonly-binding']
HISTORICAL_SCOPE = 'historical provenance only; no new object equivalence'
TEST_MODULES = tuple(dict.fromkeys((*draft.validation.PURE_MODULES,
    'test_prefix_forward_recipe','test_a1b2a3_prefix_forward_build_resources',
    'test_prefix_forward_diagnostic','a1b2a3_prefix_forward_build_draft',
    'test_prefix_control_build_v5','test_prefix_control_supervisor_v5',
    'test_a1b2a3_prefix_control_binding_v5',
    'test_a1b2a3_prefix_forward_preparation','test_prefix_forward_worker',
    'test_prefix_forward_supervisor','test_a1b2a3_prefix_forward_binding')))


def digest(value): return hashlib.sha256(raw_json(value)).hexdigest()
def integer(value,name): return proposal.integer(value,name)
def finite(value): return type(value) in (int,float) and math.isfinite(value)
def environment():
    return dict(python_executable=str(Path(sys.executable).resolve()),python_version=sys.version,
                uid=os.getuid(),euid=os.geteuid(),uname=list(os.uname()),
                threads={name:os.environ.get(name) for name in THREADS})


def owner_clock(started, *, finalization_only=False):
    need(type(finalization_only) is bool and finite(started) and 0 <= started <= time.monotonic()
         and time.monotonic()-started < (300 if finalization_only else 290),
         'same original owner clock within phase deadline required')
    return started


class Budget:
    def __init__(self, started, *, worker=False, finalization_only=False):
        need(type(worker) is bool and type(finalization_only) is bool and
             (not finalization_only or worker),'only after audit may use finalization time')
        self.started=owner_clock(started,finalization_only=finalization_only)
        self.worker,self.finalization_only=worker,finalization_only
        self.worker_started=STARTED
    def check(self):
        owner_clock(self.started,finalization_only=self.finalization_only)
        if self.worker: need(time.monotonic()-self.worker_started<20,'20s audit child cap')
        need(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<512*MIB,'512MiB audit RSS cap')
        need(threading.active_count()==1,'single-thread resource worker required')
    def facts(self):
        self.check()
        return dict(elapsed_seconds=time.monotonic()-self.started,
            worker_elapsed_seconds=time.monotonic()-self.worker_started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,
            worker_cap_seconds=20 if self.worker else None,finalization_only=self.finalization_only)


validate_budget = old.validate_budget


def frozen_basis(check=lambda:None):
    value,dp=read(DRAFT,check); completion,cp=read(COMPLETION,check)
    need(dp['sha256']==DRAFT_SHA and cp['sha256']==COMPLETION_SHA,'exact final03/completion anchors required')
    need(value.get('schema')=='SPOT_PREFIX_FORWARD_FULL_BUILD_DRAFT_V1' and
         value.get('status')=='PASS_FULL_BUILD_PROPOSAL_AUTHORIZATION_REQUIRED' and
         value.get('authorization_checked') is False and value.get('transport_started') is False,
         'unchanged unadmitted proposal basis required')
    need(completion.get('status')=='PASS_FINAL_READONLY_RECHECK' and completion.get('source_count')==153
         and completion.get('root_count')==186 and completion.get('build_started') is False,
         'complete final read-only closure required')
    sources=value['source_pins']
    need(len(sources)==153 and digest(sources)==OLD_SOURCE_SHA,'frozen exact 153-source closure required')
    need(exact(value['proposed_paths'],PATHS) and exact(value['proposal']['proposed_caps'],CAPS)
         and len(value['retained_basis']['root_paths'])==182,'frozen paths, caps and 182 roots required')
    tool,tp=read(DRAFT.with_name(DRAFT.name.removesuffix('.json.gz')+'_TOOL_RETURN.json'),check)
    terminal=tool.get('terminal',{})
    need(terminal.get('exit_code')==0,'actual final03 terminal must close successfully')
    result=json.loads(terminal['output'].strip())
    need(result.get('status')==value['status'] and result.get('tests')==609
         and exact(result.get('report_pin'),dp) and result.get('transport_started') is False,
         'actual final03 terminal/report binding required')
    for p in (completion['closed_terminal_pin'],completion['retention_pin']): verify(p,check)
    for name,p in sources.items():
        need(name==p['path'],'source map pathname changed'); verify(p,check)
    anchors=dict(draft_pin=dp,draft_terminal_pin=tp,completion_pin=cp,
                 retention_pin=completion['retention_pin'],closed_terminal_pin=completion['closed_terminal_pin'])
    return value,anchors


def validate_source_closure(sources, inherited):
    expected=set(inherited)|{str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(len(inherited)==153 and len(expected)==161 and type(sources) is dict and set(sources)==expected,
         'exact disjoint frozen 153 plus eight implementation files required')
    need(all(exact(sources.get(name),p) for name,p in inherited.items()),'frozen source identity changed')
    need(all(p.get('path')==name for name,p in sources.items()),'source pin pathname differs')
    size=sum(integer(sources[str(ROOT/name)]['size_bytes'],name) for name in NEW_SOURCE_NAMES)
    need(size<proposal.FUTURE_EXTERNAL_SOURCE,'explicit implementation source exceeds 1MiB reserve')
    return size


def frozen_source_subset(sources):
    added={str(ROOT/name) for name in NEW_SOURCE_NAMES}
    inherited={name:p for name,p in sources.items() if name not in added}
    need(len(inherited)==153 and digest(inherited)==OLD_SOURCE_SHA,'frozen 153-source subset changed')
    validate_source_closure(sources,inherited)
    return inherited


def current_sources(check=lambda:None):
    basis,anchors=frozen_basis(check)
    sources=dict(basis['source_pins'])
    for name in NEW_SOURCE_NAMES:
        p=ROOT/name; need(str(p) not in sources,'new implementation overlaps frozen source')
        sources[str(p)]=pin(p,check)
    validate_source_closure(sources,basis['source_pins'])
    execution.validate_dynamic_sources(sources)
    return sources,anchors


def tools_now(check=lambda:None):
    tools,aliases=old.previous.tools_now(check)
    tool_alias_rebinding(tools,aliases,check)
    return tools,aliases


def tool_alias_rebinding(tools,aliases,check=lambda:None):
    """One explicit alias change; every binary identity remains the frozen one.

    The draft used the python3 link; historical GC used its python3.12 target.
    This new scope invokes the canonical target and records the transition,
    without changing either historical document or accepting another tool.
    """
    basis,dp=read(DRAFT,check)
    need(dp['sha256']==DRAFT_SHA,'frozen alias-rebinding authority required')
    previous=basis['tools'];before=previous['aliases']
    need(set(tools)==set(aliases)==set(before)==TOOL_ROLES and exact(tools,previous['pins']),
         'all eleven complete frozen tool pins must remain identical')
    old_python=Path(before['python']);canonical=old_python.with_name('python3.12')
    need(old_python.name=='python3' and str(canonical)==tools['python']['path'],
         'only same-directory python3 to canonical python3.12 rebinding allowed')
    expected=dict(before,python=str(canonical))
    need(exact(aliases,expected),'other ten aliases unchanged; exact canonical Python alias required')
    need(str(Path(sys.executable).absolute())==str(canonical),
         'current interpreter must be invoked using the new canonical Python path')
    need(str(old_python.resolve(strict=True))==str(canonical.resolve(strict=True))==tools['python']['path'],
         'old and new Python aliases must resolve to the same canonical pinned executable')
    for role,p in tools.items():
        check();need(str(Path(aliases[role]).resolve(strict=True))==p['path'],'current tool alias target changed:'+role)
        verify(p,check,tool=True)
    return dict(schema='SPOT_PREFIX_FORWARD_PYTHON_ALIAS_REBINDING_V1',scope=str(C),draft_pin=dp,
        changed_roles=['python'],before_aliases=before,after_aliases=dict(aliases),
        unchanged_full_tool_pins=tools,old_python_alias=str(old_python),new_python_alias=str(canonical),
        resolved_python_target=tools['python']['path'],current_python_executable=sys.executable,
        all_eleven_binary_identities_unchanged=True,other_ten_aliases_unchanged=True,
        historical_documents_modified=False,transport_authorized=False)


def validate_tool_alias_rebinding(proof,tools,aliases,check=lambda:None):
    need(exact(proof,tool_alias_rebinding(tools,aliases,check)),
         'persistent same-binary Python alias-rebinding proof changed')
    return proof


def common_fields():
    return dict(scope=str(C),control='first-forward-prefix',paths=dict(PATHS),limits=dict(LIMITS),
        resource_caps=dict(CAPS),envelopes=dict(ENVELOPES),source_envelopes=dict(SOURCE_ENVELOPES),
        environment=environment(),transport_authorized=False,initialization_authorized=False,
        execution_admitted=False)


def operation_path(stem,operation):
    need(operation=='build' and stem in ('PREPARATION','RESOURCES'),'known preparation evidence required')
    return C/(stem+'_BUILD.json.gz')
def launch_path(operation):
    need(operation=='build','known build operation required'); return C/'BUILD_LAUNCH.json.gz'
def audit_report_path(operation,phase):
    need(operation=='build' and phase in ('before','after'),'known audit operation/phase required')
    return C/('RESOURCE_AUDIT_BUILD_'+phase.upper()+'.json.gz')
def audit_workspace(operation,phase):
    need(operation=='build' and phase in ('before','after'),'known audit workspace required')
    return C/('resource-audit-build-'+phase)


def zero_usage(): return {role:dict(bytes=0,source_bytes=0,files=0) for role in ROLES}
def validate_usage(usage):
    need(type(usage) is dict and set(usage)==set(ROLES),'all four role usages required')
    for role,row in usage.items():
        need(type(row) is dict and set(row)=={'bytes','source_bytes','files'},'exact role usage fields')
        for key,value in row.items(): integer(value,role+'.'+key)
        need(row['source_bytes']<=row['bytes']<=PHYSICAL[role] and
             row['source_bytes']<=SOURCE_ENVELOPES[role],'physical/source role envelope exceeded')
    return usage


def scan_roles(check=lambda:None):
    rows=zero_usage()
    for role,value in PATHS.items():
        root=old.previous.safe(value)
        if not os.path.lexists(root): continue
        need(root.is_dir(),'ordinary role directory required')
        for path in sorted(root.rglob('*')):
            check(); info=path.lstat()
            need(not stat.S_ISLNK(info.st_mode),'linked role object refused')
            if stat.S_ISDIR(info.st_mode): continue
            need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'ordinary single-link role file required')
            row=rows[role]; row['files']+=1; row['bytes']+=info.st_size
            rel=str(path.relative_to(root))
            eligible=(role=='candidate' and rel in old.previous.frozen.RUNTIME_NAMES) or (
                role=='build' and (path.suffix in ('.o','.a') or (
                rel.startswith('runtime/') and rel[8:] in old.previous.frozen.RUNTIME_NAMES)))
            if not (eligible and old.previous.binary_content(path)): row['source_bytes']+=info.st_size
            need(old.previous.identity._identity(path.lstat())==old.previous.identity._identity(info),
                 'role file changed during boundary scan')
    return validate_usage(rows)


def retained_resources(sources,check):
    """Same historical arithmetic, without an obsolete 290s wrapper clock.

    The caller enforces the single original owner clock. All native sources are
    explicitly passed to the low-level collector, so its exact source map is
    already complete; forward.extend adds no duplicate native payload.
    """
    frozen=execution.frozen_basis(check)
    retired=old.assert_retired_paths_absent(check)
    base=old.accounting.collect_evidence(check,extra_sources=map(Path,sources),phase='output-present')
    need(exact(base['new_source_pins'],sources) and base['implementation_source_inventory_complete'] is True
         and base['pending_expected_source_paths']==[],'complete declared collector closure required')
    roots=plan_resources.roots_with_new_scope(old.complete_roots(base))
    need(exact(roots,frozen['root_paths']),'all inherited 182 root paths must survive')
    controls={p:old.previous.bytes_in(Path(p)) for p in old.CONTROLS}
    usage=old.scan_roles(check)
    old_forecast=old.project_budget(base,controls,role_usage=usage)
    control=plan_resources.new_control_inventory(check); output=execution.output_inventory(check)
    value=execution.extend_ledger(old_forecast,control_bytes=sum(p['size_bytes'] for p in control.values()),
                                  output_bytes=sum(p['size_bytes'] for p in output.values()))
    python=dict(schema=execution.SCHEMA,root_paths=roots,new_source_pins=sources,values=value,
        implementation_source_inventory_complete=True,pending_expected_source_paths=[],
        filesystem_free_bytes=base['filesystem_free_bytes'],baseline_open_unlinked_bytes=base['baseline_open_unlinked_bytes'],
        inherited_resource_audit=base,control_actual_bytes=controls,role_usage=usage,
        retained_preparation_forecast=old_forecast,control_inventory=control,output_inventory=output,
        evidence_pins=frozen['evidence_pins'],execution_admitted=False,transport_authorized=False)
    native={name:p for name,p in sources.items() if Path(name).suffix in ('.f','.f90')}
    result=forward.extend(python,native,root=ROOT)
    result['current_candidate_envelopes']=forward.envelope_usage()
    need(exact(retired,old.assert_retired_paths_absent(check)),'retired roots changed')
    need(exact(controls,{p:old.previous.bytes_in(Path(p)) for p in old.CONTROLS}) and
         exact(usage,old.scan_roles(check)) and exact(control,plan_resources.new_control_inventory(check)) and
         exact(output,execution.output_inventory(check)),'retained role/control/output boundary changed')
    return result


def project_budget(base,usage,implementation_bytes):
    validate_usage(usage); integer(implementation_bytes,'implementation bytes')
    need(implementation_bytes<proposal.FUTURE_EXTERNAL_SOURCE,'implementation reserve exceeded')
    expected=proposal.project(base,new_paths=PATHS,proposed_caps=CAPS)
    values=dict(expected['values']); remaining=proposal.FUTURE_EXTERNAL_SOURCE-implementation_bytes
    # Actual implementation is already in the collector and measured free.
    for key in proposal.FIELDS[:3]: values[key]-=implementation_bytes
    values[proposal.FIELDS[3]]+=implementation_bytes+sum(row['bytes'] for row in usage.values())
    need(values.get('old_output_reserves_reused') is False,
         'retained ledger must preserve all old output reserves without reuse')
    gates=proposal.gates(values,CAPS)
    old_values=base['values']
    gates.update(old_output=0<=old_values['future_output_bytes']<execution.OUTPUT_BOUND,
                 old_control=0<=old_values['admission_control_current_bytes']<execution.CONTROL_BOUND)
    return dict(values,gates=gates,root_count=186,complete_directory_reserve_bytes=sum(PHYSICAL.values()),
        directory_actual_bytes=sum(row['bytes'] for row in usage.values()),
        directory_remaining_bytes=sum(PHYSICAL.values())-sum(row['bytes'] for row in usage.values()),
        source_envelope_bytes=sum(SOURCE_ENVELOPES.values()),
        implementation_actual_bytes=implementation_bytes,implementation_remaining_bytes=remaining,
        implementation_full_reserve_bytes=proposal.FUTURE_EXTERNAL_SOURCE,
        additional_source_disk_reserve_bytes=CAPS['source_bytes']-proposal.REFERENCE_CAPS['source_bytes'],
        additional_fresh_cap_history_free_reserve_bytes=CAPS['fresh_bytes']-proposal.REFERENCE_CAPS['fresh_bytes'],
        all_existing_reserves_retained=True,implementation_actual_counted_once=True,
        old_caps_comparison_only=True,old_reference_gates=dict(base['gates']),
        old_output_reserves_reused=False,old_build_slots_reused=False)


def validate_retained(value,sources):
    """Recompute every intermediate reserve, without invoking historical caps."""
    python=value['original_python_accounting'];base=python['inherited_resource_audit']
    need(exact(base['new_source_pins'],sources) and base['implementation_source_inventory_complete'] is True
         and base['pending_expected_source_paths']==[],'lower collector source closure differs')
    roots=plan_resources.roots_with_new_scope(old.complete_roots(base))
    need(exact(roots,value['root_paths']) and exact(roots,python['root_paths']), 'retained roots differ')
    prior_forecast=old.project_budget(base,python['control_actual_bytes'],role_usage=python['role_usage'])
    need(exact(prior_forecast,python['retained_preparation_forecast']),'historical reserve arithmetic changed')
    measured=execution.extend_ledger(prior_forecast,
        control_bytes=sum(p['size_bytes'] for p in python['control_inventory'].values()),
        output_bytes=sum(p['size_bytes'] for p in python['output_inventory'].values()))
    need(exact(measured,python['values']),'old control/output envelope changed')
    native={name:p for name,p in sources.items() if Path(name).suffix in ('.f','.f90')}
    expected=forward.extend(python,native,root=ROOT)
    need(exact({k:v for k,v in value.items() if k!='current_candidate_envelopes'},expected),
         'full retained ledger changed')
    pool=value['current_candidate_envelopes']
    need(set(pool)=={'candidate_evidence_bytes','generated_source_bytes'} and
         all(type(v) is int and v>=0 for v in pool.values()) and
         sum(pool.values())<forward.SOURCE_EVIDENCE_BOUND and
         pool['generated_source_bytes']<forward.GENERATED_SOURCE_BOUND,'old candidate shared envelope exceeded')


def full_resources(check=lambda:None, *, operation,phase,owner_started):
    need(operation=='build' and phase in PHASES,'known operation/phase required')
    final=phase=='after'; owner_clock(owner_started,finalization_only=final); check()
    sources,anchors=current_sources(check); basis,_=frozen_basis(check)
    size=validate_source_closure(sources,basis['source_pins'])
    retained=retained_resources(sources,check)
    need(exact(retained['root_paths'],basis['retained_basis']['root_paths']),'frozen 182-root order changed')
    usage=scan_roles(check); forecast=project_budget(retained,usage,size)
    for p in sources.values(): verify(p,check)
    execution.validate_dynamic_sources(sources)
    need(exact(usage,scan_roles(check)),'new role boundary changed during accounting')
    owner_clock(owner_started,finalization_only=final);check()
    budget=dict(elapsed_seconds=time.monotonic()-owner_started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=final)
    validate_budget(budget,finalization_only=final)
    base=retained['original_python_accounting']
    return dict(schema=RESOURCE_SCHEMA,status='MEASURED_NOT_ADMITTED',operation=operation,phase=phase,
        owner_started=owner_started,**common_fields(),source_pins=sources,source_closure_sha256=digest(sources),
        anchors=anchors,inherited_resource_audit=base['inherited_resource_audit'],retained_resources=retained,
        inherited_root_paths=retained['root_paths'],root_paths=proposal.roots(retained['root_paths'],PATHS),
        control_actual_bytes={str(C):usage['control']['bytes']},role_usage=usage,
        retired_path_observations=old.assert_retired_paths_absent(check),forecast=forecast,
        implementation_manifest={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},
        native_children_started=0,read_only=True,budget=budget)


def validate_resources(report, *, operation,phase,owner_started,source_pins):
    need(operation=='build' and phase in PHASES and finite(owner_started),'known resource context')
    need(type(report) is dict and report.get('schema')==RESOURCE_SCHEMA and report.get('operation')==operation
         and report.get('phase')==phase and report.get('owner_started')==owner_started
         and report.get('status') in ('MEASURED_NOT_ADMITTED','PASS_PREPARATION_RESOURCES'),
         'exact same-clock resource report required')
    for key,value in common_fields().items(): need(exact(report.get(key),value),'resource scope mismatch:'+key)
    need(type(source_pins) is dict and len(source_pins)==161 and exact(report.get('source_pins'),source_pins)
         and report.get('source_closure_sha256')==digest(source_pins),'exact 161-source resource closure required')
    frozen_source_subset(source_pins)
    retained=report['retained_resources']
    validate_retained(retained,source_pins)
    need(exact(retained['source_pins'],source_pins) and exact(report['inherited_resource_audit'],
         retained['original_python_accounting']['inherited_resource_audit']),'retained source/audit binding differs')
    need(exact(report['root_paths'],proposal.roots(retained['root_paths'],PATHS)) and
         exact(report['inherited_root_paths'],retained['root_paths']),'complete 186-root ledger required')
    manifest={str(ROOT/n):source_pins[str(ROOT/n)] for n in NEW_SOURCE_NAMES}
    need(exact(manifest,report['implementation_manifest']),'explicit eight-file implementation manifest required')
    count=sum(p['size_bytes'] for p in manifest.values())
    expected=project_budget(retained,report['role_usage'],count)
    need(exact(report['forecast'],expected) and all(expected['gates'].values()),'complete new authorized resource budget refused')
    need(report['control_actual_bytes']=={str(C):report['role_usage']['control']['bytes']},'control charge differs')
    need(report.get('read_only') is True and type(report.get('native_children_started')) is int
         and report['native_children_started']==0,'resource worker must be childless')
    need(exact(report['retired_path_observations'],{k:dict(path=p,state='ABSENT') for k,p in old.OLD_PATHS.items()}),
         'retired build paths must remain absent')
    validate_budget(report['budget'],finalization_only=phase=='after')
    return report


def validate_authorization(auth):
    need(type(auth) is dict and set(auth)=={'schema','status','user_statement','allowed_operations',*common_fields()}
         and auth.get('schema')==AUTHORIZATION_SCHEMA and auth.get('status')=='APPROVED_PREPARATION_ONLY',
         'exact new 5.125GiB / 176MiB preparation authorization required')
    for key,value in common_fields().items(): need(exact(auth[key],value),'authorization mismatch:'+key)
    need(os.getuid()==os.geteuid() and exact(auth['allowed_operations'],ALLOWED_OPERATIONS),
         'same-user full-build/read-only scope required')
    need(type(auth['user_statement']) is str and bool(auth['user_statement'].strip()),'explicit user authorization required')
    return auth


def publish(path,value,check=lambda:None):
    path=old.previous.safe(path)
    need(path.parent==C and not os.path.lexists(path),'exclusive flat new control publication required')
    raw=raw_json(value)
    if path.suffix=='.gz': raw=gzip.compress(raw,mtime=0)
    need(old.previous.bytes_in(C)+len(raw)<NORMAL_CONTROL_LIMIT_BYTES,'control cap with 128KiB final receipt reserve')
    check()
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    check();need(old.previous.bytes_in(C)<NORMAL_CONTROL_LIMIT_BYTES,'post-publication control bound')
    return pin(path,check)


def pure_suite(check):
    modules={name:importlib.import_module(name) for name in TEST_MODULES}
    modules['test_a1b2a3_prefix_mechanism'].OUTER_BUDGET_CHECK=check
    suite=unittest.TestSuite()
    for name,module in modules.items():
        if name=='test_prefix_forward_diagnostic':
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(module.PureTests))
        elif name=='a1b2a3_prefix_forward_build_draft':
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(module.DraftTests))
        else: suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    return suite


def historical_test_ids(basis):
    old_ids=basis['tests']['declared']
    aliases={name:name.replace('__main__.DraftTests.',
        'a1b2a3_prefix_forward_build_draft.DraftTests.',1) for name in old_ids
        if name.startswith('__main__.DraftTests.')}
    need(len(old_ids)==609 and len(aliases)==3,'exact frozen 609 cases and three script-class aliases required')
    return [aliases.get(name,name) for name in old_ids],aliases


def validate_test_evidence(report,tool,rp,sources):
    from a1b2a3_prefix_control_binding import closed_tool
    closed_tool(tool,rp,'PASS')
    need(report.get('schema')==TEST_SCHEMA and report.get('status')=='PASS' and
         exact(report.get('modules'),list(TEST_MODULES)) and type(report.get('tests')) is int
         and report['tests']>0 and all(type(report.get(k)) is int and report[k]==0 for k in ('failures','errors','skipped')),
         'complete pure regression without skips required')
    ids=report.get('declared');need(type(ids) is list and ids==report.get('executed') and
         len(ids)==len(set(ids))==report['tests'],'all declared cases must actually execute exactly once')
    need(exact(report.get('source_pins'),sources) and report.get('source_closure_sha256')==digest(sources),
         'regression exact source closure changed')
    need(report.get('compiler_started') is False and report.get('transport_started') is False,'pure regressions only')
    validate_budget(report['budget'])
    return report


def validated_tests(check=lambda:None):
    report,rp=read(C/'TESTS.json.gz',check);tool,tp=read(C/'TESTS_TOOL_RETURN.json',check)
    sources,_=current_sources(check);validate_test_evidence(report,tool,rp,sources)
    basis,_=frozen_basis(check)
    inherited,aliases=historical_test_ids(basis)
    need(set(inherited).issubset(report['declared']) and exact(aliases,report.get('historical_test_id_aliases')),
         'all 609 frozen pure cases must survive with explicit script/module aliases')
    expected=draft.validation.runner_module.previous.suite_ids(pure_suite(check))
    need(expected==report['declared'],'exact complete current test manifest required')
    return dict(report_pin=rp,tool_return_pin=tp,tests=report['tests'],declared_sha256=digest(expected))


def historical_qualifications(check):
    qualification,copy_pin=old.qualified_copy(check)
    gc_pin=qualification['gc_qualification_pin'];verify(gc_pin,check)
    installed=qualification['manifest_pin'];verify(installed,check)
    return dict(gc_qualification_pin=gc_pin,copy_qualification_pin=copy_pin,installed_libraries_pin=installed,
        historical_references=dict(gc_qualification_pin=gc_pin,copy_qualification_pin=copy_pin,
            installed_libraries_pin=installed,scope=HISTORICAL_SCOPE),
        historical_qualifications_reused=True,no_new_cross_path_object_equivalence_claim=True)


def manifest_sha():
    manifest,_,_=builder.source_plan('first-forward-prefix')
    return hashlib.sha256(draft.recipe.canonical(manifest)).hexdigest()


def prepare(check=lambda:None, *, operation,owner_started):
    need(operation=='build','known preparation operation');owner_clock(owner_started)
    for role in ('export','build','candidate'):
        need(not os.path.lexists(PATHS[role]),'new build role already used:'+role)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    regression=validated_tests(check);historical=historical_qualifications(check)
    resources=full_resources(check,operation=operation,phase='prepare',owner_started=owner_started)
    validate_resources(resources,operation=operation,phase='prepare',owner_started=owner_started,source_pins=resources['source_pins'])
    tools,aliases=tools_now(check);basis,_=frozen_basis(check)
    manifest=manifest_sha();need(manifest==basis['recipe']['source_manifest_sha256'],'frozen forward recipe manifest changed')
    resources.update(status='PASS_PREPARATION_RESOURCES',authorization_checked=True,authorization_pin=ap,
        regression=regression,tool_pins=tools,tool_aliases=aliases,source_manifest_sha256=manifest,
        tool_alias_rebinding=tool_alias_rebinding(tools,aliases,check),**historical)
    rp=publish(operation_path('RESOURCES',operation),resources,check)
    receipt=dict(schema=PREPARATION_SCHEMA,status='PASS_PREPARATION_ONLY',operation=operation,**common_fields(),
        source_manifest_sha256=manifest,source_pins=resources['source_pins'],
        source_closure_sha256=resources['source_closure_sha256'],tool_pins=tools,tool_aliases=aliases,
        resource_report_pin=rp,authorization_pin=ap,regression=regression,owner_started=owner_started,
        measured=resources['forecast'],**historical)
    validate_preparation_evidence(receipt,check)
    return publish(operation_path('PREPARATION',operation),receipt,check),receipt


def validate_preparation_shape(receipt):
    fields={'schema','status','operation',*common_fields(),'source_manifest_sha256','source_pins','source_closure_sha256',
        'tool_pins','tool_aliases','resource_report_pin','authorization_pin','regression','owner_started','measured',
        'gc_qualification_pin','copy_qualification_pin','installed_libraries_pin','historical_references',
        'historical_qualifications_reused','no_new_cross_path_object_equivalence_claim'}
    need(type(receipt) is dict and set(receipt)==fields and receipt.get('schema')==PREPARATION_SCHEMA
         and receipt.get('status')=='PASS_PREPARATION_ONLY' and receipt.get('operation')=='build',
         'exact complete forward preparation receipt required')
    for key,value in common_fields().items():need(exact(receipt[key],value),'preparation mismatch:'+key)
    need(type(receipt['source_pins']) is dict and len(receipt['source_pins'])==161
         and receipt['source_closure_sha256']==digest(receipt['source_pins']),'exact source closure digest required')
    frozen_source_subset(receipt['source_pins'])
    need(set(receipt['tool_pins'])==TOOL_ROLES and set(receipt['tool_aliases'])==TOOL_ROLES,'all eleven tool roles required')
    need(finite(receipt['owner_started']) and receipt['owner_started']>=0,'preparation owner clock required')
    expected={k:receipt[k] for k in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin')}
    expected['scope']=HISTORICAL_SCOPE
    need(exact(receipt['historical_references'],expected) and receipt['historical_qualifications_reused'] is True
         and receipt['no_new_cross_path_object_equivalence_claim'] is True,'old qualification must remain provenance only')
    return receipt


def validate_preparation_evidence(receipt,check=lambda:None):
    validate_preparation_shape(receipt)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    report,rp=read(operation_path('RESOURCES','build'),check)
    need(exact(receipt['authorization_pin'],ap) and exact(receipt['resource_report_pin'],rp)
         and report.get('authorization_checked') is True and exact(report.get('authorization_pin'),ap),
         'same actual preparation authorization/resource pins required')
    validate_resources(report,operation='build',phase='prepare',owner_started=receipt['owner_started'],source_pins=receipt['source_pins'])
    need(report['status']=='PASS_PREPARATION_RESOURCES' and exact(report['forecast'],receipt['measured']),
         'prepared measured resources changed')
    tests,trp=read(C/'TESTS.json.gz',check);tool,ttp=read(C/'TESTS_TOOL_RETURN.json',check)
    validate_test_evidence(tests,tool,trp,receipt['source_pins'])
    regression=dict(report_pin=trp,tool_return_pin=ttp,tests=tests['tests'],declared_sha256=digest(tests['declared']))
    need(exact(regression,receipt['regression']) and exact(regression,report['regression']),'closed regression binding differs')
    for field in ('tool_pins','tool_aliases','source_manifest_sha256','gc_qualification_pin','copy_qualification_pin',
                  'installed_libraries_pin','historical_references','historical_qualifications_reused',
                  'no_new_cross_path_object_equivalence_claim'):
        need(exact(report.get(field),receipt[field]),'resource/preparation binding differs:'+field)
    validate_tool_alias_rebinding(report.get('tool_alias_rebinding'),receipt['tool_pins'],receipt['tool_aliases'],check)
    paths=dict(gc_qualification_pin=old.CONTROL_ROOT/'GC_QUALIFICATION.json.gz',
        copy_qualification_pin=old.C/'COPY_QUALIFICATION.json.gz',installed_libraries_pin=old.C/'INSTALLED_LIBRARIES.json.gz')
    for key,path in paths.items():
        need(receipt[key]['path']==str(path),'exact historical provenance path required');verify(receipt[key],check)
    return receipt


def validate_preparation_receipt(receipt,check=lambda:None):
    validate_preparation_evidence(receipt,check)
    sources,_=current_sources(check);tools,aliases=tools_now(check)
    need(exact(sources,receipt['source_pins']) and exact(tools,receipt['tool_pins']) and
         exact(aliases,receipt['tool_aliases']),'current source/tool identity drift')
    need(manifest_sha()==receipt['source_manifest_sha256'],'current forward build manifest changed')
    return receipt


def validate_launch(launch, *, operation,owner_started,owner_pid=None,preparation_pin=None):
    fields={'schema','operation','owner_started','owner_pid','preparation_pin','limits','paths','transport_started',
            'environment','source_closure_sha256'}
    need(operation=='build' and type(launch) is dict and set(launch)==fields and launch.get('schema')==LAUNCH_SCHEMA
         and launch.get('operation')==operation and finite(owner_started) and owner_started>=0
         and finite(launch.get('owner_started')) and launch['owner_started']==owner_started,'exact owner-clock build launch required')
    need(type(launch.get('owner_pid')) is int and launch['owner_pid']>0 and
         (owner_pid is None or type(owner_pid) is int and launch['owner_pid']==owner_pid),'direct owner PID required')
    need(exact(launch['limits'],LIMITS) and exact(launch['paths'],PATHS) and launch['transport_started'] is False,
         'launch limits/paths/no-transport scope required')
    need(exact(launch['environment'],environment()) and type(launch['source_closure_sha256']) is str
         and len(launch['source_closure_sha256'])==64,'launch current Host/source closure required')
    p=launch['preparation_pin']
    need(type(p) is dict and p.get('path')==str(operation_path('PREPARATION',operation)) and
         (preparation_pin is None or exact(p,preparation_pin)),'same preparation pin required')
    return launch


def read_launch(check, *, operation,owner_started):
    launch,lp=read(launch_path(operation),check);prep,pp=read(operation_path('PREPARATION',operation),check)
    validate_launch(launch,operation=operation,owner_started=owner_started,owner_pid=os.getppid(),preparation_pin=pp)
    validate_preparation_evidence(prep,check)
    need(launch['source_closure_sha256']==prep['source_closure_sha256'] and
         exact(launch['environment'],prep['environment']),'launch/preparation Host source binding changed')
    return launch,lp,prep


def validate_audit_report(value,phase,started,sources, *, operation='build'):
    need(type(value) is dict and value.get('schema')==AUDIT_SCHEMA and value.get('status')=='PASS_READONLY_RESOURCE_AUDIT'
         and value.get('operation')==operation and value.get('phase')==phase and value.get('owner_started')==started,
         'same-owner closed audit required')
    need(all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
         'audit cannot authorize runtime')
    need(type(value.get('owner_pid')) is int and value['owner_pid']>0 and
         value['launch_pin']['path']==str(launch_path(operation)),'audit owner launch identity required')
    validate_budget(value['budget'],worker=True,finalization_only=phase=='after')
    return validate_resources(value['resources'],operation=operation,phase=phase,owner_started=started,source_pins=sources)


def no_process(event,args):
    if event in ('subprocess.Popen','os.system','os.fork','os.forkpty','os.posix_spawn','os.posix_spawnp',
                 'os.exec','os.kill','os.killpg','pty.spawn'):
        raise ValueError('read-only preparation worker cannot launch or signal any process')


@contextmanager
def childless_guard():
    """Scoped pure-test guard; unlike the native runner there is no permit path.

    Audit hooks cannot be removed. Deactivate this closure on exit; the CLI's
    permanent no_process hook remains installed for the whole child process.
    """
    state={'active':True}
    def audit(event,args):
        if state['active']:no_process(event,args)
    sys.addaudithook(audit)
    try:yield
    finally:state['active']=False


class TestWorkspace:
    """Own only two fresh empty directories in the already reserved build root."""
    def __init__(self,check):
        self.check_owner=check
        self.root=old.previous.safe(PATHS['build']);self.path=self.root/'tests-tmp'
        need(not self.root.is_relative_to(ROOT) and not ROOT.is_relative_to(self.root),
             'mock recipe workspace must be outside source checkout')
        need(not os.path.lexists(self.root),'mock workspace cannot reuse any existing build root')
        check();self.root.mkdir(mode=0o700)
        self.root_identity=self.identity(self.root)
        self.path.mkdir(mode=0o700);self.path_identity=self.identity(self.path)
        self.receipt=dict(root=str(self.root),path=str(self.path),root_identity=self.root_identity,
            path_identity=self.path_identity,status='OWNED_FRESH_FIXTURE',peak_bytes=0,
            physical_envelope_bytes=PHYSICAL['build'],source_envelope_bytes=SOURCE_ENVELOPES['build'],
            all_fixture_bytes_count_as_source=True,native_started=False,deleted_files=0)
    @staticmethod
    def identity(path):
        old.previous.safe(path);info=path.lstat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid==os.getuid()==os.geteuid(),
             'same-user ordinary owned fixture directory required')
        return [info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid]
    def check(self):
        self.check_owner()
        need(self.identity(self.root)==self.root_identity and self.identity(self.path)==self.path_identity,
             'owned fixture directory identity changed')
        size=old.previous.bytes_in(self.root)
        self.receipt['peak_bytes']=max(self.receipt['peak_bytes'],size)
        need(size<=SOURCE_ENVELOPES['build'] and size<=PHYSICAL['build'],
             'mock fixture exceeds reserved complete build source/physical envelope')
    def close(self):
        self.check()
        need(not any(self.path.iterdir()),'fixture remnants retained; refusing recursive deletion')
        need(list(self.root.iterdir())==[self.path],'unrecognized build-root contents retained')
        self.path.rmdir();self.root.rmdir()
        need(not os.path.lexists(self.root),'owned fixture root must be absent before formal preparation')
        self.receipt.update(status='PASS_EMPTY_OWNED_DIRECTORIES_RECLAIMED',root_absent=True,
                            removed_directories=[str(self.path),str(self.root)])


def audit_worker(operation,phase,budget):
    need(operation=='build' and phase in ('before','after') and budget.finalization_only is (phase=='after'),
         'only after audit may use finalization margin')
    sys.addaudithook(no_process)
    launch,lp,prep=read_launch(budget.check,operation=operation,owner_started=budget.started)
    resources=full_resources(budget.check,operation=operation,phase=phase,owner_started=budget.started)
    validate_resources(resources,operation=operation,phase=phase,owner_started=budget.started,source_pins=prep['source_pins'])
    report=dict(schema=AUDIT_SCHEMA,status='PASS_READONLY_RESOURCE_AUDIT',operation=operation,phase=phase,
        owner_started=budget.started,owner_pid=launch['owner_pid'],launch_pin=lp,resources=resources,budget=budget.facts(),
        transport_started=False,initialization_started=False,execution_admitted=False)
    rp=publish(audit_report_path(operation,phase),report,budget.check)
    print(json.dumps(dict(status=report['status'],operation=operation,phase=phase,report_pin=rp,
        owner_started=budget.started,owner_pid=launch['owner_pid'],launch_pin=lp,
        source_closure_sha256=resources['source_closure_sha256'],forecast=resources['forecast'],
        filesystem_free_bytes=resources['inherited_resource_audit']['filesystem_free_bytes'],
        active_owned_bytes=sum(row['bytes'] for row in resources['role_usage'].values()),
        baseline_open_unlinked_bytes=resources['inherited_resource_audit']['baseline_open_unlinked_bytes'],
        budget=budget.facts(),transport_started=False)))
    return 0


def run_tests(budget):
    sources,_=current_sources(budget.check);basis,_=frozen_basis(budget.check)
    workspace=TestWorkspace(budget.check)
    saved_temp=tempfile.tempdir;tempfile.tempdir=str(workspace.path)
    stream=io.StringIO()
    class FixtureResult(draft.validation.runner_module.previous.RecordingResult):
        def startTest(self,test):
            workspace.check();super().startTest(test)
        def stopTest(self,test):
            super().stopTest(test);workspace.check()
    try:
        suite=pure_suite(budget.check);ids=draft.validation.runner_module.previous.suite_ids(suite)
        inherited,aliases=historical_test_ids(basis)
        need(len(ids)==len(set(ids)) and set(inherited).issubset(ids),'all frozen 609 cases retained exactly once')
        with childless_guard():
            result=unittest.TextTestRunner(stream=stream,verbosity=2,
                resultclass=FixtureResult).run(suite)
    finally:
        tempfile.tempdir=saved_temp
        workspace.close()
    for p in sources.values():verify(p,budget.check)
    execution.validate_dynamic_sources(sources)
    passed=result.wasSuccessful() and not result.skipped and ids==result.started_case_ids
    report=dict(schema=TEST_SCHEMA,status='PASS' if passed else 'FAIL',tests=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),modules=list(TEST_MODULES),
        declared=ids,executed=result.started_case_ids,source_pins=sources,source_closure_sha256=digest(sources),
        historical_test_id_aliases=aliases,
        fixture_workspace=workspace.receipt,
        output=stream.getvalue(),budget=budget.facts(),compiler_started=False,transport_started=False)
    rp=publish(C/'TESTS.json.gz',report,budget.check)
    print(json.dumps(dict(status=report['status'],report_pin=rp,tests=result.testsRun,budget=budget.facts(),transport_started=False)))
    if not passed:print(stream.getvalue()[-16000:],file=sys.stderr)
    return int(not passed)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('command',choices=('audit','prepare-build','test'))
    parser.add_argument('--operation',choices=OPERATIONS)
    parser.add_argument('--phase',choices=('before','after'))
    parser.add_argument('--owner-start',type=float,required=True)
    args=parser.parse_args()
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'Python -B -s -S required')
    need(all(os.environ.get(k)=='1' for k in THREADS),'five single-thread caps required')
    final=args.command=='audit' and args.phase=='after'
    budget=Budget(args.owner_start,worker=args.command=='audit',finalization_only=final)
    old.previous.safe(C);C.mkdir(exist_ok=True)
    deadline=min(args.owner_start+(300 if final else 290),STARTED+20) if args.command=='audit' else args.owner_start+290
    need(signal.getitimer(signal.ITIMER_REAL)==(0.,0.),'independent worker owns its only alarm')
    old_handler=signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('original owner deadline')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
    try:
        if args.command=='audit':
            need(args.operation and args.phase,'explicit audit operation/phase');return audit_worker(args.operation,args.phase,budget)
        sys.addaudithook(no_process)
        if args.command=='test':return run_tests(budget)
        rp,value=prepare(budget.check,operation='build',owner_started=budget.started)
        print(json.dumps(dict(status=value['status'],report_pin=rp,budget=budget.facts(),transport_started=False)))
        return 0
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,old_handler)


if __name__=='__main__':raise SystemExit(main())
