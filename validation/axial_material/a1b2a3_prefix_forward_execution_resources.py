"""Conserved full accounting for the first-forward execution preparation.

The formal PLAN's unused output envelope already includes input staging. Its
192 roots and every reservation remain; only a separate control root and a
new explicit source envelope are added. Frozen PLAN code is authenticated as
data rather than re-entered with an extended import closure. No launcher lives
here and measured or proposed resources grant no execution authority.
"""
from __future__ import annotations

import os
from pathlib import Path
import resource
import stat
import time

import a1b2a3_prefix_forward_plan_resources as prior
import a1b2a3_prefix_plan as terminal_checks

ROOT,FOLDER=prior.ROOT,prior.FOLDER
need,exact,pin,read,verify=prior.need,prior.exact,prior.pin,prior.read,prior.verify
integer,digest=prior.integer,prior.digest
MIB=2**20
C=ROOT/'validation/artifacts/a1b2a3-prefix-forward-execution-20261031'
CONTROL=EXECUTION=C
OUT=prior.OUT
CONTEXT=OUT/'context'
PLAN=prior.C/'PLAN.json.gz'
HOST_REPORT=prior.C/'READONLY_HOST_CHECK.json.gz'
HOST_TOOL=prior.C/'READONLY_HOST_CHECK_TOOL_RETURN.json'
FINAL_REPORT=prior.C/'FINAL_READONLY.json.gz'
PLAN_SHA='8d1c7f2fa9a9f6ef136c411af8b1d559812431d7512b15e2435c568895f3d23e'
HOST_SHA='3da3fa3cfdd3737760d2b948529c1e7cd90b556e8cbc7344834983bd91adc5f5'
HOST_TOOL_SHA='b08448db501b7e6381bce903ca9110394e1a47196e3491609d119aec2c5fa016'
FINAL_SHA='c4fd03f18f026c3804f58b135bc184be559bafb9f1ac6ff8f2f54779ee21aca0'
AUTH_SHA='1ac773ed11846a69097be3393097539dd0467e3b2d78d00791ec1d9b09602d18'
INHERITED_SOURCE_SHA='208d2f00b358f23159399e199cde0fe5bbf70d8bb351c8ac9d383ecd57080d6f'
CAPS=dict(fresh_bytes=6*2**30,source_bytes=256*MIB)
REFERENCE_CAPS=dict(prior.CAPS)
CONTROL_BOUND,OUTPUT_BOUND,LOG_BOUND=4*MIB,128*MIB,32*MIB
EXTERNAL_SOURCE_BOUND=MIB//2
FINAL_RECEIPT_RESERVE_BYTES=128*1024
NORMAL_CONTROL_LIMIT_BYTES=CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS=dict(prior.LIMITS,control_bytes=CONTROL_BOUND)
EXPECTED_NAMES=tuple(prefix+suffix+'.py'
    for prefix in ('a1b2a3_prefix_forward_execution','test_a1b2a3_prefix_forward_execution')
    for suffix in ('','_fd','_process','_resources','_analysis'))
NEW_SOURCE_NAMES=tuple('validation/axial_material/'+name for name in EXPECTED_NAMES)
PHASES=('before-output','staged-inputs','output-present')
SCHEMA='A1B2A3_PREFIX_FORWARD_EXECUTION_RESOURCE_AUDIT_V1'
FIELDS=prior.previous.proposal.FIELDS


def frozen_basis(check=lambda:None):
    plan,pp=read(PLAN,check);host,hp=read(HOST_REPORT,check)
    tool,tp=read(HOST_TOOL,check);final,fp=read(FINAL_REPORT,check)
    auth,ap=read(prior.C/'RESOURCE_AUTHORIZATION.json.gz',check)
    need([p['sha256'] for p in (pp,hp,tp,fp,ap)]==
         [PLAN_SHA,HOST_SHA,HOST_TOOL_SHA,FINAL_SHA,AUTH_SHA],'exact frozen PLAN/Host/closeout authority anchors required')
    need(plan['schema']=='SPOT_PREFIX_FORWARD_READONLY_PLAN_V1' and plan['kind']=='READONLY_HOST' and
         exact(plan['limits'],prior.LIMITS) and exact(plan['proposed_caps'],REFERENCE_CAPS) and
         plan['future_output']==str(OUT) and exact(plan['authorization_pin'],ap),
         'original formal PLAN scope, limits, caps and output required')
    need(auth['schema']=='SPOT_PREFIX_FORWARD_PLAN_RESOURCE_AUTHORIZATION_V1' and
         auth['scope']==str(prior.C) and exact(auth['approved_caps'],REFERENCE_CAPS) and
         exact(auth['unchanged_limits'],prior.LIMITS) and auth['transport_authorized'] is False,
         'old authority is read-only PLAN authority only')
    for value,status in ((host,'PASS_READONLY_HOST_ADMISSION'),
                         (final,'PASS_FORMAL_PLAN_READONLY_AND_RETENTION')):
        need(value['status']==status and exact(value['plan_pin'],pp) and
             value['read_only_host_admitted'] is True and value['authorization_checked'] is True and
             all(value[key] is False for key in ('execution_admitted','transport_authorized','transport_started',
                                               'initialization_started','compiler_started')),
             'complete read-only qualification cannot authorize execution')
    end=terminal_checks.terminal(tool)
    need(end['status']==host['status'] and exact(end['report_pin'],hp) and exact(end['plan_pin'],pp) and
         end['transport_started'] is False and end['execution_admitted'] is False,
         'actual closed readonly Host terminal differs')
    terminal_checks.validate_budget(host['budget']);terminal_checks.validate_budget(end['budget'])
    terminal_checks.terminal_covers_report(host['budget'],end['budget'])
    sources=plan['evidence']['source_pins'];saved=host['resource_report']
    need(len(sources)==179 and digest(sources)==INHERITED_SOURCE_SHA and exact(saved['source_pins'],sources) and
         len(saved['root_paths'])==192 and exact(saved['root_paths'],final['resource_report']['root_paths']) and
         all(saved['execution_forecast']['gates'].values()),'complete formal 179-source / 192-root basis required')
    for name,p in sources.items():
        need(name==p['path'],'frozen source path differs');verify(p,check)
    # Old document pins remain historical archive evidence, not current inputs.
    verify(final['archive_pin'],check)
    return dict(plan=plan,host=host,final=final,sources=sources,source_pins=sources,
        root_paths=saved['root_paths'],evidence_pins=dict(readonly_plan=pp,readonly_host=hp,
            readonly_host_tool=tp,readonly_closeout=fp,resource_authorization=ap,
            prior_archive=final['archive_pin']))


def validate_sources(sources,inherited):
    added={str(FOLDER/name) for name in EXPECTED_NAMES}
    need(len(inherited)==179 and len(added)==10 and not added.intersection(inherited),
         '179 frozen plus ten disjoint execution source paths required')
    need(type(sources) is dict and set(sources)==set(inherited)|added and
         all(exact(sources[name],p) for name,p in inherited.items()),'exact frozen/new source union required')
    need(all(name==p.get('path') for name,p in sources.items()),'source pin path differs')
    total=sum(integer(sources[name]['size_bytes'],name) for name in added)
    need(total<EXTERNAL_SOURCE_BOUND,'new implementation exceeds separate 512KiB envelope')
    return total


def required_sources(extra_sources=()):
    required={FOLDER/name for name in EXPECTED_NAMES}
    requested=required|{Path(p) for p in extra_sources}
    for p in requested:
        prior.previous.old.previous.safe(p)
        need(p.is_relative_to(ROOT) and p.suffix=='.py' and p.is_file(),'declared ordinary project Python source required')
    return sorted(requested)


def current_sources(check=lambda:None):
    basis=frozen_basis(check);sources=dict(basis['sources'])
    for p in required_sources():sources[str(p)]=pin(p,check)
    validate_sources(sources,basis['sources'])
    prior.previous.execution.validate_dynamic_sources(sources)
    return sources


def roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==192,'all 192 inherited roots required')
    result=[*inherited,str(C)]
    need(str(OUT) in inherited and str(prior.C) in inherited and len(set(result))==193,
         'preserved PLAN output and distinct new control root required')
    parts=[]
    for name in result:
        need(type(name) is str,'literal roots required');p=Path(name)
        need(p.is_absolute() and str(p)==name and '..' not in p.parts and not name.startswith('//'),
             'canonical absolute root required');parts.append(p.parts)
    parts.sort()
    need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'nested or reused roots refused')
    return result


def output_phase(phase):
    need(phase in PHASES,'known execution resource phase required')
    prior.previous.old.previous.safe(OUT)
    if phase=='before-output':need(not os.path.lexists(OUT),'output exists before input staging')
    else:need(OUT.is_dir(),'existing staged output directory required')


def output_inventory(check=lambda:None):return prior.inventory(OUT,OUTPUT_BOUND,check)
def control_inventory(check=lambda:None):return prior.inventory(C,CONTROL_BOUND,check)


def validate_stage(inventory,basis,check=lambda:None):
    expected={str(CONTEXT/Path(p['path']).name):p for p in basis['plan']['evidence']['original_input_pins'].values()}
    need(len(expected)==10,'ten distinct saved input basenames required')
    deck=basis['plan']['evidence']['deck_pin'];expected[str(CONTEXT/'axial.deck')]=deck
    need(set(inventory)==set(expected) and len(expected)==11,'staged preparation must contain exactly eleven frozen files')
    need({str(p) for p in OUT.iterdir()}=={str(CONTEXT)} and CONTEXT.is_dir() and
         {str(p) for p in CONTEXT.iterdir()}==set(expected),'no extra staged output directories or paths allowed')
    for name,p in inventory.items():
        check();need((p['size_bytes'],p['sha256'])==(expected[name]['size_bytes'],expected[name]['sha256']),
                     'staged bytes differ from formal PLAN inputs/deck')


def exact_caps(fresh_cap_bytes,source_cap_bytes):
    need(type(fresh_cap_bytes) is int and type(source_cap_bytes) is int and
         dict(fresh_bytes=fresh_cap_bytes,source_bytes=source_cap_bytes)==CAPS,
         'exact proposed 6GiB / 256MiB execution-preparation caps required')


def validate_caps(caps):
    need(type(caps) is dict and set(caps)==set(REFERENCE_CAPS),'exact resource cap fields required')
    for k,v in caps.items():integer(v,k);need(v>=REFERENCE_CAPS[k],'historical cap reserves cannot be refunded')
    return caps


def gates_for(values,phase,*,fresh_cap_bytes=CAPS['fresh_bytes'],source_cap_bytes=CAPS['source_bytes']):
    need(phase in PHASES,'known resource phase required')
    caps=validate_caps(dict(fresh_bytes=fresh_cap_bytes,source_bytes=source_cap_bytes))
    result=prior.previous.proposal.gates(values,caps)
    output=values['future_output_bytes'];control=values['admission_control_current_bytes']
    result.update(output=type(output) is int and 0<=output<OUTPUT_BOUND and
                  (output==0 if phase=='before-output' else True) and
                  values.get('retained_old_output_gate_passed') is True,
                  control=type(control) is int and 0<=control<CONTROL_BOUND and
                          values.get('retained_old_control_gate_passed') is True)
    return result


def forecast(base,*,control_bytes,output_bytes,implementation_bytes,phase,proposed_caps=None):
    """Full independent control/source envelope; inherited output is not added."""
    roots(base['root_paths']);need(phase in PHASES,'known resource phase')
    for k,v in (('control',control_bytes),('output',output_bytes),('implementation',implementation_bytes)):integer(v,k)
    need(control_bytes<CONTROL_BOUND and output_bytes<OUTPUT_BOUND and implementation_bytes<EXTERNAL_SOURCE_BOUND,
         'new output/control/source envelope exceeded')
    need(phase!='before-output' or output_bytes==0,'before-output stage must have no output bytes')
    need(base.get('all_existing_reserves_retained') is True and base.get('old_build_slots_reused') is False and
         base.get('old_output_reserves_reused') is False,'all old reservations must survive')
    caps=validate_caps(dict(CAPS if proposed_caps is None else proposed_caps));v=dict(base['values'])
    for key in FIELDS:integer(v[key],key)
    need(v.get('old_output_reserves_reused') is False,'consumed historical output reservations cannot be reused')
    remaining=EXTERNAL_SOURCE_BOUND-implementation_bytes
    source_delta=caps['source_bytes']-REFERENCE_CAPS['source_bytes']
    fresh_delta=caps['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
    v[FIELDS[0]]+=CONTROL_BOUND+remaining+source_delta
    v[FIELDS[1]]+=CONTROL_BOUND+remaining
    v[FIELDS[2]]+=CONTROL_BOUND+remaining+source_delta+fresh_delta
    free_debit=CONTROL_BOUND-control_bytes+remaining+source_delta+fresh_delta
    need(v[FIELDS[3]]>=free_debit,'projected free reserve exhausted');v[FIELDS[3]]-=free_debit
    old_gates=base['plan_forecast']['gates']
    v.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,
        new_output_actual_bytes=output_bytes,new_output_full_bytes=OUTPUT_BOUND,
        new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        new_control_actual_bytes=control_bytes,new_control_full_bytes=CONTROL_BOUND,
        new_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        retained_old_control_output_gates_passed=old_gates['control'] is True and old_gates['output'] is True,
        retained_old_control_gate_passed=old_gates['control'] is True,
        retained_old_output_gate_passed=old_gates['output'] is True,
        execution_added_future_output_bytes=0,execution_added_control_reserve_bytes=CONTROL_BOUND,
        execution_added_source_envelope_bytes=EXTERNAL_SOURCE_BOUND,
        execution_implementation_actual_bytes=implementation_bytes,
        execution_implementation_remaining_bytes=remaining,
        execution_additional_source_disk_reserve_bytes=source_delta,
        execution_additional_fresh_history_free_reserve_bytes=fresh_delta)
    gates=gates_for(v,phase,fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'])
    reference=gates_for(v,phase,fresh_cap_bytes=REFERENCE_CAPS['fresh_bytes'],
                        source_cap_bytes=REFERENCE_CAPS['source_bytes'])
    return dict(values=v,gates=gates,budget_blocks=sorted(k for k,ok in gates.items() if not ok),
        old_reference_gates=reference,old_reference_blocks=sorted(k for k,ok in reference.items() if not ok),
        old_caps_comparison_only=True,old_cap_comparison_uses_complete_proposed_envelopes=True,
        proposed_caps=caps,proposed_caps_authorized=False,root_count=193,
        implementation_actual_counted_once=True,all_existing_reserves_retained=True,
        old_build_slots_reused=False,old_output_reserves_reused=False,
        formal_plan_unused_output_reservation_consumed_once=True,additional_future_output_bytes=0,
        execution_admitted=False,transport_authorized=False)


def retained_ledger(sources,output_bytes,check):
    lower=prior.retained_ledger(sources,check)
    old_control=prior.inventory(prior.C,prior.CONTROL_BOUND,check)
    used=sum(p['size_bytes'] for p in old_control.values())
    old_source=sum(sources[str(ROOT/n)]['size_bytes'] for n in prior.NEW_SOURCE_NAMES)
    projected=prior.forecast(lower,dict(control_bytes=used,output_bytes=0),old_source,
        proposed_caps=REFERENCE_CAPS,include_future_output=True)
    values=dict(projected['values'])
    # Full output was already reserved by the formal PLAN. Only its unused free
    # reserve shrinks as verified staged files materialize; no fresh/source add.
    values[FIELDS[3]]+=output_bytes
    need(exact(old_control,prior.inventory(prior.C,prior.CONTROL_BOUND,check)),
         'old PLAN evidence boundary changed during accounting')
    return dict(root_paths=prior.roots(lower['root_paths']),source_pins=sources,
        values=values,old190=lower,old_plan_control_inventory=old_control,
        plan_forecast=projected,formal_output_actual_bytes=output_bytes,
        all_existing_reserves_retained=True,old_build_slots_reused=False,old_output_reserves_reused=False)


def validate_retained(base,sources):
    lower=base['old190'];v2=prior.previous
    v2.validate_retained(lower['lower_resources'],sources)
    old10=sum(sources[str(ROOT/n)]['size_bytes'] for n in v2.NEW_SOURCE_NAMES)
    need(exact(lower['values'],v2.project_budget(lower['lower_resources'],lower['retained_role_usage'],old10)) and
         exact(lower['root_paths'],v2.complete_roots(lower['lower_resources']['root_paths'])) and
         exact(lower['source_pins'],sources),'retained complete 190-root build ledger differs')
    old8=sum(sources[str(ROOT/n)]['size_bytes'] for n in prior.NEW_SOURCE_NAMES)
    control=base['old_plan_control_inventory'];used=sum(p['size_bytes'] for p in control.values())
    need(all(name==p['path'] and Path(name).is_relative_to(prior.C) for name,p in control.items()),
         'retained PLAN evidence path differs')
    expected=prior.forecast(lower,dict(control_bytes=used,output_bytes=0),old8,
        proposed_caps=REFERENCE_CAPS,include_future_output=True)
    values=dict(expected['values']);actual=integer(base['formal_output_actual_bytes'],'formal output bytes')
    need(actual<OUTPUT_BOUND,'formal output envelope exceeded');values[FIELDS[3]]+=actual
    need(exact(base['plan_forecast'],expected) and exact(base['values'],values) and
         exact(base['root_paths'],prior.roots(lower['root_paths'])) and exact(base['source_pins'],sources),
         'all 192 retained root/source/output reservations must match')


def validate_report(report,*,source_pins=None):
    need(report.get('schema')==SCHEMA and report.get('status')=='MEASURED_NOT_ADMITTED' and
         report.get('phase') in PHASES and exact(report.get('limits'),LIMITS),
         'complete current unadmitted execution audit required')
    sources=report['new_source_pins'];inherited=report['inherited_source_pins']
    need(digest(inherited)==INHERITED_SOURCE_SHA,'frozen 179-source identity differs')
    actual=validate_sources(sources,inherited)
    need(report['source_closure_sha256']==digest(sources) and
         exact(report['source_pins'],sources) and
         (source_pins is None or exact(source_pins,sources)),'complete 189-source identity differs')
    evidence=report['evidence_pins']
    expected=dict(readonly_plan=(PLAN,PLAN_SHA),readonly_host=(HOST_REPORT,HOST_SHA),
        readonly_host_tool=(HOST_TOOL,HOST_TOOL_SHA),readonly_closeout=(FINAL_REPORT,FINAL_SHA),
        resource_authorization=(prior.C/'RESOURCE_AUTHORIZATION.json.gz',AUTH_SHA))
    need(set(evidence)=={*expected,'prior_archive'},'complete immutable formal evidence required')
    for key,(path,sha) in expected.items():
        need(evidence[key]['path']==str(path) and evidence[key]['sha256']==sha,'frozen formal anchor differs:'+key)
    base=report['original_collector'];validate_retained(base,sources)
    need(exact(report['root_paths'],roots(base['root_paths'])),'all 193 root paths required')
    control,output=report['control_inventory'],report['output_inventory']
    for collection,root in ((control,C),(output,OUT)):
        need(all(name==p['path'] and Path(name).is_relative_to(root) for name,p in collection.items()),
             'control/output pin path differs')
    output_bytes=sum(p['size_bytes'] for p in output.values())
    need(output_bytes==base['formal_output_actual_bytes'],'formal output charged differently')
    expected=forecast(base,control_bytes=sum(p['size_bytes'] for p in control.values()),output_bytes=output_bytes,
        implementation_bytes=actual,phase=report['phase'],proposed_caps=report['proposed_caps'])
    need(exact(report['forecast'],expected) and exact(report['values'],expected['values']) and
         exact(report['gates'],expected['gates']) and exact(report['budget_blocks'],expected['budget_blocks']),
         'complete forecast arithmetic differs')
    need(exact(report['old_reference_gates'],expected['old_reference_gates']) and
         exact(report['old_reference_blocks'],expected['old_reference_blocks']) and
         report.get('old_caps_comparison_only') is True,'old caps are comparison only, not new authority')
    baseline=base['old190']['lower_resources']['old182']['original_python_accounting']['inherited_resource_audit']
    need(report['filesystem_free_bytes']==baseline['filesystem_free_bytes'] and
         report['baseline_open_unlinked_bytes']==baseline['baseline_open_unlinked_bytes'],
         'live free/FD baseline differs')
    need(report.get('implementation_source_inventory_complete') is True and
         report.get('pending_expected_source_paths')==[] and report.get('read_only') is True and
         report.get('proposed_caps_authorized') is False and report.get('execution_admitted') is False and
         report.get('transport_authorized') is False and report.get('native_started') is False,
         'resource audit cannot admit or start transport')
    need(exact(report['policy'],policy(report['proposed_caps'])),'complete resource policy differs')
    prior.previous.validate_budget(report['budget']);return report


def policy(caps):
    validate_caps(caps)
    return dict(charged_root_count=193,inherited_root_count=192,
        fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes'],**LIMITS,
        existing_output_reserve_bytes=OUTPUT_BOUND,execution_added_output_reserve_bytes=0,
        execution_added_control_reserve_bytes=CONTROL_BOUND,
        separate_implementation_source_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        old_source_envelope_reused=False,all_historical_reservations_retained=True,
        formal_plan_unused_output_reservation_consumed_once=True,
        dynamic_source_inventory_not_hidden=True,frozen_plan_checker_rerun=False,
        resource_authorization_checked=False,new_transport_authorization_checked=False)


def collect_evidence(check=lambda:None,*,owner_started,extra_sources=(),phase='before-output',
                     fresh_cap_bytes=CAPS['fresh_bytes'],source_cap_bytes=CAPS['source_bytes']):
    prior.previous.owner_clock(owner_started);check();output_phase(phase)
    caps=validate_caps(dict(fresh_bytes=fresh_cap_bytes,source_bytes=source_cap_bytes))
    basis=frozen_basis(check);sources=current_sources(check)
    extra=required_sources(extra_sources)
    need(all(str(p) in sources for p in extra),'undeclared extra source cannot silently extend closure')
    actual=validate_sources(sources,basis['sources'])
    output=output_inventory(check);control=control_inventory(check)
    if phase=='staged-inputs':validate_stage(output,basis,check)
    output_bytes=sum(p['size_bytes'] for p in output.values())
    base=retained_ledger(sources,output_bytes,check)
    need(exact(base['root_paths'],basis['root_paths']),'all ordered 192 frozen roots must survive')
    forecasted=forecast(base,control_bytes=sum(p['size_bytes'] for p in control.values()),output_bytes=output_bytes,
        implementation_bytes=actual,phase=phase,proposed_caps=caps)
    for p in (*sources.values(),*basis['evidence_pins'].values()):verify(p,check)
    need(exact(output,output_inventory(check)) and exact(control,control_inventory(check)),
         'new control/output boundary changed during full scan')
    if phase=='staged-inputs':validate_stage(output,basis,check)
    output_phase(phase);prior.previous.execution.validate_dynamic_sources(sources)
    prior.previous.owner_clock(owner_started);check()
    baseline=base['old190']['lower_resources']['old182']['original_python_accounting']['inherited_resource_audit']
    report=dict(schema=SCHEMA,status='MEASURED_NOT_ADMITTED',phase=phase,limits=dict(LIMITS),policy=policy(caps),
        proposed_caps=caps,proposed_caps_authorized=False,reference_caps=dict(REFERENCE_CAPS),
        root_paths=roots(base['root_paths']),new_source_pins=sources,source_pins=sources,
        inherited_source_pins=basis['sources'],source_closure_sha256=digest(sources),
        evidence_pins=basis['evidence_pins'],original_collector=base,
        control_inventory=control,output_inventory=output,values=forecasted['values'],
        gates=forecasted['gates'],budget_blocks=forecasted['budget_blocks'],forecast=forecasted,
        old_reference_gates=forecasted['old_reference_gates'],old_reference_blocks=forecasted['old_reference_blocks'],
        old_caps_comparison_only=True,
        implementation_source_inventory_complete=True,pending_expected_source_paths=[],
        filesystem_free_bytes=baseline['filesystem_free_bytes'],
        baseline_open_unlinked_bytes=baseline['baseline_open_unlinked_bytes'],
        open_unlinked_scope='collector_process_only_at_full_boundary',owner_started=owner_started,
        read_only=True,execution_admitted=False,transport_authorized=False,native_started=False,
        budget=dict(elapsed_seconds=time.monotonic()-owner_started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=False))
    return validate_report(report,source_pins=sources)


def light_usage(full_report,*,output_bytes,control_bytes,filesystem_free_bytes,open_unlinked_bytes,log_bytes):
    """Current envelope/free/FD observations; no claim to have rescanned history."""
    need(full_report.get('schema')==SCHEMA,'full first-forward resource audit required')
    for key,value in dict(output=output_bytes,control=control_bytes,free=filesystem_free_bytes,
                          unlinked=open_unlinked_bytes,log=log_bytes).items():integer(value,key)
    old=full_report['values'];values=dict(old)
    output_growth=output_bytes-old['future_output_bytes'];control_growth=control_bytes-old['admission_control_current_bytes']
    values.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,
        new_output_actual_bytes=output_bytes,new_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        new_control_actual_bytes=control_bytes,new_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        projected_fresh_bytes=old['projected_fresh_bytes']+open_unlinked_bytes-full_report['baseline_open_unlinked_bytes'],
        projected_free_after_reserves_bytes=old['projected_free_after_reserves_bytes']+
            filesystem_free_bytes-full_report['filesystem_free_bytes']+output_growth+control_growth)
    caps=full_report['proposed_caps'];gates=gates_for(values,'output-present',
        fresh_cap_bytes=caps['fresh_bytes'],source_cap_bytes=caps['source_bytes']);gates['log']=log_bytes<LOG_BOUND
    return dict(mode='LIVE_OWN_OUTPUT_CONTROL_FD_AND_FREE_ONLY',values=values,gates=gates,
        open_unlinked_bytes=open_unlinked_bytes,log_bytes=log_bytes,
        output_growth_since_full_bytes=output_growth,control_growth_since_full_bytes=control_growth,
        historical_roots_rescanned=False,source_pins_checked_here=False,execution_admitted=False)


def owned_open_unlinked(pids,check=lambda:None):
    return prior.previous.execution.owned_open_unlinked(pids,check)
