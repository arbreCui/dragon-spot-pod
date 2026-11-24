"""Permanent terminal80 compiled proof and current complete resource ledger.

No compiler, probe, initialization or transport entry is exposed. Temporary build
and export names are historical strings; command bytes come from the permanent
candidate, and all owner request/state/audit evidence remains in build control.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct

import a1b2a3_active_build_binding as shared
import a1b2a3_terminal_build_preparation as preparation_module
import a1b2a3_terminal_preparation_resources as proposal
import prefix_forward_terminal_recipe as recipe
import prefix_forward_terminal_worker as worker

old, historical = shared.old, shared.historical
ROOT, FOLDER, RUNTIME = shared.ROOT, shared.FOLDER, shared.RUNTIME
CONTROL = C = preparation_module.C
PATHS = dict(preparation_module.PATHS)
CAPS, LIMITS = dict(preparation_module.CAPS), dict(preparation_module.LIMITS)
RESOURCE_PATHS = dict(preparation_module.RESOURCE_PATHS)
MODE = recipe.ON
SOURCE_COUNT = 282
GATE_SCHEMA = 'SPOT_PREFIX_FORWARD_TERMINAL_BUILD_SUPERVISOR_V1'
GATE_STATUS = 'PASS_COMPLETE_BUILD_NO_TRANSPORT'
REQUEST_SCHEMA, BUNDLE_SCHEMA, STATE_SCHEMA = worker.REQUEST_SCHEMA, worker.BUNDLE_SCHEMA, worker.STATE_SCHEMA
WORKER_STATUS = worker.STATUS
CANDIDATE_SCHEMA, CANDIDATE_STATUS = worker.CANDIDATE_SCHEMA, worker.CANDIDATE_STATUS
GC_POLICY = dict(worker.GC_POLICY)
RUNTIME_NAMES = tuple(worker.RUNTIME_NAMES)
SCHEMA = 'SPOT_TERMINAL_BINDING_RESOURCE_AUDIT_V1'
STATUS = 'PASS_TERMINAL_BINDING_RESOURCES_READONLY'
need, exact, finite, compact = shared.need, shared.exact, shared.finite, shared.compact
Refusal, Registry, same_pin = shared.Refusal, shared.Registry, shared.same_pin
validate_native_row = shared.validate_native_row
phase_jobs, validate_stage_completion = shared.phase_jobs, shared.validate_stage_completion
validate_environment, environment = shared.validate_environment, shared.environment
pin, read, verify, digest = proposal.pin, proposal.read, proposal.verify, proposal.digest


def current_sources(check=lambda: None):
    base, anchors = proposal.frozen_basis(check)
    sources = proposal.current_sources(base, check)
    need(len(sources) == SOURCE_COUNT, 'complete explicit282 source closure')
    return sources, {p['path']: p for p in anchors.values()}


def validate_build_terminal(tool, report_pin, gate):
    # Decode the whole actual terminal, not just a convenient final JSON line.
    need(type(tool) is dict and type(tool.get('calls')) is list and tool['calls'], 'actual closed tool sequence')
    end = json.loads(tool['calls'][-1]['output'].strip())
    same_pin(end['report_pin'], report_pin)
    preparation_module.strict_terminal(tool, end['report_pin'], GATE_STATUS)
    return historical.validate_build_terminal(tool, report_pin, gate, schema=GATE_SCHEMA, status=GATE_STATUS)


def validate_accounting_scope(ledger):
    need(type(ledger) is dict and ledger.get('root_count') == 221 and
         len(ledger.get('root_paths', [])) == 221 and len(set(ledger['root_paths'])) == 221 and
         all(path in ledger['root_paths'] for path in RESOURCE_PATHS.values()) and
         exact(ledger.get('physical_envelopes'), proposal.PHYSICAL) and
         exact(ledger.get('source_envelopes'), proposal.SOURCE) and
         ledger.get('external_envelope_bytes') == proposal.EXTERNAL,
         'complete old215 plus all six scopes and external fifteen sources')

def validate_supervisor(report, preparation, manifest, *, recipe_rows, expected_workers,
                        overlay_order):
    """Pure validation against independently loaded persistent job plans."""
    need(type(report) is dict and report.get('schema')==GATE_SCHEMA and
         report.get('status')==GATE_STATUS,'complete low-resident supervisor receipt required')
    need(exact(report.get('limits'),LIMITS) and exact(report.get('paths'),PATHS) and
         preparation.get('control')==MODE and exact(preparation.get('limits'),LIMITS) and
         exact(preparation.get('paths'),PATHS),'same-round original-limit first-forward-prefix scope required')
    need(report.get('operation')==preparation.get('operation')=='build' and
         exact(report.get('resource_caps'),CAPS) and exact(preparation.get('resource_caps'),CAPS) and
         exact(report.get('gc_qualification_pin'),preparation.get('gc_qualification_pin')) and
         type(report.get('gc_qualification_pin')) is dict,'qualified build-only operation required')
    need(type(preparation.get('copy_qualification_pin')) is dict and
         exact(report.get('copy_qualification_pin'),preparation['copy_qualification_pin']),
         'complete installed-library copy qualification required')
    for field in ('transport_started','initialization_started','execution_admitted'):
        need(report.get(field) is False,'read-only build qualification relabeled: '+field)
    need(report.get('all_children_reaped') is True,'all children must be independently closed')
    started=report.get('owner_started');elapsed=report.get('elapsed_seconds')
    need(finite(started) and started>=0 and finite(elapsed) and 0<elapsed<300,
         'original finite 300 second supervisor clock required')
    for field in ('peak_process_tree_bytes','sampled_tree_peak_bytes','conservative_hwm_sum_bytes'):
        need(type(report.get(field)) is int and 0<report[field]<LIMITS['rss_bytes'],
             'complete original RSS accounting required: '+field)
    need(report['peak_process_tree_bytes']==max(report['sampled_tree_peak_bytes'],
         report['conservative_hwm_sum_bytes']),'RSS aggregate must preserve both conservative and sampled peaks')
    for field in ('source_pins','tool_pins','tool_aliases'):
        need(type(report.get(field)) is dict and report[field] and
             exact(report[field],preparation.get(field)),'preparation identity changed: '+field)
    need(report.get('source_closure_sha256')==preparation.get('source_closure_sha256')==
         hashlib.sha256(old.canonical(preparation['source_pins'])).hexdigest(),
         'complete authorized source closure digest differs')
    rows=report.get('commands');workers=report.get('workers')
    labels=[r['label'] for r in recipe_rows]
    need(110<=len(labels)<=117 and len(set(labels))==len(labels),'complete unique forward command scope')
    need(type(rows) is list and len(rows)==len(recipe_rows) and
         [r.get('label') for r in rows]==labels,'all independent forward commands in exact order required')
    need(type(recipe_rows) is list and 110<=len(recipe_rows)<=117 and
         [r.get('label') for r in recipe_rows]==labels,'persistent recipe must cover the complete forward commands')
    need(type(workers) is list and workers and type(expected_workers) is list and
         len(workers)==len(expected_workers) and
         [r.get('label') for r in workers]==[r.get('label') for r in expected_workers],
         'exact persistent worker plan order required')
    validate_environment(preparation['environment'],report.get('environment'))
    owners=set();intervals=[]
    for kind,actuals,plans in (('command',rows,recipe_rows),('worker',workers,expected_workers)):
        for row,plan in zip(actuals,plans):
            start,end=validate_native_row(row,owner_started=started,worker=kind=='worker')
            owners.add(row['owner_pid'])
            for field in ('label','argv','cwd','original_recipe_argv','plan_pin','plan_index'):
                need(field in plan and exact(row.get(field),plan[field]),'actual native job differs from plan: '+field)
            need(finite(plan.get('timeout_seconds')) and 0<row['timeout_seconds']<=plan['timeout_seconds'],
                 'actual timeout is not within its frozen job limit')
            need(type(row.get('plan_index')) is int and row['plan_index']>=0,'exact plan index required')
            old.check_pin_shape(row['plan_pin'])
            intervals.append((start,end,kind,row['label']))
    need(len(owners)==1,'one original supervisor owner required')
    intervals.sort()
    need(len({(r[2],r[3]) for r in intervals})==len(intervals),'duplicate timeline labels')
    need(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),
         'workers and compilers must be serial after independent cleanup')
    need(intervals[-1][1]<=started+elapsed,'supervisor completed before child cleanup')
    expected_timeline=[dict(kind=kind,label=label) for _,_,kind,label in intervals]
    need(exact(report.get('timeline'),expected_timeline),'actual ordered timeline differs')
    return dict(commands=len(rows),workers=len(workers),all_raw_exits_known=True,all_raw_exits_zero=True,
        all_children_reaped=True,shared_clock_seconds=300,work_deadline_seconds=290,
        worker_seconds_cap=20,serial_cleanup_verified=True,complete_forward_recipe=True)


def persistent_doc(registry, expected, path=None):
    old.check_pin_shape(expected)
    need(Path(expected['path']).parent==CONTROL and
         (path is None or expected['path']==str(path)), 'same-round fixed control dependency required')
    return registry.doc(expected['path'],expected=expected)


def worker_summary(registry, row, *, operation='build'):
    need(operation in ('probe','build'),'exact worker evidence operation required')
    expected=row.get('log');path=CONTROL/('probe-worker-logs' if operation=='probe' else 'worker-logs')/(row['label']+'.log')
    need(type(expected) is dict and expected.get('path')==str(path),
         'fixed durable worker stdout path required')
    value,pin=registry.doc(path,expected=expected)
    need(pin['size_bytes']<16384 and type(value) is dict,'bounded exact worker stdout required')
    return value,pin


def resource_evidence(registry, gate, preparation, resources):
    operation=gate.get('operation');need(operation in ('probe','build'),'resource evidence operation required')
    claim_key='probe_claim_pin' if operation=='probe' else 'build_claim_pin'
    reports=gate.get('resource_report_pins')
    need(type(reports) is dict and set(reports)=={'before','after'},'both complete resource reports required')
    workers=gate['workers'];expected_workers=[];result={}
    for phase,row in zip(('before','after'),(workers[0],workers[-1])):
        label='resource-'+phase
        need(row.get('label')==label and row.get('role')=='resource-audit' and row.get('stage')==phase,
             'fixed ordered resource audit worker scope required')
        report,pin=persistent_doc(registry,reports[phase],resources.audit_report_path(operation,phase))
        same_pin(row['report_pin'],pin)
        resources.validate_audit_report(report,phase,gate['owner_started'],gate['source_pins'],operation=operation)
        validate_accounting_scope(report['resources'])
        same_pin(report['launch_pin'],gate[claim_key])
        need(exact(report.get('owner_pid'),gate.get('owner_pid')),'resource report build owner differs')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/('RESOURCE_'+operation.upper()+'_'+phase.upper()+'_JOB.json.gz'))
        same_pin(row['request_pin'],jp)
        expected=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(Path(resources.__file__).absolute()),'audit','--phase',phase,'--operation',operation,'--owner-start',repr(gate['owner_started'])],
            cwd=str(CONTROL),timeout_seconds=20)
        need(exact(job,expected),'resource audit job differs from fixed read-only invocation')
        summary,logpin=worker_summary(registry,row,operation=operation)
        need(summary.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and summary.get('phase')==phase and
             exact(summary.get('owner_started'),gate['owner_started']) and
             summary.get('source_closure_sha256')==hashlib.sha256(old.canonical(gate['source_pins'])).hexdigest() and
             exact(summary.get('forecast'),report['resources']['forecast']),
             'actual resource stdout differs from full retained report')
        same_pin(summary['report_pin'],pin)
        same_pin(summary['launch_pin'],gate[claim_key])
        need(summary.get('operation')==operation and exact(summary.get('owner_pid'),gate.get('owner_pid')) and summary.get('transport_started') is False,
             'resource stdout build owner/qualification differs')
        expected_workers.append(dict(**job,original_recipe_argv=job['argv'],plan_pin=row['plan_pin'],plan_index=0))
        result[phase]=dict(report_pin=pin,command_log_pin=logpin,job_pin=jp,
            whole_report_read=True,source_and_budget_checked=True,actual_stdout_bound_to_report=True,
            owner_started=gate['owner_started'],worker_budget=report['budget'])
    return result,expected_workers


def compiler_evidence(registry, gate, preparation, preparation_pin, *, jobs, order):
    """Close every request, completed-command prefix, state and emitted bundle."""
    stages=['prepare','metadata','libraries']+['next']*14+['final']
    workers=gate['workers'][1:-1]
    need(len(workers)==len(stages) and len(gate.get('compiler_bundle_pins',[]))==len(stages) and
         len(gate.get('request_pins',[]))==len(stages),'complete 18-stage build protocol required')
    issued=[];recipe_rows=[];worker_jobs=[];history=[];previous_state_pin=None
    final_state=None;evidence=[]
    for serial,(stage,row,bp,rp) in enumerate(zip(stages,workers,gate['compiler_bundle_pins'],gate['request_pins'])):
        label=f'worker-{serial:02d}-{stage}'
        need(row.get('label')==label and row.get('role')=='build-stage' and row.get('stage')==stage,
             'exact compiler preparation/finalization stage order required')
        request,request_pin=persistent_doc(registry,rp,CONTROL/f'REQUEST_{serial:02d}.json.gz')
        same_pin(row['request_pin'],request_pin)
        need(set(request)=={'schema','stage','owner_start','paths','tools','preparation_pin',
             'build_claim_pin','gc_qualification_pin','copy_qualification_pin','completed_commands_pin',
             'state_pin','bundle_path','state_path'} and
             request.get('schema')==REQUEST_SCHEMA and request.get('stage')==stage and
             exact(request.get('owner_start'),gate['owner_started']) and exact(request.get('paths'),PATHS) and
             exact(request.get('tools'),dict(aliases=preparation['tool_aliases'],pins=preparation['tool_pins'])),
             'request identity, shared clock or source scope differs')
        same_pin(request['preparation_pin'],preparation_pin)
        same_pin(request['build_claim_pin'],gate['build_claim_pin'])
        need(exact(request.get('gc_qualification_pin'),preparation['gc_qualification_pin']),
             'worker request must bind the same GC qualification')
        same_pin(request['copy_qualification_pin'],preparation['copy_qualification_pin'])
        need(exact(request.get('state_pin'),previous_state_pin),'worker state chain is not exact')
        completed,completed_pin=persistent_doc(registry,request['completed_commands_pin'],
            CONTROL/f'COMMANDS_{serial:02d}.json.gz')
        need(exact(completed,gate['commands'][:len(issued)]),'worker did not consume exact completed command prefix')
        need(request.get('bundle_path')==str(CONTROL/f'BUNDLE_{serial:02d}.json.gz') and
             request.get('state_path')==str(CONTROL/f'STATE_{serial:02d}.json.gz'),
             'fixed exclusive bundle/state publication paths required')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/f'WORKER_JOB_{serial:02d}.json.gz')
        expected_job=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(RUNTIME/'prefix_forward_terminal_worker.py'),'--request-pin',old.canonical(rp).decode()],
            cwd=str(CONTROL),timeout_seconds=20)
        need(exact(job,expected_job),'worker invocation is not its exact persistent request')
        worker_jobs.append(dict(**job,original_recipe_argv=job['argv'],plan_pin=row['plan_pin'],plan_index=0))
        bundle,bundle_pin=persistent_doc(registry,bp,request['bundle_path'])
        same_pin(row['report_pin'],bundle_pin)
        need(bundle.get('schema')==BUNDLE_SCHEMA and bundle.get('status')==WORKER_STATUS and
             bundle.get('stage')==stage and exact(bundle.get('owner_start'),gate['owner_started']) and
             bundle.get('source_manifest_sha256')==preparation['source_manifest_sha256'],
             'worker output bundle scope or shared clock differs')
        same_pin(bundle['request_pin'],request_pin)
        need(exact(bundle.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(bundle.get('gc_policy'),GC_POLICY),'worker bundle GC qualification/policy differs')
        same_pin(bundle['copy_qualification_pin'],preparation['copy_qualification_pin'])
        summary,logpin=worker_summary(registry,row)
        need(summary.get('status')==WORKER_STATUS and summary.get('stage')==stage and
             exact(summary.get('next_stage'),bundle.get('next_stage')) and
             summary.get('transport_executed') is False and summary.get('initialization_executed') is False,
             'actual build worker stdout differs from complete bundle')
        same_pin(summary['bundle_pin'],bundle_pin)
        need(exact(summary.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(summary.get('gc_policy'),GC_POLICY),'actual worker stdout GC qualification/policy differs')
        same_pin(summary['copy_qualification_pin'],preparation['copy_qualification_pin'])
        new_jobs=bundle.get('jobs')
        need(type(new_jobs) is list and exact(new_jobs,jobs[len(issued):len(issued)+len(new_jobs)]),
             'worker argv does not match independently reconstructed frozen recipe')
        # Exact phase sizes prevent a worker from moving compilation before
        # metadata/resource completion or issuing jobs after finalization.
        need(exact(new_jobs,phase_jobs(jobs)[serial]),'compiler job bundle phase cardinality/order differs')
        for index,planned in enumerate(new_jobs):
            recipe_rows.append(dict(**planned,plan_pin=bp,plan_index=index))
        issued.extend(new_jobs)
        state,state_pin=persistent_doc(registry,bundle['state_pin'],request['state_path'])
        validate_stage_completion(serial,state,bundle)
        history.append(dict(stage=stage,request_pin=rp,completed_commands_pin=request['completed_commands_pin'],
                            previous_state_pin=previous_state_pin))
        need(state.get('schema')==STATE_SCHEMA and type(state.get('owner_pid')) is int and
             state['owner_pid']==gate['owner_pid'] and
             exact(state.get('owner_start'),gate['owner_started']) and exact(state.get('paths'),PATHS) and
             state.get('source_manifest_sha256')==preparation['source_manifest_sha256'] and
             exact(state.get('issued_jobs'),issued) and exact(state.get('stage_history'),history) and
             exact(state.get('order'),order) and exact(state.get('env'),bundle.get('env')) and
             exact(state.get('next_stage'),stages[serial+1] if serial+1<len(stages) else None) and
             exact(bundle.get('next_stage'),state.get('next_stage')),'full worker state chain differs')
        same_pin(state['preparation_pin'],preparation_pin)
        same_pin(state['build_claim_pin'],gate['build_claim_pin'])
        need(exact(state.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(state.get('gc_policy'),GC_POLICY) and
             exact(state['report'].get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(state['report'].get('gc_policy'),GC_POLICY),'state/build-report GC lineage differs')
        same_pin(state['copy_qualification_pin'],preparation['copy_qualification_pin'])
        same_pin(state['report']['copy_qualification_pin'],preparation['copy_qualification_pin'])
        manifest_pin=state['installed_libraries_pin']
        old.check_pin_shape(manifest_pin)
        need(manifest_pin['path']==preparation['installed_libraries_pin']['path'],
             'fixed actual installed-library manifest required')
        same_pin(state['report']['installed_libraries_pin'],manifest_pin)
        same_pin(bundle['installed_libraries_pin'],manifest_pin)
        same_pin(summary['installed_libraries_pin'],manifest_pin)
        if final_state is not None:same_pin(manifest_pin,final_state['installed_libraries_pin'])
        need(all(state['env'].get(k)=='1' for k in
             ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')),
             'worker emitted a multithread compiler environment')
        if serial==17:
            need(exact(state['report']['commands'],gate['commands']) and state['runtime_index']==7,
                 'final complete worker report differs')
            same_pin(bundle['candidate_manifest_pin'],gate['candidate_manifest_pin'])
            need(exact(gate.get('final_worker_summary'),summary),'final actual worker summary differs')
        previous_state_pin=bundle['state_pin'];final_state=state
        evidence.append(dict(request_pin=request_pin,completed_commands_pin=completed_pin,
            job_pin=jp,bundle_pin=bundle_pin,state_pin=state_pin,command_log_pin=logpin))
    need(exact(issued,jobs),'exact complete independent forward recipe closure required')
    # Prove each worker precedes its own commands and follows every consumed
    # command, in addition to the global no-overlap timeline check.
    for row,entry in zip(workers,evidence):
        completed,_=registry.doc(entry['completed_commands_pin']['path'],expected=entry['completed_commands_pin'])
        if completed:need(completed[-1]['end_monotonic']<=row['start_monotonic'],
                          'worker starts before consumed native command cleanup')
        emitted=[r for r in gate['commands'] if r['plan_pin']['path']==entry['bundle_pin']['path']]
        if emitted:need(row['end_monotonic']<=emitted[0]['start_monotonic'],
                       'compiler starts before heavy worker cleanup')
    return recipe_rows,worker_jobs,evidence,final_state



def independent_recipe(registry, preparation, manifest, changed):
    graph = recipe.topology(manifest, changed, MODE)
    order = [str(Path(PATHS['build'])/'source'/name) for name in graph['overlay_order']]
    tools = preparation['tool_aliases']
    jobs = worker.historical.metadata_jobs(tools, PATHS['build'])
    jobs += worker.historical.compilation_jobs(manifest, tools, PATHS['build'], order, tools['python'])
    for index, name in enumerate(worker.RUNTIME_ORDER):
        job = worker.historical.dependency_job(tools, PATHS['build'], index)
        jobs.append(job)
        path = Path(PATHS['candidate'])/'logs'/(job['label']+'.log')
        expected = registry.add(path)
        need(expected['size_bytes'] < old.MIB, 'bounded permanent otool output')
        raw = path.read_bytes()
        need(hashlib.sha256(raw).hexdigest() == expected['sha256'], 'persistent otool bytes changed')
        jobs.extend(recipe.closure_jobs(tools, PATHS['build'], index, raw.decode('utf-8')))
    phase_jobs(jobs)
    return jobs, order


def runtime_header_role(name, file_size, read_at):
    """Bounded thin/FAT Mach-O arm64 shape; signature/loading stays separate."""
    need(name in RUNTIME_NAMES and type(file_size) is int and file_size >= 32, 'known runtime role and size')
    head = read_at(0, min(file_size, 32))
    need(type(head) is bytes and len(head) >= 8, 'complete runtime magic')
    offset, size = 0, file_size
    magic = struct.unpack('>I', head[:4])[0]
    if magic in (0xcafebabe, 0xcafebabf):
        count = struct.unpack('>I', head[4:8])[0]
        width = 20 if magic == 0xcafebabe else 32
        need(1 <= count <= 16 and 8+width*count <= file_size, 'bounded FAT architecture table')
        table = read_at(8, width*count)
        need(type(table) is bytes and len(table) == width*count, 'complete FAT architecture table')
        slices, arm = [], []
        for index in range(count):
            row = table[index*width:(index+1)*width]
            if width == 20:
                cpu, subtype, start, length, align = struct.unpack('>5I', row)
            else:
                cpu, subtype, start, length, align, reserved = struct.unpack('>IIQQII', row)
                need(reserved == 0, 'FAT64 reserved field')
            need(align <= 31 and start >= 8+width*count and start % (1 << align) == 0 and
                 length >= 32 and start+length <= file_size, 'bounded aligned Mach-O slice')
            slices.append((start, start+length))
            if cpu == 0x0100000c: arm.append((start, length))
        slices.sort()
        need(all(a[1] <= b[0] for a,b in zip(slices,slices[1:])) and len(arm) == 1,
             'one unambiguous nonoverlapping arm64 slice')
        offset, size = arm[0]
    header = read_at(offset, 32)
    need(type(header) is bytes and len(header) == 32, 'complete arm64 Mach-O64 header')
    native_magic, cpu, subtype, kind, commands, command_bytes, flags, reserved = struct.unpack('<8I', header)
    wanted = 6 if name.startswith('lib/') else 2
    need(native_magic == 0xfeedfacf and cpu == 0x0100000c and kind == wanted and reserved == 0 and
         commands > 0 and command_bytes >= 8*commands and 32+command_bytes <= size,
         'actual arm64 dylib/executable role and bounded load commands')
    return dict(role='dylib' if wanted == 6 else 'executable', architecture='arm64',
                container='fat' if offset else 'thin', slice_offset=offset, slice_bytes=size)


def runtime_inventory(registry, candidate):
    rows, headers = {}, {}
    inventory = candidate['inventory']
    for name in RUNTIME_NAMES:
        path = Path(PATHS['candidate'])/name
        expected = inventory[name]
        need(expected['path'] == str(path), 'permanent exact runtime path')
        current = registry.add(path, expected=expected)
        with path.open('rb') as stream:
            def read_at(offset, count):
                stream.seek(offset); raw = stream.read(count); registry.check(); return raw
            headers[name] = runtime_header_role(name, current['size_bytes'], read_at)
        registry.add(path, expected=current)
        rows[name] = current
    return rows, headers


def register_pin_tree(registry, value):
    """Only explicit permanent dependencies; a temporary pin is a refusal."""
    if type(value) is dict:
        if set(value) in (old.PIN_KEYS, old.COMPACT_KEYS):
            registry.add(value['path'], expected=value)
        else:
            for item in value.values(): register_pin_tree(registry, item)
    elif type(value) in (list, tuple):
        for item in value: register_pin_tree(registry, item)


def validate_frozen_boundary(value, sources, bridge, anchors, preparation):
    """Validate historical build scope without turning DOC/tmp into live inputs."""
    need(value.get('schema') == preparation_module.BASELINE_SCHEMA and
         value.get('status') == preparation_module.BASELINE_STATUS and
         value.get('transport_started') is False and value.get('compiler_started') is False and
         exact(value.get('source_pins'), sources) and
         value.get('source_closure_sha256') == digest(sources), 'persistent complete282 build boundary')
    retained_anchors = value.get('bridge_pins')
    need(type(retained_anchors) is dict and
         exact({p['path']:p for p in retained_anchors.values()}, anchors) and
         exact(value.get('root_paths'), bridge['old_basis']['root_paths']),
         'historical baseline exact bridge and old215 root list')
    for field in ('authorization_pin', 'tool_pins', 'tool_aliases', 'environment'):
        need(exact(value.get(field), preparation.get(field)), 'build boundary identity: '+field)
    need(type(value.get('native_inventory')) is dict and value['native_inventory'],
         'complete retained native qualification inventory')
    preparation_module.validate_budget(value['budget'])
    return value


def frozen_evidence(check=lambda: None):
    sources, anchors = current_sources(check)
    registry = Registry(check, forbidden_roots=(PATHS['export'], PATHS['build']))
    for name, expected in sources.items(): registry.add(name, expected=expected, source=True)
    bridge, bridge_pin = registry.doc(proposal.BASELINE, expected=anchors[str(proposal.BASELINE)])
    registry.doc(proposal.BASELINE_TOOL, expected=anchors[str(proposal.BASELINE_TOOL)])
    baseline, baseline_pin = registry.doc(preparation_module.BASELINE)
    for expected in baseline['native_inventory'].values(): registry.add(expected['path'], expected=expected)
    preparation, preparation_pin = registry.doc(C/'PREPARATION_BUILD.json.gz')
    preparation_module.validate_preparation_shape(preparation)
    need(exact(preparation['source_pins'], sources), 'prepared/source closure identity')
    validate_frozen_boundary(baseline, sources, bridge, anchors, preparation)
    validate_environment(preparation['environment'], environment())
    auth, auth_pin = registry.doc(C/'RESOURCE_AUTHORIZATION.json.gz', expected=preparation['authorization_pin'])
    preparation_module.validate_authorization(auth)
    need(auth['user_statement'] == bridge['authorization']['user_text'], 'same actual scoped human authority')
    prep_resources, prep_resources_pin = registry.doc(preparation_module.operation_path('RESOURCES','build'),
        expected=preparation['resource_report_pin'])
    preparation_module.validate_resources(prep_resources, operation='build', phase='prepare',
        owner_started=preparation['owner_started'], source_pins=sources)
    same_pin(prep_resources['baseline_pin'], baseline_pin)
    need(exact(prep_resources['retained'], baseline['retained']), 'all old215 retained roots unchanged at preparation')
    need(prep_resources['status'] == 'PASS_PREPARATION_RESOURCES' and
         prep_resources['authorization_checked'] is True and exact(prep_resources['authorization_pin'], auth_pin) and
         exact(prep_resources['forecast'], preparation['measured']), 'actual prepared full resource authority')
    qualifications = preparation_module.qualification_evidence(sources, check)
    for key, expected in qualifications.items():
        need(exact(preparation[key], expected) and exact(prep_resources[key], expected), 'same persisted qualification '+key)
    register_pin_tree(registry, qualifications)
    for field in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):
        registry.doc(preparation[field]['path'], expected=preparation[field])
    gate, gate_pin = registry.doc(C/'BUILD_GATE.json.gz')
    tool, tool_pin = registry.doc(C/'BUILD_TOOL_RETURN.json')
    terminal = validate_build_terminal(tool, gate_pin, gate)
    same_pin(gate['preparation_pin'], preparation_pin)
    claim, claim_pin = persistent_doc(registry, gate['build_claim_pin'], C/'BUILD_LAUNCH.json.gz')
    preparation_module.validate_launch(claim, operation='build', owner_started=gate['owner_started'],
        owner_pid=gate['owner_pid'], preparation_pin=preparation_pin)
    need(claim['source_closure_sha256'] == preparation['source_closure_sha256'] and
         exact(claim['environment'], preparation['environment']), 'launch exact source and Host binding')
    directory = Path(PATHS['candidate'])
    candidate, cp = registry.doc(directory/'candidate_manifest.json')
    manifest, changed, proof = recipe.source_plan(MODE)
    need(candidate['schema'] == worker.CANDIDATE_SCHEMA and candidate['status'] == worker.CANDIDATE_STATUS and
         exact(candidate['protocol'], recipe.protocol(MODE)) and exact(candidate['qualification'], worker.QUALIFICATION) and
         exact(candidate['source_derivation'], proof) and exact(candidate['provenance_pins'], sources) and
         candidate['temporary_build_tree_required'] is False and
         candidate['build_report_temporary_paths_are_historical_only'] is True, 'new compiled-only permanent candidate')
    same_pin(gate['candidate_manifest_pin'], cp)
    build, build_pin = registry.doc(directory/'build_report.json', expected=candidate['inventory']['build_report.json'])
    need(build['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and build['mode'] == MODE and
         build['transport_executed'] is False and exact(build['protocol'], candidate['protocol']) and
         build['historical_binary_byte_identical_claim'] is False and build['no_new_cross_path_object_equivalence_claim'] is True and
         exact(build['commands'], gate['commands']), 'complete actual candidate command report')
    manifest_digest = recipe.sha_bytes(recipe.canonical(manifest))
    need(gate['source_manifest_sha256'] == preparation['source_manifest_sha256'] ==
         build['source_manifest']['sha256'] == manifest_digest, 'complete actual terminal source manifest')
    for field in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):
        same_pin(build[field], preparation[field])
    need(exact(build['gc_policy'], GC_POLICY), 'qualified compilation GC unchanged')
    for row in gate['commands']:
        archived = row['log']; name = 'logs/'+row['label']+'.log'
        need(archived['path'] == str(Path(PATHS['build'])/'logs'/(row['label']+'.log')), 'historical native log path')
        current = registry.add(directory/name, expected=candidate['inventory'][name])
        need(all(current[k] == archived[k] for k in ('size_bytes','sha256')), 'retained native raw log bytes')
    jobs, order = independent_recipe(registry, preparation, manifest, changed)
    audits, audit_jobs = resource_evidence(registry, gate, preparation, preparation_module)
    recipe_rows, worker_jobs, chain, final_state = compiler_evidence(registry, gate, preparation,
        preparation_pin, jobs=jobs, order=order)
    need(exact(final_state['report'], build), 'final signed state equals permanent report')
    native = validate_supervisor(gate, preparation, manifest, recipe_rows=recipe_rows,
        expected_workers=[audit_jobs[0], *worker_jobs, audit_jobs[1]], overlay_order=order)
    need(all(row['owner_pid'] == claim['owner_pid'] for row in (*gate['commands'], *gate['workers'])),
         'one original owner for every compiler/worker')
    runtime, headers = runtime_inventory(registry, candidate)
    need(set(build['runtime_files']) == set(runtime), 'seven retained runtime roles')
    for name, expected in build['runtime_files'].items():
        need(expected['path'] == str(Path(PATHS['build'])/'runtime'/name) and
             all(expected[k] == runtime[name][k] for k in ('size_bytes','sha256')), 'runtime raw bytes preserved')
    for role, expected in preparation['tool_pins'].items():
        registry.add(expected['path'], expected=expected, tool=True)
        need(str(Path(preparation['tool_aliases'][role]).resolve(strict=True)) == expected['path'], 'current tool alias')
    registry.recheck()
    compiled = dict(status='PASS_COMPLETE_COMPILED_TERMINAL_PROOF_NO_TRANSPORT',
        actual_build_terminal=terminal, actual_build=native, source_count=SOURCE_COUNT,
        source_rows=len(manifest['sources']), unique_source_files=len({r['path'] for r in manifest['sources']}),
        resource_audits=audits, compiler_evidence=chain, runtime_headers=headers,
        independent_recipe_sha256=digest(jobs), source_manifest_sha256=manifest_digest,
        temporary_build_paths_read=False, execution_admitted=False, transport_authorized=False,
        physical_equivalence_claimed=False, scientific_acceptance='INDETERMINATE')
    return dict(baseline=baseline, baseline_pin=baseline_pin, bridge=bridge,
        bridge_pins={p['path']:p for p in anchors.values()}, qualifications=qualifications,
        preparation=preparation, preparation_pin=preparation_pin,
        build_result=gate, build_result_pin=gate_pin, build_tool=tool, build_tool_pin=tool_pin,
        runtime_inventory=runtime, compiled_proof=compiled, evidence_pins=dict(registry.pins))


def full_resources(check=lambda: None, *, owner_started):
    value = proposal.collect(check, owner_started=owner_started)
    value.update(schema=SCHEMA, status=STATUS)
    return validate_resources(value)


def validate_resources(value):
    need(value.get('schema') == SCHEMA and value.get('status') == STATUS and
         value.get('source_count') == SOURCE_COUNT and value.get('root_count') == 221 and
         all(value.get(k) is False for k in proposal.NOT_ADMITTED), 'complete readonly current resource audit')
    base, anchors = proposal.frozen_basis()
    proposal.validate_source_union(base, value['source_pins'])
    need(value['source_closure_sha256'] == digest(value['source_pins']) and
         exact(value['anchors'], anchors) and exact(value['root_paths'], proposal.complete_roots(base)),
         'actual current282 source and221 root identities')
    validate_accounting_scope(value)
    roles = value['role_usage']; pool = value['native_pool']
    need(set(roles) == set(proposal.PATHS), 'all five build roles present')
    for role, row in roles.items():
        need(row['path'] == proposal.PATHS[role] and 0 <= proposal.integer(row['source_bytes']) <=
             proposal.integer(row['bytes']) < proposal.PHYSICAL[role] and row['source_bytes'] < proposal.SOURCE[role],
             'current complete role accounting')
    need(0 <= proposal.integer(pool['current_source_bytes']) <= proposal.integer(pool['current_bytes']) < proposal.PHYSICAL_POOL_BYTES and
         pool['current_source_bytes'] < proposal.SOURCE_POOL_BYTES and 0 <= proposal.integer(pool['external_bytes']) < proposal.EXTERNAL,
         'complete native and implementation envelope')
    expected = proposal.live_projected(base, pool['current_bytes'], value['fd_observation']['bytes'],
        value['filesystem_free_bytes'], other_actual_bytes=sum(r['bytes'] for r in roles.values()))
    need(exact(value['forecast'], expected) and all(v is True for v in expected['gates'].values()), 'complete conserved current budget')
    preparation_module.validate_budget(value['budget'])
    return value


def publish(path, value, check=lambda: None):
    path = Path(path)
    allowed = {'HOST_BINDING.json.gz','HOST_BINDING_AUTHORIZATION.json.gz',
        'HOST_BINDING_PREPARE.json.gz','HOST_BINDING_READONLY.json.gz','HOST_BINDING_RESOURCES.json.gz'}
    need(path.parent == C and (path.name in allowed or
         any(path.name.startswith(prefix) and path.name.endswith('.json.gz') for prefix in
             ('HOST_BINDING_TEST_', 'HOST_BINDING_PREPARE_', 'HOST_BINDING_READONLY_', 'HOST_BINDING_FINAL_'))),
         'fixed terminal Host-only evidence publication')
    return preparation_module.publish(path, value, check)
