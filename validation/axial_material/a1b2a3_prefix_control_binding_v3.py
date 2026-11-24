"""Read-only identity closure for the serial low-resident build supervisor.

No compiler or transport is launched here.  The old binding helpers remain
immutable; only their byte/identity registry and saved scientific closure are
reused.  A successful binding never admits an execution PLAN.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import sys

import a1b2a3_prefix_control_binding as old

ROOT=old.ROOT
FOLDER=old.FOLDER
RUNTIME=old.RUNTIME
CONTROL=ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-lowmem'
PATHS=dict(export='/private/tmp/a1b2a3-prefix-export-20261029-08',
    build='/private/tmp/a1b2a3-prefix-build-20261029-08',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-lowmem'),
    control=str(CONTROL))
LIMITS=old.LIMITS
QUALIFICATION=old.QUALIFICATION
SCHEMA='SPOT_PREFIX_CONTROL_READONLY_BINDINGS_V3'
STATUS='PASS_CURRENT_PREFIX_CONTROL_BINDINGS_NO_TRANSPORT'
GATE_SCHEMA='SPOT_PREFIX_LOWMEM_SUPERVISOR_V1'
GATE_STATUS='PASS_COMPLETE_BUILD_NO_TRANSPORT'
REQUEST_SCHEMA='SPOT_PREFIX_BUILD_WORKER_REQUEST_V3'
BUNDLE_SCHEMA='SPOT_PREFIX_BUILD_JOB_BUNDLE_V3'
Refusal=old.Refusal
need=old.need
exact=old.exact
finite=old.finite
compact=old.compact
Registry=old.Registry


def same_pin(expected, actual):
    old.check_pin_shape(expected)
    need(exact(expected,actual if 'identity' in expected else compact(actual)),
         'persistent evidence pin differs')


def validate_build_terminal(tool, report_pin, gate):
    """The actual zero exit must attest the completed report publication too."""
    terminal=old.closed_tool(tool,report_pin,GATE_STATUS)
    summary=old.decode(tool['calls'][-1]['output'].strip().splitlines()[-1].encode())
    need(gate.get('schema')==GATE_SCHEMA and gate.get('status')==GATE_STATUS and
         summary.get('publication_complete') is True and 'finalization_error' in summary and
         summary['finalization_error'] is None and summary.get('transport_started') is False,
         'successful final report publication and nontransport qualification required')
    started=summary.get('owner_started');finished=summary.get('finished_monotonic')
    elapsed=summary.get('elapsed_seconds')
    need(finite(started) and started>=0 and exact(started,gate.get('owner_started')) and
         type(summary.get('owner_pid')) is int and summary['owner_pid']>0 and
         exact(summary['owner_pid'],gate.get('owner_pid')),'final publication owner/clock differs')
    need(finite(finished) and finite(elapsed) and 0<elapsed<300 and
         finished>=started and exact(elapsed,finished-started),
         'final publication must complete within the original 300 second clock')
    need(finite(gate.get('elapsed_seconds')) and 0<=gate['elapsed_seconds']<=elapsed and
         finite(gate.get('finished_monotonic')) and started<=gate['finished_monotonic']<=finished,
         'final publication clock precedes its retained build snapshot')
    fields=('peak_process_tree_bytes','sampled_tree_peak_bytes',
            'conservative_hwm_sum_bytes','supervisor_peak_rss_bytes')
    for field in fields:
        actual=summary.get(field);previous=gate.get(field)
        need(type(actual) is int and type(previous) is int and
             0<previous<=actual<LIMITS['rss_bytes'],
             'complete final publication RSS must stay bounded and monotonic: '+field)
    need(summary['peak_process_tree_bytes']==max(summary['sampled_tree_peak_bytes'],
         summary['conservative_hwm_sum_bytes']) and
         summary['supervisor_peak_rss_bytes']<=summary['conservative_hwm_sum_bytes'],
         'final publication RSS must retain both sampled and conservative accounting')
    return dict(**terminal,publication_complete=True,finalization_error=None,
                final_observation=summary)


def expected_label_order(manifest, overlay_order):
    """The complete immutable recipe, including every native rebind command."""
    required,optional=old.command_labels(manifest)
    need(type(overlay_order) is list and len(overlay_order)==67 and
         set(overlay_order)=={x for x in required if x.startswith('overlay-')} and
         len(set(overlay_order))==67,'exact 67-object source dependency order required')
    labels=[x+'-version' for x in ('fc','cc','make')]+['sdk-path']
    labels+=['fc-'+x for x in ('f951','cc1','collect2','ld','as')]
    labels+=['base-'+x for x in ('libGanlib.a','libUtilib.a','libTrivac.a','libDragon.a')]
    labels+=overlay_order+['link-Dragon','compile-axmat_white_trace_model',
        'compile-axmat_white_trace_tracking','link-white_tracking',
        'link-make_route_contract','link-white_fixture']
    libraries=('libgfortran.5.dylib','libquadmath.0.dylib','libgcc_s.1.1.dylib')
    labels+=['locate-'+x for x in libraries]
    labels+=[action+'-'+name for name in (*libraries,'Dragon','white_tracking',
        'make_route_contract','white_fixture') for action in ('dependencies','rebind','sign','verify')]
    need(len(labels)==117 and len(set(labels))==117 and set(labels)==required|optional,
         'complete original 117-command recipe required')
    return labels


def scientific_overlay_order(manifest, changed):
    """Reconstruct the frozen dependency order from source bytes, never build trees."""
    spec=importlib.util.spec_from_file_location('prefix_binding_v3_depend',ROOT/'script/make_depend.py')
    deps=importlib.util.module_from_spec(spec);spec.loader.exec_module(deps)
    replacements={'src/prefix_control_kernel.f90':RUNTIME/'prefix_control_kernel.f90',
        'src/equation_diagnostic.f90':RUNTIME/'prefix_control_diagnostic.f90',
        'src/equation_kernel.f90':RUNTIME/'equation_kernel.f90'}
    rows=[r for r in manifest['sources'] if r['role']=='dragon_overlay']
    parsed={}
    for row in rows:
        name=row['path'];raw=changed[name] if name in changed else replacements.get(name,ROOT/name).read_bytes()
        need(len(raw)==row['size_bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],
             'overlay source bytes differ from scientific manifest')
        defined=set();used=set();destination=row['destination']
        for line in raw.decode(errors='replace').splitlines():
            if deps.is_comment(line,deps.is_fixed_form(destination)):continue
            line=line.split('!',1)[0];use=deps.USE_RE.match(line);module=deps.MODULE_RE.match(line)
            if use:
                value=use.group(1).lower()
                if value not in deps.INTRINSIC:used.add(value)
            elif module and module.group(1).lower()!='procedure':defined.add(module.group(1).lower())
        parsed[destination]=(defined,used)
    graph,_=deps.build_dep_graph(parsed)
    order=deps.topo_sort([r['destination'] for r in rows],graph)
    by_destination={r['destination']:'overlay-'+Path(r['object']).stem for r in rows}
    return [by_destination[name] for name in order]


def validate_reaped_cleanup(clean, pid, owner_pid):
    """A reaped child has relinquished its right to signal the former PID."""
    need(type(clean) is dict and clean.get('schema')=='A1B2A3_HOST_REAPING_V1' and
         clean.get('cleanup_complete') is True and clean.get('exit_status_observed') is True and
         clean.get('deadline_exceeded') is False and type(clean.get('events_dropped')) is int and clean['events_dropped']==0 and
         clean.get('watcher') is None,'independent complete cleanup required')
    child=clean.get('native')
    need(type(child) is dict and child.get('state')=='REAPED' and child.get('reaped') is True and
         child.get('ownership_valid') is False and child.get('exit_status_observed') is True and
         type(child.get('raw_status')) is int and child['raw_status']==0 and
         type(child.get('returncode')) is int and child['returncode']==0 and
         exact(child.get('pid'),pid) and exact(child.get('owner_pid'),owner_pid) and
         type(child.get('events_dropped')) is int and child['events_dropped']==0,
         'cleanup must contain exact raw reaping and relinquished signal ownership')
    groups=clean.get('group_observations')
    need(type(groups) is dict and set(groups)=={'native'} and
         groups['native'].get('state')=='ABSENT' and groups['native'].get('members')==[],
         'independent native process group absence required')
    return child


def validate_native_row(row, *, owner_started, worker):
    """A real, owned, raw wait plus group absence is required for every launch."""
    need(type(row) is dict and type(row.get('label')) is str and row['label'],
         'named native command receipt required')
    for field in ('pid','owner_pid'):
        need(type(row.get(field)) is int and row[field]>0,'exact native owner/PID required')
    need(row['pid']!=row['owner_pid'] and exact(row.get('owner_started'),owner_started),
         'original owner identity/clock required')
    need(type(row.get('launch_attempts')) is int and row['launch_attempts']==1,
         'exactly one native launch required')
    need(type(row.get('returncode')) is int and row['returncode']==0 and
         type(row.get('raw_status')) is int and row['raw_status']==0 and
         row.get('exit_status_observed') is True and row.get('timed_out') is False and
         row.get('error') is None,'observed native raw integer zero required')
    start=row.get('start_monotonic');end=row.get('end_monotonic');seconds=row.get('seconds')
    timeout=row.get('timeout_seconds')
    start_limit=300 if worker and row['label']=='resource-after' else 290
    need(finite(start) and finite(end) and owner_started<=start<owner_started+start_limit and
         start<=end<=owner_started+300,'native command outside original shared clock')
    need(finite(seconds) and end-start<=seconds+1e-6 and seconds<=end-start+.02,
         'native elapsed time does not include complete cleanup')
    need(finite(timeout) and 0<timeout<=290 and seconds<=timeout+2,
         'native command timeout/cleanup bound differs')
    if worker:need(timeout<=20 and seconds<=20,'worker exceeds original 20 second bound')
    argv=row.get('argv')
    need(type(argv) is list and argv and all(type(x) is str and x for x in argv) and
         Path(argv[0]).name not in ('Dragon','white_tracking','make_route_contract','white_fixture'),
         'compile-only literal command argv required')
    clean=row.get('cleanup')
    child=validate_reaped_cleanup(clean,row['pid'],row['owner_pid'])
    if row.get('raw_child') is not None:
        need(exact(row['raw_child'],child),'duplicate raw child evidence conflicts')
    cstart=clean.get('started_monotonic');deadline=clean.get('deadline_monotonic')
    need(finite(cstart) and finite(deadline) and start<=cstart<=end and
         cstart<=deadline<=owner_started+300 and end<=deadline,
         'cleanup must share the original owner deadline')
    return start,end


def validate_supervisor(report, preparation, manifest, *, recipe_rows, expected_workers,
                        overlay_order):
    """Pure validation against independently loaded persistent job plans."""
    need(type(report) is dict and report.get('schema')==GATE_SCHEMA and
         report.get('status')==GATE_STATUS,'complete low-resident supervisor receipt required')
    need(exact(report.get('limits'),LIMITS) and exact(report.get('paths'),PATHS) and
         preparation.get('control')=='hold-prefix' and exact(preparation.get('limits'),LIMITS) and
         exact(preparation.get('paths'),PATHS),'same-round original-limit hold-prefix scope required')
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
    rows=report.get('commands');workers=report.get('workers')
    labels=expected_label_order(manifest,overlay_order)
    need(type(rows) is list and len(rows)==117 and
         [r.get('label') for r in rows]==labels,'all 117 original commands in original order required')
    need(type(recipe_rows) is list and len(recipe_rows)==117 and
         [r.get('label') for r in recipe_rows]==labels,'persistent recipe must cover all original commands')
    need(type(workers) is list and workers and type(expected_workers) is list and
         len(workers)==len(expected_workers) and
         [r.get('label') for r in workers]==[r.get('label') for r in expected_workers],
         'exact persistent worker plan order required')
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
    return dict(commands=117,workers=len(workers),all_raw_exits_known=True,all_raw_exits_zero=True,
        all_children_reaped=True,shared_clock_seconds=300,work_deadline_seconds=290,
        worker_seconds_cap=20,serial_cleanup_verified=True,complete_original_recipe=True)


def persistent_doc(registry, expected, path=None):
    old.check_pin_shape(expected)
    need(Path(expected['path']).parent==CONTROL and
         (path is None or expected['path']==str(path)), 'same-round fixed control dependency required')
    return registry.doc(expected['path'],expected=expected)


def worker_summary(registry, row):
    expected=row.get('log');path=CONTROL/'worker-logs'/(row['label']+'.log')
    need(type(expected) is dict and expected.get('path')==str(path),
         'fixed durable worker stdout path required')
    value,pin=registry.doc(path,expected=expected)
    need(pin['size_bytes']<16384 and type(value) is dict,'bounded exact worker stdout required')
    return value,pin


def independent_recipe(registry, manifest, changed, preparation, candidate, adapter):
    """Recompute literal jobs from frozen source and copied real otool output."""
    labels=scientific_overlay_order(manifest,changed)
    by_label={'overlay-'+Path(r['object']).stem:r for r in manifest['sources'] if r['role']=='dragon_overlay'}
    build=Path(PATHS['build']);tools=preparation['tool_aliases']
    order=[str(build/'source'/by_label[label]['destination']) for label in labels]
    jobs=adapter.metadata_jobs(tools,build)+adapter.compilation_jobs(manifest,tools,build,order,tools['python'])
    for index,name in enumerate(adapter.RUNTIME_ORDER):
        job=adapter.dependency_job(tools,build,index);jobs.append(job)
        p=registry.add(Path(candidate)/'logs'/(job['label']+'.log'))
        need(p['size_bytes']<old.MIB,'bounded copied native dependency output required')
        raw=Path(p['path']).read_bytes()
        need(hashlib.sha256(raw).hexdigest()==p['sha256'],'copied dependency output changed')
        jobs.extend(adapter.closure_jobs(tools,build,index,raw.decode(errors='replace')))
    need([job['label'] for job in jobs]==expected_label_order(manifest,labels),
         'source/actual dependency output did not yield the full original recipe')
    return jobs,labels,order


def resource_evidence(registry, gate, preparation, resources):
    reports=gate.get('resource_report_pins')
    need(type(reports) is dict and set(reports)=={'before','after'},'both complete resource reports required')
    workers=gate['workers'];expected_workers=[];result={}
    for phase,row in zip(('before','after'),(workers[0],workers[-1])):
        label='resource-'+phase
        need(row.get('label')==label and row.get('role')=='resource-audit' and row.get('stage')==phase,
             'fixed ordered resource audit worker scope required')
        report,pin=persistent_doc(registry,reports[phase],resources.audit_report_path(phase))
        same_pin(row['report_pin'],pin)
        resources.validate_audit_report(report,phase,gate['owner_started'],gate['source_pins'])
        same_pin(report['launch_pin'],gate['build_claim_pin'])
        need(exact(report.get('owner_pid'),gate.get('owner_pid')),'resource report build owner differs')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/('RESOURCE_'+phase.upper()+'_JOB.json.gz'))
        same_pin(row['request_pin'],jp)
        expected=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(Path(resources.__file__).absolute()),'audit','--phase',phase,'--owner-start',repr(gate['owner_started'])],
            cwd=str(CONTROL),timeout_seconds=20)
        need(exact(job,expected),'resource audit job differs from fixed read-only invocation')
        summary,logpin=worker_summary(registry,row)
        need(summary.get('status')=='PASS_READONLY_RESOURCE_AUDIT' and summary.get('phase')==phase and
             exact(summary.get('owner_started'),gate['owner_started']) and
             summary.get('source_closure_sha256')==hashlib.sha256(old.canonical(gate['source_pins'])).hexdigest() and
             exact(summary.get('forecast'),report['resources']['forecast']),
             'actual resource stdout differs from full retained report')
        same_pin(summary['report_pin'],pin)
        same_pin(summary['launch_pin'],gate['build_claim_pin'])
        need(exact(summary.get('owner_pid'),gate.get('owner_pid')) and summary.get('transport_started') is False,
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
        need(request.get('schema')==REQUEST_SCHEMA and request.get('stage')==stage and
             exact(request.get('owner_start'),gate['owner_started']) and exact(request.get('paths'),PATHS) and
             exact(request.get('tools'),dict(aliases=preparation['tool_aliases'],pins=preparation['tool_pins'])),
             'request identity, shared clock or source scope differs')
        same_pin(request['preparation_pin'],preparation_pin)
        same_pin(request['build_claim_pin'],gate['build_claim_pin'])
        need(exact(request.get('state_pin'),previous_state_pin),'worker state chain is not exact')
        completed,completed_pin=persistent_doc(registry,request['completed_commands_pin'],
            CONTROL/f'COMMANDS_{serial:02d}.json.gz')
        need(exact(completed,gate['commands'][:len(issued)]),'worker did not consume exact completed command prefix')
        need(request.get('bundle_path')==str(CONTROL/f'BUNDLE_{serial:02d}.json.gz') and
             request.get('state_path')==str(CONTROL/f'STATE_{serial:02d}.json.gz'),
             'fixed exclusive bundle/state publication paths required')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/f'WORKER_JOB_{serial:02d}.json.gz')
        expected_job=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(RUNTIME/'prefix_control_build_v3.py'),'--request-pin',old.canonical(rp).decode()],
            cwd=str(CONTROL),timeout_seconds=20)
        need(exact(job,expected_job),'worker invocation is not its exact persistent request')
        worker_jobs.append(dict(**job,original_recipe_argv=job['argv'],plan_pin=row['plan_pin'],plan_index=0))
        bundle,bundle_pin=persistent_doc(registry,bp,request['bundle_path'])
        same_pin(row['report_pin'],bundle_pin)
        need(bundle.get('schema')==BUNDLE_SCHEMA and bundle.get('status')=='PASS_PREFIX_BUILD_WORKER' and
             bundle.get('stage')==stage and exact(bundle.get('owner_start'),gate['owner_started']) and
             bundle.get('source_manifest_sha256')==preparation['source_manifest_sha256'],
             'worker output bundle scope or shared clock differs')
        same_pin(bundle['request_pin'],request_pin)
        summary,logpin=worker_summary(registry,row)
        need(summary.get('status')=='PASS_PREFIX_BUILD_WORKER' and summary.get('stage')==stage and
             exact(summary.get('next_stage'),bundle.get('next_stage')) and
             summary.get('transport_executed') is False and summary.get('initialization_executed') is False,
             'actual build worker stdout differs from complete bundle')
        same_pin(summary['bundle_pin'],bundle_pin)
        new_jobs=bundle.get('jobs')
        need(type(new_jobs) is list and exact(new_jobs,jobs[len(issued):len(issued)+len(new_jobs)]),
             'worker argv does not match independently reconstructed frozen recipe')
        # Exact phase sizes prevent a worker from moving compilation before
        # metadata/resource completion or issuing jobs after finalization.
        count=9 if serial==0 else 80 if serial==1 else 1 if serial==2 else (
            3 if serial<17 and serial%2==1 else 1 if serial<16 else 0)
        need(len(new_jobs)==count,'compiler job bundle phase cardinality differs')
        for index,planned in enumerate(new_jobs):
            recipe_rows.append(dict(**planned,plan_pin=bp,plan_index=index))
        issued.extend(new_jobs)
        state,state_pin=persistent_doc(registry,bundle['state_pin'],request['state_path'])
        history.append(dict(stage=stage,request_pin=rp,completed_commands_pin=request['completed_commands_pin'],
                            previous_state_pin=previous_state_pin))
        need(state.get('schema')=='SPOT_PREFIX_BUILD_WORKER_STATE_V3' and
             exact(state.get('owner_start'),gate['owner_started']) and exact(state.get('paths'),PATHS) and
             state.get('source_manifest_sha256')==preparation['source_manifest_sha256'] and
             exact(state.get('issued_jobs'),issued) and exact(state.get('stage_history'),history) and
             exact(state.get('order'),order) and exact(state.get('env'),bundle.get('env')) and
             exact(state.get('next_stage'),stages[serial+1] if serial+1<len(stages) else None) and
             exact(bundle.get('next_stage'),state.get('next_stage')),'full worker state chain differs')
        same_pin(state['preparation_pin'],preparation_pin)
        same_pin(state['build_claim_pin'],gate['build_claim_pin'])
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
    need(len(issued)==117,'exact complete recipe closure required')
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


def collect(*, candidate, gate_report, gate_tool_return, preparation_receipt, check):
    """Build a complete persistent closure after all native work has stopped."""
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'Python -B -s -S required before read-only binding')
    sys.path[:0]=[str(FOLDER),str(RUNTIME)]
    import a1b2a3_equation_closeout_repair as repair
    sys.addaudithook(repair.ban_process)
    import prefix_control_build as builder
    import prefix_control_build_v3 as adapter
    import a1b2a3_prefix_lowmem_resources as resources
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    need(str(candidate)==PATHS['candidate'] and str(preparation_receipt)==str(CONTROL/'PREPARATION.json.gz') and
         str(gate_report)==str(CONTROL/'BUILD_GATE.json.gz'), 'fixed new low-resident binding paths required')
    preparation,preppin=registry.doc(preparation_receipt)
    resources.validate_preparation_receipt(preparation,check=check)
    for field in ('authorization_pin','resource_report_pin'):
        registry.doc(preparation[field]['path'],expected=preparation[field])
    for field in ('report_pin','tool_return_pin'):
        p=preparation['regression'][field];registry.doc(p['path'],expected=p)
    gate,gatepin=registry.doc(gate_report)
    tool,toolpin=registry.doc(gate_tool_return)
    terminal=validate_build_terminal(tool,gatepin,gate)
    same_pin(gate['preparation_pin'],preppin)
    claim,claimpin=persistent_doc(registry,gate['build_claim_pin'],CONTROL/'BUILD_LAUNCH.json.gz')
    need(claim.get('schema')=='SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1' and
         exact(claim.get('owner_started'),gate['owner_started']) and
         type(claim.get('owner_pid')) is int and claim['owner_pid']>0 and claim['owner_pid']==gate.get('owner_pid') and
         exact(claim.get('limits'),LIMITS) and exact(claim.get('paths'),PATHS) and
         claim.get('transport_started') is False,'same-build nontransport launch identity required')
    same_pin(claim['preparation_pin'],preppin)
    candidate_facts,manifest,buildreport=old.candidate_closure(registry,candidate,builder)
    same_pin(gate['candidate_manifest_pin'],candidate_facts['candidate_manifest_pin'])
    need(exact(gate['commands'],buildreport['commands']) and
         gate.get('source_manifest_sha256')==preparation['source_manifest_sha256']==
         candidate_facts['derived_manifest_sha256'],'retained runtime and complete native receipt differ')
    _,changed,_=builder.source_plan('hold-prefix')
    jobs,overlay,order=independent_recipe(registry,manifest,changed,preparation,candidate,adapter)
    audit_evidence,audit_jobs=resource_evidence(registry,gate,preparation,resources)
    recipe_rows,worker_jobs,compiler_closure,final_state=compiler_evidence(registry,gate,preparation,preppin,
        jobs=jobs,order=order)
    need(exact(final_state['report'],buildreport),'final worker state and retained candidate report differ')
    facts=validate_supervisor(gate,preparation,manifest,recipe_rows=recipe_rows,
        expected_workers=[audit_jobs[0],*worker_jobs,audit_jobs[1]],overlay_order=overlay)
    need(all(row['owner_pid']==claim['owner_pid'] for row in (*gate['commands'],*gate['workers'])),
         'native children do not belong to the exact build claim owner')
    for path,p in gate['source_pins'].items():
        need(path==p['path'],'source map path differs');registry.add(path,expected=p,source=True)
    required={str(Path(__file__).absolute()),str(Path(__file__).with_name('test_a1b2a3_prefix_control_binding_v3.py')),
        str(RUNTIME/'prefix_control_supervisor.py'),str(RUNTIME/'prefix_control_build_v3.py'),str(Path(resources.__file__).absolute())}
    need(required<=set(gate['source_pins']),'current binding/supervisor/worker/resource sources not admitted')
    tool_roles={}
    for role,p in gate['tool_pins'].items():
        tool_roles[role]=registry.add(p['path'],expected=p,tool=True)
        need(str(Path(gate['tool_aliases'][role]).resolve(strict=True))==p['path'],'authorized tool alias changed')
    toolchain=old.toolchain_closure(registry,buildreport)
    need(Path(sys.executable).resolve()==Path(tool_roles['python']['path']).resolve(),'current Python differs')
    need(all(os.environ.get(k)=='1' for k in repair.THREAD_ENV),'single-thread binding environment required')
    prior,priorpin=registry.doc(old.PREVIOUS/'PREFLIGHT.json.gz')
    prior_tool,prior_tool_pin=registry.doc(old.PREVIOUS/'PREFLIGHT_TOOL_RETURN.json')
    old.closed_tool(prior_tool,priorpin,prior.get('status'))
    need(priorpin['sha256']=='eb2f62fbdeeeb1f449c204a789dc9915a53cb916c2c572befe8940626dda43ed' and
         prior['status']=='PASS_OFFLINE_CANDIDATE_PREFLIGHT_NOT_ADMITTED','frozen offline qualification differs')
    for path,p in prior['source_pins'].items():registry.add(path,expected=p,source=True)
    for p in prior['evidence_inventory'].values():registry.add(p['path'],expected=p)
    saved,savedpin=registry.doc(repair.C/'READONLY_REPAIR_VERIFIED.json.gz')
    need(savedpin['sha256']=='7096f75de159b9eaedc877f9d119c5420ca96e13c750ccd1b6fde68073c3e6c6',
         'frozen saved-state closure differs')
    for field in ('anchors','old_control_evidence_pins','original_input_pins','staged_input_pins'):
        for p in saved[field].values():registry.add(p['path'],expected=p)
    plan=repair.load(saved['anchors']['EXECUTION_PLAN.json.gz'],check)
    closeout=repair.load(saved['anchors']['READONLY_CLOSEOUT.json.gz'],check)
    saved_stage=repair.verify_saved_stage(plan,closeout,check)
    for p in (*plan['input_pins'].values(),*plan['staged_input_pins'].values(),plan['deck_pin'],
              *closeout['output_pins'].values()):registry.add(p['path'],expected=p)
    for module in tuple(sys.modules.values()):
        name=getattr(module,'__file__',None)
        if name:
            path=Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix=='.py':registry.add(path,source=True)
    registry.recheck()
    need(old.candidate_entries(candidate,check)==candidate_facts['entries'],'candidate entries changed during binding')
    need(os.getuid()==os.geteuid(),'unexpected effective user identity')
    return dict(schema=SCHEMA,status=STATUS,limits=LIMITS,qualification=QUALIFICATION,
        candidate=candidate_facts,gate_report_pin=gatepin,gate_tool_return_pin=toolpin,
        preparation_receipt_pin=preppin,build_claim_pin=claimpin,
        authorization_pin=preparation['authorization_pin'],resource_report_pin=preparation['resource_report_pin'],
        regression_evidence=preparation['regression'],actual_build_terminal=terminal,
        resource_audit_evidence=audit_evidence,compiler_evidence=compiler_closure,
        actual_build=dict(**{key:terminal['final_observation'][key] for key in
            ('elapsed_seconds','finished_monotonic','peak_process_tree_bytes','sampled_tree_peak_bytes',
             'conservative_hwm_sum_bytes','supervisor_peak_rss_bytes')},
            publication_complete=True,gate_snapshot={key:gate[key] for key in
            ('elapsed_seconds','finished_monotonic','peak_process_tree_bytes','sampled_tree_peak_bytes',
             'conservative_hwm_sum_bytes','supervisor_peak_rss_bytes')},**facts),
        prior_offline_report_pin=priorpin,prior_offline_tool_pin=prior_tool_pin,saved_closure_pin=savedpin,
        saved_stage=saved_stage,original_input_pins=plan['input_pins'],staged_input_pins=plan['staged_input_pins'],
        deck_pin=plan['deck_pin'],saved_output_pins=closeout['output_pins'],source_pins=registry.sources,
        tool_pins=tool_roles,tool_aliases=gate['tool_aliases'],complete_build_toolchain=toolchain,
        environment=dict(python_executable=str(Path(sys.executable).resolve()),python_version=sys.version,
            uid=os.getuid(),euid=os.geteuid(),uname=list(os.uname()),threads={k:os.environ[k] for k in repair.THREAD_ENV}),
        live_dependency_pins=registry.pins,build_and_export_paths_are_archival_only=True,
        original_execution_status=repair.FAILURE,original_native_exit_code=None,
        original_native_exit_code_known=False,future_plan_or_transport_authorized=False)


def verify_binding(value,check):
    """Reconstruct the whole evidence closure, including full worker reports."""
    need(type(value) is dict and value.get('schema')==SCHEMA and value.get('status')==STATUS and
         exact(value.get('limits'),LIMITS) and exact(value.get('qualification'),QUALIFICATION),
         'current read-only binding qualification required')
    need(value.get('build_and_export_paths_are_archival_only') is True and
         value.get('future_plan_or_transport_authorized') is False and
         value.get('original_native_exit_code') is None and value.get('original_native_exit_code_known') is False,
         'unknown original exit or read-only qualification relabeled')
    current=collect(candidate=Path(value['candidate']['candidate_manifest_pin']['path']).parent,
        gate_report=value['gate_report_pin']['path'],gate_tool_return=value['gate_tool_return_pin']['path'],
        preparation_receipt=value['preparation_receipt_pin']['path'],check=check)
    need(exact(current,value),'published binding differs from independently reconstructed current closure')
    return dict(schema=SCHEMA+'_CHECK',status='PASS_READONLY_PREFIX_CONTROL_BINDINGS_CHECK',
        live_dependency_files=len(current['live_dependency_pins']),runtime_files=7,
        original_inputs=10,staged_inputs=10,resource_audit_reports=2,compiler_commands=117,
        full_resource_audits_rechecked=True,full_identity_and_sha_checked=True,
        complete_request_state_bundle_chain_rechecked=True,transport_started=False,
        initialization_started=False,execution_admitted=False,original_native_exit_code_known=False)
