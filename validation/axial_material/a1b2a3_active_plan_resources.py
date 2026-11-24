"""Conserved 203-root resource proposal for the active-loop read-only PLAN.

The frozen 212-source collector runs before this module is imported. Its full
report and current 200-root snapshot become an immutable boundary. Subsequent
checks scan every retained root and validate the explicit 218-source union;
no frozen import guard is patched or asked to accept an undeclared module.
"""
from __future__ import annotations
import os
from pathlib import Path
import resource
import shutil
import stat
import time
import a1b2a3_active_build_preparation as previous
import a1b2a3_prefix_plan as legacy

ROOT,FOLDER=previous.ROOT,previous.FOLDER
need,exact,pin,read,verify=previous.need,previous.exact,previous.pin,previous.read,previous.verify
integer,digest=previous.integer,previous.digest
MIB=2**20
C=CONTROL_ROOT=ROOT/'validation/artifacts/a1b2a3-active-plan-20261031'
OUT=ROOT/'validation/artifacts/a1b2a3-active-test-20261031'
BACKUP=ROOT/'validation/artifacts/a1b2a3-active-plan-backup-20261031'
BACKUP_ROOT=BACKUP
PATHS=dict(control=str(C),output=str(OUT),backup=str(BACKUP))
CAPS=dict(fresh_bytes=27*2**28,source_bytes=340*MIB)
REFERENCE_CAPS=dict(previous.CAPS)
CONTROL_BOUND,OUTPUT_BOUND,BACKUP_BOUND=3*MIB,128*MIB,2*MIB
EXTERNAL_SOURCE_BOUND=MIB//2
DRAFT_POOL_BOUND=3*MIB
FINAL_RECEIPT_RESERVE_BYTES=128*1024
NORMAL_CONTROL_LIMIT_BYTES=CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS=dict(native_seconds=20,host_seconds=300,rss_bytes=512*MIB,threads=1,
    attempts=1,retries=0,output_bytes=OUTPUT_BOUND,log_bytes=32*MIB,control_bytes=CONTROL_BOUND)
NEW_SOURCE_NAMES=tuple('validation/axial_material/'+prefix+name+'.py'
    for name in ('a1b2a3_active_plan_resources','a1b2a3_active_plan','a1b2a3_active_plan_checks')
    for prefix in ('','test_'))
SCHEMA='SPOT_ACTIVE_PLAN_RESOURCES_V1'
BASELINE_SCHEMA='SPOT_ACTIVE_PLAN_BUILD_RESOURCE_BASELINE_V1'
BASELINE=C/'BUILD_RESOURCE_BASELINE.json.gz'
BASELINE_TOOL=C/'BUILD_RESOURCE_BASELINE_TOOL_RETURN.json'
GATE_SHA='bcdf4df1985e05fa514940275af727704287a880a26b92e727f90ec48888ae44'
BINDING_SHA='557cac0724df1680fd4a35948b721bbb9136458258b4dd115d213edb3ecd637e'
FINAL_SHA='fd3db4eb62e15e9e3a188d0d9c20394d587e21dafe3fa8f40dfd250fa1748cbb'
RETENTION_SHA='16246b92759dae0d93687407631c24d78aac8a326146cf962f51475cf6bf0e24'
INHERITED_SOURCE_SHA='ce4d4241bdfc57af5e97049349047f6c68ad8def8275bba68c8bc6e3d38d1295'
FIELDS=previous.proposal.FIELDS
DOC=ROOT/'INPUTS_AND_RESULTS.md'
DOC_BASE_BYTES=513083


def frozen_basis(check=lambda:None):
    gate,gp=read(previous.C/'BUILD_GATE.json.gz',check)
    binding,bp=read(previous.C/'READONLY_BINDING.json.gz',check)
    final,fp=read(previous.C/'FINAL_READONLY.json.gz',check)
    retention,rp=read(previous.BACKUP/'RETENTION.json.gz',check)
    need([p['sha256'] for p in (gp,bp,fp,rp)]==[GATE_SHA,BINDING_SHA,FINAL_SHA,RETENTION_SHA],
         'exact successful active build, binding, closeout and backup')
    need(gate['schema']=='SPOT_PREFIX_FORWARD_ACTIVE_BUILD_SUPERVISOR_V1' and
         gate['status']=='PASS_COMPLETE_BUILD_NO_TRANSPORT' and gate['all_children_reaped'] is True and
         all(gate[k] is False for k in ('execution_admitted','initialization_started','transport_started')),
         'complete active build without transport')
    need(binding['status']=='PASS_CURRENT_PREFIX_FORWARD_ACTIVE_BINDINGS_NO_TRANSPORT' and
         binding['mode']==previous.MODE and binding['qualification']['readonly_admitted'] is True and
         binding['execution_admitted'] is False and binding['transport_authorized'] is False,
         'fixed read-only active runtime identity')
    need(final['schema']=='SPOT_ACTIVE_COMPLETE_READONLY_HOST_V1' and
         final['status']=='PASS_COMPLETE_READONLY_HOST_NO_TRANSPORT' and exact(final['binding_pin'],bp) and
         final['read_only_host_admitted'] is True and final['new_attempts_authorized']==0 and
         all(final[k] is False for k in ('execution_admitted','initialization_started','transport_started')),
         'successful independent read-only closeout')
    need(retention['status']=='PASS_ALL_ARCHIVED_BYTES_RESTORED_READONLY' and
         retention['restore']['all_original_bytes_verified'] is True and
         exact(retention['resource_caps'],REFERENCE_CAPS),'complete local retained raw backup')
    verify(retention['archive_pin'],check)
    sources=gate['source_pins']
    need(len(sources)==212 and digest(sources)==gate['source_closure_sha256']==INHERITED_SOURCE_SHA,
         'exact frozen 212-source build closure')
    previous.frozen_source_subset(sources)
    for name,p in sources.items():need(name==p['path'],'frozen source path');verify(p,check)
    inherited=final['resources']['root_paths'];roots(inherited)
    need(exact(final['resources']['source_pins'],sources) and
         exact(final['resources']['resource_caps'],REFERENCE_CAPS) and
         exact(binding['resource_paths'],previous.RESOURCE_PATHS),'full active source/resource scope')
    anchors=dict(build_gate_pin=gp,binding_pin=bp,closeout_pin=fp,retention_pin=rp,
                 archive_pin=retention['archive_pin'])
    return dict(source_pins=sources,root_paths=inherited,gate=gate,binding=binding),anchors


def validate_sources(sources,inherited):
    added={str(ROOT/n) for n in NEW_SOURCE_NAMES}
    need(len(inherited)==212 and len(added)==6 and not added.intersection(inherited),
         '212 frozen plus six distinct PLAN implementation files')
    need(type(sources) is dict and set(sources)==set(inherited)|added and
         all(exact(sources[n],p) for n,p in inherited.items()) and
         all(n==p.get('path') for n,p in sources.items()),'exact 218-source union')
    count=sum(integer(sources[n]['size_bytes'],n) for n in added)
    need(count<EXTERNAL_SOURCE_BOUND,'complete new implementation exceeds 512 KiB')
    return count


def current_sources(check=lambda:None):
    basis,anchors=frozen_basis(check);sources=dict(basis['source_pins'])
    for n in NEW_SOURCE_NAMES:sources[str(ROOT/n)]=pin(ROOT/n,check)
    validate_sources(sources,basis['source_pins'])
    previous.execution.validate_dynamic_sources(sources)
    return sources,anchors


def roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==200,'all 200 retained roots')
    result=[*inherited,*(PATHS[k] for k in ('control','output','backup'))]
    need(len(set(result))==203,'three distinct new roots')
    parts=[]
    for name in result:
        need(type(name) is str,'literal root');p=Path(name)
        need(p.is_absolute() and str(p)==name and '..' not in p.parts and
             not name.startswith('//'),'canonical absolute root')
        parts.append(p.parts)
    parts.sort();need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'nested roots refused')
    return result


def assert_new_paths_absent():
    need(all(not os.path.lexists(p) for p in PATHS.values()),'all three new paths must be unused')
    return {k:dict(path=p,state='ABSENT') for k,p in PATHS.items()}


def inventory(path,bound,check=lambda:None,*,require_absent=False):
    path=previous.old.previous.safe(path)
    if require_absent:need(not os.path.lexists(path),'future output remains absent')
    if not os.path.lexists(path):return {}
    need(path.is_dir(),'ordinary evidence directory')
    rows={};total=0
    for item in sorted(path.rglob('*')):
        check();st=item.lstat();need(not stat.S_ISLNK(st.st_mode),'new linked evidence refused')
        if stat.S_ISDIR(st.st_mode):continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'new single-link ordinary evidence')
        p=pin(item,check);total+=p['size_bytes'];need(total<bound,'new evidence envelope exceeded')
        rows[str(item)]=p
    return rows


def validate_usage(usage):
    need(type(usage) is dict and set(usage)=={'control_bytes','output_bytes','backup_bytes'},'three exact usage fields')
    for k,v in usage.items():integer(v,k)
    need(usage['control_bytes']<CONTROL_BOUND and usage['backup_bytes']<BACKUP_BOUND and
         usage['output_bytes']==0,'bounded evidence and absent future output')
    return usage


def validate_caps(caps):
    need(type(caps) is dict and set(caps)==set(REFERENCE_CAPS),'exact resource cap fields')
    for k,v in caps.items():need(integer(v,k)>=REFERENCE_CAPS[k],'historical cap reserves cannot decrease')
    return caps


def document_accounting(check=lambda:None):
    retention,rp=read(previous.BACKUP/'RETENTION.json.gz',check)
    need(rp['sha256']==RETENTION_SHA,'fixed document baseline retention')
    old=retention['doc_pin'];current=pin(DOC,check)
    need(old['path']==str(DOC) and old['size_bytes']==DOC_BASE_BYTES and
         current['size_bytes']>=old['size_bytes'],'retained document cannot shrink')
    # The exact previous revision remains in its pinned, restored archive.
    # Current-status paragraphs may be revised while the full old allocation
    # remains charged; charge all positive byte growth to this new envelope.
    verify(current,check)
    return dict(baseline_pin=old,current_pin=current,growth_bytes=current['size_bytes']-old['size_bytes'],
                charged_in_external_implementation_envelope=True,
                old_revision_retained_in_pinned_archive=True)


def draft_pool_check(additional_bytes=0,check=lambda:None,*,unlinked_bytes=None):
    integer(additional_bytes,'pending publication')
    control=inventory(C,CONTROL_BOUND,check);backup=inventory(BACKUP,BACKUP_BOUND,check)
    inventory(OUT,OUTPUT_BOUND,check,require_absent=True)
    source=sum(pin(ROOT/n,check)['size_bytes'] for n in NEW_SOURCE_NAMES)
    document=document_accounting(check);implementation=source+document['growth_bytes']
    need(implementation<EXTERNAL_SOURCE_BOUND,'six sources and document growth bound')
    if unlinked_bytes is None:unlinked_bytes=previous.execution.owned_open_unlinked([os.getpid()],check)['bytes']
    integer(unlinked_bytes,'own unlinked files')
    total=implementation+sum(p['size_bytes'] for p in (*control.values(),*backup.values()))+unlinked_bytes
    need(total+additional_bytes<DRAFT_POOL_BOUND,'complete independent 3 MiB draft pool')
    return dict(current_bytes=total,pending_bytes=additional_bytes,full_pool_bytes=DRAFT_POOL_BOUND,
        implementation_bytes=implementation,source_bytes=source,document_growth_bytes=document['growth_bytes'],
        control_bytes=sum(p['size_bytes'] for p in control.values()),
        backup_bytes=sum(p['size_bytes'] for p in backup.values()),open_unlinked_bytes=unlinked_bytes,
        no_old_reservation_reused=True)


def active_role_snapshot(check=lambda:None):
    rows={};ident=previous.old.previous.identity._identity
    for role,name in previous.RESOURCE_PATHS.items():
        root=previous.old.previous.safe(name);need(root.is_dir(),'completed build role directory')
        h=previous.hashlib.sha256();count=total=0
        for item in [root,*sorted(root.rglob('*'))]:
            check();st=item.lstat();need(not stat.S_ISLNK(st.st_mode),'new active build role link')
            if stat.S_ISREG(st.st_mode):
                need(st.st_nlink==1,'active role hardlink');count+=1;total+=st.st_size
            else:need(stat.S_ISDIR(st.st_mode),'active role special file')
            h.update(previous.raw_json([str(item.relative_to(root)),*ident(st)]));h.update(b'\n')
            need(ident(item.lstat())==ident(st),'active role changed while scanning')
        rows[role]=dict(path=name,files=count,bytes=total,metadata_sha256=h.hexdigest())
    return rows


def retained_snapshot(check=lambda:None):
    legacy,_=previous.frozen_basis(check)
    old_roots=legacy['retained_basis']['root_paths']
    return dict(old195=previous.scan_retained_roots(old_roots,check),
                active5=active_role_snapshot(check),active_role_usage=previous.scan_roles(check))


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')=='PASS_FROZEN_200_ROOT_BASELINE' and
         value.get('transport_started') is False,'complete frozen 200-root baseline')
    basis,anchors=frozen_basis(check)
    need(exact(value['anchors'],anchors) and exact(value['source_pins'],basis['source_pins']) and
         exact(value['root_paths'],basis['root_paths']),'baseline source/anchor/root identity')
    report=value['clean_report']
    previous.validate_resources(report,operation='build',phase=report['phase'],
        owner_started=report['owner_started'],source_pins=basis['source_pins'])
    need(exact(report['root_paths'],value['root_paths']) and value['clean_report_sha256']==digest(report),
         'complete original clean 212-source audit')
    snapshot=value['snapshot']
    need(len(snapshot['old195'])==195 and set(snapshot['active5'])==set(previous.RESOURCE_PATHS) and
         exact(snapshot['old195'],report['retained_resources']['root_snapshot']) and
         exact(snapshot['active_role_usage'],report['role_usage']),'full baseline snapshot and role usage')
    captured=value['capture_source_pins']
    need(type(captured) is dict and set(captured)=={str(ROOT/n) for n in NEW_SOURCE_NAMES},
         'exact six captured implementation sources')
    for name,p in captured.items():need(name==p['path'],'captured source path');verify(p,check)
    previous.validate_budget(value['budget'])
    need(exact(value['environment'],previous.environment()),'baseline Host changed')
    return value


def capture_baseline(clean_report,check=lambda:None,*,owner_started):
    """Call after the clean 212-source collector; this never reruns that entry."""
    previous.owner_clock(owner_started);check()
    basis,anchors=frozen_basis(check)
    previous.validate_resources(clean_report,operation='build',phase=clean_report['phase'],
        owner_started=owner_started,source_pins=basis['source_pins'])
    need(clean_report['owner_started']==owner_started and all(clean_report['forecast']['gates'].values()),
         'same-owner successful clean boundary')
    need(not os.path.lexists(BASELINE),'exclusive baseline publication')
    sources,_=current_sources(check)
    snapshot=retained_snapshot(check)
    need(exact(snapshot['active_role_usage'],clean_report['role_usage']),'clean report/actual role boundary changed')
    value=dict(schema=BASELINE_SCHEMA,status='PASS_FROZEN_200_ROOT_BASELINE',clean_report=clean_report,
        clean_report_sha256=digest(clean_report),root_paths=basis['root_paths'],source_pins=basis['source_pins'],
        anchors=anchors,snapshot=snapshot,environment=previous.environment(),owner_started=owner_started,
        capture_source_pins={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},transport_started=False,
        budget=previous.Budget(owner_started).facts())
    validate_baseline(value,check)
    need(exact(snapshot,retained_snapshot(check)),'200-root capture boundary changed')
    for p in sources.values():verify(p,check)
    previous.execution.validate_dynamic_sources(sources)
    raw=previous.gzip.compress(previous.raw_json(value),mtime=0)
    draft_pool_check(len(raw),check)
    need(sum(p['size_bytes'] for p in inventory(C,CONTROL_BOUND,check).values())+len(raw)<NORMAL_CONTROL_LIMIT_BYTES,
         'baseline leaves fixed closing reserve')
    previous.owner_clock(owner_started);check()
    with BASELINE.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    p=pin(BASELINE,check);need(exact(read(BASELINE,check)[0],value),'baseline readback')
    return p,value


def load_baseline(check=lambda:None):
    value,p=read(BASELINE,check);validate_baseline(value,check)
    tool,tp=read(BASELINE_TOOL,check);end=legacy.terminal(tool)
    need(exact(end,legacy.frozen.old.decode(tool['calls'][-1]['output'].strip().encode())),
         'single complete terminal JSON without discarded records')
    need(end.get('status')==value['status'] and exact(end.get('report_pin'),p) and
         type(end.get('owner_started')) in (int,float) and end['owner_started']==value['owner_started'],
         'actual baseline terminal identity and owner')
    previous.validate_budget(end['budget']);legacy.terminal_covers_report(value['budget'],end['budget'])
    return value,p,tp


def retained_ledger(sources,check=lambda:None):
    value,bp,tp=load_baseline(check)
    validate_sources(sources,value['source_pins'])
    need(all(exact(sources[n],p) for n,p in value['capture_source_pins'].items()),'captured six-source identity')
    snapshot=retained_snapshot(check)
    need(exact(snapshot,value['snapshot']),'retained 200-root identity changed')
    free=shutil.disk_usage(ROOT).free
    fd=previous.execution.owned_open_unlinked([os.getpid()],check)
    report=value['clean_report'];old=report['inherited_resource_audit'];values=dict(report['forecast'])
    values['projected_fresh_bytes']+=fd['bytes']-old['baseline_open_unlinked_bytes']
    values['projected_free_after_reserves_bytes']+=free-old['filesystem_free_bytes']
    return dict(root_paths=value['root_paths'],source_pins=sources,values=values,
        baseline_pin=bp,baseline_tool_pin=tp,root_snapshot=snapshot,
        baseline_forecast=dict(report['forecast']),baseline_free_bytes=old['filesystem_free_bytes'],
        baseline_open_unlinked_bytes=old['baseline_open_unlinked_bytes'],
        current_free_bytes=free,current_open_unlinked_bytes=fd['bytes'],
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False)


def forecast(base,usage,implementation_bytes,*,proposed_caps=None,include_future_output=True):
    need(type(include_future_output) is bool,'explicit draft/complete stage')
    roots(base['root_paths']);validate_usage(usage);integer(implementation_bytes,'implementation bytes')
    need(implementation_bytes<EXTERNAL_SOURCE_BOUND,'complete six-source implementation bound')
    need(base.get('all_existing_reserves_retained') is True and
         base.get('old_output_reserves_reused') is False and base.get('old_build_slots_reused') is False,
         'all 200-root historical reservations retained')
    caps=validate_caps(dict(CAPS if proposed_caps is None else proposed_caps))
    values=dict(base['values'])
    for k in FIELDS:integer(values[k],k)
    actual=usage['control_bytes']+usage['backup_bytes']+implementation_bytes
    if include_future_output:
        physical=CONTROL_BOUND+OUTPUT_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND
        source=CONTROL_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND
        sr=caps['source_bytes']-REFERENCE_CAPS['source_bytes']
        fr=caps['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
        gate_caps=caps
    else:
        physical=source=DRAFT_POOL_BOUND;sr=fr=0;gate_caps=REFERENCE_CAPS
        need(actual+base.get('current_open_unlinked_bytes',0)<DRAFT_POOL_BOUND,'actual complete draft pool')
    values[FIELDS[0]]+=physical+sr
    values[FIELDS[1]]+=source
    values[FIELDS[2]]+=physical+sr+fr
    debit=physical+sr+fr-actual
    need(values[FIELDS[3]]>=debit,'available free reserve exhausted');values[FIELDS[3]]-=debit
    gates=previous.proposal.gates(values,gate_caps)
    gates.update(output=usage['output_bytes']==0,
        control=usage['control_bytes']<CONTROL_BOUND and usage['backup_bytes']<BACKUP_BOUND)
    return dict(values=values,gates=gates,blocks=sorted(k for k,v in gates.items() if not v),
        stage='complete-future-execution' if include_future_output else 'draft-current',
        root_count=203,proposed_caps=caps,gate_caps=dict(gate_caps),proposed_caps_authorized=False,
        role_physical_reserve_bytes=physical,role_source_reserve_bytes=source,
        directory_actual_bytes=usage['control_bytes']+usage['backup_bytes'],
        implementation_actual_bytes=implementation_bytes,implementation_full_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        draft_pool_bytes=DRAFT_POOL_BOUND,draft_pool_is_subset_of_complete_new_envelopes=True,
        external_source_actual_already_charged_in_old_union=False,
        additional_source_disk_reserve_bytes=sr,additional_fresh_cap_history_free_reserve_bytes=fr,
        future_output_reserve_bytes=OUTPUT_BOUND if include_future_output else 0,
        all_existing_reserves_retained=True,old_output_reserves_reused=False,old_build_slots_reused=False,
        execution_admitted=False,transport_authorized=False)


def validate_report(report,*,source_pins=None):
    need(report.get('schema')==SCHEMA and report.get('status')=='MEASURED_PROPOSAL_NOT_AUTHORIZED',
         'measured unadmitted active PLAN resources')
    for k,v in dict(paths=PATHS,limits=LIMITS,reference_caps=REFERENCE_CAPS).items():
        need(exact(report.get(k),v),'resource scope:'+k)
    basis,anchors=frozen_basis();sources=report['source_pins'];count=validate_sources(sources,basis['source_pins'])
    need(exact(report['inherited_source_pins'],basis['source_pins']) and exact(report['anchors'],anchors) and
         report['source_closure_sha256']==digest(sources) and
         (source_pins is None or exact(source_pins,sources)),'complete 218-source identity')
    baseline,bp,tp=load_baseline();base=report['retained_resources']
    need(all(exact(sources[n],p) for n,p in baseline['capture_source_pins'].items()),'frozen captured six-source union')
    need(exact(base['baseline_pin'],bp) and exact(base['baseline_tool_pin'],tp) and
         exact(base['root_paths'],baseline['root_paths']) and exact(base['root_snapshot'],baseline['snapshot']) and
         exact(base['source_pins'],sources),'complete retained boundary')
    old=baseline['clean_report']['inherited_resource_audit']
    for name in ('current_open_unlinked_bytes','current_free_bytes','baseline_free_bytes','baseline_open_unlinked_bytes'):
        integer(base[name],name)
    expected=dict(baseline['clean_report']['forecast'])
    expected['projected_fresh_bytes']+=base['current_open_unlinked_bytes']-old['baseline_open_unlinked_bytes']
    expected['projected_free_after_reserves_bytes']+=base['current_free_bytes']-old['filesystem_free_bytes']
    need(exact(base['values'],expected) and exact(base['baseline_forecast'],baseline['clean_report']['forecast']) and
         base['baseline_free_bytes']==old['filesystem_free_bytes'] and
         base['baseline_open_unlinked_bytes']==old['baseline_open_unlinked_bytes'],'conserved complete baseline arithmetic')
    need(exact(report['root_paths'],roots(base['root_paths'])) and
         exact(report['inherited_root_paths'],base['root_paths']),'all 203 roots')
    usage={};spec=(('control',C,CONTROL_BOUND),('backup',BACKUP,BACKUP_BOUND),('output',OUT,OUTPUT_BOUND))
    for role,root,bound in spec:
        rows=report[role+'_inventory']
        need(type(rows) is dict and all(n==p['path'] and Path(n).is_relative_to(root) for n,p in rows.items()),'inventory scope')
        usage[role+'_bytes']=sum(integer(p['size_bytes'],'file size') for p in rows.values())
    need(exact(report['usage'],usage) and report['output_inventory']=={},'full measured new usage')
    document=document_accounting()
    need(exact(report['document_accounting'],document),'measured document growth identity')
    count+=document['growth_bytes']
    for key,future in (('prepared_forecast',False),('execution_forecast',True)):
        expected=forecast(base,usage,count,proposed_caps=report['proposed_caps'],include_future_output=future)
        need(exact(report[key],expected),'complete forecast:'+key)
    need(all(report['prepared_forecast']['gates'].values()),'current draft quota refused')
    for k in ('all_existing_reserves_retained','dynamic_source_inventory_not_hidden','read_only'):
        need(report.get(k) is True,'retained resource qualification')
    for k in ('proposed_caps_authorized','execution_admitted','transport_authorized','transport_started','initialization_started'):
        need(report.get(k) is False,'resource accounting grants no execution')
    need(type(report.get('native_children_started')) is int and report['native_children_started']==0,'no child process')
    previous.validate_budget(report['budget'])
    return report


def collect(check=lambda:None,*,owner_started,proposed_caps=None):
    previous.owner_clock(owner_started);check()
    caps=validate_caps(dict(CAPS if proposed_caps is None else proposed_caps))
    sources,anchors=current_sources(check);basis,_=frozen_basis(check)
    document=document_accounting(check)
    count=validate_sources(sources,basis['source_pins'])+document['growth_bytes'];base=retained_ledger(sources,check)
    control=inventory(C,CONTROL_BOUND,check);backup=inventory(BACKUP,BACKUP_BOUND,check)
    output=inventory(OUT,OUTPUT_BOUND,check,require_absent=True)
    usage=dict(control_bytes=sum(p['size_bytes'] for p in control.values()),
               backup_bytes=sum(p['size_bytes'] for p in backup.values()),output_bytes=0)
    prepared=forecast(base,usage,count,proposed_caps=caps,include_future_output=False)
    complete=forecast(base,usage,count,proposed_caps=caps,include_future_output=True)
    draft_pool_check(0,check,unlinked_bytes=base['current_open_unlinked_bytes'])
    for p in sources.values():verify(p,check)
    need(exact(control,inventory(C,CONTROL_BOUND,check)) and exact(backup,inventory(BACKUP,BACKUP_BOUND,check)) and
         inventory(OUT,OUTPUT_BOUND,check,require_absent=True)=={},'new evidence boundary changed')
    previous.execution.validate_dynamic_sources(sources);previous.owner_clock(owner_started);check()
    report=dict(schema=SCHEMA,status='MEASURED_PROPOSAL_NOT_AUTHORIZED',paths=dict(PATHS),limits=dict(LIMITS),
        reference_caps=dict(REFERENCE_CAPS),proposed_caps=caps,proposed_caps_authorized=False,
        source_pins=sources,inherited_source_pins=basis['source_pins'],source_closure_sha256=digest(sources),
        anchors=anchors,root_paths=roots(base['root_paths']),inherited_root_paths=base['root_paths'],
        retained_resources=base,control_inventory=control,backup_inventory=backup,output_inventory=output,usage=usage,
        document_accounting=document,
        prepared_forecast=prepared,execution_forecast=complete,all_existing_reserves_retained=True,
        dynamic_source_inventory_not_hidden=True,read_only=True,owner_started=owner_started,
        native_children_started=0,initialization_started=False,transport_started=False,
        execution_admitted=False,transport_authorized=False,
        budget=dict(elapsed_seconds=time.monotonic()-owner_started,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=False))
    return validate_report(report,source_pins=sources)
