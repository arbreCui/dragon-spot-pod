"""Pure mock verification of the low-resident binding; no child processes."""
from __future__ import annotations
import copy
import base64
import hashlib
import json
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import a1b2a3_prefix_control_binding_v4 as b


def pin(name):
    return dict(path=str(b.CONTROL/name),size_bytes=1,sha256='a'*64)


def fixture():
    manifest=dict(sources=[dict(role='dragon_overlay',object=f'm{i:02}.o') for i in range(67)])
    overlay=[f'overlay-m{i:02}' for i in range(67)]
    labels=b.expected_label_order(manifest,overlay)
    preparation=dict(control='hold-prefix',limits=dict(b.LIMITS),paths=dict(b.PATHS),operation='build',resource_caps=b.CAPS,gc_qualification_pin=pin('GC_QUALIFICATION.json.gz'),
        source_pins={'source':pin('source')},tool_pins={'python':pin('python')},
        tool_aliases={'python':'/usr/bin/python3'})
    plans=[];worker_plans=[];commands=[];workers=[];timeline=[]
    clock=1000.0
    def add(label,worker=False):
        nonlocal clock
        i=len(plans) if not worker else len(worker_plans)
        plan=dict(label=label,argv=['/usr/bin/python3' if worker else '/usr/bin/cc','-c','source'],
            cwd=str(b.CONTROL),original_recipe_argv=['/usr/bin/python3' if worker else '/usr/bin/cc','-c','source'],
            plan_pin=pin('worker-plan.json' if worker else 'compiler-plan.json'),
            plan_index=i,timeout_seconds=20)
        start=clock;end=clock+.1;clock=end+.1;pid=10000+i+(200 if worker else 0)
        child=dict(pid=pid,owner_pid=999,state='REAPED',reaped=True,ownership_valid=False,
            exit_status_observed=True,raw_status=0,returncode=0,events_dropped=0)
        row=dict(**plan,owner_pid=999,pid=pid,owner_started=1000.0,start_monotonic=start,
            end_monotonic=end,seconds=end-start,returncode=0,raw_status=0,
            exit_status_observed=True,launch_attempts=1,timed_out=False,error=None,
            cleanup=dict(schema='A1B2A3_HOST_REAPING_V1',cleanup_complete=True,
                exit_status_observed=True,deadline_exceeded=False,events_dropped=0,watcher=None,
                native=child,group_observations={'native':dict(state='ABSENT',members=[])},
                started_monotonic=start+.09,deadline_monotonic=end+.1))
        (workers if worker else commands).append(row)
        (worker_plans if worker else plans).append(plan)
        timeline.append(dict(kind='worker' if worker else 'command',label=label))
    add('resource-before',True);add('prepare',True)
    for label in labels:add(label)
    add('final',True);add('resource-after',True)
    report=dict(schema=b.GATE_SCHEMA,status=b.GATE_STATUS,limits=dict(b.LIMITS),paths=dict(b.PATHS),operation='build',resource_caps=b.CAPS,gc_qualification_pin=pin('GC_QUALIFICATION.json.gz'),
        source_pins=preparation['source_pins'],tool_pins=preparation['tool_pins'],
        tool_aliases=preparation['tool_aliases'],owner_started=1000.0,elapsed_seconds=clock-1000,
        commands=commands,workers=workers,timeline=timeline,all_children_reaped=True,
        peak_process_tree_bytes=400*2**20,sampled_tree_peak_bytes=300*2**20,
        conservative_hwm_sum_bytes=400*2**20,transport_started=False,
        initialization_started=False,execution_admitted=False)
    return report,preparation,manifest,plans,worker_plans,overlay


class MemoryRegistry:
    """Pinned in-memory evidence for pure protocol tests, without file writes."""
    def __init__(self):self.docs={};self.pins={}
    def put(self,name,value):
        p=pin(name);self.docs[p['path']]=copy.deepcopy(value);return p
    def doc(self,path,expected=None):
        p=pin(str(Path(path).relative_to(b.CONTROL)))
        if expected is not None:b.same_pin(expected,p)
        self.pins[p['path']]=p
        return copy.deepcopy(self.docs[str(path)]),p


def chain_fixture():
    gate,prep,manifest,plans,_,overlay=fixture()
    registry=MemoryRegistry();pp=pin('PREPARATION_BUILD.json.gz');claim=pin('BUILD_LAUNCH.json.gz')
    gate['build_claim_pin']=claim;gate['owner_pid']=999
    stages=['prepare','metadata','libraries']+['next']*14+['final']
    jobs=[{k:v for k,v in item.items() if k not in ('plan_pin','plan_index')} for item in plans]
    gate['compiler_bundle_pins']=[];gate['request_pins']=[]
    workers=[];issued=[];history=[];previous=None;env={'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1',
        'MKL_NUM_THREADS':'1','VECLIB_MAXIMUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
    order=['synthetic-order'];clock=1001.0
    for serial,stage in enumerate(stages):
        count=9 if serial==0 else 80 if serial==1 else 1 if serial==2 else (
            3 if serial<17 and serial%2==1 else 1 if serial<16 else 0)
        label=f'worker-{serial:02d}-{stage}';rp=pin(f'REQUEST_{serial:02d}.json.gz')
        bp=pin(f'BUNDLE_{serial:02d}.json.gz');sp=pin(f'STATE_{serial:02d}.json.gz')
        cp=registry.put(f'COMMANDS_{serial:02d}.json.gz',gate['commands'][:len(issued)])
        request=dict(schema=b.REQUEST_SCHEMA,stage=stage,owner_start=gate['owner_started'],paths=dict(b.PATHS),
            tools=dict(aliases=prep['tool_aliases'],pins=prep['tool_pins']),preparation_pin=pp,build_claim_pin=claim,
            gc_qualification_pin=prep['gc_qualification_pin'],state_pin=previous,completed_commands_pin=cp,bundle_path=bp['path'],state_path=sp['path'])
        registry.put(f'REQUEST_{serial:02d}.json.gz',request)
        job=dict(label=label,argv=[prep['tool_aliases']['python'],'-B','-s','-S',
            str(b.RUNTIME/'prefix_control_build_v4.py'),'--request-pin',b.old.canonical(rp).decode()],
            cwd=str(b.CONTROL),timeout_seconds=20)
        jp=registry.put(f'WORKER_JOB_{serial:02d}.json.gz',job)
        new_jobs=jobs[len(issued):len(issued)+count]
        for index,command in enumerate(gate['commands'][len(issued):len(issued)+count]):
            command['plan_pin']=bp;command['plan_index']=index
            command['start_monotonic']=clock+.2+index*.2
            command['end_monotonic']=clock+.3+index*.2
        history.append(dict(stage=stage,request_pin=rp,completed_commands_pin=cp,previous_state_pin=previous))
        issued.extend(new_jobs)
        next_stage=stages[serial+1] if serial+1<len(stages) else None
        prep['source_manifest_sha256']='b'*64
        state=dict(schema='SPOT_PREFIX_BUILD_WORKER_STATE_V4',owner_start=gate['owner_started'],
            paths=dict(b.PATHS),source_manifest_sha256='b'*64,issued_jobs=copy.deepcopy(issued),
            stage_history=copy.deepcopy(history),order=order,env=env,next_stage=next_stage,
            preparation_pin=pp,build_claim_pin=claim,runtime_index=7,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,report=dict(commands=gate['commands'],gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY))
        registry.put(f'STATE_{serial:02d}.json.gz',state)
        bundle=dict(schema=b.BUNDLE_SCHEMA,status='PASS_PREFIX_BUILD_WORKER',stage=stage,
            owner_start=gate['owner_started'],source_manifest_sha256='b'*64,request_pin=rp,jobs=new_jobs,
            state_pin=sp,next_stage=next_stage,env=env,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY)
        if serial==17:bundle['candidate_manifest_pin']=pin('candidate-manifest.json')
        registry.put(f'BUNDLE_{serial:02d}.json.gz',bundle)
        summary=dict(status='PASS_PREFIX_BUILD_WORKER',stage=stage,next_stage=next_stage,
            bundle_pin=bp,transport_executed=False,initialization_executed=False,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY)
        lp=registry.put('worker-logs/'+label+'.log',summary)
        workers.append(dict(label=label,role='build-stage',stage=stage,request_pin=rp,report_pin=bp,
            log=lp,plan_pin=jp,plan_index=0,start_monotonic=clock,end_monotonic=clock+.1))
        gate['request_pins'].append(rp);gate['compiler_bundle_pins'].append(bp)
        previous=sp;clock+=.4+count*.2
    gate['workers']=[gate['workers'][0],*workers,gate['workers'][-1]]
    gate['candidate_manifest_pin']=pin('candidate-manifest.json');gate['final_worker_summary']=summary
    return registry,gate,prep,pp,jobs,order


class BindingV4(unittest.TestCase):
    def setUp(self):self.f=fixture()

    def validate(self):
        report,prep,manifest,plans,workers,overlay=self.f
        return b.validate_supervisor(report,prep,manifest,recipe_rows=plans,
            expected_workers=workers,overlay_order=overlay)

    def reject_row(self,key,value,worker=False):
        original=copy.deepcopy(self.f)
        self.f[0]['workers' if worker else 'commands'][0][key]=value
        with self.assertRaises(b.Refusal):self.validate()
        self.f=original

    def test_valid_complete_serial_recipe(self):
        result=self.validate();self.assertEqual(result['commands'],117)
        self.assertTrue(result['serial_cleanup_verified'])

    def test_schema_status_qualification_and_original_limits(self):
        for key,value in [('schema','old'),('status','BUILDING'),('transport_started',True),
                ('initialization_started',True),('execution_admitted',True),('all_children_reaped',False),
                ('limits',{**b.LIMITS,'rss_bytes':2**30}),('paths',{**b.PATHS,'build':'/private/tmp/other'})]:
            self.f=fixture();self.f[0][key]=value
            with self.subTest(key=key),self.assertRaises(b.Refusal):self.validate()

    def test_all_three_rss_measures_are_required_and_strict(self):
        for key in ('peak_process_tree_bytes','sampled_tree_peak_bytes','conservative_hwm_sum_bytes'):
            for value in (None,False,0,512*2**20,513*2**20):
                self.f=fixture();self.f[0][key]=value
                with self.subTest(key=key,value=value),self.assertRaises(b.Refusal):self.validate()

    def test_rss_aggregate_cannot_hide_historical_hwm(self):
        self.f[0]['peak_process_tree_bytes']=300*2**20
        with self.assertRaises(b.Refusal):self.validate()

    def test_shared_clock_and_elapsed_finite_and_bounded(self):
        for key,value in [('owner_started',False),('owner_started',float('nan')),
                ('elapsed_seconds',300),('elapsed_seconds',float('inf')),('elapsed_seconds',1)]:
            self.f=fixture();self.f[0][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(b.Refusal):self.validate()

    def test_sources_tools_aliases_must_match_preparation(self):
        for key in ('source_pins','tool_pins','tool_aliases'):
            self.f=fixture();self.f[0][key]={'different':None}
            with self.subTest(key=key),self.assertRaises(b.Refusal):self.validate()

    def test_requires_every_original_command(self):
        self.f[0]['commands'].pop()
        with self.assertRaises(b.Refusal):self.validate()

    def test_reordering_original_commands_is_rejected(self):
        rows=self.f[0]['commands'];rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaises(b.Refusal):self.validate()

    def test_missing_rebind_cannot_claim_complete_recipe(self):
        rows=self.f[0]['commands'];rows[:]=[r for r in rows if not r['label'].startswith('rebind-')]
        with self.assertRaises(b.Refusal):self.validate()

    def test_extra_or_missing_worker_is_rejected(self):
        for change in ('missing','extra'):
            self.f=fixture();workers=self.f[0]['workers']
            workers.pop() if change=='missing' else workers.append(copy.deepcopy(workers[0]))
            with self.subTest(change=change),self.assertRaises(b.Refusal):self.validate()

    def test_one_exact_launch_and_native_status(self):
        for key,value in [('launch_attempts',0),('launch_attempts',2),('launch_attempts',True),
                ('returncode',None),('returncode',False),('returncode',1),('raw_status',None),
                ('raw_status',False),('raw_status',256),('raw_status',9),
                ('exit_status_observed',False),('timed_out',True),('error',{'message':'failure'})]:
            with self.subTest(key=key,value=value):self.reject_row(key,value)

    def test_owner_pid_and_clock_cannot_be_replaced(self):
        for key,value in [('pid',None),('pid',True),('pid',999),('owner_pid',0),
                ('owner_pid',1000),('owner_started',1001)]:
            with self.subTest(key=key,value=value):self.reject_row(key,value)

    def test_exact_raw_child_cleanup_and_group_absence(self):
        for target,key,value in [('native','state','UNKNOWN'),('native','reaped',False),
                ('native','ownership_valid',True),('native','raw_status',None),
                ('native','returncode',False),('native','pid',7),('native','owner_pid',7),
                ('native','events_dropped',1)]:
            self.f=fixture();self.f[0]['commands'][0]['cleanup'][target][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(b.Refusal):self.validate()
        for value in (dict(state='UNKNOWN'),dict(state='PRESENT',members=[3]),dict(state='ABSENT',members=[3])):
            self.f=fixture();self.f[0]['commands'][0]['cleanup']['group_observations']['native']=value
            with self.subTest(value=value),self.assertRaises(b.Refusal):self.validate()

    def test_cleanup_completion_cannot_be_inferred(self):
        for key,value in [('cleanup_complete',False),('exit_status_observed',False),
                ('deadline_exceeded',True),('events_dropped',1),('watcher',{}),
                ('deadline_monotonic',1400),('started_monotonic',999)]:
            self.f=fixture();self.f[0]['commands'][0]['cleanup'][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(b.Refusal):self.validate()

    def test_native_start_stop_and_duration_cannot_reset(self):
        for key,value in [('start_monotonic',999),('start_monotonic',1290),
                ('end_monotonic',1301),('seconds',0),('seconds',float('nan')),
                ('timeout_seconds',0),('timeout_seconds',291)]:
            with self.subTest(key=key,value=value):self.reject_row(key,value)

    def test_worker_twenty_second_cap_is_preserved(self):
        self.reject_row('timeout_seconds',21,worker=True)
        self.reject_row('seconds',21,worker=True)

    def test_worker_and_compiler_cannot_overlap(self):
        row=self.f[0]['commands'][0];worker=self.f[0]['workers'][1]
        delta=row['start_monotonic']-worker['start_monotonic']
        for key in ('start_monotonic','end_monotonic'):row[key]-=delta
        for key in ('started_monotonic','deadline_monotonic'):row['cleanup'][key]-=delta
        with self.assertRaises(b.Refusal):self.validate()

    def test_ordered_timeline_is_not_self_declared(self):
        self.f[0]['timeline'].reverse()
        with self.assertRaises(b.Refusal):self.validate()

    def test_argv_cwd_and_bundle_reference_must_match_frozen_plan(self):
        for key,value in [('argv',['/usr/bin/cc','evil']),('cwd','/elsewhere'),
                ('original_recipe_argv',['changed']),('plan_pin',pin('wrong.json')),
                ('plan_index',True),('plan_index',1)]:
            with self.subTest(key=key,value=value):self.reject_row(key,value)

    def test_runtime_launch_cannot_qualify_as_compile(self):
        row=self.f[0]['commands'][0];plan=self.f[3][0]
        row['argv']=plan['argv']=['/persist/Dragon']
        with self.assertRaises(b.Refusal):self.validate()

    def test_temporary_job_plan_dependency_is_refused(self):
        row=self.f[0]['commands'][0];plan=self.f[3][0]
        row['plan_pin']=plan['plan_pin']={**pin('a'), 'path':'/private/tmp/plan.json'}
        with self.assertRaises(b.Refusal):self.validate()

    def test_overlay_recipe_covers_exactly_67_manifest_objects(self):
        self.f[5][-1]=self.f[5][0]
        with self.assertRaises(b.Refusal):self.validate()

    def test_plan_cannot_grant_larger_actual_timeout(self):
        self.f[3][0]['timeout_seconds']=.01
        with self.assertRaises(b.Refusal):self.validate()

    def test_only_final_resource_worker_can_start_in_cleanup_reserve(self):
        row=copy.deepcopy(self.f[0]['workers'][-1]);delta=1295-row['start_monotonic']
        for key in ('start_monotonic','end_monotonic'):row[key]+=delta
        for key in ('started_monotonic','deadline_monotonic'):row['cleanup'][key]+=delta
        b.validate_native_row(row,owner_started=1000.0,worker=True)
        row['label']='worker-final'
        with self.assertRaises(b.Refusal):b.validate_native_row(row,owner_started=1000.0,worker=True)

    def test_duplicate_raw_claim_cannot_conflict(self):
        self.reject_row('raw_child',dict(state='UNKNOWN'))


class PersistentProtocol(unittest.TestCase):
    def setUp(self):self.f=chain_fixture()
    def validate(self):
        reg,gate,prep,pp,jobs,order=self.f
        return b.compiler_evidence(reg,gate,prep,pp,jobs=jobs,order=order)
    def change(self,filename,field,value):
        self.f[0].docs[str(b.CONTROL/filename)][field]=value

    def test_complete_eighteen_stage_chain_is_bound(self):
        rows,workers,evidence,final=self.validate()
        self.assertEqual((len(rows),len(workers),len(evidence)),(117,18,18))
        self.assertEqual(final['runtime_index'],7)
        self.assertEqual(len(self.f[0].pins),108)

    def test_request_clock_scope_and_tool_substitution_refused(self):
        for field,value in [('owner_start',1001),('stage','final'),('paths',{}),('tools',{}),
                ('build_claim_pin',pin('OLD_LAUNCH.json.gz')),('preparation_pin',pin('old-prep.json'))]:
            self.f=chain_fixture();self.change('REQUEST_00.json.gz',field,value)
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_request_previous_state_chain_cannot_skip(self):
        self.change('REQUEST_01.json.gz','state_pin',None)
        with self.assertRaises(b.Refusal):self.validate()

    def test_completed_native_prefix_is_exact(self):
        self.f[0].docs[str(b.CONTROL/'COMMANDS_01.json.gz')].pop()
        with self.assertRaises(b.Refusal):self.validate()

    def test_request_output_paths_are_fixed_and_durable(self):
        for field,value in [('bundle_path','/private/tmp/bundle'),('state_path',str(b.CONTROL/'else.json'))]:
            self.f=chain_fixture();self.change('REQUEST_00.json.gz',field,value)
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_actual_worker_job_must_bind_exact_request(self):
        self.change('WORKER_JOB_00.json.gz','argv',['/usr/bin/python3','another.py'])
        with self.assertRaises(b.Refusal):self.validate()

    def test_bundle_scope_schema_status_and_clock(self):
        for field,value in [('schema','old'),('status','FAILED'),('stage','final'),
                ('owner_start',1001),('source_manifest_sha256','c'*64),('request_pin',pin('wrong-request'))]:
            self.f=chain_fixture();self.change('BUNDLE_00.json.gz',field,value)
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_worker_stdout_must_bind_exact_full_bundle(self):
        for field,value in [('bundle_pin',pin('wrong-bundle')),('status','FAIL'),
                ('transport_executed',True),('initialization_executed',True),('next_stage','final')]:
            self.f=chain_fixture();self.change('worker-logs/worker-00-prepare.log',field,value)
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_bundle_argv_not_trusted_without_independent_recipe(self):
        path=str(b.CONTROL/'BUNDLE_00.json.gz');self.f[0].docs[path]['jobs'][0]['argv']=['different']
        with self.assertRaises(b.Refusal):self.validate()

    def test_state_source_clock_scope_history_and_order(self):
        for field,value in [('schema','old'),('owner_start',1001),('paths',{}),
                ('source_manifest_sha256','c'*64),('issued_jobs',[]),('stage_history',[]),
                ('order',[]),('next_stage','final'),('build_claim_pin',pin('old-launch'))]:
            self.f=chain_fixture();self.change('STATE_00.json.gz',field,value)
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_worker_multithread_env_is_refused_even_when_bundle_agrees(self):
        env={**self.f[0].docs[str(b.CONTROL/'STATE_00.json.gz')]['env'],'OMP_NUM_THREADS':'2'}
        self.change('STATE_00.json.gz','env',env);self.change('BUNDLE_00.json.gz','env',env)
        with self.assertRaises(b.Refusal):self.validate()

    def test_final_state_requires_all_seven_runtime_files(self):
        self.change('STATE_17.json.gz','runtime_index',6)
        with self.assertRaises(b.Refusal):self.validate()

    def test_original_native_command_prefix_must_precede_worker(self):
        self.f[1]['workers'][2]['start_monotonic']=999
        with self.assertRaises(b.Refusal):self.validate()

    def test_compiler_must_wait_for_heavy_worker_cleanup(self):
        self.f[1]['workers'][1]['end_monotonic']=2000
        with self.assertRaises(b.Refusal):self.validate()

    def test_omitting_persistent_stage_is_refused(self):
        self.f[1]['compiler_bundle_pins'].pop()
        with self.assertRaises(b.Refusal):self.validate()


class ResourceClosure(unittest.TestCase):
    def setUp(self):
        self.reg=MemoryRegistry();self.gate,self.prep,*_=fixture()
        self.gate['owner_pid']=999;self.gate['build_claim_pin']=pin('BUILD_LAUNCH.json.gz')
        self.gate['resource_report_pins']={};self.checked=[]
        self.module=types.SimpleNamespace(__file__=str(b.FOLDER/'a1b2a3_prefix_gc_resources.py'),
            audit_report_path=lambda operation,phase:b.CONTROL/('RESOURCE_AUDIT_'+operation.upper()+'_'+phase.upper()+'.json.gz'),
            validate_audit_report=lambda value,phase,started,sources,operation='build':self.checked.append((phase,started,sources)))
        for phase,row in zip(('before','after'),(self.gate['workers'][0],self.gate['workers'][-1])):
            rp=pin('RESOURCE_AUDIT_BUILD_'+phase.upper()+'.json.gz')
            report=dict(resources=dict(forecast={'gates':{'all':True}}),budget={'wall':1},
                launch_pin=self.gate['build_claim_pin'],owner_pid=999)
            self.reg.put(Path(rp['path']).name,report)
            job=dict(label='resource-'+phase,argv=[self.prep['tool_aliases']['python'],'-B','-s','-S',
                self.module.__file__,'audit','--phase',phase,'--operation','build','--owner-start',repr(self.gate['owner_started'])],
                cwd=str(b.CONTROL),timeout_seconds=20)
            jp=self.reg.put('RESOURCE_BUILD_'+phase.upper()+'_JOB.json.gz',job)
            summary=dict(status='PASS_READONLY_RESOURCE_AUDIT',phase=phase,operation='build',owner_started=self.gate['owner_started'],
                source_closure_sha256=hashlib.sha256(b.old.canonical(self.gate['source_pins'])).hexdigest(),
                forecast=report['resources']['forecast'],report_pin=rp,launch_pin=self.gate['build_claim_pin'],
                owner_pid=999,transport_started=False)
            lp=self.reg.put('worker-logs/resource-'+phase+'.log',summary)
            row.update(role='resource-audit',stage=phase,report_pin=rp,request_pin=jp,plan_pin=jp,log=lp)
            self.gate['resource_report_pins'][phase]=rp
    def validate(self):return b.resource_evidence(self.reg,self.gate,self.prep,self.module)

    def test_full_before_after_report_jobs_and_logs_are_bound(self):
        evidence,plans=self.validate()
        self.assertEqual(set(evidence),{'before','after'});self.assertEqual(len(plans),2)
        self.assertEqual(len(self.reg.pins),6);self.assertEqual([x[0] for x in self.checked],['before','after'])

    def test_missing_report_refused(self):
        del self.gate['resource_report_pins']['after']
        with self.assertRaises(b.Refusal):self.validate()

    def test_worker_order_phase_and_role_refused(self):
        self.gate['workers'][0]['role']='build-stage'
        with self.assertRaises(b.Refusal):self.validate()

    def test_whole_report_launch_pin_is_cross_checked(self):
        self.reg.docs[str(b.CONTROL/'RESOURCE_AUDIT_BUILD_BEFORE.json.gz')]['launch_pin']=pin('OLD_LAUNCH.json.gz')
        with self.assertRaises(b.Refusal):self.validate()

    def test_whole_report_owner_is_cross_checked(self):
        self.reg.docs[str(b.CONTROL/'RESOURCE_AUDIT_BUILD_BEFORE.json.gz')]['owner_pid']=1000
        with self.assertRaises(b.Refusal):self.validate()

    def test_actual_stdout_must_bind_report_forecast_and_clock(self):
        for field,value in [('report_pin',pin('wrong-report')),('forecast',{}),('owner_started',1001),
                ('source_closure_sha256','c'*64),('owner_pid',1000),('launch_pin',pin('old-launch')),
                ('transport_started',True)]:
            self.setUp();self.reg.docs[str(b.CONTROL/'worker-logs/resource-before.log')][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_resource_worker_job_cannot_invoke_different_command(self):
        self.reg.docs[str(b.CONTROL/'RESOURCE_BUILD_BEFORE_JOB.json.gz')]['argv']=['runtime']
        with self.assertRaises(b.Refusal):self.validate()

    def test_whole_resource_validator_refusal_propagates(self):
        def refuse(*args,**kwargs):raise ValueError('resource budget failed')
        self.module.validate_audit_report=refuse
        with self.assertRaisesRegex(ValueError,'budget failed'):self.validate()


class BindingRecheck(unittest.TestCase):
    def test_retained_07_real_reaping_retains_false_signal_ownership(self):
        path=b.ROOT/'validation/artifacts/a1b2a3-prefix-build-20261029-final/BUILD_GATE_07.json.gz'
        value=b.old.decode(path.read_bytes(),True)
        successful=[row for row in value['commands'] if type(row['returncode']) is int and row['returncode']==0]
        self.assertTrue(successful)
        for row in successful:
            clean=row['cleanup'];native=clean['native']
            self.assertIs(native['ownership_valid'],False)
            b.validate_reaped_cleanup(clean,row['pid'],native['owner_pid'])
        bad=copy.deepcopy(successful[0]['cleanup']);bad['native']['ownership_valid']=True
        with self.assertRaises(b.Refusal):
            b.validate_reaped_cleanup(bad,bad['native']['pid'],bad['native']['owner_pid'])

    def test_verify_reconstructs_whole_closure_instead_of_only_summary(self):
        value=dict(schema=b.SCHEMA,status=b.STATUS,limits=b.LIMITS,qualification=b.QUALIFICATION,
            build_and_export_paths_are_archival_only=True,future_plan_or_transport_authorized=False,
            original_native_exit_code=None,original_native_exit_code_known=False,
            candidate={'candidate_manifest_pin':pin('candidate-manifest.json')},gate_report_pin=pin('BUILD_GATE.json.gz'),
            gate_tool_return_pin=pin('BUILD_GATE_TOOL_RETURN.json'),preparation_receipt_pin=pin('PREPARATION_BUILD.json.gz'),
            live_dependency_pins={})
        with patch.object(b,'collect',return_value=value) as collect:
            result=b.verify_binding(value,lambda:None);self.assertEqual(collect.call_count,1)
            self.assertTrue(result['complete_request_state_bundle_chain_rechecked'])
        with patch.object(b,'collect',return_value={**value,'changed':True}),self.assertRaises(b.Refusal):
            b.verify_binding(value,lambda:None)

    def test_unknown_historical_exit_cannot_be_relabelled_zero(self):
        value=dict(schema=b.SCHEMA,status=b.STATUS,limits=b.LIMITS,qualification=b.QUALIFICATION,
            build_and_export_paths_are_archival_only=True,future_plan_or_transport_authorized=False,
            original_native_exit_code=0,original_native_exit_code_known=True)
        with patch.object(b,'collect') as collect,self.assertRaises(b.Refusal):b.verify_binding(value,lambda:None)
        collect.assert_not_called()


class PublicationTerminal(unittest.TestCase):
    def setUp(self):
        self.gate,*_=fixture();self.gate['owner_pid']=999
        self.gate['finished_monotonic']=self.gate['owner_started']+self.gate['elapsed_seconds']
        self.gate['supervisor_peak_rss_bytes']=48*2**20
        finished=self.gate['finished_monotonic']+1
        self.report_pin=pin('BUILD_GATE.json.gz')
        self.summary=dict(status=b.GATE_STATUS,report_pin=self.report_pin,publication_complete=True,
            owner_started=self.gate['owner_started'],owner_pid=self.gate['owner_pid'],
            finished_monotonic=finished,elapsed_seconds=finished-self.gate['owner_started'],
            peak_process_tree_bytes=410*2**20,sampled_tree_peak_bytes=310*2**20,
            conservative_hwm_sum_bytes=410*2**20,supervisor_peak_rss_bytes=64*2**20,
            finalization_error=None,transport_started=False)
    def tool(self):
        return {'calls':[{'session_id':17,'output':'still running'},
            {'exit_code':0,'output':json.dumps(self.summary,allow_nan=True)}]}
    def validate(self):return b.validate_build_terminal(self.tool(),self.report_pin,self.gate)

    def test_actual_closed_tool_accepts_complete_final_publication(self):
        result=self.validate()
        self.assertTrue(result['actual_terminal_observed']);self.assertTrue(result['publication_complete'])
        self.assertEqual(result['final_observation'],self.summary)
        self.assertEqual(result['tool_returns'],2)

    def test_failed_or_incomplete_publication_cannot_be_relabelled(self):
        for field,value in [('status','FAIL_BUILD_RETAINED_NO_TRANSPORT'),('publication_complete',False),
                ('publication_complete',1),('finalization_error',{'type':'TimeoutError'}),
                ('transport_started',True)]:
            self.setUp();self.summary[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(b.Refusal):self.validate()

    def test_every_final_observation_field_is_required(self):
        for field in tuple(self.summary):
            self.setUp();del self.summary[field]
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_exact_final_owner_identity_and_clock_are_required(self):
        for field,value in [('owner_started',False),('owner_started',1001),('owner_started',float('nan')),
                ('owner_pid',False),('owner_pid',0),('owner_pid',1000)]:
            self.setUp();self.summary[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(b.Refusal):self.validate()

    def test_publication_timeout_including_exact_limit_is_refused(self):
        for elapsed in (300,300.01,400):
            self.setUp();self.summary.update(elapsed_seconds=elapsed,
                finished_monotonic=self.summary['owner_started']+elapsed)
            with self.subTest(elapsed=elapsed),self.assertRaises(b.Refusal):self.validate()

    def test_final_elapsed_must_be_exact_finished_minus_owner(self):
        for field,value in [('elapsed_seconds',0),('elapsed_seconds',False),
                ('elapsed_seconds',float('inf')),('elapsed_seconds',10),
                ('finished_monotonic',999),('finished_monotonic',float('nan'))]:
            self.setUp();self.summary[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(b.Refusal):self.validate()

    def test_final_clock_cannot_precede_retained_gate_snapshot(self):
        for field,value in [('elapsed_seconds',self.summary['elapsed_seconds']+1),
                ('finished_monotonic',self.summary['finished_monotonic']+1)]:
            self.setUp();self.gate[field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_each_final_rss_field_is_strict_and_cannot_decrease(self):
        for field in ('peak_process_tree_bytes','sampled_tree_peak_bytes',
                      'conservative_hwm_sum_bytes','supervisor_peak_rss_bytes'):
            for value in (None,False,0,512*2**20,513*2**20):
                self.setUp();self.summary[field]=value
                with self.subTest(field=field,value=value),self.assertRaises(b.Refusal):self.validate()
            self.setUp();self.summary[field]=self.gate[field]-1
            with self.subTest(field=field,value='decreased'),self.assertRaises(b.Refusal):self.validate()

    def test_final_rss_aggregate_cannot_hide_conservative_or_sampled_peak(self):
        for field,value in [('peak_process_tree_bytes',409*2**20),
                ('sampled_tree_peak_bytes',411*2**20),('supervisor_peak_rss_bytes',411*2**20)]:
            self.setUp();self.summary[field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_retained_gate_cannot_already_violate_original_rss_cap(self):
        self.gate['supervisor_peak_rss_bytes']=512*2**20
        with self.assertRaises(b.Refusal):self.validate()

    def test_real_tool_must_observe_integer_zero_and_no_running_session(self):
        for field,value in [('exit_code',None),('exit_code',False),('exit_code',1),('session_id',18)]:
            tool=self.tool();tool['calls'][-1][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):
                b.validate_build_terminal(tool,self.report_pin,self.gate)

    def test_final_stdout_cannot_bind_different_retained_report(self):
        self.summary['report_pin']=pin('OTHER_BUILD_GATE.json.gz')
        with self.assertRaises(b.Refusal):self.validate()

    def test_failed_retained_gate_is_never_promoted_by_final_stdout(self):
        self.gate['status']='FAIL_BUILD_RETAINED_NO_TRANSPORT'
        with self.assertRaises(b.Refusal):self.validate()


def fullpin(path,raw=b'archive',inode=10):
    return dict(path=str(path),size_bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        identity=[1,inode,0o100600,1,len(raw),1,1])


def object_fixture():
    report=dict(commands=[],comparisons=[]);archive=dict(schema=b.OBJECT_SCHEMA,objects={})
    for target_index,target in enumerate(b.TARGETS):
        cwd=Path(b.PATHS['build'])/'source'/Path(target).parent
        source=fullpin(b.ROOT/target,b'scientific source '+target.encode())
        comparison=dict(target=target,cwd=str(cwd),source_pin=source,records=[],byte_equal=True)
        raw=b'object '+target.encode();sha=hashlib.sha256(raw).hexdigest()
        archive['objects'][sha]=dict(size_bytes=len(raw),sha256=sha,content_base64=base64.b64encode(raw).decode())
        for index,policy in enumerate(b.GC_SEQUENCE):
            label=f'object-{target_index}-{index}';name=Path(target).name;out=Path(name).with_suffix('.o').name
            original=['/usr/bin/gfortran','-fPIC','-Wall','-ffpe-summary=none','-O2','-ffp-contract=off',
                      '-fno-fast-math','-g0','-c',name,'-o',out]
            argv=original+['--param=ggc-min-expand='+str(policy['ggc_min_expand']),
                          '--param=ggc-min-heapsize='+str(policy['ggc_min_heapsize'])]
            report['commands'].append(dict(label=label,cwd=str(cwd),argv=argv,original_recipe_argv=original))
            comparison['records'].append(dict(label=label,gc_policy=dict(policy),object_pin=fullpin(cwd/out,raw,index+10),archive_key=sha))
        report['comparisons'].append(comparison)
    return report,archive


class GCObjectQualification(unittest.TestCase):
    def setUp(self):self.report,self.archive=object_fixture()
    def validate(self):return b.validate_object_comparisons(self.report,self.archive)

    def test_all_three_targets_four_actual_objects_redecoded(self):
        facts=self.validate();self.assertEqual(len(facts),3)
        self.assertTrue(all(x['decoded_bytes_identical'] and x['observations']==4 for x in facts))

    def test_exact_target_order_and_complete_scope(self):
        self.report['comparisons'].reverse()
        with self.assertRaises(b.Refusal):self.validate()

    def test_abba_gc_order_and_thresholds_cannot_change(self):
        for value in (b.BASELINE_GC_POLICY,dict(ggc_min_expand=5,ggc_min_heapsize=8192),
                      dict(ggc_min_expand=True,ggc_min_heapsize=4096)):
            self.setUp();self.report['comparisons'][0]['records'][1]['gc_policy']=value
            with self.subTest(value=value),self.assertRaises(b.Refusal):self.validate()

    def test_four_original_object_records_required(self):
        self.report['comparisons'][0]['records'].pop()
        with self.assertRaises(b.Refusal):self.validate()

    def test_one_real_command_cannot_supply_multiple_comparisons(self):
        rows=self.report['comparisons'][0]['records'];rows[1]['label']=rows[0]['label']
        with self.assertRaises(b.Refusal):self.validate()

    def test_same_relative_source_cwd_and_output_are_required(self):
        for field,value in [('cwd','/other'),('byte_equal',False)]:
            self.setUp();self.report['comparisons'][0][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.report['comparisons'][0]['source_pin']['path']=str(b.ROOT/'other.f90')
        with self.assertRaises(b.Refusal):self.validate()

    def test_only_gc_pair_may_differ_between_compilations(self):
        row=self.report['commands'][1];row['argv'].insert(1,'-funroll-loops');row['original_recipe_argv'].insert(1,'-funroll-loops')
        with self.assertRaises(b.Refusal):self.validate()

    def test_all_runs_changing_optimization_or_fp_still_refuse(self):
        for replacement in ('-O0','-Ofast'):
            self.setUp()
            for row in self.report['commands']:
                row['argv']=[replacement if x=='-O2' else x for x in row['argv']]
                row['original_recipe_argv']=[replacement if x=='-O2' else x for x in row['original_recipe_argv']]
            with self.subTest(value=replacement),self.assertRaises(b.Refusal):self.validate()
        self.setUp()
        for row in self.report['commands']:
            row['argv'].append('-ffast-math');row['original_recipe_argv'].append('-ffast-math')
        with self.assertRaises(b.Refusal):self.validate()

    def test_original_argv_cannot_include_gc_pair(self):
        self.report['commands'][0]['original_recipe_argv']=list(self.report['commands'][0]['argv'])
        with self.assertRaises(b.Refusal):self.validate()

    def test_extra_gc_option_is_refused(self):
        self.report['commands'][0]['argv'].append('--param=ggc-min-expand=100')
        with self.assertRaises(b.Refusal):self.validate()

    def test_source_or_output_spelling_cannot_change(self):
        for flag,value in [('-c','/tmp/NSSANM3.f90'),('-o','/tmp/NSSANM3.o')]:
            self.setUp();row=self.report['commands'][0]
            for field in ('argv','original_recipe_argv'):row[field][row[field].index(flag)+1]=value
            with self.subTest(flag=flag),self.assertRaises(b.Refusal):self.validate()

    def test_original_object_identity_must_be_full_regular_single_link(self):
        for mutation in ('compact','symlink','hardlink','boolean-size'):
            self.setUp();r=self.report['comparisons'][0]['records'][0]
            if mutation=='compact':r['object_pin']=b.compact(r['object_pin'])
            elif mutation=='symlink':r['object_pin']['identity'][2]=0o120777
            elif mutation=='hardlink':r['object_pin']['identity'][3]=2
            else:r['object_pin']['size_bytes']=True
            with self.subTest(mutation=mutation),self.assertRaises(b.Refusal):self.validate()

    def test_object_archive_content_is_rehashed_not_trusted(self):
        key=next(iter(self.archive['objects']));self.archive['objects'][key]['content_base64']=base64.b64encode(b'changed').decode()
        with self.assertRaises(b.Refusal):self.validate()

    def test_invalid_or_noncanonical_base64_refused(self):
        for value in ('%%%','YWJj\n','YQ==='):
            self.setUp();key=next(iter(self.archive['objects']));self.archive['objects'][key]['content_base64']=value
            with self.subTest(value=value),self.assertRaises(b.Refusal):self.validate()

    def test_record_key_and_original_object_pin_are_cross_checked(self):
        for field,value in [('archive_key','a'*64),('object_pin',fullpin('/private/tmp/other.o',b'other'))]:
            self.setUp();self.report['comparisons'][0]['records'][0][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_different_actual_bytes_cannot_pass_even_with_true_byte_equal(self):
        raw=b'different object';sha=hashlib.sha256(raw).hexdigest()
        self.archive['objects'][sha]=dict(size_bytes=len(raw),sha256=sha,content_base64=base64.b64encode(raw).decode())
        record=self.report['comparisons'][0]['records'][1];record['archive_key']=sha
        record['object_pin']=fullpin(record['object_pin']['path'],raw)
        with self.assertRaises(b.Refusal):self.validate()

    def test_unreferenced_archive_object_refused(self):
        raw=b'unused';sha=hashlib.sha256(raw).hexdigest()
        self.archive['objects'][sha]=dict(size_bytes=len(raw),sha256=sha,content_base64=base64.b64encode(raw).decode())
        with self.assertRaises(b.Refusal):self.validate()


class GCMetadataAndCleanup(unittest.TestCase):
    def test_archived_metadata_bytes_and_full_identity_are_verified(self):
        raw=b'original command stdout';p=fullpin('/private/tmp/log',raw)
        archive=dict(schema='SPOT_PREFIX_GC_METADATA_ARCHIVE_V1',files={p['path']:dict(pin=p,content_base64=base64.b64encode(raw).decode())})
        result=b.decode_metadata_archive(archive)
        self.assertEqual(b.archived_file(result,p),raw)
        self.assertEqual(b.archived_file(result,b.compact(p)),raw)
        altered={**p,'sha256':'a'*64}
        with self.assertRaises(b.Refusal):b.archived_file(result,altered)
        archive['files'][p['path']]['content_base64']=base64.b64encode(b'changed').decode()
        with self.assertRaises(b.Refusal):b.decode_metadata_archive(archive)

    def test_actual_gc_query_must_report_exact_effective_values_once(self):
        good=b'  --param=ggc-min-expand= 5\n  --param=ggc-min-heapsize= 4096\n'
        b.validate_effective_gc(good,b.GC_POLICY)
        for bad in (good.replace(b'4096',b'8192'),good+good,good.replace(b'5',b'0'),b''):
            with self.subTest(bad=bad),self.assertRaises(b.Refusal):b.validate_effective_gc(bad,b.GC_POLICY)

    def cleanup(self):
        return dict(schema=b.CLEANUP_SCHEMA,status=b.CLEANUP_STATUS,
            probe_report_pin=pin('PROBE_GATE.json.gz'),probe_tool_return_pin=pin('PROBE_GATE_TOOL_RETURN.json'),
            object_archive_pin=pin('PROBE_OBJECTS.json.gz'),metadata_archive_pin=pin('PROBE_METADATA.json.gz'),
            before_inventory_pin=pin('BEFORE.json.gz'),paths={k:b.PATHS[k] for k in ('export','build','candidate')},
            observations=dict(export='ABSENT',build='ABSENT',candidate='ABSENT'),
            original_inputs_unchanged=True,original_results_unchanged=True,transport_started=False,
            budget=dict(elapsed_seconds=1,peak_rss_bytes=40*2**20,threads=1))
    def validate(self,v):return b.validate_probe_cleanup(v,pin('PROBE_GATE.json.gz'),pin('PROBE_GATE_TOOL_RETURN.json'),pin('PROBE_OBJECTS.json.gz'))

    def test_three_probe_roles_clean_and_original_science_unchanged(self):self.validate(self.cleanup())

    def test_cleanup_scope_pin_observations_and_limits_must_match(self):
        for field,value in [('schema','old'),('status','FAIL'),('probe_report_pin',pin('other')),
            ('observations',dict(export='ABSENT',build='PRESENT',candidate='ABSENT')),
            ('original_inputs_unchanged',False),('original_results_unchanged',False),('transport_started',True),
            ('budget',dict(elapsed_seconds=300,peak_rss_bytes=40*2**20,threads=1)),
            ('budget',dict(elapsed_seconds=1,peak_rss_bytes=512*2**20,threads=1)),
            ('budget',dict(elapsed_seconds=1,peak_rss_bytes=40*2**20,threads=True))]:
            v=self.cleanup();v[field]=value
            with self.subTest(field=field,value=value),self.assertRaises(b.Refusal):self.validate(v)


class GCQualificationRecheck(unittest.TestCase):
    def value(self):
        return dict(schema=b.QUALIFICATION_SCHEMA,status=b.QUALIFICATION_STATUS,scope=str(b.CONTROL),
            gc_policy=b.GC_POLICY,baseline_gc_policy=b.BASELINE_GC_POLICY,limits=b.LIMITS,resource_caps=b.CAPS,paths=b.PATHS,
            temporary_probe_paths_are_archival_only=True,qualification_is_not_runtime_equivalence=True,
            transport_started=False,initialization_started=False,execution_admitted=False,
            probe_report_pin=pin('PROBE_GATE.json.gz'),probe_tool_return_pin=pin('PROBE_GATE_TOOL_RETURN.json'),
            cleanup_receipt_pin=pin('CLEANUP.json.gz'),cleanup_tool_return_pin=pin('CLEANUP_TOOL_RETURN.json'))

    def test_qualification_replays_entire_actual_evidence_closure(self):
        value=self.value()
        with patch.object(b,'qualify_gc',return_value=value) as mocked:
            self.assertEqual(b.validate_gc_qualification(value),value);mocked.assert_called_once()
        with patch.object(b,'qualify_gc',return_value={**value,'changed':True}),self.assertRaises(b.Refusal):
            b.validate_gc_qualification(value)

    def test_qualification_cannot_grant_other_gc_limits_or_transport(self):
        for field,value in [('gc_policy',b.BASELINE_GC_POLICY),('baseline_gc_policy',b.GC_POLICY),
                ('resource_caps',{**b.CAPS,'source_bytes':200*2**20}),('limits',{**b.LIMITS,'host_seconds':301}),
                ('transport_started',True),('execution_admitted',True),('qualification_is_not_runtime_equivalence',False)]:
            v=self.value();v[field]=value
            with self.subTest(field=field),patch.object(b,'qualify_gc') as mocked,self.assertRaises(b.Refusal):
                b.validate_gc_qualification(v)
            mocked.assert_not_called()


def probe_fixture():
    spec=b.importlib.util.spec_from_file_location('binding_probe_recipe_test',b.RUNTIME/'prefix_control_supervisor_v4.py')
    supervisor=b.importlib.util.module_from_spec(spec);spec.loader.exec_module(supervisor)
    report,prep,*_=fixture()
    prep.update(operation='probe',status='PASS_PREPARATION_ONLY',source_manifest_sha256='b'*64,
        source_pins={str(i):pin('source'+str(i)) for i in range(103)},
        tool_pins={str(i):pin('tool'+str(i)) for i in range(11)},
        tool_aliases=dict(python='/usr/bin/python3',fc='/usr/bin/gfortran'))
    prep.pop('gc_qualification_pin')
    jobs=supervisor.probe_jobs(prep);jp=pin('PROBE_JOBS.json.gz')
    report.update(schema=b.PROBE_SCHEMA,status=b.PROBE_STATUS,operation='probe',owner_pid=999,
        source_pins=prep['source_pins'],tool_pins=prep['tool_pins'],tool_aliases=prep['tool_aliases'],
        source_manifest_sha256=prep['source_manifest_sha256'],preparation_pin=pin('PREPARATION_PROBE.json.gz'),
        probe_claim_pin=pin('PROBE_LAUNCH.json.gz'),jobs_pin=jp)
    report.pop('gc_qualification_pin');report['commands']=report['commands'][:21]
    report['workers']=[report['workers'][0],report['workers'][1],report['workers'][-1]]
    report['workers'][1]['label']='probe-setup'
    for index,(row,job) in enumerate(zip(report['commands'],jobs)):
        row.update(job,plan_pin=jp,plan_index=index)
    report['timeline']=[dict(kind='worker',label=x['label']) for x in report['workers'][:2]]
    report['timeline'] += [dict(kind='command',label=x['label']) for x in report['commands']]
    report['timeline'].append(dict(kind='worker',label='resource-after'))
    return report,prep,jobs,jp


class GCProbeProtocol(unittest.TestCase):
    def setUp(self):self.report,self.prep,self.jobs,self.jp=probe_fixture()
    def validate(self):
        b.validate_probe_shape(self.report,self.prep)
        return b.validate_probe_native_rows(self.report,self.jobs,self.jp)

    def test_actual_independent_21_recipe_and_three_workers(self):
        facts=self.validate();self.assertEqual(facts['native_commands'],21)
        self.assertEqual(facts['paired_commands'],12);self.assertTrue(facts['serial_cleanup_verified'])

    def test_complete_identity_and_scope_required(self):
        for field,value in [('source_pins',{}),('tool_pins',{}),('operation','build'),
                            ('execution_admitted',True),('all_children_reaped',False)]:
            self.setUp();self.report[field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_missing_command_or_worker_refused(self):
        for field in ('commands','workers'):
            self.setUp();self.report[field].pop()
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_source_recipe_or_plan_cannot_be_substituted(self):
        for field,value in [('argv',['compiler','-O3']),('original_recipe_argv',['different']),
                            ('cwd','/private/tmp'),('plan_index',True),('plan_pin',pin('wrong-plan'))]:
            self.setUp();self.report['commands'][10][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_actual_remaining_timeout_below_twenty_is_binding(self):
        row=self.report['commands'][0];row['timeout_seconds']=.15
        self.validate()
        row['timeout_seconds']=.05
        with self.assertRaises(b.Refusal):self.validate()

    def test_closed_success_after_timeout_still_refused(self):
        row=self.report['commands'][0];start=row['start_monotonic']
        row.update(end_monotonic=start+20.001,seconds=20.001)
        row['cleanup'].update(started_monotonic=start+20,deadline_monotonic=start+21)
        with self.assertRaises(b.Refusal):b.validate_native_row(row,owner_started=1000.0,worker=True)

    def test_unknown_raw_exit_and_unclosed_group_refused(self):
        for field,value in [('raw_status',None),('returncode',None),('launch_attempts',2)]:
            self.setUp();self.report['commands'][0][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.report['workers'][0]['cleanup']['group_observations']['native']['state']='UNKNOWN'
        with self.assertRaises(b.Refusal):self.validate()

    def test_clock_owner_and_serial_timeline_cannot_drift(self):
        self.report['owner_pid']=998
        with self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.report['timeline'].reverse()
        with self.assertRaises(b.Refusal):self.validate()


class GCProbeSetup(unittest.TestCase):
    def setUp(self):
        self.reg=MemoryRegistry();self.report,self.prep,_,_=probe_fixture()
        self.pp=self.report['preparation_pin'];rp=pin('PROBE_SETUP_REQUEST.json.gz')
        self.manifest=dict(summary={'sources':1486},control='hold-prefix');raw=b.old.canonical(self.manifest)
        self.prep['source_manifest_sha256']=hashlib.sha256(raw).hexdigest()
        sourcepin=fullpin(Path(b.PATHS['export'])/'source_manifest.json',raw)
        self.metadata={sourcepin['path']:(sourcepin,raw)}
        request=dict(schema='SPOT_PREFIX_GC_PROBE_SETUP_V1',owner_start=self.report['owner_started'],paths=b.PATHS,
            preparation_pin=self.pp,probe_claim_pin=self.report['probe_claim_pin'],bundle_path=str(b.CONTROL/'PROBE_SETUP_BUNDLE.json.gz'))
        self.reg.put('PROBE_SETUP_REQUEST.json.gz',request)
        job=dict(label='probe-setup',argv=[self.prep['tool_aliases']['python'],'-B','-s','-S',
            str(b.RUNTIME/'prefix_control_build_v4.py'),'--probe-request-pin',b.old.canonical(rp).decode()],
            cwd=str(b.CONTROL),timeout_seconds=20)
        jp=self.reg.put('PROBE_SETUP_JOB.json.gz',job)
        bundle=dict(schema='SPOT_PREFIX_GC_PROBE_SETUP_BUNDLE_V1',status='PASS_PROBE_SETUP',request_pin=rp,
            owner_start=self.report['owner_started'],source_manifest_sha256=self.prep['source_manifest_sha256'],
            source_manifest_pin=sourcepin,source_summary=self.manifest['summary'],env={x:'1' for x in
            ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS')})
        bp=self.reg.put('PROBE_SETUP_BUNDLE.json.gz',bundle)
        lp=self.reg.put('probe-worker-logs/probe-setup.log',dict(status='PASS_PROBE_SETUP',bundle_pin=bp,
            transport_executed=False,initialization_executed=False,native_commands_executed=0))
        row=self.report['workers'][1];row.update(job,role='probe-setup',request_pin=rp,report_pin=bp,
            log=lp,plan_pin=jp,plan_index=0,original_recipe_argv=job['argv'])
        self.report['setup_bundle_pin']=bp

    def validate(self):return b.probe_setup_evidence(self.reg,self.report,self.prep,self.pp,self.metadata,self.manifest)

    def test_complete_setup_request_bundle_stdout_archived_manifest(self):
        result=self.validate();self.assertTrue(result['source_manifest_read_from_archive'])
        self.assertEqual(len(self.reg.pins),4)

    def test_setup_request_wrong_claim_or_clock_refused(self):
        for field,value in [('owner_start',1001),('probe_claim_pin',pin('wrong-claim')),('paths',{})]:
            self.setUp();self.reg.docs[str(b.CONTROL/'PROBE_SETUP_REQUEST.json.gz')][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_setup_cannot_execute_native_or_transport(self):
        for field,value in [('native_commands_executed',1),('native_commands_executed',False),
                            ('transport_executed',True),('initialization_executed',True)]:
            self.setUp();self.reg.docs[str(b.CONTROL/'probe-worker-logs/probe-setup.log')][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_manifest_requires_actual_archived_identity_and_frozen_bytes(self):
        self.metadata={}
        with self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.manifest['control']='different'
        with self.assertRaises(b.Refusal):self.validate()

    def test_setup_must_close_before_compilation_and_stay_single_thread(self):
        self.report['workers'][1]['end_monotonic']=1100
        with self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.reg.docs[str(b.CONTROL/'PROBE_SETUP_BUNDLE.json.gz')]['env']['OMP_NUM_THREADS']='2'
        with self.assertRaises(b.Refusal):self.validate()


class GCProbeResources(ResourceClosure):
    def setUp(self):
        super().setUp()
        self.gate['operation']=self.prep['operation']='probe'
        self.gate['probe_claim_pin']=self.gate.pop('build_claim_pin')
        self.gate['probe_claim_pin']['path']=str(b.CONTROL/'PROBE_LAUNCH.json.gz')
        # Convert the complete retained evidence to the independently named probe scope.
        raw=b.old.canonical(self.reg.docs).decode().replace('BUILD_','PROBE_').replace('BUILD_LAUNCH','PROBE_LAUNCH')
        raw=raw.replace('worker-logs/','probe-worker-logs/').replace('"build"','"probe"')
        self.reg.docs=json.loads(raw)
        self.gate['resource_report_pins']={phase:pin('RESOURCE_AUDIT_PROBE_'+phase.upper()+'.json.gz') for phase in ('before','after')}
        for phase,row in zip(('before','after'),(self.gate['workers'][0],self.gate['workers'][-1])):
            row.update(report_pin=self.gate['resource_report_pins'][phase],
                request_pin=pin('RESOURCE_PROBE_'+phase.upper()+'_JOB.json.gz'),
                plan_pin=pin('RESOURCE_PROBE_'+phase.upper()+'_JOB.json.gz'),log=pin('probe-worker-logs/resource-'+phase+'.log'))

    # Build-specific mutation paths have their own tests above; these cover probe paths.
    def test_whole_report_launch_pin_is_cross_checked(self):
        self.reg.docs[str(b.CONTROL/'RESOURCE_AUDIT_PROBE_BEFORE.json.gz')]['launch_pin']=pin('OLD_LAUNCH.json.gz')
        with self.assertRaises(b.Refusal):self.validate()

    def test_whole_report_owner_is_cross_checked(self):
        self.reg.docs[str(b.CONTROL/'RESOURCE_AUDIT_PROBE_BEFORE.json.gz')]['owner_pid']=1000
        with self.assertRaises(b.Refusal):self.validate()

    def test_actual_stdout_must_bind_report_forecast_and_clock(self):
        for field,value in [('operation','build'),('owner_started',1001),('launch_pin',pin('BUILD_LAUNCH.json.gz'))]:
            self.setUp();self.reg.docs[str(b.CONTROL/'probe-worker-logs/resource-before.log')][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_resource_worker_job_cannot_invoke_different_command(self):
        self.reg.docs[str(b.CONTROL/'RESOURCE_PROBE_BEFORE_JOB.json.gz')]['argv']=['runtime']
        with self.assertRaises(b.Refusal):self.validate()


if __name__=='__main__':unittest.main()
