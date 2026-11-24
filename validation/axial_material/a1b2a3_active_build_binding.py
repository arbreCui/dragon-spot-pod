"""Independent read-only binding for the active-loop complete build.

The old hold-prefix/GC receipts retain their own immutable scope.  They are
provenance, never a numerical qualification of this new forward runtime.
This module cannot launch a compiler, solver, initialization or process probe.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import sys

import a1b2a3_prefix_control_binding as old
import a1b2a3_prefix_control_binding_v4 as historical
ROOT=old.ROOT
FOLDER=old.FOLDER
RUNTIME=old.RUNTIME
import a1b2a3_active_build_resources as proposal
RESOURCE_PATHS=dict(proposal.PATHS)
PATHS={k:v for k,v in RESOURCE_PATHS.items() if k!='backup'}
CONTROL=Path(PATHS['control'])
MODE='first-forward-prefix-active-loop'
SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_READONLY_BINDINGS_V1'
STATUS='PASS_CURRENT_PREFIX_FORWARD_ACTIVE_BINDINGS_NO_TRANSPORT'
GATE_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_BUILD_SUPERVISOR_V1'
GATE_STATUS='PASS_COMPLETE_BUILD_NO_TRANSPORT'
REQUEST_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_BUILD_WORKER_REQUEST_V1'
BUNDLE_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_BUILD_JOB_BUNDLE_V1'
STATE_SCHEMA='SPOT_PREFIX_FORWARD_ACTIVE_BUILD_WORKER_STATE_V1'
WORKER_STATUS='PASS_PREFIX_FORWARD_BUILD_WORKER'
CANDIDATE_SCHEMA='SPOT_A1B2A3_PREFIX_FORWARD_ACTIVE_COMPILED_CANDIDATE_V1'
CANDIDATE_STATUS='PASS_COMPILE_ONLY_FORWARD_RUNTIME_NOT_ADMITTED'
LIMITS=dict(old.LIMITS)
CAPS=dict(fresh_bytes=53*2**27,source_bytes=336*2**20)
GC_POLICY=dict(ggc_min_expand=5,ggc_min_heapsize=4096)
THREADS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
         'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')
RUNTIME_NAMES=('Dragon','lib/libgcc_s.1.1.dylib','lib/libgfortran.5.dylib',
 'lib/libquadmath.0.dylib','make_route_contract','white_fixture','white_tracking')
QUALIFICATION=dict(readonly_admitted=True,transport_authorized=False,
 transport_started=False,initialization_started=False,execution_admitted=False,
 new_attempts_authorized=0,physics_qualified=False,numerical_equivalence_claimed=False,
 historical_results_modified=False,original_failure_receipts_preserved=True,
 historical_gc_copy_scope_unchanged=True,old_gc_proof_qualifies_new_forward_science=False,
 future_execution_requires_separate_plan_and_admission=True)
OLD_BINDING=ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-gc/packaging/BINDINGS.json.gz'
OLD_BINDING_SHA='65207799bc450cd1ad836143c8fe5b64c113e429945845c56a335fdecfe64487'
need=old.need
exact=old.exact
finite=old.finite
compact=old.compact
Registry=old.Registry
Refusal=old.Refusal
same_pin=historical.same_pin
validate_native_row=historical.validate_native_row


def environment():
    return dict(python_executable=str(Path(sys.executable).resolve()),python_version=sys.version,
        uid=os.getuid(),euid=os.geteuid(),uname=list(os.uname()),
        threads={name:os.environ.get(name) for name in THREADS})


def validate_environment(expected,actual):
    keys={'python_executable','python_version','uid','euid','uname','threads'}
    for value in (expected,actual):
        need(type(value) is dict and set(value)==keys,'complete current Host environment required')
        need(all(type(value[k]) is str and value[k].strip() for k in
            ('python_executable','python_version')) and Path(value['python_executable']).is_absolute(),
            'absolute current Python identity required')
        need(type(value['uname']) is list and len(value['uname'])==5 and
            all(type(x) is str and x for x in value['uname']),'full current uname required')
        need(all(type(value[k]) is int and value[k]>=0 for k in ('uid','euid')) and
            value['uid']==value['euid'],'same explicit current owner required')
        need(type(value['threads']) is dict and set(value['threads'])==set(THREADS) and
            all(type(v) is str and v=='1' for v in value['threads'].values()),'five single-thread caps required')
    need(exact(expected,actual),'new build/binding full Host identity differs')
    return actual


def phase_jobs(jobs):
    """The 18 persistent stages, derived from the actual seven otool outputs."""
    need(type(jobs) is list and 110<=len(jobs)<=117,'complete forward recipe size required')
    result=[jobs[:9],jobs[9:89]];cursor=89
    names=('libgfortran.5.dylib','libquadmath.0.dylib','libgcc_s.1.1.dylib',
           'Dragon','white_tracking','make_route_contract','white_fixture')
    for name in names:
        need(cursor<len(jobs) and jobs[cursor].get('label')=='dependencies-'+name,
             'exact runtime dependency order required')
        result.append(jobs[cursor:cursor+1]);cursor+=1
        count=3 if cursor<len(jobs) and jobs[cursor].get('label')=='rebind-'+name else 2
        group=jobs[cursor:cursor+count]
        labels=(['rebind-'+name] if count==3 else [])+['sign-'+name,'verify-'+name]
        need([row.get('label') for row in group]==labels,'complete ordered runtime signing required')
        result.append(group);cursor+=count
    need(cursor==len(jobs),'unexpected commands after complete runtime closure')
    result.extend([[],[]])
    need(len(result)==18,'complete worker phases required')
    return result


def validate_stage_completion(serial,state,bundle):
    """Signing closure precedes the final candidate, never a synthetic skip."""
    need(type(serial) is int and 0<=serial<18,'one exact persistent stage index')
    cursor=0 if serial<3 else min((serial-2)//2,7)
    phase='verified' if 3<=serial<=15 and serial%2 else 'dependencies'
    names=('lib/libgfortran.5.dylib','lib/libquadmath.0.dylib','lib/libgcc_s.1.1.dylib',
           'Dragon','white_tracking','make_route_contract','white_fixture')
    need(type(state.get('runtime_index')) is int and state['runtime_index']==cursor and
         state.get('runtime_phase')==phase,'exact verified runtime cursor required')
    report=state.get('report')
    need(type(report) is dict and type(report.get('runtime_files')) is dict and
         set(report['runtime_files'])==set(names[:cursor]),'only fully signed runtimes may enter state')
    need(report.get('status')==('PASS_SOURCE_BUILD_NO_TRANSPORT' if serial==17 else 'BUILDING'),
         'successful complete report may appear only after finalization')
    need(('candidate_manifest_pin' in bundle)==(serial==17),
         'candidate publication belongs only to final stage')


def validate_build_terminal(tool,report_pin,gate):
    return historical.validate_build_terminal(tool,report_pin,gate,schema=GATE_SCHEMA,status=GATE_STATUS)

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


def validate_accounting_scope(ledger):
    need(type(ledger) is dict and type(ledger.get('root_paths')) is list and
         len(ledger['root_paths'])==200 and all(type(p) is str for p in ledger['root_paths']) and
         len(set(ledger['root_paths']))==200 and
         all(path in ledger['root_paths'] for path in RESOURCE_PATHS.values()) and
         exact(ledger.get('resource_paths'),RESOURCE_PATHS) and
         exact(ledger.get('resource_envelopes'),proposal.PHYSICAL) and
         exact(ledger.get('source_resource_envelopes'),proposal.SOURCE),
         'independent five-role 200-root accounting closure required')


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
            str(RUNTIME/'prefix_forward_active_worker.py'),'--request-pin',old.canonical(rp).decode()],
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


def relative_name(name):
    need(type(name) is str and name and str(Path(name))==name and
         not Path(name).is_absolute() and '..' not in Path(name).parts,
         'normalized relative candidate name required')
    return name


def candidate_shape(candidate, manifest, changed, proof, preparation, protocol, qualification):
    """Check semantics independently of the build worker's own validator."""
    need(type(candidate) is dict and candidate.get('schema')==CANDIDATE_SCHEMA and
         candidate.get('status')==CANDIDATE_STATUS,'new compiled forward candidate required')
    need(exact(candidate.get('protocol'),protocol) and exact(candidate.get('qualification'),qualification),
         'forward protocol/compile-only qualification differs')
    need(candidate.get('temporary_build_tree_required') is False and
         candidate.get('build_report_temporary_paths_are_historical_only') is True,
         'temporary build/export trees must be archival only')
    need(exact(candidate.get('source_derivation'),proof) and
         exact(candidate.get('provenance_pins'),preparation['source_pins']),
         'forward derivation or full authorized provenance differs')
    inv=candidate.get('inventory')
    need(type(inv) is dict and inv,'full candidate inventory required')
    for name,p in inv.items():
        relative_name(name);old.check_pin_shape(p)
        need(p['path']==str(Path(PATHS['candidate'])/name),'candidate member path differs')
    need(len(manifest['sources'])==1487 and len({r['path'] for r in manifest['sources']})==1478,
         'full 1487-row/1478-source forward manifest required')
    need(len({Path(n).name for n in changed})==len(changed),'derived source basenames collide')
    return inv


def candidate_closure(registry, candidate, preparation):
    import prefix_forward_active_build as source
    import prefix_forward_active_recipe as recipe
    path=old.persistent_path(str(candidate),forbidden_roots=registry.forbidden_roots)
    need(str(path)==PATHS['candidate'],'fixed new forward candidate required')
    value,cp=registry.doc(path/'candidate_manifest.json')
    manifest,changed,proof=source.source_plan(MODE)
    inv=candidate_shape(value,manifest,changed,proof,preparation,source.protocol(MODE),
        dict(source.QUALIFICATION,compilation_executed=True))
    report,rp=registry.doc(path/'build_report.json')
    need(report.get('status')=='PASS_SOURCE_BUILD_NO_TRANSPORT' and
         report.get('mode')==MODE and exact(report.get('protocol'),source.protocol(MODE)) and
         report.get('transport_executed') is False and
         report.get('historical_binary_byte_identical_claim') is False and
         report.get('no_new_cross_path_object_equivalence_claim') is True,
         'complete new compile-only forward report required')
    digest=hashlib.sha256(recipe.canonical(manifest)).hexdigest()
    need(report.get('source_manifest',{}).get('sha256')==digest==preparation['source_manifest_sha256'],
         'authorized and actual forward manifests differ')
    base=registry.add(RUNTIME/'build.py',source=True)
    need(report.get('builder',{}).get('path')==str(Path(PATHS['export'])/'runtime/a1b2a3/build.py') and
         all(report['builder'].get(k)==base[k] for k in ('size_bytes','sha256')),
         'exported builder bytes differ from persistent base builder')
    need(type(report.get('runtime_files')) is dict and set(report['runtime_files'])==set(RUNTIME_NAMES),
         'seven complete runtime files required')
    expected=set(RUNTIME_NAMES)|{'build_report.json','derived_manifest.json'}|{
        'derived_sources/'+Path(name).name for name in changed}
    rows=report.get('commands')
    need(type(rows) is list and 110<=len(rows)<=117,'complete actual command report required')
    for row in rows:
        log=row.get('log');need(type(log) is dict,'complete native command log pin required')
        name='logs/'+Path(log['path']).name
        need(log['path']==str(Path(PATHS['build'])/'logs'/(row['label']+'.log')) and
             name not in expected,'exact unique original native log path required')
        expected.add(name)
        historical.archival_pin(log) if 'identity' in log else need(set(log)==old.COMPACT_KEYS,'archived log pin shape')
        need(name in inv and all(inv[name][k]==log[k] for k in ('size_bytes','sha256')),
             'persistent command log differs from raw command receipt')
    need(set(inv)==expected,'exact runtime/source/report/log candidate inventory required')
    entries=old.candidate_entries(path,registry.check)
    directories={str(parent) for name in expected for parent in Path(name).parents if str(parent)!='.'}
    need({name for name,kind in entries if kind=='file'}==expected|{'candidate_manifest.json'} and
         {name for name,kind in entries if kind=='directory'}==directories,
         'candidate files or directories differ from exact inventory')
    files={name:registry.add(path/name,expected=p) for name,p in inv.items()}
    files['candidate_manifest.json']=cp
    need((path/'derived_manifest.json').read_bytes()==recipe.canonical(manifest),
         'persistent exact forward manifest bytes differ')
    replacements={'src/equation_kernel.f90':RUNTIME/'equation_kernel.f90',
        'src/equation_diagnostic.f90':RUNTIME/'prefix_forward_diagnostic.f90',
        'src/prefix_forward_kernel.f90':RUNTIME/'prefix_forward_kernel.f90',
        'src/prefix_forward_step.f90':RUNTIME/'prefix_forward_step.f90'}
    for row in manifest['sources']:
        name=relative_name(row['path']);p=registry.add(replacements.get(name,ROOT/name),source=True)
        if name in changed:
            raw=changed[name]
            need(len(raw)==row['size_bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'] and
                 (path/'derived_sources'/Path(name).name).read_bytes()==raw,'exact derived source bytes differ')
        else:
            need((p['size_bytes'],p['sha256'])==(row['size_bytes'],row['sha256']),
                 'original full manifest source differs')
    for name,p in report['runtime_files'].items():
        need(p.get('path')==str(Path(PATHS['build'])/'runtime'/name) and
             (p['size_bytes'],p['sha256'])==(files[name]['size_bytes'],files[name]['sha256']),
             'persisted runtime bytes differ from actual built output')
    for path,p in preparation['source_pins'].items():registry.add(path,expected=p,source=True)
    return dict(candidate_manifest_pin=cp,build_report_pin=rp,files=files,entries=entries,
        runtime_pins={name:files[name] for name in RUNTIME_NAMES},source_rows=len(manifest['sources']),
        unique_source_files=len({r['path'] for r in manifest['sources']}),source_derivation=proof,
        derived_manifest_sha256=digest,temporary_build_paths_read=False),manifest,changed,report


def independent_recipe(registry,preparation,candidate):
    import prefix_forward_active_recipe as recipe
    plan=recipe.plan(preparation['tool_aliases'],PATHS['build'],preparation['tool_aliases']['python'],mode=MODE)
    jobs=[*plan['metadata_jobs'],*plan['compilation_jobs']]
    for index,step in enumerate(plan['runtime_steps']):
        job=step['dependency_job'];jobs.append(job)
        p=registry.add(Path(candidate)/'logs'/(job['label']+'.log'))
        need(p['size_bytes']<old.MIB,'bounded persistent otool output required')
        raw=Path(p['path']).read_bytes()
        need(hashlib.sha256(raw).hexdigest()==p['sha256'],'otool receipt changed while reading')
        jobs.extend(recipe.closure_jobs(preparation['tool_aliases'],PATHS['build'],index,raw.decode('utf-8')))
    phase_jobs(jobs)
    order=[str(Path(PATHS['build'])/'source'/name) for name in plan['topology']['overlay_order']]
    return jobs,order,plan


def complete_toolchain(registry,report,preparation,candidate):
    """Close compiler/SDK aliases against the copied actual metadata stdout."""
    import shutil
    base={'fc','cc','make','cpp','ar','otool','install_name_tool','codesign','xcrun'}
    backends={'f951','cc1','collect2','ld','as'}
    table=report.get('toolchain')
    need(type(table) is dict and set(table)==base|backends|{
        'compiler_path','assembler_clang','sdk_path','sdk_settings'},'complete compiler/backend/SDK roles required')
    def output(label):
        path=Path(candidate)/'logs'/(label+'.log');p=registry.add(path)
        need(p['size_bytes']<old.MIB,'bounded actual tool metadata output required')
        raw=path.read_bytes();need(hashlib.sha256(raw).hexdigest()==p['sha256'],'metadata stdout drift')
        return raw.decode('utf-8',errors='replace')
    for role in base:
        need(table[role].get('path')==preparation['tool_aliases'][role] and
             all(table[role].get(k)==preparation['tool_pins'][role][k] for k in ('size_bytes','sha256')),
             'primary compiler metadata differs from admitted tool')
    for role in ('fc','cc','make'):
        need(table[role].get('version')==output(role+'-version'),'actual tool version stdout differs')
    path=table.get('compiler_path');need(type(path) is str and path,'literal compiler search path required')
    for role in backends:
        alias=output('fc-'+role).strip()
        need(alias and '\n' not in alias and '\r' not in alias,'single actual backend pathname required')
        resolved=Path(alias) if Path(alias).is_absolute() else Path(shutil.which(alias,path=path) or '')
        need(resolved.is_absolute() and str(resolved.resolve(strict=True))==table[role]['path'],
             'actual compiler backend alias differs')
    sdk=output('sdk-path').strip()
    need(sdk==table['sdk_path'] and Path(sdk).is_absolute() and
         str((Path(sdk)/'SDKSettings.json').resolve(strict=True))==
         str(Path(table['sdk_settings']['path']).resolve(strict=True)),'actual SDK settings alias differs')
    clang=shutil.which('clang',path=path)
    need(clang is not None and str(Path(clang).resolve(strict=True))==table['assembler_clang']['path'],
         'assembler clang alias differs')
    aliases=report.get('compiler_runtime_library_aliases')
    need(type(aliases) is dict and set(aliases)=={'libgfortran.5.dylib','libquadmath.0.dylib','libgcc_s.1.1.dylib'},
         'all three actual runtime library aliases required')
    for name,alias in aliases.items():
        need(output('locate-'+name).strip()==alias and
             str(Path(alias).resolve(strict=True))==report['compiler_runtime_libraries'][name]['path'],
             'actual compiler library locate alias differs')
    result=old.toolchain_closure(registry,report)
    need(len(result['pins'])==19 and len(result['alias_resolutions'])==19,'all 19 toolchain roles required')
    return result


def history_closure(registry):
    """Preserve old exact identities and consumed execution evidence as history."""
    value,pin=registry.doc(OLD_BINDING)
    need(pin['sha256']==OLD_BINDING_SHA and value.get('schema')=='SPOT_PREFIX_CONTROL_READONLY_BINDINGS_V5',
         'frozen original packaging binding required')
    need(value.get('status')=='PASS_CURRENT_PREFIX_CONTROL_BINDINGS_NO_TRANSPORT' and
         len(value['original_input_pins'])==10 and len(value['staged_input_pins'])==10 and
         len(value['saved_output_pins'])==14,'complete original 10/10/14 saved-state scope required')
    tools={p['path'] for p in value['tool_pins'].values()}|{
        p['path'] for p in value['complete_build_toolchain']['pins'].values()}
    for path,p in value['live_dependency_pins'].items():
        need(path==p['path'],'historical dependency map key differs')
        registry.add(path,expected=p,tool=path in tools,source=path in value['source_pins'])
    for row in value['complete_build_toolchain']['alias_resolutions']:
        need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'],'historical alias differs')
    facts=historical.scientific_saved_closure(registry)
    root=ROOT/'validation/artifacts/a1b2a3-prefix-plan-20261029'
    entries=old.candidate_entries(root,registry.check)
    pins={name:registry.add(root/name) for name,kind in entries if kind=='file'}
    need(pins['EXECUTION_CLAIM.json']['sha256']=='755d020d5da917c37139de261f8a8803c465a571220733e11a54d46ad57c4816' and
         pins['EXECUTION_RESULT.json.gz']['sha256']=='453b6c90445946267d1a9b8dcad0f096a8d6f46f8389b5b23650e08198582f23',
         'original consumed prefix claim and result must be preserved unchanged')
    result,_=registry.doc(root/'EXECUTION_RESULT.json.gz',expected=pins['EXECUTION_RESULT.json.gz'])
    need(result.get('status')=='BOUNDED_TRIAL_CLOSED_NO_RETRY' and result.get('native_attempted') is True and
         result.get('retry_performed') is False and result.get('transport_started') is True,
         'historical consumed transport attempt must not be relabeled')
    plan,_=registry.doc(result['plan_pin']['path'],expected=result['plan_pin'])
    need(len(plan['input_pins'])==len(plan['staged_input_pins'])==10,'complete saved prefix inputs required')
    prefix_saved={}
    for p in (*plan['input_pins'].values(),*plan['staged_input_pins'].values(),plan['deck_pin'],
              result['analysis_pin'],result['log_pin']):
        prefix_saved[p['path']]=registry.add(p['path'],expected=p)
    need(old.candidate_entries(root,registry.check)==entries,'historical control inventory changed')
    return dict(original_binding_pin=pin,original_environment=value['environment'],
        original_input_pins=value['original_input_pins'],staged_input_pins=value['staged_input_pins'],
        saved_output_pins=value['saved_output_pins'],deck_pin=value['deck_pin'],saved_stage=facts,
        original_execution_status=value['original_execution_status'],original_native_exit_code=None,
        original_native_exit_code_known=False,consumed_prefix_claim_pin=pins['EXECUTION_CLAIM.json'],
        saved_prefix_result_pin=pins['EXECUTION_RESULT.json.gz'],prefix_control_pins=pins,
        saved_prefix_dependency_pins=prefix_saved,saved_prefix_status=result['status'],
        prefix_control_entries=entries,historical_failure_receipts_unchanged=True,
        old_claim_reusable=False,old_gc_scope_promoted=False)


FORWARD_CONTROL=ROOT/'validation/artifacts/a1b2a3-prefix-forward-execution-20261031-02'
FORWARD_OUTPUT=ROOT/'validation/artifacts/a1b2a3-prefix-forward-test-20261031'
FORWARD_EVIDENCE={
    'plan':(FORWARD_CONTROL/'EXECUTION_PLAN.json.gz','f08e3a7c9092a0aa14b6ff04d0a486cef81822f65152a0e8a93a8e0e97290ae8'),
    'result':(FORWARD_CONTROL/'EXECUTION_RESULT.json.gz','c0aac4e8d15912a55688cdbf4db47ed014be55854169b089e06a77c723d68246'),
    'claim':(FORWARD_CONTROL/'EXECUTION_CLAIM.json','bb9eb16dd9812c49f7850df01ec1e32d264412c4aa52a13b6f64b65046014b58'),
    'log':(FORWARD_OUTPUT/'axial.log','4c594f5c540524df1e928fd46b119b8c3bfa86752622f45ed1b02cdbd2d2cb06'),
    'context':(FORWARD_OUTPUT/'context/_main001','518da0e668efb22bfe1feb0f50f61f18a26e781b5af9427c6b6ad68e1610b13d'),
    'process':(FORWARD_OUTPUT/'EXECUTION_PROCESS_EVIDENCE.json.gz','bb88ab42de3f7bd9a6101797144635a39a8e5fb94b547d30713a58f86bacecee'),
}


def validate_forward_failure(plan,result,pins):
    """Preserve the consumed failed run without replacing its null field."""
    need(type(pins) is dict and set(pins)==set(FORWARD_EVIDENCE),'all frozen forward evidence required')
    for name,(path,digest) in FORWARD_EVIDENCE.items():
        p=pins[name];old.check_pin_shape(p)
        need(p['path']==str(path) and p['sha256']==digest,'frozen forward evidence changed: '+name)
    need(type(result) is dict and result.get('status')=='STOPPED_DIAGNOSTIC_FAILURE_NO_RETRY' and
         'transport_started' in result and result['transport_started'] is None,
         'original failed result and unknown field must remain exact')
    need(type(plan) is dict and plan.get('mode')=='first-forward-prefix' and
         plan.get('output_path')==str(FORWARD_OUTPUT) and
         plan.get('context_path')==str(FORWARD_OUTPUT/'context') and
         plan.get('claim_path')==str(FORWARD_CONTROL/'EXECUTION_CLAIM.json'),
         'original consumed forward scope differs')
    inputs,staged=plan.get('input_pins'),plan.get('staged_input_pins')
    need(type(inputs) is dict and type(staged) is dict and len(inputs)==10 and
         set(inputs)==set(staged),'all ten original and staged initialization files required')
    for name,p in inputs.items():
        old.check_pin_shape(p);old.check_pin_shape(staged[name])
        need(all(p[k]==staged[name][k] for k in ('size_bytes','sha256')) and
             p['path']!=staged[name]['path'] and
             staged[name]['path']==str(FORWARD_OUTPUT/'context'/name),
             'original/staged initialization byte identity differs')
    need(type(plan.get('source_pins')) is dict and len(plan['source_pins'])==197,
         'all frozen forward sources required')
    return dict(status=result['status'],original_transport_started_field=None,
        observed_transport_preserved_separately=True,scientific_status='INDETERMINATE',
        old_claim_reusable=False,new_attempts_authorized=0,
        context_main_is_new_run_output_not_initialization=True,
        original_failure_receipts_unchanged=True)


def forward_failure_closure(registry):
    pins={name:registry.add(path) for name,(path,_) in FORWARD_EVIDENCE.items()}
    plan,_=registry.doc(FORWARD_EVIDENCE['plan'][0],expected=pins['plan'])
    result,_=registry.doc(FORWARD_EVIDENCE['result'][0],expected=pins['result'])
    facts=validate_forward_failure(plan,result,pins)
    dependencies={}
    for p in (*plan['input_pins'].values(),*plan['staged_input_pins'].values(),
              plan['deck_pin'],plan['runtime_pin'],*plan['runtime_library_pins'].values()):
        dependencies[p['path']]=registry.add(p['path'],expected=p)
    for name,p in plan['source_pins'].items():
        need(name==p['path'],'frozen source map differs')
        dependencies[name]=registry.add(name,expected=p,source=True)
    return dict(**facts,evidence_pins=pins,dependency_pins=dependencies,
        original_input_pins=plan['input_pins'],staged_input_pins=plan['staged_input_pins'],
        initialization_files=10,staged_initialization_files=10)


def preparation_dependency_closure(registry,preparation):
    """Register the newly persistent baseline and both independent archives."""
    resources,rp=registry.doc(preparation['resource_report_pin']['path'],
        expected=preparation['resource_report_pin'])
    baseline_pin=resources['retained_resources']['baseline_pin']
    need(baseline_pin['path']==str(CONTROL/'RETAINED_BASELINE.json.gz'),
         'same-scope complete retained baseline required')
    baseline,bp=registry.doc(baseline_pin['path'],expected=baseline_pin)
    same_pin(baseline['authorization_pin'],preparation['authorization_pin'])
    need(baseline['authorization_pin']['path']==str(CONTROL/'RESOURCE_AUTHORIZATION.json.gz') and
         exact(baseline['source_pins'],preparation['source_pins']),
         'baseline current authorization/source closure differs')
    _,ap=registry.doc(baseline['authorization_pin']['path'],expected=baseline['authorization_pin'])
    backup=Path(RESOURCE_PATHS['backup']);proofs={}
    for name,value,retention_name,archive_name in (
        ('pending',baseline['pending_backup'],'PENDING_RETENTION.json.gz','PENDING_EVIDENCE_SUPPLEMENT.tar.xz'),
        ('implementation',preparation['implementation_backup'],'IMPLEMENTATION_RETENTION_02.json.gz','IMPLEMENTATION_SUPPLEMENT_02.tar.xz')):
        retention=value['retention_pin'];archive=value['archive_pin']
        old.check_pin_shape(retention);old.check_pin_shape(archive)
        need(retention['path']==str(backup/retention_name) and
             Path(archive['path']).parent==backup and
             (archive_name is None or archive['path']==str(backup/archive_name)),
             'persistent backup dependency escaped its independent root')
        _,retention_pin=registry.doc(retention['path'],expected=retention)
        archive_pin=registry.add(archive['path'],expected=archive)
        proofs[name]=dict(retention_pin=retention_pin,archive_pin=archive_pin)
    return dict(resource_report_pin=rp,baseline_pin=bp,authorization_pin=ap,backups=proofs)


def collect(*,candidate,gate_report,gate_tool_return,preparation_receipt,check):
    """Childless complete independent readback; does not write a PLAN or claim."""
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'Python -B -s -S required for readonly binding')
    sys.path[:0]=[str(FOLDER),str(RUNTIME)]
    import a1b2a3_equation_closeout_repair as repair
    sys.addaudithook(repair.ban_process)
    import a1b2a3_active_build_preparation as preparation_module
    need(str(candidate)==PATHS['candidate'] and str(gate_report)==str(CONTROL/'BUILD_GATE.json.gz') and
         str(gate_tool_return)==str(CONTROL/'BUILD_GATE_TOOL_RETURN.json') and
         str(preparation_receipt)==str(CONTROL/'PREPARATION_BUILD.json.gz'),'fixed complete new binding scope required')
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    preparation,preppin=registry.doc(preparation_receipt)
    preparation_module.validate_preparation_receipt(preparation,check=check)
    need(len(preparation['source_pins'])==212,'exact new 212-source binding implementation closure')
    validate_environment(preparation['environment'],environment())
    need(preparation['operation']=='build' and preparation['control']==MODE and
         exact(preparation['paths'],PATHS) and exact(preparation['resource_caps'],CAPS) and
         exact(preparation.get('resource_paths'),RESOURCE_PATHS),
         'this round authorized forward build required')
    for field in ('authorization_pin','resource_report_pin','gc_qualification_pin','copy_qualification_pin',
                  'installed_libraries_pin'):
        registry.doc(preparation[field]['path'],expected=preparation[field])
    for field in ('report_pin','tool_return_pin'):
        p=preparation['regression'][field];registry.doc(p['path'],expected=p)
    durable_preparation=preparation_dependency_closure(registry,preparation)
    gate,gp=registry.doc(gate_report);tool,tp=registry.doc(gate_tool_return)
    terminal=validate_build_terminal(tool,gp,gate)
    same_pin(gate['preparation_pin'],preppin)
    claim,claimpin=persistent_doc(registry,gate['build_claim_pin'],CONTROL/'BUILD_LAUNCH.json.gz')
    preparation_module.validate_launch(claim,operation='build',owner_started=gate['owner_started'],
        owner_pid=gate['owner_pid'],preparation_pin=preppin)
    need(claim['source_closure_sha256']==preparation['source_closure_sha256'] and
         exact(claim['environment'],preparation['environment']),'launch/preparation current Host or source closure differs')
    facts,manifest,changed,buildreport=candidate_closure(registry,candidate,preparation)
    for field in ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):
        same_pin(buildreport[field],preparation[field])
    need(exact(buildreport.get('gc_policy'),GC_POLICY),'actual compiler GC policy differs')
    same_pin(gate['candidate_manifest_pin'],facts['candidate_manifest_pin'])
    need(exact(gate['commands'],buildreport['commands']) and
         gate['source_manifest_sha256']==preparation['source_manifest_sha256']==facts['derived_manifest_sha256'],
         'actual complete report and copied candidate disagree')
    jobs,order,recipe=independent_recipe(registry,preparation,candidate)
    audits,audit_jobs=resource_evidence(registry,gate,preparation,preparation_module)
    recipe_rows,worker_jobs,chain,final_state=compiler_evidence(registry,gate,preparation,preppin,jobs=jobs,order=order)
    need(exact(final_state['report'],buildreport),'final worker state and complete retained report differ')
    native=validate_supervisor(gate,preparation,manifest,recipe_rows=recipe_rows,
        expected_workers=[audit_jobs[0],*worker_jobs,audit_jobs[1]],overlay_order=recipe['topology']['overlay_order'])
    need(all(row['owner_pid']==claim['owner_pid'] for row in (*gate['commands'],*gate['workers'])),
         'all children must share the exact original build claim owner')
    for path,p in gate['source_pins'].items():
        need(path==p['path'],'current source map key differs');registry.add(path,expected=p,source=True)
    for path in (Path(__file__),Path(__file__).with_name('test_a1b2a3_active_build_binding.py'),
            RUNTIME/'prefix_forward_active_worker.py',RUNTIME/'prefix_forward_active_supervisor.py',Path(preparation_module.__file__)):
        need(str(path.absolute()) in gate['source_pins'],'new binding chain source was not admitted')
    tools={}
    for role,p in gate['tool_pins'].items():
        tools[role]=registry.add(p['path'],expected=p,tool=True)
        need(str(Path(gate['tool_aliases'][role]).resolve(strict=True))==p['path'],'current tool alias changed')
    complete_tools=complete_toolchain(registry,buildreport,preparation,candidate)
    need(environment()['python_executable']==tools['python']['path'],'current admitted Python differs')
    history=history_closure(registry)
    history['consumed_forward_failure']=forward_failure_closure(registry)
    _,prior_failure=preparation_module.frozen_basis(check)
    for p in prior_failure.values():registry.add(p['path'],expected=p)
    for module in tuple(sys.modules.values()):
        filename=getattr(module,'__file__',None)
        if filename and Path(filename).absolute().is_relative_to(ROOT) and Path(filename).suffix=='.py':
            name=str(Path(filename).absolute())
            need(name in registry.sources,'undeclared binding source: '+name)
    registry.recheck()
    need(old.candidate_entries(candidate,check)==facts['entries'],'candidate inventory changed during complete binding')
    validate_environment(preparation['environment'],environment())
    return dict(schema=SCHEMA,status=STATUS,mode=MODE,limits=LIMITS,resource_caps=CAPS,qualification=QUALIFICATION,
        resource_paths=RESOURCE_PATHS,accounted_root_count=200,
        candidate=facts,gate_report_pin=gp,gate_tool_return_pin=tp,preparation_receipt_pin=preppin,
        build_claim_pin=claimpin,authorization_pin=preparation['authorization_pin'],
        resource_report_pin=preparation['resource_report_pin'],regression_evidence=preparation['regression'],
        persistent_preparation_evidence=durable_preparation,
        historical_qualification_pins={k:preparation[k] for k in
            ('gc_qualification_pin','copy_qualification_pin','installed_libraries_pin')},
        gc_policy=GC_POLICY,historical_qualifications_are_provenance_only=True,
        actual_build_terminal=terminal,actual_build=native,resource_audit_evidence=audits,compiler_evidence=chain,
        independent_recipe_sha256=hashlib.sha256(old.canonical(jobs)).hexdigest(),historical_evidence=history,
        prior_failed_build_evidence_pins=prior_failure,prior_failed_build_status_preserved=True,
        original_input_pins=history['original_input_pins'],staged_input_pins=history['staged_input_pins'],
        saved_output_pins=history['saved_output_pins'],deck_pin=history['deck_pin'],
        source_pins=registry.sources,tool_pins=tools,tool_aliases=gate['tool_aliases'],
        complete_build_toolchain=complete_tools,environment=environment(),live_dependency_pins=registry.pins,
        build_and_export_paths_are_archival_only=True,transport_authorized=False,execution_admitted=False,
        future_plan_or_transport_authorized=False)


def verify_binding(value,check):
    need(type(value) is dict and value.get('schema')==SCHEMA and value.get('status')==STATUS and
         value.get('mode')==MODE and exact(value.get('limits'),LIMITS) and exact(value.get('resource_caps'),CAPS) and
         exact(value.get('qualification'),QUALIFICATION) and
         exact(value.get('resource_paths'),RESOURCE_PATHS) and value.get('accounted_root_count')==200,
         'complete new readonly binding required')
    need(value.get('transport_authorized') is False and value.get('execution_admitted') is False and
         value.get('future_plan_or_transport_authorized') is False and
         value.get('historical_qualifications_are_provenance_only') is True and
         value.get('build_and_export_paths_are_archival_only') is True,'readonly qualification relabeled')
    validate_environment(value['environment'],environment())
    current=collect(candidate=Path(value['candidate']['candidate_manifest_pin']['path']).parent,
        gate_report=value['gate_report_pin']['path'],gate_tool_return=value['gate_tool_return_pin']['path'],
        preparation_receipt=value['preparation_receipt_pin']['path'],check=check)
    need(exact(current,value),'published binding differs from complete independent current readback')
    return dict(schema=SCHEMA+'_CHECK',status='PASS_READONLY_PREFIX_FORWARD_BINDINGS_CHECK',
        readonly_admitted=True,full_identity_and_sha_checked=True,complete_request_state_bundle_chain_rechecked=True,
        full_resource_audits_rechecked=True,current_full_host_checked=True,
        runtime_files=7,original_inputs=10,staged_inputs=10,saved_output_files=14,
        live_dependency_files=len(current['live_dependency_pins']),compiler_commands=current['actual_build']['commands'],
        transport_authorized=False,transport_started=False,execution_admitted=False,new_attempts_authorized=0)

