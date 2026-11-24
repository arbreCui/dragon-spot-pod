"""Read-only identity closure for the serial low-resident build supervisor.

No compiler or transport is launched here.  The old binding helpers remain
immutable; only their byte/identity registry and saved scientific closure are
reused.  A successful binding never admits an execution PLAN.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import importlib.util
import os
from pathlib import Path
import sys

import a1b2a3_prefix_control_binding as old

ROOT=old.ROOT
FOLDER=old.FOLDER
RUNTIME=old.RUNTIME
CONTROL=ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-gc'
PATHS=dict(export='/private/tmp/a1b2a3-prefix-export-20261029-09',
    build='/private/tmp/a1b2a3-prefix-build-20261029-09',
    candidate=str(ROOT/'validation/artifacts/a1b2a3-prefix-runtime-20261029-gc'),
    control=str(CONTROL))
LIMITS=old.LIMITS
QUALIFICATION=old.QUALIFICATION
SCHEMA='SPOT_PREFIX_CONTROL_READONLY_BINDINGS_V4'
STATUS='PASS_CURRENT_PREFIX_CONTROL_BINDINGS_NO_TRANSPORT'
GATE_SCHEMA='SPOT_PREFIX_GC_SUPERVISOR_V1'
GATE_STATUS='PASS_COMPLETE_BUILD_NO_TRANSPORT'
REQUEST_SCHEMA='SPOT_PREFIX_BUILD_WORKER_REQUEST_V4'
BUNDLE_SCHEMA='SPOT_PREFIX_BUILD_JOB_BUNDLE_V4'
CAPS=dict(fresh_bytes=17*2**28,source_bytes=96*2**20)
GC_POLICY=dict(ggc_min_expand=5,ggc_min_heapsize=4096)
BASELINE_GC_POLICY=dict(ggc_min_expand=0,ggc_min_heapsize=1024)
QUALIFICATION_SCHEMA='SPOT_PREFIX_GC_QUALIFICATION_V1'
QUALIFICATION_STATUS='PASS_GC5_OBJECT_EQUIVALENCE_NO_TRANSPORT'
PROBE_SCHEMA='SPOT_PREFIX_GC_PROBE_V1'
PROBE_STATUS='PASS_GC_PAIRS_NO_TRANSPORT'
OBJECT_SCHEMA='SPOT_PREFIX_GC_OBJECT_ARCHIVE_V1'
CLEANUP_SCHEMA='SPOT_PREFIX_GC_PROBE_CLEANUP_V1'
CLEANUP_STATUS='PASS_PROBE_ARCHIVED_AND_ROLES_CLEARED'
TARGETS=('Trivac/src/NSSANM3.f90','Ganlib/src/lcmmod.f90','src/SAL_GEOMETRY_MOD.f90')
GC_SEQUENCE=(BASELINE_GC_POLICY,GC_POLICY,GC_POLICY,BASELINE_GC_POLICY)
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


def validate_build_terminal(tool, report_pin, gate, *, schema=GATE_SCHEMA,status=GATE_STATUS):
    """The actual zero exit must attest the completed report publication too."""
    terminal=old.closed_tool(tool,report_pin,status)
    summary=old.decode(tool['calls'][-1]['output'].strip().splitlines()[-1].encode())
    need(gate.get('schema')==schema and gate.get('status')==status and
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
    spec=importlib.util.spec_from_file_location('prefix_binding_v4_depend',ROOT/'script/make_depend.py')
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


def archival_pin(value):
    """Validate an original object/log identity without reading a retired tree."""
    need(type(value) is dict and set(value)==old.PIN_KEYS,'complete archived identity7 required')
    path=value.get('path')
    need(type(path) is str and Path(path).is_absolute() and str(Path(path))==path and
         '..' not in Path(path).parts,'normalized archived original path required')
    size=value.get('size_bytes');sha=value.get('sha256');identity=value.get('identity')
    need(type(size) is int and size>=0 and type(sha) is str and len(sha)==64 and
         all(c in '0123456789abcdef' for c in sha),'archived byte count and SHA required')
    need(type(identity) is list and len(identity)==7 and all(type(x) is int and x>=0 for x in identity) and
         identity[4]==size and old.stat.S_ISREG(identity[2]) and identity[3]==1,
         'original archived single-link regular identity required')
    return value


def decode_archive_objects(value):
    need(type(value) is dict and value.get('schema')==OBJECT_SCHEMA and
         type(value.get('objects')) is dict and value['objects'],'complete persistent object archive required')
    decoded={};total=0
    for key,row in value['objects'].items():
        need(type(key) is str and type(row) is dict and set(row)=={'size_bytes','sha256','content_base64'} and
             row.get('sha256')==key and type(row.get('size_bytes')) is int and 0<row['size_bytes']<64*old.MIB and
             type(row.get('content_base64')) is str,'exact deduplicated object entry required')
        try:raw=base64.b64decode(row['content_base64'],validate=True)
        except (ValueError,binascii.Error) as error:raise Refusal('strict archived object base64 required') from error
        need(len(raw)==row['size_bytes'] and hashlib.sha256(raw).hexdigest()==key,
             'decoded object bytes disagree with their SHA/size')
        need(base64.b64encode(raw).decode()==row['content_base64'],'canonical object base64 required')
        total+=len(raw);need(total<64*old.MIB,'bounded complete object archive required')
        decoded[key]=raw
    return decoded


def validate_probe_shape(report,preparation):
    need(type(report) is dict and report.get('schema')==PROBE_SCHEMA and report.get('status')==PROBE_STATUS and
         report.get('operation')=='probe','successful same-round GC probe required')
    for key,value in (('limits',LIMITS),('resource_caps',CAPS),('paths',PATHS)):
        need(exact(report.get(key),value) and exact(preparation.get(key),value),
             'probe original limits/caps/paths differ: '+key)
    need(preparation.get('operation')=='probe' and preparation.get('control')=='hold-prefix' and
         preparation.get('status')=='PASS_PREPARATION_ONLY','probe-only successful preparation required')
    for field in ('transport_started','initialization_started','execution_admitted'):
        need(report.get(field) is False,'probe cannot authorize runtime execution')
    need(report.get('all_children_reaped') is True,'all probe children must be independently closed')
    for field,count in (('source_pins',103),('tool_pins',11)):
        need(type(report.get(field)) is dict and len(report[field])==count and
             exact(report[field],preparation.get(field)),'complete unchanged probe identity closure required: '+field)
    need(exact(report.get('tool_aliases'),preparation.get('tool_aliases')) and
         report.get('source_manifest_sha256')==preparation.get('source_manifest_sha256'),
         'probe source manifest or tool aliases differ')
    need(type(report.get('commands')) is list and len(report['commands'])==21 and
         type(report.get('workers')) is list and len(report['workers'])==3,
         'complete 2 parameter, 7 dependency, 12 ABBA commands and 3 workers required')
    return report


def strip_exact_gc(argv,policy):
    need(type(argv) is list and argv and all(type(x) is str and x for x in argv),'literal compiler argv required')
    pair=['--param=ggc-min-expand='+str(policy['ggc_min_expand']),
          '--param=ggc-min-heapsize='+str(policy['ggc_min_heapsize'])]
    need([x for x in argv if '--param' in x or 'ggc-' in x]==pair,
         'exact ordered single GC pair required')
    return [x for x in argv if x not in pair]


def validate_object_comparisons(report,archive):
    objects=decode_archive_objects(archive);used=set();labels=set();result=[]
    rows=report.get('comparisons')
    need(type(rows) is list and [r.get('target') for r in rows]==list(TARGETS),
         'exact three qualified scientific targets required')
    command_map={r['label']:r for r in report['commands']}
    need(len(command_map)==len(report['commands']),'duplicate probe command labels')
    for comparison in rows:
        target=comparison['target'];cwd=str(Path(PATHS['build'])/'source'/Path(target).parent)
        need(comparison.get('cwd')==cwd and comparison.get('byte_equal') is True,
             'same original source cwd and explicit byte equality required')
        source=comparison.get('source_pin');old.check_pin_shape(source)
        need(set(source)==old.PIN_KEYS and source['path']==str(ROOT/target),'canonical full scientific source identity required')
        records=comparison.get('records')
        need(type(records) is list and len(records)==4,'complete original ABBA object observations required')
        actual_bytes=[];originals=[];output_paths=[]
        for index,(record,policy) in enumerate(zip(records,GC_SEQUENCE)):
            need(type(record) is dict and exact(record.get('gc_policy'),policy),'exact GC0/GC5/GC5/GC0 order required')
            label=record.get('label')
            need(type(label) is str and label in command_map and label not in labels,'unique actual object command required')
            labels.add(label);row=command_map[label]
            need(row.get('cwd')==cwd,'ABBA compiler cwd changed')
            original=strip_exact_gc(row.get('argv'),policy)
            need(exact(original,row.get('original_recipe_argv')) and all(original.count(x)==1 for x in
                ('-O2','-ffp-contract=off','-fno-fast-math','-g0','-c','-o')) and
                [x for x in original if x.startswith('-O')]==['-O2'] and
                [x for x in original if x.startswith('-g')]==['-g0'] and
                not any(x in original for x in ('-ffast-math','-funsafe-math-optimizations','-ffp-contract=fast')),
                'original O2/floating-point/debug recipe must remain exact')
            cindex=original.index('-c');oindex=original.index('-o')
            need(cindex+1<len(original) and oindex+1<len(original) and
                 original[cindex+1]==Path(target).name,'original relative scientific source argument required')
            output=original[oindex+1]
            need(Path(output).name==Path(target).stem+'.o' and not Path(output).is_absolute() and
                 len(Path(output).parts)==1,'same original relative object output required')
            originals.append(original);output_paths.append(str(Path(cwd)/output))
            object_pin=archival_pin(record.get('object_pin'));key=record.get('archive_key')
            need(object_pin['path']==output_paths[-1] and key==object_pin['sha256'] and key in objects,
                 'archived original object path or content key differs')
            raw=objects[key]
            need(len(raw)==object_pin['size_bytes'] and hashlib.sha256(raw).hexdigest()==object_pin['sha256'],
                 'original object identity does not match decoded archive bytes')
            actual_bytes.append(raw);used.add(key)
        need(all(exact(x,originals[0]) for x in originals[1:]),'only the exact two GC parameters may change')
        need(all(raw==actual_bytes[0] for raw in actual_bytes[1:]),'GC0/GC5 original object bytes differ')
        result.append(dict(target=target,cwd=cwd,source_pin=source,object_sha256=hashlib.sha256(actual_bytes[0]).hexdigest(),
            object_size_bytes=len(actual_bytes[0]),observations=4,decoded_bytes_identical=True,only_gc_parameters_differ=True))
    need(used==set(objects),'object archive has missing or unreferenced content')
    return result


def validate_probe_native_rows(report,jobs,jobs_pin):
    need(type(jobs) is list and len(jobs)==21,'complete independently regenerated probe jobs required')
    need(type(report.get('commands')) is list and len(report['commands'])==21 and
         type(report.get('workers')) is list and len(report['workers'])==3,
         'complete bounded probe receipt set required')
    owners=set();intervals=[]
    for index,(row,job) in enumerate(zip(report['commands'],jobs)):
        start,end=validate_native_row(row,owner_started=report['owner_started'],worker=True)
        for field in ('label','argv','original_recipe_argv','cwd'):
            need(exact(row.get(field),job.get(field)),'actual probe command differs from independent job: '+field)
        need(type(row.get('plan_index')) is int and row['plan_index']==index and
             job.get('timeout_seconds')==20 and row['timeout_seconds']<=20,'bounded exact probe job index required')
        same_pin(row['plan_pin'],jobs_pin)
        owners.add(row['owner_pid']);intervals.append((start,end,'command',row['label']))
    for row in report['workers']:
        start,end=validate_native_row(row,owner_started=report['owner_started'],worker=True)
        owners.add(row['owner_pid']);intervals.append((start,end,'worker',row['label']))
    need(owners=={report.get('owner_pid')},'one exact probe claim owner required')
    intervals.sort();need(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),
         'probe workers and native commands must be serial after cleanup')
    need(exact(report.get('timeline'),[dict(kind=k,label=l) for _,_,k,l in intervals]),
         'exact original probe timeline required')
    need(intervals[-1][1]<=report['owner_started']+report['elapsed_seconds'],
         'probe finished before final child cleanup')
    return dict(native_commands=21,paired_commands=12,targets=3,workers=3,per_child_seconds=20,
        all_raw_exits_zero=True,all_children_reaped=True,serial_cleanup_verified=True)


def validate_probe_cleanup(value,probe_pin,probe_tool_pin,object_archive_pin):
    need(type(value) is dict and value.get('schema')==CLEANUP_SCHEMA and value.get('status')==CLEANUP_STATUS,
         'successful independently closed probe cleanup required')
    for field,p in (('probe_report_pin',probe_pin),('probe_tool_return_pin',probe_tool_pin),('object_archive_pin',object_archive_pin)):
        same_pin(value[field],p)
    need(exact(value.get('paths'),{k:PATHS[k] for k in ('export','build','candidate')}) and
         exact(value.get('observations'),dict(export='ABSENT',build='ABSENT',candidate='ABSENT')),
         'all three charged probe roles must be retained as absent')
    need(value.get('original_inputs_unchanged') is True and value.get('original_results_unchanged') is True and
         value.get('transport_started') is False,'cleanup cannot change scientific inputs/results or execute transport')
    budget=value.get('budget')
    need(type(budget) is dict and finite(budget.get('elapsed_seconds')) and 0<=budget['elapsed_seconds']<300 and
         type(budget.get('peak_rss_bytes')) is int and 0<=budget['peak_rss_bytes']<512*old.MIB and
         exact(budget.get('threads'),1),'probe cleanup original time/RSS/single-thread budget required')
    for field in ('metadata_archive_pin','before_inventory_pin'):old.check_pin_shape(value[field])
    return value


def decode_metadata_archive(value):
    need(type(value) is dict and value.get('schema')=='SPOT_PREFIX_GC_METADATA_ARCHIVE_V1' and
         type(value.get('files')) is dict and value['files'],'complete persistent source/log archive required')
    result={};total=0
    for path,row in value['files'].items():
        need(type(row) is dict and set(row)=={'pin','content_base64'} and type(row['content_base64']) is str,
             'exact archived source/log bytes required')
        p=archival_pin(row['pin']);need(p['path']==path,'archive original pathname differs')
        try:raw=base64.b64decode(row['content_base64'],validate=True)
        except (ValueError,binascii.Error) as error:raise Refusal('strict source/log base64 required') from error
        need(len(raw)==p['size_bytes'] and hashlib.sha256(raw).hexdigest()==p['sha256'] and
             base64.b64encode(raw).decode()==row['content_base64'],'archived source/log identity differs from actual bytes')
        total+=len(raw);need(total<64*old.MIB,'bounded complete source/log archive required')
        result[path]=(p,raw)
    return result


def archived_file(metadata,expected):
    need(type(expected) is dict and set(expected) in (old.PIN_KEYS,old.COMPACT_KEYS) and
         expected.get('path') in metadata,'required original evidence missing from durable archive')
    actual,raw=metadata[expected['path']]
    need(exact(expected,actual if 'identity' in expected else compact(actual)),
         'archive does not contain the required original identity')
    return raw


def validate_effective_gc(log,policy):
    text=log.decode(errors='strict')
    for name,key in (('ggc-min-expand','ggc_min_expand'),('ggc-min-heapsize','ggc_min_heapsize')):
        rows=[line.split() for line in text.splitlines() if '--param='+name+'=' in line]
        need(len(rows)==1 and len(rows[0])==2 and rows[0][0]=='--param='+name+'=' and
             rows[0][1]==str(policy[key]),'actual compiler GC parameter query differs')


def probe_setup_evidence(registry,report,preparation,prep_pin,metadata,manifest):
    workers=report['workers']
    need([r.get('label') for r in workers]==['resource-before','probe-setup','resource-after'],
         'complete exact probe worker order required')
    row=workers[1]
    need(row.get('role')=='probe-setup','source setup role required')
    request,rp=persistent_doc(registry,row['request_pin'],CONTROL/'PROBE_SETUP_REQUEST.json.gz')
    expected=dict(schema='SPOT_PREFIX_GC_PROBE_SETUP_V1',owner_start=report['owner_started'],paths=PATHS,
        preparation_pin=report['preparation_pin'],probe_claim_pin=report['probe_claim_pin'],
        bundle_path=str(CONTROL/'PROBE_SETUP_BUNDLE.json.gz'))
    need(exact(request,expected),'exact same-probe source setup request required')
    same_pin(request['preparation_pin'],prep_pin)
    job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/'PROBE_SETUP_JOB.json.gz')
    expected_job=dict(label='probe-setup',argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
        str(RUNTIME/'prefix_control_build_v4.py'),'--probe-request-pin',old.canonical(row['request_pin']).decode()],
        cwd=str(CONTROL),timeout_seconds=20)
    need(exact(job,expected_job) and all(exact(row.get(k),job[k]) for k in ('label','argv','cwd')) and
         exact(row.get('original_recipe_argv'),job['argv']) and type(row.get('plan_index')) is int and row['plan_index']==0,
         'actual source setup job differs from its fixed persistent invocation')
    bundle,bp=persistent_doc(registry,report['setup_bundle_pin'],CONTROL/'PROBE_SETUP_BUNDLE.json.gz')
    same_pin(row['report_pin'],bp);same_pin(bundle['request_pin'],rp)
    need(bundle.get('schema')=='SPOT_PREFIX_GC_PROBE_SETUP_BUNDLE_V1' and bundle.get('status')=='PASS_PROBE_SETUP' and
         exact(bundle.get('owner_start'),report['owner_started']) and
         bundle.get('source_manifest_sha256')==preparation['source_manifest_sha256'] and
         exact(bundle.get('source_summary'),manifest['summary']),'complete scientific setup bundle differs')
    summary,logpin=worker_summary(registry,row,operation='probe')
    need(summary.get('status')=='PASS_PROBE_SETUP' and summary.get('transport_executed') is False and
         summary.get('initialization_executed') is False and type(summary.get('native_commands_executed')) is int and
         summary['native_commands_executed']==0,'setup worker cannot execute native commands')
    same_pin(summary['bundle_pin'],bp)
    raw=archived_file(metadata,bundle['source_manifest_pin'])
    need(exact(old.decode(raw),manifest) and hashlib.sha256(raw).hexdigest()==preparation['source_manifest_sha256'],
         'archived exported source manifest differs from frozen scientific manifest')
    need(all(bundle['env'].get(k)=='1' for k in
         ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')),
         'probe compiler environment must remain single-threaded')
    need(workers[0]['end_monotonic']<=row['start_monotonic'] and
         row['end_monotonic']<=report['commands'][0]['start_monotonic'] and
         report['commands'][-1]['end_monotonic']<=workers[-1]['start_monotonic'],
         'probe compilation must follow complete resource/source worker cleanup')
    return dict(request_pin=rp,job_pin=jp,bundle_pin=bp,command_log_pin=logpin,
                source_manifest_read_from_archive=True)


def scientific_saved_closure(registry):
    import a1b2a3_equation_closeout_repair as repair
    saved,pin=registry.doc(repair.C/'READONLY_REPAIR_VERIFIED.json.gz')
    need(pin['sha256']=='7096f75de159b9eaedc877f9d119c5420ca96e13c750ccd1b6fde68073c3e6c6',
         'original scientific saved closure differs')
    plan,pp=registry.doc(saved['anchors']['EXECUTION_PLAN.json.gz']['path'],expected=saved['anchors']['EXECUTION_PLAN.json.gz'])
    closeout,cp=registry.doc(saved['anchors']['READONLY_CLOSEOUT.json.gz']['path'],expected=saved['anchors']['READONLY_CLOSEOUT.json.gz'])
    facts=repair.verify_saved_stage(plan,closeout,registry.check)
    need(facts['original_inputs']==10 and facts['staged_inputs']==10 and facts['saved_output_files']==14,
         'complete original 10/10/14 scientific scope required')
    for p in (*plan['input_pins'].values(),*plan['staged_input_pins'].values(),plan['deck_pin'],*closeout['output_pins'].values()):
        registry.add(p['path'],expected=p)
    return dict(saved_closure_pin=pin,execution_plan_pin=pp,saved_closeout_pin=cp,deck_pin=plan['deck_pin'],
                **facts,original_native_exit_code=None,original_native_exit_code_known=False)


def qualify_gc(probe_report,probe_tool_return,cleanup_receipt,cleanup_tool_return,check):
    """Qualify actual ABBA compiler bytes, without live temporary dependencies."""
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,
         'Python -B -s -S required for read-only qualification')
    sys.path[:0]=[str(FOLDER),str(RUNTIME)]
    import a1b2a3_equation_closeout_repair as repair
    sys.addaudithook(repair.ban_process)
    import a1b2a3_prefix_gc_resources as resources
    import prefix_control_build as builder
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    need(str(probe_report)==str(CONTROL/'PROBE_GATE.json.gz'),'fixed same-round original probe report required')
    report,report_pin=registry.doc(probe_report)
    tool,tool_pin=registry.doc(probe_tool_return)
    terminal=validate_build_terminal(tool,report_pin,report,schema=PROBE_SCHEMA,status=PROBE_STATUS)
    prep,prep_pin=persistent_doc(registry,report['preparation_pin'],CONTROL/'PREPARATION_PROBE.json.gz')
    validate_probe_shape(report,prep)
    resources.validate_preparation_receipt(prep,check)
    for field in ('authorization_pin','resource_report_pin'):
        registry.doc(prep[field]['path'],expected=prep[field])
    for field in ('report_pin','tool_return_pin'):
        p=prep['regression'][field];registry.doc(p['path'],expected=p)
    claim,claim_pin=persistent_doc(registry,report['probe_claim_pin'],CONTROL/'PROBE_LAUNCH.json.gz')
    resources.validate_launch(claim,operation='probe',owner_started=report['owner_started'],
                              owner_pid=report['owner_pid'],preparation_pin=prep_pin)
    for path,p in prep['source_pins'].items():
        need(path==p['path'],'source identity map key differs');registry.add(path,expected=p,source=True)
    for role,p in prep['tool_pins'].items():
        registry.add(p['path'],expected=p,tool=True)
        need(str(Path(prep['tool_aliases'][role]).resolve(strict=True))==p['path'],'probe installed tool alias changed')
    root_module=RUNTIME/'prefix_control_supervisor_v4.py'
    need(str(root_module) in prep['source_pins'],'independent probe recipe supervisor not in frozen source closure')
    spec=importlib.util.spec_from_file_location('prefix_gc_qualification_supervisor',root_module)
    supervisor=importlib.util.module_from_spec(spec);spec.loader.exec_module(supervisor)
    expected_jobs=supervisor.probe_jobs(prep)
    jobs,jobs_pin=persistent_doc(registry,report['jobs_pin'],CONTROL/'PROBE_JOBS.json.gz')
    need(exact(jobs,expected_jobs),'retained probe jobs differ from independently reconstructed frozen recipe')
    native=validate_probe_native_rows(report,jobs,jobs_pin)
    objects,objects_pin=persistent_doc(registry,report['object_archive_pin'],CONTROL/'PROBE_OBJECTS.json.gz')
    comparisons=validate_object_comparisons(report,objects)
    cleanup,cleanup_pin=registry.doc(cleanup_receipt)
    cleanup_tool,cleanup_tool_pin=registry.doc(cleanup_tool_return)
    validate_probe_cleanup(cleanup,report_pin,tool_pin,objects_pin)
    cleanup_terminal=old.closed_tool(cleanup_tool,cleanup_pin,CLEANUP_STATUS)
    metadata_value,metadata_pin=persistent_doc(registry,cleanup['metadata_archive_pin'])
    metadata=decode_metadata_archive(metadata_value)
    before,before_pin=persistent_doc(registry,cleanup['before_inventory_pin'])
    manifest,changed,_=builder.source_plan('hold-prefix')
    for comparison in report['comparisons']:
        source=comparison['source_pin'];registry.add(source['path'],expected=source,source=True)
        staged=comparison.get('staged_source_pin');archival_pin(staged)
        need(staged['path']==str(Path(PATHS['build'])/'source'/comparison['target']) and
             (staged['sha256'],staged['size_bytes'])==(source['sha256'],source['size_bytes']),
             'staged target differs from its exact canonical scientific source')
        archived_file(metadata,staged)
        need(type(comparison.get('dependency_pins')) is dict,'complete immutable target dependency modules required')
        for path,p in comparison['dependency_pins'].items():
            archival_pin(p);need(p['path']==path and Path(path).suffix=='.mod' and
                Path(path).is_relative_to(PATHS['build']),'probe module dependency outside charged staged source')
            archived_file(metadata,p)
    for row in report['commands']:archived_file(metadata,row['log'])
    validate_effective_gc(archived_file(metadata,report['commands'][0]['log']),BASELINE_GC_POLICY)
    validate_effective_gc(archived_file(metadata,report['commands'][1]['log']),GC_POLICY)
    setup=probe_setup_evidence(registry,report,prep,prep_pin,metadata,manifest)
    audits,audit_jobs=resource_evidence(registry,report,prep,resources)
    for row,job in zip((report['workers'][0],report['workers'][-1]),audit_jobs):
        for field in ('label','argv','original_recipe_argv','cwd','plan_pin','plan_index'):
            need(exact(row.get(field),job[field]),'actual probe audit worker differs from fixed job')
    science=scientific_saved_closure(registry)
    registry.recheck()
    need(os.getuid()==os.geteuid() and all(os.environ.get(k)=='1' for k in repair.THREAD_ENV),
         'same-user single-thread read-only qualifier required')
    return dict(schema=QUALIFICATION_SCHEMA,status=QUALIFICATION_STATUS,scope=str(CONTROL),control='hold-prefix',
        gc_policy=GC_POLICY,baseline_gc_policy=BASELINE_GC_POLICY,limits=LIMITS,resource_caps=CAPS,paths=PATHS,
        source_pins=prep['source_pins'],tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],
        source_manifest_sha256=prep['source_manifest_sha256'],preparation_pin=prep_pin,probe_claim_pin=claim_pin,
        probe_report_pin=report_pin,probe_tool_return_pin=tool_pin,cleanup_receipt_pin=cleanup_pin,
        cleanup_tool_return_pin=cleanup_tool_pin,object_archive_pin=objects_pin,metadata_archive_pin=metadata_pin,
        before_inventory_pin=before_pin,actual_probe_terminal=terminal,actual_cleanup_terminal=cleanup_terminal,
        comparisons=comparisons,probe_native_checks=native,probe_setup_evidence=setup,
        resource_audit_evidence=audits,scientific_saved_closure=science,live_dependency_pins=registry.pins,
        temporary_probe_paths_are_archival_only=True,qualification_is_not_runtime_equivalence=True,
        transport_started=False,initialization_started=False,execution_admitted=False)


def validate_gc_qualification(value,check=lambda:None):
    need(type(value) is dict and value.get('schema')==QUALIFICATION_SCHEMA and value.get('status')==QUALIFICATION_STATUS and
         value.get('scope')==str(CONTROL) and exact(value.get('gc_policy'),GC_POLICY) and
         exact(value.get('baseline_gc_policy'),BASELINE_GC_POLICY) and exact(value.get('limits'),LIMITS) and
         exact(value.get('resource_caps'),CAPS) and exact(value.get('paths'),PATHS),
         'exact same-round GC5/4096 qualification required')
    need(value.get('temporary_probe_paths_are_archival_only') is True and
         value.get('qualification_is_not_runtime_equivalence') is True and
         all(value.get(k) is False for k in ('transport_started','initialization_started','execution_admitted')),
         'GC byte qualification cannot admit runtime execution or numerical claims')
    current=qualify_gc(value['probe_report_pin']['path'],value['probe_tool_return_pin']['path'],
        value['cleanup_receipt_pin']['path'],value['cleanup_tool_return_pin']['path'],check)
    need(exact(current,value),'qualification differs from full actual probe/archive/cleanup recheck')
    return value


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
    need(finite(timeout) and 0<timeout<=290 and seconds<=timeout,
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
    need(report.get('operation')==preparation.get('operation')=='build' and
         exact(report.get('resource_caps'),CAPS) and exact(preparation.get('resource_caps'),CAPS) and
         exact(report.get('gc_qualification_pin'),preparation.get('gc_qualification_pin')) and
         type(report.get('gc_qualification_pin')) is dict,'qualified build-only operation required')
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
        need(exact(request.get('state_pin'),previous_state_pin),'worker state chain is not exact')
        completed,completed_pin=persistent_doc(registry,request['completed_commands_pin'],
            CONTROL/f'COMMANDS_{serial:02d}.json.gz')
        need(exact(completed,gate['commands'][:len(issued)]),'worker did not consume exact completed command prefix')
        need(request.get('bundle_path')==str(CONTROL/f'BUNDLE_{serial:02d}.json.gz') and
             request.get('state_path')==str(CONTROL/f'STATE_{serial:02d}.json.gz'),
             'fixed exclusive bundle/state publication paths required')
        job,jp=persistent_doc(registry,row['plan_pin'],CONTROL/f'WORKER_JOB_{serial:02d}.json.gz')
        expected_job=dict(label=label,argv=[preparation['tool_aliases']['python'],'-B','-s','-S',
            str(RUNTIME/'prefix_control_build_v4.py'),'--request-pin',old.canonical(rp).decode()],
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
        summary,logpin=worker_summary(registry,row)
        need(summary.get('status')=='PASS_PREFIX_BUILD_WORKER' and summary.get('stage')==stage and
             exact(summary.get('next_stage'),bundle.get('next_stage')) and
             summary.get('transport_executed') is False and summary.get('initialization_executed') is False,
             'actual build worker stdout differs from complete bundle')
        same_pin(summary['bundle_pin'],bundle_pin)
        need(exact(summary.get('gc_qualification_pin'),preparation['gc_qualification_pin']) and
             exact(summary.get('gc_policy'),GC_POLICY),'actual worker stdout GC qualification/policy differs')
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
        need(state.get('schema')=='SPOT_PREFIX_BUILD_WORKER_STATE_V4' and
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
    import prefix_control_build_v4 as adapter
    import a1b2a3_prefix_gc_resources as resources
    registry=Registry(check,forbidden_roots=(PATHS['export'],PATHS['build']))
    need(str(candidate)==PATHS['candidate'] and str(preparation_receipt)==str(CONTROL/'PREPARATION_BUILD.json.gz') and
         str(gate_report)==str(CONTROL/'BUILD_GATE.json.gz'), 'fixed new low-resident binding paths required')
    preparation,preppin=registry.doc(preparation_receipt)
    resources.validate_preparation_receipt(preparation,check=check)
    need(preparation['operation']=='build','only qualified formal build may produce a runtime binding')
    qualification,qualification_pin=persistent_doc(registry,preparation['gc_qualification_pin'],CONTROL/'GC_QUALIFICATION.json.gz')
    # The resource validator above fully reconstructed this qualification.
    # Carry every original probe/archive/cleanup dependency into the runtime
    # binding so no necessary evidence remains an unregistered inner reference.
    qualified_tools={p['path'] for p in qualification['tool_pins'].values()}
    for path,p in qualification['live_dependency_pins'].items():
        registry.add(path,expected=p,tool=path in qualified_tools,source=path in qualification['source_pins'])
    for field in ('authorization_pin','resource_report_pin'):
        registry.doc(preparation[field]['path'],expected=preparation[field])
    for field in ('report_pin','tool_return_pin'):
        p=preparation['regression'][field];registry.doc(p['path'],expected=p)
    gate,gatepin=registry.doc(gate_report)
    tool,toolpin=registry.doc(gate_tool_return)
    terminal=validate_build_terminal(tool,gatepin,gate)
    same_pin(gate['preparation_pin'],preppin)
    same_pin(gate['gc_qualification_pin'],qualification_pin)
    claim,claimpin=persistent_doc(registry,gate['build_claim_pin'],CONTROL/'BUILD_LAUNCH.json.gz')
    need(claim.get('schema')=='SPOT_PREFIX_LOWMEM_BUILD_LAUNCH_V1' and
         exact(claim.get('owner_started'),gate['owner_started']) and
         type(claim.get('owner_pid')) is int and claim['owner_pid']>0 and claim['owner_pid']==gate.get('owner_pid') and
         exact(claim.get('limits'),LIMITS) and exact(claim.get('paths'),PATHS) and
         claim.get('operation')=='build' and claim.get('transport_started') is False,'same-build nontransport launch identity required')
    same_pin(claim['preparation_pin'],preppin)
    candidate_facts,manifest,buildreport=old.candidate_closure(registry,candidate,builder)
    same_pin(buildreport['gc_qualification_pin'],qualification_pin)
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
    required={str(Path(__file__).absolute()),str(Path(__file__).with_name('test_a1b2a3_prefix_control_binding_v4.py')),
        str(RUNTIME/'prefix_control_supervisor_v4.py'),str(RUNTIME/'prefix_control_build_v4.py'),str(Path(resources.__file__).absolute())}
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
        gc_qualification_pin=qualification_pin,gc_policy=GC_POLICY,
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
