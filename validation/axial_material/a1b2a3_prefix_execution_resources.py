"""Full prefix execution accounting; conserved existing envelopes, no launcher.

The frozen read-only PLAN is authenticated as data, never rerun with a changed
dynamic import closure. Every execution source is declared in the new union.
This module neither grants a native attempt nor creates an output directory.
"""
from __future__ import annotations

import os
from pathlib import Path
import stat
import sys

import a1b2a3_prefix_plan_resources as prior

ROOT, FOLDER = prior.ROOT, prior.FOLDER
CONTROL, OUT = prior.CONTROL, prior.FUTURE
EXECUTION = CONTROL
CAPS = dict(fresh_cap_bytes=35*2**27, source_cap_bytes=100*2**20)
PLAN, HOST_REPORT = CONTROL/'PLAN.json.gz', CONTROL/'HOST_CHECK.json.gz'
PLAN_SHA = 'c8744fe49673587b11dbbcb444a2f66e71363717c404adbf700a63bf7767eb84'
HOST_SHA = 'b15548455e3d758da795ac9fad33190032e2a0972937dc6ae6e299da3beeaf94'
EXPECTED_NAMES = tuple(prefix+suffix+'.py'
    for prefix in ('a1b2a3_prefix_execution', 'test_a1b2a3_prefix_execution')
    for suffix in ('', '_fd', '_process', '_resources', '_analysis'))
PROCESS_NAMES = tuple(prefix+name+'.py'
    for prefix in ('', 'test_')
    for name in ('a1b2a3_host_process_v2', 'a1b2a3_host_reaping'))
PHASES = ('before-output', 'output-present')
OUTPUT_BOUND, CONTROL_BOUND, LOG_BOUND = 128*2**20, 2*2**20, 32*2**20
SCHEMA = 'A1B2A3_PREFIX_EXECUTION_RESOURCE_AUDIT_V1'
LIMITS = dict(native_seconds=20, host_seconds=300, rss_bytes=512*2**20,
              threads=1, attempts=1, retries=0, output_bytes=OUTPUT_BOUND,
              log_bytes=LOG_BOUND, control_bytes=CONTROL_BOUND)
need, exact = prior.need, prior.exact


def exact_caps(fresh_cap_bytes, source_cap_bytes):
    need(type(fresh_cap_bytes) is int and type(source_cap_bytes) is int and
         dict(fresh_cap_bytes=fresh_cap_bytes, source_cap_bytes=source_cap_bytes) == CAPS,
         'exact current 4.375 GiB / 100 MiB resource authorization required')


def output_phase(phase):
    need(phase in PHASES, 'known execution resource phase required')
    prior.prior.previous.safe(OUT)
    if phase == 'before-output':
        need(not os.path.lexists(OUT), 'output already exists before preparation')
    else:
        need(OUT.is_dir(), 'prepared output directory required')


def output_inventory(check=lambda: None):
    """Hash every ordinary output path; no suffix, inode or content exclusions."""
    prior.prior.previous.safe(OUT)
    if not os.path.lexists(OUT):
        return {}
    need(OUT.is_dir(), 'ordinary output directory required')
    rows, total = {}, 0
    for path in sorted(OUT.rglob('*')):
        check(); info = path.lstat()
        need(not stat.S_ISLNK(info.st_mode), 'linked output object refused')
        if stat.S_ISDIR(info.st_mode):
            continue
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
             'ordinary single-link output file required')
        pin = prior.prior.pin(path, check)
        total += pin['size_bytes']
        need(total < OUTPUT_BOUND, 'complete output exceeds 128 MiB')
        rows[str(path)] = pin
    return rows


def required_sources(extra_sources=()):
    """All ten executor sources/tests and four process/reaping dependencies."""
    required = {FOLDER/name for name in (*EXPECTED_NAMES, *PROCESS_NAMES)}
    requested = required | {Path(p) for p in extra_sources}
    requested.update(FOLDER.glob('*a1b2a3_prefix_execution*.py'))
    for path in requested:
        prior.prior.previous.safe(path)
        need(path.is_relative_to(ROOT) and path.suffix == '.py', 'project Python source required')
    missing = sorted(str(p) for p in requested if not os.path.lexists(p))
    need(not missing, 'complete declared execution sources required: '+', '.join(missing))
    return sorted(requested)


def validate_dynamic_sources(pins):
    """Do not silently absorb a new import into the admitted execution union."""
    for module in tuple(sys.modules.values()):
        value = getattr(module, '__file__', None)
        if value:
            path = Path(value).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in pins, 'undeclared dynamic project source: '+str(path))


def frozen_basis(check=lambda: None):
    plan, plan_pin = prior.prior.read(PLAN, check)
    host, host_pin = prior.prior.read(HOST_REPORT, check)
    caps = dict(fresh_bytes=CAPS['fresh_cap_bytes'], source_bytes=CAPS['source_cap_bytes'])
    need(plan_pin['sha256'] == PLAN_SHA and host_pin['sha256'] == HOST_SHA,
         'exact frozen same-round PLAN and read-only Host required')
    need(plan.get('schema') == 'SPOT_PREFIX_CONTROL_READONLY_PLAN_V1' and
         plan.get('kind') == 'READONLY_HOST' and exact(plan.get('limits'), LIMITS) and
         exact(plan.get('proposed_caps'), caps) and plan.get('future_output') == str(OUT),
         'frozen PLAN scope, limits or caps differ')
    need(host.get('status') == 'PASS_READONLY_HOST_ADMISSION' and
         host.get('read_only_host_admitted') is True and host.get('authorization_checked') is True and
         host.get('execution_admitted') is False and host.get('transport_authorized') is False and
         host.get('transport_started') is False and exact(host.get('plan_pin'), plan_pin),
         'frozen read-only Host qualification differs')
    auth, auth_pin = prior.prior.read(plan['authorization_pin']['path'], check)
    need(exact(auth_pin, plan['authorization_pin']) and
         auth_pin['path'] == str(CONTROL/'RESOURCE_AUTHORIZATION.json.gz') and
         auth.get('schema') == 'SPOT_PREFIX_CONTROL_PLAN_RESOURCE_AUTHORIZATION_V1' and
         auth.get('scope') == str(CONTROL) and exact(auth.get('approved_caps'), caps) and
         exact(auth.get('unchanged_limits'), LIMITS) and auth.get('transport_authorized') is False,
         'same-round resource authorization changed')
    saved = host['resource_report']
    sources = saved['inherited_resource_report']['source_pins']
    need(len(sources) == 117 and len(saved['root_paths']) == 182 and
         exact(saved['extra_source_pins'], plan['evidence']['source_pins']) and
         exact(saved['proposed_caps'], caps) and not saved['proposal_blocks'] and
         all(saved['proposal_gates'].values()), 'entire admitted 117-source / 182-root basis required')
    for path, pin in sources.items():
        need(path == pin['path'], 'inherited source pathname differs')
        prior.prior.verify(pin, check)
    return dict(plan=plan, host=host, sources=sources, root_paths=saved['root_paths'],
                evidence_pins=dict(readonly_plan=plan_pin, readonly_host=host_pin,
                                   resource_authorization=auth_pin))


def extend_ledger(base, *, control_bytes, output_bytes):
    """Consume the existing 2 MiB control / 128 MiB output exactly once."""
    result = prior.forecast(base, extra_source_bytes=0,
                            control_actual_bytes=control_bytes, output_actual_bytes=output_bytes)
    value = dict(result['forecast'])
    value.update(future_output_bytes=output_bytes,
        admission_control_current_bytes=control_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        additional_future_output_bytes=OUTPUT_BOUND,
        execution_added_future_output_bytes=0, execution_added_control_reserve_bytes=0,
        execution_source_bytes_added_again=0)
    return value


def gates_for(values, phase, *, fresh_cap_bytes=CAPS['fresh_cap_bytes'],
              source_cap_bytes=CAPS['source_cap_bytes']):
    need(phase in PHASES, 'known execution resource phase required')
    exact_caps(fresh_cap_bytes, source_cap_bytes)
    original = prior.prior.accounting.prior.original
    return dict(fresh=values['projected_fresh_bytes'] < fresh_cap_bytes,
        source=values['projected_source_bytes'] < source_cap_bytes,
        history=values['projected_history_bytes'] < original.HISTORY_BOUND,
        free=values['projected_free_after_reserves_bytes'] >= original.FREE_FLOOR,
        output=values['future_output_bytes'] == 0 if phase == 'before-output' else
            0 <= values['future_output_bytes'] < OUTPUT_BOUND,
        control=0 <= values['admission_control_current_bytes'] < CONTROL_BOUND)


def collect_evidence(check=lambda: None, *, owner_started, extra_sources=(), phase='before-output',
                     fresh_cap_bytes=CAPS['fresh_cap_bytes'], source_cap_bytes=CAPS['source_cap_bytes']):
    """Fresh full 182-root scan under the caller's unchanged owner clock.

Unknown dynamic project imports fail the old/new exact union check. The frozen
PLAN checker is deliberately not called from this extended interpreter.
"""
    exact_caps(fresh_cap_bytes, source_cap_bytes)
    prior.prior.owner_clock(owner_started); check(); output_phase(phase)
    basis = frozen_basis(check)
    extra_sources = tuple(extra_sources)
    # Frozen Fortran and shell inputs belong to the inherited 111-source
    # collector, which verifies and charges them at their original paths.
    # Only Python paths belong to the separate additional-source interface;
    # the complete 117-source identity union is checked against the ledger below.
    inherited_python = tuple(Path(path) for path in basis['sources'] if Path(path).suffix == '.py')
    requested = required_sources((*extra_sources, *inherited_python))
    ledger = prior.extended_preparation_ledger(check, owner_started=owner_started, extra_sources=requested)
    roots = prior.roots_with_new_scope(ledger['root_paths'])
    need(exact(roots, basis['root_paths']), 'entire admitted 182 roots must survive unchanged')
    pins = ledger['source_pins']
    validate_dynamic_sources(pins)
    need(all(exact(pins.get(path), pin) for path, pin in basis['sources'].items()),
         'inherited 117-source identity changed')
    controls = prior.new_control_inventory(check)
    output = output_inventory(check)
    value = extend_ledger(ledger['forecast'],
        control_bytes=sum(p['size_bytes'] for p in controls.values()),
        output_bytes=sum(p['size_bytes'] for p in output.values()))
    gates = gates_for(value, phase, fresh_cap_bytes=fresh_cap_bytes, source_cap_bytes=source_cap_bytes)
    for pin in (*pins.values(), *basis['evidence_pins'].values()):
        prior.prior.verify(pin, check)
    need(exact(controls, prior.new_control_inventory(check)) and exact(output, output_inventory(check)),
         'new control/output boundary changed during accounting')
    need(requested == required_sources((*extra_sources, *inherited_python)),
         'execution source paths changed during accounting')
    # The collector checks the full dynamic source union on entry. Recheck that
    # same closure after callback execution, without hiding or unloading modules.
    fresh = prior.additional_sources(ledger['old_source_pins'], ledger['root_paths'], requested, check)
    need(exact(fresh, ledger['extra_source_pins']), 'execution source pins changed during accounting')
    output_phase(phase); prior.prior.owner_clock(owner_started); check()
    validate_dynamic_sources(pins)
    baseline = ledger['inherited_resource_audit']
    return dict(schema=SCHEMA, status='MEASURED_NOT_ADMITTED', phase=phase,
        policy=dict(charged_root_count=182, original_roots=180, **CAPS,
            host_seconds=300, rss_bytes=512*2**20, threads=1, axial_wall_cpu_seconds=20,
            attempts=1, retries=0, output_bytes=OUTPUT_BOUND, control_bytes=CONTROL_BOUND,
            log_bytes=LOG_BOUND, original_unconditional_reserves_retained=True,
            complete_control_actual_plus_remaining_bytes=CONTROL_BOUND,
            prefix_output_actual_plus_remaining_bytes=OUTPUT_BOUND,
            same_round_formal_resource_authorization_verified=True,
            new_execution_authorization_verified=False, inherited_readonly_plan_does_not_authorize_execution=True,
            execution_added_output_reserve_bytes=0, execution_added_control_reserve_bytes=0,
            dynamic_source_inventory_not_hidden=True, frozen_plan_checker_rerun=False),
        root_paths=roots, values=value, gates=gates,
        budget_blocks=sorted(k for k, ok in gates.items() if not ok),
        implementation_source_inventory_complete=True, pending_expected_source_paths=[],
        new_source_pins=pins, expected_execution_sources=[str(FOLDER/n) for n in EXPECTED_NAMES],
        inherited_source_paths=sorted(basis['sources']),
        additional_external_source_paths=sorted(set(pins)-set(basis['sources'])),
        control_inventory=controls, output_inventory=output, original_collector=ledger,
        filesystem_free_bytes=baseline['filesystem_free_bytes'],
        baseline_open_unlinked_bytes=baseline['baseline_open_unlinked_bytes'],
        open_unlinked_scope='collector_process_only_at_full_boundary',
        evidence_pins=basis['evidence_pins'], execution_admitted=False,
        transport_authorized=False, native_started=False)


def light_usage(full_report, *, output_bytes, control_bytes, filesystem_free_bytes,
                open_unlinked_bytes, log_bytes):
    """Own-envelope/FD/free observations; never claim a cached history rescan."""
    need(full_report['schema'] == SCHEMA, 'full prefix execution boundary required')
    for name, value in (('output_bytes', output_bytes), ('control_bytes', control_bytes),
        ('filesystem_free_bytes', filesystem_free_bytes), ('open_unlinked_bytes', open_unlinked_bytes),
        ('log_bytes', log_bytes)):
        prior.integer(value, name)
    old = full_report['values']; value = dict(old)
    output_growth = output_bytes-old['future_output_bytes']
    control_growth = control_bytes-old['admission_control_current_bytes']
    unlinked_growth = open_unlinked_bytes-full_report['baseline_open_unlinked_bytes']
    value.update(future_output_bytes=output_bytes, admission_control_current_bytes=control_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        new_output_actual_bytes=output_bytes, new_control_actual_bytes=control_bytes,
        new_output_remaining_bytes=OUTPUT_BOUND-output_bytes, new_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        projected_fresh_bytes=old['projected_fresh_bytes']+unlinked_growth,
        projected_free_after_reserves_bytes=old['projected_free_after_reserves_bytes']+
            filesystem_free_bytes-full_report['filesystem_free_bytes']+output_growth+control_growth)
    gates = gates_for(value, 'output-present'); gates['log'] = log_bytes < LOG_BOUND
    return dict(mode='LIVE_OWN_OUTPUT_CONTROL_FD_AND_FREE_ONLY', values=value, gates=gates,
        open_unlinked_bytes=open_unlinked_bytes, log_bytes=log_bytes,
        output_growth_since_full_bytes=output_growth, control_growth_since_full_bytes=control_growth,
        historical_roots_rescanned=False, source_pins_checked_here=False, execution_admitted=False)


def owned_open_unlinked(pids, check=lambda: None):
    """Reuse the already charged and tested Darwin observer without spawning."""
    return prior.prior.accounting.owned_open_unlinked(pids, check)
