"""Read-only, full retained accounting for the first-forward PLAN proposal.

The successful 190-root build ledger is reconstructed using the complete new
source union. Its reservations are not reused. New PLAN evidence, implementation
and future output receive separate envelopes; the proposed caps authorize no
operation. No child process, initialization or transport is launched here.
"""
from __future__ import annotations

import os
from pathlib import Path
import resource
import stat
import time

import a1b2a3_prefix_forward_preparation_v2 as previous

ROOT, FOLDER = previous.ROOT, previous.FOLDER
need, exact = previous.need, previous.exact
pin, read, verify = previous.pin, previous.read, previous.verify
digest, integer = previous.digest, previous.integer
MIB = 2**20
C = ROOT/'validation/artifacts/a1b2a3-prefix-forward-plan-20261031'
OUT = ROOT/'validation/artifacts/a1b2a3-prefix-forward-test-20261031'
CONTROL_ROOT = C
PATHS = dict(control=str(C), output=str(OUT))
CAPS = dict(fresh_bytes=6*2**30, source_bytes=248*MIB)
REFERENCE_CAPS = dict(previous.CAPS)
CONTROL_BOUND, OUTPUT_BOUND = 3*MIB, 128*MIB
EXTERNAL_SOURCE_BOUND = MIB//2
FINAL_RECEIPT_RESERVE_BYTES = 128*1024
NORMAL_CONTROL_LIMIT_BYTES = CONTROL_BOUND-FINAL_RECEIPT_RESERVE_BYTES
LIMITS = dict(native_seconds=20, host_seconds=300, rss_bytes=512*MIB,
              threads=1, attempts=1, retries=0, output_bytes=OUTPUT_BOUND,
              log_bytes=32*MIB, control_bytes=CONTROL_BOUND)
NEW_SOURCE_NAMES = tuple('validation/axial_material/'+prefix+name+'.py'
    for name in ('a1b2a3_prefix_forward_plan', 'a1b2a3_prefix_forward_plan_resources',
                 'a1b2a3_prefix_forward_readback', 'a1b2a3_prefix_forward_criteria')
    for prefix in ('', 'test_'))
SCHEMA = 'SPOT_PREFIX_FORWARD_PLAN_RESOURCES_V1'
GATE_SHA = 'b5f878e68f463297656ca7d2f2687613bac551a77afc728f794d629de1db524d'
HOST_SHA = 'a19288317fb1af0c5f5d02dc248e57c92c50fafb09df216c49750d950d16761f'
FINAL_SHA = '2aa171a863a79f7bafea8f7d45f0373a8b0776cbdf504ad2554cf879f8b1d112'
RETENTION_SHA = '67e7a00dd5c67776bcf448b0d261cec40cda7361790668f0b1837cc08c68cd53'
INHERITED_SOURCE_SHA = '36bc58498b804dc9229715ef2b049a1859d22a3731bc525f4b1a9cfc6fc09663'


def frozen_basis(check=lambda: None):
    """Authenticate old data, without rerunning its frozen import closure."""
    gate, gp = read(previous.C/'BUILD_GATE.json.gz', check)
    host, hp = read(previous.C/'HOST_CHECK.json.gz', check)
    final, fp = read(previous.C/'FINAL_READONLY.json.gz', check)
    retention, rp = read(previous.C/'RETENTION.json.gz', check)
    need([p['sha256'] for p in (gp, hp, fp, rp)] ==
         [GATE_SHA, HOST_SHA, FINAL_SHA, RETENTION_SHA],
         'exact complete build, read-only Host and retained closeout required')
    need(gate['status']=='PASS_COMPLETE_BUILD_NO_TRANSPORT' and
         gate['initialization_started'] is False and gate['transport_started'] is False,
         'successful build without transport required')
    need(host['status']=='PASS_READONLY_HOST_ADMISSION' and host['readonly_admitted'] is True and
         host['execution_admitted'] is False and host['transport_started'] is False,
         'old Host is read-only only')
    need(final['status']=='PASS_COMPLETE_BUILD_BINDING_READONLY_AND_RETENTION' and
         final['old_failed_build_and_all_history_preserved'] is True and
         exact(final['host_check_pin'], hp) and exact(final['retention_pin'], rp) and
         exact(final['resource_caps'], REFERENCE_CAPS) and
         final['execution_admitted'] is False and final['transport_started'] is False,
         'retained complete closeout chain required')
    need(retention['status']=='PASS_LOSSLESS_LOCAL_BACKUP' and
         exact(retention['archive_pin'], final['archive_pin']), 'retained archive chain required')
    verify(final['archive_pin'], check)
    sources=gate['source_pins']
    need(len(sources)==171 and digest(sources)==gate['source_closure_sha256']==INHERITED_SOURCE_SHA,
         'complete frozen 171-source closure required')
    previous.frozen_source_subset(sources)
    for name, source in sources.items():
        need(name==source['path'], 'frozen source pathname differs'); verify(source, check)
    roots=final['resources']['root_paths']
    need(len(roots)==190 and exact(roots, host['resources']['root_paths']),
         'complete ordered 190-root build ledger required')
    anchors=dict(build_gate_pin=gp, readonly_host_pin=hp, closeout_pin=fp,
                 retention_pin=rp, archive_pin=final['archive_pin'])
    return dict(source_pins=sources, root_paths=roots), anchors


def validate_sources(sources, inherited):
    added={str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(len(inherited)==171 and len(added)==8 and not added.intersection(inherited),
         '171 frozen plus eight separate source paths required')
    need(type(sources) is dict and set(sources)==set(inherited)|added and
         all(exact(sources[name], value) for name,value in inherited.items()),
         'exact frozen 171 plus eight implementation identities required')
    need(all(name==value.get('path') for name,value in sources.items()),
         'source pin pathname differs')
    total=sum(integer(sources[name]['size_bytes'],name) for name in added)
    need(total<EXTERNAL_SOURCE_BOUND, 'new source implementation exceeds 512KiB envelope')
    return total


def current_sources(check=lambda: None):
    basis, anchors=frozen_basis(check)
    sources=dict(basis['source_pins'])
    for name in NEW_SOURCE_NAMES: sources[str(ROOT/name)]=pin(ROOT/name,check)
    validate_sources(sources,basis['source_pins'])
    previous.execution.validate_dynamic_sources(sources)
    return sources, anchors


def roots(inherited):
    need(type(inherited) is list and len(inherited)==len(set(inherited))==190,
         'all 190 independent retained roots required')
    result=[*inherited, str(C), str(OUT)]
    need(len(set(result))==192, 'new control/output roots cannot reuse historical roots')
    components=[]
    for value in result:
        need(type(value) is str, 'literal root pathname required')
        path=Path(value)
        need(path.is_absolute() and str(path)==value and '..' not in path.parts and
             not value.startswith('//'), 'canonical absolute root pathname required')
        components.append(path.parts)
    components.sort()
    need(all(child[:len(parent)]!=parent for parent,child in zip(components,components[1:])),
         'nested accounting roots refused')
    return result


def inventory(path, bound, check=lambda: None, *, require_absent=False):
    path=previous.old.previous.safe(path)
    if require_absent:
        need(not os.path.lexists(path), 'unused future output must remain absent')
    if not os.path.lexists(path): return {}
    need(path.is_dir(), 'ordinary control directory required')
    rows, total={},0
    for value in sorted(path.rglob('*')):
        check(); st=value.lstat()
        need(not stat.S_ISLNK(st.st_mode), 'linked control object refused')
        if stat.S_ISDIR(st.st_mode): continue
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1, 'ordinary single-link evidence required')
        identity=pin(value,check); total+=identity['size_bytes']
        need(total<bound, 'complete evidence envelope exceeded')
        rows[str(value)]=identity
    return rows


def validate_usage(usage):
    need(type(usage) is dict and set(usage)=={'control_bytes','output_bytes'},
         'exact new control/output usage required')
    for key in usage: integer(usage[key],key)
    need(usage['control_bytes']<CONTROL_BOUND and usage['output_bytes']==0,
         'control envelope and absent future output required')
    return usage


def validate_caps(caps):
    need(type(caps) is dict and set(caps)==set(REFERENCE_CAPS), 'exact proposal cap fields')
    for name, old in REFERENCE_CAPS.items():
        integer(caps[name],name);need(caps[name]>=old, 'old cap reservations cannot be refunded')
    return caps


def forecast(base, usage, implementation_bytes, *, proposed_caps=None, include_future_output=True):
    """Pure proposal; measured source bytes consume their envelope only once."""
    need(type(include_future_output) is bool,'explicit preparation/execution stage required')
    roots(base['root_paths']); validate_usage(usage)
    integer(implementation_bytes,'implementation bytes')
    need(implementation_bytes<EXTERNAL_SOURCE_BOUND,'new implementation reserve exceeded')
    need(base.get('all_existing_reserves_retained') is True and
         base.get('old_build_slots_reused') is False and
         base.get('old_output_reserves_reused') is False,
         'all historical roots and reservations must remain unreused')
    caps=validate_caps(dict(CAPS if proposed_caps is None else proposed_caps))
    values=dict(base['values']); fields=previous.proposal.FIELDS
    for key in fields: integer(values[key],key)
    need(values.get('old_output_reserves_reused') is False,'old output reserve cannot be refunded')
    remaining=EXTERNAL_SOURCE_BOUND-implementation_bytes
    physical=CONTROL_BOUND+(OUTPUT_BOUND if include_future_output else 0)
    source_delta=caps['source_bytes']-REFERENCE_CAPS['source_bytes']
    fresh_delta=caps['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
    actual=usage['control_bytes']
    values[fields[0]]+=physical+remaining+source_delta
    values[fields[1]]+=CONTROL_BOUND+remaining
    values[fields[2]]+=physical+remaining+source_delta+fresh_delta
    free_debit=physical-actual+remaining+source_delta+fresh_delta
    need(values[fields[3]]>=free_debit,'available projected free reserve exhausted')
    values[fields[3]]-=free_debit
    gates=previous.proposal.gates(values,caps)
    old_output=0<=integer(values['future_output_bytes'],'old output')<previous.execution.OUTPUT_BOUND
    old_control=0<=integer(values['admission_control_current_bytes'],'old control')<previous.execution.CONTROL_BOUND
    gates.update(output=old_output and usage['output_bytes']==0,
                 control=old_control and 0<=usage['control_bytes']<CONTROL_BOUND)
    return dict(values=values,gates=gates,blocks=sorted(k for k,v in gates.items() if not v),
        stage='future-execution' if include_future_output else 'readonly-preparation',
        root_count=192,proposed_caps=caps,proposed_caps_authorized=False,
        role_physical_reserve_bytes=physical,role_source_reserve_bytes=CONTROL_BOUND,
        directory_actual_bytes=actual,directory_remaining_bytes=physical-actual,
        implementation_actual_bytes=implementation_bytes,implementation_remaining_bytes=remaining,
        implementation_full_reserve_bytes=EXTERNAL_SOURCE_BOUND,
        additional_source_disk_reserve_bytes=source_delta,
        additional_fresh_cap_history_free_reserve_bytes=fresh_delta,
        future_output_reserve_bytes=OUTPUT_BOUND if include_future_output else 0,
        all_existing_reserves_retained=True,implementation_actual_counted_once=True,
        old_output_reserves_reused=False,old_build_slots_reused=False,
        execution_admitted=False,transport_authorized=False)


def retained_ledger(sources,check):
    """Rebuild all 190 old roots with the honest 179-source union."""
    lower=previous.retained_resources(sources,check)
    usage=previous.scan_roles(check)
    old_actual=sum(sources[str(ROOT/name)]['size_bytes'] for name in previous.NEW_SOURCE_NAMES)
    values=previous.project_budget(lower,usage,old_actual)
    need(exact(usage,previous.scan_roles(check)), 'retained 190-root boundary changed')
    return dict(root_paths=previous.complete_roots(lower['root_paths']), source_pins=sources,
        values=values,lower_resources=lower,retained_role_usage=usage,
        retained_implementation_actual_bytes=old_actual,
        all_existing_reserves_retained=True,old_output_reserves_reused=False,
        old_build_slots_reused=False)


def validate_report(report, *, source_pins=None):
    need(report.get('schema')==SCHEMA and report.get('status')=='MEASURED_PROPOSAL_NOT_AUTHORIZED',
         'new measured proposal required')
    need(exact(report['paths'],PATHS) and exact(report['limits'],LIMITS) and
         exact(report['reference_caps'],REFERENCE_CAPS), 'proposal scope/limits changed')
    sources=report['source_pins']; inherited=report['inherited_source_pins']
    need(digest(inherited)==INHERITED_SOURCE_SHA,'frozen successful-build source identity changed')
    count=validate_sources(sources,inherited)
    need(report['source_closure_sha256']==digest(sources) and
         (source_pins is None or exact(source_pins,sources)), 'complete source closure differs')
    base=report['retained_resources']; previous.validate_retained(base['lower_resources'],sources)
    old_actual=sum(sources[str(ROOT/name)]['size_bytes'] for name in previous.NEW_SOURCE_NAMES)
    expected=previous.project_budget(base['lower_resources'],base['retained_role_usage'],old_actual)
    need(exact(base['values'],expected) and old_actual==base['retained_implementation_actual_bytes'] and
         exact(base['root_paths'],previous.complete_roots(base['lower_resources']['root_paths'])) and
         exact(base['source_pins'],sources), 'full retained build ledger differs')
    need(exact(report['root_paths'],roots(base['root_paths'])) and
         exact(report['inherited_root_paths'],base['root_paths']), 'complete 192-root order differs')
    anchors=report['anchors']
    expected_anchors=dict(build_gate_pin=('BUILD_GATE.json.gz',GATE_SHA),
        readonly_host_pin=('HOST_CHECK.json.gz',HOST_SHA),closeout_pin=('FINAL_READONLY.json.gz',FINAL_SHA),
        retention_pin=('RETENTION.json.gz',RETENTION_SHA))
    need(set(anchors)=={*expected_anchors,'archive_pin'},'complete immutable resource anchors required')
    for key,(name,sha) in expected_anchors.items():
        need(anchors[key]['path']==str(previous.C/name) and anchors[key]['sha256']==sha,
             'frozen retained-resource anchor differs:'+key)
    need(anchors['archive_pin']['path']==str(previous.C/'BUILD_SUPPLEMENT.tar.xz') and
         anchors['archive_pin']['sha256']=='67a250afd6c87aa923e64dd514d77fc39aefc042331f3801b36bf1283481082f',
         'complete prior archive anchor required')
    control=report['control_inventory']; output=report['output_inventory']
    need(output=={} and all(name==p['path'] and Path(name).is_relative_to(C)
         for name,p in control.items()),'new control inventory/absent output differs')
    usage=dict(control_bytes=sum(p['size_bytes'] for p in control.values()),output_bytes=0)
    need(exact(report['usage'],usage),'actual new envelope charge differs')
    for label, future in (('prepared_forecast',False),('execution_forecast',True)):
        expected=forecast(base,usage,count,proposed_caps=report['proposed_caps'],include_future_output=future)
        need(exact(report[label],expected), 'complete proposal arithmetic differs:'+label)
    need(report.get('all_existing_reserves_retained') is True and report.get('read_only') is True and
         report.get('source_payload_added_once') is True and report.get('transport_authorized') is False and
         report.get('dynamic_source_inventory_not_hidden') is True and
         report.get('proposed_caps_authorized') is False and report.get('execution_admitted') is False and
         report.get('transport_started') is False and report.get('initialization_started') is False and
         type(report.get('native_children_started')) is int and report['native_children_started']==0,
         'resource proposal cannot grant or start execution')
    previous.validate_budget(report['budget'])
    return report


def collect(check=lambda: None, *, owner_started, proposed_caps=None):
    previous.owner_clock(owner_started); check()
    caps=validate_caps(dict(CAPS if proposed_caps is None else proposed_caps))
    sources, anchors=current_sources(check); basis,_=frozen_basis(check)
    count=validate_sources(sources,basis['source_pins'])
    base=retained_ledger(sources,check)
    need(exact(base['root_paths'],basis['root_paths']), 'original ordered 190 roots changed')
    control=inventory(C,CONTROL_BOUND,check)
    output=inventory(OUT,OUTPUT_BOUND,check,require_absent=True)
    usage=dict(control_bytes=sum(p['size_bytes'] for p in control.values()),output_bytes=0)
    prepared=forecast(base,usage,count,proposed_caps=caps,include_future_output=False)
    execution=forecast(base,usage,count,proposed_caps=caps,include_future_output=True)
    for value in sources.values(): verify(value,check)
    need(exact(control,inventory(C,CONTROL_BOUND,check)) and
         exact(output,inventory(OUT,OUTPUT_BOUND,check,require_absent=True)), 'new envelope changed during audit')
    previous.execution.validate_dynamic_sources(sources)
    previous.owner_clock(owner_started);check()
    report=dict(schema=SCHEMA,status='MEASURED_PROPOSAL_NOT_AUTHORIZED',paths=dict(PATHS),limits=dict(LIMITS),
        reference_caps=dict(REFERENCE_CAPS),proposed_caps=caps,proposed_caps_authorized=False,
        source_pins=sources,inherited_source_pins=basis['source_pins'],source_closure_sha256=digest(sources),
        anchors=anchors,root_paths=roots(base['root_paths']),inherited_root_paths=base['root_paths'],
        retained_resources=base,control_inventory=control,output_inventory=output,usage=usage,
        prepared_forecast=prepared,execution_forecast=execution,
        source_payload_added_once=True,all_existing_reserves_retained=True,
        dynamic_source_inventory_not_hidden=True,read_only=True,owner_started=owner_started,
        native_children_started=0,initialization_started=False,transport_started=False,
        execution_admitted=False,transport_authorized=False,
        budget=dict(elapsed_seconds=time.monotonic()-owner_started,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall_cap_seconds=300,work_cap_seconds=290,rss_cap_bytes=512*MIB,threads=1,finalization_only=False))
    return validate_report(report,source_pins=sources)
