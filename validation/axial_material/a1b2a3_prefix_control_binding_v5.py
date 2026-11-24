"""Read-only binding for installed-library packaging; frozen GC proof stays intact.

The original three-object qualification is independently reconstructed in its
original scope. New packaging sources receive a separate exact identity closure;
no new cross-path object equivalence or transport authority is inferred.
"""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import sys

import a1b2a3_prefix_control_binding as old
import a1b2a3_prefix_control_binding_v4 as gc

ROOT=old.ROOT
FOLDER=old.FOLDER
RUNTIME=old.RUNTIME
PARENT_CONTROL=gc.CONTROL
CONTROL=PARENT_CONTROL/'packaging'
PATHS=dict(export='/private/tmp/a1b2a3-prefix-export-20261029-10',
    build='/private/tmp/a1b2a3-prefix-build-20261029-10',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-installed-copy'),
    control=str(PARENT_CONTROL))
LIMITS=old.LIMITS
CAPS=gc.CAPS
GC_POLICY=gc.GC_POLICY
QUALIFICATION=old.QUALIFICATION
SCHEMA='SPOT_PREFIX_CONTROL_READONLY_BINDINGS_V5'
STATUS='PASS_CURRENT_PREFIX_CONTROL_BINDINGS_NO_TRANSPORT'
GATE_SCHEMA='SPOT_PREFIX_PACKAGING_SUPERVISOR_V1'
GATE_STATUS=gc.GATE_STATUS
REQUEST_SCHEMA='SPOT_PREFIX_BUILD_WORKER_REQUEST_V5'
BUNDLE_SCHEMA='SPOT_PREFIX_BUILD_JOB_BUNDLE_V5'
COPY_SCHEMA='SPOT_PREFIX_INSTALLED_COPY_CHECK_V1'
COPY_STATUS='PASS_INSTALLED_COPY_CHECK_NO_NATIVE'
COPY_QUALIFICATION_SCHEMA='SPOT_PREFIX_INSTALLED_COPY_QUALIFICATION_V1'
COPY_QUALIFICATION_STATUS='PASS_INSTALLED_COPY_QUALIFIED_NO_NATIVE'
LIBRARIES=('libgfortran.5.dylib','libquadmath.0.dylib','libgcc_s.1.1.dylib')
NEW_NAMES=(
 'runtime/a1b2a3/prefix_control_supervisor_v5.py',
 'runtime/a1b2a3/test_prefix_control_supervisor_v5.py',
 'runtime/a1b2a3/prefix_control_build_v5.py',
 'runtime/a1b2a3/test_prefix_control_build_v5.py',
 'validation/axial_material/a1b2a3_prefix_packaging_resources.py',
 'validation/axial_material/test_a1b2a3_prefix_packaging_resources.py',
 'validation/axial_material/a1b2a3_prefix_control_binding_v5.py',
 'validation/axial_material/test_a1b2a3_prefix_control_binding_v5.py')
Refusal=old.Refusal
need=old.need
exact=old.exact
finite=old.finite
compact=old.compact
Registry=old.Registry
same_pin=gc.same_pin
expected_label_order=gc.expected_label_order
scientific_overlay_order=gc.scientific_overlay_order
validate_reaped_cleanup=gc.validate_reaped_cleanup
validate_native_row=gc.validate_native_row


def validate_build_terminal(tool,report_pin,gate):
    return gc.validate_build_terminal(tool,report_pin,gate,schema=GATE_SCHEMA,status=GATE_STATUS)


def validate_gc_reuse(preparation,check=lambda:None):
    """Recheck the original experiment, plus an exact separately admitted extension."""
    need(type(preparation) is dict and exact(preparation.get('paths'),PATHS) and
         exact(preparation.get('limits'),LIMITS) and exact(preparation.get('resource_caps'),CAPS),
         'new packaging scope cannot alter original resource limits')
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    expected=preparation.get('gc_qualification_pin');old.check_pin_shape(expected)
    need(expected['path']==str(PARENT_CONTROL/'GC_QUALIFICATION.json.gz'),
         'the original GC qualification must retain its own scope and pathname')
    qualification,qp=registry.doc(expected['path'],expected=expected)
    gc.validate_gc_qualification(qualification,check)
    inherited=qualification['source_pins'];sources=preparation.get('source_pins')
    added={str(ROOT/name) for name in NEW_NAMES}
    need(type(sources) is dict and len(inherited)==103 and len(sources)==111 and
         not added.intersection(inherited) and set(sources)==set(inherited)|added,
         'exact original 103 plus eight explicitly named packaging sources required')
    need(all(exact(sources[path],p) for path,p in inherited.items()),
         'original GC-qualified source identity cannot be replaced')
    for path in added:
        p=sources[path];old.check_pin_shape(p)
        need(p['path']==path,'new source map pathname differs')
        registry.add(path,expected=p,source=True)
    for field in ('source_manifest_sha256','tool_pins','tool_aliases','limits','resource_caps'):
        need(exact(preparation.get(field),qualification.get(field)),
             'GC reuse must preserve complete scientific/compiler scope: '+field)
    need(exact(qualification['gc_policy'],GC_POLICY),'GC reuse cannot change the qualified policy')
    registry.recheck()
    return qualification


def installed_pin_shape(value):
    """Installed sources may have stable hard links; produced files may not."""
    old.check_pin_shape(value)
    need(set(value)==old.PIN_KEYS,'full installed library identity required')
    identity=value['identity']
    need(type(identity) is list and len(identity)==7 and all(type(x) is int and x>=0 for x in identity) and
         identity[3]>=1 and old.stat.S_ISREG(identity[2]) and identity[4]==value['size_bytes'],
         'stable regular installed-library identity required')
    path=Path(value['path'])
    need(path.is_absolute() and str(path)==value['path'] and '..' not in path.parts and
         not any(path==Path(p) or path.is_relative_to(p) for p in
                 ('/tmp','/private/tmp','/private/var/folders','/var/folders')),
         'installed library cannot depend on a temporary pathname')
    return value


def validate_copy_budget(value):
    need(type(value) is dict and finite(value.get('elapsed_seconds')) and 0<=value['elapsed_seconds']<300 and
         type(value.get('peak_rss_bytes')) is int and 0<value['peak_rss_bytes']<LIMITS['rss_bytes'] and
         type(value.get('threads')) is int and value['threads']==1,
         'complete original 300 second/512 MiB/single-thread copy budget required')
    return value


def validate_installed_manifest(manifest,metadata,registry):
    need(type(manifest) is dict and set(manifest)=={'schema','status','metadata_archive_pin','libraries'} and
         manifest.get('schema')=='SPOT_PREFIX_INSTALLED_LIBRARIES_V1' and
         manifest.get('status')=='PASS_INSTALLED_LIBRARY_IDENTITIES' and
         type(manifest.get('libraries')) is dict and set(manifest['libraries'])==set(LIBRARIES),
         'complete three-library installed manifest required')
    pins={};aliases={}
    for name in LIBRARIES:
        row=manifest['libraries'][name]
        need(type(row) is dict and set(row)=={'locate_output','source_pin','locate_log_pin'},
             'exact original locate output and installed library evidence required')
        p=installed_pin_shape(row['source_pin'])
        log=row['locate_log_pin']
        need(Path(p['path']).name==name and type(log) is dict and set(log)==old.COMPACT_KEYS and
             log.get('path')==str(Path(gc.PATHS['build'])/'logs'/('locate-'+name+'.log')) and
             type(log.get('size_bytes')) is int and 0<log['size_bytes']<16384,
             'fixed original failed-build locate command and library role required')
        raw=gc.archived_file(metadata,log)
        alias=row['locate_output']
        need(type(alias) is str and alias and raw.decode().strip()==alias and
             Path(alias).is_absolute() and not any(x in alias for x in ('\0','\n','\r')),
             'actual archived locate output differs from recorded installed alias')
        need(str(Path(alias).resolve(strict=True))==p['path'],
             'compiler runtime alias no longer resolves to its exact source')
        pins[name]=registry.add(p['path'],expected=p,tool=True)
        aliases[name]=alias
    return pins,aliases


def validate_copy_observations(report,manifest,target_directory):
    need(type(report) is dict and report.get('schema')==COPY_SCHEMA and report.get('status')==COPY_STATUS and
         report.get('failure') is None and 'cleanup_error' in report and report['cleanup_error'] is None and
         report.get('transport_started') is False and
         type(report.get('native_commands_executed')) is int and report['native_commands_executed']==0,
         'successful childless installed-library copy check required')
    rows=report.get('copies')
    need(type(rows) is list and [row.get('name') for row in rows]==list(LIBRARIES),
         'three exact ordered installed-library copies required')
    targets=[]
    for name,row in zip(LIBRARIES,rows):
        need(type(row) is dict and set(row)=={'name','source_pin','target_pin','locate_output','bytes_equal'} and
             row['bytes_equal'] is True,'exact complete actual copy observation required')
        source=installed_pin_shape(row['source_pin']);target=gc.archival_pin(row['target_pin'])
        same_pin(source,manifest['libraries'][name]['source_pin'])
        need(row['locate_output']==manifest['libraries'][name]['locate_output'],
             'actual copied library alias differs from admitted locate evidence')
        need(target['path']==str(Path(target_directory)/name) and
             (target['sha256'],target['size_bytes'])==(source['sha256'],source['size_bytes']) and
             target['identity'][:2]!=source['identity'][:2],
             'copy must create a distinct single-link file containing exact source bytes')
        targets.append(target['path'])
    cleanup=report.get('cleanup')
    need(type(cleanup) is dict and set(cleanup)=={'created_build_root','created_copy_directory','targets_removed',
         'copy_directory_removed','build_root_removed','complete'} and
         all(cleanup[key] is True for key in ('created_build_root','created_copy_directory','copy_directory_removed',
                                             'build_root_removed','complete')) and
         exact(cleanup['targets_removed'],targets),
         'independent successful cleanup of all exclusive copy fixtures required')
    started=report.get('owner_started');begin=report.get('started_monotonic');end=report.get('finished_monotonic')
    need(finite(started) and started>=0 and finite(begin) and finite(end) and
         started<=begin<=end<started+300 and finite(report.get('elapsed_seconds')) and
         exact(report['elapsed_seconds'],end-started),'copy must retain its original complete owner clock')
    return dict(installed_sources=3,independent_single_link_outputs=3,all_bytes_identical=True,
                all_exclusive_outputs_removed=True,original_owner_clock_preserved=True)


def qualify_copy(report_path,tool_path,check=lambda:None):
    """Close the real copy, original GC proof, archives, budgets and actual exit."""
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'Python -B -s -S required for read-only copy qualification')
    sys.path[:0]=[str(FOLDER),str(RUNTIME)]
    import a1b2a3_equation_closeout_repair as repair
    import a1b2a3_prefix_packaging_resources as resources
    sys.addaudithook(repair.ban_process)
    need(str(report_path)==str(CONTROL/'COPY_CHECK.json.gz') and
         str(tool_path)==str(CONTROL/'COPY_CHECK_TOOL_RETURN.json'),
         'fixed actual same-round copy evidence required')
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    report,rp=registry.doc(report_path);tool,tp=registry.doc(tool_path)
    terminal=old.closed_tool(tool,rp,COPY_STATUS)
    summary=old.decode(tool['calls'][-1]['output'].strip().splitlines()[-1].encode())
    need(summary.get('transport_started') is False and type(summary.get('native_commands_executed')) is int and
         summary['native_commands_executed']==0,'actual copy terminal cannot execute native or transport')
    actual_budget=validate_copy_budget(summary.get('budget'))
    report_budget=validate_copy_budget(report.get('budget'))
    need(actual_budget['elapsed_seconds']>=report_budget['elapsed_seconds']>=report['elapsed_seconds'] and
         actual_budget['peak_rss_bytes']>=report_budget['peak_rss_bytes'],
         'actual terminal must include complete report publication time and RSS')
    qualification=validate_gc_reuse(report,check)
    old_tools={p['path'] for p in qualification['tool_pins'].values()}
    for path,p in qualification['live_dependency_pins'].items():
        registry.add(path,expected=p,tool=path in old_tools)
    q,qp=registry.doc(report['gc_qualification_pin']['path'],expected=report['gc_qualification_pin'])
    need(exact(q,qualification),'original GC qualification changed during copy review')
    for path,p in report['source_pins'].items():
        need(p['path']==path,'copy source-map key differs');registry.add(path,expected=p,source=True)
    for role,p in report['tool_pins'].items():
        registry.add(p['path'],expected=p,tool=True)
        need(str(Path(report['tool_aliases'][role]).resolve(strict=True))==p['path'],
             'copy-check tool alias changed')
    manifest,mp=persistent_doc(registry,report['manifest_pin'],CONTROL/'INSTALLED_LIBRARIES.json.gz')
    archive_pin=manifest.get('metadata_archive_pin');old.check_pin_shape(archive_pin)
    need(archive_pin['path']==str(PARENT_CONTROL/'FAILED_BUILD_METADATA.json.gz'),
         'original failed-build locate logs must come from their fixed durable archive')
    archive,ap=registry.doc(archive_pin['path'],expected=archive_pin)
    metadata=gc.decode_metadata_archive(archive)
    libraries,aliases=validate_installed_manifest(manifest,metadata,registry)
    observations=validate_copy_observations(report,manifest,Path(PATHS['build'])/'copy-check')
    resource_pins=report.get('resource_report_pins')
    need(type(resource_pins) is dict and set(resource_pins)=={'before','after'},
         'complete copy resource measurements before and after required')
    resource_evidence={}
    for phase in ('before','after'):
        value,p=persistent_doc(registry,resource_pins[phase],CONTROL/('COPY_RESOURCES_'+phase.upper()+'.json.gz'))
        resources.validate_resources(value,operation='build',phase='prepare',owner_started=report['owner_started'],
                                     source_pins=report['source_pins'])
        resource_evidence[phase]=p
    need(os.getuid()==os.geteuid() and all(os.environ.get(k)=='1' for k in repair.THREAD_ENV),
         'same-user single-thread qualification required')
    registry.recheck()
    return dict(schema=COPY_QUALIFICATION_SCHEMA,status=COPY_QUALIFICATION_STATUS,scope=str(CONTROL),
        paths=PATHS,limits=LIMITS,resource_caps=CAPS,gc_policy=GC_POLICY,
        gc_qualification_pin=qp,parent_gc_scope=str(PARENT_CONTROL),parent_source_count=103,
        source_pins=report['source_pins'],tool_pins=report['tool_pins'],tool_aliases=report['tool_aliases'],
        source_manifest_sha256=report['source_manifest_sha256'],manifest_pin=mp,metadata_archive_pin=ap,
        copy_report_pin=rp,copy_tool_return_pin=tp,resource_report_pins=resource_evidence,
        installed_library_pins=libraries,installed_library_aliases=aliases,
        actual_copy_terminal=dict(**terminal,final_budget=actual_budget),copy_checks=observations,
        live_dependency_pins=registry.pins,temporary_targets_are_archival_only=True,
        old_gc_proof_reused_without_relabeling=True,no_new_cross_path_object_equivalence_claim=True,
        native_commands_executed=0,transport_started=False,initialization_started=False,execution_admitted=False)


def validate_copy_qualification(value,check=lambda:None):
    need(type(value) is dict and value.get('schema')==COPY_QUALIFICATION_SCHEMA and
         value.get('status')==COPY_QUALIFICATION_STATUS and value.get('scope')==str(CONTROL) and
         exact(value.get('paths'),PATHS) and exact(value.get('limits'),LIMITS) and
         exact(value.get('resource_caps'),CAPS) and exact(value.get('gc_policy'),GC_POLICY),
         'exact independently admitted installed-library packaging qualification required')
    need(value.get('parent_gc_scope')==str(PARENT_CONTROL) and type(value.get('parent_source_count')) is int and
         value['parent_source_count']==103 and value.get('temporary_targets_are_archival_only') is True and
         value.get('old_gc_proof_reused_without_relabeling') is True and
         value.get('no_new_cross_path_object_equivalence_claim') is True and
         type(value.get('native_commands_executed')) is int and value['native_commands_executed']==0 and
         all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
         'copy qualification cannot relabel the GC proof or authorize execution')
    current=qualify_copy(value['copy_report_pin']['path'],value['copy_tool_return_pin']['path'],check)
    need(exact(current,value),'copy qualification differs from complete actual evidence replay')
    return value


def validate_supervisor(report, preparation, manifest, *, recipe_rows, expected_workers,
                        overlay_order):
    """Pure validation against independently loaded persistent job plans."""
    need(type(report) is dict and report.get('schema')==GATE_SCHEMA and
         report.get('status')==GATE_STATUS,'complete low-resident supervisor receipt required')
    need(exact(report.get('limits'),LIMITS) and exact(report.get('paths'),PATHS) and
         preparation.get('control')=='hold-prefix' and exact(preparation.get('limits'),LIMITS) and
         exact(preparation.get('paths'),PATHS),'same-round original-limit hold-prefix scope required')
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


def worker_summary(registry, row, *, operation='build'):
    need(operation in ('probe','build'),'exact worker evidence operation required')
    expected=row.get('log');path=CONTROL/('probe-worker-logs' if operation=='probe' else 'worker-logs')/(row['label']+'.log')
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
        need(request.get('schema')==REQUEST_SCHEMA and request.get('stage')==stage and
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
            str(RUNTIME/'prefix_control_build_v5.py'),'--request-pin',old.canonical(rp).decode()],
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
        need(exact(bundle.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(bundle.get('gc_policy'),GC_POLICY),'worker bundle GC qualification/policy differs')
        same_pin(bundle['copy_qualification_pin'],preparation['copy_qualification_pin'])
        summary,logpin=worker_summary(registry,row)
        need(summary.get('status')=='PASS_PREFIX_BUILD_WORKER' and summary.get('stage')==stage and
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
        count=9 if serial==0 else 80 if serial==1 else 1 if serial==2 else (
            3 if serial<17 and serial%2==1 else 1 if serial<16 else 0)
        need(len(new_jobs)==count,'compiler job bundle phase cardinality differs')
        for index,planned in enumerate(new_jobs):
            recipe_rows.append(dict(**planned,plan_pin=bp,plan_index=index))
        issued.extend(new_jobs)
        state,state_pin=persistent_doc(registry,bundle['state_pin'],request['state_path'])
        history.append(dict(stage=stage,request_pin=rp,completed_commands_pin=request['completed_commands_pin'],
                            previous_state_pin=previous_state_pin))
        need(state.get('schema')=='SPOT_PREFIX_BUILD_WORKER_STATE_V5' and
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
        need(manifest_pin['path']==str(CONTROL/'INSTALLED_LIBRARIES.json.gz'),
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
    import prefix_control_build_v5 as adapter
    import a1b2a3_prefix_packaging_resources as resources
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    need(str(candidate)==PATHS['candidate'] and str(preparation_receipt)==str(CONTROL/'PREPARATION_BUILD.json.gz') and
         str(gate_report)==str(CONTROL/'BUILD_GATE.json.gz'), 'fixed new low-resident binding paths required')
    preparation,preppin=registry.doc(preparation_receipt)
    resources.validate_preparation_receipt(preparation,check=check)
    need(preparation['operation']=='build','only qualified formal build may produce a runtime binding')
    need(preparation['gc_qualification_pin']['path']==str(PARENT_CONTROL/'GC_QUALIFICATION.json.gz'),
         'original GC qualification scope cannot migrate')
    qualification,qualification_pin=registry.doc(preparation['gc_qualification_pin']['path'],expected=preparation['gc_qualification_pin'])
    copy_qualification,copy_qualification_pin=persistent_doc(registry,preparation['copy_qualification_pin'],CONTROL/'COPY_QUALIFICATION.json.gz')
    # The resource validator above fully reconstructed this qualification.
    # Carry every original probe/archive/cleanup dependency into the runtime
    # binding so no necessary evidence remains an unregistered inner reference.
    qualified_tools={p['path'] for p in qualification['tool_pins'].values()}
    for path,p in qualification['live_dependency_pins'].items():
        registry.add(path,expected=p,tool=path in qualified_tools,source=path in qualification['source_pins'])
    copy_tools={p['path'] for p in copy_qualification['tool_pins'].values()}|{
        p['path'] for p in copy_qualification['installed_library_pins'].values()}
    for path,p in copy_qualification['live_dependency_pins'].items():
        registry.add(path,expected=p,tool=path in copy_tools,source=path in copy_qualification['source_pins'])
    for field in ('authorization_pin','resource_report_pin'):
        registry.doc(preparation[field]['path'],expected=preparation[field])
    for field in ('report_pin','tool_return_pin'):
        p=preparation['regression'][field];registry.doc(p['path'],expected=p)
    gate,gatepin=registry.doc(gate_report)
    tool,toolpin=registry.doc(gate_tool_return)
    terminal=validate_build_terminal(tool,gatepin,gate)
    same_pin(gate['preparation_pin'],preppin)
    same_pin(gate['gc_qualification_pin'],qualification_pin)
    same_pin(gate['copy_qualification_pin'],copy_qualification_pin)
    claim,claimpin=persistent_doc(registry,gate['build_claim_pin'],CONTROL/'BUILD_LAUNCH.json.gz')
    need(claim.get('schema')=='SPOT_PREFIX_PACKAGING_BUILD_LAUNCH_V1' and
         exact(claim.get('owner_started'),gate['owner_started']) and
         type(claim.get('owner_pid')) is int and claim['owner_pid']>0 and claim['owner_pid']==gate.get('owner_pid') and
         exact(claim.get('limits'),LIMITS) and exact(claim.get('paths'),PATHS) and
         claim.get('operation')=='build' and claim.get('transport_started') is False,'same-build nontransport launch identity required')
    same_pin(claim['preparation_pin'],preppin)
    candidate_facts,manifest,buildreport=old.candidate_closure(registry,candidate,builder)
    same_pin(buildreport['gc_qualification_pin'],qualification_pin)
    same_pin(buildreport['copy_qualification_pin'],copy_qualification_pin)
    same_pin(buildreport['installed_libraries_pin'],copy_qualification['manifest_pin'])
    need(exact(buildreport.get('compiler_runtime_libraries'),copy_qualification['installed_library_pins']) and
         exact(buildreport.get('compiler_runtime_library_aliases'),copy_qualification['installed_library_aliases']),
         'built runtime used a different installed-library identity or locate alias')
    need(exact(buildreport.get('gc_policy'),GC_POLICY),'retained runtime GC5 policy differs')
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
    required={str(Path(__file__).absolute()),str(Path(__file__).with_name('test_a1b2a3_prefix_control_binding_v5.py')),
        str(RUNTIME/'prefix_control_supervisor_v5.py'),str(RUNTIME/'prefix_control_build_v5.py'),str(Path(resources.__file__).absolute())}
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
        gc_qualification_pin=qualification_pin,gc_policy=GC_POLICY,copy_qualification_pin=copy_qualification_pin,
        installed_libraries_pin=copy_qualification['manifest_pin'],
        parent_gc_scope_retained=True,no_new_cross_path_object_equivalence_claim=True,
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
