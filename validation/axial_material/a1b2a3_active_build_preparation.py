"""Childless active-loop build preparation and conserved 200-root accounting.

The retained 195-root full audit is captured before loading this new module.
Every subsequent boundary independently rescans those frozen roots and checks
all 212 sources. No import is hidden and no frozen collector is modified.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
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
import shutil
import stat
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
ROOT=Path(__file__).resolve().parents[2]
FOLDER,RUNTIME=ROOT/'validation/axial_material',ROOT/'runtime/a1b2a3'
sys.path[:0]=[str(FOLDER),str(RUNTIME)]
import a1b2a3_prefix_packaging_resources as old
import a1b2a3_prefix_execution_resources as execution
import a1b2a3_prefix_forward_build_draft as draft
import a1b2a3_prefix_forward_preparation_v2 as frozen
import a1b2a3_prefix_forward_execution_v2_resources as retained
import a1b2a3_active_build_resources as proposal
import prefix_forward_active_build as builder
import prefix_forward_active_recipe as recipe
need,exact=old.need,old.exact
pin,read,verify=old.pin,old.read,old.verify
raw_json=old.previous.raw_json
MIB=2**20
MODE='first-forward-prefix-active-loop'
RESOURCE_PATHS=dict(proposal.PATHS)
PATHS={k:v for k,v in RESOURCE_PATHS.items() if k!='backup'}
C=CONTROL_ROOT=Path(PATHS['control'])
BACKUP=Path(RESOURCE_PATHS['backup'])
CAPS=dict(proposal.PROPOSED)
LIMITS=dict(old.LIMITS)
PHYSICAL={k:v for k,v in proposal.PHYSICAL.items() if k!='backup'}
SOURCE_ENVELOPES={k:v for k,v in proposal.SOURCE.items() if k!='backup'}
ENVELOPES=dict(export_bytes=PHYSICAL['export'],build_tree_bytes=PHYSICAL['build'],
  candidate_bytes=PHYSICAL['candidate'],control_evidence_bytes=PHYSICAL['control'])
FINAL_RECEIPT_RESERVE_BYTES=128*1024
NORMAL_CONTROL_LIMIT_BYTES=PHYSICAL['control']-FINAL_RECEIPT_RESERVE_BYTES
ROLES=tuple(PHYSICAL)
OPERATIONS,PHASES=('build',),('prepare','before','after')
THREADS=frozen.THREADS
TOOL_ROLES=frozen.TOOL_ROLES
NEW_SOURCE_NAMES=tuple(prefix+name+'.py' for prefix,names in (
  ('runtime/a1b2a3/',('prefix_forward_active_supervisor','test_prefix_forward_active_supervisor',
                     'prefix_forward_active_worker','test_prefix_forward_active_worker')),
  ('validation/axial_material/',('a1b2a3_active_build_preparation','test_a1b2a3_active_build_preparation',
                               'a1b2a3_active_build_binding','test_a1b2a3_active_build_binding')))
  for name in names)
D=retained.OUT/'ACTIVE_BUILD_DRAFT_20261031'
BASIS,DRAFT=D/'BASIS.json.gz',D/'DRAFT.json.gz'
BASIS_SHA='ac013e5c04cdd8fb04b43c056b33adc73e13393fae518144f3d1e2a1739663a2'
DRAFT_SHA='4e3c427e1dc344816d1445379de8cc1d67074e588bb3fa01efea3f3598192930'
BASELINE=C/'RETAINED_BASELINE.json.gz'
PENDING_SHA='5ce029bd183646038ac335f5f815462d32d3160339881eff49831688a143b2bf'
PENDING_ARCHIVE_SHA='22c5a22fadf805904d4d0842f18ac0f53dd65a9247f9d40a64c0080e550b8ae4'
RESOURCE_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_RESOURCES_V1'
PREPARATION_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_V1'
AUTHORIZATION_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_AUTHORIZATION_V1'
TEST_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_PURE_TESTS_V1'
AUDIT_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_PREPARATION_RESOURCE_WORKER_V1'
LAUNCH_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_BUILD_LAUNCH_V1'
LAUNCH_SCHEMAS={'build':LAUNCH_SCHEMA}
ALLOWED_OPERATIONS=['active-loop-full-build-and-readonly-binding']
HISTORICAL_SCOPE=frozen.HISTORICAL_SCOPE
TEST_MODULES=tuple(dict.fromkeys((*frozen.TEST_MODULES,
  'test_prefix_forward_active_build','test_a1b2a3_prefix_forward_active_validation',
  'test_prefix_forward_active_recipe','a1b2a3_active_build_resources',
  'test_prefix_forward_active_supervisor','test_prefix_forward_active_worker',
  'test_a1b2a3_active_build_preparation','test_a1b2a3_active_build_binding')))

def digest(value): return hashlib.sha256(raw_json(value)).hexdigest()
def integer(value,name):
    return proposal.integer(value)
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


def closed_terminal(path,report_pin,status,exit_code,check):
    tool,tp=read(path,check)
    terminal=tool.get('terminal')
    if terminal is None:
        calls=tool.get('calls',[]);need(bool(calls),'closed terminal calls required');terminal=calls[-1]
    need(terminal.get('exit_code')==exit_code and 'session_id' not in terminal,'exact closed terminal required')
    result=json.loads(terminal['output'].strip())
    need(result.get('status')==status and exact(result.get('report_pin'),report_pin),
         'actual terminal/report identity differs')
    return tp


def frozen_basis(check=lambda:None):
    base,bp=read(BASIS,check);value,dp=read(DRAFT,check)
    need(bp['sha256']==BASIS_SHA and dp['sha256']==DRAFT_SHA and
         exact(value['basis_pin'],bp),'frozen active draft anchors changed')
    need(base['schema']=='SPOT_ACTIVE_BUILD_DRAFT_BASIS_V1' and
         base['old_pool_bytes']==480*1024 and base['draft_pool_bytes']==32*1024 and
         base['frozen_source_count']==201,'both full old pools required')
    need(value['status']=='PASS_COMPLETE_BUILD_DRAFT_AUTHORIZATION_REQUIRED' and
         value['old_source_count']==201 and value['tests']['count']==58 and
         value['tests']['declared']==value['tests']['executed'] and
         all(value['tests'][k]==0 for k in ('failures','errors')) and
         all(value[k] is False for k in ('authorization_verified','build_entry_ready',
                                       'production_build_started','transport_started')),
         'actual unadmitted 58-case draft required')
    closure,cp=read(base['old_closure_pin']['path'],check)
    need(exact(cp,base['old_closure_pin']) and len(closure['old_source_pins'])==197 and
         len(closure['new_source_pins'])==4,'frozen original plus offline source union')
    sources=dict(closure['old_source_pins'],**closure['new_source_pins'])
    need(len(sources)==201 and len(value['new_source_pins'])==3 and
         not set(sources).intersection(value['new_source_pins']),'three disjoint draft sources')
    sources.update(value['new_source_pins']);need(len(sources)==204,'204 frozen sources')
    for name,p in sources.items():need(name==p['path'],'source path');verify(p,check)
    for p in (base['old_closeout_pin'],closure['plan_pin'],closure['result_pin'],value['native_prior_pin']):
        verify(p,check)
    need(exact(value['proposal']['new_paths'],RESOURCE_PATHS) and
         exact(value['proposal']['proposed_caps'],CAPS) and
         value['recipe']['mode']==MODE,'exact current build scope and recipe')
    roots=base['retained_root_paths'];complete_roots(roots)
    tests,tp=read(frozen.C/'TESTS.json.gz',check)
    need(tests['status']=='PASS' and tests['tests']==1161 and
         tests['declared']==tests['executed'] and len(set(tests['declared']))==1161,
         'all 1161 historical cases retained')
    anchors=dict(basis_pin=bp,draft_pin=dp,offline_closure_pin=cp,
        offline_closeout_pin=base['old_closeout_pin'],old_tests_pin=tp,
        old_plan_pin=closure['plan_pin'],old_result_pin=closure['result_pin'],
        native_qualification_pin=value['native_prior_pin'])
    return dict(source_pins=sources,old197=closure['old_source_pins'],
        tests=dict(declared=tests['declared']),recipe=value['recipe'],
        retained_basis=dict(root_paths=roots),tool_pins=value['tool_pins'],
        tool_aliases=value['tool_aliases'],basis_values=base['values']),anchors


def validate_source_closure(sources,inherited):
    expected=set(inherited)|{str(ROOT/n) for n in NEW_SOURCE_NAMES}
    need(len(inherited)==204 and len(expected)==212 and type(sources) is dict and
         set(sources)==expected,'204 frozen plus eight new sources required')
    need(all(exact(sources[n],p) for n,p in inherited.items()) and
         all(n==p.get('path') for n,p in sources.items()),'source identity changed')
    count=sum(integer(sources[str(ROOT/n)]['size_bytes'],n) for n in NEW_SOURCE_NAMES)
    need(count<proposal.EXTERNAL,'complete new implementation exceeds 1 MiB')
    return count


def frozen_source_subset(sources):
    basis,_=frozen_basis();inherited=basis['source_pins']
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
    basis,_=frozen_basis(check)
    tools,aliases=basis['tool_pins'],basis['tool_aliases']
    tool_alias_rebinding(tools,aliases,check)
    return tools,aliases


def tool_alias_rebinding(tools,aliases,check=lambda:None):
    basis,anchors=frozen_basis(check)
    need(set(tools)==set(aliases)==TOOL_ROLES and exact(tools,basis['tool_pins']) and
         exact(aliases,basis['tool_aliases']),'all eleven exact tools and aliases')
    need(aliases['python']==tools['python']['path']==str(Path(sys.executable).absolute()) and
         Path(aliases['python']).name=='python3.12','same canonical Python3.12')
    for role,p in tools.items():
        check();need(str(Path(aliases[role]).resolve(strict=True))==p['path'],'tool alias drift')
        verify(p,check,tool=True)
    return dict(schema='SPOT_ACTIVE_CANONICAL_TOOL_CONTINUITY_V1',scope=str(C),
        draft_pin=anchors['draft_pin'],changed_roles=[],unchanged_full_tool_pins=tools,
        unchanged_aliases=aliases,historical_documents_modified=False,transport_authorized=False)


def validate_tool_alias_rebinding(proof,tools,aliases,check=lambda:None):
    need(exact(proof,tool_alias_rebinding(tools,aliases,check)),
         'persistent same-binary Python alias-rebinding proof changed')
    return proof


def scan_retained_roots(roots,check=lambda:None):
    """Freeze all entries and historical aliases without traversing aliases.

    The complete old collector admits these retained aliases. Their existing
    ordinary-file targets must remain inside the charged roots; only the real
    target entry contributes payload bytes. New build roles still reject links.
    """
    complete_roots(roots);rows={};charged=[Path(name) for name in roots]
    identity=old.previous.identity._identity
    for name in roots:
        root=old.previous.safe(name);h=hashlib.sha256();count=total=0;links={}
        if not os.path.lexists(root):rows[name]=dict(state='ABSENT');continue
        need(root.is_dir(),'retained root directory required')
        for path in [root,*sorted(root.rglob('*'))]:
            check();info=path.lstat();relative=str(path.relative_to(root));alias=None
            if stat.S_ISLNK(info.st_mode):
                need(info.st_nlink==1,'retained multiply linked alias')
                text=os.readlink(path);target=path.resolve(strict=True)
                need(any(target.is_relative_to(parent) for parent in charged),'retained alias target escaped roots')
                target_info=target.lstat()
                need(stat.S_ISREG(target_info.st_mode) and target_info.st_nlink==1,
                     'retained alias target must be an existing single-link ordinary file')
                alias=dict(link_identity=list(identity(info)),readlink=text,target_path=str(target),
                           target_identity=list(identity(target_info)))
                check()
                need(os.readlink(path)==text and path.resolve(strict=True)==target and
                     identity(target.lstat())==identity(target_info),'retained alias target changed during scan')
                links[relative]=alias
            elif stat.S_ISREG(info.st_mode):
                need(info.st_nlink==1,'retained hardlink');count+=1;total+=info.st_size
            else:need(stat.S_ISDIR(info.st_mode),'retained special file')
            row=[relative,*identity(info),alias]
            h.update(raw_json(row));h.update(b'\n')
            need(identity(path.lstat())==identity(info),'retained file identity changed during scan')
        rows[name]=dict(state='PRESENT',files=count,bytes=total,symlinks=links,metadata_sha256=h.hexdigest())
    return rows



def pending_backup(check=lambda:None):
    value,p=read(BACKUP/'PENDING_RETENTION.json.gz',check)
    need(p['sha256']==PENDING_SHA,'pending backup retention identity')
    archive=pin(BACKUP/'PENDING_EVIDENCE_SUPPLEMENT.tar.xz',check)
    need(archive['sha256']==PENDING_ARCHIVE_SHA,'pending raw evidence archive identity')
    return dict(retention_pin=p,archive_pin=archive)


def implementation_backup(sources,check=lambda:None):
    value,rp=read(BACKUP/'IMPLEMENTATION_RETENTION_02.json.gz',check)
    expected={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES}
    need(value.get('schema')=='SPOT_ACTIVE_BUILD_IMPLEMENTATION_RETENTION_V1' and
         value.get('status')=='PASS_ALL_ORIGINAL_BYTES_RESTORED' and
         exact(value.get('source_pins'),expected),'exact eight-source raw backup')
    restore=value.get('restore',{})
    need(restore.get('all_original_bytes_verified') is True and restore.get('files')==8,
         'all eight original source bytes restored')
    archive=value['archive_pin']
    need(Path(archive['path']).parent==BACKUP and archive['size_bytes']<proposal.PHYSICAL['backup'],
         'bounded same-scope source archive')
    verify(archive,check)
    return dict(retention_pin=rp,archive_pin=archive,source_pins=expected)


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')=='SPOT_ACTIVE_RETAINED_FULL_BASELINE_V1' and
         value.get('status')=='PASS_FROZEN_195_ROOT_BOUNDARY' and
         value.get('transport_started') is False,'complete retained baseline')
    basis,anchors=frozen_basis(check)
    need(exact(value['anchors'],anchors) and exact(value['root_paths'],basis['retained_basis']['root_paths']),
         'retained basis/root identity')
    validate_source_closure(value['source_pins'],basis['source_pins'])
    retained.validate_report(value['full_report'],source_pins=basis['old197'])
    need(exact(value['full_report']['root_paths'],value['root_paths']) and
         value['full_report_sha256']==digest(value['full_report']) and
         len(value['root_snapshot'])==195 and set(value['root_snapshot'])==set(value['root_paths']),
         'full old audit and complete metadata closure')
    need(exact(value['environment'],environment()),'baseline Host changed')
    tools,aliases=tools_now(check)
    need(exact(value['tool_pins'],tools) and exact(value['tool_aliases'],aliases),'baseline tool identity')
    need(exact(value['pending_backup'],pending_backup(check)),'pending evidence backup identity')
    return value


def capture_retained_baseline(full_report,check=lambda:None,*,owner_started):
    """Call only after the old-only collector completed its original source check."""
    owner_clock(owner_started);check()
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    sources,anchors=current_sources(check);basis,_=frozen_basis(check)
    retained.validate_report(full_report,source_pins=basis['old197'])
    need(full_report['phase']=='output-present' and all(full_report['gates'].values()) and
         exact(full_report['root_paths'],basis['retained_basis']['root_paths']),
         'fresh complete old-only boundary required')
    need(finite(full_report['owner_started']) and full_report['owner_started']==owner_started,
         'same owner must measure and capture old boundary')
    snapshot=scan_retained_roots(full_report['root_paths'],check)
    tools,aliases=tools_now(check)
    value=dict(schema='SPOT_ACTIVE_RETAINED_FULL_BASELINE_V1',status='PASS_FROZEN_195_ROOT_BOUNDARY',
        full_report=full_report,full_report_sha256=digest(full_report),
        root_paths=full_report['root_paths'],root_snapshot=snapshot,anchors=anchors,
        source_pins=sources,source_closure_sha256=digest(sources),tool_pins=tools,tool_aliases=aliases,
        environment=environment(),authorization_pin=ap,pending_backup=pending_backup(check),
        owner_started=owner_started,transport_started=False)
    validate_baseline(value,check)
    need(exact(snapshot,scan_retained_roots(full_report['root_paths'],check)),'capture boundary drift')
    for p in sources.values():verify(p,check)
    execution.validate_dynamic_sources(sources);owner_clock(owner_started)
    return publish(BASELINE,value,check),value


def authorization_template(user_statement):
    value=dict(schema=AUTHORIZATION_SCHEMA,status='APPROVED_PREPARATION_ONLY',
        user_statement=user_statement,allowed_operations=list(ALLOWED_OPERATIONS),**common_fields())
    return validate_authorization(value)


def common_fields():
    return dict(scope=str(C),control=MODE,paths=dict(PATHS),limits=dict(LIMITS),
        resource_paths=dict(RESOURCE_PATHS),resource_envelopes=dict(proposal.PHYSICAL),
        source_resource_envelopes=dict(proposal.SOURCE),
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


def zero_usage(): return {role:dict(bytes=0,source_bytes=0,files=0) for role in RESOURCE_PATHS}
def validate_usage(usage):
    need(type(usage) is dict and set(usage)==set(RESOURCE_PATHS),'all five resource roles')
    for role,row in usage.items():
        need(type(row) is dict and set(row)=={'bytes','source_bytes','files'},'exact usage fields')
        for key,value in row.items():integer(value,role+'.'+key)
        need(row['source_bytes']<=row['bytes']<=proposal.PHYSICAL[role] and
             row['source_bytes']<=proposal.SOURCE[role],'role envelope exceeded')
    return usage


def scan_roles(check=lambda:None):
    rows=zero_usage()
    for role,value in RESOURCE_PATHS.items():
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


def complete_roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==195,'all 195 roots')
    roots=[*inherited,*(RESOURCE_PATHS[k] for k in proposal.PHYSICAL)]
    need(len(set(roots))==200,'five independent new roots')
    parts=[]
    for value in roots:
        need(type(value) is str,'literal root');p=Path(value)
        need(p.is_absolute() and str(p)==value and '..' not in p.parts and
             not value.startswith('//'),'canonical absolute root')
        parts.append(p.parts)
    parts.sort();need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'nested roots')
    return roots


def retained_resources(sources,check):
    baseline,bp=read(BASELINE,check)
    validate_baseline(baseline,check)
    need(exact(baseline['source_pins'],sources),'baseline/new source identity drift')
    snapshot=scan_retained_roots(baseline['root_paths'],check)
    need(exact(snapshot,baseline['root_snapshot']),'retained root content/identity changed')
    return dict(baseline=baseline,baseline_pin=bp,root_paths=baseline['root_paths'],
        values=dict(baseline['full_report']['values']),root_snapshot=snapshot,
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False)


def project_budget(base,usage,implementation_bytes):
    complete_roots(base['root_paths']);validate_usage(usage);integer(implementation_bytes,'implementation')
    need(implementation_bytes<proposal.EXTERNAL and
         base.get('all_existing_reserves_retained') is True and
         base.get('old_output_reserves_reused') is False and base.get('old_build_slots_reused') is False,
         'all old reservations and exact implementation envelope')
    report=base['baseline']['full_report'];values=dict(report['values'])
    live_free=integer(base['current_free_bytes'],'current free')
    live_fd=integer(base['current_open_unlinked_bytes'],'current unlinked')
    for k in proposal.FIELDS:integer(values[k],k)
    physical=sum(proposal.PHYSICAL.values())+proposal.EXTERNAL
    source=sum(proposal.SOURCE.values())+proposal.EXTERNAL
    sr=CAPS['source_bytes']-proposal.REFERENCE['source_bytes']
    fr=CAPS['fresh_bytes']-proposal.REFERENCE['fresh_bytes']
    old_pools=512*1024
    actual=sum(row['bytes'] for row in usage.values())
    values[proposal.FIELDS[0]]+=old_pools+physical+sr+live_fd-report['baseline_open_unlinked_bytes']
    values[proposal.FIELDS[1]]+=old_pools+source
    values[proposal.FIELDS[2]]+=old_pools+physical+sr+fr
    values[proposal.FIELDS[3]]+=live_free-report['filesystem_free_bytes']-old_pools-physical-sr-fr+actual+implementation_bytes
    gates=proposal.gates(values,CAPS)
    gates.update(old_output=0<=values['future_output_bytes']<retained.OUTPUT_BOUND,
                 old_control=0<=values['admission_control_current_bytes']<retained.CONTROL_BOUND)
    return dict(values,gates=gates,root_count=200,
        complete_directory_reserve_bytes=sum(proposal.PHYSICAL.values()),
        directory_actual_bytes=actual,directory_remaining_bytes=sum(proposal.PHYSICAL.values())-actual,
        source_envelope_bytes=sum(proposal.SOURCE.values()),implementation_actual_bytes=implementation_bytes,
        implementation_full_reserve_bytes=proposal.EXTERNAL,implementation_remaining_bytes=proposal.EXTERNAL-implementation_bytes,
        additional_source_disk_reserve_bytes=sr,additional_fresh_cap_history_free_reserve_bytes=fr,
        inherited_offline_pool_bytes=480*1024,inherited_draft_pool_bytes=32*1024,
        all_existing_reserves_retained=True,implementation_actual_counted_once=True,
        all_195_roots_rescanned=True,old_output_reserves_reused=False,old_build_slots_reused=False)


def validate_retained(value,sources):
    validate_baseline(value['baseline'])
    need(exact(value['root_paths'],value['baseline']['root_paths']) and
         exact(value['root_snapshot'],value['baseline']['root_snapshot']) and
         exact(value['baseline']['source_pins'],sources),'complete baseline/root/source identity')
    for flag in ('all_existing_reserves_retained',):need(value.get(flag) is True,'retained reserves')
    for flag in ('old_output_reserves_reused','old_build_slots_reused'):need(value.get(flag) is False,'no reused reservations')


def full_resources(check=lambda:None,*,operation,phase,owner_started):
    need(operation=='build' and phase in PHASES,'known resource context')
    final=phase=='after';owner_clock(owner_started,finalization_only=final);check()
    sources,anchors=current_sources(check);basis,_=frozen_basis(check)
    count=validate_source_closure(sources,basis['source_pins'])
    base=retained_resources(sources,check)
    free=shutil.disk_usage(ROOT).free;fd=execution.owned_open_unlinked([os.getpid()],check)
    need(type(fd) is dict and type(fd.get('bytes')) is int,'complete own FD observer')
    base.update(current_free_bytes=free,current_open_unlinked_bytes=fd['bytes'])
    usage=scan_roles(check);forecast=project_budget(base,usage,count)
    for p in sources.values():verify(p,check)
    execution.validate_dynamic_sources(sources)
    need(exact(usage,scan_roles(check)),'new role boundary changed')
    owner_clock(owner_started,finalization_only=final);check()
    budget=dict(elapsed_seconds=time.monotonic()-owner_started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=final)
    validate_budget(budget,finalization_only=final)
    # Keep the full immutable old audit only once in BASELINE, never recursively nest it.
    measured=dict(root_paths=base['root_paths'],root_snapshot=base['root_snapshot'],baseline_pin=base['baseline_pin'],
        current_free_bytes=free,current_open_unlinked_bytes=fd['bytes'],
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False)
    return dict(schema=RESOURCE_SCHEMA,status='MEASURED_NOT_ADMITTED',operation=operation,phase=phase,
        owner_started=owner_started,**common_fields(),source_pins=sources,source_closure_sha256=digest(sources),
        anchors=anchors,inherited_resource_audit=dict(filesystem_free_bytes=free,baseline_open_unlinked_bytes=fd['bytes']),
        retained_resources=measured,inherited_root_paths=base['root_paths'],root_paths=complete_roots(base['root_paths']),
        control_actual_bytes={str(C):usage['control']['bytes']},role_usage=usage,forecast=forecast,
        implementation_manifest={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},
        retained_root_snapshot_sha256=digest(base['root_snapshot']),native_children_started=0,read_only=True,budget=budget)


def validate_resources(report,*,operation,phase,owner_started,source_pins):
    need(operation=='build' and phase in PHASES and finite(owner_started),'resource context')
    need(report.get('schema')==RESOURCE_SCHEMA and report.get('operation')==operation and
         report.get('phase')==phase and report.get('owner_started')==owner_started and
         report.get('status') in ('MEASURED_NOT_ADMITTED','PASS_PREPARATION_RESOURCES'),'resource receipt')
    for key,value in common_fields().items():need(exact(report.get(key),value),'resource scope:'+key)
    basis,anchors=frozen_basis();count=validate_source_closure(source_pins,basis['source_pins'])
    need(exact(report['source_pins'],source_pins) and report['source_closure_sha256']==digest(source_pins) and
         exact(report['anchors'],anchors),'resource source/anchor identity')
    baseline,bp=read(BASELINE);validate_baseline(baseline)
    part=report['retained_resources']
    need(exact(part['baseline_pin'],bp) and exact(part['root_paths'],baseline['root_paths']) and
         exact(part['root_snapshot'],baseline['root_snapshot']),'complete retained identity')
    need(exact(report['inherited_root_paths'],baseline['root_paths']) and
         exact(report['root_paths'],complete_roots(baseline['root_paths'])) and
         report['retained_root_snapshot_sha256']==digest(baseline['root_snapshot']),'200 complete roots')
    expected=project_budget(dict(part,baseline=baseline),report['role_usage'],count)
    need(exact(report['forecast'],expected) and all(expected['gates'].values()),'complete resource gates')
    need(exact(report['implementation_manifest'],{str(ROOT/n):source_pins[str(ROOT/n)] for n in NEW_SOURCE_NAMES}),
         'eight-file implementation manifest')
    need(report['control_actual_bytes']=={str(C):report['role_usage']['control']['bytes']} and
         report.get('read_only') is True and type(report.get('native_children_started')) is int and
         report['native_children_started']==0,'childless measured scope')
    validate_budget(report['budget'],finalization_only=phase=='after')
    return report


def validate_authorization(auth):
    need(type(auth) is dict and set(auth)=={'schema','status','user_statement','allowed_operations',*common_fields()} and
         auth.get('schema')==AUTHORIZATION_SCHEMA and auth.get('status')=='APPROVED_PREPARATION_ONLY',
         'exact active 6.625 GiB / 336 MiB authorization required')
    for key,value in common_fields().items():need(exact(auth[key],value),'authorization scope:'+key)
    need(os.getuid()==os.geteuid() and exact(auth['allowed_operations'],ALLOWED_OPERATIONS) and
         type(auth['user_statement']) is str and bool(auth['user_statement'].strip()),'explicit current user authorization')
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
        elif name=='test_prefix_forward_active_build':
            for cls in (module.ActiveSourceTests,module.FrozenReadbackTests):
                suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
        elif name=='a1b2a3_prefix_forward_build_draft':
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(module.DraftTests))
        else: suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    return suite


def historical_test_ids(basis):
    ids=basis['tests']['declared']
    need(type(ids) is list and len(ids)==len(set(ids))==1161,'1161 historical cases')
    return list(ids),{}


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
    report,rp=read(C/'TESTS_02.json.gz',check);tool,tp=read(C/'TESTS_02_TOOL_RETURN.json',check)
    sources,_=current_sources(check);validate_test_evidence(report,tool,rp,sources)
    basis,_=frozen_basis(check)
    inherited,aliases=historical_test_ids(basis)
    need(set(inherited).issubset(report['declared']) and exact(aliases,report.get('historical_test_id_aliases')),
         'all 1161 prior pure cases must survive unchanged')
    expected=draft.validation.runner_module.previous.suite_ids(pure_suite(check))
    execution.validate_dynamic_sources(sources)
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
    manifest,_,_=builder.source_plan(MODE)
    return hashlib.sha256(recipe.canonical(manifest)).hexdigest()


def prepare(check=lambda:None, *, operation,owner_started):
    need(operation=='build','known preparation operation');owner_clock(owner_started)
    for role in ('export','build','candidate'):
        need(not os.path.lexists(PATHS[role]),'new build role already used:'+role)
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check);validate_authorization(auth)
    regression=validated_tests(check);historical=historical_qualifications(check)
    current,_=current_sources(check)
    historical['implementation_backup']=implementation_backup(current,check)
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
        'historical_qualifications_reused','no_new_cross_path_object_equivalence_claim','implementation_backup'}
    need(type(receipt) is dict and set(receipt)==fields and receipt.get('schema')==PREPARATION_SCHEMA
         and receipt.get('status')=='PASS_PREPARATION_ONLY' and receipt.get('operation')=='build',
         'exact complete forward preparation receipt required')
    for key,value in common_fields().items():need(exact(receipt[key],value),'preparation mismatch:'+key)
    need(type(receipt['source_pins']) is dict and len(receipt['source_pins'])==212
         and receipt['source_closure_sha256']==digest(receipt['source_pins']),'exact 212-source closure digest required')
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
    tests,trp=read(C/'TESTS_02.json.gz',check);tool,ttp=read(C/'TESTS_02_TOOL_RETURN.json',check)
    validate_test_evidence(tests,tool,trp,receipt['source_pins'])
    regression=dict(report_pin=trp,tool_return_pin=ttp,tests=tests['tests'],declared_sha256=digest(tests['declared']))
    need(exact(regression,receipt['regression']) and exact(regression,report['regression']),'closed regression binding differs')
    for field in ('tool_pins','tool_aliases','source_manifest_sha256','gc_qualification_pin','copy_qualification_pin',
                  'installed_libraries_pin','historical_references','historical_qualifications_reused',
                  'no_new_cross_path_object_equivalence_claim','implementation_backup'):
        need(exact(report.get(field),receipt[field]),'resource/preparation binding differs:'+field)
    validate_tool_alias_rebinding(report.get('tool_alias_rebinding'),receipt['tool_pins'],receipt['tool_aliases'],check)
    paths=dict(gc_qualification_pin=old.CONTROL_ROOT/'GC_QUALIFICATION.json.gz',
        copy_qualification_pin=old.C/'COPY_QUALIFICATION.json.gz',installed_libraries_pin=old.C/'INSTALLED_LIBRARIES.json.gz')
    for key,path in paths.items():
        need(receipt[key]['path']==str(path),'exact historical provenance path required');verify(receipt[key],check)
    need(exact(receipt['implementation_backup'],implementation_backup(receipt['source_pins'],check)),
         'implementation backup identity changed')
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
        active_owned_bytes=sum(resources['role_usage'][k]['bytes'] for k in PATHS),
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
        need(len(ids)==len(set(ids)) and set(inherited).issubset(ids),'all frozen 1161 cases retained exactly once')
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
    target=C/'TESTS_02.json.gz'
    if not passed:
        index=1
        while (C/('TESTS_FAILURE_%02d.json.gz'%index)).exists():index+=1
        target=C/('TESTS_FAILURE_%02d.json.gz'%index)
    rp=publish(target,report,budget.check)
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
