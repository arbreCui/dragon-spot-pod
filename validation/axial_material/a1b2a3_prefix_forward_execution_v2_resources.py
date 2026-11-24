"""Conserved 195-root ledger for the independent V2 execution control scope.

All 34 files and the full four-MiB envelope of the first preparation survive.
The new two-MiB control, one-MiB backup and 512-KiB source envelopes are charged
in full. The original unused output reservation is consumed only once. Neither
accounting nor a frozen read-only PLAN authorizes a transport attempt.
"""
from __future__ import annotations

import os
from pathlib import Path
import resource
import stat
import time

import a1b2a3_prefix_forward_execution_resources as previous

ROOT,FOLDER=previous.ROOT,previous.FOLDER
need,exact,pin,read,verify=previous.need,previous.exact,previous.pin,previous.read,previous.verify
integer,digest=previous.integer,previous.digest
MIB=2**20
C=ROOT/'validation/artifacts/a1b2a3-prefix-forward-execution-20261031-02'
CONTROL=EXECUTION=C
BACKUP_ROOT=ROOT/'validation/artifacts/a1b2a3-prefix-forward-execution-backup-20261031-02'
BACKUP=BACKUP_ROOT
OUT,CONTEXT=previous.OUT,previous.CONTEXT
CAPS=dict(previous.CAPS)
REFERENCE_CAPS=dict(CAPS)
CONTROL_BOUND,BACKUP_BOUND,OUTPUT_BOUND,LOG_BOUND=2*MIB,MIB,128*MIB,32*MIB
EXTERNAL_SOURCE_BOUND=MIB//2
FINAL_RECEIPT_RESERVE_BYTES=MIB//2
NORMAL_CONTROL_LIMIT_BYTES=CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS=dict(previous.LIMITS,control_bytes=CONTROL_BOUND)
PHASES=previous.PHASES
FIELDS=previous.FIELDS
EXPECTED_NAMES=tuple(prefix+suffix+'.py'
    for prefix in ('a1b2a3_prefix_forward_execution_v2','test_a1b2a3_prefix_forward_execution_v2')
    for suffix in ('','_fd','_process','_resources'))
NEW_SOURCE_NAMES=tuple('validation/axial_material/'+name for name in EXPECTED_NAMES)
SCHEMA='A1B2A3_PREFIX_FORWARD_EXECUTION_RESOURCE_AUDIT_V2'
OLD_PLAN=previous.C/'EXECUTION_PLAN.json.gz'
OLD_PLAN_SHA='14f68531bada36d8ba260d7a0e12089dc1181d9a8a506e748d24c67940369ea8'
OLD_FINAL_SHA='b69c03a7ffcc417bae94134bf94130230affb441ef03e887d821b5fb8f968d20'
OLD_READONLY_SHA='61c0fa341e5b2b39ebfd4e5c7a1e5c7fc90e0e9253aa2e665694981c6264af71'
OLD_CAPACITY_SHA='9d5711d809e947a728346952e0aacddc802ed5719dbcfd55cdc4535bd8aac913'
OLD_AUTH_SHA='2e8bea373d35403a9c8b837200fb70212b377073c0b438001f8b3e20eeacd750'
OLD_CONTROL_SHA='122ce6dc7254f54dc32dced5daa9ca3e252bea0e9eb5e635fb14ccd4de02e44f'
INHERITED_SOURCE_SHA='0949fd562ac6c3741b79faecfebad2987a5fc31088257001690b77f3b2678717'


def old_control_inventory(check=lambda:None):
    rows=previous.control_inventory(check)
    need(len(rows)==34 and sum(p['size_bytes'] for p in rows.values())==3826593 and digest(rows)==OLD_CONTROL_SHA,
         'all 34 unchanged first-preparation files must be retained')
    return rows


def frozen_basis(check=lambda:None):
    inherited=previous.frozen_basis(check)
    old_plan,pp=read(OLD_PLAN,check)
    final,fp=read(previous.C/'FINAL_EXECUTION_READONLY.json.gz',check)
    readonly,rp=read(previous.C/'EXECUTION_READONLY_CHECK.json.gz',check)
    capacity,cp=read(previous.C/'EXECUTION_CONTROL_CAPACITY_CHECK.json.gz',check)
    auth,ap=read(previous.C/'RESOURCE_AUTHORIZATION.json.gz',check)
    need([p['sha256'] for p in (pp,fp,rp,cp,ap)]==
         [OLD_PLAN_SHA,OLD_FINAL_SHA,OLD_READONLY_SHA,OLD_CAPACITY_SHA,OLD_AUTH_SHA],
         'exact prepared PLAN, retained read-only result and capacity failure required')
    need(old_plan['schema']=='SPOT_PREFIX_FORWARD_EXECUTION_PREPARATION_PLAN_V1' and
         old_plan['mode']=='first-forward-prefix' and exact(old_plan['caps'],CAPS) and
         exact(old_plan['limits'],previous.LIMITS) and old_plan['control_path']==str(previous.C) and
         old_plan['context_path']==str(CONTEXT) and old_plan['output_path']==str(OUT) and
         old_plan['transport_authorized_by_plan'] is False and old_plan['execution_authorization_separate'] is True and
         exact(old_plan['formal_plan_pin'],inherited['evidence_pins']['readonly_plan']) and
         exact(old_plan['resource_authorization_pin'],ap),'old prepared scope and unchanged unused output required')
    need(auth['schema']=='SPOT_PREFIX_FORWARD_EXECUTION_RESOURCE_AUTHORIZATION_V1' and
         auth['scope']==str(previous.C) and exact(auth['approved_caps'],CAPS) and
         auth['transport_authorized'] is False,'original same-task resource authorization required')
    for value,status in ((readonly,'PASS_READONLY_EXECUTION_READINESS'),
                        (final,'PASS_READONLY_EXECUTION_PREPARATION_AND_RETENTION')):
        need(value['status']==status and exact(value['plan_pin'],pp) and
             all(value[k] is False for k in ('execution_admitted','transport_authorized','transport_started')),
             'old qualification is historical read-only preparation only')
    need(capacity['status']=='BLOCKED_FUTURE_EXECUTION_CONTROL_CAPACITY' and
         capacity['direct_transport_not_ready'] is True and capacity['frozen_sources_and_plan_unchanged'] is True,
         'old insufficient control capacity must remain recorded')
    sources=old_plan['source_pins']
    need(len(sources)==189 and digest(sources)==INHERITED_SOURCE_SHA and
         exact(readonly['source_pins'],sources) and exact(final['source_pins'],sources),
         'unchanged complete 189-source closure required')
    previous.validate_sources(sources,inherited['sources'])
    for path,p in sources.items():need(path==p['path'],'source path differs');verify(p,check)
    rows=old_control_inventory(check)
    roots=final['resources']['root_paths']
    need(len(roots)==193 and exact(roots,readonly['resources']['root_paths']), 'all old 193 ordered roots required')
    for name in ('EXECUTION_AUTHORIZATION.json.gz','EXECUTION_RUN_INVOCATION.json','EXECUTION_CLAIM.json',
                 'EXECUTION_FD_BEFORE_EXEC.json'):
        need(not os.path.lexists(previous.C/name),'old scope must not have consumed a transport attempt')
    evidence=dict(inherited['evidence_pins'],prepared_plan=pp,previous_execution_plan=pp,prepared_readonly=rp,
        prepared_closeout=fp,prepared_capacity_block=cp,prepared_resource_authorization=ap)
    return dict(plan=inherited['plan'],execution_plan=old_plan,old_execution_plan=old_plan,
        sources=sources,source_pins=sources,root_paths=roots,evidence_pins=evidence,
        old_control_inventory=rows,inherited_formal_basis=inherited)


def validate_sources(sources,inherited):
    added={str(FOLDER/n) for n in EXPECTED_NAMES}
    need(len(inherited)==189 and len(added)==8 and not added.intersection(inherited),
         '189 frozen plus eight distinct V2 sources required')
    need(type(sources) is dict and set(sources)==set(inherited)|added and
         all(exact(sources[name],p) for name,p in inherited.items()) and
         all(name==p.get('path') for name,p in sources.items()), 'exact V2 source union required')
    count=sum(integer(sources[n]['size_bytes'],n) for n in added)
    need(count<EXTERNAL_SOURCE_BOUND,'V2 implementation exceeds independent 512KiB envelope')
    return count


def required_sources(extra_sources=()):
    values={FOLDER/name for name in EXPECTED_NAMES}|{Path(p) for p in extra_sources}
    for p in values:
        previous.prior.previous.old.previous.safe(p)
        need(p.is_relative_to(ROOT) and p.suffix=='.py' and p.is_file(),'ordinary declared V2 Python source required')
    return sorted(values)


def current_sources(check=lambda:None):
    basis=frozen_basis(check);sources=dict(basis['sources'])
    for p in required_sources():sources[str(p)]=pin(p,check)
    validate_sources(sources,basis['sources'])
    previous.prior.previous.execution.validate_dynamic_sources(sources)
    return sources


def roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==193,
         'all 193 retained roots required')
    result=[*inherited,str(C),str(BACKUP_ROOT)]
    need(str(previous.C) in inherited and str(OUT) in inherited and len(set(result))==195,
         'retained first control/output and two independent V2 roots required')
    parts=[]
    for name in result:
        need(type(name) is str,'literal root required');p=Path(name)
        need(p.is_absolute() and str(p)==name and '..' not in p.parts and not name.startswith('//'),
             'canonical absolute root required');parts.append(p.parts)
    parts.sort();need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])), 'nested/reused roots refused')
    return result


output_phase=previous.output_phase
output_inventory=previous.output_inventory
validate_stage=previous.validate_stage
owned_open_unlinked=previous.owned_open_unlinked


def control_inventory(check=lambda:None):return previous.prior.inventory(C,CONTROL_BOUND,check)
def backup_inventory(check=lambda:None):return previous.prior.inventory(BACKUP_ROOT,BACKUP_BOUND,check)


def tree_bytes(path):
    path=previous.prior.previous.old.previous.safe(path)
    if not os.path.lexists(path):return 0
    need(path.is_dir(),'ordinary artifact directory required');total=0
    for p in path.rglob('*'):
        st=p.lstat();need(not stat.S_ISLNK(st.st_mode),'linked artifact refused')
        if stat.S_ISDIR(st.st_mode):continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'ordinary single-link artifact required');total+=st.st_size
    return total


def exact_caps(fresh_cap_bytes,source_cap_bytes):
    previous.exact_caps(fresh_cap_bytes,source_cap_bytes)


def validate_caps(caps):
    need(type(caps) is dict and set(caps)==set(CAPS),'exact unchanged cap fields required')
    exact_caps(caps['fresh_bytes'],caps['source_bytes']);return caps


def gates_for(values,phase,*,fresh_cap_bytes=CAPS['fresh_bytes'],source_cap_bytes=CAPS['source_bytes']):
    exact_caps(fresh_cap_bytes,source_cap_bytes);need(phase in PHASES,'known resource phase')
    gates=previous.prior.previous.proposal.gates(values,CAPS)
    output,control,backup=values['future_output_bytes'],values['admission_control_current_bytes'],values['backup_current_bytes']
    gates.update(output=type(output) is int and 0<=output<OUTPUT_BOUND and
        (output==0 if phase=='before-output' else True) and values.get('retained_old_output_gate_passed') is True,
        control=type(control) is int and 0<=control<CONTROL_BOUND and type(backup) is int and
        0<=backup<BACKUP_BOUND and values.get('retained_old_control_gate_passed') is True)
    return gates


def forecast(base,*,control_bytes,backup_bytes,output_bytes,implementation_bytes,phase,proposed_caps=None):
    roots(base['root_paths']);need(phase in PHASES,'known resource phase')
    validate_caps(dict(CAPS if proposed_caps is None else proposed_caps))
    for k,v in dict(control=control_bytes,backup=backup_bytes,output=output_bytes,implementation=implementation_bytes).items():integer(v,k)
    need(control_bytes<CONTROL_BOUND and backup_bytes<BACKUP_BOUND and output_bytes<OUTPUT_BOUND and
         implementation_bytes<EXTERNAL_SOURCE_BOUND,'new control/backup/output/source envelope exceeded')
    need(phase!='before-output' or output_bytes==0,'before-output requires no output bytes')
    need(base.get('all_existing_reserves_retained') is True and base.get('old_build_slots_reused') is False and
         base.get('old_output_reserves_reused') is False,'every old reservation must survive')
    values=dict(base['values'])
    for key in FIELDS:integer(values[key],key)
    need(values.get('old_output_reserves_reused') is False,'old output reserve cannot be refunded')
    remaining=EXTERNAL_SOURCE_BOUND-implementation_bytes
    addition=CONTROL_BOUND+BACKUP_BOUND+remaining
    for key in FIELDS[:3]:values[key]+=addition
    free_debit=addition-control_bytes-backup_bytes
    need(values[FIELDS[3]]>=free_debit,'projected free reserve exhausted');values[FIELDS[3]]-=free_debit
    old=base['execution_forecast']['gates']
    values.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,
        backup_current_bytes=backup_bytes,backup_remaining_bytes=BACKUP_BOUND-backup_bytes,
        new_output_actual_bytes=output_bytes,new_output_full_bytes=OUTPUT_BOUND,
        new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        new_control_actual_bytes=control_bytes,new_control_full_bytes=CONTROL_BOUND,
        new_control_remaining_bytes=CONTROL_BOUND-control_bytes,admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        retained_old_output_gate_passed=old['output'] is True,
        retained_old_control_gate_passed=old['control'] is True,
        execution_added_future_output_bytes=0,v2_added_control_reserve_bytes=CONTROL_BOUND,
        v2_added_backup_reserve_bytes=BACKUP_BOUND,v2_added_source_envelope_bytes=EXTERNAL_SOURCE_BOUND,
        v2_implementation_actual_bytes=implementation_bytes,v2_implementation_remaining_bytes=remaining,
        v2_additional_source_cap_reserve_bytes=0,v2_additional_fresh_cap_reserve_bytes=0)
    gates=gates_for(values,phase)
    return dict(values=values,gates=gates,budget_blocks=sorted(k for k,v in gates.items() if not v),
        proposed_caps=dict(CAPS),proposed_caps_authorized=False,root_count=195,
        implementation_actual_counted_once=True,all_existing_reserves_retained=True,
        old_control_full_reserve_retained=True,backup_full_reserve_retained=True,
        old_build_slots_reused=False,old_output_reserves_reused=False,
        additional_future_output_bytes=0,additional_cap_reserve_bytes=0,
        execution_admitted=False,transport_authorized=False)


def retained_ledger(sources,output_bytes,check):
    lower=previous.retained_ledger(sources,output_bytes,check)
    control=old_control_inventory(check)
    old10=sum(sources[str(ROOT/n)]['size_bytes'] for n in previous.NEW_SOURCE_NAMES)
    projected=previous.forecast(lower,control_bytes=sum(p['size_bytes'] for p in control.values()),
        output_bytes=output_bytes,implementation_bytes=old10,phase='output-present',proposed_caps=CAPS)
    need(exact(control,old_control_inventory(check)),'old control boundary changed')
    return dict(root_paths=previous.roots(lower['root_paths']),source_pins=sources,values=projected['values'],
        old192=lower,old_control_inventory=control,execution_forecast=projected,
        all_existing_reserves_retained=True,old_build_slots_reused=False,old_output_reserves_reused=False)


def validate_retained(base,sources):
    previous.validate_retained(base['old192'],sources)
    control=base['old_control_inventory']
    need(len(control)==34 and digest(control)==OLD_CONTROL_SHA,'all frozen first-control identities required')
    actual=sum(sources[str(ROOT/n)]['size_bytes'] for n in previous.NEW_SOURCE_NAMES)
    expected=previous.forecast(base['old192'],control_bytes=sum(p['size_bytes'] for p in control.values()),
        output_bytes=base['old192']['formal_output_actual_bytes'],implementation_bytes=actual,
        phase='output-present',proposed_caps=CAPS)
    need(exact(base['execution_forecast'],expected) and exact(base['values'],expected['values']) and
         exact(base['source_pins'],sources) and exact(base['root_paths'],previous.roots(base['old192']['root_paths'])),
         'complete conserved 193-root ledger differs')


def policy(caps):
    validate_caps(caps)
    return dict(charged_root_count=195,inherited_root_count=193,
        fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'],**LIMITS,
        existing_output_reserve_bytes=OUTPUT_BOUND,execution_added_output_reserve_bytes=0,
        execution_added_control_reserve_bytes=CONTROL_BOUND,backup_reserve_bytes=BACKUP_BOUND,
        final_receipt_reserve_bytes=FINAL_RECEIPT_RESERVE_BYTES,
        separate_implementation_source_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        old_source_envelope_reused=False,all_historical_reservations_retained=True,
        old_control_full_reserve_bytes=previous.CONTROL_BOUND,
        formal_plan_unused_output_reservation_consumed_once=True,
        dynamic_source_inventory_not_hidden=True,frozen_plan_checker_rerun=False,
        resource_authorization_checked=False,new_transport_authorization_checked=False)


def validate_report(report,*,source_pins=None):
    need(report.get('schema')==SCHEMA and report.get('status')=='MEASURED_NOT_ADMITTED' and
         report.get('phase') in PHASES and exact(report.get('limits'),LIMITS),'complete V2 resource report required')
    inherited=report['inherited_source_pins'];sources=report['new_source_pins']
    need(digest(inherited)==INHERITED_SOURCE_SHA,'frozen 189 sources changed')
    size=validate_sources(sources,inherited)
    need(report['source_closure_sha256']==digest(sources) and exact(report['source_pins'],sources) and
         (source_pins is None or exact(source_pins,sources)), 'complete 197-source closure differs')
    evidence=report['evidence_pins']
    anchors=dict(prepared_plan=(OLD_PLAN,OLD_PLAN_SHA),
        prepared_readonly=(previous.C/'EXECUTION_READONLY_CHECK.json.gz',OLD_READONLY_SHA),
        prepared_closeout=(previous.C/'FINAL_EXECUTION_READONLY.json.gz',OLD_FINAL_SHA),
        prepared_capacity_block=(previous.C/'EXECUTION_CONTROL_CAPACITY_CHECK.json.gz',OLD_CAPACITY_SHA),
        prepared_resource_authorization=(previous.C/'RESOURCE_AUTHORIZATION.json.gz',OLD_AUTH_SHA))
    for key,(path,sha) in anchors.items():
        need(evidence[key]['path']==str(path) and evidence[key]['sha256']==sha,'frozen preparation anchor differs:'+key)
    need(exact(evidence['previous_execution_plan'],evidence['prepared_plan']),
         'previous execution PLAN alias differs from frozen prepared PLAN')
    base=report['original_collector'];validate_retained(base,sources)
    need(exact(report['root_paths'],roots(base['root_paths'])),'all ordered 195 roots required')
    collections=(('control_inventory',C),('backup_inventory',BACKUP_ROOT),('output_inventory',OUT))
    for key,root in collections:
        need(all(name==p['path'] and Path(name).is_relative_to(root) for name,p in report[key].items()),
             'current inventory pathname differs:'+key)
    output=sum(p['size_bytes'] for p in report['output_inventory'].values())
    need(output==base['old192']['formal_output_actual_bytes'],'output charged twice or differs')
    expected=forecast(base,control_bytes=sum(p['size_bytes'] for p in report['control_inventory'].values()),
        backup_bytes=sum(p['size_bytes'] for p in report['backup_inventory'].values()),output_bytes=output,
        implementation_bytes=size,phase=report['phase'],proposed_caps=report['proposed_caps'])
    need(exact(report['forecast'],expected) and all(exact(report[k],expected[k]) for k in ('values','gates','budget_blocks')),
         'complete new envelope accounting differs')
    baseline=base['old192']['old190']['lower_resources']['old182']['original_python_accounting']['inherited_resource_audit']
    need(report['filesystem_free_bytes']==baseline['filesystem_free_bytes'] and
         report['baseline_open_unlinked_bytes']==baseline['baseline_open_unlinked_bytes'],'complete FD/free baseline differs')
    need(exact(report['policy'],policy(report['proposed_caps'])) and
         report.get('implementation_source_inventory_complete') is True and report.get('pending_expected_source_paths')==[] and
         report.get('read_only') is True and all(report.get(k) is False for k in
         ('proposed_caps_authorized','execution_admitted','transport_authorized','native_started')),
         'full resource accounting cannot grant execution authority')
    previous.prior.previous.validate_budget(report['budget']);return report


def collect_evidence(check=lambda:None,*,owner_started,extra_sources=(),phase='staged-inputs',
                     fresh_cap_bytes=CAPS['fresh_bytes'],source_cap_bytes=CAPS['source_bytes']):
    exact_caps(fresh_cap_bytes,source_cap_bytes);previous.prior.previous.owner_clock(owner_started);check();output_phase(phase)
    basis=frozen_basis(check);sources=current_sources(check)
    need(all(str(p) in sources for p in required_sources(extra_sources)),'undeclared source cannot extend closure')
    size=validate_sources(sources,basis['sources'])
    control,backup,output=control_inventory(check),backup_inventory(check),output_inventory(check)
    if phase=='staged-inputs':validate_stage(output,basis,check)
    output_bytes=sum(p['size_bytes'] for p in output.values())
    base=retained_ledger(sources,output_bytes,check)
    need(exact(base['root_paths'],basis['root_paths']),'all frozen ordered 193 roots required')
    forecasted=forecast(base,control_bytes=sum(p['size_bytes'] for p in control.values()),
        backup_bytes=sum(p['size_bytes'] for p in backup.values()),output_bytes=output_bytes,
        implementation_bytes=size,phase=phase)
    for p in (*sources.values(),*basis['evidence_pins'].values()):verify(p,check)
    need(exact(control,control_inventory(check)) and exact(backup,backup_inventory(check)) and
         exact(output,output_inventory(check)),'new control/backup/output boundary changed')
    if phase=='staged-inputs':validate_stage(output,basis,check)
    output_phase(phase);previous.prior.previous.execution.validate_dynamic_sources(sources)
    previous.prior.previous.owner_clock(owner_started);check()
    baseline=base['old192']['old190']['lower_resources']['old182']['original_python_accounting']['inherited_resource_audit']
    report=dict(schema=SCHEMA,status='MEASURED_NOT_ADMITTED',phase=phase,limits=dict(LIMITS),policy=policy(CAPS),
        proposed_caps=dict(CAPS),proposed_caps_authorized=False,reference_caps=dict(CAPS),
        root_paths=roots(base['root_paths']),new_source_pins=sources,source_pins=sources,
        inherited_source_pins=basis['sources'],source_closure_sha256=digest(sources),evidence_pins=basis['evidence_pins'],
        original_collector=base,control_inventory=control,backup_inventory=backup,output_inventory=output,
        forecast=forecasted,values=forecasted['values'],gates=forecasted['gates'],budget_blocks=forecasted['budget_blocks'],
        implementation_source_inventory_complete=True,pending_expected_source_paths=[],
        filesystem_free_bytes=baseline['filesystem_free_bytes'],baseline_open_unlinked_bytes=baseline['baseline_open_unlinked_bytes'],
        open_unlinked_scope='collector_process_only_at_full_boundary',owner_started=owner_started,
        read_only=True,execution_admitted=False,transport_authorized=False,native_started=False,
        budget=dict(elapsed_seconds=time.monotonic()-owner_started,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=False))
    return validate_report(report,source_pins=sources)


def light_usage(full_report,*,output_bytes,control_bytes,filesystem_free_bytes,open_unlinked_bytes,log_bytes,backup_bytes=None):
    need(full_report.get('schema')==SCHEMA,'full V2 boundary report required')
    if backup_bytes is None:backup_bytes=tree_bytes(BACKUP_ROOT)
    for k,v in dict(output=output_bytes,control=control_bytes,backup=backup_bytes,free=filesystem_free_bytes,
                    unlinked=open_unlinked_bytes,log=log_bytes).items():integer(v,k)
    old=full_report['values'];values=dict(old)
    og=output_bytes-old['future_output_bytes'];cg=control_bytes-old['admission_control_current_bytes'];bg=backup_bytes-old['backup_current_bytes']
    values.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,backup_current_bytes=backup_bytes,
        backup_remaining_bytes=BACKUP_BOUND-backup_bytes,new_output_actual_bytes=output_bytes,
        new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        new_control_actual_bytes=control_bytes,new_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        projected_fresh_bytes=old['projected_fresh_bytes']+open_unlinked_bytes-full_report['baseline_open_unlinked_bytes'],
        projected_free_after_reserves_bytes=old['projected_free_after_reserves_bytes']+
            filesystem_free_bytes-full_report['filesystem_free_bytes']+og+cg+bg)
    gates=gates_for(values,'output-present');gates['log']=log_bytes<LOG_BOUND
    return dict(mode='LIVE_OWN_OUTPUT_CONTROL_BACKUP_FD_AND_FREE_ONLY',values=values,gates=gates,
        open_unlinked_bytes=open_unlinked_bytes,log_bytes=log_bytes,backup_bytes=backup_bytes,
        output_growth_since_full_bytes=og,control_growth_since_full_bytes=cg,backup_growth_since_full_bytes=bg,
        historical_roots_rescanned=False,source_pins_checked_here=False,execution_admitted=False)
