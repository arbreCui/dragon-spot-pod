"""Conserved 205-root execution-preparation ledger; no process entry lives here.

A clean 218-source audit is captured before importing the eight new modules.
Thereafter all 202 immutable roots are rescanned and the one already-reserved
output root follows an explicit staging phase. The old collector is never
patched, hidden, or re-entered with a 226-source dynamic closure.
"""
from __future__ import annotations
import os
from pathlib import Path
import resource
import shutil
import stat
import time
import a1b2a3_active_plan_resources as previous
import a1b2a3_active_plan as formal

ROOT,FOLDER=previous.ROOT,previous.FOLDER
need,exact,pin,read,verify=previous.need,previous.exact,previous.pin,previous.read,previous.verify
integer,digest=previous.integer,previous.digest
legacy=previous.legacy
MIB=2**20
C=CONTROL=EXECUTION=ROOT/'validation/artifacts/a1b2a3-active-execution-20261031-01'
BACKUP=BACKUP_ROOT=ROOT/'validation/artifacts/a1b2a3-active-execution-backup-20261031-01'
OUT,CONTEXT=previous.OUT,previous.OUT/'context'
CAPS=dict(fresh_bytes=55*2**27,source_bytes=348*MIB)
REFERENCE_CAPS=dict(previous.CAPS)
CONTROL_BOUND,BACKUP_BOUND,EXTERNAL_SOURCE_BOUND=3*MIB,2*MIB,MIB//2
OUTPUT_BOUND,LOG_BOUND,DRAFT_POOL_BOUND=128*MIB,32*MIB,2*MIB
FINAL_RECEIPT_RESERVE_BYTES=MIB//2
NORMAL_CONTROL_LIMIT_BYTES=CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS=dict(previous.LIMITS,control_bytes=CONTROL_BOUND)
PATHS=dict(control=str(C),backup=str(BACKUP))
PHASES=('before-output','staged-inputs','output-present')
EXPECTED_NAMES=tuple(prefix+suffix+'.py' for prefix in
    ('a1b2a3_active_execution','test_a1b2a3_active_execution')
    for suffix in ('','_fd','_process','_resources'))
NEW_SOURCE_NAMES=tuple('validation/axial_material/'+name for name in EXPECTED_NAMES)
SCHEMA='A1B2A3_ACTIVE_EXECUTION_RESOURCE_AUDIT_V1'
BASELINE_SCHEMA='SPOT_ACTIVE_EXECUTION_218_RESOURCE_BASELINE_V1'
BASELINE=C/'FORMAL_RESOURCE_BASELINE.json.gz'
BASELINE_TOOL=C/'FORMAL_RESOURCE_BASELINE_TOOL_RETURN.json'
BASELINE_STATUS='PASS_FROZEN_203_ROOT_BASELINE'
PLAN=previous.C/'PLAN.json.gz'
PLAN_SHA='6eef787e2be0efc1eaf8623806298d10aefb1c90cd5acfd38407d069ef0bbf8a'
HOST=previous.C/'FORMAL_INDEPENDENT_READONLY.json.gz'
HOST_SHA='f13f21ef4fb69c85e113bfd05d267580b22c1f3520da6e9adda009a500f43e68'
HOST_TOOL=previous.C/'FORMAL_INDEPENDENT_READONLY_TOOL_RETURN.json'
HOST_TOOL_SHA='55b48550827cdb6a654654a9cf056946c29482342d8f12e566a66dd296b0b6a4'
FINAL=previous.C/'FINAL_FORMAL_READONLY.json.gz'
FINAL_SHA='cb87c4bd7aaa7470cafd7136d57d6c66252958714ae79ecedf8ff806bc114e67'
RETENTION=previous.BACKUP/'FORMAL_CLOSEOUT_RETENTION.json.gz'
RETENTION_SHA='7dc6f14c3e5aeb37cc8cbd0be535811f5fe5caf0d76e4b9a2ea851128ad52a77'
DOC=ROOT/'INPUTS_AND_RESULTS.md'
DOC_BASE_BYTES=523246
DOC_BASE_SHA='0c272a356a6aa8ad1072f87669c404852d95e7f24e807569f992926d65581623'
FIELDS=previous.FIELDS
owned_open_unlinked=previous.previous.execution.owned_open_unlinked
owner_clock=previous.previous.owner_clock
validate_budget=previous.previous.validate_budget


def closed_terminal(tool):
    end=legacy.terminal(tool)
    need(exact(end,legacy.frozen.old.decode(tool['calls'][-1]['output'].strip().encode())),
         'one complete actual terminal JSON required')
    return end


def frozen_basis(check=lambda:None):
    plan,pp=read(PLAN,check);host,hp=read(HOST,check);tool,tp=read(HOST_TOOL,check)
    final,fp=read(FINAL,check);retention,rp=read(RETENTION,check)
    need([p['sha256'] for p in (pp,hp,tp,fp,rp)]==
         [PLAN_SHA,HOST_SHA,HOST_TOOL_SHA,FINAL_SHA,RETENTION_SHA],'exact formal active PLAN and retained Host anchors')
    formal.validate_shape(plan)
    need(plan['kind']=='READONLY_HOST' and exact(plan['proposed_caps'],REFERENCE_CAPS) and
         plan['future_output']==str(OUT),'original formal scope and unused output reserve')
    auth,ap=read(previous.C/'RESOURCE_AUTHORIZATION.json.gz',check)
    need(exact(ap,plan['authorization_pin']) and auth['schema']==formal.AUTH_SCHEMA and
         auth['scope']==str(previous.C) and exact(auth['approved_caps'],REFERENCE_CAPS) and
         exact(auth['unchanged_limits'],previous.LIMITS) and auth['transport_authorized'] is False,
         'old quota authorizes only its formal read-only scope')
    end=closed_terminal(tool)
    need(host['status']==end['status']=='PASS_READONLY_HOST_ADMISSION' and
         exact(host['plan_pin'],pp) and exact(end['plan_pin'],pp) and exact(end['report_pin'],hp) and
         host['authorization_checked'] is True and host['read_only_host_admitted'] is True,
         'independent formal Host and actual closed terminal')
    for value in (host,end):
        need(value['transport_started'] is False and value['execution_admitted'] is False,'no inherited execution authority')
        legacy.validate_budget(value['budget'])
    legacy.terminal_covers_report(host['budget'],end['budget'])
    need(final['schema']=='SPOT_ACTIVE_PLAN_FINAL_FORMAL_READONLY_V1' and
         final['status']=='PASS_FORMAL_READONLY_AND_BACKUP' and final['formal_plan_published'] is True and
         exact(final['plan_result']['plan_pin'],pp) and final['resource_authorization_present'] is True and
         final['execution_plan_published'] is False and all(final[k] is False for k in
         ('execution_admitted','transport_started','initialization_started','compiler_started')),'retained formal closeout')
    need(retention['status']=='PASS_ALL_ARCHIVED_BYTES_RESTORED_READONLY' and
         retention['restore']['all_original_bytes_verified'] is True and
         exact(retention['approved_caps'],REFERENCE_CAPS),'complete old raw backup retained')
    verify(retention['archive_pin'],check)
    doc=retention['doc_pin']
    need(doc['path']==str(DOC) and doc['size_bytes']==DOC_BASE_BYTES and doc['sha256']==DOC_BASE_SHA,
         'exact retained document revision')
    sources=plan['evidence']['source_pins'];saved=final['plan_result']['resource_report']
    inherited,_=previous.frozen_basis(check);previous.validate_sources(sources,inherited['source_pins'])
    need(len(sources)==218 and exact(saved['source_pins'],sources) and
         digest(sources)==saved['source_closure_sha256'] and
         exact(saved['root_paths'],host['resource_report']['root_paths']) and
         all(saved['execution_forecast']['gates'].values()),'218-source and 203-root formal baseline')
    for name,p in sources.items():need(name==p['path'],'frozen source path');verify(p,check)
    evidence=plan['evidence']
    for p in (*evidence['original_input_pins'].values(),*evidence['runtime_pins'].values(),
              evidence['deck_pin'],evidence['baseline_log_pin']):verify(p,check)
    roots(saved['root_paths'])
    return dict(plan=plan,host=host,final=final,sources=sources,source_pins=sources,
        root_paths=saved['root_paths'],reference_values=saved['execution_forecast']['values'],doc_pin=doc,
        evidence_pins=dict(readonly_plan=pp,readonly_host=hp,readonly_host_tool=tp,readonly_closeout=fp,
            resource_authorization=ap,prior_retention=rp,prior_archive=retention['archive_pin']))


def roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==203 and
         str(OUT) in inherited and str(previous.C) in inherited and str(previous.BACKUP) in inherited,
         'all 203 old roots including reserved output')
    result=[*inherited,str(C),str(BACKUP)]
    need(len(set(result))==205,'two disjoint new roots');parts=[]
    for name in result:
        need(type(name) is str,'literal root');p=Path(name)
        need(p.is_absolute() and str(p)==name and '..' not in p.parts and not name.startswith('//'),'canonical root')
        parts.append(p.parts)
    parts.sort();need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'nested roots refused')
    return result


def validate_sources(sources,inherited):
    added={str(ROOT/n) for n in NEW_SOURCE_NAMES}
    need(type(inherited) is dict and len(inherited)==218 and len(added)==8 and not added.intersection(inherited),
         '218 frozen plus eight independent sources')
    need(type(sources) is dict and set(sources)==set(inherited)|added and
         all(exact(sources[n],p) for n,p in inherited.items()) and all(n==p.get('path') for n,p in sources.items()),
         'exact explicit 226-source union')
    size=sum(integer(sources[n]['size_bytes'],n) for n in added)
    need(size<EXTERNAL_SOURCE_BOUND,'complete eight-source implementation bound');return size


def required_sources(extra_sources=()):
    expected={ROOT/n for n in NEW_SOURCE_NAMES};requested={Path(p) for p in extra_sources}
    need(requested<=expected,'new source may not silently extend frozen closure')
    return sorted(expected)


def current_sources(check=lambda:None):
    basis=frozen_basis(check);sources=dict(basis['sources'])
    for p in required_sources():sources[str(p)]=pin(p,check)
    validate_sources(sources,basis['sources'])
    previous.previous.execution.validate_dynamic_sources(sources)
    return sources


def document_accounting(check=lambda:None):
    value,rp=read(RETENTION,check);need(rp['sha256']==RETENTION_SHA,'fixed archived document baseline')
    old=value['doc_pin'];current=pin(DOC,check)
    need(old['path']==str(DOC) and old['size_bytes']==DOC_BASE_BYTES and old['sha256']==DOC_BASE_SHA and
         current['size_bytes']>=DOC_BASE_BYTES,'old document allocation cannot shrink')
    return dict(baseline_pin=old,current_pin=current,growth_bytes=current['size_bytes']-DOC_BASE_BYTES,
        old_revision_retained_in_pinned_archive=True,charged_in_external_implementation_envelope=True)


def control_inventory(check=lambda:None):return previous.inventory(C,CONTROL_BOUND,check)
def backup_inventory(check=lambda:None):return previous.inventory(BACKUP,BACKUP_BOUND,check)
def output_inventory(check=lambda:None):return previous.inventory(OUT,OUTPUT_BOUND,check)


def tree_bytes(path):
    path=previous.previous.old.previous.safe(path)
    if not os.path.lexists(path):return 0
    need(path.is_dir(),'ordinary directory');total=0
    for p in path.rglob('*'):
        st=p.lstat();need(not stat.S_ISLNK(st.st_mode),'linked evidence refused')
        if stat.S_ISDIR(st.st_mode):continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'ordinary single-link evidence');total+=st.st_size
    return total


def output_phase(phase):
    need(phase in PHASES,'known output phase');previous.previous.old.previous.safe(OUT)
    need(not os.path.lexists(OUT) if phase=='before-output' else OUT.is_dir(),'exact output existence phase')


def validate_stage(inventory,basis,check=lambda:None):
    evidence=basis['plan']['evidence']
    expected={str(CONTEXT/Path(p['path']).name):p for p in evidence['original_input_pins'].values()}
    need(len(expected)==10,'ten distinct saved inputs');expected[str(CONTEXT/'axial.deck')]=evidence['deck_pin']
    need(set(inventory)==set(expected) and len(expected)==11 and
         {str(p) for p in OUT.iterdir()}=={str(CONTEXT)} and CONTEXT.is_dir() and
         {str(p) for p in CONTEXT.iterdir()}==set(expected),'only eleven unchanged staged files')
    for n,p in inventory.items():
        check();need((p['size_bytes'],p['sha256'])==(expected[n]['size_bytes'],expected[n]['sha256']),
                     'staged bytes differ from original saved initialization or deck')


def validate_caps(caps):
    need(type(caps) is dict and set(caps)==set(CAPS),'exact cap fields')
    for k,v in caps.items():need(integer(v,k)>=REFERENCE_CAPS[k],'old full cap reservations retained')
    return caps


def exact_caps(fresh_cap_bytes,source_cap_bytes):
    need(type(fresh_cap_bytes) is int and type(source_cap_bytes) is int and
         dict(fresh_bytes=fresh_cap_bytes,source_bytes=source_cap_bytes)==CAPS,'exact proposed execution preparation caps')


def draft_pool_check(additional_bytes=0,check=lambda:None,*,unlinked_bytes=None):
    integer(additional_bytes,'prospective publication');output_phase('before-output')
    control=control_inventory(check);backup=backup_inventory(check)
    source=sum(pin(ROOT/n,check)['size_bytes'] for n in NEW_SOURCE_NAMES);doc=document_accounting(check)
    implementation=source+doc['growth_bytes'];need(implementation<EXTERNAL_SOURCE_BOUND,'source and doc full envelope')
    if unlinked_bytes is None:unlinked_bytes=owned_open_unlinked([os.getpid()],check)['bytes']
    integer(unlinked_bytes,'own unlinked')
    total=implementation+sum(p['size_bytes'] for p in (*control.values(),*backup.values()))+unlinked_bytes
    need(total+additional_bytes<DRAFT_POOL_BOUND,'complete independent two MiB draft pool')
    final,fp=read(FINAL,check);need(fp['sha256']==FINAL_SHA,'fixed former full resource ledger')
    old=final['plan_result']['resource_report']['execution_forecast']['values'];draft=dict(old)
    for k,delta in zip(FIELDS,(DRAFT_POOL_BOUND,DRAFT_POOL_BOUND,DRAFT_POOL_BOUND,-DRAFT_POOL_BOUND)):
        integer(draft[k],k);draft[k]+=delta
    gates=previous.previous.proposal.gates(draft,REFERENCE_CAPS)
    need(all(gates.values()),'independent draft pool fits former caps')
    return dict(current_bytes=total,pending_bytes=additional_bytes,full_pool_bytes=DRAFT_POOL_BOUND,
        source_bytes=source,document_growth_bytes=doc['growth_bytes'],implementation_bytes=implementation,
        control_bytes=sum(p['size_bytes'] for p in control.values()),backup_bytes=sum(p['size_bytes'] for p in backup.values()),
        open_unlinked_bytes=unlinked_bytes,reference_caps=REFERENCE_CAPS,reference_gates=gates,
        pool_is_subset_of_complete_new_envelopes=True,no_old_reservation_reused=True)


def retained_snapshot(check=lambda:None):
    roles={};identity=previous.previous.old.previous.identity._identity
    for role,path,bound in (('control',previous.C,previous.CONTROL_BOUND),('backup',previous.BACKUP,previous.BACKUP_BOUND)):
        rows=previous.inventory(path,bound,check);st=path.lstat()
        need(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode),'ordinary frozen PLAN role')
        roles[role]=dict(path=str(path),root_identity=list(identity(st)),files=rows)
    return dict(old200=previous.retained_snapshot(check),formal_roles=roles,immutable_root_count=202,
                mutable_reserved_output=str(OUT))


def historical_report(report,basis,check=lambda:None):
    """Pure independent validation of the frozen 218-source accounting formula.

    Document pins are historical data here. Calling the old validator after a
    legitimate document update would incorrectly demand the old current pin.
    """
    need(report['schema']==previous.SCHEMA and report['status']=='MEASURED_PROPOSAL_NOT_AUTHORIZED' and
         exact(report['paths'],previous.PATHS) and exact(report['limits'],previous.LIMITS) and
         exact(report['reference_caps'],previous.REFERENCE_CAPS) and exact(report['proposed_caps'],REFERENCE_CAPS),
         'full former collector schema and scope')
    inherited,anchors=previous.frozen_basis(check);sources=report['source_pins']
    size=previous.validate_sources(sources,inherited['source_pins'])
    need(exact(sources,basis['sources']) and digest(sources)==report['source_closure_sha256'] and
         exact(report['inherited_source_pins'],inherited['source_pins']) and exact(report['anchors'],anchors),
         'exact original 218 source closure')
    baseline,bp,tp=previous.load_baseline(check);base=report['retained_resources']
    need(exact(base['baseline_pin'],bp) and exact(base['baseline_tool_pin'],tp) and
         exact(base['root_paths'],baseline['root_paths']) and exact(base['root_snapshot'],baseline['snapshot']) and
         exact(base['source_pins'],sources),'original complete 200-root boundary')
    old=baseline['clean_report']['inherited_resource_audit'];expected=dict(baseline['clean_report']['forecast'])
    for k in ('current_free_bytes','current_open_unlinked_bytes','baseline_free_bytes','baseline_open_unlinked_bytes'):integer(base[k],k)
    expected[FIELDS[0]]+=base['current_open_unlinked_bytes']-old['baseline_open_unlinked_bytes']
    expected[FIELDS[3]]+=base['current_free_bytes']-old['filesystem_free_bytes']
    need(exact(base['values'],expected) and exact(base['baseline_forecast'],baseline['clean_report']['forecast']) and
         base['baseline_free_bytes']==old['filesystem_free_bytes'] and
         base['baseline_open_unlinked_bytes']==old['baseline_open_unlinked_bytes'] and
         exact(report['root_paths'],previous.roots(base['root_paths'])) and
         exact(report['root_paths'],basis['root_paths']) and exact(report['inherited_root_paths'],base['root_paths']),
         'conserved original 203-root arithmetic')
    usage={}
    for role,path in (('control',previous.C),('backup',previous.BACKUP),('output',OUT)):
        rows=report[role+'_inventory']
        need(type(rows) is dict and all(n==p['path'] and Path(n).is_relative_to(path) for n,p in rows.items()),'old inventory scope')
        usage[role+'_bytes']=sum(integer(p['size_bytes'],'old size') for p in rows.values())
    need(exact(usage,report['usage']) and report['output_inventory']=={},'old output was unused')
    doc=report['document_accounting']
    retained_doc,rp=read(previous.previous.BACKUP/'RETENTION.json.gz',check)
    need(rp['sha256']==previous.RETENTION_SHA and exact(doc['baseline_pin'],retained_doc['doc_pin']) and
         exact(doc['current_pin'],basis['doc_pin']) and doc['growth_bytes']==DOC_BASE_BYTES-previous.DOC_BASE_BYTES and
         doc['old_revision_retained_in_pinned_archive'] is True and
         doc['charged_in_external_implementation_envelope'] is True,'old document charged once in former envelope')
    for key,future in (('prepared_forecast',False),('execution_forecast',True)):
        expected=previous.forecast(base,usage,size+doc['growth_bytes'],proposed_caps=REFERENCE_CAPS,include_future_output=future)
        need(exact(report[key],expected) and all(expected['gates'].values()),'original complete forecast:'+key)
    for k in ('all_existing_reserves_retained','dynamic_source_inventory_not_hidden','read_only'):need(report[k] is True,'old qualification')
    for k in ('proposed_caps_authorized','execution_admitted','transport_authorized','transport_started','initialization_started'):
        need(report[k] is False,'old accounting grants no execution')
    need(type(report['native_children_started']) is int and report['native_children_started']==0,'childless original collector')
    validate_budget(report['budget']);return report


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('transport_started') is False,'frozen clean 203-root baseline')
    basis=frozen_basis(check)
    need(exact(value['source_pins'],basis['sources']) and exact(value['root_paths'],basis['root_paths']) and
         exact(value['evidence_pins'],basis['evidence_pins']),'baseline immutable formal identities')
    report=historical_report(value['clean_report'],basis,check)
    need(previous.previous.finite(value['owner_started']) and value['owner_started']>=0 and
         value['owner_started']==report['owner_started'] and value['clean_report_sha256']==digest(report) and
         exact(value['snapshot']['old200'],report['retained_resources']['root_snapshot']) and
         value['snapshot']['immutable_root_count']==202 and value['snapshot']['mutable_reserved_output']==str(OUT),
         'all immutable root snapshots and explicit output exception')
    for role in ('control','backup'):
        need(exact(value['snapshot']['formal_roles'][role]['files'],report[role+'_inventory']),
             'newly frozen formal role inventory')
    captured=value['capture_source_pins'];need(type(captured) is dict and
         set(captured)=={str(ROOT/n) for n in NEW_SOURCE_NAMES},'eight captured sources')
    for n,p in captured.items():need(n==p['path'],'captured source path');verify(p,check)
    need(exact(value['environment'],previous.previous.environment()),'baseline Host unchanged')
    validate_budget(value['budget']);return value


def capture_baseline(clean_report,check=lambda:None,*,owner_started):
    """After old collect in its clean interpreter, before document or output changes."""
    owner_clock(owner_started);check();output_phase('before-output')
    basis=frozen_basis(check)
    previous.validate_report(clean_report,source_pins=basis['sources'])
    need(clean_report['owner_started']==owner_started and not os.path.lexists(BASELINE),'same-owner exclusive clean capture')
    historical_report(clean_report,basis,check)
    sources=current_sources(check);snapshot=retained_snapshot(check)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report=clean_report,
        clean_report_sha256=digest(clean_report),source_pins=basis['sources'],root_paths=basis['root_paths'],
        evidence_pins=basis['evidence_pins'],snapshot=snapshot,environment=previous.previous.environment(),
        owner_started=owner_started,capture_source_pins={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},
        transport_started=False,budget=previous.previous.Budget(owner_started).facts())
    validate_baseline(value,check);need(exact(snapshot,retained_snapshot(check)),'capture root boundary changed')
    for p in sources.values():verify(p,check)
    previous.previous.execution.validate_dynamic_sources(sources)
    raw=previous.previous.gzip.compress(previous.previous.raw_json(value),mtime=0)
    draft_pool_check(len(raw),check);need(tree_bytes(C)+len(raw)<NORMAL_CONTROL_LIMIT_BYTES,'capture leaves closing slot')
    C.mkdir(exist_ok=True);check()
    with os.fdopen(os.open(BASELINE,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    p=pin(BASELINE,check);need(exact(read(BASELINE,check)[0],value),'capture byte readback');return p,value


def load_baseline(check=lambda:None):
    value,bp=read(BASELINE,check);validate_baseline(value,check)
    tool,tp=read(BASELINE_TOOL,check);end=closed_terminal(tool)
    need(end.get('status')==BASELINE_STATUS and exact(end.get('report_pin'),bp) and
         type(end.get('owner_started')) in (int,float) and end['owner_started']==value['owner_started'],
         'actual same-owner baseline publication')
    validate_budget(end['budget']);legacy.terminal_covers_report(value['budget'],end['budget'])
    return value,bp,tp


def retained_ledger(sources,output_bytes,check=lambda:None):
    value,bp,tp=load_baseline(check);validate_sources(sources,value['source_pins'])
    need(all(exact(sources[n],p) for n,p in value['capture_source_pins'].items()),'captured eight-source identity')
    snapshot=retained_snapshot(check);need(exact(snapshot,value['snapshot']),'202 retained roots changed')
    report=value['clean_report'];free=shutil.disk_usage(ROOT).free
    fd=owned_open_unlinked([os.getpid()],check);integer(fd['bytes'],'complete FD bytes')
    old=report['retained_resources'];values=dict(report['execution_forecast']['values'])
    values[FIELDS[0]]+=fd['bytes']-old['current_open_unlinked_bytes']
    values[FIELDS[3]]+=free-old['current_free_bytes']+output_bytes
    return dict(root_paths=value['root_paths'],source_pins=sources,baseline_pin=bp,baseline_tool_pin=tp,
        root_snapshot=snapshot,values=values,baseline_forecast=report['execution_forecast'],
        filesystem_free_bytes=free,baseline_free_bytes=old['current_free_bytes'],
        current_open_unlinked_bytes=fd['bytes'],baseline_open_unlinked_bytes=old['current_open_unlinked_bytes'],
        formal_output_actual_bytes=output_bytes,all_existing_reserves_retained=True,
        old_build_slots_reused=False,old_output_reserves_reused=False)


def gates_for(values,phase,*,fresh_cap_bytes=CAPS['fresh_bytes'],source_cap_bytes=CAPS['source_bytes']):
    caps=validate_caps(dict(fresh_bytes=fresh_cap_bytes,source_bytes=source_cap_bytes));need(phase in PHASES,'known phase')
    gates=previous.previous.proposal.gates(values,caps)
    output,control,backup=(values[n] for n in ('future_output_bytes','admission_control_current_bytes','backup_current_bytes'))
    gates.update(output=type(output) is int and 0<=output<OUTPUT_BOUND and
        (output==0 if phase=='before-output' else True) and values['retained_old_output_gate_passed'] is True,
        control=type(control) is int and 0<=control<CONTROL_BOUND and type(backup) is int and 0<=backup<BACKUP_BOUND and
        values['retained_old_control_gate_passed'] is True)
    return gates


def forecast(base,*,control_bytes,backup_bytes,output_bytes,implementation_bytes,phase,proposed_caps=None):
    roots(base['root_paths']);need(phase in PHASES,'known phase')
    caps=validate_caps(dict(CAPS if proposed_caps is None else proposed_caps))
    for k,v in dict(control=control_bytes,backup=backup_bytes,output=output_bytes,implementation=implementation_bytes).items():integer(v,k)
    need(control_bytes<CONTROL_BOUND and backup_bytes<BACKUP_BOUND and output_bytes<OUTPUT_BOUND and
         implementation_bytes<EXTERNAL_SOURCE_BOUND and (phase!='before-output' or output_bytes==0),'complete role/source bounds')
    need(base['all_existing_reserves_retained'] is True and base['old_build_slots_reused'] is False and
         base['old_output_reserves_reused'] is False,'every old full reservation retained')
    v=dict(base['values'])
    for k in FIELDS:integer(v[k],k)
    physical=CONTROL_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND
    sr=caps['source_bytes']-REFERENCE_CAPS['source_bytes'];fr=caps['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
    actual=control_bytes+backup_bytes+implementation_bytes
    for k,delta in zip(FIELDS,(physical+sr,physical,physical+sr+fr,-physical-sr-fr+actual)):v[k]+=delta
    need(v[FIELDS[3]]>=0,'free reserve exhausted')
    old=base['baseline_forecast']['gates']
    v.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,backup_current_bytes=backup_bytes,
        new_output_actual_bytes=output_bytes,new_output_full_bytes=OUTPUT_BOUND,new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,new_control_actual_bytes=control_bytes,
        new_control_full_bytes=CONTROL_BOUND,new_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,backup_remaining_bytes=BACKUP_BOUND-backup_bytes,
        retained_old_output_gate_passed=old['output'] is True,retained_old_control_gate_passed=old['control'] is True,
        execution_added_future_output_bytes=0,execution_added_control_reserve_bytes=CONTROL_BOUND,
        execution_added_backup_reserve_bytes=BACKUP_BOUND,execution_added_source_envelope_bytes=EXTERNAL_SOURCE_BOUND,
        execution_implementation_actual_bytes=implementation_bytes,execution_implementation_remaining_bytes=EXTERNAL_SOURCE_BOUND-implementation_bytes,
        execution_additional_source_disk_reserve_bytes=sr,execution_additional_fresh_history_free_reserve_bytes=fr)
    gates=gates_for(v,phase,fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'])
    return dict(values=v,gates=gates,budget_blocks=sorted(k for k,ok in gates.items() if not ok),root_count=205,
        proposed_caps=caps,proposed_caps_authorized=False,implementation_actual_counted_once=True,
        external_implementation_excluded_from_frozen_union=True,all_existing_reserves_retained=True,
        old_control_full_reserve_retained=True,backup_full_reserve_retained=True,old_output_reserves_reused=False,
        old_build_slots_reused=False,additional_future_output_bytes=0,execution_admitted=False,transport_authorized=False)


def policy(caps):
    validate_caps(caps)
    return dict(charged_root_count=205,inherited_root_count=203,immutable_root_count=202,
        fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'],**LIMITS,
        existing_output_reserve_bytes=OUTPUT_BOUND,execution_added_output_reserve_bytes=0,
        execution_added_control_reserve_bytes=CONTROL_BOUND,backup_reserve_bytes=BACKUP_BOUND,
        final_receipt_reserve_bytes=FINAL_RECEIPT_RESERVE_BYTES,separate_implementation_source_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        old_source_envelope_reused=False,all_historical_reservations_retained=True,
        formal_plan_unused_output_reservation_consumed_once=True,dynamic_source_inventory_not_hidden=True,
        frozen_plan_checker_rerun=False,resource_authorization_checked=False,new_transport_authorization_checked=False)


def validate_report(report,*,source_pins=None):
    need(report.get('schema')==SCHEMA and report.get('status')=='MEASURED_NOT_ADMITTED' and
         report.get('phase') in PHASES and exact(report.get('limits'),LIMITS),'complete active execution resource report')
    basis=frozen_basis();sources=report['source_pins'];size=validate_sources(sources,basis['sources'])
    need(exact(report['new_source_pins'],sources) and exact(report['inherited_source_pins'],basis['sources']) and
         digest(sources)==report['source_closure_sha256'] and (source_pins is None or exact(sources,source_pins)) and
         exact(report['evidence_pins'],basis['evidence_pins']),'all current 226 sources and formal anchors')
    baseline,bp,tp=load_baseline();base=report['original_collector'];old=baseline['clean_report']['retained_resources']
    need(exact(base['baseline_pin'],bp) and exact(base['baseline_tool_pin'],tp) and
         exact(base['root_snapshot'],baseline['snapshot']) and exact(base['root_paths'],basis['root_paths']) and
         exact(base['source_pins'],sources) and all(exact(sources[n],p) for n,p in baseline['capture_source_pins'].items()),
         'complete baseline/source/root identities')
    for k in ('filesystem_free_bytes','baseline_free_bytes','current_open_unlinked_bytes','baseline_open_unlinked_bytes','formal_output_actual_bytes'):
        integer(base[k],k)
    v=dict(baseline['clean_report']['execution_forecast']['values'])
    v[FIELDS[0]]+=base['current_open_unlinked_bytes']-old['current_open_unlinked_bytes']
    v[FIELDS[3]]+=base['filesystem_free_bytes']-old['current_free_bytes']+base['formal_output_actual_bytes']
    need(exact(v,base['values']) and exact(base['baseline_forecast'],baseline['clean_report']['execution_forecast']) and
         base['baseline_free_bytes']==old['current_free_bytes'] and base['baseline_open_unlinked_bytes']==old['current_open_unlinked_bytes'],
         'complete preserved ledger arithmetic')
    usage={}
    for role,path in (('control',C),('backup',BACKUP),('output',OUT)):
        rows=report[role+'_inventory'];need(type(rows) is dict and
            all(n==p['path'] and Path(n).is_relative_to(path) for n,p in rows.items()),'current role inventory scope')
        usage[role+'_bytes']=sum(integer(p['size_bytes'],'payload size') for p in rows.values())
    need(usage['output_bytes']==base['formal_output_actual_bytes'],'existing output consumed once')
    document=document_accounting();need(exact(report['document_accounting'],document),'current document identity and delta')
    expected=forecast(base,**usage,implementation_bytes=size+document['growth_bytes'],phase=report['phase'],proposed_caps=report['proposed_caps'])
    need(exact(report['forecast'],expected) and all(exact(report[k],expected[k]) for k in ('values','gates','budget_blocks')) and
         exact(report['root_paths'],roots(base['root_paths'])) and exact(report['policy'],policy(report['proposed_caps'])) and
         exact(report['reference_caps'],REFERENCE_CAPS),'complete report accounting and policy')
    need(report['filesystem_free_bytes']==base['filesystem_free_bytes'] and
         report['baseline_open_unlinked_bytes']==base['current_open_unlinked_bytes'],'live boundary FD/free identity')
    need(report['read_only'] is True and report['implementation_source_inventory_complete'] is True and
         report['pending_expected_source_paths']==[] and all(report[k] is False for k in
         ('proposed_caps_authorized','execution_admitted','transport_authorized','native_started')),'accounting grants no execution')
    validate_budget(report['budget']);return report


def collect_evidence(check=lambda:None,*,owner_started,extra_sources=(),phase='staged-inputs',
                     fresh_cap_bytes=CAPS['fresh_bytes'],source_cap_bytes=CAPS['source_bytes']):
    exact_caps(fresh_cap_bytes,source_cap_bytes);owner_clock(owner_started);check();output_phase(phase)
    required_sources(extra_sources);basis=frozen_basis(check);sources=current_sources(check)
    size=validate_sources(sources,basis['sources']);document=document_accounting(check)
    control,backup,output=control_inventory(check),backup_inventory(check),output_inventory(check)
    if phase=='staged-inputs':validate_stage(output,basis,check)
    usage=dict(control_bytes=sum(p['size_bytes'] for p in control.values()),backup_bytes=sum(p['size_bytes'] for p in backup.values()),
               output_bytes=sum(p['size_bytes'] for p in output.values()))
    base=retained_ledger(sources,usage['output_bytes'],check)
    forecasted=forecast(base,**usage,implementation_bytes=size+document['growth_bytes'],phase=phase)
    for p in (*sources.values(),*basis['evidence_pins'].values()):verify(p,check)
    need(exact(control,control_inventory(check)) and exact(backup,backup_inventory(check)) and exact(output,output_inventory(check)),
         'current role boundary changed')
    if phase=='staged-inputs':validate_stage(output,basis,check)
    output_phase(phase);previous.previous.execution.validate_dynamic_sources(sources);owner_clock(owner_started);check()
    report=dict(schema=SCHEMA,status='MEASURED_NOT_ADMITTED',phase=phase,limits=dict(LIMITS),policy=policy(CAPS),
        proposed_caps=dict(CAPS),proposed_caps_authorized=False,reference_caps=dict(REFERENCE_CAPS),
        root_paths=roots(base['root_paths']),source_pins=sources,new_source_pins=sources,inherited_source_pins=basis['sources'],
        source_closure_sha256=digest(sources),evidence_pins=basis['evidence_pins'],original_collector=base,
        control_inventory=control,backup_inventory=backup,output_inventory=output,document_accounting=document,
        forecast=forecasted,values=forecasted['values'],gates=forecasted['gates'],budget_blocks=forecasted['budget_blocks'],
        implementation_source_inventory_complete=True,pending_expected_source_paths=[],read_only=True,
        filesystem_free_bytes=base['filesystem_free_bytes'],baseline_open_unlinked_bytes=base['current_open_unlinked_bytes'],
        open_unlinked_scope='collector_process_only_at_full_boundary',owner_started=owner_started,
        execution_admitted=False,transport_authorized=False,native_started=False,
        budget=previous.previous.Budget(owner_started).facts())
    return validate_report(report,source_pins=sources)


def light_usage(full_report,*,output_bytes,control_bytes,filesystem_free_bytes,open_unlinked_bytes,log_bytes,backup_bytes=None):
    need(full_report.get('schema')==SCHEMA,'full active resource boundary')
    if backup_bytes is None:backup_bytes=tree_bytes(BACKUP)
    for k,v in dict(output=output_bytes,control=control_bytes,backup=backup_bytes,free=filesystem_free_bytes,
                    unlinked=open_unlinked_bytes,log=log_bytes).items():integer(v,k)
    old=full_report['values'];v=dict(old)
    og=output_bytes-old['future_output_bytes'];cg=control_bytes-old['admission_control_current_bytes'];bg=backup_bytes-old['backup_current_bytes']
    v.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,backup_current_bytes=backup_bytes,
        backup_remaining_bytes=BACKUP_BOUND-backup_bytes,new_output_actual_bytes=output_bytes,new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,new_control_actual_bytes=control_bytes,
        new_control_remaining_bytes=CONTROL_BOUND-control_bytes,admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        projected_fresh_bytes=old[FIELDS[0]]+open_unlinked_bytes-full_report['baseline_open_unlinked_bytes'],
        projected_free_after_reserves_bytes=old[FIELDS[3]]+filesystem_free_bytes-full_report['filesystem_free_bytes']+og+cg+bg)
    gates=gates_for(v,'output-present');gates['log']=log_bytes<LOG_BOUND
    return dict(mode='LIVE_OWN_OUTPUT_CONTROL_BACKUP_FD_AND_FREE_ONLY',values=v,gates=gates,
        open_unlinked_bytes=open_unlinked_bytes,log_bytes=log_bytes,backup_bytes=backup_bytes,
        output_growth_since_full_bytes=og,control_growth_since_full_bytes=cg,backup_growth_since_full_bytes=bg,
        historical_roots_rescanned=False,source_pins_checked_here=False,execution_admitted=False)
