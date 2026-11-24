"""Pure authority and observation regressions."""
import ast
import copy
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import prefix_forward_terminal_audit_supervisor as s
import prefix_forward_terminal_audit_worker as w
import test_process_frontier_observer as frontier_fixtures
import test_process_pending_observer as pending_fixtures


def staggered_fixture(*args,**kwargs):
    value=frontier_fixtures.staggered_fixture(*args,**kwargs)
    value.backend=s.observer.Backend(value.check,api=value.api,kill0=value.kill,clock=value.clock,
        uid=501,ruid=501,sleep=value.sleeps.append)
    return value


fixtures=SimpleNamespace(Fixture=pending_fixtures.Fixture,row=pending_fixtures.row,
    raw=pending_fixtures.raw,staggered_fixture=staggered_fixture)


def pin(path):
    return dict(path=str(path),size_bytes=1,sha256='a'*64,identity=[1,2,33188,1,1,6,7])


def receipt():
    sources={str(s.ROOT/f'fake-{i}.py'):pin(s.ROOT/f'fake-{i}.py') for i in range(401)}
    sources[str(s.OBSERVER_SOURCE)]=pin(s.OBSERVER_SOURCE)
    sources.update({name:pin(name) for name in s.HISTORY_SOURCE_PATHS})
    debt={k:dict(bytes=n,source_bytes=n,files=1) for k,n in [('build',100),('control',200),('backup',30)]}
    debt['build']['source_bytes']=40
    physical={k:s.ENVELOPES[k]-debt.get(k,{}).get('bytes',0) for k in s.PATHS}
    aliases={k:'/tools/'+k for k in ('fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python')}
    value=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_V1',status='PASS_PREPARATION_ONLY',
        operation='build',scope=str(s.C),control='first-forward-prefix-active-terminal80',paths=dict(s.PATHS),
        accounting_paths=dict(s.ACCOUNTING_PATHS),resource_paths=dict(s.ACCOUNTING_PATHS),new_resource_paths={},
        resource_caps=dict(s.CAPS),limits=dict(s.LIMITS),resource_envelopes=dict(s.MONITOR_ENVELOPES),
        source_resource_envelopes=dict(s.MONITOR_SOURCE_ENVELOPES),source_pins=sources,
        source_closure_sha256=w.digest(sources),source_manifest_sha256='b'*64,
        tool_aliases=aliases,tool_pins={k:pin(v) for k,v in aliases.items()},
        execution_outside_usage=debt,execution_envelopes=dict(physical,export=0),
        source_envelopes={k:s.SOURCE_ENVELOPES[k]-debt.get(k,{}).get('source_bytes',0) for k in s.PATHS},
        envelopes=dict(zip(('export_bytes','build_tree_bytes','candidate_bytes','control_evidence_bytes'),physical.values())),
        observer_policy=dict(s.OBSERVER_POLICY),observer_source_pin=sources[str(s.OBSERVER_SOURCE)],
        observer_qualification_pin=pin(s.HERE/'EXIT_NATIVE_RESULT.json.gz'),
        observer_qualification_tool_pin=pin(s.HERE/'EXIT_NATIVE_RESULT_TOOL_RETURN.json'),
        environment=dict(threads={k:'1' for k in s.THREADS}),readonly_export=True,
        transport_authorized=False,initialization_authorized=False,execution_admitted=False,
        failure_boundary_pin=pin(s.C/'RETRY_BASELINE_002.json.gz'),
        readonly_export_pin=pin(Path(s.PATHS['export'])/'runtime/a1b2a3/source_manifest.json'),
        retained_baseline_pin=pin(s.C/'RETAINED_BASELINE.json.gz'),authorization_pin=pin(s.C/'RESOURCE_AUTHORIZATION.json.gz'),
        resource_report_pin=pin(s.C/'RESOURCES_BUILD.json.gz'),owner_started=900.,measured={},
        read_only_host_binding_pending=True,historical_qualifications_reused=True,
        no_new_cross_path_object_equivalence_claim=True,historical_references={})
    for k in ('qualification_manifest_pin','qualification_pins','implementation_backup','monitor_qualification',
              'inherited_qualification','new_implementation_backup','candidate_test_qualification','exit_boundary_qualification',
              'gc_qualification_pin','copy_qualification_pin','installed_libraries_pin'):value[k]={}
    return value


def proof():
    r=receipt();request=dict(owner_start=1000.,preparation_pin=pin(s.C/'PREPARATION_BUILD.json.gz'),
                            build_claim_pin=pin(s.C/'BUILD_LAUNCH.json.gz'))
    launch=dict(owner_pid=777,owner_started=1000.)
    cleanup=dict(cleanup_complete=True,exit_status_observed=True,deadline_exceeded=False,issues=[],events_dropped=0,
        started_monotonic=1001.75,elapsed_seconds=.125,group_observations=dict(native=dict(state='ABSENT',members=[])),
        native=dict(pid=778,owner_pid=777,state='REAPED',reaped=True,ownership_valid=False,exit_status_observed=True,
            raw_status=0,returncode=0,events_dropped=0,
            events=[dict(operation='waitpid',result='REAPED',pid=778,raw_status=0,returncode=0)]))
    argv=[r['tool_aliases']['python'],'-B','-s','-S',str(s.RESOURCES),'audit','--phase','before',
          '--operation','build','--owner-start','1000.0']
    row=dict(pid=778,owner_pid=777,owner_started=1000.,label='resource-before',role='resource-audit',stage='before',
        launch_attempts=1,raw_status=0,returncode=0,exit_status_observed=True,error=None,timed_out=False,
        start_monotonic=1001.,end_monotonic=1002.,seconds=1.,timeout_seconds=20,cleanup=cleanup,
        argv=argv,original_recipe_argv=argv[:],cwd=str(s.C),
        report_pin=pin(s.C/'RESOURCE_AUDIT_BUILD_BEFORE.json.gz'),plan_pin=pin(s.C/'RESOURCE_BUILD_BEFORE_JOB.json.gz'),
        request_pin=pin(s.C/'RESOURCE_BUILD_BEFORE_JOB.json.gz'),log=pin(s.C/'worker-logs/resource-before.log'))
    audit=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_AUDIT_PREPARATION_RESOURCE_WORKER_V1',
        status='PASS_READONLY_RESOURCE_AUDIT',phase='before',operation='build',owner_started=1000.,owner_pid=777,
        launch_pin=request['build_claim_pin'],transport_started=False,initialization_started=False,execution_admitted=False,
        resources=dict(source_count=405,root_count=228,source_pins=r['source_pins'],source_closure_sha256=r['source_closure_sha256'],
            owner_started=1000.,accounting_paths=dict(s.ACCOUNTING_PATHS),execution_paths=dict(s.PATHS),phase='before',operation='build',
            forecast=dict(gates={k:True for k in ('fresh','source','history','free','output','control','log')})))
    audit['audit_context_summary']=context_fixture(audit['resources'])
    row['context_summary_sha256']=w.digest(audit['audit_context_summary'])
    value=dict(schema=w.ATTESTATION_SCHEMA,status=w.ATTESTATION_STATUS,owner_pid=777,owner_started=1000.,created_monotonic=1003.,
        preparation_pin=request['preparation_pin'],launch_pin=request['build_claim_pin'],source_count=405,
        source_closure_sha256=r['source_closure_sha256'],source_manifest_sha256=r['source_manifest_sha256'],
        tool_pins_sha256=w.digest(r['tool_pins']),tool_aliases_sha256=w.digest(r['tool_aliases']),environment=r['environment'],
        before_audit_row=row,full_historical_audit_verified=True,transport_started=False,execution_admitted=False)
    return value,request,r,launch,audit


def context_fixture(resources):
    counts={k:1 for k in ('basis','baseline','retained','qualification','native_document',
        'historical_qualifications','tools','live_accounting','native_registry_basis','native_original_basis')}
    fence=dict(root_count=228,entries=1000,sha256='b'*64)
    return dict(schema=w.AUDIT_CONTEXT_SCHEMA,status=w.AUDIT_CONTEXT_STATUS,source_count=405,
        source_closure_sha256=resources['source_closure_sha256'],owner_started=resources['owner_started'],
        owner_pid=777,invocation_pid=778,phase=resources['phase'],entered_monotonic=1001.1,
        finished_monotonic=1001.9,validation_counts=counts,first_metadata_fence=fence,
        last_metadata_fence=copy.deepcopy(fence),context_closed=True,qualification_scope_unchanged=True)


class ScopeTests(unittest.TestCase):
    def test_scope_and_limits(self):
        r=receipt();self.assertIs(w.validate_preparation_shape(r),r)
        self.assertEqual((w.SOURCE_COUNT,s.SOURCE_COUNT),(405,405));self.assertEqual(w.PATHS,s.PATHS)
        self.assertEqual(w.ROOT,s.ROOT);self.assertEqual(s.HERE,s.C/'SOURCE')
        self.assertEqual(Path(s.PATHS['build']).relative_to(s.ACCOUNTING_PATHS['build']),Path(s.MUTABLE_RELATIVE))
        self.assertEqual(s.C.relative_to(s.ACCOUNTING_PATHS['control']),Path(s.MUTABLE_RELATIVE))
        self.assertEqual(s.LIMITS,s.shared.LIMITS);self.assertEqual(s.STAGE_SEQUENCE,s.shared.STAGE_SEQUENCE)
        self.assertEqual(w.GC_POLICY,w.shared.GC_POLICY);self.assertEqual(w.REQUEST_FIELDS,w.shared.REQUEST_FIELDS)
        self.assertEqual(w.STATE_FIELDS,w.shared.STATE_FIELDS)
        self.assertEqual(s.FINAL_RECEIPT_RESERVE,256*1024)
        self.assertEqual(r['source_envelopes']['build'],64*2**20-40)
        self.assertEqual(r['execution_envelopes']['build'],512*2**20-100)
        self.assertEqual(s.CAPS,dict(fresh_bytes=77*2**27,source_bytes=688*2**20))
        self.assertEqual(s.MONITOR_ENVELOPES['control'],103*2**20//4)
        self.assertEqual(s.MONITOR_SOURCE_ENVELOPES['backup'],29*2**20//4)
        self.assertEqual(s.OBSERVER_SOURCE,s.C.parent.parent/'SOURCE/PENDING_CANDIDATE/process_pending_observer.py')

    def test_scope_refusals(self):
        for kind in ('source','physical','backup-credit','childpath','oldschema','authorize','missing-source','extra'):
            r=receipt()
            if kind=='source':r['source_envelopes']['build']+=60
            elif kind=='physical':r['execution_envelopes']['build']+=100
            elif kind=='backup-credit':r['execution_outside_usage']['backup']['source_bytes']=0
            elif kind=='childpath':r['paths']['control']=str(s.C.parent)
            elif kind=='oldschema':r['schema']=r['schema'].replace('AUDIT','PENDING')
            elif kind=='authorize':r['transport_authorized']=True
            elif kind=='missing-source':r['source_pins'].pop(next(iter(r['source_pins'])))
            else:r['surprise']=True
            with self.subTest(kind=kind),self.assertRaises((s.Refusal,RuntimeError)):w.validate_preparation_shape(r)

    def test_history_readers_are_exact_dependencies_not_just_a_count(self):
        self.assertEqual(s.HISTORY_SOURCE_PATHS,w.HISTORY_SOURCE_PATHS)
        self.assertEqual(len(s.HISTORY_SOURCE_PATHS),3)
        for missing in s.HISTORY_SOURCE_PATHS:
            changed=receipt();changed['source_pins'].pop(missing)
            foreign=str(s.C/'unreviewed_history_reader.py')
            changed['source_pins'][foreign]=pin(foreign)
            changed['source_closure_sha256']=w.digest(changed['source_pins'])
            self.assertEqual(len(changed['source_pins']),405)
            with self.subTest(missing=missing),self.assertRaises((s.Refusal,RuntimeError)):
                w.validate_preparation_shape(changed)

    def test_ps_reaping_unchanged(self):
        self.assertIs(s.Supervisor.group,s.shared.Supervisor.group)
        self.assertIs(s.Supervisor.close_active,s.shared.Supervisor.close_active)
        obj=object.__new__(s.Supervisor);obj.sampling=False
        with patch.object(s.shared.Supervisor,'table',return_value=['ps']) as table:
            self.assertEqual(obj.table(123),['ps']);table.assert_called_once_with(123)
        obj.sampling=True
        with patch.object(obj,'native_table',return_value=['native']) as native:
            self.assertEqual(obj.table(),['native']);native.assert_called_once_with()

    def test_only_declared_runtime_layers_are_binary(self):
        for prefix in ('runtime/','REBUILD_02/runtime/','REBUILD_02/REBUILD_03/runtime/','REBUILD_02/REBUILD_03/REBUILD_04/runtime/','REBUILD_02/REBUILD_03/REBUILD_04/REBUILD_05/runtime/'):
            for name in s.RUNTIME_NAMES:self.assertTrue(s.binary_eligible('build',prefix+name))
        for prefix in ('unknown/runtime/','REBUILD_03/runtime/','REBUILD_02/other/runtime/'):
            self.assertFalse(s.binary_eligible('build',prefix+s.RUNTIME_NAMES[0]))
        self.assertFalse(s.binary_eligible('control',s.RUNTIME_NAMES[0]))
        with self.assertRaises(s.Refusal):s.binary_eligible('build','../runtime/'+s.RUNTIME_NAMES[0])


class AuditContextTests(unittest.TestCase):
    def test_current_before_and_after_identity_are_separate(self):
        for phase in ('before','after'):
            resources=proof()[-1]['resources'];resources['phase']=phase
            context=context_fixture(resources)
            self.assertIs(w.validate_audit_context_summary(context,resources,owner_pid=777),context)
            changed=copy.deepcopy(resources);changed['phase']='after' if phase=='before' else 'before'
            with self.assertRaises(RuntimeError):w.validate_audit_context_summary(context,changed)

    def test_offline_scope_mutation_incomplete_fence_or_cached_live_values_refused(self):
        for kind in ('oldscope','oldschema','owner','child','digest','open','missing','duplicate',
                     'fence','roots','entries','twenty','absolute','false-qualification'):
            resources=proof()[-1]['resources'];context=context_fixture(resources)
            if kind=='oldscope':context['source_count']=392
            elif kind=='oldschema':context['schema']='SPOT_PENDING_AUDIT_CONTEXT_ANALYSIS_V1'
            elif kind=='owner':context['owner_pid']=779
            elif kind=='child':context['invocation_pid']=777
            elif kind=='digest':context['source_closure_sha256']='0'*64
            elif kind=='open':context['context_closed']=False
            elif kind=='missing':context['validation_counts'].pop('retained')
            elif kind=='duplicate':context['validation_counts']['live_accounting']=2
            elif kind=='fence':context['last_metadata_fence']['sha256']='c'*64
            elif kind=='roots':context['first_metadata_fence']['root_count']=227
            elif kind=='entries':context['first_metadata_fence']['entries']=True
            elif kind=='twenty':context['finished_monotonic']=context['entered_monotonic']+20
            elif kind=='absolute':context['entered_monotonic']=1290.;context['finished_monotonic']=1290.1
            else:context['qualification_scope_unchanged']=False
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):
                w.validate_audit_context_summary(context,resources,owner_pid=777)

    def test_actual_attestation_binds_context_to_raw_child_and_window(self):
        for kind in ('child','early','late','digest','missing-digest'):
            value,request,receipt_value,launch,audit=proof();context=audit['audit_context_summary']
            if kind=='child':context['invocation_pid']+=1
            elif kind=='early':context['entered_monotonic']=1000.9
            elif kind=='late':context['finished_monotonic']=1002.1
            elif kind=='digest':value['before_audit_row']['context_summary_sha256']='0'*64
            else:value['before_audit_row'].pop('context_summary_sha256')
            if kind in ('child','early','late'):
                value['before_audit_row']['context_summary_sha256']=w.digest(context)
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):
                w.validate_execution_attestation(value,request,receipt_value,launch,audit,parent_pid=777,now=1004.)

    def test_formal_path_does_not_reuse_offline_analysis_or_recursive_collect(self):
        tree=ast.parse(inspect.getsource(w.audit_resources))
        calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call)]
        attrs=[node.func.attr for node in calls if isinstance(node.func,ast.Attribute)]
        self.assertNotIn('analyze',attrs);self.assertNotIn('collect',attrs);self.assertNotIn('full_resources',attrs)
        self.assertEqual(attrs.count('metadata_fence'),2)
        self.assertEqual(attrs.count('frozen_basis'),1)
        assignments=[node for node in ast.walk(tree) if isinstance(node,ast.Attribute) and isinstance(node.ctx,ast.Store)]
        self.assertNotIn('worker_started',[node.attr for node in assignments])
        self.assertNotIn('publish',attrs)

    def test_only_scope_free_frozen_primitives_are_reused(self):
        tree=ast.parse(inspect.getsource(w.audit_resources))
        members={node.attr for node in ast.walk(tree) if isinstance(node,ast.Attribute) and
                 isinstance(node.value,ast.Name) and node.value.id=='audit'}
        self.assertEqual(members,{'__file__','PhaseContext','metadata_fence'})

    def test_native_plan_requires_current405_and_all_explicit_frozen_sources(self):
        native=importlib.import_module('process_audit_native_validation')
        parent=dict(source_pins={str(s.ROOT/f'old-{i}.py'):pin(s.ROOT/f'old-{i}.py') for i in range(390)},
                    tool_aliases={'python':'/fake/python'})
        sources=dict(parent['source_pins'])
        for name in ('audit_context.py','test_audit_context.py'):
            path=native.AUDIT_CANDIDATE/name;sources[str(path)]=pin(path)
        for name in native.resources.implementation_source_paths()|native.resources.history_source_paths():
            sources[name]=pin(name)
        values=dict(zip(native.VALUE_FIELDS,(1,1,1,8*2**30)))
        value=native.plan_template(preparation=parent,preparation_pin=pin(native.PARENT_PREPARATION),
            resource_pin=pin(native.R/'EXIT_NATIVE_RESOURCES_001.json.gz'),
            resource_tool_pin=pin(native.R/'EXIT_NATIVE_RESOURCES_001_TOOL_RETURN.json.gz'),
            source_pins=sources,resource_values=values,filesystem_free_bytes=9*2**30,
            baseline_backup_bytes=1,authorization_statement='current six-case native qualification only')
        self.assertEqual(len(value['jobs']),6);self.assertEqual(value['source_count'],405)
        for kind in ('oldcount','archived402','missing-audit','parent-change','substituted-history'):
            changed=copy.deepcopy(value)
            if kind=='oldcount':changed['source_count']=390
            elif kind=='archived402':changed['source_count']=402
            elif kind=='missing-audit':changed['source_pins'].pop(str(native.AUDIT_CANDIDATE/'audit_context.py'))
            elif kind=='substituted-history':
                changed['source_pins'].pop(next(iter(native.HISTORY_SOURCE_PATHS)))
                foreign=str(native.C/'unreviewed_history_reader.py');changed['source_pins'][foreign]=pin(foreign)
            else:changed['source_pins'][next(iter(parent['source_pins']))]['sha256']='b'*64
            changed['source_closure_sha256']=native.resources.digest(changed['source_pins'])
            with self.subTest(kind=kind),self.assertRaises(native.Refusal):native.validate_plan(changed,parent)


class AttestationTests(unittest.TestCase):
    def test_complete_audit(self):
        args=proof();self.assertIs(w.validate_execution_attestation(*args,parent_pid=777,now=1004.),args[0])

    def test_authority_refusals(self):
        for kind in ('parent','clock','source','tool','oldphase','cachedexit','rawbool','orphan','unknownwait','timeout','gate','nonegates','argv','missingfield'):
            args=proof();v,req,r,launch,audit=args;row=v['before_audit_row']
            if kind=='parent':v['owner_pid']=123
            elif kind=='clock':v['created_monotonic']=1301.
            elif kind=='source':v['source_closure_sha256']='f'*64
            elif kind=='tool':v['tool_pins_sha256']='f'*64
            elif kind=='oldphase':audit['phase']='after'
            elif kind=='cachedexit':row['exit_status_observed']=False
            elif kind=='rawbool':row['raw_status']=False
            elif kind=='orphan':row['cleanup']['group_observations']['native']['members']=[999]
            elif kind=='unknownwait':row['cleanup']['native']['events']=[]
            elif kind=='timeout':row['timeout_seconds']=21
            elif kind=='gate':audit['resources']['forecast']['gates']['source']=False
            elif kind=='nonegates':audit['resources']['forecast']['gates']={}
            elif kind=='argv':row['argv']=row['argv']+['--skip-history']
            else:v.pop('full_historical_audit_verified')
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):
                w.validate_execution_attestation(*args,parent_pid=777,now=1004.)

    def test_worker_checks_current_identity(self):
        code=inspect.getsource(w.run_worker);tree=ast.parse(code)
        self.assertIn('verify_execution_attestation(request,receipt,launch,gate.checkpoint)',code)
        self.assertNotIn('validate_preparation_evidence',code)
        self.assertFalse(any(isinstance(n,(ast.Import,ast.ImportFrom)) for n in ast.walk(tree)))
        verifier=inspect.getsource(w.verify_execution_attestation)
        for text in ('sources.items()','io.tool_pin','verify_outside_snapshot','os.getppid()','old.tool_output'):
            self.assertIn(text,verifier)
        owner=inspect.getsource(s.run_build)
        self.assertLess(owner.index("audit_resources(owner,'before'"),owner.index('publish_execution_attestation(owner)'))
        self.assertLess(owner.index('publish_execution_attestation(owner)'),owner.index("stage='prepare'"))
        self.assertIn('json.loads(raw_json(owner.process_observation))',owner)


class ObservationTests(unittest.TestCase):
    def test_summary_preserves_frontier_and_closed_proofs(self):
        v=fixtures.staggered_fixture(births=3).snapshot();before=copy.deepcopy(v)
        summary=s.new_observation(1.);s.record_observation(summary,v,1.25,1.5);s.close_observation(summary,2.)
        self.assertEqual(v,before)
        self.assertEqual(summary['backend_counters']['proven_addition_repairs'],1)
        self.assertEqual(summary['backend_counters']['proven_frontier_repairs'],1)
        self.assertEqual(summary['backend_counters']['instability_retries'],0)
        self.assertEqual(summary['topology_evidence'],[dict(sample_index=1,event=e) for e in v['topology_evidence']])
        self.assertEqual(summary['topology_repair_records'],[dict(sample_index=1,repair=e) for e in v['topology_repair_records']])
        self.assertEqual(summary['peak_snapshot']['topology_evidence'],v['topology_evidence'])
        self.assertEqual(summary['peak_snapshot']['frontier_protocol'],s.observer.SCHEMA)
        broken=copy.deepcopy(v);broken['topology_repair_records']=[]
        with self.assertRaises(RuntimeError):s.record_observation(s.new_observation(),broken,1.,2.)

    def test_nonpeak_frontier_proofs_and_initial_sample_remain_counted(self):
        initial=fixtures.Fixture({100:fixtures.row(100,1,100,8*2**20),
                                  101:fixtures.row(101,100,101)}).snapshot()
        later=fixtures.staggered_fixture().snapshot()
        summary=s.new_observation(1.)
        s.record_observation(summary,initial,1.25,1.5)
        s.record_observation(summary,later,2.,2.25)
        self.assertEqual(summary['samples'],2)
        self.assertEqual(summary['backend_counters']['batches'],2)
        self.assertEqual(summary['backend_counters']['proven_frontier_repairs'],1)
        self.assertEqual(summary['peak_snapshot'],s.snapshot_evidence(initial))
        self.assertEqual(summary['topology_evidence'],[dict(sample_index=2,event=e) for e in later['topology_evidence']])
        self.assertEqual(summary['topology_repair_records'],[dict(sample_index=2,repair=e) for e in later['topology_repair_records']])
        self.assertFalse(summary['all_samples_retained'])

    def test_new_protocol_counter_and_complete_restart_are_mandatory(self):
        for kind in ('protocol','counter','uncertain','closed'):
            value=fixtures.staggered_fixture().snapshot()
            if kind=='protocol':value.pop('frontier_protocol')
            elif kind=='counter':value['metrics']['proven_frontier_repairs']=0
            elif kind=='uncertain':value['metrics']['instability_retries']=1
            else:value['topology_repair_records'][0]['restart_from']='final_task'
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):
                s.record_observation(s.new_observation(),value,1.,2.)

    def test_refusal_keeps_partial_rss(self):
        obj=object.__new__(s.Supervisor);obj.sampled_peak=1;obj.peak_rows=[];obj.metrics={}
        obj.active=None;obj.active_pgid=None
        error=RuntimeError('refused topology');error.observation_evidence=dict(partial_observed=dict(rss_bytes=12345,charged_rss_rows=[[1,0,1,13]]))
        obj.backend=SimpleNamespace(snapshot=lambda *a:(_ for _ in ()).throw(error))
        from contextlib import nullcontext
        with patch.object(s,'measure',return_value=nullcontext()),self.assertRaises(RuntimeError):obj.native_table()
        self.assertEqual(obj.sampled_peak,12345);self.assertEqual(obj.peak_rows,[[1,0,1,13]])
        self.assertEqual(s.error_record(error)['observation_evidence'],error.observation_evidence)


class PendingObservationTests(unittest.TestCase):
    def test_settled_wait_is_counted_and_preserved_in_all_five_streams(self):
        value=pending_fixtures.settlement_fixture().snapshot();saved=copy.deepcopy(value)
        summary=s.new_observation(1.);s.record_observation(summary,value,1.25,1.5)
        self.assertEqual(summary['pending_protocol'],s.observer.PENDING_PROTOCOL)
        self.assertEqual(summary['pending_rechecks'],
            [dict(sample_index=1,recheck=r) for r in value['pending_rechecks']])
        for name in s.observer.PENDING_METRICS:
            self.assertEqual(summary['backend_counters'][name],value['metrics'][name])
        self.assertEqual(summary['backend_counters']['exit_boundary_yield_seconds'],.002)
        self.assertEqual(summary['backend_counters']['instability_retries'],0)
        self.assertEqual(summary['peak_snapshot'],s.snapshot_evidence(value))
        self.assertEqual(summary['peak_snapshot']['pending_rechecks'],value['pending_rechecks'])
        self.assertEqual(value,saved)

    def test_nonpeak_recheck_retains_global_and_job_sample_indices(self):
        initial=fixtures.Fixture({100:fixtures.row(100,1,100,8*2**20),
                                  101:fixtures.row(101,100,101)}).snapshot()
        later=pending_fixtures.settlement_fixture().snapshot()
        global_summary=s.new_observation(1.);job_summary=s.new_observation(2.)
        s.record_observation(global_summary,initial,1.1,1.2)
        s.record_observation(global_summary,later,2.1,2.2)
        s.record_observation(job_summary,later,2.1,2.2)
        self.assertEqual(global_summary['peak_snapshot'],s.snapshot_evidence(initial))
        self.assertEqual(global_summary['pending_rechecks'],
            [dict(sample_index=2,recheck=r) for r in later['pending_rechecks']])
        self.assertEqual(job_summary['pending_rechecks'],
            [dict(sample_index=1,recheck=r) for r in later['pending_rechecks']])
        self.assertEqual(global_summary['backend_counters']['pending_settled_exits'],1)
        self.assertEqual(job_summary['backend_counters']['pending_second_checks'],1)
        self.assertEqual(initial['pending_rechecks'],[])

    def test_each_new_counter_protocol_record_and_charged_wait_is_checked(self):
        for kind in (*s.observer.PENDING_METRICS,'yield','missing','protocol','sample-protocol','false-gone'):
            value=pending_fixtures.settlement_fixture().snapshot();summary=s.new_observation()
            if kind in s.observer.PENDING_METRICS:value['metrics'][kind]+=1
            elif kind=='yield':value['metrics']['exit_boundary_yield_seconds']=0.
            elif kind=='missing':value['pending_rechecks']=[]
            elif kind=='protocol':value['pending_protocol']='old'
            elif kind=='sample-protocol':summary['pending_protocol']='old'
            else:value['exit_boundary_evidence'][0]['kill0'][-1]={'state':'EXISTS','errno':None}
            with self.subTest(kind=kind),self.assertRaises(s.Refusal):
                s.record_observation(summary,value,1.,2.)

    def test_fifth_stream_counts_toward_existing_record_and_byte_caps(self):
        value=pending_fixtures.settlement_fixture().snapshot()
        for kind in ('count','bytes'):
            summary=s.new_observation()
            summary['pending_rechecks']=([dict(sample_index=1,recheck=value['pending_rechecks'][0])]*512
                if kind=='count' else [dict(sample_index=1,recheck={'bounded_fixture':'x'*262144})])
            with self.subTest(kind=kind),self.assertRaises(s.Refusal):
                s.record_observation(summary,value,1.,2.)

    def test_frozen_four_stream_shape_cannot_be_used_as_current_sample(self):
        value=frontier_fixtures.Fixture().snapshot()
        with self.assertRaises(s.Refusal):s.record_observation(s.new_observation(),value,1.,2.)
        self.assertEqual(value['metrics']['proven_frontier_repairs'],0)

    def test_permanent_digest_covers_fifth_stream_and_preserves_raw_exit_fields(self):
        value=pending_fixtures.settlement_fixture().snapshot();summary=s.new_observation()
        s.record_observation(summary,value,1.,2.)
        row=dict(label='compile-one',argv=['/tools/fc','-c','a.f'],raw_status=0,returncode=0,
            cleanup={'cleanup_complete':True},log=pin(s.C/'log'),process_observation=summary)
        original=copy.deepcopy(row);saved=w.permanent_command(row)
        self.assertEqual(row,original)
        self.assertEqual({k:v for k,v in saved.items() if k!='process_observation_sha256'},
                         {k:v for k,v in row.items() if k!='process_observation'})
        self.assertEqual(saved['process_observation_sha256'],w.source.sha_bytes(w.recipe.canonical(summary)))
        changed=copy.deepcopy(row);changed['process_observation']['pending_rechecks'][0]['recheck']['pid']+=1
        self.assertNotEqual(w.permanent_command(changed)['process_observation_sha256'],saved['process_observation_sha256'])
        report=dict(commands=[row],transport_executed=False)
        self.assertEqual(w.old.decode(w.permanent_report_bytes(report)),w.permanent_report(report))

    def test_failure_retains_fifth_stream_and_exact_conservative_rss(self):
        fixture=pending_fixtures.Fixture()
        import errno
        fixture.api.tasks[102]=[OSError(errno.ESRCH,'held')]*3
        with self.assertRaises(s.observer.Refusal) as caught:fixture.snapshot()
        failure=caught.exception;proof=copy.deepcopy(failure.observation_evidence)
        obj=object.__new__(s.Supervisor);obj.sampled_peak=0;obj.peak_rows=[];obj.metrics={}
        obj.active=None;obj.active_pgid=None
        obj.backend=SimpleNamespace(snapshot=lambda *a:(_ for _ in ()).throw(failure))
        from contextlib import nullcontext
        with patch.object(s,'measure',return_value=nullcontext()),self.assertRaises(s.observer.Refusal):obj.native_table()
        self.assertEqual(obj.sampled_peak,proof['partial_observed']['rss_bytes'])
        self.assertEqual(s.error_record(failure)['observation_evidence'],proof)
        self.assertEqual(len(proof['pending_rechecks']),2)
        self.assertEqual(proof['metrics']['pending_settled_exits'],0)


class OutsideTests(unittest.TestCase):
    def model(self):
        roots={role:'/fake/'+role for role in ('build','control','backup')}
        info=SimpleNamespace(st_dev=1,st_ino=2,st_mode=stat.S_IFDIR|0o700,st_uid=501,st_gid=20,
                             st_nlink=3,st_size=64,st_mtime_ns=123,st_ctime_ns=456)
        stable=[1,2,info.st_mode,501,20]
        data=dict(retained_roots={},outside_binary_pins={},new_scope=dict(w.PATHS),execution_outside_usage={})
        for role,root in roots.items():
            data['retained_roots'][role]=dict(root=root,mutable_children=[w.MUTABLE_RELATIVE],append_only=False,
                children=['REBUILD_02','root.json'],directories={'.':stable,'REBUILD_02':stable,
                    'REBUILD_02/REBUILD_03':stable,'REBUILD_02/REBUILD_03/REBUILD_04':stable},
                files={name:pin(Path(root)/name) for name in
                    ('root.json','REBUILD_02/old.json','REBUILD_02/REBUILD_03/failed.json','REBUILD_02/REBUILD_03/REBUILD_04/failed.json')})
        def walk(root,**kwargs):
            root=Path(root)
            yield str(root),['REBUILD_02'],['root.json']
            yield str(root/'REBUILD_02'),['REBUILD_03'],['old.json']
            yield str(root/'REBUILD_02/REBUILD_03'),['REBUILD_04'],['failed.json']
            children=['REBUILD_05']
            yield str(root/'REBUILD_02/REBUILD_03/REBUILD_04'),children,['failed.json']
            if 'REBUILD_05' in children:raise AssertionError('must exclude only final current child')
        return roots,info,data,walk

    def test_previous_rebuild_is_verified_but_current_nested_child_is_not(self):
        roots,info,value,walk=self.model();verified=[]
        with patch.object(w,'ACCOUNTING_PATHS',roots),patch.object(w.os,'walk',side_effect=walk), \
             patch.object(Path,'lstat',return_value=info),patch.object(Path,'is_symlink',return_value=False), \
             patch.object(w,'verify_source',side_effect=lambda value,check:verified.append(value['path'])):
            self.assertIs(w.verify_outside_snapshot(value,lambda:None),value)
        self.assertEqual(set(verified),{str(Path(root)/name) for root in roots.values()
            for name in ('root.json','REBUILD_02/old.json','REBUILD_02/REBUILD_03/failed.json','REBUILD_02/REBUILD_03/REBUILD_04/failed.json')})

    def test_old_scope_exclusion_or_missing_previous_file_is_rejected(self):
        for kind in ('exclusion','oldfile','rootmembers','ancestor'):
            roots,info,value,walk=self.model();saved=value['retained_roots']['build']
            if kind=='exclusion':saved['mutable_children']=['REBUILD_02']
            elif kind=='oldfile':saved['files'].pop('REBUILD_02/old.json')
            elif kind=='rootmembers':saved['children'].remove('REBUILD_02')
            else:saved['directories']['REBUILD_02']=[9]*5
            with self.subTest(kind=kind),patch.object(w,'ACCOUNTING_PATHS',roots), \
                 patch.object(w.os,'walk',side_effect=walk),patch.object(Path,'lstat',return_value=info), \
                 patch.object(Path,'is_symlink',return_value=False),patch.object(w,'verify_source'), \
                 self.assertRaises(RuntimeError):w.verify_outside_snapshot(value,lambda:None)


class NativeFrontierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native=importlib.import_module('process_audit_native_validation')

    def marker(self,path,value):
        raw=(json.dumps(value,sort_keys=True)+'\n').encode()
        return dict(value=value,pin=dict(path=str(path),size_bytes=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),identity=[1,2,33188,1,len(raw),6,7]))

    def command(self):
        n=self.native;value=fixtures.staggered_fixture().snapshot();event=value['topology_evidence'][0]
        start,end=event['started_monotonic'],event['finished_monotonic'];span=end-start
        files=n.paths('controlled-frontier-chain');steps=[];reaped=[]
        for index,pid in enumerate((102,103)):
            born=dict(pid=pid,ppid=(101,102)[index],pgid=101,index=index)
            when=(start-.004,start-.002) if index==0 else (start+span/3,start+2*span/3)
            steps.append(dict(index=index,started_monotonic=when[0],finished_monotonic=when[1],
                original_kernel_group_ids=list(event['before' if index==0 else 'after']['group']),
                born=self.marker(files['born'+str(index)],born)))
            wait=dict(pid=pid,wait_pid=pid,raw_status=0,returncode=0,owner_pid=(101,102)[index])
            reaped.append(self.marker(files['reaped'+str(index)],wait))
        return dict(pid=101,observer_samples=[dict(started=start-.01,finished=end+.01,snapshot=value)],
            helper_reap=dict(reaps=[x['value'] for x in reaped]),frontier_driver=dict(
                kind='actual-pgrp-reads-interleaved-two-birth-frontier',kernel_results_synthesized=False,
                production_observer_source_modified=False,steps=steps,reaped=reaped))

    def test_actual_producer_shape_links_two_markers_kernel_frames_and_independent_reader(self):
        command=self.command();saved=copy.deepcopy(command)
        self.assertIs(self.native.validate_frontier_driver(command,100),command['frontier_driver'])
        self.assertEqual(command,saved)
        self.assertEqual(command['observer_samples'][0]['snapshot']['metrics']['batches'],1)
        self.assertEqual(self.native.CASES,('rapid-normal-exit','indirect-held-zombie','direct-raw-reap',
            'controlled-birth-chain','controlled-frontier-chain','post-yield-indirect-exit'))

    def test_synthesized_answers_clock_task_identity_rawwait_and_missing_proof_rejected(self):
        for kind in ('synthesized','source','group','clock','parent','wait','closed','missing'):
            command=self.command();proof=command['frontier_driver'];step=proof['steps'][1]
            if kind=='synthesized':proof['kernel_results_synthesized']=True
            elif kind=='source':proof['production_observer_source_modified']=True
            elif kind=='group':step['original_kernel_group_ids'].append(103)
            elif kind=='clock':step['started_monotonic']=proof['steps'][0]['started_monotonic']
            elif kind=='parent':step['born']['value']['ppid']=100
            elif kind=='wait':proof['reaped'][0]['value']['raw_status']=256
            elif kind=='closed':command['observer_samples'][0]['snapshot']['metrics']['proven_addition_repairs']=1
            else:proof['steps'].pop()
            with self.subTest(kind=kind),self.assertRaises(self.native.Refusal):
                self.native.validate_frontier_driver(command,100)

    def test_driver_returns_original_kernel_objects_and_only_schedules_two_barriers(self):
        n=self.native;files=n.paths('controlled-frontier-chain');row=dict(pid=101)
        originals=[[101],[101,102],[101,102,103]];pending=list(originals);markers=[];reads=[]
        api=SimpleNamespace(list_ids=lambda kind,arg:pending.pop(0),task_info=lambda pid:('actual-task',pid))
        owner=SimpleNamespace(marker=markers.append,rss_only_transition=lambda:None)
        def read(path,bound):
            self.assertEqual(bound,4096);reads.append(path)
            index=len(reads)-1;item=self.marker(path,dict(pid=102+index,ppid=101+index,pgid=101,index=index))
            return item['value'],item['pin']
        driver=n.FrontierAPI(api,owner,row,files,10.)
        with patch.object(Path,'exists',return_value=True),patch.object(n.shared,'read',side_effect=read), \
             patch.object(n.time,'monotonic',side_effect=[1.,1.1,1.2,1.3]):
            for expected in originals:self.assertIs(driver.list_ids(n.observer.old.PGRP_ONLY,101),expected)
        self.assertEqual(markers,[files['exit'],files['frontier']])
        self.assertEqual(reads,[files['born0'],files['born1']])
        self.assertEqual([x['original_kernel_group_ids'] for x in row['frontier_driver']['steps']],originals[:2])
        self.assertEqual(driver.task_info(102),('actual-task',102))

    def test_driver_never_releases_for_other_group_or_parent_filter_and_wait_is_bounded(self):
        n=self.native;files=n.paths('controlled-frontier-chain');markers=[];answer=[101]
        api=SimpleNamespace(list_ids=lambda kind,arg:answer,task_info=lambda pid:pid)
        owner=SimpleNamespace(marker=markers.append,rss_only_transition=lambda:None)
        row=dict(pid=101);driver=n.FrontierAPI(api,owner,row,files,10.)
        self.assertIs(driver.list_ids(n.observer.old.PPID_ONLY,101),answer)
        self.assertIs(driver.list_ids(n.observer.old.PGRP_ONLY,999),answer)
        self.assertEqual(markers,[])
        with patch.object(Path,'exists',return_value=False), \
             patch.object(n.time,'monotonic',side_effect=[1.,3.]),self.assertRaises(n.Refusal):
            driver.list_ids(n.observer.old.PGRP_ONLY,101)
        self.assertEqual(markers,[files['exit']]);self.assertEqual(row['frontier_driver']['steps'],[])


class NativePendingTests(unittest.TestCase):
    marker=NativeFrontierTests.marker

    @classmethod
    def setUpClass(cls):cls.native=importlib.import_module('process_audit_native_validation')

    def command(self):
        import errno
        n=self.native;f=pending_fixtures.Fixture();live=f.snapshot();live_end=f.clock()
        f.api.tasks[102]=[f.api.rows[102],OSError(errno.ESRCH,'held')];f.kill_scripts[102]=[None,f.disappear(102)]
        snap=f.snapshot();event=snap['exit_boundary_evidence'][0];check=snap['pending_rechecks'][0]
        start=event['started_monotonic'];span=check['sleep_started_monotonic']-start
        files=n.paths('post-yield-indirect-exit');raw=dict(pid=102,wait_pid=102,raw_status=0,returncode=0)
        held=dict(schema='SPOT_EXIT_NATIVE_HELD_V1',parent_pid=101,target_pid=102,pipe_eof=True,waitpid_called=False)
        release=pin(files['release_reap']);release.update(size_bytes=2,sha256=hashlib.sha256(b'1\n').hexdigest());release['identity'][4]=2
        return dict(pid=101,ready=dict(target_pid=102),held=held,
            held_pin=self.marker(files['held'],held)['pin'],helper_reap=dict(reaps=[raw]),
            observer_samples=[dict(started=live_end-.001,finished=live_end,snapshot=live),
                dict(started=start-.000001,finished=f.clock(),snapshot=snap)],
            pending_driver=dict(kind='actual-exists-then-helper-reap-before-production-yield',
                kernel_results_synthesized=False,production_observer_source_modified=False,pid=102,
                first_call_started=start+span*.1,first_call_finished=start+span*.3,
                release_finished=start+span*.5,returned_monotonic=start+span*.8,
                first_result=dict(state='EXISTS',errno=None),release_pin=release,
                raw_wait=raw,raw_wait_pin=self.marker(files['reaped0'],raw)['pin']))

    def test_producer_snapshots_match_raw_reap_and_yield(self):
        command=self.command();before=copy.deepcopy(command)
        for sample in command['observer_samples']:
            self.native.evidence.validate_snapshot(sample['snapshot'],owner_pid=100,direct_pid=101,uid=501,ruid=501)
        self.assertIs(self.native.validate_pending_driver(command,100),command['pending_driver'])
        self.assertEqual(command,before)

    def test_false_driver_evidence_is_rejected(self):
        for kind in ('synthesized','modified','target','first-result','release','raw','held','second-result',
                     'clock','no-live','zero-rss','two-settlements','closure','prior'):
            command=self.command();proof=command['pending_driver'];snap=command['observer_samples'][1]['snapshot']
            if kind=='synthesized':proof['kernel_results_synthesized']=True
            elif kind=='modified':proof['production_observer_source_modified']=True
            elif kind=='target':proof['pid']=101
            elif kind=='first-result':proof['first_result']['state']='ABSENT'
            elif kind=='release':proof['release_pin']['sha256']='f'*64
            elif kind=='raw':proof['raw_wait']['raw_status']=256
            elif kind=='held':command['held']['waitpid_called']=True
            elif kind=='second-result':snap['exit_boundary_evidence'][0]['kill0'][1]={'state':'EXISTS','errno':None}
            elif kind=='clock':proof['returned_monotonic']=snap['pending_rechecks'][0]['check_started_monotonic']
            elif kind=='no-live':command['observer_samples'].pop(0)
            elif kind=='zero-rss':
                live=command['observer_samples'][0]['snapshot']
                live['charged_rss_rows']=[(*r[:3],0) if r[0]==102 else r for r in live['charged_rss_rows']]
            elif kind=='two-settlements':snap['metrics']['pending_settled_exits']=2
            elif kind=='closure':snap['two_complete_closures_verified']=False
            else:snap['exit_boundary_evidence'][0]['prior_identity']=None
            with self.subTest(kind=kind),self.assertRaises(self.native.Refusal):self.native.validate_pending_driver(command,100)

    def test_driver_preserves_returns_and_releases_once(self):
        n=self.native;files=n.paths('post-yield-indirect-exit');row=dict(ready={'target_pid':102})
        markers=[];calls=[];answer=object();raw=dict(pid=102,wait_pid=102,raw_status=0,returncode=0)
        def kill(pid):calls.append(pid);return answer
        owner=SimpleNamespace(marker=markers.append,rss_only_transition=lambda:self.fail('no wait needed'))
        driver=n.PendingKill(kill,owner,row,files,10.);ticks=iter([1.+i*.1 for i in range(12)])
        with patch.object(Path,'exists',return_value=True),patch.object(n.shared,'pin',return_value=pin(files['release_reap'])), \
             patch.object(n.shared,'read',return_value=(raw,self.marker(files['reaped0'],raw)['pin'])), \
             patch.object(n.time,'monotonic',side_effect=lambda:next(ticks)):
            for pid in (999,102,102):self.assertIs(driver(pid),answer)
        self.assertEqual(calls,[999,102,102]);self.assertEqual(markers,[files['release_reap']])

    def test_driver_preserves_errors_and_bounds_wait(self):
        import errno
        n=self.native;files=n.paths('post-yield-indirect-exit');markers=[]
        owner=SimpleNamespace(marker=markers.append,rss_only_transition=lambda:self.fail('deadline already expired'))
        for code in (errno.ESRCH,errno.EPERM):
            error=OSError(code,'actual failure');row=dict(ready={'target_pid':102})
            driver=n.PendingKill(lambda pid:(_ for _ in ()).throw(error),owner,row,files,10.)
            with self.assertRaises(OSError) as caught:driver(102)
            self.assertIs(caught.exception,error)
        self.assertEqual(markers,[])
        row=dict(ready={'target_pid':102});driver=n.PendingKill(lambda pid:None,owner,row,files,10.)
        with patch.object(Path,'exists',return_value=False),patch.object(n.shared,'pin',return_value=pin(files['release_reap'])), \
             patch.object(n.time,'monotonic',side_effect=[1.,1.1,1.2,4.]),self.assertRaises(n.Refusal):driver(102)
        self.assertEqual(markers,[files['release_reap']]);self.assertNotIn('pending_driver',row)


if __name__=='__main__':unittest.main()
