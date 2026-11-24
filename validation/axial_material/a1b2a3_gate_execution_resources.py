"""Conserved 215-root gate execution-preparation ledger; no process entry lives here.

A clean 253-source audit is captured before importing the eight new files.
Thereafter all 212 immutable roots are rescanned and the one already-reserved
output root follows an explicit staging phase. The old collector is never
patched, hidden, or re-entered with a 261-source dynamic closure.
"""
from __future__ import annotations
import os
from pathlib import Path
import resource
import shutil
import stat
import time
import a1b2a3_gate_plan_resources as previous
import a1b2a3_gate_plan as formal

build=previous.build
ROOT,FOLDER=previous.ROOT,previous.ROOT/'validation/axial_material'
need,exact,pin,read,verify=previous.need,previous.exact,previous.pin,previous.read,previous.verify
integer,digest=previous.integer,previous.digest
legacy=previous.legacy
MIB=2**20
C=CONTROL=EXECUTION=ROOT/'validation/artifacts/a1b2a3-gate-execution-20261101-01'
BACKUP=BACKUP_ROOT=ROOT/'validation/artifacts/a1b2a3-gate-execution-backup-20261101-01'
OUT,CONTEXT=previous.OUT,previous.OUT/'context'
CAPS=dict(fresh_bytes=8204058624,source_bytes=457179136)
REFERENCE_CAPS=dict(previous.CAPS)
CONTROL_BOUND,BACKUP_BOUND,EXTERNAL_SOURCE_BOUND=3*MIB,2*MIB,MIB//2
OUTPUT_BOUND,LOG_BOUND=128*MIB,32*MIB
DRAFT_POOL_BOUND=CONTROL_BOUND+BACKUP_BOUND+EXTERNAL_SOURCE_BOUND
FINAL_RECEIPT_RESERVE_BYTES=MIB//2
NORMAL_CONTROL_LIMIT_BYTES=CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS=dict(previous.LIMITS,control_bytes=CONTROL_BOUND)
PATHS=dict(control=str(C),backup=str(BACKUP))
PHASES=('before-output','staged-inputs','output-present')
EXPECTED_NAMES=tuple(prefix+suffix+'.py' for prefix in
    ('a1b2a3_gate_execution','test_a1b2a3_gate_execution')
    for suffix in ('','_fd','_resources','_analysis'))
NEW_SOURCE_NAMES=tuple('validation/axial_material/'+name for name in EXPECTED_NAMES)
SCHEMA='A1B2A3_GATE_EXECUTION_RESOURCE_AUDIT_V1'
BASELINE_SCHEMA='SPOT_GATE_EXECUTION_253_RESOURCE_BASELINE_V1'
BASELINE=C/'FORMAL_RESOURCE_BASELINE.json.gz'
BASELINE_TOOL=C/'FORMAL_RESOURCE_BASELINE_TOOL_RETURN.json'
BASELINE_STATUS='PASS_FROZEN_213_ROOT_BASELINE'
PLAN=previous.C/'PLAN.json.gz'
PLAN_SHA='a892cf30bc4ae42374dbc1d77d7b8bb59da97b4ce7bcddfad0123ad72c35c78b'
HOST=previous.C/'NEXT_EXECUTION_INDEPENDENT_READONLY.json.gz'
HOST_SHA='aa649163135f00a32092aa814a3c841af7a7e1ba7e3c2142fbe791126e0ebd96'
HOST_TOOL=previous.C/'NEXT_EXECUTION_INDEPENDENT_READONLY_TOOL_RETURN.json'
PROPOSAL=previous.C/'NEXT_EXECUTION_PROPOSAL.json.gz'
PROPOSAL_SHA='4ec5b8f2ee4050f31f3a7c66d98d18c276eafc05747ab61e0b993268410bbb3b'
RETENTION=previous.BACKUP/'NEXT_EXECUTION_RETENTION.json.gz'
RETENTION_SHA='ad9813e68d5577d3d1b22411c8518af71b5855b711f156921afa43dfcf2b850e'
DOC=ROOT/'INPUTS_AND_RESULTS.md'
DOC_BASE_BYTES=593142
DOC_BASE_SHA='2979740fd5aeb32e805d9a5d82bd4ea3e0eef4756b03226879a7613f1725625a'
SOURCE_SHA='807d7e067490a314c26ff3020c4d1fae9fc983d9d495b29a05f0d42ec173d7fd'
CLEAN_REPORT=C/'INHERITED_213_RESOURCES.json.gz'
CLEAN_TOOL=C/'INHERITED_213_RESOURCES_TOOL_RETURN.json'
CLEAN_STATUS='PASS_CLEAN_213_GATE_PLAN_RESOURCES'
CLEAN_SHA='1aa1f6cdab539210fcf7cce36c772c40168002d8da4ad066b599189a010dd9a2'
CLEAN_TOOL_SHA='1913d088d0206d9d1ea1e9c76e399e3a66b9b16e47abf691e9e718a60f8618bc'
FIELDS=previous.FIELDS
owned_open_unlinked=build.execution.owned_open_unlinked
owner_clock=build.owner_clock
validate_budget=build.validate_budget


def closed_terminal(tool):
    end=legacy.terminal(tool)
    need(exact(end,legacy.frozen.old.decode(tool['calls'][-1]['output'].strip().encode())),
         'one complete actual terminal JSON required')
    return end


def frozen_basis(check=lambda:None):
    plan,pp=read(PLAN,check);host,hp=read(HOST,check);tool,tp=read(HOST_TOOL,check)
    proposal,dp=read(PROPOSAL,check);retention,rp=read(RETENTION,check)
    need([p['sha256'] for p in (pp,hp,dp,rp)]==[PLAN_SHA,HOST_SHA,PROPOSAL_SHA,RETENTION_SHA],
         'fixed gate PLAN, independently checked proposal and restored archive')
    formal.validate_shape(plan)
    need(plan['kind']=='READONLY_HOST' and exact(plan['proposed_caps'],REFERENCE_CAPS) and
         plan['future_output']==str(OUT),'formal gate read-only scope and reserved output')
    auth,ap=read(previous.C/'RESOURCE_AUTHORIZATION.json.gz',check)
    need(exact(ap,plan['authorization_pin']),'formal authorization identity');formal.validate_authorization(auth)
    end=closed_terminal(tool);oldhost=host['current_plan_result']
    need(host['status']==end['status']=='PASS_NEXT_EXECUTION_DESIGN_INDEPENDENT_READONLY' and
         exact(end['report_pin'],hp) and exact(retention['independent_readonly_pin'],hp) and
         exact(retention['independent_readonly_tool_pin'],tp) and exact(host['proposal_pin'],dp) and
         exact(oldhost['plan_pin'],pp) and oldhost['status']=='PASS_READONLY_HOST_ADMISSION' and
         oldhost['authorization_checked'] is True and oldhost['read_only_host_admitted'] is True,
         'actual independent gate PLAN qualification')
    need(all(exact(oldhost.get(k),v) for k,v in formal.QUALIFICATION.items()),'all original read-only qualifications retained')
    for value in (host,end,oldhost):
        need(value['transport_started'] is False,'no inherited transport authority')
        legacy.validate_budget(value['budget'])
    legacy.terminal_covers_report(host['budget'],end['budget'])
    need(retention['status']=='PASS_ALL_NEXT_EXECUTION_DESIGN_BYTES_RESTORED' and
         retention['all_original_bytes_verified'] is True and exact(retention['proposal_pin'],dp),
         'complete original proposal backup')
    doc=retention['current_document_pin']
    need(doc['path']==str(DOC) and doc['size_bytes']==DOC_BASE_BYTES and doc['sha256']==DOC_BASE_SHA and
         exact(doc,host['current_document_pin']),'fixed current archived document baseline')
    previous.previous.archive_document(retention['archive_pin'],doc,check)
    sources=plan['evidence']['source_pins'];saved=oldhost['resource_report']
    need(len(sources)==253 and digest(sources)==SOURCE_SHA and exact(saved['source_pins'],sources) and
         saved['source_closure_sha256']==SOURCE_SHA and all(saved['execution_forecast']['gates'].values()),
         'complete frozen253 source and formal resource boundary')
    for name,row in sources.items():need(name==row['path'],'frozen source path');verify(row,check)
    for row in (*plan['evidence']['original_input_pins'].values(),*plan['evidence']['runtime_pins'].values(),
                plan['evidence']['deck_pin'],plan['evidence']['baseline_log_pin']):verify(row,check)
    roots(saved['root_paths'])
    anchors=dict(readonly_plan=pp,readonly_host=hp,readonly_host_tool=tp,readonly_proposal=dp,
                 resource_authorization=ap,prior_retention=rp,prior_archive=retention['archive_pin'])
    basis=dict(plan=plan,host=host,proposal=proposal,sources=sources,source_pins=sources,
        original_source_pins=sources,root_paths=saved['root_paths'],
        reference_values=saved['execution_forecast']['values'],doc_pin=doc,evidence_pins=anchors)
    clean,cp,actual,at=clean_evidence(check)
    validate_clean_audit(clean,cp,actual,basis,check)
    anchors.update(clean_formal_resources=cp,clean_formal_tool=at)
    return basis,anchors


def roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==213 and
         str(OUT) in inherited and str(previous.C) in inherited and str(previous.BACKUP) in inherited,
         'all 213 old roots including reserved output')
    result=[*inherited,str(C),str(BACKUP)]
    need(len(set(result))==215,'two disjoint new roots');parts=[]
    for name in result:
        need(type(name) is str,'literal root');p=Path(name)
        need(p.is_absolute() and str(p)==name and '..' not in p.parts and not name.startswith('//'),'canonical root')
        parts.append(p.parts)
    parts.sort();need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'nested roots refused')
    return result


def validate_sources(sources,inherited):
    added={str(ROOT/n) for n in NEW_SOURCE_NAMES}
    need(type(inherited) is dict and len(inherited)==253 and digest(inherited)==SOURCE_SHA and len(added)==8 and not added.intersection(inherited),
         '253 frozen plus eight independent sources')
    need(type(sources) is dict and set(sources)==set(inherited)|added and
         all(exact(sources[n],p) for n,p in inherited.items()) and all(n==p.get('path') for n,p in sources.items()),
         'exact explicit 261-source union')
    size=sum(integer(sources[n]['size_bytes'],n) for n in added)
    need(size<EXTERNAL_SOURCE_BOUND and all(Path(n).suffix=='.py' for n in added),
         'complete eight-Python-source implementation bound');return size


def required_sources(extra_sources=()):
    expected={ROOT/n for n in NEW_SOURCE_NAMES};requested={Path(p) for p in extra_sources}
    need(requested<=expected,'new source may not silently extend frozen closure')
    return sorted(expected)


def current_sources(check=lambda:None):
    basis,_=frozen_basis(check);sources=dict(basis['sources'])
    for p in required_sources():sources[str(p)]=pin(p,check)
    validate_sources(sources,basis['sources'])
    previous.dynamic_sources(sources)
    return sources


def document_accounting(check=lambda:None):
    value,rp=read(RETENTION,check);need(rp['sha256']==RETENTION_SHA,'fixed archived document baseline')
    old=value['current_document_pin'];current=pin(DOC,check)
    need(old['path']==str(DOC) and old['size_bytes']==DOC_BASE_BYTES and old['sha256']==DOC_BASE_SHA and
         current['size_bytes']>=DOC_BASE_BYTES,'old document allocation cannot shrink')
    return dict(baseline_pin=old,current_pin=current,growth_bytes=current['size_bytes']-DOC_BASE_BYTES,
        old_revision_retained_in_pinned_archive=True,charged_in_external_implementation_envelope=True)


def control_inventory(check=lambda:None):return previous.inventory(C,CONTROL_BOUND,check)
def backup_inventory(check=lambda:None):return previous.inventory(BACKUP,BACKUP_BOUND,check)
def output_inventory(check=lambda:None):return previous.inventory(OUT,OUTPUT_BOUND,check)


def tree_bytes(path):
    path=build.historical.old.previous.safe(path)
    if not os.path.lexists(path):return 0
    need(path.is_dir(),'ordinary directory');total=0
    for p in path.rglob('*'):
        st=p.lstat();need(not stat.S_ISLNK(st.st_mode),'linked evidence refused')
        if stat.S_ISDIR(st.st_mode):continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'ordinary single-link evidence');total+=st.st_size
    return total


def output_phase(phase):
    need(phase in PHASES,'known output phase');build.historical.old.previous.safe(OUT)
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
    need(type(caps) is dict and exact(caps,CAPS),'exact approved preparation caps')
    return caps


def exact_caps(fresh_cap_bytes,source_cap_bytes):
    need(type(fresh_cap_bytes) is int and type(source_cap_bytes) is int and
         dict(fresh_bytes=fresh_cap_bytes,source_bytes=source_cap_bytes)==CAPS,'exact proposed execution preparation caps')


def resource_authorization(check=lambda:None):
    auth,ap=read(C/'RESOURCE_AUTHORIZATION.json.gz',check)
    need(type(auth) is dict and set(auth)=={'schema','scope','approved_caps','unchanged_limits',
         'user_statement','transport_authorized'} and auth['schema']=='SPOT_GATE_EXECUTION_RESOURCE_AUTHORIZATION_V1' and
         auth['scope']==str(C) and exact(auth['approved_caps'],CAPS) and exact(auth['unchanged_limits'],LIMITS) and
         auth['transport_authorized'] is False and type(auth['user_statement']) is str and bool(auth['user_statement'].strip()),
         'exact separately authorized preparation resources')
    return ap


def clean_evidence(check=lambda:None):
    report,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    need(rp['sha256']==CLEAN_SHA and tp['sha256']==CLEAN_TOOL_SHA,'fixed actual clean253 audit bytes')
    return report,rp,tool,tp


def _pool_measure(additional_bytes,check,unlinked_bytes):
    integer(additional_bytes,'prospective publication');authorization=resource_authorization(check)
    control=control_inventory(check);backup=backup_inventory(check)
    source=sum(pin(ROOT/n,check)['size_bytes'] for n in NEW_SOURCE_NAMES);doc=document_accounting(check)
    implementation=source+doc['growth_bytes']
    if unlinked_bytes is None:unlinked_bytes=owned_open_unlinked([os.getpid()],check)['bytes']
    integer(unlinked_bytes,'own unlinked')
    cb=sum(p['size_bytes'] for p in control.values());bb=sum(p['size_bytes'] for p in backup.values())
    need(implementation+unlinked_bytes<EXTERNAL_SOURCE_BOUND,'all source, DOC and unknown FD bytes')
    need(cb+additional_bytes+unlinked_bytes<NORMAL_CONTROL_LIMIT_BYTES,'control fixtures/publication leave full final reserve')
    total=implementation+cb+bb+unlinked_bytes
    need(total+additional_bytes<DRAFT_POOL_BOUND,'complete current preparation envelopes')
    return dict(current_bytes=total,pending_bytes=additional_bytes,full_pool_bytes=DRAFT_POOL_BOUND,
        source_bytes=source,document_growth_bytes=doc['growth_bytes'],implementation_bytes=implementation,
        control_bytes=cb,backup_bytes=bb,open_unlinked_bytes=unlinked_bytes,authorization_pin=authorization,
        filesystem_free_bytes=shutil.disk_usage(ROOT).free,output_bytes=tree_bytes(OUT))


def _pool_forecast(measured,origin):
    need(origin['clean_report_pin']['sha256']==CLEAN_SHA and origin['clean_tool_pin']['sha256']==CLEAN_TOOL_SHA,
         'fixed clean accounting origin for live pool')
    values=dict(origin['values']);output=measured['output_bytes'];fd=measured['open_unlinked_bytes']
    values[FIELDS[0]]+=fd-origin['baseline_open_unlinked_bytes']
    values[FIELDS[3]]+=measured['filesystem_free_bytes']-origin['baseline_free_bytes']+output-measured['pending_bytes']
    base=dict(root_paths=origin['root_paths'],values=values,baseline_forecast=origin['baseline_forecast'],current_open_unlinked_bytes=fd,
        all_existing_reserves_retained=True,old_build_slots_reused=False,old_output_reserves_reused=False)
    proposed=forecast(base,control_bytes=measured['control_bytes']+measured['pending_bytes'],backup_bytes=measured['backup_bytes'],
        output_bytes=output,implementation_bytes=measured['implementation_bytes'],
        phase='output-present' if os.path.lexists(OUT) else 'before-output')
    need(all(proposed['gates'].values()),'complete authorized preparation budget')
    return dict(measured,clean_report_pin=origin['clean_report_pin'],clean_tool_pin=origin['clean_tool_pin'],
        proposed_caps=CAPS,forecast=proposed,live_origin=origin,
        pool_is_subset_of_complete_new_envelopes=True,no_old_reservation_reused=True)


def draft_pool_check(additional_bytes=0,check=lambda:None,*,unlinked_bytes=None):
    """Before capture, use the approved full envelopes and the actual clean audit."""
    measured=_pool_measure(additional_bytes,check,unlinked_bytes)
    clean,rp,tool,tp=clean_evidence(check);end=closed_terminal(tool)
    need(end.get('status')==CLEAN_STATUS and exact(end.get('report_pin'),rp) and
         end.get('source_count')==253 and end.get('root_count')==213,'actual clean preparation accounting origin')
    validate_budget(clean['budget']);validate_budget(end['budget']);legacy.terminal_covers_report(clean['budget'],end['budget'])
    old=clean['retained_resources']
    origin=dict(clean_report_pin=rp,clean_tool_pin=tp,root_paths=clean['root_paths'],
        values=clean['execution_forecast']['values'],baseline_forecast=clean['execution_forecast'],
        baseline_free_bytes=old['current_free_bytes'],baseline_open_unlinked_bytes=old['current_open_unlinked_bytes'])
    return _pool_forecast(measured,origin)


def pool_live_check(snapshot,check=lambda:None,*,unlinked_bytes=None):
    """Between two full pool checks, rescan only current owned files and real FD/free."""
    need(snapshot['full_pool_bytes']==DRAFT_POOL_BOUND and exact(snapshot['proposed_caps'],CAPS),
         'same approved complete pool snapshot')
    measured=_pool_measure(0,check,unlinked_bytes)
    need(exact(measured['authorization_pin'],snapshot['authorization_pin']),'resource authority changed during suite')
    return _pool_forecast(measured,snapshot['live_origin'])


def retained_snapshot(check=lambda:None):
    old,bp,tp=previous.load_baseline(check)
    rows={};identity=build.historical.old.previous.identity._identity
    for role,path,bound in (('control',previous.C,previous.CONTROL_BOUND),('backup',previous.BACKUP,previous.BACKUP_BOUND)):
        files=previous.inventory(path,bound,check);info=path.lstat()
        need(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode),'frozen ordinary formal role')
        rows[role]=dict(path=str(path),root_identity=list(identity(info)),files=files)
    return dict(old210=previous.retained_snapshot(old['clean_report'],check),formal_roles=rows,
                immutable_root_count=212,mutable_reserved_output=str(OUT))


def historical_report(report,basis,check=lambda:None):
    """Independently replay the former accounting without its live DOC/import gate."""
    need(report['schema']==previous.SCHEMA and report['status']=='MEASURED_GATE_PLAN_RESOURCES_READONLY' and
         exact(report['paths'],previous.PATHS) and exact(report['limits'],previous.LIMITS) and
         exact(report['reference_caps'],previous.REFERENCE_CAPS) and exact(report['proposed_caps'],REFERENCE_CAPS),
         'original formal resource scope')
    inherited,anchors=previous.frozen_basis(check);sources=report['source_pins']
    size=previous.validate_sources(sources,inherited['source_pins'])
    need(exact(sources,basis['sources']) and report['source_closure_sha256']==digest(sources)==SOURCE_SHA and
         exact(report['inherited_source_pins'],inherited['source_pins']) and exact(report['anchors'],anchors),
         'exact frozen253 source closure')
    baseline,bp,tp=previous.load_baseline(check);base=report['retained_resources'];clean=baseline['clean_report']
    need(exact(base['baseline_pin'],bp) and exact(base['baseline_tool_pin'],tp) and
         exact(base['root_snapshot'],baseline['snapshot']) and exact(base['root_paths'],baseline['root_paths']) and
         exact(base['source_pins'],sources),'complete old210 baseline')
    values={k:clean['forecast'][k] for k in FIELDS}
    values[FIELDS[0]]+=integer(base['current_open_unlinked_bytes'])-clean['current_open_unlinked_bytes']
    values[FIELDS[3]]+=integer(base['current_free_bytes'])-clean['current_free_bytes']
    need(exact(values,base['values']) and base['fd_observation']['bytes']==base['current_open_unlinked_bytes'] and
         exact(report['root_paths'],previous.roots(base['root_paths'])) and exact(report['root_paths'],basis['root_paths']) and
         exact(report['inherited_root_paths'],base['root_paths']),'conserved full213 arithmetic')
    usage={}
    for role,path in (('control',previous.C),('backup',previous.BACKUP),('output',OUT)):
        rows=report[role+'_inventory'];need(all(n==p['path'] and Path(n).is_relative_to(path) for n,p in rows.items()),'old inventory path')
        usage[role+'_bytes']=sum(integer(p['size_bytes']) for p in rows.values())
    need(exact(usage,report['usage']) and report['output_inventory']=={},'prior output genuinely unused')
    doc=report['document_accounting']
    need(exact(doc['current_pin'],basis['doc_pin']) and doc['baseline_size_bytes']==previous.DOC_BASE_BYTES and
         doc['baseline_sha256']==previous.DOC_BASE_SHA and doc['growth_bytes']==DOC_BASE_BYTES-previous.DOC_BASE_BYTES and
         doc['old_revision_retained_in_pinned_archive'] is True and doc['charged_in_external_implementation_envelope'] is True,
         'old document growth remains fully charged')
    for key,future in (('prepared_forecast',False),('execution_forecast',True)):
        expected=previous.forecast(base,usage,size+doc['growth_bytes'],include_future_output=future)
        need(exact(report[key],expected) and all(expected['gates'].values()),'original complete budget:'+key)
    need(all(report[k] is True for k in ('all_existing_reserves_retained','dynamic_source_inventory_not_hidden','read_only')) and
         all(report[k] is False for k in ('proposed_caps_authorized','execution_admitted','transport_authorized','transport_started','initialization_started')) and
         type(report['native_children_started']) is int and report['native_children_started']==0,'childless readonly original report')
    validate_budget(report['budget']);return report


def validate_clean_audit(report,report_pin,tool,basis,check=lambda:None):
    historical_report(report,basis,check)
    end=closed_terminal(tool);observed=report['clean_plan_check'];pp=basis['evidence_pins']['readonly_plan']
    need(end.get('status')==CLEAN_STATUS and exact(end.get('report_pin'),report_pin) and
         exact(report['clean_plan_pin'],pp) and exact(end.get('plan_pin'),pp) and exact(end.get('check'),observed) and
         type(end.get('source_count')) is int and end['source_count']==253 and
         type(end.get('root_count')) is int and end['root_count']==213 and
         observed.get('status')=='PASS_READONLY_HOST_ADMISSION' and exact(observed.get('plan_pin'),pp) and
         observed.get('authorization_checked') is True and observed.get('read_only_host_admitted') is True and
         all(exact(observed.get(k),v) for k,v in formal.QUALIFICATION.items()),
         'actual clean253 formal Host terminal')
    validate_budget(end['budget']);legacy.terminal_covers_report(report['budget'],end['budget'])
    return end


def validate_baseline(value,check=lambda:None):
    need(value.get('schema')==BASELINE_SCHEMA and value.get('status')==BASELINE_STATUS and
         value.get('transport_started') is False,'captured complete213 boundary')
    basis,_=frozen_basis(check)
    need(exact(value['source_pins'],basis['sources']) and exact(value['root_paths'],basis['root_paths']) and
         exact(value['evidence_pins'],basis['evidence_pins']),'baseline formal identities')
    report,rp=read(CLEAN_REPORT,check);tool,tp=read(CLEAN_TOOL,check)
    need(exact(value['clean_report'],report) and exact(value['clean_report_pin'],rp) and
         exact(value['clean_tool_pin'],tp) and value['clean_report_sha256']==digest(report),'actual clean evidence retained')
    validate_clean_audit(report,rp,tool,basis)
    need(exact(value['snapshot']['old210'],report['retained_resources']['root_snapshot']) and
         value['snapshot']['immutable_root_count']==212 and value['snapshot']['mutable_reserved_output']==str(OUT),
         '212 immutable roots and exactly one permitted old output')
    for role in ('control','backup'):
        need(exact(value['snapshot']['formal_roles'][role]['files'],report[role+'_inventory']),'frozen formal role inventory')
    captured=value['capture_source_pins']
    need(type(captured) is dict and set(captured)=={str(ROOT/n) for n in NEW_SOURCE_NAMES},'eight captured sources')
    for n,row in captured.items():need(n==row['path'],'captured source path');verify(row,check)
    need(exact(value['environment'],build.environment()),'same execution Host')
    validate_budget(value['budget']);return value


def publish(path,value,check=lambda:None):
    path=Path(path)
    if not path.is_absolute():path=C/path
    need(path.parent==C and C.is_dir() and not C.is_symlink() and not os.path.lexists(path),'exclusive existing flat scope')
    raw=build.raw_json(value);data=build.gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw
    draft_pool_check(len(data),check)
    temporary=C/('.'+path.name+'.'+str(os.getpid())+'.pending')
    need(not os.path.lexists(temporary),'exclusive atomic publication temporary')
    with os.fdopen(os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    # link() refuses an existing destination; the temporary is retained on failure.
    os.link(temporary,path,follow_symlinks=False);temporary.unlink()
    check();draft_pool_check(0,check);return pin(path,check)


def capture_baseline(clean_report,clean_report_pin,clean_tool,clean_tool_pin,check=lambda:None,*,owner_started):
    owner_clock(owner_started);resource_authorization(check);output_phase('before-output');basis,_=frozen_basis(check)
    need(clean_report_pin['path']==str(CLEAN_REPORT) and clean_tool_pin['path']==str(CLEAN_TOOL), 'fixed clean source paths')
    verify(clean_report_pin,check);verify(clean_tool_pin,check)
    need(exact(read(CLEAN_REPORT,check)[0],clean_report) and exact(read(CLEAN_TOOL,check)[0],clean_tool),'actual stored clean bytes')
    validate_clean_audit(clean_report,clean_report_pin,clean_tool,basis)
    sources=current_sources(check);snapshot=retained_snapshot(check)
    value=dict(schema=BASELINE_SCHEMA,status=BASELINE_STATUS,clean_report=clean_report,clean_report_sha256=digest(clean_report),
        clean_report_pin=clean_report_pin,clean_tool_pin=clean_tool_pin,source_pins=basis['sources'],root_paths=basis['root_paths'],
        evidence_pins=basis['evidence_pins'],snapshot=snapshot,environment=build.environment(),owner_started=owner_started,
        capture_source_pins={str(ROOT/n):sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},transport_started=False,
        budget=build.Budget(owner_started).facts())
    validate_baseline(value,check)
    need(exact(snapshot,retained_snapshot(check)),'capture boundary unchanged')
    for row in sources.values():verify(row,check)
    previous.dynamic_sources(sources)
    return publish(BASELINE,value,check),value


def load_baseline(check=lambda:None):
    value,bp=read(BASELINE,check);validate_baseline(value,check)
    tool,tp=read(BASELINE_TOOL,check);end=closed_terminal(tool)
    need(end.get('status')==BASELINE_STATUS and exact(end.get('report_pin'),bp) and
         type(end.get('owner_started')) in (int,float) and end['owner_started']==value['owner_started'],'actual capture terminal owner')
    validate_budget(end['budget']);legacy.terminal_covers_report(value['budget'],end['budget'])
    return value,bp,tp


def retained_ledger(sources,output_bytes,check=lambda:None):
    value,bp,tp=load_baseline(check);validate_sources(sources,value['source_pins'])
    need(all(exact(sources[n],p) for n,p in value['capture_source_pins'].items()),'captured eight-source identity')
    snapshot=retained_snapshot(check);need(exact(snapshot,value['snapshot']),'212 retained roots changed')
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
    gates=build.proposal.previous.gates(values,caps)
    gates['source']=gates['source'] and integer(values['execution_implementation_actual_bytes'])+integer(values['execution_open_unlinked_bytes'])<EXTERNAL_SOURCE_BOUND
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
    unlinked=integer(base.get('current_open_unlinked_bytes',0),'complete current FD bytes')
    need(control_bytes<CONTROL_BOUND and backup_bytes<BACKUP_BOUND and output_bytes<OUTPUT_BOUND and
         implementation_bytes+unlinked<EXTERNAL_SOURCE_BOUND and (phase!='before-output' or output_bytes==0),'complete role/source bounds')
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
        execution_open_unlinked_bytes=unlinked,
        execution_implementation_actual_bytes=implementation_bytes,execution_implementation_remaining_bytes=EXTERNAL_SOURCE_BOUND-implementation_bytes,
        execution_additional_source_disk_reserve_bytes=sr,execution_additional_fresh_history_free_reserve_bytes=fr)
    gates=gates_for(v,phase,fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'])
    return dict(values=v,gates=gates,budget_blocks=sorted(k for k,ok in gates.items() if not ok),root_count=215,
        proposed_caps=caps,proposed_caps_authorized=False,implementation_actual_counted_once=True,
        external_implementation_excluded_from_frozen_union=True,all_existing_reserves_retained=True,
        old_control_full_reserve_retained=True,backup_full_reserve_retained=True,old_output_reserves_reused=False,
        old_build_slots_reused=False,additional_future_output_bytes=0,execution_admitted=False,transport_authorized=False)


def policy(caps):
    validate_caps(caps)
    return dict(charged_root_count=215,inherited_root_count=213,immutable_root_count=212,
        fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'],**LIMITS,
        existing_output_reserve_bytes=OUTPUT_BOUND,execution_added_output_reserve_bytes=0,
        execution_added_control_reserve_bytes=CONTROL_BOUND,backup_reserve_bytes=BACKUP_BOUND,
        final_receipt_reserve_bytes=FINAL_RECEIPT_RESERVE_BYTES,separate_implementation_source_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        old_source_envelope_reused=False,all_historical_reservations_retained=True,
        formal_plan_unused_output_reservation_consumed_once=True,dynamic_source_inventory_not_hidden=True,
        frozen_plan_checker_rerun=False,resource_authorization_checked=False,new_transport_authorization_checked=False)


def validate_report(report,*,source_pins=None,check=lambda:None):
    need(report.get('schema')==SCHEMA and report.get('status')=='MEASURED_NOT_ADMITTED' and
         report.get('phase') in PHASES and exact(report.get('limits'),LIMITS),'complete gate execution resource report')
    basis,_=frozen_basis(check);sources=report['source_pins'];size=validate_sources(sources,basis['sources'])
    need(exact(report['new_source_pins'],sources) and exact(report['inherited_source_pins'],basis['sources']) and
         digest(sources)==report['source_closure_sha256'] and (source_pins is None or exact(sources,source_pins)) and
         exact(report['evidence_pins'],basis['evidence_pins']),'all current 261 sources and formal anchors')
    baseline,bp,tp=load_baseline(check);base=report['original_collector'];old=baseline['clean_report']['retained_resources']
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
    document=document_accounting(check);need(exact(report['document_accounting'],document),'current document identity and delta')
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
    required_sources(extra_sources);basis,_=frozen_basis(check);sources=current_sources(check)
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
    need(exact(base['root_snapshot'],retained_snapshot(check)),'212 retained roots changed at final boundary')
    output_phase(phase);previous.dynamic_sources(sources);owner_clock(owner_started);check()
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
        budget=build.Budget(owner_started).facts())
    return validate_report(report,source_pins=sources,check=check)


def light_usage(full_report,*,output_bytes,control_bytes,filesystem_free_bytes,open_unlinked_bytes,log_bytes,backup_bytes=None):
    need(full_report.get('schema')==SCHEMA,'full gate resource boundary')
    if backup_bytes is None:backup_bytes=tree_bytes(BACKUP)
    for k,v in dict(output=output_bytes,control=control_bytes,backup=backup_bytes,free=filesystem_free_bytes,
                    unlinked=open_unlinked_bytes,log=log_bytes).items():integer(v,k)
    old=full_report['values'];v=dict(old)
    og=output_bytes-old['future_output_bytes'];cg=control_bytes-old['admission_control_current_bytes'];bg=backup_bytes-old['backup_current_bytes']
    v.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,backup_current_bytes=backup_bytes,
        backup_remaining_bytes=BACKUP_BOUND-backup_bytes,new_output_actual_bytes=output_bytes,new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,new_control_actual_bytes=control_bytes,
        new_control_remaining_bytes=CONTROL_BOUND-control_bytes,admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        execution_open_unlinked_bytes=open_unlinked_bytes,
        projected_fresh_bytes=old[FIELDS[0]]+open_unlinked_bytes-full_report['baseline_open_unlinked_bytes'],
        projected_free_after_reserves_bytes=old[FIELDS[3]]+filesystem_free_bytes-full_report['filesystem_free_bytes']+og+cg+bg)
    gates=gates_for(v,'output-present');gates['log']=log_bytes<LOG_BOUND
    return dict(mode='LIVE_OWN_OUTPUT_CONTROL_BACKUP_FD_AND_FREE_ONLY',values=v,gates=gates,
        open_unlinked_bytes=open_unlinked_bytes,log_bytes=log_bytes,backup_bytes=backup_bytes,
        output_growth_since_full_bytes=og,control_growth_since_full_bytes=cg,backup_growth_since_full_bytes=bg,
        historical_roots_rescanned=False,source_pins_checked_here=False,execution_admitted=False)
