from copy import deepcopy
from pathlib import Path
MIB=2**20
REFERENCE_CAPS=dict(fresh_bytes=35*2**27,source_bytes=100*MIB)
PROPOSED_CAPS=dict(fresh_bytes=41*2**27,source_bytes=176*MIB)
PHYSICAL=dict(export=32*MIB,build=512*MIB,candidate=96*MIB,control=5*MIB)
SOURCE=dict(export=32*MIB,build=32*MIB,candidate=2*MIB,control=5*MIB)
FUTURE_EXTERNAL_SOURCE=MIB
HISTORY_BOUND,FREE_FLOOR=96*2**30,8*2**30
FIELDS=('projected_fresh_bytes','projected_source_bytes',
  'projected_history_bytes','projected_free_after_reserves_bytes')
LIMITS=dict(host_seconds=300,work_seconds=290,rss_bytes=512*MIB,
  threads=1,compilation_jobs=1,future_transport_seconds=20,
  future_transport_attempts_authorized=0)
def need(value,message):
  if not value:
    raise ValueError(message)
def integer(value,name):
  need(type(value) is int and value>=0,'integer required:'+name)
  return value
def roots(inherited,new_paths):
  need(type(inherited) is list and len(inherited)==182 and
    all(type(p) is str for p in inherited) and len(set(inherited))==182,
    '182 unique roots')
  need(type(new_paths) is dict and set(new_paths)==set(PHYSICAL),
    'four role paths')
  result=[*inherited,*(new_paths[k] for k in PHYSICAL)]
  need(all(type(p) is str for p in result),'literal paths')
  need(len(set(result))==186,'independent new roots')
  components=[]
  for value in result:
    path=Path(value)
    need(path.is_absolute() and not value.startswith('//') and
      '..' not in path.parts and str(path)==value,
      'canonical absolute root')
    components.append(path.parts)
  components.sort()
  need(all(child[:len(parent)] != parent for parent,child in zip(components,components[1:])),
    'nested roots refused')
  return result
def gates(values,caps):
  return dict(fresh=values[FIELDS[0]]<caps['fresh_bytes'],
    source=values[FIELDS[1]]<caps['source_bytes'],
    history=values[FIELDS[2]]<HISTORY_BOUND,
    free=values[FIELDS[3]]>=FREE_FLOOR)
def project(base,*,new_paths,proposed_caps=None):
  need(type(base) is dict and base.get('schema')=='SPOT_PREFIX_FORWARD_OFFLINE_RESOURCES_V1',
    'forward audit required')
  need(base.get('all_existing_reserves_retained') is True and
    base.get('source_payload_added_once') is True and
    base.get('execution_admitted') is False and base.get('transport_authorized') is False,
    'unadmitted retained ledger')
  all_roots=roots(base.get('root_paths'),new_paths)
  inherited=base.get('values')
  need(type(inherited) is dict,'inherited values')
  for field in FIELDS:
    integer(inherited.get(field),field)
  pins=base.get('source_pins')
  need(type(pins) is dict and pins and all(type(p) is dict and p.get('path')==name
    for name,p in pins.items()),'inherited source pins')
  caps=dict(PROPOSED_CAPS if proposed_caps is None else proposed_caps)
  need(set(caps)==set(REFERENCE_CAPS),'exact cap fields')
  for field,minimum in REFERENCE_CAPS.items():
    integer(caps[field],field)
    need(caps[field]>=minimum,'old caps cannot decrease')
  source_delta=caps['source_bytes']-REFERENCE_CAPS['source_bytes']
  fresh_delta=caps['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
  physical=sum(PHYSICAL.values())+FUTURE_EXTERNAL_SOURCE
  source=sum(SOURCE.values())+FUTURE_EXTERNAL_SOURCE
  values=deepcopy(inherited)
  values[FIELDS[0]]+=physical+source_delta
  values[FIELDS[1]]+=source
  values[FIELDS[2]]+=physical+source_delta+fresh_delta
  values[FIELDS[3]]-=physical+source_delta+fresh_delta
  proposal_gates=gates(values,caps)
  return dict(schema='SPOT_PREFIX_FORWARD_BUILD_RESOURCE_DRAFT_V1',
    status='DRAFT_RESOURCE_PROPOSAL_NOT_AUTHORIZED',
    root_paths=all_roots,inherited_root_paths=list(base['root_paths']),
    new_paths=dict(new_paths),inherited_values=deepcopy(inherited),
    inherited_source_pins=deepcopy(pins),values=values,
    reference_caps=dict(REFERENCE_CAPS),proposed_caps=caps,
    inherited_reference_gates=gates(inherited,REFERENCE_CAPS),
    old_cap_gates_for_complete_proposal=gates(values,REFERENCE_CAPS),
    proposal_gates=proposal_gates,
    proposal_blocks=sorted(k for k,ok in proposal_gates.items() if not ok),
    physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),
    future_external_source_bytes=FUTURE_EXTERNAL_SOURCE,
    delta=dict(role_physical_bytes=sum(PHYSICAL.values()),role_source_bytes=sum(SOURCE.values()),
      future_external_physical_source_history_free_bytes=FUTURE_EXTERNAL_SOURCE,
      additional_source_disk_reserve_bytes=source_delta,
      additional_fresh_cap_history_free_reserve_bytes=fresh_delta,
      fresh_bytes=physical+source_delta,source_bytes=source,
      history_bytes=physical+source_delta+fresh_delta,
      free_reserve_debit_bytes=physical+source_delta+fresh_delta),
    limits=dict(LIMITS),arithmetic_envelope_complete=True,
    all_existing_reserves_retained=True,source_subsets_not_extra_physical_trees=True,
    old_build_slots_reused=False,old_output_reserves_reused=False,
    new_scope_required_absent=True,new_scope_absence_verified=False,
    future_external_payload_required_absent=True,future_external_absence_verified=False,
    future_external_code_must_be_managed_by_explicit_manifest=True,
    current_measurement_performed=False,source_identity_checked_here=False,
    current_host_identity_verified=False,authorization_verified=False,
    build_entry_available=False,complete_runtime_build_admitted=False,
    initialization_authorized=False,execution_admitted=False,transport_authorized=False)
