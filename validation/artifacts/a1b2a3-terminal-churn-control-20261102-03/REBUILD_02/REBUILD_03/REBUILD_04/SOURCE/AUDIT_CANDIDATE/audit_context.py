"""Offline, single-phase audit candidate; never publishes or authorizes a build.

The 390-source native/pure receipts retain their original scope. Two explicit
audit sources extend only this reader's closure. Frozen evidence is decoded and
validated once at this layer; inherited low-level readers remain unchanged.
Live accounting and the end fence are not cached.
"""
from __future__ import annotations
import hashlib
import importlib
import os
from pathlib import Path
import shutil
import stat
import sys
import time

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
sys.path.insert(0,str(PARENT))
import a1b2a3_terminal_pending_preparation as p
r=p.proposal
need,exact,digest=p.need,p.exact,p.digest
NEW_NAMES=('audit_context.py','test_audit_context.py')
NEW_PATHS={str(HERE/n) for n in NEW_NAMES}
SOURCE_COUNT=392
SCHEMA='SPOT_PENDING_AUDIT_CONTEXT_ANALYSIS_V1'
RESOURCE_SCHEMA='SPOT_PENDING_AUDIT_CONTEXT_RESOURCES_V1'
STATUS='PASS_OFFLINE_SINGLE_PHASE_AUDIT_NOT_ADMISSION'
MAX_SOURCE_BYTES=52*1024


def source_pin_shape(value):
    need(type(value) is dict and set(value)=={'path','sha256','size_bytes','identity'} and
         type(value['path']) is str and Path(value['path']).is_absolute() and
         type(value['sha256']) is str and len(value['sha256'])==64 and
         all(c in '0123456789abcdef' for c in value['sha256']) and
         type(value['size_bytes']) is int and value['size_bytes']>=0,'complete source pin shape')
    row=value['identity']
    need(type(row) is list and len(row)==7 and all(type(v) is int and v>=0 for v in row) and
         stat.S_ISREG(row[2]) and row[3]==1 and row[4]==value['size_bytes'],'ordinary source identity')
    return value


def validate_union(original,candidates,*,modules=None):
    need(type(original) is dict and len(original)==390 and
         all(n==v.get('path') for n,v in original.items()),'exact unchanged original390')
    need(type(candidates) is dict and set(candidates)==NEW_PATHS and
         all(n==v.get('path') for n,v in candidates.items()) and not set(original)&NEW_PATHS,
         'exact two independent audit sources')
    need(sum(r.integer(v['size_bytes']) for v in candidates.values())<MAX_SOURCE_BYTES,
         'audit implementation and tests fit52KiB')
    result=dict(original,**candidates)
    for value in result.values():source_pin_shape(value)
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name=getattr(module,'__file__',None)
        if name:
            path=Path(name).resolve()
            if path.is_relative_to(r.ROOT) and path.suffix=='.py':
                need(str(path) in result,'undeclared audit import: '+str(path))
    return result


def validate_stored_sources(base,sources):
    """Validate a historical390 record, never relabel it as the active closure."""
    original=base['original_source_pins']
    need(type(original) is dict and len(original)==380 and type(sources) is dict and len(sources)==390 and
         set(sources)==set(original)|r.new_source_paths() and
         all(exact(sources[n],v) for n,v in original.items()) and
         all(n==v.get('path') for n,v in sources.items()) and exact(sources,base['source_pins']),
         'stored mixed380 plus exact original ten sources')
    need(sum(r.integer(sources[n]['size_bytes']) for n in r.new_source_paths())<r.IMPLEMENTATION_BOUND,
         'unchanged original implementation allocation')
    for value in sources.values():source_pin_shape(value)
    return sources


class PhaseContext:
    def __init__(self,check,owner_started,phase='before',*,clock=time.monotonic,pid=os.getpid):
        need(phase in ('before','after') and type(owner_started) in (int,float) and
             not isinstance(owner_started,bool),'explicit same-owner audit phase')
        self.check=check;self.clock=clock;self.pid=pid
        self.owner_started=owner_started;self.phase=phase;self.entered=clock()
        self.token=(pid(),owner_started,phase,self.entered)
        self.closed=False;self.cache={};self.pending=set();self.metrics={}
        self.pins={};self.read_pins={}

    def checkpoint(self):
        need(not self.closed and (self.pid(),self.owner_started,self.phase,self.entered)==self.token,
             'context is bound to one owner, phase and invocation')
        now=self.clock();need(0<=now-self.entered<20,'unchanged20second audit child limit')
        need(0<=now-self.owner_started<(300 if self.phase=='after' else 290),'original owner absolute deadline')
        self.check()

    def once(self,key,loader):
        self.checkpoint();need(key not in self.pending,'recursive evidence load')
        if key not in self.cache:
            self.pending.add(key)
            try:
                value=loader();self.cache[key]=(value,digest(value))
                self.metrics[key]=self.metrics.get(key,0)+1
            finally:self.pending.remove(key)
        value,seal=self.cache[key]
        need(digest(value)==seal,'cached evidence mutated: '+key)
        return value

    def verify(self,value,*,tool=False):
        self.checkpoint()
        key=(value['path'],bool(tool));stamp=digest(value)
        if key in self.pins:
            need(self.pins[key][0]==stamp,'conflicting live identity for one pin role')
        else:
            p.verify(value,self.checkpoint,tool=tool);self.pins[key]=(stamp,value)
        return value

    def read(self,path):
        name=str(Path(path));key='read:'+name
        def load():
            value,pinned=p.read(path,self.checkpoint)
            self.read_pins[name]=pinned;self.verify(pinned)
            return value,pinned
        return self.once(key,load)

    def close(self):
        self.checkpoint()
        for key,(value,seal) in self.cache.items():
            need(digest(value)==seal,'cached evidence mutated before close: '+key)
        for stamp,value in self.pins.values():need(digest(value)==stamp,'verified pin mutated before close')
        self.checkpoint()
        self.closed=True


def metadata_fence(roots,check=lambda:None):
    """A fresh whole-root metadata fence, including legitimate retained links."""
    need(type(roots) in (list,tuple) and len(roots)==len(set(roots)),'unique complete roots')
    h=hashlib.sha256();seen=set();count=0
    def stamp(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_uid,s.st_gid]
    def record(path):
        nonlocal count
        name=str(path)
        if name in seen:return
        seen.add(name);check()
        if not os.path.lexists(path):row=[name,'ABSENT']
        else:
            s=path.lstat();row=[name,*stamp(s)]
            if stat.S_ISLNK(s.st_mode):
                row.append(os.readlink(path))
                try:
                    t=path.stat();row.append([t.st_dev,t.st_ino,t.st_mode,t.st_size,t.st_mtime_ns,t.st_ctime_ns])
                except FileNotFoundError:row.append('MISSING_TARGET')
            need(stamp(path.lstat())==stamp(s),'entry changed during metadata fence')
        h.update(p.raw_json(row));count+=1
    def onerror(error):raise error
    for name in sorted(roots):
        root=Path(name);record(root)
        if root.is_dir() and not root.is_symlink():
            for directory,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
                dirs.sort();files.sort()
                for leaf in dirs+files:record(Path(directory)/leaf)
    return dict(sha256=h.hexdigest(),entries=count,root_count=len(roots))


def load_basis(ctx):
    def load():
        value,bp=ctx.read(r.BASELINE)
        clean,rp,tp,original=ctx.once('clean',lambda:r.load_clean(ctx.checkpoint))
        need(value.get('schema')==r.BASELINE_SCHEMA and value.get('status')==r.BASELINE_STATUS and
             value.get('compiler_started') is False and value.get('transport_started') is False and
             not any(k in value for k in ('clean_report','original_basis','original_source_pins','boundaries')),
             'original thin immutable pointer bridge')
        need(exact(value['clean_report_pin'],rp) and exact(value['clean_tool_pin'],tp) and
             exact(value['old_bridge_pin'],clean['old_bridge_pin']) and exact(value['old_bridge_tool_pin'],clean['old_bridge_tool_pin']) and
             value['original_source_closure_sha256']==digest(clean['source_pins']) and
             exact(value['root_paths'],clean['old_resources']['root_paths']) and
             value['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and
             value['outside_binary_pins_sha256']==digest(clean['outside_binary_pins']),
             'all original pointer and inventory predicates')
        base=dict(value,clean_report=clean,original_basis=original,original_source_pins=clean['source_pins'],
            old_source_pins=clean['source_pins'],boundaries=clean['retained_snapshots'])
        sources=validate_stored_sources(base,value['source_pins'])
        need(value['source_closure_sha256']==digest(sources),'original390 digest')
        for source in sources.values():ctx.verify(source)
        candidates={n:p.pin(n,ctx.checkpoint) for n in sorted(NEW_PATHS)}
        validate_union(sources,candidates)
        for source in candidates.values():ctx.verify(source)
        initial=value['initial_execution_role_usage'];need(set(initial)==set(r.CHILD_PATHS),'three original child records')
        for role,row in initial.items():
            need(set(row)=={'bytes','source_bytes','files'} and
                 0<=r.integer(row['source_bytes'])<=r.integer(row['bytes']) and r.integer(row['files'])>=0 and
                 row['bytes']+clean['outside_usage'][role]['bytes']<r.PHYSICAL[role] and
                 row['source_bytes']+clean['outside_usage'][role]['source_bytes']<r.SOURCE[role],
                 'initial complete parent allocations')
        need(initial['build']==dict(bytes=0,source_bytes=0,files=0),'original fresh work was absent')
        r.previous.validate_budget(value['budget']);r.complete_roots(base)
        actual,ap=ctx.read(r.BASELINE_TOOL);end=r.previous.strict_terminal(actual,bp,r.BASELINE_STATUS)
        r.previous.validate_budget(end['budget'])
        need(end['source_count']==390 and end['root_count']==228 and
             end['budget']['elapsed_seconds']>=value['budget']['elapsed_seconds'] and
             end['budget']['peak_rss_bytes']>=value['budget']['peak_rss_bytes'],'actual original bridge terminal')
        return base,dict(bridge_pin=bp,bridge_tool_pin=ap,clean_report_pin=value['clean_report_pin'],
            clean_tool_pin=value['clean_tool_pin']),candidates
    return ctx.once('basis',load)


def tools_now(ctx,base):
    def load():
        row=base['clean_report']['old_resources'];tools,aliases=row['tool_pins'],row['tool_aliases']
        need(set(tools)==set(aliases)==p.TOOL_ROLES,'all eleven exact inherited tool roles')
        for role,value in tools.items():
            ctx.verify(value,tool=True)
            need(str(Path(aliases[role]).resolve())==value['path'],'unchanged actual tool alias')
        return tools,aliases
    return ctx.once('tools',load)


def recorded_resources(value,base):
    """All original ledger predicates; historical390 is checked as historical data."""
    need(value.get('schema')==r.SCHEMA and value.get('status')==r.STATUS and
         value.get('source_count')==390 and value.get('root_count')==228 and
         all(value.get(k) is False for k in (*r.NOT_ADMITTED,'complete_build_admitted')),'original non-admitting390/228 record')
    validate_stored_sources(base,value['source_pins'])
    need(value['source_closure_sha256']==digest(value['source_pins']) and
         exact(value['root_paths'],r.complete_roots(base)) and exact(value['roots'],value['root_paths']) and
         exact(value['accounting_paths'],r.ACCOUNTING_PATHS) and exact(value['execution_paths'],r.PATHS) and
         exact(value['physical_envelopes'],r.PHYSICAL) and exact(value['source_envelopes'],r.SOURCE) and
         value['external_envelope_bytes']==r.EXTERNAL,'original complete parent scope')
    anchors=value['anchors']
    need(set(anchors)=={'bridge_pin','bridge_tool_pin','clean_report_pin','clean_tool_pin'} and
         anchors['bridge_pin']['path']==str(r.BASELINE) and anchors['bridge_tool_pin']['path']==str(r.BASELINE_TOOL) and
         exact(anchors['clean_report_pin'],base['clean_report_pin']) and
         exact(anchors['clean_tool_pin'],base['clean_tool_pin']),'exact original bridge anchors')
    roles=r.validate_roles(value['role_usage'])
    past=r.validate_roles(value['retained_role_usage'],r.old.inherited.ACCOUNTING_PATHS,r.old.inherited.PHYSICAL,r.old.inherited.SOURCE)
    ancestor=r.validate_roles(value['ancestor_role_usage'],r.old.old.old.PATHS,r.old.old.old.PHYSICAL,r.old.old.old.SOURCE)
    need(exact(roles['candidate'],past['candidate']) and exact(roles['candidate'],ancestor['candidate']) and
         exact(roles['export'],past['export']),'shared roots accounted once')
    fd=r.integer(value['fd_observation']['bytes']);pool=r.old.validate_pool(value['native_pool'],fd)
    delta=r.materialized_bytes(pool,ancestor,past,roles)-r.baseline_materialized_bytes(base)
    need(type(value['materialized_delta_bytes']) is int and value['materialized_delta_bytes']==delta and
         value['uncredited_initial_new_bytes']==sum(v['bytes'] for v in base['initial_execution_role_usage'].values()),
         'independently recomputed credit, no refunded initial bytes')
    clean=base['clean_report'];outside=r.validate_outside_shape(clean['retained_snapshots'],clean['outside_binary_pins'])
    need(exact(value['execution_outside_usage'],outside) and exact(value['backup_child_envelope'],dict(
         bytes=r.PHYSICAL['backup']-outside['backup']['bytes'],source_bytes=r.SOURCE['backup']-outside['backup']['source_bytes'])),
         'complete backup and outside debt')
    for role,row in outside.items():
        need(all(roles[role][k]>=row[k] for k in ('bytes','source_bytes','files')),'no historical byte refund')
    kept=value['retained'];original=clean['old_resources']
    need(exact(value['tool_pins'],original['tool_pins']) and exact(value['tool_aliases'],original['tool_aliases']) and
         set(kept)=={'original_retained','retained_snapshots_sha256','old_root_count','all_original_roots_and_reserves_retained','readonly_export_unchanged'} and
         exact(kept['original_retained'],original['retained']) and
         kept['retained_snapshots_sha256']==digest(clean['retained_snapshots']) and kept['old_root_count']==228 and
         kept['all_original_roots_and_reserves_retained'] is True and kept['readonly_export_unchanged'] is True,
         'all original failure bytes and complete reservations')
    ledger=r.forecast(original,current_free=value['filesystem_free_bytes'],materialized_delta=delta,open_unlinked_bytes=fd)
    need(exact(ledger,value['forecast']) and all(v is True for v in ledger['gates'].values()),'all independent unchanged ledger equations')
    finishing=value['budget'].get('finalization_only');need(type(finishing) is bool,'explicit finalization phase')
    r.previous.validate_budget(value['budget'],worker=finishing,finalization_only=finishing)
    return value


def validate_resource_report(value,base,*,phase,owner_started,sources):
    need(value.get('schema')==p.RESOURCE_SCHEMA and
         value.get('status') in ('MEASURED_COMPLETE_RESOURCES_READONLY','PASS_PREPARATION_RESOURCES') and
         value.get('operation')=='build' and value.get('phase')==phase in p.PHASES and
         value.get('owner_started')==owner_started and exact(value['source_pins'],sources),'original same-owner audit record')
    recorded_resources(dict(value,schema=r.SCHEMA,status=r.STATUS,forecast=value['ledger']),base)
    effective=r.execution_budget_from_usage(value['execution_outside_usage'])
    need(exact(effective['execution_envelopes'],value['execution_envelopes']) and
         value['current_free_bytes']==value['filesystem_free_bytes'] and value['current_open_unlinked_bytes']==value['fd_observation']['bytes'] and
         exact(value['forecast'],dict(value['ledger']['values'],gates=value['ledger']['gates'],root_count=228)),
         'complete parent ledger and residual child envelope')
    p.validate_budget(value['budget'],worker=phase in ('before','after'),finalization_only=phase=='after')
    return value


def validate_baseline(ctx,base,anchors):
    def load():
        value,bp=ctx.read(p.BASELINE);sources=base['source_pins']
        need(value.get('schema')==p.BASELINE_SCHEMA and value.get('status')==p.BASELINE_STATUS and
             value.get('compiler_started') is False and value.get('transport_started') is False,'original no-build baseline')
        need(exact(value['bridge_pins'],anchors) and exact(value['source_pins'],sources) and
             value['source_closure_sha256']==digest(sources) and exact(value['root_paths'],r.complete_roots(base)) and
             exact(value['failure_boundary_pin'],anchors['bridge_pin']) and exact(value['accounting_paths'],p.ACCOUNTING_PATHS) and
             exact(value['paths'],p.PATHS),'complete original228 baseline')
        auth,ap=ctx.read(p.C/'RESOURCE_AUTHORIZATION.json.gz');p.validate_authorization(auth,sources)
        need(exact(ap,value['authorization_pin']) and exact(value['environment'],p.environment()),'same authority and current Host')
        tools,aliases=tools_now(ctx,base)
        need(exact(value['tool_pins'],tools) and exact(value['tool_aliases'],aliases),'same pinned tools')
        kept=ctx.once('retained',lambda:r.verify_retained(base,ctx.checkpoint))
        need(exact(value['retained'],kept),'complete independent retained validation')
        outside=value['execution_outside_snapshot'];r.execution_budget(outside)
        clean=base['clean_report']
        need(exact(outside['retained_roots'],clean['retained_snapshots']) and
             exact(outside['outside_binary_pins'],clean['outside_binary_pins']) and
             exact(outside['execution_outside_usage'],clean['outside_usage']),
             'outside proof is exactly the inventory already checked by verify_retained')
        for key,wanted in r.execution_budget(outside).items():need(exact(value[key],wanted),'residual envelope '+key)
        need(value['readonly_export_pin']['path']==str(r.EXPORT_MANIFEST) and
             exact(value['readonly_export_pin'],clean['readonly_export_pin']),'exact unchanged export manifest')
        ctx.verify(value['readonly_export_pin']);p.validate_budget(value['budget'])
        return value,bp,auth,ap
    return ctx.once('baseline',load)


def verify_native(ctx,value,base,tools,aliases):
    after=value['resource_after'];recorded_resources(after,base)
    before,bp=ctx.read(value['resource_before_pin']['path'])
    need(exact(bp,value['resource_before_pin']),'exact native before-resource bytes');recorded_resources(before,base)
    document=p.validate_document_pin(after['document_pin'])
    need(exact(before['document_pin'],document),'same original native document')
    evidence=ctx.once('native_document',lambda:p.validate_native_document_archive(document,ctx.checkpoint))
    for container in (value,before,after):
        need(exact(container['tool_pins'],tools) and exact(container['tool_aliases'],aliases),'exact eleven tool roles; no broad link exemption')
    for source in value['source_pins'].values():ctx.verify(source)
    for field in ('plan_pin','claim_pin','observer_source_pin','resource_before_pin'):ctx.verify(value[field])
    plan,pp=ctx.read(p.HERE/'EXIT_NATIVE_PLAN.json.gz');need(exact(pp,value['plan_pin']),'fixed original native PLAN')
    claim,cp=ctx.read(p.HERE/'EXIT_NATIVE_CLAIM.json.gz')
    need(exact(cp,value['claim_pin']) and exact(claim['plan_pin'],pp) and claim['owner_pid']==value['owner_pid'] and
         claim['owner_started']==value['owner_started'] and claim['attempts']==1 and claim['retries']==0,'same consumed native claim')
    native=importlib.import_module('process_pending_native_validation')
    # Its original verify_sources also guards imports as390. Here old390 pins
    # remain exact and the separate explicit392 guard includes this reader.
    validate_stored_sources(base,plan['source_pins'])
    for source in plan['source_pins'].values():ctx.verify(source)
    need(exact(plan['source_pins'],value['source_pins']) and plan['source_closure_sha256']==value['source_closure_sha256'] and
         exact(plan['observer_policy'],value['observer_policy']) and
         exact(value['observer_source_pin'],value['source_pins'][str(p.CHURN/'process_pending_observer.py')]),
         'original native plan, result and observer identity')
    for command in value['commands']:
        ctx.verify(command['log_pin']);paths=native.paths(command['case'])
        ready,rp=ctx.read(paths['ready']);need(exact(rp,command['ready_pin']) and exact(ready,command['ready']),'actual ready bytes')
        if command['case']=='indirect-held-zombie':
            held,hp=ctx.read(paths['held']);need(exact(hp,command['held_pin']) and exact(held,command['held']),'actual held pipe bytes')
        if command['case']=='rapid-normal-exit':
            releases=command['timing_driver']['releases'];need(len(releases)==2,'both helper raw waits')
            for index,release in enumerate(releases):
                expected=paths['reaped'+str(index)];saved,sp=ctx.read(expected)
                need(release['raw_wait_pin']['path']==str(expected) and exact(sp,release['raw_wait_pin']) and
                     exact(saved,release['raw_wait']),'fixed original helper wait bytes')
        if command['case']=='controlled-birth-chain':
            for kind in ('born','reaped'):
                for index,item in enumerate(command['birth_driver'][kind]):
                    saved,sp=ctx.read(paths[kind+str(index)])
                    need(exact(sp,item['pin']) and exact(saved,item['value']),'actual birth and raw wait bytes')
        if command['case']=='controlled-frontier-chain':p.verify_actual_frontier_markers(command,native,ctx.checkpoint)
        if command['case']=='post-yield-indirect-exit':p.verify_actual_pending_markers(command,native,ctx.checkpoint)
    return evidence


def qualification(ctx,base):
    def load():
        sources=base['source_pins'];original=base['clean_report']['inherited_qualification']
        r.verify_pin_tree(original,ctx.checkpoint)
        manifest,mp,backup=p.implementation_backup(sources,ctx.checkpoint)
        pure,rp=ctx.read(manifest['pure_report_pin']['path']);tool,tp=ctx.read(manifest['pure_tool_pin']['path'])
        need(exact(rp,manifest['pure_report_pin']) and exact(tp,manifest['pure_tool_pin']) and
             Path(rp['path']).parent==p.HERE and Path(tp['path']).parent==p.HERE,'fixed actual pure evidence')
        end=p.strict_terminal(tool,rp,p.PURE_STATUS);p.validate_qualified_report(pure,end,sources)
        native,np=ctx.read(manifest['observer_report_pin']['path']);actual,ntp=ctx.read(manifest['observer_tool_pin']['path'])
        need(exact(np,manifest['observer_report_pin']) and exact(ntp,manifest['observer_tool_pin']) and
             np['path']==str(p.HERE/'EXIT_NATIVE_RESULT.json.gz') and ntp['path']==str(p.HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
             'fixed original native and actual terminal')
        finish=p.strict_terminal(actual,np,p.NATIVE_STATUS);p.validate_qualified_report(native,finish,sources,native=True)
        module=importlib.import_module('process_pending_native_validation')
        need(Path(module.__file__).resolve()==p.HERE/'process_pending_native_validation.py','explicit original native reader')
        module.validate_qualification(native,ctx.checkpoint)
        tools,aliases=tools_now(ctx,base);document=verify_native(ctx,native,base,tools,aliases)
        observer=p.pin(p.CHURN/'process_pending_observer.py',ctx.checkpoint)
        need(exact(observer,sources[observer['path']]),'unchanged qualified observer source')
        fields=('qualification_manifest_pin','qualification_pins','implementation_backup','monitor_qualification')
        need(all(k in original for k in fields),'complete inherited native and scientific qualification')
        return dict(**{k:original[k] for k in fields},inherited_qualification=dict(original),new_implementation_backup=backup,
            candidate_test_qualification=dict(manifest_pin=mp,report_pin=rp,tool_pin=tp,count=pure['count']),
            exit_boundary_qualification=dict(report_pin=np,tool_pin=ntp,status=native['status'],
                document_retention_pin=document['retention_pin'],document_archive_pin=document['archive_pin']),
            observer_source_pin=observer,observer_qualification_pin=np,observer_qualification_tool_pin=ntp)
    return ctx.once('qualification',load)


def validate_preparation(ctx,prep,base,anchors):
    p.validate_preparation_shape(prep)
    baseline,bp,auth,ap=validate_baseline(ctx,base,anchors)
    p.validate_authorization(auth,prep['source_pins'])
    need(exact(bp,prep['retained_baseline_pin']) and exact(ap,prep['authorization_pin']) and
         exact(baseline['failure_boundary_pin'],prep['failure_boundary_pin']) and
         exact(baseline['readonly_export_pin'],prep['readonly_export_pin']),'actual original baseline and export')
    for key,wanted in r.execution_budget(baseline['execution_outside_snapshot']).items():
        need(exact(prep[key],wanted),'unchanged actual child allowance '+key)
    report,rp=ctx.read(p.operation_path('RESOURCES'))
    need(exact(rp,prep['resource_report_pin']) and report.get('authorization_checked') is True and
         exact(report['authorization_pin'],ap),'actual complete resource authority')
    validate_resource_report(report,base,phase='prepare',owner_started=prep['owner_started'],sources=prep['source_pins'])
    need(report['status']=='PASS_PREPARATION_RESOURCES' and exact(report['forecast'],prep['measured']),'original prepared conserved ledger')
    qualified=qualification(ctx,base)
    historical=ctx.once('historical_qualifications',lambda:p.historical.historical_qualifications(ctx.checkpoint))
    tools,aliases=tools_now(ctx,base)
    for key,wanted in dict(**qualified,**historical,tool_pins=tools,tool_aliases=aliases).items():
        need(exact(prep.get(key),wanted) and exact(report.get(key),wanted),'complete original qualification '+key)
    need(prep['source_manifest_sha256']==report['source_manifest_sha256']==p.manifest_sha(),'unchanged numerical source manifest')
    return baseline,bp


def live_accounting(ctx,base):
    """Never cached: current FD, all role classes, exact binaries and free space."""
    ctx.metrics['live_accounting']=ctx.metrics.get('live_accounting',0)+1
    bridge,_=ctx.once('native_registry_basis',lambda:r.old.old.frozen_basis(ctx.checkpoint))
    original,_=ctx.once('native_original_basis',lambda:r.old.old.old.frozen_basis(ctx.checkpoint))
    tools,aliases=r.old.old.old.tools_now(original,ctx.checkpoint)
    expected=base['clean_report']['old_resources']
    need(exact(tools,expected['tool_pins']) and exact(aliases,expected['tool_aliases']),'current exact tools and aliases')
    fd=r.old.old.old.previous.previous.owned_open_unlinked([os.getpid()],ctx.checkpoint)
    pool=r.old.old.old.pool_check(check=ctx.checkpoint,open_unlinked_bytes=fd['bytes'],binary_registry=bridge['native_binary_registry'])
    ancestor=r.old.old.old.scan_roles(ctx.checkpoint);past=r.old.inherited.scan_accounting_roles(ctx.checkpoint)
    roles=r.scan_accounting_roles(ctx.checkpoint);free=shutil.disk_usage(r.ROOT).free
    delta=r.materialized_bytes(pool,ancestor,past,roles)-r.baseline_materialized_bytes(base)
    ledger=r.forecast(expected,current_free=free,materialized_delta=delta,open_unlinked_bytes=fd['bytes'])
    need(all(v is True for v in ledger['gates'].values()),'all current228 resource gates')
    return dict(tool_pins=tools,tool_aliases=aliases,fd_observation=fd,native_pool=pool,
        ancestor_role_usage=ancestor,retained_role_usage=past,role_usage=roles,filesystem_free_bytes=free,
        materialized_delta_bytes=delta,forecast=ledger)


def analyze(prep,check,owner_started,phase='before'):
    """Read-only equivalent predicates, with a fresh context; no audit publication."""
    ctx=PhaseContext(check,owner_started,phase)
    budget=p.Budget(owner_started,worker=True,finalization_only=phase=='after')
    budget.worker_started=ctx.entered
    try:
        sys.addaudithook(p.no_process)
        p.owner_clock(owner_started,finalization_only=phase=='after')
        # Read only the fixed root list before the fence; the complete clean
        # proof is loaded afresh inside it, never accepted from this bootstrap.
        bootstrap,bpin=p.read(r.CLEAN_REPORT,ctx.checkpoint)
        need(bpin['sha256']==r.CLEAN_SHA,'fixed root-list bootstrap')
        roots=r.complete_roots({'clean_report':bootstrap})
        first=metadata_fence(roots,ctx.checkpoint)
        del bootstrap
        base,anchors,candidates=load_basis(ctx)
        sources=validate_union(base['source_pins'],candidates)
        need(exact(roots,r.complete_roots(base)),'full validated root list equals initial fence')
        actual,prepp=ctx.read(p.operation_path('PREPARATION'))
        need(exact(actual,prep),'caller preparation equals immutable actual receipt')
        baseline,bp=validate_preparation(ctx,prep,base,anchors)
        tools,aliases=tools_now(ctx,base)
        # End checks are deliberately fresh, not memoized. Full source/tool
        # hashes and whole228 metadata include all immutable and live roles.
        for source in sources.values():p.verify(source,ctx.checkpoint)
        for role,tool in tools.items():
            p.verify(tool,ctx.checkpoint,tool=True)
            need(str(Path(aliases[role]).resolve())==tool['path'],'end tool alias unchanged')
        for pinned in ctx.read_pins.values():p.verify(pinned,ctx.checkpoint)
        # The one complete live collect is at the return boundary, after all
        # qualification checks, as in the original audit. No live value is cached.
        measured=live_accounting(ctx,base)
        document=p.pin(r.DOC,ctx.checkpoint)
        last=metadata_fence(roots,ctx.checkpoint);need(exact(first,last),'full228 state changed during audit')
        validate_union(base['source_pins'],candidates)
        tools_now(ctx,base);budget.check()
        outside=base['clean_report']['outside_usage']
        value=dict(schema=RESOURCE_SCHEMA,status=STATUS,source_pins=sources,source_count=SOURCE_COUNT,
            source_closure_sha256=digest(sources),original_source_pins=base['source_pins'],original_source_count=390,
            original_qualification_scope_unchanged=True,root_count=228,root_paths=roots,roots=roots,anchors=anchors,
            retained=baseline['retained'],accounting_paths=dict(r.ACCOUNTING_PATHS),execution_paths=dict(r.PATHS),
            physical_envelopes=dict(r.PHYSICAL),source_envelopes=dict(r.SOURCE),external_envelope_bytes=r.EXTERNAL,
            uncredited_initial_new_bytes=sum(v['bytes'] for v in base['initial_execution_role_usage'].values()),
            execution_outside_usage=outside,backup_child_envelope=dict(bytes=r.PHYSICAL['backup']-outside['backup']['bytes'],
                source_bytes=r.SOURCE['backup']-outside['backup']['source_bytes']),baseline_pin=bp,
            document_pin=document,owner_started=owner_started,phase=phase,budget=budget.facts(),
            complete_build_admitted=False,**dict.fromkeys(r.NOT_ADMITTED,False),**measured)
        # Independently recompute all ledger equations with the original
        # scientific identities, then retain the explicit new audit closure.
        historical=dict(value,schema=r.SCHEMA,status=r.STATUS,source_pins=base['source_pins'],
            source_count=390,source_closure_sha256=digest(base['source_pins']))
        recorded_resources(historical,base)
        ctx.close();budget.check()
        return dict(schema=SCHEMA,status=STATUS,preparation_pin=prepp,resources=value,
            original_qualification_source_count=390,audit_source_count=SOURCE_COUNT,resource_root_count=228,
            validation_counts=dict(ctx.metrics),first_metadata_fence=first,last_metadata_fence=last,
            elapsed_seconds=ctx.clock()-ctx.entered,owner_started=owner_started,phase=phase,budget=budget.facts(),
            context_closed=True,audit_published=False,build_authorized=False,compiler_started=False,
            native_started=False,initialization_started=False,transport_started=False)
    except BaseException:
        ctx.closed=True
        raise
