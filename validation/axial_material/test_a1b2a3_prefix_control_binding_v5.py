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

import a1b2a3_prefix_control_binding_v5 as b


def pin(name):
    return dict(path=str(b.CONTROL/name),size_bytes=1,sha256='a'*64)


def fixture():
    manifest=dict(sources=[dict(role='dragon_overlay',object=f'm{i:02}.o') for i in range(67)])
    overlay=[f'overlay-m{i:02}' for i in range(67)]
    labels=b.expected_label_order(manifest,overlay)
    preparation=dict(control='hold-prefix',limits=dict(b.LIMITS),paths=dict(b.PATHS),operation='build',resource_caps=b.CAPS,gc_qualification_pin=pin('GC_QUALIFICATION.json.gz'),copy_qualification_pin=pin('COPY_QUALIFICATION.json.gz'),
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
    report=dict(schema=b.GATE_SCHEMA,status=b.GATE_STATUS,limits=dict(b.LIMITS),paths=dict(b.PATHS),operation='build',resource_caps=b.CAPS,gc_qualification_pin=pin('GC_QUALIFICATION.json.gz'),copy_qualification_pin=pin('COPY_QUALIFICATION.json.gz'),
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
            gc_qualification_pin=prep['gc_qualification_pin'],copy_qualification_pin=prep['copy_qualification_pin'],state_pin=previous,completed_commands_pin=cp,bundle_path=bp['path'],state_path=sp['path'])
        registry.put(f'REQUEST_{serial:02d}.json.gz',request)
        job=dict(label=label,argv=[prep['tool_aliases']['python'],'-B','-s','-S',
            str(b.RUNTIME/'prefix_control_build_v5.py'),'--request-pin',b.old.canonical(rp).decode()],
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
        state=dict(schema='SPOT_PREFIX_BUILD_WORKER_STATE_V5',owner_start=gate['owner_started'],
            paths=dict(b.PATHS),source_manifest_sha256='b'*64,issued_jobs=copy.deepcopy(issued),
            stage_history=copy.deepcopy(history),order=order,env=env,next_stage=next_stage,
            preparation_pin=pp,build_claim_pin=claim,runtime_index=7,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz'),report=dict(commands=gate['commands'],gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz')))
        registry.put(f'STATE_{serial:02d}.json.gz',state)
        bundle=dict(schema=b.BUNDLE_SCHEMA,status='PASS_PREFIX_BUILD_WORKER',stage=stage,
            owner_start=gate['owner_started'],source_manifest_sha256='b'*64,request_pin=rp,jobs=new_jobs,
            state_pin=sp,next_stage=next_stage,env=env,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz'))
        if serial==17:bundle['candidate_manifest_pin']=pin('candidate-manifest.json')
        registry.put(f'BUNDLE_{serial:02d}.json.gz',bundle)
        summary=dict(status='PASS_PREFIX_BUILD_WORKER',stage=stage,next_stage=next_stage,
            bundle_pin=bp,transport_executed=False,initialization_executed=False,gc_qualification_pin=prep['gc_qualification_pin'],gc_policy=b.GC_POLICY,copy_qualification_pin=prep['copy_qualification_pin'],installed_libraries_pin=pin('INSTALLED_LIBRARIES.json.gz'))
        lp=registry.put('worker-logs/'+label+'.log',summary)
        workers.append(dict(label=label,role='build-stage',stage=stage,request_pin=rp,report_pin=bp,
            log=lp,plan_pin=jp,plan_index=0,start_monotonic=clock,end_monotonic=clock+.1))
        gate['request_pins'].append(rp);gate['compiler_bundle_pins'].append(bp)
        previous=sp;clock+=.4+count*.2
    gate['workers']=[gate['workers'][0],*workers,gate['workers'][-1]]
    gate['candidate_manifest_pin']=pin('candidate-manifest.json');gate['final_worker_summary']=summary
    return registry,gate,prep,pp,jobs,order


class BindingV5(unittest.TestCase):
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
        self.module=types.SimpleNamespace(__file__=str(b.FOLDER/'a1b2a3_prefix_packaging_resources.py'),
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




def fullpin(path,raw=b'bytes',inode=10,nlink=1):
    return dict(path=str(path),size_bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        identity=[1,inode,0o100644,nlink,len(raw),1,1])


def reuse_fixture():
    inherited={str(b.ROOT/'historical'/f'{i}.py'):fullpin(b.ROOT/'historical'/f'{i}.py') for i in range(103)}
    added={str(b.ROOT/name):fullpin(b.ROOT/name) for name in b.NEW_NAMES}
    parent=dict(source_pins=inherited,tool_pins={'python':fullpin('/installed/python')},
        tool_aliases={'python':'/installed/python'},source_manifest_sha256='b'*64,
        limits=b.LIMITS,resource_caps=b.CAPS,gc_policy=b.GC_POLICY)
    prep=dict(parent,source_pins={**inherited,**added},paths=b.PATHS,
        gc_qualification_pin=fullpin(b.PARENT_CONTROL/'GC_QUALIFICATION.json.gz'))
    return parent,prep


class GCReuseScope(unittest.TestCase):
    def setUp(self):self.parent,self.prep=reuse_fixture();self.added=[]
    def validate(self):
        reg=types.SimpleNamespace(doc=lambda *a,**kw:(self.parent,self.prep['gc_qualification_pin']),
            add=lambda path,**kw:self.added.append(path),recheck=lambda:None)
        with patch.object(b,'Registry',return_value=reg),patch.object(b.gc,'validate_gc_qualification') as verify:
            result=b.validate_gc_reuse(self.prep)
            verify.assert_called_once_with(self.parent,unittest.mock.ANY)
            return result

    def test_original_103_plus_explicit_new_eight_are_separate_scopes(self):
        self.assertIs(self.validate(),self.parent)
        self.assertEqual(set(self.added),{str(b.ROOT/name) for name in b.NEW_NAMES})
        self.assertNotEqual(b.CONTROL,b.PARENT_CONTROL)

    def test_parent_identity_cannot_change_in_new_receipt(self):
        path=next(iter(self.parent['source_pins']))
        self.prep['source_pins'][path]=dict(self.prep['source_pins'][path],sha256='c'*64)
        with self.assertRaises(b.Refusal):self.validate()

    def test_exact_extension_count_and_named_sources_required(self):
        for mode in ('missing','extra','renamed'):
            self.setUp();source=self.prep['source_pins'];path=str(b.ROOT/b.NEW_NAMES[0])
            if mode!='extra':source.pop(path)
            if mode!='missing':source[str(b.ROOT/'arbitrary.py')]=fullpin(b.ROOT/'arbitrary.py')
            with self.subTest(mode=mode),self.assertRaises(b.Refusal):self.validate()

    def test_old_gc_proof_cannot_be_relabelled_as_new_path(self):
        self.prep['gc_qualification_pin']=fullpin(b.CONTROL/'GC_QUALIFICATION.json.gz')
        with self.assertRaises(b.Refusal):self.validate()

    def test_science_compiler_policy_and_limits_remain_unchanged(self):
        for field,value in [('source_manifest_sha256','c'*64),('tool_pins',{}),('tool_aliases',{}),
                ('limits',{**b.LIMITS,'host_seconds':301}),('resource_caps',{**b.CAPS,'source_bytes':97*2**20}),
                ('paths',b.gc.PATHS)]:
            self.setUp();self.prep[field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.parent['gc_policy']=b.gc.BASELINE_GC_POLICY
        with self.assertRaises(b.Refusal):self.validate()

    def test_full_parent_qualification_refusal_propagates(self):
        reg=types.SimpleNamespace(doc=lambda *a,**kw:(self.parent,self.prep['gc_qualification_pin']))
        with patch.object(b,'Registry',return_value=reg),patch.object(b.gc,'validate_gc_qualification',side_effect=b.Refusal('raw exit failed')):
            with self.assertRaisesRegex(b.Refusal,'raw exit failed'):b.validate_gc_reuse(self.prep)


def copy_fixture():
    manifest=dict(schema='SPOT_PREFIX_INSTALLED_LIBRARIES_V1',status='PASS_INSTALLED_LIBRARY_IDENTITIES',
        metadata_archive_pin=fullpin(b.PARENT_CONTROL/'FAILED_BUILD_METADATA.json.gz'),libraries={})
    metadata={};copies=[]
    for index,name in enumerate(b.LIBRARIES):
        alias='/installed/lib/'+name;raw=('source '+name).encode()
        source=fullpin(alias,raw,inode=10+index,nlink=2)
        target=fullpin(Path(b.PATHS['build'])/'copy-check'/name,raw,inode=20+index)
        lograw=(alias+'\n').encode();log=fullpin(Path(b.gc.PATHS['build'])/'logs'/('locate-'+name+'.log'),lograw)
        metadata[log['path']]=(log,lograw)
        manifest['libraries'][name]=dict(locate_output=alias,source_pin=source,locate_log_pin=b.compact(log))
        copies.append(dict(name=name,source_pin=source,target_pin=target,locate_output=alias,bytes_equal=True))
    report=dict(schema=b.COPY_SCHEMA,status=b.COPY_STATUS,manifest_pin=pin('INSTALLED_LIBRARIES.json.gz'),
        copies=copies,cleanup=dict(created_build_root=True,created_copy_directory=True,
            targets_removed=[x['target_pin']['path'] for x in copies],copy_directory_removed=True,
            build_root_removed=True,complete=True),cleanup_error=None,
        owner_started=1000.0,started_monotonic=1000.5,finished_monotonic=1001.0,elapsed_seconds=1.0,
        native_commands_executed=0,transport_started=False,failure=None)
    return manifest,metadata,report


class InstalledCopyObservations(unittest.TestCase):
    def setUp(self):self.manifest,self.metadata,self.report=copy_fixture()
    def validate(self):return b.validate_copy_observations(self.report,self.manifest,Path(b.PATHS['build'])/'copy-check')

    def test_three_hardlinked_installed_sources_to_distinct_single_link_targets(self):
        result=self.validate();self.assertTrue(result['all_bytes_identical'])
        self.assertEqual(result['independent_single_link_outputs'],3)

    def test_source_hardlinks_allowed_but_target_hardlinks_refused(self):
        self.validate();self.report['copies'][0]['target_pin']['identity'][3]=2
        with self.assertRaises(b.Refusal):self.validate()

    def test_same_inode_is_not_a_copy(self):
        row=self.report['copies'][0];row['target_pin']['identity'][1]=row['source_pin']['identity'][1]
        with self.assertRaises(b.Refusal):self.validate()

    def test_missing_extra_reordered_or_incomplete_copy_refused(self):
        for mode in ('missing','extra','reordered','incomplete'):
            self.setUp()
            if mode=='missing':self.report['copies'].pop()
            elif mode=='extra':self.report['copies'].append(self.report['copies'][0])
            elif mode=='reordered':self.report['copies'].reverse()
            else:del self.report['copies'][0]['bytes_equal']
            with self.subTest(mode=mode),self.assertRaises(b.Refusal):self.validate()

    def test_bytes_source_alias_or_exclusive_target_path_cannot_change(self):
        for field,value in [('bytes_equal',False),('locate_output','/different'),
                ('target_pin',fullpin(Path(b.PATHS['build'])/'wrong-name',b'wrong')),
                ('source_pin',fullpin('/installed/other',b'other',nlink=3))]:
            self.setUp();self.report['copies'][0][field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_cleanup_must_close_every_created_file_and_directory(self):
        for field in ('created_build_root','created_copy_directory','copy_directory_removed','build_root_removed','complete'):
            self.setUp();self.report['cleanup'][field]=False
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.report['cleanup']['targets_removed'].pop()
        with self.assertRaises(b.Refusal):self.validate()

    def test_failures_native_execution_unknown_cleanup_and_clock_drift_refused(self):
        for field,value in [('failure',{'type':'Error'}),('cleanup_error',{'type':'PermissionError'}),
                ('native_commands_executed',1),('native_commands_executed',False),('transport_started',True),
                ('elapsed_seconds',.5),('finished_monotonic',1300),('owner_started',True)]:
            self.setUp();self.report[field]=value
            with self.subTest(field=field),self.assertRaises(b.Refusal):self.validate()

    def test_installed_pin_must_be_full_regular_nontemporary_identity(self):
        original=self.report['copies'][0]['source_pin']
        for update in ({'path':'/private/tmp/lib'}, {'identity':[1,10,0o100644,0,original['size_bytes'],1,1]},
                       {'identity':[1,10,0o120777,2,original['size_bytes'],1,1]}):
            with self.subTest(update=update),self.assertRaises(b.Refusal):b.installed_pin_shape(dict(original,**update))
        with self.assertRaises(b.Refusal):b.installed_pin_shape(b.compact(original))


class InstalledLocateEvidence(unittest.TestCase):
    def setUp(self):self.manifest,self.metadata,_=copy_fixture();self.checked=[]
    def validate(self):
        def add(path,**kw):self.checked.append((path,kw));return kw['expected']
        with patch.object(Path,'resolve',lambda path,**kw:Path(b.os.path.normpath(str(path)))):
            return b.validate_installed_manifest(self.manifest,self.metadata,types.SimpleNamespace(add=add))

    def test_exact_archived_three_locate_outputs_and_live_installed_sources(self):
        pins,aliases=self.validate();self.assertEqual(set(pins),set(b.LIBRARIES))
        self.assertEqual(set(aliases),set(b.LIBRARIES));self.assertEqual(len(self.checked),3)
        self.assertTrue(all(kwargs['tool'] is True for _,kwargs in self.checked))

    def test_missing_archived_log_or_different_locate_bytes_refused(self):
        key=next(iter(self.metadata));self.metadata.pop(key)
        with self.assertRaises(b.Refusal):self.validate()
        self.setUp();key=next(iter(self.metadata));p,raw=self.metadata[key];self.metadata[key]=(p,b'/other\n')
        with self.assertRaises(b.Refusal):self.validate()

    def test_changed_alias_resolution_refused(self):
        self.manifest['libraries'][b.LIBRARIES[0]]['locate_output']='/different'
        with self.assertRaises(b.Refusal):self.validate()

    def test_original_gfortran_dotdot_alias_is_preserved_then_resolved(self):
        for name,row in self.manifest['libraries'].items():
            alias='/installed/lib/../lib/'+name;raw=(alias+'\n').encode()
            log=fullpin(row['locate_log_pin']['path'],raw)
            row.update(locate_output=alias,locate_log_pin=b.compact(log))
            self.metadata[log['path']]=(log,raw)
        pins,aliases=self.validate()
        self.assertTrue(all('/../' in alias for alias in aliases.values()))
        self.assertTrue(all('..' not in Path(p['path']).parts for p in pins.values()))

    def test_exact_library_set_and_observation_fields_required(self):
        self.manifest['libraries'].pop(b.LIBRARIES[0])
        with self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.manifest['libraries'][b.LIBRARIES[0]]['extra']='unadmitted'
        with self.assertRaises(b.Refusal):self.validate()


class CopyQualificationClosure(unittest.TestCase):
    def value(self):
        return dict(schema=b.COPY_QUALIFICATION_SCHEMA,status=b.COPY_QUALIFICATION_STATUS,scope=str(b.CONTROL),
            paths=b.PATHS,limits=b.LIMITS,resource_caps=b.CAPS,gc_policy=b.GC_POLICY,
            parent_gc_scope=str(b.PARENT_CONTROL),parent_source_count=103,
            temporary_targets_are_archival_only=True,old_gc_proof_reused_without_relabeling=True,
            no_new_cross_path_object_equivalence_claim=True,native_commands_executed=0,
            transport_started=False,initialization_started=False,execution_admitted=False,
            copy_report_pin=pin('COPY_CHECK.json.gz'),copy_tool_return_pin=pin('COPY_CHECK_TOOL_RETURN.json'))

    def test_reconstruct_entire_actual_copy_proof(self):
        value=self.value()
        with patch.object(b,'qualify_copy',return_value=value) as replay:
            self.assertIs(b.validate_copy_qualification(value),value)
        replay.assert_called_once()

    def test_stored_summary_cannot_override_actual_replay(self):
        value=self.value()
        with patch.object(b,'qualify_copy',return_value=dict(value,extra='changed')):
            with self.assertRaises(b.Refusal):b.validate_copy_qualification(value)

    def test_execution_scope_or_new_equivalence_claim_refused_before_replay(self):
        for field,value in [('parent_gc_scope',str(b.CONTROL)),('parent_source_count',111),
                ('gc_policy',b.gc.BASELINE_GC_POLICY),('no_new_cross_path_object_equivalence_claim',False),
                ('temporary_targets_are_archival_only',False),('old_gc_proof_reused_without_relabeling',False),
                ('native_commands_executed',1),('transport_started',True),('execution_admitted',True)]:
            item=self.value();item[field]=value
            with self.subTest(field=field),patch.object(b,'qualify_copy') as replay,self.assertRaises(b.Refusal):
                b.validate_copy_qualification(item)
            replay.assert_not_called()

    def test_terminal_copy_budget_is_strict_and_cannot_use_unknown_rss(self):
        valid=dict(elapsed_seconds=1,peak_rss_bytes=40*2**20,threads=1)
        self.assertIs(b.validate_copy_budget(valid),valid)
        for field,value in [('elapsed_seconds',300),('elapsed_seconds',float('nan')),
                ('peak_rss_bytes',512*2**20),('peak_rss_bytes',None),('threads',True),('threads',2)]:
            with self.subTest(field=field),self.assertRaises(b.Refusal):b.validate_copy_budget(dict(valid,**{field:value}))


class CompleteCopyReplay(unittest.TestCase):
    def setUp(self):
        self.manifest,metadata,self.report=copy_fixture();self.parent,self.prep=reuse_fixture()
        self.parent['live_dependency_pins']={};self.documents={};self.pins={}
        def put(path,value):
            p=fullpin(path,b.old.canonical(value));self.documents[str(path)]=(copy.deepcopy(value),p);return p
        self.put=put
        archive=dict(schema='SPOT_PREFIX_GC_METADATA_ARCHIVE_V1',files={path:dict(pin=p,
            content_base64=base64.b64encode(raw).decode()) for path,(p,raw) in metadata.items()})
        self.manifest['metadata_archive_pin']=put(b.PARENT_CONTROL/'FAILED_BUILD_METADATA.json.gz',archive)
        self.report.update({key:self.prep[key] for key in ('paths','limits','resource_caps','source_pins','tool_pins',
            'tool_aliases','source_manifest_sha256')})
        self.report['gc_qualification_pin']=put(b.PARENT_CONTROL/'GC_QUALIFICATION.json.gz',self.parent)
        self.report['manifest_pin']=put(b.CONTROL/'INSTALLED_LIBRARIES.json.gz',self.manifest)
        self.report['resource_report_pins']={phase:put(b.CONTROL/('COPY_RESOURCES_'+phase.upper()+'.json.gz'),
            dict(phase='prepare',operation='build',marker=phase)) for phase in ('before','after')}
        self.report['budget']=dict(elapsed_seconds=1.5,peak_rss_bytes=40*2**20,threads=1)
        self.rp=put(b.CONTROL/'COPY_CHECK.json.gz',self.report)
        self.summary=dict(status=b.COPY_STATUS,report_pin=self.rp,transport_started=False,native_commands_executed=0,
            budget=dict(elapsed_seconds=2.0,peak_rss_bytes=45*2**20,threads=1))
        self.tool=dict(calls=[dict(exit_code=0,output=json.dumps(self.summary))])
        put(b.CONTROL/'COPY_CHECK_TOOL_RETURN.json',self.tool)

    def validate(self):
        import a1b2a3_prefix_packaging_resources as resources
        def add(path,expected=None,**kwargs):
            p=expected or self.documents[str(path)][1];self.pins[str(path)]=p;return p
        def doc(path,expected=None):
            value,p=self.documents[str(path)]
            if expected is not None:b.same_pin(expected,p)
            add(path,expected=p);return copy.deepcopy(value),p
        registry=types.SimpleNamespace(pins=self.pins,add=add,doc=doc,recheck=lambda:None)
        with patch.object(b,'Registry',return_value=registry),patch.object(b,'validate_gc_reuse',return_value=self.parent),\
             patch.object(b.sys,'addaudithook'),patch.object(Path,'resolve',lambda path,**kw:path),\
             patch.object(resources,'validate_resources') as audit:
            value=b.qualify_copy(b.CONTROL/'COPY_CHECK.json.gz',b.CONTROL/'COPY_CHECK_TOOL_RETURN.json')
            self.assertEqual(audit.call_count,2)
            for call in audit.call_args_list:
                self.assertEqual(call.kwargs['phase'],'prepare')
                self.assertEqual(call.kwargs['owner_started'],1000.0)
                self.assertEqual(call.kwargs['source_pins'],self.report['source_pins'])
            return value

    def test_actual_terminal_whole_archives_budgets_and_live_closure_integrate(self):
        value=self.validate()
        self.assertEqual(value['status'],b.COPY_QUALIFICATION_STATUS)
        self.assertEqual(len(value['source_pins']),111)
        self.assertEqual(value['installed_library_pins'],{name:row['source_pin'] for name,row in self.manifest['libraries'].items()})
        self.assertFalse(any(path.startswith('/private/tmp/') for path in value['live_dependency_pins']))
        self.assertEqual(value['actual_copy_terminal']['final_budget'],self.summary['budget'])

    def test_nonzero_unknown_or_running_actual_tool_cannot_qualify(self):
        for field,val in [('exit_code',1),('exit_code',None),('exit_code',False),('session_id',1)]:
            self.setUp();self.tool['calls'][-1][field]=val
            self.documents[str(b.CONTROL/'COPY_CHECK_TOOL_RETURN.json')]=(self.tool,pin('COPY_CHECK_TOOL_RETURN.json'))
            with self.subTest(field=field,value=val),self.assertRaises(b.Refusal):self.validate()

    def test_actual_terminal_budget_includes_publication_and_stays_bounded(self):
        for field,val in [('elapsed_seconds',1),('elapsed_seconds',300),('peak_rss_bytes',39*2**20),('peak_rss_bytes',512*2**20)]:
            self.setUp();self.summary['budget'][field]=val
            self.tool['calls'][-1]['output']=json.dumps(self.summary)
            self.documents[str(b.CONTROL/'COPY_CHECK_TOOL_RETURN.json')]=(self.tool,pin('COPY_CHECK_TOOL_RETURN.json'))
            with self.subTest(field=field,value=val),self.assertRaises(b.Refusal):self.validate()

    def test_cannot_substitute_unrelated_archive_or_omit_resource_measurement(self):
        self.manifest['metadata_archive_pin']['path']=str(b.CONTROL/'unrelated.json.gz')
        self.documents[str(b.CONTROL/'INSTALLED_LIBRARIES.json.gz')]=(self.manifest,self.report['manifest_pin'])
        with self.assertRaises(b.Refusal):self.validate()
        self.setUp();self.report['resource_report_pins'].pop('after')
        self.documents[str(b.CONTROL/'COPY_CHECK.json.gz')]=(self.report,self.rp)
        with self.assertRaises(b.Refusal):self.validate()


if __name__=="__main__":unittest.main()
