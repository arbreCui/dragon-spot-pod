"""Pure authority and observation regressions."""
import ast
import copy
import inspect
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import prefix_forward_terminal_topology_supervisor as s
import prefix_forward_terminal_topology_worker as w
import test_process_topology_observer as fixtures


def pin(path):
    return dict(path=str(path),size_bytes=1,sha256='a'*64,identity=[1,2,33188,1,1,6,7])


def receipt():
    sources={str(s.ROOT/f'fake-{i}.py'):pin(s.ROOT/f'fake-{i}.py') for i in range(361)}
    sources[str(s.OBSERVER_SOURCE)]=pin(s.OBSERVER_SOURCE)
    debt={k:dict(bytes=n,source_bytes=n,files=1) for k,n in [('build',100),('control',200),('backup',30)]}
    debt['build']['source_bytes']=40
    physical={k:s.ENVELOPES[k]-debt.get(k,{}).get('bytes',0) for k in s.PATHS}
    aliases={k:'/tools/'+k for k in ('fc','cc','cpp','make','ar','otool','install_name_tool','codesign','xcrun','ps','python')}
    value=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_TOPOLOGY_PREPARATION_V1',status='PASS_PREPARATION_ONLY',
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
    audit=dict(schema='SPOT_PREFIX_FORWARD_TERMINAL_TOPOLOGY_PREPARATION_RESOURCE_WORKER_V1',
        status='PASS_READONLY_RESOURCE_AUDIT',phase='before',operation='build',owner_started=1000.,owner_pid=777,
        launch_pin=request['build_claim_pin'],transport_started=False,initialization_started=False,execution_admitted=False,
        resources=dict(source_count=362,source_pins=r['source_pins'],source_closure_sha256=r['source_closure_sha256'],
            owner_started=1000.,accounting_paths=dict(s.ACCOUNTING_PATHS),execution_paths=dict(s.PATHS),phase='before',operation='build',
            forecast=dict(gates={k:True for k in ('fresh','source','history','free','output','control','log')})))
    value=dict(schema=w.ATTESTATION_SCHEMA,status=w.ATTESTATION_STATUS,owner_pid=777,owner_started=1000.,created_monotonic=1003.,
        preparation_pin=request['preparation_pin'],launch_pin=request['build_claim_pin'],source_count=362,
        source_closure_sha256=r['source_closure_sha256'],source_manifest_sha256=r['source_manifest_sha256'],
        tool_pins_sha256=w.digest(r['tool_pins']),tool_aliases_sha256=w.digest(r['tool_aliases']),environment=r['environment'],
        before_audit_row=row,full_historical_audit_verified=True,transport_started=False,execution_admitted=False)
    return value,request,r,launch,audit


class ScopeTests(unittest.TestCase):
    def test_scope_and_limits(self):
        r=receipt();self.assertIs(w.validate_preparation_shape(r),r)
        self.assertEqual((w.SOURCE_COUNT,s.SOURCE_COUNT),(362,362));self.assertEqual(w.PATHS,s.PATHS)
        self.assertEqual(w.ROOT,s.ROOT);self.assertEqual(s.HERE,s.C/'SOURCE')
        self.assertEqual(Path(s.PATHS['build']).parent,Path(s.ACCOUNTING_PATHS['build']))
        self.assertEqual(s.C.parent,Path(s.ACCOUNTING_PATHS['control']))
        self.assertEqual(s.LIMITS,s.shared.LIMITS);self.assertEqual(s.STAGE_SEQUENCE,s.shared.STAGE_SEQUENCE)
        self.assertEqual(w.GC_POLICY,w.shared.GC_POLICY);self.assertEqual(w.REQUEST_FIELDS,w.shared.REQUEST_FIELDS)
        self.assertEqual(w.STATE_FIELDS,w.shared.STATE_FIELDS)
        self.assertEqual(s.FINAL_RECEIPT_RESERVE,256*1024)
        self.assertEqual(r['source_envelopes']['build'],32*2**20-40)
        self.assertEqual(r['execution_envelopes']['build'],512*2**20-100)

    def test_scope_refusals(self):
        for kind in ('source','physical','backup-credit','childpath','oldschema','authorize','missing-source','extra'):
            r=receipt()
            if kind=='source':r['source_envelopes']['build']+=60
            elif kind=='physical':r['execution_envelopes']['build']+=100
            elif kind=='backup-credit':r['execution_outside_usage']['backup']['source_bytes']=0
            elif kind=='childpath':r['paths']['control']=str(s.C.parent)
            elif kind=='oldschema':r['schema']=r['schema'].replace('TOPOLOGY','CHURN')
            elif kind=='authorize':r['transport_authorized']=True
            elif kind=='missing-source':r['source_pins'].pop(next(iter(r['source_pins'])))
            else:r['surprise']=True
            with self.subTest(kind=kind),self.assertRaises((s.Refusal,RuntimeError)):w.validate_preparation_shape(r)

    def test_ps_reaping_unchanged(self):
        self.assertIs(s.Supervisor.group,s.shared.Supervisor.group)
        self.assertIs(s.Supervisor.close_active,s.shared.Supervisor.close_active)
        obj=object.__new__(s.Supervisor);obj.sampling=False
        with patch.object(s.shared.Supervisor,'table',return_value=['ps']) as table:
            self.assertEqual(obj.table(123),['ps']);table.assert_called_once_with(123)
        obj.sampling=True
        with patch.object(obj,'native_table',return_value=['native']) as native:
            self.assertEqual(obj.table(),['native']);native.assert_called_once_with()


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
    def test_summary_preserves_birth_proofs(self):
        v=fixtures.birth_fixture(two=True).snapshot();before=copy.deepcopy(v)
        summary=s.new_observation(1.);s.record_observation(summary,v,1.25,1.5);s.close_observation(summary,2.)
        self.assertEqual(v,before)
        self.assertEqual(summary['backend_counters']['proven_addition_repairs'],2)
        self.assertEqual(summary['topology_evidence'],[dict(sample_index=1,event=e) for e in v['topology_evidence']])
        self.assertEqual(summary['topology_repair_records'],[dict(sample_index=1,repair=e) for e in v['topology_repair_records']])
        self.assertEqual(summary['peak_snapshot']['topology_evidence'],v['topology_evidence'])
        broken=copy.deepcopy(v);broken['topology_repair_records']=[]
        with self.assertRaises(RuntimeError):s.record_observation(s.new_observation(),broken,1.,2.)

    def test_refusal_keeps_partial_rss(self):
        obj=object.__new__(s.Supervisor);obj.sampled_peak=1;obj.peak_rows=[];obj.metrics={}
        obj.active=None;obj.active_pgid=None
        error=RuntimeError('refused topology');error.observation_evidence=dict(partial_observed=dict(rss_bytes=12345,charged_rss_rows=[[1,0,1,13]]))
        obj.backend=SimpleNamespace(snapshot=lambda *a:(_ for _ in ()).throw(error))
        from contextlib import nullcontext
        with patch.object(s,'measure',return_value=nullcontext()),self.assertRaises(RuntimeError):obj.native_table()
        self.assertEqual(obj.sampled_peak,12345);self.assertEqual(obj.peak_rows,[[1,0,1,13]])
        self.assertEqual(s.error_record(error)['observation_evidence'],error.observation_evidence)


if __name__=='__main__':unittest.main()
